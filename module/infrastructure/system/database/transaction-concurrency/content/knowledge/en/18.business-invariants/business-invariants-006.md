# Uniqueness by Business Rules and Handling Duplicate Requests

In a transactional system, two distinct problems are often lumped together as “duplicate data” yet must be solved with different mechanisms:

- **Uniqueness by business rules** ensures two entities cannot both claim an identifier or slot that business logic requires to be unique. For example: a login email belongs to only one account within a tenant, an invoice code is not issued to two invoices, or a person has only one active registration for an event.
- **Duplicate requests** occur when the same business command is submitted multiple times. For example: a user clicks the pay button twice, a client retries after a timeout, a gateway redelivers a webhook, or a message broker delivers a message more than once.

A UNIQUE constraint can prevent two rows from claiming the same business key. However, it does not automatically guarantee that a payment request executes exactly once, nor does it automatically return the result of the prior execution. Conversely, an idempotency key identifies a redelivered request, but it does not replace data-level uniqueness constraints.

A proper design clearly defines what must be unique, within what scope, and under what normalization rules; then it enforces that condition right at the point of data write. For requests that may be retried, the system needs an idempotency key and an atomic result-storage flow so retries do not produce additional side effects.

## 1. Identify Exactly What Must Be Unique

### 1.1. A Primary Key Is Not Synonymous with a Business Key

A primary key is usually the technical identifier of a row:

~~~sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL
);
~~~

`id` identifies a row. It does not prevent two rows from sharing the same email:

~~~sql
INSERT INTO customer (id, email)
VALUES (1, 'linh@example.com');

INSERT INTO customer (id, email)
VALUES (2, 'linh@example.com');
~~~

If emails must be unique, express that rule with UNIQUE:

~~~sql
ALTER TABLE customer
ADD CONSTRAINT uq_customer_email UNIQUE (email);
~~~

Primary keys and business keys serve different roles:

- A primary key is typically stable, compact, and convenient for referential relationships.
- A business key expresses a rule that users or business processes care about.
- A row can have one primary key and multiple unique constraints across different business attributes.

Do not assume a primary key automatically solves every anti-duplication requirement.

### 1.2. Define the Uniqueness Scope

A value may be unique within one scope while allowed to repeat across another scope.

For example, a username only needs to be unique within each organization:

~~~sql
CREATE TABLE organization_user (
    id BIGINT PRIMARY KEY,
    organization_id BIGINT NOT NULL,
    username VARCHAR(100) NOT NULL,
    CONSTRAINT uq_org_username
        UNIQUE (organization_id, username)
);
~~~

The pair `(organization_id, username)` is the business key. Two different organizations can both have a username `admin`, yet a single organization cannot have two `admin` accounts under this rule.

Some common scopes:

- System-wide: global invoice code.
- Per tenant: customer code unique within each organization.
- Per account: a user has at most one default shipping address.
- Per event: a person has at most one registration for an event.
- Per status: only one active record for a given entity.
- Per time range: a room cannot have two overlapping bookings.

If you place UNIQUE solely on `username` in the example above, the system will reject `admin` in the second organization even though business rules allow it. If you place UNIQUE solely on `organization_id`, each organization can only have one user. Include all components of the business key in the constraint.

### 1.3. A Uniqueness Rule Can Span Multiple Attributes

A business requirement may be described by a combination:

- Product code + warehouse.
- Tenant + document code.
- Event + participant.
- Document type + fiscal year + sequence number.
- Account + notification type + send date.

Example:

~~~sql
CREATE TABLE event_registration (
    id BIGINT PRIMARY KEY,
    event_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    CONSTRAINT uq_event_customer
        UNIQUE (event_id, customer_id)
);
~~~

The constraint ensures a customer has at most one registration row for an event. If re-registration after cancellation is allowed, the business key must be redefined by status or history, as shown in the partial unique index section below.

### 1.4. Distinguish “Duplicate Value” from “Duplicate Meaning”

Two strings with identical characters are not necessarily the same business identifier. Conversely, two visually different strings may be considered identical by business rules.

Examples:

- Emails may be compared case-insensitively per product policy.
- Phone numbers may be entered with spaces, dashes, or different country codes yet normalize to the same number.
- Product SKUs may be case-insensitive.
- Personal names or addresses are usually not reliable unique keys.

Do not pick a comparison rule merely because it is technically convenient. Define normalization and comparison rules per the business contract before creating a UNIQUE constraint.

## 2. Why Checking Before INSERT Is Unsafe

### 2.1. The Check-Then-Act Pattern

A common implementation is:

~~~sql
SELECT id
FROM customer
WHERE email = 'linh@example.com';

-- If not found, insert new row
INSERT INTO customer (id, email)
VALUES (101, 'linh@example.com');
~~~

This approach has a race condition when multiple transactions run concurrently.

Suppose T1 and T2 both execute:

~~~text
T1: SELECT email -> no row
T2: SELECT email -> no row
T1: INSERT email
T2: INSERT email
T1: COMMIT
T2: COMMIT
~~~

