# Primary Keys, Business Keys, and Same-Organization Data Relationships in Hibernate ORM

## 1. When the ID Is Valid Yet Belongs to Another Organization

Imagine a SaaS sales management application serving multiple organizations. Each organization has its own customers, orders, products, and staff. Users can be members of one or more organizations, yet at any given time they may operate only on data belonging to authorized organizations.

A single-organization application might create an order like this:

~~~java
Customer customer = customerRepository.findById(customerId)
    .orElseThrow();

PurchaseOrder order = new PurchaseOrder(customer);
orderRepository.save(order);
~~~

In a multi-organization environment, this code can be seriously wrong. `customerId` might point to a `Customer` in organization B while the `Order` is being created for organization A. If the database only uses the foreign key:

~~~sql
FOREIGN KEY (customer_id) REFERENCES customers(id)
~~~

the foreign key only verifies that the Customer ID exists—it **does not verify that Customer and Order belong to the same organization**.

Example:

| Record | ID | organization_id | Meaning |
|---|---:|---:|---|
| Customer A | 21 | 7 | Customer of organization 7 |
| Customer B | 82 | 8 | Customer of organization 8 |
| New Order | 901 | 7 | Order of organization 7 |

If Order 901 references `customer_id = 82`, a foreign key on `customer_id` alone still succeeds, even though this is an **unintended cross-organization link**.

This lesson poses three separate questions:

1. **Primary key**: which columns identify a row?
2. **Business key**: within what scope does a business rule uniquely identify an object?
3. **Foreign key**: does it enforce that two related rows belong to the same organization?

Choosing a good primary key is not enough. A multi-organization system must also design business keys, foreign keys, Hibernate queries, and authorization so all layers agree on **data ownership boundaries**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish surrogate keys, natural/business keys, composite keys, and tenant/organization scope.
2. Choose between global IDs and composite primary keys (`organization_id + local_id`).
3. Design per-organization `UNIQUE` constraints for customer codes, order numbers, and business identifiers.
4. Use composite foreign keys to prevent cross-organization links.
5. Map those keys, `UNIQUE` constraints, and relationships in Jakarta Persistence/Hibernate.
6. Understand `@EmbeddedId`, `@IdClass`, `@MapsId`, and common pitfalls when mapping shared columns.
7. Write repositories/services that consistently carry a verified organization context.
8. Avoid confusing hard-to-guess IDs, Hibernate Filters, or composite keys with authorization.
9. Handle soft deletes, cross-organization transfers, and shared resources.
10. Test constraints, transactions, caches, migrations, and cross-access attack scenarios.

Examples use Java 17+, Jakarta Persistence, Hibernate ORM 6.x, Spring Data JPA, and PostgreSQL. Illustrative snippets should be placed in appropriate files/classes and aligned with your project's exact versions.

## 2. "Organization" Is a Data Boundary, Not Just a Filter Column

In multi-organization systems, common concepts include:

- **Organization**: a client company/unit using the software.
- **User**: a login identity, potentially belonging to multiple organizations.
- **Membership**: a user being granted a role within an organization.
- **Organization-owned record**: records like `Customer`, `Order`, `Invoice`, and `Product` owned by a specific organization.
- **Shared reference data**: shared lookup data such as country codes, currencies, or units of measure that belong to no single organization.

In this lesson, `organization_id` is the data ownership boundary. If your project uses the term **tenant**, confirm whether tenant and organization mean the same thing. A tenant may contain multiple organizations, or an organization may have sub-accounts; never interchange `tenant_id` and `organization_id` automatically when the domain model has multiple tiers.

### 2.1. Ownership Diagram

~~~mermaid
flowchart TD
    O[Organization] --> C[Customer]
    O --> P[Product]
    O --> R[PurchaseOrder]
    R --> I[OrderItem]
    C --> R
    U[Global User] --> M[OrganizationMembership]
    O --> M
    G[Shared Currency Catalog] -. shared lookup .-> R
~~~

Arrows show conceptual ownership/references. In the database, `Customer → Order` and `Order → OrderItem` relationships must also constrain the organization scope.

### 2.2. Two Independent Requirements

**Valid data:** an Order of organization 7 must not reference a Customer of organization 8.

**Valid access:** a user without permission in organization 8 must not read or modify Orders of organization 8.

Composite FKs solve most of **valid data**, yet do not check the logged-in user. Repository predicates, application authorization, or RLS solve **valid access**. Both are required.

### 2.3. Do Not Equate Organization ID with User ID

~~~text
user_id = 19
membership = {(19, 7), (19, 8)}
active_organization_id = 7
~~~

Logging in as user 19 does not mean that user's data belongs to organization 19. The organization context must be chosen from organizations the user is authorized for, never inferred by mistakenly assigning `userId = organizationId`.

## 3. Primary Keys, Candidate Keys, and Business Keys

### 3.1. Primary Key

A primary key identifies a row in a table and is unique and non-NULL. Example:

~~~sql
CREATE TABLE organizations (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    code VARCHAR(80) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL
);
~~~

`id` is the primary key; `code` has `UNIQUE` and therefore serves as a valid alternate/candidate key when paired with `NOT NULL`.

### 3.2. Surrogate Key

An ID carrying no business meaning:

~~~sql
id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY
~~~

or:

~~~sql
id UUID PRIMARY KEY
~~~

This is a **surrogate key**. Common advantages: stable when business names/codes change, single-column references, reduced coupling to business rules. However, table-wide ID uniqueness **does not guarantee** the row is authorized for access or belongs to the same organization in relationships.

### 3.3. Business/Natural Key

An organization may use `customer_code = C-001`, `order_number = SO-2026-00001`. These values carry business meaning and are searched, displayed, or passed through APIs.

In a multi-organization SaaS:

~~~text
Organization 7: Customer code C-001
Organization 8: Customer code C-001
~~~

These two customers are distinct entities. Hence the business key is typically the **pair `(organization_id, customer_code)`**, not `customer_code` alone.

### 3.4. Candidate Key, Alternate Key, and Index Are Not Synonymous

- `PRIMARY KEY`: the chosen primary identifier for a row.
- `UNIQUE + NOT NULL` (or equivalent structure): enforces uniqueness of a candidate key.
- Business key: a domain concept that may be constrained by `UNIQUE`.
- Regular `INDEX`: speeds up lookups; **does not forbid duplicates**.
- `FOREIGN KEY`: ensures referenced values exist in the target table's key/constraint.

A business key does not have to become the primary key; you can keep a surrogate ID as the PK and place `UNIQUE` on the business key.

## 4. Design 1 — Global ID per Table, `UNIQUE` per Organization

This is a common choice when all organizations share one database and schema.

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    organization_id BIGINT NOT NULL
        REFERENCES organizations(id),
    customer_code VARCHAR(50) NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_customers_org_code
        UNIQUE (organization_id, customer_code),
    CONSTRAINT uq_customers_org_id
        UNIQUE (organization_id, id)
);
~~~

Meaning:

- `id` identifies a Customer across the whole table.
- `organization_id` identifies the Customer's owner.
- `(organization_id, customer_code)` ensures one organization cannot have two duplicate customer codes.
- Other organizations are permitted to use the same `customer_code`.
- `UNIQUE(organization_id, id)` supports composite foreign keys from child tables in PostgreSQL.

### 4.1. Why Have `UNIQUE(organization_id, id)` When `id` Is Already `PRIMARY KEY`?

Logically, since `id` is unique, the pair `(organization_id, id)` is also unique. However, if another table wants to declare:

~~~sql
FOREIGN KEY (organization_id, customer_id)
    REFERENCES customers(organization_id, id)
~~~

PostgreSQL requires the referenced column set to have a matching `UNIQUE`/`PRIMARY KEY` constraint or unique index per PostgreSQL FK rules. A `PRIMARY KEY` on `id` alone **does not automatically provide a declared key on the `(organization_id, id)` pair** for that composite FK.

Thus, the composite `UNIQUE` looks logically redundant yet serves as the **referenced key** for the same-organization constraint. It carries index/write/storage overhead; weigh it against integrity requirements.

### 4.2. Global ID Is Not the Customer Code

A Customer can change `customer_code` from `C-001` to `C-778` while `id` stays `21`. Orders referencing `customer_id = 21` do not have to update FKs just because the customer code changed.

Conversely, if `customer_code` were the PK, changing the code would require `ON UPDATE` handling or updating many FKs. Pick a business key as PK only when it is genuinely immutable and justified by design.

## 5. Design 2 — Composite Primary Key `(organization_id, local_id)`

Another option identifies each row by the pair:

~~~sql
CREATE TABLE purchase_orders_composite (
    organization_id BIGINT NOT NULL
        REFERENCES organizations(id),
    local_id UUID NOT NULL,
    order_number VARCHAR(50) NOT NULL,
    status VARCHAR(30) NOT NULL,
    PRIMARY KEY (organization_id, local_id),
    UNIQUE (organization_id, order_number)
);
~~~

Here `local_id` need only be unique **within the organization**. In practice, a UUID can be generated globally to avoid collisions, while the PK remains `(organization_id, local_id)` by data contract.

### 5.1. Benefits

- Persistent object identity explicitly captures organization scope.
- Child FKs naturally include `organization_id`.
- Two organizations can share the same local ID without colliding on PK.
- Can align well with partitioning/sharding by organization.

### 5.2. Costs

- Every FK must carry both `organization_id` and `local_id`.
- JPA ID mapping, repository ID types, and serialization become more complex.
- Wider PKs make indexes and FKs wider, impacting storage and joins.
- Per-organization ID generators must be designed explicitly; they do not appear automatically with `@EmbeddedId`.
- Changing `organization_id` means mutating part of the PK, which should normally be disallowed.

### 5.3. Comparing the Two PK Styles

| Criterion | Global PK: `id` | Composite PK: `(organization_id, local_id)` |
|---|---|---|
| Repository ID | Simple `Long`/`UUID` | `@EmbeddedId` or `@IdClass` |
| Same-org FK | Needs composite FK + `UNIQUE(organization_id, id)` or equivalent | Natural composite FK matching PK |
| Key width | Usually narrower | Wider |
| Duplicate local IDs across orgs | No, if ID is global PK | Possible |
| Moving row to another org | Still very hard due to relations/security | Mutates PK; should be avoided |
| API/public ID integration | Must always carry org scope on lookup | Usually must pass scope + local ID pair |
| Hibernate mapping | Simpler on root entities | More complex, but makes scope explicit |

Neither choice is mandatory for all SaaS apps. What matters most is that **every relationship and query preserves the organization boundary**, not just looking neat on root tables.

