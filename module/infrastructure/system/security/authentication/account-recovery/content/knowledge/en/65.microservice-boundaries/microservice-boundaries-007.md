# Recovery orchestration boundary — Boundaries of account recovery orchestration

## 1. What responsibility is recovery flow orchestration?

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, a request to regain access may involve passwords, MFA, passkeys, authentication devices, identity evidence, and active sessions. The components handling these pieces of data often have different owners.

The **Recovery orchestration boundary** defines which state the recovery orchestrator may hold, which commands it may send, which results it may trust, and on what basis it may advance to the next step.

The orchestrator answers questions such as:

- Is this case waiting for evidence, waiting for a decision, or executing a change?
- Which steps have confirmed outcomes and which require querying again?
- When a dependent service fails, which operations may be retried?
- When a user cancels or a case expires, which actions remain permitted to continue?

The decision to "allow replacing MFA" and the write operation applying the MFA change require clear policy enforcement owners. The fact that a workflow reached its final step does not create permission to modify an account.

This lesson aims to design cross-domain coordination so lost responses, workflow replays, duplicate events, or competing cases do not become account takeover vectors. The boundaries below form an illustrative design model; they may be deployed across multiple services or inside modules with strict internal interfaces.

## 2. Distinguishing three kinds of decision authority

An auditable design separates three responsibilities:

| Responsibility | Question to answer | Example output |
|---|---|---|
| Progress orchestration | What is the next step given confirmed outcomes? | Request case evaluation, query operation status |
| Evaluation and authorization | Are evidence and risk sufficient for a specific operation? | Decision permitting replacement of the exact lost factor |
| Change execution | Is this authorization still valid at write time and which changes are allowed? | Consume authorization, update credential, persist outcome |

Merging all three into one function with write access to every database turns the orchestrator into a point capable of mutating accounts outside each domain's rules.

Separating responsibilities does not mean each one must be a separate microservice. What must be preserved is data ownership, call contracts, and where security preconditions are enforced.

For example, the Identity service may contain the module executing recovery grants, while risk scoring logic sits in another module. The orchestrator passes only the decision reference and operation request; Identity still verifies the grant, subject, scope, current state, and credential version at write time.

## 3. Boundary map and data ownership

A logical diagram for the recovery flow:

```mermaid
flowchart LR
    U[Requester] --> API[Recovery API]
    API --> O[Recovery Orchestrator]
    O --> V[Challenge and Evidence Verification]
    O --> P[Recovery Policy]
    P --> I[Identity and Recovery Authorization]
    O --> I
    I --> S[Session Enforcement]
    O --> N[Notification]
    I --> A[Audit]
    O --> A
```

The diagram represents logical communication rather than requiring every call to be synchronous. For instance, Identity can publish events for session enforcement and audit via an outbox, while the orchestrator tracks results via APIs or events.

A possible data allocation:

| Component | Owned data | Permissions the orchestrator should hold |
|---|---|---|
| Recovery Orchestrator | Cases, progress states, step links, retry schedules | Read/write its own progress data |
| Challenge Verification | Challenges, expirations, attempt counts, consumption outcomes | Request challenges per policy, receive verified outcomes |
| Evidence Verification | Evidence items, versions, verification results | Submit requests and references; restricted from reading raw data |
| Recovery Policy | Evidence requirements, decisions, policy versions | Request evaluation, read decisions as authorized |
| Identity | Credentials, authorization grants, account security versions | Invoke dedicated recovery operations; never directly write tables |
| Session Enforcement | Sessions, refresh tokens, or validity check mechanisms | Request/observe effects per contract |
| Notification | Templates, delivery statuses, delivery channel access | Request notifications to permitted destinations |
| Audit | Audit events per retention policy | Write required events; never arbitrarily alter history |

In this model, the orchestrator stores `challengeRef`, `evidenceSetRef`, `decisionRef`, or `operationId`. It does not need plaintext OTPs, document photos, new passwords, or private keys.

Specifically for password changes, the UI can submit the new password directly to an endpoint managed by Identity. For passkey registration, registration verification and credential storage belong to the authentication domain. The workflow only needs to know that the step produced a valid outcome bound to the exact subject and purpose.

## 4. Invariants to preserve across all services

