# Testing Database Failures: Safely Testing Password Authentication Flows Under Database Outages

## 1. Why Are Database Failures Part of Password Hashing Testing?

A user submits a login request with the right password. The application looks up the credential successfully, verifies it via Argon2id successfully, yet the database drops its connection right before the application checks the latest credential version. If the system still issues a session from the just-read snapshot, a recently reset or revoked password could still be accepted.

Another scenario happens during a password reset. The server validates the reset token, writes the new password hash, and loses connection during commit. The client gets an error and retries. If the server does not know whether the transaction committed, it could consume a token twice, emit duplicate notifications, or overwrite another credential.

Database failures in password authentication systems can compromise **credential integrity**, **authentication state consistency**, **session revocation**, and **password confidentiality** if exceptions or SQL parameters get logged. Functional testing must therefore check behavior at every failure point, rather than merely checking that the API returns HTTP 500.

The **"Testing Database Failures"** lesson belongs to the **Functional Testing** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module focuses on storing and verifying passwords safely against offline guessing; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salting, tuning work factors, upgrading hashes, and protecting the login flow.

After this lesson, you will be able to:

1. Classify connection failures, timeouts, deadlocks, serialization errors, constraint violations, replica lag, and ambiguous commit outcomes.
2. Choose sound transaction boundaries when KDFs consume significant CPU/RAM.
3. Test registration, login, password change/reset, rehash-on-login, and sessions under database failures.
4. Prove the system denies access when it cannot verify current credential state.
5. Test races between rehashing and password resets using compare-and-swap (CAS).
6. Design bounded retries, idempotency, and transactional outboxes.
7. Verify logs/telemetry never expose passwords, verifiers, tokens, or SQL bind values.

**Core principle:** When the database cannot supply sufficient proof to verify a credential or revocation state, the system must deny authentication in a controlled manner. Never use stale caches, drop peppers, skip MFA, or accept unverified passwords just to preserve availability.

## 2. Scope of Database Failures in an Authentication Flow

A login request typically executes multiple steps:

1. Look up account identity.
2. Read password verifier, scheme, input policy, and credential version.
3. Verify password via KDF.
4. Optionally update the verifier if rehashing is needed.
5. Check account state, secret version, MFA, and risk.
6. Create session/refresh tokens or record login state.
7. Write audit event.

The database can fail at any step. A successful KDF verification **does not mean** the entire login flow is complete. Likewise, a failed rehash write does not automatically mean the password was wrong; it is a credential-maintenance failure requiring separate handling.

| Operation | Critical Data | Risk on DB Failure |
| --- | --- | --- |
| Account lookup | account ID, account state | Unknown account or current status |
| Read verifier | PHC/MCF, salt, cost, input policy | Cannot verify historical format accurately |
| Login version check | secret version, hash revision | Could accept a recently revoked password |
| Rehash update | new verifier, revision, pepper key ID | Overwrites password reset or drops updates |
| Registration | account identity, verifier | Duplicate accounts or partial writes |
| Password change | new verifier, secret version | New hash and password-change state out of sync |
| Password reset | token state, verifier, reset event | Double-used token or non-atomic password update |
| Session/revocation | session, credential epoch | Old session revived or stale session issued |
| Audit/outbox | security event, delivery state | Lost audit trail or duplicate event emissions |

## 3. Classifying Database Failures

Tests must distinguish **failure classes and failure points**, because retry policies and data states differ.

| Failure Type | Example | Desired Behavior |
| --- | --- | --- |
| Connection refused/unavailable | Database restart, broken network route | Do not authenticate if current credential cannot be read |
| Connection pool exhausted | All connections busy | Bounded admission/timeout; no unbounded queueing |
| Query timeout | Missing index, overloaded DB, long lock wait | Cancel/close transaction properly, return temporary error |
| Statement error | Bad SQL, missing column post-migration | Never retry blindly; alert deployment error |
| Deadlock | Two transactions lock rows in opposite order | Roll back victim transaction; bounded retry if operation is safe |
| Serialization failure | Snapshot isolation cannot serialize | Retry entire transaction with bounds |
| Constraint violation | Unique account, foreign key, check constraint | Classify by constraint; never leak account existence |
| Disk full/read-only | Cannot write credentials or audits | Never pretend update succeeded |
| Failover/role change | Primary switches to standby | Controlled reconnect; verify consistency before issuing sessions |
| Replica lag | Replica has not seen new password reset | Never use stale credentials to grant access |
| Connection dropped during commit | Client cannot tell whether transaction committed | Handle ambiguous outcome, never blindly retry |
| Data corruption/malformed verifier | Truncated hash or bad metadata | Fail closed, audit, and recover |
| Migration/schema mismatch | App writes non-existent field | Rollout compatibility; never downgrade security as fallback |

### 3.1. Retryable Errors vs. Errors Never to Retry Blindly

