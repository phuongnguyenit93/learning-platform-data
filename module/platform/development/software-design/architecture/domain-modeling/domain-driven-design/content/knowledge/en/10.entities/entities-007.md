# Distinguishing Two Entities with Identical Attributes but Different Identities

In Domain-Driven Design (DDD), an **entity** is a business object identified and tracked throughout its lifecycle by its identity. An entity's attributes may change, yet the entity remains that same object as long as its identity does not change and the business has not determined that it has ended or been replaced.

This leads to an easy point of confusion: two entities can share the exact same attribute values at a point in time and still be two different entities. Two customers with the same name and address are not necessarily one customer. Two orders with the same buyer, items, quantities, and total amount can still be two separate placements. Conversely, a customer changing their address or phone number can still be the same customer.

Therefore, when modeling entities, the team needs to distinguish **identity** from **attribute values**. Identity answers "which object is this?", while attributes describe "what characteristics does this object currently have?". This lesson explains how to recognize identity, distinguish entities from value objects, handle cases of matching attributes, and express that semantics in code.

## 1. Identity and Attributes Are Two Different Concepts

An entity typically has many attributes such as name, status, address, creation date, or monetary amount. These attributes help describe the entity, yet not every attribute defines who or which object the entity is.

For example, a customer can be described by:

- Customer code.
- Display name.
- Date of birth or founding date.
- Contact address.
- Phone number and email.
- Business relationship status.

Among these, name, address, phone number, and email can change. The customer code is typically used to identify the customer record across its lifecycle. If the customer moves, updating the address does not create an entirely new customer.

Distinguish two questions:

- **Identity:** Who or which object is this in the model?
- **Attributes:** What values and state does that object currently have?

If all attributes are used as the basis for identifying an entity, any change could cause the system to treat the old entity as gone and a new entity as having appeared. That breaks the continuity of history, relationships, and transactions that have occurred.

## 2. Two Entities with Identical Attributes Can Still Be Different

Suppose a store has two customers named "Nguyễn An" with the same date of birth and the same address. The two people can be two distinct individuals. If the system used the combination of name, date of birth, and address as identity, it might mistakenly merge their profiles.

Similarly, a customer can place the same shopping cart twice. Two orders can have:

| Attribute | Order A | Order B |
| --- | --- | --- |
| Customer | CUST-100 | CUST-100 |
| Product | SKU-01 | SKU-01 |
| Quantity | 2 | 2 |
| Unit price | 150,000 VND | 150,000 VND |
| Total amount | 300,000 VND | 300,000 VND |
| Order identity | ORD-501 | ORD-502 |

The listed business attributes are identical, yet the two order placements are two independent transactions. They can be paid, cancelled, shipped, or refunded along different paths. Merging them into one entity would lose information about two separate purchases.

Conceptually, we have:

```text
Customer
  id = CUST-100
  name = "Nguyễn An"
  address = "12 Lê Lợi"

Order A
  id = ORD-501
  customerId = CUST-100
  lines = [(SKU-01, 2)]
  total = 300000 VND

Order B
  id = ORD-502
  customerId = CUST-100
  lines = [(SKU-01, 2)]
  total = 300000 VND
```

The two orders share identical descriptive data yet have different identifiers. They are two distinct entities because the business tracks them as two independent transactions.

## 3. An Entity Changes Attributes While Keeping Its Identity

Identity maintains an object's continuity across changes. For example, customer `CUST-100` moves from an old address to a new address:

```text
Before update
  id = CUST-100
  name = "Nguyễn An"
  address = "12 Lê Lợi"

After update
  id = CUST-100
  name = "Nguyễn An"
  address = "45 Nguyễn Huệ"
```

This is still the same entity because `CustomerId` did not change. The system can record address change history, yet does not need to create a new customer simply because an attribute changed.

This is especially important for concepts with long-lived history and relationships:

- Customers have orders, contracts, and support history.
- Contracts have amendments, renewals, and effective statuses.
- Accounts have transactions and changing balances.
- Employees have title changes, department transfers, or updated contact info.

If identity is tied to mutable attributes, these relationships become hard to maintain. The system can lose historical traceability or create multiple records that appear to be the same object.

## 4. Distinguishing Entities from Value Objects

Entities and value objects are both important building blocks of a domain model, yet they determine sameness differently.

An **Entity** is identified by identity. Two instances with identical attribute values can still be two different entities if their IDs differ. An entity can change attributes and still remain itself.

A **Value Object** is defined by the values of its attributes. Two value objects with the same relevant values are considered equivalent by value, needing no separate ID to distinguish them.

For example:

| Criterion | Entity | Value object |
| --- | --- | --- |
| Means of identification | Stable identity | Values of attributes |
| Two instances with identical attributes | Can be two different objects | Usually considered equal |
| Attribute changes | Can remain the same entity | Usually produces a new value object |
| Lifecycle | Has its own identity and history | Usually replaced when value changes |
| Examples | Customer, Order, Contract | Money, Address, DateRange |

For instance, two `Money` instances worth 100,000 VND are equivalent by value. Yet two `Order` instances with a total of 100,000 VND are not thereby the same order.

```java
Money first = new Money(new BigDecimal("100000"), Currency.getInstance("VND"));
Money second = new Money(new BigDecimal("100000"), Currency.getInstance("VND"));

// Two monetary values are equivalent by value semantics.

Order orderA = new Order(new OrderId("ORD-501"));
Order orderB = new Order(new OrderId("ORD-502"));

// Two different orders even though other attributes may be identical.
```

A real-world concept is not automatically an entity or a value object. How it is modeled depends on the goals of the bounded context. For instance, an address may be a value object in a delivery context, yet a location record with its own identity and history in a facilities management context.

## 5. Identity Within a Bounded Context

In DDD, an entity's identity is understood within the scope of the model to which the entity belongs. The same real-world person can be represented by different entities in different bounded contexts.

For example:

- The sales context has `Buyer` with an ID used to manage purchasing relationships.
- The payment context has `PayerAccount` with an ID used to manage payment obligations.
- The shipping context has `Recipient` with details and an identifier for delivery.

These entities can be linked through reference codes or a shared identification mechanism, yet are not necessarily the same entity. A `Buyer` may place an order for someone else to receive; a legal entity may pay on behalf of multiple buyers.

Therefore, do not assume an ID in one context can be used as identity in another context without an explicit contract and mapping rules. Clarify:

- Which entity type the ID belongs to and which bounded context owns it.
- The ID's uniqueness scope: system-wide, one tenant, one context, or one object type.
- How other contexts are allowed to reference that ID.
- What happens when two systems use different codes for the same real-world object.
- How to handle cases when identities are merged, split, or flagged as duplicates.

## 6. Common Types of Identifiers

Identity can be represented in several ways. There is no single choice suited to every domain.

### 6.1. Technical Identifiers

A technical identifier is usually generated by the system to distinguish entities, such as a UUID, auto-incrementing number, or random string. It may carry no business meaning.

The advantage is low coupling to business attributes and staying stable when name, address, or status changes. However, uniqueness scope and generation method must be defined to avoid collisions or unnecessary database coupling.

### 6.2. Business Identifiers

Some domains have identifiers managed by the business, such as contract numbers, dossier codes, or registration numbers. This code can be used as identity if it is genuinely stable and has uniqueness rules matching the bounded context.

Not every business code is a good identity. A code might be reused, change during system migrations, or only be unique within a fiscal year. The team needs to inspect issuance rules and lifecycle before using it as identity.

### 6.3. Composite Identifiers

In some models, identity is determined by multiple components, such as `(tenantId, accountNumber)` or `(warehouseId, binCode)`. In that case, this combination must have stable and unique rules within the defined scope.

