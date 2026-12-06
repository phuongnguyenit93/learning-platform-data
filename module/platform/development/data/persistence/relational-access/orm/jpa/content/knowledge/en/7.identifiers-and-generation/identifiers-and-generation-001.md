# Choosing Business Keys and Surrogate Keys in JPA

When mapping a Java entity to a relational database using Jakarta Persistence (JPA), one of the foundational decisions is **identifying a record by a value with business meaning or by a system-generated value**. This decision affects the primary key, table relationships, key generation, data mutability, concurrency handling, and API design.

For example, a product has `SKU = "BOOK-JPA-001"` and an account has the email address `buyer@example.com`. Both values appear to be used for searching and distinguishing objects. However, if the store changes its SKU naming policy or the customer changes their email, is the old record still the same product and the same customer? In most cases, the answer is **yes**. Therefore, a value used for business lookup is not necessarily suitable as a long-term primary key.

JPA supports both **business keys (natural keys)** and **surrogate keys**. The important thing is choosing the right one based on the nature of the business domain, while understanding the difference between **entity identity** and **data uniqueness rules**.

## 1. Identifier Concepts to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| Candidate key | Minimal set of attributes that can uniquely identify a row according to data rules | Company registration number within a clearly scoped system |
| Primary key (PK) | Key chosen as the main identifier of a row, with a PK constraint in the database | `customer_id` |
| Business/natural key | Value or set of values derived from a business concept and used to identify an object | `(tenant_id, customer_code)` |
| Surrogate key | Identifier value issued by the system, carrying no direct business meaning | `id = 851203` or a UUID |
| Alternate key | Candidate key that is unique but not chosen as the PK | `UNIQUE(tenant_id, customer_code)` when PK is `id` |
| Foreign key (FK) | Column or group of columns referencing a key allowed by the DB in another table | `order.customer_id → customers.id` |
| Composite key | Key consisting of multiple attributes | `(order_id, line_number)` |

In this lesson, **surrogate key** is distinguished from *business key*. When using these terms in a project team, it is good practice to clarify this distinction because some sources use similar phrasing for *alternate key*. A business key can still be an **alternate key with a UNIQUE constraint** even if it is not chosen as the primary key.

### Identity Differs from Descriptive Attributes

Suppose a customer registered with the email `an@example.com`, and later changed it to `an.new@example.com`. The system needs to preserve the orders, shipping addresses, and payment history of **the same user**. If email is the PK, a profile change becomes an identity change. If the PK is an immutable `customer_id`, email is just a business attribute that can be updated.

**A primary key answers "which record is this?"; a business key usually answers "by what criteria does the business identify or look up this object?".** Both questions may have the same answer in a stable data domain, but that should not be assumed by default.

## 2. What Does JPA Use the Primary Key For?

According to the Jakarta Persistence model, every entity must have an identifier described via `@Id`, `@EmbeddedId`, or other appropriate key declarations. The identifier value is the basis for the provider to recognize an entity in the **persistence context**.

~~~java
Customer a = em.find(Customer.class, 42L);
Customer b = em.find(Customer.class, 42L);

System.out.println(a == b);
// Within the same persistence context, the same entity type and the same key
// are typically represented by the same managed instance.
~~~

When mapping a primary key with `@Id`, JPA provides a consistent identity for `find`, `merge`, `remove`, entity associations, and change tracking. However, we must separate:

- **JPA identity:** entity type + primary key value in the persistence context.
- **Database primary key:** a physical constraint on the table to uniquely identify rows.
- **Java object identity:** the `==` operator comparing two object references.
- **Java object equality:** `equals()` is a contract designed by the developer; JPA does not automatically equate it with the PK in every context.

In the identity management example, `Customer.class` and `42L` together form the JPA identity. One should not infer that two detached objects with the same ID always have the same Java reference or inherently have `equals() == true`.

## 3. Business Keys: Domain-Meaningful Values

A business key originates from the organization's rules for identifying objects. For example:

- The ISO code of a country in a catalog applying a specific standard.
- An internal product code if the organization commits that each code exists uniquely and never changes throughout its lifecycle.
- An account number within a bank, accompanied by the bank code if uniqueness is only valid per bank.
- A student ID within a school, accompanied by the school identifier when managing multiple institutions.
- `(tenant_id, invoice_number)` when invoice numbers are only unique per system tenant.

A valid business key must be considered within **its scope**. For example, `invoice_number = "INV-001"` is not necessarily globally unique. Two different companies can use the same number. If the system serves multiple companies, the candidate key may be `(company_id, invoice_number)`.

### Characteristics of a Good Business Key

1. **Unique:** no two valid objects share the same value within the defined scope.
2. **Stable:** the value does not change due to edits in name, format, or normal operational workflows.
3. **Available at creation time:** no need to wait for multiple processing steps to determine the key.
4. **Never reused with a different meaning:** an old code is not reassigned to a completely different object if history still references that code.
5. **Clear comparison rules:** uppercase/lowercase, whitespace, Unicode, Vietnamese diacritics, country codes, and formatting are normalized consistently.
6. **Well-defined scope boundaries:** clear knowledge of whether uniqueness applies system-wide, per tenant, per year, or per external system.

