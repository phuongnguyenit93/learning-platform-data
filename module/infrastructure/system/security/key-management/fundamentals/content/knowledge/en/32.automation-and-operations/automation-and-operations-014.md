# Operator approval

Operator approval is a controlled authorization step executed before an operator or automation performs a sensitive operation in a key management system. Approval confirms that a specific request has been reviewed by authorized personnel within the right context, resource scope, and time limit. It is an evidenced authorization decision, not merely a chat confirmation or clicking a button.

In key management, many operations directly impact data confidentiality, integrity, and recoverability: importing or exporting key material, changing key policies, issuing grants, disabling keys, scheduling deletion, restoring key backups, replacing a KEK, bulk rewrapping DEKs, or activating break-glass access. An approval flaw can widen access privileges or cause irrecoverable data loss.

This lesson explains how to design operator approvals for automated and manual operations: risk tiering, maker-checker, quorum, binding approvals to immutable requests, identity verification, policy gates, execution via scoped service identities, anti-replay, emergency handling, auditing, and testing.

## 1. Objectives and scope

After this lesson, readers should be able to:

- Explain operator approval and distinguish it from authentication, authorization, auditing, and change tickets.
- Identify which key management operations require approval and their corresponding approval tiers.
- Design maker-checker, separation of duties, and quorums based on blast radius.
- Bind approvals to exact requests, key IDs/versions, operations, parameters, and policy revisions.
- Verify approver identities, roles, MFA, privileges, and independence.
- Design approval expiry, nonces, anti-replay, and revocation.
- Handle context or dependency changes occurring between approval and execution.
- Separate approvers from the service identity executing operations at the KMS/HSM.
- Automate low-risk operations by policy while retaining human approval for critical actions.
- Build bounded, monitored, and post-reviewed break-glass flows.
- Record audit evidence without logging key material or secrets.
- Test allow/deny, quorum, stale approvals, duplicate executions, and provider failures.

The scope covers organizational key management operational workflows. Exact API names, IAM permissions, HSM ceremony mechanisms, and native approval features depend on the provider. Models and code in this lesson serve as architectural examples to map onto your deployed platform.

## 2. What is operator approval?

Operator approval is a documented decision by one or more authorized individuals permitting a specific operation to execute once policy conditions are satisfied.

A valid approval must answer:

- Who approved?
- Do they hold an authenticated identity and permission to approve that operation type?
- Which exact request did they approve?
- Which resource/key ID/version is affected?
- Which operation and parameters are permitted?
- When was the approval created and when does it expire?
- Which policy version and dependency snapshot were reviewed?
- Are multiple independent approvers required?
- Is the approval still valid at execution time?
- How is execution outcome reconciled with the approved request?

Approval can be a stage inside an automated workflow. An operator reviews request details, assesses risk, re-authenticates, and signs or confirms a verifiable decision. The orchestrator transitions to execution only after verifying all preconditions.

## 3. Distinguishing authentication, authorization, and approval

| Concept | Question | Example |
|---|---|---|
| Authentication | Who are you? | Operator signs in with corporate identity and MFA |
| Authorization | What can this identity do? | Role `KeyCustodian` may approve rotation requests |
| Approval | Has this specific request been accepted by authorized personnel? | Approver confirms rotating KEK version 4 |
| Policy evaluation | Do context and conditions permit the operation? | No legal hold; dependency snapshot is fresh |
| Audit | What happened and who is accountable? | Logs request, approver, decision, and execution result |
| Change ticket | Which workflow tracks this work? | Change `CHG-1042` linked to the approval request |

Successfully signing in does not mean an operator can approve. Holding an approver role does not mean every request should be granted. Valid approvals must be checked alongside resource, action, context, and policy.

A ticket marked Approved is insufficient if you cannot verify who approved it, what exact request they viewed, and whether the request changed afterward.

## 4. Why is operator approval needed in key management?

Certain operations carry massive impact or are hard to reverse:

- Exporting private keys or symmetric key material.
- Importing external key material.
- Modifying key policies, IAM bindings, or HSM partition permissions.
- Issuing new grants to principals.
- Disabling or scheduling deletion of production keys.
- Restoring key backups or recovery packages.
- Replacing a KEK shared across multiple tenants.
- Bulk rewrapping DEKs or re-encrypting data.
- Activating break-glass access.
- Modifying audit configuration or evidence retention.
- Executing CA/signing key ceremonies.

Approval establishes an independent checkpoint to inspect purpose, scope, blast radius, and recoverability. It also provides accountability evidence for investigations.

