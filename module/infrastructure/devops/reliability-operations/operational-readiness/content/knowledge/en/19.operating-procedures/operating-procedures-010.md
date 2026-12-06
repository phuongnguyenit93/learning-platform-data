# Moving Repetitive Operations to Controlled Automation

An operational task performed manually many times is often a candidate for automation: health checks, checking replica status, generating reports, draining workers, scaling consumers, or handling familiar alert categories. However, turning a sequence of commands into a script is not enough to build a safe automated workflow. A script can target the wrong environment, duplicate side effects after a timeout, run with overly broad privileges, keep going when data turns invalid, or propagate an outage faster than a human ever could.

**Controlled automation** means turning repetitive operations into machine-executable workflows with pre-defined scope, preconditions, permissions, approvals, resource limits, observability, and stop/recovery mechanisms. The goal is not merely saving time, but making outcomes consistent, verifiable, auditable, and ready for handover to operations teams.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, controlled automation is part of preparing operating procedures and production readiness. The module focuses on ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response; therefore, every automation needs an owner, guardrails, auditing, verification signals, and a fallback path. Operational Readiness Review (ORR) must confirm the team understands what the automation does, what permissions it holds, under what conditions it halts, and how to recover when outcomes diverge from expectations.

## 1. Distinguishing Scripts, Automation, and Orchestration

These terms are often used interchangeably, though their scopes differ.

| Concept | Meaning | Example |
|---|---|---|
| Script | Code executing a sequence of commands or transformations | Script reading pod status and printing results |
| Automation | Workflow autonomously executing an operation or decision within controlled bounds | Automatically draining a node when conditions hold |
| Orchestration | Coordinating multiple steps, systems, dependencies, and states across a workflow | Creating change record, checking health, draining, replacing node, verifying, and closing change |
| Self-service | Allowing users to request a bounded operation via UI/API | Requesting a test environment from a catalog |
| Remediation | Action resolving a detected condition | Automatically restarting a hung worker per policy |

A script can be a building block of automation; automation can be coordinated by orchestration. Self-service describes how users initiate requests—it does not automatically mean actions run without approvals.

### 1.1. Automation Does Not Mean Removing Humans

A workflow can automatically gather evidence and propose actions while still requiring authorized human approval before altering production. For high-risk actions, human-in-the-loop is an intentional control. The level of automation must match process stability, deviation detectability, and action reversibility.

## 2. Selecting the Right Operations to Automate

Not every repetitive task should be automated immediately. Start from a well-understood procedure with measurable outcomes.

### 2.1. Signs of a Strong Candidate

- Executed frequently with relatively stable inputs and outputs.
- Steps are already standardized in a runbook.
- Preconditions can be verified via machine-readable data.
- Success and failure criteria can be clearly defined.
- Idempotency or safe retry handling exists.
- Impact scope and required permissions can be bounded.
- Progress and outcomes are observable and verifiable.
- Significant gains in speed, accuracy, or toil reduction.

Good examples: generating periodic reports, checking certificate expiry, verifying backup status, collecting diagnostic bundles, cleaning up expired tagged test resources, or opening a ticket when a clear condition arises.

### 2.2. Signs a Procedure Needs Standardization First

Do not directly automate if:

- Operators still guess next steps because the runbook is vague.
- Every run surfaces unclassified exceptions.
- System or data ownership is undefined.
- Inputs vary without a clear contract.
- It is impossible to tell whether an action committed after a timeout.
- Actions carry heavy side effects without rollback/compensation.
- Existing manual steps exist largely to evaluate poorly understood risks.

In such cases, document current execution, catalog common branches and errors, clarify permissions and stop conditions, and only then move stable parts to machine execution.

### 2.3. Evaluating Value and Cost

A simple model to compare candidates:

| Factor | Question |
|---|---|
| Frequency | How many times per day/month does the operation occur? |
| Duration | How many operator minutes does each run cost? |
| Error rate | Are there manual mistakes, skipped steps, or inconsistent results? |
| Variability | What percentage of runs require exception handling? |
| Risk | If automation misbehaves, what is the blast radius? |
| Reversibility | Can it be stopped, reverted, or compensated? |
| Maintenance | Who maintains scripts, credentials, dependencies, and tests? |
| Observability | Can we tell what the automation did and what happened? |

