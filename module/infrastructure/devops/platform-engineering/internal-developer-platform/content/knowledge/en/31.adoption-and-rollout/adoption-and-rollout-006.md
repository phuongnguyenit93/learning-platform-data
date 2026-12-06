# Introducing Capabilities Through Real Use Cases and Direct Feedback

## 1. Why Introduce an IDP Through Real Work?

An **Internal Developer Platform (IDP)** is an internal product that enables developers to self-create services, provision resources, and deploy through golden paths. A platform may provide a service catalog, project templates, self-service APIs, runtime profiles, policy guardrails, deployment workflows, observability, and operational support. However, a long list of capabilities does not automatically show developers when to use them, what jobs they solve, or where to begin.

Developers rarely look for a "platform" in the architectural sense. They need to finish a concrete task: create a new API service, add a database, deploy a worker, spin up a preview environment, investigate a failed deployment, or move a workload onto a supported runtime profile. When an IDP is introduced via module names, architecture diagrams, and feature lists, the audience is left to figure out how any of it applies to their work.

An effective introduction starts from a real scenario, showing which obstacle developers face, which capability solves it, how the outcome is verified, and where to get support. Right after the demo, let users try it themselves and give direct feedback. That feedback must return to the product backlog with clear owners, priorities, and resolution statuses.

**Adoption is not making people aware that a portal exists. Adoption is enabling them to complete valuable work through the IDP, understand the boundaries of golden paths, and trust the outcomes the platform delivers.**

### Learning Outcomes

After this lesson, you will be able to:

1. Identify personas, jobs-to-be-done, and obstacles for each developer group.
2. Translate IDP capabilities into use cases and stories with verifiable outcomes.
3. Design demos around end-to-end journeys instead of reciting feature lists.
4. Prepare sandboxes where participants can operate safely on their own.
5. Collect direct feedback via interviews, observation, and task-based testing.
6. Categorize feedback, find root causes, and turn them into owned backlog items.
7. Measure adoption via task success, repeat usage, and team-level outcomes.
8. Run pilots, champion networks, onboarding, and staged rollouts.

## 2. Starting from Personas and Jobs-to-Be-Done

Not every IDP user shares the same needs. A developer creating a new service, a service owner operating production, and a platform engineer maintaining capabilities evaluate the product through very different tasks.

| Persona | Job to complete | Common obstacles | IDP value to prove |
| --- | --- | --- | --- |
| New developer | Create a service and deploy the first version | Unfamiliar with templates, permissions, processes | A clear path from scaffolding to endpoint |
| Developer with an existing service | Add a database, queue, or profile | Tickets, manual configs, waiting on approvals | Policy-checked self-service with clear status |
| Service Owner | Track ownership, dependencies, lifecycle | Scattered metadata, hard to find owners | Trustworthy catalog and lifecycle records |
| On-call Engineer | Investigate deploy/provisioning failures | Missing operation history and runbooks | One place to inspect status, evidence, next actions |
| Team Lead | Standardize service creation and operations | Every repository uses a different approach | Flexible golden paths and consistent policies |
| Security/Compliance | Enforce policies and exceptions | Manual reviews, missing provenance | Automated guardrails and traceable audits |
| Platform Engineer | Evolve capabilities and support consumers | Repetitive tickets, lack of feedback | Metrics and feedback to prioritize improvements |

### Job-to-Be-Done Statement

Phrase needs in this format:

**When [context], I want to [job], so that [outcome]. I know I succeeded when [evidence].**

Example:

**When my team needs to build an API service for a new feature, I want to start from a supported template and self-provision a dev database, so that I have a working endpoint the same day. I know I succeeded when the pipeline passes, the service lists an owner in the catalog, and the endpoint passes a smoke test.**

This statement guides demo selection and acceptance criteria. It also keeps presentations from drifting into unrelated capabilities.

## 3. Mapping Capabilities to Outcome-Driven Use Cases

A capability only makes sense when users see which step of their work it resolves.

| Capability | Use case | Outcome evidence |
| --- | --- | --- |
| Service catalog | Find service owner, dependencies, and runbook | User locates the right service and escalation path |
| Project template | Create a standardized new service | Repository, CI, and metadata generated accurately |
| Self-service API | Provision a database or queue | Operation returns resource ID and verified status |
| Runtime profile | Choose a supported workload configuration | Workload runs with observable profile/version |
| Policy guardrails | Enforce ownership, quotas, security | Valid requests proceed; invalid ones return reason codes |
| Deployment workflow | Build and deploy a service | Deployment passes health gates |
| Observability integration | Locate logs, metrics, traces | User identifies health and failure causes |
| Lifecycle management | Deprecate or retire a service | Owner, dependencies, and cleanup plan are clear |

