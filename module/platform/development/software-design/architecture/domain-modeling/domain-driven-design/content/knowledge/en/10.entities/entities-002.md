# Distinguishing Business Identity from Technical Record Keys

In a sales system, an order might be identified by an order number `ORD-2026-00125`, by a UUID such as `8f4a...`, or by a numeric key `48291` in a database table. All three values can point to the same order, yet they are created for different purposes. The order number helps staff and customers talk about the transaction. The UUID may be the identity used by the domain model. The numeric key may simply be a primary key managed by the database.

In Domain-Driven Design (DDD), an **Entity** is an object identified by its identity and capable of changing state throughout its lifecycle. Identity distinguishes one Entity from another even when their attributes are identical or change over time. A record's primary key is a technical mechanism for storing and referencing data. The two concepts can use the same value, yet that does not give them the same meaning.

If business identity is equated with a technical key, the model easily becomes dependent on the storage structure. A development team might use a database sequence number as the order code in every API, or treat a phone number as a customer's immutable identity. Such choices often cause difficulties when migrating databases, merging data, integrating systems, or handling business changes.

After this lesson, you will be able to:

- Explain Entity identity and the role of a business identifier.
- Distinguish between Entity identity, business key, and database primary key.
- Recognize natural keys, surrogate keys, and composite keys.
- Choose how to represent identity in the domain model and persistence model.
- Define Entity comparison rules and handle identifiers when integrating multiple Bounded Contexts.

## 1. What Is an Entity's Identity?

An Entity is an object with its own identity within a Bounded Context. Identity answers the question: **"Is this the exact same object we talked about earlier?"** The answer does not depend solely on name, address, status, or current attributes.

For example, customer Nguyen An changes their email address and phone number. The customer profile is still the same customer in the customer management system. An Order created today can change its shipping address or transition from `Pending` to `Confirmed`, yet it remains that exact Order.

An Entity can be recognized by these characteristics:

- It has an identity to distinguish it from objects of the same type.
- It has a lifecycle; its state or attributes may change.
- Business behaviors and rules are often tied to that identity.
- References to the Entity must continue pointing to the same object as data changes.

Compare two customers with the same name and date of birth. They can still be two different people. Conversely, the same customer changing their display name after a legal change is still the same Entity. Therefore, you cannot use the full set of descriptive attributes to determine identity.

### Identity Differs from State

Identity answers "which object"; state answers "what condition is the object currently in".

| Aspect | Example for Order |
|---|---|
| Identity | `OrderId = 8f4a...` |
| Business identifier | `ORD-2026-00125` |
| Current status | `Confirmed` |
| Mutable attributes | Shipping address, notes, updated timestamp |

An Order transitions from `Draft` to `Placed`, then `Confirmed` or `Cancelled`. These changes do not create a new Order. If a customer cancels an Order and places another one, the new Order needs a new identity even if its line items are identical to the old order.

## 2. Three Concepts to Distinguish

In design, three types of identifying values commonly appear:

**Entity identity** is a domain concept used to distinguish an Entity throughout its lifecycle within the model's scope. For example, `OrderId` or `CustomerId`.

**Business identifier** is a code used by the business or users to look up, communicate, print on documents, or reference within workflows. For example, `ORD-2026-00125`, customer code `CUS-0182`, or contract code `HD-2026-041`.

**Database primary key** is a column or set of columns used by the database to uniquely identify a row in a table. For example, a column `id BIGINT GENERATED ...` or `id UUID PRIMARY KEY`.

These three values may coincide or be mapped to each other, yet they do not have to be the same.

| Criterion | Entity identity | Business identifier | Database primary key |
|---|---|---|---|
| Question | Which Entity is this in the domain? | What do users/business call or look up the object by? | Which data row needs to be referenced? |
| Purpose | Preserve Entity continuity | Support workflows, communication, and lookup | Ensure row identification in storage |
| Stakeholder | Domain model and related behaviors | Domain experts, users, integrated systems | Database and persistence layer |
| Rules | Stable across the Entity's lifecycle per the model | May have format, scope, and issuance policies | Must be unique within the table's constraints |
| Example | `OrderId` | `ORD-2026-00125` | `48291` |

