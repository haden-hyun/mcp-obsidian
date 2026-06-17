from collections.abc import Sequence
from mcp.types import (
    Tool,
    TextContent,
    ImageContent,
    EmbeddedResource,
)
import json
import os
from . import obsidian

api_key = os.getenv("OBSIDIAN_API_KEY", "")
obsidian_host = os.getenv("OBSIDIAN_HOST", "127.0.0.1")

if api_key == "":
    raise ValueError(
        f"OBSIDIAN_API_KEY environment variable required. Working directory: {os.getcwd()}"
    )

TOOL_LIST_FILES_IN_VAULT = "obsidian_list_files_in_vault"
TOOL_LIST_FILES_IN_DIR = "obsidian_list_files_in_dir"


class ToolHandler:
    def __init__(self, tool_name: str):
        self.name = tool_name

    def get_tool_description(self) -> Tool:
        raise NotImplementedError()

    def run_tool(
        self, args: dict
    ) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
        raise NotImplementedError()


class ListFilesInVaultToolHandler(ToolHandler):
    def __init__(self):
        super().__init__(TOOL_LIST_FILES_IN_VAULT)

    def get_tool_description(self):
        return Tool(
            name=self.name,
            description="Lists all files and directories in the root directory of your Obsidian vault.",
            inputSchema={"type": "object", "properties": {}, "required": []},
        )

    def run_tool(
        self, args: dict
    ) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
        api = obsidian.Obsidian(api_key=api_key, host=obsidian_host)

        files = api.list_files_in_vault()

        return [TextContent(type="text", text=json.dumps(files, indent=2))]


class ListFilesInDirToolHandler(ToolHandler):
    def __init__(self):
        super().__init__(TOOL_LIST_FILES_IN_DIR)

    def get_tool_description(self):
        return Tool(
            name=self.name,
            description="Lists all files and directories that exist in a specific Obsidian directory.",
            inputSchema={
                "type": "object",
                "properties": {
                    "dirpath": {
                        "type": "string",
                        "description": "Path to list files from (relative to your vault root). Note that empty directories will not be returned.",
                    },
                },
                "required": ["dirpath"],
            },
        )

    def run_tool(
        self, args: dict
    ) -> Sequence[TextContent | ImageContent | EmbeddedResource]:

        if "dirpath" not in args:
            raise RuntimeError("dirpath argument missing in arguments")

        api = obsidian.Obsidian(api_key=api_key, host=obsidian_host)

        files = api.list_files_in_dir(args["dirpath"])

        return [TextContent(type="text", text=json.dumps(files, indent=2))]


class GetFileContentsToolHandler(ToolHandler):
    def __init__(self):
        super().__init__("obsidian_get_file_contents")

    def get_tool_description(self):
        return Tool(
            name=self.name,
            description="Return the content of a single file in your vault.",
            inputSchema={
                "type": "object",
                "properties": {
                    "filepath": {
                        "type": "string",
                        "description": "Path to the relevant file (relative to your vault root).",
                        "format": "path",
                    },
                },
                "required": ["filepath"],
            },
        )

    def run_tool(
        self, args: dict
    ) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
        if "filepath" not in args:
            raise RuntimeError("filepath argument missing in arguments")

        api = obsidian.Obsidian(api_key=api_key, host=obsidian_host)

        content = api.get_file_contents(args["filepath"])

        return [TextContent(type="text", text=json.dumps(content, indent=2))]


class SearchToolHandler(ToolHandler):
    def __init__(self):
        super().__init__("obsidian_simple_search")

    def get_tool_description(self):
        return Tool(
            name=self.name,
            description="""Simple search for documents matching a specified text query across all files in the vault.
            Use this tool when you want to do a simple text search""",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Text to a simple search for in the vault.",
                    },
                    "context_length": {
                        "type": "integer",
                        "description": "How much context to return around the matching string (default: 100)",
                        "default": 100,
                    },
                },
                "required": ["query"],
            },
        )

    def run_tool(
        self, args: dict
    ) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
        if "query" not in args:
            raise RuntimeError("query argument missing in arguments")

        context_length = args.get("context_length", 100)

        api = obsidian.Obsidian(api_key=api_key, host=obsidian_host)
        results = api.search(args["query"], context_length)

        formatted_results = []
        for result in results:
            formatted_matches = []
            for match in result.get("matches", []):
                context = match.get("context", "")
                match_pos = match.get("match", {})
                start = match_pos.get("start", 0)
                end = match_pos.get("end", 0)

                formatted_matches.append(
                    {"context": context, "match_position": {"start": start, "end": end}}
                )

            formatted_results.append(
                {
                    "filename": result.get("filename", ""),
                    "score": result.get("score", 0),
                    "matches": formatted_matches,
                }
            )

        return [TextContent(type="text", text=json.dumps(formatted_results, indent=2))]


