# Choosing the First Journey Based on Valuable and Verifiable Demand

## 1. Why Does the First Journey Determine IDP Adoption?

An **Internal Developer Platform (IDP)** is an internal product that enables developers to self-create services, provision resources, and deploy through **golden paths**. An IDP may provide a service catalog, templates, self-service APIs, policy guardrails, workflow automation, observability, and operational support. However, building these capabilities does not automatically generate adoption.

Developers only return to use the platform when it helps them complete an important task with less friction than their current approach. If the first journey is too broad, depends on many teams, lacks access permissions, or fails to produce a visible outcome, the pilot easily drags on without proving value. Conversely, if a small journey is chosen that addresses recurring pain, has a clear output, and can be measured before and after, the organization can learn quickly and then expand.

For example, instead of starting with the goal of "migrating the entire developer workflow onto the IDP," the platform team can choose the journey of **creating a new HTTP service from a template, registering it in the catalog, provisioning a staging namespace, and deploying the first version**. This is a task with a clear start and end, involves many manual steps today, allows selecting a pilot group, and lets the team measure time from request to service ready. If this flow reduces waiting on platform tickets while applying ownership, security, and observability defaults, the value is verifiable.

The lesson **"Choosing the First Journey Based on Valuable and Verifiable Demand"** belongs to the **Adoption and Rollout** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. It treats adoption as a product discovery and rollout problem: starting from developer needs, choosing the right journey, proving results, and only then increasing scope.

After this lesson, readers will be able to:

1. Distinguish between platform capability, use case, and end-to-end developer journey.
2. Gather evidence on pain points and real demand.
3. Evaluate candidate journeys by value, frequency, scope, feasibility, and risk.
4. Choose a journey with a clear output, controllable dependencies, and golden-path fit.
5. Identify personas, design partners, pilot cohort, and sponsors.
6. Establish baseline, outcome metrics, guardrails, and success criteria before rollout.
7. Design a pilot with a feedback loop and failure handling.
8. Decide whether to expand, iterate, or stop a journey based on evidence.

> **Principle:** The first journey must solve a task developers genuinely need to do, create value for both developers and the organization, be completable within a controllable scope, and have evidence to confirm the outcome.

## 2. Distinguishing Capability, Use Case, and Journey

These three concepts are often conflated, causing platform teams to choose what to build rather than what developers need to accomplish.

| Concept | Question | Example |
| --- | --- | --- |
| Capability | What is the platform able to do? | Service template, namespace provisioning, deploy |
| Use case | Who uses the capability to achieve what goal? | Backend team creates a new service for a product |
| Journey | What steps does the user go through from need to outcome? | Choose template → create repo → register in catalog → provision staging → deploy → receive URL |
| Outcome | What changes after the journey? | Service ready faster, with default ownership and telemetry |
| Adoption | Do users choose and continue using the journey? | Share of new services using the golden path and completion rate |

### 2.1. Capability Is Not a Sufficient Reason to Prioritize

A team may want to build a new template engine because the technology is interesting. However, if developers are spending days waiting for database access, a template engine may not solve the urgent pain. Discovery must start from the job and the outcome.

### 2.2. A Journey Must Cover the Full Outcome

A repository creation form is not a complete journey if developers still have to open tickets to provision a cloud role, create a namespace, configure CI, and register in the catalog. You can pilot a small slice, but you must be explicit about which parts are automated and which remain handoffs.

### 2.3. Outcome Does Not Equal Activity

The number of templates created, API endpoints built, or portal visits are activities. Outcomes can be reduced lead time, fewer handoffs, higher deployment success, or fewer times developers need assistance.

### 2.4. One Journey Can Use Multiple Capabilities

A service creation journey may touch the catalog, source control, CI, Kubernetes, secrets, and observability. Developers experience a seamless task; the platform team must orchestrate multiple capabilities behind the scenes.

## 3. Starting from the Developer Job and Real Needs

A good question is not "what features does the team want the platform to have?" but rather "what job is the developer trying to complete, in what context, and what makes that job slow or difficult?"

### 3.1. Job-to-be-done

A job can be described with the structure:

- When [context], I want to [action], so that [outcome].
- I have to coordinate with [team/system] because of [constraint].
- I know I am done when [evidence/result].

Example:

"When I need to launch a new service for product checkout, I want to create a repo, configure CI, register an owner, and get a staging environment, so that I can deploy the first feature without hunting down separate docs or waiting on multiple tickets."

This phrasing clarifies the user, trigger, work required, and outcome.

### 3.2. Persona and Context

A journey can differ by persona:
- Developer newly joining the team.
- Senior engineer creating a new service.
- Team lead standardizing a group of services.
- SRE/platform engineer supporting provisioning.
- Security/architecture reviewer approving a capability.
- Product owner responsible for cost and service lifecycle.

There is no need to create overly detailed fictional personas. Only note differences that change workflows, permissions, information, or success criteria.

### 3.3. Distinguishing Frequent Needs from Rare Needs

Frequency matters, but it is not the only factor. A journey that occurs daily may yield small savings each time; a rare journey like production recovery may carry huge value if it reduces impact. Evaluate frequency, cost per occurrence, and risk reduction together.

### 3.4. Defining Trigger and Completion

Triggers can be:
- A developer starting a new service.
- A team needing a preview environment for a pull request.
- A service needing a staging database.
- A team preparing a production release.
- A service needing onboarding into observability.

Completion must be observable, such as the catalog entity existing, the resource being ready, the deployment being healthy, and the owner receiving the endpoint. "Request submitted" is not completion if the developer cannot use the result yet.

## 4. Discovering Pain Points with Evidence

Do not select a journey based on a single opinionated meeting or one vocal stakeholder. Combine interviews, workflow observation, and operational data.

### 4.1. Interviews Anchored on the Most Recent Event

Ask developers to walk through the last time they did the work:
- Where did they start?
- Which step required waiting?
- Who did they have to ask?
- Was any documentation inaccurate?
- Which step was error-prone or rejected?
- How did they know the request succeeded?
- What did they do when the workflow failed?
- Are there workarounds or personal scripts?

Asking about past behavior is usually more reliable than hypothetical questions like "if there were a new portal, would you use it?".

### 4.2. Observing Real Work