## 6. Complete Database Design with Global PK and Same-Organization FKs

We use Design 1 to illustrate combining PKs, business keys, and FKs.

### 6.1. `organizations`

~~~sql
CREATE TABLE organizations (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    organization_code VARCHAR(80) NOT NULL UNIQUE,
    display_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL
);
~~~

`organization_code` is system-wide if business requires global uniqueness; it is not like `customer_code`/`order_number` that may repeat per organization.

### 6.2. `customers`

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    organization_id BIGINT NOT NULL
        REFERENCES organizations(id),
    customer_code VARCHAR(50) NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_customers_org_code
        UNIQUE (organization_id, customer_code),
    CONSTRAINT uq_customers_org_id
        UNIQUE (organization_id, id)
);
~~~

### 6.3. `purchase_orders`

~~~sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    organization_id BIGINT NOT NULL
        REFERENCES organizations(id),
    customer_id BIGINT NOT NULL,
    order_number VARCHAR(50) NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(19, 2) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    deleted_at TIMESTAMPTZ,

    CONSTRAINT uq_orders_org_number
        UNIQUE (organization_id, order_number),
    CONSTRAINT uq_orders_org_id
        UNIQUE (organization_id, id),
    CONSTRAINT fk_order_customer_same_org
        FOREIGN KEY (organization_id, customer_id)
        REFERENCES customers(organization_id, id),
    CONSTRAINT ck_order_total
        CHECK (total_amount >= 0)
);
~~~

The composite FK is the centerpiece:

~~~sql
FOREIGN KEY (organization_id, customer_id)
REFERENCES customers(organization_id, id)
~~~

An Order in organization 7 can only reference a customer matching `(7, customer_id)`. If `customer_id` exists in organization 8, **the DB rejects the `INSERT`/`UPDATE`**.

### 6.4. `order_items`

~~~sql
CREATE TABLE order_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    organization_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    line_number INTEGER NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(19, 2) NOT NULL,

    CONSTRAINT fk_item_order_same_org
        FOREIGN KEY (organization_id, order_id)
        REFERENCES purchase_orders(organization_id, id),
    CONSTRAINT uq_item_line_per_order
        UNIQUE (organization_id, order_id, line_number),
    CONSTRAINT ck_item_quantity
        CHECK (quantity > 0)
);
~~~

Thanks to the composite FK, an Item in organization 7 cannot point to an Order in organization 8. This is a **database-level constraint**, enforced even for JDBC, native SQL, or external data imports.

### 6.5. Key Tree

~~~mermaid
flowchart TD
    O[organizations PK id] --> C[customers PK id, org_id]
    O --> R[purchase_orders PK id, org_id]
    C -->|FK org_id + customer_id| R
    R -->|FK org_id + order_id| I[order_items PK id, org_id]
    C -. UNIQUE org_id + customer_code .-> K1[Customer business key]
    R -. UNIQUE org_id + order_number .-> K2[Order business key]
~~~

Composite FKs also make changing a parent's `organization_id` very hard or blocked when children exist. That is usually desirable: a row's ownership should not be transferred via an arbitrary `UPDATE`.

## 7. What Happens When the FK Is Only on `id`?

To see the difference, try a test database example.

Suppose:

~~~sql
INSERT INTO organizations(id, organization_code, display_name, status)
VALUES (7, 'ORG-A', 'Organization A', 'ACTIVE'),
       (8, 'ORG-B', 'Organization B', 'ACTIVE');

INSERT INTO customers(
    id, organization_id, customer_code, display_name
) VALUES
    (21, 7, 'C-001', 'Customer A'),
    (82, 8, 'C-001', 'Customer B');
~~~

Both rows share `customer_code` yet belong to different organizations, which is valid under the composite `UNIQUE`.

Now try:

~~~sql
INSERT INTO purchase_orders (
    organization_id, customer_id, order_number,
    status, created_at, total_amount, version
) VALUES (
    7, 82, 'SO-001',
    'DRAFT', CURRENT_TIMESTAMP, 100.00, 0
);
~~~

With a proper composite FK, the database rejects it: `(organization_id=7, customer_id=82)` does not exist in `customers`'s key pair. With only `FK(customer_id) REFERENCES customers(id)`, this operation succeeds—leaving cross-linked data.

### 7.1. Error Codes Are Not Random App Bugs

On PostgreSQL, FK violations typically return SQLSTATE `23503`. Spring/Hibernate translates this into a data-integrity exception. When encountering it:

- Roll back the failed transaction.
- Log technical details without unnecessary sensitive data.
- Return an appropriate business error, normally without disclosing which organization owns that customer ID.
- Check whether the application passed a trustworthy organization context.

Never "fix" it by dropping the FK just to make the request succeed.

### 7.2. Composite FKs Do Not Check `deleted_at`

An Order can still reference a soft-deleted Customer if the Customer row exists and the composite key remains valid. FKs check **existence and scope**, not `customer.deleted_at IS NULL`.

If business rules forbid creating new Orders for deleted Customers, the service must check active status inside an appropriate transaction while considering concurrency; the DB can also enforce additional status/constraint designs if stronger guarantees are needed.

## 8. Why Simply Adding `organization_id` to Every Table Is Not Enough

A schema:

~~~sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    organization_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL REFERENCES customers(id)
);
~~~

has `organization_id` yet **does not require** the Customer's `organization_id` to equal the Order's `organization_id`.

If you rely only on application checks:

~~~java
if (!order.organizationId().equals(customer.organizationId())) {
    throw new IllegalArgumentException("Different organization");
}
~~~

other write paths still exist: native SQL, batch imports, ETL, admin scripts, or bugs in another service. Composite FKs are a DB-level defense that those writers cannot easily bypass by accident.

### 8.1. Defense in Depth

Three layers should coexist:

1. **Service/domain**: checks organization ownership and business permissions, returning clear errors.
2. **Repository/query**: looks up entities within organization scope, never using raw client IDs alone.
3. **Database constraints**: blocks cross-FKs and duplicate business keys even when application code has bugs.

Each layer has a distinct role; adding `organization_id` without composite foreign keys leaves same-organization relationships unprotected.

## 9. Ensuring Parent and Child Share the Same Organization Across Multiple Levels

Example:

~~~text
Organization
  -> Customer
      -> PurchaseOrder
          -> OrderItem
              -> ShipmentItem
~~~

When every parent–child relationship uses a composite FK on `organization_id`, a deeply nested row cannot directly point to a parent in another organization via a valid key.

Still, do not confuse **vertical relationships** with **horizontal relationships**. For example, `Shipment` has both `order_id` and `warehouse_id`, both of which must belong to the organization:

~~~sql
CREATE TABLE shipments (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    organization_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    warehouse_id BIGINT NOT NULL,
    UNIQUE (organization_id, id),
    FOREIGN KEY (organization_id, order_id)
        REFERENCES purchase_orders(organization_id, id),
    FOREIGN KEY (organization_id, warehouse_id)
        REFERENCES warehouses(organization_id, id)
);
~~~

Protecting only `order_id` while leaving `warehouse_id` unprotected would still allow a Shipment in organization 7 to link a warehouse in organization 8.

### 9.1. Relationship Audit Rule

For every foreign key:

- Which organization owns the child table?
- Does the parent table belong to an organization or hold global data?
- Must this relationship be **same-organization**, or is it intentionally shared?
- If same-organization, which DB FK/constraint enforces it?
- If intentionally cross-organization, where is the sharing permission recorded?

Do not copy one generic FK pattern blindly across both global reference data and organization-owned records.

## 10. Business Keys Always Ask: "Unique Within What Scope?"

Common business keys:

| Object | Sample business key | Typical `UNIQUE` scope |
|---|---|---|
| Organization | `organization_code` | System-wide |
| Customer | `customer_code` | Within one organization |
| Product | `sku` | Within one organization or owned catalog |
| PurchaseOrder | `order_number` | Within one organization |
| Invoice | `invoice_number` | By organization and period/legal rules |
| Warehouse | `warehouse_code` | Within one organization |
| OrderItem | `line_number` | Within an Order owned by an organization |
| Membership | `(organization_id, user_id)` | One membership per org/user pair |
| Currency | ISO code | System-wide if global table |

Never place `UNIQUE(customer_code)` on a shared `customers` table if different organizations may use the same code.

### 10.1. Unique Constraints Prevent Races

A service check:

~~~java
if (!customerRepository.existsByOrganizationIdAndCustomerCode(
        organizationId, code)) {
    customerRepository.save(newCustomer);
}
~~~

does not guarantee uniqueness when two transactions run concurrently. Both can observe non-existence and both `INSERT`.

The database must have:

~~~sql
UNIQUE (organization_id, customer_code)
~~~

so one operation is rejected on conflict. Services can check early for UX, while `UNIQUE` is the final line of defense.

### 10.2. Normalizing Business Keys

If business treats `"c-001"`, `"C-001"`, and `" C-001 "` as the same code, a default `VARCHAR` `UNIQUE` constraint may not suffice depending on collation/database.

A PostgreSQL approach:

~~~sql
CREATE UNIQUE INDEX uq_customer_normalized_code
ON customers (
    organization_id,
    lower(btrim(customer_code))
);
~~~

Or normalize codes prior to `INSERT`/`UPDATE` with consistent `CHECK` constraints/rules. Do not create two redundant unique constraints in production; pick one clear policy, clean legacy data, and migrate cleanly.

### 10.3. Business Keys Evolving Over the Lifecycle

A Customer might change `customer_code` after a system merger while primary key `id` stays unchanged. FKs are best anchored to stable IDs rather than mutable business codes, unless domain rules dictate otherwise with an explicit `ON UPDATE`/transaction plan.

## 11. Business Keys with Namespaces or Effective Periods

Not every business key is simply `(organization_id, code)`.

For example, annual invoice numbering:

~~~sql
UNIQUE (organization_id, fiscal_year, invoice_number)
~~~

Or a multi-store organization where SKUs are unique only per store:

~~~sql
UNIQUE (organization_id, store_id, sku)
~~~

Where `store_id` is an organization-owned row, add a composite FK:

~~~sql
FOREIGN KEY (organization_id, store_id)
REFERENCES stores(organization_id, id)
~~~

Never merely add `store_id` to `UNIQUE` while overlooking whether the store belongs to the same organization.

### 11.1. Discover Business Rules Before Choosing Indexes

A question often more important than annotations:

> "May two organizations share order number `SO-001`? May two stores in the same organization share a SKU? After a soft delete, may the code be reused?"

