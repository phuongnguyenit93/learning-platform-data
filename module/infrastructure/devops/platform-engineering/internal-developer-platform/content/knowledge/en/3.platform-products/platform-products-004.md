# Prioritizing Development by Impact, Usage Frequency, and Maintenance Cost

> **Chapter:** Platform Products  
> **Scope:** Designing and operating an Internal Developer Platform (IDP) as an internal product in Platform Engineering.  
> **Focus:** Making investment decisions for service catalogs, software templates, self-service APIs, golden paths, guardrails, and operational capabilities using evidence on value, recurring demand, and full-lifecycle cost.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the **impact** of a platform capability from **adoption**, visit counts, and feature request volume.
2. Measure eligible job frequency, user reach, and reusability without biasing toward large teams or small, easily counted journeys.
3. Estimate build, operations, maintenance, support, and retirement costs of an IDP capability.
4. Apply an evidence-backed evaluation table and relative prioritization formula; recognize assumptions, errors, and cases where scoring should not be used.
5. Handle mandatory security, reliability, compliance, and technical dependency requirements before locking the roadmap.
6. Select a balanced investment portfolio across new builds, UX fixes, scope expansion, and platform health protection.
7. Establish hypotheses, outcome metrics, guardrails, and review cycles to update decisions post-release.

## 1. The Prioritization Problem for Platform Engineering Teams

An IDP team typically faces competing requests simultaneously: add software templates for a new runtime, build a namespace provisioning API, improve the service catalog, automate permissions, support production deployments, optimize pipelines, build cost dashboards, and fix workflow bugs. Team capacity, meanwhile, is finite.

Gut-feel decisions create two distortions:

- Prioritizing features pitched by the loudest teams, even if they serve only edge cases.
- Prioritizing whatever is easiest to demo or integrate with existing tools, even if it misses the core user bottleneck.

Conversely, picking only high-usage features falls short too. An emergency access-revocation capability may be rarely invoked yet vital during an incident; mandatory security work may have no "voluntary users" yet must still be delivered.

Therefore, prioritization governance must answer:

1. **Impact:** Whose work outcomes does this capability improve, and by how much?
2. **Frequency:** How often does the need arise, across how many teams and journeys?
3. **Maintenance cost:** How much capacity is required to build, operate, support, and evolve it over time?
4. **Mandatory constraints:** Are there risks, obligations, dependencies, or strategic goals that override raw scores?
5. **Evidence:** What has been observed, and what remains a hypothesis?
6. **Post-investment results:** How do we decide whether to scale, iterate, stop, or retire it?

**Principle:** optimize developer and organizational outcomes across total available capacity, within defined safety and operational constraints.

### 1.1. The Unit of Prioritization Is a Problem or Product Opportunity

A request to "Integrate Terraform Cloud into the portal" is a proposed solution. The problem to validate may be "Teams wait two days to provision dev resources because they cannot self-submit and track valid requests."

Describe the opportunity before selecting a solution:

| Component | Question | Example |
| --- | --- | --- |
| User and context | Who faces the issue, and when? | Dev teams creating dev environments for new services |
| Job to be done | What outcome do they want? | Obtain namespace, quota, and accurate permissions |
| Current obstacle | Which step causes waste or risk? | Filing tickets, waiting for approval, copying configs |
| Desired outcome | What behavior/result should change? | Increase successful self-service provisioning rate |
| Eligible scope | Which requests can be standardized? | Dev/test, standard workloads and quotas |
| Solution opportunity | How might the system change? | API + workflow + policy + status, or improve existing flow |

Only after this step should you compare building an API, extending templates, updating docs, or automating a smaller bottleneck.

## 2. Distinguishing Impact, Reach, Frequency, and Adoption

These concepts are related but not identical.

| Concept | Meaning | Example | Common pitfall |
| --- | --- | --- | --- |
| **Impact** | Improvement when users complete a job | Shorter deploy waits; fewer policy errors | Using shipped feature count instead of outcome |
| **Reach** | People, teams, or requests benefiting in a period | 18/25 teams with eligible workloads | Using total headcount as denominator |
| **Frequency** | How often the job actually occurs per unit time | 55 standard environment requests/month | Using portal page loads as demand count |
| **Adoption** | Share of eligible users choosing the capability | 30/40 eligible requests use golden path | Mistaking mandated usage for satisfaction |
| **Success** | Share of journeys yielding usable outcomes | 27/30 self-service workflows complete | Treating HTTP 202 as resource readiness |
| **Value realization** | Actual benefit achieved after successful use | Less manual toil and faster first deploy | Reporting pre-launch estimates as realized results |

A capability can have **low frequency yet very high impact**: for example, rotating compromised secrets after an incident. Another may see daily visits yet low impact because users still file a ticket at the final step.

### 2.1. Do Not Equate Click Frequency with Demand

To measure frequency, define the **job unit** and measurement window. Examples:

- *New service creation:* eligible service-creation starts per month.
- *Namespace provisioning:* standard resource requests per month, deduplicated for retries.
- *Owner lookup:* sessions looking up an owner to complete a task, not raw search API requests.
- *Production rollback:* valid rollback events per period, plus impact when the capability is absent.
- *Template upgrade:* services needing or eligible for upgrade per quarter, not template count in Git.

