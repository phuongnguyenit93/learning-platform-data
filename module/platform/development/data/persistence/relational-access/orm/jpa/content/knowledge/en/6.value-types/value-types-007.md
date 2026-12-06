# Representing Null in Multi-Attribute Structures

In a Java object model, a **value type** (*value object*) typically groups multiple attributes with a shared meaning. For example, a shipping address has `street`, `city`, and `postalCode`. Java allows the reference to the entire address object to be `null`, while also allowing an address object to exist with one or more internal fields set to `null`.

When persisting that value type with **JPA (Jakarta Persistence)**, this difference becomes important: a class annotated `@Embeddable` is typically mapped into **multiple columns on the owning entity's table**. A relational database has `NULL` per individual column, but does not by default have a separate flag column indicating "whether this address object exists."

This lesson explains **how `null` is represented in multi-attribute structures**, particularly for `@Embeddable` and `@Embedded`, when the distinction between a `null` object and an object with all `null` attributes can be lost, and how to design mappings and constraints to accurately reflect domain rules.

## 1. Distinguishing Three Levels of Null

First, separate three independent questions:

1. **Is the reference to the entire value object `null`?** For example, `order.getShippingAddress() == null`.
2. **Does the value object exist while an inner attribute is `null`?** For example, `address != null` and `address.getCity() == null`.
3. **Does a database column contain SQL `NULL`?** For example, `ship_city IS NULL`.

These three questions correspond to different layers:

```text
Java Layer
----------
shippingAddress = null
      or
shippingAddress = Address(
    street = null,
    city = null,
    postalCode = null
)
      or
shippingAddress = Address(
    street = "12 Nguyễn Trãi",
    city = "Hà Nội",
    postalCode = null
)

Database Layer (columns in the same row)
----------------------------------------
ship_street       ship_city      ship_postal_code
NULL              NULL           NULL
"12 Nguyễn Trãi"  "Hà Nội"       NULL
```

In Java, these two expressions are **not equivalent**:

```java
Address absent = null;
Address empty = new Address(null, null, null);

System.out.println(absent == null); // true
System.out.println(empty == null);  // false
```

In the second case, an `Address` instance actually exists. Methods on the instance can be invoked, the object has its own reference identity, and domain code can distinguish it from `null`.

However, if both values above are mapped into **three columns** without a presence-indicator column, they can produce **the exact same relational state**: all three columns are SQL `NULL`.

This is the primary reason why representing `null` for multi-attribute value types requires deliberate design.

## 2. How Does @Embeddable Represent Multiple Attributes with Multiple Columns?

JPA supports embedding a value type into an entity using two annotations:

- `@Embeddable`: declares a class that can be embedded and has mapped attributes.
- `@Embedded`: declares an attribute inside an entity using an embeddable type.

For standard mapping, fields of an embedded object do not form an independent table. Instead, **the corresponding columns reside on the owning entity's table**.

### 2.1. Declaring the Value Object Address

```java
package com.example.domain;

import jakarta.persistence.Embeddable;

@Embeddable
public class Address {
    private String street;
    private String city;
    private String postalCode;

    protected Address() {
        // No-arg constructor for JPA.
    }

    public Address(String street, String city, String postalCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
    }

    public String getStreet() {
        return street;
    }

    public String getCity() {
        return city;
    }

    public String getPostalCode() {
        return postalCode;
    }
}
```

`Address` is a **value type**, with no `@Entity` or `@Id` of its own. Its attributes `street`, `city`, and `postalCode` are mapped as part of the containing entity's state.

For example, an order may be delivered to an address or picked up in person. For pickup orders, a shipping address may not exist:

```java
package com.example.domain;

import jakarta.persistence.AttributeOverride;
import jakarta.persistence.AttributeOverrides;
import jakarta.persistence.Column;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "delivery_mode", nullable = false, length = 20)
    private String deliveryMode;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(name = "ship_street", length = 200)
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(name = "ship_city", length = 100)
        ),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(name = "ship_postal_code", length = 20)
        )
    })
    private Address shippingAddress;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String deliveryMode, Address shippingAddress) {
        this.deliveryMode = deliveryMode;
        this.shippingAddress = shippingAddress;
    }

    public Long getId() {
        return id;
    }

    public String getDeliveryMode() {
        return deliveryMode;
    }

    public Address getShippingAddress() {
        return shippingAddress;
    }

    public void changeShippingAddress(Address shippingAddress) {
        this.shippingAddress = shippingAddress;
    }
}
```

