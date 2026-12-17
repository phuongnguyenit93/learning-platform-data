# Separating Sensitive Operational Actions

> **Chapter:** Separation of duties  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Focus:** Secure design by dividing permissions and responsibilities for high-risk operational actions. Apply least privilege, secure defaults, defense in depth, fail-secure error handling, trust-boundary identification, attack-surface reduction, and pre-deployment architectural decision evaluation.

## 1. Why must sensitive operational actions be separated?

A system can tightly restrict end-user permissions yet still suffer a major incident if **one person or one technical account** can simultaneously propose, approve, execute, and erase traces of an important change. For instance, an administrative account could self-elevate access to customer data, export it, and delete logs. The risk does not stem only from malicious insiders; leaked credentials, operator mistakes, flawed deployment processes, or compromised automation accounts can cause similar damage.

**Separation of duties (SoD)** is the principle of structuring responsibilities and authorities so a single principal cannot complete an entire sensitive action chain without required independent controls. SoD can be implemented through role separation, approval requirements, deployment-path controls, temporary privilege grants, independent monitoring, and anti-impersonation safeguards preventing one principal from acting as multiple parties.

For example, instead of letting one person directly modify production access policies, the system may require:

1. A **proposer** creates a request describing the change scope and justification.
2. An authorized **approver**, independent of the proposer, inspects impact and content version.
3. An **executor with a dedicated identity** applies strictly the approved, still-valid change.
4. Execution activity and outcomes are **logged and monitored** for review by accountable parties.

Each step matters because it addresses a distinct threat: self-approval, post-approval content tampering, out-of-scope execution, and concealing results. Having four role names on a diagram helps nothing if one person holds credentials for all four roles.

### Learning objectives

After this lesson, learners can:

- Identify sensitive operational actions requiring separated responsibilities rather than letting one account handle everything.
- Distinguish SoD from least privilege, four-eyes review, **dual control**, role-based access control, and independent auditing.
- Design a **propose → approve → execute → reconcile** workflow binding identity, target, version, and expiration.
- Handle missing approvers, unresponsive policy systems, emergency changes, or stale approvals while preserving security invariants.
- Produce permission matrices, architecture decision records, and test cases demonstrating practical SoD enforcement.

## 2. Concepts to distinguish

| Concept | Core meaning | Example |
|---|---|---|
| **Least privilege** | Each identity holds only permissions needed for its task | Log viewers lack log deletion; deploy accounts cannot change IAM unnecessarily. |
| **Separation of duties** | Split conflicting duties so no single principal completes all sensitive steps alone | A permission requester cannot self-approve that access grant. |
| **Four-eyes / maker-checker** | One person prepares, another reviews and approves prior to action | Pull requests changing production policies require an independent reviewer. |
| **Dual control** | Action completes only with participation/authorization of at least two appropriate independent principals | Recovering a critical secret requires two independent authorization custodians. |
| **RBAC / ABAC** | Mechanism expressing permissions via roles / attributes and context | `requester` role can create requests; policy enforces `approver.id != requester.id`. |
| **Just-in-time (JIT) privilege** | Grant high privileges briefly per controlled request | Production config-edit rights exist for 30 minutes within an approved session. |
| **Independent audit** | Inspect activities and evidence using permissions or personnel independent of the executor | Security team views IAM-edit events that the executor cannot self-delete. |

**SoD and least privilege reinforce each other.** Least privilege bounds what each account can do; SoD governs **permission combinations and action sequences**. A person given just a few individual permissions can still abuse the system if those permissions combine to allow creating and self-approving changes. Conversely, having two approvers is insufficient if the deployment account retains full system-wide admin rights year-round.

SoD comes in two common forms:

- **Static SoD:** prohibits one person from holding conflicting roles simultaneously, such as transaction-creation admin and transaction-approval rights in the same scope.
- **Dynamic SoD:** a person may hold multiple roles, yet **cannot perform conflicting roles on the same request or work session**, e.g., cannot approve a request they created.

In practice, combine both based on risk; merely assigning distinct role names is not enough.

## 3. Classifying operations to control by consequence

Not every operational command requires two people. Design should start from **assets**, **impact if wrong**, and **reversibility**.

