# Building a Demand-Driven Capability Portfolio Instead of an Existing Tool Inventory

> **Chapter:** Platform Products  
> **Context:** Internal Developer Platform (IDP) in Platform Engineering.  
> **Focus:** Turning developer needs and jobs into a platform capability portfolio that can be discovered, used, measured, and continuously improved.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **capability portfolio** from a tool inventory, a software service catalog, and an API collection.
2. Gather, group, and validate developer needs using Jobs to Be Done (JTBD), journey maps, and operational data.
3. Build the chain **need → user outcome → journey → capability → interface → execution technology**.
4. Design a capability portfolio structure suited to an IDP, spanning service catalog, templates, self-service APIs, golden paths, guardrails, and operations.
5. Author capability profiles with scope, target users, input conditions, outputs, support tiers, accountabilities, and outcome metrics.
6. Evaluate opportunities by value, pain severity, coverage, cost, risk, and data confidence.
7. Select a set of capabilities sufficient to complete an end-to-end journey, publish them via self-service interfaces, and monitor post-release results.

## 1. The Problem: Having Many Tools Does Not Mean Having a Useful Platform

An organization may already own Git hosting, CI/CD tools, Kubernetes, Terraform, a secrets vault, an observability stack, and a developer portal. If the IDP homepage only displays links to those products, developers must still answer: "Where do I start?", "Which tool fits my case?", "Who grants permissions?", "What do I do when it fails?".

A tool inventory describes **what the organization has bought or deployed**. A capability portfolio describes **what users can accomplish through the platform**, within specific scope and support levels.

Two ways to organize:

| Starting from existing tools | Starting from user needs |
| --- | --- |
| "We have Terraform and Kubernetes" | "I need a standard application runtime environment with clear permissions and quotas" |
| "We have Jenkins/GitHub Actions" | "I need to build, test, and deploy repeatably through a reliable flow" |
| "We have Vault" | "Applications need secure secret access without exposing sensitive values" |
| "We have Backstage or a portal" | "I need to know what services exist, who owns them, and where operational docs live" |
| "We have Prometheus and Grafana" | "I need to detect failing services and know how to investigate and recover" |

One capability often coordinates multiple tools. Conversely, one tool may serve multiple capabilities. Using vendor product boundaries as portfolio boundaries forces users to stitch journeys together themselves.

**Guiding principle:** name, describe, and prioritize capabilities by user jobs and outcomes; treat technologies as interchangeable implementation means.

### 1.1. Three Catalogs Commonly Confused

| Catalog type | What it lists | Examples | What users ask |
| --- | --- | --- | --- |
| **Capability portfolio** | Capabilities the IDP provides to development teams | "Bootstrap service", "Provision dev/test PostgreSQL", "Deploy via golden path" | "What can the platform help me do?" |
| **Service/software catalog** | Systems, components, APIs, and software assets owned by the org | "order-api", "inventory-worker", "payment-db" with owners and links | "What is this service, who owns it, what does it connect to?" |
| **Tool inventory** | Tools, vendors, infrastructure components | Git, Argo CD, Terraform, metrics system | "Which technologies are we running?" |

An IDP may use the same portal to present all three, but content, owners, and actions must stay distinct so the capability portfolio does not degrade into an unactionable link directory.

## 2. The Design Unit Is the Job Developers Need to Complete

Before choosing capabilities, identify **users**, **context**, **job**, and **desired outcome**.

Example JTBD:

> When starting a new HTTP service, I want to generate source code, a test environment, a pipeline, and observability paths through a guided workflow, so that I can deploy my first build without filing multiple tickets or copying configs from another service.

This need does not directly ask to "build a Kubernetes portal." It describes the outcome and obstacles. The platform team retains freedom to choose templates, CLIs, APIs, workflows, or component combinations to satisfy it.

User groups to research:

- **Application engineers:** create services, provision resources, deploy, view logs, troubleshoot errors.
- **Tech leads:** enforce engineering standards, verify ownership, evolve architecture, upgrade services.
- **SRE / on-call:** identify systems, locate runbooks, analyze incidents, roll back, control reliability.
- **Security / compliance:** enforce policies, manage permissions, audit, handle exceptions.
- **FinOps / engineering managers:** track resource consumption, cost, investment returns, support capacity.

Demand-driven thinking still respects role boundaries: security is a stakeholder with control requirements, while developer convenience remains a primary criterion in direct UX design.

### 2.1. Turning Vague Complaints into Evidence-Based Problems

A comment like "Our CI/CD is terrible" is not enough to select capabilities. Ask follow-ups:

- The last time users deployed, what steps did they take?
- Where did they have to stop to wait, look things up, ask someone, or fix configs?
- Which teams experience this problem, and how often?
- What is the impact: delayed feature delivery, failed deployments, prolonged incident recovery?
- What workarounds are users creating on their own?
- What conditions make a workflow that works for one team unsuitable for another?

Once validated, the problem can be framed:

> Out of 30 recent test-service creation requests, 19 required operations intervention to set up a standard pipeline. In surveyed requests, waiting for handoffs consistently exceeded actual configuration time. Users want a self-service pipeline creation path with clear status and errors.

