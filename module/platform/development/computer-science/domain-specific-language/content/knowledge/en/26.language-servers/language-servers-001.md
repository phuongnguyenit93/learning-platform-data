# Role of the Language Server Protocol (LSP)

Domain-Specific Languages (DSLs) typically have their own syntax and rules. DSL authors need assistance when typing code, finding errors, looking up definitions, renaming components, or understanding the meaning of an expression. If every editor had to implement all of these features independently for each DSL, the development and maintenance cost would be enormous.

The **Language Server Protocol (LSP)** is a protocol that standardizes how an editing tool communicates with a language-aware process. That process is commonly called a language server. The editor sends document information, cursor positions, and assistance requests; the language server analyzes the document and returns diagnostics, completion suggestions, type information, definitions, references, and many other results.

For DSLs, LSP creates a clear boundary between language understanding and the user interface. A DSL compiler or parser can be used inside the language server, while multiple different editors share a single protocol to provide a consistent experience. LSP does not replace the compiler, parser, or type system; it specifies how those capabilities are delivered to development tools.

## 1. What is the Language Server Protocol?

### 1.1. Concept

LSP is a message-exchange protocol between:

- **Language client:** the component integrated into an editor or IDE. The client manages the UI, open documents, cursor position, and displaying results.
- **Language server:** a process that understands a language. The server analyzes documents, builds a semantic model, and returns results in response to client requests.

For example, when a user places the cursor on a name in a DSL file and requests information, the client sends a hover request. The server resolves the name, determines the corresponding type or declaration, and returns content for the editor to display.

### 1.2. What problem does LSP solve?

Before LSP, a language tool typically had to integrate separately with each editor. Each editor had its own API, event model, and result format. With many DSLs and many editors, the number of integrations to maintain grew rapidly.

LSP standardizes the communication layer:

~~~text
                 +----------------------+
                 |   DSL Language       |
                 |   Server             |
                 +----------+-----------+
                            |
                         LSP / JSON-RPC
                            |
             +--------------+--------------+
             |              |              |
       +-----v----+   +-----v----+   +-----v----+
       | Editor A |   | Editor B |   | Editor C |
       +----------+   +----------+   +----------+
~~~

A single language server can serve multiple LSP-capable clients. An editor can also connect to multiple servers for different languages.

### 1.3. LSP is not a compiler

LSP does not define a grammar, data types, name resolution rules, or how a DSL executes. It defines the messages that allow a client to request those language services.

For example:

- The parser determines the syntactic structure of a document.
- The name resolver finds the declaration that a name refers to.
- The type checker determines the type of an expression.
- LSP specifies how the client requests definition, hover, or diagnostics, and how the server returns results.

A server can use an existing compiler, a parser library, or a custom analyzer. What matters is that results are translated into valid LSP structures.

### 1.4. LSP and language server

LSP is the protocol; a language server is an implementation that uses the protocol. A server may support the full feature set or only a subset of features. The client and server negotiate capabilities to avoid calling features that the other side does not support.

## 2. Client-server architecture

### 2.1. Responsibilities of the language client

The client typically handles:

- Opening, editing, saving, and closing documents.
- Sending document contents or changes to the server.
- Sending requests based on cursor position or selection.
- Displaying errors, warnings, and informational messages.
- Displaying completion lists, hover popups, and signature help.
- Applying text edits or workspace edits once accepted by the user.
- Managing the server process and connection lifecycle.
- Translating protocol messages into UI interactions.

The client does not necessarily need to understand the detailed semantics of the DSL. It needs to know how to interpret LSP results.

### 2.2. Responsibilities of the language server

The server typically handles:

- Managing workspaces and documents.
- Parsing the DSL syntax.
- Building an AST or document model.
- Resolving names and imports.
- Checking types and domain constraints.
- Producing diagnostics.
- Finding completions, definitions, references, and symbols.
- Generating code actions and edits.
- Watching file or configuration changes if supported.
- Managing caches and background work.

The server can be divided into internal components such as a document manager, parser, semantic model, indexer, and feature providers.

### 2.3. Compiler and language server can share a core

A good architecture typically shares a common frontend:

~~~text
                    +------------------+
                    | DSL Core         |
                    | Lexer / Parser   |
                    | Resolver / Types |
                    +--------+---------+
                             |
              +--------------+--------------+
              |                             |
       +------v-------+              +------v-------+
       | Compiler CLI |              | LSP Server   |
       +--------------+              +--------------+
              |                             |
        Build artifact                 Editor features
~~~

By sharing the parser and semantic model, the compiler and language server can produce consistent results. If the two components implement separate analysis logic, they may disagree on errors, types, or how names are resolved.