If any of these properties is missing, choosing a business key as the PK can incur high costs when requirements change.

### Values That Seem Stable but Often Change

| Value | Why is it risky as a PK? |
| --- | --- |
| Email | Users change emails; emails may be shared or authentication policies may change |
| Phone number | Number changes, ownership transfers, number recycling, and country code issues |
| Username | Name changes may be allowed; case-insensitivity rules may change |
| SKU code | Suppliers change code standards, merge SKUs, or reorganize categories |
| License plate | Can change, depends on region and registration history |
| Employee code | May change during company mergers, unit transfers, or legacy data imports |
| Invoice number | May only be unique per issuing unit, year, or sequence |
| External system code | Partners may change formats or cancel/reassign codes |

Not all of the values above are **impossible** to use as a PK. The point is that their properties must be verified against business rules sustainable over the long term, not just based on current sample data.

## 4. Surrogate Keys: System-Issued Identity

A **surrogate key** is a value issued for the purpose of identifying a record, typically carrying no business information:

~~~text
customers
-----------------------------------------------------------
id       tenant_id    customer_code   email
-----------------------------------------------------------
1001     7            CUS-001         an@example.com
1002     7            CUS-002         binh@example.com
1003     9            CUS-001         chi@example.com
-----------------------------------------------------------
~~~

In this example:

- `id` is the surrogate PK, unique for every row in the table.
- `(tenant_id, customer_code)` is the unique business key **within each tenant**.
- The code `CUS-001` can repeat in tenant 7 and tenant 9.
- Related tables can reference `customers.id` using a single-column FK.

Surrogate keys are typically issued via a sequence, identity column, UUID, or other identifier-generation mechanism. The key point is not whether numbers or strings are used, but that **the value does not change with the object's business content**.

### Advantages of a Surrogate PK

- Stable identity when names, emails, customer codes, or business rules change.
- Easy to create compact foreign keys, especially when the surrogate is an integer.
- Limits propagating business-meaningful or sensitive data into child tables.
- Easy to represent an entity that has multiple codes from different integrated systems.
- Avoids bulk foreign key updates when the organization changes business codes.
- Can assign an identity even before receiving a code from a partner.

### Limitations of a Surrogate PK

- **Does not automatically guarantee unique business data.** If you forget a unique constraint, two rows can still share the same customer code or external code.
- Adds an extra column and usually an index compared to using the business key directly as the PK.
- Requires an additional query by business key when users only know the external code.
- The ID generation strategy can affect insert performance and how distributed applications allocate codes.
- A surrogate ID is a technical identifier and does not automatically imply permission to view/edit a record.

Many systems fit a hybrid model: **surrogate key as PK, business key constrained with UNIQUE**.

## 5. Comparison Table of the Two Strategies

| Criterion | Business Key as PK | Surrogate Key as PK |
| --- | --- | --- |
| Meaning | Identity reflects business domain | Identity has only technical meaning |
| Value source | Business rules / partners / users | System-generated or distributed |
| Risk of change | Depends on business policy | Low if ID is designed as immutable |
| Foreign keys | Can be wide or multi-column | Usually a simple single column |
| User recognition | Readable and directly communicable | Usually meaningless to end users |
| External integration | May require handling source code changes | Can store multiple external codes as attributes |
| Business duplicate prevention | PK only blocks duplicates on the chosen PK value | Needs additional UNIQUE constraint for the business key |
| Model simplicity | Advantageous if the business key is truly simple and immutable | Advantageous when the domain evolves or has multiple data sources |
| Cross-system identity coupling | Easily coupled tightly to one business code | Can decouple internal ID from integration codes |

The choice has no single right answer for every table. For example, a country catalog table using ISO standard two-letter codes that are stable within the business scope can use the code as its PK. However, a customer account table usually needs a durable identity independent of email and phone number.

## 6. JPA Example: Using a Business Key Directly as `@Id`

Suppose an application has a currency code table in a small dataset, managed by a three-character code, and business rules forbid modifying the code after creation. The code is a justified choice as a natural PK.

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "currencies")
public class CurrencyInfo {

    @Id
    @Column(name = "code", length = 3, nullable = false, updatable = false)
    private String code;

    @Column(name = "display_name", nullable = false, length = 100)
    private String displayName;

    protected CurrencyInfo() {
        // JPA requires an appropriate no-arg constructor.
    }

    public CurrencyInfo(String code, String displayName) {
        this.code = code;
        this.displayName = displayName;
    }

