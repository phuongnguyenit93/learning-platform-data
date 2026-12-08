# Reference Constraints

In a Domain-Specific Language (DSL), components rarely stand in isolation. A rule may reference entities, attributes, types, actions, or other rules; a workflow may invoke a sub-workflow; one model may link to another; a policy may use declarations imported from external modules. Name resolution identifies which object a reference points to, whereas **reference constraints** determine whether that reference is valid according to the DSL's structural and semantic rules.

For example, an order approval policy might be written as:

~~~text
policy OrderApproval {
    when order.customer.creditProfile.riskLevel == LOW
    then approveOrder(order);
}
~~~

For this program to be valid, `order` must be a declared variable or parameter; its type must have a `customer` attribute; `customer`'s type must have `creditProfile`; `riskLevel` must exist and have a type compatible with `LOW`; `approveOrder` must be an action callable in this context; and the passed argument must match the action's signature. If `creditProfile` is an optional reference, the DSL must also specify what happens when a credit profile does not yet exist.

Thus, reference checking goes beyond merely finding a name. It checks the relationship between the reference source and target, the kind of object permitted as a target, visibility scope, existence, link cardinality, uniqueness, integrity rules, and related domain conditions. These constraints are typically checked during semantic analysis after the parser builds the AST and the name resolver identifies referencable symbols.

## 1. What is a reference in a DSL?

A **reference** is a link from one element of a program or model to another element. Depending on the DSL, a reference can be represented as a textual name, structured path, ID, key, connection port, or object link in an internal model.

Examples of reference forms:

~~~text
// Variable and attribute reference
order.total

// Action reference
approveOrder(order)

// Policy reference
use policy StandardApproval;

// Type reference
let customer: Customer;

// Module reference
import Finance.Payment;

// Model element reference
connect StartNode.output -> ApproveNode.input;
~~~

A reference typically has two sides:

- **Reference source:** the place holding the link, such as the `customer` attribute of an order or the `approveOrder` call inside a rule.
- **Reference target:** the element the link points to, such as a `Customer` object, the `approveOrder` action, or `ApproveNode`.

In a data model, one can distinguish a **single reference** from a **multi-reference**. A `customer` attribute may point to exactly one customer; an `approvers` attribute may point to multiple approvers.

### References are not containment

**Containment** represents an ownership or parent–child structural relationship: one element resides inside another and typically shares a lifecycle dependent on its container. A **cross-reference** links two independent elements, which may reside in different branches or documents.

Example:

~~~text
entity Order {
    items: List<OrderItem>;
    customer: Customer;
}
~~~

`items` may be a containment relationship if `OrderItem` is owned by `Order`. `customer` is typically a cross-reference because `Customer` exists independently and can be referenced by many orders.

This distinction affects element deletion, model copying, serialization, lifecycle validation, and integrity. Never assume every attribute pointing to an object represents containment.

## 2. What is a reference constraint?

A reference constraint is a condition that a link must satisfy to be considered valid within the DSL model. A constraint may check:

- Whether the reference target exists.
- Whether the target has the required kind or type.
- Whether the target is within a scope accessible to the source.
- Whether a single reference has the required number of targets.
- Whether a reference list contains duplicate elements.
- Whether the target is in an appropriate state or lifecycle stage.
- Whether the link violates integrity, uniqueness, or bidirectional consistency rules.
- Whether the reference graph introduces a forbidden cycle.
- Whether an external reference can be loaded, validated, and trusted.

A reference can resolve successfully yet still violate a constraint. For instance, `approveOrder` exists and is visible, but accepts only an `Order` parameter; if the call passes a `Customer`, the name resolves yet the action reference is used with the wrong type.

### Distinguishing name resolution and reference validation

| Activity | Primary question | Example outcome |
|---|---|---|
| Name resolution | Which declaration does this name point to? | `approveOrder` binds to symbol `Action#42`. |
| Reference kind check | Is the target of the right kind? | Position expects an `Action`, but name points to an `Entity`. |
| Type check | Are source and target types compatible? | `Customer` cannot be passed to an `Order` parameter. |
| Integrity check | Does the link satisfy model rules? | An `Order` must have exactly one `Customer`. |
| Domain semantic check | Is the link valid in the business domain? | Cannot approve an order for a suspended customer. |

These steps may be implemented in a single pass or separate passes. Regardless of organization, maintaining clear conceptual boundaries ensures diagnostics accurately identify the kind of error.

## 3. Common categories of reference constraints

| Category | What is checked | Example |
|---|---|---|
| Existence | Target must exist. | A rule invokes a declared action. |
| Type/kind | Target must be the right kind or type. | Output port connects only to a compatible input port. |
| Scope/visibility | Source must be allowed to see and access target. | A module cannot use a `private` declaration from another module. |
| Cardinality | Link count falls within bounds. | Each `Order` has exactly one `Customer`. |
| Uniqueness | Links or keys are not duplicated per rules. | A node must not have two edges with the same identifier. |
| Referential integrity | Target remains valid in the model or data store. | Prevent references to deleted entities. |
| Lifecycle | Target is in a referencable state. | Only use published workflow versions. |
| Bidirectional consistency | Both ends of a relation reflect the same link. | `order.customer` matches `customer.orders`. |
| Acyclicity | Reference graph contains no forbidden cycles. | Type inheritance must not form cycles. |
| Domain constraint | Relationship satisfies business rules. | Approver must belong to an authorized organizational unit. |

