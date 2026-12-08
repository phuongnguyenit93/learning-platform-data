# Find References

## 1. What Is Find References in a DSL Editor?

In a DSL (*Domain-Specific Language*), authors routinely declare variables, types, functions, rules, workflows, states, or domain elements and reference them in many places. When modifying a symbol, authors need to know every site that depends on that symbol.

**Find References** is an editor feature that locates all sites within a specified scope referencing the same symbol. A symbol can be a variable, function, type, field, rule, workflow step, state, module, alias, or other domain element.

For example:

~~~text
let customerLimit: Money = 5000

rule "check-limit" {
    when order.total <= customerLimit
    then approve(order)
}

rule "notify-limit" {
    when customerLimit > 0
    then log("Limit configured")
}
~~~

Placing the cursor on `customerLimit` and invoking Find References can show:
- The variable declaration line.
- `customerLimit` in the `check-limit` condition.
- `customerLimit` in the `notify-limit` condition.

All three sites link to the exact same declaration once the semantic analyzer resolves names.

Find References helps developers:
- Understand the impact scope of a symbol.
- Locate everywhere a value, function, or rule is used.
- Investigate dependencies before editing or deleting a declaration.
- Find call sites of an operation or workflow.
- Understand cross-module relationships.
- Support code review and DSL program maintenance.

The core principle is that the editor searches by **semantic symbol identity**, not merely text matching identical spellings.

## 2. How Does Find References Differ from Text Search?

Text search finds matching character sequences across files. Find References finds nodes resolved as references to a specific symbol.

Suppose a DSL has two scopes:

~~~text
module Billing {
    let status = "PENDING"
    print(status)
}

module Shipping {
    let status = "READY"
    print(status)
}
~~~

Text search for `status` returns all four occurrences because they share the same characters.

Find References on the `status` declaration in `Billing` should return only the declaration and usage belonging to `Billing`'s symbol (according to whether declarations are included). It must never include `status` from `Shipping` if the two declarations are distinct symbols.

| Capability | Text Search | Find References |
|---|---|---|
| String matching | Yes | Not the deciding criterion |
| Distinguishes two same-named declarations | Not automatically | Yes, when symbol resolution succeeds |
| Understands scopes | No | Yes |
| Follows aliases/imports | Not automatically | Yes, via semantic model |
| Matches inside comments/strings | Usually yes | Usually no, unless DSL defines them as references |
| Handles shadowed names | Matches every identical string | Returns only references resolved to target symbol |
| Requires parser/semantic analysis | Not necessarily | Usually required |

Text search remains useful for finding documentation, comments, or string literals. Find References answers a different question: which program nodes depend on the selected symbol?

## 3. Declaration, Definition, and Reference

To interpret Find References results clearly, distinguish several location roles:

- **Declaration:** where a name or symbol is introduced into scope.
- **Definition:** where the full body or implementation of a symbol is provided.
- **Reference:** where a symbol is used or mentioned semantically in the DSL.
- **Read:** a reference reading a value or accessing info.
- **Write:** a reference writing or updating a value.
- **Call:** a reference invoking a function, rule, or operation.
- **Type reference:** a reference using a type name in annotations, casts, or constraints.

Some DSLs combine declaration and definition into one location. Others place signatures in one file and implementations in another.

For example:

~~~text
declare function calculateTax(amount: Money): Money

define function calculateTax(amount: Money): Money {
    return amount * taxRate
}

let totalTax = calculateTax(order.total)
~~~

A function symbol may have a declaration, a definition, and call sites. Find References can return call sites, declarations, and definitions depending on display mode. Therefore, the UI should label location roles rather than displaying every match identically.

### 3.1. Should Results Include Declarations?

Editors typically adopt one of two conventions:
- Find References lists only usages, while declarations are reached via Go to Definition.
- Find References includes both declarations and usages, or exposes an `Include Declaration` option.

Both are valid when applied consistently. Results should clearly label which entries are declarations and which are usages.

### 3.2. Definition vs. Implementation

An interface or abstract rule can have multiple implementations. Find References on the interface returns sites referencing the interface, whereas Find Implementations returns concrete types or components implementing it.

Do not conflate Find References with Find Implementations: one finds usages, while the other finds implementation or inheritance relationships.

## 4. Symbol Identity and Semantic Resolution

### 4.1. What Is a Symbol?

