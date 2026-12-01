# Masking Data in Practice Results and Error Messages

A SQL query can run accurately yet still leak data. For example, a learner only needs to check an order status, yet the practice query prints emails, phone numbers, and personal ID numbers as well. Another query fails due to a duplicate email; the error message prints the raw email value, table name, or constraint details. When taking screenshots, pasting output into documentation, or sending logs to support, sensitive data can leave its intended boundary.

**Data masking** replaces, obscures, or transforms part of the data before it appears in a specific context. The goal is helping learners, support staff, and monitoring systems understand outcomes **without seeing unrelated raw data**.

This lesson in **Database SQL → Permissions and Secure SQL** focuses on two commonly overlooked places:

1. **Practice results:** SQL client result tables, API responses, `RETURNING` output, CSV files, screenshots, notebooks, debug transcripts, and documentation examples.
2. **Error messages:** constraint errors, function exceptions, user-facing messages, application logs, database logs, traces, and monitoring tools.

The lesson uses **PostgreSQL** as the primary DBMS, with comparisons to SQL Server, Oracle, MySQL, and SQLite. Examples use **synthetic data** prefixed with `lab_r384_`. Never put real customer data, passwords, tokens, or operational secrets into practice materials.

## 1. Why Mask Data in Results and Errors?

A system typically holds many kinds of information:

| Data type | Examples | Risk if exposed in the wrong place |
| --- | --- | --- |
| Direct identifiers | Full name, email, phone number, address | Identifying or contacting an individual |
| Sensitive identifiers | Tax ID, ID card number, bank account number | Impersonation, fraud, profile linking |
| Transaction data | Order amounts, balances, payment history | Exposing activity or financial status |
| Authentication secrets | Passwords, access tokens, API keys, session IDs | Unauthorized system access |
| Internal data | Support notes, risk scores, investigation records | Leaking internal workflows or notes |
| Infrastructure details | Schema names, file paths, stack traces, hostnames | Assisting attackers in mapping system structure |

A SQL result is often treated as "just for learning," yet its contents can end up:

- Copied into exercises, READMEs, or support tickets.
- Exported to CSV/XLSX and sent over email or chat.
- Screenshotted and posted on forums.
- Written into CI/CD logs, notebooks, or monitoring tools.
- Retained in query history or clipboards.
- Reused as sample data for later training sessions.

Error messages are also a **data output**. A duplicate-key error can print the duplicated key value; a foreign-key error can reveal related objects; a stack trace can expose function names, tables, schemas, or parameters. Protecting query results while ignoring errors is insufficient.

### 1.1. Four Questions Before Displaying Data

1. **Who will see it?** Learners, developers, admins, customers, or third parties?
2. **What do they need to know to complete their task?** Status, count, reference code, or the entire record?
3. **Can granularity be reduced?** Show only the last four digits, a synthetic code, an aggregate, or a generic message?
4. **Where does the output go next?** UI, logs, CSV, screenshot, ticket, or analytics pipeline?

True data masking means **minimizing disclosed information by purpose**, not merely replacing a few characters with asterisks.

## 2. Distinguishing Masking, Redaction, Pseudonymization, Anonymization, and Encryption

These concepts are related yet not interchangeable.

| Concept | Meaning | Can original data be recovered? | Example |
| --- | --- | --- | --- |
| **Masking** | Hiding or replacing part/all of a value in a context | Depends on technique | `an@example.test` → `a*********@example.test` |
| **Redaction** | Removing or blanking out unauthorized fields | Generally not from the redacted output | Show `[redacted]` instead of ID number |
| **Pseudonymization** | Replacing identifiers with pseudonyms to preserve record linkage | Possible with mapping table / key | `customer_id` → `CUST-X7Q2` |
| **Anonymization** | Transforming data so re-identification is not reasonably possible under an assessed risk model | Designed to be irreversible | Processed aggregated/anonymized dataset |
| **Encryption** | Encrypting data with keys so unauthorized parties cannot read it | Yes, with the right key | Data encrypted at rest / in transit |
| **Hashing** | Computing a one-way cryptographic digest | Not directly reversible; predictable values can be brute-forced | Hash of an email or password |
| **Tokenization** | Replacing values with tokens, usually backed by a secure mapping vault | Possible via token vault | Account number → reference token |

### 2.1. Masking Does Not Automatically Anonymize Data

Example:

~~~text
Original email:   an.nguyen@example.test
Masked email:     a**********@example.test
~~~

Viewers still see the domain and initial character. If only one person in an organization uses that domain, the masked value can still identify them. Likewise, keeping the last four digits of a phone number can suffice to link with external records.

**Masking lowers exposure; it does not prove data is anonymized.** Always assess which fields can combine to re-identify individuals.

### 2.2. Pseudonymization Still Links Records Together

If every export maps customer 123 to `CUSTOMER-123`, viewers can still correlate transactions belonging to the same customer. That helps event-sequence analysis, yet is not full anonymization.

If tokens have a mapping table, anyone with access to the mapping table can recover real identities. Protecting mapping tables and token keys is part of the security model.

### 2.3. Hashing Is Not a Default Masking Tool

Emails, phone numbers, and IDs typically have a **guessable value space**. Unkeyed hashes of those values can be reversed using candidate lists. A public salt does not stop dictionary attacks on its own; HMAC requires a securely managed secret key, and outputs still allow linking identical inputs across exports using the same key.

Never run `MD5(email)` or `SHA256(phone)` and call the dataset anonymous. If stable tokens are needed, design key-managed tokenization/HMAC with strict access controls.

### 2.4. Encryption Is Not Result-Set Masking

Disk encryption or TLS protects data at rest and in transit. Once a query is permitted to read `email`, the database still returns **plaintext emails** to the caller. Controlling output requires authorization, views, policies, or appropriate masking.

## 3. Rules for Choosing a Masking Approach

No single transformation fits every field. Choose based on purpose:

| Purpose | Output to consider |
| --- | --- |
| Confirming which profile an email belongs to in support UI | Show partial email if the remainder distinguishes profiles and policy permits |
| Verifying a caller's phone number | Show the last few digits, never the full number |
| Screenshots in SQL tutorials | Use synthetic data or pseudonyms; omit unneeded columns |
| Counting orders by status | Return aggregates only, no personal details |
| Diagnosing data errors | Return error code and reference ID, never print sensitive values |
| Multi-table join analysis in sandbox | Use controlled, stable tokens |
| Load or logic testing | Prefer synthetic data with realistic structure |

### 3.1. Show the Minimum Still Useful

If support staff only need to know whether a profile has an email, return:

~~~sql
SELECT
    customer_id,
    email IS NOT NULL AS has_email
FROM lab_r384.customers;
~~~

There is no need to return a masked email when checking only **presence**.

If profiles must be distinguished inside a ticket, use synthetic reference codes. Evaluate reference codes too: if sequential internal IDs trace straight back to customers, they still link records.

### 3.2. Prefer Synthetic Data for Lessons

For SQL guides, synthetic data is usually better than masked real data:

- You can intentionally craft valid, failing, duplicate, and boundary cases.
- No mapping tables or token keys to protect.
- Easy to share examples and reproduce outputs.
- Avoids accidentally leaving an identifying column in a screenshot.

Synthetic data must be fabricated deliberately; never use real emails or phone numbers simply because they "look like test data."

## 4. Preparing Synthetic Data for PostgreSQL

Examples use a dedicated schema `lab_r384`. Run in a sandbox database using a role permitted to create schemas, tables, and functions. If the schema already exists, do not re-run the table-creation script verbatim.

### 4.1. Create the Synthetic Customers Table

~~~sql
CREATE SCHEMA lab_r384;