These numbers are **illustrative examples**, not representative of a specific company. A solid problem statement separates observed facts, causal hypotheses, and unverified assumptions.

## 3. Mapping from Needs to a Capability Portfolio

To avoid jumping straight from complaints to tool choices, use six layers:

1. **Need / obstacle:** what can users not do, or what takes too long?
2. **Desired outcome:** verifiable completion state.
3. **User journey:** steps from start to outcome.
4. **Platform capabilities:** reusable capabilities needed at each step.
5. **Product interfaces:** portal, CLI, API, templates, docs, workflows.
6. **Execution components:** CI/CD, IaC, orchestrators, IAM, observability, and data systems.

~~~mermaid
flowchart TD
    A["User problem"] --> B["Desired job outcome"]
    B --> C["Journey: from request to completion"]
    C --> D["Capabilities to deliver"]
    D --> E["Portal / Template / CLI / API"]
    E --> F["CI/CD / IaC / IAM / Cloud / Observability"]
    D --> G["Owner + Scope + Guardrails + SLI"]
    G --> H["Measurement and feedback"]
    H --> A
~~~

Example for a service-creation and deployment journey:

| Job step | Outcome user wants | IDP capability required | Potential execution components |
| --- | --- | --- | --- |
| Find how to start | Know which template and conditions apply | Golden path discovery and task guides | Portal, documentation, catalog |
| Create project | Have repo and runnable starter code | Template-based service bootstrapping | Git provider, template engine |
| Request environment | Have namespace, config, and permissions | Self-service resource provisioning | IaC, workflow engine, IAM, Kubernetes |
| Prepare deployment | Have pipeline with default policies | Build/test/deploy integration | CI/CD, registry, policy engine |
| Test deploy | Have working version in target environment | Standard deployment and status queries | GitOps/CD engine, cluster |
| Operate | Know owner, logs, metrics, and rollback | Observability and incident handling | Telemetry, dashboards, runbooks |

The "service bootstrapping" capability is the portfolio item; templates are one interface/packaging format. Repo or cluster provisioning tools sit underneath. A platform team can swap underlying tools while keeping the user experience and output contract intact.

## 4. Discovering Demand from Multiple Signal Sources

Selecting a portfolio from a few meetings creates bias toward the loudest voices. Combine at least four data groups.

| Source | Collection method | What it reveals | Limitations to watch |
| --- | --- | --- | --- |
| **Job-based interviews** | Ask about a recent execution, not hypotheticals | Pain points, rationale, workarounds | Recall bias and participant selection |
| **Journey observation** | Watch users execute a task end-to-end | Redundant steps, tool switches, drop-offs | Small sample, observer effect |
| **Tickets, chat, incidents** | Classify requests by job and root cause | Recurring issues, support toil | Only captures reported events |
| **Telemetry** | Events on portal/API/workflow/CI/CD | Wait times, errors, usage, funnels | Rarely explains why users choose alternatives |
| **Existing technical docs** | Review supported processes and APIs | Existing capabilities, constraints, integration sources | Describes what systems do, not whether needs are met |
| **Security & ops requirements** | Workshops with security, SRE, FinOps | Mandatory conditions, risks, costs | Must be translated into usable experiences |

Maintain a **demand register** for recurring problems. A record can include:

- Demand ID, user group, job, and context.
- Solution-neutral problem description.
- Frequency, affected population, severity, and baseline.
- Current handling path, manual steps, and consequences.
- Evidence sources and validation date.
- Permission, data, approval, and operational requirements.
- Outcome metric proving the problem is solved.
- Status: needs verification, verified, testing solution, resolved.

### 4.1. Separating Solution Requests from Root Needs

Example: a team requests "We need a web UI button to restart services." First understand **why they want to restart**:

- Lack of rollout status visibility?
- Need fast recovery after bad configuration?
- CD pipeline lacks rollback support?
- Forced to request cluster permissions during incidents?

Each cause points to a different capability: deployment status visibility, self-service rollback, incident handling, permission management, or troubleshooting docs. Simply building a restart button may increase risk without solving the root job.

## 5. Grouping Needs into a Capability Taxonomy

A portfolio needs stable grouping, clear language, and low vendor coupling. A reference taxonomy for an IDP:

| Capability group | Supported jobs | Example offerings / actions |
| --- | --- | --- |
| **Discover & understand systems** | Find components, owners, runbooks, dependencies | Service lookup and dependency graph |
| **Bootstrap & standardize** | Start new services with standard configs | Create HTTP service from template |
| **Resources & environments** | Request, modify, renew, delete permitted resources | Provision dev namespace, test PostgreSQL, queue |
| **Build, test & distribute** | Produce artifacts and promote versions | Build/test pipeline, dev/test deploy |
| **Deploy & release** | Control releases, track progress, roll back | Deployment golden path |
| **Observe & operate** | View signals, diagnose faults, support recovery | Dashboards, alerts, runbooks, guided rollback |
| **Identity, access & policies** | Safely consume capabilities within permissions | IAM, secret references, policies, quotas |
| **Lifecycle & cost governance** | View owners, health, consumption, reclamation | Resource inventory, TTL, cost attribution |