Do not count only saved hours. Development, testing, permission reviews, platform operations, and handling automation failures all carry cost. A rare yet high-risk operation might benefit from automating pre-checks while keeping the change decision human-driven.

## 3. Standardizing the Procedure Before Writing Automation

Existing runbooks serve as input for conversion. Each step must be classified into conditions, actions, outcomes, and handling branches.

### 3.1. Breaking Procedures into Step Types

| Step Type | Description | How to Automate |
|---|---|---|
| Observe | Read metrics, logs, state, or configuration | Automatically collect and store evidence |
| Validate | Check preconditions and policies | Automatically evaluate; fail closed if unclear |
| Decide | Pick branches based on risk and context | Deterministic rules for steady cases; human decision for exceptions |
| Approve | Confirm authority to perform action | Approval workflow with actor, scope, and expiry |
| Act | Execute side-effecting changes | API/commands with scope, timeouts, idempotency, and audit |
| Verify | Measure post-operation outcomes | Automatically check postconditions and SLIs |
| Recover | Stop, roll back, or compensate | Dedicated workflow with matching conditions and permissions |
| Record | Log outcomes and hand off | Automatically generate report/change/incident references |

### 3.2. Defining Input and Output Contracts

An automation needs to define:

- Required inputs, data types, and validation rules.
- Permitted environment, resource, tenant, region, and scope.
- Requester identity and execution identity.
- Preconditions and policy version.
- Outputs, statuses, evidence, and error classifications.
- Timeouts, deadlines, retries, and cancellation behavior.
- Side effects and duplicate-run detection.

Never accept free-form strings like "delete old machines" and let a script guess. Use structured inputs such as project, resource tag, minimum age, environment, and a dry-run flag; validate scope before execution.

### 3.3. Preserving Critical Checkpoints

When turning a runbook into automation, do not strip verification steps merely because they take time. If the runbook mandates checking replica lag before failover, automation must run the equivalent check and stop if data is insufficient. Never trade guardrails for speed.

## 4. Risk Tiers and Automation Levels

Automation maturity should increase progressively with stability, observability, and recoverability.

| Level | Execution Model | Example |
|---|---|---|
| `A0 — Manual` | Humans execute all steps | Operator inspects and modifies manually |
| `A1 — Assisted` | Machine gathers data/proposes, human decides | Diagnostic bundle and remediation suggestion |
| `A2 — Approval-gated` | Machine checks preconditions, human approves, machine executes | Scale workers after owner approval |
| `A3 — Guarded automatic` | Machine acts within tight bounds and strict guardrails | Restart one stateless worker when conditions hold |
| `A4 — Autonomous within policy` | Machine decides within bounded policy, with monitoring and fallbacks | Autoscaling or thoroughly verified repetitive remediation |

Not every procedure needs the highest level. Operations such as data deletion, ledger edits, failovers, or credential revocation may always require human approval under organizational policy.

### 4.1. Risk Matrix

| Risk | Characteristics | Minimum Controls |
|---|---|---|
| Low | Read-only, small impact, easily repeatable | Scope validation, logging, timeouts |
| Medium | Reversible changes, bounded blast radius | Least privilege, idempotency, policy-based approvals, post-checks |
| High | Impacts production, multiple tenants, or dependencies | Human approval, staged execution, change records, stop conditions, rollback/compensation |
| Very High | Data/money/access permissions, hard to reverse | Dual control or multi-party approval, dry run, bounded scope, full auditing, manual oversight |

Classify by impact, not script length. A one-line command deleting a production bucket carries far higher risk than a hundred-step workflow that only reads state.

### 4.2. Fail-Closed Rule

If automation cannot verify identity, environment, resource scope, approval, or current state, default to executing zero side effects. Return an explicit status such as `BLOCKED_PRECONDITION` or `REVIEW_REQUIRED`, along with what data is missing.

Never fall back to broad defaults like `all`, `*`, or `production` when inputs are omitted. Never continue on "best effort" warnings if missing conditions could distort blast radius.

## 5. Designing Permissions and Execution Identities

Automation usually runs unattended without someone watching a terminal. Its identity and permissions must be purposefully designed.

### 5.1. Separating Requester, Approver, and Executor

- **Requester:** human or system requesting the automation.
- **Approver:** authorized person accepting the action/risk.
- **Executor:** service account/workload identity running the commands.
- **Owner:** team accountable for automation logic, permissions, and outcomes.