    public String getCode() {
        return code;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

Because `@Id` is placed on the field, the mapping uses **field access**. Rows are identified by codes such as `VND` or `USD`:

~~~java
CurrencyInfo vnd = em.find(CurrencyInfo.class, "VND");
~~~

Illustrative DDL:

~~~sql
CREATE TABLE currencies (
    code VARCHAR(3) PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);
~~~

**Important point:** the `code` field is assigned by the application before `persist`. There is no reason to use `@GeneratedValue` for a code determined by business rules. `updatable = false` is mapping metadata instructing the provider not to include this column in regular UPDATE statements; it does **not** replace immutability enforcement by the application and database.

If standard codes are later changed or the organization allows entering a replacement code, migration policies and FKs must be considered. Even catalog codes are not inherently immutable forever.

## 7. JPA Example: Surrogate PK and Unique Business Key

In a multi-tenant customer management application, a customer has:

- `id`: internal identifier, immutable.
- `tenantId`: owning tenant.
- `customerCode`: customer code unique within the tenant.
- `email`: contact information that can change.

This is a design that is usually easier to maintain when customer codes can be changed according to business workflows.

### 7.1. Entity Definition

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

@Entity
@Table(
    name = "customers",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_customer_tenant_code",
        columnNames = {"tenant_id", "customer_code"}
    )
)
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false, updatable = false)
    private Long tenantId;

    @Column(name = "customer_code", nullable = false, length = 40)
    private String customerCode;

    @Column(name = "email", length = 320)
    private String email;

    protected Customer() {
    }

    public Customer(Long tenantId, String customerCode, String email) {
        this.tenantId = tenantId;
        this.customerCode = customerCode;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public String getCustomerCode() {
        return customerCode;
    }

    public void changeCustomerCode(String newCode) {
        this.customerCode = newCode;
    }

    public String getEmail() {
        return email;
    }

    public void changeEmail(String newEmail) {
        this.email = newEmail;
    }
}
~~~

In this entity, `@GeneratedValue(strategy = GenerationType.IDENTITY)` requests generating a surrogate ID via the identity mechanism supported by the database/provider. The `@UniqueConstraint` annotation expresses metadata that the combination `(tenant_id, customer_code)` must be unique during schema generation. **The running database must actually have the corresponding unique constraint**; the annotation alone does not ensure an already deployed schema is updated.

### 7.2. Corresponding DDL in PostgreSQL

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_code VARCHAR(40) NOT NULL,
    email VARCHAR(320),
    CONSTRAINT uq_customer_tenant_code
        UNIQUE (tenant_id, customer_code)
);
~~~

To find a customer by business code:

~~~java
Customer customer = em.createQuery(
        "SELECT c FROM Customer c "
      + "WHERE c.tenantId = :tenantId "
      + "AND c.customerCode = :customerCode",
        Customer.class)
    .setParameter("tenantId", 7L)
    .setParameter("customerCode", "CUS-001")
    .getSingleResult();
~~~

`getSingleResult()` throws an exception if no result is found or if the result does not match expectations. Real-world applications must handle the not-found case according to business protocols; database uniqueness helps eliminate multiple results for the specified key combination.

### 7.3. Why Must the Unique Constraint Still Be Kept?

If only `id` is used as the PK, the database can still accept two rows:

~~~text
id=1001, tenant_id=7, customer_code=CUS-001
id=1004, tenant_id=7, customer_code=CUS-001
~~~

The two rows have two different surrogate IDs, so the primary key **does not detect duplicate customer codes**. The unique constraint on `(tenant_id, customer_code)` is what enforces the business rule. This is the most important difference when using a surrogate PK: **a technical key does not replace business duplicate control**.

## 8. Foreign Keys and the Cost of Changing Business Codes

Suppose a customer has many orders. When using a surrogate PK, the JPA association can be written as:

~~~java
package com.example.persistence;

import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "sales_orders")
public class SalesOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected SalesOrder() {
    }

    public SalesOrder(Customer customer) {
        this.customer = customer;
    }
}
~~~

Illustrative DDL:

~~~sql
CREATE TABLE sales_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_sales_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
~~~

If the customer changes their code from `CUS-001` to `CUS-NEW-001`, only the `customers.customer_code` column needs to change; `sales_orders.customer_id` still references the same customer.

If the PK were a business code string and child tables directly referenced that code, changing the code could require:

- Updating foreign keys across multiple tables or configuring an appropriate `ON UPDATE CASCADE`.
- Reviewing impacts on indexes, history, synchronization systems, and APIs.
- Handling transactions when updating multiple relationships.
- Avoiding disruption from external data still holding the old code.

Surrogate keys reduce this coupling, but **do not automatically solve tenant isolation requirements**. In multi-tenant systems, queries must filter by tenant properly; if you want the database to prevent cross-tenant references via FK structure, you may need to include `tenant_id` in unique keys and composite foreign keys or apply an appropriate schema/row-level security model.

## 9. Surrogate Key Generation Strategies in JPA

JPA defines `@GeneratedValue` to instruct the provider to generate an identifier value using an appropriate strategy. This **only applies to ID allocation**, and does not turn that key into a business key.

| Strategy | Concept | Considerations |
| --- | --- | --- |
| `GenerationType.IDENTITY` | Database generates ID on INSERT into an identity column | Simple; timing of ID availability and batching depend on provider/DBMS |
| `GenerationType.SEQUENCE` | Retrieves ID from a sequence | Can allocate before INSERT and optimize block allocation; requires an appropriate sequence |
| `GenerationType.TABLE` | Uses a special table to issue IDs | Portable in some environments but carries contention risks |
| `GenerationType.AUTO` | Lets the provider choose the strategy | Behavior depends on provider and dialect |
| `GenerationType.UUID` | Requests UUID generation as supported by modern specs | Requires a supporting Jakarta Persistence/provider version; consider column type and indexing |