| Operation | Primary threat | How to separate propose – approve – execute? |
|---|---|---|
| Grant production admin privileges | Privilege escalation, control takeover | Requester cannot self-approve; granted privileges scoped and time-bound; independent grant/revoke logs. |
| Modify IAM / network policy / firewall | Open new access paths, remove defensive layers | Review exact diff and resource scope; pipeline applies only the approved version. |
| Deploy changes affecting sensitive data | Introduce malicious code or data-leak bugs | Separate author, change approver, execution identity; protect artifact source and deployment environment. |
| Run migrations or delete production data | Integrity loss, hard-to-recover data loss | Approve statement/data scope, control run window, verify backups/rollback capability. |
| Export reports containing personal data | Bulk data leakage | Approve purpose, dataset, and destination; export service uses least privilege, tamper-protected audit. |
| Rotate / recover keys, secrets | Loss of decryption capability or key exposure | Separate sensitive-action creator/approver; scope KMS rights, verify application impact. |
| Change logging configuration, retention | Hide activities or erase evidence | Operators cannot delete independent audit logs; retention edits require tighter control. |
| Restore backups | Overwrite live data, restore to wrong environment | Propose source/target, approve point-in-time and impact, verify post-restore. |
| Enable "impersonate user" permission | Access under another user's identity | Allow only for approved support sessions, narrow scope, record real operator clearly in logs. |
| Change payment / payout limits | Fraud or misdirected funds | Separate order creator, limit approver, and executor/reconciler. |

Low-impact, easily reversible actions may need only automated checks. Operations involving bulk data access or broad privilege changes require additional independent checks. Criteria are selected upfront in policy, not relaxed whenever deadline pressure rises.

## 4. Identifying roles and permission conflicts

Consider an example request to **change access permissions on a production data store**. Define roles:

- **Requester:** describes need, subject, justification, duration, and change scope.
- **Reviewer/Approver:** checks impact, necessity, organizational rules, and approves exact content. Cannot self-approve own requests.
- **Executor:** executes **strictly the approved action**, within permitted scope and time window. Can be a dedicated pipeline or service rather than a human with standing admin rights.
- **Verifier/Auditor:** reconciles actual changes against requests and evidence; holds independent observation rights without needing rights to alter targets or delete audits.
- **Policy administrator:** manages approval rules, role assignments, and emergency criteria. Permissions to alter SoD policies are themselves sensitive and must be governed.

### 4.1. Role-based permission matrix

| Action | Requester | Approver | Executor / automation | Auditor |
|---|---:|---:|---:|---:|
| Create proposal | Allowed | Possible per duty | Not needed | Read-only |
| Edit request content **before approval** | Request owner | No | No | Read-only |
| Approve **another person's** request | Not in requester capacity | Yes if authorized and conflict-free | No | No |
| Self-approve created request | **Denied** | **Denied** if also author | No | No |
| Edit payload post-approval keeping approval | **Denied** | **Denied** | **Denied** | No |
| Execute exact approved version | Not directly | Not directly | Allowed within scope | No |
| Skip approval step | No | No | Not in normal flow | No |
| Read outcomes and audits | Per scope | Per scope | For operations | Independently allowed |
| Delete/edit committed audit evidence | No | No | No | Not in business workflow |

This is a **design pattern**, not a rigid policy for every system. In small organizations, one person can act as requester on task A and approver on task B, provided controls prevent self-approving **tasks they helped create** and prevent privilege accumulation leading to self-bypass.

### 4.2. Additional conflicts to evaluate

Checking `requester.id != approver.id` is necessary yet **insufficient**:

1. Does the approver also control the executing service account?
2. Can the creator edit approval groups, role lists, rules, or grant themselves an approver role?
3. Do two accounts actually belong to the same human or credential group?
4. Can the approver grant themselves temporary admin rights and run the action out of band?
5. After approval, can the requester swap content, Git branches, or artifacts executed by the executor?
6. Does an automated approval bot rely entirely on data the requester has permission to edit?

For SoD to hold, every path to sensitive execution rights must be inventoried—including UI, CLI, pipelines, internal APIs, emergency scripts, and provider admin accounts.