Shadowing a developer or pairing during a service creation can uncover:
- Copy/pasting from an old repository.
- Manual YAML edits.
- Waiting for IAM or network permissions.
- Searching for the right owner/approver.
- Re-running pipelines due to missing secrets.
- Filing tickets for the platform team to fix configuration.
- Not knowing where endpoints or logs live.

Record wait time and active work time separately. A workflow might take only 20 minutes of active work but lose three days in an approval queue.

### 4.3. Operational Data

You can mine:
- Ticket volume and lead time.
- CI pipeline failures/retries.
- Environment provisioning time.
- Number of handoffs between teams.
- Deployment frequency and change failure rate.
- Repeated support requests.
- Share of resources missing owner/labels.
- Time from repo creation to first deployment.
- Number of services using standard templates.

Data must have clear definitions and measurement windows; do not infer causation from correlation alone.

### 4.4. Evidence Log

| Observation | Evidence | Impact | Confidence |
| --- | --- | --- | --- |
| Creating a new service takes many steps | 6 shadowing sessions, 4 tickets | Waiting on platform team and copying configs | High |
| Teams do not know resource owners | Audit/catalog mismatch | Slow handoffs and cleanup | Medium |
| CI fails due to missing secrets | Pipeline logs of pilot candidates | Rework and retries | High |
| Developers do not use the portal | Analytics and interviews | Unclear UX/fit | Medium |

Confidence helps avoid turning a single anecdote into a general conclusion. Record contradictory evidence as well.

### 4.5. Do Not Choose Pain Simply Because It Is Easy to Measure

A journey with simple event tracking but low value should not win automatically. Measurement should serve the decision, not dictate the need.

## 5. Mapping the Current Journey (As-Is)

Before designing the to-be state, describe how developers get the work done today.

### 5.1. Common Steps When Creating a Service

1. Find documentation or a sample repository.
2. Copy the repository and rename it.
3. Create a CI pipeline.
4. Request workload identity, secrets, or permissions.
5. Register in the service catalog.
6. Open tickets to create namespace/network/database.
7. Configure deployment manifests.
8. Create dashboards, alerts, and runbook.
9. Deploy to staging.
10. Find URLs, logs, and error handling procedures.

Not every organization has all of these steps. Observe the actual process of pilot candidates.

### 5.2. Service Blueprint

| Stage | Developer action | Behind-the-scenes system/team | Pain or delay |
| --- | --- | --- | --- |
| Discover | Find template | Docs/catalog | Unclear which templates are still supported |
| Create | Create repo | Source control | Copying old configurations |
| Register | Declare owner | Catalog/identity | Unclear owner field |
| Provision | Request resource | Platform/cloud team | Tickets and approval queues |
| Configure | Set up CI/secrets | CI/IAM | Missing permissions or wrong secret |
| Deploy | Run pipeline | Kubernetes/runtime | Missing standard manifests |
| Operate | Find logs/alerts | Observability | No default dashboard |

### 5.3. Measuring Time by Stage

Separate:
- Active time: developer actively performing actions.
- Wait time: waiting on queues, approvals, or dependencies.
- Rework time: fixing errors and redoing steps.
- Handoff time: time spent transferring responsibility.
- End-to-end elapsed time: from trigger to outcome.

If you only measure active time, you may miss the largest delays that the IDP needs to eliminate.

### 5.4. Identifying Variations

One team may create a service from a template, another copies an old repo; one workload needs a database, another does not. Categorize variants to see which journey is common enough for a golden path and which variants need extensions.

## 6. Building a List of Candidate Journeys

A candidate should be written as a statement describing the job and outcome, not just a capability name.

| Candidate journey | Trigger | Verifiable outcome |
| --- | --- | --- |
| Create a new HTTP service | Product needs a new service | Repo/catalog/staging deployment ready |
| Create a preview environment | Pull request opened | Preview URL active and auto-expires |
| Provision a staging database | Team needs persistent data | DB has owner, access, and backup policy |
| Onboard service to observability | Service heading to staging/prod | Logs, metrics, alerts, and runbook linked |
| Production release | Release approved | Deployment complete, rollout and rollback evidenced |
| Create queue/topic | Service needs async messaging | Topic/queue has ACL, quota, and ownership |
| Retire service | Service no longer in use | Resources handled per retention and audit |

### 6.1. Journeys with Clear Triggers

A journey with a specific trigger and completion helps define the cohort, instrumentation, and success criteria. "Improve developer experience" is a broad goal; "reduce time from staging database creation request to usable connection" is a verifiable candidate.

### 6.2. Avoid Bundling Too Many Distinct Jobs

"Onboard everything" may include service creation, access, security review, deployment, monitoring, and cost setup. Split into journeys with separate outcomes, then choose the single highest-value journey.

### 6.3. Distinguish New Journeys from Improved Journeys

You do not necessarily have to choose a workflow that never existed before. You can pick a high-pain step in an existing workflow and improve it, provided the outcome is important enough and observable.

## 7. Criteria for Selecting the First Journey

A strong candidate balances value, reach, feasibility, repeatability, strategic fit, and risk.

### 7.1. Value to Developers

- Reduce wait time.
- Reduce repetitive actions.
- Reduce configuration errors and rework.
- Reduce the number of handoffs.
- Enable developers to self-serve without understanding every infrastructure detail.
- Provide clear feedback and status.
- Make the right way the easiest way.

### 7.2. Value to the Organization

- Standardize ownership and metadata.
- Increase security/compliance coverage.
- Reduce support toil.
- Increase deployment throughput.
- Reduce cloud waste and ownerless resources.
- Establish observability and auditability.
- Reduce operational risk.

### 7.3. Reach and Frequency

Prioritize journeys performed by many developers or carrying high cost/risk. However, do not automatically pick the use case with the most users if it is overly complex or occurs only once.

### 7.4. Feasibility

Consider:
- Do dependent systems already have stable APIs?
- Does the platform team have the permissions and capacity to integrate?
- Are approval and security requirements clear?
- Can the golden path produce an end-to-end outcome?
- Is baseline data available?
- Is there a cohort ready to try it?
- Can it be rolled back or operated manually if the pilot fails?

### 7.5. Repeatability and Leverage

A journey with a repeating pattern across multiple teams easily becomes a reusable golden path. If a workflow is specific to one service or requires many exceptions, it may not fit as the first journey.

### 7.6. Risk and Blast Radius

The first journey should limit scope and have failure handling. Creating a staging service is usually easier to control than automating production network or admin permission changes. Still, account for risks in existing systems and mandatory controls.

