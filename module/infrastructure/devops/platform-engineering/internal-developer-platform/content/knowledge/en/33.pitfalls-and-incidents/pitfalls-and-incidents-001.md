# A Platform That Aggregates Links While Users Still Coordinate Every Step Manually

> **Chapter:** Pitfalls and Incidents  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** An Internal Developer Platform (IDP) is an internal product that enables developers to self-serve service creation, resource provisioning, and deployment through a service catalog, templates, self-service APIs, policy guardrails, and golden paths. A portal containing many links to Git, CI/CD, cloud, Kubernetes, secrets, and documentation is not yet enough to be an IDP. The platform's value lies in orchestrating the journey from developer intent to a usable, controlled, and operable outcome.

## 1. Symptoms: A Polished Portal Where Developers Still Do Project Management

A developer wants to create a new service. The portal has links to a template repository, namespace creation docs, a database request form, secret configuration guides, a CI/CD page, a firewall request form, and a monitoring registration page. Every link opens the right system. Yet the developer still has to:

- Read multiple documents to understand the sequence of actions.
- Manually open tickets for each team.
- Know on their own which database, network, DNS, secret, and monitoring resources are needed.
- Track each ticket via Slack, email, or spreadsheets.
- Nudge other teams when a dependency is delayed.
- Copy IDs/resource names from one system to another.
- Manually verify permissions, environments, and security configurations.
- Piece together results from multiple screens to tell whether the service is ready.
- Find someone to handle the issue when an intermediate step fails.

A portal can aid tool discovery, but the orchestration work remains on the developer's shoulders. Wait times, data entry errors, missing dependencies, and unclear accountability turn self-service into mere self-service forms.

**An IDP must turn intent into a stateful workflow with an outcome**, rather than just turning a list of bookmarks into a unified UI.

## 2. Distinguishing Link Portals, Developer Portals, and Internal Developer Platforms

These concepts can coexist, but their levels of responsibility differ.

| Type | Core Capability | What Users Still Do Manually |
|---|---|---|
| Link portal | Aggregates links, docs, and dashboards | Choose tools, decide ordering, and coordinate |
| Developer portal | Catalog, docs, ownership, search, discovery | May still need to open tickets and call multiple systems |
| Self-service frontend | Forms/APIs for individual tasks | Manually connect multiple tasks and track overall state |
| IDP workflow | Orchestrates capabilities, policies, dependencies, and lifecycle | Only handle decisions/exceptions requiring human judgment |
| Productized platform | Workflows with owners, SLOs, feedback, support, and roadmap | Developers use golden paths; the platform team operates the product |

### Portals Still Have Value

A portal is an important entry point: it helps find services, view owners, read documentation, discover templates, check health, and launch workflows. The problem arises when the organization expects a portal to deliver self-service merely by linking existing tools.

### An IDP Must Exhibit Product Behavior

An IDP provides stable APIs/contracts, workflow state, orchestration, policy evaluation, access binding, provider adapters, reconciliation, error handling, and observability. The portal is the user experience of those capabilities.

## 3. The Developer Journey Must Be Viewed End-to-End

Describe the work by outcome, not by the list of systems the platform team owns.

For example, "Create a production-ready API service" typically includes:

1. Selecting the service type and owner team.
2. Initializing a repository from a compliant template.
3. Creating a CI pipeline and building an artifact.
4. Registering the service catalog entry and metadata.
5. Provisioning a namespace/runtime environment.
6. Provisioning database, network, and secret/access bindings if needed.
7. Setting up deployment and the promotion path.
8. Configuring logs, metrics, traces, and alerts.
9. Verifying security, policy, and readiness.
10. Handing over the service with an owner, runbook, and lifecycle.

### Journey Map

| Stage | What the Developer Wants to Know | What the Platform Must Provide |
|---|---|---|
| Discover | Which service type should I use? | Catalog, examples, matching templates |
| Configure | What information do I need to provide? | Form/schema with validation and defaults |
| Provision | Which dependencies are being created? | Orchestration and progress |
| Deploy | Are build/deploy ready? | Pipelines, environments, and promotion |
| Verify | Is the service usable yet? | Readiness, policy, and dependency checks |
| Operate | Who do I contact on failure? | Ownership, dashboards, alerts, runbook |
| Change/Retire | How do I update or delete the service? | Lifecycle workflows and dependency-aware cleanup |

### Measure the Journey, Not Just Clicks

A portal can have high page views while developers still spend days getting their first service running. Measure time-to-first-success, number of tool switches, manual ticket count, repeated data entry count, and golden path completion rate.

## 4. Why a Link Portal Does Not Eliminate Coordination Cost

Common causes often appear together:

- **No workflow owner:** each team only owns its own system; nobody is accountable for the end-to-end outcome.
- **No shared contract:** forms use different field names, IDs, environments, and statuses.
- **Hidden dependencies:** developers have to know the creation order of network, database, identity, and runtime.
- **Ambiguous ownership:** it is unclear who approves, who executes, and who handles failures.
- **Fragmented state:** each system has its own status, with no composite operation.
- **Policy detached from workflow:** developers must request permissions in one place and create resources in another.
- **Lack of idempotency:** resubmitting after a timeout can create duplicate resources.
- **Lack of reconciliation:** the portal does not know whether the provider finished or merely accepted the request.
- **Contextless notifications:** emails/Slack messages do not link the operation, resource, or pending step.
- **No product feedback loop:** the platform team optimizes the number of integrated tools rather than the developer's work.

### Diagnostic Question

If a developer has to ask "what do I do next?" after every step, the platform does not yet own enough of the workflow. If the platform team cannot answer what state an operation is in, who holds the baton, and which condition is still missing, the system lacks a control plane for that journey.

## 5. The Service Catalog Must Be a Source of Context, Not Just a Directory

A catalog is useful when it holds data that workflows can use to make decisions. A list of service names and repository links is not enough.

### Required Metadata

| Group | Example Attributes | Used For |
|---|---|---|
| Identity | service ID, canonical name, system/domain | Linking across systems |
| Ownership | team, technical owner, on-call, escalation | Routing approvals and support |
| Lifecycle | status, tier, environment, retirement date | Policy and cleanup |
| Runtime | language, framework, deployment model | Selecting templates/golden paths |
| Dependencies | database, queue, API, network, secrets | Orchestration and impact analysis |
| Compliance | data classification, criticality, residency | Guardrails and approvals |
| Operations | SLO, dashboards, runbooks, alerts | Handoff and incident response |
| Provisioning | resource references, operation refs, template version | State reconciliation |

### The Catalog Needs a Data Contract

Every field must have an owner, schema, validation, allowed values, and semantics. For example, `ownerTeam` must be a reference to the team registry, not free-text; `environment` must use a consistent enum; `serviceId` must not change when the display name changes.

### Catalog and Provider State

The catalog stores desired metadata and references; provider inventory/observers supply observed state. Do not let the catalog declare a database Ready merely because a request was sent. Source, timestamp, and verified conditions must be recorded explicitly.

## 6. A Golden Path Is a Complete Workflow Customizable Within Guardrails

A golden path is not just a template repository. It is a path designed by the platform team to lead developers to a good outcome with sensible default decisions.

### What a Golden Path Should Include

- Template source and version.
- Input schema, defaults, and validation.
- Repository/project initialization.
- CI/build/test/publish.
- Catalog registration and ownership.
- Dependency provisioning.
- Identity/access binding.
- Deployment and environment promotion.
- Security/policy checks.
- Observability, alerting, and runbook.
- Lifecycle updates, rollback, and retirement.

### Golden Paths Do Not Mean Forcing Every Service to Be Identical

Allow controlled choices: runtime type, data tier, region, availability tier, or database profile. The platform provides defaults and guardrails; exceptions have a workflow, owner, and expiry.

### Versioning and Compatibility

Template changes require versions, changelogs, migration guidance, and support windows. Services created from older templates should not be silently altered. The catalog must record the template version so the platform knows which contract the service follows.

## 7. Workflow Orchestration: One Request, Multiple Steps, One Stateful Operation

When a developer requests service creation, the platform creates an operation with an ID and tracks dependent steps.

### Example Workflow

~~~mermaid
flowchart TD
    R["Developer request"] --> V["Validate inputs and ownership"]
    V --> D["Evaluate policy and approvals"]
    D --> G["Create operation and grant"]
    G --> S["Initialize repository"]
    S --> N["Provision namespace/network"]
    N --> DB["Provision database"]
    DB --> CI["Configure CI/CD and deployment"]
    CI --> O["Configure observability"]
    O --> Q["Verify readiness and catalog"]
    Q --> READY["Ready"]
    D -->|Denied / approval needed| WAIT["Blocked / AwaitingApproval"]
    N -->|Failure| REC["Recovery / retry"]
    DB -->|Failure| REC
    CI -->|Failure| REC
    REC --> Q
~~~

### Orchestrator Responsibilities

- Validate the request and create the operation.
- Resolve dependencies and execution order.
- Call capability adapters via contracts.
- Persist state, step attempts, and controlled outputs.
- Enforce policies, approvals, and grants.
- Perform idempotent retries or transition to recovery.
- Emit progress events and notifications.
- Reconcile provider state and verify postconditions.
- Cancel/compensate when permitted by policy.
- Return the final result and guidance for next steps.

### Do Not Embed Provider Logic in the Portal

The portal sends a high-level request to the API. The orchestrator selects the adapter and execution profile. Provider-specific logic lives in adapters, keeping the UI free from having to understand every API and allowing workflows to be invoked via CLI/API/portal.

## 8. End-to-End Ownership and Responsibility Model

Coordination fails when each team considers its job done once an API returns success. Owners must be defined for the journey and for each capability.

