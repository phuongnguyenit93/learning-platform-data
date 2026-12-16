# Checking One-to-One, One-to-Many, and Many-to-Many Relationship Cardinality

## Learning Objectives

After this lesson, you will be able to:

1. Explain **relationship cardinality** and distinguish **one-to-one (1:1)**, **one-to-many (1:N)**, and **many-to-many (N:M)** relationships from the physical row count produced after a `JOIN`.
2. Properly interpret **minimum–maximum** constraints such as `0..1`, `1..1`, `0..N`, and `1..N`; identify which side is the parent object, which is the child, and whether a relationship is mandatory.
3. Detect **orphan foreign keys**, **NULL link keys**, **excess child records**, **missing required relationships**, **duplicate link pairs**, and **join fan-out**.
4. Design metric suites with clear denominators by **child row, parent object, and logical link pair**, avoiding wrong-grain `COUNT(*)` calculations.
5. Practice with **PostgreSQL**: `LEFT JOIN`, `GROUP BY`, `COUNT(child_id)`, `NOT EXISTS`, bridge table checks, FK/UNIQUE constraints, and group-level reconciliation.
6. Build an evaluator in **Java 17** using typed identifiers, accurately classify each defect, handle missing data, and record traceable outcomes.
7. Set SLOs, implement pipeline monitoring, distinguish temporally valid relationships, and concurrently control all six quality dimensions in **DATA_QUALITY**.

## 1. Why Does "Two Tables Can Join" Not Mean the Links Are Valid?

In the **DATA_QUALITY** module, quality checks must examine **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than stopping at format. In the **Referential Integrity** chapter, the question is not just "does the foreign key exist?" but also:

> **For a given entity at a defined point in time, how many relationships are permitted?**

For example, a sales system has:

- A customer may have **many orders**.
- Each order must belong to **exactly one customer**.
- A customer must have **exactly one verified identity profile**.
- A customer can carry **many classification tags**, and a tag can be attached to **many customers**.

If the database only enforces that `orders.customer_id` is an `INTEGER`, that does not prove the customer exists. If it only enforces that `profiles.profile_id` is unique, that does not prevent one customer from having **two profiles**. If a bridge table only has two foreign keys, that does not prevent **two rows with the same (customer, tag) pair**.

### 1.1. Three Levels of Relationship Control

| Level | Question | Typical Error |
|---|---|---|
| **Existence (referential)** | Does the child key point to an actually existing target? | `orders.customer_id = 'C99'` yet C99 does not exist |
| **Cardinality (multiplicity)** | Does each side have a link count within approved bounds? | C02 has 2 profiles in a 1:1 relationship |
| **Semantic and temporal** | Is the link to the right object type, same tenant, and effective at evaluation time? | Order in tenant T1 points to customer T2; expired mapping |

A standard FOREIGN KEY constraint handles **part of the existence level** well; it does not automatically verify minimum counts, business accuracy, same-tenant constraints, or historical effectiveness.

## 2. Concepts to Lock Down Before Testing

### 2.1. Grain Is the Unit of a Row

**Grain** describes what one row represents:

| Table | Illustrative Grain | Logical Key |
|---|---|---|
| `customers` | One row per current customer | `customer_id` |
| `customer_profiles` | One row per current version/profile | `profile_id`; constrained per `customer_id` |
| `orders` | One row per logical order | `order_id` |
| `tags` | One row per canonical tag | `tag_id` |
| `customer_tag_links` | One row per **logical customer–tag pair** | `(customer_id, tag_id)` |
| `order_events` | One row per order event | `event_id` |
| `customer_profiles_scd2` | One row per time-bounded version | `(customer_id, valid_from)` or surrogate with overlap checks |

If `orders` is an event log table rather than a current-state table, the same order ID appearing multiple times can be valid. **Do not apply the same uniqueness/cardinality query across different grains.**

### 2.2. Minimum and Maximum Cardinality

| Notation | Interpretation | Example |
|---|---|---|
| `0..1` | Zero or one | Customer may not have an optional profile yet |
| `1..1` | Exactly one | Every POSTED order must have one valid customer |
| `0..N` | Zero or more | Customer may not have placed any orders yet |
| `1..N` | At least one, no upper bound | Every finalized voucher set must have at least one line |
| `2..5` | Between two and five | An approval workflow requires 2–5 approvers |

**1:1, 1:N, and N:M only describe the high-level model.** For automated testing, minimum and maximum bounds must be specified **at both ends** along with applicability conditions.

For instance, "customer–profile is 1:1" does not tell us **whether a newly onboarded customer may lack a profile**. A `0..1` rule for a customer differs from `1..1` despite sharing the same maximum limit of one profile.

### 2.3. Namespace, Status, and Point in Time

Key constraints:

- `customer_id = '42'` in tenant T1 is not necessarily the same customer `42` in T2. The link key may need to be **`(tenant_id, customer_id)`**.
- Should deactivated profiles still be counted? When measuring current state, evaluate only effective **ACTIVE** records.
- Should an order tied to a merged customer switch to the canonical ID? There must be an **approved mapping rule**, never ad-hoc matching.
- May an event arriving before the customer catalog syncs **wait temporarily**? A cutoff/SLA and `PENDING` status are needed.

A record valid in today's snapshot may be **invalid at a historical point in time**, or vice versa. Always store the snapshot and the rule for selecting relationships at evaluation time.

## 3. One-to-One (1:1): Exactly One or At Most One?

Suppose the contract states that every **fully verified** customer must have exactly one current profile.

~~~mermaid
flowchart LR
    C["Customers\ncustomer_id"] -->|"1 : 1 (mandatory)"| P["Profiles\nprofile_id, customer_id"]
~~~

There are two distinct forms:

1. **At most one (`0..1`)**: each customer has 0 or 1 profile.
2. **Exactly one (`1..1`)**: each customer must have strictly 1 profile.

For customer C02 with **two profiles**, both forms yield **FAIL_MAX**. For C03 with no profile yet: `0..1` can **PASS**, whereas `1..1` is **FAIL_MIN**.

### 3.1. What PRIMARY KEY and UNIQUE Actually Guarantee

Consider the table:

~~~text
customer_profiles(
    profile_id   PRIMARY KEY,
    customer_id,
    ...
)
~~~

`PRIMARY KEY(profile_id)` only says **each profile row has a distinct technical ID**. It does not stop two profiles from sharing the same `customer_id`. If the business requires at most one current profile, you need a unique constraint or unique index scoped to **the current active scope** and corresponding data rules.

Even `UNIQUE(customer_id)` does not automatically ensure **every customer has a profile**: a customer with zero child rows remains valid under a unique constraint. Checking `1..1` requires **reconciliation from the parent side**.

### 3.2. Do Not Call Missing Profiles Relationship Errors Unless Mandatory

Under `0..1`, a customer without a profile is **permitted** and should not be treated as an incident. Under `1..1`, a customer missing a profile after the finalized cutoff is a **relationship completeness violation**.

If onboarding is incomplete, you can define an explicit applicability rule:

~~~text
IF customer.onboarding_status = VERIFIED
THEN active_profile_count MUST equal 1
ELSE rule result = NOT_APPLICABLE
~~~

The condition above is an example only; rely on actual product contracts rather than assuming all unverified customers are exempt.

## 4. One-to-Many (1:N): Many on One End, Exactly One on the Other

Customer–order model:

~~~mermaid
flowchart LR
    C["Customers"] -->|"1 : N"| O["Orders"]
~~~

This actually involves **two separate checks**:

- **From the customer side:** a customer may have **0, 1, or many orders** (`0..N`) if permitted by business rules.
- **From the order side:** each order must have **one active valid customer** (`1..1`) under the illustrative contract.

If an order has `customer_id = NULL`, it is **missing a reference**. If `customer_id = C99` yet C99 does not exist, it is an **orphan**. If a customer has no orders, that is **not an error** when the customer side is `0..N`.

### 4.1. Miscounting with LEFT JOIN

