# Relationships Between Concepts

A domain model describes the important concepts in a field and how they relate to one another. In an e-commerce system, concepts might include Customer, Order, Product, and Payment. Simply listing these concepts is not enough: we need to know how a customer places an order, what order lines an order contains, which product each order line references, and how payments attach to an order.

**Relationships between concepts** express meaningful links in the problem domain. They state which object relates to which, each side's role, how many links are allowed, conditions that must hold, and sometimes the lifecycle of the related objects.

In designing a Domain-Specific Language (DSL), the relationship model forms the foundation for defining vocabulary and semantics. The DSL must let users describe relationships that are meaningful to the domain while enabling analyzers and execution engines to understand those constraints.

## 1. Why Model Relationships?

A model with only isolated concepts is like a list of nouns. Relationships connect them into a meaningful description of the domain.

For example, in a sales system:

- A Customer **places** an Order.
- An Order **includes** Order Lines.
- Each Order Line **points to** a Product.
- An Order **is paid by** one or more Payment transactions, depending on policy.
- An Employee **processes** an Order.

Verbs such as "places," "includes," "points to," "is paid by," and "processes" express different semantics. Merely drawing a line between concepts without explaining its meaning makes it hard for readers to tell what the link represents.

Modeling relationships helps:

1. Clarify how objects in the domain interact and depend on one another.
2. Determine the number and roles of participating objects.
3. Express business rules that the system must protect.
4. Provide a basis for designing data structures, APIs, classes, and behaviors.
5. Give the DSL consistent syntax and semantics when expressing links.

Relationships should originate from business understanding. Do not add a relationship just because two tables can be joined or because one class can hold a reference to another.

## 2. Components of a Relationship

When describing a relationship, at minimum you should identify its meaning, the participating parties, and each party's role. Depending on the domain, you may also need multiplicity, navigability, conditions, and lifecycle rules.

### 2.1. Participating Concepts

A relationship links two or more concepts. For example, the "places" relationship links Customer and Order.

In object-oriented modeling or UML, concepts are usually represented as classes. In a domain model, they may be called entities, value objects, actors, resources, or business concepts. The terminology depends on the modeling approach in use.

### 2.2. Relationship Name and Roles

A relationship name should express business meaning, usually using a verb or verb phrase.

Examples:

- Customer **places** Order.
- Order **belongs to** Customer.
- Order **contains** Order Line.
- Order Line **references** Product.

The two phrasings "Customer places Order" and "Order belongs to Customer" can describe the same link viewed from opposite sides. However, role names clarify each side's position in the relationship.

A relationship between two classes can have role names at both ends. In a relationship between Employee and Department, the Employee side's role might be "member," while the Department side's role is "managing unit." Roles are especially helpful when a class has multiple relationships to the same other class.

Vague names like "has," "relates to," or "uses" sometimes need to be replaced with more specific verbs. For instance, "Order has Product" does not tell whether products are referenced directly or through order lines, nor whether an order can contain the same product multiple times.

### 2.3. Multiplicity

Multiplicity indicates how many objects at one end of a relationship can or must be linked to an object at the other end.

Common UML notations:

| Notation | Meaning |
| --- | --- |
| `1` | Exactly one |
| `0..1` | Zero or one |
| `0..*` | Zero or many |
| `1..*` | At least one |
| `2..5` | Two to five |
| `*` | Many; usually understood as `0..*` |

For example, every Order must belong to exactly one Customer, while a Customer may have placed zero or many Orders. We describe this as:

- At the Customer end: `1` — each Order links to exactly one Customer.
- At the Order end: `0..*` — each Customer can link to zero, one, or many Orders.

Key point to remember: in UML, the number placed near an end of a relationship describes how many objects at that end can link to one object at the opposite end.

Another relationship is Order and Order Line. Each Order Line belongs to exactly one Order; a valid Order may require at least one Order Line. In that case, the Order side has multiplicity `1`, and the Order Line side can be `1..*`. If the system allows draft orders with no lines yet, the model should reflect that state—for instance, allowing `0..*` during the draft phase and enforcing a minimum of one line upon confirmation.

Multiplicity expresses cardinality bounds, but it is not always enough to describe the full business logic. It does not by itself state that an order must be confirmed before payment, or that a customer may place an order only when their account is active. Those conditions must be described using separate constraints or business rules.

### 2.4. Relationship Direction and Navigability

A relationship can be modeled as unidirectional or bidirectional.

- **Unidirectional:** from one concept, the other concept can be accessed along the defined direction.
- **Bidirectional:** the model allows traversal from both sides.