The answers dictate the `UNIQUE` scope. Java `@Column(unique=true)` on `customer_code` is usually wrong when uniqueness is per-organization.

### 11.2. Business Keys in APIs

An endpoint might be:

~~~text
GET /organizations/7/orders/SO-001
~~~

Here `SO-001` is the business key **within organization 7**. Do not query only:

~~~sql
SELECT * FROM purchase_orders WHERE order_number = 'SO-001';
~~~

Use:

~~~sql
SELECT *
FROM purchase_orders
WHERE organization_id = 7
  AND order_number = 'SO-001';
~~~

The server must still verify the user is allowed to access organization 7; the organization ID in the URL does not grant permission by itself.

## 12. Primary Key and Public Identifier Need Not Be the Same

You can keep an internal `BIGINT` primary key and add a `public_id` `UUID`:

~~~sql
ALTER TABLE purchase_orders
ADD COLUMN public_id UUID;
~~~

After backfilling, apply `NOT NULL`/`UNIQUE` via migration. Then:

- `id`: ID optimized for FKs/internal joins.
- `public_id`: ID exposed in public APIs, less guessable than auto-increment.
- `organization_id`: scope checked by authorization.
- `order_number`: display business key following numbering rules.

### 12.1. Hard-to-Guess UUIDs Are Not Authorization

~~~text
GET /orders/550e8400-e29b-41d4-a716-446655440000
~~~

If a user in organization A obtains the public UUID of an Order belonging to organization B, the endpoint must still deny access. Unpredictable IDs only reduce enumeration in certain contexts; they do not replace access control.

### 12.2. `UNIQUE(public_id)` or `UNIQUE(org_id, public_id)`?

If `public_id` is designed to be **system-wide unique**, `UNIQUE(public_id)` makes sense. If `public_id` is unique only within an organization, use `UNIQUE(organization_id, public_id)` and include organization scope in the API.

Do not assume a 128-bit UUID can "never collide"; an explicit `UNIQUE` constraint remains valuable for integrity.

## 13. Entity Mapping with Global Surrogate Primary Keys

JPA `Customer`:

~~~java
import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(
    name = "customers",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uq_customers_org_code",
            columnNames = {"organization_id", "customer_code"}
        ),
        @UniqueConstraint(
            name = "uq_customers_org_id",
            columnNames = {"organization_id", "id"}
        )
    }
)
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(
        name = "organization_id",
        nullable = false,
        updatable = false
    )
    private Long organizationId;

    @Column(
        name = "customer_code",
        nullable = false,
        length = 50
    )
    private String customerCode;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(name = "deleted_at")
    private Instant deletedAt;

    protected Customer() {}

    public Customer(Long organizationId, String code, String name) {
        this.organizationId = organizationId;
        this.customerCode = code;
        this.displayName = name;
    }

    public Long getId() { return id; }
    public Long getOrganizationId() { return organizationId; }
    public String getCustomerCode() { return customerCode; }
}
~~~

Here the organization is set at entity creation, with no public setter to mutate `organizationId`. `updatable=false` is an instruction for Hibernate SQL `UPDATE`s, **not** an absolute immutability guarantee for native SQL/DB writers; reinforce it via domain/service rules, FKs, and database policies.

### 13.1. Do Not Rely on `@UniqueConstraint` to Generate Production DDL

When a migration tool owns the schema and Hibernate runs `validate`, `@UniqueConstraint` **does not add constraints** to the database. Matching migration SQL is required. Entity metadata and DDL should align, though DB-specific indexes may not be fully expressible through annotations.

### 13.2. Equality of Global-ID Entities

Avoid putting full object graphs, collections, or mutable business fields into `equals`/`hashCode` auto-generated by Lombok `@Data`. An ID generated after `persist` can also alter `hashCode` if implemented naively. Pick an `equals`/`hashCode` strategy consistent with Hibernate proxies and entity lifecycles, or omit overriding when ID-based entity equality is not needed.

Two Customers in two different organizations sharing a `customer_code` does not make them equal by entity identity.

## 14. Mapping `Order`–`Customer` Using a Composite FK in Hibernate

We want two columns:

~~~text
purchase_orders.organization_id
purchase_orders.customer_id
~~~

to participate together in the FK pointing to:

~~~text
customers.organization_id
customers.id
~~~

A clean mapping style with global surrogate IDs lets **scalar fields own FK writes** while using the association solely for reading/navigation:

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(
        name = "organization_id",
        nullable = false,
        updatable = false
    )
    private Long organizationId;

    @Column(name = "customer_id", nullable = false)
    private Long customerId;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumns({
        @JoinColumn(
            name = "organization_id",
            referencedColumnName = "organization_id",
            insertable = false,
            updatable = false
        ),
        @JoinColumn(
            name = "customer_id",
            referencedColumnName = "id",
            insertable = false,
            updatable = false
        )
    })
    private Customer customer;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    @Column(nullable = false)
    private String status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "total_amount", nullable = false,
            precision = 19, scale = 2)
    private BigDecimal totalAmount;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(
            Long organizationId,
            Customer customer,
            String orderNumber,
            BigDecimal totalAmount) {

        if (!Objects.equals(
                organizationId, customer.getOrganizationId())) {
            throw new IllegalArgumentException(
                "Customer does not belong to the same organization");
        }
        if (customer.getId() == null) {
            throw new IllegalArgumentException(
                "Customer must have an ID before creating Order");
        }

        this.organizationId = organizationId;
        this.customerId = customer.getId();
        this.customer = customer;
        this.orderNumber = orderNumber;
        this.totalAmount = totalAmount;
        this.status = "DRAFT";
        this.createdAt = Instant.now();
    }

    public Long getId() { return id; }
    public Long getOrganizationId() { return organizationId; }
    public Long getCustomerId() { return customerId; }
    public Customer getCustomer() { return customer; }
}
~~~

This is **one Hibernate mapping approach** for associating to a `UNIQUE` column combination on the parent. Verify it on your target Hibernate version and dialect, as referencing non-primary unique keys and composite associations involve important metadata nuances. Remember SQL migrations must actually create `UNIQUE(organization_id, id)`.

### 14.1. Why `insertable=false, updatable=false`?

Both FK columns are already mapped by scalar fields `organizationId` and `customerId`. If the association also tried to write the same columns, Hibernate could report duplicate column mapping errors or face ambiguity over the value source.

Here:

- `organizationId` and `customerId` are the write owners.
- `customer` is a read relationship over that exact column pair.
- Constructors/domain methods keep scalars and the association consistent.
- The composite FK in the DB is the final safeguard.

Do not misread `insertable=false`/`updatable=false` as "no relationship exists"; Hibernate can still load `Customer` using the join metadata.

### 14.2. Single Write Source per Column

An alternative mapping lets the association own writing one or more FK columns while keeping scalar `organizationId` read-only. Never mix both styles in the same entity without clearly defining write ownership, lifecycle, and customer reassignment rules.

### 14.3. Changing `Customer` Within the Same Organization

A business method could do:

~~~java
public void changeCustomer(Customer newCustomer) {
    if (!Objects.equals(
            organizationId, newCustomer.getOrganizationId())) {
        throw new IllegalArgumentException(
            "Cannot assign a customer from another organization");
    }
    if (newCustomer.getId() == null) {
        throw new IllegalArgumentException("Customer has no ID yet");
    }
    this.customerId = newCustomer.getId();
    this.customer = newCustomer;
}
~~~

This is valid only if domain rules allow changing the Customer on an order; for issued invoices or shipped orders, modifications may need to be forbidden to preserve audit documents.

### 14.4. What If `@ManyToOne` Uses Only `customer_id`?

~~~java
@ManyToOne
@JoinColumn(name = "customer_id")
private Customer customer;
~~~

This mapping **does not express** the same-organization condition. Even if the DB has an independent composite FK, Hibernate still loads the association by ID without reflecting the scope in metadata. Keep mappings and DDL aligned to avoid unexpected loading behavior, and be sure to test lazy loading.

## 15. Mapping Same-Organization `OrderItem`

Following the same principle:

~~~java
@Entity
@Table(name = "order_items")
public class OrderItem {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(
        name = "organization_id",
        nullable = false,
        updatable = false
    )
    private Long organizationId;

    @Column(name = "order_id", nullable = false)
    private Long orderId;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumns({
        @JoinColumn(
            name = "organization_id",
            referencedColumnName = "organization_id",
            insertable = false,
            updatable = false
        ),
        @JoinColumn(
            name = "order_id",
            referencedColumnName = "id",
            insertable = false,
            updatable = false
        )
    })
    private PurchaseOrder order;

    @Column(name = "line_number", nullable = false)
    private int lineNumber;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderItem() {}
}
~~~

A factory helper creating an Item must copy `organizationId` from the **verified Order**:

~~~java
public static OrderItem forOrder(
        PurchaseOrder order,
        int lineNumber,
        String sku,
        int quantity) {
    if (order.getId() == null) {
        throw new IllegalArgumentException(
            "Order ID is required before creating Item");
    }
    OrderItem item = new OrderItem();
    item.organizationId = order.getOrganizationId();
    item.orderId = order.getId();
    item.order = order;
    item.lineNumber = lineNumber;
    item.sku = sku;
    item.quantity = quantity;
    return item;
}
~~~

This example assumes `Order` already has an ID. If using cascade persist with a new `Order` whose ID is not yet assigned, choose a mapping where the association owns the FK or use a composite ID/`@MapsId`; never copy a null `orderId` expecting JPA to sync scalars automatically.

### 15.1. `OrderItem` Must Not Arbitrarily Switch Organizations

If an Item moves to another Order in the same organization, verify scope and invariants. If the target Order belongs to a different organization, that is a **cross-organization transfer** needing a separate workflow or rejection. The DB composite FK guarantees an Item cannot be moved accidentally merely by altering `orderId` while keeping the old `organizationId`.

### 15.2. Cascades Do Not Replace Foreign Keys

`CascadeType.PERSIST`/`REMOVE`/`MERGE` control ORM lifecycle, **not database composite FKs**. A cascaded `INSERT` must still satisfy the organization constraint. Putting `CascadeType.ALL` on every association can accidentally delete or merge data beyond the intended aggregate ownership.

## 16. JPA `@EmbeddedId` for Composite Primary Keys

If choosing PK `(organization_id, local_id)`, JPA provides `@EmbeddedId`.

### 16.1. Key Class

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;

@Embeddable
public class OrderKey implements Serializable {
    @Column(name = "organization_id", nullable = false)
    private Long organizationId;

    @Column(name = "local_id", nullable = false)
    private UUID localId;