If a component of the key can change, consider using a separate stable ID and storing the business key as an attribute or alternate key.

### 6.4. Do Not Equate an ID with a Unique Attribute

An attribute may be required to be unique at a point in time, such as a login email or business registration number. Yet that does not automatically make it a long-term identity. An email can change owners, be updated, or stop being used. A uniqueness rule prevents duplicate data within a scope, whereas identity tracks the same entity over time.

The team needs to distinguish a **unique constraint** from **entity identity**. A unique constraint is a data rule; identity is how the model recognizes and tracks an object.

## 7. Expressing Identity in Java Code

In code, IDs should be represented by dedicated types to avoid confusing distinct identifier types that share the same underlying type like `String` or `UUID`.

### 7.1. Creating a Dedicated ID Type

```java
public record CustomerId(UUID value) {
    public CustomerId {
        Objects.requireNonNull(value, "value");
    }

    public static CustomerId generate() {
        return new CustomerId(UUID.randomUUID());
    }
}
```

`CustomerId` is a value object representing the identifier of the Customer entity. It can be compared by ID value, while Customer is compared by that identity.

### 7.2. Entities Compare by Identity

```java
public final class Customer {
    private final CustomerId id;
    private String name;
    private String address;

    public Customer(CustomerId id, String name, String address) {
        this.id = Objects.requireNonNull(id);
        this.name = Objects.requireNonNull(name);
        this.address = Objects.requireNonNull(address);
    }

    public CustomerId id() {
        return id;
    }

    public void changeAddress(String newAddress) {
        this.address = Objects.requireNonNull(newAddress);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (other == null || getClass() != other.getClass()) return false;
        Customer customer = (Customer) other;
        return id.equals(customer.id);
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
```

Two `Customer` objects with the same `CustomerId` are treated as the same entity in this model, even if they are two different Java instances. If their IDs differ, they are two different entities even if name and address are identical.

```java
CustomerId idA = CustomerId.generate();
CustomerId idB = CustomerId.generate();

Customer customerA = new Customer(idA, "Nguyễn An", "12 Lê Lợi");
Customer customerB = new Customer(idB, "Nguyễn An", "12 Lê Lợi");

boolean sameEntity = customerA.equals(customerB); // false

Customer reloadedCustomer = new Customer(
        idA,
        "Nguyễn An",
        "12 Lê Lợi"
);

boolean sameIdentity = customerA.equals(reloadedCustomer); // true
```

The example above assumes the ID is stably issued right at entity creation. The `equals` and `hashCode` implementation needs adjustment if the project uses an ORM generating IDs after persistence, proxies, or entity inheritance. Do not apply an implementation mechanically without checking the ID lifecycle and how the framework manages instances.

### 7.3. Do Not Use All Attributes in Entity equals/hashCode

A common mistake is using all fields of an entity to generate `equals` and `hashCode`:

```java
// Unsuitable for an entity with its own identity
return Objects.equals(name, other.name)
        && Objects.equals(address, other.address);
```

If the customer changes address, the comparison result can change even though identity did not. If two different customers share the same name and address, they might be treated as one. For entities, equality must reflect identity according to the model's rules.

## 8. Identity in Persistence and ORMs

When an entity is stored in a database, a primary key is typically used to identify the record. However, the primary key at the persistence layer and identity in the domain model are related concepts that should not be equated mechanically.

One system might use a UUID as domain identity and map it to the primary key column. Another system might use a stable business code as the primary key. What matters is that the entity's identity does not change unexpectedly during its lifecycle.

### 8.1. Reloading an Entity Does Not Create a New Identity

When a repository loads a customer from the database, it may create a new Java instance. This instance differs in memory reference from a previously loaded object, yet if it has the same `CustomerId`, they represent the same entity in the domain.