**Note:** Groups in this table are an **organizational view for the portfolio**, not a mandate to split into eight separate products or eight engineering teams. A strong golden path draws capabilities from multiple groups.

### 5.1. Criteria for Qualifying as a Capability

An item belongs in the portfolio as a capability when it has:

1. A defined **user task/outcome**, not just a tool or component name.
2. A defined **target user group and scope**.
3. A clear **usage path** or entry point.
4. Observable **outputs, completion criteria, and error states**.
5. An **owner, support path, and accountability boundaries**.
6. Minimal ability to **measure usage and value**.
7. A **lifecycle and change mechanism** once users depend on it.

Examples:

- "Terraform" is a tool.
- "Terraform module for namespaces" may be an internal technical component.
- "Self-service dev/test namespace creation within quota without tickets, with status and owner" is a product-level capability.
- "One-click creation of a complete HTTP service" is a journey/golden path combining multiple capabilities.

### 5.2. Avoiding Over-Fragmentation

A catalog with 50 entries like "Create secret," "Read secret," "Update secret," "Delete secret" hurts discoverability. Group them into an "Application secret management" capability with sub-actions; meanwhile, "Provision test PostgreSQL" carries distinct lifecycle, risk, ownership, and SLOs, warranting its own offering.

A practical rule: split items when **users, outputs, support limits, accountabilities, or measurements** differ significantly; merge them when they are steps within one cohesive task.

## 6. Defining Portfolio Layers: Capability, Offering, and Golden Path

A helpful three-tier model:

| Tier | Purpose | Examples |
| --- | --- | --- |
| **Capability** | Express enduring, demand-driven platform ability | "Self-service data resource provisioning" |
| **Offering** | Describe a clearly supported concrete variant | "Standard dev/test PostgreSQL", "Dev Redis cache" |
| **Golden path / journey** | Connect multiple offerings to achieve an end goal | "Create and deploy HTTP service", combining template + namespace + pipeline + dashboard |

This model organizes technology without forcing users to know internal engineering structure:

~~~mermaid
flowchart TB
    J["Golden path: create HTTP service"] --> A["Offering: HTTP template"]
    J --> B["Offering: dev/test namespace"]
    J --> C["Offering: standard CI/CD"]
    J --> D["Offering: baseline dashboard"]
    A --> E["Capability: service bootstrapping"]
    B --> F["Capability: resource provisioning"]
    C --> G["Capability: build & deploy"]
    D --> H["Capability: observability"]
~~~

One capability can have multiple offerings, and one offering can participate in multiple journeys. This reduces duplicate workflows per application team.

### 6.1. Relationship to the Service Catalog

The **capability catalog** describes what the platform provides; the **service catalog** describes the organization's services, components, and ownership. They interact bidirectionally:

- When a user creates a service via the "HTTP service template" offering, the IDP can register a new entry in the service catalog.
- From the "order-api" record, users can launch offerings like "Add dashboard," "Provision test database," or "Configure alerts."
- Offering workflows can pull owner/repository/environment metadata from the service catalog, avoiding re-entry.
- The service catalog can show which offerings and versions a service uses, plus migration info when an offering nears deprecation.

Never assume service catalog metadata is always accurate: designate authoritative sources, sync mechanisms, and update owners so actions relying on metadata do not fail.

## 7. Building a Standard Profile for Each Capability

Clear names help discovery; a **capability card** helps users decide whether to adopt and clarifies how far the platform team commits.

| Attribute | Must answer | Examples |
| --- | --- | --- |
| **Name and value description** | What does it help users do and achieve? | "Create a dev environment to run services" |
| **Eligible users** | Which teams/roles may use it? | Developers in authorized workspaces |
| **Related job / journey** | Which step does it solve, what does it depend on? | "Bootstrap HTTP service" |
| **Offering / support tier** | Version, environment, workload, status? | "Dev/test namespace — supported" |
| **Entry point** | Portal/CLI/API/template or guide? | "Create namespace" button; API request |
| **Inputs and prerequisites** | What params, permissions, quotas are needed? | Owner, project, CPU/RAM, TTL |
| **Outputs and definition of done** | Which resources, status, and checks? | Namespace READY, proper RBAC |
| **Guardrails** | Which guardrails are enforced? | Quotas, IAM, audit, TTL |
| **Limits and exceptions** | What is unsupported; exception path? | Production requires separate review |
| **Owner and support** | Who operates, docs, escalation channel? | Platform team and runbook |
| **SLIs/SLOs and outcomes** | How is success measured? | Completion rate, p75 duration, support tickets |
| **Lifecycle** | Version, status, deprecation, deprovision | v1 supported; upgrade path |

Not every field needs equal prominence on the first screen. Put the value promise, scope, and launch button upfront; keep operational specs, policies, and support links in details.

### 7.1. YAML Profile Example

Below is an **illustrative schema proposed by this lesson**, not a default metadata standard of Backstage or a specific vendor product.

