# Evaluating Maintenance Costs When Business Keys Can Change

## 1. Why Does Mutability of Business Keys Matter?

In JPA, an entity can be identified by a **composite primary key**, meaning a primary key made up of two or more attributes. A common design takes values already present in the business domain:

- **tenant_id + sku** to identify a product within an enterprise.
- **company_id + employee_code** to identify an employee within a company.
- **order_id + line_number** to identify a line within an order.
- **country_code + tax_number** to identify a legal entity within a jurisdiction.

These combinations may be unique at write time, yet are not guaranteed to stay unchanged later. A company may revamp product codes, merge branches, fix a mistyped employee code, or let users reorder order lines. When a business code sits inside the **PRIMARY KEY**, an ordinary data edit turns into an **identity change** for both the database row and the JPA entity.

What must be evaluated is the **total cost of maintaining consistency** after such a change: foreign keys, index structures, the persistence context, caches, APIs, events, historical data, migrations, and operational maintenance overhead.

> A business key that is currently unique is not automatically a durable primary key. When choosing a composite key, verify both **uniqueness** and **immutability of every component**.

## 2. Business Keys vs. Technical Keys

A **business key** or **natural key** is a value meaningful to users or external systems: SKU, employee code, branch code, contract number. A **surrogate key** is a technical identifier assigned strictly to identify records, such as a `BIGINT` from a sequence/identity or a UUID.

| Aspect | Business Key | Surrogate Key |
|---|---|---|
| Purpose | Communication and lookup by business rules | Stable record identification |
| Example | (tenantId, sku) | productId |
| Mutable | Yes, depending on processes and policies | Should be immutable |
| Uniqueness | Within tenant, timeframe, or other scope | Within ID allocation scope |
| Meaningful to users | Usually yes | Usually no |
| When changed | Can impact many relationships and integrations | Changing ID should be avoided |

A table can have a **technical PRIMARY KEY** alongside a **UNIQUE constraint** on the business key. This preserves code uniqueness without forcing internal references to change IDs whenever a code changes.

### 2.1. Unique Does Not Mean Immutable

Suppose in 2025:

~~~text
tenant_id = 42
sku       = "USB-C-100"
name      = "USB-C Cable 1 m"
~~~

In 2026, the business adopts a new coding scheme and the product receives SKU **CABLE-001**. Business-wise, it is still **the exact same product**. If `(42, USB-C-100)` is the primary key, changing the SKU changes the primary key. If the product has a stable `productId = 1001`, you can update `sku` while child tables continue referencing `productId`.

A composite key is immutable only when **every one of its components** is immutable. A stable `tenant_id` is not enough if `sku` can change. A code subject to annual rewrites is a strong signal that it should be managed as a mutable attribute.

### 2.2. Reasons Business Codes Change

| Change Type | Example | Question to Decide |
|---|---|---|
| Data-entry typo fix | USB-C-O1 to USB-C-01 | Should it keep the same identity? |
| Code standardization | Legacy SKU migrated to new format | Must old code history be preserved? |
| Organizational restructuring | Department merger, branch code change | How does uniqueness scope change? |
| Partner-controlled identifier | Supplier renames item code | Does our system control this code? |
| Code reuse | Retired code reassigned to a new entity | How do we query historical records? |
| Reordering | Order lines reordered via drag-and-drop | Is display order really identity? |

If a code can be reused over time, a single code can point to different entities at different periods. In that case, a business key alone cannot serve as a durable historical identifier.

## 3. How Does JPA Identify Entities?

Inside a persistence context, JPA identifies an entity by **entity type and primary key value**. With `@EmbeddedId`:

~~~java
ProductKey key = new ProductKey(42L, "USB-C-100");
CatalogProduct product = em.find(CatalogProduct.class, key);
~~~

The entity is managed under that identity. **JPA does not allow an application to modify the primary key value once an entity becomes persistent**; mutating a primary key is not specified behavior an application can rely on. That is why frequently edited codes must not be placed inside `@Id`.

Do not attempt the following to change a managed entity's ID:

~~~java
// Flawed idea: mutating data inside @EmbeddedId
// product.getId().setSku("CABLE-001");

// merge(), flush(), or detach() do not provide a standard JPA API to rename a PK.
~~~

**merge()** copies state from an entity onto a managed instance matching its identifier; it is not a command to change an old key into a new key. **flush()** synchronizes managed state; it does not make mutating an ID valid.

