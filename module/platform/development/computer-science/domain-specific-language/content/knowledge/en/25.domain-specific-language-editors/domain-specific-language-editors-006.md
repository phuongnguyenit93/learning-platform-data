# Go to Definition

In a DSL (Domain-Specific Language), authors frequently use names to reference entities, data types, functions, rules, workflows, variables, or object fields. When reading a large program, users need to know where a name is declared and want to jump straight to that declaration in the editor. **Go to Definition** supports this action: from a reference under the cursor, the editor locates the corresponding symbol and navigates to where that symbol is defined.

Go to Definition is a source code navigation feature grounded in name resolution and the DSL's semantic model. It does not merely search for identically spelled strings. One name can appear across multiple modules, multiple scopes, or multiple overloads; the editor must pinpoint the exact symbol represented by the current reference and move the user to the right source location.

In multi-file DSLs, this feature is especially valuable because definitions may reside in other files, dependent packages, the standard library, or generated code. To work reliably, the editor must coordinate the parser, symbol index, name resolver, source locations, and IDE integration protocol.

## 1. What Is Go to Definition?

Go to Definition is the action of navigating from a reference site to the declaration or definition site of the referenced symbol. Users typically trigger it via a keyboard shortcut, right-click context menu, or Ctrl/Cmd + click on a name.

DSL example:

```text
// models/order.dsl
entity Order {
    id: OrderId
    total: Money
}
```

```text
// rules/shipping.dsl
import models.Order

rule freeShipping {
    when order.total >= minimumTotal
    then createShipment(order)
}
```

When the cursor is placed on `Order` in the import or on `Order` in a type annotation, the editor can open `models/order.dsl` at the `entity Order` declaration line. When placed on `createShipment`, the editor locates the matching function or action definition.

### 1.1. Definitions vs. Every Occurrence of a Name

A name can appear in declarations, references, comments, string literals, or documentation. Go to Definition should only navigate from a semantically resolved reference to its target symbol.

For example:

```text
let status = "DRAFT"
log("status")
if status == DRAFT {
    submitOrder()
}
```

`status` inside `log("status")` is a string literal, not a variable reference. `status` in the condition is a variable reference. Plain text search cannot distinguish these two cases.

### 1.2. Definition and Declaration

Some languages distinguish between a declaration and a definition. A declaration introduces a name or signature; a definition supplies the implementation body. For instance, a function may be declared in an interface and defined in another module.

The DSL must decide where Go to Definition points when both declaration and implementation exist. It may jump to the implementation, jump to the initial declaration, or present multiple targets if several valid definitions exist.

## 2. Why Is This Feature Important in a DSL?

DSLs commonly use meaningful business names such as `Customer`, `OrderStatus`, `calculateTax`, `approvePayment`, or `shippingAddress`. As projects grow, authors need to explore how names are declared, their types, and related logic.

Go to Definition helps users:

- Trace the origin of entities, fields, functions, rules, and workflows.
- Explore the API of imported modules or libraries.
- Investigate type errors or name resolution errors.
- Follow a property from usage sites back to its schema or model.
- Read reused logic without manual file searches.
- Navigate across multiple files and packages in a workspace.
- Understand relationships between DSL source and generated code when source mapping exists.

For DSL newcomers, it also acts as a language discovery tool: from any name in use, they can inspect its definition, type, docs, and constraints.

## 3. Which Symbol Kinds Can Be Navigated?

The editor needs to know which symbol kinds the DSL supports and where each kind's definition lives.

| Symbol Kind | Example Reference | Navigation Target |
|---|---|---|
| Variable | `minimumTotal` | Variable declaration or binding site |
| Parameter | `order` inside function body | Parameter declaration in function signature |
| Entity/record | `Order` | Entity or record declaration |
| Data type | `Money` | Type or alias declaration |
| Enum and member | `OrderStatus.PAID` | Enum or matching member declaration |
| Function | `calculateTax(...)` | Function declaration or body |
| Rule | `freeShipping` | Rule declaration |
| Workflow | `fulfillOrder` | Workflow declaration |
| Field/property | `order.total` | Field declaration in entity or schema |
| Module/package | `models.Order` | Module descriptor or representative source file |
| Constant | `DEFAULT_TIMEOUT` | Constant declaration |
| Built-in symbol | `String`, `now()` | Standard library docs or virtual definition |