| Role | Responsibility |
|---|---|
| Platform product owner | Outcome, roadmap, prioritization, and developer feedback |
| Workflow owner | End-to-end operation, SLO, dependencies, and recovery |
| Capability owner | Contract, adapter, policy, and provider integration |
| Service owner | Business/runtime ownership and acceptance |
| Security/policy owner | Guardrails, risk tiers, approval requirements |
| Operations/on-call | Incident handling, escalation, and recovery |
| Developer requester | Providing inputs, selections, and confirming ownership |

### One Operation Has One Accountable Owner

Multiple teams may execute steps, but the workflow needs a single owner accountable when an operation gets stuck. That owner does not necessarily fix the provider themselves; they coordinate the incident and keep the developer updated.

### Handoffs Must Be Explicit

When a step transitions to another team/provider, the operation records the owner, `nextAction`, `dueAt`, dependency, and reason. Do not rely on the developer manually messaging Slack to remind recipients.

## 9. Dependency Graph: The Platform Knows Order and Impact

Provisioning a service may depend on network, identity, database, secrets, DNS, CI, and observability. If the developer has to understand that graph on their own, the platform has not productized dependencies.

### Example Dependency Graph

~~~mermaid
flowchart LR
    TEAM["Owner team"] --> REPO["Repository"]
    TEAM --> ID["Workload identity"]
    REPO --> PIPE["CI pipeline"]
    ID --> DB["Database access binding"]
    NET["Private network"] --> DB
    DB --> SECRET["Secret/reference binding"]
    PIPE --> DEPLOY["Deployment"]
    SECRET --> DEPLOY
    NET --> DEPLOY
    DEPLOY --> OBS["Logs, metrics, alerts"]
    OBS --> READY["Service Ready"]
~~~

### Dependency Contract

Each dependency needs:
- Stable reference/identity.
- Preconditions and postconditions.
- Owner and support route.
- Version/capability requirements.
- Timeout, retry, and idempotency behavior.
- Failure/compensation semantics.
- Observed state and evidence.

### Detecting Dependency Cycles

The catalog and workflow validator must detect cycles, dependencies lacking an owner, or retired dependencies. Do not initiate side effects if the graph is invalid or if the target does not belong to the right tenant/service.

## 10. Policies and Approvals Must Live Inside the Journey

Developers should not have to submit an access form in one system and return to the portal to continue while the portal has no idea whether approval completed.

### Policy-Aware Request

1. The developer selects a high-level intent such as `create-service` or `bind-database`.
2. The API resolves actor, team, service, tenant, and environment.
3. Policy evaluates capability, risk tier, data classification, and ownership.
4. If approval is required, the operation transitions to `AwaitingApproval` and routes to the right reviewer.
5. Upon approval, a grant is created with a specific action/resource/TTL.
6. The orchestrator executes the permitted step and revalidates before privileged actions.
7. Audit links requester, reviewer, decision, grant, adapter, and provider result.

### Do Not Turn Approval Into a Checkbox

Approvals need reviewers with authority, clear scope, and expiration. Approvers must be able to view the target, side effects, risk, and rollback. If the target/plan changes after approval, require policy re-evaluation.

### What Should the Developer See?

The portal should display the waiting status, which person/group needs to act, a public-safe reason, expected SLA if data exists, and how to proceed. Do not expose policy internals or sensitive data.

## 11. Self-Service APIs Must Describe Intent and Contract, Not Proxy Links

A portal form that directly calls five provider APIs usually only shifts coordination from the user to the frontend. An IDP API must accept business intent and create a trackable operation.

### Example Request

~~~json
{
  "service": {
    "name": "invoice-api",
    "ownerTeam": "team://billing",
    "template": "golden-path://http-service/v3"
  },
  "environment": "staging",
  "capabilities": [
    {"type": "database", "profile": "managed-postgres-private"},
    {"type": "observability", "profile": "service-default"}
  ]
}
~~~

The request does not force the developer to supply cloud account IDs, subnet IDs, role ARNs, or secret paths when those values should be resolved from the catalog/policy. The API authenticates the caller, validates the schema, resolves ownership, and returns an operation reference.

### API Contract Specifications

- Input schema, defaults, validation, and compatibility.
- Stable service/resource/operation references.
- Idempotency key and duplicate request behavior.
- Authorization, approvals, and obligations.
- Synchronous validation versus asynchronous execution.
- Operation status/progress/event interface.
- Error codes, retryability, and next actions.
- Versioning, deprecation, and migration.
- Ownership, support, and SLOs.

HTTP 202 only indicates that the request was accepted for processing. The client needs an operation ID to poll/subscribe to progress; the platform needs clear statuses such as `AwaitingApproval`, `Provisioning`, `RecoveryRequired`, or `Ready`.

## 12. The Operation State Machine Is the Composite Status Source

Every self-service journey should have an operation record. Individual steps have their own states, but the composite operation must reflect dependencies and completion conditions.