### 3.1. Declaring a Composite Key with @EmbeddedId

~~~java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class ProductKey implements Serializable {

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "sku", nullable = false, length = 40)
    private String sku;

    protected ProductKey() {}

    public ProductKey(Long tenantId, String sku) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.sku = Objects.requireNonNull(sku);
    }

    public Long getTenantId() { return tenantId; }
    public String getSku() { return sku; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof ProductKey)) return false;
        ProductKey that = (ProductKey) other;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(sku, that.sku);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, sku);
    }
}
~~~

Entity:

~~~java
package com.example.catalog;

import jakarta.persistence.*;

@Entity
@Table(name = "catalog_products")
public class CatalogProduct {
    @EmbeddedId
    private ProductKey id;

    @Column(name = "display_name", nullable = false, length = 180)
    private String displayName;

    protected CatalogProduct() {}

    public CatalogProduct(ProductKey id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public ProductKey getId() { return id; }
}
~~~

In this model, `ProductKey` exposes no public setters to lower the risk of mutating identity. Under field access, JPA can still read and write fields per mappings. Omitting setters is an API design choice, not a substitute for database constraints and business controls.

**equals() and hashCode()** on the key class must rely on the identifying components. If a `ProductKey` is placed into a `HashSet` or used as a `HashMap` key and its SKU is later mutated, its hash code can change and break subsequent lookups. That is another cost of mutable keys, even outside JPA.

### 3.2. Does @IdClass Solve This?

An alternative places `@Id` fields directly on the entity:

~~~java
@Entity
@IdClass(ProductId.class)
public class CatalogProduct {
    @Id
    private Long tenantId;

    @Id
    private String sku;

    private String displayName;

    protected CatalogProduct() {}
}
~~~

`ProductId` must have matching key components by name and type, implement `Serializable`, and define proper `equals/hashCode`. This is an **alternative variant** to `@EmbeddedId`, not code declared simultaneously with the prior example.

Choosing `@IdClass` over `@EmbeddedId` only changes how the composite key is represented in Java; putting a mutable SKU inside `@Id` still carries the exact same identity-change risk when the business updates codes.

## 4. Database Cost: Cascading Foreign Keys

A parent table may be referenced by many child tables. If its PRIMARY KEY is `(tenant_id, sku)`, foreign keys generally must also carry both components.

PostgreSQL example:

~~~sql
CREATE TABLE catalog_products (
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(40) NOT NULL,
    display_name VARCHAR(180) NOT NULL,
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_tenant_id BIGINT NOT NULL,
    product_sku VARCHAR(40) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_order_line_product
        FOREIGN KEY (product_tenant_id, product_sku)
        REFERENCES catalog_products (tenant_id, sku)
);
~~~

Relationship:

~~~text
catalog_products                      order_lines
(42, "USB-C-100")  <--------------  (42, "USB-C-100")
   PRIMARY KEY                         FOREIGN KEY
~~~

Updating SKU on the parent table orphans foreign keys. The DB rejects the `UPDATE` if the FK does not support updating a referenced parent key. Updating child rows first is also rejected because the new value does not yet exist in the parent table. Hence this is no longer a simple column update, but a **referential integrity maintenance problem**.

### 4.1. Is ON UPDATE CASCADE a Complete Solution?

Some DBMSs permit:

~~~sql
CONSTRAINT fk_order_line_product
    FOREIGN KEY (product_tenant_id, product_sku)
    REFERENCES catalog_products (tenant_id, sku)
    ON UPDATE CASCADE
~~~

When supported and configured accurately in the schema, the DB propagates parent key changes to child foreign keys within the transaction. Keep in mind:

- Not all DBMSs and constraint configurations support this identically.
- A single parent change can trigger massive child UPDATEs, adding locks, index maintenance, transaction logging, and I/O load.
- If a child's foreign key is also part of the child's own primary key, cascading changes the identities of child rows too.
- Active `EntityManager`s holding entities under old IDs, second-level caches, and external systems are not automatically notified of DB-level key cascades.
- Triggers, FK cycles, and historical tables can complicate updates further.

**ON UPDATE CASCADE is a database capability**; it does not turn mutating a managed entity's `@EmbeddedId` into defined JPA behavior.

### 4.2. Key Width and Indexes

A composite key of `BIGINT + VARCHAR(40)` is wider than a single `BIGINT`. When multiple tables store the same foreign keys, column count, index sizes, and JOIN conditions grow. Updating a key component can touch multiple indexes and FKs.

That said, switching to a surrogate key also has costs: the parent table needs an ID and a PRIMARY KEY index, while the business key may still need a UNIQUE index. Therefore, you cannot claim surrogate keys always consume less memory or run faster. Evaluate **the full table graph**, write volume, data widths, and real queries.

## 5. Costs in JPA, Persistence Context, and Caches

### 5.1. Mapping Composite Foreign Keys

When an entity references `CatalogProduct` keyed by `(tenant_id, sku)`, the association must map both columns:

~~~java
@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumns({
        @JoinColumn(
            name = "product_tenant_id",
            referencedColumnName = "tenant_id",
            nullable = false
        ),
        @JoinColumn(
            name = "product_sku",
            referencedColumnName = "sku",
            nullable = false
        )
    })
    private CatalogProduct product;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}
}
~~~