Without a UNIQUE constraint, both can succeed and create duplicate data. With UNIQUE, only one transaction can confirm the value; the other receives an error or must wait for the first transaction to finish before learning the outcome.

Therefore, a SELECT before writing only serves UX or optimizing the common path. It is not the final line of defense for uniqueness.

### 2.2. The Gap Between Check and Write

The problem lies in having two separate operations:

1. Read current state.
2. Decide to write based on that state.

Another transaction can modify data between the two steps. This is a check-then-act race, occurring when checking stock, checking existence, checking whether a coupon was used, or checking whether a code was issued.

`REPEATABLE READ` isolation does not automatically make this pattern safe across all DBMSs. A stable snapshot can keep two transactions from seeing each other's newly inserted rows. To enforce uniqueness, use a unique constraint or an explicitly designed serialization mechanism.

### 2.3. The UNIQUE Constraint Is the Decision Point

Basic approach:

~~~sql
INSERT INTO customer (id, email)
VALUES (101, 'linh@example.com');
~~~

The database checks UNIQUE automatically during the write. If another transaction is creating the same key and has not yet committed, the engine must coordinate to determine whether that transaction ultimately commits or rolls back.

- If the earlier transaction COMMITs, the later operation cannot create a duplicate record.
- If the earlier transaction ROLLBACKs, the later operation can proceed and create the record.
- If the row already existed previously, the write is rejected by the constraint.

This mechanism works right where data is written, even when multiple services, batch jobs, or applications connect to the database simultaneously.

## 3. Normalize Business Keys Before Applying UNIQUE

### 3.1. Email

If application policy treats email addresses as case-insensitive, these two values represent the same identifier:

~~~text
Linh@example.com
linh@example.com
~~~

One implementation is storing the normalized email in a dedicated column:

~~~sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    email_normalized VARCHAR(255) NOT NULL,
    CONSTRAINT uq_customer_email_normalized
        UNIQUE (email_normalized)
);
~~~

The application normalizes before writing—for example, trimming leading/trailing whitespace and applying a consistent case-folding rule. Normalization must be consistent across all writers, including APIs, batch jobs, imports, and admin tools.

Another option is an expression index:

~~~sql
CREATE UNIQUE INDEX uq_customer_lower_email
ON customer (LOWER(email));
~~~

Expression index syntax and behavior depend on the DBMS. PostgreSQL supports unique expression indexes; some DBMSs use computed/generated columns or function-based indexes.

Note: case-insensitive email rules must follow product policy and email handling standards. Avoid blindly lowercasing every email component if your system must preserve local-part semantics.

### 3.2. Phone Numbers

Do not use raw user-entered strings as unique keys when formatting varies:

~~~text
+84 912 345 678
0912-345-678
(0912) 345 678
~~~

You can store a canonical international format after resolving the country and conversion rules:

~~~sql
CREATE TABLE customer_contact (
    id BIGINT PRIMARY KEY,
    phone_display VARCHAR(40) NOT NULL,
    phone_e164 VARCHAR(20) NOT NULL,
    CONSTRAINT uq_customer_phone_e164 UNIQUE (phone_e164)
);
~~~

Do not merely strip non-digit characters and assume the result is unique. Country codes, domestic formats, and extensions must be handled by explicit rules.

### 3.3. Case-Insensitive or Accent-Insensitive Codes

If product codes are case-insensitive, choose one of the following:

- Store a canonical normalized form and put UNIQUE on the normalized column.
- Use an appropriate collation.
- Use an expression index on a normalization function.
- Use a specialized data type or operator class if supported by the DBMS.

If accent stripping is also applied, explicitly specify the Unicode normalization form, diacritic mapping table, and normalization version. `LOWER` alone does not handle every Unicode or diacritic case.

### 3.4. Normalization Must Remain Stable Over Time

If the normalization algorithm changes, stored keys and new keys may no longer follow the same rule. For instance, a newer Unicode library version may handle certain characters differently from an older version.

When changing normalization rules:

1. Identify datasets that could collide under the new rule.
2. Generate a conflict report before applying the constraint.
3. Decide how to merge or rename colliding keys.
4. Backfill the normalized column.
5. Create or validate the UNIQUE constraint.
6. Switch all writers to the new rule.
7. Remove the old write path once confirmed unused.

Never change a normalization function and immediately create a UNIQUE index on large datasets without checking which values will collide.

## 4. Uniqueness by Status and Data Lifecycle

### 4.1. Only One Active Record

Suppose a customer can have many historical registration records, yet may only have one `ACTIVE` registration per event.

Placing `UNIQUE(event_id, customer_id)` across the entire table would block a user from re-registering after cancelling. The real rule is uniqueness within the active subset.

PostgreSQL can use a partial unique index:

~~~sql
CREATE UNIQUE INDEX uq_active_event_customer
ON event_registration (event_id, customer_id)
WHERE status = 'ACTIVE';
~~~

SQL Server has filtered unique indexes:

~~~sql
CREATE UNIQUE INDEX uq_active_event_customer
ON event_registration (event_id, customer_id)
WHERE status = 'ACTIVE';
~~~