One person may fill multiple roles in low-risk workflows, whereas high-impact operations require separation of duties per policy. Never use a script author's personal credentials as a long-lived runtime identity.

### 5.2. Least Privilege

The executor must hold only the exact actions needed on the exact resources:

- Prefer workload identity or short-lived credentials.
- Scope permissions by environment, namespace, project, resource tag, or API operation.
- Separate read-only permissions from mutating permissions.
- Never grant platform-wide admin rights for deployment convenience.
- Do not share one service account across automations with different blast radii.
- Revoke permissions when workflows deprecate or ownership changes.

### 5.3. Secret Management

Retrieve credentials from a secret manager or identity federation at runtime. Never hardcode tokens in source code, YAML, container images, logs, or notifications. Rotation requires an owner and tests; automation must fail cleanly on expired credentials rather than retrying infinitely.

### 5.4. Scoped Approvals

Approvals must bind to:

- Automation ID and version.
- Specific environment/resource scope.
- Validated input and plan/dry-run output.
- Permitted actions.
- Validity expiration.
- Approver and rationale.

Never use a single open-ended approval across future runs. If inputs, scope, or plans change after approval, re-evaluate approval.

## 6. Idempotency, Concurrency, and Execution State

Automation can be retried by schedulers, workflow engines, or users clicking twice. Without clear identifiers and state tracking, a single request can trigger duplicate side effects.

### 6.1. Idempotency Keys

Generate stable keys from automation ID, logical request ID, and resource/business key. Retries of the same request must reuse the exact key.

Example:

```text
automation_id + request_id + target_resource_id + operation
```

Do not include `attempt_number` or retry timestamps in the key if the goal is preventing duplicate execution. For scheduled tasks, the key should represent the logical occurrence, not the worker instance.

### 6.2. Execution Ledger

Persist state for every run to recover cleanly after crashes or timeouts.

| Status | Meaning |
|---|---|
| `REQUESTED` | Request received |
| `VALIDATING` | Checking inputs, identity, and preconditions |
| `AWAITING_APPROVAL` | Waiting for authorized sign-off |
| `APPROVED` | Plan approved and still valid |
| `RUNNING` | Executing |
| `VERIFYING` | Checking postconditions |
| `SUCCEEDED` | Completed and verified |
| `FAILED_RETRYABLE` | Transient failure, eligible for policy-bounded retry |
| `FAILED_FINAL` | Permanent error; do not auto-retry |
| `CANCELLED` | Safely cancelled |
| `ROLLING_BACK` | Executing rollback/compensation |
| `UNKNOWN` | Cannot confirm whether side effects committed |
| `REVIEW_REQUIRED` | Requires authorized human evaluation |

Every transition needs an actor, timestamp, version, and reason. Avoid jumping straight from `RUNNING` to `SUCCEEDED` merely because a command exited 0; enforce postconditions.

### 6.3. Concurrency Control

When two executions might modify the same resource, add serialization or concurrency control:

- Unique constraints on idempotency keys.
- Leases/locks with expiration and renewal.
- Fencing tokens or version checks so stale executors cannot write after losing a lease.
- Optimistic concurrency checks on resource versions.
- Per-resource concurrency limits.

Never hold distributed locks indefinitely. When a worker disconnects, state may be unknown; a new executor must inspect resource state before proceeding.

### 6.4. Handling Uncertain States

For example, automation calls an API to create a resource; the provider creates it, yet the response times out. Do not retry with a fresh request before checking the resource or idempotency key. Look up via provider reference, tag, or request ID; if indeterminable, transition to `UNKNOWN/REVIEW_REQUIRED`.

## 7. Retries, Timeouts, and Load Limits

Retries help overcome transient faults yet can worsen outages if all executors retry simultaneously.

### 7.1. Error Classification

| Error Category | Typical Appropriate Behavior |
|---|---|
| Validation/permanent 4xx | Do not retry; return error and highlight invalid input |
| Authentication/authorization | Stop, alert owner/identity; do not keep retrying |
| Rate limit/429 | Retry honoring `Retry-After` or backoff policy |
| Timeout/transient network | Bounded retry if operation is idempotent or state verified |
| Dependency 5xx | Exponential backoff with jitter, circuit breaker where suitable |
| Conflict/version mismatch | Re-read state and reconcile; no blind retries |
| Unknown commit state | Reconcile first; never blindly send a new side effect |

