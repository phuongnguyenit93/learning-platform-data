# Selecting Common Use Cases That Deliver High Standardization Value

## 1. Why Must an Internal Developer Platform Select Use Cases Carefully?

An **Internal Developer Platform (IDP)** is operated as an **internal product** for developers. It may provide a **service catalog, software templates, self-service APIs, golden paths, policy controls, and observability** so users can create services, provision resources, deploy, and operate. Yet a platform team's time, budget, and operational capacity are always finite: you cannot automate every workflow for every workload type simultaneously.

Suppose an organization receives these requests:

- Create a new HTTP API with CI/CD, owner, logs, and dashboards.
- Provision a staging database for a registered service.
- Deploy an application version via a pipeline with rollback.
- Initialize a dedicated GPU cluster for a short-term research project.
- Migrate a legacy system with bespoke networking requirements.
- Find the owner, runbook, and recent changes when an alert fires.

Every request may be valid, yet they differ in **number of teams needing them, frequency, pain severity, feasibility of defining a common path, and risk of standardizing poorly**. A new API flow repeated across many teams can yield major benefits from a reusable template; a rare, bespoke legacy migration may still require specialist coordination.

**Use case selection** means identifying classes of work with evidence of demand, supportable via a broad enough standard contract, and delivering net value through repeated use. This is a decision about **the platform capability portfolio**, not merely the order of building portal screens.

After this lesson, learners can:

1. Distinguish **use case, Jobs-to-be-Done, capability, golden path, and a tool request**.
2. Inventory and group tasks suited to an IDP.
3. Evaluate prevalence, friction severity, standardizability, safety, and total lifecycle cost.
4. Prioritize a few initial use cases without overlooking high-risk scenarios or valid exceptions.
5. Design pilots, end-to-end completion criteria, telemetry, and scaling/adjustment workflows.

## 2. Identifying the Right Object to Standardize

Developer requests are often phrased as tools: "need another template," "need a portal," "need a permission API," "need a deploy pipeline." Those suggest implementation approaches, without clarifying **which job needs finishing and what success means**.

### 2.1. Five Easily Confused Concepts

| Concept | Definition in This Lesson | Example |
| --- | --- | --- |
| **Jobs-to-be-Done (JTBD)** | The progress a user wants to achieve in a given situation | When starting a stateful feature, the developer wants a usable, secure data store |
| **Use case** | Operational scenario with actor, preconditions, outputs, and error branches | An authorized developer requests staging PostgreSQL for a service with an owner |
| **Capability** | Reusable ability provided by the platform | Resource provisioning via API with quotas, policies, audits, and status tracking |
| **Golden path** | Supported, streamlined path with fitting defaults and controls | From picking an HTTP API template to a staging-deployed service with metrics and owner |
| **Tool / feature** | Means or functionality implementing a capability | Portal form, CLI command, API endpoint, IaC module, or provisioning engine |

One capability can support **multiple use cases**. For example, **service identity and ownership** supports service registration, database provisioning, deployment, on-call lookup, and resource revocation. Conversely, one end-to-end use case may require **multiple capabilities** working together: creating a new service needs templates, catalog, CI/CD, permissions, policies, and observability.

Therefore, the unit of prioritization should sit close enough to **job outcomes** to measure value, while having clear enough **boundaries** to implement and operate.

### 2.2. Formula for Describing a Use Case

A solid description answers:

> **For** [user segment], **when** [condition/trigger], **they need** [job and outcome], **within scope of** [workload/environment/permissions], **subject to** [policies and output quality].

Example:

> For developers owning an HTTP API registered in the catalog, when needing to add data storage in staging, they need to request a standard database and receive verified connectivity within quota limits, workload permissions, and audit logging rules.

This is a testable use case. "Self-service all databases across all environments" is too broad; "add a Create Database button" is too narrow because it describes only one UI element.

### 2.3. Distinguishing Frequency from Suitability for Standardization

**Prevalence** may refer to request volume, affected team count, or recurrence rate. **Standardization value** also depends on how much work is shareable, how much friction drops, and whether the standard is sustainable long-term.

| Situation | Common? | Worth Standardizing? | Reason |
| --- | --- | --- | --- |
| Teams create HTTP APIs with similar steps | Often high | Usually yes | Most pipelines, metadata, and observability are shareable |
| Many tickets ask "who owns service X?" | Often high | Yes | Ownership metadata and catalog links serve many tasks |
| A few bespoke GPU requests per week | Often low | Not necessarily end-to-end | High diversity, special quotas/costs; standardize controls and tracking separately |
| Production deploy with mandatory safeguards | Varies by org | May be needed | Frequency isn't the sole factor due to high risk/compliance |
| One-off legacy system migration | Low | Standardize only reusable parts | Bespoke migration specifics are hard to package into a shared golden path |

"Infrequent" does not mean "unimportant." A use case with severe safety risk or one acting as a prerequisite for many other flows can be prioritized separately, outside frequency scoring tables.

## 3. Sourcing Candidate Use Cases from Real Developer Work

The platform team should not build a priority list purely from product ideas or technologies they want to deploy. Start with **work that has actually occurred**, including how users solve it today and where they abandon it.

### 3.1. Input Sources to Combine

| Source | Signals Captured | Interpretation Cautions |
| --- | --- | --- |
| Event-based interviews | JTBDs, rationale, conditions, workarounds, desired outcomes | Recalled frequencies/durations may be inaccurate |
| Task observation or shadowing | Real steps, tacit knowledge, context switches, handoffs | Small samples; behavior may shift under observation |
| Tickets and support channels | Recurring requests, wait times, involved teams, common errors | Misses users who skip tickets or use personal scripts |
| CI/CD, API, and workflow logs | Common flows, errors, retries, completion times, drop-off paths | Success events don't always mean job completion |
| Repository / service inventory | Workload types, service counts, owners, template versions, tools used | Inaccurate metadata can point to wrong segments |
| Post-task surveys | Usability, effort, and remaining friction | Respondents can skew toward extremes |
| SRE / security reviews | Risks, compliance gaps, on-call costs, exceptions | Combine with impact on user workflows |