### 2.4. One server for multiple workspaces

A single server process may serve one or multiple workspace folders depending on client and server capabilities. The server must manage index scope, configuration, dependencies, and access permissions per workspace.

It should not assume all open documents belong to the same project or use the same schema.

## 3. Underlying protocol: JSON-RPC

### 3.1. JSON-RPC 2.0

LSP uses a message model based on JSON-RPC 2.0. There are three primary message types:

- Request: has `method`, `params`, and `id`; the receiver must return a response.
- Response: contains the matching `id` along with `result` or `error`.
- Notification: has `method` and `params` but does not require a response.

Conceptual request example:

~~~json
{
  "jsonrpc": "2.0",
  "id": 7,
  "method": "textDocument/hover",
  "params": {
    "textDocument": {
      "uri": "file:///workspace/rules/discount.dsl"
    },
    "position": {
      "line": 4,
      "character": 18
    }
  }
}
~~~

Actual messages in LSP are typically framed with a `Content-Length` header according to the transport. The example above only illustrates the JSON payload.

### 3.2. Requests and notifications

Requests are appropriate when the client needs a result such as hover, completion, or definition. Notifications are appropriate when the client announces that a document has changed or the server pushes diagnostics.

The server must not return a response for a notification because notifications do not have a request id.

### 3.3. Responses and protocol errors

A response can contain `result` or `error`. LSP defines a number of JSON-RPC error codes as well as specific codes for situations such as a cancelled request or an unsupported method.

A DSL analysis error should not be represented as a transport error. A syntactically invalid document is still valid input for the protocol; the server should return diagnostics instead of closing the connection.

### 3.4. Transport

Common transports include:

- Standard input/output (stdio): the editor launches the server as a child process and communicates over stdin/stdout.
- Socket or network connection: the client and server communicate over a configured channel.

Stdio is common in desktop environments because it is simple and does not require opening a network port. If sockets are used, authentication, bind addresses, and access permissions must be controlled.

### 3.5. Message framing

LSP's stdio transport uses headers such as `Content-Length` to specify the byte length of the JSON payload:

~~~text
Content-Length: 72

{"jsonrpc":"2.0","method":"initialized","params":{}}
~~~

The length is measured in bytes of the payload according to the transport specification, not the number of visible characters. The server must read the full headers, determine the length, read the exact number of bytes, and only then parse the JSON.

### 3.6. Stdout and stderr

When using stdio, stdout is reserved for LSP messages. Regular logs should be written to stderr or a dedicated logging system. Printing logs arbitrarily to stdout can cause the client to misinterpret logs as protocol messages and lose the connection.

## 4. Lifecycle of a language server

### 4.1. Initialization

The client sends an `initialize` request containing information about:

- Process or client identity.
- Root URI or workspace folders.
- Client capabilities.
- Initialization options.
- Version or relevant environment information.

The server returns server capabilities and server version information if available.

### 4.2. initialized

After receiving the `initialize` response, the client sends the `initialized` notification. This marks that protocol initialization is complete and the server may begin activities consistent with the negotiated capabilities.

### 4.3. Normal operation

During the active phase, the client and server exchange:

- Notifications about document changes.
- Requests for completion, hover, definition, and other features.
- Diagnostics, progress, and notifications from the server.
- Configuration or workspace changes.

### 4.4. Shutdown

When the client wants to end the session, it sends a `shutdown` request. The server finishes or cancels necessary work and returns a response. Afterward, the client sends an `exit` notification to terminate the process according to the protocol lifecycle.

### 4.5. Lifecycle diagram

~~~mermaid
sequenceDiagram
    participant C as Language Client
    participant S as Language Server
    C->>S: initialize(capabilities, workspace)
    S-->>C: InitializeResult(server capabilities)
    C->>S: initialized
    C->>S: textDocument/didOpen
    C->>S: textDocument/hover
    S-->>C: Hover result
    S-->>C: publishDiagnostics
    C->>S: shutdown
    S-->>C: null result
    C->>S: exit
~~~

The server must handle `shutdown` and `exit` properly so the editor does not leave orphaned processes behind.

## 5. Capability negotiation

### 5.1. Why are capabilities needed?

Not every client or server supports every feature. A client might support semantic tokens but not certain completion item kinds; a server might support definition but not yet implement rename.

Capabilities allow both sides to announce what they support before using a feature.

### 5.2. Client capabilities

The client sends its capabilities in the `initialize` request. They can describe:

- Support for displaying diagnostics.
- Completion item kinds and snippets.
- Support for Markdown in hover.
- Support for semantic token modifiers.
- Support for workspace edits.
- Ability to handle progress and partial results.
- Supported position encodings.

