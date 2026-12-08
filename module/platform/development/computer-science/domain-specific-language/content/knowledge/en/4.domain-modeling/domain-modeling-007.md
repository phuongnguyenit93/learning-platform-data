# Attributes and Metadata

In a domain model, each concept must be described clearly enough for readers to understand what it represents and for the system to process it consistently. A concept such as `Order` can have an identifier, creation date, status, total amount, and list of order lines. Those characteristics describing the object are called **attributes**. Alongside them, the model may store information that helps explain, govern, or control data and definitions—such as provenance, version, owner, or sensitivity level. Information describing data or data definitions is typically called **metadata**.

In designing a Domain-Specific Language (DSL), distinguishing these two categories helps give the language an accurate domain model. Attributes describe facts or characteristics of objects in the domain. Metadata provides context for humans and tools to understand, govern, validate, or process those definitions.

## 1. What Is an Attribute in a Domain Model?

An **attribute** is a named characteristic used to describe a domain concept. An attribute can represent a simple value, a collection of values, or a reference to another concept. Each attribute must have a well-defined meaning within the context of the concept that owns it.

For example, a sales domain model may contain:

```text
Customer
  customerId
  fullName
  email
  registeredAt

Order
  orderId
  placedAt
  status
  totalAmount
```

`customerId` identifies the customer; `fullName` stores the display name; `email` is the contact address; `placedAt` indicates when the order was placed; `status` represents the order's status; `totalAmount` is the total calculated according to domain pricing rules.

An attribute is not merely a column name in a database. It is part of the model's meaning. For example, `totalAmount` can be computed from order lines, taxes, and discounts. Whether to store it or compute it on demand is an implementation decision; the business meaning of the total amount must still be clearly defined.

### 1.1. Attributes Belong to a Concept

An attribute must always be understood in context. The name `status` standing alone does not indicate whether it is order status, payment status, or shipping status. When attached to `Order.status`, the model must define valid states and their transition meanings.

| Concept | Attribute | Domain Meaning |
|---|---|---|
| `Customer` | `email` | Address used to contact the customer |
| `Order` | `placedAt` | Timestamp when the order was placed |
| `Order` | `status` | Processing status of the order |
| `OrderLine` | `quantity` | Product quantity on the order line |
| `Money` | `currency` | Currency type of a monetary amount |

Do not reuse a generic attribute name for different meanings simply because the data type is the same. A customer's `createdAt` and an order's `createdAt` may share the same timestamp type, yet they refer to two different events.

### 1.2. Attributes and Relationships

Not every piece of information related to an object should be modeled as a single scalar value. An order belonging to a customer is a **relationship** between two concepts. In an object-oriented model, a relationship may be represented by a reference attribute such as `order.customer`. In a conceptual model, what matters is explicitly stating that this is a link between `Order` and `Customer`, along with its multiplicity and rules.

Example:

```text
Order
  orderId: OrderId
  customer: Customer
  lines: List<OrderLine>
```

`customer` references a customer; `lines` is the set of order lines in the order. The model must clarify whether an order has exactly one customer or can exist without one attached yet, and whether the line list is permitted to be empty.

## 2. Fully Describing an Attribute

Writing down only an attribute's name is insufficient for implementation and validation. A good definition typically clarifies name, meaning, type, optionality, multiplicity, valid value domain, and related rules.

### 2.1. Name and Meaning

Attribute names should reflect the concept they store. Prefer descriptive names like `orderDate`, `unitPrice`, and `shippingAddress` over `value`, `data`, or `info`. Naming should stay consistent in style and terminology across all parts of the model.

Every attribute should have a brief definition, especially when a name can be interpreted in multiple ways. For example, `orderDate` could mean the date the customer placed the order, the date the system recorded it, or the date the order was confirmed. If those milestones differ in the business, model them separately.

### 2.2. Data Type

The data type specifies what kind of value an attribute can hold. Common categories include:

| Type Category | Examples | Modeling Notes |
|---|---|---|
| Text | `String`, `EmailAddress` | Distinguish free-form text from formatted strings or domain rules |
| Integer | `Integer`, `Quantity` | Specify unit, whether negative values are valid, and bounds |
| Decimal | `Decimal`, `Percentage` | Specify precision and rounding rules |
| Boolean | `Boolean` | Use when only two meaningful states exist; avoid replacing multi-state fields |
| Date and time | `Date`, `Instant`, `LocalDateTime` | Distinguish calendar dates, absolute timestamps, and local clock times |
| Enumeration | `OrderStatus` | Specify allowed values and the meaning of each value |
| Domain type | `Money`, `Address`, `CustomerId` | Encapsulate domain-specific rules and meaning in a named type |
| Collection | `List<OrderLine>`, `Set<Tag>` | Specify ordering, uniqueness, and element cardinality |

Data types should reflect meaning, not just storage format. For instance, postal codes can contain letters and digits, so do not default to treating them as integers merely because digits are common. Identifiers are also not quantities meant for arithmetic addition or numerical comparison.

### 2.3. Domain Types vs. Primitive Types

Primitive types like `String`, `Integer`, and `Boolean` are convenient but can be overly broad. If a value has its own rules, consider creating a domain type:

```text
type EmailAddress = String
  constraint matchesEmailFormat

type OrderId = String
  constraint isNonEmpty

type Money = {
  amount: Decimal
  currency: CurrencyCode
}
```

This is illustrative syntax, not a specific language standard. `EmailAddress` carries clearer meaning than an arbitrary string; `Money` bundles amount and currency into a structured value. A real system must define exact constraints and how they are validated.

### 2.4. Required, Optional, and Unknown Values

The model must distinguish required attributes from optional attributes. For example, an order must have an identifier and placement timestamp, yet may lack a tracking number before handover to the carrier.

```text
Order
  orderId: OrderId required
  placedAt: Instant required
  trackingNumber: String optional
```

Do not conflate the following cases:

- No value because the attribute does not apply.
- No value yet because information has not been provided.
- Unknown value because it cannot be determined.
- An empty value that carries explicit business meaning.

For example, `middleName` may not apply to some profiles, whereas `deliveryDate` may be unknown because the order has not shipped yet. If the system needs to distinguish these cases, the model should express them using explicit types or states rather than sharing an ambiguous `null`.

### 2.5. Cardinality and Uniqueness

An attribute can hold a single value or multiple values. The model must clarify minimum and maximum counts:

- `email: EmailAddress` — one email address.
- `aliases: List<String>` — ordered list of aliases.
- `tags: Set<Tag>` — deduplicated set of tags.
- `lines: List<OrderLine>` — list of order lines; typically requires at least one line.

`List` and `Set` are not equivalent. A list preserves order and can contain duplicate elements; a set typically disallows duplicates and does not necessarily preserve order. Choose the structure according to business semantics.

### 2.6. Constraints and Invariants

Constraints define conditions a value must satisfy. Examples:

- `quantity` must be a positive integer.
- `discountRate` lies between 0 and 1.
- `email` must follow an accepted format.
- `currency` must belong to the catalog of currencies supported by the system.
- `totalAmount` cannot be negative if the domain does not represent refunds with negative totals.

Some constraints can be expressed using hypothetical syntax:

```text
attribute quantity: Integer
  required
  min 1

attribute discountRate: Decimal
  min 0
  max 1
```

Constraints can also span multiple attributes. For example, `endDate` must be on or after `startDate`; the order total must align with order lines, taxes, and discounts. Such conditions are usually concept invariants or domain rules rather than isolated single-field checks.

### 2.7. Default Values, Derived Values, and Mutability

Default values are used when the creator omits a value, but technical defaults must be distinguished from business rules. `status = DRAFT` can be a valid default when creating an order; automatically setting `discountRate = 0` might mask cases where discount data was never calculated.

Derived attributes are computed from other data. For example, `totalAmount` can equal the sum of order line subtotals plus taxes and fees minus discounts. The model should state the formula, computation timing, and rounding behavior. If the value is persisted for performance, define how it stays synchronized when source data changes.