If an API auto-retries a failing request 20 times, request count is 20 while user provisioning demand is **one**. Every frequency metric must specify deduplication and error classification rules.

### 2.2. Low Frequency Can Still Merit High Priority

Incident recovery, revoking access upon offboarding, or deleting sensitive-data resources may not happen daily. When they do, lacking a safe mechanism carries severe consequences.

For these cases, evaluate **severity, likelihood, obligations, response time, and risk reduction** rather than occurrence counts alone. That is why prioritization needs a risk gate independent of value scores.

## 3. Measuring Impact on Real User Outcomes

For an IDP, impact appears across several dimensions:

| Impact dimension | Measurable outcome | Example of valuable change |
| --- | --- | --- |
| **Job completion time** | p50/p75/p90 from start to usable result | Service creation drops from days to hours |
| **Manual effort** | Minutes of hands-on work per request | No copying YAML or coordinating multiple teams |
| **Autonomy** | Completion rate without platform intervention | Provision dev DB via API within quota |
| **Reliability** | Workflow success rate, per-step errors | Default pipeline runs cleanly from template |
| **Experience / cognitive load** | Tool switches, clarity, per-task feedback | Find right runbook and owner in catalog |
| **Security & compliance** | Misconfigurations prevented, uncontrolled exceptions | IAM and policies checked automatically in workflow |
| **Operations & support** | Recurring tickets, handling time, related incidents | Provisioning errors include cause and fix |
| **Cost** | Idle resources, unowned spend | Reclaim expired test environments |

### 3.1. From Output to Outcome

"Build 5 new templates" is an **output**. "Teams create services via templates without manually configuring pipelines" is an **outcome**. "Shorten time to deliver changes to test environments" is a broader impact affected by factors beyond the IDP.

When evaluating investments, write a hypothesis:

> Adding a software template for popular HTTP services will reduce initial setup time and increase test-deploy success rates for eligible teams, because most current failures stem from copied pipelines and missing default configs.

Metrics require a baseline, eligible population, timestamps, and guardrails. Avoid measuring only job runtime if users wait hours for permission to trigger the job.

### 3.2. Time Impact Must Be Interpreted Carefully

Three distinct time metrics are often conflated:

- **Elapsed lead time:** calendar time from request start to completion; includes waits and dependencies.
- **Hands-on effort:** active labor time spent by users and support teams.
- **Machine execution time:** automated workflow runtime.

Cutting two days of waiting can be a huge UX win, yet **must not automatically be converted into two labor days saved**. Economic benefit requires its own model based on how waiting actually affects team throughput.

For example, a provisioning API cuts wait time from 1 day to 15 minutes while increasing hands-on entry from 5 to 10 minutes. For a team completely blocked by approval queues, the net impact can still be massive. Measure both before concluding.

## 4. Estimating Demand Reach and Frequency

Reach and frequency relate but do not substitute for one another:

- 15 teams create a new service only once a year: wide team reach, low frequency.
- 3 teams spin up hundreds of test environments monthly: narrow team reach, very high frequency.
- A rollback capability used rarely yet providing major protection during outages.

Segment demand in a table:

| User group | Job | Requests / month | Expected in-scope share | Notes |
| --- | --- | ---: | ---: | --- |
| Web app teams | Provision dev/test namespace | 60 | 70% | Some prod environments out of scope |
| Data teams | Provision batch resources | 12 | 25% | Different workloads and policies |
| Backend teams | Create new HTTP service | 18 | 80% | Template fits most projects |
| SRE / on-call | Find owner and runbook on alert | 35 | 95% | High risk if metadata is inaccurate |

**All figures are purely illustrative.** To estimate total demand, check for double-counting across jobs; one service-creation journey may include one namespace request.

### 4.1. Estimating Serviceable Frequency

Let:

- \(N\): total corresponding tasks in the period;
- \(e\): fraction of tasks eligible within scope;
- \(a\): fraction of eligible tasks expected to adopt the capability;
- \(s\): fraction of usages resulting in success.

Then:

\[
\text{Expected successful completions} = N \times e \times a \times s
\]

**Example:** Suppose there are 60 resource requests/month; 70% fit standard dev/test configs; 65% of eligible requests adopt self-service; 90% of attempts succeed.

\[
60 \times 0.70 \times 0.65 \times 0.90 = 24.57
\]

You can expect roughly **25 successful requests/month** in this scenario—not yet actuals. Never report "60 users served" when only 42 requests are eligible and ~25 succeed.

If automation removes 45 minutes of manual work per successful request, estimated engineering effort saved:

\[
24.57 \times 0.75 \approx 18.43\ \text{hands-on hours/month}
\]

This excludes reduced wait times, increased operational overhead, or indirect effects. Converting to financial value requires sound rates and avoiding double-counting.

### 4.2. Analyzing Unserved Users

Do not inspect adoption only among active IDP users. Distinguish:

1. **Ineligible** because workload/environment is unsupported.
2. **Eligible but unaware** the capability exists.
3. **Eligible but non-adopting** due to poor discoverability, low trust, bugs, or easier old habits.
4. **Attempted but incomplete** due to policies, dependencies, APIs, or docs.
5. **Completed with poor experience** due to long delays or excessive manual steps.

Different causes call for different priorities: expanding offerings, fixing discoverability, improving workflow quality, or training users.

## 5. Maintenance Cost Is Part of the Decision Price

A capability built in two weeks that requires monthly template updates, daily bug fixes, and multi-year on-call support can cost more than one requiring heavier upfront build with minimal churn.

Evaluate **total cost of ownership (TCO)** over a consistent horizon, such as 12 or 24 months:

\[
\text{TCO}_{H} =
C_{\text{build}} +
C_{\text{integration}} +
C_{\text{operations},H} +
C_{\text{maintenance},H} +
C_{\text{support},H} +
C_{\text{infrastructure},H} +
C_{\text{change/retirement},H}
\]

Here \(H\) is the evaluation horizon. Add only items in matching units (e.g., person-weeks or currency), and avoid double-counting the same capacity across lines.

| Cost category | Commonly overlooked items | IDP examples |
| --- | --- | --- |
| **Initial development** | Discovery, spikes, design, automation, testing | Template generator and API |
| **Integration** | IAM, catalog, workflows, cloud accounts, CI/CD | Metadata and permission sync |
| **Maintenance** | Runtime upgrades, libraries, APIs, policies | Updating templates at runtime EOL |
| **Infra & licensing** | Compute, storage, SaaS, runners, log/metric retention | Runners for multiple pipelines |
| **Operations & incidents** | Monitoring, on-call, backups, rollbacks, SLO work | Stuck provisioning APIs |
| **User support** | Docs, onboarding, triage, exception handling | Questions on quota rejections |
| **Risk governance** | Security reviews, audits, compliance evidence | Sensitive-data resources |
| **Lifecycle** | Deprecation, migration, cleanup, owner handoff | Retiring legacy template versions |

### 5.1. Two-Year TCO Example

Suppose capability A takes 6 person-weeks to build and 2 person-weeks to integrate. Operations, maintenance, docs, and support are projected at 0.4 person-weeks/month. Excluding monetary infra costs, 24-month labor TCO:

\[
6 + 2 + (0.4 \times 24) = 17.6\ \text{person-weeks}
\]

Capability B takes only 3 person-weeks to build yet requires 1 person-week/month of support:

\[
3 + (1 \times 24) = 27\ \text{person-weeks}
\]

B looks cheaper at build time but carries higher maintenance cost over two years. Estimates carry uncertainty, especially without prior telemetry or comparable operational history.

### 5.2. A New Capability Can Shift Operational Load Elsewhere

For instance, self-service database provisioning reduces creation tickets but may cause database counts to surge, driving up storage, backup, monitoring, patching, and support costs. Check:

- Resources created then left idle.
- Creation vs. deletion velocity, quotas, and TTLs.
- Backup/restore and incident responsibilities.
- Database engine versions that must be supported.
- Security policy and secret management overhead.
- Data migration effort when changing underlying providers.

A successful provisioning demo does not prove a capability can be safely sustained at organizational scale.

### 5.3. Cost Profiles by Capability Group

| Capability | Cost drivers | Mitigation |
| --- | --- | --- |
| Software templates | Many runtimes, versions, variants, dependencies | Standardize variants, auto-test templates, maintenance cadence |
| Self-service APIs | Quotas, idempotency, async failures, partial resources | State contracts, policies, reconciliation, cleanup |
| Service catalog | Stale metadata, wrong owners, multi-source sync | Authoritative sources, completeness checks, clear owners |
| Deployment golden paths | Environment drift and rollback needs | Clear support scope, end-to-end tests, tiered support |
| Policies / guardrails | Rule changes, exceptions, false positives | Policy-as-code, testing, clear error explanations, exception tracking |
| Monitoring / observability | Ingest and storage costs, RBAC, alert noise | Label standards, sensible retention and alerts, data limits |

## 6. Gathering Data Before Scoring

Evidence-based prioritization combines qualitative and quantitative data. You do not need a perfect dashboard before deciding, but you must separate **observed facts**, **inferences**, and **assumptions**.

| Source | Questions it answers well | Pitfalls |
| --- | --- | --- |
| Tickets and support requests | Which issues repeat and require intervention? | Misses users silently tolerating friction |
| Journey observation | Which step traps users? | Small samples and observer effect |
| JTBD interviews | Why do users choose current paths? | Users may pitch solutions instead of problems |
| Portal/API telemetry | Who starts, completes, and drops where? | Clicks and API calls are not job outcomes |
| CI/CD and deploy events | Duration, retries, deploy errors | Excludes wait time before pipeline start |
| Incidents, alerts, security reviews | Risks, impact, missing guardrails | Rare events hard to estimate probabilistically |
| FinOps data | Utilization, unowned resources, spend | Misattributed owners or missing unit prices |
| Maintenance logs | Version upgrades, support, on-call toil | May omit costs borne by dependent teams |

### 6.1. What Should an Opportunity Record Contain?

Sample **opportunity card**:

~~~yaml
id: opportunity-namespace-self-service
title: Tu cap namespace dev/test
users:
  - app-teams
job: "Co moi truong de deploy dich vu thu nghiem"
observedProblem:
  summary: "Yeu cau tieu chuan can ticket thu cong"
  evidence:
    - "ticket-review-2026-11"
    - "developer-journey-interview"
baseline:
  eligibleRequestsPerMonth: 42
  manualInterventionRate: 0.85
  p75LeadTimeHours: 20
hypothesis:
  outcome: "Tang ti le hoan tat tu phuc vu, giam thoi gian cho"
  measure: "end-to-end-completion"
candidateCapabilities:
  - resource-provisioning
proposedScope:
  environments: [dev, test]
  exclusions: [production, custom-networking]
constraints:
  - iam
  - quota
  - audit
confidence: medium
owner: platform-product
status: discovery
~~~

This is an illustrative schema for prioritization thinking, not a standard tool format or real company data. Record evidence sources and collection dates because demand evolves.

## 7. Building a Transparent Prioritization Model

No universal formula fits every IDP. A simple model helps teams hold consistent discussions:

\[
\text{Priority Index} =
\frac{\text{Reach Score} \times \text{Impact Score} \times \text{Confidence}}
{\text{Delivery Effort} + \text{Maintenance Effort}_{12m}}
\]

In this example:

- **Reach Score (1–5):** ranked by eligible teams or tasks in a period, with published conversion brackets.
- **Impact Score (1–5):** expected improvement in time, effort, reliability, and UX across those tasks.
- **Confidence (0–1):** evidence confidence level, not technical success probability.
- **Delivery Effort:** effort to build, integrate, test, and release, in person-weeks.
- **Maintenance Effort 12m:** first-12-month operations and maintenance effort, also in person-weeks.

**Scores only provide relative ordering among candidates estimated consistently.** Scores are not financial ROI, and multiplying 1–5 scales does not produce scientific precision. Mandatory items, dependencies, and capacity limits must be evaluated separately.

### 7.1. Comparing Five Investment Candidates

All figures and results below are **hypothetical to illustrate the method**.

| Candidate | Reach | Impact | Confidence | Build (person-weeks) | 12m Maint (person-weeks) | Reference score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A. Standardize owner/runbook in service catalog | 5 | 3 | 0.90 | 4 | 3 | **1.93** |
| B. HTTP template with standard pipeline | 4 | 4 | 0.90 | 6 | 4 | **1.44** |
| C. Self-service dev/test namespace provisioning | 5 | 5 | 0.80 | 10 | 8 | **1.11** |
| D. Automated rotation for specialized secrets | 3 | 5 | 0.70 | 7 | 12 | **0.55** |
| E. Advanced interactive portal stats dashboard | 2 | 2 | 0.50 | 5 | 5 | **0.20** |

Calculation for candidate A:

\[
\frac{5\times3\times0.90}{4+3}=\frac{13.5}{7}\approx1.93
\]

Candidate C:

\[
\frac{5\times5\times0.80}{10+8}=\frac{20}{18}\approx1.11
\]

By score alone, A and B outrank C. However, that does **not force** building A then B then C: C might be required to complete the golden path, or namespace errors might be the single biggest bottleneck. Conversely, D might be a mandatory security requirement deployed ahead of everything else. Scores simply surface assumptions worth debating.

### 7.2. Separating Three Work Categories Before Comparing

| Category | How to schedule |
| --- | --- |
| **Mandatory obligations** | Security, compliance, incident fixes, critical bugs, contractual commitments; scheduled by severity/deadlines and operational capacity |
| **Discretionary product investments** | Capabilities/golden paths comparable by reach, impact, confidence, TCO |
| **Discovery / uncertainty reduction** | Interviews, baseline measurement, prototypes, spikes; prioritized by value of information and research cost |

Putting a critical security patch on the same scoring sheet as a homepage dashboard produces meaningless decisions. Separating categories does not mean starving product investments: balance capacity per cycle and publish selection rules transparently.

## 8. When to Use RICE, WSJF, or Cost of Delay?

Frameworks aid conversation; they never replace evidence.

### 8.1. RICE for Quantifiable-Impact Capabilities

RICE is typically expressed as:

\[
\text{RICE}=\frac{\text{Reach}\times\text{Impact}\times\text{Confidence}}{\text{Effort}}
\]

Use when candidates have relatively clear eligible scope and cost. For IDPs, putting only initial build effort in the denominator biases toward high-maintenance features. You may expand effort across a horizon as in Section 7, provided you clearly label it an **internal variant** rather than the textbook RICE definition.

### 8.2. Cost of Delay for Time-Sensitive Opportunities

**Cost of Delay** asks: if we postpone this decision by one month, what do we lose?

Examples include:

- Another month of 40 requests needing manual provisioning.
- A critical runtime approaching end-of-support requiring migration before a deadline.
- A security policy with a compliance cutoff date.
- A product group launching soon that needs a golden path before scaling development.

Cost of delay is often hard to monetize. Use qualitative tiers or range estimates when data is scarce. Never turn "stakeholder urgency" into Cost of Delay without concrete events or consequences.