| Error | Retry? | Condition |
| --- | --- | --- |
| Connection acquisition timeout | Possibly | Within retry budget, jitter, and request deadline |
| Deadlock victim | Possibly | Transaction rolled back; bounded retry of full transaction |
| Serialization failure | Possibly | Transaction rolled back and entire logic safe to re-run |
| Unique constraint violation | Never retry as-is | Handle per business rule/idempotency |
| Invalid SQL/schema | No | Fix migration/code |
| DB authentication/permission denied | Never retry continuously | Fix permissions or config secrets |
| Lost commit acknowledgment | Never retry blindly | Operation may have committed; verify operation state |
| Malformed verifier | No | Never fall back to weaker algorithm |
| Pepper/KMS unavailable | Never bypass | Restore dependency; never omit pepper |

Retries can worsen outages. A timeout rarely proves the database did not execute a statement. For credential-mutating operations, distinguish **guaranteed-rolled-back transactions** from **ambiguous commit outcomes**.

## 4. Transaction Boundaries: Never Hold Transactions Open During KDF

Argon2id/scrypt can consume significant RAM and CPU; bcrypt/PBKDF2 can also take appreciable time. Holding a database transaction or connection throughout KDF execution increases connection occupancy, lock duration, and pool exhaustion risks.

### 4.1. Recommended Login Flow

1. Read the credential record via a short query.
2. Extract verifier and required versions; release DB connection.
3. Validate scheme/cost bounds against server registry.
4. Run KDF verification outside the DB transaction.
5. If password matches, check active state/version via a short DB operation or equivalent consistency check.
6. Rehash if needed using a short CAS transaction.
7. Issue a session only if secret version and account state remain valid.

Never hold row locks across KDF execution merely to block password resets. A request can take hundreds of milliseconds or longer; prolonged locks block resets/changes and cause deadlocks.

### 4.2. Flow Diagram: Login and Database Failures

~~~mermaid
flowchart TD
    A["POST /login"] --> B["Validate input and rate limit"]
    B --> C["Read credential via short query"]
    C --> D{"DB read succeeded?"}
    D -->|No| E["Public service error; audit DB failure"]
    D -->|Yes| F["Validate profile/cost bounds"]
    F --> G["Run KDF verify outside transaction"]
    G --> H{"Password right?"}
    H -->|No| I["INVALID_CREDENTIALS"]
    H -->|Yes| J["Check account state and secret version"]
    J --> K{"DB/current version valid?"}
    K -->|No or unknown| E
    K -->|Yes| L["Rehash if needed, short CAS transaction"]
    L --> M{"CAS/state valid?"}
    M -->|No| N["Re-read state; never overwrite reset"]
    M -->|Yes or rehash unnecessary| O["MFA/step-up and session policy"]
    O --> P["Issue session"]
~~~

This diagram shows an architectural pattern. Systems may bind sessions to credential epochs checked in middleware; the invariant to preserve is that **verification evidence from an old record must never grant access after the secret changed or was revoked**.

### 4.3. Never Use Stale Caches as a Login Fallback

When the DB is unavailable, a cache may still hold a recent verifier without knowing the password was just reset, the account was locked, or the credential was compromised. Use a cache only if the architecture provides explicit **consistency/revocation guarantees**, such as an out-of-DB monotonic epoch enforced on the authorization path. A short cache TTL alone does not prove safety.

If you cannot prove the credential and account state remain current, return a temporary error. Never issue sessions from stale cached records.

## 5. Testing Connection Failures and Connection Pool Exhaustion

### 5.1. Fault-Injection Points

- Database unreachable at request start.
- Connection pool at capacity.
- Connection reset after query starts.
- Connection lost between credential read and version check.
- Primary failover mid-login.
- Database recovers while the pool still holds broken connections.

### 5.2. Functional Outcomes to Verify

- No session/refresh token is issued when credentials or state cannot be verified.
- Never fall back to verifying against stale caches lacking revocation guarantees.
- Never misclassify DB outages as wrong passwords in internal audits.
- Public responses never include hostnames, database names, SQL, stack traces, or credentials.
- Retries are bounded and obey request deadlines.
- KDF never runs before admission/rate limits apply; when DB reads fail, skip wasted KDF work.
- Connections return to the pool or are discarded if broken; no transactions left dangling.

### 5.3. Connection Pools Are Finite Resources

Suppose each instance has a 20-connection pool and the autoscaler spins up 30 instances. The database may receive up to roughly 600 application connections—excluding admin, migrations, background jobs, and monitoring. Scaling replicas without sizing pools can topple the DB before the KDF tier saturates.

Tests must simulate:

1. Pool exhaustion.
2. Slow queries holding connections.
3. Login requests timing out waiting for the pool.
4. Connections reclaimed after request cancellation.
5. Pool reconnecting and service recovering cleanly once DB returns.

Never enlarge pool sizes to mask slow queries without measuring database capacity.

## 6. Testing Query Timeouts, Statement Timeouts, and Lock Waits

Timeouts can hit while reading credentials, checking versions, writing rehashes, or consuming reset tokens.

### 6.1. Distinguishing Timeout Types

| Timeout | Meaning | Check |
| --- | --- | --- |
| Pool acquisition | Could not obtain connection within budget | Request rejected/timed out before querying |
| Connect timeout | Could not establish DB connection | No query or KDF executed |
| Statement timeout | Query exceeded execution limit | Transaction enters error/rollback state per DB |
| Lock timeout | Waited too long for row/table lock | Never proceed updating credential without lock |
| Idle-in-transaction timeout | Transaction left open idle | Clean up and hold no sessions/locks |
| Request deadline | Overall request budget expired | Never issue session past deadline if state unconfirmed |

