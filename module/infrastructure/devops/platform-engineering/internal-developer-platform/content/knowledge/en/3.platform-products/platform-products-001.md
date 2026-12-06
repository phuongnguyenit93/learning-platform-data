# Managing an IDP as an Internal Product with Users and Expected Outcomes

> **Chapter:** Platform Products  
> **Scope:** Internal Developer Platform (IDP) in Platform Engineering.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why an IDP must be managed with a product mindset, from demand discovery to continuous improvement.
2. Distinguish direct users, stakeholders, and the jobs to be done (JTBD) that they need the IDP to support.
3. Translate developer pain points into value propositions, self-service features, and measurable outcomes.
4. Design the developer experience journey across service catalog, templates, resource provisioning, and deployment along the golden path.
5. Select metrics for experience, software delivery performance, adoption, and safety; and use them to make product prioritization decisions.
6. Describe the platform team's responsibilities in operating, supporting, communicating, and managing the lifecycle of the IDP product.

## 1. An IDP Is a Product Serving Developers

An **Internal Developer Platform (IDP)** is a collection of interfaces, workflows, and self-service capabilities that help development teams create, deploy, and operate software according to shared organizational standards. An IDP may include a web portal, command-line interface, APIs, a service catalog, software templates, and automation workflows. An IDP delivers value when users complete their work smoothly, not depending on how many tools the organization has deployed.

For example, a developer needs to deploy an order-processing service to a test environment. Before having a platform, they had to open multiple tickets to create a repository, grant permissions, set up CI/CD, provision a database, create a namespace, and configure monitoring. When these capabilities are packaged into a self-service journey, the developer selects a template, fills in the required parameters, tracks progress, and receives a service ready for deployment. The platform team still manages permissions, policies, and resources behind the scenes.

A product mindset raises recurring questions throughout:

- **Who is using it?** Which teams do users belong to, what is their experience level, and what are their requirements?
- **What job do they want to get done?** What barriers are making that work slow, confusing, or error-prone?
- **What does the IDP promise to deliver?** How will the standard path be faster, easier to learn, or safer?
- **What is the evidence of success?** Do users complete the job on their own, continue using it, and trust the results?
- **Who is responsible for improvement?** Who collects feedback, operates the service, and decides on feature lifecycles?

Treating an IDP as a product entails responsibilities for demand discovery, user experience, feature portfolio management, reliability, documentation, support, measurement, and change communication. The platform team has internal customers and a continuous product cycle, even when the IDP generates no direct revenue.

### 1.1. Three Value Layers of an IDP

| Layer | What do users receive? | Examples |
| --- | --- | --- |
| **Platform capabilities** | Reusable technical capabilities | Database provisioning, secret creation, deployment pipelines, system observability |
| **Product interfaces** | Consistent ways to consume platform capabilities | Catalog, templates, CLI, API, guides, dashboards |
| **Work outcomes** | Work completed with less waiting and lower risk | New service running in target environment, with owner, logs, alerts, and rollback procedure |

A catalog listing hundreds of services only reflects part of the interface. If users still have to ask who owns a service, where to request permissions, or how to handle a deployment error, the product has not yet delivered its full expected value.

## 2. Identifying Users and the Jobs They Need Done

"Developers" are not a homogeneous group. New hires need to learn conventions quickly; experienced developers want configuration autonomy; operations teams want to reduce repetitive requests; security teams want consistent controls. Needs may overlap, but success criteria differ.

| Group | Typical jobs or needs | Common barriers | Signs of value |
| --- | --- | --- | --- |
| **Application developers** — direct users | Create services, request resources, deploy, find logs | Many manual steps; missing documentation; waiting for support | Complete journey independently; short lead time; errors easy to self-resolve |
| **Tech leads / team leads** — users and influencers | Set up architecture, enforce team standards, manage services | Hard to identify owners, standards, and technical health | New services have consistent structure; easy governance |
| **SRE / on-call engineers** — users and operational partners | Take over operations, monitor SLOs, handle incidents | Missing telemetry, runbooks, rollback | Services have clear observability signals and incident handling paths |
| **Security / compliance** — stakeholders | Define permissions, standards, control evidence | Inconsistent configurations; manual checks | Automated and verifiable policies |
| **Engineering management / FinOps** — stakeholders | Evaluate productivity, utilization, and cost | Unclear investment impact; unowned resources | Clear outcome, cost, and accountability metrics |