CREATE TABLE lab_r384.customers (
    customer_id INTEGER PRIMARY KEY,
    customer_ref TEXT NOT NULL UNIQUE,
    full_name TEXT,
    email TEXT,
    phone TEXT,
    tax_id TEXT,
    internal_note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO lab_r384.customers (
    customer_id,
    customer_ref,
    full_name,
    email,
    phone,
    tax_id,
    internal_note
)
VALUES
    (1, 'CUST-DEMO-001', 'An Nguyen',
     'an.nguyen@example.test', '+84 900 111 222',
     'TAX-DEMO-001', 'Demo record for support training'),
    (2, 'CUST-DEMO-002', 'Binh Tran',
     'binh.tran@example.test', '+84 900 333 444',
     'TAX-DEMO-002', 'Synthetic record only'),
    (3, 'CUST-DEMO-003', 'Chi Le',
     'chi.le@example.test', '+84 900 555 666',
     'TAX-DEMO-003', 'No real customer data');
~~~

The `.test` domain and `DEMO` codes are strictly illustrative. **Never replace synthetic data with real customer profiles** when running lessons on a personal machine.

### 4.2. Orders Table

~~~sql
CREATE TABLE lab_r384.orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES lab_r384.customers(customer_id),
    order_status TEXT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO lab_r384.orders (
    order_id, customer_id, order_status, total_amount
)
VALUES
    (1001, 1, 'PAID', 120000.00),
    (1002, 1, 'NEW',   50000.00),
    (1003, 2, 'PAID', 220000.00),
    (1004, 3, 'CANCELLED', 80000.00);
~~~

### 4.3. Raw Output Solely to Illustrate Risk

~~~sql
-- DO NOT USE THIS SELECT STYLE FOR SCREENSHOTS
-- OR SHARED FILE EXPORTS.
SELECT *
FROM lab_r384.customers
ORDER BY customer_id;
~~~

The output includes `email`, `phone`, `tax_id`, and `internal_note`. Although lesson data is synthetic, this shows why `SELECT *` easily exposes more columns than intended. In practice guides, always **explicitly list only needed columns**.

## 5. Masking Directly in SELECT

For a simple practice task, values can be transformed inside `SELECT` expressions. This masks the output of **that specific query**.

### 5.1. Mask Email, Preserving Initial Character and Domain

~~~sql
SELECT
    customer_ref,
    CASE
        WHEN email IS NULL THEN NULL
        WHEN POSITION('@' IN email) <= 1 THEN '[redacted]'
        ELSE
            LEFT(email, 1)
            || REPEAT(
                '*',
                GREATEST(POSITION('@' IN email) - 2, 1)
            )
            || SUBSTRING(email FROM POSITION('@' IN email))
    END AS masked_email
FROM lab_r384.customers
ORDER BY customer_id;
~~~

Illustrative output:

| customer_ref | masked_email |
| --- | --- |
| `CUST-DEMO-001` | `a********@example.test` |
| `CUST-DEMO-002` | `b********@example.test` |
| `CUST-DEMO-003` | `c*****@example.test` |

This is just **one display rule**, not a universal masking standard for all emails. It retains the first character and domain; the domain itself can reveal an organization. If the domain is unnecessary, return `[masked-email]` or a synthetic token instead.

### 5.2. Mask Phone Number, Keeping Only the Last Four Digits

~~~sql
WITH normalized AS (
    SELECT
        customer_ref,
        REGEXP_REPLACE(phone, '[^0-9]', '', 'g') AS digits
    FROM lab_r384.customers
)
SELECT
    customer_ref,
    CASE
        WHEN digits IS NULL OR digits = '' THEN '[redacted]'
        WHEN LENGTH(digits) <= 4
            THEN REPEAT('*', LENGTH(digits))
        ELSE
            REPEAT('*', LENGTH(digits) - 4)
            || RIGHT(digits, 4)
    END AS masked_phone
FROM normalized
ORDER BY customer_ref;
~~~

Output:

| customer_ref | masked_phone |
| --- | --- |
| `CUST-DEMO-001` | `********2222` |
| `CUST-DEMO-002` | `********4444` |
| `CUST-DEMO-003` | `********6666` |

The query normalizes to digits before masking. Real-world data can include country codes, extensions, or special formats; agree on business rules before applying.

### 5.3. Omit Identifiers and Internal Notes

If learners only need contact status:

~~~sql
SELECT
    customer_ref,
    email IS NOT NULL AS has_email,
    phone IS NOT NULL AS has_phone
FROM lab_r384.customers
ORDER BY customer_ref;
~~~

This **reduces output data** far better than selecting `tax_id` and `internal_note` and replacing them with masked strings. If a column is unnecessary, omit it.

### 5.4. Combining Practice Output With Business Data

~~~sql
SELECT
    c.customer_ref,
    CASE
        WHEN POSITION('@' IN c.email) > 1
        THEN LEFT(c.email, 1)
             || REPEAT(
                    '*',
                    GREATEST(POSITION('@' IN c.email) - 2, 1)
                )
             || SUBSTRING(c.email FROM POSITION('@' IN c.email))
        ELSE '[redacted]'
    END AS masked_email,
    o.order_id,
    o.order_status,
    o.total_amount
FROM lab_r384.orders AS o
JOIN lab_r384.customers AS c
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
~~~

The result illustrates the link between customers and orders without returning `phone`, `tax_id`, or `internal_note`. Still, `customer_ref`, masked email, and order amounts can remain sensitive depending on viewer and context.

### 5.5. Banding Values Instead of Exposing Exact Figures

If a report only analyzes order-size bands:

~~~sql
SELECT
    CASE
        WHEN total_amount < 100000 THEN 'Under 100K'
        WHEN total_amount < 200000 THEN '100K-199K'
        ELSE '200K and above'
    END AS amount_band,
    COUNT(*) AS order_count
FROM lab_r384.orders
GROUP BY 1
ORDER BY 1;
~~~

The output shows **value bands and counts**, avoiding per-order amounts. Even so, small buckets with very few rows can still leak facts when combined with external info; consider minimum count thresholds or broader buckets.

## 6. Creating Reusable Masking Functions

When multiple queries share the same rule, encapsulate the transformation in a function. This function only **formats display values**; it does not block reading the underlying column.

### 6.1. Function mask_email

~~~sql
CREATE OR REPLACE FUNCTION lab_r384.mask_email(p_email TEXT)
RETURNS TEXT
LANGUAGE sql
IMMUTABLE
STRICT
AS $fn$
    SELECT CASE
        WHEN POSITION('@' IN p_email) <= 1 THEN '[redacted]'
        ELSE
            LEFT(p_email, 1)
            || REPEAT(
                '*',
                GREATEST(POSITION('@' IN p_email) - 2, 1)
            )
            || SUBSTRING(p_email FROM POSITION('@' IN p_email))
    END;
$fn$;
~~~

- `STRICT`: if input is `NULL`, PostgreSQL returns `NULL` without running the body.
- `IMMUTABLE`: output depends solely on input per function logic, reading no tables or mutable state.
- Output keeps part of the domain; use only when policy allows.

### 6.2. Function mask_phone

~~~sql
CREATE OR REPLACE FUNCTION lab_r384.mask_phone(p_phone TEXT)
RETURNS TEXT
LANGUAGE sql
IMMUTABLE
STRICT
AS $fn$
    SELECT CASE
        WHEN digits = '' THEN '[redacted]'
        WHEN LENGTH(digits) <= 4
            THEN REPEAT('*', LENGTH(digits))
        ELSE
            REPEAT('*', LENGTH(digits) - 4)
            || RIGHT(digits, 4)
    END
    FROM (
        SELECT REGEXP_REPLACE(
            p_phone,
            '[^0-9]',
            '',
            'g'
        ) AS digits
    ) AS normalized;
$fn$;
~~~

### 6.3. Calling the Functions

~~~sql
SELECT
    customer_ref,
    lab_r384.mask_email(email) AS email_display,
    lab_r384.mask_phone(phone) AS phone_display
FROM lab_r384.customers
ORDER BY customer_ref;
~~~

Functions avoid duplicating formulas. However, if users hold `SELECT` on `email`, they can simply skip the function:

~~~sql
-- If the caller has SELECT on email in the base table,
-- this still returns plaintext email.
SELECT email
FROM lab_r384.customers;
~~~

Thus **masking functions do not replace `GRANT`/`REVOKE`**. To restrict callers to masked values only, grant access via controlled views or APIs and omit base-column read privileges.

## 7. Views as a Masked-Result Interface

A view can expose **only required columns** and apply masking before data reaches reporting users.

### 7.1. Create a Support View

~~~sql
CREATE OR REPLACE VIEW lab_r384.customer_support_safe AS
SELECT
    customer_ref,
    CASE
        WHEN full_name IS NULL THEN NULL
        WHEN BTRIM(full_name) = '' THEN ''
        ELSE
            LEFT(BTRIM(full_name), 1)
            || REPEAT(
                '*',
                GREATEST(CHAR_LENGTH(BTRIM(full_name)) - 1, 1)
            )
    END AS masked_name,
    lab_r384.mask_email(email) AS masked_email,
    lab_r384.mask_phone(phone) AS masked_phone,
    created_at::DATE AS created_date
FROM lab_r384.customers;
~~~

The view omits `tax_id` and `internal_note`. Names are reduced to their first character plus asterisks; this still reveals approximate length, so treat it strictly as an illustration.

### 7.2. Grant Privileges on the View

~~~sql
-- Non-login permission group.
CREATE ROLE lab_r384_support_reader NOLOGIN;

GRANT USAGE ON SCHEMA lab_r384
TO lab_r384_support_reader;

GRANT SELECT
ON lab_r384.customer_support_safe
TO lab_r384_support_reader;

GRANT EXECUTE
ON FUNCTION lab_r384.mask_email(TEXT),
            lab_r384.mask_phone(TEXT)
TO lab_r384_support_reader;
~~~

In PostgreSQL, default view access checks underlying tables using the **view owner's privileges** in normal contexts. Users granted `SELECT` only on the view can read it without direct `SELECT` on the base table, provided schema `USAGE` and function `EXECUTE` are satisfied.

**Do not grant:**

~~~sql
-- DO NOT GRANT TO support_reader:
-- GRANT SELECT ON lab_r384.customers TO lab_r384_support_reader;
~~~

### 7.3. Verify the Output

~~~sql
SELECT *
FROM lab_r384.customer_support_safe
ORDER BY customer_ref;
~~~

Illustrative output:

| customer_ref | masked_name | masked_email | masked_phone | created_date |
| --- | --- | --- | --- | --- |
| `CUST-DEMO-001` | `A********` | `a*********@example.test` | `********2222` | creation date |
| `CUST-DEMO-002` | `B********` | `b*********@example.test` | `********4444` | creation date |
| `CUST-DEMO-003` | `C*****` | `c*****@example.test` | `********6666` | creation date |

Exact dates depend on when the script ran; this column illustrates displayed data.

### 7.4. Test Reading the Base Table

When running as `lab_r384_support_reader` with no other grants:

~~~sql
-- EXPECTED TO BE DENIED:
-- SELECT email, tax_id
-- FROM lab_r384.customers;
~~~

This is the key distinction:

- **Masking inside `SELECT`:** callers can drop the mask if they hold read access to base columns.
- **View + restricted privileges:** callers can only read the view interface and lack direct access to sensitive base-table columns.

### 7.5. PostgreSQL Views and security_invoker

Modern PostgreSQL supports the `security_invoker` view option. Default views check base-table access using the view owner; when `security_invoker` is enabled, base-table access is checked against the caller.

If the goal is letting callers read a masked view **without granting `SELECT` on the base table**, do not enable `security_invoker` blindly. Understand exact view owners, base-table rights, functions called inside views, and RLS policies. View configuration does not replace auditing other access paths.

### 7.6. Views Do Not Guarantee Every Row Is Safe on Their Own

If a view returns a stable `customer_ref`, viewers can correlate across exports. If a view returns exact order amounts and detailed timestamps, combining them can identify a transaction. Evaluate **the entire combination of columns**, not just individual masked fields.

## 8. Masking, Column Privileges, and Row-Level Security

Three mechanisms answer three different questions:

| Mechanism | Question |
| --- | --- |
| **Column privileges / views** | Which columns may the user view? |
| **Row-Level Security (RLS)** | Which rows may the user view or modify? |
| **Masking** | How are displayed column values transformed? |

For example, a support role should only view masked info for customers of its own tenant. You may need:

1. A view or function returning **masked columns**.
2. RLS restricting **rows by tenant**.
3. No direct read access to base tables or sensitive columns for the role.
4. Tight identity/tenant context controls so callers cannot pick arbitrary tenants.

### 8.1. RLS Does Not Mask Columns Automatically

A policy permitting reads only on tenant A's rows does not mask emails in those rows. If a role holds `SELECT` on the table, it reads every granted column in RLS-permitted rows.

### 8.2. Masking Does Not Filter Rows Automatically

A view that masks emails while returning **all tenants** can still expose customer relationships or transaction volume. Filter rows with appropriate policies or controlled views.

### 8.3. Table Owners and BYPASSRLS

In PostgreSQL, superusers and roles with `BYPASSRLS` bypass RLS; table owners normally bypass it too unless `FORCE ROW LEVEL SECURITY` is set where applicable. Testing as the owner does not reflect the behavior of a restricted application role.

## 9. Static Masking for Practice Environments

Masking inside `SELECT`/views is **output transformation**. When copying data into learning or QA environments, you can build a **pre-masked copy**.

### 9.1. Create a Demo Table Holding Only Masked Data

~~~sql
CREATE TABLE lab_r384.customers_training AS
SELECT
    customer_id,
    customer_ref,
    CASE
        WHEN full_name IS NULL THEN NULL
        ELSE LEFT(full_name, 1)
             || REPEAT(
                    '*',
                    GREATEST(CHAR_LENGTH(full_name) - 1, 1)
                )
    END AS display_name,
    lab_r384.mask_email(email) AS email_display,
    lab_r384.mask_phone(phone) AS phone_display,
    created_at::DATE AS created_date
FROM lab_r384.customers;
~~~

The new table stores transformed values as of creation time. If source data changes, the training table **does not update automatically**; rerun or sync via a controlled pipeline.

### 9.2. Static Masking Is Not a Complete Clone for All Tests

If tests require:

- Exact-value email lookups.
- Testing unique constraints.
- Joining by customer code.
- Analyzing data distributions.

naive masking can break uniqueness or statistical distributions. For instance, many emails starting with `a` of the same length collapse to identical masked strings.

For functional testing, **synthetic data** is usually better than copying and masking production records.

### 9.3. Generating Structurally Valid Synthetic Data

~~~sql
INSERT INTO lab_r384.customers_training (
    customer_id,
    customer_ref,
    display_name,
    email_display,
    phone_display,
    created_date
)
VALUES
    (101, 'TEST-101', 'Test User A',
     'user101@example.test', '0000000101', CURRENT_DATE),
    (102, 'TEST-102', 'Test User B',
     'user102@example.test', '0000000102', CURRENT_DATE);
~~~

These values are crafted for testing. When generating bulk datasets, use rule-based generators that avoid key collisions, preserve needed distributions, and never accidentally generate live real-world phone numbers or emails.

### 9.4. Data Copies Must Be Masked Before Leaving Protected Zones

If exporting production to QA, masking **after import** is often too late: dump files, temporary copies, backups, staging tables, and import logs already contain raw values. A secure workflow defines the **transformation step before data enters less-controlled environments**, and audits temporary files and backups too.

## 10. Tokenization and Stable Reference Codes

Sometimes multiple tables must join without exposing real IDs. For example, analytics wants to count orders per customer without seeing names or emails.

### 10.1. Token Mapping

~~~text
Protected data zone:
    customer_id = 12345
           |
           v
    token vault (restricted mapping table)
           |
           v
    token = CUST-7KQ2

Analytics zone:
    CUST-7KQ2 -> order count, amount band
~~~

Tokens stay stable across joins. However, anyone permitted to read the vault can recover real IDs; thus **the vault, keys, and grant workflows** must be protected.

### 10.2. Never Use Sequential Numbers as Security Tokens

`CUSTOMER-000123` is predictable and enumerable. It is a display code, not a secret. When tokens must resist guessing, generate random high-entropy tokens and manage mappings in a trusted system.

### 10.3. Never Hash Guessable Values Directly

Lists of emails or phone numbers can be bulk-hashed to recover original values. If stable linkage codes are needed, consider HMAC with secret keys, key versioning, and strict usage controls. HMAC still allows **correlating identical inputs** across records sharing a key; it does not make a dataset anonymous on its own.

### 10.4. Tokenization Differs From Encryption

Encryption stores ciphertext reversible with a key. Tokenization replaces values with references backed by a mapping service/table. Choose based on business requirements, operations, performance, and key-management model.

## 11. Masking Error Messages: Never Put Raw Data in MESSAGE, DETAIL, or HINT

In PostgreSQL, errors contain multiple fields, such as:

- **SQLSTATE**: stable error code by category.
- **MESSAGE**: primary error message.
- **DETAIL**: supplementary details.
- **HINT**: remediation hint.
- **POSITION**: character position in the statement if applicable.
- **CONTEXT**: execution stack, potentially containing function, trigger, or line info.

Error messages can reach SQL clients, applications, APIs, logs, or monitoring tools. Therefore, **never place PII, tokens, passwords, or raw untrusted inputs into error messages**.

### 11.1. Dangerous Pattern: Printing Raw Values

~~~sql
-- DO NOT USE:
RAISE EXCEPTION
    'Customer email % already exists',
    p_email;
~~~

If email is personal data, it leaks into error responses or logs depending on config. Likewise, avoid:

~~~sql
-- DO NOT USE:
RAISE EXCEPTION 'Invalid token: %', p_access_token;
RAISE NOTICE 'Incoming payload: %', NEW.internal_note;
~~~

Never put secrets into `MESSAGE`, `DETAIL`, `HINT`, `NOTICE`, `WARNING`, `LOG`, or debug strings.

### 11.2. Safer Messages

~~~sql
RAISE EXCEPTION USING
    ERRCODE = 'PZ001',
    MESSAGE = 'Request could not be completed';
~~~

`PZ001` is an illustrative five-character application error code. Callers know the operation failed and can branch on the code, without seeing emails, tokens, or key values.

Another example:

~~~sql
RAISE EXCEPTION USING
    ERRCODE = 'PZ404',
    MESSAGE = 'Requested record is unavailable';
~~~

This message avoids confirming whether a specific email exists. In flows where distinguishing "not found" from "forbidden" enables **user enumeration**, consider returning one uniform message at the API layer.

### 11.3. SQLSTATE Is a Technical Contract, Not a User Message

Common PostgreSQL SQLSTATE codes:

| SQLSTATE | Common name/meaning | Example scenario |
| --- | --- | --- |
| `23505` | `unique_violation` | Duplicate unique-key value |
| `23503` | `foreign_key_violation` | Invalid foreign-key reference |
| `23502` | `not_null_violation` | Missing required value |
| `23514` | `check_violation` | Fails `CHECK` constraint |
| `22023` | `invalid_parameter_value` | Invalid parameter |
| `42501` | `insufficient_privilege` | Insufficient privilege |
| `P0002` | `no_data_found` | No row found in PL/pgSQL context |

Applications can use SQLSTATE to **classify and map** errors into safe messages. Never parse English `MESSAGE` strings, which can change across versions, locales, or drivers.

## 12. Controlling Exceptions in PL/pgSQL

### 12.1. Reporting Input Errors Without Printing Values

~~~sql
CREATE OR REPLACE FUNCTION lab_r384_validate_reference(
    p_reference TEXT
)
RETURNS BOOLEAN
LANGUAGE plpgsql
AS $fn$
BEGIN
    IF p_reference IS NULL
       OR BTRIM(p_reference) = '' THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'A valid reference is required';
    END IF;

    RETURN TRUE;
END;
$fn$;
~~~

The error omits the actual value of `p_reference`. If the application needs finer diagnostics, use predefined internal error or validation codes instead of echoing arbitrary input.

### 12.2. Never Expose Key Values on Duplicates

Example handling duplicate external references:

~~~sql
CREATE TABLE lab_r384_unique_demo (
    demo_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_ref TEXT NOT NULL UNIQUE
);

CREATE OR REPLACE FUNCTION lab_r384_add_reference(
    p_external_ref TEXT
)
RETURNS VOID
LANGUAGE plpgsql
AS $fn$
BEGIN
    IF p_external_ref IS NULL
       OR BTRIM(p_external_ref) = '' THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'Invalid request';
    END IF;

    INSERT INTO lab_r384_unique_demo(external_ref)
    VALUES (p_external_ref);

EXCEPTION
    WHEN unique_violation THEN
        RAISE EXCEPTION USING
            ERRCODE = 'PZ001',
            MESSAGE = 'Request could not be completed';
END;
$fn$;
~~~

The function replaces `unique_violation` with a generic code/message. `p_external_ref` is never placed in the message. **Do not catch all unique violations blindly**: if a function has multiple `INSERT`s, pinpoint which operation can collide or inspect `CONSTRAINT_NAME` via diagnostics when truly required.

In APIs, deciding between "already exists" and "cannot complete" depends on enumeration risk. If callers are authorized to know their own reference codes, return a business code without necessarily echoing raw values or other users' details.

### 12.3. GET STACKED DIAGNOSTICS

PL/pgSQL can inspect the caught error via `GET STACKED DIAGNOSTICS`:

~~~sql
DO $do$
DECLARE
    v_sqlstate TEXT;
BEGIN
    -- An expected error in the sandbox:
    PERFORM 1 / 0;

EXCEPTION
    WHEN division_by_zero THEN
        GET STACKED DIAGNOSTICS
            v_sqlstate = RETURNED_SQLSTATE;

        -- Log only error code, never sensitive input.
        RAISE LOG
            'Training operation failed; SQLSTATE=%',
            v_sqlstate;

        RAISE EXCEPTION USING
            ERRCODE = 'PZ001',
            MESSAGE = 'Request could not be completed';
END;
$do$;
~~~

`GET STACKED DIAGNOSTICS` can also read `MESSAGE_TEXT`, `PG_EXCEPTION_DETAIL`, `PG_EXCEPTION_HINT`, `PG_EXCEPTION_CONTEXT`, `CONSTRAINT_NAME`, `TABLE_NAME`, and `COLUMN_NAME` in appropriate contexts. **Never log all of these fields automatically**: `MESSAGE_TEXT` or `DETAIL` can hold raw data values.

The example deliberately logs only SQLSTATE. Real applications should attach a PII-free **correlation ID** or operation code for troubleshooting.

### 12.4. RAISE; Differs From Raising a New Exception

Inside an exception handler:

- `RAISE;` rethrows the **original exception**, including raw message and details. This helps internal handling yet can leak contents if forwarded straight to users.
- `RAISE EXCEPTION USING ...` raises a **new exception** with a SQLSTATE and message you control. Preserve safe internal diagnostics before replacing the error if policy requires.

Never flatten every error into one generic message and silently discard context; keep observability via error codes, correlation IDs, and protected logs.

### 12.5. How Exception Blocks Affect Transactions

In PL/pgSQL, an `EXCEPTION` block establishes an error-handling subtransaction, rolling back changes **inside that block** before running the handler. If the handler raises a new error, that error can fail the outer statement/transaction. If the handler swallows the error and continues, know exactly which changes were rolled back and which sit outside the block.

Never use `WHEN OTHERS THEN RETURN NULL` to mask all errors. It turns data, permission, or coding bugs into fake successes.

## 13. Constraint Errors Can Contain Sensitive Data Themselves

Even without explicit `RAISE` statements, PostgreSQL generates default errors containing object and value details.

Example:

~~~sql
CREATE TABLE lab_r384_unique_email_demo (
    record_id INTEGER PRIMARY KEY,
    email TEXT UNIQUE NOT NULL
);

INSERT INTO lab_r384_unique_email_demo
VALUES (1, 'private@example.test');

-- Second statement expected to hit unique_violation:
INSERT INTO lab_r384_unique_email_demo
VALUES (2, 'private@example.test');
~~~

The `unique_violation` error can include a `DETAIL` showing the conflicting key, containing **the email value**. Never forward raw database `DETAIL` to UIs or tickets.

### 13.1. A Single GRANT Cannot Always Hide Errors in SQL Clients

Table/column privileges limit data actions, yet constraint errors can still trigger when users run actions they **are allowed to perform**. If a driver or SQL client prints raw `DETAIL`, viewers still see the value.

Remediation usually spans multiple layers:

- Use synthetic data in practice environments.
- Design APIs/functions returning safe messages.
- Map SQLSTATEs inside the application.
- Restrict access to raw logs.
- Never return `DETAIL`/stack traces to end users.
- Avoid putting sensitive values into SQL text or logs.

### 13.2. Never Drop Constraints Just to Make Errors Less Detailed

Constraints protect data integrity. Never remove `UNIQUE`, `CHECK`, or `FOREIGN KEY` merely because default error messages reveal a value. **Keep data checks intact** and control where messages are displayed.

## 14. Error Messages in APIs and Applications

Database exceptions and end-user messages belong to two separate tiers.

~~~text
SQL / database
     |
     v
Driver exception
     |
     v
Application error mapper
     |--------------------> Internal diagnostics (restricted)
     |
     v
Safe API response
     |
     v
User interface
~~~

### 14.1. Never Return Raw Exceptions Over HTTP

A response like:

~~~json
{
  "error": "duplicate key value violates unique constraint ...",
  "detail": "Key (email)=(private@example.test) already exists",
  "where": "SQL function ... line 18"
}
~~~

exposes the email value, constraint name, schema, and internal structure. This is an **example response never to send** to end users.

A safer response:

~~~json
{
  "error": "REQUEST_COULD_NOT_BE_COMPLETED",
  "message": "The request could not be processed.",
  "reference": "req-demo-8f21"
}
~~~

The reference code is an illustrative correlation ID. Applications use it to look up restricted internal logs containing no personal data.

### 14.2. Java/JDBC: Log SQLSTATE, Return a Safe Message

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT lab_r384.mask_email(email) " +
        "FROM lab_r384.customers WHERE customer_id = ?")) {

    ps.setInt(1, customerId);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            return rs.getString(1);
        }
    }
} catch (SQLException ex) {
    String sqlState = ex.getSQLState();

    // Log only error code and correlation ID.
    // Do not log ex.getMessage(), raw SQL, or sensitive parameters
    // without an approved logging/masking policy.
    logger.warn(
        "Customer lookup failed; reference={}, sqlState={}",
        correlationId,
        sqlState
    );

    throw new ServiceException(
        "The request could not be processed. Reference: "
        + correlationId
    );
}
~~~

