# Cross-Node Invariants

## 1. Concept of cross-node invariants

In a DSL (*Domain-Specific Language*), after the lexer and parser process source text, the system usually constructs an Abstract Syntax Tree (*AST*) or an object model. Each element in that structure is represented by a **node**; containment, reference, or dependency relationships between elements are represented by edges, links, or references.

A **cross-node invariant** is a semantic condition that must hold when considering two or more nodes simultaneously, or a group of related nodes. This condition cannot be verified by inspecting any single node in isolation.

Example in an expression DSL:

~~~text
let taxRate: Decimal = 0.08
let subtotal: Money = order.subtotal
let tax: Money = subtotal * taxRate
let total: Money = subtotal + tax
~~~

A variable declaration node may look valid on its own: the variable name follows lexical rules, the data type is valid, and the initializer expression is syntactically well-formed. Yet when validating the whole model, the system must also confirm:

- Every use of a variable references exactly one visible declaration.
- The assigned expression's type is compatible with the target variable's type.
- The monetary addition expression has compatible operands.
- No declaration introduces a naming conflict within the same scope.
- If required by the DSL, any variable used is initialized before being read.

These conditions tie multiple nodes together: declaration nodes with usage nodes, expression nodes with operand nodes, or multiple declarations within the same scope.

Cross-node invariants commonly arise in semantic checking, model validation, type checking, symbol resolution, graph analysis, and data-flow analysis. They ensure a DSL document is not only structurally sound, but also consistent across all related regions.

## 2. Why per-node checking is not enough

A single node provides only partial information. For instance, an identifier reference node might hold the name `customer` and a source location. From that node alone, the system cannot conclude whether the name is declared, in the current scope, or of an appropriate type.

Similarly, a transition node might contain the target state name `Approved`. Only by comparing it against the set of states declared in the same state machine can the semantic analyzer know whether that target exists and belongs to the right state machine.

| Local check | Cross-node check |
|---|---|
| Does the identifier name follow lexical rules? | Does the identifier resolve to exactly one symbol in scope? |
| Does the literal have type `Decimal`? | Is the literal compatible with the receiving attribute's type? |
| Does the transition node have `source` and `target` fields? | Do `source` and `target` belong to the same state machine? |
| Does a rule have a `Boolean` condition? | Do rules have consistent priority ordering and mutual exclusion? |
| Does a declaration node have a non-empty name? | Is there another declaration with the same name in a duplicate-forbidding scope? |
| Does a workflow node list successors? | Does the workflow graph have terminal states and no forbidden cycles? |

Local checks remain necessary and are usually performed first. However, many semantic rules can only be evaluated once relationships among nodes are constructed.

## 3. Nodes and relationships in an AST or model

### 3.1. Nodes

A node represents a language construct, such as:

- Variable declarations.
- Literal expressions.
- Property access expressions.
- Function calls.
- Rules or workflows.
- States and transitions.
- Type or namespace declarations.

A node typically contains a node kind, attributes, child nodes, a source span, and semantic metadata attached during analysis passes.

### 3.2. Types of relationships

Cross-node invariants can rely on several kinds of relationships:

1. **Parent-child:** a block contains statements; a binary expression contains two operands.
2. **Reference:** an identifier refers to a declaration or another element.
3. **Dependency:** one workflow step depends on another step.
4. **Control-flow:** one statement can transfer execution to subsequent statements.
5. **Data-flow:** a value produced at one node is read at another node.
6. **Containment:** an element belongs to exactly one container or model root.
7. **Association:** two domain elements link to one another, such as `Order` and `Customer`.

Each relationship type must be clearly identified because each has distinct traversal and validation rules.

### 3.3. Trees and graphs

An AST typically forms a tree for syntactic structure. However, references between nodes can form a graph with cycles. For example, two type declarations can reference each other, or two workflow steps can form a loop.

A semantic model is therefore often viewed as a graph:

~~~text
Declaration(customer)
       ^
       |
IdentifierUse(customer) ----> Property(tier)
                                  |
                                  v
                             Comparison(==)
                                  |
                                  v
                              RuleCondition
~~~

The syntax tree indicates where a node appears in source; the reference graph indicates which elements it relates to semantically. Many cross-node invariants are checked over the graph constructed by the semantic analyzer from the AST.

## 4. Classifying cross-node invariants

### 4.1. Name and symbol resolution invariants

Nodes using names must refer to valid declarations.

Example:

~~~text
let customerId: String = "C-100"

rule "check-customer" {
    when customerId != ""
    then allow()
}
~~~

The identifier node inside the condition must resolve to the `customerId` declaration node if scope permits access.

Common conditions:

- Every reference must resolve.
- References must resolve to the right symbol kind.
- No duplicate declarations with the same name in a forbidden scope.
- References must not point to unexported or unimported symbols.
- References must not access variables earlier than allowed if the DSL enforces initialization order.
- Aliases must point to existing modules or symbols.

### 4.2. Cross-node type invariants

Nodes connected through operations, assignments, or function calls must have compatible types.

Example:

~~~text
let quantity: Integer = 3
let unitPrice: Money = product.price
let lineTotal: Money = unitPrice * quantity
~~~

The semantic analyzer must check:
- `quantity`'s type is allowed to multiply with `Money`.
- The multiplication yields `Money`.
- The result type is compatible with `lineTotal`'s type.
- If generics or overloads exist, the call node binds to the exact function signature.

This links operator nodes, operand nodes, declaration nodes, and receiving nodes.

### 4.3. Uniqueness invariants

A set of nodes may be required to carry unique identifiers within a scope.

Example:

~~~text
workflow "payment" {
    step "validate" { ... }
    step "charge" { ... }
    step "notify" { ... }
}
~~~

If step IDs must be unique within a workflow, the validator must collect all step nodes and compare their IDs. Checking each step alone cannot detect two steps sharing the same name.

The uniqueness scope must be specified: whole document, module, workflow, block, namespace, or business aggregate.

### 4.4. Reference and ownership invariants

Links must point to existing nodes of the right kind.

For example, a transition in a state machine:

~~~text
state Draft
state Approved
transition Draft -> Approved
~~~

Both endpoints of the transition must reference states inside the same state machine. A state name might exist in another module, yet not be permitted inside this state machine.

### 4.5. Multi-node structural invariants

A group of nodes may have to satisfy count or combination constraints.

Examples:
- A workflow must have exactly one start node.
- A transaction block must have a commit or rollback path per policy.
- A rule group must have at least one enabled rule.
- A class declaration must not contain two members with the same signature.
- A switch node must include a default branch if the DSL mandates exhaustive handling.

### 4.6. Ordering and dependency invariants

Some nodes are valid only when other nodes appear or execute beforehand.

Example:

~~~text
step reserveInventory
step capturePayment dependsOn reserveInventory
step shipOrder dependsOn capturePayment
~~~

The validator must confirm that dependency targets exist, do not self-depend, and satisfy ordering rules. If the workflow forbids cycles, the dependency graph must be a DAG (*Directed Acyclic Graph*).

### 4.7. Control-flow and data-flow invariants

Nodes can be linked via a control-flow graph or data-flow graph.

For example, a variable may only be read after being assigned along every path reaching the read point. This rule requires analyzing multiple nodes and multiple paths; it cannot be verified from the declaration node or usage node alone.

### 4.8. State and lifecycle invariants

In process-oriented DSLs, an action node may appear or run only when related state nodes satisfy preconditions.

Examples:
- A `ship` action can run only after payment has been captured.
- A terminal state has no outgoing transitions.
- An event must not be processed twice within the same transaction if the DSL mandates exactly-once semantics.
- A compensation node must correspond to a compensatable action.

## 5. Example: variable declaration and usage

Consider the DSL snippet:

~~~text
let subtotal: Money = order.subtotal
let taxRate: Decimal = 0.08
let tax: Money = subtotal * taxRate
let total: Money = subtotal + tax
~~~

### 5.1. Related nodes

This can be represented simply as:

~~~text
VariableDeclaration(subtotal)
  └── PropertyAccess(order, subtotal)

VariableDeclaration(taxRate)
  └── DecimalLiteral(0.08)

VariableDeclaration(tax)
  └── Multiply
      ├── IdentifierUse(subtotal)
      └── IdentifierUse(taxRate)

VariableDeclaration(total)
  └── Add
      ├── IdentifierUse(subtotal)
      └── IdentifierUse(tax)
~~~

### 5.2. Invariants to verify

**Reference resolution:** each `IdentifierUse` must point to a valid declaration.

**Type compatibility:** multiplying `Money` by `Decimal` must be supported and return `Money`; addition must accept two compatible `Money` operands.

**Uniqueness:** the names `subtotal`, `taxRate`, `tax`, and `total` must be distinct within scope if the DSL forbids duplicate declarations.

**Initialization:** `subtotal` and `taxRate` must be initialized before being read if the DSL follows sequential rules.

**Scope:** declarations must reside in scopes visible to the usage nodes.

### 5.3. Error examples

~~~text
let subtotal: Money = order.subtotal
let tax: Money = subtotal * taxRate
~~~

If there is no `taxRate` declaration and no context binding, `IdentifierUse(taxRate)` fails to resolve. Diagnostics should attach to the usage site and indicate that no matching declaration was found.

