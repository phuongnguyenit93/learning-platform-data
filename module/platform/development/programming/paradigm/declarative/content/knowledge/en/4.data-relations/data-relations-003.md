# Keys, Uniqueness, and Assumptions About Input Data

Declarative programming relies on facts provided by the author about the data: which fields identify a row, which values are allowed to repeat, how tables relate to one another, and what conditions input data must satisfy. These facts determine the meaning of a query and enable the engine to choose an appropriate execution plan.

A properly declared key establishes record identity, prevents conflicting data, and clarifies one-to-one or one-to-many relationships. Conversely, a wrong assumption about uniqueness can cause joins to multiply rows, aggregations to miscount, or the system to update the wrong entity. An ordinary index also cannot substitute for a unique constraint: an index helps speed up lookups, whereas a constraint defines which data is allowed to exist.

This article explains key types, the semantics of uniqueness, assumptions that must be established at data boundaries, and how engines leverage that information in SQL, Java Stream, logic/constraints, DSLs, and desired-state configurations.

## 1. Why Are Keys and Input Assumptions Important in Declarative Programming?

When writing a query or describing a dataset, the author usually does not specify the order in which each row will be read. The engine chooses how to read, join, filter, group, and buffer intermediate results. For those choices to still produce correct results, the engine must understand the data's relationships and constraints.

For example, suppose every customer has a unique identifier within an organization. When joining the orders table with the customers table on the `(organization_id, customer_id)` pair, each order should match at most one customer. If the customer data has two rows with the same pair, the join will produce two rows for a single order. A query can execute completely cleanly as valid SQL yet still produce wrong business results because a data assumption was violated.

Three layers need to be separated:

- **Business rules:** what makes a record represent a specific customer, order, or resource?
- **Data constraints:** which conditions does the system guarantee, such as primary keys, unique keys, foreign keys, and value domains?
- **Execution strategy:** which indexes, join algorithms, grouping methods, or caches does the engine use to process data?

The author is responsible for defining the first two layers and understanding the contract of the third. The engine can optimize based on declared and enforced constraints. It cannot turn an unverified assumption into a fact on its own.

## 2. What Is a Key?

A key is an attribute or combination of attributes capable of identifying a record within a defined relational scope. When a set of attributes uniquely identifies each row, it is a superkey. A minimal superkey—one from which no attribute can be removed without losing uniqueness—is a candidate key.

### 2.1. Common Types of Keys

| Key Type | Meaning | Example |
|---|---|---|
| Superkey | One or more attributes that uniquely identify a row | `{tenant_id, customer_id, email}` if `(tenant_id, customer_id)` is already unique |
| Candidate key | A minimal superkey | `{tenant_id, customer_id}` |
| Primary key | The candidate key chosen as the table's primary identifier | `PRIMARY KEY (tenant_id, customer_id)` |
| Alternate key | Remaining candidate key not chosen as primary key | Email unique within an organization |
| Composite key | A key composed of multiple attributes | `(tenant_id, external_id)` |
| Natural key | An identifier with meaning in the business domain | Country code, contract number per business rule |
| Surrogate key | An identifier generated for system use | Auto-incrementing integer or UUID |

A table may have multiple candidate keys, though only one primary key is chosen. The remaining candidate keys still need protection with a `UNIQUE` constraint if their uniqueness is a business rule.

For instance, an account may have `account_id` as its primary key and also have `(tenant_id, external_account_code)` as a candidate key. `account_id` identifies the row in the database; the external account code identifies the account in an integrated system. Both carry different meanings and may need separate constraints.

### 2.2. Composite Keys Define Identity Within a Scope

A code may be unique only within an organization, a store, or a source system. In that case, using that code alone as the key is insufficient.

For example:

~~~sql
CREATE TABLE customers (
    tenant_id   BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    email       VARCHAR(320),
    full_name   VARCHAR(200) NOT NULL,
    CONSTRAINT pk_customers
        PRIMARY KEY (tenant_id, customer_id),
    CONSTRAINT uq_customers_email
        UNIQUE (tenant_id, email)
);
~~~

