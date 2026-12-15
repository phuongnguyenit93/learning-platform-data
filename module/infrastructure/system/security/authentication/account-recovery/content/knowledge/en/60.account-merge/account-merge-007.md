# Account merge audit

## 1. What must audit explain after a merge?

Account merging does more than move a few records from one account to another. It can alter active identifiers, data ownership relationships, login methods, active sessions, and the paths a user can later take to recover access.

In account recovery, a merge may also start after a user loses a password, MFA, passkey, or authentication device. When disputes or indicators of account takeover arise, the system needs to explain why it trusted the requester and what actually happened following that decision.

**Account merge audit** is a structured recording mechanism answering:

- Who requested, verified, approved, and executed the merge?
- What were the source and target accounts at that time?
- What were the merge direction, data scope, and policy applied?
- Which proofs and consents supported the decision, and under what limits?
- Which changes succeeded, failed, were retried, or require compensation?
- Which sessions, tokens, and privileges were affected?

Useful audit must distinguish **intent**, **decision**, and **actual effects**. A log line saying "merge successful" written right after enqueuing a job is insufficient to prove data, privileges, and sessions finished processing.

## 2. Distinguishing audit from operational logs and data copies

Different observability sources serve different goals:

| Source | Primary goal | Limitations |
|---|---|---|
| Business audit | Prove the decision-making process and account changes | Does not need to hold all user data |
| Operational logs | Diagnose technical errors, latency, connectivity, and job execution | May be sampled or rotated on a different cycle |
| Distributed trace | Track a call flow across multiple services | A completed trace does not prove all business conditions were met |
| Backup or snapshot | Support data recovery by design | Does not replace history of who decided what |
| Analytics reports | Track trends and aggregate counts | May lack sufficient detail to investigate a specific case |

Audit must not be arbitrarily sampled like some operational logs. If an event is mandatory to prove a sensitive step, the system must have a way to durably record every time that step actually occurs.

Conversely, do not use audit requirements as a reason to copy full identity documents, recovery tokens, or personal data into a shared log store. Keeping references and minimal necessary values is usually better than creating another hard-to-control copy.

## 3. Preserving historical source and target identities

A merge request must be bound to stable internal identifiers, not solely to emails or display names. Attributes can change and may no longer accurately reflect the person or account at the time an event occurred.

For example, A is merged into B. Past events created by A should not be rewritten as "performed by B" merely because B is the surviving account post-merge. Appropriate representation keeps the original actor and object, while adding a historical event or relationship explaining `A → B`.

A link record may state:

```text
sourceAccountReference
targetAccountReference
mergeOperationId
effectiveAt
relationshipType
relationshipVersion
```

This relationship serves traceability; it does not by itself become an access right or an alternate sign-in method. An old account reference pointing to target does not mean every session or recovery token of source is permitted to access target.

If B is later merged into C, audit must preserve both distinct operations and the effective timestamp of each relationship. Do not store only a current mapping `A → C` and lose the `A → B → C` history.

Historical references and identity mappings remain sensitive data. Access permissions, retention periods, and identifier resolution rules must be restricted per organizational data policy. Do not keep every copy indefinitely merely because it sits in the audit system.

## 4. Recording grounds for decisions without recording secrets

A merge outcome may be supported by multiple types of grounds:

- Verification results for authority over source and target.
- Recovery results if one side was previously inaccessible.
- Risk classification and eligibility policy version.
- User consent for merge direction and scope.
- Authorized reviewer decision when required.
- Results of privilege, account state, and data conflict checks.

Audit should record **references to grounds**, structured outcomes, and applicable scope. Do not record passwords, OTP codes, recovery codes, session cookies, bearer tokens, or active recovery links.

| Question to answer | Appropriate audit data | Data to avoid |
|---|---|---|
| Which account was verified? | Account reference and verification reference | Entered password or OTP |
| How was it verified? | Method type, assurance level, and timestamp | Secret material of the authentication factor |
| What did the user consent to? | Consent reference, digest, and plan version | Arbitrary copy of entire personal profile |
| Who approved? | Reviewer reference, authority, and decision | Reviewer's cookie or token |
| Which factors were handled? | Factor type, safe reference, revocation outcome | Recovery code values or secret keys |

Hashing a short code does not automatically make it safe to put in logs. With small value spaces like OTPs, anyone holding the log can brute-force candidate values. A server-generated reference that cannot be used as a credential is generally much clearer.

