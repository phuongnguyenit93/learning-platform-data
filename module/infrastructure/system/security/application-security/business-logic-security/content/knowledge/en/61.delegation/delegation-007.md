# Delegation audit — Audit trails for delegated actions

## 1. Audit must explain who used whose authority

In the **Delegation** chapter, auditing is the structured recording of evidence across the issuance, modification, usage, and revocation of delegated authority. The goal is not merely knowing "a request succeeded", but explaining how a business effect was authorized and executed.

For example, manager A delegates to B the authority to approve refunds at store S1. B approves a request; a worker then dispatches a command to the payment provider. If logs record only "A refunded successfully", the system has lost both the identity of the person who actually acted and the distinction between approving and transferring funds.

A useful trail must answer:

- Who actually performed the action, and did any service act as an intermediary?
- Which grant, version, and source authority did that person rely on?
- Which object, amount, and content were they permitted to operate on?
- Which policy was applied and what was the check outcome?
- Does the decision represent only permission granted, a committed state change, or an external side effect?
- Was the grant modified, expired, or revoked before the decision boundary?
- Were there retries, duplicate events, missing events, or signs of log tampering?

Auditing supports investigation and anomaly detection. It does not replace authorization, the state machine, transactions, or business invariant checks.

## 2. Which events must be recorded?

### 2.1. Delegation authority lifecycle

| Event category | Information to explain |
|---|---|
| Grant proposal and issuance | Who proposed, who was authorized to issue, issued to whom, under what scope |
| Grant activation or acceptance | Which conditions were satisfied, which version took effect |
| Scope modification | How before/after differ, who authorized expansion or narrowing |
| Suspension and restoration | Reason, decision-maker, effective timestamp |
| Revocation | Who requested, when revocation took effect, post-change authority version |
| Expiration | Finalized deadline and when the system recorded expiration |
| Redelegation | Parent/child grant relationship, provenance, and transfer conditions |
| Source authority change | Which grants may be affected and handling policy |

Do not log "revoked" merely upon receiving a revocation request. If the workflow still awaits confirmation or synchronization, distinguish the request from the effective state.

Similarly, a late job running at 10:05 noting a grant expired at 10:00 must not make 10:05 the authority termination time. Effective deadline and observation time are two distinct facts.

### 2.2. Usage and business outcomes

Event names must reflect exactly what has been proven:

| Illustrative event | Meaning |
|---|---|
| `DELEGATED_ACTION_DENIED` | An attempt was rejected; asserts no business effect occurred |
| `DELEGATED_APPROVAL_COMMITTED` | Approval decision was durably persisted into business state |
| `EXECUTION_COMMAND_COMMITTED` | Immutable execution command was accepted inside the transaction |
| `EXECUTION_SUBMITTED` | Evidence exists that the command was sent to the processor |
| `EXECUTION_CONFIRMED` | External outcome was verified per contract |
| `EXECUTION_OUTCOME_UNKNOWN` | Insufficient evidence to conclude outcome |
| `IDEMPOTENT_RESULT_RETURNED` | Returned prior result without executing a new intent |

This is an illustrative application naming set, not a mandatory protocol standard.

Do not use a generic `SUCCESS` event for all stages. An authorization check returning allow does not prove the transaction committed; a dispatched command does not prove funds were successfully refunded.

## 3. Recording exact identities and authority paths

### 3.1. Do not lose the actor

Fields may include:

| Field | Semantics to define clearly |
|---|---|
| `actorPrincipalId` | Authenticated principal who actually performed the business operation |
| `delegatorPrincipalId` | Principal who issued the direct grant used |
| `sourceAuthorityOwnerId` | Principal providing the root source authority if chained |
| `executingService` | Service executing or recording the event |
| `initiatingActorId` | Person who initiated the command, if the task runs asynchronously |
| `grantPath` | Grant path and versions from source to actor |

With A -> B -> C:

~~~text
Acting principal: C
Direct grantor to C: B
Root source principal: A
Grant path: grant A->B, then grant B->C
~~~

A service account sending a command does not replace C's identity in business history. Conversely, do not record the running service as C if it merely acted on a command C initiated.

RFC 8693 distinguishes delegation from impersonation and describes the actor claim during token exchange. Application auditing must specify how verified authentication context maps to its own fields; never infer every field from a single claim. [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html)

### 3.2. Separate verified data from self-declared data