## 8. Candidate Prioritization Scorecard

A scorecard enables consistent discussion; it does not replace judgment or mandatory requirements.

### 8.1. Example Scoring Scale

Score each criterion from 1 to 5:
- Developer pain: severity of the pain.
- Reach: number of teams/developers who can benefit.
- Frequency: how often the job occurs.
- Business value: savings, throughput, or risk reduction.
- Feasibility: ability to deliver within pilot scope.
- Reusability: degree of reuse across teams.
- Measurement: ability to obtain baseline and outcome evidence.
- Risk: difficulty controlling blast radius; higher score means lower/well-controlled risk.

Weights can be used to reflect strategy, but they must be transparent. Illustrative example:

| Criterion | Weight |
| --- | ---: |
| Developer pain | 20% |
| Business value | 20% |
| Reach and frequency | 15% |
| Feasibility | 15% |
| Reusability | 10% |
| Measurement confidence | 10% |
| Risk controllability | 10% |

Total score can be calculated as the weighted sum of criteria. Never use a numerical score to bypass mandatory security, compliance, or operational readiness requirements.

### 8.2. Example Scorecard

| Candidate | Pain | Reach | Value | Feasibility | Reuse | Measurement | Risk control |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Create staging HTTP service | 5 | 5 | 5 | 4 | 5 | 5 | 4 |
| Preview environment | 4 | 4 | 4 | 3 | 4 | 5 | 3 |
| Production release automation | 4 | 4 | 5 | 2 | 4 | 4 | 2 |
| Onboard observability | 3 | 5 | 4 | 5 | 5 | 4 | 5 |
| Create production database | 4 | 3 | 5 | 2 | 3 | 4 | 2 |

Scores only illustrate how to compare candidates. In other organizations, results will vary based on pain evidence, capability maturity, and risk.

### 8.3. Mandatory Gates

Even with a high score, a candidate should not enter pilot if:
- There is no accountable resource owner.
- Identity/authorization is unverified.
- There is no rollback/cleanup path.
- Data/security requirements remain unclear.
- Nobody operates the workflow.
- Success criteria cannot be defined.
- It depends on a system lacking an owner or API support.

### 8.4. Confidence and Unknowns

Record the confidence level for each score. A scorecard with high scores largely built on assumptions needs additional discovery. Do not feign precision with a single total number.

## 9. Choosing the First Scope: Small Enough to Pilot, Big Enough to Matter

A good journey is neither so broad that it cannot be completed nor so narrow that it only proves a button click.

### 9.1. Defining a Thin Vertical Slice

Example journey for creating an HTTP service:
- Select a supported template.
- Enter service name, owner team, and repository.
- Create repository with CI skeleton.
- Register catalog entity.
- Provision staging namespace.
- Apply labels, quota, and workload identity.
- Deploy hello-world service.
- Provide URL, logs, metrics, and runbook link.

This is a vertical slice because it traverses the entire chain so the developer receives a usable service.

### 9.2. Limiting Variants

The first pilot can limit to:
- One language/runtime.
- One deployment target.
- One environment.
- One database profile or no database.
- One identity/approval group.
- One template version.

Document exclusions explicitly so the pilot does not bloat as every team asks for exceptions.

### 9.3. Do Not Cut Mandatory Controls

You may defer supporting production or multiple runtime profiles, but you must not drop ownership, secrets handling, access controls, audit, or cleanup if they are required for staging workloads. Small scope must still maintain a safety baseline.

### 9.4. Define Done by Outcome

"Template created successfully" is a technical milestone. The journey is complete when the developer can deploy, find the endpoint, view telemetry, and know the owner/support path. Define completion from the user's perspective.

## 10. Hypothesis and Success Criteria

Before building the pilot, write a falsifiable hypothesis.

### 10.1. Sample Hypothesis

"If we provide a golden path for creating an HTTP service covering repository, catalog registration, staging namespace, and first deployment to three backend teams, then median time-to-first-deployment will decrease by at least 40% compared to baseline, at least 80% of pilot journeys will complete without manual tickets, and deployment failure rate will not increase."

Numbers must be calibrated to the actual baseline; this is an example, not a default target.

### 10.2. Hypothesis Must Specify Target and Conditions

State clearly:
- Which cohort.
- Which journey.
- Measurement timeframe.
- Baseline.
- Outcome metric.
- Guardrail metric.
- Success/failure conditions.
- How missing data is handled.

### 10.3. Leading and Lagging Indicators

Leading indicators:
- Template selection.
- Request acceptance.
- Step completion.
- Time in queue.
- First successful deployment.
- Help requests during the journey.

Lagging indicators:
- Adoption across services.
- Deployment frequency.
- Support toil.
- Change failure rate.
- Developer satisfaction.
- Cost/resource hygiene.

Do not use leading indicators such as portal visits to claim an outcome has been achieved.

### 10.4. Guardrails

Examples:
- Zero cross-tenant access.
- Zero ownerless resources created.
- Zero credentials appearing in logs.
- Failed provisioning rate below threshold.
- Cleanup/TTL functioning.
- On-call load does not exceed capacity.
- Shared platform SLO does not degrade.

## 11. Baseline: Measuring Before Changing

Without a baseline, the team can only say "developers feel it's faster" and struggle to prove the degree of improvement.

### 11.1. Baseline for the Journey

Measure over at least one representative period:
- End-to-end elapsed time.
- Active work time.
- Wait time on approvals/platform tickets.
- Number of handoffs.
- Number of manual steps.
- Retries/rework.
- First deployment success rate.
- Support requests.
- Developer confidence/satisfaction.
- Resource/policy compliance at completion.

### 11.2. Exact Metric Definitions

Examples:
- Time-to-first-deployment: from when the journey starts to the first healthy and reachable deployment.
- Completion rate: journeys reaching definition of done divided by journeys started, within the cohort/time window.
- Self-service completion: journeys completed without manual platform team intervention.
- Handoff count: number of times responsibility transfers between individuals/teams during a journey.

### 11.3. Do Not Mix Different Cohorts

A simple service without a database will naturally be faster than one needing private networking and secrets. Segment by profile, runtime, environment, or complexity for fair comparisons.

### 11.4. Qualitative Baseline

Alongside numbers, record:
- Perceived developer effort.
- Confusing steps.
- Hard-to-find documentation.
- Confidence level while operating.
- Reasons for using workarounds.