### 6.2. Checking Transaction State After Timeout

After a statement timeout:

- Confirm the transaction rolled back or was explicitly rolled back before reusing the connection.
- Never execute further statements on an aborted transaction.
- Never assume an update succeeded merely because the app sent the query.
- Confirm no lingering row locks or held connections remain.
- Confirm password verifiers were not partially written.

Every DB driver behaves differently; tests must use the intended production driver/version rather than just mocking exceptions.

## 7. Deadlocks and Serialization Failures

### 7.1. Where Can Deadlocks Occur?

One password-reset transaction might lock the reset-token row then the credential row; another transaction locks the credential first then updates the reset token. Differing lock orders can make two transactions wait on each other.

Reduce risk:

- Standardize table access/locking order.
- Keep transactions short.
- Never invoke KDF, KMS, or email providers inside transactions.
- Use indexes to avoid unexpected broad range locks.
- Apply bounded retries for deadlock victims after transaction rollback.

### 7.2. Retry the Full Transaction, Not a Single Statement

A serialization failure means the transaction could not logically complete under its isolation level. Retries must normally re-run **the entire transaction logic** on fresh data. Never re-run only the final statement, since earlier decisions may have relied on a now-invalid snapshot.

For password resets, token validity, account version, and verifier updates must all be re-evaluated in the retry transaction. Never reuse old decisions to skip one-time token checks.

### 7.3. Retry Budgets

~~~text
max_attempts = 2 or 3
backoff = exponential + jitter
deadline = remaining request deadline
retryable = deadlock victim / serialization failure / known transient connection errors
non_retryable = invalid SQL / permissions / unhandled constraints
ambiguous_commit = reconcile operation state, never blindly retry
~~~

These numbers are examples and must be benchmarked against SLOs. A request's retry budget must account for retries across drivers, ORMs, proxies, and service layers; multi-layer retries multiply query volume.

## 8. Constraint Violations and Race Conditions

Database constraints are the final integrity barrier. Applications may pre-check yet still must handle races when two concurrent requests write identical keys.

### 8.1. Duplicate Identifier Registration

Two concurrent signup requests for the same email may both pass pre-checks and attempt inserts. A unique constraint lets only one succeed.

Tests must confirm:

- Only one account is created.
- The losing request creates no orphaned credential.
- No password hash is written onto another account.
- Public responses obey anti-enumeration policies.
- Audits log internal reason codes without passwords or verifiers.

Never rely solely on `SELECT` before `INSERT` to enforce uniqueness.

### 8.2. Constraint Failures Are Not One Generic System Error

| Constraint | Possible Meaning | Handling |
| --- | --- | --- |
| Unique login identifier | Account/identifier already taken | Business response per policy |
| Foreign key | Account/credential/reset token no longer valid | Roll back and check race |
| Check constraint | Invalid version/cost/field | Usually a bug or anomalous data; alert |
| Not-null | Missing mandatory field | Code/schema bug; do not retry |
| Unique idempotency key | Operation already processed or in flight | Look up operation state |

Never catch every `IntegrityError` and return "email already exists"; doing so masks corruption or other constraint bugs.

### 8.3. SQLSTATE/Vendor Codes

Applications should map errors using SQLSTATE or DB vendor/driver error codes, not fragile substring matches on free-form messages. Exact exception names and codes vary by driver. Logs should emit only allowlisted categories/codes; never log full SQL statements containing bind values.

## 9. CAS: Protecting Rehashes Against Concurrent Password Resets

A login request reads an old verifier and verifies successfully. Meanwhile, a reset request changes the password and increments the secret version. If the login request later updates strictly by `account_id`, the old hash could overwrite the new one.

### 9.1. Illustrative Race

~~~text
T1: Login A reads verifier V1, secret_version=7, hash_revision=20.
T2: Login A verifies old password successfully.
T3: Reset B writes verifier V2, secret_version=8, hash_revision=21.
T4: Login A rehashes old password and executes UPDATE by account_id.
T5: V1-derived verifier could overwrite V2 without CAS.
~~~

### 9.2. Conditional Update

~~~sql
UPDATE password_credentials
SET verifier = :new_verifier,
    scheme_id = :new_scheme,
    input_policy_version = :new_input_policy,
    pepper_key_id = :new_pepper_key_id,
    hash_revision = hash_revision + 1,
    hash_updated_at = :now
WHERE account_id = :account_id
  AND verifier = :previous_verifier
  AND hash_revision = :observed_hash_revision
  AND password_secret_version = :observed_secret_version
  AND must_reset_password = FALSE
RETURNING hash_revision, password_secret_version;
~~~

If zero rows are updated, never retry with an unconditional update. Re-read state from a consistent source; if the password secret changed, the prior verification is no longer valid for issuing a session.

### 9.3. DB Failures During CAS