### Capability-to-Outcome Chain

Every demo should walk through the chain:

1. User intent.
2. Selected capability.
3. Platform action.
4. Guardrails/validation.
5. Created resource or state.
6. Verification evidence.
7. Developer outcome.

For instance, "having a database provisioning API" is not enough. Show that requests validate against quotas, operations are trackable, provider resources get created, endpoints/secret references return cleanly, and the service owner knows the next step.

## 4. Choosing Use Cases by Frequency and Value

Do not start with the rarest or most dependency-heavy use case merely because it looks impressive.

### Selection Criteria

- **Frequency:** how often does the job occur?
- **Pain:** are there heavy waits, handoffs, or errors today?
- **Value:** does finishing faster yield clear benefits?
- **Representativeness:** does the use case represent the target audience?
- **Readiness:** are templates, providers, and docs stable enough?
- **Risk:** could the demo create costly resources or touch production?
- **Verifiability:** can the outcome be proven within the session duration?

A new stateless service built from a standard template is often a strong starting point: create repository, register owner and metadata, run CI, deploy to a dev environment, check health, and inspect the service in the catalog. Later you can expand into databases, queues, secret bindings, preview environments, and production readiness.

## 5. Writing a Before-and-After Demo Narrative

An understandable demo tells a story rather than clicking randomly across screens.

### Before the Golden Path

Describe the current reality using facts:
- Developers hunt across multiple doc sites.
- Repositories and pipelines require manual setup steps.
- Permissions or resources take multiple tickets.
- Requesters cannot tell who a request is waiting on.
- Metadata and owners are entered repeatedly in multiple places.
- When deploys fail, teams ping the platform team to find logs.

Never exaggerate the pain. Draw from interviews, ticket categories, or measured workflow durations rather than inventing a fictional process and claiming it reflects every team.

### After Adopting the IDP

Show each concrete shift:
- One unified form/CLI/API submits the request.
- Templates generate repository and CI baselines.
- Policies check owner, quota, and environment.
- The operation page displays step-by-step progress.
- Resources return with explicit references.
- Deployments verify via health checks.
- The catalog stores owner, dependencies, and runbooks.

Structure the narrative as: **Context → obstacle → IDP action → guardrail → outcome → evidence → next step.**

## 6. End-to-End Demo: Creating a New API Service

### Goal

Participants watch a developer create a service via the golden path and understand what the platform executes behind the scenes.

### Preparation

- A tested template.
- Sandbox account/project.
- Dedicated repository provider and CI credentials.
- Adequate quota for small workloads.
- Dedicated demo runtime namespace.
- Simple sample service with a smoke test.
- Working catalog and operation views.
- Cleanup plan tagged by demo run.

### Demo Script

1. Developer selects "Create service."
2. Enters service name, owner team, domain, and runtime profile.
3. Preview displays the repository, resources, and policies to be applied.
4. Submitting generates an operation ID.
5. Presenter opens the operation timeline.
6. Template creates the repository and CI baseline.
7. Catalog record registers automatically.
8. Pipeline builds the image.
9. Workload deploys to the dev namespace.
10. Health check passes and the catalog displays the service.

### Evidence to Highlight

- Repository exists with the right owner.
- CI pipeline runs cleanly.
- Resource references bind to the right service.
- Runtime profile version matches.
- Deployment reports observed status.
- Endpoint passes its smoke test.
- Operation history records outcomes and timestamps.

Do not claim "finishes in a couple of minutes" unless measured across multiple runs or if the demo environment differs from production. State clearly which pieces are demo sandboxes and which mirror production.

## 7. Second Use Case Demo: Safely Adding a Database

Once the audience grasps service creation, demo a common change on an existing service.

### Script

1. Service Owner opens the component in the catalog.
2. Selects the "Add database" capability.
3. Chooses database class and environment.
4. Preview shows quotas, policies, and estimated resource class.
5. Request submits and returns an operation ID.
6. Platform provisions the database through a provider adapter.
7. Workload identity binds automatically.
8. Secrets manager generates a reference.
9. Platform updates the service dependency graph.
10. Service Owner verifies connectivity via a smoke test.

