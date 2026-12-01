# Conflict Identification Keys and the Role of UNIQUE

In a system that performs data ingestion and synchronization, the same customer, product, or order may be sent to the database multiple times. The first time, we want to **INSERT**. Subsequent times, if the record already exists, we may want to **UPDATE**, leave it unchanged, or raise an error. That pattern is commonly called **upsert** (*update or insert*); SQL also provides the **MERGE** statement to express multiple processing branches when matching source with target.

Yet before asking "INSERT or UPDATE?", we must answer a more fundamental question:

> **Which key determines that two rows represent the same entity and genuinely conflict?**

If you pick the wrong key, an update request can create duplicate records, update the wrong person, or be rejected even though the data looks valid. If you only check whether a record exists via SELECT before INSERTing, two concurrently running processes can still trigger a race condition. In SQL database management systems, **PRIMARY KEY**, **UNIQUE constraints**, and **unique indexes** are the foundational mechanisms to define and enforce uniqueness.

This lesson belongs to the **Upsert and MERGE** chapter of the **Database SQL** module. The focus is on choosing the right **conflict identification key**, understanding the role of **UNIQUE**, and using **ON CONFLICT** in PostgreSQL. Primary examples use **PostgreSQL 15 or later**, with standalone temporary tables, while comparing against **MySQL**, **SQLite**, **SQL Server**, and **Oracle**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **surrogate primary key**, **business key**, **composite key**, and **conflict target**.
2. Explain why **PRIMARY KEY** or **UNIQUE** must enforce the conflict condition rather than relying only on a pre-check SELECT.
3. Write **INSERT ... ON CONFLICT (columns) DO UPDATE/DO NOTHING** accurately using PostgreSQL unique keys.
4. Use **ON CONFLICT ON CONSTRAINT constraint_name** when you want to explicitly name the constraint used.
5. Understand the differences among **UNIQUE(col)**, **UNIQUE(col1, col2)**, and **UNIQUE NULLS NOT DISTINCT**.
6. Work with **expression unique indexes** and **partial unique indexes**, including index inference syntax in ON CONFLICT.
7. Recognize tables with **multiple UNIQUEs**: a conflict on one key might not be handled by the chosen conflict target.
8. Detect **two rows with the same key within a source batch** before upserting.
9. Distinguish the **ON condition of MERGE** from the **UNIQUE** mechanism enforcing uniqueness on the target table.
10. Choose patterns suitable for concurrency, NULL values, soft-delete scenarios, and different SQL dialects.

## 2. What Does "Conflict" Mean in Data?

For example, a customer management system stores two types of identifiers:

- **customer_id**: database-generated ID used for internal joins.
- **external_customer_code**: code sent by a partner system during synchronization.

When the partner resends code **C-001**, the system may need to update the existing customer C-001 rather than creating a new row simply because the incoming payload lacks the internal customer_id.

However, if the application serves multiple companies (*tenants*), two companies can completely legitimately share the same code **C-001**:

~~~text
tenant_id    external_customer_code    Customer
---------    ----------------------    ----------
1            C-001                     An
2            C-001                     Chi
~~~

Therefore, **external_customer_code alone is insufficient to identify an entity system-wide**. The proper business key in this example is:

~~~text
(tenant_id, external_customer_code)
~~~

These concepts must be distinguished:

| Concept | Role | Example |
| --- | --- | --- |
| **Primary key** | Unique, non-NULL identifier of a row in a table | customer_id |
| **Business key** | Set of attributes identifying "the same entity" by business rules | (tenant_id, external_customer_code) |
| **Unique constraint** | Forbids value combinations violating the uniqueness rule | UNIQUE (tenant_id, external_customer_code) |
| **Unique index** | Unique index structure; can express specialized expressions/conditions | UNIQUE (LOWER(email)) |
| **Conflict target** | Key or constraint specified for an ON CONFLICT operation | ON CONFLICT (tenant_id, external_customer_code) |
| **MERGE ON** | Join condition between source and target to decide MATCHED/NOT MATCHED | t.tenant_id = s.tenant_id AND t.code = s.code |

A **business key** is a decision about data meaning. **UNIQUE** is how you force the database to protect that decision. A **conflict target** is how a specific upsert statement declares which uniqueness rule it intends to resolve conflicts against.

## 3. PostgreSQL Hands-On Data

Create a temporary customer table **demo_customer_registry** containing both a surrogate primary key and two UNIQUE constraints.

~~~sql
CREATE TEMP TABLE demo_customer_registry (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    external_customer_code TEXT NOT NULL,
    display_name TEXT NOT NULL,
    contact_email TEXT,
    modified_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    CONSTRAINT uq_demo_customer_tenant_external
        UNIQUE (tenant_id, external_customer_code),
    CONSTRAINT uq_demo_customer_tenant_email
        UNIQUE (tenant_id, contact_email),

    CONSTRAINT ck_demo_customer_code_not_blank
        CHECK (BTRIM(external_customer_code) <> ''),
    CONSTRAINT ck_demo_customer_name_not_blank
        CHECK (BTRIM(display_name) <> '')
);

INSERT INTO demo_customer_registry
    (tenant_id, external_customer_code, display_name, contact_email)
VALUES
    (1, 'C-001', 'An',   'an@example.test'),
    (1, 'C-002', 'Binh', NULL),
    (2, 'C-001', 'Chi',  'chi@example.test');
~~~

Verify:

~~~sql
SELECT
    customer_id,
    tenant_id,
    external_customer_code,
    display_name,
    contact_email
FROM demo_customer_registry
ORDER BY tenant_id, external_customer_code;
~~~

Initial rows:

| tenant_id | external_customer_code | display_name | contact_email |
| ---: | --- | --- | --- |
| 1 | C-001 | An | an@example.test |
| 1 | C-002 | Binh | NULL |
| 2 | C-001 | Chi | chi@example.test |

**Both C-001 rows across the two different tenants are valid** because uniqueness is defined on the **pair (tenant_id, external_customer_code)**, not globally on external_customer_code.

> TEMP tables exist only within the current PostgreSQL session. The illustrative INSERT/UPDATE examples below are typically wrapped in **BEGIN ... ROLLBACK** so they do not alter the lesson's baseline data. Run each example after creating the table and sample rows above; examples marked "intentionally fails" should not be mixed into production workflows.

## 4. Are PRIMARY KEY and UNIQUE the Same?

**PRIMARY KEY** ensures every row has a **unique and non-NULL** identifier. PostgreSQL permits only one PRIMARY KEY declaration per table, though a primary key can span multiple columns.

**UNIQUE** ensures values or combinations of values do not duplicate under the constraint's rules. A table can have **multiple UNIQUE constraints**. In PostgreSQL, standard UNIQUE constraints handle NULL differently from PRIMARY KEY; see section 10 for details.

Comparison:

| Property | PRIMARY KEY | UNIQUE |
| --- | --- | --- |
| Uniqueness | Yes | Yes |
| Allows NULL | **No** | Possibly, depending on columns and NULL mode |
| Declarations per table | One PRIMARY KEY | Multiple UNIQUEs possible |
| Can be multi-column | Yes | Yes |
| Backed by an index in PostgreSQL | Yes, unique B-tree | Yes, unique B-tree for constraints |
| Usable as conflict mechanism for ON CONFLICT | Yes | Yes, if eligible as an arbiter |
| Always the key partners use for sync? | No | No; depends on business model |

In the example table, **customer_id** lets internal tables reference customers. However, partner files only know **tenant_id and external_customer_code**. Upserting on **customer_id** cannot answer "does this partner customer already exist?" when the source does not have the internal customer_id.

**Having a PRIMARY KEY does not mean you should use PRIMARY KEY as the conflict target for every ingestion flow.** Choose the key representing the **entity's identity in the data stream being processed**.

## 5. ON CONFLICT Syntax for Selecting the Conflict Key

In PostgreSQL, the basic upsert pattern is:

~~~sql
INSERT INTO target_table (key_col, value_col)
VALUES (...)
ON CONFLICT (key_col) DO UPDATE
SET value_col = EXCLUDED.value_col;
~~~

This is a **syntax template**, not a directly runnable query because target_table and values are abbreviated.

Two parts to understand:

1. **ON CONFLICT (key_col)**: locates a **matching unique index/constraint** for the listed key to detect conflicts. PostgreSQL calls the selected index/constraint an **arbiter**.
2. **DO UPDATE ...**: when an input row hits a conflict on the arbiter, update the existing row instead of throwing a duplicate key error.

For the demo table, the right key is two columns:

~~~sql
BEGIN;

INSERT INTO demo_customer_registry
    (tenant_id, external_customer_code, display_name, contact_email)
VALUES
    (1, 'C-001', 'An Nguyen', 'an@example.test')
ON CONFLICT (tenant_id, external_customer_code)
DO UPDATE
SET
    display_name = EXCLUDED.display_name,
    contact_email = EXCLUDED.contact_email,
    modified_at = clock_timestamp()