A symbol is the semantic representation of a name in a program. A symbol record typically stores:
- Name and symbol kind.
- Declaration node.
- Owning scope or namespace.
- Owning module or file.
- Type or signature if applicable.
- Visibility and accessibility.
- Stable ID or internal key.
- Metadata for navigation and diagnostics.

Two identifiers with the same lexeme are not necessarily the same symbol. Conversely, one symbol can be referenced via different spellings if the DSL supports aliases or qualified names.

### 4.2. Resolving References

The semantic analyzer determines which declaration an identifier node points to, usually considering:
1. Current scope.
2. Enclosing scopes.
3. Namespaces.
4. Imports and aliases.
5. Visibility.
6. Overload resolution or symbol kind.
7. Shadowing and ambiguity rules.

Once resolved, the reference node is linked to the symbol ID or declaration ID.

For example:

~~~text
module Store {
    let price = 100

    rule "calculate" {
        let total = price * quantity
    }
}
~~~

The reference `price` inside the rule resolves to the module-scope `price` declaration if no inner declaration shadows it.

### 4.3. Shadowing

~~~text
let status = "GLOBAL"

rule "check" {
    let status = "LOCAL"
    print(status)
}

print(status)
~~~

The two `status` identifiers in the two `print` calls refer to different declarations. The reference inside the rule points to local `status`; the reference outside points to global `status`.

Find References on the local declaration must never include usages of the global symbol.

### 4.4. Qualified Names and Aliases

A DSL may permit:

~~~text
import inventory.Product as Item

let selected: Item
~~~

The reference `Item` must resolve to the imported `Product` type. Find References on `Product` may need to include alias usages per language server policy. If the alias acts as an independent symbol, the editor can display the alias relationship separately.

## 5. Search Scopes

Find References typically allows searching within a chosen scope:
- Current file.
- Current module.
- Project or workspace.
- Currently open files.
- Indexed dependent modules.
- A user-selected resource set.

The active scope must be made explicit because results vary accordingly. If searching only the current file, the editor must never mislead the user into thinking the entire workspace was searched.

### 5.1. File Scope

Searching the current file suits small DSLs or strictly file-local symbols. It is fast but misses usages in other files.

### 5.2. Module Scope

Module scope must understand imports, exports, namespaces, and module dependencies. Private symbols may only be referenced inside the module; exported symbols can be used by external modules.

### 5.3. Workspace Scope

Workspace scope searches across projects or folders in the workspace. Determine:
- Which folders count as workspace roots.
- Which files are excluded.
- Whether generated files are included.
- Whether dependency sources are indexed.
- Whether unopened files are searched.
- Whether the workspace holds multiple projects or multiple DSL versions.

### 5.4. Dependency Scope

Some DSLs reference symbols from installed libraries or packages. The editor can search dependency sources if files and permissions exist. For libraries shipping only binary metadata, it may navigate to declarations without full cross-reference locations.

## 6. The Find References Workflow

A standard workflow:

~~~text
User places cursor on identifier
                |
                v
        Identify AST node
                |
                v
      Resolve node to symbol
                |
                v
   Retrieve stable symbol identity
                |
                v
  Query reference index or walk
        semantic model
                |
                v
     Filter by search scope
                |
                v
   Build source location list
                |
                v
    Sort and display results
~~~

### 6.1. Identifying the Node at the Cursor

The editor passes the document URI and offset or line/character position. The parser identifies the matching node.

Depending on cursor placement:
- Identifier usage: locate the referenced symbol.
- Declaration name: locate the declared symbol.
- Property access: identify either property or receiver based on position.
- Keyword: typically no symbol to search.
- Comment or string: normally no semantic reference, unless the DSL supports embedded languages or special links.

### 6.2. Resolving the Symbol

If the node is not yet resolved, run semantic analysis. Once a symbol ID is obtained, querying references avoids scanning source text by name.

If resolution fails or is ambiguous, return an appropriate notice rather than falling back silently to string matching and returning false results.

### 6.3. Querying References

With the symbol ID known, gather reference locations from:
- The workspace reference index.
- The symbol graph.
- Parsed semantic models.
- Document states held by the language server.
- A background indexer for unopened files.

### 6.4. Filtering and Sorting

Results can be filtered by scope, reference role, and file status. Sort deterministically by:
1. URI or file path.
2. Line number.
3. Column number.
4. Reference kind if at identical positions.

Never rely on arbitrary iteration orders from hash maps or indexes.

## 7. The Reference Index

### 7.1. Why Index?

