# Building an Editor Tool

A key hands-on project when learning Domain-Specific Languages (DSLs) is **building a DSL editor**. This tool helps users write, read, check, and edit DSL files with IDE-like support: syntax highlighting, auto-completion, inline errors at exact positions, go to declaration, source formatting, and optionally previewing the resulting model or generated output.

A DSL with only a command-line parser and compiler is still usable, yet authors must memorize syntax, hunt down errors manually, and re-run commands repeatedly to see whether source is valid. An editor integrating the parser and semantic analyzer provides instant feedback as users type. It turns the language into a practical tool usable in day-to-day development workflows.

The project should start with a small editor for a DSL with a clear grammar, such as a service-declaration DSL:

~~~text
service orderApi {
    replicas = 3
    port = 8080

    endpoint getOrder {
        path = "/orders/{id}"
        method = GET
    }
}
~~~

The editor must recognize keywords, identifiers, strings, and numbers; parse files into an AST; report errors on missing braces or mismatched types; suggest valid properties after typing a dot; and navigate from references to declarations. Once the core foundation is stable, formatters, rename, refactoring, previews, and Language Server Protocol (LSP) integration can be added to reuse one language service across multiple editors.

## 1. Project objectives

The objective is to build an editing environment that helps users write accurate DSL code and understand both source structure and meaning.

### 1.1. Core features

The first version should support opening files, syntax highlighting, parsing, diagnostics, basic completion, and saving files.

### 1.2. Language features

The editor must understand the DSL's grammar, AST, symbols, scopes, and types. Do not rely solely on regex highlighting if semantic support is the goal.

### 1.3. Interactive experience

As users edit source, the editor updates diagnostics and completions keyed to document version. Older results must never overwrite newer state.

### 1.4. Decouple UI from language engine

The parser and semantic analyzer should be an independent library. The UI or language server invokes engine APIs, allowing the same logic to be reused across CLI, IDE, and build tools.

### 1.5. Extensibility

The design should allow adding navigation, formatting, refactoring, previews, and plugins without rewriting the parser.

### 1.6. MVP completion criteria

A user can open a DSL file, see syntax highlighted, receive located errors, get valid property suggestions, and save source without losing edits.

## 2. Defining scope and users

Before writing code, identify whom the editor serves and what tasks they must complete.

### 2.1. Target users

Users may be developers writing DSLs in projects, domain experts editing rules, operators modifying configuration, or DSL learners.

### 2.2. Primary workflow

Example workflow: open project, pick a DSL file, edit declarations, inspect errors, use completion, format the file, and run validation.

### 2.3. File types

Specify file extensions, encoding, line endings, how project roots are detected, and how generated files are handled.

### 2.4. Project model

One file can reference declarations in another file. The editor needs to know which files belong to the workspace and how imports resolve.

### 2.5. MVP non-goals

Do not start with a debugger, visual designer, collaborative editing, or plugin marketplace. These can be added once the language service stabilizes.

### 2.6. Success criteria

Set testable criteria: the parser responds within acceptable latency, diagnostics carry accurate source spans, completion suggests only valid symbols, and the editor never drops edits during concurrent analysis.

## 3. Overall architecture

A DSL editor can be divided into the editing UI, language service, and language core engine.

~~~mermaid
flowchart TD
    A[Editor UI] --> B[Document synchronization]
    B --> C[Language service]
    C --> D[Lexer and parser]
    C --> E[Semantic analyzer]
    C --> F[Symbol index]
    C --> G[Formatter and refactoring]
    D --> H[AST]
    H --> E
    E --> I[Diagnostics and semantic model]
    F --> J[Completion and navigation]
    I --> K[Editor features]
    J --> K
    G --> K
~~~

### 3.1. Editor UI

The UI renders the text buffer, gutter, completion popups, diagnostic markers, outlines, and navigation actions.

### 3.2. Document synchronization

This layer receives edits from the editor, tracks document versions, and forwards change events to the language service.

### 3.3. Language service

The language service provides operations such as parsing, diagnostics, completion, hover, definition, references, and formatting.

### 3.4. Language engine

The engine houses the lexer, parser, AST, symbol resolution, type checking, and validation. This part is reusable outside the editor.

### 3.5. Workspace service

The workspace service manages files, modules, import graphs, configuration, and cross-file symbol indices.

### 3.6. Protocol adapter

The adapter translates requests/responses between the UI and language service. If using LSP, the adapter maps to protocol messages.

### 3.7. Build/preview integration

A separate module can invoke the compiler or interpreter to run full validation, show previews, or generate artifacts.

## 4. Choosing technology and integration approach

There are multiple ways to build an editor. The choice depends on the existing application, implementation language, and how many editors must be supported.

### 4.1. Embedded editor component in an application

A text editor component like Monaco Editor or CodeMirror can be embedded in a web app or desktop shell. The component supplies buffers, selections, decorations, and keyboard handling.

