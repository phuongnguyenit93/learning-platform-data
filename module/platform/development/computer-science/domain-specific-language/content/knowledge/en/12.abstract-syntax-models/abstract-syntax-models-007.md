# Model Constraints

## 1. Concept and Role in DSL Abstract Models

In designing a Domain-Specific Language (*DSL*), an **abstract model** describes the concepts the language expresses and the relationships among them. A model can include element types, attributes, relationships, data types, nested structures, and business rules.

A **model constraint** is a condition specifying what a model or part of a model must satisfy to be considered valid. Constraints supplement requirements that structure alone cannot adequately express.

For example, an order model may specify:

- Every order must have an identifier.
- An order must have at least one line item before being confirmed.
- The quantity in each line item must be greater than 0.
- The total amount must equal the sum of the line-item amounts.
- A product must not appear twice in the same order if the domain requires merging lines for the same product.

A meta-model can declare that `Order` contains a set of `OrderLine`s. However, that containment relationship alone does not state that a confirmed order must have at least one line item or that each line's quantity must be positive. Those conditions must be expressed via constraints.

Model constraints serve three main roles:

1. **Protect correctness:** prevent models from violating structural or business rules.
2. **Clarify semantics:** document the conditions expected by language designers instead of hiding them in processing code.
3. **Support tooling:** enable editors, validators, compilers, or runtimes to detect and explain errors consistently.

A DSL program can be syntactically valid while its model is still invalid. For instance, a parser may accept a rule referencing a nonexistent field; model and semantic checking must catch that error in the next phase.

## 2. Distinguishing Syntax, Meta-Model, and Constraints

When building a DSL, distinguish three layers that work together.

### 2.1. Concrete Syntax

Concrete syntax defines how users write DSL programs or documents. Example:

~~~text
order "ORD-100" {
    line product = "P-01" quantity = 2
    line product = "P-02" quantity = 1
}
~~~

The grammar specifies allowed keywords, braces, attributes, and component ordering. The parser checks whether source text matches the grammar.

### 2.2. Abstract Model and Meta-Model

The abstract model represents the meaningful structure of a document after parsing. The meta-model describes what kinds of elements can exist in the model and how they link together.

Example of a simple meta-model:

~~~text
Order
- id: String
- status: OrderStatus
- total: Money
- lines: OrderLine [0..*]

OrderLine
- product: Product
- quantity: Integer
- unitPrice: Money
~~~

Where:

- `Order` and `OrderLine` are element types.
- `id`, `status`, `total`, `quantity`, and `unitPrice` are attributes.
- `lines` is a relationship from an order to line items.
- `[0..*]` indicates that an order can currently contain from 0 to many line items structurally.

The meta-model describes the shape of the model. It does not necessarily express all conditions on states or values.

### 2.3. Model Constraints

Constraints add conditions on elements and relationships. Examples:

- `Order.id` must not be empty.
- `Order.lines` must be non-empty when `status = CONFIRMED`.
- Every `OrderLine.quantity` must be greater than 0.
- `Order.total` must equal the sum of the line items.
- Line items in the same order must have distinct products.

The relationship between layers can be visualized as follows:

~~~text
DSL Source
    |
    v
Concrete Syntax / Grammar
    |
    v
Parser
    |
    v
Abstract Model (instance of meta-model)
    |
    v
Constraint Validation
    |
    +----> Valid
    |
    +----> Diagnostics / model errors
~~~

The parser answers "is the text syntactically well-formed?". The model validator answers "do the represented structure and data satisfy the model's rules?". The semantic analyzer can perform additional checks on types, references, scopes, and domain meaning.

## 3. Types of Model Constraints

Constraints can be classified by purpose. In practice, a rule can belong to multiple categories.

### 3.1. Structural Constraints

Structural constraints govern which elements may exist and how they connect.

Examples:

- A `Workflow` must have at least one `Step`.
- A `StateMachine` must have a start state.
- A `Class` must not contain two attributes with the same name in the same scope.
- A `Rule` must have a condition and an action.

