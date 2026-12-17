# Options for Mapping Supertype–Subtype Hierarchies to Tables

An asset management system tracks both **physical assets** (computers, printers) and **digital assets** (data files, software licenses). Both have an asset ID and name; however, physical assets have a serial number and weight, while digital assets have a file format and byte size. Should everything be stored in **one table**, in **a shared assets table plus separate tables**, or **one complete table per type**?

That is the **supertype–subtype mapping** problem from the Enhanced Entity–Relationship (**EER**) model to the relational model. Mapping choices directly affect integrity constraints, data duplication, SQL complexity, query performance, and the ability to add new types.

In the **Relational Design** chapter of **DATABASE_FUNDAMENTALS**, this lesson connects entity models with table structures, identity, primary/foreign keys, normalization, SQL, transactions, and indexes. Examples use **PostgreSQL**; modeling principles are general, while constraint details and features of each DBMS must be verified against the specific product and version.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish a **supertype** from a **subtype**, especially separating *is-a* relationships from *has-a* or one-to-many relationships.
2. Determine both dimensions of specialization constraints: **total/partial** and **disjoint/overlapping**.
3. Compare the three main mapping strategies: **single table for the whole hierarchy**, **parent table + child tables**, and **one table per concrete subtype**.
4. Choose appropriate **PK, FK, UNIQUE, NOT NULL, CHECK** constraints and recognize invariants hard to enforce with standard SQL constraints.
5. Read and write PostgreSQL DDL/SQL examples for each strategy, along with queries and type changes.
6. Evaluate impacts on data integrity, polymorphic queries, extensibility, migrations, and operations.

## 2. Understanding Supertype and Subtype Properly

A **supertype** is an entity type describing shared attributes, identity, and rules. A **subtype** describes a subset of supertype entities having specialized attributes or behavior. This relationship is called **specialization** when going from parent to child, or **generalization** when grouping subtypes into a parent.

Example:

| Type | Attributes |
|---|---|
| **Asset (supertype)** | `asset_id`, `asset_name` |
| **PhysicalAsset (subtype)** | Shared attributes of Asset; plus `serial_number`, `weight_kg` |
| **DigitalAsset (subtype)** | Shared attributes of Asset; plus `file_format`, `size_bytes` |

A computer with asset ID `301` is a **PhysicalAsset** and simultaneously an **Asset**. It **keeps the same identity**, rather than being an independent parent asset and an independent child asset.

```mermaid
classDiagram
    class Asset {
        +BIGINT asset_id
        +TEXT asset_name
    }
    class PhysicalAsset {
        +TEXT serial_number
        +NUMERIC weight_kg
    }
    class DigitalAsset {
        +TEXT file_format
        +BIGINT size_bytes
    }
    Asset <|-- PhysicalAsset
    Asset <|-- DigitalAsset
```

**This is an "is-a" relationship:** a physical asset *is an* asset. It differs from:

- **One-to-many (1:N) relationship:** a customer **has many** orders. An order is not a kind of customer; an order has its own identity and FK `customer_id`.
- **Composition (*part-of/has-a*) relationship:** a computer **has** components. Components are not subtypes of the computer.
- **Self-referencing relationship:** an employee has a manager who is also an employee; the two records are **two distinct individuals**, not one individual in two types.

When mapping supertype–subtype, the central question is **which tables represent the same entity**, and how to keep consistency across those representations.

## 3. EER Constraints to Determine Before Choosing Tables

### 3.1. Total and Partial

- **Total specialization:** every entity of the supertype **must belong to at least one subtype**. For example, if the system manages only physical and digital assets, every `Asset` must belong to at least one of the two types.
- **Partial specialization:** a supertype entity **may not belong to any subtype yet**. For example, an asset under classification may be created at the `Asset` level first and assigned a type later.

Total participation is a constraint on **subtype existence**, not simply "the kind column is non-NULL." A parent row having `asset_kind = 'PHYSICAL'` without a row in the physical child table still violates the total business rule.

### 3.2. Disjoint and Overlapping

- **Disjoint:** an entity belongs to **at most one** subtype in the set under consideration. In the assumed example, an asset is classified **either physical or digital**.
- **Overlapping:** an entity can belong to **multiple subtypes simultaneously**. For example, an employee can be both **Mentor** and **Tester** at the same time.

These two axes are **independent**: a hierarchy can be total-disjoint, partial-disjoint, total-overlapping, or partial-overlapping.

| Rule | Asset Is Physical Only | Asset Is Both Physical and Digital | Asset Belongs to No Subtype Yet |
|---|---|---|---|
| **Total + Disjoint** | Valid | Invalid | Invalid |
| **Partial + Disjoint** | Valid | Invalid | Valid |
| **Total + Overlapping** | Valid | Valid | Invalid |
| **Partial + Overlapping** | Valid | Valid | Valid |

