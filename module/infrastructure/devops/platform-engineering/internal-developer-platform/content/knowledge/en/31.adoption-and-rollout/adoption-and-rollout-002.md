# Collaborating with Pilot Groups to Build a Minimal Platform Version

## 1. Why Co-Build with a Pilot Group?

An **Internal Developer Platform (IDP)** is an internal product that enables developers to self-create services, provision resources, and deploy through **golden paths**. An IDP may comprise a service catalog, templates, self-service APIs, workflow automation, policy guardrails, runtime provisioning, observability, and operational support. However, the platform team cannot guess every detail of how development teams work, the exceptions they handle, and why they choose current workarounds.

Pilot groups help test those assumptions in real work. They do not merely test UI screens or file bugs; they co-define the problem with the platform team, clarify the journey, test prototypes, give feedback on defaults, and confirm whether the minimal version gets the job done.

For example, a platform team plans to build a template for creating HTTP services. During a workshop, developers may reveal that the hardest part is not creating the repo, but requesting workload identity, waiting on a namespace, configuring secrets, and finding the right logs after deployment. Demoing only a template generator optimizes one step while leaving the journey broken. Co-building identifies which steps the MVP must connect so developers get a usable service.

The lesson **"Collaborating with Pilot Groups to Build a Minimal Platform Version"** belongs to the **Adoption and Rollout** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. It focuses on the partnership between the platform team and design partners, joint decision-making, building an MVP around real demand, running pilots, and turning feedback into verifiable improvements.

After this lesson, readers will be able to:

1. Distinguish design partner, pilot user, stakeholder, capability owner, and product decision maker.
2. Establish a working agreement, goals, decision rights, and time commitments.
3. Run workshops to understand existing workflows and test assumptions.
4. Co-design an MVP with clear scope, exclusions, and definition of done.
5. Translate developer needs into an actionable backlog and acceptance criteria.
6. Use prototypes to validate the experience before investing in full implementation.
7. Build, test, and operate the MVP alongside the pilot group.
8. Collect feedback, resolve disagreements, and manage scope changes.
9. Measure pilot outcomes and decide whether to expand, iterate, or stop.

> **Principle:** Design partners share responsibility for discovering and validating the problem; the platform team owns architecture, security, operations, and technical quality. Effective collaboration requires clear decision rights, candid feedback, and an observable outcome.

## 2. Who Are Design Partners and What Do They Contribute?

A design partner is a team or group of developers working alongside the platform team during discovery, design, and validation of a capability. They represent real work and engage deeply enough to give experience-based feedback rather than generic wishes.

### 2.1. How Design Partners Differ from Pilot Users

| Role | Timing of involvement | Key contribution |
| --- | --- | --- |
| Stakeholder | Discovery through governance | Goals, constraints, funding, risk |
| Design partner | Discovery and design | Workflows, pain points, prototype feedback, trade-offs |
| Pilot user | Once MVP is ready enough | Uses journey in real work, reports outcomes |
| Champion | During and after pilot | Shares practices, helps peers, gives feedback |
| Capability owner | Continuous | APIs, integrations, capability reliability |
| Journey owner | Continuous | End-to-end outcome and developer experience |
| Platform product owner | Continuous | Scope, priority, roadmap, and product decisions |

A team can act as both design partner and pilot user, though the expectations differ. Design partners engage early while the solution is still fluid; pilot users need an experience stable enough to complete real work.

### 2.2. Selecting Partners for Representation

Do not pick only friendly teams or close relationships with the platform team. Include:
- A team with frequent demand and clear pain.
- A team with a relatively typical workflow.
- A team with a distinct technical profile still inside MVP scope.
- Developers across experience levels.
- A tech lead who understands constraints and can allocate time.

### 2.3. Avoid Picking Partners Just to Rubber-Stamp Pre-Made Decisions

If the solution is predetermined and contrary feedback is ignored, design partnership becomes an exercise in seeking endorsement. Clarify what remains open for co-design versus non-negotiable constraints.

### 2.4. Do Not Ask Partners to Do the Platform Team's Job

Partners share workflows, inspect prototypes, try the journey, and give feedback. They are not responsible for writing integrations, operating the production platform, or supporting other teams unless explicitly agreed.

## 3. Selecting a Pilot Group Capable of Genuine Collaboration

A smaller number of partners enables deeper learning, yet the cohort must be representative enough to avoid optimizing for a single team.

### 3.1. Selection Criteria

| Criterion | Question to answer |
| --- | --- |
| Demand | Does the team have relevant upcoming work? |
| Pain | Are there recurring issues and evidence? |
| Representation | Does the workflow represent the target audience? |
| Availability | Can developers dedicate time to workshops and piloting? |
| Ownership | Are a tech lead and service owner engaged? |
| Safety | Are staging/test workloads available for safe trials? |
| Feedback | Can the team give specific, timely feedback? |
| Commitment | Will managers/sponsors protect participation time? |

### 3.2. Balancing Diversity

A pilot might include two or three teams, but avoid cramming too many runtimes, cloud accounts, and approval models into the first MVP. Choose enough variation to test reusability while documenting unsupported variants clearly.

### 3.3. Assessing Partner Readiness

A partner should have:
- A real use case within the pilot window.
- An accountable service owner.
- Test environment access.
- Participants for workshops and usability sessions.
- Ability to provide baseline or current workflows.
- An escalation channel when blockers arise.

If a team lacks immediate demand, they can be stakeholders for a later phase rather than partners in this pilot.

### 3.4. Avoiding Selection Bias

Choosing only Kubernetes experts who read YAML effortlessly makes the MVP seem easier than it really is. Include users who need the journey without wanting to manage every infrastructure detail.

## 4. Establishing a Working Agreement Before Co-Building

A short working agreement prevents misunderstandings around scope, time, decision rights, and data collection.

### 4.1. Items to Align On

- Goals and problem statement.
- In-scope journey or capability.
- What the MVP does not support.
- Partner and platform team contacts.
- Schedule for workshops, prototype reviews, and pilot.
- How feedback is submitted and response times.
- Decision rights on product scope, architecture, and risk.
- Telemetry data collected.
- Support hours and escalation.
- Stop conditions and fallback workflows.
- How pilot results will be published.