Part of structural constraints can be expressed directly in the meta-model using types, relationships, and multiplicities. More complex rules require separate constraint expressions.

### 3.2. Multiplicity and Cardinality Constraints

Multiplicity/cardinality specifies the number of elements permitted in an association.

| Relationship | Multiplicity | Meaning |
|---|---:|---|
| Project → Module | 1..* | A project has at least one module |
| Module → Rule | 0..* | A module may have zero or many rules |
| Order → Customer | 1 | Each order belongs to exactly one customer |
| Order → OrderLine | 1..* | A valid order must have at least one line item |
| User → EmailAddress | 0..2 | A user may have at most two email addresses |

Distinguish structural multiplicity from state-dependent conditions. If `Order.lines` has multiplicity `0..*` because draft orders may lack line items, we can add a constraint requiring the list to be non-empty when the order is confirmed.

### 3.3. Data Type Constraints

Type constraints ensure values or expressions conform to declared types.

Examples:

- `quantity` must be an integer.
- `createdAt` must be a date-time.
- `status` accepts only values from the `OrderStatus` enum.
- A string cannot be added directly to a number.
- The condition of `when` must evaluate to `Boolean`.

Some type checks can be done statically before running. Some dynamic DSLs determine types only at runtime.

### 3.4. Value Constraints

Value constraints define permitted value domains:

- Quantity must be greater than 0.
- Discount percentage lies between 0 and 100.
- Name must not be empty.
- End date must not precede start date.
- Timeout must be positive.
- Currency code must belong to the supported set of codes.

These conditions are often called *value constraints* or *range constraints*.

### 3.5. Uniqueness Constraints

Uniqueness constraints require a value or combination of values not to repeat within a defined scope.

Examples:

- Order ID must be unique across the system.
- Variable names must not collide within the same scope.
- A workflow must not have two steps with the same ID.
- An order must not have two separate line items for the same product if the domain requires merging them.

The uniqueness scope must be explicitly defined: global, within a module, within a container, or within an aggregate.

### 3.6. Reference and Integrity Constraints

Reference/integrity constraints ensure links point to valid elements.

Examples:

- A rule may only reference declared variables.
- A transition must point to an existing state in the state machine.
- A workflow task must reference a registered service.
- A line item must point to a sellable product.

These checks often require a symbol table, registry, or fully loaded model.

### 3.7. Business Invariant Constraints

An *invariant* is a condition that must always hold at specified points in the model's lifecycle.

Examples:

- Confirmed orders must not be empty.
- Total amount must not be negative.
- A delivered status cannot revert to draft.
- An account must not exceed its negative balance limit.
- A node in a syntax tree may only have child kinds permitted by the meta-model.

Invariants can involve multiple attributes or multiple elements. Therefore, they usually require an expression language or validator code rather than types and multiplicities alone.

### 3.8. State- or Context-Dependent Constraints

Some conditions are meaningful only in a specific state or context.

Examples:

- When an order is `DRAFT`, line items can be modified.
- When an order is `CONFIRMED`, it must have a customer and at least one line item.
- When a workflow is `RUNNING`, every required task must have an execution configuration.
- When a rule has an email-sending action, a recipient must be declared.

These conditions cannot be expressed completely by a single-attribute check; the validator must inspect related state and relationships.

## 4. Constraints in the Meta-Model vs. Constraints on Model Instances

Two subjects must be distinguished:

- **Meta-model:** describes the element classes, attributes, relationships, and rules that every DSL model must obey.
- **Model instance:** a specific document or model created by a user conforming to the meta-model.

Constraints can apply at either level.

### 4.1. Meta-Model Constraints

Meta-model constraints require the language definition itself to be consistent.

Examples:

- Every class in the meta-model must have a unique name.
- A reference must have an existing target type.
- Forbidden inheritance cycles must not exist.
- Required attributes must have a data type.
- Containment relationships must obey defined ownership rules.

If the meta-model is flawed, every document created under it may suffer issues.

### 4.2. Model Instance Constraints

Instance constraints apply to a concrete model.