`@AttributeOverrides` maps the columns from `Address`'s attributes to `ship_street`, `ship_city`, and `ship_postal_code`. The `@Column` declarations here do not specify `nullable = false`, because the example allows the shipping address to be absent. This only configures part of the mapping metadata; the actual database schema must be kept in sync through migrations or an appropriate schema-creation mechanism.

An illustrative PostgreSQL schema:

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    delivery_mode VARCHAR(20) NOT NULL,
    ship_street VARCHAR(200),
    ship_city VARCHAR(100),
    ship_postal_code VARCHAR(20)
);
```

With this mapping, there is no single `shipping_address` column holding the entire object. The object's values are **flattened** across three columns.

### 2.2. Real-World Data Cases

| Java Value | ship_street | ship_city | ship_postal_code | Possible Domain Meaning |
| --- | --- | --- | --- | --- |
| `shippingAddress = null` | `NULL` | `NULL` | `NULL` | No shipping address, e.g., store pickup. |
| `new Address(null, null, null)` | `NULL` | `NULL` | `NULL` | Object exists, yet no field contains information. |
| `new Address("12 Nguyễn Trãi", "Hà Nội", null)` | `"12 Nguyễn Trãi"` | `"Hà Nội"` | `NULL` | Address with one attribute unprovided. |
| `new Address("12 Nguyễn Trãi", "Hà Nội", "100000")` | `"12 Nguyễn Trãi"` | `"Hà Nội"` | `"100000"` | Address containing all three attributes of the sample model. |

The first two rows **cannot be distinguished using these three columns alone**. When the application reads the data back, those columns do not carry enough information to tell whether the object was originally `null` or an `Address` with all fields `null`.

## 3. Null of the Whole Embedded Object vs. Null of Individual Components

For a multi-attribute value, clarify the semantics at the aggregate level.

### 3.1. When the Whole Object Is Null

```java
PurchaseOrder pickup = new PurchaseOrder("PICKUP", null);
```

From JPA's perspective, there is no address value to store. When written to the database, the address columns will hold `NULL`, assuming the schema permits it:

```sql
INSERT INTO purchase_orders (
    delivery_mode,
    ship_street,
    ship_city,
    ship_postal_code
) VALUES (
    'PICKUP',
    NULL,
    NULL,
    NULL
);
```

This SQL illustrates storage semantics, not a guarantee that a provider will emit this exact statement syntax or column order. Actual SQL typically uses bound parameters and may involve fetching generated keys.

### 3.2. When the Object Is Non-Null Yet All Components Are Null

```java
PurchaseOrder draft = new PurchaseOrder(
    "DELIVERY",
    new Address(null, null, null)
);
```

Without a separate indicator field, the address columns can still be persisted as:

```text
ship_street = NULL
ship_city = NULL
ship_postal_code = NULL
```

Thus, two distinct Java states **converge onto one relational state**. This cannot be solved merely by renaming annotations, because object-presence information is not encoded in the stored data.

### 3.3. On Reload: Do You Get Null or an Empty Address?

How a JPA provider reconstructs an embedded object from a group of all-`NULL` columns can depend on the ORM vendor, version, and mapping. Some providers—including certain Hibernate configurations—treat an all-`NULL` group of embedded columns as signaling a `null` embedded value; other mechanisms or configurations may instantiate an empty object in some situations.

Therefore, **do not write domain logic that depends on preserving the distinction** between:

```java
order.getShippingAddress() == null
```

and:

```java
order.getShippingAddress() != null
    && order.getShippingAddress().getStreet() == null
    && order.getShippingAddress().getCity() == null
    && order.getShippingAddress().getPostalCode() == null