### Points to Explain

- Credential values never appear in the portal or logs.
- Policies block disallowed classes or regions.
- An operation timeout does not mean the resource was not created.
- Resource IDs and status pull from provider/controller evidence.
- Owners can inspect quotas, cost owners, and lifecycles.
- Cleanup/deletion follows approval and retention policies.

This demo shows users that self-service preserves governance and traceability.

## 8. Demoing Failure Paths to Build Trust

Presenting only the happy path makes developers suspect the platform hides failures. Demo a prepared failure in the sandbox alongside how to resolve it.

### Example: Policy Rejects a Request

1. Select a runtime profile disallowed in that environment.
2. Submit the request.
3. Platform returns reason code **PROFILE_NOT_ALLOWED**.
4. Operation creates zero resources.
5. Portal links the relevant policy/documentation.
6. Developer switches to a supported profile and retries.

### Example: Provider Timeout

1. Sandbox simulator receives a provisioning request.
2. Provider simulates committing successfully while dropping the response.
3. Operation transitions to **UNKNOWN** or **RECONCILING**.
4. Platform queries the provider using the idempotency key.
5. Existing resource is discovered and re-linked to the operation.
6. Workflow resumes without creating a second database.

Demo only pre-tested failure paths. Never inject random errors into production just to liven up a presentation.

## 9. Demos Must Explain Guardrails and Escape Hatches

A golden path is a recommended highway, not a black box forcing every service into identical molds.

Users need to know:
- Which workload types the capability supports.
- Which fields may be overridden.
- Which policies cannot be overridden.
- When exceptions are needed.
- Who owns the capability.
- How to inspect operation state and evidence.
- How to retry, cancel, or request recovery.
- How to upgrade from old template/profile versions.
- How to deprecate or retire resources.

When a workload has special requirements, the portal should clarify limits and support paths. Never promise "everything is self-service" when providers or policies do not yet support it.

## 10. Choosing Introduction Formats by User Group

One generic demo rarely fits every persona.

| Format | Audience | Content |
| --- | --- | --- |
| Live demo (15–20 min) | New developers | Create a service and first deploy |
| Hands-on lab (45–90 min) | Onboarding teams | Self-create a service in a sandbox |
| Service Owner clinic | Owners/Tech Leads | Catalog, dependencies, lifecycles, runtime profiles |
| Platform deep dive | Platform/DevOps engineers | APIs, controllers, policies, troubleshooting |
| Security walkthrough | Security/Compliance | Guardrails, audits, exceptions, provenance |
| Office hours | Active users | Real-world troubleshooting and feedback |
| Recorded walkthrough | Absent folks | Standard flows and doc links |

Publish prerequisites, required permissions, duration, and expected outcomes upfront. Recorded demos never replace current documentation and hands-on support.

## 11. Preparing Self-Service Sandbox Environments

Participants learn best by doing. Sandboxes must be easy to reset, strictly bounded, and isolated from production.

### Sandbox Requirements

- Dedicated workshop tenant/project.
- Synthetic data, never real data.
- Dedicated least-privilege credentials.
- Bounded quotas and budgets.
- Resources tagged by workshop/participant cohort.
- TTL/expiry and cleanup policies.
- Controlled network egress.
- Logs stripped of secrets.
- Resettable to a clean baseline.
- Instructions when resource cleanup fails.

### Sandbox Lifecycle

~~~mermaid
flowchart TD
    A[Register participant cohort] --> B[Create isolated sandbox]
    B --> C[Apply quota and access policy]
    C --> D[Run hands-on task]
    D --> E[Collect task feedback]
    E --> F[Export safe learning evidence]
    F --> G[Expire sandbox]
    G --> H[Verify cleanup]
~~~

Never give participants production cloud credentials or namespaces holding live workloads. If workshops spin up billable resources, communicate limits and cleanup owners before starting.

## 12. Designing Task-Oriented Hands-On Labs

A good lab lets learners achieve an outcome rather than following a mindless click-script.

### Sample Lab: Create and Deploy a Service

**Goal:** create a small service from a template and verify its endpoint.

