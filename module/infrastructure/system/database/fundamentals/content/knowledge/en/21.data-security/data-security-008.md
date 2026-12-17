# Sensitive Data, Data Masking, and Test Environments

A development team needs a copy of data to reproduce a query bug, verify migrations, and benchmark performance. The production database holds real names, emails, phone numbers, addresses, and transaction histories. If copied verbatim onto personal laptops or test environments, many people and auxiliary systems can access data without production authorization.

How do you retain enough data structure, relationships, and characteristics for testing while reducing the risk of exposing information about customers, employees, or partners?

**Data masking** is a set of techniques that replace, transform, hide, or restrict sensitive data to reduce the ability to identify or exploit information in a given context. This lesson belongs to the **Data Security** chapter of the **DATABASE_FUNDAMENTALS** module. The content connects table design, keys, integrity constraints, SQL, transactions, and database operations.

After this lesson, learners can:

1. Identify sensitive data and classify data by risk level.
2. Distinguish masking, anonymization, pseudonymization, tokenization, encryption, and synthetic data.
3. Design a controlled test-data copy workflow that preserves key relationships and data quality.
4. Choose a masking technique suited to the testing objective and re-identification risk.
5. Protect data across test databases, logs, exports, backups, CI/CD pipelines, and analytics tools.

Primary SQL examples use **PostgreSQL**. Some concepts apply broadly, though masking features, metadata permissions, encryption, and exact syntax differ across DBMSs and versions.

## 1. What Is Sensitive Data?

Sensitive data is data that must be protected because unauthorized access, disclosure, alteration, or misuse could harm individuals, organizations, or systems. Sensitivity depends on content, linkability with other sources, usage context, and applicable regulations.

Example in a sales system:

| Data Category | Examples | Risk if Exposed |
| --- | --- | --- |
| Direct identifiers | Full name, email, phone number, ID document number. | Directly identifying or contacting a person. |
| Indirect identifiers | Birth date, postal code, gender, location, occupation. | Combining multiple attributes to identify a person. |
| Financial data | Account number, payment history, balance, invoices. | Fraud, scams, or exposing financial status. |
| Authentication data | Passwords, password hashes, session tokens, API keys. | Account takeover or lateral intrusion. |
| Health data | Diagnoses, prescriptions, lab test results. | Disclosure of private information and discrimination. |
| Behavioral data | Purchase history, searches, location, activity. | Inferring preferences, habits, or identity. |
| Organizational data | Contracts, internal pricing, business plans, HR data. | Exposing trade secrets or disrupting operations. |

**Columns named `email` or `phone` are not the only sensitive ones.** A combination of seemingly harmless attributes can identify an individual when linked with public data or other datasets.

### 1.1. Direct and Indirect Identifiers

- **Direct identifier:** an attribute that can identify a person relatively directly, such as personal email or phone number.
- **Indirect identifier (quasi-identifier):** an attribute that can identify when combined with other attributes, such as birth year, region, and occupation.

For example, knowing only that someone lives in a major city is not enough to identify them. Yet combining exact birth date, neighborhood, rare job title, and transaction timestamp can narrow down to a single person.

### 1.2. Classify Data Before Masking

A practical workflow must classify **columns, tables, files, and free-form content**:

| Suggested Classification Level | Examples | Typical Handling |
| --- | --- | --- |
| Public | Published product catalog. | Can be used in testing if it contains no internal info. |
| Internal | Config codes, operational statistics. | Restrict users and environments; review before export. |
| Confidential | Contract pricing, partner data. | Grant on a need-to-know basis; use dummy or masked data in tests. |
| Highly sensitive | Personal identifiers, financial, health, credentials. | Prefer synthetic/dummy data; if masked real data is needed, apply strict workflow and verification. |

This is an illustrative classification model and does not replace organizational data-classification policies or legal obligations in your jurisdiction.

## 2. Why Do Test Environments Also Need Protection?

Test, development, staging, demo, and analytics environments often have broader access than production. Debugging tools, SQL logs, dump files, notebooks, CI artifacts, and copies on developer machines can expand data exposure.

A copy of production data remains sensitive **even after leaving the production server**. Renaming a database from `prod` to `test` does not reduce the sensitivity of the data inside.

### 2.1. Commonly Overlooked Leakage Paths

- SQL dumps downloaded to personal laptops.
- CSV/Excel files exported from admin interfaces.
- Application logs recording requests/responses or SQL statements with real values.
- Screenshots containing names, emails, addresses, or tokens.
- CI/CD artifacts retaining database snapshots or fixture files.
- Staging backups retained longer than planned.
- Data sent to testing vendors, consultants, or SaaS tools.
- Copies inside data warehouses, notebooks, caches, and BI tools.

### 2.2. Risks Are Not Limited to "External Intruders"

Someone with a valid account in a test environment may still have no business justification to view real customer data. Risks can arise from:

- Broader permissions than necessary.
- Uncontrolled or shared workstations.
- Test environments having weaker network security than production.
- Data lingering indefinitely without an owner or deletion schedule.
- Copies shared via email/chat or external services.
- Developers accidentally placing real data into fixtures, unit tests, or documentation examples.

**Principle:** lower availability criticality in an environment does not justify lowering data protection.

## 3. Distinguishing Masking, Anonymization, Pseudonymization, Tokenization, and Encryption

