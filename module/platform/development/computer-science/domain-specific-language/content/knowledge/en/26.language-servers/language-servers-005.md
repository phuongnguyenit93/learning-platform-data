# Code Completion in a Language Server

**Code completion** is the ability to suggest keywords, variable names, functions, properties, data types, syntax constructs, or code snippets appropriate for the cursor position while a user writes a DSL. In a specialized language, this feature is especially valuable because users often need to remember domain field names, valid value sets, and how language constructs are written.

A Language Server provides editor-independent language analysis. The editor sends a completion request to the server; the server uses the current text, cursor position, syntax, symbol table, type information, and domain schema to produce a list of suggestions. The editor displays that list and applies the selected content.

For example, in a rule-description DSL:

```text
when order.
```

When the cursor is after the dot, the language server can suggest properties of `Order` such as `total`, `status`, `createdAt`, or `customer`. If the user types:

```text
when order.st
```

the server can filter the list and prioritize `status`. Context-aware suggestions help users discover the DSL and avoid having to memorize the entire schema.

## 1. What problem does code completion solve?

DSL authors often have to know the construct names and rules of a specific domain. For instance, a service-configuration DSL might have fields `replicas`, `image`, `region`, and `healthCheck`; a workflow DSL might have commands `read`, `transform`, `branch`, and `publish`.

With only static documentation, users must switch back and forth between the editor and docs to find exact names. Code completion brings valid choices right to the editing location.

Key benefits:

- **Language discoverability:** users see supported keywords, fields, and operations.
- **Reduced typos:** field, variable, and function names are chosen from valid symbols.
- **Faster authoring:** the editor can insert full constructs, parameters, or snippets.
- **Schema assistance:** suggestions adapt to object types and domain context.
- **Learning the DSL inside the editor:** short descriptions and documentation can accompany each suggestion.
- **Maintaining consistency:** API names and structures come from the language model rather than user memory.

Code completion is more than finding strings starting with a few characters. A good language server must understand where the user is writing and which kind of construct is valid at that position.

## 2. Language Server and Language Server Protocol

The **Language Server Protocol (LSP)** standardizes communication between an editor/client and a language server. The client manages the UI, open documents, and user interactions. The server analyzes the language and returns information such as diagnostics, completion, hover, definition, references, and formatting.

For code completion, the basic flow is:

```mermaid
sequenceDiagram
    participant U as User
    participant E as Editor / LSP Client
    participant S as Language Server
    participant A as Parser and Analyzer
    U->>E: Type character or request completion
    E->>S: textDocument/completion
    S->>A: Analyze context at cursor position
    A-->>S: Scope, type, symbols, expected syntax
    S-->>E: CompletionList
    E-->>U: Display suggestions
    U->>E: Select a completion item
    E->>E: Apply text edit or snippet
    E->>S: didChange
    S->>A: Re-analyze document
```

The server normally receives text updates through notifications such as document open, change, and close. Upon receiving a completion request, the server uses the latest synchronized document version.

LSP separates language understanding from presentation. One language server can serve multiple editors, while each editor decides how to render the list, keybindings, and documentation UI.

## 3. What information does a completion request contain?

A completion request typically specifies:

- URI of the document being edited.
- Cursor position within the document.
- Request context, if supplied by the client.
- Trigger character or trigger kind, if completion was invoked automatically.
- Previously synchronized document version and content.

Illustrative LSP request example:

```json
{
  "textDocument": {
    "uri": "file:///workspace/rules.dsl"
  },
  "position": {
    "line": 4,
    "character": 12
  },
  "context": {
    "triggerKind": 2,
    "triggerCharacter": "."
  }
}
```

In LSP, `line` and `character` in `position` are zero-based. The unit of `character` depends on the encoding negotiated between client and server; many systems use UTF-16 code units. The server must honor the encoding convention instead of assuming columns equal byte counts or visible characters.

### Trigger kind

Triggers typically include:

- **Invoked:** user explicitly requested completion, such as pressing a keyboard shortcut.
- **Trigger character:** a configured character that automatically opens the list, e.g., a dot.
- **Trigger for incomplete completion:** client asks the server to recompute a prior incomplete list as the user types further.

The server can also receive requests without detailed context. Thus, analyzing the position and current text remains fundamental to determining suggestions.

## 4. Determining context at the cursor position

Completion quality depends heavily on the server understanding what construct the user is writing.

For example, the dot in:

```text
order.total
```

starts member access. However, a dot inside a numeric literal or another syntax construct means something else. The server must rely on tokens, AST, and parser state to determine context.

Common contexts in a DSL:

| Cursor position | Appropriate suggestion kind |
|---|---|
| Start of a statement | Valid keywords and commands |
| After keyword `when` | Conditional expressions |
| After an object's dot | Properties or methods of the object's type |
| After a field's equals sign | Values matching type and schema |
| Inside an argument list | Parameter names or allowed values |
| After keyword `import` | Modules or namespaces |
| Inside a `service` block | Service fields |
| Inside a boolean expression | Operators, variables, and Boolean expressions |

### Incomplete context

While the user types, text is often not yet a valid program. Example:

```text
service "catalog" {
    region =
}
```

The parser must be able to recover or provide partial context so completion still works. If the server only generates suggestions when the entire document parses cleanly, users lose completion right when they need it most.

Tolerant parsers, error recovery, or token/AST analysis near the cursor can build temporary context. Error nodes should be marked so unreliable structures do not produce bogus suggestions.

## 5. Data sources for completion

A completion item can originate from multiple sources. The server must combine them based on context and scope.

### Keywords and grammar

The parser or grammar defines which keywords, delimiters, and constructs can appear at the current position.

For example, after keyword `then`, a DSL might accept an action:

```text
then notify(...)
then assign(...)
then publish(...)
```

### Symbol table

The symbol table stores identifiers that can be referenced in the program:

- Local variables.
- Parameters.
- Functions.
- Types.
- Modules.
- Constants.
- Declarations in the current or enclosing scope.

Completion must respect lexical scope, visibility, and shadowing. A local variable can shadow an identically named variable in an outer scope.

### Type information

The type checker can indicate the type of an expression at the cursor position. From that, the server suggests only compatible members or values.

For instance, if `order` has type `Order`, completion after `order.` retrieves fields and methods defined on `Order`.

### Domain schema

Specialized DSLs typically have schemas describing business entities, resources, properties, enums, and relationships. The schema is a critical source for suggesting names that the parser cannot infer from grammar alone.

### Imported modules and dependencies

If the DSL supports modules or plugins, the server can look up exported symbols from imported modules or dependencies configured for the workspace.

### Built-in functions

Functions provided by the runtime, such as `date()`, `length()`, `currentUser()`, or `log()`, can appear in completion when context permits.

## 6. Completion based on scope and symbol resolution

Not every symbol in a project is valid at every location. The server must enforce scope rules.

Example:

```text
let threshold = 100

rule "discount" {
    let rate = 0.1
    when order.total > threshold
    then discount = rate
}
```

Inside the `rule` block, `threshold` and `rate` are visible if the DSL supports nested scopes. A variable declared in a different block should not be suggested.

### Scope chain

The server can look up symbols from the innermost scope outward:

1. Scope of the current expression or block.
2. Scope of the current function/rule.
3. Module scope.
4. Built-in DSL scope.

If multiple scopes define the same name, the symbol in the nearest scope usually takes precedence according to the language's name resolution rules.

### Visibility and access control

Completion must also respect visibility such as `public`, `private`, `exported`, or module-level permissions. Do not suggest symbols the user cannot validly reference.

In multi-tenant workspaces or environments with sensitive data, the server should only index and suggest symbols that the current principal is authorized to see.

## 7. Member completion and type-directed completion

A common case is completing members after a dot.

Example:

```text
order.
```

If `order` has type `Order`, the server can suggest:

| Completion | Type | Description |
|---|---|---|
| `id` | `String` | Order ID |
| `total` | `Decimal` | Total amount |
| `status` | `OrderStatus` | Status |
| `createdAt` | `DateTime` | Creation timestamp |
| `customer` | `Customer` | Customer |

When the user continues:

```text
order.customer.
```

the server must determine that `customer` has type `Customer` and then suggest members of that type. This is type-directed completion.

### Type inference

If an expression's type is inferred from context, completion can leverage type inference results. For example, after:

```text
let customer = findCustomer(...)
customer.
```

The server must infer the return type of `findCustomer`. If it cannot be inferred, it can offer lower-confidence candidates or fall back to symbols in scope.

### Expected type

Completion can also leverage the expected type at the current position.

For example, if a field expects a `Boolean`:

```text
enabled =
```

the server can prioritize `true`, `false`, and Boolean expressions. If the field expects a `Duration`, the server prioritizes duration literals and functions returning `Duration`.

## 8. Schema- and enum-based value completion

In declarative DSLs, many properties accept only a predefined set of values.

Example:

```text
service "catalog" {
    environment =
}
```

If `environment` has enum type `Environment` with values `development`, `staging`, and `production`, the server can suggest those three options.

Completion items can include the label, symbol or enum value kind, short description, detailed documentation, insert text, and text edit specifying the replacement range.

Enum values should come from the active schema or type model. If schemas vary by version or workspace, the server must use the configured version.

### Context-dependent values

One field may allow certain values depending on another field. For instance, when `provider` is `cloud-A`, the region list differs from `cloud-B`. The server can inspect values declared in the same block to filter suggestions, while avoiding slow network requests inside every completion request.

## 9. Prefix matching and fuzzy matching

After assembling the candidate set, the server filters according to what the user has already typed.

### Prefix matching

Prefix matching retains candidates starting with the typed string. For example, prefix `sta` matches `status`, `state`, and `startDate`. This is simple and predictable.

### Fuzzy matching

Fuzzy matching permits skipped or slightly mismatched characters. For example, `stts` can match `status`. This is helpful when domain names are long or the user makes minor typos.

Fuzzy matching requires proper thresholds and ranking. If overly broad, the list fills with irrelevant results.

### Filter text

In LSP, a completion item can specify `filterText` distinct from `label`. For example, the displayed label might be `createResource`, while `filterText` includes accepted aliases or abbreviations.

The server must keep a clear distinction between text used for filtering and text inserted into the document.

## 10. Ranking completion items

There can be dozens or hundreds of valid candidates. Ranking determines display order.

Common signals include:

- Match quality against prefix or fuzzy query.
- Scope proximity.
- Compatibility with expected type.
- Fit with grammar context.
- Usage frequency or history, if policy allows.
- Symbols imported or used in the workspace.
- Commonality of keywords or domain fields.
- Reliability of the candidate source.

A common priority order is:

1. Local symbols in the current scope.
2. Members matching the receiver type.
3. Values matching expected type or schema.
4. Symbols from imported modules.
5. Matching built-in functions and keywords.
6. Candidates requiring auto-import or with lower confidence.

Exact ordering depends on the language. Never prioritize a suggestion solely because it is commonly used if it is invalid at the current position.

### Sort text

LSP lets completion items specify `sortText` so the client orders them as desired. The server can encode priority groups and ranking scores into this string, ensuring deterministic and predictable ordering.

Never use random ranking or rely on hash map iteration order, as the list could shift between requests even when the document has not changed.

## 11. What does a completion item contain?

A completion item typically contains several fields besides `label`.

