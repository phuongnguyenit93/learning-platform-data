# Creation, Update, and Business Validity Timestamps of Data

> **Chapter:** Data Lifecycle  
> **Module:** `DATABASE_FUNDAMENTALS` — building a foundation in database management systems, relational and non-relational models, table structure, keys, integrity constraints, normalization, SQL, transactions, concurrency, indexing, connecting, and operating data warehouses.  
> **Illustrative DBMS:** PostgreSQL.

A record may be created today yet describe an event that happened last week; a change may be entered into the system today yet take effect next month; information that was right earlier may be corrected after a mistake is discovered. If only a single `created_at` column is stored or old data is overwritten with new values, the system struggles to answer: "What value was in effect on June 1?", "When did the organization learn about this change?", "Who edited the record?", and "From when was the old record superseded?".

Data lifecycle management requires distinguishing **when the system recorded data** from **when the data takes effect in business operations**. Together with status, change history, retention periods, and archiving/deletion processes, these concepts make data explainable, auditable, and accurately queryable over time.

This lesson uses PostgreSQL to demonstrate how to model time, manage lifecycle states, store history, handle future-dated and late-recorded changes, and practice querying data at a specific point in time.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish event time, system recorded time, and business valid time.
2. Explain why `created_at` and `updated_at` cannot replace valid time.
3. Choose `date`, `timestamp`, or `timestamptz` according to data semantics.
4. Design validity intervals with clear start and end boundaries.
5. Distinguish lifecycle state from the time interval during which data is effective.
6. Model changes that take effect in the future or are recorded late.
7. Store change history instead of simply overwriting old values.
8. Explain bitemporal models (valid time and transaction/recorded time).
9. Use constraints and transactions to prevent overlapping validity intervals.
10. Query the value effective at a point in time.
11. Manage soft delete, archiving, retention periods, and physical deletion.
12. Track creation/update times using PostgreSQL and audit triggers.
13. Handle timezones, day boundaries, and timestamp precision.
14. Build verification and operational processes for the data lifecycle.

## 2. Why Does a Record Need Multiple Time Concepts?

Suppose a customer contract specifies a new fee rate effective July 1. A staff member enters the information into the database on June 20. On July 5, the organization discovers the effective date should actually be June 15 and corrects it.

There are at least three distinct timestamps:

| Timestamp | Value in Example | Meaning |
|---|---|---|
| Event/source occurrence time | June 15 or July 1 depending on contract terms | When the business condition occurs or begins applying |
| Recorded time | June 20 | When the system receives and saves the information |
| Correction/re-learned time | July 5 | When the system records the corrected information |

With only `updated_at = July 5`, it is impossible to know from which date the fee took effect. With only `effective_from`, it is impossible to know when the system received that information.

### 2.1. Event Time

**Event time** is when an event occurred according to the business source: an order was placed, a payment was confirmed, a sensor recorded a temperature, an employee signed a contract, or a customer changed an address.

This timestamp may originate from a device, external system, or user. It may arrive late, have clock skew, or be adjusted later.

### 2.2. Recorded Time

**Recorded time** is when the database/system records a piece of information. It answers the question "when did the system know this?".

Columns such as `created_at`, `recorded_at`, `ingested_at`, or `received_at` typically represent a type of recorded time. Name them accurately to reflect their meaning:

- `received_at`: when the service received the message.
- `ingested_at`: when the data was loaded into the warehouse/store.
- `recorded_at`: when the information version was recorded in the system.
- `created_at`: when the row/record was created per application convention.

Do not assume these columns share the same value or semantics.

### 2.3. Valid Time

**Valid time** describes the time interval during which an event, attribute, or rule is true in the business domain.

For example:

- Fee A is effective from January 1 through June 30.
- Fee B is effective from July 1 onward.
- An employee belonged to department X during one period, then transferred to department Y.
- A new shipping address takes effect only from the date requested by the customer.

Valid time answers: "At which business time is this information true?".

### 2.4. Do Not Conflate Distinct Timestamps

Consider a payment event:

- The payment terminal generates the event at 10:00.
- The API receives the event at 10:00:03.
- The consumer writes it to the database at 10:00:05.
- Accounting confirms the transaction at 14:00.

All four timestamps can be useful, yet each answers a different question. Do not collapse all of them into a single `created_at` column.

## 3. Common Time Columns and Data Type Selection

PostgreSQL offers common temporal types:

| Type | Meaning | Usage Example |
|---|---|---|
| `date` | Calendar date, no time or timezone | Date of birth, calendar effective date |
| `time` | Time of day, no date | Opening hours |
| `timestamp without time zone` | Date and time without timezone | Local time under a specific convention |
| `timestamp with time zone` (`timestamptz`) | An absolute point in time (instant) | Creation, receipt, event update timestamps |
| `interval` | Duration | 30-day term, wait duration |

### 3.1. Use timestamptz for Absolute Points in Time

For event times or recorded times, `timestamptz` is usually recommended:

~~~sql
CREATE TABLE payment_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payment_ref TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
~~~

PostgreSQL normalizes `timestamptz` values into an absolute instant and displays them according to the session's timezone. This type does not preserve the literal timezone name string that the user supplied. If the source timezone/location must be preserved, store the timezone identifier separately, such as `Asia/Ho_Chi_Minh`.

### 3.2. Use date for Business Dates Without Time of Day

If a contract stipulates "effective from July 1" with no hour/minute semantics, `date` may be more accurate than `timestamptz`.

Do not automatically convert a calendar date to midnight UTC if the business only specifies a date. The interpretation of "July 1" may depend on legal or local timezone rules.

### 3.3. Be Careful with timestamp without time zone

