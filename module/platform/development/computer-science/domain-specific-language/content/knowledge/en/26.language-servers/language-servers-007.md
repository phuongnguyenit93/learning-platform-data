# Reference Navigation

In a DSL (Domain-Specific Language), authors commonly name entities, data types, functions, rules, workflows, variables, and properties, then use those names across many places. When trying to understand where a symbol is used, users want to inspect every location referencing it instead of manually searching for matching text strings. **Reference navigation** is the set of editor and language server capabilities that find, list, and navigate to locations referencing a specific symbol.

Reference navigation is commonly exposed via **Find All References** or **Go to References**. The user places the cursor on a symbol name, invokes the command, and receives a list of locations semantically linked to that symbol. Results may reside in the same file, across modules, in dependencies, in generated files, or in open documents.

To perform this accurately, the language server must understand symbol identity and resolve names just like the compiler. It must distinguish genuine references from identically spelled strings, handle scopes, imports, overloads, and shadowing, keep the workspace index updated when files change, and return source locations to the editor. This capability also underpins symbol renaming, API usage discovery, and change-impact analysis.

## 1. What is reference navigation?

A reference is a location in a program that uses or depends on a declared symbol. Reference navigation locates such sites and allows the user to jump directly to them.

Example:

```text
// model/order.dsl
entity Order {
    id: OrderId
    total: Money
}
```

```text
// rules/shipping.dsl
import model.Order

rule freeShipping {
    when order.total >= minimumTotal
    then createShipment(order)
}
```

When the cursor rests on the `Order` declaration, Find All References can list imports, type annotations, calls, or property accesses related to the `Order` symbol per DSL semantics. If the user places the cursor on `total`, results should include only references to the field `Order.total`, not every occurrence of the string `total` in the workspace.

### 1.1. Reference navigation vs. text search

Text search returns every span matching a character sequence. Reference navigation returns locations resolved to the same symbol.

```text
let status = "DRAFT"
log("status")
if status == PAID {
    submitOrder()
}
```

The string `"status"` inside the `log` call is not a reference to the `status` variable. The identifier inside the condition is a reference. Text search cannot tell these two apart; the language server uses the parser and semantic model to distinguish them.

### 1.2. References can represent different kinds of usage

A reference may read a variable, write a variable, call a function, access a field, use a type in an annotation, or import a symbol. Some editors also classify references by role so users understand how the symbol is used.

### 1.3. Reference navigation and declaration sites

Go to Definition finds where a symbol is defined. Find All References finds where a symbol is used. The two features complement each other: one traces origin, while the other reveals impact scope and usage patterns.

## 2. Distinguishing related navigation operations

Editors can expose several operations with distinct goals:

| Operation | Question answered |
|---|---|
| Go to Definition | Where is the symbol defined? |
| Go to Declaration | Where is the symbol declared? |
| Go to Implementation | Which implementations exist for this contract or interface? |
| Find All References | Which locations reference this symbol? |
| Find Usages | Where is the symbol used, often categorized by usage kind? |
| Document Highlight | What are the related occurrences in the current file? |
| Rename Symbol | How can the symbol be renamed and its references updated? |
| Call Hierarchy | Where is this function called from and which functions does it call? |

Editors may name or combine certain operations differently, yet the language service should keep semantics clear. For instance, Find All References is not synonymous with Call Hierarchy: one finds locations referencing a symbol, whereas the other analyzes function call relationships.

## 3. Symbol identity as the foundation of reference navigation

To determine whether two positions reference the same symbol, the language server needs a semantic identifier for each symbol. A display name alone is insufficient because multiple symbols can share the same name.

Example:

```text
module sales.orders
enum Status { DRAFT, PAID }

module billing.payments
enum Status { PENDING, SETTLED }
```

`Status` in the `sales` module and `Status` in the `billing` module are two distinct symbols. Reference navigation must locate the exact usages belonging to each symbol.

A symbol record can contain:

| Field | Purpose |
|---|---|
| Symbol ID | Internal identifier for the symbol |
| Name | Display name |
| Qualified name | Name including module or namespace |
| Kind | Type, entity, function, field, rule, variable, etc. |
| Owner | Owning module, scope, or type |
| Signature/type | Type, parameters, and return type |
| Definition location | URI and range of the declaration |
| Visibility | Private, module, public, or another level |
| Origin | DSL source, built-in, dependency, or generated |

### 3.1. Why not use names as keys?

Suppose two functions share a name:

```text
function format(value: Money): String
function format(value: Date): String
```

The call `format(order.total)` references only the overload taking `Money` if `order.total` has type `Money`. If the index only stores the string `format`, results will mix references from both overloads.

### 3.2. Symbol IDs and reference binding

In the AST or semantic model, every identifier reference should be bound to a concrete symbol ID after name resolution. The reference index can map each symbol ID to a list of source locations.

```text
ReferenceIndex
├── symbol: sales.Order
│   ├── rules/shipping.dsl:1:8
│   ├── rules/refund.dsl:3:15
│   └── tests/order.dsl:7:12
└── symbol: billing.Invoice
    ├── reports/monthly.dsl:2:10
    └── rules/billing.dsl:4:20
```

### 3.3. How stable is symbol identity?

Internal IDs can be scoped to a workspace or build. When a file is edited, a symbol ID may be reused if the compiler identifies the same declaration; otherwise, the index must update both declaration and references. IDs do not necessarily have to be stable across every compiler version, though caches must detect when old IDs are no longer valid.

## 4. Which locations count as references?

The language must clearly define which kinds of usage are included in results.

| Reference kind | Example |
|---|---|
| Variable read | `if total > limit` |
| Variable write | `total = 0` |
| Property read/write | `order.status = PAID` |
| Function call | `calculateTax(order)` |
| Type usage | `value: Money` |
| Import | `import model.Order` |
| Enum member usage | `status == OrderStatus.PAID` |
| Inheritance/implements | `entity Employee extends Person` |
| Generic constraint | `T: Comparable` |
| Annotation reference | `@Table(Customer)` |
| Macro/template reference | `generateEntity(Order)` |

Comments, string literals, and examples in documentation are generally not semantic references unless the DSL defines explicit linking or embedded language mechanisms.

### 4.1. Is the declaration included in results?

Many APIs let callers choose whether to include the declaration location. Users running Find All References might want only usages, or the declaration too for a complete list.

The editor should clearly distinguish the declaration location if returned, preventing users from mistaking the declaration for a usage site.

### 4.2. Read and write references

For mutable variables or properties, distinguishing reads from writes is very useful:

```text
let initial = account.balance       // read
account.balance = initial + amount  // read + write
resetBalance(account)               // may be a write via call
```

Accurate classification may require AST and function-semantics analysis. A call might mutate data even when syntax looks read-only; the language server should assert read/write roles only when supported by effect metadata or contracts.

### 4.3. Type references and value references

A name may appear in a type context or a value context. If the DSL maintains separate namespaces for types and values, the reference index must track the namespace kind to avoid conflating identically named symbols.

## 5. From cursor position to a list of references

When a user invokes Find All References, the editor sends the document and cursor position. The language server identifies the symbol at that position and queries the reference index.

General flow:

```text
Editor position
      |
      v
Find token and AST node
      |
      v
Resolve reference to symbol ID
      |
      v
Query reference index
      |
      v
Filter by scope / workspace / options
      |
      v
Map to document URI and source ranges
      |
      v
Return locations to editor
```

### 5.1. Locating the token at the cursor position

The language server receives a document URI and position. It locates the identifier or AST node covering that position. If the cursor sits on the dot in `order.total`, the server can pick the adjacent token per editor convention or return no symbol.

### 5.2. Identifying the AST node

The parser identifies what role the token plays: identifier expression, type name, import path, field access, or part of a declaration. This step separates semantic references from plain text.

### 5.3. Resolving the symbol

The resolver applies scopes, imports, namespaces, aliases, visibility, generic substitutions, and overload resolution. The outcome is a specific symbol or a set of candidates if information is incomplete.

### 5.4. Querying the reference index

Once a symbol ID is obtained, the server retrieves the list of reference locations. Results can be filtered by workspace, module, document, reference kind, or the include-declaration option.