Do not require human approval for routine encrypt/decrypt requests already governed by workload policies. Doing so breaks availability, causes approval fatigue, and trains approvers to click approve out of habit. Human approval should focus on privilege changes, lifecycle operations, and high-risk actions.

## 5. Classifying operations by risk

Approval policies should classify by impact rather than API name alone.

| Risk tier | Examples | Suggested controls |
|---|---|---|
| Routine | Encrypt/decrypt per workload policy | Machine authorization, auditing, and anomaly detection |
| Low | Creating narrow-scope dev keys | Policy auto-approve, owner, and auditing |
| Medium | Rotating a single service's secret | Owner approval or change workflow |
| High | Changing production key policy, broad grants, tenant rewrap | Maker-checker, security approval, canary |
| Critical | Exporting root keys, restoring master keys, scheduling deletion of shared KEKs | Quorum, dual control, ceremonies, independent auditing |
| Emergency | Containing key/credential compromise | Bounded break-glass, justification logging, retrospective review |

Risk level depends on key type, environment, tenant count, dependent data, rollback feasibility, and operation scope. The same disable action may be low risk on a test key yet critical on a multi-tenant production KEK.

## 6. Which operations require approval?

A reference policy matrix:

| Operation | Approval to consider |
|---|---|
| Create key in sandbox | Auto-approval within quotas and templates |
| Create production KEK | Key owner and security approver |
| Import key material | Dual control and custody verification |
| Export key material | Denied by default; exceptions require quorum and dedicated auditing |
| Change key policy | Independent approver, before/after diff |
| Create/revoke grant | Approval per scope and principal risk |
| Rotate key | Owner approval or controlled policy automation |
| Bulk rewrap DEKs | Data owner/security approval, batch limits |
| Disable key | Impact-based approval; emergency path for compromise |
| Schedule deletion | Quorum and dependency/retention clearance |
| Cancel deletion | Recovery/custodian approval and justification |
| Restore key backup | Quorum, integrity verification, and recovery ticket |
| HSM partition change | Operator ceremony and dual control |
| Break-glass | Emergency authorization, TTL, and retrospective review |

Do not apply this matrix rigidly across all providers. Check operation semantics, reversibility, and actual privileges executed by the API.

## 7. Maker-checker and separation of duties

Maker-checker separates the person creating a request from the person reviewing and approving it.

Basic flow:

1. Requester specifies purpose, resource, operation, and execution window.
2. Workflow fetches metadata from authoritative sources and builds a request snapshot.
3. Policy engine determines approver roles and quorum.
4. Approvers inspect full details, re-authenticate, and approve/reject.
5. Orchestrator performs final checks on approval and policy.
6. Executor service performs the exact approved operation.
7. Provider results are recorded and reconciled.

Roles may include:

| Role | Responsibility |
|---|---|
| Requester | Initiates the request and supplies rationale |
| Key owner | Confirms purpose and usage scope |
| Data owner | Confirms data impact |
| Security approver | Evaluates policies and security risks |
| Key custodian | Controls custody or ceremonies |
| Executor | Runs operations via KMS/HSM |
| Auditor | Inspects independent evidence |

Requesters must never self-approve their own requests. Executors must never alter requests or fabricate approvals to legitimize operations. For critical operations, approvers and executors should be separate identities.

## 8. Dual control and approval quorum

Dual control requires at least two independent individuals to participate in a sensitive action. Quorum is the minimum count of valid approvals needed before an operation may run.

Examples:

- 1-of-2: either of two designated approvers may accept; this is a single-person quorum, not dual control.
- 2-of-3: requires two independent approvers among three custodians.
- 3-of-5: requires three independent approvers, suited for platform-level keys or recovery ceremonies.

Quorum must rest on genuinely independent identities. Two accounts controlled by one person do not establish dual control. A group chat with many members where one account approves does not form a quorum either.

Define:

- Eligible approver set.
- Minimum count and mandatory roles.
- Whether approvers must span different teams.
- Whether approvers may also act as requester or executor.
- Handling unavailable approvers.
- Approval expiry and membership changes.
- Revoking approvals prior to execution.

In HSM ceremonies, quorum may be enforced by the device or security domain via operator cards/PINs. Application-level approval workflows do not replace HSM-enforced dual control.

## 9. Binding approval to an immutable request

A dangerous flaw occurs when an approver accepts a request and the requester modifies the resource or parameters prior to execution.

Approvals must bind to a canonical request snapshot containing:

- Unique request ID.
- Provider/account/project.
- Immutable key ID and key version.
- Tenant, environment, and purpose.
- Specific operation.
- Security-relevant parameters.
- Requested state transition.
- Requester identity.
- Rationale and change/incident reference.
- Dependency snapshot/revision.
- Policy version.
- Creation time and expiry.
- Idempotency key.