~~~yaml
kind: PlatformCapabilityOffering
apiVersion: platform.example.org/v1
metadata:
  id: namespace-devtest
  name: Tu cap namespace dev/test
  owner: platform-engineering
  labels:
    category: resources
spec:
  capability: environment-provisioning
  jobs:
    - bootstrap-service
    - create-test-environment
  value: "Tao namespace dung chuan ma khong can ticket"
  audience:
    - application-developers
  eligibility:
    environments: [dev, test]
    requiresPermission: namespace.create
  prerequisites:
    - approved-project
    - available-quota
  inputs:
    - project
    - environment
    - owner
    - cpuLimit
    - memoryLimit
    - expiresAt
  outputs:
    - requestId
    - namespaceName
    - statusUrl
  readyCondition: "status == READY and accessCheck == PASS"
  scope:
    supported: [standard-namespace, project-quota]
    excluded: [production, custom-network-policy]
  guardrails:
    - policy-as-code
    - namespace-quota
    - audit-log
    - mandatory-owner
  access:
    portalPath: /catalog/offerings/namespace-devtest
    apiPath: /v1/namespace-requests
  support:
    tier: supported
    ownerTeam: platform-engineering
    runbook: https://docs.example.org/platform/namespaces
  lifecycle:
    version: "1"
    status: active
~~~

A YAML file does not make a capability reliable without working workflows, enforced policies, documentation, telemetry, and a supporting team. The profile is a **descriptive contract** that must match actual product behavior.

### 7.2. User-Level Definition of Done

For a namespace provisioning request, "HTTP 202 Accepted" only means **request received**, not **resource ready to use**. The journey needs:

1. Request ID and progress-checking path.
2. Consistent states (e.g., PENDING, PROVISIONING, READY, FAILED).
3. Specific errors with self-remediation steps and support channel.
4. Final outcome verification, such as namespace existence and proper access rights.
5. How to update or delete the resource when no longer needed.

Without these, a "Provision namespace" item in the catalog is merely a link to automation, not a complete self-service capability.

## 8. From Demand List to Capability Backlog

Discovery data is often messy: hundreds of tickets, cross-team requests, tool suggestions, and incidents. Use the following process to turn it into a portfolio.

### 8.1. Step 1 — Standardize Demand Language

Write consistent statements: "Team [X] needs [outcome] when [context], currently blocked by [obstacle]." Preserve evidence, frequency, and current workarounds.

For example, requests like "need namespace," "give me cluster access," and "create staging environment" may share the job "Get an authorized environment to run an app." Still, avoid merging them if production requests carry completely different security and on-call constraints.

### 8.2. Step 2 — Group by Outcome, Not Tool Name

Suggested need clusters:

- Know where to start.
- Have standard source code, structure, and pipeline.
- Have properly configured and authorized resources.
- Deliver builds to target environments.
- Understand status and troubleshoot errors.
- Find owners and operational evidence.
- Reclaim resources and control costs.

Then map each cluster to one or more capabilities, identifying where they share technical components and where distinct offerings are required.

### 8.3. Step 3 — Document Existing Capabilities and Gaps

Build a matrix to avoid rebuilding tools that already work well:

| Need | Proposed capability | Current state | Gap for users |
| --- | --- | --- | --- |
| Create new service fast | Standard service bootstrap | Sample templates exist in shared repo | No selection guide, repo creation workflow, or owner |
| Provision namespace | Self-service environment provisioning | Terraform scripts run by platform team | Requires ticket; no request status |
| Deploy repeatably | Deployment golden path | CI/CD engine exists | Lacks default policies, rollback, and examples |
| Find runbooks | Service discovery | Service catalog exists | Metadata missing owners or expired links |
| Delete test resources | Resource lifecycle management | Manual cleanup only | No TTL, cost tags, or self-service delete |

Classify gaps into **missing technology**, **incomplete integration**, **poor UX**, **missing documentation**, or **unclear operational ownership**. Many issues are solved via standardization, guidance, or workflow wiring rather than buying new tools.

### 8.4. Step 4 — Mark Dependencies

The "Create HTTP service" capability may depend on "Create repository," "Provision namespace," "Pipeline," "Catalog registration," and "Observability." If the platform only supports four of the five, the journey remains incomplete. Recording dependencies in the backlog reveals which investments unlock others.

A **capability graph** works better than a flat table when multiple golden paths reuse the same capability.

## 9. Prioritizing by Value and Full-Lifecycle Cost

Next is deciding which capabilities to fund first. Request count from teams is one input, not enough on its own. Weigh:

- **Current pain:** time lost, disruption, risk, and manual effort.
- **Coverage:** how many teams, how frequent, reusable across which journeys.
- **Expected impact:** which metrics shift and by how much.
- **Evidence:** interviews, tickets, telemetry, and causal clarity.
- **Full-lifecycle cost:** building, integrating, maintaining, on-call incidents, upgrades, docs, user support.
- **Risks and mandatory constraints:** security, data, quotas, dependencies, accountabilities.
- **Testability:** can we build a small journey, measure outcomes, and learn from a pilot?