Not every token is a navigable symbol. Brackets, operators, or literals usually have no definition in this sense unless the DSL provides operator overloading or macro symbols.

## 4. From Cursor Position to Symbol

To navigate accurately, the editor must turn a cursor position into a semantic reference.

A general workflow:

```text
Cursor position in editor
          |
          v
Identify token / AST node
          |
          v
Determine scope and context
          |
          v
Resolve name to symbol
          |
          v
Look up symbol source location
          |
          v
Switch file and place cursor at definition
```

### 4.1. Identifying the Token at Cursor Position

The editor sends the document URI and line/column position. The language service finds the token or AST node covering that position.

For example:

```text
when order.total >= minimumTotal
                    ^^^^^^^^^^^^^
```

If the cursor lies inside `minimumTotal`, the parser or semantic model must recognize it as an identifier expression rather than arbitrary text.

### 4.2. Determining Syntactic Context

The same lexeme can play different roles depending on position. `Order` might be a type name in a declaration, a module name in a qualified name, or an identifier in an expression if the DSL allows it. The AST determines the token's role.

### 4.3. Name Resolution

The name resolver applies scope, import, namespace, visibility, and overload rules to find the symbol. The ideal outcome is a stable symbol ID, not just a name string.

### 4.4. Locating the Definition

Symbol records should store the source URI and source range of the declaration/definition. The editor uses that location to open the document, load the file if necessary, and place the cursor on the declared name.

## 5. Symbol Identity and Symbol Index

Go to Definition must tell apart symbols that happen to share a name. For example, two modules both define `Status`, yet they are separate symbols.

```text
sales.orders.Status
billing.payments.Status
```

A symbol index may store:

| Attribute | Purpose |
|---|---|
| Symbol ID | Stable internal identifier within workspace or build |
| Name | Display name of the symbol |
| Qualified name | Full name including module/namespace |
| Kind | Entity, function, field, rule, variable, etc. |
| Definition URI | File containing the definition |
| Definition range | Text span of the name or declaration |
| Scope/module | Owning scope of the symbol |
| Visibility | Private, module, public, etc. |
| Signature/type | Type, parameters, or related metadata |
| Origin | DSL source, library, generated code, or built-in |

### 5.1. Symbol IDs Instead of Text Names

Never use display names as unique identifiers. Overloaded functions share a name with different signatures; multiple modules can define `Order`; local variables shadow outer variables.

The resolver should link identifier references in the AST to specific symbol IDs. Go to Definition follows that link to the exact target.

### 5.2. Qualified Names

Qualified names give the full path to a symbol:

```text
commerce.sales.Order
commerce.shipping.Shipment
```

They help show origin and support search, though they do not replace symbol identity when generic instantiation, overloading, or local scopes are involved.

### 5.3. Overloads

For example:

```text
function format(value: Money): String
function format(value: Date): String
```

When the cursor rests on `format(order.total)`, the resolver must use argument types to select the `format(Money)` overload. Searching only by name `format` could open the wrong overload or force showing a picker.

## 6. Scopes, Shadowing, and Lexical Resolution

Go to Definition must follow the DSL's exact name resolution rules. Under lexical scoping, the innermost enclosing binding usually takes precedence.

```text
let status = "NEW"

function processOrder() {
    let status = "REVIEW"
    log(status)
}
```

The `status` reference in `log(status)` resolves to the local variable inside `processOrder`, not the outer variable. The editor must jump to the local declaration.

### 6.1. Shadowing

When an inner name shadows an outer name, the resolver must retain each reference's specific binding. Searching for string `status` cannot determine the target.

### 6.2. Function Parameters

Parameters are symbols too. Inside a function body, Go to Definition on a parameter name should navigate to the parameter in the signature, not an outer-scope variable with the same name.

### 6.3. Closure Capture

Closures can reference variables from enclosing lexical scopes. References inside a closure must bind to the captured lexical binding, even after the enclosing function has returned.

### 6.4. Dynamic Scope

If a DSL uses dynamic scoping, the target may depend on runtime call chains and cannot always be resolved statically. The editor must reflect this limitation: it may jump to the nearest lexical declaration or list candidate bindings, without claiming a single deterministic target when semantics are runtime-dependent.

## 7. Imports, Modules, and Multiple Files

In multi-file DSLs, a reference can cross imports and namespaces to reach a definition in another file.

For example:

```text
// rules/shipping.dsl
import models.Order
import common.Money

function shippingCost(order: Order): Money {
    return order.total
}
```

