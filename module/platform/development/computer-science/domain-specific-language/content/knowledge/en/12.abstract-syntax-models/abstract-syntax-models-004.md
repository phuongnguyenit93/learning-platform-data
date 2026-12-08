# Element Multiplicity in Abstract DSL Models

## Learning Objectives

After this lesson, learners will be able to:

- Explain the meaning of multiplicity (or cardinality) in the abstract model of a DSL.
- Read and interpret lower and upper bounds such as `0..1`, `1`, `0..*`, and `1..*`.
- Distinguish the multiplicity of an attribute or relationship from the total number of objects of a class.
- Determine when a value is required, optional, single, or a collection.
- Distinguish multiplicity from data type, ordering, and element uniqueness.
- Map multiplicity in the abstract model to DSL syntax and model validity checking.
- Design multiplicity constraints aligned with domain rules and language extensibility.

## 1. What Is Multiplicity in an Abstract Model?

An abstract model (or abstract syntax model) describes the concepts a DSL represents and the relationships between them. A model can include classes, types, attributes, references, and constraints. It focuses on the structural meaning of a DSL program, independent of whether users write text, use visual symbols, or interact via a UI.

An important question in modeling is: **how many values or links is each object allowed to have for a given attribute or relationship?** Multiplicity answers this question by specifying the minimum and maximum allowed counts.

For example, in a sales domain:

- An Order must belong to exactly one Customer.
- An Order must have at least one OrderLine.
- An Order may have no Payment transactions yet or multiple transactions.
- An Order may or may not have a delivery note.

These rules can be expressed using multiplicity:

| Attribute/relationship of Order | Multiplicity | Meaning |
|---|---:|---|
| customer | 1 | Must have exactly one customer |
| lines | 1..* | Must have at least one line item |
| payments | 0..* | May have zero or more transactions |
| deliveryNote | 0..1 | May have zero or one note |

Multiplicity enables the model to express important structural limits right where an attribute or relationship is declared. As a result, DSL tools can detect a model that is missing a required part or contains too many values.

## 2. Cardinality and Multiplicity

In software modeling, the two terms `cardinality` and `multiplicity` are often used nearly interchangeably to refer to element counts. Usage can differ across tools or modeling methodologies:

- **Multiplicity** usually emphasizes the allowed range of counts on an attribute or relationship end, such as `0..1` or `1..*`.
- **Cardinality** is often used to refer to the actual number of elements in a set or the number of instances in a relationship.

In this lesson, multiplicity is the rule declared by the model limiting the count; cardinality is the actual number of elements present in a concrete value or link. For example, the multiplicity of `lines` is `1..*`, whereas the current cardinality of the `lines` list in a specific order might be 3.

This distinction helps avoid confusing **allowed bounds** with **currently existing count**. An attribute with multiplicity `1..*` does not mean every object always has the same number of elements; it only requires each valid object to have at least one element.

## 3. Lower and Upper Bounds

Multiplicity is typically written in the form:

~~~text
lowerBound .. upperBound
~~~

Where:

- **Lower bound** is the minimum number of elements that must be present.
- **Upper bound** is the maximum number of elements allowed.
- An asterisk (`*`) usually denotes an unbounded upper limit.

Examples:

| Multiplicity | Lower bound | Upper bound | Meaning |
|---|---:|---:|---|
| 0..1 | 0 | 1 | Zero or one |
| 1 | 1 | 1 | Exactly one |
| 0..* | 0 | Unbounded | Zero or more |
| 1..* | 1 | Unbounded | At least one |
| 2..5 | 2 | 5 | From two to five |
| 3..3 | 3 | 3 | Exactly three |

Some tools allow writing `1` instead of `1..1`. Other tools may use custom syntax, such as `?` or `*` in collection declarations. When reading a model, understand the meaning of lower and upper bounds rather than relying solely on notation.

### 3.1. Lower Bound of 0: Optional Elements

If the lower bound is 0, an object may have no value or link for that property.

For example, an Order might not yet have a tracking code assigned:

~~~text
Order
  trackingCode: String [0..1]
~~~

A newly created order may not have a `trackingCode`. Once the carrier picks it up, this field can be assigned a value.

### 3.2. Lower Bound of 1: Required Elements

If the lower bound is 1, a valid object must have at least one value or link.

For example, an OrderLine must reference exactly one Product:

~~~text
OrderLine
  product: Product [1]
~~~

A line item without a product makes no sense in a sales domain, so multiplicity `1` expresses a mandatory rule.

### 3.3. Upper Bound of 1: At Most One Element

An upper bound of 1 caps the count at one. When the lower bound is 0, the attribute may be absent; when the lower bound is 1, the attribute must have exactly one value.

### 3.4. Unbounded Upper Limit

When the upper bound is `*`, the model places no fixed limit on the number of elements. That does not mean the real system can store infinitely many elements. Databases, memory, performance, policies, and operational limits may still impose their own thresholds.

### 3.5. Lower and Upper Bounds Must Be Consistent

A valid multiplicity must have a non-negative lower bound and an upper bound not less than the lower bound. For example, `3..5` is valid; `5..3` is invalid. If `*` is used as the upper bound, it represents unbounded according to model convention.

## 4. Distinguishing Attribute Multiplicity from Object Count

This is a common point of confusion when reading class models or domain models.

Suppose there is a `Customer` class and an `Order` class. A multiplicity of `0..*` at the `Order` end of a `Customer–Order` relationship usually means **each Customer may be linked to zero or many Orders**. It does not mean the system can only create at most one customer or that the total number of orders in the system is capped.

Multiplicity at each relationship end should be read with respect to an object at the opposite end:

~~~text
Customer  1  <--------  0..*  Order
~~~

This can be interpreted as:

- Each `Order` is associated with exactly one `Customer`.
- Each `Customer` may have zero or more `Order`s.

Multiplicity describes the number of links allowed from a single object in the context of that relationship. It does not directly describe the total number of instances of a class in the entire system.

### 4.1. Multiplicity of Attributes

An attribute can store a single value or multiple values:

~~~text
Customer
  name: String [1]
  email: String [0..1]
  phoneNumbers: String [0..*]
~~~

In this example, `name` must have exactly one value; `email` may have zero or one value; `phoneNumbers` is a collection that may be empty or contain multiple phone numbers.

### 4.2. Multiplicity of Relationships

A relationship describes links between objects:

~~~text
Order
  customer: Customer [1]
  lines: OrderLine [1..*]
  payments: Payment [0..*]
~~~

Here, `customer`, `lines`, and `payments` are references to other objects. Multiplicity indicates how many objects an `Order` may or must link to in each role.

## 5. Common Multiplicity Patterns in DSL Models

### 5.1. One-to-One

An object on one side links to at most one object on the other side, and vice versa, according to the chosen bounds.

For example, in a hypothetical system, each Personal Profile has exactly one Login Account and each Login Account belongs to exactly one Personal Profile:

~~~text
Profile.account: Account [1]
Account.profile: Profile [1]
~~~

A one-to-one relationship must be clearly specified at both ends. If one end is `0..1`, the corresponding object can exist without the link.

### 5.2. One-to-Many

One object can link to multiple other objects, while each object on the "many" side belongs to only one object on the "one" side.

Example:

~~~text
Customer.orders: Order [0..*]
Order.customer: Customer [1]
~~~

A customer may have no orders yet or many orders; each order belongs to exactly one customer.

### 5.3. Many-to-Many

An object on each side can link to multiple objects on the other side.

For example, a Student can enroll in multiple Courses and a Course can have multiple Students:

~~~text
Student.courses: Course [0..*]
Course.students: Student [0..*]
~~~

If the relationship carries its own data such as registration date, grade, or status, it should be modeled as an association class, such as `Enrollment`:

~~~text
Student.enrollments: Enrollment [0..*]
Course.enrollments: Enrollment [0..*]
Enrollment.student: Student [1]
Enrollment.course: Course [1]
Enrollment.registeredAt: DateTime [1]
~~~

This makes it possible to represent the attributes and lifecycle of the enrollment relationship itself.

## 6. Multiplicity and Data Types

Data type and multiplicity are two distinct dimensions:

- **Data type** tells what kind of value is involved, such as `String`, `Integer`, `Date`, or `Customer`.
- **Multiplicity** tells how many values of that type are allowed or required to appear.

Example:

~~~text
email: String [0..1]
tags: String [0..*]
quantity: Integer [1]
~~~

`email` has type `String` and at most one value; `tags` has multiple `String` values; `quantity` has exactly one `Integer` value.