In workspaces with thousands of files, parsing and resolving the entire project on every Find References invocation is far too slow. A reference index caches symbol-to-usage edges for fast lookup.

Conceptual structure:

~~~text
Symbol ID                         Reference locations
------------------------------------------------------------
symbol:Billing.customerLimit      pricing.dsl:8:24
                                  alerts.dsl:12:15
                                  checkout.dsl:31:9

symbol:Shipping.status            shipping.dsl:4:5
                                  shipping.dsl:18:11
~~~

You can maintain bidirectional mappings:
- Symbol ID → list of reference locations.
- Document URI → symbols referenced in that document.
- Document URI → declarations and symbol metadata.

Bidirectional indexing speeds up both reference queries and single-file updates when content changes.

### 7.2. Contents of a Reference Record

A reference record can store:

| Field | Meaning |
|---|---|
| `symbolId` | Stable identity of the symbol |
| `documentUri` | File containing the reference |
| `range` | Span of the identifier or node |
| `role` | Read, write, call, type use, or import |
| `isDeclaration` | Whether this is a declaration site |
| `containerId` | Enclosing scope or container |
| `documentVersion` | Analyzed document version |
| `origin` | Source, generated, or dependency |
| `metadata` | DSL-specific metadata |

`range` should point precisely to the navigable identifier rather than the entire enclosing expression.

### 7.3. Stable Symbol Identity

Never use display names as unique keys; different scopes can reuse names. Construct Symbol IDs from:
- Module identity.
- Scope identity.
- Declaration identity.
- Symbol kind.
- Stable URI or model ID.

IDs should not depend on line numbers, since inserting lines above shifts line numbers without altering a symbol's identity.

### 7.4. Index Persistence

The index may be:
- Kept purely in memory and rebuilt upon opening the workspace.
- Persisted to disk to speed up subsequent startups.
- Stored in a database or language server cache.

When persisted, tie cached data to document versions, DSL version, metamodel version, and semantic configuration. Whenever any of these change, discard or refresh stale entries.

## 8. Building the Reference Index

### 8.1. Per-Document Indexing

When a file is parsed and resolved, the language server produces reference records for that document:

~~~text
DocumentAnalysis {
    uri
    version
    declarations[]
    references[]
    diagnostics[]
}
~~~

Once analysis finishes, atomically replace the document's old index entries with the new ones. Never mix references from two different versions.

### 8.2. Per-Symbol Indexing

Aggregate document records into a lookup map:

~~~text
referencesBySymbol[symbolId] = [
    ReferenceLocation(documentUri, range, role),
    ...
]
~~~

A Find References query becomes a lookup by symbol ID followed by scope filtering.

### 8.3. Two-Phase Cross-File Resolution

Multi-file projects typically require two phases:
1. Collect declarations and exports across modules.
2. Resolve references once dependency symbol tables are populated.

Resolving references before target modules are indexed can emit false unresolved symbols temporarily.

### 8.4. Unopened Files

The editor can index unopened files via background workspace scans. Once a file opens, its in-memory editor buffer may diverge from disk. The active buffer becomes the authoritative source for open documents.

Define clear merge rules:
- Open documents use in-memory buffer versions.
- Unopened documents use disk contents or valid cache entries.
- On save, update disk/persisted index state.
- On close without saving, drop or revert to disk state per editor policy.

## 9. Incremental Indexing on Edits

Users edit files continuously. Rebuilding the entire workspace index on every keystroke is wasteful and degrades responsiveness.

### 9.1. Document Versions

Every document edit increments its document version. Reference records must store the version analyzed.

If analysis for version 8 finishes after version 9, stale results must never overwrite the newer index.

### 9.2. Per-Document Index Replacement

A safe update sequence:
1. Receive document change.
2. Mark prior analysis as stale.
3. Parse and resolve updated content.
4. Build a staged per-document index.
5. If version is still current, atomically swap out the old index for the new one.
6. Refresh reverse references and diagnostics.

Avoid clearing the old index prematurely if users still need navigation while background analysis runs; keep old entries marked stale until replacement is ready.

### 9.3. Dependency-Based Invalidation

Renaming a declaration can affect references in many files. Editing imports or exports can change how symbols resolve across dependent documents.

A dependency graph between modules, scopes, and symbols identifies which files need re-resolution. If reliable dependency tracking is missing, re-index more broadly to guarantee correctness.

### 9.4. Cancellation

