# Putting Approval Controls on Automation That Can Modify Systems

Incident response automation can cut operational time and avoid manual mistakes, yet many of its actions create direct side effects: restarting workloads, shifting traffic routing, disabling feature flags, scaling capacity, pausing queues, editing configurations, revoking credentials, or running data recovery. A bug-free workflow can still cause an outage if it targets the wrong environment, applies an overly broad scope, relies on stale data, or executes beyond authority. Approval must therefore be built directly into automation design, bound to risk and the exact operation details.

This lesson belongs to the **Tools and Automation** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. It guides designing approval controls for system-modifying automation. Topics include risk classification; approval matrices; policy-as-code; verifying approver identity and authority; separation of duties; scoped and time-bounded approvals; previews/diffs; binding approvals to payloads; pre-execution revalidation; idempotency/replay protection; execution guardrails; break-glass; auditing; failure handling; testing; and metrics.

> **Principle:** Approval is deliberate consent for a specific action, target, scope, timeframe, and content version. Opening a ticket, clicking a generic button, or being present in a channel does not constitute approval. If the action changes after approval, or if system state, permissions, or environmental conditions shift, everything must be revalidated before execution.

Risk tiers, roles, thresholds, and configurations in this lesson are training examples. Apply your organization's policies, change management, security, privacy, data recovery, and risk-acceptance authorities. Never invent production thresholds or infer authority from generic job titles.

## 1. Why Does Automation Need Approval Controls?

Automation acts faster than humans, yet speed also spreads mistakes faster. A mapping bug can restart the wrong service; a bad rule can disable a feature for every tenant; a retry can cause duplicate transactions; a bot with admin permissions can mutate resources outside incident scope.

Approval controls ensure that:

- The action matches the right target and incident;
- Requester and approver hold valid authority;
- Target, environment, tenant, region, and resource counts stay bounded;
- Approvers preview impact and exact execution content;
- Payloads cannot be altered after approval;
- High-risk operations require multiple confirmations;
- Decisions, evidence, actors, and results are recorded;
- Stop conditions, expiries, rollbacks, or compensation paths exist.

Approval does not replace testing, authorization, change control, or runtime guardrails. It is one layer in defense-in-depth.

## 2. Identifying Which Automations Have Side Effects

Classify by actual operations, not workflow names. A workflow named "health check" might contain a restart step; an "incident helper" might message customers or edit production config.

| Action category | Examples | Side effects |
|---|---|---|
| **Read-only** | Read metrics, fetch deployment history, aggregate logs | No system state changes |
| **Draft-only** | Draft status updates or runbook suggestions | Creates unpublished content |
| **Bounded reversible** | Restart a drained instance, toggle a feature flag for a cohort | Scoped and reversible changes |
| **Operational change** | Scale workloads, shift traffic, pause/resume consumers | Can affect availability/capacity |
| **Destructive/data change** | Purge queues, restore databases, replay events, edit ledgers | Can lose or alter data |
| **Security/access change** | Revoke credentials, edit policies, isolate tenants | Can affect access or evidence |
| **External communication** | Notify customers/regulators/partners | Impact outside internal systems; may be irrevocable |

Multi-step workflows must be classified by their highest-risk step and the combined side effects. Never label an entire workflow read-only merely because step one only reads data.

## 3. Risk Tier Classification

Use four tiers as an initial framework:

| Tier | Characteristics | Typical controls |
|---|---|---|
| **R0 — Read-only** | No mutations, no external sends | Read authorization, audit per policy |
| **R1 — Low/bounded** | Small impact, reversible, narrow scope, low blast radius | Policy auto-approval or single delegated approver |
| **R2 — Significant** | Production changes capable of affecting a service/region/tenant group | Human approval, preview, change reference, validation |
| **R3 — High/critical** | Destructive, data/security-sensitive, cross-region, broad access, or hard to reverse | Dual control/multiple approvals, explicit scope, specialist authority, strong auditing |

This is an illustrative model. Organizations may use risk scores or additional tiers. Risk assessment should factor impact, likelihood, reversibility, scope, sensitivity, uncertainty, and detection/recovery capability.

### 3.1. Factors That Increase Risk