Syntax and supported predicates vary by product. If the DBMS lacks partial/filtered unique indexes, use a generated column, a conditional key column, or a separate table model.

### 4.2. Using a Generated Column Without Partial Indexes

A portable model creates a key column that holds a value only when the row is active:

~~~text
active_event_id =
    event_id if status = ACTIVE
    NULL for other statuses
~~~

Then create UNIQUE on `(active_event_id, customer_id)`, while verifying the DBMS's NULL semantics. Some engines allow multiple NULLs in a UNIQUE constraint; others have different rules or syntax.

Illustrative example for engines supporting generated columns:

~~~sql
-- Exact syntax must be adapted to the DBMS
active_event_id GENERATED ALWAYS AS (
    CASE WHEN status = 'ACTIVE' THEN event_id ELSE NULL END
)
~~~

If the engine does not allow multiple NULL rows in UNIQUE as needed, use a different design such as a separate `current_registration` table or a filtered index.

### 4.3. Soft Deletes and Unique Keys

A table using `deleted_at` retains soft-deleted rows:

~~~sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    email_normalized VARCHAR(255) NOT NULL,
    deleted_at TIMESTAMP NULL
);
~~~

Business rules might require email uniqueness only among non-deleted accounts. A partial unique index in PostgreSQL:

~~~sql
CREATE UNIQUE INDEX uq_active_account_email
ON account (email_normalized)
WHERE deleted_at IS NULL;
~~~

When an account is soft-deleted, it leaves the index. A new account can reuse that email under this rule.

However, if the system must preserve email ownership permanently so others cannot reclaim an old identity, the predicate must differ. Constraints reflect business policy; there is no single default suitable for all products.

### 4.4. Uniqueness Over Time

A rule like “a person may have only one active contract at a time” is not simply `UNIQUE(person_id)` because the person can have multiple contracts across different periods.

You must represent validity intervals and forbid overlapping intervals. PostgreSQL supports exclusion constraints with range types in suitable cases:

~~~sql
-- Conceptual example with time ranges
EXCLUDE USING gist (
    person_id WITH =,
    validity_period WITH &&
)
~~~

The `&&` operator represents overlapping intervals. You need the proper extension/operator class for the data types and key types; full syntax depends on the concrete schema.

In other DBMSs, you may need `SERIALIZABLE` transactions, a guard row, a bucketed schedule table, or a transactional procedure designed to serialize interval grants.

## 5. NULL and UNIQUE Semantics

A common source of bugs is how a DBMS treats NULL in UNIQUE constraints.

In SQL, NULL represents an unknown or inapplicable value; it is not like a regular value. Consequently, engines may allow multiple NULL rows in a UNIQUE column or enforce different rules.

Example:

~~~sql
CREATE TABLE employee (
    id BIGINT PRIMARY KEY,
    national_id VARCHAR(30) UNIQUE
);
~~~

If `national_id` allows NULL, how many NULL rows are permitted depends on the DBMS. Do not assume all engines behave identically.

Design guidelines:

- If the attribute is mandatory and unique, declare NOT NULL together with UNIQUE.
- If NULL means “not yet provided” and duplicates are permitted, verify DBMS semantics.
- If uniqueness applies only to non-NULL values, use a partial/filtered unique index where supported.
- If NULL carries a distinct business state, consider representing that state in a dedicated column instead of relying on implicit NULL behavior.

Also check how your ORM and driver send NULL, defaults, and empty strings. An empty string is not necessarily equivalent to NULL; Oracle has specific rules treating empty strings as NULL in certain character types.

## 6. Set-Wide Uniqueness and Cross-Row Rules

### 6.1. A Single Row Can Only Enforce Part of a Rule

A CHECK constraint generally inspects values within the row being inserted or updated. It is not a general tool for enforcing uniqueness across multiple rows.

For example, “each customer may have at most one unpaid invoice” is a cross-row rule. A CHECK on each invoice cannot safely count other rows on its own.

You can use a partial unique index:

~~~sql
CREATE UNIQUE INDEX uq_one_unpaid_invoice_per_customer
ON invoice (customer_id)
WHERE status = 'UNPAID';
~~~

Where supported by the DBMS, this expresses the rule directly: within the set of `UNPAID` invoices, each `customer_id` appears at most once.

### 6.2. Using a Guard Row When Constraints Cannot Express the Rule Directly

Some cross-row rules cannot be expressed with UNIQUE or exclusion constraints. You can create a row representing the scope to protect.

For instance, each warehouse has a coordination row:

~~~sql
CREATE TABLE warehouse_guard (
    warehouse_id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL
);
~~~

Every transaction changing stock allocation in that warehouse must lock or update the guard row before checking and writing related rows:

~~~sql
BEGIN;

SELECT warehouse_id
FROM warehouse_guard
WHERE warehouse_id = 10
FOR UPDATE;

-- Check and write related inventory rows.

COMMIT;
~~~

The guard row creates a clear serialization point. All writers must follow the same protocol; if any write path bypasses the guard, the invariant can still be violated.

The downside is that operations within the same scope serialize on one row. If one warehouse has very high traffic, its guard row can become a hot row.