    protected OrderKey() {}

    public OrderKey(Long organizationId, UUID localId) {
        this.organizationId = Objects.requireNonNull(organizationId);
        this.localId = Objects.requireNonNull(localId);
    }

    public Long getOrganizationId() { return organizationId; }
    public UUID getLocalId() { return localId; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderKey that)) return false;
        return Objects.equals(organizationId, that.organizationId)
            && Objects.equals(localId, that.localId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(organizationId, localId);
    }
}
~~~

An `@Embeddable` key class must implement `equals`/`hashCode` based on **all key components**, and components must stay immutable across the entity lifecycle.

### 16.2. Entity Using `@EmbeddedId`

~~~java
@Entity
@Table(name = "purchase_orders_composite")
public class CompositeOrder {
    @EmbeddedId
    private OrderKey id;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    @Column(nullable = false)
    private String status;

    protected CompositeOrder() {}

    public CompositeOrder(
            Long organizationId,
            String orderNumber) {
        this.id = new OrderKey(
            organizationId, UUID.randomUUID());
        this.orderNumber = orderNumber;
        this.status = "DRAFT";
    }

    public OrderKey getId() { return id; }
}
~~~

Repository:

~~~java
public interface CompositeOrderRepository
        extends JpaRepository<CompositeOrder, OrderKey> {
}
~~~

Lookup by ID:

~~~java
OrderKey key = new OrderKey(
    authenticatedOrganizationId, localOrderId);

CompositeOrder order = repository.findById(key)
    .orElseThrow();
~~~

Key takeaway: a composite key includes the organization ID in its identity, yet the application **must still verify `authenticatedOrganizationId`** belongs to the user's authorized scope. If a client supplies another `organizationId` and code trusts it directly, a composite ID cannot save you from an authorization failure.

### 16.3. Never Mutate `@EmbeddedId` After Persist

If `id` is `(7, UUID-A)`, never change `organizationId` to `8` to "move the Order to another organization." Hibernate's identity map, FKs, and the DB PK are built around the original key. Any ownership transfer must be a controlled operation—typically creating a new record, running a controlled migration, or preserving history links.

## 17. `@IdClass` and `@MapsId` — When to Consider Them?

JPA offers several ways to represent composite keys:

| Technique | Meaning | Watch-outs |
|---|---|---|
| `@EmbeddedId` | One value object representing the entire primary key | Clear repository ID type; equality inside embeddable |
| `@IdClass` | Multiple `@Id` fields on entity + parallel key class | Field names and types must match the key class |
| `@MapsId` | Association contributes part or all of the ID | Shared/derived PK; manage insert ordering/cascades carefully |
| Scalar FK + read-only `@JoinColumns` | Composite association while root PK remains single-column | Define write source and synchronize scalar/reference |

### 17.1. `@IdClass`

With composite PK `(organizationId, localId)`, an entity can declare:

~~~java
@Entity
@IdClass(OrderId.class)
class Order {
    @Id
    private Long organizationId;

    @Id
    private UUID localId;
}
~~~

`OrderId` must satisfy JPA ID class rules: appropriate constructor, `Serializable`, and `equals`/`hashCode`, with matching property names and types. This is an **abbreviated sketch** for comparison, not a complete class.

### 17.2. `@MapsId`

`@MapsId` suits derived identifiers, such as a child PK containing both `organization_id` and the parent's `order_id`. When combining composite joins with `@MapsId`, align `@JoinColumns` order, `referencedColumnName`, embeddable key fields, and cascade state.

Never mix `@EmbeddedId` + `@MapsId` + multiple writable mappings on the same column without integration tests. Passing bootstrap validation does not guarantee `INSERT`/`UPDATE`/association traversal behave properly across all cases.

### 17.3. When Should You Avoid Forcing Composite PKs?

If your system has many entities and tooling/ORM runs more smoothly with a global surrogate `id`, keeping a single-column PK while adding `UNIQUE(organization_id, id)` and composite FKs achieves same-org DB integrity with simpler root mappings.

Do not rewrite PKs across an entire system merely to see tenant IDs in every primary key; weigh migration costs, indexes, APIs, caches, and relationships.

## 18. Designing Membership: Intentional Links Between Global Users and Organizations

One user can belong to multiple organizations. This relationship is **not a cross-organization bug**; it is an intentional authorization structure.

~~~sql
CREATE TABLE app_users (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE
);

CREATE TABLE organization_memberships (
    organization_id BIGINT NOT NULL
        REFERENCES organizations(id),
    user_id BIGINT NOT NULL
        REFERENCES app_users(id),
    role VARCHAR(40) NOT NULL,
    status VARCHAR(20) NOT NULL,
    PRIMARY KEY (organization_id, user_id)
);
~~~

The composite primary key of Membership carries domain meaning: at most one membership per organization/user pair (unless the domain tracks multiple historical tenures in the same table).

### 18.1. Do Not Model Membership as a Plain `@ManyToMany`

Membership carries `role`, `status`, `joinedAt`, `invitedBy`, and approval policies. Because it has its own attributes and lifecycle, prefer an **association entity `OrganizationMembership`** over a plain `@ManyToMany`.

### 18.2. Checking Membership in the Service

~~~java
boolean allowed = membershipRepository
    .existsByOrganizationIdAndUserIdAndStatus(
        selectedOrganizationId,
        authenticatedUserId,
        "ACTIVE"
    );

if (!allowed) {
    throw new AccessDeniedException(
        "No permission for the selected organization");
}
~~~

Production requires role-based permissions, revoked/invited statuses, cache invalidation, session revocation, and proper transaction timing. Membership checks must rely on `authenticatedUserId` from the auth system, never a client-chosen `userId`.

### 18.3. What Does the Membership Composite PK Express?

`(organization_id, user_id)` is a sensible business key if a membership needs no separate historical identity across join/leave cycles. If each join/leave creates a distinct membership record, use a surrogate `id` plus a partial unique index for active memberships; key design must follow the domain.

## 19. Global Resources vs. Organization-Owned Resources

Not every table needs `organization_id`.

### 19.1. Global Catalog

~~~sql
CREATE TABLE currencies (
    code CHAR(3) PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);
~~~

`PurchaseOrder` has `currency_code` referencing `currencies(code)`. This is a global FK intentionally shared by all organizations.

### 19.2. Organization-Owned Product

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    organization_id BIGINT NOT NULL
        REFERENCES organizations(id),
    sku VARCHAR(80) NOT NULL,
    UNIQUE (organization_id, sku),
    UNIQUE (organization_id, id)
);
~~~

`OrderItem` linking to `Product` needs composite FK `(organization_id, product_id)` if products must belong to the same organization.

### 19.3. Contractually Shared Data

If a `Product` can be shared among multiple organizations, never allow a child table to point arbitrarily to another `Product.organization_id` just because "sharing is needed sometimes." Model the sharing relationship explicitly:

~~~text
GlobalProduct
  -> OrganizationProductAccess(organization_id, product_id, role/validity)
  -> OrganizationOrderItem references authorized product
~~~

You can pair a global catalog with organization-specific mappings, pricing, and visibility. A foreign key to the global `Product` enforces existence, while per-organization buy/sell permissions are enforced by additional service/database policies.

### 19.4. Cross-Organization Transfers

A stock transfer from organization 7 to 8 is a **two-party business workflow**, not accidentally assigning organization 7's `StockMovement` to organization 8's `Warehouse`. Model an explicit `TransferRequest`/`TransferLine` with `sourceOrganizationId` and `destinationOrganizationId`, backed by matching permissions and transactions/sagas.

## 20. Repository APIs: Always Carry Organization Scope

A repository:

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Optional<PurchaseOrder> findByIdAndOrganizationId(
        Long id,
        Long organizationId
    );

    Optional<PurchaseOrder>
        findByOrganizationIdAndOrderNumber(
            Long organizationId,
            String orderNumber
        );

    Page<PurchaseOrder>
        findByOrganizationIdAndStatus(
            Long organizationId,
            String status,
            Pageable pageable
        );
}
~~~

### 20.1. Why Is `findById(id)` Insufficient?

With a global PK, `findById(id)` can load an entity belonging to any organization. Even though the ID is unique, the repository does not verify caller access.

Use a service like:

~~~java
@Transactional(readOnly = true)
public OrderRow getOrder(
        Long orderId,
        Long selectedOrgId,
        AuthenticatedUser actor) {

    authorization.requireMembership(actor, selectedOrgId);

    PurchaseOrder order = orders
        .findByIdAndOrganizationId(orderId, selectedOrgId)
        .orElseThrow(OrderNotFoundException::new);

    return OrderRow.from(order);
}
~~~

Classes, permissions, and DTO helpers are project-defined. The core idea is passing the **verified organization from the application boundary into the query**.

### 20.2. Never Trust Organization IDs from the Request Body

Wrong:

~~~java
PurchaseOrder order = orders.findById(request.orderId())
    .orElseThrow();
order.setCustomerId(request.customerId());
~~~

Better:

1. Identify the user from authentication.
2. Verify the user belongs to the selected organization and holds permission for the action.
3. Load `Order` by `(id, organization_id)`.
4. Load `Customer` by `(id, organization_id)`.
5. Check business rules, then update the managed `Order`.
6. The DB composite FK blocks any lingering cross-organization reference.

### 20.3. `findByIdAndOrganizationId` Still Does Not Replace All Authorization

An employee in organization 7 may only be allowed to read Orders in their assigned department. The organization predicate is the first layer; supplement it with role/owner/department policies per business rules.

## 21. Safe Application Service Creating an Order

Example:

~~~java
@Service
public class PlaceOrderService {
    private final CustomerRepository customers;
    private final PurchaseOrderRepository orders;
    private final OrganizationAuthorization authorization;

    public PlaceOrderService(
            CustomerRepository customers,
            PurchaseOrderRepository orders,
            OrganizationAuthorization authorization) {
        this.customers = customers;
        this.orders = orders;
        this.authorization = authorization;
    }

    @Transactional
    public Long create(
            AuthenticatedUser actor,
            Long requestedOrgId,
            CreateOrderCommand command) {

        authorization.requirePermission(
            actor, requestedOrgId, "ORDER_CREATE");

        Customer customer = customers
            .findByIdAndOrganizationId(
                command.customerId(), requestedOrgId)
            .orElseThrow(CustomerNotFoundException::new);

        PurchaseOrder order = new PurchaseOrder(
            requestedOrgId,
            customer,
            command.orderNumber(),
            command.totalAmount()
        );

        return orders.save(order).getId();
    }
}
~~~