Changing the parent key may require updating mappings across many entities along with SQL queries and DTOs. If `@MapsId` is also used to embed the foreign key inside the child's primary key, changing the parent key alters the child's primary key as well—coupling them even more tightly.

### 5.2. Persistence Context

An `EntityManager` that already loaded `CatalogProduct` under the old `ProductKey` manages that entity under the old identity. If an external SQL migration changes the key, in-memory context state does not automatically rewrite itself to the new ID. Subsequent lookups, refreshes, merges, or lazy relationship accesses can observe stale state or fail when the old ID no longer exists.

Never run a bulk SQL key update and continue operating on managed entities assuming the provider automatically updated its identity map. Transitions require coordinating transactions, `EntityManager` lifecycles, and dependent data.

### 5.3. Caches and Derived Data

Risk can spread to:

- Persistence context first-level cache.
- Provider-managed second-level cache and query cache, if enabled.
- Redis or service-local in-memory caches.
- Search indexes and reporting data.
- Emitted events, ETL pipelines, CDC streams, and external data warehouses.

Clearing a context with `clear()` affects only managed entities in that context; **it does not automatically invalidate distributed caches**. When the business key is a regular column while the ID stays stable, changing a code still updates derived data without destabilizing ID-based references.

## 6. Costs in APIs and External Integrations

Suppose an API exposes:

~~~http
GET /tenants/42/products/USB-C-100
PATCH /tenants/42/products/USB-C-100
~~~

When the SKU changes, old URLs stop finding the record. Links in emails, historical events, documents, partner systems, or idempotency keys may still carry the old SKU. Switching the internal DB PK to a technical ID does not automatically fix external dependencies if the API still treats SKU as a permanent identifier.

A cleaner design:

~~~text
productId   = immutable identifier
tenantId    = ownership scope
sku         = mutable business code
displayName = mutable display name
~~~

APIs can reference resources by ID:

~~~http
GET /products/{productId}
PATCH /products/{productId}
~~~

and look up by code:

~~~http
GET /tenants/42/products?sku=USB-C-100
~~~

If lookups by historical codes are needed, add a **product_code_history** or **business_key_aliases** table linking code, effective period, tenant, and `productId`. Define whether old codes can be reused, whether a code can map to multiple objects over time, and whether historical events need timestamps to resolve IDs accurately.

### 6.1. Editing a Code vs. Changing Identity Are Different Operations

| Scenario | Same Entity? | Decision Needed |
|---|---|---|
| Fixing a mistyped SKU | Yes | Should an alias be kept for the wrong code? |
| Migrating SKU format | Yes | How do legacy consumers update? |
| Merging two products | Not simple | Which ID survives, and which references migrate? |
| Moving to another tenant | Domain-dependent | Ownership transfer or creating a new entity? |
| Reusing a retired SKU | Usually different entities | Need an ID or effective timestamp to prevent confusion |

When tenant transfers affect access permissions, even with a surrogate ID you still need constraints and authorization preventing unauthorized cross-tenant references.

## 7. Model for Estimating Maintenance Cost

Lifecycle cost can be broken into initial build, ongoing operations, and each code-change occurrence:

\[
C_{\text{lifecycle}} =
C_{\text{initial}} +
C_{\text{operations}} +
\sum_i N_i \times C_{\text{change}, i}
\]

Where:

- \(C_{\text{initial}}\): schema design, JPA mappings, and initial implementation.
- \(C_{\text{operations}}\): storage, indexes, JOINs, monitoring, queries, and routine maintenance.
- \(N_i\): expected count of change type \(i\) during the evaluation window.
- \(C_{\text{change}, i}\): engineering effort, risk, and blast radius of each change occurrence.

This model is solely an **architectural comparison aid**, not a standard cost formula provided by JPA. Without historical metrics, use **low / medium / high** tiers instead of inventing false precision.

### 7.1. Cost Breakdown of a Single Business Key Change

| Factor | Business Key in Composite PK | Surrogate PK + UNIQUE Business Key |
|---|---|---|
| Extra ID column at design time | Not needed | Needed |
| Enforcing code uniqueness | Handled by PK | Requires separate UNIQUE constraint |
| Child table foreign keys | May span multiple columns | Usually point to a single ID |
| Renaming an existing code | Can force changing PK and FKs | Primarily updates a business attribute |
| JPA entity identity | Disrupted if key mutates | Remains stable when code changes |
| Dependent mappings | May involve `@EmbeddedId`, `@IdClass`, `@MapsId` | Less coupled to business codes |
| ID-keyed caches | May require re-keying and wide invalidation | ID-based cache keys stay stable |
| APIs exposing code as ID | Still affected | Still affected unless APIs change |
| Indexes on parent table | Potentially one fewer index | Usually needs both PK and UNIQUE indexes |
| Audit history | Easy to confuse code edits with identity changes | Easy to tie every event to a stable ID |
| Multi-table migration risk | Potentially high | Usually lower for internal relations |

An isolated single-table app with no FKs and no external consumers feels little impact. Once a key propagates across dozens of tables and integration events, **the cost per code change** can dwarf initial development cost.

### 7.2. Questions to Gather Real Evidence

Before choosing a key structure, investigate:

1. **Who owns the coding rules?** Our company, partners, customers, or external regulators?
2. **How often have codes changed?** Are there code-fix tickets, past migrations, or upcoming renumbering plans?
3. **What is the uniqueness scope?** Global, per tenant, per organization, per status, or per time window?
4. **Can codes be reused?** Can a deactivated record's code be assigned to a new record?
5. **How many tables reference it?** Include direct FKs, composite PKs in child tables, and join tables.
6. **How many JPA classes depend on it?** Entities using `@EmbeddedId`, `@IdClass`, `@MapsId`, and `@JoinColumns`.
7. **How many external systems depend on it?** APIs, events, ETLs, reports, caches, data warehouses, search indexes.
8. **Are there zero-downtime requirements?** Can tables be locked/paused during code changes, or are rolling deployments required?
9. **Are rollback and audit trails required?** Can you verify that pre-change and post-change records are the same entity?
10. **Which queries matter most?** Are lookups mostly by SKU or by ID, and which indexes support each path?

A decision table documenting rationale is valuable:

| Criterion | Sample Investigation Result |
|---|---|
| Candidate key | tenant_id + sku |
| Immutability | No; SKU renumbering process exists |
| Referencing tables | Multiple order, inventory, and warranty tables |
| External APIs | SKU appears in URLs and events |
| Code history required | Yes |
| Proposed option | Immutable `product_id`, `UNIQUE(tenant_id, sku)`, code history table |
| Open decisions | SKU reuse policy and alias retention window |

The fact that a code has never changed so far **does not prove** it cannot change later. Check business contracts and future policies, not merely historical rows.

## 8. Comparing Two Relational Designs

### 8.1. Option A: PRIMARY KEY (tenant_id, sku)

~~~sql
CREATE TABLE catalog_products (
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(40) NOT NULL,
    display_name VARCHAR(180) NOT NULL,
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    product_tenant_id BIGINT NOT NULL,
    product_sku VARCHAR(40) NOT NULL,
    FOREIGN KEY (product_tenant_id, product_sku)
        REFERENCES catalog_products (tenant_id, sku)
);
~~~

Pros: `PRIMARY KEY` directly expresses the current uniqueness rule; no separate `product_id` needed. Cons: whenever SKU changes, you must keep foreign keys, entity identity, and cached entries consistent.

### 8.2. Option B: product_id as PK, Business Key as UNIQUE

~~~sql
CREATE TABLE catalog_products (
    product_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(40) NOT NULL,
    display_name VARCHAR(180) NOT NULL,
    CONSTRAINT uk_product_tenant_sku UNIQUE (tenant_id, sku)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL,
    CONSTRAINT fk_order_line_product_id
        FOREIGN KEY (product_id)
        REFERENCES catalog_products (product_id)
);
~~~