**Exercises:**
1. Find the right template in the catalog.
2. Create a service with accurate owner and domain.
3. Inspect the preview and confirm policies.
4. Monitor the operation.
5. Inspect the repository and CI run.
6. Deploy to the sandbox.
7. Locate the service in the catalog.
8. Find related dashboards and logs.
9. Make a small change and redeploy.

**Definition of done:**
- Service holds a stable identity.
- Owner is recorded accurately.
- CI passes.
- Runtime observed state is healthy.
- Smoke test passes.
- Developer knows where to find the runbook and support channel.

Provide goals and hints so learners discover capabilities themselves. If every instruction reads "click the third button," the lab tests obedience rather than portal discoverability.

## 13. Gathering Direct Feedback While Users Perform Tasks

Do not just ask "Do you like the platform?". Observe whether users finish the task, where they hesitate, and what they expect.

### Methods

- **Task observation:** watch users execute a task and note friction points.
- **Think-aloud:** invite participants to narrate what they are looking for or confused by.
- **Short interviews:** ask about goals, workarounds, and outcomes.
- **Surveys:** capture impressions immediately after finishing a task.
- **Office hours:** resolve real questions from onboarding teams.
- **Support reviews:** categorize tickets by capability and reason code.
- **Usage reviews:** inspect aggregate funnels and error telemetry.

Obtain consent before recording audio or screens. Never record screens or personal interactions by default. Log issues by task/capability and strip unnecessary identifying details.

## 14. Keeping Feedback Questions Neutral and Specific

Leading questions like "Don't you find the new portal much faster?" yield polite answers rather than truth.

### Good Questions

- What job were you trying to complete?
- Before today, how did you usually accomplish it?
- Which step felt clearest?
- Where were you unsure what to do next?
- What did you expect after clicking submit?
- What information was missing for you to proceed confidently?
- Without a facilitator, where would you look for help?
- Which part of the workflow did not fit your service?
- Did you hit any workaround the platform does not support yet?
- What holds you back from using this flow for production?

### Questions to Avoid

- Do you agree the IDP saves you time?
- Do you think the platform team did a great job?
- Could you use the platform for every service?
- Who on your team refuses to use the portal?

Feedback should uncover reality, not fish for validation of the platform team's assumptions.

## 15. Distinguishing Praise, Needs, and Usability Issues

Comments fall into very different categories.

| Feedback type | Example | Handling |
| --- | --- | --- |
| Usability issue | Unsure if owner field expects team ID or display name | Fix label/help text/validation |
| Missing capability | Need a queue, but portal only supports databases | Assess demand and roadmap |
| Reliability issue | Operation stuck pending though provider finished | Investigate state/reconciliation |
| Documentation gap | Unclear how to request an exception | Add guide and direct link |
| Policy friction | Request denied with vague reason code | Improve explanation/remediation |
| Workflow mismatch | Template lacks support for long-lived workers | Add profile/use case |
| Training need | Unsure how to read deployment status | Short lab/guide |
| Preference | Prefer CLI over portal | Check channel/API consistency |
| Out-of-scope request | Capability outside platform direction | Explain boundaries and alternatives |

Never turn every piece of feedback into a feature request. Many issues resolve through docs, error messages, ownership clarity, or reliability fixes.

## 16. Capturing Feedback as Actionable Evidence

A feedback record should hold enough detail for anyone to grasp the problem without recalling the conversation.

### Illustrative Feedback Record

~~~yaml
feedbackId: fb-2026-041
source: hands-on-lab
persona: developer
task: create-service-from-template
capability: project-template
observation:
  issue: owner-field-ambiguous
  step: submit-preview
  impact: participant selected wrong team identifier
severity: medium
frequency: observed-in-4-of-8-sessions
suggestedOutcome: clarify accepted owner reference and validation
ownerRef: group:default/developer-experience
status: TRIAGED
~~~

Avoid naming participants or quoting verbatim unnecessarily. Store sensitive feedback in restricted research systems and bring only synthesized insights into the product backlog.

### Evidence to Include

- Persona/cohort.
- Task and capability.
- Step where it occurred.
- Expected vs. actual behavior.
- Severity and frequency.
- Current workaround.
- Impact on outcome.
- Assigned owner.
- Link to issue or product decision.

## 17. From Feedback to Backlog: Closing the Loop

Collecting feedback without responding causes users to stop participating. Every insight needs triage and status updates.