This table assumes only the two subtypes under consideration. Validity of each case changes according to **business-confirmed rules**, not inferred solely from subtype names.

### 3.3. Questions That Must Be Answered Before Mapping

1. Can a supertype be created **independently** when the subtype is not yet known?
2. Can one entity hold **multiple roles/subtypes** simultaneously?
3. Must `asset_id` be **unique across the entire hierarchy**?
4. Do other tables need an **FK pointing to any Asset** regardless of subtype?
5. How many specialized fields do subtypes have, and are those fields mandatory?
6. Do users usually read **all assets**, or primarily one asset type?
7. If changing type, must it keep **the same identity and history**?

These answers determine whether a mapping preserves semantics and constraints.

## 4. Overview of Three Common Mapping Approaches

From the same `Asset → PhysicalAsset, DigitalAsset` hierarchy, there are three primary approaches:

| Strategy | Common Names | How a Physical Asset Is Stored |
|---|---|---|
| **Single table for the whole hierarchy** | *Single table inheritance*, *table per hierarchy* (**TPH**) | One row in `assets` holding shared attributes, `asset_kind`, and physical fields |
| **Parent table and child tables** | *Class table inheritance*, *table per type* (**TPT/Joined**) | One row in `assets` and one row in `physical_assets` sharing **the same key** |
| **One table per concrete type** | *Concrete table inheritance*, *table per concrete class* (**TPC**) | One row in `physical_assets` holding both shared and specialized attributes, no parent row needed |

The names TPH/TPT/TPC are common in several ORMs; other tools' documentation may use different terms or have different limits. These are **schema representation strategies**, not three immutable laws applying to every DBMS.

```mermaid
flowchart TB
    E["EER Model: Asset has PhysicalAsset and DigitalAsset"]
    E --> A["TPH: one table with discriminator column"]
    E --> B["TPT: Asset table + two child tables sharing PK"]
    E --> C["TPC: two concrete-type tables holding shared attributes too"]
```

The next three sections describe **alternative designs**. DDL uses distinct `demo_*` table names so readers can inspect and compare them without mistakenly deploying all three at once in one system.

## 5. Option A: Single Table for the Entire Hierarchy (TPH)

### 5.1. Principle

Combine all shared attributes and specialized attributes into **one table**, with a **discriminator** column such as `asset_kind`:

| asset_id | asset_name | asset_kind | serial_number | weight_kg | file_format | size_bytes |
|---:|---|---|---|---:|---|---:|
| 301 | Máy tính A | PHYSICAL | SN-301 | 2.50 | NULL | NULL |
| 302 | Tài liệu B | DIGITAL | NULL | NULL | PDF | 102400 |

`NULL` in specialized fields **can be the valid result of a column not applying to that type**, different from missing required data. `CHECK` conditions should clearly express this distinction.

### 5.2. Illustrative PostgreSQL DDL

The example assumes a **total + disjoint** hierarchy: each asset is exactly one of two types.

```sql
CREATE TABLE demo_assets_single (
    asset_id BIGINT PRIMARY KEY,
    asset_name TEXT NOT NULL,
    asset_kind TEXT NOT NULL
        CHECK (asset_kind IN ('PHYSICAL', 'DIGITAL')),

    -- Specialized attributes of PHYSICAL:
    serial_number TEXT UNIQUE,
    weight_kg NUMERIC(12,3),

    -- Specialized attributes of DIGITAL:
    file_format TEXT,
    size_bytes BIGINT,

    CONSTRAINT ck_weight_positive
        CHECK (weight_kg IS NULL OR weight_kg > 0),
    CONSTRAINT ck_size_nonnegative
        CHECK (size_bytes IS NULL OR size_bytes >= 0),
    CONSTRAINT ck_asset_type_fields
        CHECK (
            (
                asset_kind = 'PHYSICAL'
                AND serial_number IS NOT NULL
                AND weight_kg IS NOT NULL
                AND file_format IS NULL
                AND size_bytes IS NULL
            )
            OR
            (
                asset_kind = 'DIGITAL'
                AND serial_number IS NULL
                AND weight_kg IS NULL
                AND file_format IS NOT NULL
                AND size_bytes IS NOT NULL
            )
        )
);
```

Because `asset_kind` is declared `NOT NULL` and the branches use `IS NULL`/`IS NOT NULL`, the constraint ensures required fields for each type are not left blank. This matters because in SQL, a `CHECK` expression evaluating to **UNKNOWN** (e.g., due to `NULL`) normally is not rejected; do not replace `IS NOT NULL` with comparisons prone to producing UNKNOWN.

```sql
INSERT INTO demo_assets_single
    (asset_id, asset_name, asset_kind, serial_number, weight_kg)
VALUES
    (301, 'Máy tính A', 'PHYSICAL', 'SN-301', 2.500);

INSERT INTO demo_assets_single
    (asset_id, asset_name, asset_kind, file_format, size_bytes)
VALUES
    (302, 'Tài liệu B', 'DIGITAL', 'PDF', 102400);

SELECT asset_id, asset_name, serial_number, weight_kg
FROM demo_assets_single
WHERE asset_kind = 'PHYSICAL';
```