The server must inspect capabilities instead of assuming the client always supports every result format.

### 5.3. Server capabilities

The server returns capabilities such as:

- Text document synchronization.
- Completion provider.
- Hover provider.
- Definition provider.
- References provider.
- Rename provider.
- Code action provider.
- Document symbol provider.
- Semantic tokens provider.
- Formatting provider.
- Workspace symbol provider.

Some capabilities can be dynamically registered after initialization if supported by the protocol and client.

### 5.4. Static and dynamic registration

Static registration advertises capabilities in the initialize result. Dynamic registration allows the server to register or unregister certain features at runtime, for example enabling a file watcher only when the workspace has a corresponding configuration.

If the client does not support dynamic registration for a feature, the server must declare it statically or omit the feature.

### 5.5. Do not advertise incomplete features

If a server advertises a rename provider but cannot produce safe edits for all valid symbols, users may encounter partial or broken changes. Capabilities should accurately reflect the actual level of support.

## 6. Document synchronization

### 6.1. Open documents are the current source of truth

When a user opens a DSL file, the client notifies the server with `textDocument/didOpen`, including the URI, `languageId`, `version`, and text content.

The server usually keeps this content in memory. When an open document has unsaved changes, the content in the editor may differ from the file on disk. LSP features need to operate on the open version sent by the client.

### 6.2. didChange

When the user types or deletes text, the client sends `textDocument/didChange`. Depending on the synchronization mode, the notification may contain:

- The entire new content.
- One or more text edits describing the changed regions.

With incremental synchronization, the server must apply edits in the exact order and for the exact version.

### 6.3. Document version

Each synchronized document typically has a version managed by the client. The server should store the current version to avoid applying stale analysis results to a newer document.

For example, the server starts analyzing version 10, but while processing, the client sends version 11. Diagnostic results from version 10 may already be outdated and should not overwrite the new state.

### 6.4. didSave and didClose

`didSave` notifies that the document has been saved. The server can use this event to run checks that depend on the file on disk or synchronize with build tools.

`didClose` notifies that the document is no longer open. The server can release the temporary in-memory content and fall back to reading the file from disk, depending on its document management model.

### 6.5. Full and incremental sync

| Mode | Content sent | Advantages | Cost |
|---|---|---|---|
| Full | Entire new text | Easy to implement, little edit state | High bandwidth and processing cost for large files |
| Incremental | Changed ranges | Efficient for large documents | Must apply ranges and versions accurately |

The server advertises the synchronization mode in its capabilities. The client must follow that mode.

### 6.6. Range and position

LSP represents positions using `line` and `character`. The interpretation of `character` depends on the negotiated position encoding. UTF-16 is the default compatibility mode in many versions and implementations; newer LSP versions allow negotiating other encodings if both sides support them.

A Unicode character may occupy multiple code units or bytes. The server needs to convert accurately between the parser's internal offsets and the positions used by LSP.

### 6.7. Unsaved documents and files outside the workspace

The client may open an unsaved document or a document located outside the workspace. The server must define a support policy and not assume every URI corresponds to an existing file on disk.

## 7. Diagnostics

### 7.1. What are diagnostics?

Diagnostics are information about errors, warnings, or potential issues in a document. For a DSL, they can originate from:

- Lexer and parser.
- Name resolution.
- Type checking.
- Domain constraint validation.
- Import and dependency checks.
- Linters or style rules.

### 7.2. publishDiagnostics

In the push model, the server sends the `textDocument/publishDiagnostics` notification to the client. A diagnostic typically contains:

- Range in the document.
- Severity.
- Error code.
- Source or name of the reporting tool.
- Message.
- Related information, if available.
- Tags or additional data, if supported.

Example:

~~~json
{
  "range": {
    "start": { "line": 4, "character": 12 },
    "end": { "line": 4, "character": 22 }
  },
  "severity": 1,
  "code": "DSL_UNKNOWN_FIELD",
  "source": "dsl-language-server",
  "message": "Property discountRate not found on type Customer"
}
~~~

Ranges use 0-based indexing according to the LSP model. The example only illustrates the diagnostic structure.

### 7.3. Push diagnostics

The server pushes diagnostics automatically when a document changes or when a dependency causes analysis results to change. This model is familiar and straightforward for small documents or servers with suitable update mechanisms.

### 7.4. Pull diagnostics

Newer LSP versions support the pull diagnostics model, in which the client requests diagnostics when needed. This approach can be suitable for large workspaces, cacheable results, or servers that want to control computation load.

The server can return full results or report that results are unchanged based on a `resultId`. With workspace diagnostics, the client can request results across multiple documents.