When the user triggers Go to Definition on `Order`, the editor must:

1. Identify `Order` as a type reference.
2. Check active imports and any aliases.
3. Resolve `models.Order` via the module resolver.
4. Verify the symbol is exported and accessible.
5. Look up the declaration's source URI and range.
6. Open `models/order.dsl` at the declaration.

### 7.1. Import Aliases

```text
import models.Order as Purchase
let order: Purchase
```

A reference to `Purchase` must still navigate to symbol `models.Order`, rather than hunting for a literal declaration named `Purchase` inside the module.

### 7.2. Wildcard Imports

With `import models.*`, the resolver searches the module's export table. If multiple imported modules export the same name ambiguously, the editor should report ambiguity or present a candidate list.

### 7.3. Re-Exports

A module can re-export a symbol from another module. Go to Definition may open the original definition or stop at the re-export declaration depending on policy. Keep behavior consistent and optionally offer “Go to Declaration” if helpful.

### 7.4. Dependent Packages

Definitions may live inside installed dependencies. The editor needs package roots, versions, and source archive locations. If only binary or interface metadata is available, navigate to a generated stub, API declaration, or documentation.

## 8. Definition, Declaration, and Implementation

In some DSLs, names are declared in one place and implemented elsewhere.

For example:

```text
// contracts/payment.dsl
interface PaymentService {
    function charge(amount: Money): PaymentResult
}
```

```text
// adapters/card-payment.dsl
implements PaymentService
function charge(amount: Money): PaymentResult {
    ...
}
```

When the cursor is on `charge` at a call site, multiple targets may exist:

- The declaration in the interface.
- The implementation in a concrete adapter.
- An implementation wired via dependency injection or runtime configuration.

The editor can prioritize the statically resolved declaration, or open the implementation if only one is known. When multiple implementations exist, display a list rather than picking one arbitrarily.

### 8.1. Go to Declaration

Go to Declaration jumps to where a symbol is declared, even when its implementation body lives elsewhere. In languages separating these two concepts, this is a useful distinct command.

### 8.2. Go to Implementation

Go to Implementation finds concrete implementations of an interface, abstract function, or contract. It can return multiple results.

### 8.3. Go to Type Definition

Go to Type Definition navigates to the type definition of the current expression or variable. For example, from `order.total`, it opens the `Money` type rather than the `total` field declaration.

These three actions serve distinct intents and should not be collapsed if the DSL carries enough information to support them separately.

## 9. Source Locations and Source Ranges

To open the exact spot, the compiler or language server must retain symbol source locations.

A location typically includes:

- Document URI or path.
- Start line and start character.
- End line and end character.
- Optional source version or content hash.

Conceptual example:

```text
DefinitionLocation
├── uri: file:///workspace/models/order.dsl
└── range:
    ├── start: line 2, character 7
    └── end:   line 2, character 12
```

The range should cover the identifier or relevant declaration span. Pointing only to the top of the file still opens the right file, forcing the user to search manually for the name.

### 9.1. Token Range and Declaration Range

You can store both the symbol name's range and the full declaration range. Go to Definition usually lands on the name; peek definition can display the entire declaration.

### 9.2. UTF-16, Code Points, and Byte Offsets

Editors and parsers may use different position units. Editor protocols often expect UTF-16 code units, while internal lexers track UTF-8 byte offsets. Convert carefully, especially for multibyte Unicode characters and non-BMP characters.

### 9.3. Unsaved Files

The editor may hold buffer contents not yet flushed to disk. The language server should analyze the open text document at its current version rather than reading only from disk. If the index still uses stale disk text, Go to Definition will jump to wrong offsets.

## 10. Workspace Indexing

To resolve definitions fast in large projects, the language service typically builds a workspace symbol index.

The index may contain:

- Files belonging to the workspace.
- Modules/packages and import relationships.
- Symbol declarations.
- Qualified names and symbol IDs.
- Source ranges and visibility.
- Dependency versions and library sources.
- Content hashes or versions to detect stale entries.

### 10.1. Full Workspace Scan

When opening a project, the language server can scan DSL files, parse them, and collect declarations. This is simple but can be slow on large workspaces.

### 10.2. Incremental Indexing

When a file changes, re-parse only that file and update the symbol index plus affected dependents. If a module's public API changes, consumers referencing those symbols may need re-resolution.