### 4.2. Decision Rights

| Decision | Primary accountable party | Partner involvement |
| --- | --- | --- |
| Problem and user outcome | Platform product/journey owner | Co-validate |
| Current workflow | Developer/team lead | Provide and verify |
| MVP scope/priority | Product owner | Contribute trade-offs |
| Architecture/security | Platform/security owners | Surface constraints and review impact |
| UX/defaults | Product/design owner | Test and provide feedback |
| Acceptance criteria | Journey owner + capability owner | Confirm usability |
| Pilot readiness | Platform operations/security | Partner confirms workflow fit |
| Expand/stop | Product sponsor and platform owner | Provide evidence and recommendation |

Partners have the right to challenge and propose, but do not by default override security, compliance, or platform reliability controls.

### 4.3. Realistic Time Commitments

Do not pull developers into every meeting. Agree on something like:
- One discovery workshop.
- One or two prototype sessions.
- One kickoff session.
- A defined window using the MVP in real work.
- One weekly feedback review.
- One end-of-pilot retrospective.

Time must be visible to and protected by managers; otherwise pilot work slips behind everyday delivery.

### 4.4. Keeping a Decision Log

Every major decision should record date, context, options, decision maker, rationale, and impact. A decision log helps new partners understand why an option is unsupported and avoids re-litigating settled debates.

## 5. Discovering Workflows Together with Partners

A discovery workshop must surface real work, not turn into a feature brainstorm.

### 5.1. Pre-Workshop Preparation

Ask partners to bring a recent example:
- A repository/service created.
- A ticket or request filed.
- Pipeline runs and past errors.
- Common configuration files or scripts.
- Handoffs with platform/security/network teams.
- Wait times and workarounds.

Do not request secrets, customer data, or production payloads. Sanitized examples work fine.

### 5.2. Discovery Questions

- What trigger starts the team's work?
- What final result does the developer need?
- In what order do steps happen?
- Which steps are self-serve, and which need approval?
- Who or which system do they wait on?
- What information do they enter repeatedly?
- What breaks easily or causes rework?
- How do they verify success?
- Who do they contact when errors happen?
- If a step were skipped, what risk would emerge?

### 5.3. Mapping the Current Workflow

Map each step, actor, system, input, output, wait time, failure mode, and evidence. Do not collapse "platform team handles it" into a single box; surface actual queues and ownership.

### 5.4. Separating Pain from Solution Requests

When a developer says "we need a restart button," the real pain may be lacking visibility into operation status. Probe the scenario and desired outcome before logging a feature into the backlog.

### 5.5. Finding the Common Path and Variants

Mark:
- Steps shared across teams.
- Steps specific to one profile.
- Mandatory approvals.
- Security/compliance constraints.
- Unsupported workarounds.
- Differences solvable via configuration.

This forms the basis for selecting defaults and extension points.

## 6. Co-Design Workshop: From Pain to Outcome

After understanding the as-is state, co-design the target journey and examine trade-offs.

### 6.1. Start from the Outcome

Example: "Developers have a running staging service with an owner, CI pipeline, workload identity, and default telemetry." Do not start with a list of screens to build.

### 6.2. Drawing the Future-State Journey

~~~mermaid
flowchart LR
    Need["Need a service"] --> Choose["Choose supported profile"]
    Choose --> Inputs["Enter minimal inputs"]
    Inputs --> Validate["Validate identity and policy"]
    Validate --> Create["Create repo and catalog entry"]
    Create --> Provision["Provision staging runtime"]
    Provision --> Deploy["Deploy first version"]
    Deploy --> Operate["Find endpoint, logs and runbook"]
    Operate --> Outcome["Service usable by its team"]
~~~

### 6.3. Identifying Handoffs to Keep

Not every handoff should be automated away. Production approvals, data classification, or network exceptions may require human approvers. The goal is making handoffs explicit, accurately owned, and status-tracked without dropping controls.

### 6.4. Prioritizing by Pain and Value

Identify with partners:
- Which step causes the most delay?
- Which step repeats across teams?
- Which step fails most often?
- Which step carries high risk?
- Which step pulls the platform team into low-value work?
- Which step can become self-service via a stable API?

### 6.5. Using a Trade-Off Canvas

For each proposal, record:
- User benefit.
- Operational cost.
- Security/compliance impact.
- Cross-team reuse.
- Complexity.
- Reversibility.
- Evidence needed to decide.

Partners evaluate benefit and workflow fit; platform and security owners evaluate feasibility and risk.

## 7. Defining the MVP: Good Enough for Real Work

An MVP is the smallest version capable of validating a product hypothesis in real contexts. It is neither a fake demo nor a platform stripped of safety controls.

### 7.1. The MVP Must Deliver a Complete Outcome

For service creation, an MVP could include:
- Selecting a supported service profile.
- Entering service name, owner, and repository.
- Validating identity, naming, and policy.
- Creating a repo from a template.
- Registering in the catalog.
- Provisioning a staging namespace and workload identity.
- Running the first deployment.
- Displaying endpoint, logs, metrics, and runbook.

### 7.2. Classifying Scope

| Category | Meaning | Example |
| --- | --- | --- |
| Must have | Required for outcome and safety baseline | Owner, identity, deployment, status |
| Should have | Improves usability or reduces support | Example project, guided errors |
| Could have | Helpful but does not block pilot | Multiple runtime profiles |
| Won't have now | Deliberately excluded from MVP | Multi-region production deployment |

### 7.3. MVP Does Not Mean Everything Is Manual

A manual step can be acceptable during a pilot if it has an owner, SLA, status, and fallback. However, record manual interventions explicitly so you do not claim self-service when the platform team is still doing most of the work.

### 7.4. Non-Negotiable Safety Baseline

Depending on the journey, the MVP still needs:
- Authentication and authorization.
- Tenant/service ownership.
- Secrets handling.
- Audit and correlation.
- Quotas/resource limits.
- Policy checks.
- Idempotency and retry semantics.
- Cleanup/TTL.
- Support and incident paths.

### 7.5. Scope Must State Clear Exclusions

Specify supported runtimes, regions, environments, resource classes, team eligibility, and unsupported cases. Exclusions tell partners when to use another workflow and prevent expectations that the MVP handles everything.

