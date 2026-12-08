# References and Containment

## Role of Relationships in Abstract Models

A domain-specific language (DSL) consists of more than keywords and syntax rules. To analyze, validate, and execute programs, a system usually transforms source text into an abstract model made up of structured objects and relationships among them. This model can be an Abstract Syntax Tree (AST), a domain model, an object model, or an intermediate representation.

When building a model, two types of relationships appear frequently: **containment** and **reference**:

- **Containment (ownership or composition relationship)** indicates that one element is a structural part of another element. The containing element manages the structure and typically manages the lifecycle of the contained element.
- **Reference** indicates that one element links to another element that has its own identity in the model. A reference creates a connection between elements without necessarily owning or managing the target element's lifecycle.

Both relationships can appear together in the same model. For instance, a module contains rule declarations; a conditional expression contains operator and literal nodes; a function call contains an argument list while referencing a function declaration defined elsewhere.

Properly distinguishing containment from reference is critical. It affects AST construction, identity management, model traversal, validation, serialization, resource loading and saving, cycle detection, component reuse, and error reporting.

## What Is Containment?

Containment is a structural relationship in which one element acts as a container and one or more other elements form its contents. Child elements exist as part of the parent structure within the model.

Example in an AST:

    Rule
      condition
        AndExpression
          GreaterThanExpression
            PropertyAccess(order.total)
            NumberLiteral(1000000)
          IsExpression
            PropertyAccess(customer.segment)
            StringLiteral("VIP")
      action
        Assignment
          PropertyAccess(shipment.fee)
          NumberLiteral(0)

In this model, the `Rule` node contains condition and action nodes. `AndExpression` contains two child expressions. `GreaterThanExpression` contains left and right operands. Child nodes are structural parts of the parent expression.

A containment relationship typically has the following characteristics:

- A child element belongs to a specific container in the model.
- The container is responsible for organizing child elements within its structure.
- A child element is generally not directly shared by multiple containers.
- When a container is removed from the model, its child elements are usually removed from that structure as well.
- Navigation is possible from the container to its child elements, and usually back from a child to its container.
- Containment structures typically form a tree or a forest, even though the overall model may include additional references that form a graph.

Containment is a relationship of structure and ownership in the model. It does not necessarily mean child objects must be allocated or deallocated in memory at the same time in every programming language. Specific lifecycle semantics depend on the framework and implementation.

## What Is a Reference?

A reference is a link from a source element to a target element. The source element holds enough information to identify or locate the target, but does not own the target in the sense of containment.

For example, a rule may call a function declared in another module:

    Module "orders"
      FunctionDeclaration "calculateDiscount"

    Module "checkout"
      Rule "VIP discount"
        Action
          FunctionCall
            name: "calculateDiscount"
            targetReference: FunctionDeclaration "calculateDiscount"

`FunctionCall` is contained by `Action` or `Rule`. However, the link from `FunctionCall` to `FunctionDeclaration` is a reference. The function declaration does not become a child of the function call; it remains owned by the module where it was defined.

References typically have the following characteristics:

- The target can reside elsewhere in the same model or in another resource.
- Multiple source elements can reference the same target.
- Deleting a source element does not necessarily delete the target.
- Moving a target element may not change its identity if the system uses stable IDs.
- References can form many-to-many relationships and cycles in the model graph.
- A reference may need to be resolved before being used for type checking or execution.

A reference can be represented as an object pointer, ID, URI, namespaced name, database key, or proxy object. The representation depends on storage, lazy loading, distribution, and versioning requirements.

## Comparing Containment and Reference

| Aspect | Containment | Reference |
|---|---|---|
| Meaning | Structural, containing, and owning relationship | Linking relationship to another element |
| Lifecycle | Typically tied to the container | Independent of the source element |
| Target sharing | Normally one child element has one container | Many sources can reference one target |
| Navigation | Parent to child, usually with a reverse path | Source to target; multiple links possible |
| Model shape | Forms a tree or forest structure | Forms a link graph |
| Deleting source | Deleting container usually removes child elements | Deleting source does not delete target |
| Moving elements | Changes structural position and container | Reference can remain intact if target identity is stable |
| Serialization | Usually nested inside the container | Usually written as ID, URI, or reference key |
| DSL example | `Rule` contains `condition` and `action` | `FunctionCall` references `FunctionDeclaration` |

