# Recovery request idempotency

## 1. Why do recovery requests need idempotency?

In an account recovery flow, users may resend a request due to unstable networks, multiple button clicks, or not seeing an email arrive. Applications may also retry automatically on timeout. The server needs to distinguish a retransmission attempt from a new action the user genuinely intends to perform.

**Idempotency is the guarantee that processing the same logical operation multiple times produces the same business effect as processing it once, within the scope and timeframe defined by the API contract.** The server may still record each call in logs and anti-abuse counters; what must be avoided is repeating the side effects of the recovery initiation operation.

For example, a user who lost their password submits a recovery request. The server creates a recovery session and records an email dispatch, but the response is lost on the way back. When the app retries, an idempotent design returns the confirmation of the original operation without creating extra tokens or sending a new email solely because the first transmission failed.

This is equally important when a user loses MFA, a passkey, or an authentication device. Those cases may require different verification workflows, yet retrying an initiation request must not automatically create multiple verification records, multiple support tickets, or multiple independent cooldown timers.

Initiation only opens a workflow. It does not prove the sender owns the account and does not authorize changing a password, removing MFA, adding a passkey, or issuing a sign-in session.

### Learning objectives

After this lesson, learners can:

- Distinguish a retry of the same operation, a new request, and a resend-notification action.
- Design idempotency keys, key scopes, and request content fingerprints.
- Use transactions and unique constraints to handle concurrent requests.
- Coordinate idempotency records with recovery sessions, single-use tokens, and a transactional outbox.
- Define behavior on timeouts, errors, expiration, or abuse without disclosing account existence.

## 2. Three easily confused concepts

| Mechanism | Question the mechanism answers | Example in account recovery |
| --- | --- | --- |
| Idempotency | Is this a retransmission of the same operation? | Same key and same content receive the same initiation confirmation. |
| Business deduplication | Should two distinct operations lead to a single effect? | Two different keys requesting an email during a cooldown window may be coalesced per policy. |
| Rate limiting | Is the sender source or targeted entity exceeding a limit? | Restrict API call volume and actual notifications sent to an account. |

The three mechanisms complement each other. If an attacker constantly generates new keys, idempotency alone cannot prevent bulk email sending. Conversely, a rate limiter does not help an application retrieve the result of an already-committed operation whose response was lost.

A `resend` operation is also not implicitly a retry. A retry retrieves an old result; a resend is a request to create another notification delivery and must have its own permissions, cooldown, and limits. A resend may use its own idempotency key to prevent the resend operation itself from being duplicated.

## 3. Defining the initiation operation contract

An illustrative API:

```http
POST /account-recovery/requests
Content-Type: application/json
Idempotency-Key: <random-value-for-one-operation>

{
  "identifier": "nguoidung@example.test",
  "recoveryIntent": "PASSWORD_LOST",
  "locale": "vi"
}
```

An accepted response may look like:

```http
HTTP/1.1 202 Accepted
Cache-Control: no-store
Content-Type: application/json

{
  "requestId": "<random-public-reference-id>",
  "message": "If the information matches, recovery instructions will be sent via the registered channel."
}
```

This is an illustrative design contract. `202` indicates the system accepted the operation; it does not confirm the account exists, the email was delivered, or identity was proven.

For the same key scope, same key, and same valid content, the server returns the same `requestId` and the same stored confirmation content. Per-transmission headers such as trace ID or response time may differ. The response contains no recovery tokens, full destination addresses, MFA status, or information that could be used to infer an account.

`requestId` is only a reference identifier. It carries no authority to change credentials, does not replace identity evidence, and is not a bearer token to read recovery record details. If a progress-tracking API exists, that API must have its own access controls; it cannot rely solely on knowing `requestId`.

### Invariants to preserve

1. Within the guarantee window, each scope–key pair has at most one committed initiation result.
2. A key bound to one payload cannot be reused for a different payload.
3. Retries do not create additional recovery sessions, tokens, or notification dispatch request events.
4. Retries do not extend token lifetimes, reset attempt counts, or bypass recovery workflow risk assessment.
5. Completing the initiation record does not mean account recovery is complete.
6. Public responses do not disclose account lookups or internal notification dispatch decisions.