In this example, `customer_id` is unique only within each `tenant_id`. The pair `(tenant_id, customer_id)` identifies the customer across the entire table. Two organizations can both have a customer numbered 42 without conflict.

The constraint `UNIQUE (tenant_id, email)` expresses that email is expected to be unique within each organization. It does not mean `tenant_id` and `email` must each be individually unique. Only the combination of the two values is checked.

Composite keys commonly appear in multi-tenant data, child detail tables of a parent object, many-to-many junction tables, and data ingested from multiple sources. When choosing a composite key, identify the right business scope and keep that scope consistent in foreign keys, queries, and APIs.

### 2.3. Natural Keys and Surrogate Keys

Natural keys carry business meaning, but they can change. Emails, phone numbers, employee codes, or product codes from external systems may be edited, reused, or have their formatting rules changed.

Surrogate keys are usually more stable for internal references, but by themselves they do not prevent two duplicate business records. If each organization may have only one account for a given external code, a constraint is needed:

~~~sql
UNIQUE (tenant_id, external_account_code)
~~~

Even when a table already has `id` as its primary key, a business key constraint is still necessary. Without it, two rows with different `id` values representing the same external account could still exist.

A good choice often combines a stable primary key for internal references with unique keys protecting business identity. If a natural key is genuinely immutable and compact, it can also be chosen as the primary key. The decision depends on data lifecycle, integration patterns, and key-change costs.

## 3. Uniqueness and SQL Constraints

SQL provides several mechanisms to describe uniqueness. Each has a different meaning.

### 3.1. PRIMARY KEY and UNIQUE

`PRIMARY KEY` both guarantees uniqueness and disallows `NULL` values in the key columns. A table can have only one primary key declaration, though that key may span multiple columns.

`UNIQUE` ensures that the values or combinations of values in the constraint do not duplicate according to the DBMS's rules. A table may have multiple `UNIQUE` constraints. Columns in a `UNIQUE` constraint may allow `NULL` unless declared `NOT NULL`.

For example:

~~~sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku        VARCHAR(40) NOT NULL UNIQUE,
    name       VARCHAR(200) NOT NULL
);
~~~

`product_id` is the primary key. `sku` is another candidate key and must not duplicate. Creating only a regular index on `sku` allows faster SKU lookups, yet still permits two products to share the same SKU.

### 3.2. UNIQUE Does Not Mean Identical NULL Handling Across All DBMSs

`NULL` indicates an unknown or unprovided value. It is not an empty string, nor does it necessarily mean "does not exist."

The semantics of `UNIQUE` in the presence of `NULL` varies across DBMSs and can depend on specific syntax. Many DBMSs allow multiple rows with `NULL` in a uniquely constrained column by default; some DBMSs or configurations allow only a single `NULL` in certain cases. Some versions offer options to treat `NULL`s as equal when checking uniqueness.

Therefore, if a business rule says "email can be left blank, but if provided it must be unique," define the exact desired behavior and check the capabilities of the DBMS in use. You can use a conditional unique index on rows where email is non-NULL in DBMSs that support it:

~~~sql
-- PostgreSQL syntax example
CREATE UNIQUE INDEX uq_customer_email_present
ON customers (tenant_id, lower(email))
WHERE email IS NOT NULL;
~~~

This example also normalizes email to lowercase before comparison. That is a business decision to weigh carefully: not every system wants to treat two addresses differing only by case as the same identifier. Conditional index syntax and string comparison rules also depend on the DBMS.

If email is required, a clearer approach is declaring `NOT NULL` together with `UNIQUE`. Then there is no need to infer the meaning of a missing email.

### 3.3. Uniqueness Depends on Comparison Rules

Two strings may differ in bytes yet be considered equal under a collation or normalization rule. For example:

- `Alice@example.com` and `alice@example.com` may compare equal under a case-insensitive collation.
- Unicode characters may have multiple visually equivalent representations.
- Leading/trailing whitespace may be preserved or normalized depending on rules.
- Codes with hyphens or prefixes may require normalization before comparison.

