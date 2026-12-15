# Token expiration event

## 1. Expiration events in account recovery flows

A token expiration event is an event recording that an unused recovery token has passed its permitted lifetime. The event helps update progress, clean up temporary permissions, and provide an operational trail for lost-password, MFA, passkey, or authenticator device flows.

A recovery request can outlive a single token. Delayed emails, users switching devices, or resend requests can all cause an old token to expire while the account continues functioning normally. Therefore, bind the event to the specific token and issuance attempt, avoiding interpreting it as the entire account becoming disabled.

OWASP requires password reset tokens to be single-use and expire after an appropriate period. This lesson translates the expiration concept into an event design; state names, event contracts, and timing examples below are illustrative system choices. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

## 2. Effective expiration is independent of event emission

Suppose a token is issued at `09:00:00Z` with `expires_at = 09:10:00Z`. The validity interval convention is:

```text
issued_at <= server_now < expires_at
```

At exactly `09:10:00Z`, the token becomes invalid. If a background job only detects this at `09:10:12Z`, the token usage endpoint must still reject it during those 12 seconds. Never wait for an event, cleanup job, or record deletion to decide whether a token is valid.

Distinguish three timestamps:

| Timestamp | Meaning |
| --- | --- |
| `expires_at` | Time the token's usage permission ends under the issued policy |
| `recorded_at` | Time the system persisted the expiration state transition |
| `published_at` | Time the event was dispatched to the distribution channel |

A late `published_at` reflects operational lag; it does not extend token validity. A record still marked `ISSUED` in the database also does not prove the token is usable: both expiration and other constraints must be checked.

## 3. State model and event scope

A simple per-token model:

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> CONSUMED: valid single use
    ISSUED --> EXPIRED: expires_at reached
    ISSUED --> REVOKED: revoked by policy
    ISSUED --> SUPERSEDED: replaced by new issuance
```

In this model, terminal states never transition back to `ISSUED`. A token already `CONSUMED` before its deadline does not produce another `EXPIRED` transition when the clock passes `expires_at`. The old deadline is retained for traceability, while the lifecycle outcome remains successful consumption.

If an expired token still sits in `ISSUED`, a background job can normalize it to `EXPIRED`. During the window before normalization, endpoints still reject based on time. This is the difference between permission validity and stored status for processing.

An expiration event describes only the object named in the event. An expired password reset token does not by itself prove that the password changed, MFA was removed, or the account was compromised. Those changes require separate decisions and trails.

## 4. Minimum data to retain

A token record might include:

| Field | Role |
| --- | --- |
| `token_id` | Internal identifier, distinct from the secret string the user receives |
| `token_digest` | Token verification value; do not store the raw token |
| `recovery_request_id` | Binds the token to a recovery process |
| `tenant_id`, `account_id` | Binds the correct domain/tenant and account |
| `purpose` | E.g., `PASSWORD_RESET` or `MFA_RECOVERY` |
| `generation` | Distinguishes reissuances within the same process |
| `issued_at`, `expires_at` | Server-determined timestamps |
| `status`, `version` | Status and version for concurrency control |
| `expired_recorded_at` | Time the system actually recorded expiration |

`token_digest` is also sensitive data and must not be placed in events or logs. A simple digest is insufficient to protect low-entropy codes from offline guessing; verification must suit the token type. Expiration handling does not replace secret verification, purpose checks, attempt limits, and workflow bindings.

To simplify handling stale events, this design keeps a token's `expires_at` immutable after issuance. Resending creates a token with a new `token_id` or `generation`. If the system permits modifying expiration, an expiration version must be added so an old schedule does not mistakenly expire a newer version.

## 5. Checks at the token usage endpoint

The token-receiving endpoint must read authoritative state and check expiration close to the usage decision point. Never use browser time, a UI countdown timer, or a caller-supplied timestamp as the decision source.

The following pseudocode shows processing order, not an API to copy and run directly:

```text
begin transaction
    token = lock_token_matching_digest_and_scope(input)
    if token does not exist:
        finish_without_account_change(INVALID)

    decision_time = authoritative_clock_after_lock()

    if token.status != ISSUED:
        finish_without_account_change(UNUSABLE)

    if decision_time >= token.expires_at:
        transition_to_expired(token, decision_time)
        insert_expiration_outbox_event(token)
        commit
        return UNUSABLE

    validate_purpose_request_generation_and_recovery_policy(token)
    consume_token_and_apply_authorized_change_atomically(token)
    commit
    return SUCCESS
