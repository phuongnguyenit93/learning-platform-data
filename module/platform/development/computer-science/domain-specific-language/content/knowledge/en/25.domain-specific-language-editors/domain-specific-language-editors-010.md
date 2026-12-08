# Refactoring

As a model or program written in a Domain-Specific Language (DSL) evolves over time, authors often need to rename elements, extract long expressions, consolidate repeated steps, move declarations to other modules, or change an operation's signature. These changes aim to clarify program structure while keeping specified behavior intact. In software engineering, this practice is called **refactoring**.

In a DSL editor, refactoring comprises operations that analyze source code and apply edits aware of syntax, scope, types, and symbol relationships. A rename operation must not blindly replace every identical string; it must pinpoint the exact declaration and all references pointing to it. Moving an entity must update related imports and references. Extracting an expression must preserve evaluation order, data types, and variable scope.

Good refactoring makes programs easier to read, extend, and maintain. Achieving this requires the editor to coordinate a parser, AST or concrete syntax tree, symbol table, type checker, source map, and document editing engine. Operations also need safety preconditions, change previews, conflict handling, and undo support.

This lesson covers refactoring principles in DSL editors, common operations, analyzing and building workspace edits, safety limits, Language Server integration, testing, and a practical implementation workflow.

## 1. What Is Refactoring?

Refactoring is modifying the internal structure of a program without intentionally changing its observable behavior under defined conditions.

For example, consider a query with a long filter condition:

~~~text
query eligibleOrders {
  from Order
  where status == PAID
    and total >= minimumAmount
    and customer.active == true
}
~~~

The customer check can be extracted into a function:

~~~text
function isActiveCustomer(customer: Customer): Boolean {
  return customer.active == true
}

query eligibleOrders {
  from Order
  where status == PAID
    and total >= minimumAmount
    and isActiveCustomer(customer)
}
~~~

The intent is to name a meaningful domain concept. However, the change qualifies as a valid refactoring only if the new expression has identical semantics in every context where the query may run. If the extracted function resolves a different binding, alters call ordering, or handles nulls differently, behavior changes.

### 1.1. Refactoring vs. Bug Fixing and Feature Changes

These three activities serve distinct goals:

| Activity | Goal | Example |
| --- | --- | --- |
| Refactoring | Improve structure while preserving behavior | Rename an operation and update all references |
| Bug fix | Fix incorrect behavior | Fix a condition wrongly rejecting valid orders |
| Feature change | Add or change behavior | Add status `REFUNDED` to order lifecycle |

One commit may combine multiple goals, yet the editor should keep each operation's intent distinct. When a user invokes Rename, the editor must not silently alter business logic or normalize unrelated values.

### 1.2. Language-Aware Refactoring

A plain text editor sees only character positions. A DSL editor knows:

- Which tokens are identifiers, keywords, literals, or operators.
- Which symbol each identifier references.
- Which scope or namespace owns each declaration.
- Expression and parameter types.
- Relationships among entities, properties, workflows, and actions.
- Which imports must update when declarations move.
- Source spans of every AST node.

Using this knowledge, the editor applies selective edits and explains why each reference is modified.

### 1.3. Observable Behavior

A DSL's observable behavior may cover more than return values:

- Expression values.
- Action execution order.
- Side effects and service calls.
- Exceptions or runtime diagnostics.
- Access permissions and transaction boundaries.
- Event emission order.
- Serialization formats.
- Compatibility with downstream programs or consumers.

Thus, refactoring correctness depends strictly on the DSL's formal semantics. Two syntactically equivalent-looking rewrites may behave differently at runtime.

## 2. The Editor's Role in Refactoring

The editor is where users invoke operations and review results. It may analyze documents locally or delegate refactoring requests to a Language Server.

Typical architecture:

~~~text
User selects code region
        |
        v
Editor / Language Server Client
        |
        v
Analyze document and workspace
        |
        +--> Parser / AST
        +--> Symbol Table
        +--> Type Information
        +--> Dependency Index
        |
        v
Refactoring Engine
        |
        v
Edit Plan / Workspace Edit
        |
        v
Preview and confirmation
        |
        v
Apply edits
        |
        v
Re-analyze and refresh diagnostics
~~~

The refactoring engine must share exact syntactic and semantic rules with the compiler or runtime. If the editor and compiler disagree on scoping, Rename or Move can generate code the editor thinks is valid while the compiler resolves to another symbol.

### 2.1. Current Document vs. Full Workspace

Some refactorings affect only the open document—for instance, Extract Variable usually edits a local span within one file.

Others require scanning multiple files:

- Renaming a symbol referenced across modules.
- Moving an entity to a different namespace.
- Changing the signature of a widely called operation.
- Renaming an enum value used across multiple schemas.
- Moving files and updating imports.

The editor must clearly separate document-level from workspace-level operations. Never claim a Rename succeeded globally if only the open file updated while cross-file references stayed stale.

### 2.2. Refactoring Engine and User Interface

The UI can expose actions such as:

- Rename.
- Extract Variable.
- Extract Function or Operation.
- Inline Variable.
- Inline Function.
- Move Declaration.
- Change Signature.
- Convert to Named Parameter.
- Organize Imports.