Do not take fields like these from the request body and log them as truth:

~~~json
{
  "actorPrincipalId": "director-a",
  "delegatorPrincipalId": "director-b",
  "decision": "ALLOW",
  "approvedAmount": "100000000",
  "policyVersion": "trusted-policy"
}
~~~

The actor comes from authentication context; grant and authority source come from verified data; amount and object come from the business snapshot.

If a request tries to use someone else's grant, a claimed reference may be logged for investigation, yet must be distinguished from a verified grant. Never attribute the action to the targeted grant owner.

If authentication has not succeeded, do not fabricate a verified actor. An authentication-failure event and an authenticated-principal-denied-delegation event have different meanings.

### 3.3. Correlation IDs are not proof of identity

Request IDs, trace IDs, and client-sent metadata are helpful for linking events. They do not prove who the caller is or who granted authority.

Bound the size, format, and origin of these values. If retaining a client-supplied ID, distinguish it from server-generated IDs; never let callers spoof correlation IDs to make audit logs appear as actions from another session.

## 4. Preserving decision evidence at use time

### 4.1. Do not reconstruct the past from current configuration

Suppose B approved at 09:10 using grant version 3. At 09:30, the grant is narrowed to version 4.

If an investigation loads the current grant and applies it to the 09:10 action, the system may falsely conclude B exceeded scope.

Preserve or reference immutable evidence of:

- Grant and version used, including relevant parent grants.
- Source authority and explainable version or snapshot.
- Computed effective scope: action, tenant, unit, currency, caps, and time window.
- Policy, separation-of-duties rules, and applicable conditions.
- Object content, amount, and version on which the decision relied.
- State and timestamp at the decision boundary.
- Authority-validity checking mechanism, including freshness bounds if any.

Not all data must be copied inline into every event. References to protected immutable snapshots with appropriate retention periods can be used.

A reference pointing to a record that gets overwritten or deleted early cannot explain the past.

### 4.2. Record both granted scope and actual scope used

A grant may cover multiple stores, while a specific action involves only S1. Both what the grant permitted and which portion was used this time must be known.

For refunds, the snapshot may contain:

~~~text
request ID and contentVersion
original transaction and store on server
amount, currency, refund destination per valid relationship
action performed
grant ID/version and source path
policyVersion
limit envelope and hold-record reference if applicable
~~~

Never log merely a string "valid scope". Investigations need sufficient data to verify why it was valid.

### 4.3. Stable reason codes, changeable messages

Use reason codes such as:

~~~text
DELEGATION_EXPIRED
DELEGATION_REVOKED
ACTION_OUT_OF_SCOPE
RESOURCE_OUT_OF_SCOPE
SOURCE_AUTHORITY_INVALID
SELF_APPROVAL_FORBIDDEN
CONTENT_VERSION_MISMATCH
~~~

Codes support querying and detection. Display messages can be translated or reworded without losing classification.

Internal details need not all be returned to the client. Audit logs must have appropriate read permissions; they must not serve as a public channel to probe grants or resources of other tenants.

## 5. A structured audit event

### 5.1. Example committed event

~~~json
{
  "eventId": "event-example-001",
  "schemaVersion": 1,
  "eventType": "DELEGATED_APPROVAL_COMMITTED",
  "tenantId": "merchant-example",
  "decisionId": "decision-example",
  "operationId": "operation-example",
  "occurredAt": "2026-11-22T09:10:00Z",
  "recordedAt": "2026-11-22T09:10:00Z",
  "actorPrincipalId": "person-b",
  "delegatorPrincipalId": "person-a",
  "sourceAuthorityOwnerId": "person-a",
  "executingService": "refund-service",
  "authority": {
    "delegationId": "delegation-example",
    "delegationVersion": 3,
    "grantPath": [
      {"grantId": "delegation-example", "version": 3}
    ],
    "sourceSnapshotRef": "authority-snapshot-example",
    "effectiveScopeRef": "scope-snapshot-example",
    "policyVersion": "refund-delegation-v2"
  },
  "target": {
    "type": "REFUND_REQUEST",
    "id": "refund-example",
    "contentVersion": 4,
    "snapshotRef": "refund-snapshot-example",
    "amount": "1500000",
    "currency": "VND"
  },
  "action": "REFUND_APPROVE",
  "outcome": "COMMITTED",
  "reasonCode": "POLICY_SATISFIED",
  "requestId": "request-server-example"
}
~~~

