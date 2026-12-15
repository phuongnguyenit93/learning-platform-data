# Token revocation event

## 1. Why does account recovery need token revocation events?

A user loses their authenticator device, completes an identity verification workflow, then resets their password and enrolls a new MFA method. The UI reports success, yet the old device still holds a refresh token, APIs still accept the access token, and an earlier recovery link has not yet expired. The account has new credentials, but old access may not have been cut off.

A **token revocation event** is an event announcing that a token revocation decision has been persisted at an authoritative component. Services consume the event to update deny states, invalidate caches, or close related sessions. The event's value lies in accurately communicating the revocation decision and scope; merely placing a message on a queue does not prove every enforcement point has stopped accepting the token.

In an account recovery flow, distinguish three moments:

1. **Decision committed:** the authoritative data store has persisted the revocation.
2. **Event emitted:** the message has been delivered to the distribution infrastructure.
3. **Decision enforced:** each authorization checkpoint rejects tokens within that scope.

This lesson uses an illustrative internal design for an account recovery system. The field names, states, and policies below are example choices, not a mandatory schema for every system.

## 2. Distinguishing events, commands, and token states

| Concept | Meaning | Example |
| --- | --- | --- |
| Revocation command | Request for the system to evaluate and execute an operation | Revoke account sessions after successful recovery verification |
| Revocation state | Authoritative data used by token validators | Token record has `state = REVOKED` |
| Revocation event | Notification of a committed state change | `account.tokens_revoked.v1` |
| Processing acknowledgment | Proof that a consumer applied the event | Session Service stored the new revocation version |

Consumers must not treat an unauthorized or unvalidated command as proof that an account was revoked. Producers also must not emit an event meaning "revoked" before the state-changing transaction completes.

For single-use recovery tokens, distinct terminal states can be modeled:

```text
ACTIVE ── valid operation completes ──> CONSUMED
ACTIVE ── revocation decision ────────> REVOKED
ACTIVE ── past expires_at ────────────> EXPIRED
```

`CONSUMED` indicates the token performed its intended purpose once. `REVOKED` indicates usage permission was withdrawn before the token was used. `EXPIRED` indicates the lifetime elapsed. A system may compute expiration directly from `expires_at` instead of running a status-updating job; in either case, validators must reject expired tokens.

Never transition a revoked token back to `ACTIVE` upon receiving a stale event or when the user signs in successfully. If the user needs new permissions, the system issues a new token under the current security state.

## 3. When to emit the event and who has decision authority?

Event emission authority must originate from a valid state change at the Recovery Service, Authorization Server, or designated session management component. Never allow a client to pick an account and publish revocation events onto the internal bus.

| Scenario | Illustrative decision | Conditions to clarify |
| --- | --- | --- |
| Stranger only submits a forgot-password request | Do not revoke login sessions yet | Request has not proven account control |
| Suspected-compromise recovery verified and completed | Revoke tokens within recovery policy scope | Verification evidence, policy, and committed completion |
| User reports a lost device via a sufficiently trusted session | Revoke sessions or token group for that device | Which device, which sessions, whether signs of spread exist |
| Refresh token reuse detected within a family | Apply policy for suspected family compromise | Requires detection and decision logic at family owner |
| Administrator handling an incident | Revoke approved scope | Operator authorization, reason, audit trail |
| Cancelling an active recovery request | Revoke tokens and grants of that request | Do not automatically expand into signing out all devices |

Typing an email on a forgot-password screen must not become a way to sign out a victim. OWASP recommends not altering the account before receiving a valid token; the guidance also emphasizes recovery tokens should be single-use and time-limited. After resetting a password, the system must handle existing sessions under an appropriate policy. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

For lost MFA, passkeys, or devices, identity verification conditions must match the operation's risk level. A revocation event does not replace that verification process. In this example, an account-wide revocation policy runs only after the recovery flow is approved or after an authoritative incident-response decision.

## 4. Defining the exact revocation scope

A useful event must answer: what is revoked, whose is it, in which tenant, and starting from which state boundary?