The guarantee scope must be stated explicitly. Once idempotency data has been purged under the retention policy, the server no longer has enough information to promise that reusing an old key will always return the original result.

## 4. Keys, scopes, and request fingerprints

### 4.1. Keys belong to one logical operation

The client generates a random key with sufficient entropy, such as a 128-bit random value from a secure random number generator. The client keeps the key and payload unchanged across all retries of that operation. The key must be fresh when the user actively starts a different operation.

Do not use email, phone number, account ID, a standalone timestamp, or a direct hash of an email as the key. Those values are guessable, collide easily, or leak identifying data. Do not pass keys in URLs because URLs readily appear in browser histories, logs, and referrers.

The server must restrict key length and format before accessing storage. An abnormally long header must not be allowed to cause unbounded memory, log, or query cost.

An idempotency key is operation correlation data, not proof of account ownership. Even if a key is hard to guess, the design must still never allow someone knowing the key to retrieve tokens or skip verification steps.

### 4.2. Key scope must be determinable before account lookup

A scope may consist of:

```text
scope = environment + validated_tenant + operation + contract_version
```

For example, a key for `recovery.initiate.v1` is not shared with a key for `recovery.resend.v1`. The tenant must come from a verified context, never trusting a raw value the client could alter to access a different tenant.

If an additional server-issued pre-authentication context is used to bind the operation to a browser, it is necessary to define how that context is validated and how retries work if the cookie is lost. If the scope changes between two transmissions, the same key becomes a different operation. Do not tie correctness to IP or User-Agent because they can change and are not trustworthy identities.

Do not include account lookup results in computing the public scope. If an existing account uses one key branch while a non-existent account uses another, replay or conflict behavior can become an account enumeration oracle.

### 4.3. Fingerprints bind keys to request semantics

The server needs to detect cases where the same key is sent with a different payload. A fingerprint can be generated from a versioned canonical representation:

```text
canonical = encode_with_lengths(
    version,
    trusted_tenant,
    operation,
    normalize_identifier_by_login_policy(identifier),
    recovery_intent,
    locale
)

fingerprint = HMAC(server_fingerprint_key, canonical)
```

HMAC prevents a leaked fingerprint database from becoming an easily dictionary-attacked hash table of common email addresses. The HMAC key must be managed as a secret, versioned, and have a rotation plan compatible with active replay windows. Fingerprints do not replace encrypting identifying data that the business logic needs to store.

Identifier normalization must match the system's sign-in policy. Do not arbitrarily strip dots, drop `+tag` suffixes, or lowercase entire email addresses unless the identity model specifies doing so. Improper normalization can merge two different people or accounts into the same request semantics.

Do not hash raw JSON strings: whitespace changes or field ordering can alter the fingerprint even though meaning is unchanged. Use a deterministic representation with unambiguous delimiters. Exclude trace IDs and retry timestamps from the fingerprint. Fields excluded from the fingerprint must also never be silently used to alter the effect of a replay.

In the contract above, `locale` is included in the fingerprint because it affects notification language. If a product prefers treating locale changes as insignificant, it must explicitly define that the first call determines the locale for the entire operation.

### 4.4. Same key with different payload

If an existing key is sent with a different identifier or recovery intent, the server returns a generic conflict error, such as `409 Conflict` per the API contract:

```json
{
  "code": "IDEMPOTENCY_KEY_REUSED",
  "message": "The key was already used for another request. Please start a new operation."
}
```

Do not return the previous payload, previous address, or the `requestId` of the different content. Conflict detection relies solely on the data of the two requests and the idempotency record, independent of whether the account exists.

## 5. Data model and transaction boundaries

A common mistake is executing in this order: check cache, create token, send email, then write key to cache. Two servers can simultaneously see an empty cache; a process can also crash before writing the key. The result is creating multiple tokens or sending multiple emails.