Not every DSL needs all categories. An expression-evaluation DSL may primarily need existence, scope, and type checks. A data-modeling or workflow DSL may require cardinality, lifecycle, integrity, and graph constraints.

## 4. Target existence constraints

A reference must usually point to an element that has been declared or can be loaded from a valid source.

Example:

~~~text
workflow ProcessOrder {
    call ValidateOrder;
    call ReserveInventory;
    call CreateShipment;
}
~~~

If `CreateShipment` has not been declared, that reference is invalid. The compiler can emit a diagnostic at `CreateShipment` and suggest similarly named workflows.

### Undeclared vs. forward references

A DSL may permit referencing declarations that appear later in the file:

~~~text
workflow Main {
    call ValidateOrder;
}

workflow ValidateOrder {
    check order.isValid;
}
~~~

This is a forward reference. It is not a missing declaration if the compiler collects module-wide declarations before resolving references. The specification must define the scope of forward references: within the same block, same module, entire project, or only imported modules.

### Optional vs. required references

A field may be permitted to remain unset:

~~~text
entity Order {
    customer: Customer?;
}
~~~

The `?` illustrates an optional reference. If the field has no value, that can be valid. For a required field:

~~~text
entity Order {
    customer: Customer;
}
~~~

the model must ensure a valid target exists before being considered complete or before executing operations requiring a customer.

### Deferred references

Some DSLs allow references that are not immediately resolved because documents load incrementally, modules are not yet synced, or targets reside in external services. In such cases, the system must distinguish:

- Temporarily unresolved references because the source has not yet loaded.
- Non-existent references after lookup across the full scope completes.
- References rejected due to access permissions or untrusted sources.

Do not report an "unknown reference" error immediately while a dependent module is still unloaded if the DSL supports lazy loading. Conversely, do not treat an unverified reference as valid merely because it might exist later.

## 5. Target kind and type constraints

A reference may find a name yet point to a disallowed kind of object.

Example:

~~~text
entity Customer { ... }
action ApproveOrder(order: Order) { ... }

workflow ProcessOrder {
    call Customer;
}
~~~

If `call` requires an action or workflow but `Customer` is an entity, the checker must report a reference kind error. The fact that the name exists does not make that usage valid.

### Target type and source type

Suppose a relationship is defined as:

~~~text
entity Order {
    customer: Customer;
}
~~~

Any value assigned to `Order.customer` must be an object compatible with `Customer` under the DSL's type rules. If the DSL supports subtyping, a subtype may be accepted; if it has interfaces or traits, the target may have to fulfill the corresponding contract.

### Covariance and contravariance

In some type models, reference relationships to subtypes/supertypes depend on variance. For instance, a read-only list of `Customer` can accept a list of `PreferredCustomer` if `PreferredCustomer` is a subtype. However, a writable list accepting any `Customer` cannot safely be replaced by a list that accepts only `PreferredCustomer`.

A DSL does not need covariance or contravariance if it lacks generic or collection types. If it has them, reference variance and assignment/parameter checking rules must be clearly defined.

### Reference type may differ from runtime target type

A variable typed as `Customer` might point at runtime to an object whose actual type is `PreferredCustomer`. Static checks verify declared type compatibility; runtime checks can verify the concrete object type if the DSL supports dynamic dispatch or dynamic data.

## 6. Scope and accessibility constraints

A target that exists and has the right type may still be inaccessible from the current source.

### Lexical scope

A local variable can only be referenced within its valid scope. Example:

~~~text
workflow Process {
    if order.isPaid {
        let receipt = createReceipt(order);
        sendReceipt(receipt);
    }

    archive(receipt); // out of scope for receipt
}
~~~

If `receipt` exists only inside the `if` block, referencing it outside is invalid. This is a scope error, even if another `receipt` declaration exists elsewhere in the document.

### Visibility

A module can declare members as `public`, `internal`, or `private`:

~~~text
module Finance {
    public entity Invoice { ... }
    private action RecalculateLedger { ... }
}

module Billing {
    import Finance;
    use Finance.Invoice;
    use Finance.RecalculateLedger; // disallowed if private
}
~~~

Visibility constraints enforce access rights by module, package, namespace, or role. Diagnostics should point to the reference and may identify the target declaration along with its visibility level.

### Namespaces and qualified references

When multiple modules define identical names, qualified names identify the intended target:

~~~text
Finance.Invoice
Sales.Invoice
~~~

The compiler must check each path segment: the root namespace exists, child members are exported, the final type matches, and no conflicting aliases exist.

### Imports and dependencies

A cross-module reference is valid only if the target module is imported or lies within an allowed dependency graph. Never allow a module to access every declaration on the classpath or repository merely because they share a name.

## 7. Link cardinality constraints

Cardinality specifies how many targets a reference or relationship can have. This is a vital constraint in DSLs modeling data, workflows, and entity relationships.

Common notations:

| Notation | Meaning | Example |
|---|---|---|
| `0..1` | Zero or at most one target. | An order might not yet have an assigned courier. |
| `1` or `1..1` | Exactly one target required. | Every invoice belongs to one customer. |
| `0..*` | No upper bound. | A customer can have many orders. |
| `1..*` | At least one target. | A workflow must have at least one step. |
| `2..5` | Between two and five targets. | A request requires two to five approvers. |

Example:

~~~text
entity Customer {
    orders: Order[0..*];
}