Additionally, specify whether an attribute may be modified after creation. An order ID may be immutable; a shipping address may be editable before dispatch; order status may change only through valid state transitions.

## 3. What Is Metadata?

**Metadata** is data that provides information about data, structures, definitions, or described resources. In domain models and DSLs, metadata helps humans understand a definition and helps tools generate documentation, validate, enforce access control, manage versions, or track lineage.

For example, an `email` attribute might have metadata indicating:

- Description: customer's contact email address.
- Business owner: customer support department.
- Classification level: personal data.
- Source: customer relationship management system.
- Definition version: effective starting from a specific model version.

This information helps govern the attribute without necessarily being part of each customer's email value.

### 3.1. Common Categories of Metadata

| Metadata Category | Description | Examples |
|---|---|---|
| Descriptive | Explains meaning and usage | Description, display label, examples |
| Structural | Describes shape and data relationships | Type, subfields, cardinality, relationships |
| Provenance | Shows where data came from and how it was transformed | Source system, author, transformation history |
| Operational and audit | Records activity in the data lifecycle | Created timestamp, last updated, modifying actor |
| Governance and security | Guides control and usage of data | Sensitivity level, retention policy, access permissions |
| Versioning and lifecycle | Tracks changes to models or definitions | Version, effective date, deprecation status |
| Semantic | Clarifies interpretation and alignment with standard terms | Glossary code, unit, synonyms |

These categories can overlap. For instance, ownership information serves both descriptive and governance purposes. What matters is identifying who uses the metadata and what rules apply to it.

### 3.2. Model-Level Metadata vs. Record-Level Metadata

Distinguish metadata describing a **definition** from metadata describing a **specific record**.

- Model-level metadata: describes the `Customer.email` attribute itself—such as label, input hint, sensitivity classification, or definition version.
- Record-level metadata: describes a specific email value—such as source system, entry timestamp, or verification status of that address.

For example, `@sensitive(personal)` attached to the `email` attribute definition states that all email values are personal data. By contrast, a customer's `verifiedAt` is a business fact about when that specific customer's address was verified. These two pieces of information sit at two different levels.

### 3.3. Metadata Is Not Always a Data Field

Some metadata is stored in schema catalogs, definition files, or DSL annotations rather than inside each business record. For example, the description "Customer's contact email address" is normally metadata on the attribute definition and does not need to be repeated on every customer record.

Conversely, a field like `createdAt` can be a business attribute if creation time is a meaningful domain fact—such as when an order was placed to determine delivery SLA. If that timestamp is recorded solely for operations or auditing, it may be treated as governance metadata. Classification depends on semantics and intended use, not just field names.

## 4. Distinguishing Attributes and Metadata

The boundary between the two concepts should be decided by asking: does this information describe a fact or characteristic of an object in the domain, or does it primarily describe how data or definitions are governed and interpreted?

| Criterion | Domain Attribute | Metadata |
|---|---|---|
| What is described | Business object, event, or concept | Data, definition, schema, or resource |
| Role | Participates in domain state, behavior, or decisions | Explains, classifies, governs, controls, or tracks |
| Example on `Customer.email` | The email address value | Field description, sensitivity level, data owner |
| Where stored | Usually inside the record or domain model | Can live in schemas, annotations, catalogs, or audit logs |
| Consumers | Business rules and domain applications | Humans, design tools, governance, security, and integration |

Order example:

```text
Order
  orderId: OrderId
  placedAt: Instant
  status: OrderStatus
  totalAmount: Money
```

The attributes above describe the order. Metadata can be attached to the definitions:

```text
@description("Order created by a customer in the store")
@owner("Sales Operations")
@since("2.1")
entity Order {
  @description("Unique identifier of the order")
  orderId: OrderId

  @sensitivity("internal")
  status: OrderStatus
}
```

