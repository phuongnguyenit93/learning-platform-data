# Reconciliation

## 1. Why is reconciliation needed after provisioning?

In identity and access management, **reconciliation** is the process of collecting account, attribute, and permission states from relevant systems, comparing them against desired state established by policy, and resolving or routing discrepancies to accountable parties. This can be called **identity and access reconciliation**.

Provisioning pushes changes to target systems: creating accounts, updating departments, adding groups, or assigning roles. Deprovisioning revokes what is no longer valid. Reconciliation answers a different question: **does current actual state still match authorized grant and revocation decisions?**

A command logged as successful cannot answer that question alone. For example:

- The connector sent a request, yet the app is still processing asynchronously.
- A revocation request failed and has not yet retried successfully.
- An administrator granted permissions directly in the application after the last sync.
- A user transferred departments, yet the old group was not removed.
- A local account pre-existed before the application integrated with IAM.

The discrepancy between desired state and observed state is commonly called **drift**. Reconciliation detects both missing permissions causing work disruption and excessive permissions causing access risk. Under least privilege, discovering excess permissions matters no less than provisioning needed ones.

For example, Lan transfers from Accounting to Customer Support. IAM granted `support-reader`, yet `payment-approver` remains on the finance app. Tracking only the new role-grant command might report completion while Lan retains payment approval access. Reconciliation must detect and track removal of old permissions until verified.

## 2. Three components of reconciliation

### 2.1. Desired state

Desired state is computed from authoritative sources and decisions, not merely copied from one HR table. Common inputs include:

- Active identity, employment type, and end date from HR or contractor management sources.
- Access policies based on role, department, location, or relevant attributes.
- Approved, unexpired, and properly scoped access requests.
- Exceptions with accountable owners and expiration timestamps.
- Constraints such as prohibiting simultaneously requesting and approving the same transaction.

Authoritative sources may vary per field. HR may decide employment status, IAM decides approved permission sets, and applications retain certain personal preferences. Define decision authority per attribute and relationship rather than assuming one system is always right for every datum.

Actual permissions present do not become permitted permissions on their own. If an admin role was added directly inside an app, folding it into desired state just to eliminate drift legitimizes an unapproved change.

### 2.2. Observed actual state

This is data read from target systems: whether an account exists, is active, which groups it belongs to, which roles are assigned, and current attribute values.

Every collection run must carry metadata about observation quality: read timestamp, query scope, pagination completion, connector errors, and record versions if provided. An account list lacking completeness metadata can trigger wrong revocation decisions.

For example, a connector reads only 200 of 1,000 accounts because page three errored. The 800 unread accounts are in an **unknown** state, not deleted. Likewise, a reader account missing a group due to insufficient permissions does not prove that group does not exist.

### 2.3. Comparison rules and management scope

Reconciliation must know which objects and fields IAM is authorized to manage. An application may simultaneously hold IAM-managed employee accounts, ops-managed integration accounts, and break-glass accounts with separate controls.

Read scope for discovery may be broader than write scope for remediation. Seeing an unfamiliar account does not automatically permit reconciliation to delete it.

Also distinguish two permission-management models:

- **Full management of a defined permission set:** IAM holds authority over every permission in this set. Excess permissions within the set are revocation candidates after safety checks.
- **Additive management:** IAM is accountable only for permissions granted by a specific flow. Permissions outside that scope must be classified or routed to owners, never auto-deleted blindly.

An additive model does not imply out-of-scope permissions are automatically safe. It defines who has authority to act, while suspicious access still requires investigation.

## 3. Discrepancies to classify

| Discrepancy type | Example | Initial handling direction |
|---|---|---|
| Missing account | In-scope employee lacks an app account | Check identity matching, grant conditions, and provisioning errors |
| Wrong status | Departed person still has an active account | Prioritize via revocation flow; verify actual status |
| Wrong attributes | Department or manager not yet updated | Cross-check authoritative source and mapping rules |
| Missing permissions | Approved permission absent at target | Check effective time, policy conditions, and equivalent rights |
| Excess permissions | Old role persists post-transfer | Identify grant path, then plan revocation |
| Unowned / unlinked account | Target account exists without linked identity | Investigate origin, owner, and scope before acting |
| Ambiguous identity match | Two accounts match the same attribute | Block automated mutations and require verification |
| Insufficient data | API errored or list incomplete | Record unknown; do not conclude matched or absent |