### 5.5. Mapping to locations

Every reference needs an accurate URI and range. The editor uses these locations to display the results panel, open files, or highlight positions.

## 6. Resolving references across scopes

Reference navigation must obey the DSL's scoping rules. With lexical scoping, a name typically resolves to the innermost enclosing binding at the reference site.

```text
let status = "NEW"

function processOrder() {
    let status = "REVIEW"
    log(status)
}
```

The `status` reference in `log(status)` belongs to the local variable in `processOrder`. Find All References on the outer variable must not include this site.

### 6.1. Shadowing

When an inner variable shadows an outer one, each identifier reference must bind to its respective declaration. The reference index must never group solely by name.

### 6.2. Closure capture

Closures can reference bindings declared in enclosing scopes. Usages inside the closure remain references to the captured symbol, even if the closure executes after the outer function returns.

### 6.3. Function parameters

A parameter is its own symbol. An identically named identifier in an outer scope must not be conflated with references to the parameter.

### 6.4. Module and global scope

References to module-level constants, functions, or types must resolve through imports/exports and namespaces. Global or built-in symbols can be indexed separately to support workspace-wide navigation.

## 7. References across imports and multiple modules

In multi-file DSL projects, a symbol can be referenced via direct imports, aliases, wildcards, or re-exports.

Example:

```text
// rules/shipping.dsl
import sales.Order as Purchase

function shippingCost(order: Purchase): Money {
    return order.total
}
```

Both `Purchase` and `Order` in the import can be treated as references to the `sales.Order` symbol, depending on the language's reference policy. The field access `order.total` references the field symbol `Order.total`.

### 7.1. Aliases

An alias is a local name for an imported symbol. References to the alias must link back to the original symbol, while optionally recording alias usages so users see how the symbol is used within the current module.

### 7.2. Wildcard imports

With a wildcard import, not every symbol in the module is automatically referenced. Only symbols actually used at corresponding identifiers belong to the reference set. The wildcard import itself can be tracked separately as a dependency or import reference.

### 7.3. Re-exports

When module A re-exports a symbol from module B, users may want to know both where the original symbol is used and where usages pass through the re-export. The reference index can store both symbol origin and export edges to support navigation and dependency analysis.

### 7.4. Dependency packages

References may live inside dependency packages if their sources are installed and indexed. If only binary/interface metadata is present, the language server may know only the declaration and lack full source usages. Results should accurately reflect the actual indexed scope.

## 8. References with overloads and generics

Overload resolution determines which specific function a call references.

```text
function format(value: Money): String
function format(value: Date): String

let label = format(order.total)
let dateLabel = format(order.createdAt)
```

The reference from `format(order.total)` belongs to the `format(Money)` overload; the reference from `format(order.createdAt)` belongs to the `format(Date)` overload once the respective types are resolved.

### 8.1. Undetermined overloads

If argument types are unknown or dynamic, the language server may have multiple candidates. It should report ambiguity or candidate sets rather than silently merging all overloads into one reference group.

### 8.2. Generic instantiations

A generic function can be called with different concrete type arguments. References are normally grouped by the generic declaration, though users occasionally want to filter by a specific instantiation. The language server can store both the generic symbol and instantiated symbols to support both views.

### 8.3. Extension methods and implicit conversions

If the DSL supports extension methods or implicit conversions, call syntax may not name the owner explicitly. The resolver must determine the exact selected symbol; otherwise, Find All References may miss sites or include unrelated candidates.

## 9. Reference index in a language server

To locate references quickly, a language server typically maintains an index mapping symbols to usage sites.

Conceptual structure:

```text
WorkspaceIndex
├── SymbolTable
│   ├── symbol ID -> metadata
│   └── module -> exported symbols
├── ReferenceIndex
│   ├── symbol ID -> locations
│   └── document URI -> references
└── DependencyGraph
    ├── module imports
    └── API dependencies
```

### 9.1. Index by symbol

Querying by symbol ID returns a location list quickly. This is the primary structure for Find All References.

### 9.2. Index by document