Here is an **error-prone** SQL query:

~~~sql
SELECT c.customer_id, COUNT(*) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id;
~~~

For a customer **with no orders**, `LEFT JOIN` still produces **one row** with NULLs in the `orders` columns. `COUNT(*)` therefore returns **1**, not 0.

The correct approach when `order_id` is a non-null key:

~~~sql
SELECT c.customer_id, COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id;
~~~

This is a foundational principle when measuring `0..N`, `1..N`, and `1..1` from the **parent side**.

### 4.2. Many Orders Do Not Mean Duplicate Customers

C01 having two orders O01 and O02 is valid in a `1:N` relationship. This is not a uniqueness defect in the orders table, because the two orders have distinct `order_id` values. Only when `orders_current` contains **two rows with the same logical order ID** is it a duplicate at the order grain.

## 5. Many-to-Many (N:M): Bridge Tables and Pair Uniqueness

A customer can have many tags; a tag can be assigned to many customers.

~~~mermaid
flowchart LR
    C["Customers"] --> L["CustomerTagLinks"]
    L --> T["Tags"]
~~~

In relational modeling, N:M is typically represented by a **bridge/junction table** with two foreign keys:

~~~text
customer_tag_links(
    link_id,
    customer_id,
    tag_id
)
~~~

A contract-compliant bridge table must check at least:

1. Does each link's `customer_id` reference a valid customer?
2. Does `tag_id` reference a valid tag?
3. Is a `(customer_id,tag_id)` pair stored **twice** when the grain permits only one pair?
4. Is there a mandatory rule requiring **at least one tag per customer** or **at least one customer per tag**?
5. If links have `valid_from/valid_to`, may a pair reappear across **non-overlapping** effective intervals?

**Two valid foreign keys are not enough to guarantee unique link pairs.** A table with 2 links sharing `(C02,T1)` still passes both FOREIGN KEYs.

### 5.1. Multiplicity When Joining N:M

Suppose customer C01 has two tags T1, T2 and three orders O01, O02, O08. Joining both at once:

~~~sql
SELECT *
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
JOIN customer_tag_links AS l
  ON l.customer_id = c.customer_id
WHERE c.customer_id = 'C01';
~~~

This produces **3 × 2 = 6 rows**. That is **join fan-out**, not six orders or six customer–tag links.

If you run `SUM(o.amount_vnd)` after the join, each of C01's orders is summed **twice**. To measure order totals by customer, aggregate orders at the order/customer grain before joining tags, or use `EXISTS` when you only need to filter customers with tags.

## 6. Running Example Dataset

The following examples use **four customers, four profiles, seven orders, three tags, and seven links**. This is illustrative data from a finalized snapshot using synthetic IDs only.

### 6.1. Customer Catalog

| customer_id | Notes |
|---|---|
| C01 | Has one profile, two orders |
| C02 | Has two profiles — violates at-most-one |
| C03 | Has no profile yet |
| C04 | Has one profile |

### 6.2. 1:1 Relationship: Profiles

| profile_id | customer_id |
|---|---|
| P01 | C01 |
| P02 | C02 |
| P03 | C02 |
| P04 | C04 |

Counts across **four customers**:

| customer_id | Current Profiles | Under `1..1` | Under `0..1` |
|---|---:|---|---|
| C01 | 1 | PASS | PASS |
| C02 | 2 | FAIL_MAX | FAIL_MAX |
| C03 | 0 | FAIL_MIN | PASS |
| C04 | 1 | PASS | PASS |

Results:

- **2/4 customers** satisfy **exactly one profile** = **50%**.
- **3/4 customers** satisfy **at most one profile** = **75%**.
- **1 customer missing** a profile under mandatory contract: C03.
- **1 customer exceeding maximum**: C02, **1 excess profile row**.
- All four profile rows reference real customers. **100% FK existence** yet the **1:1 relationship still fails**.

### 6.3. 1:N Relationship: Orders

| order_id | customer_id | Reference Status |
|---|---|---|
| O01 | C01 | VALID |
| O02 | C01 | VALID |
| O03 | C02 | VALID |
| O04 | C99 | ORPHAN — C99 does not exist |
| O05 | NULL | MISSING_FK |
| O06 | C03 | VALID |
| O07 | C04 | VALID |

Measurements:

- **7 orders** in scope.
- **5 orders** have an existing customer.
- **1 order has a non-NULL FK that is orphan** (O04).
- **1 order is missing an FK** (O05).
- If the relationship is mandatory, the share of orders with valid references = **5/7 ≈ 71.43%**.
- Among the **6 orders with a non-NULL FK**, the share pointing to an existing customer = **5/6 ≈ 83.33%**.
- From the customer side, valid order counts for C01, C02, C03, C04 are **2, 1, 1, 1** respectively.

These are **two different rates**: one measures both NULL and orphan defects across all orders, while the other covers only provided FKs. Never publish only 83.33% and conceal order O05 lacking a customer.

### 6.4. N:M Relationship: Customer–Tag

Tags: `T1`, `T2`, `T3`.

| link_id | customer_id | tag_id | Outcome |
|---|---|---|---|
| L01 | C01 | T1 | VALID_PAIR |
| L02 | C01 | T2 | VALID_PAIR |
| L03 | C02 | T1 | VALID_PAIR |
| L04 | C02 | T1 | DUPLICATE_PAIR |
| L05 | C99 | T2 | ORPHAN_CUSTOMER |
| L06 | C03 | T99 | ORPHAN_TAG |
| L07 | C04 | T3 | VALID_PAIR |

Across seven link rows:

- **4 distinct, valid logical pairs**: (C01,T1), (C01,T2), (C02,T1), (C04,T3).
- **1 excess duplicate-pair row**: L04.
- **2 orphan links**: L05 missing customer, L06 missing tag.
- Rate of accepted unique links with complete references = **4/7 ≈ 57.14%**.
- Among the **5 links with both ends existing**, accepted unique pairs are 4/5 = **80%**.

Never combine **4 unique pairs** with **5 links having both FKs** to infer accepted links: they measure at different levels. A link can satisfy both FKs yet still be a **duplicate pair**.

## 7. PostgreSQL Hands-On: Creating Tables and Data

The following statements run in PostgreSQL using **temporary tables**. They deliberately **omit business FKs/UNIQUE constraints on child/bridge tables** so learners can observe defective data that must be controlled. Only technical PRIMARY KEYs are kept per row.

~~~sql
CREATE TEMP TABLE dq_customers (
    customer_id TEXT PRIMARY KEY
);

CREATE TEMP TABLE dq_customer_profiles (
    profile_id TEXT PRIMARY KEY,
    customer_id TEXT
);

CREATE TEMP TABLE dq_orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT
);

CREATE TEMP TABLE dq_tags (
    tag_id TEXT PRIMARY KEY
);

CREATE TEMP TABLE dq_customer_tag_links (
    link_id TEXT PRIMARY KEY,
    customer_id TEXT,
    tag_id TEXT
);

INSERT INTO dq_customers VALUES
    ('C01'), ('C02'), ('C03'), ('C04');

INSERT INTO dq_customer_profiles VALUES
    ('P01','C01'),
    ('P02','C02'),
    ('P03','C02'),
    ('P04','C04');

INSERT INTO dq_orders VALUES
    ('O01','C01'),
    ('O02','C01'),
    ('O03','C02'),
    ('O04','C99'),
    ('O05',NULL),
    ('O06','C03'),
    ('O07','C04');

INSERT INTO dq_tags VALUES
    ('T1'), ('T2'), ('T3');

INSERT INTO dq_customer_tag_links VALUES
    ('L01','C01','T1'),
    ('L02','C01','T2'),
    ('L03','C02','T1'),
    ('L04','C02','T1'),
    ('L05','C99','T2'),
    ('L06','C03','T99'),
    ('L07','C04','T3');
~~~

**Scope:** all of the data above represents an illustrative snapshot. Real systems must fix `snapshot_id`, `as_of`, tenant/source, `ACTIVE` status, effective timestamps, and rule versions.