Available actions depend on the DSL. Not every general-purpose programming refactoring makes sense in a business-domain DSL.

### 2.3. Partial Support

An editor might support Rename fully while supporting Extract Function only for certain expression forms. Honest bounded support is better than offering a broad action that cannot guarantee semantics.

When lacking sufficient information to act safely, explain the limitation and guide manual edits.

## 3. Foundational Structures Required

Refactoring depends on the syntactic and semantic models built by the editor.

### 3.1. AST and Source Ranges

The AST captures meaningful program structure. Every node should carry a source range mapping back to character offsets.

For example:

~~~text
Expression
  BinaryExpression
    left: PropertyAccess
      receiver: NameReference("order")
      property: "total"
    operator: ">="
    right: NameReference("minimumTotal")
~~~

With accurate source spans, the editor replaces exact expression or identifier ranges. Without source ranges, the engine must hunt text strings, risking wrong edits when identical expressions repeat.

### 3.2. Concrete Syntax Tree and Trivia

ASTs typically omit parentheses, comments, whitespace, and raw token formatting, which refactoring should preserve whenever possible.

A Concrete Syntax Tree (CST) or token stream with trivia records:

- Comments.
- Whitespace.
- Separators.
- Brackets and parentheses.
- Literal spellings.
- Exact positions and spans.

For example, two declarations may share identical ASTs while carrying different comments and formatting:

~~~text
// Minimum value to accept an order
constant minimumTotal = 100000
~~~

Replacing an entire node with reprinted AST text can strip comments. CSTs or trivia tracking preserve non-semantic text.

### 3.3. Symbol Table

The symbol table links declarations to references:

~~~text
Symbol
  id
  name
  kind
  declaringScope
  type
  declarationLocation
  references
~~~

Every identifier occurrence binds to a `Symbol` ID. Rename uses symbol identity to locate exact references even when multiple scopes reuse the same name.

### 3.4. Type Information

Extract and Inline operations often need expression types. For instance, extracting `order.total * quantity` requires knowing the result type to generate a matching variable declaration or function signature.

Type info also verifies whether a rewrite alters overload resolution or implicit conversions.

### 3.5. Dependency Graph

Declarations may be referenced across modules or inside schemas and workflows. A dependency graph identifies impacted dependents during moves or signature changes.

The graph should track dependency kinds, such as:

- Type references.
- Function calls.
- Property accesses.
- Imports.
- Inheritance.
- Schema references.
- Generated artifact dependencies.

Not every dependency kind updates the same way.

## 4. General Refactoring Workflow

A refactoring operation can be structured into distinct phases:

1. Identify the selected element or code span.
2. Run required syntactic and semantic analysis.
3. Verify preconditions.
4. Compute all affected locations.
5. Build an edit plan.
6. Check for conflicts and validity.
7. Show preview if appropriate.
8. Apply edits atomically/consistently.
9. Re-analyze and update diagnostics.
10. Support undo or recovery if needed.

### 4.1. Preconditions

Preconditions must hold before applying a transformation.

For Rename:

- Cursor rests on a resolved identifier.
- New name satisfies grammar rules.
- New name does not collide in target scopes.
- Every affected reference can be identified.
- No required file is uneditable.

For Extract Function:

- Selection forms one or more complete syntactic nodes.
- Selection does not cut across non-extractable boundaries.
- Variables used inside can become valid parameters or captures.
- Control flow and returns can be represented cleanly in the new function.

### 4.2. Postconditions

Postconditions define required invariants after edits land:

- Only the selected symbol is renamed.
- Every reference resolved to that symbol is updated.
- No new name collisions arise.
- The AST still parses cleanly.
- Semantic links still bind to the right declarations.
- Files are updated in sync.

Postconditions can be validated pre-commit by applying edits to an in-memory copy or staged snapshot.

### 4.3. Edit Plan

Never mutate files as soon as the first reference is found. Assemble a complete plan upfront:

~~~text
RefactoringPlan
  operation: Rename
  targetSymbol: SymbolId(42)
  edits:
    - file: sales.dsl
      range: 12:8..12:16
      replacement: customerCode
    - file: report.dsl
      range: 4:18..4:26
      replacement: customerCode
  conflicts:
    - none
~~~

An edit plan can be previewed, verified, logged, and applied as a single unit.

## 5. Rename: Safe Symbol Renaming

Rename is among the most common refactorings. The user selects a declaration or reference, supplies a new name, and the editor updates all occurrences bound to that symbol.

For example:

~~~text
entity Customer {
  property customerName: String
}

query activeCustomers {
  from Customer
  select customerName
}
~~~

Renaming `customerName` to `displayName` updates both the property declaration and the query reference.

### 5.1. Why Global Text Replacement Fails

Suppose a DSL has nested scopes:

~~~text
workflow processOrder {
  variable status = "NEW"

  step check {
    variable status = "READY"
    log(status)
  }

  publish(status)
}
~~~

Renaming the workflow-level `status` must not touch the local `status` inside `step check`. Symbol resolution tells apart which declaration each reference belongs to.

### 5.2. Rename Workflow