### 6.3. Using SERIALIZABLE When Rules Depend on Predicates

Another option is running the check and write inside a `SERIALIZABLE` transaction. The engine can use range locks or dependency tracking to block non-serializable schedules.

Example:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM reservation
WHERE room_id = 10
  AND start_time < :end_time
  AND end_time > :start_time;

-- If no overlapping booking exists, INSERT.

COMMIT;
~~~

Two transactions checking the same predicate and then inserting can cause one transaction to fail with a serialization error or block, depending on the DBMS. The application must retry the entire transaction upon receiving a recoverable error.

SERIALIZABLE does not replace simple rules expressible with UNIQUE. For straightforward unique keys, constraints are easier to reason about and less dependent on application retry logic.

## 7. Handling UNIQUE Violations in the Application

### 7.1. Distinguish Duplicate Errors from Other Database Errors

An INSERT can fail for many reasons:

- UNIQUE violation.
- PRIMARY KEY violation.
- FOREIGN KEY violation.
- CHECK or NOT NULL violation.
- Deadlock.
- Lock timeout.
- Connection loss.
- Syntax error or resource exhaustion.

Never catch all exceptions and return “already exists.” Classify by SQLSTATE/vendor error code and constraint name if provided by the driver.

Common error codes:

| DBMS | Common Error Code for UNIQUE |
|---|---|
| PostgreSQL | SQLSTATE 23505 |
| MySQL | Error 1062 |
| SQL Server | Error 2601 or 2627 |
| Oracle | ORA-00001 |

Error codes may be wrapped inside framework exceptions. Inspect the exception cause chain and constraint metadata to identify the exact violation type.

### 7.2. Do Not Rely on Plain-Text Error Messages

Error message text can change across versions, locales, or drivers. Do not search for `"Duplicate entry"` inside a message string to drive business logic when structured error codes are available.

Constraint names are also helpful. For example, `uq_customer_email` can map to “email is already in use,” whereas `uq_org_username` maps to “username already exists in this organization.”

Never expose sensitive values or details of existing records in error responses returned to clients.

### 7.3. Transaction State After an Error

After a constraint error, transaction state depends on the DBMS:

- PostgreSQL marks the current transaction as aborted after a statement error; you must roll back or roll back to a savepoint before running another statement.
- SQL Server may leave the transaction uncommittable depending on the error and `XACT_ABORT` setting; inspect `XACT_STATE`.
- MySQL InnoDB typically rolls back the violating statement while the transaction remains active; you still must handle according to the specific error and state.
- Oracle typically rolls back the failing statement, allowing the transaction to continue if handled properly.

Do not assume uniform behavior across all engines. A framework transaction manager may also mark the transaction rollback-only even if the DBMS allows continuing.

## 8. Upsert and Handling Existing Keys

### 8.1. What Is UPSERT?

UPSERT combines inserting a new row with handling an already existing unique key. It is useful when business logic allows “create if absent” or “update existing record.”

PostgreSQL:

~~~sql
INSERT INTO customer (id, email_normalized, display_name)
VALUES (101, 'linh@example.com', 'Linh')
ON CONFLICT (email_normalized)
DO UPDATE
SET display_name = EXCLUDED.display_name;
~~~

MySQL:

~~~sql
INSERT INTO customer (id, email_normalized, display_name)
VALUES (101, 'linh@example.com', 'Linh')
ON DUPLICATE KEY UPDATE
    display_name = VALUES(display_name);
~~~

MySQL syntax differs across versions; use the syntax supported by the version you are running.

SQL Server commonly uses separate INSERT/UPDATE statements in a transaction or a suitably locked pattern; `MERGE` has concurrency caveats and should not be assumed to automatically protect every case.

### 8.2. Choosing the Right Conflict Target

If a table has multiple UNIQUE constraints, specify which conflict should trigger the UPSERT branch.

For example, `customer` has unique `email` and unique `external_id`. An INSERT might conflict on either key. Do not assume any conflict automatically means the same customer.

PostgreSQL lets you specify the conflict target explicitly, such as `ON CONFLICT (email_normalized)`. A conflict on a different UNIQUE constraint not matching the target will still raise an error.

MySQL `ON DUPLICATE KEY UPDATE` reacts to any unique index/primary key conflict; with multiple unique indexes, take special care not to accidentally update the wrong row via a different key than intended.

### 8.3. UPSERT Does Not Mean Full Idempotency

An UPSERT prevents creating two rows with the same key, yet it can still execute the UPDATE portion multiple times.

For example, if every retry runs:

~~~sql
UPDATE account
SET balance = balance - 100
WHERE id = 10;
~~~

wrapping that logic in an UPSERT syntax does not make the deduction idempotent. A request sent twice can still deduct funds twice.

UPSERT resolves key-creation conflicts on unique keys. Idempotency requires identifying the same business request and ensuring its effect applies only once.

### 8.4. Avoid REPLACE Unless You Want Delete-Then-Insert

Some DBMSs offer `REPLACE` syntax or similar behavior. In MySQL, `REPLACE` may delete the existing row and insert a new row upon a unique key conflict.