## 5. Designing a verifiable approval workflow

For high-risk operational actions, a sample workflow:

```mermaid
flowchart TD
    R["Requester submits scoped request"] --> V["Validate asset, risk tier, identity, and payload"]
    V -->|Missing info| REJ["Reject / request revision"]
    V -->|Eligible| P["PENDING_APPROVAL"]
    P --> A{"Independent and authorized approver?"}
    A -->|No / error / expired| REJ
    A -->|Yes| B["Approval bound to version + digest + expiration"]
    B --> C{"Before execution: payload matches? permissions valid?"}
    C -->|No| REJ
    C -->|Yes| E["Executor uses least privilege, executes exact scope"]
    E --> F["Record outcome and immutable evidence"]
    F --> G["Verifier reconciles actual state"]
```

**Key insight:** Approval is not a boolean `approved=true` flag valid for all future changes. Approval must bind to **principal, action, resource, environment, exact content, and expiration**; the executor verifies those conditions at runtime.

### 5.1. Minimum fields of a request

| Field | Purpose |
|---|---|
| `request_id` | Stable identifier linking approval, execution, logs, and reconciliation |
| `requester_identity` | Authenticated human/workload identity from a trusted identity source |
| `action` | Specific operation type, e.g., `iam.grant_role`, `db.run_migration` |
| `target` | Affected resource, tenant, account, database, or namespace |
| `environment` | Production, staging, or explicit deployment scope |
| `payload_digest` / `artifact_id` | Binds approval decision to the **exact content** to be executed |
| `reason` / `risk_class` | Business justification and impact tier to select approval policy |
| `approver_identity` | Authorized approver identity, checked for independence from requester |
| `approved_at`, `expires_at` | Prevent stale approvals or out-of-window use |
| `execution_id` / status | Track single execution, safe retries, and outcome reconciliation |

If content is modified **after approval**, a new revision must be created and approval conditions re-evaluated. Do not allow users to alter deployment scripts, change `target`, or swap CI variables while reusing the prior version's approval.

### 5.2. Policy-enforcement execution pseudocode

```text
function executeSensitiveChange(requestId, artifact):
    request = loadAuthoritativeRequest(requestId)
    approval = loadAuthoritativeApproval(requestId)

    require(request.status == APPROVED)
    require(approval.status == VALID)
    require(now() <= approval.expiresAt)
    require(approval.approverId != request.requesterId)
    require(isEligibleApprover(approval.approverId, request.action, request.target))
    require(approval.boundVersion == request.version)
    require(approval.boundDigest == trustedDigest(artifact))
    require(approval.boundTarget == request.target)
    require(approval.boundEnvironment == request.environment)
    require(isAuthorizedExecutor(currentWorkloadIdentity(), request))

    result = executeWithScopedCredential(request, artifact)
    appendAuditEvent(requestId, approval, result)
    reconcileActualState(request.target, result)
```

This is architecture-level pseudocode. A production system must also guard against **race conditions**, ensure approval status and consumption markers update atomically, handle retries/idempotency, and prevent the executor from bypassing `require` via another endpoint.

### 5.3. Crucial invariants to uphold

```text
Must NOT execute a sensitive change if:
  - valid approval from an authorized, independent person is missing;
  - execution content/target differs from approved content/target;
  - approval is expired, revoked, or already used beyond allowed count;
  - execution identity lacks permission within scope;
  - check status or evidence is indeterminate.
```

When any required evidence is missing, transition into a controlled error/pending state. **Default deny** governs actions with sensitive impact; restoring availability happens through designed workflows, never by automatically dropping approvals.

## 6. End-to-end example: production permission change

A development team needs temporary read access to a production data zone for `analytics-worker` to run an approved job. Currently, a team lead can edit IAM, approve requests, and access audit logs. This design creates a path to self-grant permissions and conceal activity.

### 6.1. Trust boundary analysis