1. Identify the symbol at the cursor.
2. Check that its kind permits renaming.
3. Collect declaration and references.
4. Validate the new name against DSL identifier rules.
5. Check scope and namespace collisions.
6. Update imports or aliases if required.
7. Build the workspace edit.
8. Apply edits and re-analyze affected workspace files.

### 5.3. Validating the New Name

Reject a new name if it:

- Is a reserved keyword.
- Violates grammar rules.
- Clashes with another declaration in the same scope.
- Introduces ambiguity in a namespace.
- Rebinds an existing reference via shadowing.
- Violates DSL naming conventions or constraints.

Display conflicts before applying changes.

### 5.4. Renaming from a Reference

Users can start Rename at a usage site rather than the declaration. Because the symbol table links references back to symbols, the editor still locates the declaration.

If a reference is unresolved due to syntax errors, decide whether to offer a purely local textual rename. Keep textual rename clearly distinct from semantic rename due to its lower safety guarantees.

### 5.5. Generated Names and Indirect References

Some DSLs construct names via conventions, reflection, or string literals:

~~~text
invokeByName("calculateTotal")
~~~

If the engine cannot prove the string references the symbol, do not mutate it automatically. Offer an optional textual occurrence review list instead.

### 5.6. Multi-File Renames

When symbols are imported across modules, update every dependent file. If any file is read-only or modified concurrently in another editor, check versions and report conflicts instead of overwriting newer edits.

## 6. Extract Variable

Extract Variable gives a name to an expression and replaces the expression with the new variable.

Before:

~~~text
query highValueOrders {
  from Order
  where order.total >= minimumAmount * exchangeRate
}
~~~

After:

~~~text
query highValueOrders {
  from Order
  let threshold = minimumAmount * exchangeRate
  where order.total >= threshold
}
~~~

The `let` syntax above is illustrative; real edits must match the target DSL's declaration syntax.

### 6.1. Selecting the Expression

Verify the selection corresponds to a complete expression node. Partial tokens or disjoint expression fragments are invalid targets.

Editors can also let users place the caret inside an expression without highlighting the whole span, choosing the innermost or outermost expression interactively.

### 6.2. Choosing Declaration Placement

Declare the new variable in a scope accessible to all replacement sites. Placing it too deep hides it from later usages; hoisting it too high can change when it evaluates.

For instance, if an expression depends on the current row in a query, the declaration must remain inside per-row scope or an equivalent-semantics position.

### 6.3. Evaluation Order and Side Effects

Consider:

~~~text
calculateNextSequence() + calculateNextSequence()
~~~

Extracting into a single variable:

~~~text
let sequence = calculateNextSequence()
sequence + sequence
~~~

reduces calls from two to one—which violates behavior preservation if `calculateNextSequence()` has side effects.

Pure expressions are straightforward to extract safely. For impure or time-dependent expressions, reject extraction or require explicit confirmation that behavior changes.

### 6.4. Naming the Variable

Suggest a sensible name derived from expression or type while letting the user customize it. Validate the name and ensure no shadowing or collisions occur.

### 6.5. Type Checking

The new variable's type must match the expression type. If the DSL supports type inference, omit explicit annotations if preferred; otherwise emit the required type annotation.

## 7. Extract Function or Operation

Extract Function turns a logic fragment into a named function or operation.

Before:

~~~text
workflow processOrder(order) {
  if order.total > 0 and order.customer.active {
    reserveInventory(order)
    chargePayment(order)
  }
}
~~~

After:

~~~text
function canProcess(order: Order): Boolean {
  return order.total > 0 and order.customer.active
}

workflow processOrder(order) {
  if canProcess(order) {
    reserveInventory(order)
    chargePayment(order)
  }
}
~~~

### 7.1. Identifying Extractable Regions

The selection must form a valid syntactic unit. Candidates include:

- An expression extracted into a value-returning function.
- A sequence of statements extracted into an operation.
- A condition extracted into a predicate.
- A sequence of workflow steps extracted into a sub-workflow if supported.

Not every selection is extractable—for example, starting inside an `if` branch and ending outside its block breaks control-flow structure.

### 7.2. Determining Inputs and Outputs

Analyze variables read and written inside the selection:

- Outer variables read inside become parameters or captured variables.
- Variables declared and used strictly inside become local variables of the new function.
- Values computed inside and read afterward become return values.
- Multiple outputs may require a result object or tuple if supported by the DSL.

For example:

~~~text
variable subtotal = calculateSubtotal(order)
variable tax = calculateTax(subtotal)
variable total = subtotal + tax
~~~

Extracting all three lines returns `total` if only `total` is used afterward. If both `subtotal` and `tax` are also read later, a composite return structure is required.

### 7.3. Control Flow

`return`, `break`, `continue`, `throw`, and early exits complicate extraction.

For example:

~~~text
for item in items {
  if item.invalid {
    continue
  }
  process(item)
}
~~~

Extracting just the `if` block into a function breaks `continue`, because `continue` belongs to the caller's loop. The engine must either transform control flow into explicit status return values or reject the extraction.

### 7.4. Parameters and Captures

When the new function sits in another scope, pass outer variables as parameters or capture them per DSL rules.

For example:

~~~text
function calculateDiscount(order: Order, customer: Customer): Decimal {
  ...
}
~~~