This is an **illustrative Java/JDBC snippet** assuming application variables `connection`, `customerId`, `correlationId`, `logger`, and exceptions are defined. Real apps must distinguish not-found, validation, conflict, and server errors; do not collapse every failure into one HTTP status if that breaks the API contract.

### 14.3. When Should Stack Traces Be Logged?

Stack traces help developers and operators, yet can contain:

- Table, schema, column, and function names.
- SQL snippets or file names.
- Concatenated input values.
- Data embedded in exception messages.
- Internal paths, hostnames, or settings.

Write stack traces only to **restricted internal channels** with data-filtering rules and appropriate retention. Never include stack traces in public responses.

### 14.4. Prevent User Enumeration

If an API responds differently:

~~~text
Email A does not exist.
Email B is already registered.
~~~

attackers can probe which emails have accounts. For login, password reset, or profile verification flows, responses often need to stay uniform:

~~~text
If the information matches, the system will continue processing as usual.
~~~

Uniform messages do not replace rate limiting, authentication, monitoring, and abuse controls.

## 15. Database Logs and Monitoring Tools Are Also Data Outputs

Masking in the UI while writing raw data to logs still leaks data. Trace the full path:

~~~text
SQL parameters
   |                 \
   v                  v
Database error     Application logs
   |                  |
   v                  v
