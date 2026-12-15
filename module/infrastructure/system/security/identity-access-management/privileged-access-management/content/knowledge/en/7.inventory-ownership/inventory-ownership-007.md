# Allowed Use Case

In the **Inventory and ownership** chapter, an allowed use case is the permitted usage scenario of an identity, account, credential, or privileged entitlement. It describes **what work may be done, by whom, on which resources, and under what conditions**, while identifying the unit accountable for confirming that need.

In Privileged Access Management (PAM), this information connects business need with entitlement inventory, least privilege, JIT/JEA, vaults, credential rotation, and usage evidence. An account holding broad technical privileges does not mean everything it is technically capable of doing is authorized by the organization.

This lesson uses allowed use case in the sense of a governance model. Field names, states, and examples are not a single data standard or configuration of any particular PAM product.

## 1. Learning Outcomes

After this lesson, learners can:

- Write an allowed use case concrete enough for owners to review and operators to apply.
- Distinguish permitted purpose, technical privileges, per-request approval, and actual grants.
- Link use cases to identities, credentials, system scope, consumers, and accountability.
- Translate verifiable conditions into controls at grant issuance and execution time.
- Handle out-of-purpose requests, exceptions, version changes, and retirement.
- Evaluate evidence to distinguish compliant usage, verified violations, and insufficient-data cases.

## 2. Why Must Inventory Record Permitted Usage Purposes?

An inventory listing only `svc-admin` as an admin account with its password in the vault still fails to explain what the account is used for. When a usage request arrives, approvers struggle to tell whether the proposed action aligns with original intent.

Allowed use cases establish grounds for these questions:

- Does this account serve operations, deployment, backup, recovery, or emergency access?
- Is it intended for automated workloads, humans, or a broker executing on their behalf?
- Which resources and actions are genuinely needed for the work?
- Is viewing or exporting credential values allowed?
- Which conditions must hold before granting privileges or performing operations?
- Who is accountable for confirming need, reviewing changes, and handling misuse?

For example, a backup account may need to read data to create copies. That does not implicitly allow using it to query customer data for an ad-hoc report, open an administrative console, or restore production data to development.

Purpose information also exposes privileges exceeding need. If the use case only calls for checking status and restarting one service, yet the identity can modify every service on the host, technical privileges exceed confirmed need.

## 3. Distinguishing Four Decision Layers

| Layer | Question | Example |
|---|---|---|
| Allowed use case | What type of work is organizationally permitted under defined conditions? | Restart two service instances during production incident handling |
| Technical privileges | Which actions is the identity capable of performing? | Account holds full host administrative privileges |
| Specific request approval | Does this instance meet conditions and receive approval? | Approve request tied to incident INC-2092 |
| Grant and execution | Which privileges are actually granted, for how long, and what was done? | 20-minute grant; broker restarts the exact instance |

An approved allowed use case does not replace per-request approval when policy still requires that step. Conversely, someone clicking approve on a request should not unilaterally expand permitted purposes if they lack authority to modify policies or use cases.

A line of text in inventory also does not enforce behavior by itself. If users receive a host-wide admin password, writing "only use to restart services" does not stop them from using the password for other actions. Corresponding controls are needed at the entitlement, broker, or target-system layer.

### Purpose, Actions, and Expected Outcome

Three items should be recorded separately:

```text
Purpose: Recover stalled order processing during an incident.
Actions: View status and restart the selected service instance.
Expected outcome: Instance returns to healthy operation, with post-action verification evidence.
```

A desired outcome does not automatically permit every means of achieving it. "Recover the service" does not implicitly allow rebooting the entire host, modifying source code, disabling monitoring, or reading another application's secrets.

## 4. Writing a Sufficiently Specific Allowed Use Case

### 4.1. Minimum Components

| Component | Content to Record |
|---|---|
| Identifier and version | Use case ID, version, state, and validity period |
| Business need | Valid work and rationale for needing privileges |
| Eligible subjects | Eligible humans, groups, or workloads with verifiable identifiers |
| Executing identity | Target account, role, or broker identity actually exercising privileges |
| Resources | System scope and exact targets or controlled selection rules |
| Actions | Permitted actions at a sufficient level of granularity |
| Conditions | Work reference, environment, channel, timing, authentication, and required approvals |
| Credential handling | Whether secrets are issued directly, used via broker, or issued as short-lived credentials |
| Evidence | Data required to reconcile requests, grants, and actual activity |
| Ownership | Contacts confirming business need, operations, credentials, and reviews |
| Lifecycle | Review milestones, conditions for suspension, replacement, or retirement |