Indexing by document lets the server delete or replace all references originating from a file whenever that file changes. The server re-parses the file, builds the new reference set, and updates the index by version.

### 9.3. Index by module

Partitioning by module/package enables independent loading and updates, especially in large workspaces. The dependency graph reveals which modules may be affected when another module's API changes.

### 9.4. Persisted indexes

Indexes can be persisted across workspace sessions. Caches must be keyed by content hash, compiler version, DSL schema, dependency versions, and build configuration. Whenever any factor influencing name resolution changes, affected indexes must be invalidated.

## 10. Building and updating the reference index

Several indexing strategies exist depending on workspace size and responsiveness requirements.

### 10.1. Full indexing

When opening a workspace, the server scans files, parses them, and collects declarations along with references. This produces a complete index at the cost of startup time and memory.

### 10.2. Incremental indexing

When a file changes, the server re-parses only that file and replaces its prior index entries. If exported APIs changed, affected consumers may need re-resolution.

### 10.3. Lazy indexing

The server can index files only when opened or referenced. This lowers startup cost, though Find All References results may be incomplete until workspace indexing finishes.

### 10.4. Hybrid indexing

A practical strategy is indexing declarations across the workspace first, then indexing full references for open or queried modules. When the user requests a workspace-wide search, the server expands the index on demand.

### 10.5. Handling deleted or renamed files

When a document is deleted, all reference entries belonging to it must be removed. When renamed, the new URI must be recorded and the dependency graph updated; never retain locations pointing to the old file.

## 11. Language Server Protocol: textDocument/references

The Language Server Protocol (LSP) provides a standard request for editors to ask for references, typically named `textDocument/references`.

The request includes the document URI, position, and context. Context includes `includeDeclaration` indicating whether results should include the declaration site.

Example JSON request:

```json
{
  "textDocument": {
    "uri": "file:///workspace/rules/shipping.dsl"
  },
  "position": {
    "line": 8,
    "character": 21
  },
  "context": {
    "includeDeclaration": false
  }
}
```

The example illustrates the structure; `line` and `character` in LSP normally use zero-based indexing. The server must honor the position encoding negotiated with the client.

### 11.1. Response locations

The server returns a list of locations, each containing a URI and range. The editor can use this list to populate the references panel, open individual files, or highlight locations.

### 11.2. Include declaration

When `includeDeclaration` is `false`, the server generally returns only references. When `true`, the declaration can be included in the list. The server must honor this option, and the editor should distinguish declarations from usages when the protocol or UI supports it.

### 11.3. No references found

If no matching locations exist, the server returns an empty list. This is a valid response, not a protocol error.

### 11.4. Request cancellation

Large workspaces can make queries slow. The server should support cancellation and stop computing results for requests superseded by newer user actions.

### 11.5. Partial results and progress

For large result sets, the server can use progress or partial result mechanisms supported by the protocol. Editors can display incremental results, while handling deduplication and cancellation properly.

## 12. Source locations and position encoding

Every reference needs an exact source location. A location normally comprises a document URI and a range spanning the used identifier or node.

Example:

```text
ReferenceLocation
├── uri: file:///workspace/rules/shipping.dsl
└── range:
    ├── start: line 8, character 21
    └── end:   line 8, character 25
```

### 12.1. Token ranges and AST ranges

A reference range typically spans the used name, not the entire statement. For field access `order.total`, the range may cover just `total`; for qualified name `sales.Order`, it may cover the whole qualified name or the active segment depending on editor semantics.

### 12.2. Unicode

Internal lexers may track UTF-8 byte offsets while the editor protocol uses UTF-16 or another negotiated encoding. The server must convert consistently so highlights align properly, especially on lines containing emojis or non-BMP characters.

### 12.3. Unsaved files

Reference locations must reflect the current document snapshot. If a user renames a variable in an unsaved buffer, an index relying on the stale file on disk will return wrong positions.

### 12.4. Generated locations

If a reference appears inside a generated file, the URI may refer to the generated file or a virtual document. The server must ensure the editor can open that URI or map the location back to the corresponding DSL source.

## 13. Search scopes

Find All References can search across different scopes. Clearly define the default scope and how users can expand it.