Another case:

~~~text
let taxRate: String = "0.08"
let tax: Money = subtotal * taxRate
~~~

Each declaration on its own may appear valid, yet the `Multiply` node has two operands incompatible under the type system. This is a violated cross-node type invariant.

## 6. Example: cross-node invariants in a state machine

A state machine might be described as:

~~~text
stateMachine "OrderLifecycle" {
    state Draft
    state Confirmed
    state Shipped
    state Cancelled

    initial Draft

    transition Draft -> Confirmed
    transition Confirmed -> Shipped
    transition Draft -> Cancelled
}
~~~

The semantic checker can enforce these invariants:

- Every transition's `source` and `target` exist.
- `source` and `target` belong to the same state machine.
- There is only one initial state if uniqueness is required.
- The initial state belongs to the declared state set.
- No two states share the same ID.
- No duplicate transitions exist under the DSL's definition.
- Terminal states have no outgoing transitions if the rule requires it.
- All states are reachable from the initial state if the DSL forbids dead states.

### 6.1. Checking references

The set of states is:

~~~text
S = {Draft, Confirmed, Shipped, Cancelled}
~~~

Each transition is a directed pair:

~~~text
T = {
    (Draft, Confirmed),
    (Confirmed, Shipped),
    (Draft, Cancelled)
}
~~~

Valid endpoint condition:

~~~text
For every (source, target) in T:
    source belongs to S
    target belongs to S
~~~

If a transition `Confirmed -> Archived` exists while `Archived` is not in `S`, the validator emits an unresolved target error.

### 6.2. Checking reachability

Starting from the initial state `Draft`, outgoing edges can be traversed to locate reachable states.

In the graph above:
- `Draft` is reachable from the start.
- `Confirmed` is reachable from `Draft`.
- `Cancelled` is reachable from `Draft`.
- `Shipped` is reachable via `Confirmed`.

If an `Archived` state is declared without any path reaching it, it is an unreachable state. Depending on the DSL, this may be an error or a warning.

### 6.3. Checking cycles

Not every cycle is wrong. Workflows may have retry loops or waiting states. Invariants must precisely specify which cycles are prohibited.

For instance, if a state machine allows only a DAG, topological sort or DFS can detect cycles. If loops are permitted within limits, the validator must check retry metadata or exit conditions.

## 7. Example: invariants among workflow nodes

Consider the workflow:

~~~text
workflow "fulfillment" {
    step validateOrder
    step reserveStock dependsOn validateOrder
    step capturePayment dependsOn reserveStock
    step shipOrder dependsOn capturePayment
    step notifyCustomer dependsOn shipOrder
}
~~~

The step nodes form a dependency graph.

Invariants may include:

1. Every dependency points to an existing step.
2. No step depends directly on itself.
3. No dependency cycles exist if the DSL requires a finite execution order.
4. Each step ID is unique within the workflow.
5. Required steps carry the appropriate configuration kind.
6. `shipOrder` can execute only after `capturePayment` succeeds.
7. If a terminal step exists, no mandatory dependencies follow it.

### 7.1. Dependency graph

~~~text
validateOrder
      |
      v
 reserveStock
      |
      v
capturePayment
      |
      v
  shipOrder
      |
      v
notifyCustomer
~~~

A validator can build an adjacency list:

~~~text
validateOrder   -> reserveStock
reserveStock    -> capturePayment
capturePayment  -> shipOrder
shipOrder       -> notifyCustomer
notifyCustomer  -> []
~~~

If `validateOrder dependsOn notifyCustomer` is added, the graph forms a cycle. Topological sort fails to order all nodes, and the validator can emit a diagnostic pinpointing the dependency cycle.

### 7.2. Checking dependency targets

If a step declares a dependency on a non-existent name, the error must attach to the reference inside the dependency node. If the name exists in another workflow, the validator must still enforce scope rules; never assume a reference is valid merely because the name was found elsewhere.

## 8. Building a symbol graph for cross-node checks

### 8.1. Symbol table and symbol graph

The semantic analyzer typically builds a symbol table mapping names to symbols. When multiple scopes, namespaces, and references exist, it can construct a symbol graph containing:

- Declaration nodes.
- Usage nodes.
- Scope or module nodes.
- Edges from references to declarations.
- Containment edges between nested scopes.
- Import/export edges between modules.

Example:

~~~text
Module A
  └── Scope A
       ├── Declaration customerId
       └── Rule check
            └── IdentifierUse customerId
                    |
                    +---- references ----> Declaration customerId
~~~

### 8.2. Resolution workflow

A typical workflow includes:

1. Create scopes for modules, blocks, functions, or rules.
2. Collect valid declarations.
3. Determine parent scopes and import relationships.
4. Traverse name-using nodes.
5. Look up symbols according to scope precedence rules.
6. Attach reference edges to the selected symbols.
7. Emit errors when symbols are missing or ambiguous.
8. Verify symbol kinds and access permissions.

If the language supports forward references, declaration collection must be separated from reference resolution. If declaration-before-use is enforced, the semantic checker must factor in position and order.

### 8.3. Shadowing and ambiguity

Suppose:

~~~text
let status = "GLOBAL"

rule "check" {
    let status = order.status
    return status
}
~~~

The `status` usage inside the rule resolves to the local declaration, shadowing the global declaration. This is shadowing.

If two imports introduce the same name without disambiguation by namespace or alias, a reference may become ambiguous. The validator must report ambiguity rather than arbitrarily picking one symbol.

## 9. Checking uniqueness across node sets

### 9.1. Uniqueness within a scope

Given a scope `S` containing declaration set `D`, the unique-name condition can be expressed as:

~~~text
For all distinct d1, d2 in D:
    normalize(d1.name) != normalize(d2.name)
~~~

The `normalize` function must follow the DSL's case-sensitivity and Unicode normalization policies.

### 9.2. Uniqueness by signature

With function overloading, matching names alone are not necessarily errors. Two functions can share a name while differing in parameter types or counts.

Example:

~~~text
function format(value: Date): String
function format(value: Money): String
~~~

If the DSL permits overloading by parameter types, the validator must check uniqueness by signature rather than by name alone.

### 9.3. Uniqueness by composite key

In a data model, a group of attributes can form a unique key:

~~~text
Customer {
    countryCode
    localId
}
~~~

The uniqueness condition applies to the pair `(countryCode, localId)`, not each attribute individually. The validator must collect nodes belonging to the same set and compare composite keys.

### 9.4. Checking efficiency

For large node sets, using a hash map keyed by normalized name allows checking uniqueness in linear average time `O(n)`. Pairwise comparison takes `O(n²)` and suits only tiny sets or rules requiring complex pairwise comparisons.

## 10. Cross-node type checking

### 10.1. Node types and expression types

The type checker assigns or infers a type for each node. Type invariants require nodes linked by operators, assignments, arguments, or returns to obey type rules.

Example:

~~~text
let age: Integer = 20
let message: String = "Age: " + age
~~~

If the DSL does not implicitly convert `Integer` to `String` during concatenation, the addition expression violates a type rule. Validation must inspect both the operator node and both operand nodes.

### 10.2. Assignment compatibility

For an assignment:

~~~text
target = expression
~~~

determine:
- Target type.
- Expression type.
- Whether subtyping or widening conversions are permitted.
- Whether implicit conversion exists.
- Whether `null` assignment is permitted.
- Whether the result type is constrained by generics or refinement types.

A type compatibility predicate can be modeled as:

~~~text
isAssignable(sourceType, targetType)
~~~

The semantic checker accepts the assignment only if this predicate returns `true` under the type system's rules.

### 10.3. Function calls and overload resolution

A function call links a call node to a specific declaration. Validation must ensure:

- The function exists and is accessible.
- Argument count is valid.
- Each argument type is compatible with its parameter.
- Generic type parameters are inferred consistently.
- Exactly one best overload matches, or clear selection rules apply.
- The return type is compatible with how the result is used.

### 10.4. Generic constraints

With generics:

~~~text
function max<T extends Comparable<T>>(a: T, b: T): T
~~~

argument nodes must have compatible types satisfying `T`'s constraint. If one argument is `Integer` and the other is `Date`, the call is valid only if the type system defines a common type satisfying `Comparable`.

## 11. Declaration order and initialization invariants

Some DSLs require names to be declared before use; others allow forward references.

Example:

~~~text
let total = subtotal + tax
let subtotal = 100
let tax = 8
~~~

If the DSL enforces declaration-before-use, the uses of `subtotal` and `tax` violate the rule because their declarations follow afterward. If the DSL supports forward references, the specification must still define how initialization cycles are handled.

### 11.1. Definite assignment

In languages with mutable variables:

~~~text
let result: Integer
if condition then
    result = 10
end
print(result)
~~~

If `condition` is false, `result` is unassigned when `print` executes. Definite-assignment analysis verifies on the control-flow graph that every path reaching a read point has assigned the variable.

### 11.2. Data-flow equations

Two sets can be maintained:
- `IN[n]`: variables definitely assigned before node `n`.
- `OUT[n]`: variables definitely assigned after node `n`.

