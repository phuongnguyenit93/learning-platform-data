# Database constraint design

## 1. Why do recovery flows need database-level constraints?

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, a recovery record can authorize resetting a password, replacing MFA, or enrolling a new passkey. If this data becomes inconsistent, the system could grant access to the wrong account or allow already-consumed evidence to be reused.

Suppose two instances receive the same recovery token simultaneously. Both read `used_at IS NULL`, both verify the token, and both change the credentials. Putting `@NotNull` on a DTO or checking with a `SELECT` before writing does not eliminate this scenario. Data constraints, conditional write operations, and transactions must work together.

Database constraint design turns mandatory data rules into conditions that every write path must obey. Those write paths include APIs, expiration jobs, support tools, and migrations. Constraints prevent invalid state at the storage layer, though they do not replace risk evaluation, identity verification, or authorization.

This lesson uses PostgreSQL for illustration. The examples target high-entropy random tokens serving a defined recovery purpose. Short OTPs, backup recovery codes, and manual approvals carry additional requirements; this token model should not be copied verbatim for every kind of evidence.

After this lesson, learners can identify data invariants, choose appropriate `NOT NULL`, `CHECK`, `UNIQUE`, foreign key, and partial unique index constraints, and recognize rules that must be protected by transactions or business logic.

## 2. Write invariants before writing DDL

An invariant is something that must hold across all committed data states. It should be expressed as a testable statement rather than a vague requirement like "tokens must be secure."

| Invariant in the recovery flow | Primary mechanism | Limitations to understand |
| --- | --- | --- |
| Each account has a unique identifier within a tenant | Composite primary key | Does not check caller access permissions on its own |
| Recovery request belongs to the right account and tenant | Composite foreign key, `NOT NULL` | A query missing the tenant condition can still read wrong data |
| Token binds to the right request, account, and purpose | Composite foreign key including all fields | Does not prove the token holder is eligible to change MFA |
| Expiration timestamp is greater than creation timestamp | Single-row `CHECK` | Does not automatically transition state as the clock advances |
| `USED` token has a used timestamp and no revoked timestamp | `CHECK` linking state and timestamps | Does not prevent changing `USED` back to `ISSUED` |
| At most one `ISSUED` token per request | Partial unique index | Time-expired rows still occupy the slot until state changes |
| A request completes at most once | Receipt unique key and conditional transaction | Must share the same transaction as credential changes |
| Attempt count is non-negative and within row budget | `CHECK`, atomic updates | Does not replace per-IP, per-device, or account-wide limits |
| Successful recovery invalidates sessions per policy | Transactions, auth versioning, session checks | Constraints do not revoke already-issued JWTs |

For a "one open request per account and purpose" policy, the product semantics must also be settled. If any unauthenticated person could create a new request and cancel the old one, an attacker could continuously disrupt a victim's flow. A unique index guarantees record cardinality; re-issuance and anti-abuse policies govern when that record may be replaced.

## 3. Choosing constraint types by rule scope

### 3.1. `NOT NULL` protects required data

Fields such as `tenant_id`, `account_id`, `purpose`, `state`, `created_at`, and `expires_at` must have values. Never use empty strings in place of missing identifiers or unknown states.

In SQL, comparisons with `NULL` generally evaluate to `UNKNOWN`. PostgreSQL does not treat `UNKNOWN` as a `CHECK` violation. Thus:

```sql
attempts integer CHECK (attempts >= 0)
```

still allows `attempts = NULL`. A clearer way to express an attempt budget is:

```sql
attempts integer NOT NULL DEFAULT 0,
max_attempts integer NOT NULL,
CONSTRAINT ck_attempt_budget
    CHECK (max_attempts > 0 AND attempts BETWEEN 0 AND max_attempts)
```

This constraint protects data shape. When incrementing the counter, the `UPDATE` statement itself still needs `attempts < max_attempts` and a check on the updated row count.

### 3.2. `CHECK` protects relationships between columns of one row

Suitable rules include state value domains, timestamp ordering, and correspondence between state and timestamps. Name constraints explicitly so operational logs and error handlers can identify which rule was violated.