**Do not mistake one noisy request for multi-team demand.** One repeating bug in a single team can generate many tickets while other teams silently rely on workarounds. Deduplicate by **individual work item (case)** and segment before counting.

### 3.2. Opportunity Map Across the Service Lifecycle

Grouping use cases by desired outcome prevents focusing solely on initialization while neglecting operations:

| Stage | Sample Use Cases to Investigate |
| --- | --- |
| **Discovery** | Find services, owners, supported templates, technical standards, and runbooks |
| **Initialization** | Create service, repository, pipeline, ownership metadata, test environment |
| **Provisioning** | Request database, queue, secret, cache, storage, workload permissions |
| **Dev / testing** | Run ephemeral environments, policy checks, dependency integration, view build errors |
| **Deployment** | Release to staging/production, view rollouts, checks, rollbacks |
| **Operations** | Investigate alerts, look up on-call, view metrics/logs, check recent changes |
| **Upgrades** | Migrate template/runtime versions, change configs, track compatibility |
| **Decommissioning** | Revoke permissions/resources, close catalog entry, handle retained data and audits |

A use case may span multiple stages; identify the **primary job** and link dependencies to avoid duplicate backlog items.

### 3.3. Recording Candidates in a Consistent Template

~~~yaml
use_case_id: provision-staging-postgres
user_segment: "Service-owning developer"
trigger: "Service needs data storage in staging environment"
job: "Obtain PostgreSQL with permissions, connectivity, and monitoring"
scope:
  workloads: ["http-api", "worker"]
  environments: ["staging"]
  eligible_profiles: ["small-standard"]
current_path:
  - "Search docs and submit ticket"
  - "Wait for permission/quota review"
  - "Receive resource and manually test connection"
common_variants:
  - "New creation"
  - "Quota change within allowed limits"
outcomes_to_measure:
  - "Time to verified connection"
  - "Self-service completion rate"
guardrails:
  - "Least privilege tied to service identity"
  - "Complete quotas, audits, and owner"
unknowns:
  - "How many requests truly fit the standard profile?"
  - "Is the biggest wait in permission review or capacity?"
decision: "Needs further evidence to prioritize"
~~~

This is an **illustrative discovery profile**, not an official configuration structure of an IDP product. To compare candidates, every entry needs at least **user, job, outcome, applicability criteria, current state, risks, and unknowns**.

## 4. Segmenting So Rare Needs Are Not Mistakenly Standardized as Defaults

A need can look common in aggregate yet split into distinct technical branches. For example, "create a service" could mean an HTTP API, event consumer, batch job, streaming pipeline, or ML service. One template for everything easily turns into a form with dozens of parameters, brittle conditionals, and high maintenance cost.

### 4.1. Effective Segmentation Axes

| Axis | Examples | Design Implications |
| --- | --- | --- |
| Workload type | HTTP API, worker, batch, event-driven | Different templates, probes, scaling, and pipelines |
| Environment | Sandbox, staging, production | Different policies, permission limits, audits, and rollbacks |
| Data / risk level | Test data, sensitive data | Different secrets, encryption, retention, and approvals |
| Experience frequency | First-time user, repetitive CLI, automation | Different access channels and guidance depth |
| Scale / quota | Small profile, large workload, custom needs | Standard path vs. exception approval |
| Lifecycle | Create, modify, upgrade, decommission | Different input/output contracts and verification |
| Autonomy level | Self-managed team vs. platform-dependent | Self-service scope, accountability, and support paths |

Segmenting adds value only when it **changes eligibility, guardrails, or completion mechanics**. Do not build a separate golden path for every combination when most of the journey is identical.

### 4.2. Spotting Shared Cores and Valid Variants

Consider the "provision database" use case:

- **Standardizable core:** service identity, owner, resource request, permission/quota check, request status, audit, verification result, revocation.
- **Parameters within standard bounds:** staging/production, size profile, duration, backup tier among supported options.
- **Variants needing separate handling:** production data recovery, unusual latency requirements, unsupported DB engines, multi-region, or data classes needing extra controls.

The shared core can become a **capability** serving many paths. A golden path might cover just a subset, e.g., small-profile staging PostgreSQL. Other cases do not need blunt rejection; they can route through an exception workflow with clear owners and status.

### 4.3. When Is a Use Case Too Broad?

Signs you should split it:

1. Too many configuration fields must be exposed that most users don't understand or need.
2. No single meaningful completion criterion can be written.
3. Included workloads have conflicting policies.
4. Every case requires bespoke discussion and direct specialist execution.
5. It is hard to define an eligible cohort for measuring usage and success rates.
6. Maintaining branching logic costs more than consistency saves.

Split along **user-meaningful boundaries**. Instead of one use case "provision all infrastructure," select "provision staging PostgreSQL for eligible services," then expand based on pilot results.

## 5. Criteria Determining Standardization Value

Evaluate candidates from multiple angles. **Frequency is only part of the picture**; friction severity and reusability determine whether standardization actually delivers value.

| Criterion | Discovery Question | Strong Evidence |
| --- | --- | --- |
| **Prevalence & reach** | How many teams/services encounter this, and how many cases per period? | Deduplicated cases, eligible service counts, workload breakdown |
| **Current friction** | Does it cause human waits, context switches, errors, or abandonments? | P50/P90 lead time, handoffs, retries, journey observation |
| **Outcome value** | How does solving it improve delivery, reliability, or autonomy? | User outcomes, time to result, support tickets |
| **Reusable core** | How many steps/rules are shared across teams? | Journey comparisons, technical and policy requirements |
| **Feasibility** | Are owner data, dependent APIs, IAM, capacity, and CI/CD stable enough? | Integration checks, contracts, technical spikes |
| **Automation risk** | Could bugs cause data loss, over-privileged access, or quota breaches? | Threat models, policies, audits, incident history |
| **Lifecycle cost** | What do build, upgrades, on-call, support, migrations, and sunsetting cost? | Grounded estimates, operational owner, dependency map |
| **Evidence confidence** | Are findings corroborated across sources and relevant groups? | Interviews, observations, logs, tickets, sample sizes, and limits |
| **Strategic / dependency value** | Does this capability unlock many downstream use cases? | Dependency map of catalog, identity, policy, and APIs |