A fast journey where developers do not understand the status or fear creating the wrong resource is still not a good experience.

## 12. Selecting Design Partners and the Pilot Cohort

The pilot group determines learning speed. Do not pick only teams friendly with the platform team or only the highest-skilled engineers.

### 12.1. Cohort Selection Criteria

- Have real demand during the pilot window.
- Represent the target persona/stack.
- Have an owner and sponsor.
- Willing to share workflow/baseline data.
- Able to provide fast feedback.
- Have workloads safe enough for experimentation.
- Lack poorly understood special dependencies.
- Comparable to the current journey.

### 12.2. Combine Early Adopters and Representative Users

Early adopters help spot technical issues quickly. Representative users test whether the journey works for typical developers. Piloting only with experts can produce overly optimistic adoption results.

### 12.3. Design Partner Agreement

Agree on:
- Problem and scope.
- Pilot duration.
- What the platform provides.
- What the pilot team must prepare.
- Data collected and access permissions.
- Feedback/support channels.
- Success/stop criteria.
- Who makes the expansion decision.

### 12.4. Do Not Use the Pilot to Force Adoption

A pilot is an opportunity to learn and validate. If the platform is not yet stable, do not force teams to abandon their current workflow. Provide a clear fallback to avoid impacting delivery.

## 13. Platform Readiness Before Inviting the Pilot

A journey may offer great value yet remain unready because underlying dependencies are unstable.

### 13.1. Technical Readiness

- Versioned APIs and templates.
- Provisioning workflow has idempotency and status.
- Retries, timeouts, and cancellation defined.
- Ownership and tenant context verified.
- Policy checks run before side effects.
- Quotas and rate limits enforced.
- Secrets absent from repos/logs.
- Observability and audit include correlation IDs.
- Cleanup/TTL and orphan handling present.
- Rollback or recovery path tested.

### 13.2. Operational Readiness

- Capability owner and on-call assigned.
- Runbook and escalation ready.
- Health dashboard available.
- Support intake and triage established.
- Known limitations documented.
- Maintenance windows defined.
- Backup/restore if stateful.
- Incident communication plan ready.
- Capacity and quota headroom verified.

### 13.3. Product Readiness

- Persona and problem statement defined.
- Journey map and definition of done documented.
- UX copy and error messages reviewed.
- Documentation/quickstart available.
- Example project ready.
- Feedback channel open.
- Success metrics/instrumentation live.
- Pilot agreement and support plan agreed.

### 13.4. Readiness Does Not Mean Perfection

A pilot can begin with a small feature set, provided limits are known, fallbacks exist, and safety gates are intact. Label features beta/preview and make support ownership clear.

## 14. Designing the Golden Path Around the Journey

A golden path is a supported route with opinionated defaults and guardrails. It should reduce unnecessary decisions while still allowing bounded extensions.

### 14.1. Sample Flow

~~~mermaid
flowchart TD
    Start["Developer needs a new service"] --> Discover["Choose supported service profile"]
    Discover --> Inputs["Provide service name, owner and repo"]
    Inputs --> Validate["Validate identity, naming and policy"]
    Validate --> Repo["Create repository from template"]
    Repo --> Catalog["Register service and ownership"]
    Catalog --> Provision["Provision staging namespace and identity"]
    Provision --> Deploy["Run first deployment"]
    Deploy --> Ready["Show endpoint, logs, metrics and runbook"]
    Ready --> Feedback["Collect feedback and journey metrics"]
    Validate -->|Invalid input| Explain["Show actionable correction"]
    Provision -->|Failure| Recover["Retry, cancel or route to support"]
    Deploy -->|Failure| Recover
~~~

### 14.2. Minimize Inputs

Ask only for information the developer knows and must decide. Resolve tenant, owner group, policy profile, region, and cost center from registries whenever possible. If approval is needed, explain why and the expected wait.

### 14.3. Opinionated Defaults

Defaults should include:
- Supported runtime/version.
- Secure base image.
- Health/readiness probes.
- Resource requests/limits.
- Workload identity.
- Secrets integration.
- Logging/metrics.
- Ownership labels.
- Deployment pipeline.
- Cleanup/lifecycle policy.

### 14.4. Error Messages Are Part of the Journey

Messages should state:
- Which step failed.
- Why it failed.
- Whether any side effects occurred.
- Whether retry/cancel is possible.
- Who can help.
- Correlation/operation ID.
- Next action.

### 14.5. Preserve Controlled Escape Hatches

A golden path is not a rigid lockbox. Allow extensions via supported interfaces, policy reviews, or capability variants. Avoid creating hidden manual paths that force developers to ask the platform team to finish the final step.

## 15. Journey Ownership and Cross-Team Dependencies

An end-to-end journey typically spans multiple teams. Without a coordinating owner, each capability may work individually while the overall experience remains broken.

### 15.1. Journey Owner

The journey owner is accountable for:
- Definition of done.
- Cross-team dependency map.
- Developer experience.
- End-to-end SLOs/metrics.
- Feedback prioritization.
- Documentation.
- Incident/issue triage.
- Rollout decisions.

The journey owner does not necessarily own every underlying service.

### 15.2. Capability Owners

Examples:
- Developer portal owner.
- Template/source-control integration owner.
- Catalog owner.
- Identity/provisioning owner.
- Kubernetes/platform runtime owner.
- CI/CD owner.
- Observability owner.
- Security/policy owner.

Each dependency needs a contact, API contract, SLO, or support expectation.

### 15.3. Dependency Map

~~~mermaid
flowchart LR
    Journey["Create and deploy service journey"] --> Portal["Portal/API"]
    Journey --> Template["Template service"]
    Journey --> Catalog["Service catalog"]
    Journey --> Identity["Identity and policy"]
    Journey --> Runtime["Runtime provisioning"]
    Journey --> CI["CI/CD"]
    Journey --> Observe["Observability"]
    Template --> Source["Source control"]
    Runtime --> Cloud["Cloud/Kubernetes"]
    CI --> Registry["Artifact registry"]
    Observe --> Telemetry["Logs/metrics/traces"]
~~~

### 15.4. Handoffs Must Be Visible

If a step requires security approval, the status and owner of that handoff must appear inside the journey. Do not let developers drop tickets into a queue with no SLA or visible assignee.

### 15.5. Escalation

Identify:
- Journey owner.
- Capability owner.
- Platform on-call.
- Security approver.
- Product sponsor.
- Fallback path during dependency outages.