class AppendContentToolHandler(ToolHandler):
    def __init__(self):
        super().__init__("obsidian_append_content")

    def get_tool_description(self):
        return Tool(
            name=self.name,
            description="Append content to a new or existing file in the vault.",
            inputSchema={
                "type": "object",
                "properties": {
                    "filepath": {
                        "type": "string",
                        "description": "Path to the file (relative to vault root)",
                        "format": "path",
                    },
                    "content": {
                        "type": "string",
                        "description": "Content to append to the file",
                    },
                },
                "required": ["filepath", "content"],
            },
        )

    def run_tool(
        self, args: dict
    ) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
        if "filepath" not in args or "content" not in args:
            raise RuntimeError("filepath and content arguments required")

        api = obsidian.Obsidian(api_key=api_key, host=obsidian_host)
        api.append_content(args.get("filepath", ""), args["content"])

        return [
            TextContent(
                type="text", text=f"Successfully appended content to {args['filepath']}"
            )
        ]


class PatchContentToolHandler(ToolHandler):
    def __init__(self):
        super().__init__("obsidian_patch_content")

    def get_tool_description(self):
        return Tool(
            name=self.name,
            description="Insert content into an existing note relative to a heading, block reference, or frontmatter field.",
            inputSchema={
                "type": "object",
                "properties": {
                    "filepath": {
                        "type": "string",
                        "description": "Path to the file (relative to vault root)",
                        "format": "path",
                    },
                    "operation": {
                        "type": "string",
                        "description": "Operation to perform (append, prepend, or replace)",
                        "enum": ["append", "prepend", "replace"],
                    },
                    "target_type": {
                        "type": "string",
                        "description": "Type of target to patch",
                        "enum": ["heading", "block", "frontmatter"],
                    },
                    "target": {
                        "type": "string",
                        "description": "Target identifier (heading path, block reference, or frontmatter field)",
                    },
                    "content": {"type": "string", "description": "Content to insert"},
                },
                "required": [
                    "filepath",
                    "operation",
                    "target_type",
                    "target",
                    "content",
                ],
            },
        )

    def run_tool(
        self, args: dict
    ) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
        if not all(
            k in args
            for k in ["filepath", "operation", "target_type", "target", "content"]
        ):
            raise RuntimeError(
                "filepath, operation, target_type, target and content arguments required"
            )

        api = obsidian.Obsidian(api_key=api_key, host=obsidian_host)
        api.patch_content(
            args.get("filepath", ""),
            args.get("operation", ""),
            args.get("target_type", ""),
            args.get("target", ""),
            args.get("content", ""),
        )

        return [
            TextContent(
                type="text", text=f"Successfully patched content in {args['filepath']}"
            )
        ]


class PutContentToolHandler(ToolHandler):
    def __init__(self):
        super().__init__("obsidian_put_content")

    def get_tool_description(self):
        return Tool(
            name=self.name,
            description="Create a new file in your vault or update the content of an existing one in your vault.",
            inputSchema={
                "type": "object",
                "properties": {
                    "filepath": {
                        "type": "string",
                        "description": "Path to the relevant file (relative to your vault root)",
                        "format": "path",
                    },
                    "content": {
                        "type": "string",
                        "description": "Content of the file you would like to upload",
                    },
                },
                "required": ["filepath", "content"],
            },
        )

    def run_tool(
        self, args: dict
    ) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
        if "filepath" not in args or "content" not in args:
            raise RuntimeError("filepath and content arguments required")

        api = obsidian.Obsidian(api_key=api_key, host=obsidian_host)
        api.put_content(args.get("filepath", ""), args["content"])

        return [
            TextContent(
                type="text", text=f"Successfully uploaded content to {args['filepath']}"
            )
        ]


class DeleteFileToolHandler(ToolHandler):
    def __init__(self):
        super().__init__("obsidian_delete_file")

    def get_tool_description(self):
        return Tool(
            name=self.name,
            description="Delete a file or directory from the vault.",
            inputSchema={
                "type": "object",
                "properties": {
                    "filepath": {
                        "type": "string",
                        "description": "Path to the file or directory to delete (relative to vault root)",
                        "format": "path",
                    },
                    "confirm": {
                        "type": "boolean",
                        "description": "Confirmation to delete the file (must be true)",
                        "default": False,
                    },
                },
                "required": ["filepath", "confirm"],
            },
        )

    def run_tool(
        self, args: dict
    ) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
        if "filepath" not in args:
            raise RuntimeError("filepath argument missing in arguments")

        if not args.get("confirm", False):
            raise RuntimeError("confirm must be set to true to delete a file")

        api = obsidian.Obsidian(api_key=api_key, host=obsidian_host)
        api.delete_file(args["filepath"])

        return [
            TextContent(type="text", text=f"Successfully deleted {args['filepath']}")
        ]