## 8. Turning Needs into an Actionable Backlog

The backlog should reflect developer outcomes and acceptance criteria, not just platform team component tasks.

### 8.1. User Story

Example:

"As a developer on an authorized team, I want to create a service from a supported profile so that I have a repository, catalog entry, and staging deployment ready without filing separate provisioning tickets."

### 8.2. Acceptance Criteria

- Caller is verified and authorized for the team/service.
- Service name and profile are validated.
- Required metadata is resolved from registries.
- Repository is created idempotently.
- Catalog entity links the correct owner.
- Namespace and workload identity are provisioned per policy.
- Operation status is queryable.
- First deployment meets health criteria.
- Endpoint and runbook are displayed.
- Failures include a correlation ID and recovery path.
- Cleanup operates according to lifecycle/TTL.

### 8.3. Writing Stories as Vertical Slices

Each story should bring the developer closer to the outcome. Avoid splitting the backlog strictly into "API team," "UI team," and "Kubernetes team" tickets without end-to-end acceptance.

### 8.4. Definition of Ready

An item is ready when:
- User and problem are clear.
- Scope and exclusions are defined.
- Dependencies have owners.
- Security/architecture constraints are understood.
- Acceptance criteria are testable.
- Test data/environment exist.
- Product owner has prioritized it.

### 8.5. Definition of Done

Done should include:
- Behavior works.
- Tests and policy checks pass.
- Telemetry and audit are present.
- Docs and support path are updated.
- Error/retry/cancel paths are verified.
- Partner can complete the task.
- Known limitations are documented.

## 9. Prioritizing the Backlog When Partners Have Many Needs

Design partners often surface many pains at once. The platform team must listen without turning every request into an MVP requirement.

### 9.1. Backlog Categories

- Blocker: prevents journey completion or introduces risk.
- Core outcome: directly creates the outcome under validation.
- Friction reduction: cuts steps or improves clarity.
- Reuse enabler: extends capability across multiple teams.
- Future variant: use case outside current scope.
- One-off request: specialized need without reuse evidence.

### 9.2. How to Decide

Evaluate value, frequency, severity, reach, cost, risk, and reversibility. Record why items are accepted, deferred, or rejected. If a request serves a single team due to regulatory necessity, it may still be mandatory.

### 9.3. Avoid Letting the Largest Partner Hijack the Roadmap

A team with higher headcount or an influential sponsor does not automatically deserve higher priority. Apply shared criteria and communicate trade-offs openly.

### 9.4. Reserve Capacity for Reliability

Do not dedicate 100% of sprints to new features. Reserve capacity for:
- Bug fixing.
- Operational hardening.
- Security updates.
- Observability.
- Documentation.
- Support and feedback triage.

### 9.5. Revisit Backlog Based on Evidence

When the pilot reveals different pains than hypothesized, update priorities. A backlog is a current model of demand, not an immutable contract.

## 10. Prototyping to Validate Before Full Implementation

Prototypes let partners react to flows, labels, terminology, defaults, and error states before heavy investment in production integrations.

### 10.1. Prototype Fidelity Levels

| Level | Purpose | Example |
| --- | --- | --- |
| Paper/flow | Validate sequence and mental model | Journey map, wireframes |
| Clickable | Validate navigation and comprehension | Portal mockup |
| API stub | Validate contract and error semantics | Mock self-service endpoint |
| Thin technical slice | Validate high-risk integration | Create repo and catalog entry |
| End-to-end MVP | Validate real outcome | Repo → namespace → deployment |

### 10.2. Prototypes Must Include Failure States

Do not demo only the happy path. Show partners:
- Permission denied.
- Invalid input.
- Quota exhausted.
- Provider unavailable.
- Operation pending.
- Retry/cancel.
- Partial failure.
- Cleanup.

### 10.3. Review Questions

- Do you understand what happens next?
- Which input don't you know where to find?
- Are these defaults safe and suitable?
- Can you tell which resources will be created?
- When a request fails, do you know what to do?
- Can you find the owner/support on your own?
- Does anything make you hesitate to trust this action?

### 10.4. Prototypes Do Not Prove Reliability

Mockups or API stubs can validate comprehension and contract fit. They do not prove provider integrations, isolation, idempotency, or operational readiness. Separate technical validation is required.

## 11. MVP Architecture: Minimal Yet Bounded Properly

An MVP should reuse existing capabilities and avoid premature generic frameworks before evidence warrants them. Yet its architecture must be safe enough for real pilot workflows.

### 11.1. Reference Diagram

~~~mermaid
flowchart TD
    Dev["Pilot developers"] --> Portal["Portal / CLI"]
    Portal --> API["Self-service API"]
    API --> Auth["Identity and authorization"]
    Auth --> Catalog["Service catalog"]
    Auth --> Policy["Policy and quota checks"]
    API --> Ops["Operation store and queue"]
    Ops --> Worker["Workflow worker"]
    Worker --> SCM["Source control"]
    Worker --> Runtime["Staging runtime"]
    Worker --> Observe["Observability setup"]
    Catalog --> View["Developer status view"]
    Ops --> View
    Runtime --> View
~~~

### 11.2. Choosing Technology by Constraints

Prioritize:
- Stable API contracts.
- Workflows with status and idempotency.
- Registries with clear ownership.
- Scoped provider adapters.
- Policy evaluation before side effects.
- Correlated observability.
- Deployment paths already understood by operations.

Do not pick new technology just to make the MVP look exciting.

### 11.3. Avoid Premature Abstraction

If the pilot only needs one HTTP service template on one runtime, do not build a generalized template marketplace or complex plugin SDK upfront. Still, keep interfaces and versioning clean enough to expand later.

### 11.4. Manual Steps Can Sit Behind an API

During a pilot, an approval or provisioning step can be executed by an operator as long as there is a workflow record, owner, audit, and status. This lets you validate the journey before automating everything. Never hide manual steps from metrics.

### 11.5. Design for Replacement

Separate interfaces from implementations for capabilities likely to swap providers. Keep stable IDs, metadata contracts, and operation lifecycles so the MVP does not become a dead end.