### 5.1. Prevalence Is Not Simply "Lots of Clicks"

Separate three quantities:

- **Job frequency:** how many times a job arises in the observation window.
- **Reach:** how many teams, services, or user groups actually encounter the job.
- **Standardization eligibility rate:** share of cases matching variants a common golden path can serve.

For example, a workflow opened 500 times might represent only 25 cases due to retries and reloads; whereas 100 database cases with 90 staging requests matching the same profile present a much clearer standardization opportunity. Measure **cases/jobs**, separating *attempts* and UI sessions.

### 5.2. Do Not Equate "Pain" with "Many Tickets"

Major problems may generate zero tickets if users gave up or rely on off-platform scripts. Cross-check:

- Time from start to **usable result**.
- Completion, abandonment, assistance, and rework rates.
- How much users must memorize conventions, guess permissions, or learn unfamiliar tools.
- Cross-team coordination costs and incident response load.
- Risk of misconfiguration or missing owner/telemetry.

A moderate-volume use case consuming heavy post-incident debugging time can yield more value than a frequent task that already runs smoothly.

### 5.3. Judge Standardizability by "Shared Mechanics," Not Task Names

Two teams asking to "create an environment" might not share a workflow: one needs a short-lived sandbox, the other needs a sensitive-data environment. Conversely, "create HTTP API" and "create worker" may share service registration, identity, CI checks, alerting, and deployment orchestration.

Assess **how many actions/inputs/controls share a unified contract** and what varies only via bounded parameters. Needing dozens of exceptions right in the MVP signals poor use case boundaries.

## 6. Prioritization Method: Mandatory Gates, Comparative Scoring, and Sensitivity Checks

Separate two decisions: **can a use case be supported safely**, and **among feasible candidates, which yields greater value**. Blending safety requirements into an average score lets high-frequency candidates "outscore" unacceptable risks.

### 6.1. Pre-Scoring Gate Checks

Before looking at frequency, ask:

1. Are **users, JTBD, and completion boundaries** clear enough to measure?
2. Can an **input/output contract** apply to the target cohort?
3. Can appropriate **permissions, quotas, audits, policies, and owner accountability** be enforced?
4. On mid-flight failure, can the system **detect, support, and clean up/roll back** within risk limits?
5. Is there an **operational owner** and capacity to maintain the template, API, or workflow?
6. Can a pilot run in a safe environment/cohort with clear stop criteria?

If answers are unclear, place the candidate in a **discovery or prerequisite-building queue**. Do not mark it "no demand," nor rush to automate production before safeguard contracts are defined.

A critical case lacking safe self-service capability may need **process and control improvements first**, before expanding automation.

### 6.2. Weighted Scoring for Discussion

For candidates passing gate checks or with plans to close gaps, an illustrative model can be used:

\[
S = 0{,}20F + 0{,}25P + 0{,}20R + 0{,}15V + 0{,}10E + 0{,}10M
\]

Where each criterion is scored **1–5** (5 is more favorable):

| Symbol | Criterion | Score 1 | Score 5 |
| --- | --- | --- | --- |
| **F** | Frequency & reach | Few cases, very few teams affected | Many eligible cases across many teams |
| **P** | Current friction | Minimal waits, errors, or support | Heavy waits/errors/abandonments with evidence |
| **R** | Reusability | Every case highly bespoke | Large shared core, minor variants |
| **V** | Outcome value | Minimal outcome improvement | Clear boost to speed, reliability, or autonomy |
| **E** | Implementation feasibility | Many unresolved dependencies | Contracts, data, and integrations ready |
| **M** | Maintainability & ops | High support/lifecycle cost | Clear owner, automation, and sustainable upkeep |

This is a **hypothetical internal rubric**, not an industry standard. Weights must match organizational goals and remain stable across comparisons. Scores must carry evidence and confidence notes; never treat decimals as exact truth.

**Purely hypothetical examples** using the same rubric:

| Candidate Use Case | F | P | R | V | E | M | Score S |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Find right owner and runbook in catalog | 5 | 4 | 5 | 4 | 5 | 5 | **4,60** |
| Create new HTTP API on staging | 5 | 4 | 5 | 5 | 4 | 4 | **4,55** |
| Provision staging PostgreSQL per standard profile | 4 | 5 | 4 | 4 | 3 | 3 | **4,05** |
| Migrate a bespoke legacy application | 1 | 5 | 2 | 5 | 2 | 1 | **2,90** |

Example calculation for HTTP API:

\[
0{,}20(5) + 0{,}25(4) + 0{,}20(5) + 0{,}15(5) + 0{,}10(4) + 0{,}10(4)
= 4{,}55
\]

This table illustrates how to **discuss trade-offs**. It contains no real data, ignores inter-use-case dependencies, and **must never be used to bypass security conditions**. Migrating a legacy system might be mandatory due to end-of-support deadlines or risk, yet executed as a dedicated project rather than a shared golden path.

### 6.3. Sensitivity Checks and Divergent Perspectives

If a minor weight tweak flips the ranking, treat candidates as **roughly equivalent** and decide based on dependencies, evidence, and experiment opportunities. Explicitly note:

- Which scores rely on measured data vs. estimates.
- How scores differ across developer, SRE, security, and management perspectives.
- Which unknown could alter the decision most.
- Which use case unlocks shared capabilities for downstream steps.
- Which mandatory conditions are handled independently of scores.

A high-scoring candidate backed by weak data usually warrants a **small exploratory pilot** before long-term platform commitments.

## 7. Checking Dependencies and Choosing a Balanced Use Case Portfolio

You cannot decide a roadmap from an isolated ranking table. Some use cases build **foundational shared capabilities** that make downstream use cases cheaper and safer.

### 7.1. Typical Dependency Map

