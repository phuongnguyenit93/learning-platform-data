# Auditing MFA Changes

## 1. Why do MFA changes require a dedicated audit trail?

An administrative account uses TOTP. After a browser session is hijacked, someone requests changing MFA methods and adds a new security key. If the system records only "update succeeded," operations struggle to answer who performed it, which factor changed, which evidence was verified, and whether the account owner was notified.

**Auditing MFA changes** is the process of creating, protecting, and utilizing evidence regarding actions that modify an account's multi-factor authentication capabilities. Scope covers more than sign-ins: adding an authenticator, replacing a device, revoking a factor, reissuing recovery codes, or granting an MFA exception can all affect identity control.

In an IAM platform, auditing supports credential lifecycle management, recovery handling, privilege governance, and incident investigation. It links authentication to accountability for users, administrators, helpdesk, automated services, and identity providers. Auditing does not itself grant or revoke permissions; access decisions must still be enforced by account state, policies, and relevant RBAC/ABAC mechanisms.

After this lesson, learners will be able to:

- Identify MFA changes requiring logging and distinguish action phases.
- Design events answering who, what, for which account, when, and on what basis.
- Exclude authentication secrets from audit data.
- Keep audits consistent with credential changes and handle failed forwarding.
- Control access to evidence, detect tampering, and build contextual alerts.
- Use an event sequence to investigate an MFA change denied by the account owner.

## 2. Defining event scope

### 2.1. MFA changes are more than enable or disable

| Action category | Examples to record | Useful change details |
|---|---|---|
| Enrollment | Start TOTP binding, confirm new WebAuthn key | Factor type, internal identifier, confirmation phase. |
| Replacement | Swap TOTP phone, replace lost key | Old and new factors, states, flow, and replacement basis. |
| Revocation | Remove a key, disable compromised factor | Revocation scope and controlled reason. |
| Account policy | Enforce MFA, grant temporary exemption or disable | Scope, exemption expiry, policy, and approver if any. |
| Recovery codes | Issue new set, revoke old set, use one code | Generation, internal code ID, outcome, and purpose. |
| Recovery | Helpdesk MFA reset, complete re-enrollment | Actor, target account, support case, and decision evidence. |
| Code delivery channel | Change phone or address used for related method | Object reference and scrubbed verification state. |

Organization-level policy changes must also be considered. An administrator dropping MFA requirements for an entire group can impact many accounts without directly editing individual authenticator records.

For group policies, record the event on the policy object and target scope. Never fabricate thousands of "user disabled MFA" events when users did not perform that action.

### 2.2. Distinguish request, verification, and effective state

```text
REQUESTED -> CHALLENGED -> VERIFIED -> COMMITTED
                 |            |
                 +-> REJECTED  +-> CANCELLED or EXPIRED

After COMMITTED:
NOTIFICATION_QUEUED -> DELIVERED or DELIVERY_FAILED
```

This is an illustrative phase model, not a requirement to use these exact names. What matters is that semantics are defined and consistent across components.

Displaying a TOTP QR does not mean TOTP has been confirmed working. An HTTP 200 response might mean only that UI initialization succeeded. A `COMMITTED` event must reflect that the change took effect at the authoritative data source.

Similarly, creating a notification task differs from the delivery service accepting it, delivering it, or the user reading it. Never collapse these states into an undefined `notified=true` flag.

### 2.3. Record unsuccessful actions too

MFA change requests rejected for insufficient evidence, wrong permissions, or exceeded attempt limits can help detect suspicious behavior. They must be distinguished from successful changes to avoid confusion during investigations.

Do not copy every technical request into business audits. Select points meaningful to security decisions, using operational logs and traces for diagnostics within controlled boundaries.

## 3. Which questions must an event answer?

### 3.1. Core fields