This can cause side effects:

- Changing keys or columns not supplied in the statement.
- Firing DELETE/INSERT triggers.
- Triggering foreign key rules and cascades.
- Altering audit/history trails.
- Generating a new auto-increment value.
- Losing existing column data omitted from the new statement.

If business logic calls for selective updates, use an intentional UPSERT/UPDATE and specify exactly which columns change.

## 9. Duplicate Requests and Idempotency

### 9.1. Why Can a Request Arrive Multiple Times?

In distributed systems, the client does not always know whether the server processed a request.

Example:

1. Client sends an order creation request.
2. Server creates the order and COMMITs.
3. The response is lost in transit.
4. Client times out and resends the request.
5. Server receives a new connection-level request that actually represents the same business intent.

If the server processes the second attempt as a new command, it may create two orders or charge twice.

Common sources of duplicate deliveries:

- Users clicking a button multiple times.
- Browsers/apps automatically retrying on timeout.
- API gateways retrying requests.
- Mobile clients resending after switching networks.
- Webhook providers redelivering events when no acknowledgment arrives.
- Message brokers providing at-least-once delivery.
- Workers crashing after completing side effects but before ACKing.

### 9.2. Idempotent Operations

An idempotent operation has the property that executing it multiple times with the same request identifier and payload produces no additional business state changes after the first execution.

Examples:

- Setting an order's status to `SHIPPED` can be idempotent if repeating it triggers no extra side effects.
- Adding 100 to a balance is not idempotent; each run increases the balance by another 100.
- Recording a webhook with a unique `event_id` can be idempotent if `event_id` is protected by UNIQUE.

Idempotency does not mean every SQL statement must return the exact same row count or metadata. It means a repeated request does not cause an additional business execution.

### 9.3. Idempotency Keys

The client sends a key identifying one business execution attempt:

~~~http
POST /payments
Idempotency-Key: 7f8b0e2a-...
Content-Type: application/json
~~~

The server stores the key along with its scope and processing result. If the same key arrives again:

- If the prior request completed with the same payload, return the stored result.
- If the prior request is still in progress, wait, return an in-progress status, or offer polling per the API contract.
- If the key matches but the payload differs, reject the request because the client reused a key for a different intent.

The idempotency key should be generated by the client or orchestration layer and must stay stable across retries of the same operation.

### 9.4. Scope of an Idempotency Key

Do not put UNIQUE on a bare key alone if keys are only unique per customer or per endpoint.

A table can store:

~~~sql
CREATE TABLE idempotency_record (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    operation VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    status VARCHAR(30) NOT NULL,
    response_code INT,
    response_body TEXT,
    created_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    CONSTRAINT uq_idempotency_scope
        UNIQUE (tenant_id, operation, idempotency_key)
);
~~~

The unique key spans tenant, operation, and `idempotency_key`. As a result:

- Two different tenants can use the same key string.
- Two different operations maintain separate namespaces.
- A client cannot accidentally reuse the same key for two executions within the same scope.

The exact scope depends on the API contract. If keys are defined as globally unique, the schema must reflect that.

### 9.5. Request Hash to Detect Key Reuse with Different Content

Upon receiving a request, the server computes a hash from the normalized payload and all fields affecting business behavior.

For instance, the same key is sent initially with:

~~~json
{
  "account_id": 10,
  "amount": 100
}
~~~

Then later sent with:

~~~json
{
  "account_id": 10,
  "amount": 500
}
~~~

If the server only checks the key without comparing payloads, the second request could erroneously receive the first request's result or alter execution semantics.

Storing `request_hash` detects same-key different-content reuse. Normalize payloads before hashing so insignificant differences in JSON property ordering or whitespace formatting do not unexpectedly alter the hash.

Hashing does not replace authorization checks. When replaying a response, the server must still authenticate the caller and verify tenant scope under current policies.

## 10. Storing Idempotency Records Atomically

### 10.1. Simple Single-Transaction Pattern

For business operations that complete within a single database transaction:

1. Attempt to INSERT the idempotency record with a unique key.
2. If the INSERT succeeds, this transaction owns processing for that key.
3. Execute the business mutations.
4. Store the response or result.
5. COMMIT both the business mutations and the idempotency record together.

Diagram:

~~~text
BEGIN
  |
  v
INSERT idempotency key (UNIQUE)
  |
  +-- key already exists --> read existing status/result
  |
  +-- new key -------------> execute business logic
                               |
                               v
                          save result
                               |
                               v
                             COMMIT
~~~

If the transaction rolls back, both the business changes and the uncommitted idempotency record roll back. A retry can then attempt to claim the key and re-process.

If the transaction commits successfully yet the response is lost, a retry finds the completed record and returns the saved result.

### 10.2. Two Concurrent Requests with the Same Key

Suppose two requests R1 and R2 arrive simultaneously with the same idempotency key:

- R1 INSERTs the record first.
- R2 attempts to INSERT the same unique key and must wait for R1's transaction outcome or receive a conflict once R1 commits.
- If R1 commits, R2 reads the saved record and replays the result.
- If R1 rolls back, R2 can claim the key and execute the business logic.