### 4.2. Extension for an existing editor

An extension can be built for an existing IDE or text editor. This leverages built-in UI and workflows, though it depends on host editor APIs.

### 4.3. Language Server Protocol

LSP decouples language intelligence from editors. A single language server can serve multiple protocol-compliant clients.

### 4.4. Custom editor

Building a full text editor from scratch demands heavy effort on selection, IME, accessibility, undo/redo, and performance. Choose this only when the product has specialized UI requirements.

### 4.5. Hybrid approach

An application can embed an editor component and connect to a language server via JSON-RPC. This keeps UI flexible while reusing the engine.

### 4.6. Choose based on team capability

Favor technologies the team can maintain, with good documentation and stable extension APIs. Do not choose based solely on a flashy short demo.

## 5. Designing a grammar for the sample DSL

To build an editor, choose a small language with enough constructs to exercise multiple features.

Illustrative grammar outline:

~~~ebnf
document       = { declaration } ;
declaration    = serviceDecl | modelDecl ;
serviceDecl    = "service" Identifier "{" { serviceMember } "}" ;
serviceMember  = propertyDecl | endpointDecl ;
propertyDecl   = Identifier "=" value ;
endpointDecl   = "endpoint" Identifier "{" { propertyDecl } "}" ;
value          = String | Number | Boolean | Identifier ;
~~~

### 5.1. Keywords

Choose keywords like service, model, endpoint, import, and type. Keywords should have stable semantics.

### 5.2. Identifiers

Define which characters may start an identifier, whether Unicode is supported, and case sensitivity rules.

### 5.3. Literals

Define strings, numbers, booleans, null, durations, or domain-specific literals.

### 5.4. Blocks and delimiters

Specify braces, commas, semicolons, and whether newlines are significant.

### 5.5. Comments

Support single-line or multi-line comments and clarify where they may appear.

### 5.6. Error recovery

The grammar should allow the parser to recover after errors so the editor still understands the rest of the source. Recovery behavior must be kept separate from compilation success.

### 5.7. Grammar versions

If the DSL has multiple language versions, the parser needs the version to apply matching syntax and semantics.

## 6. Lexer and tokenization

The lexer turns source text into a sequence of tokens with types and source spans.

### 6.1. Token types

Basic tokens include keywords, identifiers, strings, numbers, operators, punctuation, comments, whitespace, and end-of-file.

### 6.2. Token spans

Each token retains start/end offsets or a range. Spans form the basis for highlighting, diagnostics, completion context, and navigation.

### 6.3. String escaping

The lexer must handle quotes, backslashes, newline escapes, and Unicode per grammar. Invalid tokens still need spans so the editor can underline them.

### 6.4. Incremental lexing

For large files, the lexer can save checkpoints and re-tokenize only edited regions. An MVP can tokenize the full file first if latency meets targets.

### 6.5. Invalid tokens

Invalid characters should emit diagnostics without crashing the entire language service.

### 6.6. Unicode positions

Editor protocols may express positions in UTF-16 code units, whereas internal lexers may use bytes or Unicode code points. Provide a consistent position conversion layer.

## 7. Parser and AST

The parser builds an Abstract Syntax Tree (AST) from tokens so editor features understand structure.

### 7.1. AST nodes

Each node represents constructs such as ServiceDeclaration, EndpointDeclaration, PropertyAssignment, or LiteralExpression.

### 7.2. Parent-child relationships

The AST preserves parent-child links to determine context. For instance, completion after `=` inside an endpoint block needs to know the property is declared inside an endpoint.

### 7.3. Source spans

Each node should store spans for the declaration and key sub-elements. Spans ensure diagnostics and refactorings edit exact regions.

### 7.4. Error nodes

The parser can emit ErrorNode or MissingToken nodes when source is incomplete. The semantic analyzer must handle these nodes safely.

### 7.5. AST visitors

Visitors let passes like symbol collection, type checking, formatting, and outlines traverse the AST uniformly.

### 7.6. Immutable AST

An immutable AST lets concurrent requests read snapshots safely. When a document changes, construct a new AST or apply incremental tree updates per revision.

### 7.7. Parse results

Parse results should include the AST, token stream, syntax diagnostics, and document revision.

## 8. Document model and editor buffers

An editor buffer represents the open in-memory source state, which may differ from the file on disk.

### 8.1. Document identity

Each document has a stable URI or ID. Do not rely on bare filenames since multiple directories can hold files with the same name.

### 8.2. Document versions

Increment the version whenever content changes. Requests and results must carry the version to detect stale results.

### 8.3. Unsaved changes

The language service should analyze the latest buffer even when the file has not been saved. Never auto-write buffers to disk just to run analysis.

### 8.4. Text change events

Change events can contain full text or ranged edits. If supporting incremental sync, apply edits in exact order and position encoding.