Do not use `CHECK` as a promise that data remains valid in real time. For example, `CHECK (expires_at > now())` does not automatically invalidate rows as time passes; it also complicates updates and data recovery. In PostgreSQL, standard `CHECK` constraints also cannot use subqueries to inspect a parent row.

The rule "token is unexpired when used" must appear in the conditions of the token-consumption write. The rule "token does not outlive its parent request" can be enforced via controlled write paths or alternative data modeling, rather than pretending a local `CHECK` solves that relationship.

### 3.3. `UNIQUE` protects against contention across transactions

The "read first, insert if absent" pattern can execute concurrently across multiple instances. `UNIQUE` is the final arbiter when two transactions attempt to create duplicate records simultaneously.

Security identifier columns should be `NOT NULL`. In PostgreSQL, a standard unique constraint allows multiple rows with `NULL` values in those columns; single-use rules should never rely on comparing absent values.

### 3.4. Foreign keys must include tenant boundaries

With only `FOREIGN KEY (account_id) REFERENCES account(account_id)`, the model can easily allow child data carrying tenant A to point to an account in tenant B, depending on how the parent key is defined. Represent the relationship using `(tenant_id, account_id)` and keep the same column order on both sides.

Foreign keys protect relational integrity. They are not an authorization mechanism: services must still derive tenant from a trusted context, check permissions, and apply tenant predicates to queries. Row-level security can complement this where appropriate, but never omit service-level checks because foreign keys exist.

## 4. An illustrative schema for recovery tokens

The model includes accounts, recovery requests, tokens, and completion receipts. `purpose` distinguishes password resets from MFA replacement or passkey re-enrollment; a token for one purpose must never automatically grant authority for another.

```mermaid
erDiagram
    ACCOUNT ||--o{ RECOVERY_REQUEST : owns
    RECOVERY_REQUEST ||--o{ RECOVERY_TOKEN : issues
    RECOVERY_REQUEST ||--o| RECOVERY_RECEIPT : completes
    RECOVERY_TOKEN ||--o| RECOVERY_RECEIPT : authorizes
```

The DDL below can be read sequentially to see how constraints interlock. This is a learning model; the password column appears only to illustrate a password reset transaction and does not depict a full production credential store.