### 7.1. Pre-Check: Parent Table PK and Reference Keys

In this example, `dq_customers` and `dq_tags` have PRIMARY KEYs so a catalog ID cannot repeat. In real staging, if a parent catalog already has two rows with the same ID, joins can multiply child rows. **Check parent table grain and uniqueness before drawing conclusions about child table cardinality.**

Distinguishing error types:

- `customer_id IS NULL` on an order: missing FK, belonging to **completeness**.
- `customer_id='C99'`: FK present yet parent not found, belonging to **referential integrity**.
- Customer C02 has two profiles: exceeds **max cardinality**.
- Two `(C02,T1)` links: **pair uniqueness** defect in the bridge table.
- A non-NULL FK pointing to a matching customer ID in the **wrong tenant** could still pass if the join omits tenant. Use **composite keys with full namespaces**.

## 8. PostgreSQL: Checking One-to-One (1:1) Relationships

### 8.1. Counting Profiles per Customer

~~~sql
WITH profile_per_customer AS (
    SELECT
        c.customer_id,
        COUNT(p.profile_id) AS profile_count
    FROM dq_customers AS c
    LEFT JOIN dq_customer_profiles AS p
      ON p.customer_id = c.customer_id
    GROUP BY c.customer_id
)
SELECT
    customer_id,
    profile_count,
    CASE
      WHEN profile_count = 0 THEN 'FAIL_MIN_MANDATORY'
      WHEN profile_count = 1 THEN 'PASS'
      ELSE 'FAIL_MAX'
    END AS mandatory_one_to_one,
    CASE
      WHEN profile_count <= 1 THEN 'PASS'
      ELSE 'FAIL_MAX'
    END AS optional_one_to_one
FROM profile_per_customer
ORDER BY customer_id;
~~~

**Why `COUNT(p.profile_id)` instead of `COUNT(*)`?** C03 has no profile, yet `LEFT JOIN` still yields one left-side row; `COUNT(*)` would return 1 and falsely mark it PASS. `profile_id` is a non-null PRIMARY KEY, so `COUNT(p.profile_id)` accurately reflects the count of matched child rows.

### 8.2. Customer-Level Metrics and Excess Profile Count

Reusing the `profile_per_customer` CTE from Section 8.1:

~~~sql
SELECT
    COUNT(*) AS customers_evaluated,
    COUNT(*) FILTER (WHERE profile_count = 0)
        AS customers_without_profile,
    COUNT(*) FILTER (WHERE profile_count = 1)
        AS customers_with_exactly_one,
    COUNT(*) FILTER (WHERE profile_count > 1)
        AS customers_with_too_many,
    COALESCE(SUM(GREATEST(profile_count - 1, 0)), 0)
        AS excess_profile_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE profile_count = 1)
        / NULLIF(COUNT(*), 0), 2
    ) AS mandatory_one_to_one_pass_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE profile_count <= 1)
        / NULLIF(COUNT(*), 0), 2
    ) AS optional_one_to_one_pass_pct
FROM profile_per_customer;
~~~

Result: **4 customers**, **1** missing profile, **2** with exactly one, **1** exceeding limit, **1** excess profile, mandatory pass rate **50%**, optional **75%**.

**Count by customer**, not by profile ID. If 1 customer had 100 profiles, excess profile rows would be 99 while only **one customer** violated the max; the two metrics serve different purposes.

### 8.3. Finding Orphan Profiles in the Reverse Direction

Even when every customer has a profile, there may still be profiles not linked to any customer in the catalog.

~~~sql
SELECT
    p.profile_id,
    p.customer_id,
    CASE
      WHEN p.customer_id IS NULL THEN 'MISSING_CUSTOMER_FK'
      WHEN c.customer_id IS NULL THEN 'ORPHAN_PROFILE'
      ELSE 'VALID_REFERENCE'
    END AS reference_result
FROM dq_customer_profiles AS p
LEFT JOIN dq_customers AS c
  ON c.customer_id = p.customer_id
ORDER BY p.profile_id;
~~~

Sample data: **all four profiles have valid FKs**. That **does not prove the 1:1 relationship passes**: C02 still has 2 profiles and C03 still lacks its mandatory profile.

## 9. PostgreSQL: Checking One-to-Many (1:N) Relationships

### 9.1. Checking Whether Every Order Has a Valid Customer

~~~sql
SELECT
    o.order_id,
    o.customer_id,
    CASE
      WHEN o.customer_id IS NULL
        OR BTRIM(o.customer_id) = ''
        THEN 'MISSING_FK'
      WHEN c.customer_id IS NULL
        THEN 'ORPHAN_FK'
      ELSE 'VALID_FK'
    END AS reference_result
FROM dq_orders AS o
LEFT JOIN dq_customers AS c
  ON c.customer_id = o.customer_id
ORDER BY o.order_id;
~~~

Results: O01, O02, O03, O06, O07 **VALID_FK**; O04 **ORPHAN_FK**; O05 **MISSING_FK**.

If an FK is nullable (optional relationship), `MISSING_FK` may become **PASS_OPTIONAL_UNLINKED** instead of a violation. Errors must be classified **after knowing the minimum policy**.

### 9.2. Child-Row Validity Rates

~~~sql
WITH evaluated AS (
    SELECT
        o.order_id,
        o.customer_id,
        CASE
          WHEN o.customer_id IS NULL
            OR BTRIM(o.customer_id) = ''
            THEN 'MISSING_FK'
          WHEN c.customer_id IS NULL
            THEN 'ORPHAN_FK'
          ELSE 'VALID_FK'
        END AS result_code
    FROM dq_orders AS o
    LEFT JOIN dq_customers AS c
      ON c.customer_id = o.customer_id
)
SELECT
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (WHERE result_code = 'VALID_FK')
        AS valid_orders,
    COUNT(*) FILTER (WHERE result_code = 'MISSING_FK')
        AS missing_fk_orders,
    COUNT(*) FILTER (WHERE result_code = 'ORPHAN_FK')
        AS orphan_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE result_code = 'VALID_FK')
        / NULLIF(COUNT(*), 0), 2
    ) AS mandatory_reference_pass_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE result_code = 'VALID_FK')
        / NULLIF(COUNT(*) FILTER (
            WHERE result_code IN ('VALID_FK', 'ORPHAN_FK')
        ), 0), 2
    ) AS reference_exists_among_provided_pct
FROM evaluated;
~~~

Results: `total_orders=7`, `valid_orders=5`, `missing_fk_orders=1`, `orphan_orders=1`, **mandatory pass = 71.43%**, **exists among provided = 83.33%**.

Never restrict the denominator to only joined orders, because doing so **drops all orphan orders from the measurement**.

### 9.3. Counting Valid Orders per Customer

~~~sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS valid_orders
FROM dq_customers AS c
LEFT JOIN dq_orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
~~~

Expected: C01 → 2; C02, C03, C04 → 1. If the parent-side rule is `0..N`, all are valid even for customers with zero orders. If the rule is `1..N`, check:

~~~sql
WITH order_per_customer AS (
    SELECT c.customer_id, COUNT(o.order_id) AS n_orders
    FROM dq_customers AS c
    LEFT JOIN dq_orders AS o
      ON o.customer_id = c.customer_id
    GROUP BY c.customer_id
)
SELECT customer_id, n_orders
FROM order_per_customer
WHERE n_orders < 1;
~~~

In the sample dataset, no customer is missing an order. Yet that **does not make O04/O05 valid**: parent→child and child→parent are two distinct measurements.

### 9.4. Why Can a JOIN Skew Counts?

If `customers` has duplicate business keys, one order can match **two customer rows**, inflating `COUNT(o.order_id)` after the join. Therefore, the step prior to measuring 1:N is verifying **parent key uniqueness** and proper namespace.

For multi-tenant tables, join on both `tenant_id` and `customer_id` if the parent key is composite. Matching on `customer_id` alone can pick up a customer **from the wrong tenant** and produce a false PASS.