- Production or environments with live data;
- Multiple affected tenants/regions/services;
- Destructive or hard-to-reverse operations;
- Changes to databases, identity, security policies, or payment states;
- Customer/regulatory communication impact;
- Lack of observability or rollback paths;
- Uncertain target/scope information;
- Concurrent execution or multi-resource changes;
- Potential for duplicate side effects on retry.

### 3.2. Do Not Rely Solely on Incident Severity

A SEV1 incident does not require identical approval for every action; a read-only query stays read-only. Conversely, a destructive action during a SEV3 incident still requires strict controls. Incident severity and automation action risk are distinct attributes.

## 4. Building an Approval Matrix by Action and Scope

An approval matrix specifies who may request, who approves, who executes, and when multiple approvers are required.

| Action | Scope | Sample approval | Additional controls |
|---|---|---|---|
| Create draft incident update | Internal draft | Communications role or policy auto | Do not publish |
| Restart a drained replica | Single instance | On-call/service operator | Health check, max one-at-a-time |
| Disable feature flag | Single cohort | Service owner/IC per policy | Flag scope, expiry, verify |
| Shift traffic | Single region/cohort | IC + service/platform approver | Capacity, canary, stop threshold |
| Pause queue consumer | Specific queue | Operations lead | Backlog/age monitoring |
| Purge/replay queue | Data domain | Data owner + designated approver | Snapshot, dedup, dry-run |
| Restore database | Production dataset | Recovery authority + dual control | Recovery point, RPO/RTO, validation |
| Revoke credential | Identity/security scope | Security authority or emergency policy | Preserve evidence, replacement path |
| Customer/regulatory notice | External audience | Authorized comms/legal/business role | Content/version/audience approval |

Real matrices must detail roles, scopes, backup approvers, escalation paths, time windows, and policy versions. Never hard-code personal names when on-call rotations shift.

## 5. Approval Does Not Equal Authorization

Two separate questions must be answered:

- **Authorization:** Does this identity have permission to call the API or modify this resource?
- **Approval:** Has this specific action been permitted by an authorized decision-maker?

A service account holding permissions does not mean every mutation is approved. A manager clicking approve does not mean the executor holds resource permissions. Verify both before running.

Authorization should be enforced at the API/resource boundary. Never use the approval service to grant broad permissions or bypass IAM.

## 6. Verifying Approver Identity and Authority

### 6.1. Identity Verification

Approvals must bind to an identity authenticated via a trusted organizational identity system. Log actor ID, role/entitlement, authentication context, and timestamp. Never accept display names, free-form comments, or chat messages as sole proof.

### 6.2. Resource-Scoped Authority Checks

Approvers need authority matching:

- Service/environment;
- Tenant/region/data domain;
- Action type;
- Risk tier;
- Change window;
- Security/privacy/business scope.

Someone authorized to approve restarting Service A does not automatically hold authority to approve restoring Database B or issuing regulatory notices.

### 6.3. Delegation and Backup Approvers

Where delegation is permitted, log delegator, scope, expiry, and policy. Never use shared accounts. When a primary approver is unavailable, route to a defined backup role; never downgrade controls just to avoid waiting.

## 7. Separation of Duties

For significant-risk actions, separate requester, approver, and executor wherever possible.

| Role | Responsibility |
|---|---|
| **Requester** | States objective, scope, evidence, and rationale |
| **Reviewer/approver** | Evaluates risk, authority, preview, and preconditions |
| **Executor** | Runs the exact approved payload |
| **Verifier** | Inspects outcome and side effects |
| **Risk owner** | Monitors residual risk and accepts within authority |

One person may hold multiple roles for low-risk actions per policy. For destructive or security-sensitive actions, enforce stricter independence. Never let automation self-create, self-approve, and self-execute a mutation merely because the workflow technically allows it.

## 8. Approvals Must Bind to Concrete Actions

An approval record must specify:

- Request ID and incident/change reference;
- Action type and operation;
- Target resource IDs;
- Environment, region, tenant, and scope;
- Payload/parameters or immutable digest;
- Expected effect and blast radius;
- Risk tier;
- Preconditions and stop conditions;
- Rollback/compensation plan;
- Requested execution window;
- Requester, approver, executor roles;
- Policy version and approval expiry.