Likewise, directly hashing an email can be matched against candidate address lists. If pseudonymous identifiers are used, design appropriate mechanisms and permissions for de-referencing; do not call data anonymous merely because it passed through a hash function.

## 5. Actors and authority at time of action

A merge flow may involve multiple actors: users, support staff, reviewers, orchestration services, and data-processing services. Audit must represent this distinction.

An event may carry:

```text
actorType
actorReference
actorRoleAtDecision
actorTenantReference
delegationReference
onBehalfOfReference
authenticationContextReference
authorizationDecisionReference
```

Do not use a string `performedBy=system` for every step merely because jobs run in the backend. A service may be the technical execution actor, whereas a user or reviewer is the decision-making actor. The causal relationship between the two sides must be preserved.

If support staff act on behalf of a user, the event must accurately reflect delegation mode and authorizing basis. Do not record it as if the user directly signed in and confirmed when that did not happen.

Authority at event time has historical value. If staff later have privileges revoked, audit data must still explain how authority was evaluated at the earlier point. However, storing an old role does not permit using that role to keep performing new work.

The actor source must be a server-authenticated context. Do not accept a client-supplied `actorId` and write it into audit as a trusted identity.

## 6. Events in the merge lifecycle

Event names must correspond to what actually occurred, rather than collapsing distinct stages into one generic success state.

| Illustrative event | Exact meaning |
|---|---|
| `MERGE_REQUESTED` | Server accepted a request within permitted scope |
| `MERGE_ELIGIBILITY_EVALUATED` | Evaluated an account pair and scope against policy |
| `MERGE_CONSENT_RECORDED` | Recorded consent for a specific plan |
| `MERGE_REVIEW_DECIDED` | Reviewer rendered a scoped decision |
| `MERGE_COMMAND_ACCEPTED` | Command received and durably stored for processing |
| `MERGE_EXECUTION_STARTED` | An attempt to process the command began |
| `MERGE_COMPONENT_APPLIED` | A specific group of changes completed at the executor |
| `MERGE_SECURITY_EFFECT_CONFIRMED` | A mandatory security effect was confirmed |
| `MERGE_EXECUTION_FAILED` | An error occurred during an execution attempt, with known outcome scope |
| `MERGE_COMPENSATION_RECORDED` | Recorded outcome of a specific compensation step |
| `MERGE_COMPLETED` | Plan completion criteria satisfied |
| `MERGE_CANCELLED` | Cancelled per rules, with effect status explicitly stated |

Not every system uses these exact names. What matters is that schemas and semantics stay stable and are used consistently by producers and consumers.

A cancellation event must not lead readers to think nothing changed if part of the data already moved. The event must state the effect status and reference steps already completed or still needing handling.

Rejected requests must also be recorded at an appropriate level to detect abuse. However, someone lacking authority over source should not receive details revealing whether source exists, has MFA, or belongs to a specific tenant merely because the system generated internal audit.

## 7. A traceable event schema

The example below uses synthetic identifiers and contains no authentication secrets:

```json
{
  "schemaVersion": 1,
  "eventId": "evt-merge-8104",
  "eventType": "MERGE_COMPONENT_APPLIED",
  "occurredAt": "2030-05-17T08:31:12Z",
  "recordedAt": "2030-05-17T08:31:12Z",
  "producer": "account-profile-service",
  "mergeOperationId": "merge-op-410",
  "commandId": "merge-command-410",
  "attemptId": "attempt-2",
  "causationEventId": "evt-merge-8100",
  "aggregateReference": "merge-op-410",
  "aggregateSequence": 8,
  "actor": {
    "type": "SERVICE",
    "reference": "account-profile-service"
  },
  "initiatingActorReference": "person-ref-29",
  "sourceAccountReference": "account-ref-A12",
  "targetAccountReference": "account-ref-B34",
  "plan": {
    "reference": "merge-plan-410",
    "version": 3,
    "digestReference": "plan-digest-ref-410-v3",
    "policyVersion": "merge-policy-v6"
  },
  "component": "PROFILE_DATA",
  "result": "APPLIED",
  "changeManifestReference": "manifest-ref-410-profile",
  "reasonCode": "AUTHORIZED_PLAN_EXECUTED"
}
```

`eventId` identifies one logical event. `commandId` identifies the business command. `attemptId` distinguishes attempts to process the command. One command may emit multiple valid events, and one event may be delivered multiple times without causing additional business changes.