The unique constraint arbitrates between concurrent requests. Running a SELECT to check whether the key exists before INSERT suffers the exact same race condition as checking emails.

### 10.3. Why You Should Not Commit a PROCESSING Record Too Early Without Recovery

For short transactions, keep the idempotency record and business results in the same transaction. Duplicate requests generally wait until the first transaction finishes before reading the result.

For long-running work or external service calls, the system may need to commit a `PROCESSING` state before executing. In that case, you must also design:

- A worker lease or expiration timestamp.
- An owner/attempt token so only the valid worker can finalize.
- Detection of abandoned jobs.
- Retry or takeover procedures after lease expiration.
- Explicit `FAILED`/`RETRYABLE` states.
- Protection for external side effects outside the database.

If a worker crashes after marking `PROCESSING`, the key can stay stuck forever without a lease/recovery mechanism. If another worker retries while the original worker is still running, side effects can execute twice.

### 10.4. Storing Responses for Replay

An idempotency record can store:

- HTTP status code.
- Response body or resource ID.
- Required headers such as `Location` or `ETag`.
- Completion timestamp.
- Request hash.
- Business error code if the contract specifies error replay.

When a request repeats, return a result equivalent to the first execution. You do not necessarily need to store every technical header like `Date` or trace IDs; define which response parts constitute the business result to replay.

If data is sensitive, stored responses must be encrypted/protected, access-controlled, and governed by a retention policy.

## 11. Idempotency for Payments and External Side Effects

### 11.1. You Cannot Roll Back an External System

A database transaction cannot roll back a payment already accepted by a payment gateway. If the server calls the gateway and crashes before saving the result, a retry might submit the payment again.

Pass the idempotency key downstream to the provider if supported, using the same key for the same payment intent. Also store internal transaction state and correlation IDs for reconciliation.

Never generate a fresh key on every retry. A new key can cause the provider to treat it as a brand-new payment.

### 11.2. Transactional Outbox

A common pattern writes business changes and events to emit into an outbox table in the same transaction:

~~~sql
BEGIN;

INSERT INTO payment (...);

INSERT INTO outbox_event (
    event_id,
    aggregate_id,
    event_type,
    payload,
    created_at
)
VALUES (...);

COMMIT;
~~~

A worker reads the outbox and publishes events to a message broker. If the worker publishes the event successfully yet crashes before marking it sent, the event may be sent again. Consumers still need deduplication by `event_id` or idempotent handling.

The outbox guarantees the event is persisted atomically with database changes. It does not automatically turn message delivery into exactly-once across all downstream systems.

### 11.3. Consumer Inbox/Deduplication

A consumer can track processed events:

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(200) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    CONSTRAINT uq_processed_message
        UNIQUE (consumer_name, message_id)
);
~~~

Within the same transaction:

1. INSERT `message_id` into `processed_message`.
2. If insert succeeds, apply business mutations.
3. COMMIT.
4. If the key already exists, skip side effects and ACK the message.

The dedup table and business mutations must commit together. Marking the message processed first and crashing before updating business data causes the message to be skipped even though the business effect never occurred.

## 12. Handling Multiple Webhook Deliveries

Webhook providers commonly redeliver events upon server timeouts, network errors, or non-success responses.

A handling pattern:

~~~sql
CREATE TABLE webhook_event (
    provider VARCHAR(50) NOT NULL,
    event_id VARCHAR(200) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    status VARCHAR(30) NOT NULL,
    received_at TIMESTAMP NOT NULL,
    processed_at TIMESTAMP,
    CONSTRAINT uq_provider_event
        UNIQUE (provider, event_id)
);
~~~

Upon receiving a webhook:

1. Verify signature and sender authenticity.
2. Extract the provider name and stable `event_id`.
3. INSERT the event into the table with `UNIQUE(provider, event_id)`.
4. If new, process the event in a transaction or enqueue it per design.
5. If already present, check status and do not repeat side effects.
6. Return a response conforming to the provider's contract.

Do not hash the entire payload as the unique identifier if the provider supplies an event ID. Two distinct events may happen to share identical payloads while representing separate business events. Conversely, the same event may be redelivered with differing transport metadata.

## 13. Retention Period for Idempotency Keys

Idempotency records do not necessarily have to be kept forever, yet retention must match the actual retry window.

Consider:

- How long can clients retry?
- How long do API gateways or webhook providers retry?
- How long after initial send can messages be replayed?
- Does a payment operation require long-term lookup/auditing?
- After deleting a record, could the same key be reused and cause new side effects?

Purging records too early risks treating an old retried request arriving past retention as a brand-new request. For financial or document workflows, keep records longer or retain a compact tombstone after detailed response payloads expire.

Document key retention periods in the API specification. Clients should never assume a key is protected forever if the server only retains it for a bounded window.

## 14. Distinguishing Types of “Duplicates” and Their Remedies

