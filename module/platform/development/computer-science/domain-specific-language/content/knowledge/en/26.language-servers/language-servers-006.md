# Symbols and Workspaces

## 1. What is a symbol in a Language Server?

In a programming language or DSL (Domain-Specific Language), a **symbol** is an identifier representing a meaningful construct in a program, such as a variable, function, data type, namespace, property, constant, rule, or module. A symbol connects where a construct is declared with where that construct is used.

Example:

~~~text
namespace sales;

type Order {
    id: OrderId
    total: Money
}

function calculateTax(order: Order): Money {
    return order.total * taxRate;
}

rule review-large-order {
    when calculateTax(order) > money(1000000, VND)
    then requireManualReview(order.id)
}
~~~

The language server can recognize symbols such as `sales`, `Order`, `id`, `total`, `calculateTax`, `order`, `taxRate`, `review-large-order`, and `requireManualReview`. It records declaration locations, visibility scopes, types or signatures, containing modules, and related references.

Using that information, the editor can support:

- Go to Definition: jump to where the symbol is declared.
- Find References: locate every usage of the symbol.
- Rename: safely rename the symbol and its references.
- Hover: display type, signature, or documentation.
- Completion: suggest symbols accessible at the current position.
- Document Symbols: display the outline of the open file.
- Workspace Symbols: search for symbols across multiple files in the project.
- Call Hierarchy: inspect function call relationships if supported by the language server.

Symbols are thus the core semantic model of a Language Server. They enable the editor to understand program names rather than merely searching for matching character sequences.

## 2. Symbols differ from tokens and text occurrences

These three concepts are not identical:

| Concept | Meaning | Example |
|---|---|---|
| Token | Lexical unit recognized by the lexer | `IDENTIFIER` with lexeme `calculateTax` |
| Text occurrence | A piece of text with the same characters | The word `calculateTax` in a comment |
| Symbol | Semantically declared or referenced entity | Function `calculateTax` with a specific signature |

A word can appear many times without every occurrence referencing the same symbol. Example:

~~~text
let status = "PENDING";

function process(status: String) {
    let message = "status is " + status;
    return message;
}

// status is used by the workflow
~~~

Here there is an outer `status` variable, a `status` parameter inside the function, and two occurrences inside a string/comment. The first two identifiers are distinct symbols because they belong to different scopes. The words inside the string and comment are not symbol references.

Text search can find every `status` string, whereas Find References must return only semantic references to the specific selected symbol. Rename must likewise update the exact symbol and its references without altering every matching string.

## 3. Symbol model

A symbol typically needs to store more metadata than just its name:

| Attribute | Purpose |
|---|---|
| Name | Display or declared name |
| Kind | Symbol kind: function, variable, class, property, namespace, etc. |
| Qualified name | Full name including module or namespace |
| Container | Enclosing scope or parent symbol |
| Location | File and source range of declaration |
| Selection range | Exact range containing the symbol name |
| Type/signature | Type, parameters, return type, or schema |
| Visibility | Access scope: public, private, internal, etc. |
| Modifiers | Static, readonly, deprecated, async, etc. |
| Documentation | Description or documentation links |
| Identity | Internal identifier distinguishing symbols |

Conceptual model example:

~~~text
Symbol
  id: symbol-1042
  name: calculateTax
  kind: Function
  qualifiedName: sales.tax.calculateTax
  container: sales.tax
  location:
    uri: file:///workspace/src/tax.dsl
    range: line 12, columns 1-13
  signature: (order: Order) -> Money
  visibility: public
~~~

Symbol names can collide across scopes. Therefore, using only `name` as a unique key is insufficient. A language server usually needs a symbol identity or a composite key derived from module, scope, declaration kind, and position.

## 4. Symbol kinds and hierarchical structure

Language servers classify symbols by kind. Common kinds include:

- File or module.
- Namespace or package.
- Class, struct, record, or type.
- Interface or trait.
- Enum and enum member.
- Function, method, or constructor.
- Variable, constant, or field.
- Property or accessor.
- Parameter or local variable.
- Event, operator, or macro if supported by the DSL.

A program can be represented as a tree:

~~~text
Workspace
  Module: sales
    Namespace: tax
      Type: TaxPolicy
        Field: rate
        Method: calculate
      Function: calculateTax
    Rule: high-value-order
~~~

This hierarchy is useful for Document Outline and Workspace Symbol search. Users can expand namespaces, types, or modules to locate nested members.