`timestamp without time zone` stores only date/time components and carries no timezone metadata. If an application writes `2026-07-01 09:00` from two different regions, the database does not know whether the two values represent the same instant.

Use this type only when the semantics truly represent local wall-clock time unattached to an instant, or when the system has a clearly documented timezone convention.

### 3.4. Timezones in Applications

Best practices:

- Store instants using `timestamptz`.
- Convert to display timezones at the application layer or via controlled session settings.
- Use IANA timezone names such as `Asia/Ho_Chi_Minh` instead of manually adding fixed hour offsets.
- Store the source timezone separately if local calendar reconstruction is required.
- Test daylight saving time (DST) transitions if the system serves regions with DST.

## 4. How Do created_at, updated_at, and effective_from Differ?

These three columns are often used interchangeably despite having different meanings:

| Column | Question Answered |
|---|---|
| `created_at` | When was the row/record created in the system? |
| `updated_at` | When was the row/record last modified? |
| `effective_from` | When does the value/rule become effective in business terms? |
| `effective_to` | When does the value/rule cease to be effective? |

Example:

~~~sql
CREATE TABLE customer_addresses (
    address_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    address_text TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    effective_from DATE NOT NULL,
    effective_to DATE,
    CHECK (effective_to IS NULL OR effective_to > effective_from)
);
~~~

An address might be entered on June 20 (`created_at`) while the customer requests it take effect on July 1 (`effective_from`). Later, a typo in the address is fixed on June 25 (`updated_at`) without changing the effective date.

### 4.1. DEFAULT Timestamp Does Not Auto-Update on UPDATE

Declaring `updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP` only sets the default on INSERT. It does not automatically change on UPDATE. To auto-update it, the application must assign the column, or use a trigger or equivalent mechanism.

### 4.2. CURRENT_TIMESTAMP, now(), and clock_timestamp()

PostgreSQL provides multiple time functions with different semantics:

| Function | Value |
|---|---|
| `CURRENT_TIMESTAMP` / `now()` / `transaction_timestamp()` | Start time of the current transaction |
| `statement_timestamp()` | Start time of the current statement |
| `clock_timestamp()` | Real wall-clock time at the moment the function is called; can change within the same statement |

If a transaction stays open for a long time before an INSERT, `CURRENT_TIMESTAMP` still reflects the transaction start time. If you want a timestamp closer to the execution time of each call, consider `clock_timestamp()`, though audit requirements must be clearly defined.

There is no single "most accurate" time function for every case. Standardize whether a column measures transaction time, statement time, or wall-clock time.

## 5. Validity Intervals: From When to When?

A value effective over a period is typically modeled with a start point and an end point:

- `valid_from`: start time of validity.
- `valid_to`: end time; can be NULL if unknown or open-ended.

Boundary conventions must be clearly defined. A convenient convention is the **half-open interval** `[from, to)`:

- Includes the start boundary.
- Excludes the end boundary.
- When the previous interval ends at the exact moment the next starts, they do not overlap.

Example:

| Version | Validity Interval |
|---|---|
| Price A | `[2026-01-01, 2026-07-01)` |
| Price B | `[2026-07-01, 2027-01-01)` |
| Price C | `[2027-01-01, infinity)` |

Exactly on July 1, Price B is effective. No point in time belongs to both Price A and Price B.

### 5.1. Why Are Half-Open Intervals Useful?

If both endpoints are closed, two adjacent periods could both contain the boundary instant. With `[from, to)`, closing an old period and opening a new period at the same timestamp becomes unambiguous.

### 5.2. What Does NULL in valid_to Mean?

NULL is commonly used to mean "no end date has been determined yet." Do not arbitrarily interpret NULL as "expired" or "unknown whether effective."

If the business needs to distinguish open-ended (indefinite) from unknown, model it explicitly—for example, with a status or explicit flag. With PostgreSQL range types, an unbounded upper limit is represented as an open-ended range.

### 5.3. Do Not Substitute Status for Time Intervals

A row with `status = 'active'` cannot answer whether it was effective on a past date. Conversely, a time interval does not necessarily indicate the current approval workflow state.

Workflow state and validity interval are two distinct dimensions; both may be needed.

## 6. Lifecycle States and State Transitions

A business entity may go through lifecycle states:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingReview
    PendingReview --> Active: approved
    PendingReview --> Rejected: rejected
    Active --> Superseded: replaced by new version
    Active --> Expired: expired
    Active --> Suspended: suspended
    Suspended --> Active: restored
    Superseded --> Archived
    Expired --> Archived
    Rejected --> Archived
    Archived --> [*]
~~~

State names depend on the business domain. For example:

- `draft`: being drafted.
- `pending_review`: awaiting approval.
- `active`: currently applied.
- `suspended`: temporarily suspended.
- `superseded`: replaced by a newer version.
- `expired`: expired.
- `archived`: archived.
- `rejected`: rejected.

### 6.1. Status Alone Does Not Determine Validity

A record may already be approved (`status = 'approved'`) yet have an effective date in the future. It is not yet applied today.

A record may have `status = 'expired'` yet still be valid historical information explaining past transactions.

Therefore, the condition "effective at time T" often needs to evaluate both status and validity interval according to business rules.

### 6.2. State Transitions Must Be Controlled

Every state should not be allowed to transition to every other state. For example, a `rejected` contract may not be allowed to jump straight to `active`; a new version or re-approval workflow may be required.

Transitions can be enforced at the application layer, in stored procedures, triggers, or transition tables. `CHECK` constraints are good for restricting allowed values, but cannot by themselves express all valid state transitions.

## 7. Time-Effective Data Modeling

Suppose a business stores fee rates per customer. Each customer can have multiple fee versions, each applying over a time interval.

A simple model:

~~~sql
CREATE TABLE customer_rates (
    rate_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    rate_amount NUMERIC(12, 2) NOT NULL
        CHECK (rate_amount >= 0),
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
~~~

Querying the version effective at a point in time:

~~~sql
SELECT rate_id, customer_id, rate_amount
FROM customer_rates
WHERE customer_id = 42
  AND valid_from <= TIMESTAMPTZ '2026-07-01 00:00:00+07'
  AND (valid_to IS NULL
       OR TIMESTAMPTZ '2026-07-01 00:00:00+07' < valid_to);
~~~

The condition uses `< valid_to` to implement the `[valid_from, valid_to)` interval.

### 7.1. Historical Data Must Be Preserved

When the fee rate changes, do not overwrite `rate_amount` on the same row if historical queries are needed. Instead:

1. Close the validity interval of the old version.
2. Insert a row for the new version.
3. Commit both changes in the same transaction.

This allows querying the fee rate at any point in time retained in history.

### 7.2. Querying the Current Version

You can query as of the current timestamp:

~~~sql
SELECT customer_id, rate_amount, valid_from, valid_to
FROM customer_rates
WHERE customer_id = 42
  AND valid_from <= CURRENT_TIMESTAMP
  AND (valid_to IS NULL OR CURRENT_TIMESTAMP < valid_to);
~~~

If multiple simultaneous effective versions are allowed, the query may return multiple rows. If the business requires at most one effective fee per customer at any given time, enforce it with a constraint rather than relying solely on application code.

## 8. Preventing Overlapping Validity Intervals

A critical bug occurs when two versions are simultaneously effective for one customer at the same time. This can happen when two concurrent requests add a new fee or when effective dates are edited inconsistently.

PostgreSQL supports range types and exclusion constraints to enforce non-overlapping intervals.

### 8.1. Using tstzrange

Install the `btree_gist` extension if equality comparisons on `customer_id` are needed alongside range overlap in GiST. The extension must be installed in the target database and may require administrative privileges:

~~~sql
CREATE EXTENSION IF NOT EXISTS btree_gist;
~~~

Table design:

~~~sql
CREATE TABLE customer_rates_temporal (
    rate_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    rate_amount NUMERIC(12, 2) NOT NULL
        CHECK (rate_amount >= 0),
    valid_during TSTZRANGE NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CHECK (NOT isempty(valid_during)),

    EXCLUDE USING GIST (
        customer_id WITH =,
        valid_during WITH &&
    )
);
~~~

The exclusion constraint prevents two rows with the same `customer_id` from having intersecting `valid_during` ranges. `&&` is the range overlap operator.

### 8.2. Inserting Two Adjacent Intervals

~~~sql
INSERT INTO customer_rates_temporal
    (customer_id, rate_amount, valid_during)
VALUES
    (42, 10.00,
     tstzrange(
        TIMESTAMPTZ '2026-01-01 00:00:00+07',
        TIMESTAMPTZ '2026-07-01 00:00:00+07',
        '[)'
     )),
    (42, 12.00,
     tstzrange(
        TIMESTAMPTZ '2026-07-01 00:00:00+07',
        NULL,
        '[)'
     ));
~~~

The two ranges do not overlap because the first excludes the upper bound July 1, while the second starts at July 1.

### 8.3. Attempting to Insert an Overlapping Interval

~~~sql
INSERT INTO customer_rates_temporal
    (customer_id, rate_amount, valid_during)
VALUES (
    42,
    11.00,
    tstzrange(
        TIMESTAMPTZ '2026-06-15 00:00:00+07',
        TIMESTAMPTZ '2026-08-01 00:00:00+07',
        '[)'
    )
);
~~~

This statement is rejected because the new range overlaps one or more existing ranges for customer 42.

### 8.4. Why Is a Constraint Better Than a Pre-Check SELECT?

If two transactions both run a `SELECT` to check "no overlapping range exists," both may see no existing row and then both INSERT. Application-level checks alone do not protect against race conditions.

An exclusion constraint is enforced by the database at write time and protects the rule at the data layer. The application must catch constraint errors, roll back, or handle them in a new transaction.

## 9. Updating Future-Effective Versions

Suppose customer 42's current rate has an open-ended interval from the start of the year. The business wants to apply a new rate starting July 1.

Close the old interval and insert the new interval in the same transaction:

~~~sql
BEGIN;

UPDATE customer_rates_temporal
SET valid_during = tstzrange(
    lower(valid_during),
    TIMESTAMPTZ '2026-07-01 00:00:00+07',
    '[)'
)
WHERE customer_id = 42
  AND upper_inf(valid_during);

INSERT INTO customer_rates_temporal
    (customer_id, rate_amount, valid_during)
VALUES (
    42,
    12.00,
    tstzrange(
        TIMESTAMPTZ '2026-07-01 00:00:00+07',
        NULL,
        '[)'
    )
);

COMMIT;
~~~

If the UPDATE finds no active row, the application must determine whether that is a valid state or a business error before INSERTing. In production code, check the affected row count and handle repeated update scenarios.

### 9.1. Why Must They Be in the Same Transaction?

If closing the old interval commits before the new interval is inserted, the system temporarily has no rate for the upcoming period. If the new version is inserted before closing the old one, the constraint may report an overlap.

A single transaction ensures both operations succeed or roll back together.

### 9.2. Concurrent Updates

The exclusion constraint prevents two overlapping versions from committing. If two requests simultaneously modify the validity schedule, one transaction may wait or fail due to a constraint conflict. The application should catch the error, re-read current data, and request a fresh decision rather than blindly overwriting.

## 10. Retroactive and Late-Recorded Changes

A change may be entered after its effective start date. For example, on July 5, accounting receives a notice that a fee actually changed on June 15.

This is a **backdated change**: recorded time is July 5, while valid time starts June 15.

If only a validity table is stored, the system can query the correct business fee as of June 20, but it cannot know that before July 5 the system believed the old fee was still in effect.

When both questions must be answered:

- "According to what we know today, what value was effective on June 20?"
- "On June 25, what value had the system recorded as true for June 20?"

then both valid time and recorded/transaction time must be stored.

### 10.1. Bitemporal Data

A bitemporal model stores two intervals:

| Time Axis | Meaning |
|---|---|
| Valid time | Interval during which the business truth is effective |
| Transaction/recorded time | Interval during which that version is considered recorded by the system |

A row can carry:

- `valid_during`: business validity interval.
- `recorded_during`: interval during which that version existed in the system's recorded history.

When correcting information, do not erase traces of the old version; close the old recorded time interval and create a new version.

### 10.2. Illustrative Bitemporal Table

~~~sql
CREATE TABLE customer_rate_history (
    history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    rate_amount NUMERIC(12, 2) NOT NULL
        CHECK (rate_amount >= 0),
    valid_during TSTZRANGE NOT NULL,
    recorded_during TSTZRANGE NOT NULL,
    CHECK (NOT isempty(valid_during)),
    CHECK (NOT isempty(recorded_during))
);
~~~

Suppose initially the system records rate 10 effective from January 1 onward:

~~~sql
INSERT INTO customer_rate_history
    (customer_id, rate_amount, valid_during, recorded_during)
VALUES (
    42,
    10.00,
    tstzrange(
        TIMESTAMPTZ '2026-01-01 00:00:00+07',
        NULL,
        '[)'
    ),
    tstzrange(
        TIMESTAMPTZ '2026-01-01 08:00:00+07',
        NULL,
        '[)'
    )
);
~~~

On July 5, the system receives an adjustment decision: rate 10 was effective only until June 15; rate 12 is effective from June 15 onward. We close the old recorded version and insert two new versions in the same transaction:

~~~sql
BEGIN;

UPDATE customer_rate_history
SET recorded_during = tstzrange(
    lower(recorded_during),
    TIMESTAMPTZ '2026-07-05 09:00:00+07',
    '[)'
)
WHERE customer_id = 42
  AND upper_inf(recorded_during);

INSERT INTO customer_rate_history
    (customer_id, rate_amount, valid_during, recorded_during)
VALUES
(
    42,
    10.00,
    tstzrange(
        TIMESTAMPTZ '2026-01-01 00:00:00+07',
        TIMESTAMPTZ '2026-06-15 00:00:00+07',
        '[)'
    ),
    tstzrange(
        TIMESTAMPTZ '2026-07-05 09:00:00+07',
        NULL,
        '[)'
    )
),
(
    42,
    12.00,
    tstzrange(
        TIMESTAMPTZ '2026-06-15 00:00:00+07',
        NULL,
        '[)'
    ),
    tstzrange(
        TIMESTAMPTZ '2026-07-05 09:00:00+07',
        NULL,
        '[)'
    )
);

COMMIT;
~~~

### 10.3. Querying Along Both Time Axes

Value known as of July 10, effective in business terms on June 20:

~~~sql
SELECT rate_amount
FROM customer_rate_history
WHERE customer_id = 42
  AND valid_during @> TIMESTAMPTZ '2026-06-20 12:00:00+07'
  AND recorded_during @> TIMESTAMPTZ '2026-07-10 12:00:00+07';
~~~

The result is 12.

Value the system had recorded on June 25 for the business time June 20:

~~~sql
SELECT rate_amount
FROM customer_rate_history
WHERE customer_id = 42
  AND valid_during @> TIMESTAMPTZ '2026-06-20 12:00:00+07'
  AND recorded_during @> TIMESTAMPTZ '2026-06-25 12:00:00+07';
~~~

The result is 10.

This is the key benefit of a bitemporal model: distinguishing "corrected business truth" from "what the system knew at a given time."

### 10.4. Bitemporal Models Require Clear Update Rules

The illustrative table above does not automatically prevent all two-dimensional overlaps. Production systems must precisely define invariants:

- Are overlapping valid-time versions allowed across different recorded-time intervals?
- Within the same recorded-time instant, does each customer have at most one effective value?
- How must retroactive corrections split old intervals?
- Must old versions be retained indefinitely for audit requirements?

Then design appropriate exclusion constraints, triggers, or transactional workflows. Do not blindly apply a simple "no overlap" constraint over the entire two-dimensional history if it would forbid legitimate historical versions.

## 11. Change History: Overwrite or Version?

Not every table needs a bitemporal model. Choose the history level according to business requirements.

| Model | Characteristics | When Suitable |
|---|---|---|
| Keep only current state | UPDATE overwrites the row | Data rarely needs historical traceability |
| Audit log | Records who, when, action, and before/after values | Need change auditing |
| Versioned rows | Each version is a row with valid_from/to | Need to query state over time |
| Bitemporal | Stores both valid time and recorded time | Need to query both business history and system knowledge history |
| Event log/event sourcing | Stores immutable events, derives state from events | Domain centers on event sequences and requires replay |

### 11.1. An Audit Log Is Not Automatically Valid-Time History

An audit log can show that a row was edited at 10:00 and what the old/new values were. However, if business effective dates are not stored, you cannot accurately deduce when the change began applying.

### 11.2. Event Logs Differ from Current State Tables

An event log records events such as `OrderPlaced`, `PaymentCaptured`, and `AddressChanged`. A current state table can be an aggregation derived from those events.

It is not necessary to use event sourcing for every system. A state table combined with an audit log may suffice if business requirements are simpler.

## 12. Automatically Updating updated_at with a Trigger

Prepare a separate lab table so trigger, audit, and soft-delete examples can run independently:

~~~sql
CREATE SCHEMA IF NOT EXISTS lifecycle_lab;

CREATE TABLE lifecycle_lab.customers (
    customer_id BIGINT PRIMARY KEY,
    display_name TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO lifecycle_lab.customers(customer_id, display_name)
VALUES (42, 'Lan')
ON CONFLICT (customer_id) DO NOTHING;
~~~

A trigger can set `updated_at` whenever a row changes:

~~~sql
CREATE OR REPLACE FUNCTION lifecycle_lab.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := clock_timestamp();
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_customers_updated_at
BEFORE UPDATE ON lifecycle_lab.customers
FOR EACH ROW
EXECUTE FUNCTION lifecycle_lab.set_updated_at();
~~~

The lab table already has an `updated_at` column; in an actual application schema, add the column before creating the trigger.

### 12.1. Triggers Do Not Replace Audit History

`updated_at` only indicates the latest modification. It does not store previous values, the actor, the reason for editing, or intermediate edits.

If history is needed, create a separate audit/version table and record changes in the same transaction.

## 13. Creating an Audit Log for Changes

Example audit table storing operation, source table, row key, old/new values, and recording timestamp:

~~~sql
CREATE TABLE lifecycle_lab.data_audit (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    table_name TEXT NOT NULL,
    row_key TEXT NOT NULL,
    operation TEXT NOT NULL
        CHECK (operation IN ('INSERT', 'UPDATE', 'DELETE')),
    old_data JSONB,
    new_data JSONB,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    session_identity TEXT NOT NULL,
    effective_role TEXT NOT NULL
);
~~~

Trigger function:

~~~sql
CREATE OR REPLACE FUNCTION lifecycle_lab.audit_row_change()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_old JSONB;
    v_new JSONB;
    v_key TEXT;
BEGIN
    IF TG_OP = 'INSERT' THEN
        v_old := NULL;
        v_new := to_jsonb(NEW);
        v_key := v_new ->> 'customer_id';
    ELSIF TG_OP = 'UPDATE' THEN
        v_old := to_jsonb(OLD);
        v_new := to_jsonb(NEW);
        v_key := v_new ->> 'customer_id';
    ELSE
        v_old := to_jsonb(OLD);
        v_new := NULL;
        v_key := v_old ->> 'customer_id';
    END IF;

    INSERT INTO lifecycle_lab.data_audit (
        table_name,
        row_key,
        operation,
        old_data,
        new_data,
        recorded_at,
        session_identity,
        effective_role
    )
    VALUES (
        TG_TABLE_SCHEMA || '.' || TG_TABLE_NAME,
        COALESCE(v_key, 'unknown'),
        TG_OP,
        v_old,
        v_new,
        clock_timestamp(),
        session_user,
        current_user
    );

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;

    RETURN NEW;
END;
$$;
~~~

Attach the trigger to the table:

~~~sql
CREATE TRIGGER trg_customers_audit
AFTER INSERT OR UPDATE OR DELETE
ON lifecycle_lab.customers
FOR EACH ROW
EXECUTE FUNCTION lifecycle_lab.audit_row_change();
~~~

The lab example runs under a role that has write permission to `lifecycle_lab.data_audit`. Trigger functions default to invoker privileges, so the role updating the table also needs INSERT permission on the audit table. In production, if you do not want runtime roles writing directly to the audit table, you can design a `SECURITY DEFINER` function with a narrowly privileged owner, a fixed safe `search_path`, and schema-qualified object names; this must be thoroughly tested because the function executes with the owner's privileges.

### 13.1. Audit Triggers Run Inside the Source Operation's Transaction

If the UPDATE on the customers table rolls back, the audit INSERT in the same transaction also rolls back. This behavior is appropriate when auditing needs to reflect committed changes to the source table.

If rejected attempts or security events occurring outside a business transaction also need logging, a separate logging/monitoring system is required; transactional triggers cannot record rolled-back changes.

### 13.2. session_user and current_user

- `session_user` typically reflects the initially authenticated identity.
- `current_user` reflects the currently active role, which may change via `SET ROLE` or function context.

If all end users connect through a shared application login, `session_user` only identifies that service account. To record the business actor, the application can pass the user ID into a transaction-local context, but that value must be treated as application-asserted data and protected against spoofing according to the trust model.

### 13.3. Do Not Blindly Store Sensitive Data in Audits

Storing `to_jsonb(OLD)` and `to_jsonb(NEW)` can copy emails, national IDs, tokens, or sensitive fields into the audit table. You should:

- Audit only the necessary columns.
- Mask/redact sensitive data.
- Restrict read permissions on audit data.
- Define audit retention periods.
- Verify logs do not accidentally contain secrets or personal data.

## 14. Soft Delete, Archiving, and Physical Deletion

The data lifecycle does not end at the `inactive` state. Systems must distinguish:

- **Soft delete:** marking a row so it is no longer used in normal workflows.
- **Archive:** moving infrequently accessed data to an appropriate storage tier.
- **Retention:** the duration data must be kept according to business/policy requirements.
- **Hard delete:** removing the row from the primary table/system.
- **Purge:** thorough removal from copies/systems within policy scope, subject to capability and legal requirements.

### 14.1. Soft Delete

A simple approach:

~~~sql
ALTER TABLE lifecycle_lab.customers
ADD COLUMN deleted_at TIMESTAMPTZ,
ADD COLUMN deleted_by TEXT;
~~~

Marking as deleted:

~~~sql
UPDATE lifecycle_lab.customers
SET deleted_at = clock_timestamp(),
    deleted_by = 'support_operator'
WHERE customer_id = 42
  AND deleted_at IS NULL;
~~~

Normal business queries filter:

~~~sql
SELECT customer_id, display_name
FROM lifecycle_lab.customers
WHERE deleted_at IS NULL;
~~~

### 14.2. Soft Delete Is Not a Security Control

Rows marked as deleted still exist and can be read if a role has SELECT privileges. If access must be restricted, use authorization, views, RLS, or appropriate mechanisms.

Soft delete also does not automatically satisfy personal data deletion requirements. Data may still remain in audits, replicas, backups, caches, search indexes, and analytical warehouses.

### 14.3. Archiving Data

Historical data can be stored in:

- Archive tables in the same database.
- Separate archive databases.
- Object storage or data warehouses.
- Older partitions set to read-only.
- Storage systems satisfying retention/compliance requirements.

Define how data is re-queried, access permissions, integrity checks, and recovery capability. Archiving does not mean the data has been deleted.

### 14.4. Retention and Purge

A retention policy should define:

1. Data category and intended purpose.
2. Event that starts the retention clock.
3. Duration to retain.
4. Legal hold or investigation conditions.
5. Deletion and approval process.
6. Handling of copies, backups, replicas, and caches.
7. Evidence of purge completion.

Do not set one blanket retention period for every table. Retention depends on contracts, laws, operational needs, and organizational policy.

## 15. Late-Arriving, Duplicate, and Out-of-Order Events

In distributed systems, event time and ingestion time can differ. A message may:

- Arrive minutes or hours after the event.
- Be delivered multiple times.
- Arrive out of order.
- Have an unreliable device timestamp.
- Be corrected after storage.

### 15.1. Store Both Event Time and Ingestion Time

~~~sql
CREATE TABLE telemetry_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_id TEXT NOT NULL,
    source_event_id TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    payload JSONB NOT NULL,
    UNIQUE (source_id, source_event_id)
);
~~~

`occurred_at` is when the source reports the event happened; `ingested_at` is when the system received it. The UNIQUE key helps detect re-sent events from the same source if the source identifier is stable.

### 15.2. Idempotency During Ingestion

`INSERT ... ON CONFLICT` can be used to handle duplicate messages per policy:

~~~sql
INSERT INTO telemetry_events (
    source_id,
    source_event_id,
    occurred_at,
    payload
)
VALUES (
    'sensor-17',
    'evt-000042',
    TIMESTAMPTZ '2026-07-01 09:15:00+07',
    '{"temperature": 28.4}'::jsonb
)
ON CONFLICT (source_id, source_event_id)
DO NOTHING;
~~~

Not every duplicate should be silently ignored. If the same event ID arrives with a different payload, detect and handle it as a data conflict rather than silently treating it as a valid retry.

### 15.3. Do Not Blindly Trust Device Timestamps

If source timestamps are wrong or clocks drift, event order may not reflect real order. Consider sequence numbers, source IDs, ingestion time, clock synchronization, and late-arriving data handling rules.

## 16. History and Time-Based Indexing

Tables storing many versions can grow quickly. Indexes must serve common query patterns:

- Looking up a version by customer and timestamp.
- Finding currently effective versions.
- Retrieving history ordered by recorded_at.
- Finding late-arriving data.
- Filtering data to archive by date.

B-tree example:

~~~sql
CREATE INDEX idx_customer_rates_customer_from
ON customer_rates (customer_id, valid_from DESC);
~~~

When using range types, GiST indexes can support range operators like `@>` and `&&`. The exclusion constraint in section 8 already creates an associated GiST index for the constraint.

### 16.1. Partial Index for Non-Deleted Rows

~~~sql
CREATE INDEX idx_customers_active
ON lifecycle_lab.customers (customer_id)
WHERE deleted_at IS NULL;
~~~

A partial index contains only rows satisfying the condition. Queries must include a matching predicate for the planner to consider using it.

### 16.2. Time-Based Partitioning

Large event tables can be partitioned by day/month to support management and retention. Example:

~~~sql
CREATE TABLE event_log (
    event_id BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL
) PARTITION BY RANGE (occurred_at);

CREATE TABLE event_log_2026_07
PARTITION OF event_log
FOR VALUES FROM ('2026-07-01 00:00:00+00')
TO ('2026-08-01 00:00:00+00');
~~~

Partitioning does not automatically replace indexes, retention policies, or backups. Before detaching/dropping old partitions, confirm retention, legal holds, and recovery requirements.

## 17. Clocks, Ordering, and Timestamp Reliability

Clocks across multiple machines are not perfectly uniform. Clocks can drift due to NTP configuration, VM pause/resume, offline devices, or synchronization failures.

Principles:

- Use a trusted server clock for recorded time when needed for auditing.
- Store source event time separately and do not overwrite it with ingestion time.
- Do not rely on a single timestamp as a total order across distributed events.
- When ordering within an aggregate is needed, use sequences/versions or domain ordering mechanisms.
- Use IDs/sequences for identity; timestamps are not unique keys.
- Document source timezone and precision.

### 17.1. Transaction Timestamp Is Not Commit Timestamp

`CURRENT_TIMESTAMP` in PostgreSQL reflects the start time of the transaction, not the exact time the transaction commits. If a transaction runs for 30 seconds, this value can be significantly earlier than commit time.

If the business needs "when the application received the data," record the timestamp at the ingestion layer. If exact commit ordering across transactions must be tracked, choose a mechanism suited to the requirements and system capabilities; do not assume `created_at DEFAULT now()` is commit time.

### 17.2. Time and Event Ordering

Two events can share the same timestamp due to resolution or source clocks. If ordering must be disambiguated, combine timestamp with a sequence/event ID or source offset. Do not rely on `ORDER BY occurred_at` alone to infer strict causal order.

## 18. Lab: Managing Fee Versions by Validity

Run this in a dedicated lab database. If you lack permissions to install extensions, ask a DBA to prepare `btree_gist` or use a simple table without the exclusion constraint to observe the rest.

### Step 1 — Prepare Extension and Table

~~~sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

DROP TABLE IF EXISTS lab_customer_rates;

CREATE TABLE lab_customer_rates (
    rate_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    rate_amount NUMERIC(12, 2) NOT NULL
        CHECK (rate_amount >= 0),
    valid_during TSTZRANGE NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CHECK (NOT isempty(valid_during)),
    EXCLUDE USING GIST (
        customer_id WITH =,
        valid_during WITH &&
    )
);
~~~

### Step 2 — Insert Initial Rate

~~~sql
INSERT INTO lab_customer_rates
    (customer_id, rate_amount, valid_during)
VALUES (
    42,
    10.00,
    tstzrange(
        TIMESTAMPTZ '2026-01-01 00:00:00+07',
        NULL,
        '[)'
    )
);
~~~

### Step 3 — Query at a Specific Point in Time

~~~sql
SELECT customer_id, rate_amount
FROM lab_customer_rates
WHERE customer_id = 42
  AND valid_during @> TIMESTAMPTZ '2026-03-15 12:00:00+07';
~~~

Result: rate 10.

### Step 4 — Schedule a Future Change

~~~sql
BEGIN;

UPDATE lab_customer_rates
SET valid_during = tstzrange(
    lower(valid_during),
    TIMESTAMPTZ '2026-07-01 00:00:00+07',
    '[)'
)
WHERE customer_id = 42
  AND upper_inf(valid_during);

INSERT INTO lab_customer_rates
    (customer_id, rate_amount, valid_during)
VALUES (
    42,
    12.00,
    tstzrange(
        TIMESTAMPTZ '2026-07-01 00:00:00+07',
        NULL,
        '[)'
    )
);

COMMIT;
~~~

### Step 5 — Check Two Boundary Timestamps

~~~sql
SELECT rate_amount
FROM lab_customer_rates
WHERE customer_id = 42
  AND valid_during @> TIMESTAMPTZ '2026-06-30 23:59:59+07';

SELECT rate_amount
FROM lab_customer_rates
WHERE customer_id = 42
  AND valid_during @> TIMESTAMPTZ '2026-07-01 00:00:00+07';
~~~

The results are 10 and 12 respectively. This demonstrates the `[from, to)` boundary.

### Step 6 — Attempt to Insert an Overlapping Interval

~~~sql
INSERT INTO lab_customer_rates
    (customer_id, rate_amount, valid_during)
VALUES (
    42,
    11.00,
    tstzrange(
        TIMESTAMPTZ '2026-06-15 00:00:00+07',
        TIMESTAMPTZ '2026-08-01 00:00:00+07',
        '[)'
    )
);
~~~

Expected result: PostgreSQL rejects it due to the exclusion constraint. Any explicit transaction containing the failing statement will enter an aborted state; roll back before continuing.

### Step 7 — Inspect History

~~~sql
SELECT
    rate_id,
    customer_id,
    rate_amount,
    lower(valid_during) AS valid_from,
    upper(valid_during) AS valid_to,
    recorded_at
FROM lab_customer_rates
WHERE customer_id = 42
ORDER BY lower(valid_during);
~~~

### Step 8 — Clean Up Lab Data

~~~sql
DROP TABLE IF EXISTS lab_customer_rates;
~~~

Only run the DROP command in the practice database.

## 19. Common Mistakes in Data Lifecycle Management

| Mistake | Consequence | Fix |
|---|---|---|
| Using created_at as effective date | Cannot answer business history accurately | Store valid_from/valid_to separately |
| Overwriting old values | Loss of historical query capability | Versioned rows or audit history |
| Storing only event time | Unknown when the system received data | Store received_at/ingested_at |
| Using timestamp without time zone for instants | Ambiguity across multiple timezones | Use timestamptz |
| Using now() thinking it is commit time | Timestamp is transaction start time | Choose timestamp functions by semantics |
| Using closed intervals on both ends | Adjacent versions can collide on boundaries | Use half-open intervals [from, to) |
| Checking overlap only in application code | Race conditions between two transactions | Exclusion constraints/transaction locking |
| Changing status without updating validity | Status and business data contradict | Define state transition rules |
| Treating NULL valid_to as expired | Misinterprets open-ended intervals | Specify NULL meaning explicitly |
| Having only an audit log without valid time | Cannot query business effectiveness | Store valid time as well when needed |
| Uncontrolled full-row audit logging | Duplicates sensitive data | Mask, restrict access, and apply retention |
| Treating soft delete as complete deletion | Data remains in DB/copies | Separate retention/purge processes |
| Dropping old partitions without checking legal hold | Loss of data required to be kept | Check retention and holds before purging |
| Blindly trusting device timestamps | Wrong event order when clocks drift | Store source time and ingestion time separately |
| Using timestamps as unique IDs | Possible collisions or wrong ordering | Use keys/sequences/event IDs |

## 20. Practice Exercises with Answers

### Exercise 1 — Recorded Time vs. Effective Time

A contract is entered on June 20 but takes effect on July 1. Which two columns should express these two meanings?

**Answer:** `recorded_at` or `created_at` for when the system recorded it; `valid_from`/`effective_from` for when it becomes effective in business operations.

### Exercise 2 — Event Time vs. Ingestion Time

A device generates an event at 10:00, and the server receives it at 10:05. Which timestamp should be stored?

**Answer:** Store both `occurred_at = 10:00` and `ingested_at = 10:05`, as they answer two different questions.

### Exercise 3 — created_at

Does declaring `created_at DEFAULT CURRENT_TIMESTAMP` auto-update on UPDATE?

**Answer:** No. DEFAULT applies only on INSERT; updating requires application assignment or a trigger.

### Exercise 4 — now()

In a transaction lasting 20 seconds, what timestamp do two calls to `now()` return?

**Answer:** Both return the transaction start time. `clock_timestamp()` can return different real-time values on each call.

### Exercise 5 — Choosing Data Types

A payment event needs to store an absolute instant. Should you use `timestamp without time zone` or `timestamptz`?

**Answer:** Usually `timestamptz`; store source timezone separately if local timezone reconstruction is needed.

### Exercise 6 — Calendar Dates

A policy takes effect "from July 1," with no time-of-day meaning. Which data type may be appropriate?

**Answer:** `date`, if the business truly defines it by calendar date and timezone does not alter the meaning.

### Exercise 7 — Half-Open Intervals

Does the interval `[Jan 1, Jul 1)` contain the exact timestamp July 1?

**Answer:** No. The interval excludes the upper bound; the next version starting at July 1 claims that instant.

### Exercise 8 — Validity Intervals

Do two versions with intervals `[Jan 1, Jul 1)` and `[Jul 1, infinity)` overlap?

**Answer:** No. They are adjacent under the half-open convention.

### Exercise 9 — Status and Validity

A contract is approved, yet `valid_from` is next month. Is it active today?

**Answer:** Not necessarily. Approved is a workflow status; effectiveness must be evaluated against the business validity interval.

### Exercise 10 — Overwriting

A table only keeps the current rate via UPDATE. Can it answer what the rate was six months ago?

**Answer:** Not without another audit/version history mechanism. Versions or change events must be stored.

### Exercise 11 — Exclusion Constraint

Two transactions both check that no overlapping fee interval exists and then both INSERT. Why is a pre-check SELECT insufficient?

**Answer:** Both can observe no conflict before writing. Exclusion constraints are checked by the database on write and protect the invariant under concurrency.

### Exercise 12 — Extension

Why does the exclusion constraint example use `btree_gist`?

**Answer:** To support the equality operator on `customer_id` alongside range overlap in GiST. The extension must be installed in the target database.

### Exercise 13 — Bitemporal

What two questions do valid time and recorded time answer?

**Answer:** Valid time answers when the business fact is effective; recorded time answers during which interval the system recorded that version.

### Exercise 14 — Retroactive Correction

On July 5 the system learns the new fee was actually effective from June 15. Is updating `updated_at` enough?

**Answer:** No. You must update the valid-time interval and, if you need to know what the system believed before July 5, store recorded-time history.

### Exercise 15 — Audit Trigger

If an UPDATE is ROLLED BACK, does the audit row inserted by a trigger in the same transaction remain?

**Answer:** No. The audit row in the same transaction also rolls back. Logging failed attempts requires a logging mechanism outside that transaction.

### Exercise 16 — Soft Delete

Does setting `deleted_at` to a non-NULL value remove data from the database?

**Answer:** No. This is a soft delete; the row still exists and can be read if permissions/queries allow it.

### Exercise 17 — Duplicate Events

A device resends the same event ID twice. What protections are needed?

**Answer:** Use a unique key on source and event ID, handle idempotency, and detect cases where the same ID has a different payload.

### Exercise 18 — Retention

Before dropping an old partition, what must be checked?

**Answer:** Retention policy, legal holds, reporting/recovery needs, backups/replicas, data copies, and purge approval.

## 21. Data Lifecycle Design Checklist

1. Does every timestamp have a clear name and meaning?
2. Are event time, recorded time, and valid time separated?
3. Are `created_at`/`updated_at` mistakenly used as effective time?
4. Do `date`/`timestamp`/`timestamptz` data types match business semantics?
5. Are source timezone and display timezone defined?
6. What boundary convention do validity intervals use? Is `[from, to)` applied consistently?
7. Does NULL in the upper bound have a clear meaning?
8. Is lifecycle status separated from temporal validity?
9. Are state transition rules controlled?
10. Is historical value retention required?
11. Are queries needed across both valid time and recorded time?
12. Do constraints prevent overlapping validity intervals?
13. Do old/new version changes execute in the same transaction?
14. Does auditing capture actor, operation, old/new values, and recorded time?
15. Does auditing avoid duplicating sensitive data?
16. Are late, duplicate, and out-of-order events handled?
17. Are idempotency keys or unique event identities in place?
18. Do soft delete, archiving, retention, and purge have distinct workflows?
19. Do indexes support time-based queries and data scale?
20. Are backups, replicas, caches, and legal holds checked before purge?
21. Are source/server clocks synchronized and monitored?
22. Are boundary timestamps, timezones, and concurrent transactions tested?

## 22. Core Takeaways

**When the system records data is not necessarily when the data takes effect in business operations.** `created_at` and `updated_at` describe the record lifecycle; `occurred_at` describes the source event; `valid_from`/`valid_to` describe validity time. When you need to know what the system believed at any given time, add recorded-time history or a bitemporal model.

In PostgreSQL, prefer:

- Using `timestamptz` for instants and `date` for true calendar dates.
- Defining consistent validity intervals, typically `[from, to)`.
- Using constraints to enforce non-overlapping intervals.
- Closing the old version and creating the new version in the same transaction.
- Storing audit/version history when past states must be explained or queried.
- Distinguishing workflow states from business validity.
- Handling late/duplicate events with event identity and idempotency.
- Explicitly defining soft delete, archiving, retention, and purge.
- Monitoring timezones, clock skew, and timestamp precision.

Data lifecycle management is about designing **the right data at the right time, explainable in hindsight**. When creation, update, recording, and validity times are clearly modeled, a system can serve active operations while preserving reliable history for auditing, reporting, and decision-making.