| CAS Outcome | Interpretation | Behavior |
| --- | --- | --- |
| One row updated | Rehash committed cleanly | Continue account/MFA/session checks |
| Zero rows | Concurrent update or condition unmet | Re-read state; never overwrite |
| Deadlock/serialization | Transaction rolled back | Bounded retry if request deadline permits |
| Connection lost before commit | Likely rolled back or unknown | Verify operation state |
| Lost commit acknowledgment | May have committed | Never blindly repeat update; read revision/operation state |
| DB unavailable during version check | Current credential unknown | Issue no session from stale snapshot |

Rehashing changes only the verifier, salt/cost, and hash revision; it must not alter `password_changed_at` or `password_secret_version` when the user did not change secrets.

## 10. Password Change/Reset: Atomic Updates

Password changes/resets must update all related states in a single transaction or equivalent consistency mechanism:

- New verifier with fresh salt.
- New scheme/input policy/pepper key ID.
- Increment `password_secret_version`.
- Increment `hash_revision`.
- Update `password_changed_at` and `hash_updated_at`.
- Mark reset token used or revoked.
- Write corresponding security/outbox event.

### 10.1. Sample Transaction

~~~sql
BEGIN;

-- Token must be unexpired, match purpose, and be unconsumed.
UPDATE password_reset_tokens
SET used_at = :now
WHERE token_id = :token_id
  AND account_id = :account_id
  AND purpose = 'password_reset'
  AND used_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > :now
RETURNING token_id;

-- Proceed only if exactly one token was consumed.
UPDATE password_credentials
SET verifier = :new_verifier,
    scheme_id = :scheme_id,
    input_policy_version = :input_policy,
    pepper_key_id = :pepper_key_id,
    password_secret_version = password_secret_version + 1,
    hash_revision = hash_revision + 1,
    password_changed_at = :now,
    hash_updated_at = :now,
    must_reset_password = FALSE
WHERE account_id = :account_id
  AND password_secret_version = :expected_secret_version
RETURNING password_secret_version;

-- Write outbox event in the same transaction.
INSERT INTO auth_outbox (event_id, event_type, account_id, created_at)
VALUES (:event_id, 'password.reset.completed', :account_id, :now);

COMMIT;
~~~

This SQL is illustrative; the application must verify affected row counts at **every step**. If either the token update or credential update fails to return exactly one row, roll back the entire transaction. Validate token authorization and account/purpose bindings before committing.

### 10.2. Running KDF Outside the Transaction

Hash the new password via KDF before opening the transaction, once authorization and policy checks pass. This avoids holding locks during KDF execution. However, the transaction must recheck the token and expected secret version; if state changed while hashing, roll back and discard the generated verifier.

Never store plaintext passwords in the DB or outbox. On rollback, discard the unused new verifier; never queue passwords to retry later.

### 10.3. Concurrent Reset Tokens

Two requests presenting the same token must never both succeed. Conditional updates requiring `used_at IS NULL` inside a transaction ensure only one wins. The losing request sees zero rows or a conflict and returns a neutral public error.

Never check a token in cache and then issue an unconditional DB update. Caches can be stale, letting two requests both observe an unused token.

## 11. Ambiguous Commits and Idempotency

This failure mode is particularly critical: the application sends `COMMIT`, the database commits successfully, yet the connection drops before the client receives the acknowledgment. The application cannot assume the transaction rolled back.

### 11.1. Why Blind Retries Are Dangerous

If the client resends a password reset:

- The reset token may already be marked used.
- The new verifier may already be stored.
- `password_secret_version` may already have incremented.
- The outbox event may already exist.
- Notifications may already be sent or queued for workers.

Blind retries can generate duplicate events, return errors even though the operation succeeded, or overwrite a newer password change.

### 11.2. Operation IDs / Idempotency Keys

For sensitive mutations, use a unique random operation ID bound to the account/action. Save operation state inside the same transaction:

~~~sql
CREATE TABLE auth_operations (
    operation_id UUID PRIMARY KEY,
    account_id UUID NOT NULL,
    operation_type TEXT NOT NULL,
    result_code TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ NULL
);
~~~

Schema is illustrative. Never store plaintext passwords or reset tokens in operation records. If clients supply operation IDs, validate format/entropy and bind them strictly to the right account, action, and request context.

After a lost commit acknowledgment, the server can query operation state by ID to determine whether the mutation finished. If the DB remains unreachable and the outcome cannot be verified, return an indeterminate/temporary state rather than re-running the mutation.

### 11.3. Do Not Confuse Idempotency with Multi-Use Tokens

Idempotency lets the server recognize the exact same operation and return its recorded result; it does not mean a reset token can be consumed multiple times or a password change re-applied. One-time tokens still allow strictly one valid state transition.

## 12. Transactional Outbox and Side Effects

Password resets often emit events to:

- Revoke sessions/refresh tokens.
- Send password-changed notification emails.
- Record audits.
- Update caches/authorization epochs.

If the DB commits yet message publishing fails, downstream services may remain unaware the password changed. If messages publish before commit and the transaction rolls back, events announce changes that never happened.

A transactional outbox writes event metadata in the same transaction as the credential update; workers publish post-commit. Consumers must be idempotent by event ID because messages may be redelivered.

**Never include passwords, verifiers, reset tokens, OTPs, or peppers in outbox payloads.** Include only account reference, event ID, event type, version, and needed timestamps.