```

across a save-and-reload cycle when the schema holds only component columns. If the application needs to distinguish both states, it must **encode the difference explicitly** in the data model.

This rule applies not just to `Address`. It also arises with `Money` (amount and currency), `GeoCoordinate` (latitude and longitude), `DateRange` (start and end dates), and other multi-field composite values.

## 4. Some Values Null, Some Values Non-Null

Another situation, distinct from "all columns `NULL`," is when **only some components are missing**:

```java
Address partial = new Address(
    "12 Nguyễn Trãi",
    "Hà Nội",
    null
);
```

Database representation:

```text
ship_street      = "12 Nguyễn Trãi"
ship_city        = "Hà Nội"
ship_postal_code = NULL
```

Whenever at least one field has a value, this state can be distinguished from the all-`NULL` column group. Whether the data **is valid**, however, depends on business requirements:

- If postal code is optional in the market being served, the address above may be valid.
- If all three fields are mandatory for home delivery, this address is incomplete.
- If an address must never exist half-populated, writing a partial set of columns must be blocked.

JPA allows representing the data; it **does not decide on its own** whether the domain accepts a "partial address." That rule belongs to the domain model, validation, and data constraints.

### 4.1. Do Not Confuse Null with Empty Strings

`null`, `""`, and `"   "` are different values in Java:

```java
String missing = null;
String empty = "";
String spaces = "   ";
```

Many databases also distinguish SQL `NULL` from empty strings, though exact rules can vary across DBMSs. For example, Oracle Database has specific behavior when handling zero-length character strings. Therefore, if the business treats empty or whitespace-only strings as "not entered," intentionally normalize or validate at the input boundary.

Example application policy:

```java
public static String blankToNull(String value) {
    if (value == null || value.isBlank()) {
        return null;
    }
    return value.trim();
}
```

This is an illustrative policy, not a mandatory JPA requirement. Trimming whitespace, accepting `null`, or keeping input strings verbatim must fit each data type.

## 5. Column-Level Nullable Mapping vs. Value-Object-Level Optionality

With `@Embedded`, nullability can be viewed at two layers:

1. **Column level:** whether each of `ship_street`, `ship_city`, and `ship_postal_code` permits SQL `NULL`.
2. **Aggregate level:** whether a shipping address can be absent altogether, and if present, which fields are required.

`@Embedded` does not provide an `optional` parameter working like `@ManyToOne(optional = ...)` to automatically define rules for the entire multi-column group. If an address must be required, relying solely on the `@Embedded` annotation is insufficient across all layers.

### 5.1. @Column(nullable = false) Applies to Columns

For example:

```java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "street",
        column = @Column(name = "ship_street", nullable = false)
    ),
    @AttributeOverride(
        name = "city",
        column = @Column(name = "ship_city", nullable = false)
    ),
    @AttributeOverride(
        name = "postalCode",
        column = @Column(name = "ship_postal_code", nullable = false)
    )
})
private Address shippingAddress;
```

This configuration specifies that the three columns **do not accept SQL `NULL`**. If the actual schema has matching `NOT NULL` constraints, an order without an address cannot be written successfully. This works when **every order must always have an address**, but does not fit the `PICKUP` order example where no address is needed.

`nullable = false` itself is primarily mapping/schema metadata. Automatic table creation or updates depend on deployment setup. **Actual database constraints** are the final safeguard against invalid data from other write paths.

### 5.2. Object-Level and Component-Level Validation

If an address is **optional**, yet *once supplied its fields must be complete*, Bean Validation can be used:

```java
import jakarta.persistence.Embeddable;
import jakarta.validation.constraints.NotBlank;

@Embeddable
public class Address {
    @NotBlank
    private String street;

    @NotBlank
    private String city;

    @NotBlank
    private String postalCode;

    protected Address() {
    }

    public Address(String street, String city, String postalCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
    }
}
```

In the entity:

```java
import jakarta.persistence.Embedded;
import jakarta.validation.Valid;