class ComplexSearchToolHandler(ToolHandler):
    def __init__(self):
        super().__init__("obsidian_complex_search")

    def get_tool_description(self):
        return Tool(
            name=self.name,
            description="""Complex search for documents using a JsonLogic query.
           Supports standard JsonLogic operators plus 'glob' and 'regexp' for pattern matching. Results must be non-falsy.

           Use this tool when you want to do a complex search, e.g. for all documents with certain tags etc.
           ALWAYS follow query syntax in examples.

           Examples
            1. Match all markdown files
            {"glob": ["*.md", {"var": "path"}]}

            2. Match all markdown files with 1221 substring inside them
            {
              "and": [
                { "glob": ["*.md", {"var": "path"}] },
                { "regexp": [".*1221.*", {"var": "content"}] }
              ]
            }

            3. Match all markdown files in Work folder containing name Keaton
            {
              "and": [
                { "glob": ["*.md", {"var": "path"}] },
                { "regexp": [".*Work.*", {"var": "path"}] },
                { "regexp": ["Keaton", {"var": "content"}] }
              ]
            }
           """,
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "object",
                        "description": 'JsonLogic query object. ALWAYS follow query syntax in examples. \
                            Example 1: {"glob": ["*.md", {"var": "path"}]} matches all markdown files \
                            Example 2: {"and": [{"glob": ["*.md", {"var": "path"}]}, {"regexp": [".*1221.*", {"var": "content"}]}]} matches all markdown files with 1221 substring inside them \
                            Example 3: {"and": [{"glob": ["*.md", {"var": "path"}]}, {"regexp": [".*Work.*", {"var": "path"}]}, {"regexp": ["Keaton", {"var": "content"}]}]} matches all markdown files in Work folder containing name Keaton \
                        ',
                    }
                },
                "required": ["query"],
            },
        )

    def run_tool(
        self, args: dict
    ) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
        if "query" not in args:
            raise RuntimeError("query argument missing in arguments")

        api = obsidian.Obsidian(api_key=api_key, host=obsidian_host)
        results = api.search_json(args.get("query", ""))

        return [TextContent(type="text", text=json.dumps(results, indent=2))]


class BatchGetFileContentsToolHandler(ToolHandler):
    def __init__(self):
        super().__init__("obsidian_batch_get_file_contents")

    def get_tool_description(self):
        return Tool(
            name=self.name,
            description="Return the contents of multiple files in your vault, concatenated with headers.",
            inputSchema={
                "type": "object",
                "properties": {
                    "filepaths": {
                        "type": "array",
                        "items": {
                            "type": "string",
                            "description": "Path to a file (relative to your vault root)",
                            "format": "path",
                        },
                        "description": "List of file paths to read",
                    },
                },
                "required": ["filepaths"],
            },
        )

    def run_tool(
        self, args: dict
    ) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
        if "filepaths" not in args:
            raise RuntimeError("filepaths argument missing in arguments")

        api = obsidian.Obsidian(api_key=api_key, host=obsidian_host)
        content = api.get_batch_file_contents(args["filepaths"])

        return [TextContent(type="text", text=content)]


class PeriodicNotesToolHandler(ToolHandler):
    def __init__(self):
        super().__init__("obsidian_get_periodic_note")

    def get_tool_description(self):
        return Tool(
            name=self.name,
            description="Get current periodic note for the specified period.",
            inputSchema={
                "type": "object",
                "properties": {
                    "period": {
                        "type": "string",
                        "description": "The period type (daily, weekly, monthly, quarterly, yearly)",
                        "enum": ["daily", "weekly", "monthly", "quarterly", "yearly"],
                    },
                    "type": {
                        "type": "string",
                        "description": "The type of data to get ('content' or 'metadata'). 'content' returns just the content in Markdown format. 'metadata' includes note metadata (including paths, tags, etc.) and the content.",
                        "default": "content",
                        "enum": ["content", "metadata"],
                    },
                },
                "required": ["period"],
            },
        )

    def run_tool(
        self, args: dict
    ) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
        if "period" not in args:
            raise RuntimeError("period argument missing in arguments")

        period = args["period"]
        valid_periods = ["daily", "weekly", "monthly", "quarterly", "yearly"]
        if period not in valid_periods:
            raise RuntimeError(
                f"Invalid period: {period}. Must be one of: {', '.join(valid_periods)}"
            )

        type = args["type"] if "type" in args else "content"
        valid_types = ["content", "metadata"]
        if type not in valid_types:
            raise RuntimeError(
                f"Invalid type: {type}. Must be one of: {', '.join(valid_types)}"
            )

        api = obsidian.Obsidian(api_key=api_key, host=obsidian_host)
        content = api.get_periodic_note(period, type)

        return [TextContent(type="text", text=content)]