| Scope | Contents |
|---|---|
| Current document | Only the active file |
| Current module | Files belonging to the active module |
| Workspace | Files in the open project |
| Dependencies | Sources of referenced packages |
| Standard library | Built-ins or standard library with metadata |
| Generated sources | Generated code and origin metadata |

### 13.1. Workspace references

The workspace is the standard scope for Find All References. The server must know which files belong to the workspace and which are excluded, such as build outputs, caches, or unindexed vendor directories.

### 13.2. External dependencies

Not every dependency ships source code. Without full reference indexing, the server might find usages only within the current workspace. The UI or documentation should communicate this boundary.

### 13.3. Multi-root workspaces

An editor can open multiple project roots. Reference queries must know whether to search the current root or all roots. Symbol IDs must distinguish identically named symbols across roots and dependency versions.

### 13.4. Generated and build folders

Indexing generated files can create duplicates or noisy results. They can be excluded by default from source reference lists while retaining origin mappings to navigate between DSL and generated code when needed.

## 14. References to fields, properties, and member access

Field references are often harder than variable references because the receiver's type must be determined.

Example:

```text
entity Order {
    total: Money
}

entity Invoice {
    total: Decimal
}

let orderTotal = order.total
let invoiceTotal = invoice.total
```

Both fields are named `total`, yet they are distinct symbols. The resolver must inspect the receiver's type (`Order` or `Invoice`) to identify the member.

### 14.1. Inherited members

If `Employee` inherits from `Person`, the reference `employee.name` may resolve to the field declared in `Person`. Find All References on `Person.name` should include accesses through subtype receivers when semantics treat them as the same symbol.

### 14.2. Extension members

Extension properties or methods can be attached to a type outside its primary declaration. The resolver must determine which extension is imported and selected at the call site.

### 14.3. Dynamic property access

With syntax like `record[fieldName]`, the field may be chosen at runtime. If `fieldName` is a dynamic expression, the language server cannot pinpoint a single static symbol. It can offer candidates or mark the results as incomplete.

## 15. Read/write references and impact analysis

Knowing where a variable is used is useful; knowing whether it is read or written is even more useful.

Example:

```text
var retryCount = 0

function retry() {
    retryCount = retryCount + 1
    log(retryCount)
}
```

The first reference on the right-hand side is a read; the assignment target is a write; the argument passed to `log` is a read.

### 15.1. Read references

Read references consume a symbol's value. They help locate logic depending on a variable or field.

### 15.2. Write references

Write references mutate a binding or state. They help trace where data changes and support mutation analysis.

### 15.3. Read-write references

Operations like `count += 1` both read the old value and write the new value. The language server can classify them as read-write.

### 15.4. Indirect writes

A call like `resetAccount(account)` may modify `account.balance`. If the language server has effect metadata or contracts, it can indicate indirect writes. Otherwise, avoid claiming certainty because side effects may lie inside the implementation.

### 15.5. Finding state mutations

A Find Usages UI can filter by reads, writes, and call sites. This is helpful when investigating why state changed or auditing every place that can write to a field.

## 16. References in macros, templates, and generated code

A DSL can feature macros or templates that produce symbols and references upon expansion.

Example:

```text
generateEntity(Customer)
```

The macro might generate an `id` field, constructor, or methods. References to generated symbols might not appear directly in source text.

### 16.1. Origin mapping

The compiler can store mappings from generated nodes back to macro invocations and template definitions. Reference navigation can:

- Display the invocation site in the DSL.
- Display the template generating the symbol.
- Open a generated virtual document.
- Return multiple locations if users need both source and expansion.

### 16.2. Generated references

References produced by code generation should not be mixed with user-written references when the user wants DSL source usages. A filter toggle such as "include generated code" can be offered.

### 16.3. Source maps

Source maps must retain both source ranges and generated ranges. For reference queries, the server can use mappings to translate locations from the generated representation back to DSL source or vice versa.

## 17. Dynamic references and limits of static analysis

Not every reference can be known ahead of execution.

Example:

```text
let handlerName = config["handler"]
invokeByName(handlerName, order)
```