### Reference State Model

~~~mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> Validating
    Validating --> Rejected
    Validating --> AwaitingApproval
    Validating --> Queued
    AwaitingApproval --> Queued: Approved
    AwaitingApproval --> Cancelled: Rejected or expired
    Queued --> Running
    Running --> WaitingDependency
    WaitingDependency --> Running
    Running --> RecoveryRequired
    RecoveryRequired --> Running: Retry/repair
    Running --> Verifying
    Verifying --> Ready
    Verifying --> RecoveryRequired
    Queued --> Cancelled
    Running --> Cancelling
    Cancelling --> Cancelled
    Ready --> [*]
    Rejected --> [*]
    Cancelled --> [*]
~~~

### Operation Record

A record should store:
- Operation ID, type, schema version, and idempotency key.
- Requester, owner team, service, and target references.
- Current state, state version, and timestamps.
- Step graph, dependencies, attempts, and controlled step outputs.
- Approval/grant/policy references.
- Worker lease, execution profile, and credential session references.
- Error/reason code, retryability, and next action.
- Observed state, verification conditions, and completion evidence.

Do not allow clients to set `Ready` or `Succeeded` themselves. Only the orchestrator or a verified observer may transition state along valid transitions. Every transition records actor/producer, prior version, next version, reason, and event reference.

## 13. Orchestrating Dependencies: Controlled Parallelism

Some independent steps can run in parallel; others must run sequentially. If the portal requires the developer to wait manually and click the next button, orchestration is incomplete.

| Type | Example | Behavior |
|---|---|---|
| Hard dependency | Network endpoint before DB private attach | Must complete first |
| Soft dependency | Dashboard after service is deployed | Can run in parallel or after |
| Approval dependency | Production reviewer | Wait for an authorized person |
| External dependency | Quota/provider availability | Retry or transition to blocked |
| Optional capability | Distributed tracing | Allowed to skip per profile |
| Shared dependency | Shared namespace/network | Resolve ownership and reuse safely |

### Parallelism and Concurrency

- Only run steps in parallel when dependencies are not violated.
- Limit concurrency per provider/account/tenant to avoid quota exhaustion.
- Use locks/leases for resources that require serialization.
- Do not hold locks for long periods while waiting for approvals or users.
- Distinguish shared resources from operation-owned resources.
- Set per-step timeouts and an overall operation deadline.
- Apply backpressure when providers or worker pools are overloaded.

If the service owner adds a capability while an operation is running, do not silently mutate the already-approved graph. Create a change/replan event, recompute policies and approvals for the changed portion, and keep a snapshot of the old graph for audit.

## 14. Human-in-the-Loop Must Be a First-Class Workflow Step

Not every decision can be automated. Approvals, selecting special profiles, confirming ownership, and handling exceptions are human-involved steps. Yet they must still be represented inside the operation.

### What a Human Task Needs

- Task ID and operation reference.
- Assignee or reviewer group.
- Authority/eligibility criteria.
- Context: target, diff, risk, side effects, and rollback.
- Deadline, expiry, and escalation.
- Approve/reject/request-changes actions.
- Reason/comment and evidence.
- State transitions and audit trail.

Email/Slack can notify and open a deep link to the task. Decisions must be recorded in the system of record with authorization and audit. A chat reply of "OK" should not automatically become an approval without a trusted integration and explicit policy allowance.

If a reviewer is absent or a task expires, the workflow must have a fallback owner/escalation. Never auto-approve just because the SLA elapsed. If an approver loses permissions or changes teams, revalidate eligibility and reroute.

## 15. Partial Failure: The Workflow Must Know Whether to Continue, Compensate, or Stop

A multi-provider workflow is not an ACID transaction. The repository might be created, the namespace might succeed, the database might fail, and the CI pipeline might not have run yet.

### Three Strategies

- **Retry:** use when the error is transient and the action is idempotent.
- **Compensation:** reverse already-executed side effects when possible and permitted by policy.
- **Recovery:** keep valid resources, assign an owner to resolve the issue, and resume from a checkpoint after the fix.

Deleting all resources because a later step failed can cause data loss or impact other consumers. Compensation must know whether a resource is operation-owned or shared, and requires an owner, dependency graph, and destructive approval when needed.

| Step | Result | Handling |
|---|---|---|
| Repository | Created | Retain |
| Namespace | Ready | Retain if owner/service is registered |
| Private network | Ready | Check shared consumers |
| Database | Quota exceeded | Retry after quota remediation |
| CI/CD | Not started | Wait for database or workflow policy |
| Catalog | Provisioning | Do not mark Ready |

The operation transitions to `RecoveryRequired` or `WaitingDependency` with a clear next action. The developer does not need to recreate the service from scratch.

## 16. Reconciliation: Confirm Provider State Instead of Trusting the Response

A provider API may return `Accepted`, `Queued`, or time out after a side effect has already occurred. If the platform only persists the immediate response, composite state easily becomes wrong.