entity Order {
    customer: Customer[1];
}
~~~

Every `Order` must reference exactly one `Customer`; a `Customer` may be referenced by many `Order`s.

### Static vs. dynamic cardinality checks

If links are declared statically in the model, the compiler can count and verify them immediately. If links are constructed at runtime, cardinality may need to be validated at runtime or upon saving a transaction.

For example, a workflow declaring three approval branches can be checked statically. An order assigned approvers only after receiving real input must be checked upon creation or update.

### Parameter cardinality

An action may accept one or multiple objects:

~~~text
action Approve(order: Order, reviewers: Reviewer[2..3]);
~~~

Calls must pass exactly one `Order` and between two and three `Reviewer`s. Whether a collection parameter may contain `null` or duplicate elements are separate constraints that must be specified.

## 8. Uniqueness and duplicate reference constraints

A reference collection may forbid the same target from appearing multiple times.

~~~text
entity ApprovalRequest {
    reviewers: Set<Reviewer>;
}
~~~

If the DSL uses `Set`, uniqueness can be enforced by the data type. If it uses `List`, a separate constraint may be needed:

~~~text
constraint UniqueReviewers on ApprovalRequest {
    reviewers.distinctBy(reviewer.id).count == reviewers.count;
}
~~~

The comparison key must be defined. Two distinct in-memory objects may represent the same business entity if they share the same ID. Conversely, two objects with some matching attributes are not necessarily the same entity. The DSL must define whether uniqueness is based on identity, natural keys, or value equality.

### Unique reference to a target

A relationship may require each target to be linked to at most one source:

~~~text
constraint OneActiveAssignmentPerDevice {
    for each device in Devices:
        count(Assignments where device == device and active) <= 1;
}
~~~

This is a global constraint across multiple elements. Checking a single reference in isolation is insufficient; the validator must inspect the relevant dataset or model.

## 9. Referential integrity

Referential integrity ensures a link never points to a target that is no longer valid. Though commonly encountered in databases, this concept also applies to DSL models, workflows, configuration files, and component graphs.

For example, `Order.customerId` references a `Customer`. If the customer is deleted while the order remains, the link can become a dangling reference.

### Rules when a target is deleted

When a referenced element is deleted, the DSL or model management tool can choose:

- **Restrict:** reject deletion if references still exist.
- **Cascade delete:** delete dependent elements according to ownership rules.
- **Set null:** reset optional references to empty/`null`.
- **Reassign:** require the user to choose a replacement target.
- **Mark unresolved:** retain the link but flag it as unresolved, if the model permits that state.

Never apply cascade delete indiscriminately to all cross-references. If a customer is referenced by many orders, deleting the customer could destroy critical business records. Rules must distinguish containment from independent reference links.

### Versioned references

A workflow may reference a specific policy version:

~~~text
workflow OrderReview {
    uses policy FraudPolicy@v3;
}
~~~

If `v3` is deleted or deprecated from use, the reference may lose validity. Some systems retain immutable versioned artifacts so historical workflows can still replay. Lifecycle policies must be clearly defined.

### Dangling references

A dangling reference is a reference holding link metadata whose target can no longer be found. It can occur when:

- The target element is deleted.
- IDs change or data is imported partially.
- The module containing the target is unloaded.
- Files are moved without updating references.
- External data stores fall out of sync.

The validator must distinguish a truly non-existent target from a target that is temporarily unloaded.

## 10. Bidirectional reference constraints

A relationship can be represented on both sides. For instance, `Order.customer` and `Customer.orders` can describe the same link.

~~~text
entity Order {
    customer: Customer[1] opposite orders;
}

entity Customer {
    orders: Order[0..*] opposite customer;
}
~~~

If an order references customer A, `A.orders` must reflect that order. Both sides must remain consistent.

### Synchronizing both ends of a relation

If the user edits `order.customer`, the system can automatically update `customer.orders`. If the user edits `customer.orders`, the system can update `order.customer`. The DSL or model runtime must establish a single source of truth and synchronization rules to avoid update loops.

### Checking consistency

A validator can verify:

~~~text
for each order in Orders:
    assert order in order.customer.orders;

for each customer in Customers:
    for each order in customer.orders:
        assert order.customer == customer;
~~~

These expressions illustrate bidirectionality; actual syntax depends on the DSL. For large models, maintain indexes or validate incrementally rather than scanning the entire model on every edit.

### Bidirectionality does not mean identical shapes

One side can be a single reference while the other is a multi-element collection. For example, `Order.customer` has cardinality `1`, whereas `Customer.orders` has cardinality `0..*`. Both sides describe the same relationship, yet their data shapes differ.

## 11. Target lifecycle and state constraints

A target may exist yet not be in a state eligible to be referenced.

For example, a workflow-management DSL has states `Draft`, `Published`, and `Retired`:

~~~text
workflow OrderProcessing {
    uses workflow PaymentAuthorization@Published;
}
~~~

A reference may require the target workflow to be published. If it is in `Draft` or `Retired`, the link may be invalid for a production workflow.

Lifecycle constraints can include:

- Reference only published versions.
- Do not reference archived or deleted objects.
- Do not use expired components in new workflows.
- Do not use policies effective only in the future or already expired at execution time.
- Permit links only between components in the same tenant or environment.

### Timing of lifecycle checks

Some constraints are checked at design or compile time; some at publish time; and some must be re-checked at execution time because target states can change. For instance, an approver might be valid when designing the workflow yet be locked before an order is processed.