Values are hypothetical data. The event asserts the approval decision committed, not that funds were transferred.

`schemaVersion` is the event structure version. It differs from grant version, object content version, and policy version.

### 5.2. Purpose-specific IDs

| ID | Purpose |
|---|---|
| `eventId` | Uniquely identifies one event; unchanged on replay |
| `decisionId` | Links authorization check evidence to the related outcome |
| `operationId` | Identifies the accepted business intent or operation |
| `delegationId` and version | Identifies the grant used |
| Target ID and `contentVersion` | Identifies the exact approved content |
| `requestId` | Correlates logs of a single call |
| Command or provider operation ID | Links execution command and external outcome |

One operation may have multiple retry requests and multiple events across stages. Never use a request ID as the unique identifier for an entitlement or payout.

IDs can still be sensitive data in specific contexts. Do not assume replacing human names with IDs eliminates all protection requirements.

## 6. Writing audit logs in the same business transaction

### 6.1. Avoiding gaps between state change and trail recording

Two error-prone implementations:

~~~text
A. Log "approval succeeded", then commit business change.
   -> Commit fails yet log still looks as though it succeeded.

B. Commit business change, then call audit system over network.
   -> Process crashes between steps, real transaction exists without audit.
~~~

For sensitive operations, one approach is storing the business change and the audit event in the same local transaction. That same transaction writes an outbox entry to forward the event to a central search store.

~~~text
BEGIN
  - Verify and coordinate grant, source authority, and target object.
  - Verify scope, state, and content version.
  - Verify idempotency and business invariants.
  - Record approval decision or business command.
  - Write audit event for this change.
  - Write outbox referencing the same eventId.
  - Save idempotency result.
COMMIT

After commit:
  - Publisher forwards event from outbox.
  - Central audit store receives and handles duplicates safely.
~~~

An event named "committed" can be prepared before commit, yet it becomes committed evidence only when that record actually resides inside a successful transaction. A stdout log printed before commit does not carry the same guarantee.

### 6.2. Audits of denied events must not vanish on rollback

If a denial event is written inside a transaction and then an exception rolls back the whole transaction, that event may be lost with it.

A durable write path is needed for denied attempts: an appropriate independent transaction, a confirmed security event channel, or another explicitly designed mechanism. That path must never accidentally commit the rejected business change.

Distinguish:

~~~text
DELEGATED_ACTION_DENIED:
    An attempt occurred and was not permitted to execute.

TRANSACTION_ABORTED:
    Operation did not commit as far as the system knows.

DELEGATED_APPROVAL_COMMITTED:
    A business change committed.
~~~

Never mark committed when only the authorization check passed. If commit status is unknown due to connection loss, query/reconcile by operation ID before concluding.

### 6.3. Behavior when the audit system fails

| Failure | Behavior in illustrative design |
|---|---|
| Cannot write mandatory audit in local transaction | Do not commit that sensitive operation |
| Central store temporarily unavailable while local audit and outbox are durable | May proceed within designed backlog bounds |
| Backlog nearing safe storage capacity | Alert and apply appropriate admission policy |
| Cannot write denial event | Action remains denied; trigger observability-loss handling |
| Only audit search tool fails | Do not infer source data is lost; inspect store and forwarding progress |

This is an architectural choice to define based on sensitivity. Never silently swallow an audit write failure while reporting the transaction as having full evidence.

Nor must every operation wait synchronously on a remote search engine if local evidence and a suitable durable forwarding path already exist.

## 7. Java illustration: constructing events from verified decisions

The Java 17+ snippet illustrates mapping internal data to a structured event only. It does not perform authorization checks or transactions.

~~~java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

final class DelegationAuditFactory {
    record GrantRef(String id, long version) {}

    record Identities(
            String actorPrincipalId,
            String delegatorPrincipalId,
            String sourceAuthorityOwnerId,
            String executingService) {}

    record AuthorityEvidence(
            List<GrantRef> grantPath,
            String sourceSnapshotRef,
            String effectiveScopeRef,
            String policyVersion) {

        AuthorityEvidence {
            grantPath = List.copyOf(grantPath);
        }
    }

    record Target(
            String resourceId,
            long contentVersion,
            String snapshotRef) {}