Bind parameters by symbol identity rather than string names, and choose a clear, deterministic parameter order.

### 7.5. Placement and Naming

Place the new function in the current module, nearest namespace, or enclosing scope if nested functions are allowed, without unintentionally widening visibility.

## 8. Inline Variable and Inline Function

Inlining is the inverse of extraction: replacing references with the declaration's initializer or function body.

### 8.1. Inline Variable

Before:

~~~text
let threshold = minimumAmount * exchangeRate
where order.total >= threshold
~~~

After:

~~~text
where order.total >= minimumAmount * exchangeRate
~~~

Inlining is safe only when substituting the expression does not alter evaluation count or timing.

If a variable is referenced three times and its initializer is pure, duplicating the expression three times preserves results. If the initializer has side effects, duplication changes behavior.

### 8.2. Inline Function

Before:

~~~text
function isEligible(order: Order): Boolean {
  return order.total >= minimumAmount
}

where isEligible(order)
~~~

After:

~~~text
where order.total >= minimumAmount
~~~

Handle parameter substitution, captures, overloads, and recursion carefully. Let users choose whether to inline one call site or all call sites.

### 8.3. Preserving Parentheses and Precedence

When inlining expressions, insert parentheses wherever operator precedence requires:

~~~text
let value = a + b
result = value * c
~~~

Correct inline:

~~~text
result = (a + b) * c
~~~

Omitting parentheses yields `a + (b * c)`, changing semantics.

### 8.4. Comments and Formatting

Handle declaration comments deliberately. When inlining, keep comments beside the substituted expression, move them to the call site, or warn the user if no natural equivalent exists.

## 9. Move Declaration

Move transfers a declaration to another module, namespace, or file while updating imports and references.

For example:

~~~text
namespace sales {
  entity Customer {
    id: UUID
    name: String
  }
}
~~~

Moving `Customer` to namespace `crm` produces:

~~~text
namespace crm {
  entity Customer {
    id: UUID
    name: String
  }
}
~~~

Modules referencing `Customer` must add imports or update qualified names.

### 9.1. Checking Visibility

Before moving, verify:

- Is the declaration exported?
- Does the target scope permit this declaration kind?
- Are all dependencies accessible from the new namespace?
- Does the move introduce new circular dependencies?
- Does the target namespace already contain a conflicting name?

### 9.2. Updating References

References can be updated by:

- Adding imports to consuming modules.
- Converting names to qualified names.
- Introducing aliases on collision.
- Moving a tightly coupled cluster of declarations together.

Keep policies aligned with the DSL's idiomatic import style.

### 9.3. Moving Files

If modules map 1-to-1 to files, Move must update file paths and project metadata so module names and file layout remain consistent with the build system.

### 9.4. Moving Clusters of Declarations

An entity may depend heavily on helper enums or types. Offer moving the group together or moving one declaration and rewriting imports—never move extra declarations silently beyond what the user asked for.

## 10. Change Signature

Change Signature adds, removes, reorders, renames, or retypes parameters of a function, operation, or action.

Before:

~~~text
function calculateTax(amount: Decimal, rate: Decimal): Decimal
~~~

After reordering and adding `currency`:

~~~text
function calculateTax(
  amount: Decimal,
  currency: Currency,
  rate: Decimal
): Decimal
~~~

All call sites must update according to resolved symbol and parameter rules.

### 10.1. Adding Parameters

When adding a parameter, supply values for existing calls via:

- Default values.
- Argument placeholders for the user to fill in.
- Named arguments.
- Flagging call sites that cannot be auto-updated.

Never invent fake business values silently.

### 10.2. Removing Parameters

Before deleting a parameter, confirm the body no longer references it. If still used, disallow removal until the body is updated.

### 10.3. Changing Types

Changing a parameter type can break existing call sites. Use the type checker to check argument compatibility.

Insert casts or conversions only when well-defined by the DSL and semantics-preserving.

### 10.4. Reordering and Named Arguments

With named arguments, reordering parameters may leave named call sites intact; positional call sites must have arguments reordered to match.

For example:

~~~text
calculateTax(amount = total, rate = taxRate)
~~~

Named arguments make parameter reordering safer, though renaming a parameter still requires updating argument labels at call sites.

### 10.5. Overloads and Default Parameters

When overloaded functions share a name, pinpoint the exact overload edited and call sites bound to it. Changing a signature can shift calls to a different overload; re-verify resolution after building the edit plan.

## 11. Organize Imports and Declaration Cleanup

A DSL editor can sort imports and prune unused ones.

Before:

~~~text
import sales.Order
import crm.Customer
import sales.Order
import billing.Invoice

query activeOrders {
  from Order
}
~~~

After:

~~~text
import sales.Order

query activeOrders {
  from Order
}
~~~

Exact behavior follows DSL import and namespace conventions.

### 11.1. Identifying Used Imports

Never determine import usage via text search, as names appear in comments and strings. Use the AST and symbol resolution.

### 11.2. Wildcard Imports

With wildcard imports, pruning is trickier because one wildcard may pull in multiple symbols. Define whether to retain wildcards or expand them into explicit imports.

### 11.3. Ambiguous Imports

