# Safe Rename

## 1. What Is Safe Rename?

In an editor for a Domain-Specific Language (DSL), **safe rename** is the operation of renaming a symbol and accurately updating all locations that reference that symbol while preserving program behavior.

For example, suppose a DSL contains:

~~~text
let taxRate = 0.1

policy "Standard tax"
  when order.total > 0
  then tax = order.total * taxRate
~~~

The user wants to rename `taxRate` to `standardTaxRate`. A correct rename operation updates the declaration and every reference resolved to that symbol:

~~~text
let standardTaxRate = 0.1

policy "Standard tax"
  when order.total > 0
  then tax = order.total * standardTaxRate
~~~

Replacing every occurrence of the string `taxRate` in the file is not safe rename. That substring may appear in comments, string literals, names of other symbols, documentation, or unrelated scopes.

Safe rename relies on **symbol identity** and reference relationships established by semantic analysis. It must know which declaration is being renamed, which references belong to that declaration, and which identifiers merely share the same spelling by coincidence.

A reliable rename operation typically needs to:

- Identify the symbol at the cursor position.
- Validate that the new name is legal in the language and target context.
- Locate the declaration and all references genuinely pointing to the symbol.
- Avoid touching distinct shadowed or overloaded symbols.
- Detect name collisions and variable capture.
- Preview the change scope for user review.
- Apply edits consistently across all affected files.
- Re-verify the program after renaming.

## 2. Symbol Rename vs. Find and Replace

Find and Replace operates on character strings. Safe rename operates on semantic entities.

For example:

~~~text
let status = "pending"
let paymentStatus = "paid"

// status is updated after payment
print(status)
print("status")
~~~

When renaming symbol `status` to `orderState`:

- The declaration `status` must change.
- The call `print(status)` must change.
- The identifier `paymentStatus` must remain unchanged.
- The comment can remain unchanged.
- The string literal `"status"` must remain unchanged.

A global string replacement could accidentally alter `paymentStatus`, the comment, and the string literal.

| Operation | Selection Basis | Understands Scope & Types | Risk |
|---|---|---|---|
| Replace text | Matching character sequence | No | High if name appears with multiple meanings |
| Regex rename | Text pattern | Limited | Can rename wrong sites or miss sites |
| Symbol rename | Symbol identity and reference graph | Yes | Much lower when semantic model is accurate |

Find and Replace remains handy for editing plain prose, comments, or documentation. When renaming variables, functions, types, rules, or fields, always use symbol rename.

## 3. Symbol Identity and the Reference Graph

### 3.1 Symbol Identity

A declaration needs an internal identifier independent of its display name. For example:

~~~text
SymbolId: module.sales.scope3.taxRate
Name: taxRate
Kind: variable
~~~

During a rename, `SymbolId` continues identifying the same symbol; only the display name and matching references change.

If string names served as identity, renaming would make it difficult to tell old entities apart from new ones, and two scopes could easily contain distinct symbols with the same name.

### 3.2 Reference Graph

The semantic analyzer can track relationships:

~~~text
Declaration taxRate
   | 
   +---- Read reference at line 8
   |
   +---- Read reference at line 14
   |
   +---- Write reference at line 19
~~~

Each reference points to a `SymbolId`. The rename engine gathers references from the index or re-analyzes affected documents.

### 3.3 Reference Kinds

A symbol can be referenced in multiple ways:

- Read: reading a value.
- Write: assigning or updating.
- Call: invoking a function or rule.
- Type reference: using a type name in declarations.
- Import reference: accessing a symbol from another module.
- Annotation or metadata reference.
- References inside DSL-supported query expressions or configuration blocks.

Rename must update every reference kind that the language binds to that symbol.

### 3.4 Declarations and References Are Distinct Roles

Some constructs both declare and reference names:

~~~text
function calculateTax(order)
  ...
~~~

Here `calculateTax` is a declaration. In:

~~~text
calculateTax(currentOrder)
~~~

it is a call reference. Parser and resolver must distinguish the two roles.

## 4. Identifying the Symbol at the Cursor

When a user triggers Rename Symbol, the editor sends the cursor position or selection.

Workflow:

1. Convert the editor position to an internal offset per protocol conventions.
2. Locate the token or AST node covering that position.
3. Determine whether the node is a declaration or a reference.
4. Retrieve the `SymbolId` from the semantic model.
5. Verify the symbol kind supports renaming.
6. Return the current name and expected span.

For example:

~~~text
let taxRate = 0.1
              ^
~~~

The cursor rests on `taxRate`. The resolver determines this token refers to variable symbol `taxRate`.

If the cursor rests on keyword `let` or inside a string literal containing `taxRate`, the editor should reject renaming.

### 4.1 Renaming from a Declaration

Users can initiate rename directly on a declaration. The engine fetches the declared symbol at that node and collects all references.

### 4.2 Renaming from a Reference

Users can also initiate rename on a usage site. The engine traces back from the reference to the declaration via `SymbolId`.

### 4.3 Positions Without a Symbol

If the cursor sits on whitespace, a comment, or a non-symbol token, the editor should refuse the operation or hide the rename action.

### 4.4 Incomplete Models

While the user types, the parser might not yet build a full AST. Rename can be deferred or rely on valid parts of the semantic model. If the symbol cannot be resolved with certainty, report that renaming is unavailable there rather than guessing by text.

## 5. Scope and Visibility

Names are meaningful within a scope. Two identically named symbols in separate scopes are not the same entity.

For example:

~~~text
let rate = 5

function calculate()
  let rate = 10
  return rate * 2

print(rate)
~~~

There are two `rate` symbols here:

- `rate` in the outer scope.
- `rate` local to `calculate`.

Renaming the outer symbol to `baseRate` must update only the outer declaration and the final `print(rate)`. The local `rate` inside `calculate` belongs to a different symbol.

### 5.1 Shadowing

Shadowing occurs when an inner declaration hides an outer name.

The rename engine must follow resolved bindings. Never assume every identically spelled identifier refers to the textually closest declaration when scopes or imports follow complex rules.

### 5.2 Nested Scopes

A function can contain blocks, lambdas, or nested functions. References inside closures can point to outer variables. Rename must follow true bindings across nested scopes.

### 5.3 Modules and Namespaces

Two modules can both declare `Customer`:

~~~text
module sales
  entity Customer

module support
  entity Customer
~~~

Renaming `sales.Customer` must not affect `support.Customer`. References are matched by qualified symbol identity, not local name alone.

### 5.4 Visibility and Access Scope

Private, protected, and public symbols have different reference scopes. Renaming a public symbol can affect multiple modules or downstream projects. The editor should distinguish the current workspace from external consumers it cannot index.

## 6. Avoiding Variable Capture and Rebinding

A rename can introduce a name matching another symbol in scope, unintentionally rebinding existing references.

Original code:

~~~text
let customer = loadCustomer()

function display()
  let name = "Guest"
  print(customer.name)
~~~

If `customer` is renamed to `name`:

~~~text
let name = loadCustomer()

function display()
  let name = "Guest"
  print(name.name)
~~~

Inside `display`, the local `name` now shadows the outer symbol. The final reference gets resolved to the local variable instead of the outer customer object. This is variable capture (or name capture).

### 6.1 Checking Collisions Before Applying

Before applying a rename, the engine must check the new name across every scope containing the declaration or any reference. If the new name conflicts with another symbol, it can:

- Reject the rename.
- Suggest renaming the conflicting symbol as well.
- Disambiguate affected bindings with qualification if supported by the DSL.
- Suggest an alternative name.

Never apply a rename and let binding errors surface afterward when collisions can be caught upfront.

### 6.2 Alpha-Renaming

Some languages or refactoring engines rename another local variable to prevent capture. Because this touches multiple symbols, it should be clearly presented to the user.

For example:

~~~text
let customer = loadCustomer()

function display()
  let name = "Guest"
  print(customer.name)
~~~

If the user insists on renaming `customer` to `name`, the tool might propose renaming local `name` to `localName` first or concurrently:

~~~text
let name = loadCustomer()

function display()
  let localName = "Guest"
  print(name.name)
~~~

This is valid only if every reference to the local `name` is updated properly without introducing a new collision.

### 6.3 Not Every Name Reuse Is an Error

Some languages intentionally permit overloading or shadowing. The rename engine must follow exact language rules rather than applying a blanket ban on all duplicate names.

## 7. Overloads and Symbol Kinds

One name can represent multiple declarations in an overloaded system.