Do not confuse a collection-typed attribute with attribute multiplicity. For example, declaring `tags: List<String>` already states the value's type is a list of strings, yet it still needs to be specified whether the list may be empty, whether there is a maximum element count, and whether duplicates are allowed.

### 6.1. Optional Is Not Equivalent to an Empty Collection

The following two cases can differ:

- An optional attribute has no value.
- A collection attribute exists but has zero elements.

Example:

~~~text
middleName: String [0..1]
phoneNumbers: String [0..*]
~~~

`middleName` can be absent; `phoneNumbers` can be an empty collection. In an implementation, absence may be represented by `null`, `Optional`, an omitted JSON field, or another mechanism. An empty collection is usually represented by a list or set of size 0.

Do not conflate these two states if the domain needs to distinguish "not provided" from "a list was provided, currently containing no elements."

### 6.2. Optional and Null Values

Multiplicity `0..1` does not mandate implementation via `null`. It simply specifies that a value may be absent. A type system can represent it using `Optional<T>`, a nullable type, or another construct.

If `null` is used, define whether `null` means unknown, not provided, not applicable, or deleted. These meanings are not always identical.

### 6.3. Collection Types and Multiplicity

Common collection types:

| Collection type | Duplicates allowed? | Order preserved? | Example usage |
|---|---|---|---|
| Set | No | Usually no | Set of access permissions |
| Bag / Multiset | Yes | Not necessarily | Items that can repeat |
| Sequence / List | Yes | Yes | Steps in a workflow |
| Ordered Set | No | Yes | Ordered list of unique codes |

Multiplicity specifies the number of elements, while the collection type further specifies element organization and rules.

## 7. Ordering and Uniqueness Are Not Multiplicity

A model with multiplicity `1..*` still does not state whether elements may repeat or whether order matters.

### 7.1. Uniqueness

If a collection is unique, the same element cannot appear multiple times according to the model's equality definition. If not unique, elements may repeat.

Examples:

- `roles` may be a unique set because a person does not need the same role repeated multiple times.
- `orderLines` may allow two lines referencing the same product if they differ in price, promotion, or note.

Define whether "duplicate" means identical object identity, identical value, or identical full contents. For objects with identity, two distinct objects may have identical attributes and still not be the same element.

### 7.2. Ordering

If a collection is ordered, element position carries meaning. For example, steps in an approval workflow must maintain execution order. If a collection is unordered, tools should not assume the first or last element has special significance.

### 7.3. Combining Multiplicity, Ordered, and Unique

A model can describe these orthogonal properties:

~~~text
approvalSteps: ApprovalStep [1..*]
  ordered = true
  unique = true

requiredPermissions: Permission [1..*]
  ordered = false
  unique = true

lineItems: Product [0..*]
  ordered = true
  unique = false
~~~

The property names above are illustrative notation. An actual modeling language or DSL tool may represent `ordered` and `unique` differently.

## 8. Representing Multiplicity in an Abstract Model

An abstract model can be represented by a class diagram, metamodel, data structure, or object model. An attribute declaration typically consists of name, type, and count bounds.

Domain model example:

~~~text
class Order {
    id: OrderId [1]
    customer: Customer [1]
    lines: OrderLine [1..*]
    payments: Payment [0..*]
    note: String [0..1]
}

class OrderLine {
    product: Product [1]
    quantity: PositiveInteger [1]
    unitPrice: Money [1]
}
~~~

This model states:

- Each `Order` has exactly one `id` and one `customer`.
- Each `Order` has at least one `OrderLine`.
- Each `Order` may have zero or more `Payment`s.
- `note` may be absent.
- Each `OrderLine` must reference a `Product`, and have `quantity` and `unitPrice`.

### 8.1. Multiplicity in Class Models

In UML, multiplicity is typically written on an attribute or at the end of a relationship, such as `1`, `0..1`, `0..*`, and `1..*`. With binary associations, multiplicity must be read at the appropriate link end.

Example:

~~~text
Customer "1" -------- "0..*" Order
~~~

Reading from the `Order` side: each `Order` is attached to exactly one `Customer`. Reading from the `Customer` side: each `Customer` is linked with zero or more `Order`s.

### 8.2. Multiplicity in Metamodels

A metamodel describes the structure of models created with a DSL. For example, the metamodel of a rule DSL might have classes `Rule`, `Condition`, and `Action`:

~~~text
Rule
  name: Identifier [1]
  conditions: Condition [1..*]
  actions: Action [1..*]
  description: String [0..1]
~~~

Each `Rule` must have a name, at least one condition, and at least one action; description is optional. When a user writes a rule without any action, the resulting model violates multiplicity and must be rejected or require completion.

### 8.3. Containment and References

A metamodel may distinguish containment relationships from ordinary references:

- Containment indicates that a child object belongs to the parent's ownership structure.
- An ordinary reference links to another object without necessarily owning its lifecycle.

For example, a `Rule` may contain `Condition` and `Action` nodes. Yet a `Rule` may reference a domain type or shared schema without owning it.

Multiplicity still must be declared for both containment and references. Whether a relationship is containment does not automatically determine the element count.

## 9. Mapping Multiplicity from DSL Syntax to the Model

Concrete syntax is how users write or interact with the DSL. The abstract model stores the structure and meaning after parsing. The two must agree on element counts.

Suppose a DSL has the syntax:

~~~text
rule "free_shipping" {
    when order.total >= 500000
    then order.shipping_fee = 0
}
~~~

The abstract model might be:

~~~text
Rule
  name: String [1]
  condition: Expression [1]
  action: Action [1]
~~~

Here, the grammar requires exactly one name, one condition, and one action; the metamodel likewise requires multiplicity `1` for the three corresponding attributes.

If the DSL allows multiple conditions:

~~~text
rule "priority_shipping" {
    when order.total >= 500000
    and customer.level == "gold"
    and order.destination == "domestic"
    then order.shipping_fee = 0
}
~~~

The metamodel can use:

~~~text
Rule
  conditions: Expression [1..*]
  action: Action [1]
~~~

A rule must have at least one condition, may have many conditions, and has only one primary action.

### 9.1. Grammar Repetition and Multiplicity

If the grammar permits one or more elements:

~~~text
conditionList ::= condition { "and" condition }
~~~

then the corresponding multiplicity is typically `1..*`. If the grammar permits zero or more:

~~~text
conditionList ::= { condition }
~~~

then the multiplicity is typically `0..*`.

Specific notation depends on the EBNF variant, but the principle is that the number of occurrences allowed in the grammar should align with the bounds of the model.

### 9.2. Syntax and Model Do Not Have to Match Identically

Syntax may use brackets or commas to represent a collection, whereas the model simply stores a list of objects. Conversely, the model may have attributes that are system-generated or defaulted without the user writing them directly.

For example, if each `Rule` automatically gets a tool-assigned ID, the metamodel may specify `id [1]` even though the source syntax has no `id` field. This is a system-generated value, not a missing element in the DSL source.

### 9.3. When Grammar and Metamodel Mismatch

Two common discrepancies occur:

- The grammar allows an empty list while the metamodel requires at least one element.
- The grammar requires a component while the metamodel allows it to be absent.

A mismatch can cause the parser to produce an invalid model, or allow users to write syntax accepted by the parser only to be rejected by the validator. Decide clearly which layer is responsible for checking and where error messages should appear.

## 10. Checking Multiplicity and Model Validity

After the parser creates the abstract model, the validator can check element counts.

For an attribute with lower bound `L` and upper bound `U`, the current count `n` is valid when:

~~~text
L <= n <= U
~~~

If `U` is `*`, only `n >= L` needs to be checked.

Examples:

| Attribute | Multiplicity | Current count | Result |
|---|---:|---:|---|
| Rule.name | 1 | 1 | Valid |
| Rule.conditions | 1..* | 0 | Invalid |
| Rule.actions | 1..* | 2 | Valid |
| Order.payments | 0..* | 0 | Valid |
| Order.note | 0..1 | 2 | Invalid |

### 10.1. Check During Parsing or During Model Validation?

Some count constraints can be enforced by the grammar. For instance, if the grammar requires an expression after `=`, the parser cannot produce an assignment missing an expression.

Other constraints are better suited to a model validator, especially when:

- The model is constructed from multiple sources.
- Elements are added via API or visual interface.
- Counts depend on configuration or schema.
- Errors need to be reported in terms of model concepts rather than source characters.

Multiplicity can be checked across multiple layers to protect different boundaries, but contradictory error messages should be avoided.

### 10.2. Timing of Checks

Multiplicity can be checked:

- While the user is authoring the DSL for early feedback.
- After parsing to verify the AST/metamodel.
- When saving the model to a repository.
- Before execution or code generation.
- When runtime data is loaded or modified.

For static structural rules, earlier checking makes fixing errors easier for users. For dynamic data, re-checking at time of use is still necessary.

### 10.3. Error Messages Should State Bounds

Good error messages specify which attribute failed, the expected count, and the actual count.

Example:

~~~text
Rule "free_shipping" is invalid:
  conditions requires at least 1 element but currently has 0.
  Add a condition after the when keyword.
~~~

Or:

~~~text
Order "ORD-204" may have at most 1 deliveryNote,
but the model currently has 2 values.
~~~

Domain-oriented messages help authors understand what to fix rather than seeing only a generic data-type error.

## 11. More Complex Count Constraints

Basic multiplicity only bounds the count of a single attribute or relationship. Many domain rules require coordinating multiple attributes or depending on conditions.

### 11.1. Exactly-One-of-Many Constraint

Suppose a delivery method requires exactly one of two pieces of information: a street delivery address or a pickup point.

Each individual attribute can have multiplicity `0..1`:

~~~text
Delivery
  address: Address [0..1]
  pickupPoint: PickupPoint [0..1]
~~~

However, those two multiplicities alone do not guarantee exactly one value is present. They permit both to be absent or both to be present.

An additional constraint is needed:

~~~text
exactlyOne(address, pickupPoint)
~~~

This constraint illustrates an additional semantic rule. Actual tools may use OCL, a constraint language, or validator code.

### 11.2. Conditional Constraints

For example, if an order has status `SHIPPED`, it must have at least one tracking code:

~~~text
if order.status == SHIPPED
then order.trackingCodes.size >= 1
~~~

The multiplicity of `trackingCodes` can be `0..*` because before shipping the list may be empty. The conditional rule enforces having elements once the state changes.

### 11.3. Aggregate Count Constraints

An order might limit line items to at most 100:

~~~text
order.lines.size <= 100
~~~

This can be expressed directly via multiplicity `1..100` if the limit always applies. If the limit varies by customer tier or policy, a context-aware validator is needed.

### 11.4. Constraints Between Relationship Ends

In a bidirectional relationship, link counts must stay consistent. If `Order.customer` points to `Customer A`, then `Customer A.orders` must reflect that `Order` if the model maintains both ends of the reference.

A model must specify whether one end is the source of truth or both ends are updated synchronously. Otherwise, inconsistent relationships can arise.

### 11.5. Multiplicity and Unique Keys

Multiplicity `1..*` does not guarantee distinct elements. If a list must have no duplicates, add a uniqueness rule. If each element must have a unique code, add a uniqueness constraint on the identifier attribute.

For example, a `Rule` may have `1..*` conditions and require each condition to have its own ID. Count and uniqueness are two independent constraints.

## 12. Implementing Multiplicity in DSL Tooling

### 12.1. Storing Lower and Upper Bounds in the Metamodel

A tool can represent multiplicity as two integers:

~~~text
Multiplicity {
    lowerBound: Integer
    upperBound: Optional<Integer>
}
~~~

An absent `upperBound` value can represent unbounded. Some frameworks use a sentinel value such as `-1` for an unbounded upper limit; follow the framework's convention consistently.

Examples:

~~~text
Multiplicity(0, 1)
Multiplicity(1, 1)
Multiplicity(0, unbounded)
Multiplicity(1, unbounded)
~~~

### 12.2. Count Validation Function

Pseudocode:

~~~text
function validateMultiplicity(values, lower, upper):
    count = size(values)

    if count < lower:
        return error("Too few elements")

    if upper is bounded and count > upper:
        return error("Too many elements")

    return success
~~~

For single-valued attributes, the count can be normalized to `0` or `1` depending on whether a value exists. For collections, use the current size.

### 12.3. Checking Input Before Constructing the Model

A parser can detect missing required elements directly in syntax. However, if a model is built via an API, the validator must re-check before saving or executing.

Do not rely solely on the UI to enforce multiplicity. APIs, importers, plugins, or generated code can also create models; every entry path must follow the same rules.

### 12.4. Supporting Form and Editor Generation

Multiplicity can help tools auto-generate user interfaces:

- `1`: display a required single field.
- `0..1`: display an optional single field.
- `0..*`: allow an empty list and adding multiple items.
- `1..*`: require at least one item.
- `2..5`: limit how many items can be added.