| Situation | Example | Primary Mechanism |
|---|---|---|
| Duplicate business key | Two accounts with same normalized email | UNIQUE constraint/index |
| Duplicate within tenant scope | Two identical customer codes in same organization | Composite UNIQUE |
| Duplicate by status | Two UNPAID invoices for same customer | Partial/filtered unique or equivalent model |
| Duplicate over time interval | Two overlapping room bookings | Exclusion constraint, SERIALIZABLE, or guard row |
| Retried request | Client retries order creation after timeout | Idempotency key + stored result |
| Redelivered webhook | Provider sends same event multiple times | `UNIQUE(provider, event_id)` + atomic processing |
| Message broker redelivery | Consumer receives message again | Inbox/dedup key + transaction |
| User submits two distinct intents | Two genuinely separate purchases | Two distinct request IDs/keys; apply normal business rules |

Two requests with identical payloads do not necessarily represent the same intent. A user might genuinely buy two identical items at two different times. Therefore, never use a payload hash as a global idempotency key to automatically drop all requests with identical bodies.

## 15. API Design for Uniqueness Conflicts

### 15.1. Status Codes and Error Payloads

When a client attempts to create a resource with an existing business key, the API can return a conflict error per contract, such as HTTP 409 Conflict:

~~~json
{
  "code": "CUSTOMER_EMAIL_ALREADY_EXISTS",
  "message": "Email is already in use."
}
~~~

If the error is an `If-Match` condition no longer holding, HTTP 412 Precondition Failed may be more appropriate. If the same idempotency key is reused with a different payload, the API can return 409 with a dedicated error code.

Never return stack traces, internal table names, or details of the existing row. The error should tell the client clearly whether to fix input, reload data, or use a new key.

### 15.2. Distinguish Business Conflicts from Retryable Errors

- UNIQUE violation is usually a data conflict requiring business-level handling.
- Deadlock can usually be retried across the full transaction.
- Serialization failure can be retried across the full transaction.
- Lock timeout requires a dedicated policy.
- Connection loss at COMMIT creates an uncertain state: the server does not know whether the client received the result. An idempotency key lets the client resend and retrieve the stored result.

Do not retry all errors identically. Retrying a UNIQUE violation with the same input usually repeats the same error; retrying a deadlock in a new transaction can succeed.

### 15.3. Return the Existing Resource or Return an Error?

Depending on the domain, when creating a resource that already exists, the API may:

- Return 409 and ask the client to handle it.
- Return the existing resource if the caller is authorized.
- Return success if the operation is defined as “ensure exists” and the current state already matches the desired outcome.
- Update the existing resource if this is an intentional UPSERT.

Do not blindly assume every duplicate returns 200 or every duplicate returns 409. The API contract should distinguish “already existed prior to this request,” “this exact request was already processed,” and “another request is currently processing the same key.”

## 16. Testing Uniqueness and Duplicate Request Handling

### 16.1. Testing UNIQUE Under Two Concurrent Transactions

A test must prove the database blocks the race condition:

1. Create a table with `UNIQUE(email_normalized)`.
2. Open two connections and two independent transactions.
3. Use a barrier so both start inserting the same normalized value simultaneously.
4. Let both operations run concurrently.
5. Verify only one row commits.
6. Verify the other transaction receives a duplicate-key error or conflict outcome per the DBMS.
7. Query the table and confirm no two rows share the business key.

Do not rely on `Thread.sleep` as the primary synchronization mechanism because execution order can vary across test runs.

### 16.2. Testing Scope

Insert two rows:

- Tenant 1 with username `admin`.
- Tenant 2 also with username `admin`.

If uniqueness is scoped per tenant, both must succeed. Then attempt to insert a second `admin` into Tenant 1 and verify it is rejected.

This test catches UNIQUE constraints placed at the wrong scope.

### 16.3. Testing Normalization

Test inputs that are equivalent under your policy:

- Different uppercase/lowercase letters.
- Leading/trailing whitespace.
- Phone numbers with spaces or dashes.
- Unicode characters in different normalization forms.
- Codes with leading zeros.

Verify values are normalized strictly per contract before writing and that UNIQUE protects the normalized column.

### 16.4. Testing Idempotency with Lost Responses

Simulate:

1. Send a request with key K.
2. Server commits the business logic and saves the response.
3. Simulate the response being lost before reaching the client.
4. Resend the same key K and payload.
5. Verify the server returns the same business result.
6. Verify only one order or one payment record exists.

Next, send the same K with a different payload and verify the API returns a conflict per contract.

### 16.5. Testing Two Concurrent Requests with the Same Key

Using two concurrent connections or requests:

- Both attempt to INSERT idempotency key K.
- Only one request claims the right to execute the business logic.
- The other reads the first request's result or in-progress status.
- No side effects execute twice.

Also test when the first request rolls back, ensuring the second request can process according to policy.

### 16.6. Testing Crashes and Recovery

For flows with a `PROCESSING` status or async workers, simulate crashes at key points:

- After creating the idempotency record.
- After calling the external service.
- After committing business state but before ACKing the message.
- After emitting an event but before marking the outbox row sent.

Verify that leases, retries, outbox, and consumer deduplication neither lose business effects nor duplicate side effects.

## 17. Observability and Operations

An anti-duplication system needs metrics to separate normal contention from design flaws or abnormal load.