~~~mermaid
flowchart TD
    A[Collect feedback] --> B[Normalize and remove identifiers]
    B --> C[Group by capability and problem]
    C --> D[Validate with telemetry or more users]
    D --> E[Prioritize impact and effort]
    E --> F[Assign product owner]
    F --> G[Build docs, fix or capability]
    G --> H[Verify with affected cohort]
    H --> I[Communicate what changed]
    I --> A
~~~

### Triage Cadence

- Weekly: reliability/usability blockers and severe issues.
- Biweekly: group feedback by capability and roadmap.
- Monthly: review adoption funnels, repeat usage, and satisfaction.
- Quarterly: review goals, cohorts, metrics, and rollout strategy.

Match cadence to platform scale. What matters is keeping feedback from rotting in an unowned backlog.

## 18. Prioritizing Feedback by Impact, Frequency, and Effort

The loudest request is not automatically the biggest need.

### Prioritization Framework

Evaluate:
- **Impact:** effect on task completion, reliability, safety, or wait time.
- **Frequency:** number of cohorts/workflows hitting the issue.
- **Severity:** blocker vs. minor friction.
- **Confidence:** backed by observation/telemetry?
- **Reach:** how many services/teams are affected?
- **Effort/risk:** complexity and side effects.
- **Strategic fit:** aligns with capability direction?

Examples:
- Fixing unclear policy-denial reason codes takes low effort with broad impact.
- Supporting a niche provider takes high effort for one consumer.
- Fixing a stuck operation may be high priority despite few reports because it blocks production provisioning.

Use frameworks like RICE or impact-effort to structure discussion, not as pseudo-precise scores replacing product judgment.

## 19. Piloting with Targeted Cohorts

Pilots verify real-world value before wide rollout.

### Selecting a Pilot Team

- Has a use case matching stable capabilities.
- Has an engaged service owner.
- Carries a representative workload without excessive risk.
- Willing to provide feedback.
- Can measure baseline and outcomes.
- Has a support path during the pilot window.

Avoid picking only teams already fluent with the platform or friendly with the Platform Team. Pilots need varied experience levels to expose flawed assumptions.

### Pilot Charter

- Goal and use case.
- Service/environment scope.
- Duration and cohort.
- Success criteria and guardrail metrics.
- Support contacts and escalation.
- Feedback method.
- Exit/rollback conditions.
- Post-pilot decision: expand, iterate, or stop.

## 20. Measuring Baselines Before and After the Pilot

You cannot prove improvement without knowing the starting point.

### Baseline Measures Can Include

- Median/p90 time to create a service.
- Share of operations needing manual handoffs.
- Provisioning failures by step.
- Time from scaffolding to first deployment.
- Manual edits to template outputs before deploy.
- Support tickets by capability.
- Task-specific satisfaction.
- Reliability/security guardrails.

Compare cohorts matched by workload type, criticality, and provider. Where legacy processes lack telemetry, use structured observation/interviews with explicit methods; never fabricate baselines.

### Success Criteria

Pilot example:
- Majority of participants finish the main task without operator intervention.
- Zero security/policy regressions introduced.
- Provisioning time improves against the measured baseline.
- Owners know how to track operations and locate support.
- Zero orphan resources left after cleanup.
- Feedback blockers have owners and remediation plans.

Set thresholds from data and risk rather than copying generic numbers across organizations.

## 21. Champion Networks and Peer Learning

A developer champion is someone inside a team helping peers grasp use cases, test capabilities, and relay experiential feedback. They are not a sales force or enforcers of adoption.

### Champion Role

- Share real team use cases.
- Join pilots and labs.
- Point peers to docs/runbooks.
- Report evidenced friction.
- Help distinguish platform issues from app issues.
- Connect service owners with platform capability owners.

### Guardrails

- Participation time agreed with team leads.
- Never assign 24/7 support duties to champions.
- Never rank individuals by peer-coaching counts.
- Equip them with docs and escalation paths.
- Maintain multiple champions to avoid single-person dependencies.
- Rotate champions when workloads or roles shift.

## 22. Documentation Must Follow Tasks and Next Actions

Good documentation keeps developers moving after the demo ends.

### Doc Set per Use Case

- When to use it.
- Prerequisites and permissions.
- Input/field definitions.
- Step-by-step quickstart.
- Expected outputs and verification.
- Common failures/reason codes.
- Troubleshooting and recovery.
- Security/cost considerations.
- Owner and support channel.
- Link to API/CLI references.
- Version and last-reviewed date.