### 8.5. Line maps

Maintain mappings between offsets and line/column pairs to convert source spans into editor ranges efficiently.

### 8.6. Undo/redo

Undo/redo belongs to the editor component. The language service simply receives actual buffer changes and updates the document version.

### 8.7. Closing documents

When a document closes, release snapshots or retain workspace caches according to policy. Do not hold ASTs of closed files indefinitely.

## 9. Syntax highlighting

Syntax highlighting helps users recognize source structure faster.

### 9.1. Lexical highlighting

Start with a TextMate grammar or editor-component tokenizer to color keywords, strings, numbers, comments, and operators.

### 9.2. Semantic highlighting

Semantic highlighting uses symbol/type information to distinguish classes, functions, properties, parameters, enums, and references.

### 9.3. Lexical and semantic layers

Lexical highlighting runs fast without project context. Semantic highlighting is more accurate yet depends on the parser and semantic analysis.

### 9.4. Theme mapping

Define token categories and map them to themes. Never hardcode colors inside the language engine.

### 9.5. Invalid syntax

The editor can mark lexical or syntax errors with decorations. Never let theme colors replace diagnostic messages.

### 9.6. Performance

Highlighting should avoid sending excessive decorations for large files. Limit to visible ranges or use incremental tokenization.

## 10. Diagnostics and error reporting

Diagnostics are the highest-value feature of a language-aware editor.

### 10.1. Syntax diagnostics

Report missing tokens, grammar violations, unclosed blocks, or invalid literals.

### 10.2. Semantic diagnostics

Report unresolved references, duplicate declarations, type mismatches, unsupported properties, or dependency cycles.

### 10.3. Diagnostic fields

A diagnostic should carry code, severity, message, source span, source identity, and optionally related information.

### 10.4. Severity

Distinguish error, warning, information, and hint. Warnings should not block compilation unless policy demands it.

### 10.5. Related information

A duplicate error can point to the first declaration. An unresolved reference can suggest imports or similar symbols.

### 10.6. Debouncing

Running semantic analysis on every keystroke is unnecessary. Debounce briefly, while keeping basic syntax feedback responsive.

### 10.7. Stale diagnostics

Publish diagnostics only for the matching document revision. Older results arriving late must be discarded.

### 10.8. Error recovery

The parser recovers to report multiple errors in one pass, yet compile actions must enforce valid source per policy.

## 11. Code completion

Completion suggests valid keywords, properties, types, symbols, and values at the cursor position.

### 11.1. Context detection

Use tokens, AST path, and semantic scope to determine whether the user is in a declaration, property name, value, or expression position.

### 11.2. Keyword completion

At document top level, suggest service, model, or import. Inside blocks, suggest valid members.

### 11.3. Property completion

After typing an object name or dot, suggest properties based on the object's type.

### 11.4. Symbol completion

Suggest declarations in the current scope and imported modules.

### 11.5. Value completion

For enums or booleans, suggest valid values. For paths or resource references, suggest from the workspace index and permissions.

### 11.6. Completion items

Items can carry label, detail, documentation, sort text, filter text, and text edit. Do not send just a plain replacement string when multi-line blocks must be inserted.

### 11.7. Snippets

Snippets insert common constructs like service blocks or endpoint declarations. Placeholders must land in the right positions so users can keep typing.

### 11.8. Incomplete context

When source fails to parse cleanly, completion can fall back to token context and a partial AST. Avoid overly broad suggestions when semantic info is insufficient.

## 12. Hover and documentation

Hover displays details about the symbol or construct under the cursor.

### 12.1. Symbol documentation

Display description, type, signature, module, and version of a declaration.

### 12.2. Property documentation

Explain meaning, default, allowed values, and examples for a property.

### 12.3. Deprecated information

If a symbol is deprecated, hover should note since version, replacement, removal target, and migration guide.

### 12.4. Type information

For expressions, display inferred types and constraints. This helps users understand why the type checker emitted a diagnostic.

### 12.5. Markdown content

Documentation can support Markdown, yet content from untrusted extensions must be sanitized and bounded.

### 12.6. Hover range

The range should cover the appropriate token or expression. Hover should not flicker as the cursor moves between characters of the same symbol.

## 13. Go to definition, references, and outline

Navigation helps users understand large projects and trace relationships among declarations.

### 13.1. Go to definition

From a reference, locate the corresponding declaration and open the file at its source range.

### 13.2. Find references

Locate all usages of a symbol. Distinguish real references from identically named strings or comments.

### 13.3. Document symbols

Outline displays services, models, endpoints, functions, and declarations in the active file.

### 13.4. Workspace symbols

Search symbols across the whole workspace. Requires an index and filtering by name or kind.

### 13.5. Call hierarchy

If the DSL has functions or rule dependencies, show callers/callees or dependency hierarchies.