`causationEventId` explains which event led to this event. `mergeOperationId` helps group events belonging to the same workflow. These correlation IDs are not credentials and must not replace authorization checks when opening a case.

`aggregateSequence` needs an explicit scope and issuance method. If issued by the orchestration service, it reflects ordering within the orchestration flow, rather than proving every service executed effects in that exact order.

`occurredAt` and `recordedAt` can differ when events are delivered late. Clocks across services can drift, so do not rely solely on sorting timestamps to infer cause and effect. Combine sequence, version, and causal relationships.

## 8. Binding audit to the exact plan and consent

A reviewer may approve plan `A → B` transferring only personal data. If the job later transfers enterprise memberships as well, an event saying "reviewer approved" fails to explain that change.

Audit must link decisions to:

- Source and target pair, along with merge direction.
- Data scope and conflict-handling policy.
- Plan version and digest of relevant contents.
- Security conditions that must be met prior to execution.
- Consent and approval still applicable at time of use.

The digest must be computed from a canonical representation of business-significant fields. If field ordering or serialization alters the digest unintentionally, comparing the same plan becomes difficult. Conversely, omitting an important field can make two plans with different impacts appear identical.

A digest only assists in checking content match. It does not prove the user actually viewed the content, does not prove the actor had authority, and cannot fix a flawed plan. Those grounds must be recorded via dedicated mechanisms.

When a plan changes, events must reflect creation of a new version and its link to the prior version. Do not mutate old plan contents and let all past decisions silently point to the new version.

## 9. Persisting changes and events durably together

A common mistake is updating data first and then sending audit over the network afterward. If the process crashes between the two steps, the change occurred without a corresponding event. Reversing the order also carries risk: recording "changed" first and then having the business transaction roll back.

Within a local data boundary, the **transactional outbox** pattern can coordinate business changes and writing events to be published:

```mermaid
sequenceDiagram
    participant Worker as Merge worker
    participant DB as Local database
    participant Relay as Outbox relay
    participant Audit as Audit store
    Worker->>DB: Begin transaction
    Worker->>DB: Write changes and step outcome
    Worker->>DB: Insert event into outbox
    Worker->>DB: Commit
    Relay->>DB: Read undelivered events
    Relay->>Audit: Send with stable eventId
    Audit-->>Relay: Confirm persisted
    Relay->>DB: Record delivery status
```

Illustrative pseudocode:

```java
StepResult applyProfileStep(MergeStepCommand command) {
    return transaction.run(() -> {
        MergePlan plan = plans.loadForExecution(command.planId());
        authorization.requireExecutablePlan(plan, command);

        StepResult previous = steps.findCompletedResult(command.stepKey());
        if (previous != null) {
            require(previous.matchesCommandDigest(command.digest()));
            return previous;
        }

        ProfileChange change = profiles.applyAllowedChanges(plan);
        StepResult result = steps.recordApplied(command, change.manifestReference());

        AuditEvent event = eventFactory.componentApplied(
            command, plan, result, trustedActorContext.current());
        outbox.insert(event);
        return result;
    });
}
```

This example assumes profile changes, step results, and outbox share the same transaction boundary. A unique constraint or corresponding concurrency mechanism for `stepKey` is also required; merely reading `previous` and writing across two parallel requests is insufficient.

An outbox does not automatically create a global transaction across all services. Each place executing an effect must have its own reliable way to record outcomes. For external effects outside the same transaction, it may be necessary to record intent first, use idempotent commands, and confirm outcomes afterward; audit must distinguish those stages.

## 10. Retries, duplicate messages, and unknown outcomes

Distributed systems frequently see retries due to timeouts, dropped connections, or process restarts. A timeout does not prove the operation failed: the receiving service may have committed while the response was lost.

Three kinds of duplicates must be distinguished:

1. **Duplicate request:** user or client resends the same command.
2. **Duplicate execution:** worker attempts to apply the same step again.
3. **Duplicate event:** relay resends the same event already stored by the audit store.

Each type needs its own key or identifier. Using one shared `correlationId` for everything does not automatically provide idempotency.

The audit store can deduplicate by `eventId`. If it receives the same `eventId` with a different payload, detect the conflict instead of silently overwriting. Producers should re-emit the exact payload of the stored logical event rather than generating new content under the old ID.

A retry that recognizes a prior result is not a new data mutation. A separate retry-observation event may be recorded if needed, but do not emit another "applied" event with a new `eventId` that misleads reports into counting an extra merge.