RETURNING
    customer_id,
    tenant_id,
    external_customer_code,
    display_name,
    contact_email;

ROLLBACK;
~~~

Because row **(1, 'C-001')** already exists, PostgreSQL uses the conflict on that pair's unique constraint to perform an **UPDATE**. **The existing customer's customer_id is preserved**, without creating a new customer.

**EXCLUDED.display_name** and **EXCLUDED.contact_email** are values from the row **proposed for INSERT**, not from a schema table named EXCLUDED.

**ROLLBACK** at the end discards the practice change. Replacing it with COMMIT will persist the updated name in the temporary table session.

### 5.1. No Conflict Triggers INSERT

~~~sql
BEGIN;

INSERT INTO demo_customer_registry
    (tenant_id, external_customer_code, display_name, contact_email)
VALUES
    (2, 'C-002', 'Dung', 'dung@example.test')
ON CONFLICT (tenant_id, external_customer_code)
DO UPDATE
SET display_name = EXCLUDED.display_name
RETURNING tenant_id, external_customer_code, display_name;

ROLLBACK;
~~~

Although tenant 1 already has C-002, **tenant 2 does not have C-002 yet**, so the statement performs an **INSERT**. This demonstrates why the conflict target must include **all columns of the composite key**.

### 5.2. Picking the Wrong Key Can Cause Errors

If you write:

~~~sql
-- Intentionally wrong on the demo table:
INSERT INTO demo_customer_registry
    (tenant_id, external_customer_code, display_name)
VALUES (1, 'C-001', 'An new')
ON CONFLICT (external_customer_code) DO UPDATE
SET display_name = EXCLUDED.display_name;
~~~

the query **cannot infer a unique arbiter solely on external_customer_code**, because the table only declares UNIQUE **(tenant_id, external_customer_code)**. PostgreSQL typically reports:

~~~text
there is no unique or exclusion constraint matching
the ON CONFLICT specification
~~~

The usual SQLSTATE code is **42P10**. The database **does not** magically assume external_customer_code is unique by itself just from a multi-column UNIQUE.

Another bug can occur if you choose the wrong business key, such as upserting on a mutable email instead of a stable customer code. In that case, the SQL statement may succeed while updating a **different entity** than the system intended.

## 6. Composite Keys: UNIQUE(a, b) Does Not Mean UNIQUE(a) and UNIQUE(b)

A two-column composite key:

~~~sql
CONSTRAINT uq_demo_customer_tenant_external
    UNIQUE (tenant_id, external_customer_code)
~~~