A recovery flow requires conditions that always hold, even under network failures:

1. Each credential-changing operation applies only to the exact authorized tenant, account, case, and purpose.
2. A verification result is valid only for the evidence set and version it actually evaluated.
3. Recovery authorizations are time-bounded, scoped, and checked at execution time.
4. One single-use authorization cannot produce two distinct security changes.
5. Retrying the same operation must not become a new change request.
6. Canceled or expired cases must not reopen merely due to late-arriving events.
7. Workflow success states must rest on outcomes from the change-owning domain.
8. Session effects must have explicit completion criteria.
9. Account existence or verification details must not leak to unauthorized callers.
10. Inter-service access permissions do not substitute for case-level business authorization.

The last point is especially critical: the orchestrator's workload identity proves which service is calling. It does not prove every account is eligible to reset. Identity requires both caller authorization and specific recovery operation authorization.

### Example operation scoping

`RESET_PASSWORD`, `REPLACE_LOST_MFA`, `REMOVE_LOST_PASSKEY`, and `REGISTER_REPLACEMENT_PASSKEY` may require different evidence or preconditions. Never use a single `recoveryApproved=true` flag for all operations.

Similarly, permission to replace an MFA device does not implicitly allow changing recovery email, adding delegates, or accessing billing data. If a workflow requires multiple mutations, policy must specify the permitted set of actions and order.

## 5. A sample recovery flow

Suppose a user loses their phone containing MFA. They still have a registered recovery channel, yet policy requires additional evidence before replacing an authentication factor.

### Step 1: Request intake

The Recovery API validates inputs and enforces abuse limits before starting expensive work. Public responses must be designed to limit account enumeration.

The orchestrator creates an internal case, deadline, and progress version. Never disable existing MFA merely because a public request arrived; doing so lets attackers cause denial of service by repeatedly initiating recovery.