Documentation journeys should follow: **Discover → Choose → Try → Verify → Operate → Recover → Retire.**

Every page should link to the next step. Never end a quickstart immediately after the deploy command without showing how to verify health, find logs, or handle failures.

## 23. Just-in-Time Onboarding

Do not force every developer through a marathon course on the entire IDP upfront.

### Progressive Onboarding

- **Discover:** introduce capabilities relevant to the current task.
- **First success:** guide creating a service or using the first capability.
- **Operate:** show how to inspect status, logs, owners, and runbooks.
- **Extend:** add databases, queues, identities, or environments.
- **Maintain:** upgrade profiles, handle drift, and manage lifecycles.
- **Recover:** inspect operation histories, retry, roll back, or request support.

The portal can show contextual help and recommended next steps based on resource lifecycle. Avoid excessive personal tracking just to personalize onboarding.

## 24. Addressing Objections and Non-Adoption

Not all non-adoption stems from lack of awareness.

| Reason | Questions to explore | Appropriate response |
| --- | --- | --- |
| Golden path does not fit | How does the workload differ? | Identify extension points or gaps |
| Missing permissions | Which policy/approval blocks them? | Clarify owner and request path |
| Distrust in reliability | What were recent failures and recovery? | Prove SLOs, status visibility, and incident fixes |
| Slow workflow | Which step/provider lags? | Use operation evidence to optimize |
| Confusing docs | Which page stalls users? | Run task tests and revise |
| CLI/API preference | Which capability is portal-only? | Expose consistent interfaces via API |
| High migration cost | What dependencies does the service hold? | Build cohort-based migration paths |
| Lock-in fears | Can resources/configs be exported? | Explain contracts, portability, and exit paths |
| No time to experiment | What real task can anchor a pilot? | Short lab around current work |

Never label a team "resistant" before inspecting capability quality, policies, support, and migration cost.

## 25. Adoption Funnels and Proper Metrics

Adoption must be measured across the journey, not merely by portal hits.

### Suggested Funnel

1. Awareness: target cohort knows the capability exists.
2. Discovery: finds the right capability for the task.
3. First attempt: initiates a valid operation.
4. First success: completes and verifies the outcome.
5. Repeat usage: returns when similar needs arise.
6. Expansion: adopts additional relevant capabilities.
7. Advocacy: voluntarily shares use cases/feedback.

### Metrics

| Metric | Question |
| --- | --- |
| Eligible service coverage | How many services can use this capability? |
| Discovery-to-start rate | Do users who find the capability start the task? |
| First-task success | Do new users finish the task? |
| Time to first value | How long to the first verified outcome? |
| Repeat usage | Does the capability remain useful over time? |
| Manual handoff rate | Which steps still need an operator? |
| Support demand | Which issues drive the most help requests? |
| Golden path conformance | Do workloads meet required profiles/policies? |
| Satisfaction/task confidence | Do users trust the outcome? |

Measure by capability and sufficiently large service/team cohorts under privacy policies. Never publish individual leaderboards ranking developers by portal usage, deploys, or operations.

## 26. Do Not Optimize Vanity Metrics

Some numbers look flattering without proving valuable adoption.

| Vanity metric | Why insufficient | Better metric/outcome |
| --- | --- | --- |
| Portal page views | Might just be people hunting for docs | Discovery-to-task success |
| Login counts | Does not show work finished | First-task success |
| Published templates | May have zero consumers | Eligible adoption and repeat usage |
| Workshop attendees | Does not prove workplace usage | Post-workshop task completion |
| API call volume | Could reflect retries or errors | Successful operations and outcomes |
| Created services | Could be throwaway tests or duplicates | Verified services with active owners |
| Champion headcount | Does not prove effective peer help | Feedback resolution and peer learning |

Always pair adoption metrics with reliability, security, cost, and developer satisfaction. If adoption climbs while incidents or manual recoveries spike, investigate before expanding.

## 27. Feedback Loops and Privacy

Direct feedback often mentions names, emails, repositories, incidents, or business data. Protect participants carefully.

### Principles

- Disclose the purpose and usage of feedback.
- Never record audio/video without consent.
- Capture task observations only as needed.
- Separate contact details from aggregated insights.
- Redact names, emails, tokens, and payloads.
- Keep feedback strictly out of performance reviews.
- Make surveys voluntary and disclose the audience.
- Bound retention of raw notes.
- Share insights only with appropriate cohorts.