```mermaid
sequenceDiagram
    participant Dev as Requester
    participant Flow as Change workflow
    participant Rev as Independent Approver
    participant Run as Least-privilege Executor
    participant IAM as IAM / production
    participant Audit as Independent Audit
    Dev->>Flow: Create request + scope + artifact digest
    Flow->>Rev: Request approval for identified version
    Rev->>Flow: Approve exact version, target, expiration
    Flow->>Run: Forward approved request
    Run->>Flow: Verify approval still valid and digest matches
    Run->>IAM: Apply change within granted scope
    IAM-->>Run: Result
    Run->>Audit: Log request, approver, runner, outcome
    Audit-->>Rev: Evidence for post-change reconciliation
```

Critical boundaries:

1. **Requester → workflow:** requester-submitted data carries no authority to self-approve. The workflow authenticates the sender and validates schema and allowed request targets.
2. **Workflow → approver:** the approver must see the exact **diff**, privilege recipient, resource scope, and expiration—not merely a notification saying "a change is pending".
3. **Approver → executor:** the executor trusts approval data only from an authoritative source, never `approved=true` in a client payload or pull request comment.
4. **Executor → production IAM:** technical execution rights belong to a dedicated workload identity scoped by target; humans do not directly hold shared admin credentials.
5. **IAM/Executor → audit:** evidence sits where the deploying actor cannot arbitrarily edit/delete it; reviewers check actual state rather than merely trusting API success responses.

### 6.2. Condensed policy as data

Illustrative example expressing **policy intent** (not a drop-in configuration for a specific IAM system):

```yaml
operation: iam.grant_temporary_read
resource: production/analytics/approved_dataset
requester: developer_user_17
subject_to_grant: analytics-worker
scope: read_only
expires_at: "2026-12-10T10:00:00Z" # Illustrative timestamp
approval:
  approver_role: security_approver
  distinct_from_requester: true
  bind_to_request_version: true
  bind_to_payload_digest: true
execution:
  identity: scoped-change-executor
  one_time: true
  no_manual_override: true
audit:
  append_only_destination: independent_audit_store
```

These fields merely describe conditions. In production, a trusted server must enforce policy, authenticate identities, compute digests from immutable artifacts, and bind validity; having a YAML file alone does not stop an admin from bypassing controls.

### 6.3. Testing attack variants and error cases

| Scenario | Required response | Why |
|---|---|---|
| Requester clicks approve on own request via another role | Reject when linked to same human identity or defined conflict | Avoid paper-only separation executed by one principal |
| Approver loses approval rights before executor runs | Evaluate validity per defined policy; reject/revalidate if active authority must persist | Prevent using stale/invalid approvals |
| Creator changes target from dataset A to entire DB post-approval | Digest/version/target mismatch; require re-approval | Prevent old approval from covering new payload |
| Pipeline pulls artifact from a mutable tag | Pin immutable commit/digest and verify before execution | Prevent *time-of-check/time-of-use* |
| Executor cannot reach mandatory audit store | Per policy, halt or write to approved durable fallback | Do not report success while losing all evidence |
| IAM times out after receiving command | Do not blindly re-grant new permissions; query/reconcile status, retry safely | Timeout does not prove command failed to run |
| Granted privilege fails to auto-expire | Alert, revoke per policy, and reconcile state | SoD fails if temporary privileges linger indefinitely |

**Expected outcome:** No single person in the chain can unilaterally expand out-of-scope permissions without passing at least one independent check. Nonetheless, collusion among multiple people or compromise of the entire approval system remains possible; these residual risks must be mitigated through privilege limits, monitoring, and identity governance.

## 7. SoD in common operational workflows

### 7.1. Production deployment via CI/CD

A common model:

- Author creates commits and a pull request.
- Eligible reviewer inspects changes, required permissions, and security impact.
- Main branch is protected; requires valid reviews, automated checks, and no-self-approval rules.
- Pipeline retrieves the **approved commit/artifact digest**, verifies provenance, and deploys only to authorized environments.
- Deployment credentials hold least privilege and are never exposed directly to untrusted pull requests.
- Deploy events, reviewer identities, artifacts, and outcomes are logged to audit.

**Risks to consider:** Someone could alter branch protection settings, edit workflows to disable checks, or swap artifacts post-review. If repository admin, pipeline admin, and production deploy permissions belong to one person, "two code reviewers" may fail to stop an alternate bypass path. Protect **control-workflow policies** as well.