| Scope | Target identifier | Expected impact |
| --- | --- | --- |
| Single token | Internal token record ID | Only that token is rejected |
| Single recovery request | `recovery_request_id` | Tokens or grants bound to that request |
| Single session | `session_id` | Corresponding session and contractually linked tokens |
| Refresh-token family | `family_id` | Members of the family are revoked, including blocking further issuance from the family |
| Entire account | `tenant_id`, `subject_id`, and new security version | Listed token classes with a version older than the new boundary |

Revoking a recovery token does not implicitly revoke refresh tokens. Revoking a refresh token does not make a JWT access token disappear from a device. Clearing a cookie in one browser also does not cut off token copies on another device. Every enforcement point needs a way to know that the corresponding permission has ended.

RFC 7009 defines the OAuth token revocation endpoint and discusses revoking related tokens per policy. The specification also acknowledges that propagation delay between servers may exist. That endpoint and internal events are two different mechanisms; a successful endpoint call is not proof that all consumers have updated their caches. [RFC 7009, Section 2.1](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.1)

### Security-version boundaries

The example uses `auth_epoch`, a monotonically increasing integer on the account. Managed token types carry the epoch at issuance time:

```text
Before recovery: account.auth_epoch = 17
Old token:       token.auth_epoch   = 17
After revoke:    account.auth_epoch = 18
Epoch condition: token.auth_epoch must equal current authoritative epoch
```

The epoch condition is part of token validation, alongside signature or secret verification, expiration, issuer, audience, purpose, and record state. Never accept a token merely because it self-declares an epoch higher than the currently known value.

In the illustrative design, a shared `auth_epoch` domain applies to recovery tokens, recovery grants, refresh tokens, access tokens, and web sessions. Thus, incrementing the epoch intentionally invalidates old permissions across all five classes. A product wanting to revoke classes independently needs separate version domains or distinct scopes with clearly documented relationships.

After the epoch increments to 18, a new valid login can issue epoch-18 tokens. If a consumer receives the increment-to-18 event late, it removes only permissions prior to that boundary; it must not perform a "delete every session currently existing upon receipt" operation that would mistakenly wipe the new session.

`occurred_at` is useful for observability, but the example does not use server clocks to determine security ordering. Two nodes can have clock skew or record events within the same time unit. The epoch must be incremented at the authoritative data store via serialized updates for the same account.

## 5. Illustrative event contract

Example event after completing recovery for suspected compromise:

```json
{
  "event_id": "evt_01_recovery_complete",
  "event_type": "account.tokens_revoked.v1",
  "schema_version": 1,
  "issuer": "account-recovery-service",
  "audience": "identity-enforcement-services",
  "tenant_id": "tenant_demo",
  "subject_id": "account_demo",
  "scope": {
    "kind": "ACCOUNT_EPOCH",
    "auth_epoch": 18,
    "token_classes": [
      "recovery_token",
      "recovery_grant",
      "refresh_token",
      "access_token",
      "web_session"
    ]
  },
  "aggregate_version": 57,
  "reason": "COMPROMISE_RECOVERY_COMPLETED",
  "occurred_at": "2026-11-23T03:00:00Z",
  "correlation_id": "recovery_request_demo",
  "policy_version": "recovery-policy-4"
}
```

These IDs are dummy data for illustration, not secrets or token values.

- `event_id` uniquely identifies an event. Retries resending the same event must preserve the ID.
- `event_type` and `schema_version` specify how to interpret the contract. Consumers must not guess the meaning of an unsupported version.
- `issuer` and `audience` represent the origin and intended recipient; JSON values must be bound to the producer's authenticated identity rather than trusted on their own.
- `tenant_id` and `subject_id` are internal identifiers. Every lookup and update must enforce tenant boundaries.
- `scope.kind` determines the target structure. For single-token scope, the contract requires a token record ID; never allow an omitted `subject_id` to implicitly mean "all accounts."
- `auth_epoch` is the new permission boundary. `aggregate_version` is the source record's change version for reconciliation; the two values must not be arbitrarily substituted for each other.
- `reason`, `correlation_id`, and `policy_version` support explaining the decision and linking to the protected recovery record.