This is hypothetical syntax. `@description`, `@owner`, `@since`, and `@sensitivity` are definition metadata; they do not automatically become `description`, `owner`, `since`, or `sensitivity` fields on individual order instances. For metadata to drive runtime behavior, the DSL must explicitly define its semantics and corresponding processor.

## 5. How Metadata Helps in DSL Design

### 5.1. Clarifying Meaning for Readers

An attribute definition with only a name and type may not suffice for users to understand. Descriptions, labels, examples, and guidance help DSL authors pick the right concept.

For example, `amount: Decimal` does not specify whether it is pre-tax price, total payable, or refund amount. Descriptive metadata and units can clarify this, though if the distinction affects business logic, use distinct names or domain types rather than relying solely on comments.

### 5.2. Generating Documentation and Tooling Support

Tools can read metadata to generate reference docs, glossaries, input forms, editor autocompletion hints, or friendly error messages. Thus, a single definition can serve both DSL authors and development tools.

For example, `@displayName("Order Date")` and `@description("Timestamp when the customer confirmed the order")` help admin UIs render consistent labels and help text.

### 5.3. Governance and Data Protection

Data-classification metadata can help systems identify which fields hold personal information, which fields must be excluded from logs, or which fields only certain roles may view. However, annotations are only declarations. Runtime engines and infrastructure must actually enforce the corresponding policies; attaching `@sensitive` does not protect data by itself.

### 5.4. Tracking Provenance and Versioning

When data is ingested from multiple systems, provenance metadata helps trace where data originated and which transformations it underwent. Version metadata helps identify which definition applied when a record was created or a rule was executed.

This matters as a DSL evolves over time. If an attribute's type or meaning changes, the system needs to know which definition governed older data in order to interpret and migrate it accurately.

## 6. Expressing Attributes and Metadata in a DSL

A DSL can define attributes via declarative constructs and metadata via annotations, description blocks, or separate catalog files. The choice depends on users, tooling integrations, and model complexity.

### 6.1. Declaring Attributes

Hypothetical syntax example:

```text
entity Product {
  productId: ProductId required
  name: String required
  unitPrice: Money required
  tags: Set<Tag> optional
}
```

This definition states the concept name, attribute names, types, and optionality. A complete DSL must also define syntax, parsing rules, duplicate-name handling, and the semantics of `required` and `optional`.

### 6.2. Attaching Metadata with Annotations

```text
entity Product {
  @displayName("Product Code")
  @description("Unique identifier in the catalog")
  @immutable
  productId: ProductId required

  @displayName("Selling Price")
  @unit("VND")
  @sensitivity("internal")
  unitPrice: Money required
}
```

Annotations attach information directly at the point of declaration, convenient when metadata is concise and bound directly to an element. Specify which annotations are allowed, their value types, valid attachment targets, and handling of repeated annotations.

### 6.3. Separating Metadata into a Catalog

When metadata is extensive or owned by a separate governance team, it can be stored in a separate catalog:

```yaml
entity: Product
attributes:
  unitPrice:
    displayName: Selling Price
    description: Listed price for one unit of the product
    sensitivity: internal
    owner: Product Operations
```

This is illustrative YAML. When separating metadata, the system needs a reliable link between the catalog and the source definition—such as fully qualified names, stable IDs, or schema versions. If an attribute is renamed without updating the link, metadata can become misattached or lost.

### 6.4. Guidelines for Designing Annotations

- Use stable, consistent, meaningful names such as `@description`, `@owner`, and `@deprecated`.
- Define data types and valid values for each annotation.
- Specify which elements can carry each annotation: model, entity, attribute, type, rule, or whole module.
- Clarify whether annotations are inherited; if so, define override rules.
- Distinguish documentation-only annotations from annotations that alter execution behavior.
- Report errors when required metadata is missing, mistyped, or references nonexistent values.

Avoid metadata whose name matches a business attribute yet has ambiguous meaning. For example, `@status("active")` might describe the schema definition's lifecycle status, whereas `status: CustomerStatus` is the customer's status. Clarify scope and use sufficiently specific names.

