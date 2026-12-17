# Business Keys and Technical Identifiers for the Same Entity

> **Chapter:** Keys and Identifiers  
> **Module:** DATABASE_FUNDAMENTALS

In a sales system, customer An has a **customer code** `KH-2026-001` for staff lookups. At the same time, the database may assign that profile a **technical identifier** `customer_id = 101` to link orders. Both values point to **the same customer entity**, yet serve different needs. When the business changes its numbering scheme, existing orders should still stay linked to the same profile.

This is why we distinguish a **business key** from a **surrogate key / technical identifier**. How they are chosen and used affects relational integrity, normalization, SQL queries, concurrent updates, cross-system integration, and data warehousing.

## Learning Objectives

After this lesson, you can:

1. Explain the difference between **entity identity**, a **business key**, and a **technical identifier**.
2. Distinguish **candidate keys**, **primary keys**, **surrogate/alternate keys**, **foreign keys**, and **uniqueness constraints**.
3. Design a table with a **technical key as the primary key** while protecting the uniqueness of the **business code**.
4. State the pros and cons of auto-generated integers and UUIDs when creating technical identifiers.
5. Explain how to preserve links when business codes are edited, multiple systems issue different codes, or an entity is recorded twice.
6. Apply key-selection principles to APIs, transactions, multi-tenant systems, and data warehouses.

## 1. Entity Identity Differs from Naming

An **entity** is an object the system needs to record, such as a customer, product, or order. **Entity identity** answers the question: *Are two records talking about the same object or two different objects?* Meanwhile, an **identifier** is a value or combination of values used to recognize an object according to a defined rule.

A customer may have:

| Data | Example | Role |
|---|---|---|
| Full name | An Nguyễn | Descriptive attribute; can repeat and change |
| Phone number | `0900000001` | Contact info; can change or be reassigned |
| Customer code | `KH-2026-001` | Business code for staff, documents, or partner lookups |
| Technical identifier | `101` | Internal ID of the customer record in the database |
| Partner system ID | `EXT-A-778` | Identifier in a different namespace |

Suppose An's profile has `customer_id = 101` and `customer_code = 'KH-2026-001'`. When Sales changes the code to `KH-HCM-001`, if business rules allow it, it is still the **same customer**. If An changes phone numbers, identity does not change either. Conversely, two people both named "An Nguyễn" are still **two distinct entities**.

**Note:** A technical identifier also only recognizes **a record within the scope of the issuing system**. It does not by itself prove two profiles in two systems are the same person, nor does it automatically prevent one person from having two separate profiles created.

## 2. What Is a Business Key?

A **business key** is an attribute or combination of attributes used by the business to recognize an entity within a **defined scope**. A business key requires a **clear uniqueness rule** if used for unique identification.

Examples:

- Company-managed customer code: `customer_code`.
- Product SKU unique **within a defined catalog**: `sku`.
- Order code, which may be unique across the whole enterprise or only within a branch/year, depending on policy.
- The pair `(tenant_id, customer_code)` when each tenant issues its own customer codes in a multi-tenant system.

A value used by the business **is not automatically a key**. Full names, phone numbers, or emails can repeat, be modified, or be reused. They can only be treated as business keys if identification rules and uniqueness scope are genuinely guaranteed. In real data, an issued customer code can serve as a **business identifier** even if it does not come from a "natural" attribute such as date of birth or email.

### Characteristics to Clarify Before Use

| Question | Why Does It Matter? | Example |
|---|---|---|
| **Unique in what scope?** | The same code can appear in two branches/tenants | `(tenant_id, customer_code)` |
| **Who issues the code?** | Multiple issuers require namespaces or reconciliation | ERP, CRM, partner systems |
| **Can it change?** | Changing a code affects partners and any stored copies | Changing prefix `KH-` after a rebrand |
| **Can it be reused?** | Reassigned codes can make historical data ambiguous | Account code closed and reopened |
| **Can it be unknown at creation time?** | A missing business key needs an issuance workflow | Draft profile awaiting approval |
| **Is it sensitive data?** | Personal ID numbers should not be exposed as keys in URLs/logs | National ID / document numbers |
| **Must old code history be kept?** | Integration and reconciliation need lookups by prior codes | Current/historical code mapping table |

A good business key is usually **contextually understandable, consistent, rarely changed, and backed by a verified uniqueness rule**. Even a well-designed code, however, may need changes when business workflows, source systems, or issuing scopes evolve.