If you try inserting a `PHYSICAL` row without `serial_number`, `ck_asset_type_fields` rejects it. If you try populating both `serial_number` and `file_format` on a `DIGITAL` row, the constraint also rejects it per the example's exclusion rule.

### 5.3. Advantages and Limitations

**Advantages:**

- A single shared primary key; other business tables can place FKs directly to `demo_assets_single(asset_id)`.
- Querying the whole supertype **needs no JOIN or UNION across subtype tables**.
- Many total-disjoint constraints can be enforced using `NOT NULL` and `CHECK` within the same row.
- Changes to certain shared attributes affect only one table.

**Limitations:**

- The more subtypes and specialized attributes exist, the more inapplicable columns (often `NULL`) accumulate.
- Adding a subtype may require adding columns, editing constraints, and updating related code.
- Direct `NOT NULL` on individual specialized columns cannot be used across all rows; conditional checks are required.
- A single discriminator fits **disjoint**, yet does not directly represent an individual belonging to **multiple subtypes**. For overlapping, role flags or another mechanism are needed; stuffing multiple roles into one `asset_kind` string easily causes inconsistencies.

Not every `NULL` column violates normalization. Normalization analysis must inspect keys, functional dependencies, and data semantics, not just count `NULL` cells.

## 6. Option B: Parent Table and Child Tables (TPT/Joined)

### 6.1. Principle

Create a **shared** table holding the identifier and attributes common to all assets; each subtype has its own table holding **only specialized attributes**. A physical asset is stored across two rows sharing **the same `asset_id`**.

```text
demo_assets_joined
  asset_id (PK) | asset_name | asset_kind
  301           | Máy tính A | PHYSICAL

demo_physical_assets_joined
  asset_id (PK, FK -> demo_assets_joined) | serial_number | weight_kg
  301                                      | SN-301        | 2.500
```

Key point: `physical_assets.asset_id` is both **the child table's PK** and **an FK to the parent table**. The `PRIMARY KEY` constraint ensures each asset has at most one row in that subtype; the FK ensures no child row exists without a parent row. This is a **shared primary key** relationship, often described as 1:0..1 between the two tables.

### 6.2. PostgreSQL DDL with Subtype Validation

To clearly illustrate a **disjoint** hierarchy, the example adds `asset_kind` on the parent table and a fixed kind value on each child table. Composite FK `(asset_id, asset_kind)` prevents attaching the wrong subtype.

```sql
CREATE TABLE demo_assets_joined (
    asset_id BIGINT PRIMARY KEY,
    asset_name TEXT NOT NULL,
    asset_kind TEXT NOT NULL
        CHECK (asset_kind IN ('PHYSICAL', 'DIGITAL')),
    UNIQUE (asset_id, asset_kind)
);

CREATE TABLE demo_physical_assets_joined (
    asset_id BIGINT PRIMARY KEY,
    asset_kind TEXT NOT NULL DEFAULT 'PHYSICAL'
        CHECK (asset_kind = 'PHYSICAL'),
    serial_number TEXT NOT NULL UNIQUE,
    weight_kg NUMERIC(12,3) NOT NULL CHECK (weight_kg > 0),
    CONSTRAINT fk_physical_parent
        FOREIGN KEY (asset_id, asset_kind)
        REFERENCES demo_assets_joined (asset_id, asset_kind)
        ON DELETE CASCADE
        ON UPDATE RESTRICT
);

CREATE TABLE demo_digital_assets_joined (
    asset_id BIGINT PRIMARY KEY,
    asset_kind TEXT NOT NULL DEFAULT 'DIGITAL'
        CHECK (asset_kind = 'DIGITAL'),
    file_format TEXT NOT NULL,
    size_bytes BIGINT NOT NULL CHECK (size_bytes >= 0),
    CONSTRAINT fk_digital_parent
        FOREIGN KEY (asset_id, asset_kind)
        REFERENCES demo_assets_joined (asset_id, asset_kind)
        ON DELETE CASCADE
        ON UPDATE RESTRICT
);
```

`UNIQUE(asset_id, asset_kind)` on the parent table gives the composite FK a valid unique target under PostgreSQL rules. Because `asset_id` is already the PK, this pair is also logically unique; extra indexes/constraints carry cost and should be evaluated in real designs. The composite FK means:

- A row in `demo_physical_assets_joined` can only reference a parent with `asset_kind = 'PHYSICAL'`.
- A row in `demo_digital_assets_joined` can only reference a parent with `asset_kind = 'DIGITAL'`.
- One `asset_id` cannot simultaneously appear in both child tables **under the current constraints**, since the parent row has only one `asset_kind` value.

Example inserting data in a transaction:

```sql
BEGIN;

INSERT INTO demo_assets_joined (asset_id, asset_name, asset_kind)
VALUES
    (301, 'Máy tính A', 'PHYSICAL'),
    (302, 'Tài liệu B', 'DIGITAL');

INSERT INTO demo_physical_assets_joined
    (asset_id, serial_number, weight_kg)
VALUES (301, 'SN-301', 2.500);

INSERT INTO demo_digital_assets_joined
    (asset_id, file_format, size_bytes)
VALUES (302, 'PDF', 102400);

COMMIT;
```

The same `asset_id` represents **one asset across two tables**. To read both shared and specialized attributes of physical assets, JOIN:

```sql
SELECT a.asset_id, a.asset_name,
       p.serial_number, p.weight_kg
FROM demo_assets_joined AS a
JOIN demo_physical_assets_joined AS p
  ON p.asset_id = a.asset_id
ORDER BY a.asset_id;
```

To read all assets, query the parent table for shared fields; when specialized fields are also needed for every type, use `LEFT JOIN`s or separate branched queries.

### 6.3. Important Limitation: Child-to-Parent FKs Do Not Ensure "Total"

In this example, the DBMS still allows:

```sql
INSERT INTO demo_assets_joined (asset_id, asset_name, asset_kind)
VALUES (303, 'Máy in chưa nhập chi tiết', 'PHYSICAL');
```

At this point there is a **PHYSICAL parent row** without a row in `demo_physical_assets_joined`. All FKs and `CHECK`s above remain satisfied. Thus, the example enforces **disjointness** on child tables, yet **does not enforce mandatory subtype presence** for every parent row.

You can find rows missing subtype records:

```sql
SELECT a.asset_id, a.asset_kind
FROM demo_assets_joined AS a
LEFT JOIN demo_physical_assets_joined AS p
  ON p.asset_id = a.asset_id
LEFT JOIN demo_digital_assets_joined AS d
  ON d.asset_id = a.asset_id
WHERE (a.asset_kind = 'PHYSICAL' AND p.asset_id IS NULL)
   OR (a.asset_kind = 'DIGITAL' AND d.asset_id IS NULL);
```

If the EER specification is **total**, this gap must be addressed. Options include forcing the application to create parent and child **in the same transaction**, validating on workflow completion, or using appropriate constraint/trigger mechanisms so the DBMS enforces the invariant when required. **Merely operating inside a transaction does not create a constraint requiring child rows**; transactions only make the executed statements atomic.

If the specification is **partial**, having a parent without a child can be completely valid; adjust the meaning and domain of `asset_kind` accordingly, such as permitting an unclassified state.

### 6.4. Advantages and Limitations

**Advantages:**

- Each specialized table has its own columns and `NOT NULL` matching its type, avoiding inapplicable fields.
- Shared attributes are stored once; parent-level updates need no synchronization across multiple copies.
- There is a parent table **serving as a unified FK target** for all asset types.
- Easy to model **overlapping** by allowing one `asset_id` in multiple child tables when permitted by business rules (and without exclusion constraints like the example above).

**Limitations:**

- Reading full info for a subtype typically requires a JOIN; querying multiple types can get complex.
- Creating, deleting, and changing types require coordinating multiple tables, usually in transactions.
- Child-to-parent FKs only ensure **children have parents**, not by default that **every parent has a child**.
- Enforcing "a parent row belongs to exactly one subtype" may need a composite discriminator as shown or another checking mechanism; with many child tables, adding types and migrations must be carefully managed.

**Delete behavior:** `ON DELETE CASCADE` from parent to child fits when child rows are dependent extensions of **the same entity**. Deleting a single child row **does not automatically delete the parent row**. If subtypes record history needing retention, review deletion policies.

## 7. Option C: One Complete Table per Concrete Type (TPC)

### 7.1. Principle

No physical parent table is created. Each subtype table contains **both shared and specialized attributes**:

```text
demo_physical_assets_concrete
  asset_id | asset_name | serial_number | weight_kg

demo_digital_assets_concrete
  asset_id | asset_name | file_format | size_bytes
```

This fits best when **every object belongs to a concrete type**, the types are sufficiently independent, and most queries/relationships attach to individual types. If a supertype entity **does not yet belong to any subtype** (partial specialization), two concrete tables alone cannot store it without adding another structure.

### 7.2. DDL and Union Query Example