```sql
CREATE TABLE recovery_account (
    tenant_id uuid NOT NULL,
    account_id uuid NOT NULL,
    password_hash text,
    auth_version bigint NOT NULL DEFAULT 0,
    CONSTRAINT pk_recovery_account
        PRIMARY KEY (tenant_id, account_id),
    CONSTRAINT ck_account_auth_version
        CHECK (auth_version >= 0)
);

CREATE TABLE recovery_request (
    tenant_id uuid NOT NULL,
    request_id uuid NOT NULL,
    account_id uuid NOT NULL,
    purpose text NOT NULL,
    state text NOT NULL DEFAULT 'PENDING',
    created_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    closed_at timestamptz,

    CONSTRAINT pk_recovery_request
        PRIMARY KEY (tenant_id, request_id),
    CONSTRAINT uq_request_binding
        UNIQUE (tenant_id, request_id, account_id, purpose),
    CONSTRAINT fk_request_account
        FOREIGN KEY (tenant_id, account_id)
        REFERENCES recovery_account (tenant_id, account_id)
        ON DELETE RESTRICT,
    CONSTRAINT ck_request_purpose
        CHECK (purpose IN (
            'PASSWORD_RESET', 'MFA_RESET', 'PASSKEY_REENROLL'
        )),
    CONSTRAINT ck_request_state
        CHECK (state IN (
            'PENDING', 'COMPLETED', 'CANCELLED', 'EXPIRED'
        )),
    CONSTRAINT ck_request_lifetime
        CHECK (expires_at > created_at),
    CONSTRAINT ck_request_close_time
        CHECK (closed_at IS NULL OR closed_at >= created_at),
    CONSTRAINT ck_request_state_time
        CHECK (
            (state = 'PENDING' AND closed_at IS NULL)
            OR
            (state IN ('COMPLETED', 'CANCELLED', 'EXPIRED')
                AND closed_at IS NOT NULL)
        )
);

CREATE UNIQUE INDEX uq_request_pending_scope
    ON recovery_request (tenant_id, account_id, purpose)
    WHERE state = 'PENDING';

CREATE TABLE recovery_token (
    tenant_id uuid NOT NULL,
    token_id uuid NOT NULL,
    request_id uuid NOT NULL,
    account_id uuid NOT NULL,
    purpose text NOT NULL,
    hash_key_id text NOT NULL,
    token_digest bytea NOT NULL,
    state text NOT NULL DEFAULT 'ISSUED',
    created_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    used_at timestamptz,
    revoked_at timestamptz,

    CONSTRAINT pk_recovery_token
        PRIMARY KEY (tenant_id, token_id),
    CONSTRAINT uq_token_digest
        UNIQUE (tenant_id, hash_key_id, token_digest),
    CONSTRAINT uq_token_request_binding
        UNIQUE (tenant_id, request_id, token_id),
    CONSTRAINT fk_token_request_binding
        FOREIGN KEY (tenant_id, request_id, account_id, purpose)
        REFERENCES recovery_request
            (tenant_id, request_id, account_id, purpose)
        ON DELETE RESTRICT,
    CONSTRAINT ck_token_digest_length
        CHECK (octet_length(token_digest) = 32),
    CONSTRAINT ck_token_state
        CHECK (state IN ('ISSUED', 'USED', 'REVOKED', 'EXPIRED')),
    CONSTRAINT ck_token_lifetime
        CHECK (expires_at > created_at),
    CONSTRAINT ck_token_used_time
        CHECK (used_at IS NULL OR used_at >= created_at),
    CONSTRAINT ck_token_revoked_time
        CHECK (revoked_at IS NULL OR revoked_at >= created_at),
    CONSTRAINT ck_token_state_time
        CHECK (
            (state IN ('ISSUED', 'EXPIRED')
                AND used_at IS NULL AND revoked_at IS NULL)
            OR
            (state = 'USED'
                AND used_at IS NOT NULL AND revoked_at IS NULL)
            OR
            (state = 'REVOKED'
                AND used_at IS NULL AND revoked_at IS NOT NULL)
        )
);

CREATE UNIQUE INDEX uq_token_issued_per_request
    ON recovery_token (tenant_id, request_id)
    WHERE state = 'ISSUED';

CREATE TABLE recovery_receipt (
    tenant_id uuid NOT NULL,
    request_id uuid NOT NULL,
    token_id uuid NOT NULL,
    completed_at timestamptz NOT NULL,
    CONSTRAINT pk_recovery_receipt
        PRIMARY KEY (tenant_id, request_id),
    CONSTRAINT uq_receipt_token
        UNIQUE (tenant_id, token_id),
    CONSTRAINT fk_receipt_request
        FOREIGN KEY (tenant_id, request_id)
        REFERENCES recovery_request (tenant_id, request_id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_receipt_token_binding
        FOREIGN KEY (tenant_id, request_id, token_id)
        REFERENCES recovery_token (tenant_id, request_id, token_id)
        ON DELETE RESTRICT
);
```

### 4.1. Why repeat `account_id` and `purpose` on tokens?

In this example, these columns allow the consumption operation to match the scope explicitly. The repetition is protected by a composite foreign key; a token cannot be attached to a request with the right ID but the wrong account or wrong purpose.

One could normalize by storing only `request_id` on the token and always joining to the request. Both options can be valid. The key is avoiding un-constrained duplicate columns while trusting they match.

`uq_token_request_binding` provides the exact unique key referenced by the receipt. If the receipt had only two independent foreign keys to request and token, both objects could exist yet belong to different requests. The receipt's composite foreign key blocks that mismatch.

### 4.2. Digest is not the raw token

The example assumes `token_digest` is the HMAC-SHA-256 of a random token, with keys managed outside the database. `hash_key_id` only identifies the key to support rotation; it contains no secret. The 32-byte length is a property of this representation, not a universal rule for all token algorithms.

Another option for sufficiently strong random tokens is storing an unkeyed cryptographic digest, after assessing the threat model. HMAC separates candidate verification from someone holding only a database copy, provided the key is genuinely protected separately. Neither approach compensates for tokens generated from weak randomness.