### Are Business Keys and Natural Keys Completely Identical?

These two terms are often used closely together, though they do not always mean the exact same thing:

- **Natural key:** a value inherently present from domain characteristics, such as an official identifier if it is truly unique and stable within the applicable scope.
- **Business key:** a value recognized by the business for identification, which may be a code **issued by the enterprise itself** under a rule.
- **Surrogate key:** an identifier created by the system primarily to identify a record; its value carries no business meaning.

For example, `KH-2026-001` issued by the business is a **business key**; depending on terminology, it might not strictly be called a "natural key." The value `101` auto-generated by the DBMS as the primary key is a **surrogate key**. Both codes can coexist and remain valid under different constraints.

## 3. Technical Identifiers and Surrogate Keys

A **technical identifier** is a code serving software operations, storage, or data linking. When a code is generated to identify a row while **carrying no business content**, it is commonly used as a **surrogate key**.

Example:

```text
customer_id   = 101
customer_code = KH-2026-001
full_name     = An Nguyễn
```

Here:

- `customer_id` is an internal value used to join tables and manage relationships.
- `customer_code` is the code business users look up or print on documents.
- `full_name` is purely a descriptive attribute and does not qualify as a key.

**A technical key does not replace business uniqueness rules.** If you only create primary key `customer_id` without constraining `customer_code`, the DBMS can still accept two distinct customer rows carrying the same `KH-2026-001`. Proper design when the code must be unique protects **both conditions**.

### Common Ways to Issue Technical Identifiers

| Issuance Method | Advantages | Trade-offs |
|---|---|---|
| **Auto-generated integer (identity/sequence)** | Compact, easy to store, join, and index | Requires a suitable allocation mechanism if multiple nodes insert concurrently; may expose relative order or scale if made public |
| **Random UUID (commonly UUIDv4)** | Can be generated in many places with very low collision risk; harder to guess than sequential IDs | Longer than integers, higher index/storage cost in many setups; requires a standard generator |
| **Time-ordered UUID (e.g., UUIDv7)** | Can improve storage locality when inserted sequentially, depending on DBMS and generator | Encodes timestamp information; ordering and uniqueness behavior depend on implementation; not a security mechanism |
| **ID issued by an identifier service** | Can coordinate identifiers across multiple components | Must evaluate availability, latency, and operational governance of the ID service |

Do not infer from `customer_id = 101` that this is the 101st customer, or that every smaller number ever existed. **Sequences/identities can have gaps** due to failed transactions, rollbacks, caching, or other allocation behavior. A technical key is also **neither a secret nor proof of authorization**: even with hard-to-guess UUIDs, an API must still check whether the caller is authorized to access that record.

### Data Types and Uniqueness Scope

- `BIGINT` fits many systems with a reliable internal number-allocation mechanism.
- `UUID` fits when distributed identifier generation or specific integration requirements apply.
- In a multi-tenant system, `customer_id` can be unique **system-wide**, while `customer_code` is unique **only within a tenant**.

Key type selection affects foreign key size, indexes, and API payloads. Weigh identification scope, write throughput, portability, and DBMS characteristics rather than assuming one type is universally best.

## 4. One Entity with Two Identifiers: A Concrete Relational Model

Suppose a system has two tables `customers` and `orders`. Users enter **customer codes**, yet the relationship from orders to customers is maintained via a **technical key**.

```mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : "places"
    CUSTOMER {
        bigint customer_id PK
        string customer_code UK
        string full_name
    }
    ORDER {
        bigint order_id PK
        bigint customer_id FK
        numeric total_vnd
    }
```

DDL example using **PostgreSQL** syntax:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code VARCHAR(32) NOT NULL,
    full_name VARCHAR(150) NOT NULL,

    CONSTRAINT ck_customer_code_nonblank
        CHECK (LENGTH(BTRIM(customer_code)) > 0),
    CONSTRAINT uq_customer_code UNIQUE (customer_code)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    total_vnd NUMERIC(18,0) NOT NULL CHECK (total_vnd >= 0)
);
```

The schema illustrates three independent rules:

1. **Every profile has a unique technical identifier** via `PRIMARY KEY(customer_id)`.
2. **Every customer code can only be issued to one profile within this table's scope** via `UNIQUE(customer_code)` and `NOT NULL`.
3. **Every order must reference an existing customer** via `FOREIGN KEY(orders.customer_id)`.

Checking for non-blank codes only catches **empty strings or standard whitespace** per `BTRIM` behavior. If business rules require case-insensitive codes, whitespace stripping, or Unicode normalization, define and apply **a consistent normalization policy** before checking uniqueness. Under default settings, `UNIQUE(customer_code)` does not treat differently formatted representations as the same business code.

### 4.1. Writing Data and Receiving the Technical ID

```sql
INSERT INTO customers (customer_code, full_name)
VALUES
    ('KH-2026-001', 'An Nguyễn'),
    ('KH-2026-002', 'Bình Trần')
