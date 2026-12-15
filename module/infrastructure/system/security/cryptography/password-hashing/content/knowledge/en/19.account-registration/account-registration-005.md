# Handling Database Errors

Account registration is not merely receiving an email, taking a password, and executing an `INSERT` statement. The system must **hash the password properly**, persist records consistently, handle conflicts when multiple requests register concurrently, distinguish data errors from infrastructure failures, and avoid revealing whether an account exists. In particular, when a write statement times out, the application does not always know whether the transaction **was committed or not**.

The lesson **“Handling Database Errors”** belongs to the **Account Registration** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The focus is designing an account write path resilient to database errors while adhering to the module's overall goals: storing and verifying passwords with Argon2id or a suitable password KDF, using unique salts, choosing computational costs for the load, supporting hash upgrades, and protecting the login flow.

> **Principle:** If it is uncertain whether the registration record was persisted accurately and the account state is valid, the system **must not assume registration succeeded or issue a login session**. All errors must be classified accurately internally, while public responses must limit **account enumeration** and never leak sensitive information.

## 1. What Steps Make Up a Registration Attempt?

A typical registration workflow needs to:

1. Receive the request over **TLS**; bound size, validate format, and enforce request rate limits.
2. Normalize the login identifier according to a **defined product policy**; for instance, email comparison rules must remain consistent across registration, login, and DB queries.
3. Evaluate the password against policy: support sufficiently long passwords/passphrases, never silently truncate, and consider rejecting compromised passwords where an appropriate mechanism exists.
4. Generate an **encoded password hash** using a dedicated library, with a fresh random salt and benchmarked work factor.
5. Persist the account in an appropriate state (such as `PENDING_VERIFICATION`) within a **database transaction**, backed by a real DB unique constraint.
6. Record email verification work or activation steps within the same consistency boundary when needed; dispatch external tasks only after the transaction commits.
7. Return an appropriate public outcome while emitting metrics/technical events **without passwords, hashes, tokens, or unnecessary identifying data**.

```mermaid
flowchart TD
    A[POST registration over TLS] --> B[Check size, syntax, limiter]
    B --> C[Normalize login per policy]
    C --> D[Argon2id hash password with new salt]
    D --> E[Begin DB transaction]
    E --> F[INSERT PENDING account]
    F --> G[INSERT outbox event if needed]
    G --> H{COMMIT succeeded?}
    H -->|Yes| I[Return neutral acceptance response]
    H -->|No| J[Classify error and commit outcome]
    J --> K[Rollback or reconcile, never auto-issue session]
    I --> L[Worker processes event after commit]
```

**Password hashing is a one-way operation, not reversible encryption.** The database only needs to hold the **self-describing hash string** containing algorithm, parameters, salt, and digest; never store the plaintext password to “reuse if DB write fails.” With Argon2id, high-level libraries typically generate the salt and encode the PHC string. With scrypt/PBKDF2 via low-level APIs, the application must retain complete metadata and a versioned format.

### 1.1. Where Can Failures Occur?

| Step | Failure Example | Is This a Database Error? | Response Principle |
| --- | --- | --- | --- |
| Request validation | Invalid email format, oversized payload | No | Reject early; avoid running expensive KDF |
| Password hashing | Argon2id fails to allocate memory | No, but blocks the write path | Never write an account with plaintext/weak hash |
| Acquiring DB connection | Connection pool exhausted, database unavailable | Yes | Return appropriate service error; bound retries and load |
| Writing record | Duplicate identifier, constraint violation | Yes | Classify constraint; never overwrite existing account |
| Executing transaction | Deadlock or serialization failure | Yes | Rollback and consider retrying the **entire transaction** |
| Commit | Timeout or connection drop at critical moment | Yes | **Reconcile**; never assume commit failed |
| Sending verification email | Email provider fails after commit | Not directly | Do not arbitrarily rollback committed record; use separate outbox/retry |

## 2. Database Error Categories to Distinguish

Never write a blanket `except DatabaseError: return "Email already exists"`. DB errors arise from diverse causes; some are expected business conflicts, while others indicate service incidents or programming bugs.