## 16. Designing the Measurement Plan for the Journey

The measurement plan must be agreed upon before inviting the cohort. Without instrumented events or a baseline, the team struggles to separate product issues from operational issues.

### 16.1. Event Model

A journey can emit events:
- journey.started
- template.selected
- input.validation_failed
- repository.created
- catalog.registration_completed
- resource.provisioning_started
- resource.provisioning_completed
- deployment.started
- deployment.healthy
- journey.completed
- journey.cancelled
- support.requested

Each event should carry event ID, timestamp, journey ID, actor class, verified tenant/team/service scope, step, outcome, and correlation ID. Collect only attributes necessary for measurement goals.

### 16.2. Event Semantics

Define clearly what each event means:
- repository.created emits only when source control confirms the repo exists.
- deployment.healthy emits only when health criteria pass, not when the pipeline ends.
- journey.completed emits only when the definition of done is satisfied.
- support.requested distinguishes proactive user help requests from automated alerts.

If teams emit events with different semantics, metrics cannot be compared.

### 16.3. Cross-System Correlation

Use journeyId/operationId to connect portal, catalog, workflow, CI, providers, and runtime. Avoid using email or raw user identity as a metric dimension unless needed. Event payloads must include backend-verified tenant context.

### 16.4. Instrumentation Coverage

Before pilot, check:
- Do all key steps have start/complete/failure events?
- Are wait time and active time separated?
- Can retries and duplicate events be identified?
- Can deployments be linked to commit/artifact digests?
- Can drop-off points in the journey be identified?
- Are event losses or collector outages detectable?

### 16.5. Data Minimization

Do not collect secrets, source code, raw command outputs, or customer payloads to measure adoption. For interviews/surveys, explain what data is recorded, who views it, and retention limits.

## 17. Metrics Suite: Adoption, Outcome, Quality, and Guardrails

A balanced metrics suite measures usage, achieved value, and journey quality together.

### 17.1. Adoption Metrics

| Metric | Suggested definition | Question |
| --- | --- | --- |
| Eligible teams | Teams with a fitting use case | Who is in the adoption denominator? |
| Activation rate | Eligible teams completing the journey at least once | Is anyone actually starting? |
| Journey completion rate | Journeys reaching definition of done / journeys started | Are users finishing? |
| Repeat usage | Teams using the journey again | Is there enough value to return? |
| Golden-path share | New services via golden path / in-scope new services | Is adoption changing behavior? |
| Drop-off by step | Journeys stopping at each stage | Which step causes friction? |
| Self-service completion | Completed without manual platform intervention | How self-service is it? |

Do not mechanically include teams with no demand during the period in the denominator. The eligible cohort must be defined upfront.

### 17.2. Developer Outcome Metrics

- Time-to-first-deployment.
- End-to-end provisioning lead time.
- Active developer time.
- Wait time/handoff count.
- Rework and retry rate.
- First-time success rate.
- Time-to-recover from journey failure.
- Developer satisfaction or confidence.
- Tickets required per journey.

### 17.3. Platform Quality Metrics

- Provisioning success rate.
- Workflow p50/p95 duration.
- API latency/error rate.
- Queue wait.
- Template failure rate.
- Deployment health.
- Resource drift.
- Quota denials.
- Orphan resource count.
- Platform incident rate.

### 17.4. Guardrail Metrics

- Security/policy violations.
- Cross-tenant access attempts.
- Failed cleanup/TTL.
- Leaked credentials or secret misconfigurations.
- Resource cost per successful journey.
- Shared platform SLO impact.
- On-call/support load.
- Change failure rate.

### 17.5. Do Not Optimize a Single Metric in Isolation

Reducing time-to-first-deployment by removing mandatory approvals can increase risk. Boosting completion by automatically marking success upon resource creation can mask deployment failures. Always read outcomes alongside guardrails.

## 18. Defining the Funnel and Analyzing Drop-Off

A funnel reveals where developers fail to start, abandon, or fail mid-flow.

### 18.1. Sample Journey Funnel

~~~mermaid
flowchart TD
    Eligible["Eligible developers/teams"] --> Discovered["Journey discovered"]
    Discovered --> Started["Journey started"]
    Started --> Configured["Inputs validated"]
    Configured --> Provisioned["Resources ready"]
    Provisioned --> Deployed["First deployment healthy"]
    Deployed --> Completed["Journey completed"]
    Started --> Abandoned["Abandoned or cancelled"]
    Configured --> Failed["Validation/provision failure"]
    Provisioned --> DeployFailed["Deployment failed"]
~~~

### 18.2. Reading the Funnel Correctly

- Low discovery: unclear awareness, navigation, or eligibility.
- Low start despite high discovery: insufficient value proposition or trust.
- Input validation drop-off: poor schema, docs, or defaults.
- Provisioning failure: integration, permissions, quota, or provider issues.
- Deployment failure: template, CI, runtime config, or image issues.
- Low completion after deploy: endpoints/telemetry/docs insufficient for developers to proceed.

Do not assume every drop-off is a UX issue. Sometimes the workflow is right to block an invalid request.

### 18.3. Cohorts and Segmentation

Segment by:
- Team maturity.
- Runtime/language.
- Service profile.
- Environment.
- First-time vs repeat user.
- New hire vs experienced developer if relevant and permitted by privacy policy.
- Region/cell.
- Dependency type.

Compare similar cohorts so complexity differences are not misattributed to platform quality.

### 18.4. Abandonment Can Be a Valid Outcome

Developers may stop because they realize the service is not needed yet, requested the wrong scope, or picked the wrong capability. Distinguish abandoned, cancelled by user, denied by policy, and failed by platform.

## 19. Qualitative Feedback and Usability Testing

Numbers tell what happened; feedback explains why.

### 19.1. Feedback Prompts

After the journey, ask briefly:
- What job were you trying to complete?
- Which step was clearest?
- Which step made you stop or ask someone else?
- Did the result match what you needed?
- Do you feel confident operating the service after creation?
- Will you use it again next time? Why?
- Which steps do you still perform outside the platform?

### 19.2. Usability Observation

Have developers perform the task without step-by-step coaching. Observe:
- Can they find the journey?
- Do they understand inputs and defaults?
- Do they misread any status?
- Do error messages guide resolution?
- Can they find endpoints/logs/runbooks?
- Can they resolve common errors on their own?