For example, Order holds a reference to Customer to identify who placed the order. If Customer does not need to traverse all of its orders through the object model, the relationship may only need navigation from Order to Customer. If a customer profile screen needs to list orders, the application can provide a dedicated query operation or model reverse navigation.

Navigability in the model does not necessarily change business meaning. Whether one class can access another is a software design decision; the relationship "customer places order" remains meaningful even if the source code holds a reference in only one direction.

With bidirectional relationships in object-oriented code, consistency between both sides must be maintained. If one side is added or removed without updating the other, the in-memory model can enter an inconsistent state. This can be addressed through a business method that coordinates changes, a synchronization mechanism, or choosing one side as the managing source.

## 3. Common Types of Relationships

In domain models and class models, several forms of relationships are common. Terminology can vary between UML, object-oriented design, and domain analysis methods, so read them according to the semantics used by the model.

### 3.1. Association

An association is a structural relationship indicating that objects are connected in the domain.

For example, Employee works in Department. Each Employee belongs to one Department, and a Department has many Employees. This relationship can have one-to-many multiplicity.

Association typically answers the question: "Which object does this object relate to, and in what role?"

Links may persist long-term or exist only for a period of time. If an employee transfers departments, the model might store only the current department, or it may need to store assignment history. This decision depends on business requirements.

### 3.2. Aggregation

Aggregation is a whole-part association with relatively weak ownership or grouping semantics. The part can still exist independently of the whole or be shared depending on the model.

For example, a Project Team aggregates several Employees. Employees still exist when the project team is dissolved and can join other teams.

In UML, aggregation is typically represented with a hollow diamond on the whole side. However, shared aggregation semantics in UML are fairly weak and do not by themselves fully specify lifecycle or sharing rules. Therefore, domain documentation should explain the intent clearly rather than relying solely on notation.

### 3.3. Composition

Composition is a whole-part relationship with stronger ownership constraints. The part belongs to one whole within the scope of the model, and its lifecycle typically depends on that whole.

For example, an Order Line is part of an Order. If an Order is deleted according to the business model, its Order Lines are typically removed or moved to the corresponding archived state as well. An Order Line has no independent meaning the way a Product does.

In UML, composition typically uses a filled diamond on the whole side. A part in composition usually belongs to at most one whole at a time.

Composition is a semantic decision about ownership and lifecycle. Do not use it merely because an object is stored in a table with a foreign key to another object. For example, a Product is referenced by an Order Line yet exists independently of the Order; therefore, the Order Line – Product relationship is usually an association, not composition.

### 3.4. Generalization and Specialization

Generalization describes an "is-a" (is a kind of) relationship. A general concept has specialized variants that inherit or extend shared characteristics.

Examples:

- Vehicle is a general concept.
- Car and Motorcycle are kinds of vehicles.
- Every Car is a Vehicle; every Motorcycle is also a Vehicle.

In UML, generalization is typically represented by a line with a hollow triangular arrowhead pointing toward the general class.

Do not confuse generalization with association. "Car is a Vehicle" is a classification relationship; "Car is registered by Owner" is an association. Using inheritance merely because two classes share a few attributes can create a hierarchy that does not reflect the domain. Check the substitution relationship: can an instance of the subclass be used wherever the superclass is expected while preserving valid meaning?

### 3.5. Dependency

Dependency describes when one element needs or uses another element to perform a task. It typically indicates a usage or design dependency, not necessarily a long-lived structural link between domain objects.

For example, an Invoice Service uses a Currency Formatter to generate invoice content. The Invoice Service depends on formatting capability, but does not necessarily own or store a Currency Formatter as part of domain data.

In UML, dependency is typically represented by a dashed line with an arrow. In code, dependency can appear via function parameters, method calls, or injected components.

### 3.6. Comparing Relationship Types

| Relationship Type | Primary Meaning | Example |
| --- | --- | --- |
| Association | Objects are linked in the domain | Customer places Order |
| Aggregation | Whole groups parts that can exist independently | Project Team aggregates Employees |
| Composition | Whole owns parts with strong lifecycle constraints | Order consists of Order Lines |
| Generalization | Classification "is a kind of" relationship | Car is a Vehicle |
| Dependency | One element uses or depends on another | Invoice Service uses Formatter |

These relationship types are not an exhaustive list for every modeling method. A domain may need concepts such as role inheritance, time-bounded links, causal relationships, or relationships between events. Use terminology suited to the method being applied and define its meaning clearly in documentation.

## 4. Cardinality Patterns Between Two Concepts

Multiplicity typically leads to four basic relationship forms when modeling data or objects.