A system can use a UUID `OrderId` as the database primary key. In that case, the same value serves two roles. However, the domain still cares about the meaning of `OrderId`, while the database cares about the primary key constraint. If the database later switches to an internal numeric key, the domain identity can still be preserved via mapping.

## 3. Example: One Order Can Have Multiple Codes

Suppose a customer places an order on a website. The system generates the following values:

```text
Entity identity:
  OrderId = 7b82b5e0-3e8c-4d1c-9f01-6d2f0d0c6a21

Business identifier:
  OrderNumber = ORD-2026-00125

Database primary key:
  orders.id = 48291
```

`OrderId` helps the domain model and internal components reference the right Entity. `OrderNumber` is displayed on the order confirmation page, invoice, or when the customer contacts support. `orders.id` can be a database-generated numeric key for fast joins and references inside the `orders` table.

An illustrative data table:

```sql
CREATE TABLE orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE,
    order_number VARCHAR(32) NOT NULL UNIQUE,
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
```

In this design:

- `id` is the technical primary key of the row.
- `order_id` is the identity value used by the domain.
- `order_number` is the business code that can appear on documents and in customer communication.

Not every system needs three columns. If `order_id` itself is the UUID primary key, a separate `id` may not be needed. If the order number is designed as a stable identity and satisfies uniqueness requirements, it can be used as the domain key. What matters is that the decision comes from domain rules and storage requirements, not from assuming all types of codes are the same.

## 4. Must a Business Identifier Always Be the Entity Identity?

No. A business code can be used to look up an Entity without being that Entity's core identity.

For example, the order number `ORD-2026-00125` may be printed on documents. The business might change the order number format, add a branch prefix, or switch to a new numbering scheme. If the Order already has a stable `OrderId`, changing how `OrderNumber` is formatted does not need to turn the Order into a different Entity.

Business identifiers often have the following characteristics:

- Meaningful to people or business processes.
- Formatted to be human-readable or follow organizational conventions.
- Potentially unique only within a scope, such as per branch, year, or document type.
- Subject to issuance, adjustment, deprecation, or restructuring according to policy.
- Potentially absent right when a new Entity is created, depending on the workflow.

A business identifier can be stable and unique throughout a lifecycle, yet you should not assume that by default. Ask domain experts: can the code change, can it be reused, is its uniqueness scope system-wide or just one unit, and when two organizations merge, how are duplicate codes handled?

### Display Codes and Internal Identity

Some codes are designed for human readability, such as `INV-HCM-2026-00042`. This code may contain branch and year information. If the business transitions documents to a new numbering scheme, keeping the old code for historical lookup can be important. Yet that structure is not necessarily the best choice for a primary key.

Distinguish the requirement "this code must remain unchanged on issued invoices" from the requirement "this code is the internal identity of the Entity". The two requirements may need different policies.

## 5. Natural Keys and Surrogate Keys

When designing data, there are two common ways to create keys.

### Natural Key

A natural key uses one or more attributes that carry inherent meaning in the domain to identify a record. Examples:

- ISBN code in a book edition management system.
- Country code according to a defined standard.
- Contract number if business rules guarantee it is unique and stable within the stated scope.

A natural key can be a great fit if the value is meaningful, strictly managed, and does not change within the relevant lifecycle. However, many attributes that look natural are neither stable nor unique.

For example, email can change, phone numbers can be reassigned to someone else, company names can change, and addresses can change. These values are usually attributes or business identifiers with their own policies, and do not automatically become suitable Entity identities.

### Surrogate Key

A surrogate key is a value generated primarily to identify a record, carrying no direct business meaning. For example, an auto-incrementing number or UUID.

Advantages:

- Independent of business attributes that may change.
- Can be generated before full business information is known.
- Easy to reference from related tables and systems.
- Useful when data is merged from multiple sources with colliding natural codes.

Disadvantages:

- Does not help users understand or look up business items on its own.
- Still requires uniqueness rules for business identifiers when the business demands them.
- May introduce an extra mapping layer between internal codes and business codes.

### Comparison