When the user continues typing or starts a new query, earlier Find References requests or analyses can be canceled. Cancellation saves CPU and stops stale results from outrunning newer ones.

## 10. Find References via the Language Server Protocol

The Language Server Protocol (*LSP*) defines standard messages for editors to request references from language servers.

The primary request is `textDocument/references`, carrying:
- Text document URI.
- Line and character position.
- Context containing `includeDeclaration`.

The language server returns a list of `Location` or `LocationLink` entries depending on protocol support, each holding a URI and document range.

### 10.1. Meaning of `includeDeclaration`

The `includeDeclaration` flag indicates whether the client wants the declaration included in results. The server must honor this flag when assembling the response.

If a DSL separates declarations and definitions, apply consistent rules on which locations count as declarations.

### 10.2. LSP Does Not Solve Semantics Automatically

LSP only defines message formats and transport. The language server must still:
- Parse the DSL.
- Resolve symbols.
- Maintain reference indexes or search references.
- Enforce scope and visibility.
- Emit ranges matching the client's position encoding.

A server that returns every identically named identifier is not implementing semantic Find References.

### 10.3. Position Encoding

LSP positions follow the encoding negotiated between client and server, such as UTF-16 or UTF-8 where supported. If the lexer/parser tracks offsets in Unicode code points or UTF-8 bytes, convert accurately.

Diacritics, combining marks, or non-BMP characters will skew line/character offsets if components disagree on units.

### 10.4. Results and Document Changes

If a file changes between computing references and rendering results, ranges may drift. Document versions, cancellation, and re-querying mitigate stale locations.

## 11. Reference Roles in a DSL

Not all references are simple variable reads. DSLs can classify references by role.

### 11.1. Read References

~~~text
let total = subtotal + tax
~~~

`subtotal` and `tax` are read references because the expression reads their values.

### 11.2. Write References

~~~text
customer.status = "ACTIVE"
~~~

Because `status` is assigned, `status` is a write reference. In many DSLs, the receiver `customer` is a read reference.

### 11.3. Read-Write References

~~~text
counter = counter + 1
~~~

The right side reads `counter`; the left side writes `counter`. The same symbol appears twice with distinct roles.

### 11.4. Call References

~~~text
calculateTax(order.total)
~~~

`calculateTax` is a call reference to the function or operation declaration.

### 11.5. Type References

~~~text
let customer: Customer
~~~

`Customer` is a type reference. Type references appear in type annotations, generic constraints, casts, and function signatures.

### 11.6. Import and Alias References

~~~text
import billing.TaxRule as Tax
use Tax
~~~

`Tax` inside `use` resolves via the alias. Find References on either the original symbol or alias must follow the language server's documented rules.

### 11.7. Domain References

A DSL may reference entities or resources by ID:

~~~text
notify customer "C-100"
~~~

If IDs act as symbol references, Find References can track them. If they are plain data literals, base behavior on true DSL semantics rather than string guessing.

## 12. Finding References in Special Constructs

### 12.1. Member and Property Access

~~~text
order.customer.address.city
~~~

Each segment of a property chain can be its own symbol:
- `order` is a variable or object reference.
- `customer` is a member on type `Order`.
- `address` is a member on type `Customer`.
- `city` is a member on type `Address`.

When the cursor is on `customer`, Find References must search for member `customer` specifically, not every identifier in the chain.

### 12.2. Overloaded Functions

~~~text
format(dateValue)
format(moneyValue)
~~~

If the DSL supports overloading, two calls with the same name resolve to distinct function symbols. Find References on one overload must return only call sites bound to that overload.

If resolution is ambiguous due to missing type info, flag uncertainty or wait for semantic analysis.

### 12.3. Generic Types and Type Parameters

~~~text
function identity<T>(value: T): T
~~~

`T` is a type parameter symbol. Occurrences of `T` in the parameter and return type reference that type parameter declaration `T`, not an unrelated type `T` defined in another module.

### 12.4. Macros and Generated Code

If the DSL supports macros or code generation, references in generated code may map back to source macros or templates. Decide:
- Whether to search generated locations.
- Whether to map locations back to source origins.
- How to display one source reference that expands to multiple generated references.
- Whether generated files can be edited directly.

Never mix generated locations with source locations without labeling their origin clearly.

### 12.5. Embedded Languages

A DSL may embed SQL, expressions, or template languages:

~~~text
query {
    SELECT * FROM orders WHERE customer_id = :customerId
}
~~~