| Error Category | Example Signal | Internal Action | Allowed to Overwrite Account? |
| --- | --- | --- | --- |
| **Unique key conflict** | PostgreSQL SQLSTATE `23505` (`unique_violation`) | Identify the **exact constraint**; respond per anti-enumeration policy | **No** |
| **Data violation** | `NOT NULL`, `CHECK`, invalid foreign key | Investigate schema/mapping mismatch or validation | No |
| **DB/connection unavailable** | Connection failure, pool timeout, network drop | Fail closed, alert operations, bounded retry | No |
| **Serialization failure** | PostgreSQL `40001` | Rollback and optionally retry the entire unit of work | No |
| **Deadlock** | PostgreSQL `40P01` | Rollback, review lock ordering, bounded retry | No |
| **Query/transaction timeout** | No response within deadline | Identify failure phase; reconcile if commit may have happened | No |
| **Storage/quota exhausted** | Cannot extend table or WAL | Shed load, alert, restore capacity | No |
| **Schema/ORM mismatch** | Password hash column too short, missing migration | Fix root cause; never downgrade algorithm to “fit the column” | No |

The SQLSTATE codes above are **PostgreSQL examples**, not universal codes across MySQL, SQLite, or every driver. When using other ORMs or libraries, map against **structured API contracts and error codes**, rather than matching English text inside error messages.

### 2.1. A Unique Error Is Not Always “Duplicate Email”

A table may hold multiple unique constraints: login identifier, idempotency request key, account ID, or outbox event key. Only when the driver identifies the **login identifier's exact constraint** should it be treated as a duplicate login. A unique violation on another key may be a data bug or a replay requiring separate reconciliation.

### 2.2. Data Errors Differ from Transient Errors

**Deterministic data errors** such as missing required fields or schema mismatches will not resolve themselves a few milliseconds later. Infinite retries only amplify DB load. **Transient errors** such as deadlocks, serialization conflicts, or brief network blips may clear on retry, yet still require retry bounds and duplicate-write prevention.

**Do not blame all 5xx errors on the user.** Registrants should not be forced to pick a new password simply because the DB briefly dropped a connection or a transaction rolled back.

## 3. Preventing Duplicate Registrations: DB Constraints Are the Final Guarantee

A common design bug:

```text
Request A: SELECT does email exist? -> no
Request B: SELECT does email exist? -> no
Request A: INSERT account           -> succeeds
Request B: INSERT account           -> also attempts insert
```

Two requests can simultaneously pass the `SELECT` check. Relying solely on a pre-check believing emails are unique can create two duplicate accounts without a constraint. If the DB has a **unique constraint**, at most one transaction can create a record with that login key.

**Design requires both layers:**

- **Application-level checks** enable early feedback and avoid wasted work, but are purely an optimization; they do not prevent races.
- **Database unique constraints** guarantee consistency at the final write point, even across multiple application instances.

On collision, the transaction fails or the insert branch creates no new row under the chosen syntax. The application **must never** replace the existing account's hash with the hash from the new request with the same email; that becomes an **account takeover** vector.

### 3.1. Login Key Normalization Requires a Clear Policy

For emails, transformations such as trimming extraneous input whitespace, domain casing, or Unicode rules must be decided consistently. **Do not blindly apply one provider's specific rules** (such as stripping dots or ignoring everything after a plus sign in the local-part) to all emails. Overly broad normalization can merge distinct addresses into one account.

Store a clearly defined **`login_key`** for lookups and unique constraints, and if needed, store the contact address used for sending emails in a separate field. Normalization policies must match across account creation, email verification, login, and recovery.

### 3.2. How to Respond When the Identifier Already Exists

For email-based registration flows, returning `409 Email already registered` to anyone typing an address creates an **account enumeration channel**. A common design returns a generic response such as:

> “If your request is eligible, we will send next instructions to the provided address.”

You may return **202 Accepted** or a neutral confirmation screen after basic syntax checks, without confirming whether an account was actually created or an email sent. Internally, the system still distinguishes **new creation**, **duplicate login**, **replay**, and **DB error** for monitoring. If a product chooses a more explicit message, conduct a threat-model review and implement corresponding anti-enumeration controls.

## 4. Transactions and Rollback: Never Create a “Half-Built” Account

In many products, registration involves multiple write operations:

- Creating the account record with the encoded password hash.
- Recording the `PENDING_VERIFICATION` status.
- Creating verification data or an outbox record for asynchronous work.
- Writing any other required designed relationships/attributes.

If the first write succeeds and a later write fails without a transaction, the DB may contain a **broken partial account**: claiming the email while lacking the verification step, status, or required attributes.

### 4.1. What Does a Transaction Guarantee?

A **transaction** lets related DB operations commit together or rollback together within the guarantees of the database engine and deployment setup. Example:

```sql
BEGIN;

INSERT INTO accounts (
    account_id, login_key, contact_email, password_hash,
    registration_id, status
) VALUES (
    :account_id, :login_key, :contact_email, :encoded_hash,
    :registration_id, 'PENDING_VERIFICATION'
);

INSERT INTO registration_outbox (
    event_id, account_id, event_type
) VALUES (
    :event_id, :account_id, 'registration.created'
);

COMMIT;
```

This is **SQL pseudocode** using named parameters to explain the flow; actual placeholder syntax and binding depend on the driver. Never concatenate SQL strings from emails or passwords.

If the outbox `INSERT` fails before commit, the entire transaction must rollback; never leave an account unable to verify simply because its event was lost. Only after the transaction commits does the **outbox worker** send the email through its separate workflow.

### 4.2. DB Transactions Do Not Span External Email Services

A database `COMMIT` does not automatically “commit” an HTTP call to an email provider. Sending email **before commit** risks sending recipients a verification link for an account that does not exist. Committing first and then sending email directly risks process death in between, leaving an account created without any email sent.

**Transactional outbox** is one solution: write **account + outbox event** in the same transaction; after commit, a worker reads the event, generates/sends verification content as designed, and marks it processed. The worker must tolerate **duplicate processing**, so token/email issuance requires idempotency strategies and retry management.

An outbox **does not guarantee exactly-once email delivery** in all circumstances. Verification tokens are short-lived secrets: do not place them into unprotected logs or event payloads; if sensitive data must be stored, restrict access, retention, and apply appropriate protection. There is no reason to put **passwords or encoded password hashes** into email content or events.

### 4.3. Hash Before or Inside the Transaction?

Computing Argon2id can consume substantial RAM and time. For many registration flows, it is best to **validate the request/limiter first**, then generate the hash **before starting a short write transaction** so DB locks are not held while the KDF runs.

However, hashing early incurs CPU/RAM work even for requests that later hit a unique conflict. Benchmark, bound concurrent hashing operations, and consider cheap pre-checks. **Never weaken hash strength under load** or fall back to plain SHA-256 when Argon2id runs out of RAM.

## 5. Illustrative Storage Schema

The example below uses PostgreSQL to illustrate constraints. This is a **minimal educational schema**, omitting full user management, email verification tables, retention policies, and production auditing.

```sql
CREATE TABLE accounts (
    account_id       UUID PRIMARY KEY,
    login_key        TEXT NOT NULL,
    contact_email    TEXT NOT NULL,
    password_hash    TEXT NOT NULL,
    registration_id  UUID NOT NULL,
    status           TEXT NOT NULL
                     CHECK (status IN ('PENDING_VERIFICATION', 'ACTIVE')),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT accounts_login_key_uq UNIQUE (login_key),
    CONSTRAINT accounts_registration_id_uq UNIQUE (registration_id)
);

CREATE TABLE registration_outbox (
    event_id      UUID PRIMARY KEY,
    account_id    UUID NOT NULL REFERENCES accounts (account_id),
    event_type    TEXT NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processed_at  TIMESTAMPTZ
);
```

Key points to note:

1. `password_hash TEXT` must accommodate the **entire encoded hash** (e.g., Argon2id PHC), never truncating to 32 or 60 characters from an older algorithm. Actual column types and limits must still be verified in the schema/ORM.
2. `login_key` carries a unique constraint; do not rely on a pre-check `SELECT` as the final safeguard.
3. `registration_id` represents a single **registration intent** in an idempotency design, not an email verification code or session token.
4. `PENDING_VERIFICATION` must never automatically be treated as `ACTIVE` or granted a full session before completing verification/policy checks.
5. The outbox holds only a reference to the account and event type; verification token issuance requires separate controls.
6. Application DB credentials should follow **least privilege**; run schema/migrations with appropriate admin accounts/pipelines rather than granting DDL rights to the registration endpoint.

## 6. Python Practice: Classifying Errors When Writing Accounts

This example uses `argon2-cffi` for password hashing and `psycopg` (psycopg 3) for PostgreSQL. You can install the libraries in a test environment:

```bash
python -m pip install argon2-cffi "psycopg[binary]"
```

The code separates **hash generation** from the **write transaction**; all cost parameters are illustrative and must be benchmarked in a real system. The passed-in connection is assumed to be managed with explicit transaction boundaries (e.g., `autocommit=True` outside units of work and using `conn.transaction()` to open an explicit transaction). If an outer transaction already exists, savepoint/commit behavior must match the repository layer's design.

### 6.1. Hashing the Password and Preserving the Encoded Hash