These DTOs, exceptions, authorization service, and constructors are skeletal illustrations, not built-in Spring APIs. The transaction wraps both checks and creation; database `UNIQUE`/FK constraints perform final enforcement on flush/commit.

### 21.1. Never Construct a `Customer` Stub from a Client ID and Assign Directly

Avoid:

~~~java
Customer stub = new Customer();
stub.setId(command.customerId());
order.setCustomer(stub);
~~~

You have not verified that the Customer belongs to the requested organization. Attaching detached entities/proxies can also cause unpredictable merge/cascade behavior. Load `Customer` within organization scope and verify access first.

### 21.2. Do Not Rely on One `SELECT` Against Concurrent Changes

If `Customer` transitions to `DELETED`/`SUSPENDED` between the service check and commit, define business consistency:

- Is a point-in-time snapshot at selection sufficient?
- Must order creation fail if the Customer is locked concurrently?
- Are optimistic locking, pessimistic row locks, or conditional SQL needed?

Composite FKs enforce ownership/existence, not business status locking. Business invariants require appropriate transactions/locking.

### 21.3. Returning After `save` Does Not Mean Early Commit

Inside `@Transactional`, `repository.save` does not commit independently. Unique/FK exceptions may fire at flush/commit. Never trigger HTTP or payment side effects simply because `save` returned an ID; use after-commit hooks or transactional outbox when integrating outside the DB.

## 22. Reading by Business Key with the Right Scope

Order number `SO-001` can exist in both organizations 7 and 8. Repository:

~~~java
Optional<PurchaseOrder>
    findByOrganizationIdAndOrderNumber(
        Long organizationId,
        String orderNumber
    );
~~~

This query matches **per-organization uniqueness**. Never use:

~~~java
Optional<PurchaseOrder> findByOrderNumber(String orderNumber);
~~~

when the database allows the same `orderNumber` across organizations; Spring Data may throw `IncorrectResultSizeDataAccessException` or violate the contract if the query is underspecified.

### 22.1. Hibernate `@NaturalId`

Hibernate provides `@NaturalId` to mark stable business keys:

~~~java
@NaturalId
@Column(name = "organization_id", updatable = false)
private Long organizationId;

@NaturalId
@Column(name = "customer_code", updatable = false)
private String customerCode;
~~~

When both fields are natural-id attributes, the natural key is `(organizationId, customerCode)`. `Session.byNaturalId(...)` can be used as supported by your Hibernate version, though you must still verify organization authorization and real DB `UNIQUE` constraints. Natural ID caching is not an access-control mechanism.

### 22.2. Mutable Natural Keys

If `customerCode` is allowed to change, declaring an immutable natural ID breaks domain semantics. Hibernate offers `@NaturalId(mutable=true)` with specific synchronization/cache semantics, yet a repository query by `(organizationId, code)` with a stable surrogate PK is usually easier to operate.

### 22.3. Business Keys Can Be Sensitive Data

Avoid defaulting to email or phone number as a global primary key. Personal data can change, be anonymized, be deleted, or repeat across organizations depending on the business model. Use stable IDs and scope `UNIQUE` appropriately.

## 23. `JOIN` in HQL: Correct Association Mapping Still Needs Explicit Scope

A query:

~~~hql
select o
from PurchaseOrder o
join fetch o.customer
where o.organizationId = :organizationId
  and o.id = :orderId
~~~

When the association is mapped on `(organization_id, customer_id)`, the SQL `JOIN` uses that metadata. The query still needs the `organizationId` predicate to constrain root results.

### 23.1. Manual Joins by ID That Forget Organization

HQL example:

~~~hql
select o.id, c.displayName
from PurchaseOrder o, Customer c
where o.customerId = c.id
~~~

If Customer ID is globally unique and DB composite FKs hold, matching `c.id` theoretically shares the org when data is clean. However, this query **does not express** the business boundary; if schemas/mappings differ or legacy data lacks FKs, it can produce cross-scope results. Prefer joining through properly mapped associations and filtering the root by org.

### 23.2. Joins on Business Codes Must Include the Full Namespace

Wrong:

~~~sql
SELECT o.id, c.id
FROM purchase_orders o
JOIN customers c
  ON c.customer_code = o.external_customer_code;
~~~

If multiple organizations have `C-001`, this `JOIN` can multiply rows or pair organization 7's Order with organization 8's Customer.

Correct:

~~~sql
SELECT o.id, c.id
FROM purchase_orders o
JOIN customers c
  ON c.organization_id = o.organization_id
 AND c.customer_code = o.external_customer_code
WHERE o.organization_id = :organizationId;
~~~

This is a frequent bug when importing legacy data using business codes without their namespace.

### 23.3. `EntityGraph`/Fetch Joins Do Not Grant Permissions

A fetch join or `@EntityGraph` only changes the fetch plan; it never makes a query missing a tenant predicate safe. Also, fetching to-many collections with pagination risks row multiplication; paginate root IDs separately and fetch associations cleanly in scope.

## 24. IDOR Protection: Object IDs Do Not Prove Permission

IDOR (Insecure Direct Object Reference) occurs when an app lets users access resources by ID without verifying corresponding permissions.

Example:

~~~text
GET /api/orders/901
PATCH /api/orders/901
DELETE /api/orders/901
~~~

If endpoints merely call `findById(901)` and proceed, a user from another organization knowing that ID can read/modify out-of-scope resources.

### 24.1. Verify at the Boundary

Safe flow:

~~~text
Auth principal
  -> Verify membership + permission in selected organization
  -> Scoped repository query (organization_id + id)
  -> Business invariants
  -> Database constraints
  -> DTO response
~~~

### 24.2. Status 404 or 403?

An API may return 404 for out-of-organization resources to avoid disclosing existence, or 403 when scope is verified and permissions are clearly missing. What matters is **never leaking data/metadata from another organization** in error messages, public logs, or easily exploitable timing side channels.

### 24.3. Global IDs Do Not Make Scoped Queries Redundant

Even if `id = 901` appears once in the entire database, always verify `organization_id = trustedOrgId`. Uniqueness and authorization are orthogonal properties.

## 25. Hibernate Filters and Tenant Discriminators Do Not Replace Composite FKs

Hibernate supports filters:

~~~java
session.enableFilter("organizationScope")
    .setParameter("organizationId", trustedOrgId);
~~~

or version-supported multi-tenancy mechanisms. These help on **data-loading paths**, but do not replace relational integrity:

- A filter might not be enabled on a Session.
- Entities already managed in first-level cache may be returned without running SQL.
- Direct `find`/`getReference` or association loads have semantics differing from list queries depending on version.
- Native SQL/ETL bypasses Hibernate filters.
- Bulk DML does not apply all filters by default.
- Filtering Orders on read does not guarantee `Order.customerId` in the DB points to a Customer of the same organization.

### 25.1. Two Complementary Layers

**Composite FKs** guarantee database-level integrity across all writers.

**Tenant-scoped queries/authorization** ensure callers see and mutate only permitted data.

Do not pick one and assume the whole problem is solved.

### 25.2. Switching Organizations Within One Session

If a Session loaded Customer 21 from organization 7 and the app switches a filter to organization 8 in the **same Session**, Customer 21 does not vanish automatically. Never reuse a persistence context across organization scopes with different permissions.

Better: pick the organization once at the transaction boundary, use a separate `Session`/`EntityManager` when switching organizations, and return DTOs rather than passing managed entities across scopes.

### 25.3. Native SQL Does Not Inherit Filters

~~~sql
SELECT *
FROM purchase_orders
WHERE id = :id;
~~~

This SQL must include an organization predicate or be covered by proper DB RLS if used for scoped access. Session filters do not rewrite native SQL into `WHERE id=:id AND organization_id=:trustedOrgId`.

## 26. Database Row-Level Security as an Extra Layer

PostgreSQL RLS enforces row-level limits in the database by role/session context.

Illustrative example:

~~~sql
ALTER TABLE purchase_orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_organization_policy
ON purchase_orders
USING (
    organization_id =
      current_setting('app.organization_id', true)::BIGINT
)
WITH CHECK (
    organization_id =
      current_setting('app.organization_id', true)::BIGINT
);
~~~

`USING` governs visible/modifiable existing rows; `WITH CHECK` constrains new/updated rows per PostgreSQL semantics. When the app omits the setting, `current_setting(..., true)` returns `NULL` and comparisons evaluate non-true, failing closed under this simple policy. Carefully check policy composition, table owners, privileges, and DB version.

### 26.1. Setting Organization ID at Transaction Scope

You can run:

~~~sql
SELECT set_config(
    'app.organization_id',
    :trustedOrganizationIdText,
    true
);
~~~

The third parameter `true` denotes a transaction-local setting in PostgreSQL. Invoke it inside an explicitly managed transaction, on the **exact connection** used for queries, from a verified organization ID. Never set connection-wide tenant settings and return the connection to the pool uncleaned; that risks scope leakage.

### 26.2. RLS Does Not Affect Already-Managed Entities

If Hibernate holds an entity in L1, a subsequent `find` may issue no SQL; RLS is not re-evaluated. Keeping persistence contexts separated by security scope remains vital even with RLS.

### 26.3. Roles and Bypasses

PostgreSQL superusers, `BYPASSRLS` roles, and table owners in some configurations can bypass RLS. `FORCE ROW LEVEL SECURITY` alters owner behavior; always test with a DB role matching application runtime rather than a superuser in development.

RLS is useful defense in depth, yet does not replace DB FK/`UNIQUE` constraints, application authorization, or transaction connection-context management.

## 27. Soft Deletes and Reusable Business Keys

Suppose Customer `C-001` is soft-deleted and organization 7 is allowed to create a new Customer with the same code `C-001`.

A full `UNIQUE`:

~~~sql
UNIQUE (organization_id, customer_code)
~~~

will block reuse because the deleted row still exists. Clarify business semantics:

- Is the code a permanent identifier never to be reused?
- Or must the code be unique only among active rows?

### 27.1. Partial Unique Index on Active Rows

PostgreSQL supports:

~~~sql
CREATE UNIQUE INDEX uq_active_customer_code_per_org
ON customers(organization_id, customer_code)
WHERE deleted_at IS NULL;
~~~

If adopting this policy, **drop or adjust the previous full `UNIQUE` constraint** via a controlled migration; keeping both prevents code reuse.

### 27.2. Partial `UNIQUE` Cannot Replace the Referenced Key for Composite FKs

A foreign key must reference a valid key under database rules. In PostgreSQL, a **partial unique index** enforces uniqueness on only a subset of rows and cannot serve as a standard target for foreign key `(organization_id, id)`.

