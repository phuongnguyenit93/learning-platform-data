# Data Quality: Validity, Completeness, Consistency, and Uniqueness

A sales system reports monthly revenue of 12 billion VND. An operational report shows 11.6 billion. Upon inspection, the team discovers several orders with invalid status codes, some orders missing customer IDs, customer addresses differing across tables, and multiple duplicate profiles created by the same person registering with two emails.

These errors are not identical. A status value outside the permitted set is a **validity** issue. A missing customer ID is a **completeness** issue. An order referencing a non-existent customer or differing totals across systems is a **consistency** issue. Multiple profiles representing one person is a **uniqueness (duplication)** issue.

If you only check that SQL statements run without errors, the system can still store and report wrong data. Data quality must be defined through measurable, trackable, and enforceable rules across the entire data lifecycle.

This lesson belongs to the **Data Lifecycle** chapter of the DATABASE_FUNDAMENTALS module. It focuses on four core quality dimensions: validity, completeness, consistency, and uniqueness; how to design rules in schemas, constraints, and pipelines; how to profile data with SQL; and workflows to detect, remediate, prevent recurrence, and monitor quality over time.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain data quality and distinguish the four dimensions of validity, completeness, consistency, and uniqueness.
- Distinguish format validity from real-world accuracy.
- Define quality rules at field, record, relationship, and dataset levels.
- Use data types, NOT NULL, CHECK, UNIQUE, PRIMARY KEY, and FOREIGN KEY to prevent certain errors directly in the database.
- Understand the limitations of constraints, especially for multi-table or cross-system data.
- Use SQL to profile NULLs, value domains, value ranges, referential keys, duplicate records, and aggregation discrepancies.
- Distinguish exact duplicates from fuzzy duplicates and understand the risks of auto-merging profiles.
- Design quality checks across ingestion, transformation, loading, and reporting stages.
- Establish metrics, alert thresholds, remediation workflows, and data ownership responsibilities.
- Test data quality to ensure schema, application, or pipeline changes do not reintroduce regressions.

## 2. What Is Data Quality?

**Data quality** is the degree to which data is fit for its intended use. A high-quality dataset must satisfy the business, technical, and contextual rules required by its consumers.

Quality is not an absolute property. An address field may be unnecessary for total revenue reporting, yet vital for shipping. A postal code may be optional in one market yet mandatory in another. Rules must align with purpose rather than being applied mechanically to every column.

### 2.1. Four Core Dimensions

| Quality Dimension | Key Question | Error Example |
|---|---|---|
| **Validity** | Do values conform to defined types, domains, formats, and rules? | Status PAID recorded as PAYED; birth date is a string that cannot parse into a date. |
| **Completeness** | Are all required fields/records present? | Order missing customer_id; profile requiring email left NULL. |
| **Consistency** | Do values and relationships agree within the same dataset and across systems? | Order total differs from line-item sum; foreign key points to non-existent customer. |
| **Uniqueness** | Is a single entity unintentionally represented multiple times? | One customer has three profiles due to name/email variations. |

These four dimensions are related yet do not substitute for one another. A value can be format-valid yet incomplete, or complete yet inaccurate.

### 2.2. Additional Dimensions

In practice, data quality programs also track:

- **Accuracy:** whether values reflect reality or an authoritative source.
- **Timeliness:** whether data updates quickly enough for its intended use.
- **Freshness:** whether data is refreshed within the expected window.
- **Integrity:** whether relationships, keys, and structural rules are protected.
- **Validity of relationships:** whether links between entities are accurate.
- **Traceability:** whether origin, transformations, and ownership can be traced.

This lesson focuses on the four dimensions in the title; the additional dimensions explain why a syntactically valid value can still be unusable.

## 3. Distinguishing Validity, Accuracy, and Completeness

### 3.1. Valid Does Not Mean Accurate

Suppose `birth_date` holds `1990-05-12`. This value has a valid date format and falls within allowed bounds. Yet if the person's real birth date is `1991-05-12`, the data is still wrong.

Similarly, a phone number with the right digit count and country format is not guaranteed to be active or belong to the right person.

- **Validity** checks whether values follow defined rules.
- **Accuracy** checks whether values reflect real-world facts or trusted sources.
- **Completeness** checks whether required information is missing.

The DBMS can enforce many validity and integrity rules. Accuracy usually requires verifying against authoritative sources, user confirmation, business processes, or reference datasets.

### 3.2. Completeness Depends on Context

Not every NULL is an error. A customer without a company name is valid if they are an individual. A `delivered_at` field can legitimately be NULL while an order is not yet delivered. Conversely, `customer_id` on an order may be mandatory.

Distinguish:

- Fields mandatory at creation time.
- Fields mandatory only once a record reaches a specific stage.
- Optional fields.
- Unknown fields.
- Not-applicable fields.
- Fields deleted or anonymized per policy.

Never convert every NULL into an empty string, zero, or a dummy date solely to report "100% completeness." Doing so obscures true data semantics.

### 3.3. Illustrative Table