For example, the meta-model allows a workflow to have multiple steps. A concrete instance must ensure:

- Each step's ID is unique.
- There is exactly one start step.
- Every transition edge points to an existing step.
- No required step lacks configuration.

### 4.3. Illustrative Distinction

| Level | Question | Constraint example |
|---|---|---|
| Meta-model | Is the DSL definition valid? | Every reference has a valid target type |
| Model instance | Is a specific DSL document valid? | Every reference in the workflow points to an existing step |
| Runtime state | Is the current state allowed? | A running workflow must not lack an execution context |
| Cross-model | Are related models consistent? | A rule imports a module declared in the project |

Constraints at different levels may share an expression language, but usually have different contexts and evaluation timings.

## 5. Formal Constraints and Constraint Languages

### 5.1. Declarative Constraints

Declarative constraints state the condition that must hold rather than imperative checking steps. Examples:

~~~text
Order.total >= 0
Order.lines->notEmpty()
OrderLine.quantity > 0
~~~

An engine can evaluate these expressions on a model instance. The declarative approach keeps rules more independent of the implementation language.

### 5.2. Imperative Constraints

Constraints can also be written as checking code:

~~~java
if (order.getTotal().isNegative()) {
    errors.add("Order total must not be negative");
}
~~~

The imperative style integrates easily with application code, though rules can end up scattered across many validators. If the DSL needs automated checking tools, documentation, or code generation, a declarative representation can be more convenient.

### 5.3. Object Constraint Language (OCL)

**Object Constraint Language (OCL)** is a declarative expression language used alongside object-oriented models, particularly in UML and modeling ecosystems. OCL allows expressing invariants, preconditions, postconditions, and query expressions on objects.

Illustrative OCL example:

~~~ocl
context Order
inv NonNegativeTotal:
    self.total >= 0
~~~

This constraint requires the total of an `Order` to be non-negative.

Another example:

~~~ocl
context OrderLine
inv PositiveQuantity:
    self.quantity > 0
~~~

An invariant on a collection of line items:

~~~ocl
context Order
inv HasLinesWhenConfirmed:
    self.status = OrderStatus::CONFIRMED
    implies self.lines->notEmpty()
~~~

A uniqueness constraint:

~~~ocl
context Order
inv NoDuplicateProducts:
    self.lines->isUnique(line | line.product)
~~~

Enum syntax, attribute names, and data types must match the concrete meta-model. The expressions above illustrate OCL style; in actual implementation, use the exact OCL version and corresponding tooling.

### 5.4. Invariants, Preconditions, and Postconditions

In modeling, three kinds of conditions can be distinguished:

- **Invariant:** must hold for an object in a valid state.
- **Precondition:** condition that must hold before executing an operation.
- **Postcondition:** condition that must hold after an operation completes.

Example for confirming an order:

~~~ocl
context Order::confirm()
pre DraftOnly:
    self.status = OrderStatus::DRAFT
pre MustHaveLines:
    self.lines->notEmpty()
post IsConfirmed:
    self.status = OrderStatus::CONFIRMED
~~~

Preconditions restrict the states in which an operation may be invoked. Postconditions describe the expected outcome after invocation. Invariants continue to apply before and after the operation.

Do not use invariants in place of every operation condition. A condition that only needs to hold before an action is often better suited to a precondition.

## 6. Designing Constraints for an Order Model

Consider a simple meta-model:

~~~text
Customer
- id: String
- email: String

Product
- id: String
- currentPrice: Money

Order
- id: String
- status: OrderStatus
- total: Money
- customer: Customer [1]
- lines: OrderLine [0..*]

OrderLine
- product: Product [1]
- quantity: Integer
- unitPrice: Money
~~~

We can describe several rules:

| Constraint name | Context | Condition |
|---|---|---|
| OrderIdRequired | Order | ID is non-empty |
| CustomerRequired | Order | Has exactly one customer |
| ConfirmedOrderHasLines | Order | When confirmed, has at least one line |
| PositiveQuantity | OrderLine | Quantity greater than 0 |
| NonNegativePrice | OrderLine | Unit price is non-negative |
| UniqueProductPerOrder | Order | At most one line per product |
| TotalMatchesLines | Order | Total equals sum of line totals |