Keep full `UNIQUE(organization_id, id)` as the composite FK target, independent of the partial unique index for active business keys.

### 27.3. Restore Conflicts

Suppose:

~~~text
Customer 21: org 7, C-001, deleted
Customer 45: org 7, C-001, active
~~~

Restoring Customer 21 by setting `deleted_at=NULL` will be rejected by the partial unique index because Customer 45 already holds that code. Restore workflows must:

- Detect conflicts.
- Decide whether to rename `customer_code`, merge, or reject the restore.
- Use transactions/constraints to prevent races.

Never disable soft-delete filters and set `deletedAt=null` ignoring uniqueness semantics.

### 27.4. Soft Delete Does Not Delete Foreign Keys

An Order can still point to a soft-deleted Customer; the database FK remains valid. If creating new Orders for deleted Customers is forbidden, enforce app query/status checks or additional DB modeling. Soft delete is not referential deletion.

## 28. Can `organization_id` Ever Change?

Many projects accidentally permit:

~~~java
customer.setOrganizationId(otherOrganizationId);
~~~

This is not an ordinary field update. Organization ownership affects:

- FKs of Orders/Items/Shipments.
- Business key uniqueness namespaces.
- Access control and cache keys.
- Audit/financial records.
- Previously issued reports and data.

### 28.1. Treat Ownership as Immutable

Normally a record's owner never changes once created unless an explicit transfer feature exists. Omit public setters for `organizationId`; keep `@Column(updatable=false)` in mappings or include `organizationId` in a composite PK.

### 28.2. Transferring Data Between Organizations

If a Customer must move from organization 7 to 8, options include:

1. Create a new Customer in org 8 and migrate/link permitted data.
2. Create an explicit transfer record with source/destination, auditing, and approval.
3. If a physical move is required, design a migration/transaction managing every FK and uniqueness rule, controlling locks, caches, and downstream integrations.

Never simply `UPDATE organization_id` hoping child rows follow along; composite FKs intentionally block that to protect integrity.

### 28.3. Never Blindly Enable `ON UPDATE CASCADE` to Permit Arbitrary Transfers

`ON UPDATE CASCADE` on a composite FK can propagate `organization_id` down multiple tables when a parent key changes. While technically valid in niche scenarios, it does not check permissions, invoices, reports, or external system side effects. Ownership transfer is a domain decision, not just a cascade operation.

## 29. Concurrency: Business Keys, Foreign Keys, and Transactions

Constraints do not replace transaction management.

### 29.1. Two Requests Creating the Same `order_number`

~~~text
T1: checks SO-001 does not exist in org 7
T2: checks SO-001 does not exist in org 7
T1: INSERT -> succeeds
T2: INSERT -> UNIQUE violation on flush/commit
~~~

This is the desired behavior when business keys must be unique. Services can map the database error to a clear conflict, retry **only when safe**, and avoid duplicate side effects.

### 29.2. Generating Per-Organization Order Numbers

Do not do:

~~~sql
SELECT MAX(order_sequence_no) + 1
FROM purchase_orders
WHERE organization_id = :orgId;
~~~

and then `INSERT` without serialization/locking; two concurrent transactions can grab the same number.

Solutions depending on requirements:

- Global DB sequence/identity if numbers need not be contiguous per org.
- An `organization_counters` table keyed by `(organization_id, counter_name)` updated atomically with row locks.
- UUID/ULID for internal/public IDs, assigning business numbers later.
- An external numbering service with explicit idempotency and distribution guarantees.

Never assume generated identities are gap-free; rollbacks and sequence caches create gaps.

### 29.3. Optimistic Locking

~~~java
@Version
private long version;
~~~

helps detect lost updates when two transactions edit the same entity via Hibernate. It does not replace same-org FKs or `UNIQUE(organization_id, order_number)`. Each mechanism protects a different invariant.

### 29.4. Organization-Conditioned Writes

When performing a bulk update:

~~~hql
update PurchaseOrder o
set o.status = :status
where o.id = :id
  and o.organizationId = :orgId
~~~

Pass `orgId` from a verified context and check the affected row count. Bulk HQL bypasses normal `@Version` handling and entity callbacks; if optimistic checking is required, add an explicit version predicate/increment and synchronize the persistence context.

## 30. Indexing for Organization-Scoped Queries

When every query starts with `organization_id`, indexes should reflect access patterns.

Example:

~~~sql
CREATE INDEX idx_orders_org_created
ON purchase_orders(
    organization_id,
    created_at DESC,
    id DESC
);

CREATE INDEX idx_orders_org_customer
ON purchase_orders(
    organization_id,
    customer_id
);

CREATE INDEX idx_items_org_order
ON order_items(
    organization_id,
    order_id
);
~~~

These indexes are illustrative candidates. Existing `UNIQUE` indexes on `(organization_id, id)` or `(organization_id, order_number)` already serve corresponding lookups; avoid creating useless duplicate indexes.

### 30.1. Why Does `organization_id` Usually Come First?

A common query:

~~~sql
SELECT id, order_number
FROM purchase_orders
WHERE organization_id = :orgId
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

An index leading with `organization_id` helps narrow rows before sorting/paginating. Actual effectiveness depends on cardinality, large/small org skew, and the PostgreSQL planner; inspect with `EXPLAIN (ANALYZE, BUFFERS)` on representative data.

### 30.2. Do Not Omit Child FK Indexes

In PostgreSQL, FKs do not automatically create indexes on **referencing columns** in the child table. When frequently loading Items by `(organization_id, order_id)`, a matching index speeds up joins and certain parent updates/deletes.

### 30.3. Large vs. Small Organizations

A few orgs may hold millions of Orders while most hold a few hundred. A plan/index tuned for small orgs may not work well for huge ones. Benchmark across realistic distributions, keep DB statistics fresh, and consider partitioning/sharding when justified.

## 31. Partitioning, Sharding, and Multiple Databases

In one database/shared schema, composite FKs directly enforce same-org integrity in the DB.

### 31.1. Schema per Organization

Example:

~~~text
org7.customers
org7.purchase_orders
org8.customers
org8.purchase_orders
~~~

Each schema can reuse local IDs because namespaces are physically separated. When code connects/switches schema, organization scope lives in schema context rather than solely in keys. Still verify the right schema for every transaction/connection and prevent `search_path` leaks via connection pools.

### 31.2. Database per Organization

Each organization has its own database. FKs are enforced inside each DB, but a standard FK cannot span across separate databases. When intentional cross-database links are needed, use reference contracts, events, or consistency-checking workflows.

### 31.3. Sharding by Organization

Sharding routes all records of one organization to the same shard. `(organization_id, local_id)` fits routing well, though routing key and primary key are distinct concepts. Global UUIDs also work with `organization_id` as the shard key.

Cross-shard foreign keys normally lack single-database enforcement. Compensate with service/event/saga safeguards, auditing, and reconciliation—an explicit architectural trade-off.

### 31.4. Partitioned Tables

PostgreSQL partitioning by organization or organization hash imposes constraint/index rules that must be checked per version. A `UNIQUE` constraint on a partitioned table typically must include the partition key. Test PK/`UNIQUE`/FK designs against real partitioned schemas rather than copying plain table DDL untested.

## 32. Caches and Identity in Multi-Organization Systems

### 32.1. First-Level Cache

A Hibernate `Session` has an identity map. If code loads Customer 21 from organization 7 and flips a filter to organization 8 in the **same Session**, Customer 21 is not automatically detached. Never use mutable filters to switch security scopes inside a persistence context already holding entities.

### 32.2. Second-Level Cache

With properly configured Hibernate multi-tenancy, cache keys/providers can include the tenant identifier via Hibernate mechanisms. However, if you merely add an `organizationId` field and filter manually or via `@Filter`, **do not infer that caches automatically partition by organization**.

An entity cache hit skips the DB query; authorization must never depend on SQL always running. Sensitive rows or rapidly changing permissions may not suit L2 caching.

### 32.3. Spring Cache Keys Must Include Scope

Wrong:

~~~java
@Cacheable("orderRows")
public OrderRow getOrder(Long orderId) { ... }
~~~

if method behavior depends on the active organization while the cache key contains only `orderId` without enforcing authorization before returning a cache hit.

Proper design:

~~~java
@Cacheable(
    cacheNames = "orderRows",
    key = "#organizationId + ':' + #orderId"
)
public OrderRow getOrder(
        Long organizationId, Long orderId) {
    // Authorization must be enforced at the boundary.
}
~~~

A key containing the organization ID **still does not replace** membership/permission checks. Furthermore, if authorization logic lives *inside* a `@Cacheable`-intercepted method, a cache hit bypasses the method body and that check. Place auth in a layer that runs before cache lookup, or use access control aligned with the cache contract.

### 32.4. Caching Business Keys

When caching Customers by `customer_code`, include `organizationId` plus any extra namespaces like store or fiscal year if required. Caching by `"C-001"` alone can serve organization 8's data to organization 7 when both use that code.

## 33. Migrating from a Single-Organization Schema to a Multi-Organization Schema

This is common when an app built for one company expands into SaaS.

Old schema:

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    customer_code VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id)
);
~~~

To support multiple organizations, **never** add `organization_id NOT NULL` in one step and deploy new app code without backfilling.

### 33.1. Expand Phase

~~~sql
ALTER TABLE customers
ADD COLUMN organization_id BIGINT;

ALTER TABLE purchase_orders
ADD COLUMN organization_id BIGINT;
~~~

Legacy rows have no organization yet. Do not enable `NOT NULL` while rows remain unassigned.

### 33.2. Backfill Legacy Data

Determine the default organization or legacy mapping:

~~~sql
UPDATE customers
SET organization_id = :legacyOrganizationId
WHERE organization_id IS NULL;

UPDATE purchase_orders o
SET organization_id = c.organization_id
FROM customers c
WHERE o.customer_id = c.id
  AND o.organization_id IS NULL;
~~~

`:legacyOrganizationId` represents a bound parameter in a backfill job; plain SQL migration files need concrete values or appropriate parameterization. For large tables, batch updates and monitor progress, locks, and WAL.

### 33.3. Verify Correctness Before Adding Constraints

~~~sql
SELECT o.id, o.organization_id, c.organization_id
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.organization_id IS DISTINCT FROM c.organization_id;
~~~

The result must be empty per the business invariant. Also check for `NULL`s, orphan references, and duplicate per-organization business keys.

### 33.4. Adding Keys/Constraints Phase

Once data is clean:

~~~sql
ALTER TABLE customers
ALTER COLUMN organization_id SET NOT NULL;

ALTER TABLE purchase_orders
ALTER COLUMN organization_id SET NOT NULL;

ALTER TABLE customers
ADD CONSTRAINT uq_customers_org_id
UNIQUE (organization_id, id);

ALTER TABLE purchase_orders
ADD CONSTRAINT fk_order_customer_same_org
FOREIGN KEY (organization_id, customer_id)
REFERENCES customers(organization_id, id);
~~~

Decide which old constraints/unique keys to retain or drop. If `customer_code` had a table-wide `UNIQUE`, migrate to `(organization_id, customer_code)` only after all readers/writers carry the proper organization scope.

### 33.5. Online Migrations and `NOT VALID`

On PostgreSQL, `FOREIGN KEY ... NOT VALID` followed by `VALIDATE CONSTRAINT` in a separate step reduces lock disruption from scanning all historical rows in one statement:

~~~sql
ALTER TABLE purchase_orders
ADD CONSTRAINT fk_order_customer_same_org
FOREIGN KEY (organization_id, customer_id)
REFERENCES customers(organization_id, id)
NOT VALID;

ALTER TABLE purchase_orders
VALIDATE CONSTRAINT fk_order_customer_same_org;
~~~

`NOT VALID` does not skip checking new writes: PostgreSQL still enforces the FK for new/updated rows, while historical rows are verified during `VALIDATE`. The referenced `UNIQUE` must already exist; coordinate these steps with app rollouts, lock timeouts, and PostgreSQL version behavior.

For large unique indexes, `CREATE UNIQUE INDEX CONCURRENTLY` reduces blocking but cannot run inside a regular transaction block; the migration tool must support non-transactional steps. Never run online DDL in production without checking lock and rollback plans.

### 33.6. Expand–Contract Across Multiple App Versions

~~~mermaid
flowchart TD
    A[Legacy schema without org_id] --> B[Expand: add nullable org_id]
    B --> C[Backfill and dual-compatible app]
    C --> D[Move queries and writes to org scope]
    D --> E[Validate same-org data]
    E --> F[Add NOT NULL UNIQUE composite FK]
    F --> G[Contract: remove legacy keys/policies]
~~~

If older app versions still insert rows without `organization_id`, enforcing `NOT NULL` prematurely will break requests. Maintain an app-version/schema-version compatibility matrix; never rely solely on Hibernate `ddl-auto=update` for these transitions.

## 34. Migrating from Global IDs to Composite Primary Keys Is Much Harder

Changing `PK(id)` to `PK(organization_id, local_id)` entails:

- Every FK referencing `id` must switch to composite.
- ORM `@Id`, repository ID types, APIs, and cache keys change.
- Legacy data must have accurate `organization_id` at every level.
- Sequences/ID generators must be redesigned.
- External systems may store old IDs.
- In-flight transactions and rolling deployments need compatibility.

Often it is better to **keep the global PK and add composite `UNIQUE`/FKs** when a large ecosystem already depends on IDs. Change PKs only when the architectural payoff justifies a thoroughly tested multi-phase migration.

### 34.1. Never Change a PK with a Single `ALTER` Statement

~~~sql
ALTER TABLE purchase_orders
DROP CONSTRAINT purchase_orders_pkey;
~~~

This breaks referencing FKs and assumptions. A migration must address the dependency graph, historical data, application code, replication, backups, and rollbacks. Never treat a toy SQL snippet as a deployment plan.

### 34.2. Legacy ID Mapping Mechanism

When changing identity schemes, a mapping table may be needed:

~~~text
legacy_order_id -> organization_id, new_local_id
~~~

It helps imports, integrations, and event consumers translate IDs during transition. Apply unique constraints and retention policies, and ensure the mapping table never becomes an authorization bypass.

## 35. Audits, Events, and External Integrations Must Carry Organization Context

An event:

~~~json
{
  "eventId": "6feac3ce-0bbf-4bf4-bd15-897bc6f2bc90",
  "eventType": "OrderPlaced",
  "organizationId": 7,
  "orderId": 901,
  "orderNumber": "SO-001"
}
~~~

Events should include a trusted `organizationId`, correlation/idempotency key, and schema version per contract. Never publish only `orderNumber = SO-001`: consumers would not know which organization it belongs to.

### 35.1. Outbox Is Also Organization-Owned Data

~~~sql
CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    organization_id BIGINT NOT NULL,
    aggregate_type VARCHAR(60) NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload_json TEXT NOT NULL,
    status VARCHAR(20) NOT NULL
);
~~~

If `outbox_event` references a specific Order and needs DB same-org integrity, a composite FK `(organization_id, aggregate_id)` can be added on a specialized outbox table. For polymorphic `aggregate_type` spanning many tables, a single FK cannot reference multiple parent tables directly; enforce invariants via event schemas, services, or separate outbox tables.

### 35.2. Consumers Must Verify Organization Scope

Message brokers do not carry the producer's ORM Session or tenant filter. Consumers must use `organizationId` from the event to establish trusted authorization/routing context per contract, validate schemas, and prevent tenants from forging events for other tenants through public endpoints.

### 35.3. Organization-Scoped Idempotency

An idempotency key like `REQUEST-001` may be used by two different organizations. Uniqueness on the key alone would cause false collisions:

~~~sql
UNIQUE (organization_id, idempotency_key)
~~~

when business rules allow reuse across organizations. If an external payment provider requires a global key, derive it from the organization ID and request key in a way that avoids leaking sensitive details.

## 36. Testing Same-Organization Integrity with Real PostgreSQL

Testing with PostgreSQL Testcontainers is far better than relying on H2 alone when verifying composite FKs, partial indexes, and RLS.

### 36.1. Core Test Matrix

| Scenario | Expected |
|---|---|
| Two orgs use same `customer_code` | Allowed if `UNIQUE` per org |
| Same org uses duplicate `customer_code` | DB rejects (`UNIQUE`) |
| Order org 7 references Customer org 7 | Allowed |
| Order org 7 references Customer org 8 | DB rejects (composite FK) |
| Item org 7 references Order org 8 | DB rejects (composite FK) |
| Org 7 user calls API for Org 8 Order by ID | Service denies, zero data leaked |
| `findById` accidentally called in code | Code review/tests catch missing scope |
| Native SQL inserts cross-org row | DB rejects |
| Bulk `UPDATE` missing org | Test catches bug, query predicate fixed |
| Soft-delete code `C-001` then reuse | Matches chosen unique policy |
| Restore deleted `C-001` while active `C-001` exists | Conflict handled properly |
| Cache keyed only by business code | Test catches cross-org leak |
| Switch org inside same Session | Old managed state never reused across scopes |
| External `OrderPlaced` event with same `orderNumber` in two orgs | Consumer distinguishes organizations |

### 36.2. Testing SQL Constraints Directly

~~~java
@Test
void rejectsCrossOrganizationOrderCustomer() {
    assertThrows(DataIntegrityViolationException.class, () -> {
        transactionTemplate.executeWithoutResult(status -> {
            PurchaseOrder order = new PurchaseOrder(
                organization7,
                customerOfOrganization8,
                "SO-CROSS",
                new BigDecimal("10.00")
            );
            orderRepository.saveAndFlush(order);
        });
    });
}
~~~

Note: the illustrative `PurchaseOrder` constructor validates the organization itself, so this test **may fail at domain validation before hitting the DB**. To verify the real composite FK, intentionally execute a cross-org JDBC/native `INSERT` against the test database or use a fixture mapping bypassing application validation.

This highlights the vital distinction between:

- Testing that the service rejects invalid input.
- Testing that the **database** enforces the FK even if the service is bypassed.

### 36.3. Testing the Database Directly with JDBC

~~~java
@Test
void compositeForeignKeyRejectsCrossOrgReference() {
    assertThrows(DataIntegrityViolationException.class, () ->
        jdbcTemplate.update("""
            INSERT INTO purchase_orders(
                organization_id, customer_id, order_number,
                status, created_at, total_amount, version
            ) VALUES (?, ?, ?, 'DRAFT', CURRENT_TIMESTAMP, 10.00, 0)
            """,
            org7Id, customerOfOrg8Id, "SO-BAD"
        )
    );
}
~~~

Customer/organization fixtures must already be committed and migrations complete. If `@Transactional` wraps the test, a PostgreSQL SQL exception marks the transaction aborted; run each case in its own transaction or clean up properly.

### 36.4. Testing Composite PKs

~~~java
OrderKey a = new OrderKey(7L, localId);
OrderKey b = new OrderKey(8L, localId);

assertNotEquals(a, b);
assertEquals(a, new OrderKey(7L, localId));
~~~

Then persist two `CompositeOrder`s with the same `localId` and different `organizationId` values, verifying the DB permits both under `PK(organization_id, local_id)`. For demo classes that auto-generate UUIDs, provide a test fixture constructor/setter to control `localId`.

### 36.5. Two-Tenant API Tests

1. Create user `U7` belonging only to organization 7.
2. Create Order 901 belonging to organization 8.
3. Call `GET`/`PATCH`/`DELETE` as `U7` with ID 901.
4. Assert response policy (`404`/`403`) and unchanged data.
5. Also test duplicate `orderNumber` across organizations.
6. Test that an admin role in organization 7 does not implicitly grant access to org 8.

### 36.6. Concurrency Tests

Run two concurrent transactions creating Customer `C-001` in the same organization. Database `UNIQUE` must reject one of them. Verify the exception maps properly at the boundary and the failed transaction rolls back—never catch and continue using the broken `EntityManager`.

### 36.7. RLS and Cache Tests

If using RLS, test with the runtime DB role (not superuser), `SET LOCAL` organization context on the right connection, and attempt cross-org `SELECT`/`INSERT`/`UPDATE`. If using L2/Spring caching, verify zero cross-org data leaks when caches are warm and when switching organizations across requests.