## 12. Shared Responsibilities and Cross-Functional Execution

An MVP may span portal, identity, catalog, CI, Kubernetes, security, and observability. Every capability needs an owner and commitment.

### 12.1. Responsibility Map

| Workstream | Owner | Output |
| --- | --- | --- |
| Journey/product | Product/journey owner | Scope, outcome, priority |
| Developer research | Design partner + researcher | Workflow evidence |
| Portal/UX | Developer experience team | Flow, copy, status |
| Catalog/metadata | Catalog owner | Service registration |
| Identity/policy | Security/platform identity | AuthZ, ownership, guardrails |
| Provisioning | Platform runtime team | Namespace/resources |
| CI/CD | Developer tooling team | Build/deploy |
| Observability | Runtime/telemetry owner | Logs, metrics, runbook |
| Operations | Platform SRE | SLO, runbook, support |

### 12.2. Dependency Contracts

Every dependency needs:
- API/interface and version.
- Inputs/outputs.
- Error semantics.
- Timeout/retry behavior.
- Ownership.
- SLO/support expectation.
- Security scope.
- Test environment.

### 12.3. Weekly Integration

Integrate early and often to uncover cross-team issues. Do not wait until the end of the sprint to wire together portal, API, providers, and runtime.

### 12.4. Escalation and Conflict Resolution

The journey owner coordinates cross-capability issues. Security/platform authorities hold veto power over unsafe changes. The product owner resolves scope/value trade-offs. When partners and the platform team disagree, document the decision, evidence, and accountable party.

## 13. Shared Working Cadence During MVP Construction

Effective collaboration needs a cadence fast enough for rapid feedback without drowning developers in meetings.

### 13.1. Suggested Cadence

| Activity | Frequency | Purpose | Participants |
| --- | --- | --- | --- |
| Product sync | Weekly | Scope, priority, risks, decisions | Product/journey owner, tech lead |
| Design review | By milestone | UX, workflow, defaults | Design partners, platform team |
| Technical integration | 2–3 times/week during build | Connect capabilities and resolve contracts | Capability owners |
| Demo | End of each iteration | Show real behavior | Partners, sponsors, platform |
| Feedback triage | Weekly | Categorize and decide on feedback | Journey owner, partner reps |
| Pilot health review | Daily or weekly | SLOs, failures, support, guardrails | Platform operations, journey owner |
| Retrospective | End of pilot | Lessons and next decision | All involved groups |

Adjust cadence to pilot duration and risk level. Daily meetings are unnecessary once workflows stabilize.

### 13.2. Demo Workflows, Not Just Components

Instead of demoing a finished API, walk a developer from trigger to outcome. Individual capabilities may work while the integration fails; end-to-end demos expose issues early.

### 13.3. Asynchronous Collaboration

Use decision logs, prototype links, short recordings, and issue trackers so partners can respond outside meetings. Every question needs an owner and response deadline; do not let chat become the sole record of decisions.

### 13.4. Timebox Discovery and Build

If a major assumption is unclear, run a timeboxed spike or prototype. When the timebox ends, document evidence and decide to proceed, adjust scope, or stop. Do not let research drag indefinitely without a decision.

## 14. Technical Spikes and Early Risk Validation

Before building the full MVP, verify dependencies most likely to break the journey.

### 14.1. Choosing Spikes by Risk

Examples:
- Can repositories be created idempotently via the source-control API?
- Does the identity provider issue namespace-scoped workload identities?
- Does the catalog have an API for registering services and owners?
- Can the provider provision a namespace within the target duration?
- Can CI deploy artifacts to staging without long-lived credentials?
- Can operation status be traced across a correlation ID?

### 14.2. Spikes Need a Question and Exit Criteria

A spike should specify:
- Assumption to verify.
- How it will be tested.
- Observed results.
- Remaining risk.
- Decision unlocked.
- Owner and deadline.

Do not use spikes to quietly start building a large framework.

### 14.3. Prototype Contracts Before Integration

If different teams build the portal, API, and workflow workers, align on requests/responses, error models, idempotency, status transitions, and correlation upfront. Contract tests enable early integration without waiting for full implementations.

### 14.4. Testing Failure Modes

Every integration should test:
- Timeouts.
- Duplicate requests.
- Partial success.
- Permission denied.
- Rate limits.
- Provider unavailable.
- Cancellation.
- Retries after process restarts.

### 14.5. Stop Spikes When Assumptions Fail

If a provider API lacks a required operation or identity boundaries cannot be enforced, record it early and adjust the MVP. Do not press on merely because code has already been written.

## 15. Designing Contracts and Status for the MVP

Developers need to know where their request stands, what was created, and what to do next.

### 15.1. Operation Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> VALIDATING
    VALIDATING --> REJECTED
    VALIDATING --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> CANCELLING
    CANCELLING --> CANCELLED
    FAILED --> RETRYABLE
    RETRYABLE --> QUEUED
    SUCCEEDED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
~~~

State names may vary, but you must distinguish requests rejected before side effects from workflows that fail after partially creating resources.

### 15.2. Illustrative Request Contract

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <verified-token>
Idempotency-Key: checkout-api-staging-001
Content-Type: application/json

{
  "serviceName": "checkout-api",
  "template": "http-service",
  "environment": "staging",
  "repository": {
    "visibility": "internal"
  }
}
~~~

The backend resolves tenant, owner, cost center, and policy context from authorities. Clients must not self-declare reserved ownership fields.

### 15.3. Illustrative Response

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-710

{
  "operationId": "op-710",
  "status": "QUEUED",
  "serviceId": "checkout/checkout-api",
  "nextAction": "watch-operation",
  "supportRef": "journey-create-service"
}
~~~

A `202` only means the operation was accepted and durably persisted; it does not mean the service is ready.

### 15.4. Error Model

Errors should carry a stable code, clear message, retryability flag, correlation ID, and suggested action. For instance, quota exhausted differs from permission denied; provider timeout differs from invalid input. Never force developers to read stack traces to understand failures.

### 15.5. Compatibility

Version APIs, templates, and metadata schemas. Partners need to know when contracts change and how to migrate. An MVP must not create a new service whose pipeline breaks the very next day due to a template update.