### 19.3. Categorizing Feedback

- Discoverability: unable to find capability.
- Comprehension: unclear terminology or inputs.
- Trust: unclear what the platform does to resources.
- Control: unable to cancel/rollback.
- Reliability: workflow fails or is slow.
- Fit: golden path does not support the use case.
- Support: unclear who to ask.
- Value: journey does not improve the work.

### 19.4. Do Not React by Adding Every Option

A feature request may be a symptom of poor defaults or missing docs. Before adding an option, assess the job and frequency. Every variant expands the test matrix and maintenance burden.

### 19.5. Close the Loop

Every piece of feedback needs a disposition: fix now, backlog, document limitation, reject with rationale, or investigate. Pilot participants should know how their feedback was handled.

## 20. Pilot Execution: Controlled Trial

A pilot should have a bounded timeframe, defined cohort, owner, and support model.

### 20.1. Pilot Charter

State clearly:
- Problem/hypothesis.
- Journey scope and exclusions.
- Pilot cohort.
- Start/end dates.
- Baseline and metrics.
- Technical/operational readiness.
- Support channel.
- Known limitations.
- Guardrails.
- Stop conditions.
- Decision owner.

### 20.2. Kickoff

During kickoff:
- Demo the journey end-to-end.
- Clarify eligibility.
- Explain permissions, resource lifecycle, and cost.
- Show cancel/retry/support paths.
- Share the definition of done.
- Explain how to submit feedback.
- State how to fall back to the existing workflow if needed.

### 20.3. Assisted Pilot vs. Self-Service Pilot

An assisted pilot lets the platform team observe closely and help, but every intervention must be logged. Once the flow stabilizes, run a self-service pilot to see whether developers complete it unassisted.

### 20.4. Daily/Weekly Review

Track:
- Journeys started/completed.
- Failures and drop-offs.
- Queue/latency.
- Support requests.
- Guardrails.
- Unresolved feedback.
- Blockers from dependency owners.

Do not turn the pilot into a long daily status meeting; reviews should drive decisions or action owners.

### 20.5. Incidents During the Pilot

When the pilot causes impact:
- Pause intake if needed.
- Protect resources/data.
- Determine blast radius.
- Notify the cohort.
- Use runbooks and rollback.
- Gather evidence.
- Separate platform defects from input/policy denials.
- Reopen only once the stop condition is resolved.

## 21. Rolling Out in Waves

A good rollout expands scope based on readiness and evidence, not solely on a calendar schedule.

### 21.1. Suggested Waves

1. Internal dogfood: platform team and one of their own services.
2. Design partners: 2–3 teams with clear pain and fast feedback.
3. Representative pilot: additional representative teams/stacks.
4. Opt-in availability: open to all eligible teams.
5. Default path: golden path becomes the recommended default.
6. Standardized adoption: embedded in onboarding and service lifecycle governance.

Not every organization needs all six waves. Pick waves fitting risk and size.

### 21.2. Readiness Gates Between Waves

Before expanding, verify:
- Success criteria met.
- Guardrails intact.
- Failure modes handled.
- Sufficient support/on-call capacity.
- Docs and quickstarts complete.
- Dependency owners committed.
- Feedback backlog has owners.
- Capacity forecast meets the next cohort.

### 21.3. Expand by Eligibility

Do not send a blanket announcement to all teams if a capability only supports one runtime or region. Portal/catalog should state eligibility and unsupported cases clearly.

### 21.4. Canary Rollout

Open the capability to a small group or single cell first. Monitor error rate, completion, latency, and support load; expand cohorts incrementally. If a guardrail breaches its threshold, pause rollout.

### 21.5. Rollout Is Not Adoption

Enabling a feature does not mean users gain value. After each wave, measure activation, completion, repeat usage, and outcomes.

## 22. Change Management and Communication

Adoption requires shifts in behavior, documentation, and expectations across developers, platform, and support teams.

### 22.1. Messaging by Need

Communications should state:
- Which job is supported.
- Who should use it.
- Expected outcome.
- Expected time/conditions.
- Current limitations.
- How to start.
- Where to get support.

Do not merely list platform features or technologies.

### 22.2. Enablement Assets

- Quickstart completable in a short timeframe.
- Example repository.
- Short demo/video.
- Troubleshooting guide.
- FAQ and known limitations.
- Office hours.
- Migration guide from old workflows.
- Runbook for platform support.

### 22.3. Champion Network

Representative developers can help test journeys, share experiences, and spot team differences. Champions do not replace support/on-call and should not become single points of operational knowledge.

### 22.4. Onboarding Integration

Once the journey stabilizes, integrate it into:
- Developer onboarding.
- Service creation checklists.
- Architecture reviews.
- Repository templates.
- Internal docs.
- Team enablement sessions.

Do not turn a beta pilot into mandatory policy before reliability and the support model are mature.

### 22.5. Sunsetting Old Workflows

Only deprecate an old workflow when:
- Golden path meets readiness.
- Migration path exists.
- Exceptions are defined.
- Owners/support are notified.
- Existing resources remain supported.
- Cutoff dates and escalation are clear.

## 23. Product Iteration After the Pilot

A pilot does not end at a demo. It produces an evidence-backed backlog.

### 23.1. Prioritizing Feedback

Categorize:
- Blocker: prevents journey completion or introduces risk.
- High friction: causes frequent abandonment or interventions.
- Coverage gap: lacks support for a clearly needed profile.
- Enhancement: improves convenience without blocking outcomes.
- One-off customization: single use case with high maintenance cost.

### 23.2. Distinguishing Bugs, Usability, and Scope Gaps

- Bug: behavior diverges from contract.
- Usability: behavior is right but hard to understand or locate.
- Scope gap: journey does not yet support the use case.
- Policy denial: request is not permitted.
- Dependency outage: underlying capability unavailable.
- Training gap: user unfamiliar with the workflow.

Each category has a different owner and resolution path.

### 23.3. Choosing High-Leverage Fixes

Prioritize fixes that reduce pain across journeys—such as better error messages, idempotency, or status visibility—before custom options for one team. However, security and critical defects always take priority regardless of reach.

### 23.4. Versioning and Compatibility

Template/API changes require versioning, migration guidance, and compatibility windows. Do not break pilot services while improving the golden path.

### 23.5. Retesting After Fixes

Use reproduction cases and representative cohorts. A fix that raises completion while introducing a policy regression is not a success.