- Desired state comes from the request, catalog, policy, and approved plan.
- Observed state comes from provider APIs, inventory, controller status, or health checks.
- Reconciliation compares both sides and detects drift.
- An observer only updates conditions it has authority to verify.

### Example Ready Conditions

A service may only be `Ready` when:
- The repository and protected CI pipeline exist.
- Runtime resources are healthy.
- The database private endpoint is operational.
- Workload identity and access bindings have the right scope.
- Secret references are bound without exposing secret values.
- Security/network policies pass.
- Logs/metrics/alerts are observable.
- The catalog has an owner and runbook.

`Created` means the provider created the resource. `Configured` means attributes have been applied. `Healthy` means health checks pass. `Ready` means all postconditions of the golden path have been verified. These conditions must be displayed separately so developers understand what is still missing.

## 17. Error Model: Errors Must Tell Who Needs to Do What Next

A "Something went wrong" message sends developers back to tickets and chat. An IDP error model must classify the root cause and next action.

| Error Category | Example | Next Action |
|---|---|---|
| Input validation | Duplicate service name, invalid owner | Fix field and resubmit |
| Authorization | No permission to create production resource | Request access or choose staging |
| Approval | Missing reviewer/approval | Wait or escalate per policy |
| Quota/capacity | Provider out of quota | Platform owner handles quota |
| Dependency | Network not yet Ready | View dependency step and owner |
| Provider transient | Rate limit, timeout | Retry with backoff |
| Provider permanent | Unsupported region/profile | Choose another profile or platform change |
| Policy violation | Public ingress prohibited | Fix intent or request exception |
| Partial failure | Some resources already created | Track recovery, do not recreate |
| Verification failure | Resource failed postconditions | View failing conditions and owner |

An error should have a stable code, category, retryable flag, affected step/resource, correlation ID, safe message, owner/next action, and support reference. Stack traces and raw provider payloads are only for authorized operators.

If provider quota, an adapter bug, or a catalog mapping fails, the portal must clearly identify the responsible platform team. Developers should not be asked to fix an infrastructure configuration they do not own.

## 18. Ownership and Support Must Appear Directly in the Operation

When an operation gets stuck, users need to know who holds the work and how to escalate. Linking to a generic team page is insufficient if it does not identify the right owner for the failed step.

- Workflow owner is accountable for the outcome.
- Step/capability owner is accountable for adapter/provider integration.
- Resource owner is accountable for created resources.
- Requester is accountable for intent/inputs and choices.
- Approver is accountable for decisions within assigned scope.
- On-call is accountable for incidents under the support model.

Each handoff should record current owner, next owner, reason, action required, due time, operation state, and evidence. The system notifies recipients, tracks acknowledgement, and escalates if there is no response.

A developer owning a service does not mean they must fix provider errors, quotas, or adapters themselves. The catalog must distinguish the service owner from the platform capability owner for proper routing.

## 19. Workflow Observability: Seeing the Entire Journey

A dashboard showing only portal uptime does not tell whether self-service works. Operations and every step across providers must be observable.

### Telemetry Layers

- **Metrics:** throughput, latency, queue age, success/failure, retries, approval wait.
- **Logs:** structured events with operation/step/attempt references.
- **Traces:** relationships across API, orchestrator, adapters, and provider calls.
- **Events:** state transitions, approvals, grant changes, and verification.
- **User feedback:** ratings, support tickets, abandonment, and time-to-success.

Track operation counts by state/age, slow or failing steps, queue wait, provider latency, approval wait, retry/duplicate rate, `RecoveryRequired` backlog, Ready verification latency, and completion rate without manual intervention.

Portal request ID, operation ID, step ID, attempt ID, provider request ID, and service ID must be correlated. Do not put secrets/tokens into logs/traces; use references and redaction.

## 20. Guardrails and Security Must Not Become an Out-of-Band Checklist

A portal linking to a security checklist still forces developers to understand and prove every requirement manually. Policies should be enforced at operation creation, credential issuance, and provider execution.

### Automatable Guardrails

- Owner team and environment eligibility.
- Resource profile/region/data classification.
- Network exposure and ingress policies.
- Encryption, backup, retention, and tagging.
- Workload identity and secret/access bindings.
- Image provenance, vulnerability thresholds, and deployment checks.
- Production approvals and separation of duties.
- Quotas, cost limits, and destructive action confirmation.

The policy engine returns Allow/Deny/ApprovalRequired along with obligations. The orchestrator persists the policy version, enforces obligations, and revalidates before side effects. If the plan, target, or principal changes, the old decision is not implicitly valid.

The portal should explain guardrails in actionable language: "Select a private database profile" or "Request owner team approval for production access." Do not merely display a policy code or a 403 error with no guidance.

## 21. Incident 1: Portal Creates a Repository, But the Service Cannot Deploy

### Symptoms