```python
from argon2 import PasswordHasher
from argon2.low_level import Type


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB per hash, illustrative only
    time_cost=3,
    parallelism=1,
    salt_len=16,
)


def prepare_password_hash(password: str) -> str:
    # Do not log password, hash output, or local variables.
    # Each hash call generates a unique salt and returns an encoded PHC string.
    return hasher.hash(password)
```

Never retry a hashing failure by falling back to `MD5(password)`, `SHA256(password)`, or a weaker Argon2id configuration. If the KDF lacks resources to complete, **do not write the account** and report an availability error to operations. If failure stems from invalid input data, distinguish it from resource errors at the service layer before touching the DB.

### 6.2. Repository Returning Explicit Error States

```python
from enum import Enum, auto
from uuid import UUID, uuid4

import psycopg
from psycopg import errors


class StoreStatus(Enum):
    CREATED = auto()
    LOGIN_CONFLICT = auto()
    REPLAY_NEEDS_RECONCILIATION = auto()
    RETRYABLE_TRANSACTION = auto()
    COMMIT_OUTCOME_UNKNOWN = auto()
    STORAGE_FAILURE = auto()


def store_pending_registration(
    conn: psycopg.Connection,
    *,
    login_key: str,
    contact_email: str,
    encoded_hash: str,
    registration_id: UUID,
) -> StoreStatus:
    # Example assumes conn has an explicit, dedicated transaction boundary.
    account_id = uuid4()
    event_id = uuid4()

    try:
        with conn.transaction():
            conn.execute(
                """
                INSERT INTO accounts (
                    account_id, login_key, contact_email,
                    password_hash, registration_id, status
                ) VALUES (%s, %s, %s, %s, %s, 'PENDING_VERIFICATION')
                """,
                (account_id, login_key, contact_email,
                 encoded_hash, registration_id),
            )
            conn.execute(
                """
                INSERT INTO registration_outbox (
                    event_id, account_id, event_type
                ) VALUES (%s, %s, 'registration.created')
                """,
                (event_id, account_id),
            )
        return StoreStatus.CREATED

    except errors.UniqueViolation as exc:
        # Classify by known CONSTRAINT name, not by
        # driver-dependent messages or DB-returned text.
        constraint = getattr(exc.diag, "constraint_name", None)
        if constraint == "accounts_login_key_uq":
            return StoreStatus.LOGIN_CONFLICT
        if constraint == "accounts_registration_id_uq":
            return StoreStatus.REPLAY_NEEDS_RECONCILIATION
        return StoreStatus.STORAGE_FAILURE

    except (errors.SerializationFailure, errors.DeadlockDetected):
        # Entire transaction may be retried a bounded number of times.
        return StoreStatus.RETRYABLE_TRANSACTION

    except (psycopg.OperationalError, psycopg.InterfaceError):
        # Connection loss/timeout may occur around COMMIT.
        # Do not assert that the transaction did not commit.
        return StoreStatus.COMMIT_OUTCOME_UNKNOWN

    except psycopg.DatabaseError:
        # Other data, schema, or DB error; investigate internally.
        return StoreStatus.STORAGE_FAILURE
```

Every error branch in this example returns only a **safe status code**. They **do not log** parameterized SQL, `password`, `encoded_hash`, or full exception objects. Callers must attach a separate correlation ID for monitoring. Because this snippet only classifies errors, it is not a complete production endpoint: `login_key` normalization, `contact_email` validation, pool management, retries, idempotency, session locking, and activation policies are still required.

**Note on commit errors:** the name `COMMIT_OUTCOME_UNKNOWN` expresses **conservative** handling of connection errors. Not every `OperationalError` happens after sending COMMIT; some occur before the DB receives any statement. Yet without proof that the transaction definitely rolled back, the business layer should not guess status solely from an exception name.

### 6.3. Mapping Storage Results to the Registration Flow

```text
CREATED:
  PENDING record + outbox committed.
  Do not grant an ACTIVE session by default.
  Return neutral acceptance response.

LOGIN_CONFLICT:
  Do not alter password/hash of existing account.
  Return generic response to avoid account enumeration.

REPLAY_NEEDS_RECONCILIATION:
  Reconcile registration_id and original request; do not
  automatically treat as a new signup or immediate success.

RETRYABLE_TRANSACTION:
  May retry entire unit of work with bounds;
  do not send email or create external side effects before commit.

COMMIT_OUTCOME_UNKNOWN:
  Do not assert written / not written.
  Reconcile via idempotency key or verifiable data state;
  never blindly re-INSERT with a fresh key.

STORAGE_FAILURE:
  Grant no session; emit event code/metric and investigate.
```