### 7.5. Choosing push or pull

The choice depends on the protocol version, client capabilities, workspace size, and how the server manages state. The server must advertise the appropriate capability and avoid mixing the two models inconsistently.

### 7.6. Clearing old diagnostics

When a document no longer has errors, the server must send a new diagnostics state or an empty list according to the active mechanism. Otherwise, the editor may continue displaying old errors.

### 7.7. Avoiding stale diagnostics

Asynchronous analysis results must be associated with a document version or internal revision. Before publishing, the server checks whether the results still correspond to the latest version.

### 7.8. Related information

An error can relate to multiple locations. For example, a reference to an invalid field can link to the nearest schema declaration or import location. Related information helps the editor navigate to the relevant source.

## 8. Code completion

### 8.1. Purpose

Completion suggests valid names, keywords, functions, types, or values at the cursor position. This is one of the most important features of a language server.

### 8.2. Context-aware completion

In a DSL:

~~~text
rule GoldCustomer {
    when customer.
}
~~~

After the dot, the server can suggest properties of the `Customer` type such as `tier`, `name`, or `email`. If the user is at a position requiring an operator, the server can suggest appropriate comparison operators.

Completion should rely on the incomplete AST, scope, inferred types, and domain schema.

### 8.3. Completion item

A completion item can contain:

- Display label.
- Kind such as function, field, class, keyword, or variable.
- Detail or documentation.
- Insert text.
- Text edit.
- Sort text and filter text.
- Commit characters.
- Custom data for resolving details later.

### 8.4. Snippets

The server can provide snippets for DSL constructs:

~~~text
rule RuleName {
    when condition
    then action
}
~~~

The client needs to support snippet syntax to place placeholders and navigate between tab stops.

### 8.5. Completion resolve

Initially, the server can return a compact list. When the user selects or focuses an item, the client sends `completionItem/resolve` to fetch documentation or additional details.

This helps reduce payload size when there are many suggestions.

### 8.6. Incomplete completion

For large suggestion sets, the server can mark the list as incomplete so the client sends follow-up requests as supported by the protocol. The server must use the context and previously returned data to handle this consistently.

### 8.7. Invalid suggestions

Not every symbol in the workspace should be suggested at every position. A position expecting a data type should prioritize types; an expression position needs values or appropriate functions; a module position needs importable namespaces.

## 9. Hover and signature help

### 9.1. Hover

Hover returns information about the symbol or expression at the cursor position:

- Symbol name and kind.
- Data type.
- Function signature.
- Documentation.
- Determinable values or metadata.
- Declaration location or source module.

For example, when hovering over `order.total`, the server might return:

~~~text
total: Money

Total amount of the order before shipping fees are applied.
~~~

### 9.2. Markdown and hover content

LSP allows returning markup content, typically plaintext or Markdown depending on capabilities. The server must advertise supported formats and avoid sending HTML or unsafe content outside client rules.

### 9.3. Signature help

When the user types:

~~~text
calculateTax(order.total, )
~~~

Signature help can display:

~~~text
calculateTax(amount: Money, region: Region): Money
                         ^ region
~~~

The server determines matching overloads and the parameter currently being entered. The client can display the overload list, active signature, and active parameter.

### 9.4. Distinguishing hover and signature help

Hover explains a symbol at a position. Signature help focuses on a function signature in the context of entering arguments. The same semantic model can serve both, but the returned data differs.

## 10. Source code navigation

### 10.1. Go to Definition

Definition lets users jump from a reference to where it is declared. With:

~~~text
applyDiscount(order, 0.15)
~~~

the user can request to open the definition of `applyDiscount`.

The server needs to resolve the name in the current scope and return the appropriate location or link.

### 10.2. Declaration and Type Definition

Depending on the client and capabilities, the server can provide:

- Declaration: where a symbol is declared.
- Type Definition: where the type of an expression or variable is defined.
- Implementation: where an interface or abstraction is implemented.

These features are useful when a DSL allows modules, interfaces, or external functions.

### 10.3. Find References

References finds all locations referencing a symbol. The server can search within the current document or across the entire workspace depending on the request and index.

### 10.4. Document Symbols

Document symbols provide the structural tree of a document:

~~~text
discounts.dsl
  Rule MemberDiscount
    Condition
    Action
  Rule FreeShipping
    Condition
    Action
~~~

The editor uses this information for outlines, breadcrumbs, and in-file navigation.

### 10.5. Workspace Symbols

Workspace symbols search for symbols across multiple files or modules. The server typically needs an index for fast querying while supporting filtering by name.

### 10.6. Call hierarchy and type hierarchy