For example:

~~~text
function find(id: Integer): Customer
function find(email: String): Customer
~~~

Renaming `find` to `lookup` typically renames the entire overload group because the function name is shared across the API overload set. However, some languages permit independent overloads across modules or extensions.

### 7.1 Renaming One Overload vs. the Whole Set

Define clear policies:

- Does renaming one declaration rename the entire overload set?
- Should call sites bound to specific overloads update accordingly?
- Are there function pointers or method references?
- Are there generic specializations or extension methods?

If the language treats overloads with the same name as one logical API, rename the group together. If they are independent per scope, renaming just one may apply.

### 7.2 Constructors

In some languages, constructor names match class names. Renaming a class must also update constructors, factories, type references, and instantiation syntax.

### 7.3 Enums and Members

Renaming an enum member can impact:

- Pattern matching branches.
- Serialization values.
- Database mappings.
- API contracts.

If member names are persisted as external data, renaming the source symbol may be a breaking change needing a dedicated migration.

### 7.4 Import Aliases

For example:

~~~text
import finance.tax.calculate as tax
~~~

`tax` is a local alias. Renaming alias `tax` does not rename `calculate` in the source module. Conversely, renaming `calculate` updates the import path while keeping alias `tax` if it remains valid.

## 8. Separating Code References from Plain Text

A symbol's name can appear in:

- Code.
- Comments.
- String literals.
- Markdown documentation.
- Query strings.
- Filenames.
- Annotations.
- Templates or macros.

Not every occurrence is a semantic reference.

For example:

~~~text
let orderTotal = 100
print(orderTotal)
log("orderTotal is calculated here")
// orderTotal is the amount before tax
~~~

Renaming `orderTotal` to `subtotal` updates the declaration and `print(orderTotal)`. The string and comment can stay untouched.

### 8.1 Renaming in Comments and Strings

Some IDEs offer an optional setting to search and replace matching text in comments or strings. Keep this opt-in rather than folding it into default semantic rename.

### 8.2 Reflection and String-Based Names

Some DSLs or targets look up symbols by string names:

~~~text
invokeByName("calculateTax")
~~~

The resolver might not recognize this string as a reference. If the DSL supports reflection or dynamic lookup, use annotations, metadata, or conventions so rename can detect string-based references.

When complete coverage cannot be guaranteed, warn the user that dynamic references may require manual updates.

### 8.3 Generated Code and Macros

Symbols may originate from macros or code generators. Renaming a source symbol requires knowing its origin and mapping to generated nodes. Never edit generated files directly if the next build overwrites them.

## 9. Finding References Across a Workspace

There are two main strategies:

### 9.1 Using a Reference Index

The language server or compiler can maintain an index:

~~~text
SymbolId -> [
  declaration location,
  reference location 1,
  reference location 2,
  ...
]
~~~

Advantages:

- Fast lookups on large projects.
- Directly supports Find All References.
- Easy to reuse for rename.
- Supports incremental updates on file edits.

Limitations:

- The index can lag behind edits.
- Must stay synced with unsaved editor buffers.
- Requires tracking file and module dependencies.

### 9.2 Re-Analyzing During Rename

For small projects or when the index is incomplete, the engine can re-analyze relevant files on demand to collect references.

This costs more time but operates on current snapshots without stale-index risks.

### 9.3 External References Beyond the Workspace

A public API may be used in separate repositories or compiled clients invisible to the current editor.

Rename should explicitly warn about its scope:

- All references inside the current workspace.
- Indexed dependent projects.
- Dynamic or external references that cannot be verified.

Never claim all ecosystem consumers were updated when only a single workspace was analyzed.

## 10. Complete Safe Rename Workflow

A rename operation typically proceeds through these steps:

1. Identify the symbol at the cursor.
2. Verify the symbol kind supports rename.
3. Prompt the user for the new name.
4. Validate identifier syntax for the symbol kind.
5. Check keywords, reserved names, and naming constraints.
6. Collect the declaration and references within the target scope.
7. Check collisions, overloads, and variable capture.
8. Construct text edits or a workspace edit.
9. Display preview and impact scope.
10. Verify document versions and apply edits.
11. Re-parse, re-resolve, and re-type-check.
12. Support undo or rollback if application fails.

Diagram:

~~~text
Cursor position
      |
      v
Resolve SymbolId
      |
      v
Validate new name
      |
      v
Find declarations and references
      |
      v
Check collisions / capture
      |
      +---- conflict ----> explain / suggest alternative
      |
      v
Build workspace edits
      |
      v
Preview changes
      |
      v
Apply versioned edit
      |
      v
Reparse and re-resolve
      |
      v
Updated diagnostics
~~~

If any critical verification step fails, abort or narrow the edit scope rather than proceeding on an unsafe assumption.

## 11. Validating the New Name

The new name must be valid for the symbol kind and DSL grammar.

### 11.1 Identifier Syntax

When renaming a variable, the new name must satisfy identifier rules:

- Valid leading character.
- Permitted subsequent characters.
- No forbidden delimiters or whitespace.
- Not a reserved keyword unless the DSL permits it.
- Compliant with the language's Unicode rules.

If the new name is a qualified name, clarify whether the operation renames one segment or the full path.

### 11.2 Reserved Names

Names like `if`, `rule`, or `type` may be reserved keywords. The editor should explain why the name is invalid and optionally suggest alternatives.

### 11.3 Rules per Symbol Kind

A valid variable name might be invalid for a module, file, or endpoint. Rename must check `NameKind` and enforce the matching policy.

### 11.4 Case-Only Renames

Changing `customer` to `Customer` is a real change in case-sensitive languages. However, case-insensitive filesystems require special handling when filenames also change.

Check both language semantics and target filesystem rules.

## 12. Collisions and Existing Names

The new name might already exist in the same scope.

For example:

~~~text
let taxRate = 0.1
let standardTaxRate = 0.08
~~~

Renaming `taxRate` to `standardTaxRate` creates duplicate declarations if both share the same scope and the DSL disallows redeclaration there.

The rename engine should:

- Detect collisions before generating edits.
- Identify the conflicting symbol.
- Point to the existing declaration location.
- Suggest an alternative name if helpful.
- Refuse partial renames.

### 12.1 Collisions Across Multiple Namespaces

A name might be free in the type namespace yet collide in the value namespace. Languages may separate or unify namespaces; the engine must obey the DSL's exact rules.

### 12.2 Overload Sets

If the target name matches an existing overload with a distinct signature, it might be legal. If signatures collide or overload resolution becomes ambiguous, reject the rename.

### 12.3 Collisions with Generated Names

If a generator synthesizes getters or helpers from field names, rename must check generated names as well; otherwise, the DSL source looks fine while the generated target breaks with duplicate members.

## 13. Multi-File Rename and Workspace Edits

A symbol declared in one file may be used across many files:

~~~text
models/customer.dsl
services/billing.dsl
policies/discount.dsl
tests/customer-test.dsl
~~~

Rename must update every file within the supported scope.

### 13.1 Workspace Edit

A workspace edit bundles changes across one or more documents. A rename may include:

- Text edits in the declaring file.
- Text edits in referencing files.
- Updated import paths.
- File or folder renames if symbol names dictate file paths.
- Updates to editor-managed metadata.

### 13.2 Atomicity

All changes should apply as a single logical unit. If any file cannot be edited or its version changed, reject or recompute the entire workspace edit.

Never leave the declaration renamed while referencing files still use the old name.

### 13.3 Edit Ordering and Offsets

When multiple edits in the same file reference initial snapshot offsets, apply them according to protocol rules (typically back-to-front) so offsets do not drift. Detect or explicitly reject overlapping ranges.

### 13.4 File Renames

If entity names map to filenames, renaming may combine text edits with file operations. Check:

- Does the destination file already exist?
- Is the OS filesystem case-sensitive?
- Is the file open or locked?
- Must import paths update?
- Do build manifests reference the old path?

## 14. Document Versions and Concurrent Changes

In an IDE, users can keep typing after a rename plan is computed but before edits are applied.

For example:

1. Language server finds references at document version 12.
2. User edits the file, producing version 13.
3. The old action still carries ranges from version 12.
4. Applying version-12 ranges corrupts version-13 text.

To prevent this:

- Attach document versions or snapshot IDs to edits.
- Validate versions before applying.
- On mismatch, recompute the rename.
- Never guess shifted offsets without exact edit mapping.

### 14.1 Open Buffers vs. Disk Files