Consequently, the specification must state whether validity is a static invariant or depends on dynamic state.

## 12. Cycle constraints in reference graphs

References among elements can form graphs. Some relationships permit cycles, while others require an **acyclic** graph.

### Inheritance cycle example

~~~text
type A extends B;
type B extends C;
type C extends A;
~~~

If type inheritance requires a directed acyclic graph, the cycle `A -> B -> C -> A` is invalid. The compiler must detect and pinpoint the reference edges forming the cycle.

### Workflow dependency example

~~~text
task Prepare dependsOn Validate;
task Validate dependsOn Reserve;
task Reserve dependsOn Prepare;
~~~

If `dependsOn` determines execution order, a cycle prevents any valid topological ordering.

### Not every cycle is an error

Bidirectional relationships like `Order.customer` and `Customer.orders` create paths returning to the same object, yet are not erroneous cycles. An object graph can contain valid cycles. Constraints must be tied to the **relationship kind** and domain rules, rather than banning all cycles globally.

For instance, inheritance may require acyclicity; friend links may allow cycles; parent-child hierarchies may forbid cycles; workflow graphs may allow loops when termination conditions are defined.

### Cycle detection

For directed graphs, DFS with three states can be used:

- `WHITE`: unvisited.
- `GRAY`: currently on the active DFS path.
- `BLACK`: completely processed.

Encountering an edge to a `GRAY` node indicates a cycle. The algorithm runs in `O(V + E)` time, where `V` is the number of vertices and `E` is the number of edges in the checked graph.

Another approach uses strongly connected components (SCC) to locate strongly connected subgraphs. A component with more than one vertex or with a self-loop indicates a cycle. SCC is useful when reporting multiple cycle groups in a model.

## 13. Reference constraints in graph and workflow models

Graphical DSLs typically represent references as edges between nodes. An edge needs more than valid endpoints; it must connect valid ports and satisfy compatibility rules.

Example:

~~~text
node Start: StartEvent;
node Approve: ApprovalTask;
node Notify: NotificationTask;

connect Start.output -> Approve.input;
connect Approve.approved -> Notify.input;
~~~

Constraints may include:

- Both source and target nodes exist.
- Source and target ports exist on their respective nodes.
- Data or event types of the two ports are compatible.
- Single-connection input ports do not receive multiple edges.
- Edges do not connect output-to-output or input-to-input.
- Required nodes have incoming or outgoing connections.
- The graph has one entry point and one or more exit points as required.
- Specific cycle kinds are allowed while others are forbidden.

### Checking port types

If `Approve.approved` emits an `ApprovalResult` event while `Notify.input` accepts only `Text`, the connection is type-mismatched. The checker should point to the offending edge or port and report both source and target types.

### Checking connection counts

A node's `input` port may require exactly one edge, while its `error` port may take zero or one edge. Edge cardinality is a reference constraint between nodes and ports.

### Checking reachability

A node that exists yet is unreachable from the entry point may represent dead structure. This is not a basic reference error, but a semantic graph constraint. The validator should distinguish "edge points to a non-existent node" from "node exists but is unreachable".

## 14. Reference constraints in data-modeling DSLs

Data-modeling DSLs typically describe entities, attributes, relationships, and keys. Reference constraints keep relationships consistent.

### One-to-many relationships

~~~text
entity Customer {
    id: CustomerId key;
    orders: Order[0..*] opposite customer;
}

entity Order {
    id: OrderId key;
    customer: Customer[1] opposite orders;
}
~~~

Each `Order` must reference one `Customer`; a `Customer` can have many `Order`s. If a `Customer` is deleted, the delete policy must address the associated orders.

### Foreign keys

A reference may be implemented via a foreign key:

~~~text
Order.customerId -> Customer.id
~~~

When persisting data, the database can ensure the foreign key points to an existing row. Still, DSL-level validation must check key types, tenant boundaries, access permissions, and deletion policies.

### Composite keys and identifiers

A target can be identified by a composite key:

~~~text
reference product by (tenantId, productCode);
~~~

The constraint must confirm that the entire key tuple is unique and resides in the same data scope. Checking `productCode` alone is insufficient if codes are unique only per tenant.

### Relationships with attributes

A relationship can carry its own data, such as `Membership` linking `User` to `Team` while storing a role:

~~~text
entity Membership {
    user: User[1];
    team: Team[1];
    role: TeamRole;
}
~~~

A constraint might stipulate that a `(user, team)` pair can have only one active `Membership`. This enforces uniqueness on the relationship rather than on an individual reference.

## 15. Cross-module and versioned reference constraints

Large DSLs are often split across modules or packages. Cross-module references must satisfy dependency and version constraints.

Example:

~~~text
module OrderService {
    requires CustomerModel version "2.x";
    import CustomerModel.Customer;
}
~~~

Conditions may include:

- The target module exists in the dependency graph.
- The selected version satisfies the version range.
- The symbol is exported by the target module.
- No dependency cycles exist if prohibited by the system.
- No two incompatible versions of the same module coexist in a single context.
- References do not cross restricted tenant or environment boundaries.

### Version ranges

A module may request compatible versions like `2.x` or `>=2.1 <3.0`. The dependency resolver must select a concrete version and lock/record it so builds are reproducible. Relying purely on "latest" can cause the same source to resolve against different APIs over time.