`customerId` may be an embedded SQL parameter or a host DSL symbol. The language server must identify embedded regions and invoke the right resolver; simple text search confuses symbols across language boundaries.

## 13. Find References vs. Rename Symbol

Find References and Rename Symbol typically share symbol resolution and the reference index, though their purposes differ.

- **Find References:** read-only display of related sites.
- **Rename Symbol:** produces a workspace edit updating the declaration and all resolved references.
- **Go to Definition:** jumps to declaration or definition.
- **Go to Type Definition:** jumps to the type's declaration.
- **Find Implementations:** locates implementations or subtypes per language semantics.

### 13.1. Why Rename Cannot Use Text Replace

Suppose:

~~~text
let status = "READY"
print(status)
print("status")
-- status used by operations
~~~

Renaming symbol `status` updates the declaration and resolved usages. It must not alter string literals or comments just because they contain the same word.

### 13.2. Checking Conflicts Before Rename

Renaming `status` to `state` requires checking:
- Does another `state` symbol exist in the same scope?
- Does it cause ambiguity in inner scopes?
- Does shadowing alter existing bindings?
- Does it affect imports/exports or public APIs?
- Does it create collisions in generated models?

Find References lets users preview impact before renaming; the rename provider must validate conflicts and produce safe edits.

### 13.3. Rename Does Not Replace Find References

Users frequently want to inspect usages without modifying files. Find References must remain strictly read-only and never mutate source files.

## 14. Displaying Results in the Editor

A helpful results panel should show:
- Searched symbol name.
- Symbol kind and declaration location.
- Active search scope.
- Total match count.
- Grouping by file or project.
- Line previews highlighting the matched identifier.
- Reference role if available.
- Search state: running, complete, canceled, or failed.

For example:

~~~text
References to customerLimit (Variable)
Workspace: 3 files, 4 references

pricing.dsl
  1. line 4, column 18  declaration
  2. line 12, column 24 read

alerts.dsl
  3. line 8, column 15 read

checkout.dsl
  4. line 31, column 9 read
~~~

### 14.1. Navigation

Clicking a result opens the right document and places the cursor or selection on the reference range.

If the file was deleted or modified externally, report the entry as invalid and offer to refresh.

### 14.2. Grouping and Filtering

Large workspaces can return thousands of references. The UI should:
- Group matches by file.
- Allow collapsing file groups.
- Filter by read/write/call/type.
- Display items in a stable deterministic order.
- Support pagination or virtualized scrolling for large lists.

### 14.3. Empty State

If no usages exist beyond the declaration, state clearly that no usages were found in the chosen scope. Do not display an error state when a query succeeds with zero results.

### 14.4. Progress and Cancellation

Searching large workspaces takes time. Provide a progress indicator and a cancel button. If results stream in batches, label results as partial until the search completes.

## 15. Handling Errors and Incomplete Results

Find References may return incomplete results when:
- Files are not yet parsed.
- Semantic analysis is still in progress.
- Module dependencies are unloaded.
- The reference index is stale.
- Workspace exclusion rules skip files.
- Parser errors prevent resolving some symbols.
- Generated sources lack source maps.
- Files lack read permissions.

The editor must distinguish:
- **No references:** query succeeded with zero usages.
- **Partial results:** only part of the workspace was indexed or resolved.
- **Unresolved symbol:** symbol at cursor could not be identified.
- **Indexing:** index construction is still running.
- **Cancelled:** canceled by user or client.
- **Failed:** query aborted due to system error.

Never return an empty list across all failure cases, or users will falsely conclude a symbol is unused.

### 15.1. Partial Semantic Models

When files contain syntax errors, recovery ASTs may still allow resolving unaffected references. Return partial results if confidence can be conveyed clearly.

If an identifier fails to resolve, never guess matches by name inside official results. Offer plain text search as a separate explicit action.

### 15.2. Incomplete Workspace Indexing

Upon opening a project, indexing may still be running. Inform the user that indexing is in progress or note partial coverage, then update results once indexing finishes.

## 16. Performance and Scalability

Find References cost depends on workspace size, semantic resolution complexity, and index design.

Key principles:
- Key references by stable symbol ID.
- Index documents by URI for fast replacement or removal.
- Cache symbol resolution when dependencies remain unchanged.
- Re-index only edited files and affected dependents.
- Index unopened files in the background.
- Support cancellation.
- Avoid reading every file from disk on every query.
- Paginate or stream large result sets.
- Bound memory and UI-retained results.
- Track p50/p95 query latencies on realistic workspaces.