DB server logs      SIEM / observability
   |                  |
   +--------+---------+
            |
            v
      Support ticket / export
~~~

### 15.1. PostgreSQL Server Logs

Key PostgreSQL settings:

| Setting | Effect |
| --- | --- |
| `log_statement` | Controls which statement categories are logged |
| `log_min_error_statement` | Error severity threshold for logging the failing SQL statement |
| `log_error_verbosity` | Detail level of logged error info |
| `log_parameter_max_length` | Limits parameter logging in certain protocols/cases |
| `log_parameter_max_length_on_error` | Controls logging parameter values on error |
| `log_line_prefix` | Session/process fields prepended to each log line |
| `application_name` | App/session label, helpful for diagnostics when free of secrets |

Exact setting names and behaviors depend on the PostgreSQL version. **Check documentation for your exact running version and config** before changing settings; never copy defaults blindly from old articles.

If logs capture full statements or bind parameters, emails, account numbers, or tokens can appear there even when omitted from API responses.

### 15.2. Never Put Secrets in SQL Literals

Never build SQL like:

~~~java
// DO NOT USE:
String sql = "SELECT * FROM users WHERE email = '"
           + email + "'";
~~~

Beyond SQL injection risk, the query exposes raw email in query logs and monitoring tools. Use prepared statements:

~~~java
String sql =
    "SELECT customer_id FROM lab_r384.customers WHERE email = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, email);
    // Execute as needed.
}
~~~

Bind parameters separate values from SQL syntax. **They do not guarantee every logging layer omits parameters**; check driver, database, tracing, and APM configurations.

### 15.3. pg_stat_activity and Query Text

PostgreSQL's `pg_stat_activity` view exposes active session monitoring. Its `query` column shows the current or most recent SQL statement depending on context. If an application embeds sensitive literals in SQL, anyone authorized to view stats can see them.

Broad stats privileges like `pg_read_all_stats` must also be granted intentionally. Never grant cluster-wide activity visibility to every support account unnecessarily.

### 15.4. Logs Need Access Controls and Lifecycles

A logging policy should define:

- Which fields are permitted in logs.
- Which fields must be dropped, masked, or tokenized.
- Who can read raw logs versus filtered logs.
- Retention duration and deletion processes.
- Whether logs may be shipped to third parties.
- Incident procedures if secrets are logged accidentally.

**Never treat logs as safe merely because end users cannot see them.**

## 16. Masking in SQL Clients, RETURNING Output, and Exports

### 16.1. List Columns Instead of SELECT *

Avoid:

~~~sql
SELECT *
FROM lab_r384.customers;
~~~

Prefer:

~~~sql
SELECT
    customer_ref,
    lab_r384.mask_email(email) AS email_display
FROM lab_r384.customers;
~~~

An explicit column list lets reviewers verify exactly what gets exported.

### 16.2. RETURNING Is Also an Output

A write statement can leak data through `RETURNING`:

~~~sql
-- DO NOT RETURN THE ENTIRE ROW:
-- INSERT INTO ... RETURNING *;
~~~

If the application only needs ID and status:

~~~sql
INSERT INTO lab_r384.orders (
    order_id, customer_id, order_status, total_amount
)
VALUES (2001, 1, 'NEW', 50000.00)
RETURNING order_id, order_status;
~~~

Never return extra customer fields or internal notes if the caller does not need them.