Short OTPs have a small value space, so an ordinary digest cannot be considered sufficient protection against offline guessing. They also require proper secret locking, attempt budgets, and short lifetimes. Never store raw recovery tokens, OTPs, or recovery codes in logs, receipts, or error messages.

A unique digest mainly prevents duplicate records and provides a clean lookup key. It does not prove that the token has good entropy or is single-use. Upon key rotation, the same raw token can yield a different digest; issuance must generate fresh tokens and never rely on unique digests to detect all secret reuse.

## 5. Valid row shape does not mean valid state transitions

The schema's `CHECK` constraints guarantee that `USED` goes with `used_at` and `REVOKED` goes with `revoked_at`. They do not compare a new row against its previous state. A database role with arbitrary `UPDATE` privileges could still reset a `USED` token back to `ISSUED` by clearing the corresponding timestamp.

The desired flow is:

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> USED: Successful consume
    ISSUED --> REVOKED: Revoke or reissue
    ISSUED --> EXPIRED: Job closes expired token
    USED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
```

Three additional enforcement layers exist:

1. Repositories or stored procedures permit transitions only from the specified source state via `WHERE state = 'ISSUED'`.
2. Database permissions restrict write paths; support tools do not run with an account capable of arbitrarily modifying any row.
3. When multiple independent write paths exist, triggers can inspect `OLD` and `NEW` to block reopening terminal states or altering binding columns. Triggers must be designed and tested as real business logic.

Similarly, foreign keys do not force a `COMPLETED` request to have a receipt, nor does a receipt automatically force the token to `USED`. In this model, the completion transaction and controlled write permissions protect those cross-table relationships. If protection against arbitrary SQL from multiple writers is needed, add database mechanisms rather than claiming existing constraints cover everything.

## 6. Single-use tokens require a consumption transaction

### 6.1. Define the decision point and lock order

A simple convention in the illustrative model is that all reissuance, cancellation, and completion operations lock the account first, then lock the request. Token operations execute after acquiring these locks. Consistent ordering reduces deadlocks and serializes credential changes for the same account.

Before the write transaction, the service verifies the incoming token, required identity evidence, risk assessment, and prepares the password hash using a password-hashing algorithm. Never hold database locks while calling external verification services or waiting for user input. If verification results can expire or be revoked, re-check decision validity before applying changes.

When starting the transaction, lock the exact account and request resolved from trusted data:

```sql
BEGIN;

SELECT account_id
FROM recovery_account
WHERE tenant_id = :tenant_id
  AND account_id = :account_id
FOR UPDATE;

SELECT request_id
FROM recovery_request
WHERE tenant_id = :tenant_id
  AND request_id = :request_id
  AND account_id = :account_id
  AND purpose = 'PASSWORD_RESET'
FOR UPDATE;
```

`:name` placeholders are data-access bind parameters, not syntax executed directly in all SQL clients. Each locking query must find exactly one row; otherwise, the service rolls back and returns a failure per the API contract.

### 6.2. Consume token and create receipt conditionally

The next statement runs after locks are acquired. In PostgreSQL, `statement_timestamp()` provides the start time of this statement, unlike `now()` which reflects transaction start time. Separating the check statement from lock acquisition avoids using a timestamp from when the transaction began long ago.

```sql
WITH consumed AS (
    UPDATE recovery_token AS t
    SET state = 'USED',
        used_at = statement_timestamp()
    WHERE t.tenant_id = :tenant_id
      AND t.token_id = :token_id
      AND t.request_id = :request_id
      AND t.account_id = :account_id
      AND t.purpose = 'PASSWORD_RESET'
      AND t.hash_key_id = :hash_key_id
      AND t.token_digest = :token_digest
      AND t.state = 'ISSUED'
      AND t.expires_at > statement_timestamp()
      AND EXISTS (
          SELECT 1
          FROM recovery_request AS r
          WHERE r.tenant_id = t.tenant_id
            AND r.request_id = t.request_id
            AND r.account_id = t.account_id
            AND r.purpose = t.purpose
            AND r.state = 'PENDING'
            AND r.expires_at > statement_timestamp()
      )
    RETURNING t.tenant_id, t.request_id, t.token_id
), completed AS (
    UPDATE recovery_request AS r
    SET state = 'COMPLETED',
        closed_at = statement_timestamp()
    FROM consumed AS c
    WHERE r.tenant_id = c.tenant_id
      AND r.request_id = c.request_id
      AND r.state = 'PENDING'
      AND r.expires_at > statement_timestamp()
    RETURNING r.tenant_id, r.request_id
)
INSERT INTO recovery_receipt (
    tenant_id, request_id, token_id, completed_at
)
SELECT c.tenant_id, c.request_id, c.token_id,
       statement_timestamp()