An atomic arbiter is required. With a relational database, a unique constraint on scope–key and a transaction encompassing all durable changes is one implementation approach.

### 5.1. Illustrative data model

```sql
-- Illustrative SQL for a PostgreSQL-based design.
CREATE TABLE recovery_initiation_idempotency (
    scope_digest         BYTEA NOT NULL,
    key_digest           BYTEA NOT NULL,
    fingerprint          BYTEA NOT NULL,
    fingerprint_version  INTEGER NOT NULL,
    state                VARCHAR(16) NOT NULL,
    public_request_id    UUID NOT NULL,
    response_status      INTEGER,
    response_body        TEXT,
    created_at           TIMESTAMPTZ NOT NULL,
    replay_until         TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (scope_digest, key_digest),
    CHECK (state IN ('PROCESSING', 'COMPLETED')),
    CHECK (replay_until > created_at),
    CHECK (
        state <> 'COMPLETED'
        OR (response_status IS NOT NULL AND response_body IS NOT NULL)
    )
);

CREATE TABLE recovery_notification_outbox (
    event_id             UUID PRIMARY KEY,
    recovery_attempt_id  UUID NOT NULL,
    event_kind           VARCHAR(40) NOT NULL,
    delivery_sequence    INTEGER NOT NULL,
    encrypted_payload    BYTEA NOT NULL,
    created_at           TIMESTAMPTZ NOT NULL,
    delivered_at         TIMESTAMPTZ,
    UNIQUE (recovery_attempt_id, event_kind, delivery_sequence)
);
```

This is a data subset for instructional purposes, not a complete production schema. Recovery session tables, foreign keys, retention policies, and encryption systems depend on the actual system. `key_digest` can be computed with domain-separated HMAC; there is no need to store raw client keys in every table.

`COMPLETED` only means the initiation transaction finished and the confirmation can be replayed. It does not mean the email was sent successfully or the account was recovered.

For the initiation operation, `delivery_sequence` can be fixed at `0`. Only an approved resend operation receives its own sequence number. Notification dispatch workers must not increment the sequence number when retrying delivery of the same event.

### 5.2. Processing within a short transaction

```text
validate_request_shape_and_key()
apply_ingress_abuse_controls()

scope = trusted_scope()
fingerprint = canonical_fingerprint(request)

BEGIN TRANSACTION

insert idempotency row as PROCESSING
    using unique(scope_digest, key_digest)

if this transaction did not insert the row:
    read committed row using database conflict-handling rules
    if fingerprint does not match:
        ROLLBACK
        return generic key-reuse conflict
    if replay window is over:
        ROLLBACK
        return generic expired-key result
    if completed:
        copy stored public response
        end transaction
        return stored public response
    otherwise:
        end transaction
        return documented retryable pending result

resolve account and evaluate initiation policy internally

if policy permits creating a real recovery attempt:
    create recovery attempt with fixed proof expiry
    create one initial notification outbox event
else:
    record only the internal outcome allowed by privacy policy

store the same public acceptance shape for all account outcomes
mark idempotency row COMPLETED
COMMIT

return stored acceptance response
```

The `insert` step must use genuine database conflict handling, such as `INSERT ... ON CONFLICT DO NOTHING` combined with appropriate read rules. Do not simply catch a unique error and continue using a transaction already marked as failed. Under contention, the statement may have to wait for the lock-holding transaction to commit or roll back. If it times out, return a contract-defined retryable status rather than falling back to creating a second session.

In this short-transaction design, the `PROCESSING` record is created and transitioned to `COMPLETED` within the same transaction. A process crash before commit rolls back the idempotency record, recovery session, and outbox. Another request can re-execute from the start because no durable effects were committed.

Do not call remote email providers or verification services while holding a database transaction open. The transaction only records the decision and the asynchronous work to perform. If long-running external evaluation is needed, design a separate durable job state rather than holding database locks throughout the process.

If a claim record is committed separately before performing business work, the design changes: it requires leases, expirations, work-reclaim mechanisms, and fencing tokens so a stale worker cannot write results after losing processing authority. Simply setting a `PROCESSING` flag and letting any process take over after a timeout is insufficient.