## 7. When a Timeout Occurs Right at COMMIT

This scenario easily produces severe bugs:

```text
Application           Database
    |                    |
    | INSERT account     |
    |------------------->|
    | INSERT outbox      |
    |------------------->|
    | COMMIT             |
    |------------------->|
    |                    | durably written and commit succeeds
    |   X connection lost|
    |<-- no ACK ---------|
    |
    | Application does not know final outcome
```

If the application returns an error and **immediately retries with a brand-new `registration_id`**, it can collide on unique email or trigger duplicate side effects. Returning `CREATED` immediately upon connection loss is also wrong, because the transaction may not have committed.

### 7.1. What Is an Idempotency Key?

An **idempotency key** identifies **the same registration intent**, preventing a retried request from accidentally creating extra records or triggering independent side effects. In the example schema, `registration_id` carries a unique constraint to support reconciliation.

A proper design requires:

- Generating a key with sufficient randomness (such as a random UUID) **once when the user initiates the action**, keeping it unchanged when the client retries that action.
- Bounding storage lifetime, scope, and usage count per policy; never allow one key to be reused across mismatched identities or payloads.
- Never putting **plaintext passwords** into keys, logs, URLs, or long-lived request fingerprints.
- When hitting a unique violation on `registration_id`, looking up the record via controlled access and confirming it is a **replay of the exact authorized operation** before responding.
- Maintaining idempotency in the **outbox worker**, because crash retries can process the same event multiple times.

**Never** assume “unique violation on idempotency key” automatically proves the current request succeeded: it might be a malformed key, a collision from an invalid context, or a mapping bug. Reconciliation must respect security boundaries and never leak another user's account.

### 7.2. When Is Retrying Safe?

| Situation | Safe to Retry? | Condition |
| --- | --- | --- |
| Validation failure | Do not auto-retry | Sender must fix input |
| Unique login conflict | Do not retry same data as transient fault | Return policy response; never overwrite old account |
| Rolled-back serialization failure / deadlock | Yes | Retry **entire transaction**, bounded attempts with backoff/jitter |
| DB unreachable | Yes after recovery | Bound retries; avoid retry loops or load spikes while degraded |
| Timeout with unknown COMMIT outcome | **Never retry blindly** | Reconcile using idempotency key or confirm safe state first |
| Verification email send failure | Retry in worker | Bounded, idempotent, never sends password or creates new account |

Retrying simultaneously at both client and server layers can **multiply request volume** rapidly. Define clearly which layer owns retries, cap total attempts and elapsed time, and avoid three retries per layer multiplying into dozens of DB writes.

## 8. Returning User-Facing Errors Without Leaking Accounts

Users need to know what to do next, yet the system must not unnecessarily disclose credentials or whether an email exists.

| Internal Situation | Applicable Public Response | What Must Not Be Exposed |
| --- | --- | --- |
| Malformed request | `400`/`422` with non-sensitive correction guidance | Internal policies beyond what is needed |
| Account created in pending state | `202` + acceptance message | Never return password hash or token |
| Login already exists | May use the **same acceptance response** in email-based signups | Do not say “This email already has an account” if enumeration is a risk |
| Rate limited | `429` + generic retry-later notice | No details about any specific account |
| DB disconnected or widespread overload | `503` + “Temporarily unable to process, please try again later” | Never expose hostnames, table names, queries, or stack traces |
| Unknown commit outcome | Response **must not assert creation completed**; offer safe-channel check | Never falsely announce account or blindly retry creating duplicates |
| Unexpected schema/constraint error | Service-unavailable message or generic guidance | Never emit raw exceptions, SQL, or DB data |

**Note:** Even if duplicate emails receive `202` and new accounts receive `202`, differences can still leak through **latency, emails sent, rate limits, or subtle page content**. Evaluate the entire flow, not just the JSON payload. In systems using public usernames, response policy may differ; choices must reflect the actual threat model.

### 8.1. Do Not Automatically Send “Account Exists Confirmation” Emails

A registration request for an existing email should not alter the existing account's password or status. If sending guidance to the address owner, use a workflow reviewed against spam, harassment, and abuse; the content must never include password hashes or plaintext passwords.

### 8.2. When Should a Login Session Be Issued?

**Successfully writing a pending record** does not mean the sender proved email ownership or satisfied registration policies. Never automatically grant a full session simply because `INSERT` returned OK. If a product allows login immediately after registration, explicitly define the achieved assurance level and pre-/post-verification privileges per policy.