### 6.1. Expressing in OCL

~~~ocl
context Order
inv OrderIdRequired:
    not self.id.oclIsUndefined() and self.id <> ''
~~~

~~~ocl
context Order
inv ConfirmedOrderHasLines:
    self.status = OrderStatus::CONFIRMED
    implies self.lines->notEmpty()
~~~

~~~ocl
context OrderLine
inv PositiveQuantity:
    self.quantity > 0
~~~

~~~ocl
context OrderLine
inv NonNegativeUnitPrice:
    self.unitPrice.amount >= 0
~~~

~~~ocl
context Order
inv UniqueProductPerOrder:
    self.lines->isUnique(line | line.product)
~~~

~~~ocl
context Order
inv TotalMatchesLines:
    self.total = self.lines->collect(line |
        line.quantity * line.unitPrice.amount
    )->sum()
~~~

This simplified sum example assumes all lines use the same currency unit and rounding rule. A real-world model must account for currencies, taxes, discounts, shipping fees, decimal precision, and rounding. Avoid computing money with binary floating-point numbers when business requirements demand monetary precision; use a `decimal` or `Money` type appropriately.

### 6.2. State-Based Conditions

A draft order may not yet have line items, whereas a confirmed order must have at least one line item. This is why `lines` multiplicity does not necessarily have to be `1..*` in the meta-model if doing so would forbid valid draft states.

This can be expressed as:

~~~ocl
context Order
inv LinesRequiredForConfirmed:
    self.status = OrderStatus::CONFIRMED
    implies self.lines->notEmpty()
~~~

This preserves both states:

- `DRAFT`: may have zero line items.
- `CONFIRMED`: must have at least one line item.

The model captures the business lifecycle rather than only imposing static structural limits.

## 7. Constraints Involving Multiple Elements

Some constraints do not merely check one attribute, but must traverse a set of elements or compare multiple objects.

### 7.1. Existence Relationships

For example, every transition in a state machine must point to a declared state:

~~~ocl
context StateMachine
inv TransitionTargetsExist:
    self.transitions->forAll(t |
        self.states->includes(t.target)
    )
~~~

If references are modeled as direct object links, the parser or loader may already check part of this. If the DSL uses textual names for references, semantic resolution must locate the target object and report an error when it does not exist.

### 7.2. Uniqueness Within a Scope

For example, variable names must be unique within the same block:

~~~ocl
context Block
inv UniqueVariableNames:
    self.variables->isUnique(v | v.name)
~~~

This condition does not forbid two different blocks from having variables with the same name. The checking scope is each block's `variables` set.

### 7.3. Cross-Attribute Constraints

For example, start date must not be after end date:

~~~ocl
context Schedule
inv ValidDateRange:
    self.startDate <= self.endDate
~~~

Or a workflow must have at least one final step:

~~~ocl
context Workflow
inv HasFinalStep:
    self.steps->exists(step | step.kind = StepKind::FINAL)
~~~

### 7.4. Global Constraints

Some conditions span the entire model instance, such as all IDs being unique within a project or a project having only one main module. Such rules can be placed on a root context like `Project` or handled by a model-level validator.

Avoid writing an overly broad global invariant on every individual object if repeated evaluation becomes expensive. A dedicated model-level checking pass can be used.

## 8. Constraints and Type Semantics

A model may be structurally valid yet contain ill-typed expressions. Hence, model validation often works in tandem with type checking.

Example:

~~~text
rule "age-check" {
    when customer.age > "eighteen"
    then allow()
}
~~~

If `customer.age` is an integer while the literal `"eighteen"` is a string, the comparison expression may be invalid under the DSL's type system.

Typical checks include:

- Accessed attributes must exist on the object type.
- Operators apply only to supported types.
- `when` conditions must return `Boolean`.
- Assigned expressions must have a type compatible with the target attribute.
- Function arguments must match parameter types and count.
- Literal values must lie within type or business bounds.