~~~mermaid
flowchart TD
    A[Reliable service identity and owner] --> B[Usable service catalog]
    A --> C[Policies and quotas tied to service]
    C --> D[Self-service standard resource provisioning]
    B --> E[Software templates with owner registration]
    E --> F[Golden path to create and deploy HTTP API]
    D --> F
    G[CI/CD and observability with contracts] --> F
    B --> H[Find owner and runbook during incidents]
    G --> H
    F --> I[Upgrade and operate service across lifecycle]
~~~

This is an **illustrative** diagram; technical sequencing varies by organization. Even so, it shows that improving **service identity/ownership** data quality helps catalog, resource provisioning, and operations simultaneously, whereas a polished form for one isolated task may offer little reuse.

### 7.2. Balancing Work Types in the Initial Wave

An initial portfolio can balance:

| Type | Meaning | Example |
| --- | --- | --- |
| **Shared foundation** | Unlocks multiple use cases | Service identity, ownership, policy decisions, event/status contracts |
| **End-to-end golden path** | Proves developer experience finishing a common job | Create HTTP API to staging with CI/CD, owner, and observability |
| **Recurring self-service** | Cuts tickets, waits, and duplicate configs | Provision staging PostgreSQL within quota/profile |
| **Operations & discovery** | Lowers info-hunting and troubleshooting costs | Catalog linking owner, runbooks, dashboards, and deployment history |
| **Exception path** | Prevents standards from becoming ill-fitting mandates | Workflow to request above-profile resources with owner and status |

You do not need to launch all five tracks concurrently. Start with one complete **vertical slice** to learn fast while establishing minimums for metadata and mandatory controls.

### 7.3. Picking the "Entry Point" Based on User Outcomes

Choosing **a common staging HTTP API type** as the first path is often sensible if:

1. Multiple teams share similar service needs and structure.
2. You can measure from initialization to a **deployed and observable service**.
3. Templates, pipelines, policies, environments, and owners are reasonably ready.
4. A pilot can be scoped to an authorized, low-risk group with clear support.
5. Learnings transfer to workers, event consumers, or other environments.

If the organization rarely creates new services yet adds staging dependencies hundreds of times a month, **standard resource provisioning** may be a better entry point. Base the choice on **real workloads and proven bottlenecks**, not a rigid template applied to every company.

## 8. Defining Boundaries for the First Golden Path

A selected use case needs **inputs, eligibility, outputs, exceptions, and accountability**. Saying only "fast service creation" tempts teams to optimize `git clone` while ignoring deploy errors, permissions, and observability.

### 8.1. Job Contract for Staging HTTP API

| Component | Example Definition |
| --- | --- |
| Eligible users | Developers on teams authorized to create services in the org |
| Workload | HTTP API using a runtime/framework supported in v1 |
| Environment | One standard staging environment |
| Inputs | Service name/owner, repo location, template/runtime profile, essential business params |
| Preconditions | Valid identity, permission to create repo/service, available staging quota |
| Outputs | Repository, pipeline, service catalog entry, staging deployment with endpoint and observability signals |
| Defaults | Standard build/test, policy checks, logging/metrics, secret references, owner/alert routing |
| Completion | Service running and verified, has owner, log/dashboard links; user knows where to inspect results |
| On error | Step-level status, contextual error, retry or escalation/rollback per contract |
| Exceptions | Off-template workloads, special permissions, or production environments via separate workflows |
| Ownership | Platform team owns golden path and shared tooling; service team owns code and app operations per agreement |

**"Repository created" is not enough.** Fast repo creation is a useful component, yet if users still must debug CI, request deploy permissions, and wire dashboards manually, the job is incomplete.

### 8.2. End-to-End Path

~~~mermaid
flowchart TD
    A[Choose suitable workload and golden path] --> B[Check identity, permissions, and quota]
    B --> C{Eligible for standard path?}
    C -->|Unclear or exception| X[Support path / owned exception review]
    C -->|Yes| D[Initialize repository and service metadata]
    D --> E[Run CI, tests, and policy checks]
    E --> F{Checks pass?}
    F -->|No| Y[Actionable error and correlation ID]
    Y --> E
    F -->|Yes| G[Deploy to staging]
    G --> H[Verify endpoint, logs, metrics, and owner]
    H --> I{Meets completion criteria?}
    I -->|No| Z[Diagnose / safe retry or rollback]
    Z --> G
    I -->|Yes| J[Complete job and surface operational links]
~~~

Steps may run asynchronously and execute via portal, CLI, or API. Users need to see **job status**, rather than guessing what the system is doing on a frozen screen.

### 8.3. Handling Variants Without Breaking the Standard Path

Never build a single template with hundreds of parameters for every team. Instead, structure into:

- **Defaults:** safe configurations covering the majority of eligible cases.
- **Supported parameters:** tested variants like resource profiles, environments, dependency types.
- **Extensibility paths:** APIs/CLIs, metadata, and clear boundaries for advanced users.
- **Exception workflows:** require rationale, approver, tracking, and a path back to standard when feasible.

A golden path that is **easy to follow** outperforms a mandate forcing every workload through an ill-fitting flow.

## 9. Self-Service Criteria and Platform Reusability

Standardizing does not necessarily mean buying a new product. For each use case, define the **experience contract** first, then pick the implementation means.

### 9.1. One Capability Reused Across Channels

For example, the "provision staging database" capability can be exposed via:

- **Portal form** for newcomers needing discovery and guidance.
- **CLI** for developers working daily in the terminal.
- **API** for CI/CD and internal automation.
- **Service catalog links** to locate resources, owners, statuses, and docs.

All channels share **identity checks, quotas, policies, orchestration, and audits**; if each channel applies separate rules, the same use case behaves inconsistently.

### 9.2. Asynchronous API Example

The following HTTP contract is **illustrative only**, not an existing organizational API:

~~~http
POST /platform/v1/resources/databases
Content-Type: application/json
Idempotency-Key: orders-staging-db-001

{
  "service_id": "orders-api",
  "environment": "staging",
  "profile": "small-standard"
}

HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "request_id": "req-2147",
  "status": "accepted",
  "status_url": "/platform/v1/requests/req-2147"
}
~~~