## 10. PostgreSQL: Checking Many-to-Many (N:M) Relationships

### 10.1. Classifying Errors on Both Ends of a Link

~~~sql
WITH refs AS (
    SELECT
        l.link_id,
        l.customer_id,
        l.tag_id,
        c.customer_id IS NOT NULL AS customer_exists,
        t.tag_id IS NOT NULL AS tag_exists
    FROM dq_customer_tag_links AS l
    LEFT JOIN dq_customers AS c
      ON c.customer_id = l.customer_id
    LEFT JOIN dq_tags AS t
      ON t.tag_id = l.tag_id
)
SELECT
    link_id, customer_id, tag_id,
    customer_exists, tag_exists,
    CASE
      WHEN customer_id IS NULL OR BTRIM(customer_id) = ''
        THEN 'MISSING_CUSTOMER_FK'
      WHEN tag_id IS NULL OR BTRIM(tag_id) = ''
        THEN 'MISSING_TAG_FK'
      WHEN NOT customer_exists THEN 'ORPHAN_CUSTOMER'
      WHEN NOT tag_exists THEN 'ORPHAN_TAG'
      ELSE 'BOTH_REFERENCES_VALID'
    END AS reference_result
FROM refs
ORDER BY link_id;
~~~

L05 → `ORPHAN_CUSTOMER`; L06 → `ORPHAN_TAG`; L01–L04 and L07 have **both ends valid**. In real systems, a link may miss both ends: if **complete error reporting** is needed, store separate flags per side alongside the prioritized `reference_result`.

### 10.2. Counting Duplicate Pairs at the Bridge Grain

~~~sql
SELECT
    l.customer_id,
    l.tag_id,
    COUNT(*) AS copies
FROM dq_customer_tag_links AS l
JOIN dq_customers AS c
  ON c.customer_id = l.customer_id
JOIN dq_tags AS t
  ON t.tag_id = l.tag_id
GROUP BY l.customer_id, l.tag_id
HAVING COUNT(*) > 1
ORDER BY copies DESC, l.customer_id, l.tag_id;
~~~

Single result: **(C02,T1) appears 2 times**.

The query uses `JOIN` solely to focus on **pairs whose both ends are valid**. Orphan links **must not disappear from overall checks**; they must be reported by the Section 10.1 query and the aggregate metrics below.

### 10.3. Aggregating Valid Links, Defective Links, and Distinct Pairs

~~~sql
WITH annotated AS (
    SELECT
        l.link_id, l.customer_id, l.tag_id,
        (c.customer_id IS NOT NULL AND t.tag_id IS NOT NULL)
            AS both_exist,
        (c.customer_id IS NULL) AS orphan_customer,
        (t.tag_id IS NULL) AS orphan_tag
    FROM dq_customer_tag_links AS l
    LEFT JOIN dq_customers AS c
      ON c.customer_id = l.customer_id
    LEFT JOIN dq_tags AS t
      ON t.tag_id = l.tag_id
),
numbered AS (
    SELECT
        a.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id, tag_id
            ORDER BY link_id
        ) AS pair_occurrence
    FROM annotated AS a
)
SELECT
    COUNT(*) AS raw_links,
    COUNT(*) FILTER (WHERE both_exist)
        AS links_with_both_references,
    COUNT(*) FILTER (WHERE orphan_customer)
        AS links_with_orphan_customer,
    COUNT(*) FILTER (WHERE orphan_tag)
        AS links_with_orphan_tag,
    COUNT(*) FILTER (
        WHERE both_exist AND pair_occurrence = 1
    ) AS accepted_unique_pairs,
    COUNT(*) FILTER (
        WHERE both_exist AND pair_occurrence > 1
    ) AS duplicate_extra_links,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE both_exist AND pair_occurrence = 1
        ) / NULLIF(COUNT(*), 0), 2
    ) AS accepted_unique_link_pct
FROM numbered;
~~~

With the sample data:

~~~text
raw_links                  = 7
links_with_both_references = 5
links_with_orphan_customer = 1
links_with_orphan_tag      = 1
accepted_unique_pairs      = 4
duplicate_extra_links      = 1
accepted_unique_link_pct   = 57.14
~~~

**Technical note:** `ROW_NUMBER()` is only used to **count excess rows** for each logical pair, not to silently delete links or decide which link ID is right. If link records carry differing statuses or attributes, examine **version, effective time, and authoritative source**. The example assumes unversioned relationships: each pair may exist only once per snapshot.

To measure the number of **duplicate pair groups** instead of excess rows, run `GROUP BY customer_id,tag_id HAVING COUNT(*)>1` over the valid-both-ends set. Those two metrics can diverge sharply: a pair repeated 100 times is **1 defective group yet 99 excess rows**.

### 10.4. Relationship Coverage from Each End

To find how many **distinct valid** tags each customer has, start from pairs with orphans and duplicates removed, then group by customer:

~~~sql
WITH valid_pairs AS (
    SELECT DISTINCT
        l.customer_id, l.tag_id
    FROM dq_customer_tag_links AS l
    JOIN dq_customers AS c
      ON c.customer_id = l.customer_id
    JOIN dq_tags AS t
      ON t.tag_id = l.tag_id
)
SELECT
    c.customer_id,
    COUNT(v.tag_id) AS distinct_valid_tags
FROM dq_customers AS c
LEFT JOIN valid_pairs AS v
  ON v.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
~~~

Expected: C01 → 2; C02 → 1; C03 → 0; C04 → 1. C03 has one link to nonexistent tag T99, so C03's valid tag count is **0**.

If every VERIFIED customer must have at least one tag, C03 violates the minimum condition. If only `0..N` is required, C03 having 0 valid tags is **permitted**, yet link L06 remains an **orphan requiring remediation**.

## 11. Designing Database Constraints to Prevent Defects

In production systems, combine **data quality checks** with constraints/transactions. Their roles differ:

- **Prevention:** block new data from violating fundamental conditions.
- **Detection and reconciliation:** uncover historical defects, bad upstream loads, cross-table/version violations, or missing mandatory relationships.

### 11.1. 1:1 Using Foreign Key and UNIQUE

A design enforcing **at most one profile per customer**:

~~~sql
CREATE TABLE customers_checked (
    customer_id TEXT PRIMARY KEY
);

CREATE TABLE profiles_checked (
    profile_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL UNIQUE,
    CONSTRAINT fk_profile_customer
      FOREIGN KEY (customer_id)
      REFERENCES customers_checked(customer_id)
);
~~~

Both `NOT NULL` and `UNIQUE` ensure each profile references **one** customer and **two profiles cannot share a customer**; the FK ensures the customer exists.

However, this **does not guarantee every customer has at least one profile**. A `1..1` rule from customer→profile still needs transactional workflows, deferred/reconciliation checks, or appropriate business-state design.

For an **optional** profile, the NULL policy needs separate review. Here the FK is mandatory on the profile record: every profile must have a customer; that **does not** force every customer to have a profile.

### 11.2. 1:N Using FK on the "Many" Table

~~~sql
CREATE TABLE orders_checked (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    CONSTRAINT fk_order_customer
      FOREIGN KEY (customer_id)
      REFERENCES customers_checked(customer_id)
);
~~~

A customer may appear in **many orders**, so **do not** add `UNIQUE(customer_id)` on orders when the relationship is 1:N. Adding UNIQUE erroneously turns the relationship into 1:1 and rejects the second valid order.

The FK on orders prevents orphans at DB check time, yet **does not** require every customer to have at least one order. Enforcing `1..N` from customer→orders requires status- and time-based rules (e.g., finalized voucher sets must have at least one line), typically checked **beyond a single FOREIGN KEY**.

### 11.3. N:M Using a Bridge with Two FKs and a UNIQUE Pair

~~~sql
CREATE TABLE tags_checked (
    tag_id TEXT PRIMARY KEY
);