### 10.3. Lazy Indexing

Files can be indexed only when opened or when a module is referenced. This cuts startup time at the expense of slower initial navigation.

### 10.4. Persisted Index

Indexes can be cached to disk across workspace sessions. Key the cache on compiler version, DSL schema, configuration, dependencies, and source hashes. Whenever anything affecting symbol resolution changes, invalidate affected entries.

## 11. Language Server Protocol and Editor Integration

Many editors integrate languages through the Language Server Protocol (LSP). The editor sends a navigation request, and the language server analyzes the document and returns locations.

### 11.1. The `textDocument/definition` Request

In LSP, Go to Definition is typically handled by `textDocument/definition`. The request carries the document URI and cursor position. The server returns a single `Location`, multiple `Location` items, or `LocationLink` objects depending on results and protocol capabilities.

General structure example:

```json
{
  "textDocument": {
    "uri": "file:///workspace/rules/shipping.dsl"
  },
  "position": {
    "line": 8,
    "character": 21
  }
}
```

This is illustrative. LSP uses zero-based lines and characters; conversions from internal offsets must obey the negotiated position encoding.

### 11.2. `Location` Results

A result includes target URI and range. With multiple overloads or implementations, the server can return multiple locations so the editor displays a selection list.

### 11.3. `LocationLink`

`LocationLink` lets the server supply both the origin selection range and the target range, improving editor previews. It helps highlight the exact reference span being resolved alongside the target declaration.

### 11.4. No Definition Found

If the cursor is not on a navigable symbol or the resolver finds no target, the server returns an empty result. The editor should handle this gracefully rather than treating it as a system failure.

### 11.5. Request Cancellation and Error Handling

Large workspaces can make queries take time. The server should support cancellation, discard stale results once document versions advance, and never block the editor's UI thread.

## 12. Definitions in Standard Libraries and Dependencies

Go to Definition is not restricted to project source. Names can point to built-in types, the standard library, or external packages.

Ways to provide targets:

- Source files bundled with the package.
- Interfaces or stubs generated from binary metadata.
- Declaration files or schemas.
- API documentation with locations or URLs.
- Built-in virtual documents served by the language server.

For example, navigating to `String` can open a virtual document describing the built-in type when no physical source file exists.

### 12.1. Dependency Sources

If an installed package includes source archives, the language server can resolve locations inside the archive or extracted cache. The editor must support the resulting URI scheme; some editors only open regular `file:` URIs.

### 12.2. Binary-Only Dependencies

When source is unavailable, generate virtual declarations from metadata. Users can still inspect signatures and docs even without opening real implementation code.

### 12.3. Version Resolution

If two versions of a package coexist, the definition must point to the version actually resolved by the active module. Never open source from the newest version simply because names match.

## 13. Generated Code and Source Mapping

A DSL may compile to Java, SQL, bytecode, or another output target. Some symbols exist only after generation; some DSL symbols map to multiple generated snippets.

### 13.1. Navigating from DSL to DSL

This is the standard case: a DSL reference opens a DSL declaration. The symbol index keeps original source URIs and ranges.

### 13.2. Navigating from Generated Code Back to DSL

When debugging generated Java, developers may want to open the originating DSL rule. Source maps or origin metadata link generated ranges back to source ranges.

### 13.3. Navigating from DSL to Generated Implementation

A dedicated action such as “Go to Generated Code” can open the matching target code. Do not replace default Go to Definition with generated code when the user expects the source definition.

### 13.4. One Node Generating Multiple Code Blocks

A DSL rule might generate a predicate method, an execution method, and metadata. Source mapping can return multiple generated locations. Keep source definition navigation separate from generated implementation navigation.

## 14. Macros, Templates, and Code Expansion

If a DSL supports macros or templates, names may only materialize after expansion. Go to Definition must clarify whether the user is navigating to the source macro/template or to the generated symbol.

For example:

```text
generateEntity(Customer)
```

Macro `generateEntity` may synthesize fields or methods. Placing the cursor on the macro name opens the macro; placing it on a synthesized field can jump to the macro invocation or a virtual expansion view.

### 14.1. Expansion Mapping

The compiler can keep origin mappings from expanded nodes back to macro invocations and template definitions. Depending on the command, the editor selects the right target.

### 14.2. Symbols Without Direct Source

A symbol may be synthesized from a schema or plugin. Without a direct source file, the language server can serve a virtual document or explain its origin instead of returning a broken file path.