Editors can use the lower bound to warn when items are missing and the upper bound to disable the add button. However, the UI only assists the experience; model-side validators must still enforce the rules.

## 13. Comprehensive Example: Approval Workflow DSL Model

Suppose a DSL describes a purchase-request approval workflow. The abstract model consists of `Process`, `Step`, `Approver`, and `Condition`.

~~~text
Process
  name: Identifier [1]
  steps: Step [1..*]
  description: String [0..1]

Step
  name: Identifier [1]
  approvers: Approver [1..*]
  conditions: Condition [0..*]
  timeout: Duration [0..1]

Approver
  role: Role [1]

Condition
  expression: BooleanExpression [1]
~~~

Interpretation:

- Each `Process` has exactly one name.
- Each `Process` must have at least one `Step`.
- `Description` may be omitted.
- Each `Step` must have at least one `Approver`.
- A `Step` may have no extra conditions or multiple `Condition`s.
- `Timeout` is optional.
- Each `Condition` must contain exactly one condition expression.

### 13.1. Illustrative DSL Syntax

~~~text
process "purchase_approval" {
    step "manager_review" {
        approvers: [role("manager")]
        conditions: [
            request.amount > 10000000,
            request.category == "equipment"
        ]
        timeout: 2 days
    }
}
~~~

The parser can construct a `Process` with one `Step`. The `Step` has one `Approver`, two `Condition`s, and one `Timeout`.

### 13.2. Invalid Models

| Case | Violated rule |
|---|---|
| `Process` without `Step` | `steps` requires `1..*` |
| `Step` without `Approver` | `approvers` requires `1..*` |
| `Step` with two timeout values | `timeout` allows only `0..1` |
| `Condition` without `expression` | `expression` requires `1` |
| `Process` with two names | `name` allows only `1` |

### 13.3. Where Multiplicity Rules Alone Are Insufficient

A model can satisfy multiplicity and still be business-invalid:

- Two `Step`s with the same name if names must be unique within a `Process`.
- An `Approver` referencing a nonexistent `Role`.
- Two `Condition`s contradicting each other.
- Negative `timeout`.
- A workflow with no path to a terminal state.

These cases require additional semantic constraints. Multiplicity is one part of structural validity, not the entire definition of a valid model.

## 14. Common Design Mistakes

### 14.1. Using `0..*` for Every Collection Attribute

This is easy to write, yet it can allow meaningless states in the model. If a `Rule` must have actions, `actions` should be `1..*` rather than `0..*`.

### 14.2. Using `1` When Optionality Is Needed in Practice

If a field is not yet available in the early stage of an object's lifecycle, multiplicity `1` can make object creation impossible or force dummy values. Model timing and states accurately.

### 14.3. Confusing `0..1` with `0..*`

`0..1` allows zero or one value; `0..*` allows zero or more. The two rules produce different editor, API, and validator behaviors.

### 14.4. Allowing Empty Lists When Business Rules Require Elements

An empty collection may be valid as a data structure yet invalid in the domain. Choose lower bounds based on real rules.

### 14.5. Thinking Multiplicity Guarantees Uniqueness

`1..*` only ensures at least one element. It does not prevent duplicate elements. Add a uniqueness constraint or use an appropriate collection type.

### 14.6. Thinking Multiplicity Determines Order

`0..*` says nothing about which element comes first. If order affects meaning, model `ordered` explicitly or use a sequence.

### 14.7. Inconsistency Between Model and Grammar

If the grammar permits zero conditions while the metamodel requires at least one condition, users can write syntax accepted by the parser yet rejected by the validator. Synchronize bounds or clearly explain the checking phases.

### 14.8. Neglecting Data Created via API or Import

A model can be constructed without going through the DSL parser. If multiplicity is only checked in the grammar, other model-creation paths can introduce bad data into the system. Validators must be applied at appropriate boundaries.

## 15. Guide to Choosing Multiplicity

When designing an attribute or relationship, ask in turn:

1. Can a valid object lack this value?
2. If yes/no, what is the minimum count?
3. Is there a fixed maximum limit?
4. Is the value a single attribute or a collection?
5. Does the collection allow duplicates?
6. Does element order carry meaning?
7. Does the count depend on object state or type?
8. Are additional cross-attribute or uniqueness constraints needed?
9. Does the DSL grammar allow the exact counts required by the metamodel?
10. When will the validator report errors and which location will it point to?