With a proper index, symbol lookup is roughly $O(1)$ average time, making query cost proportional to the number of returned references $R$ plus filtering/sorting. Without an index, each query risks scanning $O(N)$ nodes or files.

### 16.1. Background Indexing

Background indexing can prioritize:
1. Open files.
2. Current module.
3. Direct dependencies.
4. Remaining workspace files.

This makes Find References useful early without waiting for the entire workspace scan to finish.

### 16.2. Large Result Sets

A popular public symbol may have tens of thousands of references. Use streaming, pagination, or capped lists with clear truncation notices and a way to load more.

### 16.3. Cache Invalidation

Invalidate caches whenever:
- A declaration changes name or kind.
- Scopes change.
- Imports/exports change.
- Metamodel or DSL version changes.
- Compiler flags or semantic settings change.
- Dependency sources change.

Stale cache hits are worse than cache misses because they point users to wrong or outdated locations.

## 17. Security and Privacy

Workspaces may contain sensitive files or modules a user is not authorized to read.

Find References must enforce:
- File and project access permissions.
- Tenant isolation.
- Dependency source read permissions.
- File exclusion policies.
- Source preview display permissions.
- Generated artifact access controls.

Never let a query on one tenant's symbol return locations from another tenant due to a shared index backend.

### 17.1. Avoiding Leaking Paths or Content

If a user lacks read access to a file, omit paths, line previews, and symbol metadata that could disclose restricted info. Apply access filters inside the reference index before returning results.

### 17.2. Generated and External Resources

A symbol may be referenced from generated code or dependencies. Define explicitly whether external locations are displayed and which permissions govern them.

### 17.3. Resource Exhaustion

Queries can produce massive outputs. Bound:
- Concurrent file indexing workers.
- Buffered result counts.
- Query timeouts.
- Index memory usage.
- Concurrent queries.
- Source preview sizes.

Cancellation must reclaim resources promptly and terminate runaway work.

## 18. API and Implementation Architecture

An internal service API might look like:

~~~java
interface ReferenceService {
    ReferenceResult findReferences(
        DocumentUri document,
        Position position,
        SearchScope scope,
        boolean includeDeclaration,
        CancellationToken cancellation
    );
}
~~~

`ReferenceResult` can carry:
- Symbol metadata.
- Declaration location.
- Reference locations.
- Search scope.
- Completeness status.
- Document versions.
- Diagnostics or reason if resolution failed.

### 18.1. Main Components

~~~text
Editor Client
     |
     v
Language Server
     |
     +---- Document Store
     |
     +---- Parser / Semantic Analyzer
     |
     +---- Symbol Resolver
     |
     +---- Reference Index
     |
     +---- Workspace Indexer
     |
     +---- Reference Query Service
     |
     v
Locations / Result Panel
~~~

- **Document store:** holds open file buffers and versions.
- **Parser:** constructs ASTs or syntax trees.
- **Semantic analyzer:** resolves references and establishes symbol identities.
- **Reference index:** maps symbols to source locations.
- **Workspace indexer:** analyzes unopened files and dependencies.
- **Query service:** applies scope, reference roles, and `includeDeclaration`.
- **LSP adapter:** translates requests/responses to the editor protocol.

### 18.2. Separating Protocol from Semantics

Never embed symbol lookup logic directly inside LSP request handlers. Keep the query service protocol-agnostic so IDEs, CLIs, and web editors can share it.

The LSP adapter only handles:
- Translating positions and URIs.
- Checking client capabilities.
- Invoking the reference service.
- Formatting locations into protocol responses.
- Handling cancellation and protocol errors.

### 18.3. Read-Only Operation

Find References is a read-only query. It must never mutate source models, files, or indexes in ways that alter semantics. Background index updates belong to document analysis and workspace indexing, not side effects of queries.

## 19. Testing Find References

### 19.1. Scope and Shadowing Tests

Input:

~~~text
let status = "GLOBAL"

rule "local" {
    let status = "LOCAL"
    print(status)
}

print(status)
~~~

Assertions:
- Find References on the local declaration returns only the local usage.
- Find References on the global declaration returns only the global usage.
- Declaration presence obeys `includeDeclaration`.
- Two same-named symbols are never mixed.

### 19.2. Cross-File Tests