```sql
CREATE TABLE demo_physical_assets_concrete (
    asset_id BIGINT PRIMARY KEY,
    asset_name TEXT NOT NULL,
    serial_number TEXT NOT NULL UNIQUE,
    weight_kg NUMERIC(12,3) NOT NULL CHECK (weight_kg > 0)
);

CREATE TABLE demo_digital_assets_concrete (
    asset_id BIGINT PRIMARY KEY,
    asset_name TEXT NOT NULL,
    file_format TEXT NOT NULL,
    size_bytes BIGINT NOT NULL CHECK (size_bytes >= 0)
);

INSERT INTO demo_physical_assets_concrete
    (asset_id, asset_name, serial_number, weight_kg)
VALUES (301, 'Máy tính A', 'SN-301', 2.500);

INSERT INTO demo_digital_assets_concrete
    (asset_id, asset_name, file_format, size_bytes)
VALUES (302, 'Tài liệu B', 'PDF', 102400);

CREATE VIEW demo_all_assets_concrete AS
SELECT asset_id, asset_name, 'PHYSICAL'::TEXT AS asset_kind
FROM demo_physical_assets_concrete
UNION ALL
SELECT asset_id, asset_name, 'DIGITAL'::TEXT AS asset_kind
FROM demo_digital_assets_concrete;

SELECT asset_id, asset_name, asset_kind
FROM demo_all_assets_concrete
ORDER BY asset_id;
```

`UNION ALL` keeps all rows from both tables **without deduplicating**. Each table has its own PK, yet if the application inserts `asset_id = 301` into both tables, both PKs **can still succeed**, and the view returns two rows with the same ID. Thus **there is no global PK constraint across the two tables** in pure TPC design.

### 7.3. Advantages and Limitations

**Advantages:**

- Each table has exact columns applicable to that type; `NOT NULL` and specialized constraints are declared directly.
- Querying a single type is usually simple, needing no JOIN to a parent table.
- Easy to change certain specialized attributes with minimal impact on other subtypes.

**Limitations:**

- Shared attributes such as `asset_name` and shared rules must be **repeated across table definitions**; adding/editing shared attributes requires changing multiple places.
- Querying "all assets" usually requires `UNION ALL` or an equivalent combining layer.
- No **actual parent table** exists for normal FKs from other tables to reference any asset. In PostgreSQL, a standard `UNION ALL` view cannot serve as an FK target.
- Uniqueness of `asset_id` **across the whole hierarchy** is not guaranteed by separate PKs; an ID-issuing mechanism and suitable constraints are required if needed.
- If an entity appears in multiple overlapping subtypes, shared attributes risk **duplication and inconsistency**.
- Partial specialization or changing types may require extra tables, data movement, and complex reference updates.

Solutions such as creating a **shared identity registry table** can address cross-type FKs or uniqueness, yet then the architecture becomes a **hybrid variant**, no longer pure TPC with only child tables.

## 8. Comparison Table for Selection

| Criterion | TPH: One Table | TPT: Parent + Child | TPC: One Table per Type |
|---|---|---|---|
| Shared attributes | One copy in every row of the single table | Once in the parent table row | Repeated in every subtype table |
| Specialized attributes | Inapplicable columns are usually `NULL` | Live in the matching child table | Live in the concrete type table |
| Querying all assets | Read one table | Read parent for shared fields; JOIN if details needed | Usually `UNION ALL` concrete tables |
| Querying full details of one subtype | Filter by discriminator | JOIN parent and child | Read one subtype table |
| FKs from other objects to any type | Easy, single shared PK | Easy, FK to parent table PK | Hard, no parent table as target |
| Total-disjoint constraint | Checkable via single-row `CHECK` | Must verify **parent has child**, beyond FKs | Depends on ID allocation and ensuring one table per entity |
| Overlapping subtypes | Awkward with a single discriminator | More natural with multiple child tables sharing parent key, if allowed | Risks duplicating shared attributes |
| Adding a new subtype | Alter shared table and constraints | Add child table; update discriminator/constraints | Add table and union queries |
| Write complexity | Usually one table | Usually multiple tables in a transaction | One subtype table, though changing type is complex |
| Primary risk | Inapplicable columns and conditional constraints | Missing child rows or type mismatch without constraints | Cross-table ID collision, repeated rules, missing parent FK |

**There is no absolute best strategy.** Choose based on business model correctness first, then evaluate SQL, indexes, JOIN/UNION cost, write volume, and extensibility requirements. Avoid claiming one technique is always "faster" without real workloads and queries to measure.

## 9. Mapping Partial, Total, Disjoint, and Overlapping

### 9.1. Total + Disjoint Hierarchies

Each entity belongs to **exactly one** subtype:

- **TPH:** a mandatory `asset_kind` column plus conditional `CHECK`, often the clearest expression—especially when subtypes have few specialized attributes.
- **TPT:** parent and subtype share PK; a composite FK with discriminator prevents mismatched types as shown. Must **additionally guarantee child existence** if total participation is required when data is accepted.
- **TPC:** feasible if every object belongs to a concrete type and no standalone parent is needed. Global identity and polymorphic references, if any, must be solved.

### 9.2. Partial + Disjoint Hierarchies

An entity may belong only to the supertype:

- **TPH:** permit a `BASE` kind or unclassified status and specify corresponding subtype columns.
- **TPT:** can store a parent row without child rows; however, the discriminator column must allow and accurately represent this state.
- **TPC:** concrete tables alone cannot store standalone supertype rows. Extra structure is needed if the business requires storing them.