Renaming SKU is modeled as updating a business attribute:

~~~sql
UPDATE catalog_products
SET sku = 'CABLE-001'
WHERE product_id = 1001
  AND tenant_id = 42
  AND sku = 'USB-C-100';
~~~

Foreign key `order_lines.product_id` remains **1001**, needing no modification to continue referencing the same product. `UNIQUE(tenant_id, sku)` still enforces per-tenant code uniqueness.

Option B introduces a technical ID/index and requires an ID generation mechanism. Weigh that cost against avoiding cascading updates across referencing tables and eliminating managed-entity identity mutations.

## 9. JPA Design with an Immutable Surrogate ID

The following is **an alternative design** to the `@EmbeddedId` `CatalogProduct` entity shown earlier. Pick only one mapping per project persistence unit.

~~~java
package com.example.catalog;

import jakarta.persistence.*;
import java.util.Objects;

@Entity
@Table(
    name = "catalog_products",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_product_tenant_sku",
        columnNames = {"tenant_id", "sku"}
    )
)
public class CatalogProduct {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "product_id", nullable = false, updatable = false)
    private Long id;

    @Column(name = "tenant_id", nullable = false, updatable = false)
    private Long tenantId;

    @Column(name = "sku", nullable = false, length = 40)
    private String sku;

    @Column(name = "display_name", nullable = false, length = 180)
    private String displayName;

    @Version
    private long version;

    protected CatalogProduct() {}

    public CatalogProduct(Long tenantId, String sku, String displayName) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.sku = Objects.requireNonNull(sku);
        this.displayName = Objects.requireNonNull(displayName);
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }

    public void renameSku(String newSku) {
        if (newSku == null || newSku.isBlank() || newSku.length() > 40) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        this.sku = newSku;
    }
}
~~~

Notable points:

- **id** is an immutable primary key with no public setter.
- **tenantId** is treated as immutable in this illustrative model; tenant transfers are a separate domain decision.
- **sku** is an ordinary mutable attribute updated via `renameSku()`.
- **@Version** enables JPA to detect optimistic locking conflicts during synchronization.
- **@UniqueConstraint** documents per-tenant code uniqueness; on pre-existing DBs, ensure the constraint is genuinely created via DDL/migrations.
- **String.isBlank()** requires Java 11 or newer; use an equivalent check on older Java versions.

If your database does not support identity generation under your chosen mapping/DDL, substitute another provider-supported ID strategy. That does not alter the argument for **identity stability**.

Associations to the product now use a single foreign key:

~~~java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private CatalogProduct product;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}
}
~~~

When `CatalogProduct` changes SKU, `OrderLine.product` continues pointing to the same ID. If an order line must preserve the **SKU at the time of sale**, store a dedicated snapshot field; the product's current SKU is not an immutable historical record.

### 9.1. Updating a Business Key Inside a Transaction

Example using Spring transactions:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductCodeService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void rename(Long productId, String newSku) {
        CatalogProduct product = em.find(CatalogProduct.class, productId);
        if (product == null) {
            throw new IllegalArgumentException("Product not found");
        }

        product.renameSku(newSku);
        // Dirty checking synchronizes the sku column on flush/commit.
        // product_id and FKs referencing product_id do not change.
    }
}
~~~

This example assumes Spring's `EntityManager` and transaction manager are properly configured. In Jakarta EE, use **`jakarta.transaction.Transactional`** and the corresponding JTA container mechanism. Never confuse the two similarly named annotations as the same transaction mechanism.

If two requests concurrently try to rename two products in the same tenant to the same SKU, the **database UNIQUE constraint** is the final safeguard. Running a `SELECT` check before `UPDATE` does not prevent race conditions. On unique constraint or optimistic locking failures, handle errors per business policy rather than retrying blindly.

## 10. When Can a Composite Key Still Be Reasonable?

Do not infer that every composite key is a bad design. The crux is **whether its components are immutable and accurately represent identity**.

### 10.1. Join Tables Linking Two Entities with Immutable IDs

~~~sql
CREATE TABLE student_course_enrollments (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at TIMESTAMP NOT NULL,
    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES students(id),
    FOREIGN KEY (course_id) REFERENCES courses(id)
);
~~~