If the server has a sufficiently rich semantic model, it can provide call hierarchy or type hierarchy so users can explore function call relationships and inheritance. These features require accurate indexing and dependency handling.

## 11. Rename and refactoring

### 11.1. Rename symbol

Rename allows renaming a symbol and updating all related references. The server needs to:

1. Identify the symbol at the selected position.
2. Validate that the new name is valid.
3. Find all references that need updating.
4. Check for conflicts within scopes and namespaces.
5. Build a `WorkspaceEdit` containing the necessary changes.

### 11.2. Why can't we just do string replacement?

When renaming `customer`, we must not replace every string containing the word `customer`. There could be comments, string literals, or other symbols with the same name in separate scopes.

Rename must rely on symbol identity and name resolution, not just text search.

### 11.3. Prepare rename

The server can provide `prepareRename` to verify that a position can be renamed and return a range or placeholder before the client requests the change.

### 11.4. WorkspaceEdit

A `WorkspaceEdit` can contain text edits for one or multiple documents. The client applies the changes according to its own mechanism and may show a confirmation prompt to the user.

### 11.5. Code actions

Code actions provide context-sensitive fixes and operations:

- Adding a missing import.
- Renaming a misspelled field.
- Adding a required value.
- Converting types explicitly.
- Generating a function skeleton.
- Fixing syntax based on a diagnostic.

Code actions can be attached to diagnostics or appear based on the cursor range.

### 11.6. Safe refactoring

Refactoring can modify multiple files. The server must check write permissions, name conflicts, document versions, and the ability to update the entire workspace. If consistent edits cannot be guaranteed, it should reject the operation or offer a preview instead of returning partial results.

## 12. Formatting and document support features

### 12.1. Document formatting

Formatting standardizes the entire document according to the DSL's style:

- Indentation.
- Whitespace.
- Line breaks.
- Brace placement.
- Alignment or layout depending on the formatter.

The server returns a list of `TextEdit`s; the client applies them to the document.

### 12.2. Range formatting

Range formatting formats only a specific region. It is useful when a user wants to clean up a block without altering other parts of the file.

### 12.3. On-type formatting

Some clients can request formatting when the user types characters such as a closing brace or newline. The server needs to respond quickly so typing is not slowed down.

### 12.4. Folding ranges

Folding allows collapsing rule, function, schema, or workflow blocks. The server returns collapsible ranges.

### 12.5. Selection ranges

Selection ranges describe nested selections from a token to an expression, statement, and block. The editor can expand the selection according to the language structure.

### 12.6. Document links

If the DSL supports imports or document references, the server can provide document links so the client can open the corresponding file or resource.

### 12.7. Code lens

Code lens displays actions or information anchored above a piece of code, such as reference counts, test status, or a command to run a rule. Content must be computed from reliable data and can be resolved when needed by the user.

### 12.8. Inlay hints

Inlay hints insert small annotations inside the editor without changing the source, such as inferred types or parameter names:

~~~text
let total = calculateTax(order)  // inferred: Money
~~~

Hints should be concise, helpful, and not clutter the UI.

### 12.9. Semantic tokens

Semantic tokens provide semantic classification for tokens such as class, function, property, enum member, or variable. They allow the editor to highlight code based on symbol resolution rather than grammar alone.

The server can support full, range, or delta semantic tokens depending on capabilities. Deltas help send less data when only part of a document changes.

## 13. Workspace and project model

### 13.1. Workspace folders

A workspace may contain one or more folders. The server needs to know the scope of each folder, DSL configuration, and dependencies.

### 13.2. Configuration

The client can send configuration to the server, or the server can read project configuration files. Example:

~~~json
{
  "dsl": {
    "languageVersion": "2",
    "schemaPaths": ["schemas"],
    "strictTypes": true
  }
}
~~~

The server must determine the authoritative configuration source and update analysis when configuration changes.

### 13.3. Workspace configuration

LSP has mechanisms for the server to request configuration from the client. The server should not assume the client supports every form of configuration request; it must check capabilities and have an appropriate fallback.

### 13.4. File watching

The server may need to know when schema files, modules, or dependencies change even if those files are not open. Workspace file operations or file watchers can be used depending on client capabilities.

### 13.5. Indexing

To support references and workspace symbols, the server can index documents in the workspace. The index needs to be updated when files are changed, added, deleted, or renamed.

### 13.6. Multi-root and dependency graph

If multiple workspace folders are open simultaneously, the server must avoid mixing symbols that share a name but belong to different projects. A dependency graph must determine which modules are visible from which documents.

### 13.7. Unopened files