```

The expiration branch must commit the state transition together with the outbox before returning a controlled failure result. If implemented using an exception that causes the framework to roll back the whole transaction, both the expiration trail and outbox entry can be lost. That would not make the endpoint accept the token, but it would impair recording and event emission.

The decision point must be clearly defined: for instance, the final check timestamp after acquiring locks, right before the conditional state transition. A request arriving before the deadline that waits on a lock until after the deadline must be rejected. A transaction that already consumed a valid token at the decision point may finish committing slightly after the deadline under this contract; keep transactions short and never hold locks while waiting on users or calling external services.

If using PostgreSQL, `CURRENT_TIMESTAMP` and `now()` reflect transaction start time; `statement_timestamp()` reflects statement start time. `clock_timestamp()` reflects real wall-clock time at invocation. Therefore, the design needs to sample time appropriately after waiting on locks, avoiding accidentally using a stale timestamp. UTC provides consistent representation, but server clocks still require synchronization and monitoring. [Source: PostgreSQL Date/Time Functions](https://www.postgresql.org/docs/current/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT).

If the authoritative state source cannot be read, the endpoint performs no account changes. Transient error responses should be distinguished internally from expired-token results so operations do not mistake infrastructure incidents for user behavior.

## 6. Detecting expiration via background jobs

Three approaches are commonly combined:

| Approach | Characteristics | What must be added |
| --- | --- | --- |
| Detect when token is presented | Reject immediately at endpoint | Background job for tokens that are never used |
| Scan due records | Find `ISSUED` with `expires_at <= now` in batches | Indexes, batch limits, backlog monitoring |
| Scheduled jobs or delayed messages | Wake up near processing time | Re-read state and reconciliation scans if schedules are lost |

An early trigger is only a signal to check. The worker must re-read `expires_at` and never transition to `EXPIRED` merely because it received a message labeled expiration. If not yet due, reschedule or leave it for the next scan.

A late trigger can still record expiration if the token has not entered another terminal state. If the token has already been used, revoked, or superseded, the worker skips the expiration transition. Never revive a token upon seeing an old event.

Example scan index on PostgreSQL:

```sql
CREATE INDEX recovery_token_expiry_pending_idx
    ON recovery_token (expires_at, token_id)
    WHERE status = 'ISSUED';
```

Workers should lock a bounded batch, re-check state, and record state transitions plus outbox entries in short transactions. Multiple workers can partition batches using row locks or conditional claiming; never let multiple workers read the same list and update unconditionally. PostgreSQL provides row-level locks to prevent other transactions from concurrently modifying or deleting locked rows. [Source: PostgreSQL Row-Level Locks](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS).

## 7. Writing state and events via transactional outbox

Two separate operations easily create a data-loss gap:

```text
Update EXPIRED succeeds
→ process stops before publish
→ no event for consumers
```

Reversing the order is also problematic: publishing first and then rolling back the update transaction produces an expiration notification that does not match committed state.

A transactional outbox puts both records into the same transaction:

```text
begin transaction
    lock token
    check status == ISSUED and now >= expires_at
    update token to EXPIRED; increase version
    insert RecoveryTokenExpired into outbox
commit