## 7. Types, Units, and Semantics of Attributes

A common modeling error is treating two values with the same storage type as having the same meaning. `Decimal` can represent currency amounts, percentages, weights, or scores. Without modeling units and semantics, calculations may be syntactically valid yet wrong in business terms.

### 7.1. Units of Measurement

For numeric attributes, specify the unit: VND, USD, kilograms, grams, meters, seconds, or percentage. For example, adding `500 grams` to `2 kilograms` requires unit conversion first. A bare value `10` lacks sufficient meaning without knowing whether it means 10 VND, 10 percent, or 10 kilograms.

For money, treat amount and currency code as a typed pair. Never add two monetary amounts of different currencies directly without conversion rules and an applicable exchange-rate timestamp.

### 7.2. Time and Time Zones

Date and time fields should distinguish:

- `Date`: calendar date, not necessarily carrying time or time zone.
- `Instant`: a specific point on the timeline, typically stored in a uniform standard.
- `LocalDateTime`: wall-clock date and time, which does not identify a global instant without a time zone or offset.

For example, a date of birth is usually a `Date`; the timestamp when a transaction is recorded usually requires an `Instant`; a store's opening hours can be local time tied to the location's time zone. Choosing the wrong type can cause bugs in comparisons, sorting, or deadline calculations.

### 7.3. Enumerations and States

For a status attribute, use an enumerated type with a well-defined set of values:

```text
enum OrderStatus {
  DRAFT
  CONFIRMED
  PAID
  SHIPPED
  CANCELLED
}
```

Beyond the value set, the domain may specify which state transitions are allowed. For example, a cancelled order cannot transition to `SHIPPED` without an explicit restoration workflow. The enum lists valid values; a state machine or domain rules specify valid transitions.

## 8. Managing Attribute and Metadata Changes

Domain models evolve over time. Attributes may be added, renamed, retyped, split, or deprecated. Metadata also changes when owners, policies, or glossary definitions evolve.

### 8.1. Compatible and Incompatible Changes

| Change | Potential Impact |
|---|---|
| Adding an optional attribute | Usually lower impact if legacy systems ignore unknown fields |
| Adding a required attribute | Can invalidate existing data and older expressions |
| Renaming an attribute | Can break queries, rules, and integrations referencing the old name |
| Changing type | May require data migration and re-validating operations |
| Narrowing value domain | Some historical values may become invalid |
| Changing meaning while keeping name and type | Dangerous because systems still run yet misinterpret data |
| Changing description or label | Usually low logic impact, though it may affect docs and UI |

Changing meaning requires special caution. If `totalAmount` previously included tax and later represents pre-tax subtotal, keeping the same name and type can make legacy rules produce wrong results without triggering any type error.

### 8.2. Versioning and Effective Dates

Models or attribute definitions can be versioned. If rules change over time, track which definition each record used and when a definition takes effect.

```text
@version("3")
@effectiveFrom("2026-01-01")
entity Order {
  totalAmount: Money
}
```

This snippet illustrates the idea. In real systems, schema versions and effective dates need defined formats, comparison rules, and compatibility policies. Avoid arbitrary version strings if tooling needs to understand version ordering.

### 8.3. Deprecating Attributes

When an attribute is no longer recommended, metadata such as `@deprecated` can communicate the reason and replacement path:

```text
@deprecated("Use billingAddress instead")
legacyAddress: String optional
```

Deprecation does not mean immediate deletion. Provide a transition period, warnings on reference, a data migration plan, and a removal timeline. If tools understand this metadata, compilers or linters can warn DSL authors.

## 9. Comprehensive Example: Customer and Order Model

The following example combines domain attributes, data types, and metadata. Syntax only illustrates how information is organized:

```text
@description("Buyer in the system")
@owner("Customer Domain Team")
entity Customer {
  @description("Customer identifier")
  @immutable
  customerId: CustomerId required

  @description("Full name for display")
  fullName: String required

  @description("Contact email address")
  @sensitivity("personal")
  email: EmailAddress optional
}

@description("Order placed by a customer")
entity Order {
  orderId: OrderId required
  customer: Customer required
  placedAt: Instant required
  status: OrderStatus required
  lines: List<OrderLine> minSize 1
  totalAmount: Money derived
}
```