If two namespaces export the same name, Organize Imports must not arbitrarily pick one by order. Keep qualifiers or report ambiguity.

## 12. Domain-Specific Refactorings for Business DSLs

DSLs introduce concepts absent from general-purpose languages, enabling domain-aware refactorings.

### 12.1. Extract Query

Name a subquery for reuse:

Before:

~~~text
from Order
where status == PAID and total > 0
select id
~~~

After:

~~~text
query payableOrders {
  from Order
  where status == PAID and total > 0
}

query paidOrderIds {
  from payableOrders
  select id
}
~~~

Verify the extracted query preserves output type, scope, and filter semantics.

### 12.2. Extract Workflow Step

Turn a step group into a sub-workflow:

~~~text
workflow processOrder {
  step validate
  step reserve
  step charge
  step notify
}
~~~

The sub-workflow must wire inputs and outputs properly while preserving execution order, retries, transactions, and compensation semantics.

### 12.3. Extract Constraint

Promote repeated predicates into named constraints:

Before:

~~~text
where order.total >= 0 and order.tax >= 0
~~~

After:

~~~text
constraint nonNegativeAmounts {
  require Order.total >= 0
  require Order.tax >= 0
}
~~~

Moving a query predicate into a constraint is valid only when the DSL defines identical semantics and evaluation timing.

### 12.4. Convert Literal to Enum

When a field repeatedly uses raw strings:

~~~text
status == "PENDING"
status == "PAID"
~~~

Create an enum and replace literals with enum values after checking exhaustive values, serialization contracts, and consumers.

### 12.5. Extract Shared Type

When multiple entities duplicate address fields, extract a shared value object:

~~~text
type Address {
  street: String
  city: String
  postalCode: String
}
~~~

Replace repeated fields with `Address`, checking whether embedding changes storage layout or serialization semantics.

### 12.6. Rename Domain Concept

Renaming an entity can affect:

- Type references.
- Relationship endpoints.
- Query sources.
- Workflow parameters.
- Schema definitions.
- API operations.
- Table or resource names.
- Documentation and metadata.

Distinguish internal symbol renames from externally published physical names. Public API or database contracts may require migrations or alias compatibility.

## 13. Text Edits and Workspace Edits

Once computed, the engine encodes edits for the editor to apply.

### 13.1. Text Edits

A text edit replaces a range in one document with new text:

~~~text
TextEdit
  range
  newText
~~~

Ranges use line/character or offsets per protocol. Align position encoding and range conventions between server and client.

### 13.2. Workspace Edits

A workspace edit bundles multiple text edits across files alongside file operations:

~~~text
WorkspaceEdit
  documentChanges:
    - edit sales.dsl
    - edit report.dsl
    - rename customer.dsl to crm/customer.dsl
~~~

Workspace edits suit multi-file Rename, Move, and Change Signature operations.

### 13.3. Ordering Edits by Position

When applying multiple snapshot-offset edits within a single file, apply from bottom to top so trailing edits never shift earlier offsets.

Alternatively, rely on the editor's versioned workspace-edit API. Never apply sequential string replacements blindly without adjusting offsets.

### 13.4. Document Versions

Tag workspace edits with the analyzed document version. If the user edits the file mid-flight, versions mismatch.

The client can reject stale edits or ask the server to recompute, preventing corrupted edits on changed text.

### 13.5. Atomicity

For multi-file refactorings, users expect all changes to succeed together or none at all. True atomicity depends on editor and protocol capabilities.

When lacking true transactions, reduce partial-edit risk by validating the entire edit plan and versions upfront before executing file moves or text writes.

## 14. Preview, Confirmation, and Undo

Broad refactorings should offer a preview before applying.

### 14.1. Preview

A preview can display:

- List of affected files.
- Modified declarations.
- Updated references.
- Added or removed imports.
- Moved or renamed files.
- Conflicts or sites requiring manual edits.

Users inspect per-file diffs and choose whether to proceed or cancel.

### 14.2. Inline Rename Preview

For local renames, the editor can update visible references live as the user types the new name, while still letting users cancel cleanly upon conflicts or Escape.

### 14.3. Undo

Undo should revert the entire refactoring as one historical step when supported by the editor. Undoing only the active file in a multi-file rename leaves the workspace broken.

### 14.4. History and Auditing

In regulated environments, log the operation, target symbol, affected files, and actor. Version control can store the full diff without duplicating full source inside audit logs.

## 15. Semantic Safety and Limits of Refactoring

Not every transformation can be proven safe across all DSLs. Engines must assess provability and risk explicitly.

### 15.1. Semantic Equivalence

Two programs are equivalent if they exhibit identical observable behavior across valid inputs and execution environments per DSL specification.

A refactoring often assumes:

- Functions are pure.
- Expressions do not throw errors.
- Bindings remain unchanged.
- No dynamic lookup occurs.
- No reflection occurs.
- No hidden macros or code generation interfere.
- Evaluation order is fixed.

If any assumption fails or cannot be verified, do not claim the edit is unconditionally safe.

### 15.2. Side Effects

Actions that write data, emit events, or call external APIs make reordering or changing evaluation counts dangerous.

For example:

~~~text
if reserveInventory(order) and chargePayment(order) {
  publishConfirmation(order)
}
~~~