## 24. When to Expand, Iterate, or Stop?

Decisions must be grounded in outcomes, guardrails, and readiness.

### 24.1. Expand

Expand when:
- Evidence supports the hypothesis.
- Completion/repeat usage meets targets.
- Developer outcomes improve.
- Guardrails remain within bounds.
- Support/on-call capacity is sufficient.
- Journey is reusable.
- Dependencies and docs are ready.

### 24.2. Iterate

Iterate when:
- Value is clear, but drop-offs occur at specific steps.
- A dependency creates significant wait time.
- Journey fits one profile well but not another.
- Feedback shows unclear errors/status/ownership.
- Metrics lack coverage but can be instrumented further.

### 24.3. Pause

Pause intake when:
- A security/policy guardrail is breached.
- Provisioning failures leave hard-to-clean side effects.
- Shared platform SLO is degraded.
- Owner/on-call cannot support.
- A provider dependency is experiencing an outage.
- Metrics show false successes or data integrity issues.

### 24.4. Stop or Choose Another Candidate

Stop when:
- Discovery reveals the pain is insignificant.
- Developers do not return even when the flow is stable.
- The journey fails to outperform the existing workflow.
- Cost/complexity outweighs value.
- Dependencies cannot be resolved within a reasonable horizon.
- Another candidate offers higher value and feasibility.

Stopping a pilot is not a failure if it prevents large investment in a journey without demand.

## 25. Case Study: Choosing New Service Creation Over a Comprehensive Portal

### 25.1. Context

A platform team wants to boost IDP adoption. Three proposals exist:
- Build a new portal with an overview dashboard.
- Automate production releases.
- Standardize the HTTP service creation journey through first staging deployment.

Discovery with eight developers across four teams shows:
- Creating a new service typically takes 1–3 days elapsed time.
- Much time is spent waiting on repo setup, catalog registration, namespaces, and CI permissions.
- Developers copy from old services, leading to inconsistent labels and observability.
- Production releases involve multiple approvals and risk; baseline data is insufficient to pilot automation.
- The portal dashboard looks nice but does not address the main bottleneck.

### 25.2. Candidate Comparison

| Candidate | Value | Feasibility | Measurement | Risk | Decision |
| --- | --- | --- | --- | --- | --- |
| Portal dashboard | Medium/unclear | High | Hard to tie to outcomes | Low | Defer |
| Production release automation | High | Low | Partial baseline | High | Continue discovery |
| Create service to staging | High | High | Clear | Controllable | Select for pilot |

### 25.3. Pilot Scope

- Three backend teams.
- One HTTP service template.
- Automated source control repo creation.
- Catalog registration with owner.
- One staging namespace.
- CI pipeline and deployment.
- Logs, metrics, endpoint, and runbook.
- Excludes production deployment and database provisioning.

### 25.4. Hypothesis and Metrics

Hypothesis: reduce median time-to-first-staging-deployment by at least 40%, complete 80% of journeys self-service, with no increase in failed deployment rate.

Metrics:
- Journey completion.
- Time-to-first-healthy-deployment.
- Queue wait and manual handoffs.
- Retries/provisioning failures.
- Owner/metadata completeness.
- Support interventions.
- Developer satisfaction.
- Cost/resource cleanup.

### 25.5. Illustrative Post-Pilot Results

After four weeks:
- Median time-to-first-deployment dropped from 2 days to 3 hours.
- 17/20 journeys completed.
- 14/17 completed without manual intervention.
- All three failures stemmed from source-control permission mapping.
- Required ownership labels reached 100%.
- Zero cross-tenant incidents.
- Developers gave positive feedback on status and endpoint discovery, though error guidance needed improvement.

Numbers are illustrative examples. Real decisions must rely on measured data and a defined cohort.

### 25.6. Decision

Expand to two additional teams after fixing permission mapping, improving error guidance, and confirming support capacity. Keep production release automation in discovery as risk and dependencies are not ready.

### 25.7. Lessons

- Journeys should be selected from recurring pain, not a feature list.
- A thin vertical slice proves end-to-end outcomes.
- Exclusions prevent pilot scope creep.
- Baselines and guardrails keep adoption numbers from misleading.
- Failures can surface critical dependency blockers to address before broader rollout.

## 26. Exercise: Selecting an IDP Adoption Journey

**Context:** An organization has 30 development teams. Developers routinely ask the platform team to create Kubernetes namespaces, CI runners, databases, and observability. The platform has a beta catalog and template engine, while provisioning APIs and support processes remain inconsistent.

Candidates:
- A: create a new HTTP service through staging deployment.
- B: create preview environments for every pull request.
- C: self-service database provisioning.
- D: production deployment/rollback automation.
- E: onboard services into observability.

### 26.1. Tasks

1. Identify persona, trigger, and job-to-be-done for each candidate.
2. Gather evidence on pain, frequency, wait time, and support toil.
3. Map the as-is journey and service blueprint.
4. Score value, reach, feasibility, reusability, measurement, and risk.
5. Define mandatory readiness gates.
6. Select one journey and bound a thin vertical slice.
7. Write a hypothesis and definition of done.
8. Establish baseline, leading, lagging, and guardrail metrics.
9. Choose design partners and a representative pilot cohort.
10. Design instrumentation and feedback.
11. Draft a pilot charter, stop conditions, and support plan.
12. Propose waves and readiness gates.
13. Define expand/iterate/pause/stop criteria.
14. Present a decision record and missing assumptions.

### 26.2. Solution Guidance

- Do not assume A is automatically best; compare using discovery evidence.
- E may offer high feasibility and leverage across many services.
- B has broad reach but requires TTL, cost controls, and cleanup.
- C has high value but complex security, networking, and backup requirements.
- D carries high risk and demands mature approvals, audit, and rollback.
- Choose a candidate with real pain, clear outcomes, feasible dependencies, and a ready cohort.
- If evidence is insufficient, run lightweight discovery before building.

## 27. Game Day: Validating the First Journey from the Developer Perspective

### 27.1. Hypothesis

"A developer in the target cohort can complete the journey independently from trigger to usable outcome, understand status, and handle common errors; the platform team can observe and support without intervening at every step."

### 27.2. Preparation

- Choose a journey and test cohort.
- Prepare staging environment and test identities.
- Enable event instrumentation/correlation.
- Document baseline workflow and known limitations.
- Assign support owner, rollback, and cleanup.
- Define guardrails and stop conditions.