In this example:

- `customerId`, `fullName`, `email`, `orderId`, `placedAt`, `status`, `lines`, and `totalAmount` are attributes of the domain concepts.
- `CustomerId`, `EmailAddress`, `OrderStatus`, and `Money` are domain types expressing meaning and restricting values.
- `@description`, `@owner`, `@immutable`, and `@sensitivity` are metadata attached to definitions.
- `derived` indicates `totalAmount` is calculated from other data; the exact formula must still be defined in the model or domain rules.

For the DSL to be genuinely useful, its processor must validate types, optionality, element counts, and annotations. It must also understand the relationship between `Order` and `Customer`, as well as the calculation rule for `totalAmount`. If annotations are purely comments, tools can display them or build docs; if annotations drive permissions or behavior, their semantics and enforcement mechanisms must be explicitly specified.

## 10. Common Modeling Mistakes

| Mistake | Why It Causes Problems | How to Address |
|---|---|---|
| Using generic names like `value` or `data` | Readers cannot tell what the value represents | Name after domain concepts and write definitions |
| Using primitives for everything | Loses constraints and meaning for money, IDs, or emails | Create domain types when rules or semantics apply |
| Failing to specify units | Calculations can be syntactically valid yet practically wrong | Record units and conversion rules |
| Using `null` for multiple states | Fails to distinguish unknown, inapplicable, and not-yet-provided | Model states explicitly |
| Storing derived values without sync rules | Data can drift out of sync with sources | Define calculation formulas and recomputation timing |
| Treating all time fields identically | Causes bugs with time zones and calendar dates | Pick temporal types according to meaning |
| Turning metadata into business fields | Records mix governance data with domain facts | Determine proper level and purpose of information |
| Using metadata instead of explicit models | Comments are insufficient to define critical logic | Put behavior-affecting rules into the model or DSL with clear semantics |
| Annotations without rules | Tools interpret the same metadata inconsistently | Define type, scope, inheritance, and behavior |
| Changing meaning without changing version | Legacy data and rules can be misinterpreted | Manage versions and migration plans |

## 11. Practical Design Principles

When building an attribute and metadata model for a DSL, apply the following principles:

1. **Start from business meaning.** Determine which fact the attribute describes, who uses it, and which decisions depend on it.
2. **Choose meaningful types.** Use domain types when a value has specific units, formats, value sets, or rules.
3. **Make optionality and cardinality explicit.** Never leave implementers guessing whether a field can be absent or how many values it holds.
4. **Model constraints at the right level.** Attach single-field constraints to attributes; attach multi-field invariants to concepts or domain rules.
5. **Separate business data from governance info.** Include metadata in record attributes only when it genuinely carries domain meaning.
6. **Define metadata semantics.** Annotations must have clear types, scopes, inheritance rules, and behaviors.
7. **Manage provenance and versions.** Preserve information about where definitions or data originated and which version applied.
8. **Verify with examples.** Use valid, invalid, incomplete, and boundary records to test the model.
9. **Avoid duplicating information.** When the same description appears in multiple places, establish a single canonical source to prevent drift.
10. **Design for controlled evolution.** Define how to add, rename, retype, and deprecate attributes without breaking legacy data or expressions.

## 12. Conclusion

Attributes describe the characteristics and facts of domain concepts. An attribute definition should specify name, meaning, type, optionality, cardinality, constraints, unit, and how values change or are computed. Metadata provides context about data and definitions, supporting documentation, discovery, governance, security, auditing, and version management.

In a DSL, both categories must be deliberately distinguished and linked. Attributes form the content of the domain model; metadata helps humans and tools understand, govern, and use that model. When semantics, types, and scopes of both are clearly defined, the DSL becomes readable, checkable, and capable of evolving alongside domain changes.