### 7.2. Production database migrations

Developers write migrations; reviewers assess affected data, rollback feasibility, and table-locking risks. The migration job uses a dedicated identity granted DDL rights during the deployment window, while the runtime API holds no DDL rights. Bulk deletion or large data moves may require additional approvals and backup/reconciliation confirmation.

If a migration fails, **do not grant permanent DDL rights to the API to continue**. Troubleshoot via a controlled recovery flow, inspect actual DB state, and rerun under appropriate idempotent/rollback rules.

### 7.3. Customer data exports

Export requests must specify purpose, record set, recipient, retention period, and authorization. Approvers inspect data scope rather than merely clicking "Approve". The executor exports strictly the permitted dataset, protects/encrypts transit, and sets download expiration. Logs record **who requested, who approved, which data scope, and outcome**, without necessarily logging sensitive data contents.

SoD here prevents one person from self-approving requests, bulk-exporting data, and erasing traces. Alongside SoD, enforce object-level access control, rate limits, export-volume monitoring, and short copy lifetimes.

### 7.4. Key rotation and KMS policy changes

Permission to **use a key** for encryption/decryption differs from permission to **edit key policy** or **destroy a key**. Applications using keys should not modify KMS permissions, delete keys, or alter auditing. For changes risking undecryptable data, reviewers must evaluate impact, valid backup/recovery, and transition windows.

### 7.5. User support and impersonation

Functions allowing support staff to access user accounts carry high abuse risk. If genuinely required, design scoped, justified, time-bound sessions with corresponding approval evidence and log the **real staff member's identity** clearly. Never let staff generate and then delete their own impersonation activity history.

## 8. Technical mechanisms so SoD lives beyond paper processes

A documented procedure or typing "approved" in chat is insufficient if technical systems still allow a single account to execute actions directly.

| Component | Available controls | Risks to inspect |
|---|---|---|
| **Identity / SSO** | Individual identities, appropriate MFA, account lifecycle, mapping one human to roles | Shared accounts, secondary accounts owned by same person, unrevoked stale rights |
| **RBAC / ABAC** | Separate requester, approver, executor roles; contextual conflict policies | Role creep, broad inheritance, UI-only policy checks |
| **Approval workflow** | Independence checks, immutable state, digest/version binding, expiration, cancellation/revocation | Requester editing approver, post-approval payload swap, approval reuse |
| **PAM / JIT** | Provision special access in justified, time- and resource-bounded sessions | Non-expiring privileges, standing admin paths still active |
| **CI/CD** | Protected branches, independent reviewers, immutable artifacts, dedicated deploy identity | Pipeline or secrets editable by same author |
| **Data platform** | Separate runtime account, separate migration account, export limits, independent audit | Shared DB superuser able to bypass all policies |
| **Audit / detection** | Integrity-protected logs, independent access, anomaly alerts | Executor can edit/delete evidence; logs leak secrets |
| **Policy administration** | SoD on role edits, approver-list edits, and policy bypasses | Admin adds themselves to approvers and grants rights |

**Never treat the UI as a security boundary.** Hiding an "Approve" button from the requester only improves UX; execution APIs and backends must verify identity, roles, independence, content, and approval status. Similarly, a pipeline with a review step where the deploy service account can still arbitrarily update IAM policies leaves major risk if the pipeline or secrets are compromised.

### 8.1. Separating SoD policy administration paths

A role authorized to modify conflict rules can indirectly break every control. For example:

```text
1. Admin edits policy to allow requesters to self-approve.
2. Admin creates a request granting themselves privileges.
3. Admin self-approves and executes.
4. Admin alters audit configuration to reduce detection.
```

Hence **modifying approval mechanisms** and **modifying audit logging mechanisms** are themselves sensitive operations requiring independent identities/scopes, audit trails, and detection.

## 9. Failures, timeouts, and fail-secure emergency handling

In real life, approvers may be absent, workflows may fail, IdP may stop responding, or production may need urgent recovery. Designs must define these paths beforehand rather than letting incident pressure excuse disabling all controls.

### 9.1. When the approval system fails