Means **no two rows may share both tenant_id and external_customer_code** (subject to the constraint's NULL rules).

It **does not require**:

- Every tenant_id to be distinct.
- Every external_customer_code to be globally distinct across the system.

Valid examples:

~~~text
(tenant_id, external_customer_code)
(1, C-001)
(1, C-002)
(2, C-001)
(2, C-002)
~~~

Invalid example:

~~~text
(1, C-001)
(1, C-001)  ← duplicates the entire key pair
~~~

**An important pitfall in multi-tenant systems:** if you add a global UNIQUE(external_customer_code) just to make ON CONFLICT shorter to write, you will **forbid** two tenants from using the same code C-001, contradicting the defined business model.

### 6.1. Complete Key Components

An order system might choose:

~~~text
(tenant_id, source_system, external_order_no)
~~~

because two different partner systems can issue the same external_order_no. Omitting source_system causes orders from two systems to be mistaken for the same order. Omitting tenant_id causes orders from different tenants to collide.

When designing an upsert, ask:

1. **Who issues this identifier?**
2. **Within what scope is this identifier unique?**
3. **Can the identifier be reused after deletion or expiration?**
4. **Are version, source_system, or tenant_id needed to distinguish records?**
5. **Which fields can change without turning the entity into a new entity?**

The answers determine the components of UNIQUE and the conflict target.

## 7. Inferring a Unique Index or Naming a Constraint?

PostgreSQL supports two ways to specify an arbiter for **ON CONFLICT DO UPDATE**.

### 7.1. Inferring from Columns or Expressions

~~~sql
ON CONFLICT (tenant_id, external_customer_code)
DO UPDATE ...
~~~

PostgreSQL searches for a **matching unique index** covering the specified columns/expressions. For a normal unique index, the column order listed in the conflict target does not strictly have to match the index definition order for arbiter inference to succeed. Still, to make it easy for readers to match against business rules, write them in the constraint's canonical order.

Index inference is convenient when a unique index is replaced with an equivalent unique index during a migration, because the SQL statement expresses **key semantics** rather than coupling to a specific constraint name.

### 7.2. Specifying the Constraint Name Explicitly

~~~sql
BEGIN;

INSERT INTO demo_customer_registry
    (tenant_id, external_customer_code, display_name, contact_email)
VALUES (1, 'C-001', 'An Adjusted', 'an@example.test')
ON CONFLICT ON CONSTRAINT uq_demo_customer_tenant_external
DO UPDATE
SET
    display_name = EXCLUDED.display_name,
    modified_at = clock_timestamp();

ROLLBACK;
~~~

**ON CONSTRAINT uq_demo_customer_tenant_external** references the **UNIQUE constraint name declared in CREATE TABLE**.

Advantages:

- Readers know the exact business constraint chosen.
- Easy to cross-reference with migration-managed schema definitions.

Caveats:

- If the constraint is **renamed or replaced**, SQL referencing the old name must be updated.
- **The name of a standalone unique index is not necessarily a constraint name**. For a partial unique index or expression unique index created directly via CREATE UNIQUE INDEX, you normally use **conflict target inference**, rather than assuming **ON CONSTRAINT index_name** will accept that index name.

### 7.3. Which Constraints Can Serve as Arbiters?

In PostgreSQL, a **matching non-deferred (NOT DEFERRABLE) unique index** is the standard mechanism for ON CONFLICT. Standard PRIMARY KEY and UNIQUE constraints are backed by such unique indexes.

A **UNIQUE constraint declared DEFERRABLE** cannot be used as an ON CONFLICT arbiter in the usual way. Deferring uniqueness checks until transaction end is incompatible with deciding conflicts immediately during an upsert.

**FOREIGN KEY**, **CHECK**, and **NOT NULL** are not conflict targets for INSERT-or-UPDATE behavior. They must still be satisfied, but violating them is not converted into DO UPDATE by ON CONFLICT.

## 8. DO NOTHING: Skipping Conflicts on Which Key?

PostgreSQL allows:

~~~sql
INSERT INTO demo_customer_registry
    (tenant_id, external_customer_code, display_name)
VALUES (1, 'C-001', 'An duplicate')
ON CONFLICT (tenant_id, external_customer_code)
DO NOTHING;
~~~

If this key already exists, the statement **skips the incoming row** instead of INSERTing or UPDATEing. This fits append-only data flows.

Additionally, exclusively for **DO NOTHING**, PostgreSQL allows **omitting the conflict target**:

~~~sql
INSERT INTO demo_customer_registry
    (tenant_id, external_customer_code, display_name, contact_email)
VALUES (1, 'C-099', 'New customer', 'an@example.test')
ON CONFLICT DO NOTHING;
~~~

In the sample data, tenant 1 already has **contact_email = 'an@example.test'**. This statement will **skip the row** due to violating UNIQUE on **(tenant_id, contact_email)**, even though external_customer_code C-099 does not exist yet.

That differs from:

~~~sql
-- Intentionally triggers a different UNIQUE error:
ON CONFLICT (tenant_id, external_customer_code) DO NOTHING
~~~

When specifying the target **(tenant_id, external_customer_code)**, a conflict on the email unique constraint **is not handled by the selected DO NOTHING branch**; the INSERT will still fail with a UNIQUE email violation.

**Omitting the conflict target with DO NOTHING can mask unintended conflicts**, especially when a table has multiple UNIQUE constraints. Do not use this syntax just to "ignore all duplicate errors" without knowing which key conflicted.

**DO NOTHING does not ignore FOREIGN KEY, CHECK, or NOT NULL errors.** It applies only to supported uniqueness conflicts, not as a catch-all handler for arbitrary data errors.

## 9. Multiple UNIQUEs on One Table: Conflict Target Is Not a License to Bypass Other Constraints

The demo table has two business UNIQUE constraints:

~~~sql
UNIQUE (tenant_id, external_customer_code)
UNIQUE (tenant_id, contact_email)
~~~

They answer two different questions:

- May **two customers share an external code within a tenant**? **No.**
- May **two customers share a non-NULL email within a tenant**? **No**, per the example's rule.

Suppose a request arrives:

~~~sql
-- Intentionally errors: tenant 1 already has email an@example.test on C-001.
INSERT INTO demo_customer_registry
    (tenant_id, external_customer_code, display_name, contact_email)
VALUES (1, 'C-099', 'Other customer', 'an@example.test')
ON CONFLICT (tenant_id, external_customer_code)
DO UPDATE
SET display_name = EXCLUDED.display_name;
~~~

C-099 does not exist yet, so **no conflict occurs on the chosen conflict target** and PostgreSQL attempts an INSERT. However, the email already belongs to C-001 in tenant 1, violating **UNIQUE (tenant_id, contact_email)**. The result is a **UNIQUE error**, not an automatic update of C-001.

### 9.1. Even Inside the UPDATE Branch, Other UNIQUEs Are Still Checked

For instance, trying to update customer C-002's email to the one belonging to C-001:

~~~sql
-- Intentionally errors: updating C-002 creates a duplicate email with C-001.
INSERT INTO demo_customer_registry
    (tenant_id, external_customer_code, display_name, contact_email)
VALUES (1, 'C-002', 'Binh', 'an@example.test')
ON CONFLICT (tenant_id, external_customer_code)
DO UPDATE
SET contact_email = EXCLUDED.contact_email;
~~~

Here a conflict occurs on the expected target C-002, so the DO UPDATE branch runs. Yet **the new contact_email value still violates the other UNIQUE constraint**, so the statement fails. ON CONFLICT **does not disable the remaining constraints on the target table**.

### 9.2. Business Rules Must Be Decided Upfront

If the source sends C-099 with C-001's email, the system must decide:

1. C-099 is a new customer with an invalid source email → **reject and investigate**.
2. C-099 is a replacement code for C-001 → requires an **explicit code-change or identity-mapping workflow**, not silent updating by email.
3. Multiple customers are allowed to share an email → **UNIQUE email may be inappropriate**; review the data model.

**Never switch the conflict target from external code to email just to make the SQL stop failing.** Changing the upsert key changes the meaning of "same customer".

## 10. NULL and UNIQUE: A Frequently Misunderstood Source of Conflicts

In PostgreSQL, **a standard UNIQUE treats NULLs as distinct for uniqueness checking**. In other words, a UNIQUE constraint can allow multiple rows to have NULL in a constrained column.

For example, in the demo table:

~~~sql
CONSTRAINT uq_demo_customer_tenant_email
    UNIQUE (tenant_id, contact_email)
~~~

Tenant 1 already has C-002 with a NULL email. We can still insert another customer in the same tenant with a NULL contact_email:

~~~sql
BEGIN;

INSERT INTO demo_customer_registry
    (tenant_id, external_customer_code, display_name, contact_email)
VALUES (1, 'C-004', 'Em', NULL);

SELECT tenant_id, external_customer_code, contact_email
FROM demo_customer_registry
WHERE tenant_id = 1
  AND contact_email IS NULL
ORDER BY external_customer_code;

ROLLBACK;
~~~

Inside the transaction, the SELECT returns **two rows with NULL contact_email**, because **NULL is not treated as an identical actual email address** under default UNIQUE rules.

### 10.1. Composite Keys Containing NULL

With default UNIQUE(a,b) in PostgreSQL, if **any component of the tuple is NULL**, multiple rows sharing identical non-NULL components can still coexist because rows containing NULL are not considered duplicates for enforcing uniqueness.

This is particularly dangerous if **external_customer_code allows NULL** and the upsert author expects NULL to match an uncoded customer:

~~~text
(tenant_id, external_customer_code)
(1, NULL)
(1, NULL)  ← can coexist under default UNIQUE
~~~

In the lesson's main schema, **external_customer_code is NOT NULL**, so that situation is blocked directly at the target table.

### 10.2. PostgreSQL 15+: UNIQUE NULLS NOT DISTINCT

If business logic **requires NULLs to count as duplicates** when checking UNIQUE, PostgreSQL 15+ supports:

~~~sql
CREATE TEMP TABLE demo_external_links (
    tenant_id INTEGER NOT NULL,
    external_ref TEXT,
    note_text TEXT NOT NULL,
    CONSTRAINT uq_demo_external_links
        UNIQUE NULLS NOT DISTINCT (tenant_id, external_ref)
);
~~~

Try upserting:

~~~sql
INSERT INTO demo_external_links
    (tenant_id, external_ref, note_text)
VALUES (1, NULL, 'First record');

INSERT INTO demo_external_links
    (tenant_id, external_ref, note_text)
VALUES (1, NULL, 'Updated record')
ON CONFLICT (tenant_id, external_ref)
DO UPDATE
SET note_text = EXCLUDED.note_text;

SELECT tenant_id, external_ref, note_text
FROM demo_external_links;
~~~

The result has **one row (1, NULL, 'Updated record')** because the constraint treats two NULLs in the same position as **NOT DISTINCT** for uniqueness.

**Design warning:** choose NULLS NOT DISTINCT only when two missing values genuinely represent **the same business key**. If NULL merely means "customer code not yet known", collapsing all uncoded customers into a single row **corrupts data**. In many problems, a better approach is requiring the upsert key to be **NOT NULL** and handling keyless rows in staging.

### 10.3. NULL, Empty Strings, and Whitespace

~~~text
NULL       → missing/unknown in the data model
''         → empty string
'   '      → whitespace-only string
~~~

In PostgreSQL TEXT, these three values are not identical. A UNIQUE on TEXT distinguishes an empty string from NULL, and treats **'C-001'** as different from **' C-001 '** unless normalized.

Thus, a UNIQUE constraint only protects **the exact values the database receives**. If business rules require trimming whitespace or case-insensitivity, embed those normalization rules into your data pipeline and indexes.

## 11. UNIQUE Does Not Automatically Know C-001 and c-001 Are the Same Code

With TEXT columns and standard PostgreSQL collations, strings differing in case are treated as distinct values:

~~~text
C-001
c-001
 C-001
~~~

If the partner source specifies case-insensitive codes with leading/trailing spaces stripped, the system should define a **canonical form**:

~~~sql
UPPER(BTRIM(external_customer_code))
~~~

One design option is **normalizing right before INSERT**, then storing the canonical code. Another is a **unique expression index**, such as on LOWER(email) to enforce case-insensitive emails under an explicit convention.

**Note:** UPPER/LOWER, collations, and Unicode comparison rules can vary across configurations or DBMSs. When identifiers follow strict formatting rules, define normalization explicitly rather than hoping UNIQUE will know two strings "look alike".

## 12. Expression Unique Index: Conflicting on LOWER(email)

Sometimes a table must preserve the original email casing for display while still ensuring **no two emails collide ignoring case**.

Create a separate table so it does not interfere with demo_customer_registry's email constraint:

~~~sql
CREATE TEMP TABLE demo_case_emails (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL,
    contact_name TEXT NOT NULL
);

CREATE UNIQUE INDEX uq_demo_case_emails_lower
    ON demo_case_emails ((LOWER(email)));

INSERT INTO demo_case_emails(email, contact_name)
VALUES ('An@Example.Test', 'An');
~~~

The unique index uses **LOWER(email)**, so these two strings:

~~~text
An@Example.Test
an@example.test
~~~

are compared via the **lower** expression. Under the index rule, they conflict.

### 12.1. Upserting via an Expression Unique Index

~~~sql
BEGIN;

INSERT INTO demo_case_emails(email, contact_name)
VALUES ('an@example.test', 'An New')
ON CONFLICT ((LOWER(email)))
DO UPDATE
SET
    contact_name = EXCLUDED.contact_name
RETURNING id, email, contact_name;

ROLLBACK;
~~~

**ON CONFLICT ((LOWER(email)))** specifies the **key expression** so PostgreSQL can infer the matching unique index. On conflict, the existing row gets contact_name UPDATEd. In this example, the existing row's email column **is not modified**, because SET only updates contact_name.

**Do not use ON CONSTRAINT uq_demo_case_emails_lower** here: that is a **directly created index name**, not a constraint name from CREATE TABLE.

### 12.2. Does a UNIQUE Expression Replace Data Normalization?

It protects one specific comparison rule, yet does not answer every question:

- Should leading/trailing whitespace be trimmed before comparison?
- Which Unicode collation governs comparison?
- Can email ever be case-sensitive under the source contract?
- Are NULL values permitted?
- Is uniqueness system-wide or scoped per tenant?

If tenant scoping is needed, an index can combine columns and expressions:

~~~sql
-- Design pattern on a hypothetical table with tenant_id and email:
CREATE UNIQUE INDEX uq_tenant_email_normalized
    ON tenant_contacts (tenant_id, (LOWER(BTRIM(email))));
~~~

Correspondingly, the conflict target must specify both **tenant_id and the lower(trim) expression**, not merely the raw email.

**The pattern above is a design example**, not runnable without a tenant_contacts table. Define the normalization expression once and use it consistently across ingestion, queries, and constraints.

## 13. Partial Unique Index: At Most One Active Record

A common business rule:

> Each customer may have **at most one active** contact address of a given type, while retaining multiple **inactive** historical records.

Using UNIQUE across the entire (tenant_id, customer_code) prevents storing historical rows. Having no UNIQUE allows two active records to coexist.

A **partial unique index** solves **uniqueness within a filtered subset of rows**.

~~~sql
CREATE TEMP TABLE demo_contact_aliases (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    customer_code TEXT NOT NULL,
    contact_address TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE UNIQUE INDEX uq_demo_active_contact_per_customer
    ON demo_contact_aliases (tenant_id, customer_code)
    WHERE is_active;
~~~

Index meaning:

- Among rows where **is_active = TRUE**, no two rows may share **(tenant_id, customer_code)**.
- For rows where **is_active = FALSE**, this index rule **does not apply**. Multiple historical rows with the same key pair may exist.

Insert an active contact:

~~~sql
INSERT INTO demo_contact_aliases
    (tenant_id, customer_code, contact_address, is_active)
VALUES (1, 'C-001', 'old@example.test', TRUE);
~~~

Upsert another active contact:

~~~sql
BEGIN;

INSERT INTO demo_contact_aliases
    (tenant_id, customer_code, contact_address, is_active)
VALUES (1, 'C-001', 'new@example.test', TRUE)
ON CONFLICT (tenant_id, customer_code) WHERE is_active
DO UPDATE
SET contact_address = EXCLUDED.contact_address
RETURNING tenant_id, customer_code, contact_address, is_active;

ROLLBACK;
~~~

**WHERE is_active immediately following the conflict target** specifies the **partial unique index predicate** so PostgreSQL can infer the matching arbiter. It is **not** a filter deciding which rows get UPDATEd in the DO UPDATE branch; any UPDATE filter sits **after the SET clause**.

### 13.1. Two Different WHERE Positions

~~~sql
ON CONFLICT (tenant_id, customer_code) WHERE is_active
DO UPDATE SET contact_address = EXCLUDED.contact_address
WHERE demo_contact_aliases.contact_address
      IS DISTINCT FROM EXCLUDED.contact_address;
~~~

Here:

1. **WHERE is_active** in the conflict target supports **partial unique index** inference.
2. **WHERE ... IS DISTINCT FROM ...** after SET decides **whether to execute the UPDATE once a conflict is detected**.

The two WHERE clauses serve different functions. If the WHERE after SET evaluates to FALSE, the statement **does not fall back to INSERT**; the conflicting row remains untouched.

### 13.2. A Partial Index Does Not Guarantee "Exactly One" Record

A partial unique constraint ensures **at most one** active row per key. It **does not guarantee at least one** active row always exists.

If business logic requires **every customer to always have an active contact**, separate design or validation mechanisms are needed. UNIQUE only blocks **more than one**, without forcing a row to be created when none exists.

### 13.3. Soft Delete and Conflict Keys

Similarly, you can enforce:

~~~sql
CREATE UNIQUE INDEX uq_active_code
    ON business_records (tenant_id, business_code)
    WHERE deleted_at IS NULL;
~~~

This is a **pattern on a hypothetical business_records table**. It allows business_code to appear in soft-deleted records, while permitting only one row with NULL deleted_at per (tenant_id, business_code).

When upserting only active records, the conflict target must match the partial unique rule. Additionally, decide: if the code already exists on a soft-deleted row, should a new request **create a new record** or **restore the old row**? A partial UNIQUE alone does not dictate that policy.

### 13.4. Partial Index and Non-Partial Index Coexisting

If the table also has an **unconditional** unique index on the same columns, PostgreSQL may infer the non-partial unique index as satisfying the conflict target, even when the conflict target carries a WHERE matching a partial index.

So do not look at:

~~~sql
ON CONFLICT (tenant_id, customer_code) WHERE is_active
~~~

and conclude the system only checks conflicts among active rows **if the schema also has a full UNIQUE rule on the same key**. Inspect **all actual unique indexes** and their business definitions.

## 14. Why Can't an Index Name Always Be Used with ON CONSTRAINT?

In PostgreSQL, **constraints** and **indexes** are related but not completely identical.

For example:

~~~sql
ALTER TABLE demo_customer_registry
ADD CONSTRAINT uq_demo_other_field UNIQUE (...);
~~~

On a table with suitable columns, this creates a **unique constraint** backed by a PostgreSQL index. This is **illustrative syntax**, since the ellipsis omits actual column names.

Conversely:

~~~sql
CREATE UNIQUE INDEX uq_demo_active_contact_per_customer
    ON demo_contact_aliases (tenant_id, customer_code)
    WHERE is_active;
~~~

defines a **conditional unique index**, not a standard unique constraint referenceable via **ON CONSTRAINT**.

Therefore:

| Schema | Typical Arbiter Specification |
| --- | --- |
| UNIQUE (tenant_id, external_customer_code) with constraint name | ON CONFLICT (tenant_id, external_customer_code) or ON CONSTRAINT constraint_name |
| PRIMARY KEY(customer_id) | ON CONFLICT (customer_id) or ON CONSTRAINT primary_key_name |
| CREATE UNIQUE INDEX on LOWER(email) | ON CONFLICT ((LOWER(email))) |
| CREATE UNIQUE INDEX ... WHERE is_active | ON CONFLICT (columns) WHERE is_active |

**Seeing the word UNIQUE in an index name does not mean you can write ON CONSTRAINT index_name.**

## 15. Deferrable UNIQUE Constraints

PostgreSQL allows certain UNIQUE constraints to be declared **DEFERRABLE**, meaning checking can be postponed within a transaction.

~~~sql
CREATE TEMP TABLE demo_deferred_codes (
    id INTEGER PRIMARY KEY,
    ref_code TEXT,
    CONSTRAINT uq_demo_deferred_ref
        UNIQUE (ref_code) DEFERRABLE INITIALLY DEFERRED
);
~~~

This constraint type is useful for certain complex data swaps, yet **is not a valid arbiter for PostgreSQL ON CONFLICT**.

The following attempt is not a valid upsert pattern:

~~~sql
-- Do not use as a valid pattern:
INSERT INTO demo_deferred_codes(id, ref_code)
VALUES (1, 'X')
ON CONFLICT (ref_code) DO UPDATE
SET id = EXCLUDED.id;
~~~

**Upserts must determine immediately which row conflicts** in order to perform INSERT or UPDATE. When UNIQUE checking is deferred to a later point, PostgreSQL does not support using it as a conflict arbiter.

When a field serves as a sync key, evaluate whether it needs a dedicated **NOT DEFERRABLE UNIQUE** suitable for upserts, or redesign the update flow with appropriate locking/transactions. Do not arbitrarily strip DEFERRABLE from an existing schema if other workflows rely on it.

## 16. Duplicate Keys Within the Same Input Batch

Even when the target table has the right UNIQUE, **a single INSERT ... ON CONFLICT DO UPDATE containing multiple source rows with the same key** still causes trouble.

Suppose the input contains:

~~~text
source_row_no  tenant_id  external_code  name
-------------  ---------  -------------  ----
1              1          C-050          Nam
2              1          C-050          Nam Updated
~~~

Sending both rows in **one** INSERT with the same conflict target:

~~~sql
-- Intentionally errors in PostgreSQL: two sources sharing one key.
INSERT INTO demo_customer_registry
    (tenant_id, external_customer_code, display_name)
VALUES
    (1, 'C-050', 'Nam'),
    (1, 'C-050', 'Nam Updated')
ON CONFLICT (tenant_id, external_customer_code)
DO UPDATE
SET display_name = EXCLUDED.display_name;
~~~

PostgreSQL **does not allow a single ON CONFLICT DO UPDATE statement to affect the same target row multiple times**; it raises a cardinality violation error with SQLSTATE **21000**. Cases where the source contains two rows with the same key must be handled **before passing into the upsert**.

### 16.1. Detecting Duplicates Before Upsert

~~~sql
WITH incoming(source_row_no, tenant_id, external_code, display_name) AS (
    VALUES
        (1, 1, 'C-050'::TEXT, 'Nam'::TEXT),
        (2, 1, 'C-050'::TEXT, 'Nam Updated'::TEXT),
        (3, 2, 'C-050'::TEXT, 'Chi'::TEXT)
)
SELECT tenant_id, external_code, COUNT(*) AS occurrences
FROM incoming
GROUP BY tenant_id, external_code
HAVING COUNT(*) > 1
ORDER BY tenant_id, external_code;
~~~

The result shows one duplicate pair: **tenant 1, C-050**, occurrences = 2. **Tenant 2, C-050 does not collide** with tenant 1 because the identifying key includes tenant_id.

### 16.2. When Business Logic Allows "Latest Row Wins"

To choose exactly one source row per key, a **tie-breaking rule** is required. Suppose increasing source_row_no corresponds to later arrivals taking precedence:

~~~sql
WITH
    incoming(source_row_no, tenant_id, external_code, display_name) AS (
        VALUES
            (1, 1, 'C-050'::TEXT, 'Nam'::TEXT),
            (2, 1, 'C-050'::TEXT, 'Nam Updated'::TEXT),
            (3, 2, 'C-050'::TEXT, 'Chi'::TEXT)
    ),
    ranked AS (
        SELECT
            *,
            ROW_NUMBER() OVER (
                PARTITION BY tenant_id, external_code
                ORDER BY source_row_no DESC
            ) AS rn
        FROM incoming
    )
SELECT tenant_id, external_code, display_name
FROM ranked
WHERE rn = 1
ORDER BY tenant_id, external_code;
~~~

The result retains:

~~~text
(1, C-050, Nam Updated)
(2, C-050, Chi)
~~~

If source_row_no does not reflect business ordering, use **source_version**, **source_updated_at**, or a truly trustworthy precedence field. Never use ROW_NUMBER with an arbitrary ORDER BY merely to make UPSERT succeed.

### 16.3. Feeding the Deduplicated Source CTE into INSERT

~~~sql
BEGIN;

WITH
    incoming(source_row_no, tenant_id, external_code, display_name) AS (
        VALUES
            (1, 1, 'C-050'::TEXT, 'Nam'::TEXT),
            (2, 1, 'C-050'::TEXT, 'Nam Updated'::TEXT),
            (3, 2, 'C-050'::TEXT, 'Chi'::TEXT)
    ),
    ranked AS (
        SELECT *,
               ROW_NUMBER() OVER (
                   PARTITION BY tenant_id, external_code
                   ORDER BY source_row_no DESC
               ) AS rn
        FROM incoming
    )
INSERT INTO demo_customer_registry
    (tenant_id, external_customer_code, display_name)
SELECT tenant_id, external_code, display_name
FROM ranked
WHERE rn = 1
ON CONFLICT (tenant_id, external_customer_code)
DO UPDATE
SET display_name = EXCLUDED.display_name
RETURNING tenant_id, external_customer_code, display_name;

ROLLBACK;
~~~

The key point is **one source row per conflict key before INSERT**. That is not a business decision the target table's UNIQUE constraint can make for you.

## 17. UNIQUE Is the Guardrail Against Concurrent Contention

A common but unsafe pattern under concurrency:

~~~text
Worker A                         Worker B
--------                         --------
SELECT sees C-900 absent         SELECT sees C-900 absent
        |                               |
        v                               v
INSERT C-900                     INSERT C-900
~~~

If the table **lacks UNIQUE on the business key**, both INSERTs can succeed, creating **two rows for the same customer**.

If the table has UNIQUE, at least one operation must handle the conflict via the database engine. Depending on the SQL statement, the DBMS can:

- Raise a UNIQUE violation error.
- Skip the row via DO NOTHING.
- Perform an UPDATE via ON CONFLICT DO UPDATE.

In PostgreSQL, using **INSERT ... ON CONFLICT DO UPDATE** with a valid arbiter provides **atomic INSERT/UPDATE resolution for the target conflict**, even when multiple concurrent transactions attempt to write the same key (unrelated errors can still occur).

### 17.1. Why Is SELECT ... WHERE NOT EXISTS Not Enough?

A statement like:

~~~sql
INSERT INTO demo_customer_registry
    (tenant_id, external_customer_code, display_name)
SELECT 1, 'C-900', 'New customer'
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_customer_registry
    WHERE tenant_id = 1
      AND external_customer_code = 'C-900'
);
~~~

checks only against data **visible to the transaction when the SELECT runs**. Two concurrent transactions can both observe "not present" before either finishes writing.

With UNIQUE on the target table, a duplicate INSERT is still blocked. Yet **NOT EXISTS does not replace UNIQUE** for guaranteeing uniqueness.

**Principle:** pre-checks can provide user-friendly messages, but a **database-level UNIQUE constraint is the final enforcement layer** for uniqueness under multiple writers.

### 17.2. ON CONFLICT Does Not Solve Every Concurrency Problem

Suppose two batches concurrently update C-001:

- Batch A wants display_name = 'An A'.
- Batch B wants display_name = 'An B'.

UNIQUE guarantees **only one row for C-001**, but does not decide **which version's value is right**. Unconditional UPDATEs make the outcome depend on commit/execution order and surrounding transactions.

For versioned sync data, add **source_version** and a version-guarded UPDATE condition:

~~~sql
-- Pattern on a hypothetical table with a source_version column:
ON CONFLICT (tenant_id, external_customer_code)
DO UPDATE
SET
    display_name = EXCLUDED.display_name,
    source_version = EXCLUDED.source_version
WHERE target_table.source_version < EXCLUDED.source_version
~~~

The snippet above is a **conceptual pattern**, not directly runnable, since demo_customer_registry lacks source_version and target_table is a placeholder name. When implementing, design the version type, authoritative writers, and tie-handling rules for equal versions.

**UNIQUE answers "one row or many rows?"; a version policy answers "whose update does that row reflect?"**

## 18. ON CONFLICT ... DO UPDATE WHERE Does Not Trigger a Second INSERT Branch

Once a conflict is detected, you may want to **skip UPDATE if the data is identical**:

~~~sql
BEGIN;

INSERT INTO demo_customer_registry
    (tenant_id, external_customer_code, display_name, contact_email)
VALUES
    (1, 'C-001', 'An', 'an@example.test')
ON CONFLICT (tenant_id, external_customer_code)
DO UPDATE
SET
    display_name = EXCLUDED.display_name,
    contact_email = EXCLUDED.contact_email,
    modified_at = clock_timestamp()
WHERE (
    demo_customer_registry.display_name,
    demo_customer_registry.contact_email
) IS DISTINCT FROM (
    EXCLUDED.display_name,
    EXCLUDED.contact_email
)
RETURNING customer_id, tenant_id, external_customer_code;

ROLLBACK;
~~~

With the initial data, source and target values are identical, so **IS DISTINCT FROM** evaluates to FALSE. PostgreSQL may identify/lock the conflicting row yet **perform no UPDATE**; **RETURNING does not return rows that were neither INSERTed nor UPDATEd**.

Key points:

- The conflict target remains **(tenant_id, external_customer_code)**.
- WHERE **after SET** only decides **whether to UPDATE or skip the update**.
- If UPDATE is skipped, the database **does not fall back to trying to INSERT a duplicate key**.
- Do not interpret an empty RETURNING without context as meaning the input data "never existed".

This pattern reduces unnecessary writes and `updated_at` churn in repeated sync runs.

## 19. What Makes a Valid Conflict Target?

Consider these PostgreSQL cases:

| Conflict Target | What Must Exist on Target Table? | Expected Result |
| --- | --- | --- |
| **(customer_id)** | Valid PRIMARY KEY or UNIQUE on customer_id | Usable as arbiter |
| **(tenant_id, external_customer_code)** | Valid UNIQUE on this key pair | Usable as arbiter |
| **(external_customer_code)** | Standalone UNIQUE on external_customer_code | Invalid if only UNIQUE(tenant_id, code) exists |
| **ON CONSTRAINT uq_demo_customer_tenant_external** | Named constraint exists and qualifies as arbiter | Usable |
| **((LOWER(email)))** | Matching expression unique index | Index can be inferred |
| **(tenant_id, code) WHERE active** | Matching partial unique index or qualifying index | Inferred if predicate matches |
| **(price)** when table only has CHECK(price > 0) | No unique arbiter on price | Invalid for DO UPDATE |

In PostgreSQL, **DO UPDATE requires a conflict target**, whereas **DO NOTHING can omit the conflict target** to ignore any supported uniqueness conflict.

A regular non-UNIQUE index, such as:

~~~sql
CREATE INDEX idx_demo_customer_code_lookup
ON demo_customer_registry(external_customer_code);
~~~

only speeds up lookups; it **does not prove external_customer_code is unique**, so it cannot serve as an arbiter for ON CONFLICT DO UPDATE on that column alone.

**Indexes for lookup speed** and **unique indexes for key enforcement** serve two distinct purposes.

## 20. Adding UNIQUE After Duplicates Already Exist: What Happens?

Suppose a legacy table lacked UNIQUE and already holds:

~~~text
tenant_id  external_code  display_name
1          C-001          An
1          C-001          An Nguyen
1          C-002          Binh
~~~

If you run:

~~~sql
-- Illustration on a hypothetical historical_customers table:
ALTER TABLE historical_customers
ADD CONSTRAINT uq_hist_tenant_code
UNIQUE (tenant_id, external_code);
~~~

the database must verify existing data satisfies uniqueness. If both (1, C-001) rows still exist, adding the constraint will **fail**, because UNIQUE cannot "legitimize" existing duplicate data.

### 20.1. Detecting Duplicates Before Migration

~~~sql
-- Run against a real table before adding UNIQUE.
SELECT
    tenant_id,
    external_code,
    COUNT(*) AS duplicate_count
FROM historical_customers
GROUP BY tenant_id, external_code
HAVING COUNT(*) > 1
ORDER BY duplicate_count DESC, tenant_id, external_code;
~~~

If keys require normalization:

~~~sql
SELECT
    tenant_id,
    UPPER(BTRIM(external_code)) AS normalized_code,
    COUNT(*) AS duplicate_count
FROM historical_customers
GROUP BY tenant_id, UPPER(BTRIM(external_code))
HAVING COUNT(*) > 1;
~~~

The second query also catches records that **do not collide as raw strings but will collide after normalization**.

### 20.2. A Semantically Safe Migration Path

1. Define the **exact business key**, including tenant and source system.
2. Quantify existing key duplicates and NULL cases.
3. Choose a policy per duplicate group: **merge profiles, keep latest, mark historical, reject and investigate**.
4. Update FK references and dependent systems when merging records.
5. Normalize data per the rules to be stored/indexed.
6. Add UNIQUE via a migration procedure suited to table size and locking requirements.
7. Deploy upserts using the matching conflict target and test existing ingestion flows.

Never run **arbitrary DELETEs** on duplicate rows just to make UNIQUE creation pass: a presumed duplicate row may be referenced by orders or other records.

## 21. Distinguishing MERGE ON from Target Table UNIQUE

**MERGE** branches based on the matching relationship between source and target:

~~~sql
MERGE INTO target AS t
USING source AS s
ON t.business_key = s.business_key
WHEN MATCHED THEN
    UPDATE SET ...
WHEN NOT MATCHED THEN
    INSERT (...) VALUES (...);
~~~

This is a **syntax skeleton**, not a directly runnable SQL query. In MERGE:

- **ON** determines which source rows **match target rows**.
- **WHEN MATCHED** typically handles updates or other supported actions.
- **WHEN NOT MATCHED** typically handles inserts.

The **ON** condition does not turn the compared columns into a **UNIQUE constraint**. If the target table allows multiple rows with the same business_key, a single source row can match multiple target rows, causing ambiguity or unintended multi-row updates depending on statement and DBMS.

### 21.1. PostgreSQL 15+: MERGE Example on Composite Key

~~~sql
BEGIN;

MERGE INTO demo_customer_registry AS t
USING (
    VALUES
        (1, 'C-001'::TEXT, 'An New'::TEXT,
            'an@example.test'::TEXT),
        (3, 'C-010'::TEXT, 'Lan'::TEXT,
            'lan@example.test'::TEXT)
) AS s(tenant_id, external_customer_code, display_name, contact_email)
ON t.tenant_id = s.tenant_id
   AND t.external_customer_code = s.external_customer_code
WHEN MATCHED THEN
    UPDATE SET
        display_name = s.display_name,
        contact_email = s.contact_email,
        modified_at = clock_timestamp()
WHEN NOT MATCHED THEN
    INSERT
        (tenant_id, external_customer_code, display_name, contact_email)
    VALUES
        (s.tenant_id, s.external_customer_code,
         s.display_name, s.contact_email);

ROLLBACK;
~~~

Logical outcome:

- Source **(1, C-001)** matches existing row → UPDATE.
- Source **(3, C-010)** absent from target → INSERT.

**UNIQUE (tenant_id, external_customer_code)** on the target table remains the constraint guarding uniqueness. MERGE must be designed with clean source keys so it does not attempt conflicting actions on the same row.

### 21.2. ON Should Express Identity, Not Arbitrary Filter Conditions

Suppose you add to MERGE ON:

~~~sql
AND t.display_name = s.display_name
~~~

When the source intends to rename display_name, the old row with the same code but a different name is **no longer MATCHED under ON**, so the NOT MATCHED branch tries to INSERT a duplicate key and gets rejected by UNIQUE.

This proves:

**MERGE ON should express the source–target identity relationship**. Conditions deciding whether to UPDATE a field belong in the **conditional WHEN MATCHED branch**, rather than altering the definition of "same customer" inside ON.

### 21.3. Does MERGE Differ from ON CONFLICT Under Concurrency?

Yes. In PostgreSQL, **INSERT ... ON CONFLICT DO UPDATE** is built around a unique arbiter and provides atomic INSERT/UPDATE resolution for target conflicts in supported scenarios.

**MERGE** evaluates MATCHED/NOT MATCHED against a join relation and handles concurrency differently, so **do not assume all guarantees of ON CONFLICT automatically carry over to MERGE**. Under write contention, you still need UNIQUE, transactions, retry/locking strategies, and knowledge of your specific RDBMS version's behavior.

### 21.4. Duplicate Keys in MERGE Source Also Need Normalization

If a source batch contains **two rows with the same (tenant_id, external_customer_code)**, MERGE does not automatically pick the right row. Depending on target state and DBMS, you may hit multiple-affect errors or UNIQUE violations in the INSERT branch.

**Deduplicate by business rules before MERGE**, just as before ON CONFLICT DO UPDATE.

## 22. ON CONFLICT vs. MERGE: Choosing by Requirement

| Aspect | PostgreSQL INSERT ... ON CONFLICT | MERGE |
| --- | --- | --- |
| Primary goal | INSERT or handle UNIQUE conflicts | Synchronize via MATCHED/NOT MATCHED branches |
| Duplicate detection | **Unique arbiter** via columns/expressions/constraint | **ON** condition between source and target |
| Needs UNIQUE for conflict-driven update? | Requires qualifying arbiter | ON does not create UNIQUE; target still needs business uniqueness |
| Multiple unique indexes | Conflict target may handle only one conflict type | Any target UNIQUE can still reject writes |
| Duplicate keys in source | Needs dedup; DO UPDATE can raise cardinality error | Needs dedup; outcome/error varies by case |
| Complex conditions | Supports DO UPDATE ... WHERE | Supports multiple WHEN branches, dialect-dependent |
| Best suited for | Ingesting or updating by UNIQUE business key | Multi-branch synchronization by source–target rules |

There is no rule that "MERGE is always better than UPSERT" or vice versa. If you only need **INSERT/UPDATE on a single UNIQUE key**, PostgreSQL's ON CONFLICT is usually shorter and clearer. If you need multiple actions and rich matching conditions, MERGE can be convenient but demands careful control over key semantics and concurrency.

## 23. Inspecting the Schema: Where Are the UNIQUEs?

When inheriting an application, do not guess keys from column names. Inspect the **DDL** or table metadata.

In PostgreSQL, you can inspect a temporary table's constraints via catalog:

~~~sql
SELECT
    conname AS constraint_name,
    contype AS constraint_type,
    pg_get_constraintdef(oid) AS constraint_definition
FROM pg_constraint
WHERE conrelid = 'demo_customer_registry'::REGCLASS
ORDER BY conname;
~~~

Common contype codes:

- **p**: primary key.
- **u**: unique.
- **f**: foreign key.
- **c**: check.

To view unique indexes and their actual definitions:

~~~sql
SELECT
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = ANY (current_schemas(TRUE))
  AND tablename = 'demo_customer_registry'
ORDER BY indexname;
~~~

For temporary tables, the actual schema is named like **pg_temp_N**, so metadata schema filters must match the session. These catalog queries help locate **existing UNIQUE/PRIMARY KEY definitions**; if a table resides in another schema or uses qualified names, supply the appropriate identifier.

### 23.1. EXPLAIN Does Not Replace Reading Constraints

In PostgreSQL, EXPLAIN can show the arbiter index in an INSERT ... ON CONFLICT plan, but **only when the statement parses validly**. You cannot use EXPLAIN to prove a column "ought to be unique" if the schema lacks the corresponding UNIQUE.

**EXPLAIN ANALYZE on INSERT/UPDATE actually executes DML**, modifying data; test only in controlled practice environments wrapped in ROLLBACK when needed.

## 24. Notes on Key Scope and Soft Delete

Choosing a conflict target must align with **what counts as an active, existing record**.

### 24.1. Reusing a Code After Soft Delete

Suppose table products has:

~~~text
tenant_id  product_code  deleted_at
1          P-100         2026-01-01
~~~

When importing a new product P-100:

- With a **full UNIQUE(tenant_id, product_code)**, the soft-deleted row still occupies the key, so upsert detects a conflict against that row.
- With a **partial unique WHERE deleted_at IS NULL**, the soft-deleted row is excluded from the active uniqueness set; a new active P-100 row can be inserted.

These two choices carry different meanings:

| Rule | Consequence |
| --- | --- |
| Never reuse product_code within a tenant | Full UNIQUE fits |
| Allow code to reappear after soft-delete | Partial UNIQUE on active rows can fit |
| Want to restore the old record instead of creating a new one | Needs a find/restore flow, not just INSERT |

A table may retain multiple historical inactive rows for a code while allowing only one active row under a partial index. Decide **which physical record foreign keys or links point to** when the same code spans multiple generations.

### 24.2. Adding status to UNIQUE Is Not Automatically Equivalent to Partial Unique

An easy-to-write approach:

~~~sql
UNIQUE (tenant_id, product_code, status)
~~~

forbids **two rows with the same status** for a code, including historical rows in status 'archived'. If business rules allow many archived records but only one active record, putting status in UNIQUE **is not equivalent** to partial UNIQUE **WHERE status = 'active'**.

Choose the constraint according to **the subset of rows that must be unique**, not merely the columns present in the table.

## 25. When Multiple Candidate Keys Exist, Choose per Flow

A customer table might have:

~~~text
customer_id                  internal PK
(tenant_id, external_code)  partner UNIQUE
(tenant_id, email)          account policy UNIQUE
~~~

Yet each flow has a different identifier:

| Flow | Preferred Identification Key | Reason |
| --- | --- | --- |
| Partner syncing customers from API | (tenant_id, external_code) | Stable identifier issued by source |
| Internal app updating by customer_id | customer_id | App already knows the exact internal key |
| Account registration by email | Per email/account policy | May need normalized UNIQUE email, accounting for email changes |
| Batch importing customers without stable codes | **Insufficient info for safe upsert** | Must assign identifiers or route to reconciliation queue |

Never treat **email**, **phone number**, **name**, or **date of birth** as permanently immutable identifiers. They can change, be shared, or be missing. If business flows rely on them for matching, build verification and change/reclamation handling.

### 25.1. Avoid Generating a Fresh Key on Every Import

If every time a customer arrives you generate a new customer_id and INSERT:

~~~text
Run 1: C-001 → customer_id 100
Run 2: C-001 → customer_id 315
~~~

the surrogate primary key remains unique, yet you now have **two rows representing the same customer**. UNIQUE on customer_id cannot stop this bug because the customer_ids differ.

The fix is having **UNIQUE on the true business key** and using that key as the conflict target when ingesting from that source.

## 26. Differences Across SQL Dialects

The concepts of **conflicting keys and UNIQUE** are universal, yet each DBMS has its own upsert syntax, NULL handling, and key inference rules.

| DBMS | Common Upsert Approach | Conflict Key Selection |
| --- | --- | --- |
| **PostgreSQL 15+** | INSERT ... ON CONFLICT ... DO UPDATE/DO NOTHING; MERGE | ON CONFLICT infers unique index or ON CONSTRAINT; MERGE uses ON |
| **Modern SQLite** | INSERT ... ON CONFLICT ... DO UPDATE/DO NOTHING | Matching columns/expressions/partial unique index or unique constraint |
| **MySQL 8.0** | INSERT ... ON DUPLICATE KEY UPDATE | Reacts to conflicts on **PRIMARY KEY or UNIQUE**; does not select a single conflict target like PostgreSQL |
| **SQL Server** | MERGE or transactional UPDATE then INSERT | MERGE ON defines match; UNIQUE index/constraint enforces uniqueness |
| **Oracle Database** | MERGE; transactional INSERT/UPDATE | MERGE ON defines match; target unique constraint/index still checks data |

### 26.1. PostgreSQL: Explicit Target

~~~sql
INSERT INTO demo_customer_registry
    (tenant_id, external_customer_code, display_name)
VALUES (1, 'C-001', 'An New')
ON CONFLICT (tenant_id, external_customer_code)
DO UPDATE
SET display_name = EXCLUDED.display_name;
~~~

This specifies the key by **column pair**. PostgreSQL also supports index inference from expressions and matching partial predicates.

### 26.2. MySQL: No Equivalent Conflict Target

In MySQL:

~~~sql
-- MySQL example on a hypothetical customers table.
INSERT INTO customers
    (tenant_id, external_customer_code, display_name)
VALUES (1, 'C-001', 'An New')
ON DUPLICATE KEY UPDATE
    display_name = 'An New';
~~~

MySQL reacts whenever a **PRIMARY KEY or UNIQUE** conflict occurs on the table. There is no syntax to pinpoint **(tenant_id, external_customer_code)** via **ON CONFLICT (...)** like PostgreSQL.

If the table has **multiple UNIQUEs** and an INSERT violates multiple keys, determining which row gets UPDATEd can produce unexpected results. MySQL warns against relying carelessly on ON DUPLICATE KEY UPDATE on tables with multiple unique indexes.

**Do not blindly port ON CONFLICT (tenant_id, code)** to ON DUPLICATE KEY UPDATE assuming only that two-column UNIQUE will drive matching. Review the schema and test conflicts across all relevant UNIQUE indexes.

MySQL also generally allows multiple NULLs in a UNIQUE index, though string comparison details depend on the chosen collation.

### 26.3. SQLite: Close to PostgreSQL, Not Identical

SQLite supports UPSERT:

~~~sql
-- Hypothetical customers table in SQLite.
INSERT INTO customers
    (tenant_id, external_customer_code, display_name)
VALUES (1, 'C-001', 'An New')
ON CONFLICT(tenant_id, external_customer_code)
DO UPDATE SET display_name = excluded.display_name;
~~~

It looks very similar to PostgreSQL, yet syntax for multiple ON CONFLICT clauses, expressions, partial indexes, collations, and specific limits depend on **SQLite version**.

When using **INSERT ... SELECT ... ON CONFLICT**, SQLite has a parsing ambiguity in some forms. One pattern may require **WHERE TRUE** at the end of SELECT to separate a JOIN's ON from ON CONFLICT:

~~~sql
INSERT INTO customers
    (tenant_id, external_customer_code, display_name)
SELECT tenant_id, external_customer_code, display_name
FROM incoming_customers
WHERE TRUE
ON CONFLICT(tenant_id, external_customer_code)
DO UPDATE SET display_name = excluded.display_name;
~~~

This is an SQLite detail, not a mandatory PostgreSQL rule. SQLite's NULL/UNIQUE handling and collations must also be verified against the actual schema.

### 26.4. SQL Server: UNIQUE and MERGE ON Are Separate

~~~sql
-- SQL Server illustration with dbo.customers and dbo.incoming.
MERGE dbo.customers AS t
USING dbo.incoming AS s
ON t.tenant_id = s.tenant_id
   AND t.external_customer_code = s.external_customer_code
WHEN MATCHED THEN
    UPDATE SET t.display_name = s.display_name
WHEN NOT MATCHED BY TARGET THEN
    INSERT (tenant_id, external_customer_code, display_name)
    VALUES (s.tenant_id, s.external_customer_code, s.display_name);
~~~

The ON condition determines matching records. **UNIQUE(tenant_id, external_customer_code)** on the target table should be declared separately to enforce uniqueness. SQL Server has concurrency considerations and MERGE behaviors to evaluate carefully; depending on the workload, an UPDATE-then-INSERT with proper locking/isolation may be easier to reason about.

**Notable NULL difference:** SQL Server enforces UNIQUE with NULL differently from PostgreSQL's default; for instance, a single-column UNIQUE in SQL Server typically allows only one NULL. Do not port the assumption "UNIQUE always permits multiple NULLs" across every engine.

### 26.5. Oracle: MERGE and Independent Constraints

~~~sql
-- Oracle illustration with hypothetical target/source tables.
MERGE INTO customers t
USING incoming_customers s
ON (t.tenant_id = s.tenant_id
    AND t.external_customer_code = s.external_customer_code)
WHEN MATCHED THEN
    UPDATE SET t.display_name = s.display_name
WHEN NOT MATCHED THEN
    INSERT (tenant_id, external_customer_code, display_name)
    VALUES (s.tenant_id, s.external_customer_code, s.display_name);
~~~

MERGE ON expresses the matching condition; target UNIQUE/PRIMARY KEY constraints still protect data. Duplicate keys in the source can cause MERGE to fail or produce unintended effects, so normalize the source first. Exact syntax and capabilities depend on Oracle version.

**Porting takeaway:** first establish the **equivalent identity model and UNIQUE constraints**, and only then rewrite the upsert syntax. Never port SQL merely by swapping keywords.

## 27. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Having only PRIMARY KEY(customer_id) while importing by external_code | Every import creates a new customer_id and duplicate customer | UNIQUE on business key, upsert on that key |
| Choosing global UNIQUE(external_code) in a multi-tenant system | Two tenants cannot share the same code | Use UNIQUE(tenant_id, external_code) |
| Writing ON CONFLICT(external_code) when only UNIQUE(tenant_id, external_code) exists | Cannot find a unique arbiter | Specify the full composite key |
| Treating a regular INDEX as UNIQUE | Does not enforce uniqueness | Create an actual UNIQUE index/constraint |
| Assuming targetless DO NOTHING only skips partner code conflicts | May silently drop rows due to other UNIQUEs like email | Specify target when you need conflict-type control |
| Having multiple UNIQUEs and thinking ON CONFLICT handles all of them | Conflicts on non-target UNIQUEs still error | Check all constraints and handle per business rules |
| Treating email as an immutable identifier | Email changes/sharing cause wrong updates | Pick stable ID or add verification workflow |
| Believing default PostgreSQL UNIQUE blocks multiple NULLs | Multiple NULL rows still coexist | NOT NULL or NULLS NOT DISTINCT if business-appropriate |
| Using NULLS NOT DISTINCT to merge all keyless customers | Distinct customers get collapsed into one | Do not use NULL as identity unless defined |
| Forgetting to normalize codes before UNIQUE | 'C-001' and ' c-001 ' can coexist | Normalization / collation / expression unique index |
| Using ON CONSTRAINT with a partial unique index name | An index is not a constraint named that way | Infer via target columns + predicate |
| Forgetting predicate when upserting against a partial index | Fails to find arbiter or applies wrong rule | Include matching WHERE in conflict target |
| Thinking partial UNIQUE guarantees one active row exists | UNIQUE only guarantees at most one | Add existence checks if needed |
| Using DEFERRABLE UNIQUE as arbiter | PostgreSQL does not support it that way | Design non-deferrable unique or another flow |
| One INSERT containing two duplicate-key source rows | DO UPDATE can fail with cardinality error | Deduplicate/validate batch beforehand |
| Arbitrary ROW_NUMBER tie-breaking to dodge duplicates | Picks wrong record version | Use business precedence ordering |
| SELECT NOT EXISTS then INSERT without UNIQUE | Race condition with concurrent writers | UNIQUE + ON CONFLICT / proper transactions |
| Assuming UNIQUE ensures latest batch always wins concurrently | Older batch can overwrite newer batch | source_version/effective_at and UPDATE guard |
| Putting mutable data conditions inside MERGE ON | MATCHED turns into NOT MATCHED and hits UNIQUE | ON expresses identity only; filter inside branch |
| Thinking MERGE ON replaces UNIQUE | Target table can still store duplicates | Enforce UNIQUE on business key |
| Adding UNIQUE onto legacy data with unresolved duplicates | Migration fails | Audit/merge duplicates per policy first |
| Using IS DISTINCT FROM after DO UPDATE SET and expecting INSERT | Conflicting row is not INSERTed when WHERE is FALSE | Understand branch evaluation order |

## 28. Practice Exercises

Use the **demo_customer_registry** temporary table from section 3; when modifying data, wrap in **BEGIN ... ROLLBACK** or create a separate table to preserve the original dataset.

1. List all PRIMARY KEY and UNIQUE constraints on demo_customer_registry. How does the surrogate primary key differ from the business key?
2. Explain why **(1, C-001)** and **(2, C-001)** are allowed to coexist.
3. Write an INSERT for **(1, C-001)** using ON CONFLICT (tenant_id, external_customer_code) to update display_name.
4. Write an INSERT for **(2, C-002)** using the same conflict target. Does it INSERT or UPDATE? Why?
5. Describe the error when using ON CONFLICT (external_customer_code) on the sample table. What kind of constraint is PostgreSQL missing?
6. Rewrite exercise 3 using **ON CONFLICT ON CONSTRAINT uq_demo_customer_tenant_external**.
7. Compare **ON CONFLICT (tenant_id, external_customer_code) DO NOTHING** with **ON CONFLICT DO NOTHING** when email collides but code does not.
8. Insert a row with a new code **C-099** reusing tenant 1's email an@example.test. Predict which constraint will reject it.
9. Write a row matching code C-002 and update its email to an@example.test. Explain why the UPDATE after conflict still fails.
10. Inside a practice transaction, add customer C-004 with NULL contact_email to tenant 1. Is it allowed? Connect this to default UNIQUE behavior.
11. Create a table with **UNIQUE NULLS NOT DISTINCT (tenant_id, external_ref)** on PostgreSQL 15+. Upsert two rows in the same tenant with NULL external_ref; observe the result.
12. Explain why a business key **should not allow NULL** if NULL merely means "customer not yet identified".
13. Create an **expression unique index on LOWER(email)**, then use ON CONFLICT ((LOWER(email))) to update contact_name.
14. Suppose source codes ' c-001 ' and 'C-001' must be treated as identical. Propose a normalization rule and where to enforce UNIQUE.
15. Create a partial unique index **WHERE is_active**. Are multiple inactive rows allowed to share (tenant_id, customer_code)?
16. Upsert against the partial unique index using **ON CONFLICT (tenant_id, customer_code) WHERE is_active DO UPDATE**. Distinguish this WHERE from a WHERE after SET.
17. Explain why UNIQUE(tenant_id, code, status) is not equivalent to UNIQUE(tenant_id, code) WHERE status = 'active'.
18. Supply two source rows with the same **(1, C-050)** in a single INSERT ... ON CONFLICT DO UPDATE. Predict the error.
19. Use ROW_NUMBER to pick the last row per (tenant_id, external_code), then upsert only rows with rn = 1. Why is an explicit policy needed for "last row"?
20. Describe two transactions both SELECTing C-900 as absent and then INSERTing. Which constraint prevents duplicate records?
21. Write DO UPDATE ... WHERE IS DISTINCT FROM to avoid updating when data is unchanged. When the WHERE evaluates to FALSE, does an INSERT occur?
22. Write a MERGE by composite key on a hypothetical table. What happens if you add an **equal display_name** condition to ON when trying to rename a customer?
23. Using a table without UNIQUE containing duplicate (tenant_id, external_code) rows, write GROUP BY/HAVING to find duplicate groups prior to migration.
24. Propose a policy for resolving duplicate rows when one of them is already referenced by orders.
25. Compare PostgreSQL's ON CONFLICT with MySQL's ON DUPLICATE KEY UPDATE when a table has two different UNIQUEs.
26. On SQL Server, explain why MERGE ON must express the business key while UNIQUE is still needed on the target table.
27. For soft-delete workflows, describe when to use a full UNIQUE vs. a partial unique index.
28. If two batches update the same customer with different source_version values, design a rule so stale data never overwrites newer data.

### Self-Check Questions

**Question 1.** If a table already has PRIMARY KEY(customer_id), does upserting by (tenant_id, external_customer_code) automatically handle business code duplicates?

**Answer:** **No.** A unique arbiter matching the business key is required, such as UNIQUE(tenant_id, external_customer_code).

**Question 2.** Does UNIQUE(tenant_id, external_code) force every external_code across the entire table to be distinct?

**Answer:** **No.** Only the two-column combination must be unique; different tenants can share the same external_code.

**Question 3.** Does ON CONFLICT DO UPDATE handle FOREIGN KEY or CHECK errors?

**Answer:** **No.** Those constraints cannot act as upsert arbiters. Violating them still causes the statement to fail.

**Question 4.** If you use ON CONFLICT (tenant_id, code) and a new row does not duplicate code but duplicates a UNIQUE email, does the system automatically UPDATE the email-conflicting row?

**Answer:** **No.** A conflict on the unique email falls outside the chosen conflict target, so the statement will fail.

**Question 5.** Does default PostgreSQL UNIQUE(email) allow two rows with NULL email?

**Answer:** **Yes**, if the column is nullable. PostgreSQL 15+ provides UNIQUE NULLS NOT DISTINCT when business rules want NULLs treated as duplicates.

**Question 6.** Can ON CONSTRAINT be used with the name of a partial unique index created via CREATE UNIQUE INDEX?

**Answer:** **Do not assume it works.** ON CONSTRAINT references a constraint, whereas a partial unique index requires a matching conflict target for inference.

**Question 7.** Why are two source rows with the same key inside one ON CONFLICT DO UPDATE statement a problem?

**Answer:** PostgreSQL forbids a single DO UPDATE statement from affecting the same target row more than once; batch duplicates must be resolved before upserting.

**Question 8.** Does MERGE ON t.code = s.code automatically create UNIQUE(code) on the target?

**Answer:** **No.** ON only defines how source and target match; uniqueness must be enforced separately via an appropriate UNIQUE/PRIMARY KEY.

**Question 9.** Does UNIQUE guarantee the latest batch always wins when multiple workers update concurrently?

**Answer:** **No.** It keeps one row per key, but you still need a version/timestamp policy and UPDATE guard to determine which content is accepted.

## 29. Key Takeaways

**An upsert is only correct when the conflict key genuinely represents the business identity.** A surrogate PRIMARY KEY does not automatically solve syncing from external codes; a single-column UNIQUE is insufficient when true identity depends on multiple columns; and a MERGE ON condition does not create uniqueness in the target table.

In PostgreSQL, **INSERT ... ON CONFLICT DO UPDATE** relies on a matching **unique arbiter**. You can specify columns, expressions, a partial unique index predicate, or a constraint name when supported. **Every other UNIQUE on the target table remains active**, so handling conflicts on one key does not mean all conflict types are resolved automatically.

Always account for **NULL**, code normalization, tenant scope, soft-delete history, duplicate source rows, and concurrent multi-transaction writes. For batch ingestion, enforce **one source row per key** before sending UPSERT or MERGE. For multi-writer systems, enforce **UNIQUE in the database** instead of relying solely on application-level existence checks.

A concise rule to remember:

~~~text
Define business identity
            ↓
Choose single or composite key
            ↓
Matching UNIQUE / PRIMARY KEY / unique index
            ↓
Filter, normalize, and deduplicate source
            ↓
UPSERT / MERGE on the right key
            ↓
Check other UNIQUEs, NULL, concurrency, and version
~~~

**UNIQUE is the guardrail enforcing uniqueness; the conflict target is how a statement selects which guardrail handles conflicts; and the business rules decide what that guardrail must represent.**