| Record | Valid? | Complete? | Consistent? | Notes |
|---|---|---|---|---|
| Order with status PAID, valid customer_id, right total | Yes | Yes | Yes | Matches sample rules. |
| Order with status PAYED outside allowed domain | No | Yes | Possibly | Validity error. |
| Order missing mandatory customer_id | Not per rule | No | Possibly | Completeness and integrity error. |
| Order with non-existent customer_id | Type-valid | Possibly | No | Relationship/FK error. |
| Two profiles for the same customer | Each row valid | Yes | Violates uniqueness rule | Entity duplicate. |
| Order with valid total differing from line-item sum | Type/range valid | Yes | No | Consistency or business error. |

One row can violate multiple dimensions simultaneously. When measuring quality, do not force every record into a single error label.

## 4. Define Quality Rules Before Writing SQL

### 4.1. Every Rule Needs a Clear Definition

A quality rule should document:

1. Rule name and ID.
2. Related quality dimension.
3. Applicable table/column or dataset.
4. Business purpose.
5. Pass criteria.
6. Valid exceptions.
7. Severity level.
8. Data owner.
9. Check frequency.
10. Action on violation.

Example:

| Rule ID | Target | Rule | Dimension | Enforcement Action |
|---|---|---|---|---|
| ORD-001 | orders.status | Accepts only statuses in approved catalog | Validity | Reject write |
| ORD-002 | orders.customer_id | Confirmed orders must have a valid customer | Completeness/Integrity | Block state transition |
| ORD-003 | orders.total_amount | Total equals line items, tax, and fees per rounding rules | Consistency | Alert/reconcile |
| CUS-001 | customers.email | Normalized email unique among active accounts | Uniqueness | Block or handle conflict |
| INV-001 | inventory.available | Available stock is non-negative | Validity/Consistency | Reject write |

### 4.2. Rules Must Specify Scope and Exceptions

For example, `delivered_at` is required when `status = DELIVERED`, yet allowed to be NULL while `PENDING`. The proper rule is conditional, not a blanket `NOT NULL` across every row.

An overly strict rule rejects valid data. An overly loose rule lets bad data pass. Confirm conditions and exceptions with business owners.

### 4.3. Distinguish Database, Application, and Pipeline Rules

- Database constraints protect data at write time and under concurrency.
- Application validation provides early feedback and business-level explanations.
- Pipeline checks catch source, mapping, transformation, or load errors.
- Reconciliation checks compare outcomes across tables/systems.
- Monitoring tracks trends and alerts when quality degrades.

No single layer completely replaces the others.

## 5. Validity: Data Types, Domains, and Formats

### 5.1. Use the Right Data Types

Data types are the first line of defense:

- Use date/time types instead of free-form text for dates when date arithmetic is needed.
- Use numeric types suited to quantities and prices, avoiding floating point for currency requiring exact decimal precision.
- Use appropriate formatting and lengths for identifiers.
- Use enums/domains/check constraints or lookup tables for statuses.
- Use boolean types instead of mixed strings like `yes`, `Y`, `1`, `true`.

Data types reject certain invalid representations, yet cannot confirm the business truth of every value.

### 5.2. CHECK Constraints

Example:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name VARCHAR(200) NOT NULL,
    unit_price DECIMAL(14, 2) NOT NULL
        CHECK (unit_price >= 0),
    available_quantity INTEGER NOT NULL
        CHECK (available_quantity >= 0)
);
```

CHECK prevents negative prices or negative inventory. If a column is nullable, remember SQL uses three-valued logic (TRUE/FALSE/UNKNOWN); a CHECK expression usually does not substitute for NOT NULL. Declare NOT NULL explicitly when a value is mandatory.

### 5.3. Value Domains and Reference Catalogs

If order statuses allow only PENDING, PAID, SHIPPED, CANCELLED, use CHECK:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL
        CHECK (status IN (
            'PENDING', 'PAID', 'SHIPPED', 'CANCELLED'
        ))
);
```

If the catalog changes often or carries metadata, a reference table is usually better:

```sql
CREATE TABLE order_statuses (
    status_code VARCHAR(20) PRIMARY KEY,
    display_name VARCHAR(80) NOT NULL,
    is_terminal BOOLEAN NOT NULL
);
```

Then `orders.status` can reference `order_statuses.status_code` via a foreign key. A central catalog keeps multiple applications aligned on one value set.

### 5.4. Format Rules Should Not Always Be Hard-Enforced in the Database

Emails, phone numbers, addresses, and postal codes vary by country and evolve over time. Overly strict regexes can reject legitimate values. Clearly define standards, regional scope, and handling of unverified values.

For instance, checking that a string contains `@` does not prove the email exists. Format validity is only a preliminary check; email verification requires its own confirmation flow.

### 5.5. Intentional Value Standardization

Representations like `paid`, `PAID`, and `Paid` share the same meaning yet complicate filtering and reconciliation. Standardize status codes to a unified format at ingest/application boundaries while retaining raw values when traceability is needed.

Do not auto-normalize fields where case differences carry meaning, such as case-sensitive codes or multilingual text. Define collations and comparison rules explicitly.

## 6. Completeness: Required Fields, NULLs, and Business Conditions