Open editor contents can differ from files saved on disk. Rename should operate on open buffers for open documents and consistent snapshots for other files.

### 14.2 Stale Reference Indexes

The index might lag behind a recent edit. Before executing a broad rename, verify the index matches current versions or refresh affected files first.

### 14.3 Concurrent Edits from Other Tools

Formatters, generators, or external processes may edit files mid-rename. Detect external changes and avoid overwriting fresh content.

## 15. Rename via the Language Server Protocol

The Language Server Protocol (LSP) provides standard requests for editors and language servers to coordinate rename.

Typical flow:

~~~text
Editor
  |
  | textDocument/prepareRename
  v
Language Server
  |
  | range + placeholder
  v
Editor asks for new name
  |
  | textDocument/rename
  v
Language Server
  |
  | WorkspaceEdit
  v
Editor applies changes
~~~

### 15.1 `prepareRename`

Allows the server to verify whether the cursor position is renameable and return the range and placeholder text. The server can reject positions without a renameable symbol.

### 15.2 `rename`

Accepts the position and new name, and returns a `WorkspaceEdit` containing all required edits.

### 15.3 `WorkspaceEdit`

Can include versioned text document edits and file resource operations depending on client/server support. Include document versions when supported by the protocol.

### 15.4 Client Capabilities

Not all editors support every resource operation or change annotation. Check negotiated capabilities and emit only operations the client can execute.

### 15.5 LSP Is Not a Semantic Engine

LSP only standardizes transport. Finding symbols, detecting collisions, and preserving bindings remain the responsibility of the language server or compiler service.

## 16. Rename in DSLs with Imports and Aliases

Imports add extra name layers that rename must handle.

For example:

~~~text
import finance.tax.calculateTax

calculateTax(order)
~~~

Renaming function `calculateTax` to `computeTax` must update:

- The declaration in module `finance.tax`.
- The import path.
- All call references resolved to that function.

If the user created an alias:

~~~text
import finance.tax.calculateTax as tax
tax(order)
~~~

Renaming the function updates `calculateTax` in the import path while keeping alias `tax`. Renaming alias `tax` updates only the alias and local references, leaving the original function untouched.

### 16.1 Wildcard Imports

If the DSL permits wildcard imports:

~~~text
import finance.tax.*
~~~

References may resolve via the wildcard. Rename still updates symbol usages without altering the wildcard import if the module name stays the same.

### 16.2 Re-Exports

A module can re-export symbols from another module. Renaming a public symbol may require updating re-export paths and docs. Distinguish original symbols from re-exported aliases.

## 17. Rename and Public APIs

Renaming a local variable is an internal refactoring. Renaming a public type, function, field, or rule can break external consumers.

Before renaming a public symbol, consider:

- Are there consumers outside the workspace?
- Is the name serialized into JSON, XML, or database columns?
- Is the name referenced in config files or scripts?
- Is reflection or dynamic lookup used?
- Is a schema migration needed?
- Is there a version compatibility policy?

### 17.1 Source Names vs. External Names

A field might have source name:

~~~text
customerId
~~~

but external JSON name:

~~~text
customer_id
~~~

Renaming the source field should not automatically alter the external JSON contract. If an external name is declared explicitly, preserve that contract unless the user asks for a migration.

### 17.2 Deprecation and Aliases

For public APIs, keep the old name as a deprecated alias or wrapper during a transition window:

~~~text
new function computeTax(...)
deprecated function calculateTax(...) -> computeTax(...)
~~~

This shields existing consumers while setting clear removal plans.

### 17.3 Migration Plans

Tools can produce a report detailing:

- Old and new symbol names.
- Updated workspace files.
- Potential external consumers not inspected.
- External contracts needing migration.
- String-based references requiring manual review.

Never declare a public API rename globally complete when the tool only inspected the local workspace.

## 18. Rename in Generated Code, Macros, and Source Maps

Some DSLs generate code or expand macros prior to semantic analysis, meaning rename may encounter synthesized nodes rather than original source nodes.

### 18.1 Source Origin

Generated nodes should carry source origins pointing back to generating DSL nodes. When triggering rename in a generated view, redirect to the source declaration if the mapping is unambiguous.

### 18.2 One Generated Node from Multiple Source Nodes