These terms are related but not synonymous. Picking the wrong technique can create a false sense of security while data remains linkable or recoverable.

| Technique | How It Works | Recoverable / Linkable? | Typical Goal |
| --- | --- | --- | --- |
| **Data masking** | Replaces, obscures, transforms, or limits displayed/used values. | Depends on method; may be irreversible or reversibly mapped. | Produce less sensitive data for test/demo or restrict display. |
| **Anonymization** | Transforms data so individuals can no longer be identified by reasonable means in the given context. | Should no longer allow reasonable re-identification; risk assessment still required. | Analytics/sharing once identification risk is sufficiently reduced. |
| **Pseudonymization** | Replaces identifiers with pseudonyms; still linkable via mapping tables or auxiliary data. | Yes, if keys/mapping tables or auxiliary data remain. | Reduce identity exposure during controlled processing. |
| **Tokenization** | Replaces values with tokens; a token vault or mapping service manages linkage. | Typically reversible via the protected token system. | Reduce storing/displaying original values across multiple systems. |
| **Encryption** | Transforms via cryptographic algorithms and keys so those without the key cannot read it. | Decryptable when holding the proper key. | Protect confidentiality in storage/transit. |
| **Redaction** | Removes or obscures specific portions, e.g., keeping only the last four digits. | Removed portion may not be recoverable from output; remainder may still identify. | Minimal display or removing unnecessary fields. |
| **Synthetic data** | Generates new data from rules or models without directly copying real individual records. | No mapping to real people needed if generated properly; models can still leak if memorized. | Testing, demos, development, and load testing. |

### 3.1. Masking Does Not Automatically Mean Anonymization

For example, replacing `lan.nguyen@example.com` with `user-001@example.test` is masking. If a separate table stores that `user-001` corresponds to the real person, the data is pseudonymized, not anonymized.

Even if the mapping table is deleted, fields such as exact birth date, address, rare transactions, and timestamps can enable linking against external sources. Evaluate **the entire record and sharing context**, not just direct identifier columns.

### 3.2. Pseudonymization Still Requires Protection Like Sensitive Data

Pseudonyms can preserve record linkage across tables or runs. That linkage is valuable for testing, yet it also means anyone with broad enough access can infer one person's behavior across records.

Restrict:

- Who can access mapping tables or token vaults.
- Who can join pseudonymized data with identifying sources.
- Purpose and retention period of pseudonyms.
- Exporting pseudonyms to other environments.

## 4. Principles for Choosing a Masking Approach

Before writing SQL or picking a masking tool, answer:

1. **What is the testing goal?** UI verification, business rules, migrations, reporting, or performance?
2. **Which fields are truly needed?** Can columns be dropped or synthetic data used instead of copying?
3. **Which relationships must be preserved?** PK/FK, uniqueness, distributions, chronological order, customer cohorts, or transaction statuses.
4. **What linkage level is needed?** Does the same customer always need the same pseudonym across tables/runs?
5. **Who will have access?** Developers, QA, vendors, CI runners, analysts, or demo users?
6. **How long will the copy exist?** Is there an expiration, deletion, and verification schedule?
7. **Is the data still re-identifiable?** Are there quasi-identifiers or reference sources?
8. **Is the process repeatable and auditable?** Are rule versions, constraint checks, and approvals logged?

### 4.1. Data Minimization

Bring into test environments only the data needed for the test goal. For example:

- Customer-list UI tests may need only fake names, fake emails, statuses, and dummy IDs.
- Billing tests may need quantities, unit prices, taxes, discounts, and statuses—not real names, home addresses, or phone numbers.
- Email integration tests can use a sandbox mailbox or domain that never delivers to real people.
- Authorization tests can use dummy accounts with matching roles, without copying production passwords/tokens.

**Dropping unnecessary fields is usually safer and simpler than keeping them and trying to mask them.**

### 4.2. Preserve the Properties Needed for Testing

Masking must not destroy essential characteristics:

| Test Goal | Properties to Preserve |
| --- | --- |
| Relational constraints | Valid PK/FK, cardinality, and parent–child relationships. |
| Email validation | Valid format, uniqueness if required by business rules, sandbox domain. |
| Search testing | Prefixes, lengths, Unicode characters, diacritics, and normalization rules. |
| Authorization testing | Roles, privileges, tenants, and row scopes. |
| Report testing | Distributions, groupings, outliers, timestamps, and required aggregations. |
| Load testing | Row counts, distribution skew, record sizes, and data hot spots. |

If every phone number is replaced with the same string, a `UNIQUE(phone)` check fails even though production data is valid. If every order is placed on the same date, monthly reports are no longer representative.

## 5. Common Data Masking Methods

### 5.1. Substitution with Synthetic Values

Replace names, emails, phone numbers, or addresses with generated test values:

| Before Processing (Mock Example) | After Processing |
| --- | --- |
| Nguyễn An | Test User 001 |
| an@example.com | user-001@example.test |
| 0901234567 | TEST-PHONE-000001 |
| 12 Đường A, Quận B | Test Address 001 |

Use example/test domains such as `example.test` or an organization-managed sandbox domain. Never generate random emails/phone numbers that might point to real people.

### 5.2. Generalization — Reducing Precision

Replace exact values with broader buckets:

- Exact birth date → birth year or age bracket.
- Street address → district, province, or region.
- Exact income → income band.
- Timestamp to the second → date or month.