Compute a digest over the canonical representation of the request. Approval records must reference this digest. Whenever any critical field changes, the digest changes and prior approvals become invalid.

Never hash arbitrary JSON without canonical serialization: field ordering, Unicode normalization, number formatting, and omitted/null fields can cause equivalent inputs to yield different digests or differing inputs to be misinterpreted. Use a defined, versioned canonical serialization.

## 10. Approval expiry, nonces, and anti-replay

Approvals must expire. A request approved yesterday must not automatically remain runnable today if context, key state, or policy changed.

Controls:

- Short `expiresAt` matching the risk tier.
- Unique nonce or approval ID.
- Request digest binding resource/action/parameters.
- Approval valid for a single execution or designated operation batch.
- Persisting consumed/revoked state.
- Compare-and-set or transactions so only one executor claims an approval.
- Verifying policy and resource state right before execution.
- Blocking duplicate or expired approvals.
- Logging provider operation IDs to reconcile on timeouts.

Never permit copying an approval token to another request. If execution fails and needs retrying, distinguish retrying the same operation ID from creating a new request; never blindly reuse approvals.

## 11. Approval state machine

A workflow can be modeled as follows:

~~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED
    SUBMITTED --> PENDING_APPROVAL
    PENDING_APPROVAL --> APPROVED
    PENDING_APPROVAL --> REJECTED
    PENDING_APPROVAL --> EXPIRED
    APPROVED --> READY_TO_EXECUTE
    READY_TO_EXECUTE --> EXECUTING
    READY_TO_EXECUTE --> INVALIDATED
    EXECUTING --> SUCCEEDED
    EXECUTING --> FAILED
    EXECUTING --> UNKNOWN
    UNKNOWN --> RECONCILING
    RECONCILING --> SUCCEEDED
    RECONCILING --> FAILED
    APPROVED --> REVOKED
    READY_TO_EXECUTE --> REVOKED
    REJECTED --> [*]
    EXPIRED --> [*]
    INVALIDATED --> [*]
    SUCCEEDED --> [*]
    FAILED --> [*]
    REVOKED --> [*]
~~~~

| State | Meaning |
|---|---|
| DRAFT | Request being drafted |
| SUBMITTED | Request snapshot frozen |
| PENDING_APPROVAL | Awaiting sufficient approvals |
| APPROVED | Quorum reached |
| READY_TO_EXECUTE | Policy rechecked and ready |
| EXECUTING | Executor claimed the operation |
| SUCCEEDED | Provider confirmed completion |
| FAILED | Provider confirmed operation failure |
| UNKNOWN | Outcome uncertain, typically due to timeout |
| RECONCILING | Querying provider to determine state |
| REJECTED | Rejected by approvers |
| EXPIRED | Expired before execution |
| INVALIDATED | Context or request changed |
| REVOKED | Approval revoked before execution |

Never transition `UNKNOWN` straight back to `EXECUTING` by resending a destructive command. First query the provider operation ID and state to avoid executing twice.

## 12. End-to-end approval workflow

### Step 1: Create request

Requester selects operation and resource. The system resolves key ID/version from registry or provider rather than trusting caller-supplied aliases or IDs.

### Step 2: Enrich and evaluate

Workflow retrieves owner, purpose, environment, dependencies, retention, legal holds, provider state, current policy, and change tickets.

### Step 3: Freeze request

Canonical request is built, digest computed, and request transitions to `SUBMITTED`. Afterward, changing critical fields must produce a new revision and invalidate old approvals.

### Step 4: Select approvers

Policy engine determines required roles, teams, quorum, separation of duties, and risk tier.

### Step 5: Approver review

UI must display resource, operation, impact, before/after state, dependencies, rollback, expiry, and justification. Never display raw key material.

### Step 6: Authenticate and decide

Approver re-authenticates using appropriate MFA, then approves/rejects. System records identity, time, decision, rationale, and request digest.

### Step 7: Pre-execution recheck

Orchestrator confirms approval is unexpired, unconsumed/unrevoked, quorum remains valid, policy revision and resource state are unchanged, and dependency snapshot is fresh.

### Step 8: Execute

Executor service uses a short-lived workload identity with provider permissions scoped strictly to the approved operation/resource. Operators never receive key material.

### Step 9: Verify and audit

Read provider state, verify postconditions, and log operation ID and outcome. On provider timeout, move to `UNKNOWN` and reconcile.

## 13. What must the approval UI display?

A sound approval screen helps operators grasp impact before deciding.

Minimum contents:

- Request ID and requester.
- Provider/account/project.
- Key ID/version, tenant, and environment.
- Key purpose, algorithm, and classification.
- Operation and parameters.
- Current state and requested state.
- Impact on decrypt/unwrap/sign/verify.
- Count of dependent consumers and data.
- Dependency/retention/legal hold results.
- Rollback plan and recovery dependencies.
- Risk tier and applicable policy rules.
- Change/incident reference.
- Current/remaining approval quorum.
- Request expiration timestamp.
- Request digest or immutable revision.

Do not show only a green Approve button while hiding details on another screen. Operators must be able to inspect exactly what they are approving.

## 14. Approving key policy and IAM changes

Key policy or IAM modifications can grant access to new principals or expand scopes of existing operations.

Approvals should display:

- Added/removed principals.
- Added/removed actions.
- Resource scopes and wildcards.
- Conditions, tenant, network, and workload restrictions.
- Role inheritance and grants.
- Before/after policy diff.
- Effective permissions after evaluating deny/allow precedence.
- Expiration of grants or roles.
- Owner and change ticket.

A one-line policy change might grant decrypt rights across every key in an account. Evaluate effective permissions, not just text diffs.

## 15. Approving rotation and rewrap

Rotation and rewrap may be routine automation under well-defined policies, yet large-scale changes or high-blast-radius keys need approval.

For key rotation:

- Are the new key and purpose accurate?
- Do consumers support the new version yet?
- How long is the overlap window?
- Is the old key still needed for decrypt/verify?
- Is rollback feasible?
- Does a compromise incident prohibit keeping overlap?

For KEK rewrap:

- How many wrapped DEKs need converting?
- Are backups, archives, and DR covered in inventory?
- Does rewrapping preserve DEKs/data ciphertexts?
- Do transactions/CAS update blobs and version metadata atomically?
- Are retries idempotent?
- If a batch fails mid-way, what state gets recorded?

Approvals must bind to batch scope, not just key ID. If DEK counts or tenants exceed approved limits, require a new request.

## 16. Approving backup, restore, and recovery

Restoring key backups can reintroduce key material or alter trust states. Approvals must verify:

- Does the backup package have valid provenance and integrity?
- Does the package match the right key ID/version/provider/partition?
- Is anti-rollback protection in place?
- Is the recovery quorum met?
- Might the backup hold a compromised or revoked key?
- Does restoring overwrite an active key?
- Is there a plan to test inside a quarantine environment?
- Who is accountable for confirming restore completion?

Never let a single operator create a backup package, self-verify integrity, self-restore, and self-close the audit. Separate custody, approval, and execution per risk.

## 17. HSM ceremonies and dual control

Some HSM operations require operator cards, smart cards, PINs, quorum, or device-side ceremonies.

Principles:

- Each custodian uses personal credentials.
- Never share PINs or operator cards.
- Ceremonies document purpose, key ID/partition, participants, and witnesses.
- Record timestamps, device, firmware, HSM state, and operations.
- Never photograph/film secret contents or key material.
- Record card custody and handoffs.
- Separate who prepares commands from who confirms them.
- Maintain independent audits and reconcile with HSM event logs.

Application approval can serve as an orchestration layer, yet the HSM must continue enforcing internal policies. Never bypass HSM quorum simply because two people clicked approve in a web workflow.

## 18. Operator approval and automation

Automation does not eliminate approvals; it runs repeatable steps and ensures policies are checked consistently.

An automation controller can:

- Generate requests from rotation schedules or events.
- Enrich key metadata and dependencies.
- Evaluate risk tiers.
- Auto-approve low-risk operations permitted by policy.
- Wait for human approval on high-risk operations.
- Claim requests once quorum is met.
- Invoke KMS/HSM via workload identities.
- Reconcile provider state.
- Record audits and update inventories.

### Auto-approval is only appropriate when

- The operation is well-defined with narrow scope.
- Policy owners approved the template.
- Resources reside in valid inventories.
- Automated dependency/retention gates are sufficiently reliable.
- Rate limits, batch limits, and circuit breakers exist.
- Independent auditing and alerting exist.
- Automation can pause automatically when context looks anomalous.

Never use auto-approval for exporting root keys, altering CA trust anchors, or destroying shared keys if governance mandates dual control.

## 19. Separating approval from execution identity

Approvers should not need direct privileges to invoke KMS destroy or export APIs. The approval service verifies decisions; the executor service executes operations using a workload identity.