## 15. Updating the Index When Documents Change

Go to Definition must reflect current edits rather than a stale symbol index.

### 15.1. Open / Change / Save

When a document opens, the editor supplies its current text. As the user edits, the server receives change notifications with incremented versions. The index must update or be marked dirty.

### 15.2. Renaming or Deleting Files

When files are renamed or deleted, remove old URIs and add new ones in the symbol index. Update the dependency graph and import resolver as well.

### 15.3. Public API Changes

If a module renames a symbol or alters its signature, consumers may need re-resolution. Re-indexing only the declaring file without updating references can cause navigation to jump to wrong targets or fail.

### 15.4. Races Between Requests and Edits

A Go to Definition request may still be running while the user continues typing. Tag results with document versions and cancel or discard responses whose version no longer matches.

### 15.5. Unsaved and Out-of-Workspace Files

Temporary, generated, or external documents may exist. The language server needs a clear policy for indexing and watching them so locations never point to deleted files.

## 16. Ambiguity and Multiple Navigation Targets

A reference does not always resolve to a single unique target.

Common situations:

- Overloads cannot be selected due to incomplete argument types.
- An interface has multiple implementations.
- Conditional compilation or distinct target profiles exist.
- Dynamic dispatch has multiple plausible subtypes.
- A symbol is re-exported through multiple modules.
- A macro emits multiple declarations from one origin.

### 16.1. Returning Multiple Locations

When semantics allow multiple targets, the language server can return a list. The editor displays a Quick Pick with symbol name, module, kind, and file so the user can choose.

### 16.2. Never Pick Arbitrarily

Do not grab the first match from the symbol index when index order is arbitrary. If the resolver cannot narrow down to one target, expose the ambiguity.

### 16.3. Dynamic Dispatch

For interface method calls, Go to Definition can open the interface declaration, while Go to Implementation lists concrete implementations. This separates static targets from runtime dispatch targets.

## 17. Fallbacks When No Semantic Result Exists

Sometimes parsing or resolution has not finished, or the cursor sits on non-identifier text.

Possible fallbacks:

- Do nothing and show no error.
- Surface candidate symbols from lexical scope if semantic resolution temporarily failed.
- Offer workspace symbol search when exact resolution fails.
- Display a message stating the definition could not be determined.

Distinguish fallbacks clearly from exact results. Never present a plain text search match as though it were a verified semantic definition.

### 17.1. Parser in Error State

When a file has syntax errors, the AST may be partial. An error-tolerant parser keeps valid subtrees intact so navigation still works in unaffected regions.

### 17.2. Indexing Incomplete

While the workspace index is still building, the server can prioritize results from open files and the active scope, updating once indexing completes. The UI should show status if a request must wait.

## 18. User Experience in the Editor

Go to Definition typically supports multiple triggers and display styles.

### 18.1. Keyboard Shortcuts and Mouse

Editors can support standard shortcuts, context menus, and Ctrl/Cmd + click. Hovering while holding the modifier key should visually indicate when a symbol is navigable.

### 18.2. Peek Definition

Peek Definition renders the target inside an inline panel without leaving the current file. It is handy when checking a signature or a few lines of code quickly.

### 18.3. Opening the Definition

Go to Definition switches to the target file and places the cursor on the range. The editor should push onto navigation history so users can return easily.

### 18.4. Multiple Results

When multiple targets exist, the picker should display:

- Symbol name or signature.
- Symbol kind.
- Module/package.
- File path and line number.
- Optional preview or documentation.

### 18.5. No Results

Messages should be concise, such as `"No definition found for this symbol"`. If the cause is an unloaded dependency or incomplete index, provide actionable guidance.

### 18.6. Navigation History

As users hop across definitions, back/forward history lets them retrace steps—especially helpful when following dependency chains across modules.

## 19. Performance and Scalability

Large workspaces can hold thousands of files and hundreds of thousands of symbols. Go to Definition must respond quickly without scanning the entire project on every click.

Common techniques:

- Incrementally updated workspace symbol index.
- Hashes or versions to skip unchanged files.
- Name resolution caches keyed by document version.
- Dependency graphs to invalidate only affected dependents.
- Symbol IDs and hash/map lookups instead of scanning name strings.
- Lazy loading of dependency sources.
- Cancellation for stale requests.
- Keeping heavy work off the UI thread.