For an assignment node for `x`:
- `OUT[n] = IN[n] ∪ {x}`

For a join node with multiple predecessors, the definitely-assigned set is typically the intersection of predecessor `OUT` sets:
- `IN[n] = intersection(OUT[p])` across all predecessors `p`.

The algorithm iterates until sets stabilize (*fixed point*). This is a classic cross-node invariant requiring whole-graph analysis.

### 11.3. Unreachable code

If a statement node cannot be reached from the entry node, it may be unreachable. This is typically a warning, though a DSL can make certain unreachable constructs errors—for example, a workflow step that can never be triggered.

## 12. Invariants on control-flow graphs

### 12.1. What is a control-flow graph?

A control-flow graph (*CFG*) represents execution points and possible transitions between them.

- Nodes represent basic blocks or statements.
- Edges represent possible control transfers from one node to another.
- The entry node is the starting point.
- The exit node is the termination point.

Example:

~~~text
          [entry]
             |
        [check amount]
          /       \
       true       false
        |           |
   [approve]     [reject]
        \           /
          [exit]
~~~

### 12.2. Common invariants

- Every executable node must have appropriate successor kinds.
- Every edge must connect nodes within the same graph.
- Every reachable node must have a path to exit if the DSL prohibits infinite loops.
- `return` nodes have no normal fall-through successors.
- `break`/`continue` may only be used inside valid loops.
- Every path reaching a variable read must guarantee definite assignment.
- Every path reaching a sensitive operation must satisfy its preconditions.

### 12.3. Dominance and post-dominance

Node `A` *dominates* node `B` if every path from `entry` to `B` passes through `A`. For example, checking for `null` before accessing a property may require the null-check node to dominate the property-access node.

Node `P` *post-dominates* node `B` if every path from `B` to `exit` passes through `P`. This concept helps verify that cleanup or `finally`-like operations always execute.

Dominance relationships verify safety invariants that local checking alone cannot establish.

## 13. Invariants on dependency graphs

### 13.1. Dependency graph

A dependency graph describes which nodes require which other nodes to finish or exist first.

Build DSL example:

~~~text
task compile dependsOn generateSources
task test dependsOn compile
task package dependsOn test
~~~

Common invariants:

- Dependency targets exist.
- No self-dependencies.
- No cycles if the graph must admit a topological ordering.
- Dependency nodes belong to the right project or module.
- Referenced tasks must be enabled or exported.
- Dependencies do not introduce resource conflicts if governed by DSL rules.

### 13.2. Topological sort

If a dependency graph must be acyclic, Kahn's algorithm or DFS can compute a topological sort.

Kahn's algorithm:
1. Compute the indegree of each node.
2. Enqueue nodes with indegree 0.
3. Dequeue a node and append it to the result.
4. Decrement the indegrees of its successors.
5. Enqueue any successor whose indegree becomes 0.
6. If the result contains fewer nodes than the graph, the graph has a cycle.

The algorithm has complexity `O(V + E)`, where `V` is the number of nodes and `E` is the number of edges.

### 13.3. Cycles and diagnostics

When a cycle is detected, the diagnostic should display a relevant closed path rather than merely saying "dependency cycle". Example:

~~~text
compile -> test -> package -> compile
~~~

This information helps authors identify which dependencies to fix.

Not every cycle is an error. Workflows with retry loops or state machines with loops can be valid. Invariants must be tied to the graph kind and DSL rules.

## 14. Containment and ownership invariants

A model may require every child node to belong to exactly one parent or aggregate.

Examples:
- Every `OrderLine` belongs to exactly one `Order`.
- Every `WorkflowStep` belongs to exactly one `Workflow`.
- Every local variable belongs to one scope.
- An AST node must not appear under two parents if the structure requires a pure tree.

Invariants may include:
- A node's parent exists.
- Children belong to the parent's permitted child types.
- No node containment cycles exist.
- A node is not attached to two exclusive-ownership containers.
- References are not confused with containment.

Containment must be kept distinct from references. A state can be referenced by many transitions without being owned by multiple transitions.

## 15. Cross-node invariants in type hierarchies

For DSLs supporting classes, records, or custom data types, inheritance relationships create invariants across multiple type nodes.

Example:

~~~text
type Animal
type Dog extends Animal
type Cat extends Animal
~~~

Conditions may include:
- The supertype exists.
- No inheritance cycles exist if forbidden by the DSL.
- A type does not inherit from itself.
- Overrides have compatible signatures and visibility.
- Interfaces are completely implemented.
- Members do not violate conflict rules.
- Generic bounds are satisfied.

### 15.1. Checking inheritance cycles