| Situation | Prohibited behavior | Designed behavior |
|---|---|---|
| Cannot load approvers list | Default to accepting requester as approver | Hold request in `PENDING/ERROR`; alert and restore policy source |
| Approval service times out | Set `approved=true` to reduce disruption | Do not execute until trusted approval evidence exists |
| Reviewer approved, but deploy artifact changed | Continue running under old approved flag | Require re-review of new content/digest |
| Approver's rights are revoked | Ignore valid-approver requirement | Re-evaluate approval validity per policy, reject/revalidate if required |
| Executor fails to write mandatory audit | Finish execution without leaving a trace | Halt or use approved durable fallback recording |
| Change ran, but response was lost | Blindly retry an operation with side effects | Reconcile via `execution_id`, state, and idempotency mechanisms |
| No approver reachable off-hours | Open long-lived admin role to all staff | Route to conditional, separately audited on-call emergency flow |

**Fail securely** does not mean every failure must halt the entire system. Normal operations can continue, while sensitive actions lacking verified evidence remain appropriately pending or rejected.

### 9.2. Controlled break-glass (emergency access)

An emergency process may need to allow acting before normal approval when waiting causes severe harm—for example, restoring a critical service. This must be a **pre-designed and policy-approved exception** with these conditions:

1. **Purpose and activation criteria:** only defined emergency incidents; record incident ID and justification.
2. **Identity and strong authentication:** never use anonymous shared accounts; control who can activate and associated rights.
3. **Narrow scope, short duration:** grant exact recovery capabilities needed with automatic expiration; avoid persistent system-wide admin rights.
4. **Immediate observability and alerts:** send alerts to independent monitors; logs carry timestamps, actor, scope, actions, and outcomes.
5. **Post-incident reconciliation:** independent reviewer verifies actual changes, confirms revocation, resolves discrepancies, and updates root causes.
6. **Drills:** verify the mechanism works when normal dependencies fail without creating an open emergency path susceptible to abuse.

You cannot state unconditionally that break-glass must always have two people at the moment of activation; certain scenarios involve human safety or urgent recovery specifics. When applying exceptions, clearly state **accepted risks**, compensating controls, scope, and post-incident review evidence.

## 10. Defense in depth and SoD bypass paths

A common mistake is designing SoD in one workflow while leaving alternate execution paths ungoverned:

- Approvers can log into the provider console and edit IAM directly.
- Pull request authors hold rights to edit pipeline workflows and turn off approval conditions.
- A `root` or `db_owner` account still resides in application secrets.
- A service account password is known to both the approver and requester.
- Deployers hold rights to delete audits or alter retention on the same platform.
- A non-expiring emergency privilege becomes a routine working path.
- Approval-management accounts can alter policies to drop conflict checks without verification.

These paths can nullify SoD even while the admin screen still displays two approvers. To evaluate defense in depth, ask: **"If someone completely controls the requester account, by what other path could they bypass the approval workflow?"** Then repeat the question for the approver, executor, policy administrator, and audit administrator roles.

```mermaid
flowchart LR
    R["Requester"] --> W["Approval workflow"]
    V["Independent Approver"] --> W
    W --> P["Scoped Executor"]
    P --> T["Production target"]
    ADMIN["Direct admin console"] -. "Bypass path to control" .-> T
    BOT["Long-lived deploy credential"] -. "Bypass path to control" .-> T
    T --> A["Independent Audit"]
    P --> A
    X["Policy admin"] --> W
    X -. "Policy changes also need control" .-> A
```

Defensive boundaries do not necessarily require multiple products. One identity system with sufficiently strict policies can work, provided you account for **administrative privileges over the identity system itself** and common-cause failure risks. SoD reduces a single principal's ability to abuse an action chain; least privilege limits blast radius if credentials leak; auditing and monitoring detect bypassed controls.

## 11. Verifying SoD with negative test cases

An SoD system with substance must **block** invalid paths in addition to permitting valid ones. Test cases should run in test environments or against representative simulated resources.