A developer chooses a template, the portal reports success, and a repository is created. However, the pipeline lacks an environment, workload identity has not been granted, the namespace does not exist, and the service catalog lacks an owner. The developer has to open four separate tickets.

### Root Cause

- The portal only called the template service.
- There was no workflow contract connecting repository, CI, identity, namespace, and catalog.
- The template only generated code, not an operation plan.
- Teams had no single owner accountable for the outcome.
- The portal displayed success based on the response of the first step.

### Incident Resolution

1. Identify the repository and original operation/request.
2. Check which capabilities ran and which dependencies are missing.
3. Attach already-created resources to the operation to avoid duplicates.
4. Resolve the owner team and environment from the catalog.
5. Resume the workflow from the first incomplete step.
6. If approvals or policies are missing, move the operation to a waiting state.
7. Only display `Ready` after deployment and postconditions are verified.

### Recurrence Prevention

Templates must be part of a versioned golden path; the operation must encompass repository, CI, runtime, identity, catalog, and verification. The portal displays per-step progress and one composite state.

## 22. Incident 2: One Dependency Failure Causes the Developer to Recreate the Entire Service

### Symptoms

Repository, namespace, and network were created. The database provider returned quota exceeded. The developer returned to the portal and submitted from scratch. The system created a second repository, a duplicate namespace, and an additional network request.

### Root Cause

- The API did not support idempotency keys.
- The operation did not persist step results and resource references.
- Retry was implemented in the UI instead of the orchestrator.
- No distinction between transient failure and permanent failure.
- No recovery state or checkpoints.

### Recovery Approach

- Retain the old operation and mark the database step as retryable.
- Check whether the provider partially created the database.
- Reuse already-created resources based on stable references and ownership.
- Retry after quota remediation using the same idempotency context.
- Only run downstream steps once the dependency is Ready.
- If resources need cleanup, check shared consumers and destructive policies first.

### Lesson Learned

Retry is a behavior of the workflow engine. A developer can click Retry, but the platform decides which steps are re-executed and guarantees side effects are not duplicated.

## 23. Incident 3: Operation Stuck in AwaitingApproval and Nobody Knows Who Must Approve

### Symptoms

A production request remains pending for days. The developer emails and chats with multiple teams. The security team assumes the service owner must approve; the service owner sees no task; the portal shows no assignee information.

### Root Cause

- Approval policy only returned a boolean or a group name.
- No reviewer resolution based on service ownership/risk tier.
- Human tasks lacked assignee, deadline, or escalation.
- Notifications did not include the operation and deep link.
- The approver lost permissions or changed teams, and the task was not revalidated.

### Resolution

1. Retrieve the operation and approval requirements.
2. Identify the policy version, target, and reviewer eligibility.
3. Resolve the reviewer from the authoritative ownership registry.
4. Reassign the task if the previous reviewer is no longer valid.
5. Notify the assignee and workflow owner.
6. Record approval/rejection in an audited system.
7. Revalidate policy if the target, plan, or requester changes.

### Prevention

Approval is a stateful workflow step with an SLA. Overdue tasks must escalate or expire per policy; never auto-approve to make metrics look good.

## 24. Finding Bottlenecks with Value Stream Mapping

Before building more adapters, measure the actual journey and identify wait times, manual steps, and rework loops.

### Example Value Stream

| Step | Touch Time | Wait Time | Common Friction |
|---|---:|---:|---|
| Select template | 10 min | 0 | Unclear which template fits |
| Create repository | 5 min | 2 hr | Ticket to Git admin |
| Provision namespace | 10 min | 1 day | Platform team handles manually |
| Database/network | 20 min | 3 days | Two tickets unaware of dependency |
| CI/CD | 30 min | 1 day | Developer copies configuration |
| Security review | 15 min | 2 days | Missing metadata and evidence |
| Monitoring | 20 min | 1 day | Separate registration |
| Verification | 20 min | 4 hr | No composite status |

This table is illustrative only; measure using timestamps and user observation in your actual environment.

### Time Classification

- Touch time: time humans or systems spend actively working.
- Wait time: time waiting for people, approvals, queues, or providers.
- Rework time: time spent fixing errors, re-entering data, or rerunning.
- Handoff time: time spent transferring work between teams.
- Discovery time: time spent finding docs, owners, and tools.

### Prioritize by Impact

Optimize steps with high wait time, high volume, recurring errors, or heavy context switching. Do not automate a rarely used step before resolving bottlenecks affecting most developers.

## 25. Runbook for Stuck Operations

Runbooks should start from the operation ID and help operators identify the step, owner, dependencies, side effects, and next action.

### Triage Sequence

1. Open the operation timeline and identify state/age.
2. Find the first step that has not met its postconditions.
3. Identify whether the failure is validation, authorization, approval, queue, adapter, or provider.
4. Check resource dependencies and ownership.
5. Read the provider request ID and observed state to determine if side effects already happened.
6. Choose retry, wait, reassign, compensate, or recovery per policy.
7. Update the owner and ETA for the developer.
8. After fixing, reconcile dependent resources and steps.
9. Close the incident once the operation reaches `Ready` or a terminal disposition.