### 9.1. SEQUENCE

~~~java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "customer_seq_gen")
@SequenceGenerator(
    name = "customer_seq_gen",
    sequenceName = "customer_id_seq",
    allocationSize = 50)
private Long id;
~~~

On a DBMS supporting sequences, IDs can be allocated before INSERT. `allocationSize` allows the provider to fetch a batch of IDs to reduce sequence calls depending on the implementation mechanism; configuration must align with the physical sequence and provider optimization strategy. **Gaps in IDs are normal** due to rollbacks, caches, block allocation, or aborted transactions. Do not use a surrogate ID as a business sequence number requiring continuity.

### 9.2. UUID

In newer Jakarta Persistence versions supporting `GenerationType.UUID`, you can declare:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import java.util.UUID;

@Entity
public class Document {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    protected Document() {
    }
}
~~~

`GenerationType.UUID` was added in Jakarta Persistence 3.1; projects on older versions may need provider-specific mechanisms. Do not assume UUIDs are generated using a specific algorithm version unless guaranteed by your stack.

UUIDs are convenient when generating IDs in a distributed manner before hitting the database or coordinating multiple data sources. In return, key/index size and key locality differ from sequential numbers. If time-ordered IDs are required, you must choose and verify an ID generation mechanism with that property; **do not use an ID value in place of a business timestamp**.

### 9.3. IDENTITY, SEQUENCE, and Batch Inserts

With `IDENTITY`, the provider typically needs to interact with the database to receive the ID after INSERT, which can limit batching optimizations in some providers. `SEQUENCE` can be more favorable when pre-allocating multiple IDs, depending on the DBMS and configuration.

Deciding to use a surrogate key and deciding **which algorithm allocates the surrogate key** are two separate steps. First determine the identity model; then select an ID allocation mechanism matching DBMS capabilities and write workload requirements.

## 10. When a Business Key Consists of Multiple Attributes

A business key does not have to be a single string. For example, an item is identified by `(tenant_id, catalog_code)`, because the catalog code is only unique within a tenant.

If you truly want to use this combination as the PK, JPA supports composite keys via `@EmbeddedId` or `@IdClass`.

### 10.1. Declaring `@EmbeddedId`

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class CatalogEntryId implements Serializable {

    @Column(name = "tenant_id")
    private Long tenantId;

    @Column(name = "catalog_code", length = 40)
    private String catalogCode;

    protected CatalogEntryId() {
    }

    public CatalogEntryId(Long tenantId, String catalogCode) {
        this.tenantId = tenantId;
        this.catalogCode = catalogCode;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public String getCatalogCode() {
        return catalogCode;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof CatalogEntryId)) {
            return false;
        }
        CatalogEntryId that = (CatalogEntryId) other;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(catalogCode, that.catalogCode);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, catalogCode);
    }
}
~~~

Entity using the composite key:

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "catalog_entries")
public class CatalogEntry {

    @EmbeddedId
    private CatalogEntryId id;

    @Column(name = "unit_price", nullable = false, precision = 12, scale = 2)
    private BigDecimal unitPrice;

    protected CatalogEntry() {
    }

    public CatalogEntry(CatalogEntryId id, BigDecimal unitPrice) {
        this.id = id;
        this.unitPrice = unitPrice;
    }

    public CatalogEntryId getId() {
        return id;
    }
}
~~~

Finding by composite key:

~~~java
CatalogEntryId key = new CatalogEntryId(7L, "CAT-001");
CatalogEntry entry = em.find(CatalogEntry.class, key);
~~~

Corresponding DDL:

~~~sql
CREATE TABLE catalog_entries (
    tenant_id BIGINT NOT NULL,
    catalog_code VARCHAR(40) NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (tenant_id, catalog_code)
);
~~~

**Note:** the composite key class must design `equals` and `hashCode` semantics based on the identifier components, have an appropriate no-arg constructor, and follow other JPA requirements. Composite key values should be treated as immutable after the entity has been persisted. With a mutable key, changing a component can break entity identification in the persistence context and referencing FKs.

### 10.2. Trade-offs of Composite Keys

Composite keys can be very natural for the business domain and prevent duplicates via the PK. However:

- Every child table referencing that key may need multiple FK columns.
- APIs must pass all key components.
- If one component changes, updating PKs and FKs can be complex.
- Wide keys can make indexes and joins heavier.
- Entity mapping, queries, and serialization usually involve more boilerplate code.

Therefore, if `catalog_code` might change, an alternative is creating `catalog_entry_id` as a surrogate PK, keeping `UNIQUE(tenant_id, catalog_code)`, and having child table FKs reference the ID.

## 11. Cases Where Composite Keys Remain a Good Choice

You should not assume every composite key must be converted into a surrogate. Composite keys are appropriate when **the row's identity truly depends on a stable combination of identifiers**.

For example, an associative table with attributes:

~~~sql
CREATE TABLE user_roles (
    user_id BIGINT NOT NULL,
    role_id BIGINT NOT NULL,
    granted_at TIMESTAMP NOT NULL,
    PRIMARY KEY (user_id, role_id),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (role_id) REFERENCES roles(id)
);
~~~