| Test case | Scenario | Expected outcome |
|---|---|---|
| Self-approval | Creator uses same identity to approve | Rejected; appropriate event emitted |
| Secondary account | One person holds two accounts in conflicting roles | Static policy or identity linking prevents self-approval per org model |
| Unauthorized approval | Person outside valid approver set approves | Rejected in backend |
| Post-approval edit | Change `target`, script, branch, or artifact digest after approval | Approval invalidated or re-review required |
| Replay | Use expired, revoked, or consumed approval | Does not re-execute beyond permitted count/rules |
| Wrong environment | Staging approval submitted to production executor | Rejected |
| Privilege accumulation | One person self-grants approver role or edits policy | Blocked by independent governance controls |
| Bypass path | Call production API directly, skipping workflow UI | Cannot execute sensitive operation without evidence |
| Workflow failure | Approval service times out or returns invalid schema | Does not transition to approved |
| Mid-execution failure | Partial change applied or response lost | Error/reconciliation state recorded, controlled retries |
| Audit failure | Audit store fails to write mandatory event | Defined behavior applied; traces are not silently lost |
| Break-glass | Activated outside incident criteria or past expiration | Rejected; actual privileges revoked after allowed window |
| Valid flow | Two eligible people participate on immutable artifact | Executes within exact scope, reconcilable outcome and audit |

Do not test only the "Approve" button. Test **privilege-granting APIs, execution jobs, infrastructure configs, real IAM permissions, audit history, recovery paths, and policy-editing rights**. A flow might return HTTP `403` yet still enqueue and execute a job; verify outcomes against production-equivalent state and actual evidence.

## 12. Observability, evidence, and operational metrics

SoD does not end at the approval decision. A system needs sufficient data to investigate who decided, what changed, and the actual outcome.

| Evidence / signal | Purpose | Security constraint |
|---|---|---|
| Request ID, proposer, purpose, scope | Links business need to action | Do not put secret data into free-text descriptions unnecessarily |
| Approver identity and decision | Proves independent approval | Anti-spoofing; only authorized parties can approve |
| Digest, commit, version, target, environment | Proves exact approved content | Cross-check at execution time; protect integrity |
| Executor identity and credential scope | Explains technical capabilities used | Never log tokens/passwords/keys; restrict audit access |
| Execution outcome, timestamp, target state | Reconciles success vs. partial failure | Do not rely solely on one API response if connections can drop |
| Break-glass activity, duration, revocation | Detect and investigate exceptions | Independent alerting, post-incident inspection |
| Role/SoD policy edits and log retention edits | Detect actions that could break controls | Executors cannot arbitrarily erase/alter evidence |

Useful operational metrics include: rate of requests rejected for duty conflicts; break-glass counts; expired or content-modified approvals; JIT privilege revocation latency; out-of-workflow production actions; and successful reconciliation rates. Good metrics alone do not prove security, yet reveal trends where controls are being bypassed.

**Defense in depth for evidence:** Protect logs from unauthorized modification/deletion, enforce retention policies, narrow read permissions, and verify consistency across pipeline outputs, cloud-provider states, and audit stores. Avoid turning logs into repositories of excessive secrets or customer data.

## 13. Evaluating architectural decisions before deployment

A short Architecture Decision Record (ADR) aligns SoD with actual risk instead of adding ceremonial approvals.

**Scenario:** A team currently shares one administrator account to deploy production and update IAM; deployers self-confirm changes in tickets. They want to redesign to reduce mistakes, credential abuse, and uncontrolled changes.

| Item | Details |
|---|---|
| **Assets** | Production workloads, IAM configs, customer data, deployment evidence |
| **Invariant** | No sensitive IAM change executes outside content approved by an independent principal, except under explicitly defined emergencies |
| **Option A** | Keep shared admin account, require typing "approved" in tickets |
| **Option B** | Propose via workflow, independent reviewer, bind digest and target, scoped executor identity, separate audit |
| **Choice** | Select B for sensitive production changes |
| **Trade-offs** | Higher approval latency and role-management effort; requires on-call rotation and controlled emergency flow |
| **Assumptions to verify** | No remaining uncontrolled direct admin paths; reviewer identities map to real humans; artifacts cannot be altered post-approval |
| **Evidence** | Self-approval tests, payload-swap, wrong-environment, direct API calls, policy timeout, over-privileged executor, and audit checks |
| **Residual risks** | Collusion, multi-account compromise, IAM/pipeline bugs, or break-glass abuse; requires monitoring and independent checks |
| **Owners** | Service owner, privilege-policy owner, security and operations leads per assignment |