    // Created only from server-verified evaluation results.
    record CheckedApproval(
            String tenantId,
            UUID decisionId,
            Instant decisionAt,
            Identities identities,
            AuthorityEvidence authority,
            Target target) {}

    record AuditEvent(
            UUID eventId,
            int schemaVersion,
            String eventType,
            String tenantId,
            UUID decisionId,
            UUID operationId,
            Instant occurredAt,
            Instant recordedAt,
            Identities identities,
            AuthorityEvidence authority,
            Target target) {}

    static AuditEvent prepareCommitEvent(
            UUID eventId,
            UUID operationId,
            CheckedApproval approval,
            Instant recordedAt) {

        return new AuditEvent(
                eventId,
                1,
                "DELEGATED_APPROVAL_COMMITTED",
                approval.tenantId(),
                approval.decisionId(),
                operationId,
                approval.decisionAt(),
                recordedAt,
                approval.identities(),
                approval.authority(),
                approval.target());
    }
}
~~~

Usage conditions to preserve:

1. `CheckedApproval` originates from the authorization-evaluation and snapshot layer, never bound directly from client JSON.
2. Required-field checks, identity provenance, and tenant scope reside in the internal data creation path.
3. `eventId` is generated when recording the new event, then stored and reused on replay; never generate a different ID on each publisher retry.
4. This event has committed meaning only when persisted together with the business change in a successful transaction.
5. Serializers have explicit schemas; never serialize raw tokens, request bodies, or security context objects.
6. `List.copyOf` prevents callers from mutating the grant path list after constructing evidence; it provides no cryptographic authentication.

Record models keep structure explicit, yet a Java object alone does not prove the data inside is truthful. Trustworthiness comes from data sources, checks, and storage mechanisms.

## 8. Retries, replays, and event ordering

### 8.1. An event delivered multiple times is still one event

A publisher may send an event successfully and lose the acknowledgment. It resends the same `eventId`; the receiver must handle duplicates safely via an appropriate unique key, such as source and event ID.

If the same ID appears with a different payload, treat it as an integrity anomaly or implementation bug, never silently overwriting.

Do not add money or grant usage counts for every received message. An approval event, command-creation event, and confirmation event may all relate to one sum rather than three sums.

The budget ledger and business transactions are their own authorities. Central audit supports reconciliation and should not become an authorization counter merely because querying logs is convenient.

### 8.2. Request retries are not fresh authority usages

If a client retries the same already-committed intent:

- Return the old result per the idempotency contract.
- Do not add an independent approval.
- Do not reserve additional budget or create a new payout command.
- If logging a prior-result-returned event, link it to the original operation.
- Still check current permission to read the result.

If the grant was revoked after the old transaction, being allowed to view the result again does not mean permission to repeat the action. Read permissions and new-effect permissions must be evaluated under their respective policies.

### 8.3. Time and ordering require multiple pieces of evidence

Distinguish:

| Timestamp | Meaning |
|---|---|
| `occurredAt` | Business instant described by the event, such as decision time |
| `recordedAt` | When the source created or persisted the record |
| `ingestedAt` | When the central store received the event |
| Per-object version or sequence | Relationship among changes to the same grant or request |

Timestamps do not establish exact global ordering across machines. An event's timestamp is not necessarily its physical commit time either.

Supplement with versions, causal links, and operation IDs. If the system uses sequences, understand how numbers are allocated: gaps can stem from rollbacks or allocation mechanisms, not necessarily deleted logs.

Events arriving late or out of order at the central store do not prove the business system processed them wrongly.

## 9. Investigating usage around revocation time

### 9.1. Timeline example

Suppose policy requires the delegation path to remain valid at the execution-command creation gateway:

| Source time | Event |
|---|---|
| 09:00 | A issues grant to B |
| 09:10 | B approves request version 4; approval and audit commit |
| 09:11 | Grant revocation takes effect |
| 09:12 | Worker checks before creating execution command, blocked due to revocation |
| 09:13 | Central store receives 09:10 approval event due to delivery lag |

Do not conclude "B approved after revocation" merely because the approval event appeared in the store at 09:13.

Nor conclude "money was refunded" merely because an approval committed event exists. Locate the execution command and confirmed external outcome.

### 9.2. Race between revocation and usage

If revocation and a new operation arrive simultaneously, a consistent decision boundary is required.

When they share data and a locking protocol, which operation committed first within that boundary can be determined. PostgreSQL provides row locks for coordination, yet they must be applied properly to the records participating in the invariant. [PostgreSQL Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)