Consequently, a unique constraint is meaningful only when you know the exact comparison being used. If the business treats product codes case-insensitively, normalize or choose an appropriate collation and apply it consistently at every write path. If normalization happens only at the application layer while the DBMS compares under a different rule, business duplicates can still slip into the table.

### 3.4. Foreign Keys Enforce Referential Relationships

A foreign key guarantees that a value references an allowed key in another table. For example:

~~~sql
CREATE TABLE orders (
    tenant_id   BIGINT NOT NULL,
    order_id    BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    amount      DECIMAL(12, 2) NOT NULL CHECK (amount >= 0),
    CONSTRAINT pk_orders
        PRIMARY KEY (tenant_id, order_id),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, customer_id)
);
~~~

The composite foreign key ensures that an order references a customer within the right organization. Referencing only `customer_id` could accidentally link one organization's order to a customer with the same ID in another organization.

A foreign key typically references a primary key or a set of columns guaranteed unique as required by the DBMS. If the referencing column allows `NULL`, the meaning may be an undetermined or optional relationship. For composite foreign keys, behavior when only part of the key is `NULL` should also be verified per DBMS, and an additional `CHECK` may be needed to require either all key columns to have values or all to be null.

### 3.5. CHECK and NOT NULL Describe Value Domains

Keys describe only identity and uniqueness. Data also needs value-domain conditions:

~~~sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity   INTEGER NOT NULL CHECK (quantity >= 0),
    status     VARCHAR(20) NOT NULL
        CHECK (status IN ('ACTIVE', 'DISCONTINUED'))
);
~~~

`NOT NULL` ensures required fields are supplied. `CHECK` constrains valid values. However, you must understand how the DBMS evaluates expressions containing `NULL`: in SQL, `CHECK` usually rejects only when the expression evaluates to `FALSE`; an `UNKNOWN` result due to `NULL` may be accepted. Therefore, if a value must not be missing, combine `NOT NULL` with `CHECK`.

## 4. Input Assumptions That Must Be Identified

A declarative query often implicitly relies on assumptions about the data. Without stating them explicitly, the author may assume one thing while the engine or source system does another.

### 4.1. Structure and Data Types

You must determine each field's type, whether it is required, and its length or precision. For example, monetary amounts should use an appropriate decimal type rather than binary floating-point if the business needs exact currency calculations. Timestamps must specify timezones or a UTC storage convention. Identifiers must specify type, length, and normalization rules.

If a field is sometimes a string and sometimes a number, or dates are sent in multiple formats, the engine must perform conversions and may hit errors or produce differing results. The input contract should describe accepted types and formats.

### 4.2. Uniqueness and Data Grain

Grain is the meaning of one row in a table or one element in a stream. For example:

- One row in `orders` represents one order.
- One row in `order_items` represents one product line in an order.
- One row in `daily_sales` represents the total sales of one store on one day.

Without identifying grain, an author can easily join or aggregate at the wrong level. Keys usually express grain: `order_id` identifies an order; `(order_id, line_no)` identifies a line item; `(store_id, sales_date)` identifies a daily summary.

### 4.3. NULL, Missing Fields, and Default Values

Distinguish among:

- A field omitted from the payload.
- A field sent with a `null` value.
- A field sent with an empty string or the number 0.
- A field assigned a default value at the application or database layer.

These cases can carry different meanings. For example, when updating a profile, an omitted field may mean "keep the old value," whereas `null` may mean "clear the information." If the ingestion layer collapses both into `NULL`, it may overwrite valid data or lose information.

Similarly, 0 is a concrete numeric value, not a missing value. Avoid using an arbitrary default value to represent unknown information if doing so loses the ability to distinguish them.

### 4.4. Value Domains and Business Rules

A field with a numeric type may still accept only a narrower domain: non-negative quantities, rates between 0 and 1, ages within a business range, or statuses from an allowed set. These conditions should be validated at the data boundary and, where appropriate, enforced by database constraints.