```java
Customer firstLoad = repository.findById(customerId).orElseThrow();
Customer secondLoad = repository.findById(customerId).orElseThrow();

// firstLoad == secondLoad may be false.
// Yet they represent the same entity if their identities are equal.
// firstLoad.equals(secondLoad) should reflect the domain's identity rules.
```

Within an ORM persistence context, an identity map may ensure the same record is represented by only one managed instance within that context. Yet you should not rely on object references to define business identity across requests, transactions, or processes.

### 8.2. IDs Generated Before or After Saving?

If an ID is generated by the database after insert, an entity may exist for a period with an unassigned ID. In that case, writing `equals` and `hashCode` based on ID requires careful design, especially if the entity is placed into a `HashSet` or used as a key in a `HashMap` before persistence.

One option is generating a stable ID at entity instantiation, such as a UUID. Another option is using an equality mechanism compatible with the ORM and project rules. Do not let `hashCode` change after an object has been placed into a hash-based collection.

### 8.3. Do Not Let Database Keys Dictate Business Meaning

An auto-incrementing ID can be a reasonable technical choice, yet should not be treated as a meaningful code for users or other systems without a contract. When an identifier needs to be exposed, clarify whether it is a domain ID, business key, or database key.

## 9. Duplicate Data Does Not Equal Duplicate Entity

Two entities with identical attributes can be two separate objects. Yet sometimes matching data is a sign that one real-world object was created as multiple entities due to data entry errors or synchronization. These two cases must be distinguished.

For example, a CRM system has two profiles with the same name, phone number, and email. They could be:

- Two different people sharing a family phone number or email.
- One person with two profiles due to duplicate creation by staff.
- Data imported from two sources with different identifiers.
- An individual customer and a corporate representative profile mistakenly merged.

Looking at matching attributes alone is not enough to decide to merge. The team needs to inspect data sources, transaction history, identity evidence, and business policy.

### 9.1. Equality Differs from Duplicate Detection

**Entity equality** answers whether two instances represent the same entity by identity. **Duplicate detection** finds records likely describing the same real-world object. These are two different problems.

Duplicate detection can use attributes such as name, email, phone number, address, tax ID, or matching algorithms. The result is usually a duplicate candidate requiring verification, not definite proof that two entities share the same identity.

### 9.2. Merging Entities Is a Business Decision

If the organization confirms two profiles are the same customer, merging needs to handle related associations and history. The team must decide:

- Which entity is kept as the primary identity?
- Are old IDs kept as aliases or redirects?
- How are orders, contracts, invoices, and support tickets re-linked?
- Which source resolves conflicting data?
- Does an audit trail of the merge decision need to be kept?
- How are integrated systems notified and references updated?

Do not merely delete one record and overwrite the attributes of the remaining one. Merging can affect history, legal compliance, accounting, and traceability.

### 9.3. One Entity Can Have Multiple External Codes

When integrating multiple systems, the same internal entity may be referenced by multiple external IDs. Store explicit mappings rather than assuming all systems share a single code.

```text
Internal Customer: CUST-100
  CRM reference: CRM-8831
  ERP reference: AR-2207
  Support reference: CS-1940
```

External codes are identifiers within their respective system scopes. They help link and reconcile, yet do not necessarily replace the internal context's `CustomerId`.

## 10. Process for Determining Identity When Modeling

When analyzing a business concept, the team can use the following steps to decide whether it is an entity and how identity should be determined.

### Step 1: Identify the Tracked Object

Ask whether the business needs to track this object across multiple points in time. Does it have its own history, state, relationships, or transactions? If it only needs to represent a value at the time of use, it may fit a value object better.

### Step 2: Find Identification Criteria

Ask what makes this object remain itself after attributes change. Is there a dossier code, contract number, internal ID, or a stable identification rule?

### Step 3: Test the Identical-Attributes Case

Present two objects with the same name, creation date, monetary amount, or content. Does the business consider them the same object? If not, a separate identity is needed to distinguish them.