An **orphan account**—an account lacking a valid linked subject or owner per governance criteria—must be distinguished from an unlinked account. A service account owned in another system may be unlinked in IAM yet serve a valid purpose. Classification must rely on evidence, not merely absence from an HR roster.

## 4. Correlating the right identity before computing drift

Comparing valid attributes of two different people still yields dangerous results. Therefore, **correlation**—determining which subject owns which target account—must precede drift remediation.

A common design stores links between stable IAM identity IDs and target app account IDs:

```text
identityId: person-0742
targetSystem: expense-app
targetAccountId: account-39186
```

Display names, emails, or logins can change or be reassigned. Never assume they are immutable identifiers. For rehires, systems must also know whether policy restores the old account or creates a new link; never guess solely from matching emails.

Correlation rules must specify:

1. Which attributes locate candidates.
2. Which conditions suffice to confirm a link.
3. How to handle zero or multiple candidates.
4. How to detect stale links or recycled accounts.

Never pick the first record when multiple candidates match. Pause automated mutations on involved records and escalate to accountable reviewers.

Data normalization must also respect per-field semantics. Membership sets can compare order-insensitively, but never arbitrarily lowercase all identifiers or strip characters. Bad normalization can collapse two distinct accounts into one.

## 5. A complete reconciliation cycle

```mermaid
flowchart TD
    A[Read authoritative sources and policies] --> B[Compute desired state]
    C[Collect target system state] --> D[Check completeness and correlate identities]
    B --> E[Compare within management scope]
    D --> E
    E --> F[Classify and plan]
    F --> G{Eligible for automated remediation?}
    G -->|Yes| H[Re-check versions and execute]
    G -->|No| I[Await data or accountable reviewer]
    H --> J[Read back target state]
    J --> K{Desired conditions met?}
    K -->|Yes| L[Close discrepancy with evidence]
    K -->|No| I
```

### Step 1: Lock run context

Each run needs an identifier, application scope, policy version, and observation window. Desired state must consider effective timing. Access approved for next week is not yet access to grant today.

### Step 2: Collect and validate data

Read required sources and check pagination, connector permissions, data freshness, errored records, and anomalous count swings. If HR returns empty due to an integration fault, never turn that into termination decisions for all employees.

Distributed systems do not always offer simultaneous snapshots across all sources. When reads span noticeable intervals, record that gap and re-verify before impactful changes.

### Step 3: Compute deltas

For a properly correlated account, let:

```text
D = valid desired permission set at evaluation time
A = observed actual permission set
M = permission set within IAM management authority

Missing permissions = (D ∩ M) − A
Excess permissions  = (A ∩ M) − D
```

This calculation assumes both sets use the same permission representation. If `A` holds groups while `D` holds business roles, apply appropriate mappings before set difference.

Outputs are **change candidates**, not immediate execution commands. Approved temporary access, unexpired exceptions, and business conditions must factor into desired state; missing data, ambiguous matching, or unclear scope must block corresponding automated actions.

### Step 4: Plan and apply controls

Each proposal must list affected accounts, attributes or relationships, before/after values, policy basis, owner, and risk level. Low-risk actions can automate per policy; high-impact actions need approval or separate checks.

Before executing, re-read or verify versions of desired state and target records. If either changed, recompute rather than applying an outdated plan. Version-conditional writes work only when targets support them; otherwise, use risk-appropriate coordination and verification.

### Step 5: Verify and close the loop

After dispatching changes, read back target data to verify postconditions. For asynchronous targets, wait and read back within defined bounds. If time runs out without verifying outcomes, keep the discrepancy unverified and escalate; never mark success from an acceptance response alone.

An illustrative operational state sequence:

```text
DETECTED → PLANNED → APPLIED → VERIFIED → CLOSED
```

`APPLIED` reflects only the internal convention that a change was sent or executed. `VERIFIED` requires observed target-condition evidence. If policy changes render a proposal obsolete, cancel the plan with an explicit reason rather than reporting fixed.

## 6. Example: reconciling after a role transfer

Suppose an expense app has `expense-read`, `expense-approve`, and `expense-admin`. IAM holds authority over these three permissions for employee accounts. An emergency account is discovered but belongs to a separate management process.