### 9.1. Relative Scoring Example

A simple formula can be used **strictly for discussion, never to replace engineering judgment**:

> Reference score = (Pain × Coverage × Confidence) / Effort.

Here pain and coverage are scored 1 to 5; confidence 0 to 1; effort in relative units including initial operations. Hypothetical example:

| Candidate | Pain | Coverage | Confidence | Effort | Reference score |
| --- | ---: | ---: | ---: | ---: | ---: |
| Self-service dev namespace creation | 5 | 4 | 0.9 | 5 | 3.60 |
| Accurate owner and runbook lookup | 4 | 5 | 0.8 | 6 | 2.67 |
| Add template for rare runtime | 2 | 1 | 0.6 | 4 | 0.30 |
| Advanced cost analytics dashboard | 3 | 3 | 0.5 | 7 | 0.64 |

These scores reflect illustrative assumptions only. Real decisions also depend on mandatory constraints, dependencies, and execution capacity. For instance, fixing a severe IAM flaw may take immediate priority despite a modest "value" score, and fixing catalog ownership may be a prerequisite for other automations.

### 9.2. Avoiding Turning Priority Scores into False Commitments

If coverage is unmeasured, mark it "unknown" and gather a small sample before scoring. Distinguish:

- **Discovery item:** requires clarifying the need or root cause.
- **Experiment:** has a hypothesis and small test.
- **Committed delivery:** has scope, owner, dependencies, and delivery capacity.
- **Operational work:** reliability obligations, updates, or existing technical debt.

Do not place every idea on a roadmap with release dates, or users may mistake exploration for committed support.

## 10. Designing the Portfolio Around Complete Journeys

A portfolio is useful when capabilities combine into complete **golden paths**. An MVP offering only a namespace API while still forcing tickets for repositories, CI/CD setup, and dashboards adds another tool without resolving the broader job.

### 10.1. Slicing the MVP Vertically

Suppose the priority job is "Create and deploy an HTTP service in dev/test." An MVP slice could include:

| Journey stage | Minimal capability | Definition of done |
| --- | --- | --- |
| Choose starting point | Golden path discovery and eligibility | User selects the right template |
| Create service | Repository, starter code, and metadata | Sample build passes; owner assigned |
| Get environment | Namespace and permissions within quota | READY status and access check pass |
| Deploy | Build/test/deploy pipeline | Test deployment succeeds |
| Observe | Baseline logs, metrics, or dashboard | User can self-locate status and errors |
| Operate & support | Runbook, help channel, failure handling | Knows how to retry, roll back, or get help |

Each row must include corresponding guardrails: IAM, policy-as-code, audit, quotas, secret management, and resource accountability. Never strip core controls just to achieve a shorter demo.

### 10.2. Separating Core from Supporting Capabilities

- **Core to the job:** without it, users cannot achieve the outcome, such as a deployment pipeline.
- **Foundational prerequisites:** permissions, audit, status, security, cost; must meet baseline safety to make the capability usable.
- **Experience enhancements:** config auto-suggestions, advanced wizards, or convenience analytics; can wait for later iterations if they do not block job completion.
- **Out of pilot scope:** specialized workloads, multi-region production, niche integrations; publish an exception path rather than promising immediate support.

This layering aligns investment with **user outcomes**, rather than departmental tool preferences.

## 11. Organizing the Catalog So Users Can Find and Use Capabilities

Once capabilities are defined, design how the IDP presents them. A strong catalog organizes items by **jobs to be done**, optionally paired with technical filters.

Example task-based navigation:

| User wants to... | Displayed capability group | Clear action |
| --- | --- | --- |
| Start a service | Create / bootstrap | "Create new HTTP service" |
| Get app resources | Resources | "Provision test PostgreSQL" |
| Push build to environment | Deploy | "Deploy to dev via golden path" |
| Find accountable owner | Discover | "Look up owner and runbook" |
| Diagnose a failing service | Operate | "Open dashboard and recovery guide" |
| Clean up unused resources | Manage lifecycle | "View resources and request deletion" |

Avoid placing "Argo CD," "Terraform," or "Vault" as top-level choices when users do not know which tool applies. Technical labels remain valuable as tags, advanced filters, or implementation details.

### 11.1. Search and Navigation

Minimal metadata allows searching offerings by:

- Task names and synonyms: "request DB," "provision database," "test PostgreSQL."
- Workload type: HTTP, worker, batch, stream.
- Environment and resource type: dev/test/prod, database, storage, cluster.
- Audience and permissions: which teams are eligible.
- Lifecycle status: preview, supported, deprecated.
- Accountable team and support channel.

Each entry should provide **"Start"** or **"View eligibility requirements."** When ineligible, explain why and how to request permissions or exceptions instead of hiding the item and making users think the capability does not exist.

### 11.2. Portal, CLI, and API Are Three Entry Points to the Same Contract

For example, the "Provision test PostgreSQL" capability exposed via:

- Portal for newcomers to review scope, pick configurations, and track progress.
- CLI for engineers preferring command lines or local scripts.
- API for pipeline automation or team-specific tooling.