Locking a refund record does not lock authority in an external IAM system. Audit logs should record the checked source evidence, checked version, and the usage mechanism's guarantee level, rather than claiming it always observes the latest authority.

If a command was validly accepted before revocation and policy allows completing committed commands, subsequent execution is not automatically a violation. If policy requires checking immediately before external dispatch, evidence of that step must exist.

### 9.3. Steps to investigate an operation

1. Identify the operation ID and target object in the right tenant.
2. Locate the actor, executing service, and grant path used.
3. Retrieve snapshots of the grant, source authority, and policy at the exact versions.
4. Reconcile content, amount, state, and scope conditions at the decision.
5. Check relationships with creator and independent approval set.
6. Check budget and recorded obligation portions.
7. Trace forward to execution commands, dispatch attempts, and external outcomes.
8. Cross-check revocations, expirations, edits, and retries.
9. Separate known facts from missing or insufficiently reliable data.

An audit set missing an event does not allow concluding with certainty that an action never occurred. Cross-check against business records, outbox, and outcome sources.

## 10. Protecting audit logs from modification, deletion, and spoofing

### 10.1. Separating write, read, and administrative permissions

Someone delegated to perform business operations is not implicitly allowed to alter their own trail. Separate these permissions as needed:

- Writing events from authenticated services.
- Reading history within permitted tenant or case scope.
- Cross-tenant investigation under dedicated audit authority.
- Exporting data, altering retention, or administering the store.
- Deletion via controlled lifecycle workflows.

An account restricted to inserts at the application UI does not create an immutable store against a database administrator. Actual protection levels must be described accurately.

OWASP recommends protecting logs against unauthorized access and modification, as well as testing logging capabilities and operating the collection pipeline. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

### 10.2. Hashes do not by themselves prove origin

Payload hashes help compare two event copies. If an attacker can modify both payload and hash, hashing does not prevent tampering.

Hash chains also have limitations:

- Requires stable serialization rules and schema versions.
- An attacker able to rewrite the entire chain can recompute hashes.
- Truncating the tail can be hard to detect without an independent checkpoint.
- A valid chain does not prove the application logged every action in the first place.

Depending on the threat model, signatures, separately managed keys, external verification anchors, independent replicas, or tamper-resistant storage may be needed.

Never call a log "non-repudiable" merely because it includes SHA-256 or sits on a separate database.

### 10.3. Correcting errors with supplemental events

If wrong metadata was logged or old evidence proves inaccurate, never silently edit history to make it look error-free.

A corrective event referencing the old event can be appended, stating source, reason, and authorized corrector. Both original data and the revised interpretation remain preserved.

Never fabricate a success-confirmation event merely to fill an unknown-outcome gap.

## 11. Sensitive data and log injection

### 11.1. Record enough evidence without copying everything

Avoid logging directly:

- Access tokens, refresh tokens, API keys, session cookies, or OTPs.
- Full request bodies containing payment details.
- Signing or encryption secrets.
- Personal data irrelevant to the decision.
- Full idempotency keys if an internal reference suffices.

OWASP notes removing or properly handling sensitive data in logs and protecting logging pipelines against untrusted input. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

A fingerprint of low-entropy data can still be brute-forced if the value space is small. Do not treat hashes of email addresses or phone numbers as automatically safe anonymization.

If cryptographic protection for references is needed, choose mechanisms and key management aligned with traceability goals, read permissions, and the system's threat model.

### 11.2. Do not let comments masquerade as events

Users can submit comments containing newlines, control characters, or strings mimicking a system log entry.

Use structured serializers, length limits, and output-channel escaping. Never concatenate untrusted strings into log lines such that readers mistake them for a second event.

When building audit viewer UIs, render content safely. When exporting spreadsheets, account for the risk of user content being interpreted as formulas by file-opening tools.

Never log exceptions by dumping the entire security context. Debug details must pass through the same data-protection rules.

### 11.3. Retention must preserve evidence links

Choose retention periods per organization-defined policy, investigative needs, and applicable requirements. No single day count fits all systems.

Ensure retained events never point to snapshots deleted unexpectedly. Design backups, archives, restores, and exports—not only active tables.

Sensitive read operations, bulk exports, or changes to audit retention policy may themselves require their own trail.

## 12. Abuse detection and completeness verification

### 12.1. Signals worth reviewing