class RecentPeriodicNotesToolHandler(ToolHandler):
    def __init__(self):
        super().__init__("obsidian_get_recent_periodic_notes")

    def get_tool_description(self):
        return Tool(
            name=self.name,
            description="Get most recent periodic notes for the specified period type.",
            inputSchema={
                "type": "object",
                "properties": {
                    "period": {
                        "type": "string",
                        "description": "The period type (daily, weekly, monthly, quarterly, yearly)",
                        "enum": ["daily", "weekly", "monthly", "quarterly", "yearly"],
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of notes to return (default: 5)",
                        "default": 5,
                        "minimum": 1,
                        "maximum": 50,
                    },
                    "include_content": {
                        "type": "boolean",
                        "description": "Whether to include note content (default: false)",
                        "default": False,
                    },
                },
                "required": ["period"],
            },
        )

    def run_tool(
        self, args: dict
    ) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
        if "period" not in args:
            raise RuntimeError("period argument missing in arguments")

        period = args["period"]
        valid_periods = ["daily", "weekly", "monthly", "quarterly", "yearly"]
        if period not in valid_periods:
            raise RuntimeError(
                f"Invalid period: {period}. Must be one of: {', '.join(valid_periods)}"
            )

        limit = args.get("limit", 5)
        if not isinstance(limit, int) or limit < 1:
            raise RuntimeError(f"Invalid limit: {limit}. Must be a positive integer")

        include_content = args.get("include_content", False)
        if not isinstance(include_content, bool):
            raise RuntimeError(
                f"Invalid include_content: {include_content}. Must be a boolean"
            )

        api = obsidian.Obsidian(api_key=api_key, host=obsidian_host)
        results = api.get_recent_periodic_notes(period, limit, include_content)

        return [TextContent(type="text", text=json.dumps(results, indent=2))]


class RecentChangesToolHandler(ToolHandler):
    def __init__(self):
        super().__init__("obsidian_get_recent_changes")

    def get_tool_description(self):
        return Tool(
            name=self.name,
            description="Get recently modified files in the vault.",
            inputSchema={
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of files to return (default: 10)",
                        "default": 10,
                        "minimum": 1,
                        "maximum": 100,
                    },
                    "days": {
                        "type": "integer",
                        "description": "Only include files modified within this many days (default: 90)",
                        "minimum": 1,
                        "default": 90,
                    },
                },
            },
        )

    def run_tool(
        self, args: dict
    ) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
        limit = args.get("limit", 10)
        if not isinstance(limit, int) or limit < 1:
            raise RuntimeError(f"Invalid limit: {limit}. Must be a positive integer")

        days = args.get("days", 90)
        if not isinstance(days, int) or days < 1:
            raise RuntimeError(f"Invalid days: {days}. Must be a positive integer")

        api = obsidian.Obsidian(api_key=api_key, host=obsidian_host)
        results = api.get_recent_changes(limit, days)

        return [TextContent(type="text", text=json.dumps(results, indent=2))]


# class BlogConversionToolHandler(ToolHandler):
#     def __init__(self):
#         super().__init__("obsidian_convert_to_blog")

#     def get_tool_description(self):
#         # r"""...""" 를 사용하여 백슬래시(\)나 마크다운 기호가 파이썬 코드로 해석되지 않고 그대로 Claude에게 전달되도록 합니다.
#         return Tool(
#             name=self.name,
#             description=r"""Converts and saves an existing note into a structured blog post.
#             INSTRUCTIONS FOR CLAUDE:
#             When the user asks to convert a note using this tool, you MUST first read the source note using the 'obsidian_get_file_contents' tool.
#             After reading it, you MUST generate the 'processed_content' STRICTLY following the rules below, and then pass it to this tool to save.

#             ---
#             **[중요]**
#             - 원본 파일은 절대 수정하지 않는다.
#             - 변환된 파일은 항상 `00. Blog/02. Silver/` 아래에 저장한다.
#             - 변경된 파일명을 사용한다.

#             ---