All entry points must enforce consistent eligibility, policies, quotas, status codes, ownership, audit, and definitions of done. If the CLI silently skips quota checks while the portal blocks them, the catalog no longer accurately represents promises and risks.

## 12. Designing the Portfolio So Tool Changes Do Not Break User Goals

Needs are more stable than tools. Today a workflow may use one CI/CD engine; tomorrow the organization may migrate to another. When capabilities are named after jobs and output contracts, tool swaps can happen internally.

~~~mermaid
flowchart LR
    U["Application teams"] --> C["Capability: deploy dev service"]
    C --> P["Contract: inputs / status / policy"]
    P --> A["CI/CD Adapter A"]
    P --> B["CI/CD Adapter B"]
    A --> R["Target runtime"]
    B --> R
~~~

This design does not require building a heavy abstraction layer across every tool immediately. Abstract only the behaviors users need to stay stable: requests, status, outputs, errors, permissions, and lifecycle. Avoid creating a generic API that cannot represent real-world exceptions.

**Example:** When swapping CD engines, users still need to "Deploy version X to test," inspect progress, view outcomes, and roll back. Engine differences live inside the adapter; unavoidable constraints must be surfaced in the offering contract.

## 13. Managing the Portfolio as an Owned Product Asset

Every capability needs a real owner and lifecycle management. If anyone can add tool links to the portal without accountability when they break, the catalog rapidly loses value.

Responsibilities to assign:

| Activity | Primary owner | Coordinates with |
| --- | --- | --- |
| Demand research and outcome definition | Product owner / platform lead | Development team representatives |
| Capability, workflow, API, template design | Platform engineering | Application teams, SRE |
| Security, policies, and exceptions | Security and policy owners | Platform engineering, compliance |
| Operational metrics and incident handling | Capability-owning team | SRE/on-call, infra providers |
| Metadata, docs, and discoverability | Capability owner / DevEx | Service catalog owners |
| Cost, quotas, and resource lifecycle | Platform engineering / FinOps | Resource owners |
| Prioritization, user support, change comms | Product owner and capability owners | Consuming teams |

### 13.1. Clear Lifecycle States

| State | When used | User expectation |
| --- | --- | --- |
| **Candidate** | Problem logged, under discovery | No offering to depend on yet |
| **Pilot / Preview** | Trial with narrow team scope | Limits and potential changes are published |
| **Supported** | Workflow, guardrails, docs, metrics, and support ready | Safe to rely on within committed scope |
| **Deprecated** | Replacement exists or retirement planned | Cutoff date, migration guide, remaining support scope |
| **Retired** | No longer accepts requests; migration/cleanup done | Cannot be used for new creation |

Catalog status must reflect reality; avoid marking items "supported" merely because a demo succeeded. Breaking changes require communication plans and dependency handling.

### 13.2. Periodically Reviewing Low-Usage Offerings

Low usage may stem from:

- Genuinely small demand.
- Users unaware it exists or unable to find it.
- Clunky workflow or complex permission prerequisites.
- Offering misses common environments or runtimes.
- A more convenient workaround exists.
- Missing or broken instrumentation.

Do not delete low-usage entries immediately. Investigate causes, maintenance cost, and obligations to existing dependents. Actions might include improving UX, expanding scope, keeping it for mandatory safety reasons, or executing a planned deprecation.

## 14. Measuring Capability Portfolio Effectiveness

A catalog with many items does not equal value. Measure both **demand coverage** and **job completion**.

| Metric group | Measurement approach | Watchouts |
| --- | --- | --- |
| **Demand coverage** | Requests for supported jobs / total requests of that type | Define "eligible" and segments clearly |
| **Self-service success rate** | Eligible journeys completed without intervention / eligible journeys started | Success means usable outcome, not just HTTP 200 |
| **Job completion time** | p50/p75/p90 from user start to usable outcome | Include waits, retries, and approvals inside the journey |
| **Discoverability** | Rate of finding right offering and starting successfully | Track zero-result searches and wrong selections |
| **Experience quality** | Ease of use and friction points in journey | Short surveys, interviews, task observation |
| **Support cost** | Recurring tickets / 100 requests; handling time | Identify root causes and actual effort |
| **Workflow health** | Success rate, per-step failures, latency, stuck states | SLIs/SLOs per offering type |
| **Guardrails** | Permission errors, quota overruns, policy bypasses, orphans | Track alongside speed and adoption |
| **Portfolio efficiency** | Build/run cost per capability vs. outcomes | Account for low-usage yet mandatory capabilities |

### 14.1. Example of Measuring Coverage and Self-Service

Suppose last month saw 120 environment creation requests:

- 75 requests matched environments and workloads supported by existing capabilities.
- Out of 75 eligible requests, 60 completed via self-service.
- 15 eligible requests failed or needed operations intervention.
- The remaining 45 requests fell outside scope (e.g., production or custom configs).

Then:

- **Request coverage:** 75 / 120 = **62.5%**.
- **In-scope self-service success rate:** 60 / 75 = **80%**.
- **Overall demand resolved via self-service:** 60 / 120 = **50%**.