If function names are derived from runtime data, a static resolver cannot determine with certainty which function is called. Find All References may omit dynamic invocations or show only candidates inferred from schema/configuration.

### 17.1. Reflection

Reflection allows programs to look up types or methods by string names at runtime. Static reference navigation generally cannot guarantee completeness when names live only in data or configuration.

### 17.2. String-based references

A DSL may designate certain string literals as symbol references, such as workflow names in configuration. In such cases, the parser or schema must mark them as embedded references so the language server can resolve them.

### 17.3. Plugins and extension points

Plugins can register symbols after runtime startup. The language server can index only plugins declared in the workspace or installed metadata. Results should reflect scope and certainty.

### 17.4. Reference completeness

Do not claim a reference list is exhaustive in the presence of dynamic dispatch, reflection, or unindexed dependency sources. A "workspace results" status can be displayed along with an explanation of what cannot be statically analyzed.

## 18. Updating the index and avoiding stale references

The reference index becomes outdated as files change, modules are renamed, or dependency versions update.

### 18.1. Document versions

Whenever a document changes, the server should tag snapshots and parse results with a version. Reference entries must be replaced with results from the latest version.

### 18.2. File-level invalidation

When a file changes, the server can remove all references produced by that file and insert the fresh set. This avoids trying to locate and patch individual stale entries in the index.

### 18.3. Dependency-level invalidation

When a module's public symbols change, dependent modules may need re-resolution. A dependency graph limits the invalidation blast radius.

### 18.4. Renames and deletions

When a file is renamed or deleted, the reference index must update URIs and remove stale locations. When a symbol is deleted, unresolved references must become semantic errors rather than keeping stale links.

### 18.5. Requests running during edits

A Find All References query may execute while the user continues editing code. The server must operate on a consistent snapshot, support cancellation, and avoid returning results from an index version incompatible with the document position.

## 19. Reference navigation and Rename Symbol

Find All References underpins Rename Symbol, though rename imposes stricter requirements.

### 19.1. Find references

Find references only reads the index and returns locations. It does not modify files.

### 19.2. Rename

Rename must:

1. Resolve the symbol at the cursor position.
2. Find every reference and declaration needing updates.
3. Separate semantic references from unrelated strings/comments.
4. Generate edits with document URIs and ranges.
5. Check for collisions with other symbols and scopes.
6. Apply changes atomically or via the editor's workspace edit mechanism.

### 19.3. Why does rename need stricter checks?

A single wrong reference location can break the program during a rename. Dynamic references, macro expansions, or string-based references may require special rules or explicit user confirmation.

### 19.4. Rename and file/module names

Renaming a symbol does not automatically rename files or modules. If the DSL ties filenames to symbol names, the language server must advertise and handle file operations separately.

## 20. Presentation of Find All References results

Results should help users understand where a symbol is used and jump to the desired location.

### 20.1. Grouping by file

For multiple references, editors usually group results by URI/file and list individual lines. Users can open any location and inspect surrounding context.

### 20.2. Preview and context

Previews can show the line containing the reference alongside a few neighboring lines. Highlight the exact identifier range rather than just the entire line.

### 20.3. Reference kinds

If the server provides read/write/call/type metadata, the UI can support filtering by kind. If the protocol only returns locations, the client can display a simple list of positions.

### 20.4. Declarations in results

When including declarations, the UI should visually distinguish definition sites from usage sites.

### 20.5. Large result sets

For symbols referenced in thousands of places, the UI may need progress indicators, display limits, file/module filters, or incremental loading. The server must not silently truncate results without notifying the user.

### 20.6. Navigation history

When opening a reference, the editor should maintain navigation history so users can return to the search view or their prior position.

## 21. Performance and scalability

In large workspaces, parsing every file on each request to find references is slow. A reference index shifts most of the work into the indexing phase.

Common techniques:

- Index by symbol ID for direct lookups.
- Reverse index by document for fast file updates.
- Incremental parsing and semantic analysis.
- Dependency graphs for module-level invalidation.
- Query caching keyed by symbol ID and workspace version.
- Lazy loading of dependency sources.
- Cancellation and partial progress for large requests.
- Limiting unnecessary indexing of generated folders.