Beyond data types, clarify business rules such as whether canceled orders count toward revenue, whether a customer can have multiple primary addresses, or whether an external code may be reused after a record is deleted.

### 4.5. Completeness, Duplicates, and Data Lineage

Data from APIs, CSV files, legacy systems, or message queues may miss rows, arrive duplicated, or arrive out of order. Determine:

- How many times can a record be re-sent?
- Which key identifies the same event or the same entity?
- When two records share a key but differ in content, what is the selection or conflict-resolution rule?
- Are late-arriving data or out-of-order historical updates allowed?
- When is data considered complete?

Do not automatically pick the first or last row on duplicates without a deterministic rule. It may be necessary to quarantine records, log conflicts, and require resolution.

## 5. How Do Keys and Uniqueness Affect Joins and Aggregations?

One of the clearest impacts of keys is determining how many rows can be produced when performing a join.

### 5.1. One-to-One, One-to-Many, and Many-to-Many Relationships

Suppose `customers` has primary key `customer_id`, while `orders` has primary key `order_id` and foreign key `customer_id`. One customer can have many orders, while each order belongs to at most one customer.

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id;
~~~

With the primary key constraint on `customers`, each order matches at most one customer. If uniqueness on `customers.customer_id` is omitted or violated, a single order may appear multiple times in the join result.

For a many-to-many relationship, the junction table typically uses a composite key:

~~~sql
CREATE TABLE student_courses (
    student_id BIGINT NOT NULL,
    course_id  BIGINT NOT NULL,
    enrolled_at TIMESTAMP NOT NULL,
    PRIMARY KEY (student_id, course_id)
);
~~~

The composite key prevents the same student from enrolling in the same course twice. If the business allows re-enrollment per term, the grain changes and the key might become `(student_id, course_id, term_id)`.

### 5.2. Duplicate Data Can Corrupt Aggregations

Suppose an order has a total amount of 500,000 and three product lines. Joining `orders` with `order_items` repeats the order's total amount three times in the intermediate result. The query:

~~~sql
SELECT SUM(o.total_amount)
FROM orders AS o
JOIN order_items AS i
    ON i.order_id = o.order_id;
~~~

will add the order total multiplied by the number of product lines, rather than counting each order once. This is a grain and cardinality bug, not a syntax error.

You can aggregate the line items first, or aggregate orders at the order level before joining with multi-row child data. If filtering by conditions on `order_items`, identify matching orders using `EXISTS` or build a distinct set of orders before summing:

~~~sql
SELECT SUM(o.total_amount)
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM order_items AS i
    WHERE i.order_id = o.order_id
      AND i.product_id = 10
);
~~~

`EXISTS` checks whether at least one matching row exists without multiplying orders when multiple child rows match.

### 5.3. DISTINCT Does Not Substitute for a Key Constraint

`SELECT DISTINCT` removes duplicate rows in the projected output. It neither proves that source data has valid keys nor prevents duplicate data from being written to the table. Using `DISTINCT` to hide a join with wrong cardinality can still leave aggregations or other columns wrong.

For example, `DISTINCT customer_id` removes only repeated customer IDs in the result. It does not solve an order being joined with two customer rows that have differing contents. Identify and enforce keys at the data source, then design joins according to the right grain.

### 5.4. Keys Help the Engine Reason About Cardinality

When the DBMS knows which columns are unique and which reference another key, the optimizer can estimate post-join row counts more accurately. Depending on the DBMS and query structure, constraints can also support eliminating unnecessary joins or choosing suitable join algorithms.

Data statistics help estimate distributions and distinct value counts; key constraints provide logical guarantees. These two sources of information play different roles. Statistics may be stale or merely estimates, whereas DBMS-enforced constraints are conditions data must obey.

If the author knows the data is unique without declaring a constraint, the engine may not be allowed to rely on that fact. Conversely, declaring an incorrect constraint or disabling constraint checks can cause the engine and application to rely on a fact that no longer holds.

## 6. Keys in Java Stream and Data Structures