There is no need to cram every implementation detail into one text box. You can split into a use case record and links to version-controlled inventory, policies, or runbooks. What matters is that reviewers can trace directly to the exact applicable content.

### 4.2. Comparing Weak vs. Auditable Descriptions

| Overly Broad Description | Clearer Formulation |
|---|---|
| Production administration | Check status and restart two orders service instances via broker during incidents on this system |
| Used for automation | Identified backup workload reads selected data objects during managed scheduled runs |
| Technical support | Verified vendor personnel view diagnostics on designated resources within support windows |
| Emergency handling | Responder role uses emergency flow per separate triggers, duration limits, and evidence |
| Used as needed | Specify triggering work conditions, authorized parties, and constraints prior to usage |

Do not use `maintenance`, `admin`, or `support` as catch-alls for unimagined tasks. If new work emerges, evaluate and add it in a controlled manner.

## 5. Tying Use Cases to Inventory and Ownership

### 5.1. Relationships Are Not Necessarily One-to-One

One identity may serve multiple use cases, and one use case may involve multiple identities across different steps. However, sharing identities makes privilege boundaries and accountability harder to separate.

Example:

```text
Service restart use case
    → individually authenticated on-call engineer
    → broker executes via constrained operational identity
    → approved service instance

Business workload execution use case
    → workload identity
    → database access credential
    → orders database
```

An engineer needing to restart a service is not thereby permitted to read the workload's database credentials. Both use cases relate to the same system, yet have different actors, privileges, and secret handling.

If an account still must serve multiple tasks, inventory must capture each use case alongside the account's actual consolidated privilege set. Do not evaluate each narrow use case in isolation while ignoring that the underlying identity holds broader aggregate privileges.

### 5.2. Responsibilities to Clarify

| Role | Typical Responsibility |
|---|---|
| System/business owner | Confirms whether purpose remains necessary and impact is acceptable |
| Technical owner | Identifies resources, minimum actions, dependencies, and verification methods |
| Service identity owner | Confirms consumers and whether the identity may be used for that purpose |
| Credential management unit | Confirms appropriate issuance, rotation, and revocation methods |
| PAM operations unit | Enforces controls and supplies evidence within authority |
| Per-request approver/mechanism | Evaluates specific usage instances per current policy |

The account creator does not automatically become a valid owner. An owner listed in inventory also does not implicitly hold authority to bypass approvals, read secrets, or alter policies.

For accountable groups, maintain contacts and handover mechanisms when members or operations teams change. A use case should not keep being treated as reviewed simply because the owner field still contains an inactive group name.

## 6. From Permitted Purpose to Enforceable Conditions

Conditions can be divided into three groups:

| Group | Example | Control Method |
|---|---|---|
| Directly technically checkable | Identity, resource, action, duration, channel | Check at backend, broker, and target system |
| Requiring business-source lookup | Does the ticket match the right system, status, and work window? | Query authoritative source and apply verification rules |
| Requiring accountability judgment | Is the work reasonable and impact appropriate to the situation? | Authorized owner or approver evaluates and records rationale |

Human intent cannot be fully proven by a free-text justification string. A user typing "handling incident" is not enough. The system must constrain what they can execute and retain evidence to evaluate usage.

### 6.1. Subject Conditions

An eligible group is one input, not the entire decision. Confirm the human or workload identity, active status, environment, and authentication conditions per policy.

A human should not use a workload identity to bypass human approvals. For vendors, identify specific individuals or managed identities, support scope, and expiration; do not use a generic vendor name to grant access to all vendor staff.

### 6.2. Action and Resource Conditions

Use cases should identify targets by appropriate identifiers and management domains. "All resources in system scope" is usually broader than what a specific task needs.

If only service restart is permitted, the broker should not simultaneously allow passing arbitrary commands, choosing executables, or modifying configs executed by privileged processes. Those capabilities can push actual operations beyond the use case even if the API is still named `restart`.