### 13.6. Rename

Symbol renaming must update declarations and resolved references without altering unrelated matching text.

### 13.7. Cross-file navigation

The workspace service must resolve imports and module identities. If dependencies are unloaded or files cannot open, return diagnostics or unavailable location cleanly.

## 14. Formatting and code actions

Formatters keep source consistent; code actions fix errors and apply refactorings.

### 14.1. Document formatting

The formatter takes an AST or syntax tree and emits text per style configuration.

### 14.2. Range formatting

Format only the selected region. Ensure structure outside the selection is not altered unexpectedly.

### 14.3. Formatter idempotency

Formatting twice must yield identical output. This property prevents files from continually changing.

### 14.4. Quick fixes

Add imports, fix typos, replace deprecated properties, or insert missing blocks when transformations are unambiguous.

### 14.5. Refactoring

Extracting components, inlining variables, moving declarations, or renaming modules requires the semantic model and updates to related references.

### 14.6. Workspace edits

Multi-file refactorings should be emitted as workspace edits so the editor manages undo and file modifications.

### 14.7. Preview changes

For broad operations, show a diff or preview before applying.

### 14.8. Safe failure

If all references cannot be determined or the workspace is not yet indexed, never perform a partial rename as if it succeeded.

## 15. Semantic analysis and workspace index

Advanced features require understanding DSL meaning beyond a single file.

### 15.1. Symbol collection

Traverse the AST to collect declarations and populate symbol tables.

### 15.2. Scope resolution

Resolve references across local scopes, module scopes, imports, and built-in namespaces.

### 15.3. Type checking

Validate expressions, assignments, function calls, and generic constraints.

### 15.4. Cross-file dependencies

Build a dependency graph across files/modules. When a declaration changes, find consumers needing re-analysis.

### 15.5. Workspace index

Index symbols, imports, types, and source locations so completion/navigation need not scan every file per request.

### 15.6. Index invalidation

File renames, deletions, config changes, or dependency version updates can stale the index. Update incrementally.

### 15.7. Partial workspace

A project may not have all files loaded or may contain broken dependencies. The language service should provide partial state and suitable diagnostics rather than crashing.

### 15.8. Built-in symbols

DSLs often provide built-in types/functions. Give them metadata and documentation matching project symbols for consistent hover/completion.

## 16. Language Server Protocol

LSP is a standard protocol enabling editor clients to talk to language servers over JSON-RPC.

### 16.1. Client and server

The editor is the client sending requests/notifications; the language server processes them and returns responses or publishes diagnostics.

### 16.2. Initialize

Client and server negotiate capabilities like completion, hover, definition, formatting, semantic tokens, and workspace folders.

### 16.3. Document lifecycle

Notifications like didOpen, didChange, didSave, and didClose synchronize document state.

### 16.4. Diagnostics

The server can publish diagnostics when documents or dependencies change.

### 16.5. Completion requests

The client sends document URI and position. The server determines context and returns completion items.

### 16.6. Navigation requests

Definition, references, hover, and document symbols are common requests.

### 16.7. Cancellation

Requests can be cancelled as users keep typing or switch documents. The server should support cancellation and verify revision before publishing.

### 16.8. Position encoding

LSP position encoding must be handled consistently, especially for Unicode and surrogate pairs. Never assume byte offsets equal character indices.

### 16.9. Capability negotiation

Not every client supports every feature. The server should only provide negotiated capabilities.

### 16.10. Transport

LSP commonly runs over stdio or sockets. For local editors, stdio is usually simplest; remote workspaces may need different transports.

## 17. JSON-RPC communication and error handling

When using LSP, JSON-RPC serves as the communication layer between client and server.

### 17.1. Request/response

Requests carry IDs and receive matching responses. Notifications require no response.

### 17.2. Message framing

Over stdio transport, message framing must adhere strictly to protocol. Never print debug logs to stdout if stdout carries protocol traffic.

### 17.3. Error responses

Return proper error codes and messages when requests are invalid or features are unsupported.

### 17.4. Logging

Write logs to stderr or a dedicated file per transport policy. Never mix logs into the protocol stream.

### 17.5. Request timeouts

Heavy operations need timeouts or cancellation. The client should not hang because one completion request takes too long.

### 17.6. Concurrency

The server can receive concurrent requests. Use immutable document snapshots or appropriate locking to prevent race conditions.

### 17.7. Shutdown

Support clean shutdown/exit lifecycle so the editor can close the server cleanly and free resources.

## 18. Incremental analysis and performance

The editor must remain responsive while users edit continuously.

### 18.1. Incremental parsing

Re-parse only affected source regions if the parser supports it. For an MVP, full parsing is acceptable on small files.

### 18.2. Debounce and cancellation

Batch rapid keystrokes and cancel older analysis when a newer revision arrives.

### 18.3. Caching