Looking only at 80% may mislead the platform team into thinking the portfolio covers the whole org. Looking only at 50% overlooks success within standardized slices. Report both views side by side to choose between **expanding scope** and **fixing current UX**.

### 14.2. Funnel Analysis to Locate Friction

A minimal funnel for a self-service capability might be:

~~~text
View offering
  -> Choose right offering
  -> Meet permissions and prerequisites
  -> Submit valid request
  -> Workflow accepts
  -> Resource/app READY
  -> User completes task
~~~

If users drop at "meet permissions," permission guides or onboarding policies may need work; if they stall after "workflow accepts," status visibility, error handling, or backend automation may be lacking. Step-level metrics prevent applying a "build a new UI" fix to a backend provisioning issue.

### 14.3. Avoiding Skewed Optimization

- Continuously adding capabilities can clutter discovery and inflate maintenance costs.
- Rising adoption after mandating usage does not prove improved experience.
- Provisioning duration measured only from job start hides prior permission wait times.
- Workflow success rates may look great while users still fail to connect to resources.
- Ticket drops sometimes mean users do not know support channels or switched to workarounds.

Pair metrics with qualitative feedback, clear denominators, and guardrails to confirm improvements genuinely achieve goals.

## 15. Hypothetical Real-World Case: From Tool List to Portfolio

**Context:** Bac Nam Corp has 14 application teams. The platform team manages Git hosting, Kubernetes, IaC tools, CI/CD, and monitoring. The current portal only displays six links to those tools. Newcomers typically spend 3–4 business days getting a test service running.

The platform team planned to "invest in a portal with a centralized dashboard," but ran discovery first:

- Interviewed eight engineers who recently created services.
- Observed two live bootstrapping sessions.
- Categorized 50 tickets over two months.
- Measured time from initial request to test deployment.

Illustrative findings:

| Observed issue | Illustrative signal count | Consequence | Root need |
| --- | ---: | --- | --- |
| Unsure which project template is supported | 12/50 tickets | Copying legacy configs | Discover and bootstrap to standard |
| Waiting on namespaces / permissions | 22/50 tickets | Delayed environments | Controlled self-service resource provisioning |
| Manual pipeline configuration | 10/50 tickets | Inconsistent build/deploy | Standard pipeline created with service |
| Unable to find owner or logs | 6/50 tickets | Slow troubleshooting | Ownership and telemetry lookup |

Numbers in this scenario are illustrative examples, not real system data.

### 15.1. Proposing the Initial Portfolio

From this data, the team avoids building every integration at once. They define one target journey: **"Create and test-deploy a stateless HTTP service on dev."**

They select these capabilities:

| Capability / offering | User value | Built or wired | Measurement |
| --- | --- | --- | --- |
| Discover HTTP golden path | Know how to start properly | Task-based guide page, clear scope | Right-offering selection rate |
| Bootstrap HTTP service | Get repository + metadata | Wire existing templates to Git | Bootstrap rate, sample build success |
| Provision dev namespace | Get environment without tickets | Wrap IaC module in IAM/quota workflow | READY rate, p75 duration |
| Deploy dev | Get test build and status | Use existing CI/CD with shared standards | First-deploy success rate |
| Discover service & telemetry | Get owner, logs, runbook | Sync metadata and dashboard links | Accurate owner/runbook lookup rate |

Well-functioning tools stay underneath; investment focuses on contracts, integrations, guidance, status, policies, and telemetry to create a cohesive experience.

### 15.2. Scope Commitment and Success Criteria

The team pilots with two standardized runtimes, dev environment, standard resource quotas, and three application teams. Production, stateful workloads, and custom networking are marked **out of scope**. Above-standard needs have a form and exception decision maker.

Journey success criteria:

1. User selects the appropriate golden path.
2. Repository follows template structure with a valid owner.
3. Namespace reaches READY with accurate permissions and quotas.
4. Pipeline passes sample tests and deploys the first build.
5. Service catalog links to owner, dashboard, and runbook.
6. User knows how to inspect errors, retry, and contact support.

### 15.3. Post-Pilot Evaluation

**Illustrative** results:

| Metric | Before | Pilot | Interpretation |
| --- | ---: | ---: | --- |
| Eligible requests | 20 | 18 | Small sample, continue monitoring |
| Completed without platform team | 4/20 (20%) | 13/18 (72.2%) | Self-service capability improved |
| p75 time to test deploy | 3 business days | 4 hours | Keep start/end milestones consistent |
| Namespace/pipeline tickets | 14 | 4 | Signal of reduced manual support |
| Resources missing owner | 1 | 0 | Insufficient to claim zero risk |

Post-pilot, the team discovers several engineers dropped off because they did not know required permissions before running the workflow. Next up is improving onboarding and permission error messages, rather than adding new capabilities.

**Lesson:** a capability portfolio is an investment decision tool for completing user jobs. Portals and tools are delivery vehicles; value shows up in completed journeys and stable operations.