### 12.1. Outbox Worker Facing Database Failures

- If reading the outbox fails, never synthesize replacement events from guesswork.
- If publishing succeeds yet marking delivered fails, events may redeliver; consumers must deduplicate.
- If the commit marking delivery loses its acknowledgment, re-read state by event ID.
- Do not immediately purge delivered events if retention/audit policies require keeping them.

## 13. Database Errors and Public Error Messages

Clients must never receive hostnames, schema names, SQL, stack traces, credential table names, or raw driver exceptions.

| Internal Reason | Typically Appropriate Public Behavior |
| --- | --- |
| Connection unavailable | HTTP 503 `SERVICE_TEMPORARILY_UNAVAILABLE` |
| Pool/queue capacity exhausted | HTTP 429 or 503 per API policy |
| Query timeout | Temporary error, never claim wrong password |
| Deadlock/serialization retries exhausted | Temporary error |
| Malformed verifier | Response revealing no account/format; internal audit and recovery |
| Unique registration conflict | Response per anti-enumeration signup policy |
| Invalid/used/expired reset token | Generic message "link is invalid or has expired" |
| Ambiguous commit | Neither confirm failure nor success until verified |

### 13.1. Never Collapse All DB Errors into Wrong Password

If the DB is unavailable and the API returns `INVALID_CREDENTIALS`, users may needlessly change passwords and support cannot distinguish outages. Internal audits must separate `db_unavailable`, `query_timeout`, `deadlock_retry_exhausted`, `ambiguous_commit`, and `password_mismatch`.

In unauthenticated phases, never disclose account existence or credential status. Public messages stay neutral, yet temporary failures must reflect service availability.

### 13.2. Never Log Authentication Data

Never log:

- Candidate passwords, new passwords, password confirmations.
- PHC/MCF verifiers, salt+digest bundles, or full historical hashes.
- Reset tokens, OTP/TOTPs, recovery codes, session cookies, `Authorization` headers.
- Peppers, KMS credentials, or secret paths leaking sensitive details.
- SQL bind values or full request bodies.

Log only allowlisted fields: server-generated request ID, operation ID, event type, SQLSTATE/category, named query identifier, duration bucket, retry count, app version, and transaction outcome. Never use emails or account IDs as metric labels.

## 14. Retry Policies and Circuit Breakers

### 14.1. Bounded Retries

A retry policy must:

- Retry only classified transient failures.
- Cap attempt counts and total elapsed duration.
- Use exponential backoff with jitter.
- Respect request deadlines.
- Avoid simultaneous uncoordinated retries across every layer without a shared budget.
- Never re-run the KDF merely because a post-KDF DB query failed.
- Never retry mutations on ambiguous commit outcomes.

### 14.2. Circuit Breakers

When the DB fails persistently, a circuit breaker can temporarily shed new requests to prevent connection storms. In open/half-open states:

- Logins must never bypass the database when current credential/version checks are required.
- Never authenticate from stale caches unless an explicit consistency contract allows it.
- Permit only small probes in half-open state.
- Circuit breakers do not replace health monitoring or database recovery.

### 14.3. KDF Retries vs. DB Retries

If password verification succeeds yet the rehash DB update deadlocks, you may retry **the CAS transaction** post-rollback without re-running the KDF. Keep the new verifier in request memory during the bounded retry window; never persist passwords to queues. If the request deadline expires or credential state can no longer be verified, stop and issue no stale session.

## 15. Testing Database Failures by Business Flow

### 15.1. Login

- DB unavailable before account lookup: no KDF run, no session issued.
- DB timeout reading credential: never use stale verifier cache.
- DB unavailable after KDF verify but before current-version check: issue no session without another proven consistency source.
- DB failure during rehash: never overwrite hash; issue session only after confirming current credential state.
- Replica lag after password reset: old password must not be accepted.

### 15.2. Registration

- DB unavailable before insert: no partial account/credential created.
- Unique conflict: at most one account created; response obeys enumeration policy.
- Lost commit acknowledgment: reconcile via operation ID/unique identity; never create a second account.
- Hash computed yet transaction rolled back: verifier never attached to another account; password never logged.

### 15.3. Password Change/Reset

- DB failure before token consumption: token remains unused.
- DB failure after token update before credential update: transaction rolls back both.
- DB failure after credential update before outbox insert: transaction rolls back all three.
- Lost commit acknowledgment: inspect operation state; never consume token twice.
- Two reset requests with same token: at most one succeeds.
- Password change racing with rehash: rehash CAS never overwrites new password.

### 15.4. Sessions/Revocation

- DB failure writing session: never return success without a persisted session per contract.
- DB failure revoking sessions after password reset: never reopen old sessions; enforce reliable epoch/revocation mechanisms.
- Duplicate outbox publishes: consumers deduplicate by event ID.
- Session store unavailable: never fall back to unverified sessions.

## 16. Fault Injection and Test Harnesses

Functional tests should run against a production-like database engine/driver. Mocks can verify exception mapping, yet fail to reproduce real locking, isolation, commit ambiguity, failover, or pool behavior.

### 16.1. Fault-Injection Points