Participants must understand how feedback improves the product and how anonymous quotes work. Never promise absolute anonymity if context or quotes could identify the speaker.

## 28. Enablement for the Platform Team and Support Team

Adoption is not solely for developers. Support staff must understand capabilities, boundaries, and recovery paths.

### Internal Enablement Contents

- Product vision and target personas.
- Capability catalog and supported use cases.
- Golden paths and exception policies.
- Operation states/reason codes.
- Provider dependencies and known limitations.
- Escalation matrix.
- Incident/runbook links.
- Feedback triage process.
- Release notes and deprecation policies.

Support teams need to know when to coach developers, when to route to capability owners, and when to declare an incident. If every question routes to one specific engineer, the IDP has not reduced support bottlenecks.

## 29. Phased Rollout Communications

A single "IDP has launched" announcement will not shift daily workflows.

### Communication Plan

- **Before pilot:** goals, cohort, prerequisites, support, and feedback channels.
- **During pilot:** known issues, office hours, release notes, and status.
- **Before expansion:** pilot results, fixes shipped, and rollout criteria.
- **General availability:** quickstarts, demo recordings, ownership, and support.
- **After launch:** success stories, known limitations, roadmap, and feedback responses.

Messages must clarify:
- Which capabilities are available.
- Who is eligible.
- Which use cases are supported.
- Prerequisites/limitations.
- How to start.
- Where to find help.
- What data is measured and why.

Never promise timelines or capabilities that have not shipped.

## 30. Product Release Notes and Feedback Responses

When users report an issue, close the loop with easy-to-find updates.

### Feedback Statuses

- **RECEIVED:** logged.
- **TRIAGED:** categorized and assigned an owner.
- **PLANNED:** scheduled for work.
- **IN_PROGRESS:** actively being implemented.
- **SHIPPED:** change released.
- **VERIFIED:** validated against the relevant use case/cohort.
- **DECLINED:** not pursued, with rationale.
- **DUPLICATE:** merged into an existing issue.

### Response Pattern

**You reported [issue in task/capability]. We confirmed [impact]. The change [description] shipped in [version/date]. You can retry via [link/guide]. If the problem persists, send [minimal evidence] through [support path].**

If it cannot be addressed yet, explain the boundary, workaround, and review date. Never silently close feedback.

## 31. Case Study: Introducing the IDP to the Checkout Team

**Context:** The Checkout team needs a service to process order events. Currently they copy an old repo template, request queues via tickets, and configure deployments manually. The Platform Team wants to introduce project templates, self-service queue provisioning, workload identity, and a new runtime profile.

### Step 1 — Understand the Job

Platform Product interviews the service owner and two developers. Three blockers emerge: unclear which templates are supported, zero visibility into queue provisioning tickets, and missing guides for configuring identity.

### Step 2 — Pick the Use Case

The session uses a small worker service:
- Create repository from worker template.
- Register team owner.
- Request a sandbox queue.
- Bind workload identity.
- Deploy consumer.
- Inspect queue lag and logs.
- Verify catalog dependency.

### Step 3 — Prepare the Pilot

Set up a dedicated sandbox, tight quotas, and TTL-bound queues. Prepare sample events and a smoke test. Capture baseline times from request to active consumer based on prior attempts without tracking individual metrics.

### Step 4 — Live Demo and Hands-On Lab

A Platform Engineer demos the happy path, then developers create workers themselves. A request missing an owner gets blocked by policy with a clear reason code. Learners fix the input and proceed. They locate operation histories and dashboards independently.

### Step 5 — Gather Feedback

Participants note the owner field is confusing and the operation page fails to distinguish queues still provisioning from ready ones. Observations log both issues by capability without tying them to participant evaluations.

### Step 6 — Triage and Improve

- Developer Experience clarifies owner field help text/validation.
- Workflow Team adds a **WAITING_FOR_PROVIDER** state and observed evidence.
- Documentation Team adds a worker quickstart and queue troubleshooting.
- The Service Owner re-validates the flow in the following lab.

### Step 7 — Evaluate the Pilot

The team reviews first-task success, manual handoffs, provisioning times, and queue consumer health. They expand to the next team only once blockers are fixed, cleanup works accurately, and support owners are ready.

### Step 8 — Share Results