## 6. Transactional outbox and the limits of “exactly-once delivery”

Writing the recovery session and outbox in the same transaction solves two scenarios:

- No committed session completely loses its notification dispatch job because the server crashed before enqueuing.
- No notification is sent before the corresponding recovery session durably exists.

A worker reads the outbox and calls the notification provider after commit. However, an ambiguity remains: the provider accepted the email, but the worker crashed before recording `delivered_at`. Upon restart, the worker may resend the event.

Therefore, **an outbox event does not by itself guarantee the user receives strictly one email**. Distinctions must be made:

| Guarantee level | Mechanism |
| --- | --- |
| One committed initiation operation | Unique constraint and transaction for the idempotency key. |
| One initial notification event | Unique constraint on recovery session, event kind, and logical delivery sequence. |
| One provider acceptance of the event | Requires provider-side or receiver-side idempotency/deduplication within the scope they support. |
| One email appearing in the inbox | Cannot be inferred solely from internal transactions or outbox state. |

Use a stable `event_id` as the delivery key to the provider if they support it and their key retention window meets requirements. Retries of the same outbox event must preserve the key and delivery payload. If the provider lacks this capability, the design must accept controlled duplicate sending while preventing additional recovery privileges from being issued.

For tokens, the worker must not generate a new token on each outbox redelivery. If the notification must contain the same token, the system may store an encrypted payload in the outbox, restrict decryption access, and purge it on an appropriate schedule. Token verification should store a verifier such as a hash of a sufficiently strong random token; never log plaintext tokens. Choosing to store payloads must weigh both retry needs and risks if the data store is compromised.

If a token or attempt expires before the email is delivered, the worker must apply the defined expiration policy. Do not automatically extend tokens just to deliver a backlogged job. After an attempt completes or is cancelled, the worker also needs to check dispatch conditions; it must still account for the possibility that a notification already left for the external system before state changed.

## 7. Retries must not alter the evidence lifecycle

Suppose an illustrative system defines a token lifetime of 15 minutes from creation and allows idempotency record replays for 24 hours. These are example values to distinguish the two clocks, not default recommendations for every product.

```text
09:00  Commit request K: creates attempt A and token T; T expires at 09:15.
09:01  Retry K: returns A's confirmation, does not create another token.
09:14  Retry K: T still expires at 09:15.
09:20  Retry K: may replay the old confirmation; T has already expired.
```

The old confirmation indicates that the operation was accepted at the original time. It does not promise that the token is still valid. The UI should clearly communicate this meaning; a “resend instructions” action must lead to a resend flow or a new request under policy, not infinite retries of the old key.

There are at least four distinct lifetimes:

| Lifetime | Role |
| --- | --- |
| Client retry window | Duration the client continues the same operation when the outcome is unknown. |
| Key replay window | Duration the server commits to looking up results for the same key. |
| Evidence/token expiration | Duration evidence is permitted to participate in verification. |
| Risk cooldown or restriction | Waiting period before accepting further business activity. |

Do not share a single TTL across all of them merely for implementation convenience. The replay window must cover product-permitted retries; cleanup jobs must not delete keys earlier than committed. Changes to key retention must also account for already-accepted operations.

After `replay_until`, a minimal tombstone may be kept to return an expired-key error and require a new operation. Once even the tombstone is purged, the same key string may be treated as new; API documentation must disclose this limit. Account-level and source-level controls must still prevent reusing old keys to bypass cooldowns.

If attempt A has completed or been cancelled, replaying A's initiation confirmation must not reactivate A, reset proof attempt counters, or restore revoked sessions. Changing passwords, removing authentication factors, and controlling sessions belong to separately conditioned state transitions.

## 8. Protecting against account enumeration and abuse

### 8.1. Repeated responses must also preserve secrecy

An endpoint with a generic first-time response can still leak if idempotency records are saved only for existing accounts. An attacker resends the same key and compares `requestId`, error codes, or latency to infer the processing branch.