If business rules state a student has at most one enrollment relationship per course, and both `student_id` and `course_id` are immutable technical IDs, a composite PK accurately expresses the relationship's identity. If multiple re-enrollments and history must be retained, revisit the key design.

### 10.2. Lines with Immutable Internal Identifiers

A document line can be identified by **(document_id, immutable_line_id)** when both values are assigned once and never change. Conversely, **(document_id, display_order)** is unstable if users can drag-and-drop display order. Keep `line_id` as the key component and `display_order` as a mutable attribute.

### 10.3. Multi-Tenancy

In multi-tenant systems, **(tenant_id, local_record_id)** can be a valid composite key when `local_record_id` is unique within a tenant and every component is stable. Even with globally unique surrogate IDs, you may still need composite unique/FK constraints or access controls to prevent unauthorized cross-tenant references.

Choosing a technical ID does not eliminate multi-tenant data isolation and authorization requirements.

## 11. Migrating from a Composite Business PK to a Surrogate PK

A legacy system might currently use:

~~~text
catalog_products PRIMARY KEY (tenant_id, sku)
order_lines FOREIGN KEY (product_tenant_id, product_sku)
~~~

and aim to transition to:

~~~text
catalog_products PRIMARY KEY (product_id)
catalog_products UNIQUE (tenant_id, sku)
order_lines FOREIGN KEY (product_id)
~~~

This is an **identity-changing migration** requiring controlled phases. You cannot finish it merely by swapping `@EmbeddedId` for `@Id` in Java.

### 11.1. Discovery Phase

Inventory every direct/indirect referencing table, foreign keys sitting inside child primary keys, stored procedures, triggers, views, ETLs, events, APIs, native queries, caches, and applications consuming the old key. Identify orphaned rows, duplicates, or inconsistent code rules before backfilling.

### 11.2. Schema Expansion Phase

Add the **product_id** column to the products table, populate a unique ID for each row, and add appropriate constraints. Pick `BIGINT`/sequence, identity, or UUID based on DB and provider capabilities. In systems with active writes, ensure `product_id` is populated for **both existing and newly inserted rows** during transition.

Keep the legacy composite key valid while applications are not yet fully migrated.

### 11.3. Referencing Table Migration Phase

Add `product_id` to each child table, then backfill via JOIN on the old key. PostgreSQL SQL example:

~~~sql
-- Assumes product_id column has already been added to both tables.
UPDATE order_lines AS ol
SET product_id = p.product_id
FROM catalog_products AS p
WHERE ol.product_tenant_id = p.tenant_id
  AND ol.product_sku = p.sku;
~~~

Audit child rows with unpopulated `product_id`, resolve orphans, and build new indexes and FKs. While old and new application versions run concurrently, maintain consistency across both reference paths. Never drop legacy columns while older app versions still write to them.

### 11.4. Mapping and Constraint Cutover Phase

Update entities, repositories, services, queries, and protocols to use `product_id`. Replace `@EmbeddedId` or `@IdClass` on `CatalogProduct` with the stable `@Id`, keeping `UNIQUE(tenant_id, sku)`. Once all consumers use the new structure, switch the actual DB `PRIMARY KEY`/FKs and remove legacy dependencies.

Building indexes or altering `PRIMARY KEY` on large tables can cause substantial locking; plan timing and migration tooling around your DBMS's online DDL support, data size, and uptime SLAs.

### 11.5. Downstream Refresh Phase

Handle `EntityManager` sessions holding old IDs, second-level caches, application caches, search indexes, and CDC/event consumers. If clients still hit URLs carrying SKUs, maintain old-code-to-`productId` mappings or compatible API versions per agreed contracts.

Multi-phase migrations demand significant effort. **That is part of the maintenance debt** you incur whenever a mutable business key is chosen as the PK.

## 12. Changing Codes When Migration Is Not Yet Possible

On legacy schemas, a business key update can be handled as a controlled **re-identification workflow**:

1. Confirm the old and new records truly represent the same business entity.
2. Verify the new code does not collide and the actor is authorized to change codes.
3. Plan parent/child updates considering foreign keys, transactions, triggers, DB locks, and `ON UPDATE CASCADE` behavior.
4. Coordinate persistence contexts, caches, indexes, events, APIs, and external consumers.
5. Record audit logs and recovery procedures if a step fails.