Java Stream does not automatically know an object's business key. `distinct()` relies on object equality rules, usually expressed through `equals()` and `hashCode()`. If two customer objects share the same email while the `Customer` class compares by `id`, `distinct()` keeps both.

For example:

~~~java
List<Customer> uniqueByTenantAndCode =
    customers.stream()
        .collect(Collectors.toMap(
            c -> new CustomerKey(c.tenantId(), c.externalCode()),
            Function.identity(),
            (first, second) -> first
        ))
        .values()
        .stream()
        .toList();
~~~

This snippet builds a map keyed by `(tenantId, externalCode)`. However, the merge function `(first, second) -> first` silently picks the first record on key collision. That rule is valid only if the business explicitly defines that the first record wins and source ordering is reliable. If two records share a key with different data, picking arbitrarily can hide conflicts.

A safer approach is detecting duplicates and handling them explicitly:

~~~java
Map<CustomerKey, Customer> byKey = new HashMap<>();

for (Customer customer : customers) {
    CustomerKey key =
        new CustomerKey(customer.tenantId(), customer.externalCode());

    Customer previous = byKey.putIfAbsent(key, customer);
    if (previous != null && !previous.equals(customer)) {
        throw new IllegalStateException(
            "Conflicting customers for key " + key
        );
    }
}
~~~

This example highlights the need to distinguish two cases: an exact duplicate record may be a repeated delivery, whereas the same key with differing contents is a data conflict. The handling policy must be decided by the input contract.

With `Collectors.toMap`, omitting a merge function throws an exception when duplicate keys occur. This behavior can be useful because it exposes violated uniqueness assumptions. When a merge function is provided, make the selection or combination rule explicit and tested.

## 7. Keys and Constraints in Logic/Constraints, DSLs, and Desired State

### 7.1. Logic and Constraints

In constraint modeling, uniqueness can be expressed via conditions like `all_different`:

~~~text
all_different(customer_id_1, customer_id_2, customer_id_3)
~~~

This condition guarantees that variables in the model scope take distinct values. However, it is meaningful only if variable scope and domains are defined accurately. If customer IDs are unique only within each organization, the constraint must examine `(tenant_id, customer_id)` pairs or model the organization scope appropriately.

In logic programming, a relation can be viewed as a function if input attributes uniquely determine output attributes. For instance, if each `(tenant_id, customer_id)` determines exactly one primary email, we have a functional dependency:

~~~text
(tenant_id, customer_id) -> primary_email
~~~

If the data contains two primary emails for the same customer, this functional assumption is violated. The solver or query may produce multiple valid results according to the declared model, yet those results no longer match the intended business rule.

### 7.2. DSLs and Build Graphs

In a task-description DSL, a key may be a task name or artifact identifier. If two tasks share a name in a scope where the engine assumes names are unique, define namespaces or create a composite key such as `(project, task_name)`.

In a build graph, output identifiers also matter. If two tasks write to the same destination file without the engine knowing they conflict, parallel execution can corrupt the output. Declaring inputs/outputs and dependencies lets the engine recognize which resources are read or written.

### 7.3. Desired State and Resource Identity

In a desired-state system, a name or `namespace/name` pair typically serves as the resource identifier. A controller needs to know whether a new configuration describes an existing resource to update or a new resource to create.

If identity is unstable, the controller may create duplicate resources or delete the wrong resource. If two configurations share the same identifier with different meanings, ownership rules, versions, or namespaces are needed to distinguish them.

Uniqueness here protects identity throughout the reconciliation lifecycle. A target state can be applied repeatedly; stable identifiers let the system recognize the same entity across applications.

## 8. Verifying and Protecting Data Assumptions

Input assumptions must be verified where they can be guaranteed. Application-layer checks return friendly errors, but database constraints protect integrity under concurrent writes.

### 8.1. Do Not Only Check Before Writing

An error-prone pattern is:

~~~text
1. SELECT to check whether email already exists
2. If not found, INSERT new customer
~~~

Two concurrent requests can both check, both see that the email does not exist yet, and then both insert. This is a race condition. A `UNIQUE` constraint in the database is needed as the final safeguard; the application catches the violation error and turns it into an appropriate response.