### Do Not Retry Blindly

Before retrying, verify idempotency and provider state. If it is unclear whether side effects occurred, switch to reconciliation. Retrying a non-idempotent create command can produce duplicate resources or increase costs.

### Runbook Metadata

Each capability needs an owner, dashboard, alert, known failure modes, retry guidance, rollback/compensation limits, provider support contacts, and escalation path.

## 26. Roadmap from Link Portal to Workflow IDP

You do not need to replace the entire system at once. Choose a developer journey with high volume, clear pain, and provider APIs capable of integration.

### Phase A — Discovery and Baseline

- Interview developers, service owners, and platform capability teams.
- Shadow the current journey from request to usable service.
- Measure wait time, touch time, handoffs, rework, and ticket volume.
- Inventory tools, APIs, data sources, owners, and provider limitations.
- Define the first golden path and definition of Ready.

**Deliverable:** Journey map, baseline metrics, owner map, and pilot scope.

### Phase B — Standardize Contracts and Catalog

- Define service ID, team reference, environment, resource reference, and operation ID.
- Standardize input schemas, capability profiles, and error codes.
- Define catalog ownership, lifecycle, and dependency metadata.
- Define approval/policy integration and audit references.
- Write API/adapter contracts and compatibility rules.

**Deliverable:** Shared data model and contracts with clear owners.

### Phase C — Orchestrate One Golden Path

- Build the operation API and state machine.
- Connect repository, CI, runtime, network/database, and observability as needed.
- Integrate approvals, credential broker, and policy guardrails.
- Add idempotency, retry, recovery, and reconciliation.
- Display progress, error owners, and next actions in the portal.
- Rehearse partial failures and provider outages.

**Deliverable:** One end-to-end self-service journey that is completable and operable.

### Phase D — Productize and Scale

- Set SLOs for operation success, latency, and recovery.
- Collect feedback after developers complete journeys.
- Fix bottlenecks driven by data, not integration count.
- Version golden paths, migrations, and deprecation.
- Expand capabilities only with clear owners, support, and contracts.
- Periodically review adoption, toil, and exceptions.

**Deliverable:** An IDP with a roadmap, product ownership, and continuous improvement.

## 27. Developer Experience: Reduce Memorization and Coordination

A good IDP reduces cognitive load. Developers state what kind of service they want to create, provide the required information, and receive understandable progress and results.

### Desired Experience

- The catalog helps select the right service type and profile.
- Safe defaults, concise forms, and validation close to the input.
- One operation ID spanning every step.
- Progress shows the running step, who it is waiting on, and why.
- Error messages clearly identify the responsible party and next action.
- Retries/recovery do not start over from scratch.
- Links to resources/dashboards/runbooks are attached to the service.
- Ownership and support routes appear right in context.
- CLI/API/portal share the same workflow contract.
- Feedback is collected after the journey and turned into an owned backlog.

### Do Not Hide Decisions That Require Humans

If data classification selection, production approval, or destructive confirmation is needed, the portal must explain why the decision is required and who has authority. The goal is to reduce manual coordination, not eliminate necessary judgment.

### Accessibility and Consistency

Keep status names consistent across portal, CLI, and notifications. Support keyboard/screen readers, stable deep links, clear wait expectations, and avoid relying solely on color to convey status.

## 28. Metrics: Measure Outcomes and Coordination Cost

Do not use number of links, integrations, or forms as success metrics. Measure whether developers get their work done and whether the platform reduces coordination.

| Metric | How to Measure | Meaning |
|---|---|---|
| Time to first usable service | From request to verified Ready | Speed to value |
| Golden path completion rate | Ready operations / valid operations | Completion capability |
| Manual handoffs per journey | Interventions needed outside workflow | Coordination cost |
| Ticket volume per service | Manual tickets to create/change service | Remaining toil |
| Context switches | Tools/teams developer must switch between | Cognitive load |
| Wait time by step | Wait timestamps by dependency | Bottlenecks |
| First-pass success | Journeys completed without rework | Quality of defaults/contracts |
| Recovery time | From failure to resume/Ready | Recoverability |
| Approval lead time | From approval request to decision | Human workflow efficiency |
| Policy exception rate | Percentage of journeys needing overrides | Quality of golden paths/guardrails |
| Orphan operation count | Operations without owner or stale | Orchestration health |
| Developer satisfaction | Per-journey/task feedback | User perception |
| Platform toil | Platform team manual ops hours | Scalability |

### Metric Segmentation

Break down by service type, team, environment, capability, and template version. A platform-wide average can hide a golden path that consistently fails for a specific group of developers.

### Avoid Perverse Optimization

- Inflating completion by marking Ready early reduces trust.
- Reducing approval time by skipping appropriate reviews increases risk.
- Reducing tickets by forcing developers to fix things themselves shifts toil rather than removing it.
- Driving adoption by forcing every service into an ill-fitting template increases workarounds.