~~~~mermaid
sequenceDiagram
    participant R as Requester
    participant W as Workflow
    participant A as Approver
    participant P as Policy engine
    participant E as Executor identity
    participant K as KMS/HSM
    R->>W: Submit immutable request
    W->>P: Evaluate risk and required quorum
    P-->>W: Approval policy
    W->>A: Present exact request
    A->>W: Approve with authenticated identity
    W->>P: Verify quorum and current context
    P-->>W: Permit execution
    W->>E: Dispatch approved operation
    E->>K: Call scoped provider API
    K-->>E: Operation result
    E-->>W: Provider state and operation ID
~~~~

The executor identity requires:

- Permission to invoke only the approved action.
- Access scoped strictly to the in-scope key ID/version.
- Short-lived credentials and workload attestation.
- No permission to modify approval records.
- No permission to self-create requests/approvals.
- Rate limits and execution concurrency controls.
- Recording provider operation IDs and outcomes.

IAM/provider policies must block direct API paths from regular operators. If operators still hold privileges to call destructive APIs directly, the approval workflow can be bypassed.

## 20. Java 17: request and approval models

The examples below represent a request snapshot and approval metadata. Digests must be computed from canonical serialization outside the records; the example does not implement canonical JSON itself.

~~~~java
import java.time.Instant;
import java.util.Objects;

public record OperationRequest(
        String requestId,
        String provider,
        String keyId,
        String keyVersion,
        String tenantId,
        String operation,
        String parametersDigest,
        String policyVersion,
        String dependencyRevision,
        String requesterId,
        String requestDigest,
        Instant createdAt,
        Instant expiresAt
) {
    public OperationRequest {
        Objects.requireNonNull(requestId);
        Objects.requireNonNull(provider);
        Objects.requireNonNull(keyId);
        Objects.requireNonNull(keyVersion);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(operation);
        Objects.requireNonNull(parametersDigest);
        Objects.requireNonNull(policyVersion);
        Objects.requireNonNull(dependencyRevision);
        Objects.requireNonNull(requesterId);
        Objects.requireNonNull(requestDigest);
        Objects.requireNonNull(createdAt);
        Objects.requireNonNull(expiresAt);

        if (!expiresAt.isAfter(createdAt)) {
            throw new IllegalArgumentException("Invalid request expiry");
        }
    }
}
~~~~

Approval metadata can be modeled as:

~~~~java
import java.time.Instant;
import java.util.Objects;

public record OperatorApproval(
        String approvalId,
        String requestId,
        String requestDigest,
        String approverId,
        String approverRole,
        String decision,
        String rationale,
        String authenticationContext,
        Instant approvedAt,
        Instant expiresAt,
        String signatureReference
) {
    public OperatorApproval {
        Objects.requireNonNull(approvalId);
        Objects.requireNonNull(requestId);
        Objects.requireNonNull(requestDigest);
        Objects.requireNonNull(approverId);
        Objects.requireNonNull(approverRole);
        Objects.requireNonNull(decision);
        Objects.requireNonNull(rationale);
        Objects.requireNonNull(authenticationContext);
        Objects.requireNonNull(approvedAt);
        Objects.requireNonNull(expiresAt);
        Objects.requireNonNull(signatureReference);
    }
}
~~~~

`signatureReference` represents a reference to a signature or approval evidence verified by the identity/workflow system. Never trust a client-supplied string; verify signature, issuer, audience, role, expiry, and revocation using real mechanisms.

## 21. Java 17: checking quorum before execution

The example below illustrates a policy gate for approvals. `ApprovalVerifier` must validate signatures and identities against a trusted source; `ApprovalStore` must support atomic claims to block replay.

~~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class ApprovalGate {
    public interface ApprovalVerifier {
        boolean isAuthenticAndAuthorized(OperatorApproval approval);
    }

    public interface ApprovalStore {
        boolean claimOnce(String requestId, String approvalId);
    }

    private final Clock clock;
    private final ApprovalVerifier verifier;
    private final ApprovalStore store;

    public ApprovalGate(
            Clock clock,
            ApprovalVerifier verifier,
            ApprovalStore store
    ) {
        this.clock = Objects.requireNonNull(clock);
        this.verifier = Objects.requireNonNull(verifier);
        this.store = Objects.requireNonNull(store);
    }

    public void requireQuorum(
            OperationRequest request,
            List<OperatorApproval> approvals,
            Set<String> requiredRoles,
            int quorum
    ) {
        Objects.requireNonNull(request);
        Objects.requireNonNull(approvals);
        Objects.requireNonNull(requiredRoles);

        if (quorum < 1) {
            throw new IllegalArgumentException("Quorum must be positive");
        }

        Instant now = clock.instant();
        if (!now.isBefore(request.expiresAt())) {
            throw new SecurityException("Request has expired");
        }

        Set<String> approvers = new HashSet<>();
        int valid = 0;

        for (OperatorApproval approval : approvals) {
            if (!approval.requestId().equals(request.requestId())
                    || !approval.requestDigest().equals(request.requestDigest())
                    || !"APPROVE".equals(approval.decision())
                    || !requiredRoles.contains(approval.approverRole())
                    || !now.isBefore(approval.expiresAt())
                    || approval.approvedAt().isAfter(now)
                    || approval.approverId().equals(request.requesterId())
                    || !verifier.isAuthenticAndAuthorized(approval)) {
                continue;
            }

            if (approvers.add(approval.approverId())) {
                valid++;
            }
        }

        if (valid < quorum) {
            throw new SecurityException("Approval quorum is not satisfied");
        }
    }

    public boolean claimApproval(String requestId, String approvalId) {
        return store.claimOnce(requestId, approvalId);
    }
}
~~~~