Useful metrics:

| Category | Metric | Meaning |
|---|---|---|
| Business key | UNIQUE violations by constraint | Which business keys contend frequently |
| API | HTTP 409 rate by error type | Level of conflict experienced by clients |
| Idempotency | Replayed request count | How often clients/providers resend |
| Idempotency | Count of same key with mismatched payload hash | Client bug or improper key reuse |
| Processing | Overdue `PROCESSING` records | Worker crashes or lease/recovery bugs |
| Payment | Duplicate transaction/event ID reports from provider | Monitor for duplicate side effects |
| Queue | Message redelivery and dedup hit counts | Message redelivery behavior |
| Database | Lock waits/deadlocks on unique indexes or guard rows | Contention hotspots |
| Retention | Expired and purged keys count | Retry window risk |

Logs should include correlation ID, tenant, operation, a safely protected representation of the idempotency key, and the constraint name. Avoid logging full payment payloads or personal data merely to investigate duplicates.

When keys themselves contain sensitive data, avoid writing them verbatim into public logs. Log a hash or masked prefix/suffix instead.

## 18. Common Design Mistakes

**Selecting to check and only then inserting.**

Two transactions can both see no row and both insert. Use a UNIQUE constraint as the final safeguard.

**Using the primary key in place of a business key.**

Two rows with different IDs can still violate email, username, or document code rules. Put UNIQUE on the right business attributes.

**Placing UNIQUE at the wrong scope.**

If usernames are unique per tenant, `UNIQUE(username)` rejects valid data across tenants. Use a composite key matching the true scope.

**Normalizing in an API while skipping batch/import paths.**

An unnormalized write path can insert a value that another path fails to recognize as duplicate. Put normalization in a shared library/policy and protect the normalized column with UNIQUE.

**Using UPSERT to block all duplicate requests.**

UPSERT prevents or resolves row-key conflicts. It does not prevent an addition to balance or an external side effect from running twice. Use an idempotency key for a single request intent.

**Using payload hashes as global idempotency keys.**

Two identical purchases can be two distinct user intents. An idempotency key must represent a specific execution attempt with a clear scope.

**Saving the idempotency key after executing business logic.**

If the server crashes after creating an order but before saving the key, a retry can create a second order. Store the key and business mutations in the same transaction whenever possible.

**Marking a message processed before committing changes.**

If a crash occurs after marking processed but before applying business mutations, the message is silently skipped. Persist inbox/dedup records and data mutations in the same transaction.

**Automatically retrying every duplicate-key error.**

A UNIQUE error may represent a real business conflict. Blind retries will not make invalid input valid.

**Purging idempotency records too early.**

An old request retried after record deletion may execute the business logic again. Retention must cover the retry window and reconciliation requirements.

## 19. Process for Designing Uniqueness and Duplicate-Request Handling

When building a feature with a risk of duplicate data, follow these steps:

1. **Write the business rule as an explicit condition.** Which value must be unique, in what scope, under which statuses, and using what comparison rules?
2. **Identify the business key.** Choose a column or combination of columns representing that rule.
3. **Normalize data.** Define rules for case, whitespace, Unicode, country codes, collation, and NULL values.
4. **Enforce constraints/indexes in the database.** Use PRIMARY KEY, UNIQUE, composite UNIQUE, partial/filtered unique, or exclusion constraints as appropriate.
5. **Design conflict handling.** Map constraint violations to explicit API responses or business branches.
6. **Separate retried requests.** Identify which operations require idempotency keys and define their scope.
7. **Store keys and results atomically.** For external side effects, use provider idempotency, outbox, inbox, or lease/recovery workflows.
8. **Design retention.** Keep idempotency records long enough with safe cleanup rules.
9. **Test under concurrency.** Run truly parallel transactions, not only sequential tests.
10. **Monitor operations.** Track unique violations, replays, payload mismatches, stuck processing, and retries.

## 20. Guiding Questions

Before implementing, answer:

- What must be unique: a data row, a business code, a relationship, or a single request execution?
- Does uniqueness apply system-wide or per tenant/account/event?
- Do values need normalization before comparison?
- Are duplicate NULLs allowed?
- Do cancelled or soft-deleted records still occupy the business key?
- Does the rule depend on status or time intervals?
- Can it be expressed directly via UNIQUE, partial index, or exclusion constraint?
- If two transactions create the same value concurrently, how does the database arbitrate?
- What does the API return when a business key already exists?
- Which key does the client send to identify a retried request?
- How is the same idempotency key with a different payload handled?
- Do the result and idempotency record commit atomically together?
- Do external side effects use provider idempotency or an outbox?
- How long are deduplication records retained?
- Are concurrent requests, post-commit timeouts, and worker crashes covered by tests?

Uniqueness by business rules is a property of the data and must be enforced in the database via constraints or appropriate serialization mechanisms. Handling duplicate requests is a property of the execution flow and requires a stable request identifier along with result persistence so retries do not repeat side effects. Separating these two concerns allows a system both to prevent duplicate data caused by concurrency and to safely handle retries that are normal in distributed environments.