### 9.3. Overlapping Hierarchies

For example, an `Employee` can be both a `Mentor` and a `Tester`. A single value `employee_kind = 'MENTOR'` or `'TESTER'` cannot describe both roles simultaneously.

**TPT with a parent table and role tables** is usually natural:

```text
employees(employee_id PK, full_name)
mentors(employee_id PK, FK -> employees, mentor_level)
testers(employee_id PK, FK -> employees, test_specialty)
```

If an `employee_id` has rows in both `mentors` and `testers`, they hold both roles concurrently. To **forbid** overlap, add appropriate constraints/logic; individual table FKs do not prevent it.

TPH can still represent overlapping via multiple boolean flag columns or conditional fields, though combinations of roles and applicable fields must be managed. Pure TPC risks duplicating shared attributes across role tables.

### 9.4. "Exactly One" Differs from "At Most One"

In TPT, a child-table structure with PK=FK normally ensures **a parent row has at most one row in each child table**. Achieving true total-disjoint requires both:

1. **Exclusion:** cannot simultaneously have rows in mutually exclusive subtypes.
2. **Coverage:** every parent row must have at least one row in the right subtype.

One-way FKs from child to parent usually only guarantee parent existence. Without extra constraints, parents **without children** can still exist. That is why a schema looking "right with 1:1 relationships" may still not enforce the full EER specification.

## 10. Choosing Keys, References, and Integrity

### 10.1. Sharing Identity Between Parent and Child

For TPT, the standard pattern is:

```sql
-- Illustrative template; do not run standalone:
CREATE TABLE child_type (
    asset_id BIGINT PRIMARY KEY
        REFERENCES parent_type(asset_id),
    subtype_attribute TEXT NOT NULL
);
```

Each child row **does not need a completely different new ID** if it represents the parent entity itself. If you add an independent `child_id` PK and non-unique `asset_id` FK, one asset could have **multiple child rows** of the same type, contradicting "one entity in a subtype." If repeating records are truly needed, examine whether that is actually **another 1:N relationship**.

### 10.2. FKs from Other Business Tables

Suppose `asset_events` logs events for **all asset types**:

- With **TPH**, the FK points to `demo_assets_single(asset_id)`.
- With **TPT**, the FK points to `demo_assets_joined(asset_id)`.
- With pure **TPC**, two concrete tables do not provide a single shared FK target. A pair `(asset_kind, asset_id)` in the events table only expresses **application-level polymorphic references**; standard SQL FKs cannot dynamically pick among target tables based on `asset_kind`.

If the system frequently needs relationships like `asset_events`, `asset_permissions`, or `asset_owners` pointing to **Asset in general**, having a parent table is a major design criterion.

### 10.3. Specialized Type Constraints

For example: physical assets must have a non-empty `serial_number`, digital assets must have `file_format`. You can:

- Use **TPH** with `CHECK` conditioned on the discriminator.
- Use **TPT** with `NOT NULL` directly in the child table and constraints keeping child type aligned with parent type.
- Use **TPC** with `NOT NULL` in concrete tables, while maintaining consistency of shared attributes if one entity appears in multiple tables.

Never expect the DBMS to infer EER semantics from **table names** or **column names**. Schemas must declare real constraints, and rules beyond constraint capabilities require design and supplementary mechanisms.

## 11. Adding a New Subtype or Changing an Entity's Type

### 11.1. Adding a `ServiceAsset` Type

Suppose the business adds **service assets** with specialized attributes `service_provider` and `renewal_date`.

| Strategy | Changes Usually Needed |
|---|---|
| **TPH** | Add specialized columns; extend discriminator/`CHECK` and application code handling the new type |
| **TPT** | Add `service_assets` table; update classification rules and parent/child type constraints |
| **TPC** | Add concrete table including shared attributes; update `UNION ALL`/views, queries, and ID mechanisms if any |

If the system frequently adds subtypes, schema impact and migration difficulty become key criteria alongside current read performance.

### 11.2. Converting from Physical to Digital

When an asset changes type while keeping `asset_id`:

- **TPH:** update the discriminator and specialized columns **in the same row**, so the final `CHECK` remains satisfied. Usually physical fields must be set to `NULL` and digital fields populated in the same `UPDATE`.
- **TPT:** coordinate deleting/moving the old subtype row, updating the discriminator, and inserting the new subtype **in one transaction**. With `ON UPDATE RESTRICT` as in the example, updating parent type while the old child remains is blocked; sequence migration steps validly.
- **TPC:** move the row between the two concrete tables while updating any external references pointing to the old table. Without a shared parent table, type changes are usually harder if external relations depend on the ID.

Before implementing, ask: does "changing type" genuinely preserve **the same entity**, or is this **a new entity replacing the old entity**? If business semantics change, SQL mechanics alone cannot decide.

### 11.3. Query Compatibility and Migration