### API compatibility

The target module may exist yet have altered a signature or removed a symbol. Reference constraints must verify that the API used by the source module is still provided in the selected version. Even if a symbol name persists, changing its type or cardinality can break source compatibility.

## 16. External references and links to other systems

A DSL can reference external resources such as URLs, API endpoints, database tables, event topics, or service identifiers.

Example:

~~~text
connector PaymentGateway {
    endpoint: service("payments.authorize");
}

workflow CapturePayment {
    call PaymentGateway.authorize(order.payment);
}
~~~

External references require dedicated constraints:

- The identifier or URI has valid syntax.
- The target connector or service is configured.
- The API or operation exists in the declared version.
- Request/response types are compatible.
- The reference source is authorized by policy to access the target.
- Necessary secrets or credentials are managed outside DSL source code.
- The target may not be reachable at compile time; distinguish configuration checks from live connectivity checks.

### Static validation vs. connectivity checks

The compiler can verify endpoint structure, operation names, and request schemas without calling the live service. Verifying whether the service responds is typically a health check or deployment validation step. Never make every compilation perform mandatory network calls if that couples builds to live service availability.

### Trust boundaries

References to external plugins, scripts, or services can cross trust boundaries. The DSL must specify which sources are permitted, which permissions are needed, and how schemas are verified. A name's existence does not mean the resource is safe to invoke.

## 17. Reference constraints and business conditions

A reference can be structurally valid yet invalid under business rules.

Example:

~~~text
entity Order {
    customer: Customer[1];
}

constraint OrderCustomerCanPurchase {
    order.customer.accountStatus == ACTIVE;
}
~~~

The `order.customer` reference may exist and have type `Customer`, yet if the customer's account is suspended, purchasing is disallowed.

Examples of domain constraints:

- Approvers must belong to the organizational unit managing the order.
- Couriers must be assigned within the service area.
- Products must belong to an active sales catalog.
- Payment accounts must belong to the same customer or organization.
- A workflow step may invoke only pre-approved services.
- A policy may reference only models of compatible versions.

### Data-dependent constraints

Business conditions can depend on mutable data. For instance, an approver might be valid when the workflow is designed yet be deactivated before an order is processed. The DSL must define when constraints are checked and whether they must be re-verified before executing actions.

### Distinguishing structural errors from state errors

If a reference points to a symbol missing from the model, that is typically a structural or resolution error. If the symbol exists but the object is in a state disallowing the operation, that is a state or business error. Separating the two clarifies messages and identifies what needs fixing.

## 18. Static and dynamic reference constraints

Not every condition can be verified at compile time.

### Static checks

Checks can be performed statically when all required data resides in the AST, symbol table, type model, or dependency graph:

- Is the target name declared?
- Does the target kind match?
- Do scope and visibility permit access?
- Is the cardinality of explicitly declared links valid?
- Is the inheritance graph acyclic?
- Do module dependencies satisfy version ranges?

### Model load or validation checks

Some references can only be checked once the data model is loaded:

- Does the target ID exist in the repository?
- Are bidirectional links consistent?
- Are there global uniqueness violations across the model?
- Are workflow nodes properly connected?

### Runtime checks

Some conditions depend on live data and runtime state:

- Is the target object still active?
- Does the current user have access permissions?
- Is the external service available?
- Does the actual reference count remain within bounds?
- Is the relationship still valid after a concurrent update?

### Classification table

| Timing | Examples | Responsible component |
|---|---|---|
| Compile-time | Missing action name, parameter type mismatch | Name resolver, type checker. |
| Model load/validation | Dangling ID, mismatched bidirectional link | Model validator, repository layer. |
| Publish/deploy | Wrong module version, unpublished workflow | Build/deployment validator. |
| Runtime | Deleted target, changed permissions, unavailable service | Interpreter, runtime guard, service adapter. |

A constraint may be checked across multiple stages. For example, the compiler verifies that a `Customer` reference has the right type; the runtime still checks that the concrete customer ID exists and the caller has access rights.

## 19. Specifying reference constraints

Constraints should be expressed through clear, checkable, and explainable rules. A DSL can use type declarations, multiplicities, constraint expressions, or a query language.

### Declaring relationships via types and multiplicities

~~~text
entity Order {
    customer: Customer[1];
    approvers: Reviewer[1..3];
    optionalShipment: Shipment[0..1];
}
~~~

The target type and multiplicity express part of the reference contract. The compiler or model validator can verify that real data satisfies those link counts.

### Constraint expressions

~~~text
constraint EveryOrderHasCustomer on Order {
    self.customer != null;
}

constraint ReviewersAreUnique on Order {
    self.approvers.distinctBy(id).count == self.approvers.count;
}
~~~

Constraint expressions can check properties that types and multiplicities alone cannot express. The DSL must specify null handling, empty collection behavior, and whether constraint expressions may have side effects. Generally, constraints should be pure so validation results remain deterministic.

### Reference constraints in graph models

~~~text
constraint CompatiblePorts on Edge {
    self.source.outputType isAssignableTo self.target.inputType;
}

constraint SingleIncomingEdge on InputPort {
    incomingEdges.count <= 1;
}
~~~

These examples describe relationships between edges and ports. Exact syntax varies, but the context object `self` and navigation paths across links must be clearly specified.

## 20. Checking order and dependencies between constraints

Reference constraints can depend on one another. Never evaluate a constraint requiring a resolved target before name resolution finishes.