### 6.1. NOT NULL

Example:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
```

NOT NULL suits fields required in every state. It protects every write path into the database, including scripts and external apps.

### 6.2. NULL Differs from Empty Strings and Default Values

These values are not equivalent:

- NULL: unknown, absent, or not applicable depending on context.
- Empty string: a zero-length string.
- Zero (`0`): the numeric value 0.
- UNKNOWN: an application-defined placeholder code/string.

Do not use them interchangeably without clear definitions. For example, a NULL phone number may mean not provided; an empty string may indicate bad input; `0` is not a valid phone number.

### 6.3. Conditionally Required Fields by Status

Conditional CHECK constraints can be used:

```sql
CREATE TABLE shipments (
    shipment_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    delivered_at TIMESTAMP,
    CHECK (
        status <> 'DELIVERED'
        OR delivered_at IS NOT NULL
    )
);
```

This rule guarantees delivered shipments have a delivery timestamp. Complex multi-condition workflows may require application logic or controlled triggers.

### 6.4. Measuring Completeness Rates

Basic measurement:

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(email) AS rows_with_email,
    COUNT(*) - COUNT(email) AS rows_without_email,
    100.0 * COUNT(email) / NULLIF(COUNT(*), 0)
        AS email_completeness_pct
FROM customers;
```

`COUNT(column)` skips NULLs, whereas `COUNT(*)` counts all rows. If empty strings also count as missing, measure additionally:

```sql
SELECT
    COUNT(*) AS total_rows,
    SUM(
        CASE
            WHEN email IS NULL OR TRIM(email) = '' THEN 1
            ELSE 0
        END
    ) AS missing_email_rows
FROM customers;
```

String function and casting syntax vary by DBMS; the example uses common SQL.

### 6.5. Measure Completeness by Segment

Table-wide email completeness may be 98%, yet corporate customers required to have a contact email may sit at only 60%. Segment by customer type, profile status, country/region, collection channel, source system, and creation date/application version.

An overall average can mask a critical segment with severe quality problems.

## 7. Consistency: Across Fields, Tables, and Systems

### 7.1. Within-Record Consistency

For example, an order has `subtotal`, `tax_amount`, `shipping_fee`, `discount_amount`, and `total_amount`.

The rule might be:

`total_amount = subtotal + tax_amount + shipping_fee - discount_amount`

Clearly define rounding, currency, taxes, fees, and calculation timing. Never compare decimal numbers with strict equality if values were computed under different rounding rules.

### 7.2. Cross-Table Consistency

Foreign keys protect referential relationships:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

An FK prevents an order from referencing a non-existent `customer_id`. However, an FK does not prove that customer actually placed the order, nor does it guarantee customer attributes captured in an order snapshot are up to date.

### 7.3. Aggregate Reconciliation

Example comparing total order counts between the transactional system and reporting warehouse:

```sql
SELECT
    (SELECT COUNT(*) FROM orders) AS source_order_count,
    (SELECT COUNT(*) FROM warehouse_orders) AS warehouse_order_count;
```

Matching counts do not prove both row sets are identical. Reconcile by keys, time ranges, statuses, and monetary totals:

```sql
SELECT
    order_date,
    status,
    COUNT(*) AS order_count,
    SUM(total_amount) AS amount_sum
FROM orders
GROUP BY order_date, status
ORDER BY order_date, status;
```

Run the corresponding aggregation on the target table and compare under the exact same timezone, scope, and filter rules.

### 7.4. Consistency Across Distributed Systems

In multi-service architectures, data often updates asynchronously. For instance, the order service has recorded PAID while the warehouse has not yet consumed the new event. Temporary discrepancies may represent normal propagation lag rather than a data error.

Define:

- Which source is the system of record for each attribute.
- Acceptable synchronization lag.
- Handling of late-arriving or out-of-order events.
- Reconciliation and replay workflows.
- Conflict resolution when two sources can update.
- When data is considered fresh enough for reporting.

Consistency must be judged according to system semantics rather than demanding instantaneous equality across copies in an asynchronous design.

## 8. Uniqueness: One Entity with Multiple Records?

### 8.1. Exact Duplicates

Exact duplicates are rows matching on a defined key or attribute combination.

Example finding duplicate emails after trimming whitespace and normalizing case:

```sql
SELECT
    LOWER(TRIM(email)) AS normalized_email,
    COUNT(*) AS duplicate_count
FROM customers
WHERE email IS NOT NULL
GROUP BY LOWER(TRIM(email))
HAVING COUNT(*) > 1;
```

This normalization is illustrative. Agree on collation, Unicode normalization, and business email rules. Never blindly strip dots or `+tag` suffixes from emails, as interpretation depends on providers and can mistakenly merge two distinct addresses.

### 8.2. Fuzzy Duplicates

Two profiles may belong to the same person despite differences:

- `Nguyen Van An` vs. `Nguyễn Văn An`.
- Phone numbers with/without country codes.
- Abbreviated addresses or punctuation variations.
- Old email vs. new email.
- Company names with differing legal suffixes.

This is **record linkage / entity resolution**, requiring multiple attributes and match confidence scoring. A matching name pair alone is insufficient to conclude two records represent the same person.