OWASP recommends consistent responses on password reset requests, expiring single-use tokens, and rate limiting against excessive requests. That forms the baseline for intake; MFA or passkey recovery still requires specialized policies. See [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

### Step 2: Collecting verification results

The orchestrator asks specialized components to run challenges and evaluate evidence. Each request carries a stable identifier linked to the case.

`EmailDelivered` only describes delivery results within contract bounds. `ChallengeVerified` may indicate a challenge was proven. Those two events are not equivalent.

When evidence changes, a new version is needed. An evaluation result for an old photo must not approve a new photo simply because they share `caseId`.

### Step 3: Evaluating execution authority

Policy evaluates the requested operation, evidence set, risk context, and current preconditions. Approval results must bind to a specific version rather than an unbounded generic conclusion.

In this lesson's model, Identity stores an authoritative authorization grant for execution. Activating the grant relies on a decision from an authorized principal; the orchestrator cannot forge a valid grant by sending JSON containing `approved=true`.

### Step 4: Preparing the replacement factor

If the user enrolls a new factor, the Identity domain conducts the required challenge or proof procedure and creates a prepared record.

The prepared record must bind to the account, case, purpose, and expiration. A client-supplied `newCredentialRef` string must never be trusted as proof of possessing the new factor.

Secrets of the new factor do not belong in workflow history. In particular, never log OTP seeds, passwords, or recovery tokens into activity parameters automatically persisted by orchestration engines.

### Step 5: Executing the change

The orchestrator sends a dedicated command to Identity referencing the grant and prepared factor record. Identity verifies current authorization and executes the change within its own transaction boundary.

The result needs an operation identifier and new security version so it can be queried after lost responses.

### Step 6: Confirming security effects

The orchestrator tracks mandatory preconditions such as disabling the lost factor and enforcing policy on old sessions.

If credential change succeeds while old sessions have not yet been proven blocked per target, progress must reflect remaining work. Never mask uncertain states behind a "Recovery completed" notice.

### Step 7: Finalization and notification

Notifications go to channels permitted by policy. Notification destinations must resolve from authoritative data; never accept an arbitrary new email from the request and treat it as a trusted channel for security alerts.

A completed case also does not implicitly issue a full login session. If design requires re-authentication, the user goes through standard authentication with the newly established factor.

## 6. Progress state vs. security state

Distinguish state known by the orchestrator from authoritative state at Identity.

```mermaid
stateDiagram-v2
    [*] --> CollectingEvidence
    CollectingEvidence --> Evaluating: Sufficient inputs
    Evaluating --> AwaitingUserAction: Permitted to prepare new factor
    Evaluating --> Rejected: Ineligible
    AwaitingUserAction --> Applying: Valid execution request
    Applying --> ApplyOutcomeUnknown: No deterministic response
    ApplyOutcomeUnknown --> Applying: Owner permits retrying same operation
    ApplyOutcomeUnknown --> SecurityEffectsPending: Lookup confirms committed
    Applying --> SecurityEffectsPending: Confirmed committed
    SecurityEffectsPending --> Completed: Security completion criteria met
    CollectingEvidence --> Cancelled: Cancel
    Evaluating --> Cancelled: Cancel before commit point
    AwaitingUserAction --> Expired: Expired
```

The diagram omits several failure branches to highlight a key point: a write timeout is insufficient to conclude the mutation failed.

Example progress data:

```json
{
  "caseId": "rcv-example-71",
  "tenantId": "tenant-example",
  "subjectRef": "subject-internal-18",
  "requestedAction": "REPLACE_LOST_MFA",
  "evidenceSetVersion": 4,
  "decisionRef": "decision-example-9",
  "authorizationRef": "authorization-example-26",
  "operationId": "operation-example-44",
  "state": "APPLY_OUTCOME_UNKNOWN",
  "workflowVersion": 12
}
```

This is an internal example, not a payload returned verbatim to public requesters. `subjectRef` is not a secret, yet still requires access control.

Updating `workflowVersion` detects two processes updating the same case concurrently. It does not replace credential or grant version checks inside Identity. Each boundary must handle concurrency on the data it owns.

## 7. Command and event contracts

### 7.1. Command requesting an action

Illustrative internal contract:

```json
{
  "commandType": "ApplyRecoveryChange",
  "schemaVersion": 1,
  "tenantId": "tenant-example",
  "caseId": "rcv-example-71",
  "authorizationRef": "authorization-example-26",
  "operationId": "operation-example-44",
  "action": "REPLACE_LOST_MFA",
  "expectedCredentialVersion": 8,
  "preparedCredentialRef": "prepared-example-63"
}
```

Identity does not accept a command merely because all fields are present. It must check:

- The caller is authorized to invoke this operation type.
- The grant belongs to the exact tenant, subject, case, and action.
- The grant is active, unrevoked, and unconsumed by another operation.
- `expectedCredentialVersion` matches current state.
- The prepared factor was genuinely created for the right subject and recovery context.
- Additional domain execution preconditions remain satisfied.

`operationId` serves idempotency, not credentialing. `authorizationRef` also should not be treated as a bearer secret carrying full authority on its own; if using a bearer capability rather than a reference, dedicated design is required for token security, audience, scope, expiration, and consumption.

### 7.2. Event announcing an occurred event

Example:

```json
{
  "eventType": "RecoveryChangeApplied",
  "schemaVersion": 1,
  "eventId": "event-example-105",
  "producer": "identity",
  "tenantId": "tenant-example",
  "caseId": "rcv-example-71",
  "operationId": "operation-example-44",
  "authorizationRef": "authorization-example-26",
  "credentialVersion": 9,
  "securityEpoch": 23
}
```

Consumers use the event only when the producer is authenticated and authorized to emit that event type. The `producer` field in JSON does not self-prove origin.

Events must carry enough info to link outcomes back to commands without containing passwords, OTPs, source documents, or recovery tokens. Correlation IDs and trace IDs aid observability; they grant no permission to transition states.

When stale or out-of-order events arrive, the orchestrator must rely on operation identifiers, source-scoped versions, and current state. Never apply a global "last event wins" rule across the system, because independent services share no natural global ordering.

## 8. Commit point and transactions in the Identity domain

The most sensitive point is when authorization is consumed and credentials change. Executing them as two non-atomic operations can lead to:

- Credentials changed, yet the grant remains usable.
- Grant consumed, yet no result exists to query.
- Two processes passing the "unused" check concurrently and mutating the account twice.

In the illustrative model, Identity keeps the grant, related credential data, operation results, and outbox within the same transaction boundary to guarantee required atomicity.

The Java pseudocode below only depicts check and write ordering; repositories, methods, and locking mechanisms are illustrative interfaces:

```java
RecoveryResult applyRecovery(
        ApplyRecoveryCommand command,
        WorkloadIdentity caller) {

    access.requireRecoveryExecutionPermission(caller, command.tenantId());

    return identityTransaction.execute(() -> {
        // Same locking discipline used on the cancel/revoke path.
        RecoveryGrant grant = grants.lock(command.authorizationRef());
        grant.requireBoundContext(command, caller);

        RecoveryResult existing =
                results.find(command.tenantId(), command.operationId());

        if (existing != null) {
            existing.requireSameRequest(command.canonicalRequestHash());
            return existing;
        }

        grant.requireActive(databaseClock.now());

        AccountSecurity account = accounts.lock(grant.subjectRef());
        account.requireCredentialVersion(command.expectedCredentialVersion());

        PreparedCredential prepared =
                preparedCredentials.lock(command.preparedCredentialRef());
        prepared.requireValidFor(grant, databaseClock.now());

        account.replaceLostFactor(prepared);
        account.advanceSecurityEpoch();
        grant.consume(command.operationId());

        RecoveryResult result = RecoveryResult.applied(
                command, account.credentialVersion(), account.securityEpoch());

        results.insertUnique(result);
        outbox.append(RecoveryChangeApplied.from(result));
        return result;
    });
}
```

Conditions for this pseudocode to be meaningful:

- All data written here belongs to the same Identity transaction; `@Transactional` in the orchestrator does not span across another service's database.
- Appropriate unique constraints exist for operation results alongside locking or version checks for concurrency.
- The request hash is computed from a canonical representation of business fields; never trust a client-supplied hash.
- Returning stored results still checks access permissions and context. A grant that expired post-commit may allow querying the old result per contract, but never allows a new mutation.
- Replacing the factor and advancing security epoch protects sessions only if downstream authentication mechanisms actually enforce that epoch.
- All cancel, revoke, or execute paths must follow consistent concurrency rules on the authoritative record.

If the current architecture places grants, credentials, and revocation locks in three separate services, you cannot assume a transaction like the example. Ownership boundaries must be re-evaluated or a protocol with explicit preconditions and intermediate states designed.

### How do cancel and execute race?

A `cancelled=true` flag in the orchestrator's database does not stop a command already dispatched to Identity.

In this model, cancellation effectiveness is decided at Identity's authorization record:

- If cancellation is recorded first under the owner's serialization mechanism, execution must be rejected.
- If execution committed first, cancellation must not report that the change never occurred.
- If ordering is unclear, the orchestrator queries Identity for the outcome.

A revocation decision at Policy not yet propagated to Identity also cannot guarantee instant blocking. If business requirements demand tighter ordering, revocation and commit must share an arbitration mechanism or a protocol designed for that requirement. Simply speeding up queues cannot solve it.

## 9. Retries, outbox, and failure recovery

### 9.1. Retries must preserve business semantics

Suppose Identity committed, yet the response was lost. If the orchestrator creates a new operation, the same user action could be interpreted as a new request.

A sounder flow:

1. Preserve the same `operationId` and locked business payload.
2. Transition to an indeterminate-outcome state.
3. Query status at Identity or retry the same command per contract.
4. If a result already exists, reuse that result.
5. If a request reuses an ID with different data, reject rather than guessing the caller's intent.

A "not found" response from a lagging read replica does not prove the operation failed to commit. Lookup APIs must state read consistency and status semantics. When the owner cannot yet conclude, returning an indeterminate state is better than instructing callers to create a new operation.

Retries should have limits, backoff, jitter, and escalation to operational handling. Permission failures, wrong subjects, or revoked grants are not transient errors to retry forever.

### 9.2. Persisting state and outbound work

Transactional outbox solves the gap when updating a database and sending a message are two separate steps: business data and an outbox row are written in the same transaction; a publisher sends after commit. Consumers still must handle duplicate messages. See [Transactional Outbox Pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

Applied to recovery, two separate places exist:

- The orchestrator saves progress steps and outbound commands in its transaction.
- Identity saves change outcomes and corresponding events in its transaction.

The orchestrator's outbox does not guarantee a command runs only once at Identity. Identity's outbox also does not prove every resource server blocked old sessions. Each outcome needs completion criteria at its corresponding boundary.

### 9.3. Workflow replay must not regenerate authority

When a workflow restarts, it must recover persisted state and reconcile in-flight operations. Never issue fresh OTPs, open new grants, or bypass deadlines simply because a worker moved hosts.

If using a replay-capable workflow engine, follow the engine's model for time, ID generation, and side effects. Workflow history data must also be evaluated for secrets and retention windows, because engines often retain activity inputs and outputs longer than typical HTTP requests.

A periodic reconciliation job can scan cases stuck in `APPLY_OUTCOME_UNKNOWN` or `SECURITY_EFFECTS_PENDING` and read outcomes from owning domains. This is a product operational mechanism, not permission to re-approve cases automatically.

## 10. Sagas and the limits of compensating actions

Saga orchestration coordinates multiple local transactions and may run compensating actions when a step fails. This model does not automatically provide single-transaction isolation; participants must handle idempotency and concurrency. See [Saga Orchestration Pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/saga-orchestration.html).

In account recovery, not every effect is permissible to reverse:

| Effect | Appropriate subsequent failure handling |
|---|---|
| Unused challenge created | Cancel or allow to expire per policy |
| Prepared factor created, not activated | Revoke and clean up prepared data |
| Notification sent | Record status; cannot un-read what recipient saw |
| Lost factor removed | Proceed to safer state; never reactivate suspected compromised factor |
| Old sessions revoked | Preserve revoked state; never recreate sessions to roll back |
| Credential change committed, email failed | Retry notification; preserve confirmed mutation result |

For instance, a notification failure is no reason to restore an old password. On accounts showing compromise indicators, reviving old state can even hand control back to an attacker.

Past the security commit point, the path forward moves toward safer states, queries results, and applies controlled intervention. If a corrective change is ever needed, it must be a new business operation with dedicated authorization and auditing, not a generic rollback call.

## 11. Session boundary and definition of completion

Changing a password or replacing MFA does not by itself prove sessions were revoked. For example, self-contained access tokens may keep passing signature verification until expiration if resource servers do not check revocation state.

A session contract must specify:

- Which sessions or tokens are affected: sessions tied to the lost factor, refresh tokens, all sessions, or a defined subset.
- Which component decides and which enforces.
- Maximum tolerable lag.
- Behavior when revocation state is unreadable.
- Criteria for recovery to be considered complete.

If using `securityEpoch`, tokens or sessions carry the epoch at issuance, while verifiers check against the authoritative value per design. Incrementing an epoch in a database creates no instant effect at places reading stale caches.

If blocking is required immediately at commit time, all relevant access paths must use enforcement mechanisms strong enough to satisfy that requirement. If the design tolerates a lag window, that window must be explicit and evaluated; do not call it "instant revocation."

Depending on business needs, states may include:

- `CHANGE_COMMITTED`: credential change confirmed.
- `SECURITY_EFFECTS_PENDING`: mandatory enforcement preconditions not yet confirmed.
- `COMPLETED`: policy completion definition satisfied.
- `NOTIFICATION_PENDING`: notification retrying; may be an auxiliary task per policy.

Not every secondary notification must block completion. Conversely, mandatory security conditions must never be downgraded to "auxiliary tasks" just to reduce latency.

## 12. Protecting the orchestrator itself

A compromised orchestrator can dispatch waves of syntactically valid commands. Therefore, minimizing its privileges adds value even when all connections stay within an internal network.

Design options to consider:

- Permit calling only dedicated recovery APIs, never broad credential modification privileges.
- Bind tenant, subject, case, and action at receiving services.
- Authorize which event types may be emitted and which command types consumed.
- Validate provider callbacks at an edge component responsible for origin verification, case binding, and replay protection.
- Avoid using the orchestrator as a central store for all secrets or identity data.
- Bound the number of cases, challenges, verification tasks, and notifications one source can trigger.
- Design operational tools so mutating state to `APPROVED` cannot automatically bypass Identity's checks.

Every case access must be authorized even if a client holds `caseId`. Unpredictable IDs reduce guessing yet do not replace authorization.

Support UIs must also traverse these boundaries. Staff asked to review or transfer cases do not implicitly hold authority to swap MFA. Manual decisions must bind to actor, reason, scope, and execution preconditions.

## 13. Cross-boundary observability and operations

A case must be traceable across services without scattering sensitive data across logs.

Typically useful info includes `caseId`, `operationId`, step name, outcome code, retry count, and state version. Internal identifiers still require read permissions and appropriate retention windows.

Do not log passwords, OTPs, tokens, document contents, or full provider responses for diagnostic convenience. Decision audits can store evidence references and needed versions while raw data stays protected in its owning domain.

Metrics that help spot boundary issues:

| Metric | What to investigate |
|---|---|
| Cases in indeterminate outcome state | Possible lost responses or commit-lookup friction |
| Wait time after credential change | Slow session enforcement or security preconditions |
| Rate of commands rejected due to version | Competing cases or stale data |
| Duplicate events ignored | Delivery behavior; spikes warrant pipeline inspection |
| Grants used out of context | Integration bugs or abuse indicators |
| Age of unsent outbox records | Backlog risk delaying progress or notifications |

Runbooks must specify when retrying the same operation is allowed, when Identity must be queried, and who is authorized to handle exceptions. Editing workflow databases to "push past a failed step" is not a safe recovery mechanism.

## 14. Concurrency scenarios and design verification

### Scenario A: Two cases replace MFA concurrently

Cases A and B are both evaluated against `credentialVersion=8`. A commits first, bumping the version to 9. B must not proceed to replace MFA based on stale preconditions.

Depending on policy, B is rejected or must be re-evaluated. The orchestrator never rewrites `expectedCredentialVersion` to 9 and retries, because doing so converts an old decision into authorization for a new state.

### Scenario B: UI cancel while command is already in flight

The user clicks cancel while Identity is executing. The Recovery API can reply "processing cancel request" while indeterminate.

The final outcome depends on the authoritative record: if cancel won, no commit occurred; if commit won, report accurately what happened and run post-commit handling if needed. Never promise "all changes canceled" just because the UI closed the screen.

### Scenario C: Stale verification event arrives late

A result for `evidenceSetVersion=3` arrives after the case moved to version 4. The orchestrator does not use that event to approve version 4.

It may record the stale event trail and ignore it for state transitions, or trigger reconciliation. Late records also never reopen already-closed cases.

### Checks needed in implementation

| Scenario | Required design outcome |
|---|---|
| Identity commits, then response is lost | Querying or retrying same operation returns stored result |
| Same operation ID, different payload | Rejected; produces no second mutation |
| Concurrent duplicate command delivery | At most one corresponding business effect |
| Spoofed success event from unauthorized producer | Does not transition case to succeeded |
| Valid grant, wrong tenant or action | Rejected at executing domain |
| Authorization expires while queued | Re-checked at execution time and rejected if invalid |
| Orchestrator restarts between steps | Recovers progress without minting fresh authority |
| Notification fails post-commit | Does not restore old credentials or sessions |
| Session cache has not received update | Accurately reflects enforcement limits and completion state |
| Cancel flag exists only in orchestrator | Not yet considered an effective execution block |
| Operator edits workflow state | Cannot bypass grant verification at Identity |

## 15. Practice exercise

Design a flow for a user who lost their MFA device yet retains a registered recovery channel. The system consists of Recovery, Verification, Policy, Identity, Session, and Notification; deployments may be combined while keeping contracts and ownership clear.

Produce:

1. A table of data owned by each domain and orchestrator permissions per domain.
2. The MFA replacement command and confirmation event, specifying which fields are identifiers and which carry authorization semantics.
3. A state machine including an indeterminate-outcome branch for lost responses.
4. The commit point, idempotency mechanism, and concurrency rules between cancel and execute.
5. Definition of completion when old sessions must be blocked.
6. Handling for two cases approved against the same credential version.
7. A runbook for when mutation committed while notifications or session enforcement are failing.

The solution must demonstrate that account mutation authority remains checked at the executing domain, while the orchestrator can continue and recover progress without expanding a case's privileges on its own.