Systems supporting only roles broader than needed must be assessed honestly. Do not claim JEA is enforced merely because inventory lists a narrow action list. Intermediary mechanisms, identity splitting, or formal exceptions per organizational policy may be required.

### 6.3. Time and Credential Conditions

Use cases define boundaries; individual grants must have start times, expirations, and actual revocation handling. Do not treat a use case valid for one month as permitting an active admin session for the entire month.

If design prohibits secret export, corresponding enforcement is required. Giving vault read permission for secret values and telling users "only use via broker" does not enforce that constraint.

For continuously running workloads, automated issuance or renewal policies may apply while conditions remain valid. Clearly document intervals, consumers, limits, and stop conditions; do not blindly force manual click-approvals for every single run of every workload.

## 7. Example: Production Service Instance Restart Use Case

Suppose the orders team allows on-call engineers to check status and restart `svc-72e8` or `svc-91a4` to resolve an incident. Work goes through a broker, without granting shell access or exporting credentials.

The specification below is **illustrative YAML**, not a production-loadable config:

```yaml
use_case_id: UC-ORDERS-PROD-RESTART
version: 3
state: approved
purpose: Recover stalled order-worker instance during incident
valid_from: '2026-11-01T00:00:00+07:00'
valid_until: '2026-12-31T00:00:00+07:00'
owner_ref: team-orders-service
technical_owner_ref: team-orders-operations
eligible_subjects:
  type: human
  group_ref:
    authority: identity-acme
    id: group-orders-oncall
execution_identity_ref: pam-broker-orders-operations
system_scope_ref:
  system_id: sys-orders-prod
  scope_version: 4
resources:
  authority: service-inventory-acme
  ids:
    - svc-72e8
    - svc-91a4
allowed_actions:
  - service.status
  - service.restart
requirements:
  work_reference_type: incident
  work_reference_must_match_system: true
  per_request_approval_policy_ref: orders-production-operations
  execution_channel: pam_broker
  credential_export_allowed: false
  arbitrary_shell_allowed: false
  maximum_grant_minutes: 20
  grant_must_end_before_use_case_expiry: true
  activity_evidence_required: true
review_due_at: '2026-12-01T17:00:00+07:00'
```

In this example, the use case frames a class of work. Each request must still select the exact instance requiring action and satisfy per-request approval policies. Eligible subjects do not automatically receive access to both instances when only one is needed.

`review_due_at` is the milestone for re-review, whereas `valid_until` is the validity deadline in the illustrative model. Behavior when review is overdue must be defined by policy; do not assume the two fields mean the same thing.

With designs requiring grants not to exceed use case expiry, you can compute:

```text
expires_at = min(
    activated_at + 20 minutes,
    end time of approved work window,
    use case valid_until
)
```

Activate only while relevant windows remain valid. If no permitted timeframe remains, deny new issuance. Clock skew or state propagation delays across components must be accounted for in enforcement and revocation design.

### 7.1. In-Scope vs. Out-of-Scope Activities

| Scenario | Outcome Under Example Use Case |
|---|---|
| Eligible engineer views status of exact instance in valid request | May proceed through checks, approval, and grant flow |
| Restarts exact instance via broker once all conditions are met | Permitted within grant boundaries |
| Restarts another service on the same host | Outside resource set |
| Reboots server hosting the instance | Outside action set and carries broader blast radius |
| Edits service config files or binaries | Requires separate appropriate use case or change request |
| Retrieves database password to self-diagnose | Outside permitted purpose and credential handling method |
| Uses workload runtime account to open personal console | Cannot be inferred from restart use case |
| Extracts production data for development testing | Different task requiring corresponding process and controls |

An action falling outside a use case is not necessarily forbidden by the organization forever. It requires its own proper basis and workflow, rather than piggybacking on the current use case to skip evaluation.

## 8. Checking Use Cases at Request Intake

The pseudocode below only illustrates assessing request fit. It neither grants access nor replaces checks at execution time:

```text
function assess_use_case_fit(request, trusted_context):
    use_case = load_current_use_case(request.use_case_id)

    require use_case.state == APPROVED
    require use_case.is_valid_at(trusted_context.now)
    require request.use_case_version == use_case.version
    require subject_matches_eligible_type(request.subject, use_case)
    require subject_is_currently_eligible(request.subject, use_case)
    require request.actions is not empty
    require request.resources is not empty
    require request.actions is subset of use_case.allowed_actions
    require request.resources is subset of use_case.allowed_resources
    require request.execution_channel == use_case.required_channel
    require request.duration <= use_case.maximum_grant_duration

    work = read_authoritative_work_reference(request.work_reference)
    require work.matches_system(use_case.system_scope)
    require work.is_eligible_for_this_operation
    require required_controls_can_be_enforced(use_case)

    return ELIGIBLE_FOR_REQUIRED_APPROVAL_AND_GRANT_CHECKS
```

The backend resolves identity, time, and work references from authoritative sources rather than trusting client-supplied flags. Receiving a fit result is only one step in the flow. Approval decisions, resource states, and other conditions must still be checked before granting.

At execution time, continue binding actions and targets to the issued grant. If purpose is accurately recorded yet the broker sends commands to another resource, the control objective remains unmet.

Cases with undetermined version, resource, or work reference must enter explicit policy-defined states. Do not fall back to missing defaults such as "all resources," "unlimited time," or "any purpose."

## 9. Changes, Exceptions, and Lifecycles

### 9.1. Version Management

An illustrative lifecycle can be used:

```text
DRAFT → UNDER_REVIEW → APPROVED
                         ├→ SUSPENDED
                         ├→ SUPERSEDED
                         └→ RETIRED
```

Each approved version must retain its content and corresponding decisions. When adding resources, actions, subject types, or credential export methods, re-assess impact. Do not edit content in place so old approvals look like they approved new content.

Fixing a typo may be handled differently from expanding privileges if workflows distinguish them. Even so, history must show which exact content applied to each usage.

### 9.2. Expanding Work Mid-Incident

After restarting, an engineer may discover a configuration fix is needed. This is a new need compared to the original use case. Use an existing configuration-change use case or submit a supplemental request under proper authority; do not self-elevate the restart grant.

If an exception is needed, require appropriate scope, rationale, accountability, deadline, and evidence. A time-bound exception should not silently become a permanent allowed use case simply because it was used once.

### 9.3. Emergency Access

Emergency use cases must define trigger conditions, responder subjects, minimum executable scope, duration, and review. If the organization permits a break-glass flow without pre-approval, accurately record it as a separately governed exception flow.

Post-event review is useful for evaluating purpose and impact, but does not turn a retroactive approval into proof that pre-access approval conditions were satisfied.

### 9.4. Suspending or Retiring a Use Case

Stopping new grants does not automatically terminate active grants, sessions, or existing credentials. Define reviews and revocation of active entitlements, alongside handling dependent workloads to avoid unexpected disruption.

If a use case is halted due to suspected abuse, response workflows must decide on blocking further grants, revoking grants, handling credentials, and preserving evidence. If replaced normally, verify the new version preserves required controls and consumers migrated cleanly.

Owner changes also require handing over business need, credential accountability, and decision rights. Editing an owner field alone does not confirm old privileges remain appropriate.

## 10. Reviewing Use Cases Against Actual Activity

Periodic or event-driven reviews should ask:

- Is the work still needed, or have systems and workflows changed?
- Are subjects, executing identities, and consumers still accurate?
- Can actions and resources be narrowed further?
- Were any uses outside confirmed conditions?
- Are there direct credential usage paths bypassing permitted channels?
- Is evidence sufficient to link activity to specific humans/workloads and tasks?
- Are owners, controls, and revocation mechanisms still working?

Seeing no usage over a short window is insufficient to retire a use case. Recovery tasks, quarterly jobs, or rare support duties may still be necessary. Match purpose and history to the work's cadence.

Conversely, seeing many successful uses does not prove all usage aligned with purpose. Technical success can occur through uncontrolled broad privileges. Evaluate actions, targets, context, and conditions.

### Classifying Evaluation Results

| Outcome | Interpretation |
|---|---|
| Compliant per observed evidence | Recorded actions, targets, and conditions match the applicable use case |
| Verified violation | Evidence exists of activity violating a mandatory constraint |
| Insufficient evidence | Missing version, session links, logs, or condition details |
| New out-of-scope requirement | Needs evaluation of another use case or managed change |

Do not merge insufficient-evidence items into compliant ones. A shared account logging only a username on the target system may be insufficient to identify the human actor or task that used the privilege.