## 9. Database and Hashing Compete for Resources

Argon2id/scrypt are designed to make offline password guessing expensive in compute and memory. During registration, the server itself pays that cost. If a client sends floods of fake registration requests, the system can both **exhaust KDF RAM/CPU** and **saturate connection pools/transaction logs**.

Critical controls:

1. **Throttle requests before hashing** using multiple appropriate signals; check size and format before doing expensive work.
2. **Bound concurrent hashes** per instance and per service; protect RAM, CPU, and genuine login latency.
3. **Keep transactions short**, avoiding holding DB locks while computing memory-heavy password KDFs unless architecture requires it.
4. **Enforce bounded connection pools** with deadlines: when full, never spawn unbounded connections or tight retry loops.
5. **Track load and DB/KDF errors separately**, rather than attributing everything to “bad user input.”
6. **Clean up incomplete pending accounts** under controlled retention policies, preventing stale records from squatting on login keys or becoming identity-hijack vectors.

Example budget calculation: if one Argon2id run takes roughly **64 MiB of working RAM** and **16 hashes run concurrently**, ideal working memory alone is:

\[
16 \times 64\ \text{MiB} = 1024\ \text{MiB} = 1\ \text{GiB}.
\]

Real consumption also includes runtime overhead, workers, DB clients, and buffers. This is a **resource estimate**, not advice to pick a fixed `memory_cost`; parameters must be benchmarked on real infrastructure and traffic.

**Never** handle RAM exhaustion by writing `SHA256(password)` to the DB when Argon2id fails. That creates weak-hashed accounts right when the system is under attack or overload. If a policy-compliant hash cannot be computed, reject or defer safely.

## 10. Protecting Sensitive Data When Database Errors Occur

Development environments often enable SQL logging or print entire requests for debugging. For registration, that is one of the most dangerous paths to **leaking plaintext passwords and encoded hashes**.

**Never write to logs or telemetry:**

- Passwords or passphrases in request bodies, even under labels like `password_confirmation`.
- Encoded password hashes, embedded salts, peppers, or secret keys.
- Email verification tokens, password reset tokens, or session cookies.
- SQL strings with interpolated parameters, or exception/trace objects holding request data.
- DB exports or full account records when diagnosing only a constraint violation.

**Permitted controlled fields:**

```json
{
  "event": "account_registration_write",
  "outcome": "STORAGE_FAILURE",
  "reason_code": "DB_CONSTRAINT_UNEXPECTED",
  "component": "accounts_repository",
  "correlation_id": "request-example-052",
  "latency_ms": 182
}
```

The template above contains **synthetic** data—only error codes and operational metrics. If account correlation is needed during investigations, use access-restricted internal identifiers rather than putting emails/usernames into public metric labels or logging passwords for comparison.

### 10.1. Never Log Raw Database Exception Objects

Some drivers or APM agents attach SQL statements, query parameters, or field values when throwing errors. Calling `logger.exception(...)` without controlling captured content can send hashes into logs. Log **allowlisted SQLSTATE/constraint names**, correlation IDs, and component info, while enforcing redaction at the source.

### 10.2. Secure Databases Still Require Proper Backups and Access Controls

Even with Argon2id, unique salts, and strong parameters, a stolen hash table still permits **offline guessing**. Restrict DB access, protect backups, use least-privilege service accounts, and avoid replicating hash records into unnecessary analytics stores.

## 11. Operational Observability and Incident Response

A DB error may affect the whole system or only one account with inconsistent state. Metrics must distinguish causes rather than showing only “registration failure rate increased.”

| Metric / Event Group | Used to Detect | Engineering Response |
| --- | --- | --- |
| Unique conflicts by **permitted constraint** | Duplicate signups, request races, potential abuse | Review request volume and response policy |
| DB connection/pool timeouts | Overload, pool misconfiguration, DB unavailability | Adjust admission controls, alerts, and capacity |
| Serialization failures / deadlocks | Contending transactions or suboptimal lock order | Review transaction scope and bounded retries |
| Commit outcome unknown | Network/communication errors right at commit | Trigger idempotency reconciliation; prevent duplicate writes |
| Schema/migration errors | Missing columns, truncated hashes, altered constraints | Halt rollout if needed, fix schema, and repair data |
| Outbox lag, failed deliveries | Pending accounts experiencing delayed verification emails | Retry workers; monitor backlog and status |
| Password KDF errors/OOM | Excessive work factor or abuse | Cap hashing concurrency, benchmark, harden capacity |
| High stale pending rate | Signup spam or unverified emails | Cleanup/retention and anti-abuse controls |