| Criterion | Natural key | Surrogate key |
|---|---|---|
| Source | Attribute meaningful in the domain | Value generated for identification |
| Business meaning | Usually yes | Usually no |
| Mutability | Depends on the attribute's rules | Usually more stable |
| Size | Can be long or multi-part | Usually compact and fixed-format |
| Data integration | Can collide across sources or scopes | Requires ID generation and mapping strategy |
| Examples | ISBN, contract code | `BIGINT`, UUID, ULID |

Natural keys are not bad, and surrogate keys are not automatically better in every case. Choose based on stability, uniqueness rules, mergeability, and how the business uses the code.

## 6. Composite Keys and Uniqueness Scope

An identifier can consist of multiple parts. For example, a line item sequence number is only unique within an Order. In that case, the pair `(order_id, line_number)` can identify an Order Line within the scope of an Order.

```text
Order ORD-2026-00125
  Line 1: SKU-BOOK-01
  Line 2: SKU-BAG-03

Order ORD-2026-00126
  Line 1: SKU-BOOK-01
```

`line_number = 1` appears in both Orders without causing a conflict if the uniqueness scope is per Order. A composite key can be represented as `(orderId, lineNumber)`.

Example database constraint:

```sql
CREATE TABLE order_lines (
    order_id UUID NOT NULL,
    line_number INTEGER NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL,
    PRIMARY KEY (order_id, line_number)
);
```

A composite key is useful when identity genuinely depends on a parent scope or multiple components. However, if the components can change, or if an Order Line needs to be referenced from many places, a separate `OrderLineId` may be simpler. It is also possible to use a surrogate primary key and keep a unique constraint on `(order_id, line_number)`.

What needs to be clarified is:

- Is the code unique system-wide, or only within a context, tenant, branch, or parent object?
- Can two records share the same code in two different scopes?
- When moving a record to another scope, does its identity change?
- Is a global code needed for integration?

## 7. Identity in Entities and Value Objects

Entities and Value Objects are distinguished primarily by how sameness is determined.

An **Entity** is compared based on identity. Two Entities with identical current attributes can still be two different objects if their IDs differ.

A **Value Object** is compared based on its constituent values. For example, two `Money(100000, VND)` instances can be considered equal if they have the same currency and amount per domain rules. Value Objects typically do not need their own ID.

| Example | Model Type | How Equality Is Determined |
|---|---|---|
| `Order` | Entity | Same `OrderId` in Sales Context |
| `Customer` | Entity | Same `CustomerId` in Customer Context |
| `Money` | Value Object | Same amount and currency per comparison rules |
| `Address` | Usually Value Object | Same meaningful address components |
| `OrderLine` | Entity or identified member within Aggregate depending on domain | By own ID or identity within Order scope if domain needs lifecycle distinction |

An address can be attached to a Customer without necessarily being an Entity. If an address is merely a set of values replaced when the customer updates their profile, a Value Object is appropriate. If the business manages a delivery point with its own history, ownership, status, and independent references, it may need its own identity. Look at the domain rather than deciding based on whether the data has an `id` column.

## 8. Entity Identity Must Remain Stable Across Attribute Changes

An important principle is that changing descriptive attributes does not change Entity identity.

Example with Customer:

```text
CustomerId: CUS-0182
Name: Nguyễn An
Email: an@example.test
Phone: 0900...
```

Later, the customer changes their email:

```text
CustomerId: CUS-0182
Name: Nguyễn An
Email: an.new@example.test
Phone: 0900...
```

This is still the same Customer because `CustomerId` did not change. If email were used as the identity, the system might treat this as a new customer or be forced to update every reference to the customer whenever the email changes.

Attributes that generally should not be used as identity if they can change during the lifecycle:

- Person name or organization name.
- Email, phone number.
- Address.
- Status, membership tier, or classification group.
- Price, description, or product attributes.

An attribute can be guaranteed unique at a point in time and still not be a stable identity. For example, an email with a unique constraint can still change; a unique constraint prevents concurrent duplicates, not proves the value is immutable across the Entity's lifecycle.

## 9. Identity in a Bounded Context Has Its Own Scope

Entity identity has meaning within a model and Bounded Context. The same real-world person or product can be represented by different Entities and IDs across contexts.