### 16.3. CSV and Spreadsheets

Before exporting:

1. Inspect headers and all columns.
2. Use approved masking views or queries.
3. Check for hidden columns, hidden sheets, or metadata holding raw values.
4. Verify file name, destination path, and recipients.
5. Never attach raw exports to tickets or public chats.
6. Delete temporary files and copies per environment policy.

Even a CSV containing only masked emails can link back to real people if it retains IDs, precise timestamps, or rare attributes.

### 16.4. Screenshots and Notebooks

Before capturing a screenshot of results:

- Collapse or remove unneeded columns.
- Clear query history/console panes if they display sensitive literals.
- Mask data at the **query source** or use synthetic fixtures; never just draw a rectangle over a screenshot while keeping the raw image elsewhere.
- Check error panes, tooltips, status bars, and file names.

### 16.5. EXPLAIN and Debug Output

`EXPLAIN`, `EXPLAIN ANALYZE`, debug traces, and query plans can expose expressions, table names, column names, literals, and schema structure. Inspect both the plan and input query before sharing. `EXPLAIN ANALYZE` also executes the statement; wrap in a rolled-back transaction in a sandbox where appropriate, remembering external side effects do not roll back.

## 17. Practice Designing Safe Error Messages

Suppose support needs to look up a customer's email by ID. The API only needs the **masked email**; if missing, return a generic error.

### 17.1. Safe Lookup Function

~~~sql
CREATE OR REPLACE FUNCTION lab_r384.safe_support_email(
    p_customer_id INTEGER
)
RETURNS TEXT
LANGUAGE plpgsql
STABLE
SECURITY INVOKER
AS $fn$
DECLARE
    v_email TEXT;
BEGIN
    SELECT c.email
    INTO v_email
    FROM lab_r384.customers AS c
    WHERE c.customer_id = p_customer_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            ERRCODE = 'PZ404',
            MESSAGE = 'Requested record is unavailable';
    END IF;

    RETURN lab_r384.mask_email(v_email);
END;
$fn$;
~~~

The function returns the masked email. Its not-found error **does not echo the input ID**. Because this is `SECURITY INVOKER`, callers need `SELECT` on `email` in the base table; to avoid granting raw column access, use an evaluated owner-rights view/API or a strictly hardened `SECURITY DEFINER` function.

### 17.2. Be Careful With SECURITY DEFINER When Callers Lack Raw SELECT

You can design a `SECURITY DEFINER` routine returning only masked output, provided:

- Owner is a dedicated role, never superuser.
- `search_path` is pinned to trusted schemas with `pg_temp` handled safely.
- Tables and functions are schema-qualified.
- `EXECUTE` is revoked from `PUBLIC` and granted only to the right roles.
- There are no branches returning raw email, unsafe dynamic SQL, or input-echoing errors.
- It is tested under an actual restricted account.

Never turn `safe_support_email` into `SECURITY DEFINER` merely by adding one keyword without these controls.

### 17.3. Test Calling It

~~~sql
SELECT lab_r384.safe_support_email(1);
~~~

Result is the email masked per `mask_email` rules. For a nonexistent ID:

~~~sql
-- Expected error PZ404, message omits ID:
SELECT lab_r384.safe_support_email(999999);
~~~

Callers receive SQLSTATE `PZ404` and a generic message. No email, customer name, or ID appears in the message.

## 18. Error Visibility Levels by Audience

Not every recipient needs the same amount of error detail.

| Audience | Information they may need | Information to avoid |
| --- | --- | --- |
| End user | Operation failed, next steps, reference code | SQL text, stack traces, others' emails, tokens |
| Support staff | Business error code, status, masked info, correlation ID | Auth secrets, unnecessary raw PII |
| Developer | SQLSTATE, operation name, required technical context | Real payload data, passwords, session tokens |
| Authorized DBA/SRE | Technical detail in restricted logs, relevant constraint info | Plaintext credentials, personal data outside incident scope |
| Auditor | Access trail, pseudonymous/tokenized object IDs, control outcomes | Default read access to all raw data |

**More detail does not mean better.** Giving each role the right level preserves debuggability while reducing leakage risk.

## 19. Testing Masking and Errors

Masking logic must be tested with **normal values, `NULL`, empty strings, malformed formats, and edge cases**.

### 19.1. Testing Email Masking

~~~sql
SELECT
    sample_email,
    lab_r384.mask_email(sample_email) AS masked
FROM (
    VALUES
        ('an.nguyen@example.test'::TEXT),
        ('a@example.test'),
        ('invalid-value'),
        (''),
        (NULL)
) AS samples(sample_email);
~~~

Expected results:

- Valid email: initial character and remainder masked per rules.
- String without `@` or empty string: `[redacted]`.
- `NULL`: `NULL` due to `STRICT`.

### 19.2. Testing Phone Masking

~~~sql
SELECT
    sample_phone,
    lab_r384.mask_phone(sample_phone) AS masked
FROM (
    VALUES
        ('+84 900 111 222'::TEXT),
        ('1234'),
        ('12'),
        ('not-a-phone'),
        (NULL)
) AS samples(sample_phone);
~~~

Define clear policies when numbers have fewer than four digits, zero digits, or extensions. The lesson example masks every digit when the normalized string has four or fewer digits.

### 19.3. Testing Errors Without Leaking Data

Create a unique demo table, insert synthetic data, and trigger a duplicate in a sandbox. Confirm:

- SQLSTATE matches the expected category.
- The application returns a safe message.
- Logs do not contain raw emails or tokens.
- Logs still include a correlation ID for investigation.
- The transaction rolls back or recovers properly.

Never include raw values in screenshots just to prove masking works; show only the masked output and error code.

### 19.4. Testing Permissions Under a Restricted Account

Running a masking query as the owner does not prove support accounts are blocked from raw data. Connect under the role granted view access:

~~~sql
SELECT * FROM lab_r384.customer_support_safe;
~~~

Then attempt querying the base table in a separate statement, which should be denied if no other path grants access. Check memberships/`PUBLIC` and view security modes as well.

## 20. Differences Across SQL Dialects

DBMSs provide dynamic masking/redaction differently. Never copy a feature or syntax blindly from one DBMS to another.

### 20.1. PostgreSQL

PostgreSQL core lacks a general `MASKED WITH`-style dynamic data masking syntax across all columns. Common techniques:

- Views returning only required columns and masked expressions.
- Column privileges and role memberships.
- RLS for row filtering.
- Permission-controlled functions with `SECURITY INVOKER` or hardened `SECURITY DEFINER`.
- Synthetic or pre-transformed datasets for sandboxes.

Example:

~~~sql
CREATE VIEW safe_customer_output AS
SELECT
    customer_ref,
    LEFT(email, 1) || '***' AS masked_email
FROM some_schema.customers;
~~~

This illustrates only the view; handle `NULL`, formatting, view ownership, and ensure raw table access is withheld from result-only roles.

### 20.2. SQL Server

SQL Server offers **Dynamic Data Masking (DDM)**, letting you declare column masks. Conceptual example:

~~~sql
-- SQL Server/T-SQL illustration:
CREATE TABLE dbo.CustomerDemo (
    customer_id INT,
    email VARCHAR(120)
        MASKED WITH (FUNCTION = 'email()')
);
~~~

DDM transforms displayed values for principals lacking unmasked read rights per SQL Server rules. It is **not an absolute security boundary**: users can still infer values via queries, predicates, statistics, or other access paths depending on permissions and design. Combine with `GRANT`/`DENY`, RLS where suitable, and source-data protection.

### 20.3. Oracle Database

Oracle provides **Data Redaction** to transform returned data based on policies and contexts, supporting full, partial, or expression-based redaction. Configuration is typically managed via Oracle packages/policies such as `DBMS_REDACT`, depending on version and granted editions/privileges.