## 16. Protecting Pilot Group Data and Permissions

Even when piloting in staging, identity, secrets, and resource ownership must be handled seriously.

### 16.1. Access Model

- Each partner uses individual identities or provisioned workload identities.
- Scope strictly to authorized tenants/teams/resources.
- Do not share admin credentials across pilot participants.
- Audit operator actions.
- Time-bound and approve support access when needed.
- Revoke permissions when partners leave the pilot.

### 16.2. Test Data and Privacy

Use synthetic or sanitized data. Do not copy customer data into test environments just to make demos look like production. Telemetry and feedback must follow data minimization.

### 16.3. Secrets

Retrieve secrets from secret managers or workload identity. Never embed tokens in template repositories, issue comments, screenshots, or logs. Verify secret scanning and rotation paths.

### 16.4. Tenant Isolation

Partners may only view operations and resources within their scope. Test using another tenant's identity; do not rely solely on portal UI filters to hide data.

### 16.5. Scope-Appropriate Security Review

The MVP does not need every certification of a full platform, yet it must satisfy controls required for the pilot workload class. If data classification or threat models are unclear, keep sensitive data out of the pilot.

## 17. Quality Strategy for the MVP

A small MVP still needs a risk-based quality strategy. Testing must not only prove the happy path, but demonstrate that workflows recover safely.

### 17.1. Test Layers

| Layer | Purpose | Example |
| --- | --- | --- |
| Unit | Business rules | Naming, validation, state transitions |
| Contract | Compatibility | Portal/API/catalog/provider adapters |
| Integration | Dependency behavior | Source control, identity, Kubernetes |
| End-to-end | Journey outcome | Repo through healthy staging deployment |
| Security | Authorization/isolation | Cross-tenant access, secret handling |
| Resilience | Recovery | Timeouts, retries, duplicates, partial failure |
| Usability | Comprehension | Developer completes task unguided |
| Operational | Supportability | Alerts, logs, runbooks, rollback |

### 17.2. Testing with Partner Scenarios

Use sanitized versions of real repositories and pipelines. Test teams whose conventions differ from default templates to verify whether extension points suffice.

### 17.3. Idempotency and Partial Failure

If repo creation succeeds while namespace provisioning fails, retrying must not create a second repo. Workflows need checkpoints, compensation, or partial states for operators to handle.

### 17.4. Developer-Involved Acceptance Tests

A test only passes when target developers reach the definition of done. Do not let platform engineers click through on their behalf and declare the journey self-service.

### 17.5. Quality Gates

Do not open the pilot if any of these remain:
- Cross-tenant access defect.
- Secret exposure.
- Unsafe resource cleanup.
- Inability to observe operation status.
- Missing owner/on-call.
- Critical failure lacking a recovery path.

## 18. Preparing Pilot Operations and Support

Once developers use the MVP in real work, the platform team must be able to detect and resolve issues.

### 18.1. Pilot Runbook

The runbook should cover:
- Journey scope and eligibility.
- Architecture/dependency map.
- Operation states and common error codes.
- How to look up correlation IDs.
- Retry/cancel/reconcile procedures.
- Provider/identity escalation.
- Partial resource cleanup.
- Security incident path.
- Stop/pause procedure.
- Contacts/on-call.

### 18.2. Support Channels

Provide one clear channel and triage categories:
- How-to question.
- Bug.
- Provisioning incident.
- Access/policy denial.
- Feature request.
- Dependency outage.

Every issue needs an owner and status. Do not force partners to DM multiple engineers to find help.

### 18.3. Support Hours and Expectations

Publish support hours, target response times, and after-hours handling. Do not promise 24/7 support on an MVP without an accompanying rotation and monitoring.

### 18.4. Observability

Track:
- API requests/errors/latency.
- Operation duration and state age.
- Queue wait.
- Provider errors/throttling.
- Provisioned resources.
- Deployment health.
- Cleanup failures.
- Manual interventions.
- Tenant attribution.

Dashboards must separate platform failures from user input or policy rejections.

### 18.5. Incident Communications

If the pilot impacts delivery, communicate scope, workaround, next update, and owner clearly. Afterward, share root causes and action items with partners.

## 19. Onboarding the Pilot Group to the MVP

Onboarding should help developers understand the journey and permissions without turning into a lengthy training course.

### 19.1. Onboarding Pack

- Problem statement and pilot goals.
- Eligibility criteria.
- Quickstart.
- Example repository.
- Supported templates/runtimes.
- Required inputs and defaults.
- Resource lifecycle and cost.
- Status/error guide.
- Security/secret handling.
- Support and escalation.
- Known limitations.
- Feedback form or issue template.

### 19.2. Guided First Run

You can pair on the first run to verify setup, while logging every part needing assistance. Then ask partners to perform the next run independently to test true self-service.

### 19.3. Checking Understanding

Ask developers:
- Where is the service registered?
- Who is the owner?
- Which environment were resources created in?
- How do you check operation status?
- How do you locate endpoints/logs?
- How do you cancel or request help?
- When are resources cleaned up?

If they cannot answer, UX or docs need improvement.

### 19.4. Avoid Substituting Training for Usability

If developers need coaching every single time, the journey may lack intuition or sound defaults. Training should reinforce adoption, not mask product friction.

## 20. Feedback Loop: Turning Feedback into Accountable Changes

Feedback only creates value when captured, triaged, decided, and closed back with the submitter.

### 20.1. Feedback Sources

- Observations during usability sessions.
- Pilot issue tracker.
- Support tickets.
- Journey analytics.
- Short surveys.
- Retrospectives.
- Incidents/postmortems.
- Reviews from capability owners.

### 20.2. Feedback Record

A record should include:
- Submitter or persona (per privacy rules).
- Team/cohort.
- Journey/step.
- Expected behavior.
- Actual behavior.
- Impact/frequency.
- Evidence: events, sanitized screenshots, log references.
- Suggested improvement.
- Owner and disposition.

### 20.3. Triage Categories

- Bug: behavior diverges from contract.
- Usability: hard for users to understand/find.
- Missing capability: unsupported in journey.
- Policy denial: invalid or unauthorized request.
- Dependency issue: upstream/downstream error.
- Documentation gap: missing or inaccurate info.
- Operational gap: missing alert/runbook/support.
- Product mismatch: journey does not solve the job.