RETURNING customer_id, customer_code;
```

The DBMS generates `customer_id`. You do not need to—and **should not**—rely on assuming the two IDs are `1` and `2`; the returned values are the reliable source for subsequent steps.

Suppose we want to create an order for business code `KH-2026-001`:

```sql
INSERT INTO orders (customer_id, total_vnd)
SELECT customer_id, 125000
FROM customers
WHERE customer_code = 'KH-2026-001'
RETURNING order_id, customer_id, total_vnd;
```

From the business perspective, the order is created for **the customer code the user knows**. From the database perspective, `orders.customer_id` stores the **technical foreign key**. Since `customer_code` is unique, the lookup matches at most one customer. The application must still handle the **not found** case (the insert above creates 0 rows).

### 4.2. Querying to Display Both Identifiers

```sql
SELECT
    o.order_id,
    c.customer_id,
    c.customer_code,
    c.full_name,
    o.total_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE c.customer_code = 'KH-2026-001';
```

When rendering documents, `customer_code` can be shown because it is meaningful to staff. For relationships and internal queries, `customer_id` serves as the reference identifier. Both point to **the same `customers` row**.

### 4.3. When the Business Code Changes

Suppose business policy allows changing the customer code from `KH-2026-001` to `KH-HCM-001`:

```sql
UPDATE customers
SET customer_code = 'KH-HCM-001'
WHERE customer_code = 'KH-2026-001'
RETURNING customer_id, customer_code;
```

After the change:

- `customers.customer_code` is different.
- `customers.customer_id` is **unchanged**.
- `orders.customer_id` **needs no update** because the foreign key still points to the same profile.
- Queries, reports, or external systems **searching by the old code** must be updated or supported via a historical code mapping process.

Code changes may need to record **history, actor, reason, and effective timestamp**. Do not change codes arbitrarily if they are printed on legal documents or serve as contracted link keys with partners.

### 4.4. A Technical Key Does Not Prevent Duplicate Business Entities

Suppose two departments create profiles for the same person with two different codes:

| customer_id | customer_code | full_name |
|---:|---|---|
| 101 | KH-2026-001 | An Nguyễn |
| 205 | KH-2026-088 | An Nguyễn |

The two rows **violate neither** `PRIMARY KEY` nor `UNIQUE(customer_code)` because both the technical ID and the business code differ. Are they the same person? **You cannot conclude that from full name alone.** You need identity verification processes, trusted data sources, and duplicate-profile handling under business rules.

Distinguish three things:

- **Uniqueness of technical key:** no two rows share `customer_id`.
- **Uniqueness of business code:** no two rows share `customer_code` within the declared scope.
- **No duplicate real-world entities:** requires recognition and data reconciliation rules beyond those two constraints.

## 5. Primary Key, Candidate Key, Surrogate/Alternate Key, and Foreign Key

These terms describe **roles in the relational model**, whereas "business" and "technical" describe the **origin/meaning of the identifier**.

| Term | Meaning | Example in `customers` |
|---|---|---|
| **Superkey** | An attribute set able to distinguish each row; may contain redundant attributes | `(customer_id, full_name)` |
| **Candidate key** | A **minimal** superkey; dropping any attribute loses unique identification | `customer_id`; `customer_code` per rules |
| **Primary key** | The candidate key chosen as the main identifier of the table | `customer_id` |
| **Surrogate key** | A key issued for technical purposes, carrying no business semantics | Auto-generated `customer_id` |
| **Business key** | A value used by the business as an identifier within an agreed scope | `customer_code` |
| **Alternate key (remaining candidate key)** | A candidate key not chosen as the primary key; usually protected with `UNIQUE` | `customer_code` |
| **Foreign key** | An attribute or combination of attributes referencing an eligible key in another table (or the same table) | `orders.customer_id` |

To avoid confusion between two similar Vietnamese translations: a **surrogate key** is a system-generated replacement key, whereas an **alternate key** is a **candidate key other than the primary key**. Both can be rendered with similar phrases in Vietnamese; explicitly state the English terms when discussing design.

A business key **can** be chosen as the primary key if it is stable, compact, and meets requirements. There is no rule saying primary keys must be auto-generated integers. Nor is there a rule saying creating a technical key lets you drop `UNIQUE` from the business key.

### NULL and Uniqueness Constraints

In PostgreSQL, `PRIMARY KEY` includes **`NOT NULL`**. A regular `UNIQUE` constraint **allows multiple rows with `NULL`** in a nullable column, because NULL values are not considered equal for this check by default.

If a business code **must exist and be unique**, declare **`NOT NULL` and `UNIQUE`**; do not merely write `UNIQUE` and assume every row has a code. If the code is only issued after approval, you may need a **draft profile status**, an issuance workflow, or a conditional uniqueness policy; do not arbitrarily use `'UNKNOWN'` or `0` as a placeholder code for all profiles.

### Composite Keys Can Also Be Business Keys

For instance, a product line inside an order can be identified in the business domain by **(order code, line sequence number)**. Those two attributes form a composite key within the defined scope.

```text
(order_code = DH001, line_no = 1)
(order_code = DH001, line_no = 2)
(order_code = DH002, line_no = 1)
```

`line_no = 1` alone is not unique across the entire system. If an auto-generated `order_line_id` is used as the primary key, you can still add `UNIQUE(order_id, line_no)` to enforce "a sequence number appears only once per order."

## 6. Uniqueness Scope: System-Wide, Tenant, or Source?

Code `C001` may be unique in **Company A** while also existing in **Company B**. If a **multi-tenant** system stores both companies, table-wide `UNIQUE(customer_code)` can be **too restrictive**; instead, the business requires `UNIQUE(tenant_id, customer_code)`.

A schema example **independent** of the tables in section 4:

```sql
CREATE TABLE tenant_customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_code VARCHAR(32) NOT NULL,
    full_name VARCHAR(150) NOT NULL,

    CONSTRAINT uq_tenant_customer_code
        UNIQUE (tenant_id, customer_code),
    CONSTRAINT uq_tenant_customer_id
        UNIQUE (tenant_id, customer_id)
);