A bare "Approved" without context is insufficient. Approvers must know exactly what action is approved, where, within what scope, and until when.

## 9. Previews, Dry-Runs, and Impact Analysis

Before approval, automation should render a clear preview:

- Current and target resources;
- Expected before/after states;
- Fields/configs being changed;
- Resource/tenant/region counts;
- Dependencies and downstream effects;
- Planned commands/API operations;
- Data side effects;
- Guardrails and stop conditions;
- Rollback/compensation;
- Warnings, unknowns, and missing telemetry.

Dry-runs are useful only if they faithfully model execution semantics. If a dry-run API omits provider side effects, state that limitation. Approvers must never infer "no diff" means zero impact.

### 9.1. Diffs Require Context

For config updates, show before/after diffs. For traffic shifts, show current/target percentages and capacity. For queue replays, show counts, time ranges, dedup strategies, and target consumers. For access changes, show principals, permissions, and durations.

## 10. Binding Approvals to the Approved Payload

This prevents modifications between approval and execution (time-of-check/time-of-use).

1. Create request and normalize payload;
2. Generate immutable preview/version or cryptographic digest;
3. Approver reviews that exact preview;
4. Persist approval with request ID, payload digest, target, and policy version;
5. Before executing, recompute digest and verify target/state;
6. If payload, scope, target, or policy changes, invalidate approval and require re-review.

Never permit editing a key parameter post-approval and reusing the old approval. Non-semantic formatting may be canonicalized, yet action semantics must stay identical.

## 11. Approval Lifecycle

Reference state machine:

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Validating
    Validating --> Rejected: Policy or precheck fails
    Validating --> PendingApproval: Valid request
    PendingApproval --> Approved: Authorized approver accepts
    PendingApproval --> Rejected: Approver rejects
    PendingApproval --> Expired: Deadline passes
    Approved --> Revalidating: Execution requested
    Revalidating --> Executing: Payload and state still match
    Revalidating --> PendingApproval: Material change
    Revalidating --> Cancelled: Preconditions fail
    Executing --> Succeeded
    Executing --> Failed
    Executing --> PartiallySucceeded
    Approved --> Cancelled: Request withdrawn
    Succeeded --> [*]
    Failed --> [*]
    PartiallySucceeded --> [*]
    Rejected --> [*]
    Expired --> [*]
```

State must be durably persisted, with transitions recording actor, timestamp, and reason. Never infer `Approved` from lack of response or an expiring timer.

## 12. Scoped and Time-Bounded Approvals

Approvals must be constrained by:

- A specific incident/request;
- One or a defined set of target IDs;
- Environment/region/tenant;
- Maximum resource count or percentage;
- Action and parameters;
- Execution window;
- Single run or bounded count;
- Policy version;
- Invalidation conditions.

For example, approving a 5% canary does not authorize expanding to 100%. Scaling up a rollout requires running the corresponding decision gate and approval per policy.

### 12.1. Expiry

Once an approval expires, do not execute. The requester can submit a new request or seek renewal per policy, revalidating target, risk, policy, and current system state. Never auto-extend indefinitely.

### 12.2. Invalidation

An approval becomes invalid if: payload/target changes; incident state shifts materially; risk tier rises; approver loses authority; policy is revoked; preconditions fail; or the execution window closes.

## 13. Policy-as-Code

Policy-as-code ensures consistent enforcement of action classifications, authority, required approvals, and runtime constraints.

A policy can govern:

- Whether an action can run automatically;
- Risk tier based on environment, scope, and reversibility;
- Which roles may approve;
- Whether dual control is needed;
- Required previews/evidence;
- Expiry and execution windows;
- Guardrails/limits;
- Break-glass eligibility;
- Audit and notification rules.

Policies need owners, versions, reviews, tests, and change control. Never let individual automations define ad-hoc approval rules outside shared governance.

### 13.1. Example Policy YAML

```yaml
policy_id: incident-automation-approval-v1
version: 1
owner: reliability-governance

defaults:
  mutation_requires_authorization: true
  approval_binding: payload_digest
  approval_expiry_minutes: 30
  revalidate_before_execute: true
  audit_all_transitions: true