### 21.1. Query complexity

If the reference index stores location lists per symbol, queries approach \(O(k)\), where \(k\) is the number of returned results, instead of scanning all \(N\) tokens in the workspace. Index build and update costs still need to be factored in.

### 21.2. Memory

Symbol IDs, URIs, ranges, and reference kinds can be stored compactly. Keeping full ASTs for every file in memory is unnecessary if source maps and semantic metadata suffice for queries.

### 21.3. Cache invalidation

Caches must be tied to workspace version and dependency state. Keying caches solely by symbol name can return wrong results when scopes or modules change.

## 22. Security and workspace boundaries

Reference navigation is typically read-only, yet the language server must still handle paths and dependencies safely.

Key considerations:

- Index only files within permitted workspace or dependency roots.
- Normalize URIs and canonical paths to prevent path traversal.
- Handle symlinks according to an explicit policy.
- Do not arbitrarily fetch sources over the network merely to find references.
- Cap file size and nesting depth when parsing untrusted dependencies.
- Prevent virtual URIs from tricking the editor into opening out-of-scope resources.
- Never leak sensitive paths or metadata from other environments.

In multi-root workspaces, clearly specify whether a query searches the current root or all roots. Identically named dependencies across two projects must not be merged if they have different versions or symbol identities.

## 23. Diagnostics and when no references are found

Zero results can be completely normal. Occasionally, however, finding no references signals an incomplete index or resolver.

Common causes:

- Cursor is not positioned on a symbol reference.
- Symbol could not be resolved due to syntax or type errors.
- Symbol genuinely has no usages within the search scope.
- Some files have not been indexed yet.
- Dependency sources are unavailable.
- Symbol is dynamic or reflection-based.
- Index is stale or outdated.
- URI or source location no longer exists.

The language server should distinguish "no references found" from "reference search incomplete" whenever possible. The UI can display indexing status or the searched scope.

### 23.1. Ambiguous symbols

If a reference position yields multiple candidates, the server must use type/context to disambiguate. If still ambiguous, return the candidates or a diagnostic instead of merging usages of every same-named symbol.

### 23.2. Error-tolerant parsing

When a file has syntax errors, the parser can preserve a partial AST. The language server can still locate references in unaffected regions, while avoiding inconsistent semantic models.

## 24. Comprehensive example: finding references in a multi-module DSL

Workspace:

```text
workspace/
├── common/
│   └── money.dsl
├── sales/
│   ├── order.dsl
│   └── customer.dsl
└── shipping/
    └── rules.dsl
```

`common/money.dsl`:

```text
module common
export type Money {
    amount: Decimal
    currency: CurrencyCode
}
```

`sales/order.dsl`:

```text
module sales
import common.Money

export entity Order {
    id: OrderId
    total: Money
    shippingFee: Money
}
```

`shipping/rules.dsl`:

```text
module shipping
import sales.Order

rule freeShipping {
    when order.total.amount >= 1_000_000
    then order.shippingFee = Money.zero(VND)
}
```

When the user selects `Order.total` and invokes Find All References, the language server must:

1. Resolve `total` to the field symbol belonging to `sales.Order`.
2. Query the reference index by the field's symbol ID.
3. Locate field accesses like `order.total` without mixing them with `Invoice.total`.
4. Optionally include the field declaration if `includeDeclaration` is enabled.
5. Return URIs/ranges for each location.
6. The editor groups results by file and highlights the exact `total` token.

If the user selects `Money`, results will include the type annotation in `Order.total`, other fields of type `Money`, constructor calls, or function signatures referencing this type. Exact results depend on the DSL's reference definition and whether the relevant files have been indexed.

## 25. Testing reference navigation

Tests should verify symbol identity, scope boundaries, and source ranges.

Key test cases:

- One variable referenced multiple times in the same file.
- Two identically named variables in different scopes.
- Shadowing and closure capture.
- Identically named function overloads.
- Identically named fields on two entities.
- References via imports, aliases, and re-exports.
- Type references and value references sharing a name.
- Inherited fields and extension methods.
- Read, write, and read-write usages.
- Including or excluding declarations.
- References in dependency packages.
- Built-in and generated symbols.
- Dynamic/reflection references not statically resolved.
- Unsaved documents and newer document versions.
- File rename/deletion and incremental index updates.
- Multi-root workspaces and multi-version dependencies.
- Unicode source ranges.
- Cancellation and large results/partial progress.
- Rename backed by the reference set.

### 25.1. Resolver tests

Create multi-file fixtures, place the cursor at a reference, and assert the resolved symbol ID. These tests verify semantics independently of the editor protocol.

### 25.2. Index tests

Verify reference entries are added, replaced, and removed properly when files change. Confirm the index does not retain stale URIs after renames/deletions.

### 25.3. LSP integration tests

Send `textDocument/references` with URI, position, and `includeDeclaration`; verify the returned URI/range list. Confirm line/character coordinates match the position encoding.

### 25.4. Editor UX tests

Verify grouping by file, previews, read/write filtering if supported, jumping to locations, and notices when indexing is incomplete.

## 26. Common design pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Searching strings instead of symbols | Returns comments, strings, and unrelated matching names | Use AST and semantic resolution |
| Using names as identities | Conflates overloads or symbols from other modules | Use symbol IDs and owner/type metadata |
| Ignoring scope/shadowing | References bind to the wrong declaration | Enforce proper lexical resolution |
| Indexing only open files | Misses usages in other files | Workspace and dependency indexing |
| Not updating index on edits | Results contain stale locations | Versioned incremental indexing |
| Treating all calls as one overload | Inaccurate reference set | Use argument types and overload resolution |
| Failing to distinguish read/write | Hard to analyze mutations | Store reference roles when determinable |
| Mixing declarations with usages | Confuses users reading results | Respect `includeDeclaration` and label separately |
| Hiding dynamic limitations | Results look complete yet miss runtime usages | Communicate scope and completeness |
| Uncontrolled indexing of generated code | Duplicate and noisy results | Classify generated vs. source references |
| Wrong position encoding | Misaligned character highlights | Convert ranges consistently |
| Not cancelling stale requests | UI receives stale results | Cancellation and document version checks |

## 27. Design principles for DSL reference navigation

When building a language server, apply the following principles:

1. **Resolve by symbol identity.** Never use text search as the primary result.
2. **Follow compiler semantics.** Scopes, imports, overloads, and visibility must match the compiler.
3. **Classify reference kinds.** Distinguish read, write, call, type, import, and declaration whenever possible.
4. **Maintain a workspace reference index.** Support files, modules, dependencies, and multi-root workspaces.
5. **Update indexes by version.** Purge stale entries when files change, rename, or delete.
6. **Return exact source ranges.** URIs and position encoding must align with the editor.
7. **Support standard LSP.** Handle `textDocument/references`, `includeDeclaration`, cancellation, and large results.
8. **Expose static analysis limits.** Dynamic dispatch, reflection, and sourceless dependencies can make results incomplete.
9. **Preserve origin mappings.** Support references inside macro expansions and generated code.
10. **Separate Find References from Call Hierarchy and Rename.** These operations are related but do not share identical semantics.
11. **Enforce workspace boundaries.** Guard URIs, symlinks, and dependency sources.
12. **Test resolver, index, and UX.** Verify both symbol identity and navigation behavior.

## 28. Conclusion

Reference navigation enables DSL authors to locate every place a specific symbol is used across a workspace. To produce accurate results, the language server must resolve identifiers to symbol identities, apply scope and overload semantics, maintain a reference index, and map every usage to its source URI/range.

In multi-module projects, the index must account for imports, dependencies, generated sources, and unsaved edits. LSP provides the `textDocument/references` request along with the include-declaration option so editors can request location lists. Dynamic cases, reflection, or missing sources should be surfaced as boundaries rather than giving a false sense of completeness.

When reference navigation builds upon the same semantic model as the compiler, users can explore codebases, track data reads and writes, assess API impact, and perform safer renames. It is a core capability that makes a DSL maintainable and brings its development experience on par with general-purpose programming languages.