## 16. Mistakes to Avoid

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Listing tools as capabilities | Catalog is just vendor logos | Name by job, output, and scope |
| Surveying by asking "what features do you want?" | Backlog full of unvalidated solutions | Ask about recent executions and blockers |
| Organizing by internal org chart | One task spans multiple pages and tickets | Design cross-capability journeys |
| Over-fragmenting entries | Dozens of hard-to-find CRUD items | Group by job and commitment tier |
| Over-broad grouping | "Self-provision everything" with no scope | Split offerings by type, env, and policy |
| Prioritizing by available tools | Only picking easy integrations | Measure pain, coverage, outcomes, and maintenance cost |
| Building portal skin only | Users still wait on manual backend steps | Implement end-to-end, status, and error handling |
| Missing owners and versions | Broken links, stale templates, surprise breaks | Manage lifecycle, contracts, and deprecation |
| Counting clicks as value | High adoption while tickets stay flat | Measure job completion, duration, support, and guardrails |
| Ignoring cost and security | Fast self-service spawning orphaned assets | Embed IAM, quotas, owners, TTL, and audit into journeys |

## 17. Applied Exercise

Your platform team already runs Git hosting, Terraform, CI/CD, Kubernetes, a secret manager, and monitoring. A manager suggests: "Put all six tools on the developer portal homepage and call it our service catalog."

You are tasked with proposing a **first-version capability portfolio**.

### Prompt

1. Choose **two personas** and write at least **three concrete JTBDs**.
2. For each JTBD, state one current problem, one desired outcome, and how to validate the need.
3. From the JTBDs, derive **5–7 capabilities** named after user jobs, not tools.
4. Define **at least one golden path** combining capabilities into a complete job.
5. Profile **one offering**: audience, scope, inputs, outputs, completion criteria, guardrails, owner, support, and lifecycle.
6. Pick three investment candidates and assess pain, coverage, evidence, effort, dependencies, and risks.
7. Propose **four metrics** covering coverage, self-service completion, completion time, and one guardrail.
8. Name two legitimate **unsupported** needs, specifying how users learn the limits and submit exception requests.

### Suggested Solution

An initial portfolio might include "Find service templates," "Bootstrap HTTP service," "Provision dev/test namespace," "Set up standard pipeline," "Deploy to dev," "Find owners and dashboards," and "Manage resource lifecycle." These capabilities compose into the golden path for creating and deploying an HTTP service.

For the "Provision dev/test namespace" offering, users are engineers in authorized workspaces; inputs include project, owner, environment, quota, and TTL; done means namespace READY with proper permissions. Guardrails include IAM, quotas, and audit; owner is the platform team; production sits outside MVP scope and routes through a published exception path.

Metrics include: eligible requests / total requests, requests completed without intervention / eligible requests, p75 from start to READY, and namespaces missing owners. Check sample sizes, data accuracy, and user feedback alongside numbers.

## 18. Capability Portfolio Launch Checklist

Before publishing a capability, review this checklist:

| Question | Passing signal |
| --- | --- |
| Does the entry name describe a job rather than a tool? | Developers read it and immediately know what they can do |
| Is demand backed by evidence? | JTBDs, segments, tickets/interviews/telemetry match |
| Are outputs and completion criteria clear? | READY check, deploy success, or equivalent verification |
| Are support scope and exceptions transparent? | Environments, runtimes, quotas, permissions, versions, exception path |
| Is the usage path clear and consistent? | Portal, CLI, and API share policies and states |
| Does the job complete across systems? | Users are not blocked by undocumented manual steps |
| Are guardrails built in? | IAM, audit, secrets, owners, quotas, TTL per resource type |
| Are owner, docs, and support present? | Runbook, feedback channel, and appropriate escalation |
| Is journey instrumentation active? | Captures start, success, failure, duration, and manual help |
| Is product lifecycle defined? | Preview/supported/deprecated, versions, and migration published |
| Tested with real users? | Pilot confirms users complete the job independently |
| Portfolio reviewed periodically? | Decisions made to keep, improve, expand, merge, or retire offerings |

## 19. Summary

- A **capability portfolio** describes the jobs an IDP enables users to complete; a **tool inventory** describes components the org runs; a **service catalog** describes existing services and components.
- Flow from **users and JTBD → desired outcomes → journey → capability → offering → interface → technology**, maintaining this link across the product lifecycle.
- Organize the portfolio around needs such as bootstrapping, resource provisioning, deployment, system discovery, and operations, composable into complete golden paths.
- Each offering needs a clear name, scope, outputs, status, policies, owner, support, and value metrics. An API or link alone does not constitute self-service.
- Prioritize by pain, coverage, impact, evidence, effort, and risk; factor in maintenance costs and dependencies, not just initial build work.
- Monitor **demand coverage**, **self-service success rate**, **completion time**, **experience**, **support**, and **guardrails** together to drive improvement or expansion decisions.

**Self-check question:** An IDP adds 12 new portal plugins in a quarter, yet environment-request tickets and time to first deployment do not drop. How would you use the demand-to-capability map to diagnose what is wrong before proposing more tools?