rules:
  - match:
      action: read_metrics
      environment: any
    risk: R0
    approval: none
    execution: allowed

  - match:
      action: restart_replica
      environment: production
      max_targets: 1
    risk: R1
    approval:
      mode: delegated_policy
      role: service-operator
    guardrails:
      require_drained_target: true
      max_concurrency: 1
      health_check_after: true

  - match:
      action: shift_traffic
      environment: production
    risk: R2
    approval:
      mode: human
      roles:
        - incident-commander
        - service-owner
      min_approvals: 1
    guardrails:
      max_scope: approved_cohort
      revalidate_capacity: true
      stop_on_guardrail_breach: true

  - match:
      action: restore_database
      environment: production
    risk: R3
    approval:
      mode: dual_control
      roles:
        - data-recovery-authority
        - incident-commander
      min_approvals: 2
    guardrails:
      require_verified_recovery_point: true
      require_restore_plan: true
      require_data_validation: true

controls:
  deny_if_no_matching_rule: true
  deny_if_approver_is_requester_for_R3: true
  invalidate_on_payload_change: true
```

This is an illustrative configuration, not a production policy. Real schemas must validate roles, scopes, action names, expiries, precedence, and failure behaviors.

## 14. Executing Within Guardrails

Approval alone does not guarantee safe execution. Immediately before and during execution, enforce:

- Revalidate incident/request state;
- Verify resource ownership and current version;
- Verify executor authorization;
- Verify payload digest;
- Bound concurrency, rate, and batch size;
- Use canary/cohort stages if possible;
- Verify quotas/capacity;
- Stop if telemetry goes stale or guardrails fail;
- Record progress and partial successes;
- Halt subsequent steps when state is uncertain.

Guardrails should be enforced by the execution service/API—not merely shown as advice in the approval UI.

## 15. Idempotency, Duplicate Requests, and Replay Protection

Approvals may be submitted twice or webhooks resent. Every request/action requires an idempotency key and unique execution record.

- Duplicate approval events never trigger extra executions;
- Retries after timeouts query execution state first;
- One approval cannot be reused for another action;
- Already-succeeded requests never re-run without an explicit re-execution policy;
- Stale replay events are blocked by event ID/sequence/version;
- Partial successes record which targets changed and which remain.

Idempotency does not mean every action is safe to retry. Non-idempotent operations need reconciliation or compensation.

## 16. Concurrency and Race Conditions

Two requests can be approved simultaneously on the same resource. Prior to execution, acquire a lock/lease or check resource version via compare-and-set. If state changed since preview, stop and regenerate the preview.

Examples: two automations scale capacity down simultaneously; another workflow shifts traffic; a human manually disables a flag; or the incident transitions to `resolved`. An old approval must never mutate a new, unreviewed state.

## 17. Break-Glass and Emergency Approvals

During critical incidents, waiting for standard approvals can worsen impact. Break-glass is a pre-designed exception path—not the removal of all controls.

Define:

- Eligible actions;
- Triggers and authorized activators;
- Dedicated identity and minimal scope;
- Privilege duration;
- Dual control where feasible;
- Notifications to IC/security/change authority;
- Complete auditing before/during/after the action;
- Mandatory post-incident review;
- Access revocation conditions.

Never use break-glass to bypass security controls, hide actions, or legitimize out-of-scope mutations. If a second approver cannot join immediately, policy must specify exceptions, conditions, and post-action review.

## 18. Can Auto-Approval Be Used?

Policy-based auto-approval can be used for low-risk, bounded, reversible actions with clear preconditions and guardrails—for example, restarting a single drained replica within concurrency limits.

Auto-approval requires:

- Action allowlist;
- Bounded targets/scopes;
- Maximum risk tier;
- Approved policy version;
- Dedicated executor identity;
- Revalidation and runtime guardrails;
- Rate/concurrency limits;
- Auditing and notifications;
- Automation kill switch;
- Testing and periodic reviews.

Never auto-approve merely because an action repeats often. High frequency does not prove low risk. Whenever environment, scope, data classification, or uncertainty changes, rules must re-evaluate.

## 19. Audit Trails and Evidence

Record at a minimum:

- Request ID, incident/change ID;
- Action type, target, scope;
- Payload digest and preview reference;
- Risk tier and policy version;
- Requester, approver, executor, verifier;
- Approval/rejection rationale;
- Authentication/authority context;
- Timestamps, expiry, and execution window;
- Precondition/revalidation outcomes;
- Execution events, API response references;
- Partial/success/failure outcomes;
- Rollback/compensation actions;
- Notifications and post-action reviews.

Audits should be append-only or tamper-protected. Avoid storing secrets and personal data; keep secure references to evidence instead of copying sensitive payloads.

## 20. Failure Handling

| Failure | Risk | Action |
|---|---|---|
| Approval service unavailable | Cannot determine approval status | Fail closed for mutations needing approval; use emergency policy if eligible |
| Identity provider unavailable | Cannot verify actor | Never accept unverified approvals |
| Policy engine error | Cannot classify/authorize | Deny or pause mutations |
| Payload changed post-approval | Approval no longer matches | Invalidate and require re-approval |
| Approval expired | Execution outside permitted window | Expire, revalidate, and re-request |
| Duplicate webhook | Repeated execution | Idempotency key and execution registry |
| Resource state changed | Stale preview | Revalidate, regenerate diff |
| Approver loses authority | Decision invalid | Check entitlements at execution time |
| Partial execution | Subset of targets mutated | Stop remaining targets, reconcile, and decide next step |
| Audit sink error | Missing evidence | Durable buffer; restrict sensitive actions per policy |
| Executor lacks permission | Mutation rejected | Never borrow someone else's token; route to IAM owner |

Do not blindly retry every error. Transient failures may retry within budget; authority, policy, payload mismatch, or precondition failures must halt and resolve root causes.

## 21. Runbook for Handling an Approval Request

1. Confirm incident/change reference and requester identity.
2. Identify action, target, environment, and scope.
3. Check risk classification and policy version.
4. Verify preconditions, dependencies, and current state.
5. Generate preview/diff with expected impact and rollback path.
6. Determine approver role and separation-of-duties requirements.
7. Send approval request bound to payload digest and expiry.
8. Record decision, actor, reason, and timestamp.
9. Before execution, revalidate authority, payload, target, state, and window.
10. Execute using least-privilege identity.
11. Monitor guardrails and stop conditions.
12. Verify technical/business/data outcomes.
13. Write audit log, notify owners, and create follow-ups if needed.
14. Revoke temporary permissions and close request per state machine.

### 21.1. Stop Conditions

Stop prior to execution if: target is ambiguous; preview is missing; payload digest mismatches; approver lacks authority; request is expired; risk tier increased; telemetry is stale; resource state changed; or rollback/compensation path is unready per policy.

## 22. Approval Request Template

```markdown
# Approval Request — INC-2026-042