### 8.3. WSJF When Sequencing Work and Delivery Duration

**Weighted Shortest Job First (WSJF)** is described in some practices as:

\[
\text{WSJF}=\frac{\text{Cost of Delay}}{\text{Job Size}}
\]

Cost of Delay components may reflect user/business value, time criticality, and risk reduction/opportunity enablement. When applying to platforms, clarify scoring rules and **technical dependencies**. A tiny task with a high WSJF score that cannot ship independently may need bundling with another step to deliver value.

### 8.4. Avoid Using Multiple Frameworks Just to Justify a Desired Result

Pick one straightforward evaluation method and apply it consistently. When a formula yields counterintuitive rankings, ask:

1. Are denominators and units identical across candidates?
2. Were maintenance, support, and infrastructure costs included?
3. Does frequency data double-count retries or sub-actions?
4. Are there mandatory obligations or hard deadlines?
5. Do dependencies prevent an item from delivering value standalone?
6. Was a major opportunity cost or risk missed?

The purpose of a framework is to make **decision rationale verifiable**, not to fabricate an objective-looking number.

## 9. Uncertainty and Sensitivity Analysis

Initial estimates are rarely certain. A feature may score high impact in interviews while frequency remains unknown; API maintenance cost is uncertain before live traffic arrives.

### 9.1. Using Ranges Instead of Single-Point Assumptions

Example for self-service namespace provisioning:

| Assumption | Low case | Base case | High case |
| --- | ---: | ---: | ---: |
| Eligible requests / month | 25 | 42 | 60 |
| Adoption rate | 40% | 65% | 80% |
| Success rate | 75% | 90% | 95% |
| Successful completions / month | 7.5 | 24.57 | 45.6 |

Calculations are illustrative only. A wide spread shows that priority rankings can swing sharply as adoption or reliability shifts. A small pilot to validate assumptions delivers far more value than tuning scores to two decimal places.

### 9.2. Selecting Experiments by Value of Information

For uncertain hypotheses, run a low-cost test:

- Interview teams **not using** templates to verify real demand.
- Track resource request counts, types, and wait steps for one week.
- Build a narrow proof of concept for one runtime and one environment, measuring completion rate.
- Try guided documentation and error remediation before building a heavy UI.
- Run a technical spike on the hardest piece: IAM, idempotency, cleanup, or policy.

If an experiment prevents building a high-TCO capability with little demand, it creates value even without shipping a feature.

## 10. Dependencies and the Value of a Complete Journey

Many IDP capabilities realize peak value only in combination:

~~~mermaid
flowchart LR
    A["Create HTTP service"] --> B["Bootstrap repository"]
    A --> C["Provision dev/test namespace"]
    A --> D["Build/test/deploy pipeline"]
    A --> E["Register service catalog"]
    A --> F["Baseline logs/metrics"]
    C --> G["IAM + quota + policy"]
    D --> G
    E --> H["Owner and runbook"]
~~~

A common situation:

- Catalog owner improvements score high because they are cheap and widely used.
- Namespace provisioning scores relatively lower due to build complexity.
- Yet the "Create and deploy new service" journey cannot complete via self-service without namespace provisioning.

In that case, prioritize by **whole-journey value**, rather than naively summing individual capability scores. You might build a narrow quota-bound dev/test namespace slice to unlock the golden path, instead of a generic API for every resource type.

### 10.1. Shared Foundation Investments Scale Across Reusing Journeys

For instance, an ownership API may support provisioning, audit, catalog, and cleanup. Its direct impact can be hard to isolate since users never invoke it standalone. Assess:

- How many journeys remain blocked without this component?
- Does it eliminate duplicated logic across other capabilities?
- Does it lower shared maintenance cost or risk?
- Can it ship incrementally to unlock early value?

**Do not credit the full value of every golden path to the same API** if doing so double-counts a single benefit. Use a dependency graph and describe relative contribution.

### 10.2. Choosing a Small Yet End-to-End Slice

An MVP slice might support only:

- One common HTTP service pattern.
- One or two tested runtimes.
- Dev/test environments, excluding production.
- Standard quotas.
- Repository, namespace, pipeline creation, and successful test deploy.
- Owner, baseline logs, error states, and support path.

Scoping narrowly lowers initial maintenance while keeping core controls intact: permissions, policies, quotas, audit, secret handling, and deprovisioning must match risk.

## 11. Guardrails and Mandatory Work Should Not Be Down-Ranked

Platform teams cannot optimize solely for visible user convenience. An over-privileged access flaw or unverified backup can jeopardize the entire organization.

A decision flow:

~~~mermaid
flowchart TD
    A["Receive opportunity / request"] --> B{"Mandatory due to risk,\nobligation, or incident?"}
    B -->|Yes| C["Assess severity,\ndeadline, and mitigation"]
    B -->|No| D["Verify need and baseline"]
    D --> E["Estimate impact,\nfrequency, TCO"]
    E --> F{"Sufficient evidence?"}
    F -->|Not yet| G["Discovery / small pilot"]
    G --> D
    F -->|Yes| H["Compare value and dependencies"]
    C --> I["Balance capacity + plan"]
    H --> I
    I --> J["Execute and measure outcomes + guardrails"]
    J --> K["Keep / iterate / expand / stop"]