| Point | Simulation Method | What to Observe |
| --- | --- | --- |
| Before connect | Block route/port or stop test DB | No query/KDF/session |
| Pool acquisition | Exhaust all test connections | Bounded timeout, no pool leak |
| Before query | Proxy returns connection error | Transaction cleanup |
| Mid-query | Statement delay/kill connection | Timeout/rollback |
| After read before KDF | Drop DB then run flow | Never use stale state to issue session |
| After verify before CAS | Inject DB unavailable | Neither writes hash nor issues stale session |
| After UPDATE before COMMIT | Kill connection/roll back tx | Mutation absent once rollback confirmed |
| During COMMIT acknowledgment | Proxy drops response | Ambiguous outcome reconciled |
| During outbox publish | Broker unavailable | Outbox stays pending, no dropped event |
| After publish before mark delivered | Crash worker | Duplicate event handled idempotently |
| Replica lag | Delay replication | Stale credential detected |
| Failover | Promote standby in test | Reconnect and consistency verified |

Never run fault injection in production without an approved plan, scope, and authorization. Use isolated databases, synthetic accounts, and capped load.

### 16.2. Verifying Transaction Rollbacks

For password-reset tests, create synthetic accounts and tokens. Inject failures after each statement inside the transaction and verify:

1. Old verifier remains intact when transaction rolls back.
2. Secret version does not partially increment.
3. Reset token is not marked used if password update did not commit.
4. No outbox event exists if credential transaction rolled back.
5. No real email/webhook was dispatched.

### 16.3. Checking Logs and Responses

Inject synthetic markers into passwords, tokens, and test verifiers, then confirm markers never appear in:

- HTTP bodies/headers.
- Application logs.
- Database query logs.
- APM/tracing spans.
- Metric labels.
- Error reports and dead-letter queues.

Use synthetic secrets strictly. Never use real user passwords or production hashes as markers.

## 17. Python Example: Transactions and Error Mapping

The following is DB-API-style pseudocode. Specific exception classes must be mapped for your exact driver (`psycopg`, `asyncpg`, SQLAlchemy, etc.). Never copy class names blindly across libraries.

### 17.1. Mapping DB Errors to Internal Categories

~~~python
from enum import Enum


class DbFailure(Enum):
    UNAVAILABLE = "db_unavailable"
    POOL_EXHAUSTED = "db_pool_exhausted"
    QUERY_TIMEOUT = "db_query_timeout"
    DEADLOCK = "db_deadlock"
    SERIALIZATION = "db_serialization_failure"
    CONSTRAINT = "db_constraint_violation"
    PERMISSION = "db_permission_denied"
    AMBIGUOUS_COMMIT = "db_ambiguous_commit"
    UNKNOWN = "db_unknown_error"


def classify_db_error(exc) -> DbFailure:
    # Pseudocode: production must use SQLSTATE/vendor codes
    # and driver-specific exception types.
    sqlstate = getattr(exc, "sqlstate", None)
    if sqlstate in {"40001"}:
        return DbFailure.SERIALIZATION
    if sqlstate in {"40P01"}:
        return DbFailure.DEADLOCK
    if sqlstate and sqlstate.startswith("23"):
        return DbFailure.CONSTRAINT
    if sqlstate in {"42501"}:
        return DbFailure.PERMISSION
    if isinstance(exc, TimeoutError):
        return DbFailure.QUERY_TIMEOUT
    return DbFailure.UNKNOWN
~~~

This illustrates mapping for a common SQLSTATE family; check your actual DB vendor/driver docs. Never classify by searching for `"timeout"` inside exception strings, as messages change across locales and versions.

### 17.2. Short Transaction for CAS Rehash

~~~python
def persist_rehash(conn, *, account_id, previous_hash,
                   observed_revision, observed_secret_version,
                   new_hash, new_scheme, now):
    # KDF already finished before calling this function.
    # Transaction is held only for the brief update.
    try:
        with conn.transaction():
            row = conn.execute(
                """
                UPDATE password_credentials
                SET verifier = %s,
                    scheme_id = %s,
                    hash_revision = hash_revision + 1,
                    hash_updated_at = %s
                WHERE account_id = %s
                  AND verifier = %s
                  AND hash_revision = %s
                  AND password_secret_version = %s
                  AND must_reset_password = FALSE
                RETURNING hash_revision, password_secret_version
                """,
                (
                    new_hash,
                    new_scheme,
                    now,
                    account_id,
                    previous_hash,
                    observed_revision,
                    observed_secret_version,
                ),
            ).fetchone()
            return row
    except Exception:
        # Caller classifies exception per driver.
        # Never log SQL parameters, previous_hash, or new_hash.
        raise
~~~

This illustrates a transaction context manager; real connection/driver APIs may differ. `previous_hash` and `new_hash` are sensitive: handle only in authorized processes and never expose in logs or exceptions. If `row` is `None`, CAS failed; the caller must re-read state and issue no session off stale credentials.

### 17.3. Public Error Mapping

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class PublicError:
    status: int
    code: str
    message: str


DB_TEMPORARY = PublicError(
    503,
    "SERVICE_TEMPORARILY_UNAVAILABLE",
    "The service is temporarily unable to process the request. Please try again later.",
)