For example:

| Context | Entity | ID | Purpose |
|---|---|---|---|
| Customer | Customer | `CustomerId` | Manage customer relationships |
| Sales | BuyerAccount | `BuyerId` | Record buyer and purchasing rights |
| Payment | PayerProfile | `PayerId` | Manage payment profiles |
| Fulfillment | Recipient | `RecipientId` | Identify the recipient of goods |

In a gift purchase transaction, the buyer, the payer, and the recipient may be three different people. You should not force every context to share a single `CustomerId` when concepts and responsibilities differ.

When contexts need to correlate data, they can exchange via agreed identifiers or contracts. For instance, Sales sends `orderId`, `buyerReference`, and `recipientDetailsSnapshot` to Fulfillment. Payment receives `orderId` along with payment obligation details. Each context translates the data into its own internal model.

### Do Not Assume IDs Have Global Meaning

A `CustomerId` may only be unique within one tenant or one source system. When merging data from multiple organizations, `CUS-001` might appear multiple times. You need to specify a namespace or source identifier, such as `(sourceSystem, customerId)`, or issue a new global ID and store a mapping.

UUIDs reduce the risk of collision during distributed generation, yet they do not by themselves solve the problem of recognizing the same person across two systems. Two systems can issue two different UUIDs for the same human being. Identity linking is a separate business and data rule, not just a choice of ID format.

## 10. Choosing How to Generate IDs

There are several ways to generate IDs for an Entity. Each has pros and cons.

### Sequences or Auto-Incrementing Numbers

The database or a numbering service generates incrementing values such as `48291`.

Advantages:

- Compact and easy to read in logs or admin tools.
- Can be indexed efficiently in many database management systems.
- Easy to deploy when a single database or sequence service is responsible for issuing numbers.

Limitations:

- Can expose record counts or creation order if exposed directly.
- Hard to generate independently across multiple nodes without a distribution mechanism.
- Often tied to the numbering infrastructure.
- Should not be used as a business code if the business requires its own issuance rules.

### UUID

A UUID is a fixed-size identifier designed to minimize collisions during distributed generation. UUIDs can be generated in the application before saving to the database.

Advantages:

- Can be generated before persistence.
- Suitable for multi-node systems or when IDs need to be created offline.
- Does not depend on a central sequence.

Limitations:

- Long and hard to read by eye.
- Some versions have different index distribution characteristics; choose based on database and workload.
- UUID does not replace a human-readable business identifier.

### ULID or Time-Ordered Identifiers

ULID and similar formats generate IDs with a timestamp component to make sorting approximately by creation time convenient. They can fit systems that need distributed generation and approximate ordering.

However, ID order is not always business order. Machine clocks can drift, multiple events can occur simultaneously, and a transaction may be recorded late. Do not use ID ordering to replace domain time rules when ordering carries business meaning.

### Domain-Generated or Database-Generated IDs?

If an Entity needs to be referenced before saving, or needs to create an event containing its ID right during processing, generating the ID at the application/domain boundary can be convenient. If the database issues a technical key, the persistence layer can generate the key upon insert and map it back.

There is no single right choice for every system. Consider:

- At what point does the Entity need its ID?
- Are Entities created while disconnected from the database?
- Do multiple nodes create Entities concurrently?
- Does the ID appear in events or integration contracts?
- Are there security requirements or a need not to expose creation order?
- Does the ID generation approach couple the domain to the database?

## 11. Representing IDs with Dedicated Types in the Domain Model

In code, using `UUID` or `Long` directly everywhere can lead to mixing up ID types. For instance, a method taking two `UUID` parameters might accidentally pass `customerId` into the `orderId` position without the compiler catching it.

You can use a Value Object for each ID type:

```java
import java.util.UUID;

public record OrderId(UUID value) {
    public OrderId {
        if (value == null) {
            throw new IllegalArgumentException("OrderId is required");
        }
    }

    public static OrderId newId() {
        return new OrderId(UUID.randomUUID());
    }
}

public record CustomerId(UUID value) {
    public CustomerId {
        if (value == null) {
            throw new IllegalArgumentException("CustomerId is required");
        }
    }
}
```