CREATE TABLE customer_tag_links_checked (
    link_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id TEXT NOT NULL
        REFERENCES customers_checked(customer_id),
    tag_id TEXT NOT NULL
        REFERENCES tags_checked(tag_id),
    CONSTRAINT uq_customer_tag
        UNIQUE (customer_id, tag_id)
);
~~~

This design prevents:

- Links missing customer or tag.
- Links referencing nonexistent customers or tags.
- Two links with the same **customer–tag pair** in the table.

Yet it does not enforce **every customer having a tag**, does not verify a link is business-accurate, and does not yet solve cases where links have multiple **temporal versions**.

### 11.4. When Constraints Are Not Enough

- **Multi-tenant:** if the key is `(tenant_id,customer_id)`, FKs and UNIQUEs must include tenant in the proper scope.
- **Soft delete:** an FK can still point to a disabled parent row; a "parent ACTIVE" rule needs extra checking.
- **SCD Type 2:** an FK pointing to an existing ID does not mean the ID was effective **at event time**.
- **Temporal overlap:** two distinct mapping rows can still be effective concurrently; interval checks and appropriate constraints are required.
- **Sync wait:** landing data may temporarily allow orphans for a short window; the normalized layer needs deadlines/cutoffs and quarantine decisions.

Do not disable FKs on curated target tables just to "let the pipeline pass" without an approved alternative control process.

## 12. Temporal Cardinality: Same Key, Different Versions

A very easy mistake to overlook is joining a historical dimension onto facts without using **effective time**.

Suppose the same customer C01 has two versions:

~~~text
customer_sk | customer_id | valid_from | valid_to
101         | C01         | 2026-01-01 | 2026-06-01
102         | C01         | 2026-06-01 | NULL
~~~

Under the interval **[valid_from,valid_to)**, an event on Feb 10, 2026 must match **only version 101**. Joining on `customer_id` alone causes that event to match **both versions**, duplicating the fact.

### 12.1. Joining by Effective Time

~~~sql
-- Illustrative for pre-existing fact_events and customer_dim_scd2,
-- not the temp tables from Section 7:
SELECT
    f.event_id,
    f.customer_id,
    d.customer_sk
FROM fact_events AS f
LEFT JOIN customer_dim_scd2 AS d
  ON d.customer_id = f.customer_id
 AND f.event_at >= d.valid_from
 AND (
      d.valid_to IS NULL
      OR f.event_at < d.valid_to
 );
~~~

You still must check that **each fact matches at most one version**. If the dimension has overlapping effective intervals, even a proper as-of join returns multiple rows.

### 12.2. Checking Version Overlaps

~~~sql
SELECT
    a.customer_id,
    a.customer_sk AS first_version,
    b.customer_sk AS second_version
FROM customer_dim_scd2 AS a
JOIN customer_dim_scd2 AS b
  ON b.customer_id = a.customer_id
 AND b.customer_sk > a.customer_sk
 AND a.valid_from < COALESCE(
      b.valid_to, 'infinity'::timestamptz
 )
 AND b.valid_from < COALESCE(
      a.valid_to, 'infinity'::timestamptz
 );
~~~

If rows are returned, two versions of the same customer are **concurrently effective** over an interval, breaking cardinality when facts need strictly one dimension version. Fix the dimension's source/transaction quality—never "patch" it with `SELECT DISTINCT` after the join.

### 12.3. When a Parent Is Deleted or Re-keyed

If a customer has been merged into another canonical ID:

- Does the contract allow historical orders to keep pointing to the old source ID?
- Is there a VERIFIED crosswalk with matching effective time for joining?
- Must new links wait for master-data mapping?
- Which reports/permissions are affected when IDs change?

Never merge two customers based on similar names just to eliminate orphans; deciding whether two records represent **the same entity** belongs to identity resolution and accuracy checks, not mere technical joins.

## 13. Distinguishing Link Defects from Multi-Row JOINs

**Source data cardinality** and **query result row count** are not synonymous. Clean tables with valid 1:N and N:M relationships can still produce local Cartesian products when joining multiple child sets simultaneously.

### 13.1. Example: 1:N Combined with 1:N

A customer has two orders and two tags. Joining both:

~~~sql
SELECT
    c.customer_id,
    o.order_id,
    l.tag_id
FROM dq_customers AS c
JOIN dq_orders AS o
  ON o.customer_id = c.customer_id
JOIN dq_customer_tag_links AS l
  ON l.customer_id = c.customer_id
WHERE c.customer_id = 'C01';
~~~

C01 has O01/O02 and T1/T2, returning **four rows**. Taking `COUNT(*)` and calling it "order count" or "tag count" is wrong. To count orders, query orders at the order grain. To count customer–tag pairs, first deduplicate bridge pairs according to rules.

### 13.2. When Filtering for Relationship Existence, Use EXISTS

~~~sql
SELECT
    o.order_id, o.customer_id
FROM dq_orders AS o
WHERE EXISTS (
    SELECT 1
    FROM dq_customer_tag_links AS l
    JOIN dq_tags AS t
      ON t.tag_id = l.tag_id
    WHERE l.customer_id = o.customer_id
      AND l.tag_id = 'T1'
);
~~~

`EXISTS` returns each order **once** when the filter condition is met, even if the bridge has two `(C02,T1)` links. That helps business queries, yet **does not replace duplicate checks on the bridge**; defect L04 must still be caught by a separate control.

### 13.3. COUNT(DISTINCT) Does Not Fix Every Defect

For example, `SUM(DISTINCT amount_vnd)` is not a cure for double counting when two valid orders share the same amount: it will only sum one of them. `COUNT(DISTINCT order_id)` can measure orders after a join if grain and keys are sound, yet it does not resolve foreign key errors, duplicate bridge pairs, or inflated monetary sums.

The right approach: **establish grain, verify input uniqueness, aggregate before joining or use EXISTS**, and track row counts before and after every critical join.

## 14. Java 17: Evaluating 1:1, 1:N, and N:M by Logical Key

The code below uses Java 17 and the exact dataset from Section 6. The goal is not to "auto-fix data," but to **count and classify defects** according to policy.