A useful rule of thumb is: containment answers "which structure does this element belong to and who owns it?", whereas reference answers "which object does this element link to?".

Do not classify solely by data shape. An attribute with an object type is not automatically containment; it may be a reference. You must determine the domain meaning and lifecycle of the relationship.

## Example Model for a Rule DSL

Suppose a DSL supports modules, rules, expressions, function declarations, and function calls. An abstract model might be organized as follows:

    Model
      modules: Module[*]

    Module
      name: String
      declarations: Declaration[*]

    Rule extends Declaration
      name: String
      condition: Expression
      actions: Action[*]

    FunctionDeclaration extends Declaration
      name: String
      parameters: Parameter[*]
      body: Expression

    FunctionCall extends Expression
      arguments: Expression[*]
      target: FunctionDeclaration [reference]

In this example:

- `Model` contains `Module` elements.
- `Module` contains `Declaration` elements.
- `Rule` contains the condition `Expression` and `Action` elements.
- `FunctionDeclaration` contains `Parameter` elements and the body expression.
- `FunctionCall` contains argument expressions.
- `FunctionCall` references `FunctionDeclaration`.

The first relationships are containment. The `target` relationship from `FunctionCall` to `FunctionDeclaration` is a reference.

Such a model separates two questions: "how is the program structure organized?" and "how do elements in the program link to one another?".

## Why Can't Every Relationship Be Represented as Containment?

If every link were modeled as containment, an element would be duplicated or placed in the wrong structural location whenever used in multiple places.

Suppose two rules call the same function:

    Module "shared"
      FunctionDeclaration "isEligible"

    Module "sales"
      Rule "Discount"
        FunctionCall "isEligible"

    Module "shipping"
      Rule "Free shipping"
        FunctionCall "isEligible"

`FunctionDeclaration` should only be declared once in the `shared` module. Both `FunctionCall` nodes can reference that same declaration. If the function declaration were treated as containment under each call, the model would have to duplicate `FunctionDeclaration` under every `FunctionCall`. When editing the function, copies could drift apart, and the declaration's identity would be lost.

References solve this problem by maintaining a shared target. They allow many sources to link to a single object without altering structural ownership.

## Why Can't Every Relationship Be Represented as Reference?

If every relationship were a reference, the model would lose clear ownership structure. AST nodes would exist disconnectedly, making it hard to tell which rule, expression, or module an element belongs to.

For instance, if `Rule` only referenced `condition` and `action` without containing them, the system would have to find another place to manage the lifecycle and location of those nodes. Deleting, copying, or serializing a rule becomes complex without clear structural relationships.

Containment tells us which parts make up a larger object. It supports tree traversal, branch copying, branch deletion, formatting, and natural structural serialization.

Therefore, models generally use containment for ownership structure and references for links between independent structures.

## One-to-One, One-to-Many, and Many-to-Many Relationships

Both containment and references can have different multiplicities. Multiplicity describes how many elements may participate in a relationship.

Common notations:

| Notation | Meaning |
|---|---|
| 1 | Exactly one |
| 0..1 | Zero or one |
| 0..* | Zero or more |
| 1..* | At least one |
| m..n | From m to n elements |

Example:

    Rule
      condition: Expression [1]
      actions: Action [1..*]
      parentGroup: RuleGroup [0..1 reference]

A `Rule` must have exactly one `condition`, at least one `action`, and may reference one `RuleGroup`. The `condition` and `actions` relationships are containment; `parentGroup` is a reference if `RuleGroup` manages rules via an independent structure.

Multiplicity should be determined by business rules. If a rule may have no actions while the user is drafting it but must have actions before running, the model can permit the incomplete state and let semantic validation report errors at the appropriate stage. Do not confuse multiplicity in an editing model with validity conditions at execution time.

## Ownership Rules and Uniqueness of Containment

In many object models, an element has at most one direct container at a time. This keeps the containment structure free of multiple parents and preserves a unique path from the root to each node.