| Field | Role |
|---|---|
| `label` | Display name in the list |
| `kind` | Item kind such as function, field, variable, keyword |
| `detail` | Brief info on type or signature |
| `documentation` | Detailed description |
| `filterText` | Text used for filtering |
| `sortText` | Sort key |
| `insertText` | Text to insert |
| `insertTextFormat` | Plain text or snippet |
| `textEdit` | Replacement range and text |
| `additionalTextEdits` | Supplementary edits, such as adding an import |
| `commitCharacters` | Characters that confirm selection |
| `data` | Server-specific data used when resolving the item |

Illustrative completion item example:

```json
{
  "label": "total",
  "kind": 5,
  "detail": "Decimal — Total order value",
  "documentation": "Value before adjustments are applied.",
  "filterText": "total",
  "insertText": "total"
}
```

In LSP, `kind` is a numeric enum. The example illustrates the structure rather than a complete item for every client.

## 12. Text edits and replacement ranges

When the user has already typed part of a name, completion usually needs to replace that exact prefix.

Example document:

```text
when order.tot
```

If the server simply inserts `total` at the cursor without replacing `tot`, the result becomes `tottotal`. Instead, the completion item uses `textEdit` to replace the `tot` range with `total`.

A text edit specifies start and end ranges, new text, and follows the document's position encoding convention.

### Insert range and replace range

Some clients support two ranges:

- **Insert range:** range replaced when performing standard completion insertion.
- **Replace range:** wider range replaced when committing a choice to replace the rest of the identifier.

This is useful when the user types a prefix while part of an identifier remains after the cursor. The server can replace the entire identifier rather than only the typed prefix.

### Additional text edits

A completion may require edits elsewhere. For instance, choosing a function from an unimported module can insert an import at the top of the document alongside inserting the call at the cursor.

Additional edits must not overlap the primary edit or violate client rules. The server must compute the import insertion location from the current text snapshot.

## 13. Snippet completion

A **snippet** is a text template with placeholders or tab stops for the user to fill in piece by piece after insertion.

For example, when selecting an `if` statement, the server can insert a skeleton containing the condition, block, and action placeholder. After insertion, the cursor jumps to the first placeholder. The user types the condition, presses Tab to advance to the action, and finishes the snippet.

In LSP, `insertTextFormat` can specify `PlainText` or `Snippet`. Not all clients support full snippet syntax, so the server must negotiate client capabilities and provide an appropriate fallback.

### Snippets for DSLs

Useful snippets include:

- A `rule` with `when`/`then`.
- A `service` block with common fields.
- A `workflow` containing `trigger`, `steps`, and `output`.
- A function call with argument placeholders.
- A resource declaration with name and required properties.

Snippets should reflect the real grammar. Inserting invalid constructs or placeholders unsupported by the client degrades the completion experience.

## 14. Trigger characters and commit characters

A **trigger character** is a character that causes the client to automatically send a completion request. For instance, a dot can trigger member completion.

Common triggers include:

- Dot after an identifier.
- Colon after a keyword starting a field.
- Opening parenthesis when beginning an argument list.
- Comma when entering the next element.

Triggers must be chosen carefully. If too many characters trigger requests, the server will be invoked constantly during normal typing.

A **commit character** is a character that, when typed, confirms the currently selected completion item. For instance, an opening parenthesis can accept a function name and then insert the parenthesis.

Commit characters differ from trigger characters: triggers ask the server to build a list; commit characters accept an already-selected item.

## 15. Resolving documentation on demand

The server does not always need to send full documentation for every candidate upfront. If a list contains hundreds of items each with lengthy docs, responses become large and slow.

LSP supports completion item resolution (`completionItem/resolve`). The server can initially send lightweight items with `label`, `kind`, `sortText`, and `data`. When the client needs to display details, it sends a resolve request so the server adds `documentation`, `detail`, or related metadata.

Example flow:

1. Server returns a compact list of items.
2. User navigates to an item.
3. Client requests item resolution.
4. Server uses `data` or item identity to fetch documentation.
5. Server returns the item enriched with details.

Resolution must verify which workspace and document context the item belongs to. Never trust `data` from the client if it could be tampered with to access unauthorized resources.