## 37. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Org A Order links to Org B Customer | FK only on `customer_id` | Composite FK `(organization_id, customer_id)` |
| Customer code `C-001` blocked in Org B | Wrong global `UNIQUE(customer_code)` | `UNIQUE(organization_id, customer_code)` |
| `JOIN` on code `C-001` returns multiple Customers | Join only by business code | Join on `organization_id`/namespace too |
| `findById` returns out-of-org Order | Missing scope/permission check | Scoped repository + authorization |
| Unpredictable UUID still accessed cross-org | Mistaking UUID for security | Enforce org membership & object permissions |
| Entity filter enabled yet reads old row | L1 managed instance or direct load | Fresh context, independent auth |
| `@JoinColumns` reports duplicate column | Two properties write same column | Separate writable vs. read-only mapping |
| Composite join cannot find parent | Referenced columns not `UNIQUE`/PK or bad metadata | Create matching `UNIQUE`, map `referencedColumnName` |
| Child gets `tenantId` different from parent | Helper failed to sync scalar/association | Constructor invariant + DB composite FK |
| Hibernate `validate` passes yet FK wrong | Validator does not verify all constraints | Test PostgreSQL catalogs/constraint violations |
| Duplicate customer code on concurrent create | Checked `exists` only | DB `UNIQUE` + conflict handling |
| `@EmbeddedId` lookup fails | `equals`/`hashCode` missing field or mutable ID | Immutable composite ID with proper `equals`/`hashCode` |
| Changing org throws FK errors | Arbitrary ownership change | Forbid setter; dedicated transfer workflow |
| Soft delete blocks code reuse | Full `UNIQUE` still present | Partial `UNIQUE` if domain allows |
| Restore hits `UNIQUE` violation | Active row took the business key | Resolve conflict in restore workflow |
| Native SQL/bulk DML updates other orgs | Missing organization predicate | Scoped DML + affected-row checks |
| Cache key `C-001` mixes two orgs | Missing organization namespace | Scoped cache key + auth before cache hit |
| RLS passes in dev, leaks in prod | Test used bypass role or bad session setting | Test runtime role, transaction-local context |
| Migration fails on `NOT NULL org_id` | Unbackfilled legacy rows | Expand–backfill–validate–contract |
| New FK fails on legacy data | Existing cross-org legacy links | Reconcile data before adding constraint |
| External import rejected cross-org | Composite FK working properly | Fix import mapping; never drop FK |
| API passes `local_id` and hits wrong org | Missing organization context | Scoped object IDs and authorized org resolution |

## 38. Graded Hands-On Exercises

### Exercise A — Primary Keys and Business Keys

1. Create `organizations` and `customers` with global PK `id`.
2. Add `UNIQUE(organization_id, customer_code)`.
3. Insert Customer `C-001` into orgs 7 and 8; confirm success.
4. Insert `C-001` a second time into org 7; confirm `UNIQUE` violation.
5. Change `customer_code` on the first Customer; verify `id` stays unchanged.
6. Explain why `customer_code` should not be the PK if it can change.

### Exercise B — Composite FK Preventing Cross-Org Links

1. Create `customers` with `UNIQUE(organization_id, id)`.
2. Create `purchase_orders` with a composite FK.
3. Insert an org 7 Order for an org 7 Customer.
4. Insert an org 7 Order for an org 8 Customer and observe SQLSTATE `23503`.
5. Compare with using `FK(customer_id)` alone on a separate test database.
6. Add a composite FK for `order_items → purchase_orders`.

### Exercise C — JPA Mapping

1. Map `Customer` and `PurchaseOrder` using scalar `organizationId`/`customerId`.
2. Add read-only `@JoinColumns` for the association.
3. Test lazy loading `Customer` from a same-org `Order`.
4. Add a domain method `changeCustomer` allowing same-org changes only.
5. Test direct JDBC cross-org insert is blocked by the DB.
6. Compare with a `@ManyToOne` mapping on `customer_id` alone.

### Exercise D — Composite Primary Keys

1. Create `OrderKey implements Serializable` with `organizationId` and `UUID localId`.
2. Implement `equals`/`hashCode`.
3. Create `CompositeOrder` with `@EmbeddedId` and repository ID type `OrderKey`.
4. Persist the same `localId` across two organizations.
5. Verify `findById(new OrderKey(orgId, localId))`.
6. Evaluate trade-offs against global surrogate ID + composite FK.

### Exercise E — Secure Repositories

1. Write `findByIdAndOrganizationId`.
2. Create a user in org 7 and an Order in org 8.
3. Verify `getOrder` denies access.
4. Migrate APIs from `findById` to scoped queries.
5. Test updates/deletes and bulk DML as well.
6. Explain why UUIDs and `@Filter` alone are insufficient for authorization.

### Exercise F — Memberships and Global References

1. Create `organization_memberships` with `PK(organization_id, user_id)`.
2. Add one user to two organizations with different roles.
3. Select the active organization using verified data.
4. Create a shared `currencies` table without `organization_id`.
5. Create an organization-owned `products` table and composite FK from `OrderItem` to `Product`.
6. Design `OrganizationProductAccess` if sharing a global product is required.

### Exercise G — Soft Deletes and Business Uniqueness

1. Create Customer `C-001` in org 7, then soft-delete it.
2. Try creating a new `C-001` while full `UNIQUE` remains; observe the conflict.
3. Switch to a partial unique index on active rows in a test DB.
4. Create a new `C-001`; try restoring the old `C-001`.
5. Design conflict resolution for restores.
6. Retain full `UNIQUE(organization_id, id)` for FKs.

### Exercise H — Legacy Data Migration

1. Set up a single-organization schema with populated `Customers`/`Orders`/`Items`.
2. Expand by adding nullable `organization_id`.
3. Backfill along parent–child chains.
4. Query for cross-org mismatches and `NULL`s.
5. Add composite `UNIQUE` and composite FKs.
6. Run Hibernate schema `validate` after migrations.
7. Run Testcontainers upgrading from a legacy DB rather than only an empty DB.

### Exercise I — RLS/Cache/Concurrency

1. Enable PostgreSQL RLS with a runtime role.
2. Set `app.organization_id` via transaction-local setting.
3. Verify no cross-reads/writes via native SQL.
4. Test identical business keys across two organizations in Spring Cache.
5. Design a cache key containing `organizationId` and perform auth before cache hits.
6. Run concurrent `INSERT`s with the same `customer_code` and observe `UNIQUE`.

## 39. Multi-Organization Data Design Checklist

1. **Is organization or tenant the primary ownership boundary?** Are there multiple tiers?
2. Is each entity a global reference, organization-owned, or shared-with-permission?
3. Should primary keys be global surrogates or composite `(organization_id, local_id)`? Why?
4. Are business keys `UNIQUE` within the right organization/store/fiscal-year scope?
5. Can business keys change, be soft-deleted, or be reused?
6. Does every FK between organization-owned rows enforce the same organization?
7. Do parent tables have the matching `UNIQUE`/PK for composite FKs?
8. Have deep tables with multiple parent references checked same-org for **every** reference?
9. Are global/cross-org references modeled intentionally?
10. Do entity mappings specify `@JoinColumns` with the right columns and `referencedColumnName`?
11. Are any columns mapped writable twice causing conflicts?
12. If using `@EmbeddedId`, does the ID class have immutable fields and proper `equals`/`hashCode`?
13. Is there any public `organizationId` setter allowing accidental ownership changes?
14. Do repositories expose organization-scoped methods, or is bare `findById` still used?
15. Is the request's organization ID verified against the principal and membership?
16. Are object-level permissions needed beyond organization membership?
17. Do all HQL/Criteria/native/DTO queries and business-key joins carry full organization predicates?
18. Are bulk `UPDATE`/`DELETE` and import pipelines scope-protected?
19. Are DB `UNIQUE`/FK/`CHECK` constraints protecting every writer?
20. Do constraint violations and optimistic conflicts roll back and map errors cleanly?
21. Are soft-delete `UNIQUE` and restore behaviors clearly defined?
22. Is there a dedicated model for ownership transfers or cross-org sharing?
23. Could Hibernate `Session`/L1 or L2/application caches be reused across security scopes?
24. If using RLS, have role, setting, connection pool, and cache bypasses been tested?
25. Do indexes support `WHERE organization_id` and FK joins?
26. If sharding/partitioning, have PK/`UNIQUE`/FK rules been verified on the real DB?
27. Do legacy schema migrations backfill and validate before adding `NOT NULL`/FKs?
28. Are there integration tests attempting cross-org JDBC/native SQL writes to prove FKs?
29. Are there tests where an org A user tries reading/editing org B data across all API paths?
30. Are concurrent creations, restores, membership revocations, and cache-hit authorizations tested?

## 40. Summary: Three Key Types, Three Responsibilities

~~~mermaid
flowchart TD
    A[Organization scope] --> B[Primary key: row identity]
    A --> C[Business key: scoped uniqueness]
    A --> D[Composite FK: same organization]
    B --> E[Hibernate entity identity]
    C --> F[UNIQUE/index + business lookup]
    D --> G[DB rejects cross-org relationships]
    H[Authentication + Membership + Permission] --> I[Scoped repository/service]
    I --> B
    I --> C
    I --> D
~~~

Principles to remember:

1. **Primary key answers "which row is this?"** A global ID uniquely identifies a row yet still does not say whether the user may access it.
2. **Business key answers "how is this object identified in the domain?"** Across multiple organizations, customer/order codes are usually unique per `(organization_id, code)`, not globally.
3. **Foreign key answers "is this relationship valid in the database?"** An FK on `customer_id` alone can accept a Customer from another organization. Only composite `(organization_id, customer_id) → customers(organization_id, id)` enforces same-organization integrity.
4. **When PK is on `id` alone, `UNIQUE(organization_id, id)` may be needed** on the parent so PostgreSQL allows composite FKs to reference it.
5. **Composite PKs are an alternative, not mandatory.** `@EmbeddedId` expresses scope in the ID, at higher mapping/index/API cost.
6. **Organization ownership should be immutable.** Moving data between organizations demands an explicit workflow, not mutating `organization_id`.
7. **Global catalogs, Memberships, and shared resources have distinct scopes.** Do not blindly force same-org FKs onto intentionally shared relationships.
8. **Application authorization cannot be replaced by PK/FKs.** Enforce membership, permissions, and scoped queries on all reads and writes.
9. **Hibernate Filters and caches do not protect all read paths.** Managed entities, native SQL, bulk DML, and application caches require separate safeguards.
10. **Database `UNIQUE`/`FOREIGN KEY` constraints protect even when ORM is bypassed.** Keep those rules inside controlled migrations.
11. **Soft deletes alter business uniqueness**, but partial `UNIQUE` indexes on business keys never replace the full referenced `UNIQUE` used by FKs.
12. **Tests must actively try to break organization boundaries**, from raw SQL to APIs, caches, concurrency, migrations, and separate transactions.

A resilient multi-organization design does not stop at adding `organization_id` to every table. It explicitly defines **row identity**, **business identity namespaces**, and **which relationships may cross ownership boundaries**. When primary keys, business keys, composite foreign keys, Hibernate mappings, and authorization express a unified contract, the database stops many cross-organization bugs before they ever become security or data incidents.