Cache ASTs, symbol tables, type results, and documentation keyed by full fingerprints.

### 18.4. Workspace indexing

Build background indices and update on file changes. Completion should not scan the entire workspace every time.

### 18.5. Priority

Prioritize completion, hover, and syntax diagnostics. Whole-workspace validation can run in the background.

### 18.6. Large file handling

Bound analysis costs, avoid sending excessive decorations, and consider partial analysis for very large files.

### 18.7. Stale result rejection

Each result carries its document/workspace revision. Discard older results before updating UI.

### 18.8. Metrics

Track p50/p95 latencies for completion, diagnostics, navigation, parse duration, cache hit rates, and memory usage.

## 19. Proposed project structure

Separate modules by responsibility so the engine is reusable and independently testable.

~~~text
dsl-editor/
  language-core/
    lexer/
    parser/
    ast/
    symbols/
    types/
    diagnostics/
  language-service/
    documents/
    workspace/
    completion/
    navigation/
    formatting/
    refactoring/
  language-server/
    protocol/
    handlers/
    transport/
  editor-client/
    syntax/
    commands/
    decorations/
    snippets/
  test-fixtures/
    valid/
    invalid/
    completion/
    navigation/
  examples/
    sample-project/
~~~

### 19.1. language-core

Contains grammar, parser, AST, and semantic analysis. Independent of UI or protocol.

### 19.2. language-service

Provides high-level APIs for diagnostics, completion, navigation, formatting, and workspace operations.

### 19.3. language-server

Translates protocol requests into language-service calls and serializes responses.

### 19.4. editor-client

Contains extensions or UI integration, syntax grammars, snippets, commands, and decorations.

### 19.5. test-fixtures

Stores sample sources and expected diagnostics/completion/navigation results.

### 19.6. examples

Sample projects letting developers test the editor with a realistic DSL.

### 19.7. Shared models

Modules should share source span, document ID, symbol ID, and diagnostic models rather than inventing separate data types.

## 20. Designing the language service API

A clean internal API keeps UI and LSP adapters decoupled from parser internals.

~~~text
interface LanguageService {
    openDocument(uri, text, version)
    changeDocument(uri, edits, version)
    closeDocument(uri)

    getDiagnostics(uri, version)
    getCompletions(uri, position, version)
    getHover(uri, position, version)
    getDefinition(uri, position, version)
    getReferences(uri, position, version)
    formatDocument(uri, options, version)
}
~~~

### 20.1. Document API

Manages open/change/close and revisions. Never let the UI hold a separate copy of source out of sync with the language service.

### 20.2. Query API

Completion and navigation accept URI, position, and version. Results must state clearly which revision was used.

### 20.3. Cancellation

Pass cancellation tokens to expensive operations. The API must define behavior when a token is cancelled.

### 20.4. Result types

Use explicit result states: success, incomplete, cancelled, or error. Do not return ambiguous nulls for every case.

### 20.5. Thread safety

Specify whether APIs are safe for concurrent calls and which objects are immutable. This is crucial for LSP servers.

### 20.6. Testability

Allow injecting filesystem, clock, configuration, and workspace resolvers so tests do not depend on a developer's machine.

## 21. Designing UI and user experience

Language intelligence is only useful when presented clearly inside the editor.

### 21.1. Editor pane

Displays source, line numbers, selection, and cursor. Supports keyboard navigation and accessibility.

### 21.2. Gutter diagnostics

Use gutter markers and inline underlines to flag errors. Hovering a diagnostic shows message and code.

### 21.3. Problems panel

Lists diagnostics by file and severity. Clicking an item moves the cursor to the source span.

### 21.4. Completion popup

Displays labels, types/details, documentation, and snippet insertion. Supports keyboard selection.

### 21.5. Outline

Shows declaration hierarchy in a tree for quick jumping within a file.

### 21.6. Hover panel

Shows signature, documentation, type, and deprecation status.

### 21.7. Status indicator

Can show analyzing, ready, incomplete, or error. Avoid relying solely on color to convey status.

### 21.8. Unsaved indicator

Indicates unsaved buffers and the revision currently analyzed.

### 21.9. Preview panel

For DSLs describing UI, workflows, or deployments, a preview can render the model/plan. The preview should flag when data is invalid or unapplied.

## 22. Workspaces, imports, and project configuration

A real-world editor typically handles multiple files and modules.

### 22.1. Project root

Identify project roots via manifests or configuration files. Do not assume the currently opened folder is always the root.

### 22.2. Import resolution

Resolve imports by search paths, module namespaces, and versions. Diagnostics must point out missing imports.

### 22.3. File watchers

Watch for external file changes outside the editor. Avoid conflicts when buffers hold unsaved changes.

### 22.4. Workspace folders

LSP can support multiple workspace folders. Symbol indices and caches must be namespaced per workspace.