The Platform Team publishes the use case, limitations, quickstart, and improvements driven by feedback. They do not declare organization-wide adoption just because one pilot team succeeded.

## 32. Anti-Patterns When Introducing Capabilities and Gathering Feedback

| Anti-pattern | Consequence | Better practice |
| --- | --- | --- |
| Reading feature lists | Audience misses practical value | Lead with jobs-to-be-done |
| Demoing only happy paths | Hides limits and recovery | Demo tested failure paths |
| Using production as sandbox | Creates risk and real resources | Isolated sandboxes with TTLs |
| Overly rigid click-script demos | Fails to test discoverability | Outcome-based hands-on tasks |
| Asking only "Did you like it?" | Vague feedback | Task observation and neutral questions |
| Listening only to friendly champions | Sampling bias | Mix multiple personas/cohorts |
| Turning all feedback into features | Roadmap loses focus | Triage by impact/evidence |
| Collecting feedback without replying | Erodes trust | Assign owner, status, and reply |
| Measuring page views/logins | Vanity adoption | First-task success/repeat usage |
| Forcing golden path usage | Breeds workarounds and resistance | Explain fit, exceptions, and gaps |
| Recording sessions by default | Violates privacy | Consent and data minimization |
| Promising unshipped capabilities | Damages credibility | Publish real scope and limits |
| Expanding after one good demo | Reliability unproven | Pilot with guardrails |
| Tracking individual activity counts | Turns adoption into surveillance | Aggregate by capability/team |

## 33. Checklist for Running Introductions and Adoption Rollouts

### Before the Session

- [ ] Identify personas, jobs-to-be-done, and pain points.
- [ ] Select a high-value use case with matching readiness.
- [ ] Write the demo narrative and success evidence.
- [ ] Prepare sandboxes, quotas, credentials, and cleanup.
- [ ] Test happy paths and failure paths.
- [ ] Prepare quickstarts, runbooks, and support channels.
- [ ] Publish goals, duration, prerequisites, and limitations.

### During the Session

- [ ] Start from the job users need to complete.
- [ ] Show capabilities, guardrails, and operation states.
- [ ] Verify outcomes with evidence.
- [ ] Let participants operate hands-on.
- [ ] Observe hesitation points and ask neutral questions.
- [ ] Obtain consent if recording audio/video.
- [ ] Avoid touching production resources outside approved scope.

### After the Session

- [ ] Synthesize feedback and strip unnecessary identifying info.
- [ ] Group issues by capability/reason code.
- [ ] Assign owners, priorities, and statuses.
- [ ] Follow up with participants on next steps.
- [ ] Measure task success, manual handoffs, and reliability by cohort.
- [ ] Clean up sandboxes and verify zero orphan resources.
- [ ] Update docs, release notes, and known limitations.

### Before Expanding Rollout

- [ ] Pilot meets defined success criteria.
- [ ] Zero unresolved security/reliability regressions.
- [ ] Support/on-call ownership ready.
- [ ] Known gaps have workarounds or clear roadmaps.
- [ ] Metrics and privacy controls active.
- [ ] Champion network has clear scope and protected time.
- [ ] Next cohort fits use cases and capacity.

### Self-Practice Questions

1. Why introduce an IDP through jobs-to-be-done instead of capability lists?
2. What evidence does an end-to-end demo need to prove an outcome?
3. When should failure paths be demonstrated?
4. What guardrails does a sandbox require?
5. How does task observation differ from generic surveys?
6. How do you distinguish a usability issue from a missing capability?
7. What details must a feedback record hold to become actionable backlog work?
8. Why shouldn't pilot cohorts consist only of teams close to the Platform Team?
9. What stages make up the adoption funnel?
10. Why do page views and logins fail to prove adoption?
11. What guardrails keep a champion network from turning into an informal support team?
12. When should you expand rollout versus keep iterating?

**Conclusion:** Introducing an IDP effectively begins with developers' real jobs, links capabilities to outcomes, and proves results through verifiable demos. Let users operate hands-on in sandboxes, observe tasks instead of guessing, collect neutral feedback, and translate insights into owned backlog items. Pilots and rollouts require success criteria, guardrails, documentation, support, and follow-up with participants. Measure adoption through task success, repeat usage, fewer handoffs, and reliability at the capability/team level—never page views or individual activity counts. When developers see the platform solve their work and their feedback drives tangible improvements, adoption grows organically from real value.