| Signal | What to cross-check |
|---|---|
| One actor probes multiple grants not belonging to them | Verified identity, claimed ID, and request origin |
| Repeated out-of-store or out-of-tenant attempts | Actual scope, server-side target, and denial code |
| Usage of revoked grants | Decision time, revocation effectiveness, and sync bounds |
| Multiple short-lived grants from the same source | Envelopes, budgets, and cancel/re-issue behavior |
| A creates request then B approves with A's grant | Creator relationship and separation policy |
| Two delegates from same source counted as two independent slots | Provenance and exact evidence set chosen |
| Amount raised or beneficiary changed after approval | `ContentVersion` and snapshot before execution gate |
| Execution command exists without required approval evidence | Business ledger, source audit, and outbox |
| Events with same ID yet different payload | Emitter, schema, and signs of data tampering |
| Persistent backlog or missing producer | Dispatch progress, watermarks, and reconciliation counts |

A signal does not automatically conclude fraud. A post-revocation submission could be a retry returning an old result, and a late event could result from delivery paths.

### 12.2. Reconciling with authoritative data

Baseline checks:

~~~text
Every committed approval has corresponding audit evidence.
Every execution command has an operation ID and source snapshot.
Every outbox event has traceable forwarding status.
Forwarded events can be found by the same eventId at the destination.
Duplicate events are not summed into new transactions.
Total obligation is reconciled against the business ledger, not raw log lines.
~~~

Do not mechanically compare total event counts: one operation can emit multiple event types, a rejected request has no transaction record, and a publisher may replay.

For mandatory business events, avoid sampling that loses per-operation evidence. For high-volume denials, if summarizing or capping detail storage to protect resources, document the observability limits clearly and do not claim complete per-attempt capture.

## 13. Testing attack scenarios and operational failures

This table lists scenarios for an implementation, not results executed against a specific system.

| Scenario | What to verify |
|---|---|
| Client sends actor, delegator, or outcome | Audit uses verified data, distinguishes self-declared fields |
| Using another tenant's grant | Never attributes action to wrong principal or leaks cross-tenant data |
| Chain A -> B -> C across services | Preserves actual actor, direct delegator, root source, and grant path |
| Scope or source authority changes after action | Decision reconstructible from exact snapshot |
| Business rollback after preparing event | No authoritative committed event appears for uncommitted change |
| Mandatory audit fails to write | Sensitive operation does not commit per chosen policy |
| Denied then transaction rolls back | Attempt trail persisted via designed independent path |
| Process crashes right after commit | Audit and outbox remain recoverable |
| Publisher loses ack and resends | Same `eventId`, never multiplies transactions |
| Same `eventId` with different payload | Never silently overwrites |
| Store receives events out of order or delayed | Does not infer revocation/usage order solely from arrival order |
| Concurrent approval and revocation | Trail suffices to explain decision boundary and version used |
| Payment provider timeout | Records unknown outcome, never fabricates final success or failure |
| One person uses two accounts | Principal identifier available to verify independence |
| Comment contains fake log lines or executable content | Creates no fake events or execution when displayed/exported |
| Token or secret appears in an error | Not copied into general audit logs |
| User reads audit outside tenant | Blocked by object-level authorization |
| Admin modifies or deletes trail | Protection and detection match threat model |
| Archive or snapshot hits retention limit | Evidence links and deletion policy verified |
| Restoring from backup | Operations, audits, and forwarding progress reconcile |

Tests should inspect data after commit and after recovery, not merely assert a logger method was called. A mock asserting "append was called once" does not prove the audit record survives a process crash or transaction rollback.

## 14. Invariants of delegation auditing

A useful audit system must maintain:

- Never swap the actor with the authority provider or executing service.
- Each decision can be tied to the exact grant path, policy, and content.
- Events distinguish attempts, decisions, commits, dispatches, and outcome confirmations.
- Committed sensitive operations never lose mandatory trails within designed failure bounds.
- Retries and replays do not create extra business actions in reports.
- Arrival order and timestamps are not used as evidence beyond what they can support.
- Audit logs are protected for access control, integrity, retention, and sensitive data.
- Investigations state clearly what is known, what remains unclear, and reconciliation sources.

A strong audit trail connects the person who acted, through the delegated authority used, to the business change that actually occurred. That link is what uncovers scope bypasses, approval evasion, and duplicate side effects.