FROM consumed AS c
JOIN completed AS r
  ON r.tenant_id = c.tenant_id
 AND r.request_id = c.request_id
RETURNING request_id;
```

The application must require exactly one returned row. Zero rows means the usage conditions were not satisfied; it must roll back and not proceed to change the password. Any constraint violation or later-step error also rolls back the entire transaction.

Once a receipt is created, apply the password change in the same transaction:

```sql
UPDATE recovery_account
SET password_hash = :new_password_hash,
    auth_version = auth_version + 1
WHERE tenant_id = :tenant_id
  AND account_id = :account_id;

-- Service requires UPDATE of exactly one row.
-- Write required audit/outbox events in the same transaction.

COMMIT;
```

`new_password_hash` must be generated from a policy-checked password using an appropriate password hashing function; never use a token digest in place of password hashing. If the update does not affect exactly one row or a mandatory audit write fails, the service rolls back before commit.

When two consumption requests run concurrently, the second waits for the account lock. After the first commits, the second's conditional statement no longer finds an `ISSUED` token and `PENDING` request. If the first rolls back, the subsequent attempt can proceed while conditions remain valid.

The expiration rule in the example is "unexpired when the consumption statement starts after lock acquisition." It does not promise that commit time always precedes `expires_at`. Keep transactions short, set reasonable timeouts, and define the decision point explicitly in policy. If any token write path ignores the lock order, lock wait times and check timestamps must be re-analyzed.

### 6.3. Sessions and other credentials

Incrementing `auth_version` works only if the authentication mechanism actually compares the version in the session or token against the current version, with a cache policy meeting revocation requirements. A JWT checked solely for signature and expiration is not invalidated just because the database updated a version column.

For `MFA_RESET` or `PASSKEY_REENROLL`, preserve the same atomic consumption principle while substituting the purpose-appropriate operation. Passkey recovery is typically verifying identity and registering a new credential, not retrieving a lost private key from the database. Never let a password-reset token become MFA-deletion authority by changing an API purpose parameter.

If credentials, sessions, and recovery live in separate databases, a local transaction cannot span all changes. A clear coordination protocol is needed, such as a scoped recovery grant, outbox, idempotent handling, and confirmed completion state. Do not mark recovery complete and leave session revocation as an untracked task.

## 7. Partial unique indexes and the expiration problem

The index `uq_token_issued_per_request` enforces "one token in state `ISSUED` per request." It does not directly enforce "one clock-unexpired token." A token past `expires_at` that has not yet been updated by a job can still hold state `ISSUED`.

Do not design partial indexes based on dynamic conditions such as:

```sql
-- Incorrect design for PostgreSQL:
-- CREATE UNIQUE INDEX ... WHERE expires_at > now();
```

Index predicates must satisfy PostgreSQL's immutability requirements; moreover, the passage of time does not trigger row updates to change index membership.

When reissuing a token for the same request, the transaction must lock the same account and request, verify the request is open and unexpired, transition the old `ISSUED` token to `REVOKED`, and insert the new token. Revocation and insertion belong in the same transaction: if insertion fails, revocation rolls back too. Never delete history just to avoid a unique violation.

If a request has expired while still `PENDING`, close the old request per policy and handle old tokens before opening a new request. Cleanup jobs keep operations tidy; token acceptance decisions must always check `expires_at` on both token and request so a lagging job never allows expired tokens to be reused.

Do not automatically extend the request's `expires_at` on every resend. Doing so can turn an intended short-lived request into persistent recovery authority.

## 8. Constraints for attempt budgets and anti-abuse

If adding `attempts` and `max_attempts` for challenges, use atomic updates:

```sql
UPDATE recovery_challenge
SET attempts = attempts + 1
WHERE tenant_id = :tenant_id
  AND challenge_id = :challenge_id
  AND state = 'OPEN'
  AND expires_at > statement_timestamp()
  AND attempts < max_attempts