| Account | Desired state | Observed state | Conclusion |
|---|---|---|---|
| `account-101` | Active, `expense-read` | Active, `expense-read`, `expense-approve` | Revocation candidate for `expense-approve` |
| `account-102` | Active, `expense-read` | Account not found | Check matching and completeness before proposing creation |
| `account-103` | Disabled post-exit | Still active | Priority discrepancy for remediation |
| `emergency-01` | Governed by emergency account workflow | Active, `expense-admin` | Route to right owner; do not auto-delete for absence from HR list |

For `account-101`, handling might proceed as:

1. Confirm account link to the right person and effective job transfer.
2. Compute desired state from policy and unexpired approvals.
3. Identify origin of `expense-approve`: direct grant, group membership, or inherited role.
4. Select updates on the exact grant path and check impacts on others.
5. Execute after re-checking data and safety conditions.
6. Read back permission relationships; if effective-access observability exists, verify the user lost approval access in tested scope.

If approval access comes from a group, deleting a same-named direct assignment may fail to fix the issue. Conversely, editing a shared group role can affect many people. Reconciliation must identify the exact **grant path**, not merely compare final permission names.

A system that reads only direct assignments should report its verification scope as direct assignments. Never claim full effective-access verification when nested groups, inherited roles, or access-time policies remain unobserved.

## 7. Full, incremental, and event-driven reconciliation

**Full reconciliation** scans the entire defined scope. Useful at initial setup, after major configuration changes, or to catch drift absent from event streams. The tradeoff is high query volume and managing pagination, rate limits, and data freshness.

**Incremental reconciliation** processes only objects changed since the previous tracking point—a cursor, watermark, or source-provided equivalent. It cuts workload, yet requires knowing how sources report updates, deletions, and cursor expiry. Never infer deletion simply because a record is absent from an incremental delta.

**Event-driven reconciliation** triggers on changes like transfers or contract ends. It enables fast reaction, though events can duplicate, lag, or arrive out of order. Processing must respect current authoritative state and effective times rather than mechanically applying messages in arrival order.

In one concrete implementation, Microsoft Entra describes an initial provisioning cycle followed by incremental cycles using watermarks to track changes. This illustrates one product's mechanics; not all connectors share identical cycles or observability. [Microsoft Entra provisioning cycle documentation](https://learn.microsoft.com/en-us/entra/identity/app-provisioning/how-provisioning-works).

One design uses events for fast response, incremental sync for routine operations, and broader scheduled scans to catch gaps. Frequency must balance risk, revocation SLAs, API capacity, and actual coverage; no single interval fits every app.

For workloads or service accounts, authoritative sources may be service catalogs and ownership registries instead of HR systems. Reconciliation principles remain similar, though existence, retirement, and operational dependencies require separate definitions.

## 8. Controlling drift remediation

### 8.1. Halting on anomalous volumes

If a run suddenly proposes disabling most accounts, investigate empty sources, filter bugs, bad mappings, or lost read permissions. Volume, percentage, and critical-group thresholds help bound blast radius. Thresholds are control signals, not proof that sub-threshold changes are all right.