def public_error_for_db_failure(reason: DbFailure) -> PublicError:
    # Never return SQLSTATE, table, host, driver message, or stack trace.
    return DB_TEMPORARY
~~~

In practice, 429 may be used for admission/rate limits and 503 for dependency outages. Never let a shared public error hide internal diagnostics: audits must log the classified DB category.

## 18. Database Failure Functional Test Suite

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| DBF-01 | Database unavailable before account lookup | No KDF run, no session issued |
| DBF-02 | Connection pool exhausted | Bounded timeout, no unbounded queue |
| DBF-03 | Connection reset during credential query | Never use partial/incomplete record |
| DBF-04 | Credential query timeout | Never authenticate via stale cache |
| DBF-05 | DB unavailable post-verify before version check | No session unless current state proven |
| DBF-06 | Password mismatch while DB healthy | Public invalid credentials, audit mismatch |
| DBF-07 | Malformed verifier | Fail closed, audit corruption, no weak fallback |
| DBF-08 | KDF cost metadata out of allowlist | Never run KDF |
| DBF-09 | Deadlock during CAS rehash | Roll back and bounded retry within deadline |
| DBF-10 | Serialization failure during reset | Retry entire transaction, token semantics preserved |
| DBF-11 | Unique conflict on concurrent registration | Only one account/credential created |
| DBF-12 | Foreign key conflict on concurrent account deletion | No orphan credential created |
| DBF-13 | Check constraint failure | Never retry blindly; internal alert |
| DBF-14 | Reset token update succeeds yet credential update errors | Entire transaction rolled back |
| DBF-15 | Credential update succeeds yet outbox insert errors | Entire transaction rolled back |
| DBF-16 | Connection lost before COMMIT | Transaction outcome verified |
| DBF-17 | Commit succeeds yet acknowledgment lost | Never retry mutation blindly; reconcile operation ID |
| DBF-18 | Two requests consume same reset token | At most one succeeds |
| DBF-19 | Reset token expires while transaction waits for lock | Token not consumed |
| DBF-20 | Rehash races with password reset | CAS never overwrites new verifier |
| DBF-21 | CAS update returns 0 rows | Re-read state; no stale session issued |
| DBF-22 | DB unavailable during secret version check | Fail closed per consistency policy |
| DBF-23 | Replica lag after password change | Old password never accepted |
| DBF-24 | Primary failover during login | Reconnect and verify current credential |
| DBF-25 | Pool reuses aborted connection | Connection rolled back/evicted from pool |
| DBF-26 | DB disk full/read-only during password write | Never report success, never issue bad session |
| DBF-27 | Outbox publish fails after credential commit | Event remains pending for retry |
| DBF-28 | Outbox publish succeeds yet mark delivered fails | Duplicate event deduplicated by consumer |
| DBF-29 | DB error writing session | Never return session token without persisted state |
| DBF-30 | DB error revoking sessions | Never revive old sessions; epoch/revocation path enforced |
| DBF-31 | Driver exception containing SQL bind values | Never leaked in logs/responses |
| DBF-32 | SQL injection payload in identifier | Parameterized queries, SQL structure unchanged |
| DBF-33 | Database unavailable during password reset request | Never claim email sent or token created |
| DBF-34 | Multi-layer retries active simultaneously | Total retries stay within budget |
| DBF-35 | Request timeout while waiting for KDF slot | KDF does not start or slot held until native work ends |
| DBF-36 | KMS/pepper error coinciding with DB recovery | Never omit pepper or grant login |
| DBF-37 | Incomplete MFA when DB session write errors | Never issue full session |
| DBF-38 | Logs/traces/metrics across all fault cases | Free of passwords, verifiers, peppers, OTPs, or tokens |
| DBF-39 | Restoring old DB snapshot | Post-backup credential/session/reset revocations replayed |
| DBF-40 | DB recovers after outage | Pool, circuit breaker, and login recover without KDF downgrade |

### 18.1. Data Invariant Checks

After every fault injection, assert these invariants:

- No account holds two active password credentials violating the model.
- Consumed reset tokens cannot be reused.
- Password secret version increments strictly when the secret actually changes.
- Hash revision increments when the verifier updates.
- Rehashes never alter password changed timestamps.
- Password reset and credential update commit together or roll back together.
- No session is created from a stale credential version.
- No phantom outbox event exists for rolled-back transactions.
- No plaintext passwords/verifiers/tokens exist in logs or test artifacts.

## 19. Case Study: Database Drops Connection Immediately After Password Verification

A system uses Argon2id. A user enters the right password. The auth service reads the verifier from primary, releases the connection, and completes verification. Immediately afterward, the database fails over; the request cannot check the current password secret version.

### 19.1. Wrong Handling

~~~python
# ANTI-PATTERN — do not use.
if hasher.verify(stored_hash, candidate_password):
    try:
        check_current_secret_version(account_id)
    except DatabaseError:
        pass  # DB is down, allow login anyway
    return create_session(account_id)
~~~

This treats verification against a stale snapshot as sufficient proof to issue a session. If the password was just reset/revoked, the old password could be accepted.

### 19.2. Correct Behavior