~~~

Examples handled through an independent risk process:

- Patching critical vulnerabilities in shared templates or runners.
- Fixing APIs granting incorrect permissions or bypassing policies.
- Remediating secret rotation flows lacking audit trails.
- Ensuring owners and runbooks for critical services remain discoverable.
- Enforcing retirement deadlines for risky runtime versions.

These items still require effort estimation and sequencing, but **must never be delayed merely for having low click counts**.

## 12. Balancing Investments Across the IDP Product Roadmap

A strong roadmap clarifies the **problem, outcome, and success criteria** of each investment.

Team capacity can be allocated across workstreams, for example:

| Workstream | Purpose | Completion signal |
| --- | --- | --- |
| **Reliability, security, commitments** | Protect published commitments and reduce risk | SLIs/SLOs and guardrails met; critical flaws fixed |
| **Improve existing journeys** | Raise completion rates, cut time and manual support | Cohort outcomes improve |
| **Expand service scope** | Add runtimes, environments, user groups with sufficient demand | Coverage rises while operations stay stable |
| **Discovery / technical enablers** | Reduce uncertainty or unlock reuse | Hypotheses tested; dependencies clarified |
| **Lifecycle / TCO reduction** | Retire stale offerings, trim variants and orphaned assets | Costs and ops load drop without disrupting users |

Allocation percentages depend on organizational state; there is no mandatory universal split. When incidents spike or SLOs slip, reliability capacity may need to rise, deferring new features.

### 12.1. Outcome-Based Roadmap Example, Not a Tool List

| Horizon | Problem / outcome | Candidate items | Transition criteria |
| --- | --- | --- | --- |
| **Now** | Reduce owner and runbook lookup failures | Update metadata sources, fix catalog sync | Valid owner rate meets pilot threshold |
| **Now** | Validate self-service service creation | HTTP template + narrow dev namespace workflow | Real users deploy successfully |
| **Next** | Cut manual support for eligible teams | API status, actionable errors, quotas, docs | Completion and p75 improve, guardrails steady |
| **Later / discovery** | Evaluate production database demand | Interviews, backup/restore, cost, compliance review | Evidence and operational owner confirmed |
| **Continuous** | Keep system reliable within budget | Version upgrades, incident reviews, cleanup | SLOs and cost caps maintained |

"Now / Next / Later" are relative horizons, not promised delivery dates. Publish commitment levels alongside hypotheses so users do not mistake ideas for supported services.

### 12.2. Deciding to Improve, Expand, or Stop Investing

When a capability is live, compare four signals:

| Situation | Demand coverage | In-scope success | Priority action |
| --- | --- | --- | --- |
| Narrow scope, works well | Low | High | Assess demand for expanding offering |
| Broad scope, poor experience | High | Low | Fix workflow, docs, reliability |
| Narrow scope, poor experience | Low | Low | Narrow further, fix foundation, or re-check JTBD |
| Broad scope, works well | High | High | Maintain, control TCO, selectively optimize |

In practice, also weigh the criticality of unserved groups, long-term cost, and data trustworthiness.

## 13. End-to-End Example: Prioritizing an IDP Roadmap

**Hypothetical scenario:** Dai Phong Corp has 20 development teams using Kubernetes. A five-engineer platform team operates live infrastructure and builds the IDP.

Over one month, they observe:

- 50 dev/test namespace requests; 35 match standard configs.
- 24 HTTP service bootstrap requests.
- Many users cannot find owners/runbooks in the service catalog due to stale metadata.
- One team using a rare runtime requests a new template.
- Security finds resource-provisioning permissions are overly broad and require remediation.

The initial backlog lists: fix permission policies, improve owners/catalog, HTTP template, self-service namespaces, rare-runtime template, and interactive portal dashboard.

### 13.1. Decision Sequence

**Step 1 — Mandatory constraints:** First assess severity and deadline for overly broad permissions. If immediate remediation is required, execute per security process and ensure adequate controls before opening self-service. This does not depend on popularity scores.

**Step 2 — Demand discovery:** Separate standard namespace requests from production cases with specialized networking; record volume, wait times, support effort, and failure rates. Verify how many teams truly need the HTTP template.

**Step 3 — Cost assessment:** Popular runtime templates can be auto-tested on upgrades; a rare runtime forces the platform team to maintain a separate pipeline, test suite, and container image, inflating long-term cost. Self-service namespaces require IAM, quotas, idempotency, and cleanup.

**Step 4 — Check dependencies:** An HTTP template without namespace provisioning still stalls on tickets. The team pairs a narrow self-service namespace slice with the HTTP template to complete one journey, while fixing catalog metadata accuracy.

**Step 5 — Pilot and metrics:** Trial with three dev/test teams; measure time from start to first test deploy, completion rate without intervention, support volume, and policy errors.

### 13.2. Hypothetical Benefit and Cost Model

For the namespace provisioning capability:

| Assumption | Value |
| --- | ---: |
| Total requests / month | 50 |
| Eligible requests | 35 |
| Expected adoption in first 3 months | 60% |
| Workflow completion rate | 90% |
| Self-service completions / month | 35 × 0.60 × 0.90 = **18.9** |
| Manual effort avoided per request | 40 minutes |
| Effort avoided / month | 18.9 × 40/60 = **12.6 hours** |

This is a **projected scenario**, excluding reduced wait times, API maintenance costs, or induced demand as self-service gets easier. The team must still estimate TCO and monitor leftover resources, quotas, and policy errors post-release.

### 13.3. From Pilot to Next Decision

Suppose post-pilot:

| Metric | Pre-pilot | Post-pilot | Interpretation |
| --- | ---: | ---: | --- |
| In-scope requests | 30 | 28 | Small sample, track across cycles |
| Completed without platform help | 6/30 (20%) | 20/28 (71.4%) | Self-service increased in scope |
| p75 time from start to namespace READY | 1 business day | 35 minutes | Keep milestones consistent |
| Namespace tickets | 22 | 8 | Signal of reduced support load |
| Resources missing owner | 2 | 0 | Progress, not proof of zero risk |

Post-pilot, the team learns the API often fails without explaining quotas clearly, and the service catalog occasionally misses owner syncs. The next decision may be **fixing quota messages and catalog sync**, instead of jumping straight to production or adding a third runtime.

The team may also decide against building a new analytics dashboard because no product decision needs it yet. They keep minimal instrumentation to measure outcomes, revisiting advanced dashboards only when real analytical needs arise.

### 13.4. Decision Logs Enable Learning from the Past

Each investment decision should have a concise record:

~~~yaml
decisionId: idp-priority-2026-001
problem: "Cac nhom cho cap namespace dev/test thu cong"
chosenInvestment: "namespace self-service - dev/test scope"
alternatives:
  - "Improve ticket workflow"
  - "Broad infrastructure provisioning portal"
evidence:
  eligibleDemandPerMonth: 35
  majorPain: "Manual approval and handoff"
assumptions:
  expectedAdoption: 0.60
  expectedSuccess: 0.90
  maintenance: "To be validated during pilot"
guardrails:
  - iam-policy
  - quota
  - audit
  - owner-required
success:
  - "Increase end-to-end completion without manual intervention"
  - "Reduce p75 request-to-ready"
reviewAfter: "Pilot cohort and next monthly review"
owner: platform-product
status: planned
~~~

Values in this template are illustrative. Capturing rejected alternatives and rationale helps future reviewers distinguish a flawed decision from changed real-world conditions.

## 14. Post-Release Effectiveness Check

Prioritization is a loop; it does not end when a ticket moves to "Done."

~~~mermaid
flowchart LR
    A["Demand research + baseline"] --> B["Estimate impact, reach, TCO"]
    B --> C["Select pilot and guardrails"]
    C --> D["Release + support"]
    D --> E["Measure outcomes, usage, cost, errors"]
    E --> F{"Worth scaling?"}
    F -->|Yes| G["Conditionally expand scope"]
    F -->|Not yet| H["Iterate / narrow / stop"]
    G --> A
    H --> A
~~~

A regular review cadence (e.g., monthly or post-pilot) should cover:

- Baseline vs. current results: eligible volume, completions, p75 duration, support effort.
- Segments: new vs. returning teams, workload types, environments, offering versions.
- Friction points: per-step errors, drop-offs, exception requests.
- Guardrails: permissions, policies, orphaned resources, quotas, costs, incidents.
- Maintenance effort: time spent on bug fixes, upgrades, support, infra, and backlog drag.
- Decision: continue, adjust scope, expand, merge with another capability, or deprecate.

If a capability is rarely used, investigate before removing it. It may serve a rare yet mandatory requirement, suffer from poor discoverability, or lack reliability.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Prioritizing by meeting feature requests | Loudest teams dominate backlog | Measure jobs, eligible demand, frequency, and impact |
| Treating page views, clicks, or API calls as value | Retries and repeats inflate numbers | Count user journeys and outcomes |
| Counting only build effort | Rising upgrade, on-call, and support burden | Compare TCO over the same horizon |
| Converting all wait time into labor savings | Phantom ROI | Separate elapsed time and hands-on effort |
| Treating two-decimal scores as objective truth | Masks weak assumptions | Use ranges, confidence, and sensitivity checks |
| Ranking feature roadmap against security incidents on one scale | Risks delaying critical fixes | Apply a mandatory risk/obligation tier |
| Building isolated high-scoring APIs | Users still cannot finish journeys | Map dependencies and slice vertically |
| Serving easy teams while ignoring critical duties | High adoption, poor essential coverage | Track coverage by segment and risk |
| Scaling self-service too quickly | Orphaned assets, higher costs, incidents | Enforce owners, IAM, quotas, TTL, cleanup |
| Skipping post-release reviews | Continuing investment without outcomes | Set review periods, hypotheses, and adjustment triggers |
| Ignoring versioning and deprecation | Proliferation of legacy templates and APIs | Enforce clear lifecycle, migration, and deprecation |

## 16. Practice Exercise