Target code may be assembled from several DSL declarations. Identify precisely which symbol is selected and avoid modifying unrelated source nodes.

### 18.3 Do Not Edit Generated Files Directly

If generated files are overwritten on rebuild, direct edits are lost. Rename should update the DSL source or generator metadata, then re-run generation according to workflow.

### 18.4 Dynamic Name Construction

If names are concatenated from strings or computed at runtime, the reference index cannot locate all occurrences. Warn users about these limits instead of claiming complete coverage.

## 19. Undo, Transactions, and Recovery

Rename often touches multiple files. The editor should treat it as a single undoable logical unit.

### 19.1 Undo

Undo must restore:

- File contents prior to rename.
- Original file or folder names if files moved.
- Imports and related metadata.
- Appropriate editor state.

### 19.2 Transactions

Conceptually modeled as:

~~~text
Prepare edits
    |
    v
Validate versions and ranges
    |
    v
Apply workspace edit
    |
    +---- failure ----> rollback / reject
    |
    v
Reanalyze
    |
    v
Commit editor undo step
~~~

Editors and language servers may lack true database transactions; nonetheless, avoid partial updates wherever possible.

### 19.3 Filesystem Failures

File renames can fail due to permissions, locks, existing destinations, or filesystem constraints. Report which file operation failed and keep contents consistent.

### 19.4 Undoing After Subsequent Edits

If the user makes further edits after a rename, the undo stack must reverse the rename cleanly without wiping newer edits—handled by the editor's transaction model.

## 20. Performance and Incremental Indexing

Large projects can hold hundreds of thousands of references. Scanning everything from scratch on every rename is slow.

### 20.1 Reference Index

An index typically stores:

- `SymbolId`.
- Declaration location.
- Reference locations.
- Document version.
- Module dependencies.
- Reference roles.

### 20.2 Incremental Updates

When a file changes:

1. Remove old references from the previous snapshot.
2. Parse and resolve edited content.
3. Insert updated references.
4. Update module dependencies.
5. Advance index version.

If a symbol changes visibility or imports, re-resolve dependent files as well.

### 20.3 Result Boundaries

If unloaded files, external projects, or dynamic lookups prevent finding every reference, state those boundaries clearly. Offer an expanded search option or prompt for scope confirmation.

### 20.4 Cancellation

Cross-project reference gathering takes time. Allow users to cancel reference collection or preview before edits apply.

## 21. Testing Safe Rename

Test safe rename on symbol bindings, not just output text diffs.

### 21.1 Basic Tests

- Rename from declaration.
- Rename from reference.
- Update all read/write references.
- Leave distinct same-named symbols untouched.
- Reject keywords or invalid identifiers.
- Reject same-scope collisions.

### 21.2 Scope Tests

- Shadowing.
- Nested blocks.
- Closure capture.
- Same symbol name in two modules.
- Import aliases.
- Wildcard imports.
- Overload sets.
- Generic types and type parameters.

### 21.3 Variable Capture Tests

After renaming, re-parse and re-resolve. Confirm every updated reference still binds to the intended `SymbolId` (or its renamed counterpart).

Also confirm unrelated references preserve their original bindings.

### 21.4 Multi-File Tests

- References across multiple files.
- Unsaved editor buffers.
- Read-only files.
- Destination file already exists.
- Import paths requiring updates.
- Case-only renames on case-insensitive filesystems.
- Workspace edits carrying stale versions.

### 21.5 Comment and String Tests

Verify semantic rename leaves comments and string literals untouched by default. If an option exists to replace occurrences inside comments/strings, test that behavior separately.

### 21.6 Undo Tests

Apply rename, undo it, and verify every file, filename, import, and binding returns identically to its pre-rename state.

## 22. Common Mistakes

### Using Find and Replace for Symbols

Accidentally modifies strings, comments, symbols in other scopes, or substrings of longer identifiers.

**Fix:** use `SymbolId` and a reference graph.

### Updating Only the Declaration

Leaves broken references in the program that fail compilation.

**Fix:** find the declaration and every resolved reference.

### Renaming Every Identically Spelled Identifier

Two independent symbols in different scopes can share a name.

**Fix:** check resolved bindings at each site.

### Ignoring Shadowing and Variable Capture

The new name silently binds references to a different symbol.