Changing a mapping may force updating `SELECT`, `JOIN`, APIs, or ORM entities. Maintain clear data contracts, test polymorphic queries, review stats/indexes, and deploy controlled migrations. On large tables, table rewrites or index builds can affect locks and processing time.

## 12. Impact on Normalization and Performance

### 12.1. Normalization and Shared Attributes

TPT keeps shared attributes in the parent table, avoiding updating multiple copies when the same entity participates in multiple subtypes. TPC repeats shared attribute structures across tables, though **repeating column definitions across distinct tables** does not inherently violate normalization of each relation; the risk is especially clear when **one entity appears in multiple tables** and shared values are copied.

TPH has many inapplicable columns, yet you cannot declare "TPH is always denormalized" without analyzing functional dependencies, mutual exclusion, and business rules.

### 12.2. Reads, Writes, and Indexes

| Situation | Practical Notes |
|---|---|
| Reading shared info of all assets | TPH/TPT are usually simpler with one shared table; TPC needs combining |
| Reading full info of one subtype | TPH filters discriminator; TPT JOINs; TPC reads one table |
| Inserting a complete asset | TPH is usually one row; TPT needs parent + child rows; TPC one subtype row |
| Changing shared attributes | TPH/TPT write one place per asset; TPC may need coordination if entity spans tables |
| Adding a new subtype | TPH alters main table; TPT adds table and rules; TPC adds table and union logic |
| Indexes | Depend on type filtering, JOIN frequency, individual table sizes, and write loads |

In PostgreSQL, TPH can consider **partial indexes** for single-subtype queries:

```sql
CREATE INDEX idx_assets_physical_name
ON demo_assets_single (asset_name)
WHERE asset_kind = 'PHYSICAL';
```

This partial index can help when frequently searching physical assets by name; that does not mean every query will use it. For instance, TPH already has an index backing `UNIQUE(serial_number)`, so do not create an identical extra index on serial number. Check `EXPLAIN` and write costs before adding extra indexes.

### 12.3. Do Not Pick a Model Out of Fear of JOINs

A `JOIN` does not prove a design is slow; DBMSs have optimizers, indexes, and statistics. Conversely, a very wide table covering many subtypes can become hard to manage and inflate storage cost. Measure query plans, representative data, and read/write loads before committing to trade-offs.

## 13. Two Kinds of "Inheritance" Commonly Confused

### 13.1. Supertype–Subtype Is Not a 1:N FK Parent–Child Relationship

| Example | Nature | Relational Representation |
|---|---|---|
| `Employee → Manager` | Manager **is a kind of** Employee, same identity | Supertype–subtype; typically child PK = parent FK in TPT |
| `Customer → Orders` | Customer **has many** Orders; each Order is a different entity | 1:N relationship; `orders.customer_id` is FK, `order_id` is separate PK |
| `Department → Employees` | A department **has** employees; employees are not subtypes of department | 1:N relationship or another assignment mechanism |
| `Product → ProductImages` | Images are parts/dependent entities of a product, not kinds of product | Ownership/composition, usually 1:N |

Do not map every relationship described as "parent–child" into TPT tables. Ask "**Is the child actually a subtype of the parent?**" to confirm *is-a*.

### 13.2. EER Subtypes Differ from DBMS Table Inheritance Features

PostgreSQL has `INHERITS` and table partitioning; however, physical/DDL inheritance syntax in a DBMS **does not automatically equal** EER supertype–subtype rules. In particular, constraint, FK, PK, or `UNIQUE` inheritance behaves differently and has limitations across those features. Do not use `INHERITS` merely because the conceptual diagram has an inheritance triangle without verifying which invariants the DBMS enforces.

Similarly, ORM "inheritance" maps **program objects** to tables. EER models specify **data semantics**; an ORM can help implement a strategy, yet does not replace verifying real constraints in the database.

## 14. Process for Selecting a Mapping and Verifying Design

To decide for a hierarchy:

1. **Confirm semantics:** write "X is a kind of Y" and verify they truly share **the same identity**.
2. **Determine EER constraints:** total/partial, disjoint/overlap, whether types can change or coexist.
3. **Define global keys:** whether data and other tables need to reference a shared parent type.
4. **List attributes:** which fields are shared, which apply only per type, which are mandatory.
5. **Choose preliminary strategy:** TPH for simple disjoint hierarchies; TPT when specialized subtypes, shared parent table, or overlapping are needed; TPC when concrete types are fairly independent and few relationships target the supertype.
6. **Write invariants to enforce:** PK/FK/UNIQUE/CHECK/NOT NULL; check invariants **not automatically enforced by constraints**, especially total participation in TPT and global IDs in TPC.
7. **Test edge cases:** parent row without child, mismatched child type, two subtypes with same ID, missing required fields, type change, deleting parent, changing keys.
8. **Evaluate practically:** polymorphic queries, indexes, migrations, permissions, history, concurrency, and adding subtypes.

