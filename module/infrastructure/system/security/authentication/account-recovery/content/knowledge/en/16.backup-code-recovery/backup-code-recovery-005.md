# Backup code consumption — Consuming backup codes exactly once

Within the **Backup Code Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, backup code consumption is the step that transitions a valid secret into proof that has been used. This step sits between request verification and granting permission to continue recovery when a user loses their password, MFA, passkey, or authentication device.

Matching a code against stored data is not sufficient to declare success. The system must ensure the code belongs to the right account, the right active code set, a valid request, and has never been successfully used before. Marking a code as used must be tied to a durable recovery outcome, even when multiple servers process requests concurrently or the network connection drops.

## 1. Objectives and terminology

After this lesson, you will be able to:

- Distinguish between code verification, code consumption, and recovery grant issuance.
- Design single-use operations, prevent replay, and handle concurrent requests.
- Choose verifier storage approaches matched to the randomness of the codes.
- Define transaction boundaries across codes, recovery attempts, temporary grants, and notifications.
- Handle retries, commit failures, code set replacement, and post-recovery session controls.

A **backup code** is a pre-issued fallback secret for users to store and use when regular authentication methods are no longer available. This lesson uses a model of a set containing multiple independent codes; each code can be successfully used only once.

**Consumption** is the authoritative state transition from available to used. A user clicking a button, the UI hiding a code, or the server computing a matching digest does not yet constitute successful consumption.

A **recovery attempt** is a stateful server-side recovery request: target account, purpose, expiration, completed proof, and binding to the initiating browser.

A **recovery grant** is a temporary privilege permitting a specific recovery step. A grant may be a server-side record paired with a random token; it is not automatically a full login session.