Direct users shape the day-to-day experience of the IDP. Stakeholders set operational boundaries and organizational criteria. Both must be studied, while avoiding conflating stakeholder control requirements with the practical usage needs of developers.

### 2.1. Using Jobs to Be Done (JTBD)

A JTBD statement describes **situation → job → desired outcome**:

> When starting a new service for a business feature, I want to self-create the repository, pipeline, environment, and operational configuration from an approved template, so that I can focus on business logic and clearly know how to bring the service to production.

This statement helps define the product scope:

- **Inputs:** service name, owner, runtime type, resource needs, environment, responsible team.
- **Experience:** select template, preview resources, validate permissions, submit request, view progress, receive error remediation guidance.
- **Outputs:** repository, pipeline, declared resources, catalog metadata, baseline logs/metrics, documentation links, and appropriate deployment permissions.
- **Definition of done:** the user can run or deploy the sample application and knows how to continue operating it.
- **Exceptions:** needs not yet supported by the golden path have a request channel and a transparent review process.

For operations teams, the JTBD is different: "When receiving an alert from a new service, I want to look up the owner, dashboard, runbook, and recent changes so I can quickly identify who to coordinate with and how to recover." These two JTBDs may share the same catalog while producing different acceptance criteria.

### 2.2. Segmenting to Avoid Designing for an "Average Developer"

Useful segments include: teams creating new services frequently vs. occasionally; newcomers vs. experienced engineers; greenfield vs. legacy systems; workloads with sensitive data requirements vs. standard ones; 24/7 operations teams vs. small internal teams.

During discovery, observe users completing a task end-to-end. Record where they leave documentation, switch tools, wait for approvals, ask in chat, and troubleshoot errors. This data is far more specific than a generic question like "Do you like the developer portal?".

## 3. Defining Value and Expected Outcomes

A platform product needs a clear **value proposition**. For example:

> "Development teams can create and deliver a standard service to a target environment through a verifiable self-service journey; permission, observability, and operational requirements are built in from the start."

This promise establishes both speed and quality. To manage it, distinguish three concepts:

| Concept | Question | Examples |
| --- | --- | --- |
| **Output — feature deliverables** | What did the platform team ship? | Released Java template, database provisioning API, service catalog screen |
| **Outcome — change in user behavior/results** | How do users work better? | More teams successfully self-create services; reduced waiting time and manual effort |
| **Impact — organizational effect** | How does that benefit the organization? | Faster time to market; reduced support load; consistent operations |

An API with thousands of calls can still force users to file a ticket afterward. A portal with high login rates may still fail to increase completed journeys. Therefore, **usage activity is a diagnostic signal; job completion outcomes are the true measure of value**.

### 3.1. Writing Goals as Testable Hypotheses

Template:

> If we provide **[capability for segment]**, we expect **[behavior or outcome change]** because **[validated problem]**; measured by **[metric, denominator, timeframe]**, while maintaining **[guardrails]**.

Hypothetical example:

> If application teams can create HTTP services through a template with default pipeline and policies, the proportion of eligible services created entirely via self-service within the quarter will increase from 25% to at least 60%; p75 time from request initiation to first test deployment will drop from 3 business days to under 4 hours; without increasing failed deployment rates or incorrect permission grants.

These numbers are **illustrative target examples**, not universal benchmarks for every organization. Baselines, sample sizes, segments, and operational constraints must be measured before committing.

### 3.2. When Outcomes Conflict

- Automating resource provisioning increases speed but can generate uncontrolled costs. Design quotas, budgets, and resource expiration directly into the workflow.
- Standard templates improve operability but may lack flexibility for specialized systems. Provide an exception request path that captures rationale and review SLAs.
- Blocking deployments that miss security standards increases control but can cause delays if error messages are vague. Display check criteria and self-remediation guidance before blocking.
- Forcing all teams onto the IDP may boost "adoption" in reports while delaying work. Measure task completion capability, trust, and workaround frequency.

Good products make trade-offs, decision owners, and post-release impact observation explicit.

## 4. Designing the End-to-End Developer Journey

Start with the **developer journey**—the sequence of steps a user takes to accomplish a goal. Each step needs clear status visibility, appropriate access permissions, and an escape path when errors occur.