~~~java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class RelationshipCardinalityEvaluator {

    record Customer(String id) {}
    record Profile(String id, String customerId) {}
    record Order(String id, String customerId) {}
    record Tag(String id) {}
    record Link(String id, String customerId, String tagId) {}
    record Pair(String customerId, String tagId) {}

    static boolean provided(String value) {
        return value != null && !value.isBlank();
    }

    static <T> void requireUnique(Set<T> keys, T value) {
        if (value == null || !keys.add(value)) {
            throw new IllegalArgumentException(
                "Missing or duplicate identity: " + value);
        }
    }

    public static void main(String[] args) {
        List<Customer> customers = List.of(
            new Customer("C01"), new Customer("C02"),
            new Customer("C03"), new Customer("C04")
        );
        List<Profile> profiles = List.of(
            new Profile("P01","C01"),
            new Profile("P02","C02"),
            new Profile("P03","C02"),
            new Profile("P04","C04")
        );
        List<Order> orders = List.of(
            new Order("O01","C01"),
            new Order("O02","C01"),
            new Order("O03","C02"),
            new Order("O04","C99"),
            new Order("O05",null),
            new Order("O06","C03"),
            new Order("O07","C04")
        );
        List<Tag> tags = List.of(
            new Tag("T1"), new Tag("T2"), new Tag("T3")
        );
        List<Link> links = List.of(
            new Link("L01","C01","T1"),
            new Link("L02","C01","T2"),
            new Link("L03","C02","T1"),
            new Link("L04","C02","T1"),
            new Link("L05","C99","T2"),
            new Link("L06","C03","T99"),
            new Link("L07","C04","T3")
        );

        // Validate identity grain of parent tables.
        Set<String> customerIds = new HashSet<>();
        for (Customer c : customers) {
            requireUnique(customerIds, c.id());
        }
        Set<String> tagIds = new HashSet<>();
        for (Tag t : tags) {
            requireUnique(tagIds, t.id());
        }

        // 1:1: count each profile against its referenced customer.
        Map<String, Integer> profileCounts = new HashMap<>();
        int orphanProfiles = 0;
        Set<String> profileIds = new HashSet<>();
        for (Profile p : profiles) {
            requireUnique(profileIds, p.id());
            if (!provided(p.customerId())
                    || !customerIds.contains(p.customerId())) {
                orphanProfiles++;
                continue;
            }
            profileCounts.merge(p.customerId(), 1, Integer::sum);
        }
        int exactlyOne = 0;
        int withoutProfile = 0;
        int tooManyProfiles = 0;
        int extraProfileRows = 0;
        for (String customer : customerIds) {
            int count = profileCounts.getOrDefault(customer, 0);
            if (count == 0) withoutProfile++;
            else if (count == 1) exactlyOne++;
            else {
                tooManyProfiles++;
                extraProfileRows += count - 1;
            }
        }

        // 1:N: every order must point to one existing customer.
        int validOrders = 0;
        int missingCustomerFk = 0;
        int orphanOrders = 0;
        Map<String, Integer> ordersPerCustomer = new HashMap<>();
        Set<String> orderIds = new HashSet<>();
        for (Order o : orders) {
            requireUnique(orderIds, o.id());
            if (!provided(o.customerId())) {
                missingCustomerFk++;
            } else if (!customerIds.contains(o.customerId())) {
                orphanOrders++;
            } else {
                validOrders++;
                ordersPerCustomer.merge(
                    o.customerId(), 1, Integer::sum);
            }
        }

        // N:M: validate both references, then count distinct pairs.
        Set<Pair> validPairs = new HashSet<>();
        Set<String> linkIds = new HashSet<>();
        int orphanLinkCustomer = 0;
        int orphanLinkTag = 0;
        int duplicatePairRows = 0;
        for (Link link : links) {
            requireUnique(linkIds, link.id());
            boolean customerExists = provided(link.customerId())
                    && customerIds.contains(link.customerId());
            boolean tagExists = provided(link.tagId())
                    && tagIds.contains(link.tagId());

            if (!customerExists) orphanLinkCustomer++;
            if (!tagExists) orphanLinkTag++;
            if (!customerExists || !tagExists) continue;

            Pair pair = new Pair(
                link.customerId(), link.tagId());
            if (!validPairs.add(pair)) {
                duplicatePairRows++;
            }
        }

        System.out.printf(
            "1:1 exactlyOne=%d missing=%d tooMany=%d extra=%d"
                + " orphanProfiles=%d%n",
            exactlyOne, withoutProfile, tooManyProfiles,
            extraProfileRows, orphanProfiles
        );
        System.out.printf(
            "1:N validOrders=%d missingFk=%d orphan=%d%n",
            validOrders, missingCustomerFk, orphanOrders
        );
        System.out.println("Orders per customer: "
                + ordersPerCustomer);
        System.out.printf(
            "N:M distinctValidPairs=%d extraDuplicates=%d"
                + " orphanCustomers=%d orphanTags=%d%n",
            validPairs.size(), duplicatePairRows,
            orphanLinkCustomer, orphanLinkTag
        );
    }
}
~~~

Logical output:

~~~text
1:1 exactlyOne=2 missing=1 tooMany=1 extra=1 orphanProfiles=0
1:N validOrders=5 missingFk=1 orphan=1
Orders per customer: {C01=2, C02=1, C03=1, C04=1}
N:M distinctValidPairs=4 extraDuplicates=1 orphanCustomers=1 orphanTags=1
~~~

Iteration order of `HashMap` elements is not guaranteed; the **counts** are what matter for comparison.

### 14.1. What the Java Example Guarantees

- Parent keys (`customer_id`/tag) and individual child/bridge row IDs cannot be duplicated in the input lists.
- Counts **each customer** exactly once in the 1:1 check; duplicate profiles do not "split" one customer into two.
- Does not call NULL orders orphans: **missing FK** and **dangling FK** are distinct error categories.
- Separates **both ends** of N:M links; if a link fails on both ends, both error counters increment.
- Bridge pair keys use `record Pair`, avoiding delimiter-based string concatenation collisions.
- Does not treat unique `link_id` as proof of unique `(customer_id, tag_id)` pairs.

### 14.2. Limitations in Production

- Data is loaded into RAM, unsuitable for tables with hundreds of millions of rows; use SQL or stateful stream processors with checkpoints and key-based partitioning.
- The example lacks `tenant_id`, `valid_from`, and ACTIVE/DELETED statuses. If present, add them to **grain, scope, and effective conditions**.
- `provided()` uses `isBlank()` to detect missing values; it does not normalize codes. If the source treats `"C01"` as different from `"c01"`, code must respect that policy.
- Matching ID strings does not prove mapping to **the right real-world entity**; verify **accuracy** against the authoritative source.
- Does not control concurrent writes: use DB constraints/transactions for prevention, and DQ metrics for reconciliation.
- When source manifests are missing or snapshots are not final, counts may omit **entire object sets** and should report `UNKNOWN`/provisional rather than PASS.

## 15. Measuring Metrics: Is the Denominator Parent, Child, or Link Pair?

A common pitfall is publishing a metric like `relationship_quality = 99%` without stating whether the rate is over **customers**, **orders**, **profiles**, or **links**. Name metrics and denominators explicitly.

### 15.1. Metrics for 1:1

Let \(P\) be the number of eligible parent objects, and \(n_i\) the number of valid current profiles linked to parent \(i\).

\[
\operatorname{ExactlyOnePassRate}
=\frac{|\{i:n_i=1\}|}{P}.
\]

\[
\operatorname{AtMostOnePassRate}
=\frac{|\{i:n_i\le1\}|}{P}.
\]

\[
\operatorname{ExcessProfileRows}
=\sum_i \max(n_i-1,0).
\]

In the example: `P=4`, exactly-one = **2/4 = 50%**, at-most-one = **3/4 = 75%**, excess profile rows = **1**.

**Remember to measure orphan profiles separately**, since \(n_i\) only counts profiles successfully matched to a parent.

### 15.2. Metrics for 1:N

Let \(O\) be the number of eligible orders, and \(V\) the number of orders with an FK and a valid parent:

\[
\operatorname{MandatoryParentReferenceRate}
=\frac{V}{O}.
\]

Example: **5/7 ≈ 71.43%**. Using only orders with a non-null FK, **5/6 ≈ 83.33%** is **reference-exists-among-provided**, a secondary metric with a different denominator.

For customers required to have at least one order, measure **parents**:

\[
\operatorname{ParentMinOnePassRate}
=\frac{|\{c:\text{valid order count}(c)\ge1\}|}
{\text{number of customers required to have orders}}.
\]

Do not mix order-level rates with customer-level rates.

### 15.3. Metrics for N:M

Let:

- \(R\): number of physical link rows in the snapshot.
- \(B\): number of link rows with both ends referencing valid targets.
- \(U\): number of distinct logical pairs in set \(B\).
- \(E=B-U\): number of excess links from duplicate pairs, if the contract allows one pair per snapshot.

When denominators are positive:

\[
\operatorname{BothReferencesValid}=\frac{B}{R};
\qquad
\operatorname{AcceptedUniqueLinkRate}=\frac{U}{R};
\qquad
\operatorname{ExtraPairRate}=\frac{E}{B}.
\]

For the example: \(R=7\), \(B=5\), \(U=4\), \(E=1\). Results are **71.43%**, **57.14%**, and **20%** respectively.

**The count of defective links is not always the sum of per-defect columns** if a single link lacks both customer and tag. Distinguish **distinct violating rows** from **per-rule violation counts**.

### 15.4. Zero Denominators

If there are zero customers or orders in the period's scope:

- For 1:1, a rate with denominator `P=0` is **NO_DATA / NOT_APPLICABLE** per contract, never defaulted to 100%.
- For 1:N, `O=0` may be normal during inactive windows or indicate lost source events. Check **manifests/heartbeats**.
- For N:M, `R=0` does not prove every mandatory object has links; check from the parent side and expected relationship sets.