This is an example policy gate, not a production implementation. Real quorums must enforce role diversity, organizational independence, approver revocation, and atomic approval consumption within a transaction. `claimOnce` must integrate atomically with workflow state so two executors cannot claim the same approval. After quorum passes, the system must still recheck provider state, policy version, dependency revision, and request expiry immediately before execution.

## 22. Context changes invalidating approvals

Approvals must be invalidated whenever critical conditions change.

Examples:

- Key alias points to a different key ID.
- Key version or provider account changes.
- Policy revision changes.
- Dependency inventory adds a new consumer.
- Legal hold is activated.
- Key moves to another state.
- Request parameters or batch size change.
- Approver's role is revoked.
- Incident severity or risk tier changes.
- Request expires or change window closes.

The workflow must clearly distinguish immutable fields from fields requiring re-evaluation. Not every metadata change requires re-approval, yet any change affecting the security decision must invalidate or run a fresh policy evaluation.

## 23. Emergency approval and break-glass

Break-glass is used when standard workflows cannot meet incident response timelines. It is a controlled exception, never a permanent admin role.

Conditions:

- An incident or emergency reference exists.
- Justification and scope are explicitly recorded.
- Strong identity, MFA, and compliant devices.
- Short-lived permissions scoped strictly to the right provider/key/action.
- Quorum or second-person confirmation whenever feasible.
- Independent alerts sent to security/key custodians.
- Audits logged to an independent store.
- Retrospective review within policy deadlines.
- Revoking break-glass privileges after resolution.

Urgent containment situations may require immediate revocation of sessions or disabling compromised credentials. Policies must predefine which actions are allowed automatically/emergently and which still require dual control. Never let an emergency path become a shortcut to schedule deletion or export keys without review.

## 24. Approvals for destructive operations

Operations such as scheduling deletion, destroying, purging, or deleting backup keys require strict gates.

Before approving, verify:

- Immutable key ID/version.
- Key is retired or in an eligible state.
- No consumers still create new data with it.
- Ciphertexts, wrapped DEKs, backups, archives, and DR dependencies are reviewed.
- Retention/legal holds are checked.
- Data owner confirms.
- Provider deletion windows and cancellation semantics are understood.
- Approval quorum and executor are independent.
- Dependency snapshot remains fresh at execution time.

Approval does not prove the key is destroyed. Post-execution, re-read provider state and store the operation ID/result. If the provider returns `PENDING_DELETION`, never record `DESTROYED`.

## 25. Integrating approvals with KMS/HSM and IAM

Approval workflows must coordinate with real enforcement:

- IAM identity policies limit which principals can call provider actions.
- Key policies limit resources/actions.
- Organization guardrails block bypasses.
- Workflow service verifies approvals/quorum.
- Executor identity holds short-lived credentials and narrow scope.
- HSM enforces operator roles, partition policies, and ceremonies.
- Audit pipelines capture both approval events and provider events.

Never grant destructive permissions directly to requesters or approvers. Only the executor service may invoke corresponding APIs after workflow authorization. However, the executor must also validate request digests, resources, and provider state rather than blindly running arbitrary commands from a queue.

## 26. Approval auditing and evidence

Approval records are vital evidence. Record:

- Request ID and request digest.
- Operation, resource ID/version, and provider.
- Requester identity and rationale.
- Approver identities, roles, decisions, and rationales.
- Authentication context/MFA evidence references.
- Approval timestamps, expirations, and revocation timestamps.
- Policy version and quorum requirements.
- Dependency snapshot/revision.
- Executor identity and provider operation ID.
- Outcome, error category, and postconditions.
- Break-glass rationale and retrospective review if applicable.

Never store raw key material, secrets, passwords, PINs, or tokens in approval records. Store references to identity assertions/signatures per access policy. Protect audit stores from the very roles empowered to approve or execute.

## 27. Failure handling and idempotency