### 22.5. Configuration reload

When project configuration changes, re-evaluate compiler options, plugin lists, and dependency graphs.

### 22.6. Dependency sources

If the DSL uses external packages, the editor can read resolved metadata. Never automatically download and execute plugins merely because a source file contains an import.

### 22.7. Multi-root behavior

Specify whether imports can cross roots and how duplicate module names are handled.

## 23. Formatter and style configuration

Formatters help projects maintain consistent style.

### 23.1. Formatting rules

Define indentation, brace placement, blank lines, quote style, trailing commas, and line width.

### 23.2. Configuration

Style can be configured at project or user level. Define clear precedence and defaults.

### 23.3. Formatter implementation

Can format AST or concrete syntax trees. CSTs preserve comments and trivia better; ASTs require metadata to avoid losing source details.

### 23.4. Comment preservation

The formatter must preserve comments and keep them attached to appropriate nodes. Misplaced comments can ruin documentation meaning.

### 23.5. Idempotency

Formatting once and twice must produce identical results.

### 23.6. Range formatting

Do not corrupt syntax outside the selected range. If the formatter must expand the range, the editor must understand the boundary.

### 23.7. Format on save

Allow toggling per project. Never overwrite files if formatting fails or document revision changed.

## 24. Advanced refactoring and code actions

Once the language service has a semantic model, safe refactorings can be added.

### 24.1. Rename symbol

Find declarations and references by symbol identity, then construct a workspace edit.

### 24.2. Add import

When a reference is unresolved yet the symbol exists in another module, suggest adding the matching import.

### 24.3. Extract declaration

Turn an expression or block into a separate declaration when grammar and scope allow.

### 24.4. Inline declaration

Replace references with the original expression or value. Account for side effects and evaluation counts.

### 24.5. Move declaration

Move a declaration to another module and update imports. Detect circular dependencies.

### 24.6. Deprecated migration

Provide quick fixes from old elements to replacements when the mapping is unambiguous.

### 24.7. Workspace transactions

Multi-file refactorings should apply as a single consistent change. If one file fails to edit, report partial failure rather than claiming completion.

## 25. Preview, validation, and execution

An editor can offer previews or execute the DSL, though interactive analysis must stay separate from side-effecting actions.

### 25.1. Validate command

Run full semantic validation and display diagnostics. Validation should never mutate the project.

### 25.2. Preview model

Display effective configuration, dependency graph, generated output, or deployment plan.

### 25.3. Run command

If the DSL has an interpreter, the editor can dispatch run requests in a restricted environment.

### 25.4. Dry run

For deployment DSLs, dry runs build plans without applying resources. Users must clearly know whether preview causes side effects.

### 25.5. Confirmation

High-impact actions like deploy or delete require permissions and confirmation per application policy.

### 25.6. Output panel

Display results, warnings, and errors with correlation IDs. Never print secrets in output.

### 25.7. Cancellation

Allow cancelling long builds/previews/runs. The server must stop or mark requests cancelled with clear semantics.

## 26. Security and reliability

Editors can open untrusted files, load extensions, and invoke language servers. Protect both UI and backend.

### 26.1. Untrusted projects

Opening a project does not mean permitting tasks or plugins to execute. Require trust decisions before running code.

### 26.2. Parser resource limits

Cap file sizes, nesting depths, AST node counts, and parse durations to prevent resource exhaustion.

### 26.3. Plugin isolation

Plugins can run in separate processes or sandboxes with least privilege.

### 26.4. Path safety

Never allow imports, formatters, or generated outputs to write outside permitted workspaces.

### 26.5. Secret protection

Do not log full sources or environments. Secret references must be redacted in hovers, diagnostics, and previews.

### 26.6. Protocol validation

Validate JSON-RPC request shapes, document URIs, positions, and payload sizes. Never assume clients send valid data.

### 26.7. Safe previews

Previews must never execute real deployments or call unauthorized endpoints.

### 26.8. Crash isolation

A parser bug or plugin crash must not bring down the editor UI. The language server can restart and restore document state per policy.

## 27. Testing the editor tool

Testing must cover the engine, protocol, and editor experience.

### 27.1. Lexer/parser unit tests

Test tokens, ASTs, source spans, error recovery, and grammar boundaries.

### 27.2. Semantic tests

Test symbol resolution, type checking, imports, and diagnostics.

### 27.3. Completion tests

Fixtures with cursor markers verifying item lists, details, and text edits in every context.

### 27.4. Navigation tests

Test definitions and references across files, namespaces, and imports.

### 27.5. Formatter tests

Use golden outputs and idempotency tests. Check comments, strings, and line endings.

### 27.6. LSP protocol tests

Send initialize, open, change, completion, diagnostics, and shutdown, verifying message shapes and capabilities.

### 27.7. Stale result tests