For every request accepted under the contract, store a consistent public outcome, even when no real attempt is created because the identifier does not exist, the account is ineligible, or internal policy forbids sending. There is no need to create fake tokens; just store a non-privileged confirmation record with equivalent replay behavior.

Same body shape alone is not enough to guarantee secrecy. Status codes, headers, response sizes, processing times, errors, and rate-limit behaviors must be examined. Sensitive processing can be offloaded to a queue to shrink synchronous differences; timing distributions still need observation rather than assuming a fixed sleep solves all side channels.

Notification destinations must come from registered recovery channels and account policy. `identifier` or an arbitrary recipient field from the sender never becomes the destination where the system sends recovery evidence.

### 8.2. Two limiting layers have different goals

- The API ingress layer limits traffic, payload size, and access cost. Replays still consume resources, so they remain subject to this control.
- The business layer limits attempts, notifications, and operations per account or receiving channel. Only one new business operation is counted per committed key; a valid replay does not consume extra email-sending quota.

Counters that decide whether to create a new effect must be updated atomically or via a distributed design strong enough for the risk level. If multiple new keys simultaneously pass a non-atomic “read then increment” check, the system can still exceed sending limits.

Ingress limits may return `429` under a public policy based on request source. Internal per-account decisions should not be reflected by an error type that appears only when the identifier exists. Public rate limits must be clearly separated from hidden business outcomes.

Do not lock sign-in on an account simply because someone repeatedly sends recovery requests. An attacker could use this to cause denial of service for the account owner. Notification throttling and risk evaluation must be designed to reduce harm from callers who have not proven their identity.

### 8.3. Preventing key-store resource exhaustion

Random keys do not mean a sender is trustworthy. An attacker can generate millions of distinct keys. Retention limits, stored response size limits, new-record caps per source, and total intake capacity limits are required.

Do not use global deduplication by identifier as a simple substitute. If every request for an account returned the same public ID, that ID could correlate different senders and expose recovery activity. Internal deduplication does not require sharing the same reference externally.

## 9. Handling timeouts, errors, and concurrent requests

| Scenario | Required outcome |
| --- | --- |
| Two requests with same key and same payload hit two servers | One owns creation; the other waits for the result or receives a pending response to retry. Only one attempt and one initial outbox event are committed. |
| Same key with different payload | Return generic conflict, create no second effect, and do not leak prior payload. |
| Process dies before commit in single-transaction design | Claim, attempt, and outbox all roll back; retries can execute the operation from scratch. |
| Commit succeeds but response is lost | Retry reads the stored result, creates no new token or notification. |
| Unknown whether commit succeeded due to DB connection drop | Look up again with the same key on a data source with appropriate consistency; if still indeterminate, return a retryable error. |
| Provider accepted notification but worker did not record it | Retry with the same event ID; rely on provider deduplication if available, do not create a new token. |
| Idempotency store unavailable | Do not execute initiation side effects in a bypass branch; return generic service error per contract. |
| Key expired but tombstone remains | Return generic expired outcome per contract, do not overwrite record with a new operation. |
| New key for the same identifier | Process as a new operation, then apply business dedupe, cooldown, and risk controls. |

After an indeterminate timeout, the client should keep the same key. Immediately generating a new key can turn a retransmission attempt into a second business request. The client can use jittered backoff and a finite retry count per contract; backoff alone does not fix lack of atomicity on the server.

Do not replay all errors mechanically. Request structure errors are typically handled before claiming. Infrastructure failures before commit should not be saved as completed business outcomes that permanently block the same key from ever succeeding. If a system intentionally persists a terminal failure in the record, it must clearly define which errors are stable outcomes and which remain retryable.

Once commit succeeds, do not overwrite the confirmation response with a transient error from the notification dispatch step. Sending notifications belongs to the asynchronous outbox lifecycle and does not change the intake history of the operation.

In multi-region systems, a table that is unique only per region does not provide a global guarantee. Route the same scope–key to a single arbiter or use a store with corresponding consistency guarantees. Reading from a lagging replica after commit can return “not found”; that result must not be used to create effects in another store.