### 19.1. Per-Module Indexing

Partition indexes by module/package for independent loading and updates. An import graph identifies which modules must load when resolving a symbol.

### 19.2. Versioned Caching

Resolution caches must track document, symbol index, compiler, and dependency versions. Editing a declaring file must invalidate cached references.

### 19.3. Memory and Large Workspaces

There is no need to retain full ASTs for every file in memory. Keep a compact symbol index and parse fully only when files are open or deep semantic analysis is needed.

## 20. Security and Access Control

The editor may open definitions from dependencies or external sources. The language server must protect the workspace and prevent untrusted inputs from accessing arbitrary files.

Key considerations:

- Resolve files only within workspace or permitted dependency roots unless explicitly configured otherwise.
- Normalize URIs and paths to prevent path traversal.
- Never execute scripts or macros merely because the user navigated to a symbol.
- Never automatically download sources from the network without clear policy.
- Validate virtual documents and custom URI schemes the editor is asked to open.
- Do not leak sensitive paths or metadata outside the workspace.

### 20.1. Symlinks and Canonical Paths

Symlinks can point outside the workspace. The resolver needs clear policies on following symlinks, resolving canonical paths, and checking permissions so an apparently internal import cannot open unauthorized files.

### 20.2. Untrusted Dependencies

Source archives or package metadata may contain malicious paths. When indexing dependencies, restrict extraction and validate URIs to prevent arbitrary file access.

## 21. Diagnostics When Navigation Fails

Go to Definition should not turn every missing target into a severe error. However, when a symbol ought to resolve and fails, helpful feedback is valuable.

For example:

```text
Cannot find definition for "Order".
The import "models.Order" could not be resolved.
Check that module "models" is included in the workspace or dependency path.
```

Common causes:

- Undeclared name.
- Wrong import or missing module.
- Symbol not exported.
- Ambiguous name across multiple modules.
- Missing dependency source.
- Stale workspace index.
- Parser failed to build node due to syntax error.
- Missing source location in generated metadata.

Diagnostics should separate unknown symbols, inaccessible symbols, ambiguous symbols, and missing source, as each calls for a different fix.

## 22. Language Service API Design

Even without LSP, the editor and language service need a consistent internal API.

Conceptual interface example:

```text
DefinitionProvider
    findDefinition(documentUri, position, documentVersion)
        -> DefinitionResult

DefinitionResult
    -> None
    -> One(Location)
    -> Many(List<Location>)
```

The provider typically performs:

1. Obtain document snapshot for the given version.
2. Locate AST node at position.
3. Extract the node's symbol reference.
4. Resolve symbol against the semantic model.
5. Select declaration/definition per navigation policy.
6. Return one location or a list of locations.

### 22.1. Decoupling the Resolver from UI

Name resolution belongs in the language service, not UI extensions. This lets multiple editors share identical semantics and enables UI-free resolver testing.

### 22.2. Asynchronous APIs

Indexing or loading dependencies takes time. Asynchronous APIs let the editor cancel stale requests and keep the UI responsive.

### 22.3. Consistent Snapshots

The resolver must operate on consistent versions of both document snapshots and the symbol index. Mixing a new AST with an old symbol index yields wrong locations.

## 23. Comprehensive Example: Navigation in a Multi-Module DSL

Suppose the workspace contains:

```text
workspace/
├── common/
│   └── money.dsl
├── sales/
│   ├── customer.dsl
│   └── order.dsl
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
    status: OrderStatus
}
```

`shipping/rules.dsl`:

```text
module shipping
import sales.Order

rule reviewLargeOrder {
    when order.total.amount >= 1_000_000
    then approveOrder(order)
}
```

Navigation actions:

1. On `Order` in the import: opens `sales/order.dsl` at the entity declaration.
2. On `Money` in field `total`: opens `common/money.dsl` at the type declaration.
3. On `total` in `order.total`: opens the field declaration inside `Order`.
4. On `approveOrder`: opens the resolved function or action definition.
5. On `amount`: opens the field declaration inside `Money`.

If `approveOrder` is overloaded, the type checker uses the argument type `Order` to select the right symbol. If a contract has multiple implementations, Go to Definition opens the declaration and Go to Implementation lists the implementations.

## 24. Testing Go to Definition

Tests must verify both symbol resolution and returned source locations.

Important test cases:

- Variable references within the same block.
- Shadowed variables in nested blocks.
- Function parameters and closure-captured variables.
- Field access through entities or records.
- Type references across imports.
- Qualified names and import aliases.
- Re-exported symbols.
- Two modules with conflicting symbol names.
- Overloads disambiguated by argument types.
- Private symbols inaccessible from other modules.
- Definitions inside package dependencies.
- Built-in symbols without physical source files.
- Unsaved files and updated document versions.
- File rename/delete and index invalidation.
- Multiple implementations or dynamic dispatch.
- Source maps from generated code back to DSL.
- Unicode characters in source ranges.
- Requests canceled when documents change.

### 24.1. Unit Testing the Resolver

Build multi-file source fixtures, mark reference positions, and assert expected symbol IDs/locations. Testing without launching a full UI validates navigation semantics directly.

### 24.2. Testing LSP Integration

Send `textDocument/definition` requests with URIs and positions, then assert returned URIs and ranges. Respect protocol position encoding and document versions.

### 24.3. Testing Editor Experience

Test shortcuts, context menus, peek previews, multi-target pickers, navigation history, and not-found messages. Ensure UI stays responsive on large workspaces.

## 25. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Searching strings instead of resolving symbols | Jumps to names in comments, strings, or wrong scopes | Use AST and semantic symbol references |
| Using name as identity | Confuses overloads or same-named symbols across modules | Use symbol IDs and qualified names |
| Ignoring shadowing | Jumps to outer variable instead of nearest binding | Enforce exact scope resolution rules |
| Indexing only open files | Fails to find definitions in other modules | Maintain workspace/dependency symbol index |
| Failing to update index on edits | Navigates to outdated line/column offsets | Use versioned incremental indexing |
| Picking first match when ambiguous | Navigation target is arbitrary | Return multiple locations or ambiguity diagnostics |
| Not storing source ranges | Opens file without landing on declaration | Store declaration ranges in symbol metadata |
| Conflating declaration and implementation | Users cannot reach the code they need | Separate Go to Definition/Declaration/Implementation |
| Ignoring package versions | Opens wrong dependency version source | Resolve strictly via dependency graph |
| Dropping generated origins | Hard to trace generated code back to DSL | Preserve source maps and origin metadata |
| Reading disk files over document snapshots | Wrong positions for unsaved edits | Analyze current document buffer version |
| Not canceling stale requests | UI receives outdated locations | Support cancellation and version checks |

## 26. Design Principles for Go to Definition in a DSL

When building a language service, apply these principles:

1. **Rely on symbol resolution.** Navigate from resolved AST references, never plain text search.
2. **Use stable symbol identities.** Distinguish duplicate names, overloads, and shadowed bindings.
3. **Match compiler scope and import semantics.** Editor resolution must share exact compiler rules.
4. **Store source URIs and ranges.** Definitions need accurate spans so editors land directly on the target.
5. **Index the entire workspace and dependencies.** Support multi-file, module, and package-version resolution.
6. **Update indexes by document version.** Avoid stale results while users edit.
7. **Distinguish navigation modes.** Definition, declaration, implementation, and type definition serve separate goals.
8. **Expose ambiguity.** Return a list when multiple valid targets exist instead of picking arbitrarily.
9. **Maintain source mappings.** Support tracing back from generated code and macro expansions.
10. **Integrate standard protocols.** Use LSP or consistent editor APIs with cancellation support.
11. **Handle dependencies safely.** Guard URIs, paths, symlinks, and external sources.
12. **Design honest fallbacks.** Separate verified semantic results from text search or uncertain guesses.
13. **Test both resolver and UI.** Verify symbols, ranges, and interactive behavior.

## 27. Conclusion

Go to Definition navigates from a DSL reference to the declaration or definition of its corresponding symbol. Doing this accurately requires understanding tokens and AST nodes at the cursor, applying the language's scope/import/overload rules, resolving symbol identity, and opening exact source locations.

In multi-module workspaces, this relies on a symbol index, incremental updates, dependency resolution, and source mapping. The Language Server Protocol provides a standard way for editors to issue requests and receive locations; companion commands like Go to Declaration, Go to Implementation, and Go to Type Definition address distinct navigation needs.

A trustworthy implementation avoids text-matching shortcuts, stale indexes, and arbitrary picks under ambiguity. When the resolver, source ranges, and editor integration share the DSL's true semantics, users explore codebases faster, understand component relationships clearly, and fix issues with less manual effort.