Splitting or reordering those calls changes observable effects. Engines need effect metadata or must reject transformations when purity cannot be proven.

### 15.3. Exceptions and Error Behavior

Moving an expression can trigger runtime errors earlier, later, or outside `catch` handlers.

For instance, hoisting an expression out of an `if` branch evaluates it even when the branch is skipped—potentially changing runtime failures even when normal outputs match.

### 15.4. Nullability and Short-Circuiting

Rewriting boolean or member expressions can alter null checks or short-circuit evaluation. Preserve evaluation order and short-circuiting strictly.

### 15.5. Dynamic Features

Reflection, string-based invocation, dynamic property access, and macros create references invisible to static indexes. Warn users about unverified dynamic references during Rename or Move.

### 15.6. Guarantee Levels

Refactorings can be categorized by confidence:

- **Guaranteed:** engine verifies all required safety preconditions.
- **Conditionally safe:** user must confirm stated assumptions.
- **Textual:** string-level change without semantic guarantees.
- **Unsupported:** reliable edits cannot be constructed.

Present guarantee tiers honestly; never label a textual edit as semantic refactoring.

## 16. Comments, Formatting, and Generated Regions

Refactoring must respect how authors organize files.

### 16.1. Comments Attached to Nodes

Comments may precede declarations, sit at line ends, or live inside blocks. Define clear rules attaching comments to AST/CST nodes.

For example:

~~~text
// Maximum days to keep an order pending
constant pendingDays = 7
~~~

Moving the constant should carry its doc comment along, whereas section-level header comments must not move blindly with a single child declaration.

### 16.2. Formatting

After refactoring, the editor may format modified spans or the full file. Whole-file reformatting creates noisy diffs that obscure the actual refactoring.

Prefer preserving trivia and formatting only newly generated/edited spans unless the user triggers Format Document separately.

### 16.3. Generated Regions

Some DSLs embed generated code blocks or generator-managed regions. Refactoring must never edit generated sections whose source of truth lives in another model.

Redirect users to the source model or keep generated sections read-only.

### 16.4. Comments and String Literals

Never substitute names inside comments or string literals during semantic Rename unless explicitly defined as references by the DSL; offer textual search separately.

## 17. Language Server Protocol Integration

LSP standardizes core refactoring requests.

Relevant capabilities include:

- Rename.
- Prepare Rename.
- Code Action.
- Workspace Edit.
- Document Changes.
- Execute Command.
- Formatting.
- References and Definition.

Exact method names and options depend on LSP version and client support.

### 17.1. Prepare Rename

Checks whether the cursor rests on a renameable symbol and returns the active range and placeholder. Reject keywords, literals, and unresolved sites.

### 17.2. Rename Request

Receives cursor position and new name; returns a `WorkspaceEdit` updating all known occurrences after validating names and conflicts.

### 17.3. Code Actions

Operations like Extract, Inline, Move, or Convert are commonly surfaced as Code Actions, optionally tied to diagnostics or cursor selections.

### 17.4. Lazy Action Resolution

When many code actions exist or computing edits is costly, return lightweight action descriptors first and resolve the full `WorkspaceEdit` only when the user picks an action.

### 17.5. Shared Document Management

The LSP client manages open buffers while the server tracks synced copies. Keep workspace edits version-aligned; for unopened files, read workspace files or emit client-supported resource operations.

### 17.6. Capability Negotiation

Not all clients support every workspace edit or file operation. Inspect negotiated capabilities and fall back gracefully—never emit file-rename resource operations if the client did not advertise support.

## 18. Performance and Incremental Analysis

Large workspaces hold thousands of files and references. Refactoring engines must balance thoroughness with interactive latency.

### 18.1. Symbol and Reference Indexes

Maintain indexes such as:

~~~text
SymbolIndex
  SymbolId -> declaration
  SymbolId -> references
  FileUri -> symbols
~~~

Update changed files incrementally instead of re-scanning the entire workspace on every action.

### 18.2. Incremental Parsing

Re-parse changed regions and reuse untouched subtrees. Because declaration edits can alter cross-file resolution, keep semantic dependency tracking up to date.

### 18.3. Bounding Searches

When dynamic references require supplemental textual search, distinguish verified semantic references from textual matches clearly.

### 18.4. Task Cancellation

Cancel stale edit calculations if the user closes documents or triggers a fresh rename, ensuring outdated results never apply.

### 18.5. Caching and Invalidation

Cache symbols and references, invalidating on file, import, build-config, or generated-index changes. Stale caches are worse than cache misses because they generate wrong edits.

## 19. Diagnostics and Conflict Handling

Refactorings fail when conflicts or missing information occur. Report causes clearly.

### 19.1. Name Conflicts

For example, renaming property `total` to `status` inside an entity that already declares `status`. Reject or prompt to resolve the collision.

### 19.2. Import Conflicts

Moving `Customer` into a namespace already holding another `Customer` creates ambiguity. Suggest an alias or qualified reference.

### 19.3. Type Conflicts

Change Signature may leave a call passing `String` where `Decimal` is now expected. Flag call sites needing manual updates.

### 19.4. File Permission Conflicts