Generalization retains partial analytical value, though it lowers precision. Overly wide buckets can make date- or age-dependent business tests unsuitable.

### 5.3. Suppression — Removing Fields or Records

Drop unneeded columns outright, set optional fields to `NULL`, or exclude unnecessary records. Suppression is simple, yet can impact:

- `NOT NULL` constraints.
- Unique keys.
- Mandatory business rules.
- Statistical outputs and edge-case coverage.

Do not set `NULL` mechanically if production forbids `NULL`; substitute a valid synthetic value when the schema must be preserved.

### 5.4. Shuffling — Swapping Values

Swap values across rows, such as redistributing names or area codes. Shuffling preserves overall distributions but breaks relationships among attributes of the same person.

If only emails are shuffled while addresses, birth dates, and transaction histories remain intact, attribute combinations can still identify real people. Shuffling does not automatically ensure anonymization.

### 5.5. Date Shifting

Shift all dates by a fixed offset or shift per entity to reduce temporal linkage:

- Shifting by the same number of days dataset-wide preserves intervals between events across the dataset.
- Shifting per customer reduces cross-customer linkage, though it disrupts cross-customer chronological ordering.
- Shifting by multiples of seven days preserves day of week.

If reports compare seasons, holidays, or statutory dates, date shifting can skew conclusions. Timestamps can also act as quasi-identifiers when paired with public events.

### 5.6. Bucketing and Perturbation

- **Bucketing:** rounding or grouping amounts into intervals, e.g., 1,234,567 VND into the 1.2–1.3 million band.
- **Perturbation:** adding controlled noise to numeric or temporal values.

These preserve statistical trends while altering individual records. For accounting, billing, or reconciliation tests, use synthetic data with deterministic expected results rather than arbitrary noise.

## 6. Static Masking Workflow for Test Copies

**Static data masking** transforms data in a controlled copy/staging area and produces a masked dataset for test environments. This is common when developers and QA need a stable dataset over time.

```mermaid
flowchart TD
    A["Approve purpose and scope"] --> B["Classify sensitive fields"]
    B --> C["Extract to restricted staging"]
    C --> D["Apply masking rules"]
    D --> E["Verify quality and re-identification risk"]
    E --> F{"Checks pass?"}
    F -->|No| D
    F -->|Yes| G["Export masked dataset"]
    G --> H["Load into test environment"]
    H --> I["Restrict access and retention"]
    I --> J["Delete staging, mapping, and temp copies per policy"]
```

### 6.1. Operational Steps

1. **Identify owner and obtain approval:** document purpose, target environment, recipients, and expiration.
2. **Inventory data:** tables/columns, direct identifiers, quasi-identifiers, free-form text, attachments, and related logs.
3. **Minimize data:** select only the tables, columns, and date range needed for testing.
4. **Controlled extraction:** use a read-only account, encrypted transport, and isolated staging; never download raw data to personal machines.
5. **Transform:** apply mapping, substitution, generalization, date shifting, suppression, or synthetic data.
6. **Verify relationships and quality:** PK/FK, uniqueness, distributions, constraints, edge cases, and business rules.
7. **Assess re-identification:** test joining quasi-identifiers with plausible reference sources.
8. **Approve release:** export the masked copy only after checks pass and the responsible owner approves.
9. **Load and authorize:** dedicated test accounts, least privilege, never reuse production credentials.
10. **Clean up:** delete staging, mappings, intermediate files, artifacts, and temporary backups on schedule; verify deletion.

### 6.2. The Original Copy Must Be Protected Throughout the Pipeline

Masking helps little if the raw copy was copied to an uncontrolled location before transformation. The pipeline must:

- Run inside a trusted processing zone with restricted operators.
- Encrypt data in transit and at rest per the risk model.
- Separate source-reading, processing, and test accounts.
- Never write original values to logs or error messages.
- Restrict temporary copies and download rights.
- Record who ran the pipeline, rule version, timestamp, and verification results.

### 6.3. Never Mask Directly in Production to Produce Test Copies

Never run masking `UPDATE` scripts directly on production just to extract a copy. A mapping bug, wrong `WHERE` clause, or incomplete rollback can corrupt real data.

Normally, process a snapshot/copy in isolated staging and export only verified masked data. If an architecture requires in-place processing, it demands a separately approved procedure with backups, transaction control, script testing, and a recovery plan.

## 7. PostgreSQL Example: Creating a Test Dataset While Preserving Key Relationships

Consider a sales system with customers and orders. The test copy must keep customer–order relationships without keeping real names, emails, phones, or production IDs.

**This example uses mock data and a protected staging schema.** Do not run directly on production. The `secure_stage` and `test_data` schemas must be created first in a practice database.

### 7.1. Mock Source Structure

```sql
CREATE SCHEMA secure_stage;
CREATE SCHEMA test_data;

CREATE TABLE secure_stage.customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT,
    city TEXT,
    birth_date DATE
);

CREATE TABLE secure_stage.orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES secure_stage.customers(customer_id),
    ordered_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL,
    status TEXT NOT NULL,
    note TEXT
);
```

In a real system, these tables may have more columns and constraints. Inventory JSON columns, addresses, notes, attachments, and audit metadata as well; PII often hides in free-form fields rather than obviously named columns.

Run the illustrative DDL in a fresh practice database or a schema dedicated to this lesson. Placing two schemas side by side in the same database **does not by itself create a security boundary**; real environments need separate privileges, accounts, and network zones, and may need separate databases/instances for sensitive staging.