## 11. Governance Evidence and Metrics

### 11.1. Evidence Chain to Link

| Object | Information to Retain |
|---|---|
| Use case | ID, version, content, state, owner, and approval decision |
| Specific request | Subject, purpose, work reference, proposed resources, and actions |
| Evaluation and approval | Check outcomes, data sources, decision-maker/mechanism, and timestamp |
| Grant | Executing identity, actual privileges, duration, and applicable use case reference |
| Activity | Subject, session, target, action, allow/deny outcome, and execution result |
| Revocation or closure | Handled privileges/sessions, result verification, and remaining items |

An authorization decision and an operation result are two separate events. An authorized restart command that fails should not be recorded as a successful service recovery.

Never put passwords, tokens, or private keys into use case records or evaluation logs. Purpose descriptions may contain incident details or personal data, so content and read access must also be scoped appropriately.

### 11.2. Metrics with Clear Denominators

```text
Confirmed purpose coverage =
    privileged identities in scope with at least one
    valid allowed use case and confirmed ownership
    / total privileged identities in scope
```

For example, given five privileged identities and four meeting those criteria, coverage is `4/5`. This metric does not yet prove all privileges on those four identities are necessary. Further check privileges exceeding need or activities unbound to any use case.

Supplemental metrics can include overdue use case reviews, verified out-of-scope uses, activities lacking sufficient evidence, and percentage of grants linked to exact versions.

If ten activities are evaluated—eight compliant, one verified violation, and one insufficient data—keep all three groups visible. Do not report 100% compliance by dropping data-missing activities from the denominator without explanation.

A high use case linkage rate likewise does not prove controls are effective. Distinguish "labeled with purpose" from "conditions enforced and verified."

## 12. Design Exercise and Acceptance Testing

### Scenario

Account `svc-orders-ops` currently holds broad administrative privileges, used to restart services, deploy new releases, and support a backup job. Inventory lists allowed use case simply as "orders operations." Engineers routinely receive passwords directly, while workloads also use the same credential.

### Practice Requirements

1. Split tasks into use cases with specific purpose, subjects, resources, and actions.
2. Identify which tasks are human-executed, which are workloads, and whether identities should be split.
3. Record ownership for business need, identities, credentials, and operations.
4. Distinguish technically enforceable conditions from parts requiring authorized human judgment.
5. Design appropriate access granting for restarts without implicitly allowing credential reads or config edits.
6. List evidence and handling steps if account usage is discovered exporting data outside its purpose.

### Reference Approach

Separate restart, deployment, and backup into distinct use cases. Evaluate minimum identities per task instead of keeping one broad account for all needs. Humans use individual authentication and controlled execution channels; workloads have identities and credential delivery mechanisms matching their lifecycles.

If immediate splitting is not feasible, explicitly record aggregate effective privileges, sharing extent, dependencies, and unmet controls. A new use case description does not automatically narrow the existing account. Privilege changes, credential migration, or rotation must go through dedicated implementation tasks with impact checks.

### Acceptance Matrix on Practice Data or Environment

| Test Case | Expected Outcome |
|---|---|
| Request matches use case but lacks mandatory approval | No privilege granted |
| Exact subject, action, target, timing, and all required conditions | Bounded grant issued, executed, and evidence linked |
| Subject enters template-matching reason but is ineligible | Blocked by identity and policy checks |
| Resource sits in same system scope but outside use case set | Not automatically permitted |
| Right resource, but config edit requested under restart use case | Routed to proper evaluation; grant not automatically expanded |
| Engineer attempts to use workload identity for personal console | Not treated as valid workload usage |
| Use case expired, suspended, or version mismatched | Block new issuance per policy and assess active privileges |
| Description forbids secret export yet vault issues raw value | Gap detected between description and actual controls |
| Owner inactive or unhanded over | Flagged for action; ownership not assumed confirmed |
| Logs lack human–session link on shared account | Assessed as insufficient evidence for subject attribution |
| Grant expired yet session can still execute commands | Revocation control gap detected; do not rely solely on UI state |
| Emergency request outside current flow | Apply authorized emergency or exception flow; preserve proper evidence type |

A useful allowed use case must identify valid work and reconcile against actual privileges. Its value lies in consistency across confirmed purpose, ownership, enforcement conditions, and evidence of what actually happened.