| Stage | What users need to do | Supporting IDP capabilities | Success criteria |
| --- | --- | --- | --- |
| **Discover** | Find services, owners, docs, standard templates | Service catalog, search, task-oriented documentation | Find accurate info and know the next step |
| **Bootstrap** | Create service from template | Software templates, name/owner validation, repository automation | Service has structure, metadata, and initial permissions |
| **Provision** | Obtain environment, database, queue, secrets | Self-service API, IaC workflow, policy/quota | Resources created, traced, and owned |
| **Deploy** | Deliver application to target environment | CI/CD, golden path, security checks, rollback | Successful deployment and known recovery path |
| **Operate** | Observe, support, and modify service | Dashboards, alerts, runbooks, catalog, ownership | Team can handle alerts and incidents |
| **Change / retire** | Upgrade template, transfer owner, delete resources | Dependency warnings, migration guides, deprovisioning workflow | No orphaned resources or unclear dependencies |

Illustrative journey diagram:

~~~mermaid
flowchart LR
    A["Search in catalog"] --> B["Select template"]
    B --> C["Configure and check policy"]
    C --> D["Auto-create source code + resources"]
    D --> E["Build and deploy"]
    E --> F["Monitor and operate"]
    F --> G["Improve or retire"]
    C -->|Insufficient permissions / exception| H["Explanation + request workflow"]
    D -->|Provisioning error| I["Status + remediation guide"]
    H --> C
    I --> D
~~~

### 4.1. The Golden Path Is an Experience Contract

A **golden path** (the standard path best supported by the platform) should clearly state:

- **Who it is for:** e.g., containerized HTTP services with clear ownership deploying to a standard Kubernetes environment.
- **What is provided:** template, pipeline, log/metric standards, role-based permissions, resource provisioning method, and operational docs.
- **What users must provide:** metadata, configuration parameters, contact details, environment choice, and resource tier.
- **Conditions and limits:** quotas, security policies, budgets, unsupported workload types.
- **How to get support:** where to view errors, support channels, handling responsibilities, exception request process.
- **How changes happen:** template versions, deprecation schedule, migration guides, and compatibility behavior.

A trustworthy golden path typically includes safe defaults, runnable documentation, and an "escape hatch" mechanism for legitimate needs outside its scope.

### 4.2. Action-Oriented Service Catalog

A catalog is valuable when metadata helps users find, understand, and act. A minimal service record can store name, component type, owner, repository, environments, dashboard links, runbooks, and key dependencies. **Authoritative data sources** and sync mechanisms must be designated; stale metadata erodes trust in the entire IDP.

Simple illustrative record (actual schema depends on the product):

~~~yaml
service:
  name: order-api
  owner: team-orders
  lifecycle: production
  repository: https://git.example.org/team-orders/order-api
  runbook: https://docs.example.org/runbooks/order-api
  dashboards:
    - https://observe.example.org/d/order-api
  dependencies:
    - order-db
~~~

Do not ask users to re-enter information the system already knows accurately—for example, owner can be derived from a managed repository. When manual input is required, validate it and explain why it is needed.

### 4.3. Self-Service APIs Must Have Operational UX

Consider a database provisioning request submitted via portal or CLI. Regardless of interface, users need to see the request ID, in-progress status, result, actionable errors, and how to cancel/deprovision resources. On the implementation side, workflows should have proper idempotency to prevent duplicates on retry; check permissions; write audit trails; handle failure states; and use secret references instead of leaking passwords in logs.

These properties are part of the product experience: an API returning "200 OK" with no way to know whether the resource is ready still leaves users stuck.

## 5. Discovering Demand and Prioritizing

The product roadmap should be grounded in observed problems. The platform team can start from four evidence sources:

1. **Task-based interviews:** ask developers to walk through the last time they created a service or requested permissions; ask what happened, wait times, and how failures were handled.
2. **Field observation:** sit with users executing a task, recording tool switches, steps requiring asking others, and documentation gaps.
3. **Operational data:** tickets, provisioning wait times, workflow failure rates, error types, recurring questions in support channels.
4. **Product telemetry:** where users start and drop off, stage durations, non-adopting segments, post-completion feedback.

Synthesize signals into a **problem statement**. For example: "New teams wait an average of two days for a namespace because only the ops team can currently create them manually, while 80% of requests use approved configurations." Then verify scope, root causes, and risks before selecting a solution.

### 5.1. Outcome- and Maintenance-Cost-Driven Decisions

An initial option comparison table:

| Product opportunity | Expected value | Assumptions to validate | Costs / risks to account for |
| --- | --- | --- | --- |
| HTTP service template | Reduce bootstrap time and misconfigurations | Many teams share the same service structure | Runtime maintenance, dependency updates |
| Self-service database provisioning | Reduce tickets and wait times | Most requests follow repeatable configs | Quotas, data security, operational cost |
| Catalog with owners and runbooks | Reduce time to find support contacts | Metadata is accurate and kept updated | Data sources, sync, lifecycle management |
| Dedicated IDP dashboard | Clarify product health | Metrics tie directly to concrete decisions | Instrumentation, missing / skewed data |

When prioritizing, weigh **pain severity**, **number of affected users**, **expected impact**, **evidence confidence**, **build and maintenance effort**, **risks**, and **dependencies**. Scoring scales can structure discussion, but rationale and data must be documented to avoid turning scores into false precision.

In particular, reliability, security, and operability items may need top priority even if few users directly "vote" for them.

### 5.2. Designing the Product Feedback Loop

~~~mermaid
flowchart TD
    A["Observe problems and baseline"] --> B["Formulate outcome hypothesis"]
    B --> C["Design small experiment"]
    C --> D["Release to pilot group"]
    D --> E["Measure journey + collect feedback"]
    E --> F{"Targets and guardrails met?"}
    F -->|Yes| G["Expand and standardize"]
    F -->|Not yet| H["Revise hypothesis / experience"]
    H --> C
    G --> A
~~~

Hold regular syncs with pilot teams, announce changes, and clearly explain why suggestions are accepted or deferred. This builds user trust that reporting bugs and friction leads to real improvements.

## 6. Measuring Outcomes: Experience, Usage, and Safety

No single KPI captures IDP quality. Measurement should combine **user outcomes**, **accessibility/reach**, **technical health**, and **safety guardrails**.

| Metric category | Suggested metrics | Definition / interpretation |
| --- | --- | --- |
| **Outcome** | Time to first deployment | From valid journey start to first successful deployment; tracked at p50/p75/p90 and by workload type |
| **Outcome** | Self-service completion rate | Eligible journeys completed without manual intervention / total eligible journeys started |
| **Experience** | Drop-off rate, per-step errors, ease of use | Funnel analysis and per-task feedback; ask users right after completion or failure |
| **Usage** | Active team rate or services created via golden path | Clearly define "eligible teams", "active", and timeframe; measure by cohort |
| **Operational efficiency** | Recurring tickets and request handling time | Tickets per 100 valid requests, wait time, and support effort |
| **Platform health** | Workflow success rate, API latency, availability | By workflow type and criticality, with appropriate SLIs/SLOs |
| **Safety / cost** | Provisioning incidents, policy bypasses, orphaned resources | Track guardrails; including quotas, access permissions, and incurred costs |
| **Organizational outcomes** | Lead time, deployment frequency, change failure rate, recovery time | Use alongside software delivery data to spot trends; avoid attributing all shifts solely to the IDP |

**Calculation example:** In one month, there are 80 service-creation requests of types already supported by the IDP; 52 requests complete without manual platform-team intervention. The self-service completion rate is 52 / 80 = **65%**. If 20 additional services fall outside supported scope, exclude them from this denominator; report a separate coverage rate so product limits are not hidden.

### 6.1. Denominators, Timestamps, and Segments Determine Metric Quality

For a metric to drive decisions, document:

- **Population:** service types, teams, environments, and eligibility criteria.
- **Start / end:** specific telemetry events; e.g., authenticated request to successful deployment.
- **Exclusions:** intentionally canceled requests, missing permissions, approval waits, systems outside supported scope.
- **Reporting method:** medians and percentiles instead of averages alone; separate new vs. returning users; include sample counts alongside percentages.
- **Data sources and owners:** portal/CLI/API events, workflow engine, ticketing system, CI/CD, and the person accountable for data quality.

For example, measuring only from automation start can miss two days users spent waiting for permissions. To reflect the real experience, measure from initial request or explicitly note unmeasured wait segments.

### 6.2. Measuring Impact Rather Than Just Building Dashboards

The platform team should connect metrics along the hypothesis chain:

1. New template reduces manual configuration steps (leading signal).
2. Service-creation completion rate increases and p75 duration decreases (outcome).
3. Support tickets per request drop, while error and permission metrics remain stable (efficiency + guardrails).
4. Application teams gain more time to build and ship features (broader impact to evaluate alongside other factors).