@Valid
@Embedded
private Address shippingAddress;
```

With Jakarta Bean Validation, `@Valid` requests deep validation of `Address`'s fields when validation runs. Under standard cascaded validation, **`shippingAddress == null` is skipped**, whereas an `Address` instance with `null` or whitespace-only fields violates `@NotBlank`.

Key distinctions:

- `@NotBlank` validates **String values** during validation.
- `@Valid` cascades validation into nested objects; it does not itself require the object to be non-`null`.
- Place `@NotNull` on `shippingAddress` if **the entire address must exist**.
- `@Column(nullable = false)` expresses a requirement on **column SQL NULL**; it is not equivalent to `@NotBlank` regarding empty strings and whitespace.

The application must configure Bean Validation appropriately. When integrated with JPA, constraints can be checked at lifecycle events; for API requests, validation is also commonly run before passing data into entities. Database constraints remain valuable to guard data across all write paths.

### 5.3. The "Either All Null or All Complete" Constraint

If the database must allow omitting an address while rejecting a partially populated address, add a `CHECK` constraint. PostgreSQL example:

```sql
ALTER TABLE purchase_orders
ADD CONSTRAINT ck_shipping_address_complete
CHECK (
    (
        ship_street IS NULL
        AND ship_city IS NULL
        AND ship_postal_code IS NULL
    )
    OR
    (
        ship_street IS NOT NULL
        AND ship_city IS NOT NULL
        AND ship_postal_code IS NOT NULL
    )
);
```

Valid state table under this constraint:

| ship_street | ship_city | ship_postal_code | Accepted? |
| --- | --- | --- | --- |
| `NULL` | `NULL` | `NULL` | Yes: no address. |
| Non-null | Non-null | Non-null | Yes: complete address under three-field definition. |
| Non-null | `NULL` | Non-null | No: partial address. |
| `NULL` | Non-null | `NULL` | No: partial address. |

The constraint above checks only `NULL`, not empty `""` or whitespace strings. If blank values must also be rejected, combine application validation with appropriate database constraints.

If `postalCode` is optional, the rule can change to: **either the entire address is absent** or **both street and city are present**, while postal code may be `NULL`. Constraints must accurately reflect the domain model.

## 6. Designing Explicit Absent States in the Domain Model

When a value object is optional, the application should establish **one consistent convention**. For example:

- `null` means **no address** (customer chose store pickup).
- Non-`null` `Address` means **a valid address exists**.
- `Address(null, null, null)` and partial addresses are **disallowed** from entering a confirmed order's state.

This convention resolves the ambiguity at the domain side: there is no need to preserve a difference between "empty object" and "no object," because the application actively forbids meaningless empty states.

A factory method can enforce validation when constructing the value:

```java
import jakarta.persistence.Embeddable;

@Embeddable
public class Address {
    private String street;
    private String city;
    private String postalCode;

    protected Address() {
    }

    private Address(String street, String city, String postalCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
    }

    public static Address of(
            String street,
            String city,
            String postalCode) {
        if (street == null || street.isBlank()) {
            throw new IllegalArgumentException("Street is required");
        }
        if (city == null || city.isBlank()) {
            throw new IllegalArgumentException("City is required");
        }
        if (postalCode == null || postalCode.isBlank()) {
            throw new IllegalArgumentException("Postal code is required");
        }
        return new Address(
            street.trim(),
            city.trim(),
            postalCode.trim()
        );
    }
}
```

This is **a different design variant** of the `Address` class in the first example. Standalone Java examples illustrate different policies, not code meant to be combined into one file simultaneously.

Using the value object as above:

```java
PurchaseOrder pickup = new PurchaseOrder("PICKUP", null);