Create two files:
- File A declares and exports a symbol.
- File B imports and uses that symbol.

Verify workspace search finds the cross-file reference, file-scoped search excludes external matches, and module visibility rules hold.

### 19.3. Reference Role Tests

With assignments and calls:
- Read references are classified as read.
- Write references are classified as write.
- Call references are classified as call.
- Type references are classified as type.
- Read-write positions carry roles matching DSL semantics.

### 19.4. LSP Position Tests

Test:
- Start and end characters of an identifier.
- Cursor in the middle of an identifier.
- UTF-8 / UTF-16 position encodings.
- Vietnamese accented characters.
- Non-BMP characters.
- Ranges within document length bounds.

### 19.5. Incremental Index Tests

Test scenarios:
- Adding a reference.
- Removing a reference.
- Renaming a declaration.
- Modifying imports.
- Moving a declaration between scopes.
- Closing a file without saving.
- Saving a new file.
- Older analysis finishing after newer analysis.

Find References results must always match the semantic model of the latest document version.

### 19.6. Cancellation and Partial Result Tests

Verify:
- Canceled requests stop consuming excessive resources.
- Stale results never overwrite newer requests.
- Partial results are clearly marked.
- Incomplete workspace indexing is never reported as zero references.

### 19.7. Access Control Tests

Verify results never expose unauthorized files, cross-tenant data, or restricted previews—checking paths and metadata as well as code snippets.

## 20. Common Mistakes

1. **Searching by string instead of symbol:** returns unrelated same-named identifiers from other scopes.
2. **Failing to resolve aliases/imports:** misses usages referenced through namespaces or aliases.
3. **Using line numbers as symbol identity:** breaks the index whenever lines are inserted or deleted.
4. **Omitting document versions:** returns stale ranges after edits.
5. **Not distinguishing declarations from usages:** confuses users reading results.
6. **Ignoring shadowing:** mixes local symbols with outer symbols.
7. **Conflating Find References with Rename:** browsing usages accidentally modifies files.
8. **Hiding partial indexing:** empty lists mislead users into thinking symbols are unused.
9. **Omitting cancellation:** outdated queries keep burning CPU after the user keeps typing.
10. **Skipping position encoding conversion:** highlights wrong spans when Unicode is present.
11. **Unbounded cardinality and memory:** widely used symbols overwhelm result panels or servers.
12. **Skipping access control:** leaks paths or snippets from restricted modules.
13. **Indexing generated code without provenance:** users cannot trace matches back to source.
14. **Missing dependency invalidation:** edits to imports or declarations leave stale reference indexes.

## 21. Implementation Workflow for Find References

A practical workflow includes:

1. **List symbol kinds:** enumerate variables, functions, types, properties, rules, states, and domain entities.
2. **Define semantics:** specify declarations, definitions, reads, writes, calls, type references, and aliases.
3. **Establish symbol identities:** assign stable IDs tied to declarations and scopes.
4. **Integrate semantic resolver:** resolve identifiers and record reference edges.
5. **Build per-document index:** store versioned reference locations.
6. **Build workspace index:** integrate modules, imports, dependencies, and unopened files.
7. **Design query API:** support position, scope, `includeDeclaration`, and cancellation.
8. **Integrate editor/LSP:** map positions and return `Location` records.
9. **Design result UI:** file grouping, previews, highlights, progress, and empty states.
10. **Support incremental updates:** re-index edited documents and invalidate dependents.
11. **Enforce access control:** filter files and metadata by user permissions.
12. **Test:** scopes, shadowing, cross-file, Unicode, versioning, cancellation, and permissions.
13. **Measure performance:** query latency, indexing time, memory, and result counts.
14. **Monitor index health:** expose indexing progress and resolution failures so users know result completeness.

## 22. Conclusion

Find References in a DSL editor finds every location referencing the same semantically resolved symbol. It differs from plain text search by understanding declarations, scopes, shadowing, imports, aliases, and symbol kinds. Results can distinguish declarations as well as read, write, call, and type references according to language semantics and editor preferences.

A reliable implementation requires stable symbol identities, document- and symbol-keyed reference indexes, workspace indexing, document versioning, incremental invalidation, accurate source ranges, and protocol integration such as LSP. The UI must separate genuinely empty results from partial indexing or unresolved symbols, while the backend enforces cancellation, access control, and resource limits. Combined cleanly, these pieces let users trace symbol impact accurately and evolve DSLs safely.