## 16. CompletionList and incomplete results

A completion response can be a plain array or a `CompletionList` with metadata.

A `CompletionList` can set `isIncomplete`. This tells the client the list is partial and it may need to re-request as the user continues typing.

For example, the server has thousands of resource names in the workspace. Instead of loading and filtering all of them upfront, the server can return an initial batch of candidates marked incomplete. As the prefix changes, the client sends follow-up requests and the server queries the index with the updated prefix.

Distinguish between a complete list, a list capped by count or timeout, an incomplete list due to lazy searching, and a list containing only candidates valid in the current context.

`isIncomplete` does not indicate a server error; it signals result completeness.

## 17. Completion for different DSL constructs

A language server for a DSL may need multiple completion strategies based on grammar.

### Statement completion

At the start of a block, suggest valid keywords or commands:

```text
workflow "sync" {
    
}
```

The server can suggest `read`, `transform`, `branch`, `retry`, and `publish` if those commands are permitted in that block.

### Expression completion

After `when` or `where`, suggest variables, fields, literals, and operators compatible with the expected type.

```text
when 
```

### Member completion

After a dot, use the receiver type to find members:

```text
customer.
```

### Argument completion

Inside a function call, the server can suggest parameter names, enum values, or expressions of matching type:

```text
sendNotification(channel = )
```

### Import completion

After `import`, suggest modules, packages, or exported symbols in the workspace and dependencies.

### Key completion

Inside a configuration block, suggest missing fields or fields allowed at that position. If the schema forbids duplicate fields, the server can exclude keys already present.

## 18. Completion based on expected type and semantics

Grammar tells us the possible syntactic shapes, while type information helps select more accurate values.

For example, field `timeout`:

```text
timeout =
```

has type `Duration`. The server can suggest `500ms`, `30s`, `2m`, or `durationFromConfig()`.

If the field is `Boolean`, suggestions can include `true`, `false`, or expressions returning `Boolean`.

### Type compatibility

Candidates can be ranked by type convertibility. For example, a function returning `Integer` may fit a `Number` field if the DSL permits widening conversions.

The server must follow the type checker's exact rules. Do not suggest a function merely because its name looks relevant if its return type is invalid.

### Union and optional types

If the expected type is `String` or `Null`, completion can offer both string literals and `null`. If a field is optional, the server can suggest omitting it or specifying a value depending on grammar.

### Contextual values

Some values depend on current state, such as dataset names provisioned for execution or allowed regions in an environment. Such candidates must be sourced with appropriate authorization and caching.

## 19. Auto-import and completion from dependencies

Some completion items represent symbols not yet in the current scope. When the user selects one, the server can insert an import or namespace qualification.

For example, the user types:

```text
formatDate(
```

The server finds `formatDate` in module `date-utils`. Completion can insert the call and add:

```text
import date-utils
```

This is a multi-edit action. The server must check:

- Whether the module is in the workspace's dependencies.
- Whether the symbol is exported and accessible.
- Whether the import already exists.
- Whether the import syntax matches the DSL version.
- Whether the import insertion position preserves comments and import group ordering.
- Whether additional edits conflict with the primary edit.

If multiple modules export the same name, show the source module in `detail` so the user can choose the right one.

## 20. Completion in large workspaces

In large projects, symbols may come from many files and dependencies. Scanning the entire workspace on every request will slow down the editor.

Language servers typically maintain an index:

- List of files and modules.
- Declared and exported symbols.
- Import relationships.
- Schemas and domain types.
- Dependency metadata.
- Analysis result caches.

When a file changes, the server updates the affected part of the index instead of rebuilding everything.

### Workspace symbol index

An index can store name, symbol kind, module, scope, type, visibility, and declaration location. Completion queries the index by prefix or fuzzy key, then filters by context.

### Incremental updates

Upon receiving `didChange`, the server updates the parse tree or index. Even when the document is incomplete, the server should preserve the best usable results possible.