### 7.2. Illustrative Mock Data

```sql
INSERT INTO secure_stage.customers
    (customer_id, full_name, email, phone, city, birth_date)
VALUES
    (101, 'Nguyen An', 'an@example.invalid', 'TEST-PHONE-SOURCE-001',
     'City A', DATE '1990-03-12'),
    (102, 'Tran Binh', 'binh@example.invalid', 'TEST-PHONE-SOURCE-002',
     'City B', DATE '1985-08-25'),
    (103, 'Le Chi', 'chi@example.invalid', NULL,
     'City A', DATE '1995-11-04');

INSERT INTO secure_stage.orders
    (order_id, customer_id, ordered_at, total_amount, status, note)
VALUES
    (9001, 101, TIMESTAMPTZ '2026-10-01 09:00:00+07',
     1250000, 'confirmed', 'Deliver during business hours'),
    (9002, 101, TIMESTAMPTZ '2026-10-05 10:30:00+07',
     450000, 'shipped', 'Customer called before delivery'),
    (9003, 102, TIMESTAMPTZ '2026-10-06 14:00:00+07',
     800000, 'draft', NULL),
    (9004, 103, TIMESTAMPTZ '2026-10-08 16:00:00+07',
     2100000, 'confirmed', 'Do not leave package at door');
```

These are sample values, not real customer data. In a real pipeline, the source snapshot must still be treated as sensitive data until masking verification completes.

### 7.3. Creating Temporary Mapping Tables

To keep relationships consistent between customers and orders, create mappings inside a protected processing session. Mappings exist only temporarily and are never exported to the test environment.

```sql
BEGIN;

CREATE TEMP TABLE customer_mask_map
ON COMMIT DROP
AS
SELECT
    customer_id AS source_customer_id,
    'TEST-CUST-' ||
        lpad(row_number() OVER (ORDER BY customer_id)::text, 6, '0')
        AS test_customer_id,
    'Test User ' ||
        lpad(row_number() OVER (ORDER BY customer_id)::text, 6, '0')
        AS test_full_name,
    'user-' ||
        lpad(row_number() OVER (ORDER BY customer_id)::text, 6, '0')
        || '@example.test' AS test_email,
    'TEST-PHONE-' ||
        lpad(row_number() OVER (ORDER BY customer_id)::text, 6, '0')
        AS test_phone,
    'Test Region ' ||
        (row_number() OVER (ORDER BY customer_id) % 3 + 1)::text
        AS test_city,
    (floor(random() * 11)::integer - 5) * 7 AS date_shift_days
FROM secure_stage.customers;

CREATE TEMP TABLE order_mask_map
ON COMMIT DROP
AS
SELECT
    order_id AS source_order_id,
    'TEST-ORDER-' ||
        lpad(row_number() OVER (ORDER BY order_id)::text, 8, '0')
        AS test_order_id
FROM secure_stage.orders;
```

The two temporary tables retain source keys for joining during transformation. They live within a bounded session/transaction; upon commit, `ON COMMIT DROP` instructs PostgreSQL to drop the temporary tables. With real data, mappings may need to be managed by a dedicated masking tool with its own deletion/verification policy.

**Note on the example:** `random()` here only generates an illustrative date offset, not a cryptographic token generator. Test IDs are numbered for readability and can reveal record counts/ordering; for genuinely sensitive data, choose random tokens from a CSPRNG or a controlled masking tool instead of sequential IDs if that leaks information.

### 7.4. Creating the Masked Customers Table

```sql
CREATE TABLE test_data.customers (
    customer_id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL,
    city TEXT
);

INSERT INTO test_data.customers (
    customer_id, full_name, email, phone, city
)
SELECT
    test_customer_id,
    test_full_name,
    test_email,
    test_phone,
    test_city
FROM customer_mask_map;
```

The test table contains no `source_customer_id`, original email, original phone, or exact birth date. Email values belong to a test-reserved domain; phone numbers use a non-routable prefix.

### 7.5. Creating the Orders Table and Synchronizing Foreign Keys

```sql
CREATE TABLE test_data.orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL
        REFERENCES test_data.customers(customer_id),
    ordered_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL,
    status TEXT NOT NULL,
    note TEXT
);

INSERT INTO test_data.orders (
    order_id, customer_id, ordered_at,
    total_amount, status, note
)
SELECT
    om.test_order_id,
    cm.test_customer_id,
    o.ordered_at + cm.date_shift_days * INTERVAL '1 day',
    round(o.total_amount / 1000.0) * 1000,
    o.status,
    CASE
        WHEN o.note IS NULL THEN NULL
        ELSE '[TEST NOTE]'
    END
FROM secure_stage.orders AS o
JOIN customer_mask_map AS cm
  ON cm.source_customer_id = o.customer_id
JOIN order_mask_map AS om
  ON om.source_order_id = o.order_id;

COMMIT;
```

Result:

- Each source customer maps to a stable test ID within this run.
- All orders for the same customer reference the same `test_customer_id`.
- Order IDs are also replaced with test IDs.
- Order dates are shifted by the same offset per customer, preserving intervals between that customer's orders.
- Amounts are rounded to thousands for illustration; if testing exact billing math, create dedicated synthetic data with controlled expected results.
- Free-form notes are replaced completely because they may contain PII.