A typical pipeline might include:

1. Parse text or load the input model.
2. Collect declarations and build namespaces/scopes.
3. Resolve explicit references.
4. Check symbol kinds, visibility, and types.
5. Build the relationship graph or link index.
6. Check existence, cardinality, uniqueness, and integrity.
7. Check cycles, connectivity, and global properties.
8. Check business constraints requiring additional data or state.
9. Aggregate diagnostics and related locations.

Overview diagram:

~~~mermaid
flowchart TD
    A[Source / Model] --> B[Parse]
    B --> C[Collect declarations]
    C --> D[Resolve references]
    D --> E[Check kind, scope and type]
    E --> F[Build reference graph]
    F --> G[Check existence, cardinality and uniqueness]
    G --> H[Check integrity, cycles and domain rules]
    H --> I[Diagnostics with source locations]
~~~

The actual order depends on the DSL. Some constraints can be evaluated in parallel once their dependencies are ready. If a reference remains unresolved, checks depending on its target should be skipped or marked inconclusive to avoid emitting spurious secondary errors.

## 21. Algorithms for checking references

### Target lookup

For name-based references, the resolver queries the symbol table by scope and namespace. For ID-based references, the system queries a repository or index. Distinguish not-found results from unloaded or unauthorized results.

### Cardinality checking

For a collection, count the number of links `k` and compare against `[min, max]`:

~~~text
min <= k <= max
~~~

If the collection is large or stored in a database, use a count query or storage-layer constraint. Ensure data cannot change between validation and persistence when integrity must be guarded concurrently.

### Uniqueness checking

Build a set of seen keys:

~~~text
seen = empty set

for each reference in references:
    key = identityKey(reference.target)
    if key in seen:
        report duplicate reference
    else:
        seen.add(key)
~~~

This algorithm runs in `O(n)` average time with a hash set, assuming constant-time hashing and comparison. If keys are unhashable or deterministic order is needed, sort and inspect adjacent elements in `O(n log n)` time.

### Cycle checking

For relationships requiring a DAG, DFS or SCC can detect cycles in `O(V + E)`. Diagnostics should preserve the cycle path or edge set so users know which references need adjustment.

### Bidirectional relationship checking

Traverse one side and confirm each link has a corresponding inverse entry. Use an ID index to avoid linear scans per element. For large models, the validator can inspect only links touched by the latest edit.

## 22. Handling unresolved references and partial models

In an IDE, a project may be incomplete: the user is mid-typing a name, modules are still loading, imported files are being created, or repositories are syncing. A good validator must distinguish incomplete states from definitive errors.

Possible states include:

- `RESOLVED`: target found and verified.
- `UNRESOLVED`: target not found after full lookup completes.
- `PENDING`: source or dependency not yet ready.
- `INACCESSIBLE`: target exists, but access is forbidden.
- `INVALID_TYPE`: target exists, but has the wrong kind or type.
- `AMBIGUOUS`: multiple targets match equally.

For example, when a user types `approveOr` mid-identifier, the IDE can show completions without immediately raising severe errors. Once the file is saved or compiled, unresolved names can become errors.

### Proxy or lazy references

A large model may store references as proxies holding an ID or URI and load the target object only on demand. The validator must then distinguish whether the proxy is loaded, failed to load, or points to a non-existent target. Never confuse an "unloaded" state with a "dangling reference".

### Build and publish policies

An IDE may tolerate `PENDING` states so the user can keep working. Building or publishing typically requires stricter validation and may reject any unresolved reference. Both modes should apply the same semantic rules while differing in how they treat incomplete states.

## 23. Reference constraints and model updates

A model can be valid before an edit and become invalid after an element is renamed, moved, or deleted. Edit operations must update or re-validate dependent references.

### Rename

Renaming an element must update all references to that symbol. Tooling should operate by symbol identity, not by string search-and-replace. Comments or string literals might contain the same text without being references.

### Move

Moving a declaration to another module can change visibility, namespaces, and dependencies. Previously valid references may require new imports or qualified names.

### Delete

Deleting a target can create dangling references. Tooling must apply restrict, cascade, or set-null policies, or ask the user to fix affected links.

### Copy

Copying a model may require generating fresh IDs for copied elements while deciding which references retain their original targets and which point to the newly copied targets. That decision depends on containment versus cross-reference semantics.

### Safe refactoring

A refactoring operation should:

1. Identify the target symbol or element.
2. Locate all references by identity.
3. Compute required updates.
4. Check visibility, types, and integrity after the update.
5. Apply changes transactionally or on a snapshot.
6. Report errors if the operation leaves the model violating constraints that cannot be auto-fixed.

## 24. Incremental checking of reference constraints

For large models, re-validating every constraint after every edit can be expensive. Incremental validation re-checks only constraints potentially affected by the change.

For instance, if the user changes `order.customer` from Customer A to Customer B, relevant checks may include:

- The type of Customer B.
- Whether Customer B exists and is accessible.
- The cardinality of the new relationship.
- Whether `CustomerA.orders` and `CustomerB.orders` are updated.
- The constraint that an order belongs to exactly one customer.
- Business conditions depending on the customer.

Unrelated workflows or independent entities need not be re-validated.

### Validator dependency graph

The validator can maintain a dependency graph from source elements to the constraints that inspect them. When an element changes, the system marks dependent validators dirty and re-runs only those.

### Maintaining consistency