### 20.4. Disposition

Every feedback item needs an outcome:
- Fix in current MVP.
- Schedule for next iteration.
- Add to future variant.
- Document limitation.
- Reject with rationale.
- Need more evidence.

### 20.5. Close the Loop

Inform submitters how their issue was resolved. Do not promise every request will be built. Transparency preserves trust even when the answer is "not yet."

## 21. Measuring Collaboration and MVP Outcomes

Measure not only platform usage, but also co-building quality and partner outcomes.

### 21.1. Collaboration Metrics

- Partner attendance at committed checkpoints.
- Time from feedback to disposition.
- Decisions blocked waiting on an owner.
- Share of issues with evidence and owners.
- Rework due to unclear requirements.
- Cohort representativeness against target users.

### 21.2. Product Outcome Metrics

- Journey completion rate.
- Time-to-first-usable-service.
- Self-service completion.
- Repeat usage.
- Manual handoff count.
- First-time success.
- Developer satisfaction/confidence.
- Support requests per journey.

### 21.3. Platform Quality Metrics

- Provisioning success and latency.
- API error rate.
- Queue wait.
- Deployment health.
- Resource drift.
- Cleanup success.
- Policy/ownership completeness.
- Incident and on-call load.

### 21.4. Guardrails

- Zero cross-tenant data access.
- Zero leaked secrets.
- Zero unmanaged/orphan resources created.
- Cost stays within pilot budget.
- Shared platform SLO unaffected beyond thresholds.
- Sustainable support load.
- Policy controls remain enforced.

### 21.5. Do Not Turn Collaboration Metrics into KPIs Pressuring Partners

Partners should not face personal performance evaluations based on feedback volume or pilot hours. Metrics exist to improve collaboration and the product, not incentivize distorted reporting.

## 22. Resolving Disagreements and Out-of-Scope Requests

During co-building, partners may request custom workflows, the platform team may push back on maintenance costs, or security owners may demand extra controls. Resolve disagreements via evidence and authority.

### 22.1. Types of Disagreement

- Problem disagreement: two sides understand the pain differently.
- Workflow disagreement: teams perform the same task differently.
- Product trade-off: an option improves usability at higher complexity.
- Architecture constraint: a dependency cannot support the requirement.
- Security/compliance constraint: mandatory requirement cannot be waived.
- Priority conflict: multiple needs compete for capacity.

### 22.2. Resolution Process

1. Restate the problem and target outcome.
2. Gather concrete examples or evidence.
3. Separate mandatory constraints from negotiable aspects.
4. Propose at least two options when possible.
5. Compare user value, cost, risk, and reuse.
6. Identify the decision owner.
7. Record the decision and rationale.
8. Set a review date if based on assumptions.

### 22.3. Do Not Turn Preferences into Policy

One team favoring a particular runtime or naming convention does not automatically make it a global requirement. Conversely, the platform team should not label every difference "non-standard" if a valid use case and safe extension point exist.

### 22.4. When to Escalate

Escalate when disagreements affect security, data ownership, legal requirements, production SLOs, cross-team funding, or authority beyond the product owner. Do not push minor trade-offs up to a steering committee.

## 23. Managing Scope Changes During the Pilot

New feedback can reshape the MVP. Scope changes are not bad, but their impact must stay visible.

### 23.1. Change Request

Each change request should record:
- Problem/evidence.
- Affected partners/teams.
- Expected outcome.
- Complexity and dependencies.
- Risk/security impact.
- Timeline impact.
- Items dropped or deferred to make room.
- Decision owner.

### 23.2. Selective Scope Freeze

Freeze scope for an iteration to finish a vertical slice while continuing discovery for the next iteration. Security defects and blockers are never delayed simply because scope is frozen.

### 23.3. Distinguishing Necessary Changes from Feature Creep

Necessary changes are required to hit the definition of done or safety gates. Feature creep adds variants lacking evidence or unnecessary for the pilot outcome.

### 23.4. Protecting Partners from Churn

If input schemas, templates, and workflows change every week, partners struggle to get work done. Use versioned releases, announce breaking changes, and preserve compatibility during the pilot window.

## 24. Readiness Gates Before Putting the MVP into Real Work

Prototypes can skip many things; an MVP used in real work must match the workload's risk level.

### 24.1. Product Gate

- Journey and eligibility clear.
- Definition of done confirmed by partners.
- Supported profiles and exclusions published.
- Quickstart and troubleshooting available.
- Feedback path active.

### 24.2. Technical Gate

- APIs/templates versioned.
- Identity/authorization and tenant binding accurate.
- Idempotency/retry/cancel implemented.
- Operation status and correlation available.
- Provider integrations tested.
- Partial failure and cleanup behavior clear.
- Quotas/rate limits enforced.
- Sufficient observability and audit.

### 24.3. Security Gate

- Threat model appropriate for pilot scope.
- Secrets handling compliant.
- Least privilege enforced.
- Cross-tenant isolation tested.
- Data classification/test data clear.
- Required policy controls enforced.
- Security incident escalation defined.

### 24.4. Operations Gate

- Owner and on-call assigned.
- Dashboards/alerts active.
- Runbook and support channel ready.
- Capacity headroom verified.
- Backup/restore if stateful.
- Rollback/stop plan defined.
- Known limitations and maintenance windows published.

### 24.5. Go/No-Go Decision

The product owner, platform operations, and security owner review gates in their domains. Partners confirm usability and workflow fit. If any mandatory gate fails, document the blocker and reopening criteria.

## 25. Moving from Pilot MVP to Scalable Version

An MVP should not stay in perpetual beta. Post-pilot, decide which parts become product capabilities and which need rework.

### 25.1. Consolidating Learning

Synthesize:
- Initial problem/hypothesis.
- As-is workflow evidence.
- Decisions and assumptions.
- Feedback received.
- Outcome/guardrail metrics.
- Failure modes.
- Manual interventions.
- Technical debt.
- Unsupported variants.
- Next risks.

### 25.2. Hardening Backlog