PurchaseOrder delivery = new PurchaseOrder(
    "DELIVERY",
    Address.of("12 Nguyễn Trãi", "Hà Nội", "100000")
);
```

Domain operations must consistently go through the valid creation API. JPA can still instantiate entities/embeddables via its own mechanism on load, and non-JPA write paths can bypass factories. Therefore, combine domain invariants with validation and database constraints.

**Do not use `Optional<Address>` directly as an `@Embedded` field assuming every JPA provider will map it portably.** You can return `Optional<Address>` from a reader method or service layer:

```java
public java.util.Optional<Address> shippingAddress() {
    return java.util.Optional.ofNullable(this.shippingAddress);
}
```

while keeping the underlying persistent field as a nullable `Address`, as supported by JPA mapping.

## 7. What If You Must Distinguish "Absent" and "Present but Empty"?

Sometimes **both states carry business meaning**. For example, a multi-step intake flow has three states:

1. **Address entry has not started**.
2. **The address section was opened, yet no field has been filled in**.
3. **Address details have been entered**.

If only the three columns `ship_street`, `ship_city`, and `ship_postal_code` are saved, states (1) and (2) can both be stored as three `NULL`s. To reconstruct accurately, you must **store additional information**.

### 7.1. Adding a Status Column for the Entire Structure

An enum or status code can be used:

```sql
ALTER TABLE purchase_orders
ADD COLUMN address_state VARCHAR(16) NOT NULL DEFAULT 'ABSENT';

ALTER TABLE purchase_orders
ADD CONSTRAINT ck_address_state
CHECK (address_state IN ('ABSENT', 'EMPTY', 'PROVIDED'));
```

The data can now be:

| address_state | ship_street | ship_city | ship_postal_code | Meaning |
| --- | --- | --- | --- | --- |
| `ABSENT` | `NULL` | `NULL` | `NULL` | Not yet started. |
| `EMPTY` | `NULL` | `NULL` | `NULL` | Address section initialized, no values yet. |
| `PROVIDED` | Non-null | Non-null | Non-null | Address has been supplied. |

The entity's status field can be mapped as an enum:

```java
public enum AddressState {
    ABSENT,
    EMPTY,
    PROVIDED
}
```

In the entity, the added field can be:

```java
@jakarta.persistence.Enumerated(jakarta.persistence.EnumType.STRING)
@jakarta.persistence.Column(
    name = "address_state",
    nullable = false,
    length = 16
)
private AddressState addressState;
```

When reading data, domain logic uses `addressState` as the source of truth for **logical address presence**. Even if the provider returns `shippingAddress == null` when all embedded columns are `NULL`, the application still distinguishes `ABSENT` from `EMPTY` using the status column. When building a DTO, `EMPTY` can be serialized as an empty structure per the API contract without forcing JPA to reconstruct an empty `Address` instance.

To prevent the status and columns from contradicting each other, add appropriate validation or `CHECK` constraints. A status column by itself does not prevent a row with `address_state = 'PROVIDED'` yet `NULL` address columns.

### 7.2. Using an Association to a Separate Table When Presence Needs Identity

Another option is storing the address in a **separate table** with an optional association, such as `@OneToOne`. When an address row exists, the existence of that row/foreign key represents "has an address," even if some columns of that row are `NULL`.

This **changes the model**: the address is no longer a simple embeddable flattened onto the same table, but data in a separate entity/table with its own lifecycle and relationship constraints. This is appropriate only when business and data design require that independence; do not create a separate table solely because `null` semantics were left undecided.

### 7.3. Do Not Assume JSON Solves Multi-Column Mapping

Some database systems support a `JSON` column or structured data type. In a JSON representation, an absent key, a `null` value, and an object with `null` fields can be distinguished per JSON and API rules.

However, this is a **different storage strategy** from `@Embedded` flattened across multiple columns. Mapping a value object into a JSON column depends on the provider, dialect, or custom converter. Do not infer that `@Embeddable` automatically saves as JSON or preserves every `null` distinction.

## 8. Querying NULL Columns in Multi-Attribute Structures

SQL uses `IS NULL` to test for `NULL` values; `= NULL` is incorrect due to SQL's three-valued logic.

To find orders where **all three address columns are `NULL`**, write:

```sql
SELECT id, delivery_mode
FROM purchase_orders
WHERE ship_street IS NULL
  AND ship_city IS NULL
  AND ship_postal_code IS NULL;