### 8.3. Detection Strategies

- Exact match on authoritative identifiers.
- String normalization followed by comparison.
- Blocking: grouping candidate records to reduce comparison pairs.
- Fuzzy matching: edit distance, token similarity, or language-appropriate methods.
- Combining weighted multiple attributes.
- Manual review for medium-confidence or high-impact cases.

### 8.4. Never Merge Profiles Based Solely on High Similarity

Wrong merges mix two people's data, expose private information, or disrupt payments/legal records. Merge workflows need explainable criteria and thresholds, supporting attribute evidence, human approval for high-risk cases, survivorship rules for selecting canonical values, source history and undo capability, FK/cache/search/downstream updates, plus an audit of the merge decision.

### 8.5. Unique Constraints Do Not Prevent All Duplicates

UNIQUE on email only enforces uniqueness per database comparison rules. One person can register with two emails and still create two rows. Conversely, two family members might share a single contact email.

Select unique keys aligned with entity definition and business rules. If email is merely a contact attribute, do not treat it as an infallible personal identifier.

## 9. Using Constraints to Protect Quality at Write Time

### 9.1. PRIMARY KEY

Every row needs a stable identifier. Primary keys distinguish records and serve as reference targets for related tables.

Avoid mutable attributes like names or addresses as primary keys when a stable internal identifier is appropriate.

### 9.2. UNIQUE

Use UNIQUE for defined non-duplication rules. Across multiple columns, use composite unique keys:

```sql
CREATE TABLE inventory (
    warehouse_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    available_quantity INTEGER NOT NULL
        CHECK (available_quantity >= 0),
    PRIMARY KEY (warehouse_id, product_id)
);
```

The composite key ensures each product has at most one inventory row per warehouse. It does not require `product_id` to be globally unique across the entire table.

### 9.3. FOREIGN KEY

FKs enforce parent-child relationships. Choose `ON DELETE`/`ON UPDATE` behavior based on business lifecycle; never add cascades merely to silence errors.

### 9.4. NOT NULL and CHECK

Use NOT NULL for fields required in all states; use CHECK for value domains and intra-row relationships where the DBMS provides appropriate support.

### 9.5. Constraints and Application Validation Complement Each Other

Applications can return user-friendly validation errors before writing, yet two concurrent requests can still both pass a pre-check SELECT. DBMS constraints are the final safeguard for uniqueness and referential integrity.

Never disable constraints in a data-loading pipeline without a re-verification and error-handling step before publishing data.

## 10. Data Profiling: Measuring Current Quality

**Data profiling** inspects data structure, distributions, values, and relationships to uncover anomalies.

### 10.1. Structural Profiling

Check row and column counts, actual value types vs. schema, NULL and empty-string rates, distinct value counts, min/max values, string lengths, catalog code frequencies, duplicate keys, and orphan foreign keys.

### 10.2. Value Domain Profiling

```sql
SELECT
    status,
    COUNT(*) AS row_count
FROM orders
GROUP BY status
ORDER BY row_count DESC;
```

Results can reveal anomalous statuses like `PAID ` with trailing spaces or misspelled `PAYED`.

Count invalid catalog values:

```sql
SELECT COUNT(*) AS invalid_status_rows
FROM orders
WHERE status NOT IN (
    'PENDING', 'PAID', 'SHIPPED', 'CANCELLED'
)
   OR status IS NULL;
```

If a column can validly be NULL in certain stages, express rules conditionally by status rather than flagging every NULL as an error.

### 10.3. Relationship Profiling

Find orphan orders if no FK exists or data came from an external source:

```sql
SELECT o.order_id, o.customer_id
FROM orders o
LEFT JOIN customers c
    ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
```

Interpret results according to policy. If customer records were anonymized while orders had to be retained, the schema may need a different receipt storage model rather than classifying all such rows as errors.

### 10.4. Duplicate Profiling

```sql
SELECT
    customer_id,
    COUNT(*) AS row_count
FROM customer_profiles
GROUP BY customer_id
HAVING COUNT(*) > 1;
```

If `customer_id` is a primary key, this query cannot return duplicates in that table; it is useful for staging or un-constrained import tables. For entity duplicates, group by business keys or appropriately normalized keys.

### 10.5. Profiling Over Time

Quality can shift after each deployment or data load. Measure by day/hour, source, pipeline version, and data segment to pinpoint when issues started.

For example, a sharp spike in invalid statuses right after a service deployment points to a mapping bug.

## 11. Building Quality Metrics

### 11.1. Rule Pass Rate

A common metric:

\[
Quality\ Rate = \frac{Records\ Passing\ Rule}{Total\ Records\ Checked} \times 100\%
\]

For instance, if 9,850 out of 10,000 profiles have a complete and valid email, the pass rate is 98.5%.

Define the denominator clearly: exclude out-of-scope records, specify eligible statuses, time windows, and valid exceptions.

### 11.2. Metrics to Track