### Cache invalidation

Caches must be invalidated when schemas, dependencies, imports, or related files change. Using stale caches can suggest symbols that were deleted or are no longer accessible.

## 21. Performance and responsiveness

Completion is an interactive feature; even small delays degrade the typing feel.

Principles:

- Keep the completion path lightweight and time-bounded.
- Use indexes and caches instead of scanning the entire workspace.
- Defer heavy documentation to `resolve`.
- Cap the number of returned candidates.
- Cancel stale requests when the user keeps typing.
- Avoid slow network calls on the critical path whenever possible.
- Avoid re-analyzing the entire workspace on every keystroke.
- Measure latency by context type and workspace size.

### Cancellation

The client can cancel a completion request when a newer request supersedes it. The server should check the cancellation token during lookup and stop unneeded work.

If the server keeps processing every stale request, rapid typing can pile up useless queries.

### Debouncing and trigger policy

The client may debounce certain requests to avoid hitting the server on every keystroke. However, overly long debounces delay suggestions. Balance according to trigger kind and real-world performance.

## 22. Completion in invalid documents

Users frequently invoke completion mid-statement:

```text
rule "discount" {
    when order.total >
}
```

The parser may not yet have constructed a complete condition node. Even so, the server can determine the position lies inside an expression and suggest identifiers, literals, or an opening parenthesis.

Techniques:

- Error-tolerant parsing.
- Partial ASTs.
- Token-based context detection.
- Expected-token information from the parser.
- Recovery nodes with source spans.
- Grammar-based fallback when the semantic model is unavailable.

Fallbacks should be bounded. If the parser cannot determine context, the server can return keywords or common symbols rather than pretending to know the exact expected type.

## 23. Security and privacy in completion

Completion can reveal table names, resources, modules, users, or workspace data. Thus, it is also an API requiring access control.

Principles:

- Index only documents and dependencies the user is authorized to access.
- Do not suggest secrets or credential values.
- Check permissions before returning sensitive resource names.
- Do not use `completionItem/resolve` to read arbitrary paths from client-supplied `data`.
- Restrict documentation details according to visibility.
- Do not send workspace contents to external services without proper grounds and authorization.
- Escape untrusted content in documentation or labels.
- Avoid letting completion timing leak sensitive information about unauthorized resources.

An item appearing in a list can disclose the existence of a symbol even if the user cannot read its content. Authorization must be enforced before generating candidates, not only when executing the DSL.

## 24. Relevant LSP capabilities

Client and server negotiate capabilities when initializing the LSP session. This specifies which completion forms the client supports.

Relevant capabilities can include:

- Completion item kinds.
- Snippet support.
- Insert/replace edit support.
- Documentation formats such as Markdown.
- Completion item resolve.
- Commit characters.
- Completion list item defaults.
- Label details.
- Insert text mode.
- Position encoding.

The server should only send fields or behaviors the client supports, or provide suitable fallbacks. Some older clients may ignore snippets or `additionalTextEdits`.

### Completion item defaults

For large lists, LSP allows sharing default properties across items to reduce payload size. The server can use this mechanism when the client advertises support for it.

Never assume every editor supports identical capabilities. Compatibility must be based on the client's `initialize` payload.

## 25. End-to-end example for a DSL

Suppose the user writes:

```text
rule "free-shipping" {
    when order.st
}
```

The server proceeds as follows:

1. Receives a completion request at the position after `st`.
2. Fetches the current text version from the document store.
3. Identifies the position is inside a condition expression.
4. Parser recognizes member access with receiver `order`.
5. Resolver finds `order`'s type `Order`.
6. Type model supplies the fields of `Order`.
7. Server filters fields by prefix `st`.
8. Ranking prioritizes `status` if valid and well-matched.
9. Builds a `CompletionItem` with label, kind, detail, and a `textEdit` replacing the prefix `st`.
10. Returns `CompletionList` to the client.
11. User chooses `status`.
12. Client replaces the prefix and sends `didChange`.
13. Server updates the parse tree and diagnostics.