When it is unknown whether an effect occurred, status should indicate unknown or needing reconciliation. Do not rush to log `FAILED_NO_CHANGE` merely because of a network error. After verification, append an outcome or correction event linked to the prior event.

## 11. Auditing partial failures and compensation

A plan may require transferring profiles, merging activity data, recomputing privileges, revoking sessions, and invalidating old recovery tokens. Steps may finish at different times.

For example:

| Component | Observed state | What can be concluded |
|---|---|---|
| Profile | Applied, with manifest | Profile changes committed at that service |
| Activity data | Retrying | Insufficient basis to say everything transferred |
| Privileges | Not started | Cannot treat privilege outcomes as complete |
| Source sessions | Revocation requested | Does not mean all verification points confirmed revocation |
| Old recovery tokens | Confirmed invalidated | Corresponding step satisfied confirmation criteria |

An overall status may be `PARTIALLY_APPLIED`, accompanied by per-component outcomes and active restrictions. Do not use a `success=false` flag to hide the fact that data changed partially.

If compensation is required, audit records clearly which compensation commands were issued, who authorized them, which parts executed, and which parts cannot be undone. Compensation does not necessarily restore the world to the exact pre-merge state: sent notifications, viewed data, or emitted events may be irreversible.

Do not delete events from the initial application merely because compensation succeeded. History must reflect both the original change and the corrective action.

## 12. Completion criteria and security effects

The `MERGE_COMPLETED` event must be based on criteria defined for the plan, not merely on the main worker returning from a function.

Conditions to consider include:

- Required data components have reached appropriate final outcomes.
- Source identity transitioned state and mappings per plan.
- Access privileges were recomputed or kept in compliance with policy.
- Affected sessions and credentials were handled as required.
- Conflicting legacy recovery tokens or commands were invalidated within scope.
- Mandatory events were durably recorded and no unknown outcomes block completion.

"Durably recorded" may mean committed to a reliable outbox or delivered to the audit store per the system's contract. Make this contract explicit; do not describe an event as having reached the central store if it is actually still in a local queue.

For session revocation, distinguish sending a revocation command from achieving the required level of enforcement. If the architecture has propagation delay, status and completion criteria must reflect that limit. Do not claim all sessions across all services are invalidated solely because an API acknowledged receiving the request.

## 13. Tamper resistance and limits of integrity mechanisms

Audit requires access control and history protection mechanisms. Layers commonly considered include write permissions by producer, read permissions by role, modification/deletion restrictions, and replicating copies to a separate administrative domain.

An append-only model may permit adding correction events instead of mutating old records. A correction event should point to the affected record, state the reason, and identify the authorized actor. This differs from allowing every producer to rewrite its own history.

Hash chains or signatures can assist in detecting content tampering under proper assumptions. However:

- A hash chain does not by itself prevent truncating the entire tail without an independent checkpoint.
- A signature proves the holder of the key signed the content, not that the business claim itself is true.
- If both producer and key are compromised, forged events can still carry valid signatures.
- Key rotation, key usage permissions, and historical verification capability must be designed alongside the signing mechanism.

Therefore, audit integrity is a combination of access control, storage, key management, reconciliation, and gap detection. Do not call a store immutable solely because a hash field was added.

## 14. Audit read permissions and minimizing data exposure

Incident investigators, support staff, and analytics teams do not necessarily need the same level of detail. A design might allow support to view merge status, investigators to view actors and grounds, while operational reports receive only aggregate counts.

Check tenant and case scope when querying audit. Knowing `mergeOperationId` does not grant permission to view every involved account. Exporting reports or resolving sensitive identity references must also be controlled and properly logged.

For user-supplied inputs such as reasons or notes, use structured fields, length limits, and context-appropriate rendering. Do not directly concatenate untrusted content into a log line where newlines or control characters could forge additional events.

Retention periods must be determined by investigative needs, data requirements, and organizational policy. Copies in search stores, exports, error queues, and backups must be included in retention design; deleting a record only in the primary UI does not handle all copies.

When identifying data must be restricted or deleted, a design separating references from de-referencing data can help. However, evaluate how much can still be re-linked from other fields; pseudonymized does not equal non-identifiable.

## 15. When the audit system encounters failures

Do not let a remote analytics store outage drop events silently. At the same time, not every outage of an audit read store requires halting all operations if the system can still record durably per contract.

Consider distinguishing:

| Incident | Response to consider |
|---|---|
| Unable to record mandatory event alongside local change | Do not commit sensitive change if contract requires both to be durable |
| Outbox committed but audit store temporarily unreachable | Retain events, retry in a controlled manner, monitor backlog |
| Backlog exceeds safe threshold | Rate-limit or pause new work per policy |
| Consumer fails parsing an event | Quarantine for handling, preserve traceability and alert |
| Uncertain whether an effect committed | Reconcile outcome; do not fabricate success or failure conclusions |

Quarantine or dead-letter queues also need data protection. A schema-invalid event is no reason to dump full sensitive payloads into diagnostic logs or copy them to somewhere with broader read access.

During recovery, verify that undelivered events have been processed and `eventId` conflicts resolved. Draining relay errors does not prove no historical gaps remain.

## 16. Reconciliation and detecting anomalous behavior

Reconciliation combines business state, step outcomes, and audit history to spot inconsistencies. For example:

- A source is already in merged state with no corresponding plan or command.
- `MERGE_COMPLETED` exists yet a mandatory security step remains unconfirmed.
- Data changed without an applied event from the relevant producer.
- Two conflicting merge directions are simultaneously recorded as active.
- A decision relies on a different plan version than the one executed.
- An event sequence has a gap without a recorded reason.

Not every sequence gap or late message is an attack. They can result from partitioning, numbering schemes, or transmission latency. Detection rules must rest on the designed contract, then be verified against authoritative data sources.

Audit also supports identifying an actor executing unusually many merges, many source accounts funneling into one target, or frequent overrides appearing post-recovery. These patterns are investigative signals, not automatic proof of misconduct.

Metrics like merge volume or processing latency are insufficient to assess safety. Look also at partial failure rates, audit backlogs, unknown outcome counts, and policy-mismatched decisions.

## 17. End-to-end scenario: timeout after data already changed

A user has recently recovered account A and active account B. After verifying authority over both, the system creates plan `A → B` transferring only personal data, requiring revocation of affected sessions and invalidation of old recovery tokens.

The user confirms exact plan version 3. The command is durably stored, then the profile service applies changes and writes to the outbox within the same transaction. The response to the orchestration service is lost.

The orchestration service must not record "profile failed, no changes." It marks the outcome as needing verification or retries under the same step key. The profile service receives the retry, finds the stored result, and returns that result without applying a second time.

The outbox might deliver the same event twice. The audit store deduplicates by `eventId` and keeps one logical event. Any retry-observation event, if recorded, is kept distinct from data mutation events.

Meanwhile, session revocation is only at the request-accepted stage. The workflow is not yet deemed complete under criteria requiring confirmation of security effects. Only once mandatory confirmations and final data outcomes arrive does the orchestration service record `MERGE_COMPLETED`.

Later, investigators can connect consent version 3, command, attempt, profile outcome, and revocation confirmation. History preserves A's original actor while depicting the merge relationship to B; there is no need to inspect passwords, OTPs, or recovery tokens to understand what happened.

## 18. Audit mistakes that easily lead to wrong conclusions

| Mistake | Consequence | Better representation |
|---|---|---|
| Logging success upon enqueuing | Assumes effects already completed | Distinguish accepted, started, component applied, and completed |
| Always recording actor as system | Loses basis of who requested and who approved | Separate executing actor from initiating and approving actors |
| Rewriting all source events to target | Corrupts history and loses investigative trail | Keep original identifiers alongside time-bound merge relationship |
| Logging raw tokens for easy lookup | Audit becomes a takeover vector | Use non-secret references |
| Treating timeout as no change | Misses committed effects | Record unknown outcome and reconcile or retry idempotently |
| Sending audit post-commit without guarantees | Changes occur without a trail | Coordinate durable writes within appropriate transaction boundaries |
| Retries emit a new applied event each time | Reports count nonexistent changes | Preserve logical `eventId` and separate retry events |
| Overwriting audit during compensation | Hides initial effects and decisions | Append linked compensation or correction events |
| Sorting timestamps alone to infer causality | Wrong conclusions under clock skew or late messages | Incorporate causation, sequence, and versions |
| Treating a signature as proof of truthful content | Trusts forged events from a compromised producer | Combine integrity, authorization, and business reconciliation |

Account merge audit must preserve the chain of grounds from requester to final outcome, with clear states and scope at every step. When data, identifiers, and access rights change after recovery, this history helps the system prove what occurred, identify uncertainty, and handle incidents without creating another secret store ripe for abuse.