| Dimension | Metric | Example Measurement |
|---|---|---|
| Validity | Invalid value rate | Rows with out-of-domain status / total rows in scope. |
| Completeness | Required field completeness | Rows having required field / total rows requiring that field. |
| Consistency | Reconciliation mismatch rate | Keys/groups with discrepancies / total reconciled groups. |
| Uniqueness | Duplicate entity rate | Suspected duplicate entities / total evaluated entities. |
| Timeliness | Freshness lag | Time from source update to availability at target. |
| Accuracy | Verified mismatch rate | Wrong values vs. authoritative source / total verified values. |

### 11.3. Never Collapse Everything into One Meaningless Score

A dataset with 99.9% validity yet a 15% duplicate rate may still be unusable for billing. A 95% average score can conceal a critical rule passing at only 60%.

Report each dimension and critical rule individually. If an overall score is reported, publish weights, scope, and thresholds so consumers understand it.

### 11.4. Severity and Thresholds

Not all violations carry equal impact:

- **Critical:** can cause wrong billing, legal violations, or corrupted data relationships.
- **High:** impacts core workflows or major reports.
- **Medium:** causes inconvenience or requires manual handling.
- **Low:** formatting quirks or optional fields.

Alert thresholds should reflect risk and baselines. For instance, any order referencing a non-existent customer may be critical, while a 2% missing product image rate might be medium.

## 12. Data Quality in ETL/ELT and the Lifecycle

### 12.1. Multi-Stage Checks

```mermaid
flowchart LR
    A["Data sources"] --> B["Ingest / raw"]
    B --> C["Schema and format checks"]
    C --> D["Standardize / transform"]
    D --> E["Business rule checks"]
    E --> F["Deduplicate / reconcile"]
    F --> G["Curated tables"]
    G --> H["Reports / applications"]
    C -.-> X["Quarantine errors"]
    E -.-> X
    F -.-> X
    X --> Y["Review / correction / replay"]
```

Do not check quality only after loading into reporting tables. Retaining raw data in a controlled manner supports traceability and replaying after mapping fixes, though raw zones also require retention, access control, and sensitive-data protection.

### 12.2. Raw, Staging, and Curated

- **Raw:** stores data closest to source, preserving provenance and batch load metadata.
- **Staging:** performs schema validation, parsing, standardization, and error flagging.
- **Curated:** publishes only data that passed required rules or carries transparent quality status.
- **Serving:** models tailored for apps/reports, potentially further aggregated or transformed.

Do not erase source provenance during transformations when traceability is needed. Record source system, source key, ingestion time, batch ID, and transform version as appropriate.

### 12.3. Reject, Quarantine, or Accept with Warning?

| Check Result | Typically Appropriate Action |
|---|---|
| Primary key violation or unprocessable structure | Reject record/batch per policy. |
| Missing core business mandatory field | Quarantine or block publication. |
| Malformed optional value | May accept with warning if intended use is unaffected. |
| Late-arriving yet valid data | Accept and tag as late arrival. |
| Exact duplicate with matching idempotency key | Skip replay or log duplicate event. |
| Uncertain entity duplicate | Route to review queue; do not auto-merge. |

Decisions depend on business impact. Neither drop an entire batch over one optional field nor publish corrupted data solely to hit row-count targets.

### 12.4. Idempotency and Duplicates from Reloads

Pipelines may re-run after errors. Without event keys or batch IDs, the same record can load twice. Use source keys, event IDs, or appropriate idempotency keys, and design upserts per data contract.

Do not use ingest timestamp as a unique identifier if the same event can be re-sent at a later time.

## 13. Consistency and Update Ordering in Distributed Systems

### 13.1. Late-Arriving or Out-of-Order Events

Suppose order statuses progress through PENDING, PAID, SHIPPED. An old PENDING event arriving after SHIPPED can regress state if the consumer blindly overwrites with the latest received event.

Use versions, sequence numbers, event timestamps, or state-transition rules. Producer clocks can skew; prefer reliable producer-side sequences or business versions whenever possible.

### 13.2. Source of Truth

For each attribute, designate which system is authoritative. For example:

- Inventory service owns stock levels.
- Order service owns order status.
- Customer service owns customer profiles.
- Payment provider or payment service owns payment confirmation status per contract.

If two sources can both write the same attribute without arbitration rules, data easily drifts.

### 13.3. Reconciliation

Periodic reconciliation can:

1. Select identical time intervals and scopes.
2. Compare counts by key or group.
3. Compare monetary/quantity totals under unified rules.
4. Identify missing keys, extra keys, and differing values.
5. Classify discrepancies by lag, mapping error, or dropped events.
6. Remediate from the authoritative source or replay events.
7. Re-run checks to confirm alignment.

Never overwrite source A with source B merely because B has a newer timestamp; first establish which source holds authority.

## 14. Handling and Remediating Bad Data

### 14.1. Fix at the Source Whenever Possible

If errors originate from input forms or producer services, fix validation/mapping at the source. Fixing only downstream copies allows errors to return on the next batch load.

### 14.2. Preserve Originals and Change History When Needed

For critical data, store before/after values, reason for correction, verification source, acting person/service, timestamp, rule/policy version, and related batch or request ID.

You do not need full history copies for every single field; apply based on risk and traceability needs.