NIST describes look-up secrets as single-use secrets and explicitly notes they are not phishing-resistant. Therefore, blocking replay after use does not prevent an attacker from relaying an unused code in real time. [NIST SP 800-63B-4, Section 3.1.2](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#look-up-secrets).

## 2. Define which proof a code is allowed to replace

The exact same entered code can lead to very different privileges. Policy must define those privileges before implementing the endpoint.

| Scenario | Proof and context to check | Outcome in the illustrative design |
| --- | --- | --- |
| Still has password, lost TOTP app | Password was recently verified in the right attempt; code is valid | Permission to proceed with replacing the lost factor per policy |
| Lost passkey, still has another registered independent method | Remaining method and code if policy requires that combination | Controlled enrollment flow for replacement method |
| Forgot password, still has another authentication method | Proof completed per password reset policy | Time-bounded permission to change password |
| Lost all authentication methods | Evaluate separate recovery options and required assurance level | May require additional proof or identity verification |
| Suspected code set exposure | Incident handling, risk assessment, and revocation | Do not continue trusting remaining codes merely because they are unused |

An entered email address is only routing information; a familiar IP and matching User-Agent are only risk signals. They do not by themselves prove account ownership.

Two codes from the same set also do not automatically constitute two independent recovery methods: both could have been stolen from the same file. When applying NIST for accounts with maximum authentication level AAL2, check the prescribed recovery combinations rather than deriving assurance from the number of entered codes. [NIST SP 800-63B-4, Section 4.2.2](https://pages.nist.gov/800-63-4/sp800-63b/events/#recovery-requirements-by-ialaal).

## 3. Invariants to preserve

1. **Proper scope:** look up codes only within the account and code set that the server determines from a valid attempt.
2. **At most one success:** a single code is associated with at most one committed consumption outcome.
3. **Do not lose a code on rejected requests:** wrong codes, binding mismatches, or missing proof must not forfeit a valid code.
4. **Do not grant privileges before commit:** return tokens or elevate privileges only after the consumption transaction succeeds.
5. **Durable outcome:** a used code is linked to its corresponding attempt and grant, not merely to a log line.
6. **No resurrection:** retries, email delivery failures, or manual support must never reset `used_at` back to `NULL`.
7. **Effective revocation:** wherever a grant is used, check current state rather than trusting only a prior verification.

The core invariant can be expressed as:

~~~text
For each backup_code_id:
  number of recovery grants initialized from committed consumptions <= 1
~~~

A single grant may permit multiple operations within the recovery scope, such as creating a challenge and verifying a new authenticator. That does not mean consuming the code multiple times. Still, the final credential change operation needs an atomic state transition to avoid executing twice.

## 4. State models

### 4.1. Code states

~~~mermaid
stateDiagram-v2
    [*] --> AVAILABLE: Issue code and activate set
    AVAILABLE --> CONSUMED: Consumed and committed successfully
    AVAILABLE --> REVOKED: Revoked or code set replaced
    AVAILABLE --> EXPIRED: Expired if expiration policy exists
    CONSUMED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
~~~

Entering a wrong code does not change code state; it increments the attempt or account failure counter. A transaction that updated `used_at` and rolled back has not created a durable `CONSUMED` state.

There is no `CONSUMED → AVAILABLE` transition. When new codes are needed, the system issues new random secrets through an authorized flow.

### 4.2. Attempt and grant states

~~~text
Attempt:
  PENDING -> CONSUMED
  PENDING -> EXPIRED or CANCELLED

Grant:
  ACTIVE -> COMPLETED
  ACTIVE -> EXPIRED or REVOKED
~~~

`Attempt.CONSUMED` here means the attempt has received a grant and cannot be exchanged for another code. It does not assert that the account has finished recovery.

Attempts and grants have separate expirations. For example, a 10-minute attempt TTL and a 5-minute grant TTL are illustrative product choices, not universal mandatory timeouts. Offline-stored codes can have a longer lifecycle; do not copy password-reset token lifetimes to backup codes without analyzing requirements.

## 5. From input to verifier

### 5.1. Bounded normalization

Suppose each code is generated from **16 cryptographic random bytes**, represented as 32 hex characters and displayed in groups of four. This is an illustrative 128-bit entropy design choice, not a formatting requirement for every system.

~~~text
Illustrative example, not a code for use:
A71C-2D90-4F86-B3E1-C802-9A6D-51F0-7B24

Canonical form:
A71C2D904F86B3E1C8029A6D51F07B24
~~~

Rules at issuance and usage must match:

- Limit input length before processing, e.g., at most 64 characters.
- Strip only ASCII hyphens and ASCII spaces if the UI announces support for them.
- Convert `a..f` to `A..F`; preserve `0..9`.
- Reject any other characters, including full-width characters, Unicode dashes, and invisible characters.
- After normalization, there must be exactly 32 hex characters.

Never use a rule like "strip all non-alphanumeric characters," because it can collapse many invalid inputs into the same secret.

The Java snippet below applies only to the chosen hex format:

~~~java
static String canonicalizeBackupCode(String input) {
    if (input == null || input.length() > 64) {
        throw new IllegalArgumentException("Invalid backup code format");
    }

    StringBuilder canonical = new StringBuilder(32);
    for (int i = 0; i < input.length(); i++) {
        char c = input.charAt(i);
        if (c == '-' || c == ' ') {
            continue;
        }
        if (c >= 'a' && c <= 'f') {
            c = (char) (c - ('a' - 'A'));
        }
        if (!((c >= '0' && c <= '9') || (c >= 'A' && c <= 'F'))) {
            throw new IllegalArgumentException("Invalid backup code format");
        }
        canonical.append(c);
    }

    if (canonical.length() != 32) {
        throw new IllegalArgumentException("Invalid backup code format");
    }
    return canonical.toString();
}
~~~

Never echo the code back in error messages. Java `String` offers no guarantee of wiping secrets from memory; minimize retention time and avoid unnecessary copies. Never put input values into exceptions, logs, or traces.

### 5.2. Store verifiers instead of plaintext codes

For the 128-bit random codes in this example, a verifier can be designed as:

~~~text
digest = HMAC-SHA-256(
  server_key[key_id],
  encode_with_lengths("backup-code/v1", user_id, set_id, canonical_code)
)
~~~

`encode_with_lengths` encodes fields with explicit lengths or structure; never concatenate strings arbitrarily using delimiters that could appear inside the data. `user_id` and `set_id` come from server state. The HMAC key is protected separately from the database, such as via an access-controlled key store.

This is an illustrative approach for high-entropy codes. String length alone does not prove entropy: 32 characters derived from a birth date are still weak. For low-entropy look-up secrets, never replace a salted password hash with fast SHA-256 or HMAC and assume offline guessing resistance is met. NIST specifies additional storage requirements for look-up secrets below the strength threshold described in its guidance. [NIST SP 800-63B-4, Section 3.1.2.2](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#look-up-secret-verifiers).

If using a salted password hash for a short code set, the small candidate set within the right account can be checked. Once a match is found, consumption must still happen via a conditional update on that record. Never build an unkeyed fast-hash index for low-entropy codes if that index would allow enumerating the entire code space upon database leakage.

`key_id` is the server-side key version. Because plaintext is not kept, HMAC digests for all unused codes generally cannot be recomputed during key rotation. Either retain old keys during a controlled transition period or revoke and issue a new set. If the required key cannot be retrieved, treat it as a transient error; never bypass verification.

## 6. Data model

The following tables represent a logical model, not a complete migration to copy into production.

| Entity | Key fields | Role |
| --- | --- | --- |
| `account_security` | `user_id`, `enabled`, `current_backup_set_id`, `credential_epoch` | Security state and shared lock anchor |
| `backup_code` | `id`, `user_id`, `set_id`, `key_id`, `code_digest`, `used_at`, `revoked_at`, `expires_at`, `consumed_attempt_id` | Verifier and code lifecycle |
| `recovery_attempt` | `id`, `user_id`, `purpose`, `state`, `browser_binding_digest`, `expires_at`, `primary_verified_at`, `grant_id` | Request context and proof |
| `recovery_grant` | `id`, `user_id`, `attempt_id`, `backup_code_id`, `token_digest`, `purpose`, `credential_epoch`, `expires_at`, `state` | Temporary recovery privilege |
| `security_outbox` | `event_id`, `event_type`, `aggregate_id`, `payload`, `created_at` | Durable events for notifications |

Example unique constraints:

~~~sql
-- SQL snippets in this lesson use PostgreSQL.
CREATE UNIQUE INDEX uq_backup_code_verifier
    ON backup_code (user_id, set_id, key_id, code_digest);

CREATE UNIQUE INDEX uq_grant_per_attempt
    ON recovery_grant (attempt_id);

CREATE UNIQUE INDEX uq_grant_per_backup_code
    ON recovery_grant (backup_code_id);
~~~

Add appropriate primary keys, foreign keys, and NOT NULL columns. The code, attempt, and grant must belong to the same account; composite foreign keys or an equivalent controlled write path can enforce this. These indices do not by themselves authenticate the request sender.

`used_at` differs from `revoked_at`: a validly used code differs from a revoked code. Keeping separate states aids investigation without storing plaintext codes.

`credential_epoch` is an application-managed authentication state version. The grant records the version at issuance; grant-consuming endpoints compare it with the current version to reject stale privileges after security changes that policy dictates should invalidate grants.

## 7. Why read-then-write can consume a code twice

The following pseudocode is vulnerable without proper concurrency control:

~~~java
BackupCode code = repository.findMatching(userId, digest);
if (code != null && code.usedAt() == null) {
    grantAccess();
    repository.markUsed(code.id());
}
~~~

Two instances can both observe an unused code:

| Time | Request A | Request B |
| --- | --- | --- |
| 1 | Reads `used_at = NULL` | |
| 2 | | Reads `used_at = NULL` |
| 3 | Grants access | |
| 4 | | Grants access |
| 5 | Marks as used | Marks as used |

The database ends up with a single `used_at` timestamp, yet the system granted access twice. Checking only the final database state misses this bug.

`synchronized` inside a single JVM protects only threads within that instance. Disabling a browser button or flagging in cache also fails to provide system-wide single-use guarantees.

The decision must rely on a conditional update at the authoritative data store:

~~~sql
UPDATE backup_code
SET used_at = clock_timestamp(),
    consumed_attempt_id = :attempt_id
WHERE user_id = :server_user_id
  AND set_id = :current_set_id
  AND key_id = :key_id
  AND code_digest = :digest
  AND used_at IS NULL
  AND revoked_at IS NULL
  AND (expires_at IS NULL OR expires_at > clock_timestamp())
RETURNING id;
~~~

**Exactly one row** must be returned to proceed. Zero rows means no grant is issued; multiple rows violate invariants and must trigger rollback.

Under PostgreSQL `READ COMMITTED`, concurrent updates on the same row wait; once the earlier transaction commits, the `WHERE` predicate is re-evaluated against the new row version. Thus, `used_at IS NULL` blocks the second use. For other databases or isolation levels, verify locking semantics and retryable errors. [PostgreSQL 18: Read Committed](https://www.postgresql.org/docs/18/transaction-iso.html#XACT-READ-COMMITTED).

This statement solves contention on a single code row. It does not by itself resolve races against set replacement or account locking residing in other rows.

## 8. Binding code consumption and recovery grant in one transaction

### 8.1. Preparing the request

1. Receive request over HTTPS, validate size and format.
2. Resolve the attempt from server context; never trust client-supplied `user_id`, `purpose`, or `set_id`.
3. Verify browser binding, CSRF protection when using cookies, and policy-required proof.
4. Enforce attempt limits before expensive work.
5. Generate an independent grant token via CSPRNG, e.g., 32 random bytes. Prepare its digest for storage; return the plaintext token only after commit.

The backup code and grant token are two distinct secrets. Never use the backup code itself as the recovery flow cookie.

Preliminary checks reduce load, yet state can change while waiting on locks. Mutable security conditions must be re-verified inside the transaction.

### 8.2. Lock ordering

Example consistent ordering:

~~~text
account_security -> recovery_attempt -> backup_code -> recovery_grant
~~~

Every code path for set replacement, account locking, attempt cancellation, and related privilege revocation must follow a compatible convention. If only the consumption endpoint locks the account while set replacement skips the lock, a race condition remains.

Account-level locking serializes recovery actions for the same account. This is an explainable trade-off for a rare flow; bound lock wait timeouts and avoid calling email, HTTP, or slow services while holding locks.

### 8.3. PostgreSQL transaction skeleton

Parameters `:server_*` and `:locked_*` come from trusted context or locked rows. `ASSERT` comments denote conditions the application **must check and roll back on failure**, not runnable PostgreSQL syntax.

~~~sql
BEGIN;

SELECT user_id, enabled, current_backup_set_id, credential_epoch
FROM account_security
WHERE user_id = :server_user_id
FOR UPDATE;

-- ASSERT: exactly one account, enabled = true,
-- and an active current backup code set exists.

SELECT id, user_id, purpose, state, expires_at,
       browser_binding_digest, primary_verified_at
FROM recovery_attempt
WHERE id = :attempt_id
  AND user_id = :server_user_id
FOR UPDATE;

-- ASSERT after acquiring lock:
-- state = 'PENDING'; binding matches; purpose is permitted;
-- proof is still fresh enough; attempt is not cancelled or expired.

-- Compute code_digest using the newly read set and matching key version.
-- Key material may be prepared before the transaction, but reconfirm
-- the code set and key version after acquiring row locks.

UPDATE backup_code
SET used_at = clock_timestamp(),
    consumed_attempt_id = :attempt_id
WHERE user_id = :server_user_id
  AND set_id = :locked_set_id
  AND key_id = :locked_key_id
  AND code_digest = :code_digest
  AND used_at IS NULL
  AND revoked_at IS NULL
  AND (expires_at IS NULL OR expires_at > clock_timestamp())
RETURNING id;

-- ASSERT: exactly one row; capture id as :consumed_code_id.
-- Recheck attempt deadline right before the decision step
-- if waiting or processing could have passed the deadline.

INSERT INTO recovery_grant (
    id, user_id, attempt_id, backup_code_id, token_digest,
    purpose, credential_epoch, expires_at, state
) VALUES (
    :grant_id, :server_user_id, :attempt_id, :consumed_code_id,
    :grant_token_digest, :server_allowed_purpose,
    :locked_credential_epoch,
    clock_timestamp() + interval '5 minutes', 'ACTIVE'
);

UPDATE recovery_attempt
SET state = 'CONSUMED', grant_id = :grant_id
WHERE id = :attempt_id
  AND user_id = :server_user_id
  AND state = 'PENDING';

-- ASSERT: exactly one row updated.

INSERT INTO security_outbox (
    event_id, event_type, aggregate_id, payload, created_at
) VALUES (
    :event_id, 'BACKUP_CODE_CONSUMED', :server_user_id,
    :metadata_without_secrets, clock_timestamp()
);

COMMIT;
~~~

Code expiration is checked at consumption time. The attempt deadline must be checked against current database time after acquiring locks and close to the decision step; do not use a stale timestamp captured at request start. If policy requires an overall deadline through transaction completion, define that condition explicitly.

Only after `COMMIT` is confirmed successful should the API return the grant token or set cookies. If any step rolls back, neither the code nor the grant is persisted. Token-consuming endpoints must still validate against the committed grant record.

The code set and epoch are read from locked rows; never make decisions from stale read-replica data. With an ORM, verify that the generated SQL actually contains the predicates, checks affected row counts, and executes inside the same transaction; a transaction annotation alone does not fix a broken read-then-write algorithm.

### 8.4. Successful execution flow

~~~mermaid
sequenceDiagram
    actor U as User
    participant A as Recovery API
    participant D as Authoritative database
    participant W as Outbox worker
    U->>A: Submit code within bound attempt
    A->>A: Check input, proof, and attempt limits
    A->>D: BEGIN, lock account and attempt
    A->>D: UPDATE available code
    D-->>A: One code_id
    A->>D: INSERT grant, close attempt, INSERT outbox
    A->>D: COMMIT
    D-->>A: Commit succeeded
    A-->>U: Scoped recovery privilege
    W->>D: Read committed event
    W-->>U: Notify via registered channel
~~~

Atomic updates ensure a code is never consumed twice. Transactions keep code and grant outcomes consistent. Outbox patterns hand off post-commit work durably. Three mechanisms solve three distinct problems.

## 9. Retries and uncertain commit outcomes

| Incident | Possible state | Appropriate behavior |
| --- | --- | --- |
| API crashes before commit | Transaction rolls back | Can retry after checking status |
| Grant creation fails after code update | Entire transaction rolls back | Never leave `used_at` committed alone |
| Commit succeeds but response is lost | Code used, grant exists; client may lack token | Check outcome via trusted attempt |
| Code resubmitted in another attempt | Code already used | Do not create a second grant |
| Notification delivery fails | Code and grant remain committed | Retry outbox; never reopen the code |
| Connection drops during commit | API does not know commit vs. rollback | Reconcile against authoritative database |

### 9.1. Simple option: do not replay old tokens

The transaction example above does not store responses for replay. If the response containing the token is lost, the stored digest does not allow reconstructing the plaintext token. The product must either accept this limitation or provide a deliberately designed continuation mechanism, such as strongly bound session resumption; another option is using a remaining code with a new attempt per policy.

Never resolve this by handing out grants to anyone who knows an already-used code, and never reset `used_at`.

### 9.2. If idempotency is required

A mechanism returning the outcome for the same request needs a concrete contract:

- The idempotency key is bound to the attempt and verified browser secret; the key alone grants no privilege.
- Payload fingerprinting must not create an extra code-guessing oracle. Same key with a different payload is rejected.
- The outcome references the same grant, creates no new grant, and consumes no other code.
- If plaintext tokens must be returned again, explicitly design encrypted response storage with a short TTL or a separate resume protocol. Storing digests alone cannot recover tokens.
- Response caches must never resurrect expired or revoked grants; always check current state.

When commit outcome is uncertain, query by `attempt_id` and grant on the authoritative store. Never automatically run a "compensating" action to reset the code. Transaction durability and failover mechanisms must also prevent losing confirmed consumption history.

## 10. Contention with set replacement and security changes

### 10.1. Concurrent consumption with new set creation

Suppose a request uses set `S1` while another device creates `S2`:

- If set replacement holds the lock and commits first, the consumption request sees `S2`; the `S1` code is rejected.
- If the consumption transaction commits first, the `S1` code may have been validly accepted before replacement.
- If replacing due to suspected secret exposure, also revoke pending grants originating from the old set, or use an epoch checked by every grant endpoint.

Updating `current_backup_set_id` alone while ignoring previously issued grants does not neutralize the full impact of a leaked code set.

### 10.2. Two different codes in the same attempt

Even if both codes are unused, a single attempt must never create two grants. Locking the attempt, moving it out of `PENDING`, and the unique constraint on `recovery_grant(attempt_id)` together protect this. The losing transaction must roll back so no extra code is wasted.

### 10.3. Account locking and credential rotation

Account-locking paths must coordinate with the lock anchor and revocation mechanisms. When consuming a grant, always check `enabled`, grant status, expiration, and current epoch.

Upon completing credential updates and incrementing the epoch, explicitly transition the grant to `COMPLETED` in the same transaction. Never leave an old grant able to repeat the operation.

## 11. Controlling grants and sessions after consumption

In this lesson's design, consuming a code creates a limited privilege, such as proceeding to replace a lost authenticator. The backend derives allowed operations from `purpose` and policy, never accepting client-selected scope lists.

Each grant-using endpoint must verify:

- Token matches its verifier and binds to the right account, attempt, and browser context if binding is used.
- Grant is `ACTIVE`, unexpired, and unrevoked.
- Account is still permitted to recover; epoch still matches.
- Operation falls within the granted purpose.
- Any additional proof required for the sensitive action has been completed.

A backup code does not automatically grant permission to change notification emails, change phone numbers, export data, or create API keys. If a grant allows enrolling a new authenticator, the flow must still verify the new factor according to its protocol; consuming a code does not finish enrollment.

Separate pre-authentication and post-authentication sessions. When establishing a new session or elevating privileges, rotate the session identifier via the framework and invalidate stale state appropriately. OWASP requires regenerating session IDs upon any privilege level change and treats account recovery as an event requiring re-authentication consideration. [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#renew-the-session-id-after-any-privilege-level-change).

Token-carrying cookies require `Secure`, `HttpOnly`, `SameSite`, and appropriate scope. CSRF protection remains necessary depending on architecture; `SameSite` does not replace all other defenses. Never place backup codes or grant tokens in URLs, as they easily leak into history, logs, and analytics.

If recovering due to a lost device or suspected compromise, handle affected sessions, refresh tokens, and authenticators per policy. Clearing the current cookie does not revoke tokens on other devices. With self-contained access tokens, an epoch enables early revocation only when token-accepting services actually check it or apply an equivalent revocation mechanism.

## 12. Defending against guessing, enumeration, and sabotage

### 12.1. Multi-dimensional rate limiting

Rate-limit by account or normalized target identifier, attempt, and request source. IP-only limits are easily bypassed via multiple sources; attempt-only limits are easily bypassed by starting new attempts.

An example product policy might allow at most 5 wrong tries per attempt and apply per-account backoff. These are illustrative numbers; actual thresholds depend on entropy, risk, traffic, and support capacity.

Failure counters must persist even if the consumption transaction rolls back. If a counter increments and then rolls back inside the rejected transaction, an attacker may never hit the threshold. Use a shared limiter or update failure state in a separate, explicitly designed transaction.

Never permanently lock an account merely because a stranger enters wrong codes repeatedly. Backoff, source limits, and controlled support paths reduce denial-of-service risk. CAPTCHA is a supplemental measure, not a replacement for single-use state or server-side limits.

### 12.2. Public responses

Example:

> This code cannot be used for the current request. Please check the code or use another recovery method.

Avoid public endpoints returning "account has 7 codes left," "code was already used at 09:12," or "valid code, but account is locked." Details should appear only in authenticated, authorized contexts.

Transient errors or rate limits may have their own consistent responses, provided they do not leak account status. For expensive verifiers, balance minimizing response-time differences with CPU exhaustion protection; never run unbounded expensive hashes solely to equalize latency.

### 12.3. Protecting secrets from operational tooling

Mask code fields in reverse proxies, application logs, APM, traces, session replay, and error reports. Skipping controller logging is insufficient if the gateway still logs the full request body.

Never place plaintext codes or digests in metric labels. IP addresses, device identifiers, and personal metadata also require access controls and retention limits.

Support staff should never ask users to read full backup codes aloud over phone or chat for manual checks. Support must use designed verification procedures without bypassing the authoritative code consumption endpoint.

## 13. Remaining codes, replenishment, and revocation

The remaining code count may be shown after commit in an authorized context. This number serves UX and can change due to actions on other devices; it is not the authoritative source deciding whether the next code is valid.

Never return old plaintext codes: because the system holds only verifiers, it should not be able to read back the secret list. When set exposure is suspected, create a new set and revoke the old set via a clear stateful transaction or activation flow. Handle cases where the user closes the page before saving new codes; never silently activate two sets on retry.

Distinguish the models:

| Model | Behavior after code use | What must be specified |
| --- | --- | --- |
| Multi-code backup set in product MFA flow | Unused codes may remain valid if policy allows and no incident occurred | When to warn about low codes, replenish, or replace the set |
| Saved recovery codes per NIST | Invalidate used code and issue replacement code | Do not claim compliance with this model merely by decrementing the set count |

NIST specifies that saved recovery codes have at least 64 bits of randomness, are stored hashed, have attempt limits, and after use are invalidated alongside issuing a replacement code. When applying that model, the flow must handle the replacement step as well. [NIST SP 800-63B-4, Section 4.2.1.1](https://pages.nist.gov/800-63-4/sp800-63b/events/#saved-recovery-codes).

Replenishment must occur within a policy-compliant context, over a protected channel, and with proper delivery state. A grant still lacking required proof must not generate unlimited new codes. Never resurrect a consumed code to fix a delivery error.

OWASP treats changing MFA factors as a high-risk operation requiring appropriate authentication and independent notification. Code-set issuance or replacement policies should be evaluated alongside this category. [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

## 14. Auditing, notifications, and durability

Internal events may look like this; values are illustrative only:

~~~json
{
  "eventId": "evt-illustration-01",
  "eventType": "BACKUP_CODE_CONSUMED",
  "accountRef": "account-internal-42",
  "attemptRef": "attempt-internal-17",
  "codeRef": "code-internal-08",
  "grantRef": "grant-internal-23",
  "purpose": "REPLACE_LOST_AUTHENTICATOR",
  "outcome": "COMMITTED"
}
~~~

Include a reliable timestamp and minimal necessary risk metadata. `codeRef` is an internal record identifier, not the code or digest. Never log success before commit; if intermediate stages must be logged, clearly indicate uncommitted status.

The outbox worker sends notifications via a trusted registered channel, stating the time and how to report anomalies. Never include the used code or grant token. Any "this wasn't me" flow must also resist abuse so it cannot become an arbitrary account-locking weapon.

Workers must tolerate event reprocessing. Use `event_id` for recipient deduplication where possible; design payloads to tolerate duplicate delivery. A transaction plus a message broker or email does not automatically guarantee end-to-end exactly-once delivery.

Useful metrics include successful consumptions, rejections, rate-limit hits, lock wait times, and unprocessed outbox event age. Distinguish internal reasons for investigation without placing raw codes or accounts into high-cardinality metric labels.

**Restoring an old snapshot** can make used codes appear unused. Data recovery plans must replay reliable consumption/revocation history or invalidate affected code sets and grants. Failover that loses confirmed transactions can also break invariants. Application guarantees are always bounded by the actual durability of the data store.

## 15. Scenario: lost phone and double code submission

Linh still has her password but lost the phone containing TOTP. Product policy permits a recently verified password combined with one backup code to start replacing the authenticator; high risk may trigger extra checks.

1. The server creates a `PENDING` attempt with a short TTL and browser binding after the password step. Linh does not yet have a full session.
2. Linh submits a code from her saved set. The UI temporarily disables the button to reduce accidental double-clicks.
3. Slow networking causes the browser to send two requests to two instances.
4. A locks the account and attempt, consumes the code, creates the grant, closes the attempt, and commits.
5. B waits on the lock, then observes the attempt is no longer `PENDING`; it creates no second grant and wastes no other code.
6. Upon receiving A's token, Linh proceeds to enroll and verify a new authenticator within the grant's scope.
7. If A's response is lost, the system handles it per the retry/resume contract in section 9 without reopening the code.
8. Completing recovery transitions the grant to `COMPLETED`; the system handles the lost authenticator, related sessions, and code set per policy, then sends a security notification.

If an attacker steals an unused code and satisfies enough proof before Linh, atomic updates can still let the attacker win. Single-use only bounds the number of successes; protecting code storage, proof quality, and risk evaluation determine who can perform that one success.

## 16. Scenarios to prove during implementation

This table lists scenarios for design verification, not test results from a running system.

| Scenario | Required outcome |
| --- | --- |
| Valid code and attempt | One code consumed, one grant committed |
| Multiple instances use the same code | At most one grant initialized from that code |
| Two different codes in the same attempt | Only one grant; the rejected transaction's code is not lost |
| Code from another account | Rejected; never accepted cross-account |
| Used, expired, or revoked code | No new grant |
| Set replaced while request waits | Respects transaction ordering and new set state |
| Attempt expires while waiting on lock | Rechecks deadline and rejects appropriately |
| Grant insert or outbox write fails | Full rollback |
| Commit succeeds but response lost | No second consumption; follows retry/resume contract |
| Rollback due to wrong code | Failure counter still persists per policy |
| Same idempotency key, different payload | Rejected; never returns prior request's token |
| Account locked or grant revoked | Grant-consuming endpoint rejects |
| Token still held on another device | Server-side revocation takes effect per policy |
| Missing HMAC key or database error | Transient error; never bypasses verification |
| Restore from before code usage | Never allows used codes to authenticate again outside recovery policy |

Concurrency testing requires multiple independent connections or processes and observing the **count of committed grants**, not just HTTP 200 counts or final `used_at` values. The UI can reduce duplicate submissions; the backend and data store must enforce the final guarantee.

## 17. References and example scope

- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): single-use properties and look-up secret storage.
- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): saved recovery codes and recovery combinations.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): recovery and protecting factor changes.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle and cookies.
- [PostgreSQL 18 — Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html): concurrent updates and isolation levels.

The 128-bit format, illustrative TTLs, HMAC, account-level lock order, and grant model are choices to explain one concrete design. SQL examples must be integrated into the system's authentication, recovery, and durability policies; they do not substitute for a full implementation or standards compliance certification.