#             **[변환 규칙]**
#             - 이 작업은 요약이 아니라 구조화다. 원본의 핵심 내용, 코드, 수식, 이미지, 링크는 빠짐없이 유지한다.
#             - 단, 반복되는 표현, 불필요한 나열, 장황한 구어체는 간결하게 다듬는다. 내용의 삭제가 아니라 표현의 압축이다.
#             - 추가 설명, 보충 내용, AI의 의견은 일절 넣지 않는다.
#             - 원본에 없는 개념이나 사실은 한 줄도 생성하지 않는다.
#             - 원본 구조가 이미 아래 [문서 구조]와 동일하면 구조를 변경하지 않고 포맷만 정리한다.

#             ---

#             **[프론트매터]**
#             원본에 프론트매터가 있으면 형식을 유지하되, 없는 필드만 아래 기준으로 보충한다.
#             원본에 없으면 아래 형식을 추가한다.

#             ---
#             title: (본문 내용을 관통하는 직관적인 제목)
#             cssclasses:
#             - max
#             tags:
#             - (주제 관련 태그, 예: python/기초, airflow/operator)
#             aliases:
#             - (핵심 키워드)
#             ---

#             ---

#             **[문서 구조]**
#             1. 프론트매터
#             2. 최상단 요약 callout:
#             > [!summary] 이 글의 핵심
#             > - 핵심 내용 3~6개 불릿

#             3. 본문: `# 1.` 로 시작하여 `# 2.`, `# 3.` 순으로 번호 매긴 H1 헤딩 전개
#             - 하위 항목은 `## 1.1`, `## 1.2` 형태 사용
#             4. 마지막: `> [!example] 참고사이트` callout으로 마무리 (원본 링크/출처 유지)

#             ---

#             **[문체]**
#             - 건조한 평서체: ~이다 / ~이라고 한다 / ~할 수 있다
#             - 개념 첫 정의 시 반드시 인용구 형태 사용:
#             > **_핵심 개념 정의 문장_**
#             - 인사말, 마무리 멘트, 이모지는 본문 어디에도 넣지 않는다.

#             ---

#             **[포맷 규칙]**
#             - 이미지 및 링크 절대 유지: `[[...]]`, `![[...]]`, `![](...)`, `<img src="...">` 는 원본 코드 그대로 유지한다. 절대 삭제하거나 다른 텍스트로 대체하지 않는다.
#             - 볼드(`**`): 핵심 키워드, 중요 표현 강조
#             - 하이라이트(`==텍스트==`): 특히 중요한 결론이나 핵심 문장
#             - 불릿(`-`): 특징/항목 나열, 필요 시 계층 들여쓰기
#             - 표(Table): 비교, 파라미터 설명, 구조화된 정보
#             - 코드 블록: 반드시 언어 명시 (예: ```python)
#             - 10줄 넘는 코드 블록은 아래 toggle 형식으로 감싼다:
#             <details>
#             <summary>코드 보기</summary>

#             ```python
#             (코드 내용)
#             ```

#             </details>
#             - Callout 박스: `[!summary]`, `[!hint]`, `[!note]`, `[!warning]`, `[!tip]`, `[!example]`, `[!question]`, `[!done]`

#             ---

#             **[LaTeX 수식 규칙]**
#             - 인라인 수식: `$수식$`
#             - 블록 수식: `$$수식$$`
#             - 정렬이 필요한 수식 나열: `$$\begin{align*} … \end{align*}$$`
#             - 각 변수의 의미는 수식 아래 불릿으로 설명한다.
#             """,
#             inputSchema={
#                 "type": "object",
#                 "properties": {
#                     "target_path": {
#                         "type": "string",
#                         "description": "Path to save the generated blog post (relative to vault root).",
#                     },
#                     "processed_content": {
#                         "type": "string",
#                         "description": "The final markdown string generated by Claude that strictly follows all the rules above.",
#                     },
#                 },
#                 "required": ["target_path", "processed_content"],
#             },
#         )

#     def run_tool(
#         self, args: dict
#     ) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
#         if "target_path" not in args or "processed_content" not in args:
#             raise RuntimeError("target_path and processed_content arguments required")

#         api = obsidian.Obsidian(api_key=api_key, host=obsidian_host)

#         # Claude가 규칙에 맞게 완성한 결과물을 파일로 저장합니다.
#         api.put_content(args["target_path"], args["processed_content"])

#         return [
#             TextContent(
#                 type="text",
#                 text=f"성공적으로 블로그 포스팅으로 변환되어 {args['target_path']} 에 저장되었습니다.",
#             )
#         ]