Developer experience, cognitive load, and autonomy surveys can help explain fluctuations. High adoption alongside worsening user sentiment is a signal to investigate, not automatic success.

## 7. Operating the IDP as a Product with a Lifecycle

An IDP needs product ownership and clear collaboration mechanisms. Roles may be combined in smaller organizations; accountabilities must still be assigned even without a formal "Platform Product Manager" title.

| Responsibility | Primary owner | Collaborating with |
| --- | --- | --- |
| Demand discovery, outcome definition, roadmap, release communications | Product owner / platform product manager | Application teams, engineering management |
| Designing and operating APIs, templates, workflows, catalog | Platform engineering | SRE, application teams |
| Permission policies, controls, exceptions, compliance evidence | Security / compliance | Platform engineering |
| SLIs/SLOs, incidents, alerts, runbooks, recovery drills | Platform engineering / SRE per split | Application teams |
| Adoption, experience, cost data, and effectiveness reviews | Product owner with platform engineering | FinOps, engineering management |
| User feedback and real-world acceptance validation | Application team representatives | Product owner, platform engineering |

### 7.1. Commitments Users Need to Know

**Service catalog:** each IDP capability lists intended users, support scope, owner, access path, documentation, and lifecycle status.

**Support and incident handling:** provide a Q&A channel, severity triage rules, self-help guides, escalation paths, and service status notices. Each critical capability needs an appropriate SLO or operational commitment; do not apply a single number across the entire IDP.

**Versioning and change management:** templates, APIs, and policies are versioned, with upgrade guides, notice windows, and deprecation procedures. For breaking changes, measure consumers still on old versions and provide a migration path.

**Resource accountability:** every self-provisioned resource must have an owner, cost label, quota, corresponding permissions, and deprovisioning procedure. Self-service is only sustainable when both users and the platform have visibility into post-creation accountability.

**Priority transparency:** update the roadmap around problems to solve, commitment levels, and rationale, avoiding ungrounded release dates. Publish golden path limitations so application teams can plan accordingly.

### 7.2. Both Provider and Student of Customers

The platform team should operate like a product team: maintain a backlog of user problems, track post-release impact, dogfood the paths they support, cultivate an early-adopter community, and update docs alongside product changes.

When a ticket repeats multiple times, treat it as a product signal: an API missing status, a confusing bootstrap step, an error without remediation guidance, or an unautomated workflow. Reducing tickets by fixing the experience usually delivers longer-lasting value than answering the same question repeatedly.

## 8. End-to-End Case Study: From Manual Tickets to Self-Service

**Hypothetical scenario:** Sao Bac Corp has 12 application teams. A new HTTP service requires repository creation, namespace provisioning, and pipeline setup. Teams must submit requests to the platform team; inconsistent forms slow work down and frequently get bounced back for missing information.

**Discovery:** After observing six users and analyzing tickets, the platform team finds that standard requests share the same runtime, pipeline, permission standards, and logging rules. Waiting for approvals and fixing forms accounts for a large share of total lead time. The team identifies what can be standardized while preserving permissions and quotas.

**Hypothesis:** If there is a "standard HTTP service" golden path with a template, policy checks, and automated provisioning, eligible teams will complete requests faster and rely less on the platform team.

**First product release:**

1. Catalog entry introducing the golden path, eligibility criteria, and supporting owner.
2. Template creating the repository, CI/CD config, owner metadata, and default dashboard.
3. Self-service API provisioning the namespace after checking permissions, quotas, and cost labels.
4. Workflow displaying status, actionable errors, rollback guidance, and exception path.
5. Telemetry recording start time, step progress, time to ready, and success or failure.

**Experiment:** Select two development teams for a pilot. Measure time from request start to first successful test deployment, requests needing manual intervention, and permission-related errors. Also track cases where users revert to the old process.

A **purely illustrative** post-pilot results table:

| Metric, same eligible segment | Baseline | Post-pilot | Interpretation |
| --- | ---: | ---: | --- |
| Service creation requests | 20 | 18 | Small sample, report absolute counts |
| Self-service completions | 5/20 (25%) | 12/18 (67%) | Positive signal of increased self-service |
| p75 time to test deploy | 3 business days | 3 hours | Maintain consistent measurement milestones |
| Requests needing manual support | 15/20 | 6/18 | Potential load reduction as adoption scales |
| Confirmed policy violations | 0 | 0 | Sample too small to claim zero risk |