The server may need to read unopened files to resolve imports or find references. Reading must respect configured roots and permissions, avoiding scanning the entire disk outside the workspace.

## 14. Advanced features and handling long-running tasks

### 14.1. Cancellation

A user may continue typing or move the cursor while a request is running. The client can send a cancellation notification for a request with a specific id.

The server should check the cancellation token during long-running work such as workspace search, indexing, or semantic analysis. There is no need to continue computing results the client no longer needs.

### 14.2. Progress

The server can report progress for long tasks such as workspace indexing or schema loading. The client can display a progress indicator if supported.

### 14.3. Partial results

For large result sets, some requests support returning data incrementally in chunks. The server can send partial results so the client can display them early instead of waiting for the entire workspace to be processed.

### 14.4. Debounce and coalesce

When the user types rapidly, the server can coalesce multiple changes or delay analysis briefly to avoid running the parser continuously. However, document synchronization must be preserved without losing edits.

### 14.5. Caching

The server can cache ASTs, symbol indexes, type information, and completion results. Cache keys need to include document version and relevant dependency/configuration revisions.

### 14.6. Background indexing

The server can index the workspace in the background after `initialize`. Features that depend on the index should return partial results or an in-progress status rather than hanging the editor while waiting for the entire project.

## 15. Designing a language server for a DSL

### 15.1. Reusing the parser and compiler core

If the DSL already has a compiler, its lexer, parser, resolver, type checker, and semantic model should be reused. The language server translates results from the core into LSP structures.

### 15.2. Supporting incomplete documents

While typing, files often lack closing braces or have only partial expressions. A parser serving LSP needs error recovery and the ability to produce a partial AST so completion, hover, and diagnostics continue to work.

### 15.3. Versioned analysis

Every open document should have a version state. Async results must be checked before publishing so results from stale content are not displayed.

### 15.4. Separating the document model and workspace model

The document model holds the content, AST, and diagnostics of a single file. The workspace model holds modules, schemas, indexes, and cross-file dependencies.

Separating these two layers ensures that editing one document does not force the server to rebuild the entire workspace unnecessarily.

### 15.5. Incremental analysis

For large DSLs, the server can re-parse only the changed region or update only affected subtrees. A semantic dependency graph helps determine which files or symbols need re-analysis.

### 15.6. Feature providers

Each LSP feature can be implemented as a provider:

~~~text
CompletionProvider
HoverProvider
DefinitionProvider
ReferencesProvider
RenameProvider
DiagnosticsProvider
FormattingProvider
SemanticTokensProvider
~~~

Providers share the document model and semantic index to avoid duplicating logic.

### 15.7. Locating source spans

Parsers often use byte offsets or code points. LSP uses line/character according to the negotiated position encoding. The server needs a reliable conversion layer between coordinate systems, especially with Unicode and varying newlines.

## 16. Integrating LSP with a DSL compiler

### 16.1. A shared analysis core

The compiler CLI and LSP should call the same analysis API:

~~~text
AnalysisResult analyze(
    DocumentSnapshot document,
    WorkspaceSnapshot workspace,
    AnalysisOptions options
)
~~~

The result can contain the AST, symbols, diagnostics, type information, and index references. The CLI can use it for compilation; LSP uses it to serve the editor.

### 16.2. Diagnostic mapping

The compiler can have an internal `Diagnostic` with a code, severity, source span, and related locations. An LSP adapter converts it into a protocol `Diagnostic`.

The compiler core should not depend directly on LSP data types if the same core is also used in CLI tools, builds, or other utilities.

### 16.3. Completion mapping

The semantic model can provide a list of valid symbols at a position. The completion provider ranks them and converts them into `CompletionItem`s.

### 16.4. Definition and references

The name resolver stores links between references and declarations. LSP providers use these links to return `Location` or `LocationLink`.

### 16.5. Rename

Rename uses symbol identity and the reference index to generate edits. This is why stable identities should be stored in the compiler core.

### 16.6. Avoid running the entire compiler for every request

A small hover request should not always trigger a full build, code generation, or external system calls. There should be an editor-friendly analysis API, caching, and incremental analysis.

## 17. Security and reliability

### 17.1. The workspace is untrusted input by default

DSL files, schemas, templates, and configurations may come from external repositories. The server must treat them as untrusted data.

### 17.2. Do not execute the DSL just to analyze it

Completion, hover, and diagnostics should rely on parsing and semantic analysis. Business actions or APIs with side effects must not be executed simply to provide suggestions in the editor.

### 17.3. Restricting file access

The server should restrict file reading to the workspace and configured dependencies. An arbitrary DSL file must not be allowed to read arbitrary system paths.

### 17.4. Do not run arbitrary commands