Redaction affects displayed query output per policy; it does not replace object privileges, backup protection, log controls, or exemptions for privileged apps. Consult documentation for your exact version and audit which access paths bypass redaction.

### 20.4. MySQL

MySQL supports `SELECT` expressions, views, table/column grants, and application-layer masking. Certain commercial editions or plugins provide **Data Masking and De-Identification** tools; do not assume every MySQL installation includes identical dynamic masking features or syntax.

Portable query-level example:

~~~sql
-- MySQL illustration:
SELECT
    customer_ref,
    CONCAT(LEFT(email, 1), '***') AS masked_email
FROM customers;
~~~

This expression only masks inside that `SELECT`; if callers hold read access on `email`, they can still query the raw column directly. Use views and restricted privileges for database-enforced control.

### 20.5. SQLite

SQLite lacks server-side roles/grants or native dynamic masking equivalent to the features above. You can:

- Use queries or views returning masked columns.
- Use synthetic data for sandboxes.
- Enforce authorization and redaction in the application layer.
- Protect the database file via OS permissions, suitable encryption, and backup controls.

If users can read the SQLite file directly, masking enforced only in the UI is trivially bypassed with another tool. Application authorization must pair with file-level controls.

### 20.6. Comparison Table

| Capability | PostgreSQL | SQL Server | Oracle | MySQL | SQLite |
| --- | --- | --- | --- | --- | --- |
| Mask via `SELECT` expressions | Yes | Yes | Yes | Yes | Yes |
| Views returning only masked data | Yes | Yes | Yes | Yes | Yes |
| Dedicated native dynamic masking/redaction | No general DDM-like core syntax | Has DDM | Has Data Redaction | Depends on edition/component/version | No equivalent server-side feature |
| Column privileges | Yes | Yes | Yes | Yes | No server-side `GRANT` |
| Row filtering | RLS | RLS policy | VPD/policy features | Depends on version/design | Usually in application |
| Error output control | SQLSTATE, `RAISE`, app mapping | `TRY`/`CATCH`, error number/state | PL/SQL exception handling | SQL exception handler | Primarily via API/app |

## 21. Common Mistakes

| Practice or assumption | Risk | Remediation |
| --- | --- | --- |
| `SELECT *` in practice queries | Pulls sensitive columns outside scope | List exact columns needed |
| Blurring screenshots only after raw queries | Raw data remains in history, clipboard, or files | Mask in query/view or use synthetic data upfront |
| Masking emails while keeping sensitive domains | Can still identify organization or user | Consider `[masked-email]` or mask domain too |
| Keeping sequential IDs and calling data anonymous | Allows linking/re-identifying real people | Random tokens, assess linkability |
| Directly hashing emails/phones | Vulnerable to dictionary lookup | Keyed tokenization/HMAC or synthetic data |
| Assuming encryption at rest masks query results | Users with `SELECT` still get plaintext | Views, privileges, RLS, masking |
| Writing a mask function while granting raw `SELECT` | Users bypass the function and read raw | Withhold base table/column privileges |
| Creating a masking view with `SELECT *` | New sensitive columns appear after alters | List columns explicitly and review schema changes |
| Using RLS alone to hide columns | RLS filters rows, never masks column values | Combine with views/column grants |
| Using masking alone to isolate tenants | Masking does not filter rows | RLS or proper row controls |
| Putting emails/tokens inside `RAISE EXCEPTION` | Leaks into responses and logs | Generic message, SQLSTATE |
| Returning raw exceptions in HTTP responses | Leaks constraints, SQL, schema, values | Error mapper and correlation ID |
| Auto-logging `MESSAGE_TEXT`, `DETAIL`, `CONTEXT` | May contain raw data values | Log selected fields intentionally |
| Using `WHEN OTHERS THEN RETURN NULL` | Hides coding and permission bugs | Catch expected errors, log safely, rethrow/map |
| Logging all SQL bind parameters | Exposes PII and credentials | Audit log configs, filter fields, parameterize |
| Thinking prepared statements prevent log leaks | APM, drivers, or DB logs can still log binds | Audit the entire pipeline |
| Enabling `log_statement = 'all'` without review | Logs may capture sensitive literals | Log policies and access controls |
| Giving support accounts full DB stats access | Can view query text of other sessions | Grant stats privileges strictly as needed |
| Masking after dumping data to QA | Dumps/temp files already held raw values | Mask before data leaves protected zones |
| Using masked data for every test type | Breaks uniqueness, joins, and distributions | Purpose-built synthetic fixtures |
| Treating tokens as anonymous data | Linkable or reversible via vault | Protect mappings/keys and evaluate linkability |
| Returning "email exists" errors in password reset | User enumeration | Uniform messages and rate limiting |
| Masking values while keeping rare timestamps/orders | Enables inference from side attributes | Aggregation, coarse timestamps, suppression |
| Using `RETURNING *` | Returns every column of the row | `RETURNING` only columns caller needs |
| Skipping tests with real restricted roles | Owners see more than runtime accounts | Test using restricted accounts |

## 22. Practice Exercises With Solutions

Exercises build on schema `lab_r384` and its functions. Lesson data is synthetic. Items marked **expected error** must be run individually in a sandbox; if a transaction aborts, run `ROLLBACK` before continuing.

### Exercise 1 — Identify Data Exposure Spots

**Scenario:** A practice task only needs to display order status, yet runs:

~~~sql
SELECT *
FROM lab_r384.customers;
~~~

**Question:** Why is this inappropriate?

**Solution:** The query returns `email`, `phone`, `tax_id`, `internal_note`, and other unneeded columns. List exact required columns, use synthetic data or a masking view—do not rely on manually obscuring screenshots afterward.

### Exercise 2 — Masking Emails in SELECT

**Requirement:** Display `customer_ref` and masked email using the function.

**Solution:**

~~~sql
SELECT
    customer_ref,
    lab_r384.mask_email(email) AS email_display
FROM lab_r384.customers
ORDER BY customer_ref;
~~~

### Exercise 3 — Masking Phone Numbers

**Requirement:** Keep only the last four digits after stripping spaces and plus signs.

**Solution:**

~~~sql
SELECT
    customer_ref,
    lab_r384.mask_phone(phone) AS phone_display
FROM lab_r384.customers;
~~~

The function normalizes to digits before masking. Also test short numbers, `NULL`, and formats with extensions.

### Exercise 4 — Knowing Only Whether an Email Exists

**Requirement:** Return only a boolean flag without returning the email.

**Solution:**

~~~sql
SELECT
    customer_ref,
    email IS NOT NULL AS has_email
FROM lab_r384.customers;
~~~

Never fetch raw emails and mask them when only a `NULL` check is needed.

### Exercise 5 — Value Banding

**Requirement:** Group order totals into three bands: under 100,000, 100,000–199,999, and 200,000+.

**Solution:**

~~~sql
SELECT
    CASE
        WHEN total_amount < 100000 THEN 'Under 100K'
        WHEN total_amount < 200000 THEN '100K-199K'
        ELSE '200K and above'
    END AS amount_band,
    COUNT(*) AS order_count
FROM lab_r384.orders
GROUP BY 1;
~~~

Output reduces granularity compared to individual amounts. Small buckets with few rows still pose inference risks.

### Exercise 6 — Does Masking Prevent Raw Column Reads?

**Scenario:** A role holds `SELECT` on `customers`, and the query calls `mask_email(email)`.

**Solution:** **No.** Callers can run `SELECT email` directly if they retain raw privileges. Use views/column grants and revoke raw column access.

### Exercise 7 — Creating a Masked-Only View

**Requirement:** Support needs a view with `customer_ref`, `masked_email`, and `masked_phone`.

**Solution:**

~~~sql
CREATE VIEW lab_r384.support_contact_safe AS
SELECT
    customer_ref,
    lab_r384.mask_email(email) AS masked_email,
    lab_r384.mask_phone(phone) AS masked_phone
FROM lab_r384.customers;
~~~