Create two document revisions and let the older request finish after the newer one. Stale results must not be published.

### 27.8. Integration tests

Open a sample project through the editor client and test workflows from file open through completion and diagnostics.

### 27.9. Performance tests

Measure parse latency, completion latency, workspace indexing, and memory on large projects.

### 27.10. Accessibility tests

Test keyboard-only workflows, screen reader labels, contrast, and non-color-only state indicators.

### 27.11. Security tests

Test untrusted projects, oversized files, deep nesting, malformed URIs, path traversal, and unauthorized plugins.

### 27.12. Cross-platform tests

If the editor supports Windows, macOS, and Linux, test paths, line endings, process launching, and file watchers on each platform.

## 28. Phased implementation roadmap

Breaking the project into small milestones keeps a working editor available throughout.

### 28.1. Phase 1: Language core

Build the lexer, parser, AST, and syntax diagnostics. Write a parse/validate CLI to test the engine independently.

### 28.2. Phase 2: Editor integration

Integrate a text editor component and syntax highlighting. Support opening/saving DSL files.

### 28.3. Phase 3: Diagnostics

Wire the parser and semantic analyzer to display errors at source spans. Add document versioning and basic cancellation.

### 28.4. Phase 4: Completion and hover

Build context detection, symbol tables, and documentation providers.

### 28.5. Phase 5: Navigation

Add definition, references, outline, and workspace index.

### 28.6. Phase 6: LSP

Place the language service behind a protocol adapter for reuse across editors.

### 28.7. Phase 7: Formatting and refactoring

Add formatter, rename, and quick fixes backed by the semantic model.

### 28.8. Phase 8: Preview and tooling

Add validation commands, model previews, dependency views, and controlled execution integration.

### 28.9. Phase 9: Hardening

Test performance, security, cancellation, recovery, packaging, and cross-platform behavior.

## 29. Editor usage workflow example

Suppose a user opens a service DSL file and enters:

~~~text
service orderApi {
    replicas = "three"
    port = 8080
}
~~~

### 29.1. Syntax highlighting

The editor colors keyword `service`, identifier `orderApi`, property `replicas`, and the string literal.

### 29.2. Parsing

The parser builds a ServiceDeclaration with two PropertyAssignments. Structure can be syntactically valid even when a value has the wrong type.

### 29.3. Semantic validation

The type checker detects that `replicas` expects Integer yet received String.

### 29.4. Diagnostics

The editor displays an error on `"three"`, for example: Expected Integer for property replicas.

### 29.5. Completion

The user deletes the value and triggers completion; the editor suggests valid Integer values or expressions.

### 29.6. Hover

Hovering over `replicas` displays type Integer, default, and valid range.

### 29.7. Quick fix

If a deterministic conversion exists, the tool can suggest fixing the literal. For `"three"`, do not guess `3` if semantics are unspecified.

### 29.8. Preview

Once source is valid, the user previews the effective service model or deployment plan without applying changes.

## 30. Evaluation and improvement criteria

After reaching MVP, evaluate based on real usability rather than merely counting features.

### 30.1. Correctness

Do diagnostics, completion, and navigation match source semantics?

### 30.2. Latency

Do completion and diagnostics respond quickly enough on representative projects?

### 30.3. Reliability

Does the editor preserve document state when the server restarts or requests cancel?

### 30.4. Usability

Can users discover properties, understand diagnostics, and know how to fix errors?

### 30.5. Maintainability

Is the language core independent of UI, backed by test fixtures and stable APIs?

### 30.6. Extensibility

Can a keyword, type, or backend be added without editing many unrelated layers?

### 30.7. Compatibility

Do the editor and language server work across supported DSL versions and clients?

### 30.8. Security

Can an untrusted project cause the editor to run code, read secrets, or access unauthorized filesystem paths?

### 30.9. Feedback loop

Gather feedback on completion quality, false diagnostics, and missing features to prioritize improvements.

## 31. Common mistakes

### 31.1. Relying solely on regex for everything

Regex suffices for initial syntax coloring yet fails to understand scopes, types, and nested structures. Completion and navigation need a parser/semantic model.

### 31.2. Mixing the parser with UI

Coupling the parser to an editor component prevents reuse in CLI, build tools, and tests. Keep the language core independent.

### 31.3. Not managing document versions

Stale analysis can overwrite newer diagnostics. Attach revisions to every request and result.

### 31.4. Not handling incomplete source

Users are frequently mid-edit. The parser needs error recovery and the language service must return controlled partial results.

### 31.5. Context-blind completion

Suggesting every keyword everywhere makes completion unhelpful. Determine context from syntax and semantic scope.

### 31.6. Not checking Unicode positions

Faulty offsets misalign diagnostics and edits, especially around emojis or characters outside the Basic Multilingual Plane.

### 31.7. Running synchronous analysis on the UI thread