CREATE TABLE tenant_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_order_same_tenant_customer
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES tenant_customers (tenant_id, customer_id)
);
```

Here:

- `customer_id` is a technical identifier **unique across the whole table**.
- `(tenant_id, customer_code)` is the business key **within each tenant**.
- The composite foreign key `(tenant_id, customer_id)` prevents an order in tenant A from mistakenly referencing a customer in tenant B.
- The `UNIQUE(tenant_id, customer_id)` constraint serves as the composite reference target; even though `customer_id` is already the table-wide primary key, the DBMS still requires the referenced column set to be declared unique per PostgreSQL's foreign key rules.

In a real system, `tenant_id` should also reference a tenants table, alongside **tenant-level authorization and data isolation**. Correct foreign keys do not by themselves establish tenant security.

If multiple external sources share codes like `C001`, another representation can be **(source_system, external_customer_code)**. Do not import codes from source A and source B into the same field and assume they identify the same entity.

## 7. Why Do Foreign Keys Usually Reference Technical Keys?

When the relational model uses `customer_id` as the primary key, related tables usually reference `customer_id` instead of copying the business code:

```mermaid
flowchart LR
    CODE["Business code: KH-2026-001"] --> C["Customer profile\ncustomer_id = 101"]
    ORDER["Order\ncustomer_id = 101"] --> C
    C -->|Code updated per policy| NEW["New code: KH-HCM-001"]