LSP can support commands or code actions depending on client capabilities. The server should only expose well-defined, controlled commands. Never turn command names or parameters from a DSL file into arbitrary shell commands.

### 17.5. Plugin management

If the DSL supports plugins, the server must verify plugin origin and permissions. A plugin running during analysis can access resources or hang the editor.

### 17.6. Protecting sensitive data

Diagnostics, hover, and logs should not expose secrets, tokens, or personal data in displayed content or telemetry if the user is not authorized to view them.

### 17.7. Resource limits

The server needs limits on:

- Document size.
- AST depth.
- Parse and type checking time.
- Number of completion items.
- Number of workspace symbols.
- Size of diagnostics.
- Indexing time and memory.

### 17.8. Dependency updates

The server must manage parser, schema, and plugin versions. A malicious workspace must not force the server to automatically download and run arbitrary dependencies when a file is opened.

## 18. Performance and user experience

### 18.1. Interactive requests must be fast

Completion, hover, and signature help directly affect the typing feel. They should use caches and analyze only the necessary region whenever possible.

### 18.2. Diagnostics can run in the background

Deep workspace-wide analysis can run in the background, while local syntax checks can run quickly after each change. The server should avoid causing editor stutter or unresponsiveness.

### 18.3. Prioritizing useful results

An overly long completion list makes it hard for users to choose. The server should rank by scope, type, frequency, or context and cap results appropriately.

### 18.4. Debouncing diagnostics

The server can wait a short interval after the last keystroke before running full analysis. However, basic syntax errors can be detected faster for timely feedback.

### 18.5. Telemetry

Request durations, indexed document counts, and diagnostic counts can be measured to identify bottlenecks. DSL content or sensitive information should not be collected without a clear policy.

### 18.6. Resilience

If one file fails to parse, the server must continue serving other files. A single malformed document should not crash the entire language server.

## 19. Testing a language server

### 19.1. Protocol tests

Test `initialize`, `initialized`, request-response, notification, `shutdown`, and `exit`. Ensure framing and JSON-RPC are correct.

### 19.2. Document synchronization tests

Test `didOpen`, full change, incremental change, incrementing versions, save, and close. In particular, verify that ranges are applied accurately.

### 19.3. Diagnostics tests

Create fixtures containing errors from the lexer, parser, resolver, type checker, and semantic validation. Verify range, severity, code, and message.

### 19.4. Completion tests

Test suggestions across different contexts: rule start, after a dot, type positions, function arguments, conditional expressions, and imports.

### 19.5. Navigation tests

Test definition, references, document symbols, and workspace symbols across multiple files and modules.

### 19.6. Rename and code action tests

Verify edits update all references, do not modify unrelated strings/comments, and detect name conflicts.

### 19.7. Unicode and position encoding tests

Use identifiers and strings containing non-ASCII characters, combining characters, and emojis to test line/character mapping.

### 19.8. Concurrency and cancellation tests

Send multiple `didChange` notifications and requests in rapid succession. Verify that stale results do not overwrite newer ones and cancelled requests do not continue consuming resources for long.

### 19.9. Multi-workspace tests

Open multiple roots with identically named symbols but different dependencies. The server must resolve each according to its workspace.

### 19.10. Testing with real clients

In addition to protocol tests, test against target editors because rendering, capability support, and synchronization behavior can vary.

## 20. Example feature flow in a DSL

Suppose the user is editing:

~~~text
rule GoldDiscount {
    when customer.tier == GOLD
    then applyDiscount(order, 0.15)
}
~~~

### 20.1. Opening the document

The client sends `didOpen` with the URI, `languageId`, `version`, and text. The server creates a document snapshot, parses, and analyzes it.

### 20.2. Diagnostics

If `customer` has not been declared, the server publishes a diagnostic at the name `customer`. If all references are valid, the server sends an empty list or no-diagnostics result according to the chosen model.

### 20.3. Completion

The user types `customer.`. The server determines the `Customer` type and suggests `tier`, `name`, `email`, or other valid properties.

### 20.4. Hover

The user hovers over `GOLD`. The server returns the `CustomerTier` type and documentation for the enum value.

### 20.5. Definition

The user requests definition on `applyDiscount`. The server finds the symbol in the module or registry and returns the declaration location.

### 20.6. References

The user requests references on `applyDiscount`. The server uses the index to list the rules calling the function.

### 20.7. Rename

The user renames `applyDiscount` to `applyMemberDiscount`. The server determines the symbol identity, finds references, and generates a `WorkspaceEdit` across the relevant files.

### 20.8. Schema changes