Not every symbol needs to appear in the outline. A local variable may be useful for Go to Definition and Rename without needing to be exposed at the workspace level. The language server should distinguish symbols used for internal analysis from symbols exposed to the editor.

## 5. Document scope and workspace scope

A language server typically operates across two broad scopes:

### 5.1. Document scope

Document scope covers an individual open document or source file. It includes:

- Tokens and syntax tree of the file.
- Declarations within the file.
- Local scopes and nested blocks.
- References to external symbols.
- Diagnostics and source ranges for the document.

For example, inside a function, parameters and local variables may be visible only within the function body or child blocks. When the document changes, the language server must update that file's structures.

### 5.2. Workspace scope

Workspace scope encompasses multiple files and modules belonging to a project. It can include:

- All project modules.
- Symbols exported from each module.
- Imports and dependencies between modules.
- Symbols from dependent libraries or packages.
- Build configuration and language version.
- Workspace folders or project roots.

A symbol declared in file A can be referenced from file B if module and visibility rules permit. To support this, the language server needs a workspace index or equivalent symbol lookup mechanism.

### 5.3. Scope is not synonymous with directory

A workspace is not necessarily just a single physical directory. A project may span multiple source roots, generated sources, external packages, configuration files, and libraries. A workspace can also contain multiple independent projects.

The language server must derive project structure from build files, manifests, DSL configuration, or workspace conventions. Blindly scanning every file in a directory can include wrong files or miss modules outside the root.

## 6. Scope and symbol visibility rules

Scope determines where a symbol can be referenced. Common scope kinds include:

- Global or workspace scope.
- Module or namespace scope.
- Type scope.
- Function scope.
- Block scope.
- Parameter scope.
- Lambda or closure scope.

Example:

~~~text
let taxRate = 0.08;

function calculate(order: Order) {
    let subtotal = order.total;

    if (order.isTaxable) {
        let tax = subtotal * taxRate;
        return tax;
    }

    return 0;
}
~~~

`taxRate` is declared in an outer scope and is visible inside the function. `subtotal` is meaningful only inside `calculate`. `tax` is visible only inside the `if` block if the DSL uses block scoping.

### 6.1. Lexical scope

With lexical scoping, symbol visibility is determined by the declaration structure in the source code. When resolving a name, the language server searches from the current scope outward through parent scopes according to language rules.

Pseudocode:

~~~text
resolve(name, currentScope):
    scope = currentScope
    while scope exists:
        if scope contains a visible declaration named name:
            return that declaration
        scope = scope.parent
    return unresolved
~~~

This is a simplified model. In practice, overloads, imports, namespaces, generic parameters, visibility, and precedence rules must also be evaluated.

### 6.2. Shadowing

An inner declaration can shadow an identically named declaration in an outer scope:

~~~text
let limit = 100;

function check() {
    let limit = 50;
    return limit;
}
~~~

Inside the function, `limit` refers to the local variable with value 50. The symbol index must retain both declarations, and the resolver must pick the right symbol based on the reference position.

### 6.3. Overloading

A language may permit multiple functions with the same name but different signatures:

~~~text
function format(value: Integer): String;
function format(value: Date): String;
~~~

The name `format` does not uniquely identify one function. The resolver must inspect argument count and types to select the matching overload. Find References and Rename may apply to the entire overload group per language policy, or to individual declarations if the language distinguishes them.

## 7. Qualified names and namespaces

A qualified name is a full name specifying a symbol's location in a namespace or module:

~~~text
sales.tax.calculateTax
inventory.stock.available
~~~

Qualified names are useful when:

- Multiple modules define identically named symbols.
- Imports must identify a source.
- Workspace symbol search needs to disambiguate results.
- Runtime needs to bind functions or types.
- Rename or refactoring must update namespace paths.

The language server must store both short names and qualified names. Short names are convenient for completion and display; qualified names distinguish symbols and resolve imports.

Not every language uses dots for qualified names. Some use slashes, colons, or package paths. The resolver must follow the DSL's grammar and module system rather than assuming a fixed separator.

## 8. Imports and cross-module symbol resolution

Imports let one module use symbols exported from another module:

~~~text
import sales.tax.calculateTax;
import inventory.Order;

rule review {
    when calculateTax(order) > money(1000000, VND)
    then requireManualReview(order.id)
}
~~~

When processing imports, the language server needs to:

1. Parse the module path or qualified name.
2. Locate the target module using project configuration.
3. Load or look up the module's index.
4. Check whether the symbol is exported and satisfies visibility rules.
5. Bind the import reference to a symbol identity.
6. Emit a diagnostic if the module or symbol does not exist.

### 8.1. Import aliases

Aliases create a local name for an imported symbol:

~~~text
import sales.tax.calculateTax as taxForOrder;
~~~

In the current file, `taxForOrder` is the name used in references; the underlying symbol remains `calculateTax`. Rename must understand that an alias is a separate binding linked to the original symbol. Depending on user intent, rename may rename the original declaration and update the alias, or rename only the alias in the importing module.

### 8.2. Wildcard imports

~~~text
import sales.tax.*;
~~~

Wildcard imports can bring many symbols into scope. The language server must know the module's export set and resolve conflicts if two modules export the same name.

To keep completion and diagnostics stable, define a clear precedence order among local declarations, explicit imports, wildcard imports, and built-in symbols.

### 8.3. Circular dependencies

If module A imports B and B imports A, the language server must handle cyclic dependency graphs. Some languages allow cyclic type declarations while forbidding cyclic initialization or execution.

Indexing can use two phases:

1. Collect declarations and module identities for all files.
2. Resolve references and dependencies once the symbol skeleton exists.

This avoids requiring one module to be completely analyzed before another module can see its declarations. Validity rules for circular imports remain governed by the language.

## 9. Workspace model

The workspace model describes what the language server treats as a project and how files relate to one another. A model can include:

~~~text
Workspace
  id: workspace-main
  folders:
    - /project/app
    - /project/shared
  projects:
    - app
    - shared
  sourceRoots:
    - app/src
    - shared/src
  dependencies:
    - standard-library
    - domain-types
  configuration:
    languageVersion: 2
    moduleResolution: strict
~~~

The workspace model can be built from:

- Workspace folders sent by the editor over LSP.
- Build systems like Gradle, Maven, or custom tools.
- DSL manifests.
- Project configuration files.
- Package managers or dependency lockfiles.

The language server should distinguish workspace root, project root, and source root. The workspace root is the scope opened by the editor; the project root is the build or configuration unit; the source root is where source modules live. They may coincide, though they do not have to.

## 10. Workspace folders and multi-root workspaces

An editor can open multiple folders in the same workspace. In LSP, the client can provide a list of workspace folders and notify when the list changes.

Example:

~~~text
Workspace
  - services/orders
  - services/billing
  - libraries/common
~~~

The language server must decide:

- Is each folder a separate project or part of a shared project?
- Is the symbol index shared across folders?
- Which dependencies permit imports from one folder to another?
- Do they share the same language version configuration?
- Is rename allowed to modify files across multiple folders?
- If two folders have identically named modules, how are they resolved?

Do not assume a language server process always serves a single root. When supporting multi-root workspaces, all index keys, caches, and diagnostics must be scoped to the appropriate workspace/project.

## 11. Workspace indexing

Workspace indexing is the process of collecting information from project files to build symbol and reference indexes. Indexing lets the language server answer queries across many files without re-parsing the whole workspace on every user request.

An indexing pipeline:

~~~mermaid
flowchart TD
    A["Workspace folders"] --> B["Discover source files"]
    B --> C["Read project configuration"]
    C --> D["Parse documents"]
    D --> E["Extract declarations"]
    E --> F["Build symbol index"]
    F --> G["Resolve imports and references"]
    G --> H["Publish workspace features"]
~~~

Steps can include:

1. Identify source files belonging to the project.
2. Exclude build outputs, dependency caches, and unrelated files.
3. Read configuration, module paths, and language version.
4. Parse files or reuse AST caches.
5. Collect declarations.
6. Build symbol index by name, module, and kind.
7. Resolve imports and references.
8. Store metadata needed for definition, references, rename, and workspace search.

### 11.1. File discovery

Do not scan all files indiscriminately. A workspace may contain:

- DSL source files.
- Generated sources.
- Build outputs.
- Vendor dependencies.
- Test fixtures.
- Documentation.
- Temporary or cache files.

Project configuration should specify which files belong to the language and indexing scope. Excluding build directories reduces indexing time and avoids indexing artifacts generated from existing source.

### 11.2. Index declarations before references

A useful strategy is indexing declarations first, then resolving references afterward. This allows file A to reference symbols declared in file B even when B has not yet been processed before A.

If the parser can produce a declaration outline from files with errors, the index can still retain partial symbols to keep editor support working while the user edits.