Read-only, out-of-workspace, or externally owned files may reject writes. List skipped files and their impact.

### 19.5. Concurrent Document Modification Conflicts

If a file changes after the edit plan was built, ranges go stale. Detect version/hash mismatches and recompute.

### 19.6. Never Hide Partial Updates

If only part of a refactoring applied, report partial status and enumerate remaining locations—never report full success.

## 20. Testing Refactoring

Test both textual edits and post-edit semantics.

### 20.1. Golden Edit Tests

Each test specifies:

- Input DSL.
- Cursor position or selection.
- Refactoring operation.
- Parameters (e.g., new name).
- Expected output.

Example Rename test:

Input:

~~~text
entity Order {
  property total: Decimal
}
query orders {
  from Order
  select total
}
~~~

Operation: rename property `total` to `amount`.

Expected:

~~~text
entity Order {
  property amount: Decimal
}
query orders {
  from Order
  select amount
}
~~~

Confirm identically named symbols in unrelated scopes remain unchanged.

### 20.2. Semantic Tests

After applying edits, re-analyze and assert:

- Valid AST parse.
- Name resolution still binds to expected symbols.
- Type checking introduces no unexpected errors.
- Overload resolution does not drift unintentionally.
- Dependency graph updates properly.

### 20.3. Behavior Tests

For Extract and Inline operations affecting evaluation, execute programs before and after on identical inputs and compare outputs, diagnostics, and observable side effects.

While not a universal proof across all inputs, behavior tests provide vital practical verification.

### 20.4. Negative Tests

Verify rejection when:

- New name is invalid.
- Duplicate declaration occurs.
- Selection slices across node boundaries.
- Expressions contain unpreservable side effects.
- Control flow blocks function extraction.
- Dependent files are uneditable.
- Workspace version changed mid-flight.

### 20.5. Multi-File Tests

Construct multi-module workspace fixtures with imports, aliases, and cross-file references. Confirm Rename, Move, and Change Signature update all files accurately.

### 20.6. Undo and Redo Tests

Apply refactoring, undo, and redo; confirm every document matches pre- and post-refactoring snapshots identically.

### 20.7. Property-Based Tests

Generate small grammar-valid ASTs or programs, apply valid refactorings, and assert invariants such as clean parsing, zero duplicate symbols, and consistent source maps.

## 21. Example Rename Implementation Using a Symbol Index

A clean API separates planning from execution:

~~~java
record TextRange(int startOffset, int endOffset) {}

record TextEdit(
    String documentUri,
    TextRange range,
    String newText
) {}

record Symbol(
    String id,
    String name,
    String kind,
    String documentUri,
    TextRange declarationRange
) {}

record RenamePlan(
    String symbolId,
    String newName,
    List<TextEdit> edits
) {}
~~~

Refactoring engine:

~~~java
RenamePlan prepareRename(
    Symbol target,
    String newName,
    SymbolIndex index,
    ScopeModel scopes
) {
    validateIdentifier(newName);

    if (scopes.hasConflict(
        target.id(),
        target.declarationScope(),
        newName
    )) {
        throw new RefactoringConflict(
            "The new name conflicts with an existing declaration."
        );
    }

    List<Reference> references =
        index.referencesOf(target.id());

    List<TextEdit> edits = new ArrayList<>();

    edits.add(new TextEdit(
        target.documentUri(),
        target.declarationRange(),
        newName
    ));

    for (Reference reference : references) {
        edits.add(new TextEdit(
            reference.documentUri(),
            reference.range(),
            newName
        ));
    }

    return new RenamePlan(target.id(), newName, edits);
}
~~~

This is illustrative pseudocode. Real implementations must also handle imports, aliases, document versions, encodings, dynamic references, read-only files, and protocol-compliant workspace edits.

### 21.1. Applying Edits in Order

When applying offset-based edits within one file, sort descending by `startOffset`:

~~~java
edits.sort(
    Comparator.comparingInt(
        edit -> edit.range().startOffset()
    ).reversed()
);
~~~

Applying from end of file backward keeps earlier offsets valid.

### 21.2. Post-Application Verification

Before sending edits—or right after applying them—re-analyze inside a workspace snapshot and assert:

- The new name resolves to the same logical symbol identity.
- No semantic references still point to the old name.
- No duplicate declarations appeared.
- All imports remain valid.

If validation fails, abort or surface the conflict rather than committing an inconsistent edit.

## 22. Comprehensive Example: Refactoring an Order Workflow

Initial DSL:

~~~text
workflow processOrder(order: Order) {
  if order.customer.active == true
      and order.total > 0
      and order.items.size() > 0 {
    reserveInventory(order)
    chargePayment(order)
    publishConfirmation(order)
  }
}
~~~

The author wants to improve readability and reuse.

### 22.1. Extracting the Condition into a Function

Extract the condition:

~~~text
function canProcessOrder(order: Order): Boolean {
  return order.customer.active == true
      and order.total > 0
      and order.items.size() > 0
}
~~~

Workflow becomes:

~~~text
workflow processOrder(order: Order) {
  if canProcessOrder(order) {
    reserveInventory(order)
    chargePayment(order)
    publishConfirmation(order)
  }
}
~~~