**Fix:** verify scopes and re-resolve after renaming.

### Skipping Collision Checks

The new name clashes with an existing declaration or generated member.

**Fix:** validate collisions before building the workspace edit.

### Using a Stale Reference Index

An index out of sync with open buffers misses references or edits wrong offsets.

**Fix:** version the index and update per snapshot.

### Applying Multi-File Edits Non-Atomically

Some files update while others fail, leaving the project broken.

**Fix:** build a complete workspace edit, check versions, and support rollback/undo.

### Ignoring Dynamic References

Reflection or string-constructed names are absent from static indexes.

**Fix:** document limits clearly and offer supplemental text search.

### Claiming All External Consumers Updated

The workspace may exclude external public API clients.

**Fix:** report the exact analyzed scope and supply migration guidance.

## 23. Design Workflow for Safe Rename

When implementing safe rename in a DSL editor:

1. **Define symbol identity:** assign every declaration a stable `SymbolId`.
2. **Record reference bindings:** bind every identifier reference to a concrete symbol.
3. **Inspect cursor position:** identify the declaration or reference under the cursor.
4. **Validate the new name:** enforce grammar, keyword, symbol kind, and naming policies.
5. **Gather references in scope:** workspace, module, project, or indexed consumers.
6. **Check collisions:** scopes, overloads, generated names, and file paths.
7. **Check capture:** ensure bindings do not shift unexpectedly.
8. **Build workspace edit:** capture accurate source ranges and document versions.
9. **Preview:** show affected files and locations.
10. **Apply consistently:** handle file-operation errors and version conflicts.
11. **Re-analyze:** re-parse, re-resolve, and verify bindings post-rename.
12. **Undo and report:** support rollback and warn about unverified external/dynamic references.

A rename is truly safe only when the engine can both pinpoint the symbol and prove that in-scope references remain properly bound afterward.

## 24. Comprehensive Example

Suppose a DSL contains:

~~~text
module billing

let taxRate = 0.1

entity Order {
  field total: Money
}

function calculateTax(order: Order): Money
  return order.total * taxRate

function display(order: Order)
  let taxRate = 0
  print(calculateTax(order))
  print(taxRate)
~~~

The user places the cursor on `taxRate` at the module-level declaration and renames it to `standardTaxRate`.

### 24.1 Resolving the Symbol

The editor identifies the `SymbolId` of the module-level variable. The reference inside `calculateTax` points to this symbol. The local `taxRate` inside `display` is a separate symbol.

### 24.2 Checking Collisions

The engine confirms `standardTaxRate` does not exist in module scope and does not clash with imports or generated names.

### 24.3 Generating Edits

Locations to update:

- The module-level `taxRate` declaration.
- The `taxRate` reference inside `calculateTax`.

Positions inside `display` remain untouched because they bind to the local variable.

### 24.4 Result

~~~text
module billing

let standardTaxRate = 0.1

entity Order {
  field total: Money
}

function calculateTax(order: Order): Money
  return order.total * standardTaxRate

function display(order: Order)
  let taxRate = 0
  print(calculateTax(order))
  print(taxRate)
~~~

After applying edits, the editor re-parses and re-resolves. The reference inside `calculateTax` binds to the renamed symbol, while local `taxRate` inside `display` preserves its original binding.

## 25. Self-Check Questions

1. How does safe rename differ from Find and Replace?
2. Why does a symbol need an identity independent of its display name?
3. What locations does a reference graph help find?
4. How is the symbol at the cursor position identified?
5. How can shadowing and variable capture break a rename?
6. Should renaming one overload rename the entire overload set?
7. Why are comments and string literals usually excluded from semantic rename?
8. What limits do dynamic lookup and reflection impose on reference search?
9. What invariants must a workspace edit preserve across multiple files?
10. Why check document versions before applying a rename?
11. What roles do LSP `prepareRename` and `rename` serve?
12. How does renaming a public API differ from renaming a local variable?
13. How do source maps help rename symbols generated from macros?
14. Why re-verify bindings after applying a rename?
15. How do undo and transactions prevent half-applied renames?

Safe rename is a semantics-driven refactoring. When an editor relies on symbol identities, reference bindings, scope and collision checks, and versioned workspace edits, users can rename symbols without inadvertently altering unrelated symbols or program behavior.