If `A` extends `B`, `B` extends `C`, and `C` extends `A`, the inheritance graph contains a cycle. A standard hierarchy requires a DAG, because otherwise no type sits cleanly above another in the inheritance relation.

Three-state DFS:
- `WHITE`: unvisited.
- `GRAY`: currently on the recursion stack.
- `BLACK`: completely processed.

Visiting a `GRAY` node reveals a cycle. Retain the parent chain to display the cycle path in the diagnostic.

### 15.2. Override consistency

When a subtype method overrides a supertype method, the validator must compare the two declarations:
- Name and signature.
- Parameter types.
- Return type according to allowed covariance/contravariance.
- Visibility.
- Modifiers such as `final`, `abstract`, or `static`.
- Contract preconditions/postconditions if supported by the DSL.

This is a cross-node check because it compares members across two distinct types.

## 16. Invariants in data DSLs and domain models

Not every DSL describes executable code. A DSL may describe schemas, business workflows, or configurations. Cross-node invariants then typically check relationships across entities.

Order model example:

~~~text
customer C100
product P01 price 100
order O500 customer C100 {
    line product P01 quantity 2
}
~~~

Invariants:
- `Order.customer` references an existing `Customer`.
- Each `OrderLine.product` references an existing `Product`.
- Each product ID is unique within the catalog.
- Quantity is positive.
- Order total equals the sum of line totals under currency rules.
- No line references a disabled product if domain rules forbid it.

A cross-node constraint can link `Order`, `Customer`, `Product`, `OrderLine`, and their attributes. The validator should have a context holding the model root or necessary repositories for lookup.

### 16.1. Referential integrity

For every reference `r` from source node `s` to target node `t`:
- `t` must exist.
- `t` must belong to the set of referencable objects.
- `t`'s type must be compatible with the reference kind.
- Access rights or visibility must be satisfied.
- If the reference has cardinality, target counts must fall within bounds.

### 16.2. Cross-document invariants

A project may consist of multiple DSL files. Invariants can cross file boundaries:
- Imports must point to modules present in the project.
- Exported symbols must have unique names within their namespace.
- Files must use compatible DSL versions.
- An environment configuration must supply all required keys referenced by rules.

Validation scope must be defined as file, module, project, or workspace. You cannot conclude a reference is missing if related modules have not yet been loaded.

## 17. Structuring a semantic checker

### 17.1. Separating phases

A semantic checker can be divided into phases:

~~~text
AST / Model
    |
    v
1. Collect declarations
    |
    v
2. Build scopes and symbol graph
    |
    v
3. Resolve references
    |
    v
4. Infer and check types
    |
    v
5. Build control/dependency graphs
    |
    v
6. Check cross-node invariants
    |
    v
Diagnostics + semantic metadata
~~~

Phase separation makes invariant dependencies explicit. For instance, type compatibility needs reference resolution finished beforehand. Cycle detection needs graphs already built.

### 17.2. Validation context

A checker usually needs a shared context:

~~~text
ValidationContext {
    modelRoot
    scopeGraph
    symbolTable
    resolvedReferences
    typeEnvironment
    controlFlowGraphs
    dependencyGraphs
    diagnostics
}
~~~

The context does not have to be a single monolithic object in implementation. It is a conceptual model of the data phases share.

### 17.3. Invariant registry

Individual checkers can be defined cleanly:

~~~java
interface InvariantChecker {
    String id();
    boolean supports(ModelNode node);
    void check(ModelNode node, ValidationContext context);
}
~~~

A checker can take one node as its entry point yet inspect related nodes via the context. For instance, a uniqueness checker can be invoked on a scope node and examine all declarations inside it.

### 17.4. Do not jam every rule into one loop

If a single AST traversal resolves symbols, checks types, detects cycles, and checks workflow state all at once, dependency ordering becomes opaque. Splitting phases by relationship type makes logic easier to reason about, test, and maintain.

For small DSLs, phases can execute in one traversal if ordering and state are cleanly managed. The goal is clear, verifiable responsibilities—not creating excessive modules arbitrarily.

## 18. Algorithms for checking common invariants

### 18.1. Duplicate detection

To detect duplicate names within a scope:

~~~text
seen = map from normalized name to first declaration

for declaration in scope.declarations:
    key = normalize(declaration.name)

    if key exists in seen:
        report duplicate with both source locations
    else:
        seen[key] = declaration
~~~

Using a hash map achieves `O(n)` average time for `n` declarations. If near-match suggestions are desired, run that as a separate step to avoid slowing down the primary check path.

### 18.2. Reference resolution

~~~text
for reference in allReferences:
    candidates = lookup(reference.name, reference.scope)

    if candidates is empty:
        report unresolved reference
    else if candidates has more than one best match:
        report ambiguous reference
    else:
        bind reference to candidates[0]