## 10. Client-side design and user experience

The client generates a key when the user initiates form submission and locks that operation's payload. Double-clicks or network retries use the same key. If the user edits the identifier or picks a different recovery intent, the client starts a new operation with a new key.

The key and minimal operation data may be stored in memory or session storage as needed to resume across reloads. Retention duration must be limited and unnecessary tokens or identifying data avoided. Two tabs can generate two different keys; the server must still enforce business policy and never assume browser cooperation.

Disabling the submit button while waiting reduces accidental repeats, but it is not a correctness guarantee. Requests can still be resent by networks, apps, retry-configured proxies, or custom-written clients.

UI messages should explain three states:

1. Request accepted; instructions will be sent via the appropriate channel if the information is valid.
2. Outcome indeterminate due to connectivity; the app is retrying the same operation.
3. Wanting to send instructions again; requires using the resend action under policy rather than infinitely retrying.

Do not show different results solely because an email does or does not exist in the system. Safe hints like checking spam folders can be shared generically, but intake confirmation must not be turned into a statement that the email was successfully delivered.

## 11. Observability and implementation verification scenarios

Logs may record trace ID, public request ID, processing status (`created`, `replayed`, `conflict`, `pending`), processing latency, and access-restricted internal error codes. Avoid logging full emails, raw client keys, tokens, and decrypted notification payloads.

Do not put keys or identifiers into unbounded-cardinality metric labels. Track new request counts, replay counts, conflict counts, conflict wait latency, outbox age, and redelivery counts. Rising replay rates may reflect poor networks or timeouts; a surge in new keys may indicate an attack, and multiple signals must be combined to conclude.

During implementation, verify by business effects rather than comparing HTTP responses alone:

- Send multiple parallel requests with the same key from multiple processes; verify only one attempt and one initial outbox event are committed.
- Change the payload with the same key; verify no new effect occurs and no data from the previous request is returned.
- Kill processes before commit, after commit, and after the provider accepts the notification; verify each recovery state.
- Replay after the token is consumed, expired, or the attempt is cancelled; verify recovery privileges are not recreated.
- Compare initiation and replay behavior for existing and non-existent identifiers, including latency and dependency-layer errors.
- Generate multiple new keys for the same identifier; verify cooldowns and quotas are not bypassed under contention.
- Test exact retention boundaries, cleanup jobs, HMAC key rotation, and multi-region routing.

These are verification scenarios for an implemented system; an example schema or algorithm in documentation is not proof that a system satisfies them.

## 12. Choices prone to creating vulnerabilities

| Choice | Problem | Better design approach |
| --- | --- | --- |
| Check cache, send email, then save key | Race window and lost state if the process dies. | Unique constraint and transaction for durable changes, outbox for dispatch. |
| Treat same key as identical without comparing payload | Key can be reused for a different identifier or intent. | Versioned fingerprint and conflict error that leaks no prior data. |
| Use the key as recovery session access authority | Knowing the key grants ability to read or modify sensitive data. | Keep key scoped to deduplication; verify and authorize separately. |
| Retries auto-create new tokens or extend tokens | Multiple transmissions expand attack window and guess attempts. | Replay confirmation; preserve original evidence lifecycle. |
| Store keys only for existing accounts | Replays become an account enumeration oracle. | Consistent public outcomes for all accepted requests. |
| Disable rate limits for all known keys | Replays used to exhaust read resources or logs. | Ingress limits for all requests, separate counters for business effects. |
| Delete keys immediately when token expires | Valid retries may be treated as new requests. | Manage replay window and evidence expiration separately. |
| Claim outbox guarantees exactly-once email delivery | Fails to handle gap between provider acceptance and worker recording completion. | Keep event IDs stable, use proper deduplication, and document limits. |

A sound idempotency design lets users continue through network failures while preserving the security boundaries of account recovery: the same action never generates extra evidence, privileges, or guess attempts; new actions still pass through the system's risk policy, identity verification, and abuse protections.