Without `ON UPDATE CASCADE` or constraints allowing ordered updates (such as deferrable constraints), never assume updating children first or parent first will succeed. You may need to insert a new row and migrate references under control, adjust constraints, or execute multi-step updates depending on schema and DBMS.

**Never directly mutate the `@EmbeddedId` field of a managed entity** to perform this workflow. That relies on unspecified JPA behavior.

### 12.1. Limits of Rollback

A database transaction can roll back changes inside that database. However, emails already sent, HTTP calls already completed, Kafka events already consumed, or search indexes already updated do not automatically revert when the DB rolls back. When synchronizing multiple systems, consider transactional outbox patterns, events carrying stable IDs, idempotency, and compensating actions.

## 13. Code History and Time-Scoped Uniqueness

A business key can evolve across multiple generations:

~~~text
product_id | tenant_id | sku         | valid_from | valid_to
-----------+-----------+-------------+------------+---------
1001       | 42        | USB-C-100   | 2024-01-01 | 2025-05-01
1001       | 42        | CABLE-001   | 2025-05-01 | 2026-03-01
1001       | 42        | CABLE-01-B  | 2026-03-01 | null
~~~

This is an illustrative model. Real implementations must define inclusive/exclusive validity bounds, non-overlapping interval constraints, history-edit permissions, and point-in-time code uniqueness.

If an SKU can be reused for a new product after an old product is retired, a historical event carrying only SKU cannot identify the right product. A stable ID or a code-plus-timestamp pair may be needed in integration contracts.

### 13.1. Business Key Canonicalization

The following strings might be treated as the same code by the business:

~~~text
"ABC-01"
"abc-01"
"ABC-01 "
~~~

Collation, trimming rules, casing, and encoding affect uniqueness. You may need application-level normalization, functional unique indexes, or normalized DB columns. A standard **`@UniqueConstraint`** on two columns does not automatically enforce canonicalization rules.

Frequent formatting cleanups are an additional reason to avoid making raw user codes permanent keys.

## 14. Performance: Measure Against Real Workloads

Surrogate keys usually narrow child FKs while adding an ID/index on the parent table. When evaluating, consider:

- `BIGINT` size versus UUID or `BIGINT + VARCHAR`.
- Indexes for `PRIMARY KEY` and `UNIQUE` business keys.
- Single-column versus multi-column JOINs, selectivity, and index column order.
- Frequency of writes/code changes and number of rows needing cascades.
- Partitioning, multi-tenancy, index locality, and buffer cache pages.
- Query ratio by `productId` versus by `SKU`.

If most queries filter by SKU, you still need an index on the business key even with `productId` as the PK. Never claim a surrogate design is faster by some fixed ratio without benchmarking against your real DB, data, and queries.

## 15. Common Design Mistakes

### 15.1. Treating "Currently Unique" as Proof of "Never Changes"

A business key can be unique right now yet still change due to typo corrections, corporate reorganizations, or code-format updates. Obtain an explicit immutability guarantee from the business.

### 15.2. Using a Setter to Mutate @EmbeddedId and Calling merge()

JPA does not define mutating a managed entity's primary key as a normal attribute update. `merge()` is not a key-renaming command. Design stable identities or explicit migration plans.

### 15.3. Switching to a Surrogate PK but Dropping the Business Key UNIQUE Constraint

If `PK (tenant_id, sku)` previously prevented duplicate codes, after switching to `product_id` you must still enforce `UNIQUE(tenant_id, sku)` or the equivalent business rule. Running a `SELECT` check before `INSERT` is insufficient under concurrency.

### 15.4. Believing ON UPDATE CASCADE Refreshes the Entire System

Cascading only updates properly configured DB constraints. JPA contexts, caches, APIs, and external events do not refresh keys automatically.

### 15.5. Using Display Order as Part of the ID

If users reorder rows, `display_order` or `line_number` should not be a permanent identity component. Maintain a dedicated `line_id` instead.

### 15.6. Deleting and Recreating Records to Change a Code

Deleting the old row can be blocked by FKs, trigger cascade deletes, or destroy the identity relied upon by audit trails and partners. Creating a new row is only appropriate when the business truly considers it a separate entity or handles full reference transfer.

### 15.7. Changing PK in the DB While Still Using Stale JPA/Cache State

`EntityManager` sessions and caches may still reference old IDs. Migrations require session boundaries, cache invalidation, and provider-supported data refreshes.