Before scaling, you may need to:
- Remove prototype shortcuts.
- Add idempotency/compensation.
- Improve API errors.
- Isolate tenant data and access checks.
- Increase test coverage at integration boundaries.
- Add dashboards/alerts.
- Automate high-frequency manual steps.
- Document recovery/upgrades.
- Version templates and migration support.

### 25.3. Generalize from Patterns, Not Every Request

Only introduce abstractions when multiple journeys share repeating patterns and stable contracts. Avoid turning every first-partner option into a global parameter.

### 25.4. Transitioning Ownership

When an MVP becomes a supported service:
- Assign a capability owner.
- Establish a product roadmap.
- Define an on-call/support model.
- Set SLOs or service expectations.
- Establish release/versioning.
- Assign cost center and capacity plan.
- Define lifecycle and deprecation policy.

### 25.5. Transitioning Partners into Champions

A partner can share lessons and help onboard other teams. However, they must not become a support bottleneck. Platform docs, automation, and support must stand on their own.

## 26. Expanding Cohorts and Managing Post-Pilot Adoption

Expand based on readiness, not signup counts.

### 26.1. Rollout Waves

1. Design partners complete the journey.
2. One additional representative cohort.
3. Opt-in for eligible teams.
4. Expand to next runtime/profile.
5. Embed into onboarding and service lifecycle.
6. Deprecate old workflows once migration is ready.

### 26.2. Gates Between Waves

Check:
- Journey completion and repeat usage.
- First-time success.
- Guardrails and incidents.
- Support/on-call load.
- Capacity and dependency SLOs.
- Docs and training.
- Feedback backlog.
- Compatibility and migration plan.

### 26.3. Do Not Scale Defects

Before a new wave, fix root causes of common blockers. Adding users while permission mapping remains broken only multiplies support load.

### 26.4. Role-Based Enablement

Developers need quickstarts and troubleshooting; team leads need ownership/lifecycle; platform operators need runbooks; security needs evidence and policy mapping. Avoid one generic slide deck for all personas.

### 26.5. Track Adoption by Cohort

Monitor activation, completion, repeat usage, and outcomes by team/profile. If a cohort fails to adopt, investigate fit, capability, readiness, or communication before concluding they resist change.

## 27. Case Study: Co-Building a Service Creation MVP with Three Backend Teams

### 27.1. Context

A platform team has a beta portal, template repository, and Kubernetes staging cluster. Yet each team creates services differently:
- The checkout team copies old repos and tweaks pipelines manually.
- The fulfillment team files tickets for namespaces and workload identities.
- The customer-profile team uses internal scripts lacking catalog ownership and telemetry.

Three teams agree to a six-week design partnership. The goal is creating an HTTP service deployable to staging through one golden path.

### 27.2. Discovery

Workshops and shadowing revealed:
- Naming and repository conventions are similar.
- All teams need owner metadata and workload identity.
- CI setup takes many repetitive steps.
- Namespace provisioning is a major wait time.
- Logs/endpoints post-deployment are hard to locate.
- Fulfillment has a special network access approval that does not belong in the shared MVP.

### 27.3. Working Agreement

- Each team assigns one developer and one tech lead.
- One discovery workshop, two prototype reviews, and one pilot retrospective.
- Platform team owns build and operations.
- Partners provide sanitized examples, test, and give feedback.
- MVP supports only one runtime and staging.
- Production and network exceptions are out of scope.
- Security and ownership controls are mandatory.

### 27.4. MVP Slice

- Portal form with service name, owner team, and template.
- API resolving tenant/owner from registry.
- Repository and CI skeleton creation.
- Catalog registration.
- Namespace/workload identity provisioning.
- Hello-world deployment.
- Display of endpoint, logs, metrics, and runbook.

### 27.5. Feedback and Iteration

Partners discovered:
- The "team slug" input was confusing; a directory-backed team picker worked better.
- Status showed "success" before deployment became healthy.
- Quota exhausted errors lacked remediation guidance.
- Runbook links were missing from the catalog.
- One team needed a custom health path.

The team fixed the team picker, decoupled provisioning success from journey completion, improved error guidance, added runbook links, and allowed health path customization under a validated schema.

### 27.6. Illustrative Results

Post-pilot:
- Two of three teams completed the journey independently.
- The third team was blocked by source-control permission mapping.
- Zero cross-tenant access or secret leakage.
- Manual provisioning dropped significantly.
- Developers located endpoints/logs without asking platform.
- Several template customizations moved to future backlog.

These numbers are illustrative; actual conclusions must come from telemetry and the defined cohort.

### 27.7. Next Decision

Fix permission mapping, retest with the blocked team, then open to a small additional cohort. Do not expand runtimes or production until separate readiness and evidence exist.

### 27.8. Lessons

- Partners must engage from discovery, not just attend demos.
- A common journey has variants, yet the MVP must bound them.
- Operation status must reflect real state.
- Feedback needs clear prioritization and transparent follow-up.
- Expand the MVP only when support and technical readiness suffice.

## 28. Exercise: Planning an MVP Co-Build with Design Partners

**Context:** An IDP has a beta service catalog, template engine, and self-service API. Three teams want to try it:
- Team A wants to create an HTTP service.
- Team B wants preview environments for pull requests.
- Team C wants self-service staging databases.

The platform team has six weeks and two engineers dedicated to the pilot. Security requires ownership, workload identity, audit, and cleanup before provisioning resources.

### 28.1. Tasks

1. Identify design partners and representative users.
2. Draft a working agreement and decision rights.
3. Plan the discovery workshop.
4. Draw as-is and future-state journeys.
5. Define MVP scope using must/should/could/won't.
6. Write user stories and acceptance criteria.
7. Identify technical spikes.
8. Select appropriate prototype fidelity.
9. Design operation/API contracts.
10. Build a responsibility/dependency map.
11. Define security, quality, and operational gates.
12. Write a pilot charter and support model.
13. Design feedback records/triage.
14. Set collaboration, product, quality, and guardrail metrics.
15. Define readiness gates for rollout waves.
16. Draft a post-pilot decision record.

### 28.2. Solution Guidance