### 11.3. Symbol index

The index can support multiple queries:

- Look up symbols by name or qualified name.
- Look up declaration by symbol identity.
- Find references by symbol identity.
- Find symbols by module or container.
- Find exports of a module.
- Find files depending on a module.

For large workspaces, use appropriate maps or index databases rather than scanning the entire symbol list on every request.

## 12. LSP DocumentSymbol and WorkspaceSymbol

The Language Server Protocol provides requests for the editor to retrieve symbol lists.

### 12.1. DocumentSymbol

`textDocument/documentSymbol` returns symbols in the current document. Results normally have a hierarchical structure:

~~~text
Document
  Namespace: sales
    Type: Order
      Field: id
      Field: total
    Function: calculateTax
  Rule: high-value-order
~~~

A `DocumentSymbol` can contain:

- `name`: symbol name.
- `detail`: extra info such as type or signature.
- `kind`: symbol kind.
- `tags`: status such as deprecated if supported.
- `range`: source span enclosing the full declaration.
- `selectionRange`: span of the name selected when navigating.
- `children`: child symbols.

`range` and `selectionRange` serve different purposes. `range` can encompass the entire function body; `selectionRange` covers only the function name. If `selectionRange` is too wide or misplaced, selecting a symbol in the outline produces a poor experience.

### 12.2. WorkspaceSymbol

`workspace/symbol` searches symbols across the workspace by query. Results normally include the symbol's name, kind, container, and location.

For example, when the user types `calculateTax`, the server can return:

~~~text
calculateTax
  Function
  sales.tax
  src/tax.dsl:12
~~~

`WorkspaceSymbol` is typically used for "Go to Symbol in Workspace". Results should be ranked properly, avoid unnecessary duplicates, and carry accurate locations so the editor opens the right file.

### 12.3. Hierarchical vs. flat DocumentSymbol

LSP offers hierarchical `DocumentSymbol` and flat `SymbolInformation` for legacy compatibility. The server must support whichever format matches client capabilities and protocol version. If the client does not support hierarchical document symbols, the server can return a flat list with `containerName`.

## 13. Go to Definition and Find References

### 13.1. Go to Definition

When the user places the cursor on an identifier, the editor sends `textDocument/definition`. The language server:

1. Identifies the token at the cursor position.
2. Finds the corresponding binding or reference node.
3. Resolves the reference to a symbol identity.
4. Returns the declaration's location or location link.

Example:

~~~text
// file: rules/approval.dsl
import sales.tax.calculateTax;

rule approval {
    when calculateTax(order) > threshold
    then approve(order)
}
~~~

When the cursor is on `calculateTax` in the call, the server navigates to the declaration in `sales/tax.dsl`.

### 13.2. Find References

`textDocument/references` locates places referencing the selected symbol. The server can include or exclude the declaration according to the `includeDeclaration` option.

An internal reference record might look like:

~~~text
Reference
  symbolId: symbol-1042
  uri: file:///workspace/rules/approval.dsl
  range: line 4, columns 10-22
  role: call
~~~

The reference index should store symbol identities rather than just names. Text-only search would falsely include comments, strings, and same-named symbols in unrelated scopes.

### 13.3. Unresolved references

While the user is typing or dependencies have not loaded, a reference may remain temporarily unresolved. The language server can record unresolved references and retry resolving them when the index or configuration changes. Diagnostics should distinguish temporary unresolved states from names that definitively do not exist.

## 14. Rename symbol

Rename is a refactoring operation that carries risk if implemented as plain text replacement. A safe rename typically involves:

1. Identifying the symbol at the cursor position.
2. Checking whether the new name is valid under the grammar.
3. Finding all references of that exact symbol.
4. Checking for conflicts in scopes and modules.
5. Building a `WorkspaceEdit` containing the text edits.
6. Returning the edit to the client for the user to apply.

Example renaming `calculateTax` to `computeTax`:

~~~text
Before:
import sales.tax.calculateTax;
let tax = calculateTax(order);

After:
import sales.tax.computeTax;
let tax = computeTax(order);
~~~

If another `calculateTax` function exists in a different module, it must not be changed unless it shares the same symbol identity according to language rules.

### 14.1. Prepare rename

Some clients support `prepareRename` so the server confirms the current position can be renamed and returns a range or placeholder. This keeps the editor from opening a rename prompt on a non-symbol position.

### 14.2. Name conflicts

The new name might collide with an existing variable, function, or import in scope:

~~~text
let tax = 10;
let amount = 100;
~~~

Renaming `amount` to `tax` could introduce a conflict. The server should check scope rules and return an error or reject the rename rather than producing invalid source code.

### 14.3. Multi-file rename

Workspace rename can modify multiple documents. `WorkspaceEdit` must use exact URIs and ranges. For open documents with unsaved changes, the server must rely on document versions or synchronization mechanisms to avoid applying edits against content different from what was analyzed.

## 15. Symbol identity and reference graph

A symbol identity needs to distinguish identically named declarations. It can be constructed from:

- Project or workspace identity.
- Module path.
- Container or scope identity.
- Declaration kind.
- Signature or overload key.
- Stable declaration ID if provided by the language.

Avoid using line/column positions as a long-term identity because inserting lines at the top of a file shifts positions. Nonetheless, source locations remain useful for locating the current declaration.

A reference graph describes relationships between symbols and their usages:

~~~mermaid
flowchart LR
    A["Function: calculateTax"] --> B["Call in approval.dsl"]
    A --> C["Call in invoice.dsl"]
    A --> D["Import in report.dsl"]
    E["Type: Order"] --> F["Parameter in tax.dsl"]
    E --> G["Variable in approval.dsl"]
~~~

This graph can support:

- Find References.
- Rename.
- Call hierarchy.
- Dead code analysis.
- Dependency visualization.
- Impact analysis when changing APIs.

Some references can only be resolved after type checking or overload resolution. Thus, the index should support unresolved or ambiguous states rather than forcing every name to resolve to a single symbol.

## 16. Workspace dependency graph

Beyond symbol-level references, a workspace also has a dependency graph between modules or projects:

~~~text
app
  -> sales-domain
  -> shared-types

sales-domain
  -> shared-types

reporting
  -> sales-domain
  -> shared-types
~~~

The dependency graph helps the language server:

- Determine which modules need re-indexing when a dependency changes.
- Resolve imports and packages.
- Locate the project containing a declaration.
- Avoid analyzing unrelated modules.
- Detect dependency cycles if disallowed by the language or build system.

Module-level dependencies differ from symbol-level references. One module can depend on another without referencing every symbol inside it. Keep the two concepts separate for efficient index updates.

## 17. Updating the workspace when files change

The editor sends notifications when documents open, change, save, or close. The workspace can also change when files are created, renamed, or deleted.

A language server must coordinate:

- `didOpen`: load text and create document state.
- `didChange`: apply edits and update parse/index.
- `didSave`: process saved content if needed by the server.
- `didClose`: release open-document state when appropriate.
- File watchers: detect changes on the filesystem.
- Workspace folder changes: update roots and project membership.

### 17.1. Open documents and files on disk

Editor content can differ from the saved file. When a document is open, the language server normally must treat client-synchronized content as the active source of truth for editor features. Reading from disk instead would cause definitions or references to miss unsaved edits.

When the document closes, the server can revert to filesystem content or validated caches.

### 17.2. Incremental indexing

Do not rebuild the entire workspace on every keystroke. You can:

1. Re-parse the modified document.
2. Build a new declaration index for that document.
3. Compare old and new exports or symbol signatures.
4. If public symbols did not change, update only references inside that document.
5. If the public interface changed, mark dependent modules for re-resolution.
6. Run updates in the background and publish the new index consistently.

### 17.3. File creation, rename, and deletion

When a file is renamed, its old URI is no longer valid. The language server must update module paths, file indexes, import paths, and source locations. If a file is deleted, remove its declarations and references, then emit diagnostics for broken dependents.

## 18. File watchers and scan scope

The language server can register file watchers or receive notifications from the client. Watchers keep the index up to date when files change outside the editor.

Filter watchers by:

- DSL file extensions.
- Source roots.
- Include/exclude patterns.
- Generated directories.
- Vendor and dependency caches.
- Temporary or backup files.

Watching the entire filesystem wastes resources and generates irrelevant events. Watcher rules should follow the workspace model and project configuration.

Some filesystems emit multiple events for a single save or rename. The server may need to debounce or coalesce events while ensuring the final state is never missed.

## 19. Workspace configuration and dependency resolution

The symbol index is accurate only when the language server understands how the project is configured. Key details include:

- Language version.
- Module search paths.
- Source roots.
- Dependencies and package versions.
- Conditional compilation or feature flags.
- Generated source roots.
- Case sensitivity of module paths.
- Visibility and export rules.