### 11.1. A Simple Runbook When Errors Spike

1. Determine **blast radius**: a single identifier, one instance, or all registrations? Are logins or resets also impacted?
2. Inspect **structured error codes**, checking constraint names, transaction phases, pools, and metrics; never collect real passwords or hashes to reproduce.
3. For widespread infrastructure failures, **shed load** before mass-retrying. Verify DB availability and transaction latency.
4. For anomalous schema/unique errors, compare migrations and normalization policies; never manually edit another user's account data arbitrarily.
5. For unknown commits, **safely reconcile via idempotency key** before deciding to proceed or retry.
6. Ensure no recovery action exposes passwords, produces weak hashes, or auto-activates pending accounts.
7. Post-incident, add regression tests and verify public responses do not leak account state or infrastructure details.

## 12. Testing Database Errors in Registration

Testing a single happy-path signup is insufficient. You must test **races**, **transaction rollbacks**, **timeouts**, **idempotency**, and **zero leakage**.

| Scenario | What to Verify | What Must Never Happen |
| --- | --- | --- |
| Normal new registration | Policy-compliant hash, pending account, and outbox commit together | Storing plaintext password, issuing active session early |
| Two requests with same `login_key` | Unique constraint permits at most one record | Two duplicate accounts or overwriting password hash |
| `INSERT accounts` succeeds, `INSERT outbox` fails | Transaction rolls back both operations | “Half-created” account with no completion path |
| Unique violation on registration ID | Distinct replay/reconciliation state | Treating every unique error as duplicate email |
| Serialization failure or deadlock | Bounded retry with consistent data state | Infinite retries, sending two emails before commit |
| Connection lost after server receives `COMMIT` | Outcome marked unknown; reconciled before retry | Assuming guaranteed fail or guaranteed success |
| Encoded hash column truncated | Schema/serialization error caught before or at write | Granting sessions to accounts with corrupted hashes |
| KDF memory allocation error | No record or weak hash written | Falling back to MD5/SHA-256 |
| System-wide DB outage | Safe service error returned with metrics/alerts | Pretending account creation succeeded |
| Duplicate email vs. new email | Responses do not create unintended enumeration channels | Leaking account existence or password state |
| Worker sends email twice due to retry | Token/activation flow handles retries safely as designed | Creating extra accounts or logging tokens |
| Request with special/Unicode characters | Parameter binding and normalization follow policy | SQL injection or unintended identifier mutation |

### 12.1. Fault Injection at the Right Boundaries

In test environments, substitute the repository with test doubles to trigger `UniqueViolation`, `SerializationFailure`, `OperationalError`, timeouts, and outbox write failures. Test cases such as:

```text
GIVEN DB reports unique login
WHEN client registers
THEN do not overwrite existing account
AND emit only permitted public response
AND internal event classifies exact constraint

GIVEN DB drops connection around COMMIT
WHEN client retries with same registration_id
THEN system reconciles or handles idempotently
AND creates no additional account
AND never claims success without evidence

GIVEN Argon2id cannot compute hash
WHEN client registers
THEN never INSERT plaintext password or fallback fast hash
AND emit KDF_FAILURE metric safely
```

Do not try to cause real OOMs in production for testing; mock at the KDF boundary and run load tests in controlled environments. Before running concurrency tests, define termination conditions, synthetic fixtures, and cleanup.

### 12.2. Checking Consistency via Invariants

A useful set of invariants for design reviews:

\[
\begin{aligned}
&\text{Accounts with same login\_key} \leq 1,\\
&\text{Committed new account}\Rightarrow\text{valid hash under permitted scheme},\\
&\text{PENDING account}\not\Rightarrow\text{full privileges granted},\\
&\text{Unconfirmed commit outcome}\Rightarrow\text{reconcile before risky retry}.
\end{aligned}
\]

These are **design invariants** enforced through schemas, transactions, tests, and authentication policies; they do not hold automatically just because an application has a `register()` function.

## 13. Case Studies

### Scenario A: Check-Then-Write

Two registration requests arrive for the same email. Both get `SELECT` returning “not found,” then both run Argon2id and execute `INSERT`. The system only checks duplicates in the application layer.

**Analysis:** This is a *check-then-act race*. Adding a DB unique constraint on `login_key` is the final safeguard. Unique errors must be caught specifically, never overwriting the existing account's hash or creating a second account.

### Scenario B: Commit Succeeds but Client Disconnects