Some suggestions:

| Domain requirement | Typically suitable multiplicity |
|---|---|
| Every order must have one customer | 1 |
| Every order has at least one line item | 1..* |
| A customer may not have placed any orders yet | 0..* |
| Tracking code only exists after shipment | 0..1, with state constraint |
| A workflow needs two to five approvers | 2..5 |
| A configuration may lack a description | 0..1 |
| An expression can have many arguments, including none | 0..* |

These are situational suggestions, not fixed rules for every domain. Confirm with domain experts and real cases before locking in multiplicities.

## 16. Changing Multiplicity and Model Compatibility

Multiplicity is part of the structural contract. Changing it can affect data, syntax, APIs, editor tools, and existing DSL programs.

### 16.1. Relaxing the Lower Bound

Changing `1` to `0..1` allows models to omit a previously required value. This is usually a structural relaxation, yet consuming applications may assume the value is always present and will need to handle absence.

### 16.2. Tightening the Lower Bound

Changing `0..1` to `1` or `0..*` to `1..*` makes some existing models invalid. You must define how to backfill data, supply default values, or run a migration process.

### 16.3. Relaxing the Upper Bound

Changing `0..1` to `0..*` allows multiple elements. APIs may need to switch from a single value to a collection; the grammar may need to support lists.

### 16.4. Tightening the Upper Bound

Changing `0..*` to `0..1` or `1..*` to `1` can invalidate old data containing multiple elements. Rules are needed for selecting an element, merging data, or reporting errors.

### 16.5. Safe Change Process

- Identify models and documents currently using the attribute.
- Find DSL sources whose element counts will become invalid.
- Assess impact on AST, APIs, schemas, and editors.
- Design data migration steps if needed.
- Update grammar, validator, and examples.
- Record model version and migration guidelines.

Do not alter multiplicity just to make the parser easier to write if doing so distorts domain rules.

## 17. Self-Check Exercises

### Exercise 1: Reading Multiplicity

A model contains:

~~~text
Course
  title: String [1]
  assistants: Person [0..*]
  mainTeacher: Person [1]
  room: Room [0..1]
  lessons: Lesson [1..*]
~~~

Explain the valid counts for each attribute. Give one valid model example and one invalid example.

### Exercise 2: Distinguishing Multiplicity from Object Count

`Customer` has multiplicity `0..*` at the `Order` end of its relationship. Explain whether this rule applies to each `Customer` or the total number of `Order`s across the entire system.

### Exercise 3: Choosing Multiplicity for a Workflow

An approval workflow has a required name, an optional description, at least one step, and each step can have multiple approvers. Propose multiplicities for each attribute and explain why.

### Exercise 4: Distinguishing Optional from Empty Collection

Compare `middleName: String [0..1]` with `phoneNumbers: String [0..*]`. Explain when absence and emptiness need to be distinguished in the domain.

### Exercise 5: Combining Multiplicity and Uniqueness

A `roles` list has multiplicity `1..*`. Explain why the same role could still appear multiple times and propose an additional constraint to prevent it.

### Exercise 6: Finding Missing Constraints

A `Delivery` has `address [0..1]` and `pickupPoint [0..1]`. Business rules require choosing exactly one of the two. State which states the current multiplicities allow and propose a supplementary constraint.

### Exercise 7: Mapping Grammar to Metamodel

A grammar contains:

~~~text
argumentList ::= expression { "," expression }
~~~

Determine the corresponding multiplicity of `arguments` in the metamodel. If changed to:

~~~text
argumentList ::= [ expression { "," expression } ]
~~~

how do the count bounds change?

### Exercise 8: Evaluating a Model Change

An `approvers` attribute is changed from `1..*` to `0..*`. Analyze the impact on model validity, editing UI, validator, and existing DSL programs.

## Conclusion

Multiplicity determines the minimum and maximum number of values or links an attribute or relationship in an abstract model is permitted to have. Lower and upper bounds express required, optional, single, and collection elements. Multiplicity must be distinguished from data types, system-wide object counts, ordering, and uniqueness. When designing a DSL, concrete grammar and metamodel must align on occurrence counts; validators must check structural bounds alongside more complex domain constraints. Changing multiplicity should also be treated as changing a model contract because it can affect data, APIs, syntax, and existing DSL programs.