Example:

~~~yaml
languageVersion: 2
sourceRoots:
  - src
  - generated/dsl
dependencies:
  - name: standard-library
    version: 2.1
  - name: sales-domain
    version: 4.0
exclude:
  - build
  - .cache
~~~

This configuration is illustrative. The language server can pull equivalent details from a build system rather than requiring a dedicated file.

When configuration changes, the server may need to rebuild the module graph and symbol index. Configuration changes should be detected via watchers or notifications, reporting indexing status to the client if needed.

## 20. Workspace symbols in LSP

Workspace symbol search is typically invoked when the user wants to find a function, class, rule, or type anywhere in the project.

The request may contain a query string. The server can support:

- Prefix matching.
- Substring matching.
- Fuzzy matching.
- Qualified name matching.
- Ranking by relevance and current scope.

For example, query `tax` might find:

~~~text
calculateTax      Function   sales.tax
TaxPolicy         Type       sales.policy
taxRate           Variable   sales.config
~~~

### 20.1. Ranking

When many results match, a helpful ordering is:

1. Exact match symbols.
2. Prefix match symbols.
3. Symbols closer to the current project/module.
4. Fuzzy matches.
5. External dependencies or libraries.

This is a ranking policy, not a mandatory LSP rule. Avoid returning excessive duplicates or symbols from build outputs.

### 20.2. Partial results and cancellation

Large workspaces can contain hundreds of thousands of symbols. If supported by the protocol and client, the server can return partial results or progress while searching. Stale requests should be cancelled when the user continues typing a new query.

The server must honor cancellation so CPU is not wasted on obsolete queries. If only one query is handled at a time, avoid letting an old query block a new request for long.

## 21. Workspace symbol index and caching

The index can live in memory, on disk, or use a hybrid of both.

| Strategy | Advantages | Trade-offs |
|---|---|---|
| In-memory index | Fast queries, direct updates | Consumes RAM, lost on server stop |
| Disk cache | Faster startup after initial run | Needs versioning and invalidation |
| Lazy indexing | Skips analyzing unneeded files | Initial queries may be slower |
| Eager indexing | Ready for workspace-wide queries | Longer startup cost |
| Hybrid | Balances speed and resource usage | More complex state management |

Cache keys must capture all factors affecting results:

- File content hash or reliable timestamp.
- Language server/parser version.
- Language version.
- Project configuration.
- Dependency versions.
- Symbol index schema.

Omitting configuration or grammar version can cause the server to load an outdated index and produce wrong definitions even when source code is unchanged.

### 21.1. Index generations and consistency

When updating multiple files, the server must not let a request read half of an old index and half of a new index. A new index generation can be built in the background and swapped atomically once complete.

Each request can then read a consistent snapshot. This prevents references and workspace searches from mixing deleted symbols with newly added ones.

## 22. Multi-project workspaces and external dependencies

A workspace can contain multiple projects with differing configurations. The language server must know which project owns each file and which dependencies are visible.

Example:

~~~text
workspace/
  application/
    project.dsl.yml
    src/
  domain/
    project.dsl.yml
    src/
  tools/
    project.dsl.yml
    src/
~~~

A file in `application` may depend on `domain`, yet not necessarily be permitted to import symbols from `tools`. Dependency resolution must obey the build graph rather than merely checking whether files sit in the same workspace.

For external packages, the server can use:

- Package metadata.
- Bundled export indexes.
- Source archives.
- Generated symbol databases.
- API stubs or declaration files.

Parsing all dependency source code is unnecessary if packages provide sufficient symbol metadata. This saves indexing time and memory.

## 23. Symbols in generated sources

A DSL may generate code or declaration files. The language server must decide whether generated sources participate in the workspace symbol index.

Possible situations:

- Generated sources are targets the debugger needs to navigate to.
- Generated declarations define a module's API.
- Generated code is merely a temporary artifact duplicating symbols from the DSL source.
- Users should not directly rename generated symbols.

Source-to-generated links can be recorded:

~~~text
DSL declaration:
  rules/approval.dsl:12

Generated declaration:
  build/generated/ApprovalRule.java:30

Origin:
  symbol-approval-01
~~~

When the editor selects a symbol in a generated file, the language server can navigate back to the DSL source if a source map exists. If generated sources are indexed like regular files without mapping, `WorkspaceSymbol` results can duplicate original DSL symbols.

Establish a clear policy:

- Whether generated sources are indexed.
- Whether generated symbols are shown or hidden.
- Whether Go to Definition prefers DSL source or generated files.
- Whether Rename modifies DSL source, generated source, or both.
- Whether generated files are permitted to be edited manually.

## 24. WorkspaceEdit and multi-document operations

Features like Rename or code actions can modify multiple files. LSP represents changes using `WorkspaceEdit`, consisting of text edits keyed by URI and range, or versioned document changes.

Renaming a module may require:

- Renaming the file.
- Updating imports.
- Updating qualified names.
- Modifying manifests or dependency references.
- Updating generated artifacts if applicable.

The server must check permissions and conflicts before returning edits. The client applies the edits or prompts for confirmation depending on its capabilities. If a file changed after the server analyzed it, version checks prevent overwriting newer content.

## 25. Error handling and workspace state

A workspace may temporarily be in an incomplete state:

- Invalid build file.
- Unfetched dependencies.
- A source file currently half-written.
- Undetermined project root.
- Indexing in progress.
- Generated sources not yet built.
- File deleted or renamed mid-request.

The language server should distinguish between:

- Symbol definitively does not exist.
- Symbol unresolved due to missing dependencies.
- Indexing still in progress.
- File failed to parse cleanly.
- Broken workspace configuration.

If every state is reported as an undefined symbol, users will get flooded with false diagnostics whenever a project opens or dependencies are downloading.

Progress notifications or indexing status can be provided. Features needing only document scope, such as lexical highlighting or partial completion, can continue functioning before workspace indexing completes.

## 26. Performance and scalability

Large workspaces may hold thousands of files and millions of symbols. The language server must optimize both indexing and request latency.

Techniques:

1. Incremental parsing and indexing.
2. Re-resolving dependent modules only when public interfaces change.
3. Versioned AST and symbol index caches.
4. Partitioning indexes by project or module instead of a single unpartitioned global map.
5. Lazy loading dependency metadata.
6. Snapshots or read-copy-update so requests read consistent indexes.
7. Cancelling stale requests when the client no longer needs results.
8. Limiting `WorkspaceSymbol` results and supporting partial results.
9. Monitoring memory, indexing time, and request latency.

Not every file edit requires re-indexing the entire workspace. Renaming a local variable typically updates only that document. Changing a public type or exported function signature may require re-resolving dependent modules.

## 27. Security and workspace access permissions

Workspaces can contain proprietary source code, config files, secrets, or sensitive data. The language server must:

- Read only files within the allowed workspace or dependency roots.
- Respect ignore/exclude configurations.
- Avoid following symlinks outside the workspace unless permitted by policy.
- Never execute arbitrary build scripts or plugins merely to index.
- Never send source or symbol metadata to external services without authorization.
- Validate URI schemes and file access.
- Avoid writing sensitive content to logs.

If the language server runs in a remote or multi-tenant environment, workspace identities and index caches must be isolated to prevent symbol leaks across projects or users.

## 28. Testing symbol and workspace features

The language server should be tested layer by layer:

### 28.1. Symbol extraction

Create files containing namespaces, types, functions, fields, parameters, local variables, and rules. Verify symbol names, kinds, containers, and source ranges.

### 28.2. Scope resolution

Test lexical scopes, shadowing, import aliases, wildcard imports, and overloads. Verify references bind to the right symbols.

### 28.3. Document symbols

Verify the `DocumentSymbol` tree has proper parent/child structure, `range` encloses the declaration, and `selectionRange` covers only the name.

### 28.4. Workspace symbols

Create multiple files and modules. Test prefix, substring, or fuzzy queries per server policy, along with container and location metadata.

### 28.5. Definition and references

Place the cursor on identifiers, verify definition returns the exact file, and verify references include only semantic usages.

### 28.6. Rename

Verify rename updates declarations, references, and related imports without altering strings, comments, or same-named symbols in other scopes. Test conflict detection and document versions.

### 28.7. Incremental updates

Modify a declaration, delete a file, rename a file, and change configuration. Verify the index updates and retains no stale results.

### 28.8. Multi-root workspaces

Open multiple projects and test same-named symbols, dependencies, and rename boundaries across roots.

### 28.9. Large workspaces and cancellation

Test indexing time, memory, partial results, and cancellation of unneeded queries.

## 29. Common design mistakes

### Using names as symbol identities

Two same-named variables in different scopes get merged. Use distinct identities and retain scope/container metadata.

### Finding references via text search