### 7.6. Verifying Foreign Keys and Uniqueness

```sql
SELECT COUNT(*) AS order_count
FROM test_data.orders;

SELECT COUNT(*) AS customers_without_orders
FROM test_data.customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM test_data.orders AS o
    WHERE o.customer_id = c.customer_id
);

SELECT email, COUNT(*)
FROM test_data.customers
GROUP BY email
HAVING COUNT(*) > 1;

SELECT COUNT(*) AS invalid_customer_references
FROM test_data.orders AS o
LEFT JOIN test_data.customers AS c
  ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
```

The final query must return 0 invalid rows (count equal to 0) if the tables and FKs were loaded properly. Add checks for row counts, value domains, `NOT NULL`, uniqueness, distributions, timestamps, statuses, and your real system's business rules.

**Key point:** numbered test IDs in the example are for illustration only. If source IDs, ordering, or record counts are also sensitive, replace them with random tokens and evaluate which attributes could still re-link records.

## 8. Synthetic Data and When to Prefer It

**Synthetic data** is newly generated data built from rules, distributions, or models to mimic system characteristics. It can be generated manually, via scripts, data-generation tools, statistical models, or machine-learning models.

Example synthetic customer data:

```sql
INSERT INTO test_data.customers (
    customer_id, full_name, email, phone, city
)
VALUES
    ('SYN-CUST-0001', 'Synthetic User 1',
     'synthetic-1@example.test', 'TEST-PHONE-100001', 'Test Region 1'),
    ('SYN-CUST-0002', 'Synthetic User 2',
     'synthetic-2@example.test', 'TEST-PHONE-100002', 'Test Region 2');
```

### 8.1. Advantages

- No need to copy real customer records directly.
- Can craft rare edge cases such as huge quantities, rejected negative prices, `NULL` data, or unusual statuses.
- Can produce small, deterministic, repeatable test suites.
- Easy to generate large volumes for performance testing without copying all of production.
- Can control email domains, phone numbers, addresses, and tokens to avoid contacting real people.

### 8.2. Limitations

- Fake data may fail to reflect real distributions, skew, correlations, or time series.
- Overly clean datasets can miss bugs caused by legacy or inconsistent data.
- Generative models trained on real data can memorize or reproduce rare patterns if not evaluated.
- Data generated without obeying constraints can make tests unrepresentative.

### 8.3. Combining Synthetic Data and Masked Data

A sound strategy:

- Use synthetic data for unit tests, integration tests, demos, and most development environments.
- Use controlled static masking when production data distributions or relationships must be reproduced.
- Use very small, minimized snapshots for specific bugs, with approval and expiration.
- Use fixed fixtures with known expected results for logic tests.

No single method fits every situation. Testing goals dictate how closely real data must be mirrored.

## 9. Static Masking vs. Dynamic Masking

| Characteristic | Static Masking | Dynamic Masking |
| --- | --- | --- |
| Timing | Transforms a copy before provisioning an environment. | Masks values at query/display time based on user or policy. |
| Stored data | Test copy contains transformed data. | Original data may still reside in the source table. |
| Best suited for | Developers/QA needing a stable dataset. | Limiting display for users or roles within a system. |
| Risks | Originals and mappings can leak inside the pipeline. | High privileges, alternate access paths, exports, or backups can expose original data. |
| Testability | Consistent data in test environments. | Can verify role-based UI views, yet still relies on source data. |

### 9.1. Dynamic Masking Does Not Replace Authorization

Dynamic masking typically alters how values are displayed, and does not necessarily prevent users from accessing original data via other queries, other views, exports, stored procedures, or higher privileges.

**Masking is not a standalone security boundary.** Combine table/column privileges, views, row-level security, export controls, auditing, and protection of privileged accounts.

### 9.2. PostgreSQL Example View Partially Masking Emails

Suppose the `customers` table stores real emails and only one group of users is allowed to see full values. You can create a view for a group needing only display info:

```sql
CREATE VIEW customer_public_view AS
SELECT
    customer_id,
    full_name,
    CASE
        WHEN email IS NULL THEN NULL
        WHEN position('@' IN email) > 1
            THEN left(email, 1) || '***' ||
                 substring(email FROM position('@' IN email))
        ELSE '***'
    END AS masked_email
FROM customers;

REVOKE ALL ON customers FROM app_readonly;
GRANT SELECT ON customer_public_view TO app_readonly;
```

This is a minimal privilege example; you must verify owners, schema privileges, inherited role privileges, view security semantics, and other access paths. Never grant read privileges on the base table to `app_readonly` if the goal is to show only masked values.

The example might display `a***@example.com`; it still reveals the domain and first character, so it may be insufficient if recipients have reference sources. Choose masking granularity based on risk and purpose.

## 10. Tokenization and Managing Mapping Tables

Tokenization replaces original values with tokens carrying no direct meaning. A token vault or mapping-management service can resolve tokens back to original values for authorized workflows.

Example:

| Original Value | Token |
| --- | --- |
| Real customer ID | `tok_cus_8f...` |
| Real email | `tok_eml_2a...` |
| Real account number | `tok_acc_7c...` |

Tokens must not be created by prepending a prefix to the original value, Base64-encoding, or unsalted/keyless hashing and treated as secure.

### 10.1. Mapping Tables Are Sensitive Assets

If the system keeps a table:

```text
token_id -> original_value
```