```

To find rows having **at least some address information yet incomplete**, check that at least one column is non-`NULL` and at least one column is `NULL`:

```sql
SELECT id
FROM purchase_orders
WHERE (
      ship_street IS NOT NULL
   OR ship_city IS NOT NULL
   OR ship_postal_code IS NOT NULL
)
AND (
      ship_street IS NULL
   OR ship_city IS NULL
   OR ship_postal_code IS NULL
);
```

A direct classification query:

```sql
SELECT
    id,
    CASE
        WHEN ship_street IS NULL
         AND ship_city IS NULL
         AND ship_postal_code IS NULL
            THEN 'ABSENT_OR_EMPTY'
        WHEN ship_street IS NOT NULL
         AND ship_city IS NOT NULL
         AND ship_postal_code IS NOT NULL
            THEN 'COMPLETE'
        ELSE 'PARTIAL'
    END AS address_completeness
FROM purchase_orders;
```

The label `ABSENT_OR_EMPTY` is deliberate: **looking only at component columns cannot tell whether the original Java object was `null` or empty**.

### 8.1. Caution with Null Queries on Embedded Objects in JPQL

In JPQL or the Criteria API, an expression denoting an entire multi-column `Address` may not behave like a single scalar SQL column. Support for directly testing the whole embedded object, such as:

```sql
-- Conceptual example, NOT portable JPQL across all providers:
-- WHERE o.shippingAddress IS NULL
```

can depend on how the provider translates a multi-column path. If you need an exact definition of "all columns are `NULL`," SQL queries checking each column explicitly are unambiguous; alternatively, verify JPQL/Criteria support and the generated SQL in your chosen ORM environment.

If the primary need is a **business state** like `ABSENT` vs. `EMPTY`, query the dedicated status column instead of inferring from embedded fields.

## 9. Two or More Embedded Objects in the Same Entity

An entity can embed multiple values of the same type, such as **billing address** and **shipping address**:

```text
PurchaseOrder
  billingAddress  : Address(street, city, postalCode)
  shippingAddress : Address(street, city, postalCode)
```

When flattened onto the table, distinct column groups are required:

```text
bill_street   bill_city   bill_postal_code
ship_street   ship_city   ship_postal_code
```

JPA uses `@AttributeOverride` to map each attribute accurately:

```java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "street",
        column = @Column(name = "bill_street")
    ),
    @AttributeOverride(
        name = "city",
        column = @Column(name = "bill_city")
    ),
    @AttributeOverride(
        name = "postalCode",
        column = @Column(name = "bill_postal_code")
    )
})
private Address billingAddress;
```

For `shippingAddress`, you can use the `ship_*` overrides from the earlier example. When both embed the same type, each column group **has its own nullability and completeness rules**.

For example, the billing address might always be mandatory, while the shipping address may be omitted for store pickup. In that case, do not enforce a single `nullable = false` rule on every `Address` embedding; set rules per usage context.

If an **embedded object is nested inside another embedded object**, JPA can further map the nested components into the owning entity's table. The all-`NULL` column issue continues to apply at those structural levels. The more sub-attributes and nesting levels exist, the more explicit the application must be about what "absent," "empty," and "complete" mean.

## 10. Distinguishing Value-Type Nulls from Nulls in Other Mappings

Not every entity attribute represents `null` in the same way.

| Attribute | Common Mapping | Typical Null Representation |
| --- | --- | --- |
| Single value, e.g., `String note` | `@Basic` / `@Column` | One column holds SQL `NULL`. |
| Embedded `Address` with three fields | `@Embedded` | Multiple component columns may be `NULL`. |
| Many-to-one association, e.g., `Customer customer` | `@ManyToOne` / `@JoinColumn` | Foreign key may be `NULL` if optional. |
| Collection of embeddables | `@ElementCollection` | Typically rows in a collection table; an "empty collection" differs from a `null` embedded value. |
| Composite primary key | `@EmbeddedId` | Primary key components must establish identity; **never treat a `null` embedded ID as an optional value object**. |
| Value type stored in one column via converter | `@Convert`, provider-specific mapping | Nullability of the single column and how the converter handles null data. |

Note that `@EmbeddedId` can use an `@Embeddable` class, yet **its role is completely different**: it represents the entity's primary key. SQL primary keys reject `NULL` in key components, and JPA needs a valid identifier for the entity. Never apply an "optional address" pattern to a composite primary key.

With `@ManyToOne`, a `NULL` foreign key normally expresses no link. With `@Embedded`, there is no single foreign key acting as an "object present/absent" marker; hence the ambiguity of all-`NULL` column groups stands out more clearly.

## 11. Null in DTOs, Update APIs, and Incomplete Input Data

The lifecycle of a JPA value object differs from HTTP request state. For example, in a partial update (PATCH) request, an application may need to distinguish:

```json
{}
```

from:

```json
{"shippingAddress": null}
```

and:

```json
{
  "shippingAddress": {
    "street": null,
    "city": null,
    "postalCode": null
  }
}
```

These can carry three distinct meanings:

- **`shippingAddress` omitted from the request:** keep the existing address unchanged.
- **Field present with `null`:** clear the current address.
- **Object present with all fields `null`:** user submitted an empty structure; may require a validation error or saving a separate draft state.

If all three cases pass straight into an `@Embedded` attribute without conversion rules, the business logic can accidentally lose the distinction between **omitted field** and **explicitly provided null**.

An effective design uses a **request DTO/command** at the API layer to capture update intent and validation, and only then translates it into a normalized entity/value object. Do not expect `@Embedded` or the database to resolve PATCH semantics on their own.

In particular, when users fill out multi-step forms, incomplete data does not necessarily belong in a confirmed entity's `Address`. You can separate a **draft input** model allowing empty fields from a **confirmed Address** model requiring essential fields.

## 12. Application Example: Pickup and Delivery Orders

Suppose the system mandates:

- When `deliveryMode = "PICKUP"`: no shipping address.
- When `deliveryMode = "DELIVERY"`: `street`, `city`, and `postalCode` must all be provided.
- An address with only one or two fields is rejected.

Illustrative Java model:

```java
// Address.of(...) is a factory method ensuring all three fields are valid.
PurchaseOrder pickup = new PurchaseOrder("PICKUP", null);