Large files can freeze the editor. Run heavy tasks in the background, support cancellation, and prioritize interactivity.

### 31.8. Not separating protocol logs

Logging to stdout when using stdio LSP breaks framing and drops server connections.

### 31.9. Executing projects on open

Projects may be untrusted. Opening and analyzing files must be separated from permission to run plugins, tasks, or deployments.

### 31.10. Formatter dropping comments

An AST formatter lacking trivia tracking can delete or misplace comments. Use a CST or explicit comment attachment.

### 31.11. Renaming via text search

Text search can alter unrelated strings or comments. Renaming requires symbol resolution.

### 31.12. Not testing on large projects

An editor fast on one small file may crawl on a multi-module workspace. Benchmark with representative projects.

## 32. Principles for building a DSL editor

A good editor tool places language semantics at its core and delivers fast, reliable feedback.

### 32.1. Build an independent language core

Lexer, parser, AST, symbol table, and type checker must not depend on UI or protocol.

### 32.2. Use consistent source spans

Every token, AST node, and diagnostic must carry source locations convertible accurately to editor positions.

### 32.3. Start with a useful MVP

Prioritize syntax highlighting, diagnostics, completion, and open/save before advanced features.

### 32.4. Separate lexical and semantic features

Lexical coloring runs fast; semantic highlighting, completion, and navigation use the semantic model.

### 32.5. Manage revisions

Document versioning, cancellation, and stale-result rejection are foundational requirements of interactive editors.

### 32.6. Use LSP when multiple clients are needed

LSP decouples the language server from editors and enables reuse of language intelligence.

### 32.7. Support incomplete source

Error recovery lets users keep working while files temporarily contain errors.

### 32.8. Keep the UI responsive

Run background analysis, debounce sensibly, cache, and apply incremental updates. Never let stale requests block new ones.

### 32.9. Use the semantic model for refactoring

Rename, references, and code actions must rely on symbol identity and type information.

### 32.10. Protect against untrusted projects

Enforce parse limits, avoid auto-running plugins, validate paths, and grant capabilities only upon explicit user action.

### 32.11. Test across protocols and workflows

Combine unit, fixture, LSP protocol, integration, performance, accessibility, and security tests.

### 32.12. Measure before optimizing

Track latency, memory, indexing cost, and cancellation waste on representative projects.

### 32.13. Documentation and onboarding

Provide installation guides, language server configuration, supported features, troubleshooting, and example projects.

## 33. Key terminology

| Term | Meaning |
|---|---|
| DSL Editor | Editing tool with awareness of the DSL language |
| Language Core | Core lexer, parser, AST, and semantic analysis |
| Language Service | API providing diagnostics, completion, hover, and navigation |
| Language Server | Process providing language features over a protocol |
| LSP | Language Server Protocol connecting editors and language servers |
| JSON-RPC | Request/response protocol commonly used in LSP |
| Text Buffer | Contents of a document currently open in the editor |
| Document Version | Revision number of document contents |
| Lexer | Component converting source into tokens |
| Token | Lexical unit such as keyword, identifier, or literal |
| Parser | Component building an AST from tokens |
| AST | Abstract syntax tree of source |
| Source Span | Start/end location of a token or node in source |
| Semantic Analysis | Resolving names, checking types, and semantic constraints |
| Symbol Table | Structure storing declarations and scopes |
| Diagnostics | Errors, warnings, and analysis information |
| Code Completion | Suggesting constructs or symbols at the cursor position |
| Hover | Information about the symbol or expression under the cursor |
| Go to Definition | Navigating to a symbol's declaration |
| Find References | Finding all usages of a symbol |
| Document Symbols | Outline of declarations in a file |
| Semantic Tokens | Token classification based on the semantic model |
| Code Action | Fix or refactoring action |
| Formatter | Component standardizing source layout |
| Workspace Index | Index of symbols and dependencies across files |
| Incremental Analysis | Updating only affected parts of analysis |
| Cancellation | Aborting requests that are no longer needed |
| Stale Result | Result belonging to an older document/workspace revision |
| Completion Item | One choice in the suggestion list |
| Source Mapping | Linking generated output or diagnostics to DSL source |
| Error Recovery | Mechanism letting the parser continue after errors |
| Preview | Rendering a model or plan without applying changes |
| Capability Negotiation | Exchanging features supported by client and server |
| Workspace Edit | Structured change across one or more files |
| Test Fixture | Sample source and data used to test the editor |

Building an editor tool is a project combining linguistics, compiler engineering, and developer experience. A genuinely useful editor does more than colorize source—it must understand ASTs, symbols, types, scopes, and revisions to provide accurate diagnostics, completion, navigation, and refactoring. By decoupling the language core from UI, managing document snapshots, using LSP when targeting multiple clients, and testing both protocols and real workflows, the tool can grow from a small editor into a reliable environment for working with a DSL.