For example, a `NumberLiteral` should not simultaneously be a child of two different expressions if the model treats each AST node as a specific syntactic position. If the same value appears in two expressions, the parser should create two separate literal nodes or use an immutable value object shared via another mechanism.

When moving a node from one container to another, a framework may automatically detach the node from the old container or reject the operation. This behavior must be defined to prevent a node from appearing twice in the structure.

Some models allow sharing immutable objects, such as data types or metadata. Such objects are usually linked via references rather than containment. Sharing must be distinguished from structural ownership.

## References Can Form Cycles

Containment is typically designed to form an acyclic tree. References, on the other hand, can form cycles because independent elements can link to one another.

For example, two function declarations can reference each other:

    Function A
      calls -> Function B

    Function B
      calls -> Function A

This may be valid recursion if allowed by the DSL. Another cycle might be an error, such as two modules importing each other when module semantics forbid circular dependencies.

Because references can form graphs, processing algorithms must account for them:

- Graph traversal requires a visited set to avoid infinite loops.
- Cycle detection requires an appropriate graph algorithm.
- Serialization must avoid infinite recursive expansion.
- Deleting a target requires defining how incoming references are handled.
- Reference resolution must handle dependencies that have not yet been loaded.
- Model presentation must avoid repeating the full target object at every reference site.

Not every cycle is an error. It is necessary to specify which cycles are permitted by DSL semantics and which must be reported as errors.

## References by Name, ID, and URI

A reference needs a way to identify its target. Several common strategies exist.

### Reference by Name

A source element stores the name of the target element:

    CALL calculateDiscount(order)

The advantage is readability and proximity to DSL syntax. However, names may collide across different modules, renaming can break references, and resolution requires knowledge of scope or namespaces.

### Reference by Namespaced Name

A namespace path can be added to disambiguate the target:

    CALL shared.discount.calculateDiscount(order)

This reduces ambiguity but depends on namespace and import rules. When a module is moved or renamed, references may need to be updated.

### Reference by Stable ID

The model can store a unique ID:

    targetId: "fn-7d2a..."

Stable IDs allow renaming or moving elements without necessarily breaking links. The downside is that IDs are not human-friendly to read; tools typically need to display resolved names instead of raw IDs.

### Reference by URI or Resource Path

When a model is split across multiple files or resources, references can use URIs:

    targetURI: "project:/modules/shared.dsl#calculateDiscount"

URIs enable cross-file or cross-resource references. It is necessary to specify URI resolution rules, root directories, resource versions, access permissions, and behavior when the target does not exist.

### Combining Name and ID

A model can store an ID as the primary identifier and a name for display. When loading resources, the system locates the target by ID and checks the name or metadata if needed. This supports renaming while preserving readability and diagnostics.

## Reference Resolution

In DSL text, users typically write names rather than direct pointers to in-memory objects. The frontend must resolve those names into target elements in the model.

Example:

    MODULE checkout

    RULE "VIP discount"
    WHEN customer.segment IS VIP
    THEN applyDiscount(order)

    MODULE shared

    FUNCTION applyDiscount(order)
      ...

When the parser encounters `applyDiscount`, it may create a `FunctionCall` node holding an unresolved name. The semantic analyzer finds the matching declaration based on scope, namespaces, and imported modules.

Resolution typically consists of:

1. Determining the current scope of the reference.
2. Searching for declarations with a matching name in scope.
3. Applying namespace, import, and visibility rules.
4. Checking overloads or parameter types if multiple candidates exist.
5. Binding the reference to the target if a unique candidate is found.
6. Reporting an error if no candidate is found or multiple indistinguishable candidates exist.

An unresolved reference can be retained in an editing model, for instance while the user is still typing or when a target module is not yet loaded. Before execution or deployment, the system usually has to verify that all required references are resolved.

## Static and Dynamic References

**Static references** are determined during analysis or compilation. For example, a function call in a DSL is linked to a specific `FunctionDeclaration`. Signature and type checks can be performed before running.

**Dynamic references** are determined at execution time based on current data or environment. For example, a workflow name is read from runtime configuration and looked up in a registry.

Static references support early checking and better source navigation. Dynamic references provide flexibility when the system must select objects based on data, though missing-target errors may only surface at runtime.