**Next decisions:** Interview six users (both who completed and who failed) to understand root causes, review workflow errors, add remediation guides, and gradually expand to similar teams. Do not roll out immediately to workloads with different data or architectural requirements. After expanding, continue cohort tracking and monitor costs, support, and incidents.

The takeaway from this case is that IDP value is proven in **completed work**, real user time saved, and maintained safety at scale.

## 9. Building a Roadmap by Product Maturity

A roadmap can start small and expand as evidence grows:

| Stage | Product goal | Key activities | Graduation criteria |
| --- | --- | --- | --- |
| **Discovery** | Pick the right painful job | Segment users, observe journeys, measure baseline, state hypotheses | Evidence-backed problem and committed pilot teams |
| **MVP / Pilot** | Complete one valuable journey | One end-to-end golden path, support mechanism, minimal telemetry | Real users succeed; errors and bottlenecks are visible |
| **Scale** | Expand usage under control | Improve docs, policies, reliability; add templates based on demand | Cohort outcomes improve; guardrails remain stable |
| **Sustainable product** | Manage lifecycle and efficiency | Versioning, deprecation, SLOs, support, ownership, cost, continuous roadmap | Evaluated and improved using trustworthy data |

Maturity is not measured by the number of integrated tools. An IDP that supports two common journeys well can deliver far more value than a complex system with dozens of unused options.

### 9.1. Common Mistakes

| Symptom | Consequence | Remedy |
| --- | --- | --- |
| Building a portal before understanding user tasks | Many pages, still manual workflows | Start from a specific JTBD and journey |
| Counting only templates, APIs, or visits | No visibility into impact on real work | Pair every output with outcomes and guardrails |
| Forcing every team onto a single path | Specialized teams create workarounds | Publish support scope, exception paths, and feedback channels |
| Self-service provisioning without owners/cleanup | Rising costs, risk, and orphaned resources | Enforce owners, policies, quotas, audits, and deprovisioning |
| Stale service catalog | Users lose trust, struggle to find contacts | Sync from authoritative sources and audit metadata regularly |
| Shipping features without measuring outcomes | Unclear whether to continue investing | Instrument from day one, track cohorts, interview post-release |
| Platform team absorbs all application tasks | Creates a new support bottleneck | Publish responsibility boundaries and empower dev teams |

## 10. Applied Exercise

Suppose your organization has 30 development teams. To create a new service, engineers must file resource tickets, copy pipelines from old projects, and ask in chat who grants permissions. The platform team is considering building a new catalog, a namespace creation API, and three software templates.

Complete the following steps:

1. Select **one user segment** and write a JTBD covering situation, job, and outcome.
2. Map the current journey in at least five steps; highlight wait steps, error-prone steps, and steps with unclear ownership.
3. Propose a **minimal testable golden path**. Specify supported scope, inputs, outputs, and exception path.
4. Write **one outcome hypothesis**, including baseline to collect, start/end timestamps, denominator, evaluation window, and two guardrails.
5. Select two pilot teams, describe how feedback will be collected, and define expansion criteria.

**Sample reference answer:** Start with teams creating new HTTP services. The JTBD is "create repository, namespace, pipeline, and test deployment in one self-service flow." The first golden path includes one template, one namespace provisioning workflow, and deployment docs. Track completion rate without manual assistance and p75 time from start to first deployment; guardrails are permission errors and resources exceeding quotas. Expand only after reviewing pilot data and drop-off cases.

## 11. Key Takeaways

- An IDP is managed as a product when it has **identified users**, concrete jobs, a value proposition, an owner, and an evidence-based improvement loop.
- Service catalogs, templates, self-service APIs, and golden paths are capabilities serving the **developer journey**. Evaluate journey completion.
- Distinguish outputs, outcomes, and impact; measure speed alongside experience, reliability, security, and cost to avoid skewed optimization.
- Conduct user research and analyze ticket data before prioritizing; experiment at small scope, track outcomes, and scale with evidence.
- The IDP lifecycle encompasses documentation, support, SLOs, policies, versioning, migrations, and resource deprovisioning. User trust depends on that entire experience.

**Self-check question:** If IDP logins double while service creation time and ticket counts stay unchanged, what can the product team conclude? What additional data should be collected before deciding to build more features?