### Step 4: Test the Attribute-Change Case

Ask whether changing the address, name, status, or another value turns the entity into a new object. If not, those attributes should not serve as identity.

### Step 5: Define ID Scope and Lifecycle

Clarify in what scope the ID is unique, who creates it, whether it can change or be reused, and what happens when the entity is cancelled, archived, or merged.

### Step 6: Distinguish Identity from Business Keys

Determine which code is used to identify the entity and which is merely an attribute or alternate key. A code can be both a business identifier and an identity if it is stable and follows suitable rules.

### Step 7: Verify Within the Bounded Context

Confirm identity with domain experts and check how other contexts reference the entity. Do not assume global identity if the organization lacks a shared identification rule.

## 11. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Comparing entities by all attributes | Two separate entities may be merged; changing an attribute breaks equality | Compare by stable identity |
| Using name or email as identity without checking lifecycle | Value change or reuse breaks continuity | Choose a stable ID; keep email as attribute or alternate key when suitable |
| Assuming two identical records are definitely duplicates | May mistakenly merge two genuinely different objects | Use duplicate detection and separate business verification |
| Assuming different IDs always prove two real-world objects are different | Fails to detect profiles created in duplicate | Have a controlled matching and merge process |
| Using database primary key as a public business code | Creates unnecessary coupling to persistence | Distinguish database key, domain ID, and business key |
| Generating ID after persistence when hashCode was already used in a collection | Objects may not be found in hash collections | Choose a stable ID/equality strategy before placing into collections |
| Using the same ID type for different entity kinds | Can mix up CustomerId with OrderId or IDs from other contexts | Create dedicated ID types and define scope |
| Merging entities by deleting records | Loses history and reference relationships | Establish merge policy, keep aliases and audit trail when needed |

## 12. Practical Principles

When designing entities, the team should remember:

- **Identity is not all attributes.** Attributes describe an entity; identity helps track the entity over time.
- **Identical attributes do not mean the same entity.** Two objects with identical data can still have different identities.
- **Changing attributes does not necessarily create a new entity.** If identity and lifecycle remain unchanged, the entity is still itself.
- **Entity equality is based on identity.** Do not use all mutable fields to compare entities.
- **Value objects are compared by value.** Do not assign a separate identity if the concept only needs value semantics.
- **Identity has scope.** Define the bounded context, entity type, and ID uniqueness scope.
- **Distinguish duplicate detection from equality.** Data matching is a separate problem and requires verification before merging.
- **Manage stable IDs.** Consider ID generation timing, ORM, `equals`, `hashCode`, and usage in collections.
- **Preserve history when merging.** Entity merging must protect relationships, transactions, and traceability.
- **Use dedicated ID types.** Avoid confusing different kinds of identifiers merely because they are both represented by `String` or `UUID`.

An entity is not defined by how closely its attributes resemble another object. It is defined by the identity the model uses to track it and the business rules tied to that lifecycle. By clearly distinguishing identity from attribute values, the team can preserve accurate history, avoid mistakenly merging objects, design proper equality, and maintain the semantics of the domain model.

## 13. Self-Check Questions

1. Why can two entities with all identical attributes still be two different objects?
2. Is a customer who changes their address while keeping the same `CustomerId` a new entity? Explain.
3. Distinguish entity equality from value equality using the examples of `Order` and `Money`.
4. Why can the same real-world person be represented by different entities in two bounded contexts?
5. Distinguish domain identity, business key, and database primary key.
6. Should a unique email always be used as `Customer` identity? What risks need to be considered?
7. Why can duplicate detection not rely solely on an entity's `equals`?
8. When merging two customer profiles, which relationships and history need to be protected?
9. Why can IDs generated after persistence cause issues with `hashCode` and hash-based collections?
10. Design an entity with two instances sharing identical attributes but different identities, then describe how the system distinguishes them through a repository and tests.