Approval workflows can fail at multiple stages:

| Failure | Handling |
|---|---|
| Approver unavailable | Wait, substitute approver per policy, or let request expire |
| Insufficient quorum | Do not execute |
| Approval service unavailable | Hold request in a safe state |
| Policy engine timeout | Do not infer allow |
| Provider timeout | Move to `UNKNOWN` and reconcile operation ID |
| Duplicate message | Deduplicate via request/operation ID |
| Approval revoked | Invalidate prior to execution |
| Dependency revision changed | Re-evaluate and require fresh approval if needed |
| Executor credential expired | Refresh credential and recheck approval |
| Audit sink error | Use durable buffer or halt operation per policy |
| Provider partial success | Reconcile per resource/version; never mark entire batch succeeded |

Every operation requires an idempotency key or provider operation ID where supported by the platform. Retries must distinguish "provider never received the request" from "provider executed yet response was lost."

## 28. Monitoring approval abuse and fatigue

Approval systems themselves can become attack targets.

Signals to detect:

- Sudden spike in approvals by a single approver.
- Approvals occurring off-hours or from anomalous devices/locations.
- Suspicious identity links between requester and approver.
- A role newly granted and immediately used to approve.
- Multiple near-identical requests attempting to bypass batch limits.
- Request digest changing after the approver opened the review screen.
- Approvals reused or claimed multiple times.
- Frequent break-glass activations.
- Approvers repeatedly approving in abnormally short intervals.
- An executor calling provider actions without a workflow reference.

To reduce fatigue:

- Group similar requests into bounded, scoped batches.
- Display risk and impact clearly.
- Eliminate human approvals for routine operations already governed by policy.
- Rate-limit requests per principal and time window.
- Periodically review approver roles and access.
- Escalate when quorum stalls instead of lowering quorum thresholds.

## 29. Testing operator approval

| Test | Condition | Expected outcome |
|---|---|---|
| Valid single approval | Operation requires 1 approver | Allowed when role/context match |
| Missing quorum | Insufficient approvers | Execution denied |
| Self-approval | Requester approves own request | Denied |
| Wrong role | Approver lacks qualifying role | Denied |
| Wrong request digest | Approval bound to another request | Denied |
| Wrong key version | Key version changed | Approval invalidated |
| Expired approval | Approval past expiry | Denied |
| Revoked approver | Role revoked before execution | Re-evaluated and denied |
| Duplicate approver | One person using multiple accounts | Does not count as independent quorum |
| Replay approval | Same approval used twice | Second claim rejected |
| Policy drift | Policy version changed | Re-evaluated or fresh approval required |
| Dependency drift | Inventory revision changed | Approval invalidated |
| Alias substitution | Alias switched resource | Denied |
| Provider timeout | Operation outcome uncertain | Reconcile, do not blindly retry |
| Direct API bypass | Operator calls provider outside workflow | Denied by IAM/guardrails |
| Audit unavailable | Mandatory evidence cannot be logged | Halt or use durable buffer per policy |
| Emergency path | Valid incident and TTL-scoped privilege | Allows scoped action only |
| Break-glass expiry | Privilege expired | Subsequent operations denied |
| Batch overflow | Resource count exceeds approved limit | Halt batch and require new approval |
| Approval UI tampering | Displayed details differ from request digest | Block approval/execution |

Test end-to-end from request creation, UI review, identity verification, quorum, policy evaluation, executor, provider results, through auditing. Unit testing an `isApproved` function alone cannot prove the workflow is secure.

## 30. Practical scenarios

### Scenario A: Changing production key policy

An operator needs to grant decrypt access to a new workload. The workflow builds a request containing key ID/version, principal, action, tenant scope, and policy diff. The security approver verifies workload identity and scope. After approval, the executor service applies the policy revision. Audits record before/after diffs and provider events. If the policy diff introduces a wildcard, the policy engine rejects it even after the approver clicked approve.

### Scenario B: Batched KEK rewrap

An old KEK requires replacement. The controller constructs a batch listing wrapped DEKs, tenants, and versions. The data owner confirms scope; the security approver approves the batch digest and item limit. The executor re-wraps item-by-item with idempotency keys. If dependency revisions or batch membership change, the request is invalidated. New tenants cannot be added to an approved batch.

### Scenario C: HSM recovery

The HSM needs a key backup restore after a hardware failure. Custodians join the ceremony, authenticate with individual credentials, and inspect the backup manifest. Approvals bind to the partition, backup ID, key ID/version, and recovery plan. The HSM enforces quorum; the executor records operation outcomes. If integrity checks fail, halt the restore and open an incident.

### Scenario D: Emergency credential revocation

