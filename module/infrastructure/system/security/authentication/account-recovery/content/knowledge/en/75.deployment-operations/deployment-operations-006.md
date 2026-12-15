# Rollback After Recovery Defect: Reverting Versions While Keeping Accounts Safe

## 1. Objectives of rollback in account recovery

Rolling back after an account recovery defect means returning the system to a safe execution path while remediating sensitive changes already created by the buggy release. Replacing container images solves only part of the problem.

In the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, defects can surface across lost-password, MFA, passkey, or authentication-device flows. A release might prevent legitimate users from receiving links; worse, it might allow token reuse, bypass identity verification, or leave an account hijacker's session active.

Even after reverting code, persisted state may still contain newly changed passwords, newly enrolled authenticators, consumed proofs, and newly issued sessions. Already-sent emails do not crawl back into queues simply because the application reverted to an earlier build. Therefore, separately determine:

- Whether the defect can continue causing impact.
- Whether the target version can read and accurately process current state.
- Which accounts, credentials, and sessions were affected.
- Under what conditions parts of the recovery flow may reopen.

The learning objective is to design a rollback plan with explicit bounds, write-blocking barriers where needed, preservation of already-committed security decisions, and post-execution verification evidence.

The examples below are illustrative designs. Table names, versions, parameters, thresholds, and deployment commands do not represent any specific production system configuration.

## 2. Opening scenario: old code runs again, yet accounts remain unsafe

Suppose release `R18` introduces a new proof format for MFA-loss recovery. Due to a state-transition bug, the completion endpoint can accept the same proof multiple times. Previously, `R17` ran stably with the older format.

During `R18`'s deployment window, the system:

1. Issued several proofs in the new format.
2. Allowed some users to change passwords or factors.
3. Issued new post-recovery sessions.
4. Enqueued notifications and session-revocation requests in the outbox.

Reverting all Pods back to `R17` raises more questions than checking whether Pods are Ready:

- Does `R17` understand the new proof format, or does it fall into a weaker verification branch?
- Do already-used tokens remain marked as consumed?
- Are sessions minted during suspicious recoveries rejected?
- Will old workers keep processing commands created by `R18`?
- Do new migrations cause `R17` to write corrupted schema values?
- Could revoked credentials be accidentally restored from snapshots?

A “previously stable” build is only a candidate. The rollback version must be safe against **current data, configuration, and protocols**, not merely pre-deployment historical state.

## 3. Classifying the defect before choosing remediation

Not every recovery defect requires the same outage scope or the same proof-invalidation strategy.

| Defect type | Examples | Immediate goal | Checkpoints when choosing rollback |
|---|---|---|---|
| Availability | Broken email template, provider timeouts | Reduce failures and control retries | Avoid duplicate sends or resend storms |
| Proof integrity | Reusable token, wrong purpose accepted | Block unsafe completions | Consumption enforcement, epochs, and validators on all writers |
| Identity verification | Skipped MFA-loss review step | Halt privilege grants or new factor bindings | Accounts granted authority during the defect window |
| Session | Recovery completes yet old sessions keep access | Revoke the right credential classes | Session stores, refresh tokens, and real enforcement checks |
| Secret leakage | Proofs or recovery codes appear in logs | Stop spread, invalidate exposed values as needed | Dispatched credentials do not vanish on code rollback |
| Data corruption | Wrong tenant, account, or contact address written | Halt affected write paths and preserve evidence | Remediate per entity; avoid overwriting valid newer changes |
| Compatibility | New build writes schemas/events old build cannot read | Prevent incompatible writers | Minimal forward fix may be safer than rollback |

A UI bug can simultaneously be a security bug. For example, an error message leaking account existence must be assessed against response contracts and abuse potential, not just `5xx` error rates.

When scope is not yet certain, document what is known and unknown. Never use “no account takeover observed yet” as a substitute for verifying proofs, credentials, and sessions within the exposure window.

## 4. States that must never be automatically reversed

Code rollback must never erase security decisions already in effect. In recovery designs, represent those decisions as versioned data or auditable events.