anyone permitted to read the table can link tokens back to original data. Mapping tables must:

- Be stored separately from test databases.
- Be encrypted at rest/in transit with restricted access accounts.
- Audit reverse-lookup operations.
- Have retention limits, revocation, and deletion procedures.
- Never be exported alongside the masked dataset.

### 10.2. Unkeyed Hashing Is Not Safe Masking

Emails, phone numbers, or identifiers have predictable value domains. Using unkeyed `SHA256(email)` allows an attacker to hash a list of candidate emails and match them.

Keyed HMAC can reduce dictionary-guessing risk when the key is well protected, yet the output remains **consistently linkable** and can enable tracking the same person across multiple datasets. If the key leaks, risk rises sharply.

Never invent ad-hoc hash-based tokenization. Use vetted cryptographic libraries or tokenization services, manage keys separately, and design tokens for actual linkage requirements.

## 11. Data Commonly Overlooked During Masking

Masking only `name`, `email`, and `phone` columns may fall short.

### 11.1. Free-Form Content

Fields like `note`, `description`, `comment`, `support_message`, `address_detail`, or JSON can hold:

- Freely entered names and phone numbers.
- Delivery addresses.
- Health or financial information.
- Order IDs, emails, tokens, or URLs with secret parameters.
- Complaint details or staff correspondence.

Without reliable detection/redaction, replacing all free-form content with synthetic text or dropping the field is safer than relying on simple regexes.

### 11.2. Attachments and Metadata

PDFs, images, audio files, and scanned documents can hold sensitive data in contents or metadata:

- Author names, machine names, local file paths.
- EXIF/GPS tags in images.
- OCR text, signatures, QR codes.
- Filenames or folder paths containing customer IDs.
- Comments, revision history, and embedded objects in documents.

Do not merely rename files. Process both contents and metadata, or exclude attachments from test datasets.

### 11.3. Logs, Events, Caches, and Backups

Masking primary tables does not automatically mask:

- Audit/event tables.
- Change data capture (CDC), message queues, and dead-letter queues.
- Search indices, caches, and materialized views.
- Backups, snapshots, replicas, and old exports.
- Application logs, tracing, error reporting, and analytics.

Inventory data flows from source to consumers so no copy is missed.

## 12. Post-Masking Data Quality

A masked dataset is useful only if it still meets testing goals without reintroducing old risks.

### 12.1. Verifying Relational Integrity

- Every FK points to an existing parent row.
- PKs remain unique and non-`NULL`.
- Unique constraints remain valid after substitution.
- One-to-many/many-to-many relationships preserve needed cardinality.
- History, audit, and detail tables use one consistent mapping.

### 12.2. Verifying Domains and Distributions

- Values stay within valid application domains.
- `NULL` ratios, statuses, age brackets, or regions remain suited to the goal.
- Skewed distributions and rare cases are preserved or synthesized deliberately.
- Dates preserve needed testing intervals.
- Aggregations have known expected results.

### 12.3. Verifying Re-Identification Risk

- No direct identifiers remain outside approved scope.
- Quasi-identifiers do not form overly small or easily matched groups.
- No real data remains in free-text, files, logs, or metadata.
- No mapping/token vault exists in the target environment.
- The test copy cannot easily be joined with public sources or other exports to deduce identity.

### 12.4. Query-Based Verification

PostgreSQL example checking orphan FKs:

```sql
SELECT COUNT(*) AS orphan_orders
FROM test_data.orders AS o
LEFT JOIN test_data.customers AS c
  ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
```

Checking duplicate emails:

```sql
SELECT email, COUNT(*)
FROM test_data.customers
GROUP BY email
HAVING COUNT(*) > 1;
```

Checking test email format:

```sql
SELECT COUNT(*) AS non_test_emails
FROM test_data.customers
WHERE email NOT LIKE '%@example.test';
```

These queries are only part of technical verification. They do not prove the dataset is anonymized or free of sensitive data; inspect free-form text, files, and linkability as well.

## 13. Protecting the Test Environment After Loading Data

Once the masked dataset is loaded, continue protecting the environment:

### 13.1. Separate Accounts and Privileges

- Create dedicated test roles; never use production accounts.
- Grant privileges only on required schemas/tables.
- Separate read, write, migration, and admin privileges.
- Never share passwords, API keys, service accounts, or certificates with production.
- Never copy production password hashes, session tokens, reset tokens, private keys, or secrets; generate fresh test credentials and store them in a dedicated secret store.
- Restrict superuser; audit privileged operations.

### 13.2. Networking and Integrations

- Block connections from test to production payment/email/SMS systems.
- Use sandbox endpoints and separate secrets.
- Prevent test jobs from sending emails or notifications to real people.
- Restrict inbound/outbound network traffic by purpose.
- Never place production credentials into test environment variables or CI secrets.

### 13.3. Logs and Observability

- Never log original values, tokens, passwords, or sensitive contents.
- Use dummy correlation IDs or technical IDs that cannot link back.
- Restrict log access and retention periods.
- Mask query parameters, request bodies, and exception messages containing data.
- Audit tracing, APM, crash dumps, and error reporting.

### 13.4. Backups, Snapshots, and Retention

Test datasets, their backups, and intermediate exports have their own retention policies:

- Record owner, purpose, storage location, and expiration.
- Encrypt backups where appropriate and restrict restore permissions.
- Delete copies upon expiration, including dependent artifacts and snapshots.
- Verify deletion workflows in storage systems with versioning/retention.
- Never restore production backups verbatim into test bypassing the masking pipeline.

## 14. Differences Across DBMSs and Tools

Masking is typically a pipeline combining ETL tools, SQL scripts, DBMS features, and data-management services. Not all DBMSs offer the same built-in capabilities.

| DBMS | Common Capabilities / Mechanisms | Points to Note |
| --- | --- | --- |
| PostgreSQL | Views, roles/grants, row-level security, functions/triggers, extensions, and external ETL pipelines. | No single built-in static masking feature covers all needs; dynamic masking requires proper view/privilege design. |
| SQL Server | Dynamic Data Masking, permissions, row-level security, backup encryption, and ETL tools. | Dynamic Data Masking primarily controls display formatting; it does not replace access control and does not anonymize data. |
| MySQL | Views, privileges, stored routines, ETL tools, and edition-specific data-protection features. | Verify features for your exact version/edition; do not assume identical masking to SQL Server. |
| SQLite | Views, application-enforced access control, generating transformed test database files. | SQLite is an embedded library; file permissions, OS rights, and copies are critical. |

### 14.1. PostgreSQL

You can build transformed test copies using SQL in staging, and use roles/grants and views to restrict visibility. RLS can filter rows by policy, yet RLS does not replace column masking or data transformation. Superusers, owners, or bypass-capable roles must be managed separately.

### 14.2. SQL Server

Dynamic Data Masking can partially obscure values when queried depending on permissions. High-privilege users or unmasked permissions can still view original values; exported data, backups, and copies require separate controls.

### 14.3. MySQL

You can use restricted views, stored routines, or pipelines creating masked copies. Check permissions on base tables, views, routines, `DEFINER`/`INVOKER` semantics, and the active version.

### 14.4. SQLite

Because the database is usually a file opened directly by the application, control file permissions, directory permissions, backups, copies, and which applications can read the file. A masking view does not stop anyone permitted to read the database file directly.

## 15. Common Mistakes

| Mistake | Why It Is Risky | Better Approach |
| --- | --- | --- |
| Renaming the database to `test` and copying data verbatim | Data remains just as sensitive. | Generate synthetic datasets or mask before granting access. |
| Masking only names and emails | Quasi-identifiers, free text, files, and logs can still identify. | Classify the entire data flow and evaluate linkage. |
| Using unkeyed hashes for emails/phones | Vulnerable to dictionary attacks due to predictable domains. | Use tokenization or vetted HMAC/key management. |
| Using the same dummy value for every row | Breaks uniqueness, distributions, and test relationships. | Generate unique, consistent dummy values via mapping. |
| Generating random emails/phones that might be real | Risk of accidentally contacting real people. | Use test-reserved domains/namespaces and non-routable numbers. |
| Exporting the mapping table with the dataset | Allows restoring real identities. | Keep mappings inside a protected zone; never export. |
| Using dynamic masking as the sole security control | Alternate paths or high roles can see real data. | Combine least privilege, views/RLS, auditing, and static masking as needed. |
| Masking each table independently | FKs, histories, and cross-table relationships break. | Use shared mappings and transform along the dependency graph. |
| Ignoring notes and JSON fields | PII can hide inside free-form content. | Scan, replace completely, or drop the fields. |
| Forgetting attachments and metadata | EXIF, OCR, filenames, and revision history leak data. | Sanitize content/metadata or exclude from test. |
| Neglecting backups/logs | Originals remain elsewhere. | Cover the whole pipeline, retention, and deletion. |
| Equating masking with anonymization | Linkage or re-identification may remain possible. | Assess risk against context and auxiliary sources. |
| Keeping test copies indefinitely | Expands exposure window and audience. | Set expiry, owner, reviews, and verified deletion. |
| Checking only that SQL ran without error | Data may still skew distributions or leak quasi-identifiers. | Check quality, relationships, and re-identification. |

## 16. Applied Exercises with Solutions

### Exercise 1 — Identifying Sensitive Data

A table has `customer_name`, `email`, `birth_date`, `city`, `order_count`. Which columns may be direct identifiers, and which may be quasi-identifiers?

**Answer:** `customer_name` and `email` are typically direct identifiers. `birth_date` and `city` can act as quasi-identifiers; `order_count` can also contribute to identification when combined with other attributes. Evaluate the full record and reference sources.

### Exercise 2 — Masking or Anonymization?

Emails are replaced with `user-001@example.test`, while a mapping table `user-001 → real email` still exists. Is this dataset anonymized?

**Answer:** It should not be called anonymized. It is reversibly linkable pseudonymization/masking because the mapping table still exists.

### Exercise 3 — UI Test Data

QA only needs to test display names, emails, and order statuses. Should home addresses, birth dates, and bank account numbers be copied?

**Answer:** No, if not needed for the test goal. Apply data minimization; provide only necessary fields using synthetic or masked data.

### Exercise 4 — Preserving Foreign Keys

You replace `customer_id` in `customers` without replacing `orders.customer_id`. What can happen?

**Answer:** FKs can become orphaned/violate constraints, or orders no longer link to the right customers. Use a shared mapping and apply it synchronously across parent and child tables.

### Exercise 5 — Hashing Emails

Why is `SHA256(email)` without a secret key insufficient to protect emails?