- Request ID:
- Incident / change reference:
- Action:
- Risk tier:
- Environment / region / tenant:
- Target resource IDs:
- Requested execution window:
- Requester / team:

## Purpose and expected outcome
- Objective:
- Current state:
- Expected state:
- Customer/service impact:

## Preview
- Exact operations:
- Parameters/diff:
- Payload digest:
- Resource count / blast radius:
- Dependencies:
- Unknowns/warnings:

## Safety
- Preconditions:
- Stop conditions:
- Guardrails:
- Rollback/compensation:
- Validation plan:

## Approval
- Required role(s):
- Required approval count:
- Separation-of-duties check:
- Expiry:
- Policy version:

## Decision
- Approved / Rejected / Expired:
- Approver identity:
- Decision time:
- Rationale:
```

## 23. Execution Record Template

Illustrative JSON:

```json
{
  "request_id": "APR-2026-0042",
  "incident_id": "INC-2026-042",
  "action": "shift_traffic",
  "risk_tier": "R2",
  "environment": "production",
  "scope": {
    "service": "checkout-api",
    "region": "ap-southeast",
    "cohort": "canary"
  },
  "payload_digest": "sha256:example-digest",
  "policy_version": "incident-automation-approval-v1",
  "approval": {
    "state": "APPROVED",
    "approver_role": "incident-commander",
    "approver_id": "user-reference",
    "approved_at": "2026-12-01T10:30:00Z",
    "expires_at": "2026-12-01T11:00:00Z"
  },
  "execution": {
    "state": "PENDING_REVALIDATION",
    "idempotency_key": "INC-2026-042:APR-2026-0042",
    "max_scope": "approved-canary-cohort"
  }
}
```

Real payloads need schema validation, trusted identity references, digests computed over canonical payloads, and zero secrets. The example neither grants authority nor proves a real approval.

## 24. Testing Approval Controls

### 24.1. Policy Tests

- Read-only actions do not trigger unnecessary mutation approvals;
- Production mutations select the right risk tier;
- Destructive actions enforce appropriate authority/dual control;
- Requesters cannot self-approve when banned by policy;
- Scopes wider than policy are denied;
- Expired approvals or revoked policies never execute;
- Break-glass activates only with valid triggers/roles.

### 24.2. Integration Tests

- Previews match executed payloads;
- Modifying payloads post-approval invalidates approval;
- Authority is rechecked prior to execution;
- Duplicate approval events never create duplicate actions;
- State changes between approval and execution pause the request;
- Partial executions are reconciled;
- Audits capture actor, policy, digest, and outcome;
- Executors hold only necessary permissions.

### 24.3. Failure Injection

Test approval API timeouts, identity provider outages, stale resource versions, policy updates between steps, event replays, lock contention, revoked approver entitlements, unavailable audit sinks, and execution timeouts after partial success.

## 25. Approval Governance Evaluation Metrics

| Metric | Meaning | Interpretation |
|---|---|---|
| **Approval coverage** | Percentage of mutations passing through policy controls | Exclude read-only queries not needing approval |
| **Unauthorized mutation attempts** | Actions blocked due to missing permissions/approvals | Analyze policy gaps and misuse |
| **Approval latency** | Time from request to decision | Segment by risk tier; avoid rushing reviews |
| **Stale approval rejections** | Approvals invalidated by payload/state/policy shifts | Verify preview/revalidation |
| **Separation-of-duties compliance** | Percentage of requests respecting role separation | By action class |
| **Break-glass usage/review** | Frequency and post-review quality | Spot abuse patterns or gaps |
| **Duplicate execution rate** | Repeated actions from retries/replays | Verify idempotency |
| **Policy denial rate** | Requests denied by policy | Separate valid denials from misconfigured policies |
| **Audit completeness** | Percentage of executions with full evidence | Supports investigations |
| **Post-action validation coverage** | Percentage of mutations with outcome verification | Do not substitute API success |

Never optimize approval latency by skipping necessary reviews. The goal is managing risk accurately while allowing legitimate actions to proceed on time.

## 26. Eight Practice Scenarios

### Scenario A — Payload Modified After Approval

**Observation:** Approver signs off on a 5% traffic shift; workflow later bumps the target to 50%.

**Handling:** Digest mismatch invalidates approval; generate a new preview, recompute risk, and request approval for the actual scope.

### Scenario B — Requester Self-Approves

**Observation:** The requester also holds an approver role and clicks approve on a production database restore.

**Handling:** Enforce separation of duties/dual control; reject the invalid decision and route to an independent recovery authority.

### Scenario C — Approval Expires While Queued

**Observation:** Request was approved, yet the execution worker runs after expiry.

**Handling:** Do not execute; revalidate state and create a new request/approval per policy.

### Scenario D — Identity Provider Unavailable

**Observation:** Bot cannot verify the approver's identity.

**Handling:** Fail closed for routine mutations; use defined break-glass only if triggers and authority qualify.

### Scenario E — Two Automations Modify the Same Resource

**Observation:** One workflow scales down while another shifts traffic into the same pool.

**Handling:** Resource locks/version checks, revalidate capacity and state; halt stale requests.

### Scenario F — Low-Risk Restart Elevated to R2 by Policy

**Observation:** A replica restart looks routine, yet the instance currently holds undrained state.

**Handling:** Reclassify risk based on runtime state; require draining/preconditions or additional approval.

### Scenario G — Break-Glass Lacks Post-Action Review

**Observation:** Emergency credentials were used without review or revocation.

**Handling:** Trigger post-action review, record evidence, identify residual risk, rotate/revoke access, and close the control gap.

### Scenario H — API Timeout After Partial Execution

**Observation:** A subset of targets changed, yet the executor missed the complete response.

**Handling:** Query execution registry/resource state without blind retries; reconcile target-by-target and decide next steps within approval scope.

## 27. Drills and Postmortems

### 27.1. Six Tabletop Exercises

**Exercise A — Risk-tiered approvals.** The team classifies read-only, reversible, and destructive actions, selecting appropriate approvers/dual control.

**Exercise B — Previews and payload binding.** The team changes a parameter post-approval and verifies why invalidation must trigger.

**Exercise C — Stale approvals.** The team handles expiry, updated policy versions, and changed resource states.

**Exercise D — Break-glass.** The team triggers the emergency path and checks scope, auditing, notifications, and post-action reviews.

**Exercise E — Partial execution.** The team handles timeouts, idempotency, and reconciliation without doubling side effects.

**Exercise F — Separation of duties.** The team assigns requester, approver, executor, and verifier roles for a high-risk action.

### 27.2. Postmortem Questions

- Were automations classified by actual side effects?
- Did risk tiers consider scope, reversibility, sensitivity, and uncertainty?
- Did the approval matrix define clear owners and authorities?
- Did approvers inspect accurate previews, diffs, and payloads?
- Were approvals bound to targets, scopes, digests, and expiries?
- Did revalidation run immediately prior to execution?
- Were requester/approver/executor properly separated?
- Was IAM authorization verified independently?
- Could retries/replays/concurrency cause duplicates?
- Did break-glass enforce triggers, expiries, and post-action reviews?
- Did audit logs capture actors, evidence, policy versions, and outcomes?
- Did runbooks/metrics catch stale approvals and unsafe continuations?

Improvement actions require owners, deadlines, and acceptance criteria: action inventories, risk matrices, approval policies, payload binding, revalidation services, role/authority registries, execution guardrails, audit retention, break-glass reviews, and periodic tabletops. Focus on improving controls and workflow design, not blaming individuals.

## 28. Implementation Checklist

- [ ] Inventory records every automation with side effects.
- [ ] Read-only, draft-only, and mutations are clearly separated.
- [ ] Risk tiers evaluate impact, scope, reversibility, sensitivity, and uncertainty.
- [ ] Approval matrix specifies actions, roles, scopes, authorities, and backup routes.
- [ ] Approval is separated from executor authorization.
- [ ] Approver identities are authenticated and checked for resource authority.
- [ ] Separation of duties applies to appropriate risk actions.
- [ ] Previews/dry-runs show targets, diffs, impacts, and side effects.
- [ ] Approvals bind to request ID, payload digest, target, scope, policy version, and expiry.
- [ ] Payload/target/policy changes invalidate approvals and require re-approval.
- [ ] Approval lifecycle tracks state machine, actor, timestamp, and reason.
- [ ] Execution revalidates identity, authority, state, digest, and preconditions.
- [ ] Concurrency/rate/batch limits and stop conditions are enforced at runtime.
- [ ] Idempotency/replay protection blocks duplicate executions.
- [ ] Partial successes have reconciliation paths.
- [ ] Break-glass enforces triggers, identities, scopes, expiries, auditing, and post-reviews.
- [ ] Auto-approval is limited to allowlisted, bounded, low-risk actions.
- [ ] Audit trails capture evidence without storing unnecessary secrets/PII.
- [ ] Identity/policy/approval failures cannot allow uncontrolled mutations.
- [ ] Policy tests, integration tests, and failure injection are in place.
- [ ] Metrics track approval coverage, stale approvals, duplicate executions, and audit completeness.
- [ ] Findings from incidents/tabletops have owners and verification.

**Remember:** Approval controls for automation must govern the exact action to be run, who holds authority to allow it, its impact scope, and its execution window. Combine risk tiers, previews, separation of duties, payload binding, revalidation, runtime guardrails, and auditing. Whenever the request or system state shifts after approval, halt and obtain a fresh decision; never reuse prior consent for a modified action.