If the authoritative source is not final or both sides' snapshots lack matching cutoffs, mark **UNKNOWN / PROVISIONAL** and re-evaluate once evidence is sufficient.

## 16. Temporal Referential Integrity and Streaming Data

### 16.1. Out-of-Order Data Arrival

An order can appear in raw storage minutes before its corresponding customer due to two independent ingestion sources. Checked immediately, the order looks like a **temporary** orphan. The solution is not always to ignore it:

1. Record `first_seen_at`, source, business key, and sync acceptance deadline.
2. Classify as `PENDING_REFERENCE` during the approved window.
3. Reconcile again after the watermark/manifest finalizes.
4. If still missing a parent past the deadline, classify `FAIL_ORPHAN` and handle by risk level.
5. If the parent arrives past deadline, referential coverage at the later cutoff may improve, yet **sync timeliness** has already been breached.

Never replace missing parents with a dummy "UNKNOWN" customer and treat it as a valid shared entity.

### 16.2. Soft Deletes and Link Permissions

An FK may reference a customer that **still physically exists** yet is `DELETED` or `INACTIVE`. Depending on the contract:

- Historical orders may be allowed to point to no-longer-active customers.
- Newly created orders may be forbidden from pointing to disabled customers.
- Data retention policies may require erasing/anonymizing certain attributes while preserving legal traceability keys.

Hence distinguish **FK_EXISTS** from **BUSINESS_REFERENCE_ALLOWED_AT_TIME**. Never rely solely on `REFERENCES customer(id)` to conclude validity across all semantics.

### 16.3. Status-Dependent Limits

For example, a `DRAFT` invoice may have zero line items; an `ISSUED` invoice must have at least one line and line sums matching the invoice total:

~~~text
IF invoice.status = ISSUED
THEN COUNT(valid_invoice_lines) >= 1
AND SUM(line_amount) = invoice.total_amount
~~~

This coordinates **cardinality, completeness, and accuracy**. Explicitly state issuance timing and snapshot in the rule so draft invoices are not flagged as errors.

## 17. Monitoring, SLOs, and Remediation Workflows

### 17.1. Recommended Metrics

| Metric | Grain / Denominator | Purpose |
|---|---|---|
| `mandatory_1to1_pass_rate` | Eligible customers | Counts exactly one profile |
| `optional_1to1_pass_rate` | Eligible customers | At most one profile |
| `missing_required_child_count` | Eligible customers/invoices | Detects minimum-count gaps |
| `excess_child_rows` | Child rows exceeding max | Quantifies excess |
| `mandatory_fk_pass_rate` | Child rows/orders | Measures required parent references |
| `orphan_fk_count` | Child rows with FK | Detects nonexistent references |
| `missing_fk_count` | In-scope child rows | Detects missing FK columns |
| `valid_bridge_pair_count` | Distinct link pairs | Count of trusted N:M relationships |
| `duplicate_bridge_pair_groups` | Logical pair groups | Detects duplicate pairs |
| `duplicate_bridge_extra_rows` | Excess link rows | Quantifies fan-out |
| `bridge_orphan_by_side` | Link rows | Separates customer-side vs. tag-side failures |
| `reference_pending_age_p95` | Pending events | Synchronization lag |
| `stage_join_multiplier` | Rows before/after JOIN | Detects abnormal row inflation |
| `unverifiable_reference_count` | Rows missing catalog/authoritative source | Prevents calling UNKNOWN a PASS |

Dashboards should slice by **source, tenant, partition, status, business date, relationship type, and owner**. High-cardinality IDs belong in access-controlled logs/traces, **not** as metric labels en masse.

### 17.2. Sample SLOs / Guardrails

An illustrative policy:

- **100% of POSTED orders** have a valid customer reference at transaction time, once the agreed sync grace window expires.
- **100% of VERIFIED customers** have exactly one ACTIVE profile after onboarding.
- **0 duplicate ACTIVE (customer,tag) pairs** in a final snapshot.
- **0 orphan FKs** in critical settlement tables; if present, hold publication or quarantine with traceability.

These are **illustrative targets**, not universal thresholds for every business. `0..N` may be permitted for tags, or profiles may be optional for other customer segments. Every guardrail needs **applicability conditions, cutoff, scope, impact level, owner, and action**.

### 17.3. Response Workflow on Violation Detection

1. **Verify the model:** 1:1, 1:N, or N:M; min and max on **both ends**; grain and status conditions.
2. **Check authoritative sources:** are parent/child snapshots synced? Are manifests and mapping versions trustworthy?
3. **Classify the defect:** NULL FK, orphan, missing required child, max exceeded, duplicate pair, wrong tenant, or expired reference.
4. **Extract affected IDs:** `parent_id`, `child_id`, `link_id`, actual link counts, conditions, timestamps.
5. **Investigate root cause:** out-of-order ingest, retry/backfill, duplicate keys, CDC, soft delete, SCD2 overlap, ETL join fan-out.
6. **Choose evidence-based remediation:** wait with deadline, restore parent, fix mapping, idempotent deduplication, or quarantine. Never invent dummy parents just to clear orphans.
7. **Re-measure both directions:** child→parent and parent→child, bridge uniqueness, and downstream KPIs; confirm no data loss.
8. **Preserve history:** run ID, snapshot, rule version, before/after results, owner, approvals, and republish timestamp.

Technical outcomes can be `PASS`, `FAIL`, `UNKNOWN`, `NOT_APPLICABLE`; business dispositions such as `HOLD_PUBLISH`, `QUARANTINE`, or `ALERT_ONLY` should be stored separately. A rule not applicable to new customers **must not automatically count as PASS**.

### 17.4. Sample Control Outcome

~~~text
rule_id: DQ-REL-CUSTOMER-PROFILE-01
rule_version: 1
relationship_type: ONE_TO_ONE
parent_dataset: customers
child_dataset: customer_profiles
scope: VERIFIED_ACTIVE
snapshot_id: snap-20261210-0200
parent_id: C02
expected_min_links: 1
expected_max_links: 1
observed_valid_links: 2
result: FAIL
reason_code: EXCESS_ACTIVE_PROFILES
affected_child_ids: [P02, P03]
owner: Customer Master Data Owner
disposition: INVESTIGATE_AND_HOLD
~~~

The record above uses synthetic IDs only. In production, do not place sensitive identifiers or personal data in unprivileged logs or monitoring tables.

## 18. Common Mistakes

| Mistake | Why Is It Wrong? | How to Fix |
|---|---|---|
| Using `COUNT(*)` after `LEFT JOIN` | Customers with zero children still yield one row | Use `COUNT(child_pk)` |
| Concluding 1:1 from profile PK alone | Row PK does not limit profiles per customer | `UNIQUE(customer_id)` in proper scope and reconcile from parent |
| Checking only child→parent FKs | Misses parents lacking mandatory children | Count backwards from parent and apply min/max |
| Counting `COUNT(DISTINCT customer_id)` after join | Does not show which children are orphan or duplicate | Measure at proper grain and extract exceptions |
| Using `INNER JOIN` to compute valid FK rates | Orphans/NULLs are dropped from denominator | Start from expected child set, `LEFT JOIN` |
| Allowing only one order per customer in 1:N | Wrongly turns it into 1:1 | Let customers have many orders; FK on orders |
| Assuming two FKs prevent bridge duplicates | Two links with the same pair still reference valid parents | `UNIQUE(customer_id,tag_id)` in proper scope |
| Treating `COUNT(*)` after joining tags as order count | N:M relationships multiply rows | Aggregate first, `EXISTS`, monitor fan-out |
| Using `SUM(DISTINCT amount)` against double counting | Two distinct orders can have identical amounts | Preserve order grain and logical keys |
| Assigning all orphans to a dummy "UNKNOWN" parent | Lumps unrelated unknown entities together | Quarantine/pending, preserve source keys |
| Joining on ID alone without tenant | Can match a customer from another tenant | Composite FK/unique with proper namespace |
| Joining SCD2 without event time | One fact can match multiple versions | As-of join and check interval overlaps |
| Treating all unsynced data as permanent FAIL | Asynchronous systems have grace periods | Pending with deadline and keep SLO history |
| Running `DISTINCT` on bridge and declaring clean | Masks real duplicates | Report excess links and fix with traceability |
| Returning 100% on zero denominator | No basis for evaluation or lost source data | NO_DATA/UNKNOWN per contract |
| Assuming valid links mean accurate content | Parent exists yet may be the wrong entity | Check identity and accuracy independently |