| Effective state | How rollback can break it | Requirement to preserve |
|---|---|---|
| Consumed proof | Restoring records from before consumption | Proof must stay unusable |
| Revoked proof | Restoring stale caches or snapshots | Revocation decision remains enforced |
| Authenticator marked lost or compromised | Bulk-restoring old bindings | Never automatically reactivate affected credentials |
| Revoked session or refresh token | Reverting check versions or swapping registries to old copies | Revoked credentials remain rejected |
| Account placed under verification hold | Reverting workflow state to verified | Re-grant authority only via evidenced workflows |
| Incremented counters or policy revisions | Reverting values alongside images/configs | Block stale writers from committing under old policies |
| Recorded audit trails | Erasing via database restore or cleanup | Preserve evidence chain and log remediation actions |

OWASP recommends reset tokens be time-limited and single-use. That is why a rollback making consumed tokens valid again breaks a core recovery property, even if the target binary previously passed all tests. See [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

NIST SP 800-63B-4 also provides guidance on handling compromised authenticators and invalidation. When referencing it as a standard, map it to your organization's applicability scope; never treat reverting application versions as grounds to reinstate revoked authenticators. See [authenticator lifecycle in SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html).

Security states need not be strictly one-way in every business workflow. For instance, an erroneous suspension can be reviewed through a dedicated process. What must be avoided is flipping states **automatically and without verification** merely to make old code run.

## 5. Response order: contain impact before restoring availability

A response sequence can be structured as follows:

```mermaid
flowchart TD
    A[Detect recovery defect] --> B[Scope impact and block dangerous write paths]
    B --> C[Verify barriers, workers, and in-flight requests]
    C --> D[Assess code, schema, config, proofs, and events]
    D --> E{Compatible and safe rollback build exists?}
    E -->|Yes| F[Deploy target build with gates still closed]
    E -->|Not yet| G[Maintain isolation and deploy minimal fix]
    F --> H[Reconcile accounts, credentials, sessions, and side effects]
    G --> H
    H --> I[Verify invariants and reopen under control]
    I --> J[Monitor and close incident with evidence]
```

### 5.1. Preserving enough evidence to bound scope

Record image digests, rollout start times, detection timestamps, related configurations, and recovery protocol versions. For every region or worker pool, know which versions executed during the exposure window.

Collect operation IDs, challenge IDs, internal account IDs, tenant IDs, outcome codes, and policy revisions under appropriate access controls. Never copy raw proofs, new passwords, TOTP seeds, or private keys into tickets or incident reports.

Preserving evidence does not mean delaying containment until all logs are gathered. You can simultaneously block dangerous paths and preserve investigative data, provided action order and timestamps are recorded.

### 5.2. Blocking the right risky actions

If proof validation is broken, prioritize blocking recovery completion and credential-modifying paths. You may also need to pause proof issuance or notification delivery if those stages are flawed. For an email-provider-only outage, there is no automatic basis to invalidate all user credentials.

Manual support paths are another execution path requiring review. Blocking public APIs while letting support agents invoke the same buggy service fails to achieve full containment.

### 5.3. Confirming the block actually took effect

A flag set to `false` in the control plane does not prove every writer has applied it. Observe test requests, worker-reported revisions, in-flight commands, and credential changes committed after the block timestamp.

Log separately the time the **block was requested** and the time the **barrier was confirmed active**. Between those two timestamps, requests that already passed initial checks or workers holding stale caches may still complete.

## 6. Designing gates and versions so rollbacks cannot reopen broken paths

Do not lump every control into a single `recoveryEnabled` flag living inside container configuration. An illustrative policy separates:

```yaml
scope: tenant-fixture
policyRevision: 108
issueEnabled: false
completeEnabled: false
deliveryEnabled: false
proofEpoch: 23
minimumRecoveryProtocol: 4
incidentReference: recovery-incident-fixture
```

This is a design schema, not mandatory field names from a library. Meanings to separate:

- `policyRevision` identifies the operational decision version and increments on policy changes.
- `issueEnabled` governs creating new challenges/proofs.
- `completeEnabled` governs executing sensitive state changes.
- `deliveryEnabled` governs dispatching notification commands appropriate to the incident.
- `proofEpoch` identifies the accepted proof generation within scope.
- `minimumRecoveryProtocol` sets the minimum compatibility floor for executors.

Closing a gate for an availability defect does not automatically require invalidating all existing proofs. Increment `proofEpoch` only when remediation requires invalidating that generation of proofs. Conversely, incrementing `policyRevision` alone does not invalidate old tokens unless validators enforce that field for that purpose.

Operational policy must reside outside ordinary image rollbacks. If reverting an image also reverts a ConfigMap back to allowing recovery completion, containment can vanish the moment old code starts taking traffic.

### 6.1. Old builds must actually obey the gate

A `minimumRecoveryProtocol: 4` field cannot stop an older binary that never reads that field. Before relying on a version floor as a barrier, ensure a trusted enforcement point sits across every write path: such as a protocol-aware service tier, an access-controlled gateway, or a privilege-controlled database procedure.

If a stale worker still holds direct write privileges to credentials without checking policy, adding a database column solves nothing. Isolate or revoke that writer's privileges, or route it through a verified execution path.

### 6.2. When policy cannot be read

For password changes, factor swaps, or post-recovery grants, never fail open when active policy cannot be determined. Temporary error responses and retries must preserve challenge state rather than consuming the proof first and discovering inability to proceed afterward.

Rejection scope should track the affected recovery path. A failure in the recovery control plane does not automatically justify disabling unrelated system operations.

### 6.3. Caching and multiple regions

TTL caches only bound staleness under assumed design conditions; they do not guarantee instant blocking. Where tight write barriers are needed, check at the commit point or use fencing with matching guarantees.

In multi-region systems, document where policy is decided, which replicas may serve authorization reads, and what happens during partitions. Never declare global containment after observing only one region adopt the new revision.

## 7. In-flight requests: needing a write-ordering point

Suppose request A reads an open gate. Moments later, operations closes the gate. If A still commits a password change without synchronization against the gate-closing decision, checking a flag at request start does not form a tight boundary.

An illustrative PostgreSQL pattern coordinates recovery completion transactions and gate-closing transactions on the same policy row. Completion takes a shared lock on the policy; operations updates that row. The goal is to establish a clear ordering between permitted completions and the committed gate closure.

### 7.1. Recovery completion protocol

The Java snippet below illustrates operation ordering, not a complete JDBC implementation. Repositories shown must share one database transaction; remote calls must not be assumed to participate automatically in this transaction.

```java
@Transactional
public void completeRecovery(CompletionCommand command) {
    RecoveryPolicy policy = policies.lockForSharedUse(command.scope());

    if (policy == null || !policy.completeEnabled()) {
        throw new RecoveryTemporarilyUnavailable();
    }
    if (runtimeRecoveryProtocol < policy.minimumRecoveryProtocol()) {
        throw new RecoveryProtocolNotSupported();
    }

    ConsumedProof proof = proofs.consumeIfEligible(
        command.challengeId(),
        command.scope(),
        command.accountId(),
        command.purpose(),
        command.proofDigest(),
        policy.proofEpoch(),
        clock.instant());

    // Abort the transaction unless exactly one valid proof is consumed.
    if (proof == null) {
        throw new InvalidRecoveryProof();
    }

    credentials.applyApprovedChange(proof, command);
    outbox.appendRecoveryCommitted(proof.operationId());
}
```

`@Transactional` must run through the application's actual transaction proxy. Exceptions used to abort must carry proper rollback semantics; never catch them and return success while the transaction still commits. Proof consumption, credential change, and outbox write must enforce consistent row-count and error contracts.

In this model, `lockForSharedUse` corresponds to a query like:

```sql
SELECT policy_revision,
       complete_enabled,
       proof_epoch,
       minimum_recovery_protocol
FROM recovery_policy
WHERE scope_id = :scope_id
FOR SHARE;
```

Bind `:scope_id` via the data-access layer. Execute the query inside the same outer transaction spanning the entire operation—not in a separate transaction that finishes right after the `SELECT`.

PostgreSQL documents `FOR SHARE` as a row lock conflicting with relevant updates, held for the duration of the transaction. When designing concrete protocols, evaluate isolation levels, timeouts, and deadlocks. See [PostgreSQL 18 Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

### 7.2. Gate-closing protocol

A revision-checked update can take the form:

```sql
UPDATE recovery_policy
SET complete_enabled = FALSE,
    policy_revision = policy_revision + 1
WHERE scope_id = :scope_id
  AND policy_revision = :expected_revision
RETURNING policy_revision, complete_enabled, proof_epoch;
```

If zero rows are returned, never assume the gate closed; policy may have changed concurrently or the scope may not exist. Operational tooling must re-read the authoritative source and resolve conflicts.

Under this locking protocol, a completion transaction already holding the shared lock can commit before the gate-closing transaction. Once gate closure commits, transactions following the same protocol must observe the closed gate or hit contention requiring handling. Thus, the meaningful milestone is **committed update and readback of the policy change**, not when an operator clicked a button.

This guarantee covers writers, policy rows, and the database participating in the protocol. It does not cover binaries bypassing the lock, regions reading a different source, or external providers that already received earlier requests.

### 7.3. Limits and how to test

A single policy row shared across an entire tenant can become a contention hotspot. Choose scopes, transaction durations, and lock-acquisition orders deliberately. Never hold row locks while waiting on email sends or slow external provider calls.

If the gate update blocks too long, containment cannot be declared yet. You may need to isolate request ingress, stop accepting new commands, or clear hung transactions per runbook, then re-verify. Killing a process also does not prove external side effects were canceled.

A vital test holds request A right at the write boundary while concurrently executing gate closure and request B. Observe actual commit order, updated credentials, and the policy each request applied. Tests that merely mock `gate.isEnabled()` never prove this barrier works.

## 8. Checking rollback target compatibility

Before switching versions, build a compatibility table sufficient for decision-making. Never compare only release names or build numbers.

| Component | Questions to answer | Conditions making the target unsuitable |
|---|---|---|
| Schema | Can target read/write current schema? | Drops columns target needs; overwrites new state |
| Proof | Does reader understand current format, purpose, and epoch? | Unrecognized format accepted via a weaker branch |
| Gate | Does target obey policy revisions and barriers? | Ignores gates or defaults open on missing data |
| Session | Does target understand credential/session versions? | Old build ignores new revocation decisions |
| Event | Do consumers understand active events and commands? | Drops security fields or duplicates side effects |
| Key/config | Are key IDs, algorithms, and policies compatible? | Requires restoring keys marked compromised |
| Migration | Does startup run risky migrations automatically? | Down-migrations or startup scripts lose data |
| Integrations | Are providers and callbacks still compatible? | Old callbacks hit removed verification paths |

### Expand–contract and rollback windows

One preparation strategy splits schema changes into phases. First add compatible structures and deploy required readers; later switch writers; drop old structures only after the published rollback window closes.

For security fields, “deserializes without error” is not compatibility. Old code can silently drop a `purpose` or `assurance` field and still succeed. New formats therefore need versioning rules and explicit rejection whenever a reader does not understand a security condition.

Dual-writes also require reconciliation: if new code writes two representations while old code updates only one, rollback leaves representations out of sync. Designate the canonical representation and block incompatible writers before resuming traffic.

### When rollback is no longer a safe option

If current schemas or security protocols are unsupported by old code, keeping recovery restricted while deploying a minimal compatible forward fix may be the safer path. Never roll back schemas, token policies, and revocation state en masse merely to let an old build boot.

The decision objective is minimizing harm and restoring trust boundaries. Image swap speed is just one factor in that decision.

## 9. Executing code rollback without confusing it with full-system rollback

A deployment state can be described by:

```text
image digest
application configuration revision
emergency policy revision
database schema version
proof format and accepted epoch
credential/session validation protocol
producer and consumer event versions
```

A rollback plan must specify which components change and which stay in force. For example, revert the image to a verified digest while keeping the gate closed at the current revision and keeping schemas and revocation state untouched.

### Kubernetes example

The following commands illustrate only part of inspecting and rolling back a Deployment. Uppercase placeholders must be replaced with verified identifiers; this is not a verbatim runbook for every cluster.

```text
kubectl --context=CLUSTER_CONTEXT --namespace=IDENTITY_NAMESPACE rollout history deployment/RECOVERY_DEPLOYMENT

kubectl --context=CLUSTER_CONTEXT --namespace=IDENTITY_NAMESPACE rollout history deployment/RECOVERY_DEPLOYMENT --revision=TARGET_REVISION

kubectl --context=CLUSTER_CONTEXT --namespace=IDENTITY_NAMESPACE rollout undo deployment/RECOVERY_DEPLOYMENT --to-revision=TARGET_REVISION

kubectl --context=CLUSTER_CONTEXT --namespace=IDENTITY_NAMESPACE rollout status deployment/RECOVERY_DEPLOYMENT --timeout=180s
```

Kubernetes Deployment rollback restores the Pod template of that revision. It does not automatically revert databases, standalone Secrets/ConfigMaps, or business state to a shared historical point. Consequently, a successful `rollout status` must be followed by security and compatibility checks. See [Rolling Back a Deployment in Kubernetes](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-back-a-deployment).

Before acting, verify the revision against its expected image digest and manifest. Tags alone may not uniquely identify an artifact. If managed via GitOps or another pipeline, update desired state through that mechanism so controllers do not revert your manual rollback back to the defective version.

During rollout, versions can coexist. Inspect HTTP servers, workers, scheduled jobs, and support tools; one completed Deployment does not mean every recovery executor has switched.

Keep gates closed while verifying the target build. Healthy Pods, open DB connections, and passing health checks reflect only part of operational readiness.

## 10. Never use database restore as an Undo button for recovery

Restoring a database to before the defect occurred can resurrect items legitimately invalidated during that interval. For example:

- Old passwords reappear after users changed them.
- Consumed proofs revert to unused state.
- Revoked passkeys or devices regain valid bindings.
- Session versions regress, letting old refresh credentials pass checks.
- Audit records and post-incident account restrictions disappear.

Point-in-time recovery is a data-recovery tool, not a mechanism that understands security semantics. With PostgreSQL continuous archiving, recovery scope may also span the entire database cluster rather than selective recovery tables. See [PostgreSQL 18 Continuous Archiving and PITR](https://www.postgresql.org/docs/18/continuous-archiving.html).

### 10.1. Restoring into an isolated environment for reconciliation

When investigating data corruption, one option is restoring historical data into an isolated environment and diffing against current state. That environment must never send emails, call production providers, or accept live login traffic.

From the diff, generate targeted remediations scoped by account, tenant, and operation. Remediation scripts must check current versions so they never overwrite newer legitimate changes. Keep per-account decision histories and results rather than running un-auditable bulk updates.

### 10.2. If production restore is unavoidable

A production restore plan must also restore post-backup security state. You may need to replay revocations from an independent durable source, bump proof generations, or force affected account cohorts through re-verification per impact assessment.

If revocation and audit stores were rolled back inside the same snapshot, never assume you have complete data to replay. Document the data-loss window, the uncertain scope, and keep sensitive paths restricted until appropriate verification plans are ready.

Never restore users' old passwords merely because a recovery was suspect. Old passwords may already be compromised and are no longer evidence of the legitimate owner. Re-verification and setting fresh credentials need their own workflow.

## 11. Remediating affected accounts, factors, and sessions

Once ongoing harm is blocked, reconcile actions taken during the defect window. Use operation IDs and trusted records to separate untouched accounts, valid recoveries, suspicious changes, and accounts with insufficient evidence to conclude.

| Data category | What to reconcile | Remediation depending on verification |
|---|---|---|
| Password | Change timestamp, causing operation, credential version | Require setting a new credential via secure verification when needed |
| MFA | Factors removed/added, assurance level used at approval | Invalidate suspicious bindings; review permissions and enrollments |
| Passkey | Credential ID, account binding, register/revoke events | Never reactivate revoked credentials merely because code reverted |
| Recovery contact | Email/phone changes and verification source | Never rely solely on a newly changed contact as recovery proof |
| Session | Sessions issued before/after operation, credential version/type | Revoke per policy, then test against real authentication paths |
| Post-recovery privileges | Authority or step-up level granted | Downgrade or force re-verification if grant basis was invalid |

OWASP treats changing MFA factors as high-risk, recommending appropriate verification and out-of-band notifications. Accordingly, a defect allowing factor changes must be handled as a sensitive identity modification; reverting the enrollment UI does not fix bindings already created. See [Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

### Session revocation must execute at the enforcement point

Incrementing `credentialVersion` in the database does not automatically invalidate already-issued JWTs if resource servers never check that version. Similarly, deleting a local session says nothing about refresh tokens, remember-me tokens, or federated sessions elsewhere.

For each credential type, map revocation check points and validity lifetimes. If any component uses purely stateless tokens, apply design-appropriate mitigations such as denylists, state checks, short token lifetimes, or containment at protected resources. Never claim instant revocation when enforcement only takes effect after tokens expire.

When notifying users, choose channels and content from verified data. An email just altered by an attacker is not automatically a trusted channel to confirm that change. Notifications should state user actions clearly without leaking proofs or secrets into support logs.

## 12. Queues, outboxes, and external side effects

A common mistake is rolling back web servers while workers continue processing old commands. Recovery may have jobs issuing proofs, sending notifications, binding factors, revoking sessions, or syncing to identity providers.

### 12.1. Distinguishing commands from committed events

Commands express actions to perform; events express facts that already happened. For example, `SendRecoveryLink` differs from `CredentialChanged`. Both message classes must not be halted or purged under the same rule without inspecting content.

- Link-sending commands from a revoked proof generation may need cancellation or quarantine.
- Audit events about changes that already occurred must continue to be preserved.
- Incident-driven session-revocation requests may still need execution even while proof issuance is paused.
- Credential-changing commands must verify execution authority and current policy right at the side-effect boundary.

Delivery gates should therefore be narrowly scoped. A switch halting every consumer could accidentally block privilege revocations essential for containment.

### 12.2. Retries must not resurrect old actions

Messages require operation IDs, scopes, and versions so consumers can validate them. Repeatable side effects need durable idempotency. If a consumer redelivers a command post-rollback, it must never mint a fresh proof just to “work around” an invalidated old proof.

When applying versioned updates, never let stale events downgrade credential/session versions. Comparisons must follow an explicit contract; raw timestamps from multiple hosts do not establish reliable causal ordering.

### 12.3. What cannot be recalled by rollback

Emails or SMS messages already accepted by providers may continue delivering even after the delivery gate closes. An in-flight remote request may also have applied side effects before the application stopped.

The safety goal is therefore ensuring old links can no longer execute sensitive actions when clicked, rather than promising every notification vanishes after cutoff. Where providers support cancellation, still verify cancellation results and plan for cancellations that fail.

For remote actions like altering factors at an identity provider, a local database transaction cannot automatically roll back remote changes. Maintain reconciliation states, operation IDs, and provider-supported remediations. Never apply blind compensations that could accidentally undo a newer valid change.

## 13. Post-rollback verification suite

Post-rollback verification must include both legitimate cases and cases that must be blocked. Testing only a happy path can miss an old build accepting overly broad inputs.

| Scenario | Expected outcome | Evidence to observe |
|---|---|---|
| Completion gate closed | No credential change or privilege grant | DB state, outbox, and response per contract |
| Proof consumed before rollback | Cannot be reused | Consumption state preserved and zero new commits |
| Proof revoked during incident | Rejected after reverting code | Real validator and revocation source |
| Proof with wrong purpose/account/tenant | Rejected | Target entity unchanged; other entities untouched |
| Proof from retired epoch | Cannot execute | Epoch checked at write boundary, not just UI |
| Request in flight during gate closure | Ordered per protocol | Commit before/after barrier cleanly explained |
| Old worker receives backlogged message | Banned action not executed | Protocol, permissions, and message handling outcome |
| Revoked credential or session | No continued access against policy | Real request to a protected resource |
| Fresh proof after reopening | Completes per policy | Credential updates once with proper privilege level |
| Policy store unavailable | Sensitive action blocked | No consumption or privilege grant outside contract |
| Failure between consume and credential update | No partial policy-violating state | Transaction outcome and controlled retry behavior |

### Testing across versions and execution paths

Run checks across relevant APIs, workers, and support tools. In canaries, confirm test traffic actually hits the target build under test. A request accidentally landing on a healthy instance proves nothing about whether other instances enforce policy.

Transaction tests need real databases and matching concurrency mechanics. Revocation tests must traverse real enforcement points. Mocks recording `revoke()` calls prove only that the app requested revocation, not that credentials are rejected.

### Stop criteria for reopening

Define conditions that immediately re-close gates or halt expansion: old proofs accepted, writers using invalid policy revisions, operations modifying out-of-scope credentials, or supposedly revoked session types retaining access. These criteria may be stricter than normal availability error thresholds.

Never reopen automatically just because error rates dropped. A buggy validator accepting every proof will also make error rates drop.

## 14. Phased reopening and measuring progress accurately

After verifying the target build and reconciling data, reopen within verified scopes. For instance, start with a test cohort, a selected tenant, or one recovery type with clear policy. Scope must be server-controlled, never based on arbitrary client headers.

A reopening sequence might be:

1. Verify all active writers comply with the current protocol.
2. Remediate or quarantine invalid commands; keep necessary audit and revocation tasks running.
3. Enable new challenge issuance for a controlled cohort.
4. Enable new notification delivery with bounded quotas.
5. Enable completion in the tested scope while revoked proofs stay rejected.
6. Monitor results and expand based on evidence; keep gate-closure ready.

Exact ordering depends on architecture. Avoid opening mass challenge issuance long before completion works, as that builds user backlogs and resend spikes. Across recovery flows with differing risk, you can reopen password resets before MFA/passkey changes if independence and safety are justified.

| Metric or milestone | What it helps answer | What cannot be inferred from it alone |
|---|---|---|
| Barrier confirmed timestamp | From when were protocol-compliant writers blocked? | All external side effects stopped |
| Policy revision per writer/region | Which components applied the new decision? | Binary enforces every rule solely by reporting revision |
| Sensitive operations post-containment | Is any write path still active? | Every observed operation is an attack |
| Old/wrong-purpose proof outcomes | Are rejection barriers still holding? | Untested branches are bug-free |
| Command backlog and age | Is there retry pressure or stale data processing? | Every backlogged message can safely replay |
| Accounts reconciled / inconclusive | How much impact uncertainty remains? | All inconclusive accounts are safe |
| Old sessions rejected in live tests | Does revocation hold on tested paths? | Every other credential class is also revoked |

Design metric labels carefully to keep account IDs, raw proofs, and personal identifiers out of general observability stores. Keep detailed investigative data in access-controlled logs/audits.

## 15. Minimal runbook for a recovery rollback

A runbook can be organized into short sections, each with clear conditions and completion evidence:

```text
Incident and scope:
  - Recovery types and actions affected
  - Related releases/configs/protocols
  - Exposure window and unknowns

Containment:
  - Scope and policy revision to apply
  - Gates to close; writer/worker paths to isolate
  - Barriers and how in-flight requests are verified

Deployment decision:
  - Target artifact by digest
  - Schema/proof/session/event compatibility
  - Operational policies remaining in force
  - Fallback if target build is ineligible

Reconciliation and remediation:
  - Accounts/operations/credentials/sessions to process
  - Backlogged commands and remote side effects
  - Version guards, idempotency, and per-action evidence

Verification and reopening:
  - Mandatory negative tests and positive controls
  - Cohorts, quotas, expansion or re-closure rules
  - Unverified areas and follow-up owners
```

Fill real values from verified inventories, artifacts, and audits. Never pick a revision by guessing “one version back is enough”, never equate detection time with exposure start time, and never conflate “rollout finished” with “accounts remediated”.

An incident can reach “code is safe” while accounts still await reconciliation. Report both statuses clearly so data remediation does not stop simply because deployment dashboards turned green.

## 16. Practice exercise and self-check questions

### Practice exercise: rollback with new proofs and old workers

Suppose release `R18` has a bug accepting reused proofs. There are two regions, an old worker that does not understand `proofEpoch`, and `R17` cannot read the proof format `R18` already issued. Some emails were already accepted by the provider, some accounts changed MFA, and some sessions were issued during the defect window.

Design a response meeting these requirements:

1. Identify actions to block immediately and distinguish them from audit or revocation tasks that must keep running.
2. Explain why adding an epoch field alone fails to block the old worker.
3. Define verifiable containment timestamps per region.
4. Decide whether `R17` qualifies for rollback; if not, describe how to keep recovery restricted and ship a minimal fix.
5. Preserve consumption/revocation enforcement while handling incompatible new proofs.
6. Reconcile accounts that changed MFA without bulk-restoring old factors.
7. Handle already-sent emails by securing the completion point rather than assuming notifications can be recalled.
8. Verify issued sessions against real protected resources.
9. Pick a reopening cohort, verify old proofs fail, and confirm new proofs work strictly once.

A strong answer separates proven facts from assumptions. For instance, “all Pods are back on R17” does not fix a worker ignoring epochs, and “incremented session version” does not prove stateless JWTs are rejected at resource servers.

### Self-check questions

- Why can restoring the token table from backup increase account takeover risk?
- Under what conditions can a transaction that checked a flag before gate closure still commit?
- When should `proofEpoch` increment, and why must it stay distinct from `policyRevision`?
- Is a rollback binary that silently ignores new fields without erroring truly compatible?
- Why can halting every consumer impede containment?
- What evidence proves a session was effectively revoked?
- When can code be fixed yet the incident still cannot be declared resolved?

Successful recovery rollback returns execution paths to a safe state, preserves security decisions already enacted, and resolves remaining account modifications. Completion milestones must rest on proven rejection of invalid proofs/credentials and verified reopening alongside application deployment status.