### 14.1. Suggested Decision Tree

```mermaid
flowchart TD
    A["Truly an is-a relationship with shared identity?"] -->|No| Z["Model with FK / composition per business rules"]
    A -->|Yes| B{"Can subtypes overlap?"}
    B -->|Yes| C["Consider parent table + role/child tables (TPT)"]
    B -->|No| D{"Need shared FK to the supertype?"}
    D -->|Yes| E{"Many specialized columns and complex constraints?"}
    E -->|Yes| F["Consider TPT"]
    E -->|Few| G["Consider TPH"]
    D -->|No| H{"Each type independent enough, total hierarchy?"}
    H -->|Yes| I["Can consider TPC or TPH"]
    H -->|No| J["Prefer representing standalone parent: TPH/TPT"]
```

This is a **guideline tool**, not an absolute decision algorithm. A choice is only valid if it preserves business invariants and is tested on real data scenarios.

## 15. Practice Exercise

**Scenario:** A learning platform manages `LearningResource` with `resource_id`, `title`. Currently there are two types: `VideoResource` with mandatory `duration_seconds`, and `DocumentResource` with mandatory `page_count`. Every resource must belong to **exactly one** type. An `enrollments`/`learning_events` table must reference **any resource**; the system will add `InteractiveResource` in the future.

**Tasks:**

1. Identify supertype, subtypes, and classify **total/partial**, **disjoint/overlapping**.
2. Design a single table under **TPH**, listing columns and a `CHECK` ensuring each type has its required fields.
3. Design under **TPT**, stating needed PK/FKs. With ordinary child-to-parent FKs, what is **not yet guaranteed**?
4. Explain why **pure TPC** makes `learning_events(resource_id)` difficult when needing an FK to all resource types.
5. If adding `InteractiveResource`, which approach modifies the shared table structure, and which usually adds a new table?
6. Suppose a resource author can simultaneously be a **Reviewer** and an **Instructor**. Is this the same disjoint constraint as Video/Document?

<details>
<summary>Reference Hints</summary>

1. `LearningResource` is supertype; `VideoResource` and `DocumentResource` are subtypes. Because every resource must have **exactly one** type: **total + disjoint**.
2. TPH has `resource_id PK`, `title NOT NULL`, `resource_kind NOT NULL`, `duration_seconds`, `page_count`. Check constraint form:

   ```sql
   CHECK (
       (resource_kind = 'VIDEO'
        AND duration_seconds IS NOT NULL
        AND duration_seconds > 0
        AND page_count IS NULL)
       OR
       (resource_kind = 'DOCUMENT'
        AND page_count IS NOT NULL
        AND page_count > 0
        AND duration_seconds IS NULL)
   )
   ```

   Also add `CHECK` restricting `resource_kind` and `NOT NULL` on that column. This is an **illustrative constraint fragment**, not a standalone SQL statement.
3. TPT has `learning_resources(resource_id PK, title, resource_kind)`, `video_resources(resource_id PK/FK, duration_seconds NOT NULL)`, and `document_resources(resource_id PK/FK, page_count NOT NULL)`. Child→parent FKs ensure a parent exists; they do not automatically ensure **each parent has exactly one child**. A discriminator and composite FK can prevent wrong types, alongside a mechanism enforcing total participation.
4. TPC has only video/document tables; standard SQL FKs cannot point to "video **or** document" as a single target. A shared ID and separate registry table could be used, though that becomes a hybrid variant adding structure.
5. TPH typically adds specialized columns and alters `CHECK` on the shared table; TPT usually adds an `interactive_resources` table and updates rules; TPC adds a concrete table and updates union queries.
6. **No.** Reviewer and Instructor roles can **overlap**; one person can be stored in multiple role tables with the same ID under TPT if appropriate. Do not force both roles into a disjoint discriminator when the business permits both.

</details>

## 16. Summary

- **Supertype–subtype** is an **is-a** relationship: a subtype entity is also a supertype entity, carrying **the same identity**.
- **TPH** merges everything into **one table** with a discriminator and conditional constraints; simple for general queries, fitting many total-disjoint hierarchies.
- **TPT** uses **parent table + child tables** where the child PK is also an FK to the parent; separates attributes cleanly, supports shared references, and usually fits overlapping better.
- **TPC** uses **a table per concrete type** including shared attributes; convenient for single-type queries, though hard to guarantee global identity/FKs and requires combining when reading all types.
- **Total/partial** and **disjoint/overlapping** are independent business rules; picking tables does not enforce every rule automatically. Inspect PK, FK, UNIQUE, CHECK, NULLability, and cases needing extra mechanisms.
- When deciding, prioritize **correct semantics and data integrity**, then measure JOIN/UNION cost, indexes, schema changes, and operations.

A good relational schema not only stores valid data today, but preserves **entity identity and meaning** as subtypes are added, types change, or new referencing relationships arise.