Then method signatures express intent more clearly:

```java
public Order loadOrder(OrderId orderId) { ... }

public Customer loadCustomer(CustomerId customerId) { ... }
```

`OrderId` and `CustomerId` may both wrap a UUID, yet they are two distinct types. The compiler helps prevent passing the wrong kind of ID.

If a business identifier is needed, you can define a dedicated type:

```java
public record OrderNumber(String value) {
    public OrderNumber {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("OrderNumber is required");
        }
    }
}
```

The domain model can hold both `OrderId` and `OrderNumber` if both are meaningful. Formatting and issuance rules for `OrderNumber` should live where the numbering policy is owned, such as a domain service or an application service coordinating with a sequence provider. Avoid letting every place assemble strings in its own way.

## 12. Comparing Entities by Identity

Because an Entity is defined by identity, two instances representing the same Entity can be equal even if their attributes differ.

For example:

```text
Instance A:
  OrderId = O-100
  Status = Pending

Instance B:
  OrderId = O-100
  Status = Confirmed
```

If both instances are two loads or two representations of the same Order in the same context, they share the same identity despite differing states. Conversely:

```text
Instance C:
  OrderId = O-101
  Status = Pending
```

Instance C is a different Order even though all remaining attributes match A.

A common comparison rule is the same Entity type and the same ID within the defined identity scope. However, pay attention to the lifecycle of new Entities without an ID yet, ORM proxies, and language/framework equality rules.

### New Entities Without an ID

If the ID is assigned by the database on insert, two newly created unpersisted objects may both have `id = null`. They must not be considered the same Entity simply because both lack an ID. You can:

- issue the ID before persistence,
- use a temporary in-memory identity,
- or define equality with special handling for transient instances.

In DDD, issuing IDs early often ensures an Entity has identity right from creation. Still, this is a design decision, not a strict requirement of every persistence framework.

### Do Not Compare Entities by All Attributes

If `equals()` compares every field, an Entity could become "different" merely because its name or status changed. That contradicts the meaning of identity. For Entities, clearly define which ID governs equality; for Value Objects, compare by constituent values.

## 13. The Persistence Model Can Use a Different Key Than Domain Identity

The domain model and persistence model have different goals. The domain model expresses meaning and behavior; the persistence model organizes data for storage and querying. They can use the same ID or map between ID types.

Domain example:

```java
public class Order {
    private final OrderId id;
    private final OrderNumber number;
    private OrderStatus status;

    public Order(OrderId id, OrderNumber number) {
        this.id = id;
        this.number = number;
        this.status = OrderStatus.DRAFT;
    }

    public OrderId id() {
        return id;
    }

    public OrderNumber number() {
        return number;
    }
}
```

The persistence record may have a different structure:

```java
public class OrderRow {
    private Long id;             // Technical primary key
    private UUID orderId;        // Domain identity
    private String orderNumber;  // Business code
    private String status;
}
```

A repository or mapper converts between `Order` and `OrderRow`. The domain does not need to know how `OrderRow.id` is allocated by a sequence. If using JPA, these fields can be mapped with annotations or a separate persistence adapter; there is no need to place persistence annotations on the domain model if the architecture separates the two layers.

### When to Use the Same Key?

You can use the domain identity as the primary key when:

- The ID is generated and managed in alignment with the Entity's lifecycle.
- The key type and size satisfy storage requirements.
- No other internal key is needed for persistence or integration.
- The decision does not create unnecessary database coupling in the domain.

You can use a separate technical key when:

- The database or ORM has concrete reasons to use a surrogate key.
- Data is merged from multiple sources with different identities.
- You need to keep the business ID or domain ID independent of the storage mechanism.
- There are migration, synchronization, or multi-system mapping requirements.

What to avoid is letting technical keys leak into business interfaces simply because they are convenient to pull from an ORM.

## 14. Identity and Repositories

A repository provides a way to retrieve Entities in the language of the domain. A repository typically has methods taking the Entity's ID rather than forcing the caller to understand table structures.