If the rule is "each user has at most one assignment relationship per role", the `(user_id, role_id)` combination is the natural PK of the join row. Adding `user_role_id` is another option, but even then you **still need UNIQUE(user_id, role_id)** to prevent duplicate assignments.

Another example is order lines with `(order_id, line_number)`. A stable line number within an order can be a PK, but if users are allowed to reorder lines, you must distinguish **display sequence number** from **line identifier**. In that case, a surrogate ID per line may cause fewer cascading changes.

## 12. Using `@MapsId` When a Key Depends on a Parent Entity

JPA has `@MapsId` to map part or all of an entity's key from an association with another entity. For example, an order line using `order_id` and `line_number` as a composite key:

~~~java
@Embeddable
public class OrderLineId implements Serializable {

    private Long orderId;
    private Integer lineNumber;

    protected OrderLineId() {
    }

    public OrderLineId(Long orderId, Integer lineNumber) {
        this.orderId = orderId;
        this.lineNumber = lineNumber;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderLineId)) return false;
        OrderLineId that = (OrderLineId) other;
        return Objects.equals(orderId, that.orderId)
            && Objects.equals(lineNumber, that.lineNumber);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNumber);
    }
}
~~~

~~~java
@Entity
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    @MapsId("orderId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private SalesOrder order;

    protected OrderLine() {
    }
}
~~~

The snippets assume the corresponding annotations and classes `Serializable`, `Objects`, `FetchType`, and `SalesOrder` are imported. `SalesOrder` is the entity with a `Long` identifier from the previous example. `@MapsId("orderId")` declares that the `orderId` component of the composite key is tied to the identifier of the `order` association; the provider coordinates the FK and ID values.

This is a useful JPA capability for parent-dependent key models, but it is **not mandatory** simply because a table has an FK. With a single-column surrogate PK, usually only `@ManyToOne` and `@JoinColumn` are needed, as shown in Section 8.

## 13. Business Key Uniqueness Must Be Enforced by the Database

Suppose two requests concurrently create a customer with the code `CUS-001`:

~~~text
Request A                         Request B
    |                                 |
SELECT CUS-001 does not exist     SELECT CUS-001 does not exist
    |                                 |
INSERT customer(id=1001, ...)     INSERT customer(id=1002, ...)
    |                                 |
    +--------- RACE CONDITION --------+
                    |
        UNIQUE(tenant_id, customer_code)
            at the database decides
~~~

If the application only performs a pre-check with SELECT while the database lacks a unique constraint, both requests can create duplicate business key records. **Pre-checking does not replace a constraint** because another request can arrive in the window between the check and the write.

When the database has a unique constraint, a conflicting operation may be blocked, wait and then fail, or throw an error at flush/commit depending on the DBMS, isolation level, and transaction state. The application needs to roll back properly and translate the error into a business message such as "Customer code already exists".

### JPA Metadata and Physical Constraints Are Different Things

~~~java
@Column(name = "customer_code", unique = true)
private String customerCode;
~~~

`unique = true` is metadata that may be used when JPA generates the schema; it does not prove the running database actually has the constraint. For multi-column uniqueness, `@Table(uniqueConstraints = ...)` expresses the metadata clearly, but corresponding migrations are still required.

For example, a multi-tenant system needs:

~~~sql
CONSTRAINT uq_customer_tenant_code
    UNIQUE (tenant_id, customer_code)
~~~

Placing `UNIQUE(customer_code)` alone would be wrong if tenants are allowed to share the same code. Conversely, placing UNIQUE per tenant when the business requires globally unique codes is also the wrong scope.

## 14. Subtle Details Affecting "Uniqueness"

### 14.1. Case Sensitivity and Code Normalization

A database may use a case-sensitive or case-insensitive collation. If the business considers `CUS-001` and `cus-001` to be the same code, a unified mechanism must be chosen:

- Normalize to a canonical code before saving, for example using an explicit uppercase policy.
- Or use an appropriate collation, expression index, or generated column supported by the DBMS.
- Ensure the **unique constraint** enforces the same comparison semantics that the application uses.

Example rule for ASCII product codes:

~~~java
import java.util.Locale;

public static String normalizeCode(String input) {
    if (input == null) {
        throw new IllegalArgumentException("Code must not be null");
    }
    String result = input.trim().toUpperCase(Locale.ROOT);
    if (result.isEmpty()) {
        throw new IllegalArgumentException("Code must not be empty");
    }
    return result;
}
~~~

This is only an **example rule for an enterprise-defined code type**, not a default rule for emails, personal names, or arbitrary Unicode strings. When the domain includes international characters, Unicode normalization, length, and collation must also be determined.

### 14.2. NULL and Uniqueness

UNIQUE rules for NULL values can vary across DBMSs and configuration modes. For truly mandatory business keys, set `NOT NULL` on key components and add corresponding input validation.

If a business key is not yet available at creation time, consider a surrogate PK and an appropriately conditioned unique constraint instead of using a placeholder value like `"PENDING"` for every record.

### 14.3. Soft Delete and Code Reuse

Suppose a record has `deleted_at` and the application does not physically delete rows. When "deleting" customer code `CUS-001`, the business may allow creating another customer with the same code. A table-wide unique constraint will still block this.