| Question | Illustrative field | Notes |
|---|---|---|
| What event? | `event_id`, `event_type`, `schema_version` | Deduplication IDs do not necessarily represent ordering. |
| When? | `occurred_at`, `recorded_at` | Distinguish business event time from ingestion time. |
| Where? | `producer`, `tenant_ref`, `environment` | Preserve tenant and environment boundaries. |
| Who acted? | `actor_type`, `actor_ref` | Users, support, admins, and services carry different roles. |
| Who was affected? | `subject_ref` | May differ from actor. |
| What changed? | `factor_ref`, `factor_type`, `policy_ref` | Use internal IDs, never secrets as correlation keys. |
| How did it change? | Before/after state or affected reference list | Store only data permitted for disclosure. |
| On what basis? | `authorization_ref`, `policy_version`, `reason_code` | Link to server-verified decision. |
| In which flow? | `flow_ref`, `request_ref`, `case_ref` | Aids event correlation without raw session tokens. |
| What outcome? | `phase`, `outcome`, `security_version` | Distinguish failed, pending, and committed. |

Per [OWASP Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#event-attributes), event data should suffice to establish time, source, subject, and action. For MFA audits, select specific fields based on investigative questions and architecture rather than whatever a framework happens to emit.

### 3.2. Actor and affected account are two distinct entities

If support staff revokes TOTP for a user, `actor_ref` is the agent or executing service identity, while `subject_ref` is the modified user. Recording the target account as actor erases operator accountability.

In approval or delegation flows, references for requester, approver, and executing entity may also be needed. Never infer that whoever holds a direct service token was the business decision-maker.

The actor must be established from authenticated identity and context. Never take a `changedBy` field in client JSON as sole proof. An ID inside a payload is merely self-declared data until the server verifies relationships and permissions.

### 3.3. Example of a committed event

Values below are synthetic data:

```json
{
  "schema_version": 1,
  "event_id": "ccfd2b0e-fb97-4c4a-8509-27f22eebd343",
  "event_type": "MFA_FACTOR_REVOKED",
  "occurred_at": "2026-01-15T03:04:05Z",
  "producer": "identity-service",
  "tenant_ref": "tenant-demo",
  "actor_type": "SUPPORT",
  "actor_ref": "support-demo",
  "subject_ref": "subject-demo",
  "factor_ref": "factor-demo",
  "factor_type": "TOTP",
  "phase": "COMMITTED",
  "outcome": "SUCCESS",
  "change": {"from": "ACTIVE", "to": "REVOKED"},
  "reason_code": "VERIFIED_DEVICE_LOSS",
  "authorization_ref": "decision-demo",
  "flow_ref": "flow-demo",
  "case_ref": "case-demo",
  "policy_version": "mfa-change-v4",
  "security_version": 18
}
```

This event does not say all sessions were revoked, all notifications were delivered, or account recovery finished. Those outcomes require separate events or evidence when part of workflow scope.

## 4. Record sufficient evidence and keep secrets out of audits

### 4.1. Never record data that can become a credential

| Data | Handling in audits |
|---|---|
| TOTP seed, `otpauth` URI, QR containing seed | Never log. Use `factor_ref` and state. |
| User-entered OTP | Never log value; record only verification result and reason code. |
| Recovery codes or code verifiers | Use `code_id`, generation, and outcome. |
| Passwords or reset tokens | Never record in events. |
| Cookies, access tokens, refresh tokens | Use internal correlation IDs granting no access. |
| Phone numbers or emails | Keep only masked portions if needed or safe references. |
| Self-reported device names and user-agents | Bound length, sanitize, and encode appropriately where displayed. |

Audits do not need before/after secrets to prove a change. For instance, proving "TOTP A revoked, TOTP B confirmed" does not require retaining A's or B's seed in history.

Public keys also should not automatically be copied in full to every audit store. Use internal credential references if sufficient, and consider cross-system identity linkability when deciding whether to store extra fields.

### 4.2. Before/after state must be selectively chosen

Record security-meaningful changes: `PENDING` to `ACTIVE`, `ACTIVE` to `REVOKED`, remaining usable factor counts, recovery code generations, or exemption deadlines.

Never serialize full `User` or `MfaCredential` entities for diffing hoping filters will mask every secret. A newly added entity field can slip into audits without anyone updating redaction rules.

An allowlist-based schema reduces this risk. When adding fields, update schemas and verify consumers under explicit versioning.

### 4.3. Time source, IP, and correlation

Business timestamps should come from the server or authoritative source; client timestamps may be kept as declared metadata if needed, never substituting for verified timestamps. Store timestamps with timezone or UTC, synchronize clocks, and monitor skew.

Proxy-derived IPs must follow trusted proxy configuration. Never treat arbitrary caller-supplied `X-Forwarded-For` values as verified origin addresses. IP-derived geolocation is only a signal, not conclusive proof of who acted.

A server-managed `request_ref` or `flow_ref` helps link related events. Distinguish correlation references from bearer tokens: holding a correlation ID must never grant session access or continue recovery.

## 5. Keeping audits consistent with MFA changes

### 5.1. Both naive write orders can fail

```text
Log success -> update MFA fails
    => success evidence exists for a change that never happened

Update MFA succeeds -> write audit fails
    => state changed without corresponding evidence
```

A log line before calling a repository does not prove a transaction committed. Conversely, a logger call after commit can be lost if the process crashes between the two steps.

### 5.2. Persist changes and audits in the same transaction

Pseudocode for a change requiring durable auditing:

```text
verify session, additional evidence, and MFA change authority
check attempt limits and flow state

begin transaction
    lock or check version of related account/credential
    confirm change conditions remain valid
    apply MFA change
    increment security_version per design
    construct COMMITTED audit event from actual state
    save audit event and outbox record in the same transaction
commit

after commit:
    forward event to central audit store
    create or execute notifications per workflow
    monitor each task outcome
```

If an audit record is mandatory for this change type and cannot be saved in the transaction, the change must not report success. This is a design choice for sensitive mutation paths, not a rule that every diagnostic log error must halt the whole application.

If the central audit store is unreachable yet the durable outbox persisted alongside the change, the system can retry forwarding per policy. Bound backlog duration and plan actions when buffers no longer meet stated guarantees.

### 5.3. Deduplication and out-of-order events

Consumers can receive an event multiple times. Use `event_id` and idempotent handling so changes, notifications, or alerts are not duplicated. Retrying event delivery is not a new MFA change.

`security_version` or per-account sequence numbers can help detect missing events and reconstruct timelines. Random UUIDs cannot express commit order. Timestamps can also collide or drift across servers.

Do not force a single global order across all tenants if business needs do not require it. Clearly define the scope within which versions apply and how backfills or late arrivals are handled; a version jump is meaningful only when you know which change types share that counter.

## 6. Java example: allowlist-based audit model

The Java 17 snippet below illustrates a DTO for a committed change. Reference fields must originate from verified server context and entities. The DTO contains no seeds, OTPs, tokens, or request payloads.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;
import java.util.regex.Pattern;

public record MfaCommittedEvent(
        UUID eventId,
        Instant occurredAt,
        String tenantRef,
        Actor actor,
        String subjectRef,
        Action action,
        FactorType factorType,
        String factorRef,
        UUID flowRef,
        String authorizationRef,
        String policyVersion,
        long securityVersion) {

    private static final Pattern INTERNAL_REF =
            Pattern.compile("[A-Za-z0-9._:-]{1,80}");

    public enum ActorType {
        SELF_SERVICE, ADMIN, SUPPORT, SYSTEM
    }

    public enum Action {
        FACTOR_BOUND, FACTOR_REVOKED, FACTOR_REPLACED
    }

    public enum FactorType {
        TOTP, WEBAUTHN, RECOVERY_CODES, SMS
    }

    public record Actor(ActorType type, String ref) {
        public Actor {
            Objects.requireNonNull(type);
            requireInternalRef(ref);
        }
    }

    public MfaCommittedEvent {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(occurredAt);
        Objects.requireNonNull(actor);
        Objects.requireNonNull(action);
        Objects.requireNonNull(factorType);
        Objects.requireNonNull(flowRef);
        requireInternalRef(tenantRef);
        requireInternalRef(subjectRef);
        requireInternalRef(factorRef);
        requireInternalRef(authorizationRef);
        requireInternalRef(policyVersion);

        if (securityVersion < 0) {
            throw new IllegalArgumentException("Invalid security version");
        }
    }

    private static void requireInternalRef(String value) {
        if (value == null || !INTERNAL_REF.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid audit reference");
        }
    }
}
```

### 6.1. What this model protects and what remains to implement

Enums reduce free-form strings. Format and length checks restrict control characters in references per illustrative conventions. Error messages do not echo caller inputs, avoiding extra channels for logging sensitive data.

Regex is not a secret scanner: a token can coincidentally match the pattern. Therefore, DTO creators must intentionally choose internal identifiers and never pass secrets into `ref` fields.

This model covers only a subset of authenticator changes. Failure events, policy updates, recovery code rotations, or multi-factor changes need their own suited data structures. Never cram everything into a free-text notes field merely to reuse one DTO.

Serializers must emit properly structured output, such as JSON, rather than manual string concatenation. When rendered on audit screens, data must be output-encoded for the target context. Structured logging alone does not eliminate log injection or XSS in log viewers.

### 6.2. Build the object from actual state

Events are constructed after the service confirms a successful state transition and saved in the same mutation transaction. Naming a class `CommittedEvent` does not itself make a transaction committed: publish externally only after the datastore confirms commit, such as via an outbox.

`authorizationRef` points to a verified decision; it is not a client-declared approval code. When valid evidence is absent, emit a separate denial event without modifying MFA state.

When replacing an old TOTP with a new factor, you can record an overarching operation event plus child events sharing `flowRef`. Explicitly state which factor activated, which was revoked, and whether it occurred in one atomic transaction or multiple controlled steps.

## 7. Protecting audit integrity and access rights

### 7.1. Reduce ability to alter one's own evidence

Applications modifying MFA normally need only append permissions, not edit or delete rights across history. Support staff authorized to reset MFA also do not automatically get to erase evidence of those actions.

| Role | Appropriate need-based permissions |
|---|---|
| Mutation-producing service | Write events within defined scope. |
| Forwarder | Read queue, transmit events, and record delivery status. |
| Support agent | View necessary history for authorized support accounts. |
| Security team | Query and correlate events within investigation scope. |
| Retention administrator | Execute retention/deletion policy with separate permissions and controls. |
| End user | View scrubbed history of their own account, if supported by product. |

Enforce these permissions at APIs and datastores with tenant boundaries. Hiding a button in the UI does not stop direct queries from reading another account's history.

### 7.2. Append-only does not mean absolute immutability

An `INSERT`-only table for the application reduces accidental edits, yet database administrators can still bypass it. If threat models include compromised DBAs, consider independent copies, immutable storage with retention locks, separation of duties, and integrity checks.

A hash chain can help detect record modification when a trusted checkpoint exists. If an attacker can edit the whole chain and the checkpoint, they can recompute the chain. Tail truncation is also hard to detect without an independently held chain tip.

Signatures, HMACs, or integrity tags are meaningful only when keys, signed scope, canonicalization, and checkpoints are protected. Never claim "tamper-proof" merely because each row adds a hash column.

### 7.3. Audits are also sensitive data to protect

MFA history can reveal whether users are in recovery, which authenticator types they use, and when support intervened. That data can aid targeting if broadly readable.

Encrypt in transit, protect data at rest, and control readers. Monitor queries, exports, and admin actions on the audit store itself. Exports and backups must inherit corresponding policies rather than becoming less protected copies.

Never overwrite old events to "fix history." If wrong classifications or references are found, append a corrective event citing the original record and reason under controlled procedures. Deletion under retention policy is a separate process requiring proper execution and proof of scope.

## 8. Change notifications and delivery proof

### 8.1. Notifications help users detect unauthorized events

[NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html) requires notification independent of the binding transaction when linking a new authenticator and specifies notifications for related account events. For audits, preserve links between changes and notifications rather than treating an on-screen toast as complete evidence.

Notifications can state change type, timestamp, appropriately masked account, and how to report unrecognized activity. They should never contain seeds, recovery codes, or links allowing unguarded MFA removal.

If the notification channel itself was modified in the same flow, assess whether previously established channels remain trustworthy per policy. Notifying only a new address supplied by the actor can keep the rightful owner unaware they just lost control.

### 8.2. Track states separately

```text
MFA_CHANGE_COMMITTED
    |
    +-> MFA_NOTIFICATION_QUEUED
            |
            +-> MFA_NOTIFICATION_PROVIDER_ACCEPTED
                    |
                    +-> MFA_NOTIFICATION_DELIVERED
                    or MFA_NOTIFICATION_FAILED
```

These states are only examples. If a provider does not support delivery confirmation, never synthesize a `DELIVERED` event. Delivery webhooks must have their origin verified and map to the right message; client-declared data is insufficient to confirm delivery.

Notification failure does not make a committed change record vanish into "never happened." Keep the two facts separate and handle retries, alerts, or follow-up restrictions per policy. Never restore an old authenticator simply because an email failed to send.

## 9. Detecting suspicious change sequences

### 9.1. Alerts need context

| Sequence or signal | Investigation question |
|---|---|
| MFA reset followed immediately by new factor addition | Did recovery have sufficient evidence and the right actor? |
| Recovery channel changed, codes rotated, then MFA disabled | Is there an identity-takeover chain? |
| One support actor resets many accounts quickly | Legitimate support wave, automation bug, or privilege abuse? |
| MFA exempted on privileged account then new token minted | Who approved the exception and how was authority used? |
| Many committed changes without notifications | Pipeline outage or tampering with notification paths? |
| Credential state changed with no matching audit | Write path bypassing service or missing evidence from error handling? |

Do not conclude intrusion solely from a new IP or off-hours timestamp. Shift support, device migrations, or approved jobs happen. Alerts should surface evidence, confidence, and review workflows rather than just a "dangerous" label.

### 9.2. Reconcile against source state

A reconciliation job can compare committed change versions against the event ledger and audit-store ingestion status. You need a source baseline or watermark to know what is expected; counting rows in a SIEM alone does not prove every change arrived.

If a migration or direct administrative operation is permitted, it must also emit corresponding evidence per procedure. Admin APIs, batch jobs, and support tools must never become unobservable blind spots.

Distinguish in-flight events from lost events. Lag exceeding thresholds warrants alerting, yet never synthesize fake success events just to make numbers match.

### 9.3. Controlled response

An alert can open a case, require additional verification, or trigger an approved containment workflow. Audits are decision inputs; avoid letting a caller-producible sequence auto-lock arbitrary accounts.

If sessions, authenticators, or privilege exceptions must be revoked, emit new events for that decision and outcome. Investigators need to see both the initial change and the remediation, not only the account's final state.

## 10. Investigation scenario: user denies changing MFA

A user reports a new security key does not belong to them. History contains these relative milestones:

| Milestone | Observed evidence |
|---|---|
| T0 | An MFA reset request is created via the support portal. |
| T1 | Support decision is approved and references a specific flow. |
| T2 | Old TOTP is revoked with support service as actor and user as subject. |
| T3 | A new WebAuthn key is confirmed and bound. |
| T4 | Notification task is created but delivery fails. |
| T5 | A new session calls an API issuing an integration token. |

Questions to resolve include who requested it, who approved it, on whose behalf the service acted, whether support evidence was valid, and in which flow the new key was bound. Never infer T0 already altered MFA; effective change evidence sits at T2 and T3.

T4 explains why the user might not have received notification, yet does not itself prove they did not authorize the change. T5 must be correlated with session and token audits to assess impact; MFA change audits alone do not capture all business activity.

If the new key is confirmed unauthorized, revocation must emit its own event and handle related sessions and tokens within incident scope. Never delete T3 to make history look as if the key never existed.

In investigations, always state the time range checked, systems with data, ingestion lag, and missing evidence. Never treat "not found" as "definitely did not happen" when a log source has not been collected.

## 11. Retention management and linked systems

### 11.1. Retention periods by purpose

Event retention must match investigative needs, organizational requirements, and defined applicable regulations. No single day count fits every system. You can separate hot-query data, long-term archival data, and legal/incident-hold data for specific cases.

Upon expiration, handle copies, exports, and backups under corresponding policies. When holding data for an active investigation, record decision authority and hold scope. Never retain everything forever solely because it carries an audit label.

### 11.2. SSO and external event sources

If the IdP owns MFA, factor binding or revocation occurs at the IdP. Applications may need to ingest audits via APIs, webhooks, or provided central pipelines. They cannot prove all MFA changes from local OIDC login logs alone.

When ingesting events, preserve original event reference, source, source timestamp, and ingestion timestamp. Verify sender authenticity, map subjects by issuer and namespace, and deduplicate if webhooks and sync jobs receive the same event.

If an external source provides only "MFA reset" without a detailed actor, record that limitation. Never fill actor with the end user or mark notified status just to satisfy an internal schema.

### 11.3. Scoped and categorized auditing

User MFA changes differ from rotating workload client secrets or certificates. Shared audit infrastructure can be used, provided event types and policies fit each identity type.

Identity linking history, role changes, or ABAC policy edits can also relate to an incident. Use correlation identifiers to join evidence rather than copying everything into an oversized, unwieldy MFA record.

## 12. Scenarios to verify during implementation

| Scenario | Expected outcome |
|---|---|
| Initialize TOTP without confirming | No event asserting the factor became active. |
| Invalid MFA change evidence | Appropriate denial recorded; credentials unchanged. |
| Mutation transaction rolls back | No success audit emitted for that change. |
| Cannot persist mandatory audit inside transaction | Does not report change success per chosen policy. |
| Central audit store disrupted | Durable evidence retained and forwarded later; backlog monitored. |
| Consumer receives same event multiple times | Does not duplicate changes or alerts beyond design. |
| Events arrive out of order or delayed | Can correlate exact version scope and distinguish source vs. ingestion time. |
| Client asserts actor, tenant, or timestamp | Never replaces server-verified context. |
| Two changes execute concurrently | Audit reflects exact outcome and ordering confirmed by state store. |
| Device name contains control chars or HTML | Does not forge log entries or execute code in audit viewer. |
| Request logging, tracing, and error logs enabled | Does not capture seeds, OTPs, recovery codes, or bearer tokens. |
| Support agent views out-of-scope account | Blocked and audit access monitored accordingly. |
| Provider confirms only notification acceptance | Never logged as delivered or read by user. |
| Actions via admin API or batch jobs | Corresponding evidence recorded with accurate actor type. |
| Altering a field in audit store or deleting partial history | Protection and detection controls operate per chosen risk model. |

These scenarios serve as implementation criteria. Synthetic accounts, authenticators, and events can be used; real user secrets must never appear in test reports.

## 13. Common design mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Logging only "MFA updated" | Unknown actor, scope, or effective state | Define event schemas and semantics. |
| Logging intact before/after entities | Can leak seeds or tokens into history | Explicitly pick allowlisted fields. |
| Logging success before commit | False evidence when transaction fails | Save audit with mutation and publish post-commit. |
| Emitting events without tracking delivery | Missed evidence loss or backlog | Use outbox, deduplication, and lag metrics. |
| Letting MFA-reset staff edit their own history | Hard to establish accountability on abuse | Separate duties and keep protected copies. |
| Calling hashed tables absolutely immutable | Overstates tamper resistance | Protect checkpoints, keys, and admin privileges. |
| Treating email send as user notified | Hides delivery failures | Separate queued, provider accepted, and actual delivery. |
| Auditing only the main UI flow | Misses mobile, support, and automation | Place logging at the authoritative mutation point. |
| Concluding no event happened from missing logs | May miss delayed data or uncollected sources | State boundaries and cross-check source state. |

## 14. Design exercise

A platform has three MFA change paths: user self-service, helpdesk reset via support cases, and event sync from an IdP. Data flows through an outbox to a central audit store; user notifications are handled by another service.

Design the event for replacing TOTP with a WebAuthn key. Clarify actor and subject, effective state, authorization evidence, retained before/after fields, transaction boundaries, and notification linkage.

Then examine transaction rollback, duplicate consumer delivery, delayed IdP webhooks, and a user denying the change when notification delivery failed. The design must state what can be asserted from each event, what evidence remains missing, and who is permitted to read or amend history.