### 14.3. Auto-Fix or Send to Review?

Auto-fixing is appropriate when transformations are unambiguous, approved, and reversible—such as trimming trailing whitespace on status codes per defined standards.

Route to human review when multiple values could be right, merging customer profiles, altering money/tax/payment statuses, modifying identity data, or deleting/suppressing legally or operationally significant records.

Never "clean" data by guessing values. If the right value is unknown, mark it unverified or request correction from the authoritative source.

### 14.4. Quarantine and Data Issue Queues

Erroneous records can be placed in quarantine alongside metadata:

- Violated rule ID.
- Source key and batch ID.
- Detection timestamp.
- Protected erroneous value.
- Processing status.
- Assigned owner.
- Fix result or rejection decision.

Quarantine is not indefinite storage. It requires access control, retention limits, and an issue-closure workflow.

## 15. Data Contracts and Ownership

### 15.1. Data Contracts

A data contract defines the agreement between producer and consumer:

- Schema, data types, and nullability.
- Field meanings and units of measurement.
- Valid value sets.
- Keys and uniqueness.
- Update and deletion rules.
- Frequency, latency, and freshness SLAs.
- Event versioning conventions.
- Schema evolution and backward compatibility processes.
- Quality rules and violation handling.

Switching `amount` to cents without updating the contract can silently corrupt reports even though types remain valid.

### 15.2. Data Owners and Data Stewards

- **Data owner:** accountable for defining purpose, semantics, and target quality levels.
- **Data steward:** maintains definitions, catalogs, rules, and coordinates issue resolution.
- **Producer team:** ensures emitted data honors the contract.
- **Consumer team:** validates incoming data before consumption and reports issues via agreed channels.
- **DBA/platform:** protects constraints, permissions, backups, and operational reliability.
- **Analytics/BI:** verifies metric logic, mappings, and reconciliation.

Data quality is not solely the DBA's job. The DBMS enforces structural rules, while business semantics and accuracy require confirmation from data owners.

## 16. Testing Data Quality

### 16.1. Unit Tests for Transformation Rules

Test normalization functions, status code mappings, total calculations, timezone handling, and deduplication logic against sample valid, invalid, and boundary inputs.

### 16.2. Schema/Contract Tests

Verify producers do not drop required fields, introduce breaking type changes, or emit out-of-domain values. Consumers verify they can read published schema versions.

### 16.3. Integration Tests

Load data through real pipelines and inspect constraints, FKs, row counts, aggregations, and error handling—covering retries, duplicate events, late-arriving events, and batch reruns.

### 16.4. Regression Tests

After schema, code, or mapping changes, re-run key quality checks on approved test fixtures or snapshots. Compare before/after metrics to catch unintended shifts.

### 16.5. Example Test Suite

| ID | Check | Expected Result |
|---|---|---|
| Q01 | Status in catalog | Out-of-domain values rejected or quarantined. |
| Q02 | Required field NULL | Blocked at the right business stage. |
| Q03 | Optional field NULL | Accepted if policy permits. |
| Q04 | Negative price | Rejected by CHECK or business rule. |
| Q05 | Missing FK parent | Orphan records never published. |
| Q06 | Duplicate composite key | No duplicate rows created within scope. |
| Q07 | Duplicate event replay | Business outcomes never doubled. |
| Q08 | Fuzzy duplicate profiles | Routed to matching/review workflow. |
| Q09 | Order total vs. line-item sum | Mismatch detected with trace preserved. |
| Q10 | Old event arrives after new event | Status does not regress contrary to rules. |
| Q11 | Pipeline rerun | Idempotent result, no duplicate loads. |
| Q12 | Missing data from source outage | Completeness/freshness degradation detected. |
| Q13 | Timezone shifts | Reporting dates remain faithful to business rules. |
| Q14 | Producer schema type change | Contract test catches before consumer breaks. |
| Q15 | Quarantined record fixed | Rules re-run and issue properly closed. |

## 17. Monitoring Quality in Production

### 17.1. What Should Dashboards Show?

- Pass rates by rule and quality dimension.
- Violating record counts by severity.
- Daily/weekly/monthly trends.
- Breakdown by source system, tenant, region, or producer version.
- Open issues, issue age, and resolution times.
- Freshness lag and failed batches.
- New vs. confirmed duplicates.
- Quarantine/rejection rates.
- Reconciliation mismatches per system.

### 17.2. Alert on Deviations, Not Only Absolute Thresholds

If baseline missing emails sit at 0.1% and suddenly jump to 8%, alert even if a hard ceiling hasn't been breached. Combine absolute caps, baseline deviations, error velocity, rule severity, and downstream impact.

### 17.3. Distinguish Data Errors from Legitimate Latency

A warehouse may lag the source by 5 minutes. If the SLA allows 10 minutes, this is not a freshness failure. Yet if no batch arrives for 30 minutes, alert.

Similarly, late-arriving events can be acceptable if pipelines support late arrivals. Define watermarks, partition-reprocessing rules, and markers for incomplete data.

### 17.4. Look Beyond Percentages