A DSL can combine both. For example, a function name is resolved statically while a resource key is looked up dynamically from the deployment environment. The specification must clarify which references must resolve at which stage.

## How Scope and Namespace Affect References

Name-based references can only be resolved accurately when the language clearly defines name scopes.

Common scope models:

- Global scope: names are visible throughout the entire program.
- Module scope: names are visible only within a module or via imports.
- Rule scope: variables and aliases are valid only within one rule.
- Block scope: names declared in a block are valid within that block and nested blocks according to language rules.
- Local scope: parameters and local variables inside an expression or function.

Example:

    MODULE sales
      FUNCTION calculateTax(amount)
        ...

    MODULE checkout
      IMPORT sales

      RULE "Checkout"
      THEN sales.calculateTax(order.total)

A reference to `calculateTax` can be resolved through the `sales` namespace if the `checkout` module imports or has access to that module.

If two modules both define `calculateTax`, an unqualified name can be ambiguous. The DSL must specify precedence rules: local before imported, explicit namespace required, or error when multiple candidates exist.

File load order or list traversal order should never determine where a reference resolves. Scope rules must be stable and predictable.

## Containment and Reference in the AST

An AST typically uses containment for nodes representing syntactic positions. Each node can contain child nodes following the structure of an expression or statement.

Example:

    BinaryExpression
      operator: AND
      left
        ComparisonExpression
          left
            PropertyAccess(order.total)
          right
            NumberLiteral(1000000)
      right
        ComparisonExpression
          left
            PropertyAccess(customer.segment)
          right
            EnumLiteral(VIP)

In this AST, `BinaryExpression` contains two child expressions. `PropertyAccess` may contain a chain of name components or a receiver node. Those relationships are containment because they make up the structure of the expression.

However, when `PropertyAccess(customer.segment)` is resolved to the `segment` attribute of type `Customer`, the link to the attribute declaration is a reference. The property-access node stays at its original syntactic position; the attribute declaration may be defined in a type model or another module.

After semantic analysis, an AST node may contain:

- Child nodes via containment.
- Inferred type information.
- References to symbols or declarations.
- A source span pointing back to the original text.
- Metadata for optimization or the backend.

Avoid putting references and containment together into a single undifferentiated child list. If traversal treats every reference as a child, it may wander outside the AST and repeatedly traverse shared declarations.

## Domain Models and Entity Relationships

In a domain model, containment and reference help express relationships among business concepts.

Example in e-commerce:

    Order
      lines: OrderLine[*] [containment]
      payment: Payment [reference]
      customer: Customer [reference]

    Customer
      id
      name

    Payment
      id
      amount

`Order` contains `OrderLine` instances because line items are structural parts of an order. `Order` references `Customer` and `Payment` because customers and payments have independent identities, lifecycles, and potential reuse by other objects.

However, this is not a fixed rule for every domain. One system might treat `Payment` as an owned part of `Order` if a payment exists only within an order's scope and is not managed independently. An accounting system might manage `Payment` as an independent entity while `Order` merely references it. Choose the relationship based on real business meaning and lifecycle.

### Aggregates and Ownership Boundaries

In Domain-Driven Design, an aggregate is a cluster of objects managed through an aggregate root. Objects inside the aggregate are usually accessed through the root and obey shared invariants.

Containment can be well suited to represent the internal structure of an aggregate, though containment is not strictly synonymous with an aggregate boundary. A modeling framework may have containment relationships while business logic still needs to define transactional boundaries and update permissions.

Example:

    Order (aggregate root)
      OrderLine[*] (owned parts)

    Customer (aggregate root)
      ...

    Order.customer -> Customer (reference)

`Order` owns `OrderLine` items but references `Customer`. Operations updating `OrderLine` can go through the `Order` root to preserve consistency rules. Changes to `Customer` are managed within its own boundary.

## Deleting, Moving, and Copying Elements

Model-editing operations require clear rules for both relationship types.

### Deleting a Container

When deleting a container, contained elements are typically deleted from the structure along with the container. For example, deleting a `Rule` from a `Module` removes the condition and actions belonging to that rule.