For example:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId orderId);
    Optional<Order> findByNumber(OrderNumber orderNumber);
    void save(Order order);
}
```

`findById` retrieves by domain identity. `findByNumber` retrieves by business code if a use case needs lookup by order number. Both methods return an Order, yet serve different lookup patterns.

The implementation may use `order_id` or `order_number` to query. If the database has a separate internal `id`, the repository/mapper handles the translation. The caller does not need to know which column in the table serves as the primary key.

You should not name a repository method `findByDatabaseRowId` in a domain interface unless that concept genuinely belongs to the domain. The persistence adapter can know about storage keys; the domain API should speak the language of the Entity.

## 15. Business Identifiers in APIs and Integration

When designing an API, clarify which type of ID the caller is passing and what its scope is.

For example:

```http
GET /orders/ORD-2026-00125
```

This endpoint can use the order number because it is the code customers and staff know. The API will look up the Order by `OrderNumber`.

Another internal API might use a UUID:

```http
GET /internal/orders/7b82b5e0-3e8c-4d1c-9f01-6d2f0d0c6a21
```

Both endpoints may return the same resource. What matters is that the contract explicitly states which identifier is accepted, its uniqueness scope, and how not-found or invalid codes are handled.

### Avoid Accidentally Exposing Technical Keys

If an API returns `orders.id = 48291`, clients might start storing and using this value as a business identifier. Later, when migrating databases or changing the key strategy, changing it could break many clients.

This does not mean every API must use UUIDs. Some systems intentionally expose numeric keys. Evaluate security requirements, ID predictability, contract stability, and business lookup needs before deciding.

### Distinguish Internal IDs from External System Codes

When integrating with partners, the system may need to store `externalOrderId` or `providerReference`. These are codes issued by external systems and do not automatically become the internal Order's identity.

A mapping might include:

```text
OrderId:              7b82...
OrderNumber:          ORD-2026-00125
PaymentProviderRef:   pay_8JH...
ShippingProviderRef:  ship_73K...
```

Each code belongs to a different namespace and has a different owner. Do not assume `providerReference` is always system-wide unique if the provider only guarantees uniqueness within a merchant account or a time window.

## 16. Risks of Using Personal Attributes as Identity

Email, phone number, government ID number, or personal attributes can be used to search, verify, or match a person. Yet they typically come with their own rules regarding change, security, privacy, and usage scope.

Do not pick a sensitive attribute as a public key merely because it seems unique. That value may change, be reassigned, be leaked, or be prohibited from serving as an identifier in certain workflows. Use an appropriate internal ID and control how personal attributes are stored, displayed, and searched according to business and data protection requirements.

For example, `CustomerId` can be an internal UUID; email is a mutable attribute that can have a unique constraint per policy; government ID numbers are stored under separate access rules. The three values should not be collapsed into a single identity concept.

## 17. Process for Choosing an Identifier for an Entity

When modeling a new Entity, you can walk through the following steps:

**Step 1: Define the Entity in context.** Describe the object, its lifecycle, and its business responsibility. For example, Order in Sales is a purchase commitment accepted under sales policy.

**Step 2: Ask how it is recognized over time.** If name, status, address, or price changes, how do we know it is still the same Entity?

**Step 3: Collect codes currently in use.** Are there internal codes, document numbers, external system codes, or database keys? Who issues and owns each code?

**Step 4: Determine uniqueness rules and scope.** Is the code unique across the whole organization, per tenant, per year, per branch, or per parent Entity?

**Step 5: Check stability.** Can the code change, be reused, be reassigned, or be affected when data is merged?

**Step 6: Choose the domain identity.** Use an ID type that is meaningful, stable, and fits how the Entity is created. If a business identifier meets all requirements, you can consider using it as the domain identity; otherwise, create a separate ID.

**Step 7: Choose the primary key for persistence.** You can use the same value as the domain ID or use a separate surrogate key. Keep appropriate unique constraints for business codes.

**Step 8: Define equality and repositories.** By which identity is the Entity compared? Does the repository retrieve by domain ID or also need lookup by business identifier?

**Step 9: Define integration contracts.** Which codes are sent externally? What are their namespaces and owners? What mapping does the receiving context need?

## 18. Checklist of Questions to Evaluate an ID Choice

| Question | What Needs Confirmation |
|---|---|
| Does this value distinguish two Entities of the same type? | Uniqueness rules and applicable scope |
| Does the value change during the lifecycle? | Change or stability policy |
| Who generates and manages the value? | Domain, application, database, or external system |
| Do business users need to read or communicate this code? | Whether a separate business identifier is needed |
| Can the code collide across tenants or data sources? | Namespace and mapping strategy |
| Does the Entity need to be referenced before saving? | Timing of ID generation |
| Does data need to be merged from multiple systems? | Surrogate/domain ID and mapping table |
| Does the code contain sensitive data or reveal ordering? | Exposure and ID protection approach |
| Does persistence need a separate key? | Mapping between domain ID and primary key |

No single ID format fits every Entity. A good choice must answer these questions with clear rules.

## 19. Common Mistakes

**Using name as identity.** Names can collide or change. Use a stable identity and keep the name as a descriptive attribute.

**Using email or phone number as identity without examining the lifecycle.** These values can change or be reused. Clarify whether they are lookup identifiers or true identities.

**Using an auto-incrementing database key as a business code.** This can expose creation order and couple APIs to storage. Only expose it when that is an intentional decision.

**Assuming UUIDs automatically solve all identity problems.** UUIDs reduce collision risk during distributed generation, yet they do not prove two records from two systems represent the same person or product.

**Assuming a business identifier is always globally unique.** Codes may only be unique per tenant, branch, year, or document type. Document the scope explicitly.

**Comparing Entities by all fields.** A change in status or address should not turn an Entity into a different object. Equality must be based on identity per the model.

**Letting persistence keys leak into domain interfaces.** The domain should use `OrderId`; the repository adapter is responsible for converting to a technical key if one exists.

**Sharing IDs across Bounded Contexts without reason.** Contexts can have separate identities for distinct concepts. Communicate via meaningful contracts and mappings.

## 20. Self-Check Exercise

A car rental platform manages a vehicle with the following information:

```text
Database id:  12045
VehicleId:    9f2c6b8d-...
LicensePlate: 51A-123.45
FleetCode:    HCM-CAR-0082
ProviderRef:  EXT-VEH-771
```

Answer the following:

1. Which value is the technical primary key, which is the domain identity, and which are business identifiers?
2. If the vehicle changes its license plate after re-registration, is the Entity still the same vehicle? Why?
3. If the vehicle is transferred from the HCM branch to another branch and `FleetCode` changes, should the identity change?
4. If a partner system also has a UUID `VehicleId`, can we assume it matches our internal `VehicleId`?
5. When two companies merge data and both have `FleetCode = CAR-0082`, what additional information is needed to distinguish them?
6. If the car rental API accepts `LicensePlate` in the URL path, what risks need to be considered?

Hints:

| Value | Possible Role | Notes |
|---|---|---|
| `12045` | Database primary key | May serve persistence only |
| `9f2c6b8d-...` | Domain identity | Maintained when the vehicle changes license plate or branch if it is still the same Entity |
| `51A-123.45` | Business registration/license plate | Can change upon re-registration and has its own legal rules |
| `HCM-CAR-0082` | Internal business identifier | Scope may depend on branch or fleet |
| `EXT-VEH-771` | Partner identifier | Needs namespace and mapping to the internal Vehicle |

This is an illustrative classification. The business must confirm whether `FleetCode` is an identity in their workflow or merely a management code. If a vehicle is sold and replaced by another vehicle carrying the same license plate or fleet code, those may be two different Entities even though some attributes match.

## Conclusion

Entity identity is a domain concept that identifies the same object throughout its lifecycle, even as state and attributes change. Business identifiers help humans and workflows look up and talk about the object. Database primary keys help the database identify data rows. The three roles can share a value, yet they must be distinguished in meaning and responsibility.

When designing, check the uniqueness, scope, stability, owner, and usage of each code. Choose a domain identity that fits the Entity's lifecycle, maintain business identifiers according to business policy, and let the persistence layer decide how to store rows. This separation keeps the domain model less coupled to the database while making system integration and evolution safer.