Some DBMSs support **partial/filtered unique indexes** on active rows, as illustrated in PostgreSQL:

~~~sql
CREATE UNIQUE INDEX uq_active_customer_tenant_code
ON customers (tenant_id, customer_code)
WHERE deleted_at IS NULL;
~~~

The snippet above only applies if the schema has a `deleted_at` column and you have chosen to **replace** the table-wide UNIQUE constraint with an appropriate mechanism; if you keep the table-wide constraint, the new index will not allow code reuse. This design depends on the DBMS and business rules and cannot be fully expressed by `@Column(unique=true)`.

### 14.4. Key Reuse in Historical Data

Even when a code has been "retired", a record may still be referenced by invoices, logs, reports, or integrated systems. If the same code is reassigned to another object, lookups by code and timestamp can become ambiguous. A clear policy on **non-reuse** is needed, or validity must be modeled by time range, tenant, and history.

## 15. Do Not Use Surrogate IDs as Business Sequence Numbers

An auto-incrementing key like `1001, 1002, 1005` is not guaranteed to be contiguous because of transaction rollbacks, sequence caches, conflicts, or parallel ID allocation. Therefore, `customer_id` should not be used as:

- Invoice numbers that must comply with numbering regulations.
- Consecutive ticket numbers where gaps are disallowed.
- Daily transaction counts.
- Information representing exact creation time.

If the domain requires continuous document numbers or rules per branch/year, a **separate business numbering mechanism** with appropriate transactions and conflict control is needed. The document number can be stored in a separate column, constrained for uniqueness within the proper scope, while keeping the surrogate PK for record identification.

Increasing surrogate IDs often correlate with ID allocation order, but do not guarantee commit order or business timestamps; do not use `ORDER BY id` instead of `ORDER BY created_at` if chronological sorting is needed.

## 16. Business Keys in Multi-System Integration

A customer may be known via:

~~~text
internal_id     = 1001
crm_customer_id = CRM-7849
erp_account_no  = A-00510
legacy_code     = OLD-101
~~~

If `crm_customer_id` is used as the application's PK, changing CRMs or merging data might require updating all FKs. A more flexible model is:

~~~sql
CREATE TABLE customer_external_ids (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    source_system VARCHAR(40) NOT NULL,
    external_id VARCHAR(150) NOT NULL,
    CONSTRAINT uq_external_customer
        UNIQUE (source_system, external_id),
    CONSTRAINT fk_external_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
~~~

In this design, `customers.id` is the internal identifier; the mapping table holds multiple business keys from external systems. The uniqueness of `(source_system, external_id)` expresses that within a given data source, each external code maps to one internal customer at a time according to the chosen rules.

If the same external code can belong to multiple tenants, `tenant_id` must be added to the uniqueness scope and relational model accordingly. If an external code can be reissued over time, versioning or validity intervals are required.

A surrogate key does not automatically solve the problem of **merging two duplicate person profiles**. That is a business entity resolution, reconciliation, audit, and controlled relationship transfer problem.

## 17. Keys in APIs: Public Identifiers and Authorization

The same surrogate ID can be used in the database and URL:

~~~text
GET /customers/1001
~~~

Or there can be a separate public ID, such as a UUID, decoupled from the internal ID. The second approach is useful when:

- You do not want to expose internal sequential numbers.
- You need distributed ID generation or reconciliation across multiple services.
- You want to change internal data storage without breaking public API contracts.

However, **UUIDs or hard-to-guess IDs do not replace access control checks**. Every API must still verify that the caller has permission to view or update the entity belonging to the corresponding tenant, organization, or owner.

Emails, identity document numbers, or sensitive information should not be used as primary path identifiers simply because they are "unique". Appearing in URLs, logs, caches, and monitoring data can introduce privacy risks.

## 18. Java `equals()` and `hashCode()` When IDs Are Generated Later

For truly immutable and unique business keys, equality based on the business key can be considered. For surrogate IDs generated at persist time, care is required:

~~~java
Customer a = new Customer(7L, "CUS-001", "a@example.com");
Customer b = new Customer(7L, "CUS-001", "b@example.com");

// Before persist, both a and b may have id == null.
~~~

If `equals()` is written simply as `Objects.equals(id, other.id)`, two new entities with `id == null` could be treated as equal even though they are different objects. If `hashCode()` is based on the ID and the ID changes from null to a number after persist, an object already placed in a `HashSet` may become hard to find.

A convention for **simple entities without inheritance** is:

~~~java
@Override
public boolean equals(Object other) {
    if (this == other) {
        return true;
    }
    if (!(other instanceof Customer)) {
        return false;
    }
    Customer that = (Customer) other;
    return getId() != null && getId().equals(that.getId());
}

@Override
public int hashCode() {
    return Customer.class.hashCode();
}
~~~

This snippet prioritizes avoiding treating two new entities with null IDs as equal and avoiding hash code changes when the ID is assigned. It is **not a formula to copy verbatim for every entity**: proxies, inheritance, provider bytecode enhancement, and large collection performance may require adjustments. If there is no real need for entity equality, keeping the default object identity is also a reasonable choice.

Avoid using Lombok `@Data` or auto-generating `equals/hashCode` across all fields of an entity with lazy associations and mutable fields; doing so can trigger extra data loads, recursion, or changing equality when business data changes.

A related principle: **never arbitrarily mutate the `@Id` field on a managed/persisted entity**. If a business key is allowed to change frequently, that is precisely why it should stay outside the primary key.

## 19. Migrating from a Business PK to a Surrogate PK in Existing Data

Suppose a legacy system has a table:

~~~sql
CREATE TABLE products (
    sku VARCHAR(80) PRIMARY KEY,
    product_name VARCHAR(150) NOT NULL
);
~~~

And the tables `order_items` and `inventory_movements` reference `products.sku`. Later, the organization allows changing SKUs and wants to move to a surrogate PK.

An architectural migration plan:

1. **Survey data and FKs:** list every table, job, API, and external system using SKU as an identifier.
2. **Add the new ID column:** choose `BIGINT`/UUID and a generation mechanism; backfill IDs for all existing data.
3. **Ensure ID uniqueness:** establish UNIQUE, NOT NULL, and the generation mechanism for new records.
4. **Add new FK columns in child tables:** populate `product_id` by joining on the old SKU; verify every row maps accurately.
5. **Update application code:** move JPA `@Id` to `id` and switch relationships to `product_id`; business logic continues looking up by SKU.
6. **Preserve SKU uniqueness:** if SKU must still be unique under current rules, add an appropriate UNIQUE constraint.
7. **Switch PK and FKs in a controlled manner:** swap constraints once data and application versions are ready, handling compatibility during rollout.
8. **Clean up the old path after verification:** stop using SKU as a technical FK in migrated components.

Do not simply change the annotation from `@Id String sku` to `@Id Long id` while the real schema and FKs still reference SKU. This migration is a **multi-table identity model change**; transactions, table locking, multi-version application rollout plans, and rollbacks must be planned according to actual infrastructure.

### Why Not Use `ON UPDATE CASCADE` Forever?

`ON UPDATE CASCADE` can help update business keys in child tables on supporting DBMSs. However, if codes change frequently or there are many consumers outside the database, each change is still a change to a **shared identity**. Surrogate keys reduce coupling, though migration decisions must weigh actual cost and compatibility needs.

## 20. Criteria for Choosing Keys When Designing a New Entity

Ask these questions in order:

1. **Does the object have an identity independent of its display attributes?** If yes, a surrogate PK usually makes sense.
2. **Is the business key truly immutable throughout its entire lifecycle?** If it might change, avoid using it as the PK.
3. **Where is the business key created?** If it depends on external systems or is only known after creation, a surrogate PK is advantageous.
4. **What is the uniqueness scope?** Global, per tenant, per organization, per year, or per time period?
5. **How many components does the key have and how long is it?** Multi-column/long-string FKs increase relationship and index complexity.
6. **Is there sensitivity or information exposure risk?** Avoid using personal data as technical IDs across many tables/APIs.
7. **Is there a need for distributed, offline, or multi-source ID creation?** Consider UUIDs or an appropriate ID allocation mechanism.
8. **If choosing a surrogate PK, which constraint will protect the business key?** Never skip this question.
9. **If choosing a business PK, what happens when a value changes or is reissued?** Have a concrete policy rather than just assuming "it probably won't change".

### Illustrative Decision Matrix

| Scenario | Typically Reasonable Choice | Notes |
| --- | --- | --- |
| User accounts where email can change | Surrogate PK | Email can be uniquely constrained per policy |
| Customers with per-tenant codes | Surrogate PK + UNIQUE(tenant, code) | Keeps ID stable while still blocking duplicate codes |
| Standard code catalogs with a small, stable set of codes | Natural PK can be used | Review policies for changing and retiring codes |
| User-role assignment table, one row per pair | Composite PK (user_id, role_id) or surrogate + UNIQUE | Choose based on whether other tables directly reference the assignment row |
| Orders with separate legal document numbers | Surrogate PK + scoped UNIQUE document number | Document number does not need to match internal ID |
| Entities imported from multiple systems with different external IDs | Surrogate PK + external IDs table | Avoids coupling to a single vendor |
| Order lines whose line numbers can be reordered | Surrogate PK for the line | Display order number is a mutable attribute |
| Resources created offline before synchronization | Distributed IDs like UUID if supported by stack | Uniqueness and column structure must be designed consistently |

## 21. Integrated Example: Ordering by Business Key, Storing Relationships by Surrogate Key

Suppose an API receives an order placement request:

~~~json
{
  "tenantId": 7,
  "customerCode": "CUS-001",
  "clientOrderRef": "WEB-2027-0001"
}
~~~

`customerCode` is the user-facing code, unique within the tenant; `clientOrderRef` is a reference code to prevent duplicate processing of an order creation request according to application rules.

The application can process it through this flow:

~~~text
API receives (tenantId, customerCode, clientOrderRef)
                |
                v
Look up Customer via UNIQUE(tenant_id, customer_code)
                |
                v
Verify tenant access permissions and business rules
                |
                v
Create SalesOrder with FK customer_id = Customer.id
                |
                v
Save clientOrderRef in a business column
and enforce scoped uniqueness/idempotency
                |
                v
Database commits transaction
                |
                v
Return orderId or public ID + status
~~~

In this case:

- The business key helps the API find the right customer in context.
- The surrogate key keeps the relationship between the order and customer stable.
- Unique constraints protect customer code and request code rules at the database level.
- The transaction ensures write operations execute consistently.
- Tenant access permissions and idempotency are the responsibility of the application along with appropriate data constraints.

Do not treat `clientOrderRef` as a surrogate PK just because it holds a seemingly unique string. A client reference code has a different scope, retry policy, and lifecycle than the order's internal identifier.

## 22. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using email as `@Id` in accounts | Changing email becomes changing PK and FKs | Use a surrogate ID and enforce email uniqueness per business rules |
| Using a surrogate ID but forgetting UNIQUE on business code | Allows creating multiple duplicate object records | Add a properly scoped unique constraint |
| Only running a SELECT duplicate check before INSERT | Race condition under concurrent requests | Use a DB unique constraint and handle conflicts |
| Using a multi-column business key as PK when components are mutable | Difficult FK updates and equality handling | Consider a surrogate PK, keeping the business key as an alternate unique key |
| Using auto-increment numbers as continuous invoice numbers | IDs have gaps and do not guarantee commit order | Implement a dedicated document numbering mechanism |
| Setting a global UNIQUE on a code only unique per tenant | Blocks valid data from other tenants | Use UNIQUE on `(tenant_id, code)` |
| Treating `@Column(unique=true)` as an existing DB constraint | Duplicate data possible if schema lacks constraint | Manage migrations and verify actual schema |
| Generating surrogate IDs with `MAX(id)+1` | Concurrency contention and duplicate IDs | Use sequence/identity/UUID or a properly designed ID service |
| Using UUID as an authorization mechanism | Exposed IDs can still be accessed | Enforce record- and tenant-level authorization checks |
| Mutating `@Id` on a managed entity | Breaks persistence context identity assumptions | Keep ID immutable; update business keys in separate columns |
| Using `equals/hashCode` based on a nullable ID | Two new entities are treated as equal | Design equality suited to entity state and provider |
| Normalizing codes in Java differently from DB collation | Duplicate data or unintended blocking | Align canonicalization and actual uniqueness enforcement |

## 23. Practical Exercises

### Exercise 1 — Customers Can Change Email

Design a customer table where accounts have a stable identity, and emails can change without duplicates according to product policy.

**Hint:** surrogate `customer_id` as PK, email as an attribute. Clearly define normalization and email uniqueness within the applicable scope. Handle unique constraint errors instead of relying solely on pre-check SELECT queries.

### Exercise 2 — Duplicate Invoice Numbers Across Branches

Branches A and B both have invoice number `2027-001`. How should uniqueness be evaluated?

**Hint:** if rules allow numbers to repeat across branches, the business key is `(branch_id, invoice_number)`, or include year/document type if required. A surrogate `invoice_id` can be the PK with a unique constraint on the business combination.

### Exercise 3 — Product Codes Can Change

Inventory, orders, and product images currently reference `product.sku`. The business team requests allowing SKU changes.

**Hint:** evaluate migrating to a stable surrogate `product_id`; plan FK migrations, store SKU history if needed, and constrain uniqueness for active SKUs.

### Exercise 4 — User and Role Join Table

Each user can only be assigned once to a role. Is it mandatory to add a `user_role_id` column?

**Hint:** not necessarily. `PRIMARY KEY(user_id, role_id)` is a valid option. If using a surrogate PK to have a separate reference to the assignment record, you still need UNIQUE across the two FKs.

### Exercise 5 — Generating IDs Across Multiple Nodes

A service receives offline records from multiple devices not yet connected to the central DB at creation time. Can it rely entirely on database auto-increment?

**Hint:** if an identifier is needed before synchronization, consider UUIDs or a distributed ID mechanism. Also design business key deduplication and idempotency when ingesting records from multiple sources.

### Exercise 6 — Username Reuse After Soft Delete

A new requirement allows reissuing a username after an old account becomes inactive. Is a table-wide `UNIQUE(username)` still suitable?

**Hint:** determine the history policy and uniqueness scope for active accounts. A partial unique index, history table, or versioning model may be needed; the choice depends on the DBMS and identifier reuse risks.

## Conclusion

**A business key expresses how the domain identifies an object; a surrogate key provides a stable technical identifier for a record.** If a business key is truly short, immutable, available upfront, and unique within a defined scope, using it as the primary key can make sense. If the business code may change, depends on external partners, contains sensitive information, or comprises multiple components, a surrogate key usually simplifies relationships and system maintenance.

In JPA, this decision is expressed via `@Id`, `@EmbeddedId`, `@IdClass`, and `@GeneratedValue`. Whichever strategy is chosen, maintain clear boundaries between **entity identity**, **business data uniqueness**, and **ID generation mechanisms**. In particular, a surrogate PK does not exempt you from designing properly scoped UNIQUE constraints in the database; and a natural PK requires a commitment to value stability throughout the data's entire lifecycle.