### 4.1. One-to-One

An object on one side links to at most one or exactly one object on the other side, and vice versa.

Example: each Personal Profile is linked to one Login Account and each Login Account is linked to one Personal Profile. If both sides are mandatory, multiplicity is `1` at both ends. If a profile can exist without an account yet, the account end can be `0..1`.

Not every one-to-one pair needs to be split into two concepts. If two concepts always share the same lifecycle and there is no business reason to split them, they may belong to the same concept or structure. Splitting can be useful when access permissions, security, or lifecycles differ.

### 4.2. One-to-Many

One object on the first side links to many objects on the second side, while each object on the second side links to one object on the first side.

Example: one Customer places many Orders; each Order belongs to one Customer.

In a relational database, the foreign key is usually placed on the "many" table referencing the "one" table. However, storage is an implementation detail; business meaning must be established first.

### 4.3. Many-to-One

This is the same one-to-many relationship viewed from the side of the object on the "many" end.

Example: many Orders belong to one Customer. In an object model, each Order may hold a reference to one Customer.

When reading a model, inspect multiplicity at both ends rather than relying only on the label "one-to-many" or "many-to-one."

### 4.4. Many-to-Many

Many objects on each side can link to many objects on the other side.

Example: Students enroll in many Courses, and a Course has many enrolled Students. This is a many-to-many relationship.

In a relational database, this relationship is usually implemented with a join table. In a domain model, if enrollment carries attributes such as enrollment date, status, grade, or approver, consider creating a dedicated concept such as Enrollment instead of keeping a dataless link.

## 5. Relationships Can Carry Their Own Data and Rules

A relationship may start as a simple link. When the business needs to store attributes of the link itself, model it as a separate concept—often called an association class, association entity, or link entity depending on the methodology.

For example, Student and Course have a many-to-many relationship. Yet a specific enrollment has details such as:

- Enrollment date.
- Semester.
- Enrollment status.
- Final grade.
- Approver.

These attributes belong neither solely to Student nor solely to Course. They describe an Enrollment.

The model can be represented as:

~~~text
Student 1 ---- 0..* Enrollment 0..* ---- 1 Course

Enrollment
  - enrolledAt
  - semester
  - status
  - finalGrade
~~~

Each Enrollment links to exactly one Student and one Course; a Student has many Enrollments; a Course has many Enrollments. The original many-to-many relationship is decomposed into two one-to-many relationships through the Enrollment concept.

Similarly, in e-commerce, Order and Product can be linked via Order Line. Order Line stores quantity, unit price at the time of purchase, discount level, and other details. Creating the Order Line concept preserves historical semantics: a product's current price may change, but the unit price of a confirmed order must be saved as of the transaction time.

## 6. Expressing Relationships in a DSL

A domain-modeling DSL needs a readable, unambiguous, and checkable way to express relationships. Exact syntax depends on the language; the example below is a hypothetical DSL meant to illustrate the idea, not the standard syntax of any specific tool.

~~~text
entity Customer {
  id: CustomerId
  name: String
}

entity Order {
  id: OrderId
  status: OrderStatus
}

association places {
  Customer as customer [1]
  Order as orders [0..*]
}

composition contains {
  Order as order [1]
  OrderLine as lines [1..*]
}

association references {
  OrderLine as line [0..*]
  Product as product [1]
}
~~~

In this example, the multiplicity next to each end specifies how many objects at that end can link to one object at the opposite end:

- Each Order has exactly one Customer; each Customer can have `0..*` Orders.
- Each OrderLine belongs to exactly one Order; each Order has one or more order lines in the modeled state.
- Each OrderLine references exactly one Product; a Product can appear in many OrderLines.

A DSL may use keywords such as `association`, `composition`, or another syntax. What matters is that semantics are clearly defined: which end holds the multiplicity, what the roles are, whether the relationship is navigable, and what lifecycle constraints composition imposes.

### 6.1. Constraints Beyond Multiplicity

Multiplicity only defines link cardinality. Many rules must be described additionally:

~~~text
constraint ConfirmedOrderHasLines {
  when Order.status == CONFIRMED
  require count(Order.lines) >= 1
}

constraint PositiveOrderLineQuantity {
  require OrderLine.quantity > 0
}

constraint ProductMustBeSellable {
  when Order.status == CONFIRMED
  require OrderLine.product.status == ACTIVE
}
~~~

This is also hypothetical syntax. These constraints illustrate that rules can depend on state and related data. For example, a draft order may have no lines yet, whereas a confirmed order must have at least one line.