During review, ask the crucial question: **Is there any path for one principal to satisfy approval criteria, self-certify approval, execute, and erase traces?** If yes, SoD is not yet fully enforced at the architectural level.

## 14. Practical exercise

**Context:** A SaaS platform has three work functions: production operations, customer data management, and security. The company currently uses one `ProductionAdmin` role with rights to deploy code, edit IAM, export data, adjust audit config, and delete backups. Two engineers rotate incident on-call; a team lead can both create and approve tickets.

The team needs a workflow for **customer data export requests for incident investigation**. Answer:

1. Which duties should be separated by person, role, or workflow? Which privilege grants must have expirations?
2. How do you ensure the approver approves the **exact dataset, purpose, recipient, and retention window**?
3. If one person holds both requester and approver roles, what must the dynamic policy forbid? How do you reduce the risk of one person holding two accounts?
4. If the approval service fails during a severe production incident, what state is safe? What break-glass mechanism is acceptable?
5. How do you protect evidence and verify exports were created, downloaded, deleted, or revoked on schedule?
6. List at least five test cases proving the design prevents abuse, including via direct API calls.

**Solution hints:**

- Separate requester, authorized data approver, export-execution workload, and audit verification. Grant export rights strictly within approved scope with an expiration.
- Bind approval to `request_id`, object identifier, data filters, destination, content version, and validity window; editing significant parts requires re-approval.
- Prohibit anyone from approving **their own request**, even by switching roles; govern identity and privilege accumulation in IdP/IAM. Requesters also lack rights to add approvers or edit policies.
- Without trusted approval, keep `PENDING/ERROR`. For genuine emergencies, use pre-approved break-glass policies with immediate alerts, short duration, and independent post-incident reconciliation.
- Log export events, requester/approver, scope, download link, expiration, and deletion results; audits must be protected from edits/deletions by the export account. Never log full customer record contents.
- Test self-approval, editing filters post-approval, using stale approvals, exporting to a different destination, calling APIs directly, expired permissions, out-of-policy emergency paths, and audit failures.

## 15. Checklist for designing separation of sensitive operational actions

- [ ] Listed high-risk operations, assets, principals, trust boundaries, and impact if one account is compromised?
- [ ] Identified **conflicting roles** and enforced SoD in both static configuration and per-request/session checks?
- [ ] Proposers prevented from self-approving requests they created, including via alternate roles or linked accounts?
- [ ] Approvals bound to **action, target, environment, version/content, and expiration**?
- [ ] Executor has dedicated identity, least execution privileges, and runs strictly approved artifacts and scopes?
- [ ] API, CLI, console, pipeline, worker, admin accounts, and emergency mode obey the same control principles?
- [ ] Permissions to modify **approval policies, roles, and audits** also protected?
- [ ] Production admin privileges and special credentials have temporary-grant, revocation, rotation, and monitoring mechanisms?
- [ ] When approvers, IdP, workflow, or mandatory audits fail, system holds safe state without defaulting to approved?
- [ ] Mechanisms exist for handling partial actions, timeouts, replays, retries, and post-approval artifact edits?
- [ ] Break-glass has activation criteria, authentication, short duration, alerts, and independent reconciliation?
- [ ] Audits reconcile against actual state and cannot be arbitrarily deleted/altered by executors?
- [ ] Tested **invalid paths**: self-approval, wrong person, wrong target, wrong environment, workflow bypass, expired approvals?
- [ ] Considered operational impact, latency, availability, collusion risks, and documented architectural decisions?

**Key takeaway:** Separating sensitive operational actions does not stop at splitting users into requesters and approvers. SoD works when **execution privileges are scoped**, **approvals come from independent principals**, **approved content is exactly what executes**, and **bypass paths, dependency failures, emergency access, and audit evidence** are all designed and verified. This principle combines with least privilege, secure defaults, defense in depth, and fail-secure behavior to reduce the chance that a single mistake or compromised identity loses control of the system.