- Pick one journey based on evidence and six-week feasibility.
- Do not automatically select the most requested use case.
- Budget time for integration, support, and feedback rather than 100% feature code.
- An owned manual step is acceptable in a pilot if interventions are measured.
- Never drop identity, ownership, audit, and cleanup for an early demo.
- Run technical spikes for high-risk provider/identity dependencies.
- Expand once partners complete the journey and guardrails hold.

## 29. Game Day: A Partner Encounters a Partial Failure in the MVP

### 29.1. Hypothesis

"When a journey step fails after part of the resources have been created, the developer understands the status and next action; the platform team can safely reconcile/clean up without creating duplicate resources or affecting other tenants."

### 29.2. Preparation

- Separate staging tenant and test identity.
- A test service with repo/catalog/resources.
- Operation store and correlation IDs.
- Runbook for retry/cancel/reconcile.
- Dashboard for provider errors and partial resources.
- Stop condition for any cross-tenant impact.

### 29.3. Steps

1. Partner starts the journey normally.
2. Allow repository creation to succeed.
3. Inject a timeout or permission error during namespace provisioning.
4. Verify operation transitions appropriately without reporting journey completed.
5. Verify developer sees a clear message and next action.
6. Retry with the same idempotency key.
7. Verify no duplicate repository/catalog entity is created.
8. Attempt cancellation if supported by the workflow.
9. Reconcile partial resources and clean up per runbook.
10. Verify owner, quota, and audit remain accurate.
11. Restore the dependency and rerun the journey.
12. Gather partner feedback on status/error guidance.
13. Log issues, owners, dispositions, and retest.
14. Verify other tenants are unaffected.

### 29.4. Passing Criteria

| What to prove | Evidence |
| --- | --- |
| Collaboration | Partner knows how to report issues with evidence |
| State visibility | Operation status reflects partial failure |
| Idempotency | Retries create no duplicate resources |
| Recovery | Cleanup/reconcile has owner and audit |
| Tenant isolation | Zero impact or data exposure to other tenants |
| UX | Errors explain cause and next action |
| Supportability | Correlation ID links logs/workflow/providers |
| Governance | Ownership/quota/policy remain accurate |
| Feedback loop | Findings receive dispositions and are retested |
| Learning | MVP/backlog updated from game day |

## 30. Anti-Patterns When Collaborating with Pilot Groups

### 30.1. Inviting Partners Only After Building

They can only react to a finished solution. **Involve partners from discovery and prototyping**.

### 30.2. Selecting Only Expert Users

The MVP may fail ordinary developers. **Pick a cohort representing target users**.

### 30.3. No Working Agreement

Time, scope, and decision rights stay ambiguous. **Align on expectations before the pilot**.

### 30.4. Letting Partners Decide Everything

Local preferences can break common paths or security. **Separate user input from platform authority**.

### 30.5. Platform Team Deciding Without Explaining

Partners lose trust and feedback turns perfunctory. **Record decisions and rationale**.

### 30.6. Demoing Only the Happy Path

Timeouts, quotas, permissions, and partial failures go untested. **Prototype and test failure states**.

### 30.7. MVP Missing the Safety Baseline

Risks creating ownerless resources or leaking secrets. **Enforce mandatory controls from the pilot onward**.

### 30.8. Hidden Manual Interventions

Claiming self-service while platform engineers do the work manually. **Log and measure every intervention**.

### 30.9. Backlog as a Wish List

Scope swells with no clear outcome. **Prioritize by pain, value, reuse, and risk**.

### 30.10. No Feedback Disposition

Developers never learn what happened to their input. **Close the loop with owners and rationale**.

### 30.11. No Support Owner

Pilot users are stranded when errors hit. **Provide runbooks, channels, and escalation**.

### 30.12. Making Beta Mandatory Too Early

Developers are forced onto unstable workflows. **Require readiness gates before deprecating old paths**.

### 30.13. No Post-Pilot Handover

The MVP works yet lacks long-term ownership. **Scale only with a capability owner and operations model**.

## 31. Design Partnership Program Review Checklist

1. Are problem statement and target outcome clear?
2. Do design partners have real demand?
3. Is the cohort sufficiently representative?
4. Is there a sponsor protecting time?
5. Does the working agreement state scope/exclusions?
6. Are decision rights and escalation clear?
7. Was the current workflow observed?
8. Is pain backed by evidence?
9. Does the future journey have an end-to-end outcome?
10. Are common paths and variants separated?
11. Is the MVP a thin vertical slice?
12. Is the mandatory safety baseline preserved?
13. Are user stories and acceptance criteria clear?
14. Have technical spikes validated key risks?
15. Do prototypes include failure states?
16. Are API/operation contracts versioned?
17. Are capability owners and dependencies assigned?
18. Is security/privacy review aligned with scope?
19. Does the quality strategy cover integration/security/resilience tests?
20. Are on-call/runbooks/support channels ready?
21. Are partner onboarding and docs ready?
22. Does feedback have records, triage, and dispositions?
23. Are collaboration/product/quality metrics defined?
24. Are manual interventions measured?
25. Do go/no-go gates have owners?
26. Does an MVP hardening backlog exist?
27. Are rollout waves and eligibility defined?
28. Is post-pilot capability ownership clear?
29. Were partners informed of outcomes/next steps?
30. Has a partial-failure and cleanup game day been run?

## 32. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, collaborating with pilot groups turns fragmented platform-team assumptions into a product shaped around real developer work. Design partners help discover workflows, verify pain, test prototypes, validate defaults, and supply evidence when the MVP meets real tasks. Effective partnerships rely on representative cohorts, working agreements, clear decision rights, protected participation time, and transparent feedback loops.

A co-build process can follow the sequence: **select partners → align on goals and ways of working → observe workflows → co-design journey → lock MVP and safety baseline → validate dependencies/prototypes → build vertical slice → onboard and run pilot → collect feedback/metrics → harden → decide to expand**. The MVP must be small enough to learn fast yet complete enough for developers to reach an outcome; manual steps must have owners and tracking; operation status, recovery, and support must be clear.

Success is not just the platform team shipping code or partners praising a demo. Success is developers completing real work, understanding their resources and status, getting help when needed, and the platform team gathering solid evidence on value, reliability, and operability. When partners see their feedback heard and decisions explained, they become allies who help golden paths mature and adoption scale sustainably.