## 19. Worked Exercises

### Exercise A — Mandatory and Optional 1:1

Four customers C01–C04 have profile counts: **1, 2, 0, 1** respectively.

**Questions:**

1. If every customer must have strictly one profile, how many customers PASS?
2. If profiles are optional with at most one, how many PASS?
3. How many customers are missing a profile, how many exceed max, and how many excess profiles exist?
4. Why is all four profiles referencing valid parents insufficient to mark 1:1 as PASS?

**Answers:** (1) **2/4 = 50%**. (2) **3/4 = 75%**. (3) Missing **1** (C03), exceeding max **1** (C02), excess **1** profile. (4) Referential existence only checks whether parents exist; it does not check **profile multiplicity per parent**.

### Exercise B — 1:N and Two Denominators

There are seven orders: five point to existing customers, one has nonexistent FK `C99`, and one has a NULL FK.

**Questions:**

1. What is the valid-FK rate across all orders?
2. What is the reference-exists rate among orders with non-NULL FKs?
3. Is a customer with zero orders an error if the contract specifies `0..N`?
4. Why can `COUNT(*)` after `LEFT JOIN` return 1 for a customer with 0 orders?

**Answers:** (1) **5/7 ≈ 71.43%**. (2) **5/6 ≈ 83.33%**. (3) No. (4) `LEFT JOIN` emits one parent row with NULL child columns, and `COUNT(*)` still counts that row; `COUNT(o.order_id)` is needed.

### Exercise C — N:M Bridge

Seven links comprise four distinct valid pairs, one duplicate-pair link, one orphan customer, and one orphan tag.

**Questions:**

1. How many physical link rows exist? How many distinct valid pairs?
2. How many links have **both FKs existing**?
3. What is the accepted unique link rate across all rows?
4. Do two FOREIGN KEYs prevent duplicate pairs? Which constraint is needed?
5. C03 has one link to nonexistent T99. Can C03 be counted as having one valid tag?

**Answers:** (1) **7 rows, 4 distinct valid pairs**. (2) **5 links**. (3) **4/7 ≈ 57.14%**. (4) No; `UNIQUE(customer_id,tag_id)` matching active/grain scope is required. (5) No: T99 does not exist, so C03 has **0 valid tags**.

### Exercise D — Join Fan-Out

A customer has three orders with amounts **100,000, 150,000, 200,000 VND**, and two distinct tags. SQL joins customer→orders→tag links and computes `SUM(order.amount)`.

**Questions:**

1. How many rows can the query produce?
2. What monetary total is computed if amounts are multiplied by tags?
3. What is the true order monetary total?
4. Why is `SUM(DISTINCT amount)` not a general solution?

**Answers:** (1) **3 × 2 = 6 rows**. (2) It can report **900,000 VND**. (3) **450,000 VND**. (4) Two distinct orders can share the same amount; DISTINCT on amount drops a valid order. Instead, aggregate at the order grain before joining tags or use `EXISTS` when filtering only.

### Exercise E — Minimum, Maximum, and Status

An invoice has two statuses: `DRAFT` may have zero lines, while `ISSUED` must have **1 to 20 lines**. At the snapshot:

~~~text
INV-01: DRAFT,  0 line
INV-02: ISSUED, 0 line
INV-03: ISSUED, 8 lines
INV-04: ISSUED, 23 lines
~~~

**Question:** Classify each invoice. Why not use only `COUNT(lines) >= 1` across the entire table?

**Answer:** INV-01 **PASS or NOT_APPLICABLE** for min-1 depending on DRAFT policy; INV-02 **FAIL_MIN**, INV-03 **PASS**, INV-04 **FAIL_MAX**. Checking only `>=1` table-wide both falsely flags DRAFT and fails to detect INV-04 exceeding 20.

### Exercise F — Temporarily Missing Reference and Timeliness

An order occurs at 09:00 and is received by the system at 09:01, yet its referenced customer has not synced. The contract allows waiting up to **5 minutes from receipt**. The customer arrives at 09:09.

**Questions:**

1. How should it be evaluated at 09:03?
2. At 09:07, before the customer arrives, what is its status?
3. After 09:09, can the relationship be considered restored?
4. Does fixing the orphan erase the sync SLA breach?

**Answers:** (1) **PENDING_REFERENCE** if source evidence is valid and before the 09:06 deadline. (2) Past deadline, so **FAIL_OVERDUE_REFERENCE** per contract, triggering alert/quarantine. (3) Yes, it can evaluate PASS for referential integrity in a subsequent snapshot if customer identity and validity check out. (4) **No**, the 09:06 deadline was still missed; retain SLO history.

## 20. Implementation Checklist

- [ ] Every dataset has **grain, parent/child keys, and namespace/tenant** confirmed by its owner.
- [ ] Contract clearly specifies **1:1, 1:N, N:M relationships and min/max at both ends**.
- [ ] **Mandatory/optional** conditions are defined by business status and time.
- [ ] **Parent key uniqueness** is verified before measuring link counts via JOINs.
- [ ] Use **LEFT JOIN from the evaluated set**; do not let orphans/NULLs drop from denominators.
- [ ] With `LEFT JOIN`, use **`COUNT(child_pk)`** to accurately count 0 children.
- [ ] 1:1 measures both **parents missing children**, **parents with too many children**, and orphan children.
- [ ] 1:N measures **each child row's FK** and min/max per parent when contracted.
- [ ] N:M checks **both FKs, pair uniqueness, excess links, and per-side coverage**.
- [ ] Appropriate FK/UNIQUE/NOT NULL/partial indexes exist, neither overly strict nor overly loose.
- [ ] For SCD2 historical data, use **as-of joins** and check overlapping effective intervals.
- [ ] Check **join fan-out** before `COUNT`, `SUM(amount)`, and financial KPIs.
- [ ] Distinguish **MISSING_FK, ORPHAN_FK, FAIL_MIN, FAIL_MAX, DUPLICATE_PAIR, UNKNOWN**.
- [ ] Maintain snapshots, cutoffs, manifests/heartbeats, final statuses, and grace periods for out-of-order data.
- [ ] Publish metrics with accurate **grain/denominators**: child row, parent, or link pair.
- [ ] Alert by source/tenant/period/risk with traceable remediation.
- [ ] Optimize timeliness without compromising **completeness, validity, accuracy, consistency, and uniqueness**.
- [ ] Fix/backfill idempotently and re-measure both relationship directions alongside downstream data.

## Key Takeaways

- **Referential integrity is more than foreign key existence.** You must control permitted link counts at both ends with the right semantics, scope, and point in time.
- **1:1** requires distinguishing `0..1` from `1..1`; **1:N** allows many children while usually requiring each child to have exactly one parent; **N:M** needs a bridge with **two FKs and duplicate-pair checks**.
- Count at the right grain: `COUNT(child_pk)` after `LEFT JOIN`, check parents from the parent side, children from the child side, and link pairs by composite key; never use `COUNT(*)` after fan-out joins as a KPI.
- **NULL FK, orphan, exceeding max, missing min, and duplicate pair are distinct violations.** They need explicit reason codes, denominators, and verification statuses.
- SQL/Java handle detection and reconciliation, while trustworthy data requires **authoritative sources, constraints, effective history, cutoffs, pipeline monitoring, and coordination across all six DATA_QUALITY dimensions**.