### 7.2. Backoff and Jitter

A policy may use exponential backoff:

\[
delay_n = min(maxDelay, baseDelay \times 2^n) + jitter
\]

Cap total duration, attempt counts, and overall workflow deadlines. Jitter prevents multiple automations retrying in lockstep bursts. Where providers return `Retry-After`, honor it within the workflow deadline.

### 7.3. Timeouts and Deadlines

Separate single-request timeouts from end-to-end workflow deadlines. Every step needs its own timeout; the workflow needs a total deadline so it stops burning resources once outcomes lose value. If the deadline expires while a side effect is active, verify whether cancellation is safe.

### 7.4. Rate Limits and Concurrency Budgets

Cap:

- Concurrent automation executions.
- Operations per minute against APIs/providers.
- Resources modified per batch.
- Database read/write rates.
- Maximum allowed background load.

Automation must yield capacity to user traffic. If service SLIs degrade or dependencies saturate, pause non-essential automation per policy.

### 7.5. Circuit Breakers and Dead-Letter Queues

If a dependency fails repeatedly, circuit breakers pause calls to avoid amplifying load. Requests failing to complete within deadlines can route to queues/DLQs with owners and handling runbooks. Never treat a DLQ as permanent storage; track oldest age, retention, and replay/quarantine procedures.

## 8. Human-in-the-Loop and Approval Gates

Humans belong at points where business judgment, risk, or authority exceed what machine policies can safely validate.

### 8.1. Approval Models

- **Pre-approval:** policy pre-approves an operation class within fixed scope.
- **Per-execution approval:** every run requires human sign-off.
- **Dual approval:** two independent roles confirm high-impact actions.
- **Break-glass:** time-bound emergency privileges with justification and extra auditing.
- **Post-action review:** policy-bounded automated actions audited after execution.

### 8.2. Approval Must Be More Than Clicking "Approve"

Approvers must see:

- Target and environment.
- Plan/dry-run results.
- Affected resources.
- Expected impact and blast radius.
- Passed/unmet preconditions.
- Rollback/compensation options.
- Automation version and executing identity.
- Approval expiration.

If the plan changes after sign-off, prior approval does not cover the new action.

### 8.3. Revalidating Immediately Before Execution

Between approval and execution, system state can shift. Right before side effects, re-check resource versions, health, SLIs, maintenance windows, approval expiry, and scope. If any critical condition no longer holds, halt and request fresh review.

### 8.4. Controlled Break-Glass

Break-glass is for emergencies defined by policy, not a shortcut around daily workflows. Log actor, reason, timestamp, temporary privileges, actions, revocation deadline, and post-incident review. Never store break-glass credentials inside automation configs.

## 9. Dry Runs, Previews, and Limiting Blast Radius

Dry runs let operators see what automation intends to do before side effects occur.

### 9.1. What a Dry Run Should Show

- Selected resources/records and selection rationale.
- Excluded resources and exclusion reasons.
- Impact count and scope.
- Precondition and policy evaluation results.
- Planned actions in execution order.
- Estimated duration/load.
- Conditions that would halt execution.
- Required approvals.

Dry runs must share the exact selection/validation code path with real execution. Never maintain separate code branches where preview shows one scope while execution mutates another.

### 9.2. Limiting Blast Radius

Roll out in small increments:

- One resource or test tenant first.
- One region/cohort before expanding.
- Bounded batch sizes.
- Maximum affected resources cap.
- Pause after each batch to verify postconditions.
- Kill switch to stop spawning new executions.

Do not measure blast radius by resource count alone. One shared resource serving many services has a larger blast radius than hundreds of isolated resources.

### 9.3. Do Not Rely on Dry Run as Sole Proof

A dry run cannot guarantee the provider will accept live requests or that resource state won't shift before execution. High-risk actions still require sandbox/integration tests and staged rollouts.

## 10. Designing Controlled Automation Workflows

A standard workflow can follow this pattern:

```mermaid
flowchart TD
    A[Request or trigger] --> B[Authenticate requester]
    B --> C[Validate input and scope]
    C --> D{Preconditions pass?}
    D -->|No| X[Reject / review required]
    D -->|Yes| E[Generate plan and dry-run evidence]
    E --> F{Approval required?}
    F -->|Yes| G[Wait for scoped approval]
    F -->|No| H[Revalidate current state]
    G --> H
    H --> I{Still safe and authorized?}
    I -->|No| X
    I -->|Yes| J[Execute bounded steps]
    J --> K[Verify postconditions]
    K --> L{Verified?}
    L -->|Yes| M[Record success and evidence]
    L -->|No| N[Stop / compensate / escalate]
```

### 10.1. Separating Orchestration from Execution

The orchestrator manages state, timeouts, retries, approvals, and sequencing. Workers perform single operations behind clear contracts. Separating the two allows updating execution commands without breaking workflow history or approval logic.

### 10.2. Designing Resumable Steps

Each step needs:

- Structured input/output.
- Idempotency key.
- Timeout and retry policy.
- Preconditions and postconditions.
- Execution status.
- Evidence/references.
- Compensation or review-required states on failure.

After an orchestrator restarts, the system reads the ledger and resumes from a safe step. Never re-run an entire workflow simply because the orchestration process restarted.

### 10.3. Separating Commands from Policy

Do not bury authorization rules inside hard-to-audit shell scripts. Manage, review, and version policies separately; automation checks policies before calling operations. When policies change, executions must record which policy version applied.

## 11. Observability and Auditing for Automation

Automation must emit signals telling operators whether it is running, stuck, or causing unexpected impact.

### 11.1. Metrics

Metrics to track:

- Execution counts by automation ID/version/status.
- Success/failure/blocked/cancelled rates.
- Duration and queue wait time.
- Retry counts, timeouts, and dependency errors.
- Approval wait times and expired approval counts.
- Affected resource counts and batch progress.
- Idempotency conflicts/duplicate prevention counts.
- Compensation/rollback counts.
- Resource/SLI impact during automation runs.

### 11.2. Structured Logs and Traces

Logs should include automation ID, execution ID, step ID, requester, executor identity, target scope, policy version, approval reference, and correlation ID. Never log secrets, tokens, or sensitive payloads. Traces link orchestrators to API/provider/database calls.

### 11.3. Audit Trails

Audits must answer:

- Who requested it?
- Who approved, and what exact plan did they approve?
- Which automation version and policy version ran?
- Which executor ran it?
- Which resources were affected?
- Which actions occurred, when, and with what outcome?
- Were retries, compensations, or break-glass used?
- Who stopped or resumed the workflow?

Audit records require integrity and retention per policy. Never rely solely on ephemeral container logs wiped when workers restart.

### 11.4. Alerting on the Automation Itself

Alert when executions stall, retries spike, approvals expire, credentials near expiration, failure rates climb, blast radius exceeds thresholds, or automation degrades service SLIs. Route alerts to the automation owner and impacted service owners where relevant.

## 12. Rolling Out and Operating Automation

Never enable new automation across all production targets at once.

### 12.1. Rollout Stages

1. Local/unit tests for logic and validation.
2. Sandbox tests against mocked dependencies or test tenants.
3. Integration tests against real providers/APIs in safe scope.
4. Dry runs over representative data.
5. Pilot on a bounded resource/cohort.
6. Approval-gated production runs.
7. Batched expansion as postconditions and SLIs pass.
8. Advancing to higher automation tiers once stability evidence accrues.

### 12.2. Feature Flags and Kill Switches

Feature flags enable/disable automation by service, region, or cohort. A kill switch must:

- Stop spawning new executions.
- Define handling for in-flight workflows: finish, pause, or cancel safely.
- Preserve execution ledgers and evidence.
- Define owners/permissions for re-enabling.
- Guard against automation auto-re-enabling after restarts.

Kill switches must not wipe queues or running states. The goal is halting new impact while preserving investigation/recovery capability.

### 12.3. Canary Automation

Run automation on a small target slice, comparing outcomes and load against baselines. Watch failures, duplicates, latency, dependency load, and service SLIs. Expand only when guardrails pass; otherwise pause and investigate.

### 12.4. Versioning and Backward Compatibility

Long-running executions can span new version deployments. Persist workflow versions and ensure older state remains readable/resumable. Never alter step semantics mid-flight without a migration strategy. For in-flight workflows, keep the old executor version until completion or migrate under control.