However, objects referenced by the `Rule`, such as `FunctionDeclaration` or `CustomerType`, are not deleted alongside it. They may still be used elsewhere.

If deleting a target element that still has incoming references, the system needs a policy:

- Reject deletion while required references remain.
- Allow deletion but mark references as unresolved.
- Find and update referencing sources.
- Replace the target with another compatible element.
- Keep a tombstone or deleted identifier for synchronization and diagnostics.

The choice depends on the editing environment and data requirements. In an IDE tool, allowing incomplete states can be helpful; in a deployment pipeline, required references must normally be valid.

### Moving an Element

Moving a containment node from one container to another changes its structural position. If references to that node rely on a stable ID, links can remain valid. If references rely on a path or namespaced name, moving may require re-resolution.

A refactoring tool must distinguish changing structural location from changing identity. Moving a declaration between modules can preserve its ID while changing its visibility and namespace.

### Copying an Element

Copying a container usually creates new copies of the contained elements underneath it. References within the copy need their own policy:

- Keep references to the same external targets.
- Re-target internal references to the corresponding copied elements.
- Create independent copies of certain targets if semantics require it.
- Prompt the user to choose when ambiguity arises.

For example, copying a `Rule` can create new condition and action nodes while continuing to reference the same `FunctionDeclaration`. If the rule contains a local declaration referenced by another node inside the same rule, the internal reference should be remapped to the copied declaration to avoid pointing back into the original.

## Model Serialization

Serialization converts an in-memory model into a storage format such as JSON, XML, YAML, or a binary format. Containment and references are usually serialized differently.

### Serializing Containment

Containment can be written in nested form:

    {
      "type": "Rule",
      "name": "VIP discount",
      "condition": {
        "type": "Comparison",
        "operator": ">=",
        "left": {
          "type": "PropertyAccess",
          "name": "order.total"
        },
        "right": {
          "type": "NumberLiteral",
          "value": 1000000
        }
      }
    }

Nested structure clearly reflects the ownership tree. When reading back, the deserializer creates child nodes and attaches them to their corresponding container.

### Serializing References

References are usually written as an ID or URI rather than expanding the entire target object:

    {
      "type": "FunctionCall",
      "name": "calculateDiscount",
      "targetId": "function-42"
    }

The deserializer needs a linking step after objects with identity have been created. If the target has not yet been loaded, the reference can be held as a proxy or an unresolved handle.

### Avoiding Serialization Loops

If a serializer follows both containment and references and expands every target object in full, circular references can cause infinite recursion or duplicated data. A common strategy is:

1. Write containment structures in nested form.
2. Write stable identities for elements that can be referenced.
3. Write references using ID/URI.
4. On load, create the objects first and resolve references afterward.

This approach separates the ownership structure from the link graph.

## Lazy Loading and Proxy References

For large models split across multiple resources, it is not always necessary to load every referenced target into memory. The system can use a proxy containing a URI or ID. When a user accesses the reference, the system loads the target resource on demand.

Benefits:

- Reduces initial data load.
- Supports distributed or multi-file models.
- Allows partial model traversal.
- Preserves resource boundaries and avoids duplicating data.

Issues to handle:

- The URI does not exist or is inaccessible.
- The target has been renamed or moved.
- Incompatible resource versions.
- Concurrent requests loading the same target.
- Unresolved references that the UI still needs to display.
- Target access permissions differing from source access permissions.

A proxy must represent its state clearly: unloaded, loading, resolved, or error. Do not silently return `null` for all cases because `null` can carry a different business meaning.

## Integration with Modeling Frameworks

Some modeling frameworks provide containment and reference concepts directly. For instance, in the Eclipse Modeling Framework (EMF), an `EReference` can be marked `containment` to indicate ownership, while an ordinary `EReference` represents a link. The framework can provide container/opposite links, notifications, resource URIs, proxy resolution, and serialization via XMI.

When using a framework, make sure you understand the relationship metadata accurately:

- Which `EReference` has the containment flag set.
- The multiplicity and optionality of each reference.
- Whether an opposite relationship is declared.
- Which direct container an element has.
- Whether references are resolved automatically.
- Which resource owns the root element.
- How deleting or moving an element affects links.