A 99.99% rate looks high, yet if the remaining 0.01% consists of high-value transactions or sensitive profiles, the impact can still be severe. Track absolute counts, severity, distribution, and impacted workflows.

## 18. Comprehensive Example: Checking Quality on an Orders Table

Suppose we have:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(14, 2) NOT NULL CHECK (unit_price >= 0),
    total_amount DECIMAL(14, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
```

Profiling queries:

**Status Validity**

```sql
SELECT COUNT(*) AS invalid_rows
FROM orders
WHERE status NOT IN (
    'PENDING', 'PAID', 'SHIPPED', 'CANCELLED'
);
```

**Total Amount Completeness**

```sql
SELECT COUNT(*) AS missing_total_rows
FROM orders
WHERE total_amount IS NULL;
```

In the schema above, NOT NULL already blocks NULLs; this query remains useful when profiling raw/staging sources lacking constraints.

**Consistency Between Quantity, Unit Price, and Total**

```sql
SELECT order_id, quantity, unit_price, total_amount
FROM orders
WHERE total_amount <> quantity * unit_price;
```

In real systems, incorporate discounts, taxes, fees, and rounding rules into the formula. The simple example illustrates mismatch detection.

**Customer Relationship Validity**

```sql
SELECT o.order_id, o.customer_id
FROM orders o
LEFT JOIN customers c
    ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
```

**Business Key Uniqueness in Staging**

```sql
SELECT source_system, source_order_id, COUNT(*) AS copies
FROM staging_orders
GROUP BY source_system, source_order_id
HAVING COUNT(*) > 1;
```

These queries are detection measurements. Upon finding errors, identify sources, classify, remediate per rules, and re-run checks; never delete rows just to push metrics to 100%.

## 19. Workflow for Resolving a Data Quality Issue

1. **Detect:** rule, profiling, or user reports issue.
2. **Log:** record issue ID, rule ID, source, timestamp, and severity.
3. **Scope:** identify tables, columns, partitions, batches, tenants, and producer versions.
4. **Assess impact:** determine affected reports, transactions, or users.
5. **Find root cause:** schema, validation, mapping, source, event order, retry, or manual edit.
6. **Decide remediation:** reject, quarantine, fix, approved merge, or accept exception.
7. **Fix at source:** stop new bad data from being produced.
8. **Fix existing data:** use controlled scripts with audits and reconciliation.
9. **Re-run pipelines/rules:** verify the fix.
10. **Monitor for recurrence:** track metrics post-deployment.
11. **Close issue:** document root cause, changes, and verification evidence.

```mermaid
flowchart TD
    A["Rule / profiling detects error"] --> B["Create data quality issue"]
    B --> C["Scope and assess impact"]
    C --> D["Find root cause"]
    D --> E{"Safe to auto-fix?"}
    E -->|"Yes"| F["Fix per approved rule"]
    E -->|"No"| G["Quarantine / owner review"]
    G --> H["Decide fix, merge, or reject"]
    H --> F
    F --> I["Re-run quality checks"]
    I --> J{"Criteria met?"}
    J -->|"No"| D
    J -->|"Yes"| K["Monitor and close issue"]
```

## 20. Common Mistakes in Managing Data Quality

| Misconception | Why It Is Wrong | Right Understanding |
|---|---|---|
| "Enforcing data types makes data accurate." | Types only check representation, not real-world truth. | Validity and accuracy are different dimensions. |
| "NULL is always an error." | NULL can indicate unknown or not applicable. | Define completeness by context and stage. |
| "No NULLs means complete." | Empty strings, dummy numbers, or placeholders may be hiding. | Check for empty strings and placeholders too. |
| "UNIQUE email guarantees no duplicate customers." | One person can have multiple emails; multiple people can share one email. | Define entities and suitable business keys. |
| "Two identical names mean the same person." | Names are insufficient to distinguish entities. | Match on multiple attributes with review. |
| "FKs guarantee all business data is consistent." | FKs only protect referential links. | Add business rules and reconciliation. |
| "Matching row counts mean two systems agree." | Two datasets can have different rows yet equal counts. | Compare keys, values, and aggregates across identical scopes. |
| "Fixing data in the warehouse is enough." | Sources keep emitting bad data. | Fix root cause at the producer/source. |
| "Auto-merge all fuzzy duplicates." | False positives mix two separate entities. | Use thresholds, evidence, and human approval. |
| "One composite quality score suffices." | Averages hide severe failures in one dimension. | Track individual rules and severities. |
| "Pipeline succeeded means data is good." | Jobs can load all rows with wrong mappings or logic. | Check quality post-transform and reconcile. |
| "Disable constraints for fast loading and re-enable later." | Bad data can slip into the serving layer. | Enforce validation, re-enabling, and verification before publishing. |

## 21. Design and Operations Checklist

Before putting a dataset into production use:

- Are data purpose and consumers defined?
- Are schema, types, units, and timezones specified?
- Which fields are mandatory, optional, or conditionally required by status?
- Are value domains and reference catalogs defined?
- Do primary keys, unique keys, and foreign keys match business semantics?
- Are cross-field, cross-table, and cross-system consistency rules defined?
- Are exact and fuzzy duplicate rules established?
- Is there a designated source of truth for each attribute?
- Are data contracts and versioning in place?
- Does the pipeline separate raw/staging/quarantine/curated appropriately?
- Are metrics, baselines, severities, and alerts configured?
- Are owners and issue-resolution workflows assigned?
- Are retries, replays, late events, and schema changes tested?
- Are lineage, batch IDs, and transform versions tracked for traceability?
- Are retention and access permissions properly applied to raw/quarantine data?

## 22. Scenario Exercises

**Scenario 1 — Valid but Inaccurate.** The birth date field holds `1990-05-12`, valid in format and range. The user confirms their real birth date is `1991-05-12`. Which dimension failed?

**Hint:** validity passed, yet accuracy failed. Reconcile with an authoritative source and remediate via procedure.

**Scenario 2 — Is NULL Valid?** `delivered_at` is NULL for an order currently in `PENDING` status. Is this missing data?

**Hint:** not necessarily. Completeness rules must depend on status; this field is mandatory only once delivered.

**Scenario 3 — Empty Strings.** `COUNT(email)` shows 100% of rows have an email, yet some rows hold empty strings. Why is the metric misleading?

**Hint:** `COUNT(column)` skips NULLs, not empty strings. Measure NULLs, `TRIM(email) = ''`, and rule-defined placeholders.

**Scenario 4 — Invalid Status.** The table contains status `PAYED` outside the catalog. How should this be handled?

**Hint:** confirm the right value from source/workflow, fix producer mapping, route existing rows through remediation, and add constraints/checks.

**Scenario 5 — Orphan FK.** An order references a non-existent `customer_id`. Should the order simply be deleted?

**Hint:** not before determining root cause and business meaning. Maybe the customer was mistakenly deleted, events arrived before the parent, or source mapping broke. Quarantine/repair from authoritative sources.

**Scenario 6 — Total Mismatch.** `total_amount` differs from `quantity * unit_price`. Can you conclude the row is wrong?

**Hint:** not yet. Factor in discounts, taxes, fees, currencies, and rounding. Write the full business rule before flagging.

**Scenario 7 — Duplicate Email.** Two profiles share an email yet have different names. Should they be merged?

**Hint:** not yet. They could share a contact email; collect additional verification attributes, history, and run a review process.

**Scenario 8 — Fuzzy Match.** Two customers have similar names and the same city, yet different phone numbers. Is a high similarity score enough to merge?

**Hint:** no. Evaluate confidence, conflicting evidence, and impact; route uncertain cases to review.

**Scenario 9 — Duplicate Events.** A consumer receives the same event twice after a retry. The orders table now has two rows. Where must the fix go?

**Hint:** use event IDs/idempotency keys and suitable unique constraints; the consumer must process idempotently.

**Scenario 10 — Warehouse Lag.** Source data is 3 minutes ahead of the warehouse while the freshness SLA allows 10 minutes. Is this an inconsistency?

**Hint:** it is a temporary lag within SLA. Distinguish acceptable eventual consistency from persistent mismatches.

**Scenario 11 — Two Sources Editing Address.** CRM and shipping have different addresses. Which source is right?

**Hint:** designate a source of truth per attribute/purpose. Never pick purely by timestamp without ownership rules.

**Scenario 12 — High Average Pass Rate.** A dataset shows 99.8% completeness yet 20% of corporate profiles lack a mandatory tax ID. How should the dashboard show this?

**Hint:** segment by customer type and severity. A table-wide average masks an important violating group.

**Scenario 13 — Email Normalization.** A team strips dots and `+tag` suffixes to deduplicate emails. What is the risk?

**Hint:** not all email providers treat addresses identically. Distinct addresses could be wrongly merged; normalize only per verified provider rules.

**Scenario 14 — Constraints Disabled During Bulk Load.** A pipeline disables FKs to load quickly and forgets to re-check before publishing. Consequence?

**Hint:** orphan data can enter the serving layer. Validate/reconcile, re-enable constraints via DBMS-supported mechanisms, and verify before publishing.

**Scenario 15 — Fixing Downstream.** A team directly edits 500 wrong rows in the warehouse without fixing the source service. What can happen?

**Hint:** the next batch can overwrite edits and reintroduce errors. Fix the producer/mapping, then backfill or replay data properly.

## Summary

**Data quality must be defined and measured relative to intended use.** Validity checks whether values obey types and rules; completeness checks whether required data is present; consistency checks whether fields, relationships, and systems agree per rules; uniqueness checks whether an entity is unintentionally represented multiple times.

Database constraints like PRIMARY KEY, UNIQUE, FOREIGN KEY, NOT NULL, and CHECK enforce many rules at write time. Data profiling, SQL checks, reconciliation, data contracts, and pipeline validations catch issues constraints cannot cover—especially accuracy, fuzzy duplicates, and cross-system discrepancies.

Start with clear rules, measure baselines, classify errors by severity, fix at the source whenever possible, quarantine uncertain records, and re-run checks after fixes. **Data quality is an ongoing discipline across the entire data lifecycle**, not a one-time cleanup step before generating reports.