Type constraints and business constraints are related, but not identical. For example, `quantity` being an `Integer` is a type constraint; `quantity > 0` is a value/business constraint.

## 9. Constraint Evaluation Timing and Strategies

Not every constraint can be checked at the same time. A DSL system typically has multiple validation stages.

### 9.1. Parse-Time Validation

In the parser stage, the system checks grammar structure:

- Missing braces or keywords.
- Wrong element ordering.
- Incomplete expressions.
- Invalid tokens.

This is syntax validation, not full model validation.

### 9.2. Post-Construction Model Validation

Once a model instance exists, the validator can check:

- Required attributes.
- Multiplicities.
- Data types.
- Values within bounds.
- Containment relationships.
- Uniqueness within scope.

These conditions can usually be evaluated before execution.

### 9.3. Semantic Validation

The semantic analyzer checks things requiring contextual understanding:

- Are identifiers declared?
- Do references point to existing elements?
- Are expression types compatible?
- Are operations permitted in the context?
- Do rules contradict each other or become unreachable?

### 9.4. Runtime Validation

Some conditions depend on live data or state available only when running:

- Is current inventory sufficient?
- Does the current user have permission to execute?
- Is an external service available?
- Does the remaining quota meet the requirement?
- Does live data satisfy the workflow's conditions?

These conditions belong to runtime validation or business rule execution. Never assume a statically valid model is guaranteed to succeed on every execution.

### 9.5. Stage Breakdown Table

| Stage | Example checks | Output |
|---|---|---|
| Lexing/parsing | Tokens, grammar, braces | Syntax diagnostics |
| Model validation | Multiplicity, required attributes, structure | Model diagnostics |
| Semantic analysis | Names, references, types, scopes | Semantic diagnostics |
| Pre-execution validation | Permissions, runtime config, dependencies | Validation result |
| Runtime | Inventory, external state, dynamic limits | Execution result or error |

A constraint can be checked at multiple points if needed. For example, permissions can be checked during validation for early warning and re-checked at execution time to guard against changed permissions.

## 10. Organizing Constraint Checkers

### 10.1. Constraint Registry

For DSLs with many model element kinds, constraints can be registered by context:

~~~java
interface ModelConstraint<T> {
    String id();
    String description();
    List<Diagnostic> validate(T element, ValidationContext context);
}
~~~

A registry can map element types to their corresponding validator lists. When a model is constructed, the engine traverses elements and runs the appropriate constraints.

Illustrative skeleton:

~~~java
final class OrderConstraints implements ModelConstraint<Order> {
    @Override
    public String id() {
        return "order.confirmed-has-lines";
    }

    @Override
    public String description() {
        return "Confirmed orders must contain at least one line";
    }

    @Override
    public List<Diagnostic> validate(
        Order order,
        ValidationContext context
    ) {
        if (order.status() == OrderStatus.CONFIRMED
                && order.lines().isEmpty()) {
            return List.of(Diagnostic.error(
                id(),
                "A confirmed order must have at least one line",
                order.sourceLocation()
            ));
        }

        return List.of();
    }
}
~~~

This is an architectural example in Java, not an API from a specific framework. `ValidationContext` can supply symbol tables, registries, model root, and checking policies. `Diagnostic` should include a stable error code, message, severity, and source location.

### 10.2. Separating Constraints from Execution

Do not leave validation logic solely inside the parser or scattered across the UI. With a shared constraint layer, CLI, editor, CI, and runtime can apply the same rules.

Illustrative project structure:

~~~text
dsl/
├── grammar/
├── metamodel/
├── constraints/
│   ├── structural/
│   ├── semantic/
│   └── business/
├── validation/
│   ├── engine/
│   └── diagnostics/
├── runtime/
└── editor/
~~~

Small projects can combine modules, but should still maintain clear responsibility boundaries.

### 10.3. Structured Diagnostics

A useful diagnostic should contain:

- A stable error code, e.g., `MODEL-ORDER-001`.
- Severity: `error`, `warning`, or `info`.
- A message explaining the violated condition.
- Source location or related element.
- The constraint ID that detected the error.
- Suggested fix if determinable with certainty.