relay reads committed outbox
→ publish
→ mark delivery progress
```

If the transaction rolls back, neither the state transition nor the outbox record is persisted. After commit, the relay can retry until delivered. The relay may publish successfully and crash before saving progress, so consumers must tolerate redelivery. An outbox does not by itself provide system-wide exactly-once processing guarantees.

A unique constraint like `(event_type, token_id, generation)` can block generating two expiration events for the same lifecycle. It must accompany conditional state transitions; preventing duplicate event rows alone does not stop overwriting `CONSUMED` with `EXPIRED`.

## 8. Secret-free event contract

Illustrative payload example:

```json
{
  "event_id": "evt_exp_781",
  "event_type": "RecoveryTokenExpired",
  "schema_version": 1,
  "token_id": "rt_42",
  "recovery_request_id": "rr_18",
  "tenant_id": "tenant_a",
  "purpose": "PASSWORD_RESET",
  "generation": 2,
  "aggregate_version": 4,
  "expires_at": "2026-11-23T09:10:00Z",
  "recorded_at": "2026-11-23T09:10:12Z"
}
```

The event contains no raw token, digest, full recovery link, password, MFA code, or identity verification documents. Internal identifiers still require appropriate read permissions and retention limits. Consumers receive only the fields needed for their responsibilities.

`expires_at` represents the expiration timestamp; `recorded_at` represents when the transition was observed and saved. `aggregate_version` is the token's version in this example and must not be directly compared against the version of the overall recovery process or another token.

Consumers accept events only from authenticated sources authorized to emit this event type. A JSON payload named `RecoveryTokenExpired` from a user carries no weight as an internal committed event.

## 9. Consumers must handle duplicates, delays, and out-of-order delivery

Each consumer keeps a processed marker by `(consumer_name, event_id)`. If updating local data, recording the marker and mutating data should occur in the same transaction. If calling external services, use appropriate idempotency keys or outbound queues to avoid repeating side effects.

When updating recovery progress, consumers must also check the current token and generation. Deduplicating by `event_id` does not solve a valid event for an old token arriving after a new token has been issued.

Example:

```text
09:00  issue T1, generation 1
09:05  issue T2, generation 2; T1 becomes SUPERSEDED
09:10  T1 expiration schedule runs
09:12  user presents unexpired T2
```

The worker sees T1 is already `SUPERSEDED` and does not transition T1 to `EXPIRED` in the model above. If an event about T1 existed before T2 was issued and reaches the consumer late, the consumer updates only T1's scope and does not close the process currently using T2.

Similarly, consumers do not infer that all recovery methods have failed merely because one email token expired. Independent evidence or other support requests must be evaluated under their own policies.

## 10. Contention between usage and expiration

Suppose the endpoint and background worker process a token near expiration simultaneously. Both must follow the same locking protocol or conditional update on the authoritative source.

| Case | Desired outcome |
| --- | --- |
| Endpoint acquires lock, checks unexpired, and consumes first | Worker sees `CONSUMED`, writes no expiration event |
| Worker acquires lock after deadline, transitions `EXPIRED` first | Endpoint sees terminal state, makes no account change |
| Endpoint arrives before deadline, acquires lock after deadline | Re-check time and reject |
| Worker wakes up before deadline | Keep token unexpired, schedule later processing |
| Two workers claim the same job | Only one state transition succeeds |

Never retain an unexpired check result from one step and perform the security change in another step without an atomic binding. When multiple objects must be locked, enforce consistent lock ordering and bounded retries for transaction conflicts.

For MFA recovery or passkey re-registration, an unexpired token is only one input condition. Deciding to remove old factors or permit registering new ones must still satisfy that flow's verification and risk assessment requirements.

## 11. Cache TTLs and expiration notifications

If tokens are cached, cached entries must carry an expiration and must never create a bypass around the authoritative source state. A cache miss does not prove a token has expired: the entry may have been evicted, the cache may have failed, or it may not have been populated yet.

Redis keyspace notifications use Pub/Sub; notifications while a subscriber is disconnected are lost. Therefore, never rely solely on this channel as a durable expiration log or as the sole trigger to revoke permissions. Notifications can be used as a wake-up signal, followed by reconciliation against authoritative records. [Source: Redis Keyspace Notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/).

Physical deletion jobs must be separated from permission expiration and event emission. Deleting a token immediately upon expiration can destroy data needed to determine generations, reconcile the outbox, or explain errors to operations. Metadata retention is governed by traceability needs and data policies; retaining metadata does not make the token valid again.

## 12. Appropriate side effects in account recovery

An expiration event can close the form for that specific token, cancel temporary permissions exclusive to that token, update progress, or record operational metrics. All changes still require scope binding and idempotency.

Separate the token from the recovery session. If presenting a valid token creates a temporary grant for the next step, that grant must have its own purpose, permissions, and lifetime. The system must explicitly decide whether the grant is capped by the original token's expiration or has its own validly issued lifetime. Enforce grant permissions at the target endpoint; do not wait for an async event to block an expired grant.

An expired password reset token is not a reason to automatically sign out all normal login sessions, lock the account, or remove MFA. If anyone can request a link and wait for it to expire, attaching such side effects to the expiration event creates a denial-of-service vector against the account owner.

Do not automatically resend a token every time an expiration event is received. Users could receive unwanted email floods and attackers could generate repeated load. Reissuance requires an explicit action or policy, rate limiting, and a new lifecycle.

## 13. User feedback and operational observability

The link landing page can display: "This link is no longer usable. Please start a new recovery request." Do not expose email addresses, account names, or token details in the response to explain details. More specific messages may be shown only when context sufficiently ensures the viewer is authorized to know.

A UI countdown timer helps the user act, but the server remains the decision-maker. If a form was opened while valid and submitted after expiration, the backend rejects it. Do not implicitly extend validity because the user already had the page open.

Useful metrics include:

- Actual expiration state transitions, separate from attempts to present an already-expired token.
- Recording lag: `recorded_at - expires_at`.
- Age of undispatched outbox records and retry counts.
- Consumer lag, duplicate events, and stale events skipped by generation.
- Authoritative-store read errors, clock skew, and backlog of due tokens awaiting processing.

A single token might be presented thousands of times while having only one expiration state transition. Mixing these two metrics makes it hard for operations to distinguish many abandoned recovery requests from one token being retried automatically.

Logs should record controlled result codes and correlation IDs without logging tokens, digests, or URLs containing tokens. Avoid using account identifiers as high-cardinality metric labels. Log retention and access policies must account for the fact that recovery data can reveal sensitive user behavior.