### 15.8. Ignoring External Contract Costs

Even if the DB uses a surrogate PK, APIs and events exposing mutable codes as permanent IDs will still suffer compatibility breakage. Decide on stable external IDs and historical code resolution.

## 16. Applied Exercises

### Exercise 1: Employee Code Changes After Merger

Schema has `employees PK(company_id, employee_code)`, `timesheets FK(company_id, employee_code)`, and `payrolls FK(company_id, employee_code)`. After a department merger, an employee receives a new code while remaining the same person.

**Question:** Should `employee_code` inside `@EmbeddedId` be edited?

**Hint:** Never change a managed entity's ID with a setter. Assess the cost of migrating FKs, JPA mappings, caches, reports, and audit logs. An immutable `employee_id` paired with a unique constraint on the business code makes the model far easier to maintain.

### Exercise 2: Reordering Order Lines

`OrderLine` uses `PRIMARY KEY(order_id, line_number)`, yet the UI allows drag-and-drop reordering.

**Question:** Is `line_number` stable?

**Hint:** If it represents display order, it should not be an ID component. Consider an immutable `line_id` and a separate `display_order`. Only if line numbers are permanently assigned by business contract does a composite key carry different semantics.

### Exercise 3: Join Table with Two Technical IDs

`Permission` has `PRIMARY KEY(user_id, resource_id)`; both IDs are immutable and each pair exists at most once.

**Question:** Is creating a new `permission_id` mandatory?

**Hint:** No. A composite PK can be right when the record's identity is literally the stable relationship pair. However, if you ever need to store multiple historical permission grants for the same pair, revisit the key structure.

### Exercise 4: Assessing Maintenance Debt

A system has 40 tables holding FKs to `(tenant_id, sku)`, 6 services publishing/consuming that code in events, and an annual SKU renumbering business policy.

**Question:** Beyond an `UPDATE` on the products table, what other costs must be accounted for?

**Hint:** FK updates, transaction locks, indexes, JPA mappings, caches, audits, API/event compatibility, CDC, consumers, migrations, concurrency testing, and recovery procedures. Compare against the cost of adding `product_id` and `UNIQUE(tenant_id, sku)`.

### Exercise 5: Losing Uniqueness During PK Migration

A development team switches the PK from `(tenant_id, sku)` to `product_id` without creating a `UNIQUE` constraint on tenant and code.

**Question:** What can go wrong?

**Hint:** Two products can share the same SKU within a tenant without a constraint protecting them. Concurrent transactions make Java-only existence checks even less reliable.

### Exercise 6: Reused SKUs

Code `A1` belonged to product `P1` before 2025, then was reassigned to `P2` in 2026. An event from 2024 contains only `sku=A1`.

**Question:** Why can you not resolve the event using only the current SKU?

**Hint:** The same code can refer to two different entities at different points in time. You need a stable ID or timestamp context combined with a code-history mapping table.

## 17. Quick Decision Table

| Scenario | Typically Appropriate Design |
|---|---|
| Key contains an editable code | Immutable technical PK, UNIQUE business key |
| Key contains email, username, or phone number | Do not default to using as PRIMARY KEY |
| Composite key of two immutable IDs in a join table | Composite PK can be kept |
| Business code has a history of changes | Stable ID plus code/alias history when needed |
| Many FKs and external consumers | Prefer stable IDs and clear integration contracts |
| Legacy schema already has a mutable composite PK | Multi-phase migration or controlled key-change workflow |
| Code is only unique within a tenant | Maintain unique rule and proper tenant-scoped authorization |
| Code is immutable by domain contract | Composite PK can make sense if every component is stable |

## 18. Conclusion

Evaluating composite keys must begin with **the mutability of each key component**, before picking `@EmbeddedId` or `@IdClass` syntax. If a business key can change, placing it in the `PRIMARY KEY` turns code edits into identity changes that can ripple through **foreign keys, the persistence context, caches, APIs, events, audits, and migrations**.

For mutable business codes, an approach that typically reduces lifecycle cost is an **immutable technical primary key**, while preserving uniqueness with a **`UNIQUE` constraint** and storing code history if the business requires it. Composite keys remain appropriate when their components truly represent identity and remain genuinely immutable.

Decisions should weigh **initial modeling cost** against **change frequency and per-change blast radius across the whole system**. A well-chosen key preserves stable data identity through foreseeable business changes.