Then grant schema `USAGE` and view `SELECT` to the appropriate role; omit base-table `SELECT` so the view is the sole read path.

### Exercise 8 — Why Omit tax_id?

**Scenario:** Staff only need to verify contact emails. A view includes partially masked `tax_id`.

**Solution:** If `tax_id` is not needed, **omit the column completely**. Masking is no excuse for keeping unneeded columns in outputs.

### Exercise 9 — Safe Error Messages

**Requirement:** Replace an error printing email:

~~~sql
-- DO NOT USE:
RAISE EXCEPTION 'Email % already exists', p_email;
~~~

**Solution:**

~~~sql
RAISE EXCEPTION USING
    ERRCODE = 'PZ001',
    MESSAGE = 'Request could not be completed';
~~~

Never place email in `MESSAGE`, `DETAIL`, or `HINT`.

### Exercise 10 — SQLSTATE for Unique Violations

**Question:** What SQLSTATE does PostgreSQL use for `unique_violation`?

**Solution:** `23505`. Applications should branch on structured SQLSTATE/error codes rather than parsing message strings.

### Exercise 11 — What Can Duplicate Errors Leak?

**Scenario:** Two records share an email; the database returns `DETAIL` with the key value.

**Solution:** The raw email can appear in error responses or logs. Do not disable `UNIQUE` constraints; map errors in the API, restrict logs, and withhold `DETAIL` from end users.

### Exercise 12 — GET STACKED DIAGNOSTICS

**Requirement:** Capture the SQLSTATE of the caught exception.

**Solution:**

~~~sql
GET STACKED DIAGNOSTICS
    v_sqlstate = RETURNED_SQLSTATE;
~~~

Do not log `MESSAGE_TEXT`, `PG_EXCEPTION_DETAIL`, or `PG_EXCEPTION_CONTEXT` by default, as they can contain sensitive data.

### Exercise 13 — RAISE; vs. a New Exception?

**Question:** Inside a handler, can `RAISE;` return an original message containing raw data to clients?

**Solution:** **Yes.** `RAISE;` rethrows the original exception. For safe responses, record diagnostics in controlled internal logs and map to a generic exception/message at the boundary.

### Exercise 14 — Are Prepared Statements Enough?

**Scenario:** An app uses bind parameters, yet the database log records parameter values when queries fail.

**Solution:** Prepared statements mitigate SQL injection and separate data from syntax, yet **do not guarantee logs omit bound values**. Audit driver, database, APM configs, and logging policies.

### Exercise 15 — Masking and RLS

**Question:** RLS restricts tenant A to reading only A's rows. Are emails inside those rows masked automatically?

**Solution:** **No.** RLS filters rows; masking/views/column privileges govern columns and display values. Combine them per goal.

### Exercise 16 — Encryption vs. Masking

**Question:** A table is encrypted at rest, and an account holds `SELECT` on `email`. Can queries return plaintext email?

**Solution:** **Yes.** Encryption at rest does not alter authorized query results. Controlling output requires authorization or masking layers.

### Exercise 17 — Does Hashing Emails Anonymize Data?

**Question:** Is exporting `SHA256(email)` enough to call the dataset fully anonymous?

**Solution:** **No.** Emails can be matched against candidate lists. Unkeyed hashing is not safe tokenization; assess keyed HMAC, linkability, and inference risks.

### Exercise 18 — API Responses

**Requirement:** Choose a safer response on database errors.

**Solution:** Return a business error code and correlation ID, e.g., `REQUEST_COULD_NOT_BE_COMPLETED`, without raw SQL, `DETAIL`, stack traces, or duplicate-key emails.

### Exercise 19 — User Enumeration

**Scenario:** A password-reset endpoint distinguishes "email does not exist" from "email is registered."

**Solution:** Attackers can enumerate registered accounts. Use uniform messages, rate limiting, monitoring, and workflow verification.

### Exercise 20 — Static Masking Before Sharing

**Question:** Should you export a raw database to QA and run a masking script afterward?

**Solution:** No, because dump files, temporary copies, and logs have already left the protected zone. Transform data **before moving it** into less-controlled environments, and prefer synthetic data.

### Exercise 21 — RETURNING

**Requirement:** After `INSERT`ing an order, the app only needs ID and status. Should it use `RETURNING *`?

**Solution:** No. Use:

~~~sql
RETURNING order_id, order_status;
~~~

Return only required columns.

### Exercise 22 — Testing as Owner

**Scenario:** A view works when run as the owner. Can you conclude the support role sees only masked data?

**Solution:** **No.** The owner holds broader rights than the support role and can read the base table. Connect or `SET ROLE` safely to the restricted role, verify the view succeeds, and verify raw base-table access is denied.

### Exercise 23 — Logging Stack Traces

**Question:** What details can a stack trace expose besides class names?

**Solution:** It can expose SQL text, schema/table/column names, files, parameter values inside exception messages, and internal paths. Store only in controlled internal channels with filtering, never in end-user responses.

### Exercise 24 — Choosing an Approach for Tutorials

**Requirement:** You need a public tutorial with reproducible results. Should you choose masked production data or synthetic fixtures?

**Solution:** Prefer **synthetic fixtures** with realistic structure and scenarios. If a real copy is unavoidable, evaluate re-identification, tokens, linkage, logs, backups, and masking before sharing.

## 23. Checklist Before Sharing Practice Results

- [ ] Data is synthetic or explicitly approved for use.
- [ ] Queries list explicit columns; no careless `SELECT *`.
- [ ] No raw emails, phone numbers, IDs, or internal notes outside scope.
- [ ] `RETURNING` returns only necessary columns.
- [ ] Results, CSVs, screenshots, notebooks, and query history are reviewed.
- [ ] Error messages contain no raw input, tokens, passwords, or sensitive `DETAIL`.
- [ ] APIs never return stack traces, SQL text, or constraint details to end users.
- [ ] Logs, APM, and `pg_stat_activity` access and settings are controlled.
- [ ] Views/roles/RLS are tested with restricted accounts, not only owners.
- [ ] Tokens/pseudonyms are not mistaken for complete anonymization.
- [ ] Temporary files, dumps, and exports follow cleanup policies.
- [ ] Correlation IDs or incident codes enable troubleshooting without logging PII.

## 24. Key Takeaways

| Question | Principle |
| --- | --- |
| Does masking mean anonymization? | **No**; masked values can still be linked/re-identified |
| Does `SELECT` with a mask expression block raw reads? | **No**, if callers retain base-column privileges |
| How to build a narrow output interface? | Controlled views/functions paired with column privileges |
| Does RLS mask column values? | **No**; RLS restricts rows |
| Where should tutorial data come from? | Prefer **synthetic fixtures** |
| Does encryption at rest auto-mask queries? | **No** |
| Is hashing emails safe for anonymization? | Not by default; guessable and still linkable |
| Can database errors leak PII? | Yes, especially constraint `DETAIL` and exception messages |
| Should raw `RAISE` go straight to APIs? | No if message/context can leak data; map at safe boundaries |
| What is SQLSTATE for? | Stable technical codes for error classification |
| Should you log all of `GET STACKED DIAGNOSTICS`? | No; pick fields carefully, avoiding raw message/detail/context |
| Do prepared statements protect logs? | Not automatically; audit drivers/databases/APM |
| Is `RETURNING *` safe? | Not by default; return only needed columns |
| Do masking views need permission tests? | Yes; test with real restricted roles |
| When should static masking run? | Before data leaves protected zones |
| What should an error response contain? | Safe error code, minimal message, correlation ID |

**Core takeaway:** query results and error messages are both **data-export paths**. Minimize data right from queries, views, and APIs; use synthetic data for practice; keep sensitive values out of exceptions and logs; and test under the exact restricted roles that consume the output. Masking is just one layer—combine it with **least privilege, row/column controls, parameterized SQL, log governance, and safe error design** to prevent data leaks during development, testing, and operations.