Example:

~~~text
orders.dsl:18:5: error MODEL-ORDER-001
A confirmed order must contain at least one line.
Add a line item or keep the order in DRAFT state.
~~~

Messages should use domain terminology. DSL authors need to understand where to fix the model and why.

## 11. Constraints, Model Modification, and Consistency

### 11.1. Validation Does Not Auto-Modify Models

Validators are normally responsible for detecting and reporting errors. Auto-fixing is a separate action that should only run when the fix is unambiguous and does not alter business intent unexpectedly.

For example, a formatter can fix whitespace automatically; however, if a confirmed order lacks line items, the system cannot guess which product and quantity to add.

### 11.2. Preconditions Before Mutation

An operation on a model may require preconditions:

~~~text
operation confirmOrder(order):
    require order.status == DRAFT
    require order.lines is not empty
    set order.status = CONFIRMED
~~~

Preconditions ensure an operation executes only when the model is in an appropriate state. Afterward, postconditions and invariants must continue to hold.

### 11.3. Atomicity During Updates

If an operation modifies multiple elements to preserve an invariant, changes must be applied in a way that avoids leaving the model in a half-updated state. Depending on the architecture, use transactions, copy-and-commit, or validate proposed changes before persisting.

For instance, when transitioning an order to `CONFIRMED`, the system must validate line items and totals before saving the new status. If updating the status succeeds while writing line items fails, the model can fall into an invalid state.

### 11.4. Incremental Validation

For large models, re-validating the entire model after every edit can be slow. Incremental validation re-evaluates only constraints affected by the modified element and its dependents.

To do this, the system must know:

- Which constraints read which properties.
- Which elements depend on which elements.
- Which edits invalidate prior validation results.
- When global checks must be re-run.

Incremental validation improves editor responsiveness, though it increases dependency-management complexity. For small DSLs, re-running the full validator is often simple and fast enough.

## 12. Model Constraints in Tools and Frameworks

### 12.1. UML and OCL

In UML, a meta-model or class model can describe classes, attributes, associations, and multiplicities. OCL adds conditions such as invariants, preconditions, and postconditions.

For example, an `Account` class can have a `balance` attribute and an invariant requiring a non-negative balance. A `withdraw(amount)` operation has preconditions that the withdrawal amount is positive and does not exceed the balance.

### 12.2. Eclipse Modeling Framework (EMF)

EMF uses Ecore to describe meta-models. Models created under Ecore can be checked for structural constraints and declared or implemented constraints. Within the EMF ecosystem, OCL can be used to add constraint expressions to models.

Concepts like `EClass`, `EAttribute`, `EReference`, multiplicity, and containment support structural definitions. More complex business constraints can be placed in validators or OCL expressions depending on architecture.

### 12.3. JSON Schema and Declarative Configurations

If a DSL uses JSON or YAML, JSON Schema can check data structures such as required fields, types, enums, numeric bounds, and object/array layouts.

Abbreviated JSON Schema example:

~~~json
{
  "type": "object",
  "required": ["id", "quantity"],
  "properties": {
    "id": { "type": "string", "minLength": 1 },
    "quantity": { "type": "integer", "minimum": 1 }
  }
}
~~~

Schemas suit structural and value constraints expressible by schema rules. Rules depending on multiple objects, symbol resolution, state, or external data usually require a dedicated validator.

### 12.4. Constraint Solvers

For problems requiring finding a configuration that satisfies many conditions or proving satisfiability, constraints can be encoded as SAT/SMT or passed to a constraint solver.

For example, a scheduling system may need to assign times to tasks such that:

- No two tasks sharing an exclusive resource run concurrently.
- Each task falls within its allowed time window.
- Dependencies execute in proper order.
- Total duration does not exceed the deadline.

A constraint solver can find a solution or prove no solution exists in the represented model. This differs from a typical validator, which mainly checks an existing model instance.

## 13. Common Mistakes