Result:

```text
rule "free-shipping" {
    when order.status
}
```

If the context expects a `Boolean`, the server can continue suggesting comparison operators or matching enum values after the member access. Completion can be invoked repeatedly as the user continues writing the expression.

## 26. Common design mistakes

**Filtering only by prefix.** The list may contain out-of-scope or type-invalid symbols. Context and visibility analysis are required.

**Working only when the document parses completely.** Users normally trigger completion while typing incomplete code. Partial parsing or fallbacks are necessary.

**Inserting text instead of replacing the prefix.** Results can duplicate what the user already typed. Compute the `textEdit` range accurately.

**Ignoring position encoding.** Offsets can drift when documents contain Unicode. Client and server must agree on encoding.

**Returning too much documentation upfront.** Large payloads slow down completion. Use `resolve` for details when needed.

**Unstable ranking.** Suggestions reorder between requests without context changes. Use deterministic sorting rules.

**Not cancelling stale requests.** Rapid typing spawns redundant queries. Support cancellation.

**Suggesting unauthorized symbols.** The list may expose sensitive resources or modules. Apply authorization before building candidates.

**Wrong or duplicate auto-imports.** Inserting imports without checking dependencies and current content can break the document. Check the workspace and additional edits.

**Client-incompatible snippets.** Unsupported placeholders may render as raw text. Check client capabilities and fall back gracefully.

**Using stale schema data.** Outdated caches can suggest deleted fields. Invalidate caches on schema version changes.

## 27. Workflow for implementing code completion for a DSL

An implementation plan can include:

1. Identify grammar positions needing completion.
2. Define candidate kinds: keywords, symbols, members, enums, functions, snippets, and modules.
3. Ensure the lexer/parser can provide context even on incomplete text.
4. Integrate scope resolver, symbol table, type checker, and domain schema.
5. Build an API to fetch candidates by context.
6. Implement prefix/fuzzy filtering and deterministic ranking.
7. Construct `CompletionItem`s with label, kind, detail, documentation, and `textEdit`.
8. Support snippets, commit characters, and `additionalTextEdits` when permitted by the client.
9. Negotiate LSP capabilities in `initialize`.
10. Add `resolve` for documentation or heavy data.
11. Use indexes, caches, and incremental updates for large workspaces.
12. Support cancellation and processing time bounds.
13. Enforce authorization before returning symbols or resources.
14. Update diagnostics and semantic models after the client applies edits.
15. Monitor latency and completion behavior across contexts.

## 28. Self-assessment questions

1. What is code completion and what role does it play in a Language Server?
2. How do the LSP client and language server divide responsibilities?
3. What information does a completion request typically contain?
4. How does a trigger character differ from a commit character?
5. Why does the server need to determine context at the cursor position?
6. What do the symbol table, type information, and domain schema contribute to completion?
7. How do scope chains and shadowing affect the suggestion list?
8. How does type-directed completion differ from prefix matching?
9. When is fuzzy matching useful and how must it be constrained?
10. What roles do `label`, `kind`, `detail`, `filterText`, `sortText`, and `textEdit` serve?
11. Why should `textEdit` replace the prefix instead of just inserting text?
12. Which scenarios do snippets and `additionalTextEdits` support?
13. How does completion item resolution reduce payload size?
14. What does `isIncomplete` mean in a `CompletionList`?
15. How do incremental parsing, indexing, and caching support large workspaces?
16. Why is cancellation important while the user types continuously?
17. What sensitive information must completion apply authorization to avoid leaking?
18. Describe the flow of completing a field on an `Order` object from the LSP request to the editor applying the edit.

Code completion transforms a Language Server into a language-aware assistant inside the editor. By combining grammar, scope, type information, domain schemas, ranking, and accurate text edits, a DSL becomes more discoverable, less error-prone, and faster to write.