### 27.3. Steps

1. Have the developer find the journey from the portal/catalog unguided.
2. Start the journey using their normal identity.
3. Enter service details and observe validation.
4. Track repository/catalog/resource provisioning.
5. Intentionally enter an invalid input to test error guidance.
6. Recover and proceed with deployment.
7. Locate endpoint, logs, metrics, and runbook.
8. Try cancelling a safe test operation.
9. Record active time, wait time, retries, handoffs, and support interventions.
10. Collect feedback immediately after the task.
11. Reconcile emitted events against actual resource state.
12. Verify ownership, quota, cleanup, and audit.
13. Review results with the journey owner and design partners.
14. Decide to fix, iterate, expand, or pause.

### 27.4. Passing Criteria

| What to prove | Evidence |
| --- | --- |
| Discoverability | Developer locates journey independently |
| Comprehension | Understands inputs, defaults, and expected result |
| Completion | Satisfies definition of done |
| Self-service | Manual interventions recorded and within target |
| Reliability | Workflow success/latency within thresholds |
| Recovery | Clear behavior on error/cancel/retry |
| Operability | Endpoint, logs, metrics, and runbook discoverable |
| Governance | Ownership, policy, and audit accurate |
| Measurement | Events correlate end-to-end and baseline comparable |
| Feedback | Issues assigned owners and dispositions |

## 28. Anti-Patterns When Selecting the First Journey

### 28.1. Choosing by Technology Interest

A feature may be exciting yet fail to address pain. **Start from the job and evidence**.

### 28.2. Choosing Too Broad a Journey

The pilot drags on with unclear value. **Pick an end-to-end thin vertical slice**.

### 28.3. Choosing Too Small a Task

A repo-creation button does not prove developers have a usable service. **Define completion by outcome**.

### 28.4. Piloting Only with Experts

Results skew optimistic and unrepresentative. **Mix early adopters with representative users**.

### 28.5. Skipping the Baseline

Improvement cannot be proven. **Measure before and after using consistent definitions and cohorts**.

### 28.6. Using Portal Visits as Adoption

Traffic does not equal completed work. **Measure activation, completion, repeat usage, and outcomes**.

### 28.7. Forcing Adoption Before Readiness

Developers lose trust and revert to workarounds. **Enforce readiness gates and provide fallbacks**.

### 28.8. Dropping Guardrails to Boost Completion

Creates security, cost, and operational debt. **Measure quality and safety alongside outcomes**.

### 28.9. Adding Every Feature Request

The golden path becomes complex and hard to maintain. **Prioritize by job, frequency, and leverage**.

### 28.10. No Journey Owner

Capability teams blame one another when the flow breaks. **Assign one accountable end-to-end owner**.

### 28.11. Pilot Without Stop Criteria

A risky trial lingers indefinitely. **Define pause/stop conditions before running**.

### 28.12. Confusing Rollout with Adoption

Granting access does not prove users receive value. **Track repeat usage and outcomes post-rollout**.

### 28.13. Failing to Close the Feedback Loop

Developers submit feedback without seeing outcomes. **Assign every feedback item a disposition and owner**.

### 28.14. Deprecating Old Workflows Too Early

Teams not yet migrated get blocked. **Sunset only once golden paths and migration support are ready**.

## 29. Pre-Build Journey Selection Checklist

1. Is the job-to-be-done clear?
2. Are persona and trigger defined?
3. Is pain backed by interview/observation/data evidence?
4. Have the as-is journey and handoffs been mapped?
5. Does the candidate have an observable end-to-end outcome?
6. Have reach and frequency been estimated?
7. Are developer value and organizational value stated clearly?
8. Have feasibility and dependencies been verified?
9. Are golden-path fit and reuse potential present?
10. Are risk and blast radius controlled?
11. Are mandatory security/ownership/operations gates in place?
12. Are journey scope and exclusions explicit?
13. Is definition of done framed around outcomes?
14. Is the hypothesis falsifiable?
15. Are baseline and metric definitions set?
16. Do guardrails have thresholds and owners?
17. Are design partners/cohort real and in-demand?
18. Has platform readiness passed review?
19. Are instrumentation and correlation ready?
20. Are journey owner and capability owners assigned?
21. Are support, on-call, and fallback ready?
22. Are pilot charter and stop conditions defined?
23. Is a feedback/disposition workflow ready?
24. Are rollout waves and readiness gates defined?
25. Are expand/iterate/pause/stop criteria clear?

## 30. Post-Pilot Pre-Expansion Checklist

1. Did cohort and eligibility match the plan?
2. Do baseline and pilot metrics share the same definitions?
3. Were completion and repeat usage measured?
4. Did time-to-outcome improve?
5. Were active time and wait time separated?
6. Are drop-offs explained step by step?
7. Were manual interventions recorded?
8. Was developer feedback categorized?
9. Did guardrails stay within thresholds?
10. Is there evidence for security, ownership, and cleanup?
11. Is support/on-call load acceptable?
12. Do dependencies have SLOs and owners?
13. Are known limitations published?
14. Were critical bugs fixed and retested?
15. Is there a template/API compatibility plan?
16. Can representative teams complete it independently?
17. Are documentation and quickstarts updated?
18. Does the next wave have readiness and capacity?
19. Is there a deprecation/migration plan for the old workflow?
20. Does the decision record contain evidence, owner, and review date?

## 31. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, the first journey is how the IDP proves it solves a real developer job. Start with an **evidenced job-to-be-done and pain**, map the current process, list candidates, and select based on developer value, business value, reach, feasibility, reusability, measurement confidence, and risk. Scorecards structure comparison, while mandatory gates ensure the journey never compromises security, ownership, or operational readiness.

A good first journey is a **thin vertical slice with an end-to-end outcome**: developers start from a need, follow a golden path, receive a usable result, and know how to operate and get support. Before the pilot, set a hypothesis, baseline, event model, success criteria, and guardrails; select representative design partners; run an assisted and then self-service pilot; read funnels, feedback, and platform metrics; and then decide to expand, iterate, pause, or stop.

Adoption is not proven by features built or portal visits. It is proven when developers finish work faster and with greater confidence, come back to use it again, and the organization maintains security, reliability, ownership, and cost controls. Choosing the right first journey lets the platform team learn from a concrete outcome, build trust, and scale golden paths on evidence rather than assumptions.