## 29. Anti-Patterns and Maturity Signals

| Anti-Pattern | Symptom | How to Transform |
|---|---|---|
| Link farm | Developers open multiple systems manually | Build journey orchestration |
| Form wrapper | One form calls one provider API | Accept intent and create an operation |
| Human glue | Slack/email coordinates each step | Workflow tasks, owners, and escalation |
| Fake status | Request accepted shown as Ready | Reconcile observed state |
| Giant portal | UI holds logic for every provider | Separate API/orchestrator/adapters |
| Template-only | Repo exists but lacks runtime/ops | Golden path from create to operate |
| Ticket automation | Tickets auto-created but every step still waits manually | Automate capabilities and place approvals appropriately |
| Hidden coupling | Steps use uncontracted names/IDs | Stable references and schemas |
| Retry button only | Users must resubmit from scratch | Idempotent step retry/recovery |
| No owner | Operation stuck with no one accountable | Workflow/capability owners |
| Vanity metrics | Counting page views and link clicks | Measure time-to-success and coordination cost |
| One-size-fits-all | Every service forced onto same profile | Archetype golden paths and controlled exceptions |

### Maturity Progression

1. **Discoverability:** catalog and docs help find the right tools.
2. **Repeatability:** templates/defaults standardize part of the work.
3. **Self-service capability:** APIs execute standalone tasks.
4. **Orchestrated journey:** multiple capabilities orchestrated through an operation.
5. **Productized platform:** clear owners, SLOs, support, feedback, lifecycle, and roadmap.
6. **Continuous improvement:** metrics and user research continuously improve outcomes.

These levels are a reference roadmap, not a certification. A platform may have strong orchestration on one journey while still at discoverability on another.

## 30. Acceptance Checklist: Developers No Longer Coordinate Every Step Manually

- [ ] Journey map exists from intent to usable service and lifecycle.
- [ ] Link portal, developer portal, self-service frontend, and IDP workflow are clearly distinguished.
- [ ] Each golden path has an outcome, owner, support model, and definition of Ready.
- [ ] Service catalog has stable IDs, owner/team, lifecycle, dependencies, and operational metadata.
- [ ] Input schemas, defaults, validation, and capability profiles are versioned.
- [ ] Self-service API accepts high-level intent and returns an operation reference.
- [ ] Portal, CLI, and API share the same workflow contract.
- [ ] Orchestrator manages dependency graphs, step attempts, and operation state.
- [ ] State transitions have guards; clients cannot set Ready themselves.
- [ ] Policy/approval lives inside the journey with reviewers, expiry, and revalidation.
- [ ] Human tasks have assignees, deadlines, escalation, context, and audit.
- [ ] Each step has a capability owner, pre/postconditions, timeout, and error contract.
- [ ] Dependencies have stable references, ownership, and shared-resource semantics.
- [ ] Retries are idempotent; partial failures have checkpoints and recovery paths.
- [ ] Compensation does not delete shared resources or cause unintended side effects.
- [ ] Reconciliation compares desired and observed states.
- [ ] Created, Configured, Healthy, and Ready are clearly distinguished.
- [ ] Error messages include reason, retryability, owner, and next action.
- [ ] Developers know who an operation is waiting on and how to escalate.
- [ ] Correlation connects request, operation, step, attempt, and provider request.
- [ ] Dashboards track queue, approval, failure, recovery, and Ready latency.
- [ ] Security guardrails are enforced at API/orchestrator/provider boundaries.
- [ ] Credentials/secrets do not appear in portal forms, queues, or logs.
- [ ] Runbooks exist for stuck operations, provider outages, and partial failures.
- [ ] One workflow owner is accountable for the end-to-end outcome.
- [ ] Templates/golden paths have versioning, migration, and deprecation policies.
- [ ] Metrics track time-to-first-success, handoffs, tickets, rework, and satisfaction.
- [ ] Developer feedback enters an owned, prioritized backlog.
- [ ] A roadmap exists to migrate from a link portal prioritizing high-impact journeys.
- [ ] Ready is declared only after postconditions and evidence are verified.

### Conclusion

**A platform that aggregates links while users still coordinate every step manually** is a sign the IDP has only solved discovery, not the self-service journey. Developers still have to understand dependencies, open tickets, locate approvers, track multiple statuses, and handle partial failures themselves. A portal can be a good entryway, but coordination must be turned into workflows with clear contracts, owners, and state.

A truly useful IDP combines **a context-rich service catalog, versioned golden paths, intent-driven APIs, orchestration, dependency graphs, policies/approvals, an operation state machine, idempotent recovery, reconciliation, observability, and product metrics**. When the platform takes responsibility for orchestrating from request to Ready, developers can focus on their products, and the platform team can measure, support, and improve the entire experience rather than merely maintaining a collection of links.