The application sends `COMMIT`, the DB commits successfully, but the ACK is lost. The client sees a network error and generates a fresh `registration_id` to retry.

**Analysis:** The client cannot be sure of the commit outcome. Generating a new key can cause conflicts or duplicate side effects. Retain the same idempotency key for the same operation, reconcile state under proper authorization, and only then decide how to respond or retry.

### Scenario C: Stored bcrypt Earlier, Migrating to Argon2id

A legacy app has a `VARCHAR(60)` column for bcrypt hashes. The new release produces longer Argon2id PHC strings, and the database rejects inserts or truncates them.

**Analysis:** This is a schema defect, not a reason to lower the work factor or store SHA-256. Widen the column for supported formats, test round-trip persistence, and roll out only after verifying zero data loss.

### Scenario D: Sending Email First, Then Transaction Rolls Back

The system sends the verification email as soon as the request arrives; then the DB returns `23505` because the email already exists. The user receives a verification link for a nonexistent registration.

**Analysis:** An external side effect occurred before commit. Use a transactional outbox or controlled mechanism so dispatch triggers only after primary data commits. Never place verification tokens into unprotected logs or event sources.

### Scenario E: Falling Back to Fast Hash When KDF Runs Out of RAM

When Argon2id runs out of memory under load, a developer proposes storing `SHA256(password)` for new accounts to keep signups up.

**Analysis:** Never do this. Plain SHA-256 is unsuitable for password storage and introduces an inconsistent cohort of weak accounts. Reject/defer requests, cap hashing concurrency, and fix the resource budget instead.

### Scenario F: Logging Parameterized SQL

When a transaction fails, middleware logs the `INSERT` statement along with all bind parameters for debugging. One field holds the encoded hash; at the request layer, logs also retained the raw password.

**Analysis:** Sensitive data was copied into logging systems, expanding the exposure surface. Strip passwords at the source, scrub query parameters, retain only error codes/constraints/correlation IDs, and audit log access and retention.

### Scenario G: Unbounded Deadlock Retries

The database frequently hits deadlocks. Every instance retries immediately until success, with no attempt cap or total timeout.

**Analysis:** A retry storm worsens resource contention. Inspect lock ordering, shorten transactions, apply bounded whole-transaction retries with backoff/jitter, and return a proper service error if retries exhaust.

## 14. Code Review Checklist for Account Registration

- [ ] Requests are validated and rate-limited before invoking Argon2id/scrypt or resource-intensive KDFs.
- [ ] Only **encoded password hashes** are stored—never plaintext passwords or fallback fast hashes.
- [ ] Each new hash has a unique random salt and benchmark-selected cost parameters.
- [ ] The DB column stores the complete self-describing hash format without truncation or case alteration.
- [ ] `login_key` is normalized consistently and backed by a DB unique constraint, not just a `SELECT` check.
- [ ] Existing accounts/passwords are never overwritten on unique conflicts.
- [ ] Distinguish unique login, idempotency replay, data constraints, transient transaction failures, and unknown commit outcomes.
- [ ] Dependent writes are grouped into a single transaction; outbox used for post-commit work when needed.
- [ ] Retries are bounded, produce no external side effects before commit, and reconcile when commit outcome is unknown.
- [ ] Registration responses do not leak account existence, hash algorithms, or DB internals beyond product needs.
- [ ] `PENDING_VERIFICATION` accounts are not treated as verified or automatically granted full sessions.
- [ ] SQL uses parameter binding and DB accounts hold least privilege.
- [ ] Passwords, encoded hashes, peppers, tokens, sensitive SQL parameters, and full data-bearing exceptions are never logged.
- [ ] Metrics exist by fixed error code and correlation ID, with alerts for pool/DB outages, transaction conflicts, KDF OOMs, and outbox lag.
- [ ] Tests cover concurrency, rollbacks, idempotency, unknown commits, schema mismatches, KDF failures, and email flows.
- [ ] Processes exist for cleaning up pending accounts, handling incidents, and protecting DB/backups against hash theft.

**Conclusion:** During account registration, **handling database errors** is a problem of **consistency, concurrency, safe retries, and privacy**, not merely a `try/except` block. Password hashing with Argon2id/scrypt/bcrypt/PBKDF2 using proper salts and work factors protects passwords if data is stolen; unique constraints, transactions, idempotency, outboxes, safe logging, and load controls ensure accounts are created accurately without leaking secrets on failure. When the database has not confirmed an outcome or an operation cannot finish safely, reject or defer in a controlled manner rather than creating weak records, overwriting existing accounts, or claiming unverified success.