## 13. Fallbacks, Rollbacks, and Compensation

Not every side effect can be rolled back. Distinguish recovery mechanisms.

| Recovery Mode | Meaning | Example |
|---|---|---|
| Stop | Halt new steps, preserve current state | Pause batch when error rate rises |
| Resume | Continue from checkpoint once preconditions hold | Continue remaining partitions |
| Rollback | Return config/resources to prior state | Revert config revision |
| Compensation | Run offsetting actions for committed side effects | Cancel reservation or post adjustment record |
| Manual fallback | Hand back to human operator via runbook | Operator resolves policy-unsupported exception |
| Reconcile | Compare against system of record to establish truth | Check provider transaction after timeout |

### 13.1. Defining Recovery Strategy Before Enabling Automation

For every side effect, specify:

- Is it directly reversible?
- Could an external system have committed it?
- Does a transaction boundary or checkpoint exist?
- Does a compensation action and owner exist?
- Must data reconcile before retrying?
- When must it fall back to manual review?

Never trigger rollback if it risks deleting valid data or creating a second side effect. For irreversible operations, prioritize bounded execution, approvals, and compensation plans.

### 13.2. Manual Fallback Must Be Ready

If automation fails, operators need a safe manual execution path. Manual fallback must follow identical policies, scope, and evidence rules—never acting as an approval bypass. Verify on-call staff hold needed permissions and tools, especially when automation is the sole normal path after hours.

## 14. Example: Automating Worker Node Drain

Node maintenance can be automated when workloads reschedule cleanly and cluster capacity suffices.

### 14.1. Preconditions

- Node belongs to the selected cluster/environment.
- Node runs no stateful workloads needing special procedures.
- Cluster retains capacity and disruption budgets permit eviction.
- No conflicting maintenance or incidents are active.
- Workload owner and maintenance window are valid.
- Automation identity holds permissions scoped only to approved nodes.

### 14.2. Workflow

1. Receive request with cluster, node ID, reason, and change reference.
2. Validate identity, scope, maintenance window, and approval.
3. Collect workloads, capacity, disruption budgets, and health baselines.
4. Generate a dry-run plan listing workloads expected to move.
5. Revalidate immediately before acting.
6. Cordon node to prevent new scheduling.
7. Drain per policy, timeouts, and eviction budgets.
8. Monitor pod rescheduling, service SLIs, and cluster capacity.
9. If postconditions fail, halt and escalate; do not proceed to further nodes.
10. Once node is empty and workloads are healthy, log outcomes and hand off for separate maintenance.

### 14.3. Stop Conditions

- Disruption budget blocks eviction.
- Workloads fail to reschedule or capacity falls short.
- Service SLIs degrade beyond guardrails.
- Drain times out or pods get stuck.
- Node/resource no longer matches approved scope.

Do not automatically power off or delete the node post-drain if that requires a separate change approval. Workflows must explicitly state endpoints and receiving owners.

## 15. Example: Automating Expiring Certificate Handling

Automation can detect expiring certificates, map domains/owners, and open rotation requests. Automated production rotation is appropriate only once providers, validation, and rollback paths are proven.

A safe workflow may:

1. Scan certificate inventory and detect expiries within the policy window.
2. Identify service owner, domain, environment, and certificate authority.
3. Verify DNS/ACME challenges or issuance flows.
4. Issue the new certificate in an inactive state.
5. Verify chain, SANs, expiry, and key usage.
6. Require approval if changes affect production or shared endpoints.
7. Update secrets/configs per instance/cohort.
8. Verify TLS handshakes, error rates, and client compatibility.
9. Retain the old certificate during the rollback policy window.
10. Revoke the old certificate after verification per policy.

If validation fails, never overwrite active certificates. On partial rollouts, record which instances hold which versions and how to revert.

## 16. Example: Alert-Triggered Remediation Automation

An alert such as `WorkerHeartbeatMissing` may trigger remediation, yet must verify conditions before restarting.

Conditions may include:

- Alert fired long enough and is not a telemetry gap.
- Worker holds no critical task mid-commit.
- Worker is stateless or has confirmed checkpoints.
- No active maintenance/incident is coordinating the same resource.
- Restart counts remain within window limits.
- Cluster holds sufficient capacity.