1. Hold the successful password verification result in request memory without logging the password.
2. Attempt to check state/version using the designed consistency source.
3. If the DB cannot supply state and no trustworthy independent epoch/revocation service exists, halt the login.
4. Return a temporary error message, never claiming "wrong password".
5. Audit `credential_state_unavailable` or the matching category.
6. Create no sessions, refresh tokens, or pre-auth grants exceeding policy.
7. Once the DB recovers, the user can retry; the old stalled request must never automatically resume issuing a session.

### 19.3. Analysis Questions

1. Why is successful password verification insufficient to issue a session if the DB fails before the version check?
2. Why should the KDF run outside DB transactions?
3. What distinguishes a deadlock victim from an ambiguous commit?
4. Why do serialization failures require retrying the full transaction?
5. Why are unique constraints still needed despite pre-check queries?
6. How does CAS protect rehashes from concurrent password resets?
7. What transactional relationship must reset token consumption and verifier updates share?
8. Why never blindly retry password resets after losing a commit acknowledgment?
9. Which event-publishing failures does a transactional outbox solve?
10. During a DB outage, under what conditions is using a credential cache safe?

## 20. Runbook and Release Checklist

### 20.1. Short Runbook for DB Failures in Auth

1. Identify scope: login, registration, reset, rehash, session, or outbox.
2. Classify errors via SQLSTATE/vendor code and pool/connection/query/commit stage; never inspect raw secrets.
3. Halt unbounded retries and shield the DB using pool caps, deadlines, and circuit breakers.
4. Never fall back to stale caches or drop peppers/MFA to keep logins alive.
5. Inspect transaction outcomes; on ambiguous commits, check operation IDs/states before retrying.
6. Check credential versions, CAS conflicts, and reset token states.
7. Reconcile sessions/revocations/epochs and outbox delivery.
8. Verify logs/traces/query logs contain no passwords, verifiers, or tokens.
9. Run synthetic smoke tests once the DB recovers.
10. Reopen traffic gradually while monitoring retries, pool waits, login latency, and auth errors.

### 20.2. Checklist

- [ ] Tests cover connection unavailable, pool exhaustion, query timeouts, and failovers.
- [ ] KDF runs outside DB transactions; no connections held during verification.
- [ ] No sessions issued when current credentials/secret versions cannot be verified per consistency policy.
- [ ] No fallback to stale caches lacking revocation guarantees.
- [ ] DB errors are classified internally; public responses hide SQL/hosts/schemas/stack traces.
- [ ] Retries apply strictly to classified transient errors, with budgets, jitter, and deadlines.
- [ ] Deadlock/serialization retries re-run entire transactions post-rollback.
- [ ] Ambiguous commits reconcile via operation state/idempotency; never blindly retry mutations.
- [ ] Registration uniqueness enforced via DB constraints and race tests.
- [ ] Rehash updates use CAS on verifier/revision/secret version.
- [ ] Password reset token consumption and verifier updates run in atomic transactions.
- [ ] Password secret version increments strictly on secret change; hash revision increments on verifier updates.
- [ ] Outbox events commit in the same transaction; consumers handle duplicates idempotently.
- [ ] Passwords/tokens/peppers are never sent to queues, outboxes, SQL logs, or telemetry.
- [ ] Sessions/revocations and credential epochs never roll back or rely on stale reads.
- [ ] DB recovery never resurrects consumed reset tokens, recovery codes, or revoked sessions.
- [ ] Tests run on production-like DB engines/drivers with fault injection at every transaction boundary.
- [ ] Uses synthetic accounts/passwords/hashes; never exports real user credentials.
- [ ] Metrics/logs never use emails, passwords, verifiers, tokens, or request IDs as labels.
- [ ] Runbooks, SLOs, alerts, and post-recovery smoke tests are in place.

**Key takeaway:** Testing database failures in password authentication must prove the system preserves **credential integrity and login-proof consistency** across connection drops, timeouts, deadlocks, constraint violations, and commit ambiguity. Run KDFs outside transactions; use CAS for rehashes; consume tokens and update/reset passwords atomically; bound retries; and reconcile operations when commit outcomes are indeterminate. When current credentials cannot be verified, fail closed with a temporary error. Never use stale caches, never drop peppers/MFA, never log secrets, and never let database recovery resurrect revoked passwords, reset tokens, or sessions.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — KDFs, salts, work factors, peppers, and rehashing.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — authentication, sessions, rate limiting, and re-authentication.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset tokens, one-time use, and password recovery.
- OWASP, [Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) — verifying privileges and sensitive transaction states.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — data not to log, event logging, and log protection.
- PostgreSQL, [Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html) — row/table locks and deadlocks.
- PostgreSQL, [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — serialization failures and isolation levels.
- PostgreSQL, [Error Codes](https://www.postgresql.org/docs/current/errcodes-appendix.html) — SQLSTATE and error classification.
- PostgreSQL, [Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html) — commits, rollbacks, and transaction boundaries.
- PostgreSQL, [INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html) — unique conflicts and atomic operations.
- Python, [PEP 249 — Python Database API Specification](https://peps.python.org/pep-0249/) — DB-API exceptions and transaction behavior.
- Google SRE, [Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) — retry storms, overload, and dependency failures.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — credential protection and authentication.