Microsoft Entra provides accidental deletion prevention using thresholds that hold affected changes for review when safety limits trip. This illustrates adding safety interlocks to automated revocation. [Accidental deletions documentation](https://learn.microsoft.com/en-us/entra/identity/app-provisioning/accidental-deletions).

Holding a batch due to untrusted data does not mean ignoring an independently verified exit. Urgent exits still route through authoritative processes with separate evidence and scope.

### 8.2. Do not confuse disabling with deletion

Disabling, removing permissions, and deleting accounts are distinct actions. Deletion can sever business data links or complicate recovery. Depending on the app, workflows may block access, revoke permissions, transfer data, and only later process the account per retention policy.

Disabling an account in one system also does not necessarily end active login sessions, tokens, or issued access keys. If the goal is terminating access, completion criteria must include relevant mechanisms in app scope. Never put secrets, tokens, or passwords into reconciliation logs to prove revocation.

### 8.3. Handling retries and concurrent updates

Operations should aim for **idempotency**: re-running the same valid intent does not duplicate accounts or permission relationships. After an account-creation timeout, look up and verify outcomes before retrying creation; timeouts do not confirm the first attempt failed.

Transient errors can retry with exponential backoff and caps. Data errors like ambiguous matches or invalid attributes require classification and remediation rather than infinite loops. On every retry, re-check intent validity; a stale grant command must never restore legitimately revoked access.

Two reconciliation runs can also spot the same discrepancy simultaneously. Coordinate per account or job to avoid duplicate processing and detect version changes. Even with coordination, post-write verification stays necessary because targets may receive out-of-band updates from other channels.

### 8.4. Keeping exceptions governed

Exceptions need reasons, approvers, owners, scope, and expiration timestamps. At evaluation time, valid exceptions can shape desired state. After expiration, re-evaluate against policy.

Never resolve drift by putting accounts on an indefinite ignore list. If remediation must pause temporarily, records must keep surfacing the open risk and accountable owner.

## 9. Pseudocode for the planning step

The example below illustrates planning thinking, not production code for a specific product. Check functions encapsulate each system's business rules and data-quality checks.

```text
function planReconciliation(identityId, targetSystem):
    context = loadAuthoritativeContext(identityId, targetSystem)
    if not context.isValidForDecision():
        return WAIT_FOR_VALID_SOURCE

    link = correlateIdentity(identityId, targetSystem)
    if link.isAmbiguous():
        return MANUAL_REVIEW

    observation = observeTarget(identityId, link, targetSystem)
    if not observation.isSufficientForDecision():
        return WAIT_FOR_TARGET_EVIDENCE

    desired = evaluatePolicy(context)
    scope = resolveManagementAuthority(identityId, targetSystem)
    if not scope.isKnown():
        return MANUAL_REVIEW

    candidates = compare(desired, observation, scope)
    plan = attachReasonsAndPreconditions(candidates, context, observation)

    if plan.hasAmbiguousRightsOrProtectedAccounts():
        return MANUAL_REVIEW
    if not passesBatchSafetyControls(plan):
        return HOLD_AND_INVESTIGATE

    return PLAN_READY_FOR_AUTHORIZED_EXECUTION
```

The function does not immediately mutate after subtracting two permission sets. Separating planning from execution enables impact review, precondition checks, and evidence retention. Before applying an aging plan, re-verify data freshness and approval validity.

## 10. Evidence and operational metrics

A useful discrepancy record should show who or what is affected, which sources and policies produced desired state, what was observed at the target, which action was chosen, and verification outcomes. Store run ID, detection timestamp, versions, request ID, handler, and closure timestamp for traceability. Collect only needed data and protect logs because they contain identity and access details.

Metrics should reflect outcomes, not merely command counts:

- Open discrepancies by type, risk tier, and target system.
- Time from detection until remediation verification.
- Revocations exceeding committed deadlines.
- Accounts lacking confirmed owners or with ambiguous correlation.
- Percentage of scope observed successfully and age of last complete scan.
- Expired exceptions, jobs awaiting verification, and batches held for investigation.

"Zero discrepancies detected" means little without coverage figures. If a connector observes only part of an app, reports must surface the unknown portion. Never present zero as proof of full compliance.

Reconciliation also differs from **access review**, where accountable reviewers decide whether permissions remain necessary and valid for business purposes. Reconciliation checks alignment between decisions and reality; access reviews can change the decisions themselves. Both complement each other: a system can match its approved list 100% while that list itself still needs periodic review.

## 11. Self-check scenarios

**HR returns an empty list. Should all employee accounts be disabled?**

No. First verify whether data is complete and reflects true business state. Hold decisions dependent on untrusted sources, alert owners, and inspect integrations. Independently evidenced exits still proceed through dedicated authoritative workflows.

**A role-removal command returned success, yet readback still shows that role. Can the discrepancy be closed?**

Not enough evidence to close. Check processing lag, potentially stale read replicas, and alternative grant paths. Continue verifying within defined limits or escalate, rather than treating command acceptance as final state.

**An account absent from IAM holds administrative permissions. Is deleting it the first step?**

The first step is identifying subject, origin, purpose, management scope, and risk. It could be a valid break-glass account, an unlinked service account, or unauthorized access. Investigation and incident response determine next steps.

**A permission revoked yesterday reappears after today's reconciliation. What needs checking?**

Check policy versions and source data, lingering retry jobs, event ordering, inherited grant paths, and direct in-app edits. Fixing the symptom once fails if decision sources or grant paths keep recreating that permission.

In deployment, completion criteria must tie to verified states within explicit observation scopes: accurate identity correlation, trustworthy sources, authorized changes, and discrepancies closed with target-system evidence.