~~~

Lookup must follow the scope, namespace, import, and visibility order defined by the DSL.

### 18.3. Cycle detection

DFS can detect cycles in directed graphs. Maintain a recursion stack or predecessor map to reconstruct the cycle path.

For large dependency graphs, Tarjan's or Kosaraju's algorithm can identify strongly connected components. A component with multiple nodes or a self-loop indicates a cycle.

### 18.4. Reachability

BFS or DFS from an initial/entry node finds the reachable node set. Compare against all nodes:
- Unreachable nodes may be dead states or dead code.
- Reachable nodes lacking a path to exit may represent non-terminating paths.
- Unreachable exit nodes may indicate misconfiguration.

Interpretation depends on DSL semantics; a validator should not treat every unreachable node as an error if documents can act as libraries containing unused constructs.

### 18.5. Fixed-point analysis

Some data-flow invariants require iterating until no more changes occur. For example, definite-assignment or live-variable analysis maintains `IN`/`OUT` sets per node.

With finite graphs and monotonic transfer functions over finite lattices, iteration converges. Implementations can use a worklist to reprocess only nodes whose predecessors changed.

## 19. Diagnostics for cross-node errors

A cross-node error typically involves multiple locations. Diagnostics should point to both the current node and related nodes.

Duplicate declaration example:

~~~text
rules.dsl:12:5: error SEM-DUPLICATE-001
Duplicate declaration 'status'.
Previous declaration is at rules.dsl:4:5.
~~~

Invalid reference example:

~~~text
workflow.dsl:18:24: error SEM-REFERENCE-002
Unknown workflow step 'sendReceipt'.
No step with this identifier exists in workflow 'checkout'.
~~~

Cycle example:

~~~text
build.dsl:8:1: error SEM-DEPENDENCY-003
Dependency cycle detected:
compile -> test -> package -> compile
~~~

A good diagnostic should include:
- Stable error code.
- Severity.
- Source range of the offending node.
- Related locations of participating nodes.
- Name of the violated invariant.
- Description of the checked scope.
- Fix suggestions if determinable.
- Structured data for editors or IDEs.

Avoid generic messages like "model invalid". Users need to know which nodes caused the violation.

## 20. Incremental semantic checking

In an editor, a small edit can invalidate several invariants. Renaming a declaration can affect dozens of references; deleting a state can turn multiple transitions into dangling references.

An incremental checker must track dependencies among:
- Source nodes.
- Referenced symbols.
- Scopes and namespaces.
- Expression types.
- Related graph nodes.
- Previous validation results.

When a node changes:
1. Identify nodes and invariants dependent on it.
2. Invalidate corresponding cached results.
3. Re-resolve references if names or scopes changed.
4. Recompute affected types and graphs.
5. Re-run relevant invariants.
6. Update diagnostics, clearing fixed errors.

Some global invariants—such as project-wide uniqueness or dependency graph cycles—may require broader recomputation. Indexes and dependency tracking help minimize work, though correctness must take precedence over premature optimization.

## 21. Cross-node invariants and refactoring

Refactorings such as rename, move declaration, or extract block alter multiple nodes simultaneously.

Example of renaming a symbol:
- Rename the declaration node.
- Update every reference node pointing to that declaration.
- Update import aliases if needed.
- Ensure other names in scope are not mistakenly replaced.
- Re-check uniqueness invariants.

The semantic model identifies exact nodes referencing the same symbol. Naive text search-and-replace is unsafe because it can alter comments, string literals, or unrelated identifiers spelled identically.

After refactoring, the semantic checker should verify that references still resolve and relevant invariants remain intact before committing changes.

## 22. Testing cross-node invariants

An invariant must be tested across node groups and relationships, not merely on single nodes in isolation.

### 22.1. Positive and negative cases

For uniqueness:
- Two declarations with different names in the same scope: valid.
- Two declarations with the same name in a duplicate-forbidding scope: error.
- Two declarations with the same name in independent scopes: per shadowing policy.

For transitions:
- `source` and `target` exist in the same state machine: valid.
- `target` does not exist: error.
- `target` exists in a different state machine: error if cross-machine references are disallowed.

### 22.2. Boundary cases

Test:
- Empty scope.
- Single declaration.
- Multiple declarations differing only in case.
- Names different before normalization yet identical afterward.
- Graph with no edges.
- Graph with a self-loop.
- Graph with a small cycle.
- Graph with multiple components.
- References across multiple import layers.

### 22.3. Graph fixtures

Store fixtures representing graphs and expected outcomes. Example of a cyclic dependency graph:

~~~text
A -> B
B -> C
C -> A
D -> E
~~~

Tests should verify that the checker detects cycle `A-B-C-A` without falsely flagging component `D-E` as cyclic.

### 22.4. Property-based testing

Random graphs can be generated to verify:
- Every edge points to an existing node once the graph is built.
- Topological sort succeeds if and only if the graph is a DAG.
- Adding an edge that closes a cycle triggers the cycle detector.
- Every resolved reference points to a symbol within valid visibility.
- Validation results are independent of node traversal order unless order is mandated by specification.

### 22.5. Regression tests

Every cross-node bug found in practice should become a fixture. Whenever scope resolution, the type system, or graph algorithms change, re-run those fixtures to prevent regressions.

## 23. Performance and limits on large graphs

A DSL model can contain thousands or millions of nodes. Semantic checking must be designed for realistic scale.

Principles:
- Use name and scope indexes for fast lookup.
- Cache node types when dependencies remain unchanged.
- Use adjacency lists for sparse graphs.
- Use worklists for data-flow fixed-point analysis.
- Re-check only impacted invariants when reliable dependency tracking exists.
- Enforce depth or node-count bounds when processing untrusted inputs.
- Avoid repeatedly scanning the whole graph per node when checks can be grouped by scope or component.
- Cap diagnostics and group duplicates.

Reference complexities:

| Check | Common algorithm | Typical complexity |
|---|---|---|
| Duplicate names | Scoped hash map | `O(n)` average |
| Reachability | BFS/DFS | `O(V + E)` |
| Cycle detection | DFS or SCC | `O(V + E)` |
| Topological sort | Kahn or DFS | `O(V + E)` |
| Reference lookup | Scope/name index | Depends on candidates; typically near `O(1)` average |
| Data-flow | Worklist fixed point | Depends on graph and convergence iterations |

These figures assume appropriate data structures and constant-time or indexed node/edge operations. Do not assume all checkers are linear if rules require pairwise comparison or complex constraint solving.

## 24. Process for designing and implementing cross-node invariants

You can follow this process:

1. **Identify node types:** list meaningful node kinds in the AST or model.
2. **Identify relationships:** containment, reference, dependency, control-flow, and data-flow.
3. **State invariants clearly:** specify context, applicable node sets, and required conditions.
4. **Classify scope:** node pair, scope, module, model root, project, or runtime graph.
5. **Identify prerequisites:** does the invariant require prior symbol resolution, type inference, or graph construction?
6. **Choose algorithms:** indexing, traversal, uniqueness check, reachability, cycle detection, or fixed-point analysis.
7. **Design diagnostics:** point to the offending node and related nodes.
8. **Integrate by phase:** run checkers once prerequisite data is ready.
9. **Support incremental updates:** track dependencies and invalidate stale results.
10. **Write tests:** positive, negative, boundary, graph fixtures, property-based, and regression tests.
11. **Measure performance:** benchmark on models of representative size and structure.

A well-specified invariant should answer: which nodes are checked, which relationships, within what scope, in which phase, where violations are reported, and whether downstream stages may continue.

## 25. Common mistakes

- **Checking only node-by-node:** misses duplicate declarations, unresolved references, or cross-node type mismatches.
- **Failing to define scope:** uniqueness or references may be applied globally instead of within the proper scope.
- **Confusing containment with reference:** a node referenced multiple times does not mean it has multiple owning parents.
- **Assuming every cycle is invalid:** workflow retries or state machines may legitimately require cycles.
- **Not building explicit graphs:** checkers end up scanning the AST repeatedly to rediscover relationships and easily miss edges.
- **Resolving references too early:** required modules or declarations might not be loaded yet.
- **Reporting errors without related locations:** users cannot tell which node conflicts with the current one.
- **Unnecessary full re-runs:** editors bog down when a small edit triggers whole-model validation.
- **Premature incremental optimization:** stale caches can cause checkers to miss newly introduced errors.
- **Neglecting edge-case graphs:** self-loops, multi-node cycles, and disconnected components are easily mishandled.

## 26. Conclusion

Cross-node invariants are semantic conditions that must hold when evaluating multiple nodes and their relationships in a DSL AST or model. They encompass symbol resolution, uniqueness, type compatibility, reference integrity, containment, dependency ordering, control flow, data flow, reachability, and state-based rules.

To check them effectively, the semantic analyzer must build scopes, symbol graphs, and related graphs, then run checkers in clear dependency order. Diagnostics must pinpoint both offending and related nodes, while test suites must cover valid cases, violations, graph cycles, and incremental updates. In doing so, a DSL ensures consistency across the entire model rather than validating individual components in isolation.