If all conditions pass, automation may restart one instance, wait for readiness, and inspect SLIs. If multiple instances of the same service fail, restart limits trip, or SLIs remain degraded, stop auto-remediation and escalate. Never let automation loop restarts endlessly, wiping evidence or triggering thundering herds.

## 17. Testing Automation

Tests must verify both happy-path execution and accurate stopping behavior.

### 17.1. Unit Tests

- Input validation and scope matching.
- Policy evaluation and approval expiry.
- Valid state transitions.
- Idempotency keys and duplicate requests.
- Retry classification and deadlines.
- Stop conditions and compensation selection.

### 17.2. Integration Tests

- Identity/credentials and least privilege.
- API/provider responses, rate limits, and timeouts.
- Execution ledgers and transaction boundaries.
- Audit events and notifications.
- Proper emission of dashboards/metrics/traces.

### 17.3. Fault Injection

Test these scenarios:

- Worker crashes before side effects.
- Worker crashes after side effects yet before acknowledgement.
- Provider times out with unknown commit state.
- Credentials expire mid-workflow.
- Approval expires prior to execution.
- Resource version changes after dry run.
- Dependency returns rate limits or 5xx.
- Orchestrator restarts between steps.
- Two concurrent requests target the same resource.
- Kill switch activates while workflow runs.

### 17.4. Postcondition Testing

Never verify solely that commands exited cleanly. Check resource state, SLIs, business invariants, audit records, and downstream effects. An automation can exit 0 while modifying the wrong resource or skipping a partition.

## 18. Change Management and Automation Lifecycle

Automation is a production component requiring governance like any other code and service.

### 18.1. Versioning

Store source code, workflow definitions, policy references, dependency versions, and release artifacts. Each execution logs the version used. Changes to permissions or side effects require reviews matched to risk tier.

### 18.2. Ownership and Support

Every automation needs:

- Business/service owner.
- Technical maintainer.
- On-call or escalation path.
- Security/IAM contact when handling sensitive permissions.
- Runbook for handling automation failures.
- Scheduled reviews for credentials, dependencies, and permissions.

### 18.3. Deprecation

When retiring automation, stop triggers, resolve in-flight runs, revoke credentials, strip unneeded permissions, retain audits per policy, and update catalogs/runbooks. Never delete a repository while leaving an active service account holding production privileges.

## 19. Automation Specification Template

The template below illustrates an automation featuring approvals, dry runs, and blast-radius limits:

```yaml
automation:
  id: worker-node-drain
  version: 3
  owner: platform-operations
  purpose: "Drain an approved worker node for maintenance"
  risk_tier: high
  trigger:
    type: approved_request
  identity:
    requester: authenticated_user
    executor: workload_identity
    permissions:
      - "read selected cluster/node state"
      - "cordon and drain approved node"
    scope_required: true
  input:
    environment: required
    cluster_id: required
    node_id: required
    change_reference: required
  controls:
    dry_run_required: true
    approval:
      required: true
      role: platform-change-approver
      bind_to_plan_hash: true
      expires_after: "[approved duration]"
    max_targets_per_execution: 1
    max_concurrency: 1
    idempotency_key: "automation_id + request_id + node_id"
    revalidate_before_action: true
  preconditions:
    - "maintenance window is active"
    - "cluster has sufficient capacity"
    - "disruption budget permits eviction"
    - "node is not protected or already draining"
  execution:
    timeout: "[approved duration]"
    retry_transient_only: true
    stop_if_service_sli_degrades: true
  verification:
    - "node is cordoned and drained"
    - "workloads are healthy on remaining nodes"
    - "service SLI remains within guardrail"
  recovery:
    on_failure: stop_and_escalate
    manual_runbook: "[node maintenance runbook]"
  audit:
    record_requester: true
    record_approver: true
    record_executor: true
    record_target_and_actions: true
```

This is an illustrative structure, not a schema for a specific automation platform. Permissions, API names, policies, timeouts, and guardrails must fit your actual environment.

## 20. Execution Report Template

Every run should produce a verifiable report:

| Field | Content |
|---|---|
| Execution ID | Unique identifier |
| Automation ID/version | Executed logic |
| Requester | Requesting user/system |
| Approver | Actor and approval reference |
| Executor identity | Workload/service identity |
| Target scope | Environment, region, resources, and operations |
| Policy version | Applied policy |
| Dry-run/plan hash | Previewed/approved scope and plan |
| Started/completed | Timestamps and timezone/UTC |
| Step results | Per-step statuses, retries, and output references |
| Side effects | Applied changes and affected resources |
| Verification | Postconditions, SLIs, and invariants |
| Recovery | Stop, rollback, compensation, or manual fallback |
| Outcome | Succeeded, failed, blocked, unknown, or review required |
| Follow-up | Owners and deadlines for open items |

Never place secrets or sensitive data in reports. Link to RBAC-protected evidence instead of copying full payloads into logs.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Automating unstable runbooks | Machines execute flawed or ambiguous procedures rapidly | Standardize branches, preconditions, and expected outcomes first |
| Using shared admin permissions | One automation bug carries massive blast radius | Use workload identities and least privilege |
| Missing idempotency | Retries create duplicate side effects | Use stable keys, execution ledgers, and reconciliation |
| Trusting exit code 0 | Resources remain broken despite command success | Enforce postconditions and business invariants |
| Retrying all errors | Causes retry storms or endless loops | Classify errors, apply backoff, jitter, and deadlines |
| Unscoped approvals | Old approval reused on unintended targets | Bind approvals to plan hashes, scope, and expiry |
| Skipping post-approval revalidation | State shifted yet automation proceeds anyway | Revalidate right before side effects |
| Dry-run diverges from live logic | Previewed scope differs from real impact | Share exact selection/validation code paths |
| No kill switch | Hard to stop misbehaving automation | Halt new triggers and safely handle active runs |
| No manual fallback | Team gets stuck when automation breaks | Maintain runbooks and drill fallbacks |
| Unobserved automation | Stuck runs or degradation go unnoticed | Emit metrics, logs, traces, audits, and alerts |
| Not revoking privileges on deprecation | Retired credentials retain production access | Decommission with identity/permission checks |

## 22. ORR Checklist for Controlled Automation

Reviewers must confirm:

1. Procedure is standardized with a runbook/manual fallback.
2. Automation candidate evaluated for frequency, value, exceptions, and risk.
3. Risk tier and automation level match blast radius/reversibility.
4. Input contract, target scope, preconditions, and postconditions are defined.
5. Requester, approver, executor, and owner are separated.
6. Executor uses least privilege, workload identity, and proper secret management.
7. Approvals bind to actions, targets, plans/versions, and expiry; pre-execution revalidation exists.
8. Idempotency, execution ledgers, concurrency controls, and unknown states are handled.
9. Policies govern retries, timeouts, deadlines, rate limits, circuit breakers, and DLQs.
10. Dry runs, batch limits, canaries, and kill switches are verified.
11. Stop conditions, rollback/compensation, and manual fallbacks exist.
12. Metrics/logs/traces/audits suffice to reconstruct who did what, where, and when.
13. Automation has an owner, alerts, dashboards, and failure-handling runbooks.
14. Tested against duplicate requests, post-side-effect timeouts, crash/resume, credential expiry, and dependency failures.
15. Postconditions verify SLIs, resource states, and business correctness.
16. Versioning, permission reviews, and deprecation/revocation processes exist.

Release-blocking gaps include: automation holding permissions wider than its scope; non-idempotent or unreconcilable side effects; missing approvals for high-impact actions; missing kill switches or manual fallbacks; unobservable executions; and lacking an accountable owner when automation fails. Exceptions require an authorized risk acceptor, compensating controls, and an expiration date.

## 23. Completion Criteria

A repetitive operation is ready for production automation when the team can answer:

- Which procedure is automated and why?
- Which inputs and resources are in scope?
- Which conditions must pass before running?
- Who requests, who approves, and which identity executes?
- Do retries or duplicate requests create repeated side effects?
- When dependencies fail or commit states are unknown, how does automation halt?
- Who receives alerts and where is execution evidence inspected?
- How can workflows pause, resume, roll back, compensate, or fall back to manual?
- Which signals prove completion and ongoing service health?
- Who maintains code, policies, credentials, and runbooks?

Controlled automation reduces toil and human error while preserving decision authority, impact boundaries, and recoverability. When automation has an owner, least privilege, appropriate approvals, idempotency, observability, and tested fallbacks, ORR can evaluate it as a proven production operational capability rather than just a working script.