1. **Relying solely on grammar:** valid syntax does not guarantee the model is meaningful or satisfies business rules.
2. **Stuffing every condition into the meta-model:** rules depending on state or multiple elements need separate constraints.
3. **Setting multiplicities too tightly:** can accidentally forbid valid intermediate states such as a draft order with no line items.
4. **Failing to define context:** uniqueness constraints must state whether uniqueness holds per module, per project, or system-wide.
5. **Duplicating rules across multiple places:** parser, UI, and runtime may produce conflicting results if each validates independently.
6. **Failing to distinguish errors from warnings:** a model may be valid yet have a suspicious configuration; severity must reflect the actual level.
7. **Reporting errors without locations:** users struggle to locate the offending element.
8. **Unsafe auto-fixes:** validators should not guess missing business data.
9. **Ignoring runtime state:** a statically valid model may still fail to execute due to live data or permissions.
10. **Not testing constraints:** new rules can break old model instances or produce false positives.

## 14. Testing Model Constraints

A constraint needs test cases for both when the condition holds and when it fails.

### 14.1. Positive and Negative Cases

For `PositiveQuantity`:

| Input | Expected result |
|---:|---|
| 1 | Valid |
| 2 | Valid |
| 0 | Invalid |
| -1 | Invalid |

For `ConfirmedOrderHasLines`:

| Status | Line count | Expected result |
|---|---:|---|
| DRAFT | 0 | Valid |
| DRAFT | 1 | Valid |
| CONFIRMED | 0 | Invalid |
| CONFIRMED | 1 | Valid |

### 14.2. Boundary Tests

Boundary-value testing is especially important for numeric constraints:

- One unit below the limit.
- Exactly at the limit.
- One unit above the limit.
- Negative values.
- `null` or `undefined` if permitted by the type.
- Very large values or values exceeding representational limits.

### 14.3. Cross-Reference Tests

Testing references:

- Existing target.
- Nonexistent target.
- Target deleted after the reference was created.
- Reference pointing to the wrong element kind.
- Duplicate names in different namespaces.
- Missing imports or alias conflicts.

### 14.4. Regression Tests

Save representative model instances as fixtures. When the meta-model or constraints change, re-run the validator on these fixtures to catch whether new rules invalidate legacy documents.

If a constraint change is an intentional business change, document the migration or model version.

## 15. Process for Designing and Implementing Constraints

The following process can be applied:

1. **Identify model concepts:** list elements, attributes, relationships, and states.
2. **Describe validity conditions:** write rules in domain terms; each rule should have a clear meaning.
3. **Classify constraints:** structural, multiplicity, type, value, uniqueness, reference, invariant, or operation condition.
4. **Choose application level:** meta-model, model instance, cross-model, or runtime state.
5. **Choose representation:** multiplicity, type system, OCL, schema, declarative expressions, or validator code.
6. **Determine evaluation timing:** parse, model validation, semantic analysis, pre-execution, or runtime.
7. **Design diagnostics:** error code, severity, location, message, and fix suggestions.
8. **Integrate into toolchain:** share the same rule set across CLI, editor, CI, and runtime where appropriate.
9. **Write tests:** positive, negative, boundary, cross-reference, and regression cases.
10. **Manage changes:** version constraints, assess impact on legacy models, and provide migrations if needed.

A good constraint has a clear name, concrete context, readable expression, defined checking time, and helpful error message. If a condition is too complex to express or test, it may signal that the model or responsibility boundaries need reconsideration.

## 16. Conclusion

Model constraints define the conditions that a DSL model must satisfy beyond basic syntactic structure. They can express multiplicities, types, value ranges, uniqueness, referential integrity, invariants, and operation pre/postconditions. Constraints can apply to the meta-model, model instances, or runtime state, depending on the rule's content.

In a DSL architecture, the grammar defines how to write, the meta-model defines the abstract structure, and constraints determine which structures and data are accepted. Expressing rules clearly, evaluating them at the right stages, and supplying consistent diagnostics catch errors early, safeguard domain semantics, and keep the DSL easy to use, test, and maintain.