A **202 Accepted** response means the request was accepted for processing—**not that the resource is ready**. The capability needs clear status contracts: valid request, queued, processing, awaiting approval, failed, rejected, provisioned, and **verified usable**. It also needs:

1. Authorization checks based on real user/workload identity.
2. Quota and policy limits by environment, data, and resource.
3. Duplicate prevention via proper idempotency/reconciliation.
4. Logs, audits, and correlation IDs for cross-system debugging.
5. Safe retries, resource revocation, and handling for uncertain states.
6. Owner and operational docs before considering the job complete.

These mechanisms are what **the platform absorbs for users**. They must be built and maintained so self-service genuinely reduces effort rather than auto-filing tickets to on-call staff.

### 9.3. Choosing to Fix, Extend, Build, or Buy Tools

| Option | When to Consider | What to Verify |
| --- | --- | --- |
| **Fix process / docs** | Capability exists but is hard to find; metadata or docs are wrong | Do help requests drop and can users finish? |
| **Extend existing systems** | APIs/workflows/pipelines already cover most of the use case | Can contracts, policies, and telemetry be standardized without heavy debt? |
| **Build shared capability** | Multiple use cases need a consistent contract not yet present | Is there an owning team for ops, retries, and upgrades? |
| **Adopt new tool** | Legacy lacks critical capability; new integration yields net value | Total cost of ownership, security, data, ops, and exit path? |
| **Controlled manual support** | Rare/bespoke cases where automation isn't economical | Are status, owner, response time, and audit clear? |

Use case prioritization results must exist **before** picking tool names. A tool only makes sense when it satisfies defined outcomes and operational conditions.

## 10. Measuring Real Value After Standardization

A use case should be selected for **verifiable value**. Activity counts such as created templates, installed plugins, or portal opens help monitor system usage, yet do not prove developers finish jobs faster, more accurately, and more independently.

### 10.1. Outcome Metrics per Use Case

| Use Case | Primary Outcome Metrics | Diagnostic Metrics | Guardrails |
| --- | --- | --- | --- |
| Create standard HTTP API | Time to **verified** staging deploy; independent completion rate | Step-level drop-offs, template errors, support requests | Complete owner/telemetry, CI policies, right permissions |
| Provision staging PostgreSQL | Time from request to **successful connection**; self-service completion | Approval waits, retries, tickets/case | Quotas, permissions, audits, no ownerless resources |
| Find owner & runbook | Rate of finding right owner/runbook; task completion time | Repeat searches, chat asks, wrong metadata | No over-privileged leaks; owners kept current |
| Deploy new version | Eligible deploy success rate; time from release trigger to healthy run | Pipeline errors, wait times, rollbacks | Approval policies, error detection, recoverability |
| Upgrade template / runtime | Share of eligible services upgraded safely | Manual fix time, compatibility, lingering errors | Data integrity, rollback capability, version support |

**Task completion rate** can be defined as:

\[
\text{Completion rate} =
\frac{\text{cases reaching defined outcome}}
{\text{valid started cases in cohort and observation window}}
\]

**Self-service completion rate** can be defined as:

\[
\text{Self-service rate} =
\frac{\text{eligible cases completed without manual off-path intervention}}
{\text{total self-service eligible cases}}
\]

For both, publish clear definitions of **valid cases, completion criteria, exclusions/cancellations, open cases, tracking windows, and what "unassisted" means**. Never count a successful API call as job completion if the user cannot yet connect to the resource.

### 10.2. Measuring Before/After Value on Matching Cohorts

Before piloting, collect a baseline using identical task definitions:

- **P50/P90 end-to-end lead time** from start to usable outcome.
- **Completion / abandonment** and first-pass success rates.
- **Handoffs and wait times** between teams or systems.
- **Cases needing support**, not just raw ticket counts.
- **Post-task experience:** next-step clarity, effort, confidence.
- **Security and operations:** policy violations, quotas, owners, audits, incidents, orphaned resources.

If a workflow has parallel branches, **do not sum wait times across branches and call it real lead time**. Separate elapsed job time, active processing, and wait intervals. Likewise, never sum step-level P90s to estimate total P90.

An experiment might speed up provisioning alone while overloading permission reviews or secret syncing. Always measure the **entire journey** and check whether bottlenecks shifted elsewhere.

### 10.3. Adoption Must Be Calculated on the Eligible Scope

A common metric:

\[
\text{Golden-path adoption} =
\frac{\text{eligible use cases executed via golden path}}
{\text{total use cases arising within golden path scope}}
\]

Do not put unsupported jobs into the denominator and declare adoption low. Nor should you inflate adoption by forcing every workload onto an ill-fitting template. Ask eligible users **who skipped** the standard path why: hard to discover, lacking permissions, missing capabilities, distrust in results, or a better existing workflow?

Beyond adoption, track **quality coverage**: share of services with accurate owners, compliant policies, complete operational links, and users succeeding without workarounds.

### 10.4. Collecting Job-Level Events Across Systems

A baseline event set can include:

| Event | Meaning | Note |
| --- | --- | --- |
| job_started | User starts a specific use case | Needs stable case ID; don't count reloads |
| eligible_for_golden_path | Case matches current eligibility criteria | Log policy/template version evaluated |
| path_selected | User picks standard or alternative path | Don't treat non-selection as an error by default |
| resource_requested | Service/resource request submitted | Separate request ID and case ID |
| waiting / approval_requested | Job blocked or awaiting approval | Include reason code, owner, and timestamp |
| operation_failed | A step failed | Include stage, code, and attempt ID |
| operation_retried | A step retried | Do not turn retries into new cases |
| result_verified | Usable output verified | Verify service endpoint, connectivity, owner, telemetry |
| job_completed | Job satisfied all completion criteria | Do not emit merely on HTTP 202 Accepted |
| job_cancelled / abandoned | Job stopped or dropped | Mark whether directly observed or inferred via timeout |

**Hypothetical** event example:

~~~json
{
  "event_id": "evt-7721",
  "event_type": "result_verified",
  "case_id": "create-service-190",
  "occurred_at": "2026-11-18T08:12:00Z",
  "service_id": "catalog-api",
  "workload_type": "http-api",
  "environment": "staging",
  "golden_path_id": "http-api-staging",
  "golden_path_version": "1.1",
  "entry_channel": "cli",
  "outcome": "success",
  "schema_version": 1
}
~~~

Measurement data should correlate systems via appropriate **case IDs / correlation IDs**, avoiding tokens, secrets, customer payloads, or unnecessary personal data. Prefer cohort-level reporting to improve the product; never turn telemetry into individual employee ranking systems.

## 11. Piloting a Vertical Slice Before Scaling Into a Large Platform

A **vertical slice** is narrow in scope yet traverses **end-to-end** through a full job. It validates user experience, integrations, and operational accountability together, rather than building disconnected platform pieces.

### 11.1. Picking the Right Pilot

For "create HTTP API on staging," a sensible pilot scope might be:

- One or a few consenting teams, spanning veterans and newcomers.
- One popular runtime/framework among in-scope services.
- One template with owner, version, and support policy.
- One staging environment; production continues on its current supported workflow.
- One standard CI/CD and observability path with mandatory policies.
- Complete error handling and support paths for wrong quotas/permissions/templates.

**Do not optimize only the first action.** Demoing "create a repo in 30 seconds" does not prove developers can bring a service to staging; the pilot must finish the defined job.

### 11.2. Defining Start and End Conditions

| State | Condition |
| --- | --- |
| Valid start | Developer has a genuine service creation need and belongs to pilot cohort |
| In progress | Path chosen, case ID assigned, pipeline/provisioning running |
| Blocked | Missing permissions, policy, quota, or dependency; clear owner and reason code |
| Single-step technical success | Repository created, pipeline returned green, or resource provisioned |
| **Job completed** | Service running on staging, endpoint verified, compliant owner/observability |
| Failed | Outcome unattained with final reason and terminal handling state |
| Open / exception | Case unresolved within observation window; reported separately |

"Single-step technical success" is vital for diagnostics, yet never substitutes for **job completed**.

### 11.3. Pilot Acceptance Criteria

A pilot should demonstrate:

1. Cohort users can initialize, test, and deploy in-scope services themselves.
2. Outputs carry owner, policies, checks, and log/metric links.
3. Common error paths return clear error codes, remediation steps, and support owners.
4. Users know when to choose the exception path.
5. Events capture the end-to-end journey, including errors, retries, and handoffs.
6. Speed, autonomy, or success rate improves over a matching baseline.
7. Platform/SRE/security support load and risk stay within acceptable bounds.
8. The capability has an operating team, support channel, and upgrade plan.

**Never impose an arbitrary improvement percentage upfront for every organization.** The pilot team should agree on thresholds grounded in baselines and real business needs before intervening.

### 11.4. Scaling Based on Evidence, Not Demo Volume

Once a pilot succeeds, expand along one axis at a time: more teams, similar workloads, more resource profiles, or another environment. At each step, verify:

- Does the golden path core remain shared?
- Are new exceptions valid needs or unclear contracts?
- Do policies, quotas, observability, and support responsibilities shift?
- Do events and denominators remain comparable to the initial pilot?
- Does added volume strain queues/capacity or operating costs abnormally?

Adding too many variants at once obscures what drives UX gains or regressions.

## 12. End-to-End Scenario: Choosing Among Three Use Cases

Suppose an organization has several teams building HTTP APIs. Teams report that creating new services is slow, staging databases require tickets, and incident responders struggle to find owners. This is a **hypothetical case study**, without real company figures.

### 12.1. Discovery Before Deciding

The platform team draws from:

- Interviews with newcomers and veterans about the **last time** they created a service or requested a database.
- End-to-end task observations capturing steps, help asks, and drop-offs.
- Tickets deduplicated by case, categorized by reason and wait milestones.
- Repositories, service inventories, catalog metadata, and pipeline events.
- SRE/security interviews on policies, owners, incidents, and mandatory controls.

Then they log three opportunities:

| Use Case | Signals to Verify | Outcome to Improve |
| --- | --- | --- |
| **A. Find owner / runbook** | Many people ask in chat; metadata is wrong or missing | Find accurate owner and incident entry point quickly with trustworthy info |
| **B. Create staging HTTP API** | Copy repos/pipelines; unclear when job is done | Deployable and observable service with less manual help |
| **C. Provision standard staging DB** | Waiting for approval/provisioning and manual connection setup | Connectable database within quota/policy with clear status |

### 12.2. Do Not Choose by Score Alone

Using the illustrative rubric from section 6, A and B score closely, with C slightly lower. Yet dependencies matter:

- A requires trustworthy owner metadata; that capability is also a prerequisite for B and C.
- B delivers a visible end-to-end experience while testing templates, policies, and telemetry together.
- C can yield **major ticket reduction** if most requests genuinely fit standard profiles; yet if policies/identities are unstable, self-service will fail.

A viable plan might **establish minimal ownership/catalog foundations**, **pilot B with staging HTTP APIs**, then **pilot C for a validated PostgreSQL profile**. If data shows C causes vastly more friction and volume, swap the pilot order. Sequence depends on **evidence and readiness**, not a universal rule for every IDP.

### 12.3. Experiments and Observation Criteria

| Experiment | Change | Outcome | Guardrails / Conditions |
| --- | --- | --- | --- |
| Owner reliability | Auto-register owner in templates and sync catalog | Faster accurate owner lookup, fewer chat asks | Data permissions and accountable owner updates |
| HTTP API golden path | Linked template + CI + policy + deploy + dashboard | Time to verified deploy, self-service completion | Complete owner/telemetry, full build/policy checks |
| Staging provisioning | Self-service requests using pre-approved profiles and quotas | Time to usable connection, fewer tickets/case | No misgranted permissions, quota breaches, or orphaned resources |

To measure impact, do not just count button clicks. Inspect the **same cohort**, new cases, abandonments, non-users of the golden path, and assisted jobs. Log concurrent shifts in policies, capacity, or org structure during comparisons.

### 12.4. When Data Contradicts the Initial Plan

Suppose after the HTTP API pilot:

- Repositories are created faster, yet first verified deploys fail to rise.
- Observations reveal developers still wait on staging permissions and lack error guidance.
- Newcomers exit the golden path because the template lacks support for real workload variants.

In that case, the issue is not necessarily "an unattractive portal"; the platform team should prioritize **permissions, error messages, and template applicability contracts**. Narrow the use case if needed and re-test. Standardization must solve the job, not merely polish the first screen.

## 13. Managing Standards Across the Product Lifecycle, Not Just Launch Day

An initial use case can deliver high value yet turn into a liability if **no one maintains templates or workflows**. Standardization is a commitment to provide reliable capability over time, not a one-off tool drop.

### 13.1. Defining Clear Owners and Support Contracts

| Component | Questions Requiring Answers |
| --- | --- |
| Product owner | Who defines user segments, scope, and golden path priorities? |
| Engineering owner | Which team owns templates/APIs/plugins, CI, and versioning? |
| Support / on-call | Who handles platform bugs vs. app errors, and how do cases escalate? |
| Policy owner | Who approves security/quota defaults and exceptions? |
| Compatibility | Which runtimes/frameworks/versions are supported, and how are deprecations announced? |
| Observability | Where are dashboards for error rates, latency, queues, backlogs, adoption, and outcomes? |
| Change management | When policies or templates change, how is impact on existing services handled? |
| Retirement | When a path becomes obsolete, is there a transparent migration and sunset path? |

For a **software template**, generating code does not automatically update previously created services when new template versions ship. Decide upgrade support levels and how to flag services running outdated versions. This shapes total cost of ownership and scalability.

### 13.2. Service Levels and Failure Handling

Do not define success only when every dependency is healthy. Decide:

- Which requests execute synchronously vs. asynchronously?
- When provisioning takes long, where do users check progress, reasons, and owner?
- If service creation fails partway, which resources are rolled back vs. retained for retry?
- When an external dependency is down, what is the recovery path and support channel?
- When the golden path does not fit, what valid alternative exists for users?

These answers govern **how useful a standard capability is under real conditions**, not just in sunny-day demos.

### 13.3. Policies and Standards Evolve Over Time

A golden path must handle scenarios where:

1. A template's runtime reaches end-of-support.
2. Security policies or observability standards tighten.
3. Infrastructure adjusts quotas or old limits no longer fit.
4. Services transfer owners or reorganize.
5. Underlying CI/CD or provisioning tools get replaced.

If the IDP contract remains stable, users avoid chasing every internal swap. Still, the platform team needs **versioning, compatibility checks, change notices, and support plans** to prevent long-term complexity.

## 14. Cases Not Yet Ready for Full Standardization

**Valuable standardization** creates shared routes for repetitive work; it does not erase every difference by forcing one rigid workflow.

### 14.1. Signs to Keep a Separate Path or Continue Discovery

| Situation | Why Not Package Everything Yet | What Can Still Be Standardized |
| --- | --- | --- |
| One-off migration with complex data dependencies | Each system needs a tailored cutover and recovery plan | Checklists, audits, change records, permissions, and monitoring |
| Rare workloads with constantly shifting specs | Too few examples to design a stable profile | Service identity, owner, quotas, status, and support |
| High-business-judgment tasks | Safe defaults cannot replace case-specific decisions | Approval frameworks, intake docs, baseline checks |
| Underlying APIs/infra lack stable contracts | Automation risks creating duplicate or wrong resources | Standardized requests, idempotency, logs, controlled manual flow |
| Heavily controlled production requests | Dropping reviews would violate policy | Early checks, approval status, audit data |
| Teams share workload names with different semantics | One heavily branched template becomes hard to understand and maintain | Split profiles or golden paths across similar cohorts |

Even rare yet high-risk cases need a **clear handling path and owner**. Not qualifying for self-service does not mean leaving users stranded; provide exception request workflows and transparent status tracking.

### 14.2. Never Let Standardization Freeze Innovation

A team may need new tech that current golden paths do not yet support. Without an exception intake, they will build unmonitored scripts or shadow clusters. Provide:

- A workflow to describe the need and evidence why current standards fall short.
- Evaluation criteria covering safety, ownership, quotas, and operability.
- Clear turnaround times and contacts.
- A feedback loop to turn common exceptions into golden path profiles once proven.

Conversely, do not turn every exception into a new template branch right away. Without enough users or a stable core, maintenance costs outstrip benefits.

## 15. Common Pitfalls When Selecting Use Cases

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Choosing based on trendy tools | Ships flashy demos with little job value | Start from JTBDs, current state, and measurable outcomes |
| Counting page views instead of cases | Overstates demand from reloads, retries, bots | Deduplicate by case and separate attempts |
| Asking only portal users | Misses CLI/API, tickets, non-users, and workarounds | Sample by real job and channel |
| Picking top-scoring item while ignoring dependencies | Builds flows lacking owners, policies, or base data | Map dependencies and close prerequisites |
| Trying to standardize "every service type" on day one | Bloated templates, endless flags, unmaintainable | Pick a narrow workload/cohort yet deliver end-to-end |
| Optimizing repo creation without measuring deploy | Users still wire pipelines, permissions, and observability manually | Anchor completion criteria on JTBD |
| Treating every approval step as waste | Drops mandatory safety controls | Separate essential reviews from automatable execution |
| Lacking an exception path | Developers bypass platform; visibility lost | Offer valid support path with owner, status, and audit |
| Each channel defines separate policies | Portal, CLI, and API behave inconsistently | Share policy/capability layer and event contracts |
| Measuring only adoption | Usage rises without cutting delays or errors | Track completion, lead time, support, and guardrails |
| Counting only developer gains | Shifts manual load to SRE/security | Measure total effort, on-call, and lifecycle cost |
| Neglecting golden path upkeep post-pilot | Outdated templates/versions create bugs and risk | Assign owners, versioning, telemetry, and upgrade plans |
| Equating rare use cases with unimportant | Misses reliability, compliance, or critical legacy needs | Handle by risk level with controlled paths |
| Treating weak-evidence scores as hard numbers | Decisions skewed by bias | Record confidence, triangulate data, pilot before committing |