PurchaseOrder delivery = new PurchaseOrder(
    "DELIVERY",
    Address.of("12 Nguyễn Trãi", "Hà Nội", "100000")
);
```

At the service layer, rules can be validated before persisting:

```java
public static void validateDelivery(PurchaseOrder order) {
    boolean hasAddress = order.getShippingAddress() != null;

    if ("PICKUP".equals(order.getDeliveryMode()) && hasAddress) {
        throw new IllegalArgumentException(
            "Pickup order must not have a shipping address"
        );
    }

    if ("DELIVERY".equals(order.getDeliveryMode()) && !hasAddress) {
        throw new IllegalArgumentException(
            "Delivery order requires a shipping address"
        );
    }
}
```

This snippet assumes `Address.of(...)` guarantees objects created through the domain API have complete values. In a real application, ensure all other ingestion flows are also validated before saving.

To let the database enforce part of this rule, PostgreSQL can use a `CHECK` tied to `delivery_mode`:

```sql
ALTER TABLE purchase_orders
ADD CONSTRAINT ck_delivery_address_by_mode
CHECK (
    (
        delivery_mode = 'PICKUP'
        AND ship_street IS NULL
        AND ship_city IS NULL
        AND ship_postal_code IS NULL
    )
    OR
    (
        delivery_mode = 'DELIVERY'
        AND ship_street IS NOT NULL
        AND ship_city IS NOT NULL
        AND ship_postal_code IS NOT NULL
    )
);
```

This constraint assumes the application uses only `PICKUP` and `DELIVERY`. If additional modes exist, expand the rule accordingly. When adding the constraint to a system with existing data, legacy rows must satisfy the condition before the migration can succeed.

Controlled cases:

| delivery_mode | Address Column State | Result |
| --- | --- | --- |
| `PICKUP` | All `NULL` | Valid. |
| `PICKUP` | At least one non-null value | Invalid. |
| `DELIVERY` | All non-null | Valid per `NULL` check. |
| `DELIVERY` | All `NULL` | Invalid. |
| `DELIVERY` | Only partially populated | Invalid. |

Here, the design intentionally **rejects a non-null empty address as an invalid state**. As a result, not storing a separate presence flag for the embedded object no longer causes domain ambiguity.

## 13. Common Mistakes

### 13.1. Assuming Object Null Has Its Own SQL Column

Standard `@Embedded` flattens multiple fields onto the owning table. Without designing a status column, `null` for the entire object has no dedicated storage beyond the component columns.

### 13.2. Assuming new Address(null, null, null) Always Reloads as Non-Null

All-`NULL` columns hold no record of whether a Java object was previously instantiated. How providers reconstruct the embedded object can vary; never build a business contract on that assumption.

### 13.3. Assuming One Null Column Means the Whole Address Is Null

`ship_postal_code IS NULL` only says **the postal code** is absent. `ship_street` and `ship_city` may still be non-`NULL`. To confirm a column group is completely absent, check the entire group according to your convention.

### 13.4. Putting @Column(nullable = false) Everywhere to "Solve Null"

If a value object can validly be absent (such as the address on a pickup order), putting `nullable = false` on every column prevents saving the absent state. Express "absent or complete" accurately using validation and `CHECK` constraints.

### 13.5. Using @NotNull on Embedded Without Validating Child Attributes

`@NotNull` on the object only verifies the object reference exists. It does not ensure child fields are valid. When using Bean Validation, add `@Valid` on the object and appropriate constraints on child fields, combined with database constraints where needed.

### 13.6. Using Computed Getters to Hide Invalid Null Data

A getter such as `getCityLabel()` returning `"Not provided"` when `city == null` only changes display formatting; it does not make missing data valid. Separate display logic from data validation rules.

### 13.7. Holding Multi-Step Form Draft States in a Single Embedded Object

Draft states like "address section not opened," "opened but left blank," and "filled out" may require a separate status field or DTO. Relying solely on nullable address columns cannot preserve the difference if both map to an all-`NULL` column set.

### 13.8. Applying Embedded Nullability Rules to EmbeddedId

`@EmbeddedId` represents a composite primary key, not an optional value structure. Identifier components must be valid and SQL primary keys disallow `NULL`.

## 14. Self-Check Questions

**1. How do `shippingAddress = null` and `new Address(null, null, null)` differ in Java?**

The first has no object. The second has an `Address` object, yet all of its attributes are `null`.

**2. If `Address` maps to three columns and all three are `NULL`, can you tell whether the object was originally `null` or an empty object?**

Not from the three columns alone. Distinguishing them requires extra stored data, such as a status column, or a different model design.

**3. If only `ship_postal_code` is `NULL`, does that guarantee `shippingAddress == null`?**

No. The other columns may hold values, representing an incomplete address or a valid address with an optional postal code.

**4. Why might `@Valid` and `@NotBlank` need to be used together?**

`@Valid` tells validation to descend into the embedded object; `@NotBlank` validates string components. When the object itself is `null`, standard cascaded validation skips it; if the object must be present, also place `@NotNull` on the embedded field.

**5. Can `@Column(nullable = false)` be used for an optional address?**

If the whole object is allowed to be `null`, setting `NOT NULL` on individual address columns conflicts with having no address. Use constraints that allow **either all `NULL` or a valid combination**, rather than forcing every column to always be non-`NULL`.

**6. How do you find rows that have no address values at all?**

Use SQL `IS NULL` on **all** component columns. Never compare with `= NULL` and never check only a single column.

**7. When a form distinguishes "field not sent" from "sent null address," where should that be handled?**

In the API/DTO or command-handling layer before mapping onto the `@Embedded` entity. The database cannot infer that distinction if both produce the same set of `NULL` column values.

## 15. Core Takeaways

**Null in multi-attribute value objects is a problem spanning both the Java model and the relational model.** Java distinguishes a `null` reference from an existing object whose fields are all `null`. When `@Embedded` flattens an object into multiple columns, those two states can be stored identically as a group of SQL `NULL`s; information about object presence may not survive reloading.

A solid design decides up front: **whether the entire value may be absent, which components are mandatory when present, and whether an "empty object" carries distinct meaning**. Use factories/validation to enforce domain rules, database constraints to keep data consistent, and an explicit status indicator whenever you must distinguish situations that component columns alone cannot express.