Do not guess from an attribute's name whether the framework treats it as containment or reference. Model metadata is the authoritative source.

In a custom Java model, these concepts can still be expressed through clear APIs even without a specialized framework:

    class Rule {
        private Expression condition;        // containment
        private List<Action> actions;        // containment
        private FunctionDeclaration target; // reference
    }

This is an illustrative approach. If moving, deleting, serialization, and traceability need to be supported, the implementation may need parent/container links, stable IDs, source spans, and reference resolution mechanisms.

## Model Navigation and Querying

Containment supports depth-first or breadth-first structural traversal. References support following semantic links.

Examples:

- From `Model`, traverse containment to retrieve all `Rule` elements.
- From `Rule`, follow containment to retrieve expressions and actions.
- From `FunctionCall`, follow the reference to find `FunctionDeclaration`.
- From `FunctionDeclaration`, find all sources referencing it using a cross-reference index.

These two traversal modes must be kept separate. An `allContents` traversal may walk only containment to return every structural element. An `allReachable` traversal may follow references as well, but it must manage a visited set and cycles.

A reverse/cross-reference index is useful when you need to:

- Find all usages of a declaration.
- Warn about unreferenced declarations.
- Prevent deletion of an element currently in use.
- Update references when renaming or moving.
- Display a call hierarchy or dependency graph.

Avoid computing the cross-reference index by scanning the entire model on every operation if the model is large. The index can be built and updated incrementally as the model changes.

## Impact on Refactoring and Model Editing

Refactoring means changing structure while preserving program meaning according to a defined goal. Containment and references supply the information needed to refactor safely.

### Renaming a Referenced Element

If a `FunctionDeclaration` is renamed, `FunctionCall` nodes referencing it need to be updated when syntax uses names. If references are stored by ID, links in the model may stay unchanged, yet source text still needs to be regenerated or updated.

### Moving a Declaration

Moving a declaration to another module can alter scope and visibility. Tools need to re-resolve references, add imports, or report errors if a source no longer has access rights.

### Extracting an Expression

A contained expression can be turned into a new `FunctionDeclaration`. Usage sites can be replaced with `FunctionCall` references to the newly created declaration. This operation changes containment structure and creates new references.

### Removing Unused Code

A declaration with no incoming references may be a candidate for removal, though you should not rely solely on reference counts. A DSL may support entry points invoked from external configuration, plugins, or runtime systems. Tools must account for dynamic entry points.

## Constraints and Validity Checking

A model should define invariants for containment and references.

Containment invariants may include:

- Each child node has at most one direct container.
- No containment cycles exist.
- Child nodes have the exact type required by the container attribute.
- Relationship multiplicities are satisfied when the model is in a complete state.
- A node is not attached at two positions simultaneously in the same AST.

Reference invariants may include:

- Required references must resolve before execution.
- The target has the right type or belongs to a compatible class.
- The target lies within permitted access scope.
- References do not point to deleted resources or incompatible versions.
- Reference cycles obey the DSL's policies.
- References do not introduce forbidden module dependencies.

Checks can be divided into phases:

| Phase | Typical checks |
|---|---|
| Parse | Containment structure built according to grammar |
| Model validation | Multiplicities, node types, and container rules |
| Name resolution | Resolving names and references |
| Semantic validation | Types, scopes, visibility, and domain invariants |
| Deployment/runtime | External references, permissions, resources, and live state |

A model may be temporarily invalid while the user is editing. For example, a `FunctionCall` has a name whose declaration is not yet found because the user has not finished editing the file. An IDE can display an unresolved diagnostic while keeping the node so editing can continue. At build or deployment time, policy may require all mandatory references to be valid.

## End-to-End Example: Modules, Rules, and Shared Functions

Suppose there are three modules:

    MODULE common
      FUNCTION isVip(customer)
        ...

      FUNCTION calculateDiscount(order)
        ...

    MODULE sales
      IMPORT common

      RULE "VIP discount"
        WHEN common.isVip(customer)
        THEN common.calculateDiscount(order)

    MODULE shipping
      IMPORT common

      RULE "VIP shipping"
        WHEN common.isVip(customer)
        THEN shipment.setFee(0)

Containment:

- `Model` contains three `Module`s.
- Module `common` contains two `FunctionDeclaration`s.
- Modules `sales` and `shipping` each contain one `Rule`.
- Each `Rule` contains a condition and an action.
- `FunctionCall` contains call arguments.

References:

- Modules `sales` and `shipping` reference module `common` through `IMPORT`.
- `FunctionCall` nodes in both rules reference the corresponding `FunctionDeclaration`.
- References to types `Customer`, `Order`, or `Shipment` may point to type declarations in another module.

When deleting `Rule "VIP discount"`, the condition, action, and `FunctionCall` nodes belonging to the rule are removed via containment. The `FunctionDeclaration`s in `common` remain because they do not belong to the rule. `Rule "VIP shipping"` continues using `isVip` and `calculateDiscount` if it references them.

If `calculateDiscount` is renamed to `computeDiscount`, the system can update references and source expressions. If the function is moved to another module, the system must check imports and visibility. This example shows that containment manages internal structure while references connect independent parts of the model.

## Common Design Mistakes

### Using Containment for Shared Objects

When a declaration is used by multiple elements, placing it as a child of each source element creates duplicates and loses identity. Consider using references to a declaration with an independent lifecycle.

### Using References for Ordinary Substructures

If the condition and action of a `Rule` are created solely to belong to that `Rule`, using references can leave them detached from the structural tree. Use containment to express owned components.

### Failing to Define Deletion Policies for Targets

Deleting a declaration that is still referenced can leave broken references behind. Define whether to reject, update, keep an unresolved state, or replace.

### Following References in Every Tree Traversal

Traversal that fails to distinguish containment from reference can loop infinitely on cycles or process the same element multiple times. Separate containment tree traversal from reference graph traversal.

### Using Names as Unique Identifiers Everywhere

Names can collide across modules or change during refactoring. For large models, stable IDs combined with scopes and namespaces are usually more reliable.

### Serializing by Expanding Every Link

Expanding both containment and references can duplicate data and cause infinite recursion. Serialize containment structurally and references by ID/URI.

### Confusing Unresolved with Null

An unresolved reference, an optional reference with no value, and a broken reference are three different states. The model should represent them clearly enough for diagnostics and runtime handling to behave properly.

## Process for Designing Relationships in a DSL Model

When constructing an abstract model, containment and references can be designed in the following order:

1. **List concepts:** identify nodes, entities, values, declarations, expressions, and actions of the domain.
2. **Determine ownership structure:** ask which element is a structural part of which element, and which elements have lifecycles tied to a container.
3. **Determine semantic links:** find shared usages, calls, imports, types, inheritance, or dependencies among independent elements.
4. **Set multiplicities:** determine required, optional, one-to-many, or many-to-many relationships.
5. **Define identity:** decide which elements need stable IDs and the uniqueness scope of those IDs.
6. **Design resolution:** specify scopes, namespaces, imports, overloading, and handling for missing references.
7. **Define lifecycle:** specify deletion, move, copy, and target replacement behavior.
8. **Define persistence:** choose how to serialize containment and references, and handle proxies and cycles.
9. **Design traversal:** separate containment tree traversal from reference graph traversal and build a cross-reference index when needed.
10. **Validate invariants:** verify model validity before execution or deployment.

For each relationship, document its name, source type, target type, relationship kind, multiplicity, reverse navigability, resolution rules, and lifecycle policy. This relationship table helps the team align on the model before implementing classes or schemas.

## Conclusion

Containment and reference are two foundational relationship kinds in DSL abstract models. Containment expresses structure and ownership: one element contains the parts that compose it. Reference expresses linkage: one element points to an object with its own identity and lifecycle.

Models typically use containment to form structural trees such as `Model`, `Module`, `Rule`, and expression nodes, and use references for function calls, imports, data types, declarations, and relationships among independent components. Distinguishing the two relationship kinds enables accurate lifecycle management, name resolution, validity checking, serialization, navigation, refactoring, and cycle handling.

When designing, start from domain meaning and actual ownership, then determine multiplicities, identity, scopes, deletion policies, and storage. A clear model of containment and references lays a stable foundation for the frontend, semantic analyzer, development tools, and backend of a DSL.