Pre-write checks are still helpful for early feedback, but they do not replace atomic constraints at the storage layer.

### 8.2. Checking Existing Data Quality

Before adding a constraint to an existing table, inspect the data first:

~~~sql
SELECT tenant_id, external_code, COUNT(*) AS occurrences
FROM external_accounts
GROUP BY tenant_id, external_code
HAVING COUNT(*) > 1;
~~~

This query finds duplicate key pairs. Also check for `NULL`s, malformed values, orphaned foreign keys, and out-of-domain data. If legacy data violates the rule, determine the deduplication policy before enabling the constraint. Do not arbitrarily delete a record just because it causes adding `UNIQUE` to fail.

### 8.3. Testing Constraints and Assumptions at Multiple Levels

| Check Level | Focus | Example |
|---|---|---|
| Schema/database | Constraints are genuinely enforced | Attempt to insert duplicate keys, orphan foreign keys, NULL values |
| Application boundary | Payloads are validated before processing | Check types, required fields, code normalization |
| Pipeline/ingestion | Source data matches contract | Detect duplicate records, schema mismatches, late events |
| Query/transform | Grain and cardinality are preserved | Compare row counts before/after join, verify aggregations |
| Regression/property test | Invariants hold across many datasets | Generate multiple keys, duplicates, missing values, boundary values |

Useful invariants to test:

- Each primary key identifies at most one row.
- Every non-NULL foreign key references an existing parent row.
- Post-join record counts match the declared one-to-one or one-to-many relationship.
- Order-level totals are not multiplied by line-item counts.
- Same-key records with different contents follow the chosen conflict policy.
- Re-ingesting the same event creates no additional entity when the contract requires idempotency.

### 8.4. Monitoring Assumptions Over Time

Data can shift after testing. A new integration source may start sending duplicate codes, an app release may skip a required field, or collation rules may change. Therefore, beyond hard constraints, large systems should run periodic quality checks, track rejected-record metrics, alert on duplicate rates, and maintain workflows for handling anomalous data.

If constraints are temporarily disabled during data loads or migrations, include a verification and re-enabling step. Engines can rely only on guarantees that are active at execution time.

## 9. Common Confusions

- **Confusing an index with a key:** an ordinary index speeds up access; only a unique index or `UNIQUE` constraint protects uniqueness. A non-unique index does not prove there are no duplicate records.
- **Confusing the primary key with all business identifiers:** the primary key identifies rows in the table, yet external codes or emails may still require separate unique constraints.
- **Forgetting composite key scope:** codes unique only within a tenant, store, or source system must include the scope attribute.
- **Treating NULL as an empty string or unique value:** `NULL` has its own semantics and `UNIQUE` rules differ across DBMSs.
- **Using DISTINCT to hide bad data:** deduplicating query outputs does not fix key violations in the source.
- **Picking duplicate records arbitrarily:** keeping the first or last row is valid only with a deterministic ordering and business rule.
- **Checking uniqueness in the application without database protection:** concurrent requests can still create duplicate records.
- **Not determining grain before joining:** a one-to-many join can multiply parent-level values and corrupt aggregations.
- **Declaring constraints that do not reflect real data:** the engine may optimize based on conditions believed to hold, while actual data or operational setup violates them.

## 10. Design Principles

A sound declarative data model answers four questions: what does each row represent, which key identifies a row, which values may be missing or repeated, and how are relationships between datasets guaranteed.

Choose keys based on business identity and actual scope; use `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, and `CHECK` to turn critical assumptions into verifiable constraints. Normalize and compare data consistently across all write paths. Determine grain before joining or aggregating. When data arrives from external sources, check schema, uniqueness, completeness, and conflict-resolution policies.

This information both safeguards correctness and helps the engine optimize. Clear keys and constraints indicate how many rows a join can produce, which groups may be unique, and which relationships are allowed to exist. When an assumption is uncertain, validate or quarantine data before relying on it. **The engine may choose how to execute, but the data contract must be defined and protected by the designer.**