```

Benefits:

- Changing business names or codes **does not force updating every foreign key**.
- `BIGINT` foreign keys are typically smaller than long code strings, which can reduce storage/index cost in many deployments.
- Separates external business contracts from internal reference structures.
- Allows multiple source systems with different codes to be **mapped** to the same profile once verified.

However, referencing by business key is **not inherently wrong**. In stable lookup tables like country codes or unit types, short, tightly governed business keys can be suitable as primary/foreign keys. The choice depends on code stability, query characteristics, and change cost.

### Avoid Duplicating Business Codes Unnecessarily

If `orders` contains both `customer_id` and `customer_code` and both fields must always refer to the same customer, the system needs a mechanism to keep them consistent. This is a form of **redundancy** that can cause update anomalies.

- To display the current code, you can **JOIN** to `customers`.
- If a document must preserve the **customer code as of the time of issue**, you can store a separate `customer_code_at_issue` with **historical snapshot** semantics, not to be confused with the current code.
- If a copy of the business code is stored to speed up queries, that is **intentional denormalization** and requires a synchronization and testing plan.

## 8. Code Changes, Profile Merges, and Keeping Identifier History

### 8.1. Changing a Business Code

When a customer's code changes due to a new policy, clarify:

1. How long must the old code remain searchable?
2. Can the old code be reused for another customer?
3. How will APIs and partners holding the old code learn about the new code?
4. Must historical documents show the code **at issuance** or the **current** code?
5. Who is authorized to change the code, is an audit trail kept, and are duplicates checked before changing?

A simple history model might store a `customer_code_history` table containing `customer_id`, `old_code`, `new_code`, `changed_at`, and `reason`. In more complex systems, codes may have **validity intervals** and temporal non-overlap constraints. Explicitly decide whether an old code can be reused or is permanently retired.

### 8.2. Merging Two Duplicate Profiles Differs from Renaming a Code

Suppose Support verifies that two technical profiles `101` and `205` actually belong to the same customer. A **merge** may require:

- Selecting the surviving primary profile according to business rules.
- Verifying which orders, addresses, consents, and transaction histories are transferred.
- Updating related references consistently inside a transaction or controlled data-migration workflow.
- Storing a mapping from the old identifier to the active identifier and notifying external systems.
- Avoiding accidental deletion of data required by law, contracts, or business rules.

**Technical keys help distinguish profiles; they do not decide which profile is right or eligible to merge.** Merging two profiles can alter the meaning of historical data, so it typically requires separate business reconciliation and auditing.

### 8.3. When One Entity Splits into Multiple Entities

The reverse can also happen: an organizational customer originally had one profile, then needs to split into two legal entities. You cannot simply rename the code on one row and call it done. You must define **two new entities**, allocate transactions, and maintain change provenance. This is a **business model** change, not merely an ID-generation issue.

## 9. Keys and Concurrency: Is Check-Before-Insert Enough?

Suppose two concurrent requests try to create a customer with code `KH-2026-003`:

1. Request A runs `SELECT` and sees no such code.
2. Request B also runs `SELECT` and sees no such code.
3. Both attempt `INSERT`.

If duplicate checks live only in application code, **both requests can think the code is available**. A `UNIQUE(customer_code)` constraint in the DBMS is the safeguard that prevents two rows from committing the same code under the declared policy.

PostgreSQL example:

```sql
INSERT INTO customers (customer_code, full_name)
VALUES ('KH-2026-003', 'Cường Lê')
ON CONFLICT ON CONSTRAINT uq_customer_code
DO NOTHING
RETURNING customer_id;
```

If the insert succeeds, the statement returns the newly created technical ID. If it hits the unique constraint, `DO NOTHING` skips insertion and `RETURNING` returns no rows. The application must handle **both outcomes**; never treat silence from a conflict as a newly created customer.

In a system requiring **create-or-get**, you can design an idempotent workflow and look up the existing record under appropriate conditions. However, **a matching business code does not guarantee the new request payload matches the existing profile**. Do not blindly use `ON CONFLICT DO UPDATE` to overwrite customer info without checking permissions and update rules.

**Transactions and concurrency** must still be addressed: for instance, creating an order and recording payment need clear transaction boundaries. Keys, `UNIQUE`, and `FOREIGN KEY` protect declared invariants, but do not replace overall business logic.

## 10. Identifiers in APIs, Logs, and Multi-System Integration

### Which Code Should Appear Externally?

An API might use a business code:

```http
GET /customers/by-code/KH-2026-001
```

or use a technical identifier such as a UUID/number:

```http
GET /customers/101
```

The choice depends on the API contract:

- Using business codes is convenient for reconciling with documents and user workflows, but requires a strategy for **code changes**.
- Using technical identifiers keeps routes stable when business codes change, yet **can couple external systems to internal implementation details**. Once published via an API, that ID is no longer purely internal.
- Regardless of which code is used, the server must still **check access permissions**; do not rely on hard-to-guess IDs for data security.
- Avoid exposing or logging codes containing sensitive identifying information unnecessarily.

### Mapping Identifiers Across Two Systems

Suppose CRM has `crm_customer_id = 'CRM-778'`, Sales has `customer_id = 101`, and a partner has `partner_ref = 'P-55'`. These codes belong to **three different namespaces**. Only after verifying they represent the same customer do we establish a mapping:

| Issuing System | Source Identifier | Reconciled Internal ID |
|---|---|---|
| CRM | `CRM-778` | `101` |
| Partner | `P-55` | `101` |
| Sales | `101` | `101` |

A mapping table can use `(source_system, source_customer_id)` as the **business key within the integration scope**, and `customer_id` as a foreign key to the canonical profile. Store source, version/validity, and verification status if mappings can change.

**Do not equate two records just because their codes match** when they come from different sources. For example, `C001` in CRM A and `C001` in CRM B are not necessarily the same customer.

## 11. Keys in Data Warehouses and Analytics

In a **data warehouse**, we typically distinguish:

- **Source business key:** the code used by the operational system, possibly qualified with `source_system` and `tenant_id`.
- **Source technical key:** the internal ID used in the transactional system; not necessarily unique across multiple sources.
- **Dimension surrogate key:** an ID issued by the data warehouse to link **fact tables** to the right dimension row.

For example, a customer dimension table might have:

| customer_dim_key | source_system | customer_business_code | customer_name | valid_from | valid_to |
|---:|---|---|---|---|---|
| 5001 | CRM | KH-2026-001 | An Nguyễn | 2026-01-01 | 2026-06-30 |
| 5002 | CRM | KH-2026-001 | An Nguyễn (mới) | 2026-07-01 | active |

In an **SCD Type 2 historical tracking** design, `customer_dim_key` can identify **one version of a dimension row**, rather than the customer entity across all time. Two rows share the same business key with different validity intervals. Depending on goals, the warehouse may also need a **stable entity identifier** to link all versions of the same customer.

Consequently, you cannot assume "one business key must correspond to exactly one surrogate key in every model at all times." Mappings depend on **scope, source, and record semantics**. Analytical designs must clarify which key to use when reporting current state versus reconstructing history.

## 12. Decision Process for Business Keys and Technical Identifiers

When designing a new table, proceed step-by-step:

1. **Define the entity:** what does one row correspond to? A customer, a contract, or a contract renewal?
2. **State business identification rules:** which fields are truly unique, in what scope and time range? Can they change or be reused?
3. **Choose the primary key:** use the business key directly when appropriate, or create a stable technical key with `BIGINT`/`UUID`.
4. **Preserve business constraints:** if using a technical key as `PRIMARY KEY`, still add `UNIQUE`/`NOT NULL`/`CHECK` as required on business fields.
5. **Design references:** choose foreign keys reflecting the right entity and preventing cross-scope links, especially in multi-tenant systems.
6. **Specify the code lifecycle:** who issues it, duplicate checks, changes, retirement, historical mapping, merges, and splits.
7. **Define the API contract:** which codes may be exposed publicly, how code changes are handled, and authorization.
8. **Test hard cases:** concurrent creation, duplicate codes, missing codes, code changes, imports from two sources, and duplicate people with different codes.

### Common Decisions

| Scenario | Reasonable Option | What Must Be Verified |
|---|---|---|
| Customer has a mutable business code | `customer_id` as PK, `customer_code` UNIQUE | How are old codes handled and stored in history? |
| Code catalog rarely changes and is strictly standardized | Can use business code as PK | Is the code truly stable and never reassigned? |
| Orders issue display codes per branch/year | Technical PK, scoped UNIQUE per business rule | Can codes collide across branches or years? |
| Multi-tenant system | Technical PK and UNIQUE `(tenant_id, code)` | Do FKs enforce the right tenant? |
| Events created on multiple devices before sync | Appropriate distributed identifier | Are there collisions, duplicate events, or idempotency needs? |
| Data warehouse storing customer version history | Surrogate key per **version** of the dimension row | Is a stable entity key needed, and what is the source namespace? |

There is no absolute rule that "every table must have an auto-generated `id` key" or "a business key must always be the primary key." What matters is **accurately identifying the entity and preserving business invariants**, while supporting queries, changes, and operations.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Once there is an auto-generated `id`, business codes don't need UNIQUE." | A technical PK prevents duplicate `id`s, **not two rows sharing the same business code**. |
| "A business key is always a natural key." | A company-issued code can be a business key even if it is not an inherent natural attribute of the object. |
| "A code existing in the data means it is unique." | Scope and constraints must be defined; sample data does not prove all cases. |
| "Email or phone number is automatically a customer key." | They can change, collide, be reused, or remain unverified. |
| "Two people with the same name are the same customer." | Name alone is insufficient evidence to merge entities. |
| "Changing a customer code requires changing every foreign key." | If FKs reference a stable technical key, order links typically do not need changing. |
| "UUID is secure and never collides." | Properly generated UUIDs reduce collision risk; uniqueness constraints and permission checks are still needed. |
| "Sequential auto-increment numbers indicate transaction commit order." | Sequences can have gaps and allocation order does not guarantee commit order. |
| "Code `C001` from two sources must be the same customer." | Source namespaces and reconciliation workflows are required. |
| "Creating a surrogate key automatically solves duplicate person profiles." | Surrogate keys identify **data rows**; identifying the same real-world entity requires business rules. |
| "A data warehouse surrogate key always represents one entity." | In historical models, it can represent **one version of a dimension row**. |

## 14. Self-Check Exercises

**Question 1.** A profile has `customer_id = 101`, `customer_code = 'KH-001'`. State the roles of both fields. If the company changes `customer_code`, must orders linked via `customer_id` be updated?

**Question 2.** The `customers` table has `customer_id` as PK but lacks `UNIQUE(customer_code)`. What can still happen?

**Question 3.** A staff member proposes using `full_name` as the primary key because "everyone has a name." Give two reasons why this is unsuitable.

**Question 4.** In a multi-tenant system, two tenants both have customer code `C001`. What uniqueness constraint should be used if codes only need to be unique within each tenant?

**Question 5.** Why might an auto-increment ID in PostgreSQL skip `103`, and why does that not mean the database lost a customer?

**Question 6.** Two customer profiles have different `customer_id` and different `customer_code`, yet the same full name. Should they be merged automatically?

**Question 7.** An order must preserve the customer code printed on the document at issuance time. When the customer's current code changes, how should the two data fields be distinguished?

**Question 8.** Two services concurrently create a customer with the same business code. Why is checking with `SELECT` before `INSERT` in the application insufficient to prevent duplicates?

**Question 9.** In a data warehouse using SCD Type 2, why can one customer have two different `customer_dim_key` values?

**Question 10.** Can a business key be a combination of multiple columns? Give a meaningful example.

### Suggested Answers

1. `customer_id` is the **technical identifier/PK**; `customer_code` is the **business code**. If FKs store unchanged `customer_id`, orders still reference the right customer; old codes must still be handled in integrations/lookups.
2. Two rows can have **different `customer_id`s yet the same `customer_code`**; the PK does not enforce uniqueness of the business code.
3. **Names can repeat**, **can change**, and may be formatted differently across systems/languages.
4. `UNIQUE(tenant_id, customer_code)`, combined with `NOT NULL` per rules and proper tenant reference/authorization controls.
5. **Sequences allocate numbers independently of rollbacks** and can leave gaps; never infer lost data solely from missing numbers.
6. **No.** Identity verification and merge rules are required; matching names are not enough to conclude they are the same person.
7. Store `customer_id` for a stable link; if documents must keep history, store the code at issuance with a clear name/meaning such as `customer_code_at_issue`.
8. Both requests may see "does not exist yet" before inserting. `UNIQUE` in the DBMS protects the invariant under concurrent writes; the application handles conflicts.
9. Each dimension key can point to **one historical version** of the customer with its own validity interval.
10. **Yes.** For example `(tenant_id, customer_code)` or `(order_id, line_no)` when uniqueness holds only within a specific scope.

## Takeaways

- **One entity can have both a business key and a technical identifier**: both point to the object, yet have distinct roles, scopes, and lifecycles.
- **A technical primary key does not automatically guarantee business uniqueness**; supplement it with `UNIQUE`, `NOT NULL`, and appropriate constraints.
- A business key must have a **clear uniqueness scope and rules for issuance, modification, reuse, and reconciliation**; a technical key should stay stable when business attributes change.
- **Foreign keys** preserve links; in multi-tenant or multi-source systems, preserve the proper **namespace** of identifiers.
- An identifier only distinguishes **records within its issuing scope**, and does not prove two records share the same real-world identity.
- Choosing the right keys enables clean normalization, safe SQL, concurrency handling, API integration, and verifiable data warehouse design.