Do not place passwords, OTPs, recovery codes, raw tokens, recovery URLs, or identity verification documents into the payload. Consumers need to identify revocation targets, not gain the ability to use user credentials. Even internal IDs can link a person's activity, so bus read access and data retention must be restricted to operational needs.

If integrating across systems using Security Event Tokens, follow an agreed profile. RFC 8417 defines the SET structure and distinguishes it from access tokens; the specification does not by itself provide ordering across multiple events. The internal JSON in the example above is not an RFC-compliant SET merely because it has event fields or is wrapped as a JWT. [RFC 8417](https://www.rfc-editor.org/rfc/rfc8417.html)

## 6. Recording state and events in the same transaction

A common bug is updating credentials first and calling the broker afterward:

```text
Change credentials -> COMMIT -> call broker -> process crashes
```

The account changed, yet the revocation event is lost. Reversing the order fails too: emitting the event first and then rolling back the transaction causes consumers to revoke permissions for a change that never completed.

The example chooses **transactional outbox**: save the event record in the same database transaction as the revocation decision. A dispatcher reads the outbox after commit and retries as needed.

```mermaid
sequenceDiagram
    participant R as Recovery Service
    participant D as Identity Database
    participant O as Outbox Dispatcher
    participant B as Event Bus
    participant C as Token Consumers
    R->>D: Lock account security state
    R->>D: Consume challenge and persist valid changes
    R->>D: Increment auth_epoch and save outbox event
    D-->>R: COMMIT
    O->>D: Read committed outbox
    O->>B: Send fixed event_id, retry as needed
    B->>C: Deliver (at-least-once / may repeat)
    C->>C: Persist revocation boundary and processed marker
    C-->>B: Ack after durable persistence
```

A recovery completion transaction in the example includes:

1. Lock the security record for the exact account, or use an equivalent version-comparison mechanism.
2. Verify the challenge belongs to the right account, matches the purpose, is unexpired, has not been consumed or revoked, and has an appropriate epoch. Verify the secret using the secure storage and validation method designed for that token type.
3. Transition the active challenge to `CONSUMED` via a conditional update; require exactly one record modified.
4. Persist approved credential changes; revoke old token records within policy scope.
5. Increment `auth_epoch` and write the event containing the new value to the outbox.
6. Commit everything; if any condition fails, roll back.

The pseudocode below illustrates only the consumption condition, not the full token verification implementation:

```sql
UPDATE recovery_token
SET state = 'CONSUMED', consumed_at = :database_now
WHERE tenant_id = :tenant_id
  AND subject_id = :subject_id
  AND id = :verified_token_record_id
  AND purpose = :expected_purpose
  AND auth_epoch = :locked_current_epoch
  AND state = 'ACTIVE'
  AND expires_at > :database_now;

-- Proceed within the same transaction only if affected_rows = 1.
-- Incrementing epoch and INSERT into outbox also belong to this transaction.
```

`verified_token_record_id` is obtained only after successful token verification; knowing a record ID is not proof of recovery authorization.

New issuance and refresh token exchange paths must also coordinate with the same security state. For instance, if a refresh flow read epoch 17 and paused, it must not issue a token effective as an epoch-18 session right after recovery commits. The simple approach in the example is locking the same account record during token issuance/exchange transactions and re-checking epoch and family state before issuing. Adding an outbox while ignoring this race still leaves a path that recreates old permissions.

If credential changes reside at an external provider, one SQL transaction cannot span both systems. A durable workflow, intermediate states, and dedicated reconciliation are required; do not announce that all domains are revoked merely because the internal step committed.

## 7. Consumer handling of duplicates, out-of-order delivery, and mid-flight failures

### Duplicate delivery must not repeat side effects

The dispatcher may send successfully and lose connectivity before persisting acknowledgment. The broker may also redeliver unacknowledged messages. Consumers must therefore tolerate the same `event_id` appearing multiple times.

One approach is a per-consumer inbox with a unique constraint on `(consumer_name, event_id)`. The processed marker and revocation boundary update must be saved in the same consumer transaction:

```text
Authenticate sender and validate event contract
BEGIN consumer transaction
    Attempt to insert event_id into inbox with unique constraint
    If event_id already processed: finish without re-applying
    If new event:
        Save minimum epoch = max(known minimum epoch, event epoch)
        Save session or token changes matching scope
COMMIT
Ack message
```

If a consumer writes to the inbox first and updates state in a separate transaction, a failure in between can cause retries to be skipped even though permissions were never revoked. If the consumer needs external side effects outside its database—such as sending notifications or closing connections on another node—it needs a durable task with its own idempotency key. Never mark external side effects done merely because the inbox row was written.

### Out-of-order delivery must not restore old permissions

Suppose two valid changes produce epoch 18 then 19. The consumer receives event 19 first, then event 18. A monotonic update keeps the boundary at 19:

```text
max(17, 19) = 19
max(19, 18) = 19
```

Do not blindly overwrite state from every received event. At the same time, do not discard an entire event merely because `aggregate_version` is lower than a seen version if the contract carries independent effects not yet applied. The "keep max" rule in the example fits epoch boundaries; a separate event revoking another family still needs to be processed for its target.

Consumers must not re-issue tokens or sign users in simply upon receiving an event. New permissions must go through normal authentication and issuance paths.

### Restarts and revocation data

Epoch boundaries and deny records must persist durably or be reloadable from the authoritative source before serving protected traffic. An empty cache after restart does not mean all tokens are valid.

For revoking a specific token, retain deny records long enough that no checkpoint will accept that token, including configured clock-skew allowances. For long-lived or renewable refresh tokens, do not purge revocation markers based solely on a short fixed TTL. For account epochs, never decrement values and never reuse account identifiers in a way that could make old permissions valid again.

## 8. JWTs and the revocation propagation window

An API checking only a JWT's signature, audience, and expiration will not automatically know that `auth_epoch` in the database just incremented. Events help only when the authentication or authorization path actually consults the revocation state updated by consumers.

| Enforcement mechanism | How revocation is detected | Limitations to document |
| --- | --- | --- |
| Reference token, state store lookup | Checks token record or suitable introspection | Caching lookup results can delay rejection |
| JWT with authoritative epoch check | Compares token epoch against account | Increases state lookups or requires bounded-staleness caching |
| JWT with token-ID denylist | Looks up revoked token IDs | Must distribute and retain deny records long enough |
| Offline-only JWT validation | Old tokens stay accepted until validator expiry | Provides no early revocation for that API |

For example, revocation commits at 10:00:00. API A applies the event at 10:00:02. API B only validates JWTs expiring at 10:05:00. One cannot claim every API cut off access within two seconds; API B has no mechanism to learn of early revocation.

A consumer knowing epoch 17 that sees a JWT with epoch 18 should also not rely solely on its cache to decide whether it is forged or valid. It must refresh from a trusted source or handle per its policy when state cannot be verified. Conversely, once it knows epoch 19, it must reject epoch-18 tokens even if event 18 arrives late.

In designs requiring fast blocking of sensitive operations, change-execution points—such as adding a passkey, changing a recovery address, or exporting recovery codes—must check fresh state at the execution boundary. Checking once when the request enters the gateway is insufficient if the request waits before writing data. Coordinate via transactions, locks, or version conditions so old permissions cannot complete operations after the chosen revocation boundary.

Operational parameters should include the maximum allowed staleness of revocation state and how to behave when exceeded. Observed high-percentile broker latency helps monitor the system, but is not an absolute guarantee of cutoff time. No finite bound can be promised if an enforcement point can use stale cache indefinitely.

## 9. Sessions, MFA, and passkeys after recovery

Access token revocation must be paired with policies for related sessions and credentials. OWASP views account recovery and changes to critical details as risk events warranting reauthentication consideration. [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#reauthentication-after-risk-events)

In the example, old epoch-17 tokens and sessions cannot be used to obtain epoch-18 permissions. A recovery grant permits only completing designated recovery actions and never turns into a full login session. Once the flow ends, the user follows the appropriate sign-in path with valid credentials.

A passkey is a registered public-key credential, not an access token. Revoking session tokens does not remove passkey registrations or TOTP secrets. If a device or authentication method is determined compromised, a separate decision is required for that authenticator record. At the same time, control the risk of an old session adding a new authenticator before access is cut off.

With WebSockets or long-lived connections, making a token unusable for new requests does not necessarily close existing connections. The connection-owning service must map the corresponding session, apply revocation boundaries, and re-verify authorization on sensitive actions. Sending a disconnect command should be safely repeatable; it does not replace server-side authorization checks.

An account signing in across multiple providers or applications may span independent session domains. Internal application events provide guarantees only in domains with corresponding consumers and enforcement mechanisms.

## 10. Protecting the event pipeline and observing outcomes

The event pipeline is part of the security mechanism. If an unauthorized party can forge an account-wide event, they can repeatedly terminate a victim's sessions. If a consumer accepts the wrong tenant or target, impact can spill beyond the account undergoing recovery.

The illustrative design requires:

- Producers have an authenticated service identity and permission to emit specific event types; public clients must never write directly to this topic.
- Consumers verify origin, schema version, tenant, scope, and required fields before mutating data. Invalid payloads enter an observable error-handling flow.
- Transport channels protect integrity and confidentiality per the deployment model. If end-to-end proof across multiple intermediaries is needed, use message authentication suited to the agreed contract.
- Read permissions on outbox, inbox, bus, and logs are restricted. Never write tokens or sensitive identity dossiers into error logs.
- Retries use rate limits and backoff; failed records are never silently dropped. Unprocessable events must have a path for root-cause remediation and safe replay.

Operational statuses should be stated at the exact level of evidence available:

| Status | What can be concluded | What cannot yet be concluded |
| --- | --- | --- |
| Revocation transaction committed | Authoritative source changed state | All consumers have applied it |
| Outbox pending dispatch | Durable event awaits distribution | Event has reached destinations |
| Broker acknowledged receipt | Broker accepted per its guarantees | Token validators changed decisions |
| Consumer persisted new epoch | That consumer updated durable state | All downstream enforcement nodes refreshed caches |
| Enforcement point rejects old token | Old access blocked at observed point | All out-of-scope systems also revoked |

Useful metrics include the age of oldest undispatched outbox records, commit-to-consumer-apply latency, redelivery counts, schema errors, revocation cache age, and requests rejected due to stale epochs. Correlation keys should be `event_id`, `correlation_id`, and controlled internal identifiers rather than emails or raw tokens.

If the broker goes down, committed source decisions must not be rolled back merely to make old sessions work again. The dispatcher keeps retrying; operations needing fresh state use authoritative checks or fail-closed policies when state cannot be verified. Feedback to users and operators must reflect which scope has completed and which is still propagating.

## 11. Progression of a recovery incident

Suppose an account is at epoch 17, with web session S1, refresh-token family F1, and two recovery requests R1 and R2.

1. The user completes verification for R2 under the suspected-compromise recovery policy. Creating R1 or R2 earlier did not by itself revoke S1.
2. The R2 completion transaction consumes the used token, persists new credentials, revokes old permissions within policy scope, and raises the epoch to 18. The same transaction writes event E1 to the outbox.
3. Every authoritative recovery-token verification path rejects the old R1 token by state or epoch, even though the email containing R1's link remains in the inbox.
4. The Authorization Server rejects token exchanges from F1; the Session Service terminates S1. APIs apply epoch rules or denylists per contract to block old access tokens.
5. A consumer receiving E1 twice still keeps boundary 18. If the user signs back in legitimately and obtains epoch-18 session S2, delayed delivery of E1 does not mistakenly revoke S2.
6. If an API validates JWTs offline only, old tokens may remain accepted until expiration. That is a limitation of that API's enforcement mechanism and must be addressed when product requirements demand earlier cutoff.

The core of the design is consistency across **authoritative decisions, revocation scope, durable event records, and actual enforcement checks**. Only when these four parts share clear contracts can the recovery flow reduce the risk of an old-token holder retaining control after the account owner completes recovery.