A DSL can distinguish structural constraints (checked when building or analyzing a model) from business rules (checked when an action occurs). This distinction helps the execution engine know when to verify each condition.

### 6.2. Checking Relationships in the DSL Analyzer

When a DSL describes relationships, the parser or semantic checker can verify:

- Do both ends of the relationship reference declared concepts?
- Are roles clearly named and conflict-free within scope?
- Is multiplicity syntactically valid and within valid bounds?
- Is the relationship type compatible with the number of ends and defined semantics?
- Does a composition violate single-ownership rules?
- Do constraints reference existing attributes or relationships?
- Are there dependency cycles or loops forbidden by domain rules?

Successful parsing only proves the text is structurally well-formed. Semantic checking determines whether the concepts, relationships, and constraints are valid within the model.

## 7. From Relationship Model to Code and Database

A domain model is typically translated into class structures, objects, tables, and APIs. However, do not equate a business relationship with a storage detail or a reference field in code.

### 7.1. Representation in Java

The one-to-many relationship between Customer and Order can be represented simply:

~~~java
public class Customer {
    private CustomerId id;
    private String name;
}

public class Order {
    private OrderId id;
    private Customer customer;
    private List<OrderLine> lines;
}
~~~

Here, Order holds a reference to Customer and a list of OrderLine items. This is a code representation; it does not by itself enforce rules such as every order having a customer, a confirmed order having lines, or an order line not belonging to two orders.

Those rules must be protected by constructors, business methods, input validation, domain classes, or other appropriate mechanisms.

For example, instead of allowing arbitrary external modification of the order line list, Order can expose `addLine`, `removeLine`, and `confirm` methods to maintain the order's invariants. An invariant is a condition that must always hold true across states permitted by the model.

### 7.2. Representation in a Relational Database

The one-to-many Customer – Order relationship is usually implemented with a foreign key:

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    CONSTRAINT fk_orders_customer
      FOREIGN KEY (customer_id) REFERENCES customers(id)
);
~~~

The foreign key ensures each `customer_id` value references an existing customer, while `NOT NULL` requires the field to have a value. These are important data constraints.

However, this schema does not describe all domain rules. It does not by itself ensure the customer is allowed to place an order, that a confirmed order has lines, or that an order cannot be deleted under retention policy. Those conditions may need enforcement in the application layer, database, or business workflow.

### 7.3. Relationships in an ORM

ORM tools such as JPA can map associations between classes into foreign-key relationships or join tables. Example:

~~~java
@Entity
public class Order {
    @ManyToOne(optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;
}
~~~

`@ManyToOne` describes that many Orders can reference one Customer. `optional = false` and `nullable = false` express mandatory requirements at their respective mapping levels. Details like bidirectional synchronization, cascading, fetching, and lifecycle must be configured intentionally.

Do not enable delete cascading or use composition merely because you want the ORM to automatically delete related records. Base the decision on business meaning and retention policies. A product referenced by many orders, for instance, should not be deleted simply because one order is deleted.

## 8. Relationships That Change Over Time

A static model typically describes the current state. Yet many business relationships are time-bounded or change based on events.

For example, an Employee may work in multiple Departments across different periods. If you only store `employee.department`, the system only knows the current department and loses history. When the business needs to query history, you can introduce an Assignment concept:

~~~text
entity Assignment {
  employee: Employee [1]
  department: Department [1]
  startDate: Date
  endDate: Date?
  role: JobRole
}
~~~

Each Assignment links an Employee with a Department and stores the period of tenure. In that case, you need additional rules such as end date cannot precede start date, or an employee cannot have two overlapping full-time assignments if policy forbids it.

Some relationships also depend on state. For example, an Order may reference a Customer throughout its lifecycle, yet the customer's editing rights change once the order is confirmed or completed. The structural relationship persists, while behavior is governed by state and rules.

When modeling time-varying relationships, determine whether history, start/end timestamps, effective status, and past data handling must be stored.

## 9. Process for Identifying Relationships Between Concepts

You can follow these steps when analyzing a new domain.

### Step 1: Gather Concepts

From business requirements, identify meaningful nouns and noun phrases. For example, in a library system: Reader, Library Card, Book, Book Copy, Loan Record, and Librarian.

Not every noun needs to become an independent concept. Some are merely attributes, labels, or descriptive terms.

### Step 2: Find Verbs and Business Statements

Read use-case scenarios and identify verbs connecting concepts:

- Reader borrows Book Copy.
- Loan Record records borrow date and due date.
- Librarian creates Loan Record.
- Book Copy belongs to a Book title.

These sentences are sources for identifying associations and link concepts.

### Step 3: Name Roles and Both Ends

Determine the role each side plays. For example, in the Reader – Loan Record relationship, Reader's role is "borrower," while Loan Record's role is "borrowings."

### Step 4: Determine Multiplicity

Ask questions in both directions:

- Does a Loan Record have exactly one Reader?
- Can a Reader have multiple active Loan Records?
- Can a Loan Record contain multiple Book Copies?
- Can a Book Copy simultaneously appear in multiple active Loan Records?

Answers must be based on real-world rules rather than guessing from class names.

### Step 5: Determine Relationship Type and Lifecycle

Ask whether the part can exist independently of the whole, whether it can be shared, and what happens when the whole is deleted or ended. This distinguishes association, aggregation, and composition.

If the relationship merely indicates one concept is a specific kind of another, consider generalization. If one component only uses another service to perform an operation, it may be a dependency.

### Step 6: Identify Relationship Attributes and Constraints

If a link has its own data, consider turning it into its own concept. Also identify conditions regarding state, time, permissions, uniqueness, and validity.

### Step 7: Validate with Realistic Scenarios

Use scenarios such as creation, updating, cancellation, transfer, deletion, restoration, and historical querying. Check whether the model can express the scenario and whether any case produces a contradictory state.

## 10. Comprehensive Example: E-Commerce Domain Model

A simple model might include Customer, Order, OrderLine, Product, and Payment.

~~~text
Customer "1" <---- "0..*" Order
Order    "1" *---- "1..*" OrderLine
Product  "1" <---- "0..*" OrderLine
Order    "1" <---- "0..*" Payment
~~~

Reading each relationship:

- A Customer can place many Orders; each Order belongs to exactly one Customer.
- An Order consists of one or more OrderLines in a valid state; each OrderLine belongs to exactly one Order. Composition shows that OrderLine depends on Order in this model.
- A Product can be referenced by many OrderLines; each OrderLine references exactly one Product. Product exists independently of orders.
- An Order can have multiple Payments, such as installment payments or split transactions; each Payment attaches to one Order. If the business allows only one transaction, multiplicity should change accordingly.

The diagram is a conceptual model. It does not yet describe all rules, for example:

- Order total must match order lines, taxes, and discounts.
- Quantity on each order line must be greater than zero.
- An order cannot be confirmed without order lines.
- Total successful payments must not exceed the amount due, unless the business supports refunds or adjustments.
- Completed orders may need to store a snapshot of product name, code, and unit price at the time of purchase.

These rules can be expressed via constraints, business methods, or DSL execution engine policies. Do not try to cram every rule into multiplicity or a single relationship type.

## 11. Common Mistakes When Modeling Relationships

**Using vague relationship names.** Names like "has" or "relates to" do not explain business roles. Use specific verbs and add role names when needed.

**Determining cardinality on only one side.** A relationship must be read from both ends. Verify multiplicity for each side with the corresponding business question.

**Confusing navigability with relationship meaning.** One class having a reference field to another does not mean the relationship only exists in one direction. Navigability is an access design choice; business meaning must be described independently.

**Using composition for every one-to-many relationship.** A foreign key or object list does not by itself prove the part's lifecycle depends on the whole. Only use composition when strong ownership and appropriate lifecycle rules apply.

**Using inheritance instead of role relationships.** An Employee is not necessarily a Manager in the subclass sense; manager can be a role an employee holds for a period of time. If roles can change or combine, modeling with relationships and role concepts is usually more appropriate.

**Ignoring link attributes.** When a relationship requires start date, status, quantity, order, or approval details, consider modeling the link as its own concept.

**Equating the domain model with the database schema.** A domain model expresses business meaning and rules. A data schema is a storage design. One model can map to multiple storage designs while preserving semantics.

**Ignoring history and state.** Current relationships may not suffice to answer questions about the past. If the business requires history, model effective timestamps or change events.

## 12. Conclusion

Relationships connect concepts into a meaningful domain model. When describing a relationship, clarify its name, roles, multiplicity, navigability, relationship type, link attributes, and business constraints. Association, aggregation, composition, generalization, and dependency express distinct meanings; do not use them interchangeably at random.

In a DSL, relationships must be expressed with syntax that has clear semantics so the analyzer can validate model structure and correctness. When translating into code or databases, preserve domain meaning and enforce corresponding invariants.

Start from the business story: which object relates to which, why they relate, what role each side plays, and which conditions must always hold. Once those questions are answered, the relationship model becomes a reliable foundation for designing the DSL and the system that uses it.