Comments, strings, and identically named symbols leak into results. Resolve references to symbols before querying.

### Indexing only open files

Definition or `WorkspaceSymbol` fails to locate declarations in other files. Build a workspace index or index on demand.

### Scanning the entire workspace after every keystroke

Editor becomes sluggish and CPU spikes. Use incremental indexing, dependency graphs, and caching.

### Failing to track project configuration

Imports resolve against wrong search paths or language versions. Include configuration in the workspace model and cache keys.

### Failing to distinguish document scope from workspace scope

Completion may suggest out-of-project symbols or omit imported ones. Enforce clear visibility and dependency rules.

### Indexing generated sources redundantly

A declaration appears twice in `WorkspaceSymbol`. Maintain source mappings and precedence rules for generated artifacts.

### Applying stale asynchronous results

Stale requests overwrite newer indexes or semantic state. Use document versions, index generations, and cancellation.

### Ignoring multi-root workspaces

Caches and identically named symbols bleed across projects. Partition indexes by workspace/project identity.

## 30. Workflow for building symbol and workspace support

When implementing symbol support for a DSL, you can proceed in this sequence:

1. **Define symbol kinds.** List declarations and meaningful symbols in the language.
2. **Design symbol identity.** Distinguish duplicate names, overloads, and declarations in different scopes.
3. **Build the scope model.** Define lexical scopes, visibility, shadowing, and import precedence.
4. **Build the document symbol tree.** Keep source ranges and selection ranges accurate.
5. **Define the workspace model.** Project roots, source roots, modules, dependencies, and multi-root support.
6. **Design the index.** Collect declarations, exports, references, and dependencies.
7. **Integrate LSP requests.** `DocumentSymbol`, `WorkspaceSymbol`, `Definition`, `References`, and `Rename`.
8. **Support incremental updates.** Document sync, file watchers, file renames/deletions, and configuration changes.
9. **Manage caches and snapshots.** Attach versions, preserve consistency, and support cancellation.
10. **Test and observe.** Measure indexing speed, memory, request latency, and symbol resolution accuracy.

Start with `DocumentSymbol` and Go to Definition within a single file, then expand to workspace indexing, references, and rename. As project scale grows, add dependency graphs, caching, and incremental indexing guided by measurements.

## 31. End-to-end example: locating symbols in a workspace

Suppose the workspace contains:

~~~text
project/
  dsl-project.yml
  src/
    sales/
      tax.dsl
      approval.dsl
    shared/
      money.dsl
~~~

In `tax.dsl`:

~~~text
namespace sales.tax;

function calculateTax(order: Order): Money {
    return order.total * taxRate;
}
~~~

In `approval.dsl`:

~~~text
namespace sales.approval;

import sales.tax.calculateTax;

rule review {
    when calculateTax(order) > money(1000000, VND)
    then requireManualReview(order.id)
}
~~~

The language server can perform:

1. Read `dsl-project.yml` to determine source roots and module paths.
2. Index the `calculateTax` declaration in `tax.dsl`.
3. Index the `review` declaration in `approval.dsl`.
4. Resolve the `calculateTax` import to the function's symbol identity in `tax.dsl`.
5. Resolve the `calculateTax` call inside the condition.
6. When the user invokes Go to Definition, return the declaration location.
7. When the user invokes Find References on the declaration, return the import and call site.
8. When the user invokes Rename, build a `WorkspaceEdit` updating the declaration, import, and call site.

If the user renames the function in `tax.dsl`, the language server needs to update only that document and its direct dependents. Other requests can continue reading the previous index snapshot until the new snapshot is ready, provided the server never mixes states across generations.

## 32. Conclusion

A symbol is the semantic identifier for a DSL construct; the workspace is the project scope organizing symbols, modules, files, and dependencies. The language server must combine document scope with workspace scope to understand declarations, resolve imports, locate definitions and references, and support safe refactoring.

A solid architecture defines clear symbol identities, builds scope and dependency graphs, indexes declarations before resolving references, and updates indexes in response to document and workspace changes. LSP requests such as `DocumentSymbol`, `WorkspaceSymbol`, `Definition`, `References`, and `Rename` all share that same symbol model foundation.

When workspaces grow large or span multiple projects, incremental indexing, versioned caches, consistent snapshots, cancellation, and multi-root isolation become critical. By properly distinguishing symbols from text occurrences, documents from workspaces, and source files from generated artifacts, a language server delivers accurate navigation and refactoring while staying responsive as projects evolve continuously.