An IDP team has three developers and partial SRE time. Four investment requests arrive for next quarter:

1. **New Java template:** 12 service-creation requests/month; currently averaging 90 minutes of setup effort each. Build ~4 person-weeks; maintenance ~2 person-weeks/year.
2. **Dev/test namespace provisioning API:** 45 requests/month, 60% automatable under policy; saves ~30 minutes hands-on per successful request and sharply cuts wait time. Build 8 person-weeks, maintenance 6 person-weeks/year.
3. **Improve service catalog accuracy:** ~150 task-driven owner lookups/month; 20% have missing or wrong owner info. Build 3 person-weeks, maintenance 2 person-weeks/year.
4. **Template for a very rare runtime:** 3 requests/quarter, saving 2 hours per request; build 3 person-weeks, maintenance 4 person-weeks/year.

Additionally, the team uncovers an IAM flaw capable of granting incorrect permissions to production resources.

### Tasks

1. Rewrite each request as a **problem statement** and **outcome**. For the catalog, ask what harm inaccurate ownership causes.
2. Identify which item is **mandatory risk-driven work**; explain why it stays out of standard popularity rankings.
3. Estimate monthly in-scope requests for the namespace API; list missing assumptions needed to project actual completions.
4. Compare first-year TCO across the four candidates in person-weeks, noting what is omitted.
5. Design a reach, impact, confidence table and divide by total effort for a reference ranking. Explain your scoring rationale.
6. Pick one **pilotable investment slice** for the quarter and state mandatory dependencies.
7. Define two outcome metrics, two guardrails, and one stop or adjustment criterion.
8. Propose how pilot results feed back into roadmap decisions.

### Calculation and Solution Hints

**Namespace API:** With 45 requests/month and 60% eligible, **27 requests/month** are potentially in scope. Adoption and success rates are needed to project completions. Assuming 70% adoption and 90% success:

\[
27\times 0.70\times 0.90=17.01
\]

Roughly **17 completions/month** is a conditional projection; avoided hands-on effort is roughly \(17\times 0.5=8.5\) hours/month, excluding wait-time reductions.

**First-year labor TCO (excluding extra integration, infra, licensing, incidents, migration):**

| Candidate | Build (person-weeks) | 12m Maint (person-weeks) | Minimum total |
| --- | ---: | ---: | ---: |
| Java template | 4 | 2 | 6 |
| Namespace API | 8 | 6 | 14 |
| Owner/catalog quality | 3 | 2 | 5 |
| Rare-runtime template | 3 | 4 | 7 |

The IAM flaw must be addressed per severity and org policy before opening self-service permissions. Among the rest, catalog quality offers broad impact at low cost, while the namespace API unlocks the end-to-end service-creation journey. You could pilot a narrow dev/test API slice paired with the existing or lightly updated Java template, while fixing owner metadata needed for audits.

**Pilot success criteria:** higher eligible self-service completion rate and lower p75 time from request start to namespace READY. Guardrails include permission errors/policy violations and unowned or over-quota resources. If failure rates rise, workflows lack status visibility, or support exceeds forecast, pause expansion, fix root causes, and reassess commitments.

## 17. Pre-Commitment Prioritization Checklist

| Question | Expected output |
| --- | --- |
| Do we understand users and jobs? | Clear JTBD and problem; not just tool names |
| Do we have a realistic baseline? | Frequency, duration, errors, support, segments |
| Are outcomes measurable? | Metrics, denominators, start/end marks, window |
| Is eligible scope clear? | Workloads, environments, permissions, quotas, exceptions |
| Are reach and frequency separated? | Count teams/users and jobs, deduplicating retries |
| Is maintenance cost included? | Same-horizon TCO covering support, upgrades, operations |
| Is uncertainty documented? | Confidence, ranges, and what remains to learn |
| Are mandatory obligations checked? | Security, incidents, compliance, deadlines assessed separately |
| Are dependencies clear? | Completable journey, enablers identified |
| Is the pilot well-scoped? | Narrow yet usable end-to-end |
| Are guardrails defined? | Policies, audit, owners, quotas, cost, reliability |
| Are accountability and review dates set? | Decision owner, post-release metrics, adjustment triggers |

## 18. Key Takeaways

- **Impact** reflects improvements in user work and outcomes; **frequency** is demand occurrence; **reach** is benefited population. None of these equals clicks or API call counts.
- Evaluate **projected value after successful user adoption**. Measure eligible tasks, adoption, success, and actual effort saved.
- Decision cost goes beyond build time: include **maintenance, operations, infrastructure, support, upgrades, security, and retirement** over a shared horizon.
- RICE, WSJF, or internal scorecards structure discussion. They never replace security obligations, technical dependencies, engineering judgment, or uncertainty analysis.
- One **complete golden path** often delivers more value than several disconnected APIs or templates that score well on paper.
- Decide through a loop of **discover → hypothesize → prioritize → pilot → measure outcomes and guardrails → adjust**. As demand, cost, or reliability shifts, priorities should shift too.

**Self-check question:** Why might a provisioning API called thousands of times per month still be a worse investment than fixing owner accuracy in the service catalog? What data do you need to make a sound decision?