**Answer:** Emails are guessable. An attacker can hash lists of common emails and match them. Use tokenization or securely managed HMAC/keys while also assessing linkability.

### Exercise 6 — Date Shifting

A system needs to test intervals between orders for the same customer. Can all dates for a customer be shifted by the same offset?

**Answer:** It preserves intervals between events for that customer. However, per-customer shifts can disrupt ordering across customers, seasonality, and links to public events; verify against reporting goals.

### Exercise 7 — Dynamic Masking

A role does not see full emails through a masking view. Can you conclude the data is safe if that role still has `SELECT` on the base table?

**Answer:** No. Base-table read access allows reading real emails via other queries. Revoke direct privileges and audit all access paths.

### Exercise 8 — Free-Text

A table masks `name`, `email`, and `phone`, yet `support_note` remains untouched. Why is there still risk?

**Answer:** Notes can contain names, addresses, phone numbers, health details, order IDs, or private correspondence. Reliably scan/mask, replace entirely with test text, or drop the field.

### Exercise 9 — Checking Test Emails

Write PostgreSQL SQL to count emails not belonging to the `example.test` domain in `test_data.customers`.

**Answer:**

```sql
SELECT COUNT(*) AS invalid_email_count
FROM test_data.customers
WHERE email NOT LIKE '%@example.test';
```

This is a technical check, not proof that the dataset is anonymized.

### Exercise 10 — Mapping Access

Who should have permission to read the mapping table linking test IDs back to real customers?

**Answer:** Only approved services/personnel with a genuine business need for reverse lookup, under least privilege, auditing, key protection, and expiration. Regular developers/QA should not receive mapping tables.

### Exercise 11 — Synthetic Data

A test suite needs 10 million orders for load testing. Must it use 10 million masked production orders?

**Answer:** No. Large-scale synthetic data matching appropriate distributions and relationships can be generated. Use masked snapshots only if a goal requires reproducing real traits synthetic data has not modeled yet.

### Exercise 12 — Re-Identification

A dataset omits names and emails, yet retains exact birth dates, postal codes, and rare occupations. Can it be declared anonymized?

**Answer:** You cannot conclude that solely from removing direct identifiers. Quasi-identifiers can combine with external sources to identify individuals; assess context and risk level.

### Exercise 13 — Test Environment Backups

The test database has been masked, yet old staging backups still hold raw production data. What needs to be done?

**Answer:** Locate backups and check permissions and retention; halt access/sharing, delete or remediate per approved procedures, and verify dependent copies and snapshots. Masking the current database does not alter old backups.

### Exercise 14 — Choosing Techniques by Goal

UI tests need dummy names/emails; report tests need age-bracket and regional distributions; reconciliation tests need exact amounts. Propose how to handle each.

**Answer:** Use synthetic names/emails for UI tests; generalization or synthetic data preserving age/region distributions for reports; fixtures/synthetic transactions with deterministic expected amounts for reconciliation. Use masked copies only when real distributions must be reproduced under controls.

### Exercise 15 — Evaluating a Pipeline

A pipeline exports a production dump, emails the file to a developer, and runs a masking script on their personal laptop. List at least five problems.

**Suggested Answer:** (1) Raw data left the trusted zone; (2) email is not a controlled sharing channel; (3) personal laptops may lack protection; (4) logs/temp files may retain PII; (5) mappings/keys may leak; (6) no verification, approval, or auditing; (7) backups/CI artifacts uncovered; (8) unclear permissions and expiration. Process inside isolated staging, transform before export, verify, and grant separate permissions.

## 17. Checklist for Creating and Operating Test Data

Before provisioning a dataset:

1. **Purpose:** define exact test cases, recipients, and expiration.
2. **Classification:** identify direct identifiers, quasi-identifiers, financial/auth info, and free-text.
3. **Minimization:** drop unneeded tables/columns/rows.
4. **Technique selection:** synthetic, static masking, generalization, tokenization, or dynamic masking suited to the goal.
5. **Relationship preservation:** PK/FK, uniqueness, consistent mappings, and cross-table dependencies.
6. **Pipeline protection:** staging, accounts, networking, logs, keys, temp files, and export rights.
7. **Quality checks:** constraints, distributions, edge cases, and expected results.
8. **Re-identification checks:** quasi-identifiers, auxiliary sources, free-form content, and metadata.
9. **Access grants:** dedicated test roles, least privilege, no production credentials.
10. **Copy control:** logs, backups, snapshots, CI artifacts, notebooks, caches, and exports.
11. **Expiration:** owner, expiry, review schedule, deletion, and verification.
12. **Evidence:** rule versions, check results, approvals, and processing history.

## Key Takeaways

**Sensitive data remains sensitive when copied to a test environment.** Renaming a database or masking just a few columns is not enough to reduce risk. Classify the entire data flow, drop unneeded fields, and choose techniques suited to the testing objective.

**Masking, pseudonymization, tokenization, anonymization, and encryption serve different purposes.** A masked dataset can still be linked or re-identified if mapping tables, quasi-identifiers, free-form text, or reference sources remain. Keep keys and mappings inside a protected zone and never export them with test data.

A solid pipeline processes data in controlled staging, preserves relational integrity, verifies quality and re-identification risk before granting access. Protection continues across logs, backups, attachments, CI/CD, and all copies. **Bring into test environments only data that is necessary, properly transformed, and governed by a clear expiration.**