Incremental optimization must never skip global constraints. Changing an ID key, for example, can affect uniqueness across the entire repository. Without strong indexing or dependency tracking, the system must run broader checks or defer final confirmation to commit time.

### Snapshots and concurrent updates

If two users edit a model simultaneously, a reference check performed on an old snapshot may no longer hold at write time. Critical constraints must be re-verified within transactions or protected via optimistic concurrency, unique constraints, and foreign keys in the storage layer.

## 25. Diagnostics for reference constraints

Error messages should clearly indicate which reference is invalid, which constraint was violated, and—where possible—where the related target or declaration resides.

### Missing reference

~~~text
policies/order.dsl:8:10: error DSL3001: Unknown action 'ApproveOrdr'.
  call ApproveOrdr(order);
       ^^^^^^^^^^^
  help: Did you mean 'ApproveOrder'?
~~~

### Wrong target kind

~~~text
error DSL3004: Expected an Action reference, but 'Customer' resolves to an Entity.
~~~

### Cardinality violation

~~~text
error DSL3010: 'Order.customer' requires exactly one Customer reference; found none.
~~~

### Deleted reference

~~~text
error DSL3020: Reference to Customer#C104 is unresolved because the target was deleted.
  Referencing element: Order#O882.customer
~~~

### Cycle

~~~text
error DSL3030: Inheritance cycle detected: A -> B -> C -> A.
  A extends B at model.dsl:4
  B extends C at model.dsl:9
  C extends A at model.dsl:14
~~~

A diagnostic can carry a primary location at the offending reference and related locations at target declarations, conflicting declarations, or cycle-forming edges. For runtime errors, include an execution ID or object ID rather than leaking sensitive data into messages.

## 26. Source locations and references in IDEs

An IDE must maintain links from AST or model nodes to source text positions in order to display diagnostics and support navigation.

Useful features:

- Go to Definition navigates the user to the target declaration.
- Find References lists all sources pointing to an element.
- Rename accurately updates references by identity.
- Hover displays kind, cardinality, visibility, and resolution state.
- Diagnostics highlight violating references.
- Quick Fix suggests imports, qualified names, renames, or alternative targets.
- Model explorer visualizes sources and targets of relationships.

If the DSL spans multiple files, each reference must retain both source ID and target ID. Never store only a raw name string, since the same name may appear across multiple namespaces or scopes.

## 27. Testing reference constraints

Testing should cover each constraint category as well as interactions between them.

| Test group | Cases |
|---|---|
| Existence | Target exists, does not exist, unloaded, and deleted. |
| Type/kind | Valid kind, wrong kind, subtype, incompatible type. |
| Scope/visibility | Same scope, parent scope, module import, private/public. |
| Cardinality | Empty, within bounds, below min, and above max. |
| Uniqueness | Duplicate target ID, duplicate natural key, distinct identity. |
| Referential integrity | Target deletion, ID change, model import/export and re-save. |
| Bidirectional | Both ends match, one end missing, or one end mismatched. |
| Lifecycle | Draft, published, retired, archived, and expired. |
| Cycles | Acyclic, self-loop, multi-node cycle, and relations permitting cycles. |
| External references | Valid endpoint, wrong schema, unavailable service, and denied permission. |
| Incremental validation | Edit a link and confirm dependent constraints re-run. |
| Diagnostics | Primary/related locations, source ID, version, and message. |

### Example test cases

~~~text
Given:
  Order.customer has cardinality 1
  Customer C1 exists

When:
  Order O1.customer = C1

Then:
  reference is valid
~~~

Error case:

~~~text
Given:
  Order.customer has cardinality 1
  no customer target is assigned

Then:
  validator reports a cardinality violation
  diagnostic points to Order.customer
~~~

### Property-based testing

You can generate random models conforming to the metamodel, apply additions, deletions, renames, and link mutations, and assert that the validator matches a simple reference validator or defined invariants.

### Concurrency testing

If two transactions modify links simultaneously, verify that committed outcomes never produce dangling references, uniqueness violations, or broken bidirectional links. Tests should include interleaved update schedules and optimistic locking conflicts.

## 28. Comprehensive example: reference constraints in an order workflow

Suppose a DSL describes customers, orders, approvers, and workflows:

~~~text
entity Customer {
    id: CustomerId key;
    status: CustomerStatus;
    orders: Order[0..*] opposite customer;
}

entity Order {
    id: OrderId key;
    customer: Customer[1] opposite orders;
    approvers: Reviewer[1..3];
    payment: Payment[0..1];
}

workflow OrderApproval {
    uses policy StandardApproval;
    call ValidateCustomer;
    call ApproveOrder;
}
~~~

A reference checker can enforce these rules:

1. `Order.customer` must point to an existing `Customer`.
2. `Customer.orders` must reflect all orders whose `customer` points to that customer.
3. Each order must have one to three approvers.
4. Every item in `approvers` must be a valid `Reviewer` with no duplicate reviewer IDs.
5. `payment` is optional, but if present must point to a `Payment` belonging to the right order.
6. `StandardApproval`, `ValidateCustomer`, and `ApproveOrder` must be declared, imported, and of the appropriate kind.
7. Referenced workflows or policies must have compatible versions and permitted lifecycle states.
8. Approvers must belong to an organizational scope authorized to handle the order.

### Error classification