If the `Customer` schema changes, the server updates the workspace model, re-analyzes dependent documents, and publishes new diagnostics.

This flow shows that LSP does not understand the DSL on its own. It routes editor requests to analysis services and delivers the results back over the protocol.

## 21. Common pitfalls when implementing LSP

### 21.1. Treating LSP as just a parser wrapper

A server that only parses files and returns syntax errors misses major value such as completion, navigation, and refactoring. However, not every feature needs to be implemented from day one; prioritize based on user needs.

### 21.2. Failing to synchronize open documents

Reading files from disk instead of using `didOpen`/`didChange` content can cause the server to analyze stale unsaved versions.

### 21.3. Ignoring versions

Stale asynchronous results can arrive after newer ones and overwrite current diagnostics. Every analysis task should be tied to a snapshot version.

### 21.4. Guessing capabilities

A client may not support a markup kind, dynamic registration, or workspace edits. The server must negotiate capabilities and provide fallbacks.

### 21.5. Logging to stdout

With stdio transport, logs interleaved into the stream will corrupt JSON-RPC framing. Use stderr or a separate logger.

### 21.6. Using regex for every feature

Regex may support simple highlighting but is insufficient for definition, rename, or type-aware completion. Those features require a parser and semantic model.

### 21.7. Renaming via string replacement

Replacing every occurrence of a name can erroneously alter comments, string literals, or other symbols. Rename requires symbol identity and references.

### 21.8. Not handling incomplete files

Users frequently trigger features while typing incomplete syntax. A rigid parser causes completion and hover to stop working right when users need them most.

### 21.9. Analyzing the entire workspace on every request

A simple hover should not trigger a full build or re-indexing of every file. Caching and incremental analysis are needed.

### 21.10. Allowing side-effect execution during analysis

Opening a file or requesting completion should not send emails, update databases, or call business services. Editor analysis must be safe and side-effect-free.

## 22. Workflow for building a language server for a DSL

An implementation roadmap can include:

1. **Identify editor needs:** choose the features DSL authors need most.
2. **Reuse the compiler core:** share the lexer, parser, resolver, and type checker.
3. **Build a document manager:** store snapshots, versions, URIs, and document states.
4. **Set up JSON-RPC transport:** handle framing, requests, responses, and notifications.
5. **Implement lifecycle:** `initialize`, `initialized`, `shutdown`, and `exit`.
6. **Negotiate capabilities:** advertise only genuinely supported features.
7. **Synchronize documents:** full or incremental sync according to capabilities.
8. **Implement diagnostics:** map internal errors to LSP and avoid stale results.
9. **Add completion and hover:** based on context and semantic model.
10. **Add navigation:** definition, references, and symbols.
11. **Add refactoring:** rename, code actions, and `WorkspaceEdit`.
12. **Add assisting features:** formatting, semantic tokens, folding, and hints.
13. **Index the workspace:** manage dependencies and file changes.
14. **Optimize:** cancellation, progress, caching, and incremental analysis.
15. **Secure:** restrict files, commands, plugins, and resources.
16. **Test:** protocol, document sync, Unicode, multi-workspace, and real clients.

## 23. Self-assessment questions

1. How does LSP solve the editor integration problem?
2. Distinguish between a language client, a language server, and a compiler.
3. Why does LSP use JSON-RPC and require transport framing?
4. What roles do `initialize`, `initialized`, `shutdown`, and `exit` play?
5. How are client and server capabilities negotiated?
6. What are `didOpen`, `didChange`, `didSave`, and `didClose` used for?
7. How does full synchronization differ from incremental synchronization?
8. Why must the server manage document versions?
9. How do push diagnostics differ from pull diagnostics?
10. What semantic information does completion require?
11. Why does rename require symbol identity instead of string replacement?
12. How should internal source spans be converted to LSP positions?
13. How do cancellation, progress, and partial results help large workspaces?
14. What security boundaries should be applied to a language server?

## Conclusion

The Language Server Protocol standardizes how an editor communicates with a language-aware process. For DSLs, a language server uses a parser, resolver, type checker, and domain model to provide diagnostics, completion, hover, navigation, rename, formatting, and other assisting features. LSP is the communication layer between development tools and the language analysis core; it does not replace the compiler or define DSL semantics.

A reliable implementation must manage the JSON-RPC lifecycle, negotiate capabilities, accurately synchronize document content and versions, convert Unicode positions properly, avoid stale results, and handle long-running tasks with cancellation. Reusing the compiler core keeps the editor and build semantically aligned. By combining a document model, workspace index, structured diagnostics, symbol-identity-based refactoring, and security boundaries, LSP turns a DSL into a language with a professional development experience across multiple editors.