RETURNING attempts, max_attempts;
```

`recovery_challenge` is a hypothetical table specific to this example, not included in the token DDL above. A returned row indicates that one attempt has been reserved from the budget. No returned row means verification must not proceed. If verification fails and the entire transaction rolls back, the increment disappears too; design transaction boundaries so a failed attempt is genuinely recorded.

CHECK `attempts <= max_attempts` acts as a final guardrail preventing data from exceeding the limit. The condition inside `UPDATE` handles concurrency without relying on a previously read counter.

A per-challenge budget does not prevent creating new challenges repeatedly. Anti-abuse also requires limits by account, tenant, network, device, or risk signals; policy must not allow unauthenticated requests to lock out a victim's account. Local constraints cannot replace these controls.

## 9. Receipts, idempotency, and retries do not mean the same thing

The receipt's primary key `(tenant_id, request_id)` prevents recording two completions for a single request. It helps during retries or multi-instance execution, but it does not automatically make an API idempotent or prevent sending two emails if sending happens outside the transaction.

If the client loses connectivity after commit, the used token must still be treated as consumed. Never accept the token again to perform another change or issue a new session. The API may return the outcome of the completed operation when backed by appropriate authentication and idempotency binding.

With a dedicated idempotency key, uniqueness scope usually must include tenant, authenticated identity or context, and operation type. Store a fingerprint of the action payload to detect the same key with a different request. For secret or low-entropy data, the fingerprint also needs proper protection; never log passwords or raw tokens for comparison convenience.

When using an outbox to send recovery-completed notifications, assign a unique event identifier per completion. Consumers must still handle duplicates safely. A unique event does not guarantee the email recipient sees only one message across all network failure modes.

## 10. Mapping constraint errors without leaking account information

Naming constraints helps distinguish expected business conflicts from programming bugs. For example, a violation of `uq_request_pending_scope` may mean another request just opened the same scope; a violation of `fk_token_request_binding` typically indicates invalid binding data or a flawed write path.

In PostgreSQL, common error classes include:

| SQLSTATE | Meaning | Service handling |
| --- | --- | --- |
| `23505` | Unique violation | Identify constraint, roll back, handle conflict per policy |
| `23503` | Foreign key violation | Roll back, log internal event, inspect binding or data lifecycle |
| `23514` | Check violation | Roll back, investigate invalid value or state transition |
| `23502` | Not-null violation | Roll back, fix write path missing required data |
| `40001` | Serialization failure | Re-run entire transaction when retry contract permits |
| `40P01` | Deadlock detected | Roll back, bounded retry, and review lock ordering |

After an SQL error aborts a transaction, do not keep issuing writes as if nothing failed. The transaction layer must roll back or use an explicitly designed savepoint. Never retry `23505` indefinitely, and never drop constraints just to let requests pass.

HTTP responses must not expose table names, constraint names, or differences that let callers infer whether an account exists. Recovery initiation endpoints normally return uniform responses per anti-enumeration policy. Token-consuming endpoints also need a consistent error contract. Internal logs use correlation IDs and classified error codes, never logging URLs containing tokens or sensitive bind values.

## 11. Data deletion, immutability, and audit trails

The illustrative schema uses `ON DELETE RESTRICT` so deleting an account or request does not silently cascade away related history. This requires a clearly ordered purge process; it does not mean storing identity evidence or personal data indefinitely.

Retention design must separate data supporting active decisions, minimal receipts for replay/deduplication, and audit data required by the system. Once retention ends, delete or minimize data per policy. Sensitive identity evidence should be separated from token tables, given restricted access, and have its own retention period.

Binding fields such as tenant, account, request, purpose, and digest should generally be immutable after issuance. Foreign keys only require new values to point to valid objects; they do not enforce historical immutability on their own. Column permissions, procedures, or triggers can enforce this requirement.

Never reuse an old request by resetting its state and overwriting its digest. Every new recovery cycle needs a new identifier, both reducing confusion and preserving event trails.

## 12. Adding constraints to existing data

When a system already holds data, adding constraints can fail due to invalid history or cause long lock waits. Deployment should begin with diagnostic queries: duplicate open requests, orphaned tokens, tenant mismatches, out-of-order timestamps, and states missing corresponding timestamps.

After classifying each data group, repair under control or quarantine invalid records. Never blindly keep the latest token and delete the rest, as that may invalidate legitimate flows or destroy necessary evidence.

In PostgreSQL, certain `CHECK` and foreign key constraints can be added with `NOT VALID`, followed by `VALIDATE CONSTRAINT` after historical data is cleaned. This separates enforcing the constraint on new writes from scanning old data, rather than permanently bypassing validation.

For unique indexes, plan separately. `CREATE UNIQUE INDEX CONCURRENTLY` reduces write disruption compared to standard creation, yet it still incurs overhead, can fail, and cannot run inside a normal transaction block. Partial unique indexes remain indexes with their predicates; do not mechanically try to attach every index as a unique constraint.

Rollouts should coordinate application versions with schema changes: handle expected constraint errors, migrate write paths to the new rules, validate data, and only then remove legacy compatibility logic. Never treat adding constraints successfully on an empty environment as proof of a safe production migration.

## 13. Scenarios for evaluating the design

The following table lists verification scenarios when implementing the model in an application. Including them in this lesson does not imply the SQL examples were executed against a live production system.

| Scenario | Expected outcome | Responsible mechanism |
| --- | --- | --- |
| Insert token in tenant A pointing to request only in tenant B | Rejected | Composite foreign key |
| Token uses right request ID but different purpose | Rejected | Foreign key including purpose |
| Insert `USED` token with null `used_at` | Rejected | `ck_token_state_time` |
| Insert two `ISSUED` tokens for the same request | Only one row commits | Partial unique index |
| Two transactions concurrently complete one request | Only one credential change commits | Lock order, conditional update, receipt, and transaction |
| Token still `ISSUED` but past expiration | Cannot be consumed | Time condition in write operation |
| Token unexpired but parent request expired | Cannot be consumed | Request expiration check |
| Credential update fails after receipt creation | Token, request, and receipt all roll back | Same local transaction |
| Resubmit used token with a different password | No new change performed | State condition and replay policy |
| Arbitrary SQL reopens `USED` token | Must be blocked if DB-level immutability required | Write privileges, procedures, or additional triggers |
| Increment `auth_version` while JWT ignores version | Session may remain usable | Missing revocation enforcement in auth layer |

Concurrency tests require multiple real connections and explicit synchronization points. Sequential tests alone cannot prove race-condition handling. Beyond the happy path, inject failures between steps to verify rollback, especially after token state changes but before commit.

## 14. Common design mistakes

| Mistake | Consequence in account recovery | Remediation |
| --- | --- | --- |
| Checking `exists` in Java only before insert | Two instances can both create rows | Add properly scoped unique constraint |
| Foreign key on ID only, omitting tenant | Data can cross tenant boundaries | Use composite keys and enforce query predicates |
| Assuming `CHECK` re-evaluates as time passes | Expired tokens continue to be accepted | Check expiration during consumption |
| `SELECT` token then unconditional `UPDATE` | Two requests both observe unused token | Use conditional updates and transactions |
| Commit token first, change credential later | Token may be lost while account stays unrecovered | Combine in local transaction or explicit coordination protocol |
| Using `ON CONFLICT DO NOTHING` and still returning success | Hides that receipt or action was not created | Check affected row count and conflict meaning |
| Treating unique digest as single-use guarantee | Token can still be replayed | State, atomic operation, and purpose binding |
| Deleting old rows to bypass unique violation | Loses audit trail, complicates incident investigation | Close or revoke per lifecycle |
| Catching all constraint errors as HTTP 500 with SQL | Leaks schema structure or sensitive data | Classify errors internally, return controlled responses |

A sound design puts existence and data-shape rules into constraints, places recovery-authority consumption into conditional writes, and binds credential changes and session controls within consistent boundaries. When reading a schema, learners must be able to point out which invariants the database already protects and which still depend on write paths, risk policy, or authentication enforcement.