| Situation | Constraint category | Appropriate check timing |
|---|---|---|
| `ApproveOrder` undeclared | Existence/name resolution | Compile-time. |
| `StandardApproval` is an Entity instead of a Policy | Kind/type | Compile-time. |
| `Order.customer` unassigned | Cardinality | Model validation or pre-commit. |
| `approvers` has four items | Cardinality | Model validation. |
| One reviewer appears twice | Uniqueness | Model validation. |
| Customer deleted while Order exists | Referential integrity | Repository transaction. |
| Reviewer locked prior to approval | Lifecycle/domain | Runtime. |
| Workflow dependencies form a cycle | Acyclicity | Compile/publish. |

This example demonstrates that reference constraints span both static structure and state-dependent runtime conditions. Good design categorizes them cleanly so checks run at the right stage and yield clear diagnostics.

## 29. Common design mistakes

**Checking only whether a name exists.** A name may exist yet point to the wrong kind, wrong type, or an inaccessible scope.

**Confusing unresolved with unloaded.** In multi-module projects or remote repositories, a target may simply not be loaded yet. Distinguish pending states from genuine errors.

**Leaving cardinality unspecified.** Required versus optional relationships can be interpreted differently across parsers, model editors, and runtimes.

**Treating every relationship as containment.** Deleting an element can cause unintended data loss if cascade delete is misapplied.

**Failing to check for dangling references after deletion or ID changes.** Models may save successfully yet become inconsistent.

**Failing to synchronize bidirectional relationships.** `Order.customer` and `Customer.orders` can diverge after edits.

**Forbidding all cycles.** Some bidirectional links or workflow loops are valid; prohibit cycles only on relationships requiring acyclicity.

**Running global checks on every edit.** Validators become slow; use dependency tracking while ensuring global constraints still run at commit or publish time.

**Letting module load order dictate references.** Dependencies and qualified names must resolve deterministically, not by arbitrary load order.

**Checking only at compile time.** Object states, access rights, and external services can change before the runtime uses a reference.

**Diagnostics omitting targets or related links.** Users struggle to find conflicting declarations or cycle edges when shown only generic messages.

## 30. Process for designing and implementing reference constraints

A practical process includes:

1. **Model relationships:** identify source, target, reference kind, and whether the link is containment or a cross-reference.
2. **Define valid targets:** kind, type, namespace, scope, visibility, and dependencies.
3. **Define cardinality:** min/max bounds, optionality, and collection rules.
4. **Define identity and uniqueness:** keys, stable identifiers, uniqueness scope, and duplicate handling.
5. **Define lifecycle behavior:** handling when targets are deleted, renamed, archived, or re-versioned.
6. **Define inverse relationships:** if bidirectional, specify synchronization and consistency checks.
7. **Define graph constraints:** which relations must be acyclic, which allow cycles, and how to detect them.
8. **Classify check timing:** compile, load, validate, publish, transaction, or runtime.
9. **Build symbol/reference indexes:** track target identity, source identity, and dependencies.
10. **Design diagnostics:** codes, severity, primary/related locations, target details, and fix suggestions.
11. **Integrate incremental checking:** track which constraints are impacted when an element changes.
12. **Test thoroughly:** existence, type, scope, cardinality, integrity, cycles, lifecycle, external references, and concurrency.

## 31. Checklist for a new reference kind

When adding a new relationship to a DSL, consider:

- What element kinds are the source and target of the reference?
- Is the reference represented by name, ID, path, or edge?
- At what stage must the target exist?
- Are forward references or lazy resolution permitted?
- Which target kinds or types are accepted?
- Is the reference restricted by scope, module, visibility, or tenant?
- What are the minimum and maximum cardinalities?
- May multiple sources point to the same target?
- Is uniqueness required by identity or business key?
- Does the relationship have an inverse side, and how is it kept in sync?
- How does the system behave when a target is deleted or modified?
- Does the target have lifecycle or version requirements?
- May the relationship form cycles?
- Which conditions are checked statically, and which require runtime checks?
- Should diagnostics point to the source, the target, or both?
- Can the constraint be checked incrementally when an element changes?

## 32. Expected deliverables after specifying reference constraints

A complete reference constraint design typically produces:

- **Reference model:** source, target, link kind, containment, and cross-references.
- **Resolution rules:** existence, namespaces, scopes, visibility, imports, and dependencies.
- **Type rules:** kind, type compatibility, subtyping, and accepted signatures.
- **Structural rules:** cardinality, optionality, uniqueness, and inverse links.
- **Integrity rules:** dangling references, delete policies, lifecycle, and version compatibility.
- **Graph rules:** acyclicity, reachability, and permitted cycle kinds.
- **Timing policy:** compile-time, model validation, publish, and runtime boundaries.
- **Implementation mechanisms:** symbol/reference index, validator, dependency graph, and incremental validation.
- **Diagnostics:** source location, target location, related relationship, error codes, and fix suggestions.
- **Test suite:** valid, invalid, boundary, model mutation, and concurrent update scenarios.

Reference constraints ensure that links in a DSL point to the right objects, kinds, scopes, and states. Checking only whether a name exists can leave a model with wrong-typed links, invalid counts, references to deleted targets, or illegal cycles. Therefore, the semantic analyzer must evaluate both the reference target and the relationship it participates in, choose the right checking stage, and emit diagnostics clear enough for users to repair invalid links. These rules form the bedrock of consistent DSL models, reliable workflows, and editors capable of explaining why any reference is accepted or rejected.