A workload credential is found exposed. The incident playbook permits revoking sessions/credentials under narrowly scoped emergency privileges while alerting security approvers. Post-containment, the team reviews evidence, issues new credentials, and conducts retrospective approval. Break-glass privileges expire automatically.

## 31. Implementation checklist

### Governance and policy

- [ ] Risk tiers and operations requiring approval are defined in a matrix.
- [ ] Routine operations are not bottlenecked by human approvals.
- [ ] Requesters, approvers, and executors are separated.
- [ ] Quorums rely on genuinely independent identities.
- [ ] Approver roles have owners and periodic reviews.
- [ ] Break-glass has scope, TTL, and retrospective review.

### Request and approval

- [ ] Requests carry immutable IDs and canonical digests.
- [ ] Digests bind provider, key ID/version, action, and parameters.
- [ ] Approvals include identity, role, decision, rationale, and expiry.
- [ ] Approvals cannot be replayed or applied to other requests.
- [ ] Changes in policy/dependency/context trigger re-evaluation.
- [ ] UI displays complete impact and rollback details.

### Execution and audit

- [ ] Executors use short-lived workload identities.
- [ ] IAM/provider guardrails block direct API bypasses.
- [ ] Operations support idempotency and reconciliation.
- [ ] Provider state is verified post-execution.
- [ ] Audits log request digest, approvers, executor, and provider operation ID.
- [ ] No key material, secrets, or tokens are logged.
- [ ] Negative tests cover self-approval, stale approvals, and missing quorum.
- [ ] Alerts detect approval abuse and anomalous break-glass usage.

## 32. Self-check questions

**1. What is operator approval?**

An evidenced decision by authorized personnel permitting a specific operation to execute when policy and context are valid.

**2. How does approval differ from authentication?**

Authentication verifies identity; approval is the decision accepting a specific request.

**3. Does holding an approver role allow every request?**

No. You must still check resource, action, context, policy, and request digest.

**4. Why is maker-checker needed?**

So the person creating a request cannot self-approve their own action.

**5. What is quorum?**

The minimum number of valid approvals required from an authorized approver set.

**6. Do two accounts owned by one person create dual control?**

No. Identities and control must be genuinely independent.

**7. What data must an approval bind to?**

Request ID/digest, provider, key ID/version, operation, parameters, policy, and dependency revision.

**8. Why do approvals need expiration?**

To prevent stale decisions from being used after context or states have changed.

**9. What do nonces and claim-once protect against?**

They prevent approvals from being replayed or claimed concurrently by multiple executors.

**10. What happens if a key alias changes after approval?**

Re-resolve the immutable key ID/version; if it differs from the approved target, invalidate the approval.

**11. Who should call destructive APIs at the KMS?**

An executor service with a workload identity and narrow provider permissions, after the workflow verifies approvals.

**12. Should operators retain direct destroy permissions?**

Generally no; direct permissions allow bypassing the approval workflow.

**13. Which operations suit auto-approval?**

Low-risk, narrow-scope operations with clear policies, rate limits, auditing, and reliable automated checks.

**14. Can two web approval clicks replace HSM dual control?**

No. The HSM must enforce operator roles/quorums per device semantics.

**15. Does approval replace dependency checks?**

No. Dependencies and retention must be checked beforehand and immediately prior to execution.

**16. On provider timeout, should you retry immediately?**

No. Reconcile provider operation IDs and states before retrying.

**17. Are break-glass privileges permanent?**

No. Privileges must be short-lived, narrowly scoped, and retrospectively reviewed.

**18. Should a SIEM auto-approve destruction on critical alerts?**

Not without pre-designed policies and authorizations; alerts do not substitute for approvals.

**19. Should approval records store secret values?**

No. Store only metadata and references to evidence/identity assertions.

**20. When is an operator approval workflow considered secure?**

When approvals bind to immutable requests, identities/quorums are valid, context is rechecked, executors are constrained, provider outcomes are verified, and auditing is complete.

## 33. References

- NIST SP 800-53 Rev. 5 — Security and Privacy Controls: separation of duties, least privilege, access enforcement, dual authorization, and auditing.
- NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management: key lifecycle, protection, and operational controls.
- NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management.
- NIST SP 800-63B-4 — Digital Identity Guidelines: Authentication and Authenticator Management.
- NIST SP 800-92 — Guide to Computer Security Log Management.
- RFC 8785 — JSON Canonicalization Scheme (JCS), when systems use JSON canonicalization matching the profile.
- Documentation for IAM, approval workflows, key policies, and audit logging of the deployed KMS/HSM.
- Internal procedures for change management, separation of duties, emergency access, and HSM ceremonies.