The engine verifies the new function receives `order` properly without altering expression semantics.

### 22.2. Extracting a Workflow Step

If the DSL supports sub-workflows, payment and notification can be extracted:

~~~text
workflow completeOrder(order: Order) {
  chargePayment(order)
  publishConfirmation(order)
}
~~~

Main workflow:

~~~text
workflow processOrder(order: Order) {
  if canProcessOrder(order) {
    reserveInventory(order)
    completeOrder(order)
  }
}
~~~

Safe only when step ordering, transactions, retries, and error handling remain intact.

### 22.3. Rename

Renaming `canProcessOrder` to `isOrderEligible` updates its declaration and every resolved call site.

Any distinct function sharing that name in another namespace stays untouched.

### 22.4. Preview and Verification

Before applying, the preview summarizes:

- Create function `isOrderEligible` in module `sales`.
- Replace one conditional expression in `processOrder`.
- Create workflow `completeOrder`.
- Replace action group with one sub-workflow call.
- Zero name or import conflicts.
- All impacted source ranges.

Afterward, the editor re-parses, type-checks, refreshes references, and runs relevant tests.

This example illustrates chaining multiple refactorings, each backed by its own edit plan and semantic checks so users can inspect and undo safely.

## 23. Common Design Mistakes

**Replacing strings instead of symbols.** Modifies unrelated variables sharing the same name in other scopes. Use symbol identity and reference indexes.

**Editing only the open file.** Rename or Move impacts multiple modules. Compute full workspace edits.

**Skipping conflict checks before applying.** New names can shadow or introduce ambiguity. Verify scopes and namespaces upfront.

**Extracting side-effecting expressions without preserving call counts.** Alters runtime behavior. Check effect metadata or reject extraction.

**Ignoring control flow.** `return`, `break`, and `continue` lose meaning when moved into extracted functions. Analyze control flow before extracting.

**Inlining without parentheses.** Alters operator precedence. Render expressions from the AST with required parentheses.

**Losing comments and formatting.** Wholesale node replacement wipes trivia. Preserve CSTs or attach/move comments explicitly.

**Skipping document version checks.** Edit plans carry stale ranges. Validate document versions before applying edits.

**Applying multi-file edits inconsistently.** Some files change while others fail. Build complete plans and apply consistent workspace edits.

**Omitting unified undo.** Multi-file changes become tedious to revert. Group edits into one undo transaction when supported.

**Labeling textual rename as semantic rename.** Strings in comments, literals, or dynamic calls are not verified references. Communicate confidence levels accurately.

**Skipping post-refactoring re-analysis.** Edits may break parsing or type checking. Re-verify before reporting success.

## 24. Workflow for Building Refactoring in a DSL Editor

An implementation roadmap:

### Step 1: Specify DSL Semantics

Document scopes, bindings, overloading, imports, types, evaluation order, side effects, nullability, and control flow. Refactoring relies directly on these rules.

### Step 2: Build the Analysis Foundation

Ensure the parser emits ASTs with source ranges, the symbol resolver links declarations to references, and the type checker and dependency index provide supporting metadata.

### Step 3: Pick the First Operation

Rename is usually the best starting point once symbol resolution is solid, followed by Extract Variable, Inline, and Move.

### Step 4: Define Preconditions and Postconditions

Document applicability rules, potential conflicts, and preserved invariants for each operation.

### Step 5: Build UI-Independent Edit Plans

Keep the refactoring engine pure: take models and return edit plans, letting the editor handle preview, confirmation, and application. This keeps the engine testable.

### Step 6: Handle Multi-File and Document Versions

Emit workspace edits, verify URIs and versions, handle read-only files, and respect client capabilities.

### Step 7: Preserve Trivia and Formatting

Keep comments, literals, and local formatting intact; reformat only newly touched regions unless full formatting is requested.

### Step 8: Re-Verify Post-Edit Semantics

Re-parse, re-resolve symbols, type-check, and assert invariants; add runtime behavior tests for evaluation-sensitive rewrites.

### Step 9: Provide Previews, Undo, and Diagnostics

Let users see impacted files, conflict reasons, and one-step rollback.

### Step 10: Expand Only as Provability Allows

Expose transformations only when the engine holds sufficient proof. Otherwise explain limits or fall back to guided manual code actions.

## 25. Conclusion

Refactoring in a DSL editor transforms code structure using syntactic and semantic awareness to preserve specified program behavior. Common operations include Rename, Extract Variable, Extract Function, Inline, Move Declaration, Change Signature, and Organize Imports, while business-domain DSLs may add Extract Query, Extract Workflow Step, Extract Constraint, or Convert Literal to Enum.

A reliable refactoring engine depends on ASTs or CSTs with source ranges, symbol tables, type information, dependency indexes, and structured edit plans. Before emitting workspace edits, it must check preconditions, collisions, evaluation order, side effects, control flow, nullability, and dynamic references. Previews, version checks, unified undo, and post-edit re-analysis protect the workspace throughout execution.

Start with operations backed by strong symbol and reference resolution, expanding only as semantic guarantees mature. Treated as verifiable, precondition-driven transformations, refactoring empowers DSL authors to refine program structure cleanly while safeguarding business meaning.