## 16. Workshop Exercise: Selecting the First Use Case to Standardize

**Hypothetical context:** an organization wants to build an IDP but initially has capacity for only one golden path and one shared capability. Teams request service initialization, database provisioning, owner lookup, and bespoke production deploys.

### 16.1. Workshop Inputs

Prepare a table of candidates:

| Candidate | User Segment | Job to Achieve | Open Questions |
| --- | --- | --- | --- |
| Create staging HTTP API | API-owning developers | Running, compliant, observable service | How many teams share the same runtime/profile? |
| Provision staging PostgreSQL | Data-integrating developers | Connectable database compliant with policy | What share of requests fit standard profiles? |
| Find owner / runbook | Developers and SREs | Locate right person and docs during alerts | Does catalog have a reliable ownership source? |
| Custom production deploy | Service owners / SRE / security | Release safely with right controls | Are policy and rollback branches aligned? |

### 16.2. Practice Steps

1. **Define JTBDs:** write each candidate as "When…, I want…, so I can…"; specify verified outcomes.
2. **Gather evidence:** review recent cases, logs, tickets, and interview/observation notes; never treat assumptions as conclusions.
3. **Segment:** split by workload, staging/production, permissions, quotas, profiles, and user types; identify eligible cohorts.
4. **Identify shared core:** list reusable steps, metadata, policies, and integrations.
5. **Evaluate mandatory gates:** verify permissions, quotas, audits, owners, errors, rollback/revocation, and operational ownership.
6. **Score transparently:** apply the rubric in section 6 or agreed criteria, attaching evidence and confidence.
7. **Map dependencies:** check which capability unlocks multiple use cases before finalizing order.
8. **Pick one pilot:** lock in cohort, environment, template/profile, outputs, and explicit exclusions.
9. **Define outcomes and guardrails:** baseline, completion time, autonomy, errors, support, and policies.
10. **Write scaling conditions:** what evidence justifies adding workloads/teams, and what triggers fixing or stopping the pilot.

### 16.3. Decision Record Template

~~~yaml
decision_id: initial-idp-use-case
context: "Selecting the IDP's first standard path"
primary_job: "Create a deployed and observable staging HTTP API"
target_segment: "Developers on teams using supported runtimes"
evidence_summary:
  - "Interviews and observations of recent service creations"
  - "Pipelines and tickets correlated by case"
  - "Workload distribution in service inventory"
assumptions_to_validate:
  - "Most CI and policy configs are reusable"
  - "Staging permissions and quotas can be checked automatically"
selected_scope:
  workload: "http-api"
  environment: "staging"
  path: "template -> CI/policy -> deploy -> verification"
prerequisites:
  - "Accurate service ID and owner"
  - "Operational owners for policies, CI/CD, and observability"
excluded_for_now:
  - "Bespoke workloads without templates"
  - "Production requiring separate workflow"
success_measures:
  - "Verified deployment rate without manual support"
  - "P50/P90 time to usable outcome"
guardrails:
  - "No missing owners, audits, policy checks, or telemetry"
  - "Errors have clear status, owner, and recovery path"
review_condition: "Evaluate post-pilot across eligible cohort"
decision_status: "Proposed for validation"
~~~

This is an **illustrative product decision template**, not a module configuration or deployment command. In a real workshop, the team must populate real numbers, owners, risks, and decision thresholds before approving the plan.

### 16.4. Self-Check Questions

1. Why is the highest-volume use case not always the best first candidate to standardize?
2. How do you know request volume reflects distinct jobs rather than retries by a few users?
3. What boundaries separate a viable staging HTTP API golden path from "create every service type"?
4. If a candidate scores high yet lacks owners for policies and provisioning, what must come first?
5. When must a rare use case still be prioritized for safety or strategic dependencies?
6. Why does measuring repository creation time fail to prove a golden path succeeds?
7. How can database provisioning bureaucracy be cut while keeping quotas, least privilege, audits, and revocation?
8. What should you measure to prove standardization cut total burden instead of pushing tickets onto SRE or security?
9. When does a recurring exception happen often enough to become a new profile or golden path?
10. What evidence justifies expanding a pilot to production or other workloads?

## 17. Checklist When Finalizing Use Cases for the IDP Roadmap

- [ ] Every use case ties to **users, situations, JTBDs, and verified outcomes**.
- [ ] Prevalence is measured by **case/job and eligible cohorts**, not just API calls or page views.
- [ ] Evidence combines **interviews, observations, and usage/support data** appropriately.
- [ ] **Reusable core**, standard parameters, and exceptions are distinguished.
- [ ] **Friction, outcome value, reach, risk, and operability** are evaluated.
- [ ] Security, permissions, quotas, audits, rollback/revocation, and ownership are enforced as mandatory gates.
- [ ] Rubric and weights are published; **confidence levels** are explicitly stated.
- [ ] A **capability dependency map** links catalog, identity, templates, provisioning, CI/CD, and policies.
- [ ] Priority portfolio includes an **end-to-end vertical slice** to pilot and learn from.
- [ ] Pilot scope defines **workload, environment, cohort, profile, and completion criteria**.
- [ ] **Safe defaults, supported configs, and transparent exception paths** exist.
- [ ] Baselines and measures cover **completion, lead time, autonomy, errors, tickets, and guardrails**.
- [ ] Every chosen use case has a **maintaining owner, support, observability, versioning, and upgrade plan**.
- [ ] Build/buy/integrate decisions rest on **missing capabilities and lifecycle value**, not tool names.
- [ ] Criteria exist to **continue, adjust, expand, or stop** if pilot results diverge from expectations.

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, selecting high-value use cases to standardize bridges **developer needs** to designs for the **service catalog, templates, self-service APIs, golden paths, guardrails, and platform operations**. A strong selection targets jobs that recur frequently enough, share a reusable core, cause evidence-backed friction, and can be safely supported across the full lifecycle. Real value is confirmed when developers **finish jobs faster, more autonomously, and with fewer errors**, while organizational operational burden and risk stay under control.
