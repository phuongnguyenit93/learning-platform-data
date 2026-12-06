# Publishing the Roadmap, Support Boundaries, and Request Intake Process

> **Chapter:** Platform Products  
> **Scope:** Internal Developer Platform (IDP) in Platform Engineering.  
> **Focus:** Turning platform direction, support boundaries, and demand intake into clear, actionable, and verifiable information for development teams.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of the roadmap, service offerings, support documentation, and request intake in managing an IDP as an internal product.
2. Publish a roadmap framed around **problems, expected outcomes, and commitment levels**, distinguishing discovery, planned work, committed work, and released capabilities.
3. Author a **support scope matrix** across users, workloads, runtimes, environments, resource types, data, quotas, versions, and lifecycle states.
4. Design one shared intake entry point that routes separately for **questions, bugs, incidents, access requests, exceptions, product demand, and change concerns**.
5. Define owners, handling states, triage criteria, responses, escalation, and tracking from submission through closing the feedback loop.
6. Distinguish **acknowledgment, evaluation, response, incident recovery, and feature delivery times** to avoid making false promises.
7. Use the service catalog, software templates, portal, self-service APIs, and announcement channels to publish one consistent source of truth.
8. Measure roadmap clarity, support self-discovery, intake quality, and impact on developer experience.

## 1. Why Publish the Roadmap and Support Boundaries Clearly?

An IDP enables developers to create services, provision resources, and deploy along standard paths. Yet for users to **willingly depend** on the platform, they must know:

- What can the platform genuinely do today?
- Does their use case fall inside supported scope?
- If a provisioning API fails, who owns it and how do they reach them?
- Is there a roadmap for an unsupported runtime or environment?
- Where can they submit needs or report issues, and track decisions?
- When features change or retire, will they receive notice and a migration path?

Suppose the portal shows a **Create Service** button. An application team assumes it creates production workloads, whereas the workflow only supports stateless HTTP in dev/test. After hitting errors several steps in, users view the IDP as unreliable—even though the feature worked exactly as the platform team intended.

This is an **expectation gap**. The fix is not just adding more docs: scope, status, roadmap, support channels, and product UI must tell the exact same story.

### 1.1. Three Artifacts with Distinct Purposes

| Artifact | Question it answers | Example |
| --- | --- | --- |
| **Service / capability catalog** | What does the IDP provide today, and for whom? | Dev/test PostgreSQL provisioning within standard quotas |
| **Support policy / service contract** | What service levels and accountabilities can users expect? | Named owner, support hours, request status, incident flow |
| **Product roadmap** | What improvements is the platform team exploring or committed to? | Exploring staging support for HTTP golden path |

A roadmap communicates direction; it does not replace active support contracts. Appearing in the **Next** column does not turn an item into an API users can call today.

### 1.2. The Ultimate Goal Is Reducing Uncertainty in the Journey

Good experience does not require supporting every demand. An IDP that clearly supports one service class with reliable self-completion and explains the path for unsupported needs outperforms a portal advertising dozens of features without separating in-development from supported.

Clear transparency enables:

- Users to pick the right golden path and estimate manual coordination.
- Tech leads to plan platform dependencies reliably.
- Security/SRE teams to understand boundaries and shared responsibilities.
- Platform teams to cut repetitive Q&A tickets and classify real demand.
- Managers to compare investment against user outcomes instead of shipped feature counts.

## 2. Identifying Audiences and Information Needs

No single roadmap page serves every reader equally. Tailor layers to readers' decision needs.

| Audience | What they need to know | Appropriate surface |
| --- | --- | --- |
| Developers about to create a service | Immediately usable features, prerequisites, limits, how-to | Offering page, template guide, inline form notices |
| Tech leads | Whether roadmap impacts architecture or migration plans | Outcome-oriented roadmap, scope, commitment levels |
| Teams operating production | Change schedules, deprecations, SLO and support impacts | Release notes, migration guides, targeted notices |
| SRE / on-call | Who is on call, which incidents belong to platform, escalation | Runbooks, status page, owner matrix |
| Security / compliance | Policies, exceptions, evidence, accountabilities | Policy catalog, approval workflows, audit |
| Engineering managers / FinOps | Investment impact, adoption, cost, risk | Outcome dashboards, prioritization decision logs |

**Structure information around the reader's task.** A developer asking whether production PostgreSQL is available does not want a full database architecture whitepaper. They need a concise answer, conditions, and next steps right where they act.

## 3. What Should an IDP Product Roadmap Communicate?

A roadmap creates value when explaining **problems to solve, served user groups, and expected outcomes**. Listing tools to integrate rarely explains user impact.

Examples:

| Feature-list framing | Outcome framing |
| --- | --- |
| "Integrate Terraform plugin" | "Reduce manual namespace requests for eligible dev/test teams" |
| "Build new dashboard" | "Help on-call engineers locate owners, runbooks, and logs straight from catalog" |
| "Add three templates" | "Shorten journey from repo creation to first test deployment" |
| "Open production deployment" | "Validate controlled production deployments with on-call owners and clear rollback" |

Each roadmap item should include:

1. **Problem statement:** Which job is painful, and who is affected?
2. **Outcome hypothesis:** What is expected to improve, and how will it be measured?
3. **Intended scope:** Environments, runtimes, segments, prerequisites, and exclusions.
4. **Status and certainty:** Exploring, planned, committed, or released.
5. **Point of contact:** Accountable product owner and feedback channel.
6. **Key dependencies / risks:** Policies, infra, on-call capacity, testing, or stakeholders.
7. **Review milestone or deadline if genuinely committed:** With corresponding confidence level.
8. **Definition of done:** Acceptance criteria and usable journey.

### 3.1. Using Now / Next / Later with Clear Semantics

Simple presentation:

| Tier | Meaning | Phrasing |
| --- | --- | --- |
| **Now** | Actively building or validating in current cycle | "Piloting dev/test namespace provisioning flow" |
| **Next** | Prioritized candidate with identified dependencies, no guaranteed release date | "Planned quota feedback improvements post-pilot" |
| **Later** | Investment direction or problem needing deeper discovery | "Investigating support needs for production stateful workloads" |
| **Released / Supported** | Live capability with published support contract | "Self-service dev/test namespaces v1 supported" |
| **Not planned / Declined** | Not currently funded or outside product fit | "No plans to build a custom CI/CD engine" |

Now / Next / Later express **roadmap horizon**, not commitment certainty. Something in Now may still be an **experiment** that ends without broad release. Display explicit status tags and certainty notes.

### 3.2. Separating Execution Status from Commitment Level

Publish two independent dimensions:

| Status | Meaning to readers |
| --- | --- |
| **Discovery** | Validating demand; solution and timeline undecided |
| **Candidate / Proposed** | Suggested idea, not yet prioritized or funded |
| **Planned** | Intended plan; scope and timing still subject to change |
| **Committed** | Assigned owner, scope, and timeline/milestone backed by org agreement |
| **In progress** | Actively building or testing; alone does not guarantee delivery |
| **Pilot / Preview** | Limited user trial; support level published separately |
| **Released / Supported** | Ready per defined support contract and scope |
| **Paused / Cancelled** | Halted or dropped investment with recorded rationale and impact |

Never display **Planned** items as **Committed**. Nor treat a finished engineering milestone as a user-ready release before docs, guardrails, support, and telemetry exist.

### 3.3. When Should Dates Be Published?

Publish specific dates as commitments only when you have:

- Sufficiently clear scope and verifiable completion criteria.
- Assigned accountable owner and matching capacity.
- Managed critical dependencies.
- Completed risk review, testing, and support plans.
- Communication channels if scope or dates slip.

For discovery items, publish the **next decision review window** instead of inventing launch dates. For example, "Review pilot results at end of March" communicates a decision milestone—never implying "production support launches end of March."

## 4. A Public IDP Roadmap Template

The example below is **purely hypothetical**, illustrating language and structure. Entries are not universal targets for any enterprise.

| Theme / outcome | Audience | Horizon | Status | Scope / conditions | Expected evidence |
| --- | --- | --- | --- | --- | --- |
| Cut HTTP service creation time in dev | Application teams | Now | Pilot | Stateless HTTP, two tested runtimes | p75 to test deploy and self-service completion rate |
| Improve namespace error clarity and quota requests | Dev/test teams | Now | In progress | Standard resources | Fewer config failures and repeat tickets |
| Add reliable owner/runbook lookup | All teams | Next | Planned | Catalog-registered services | Higher valid metadata and owner-lookup rates |
| Assess staging PostgreSQL demand | Teams with test data | Next | Discovery | Clarify backup, quota, IAM | Validated JTBD, baseline, support cost |
| Production deploys for stateful workloads | Teams with specialized workloads | Later | Candidate | Undefined | Risk, ops ownership, demand volume |
| Build custom CI/CD engine | Undefined | — | Not planned | Existing tools in use | Revisit only for major verified capability gaps |

### 4.1. Example of a Well-Written Roadmap Item

> **Problem:** Teams creating HTTP services must file environment tickets and wait on manual intervention.  
> **Hypothesis:** A dev/test golden path combining templates, quota-checked namespace provisioning, and standard pipelines will raise self-service completion.  
> **Status:** Pilot; no commitment yet to expand to production.  
> **Scope:** Stateless HTTP on listed runtimes, standard namespaces, onboarded teams.  
> **Metrics:** Eligible completion rate, p75 from start to first deploy, policy errors, unowned resources.  
> **Next decision point:** Review pilot outcomes, then decide to iterate, expand, or stop.

This phrasing clarifies that an investment is still under validation, inviting feedback without guessing readiness.

### 4.2. Roadmaps Change Normally, Yet Need History

Organizations should record:

- Update date, owner, and roadmap version.
- Items changing horizon, status, or scope.
- Change rationale tied to feedback, cost, risk, or dependencies.
- Teams relying on impacted commitments.
- Contact channel and alternative paths.

If a **Committed** item slips, proactively notify dependent teams detailing scope, cause, and impact. For **Candidate** or **Discovery** items, update statuses openly without framing adjustments as broken promises.

## 5. Support Boundary Matrices Must Be Specific Enough for Users to Self-Decide

A page saying only "Database creation supported" is insufficient. Users need database engine, version, environment, data class, quota, backups, ownership, and support tier.

Mandatory dimensions to address:

| Dimension | Questions |
| --- | --- |
| **Audience** | Who is eligible: teams, roles, permissions, pilot cohorts? |
| **Capability / Offering** | Exactly which actions can be self-served? |
| **Workload** | HTTP, worker, batch, stateful; which runtimes and versions? |
| **Environment / Region** | Dev/test/staging/prod, which cloud accounts and regions? |
| **Data classification** | Accepts sensitive data or special compliance rules? |
| **Resource limits** | CPU, RAM, storage, resource counts, quotas, budgets? |
| **Lifecycle** | Supports create, modify, upgrade, renew, backup, restore, delete? |
| **Support tier** | Preview, standard, assisted, or out of scope? |
| **Responsible owner** | Who runs the platform; who owns workloads and data? |
| **Failure handling** | Retries, cleanup, rollback, incidents, escalation? |
| **Compatibility** | API/template versions, support timelines, migrations? |

### 5.1. Classifying Support Tiers

| Tier | What users can expect | What must be published |
| --- | --- | --- |
| **Standard / Supported** | Workflow, docs, guardrails, status, and committed support | SLIs/SLOs, help channels, scope, owner, lifecycle |
| **Assisted** | Achievable with human coordination or approval | Prerequisites, contact, review criteria, expected response |
| **Preview / Beta** | Limited trial; functionality subject to change | Pilot cohorts, limits, expected stability, feedback channel |
| **Out of scope** | IDP has no offering or support obligation for this case | Rationale, alternatives, how to submit demand |
| **Deprecated** | Usable during transition; new creation discouraged | Cutoff date, migration guide, remaining support scope |
| **Retired** | Stopped accepting new requests; retirement complete | Replacement path and contacts for leftover data/deps |

**Out of scope does not equal policy violation.** A production need without an offering may be completely legitimate for the organization; it simply follows a different review path. Conversely, trying to grant unauthorized permissions is a control issue, not merely "unsupported."

### 5.2. Support Matrix Example

Suppose an IDP provides three offerings:

| Offering | Standard support | Conditional | Out of scope |
| --- | --- | --- | --- |
| **Create HTTP service** | Tested Java/Node runtimes, dev/test envs | Reviewed pipeline customization | Production stateful workloads |
| **Provision namespace** | Dev/test within quota, valid owner & IAM | Quota increase after approval | Auto-creating new clusters |
| **Dev/test PostgreSQL** | Published engine/version, standard size, test data | Larger storage after review | Production HA, cross-region restore |

This matrix is **illustrative**. Each organization chooses real runtimes, quotas, policies, and support levels. If production is unsupported, the portal must display limits **before** users fill out a long form and submit.

### 5.3. "Working Functionality" Differs from "Operational Commitment"

A template might successfully scaffold a repo in a demo while lacking anyone committed to upgrading runtimes, fixing provider-broken pipelines, or resolving provisioning outages. It may qualify as **preview**, not yet **supported**.

A formally published offering should declare: owner, eligible users, inputs, outputs, READY criteria, policies, failure states, support, deprovisioning, and lifecycle. This lets dev teams evaluate whether they can rely on it long-term.

## 6. Publishing Support Hours, SLOs, and Accountability Boundaries

A "supported" promise must clarify support **for what, by whom, via which channel, and under which conditions**.

### 6.1. Separating Technical Metrics from Support Commitments

- **SLI (Service Level Indicator):** measurements like provisioning request success rate or API latency.
- **SLO (Service Level Objective):** quality target with a measurement window, e.g., share of valid requests completing within a timeframe.
- **SLA (Service Level Agreement):** formal agreement carrying binding obligations. Do not call every internal target an SLA.
- **Support response target:** expected acknowledgment/response time for requests; distinct from fix time or new feature delivery.

Example **hypothetical service levels**, not standards for every IDP:

| Request type | Channel | Example response target | What must not be misunderstood |
| --- | --- | --- | --- |
| Business-hours Q&A | Help channel / ticket | Within one business day | Does not guarantee new features ship in one day |
| Non-critical provisioning bug | Bug ticket with request ID | Respond within one business day | Resolution may need investigation and separate ETA |
| Outage impacting multiple prod services | Incident/on-call per policy | Per published incident priority process | Do not submit as ordinary feature request |
| Feature idea | Product intake | Confirm receipt and periodic triage cadence | Acknowledgment is not development approval |
| Policy exception | Authorized approval form | Per review cycle and risk level | Submitting request does not bypass policies |

Do not claim "24/7 support" when the platform merely collects automated alerts without human on-call responders meeting published commitments.

### 6.2. Responsibility Matrix

| Component | Platform accountability | Application team accountability |
| --- | --- | --- |
| Service templates & workflows | Correctness within supported scope, docs, version upgrades | Config choices and maintaining business code |
| CI/CD golden path | Platform pipelines, embedded policies, observability | Business tests, change checks, release decisions per process |
| Self-provisioned namespaces/resources | Provisioning workflow, platform quotas/policies, execution status | Resource ownership, valid usage, deletion when unused |
| Service catalog | Catalog platform, sync, metadata rules | Keeping team-owned owner or data fields current |
| Observability | Presets, collection wiring, committed deep links | Business metrics, tuning alert thresholds, service debugging |
| Platform API incidents | Triage, recovery, communication per role | Supplying request IDs, evidence, coordinating impacted services |

Boundaries vary by organizational structure. Explicitly document when a separate database team operates DBs or a managed service handles backup/restore. **Never imply application SLOs just because the IDP provisions infrastructure.**

## 7. Surfacing Information Exactly Where Users Need It

Central documentation matters, yet users should never have to hunt across dozens of pages to discover prerequisites.

| Touchpoint | Content users must see |
| --- | --- |
| **Portal homepage** | Common journeys, platform health status, roadmap and support links |
| **Capability/offering page** | Purpose, scope, eligibility, limits, support tier, owner |
| **Software template** | Runtimes, environments, defaults, guardrails, versions, exclusions |
| **Self-service form** | Permissions, quotas, required inputs, fail-fast checks, result preview |
| **API / CLI** | Versioned contracts, status codes, request IDs, retry/cleanup options |
| **Service catalog page** | Owner, environments, runbook, dashboards, linked offerings & versions |
| **Roadmap** | Problems, outcomes, horizons, commitment tiers, feedback, review dates |
| **Release notes** | New features, changes, impact, upgrade guides, contacts |
| **Help / status page** | Incidents, help channels, hours, triage, recovery info |

Example: an engineer selecting **Create PostgreSQL** should see "dev/test only; production out of scope" plus the production request path upfront—showing that error after workflow failure is too late.

### 7.1. Using One Managed Source of Information

To prevent contradictions, store offering metadata, lifecycle statuses, and support URLs in a versioned source rendered consistently across portal, catalog, and API docs. The roadmap has its own owner yet links directly to live offerings.

Whenever details change, verify all surfaces display matching values: **preview/supported** status, supported runtimes, quotas, accountable owners, and escalation paths.

Never put "expected production support date" as a promise inside a template when the roadmap item is still in discovery.

## 8. Designing Request Intake as a Product

Good intake guides users to submit the right request type and know what happens next. A single uncategorized chat channel loses requests, prevents trend analysis, and leaves requesters in the dark.

Intake goals:

- Capture enough context to route accurately.
- Minimize re-entering known fields, especially owner, offering, and request ID.
- Route to the right owner.
- Give submitters status visibility, rationale, and next steps.
- Feed recurring needs into product discovery and roadmap.
- Never slow down urgent incident response.

### 8.1. Request Types That Must Not Be Handled Identically

| Request type | Characteristics | Appropriate handling path |
| --- | --- | --- |
| **How-to / Q&A** | User unsure how to perform task | Docs, help channel, onboarding |
| **Bug / workflow failure** | Supported capability misbehaves | Bug triage, severity, logs/correlation ID |
| **Incident** | Active outage or broad disruption | Incident process, on-call, status updates |
| **Access / entitlement** | Needs valid permission to use capability | IAM / approval workflow |
| **Resource quota / exception** | Config beyond limits or policies | Risk, quota, authority review |
| **Feature / capability request** | Unmet demand outside current product scope | Product discovery, impact assessment |
| **Documentation issue** | Wrong, missing, or stale guide | Docs owner, fix and confirm |
| **Change / deprecation concern** | Service impacted by versioning or retirement | Migration owner and transition plan |

A production outage must never queue behind new template ideas; a feature request must never inherit incident urgency merely because a requester wants it before a project deadline.

### 8.2. One Entry Point, Multiple Routing Paths

~~~mermaid
flowchart TD
    A["User needs support / has suggestion"] --> B["IDP Entry Point: Help / Request"]
    B --> C{"Issue type?"}
    C -->|Incident| D["On-call + incident process"]
    C -->|Bug| E["Platform bug triage"]
    C -->|How-to| F["Docs + support"]
    C -->|Access / quota| G["Entitlement or exception owner"]
    C -->|Capability request| H["Product discovery + backlog"]
    C -->|Deprecation| I["Migration / lifecycle owner"]
    D --> J["Status, response, and outcome"]
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K["Update docs, product signals, and roadmap"]
~~~

Use existing portals, ticketing tools, and chat. You do not need to build a custom ticketing app; what matters is **connected workflows and status**, clear owners, and feedback data.

## 9. Designing Request Forms with Enough Context Without Overload

Users want speed; resolvers want complete data. Tailor required fields by request type instead of forcing one massive form everywhere.

### 9.1. Common Fields

| Field | Rationale |
| --- | --- |
| Request ID | Lookup, preventing lost items, progress linking |
| Request category | Routing to appropriate owner |
| Submitter and team | Accountability and response channel |
| Related capability/offering or service | Understand scope and owner |
| Job objective | Know what user is trying to accomplish |
| Current impact | Assess severity and risk |
| Start / occurrence timestamp | Incident and frequency analysis |
| Environment, version, technical request ID | Reproducibility when needed |
| Non-sensitive evidence | Errors, timestamps, log links, or correlation IDs |
| Sharing permissions & sensitivity | Keep tokens, secrets, or sensitive data out of tickets |

### 9.2. Type-Specific Fields

**Feature requests** prioritize problem context: who is affected, frequency, current workaround, impact, desired outcome, and constraints. Do not force requesters to design a complete technical solution.

**Bugs** need reproduction steps, expected vs. actual behavior, version, environment, correlation ID, and timestamp.

**Incidents** need outage symptoms, blast radius, affected services/environments, start time, temporary workarounds, and urgent contact channel.

**Exceptions / quotas** need target resource, exceeded limit, rationale, duration, owner, data/risk tier, and compensating controls.

### 9.3. Feature Request Example

~~~yaml
kind: PlatformProductRequest
apiVersion: platform.example.org/v1
metadata:
  id: PR-2027-014
  submittedBy: team-payments
  category: capability-request
spec:
  job: "Tao moi truong staging cho dich vu HTTP"
  currentWorkaround: "Mo ticket va cho cap namespace"
  affectedTeams: 4
  frequencyPerMonth: 12
  desiredOutcome: "Tu hoan tat provision trong quota"
  currentImpact: "Cho phe duyet va ban giao thu cong"
  requestedScope:
    environment: staging
    workload: http-stateless
  constraints:
    - iam
    - quota
    - cost-owner
  evidence:
    - "link-to-aggregated-ticket-summary"
  status: submitted
~~~

This schema **illustrates how to capture product info**, not a default IDP tool schema or real org data. Never block users on exact metrics they lack; let them submit estimates flagged with confidence levels.

## 10. Clear Handling Statuses Build Trust

Submitting a request into a black hole is a product failure, even if the platform executes technical tasks well.

### 10.1. Lifecycle for Product Demand

| Status | Meaning | What users see |
| --- | --- | --- |
| **Submitted** | System received request | ID, timestamp, lookup link |
| **Acknowledged** | Owner or intake confirmed receipt | Assignee and expected triage cycle |
| **Needs information** | Insufficient context to evaluate problem | Specific questions and how to reply |
| **Under discovery** | Validating problem, scale, and options | Current learning focus and update cadence |
| **Accepted to backlog** | Demand logged, not a delivery commitment | Tracked issue and prioritization criteria |
| **Planned / Committed** | Scheduled or committed at published tier | Scope, owner, certainty level |
| **Delivered** | Capability released within defined scope | Offering link, guide, version, limits |
| **Declined / Not now** | Not funded or outside strategy | Core rationale and alternatives if any |
| **Closed / Superseded** | Closed or merged into another demand | Resolution and linked record |

Not every request traverses every state. A how-to question resolves in one support touch; an incident follows urgent escalation.

### 10.2. Feedback Loop Diagram

~~~mermaid
flowchart LR
    A["Submitted"] --> B["Acknowledged"]
    B --> C{"Enough info?"}
    C -->|No| D["Needs information"]
    D --> C
    C -->|Yes| E["Discovery / triage"]
    E --> F{"Decision"}
    F -->|Prioritized| G["Planned / committed"]
    F -->|Deferred| H["Declined / deferred + rationale"]
    G --> I["Pilot / released + support"]
    I --> J["Report outcome to submitter"]
    H --> J
    J --> K["Feed lessons into roadmap / docs"]
~~~

**Acknowledged is not Accepted**, and **Accepted to backlog is not Committed delivery**. Maintaining this linguistic boundary prevents over-promising.

## 11. Triaging and Prioritizing Requests by Impact

After intake, classify by nature and risk before applying product scoring.

### 11.1. Core Decision Flow

1. Is this an active incident, security risk, or time-bound compliance duty? If yes, route immediately.
2. Is a **committed supported capability** broken? If yes, route to bug/incident triage by impact.
3. Does the user simply lack permissions or have a config error solvable via docs?
4. Is it out of scope yet valid under policy? Route to product discovery or assisted path.
5. Does it duplicate a logged demand? Link the evidence and keep the requester subscribed.
6. If a new investment opportunity, assess value, reach, frequency, risk, maintenance cost, reuse, and confidence.

### 11.2. Criteria Table for Feature/Capability Requests

| Criterion | Question | Suggested evidence |
| --- | --- | --- |
| **JTBD & pain** | Which job is blocked or slow? | Interviews, observation, journeys |
| **Reach** | How many eligible teams/requests benefit? | User segments and ticket counts |
| **Frequency** | How often does the job occur per period? | Telemetry, request history |
| **Impact** | Does it cut time, errors, support, or risk? | Baselines and outcome hypotheses |
| **Constraints** | What IAM, data, policy, and ops rules apply? | Security/SRE/FinOps review |
| **Dependencies** | Does it unlock multiple golden paths? | Capability graph |
| **TCO** | What do build, support, maintenance, upgrades, retirement cost? | 12–24 month estimates |
| **Confidence** | Is evidence sufficient or is a pilot needed? | Sources, sample size, reliability |

Submitter volume, chat emoji counts, or first-come ordering must never be the sole roadmap drivers.

### 11.3. Rejections and Deferrals Still Need Helpful Responses

A sample response:

> "Your request for production PostgreSQL provisioning has been logged. Current offerings cover dev/test only; production requires backup, restore, and on-call ownership reviews. We have not committed to a production offering in this cycle. We will re-evaluate demand and cost at the next review window; for urgent needs, please use the existing production resource request process."

This gives the requester **rationale, current limits, alternatives, and next steps**. Avoid bare "not on the roadmap" replies when the roadmap omits why.

## 12. Designing Support Paths for Incidents and Urgent Requests

Incidents require different speed and coordination than feature intake.

### 12.1. Recognizing Incident Escalation Criteria

Examples:

- Provisioning API or platform deployments failing across teams.
- IDP granting incorrect permissions or bypassing critical policies.
- Widespread disruption to a committed production golden path.
- Shared capability failure directly blocking service recovery.

Organizations must define their own severity and priority rules. Never assume "production" automatically makes every ticket critical; weigh blast radius, impact, and available workarounds.

### 12.2. Status Updates Should Follow Events

A status page can show: impacted components, detection time, symptoms, scope, workarounds if available, next update timestamp, and recovery state. Afterward, link the relevant post-incident review.

Never promise exact recovery ETAs without basis. You can publish **the next status update time** without misrepresenting it as a recovery ETA.

### 12.3. Incident Responses Should Follow a Consistent Template

Illustrative notice:

> "Since 09:20, some dev/test namespace provisioning requests have hit timeouts. The Platform team is investigating; confirmed information shows running workloads remain unaffected. New requests may experience delays. The next update will be posted on the status page as new details emerge."

Do not speculate on root cause or blast radius without evidence. When both a status page and help channel exist, link to one canonical notice to avoid contradictory comms.

## 13. Communicating Changes, Release Notes, and Deprecations

Publishing a roadmap is only half the story. Once adopted, version or scope changes directly impact application teams.

### 13.1. What Belongs in Release Notes?

Release notes should cover:

- **Changes:** What actions, configs, quotas, templates, APIs, or policies changed?
- **Who is impacted:** Teams, environments, service types, versions.
- **Status:** Preview, supported, deprecated, or retired.
- **Required actions:** Upgrade, update config, verify permissions, or none?
- **Compatibility:** Breaking contract changes or migrations?
- **Dates and milestones:** Effective dates and cutoffs once confirmed.
- **Contacts:** Support owner and bug reporting channel.
- **Release evidence:** Documentation and verified acceptance criteria.

### 13.2. Handling Breaking Changes or Deprecations

A responsible process:

1. Identify affected offerings and versions.
2. Trace active consumers via catalog, telemetry, configs, or authoritative sources.
3. Assess impact, data/resource migrations, and rollback options.
4. Announce rationale, confirmed deprecation dates, and replacement paths.
5. Provide migration guides, conversion tools if needed, and scaled support.
6. Track unmigrated consumers and resolve remaining dependencies.
7. Block new creation, decommission, or retire per approved plan.

A **Deprecated** notice does not mean immediate shutdown. A **Retired** version must no longer be promoted as a new portal option.

### 13.3. Avoiding Silent Golden Path Changes

Suppose the platform team changes a default resource preset or pipeline version. New services reflect the update while old ones keep prior configs. Explicitly state whether changes apply **only to new creations or also to running services**. If driven by a mandatory policy, define migration duties by scope and deadline.

## 14. Metadata Example Linking Roadmap, Offerings, and Support Channels

Use a versioned metadata source so portal and docs render consistently. Below is an **illustrative schema**, not a standard of Backstage, a ticketing tool, or a specific live API.

~~~yaml
apiVersion: platform.example.org/v1
kind: PlatformOffering
metadata:
  id: namespace-devtest
  title: Namespace self-service cho dev/test
  owner: platform-engineering
spec:
  status: supported
  value: "Cap namespace co quota ma khong can ticket thu cong"
  audience:
    - onboarded-application-teams
  scope:
    environments: [dev, test]
    workloadKinds: [http, worker]
    excluded:
      - production
      - custom-cluster
  prerequisites:
    - valid-owner
    - namespace-create-entitlement
    - available-quota
  inputs:
    - serviceId
    - owner
    - environment
    - resourcePreset
  outputs:
    - requestId
    - namespaceName
    - statusUrl
  readyCondition: "READY and accessCheck=PASS"
  guardrails:
    - role-based-access
    - resource-quota
    - audit
  lifecycle:
    version: "1"
    deprovisionSupported: true
  support:
    ownerTeam: platform-engineering
    channel: platform-help
    hours: business-hours
    incidentRoute: platform-oncall
    documentation: https://docs.example.org/platform/namespace-devtest
  roadmap:
    linkedTopic: improved-quota-remediation
    plannedFeaturesAreSupported: false
~~~

Publish status **supported** only when workflows, policies, outcomes, docs, owners, and support genuinely meet the contract. The roadmap attribute merely links related direction; it does not widen offering scope.

### 14.1. Intake Metadata Enabling Automated Routing

Example request payload:

~~~json
{
  "requestId": "PR-152",
  "category": "capability-request",
  "offeringId": "namespace-devtest",
  "submittedByTeam": "team-orders",
  "summary": "Can namespace staging theo quota",
  "job": "Trien khai thu nghiem truoc production",
  "frequencyEstimatePerMonth": 6,
  "status": "ACKNOWLEDGED",
  "ownerTeam": "platform-product",
  "nextReviewWindow": "next-monthly-triage"
}
~~~

Submitters see which team holds the request, what information is needed next, and when it will be reviewed. Never force users to populate fields they cannot know, especially frequency and cost.

## 15. Operating Model for Publishing and Intake Ownership

Roadmaps, catalogs, support, and triage require owners so pages do not decay into stale brochures.

| Duty | Typical lead | Collaborators |
| --- | --- | --- |
| Roadmap, user segments, outcomes, priorities | Platform product owner / platform lead | Application teams, engineering managers |
| Offering status, scope, API/template versions | Platform capability owner | Security, SRE, technical writers |
| Documentation, discoverability, announcements | DevEx / documentation owner | Platform engineering, team reps |
| Bug triage and reliability | Capability-operating team | SRE, provider owners |
| Incidents, status communications | Incident commander or on-call per process | Capability owner and impacted teams |
| Policy exceptions and entitlements | Policy/IAM owner | Platform, Security, Compliance |
| Product intake, deduplication, feedback replies | Product owner / DevEx | Requesting teams |
| Release notes and deprecation | Release / lifecycle owner | Dependent teams |
| Effectiveness, metrics, and cost reviews | Product owner with platform engineering | FinOps, SRE, engineering managers |

Role titles vary by org size, yet every responsibility needs a clear accountable owner or group.

### 15.1. Sustainable Operating Cadence

A practical cadence might include:

- **Continuous:** Handle incidents, bugs, and access issues via support paths.
- **Weekly or per team cadence:** Triage new backlog items, deduplicate, reply to submitters.
- **Monthly:** Review JTBD trends, recurring ticket causes, capability outcomes, costs, and roadmap.
- **Before major releases:** Update offering contracts, docs, release notes, migrations, and notify dependents.
- **Periodic lifecycle audits:** Verify support metadata, owners, doc URLs, SLOs, and nearing deprecations.

This is a **reference cadence**, adaptable to scale. What matters is that submitters know when items are reviewed and have clear response expectations.

## 16. Measuring Publishing and Intake Quality

Hundreds of roadmap page views do not prove clarity. High chat volume does not prove strong support. Measure **users' ability to self-decide and complete jobs**.

| Objective | Metric | Interpretation |
| --- | --- | --- |
| Know accurate support scope | Rate of choosing right offering after viewing scope | Interviews or task tests; not just page views |
| Cut misrouted requests | Rerouted tickets / total tickets | Break down by type and cause |
| Transparent intake acknowledgment | Time from submitted to acknowledged | Separate auto-replies from owner pickup |
| Useful feedback | Share of requests with clear owner and next step | Audit rationale quality too |
| Request progress visibility | Share of requests updated within published SLA | Separate product requests from incidents |
| Reduce manual support | Repeat questions / 100 eligible journeys | Track by team and topic |
| Trustworthy roadmap | Rate of committed items hitting scope/milestones; change reasons | Never mix discovery with committed |
| Self-service capability | Eligible journeys completed unaided | Measure final outcomes, not API accepted |
| Support quality | Resolution time by severity; post-resolution feedback | Never confuse response SLA with recovery SLA |
| Lifecycle management | Consumers still on retiring versions | Act ahead of deadlines |
| Product intake value | Rate of recurring issues validated, tested, and solved | Never measure solely by approved features |

### 16.1. Example of Reading Intake Numbers

Suppose a hypothetical month sees 120 IDP support contacts:

- 40 how-to questions;
- 32 bugs or friction on supported capabilities;
- 20 new capability proposals;
- 18 permission/quota issues;
- 10 change or deprecation concerns.

Upon triage, 28 how-to questions repeat the exact same two doc gaps, and 15 workflow errors occur at the same provisioning step.

This data does not justify building 20 new features. It suggests **fixing one doc page and one provisioning step** creates more value than adding new offerings. Confirm by tracking completions and repeat contacts post-fix.

### 16.2. Separating Denominators for Two Metrics

Suppose a month has 80 environment requests:

- 50 requests fall within published self-service scope;
- 42 of 50 eligible requests complete unaided;
- 30 requests target unsupported environments or configs.

Then:

\[
\text{Coverage}=\frac{50}{80}=62.5\%
\]

\[
\text{Self\text{-}service completion in scope}=\frac{42}{50}=84\%
\]

\[
\text{Fully self\text{-}served demand}=\frac{42}{80}=52.5\%
\]

Three numbers answer distinct questions. Low coverage signals scope expansion opportunities; low in-scope completion signals workflow, doc, or support defects. Pair both with policy, incident, and unowned-asset guardrails.

### 16.3. Evaluating Information Clarity via User Testing

Ask a newcomer to complete five tasks:

1. Check whether production PostgreSQL is supported by the IDP.
2. Find who helps when self-provisioned namespaces hang.
3. Distinguish preview features from supported features.
4. Submit a new runtime proposal without designing the implementation.
5. Find why a request closed and its next review window.

Observe completion time, page hops, wrong channels, and wrong answers. **These UX tests** catch flaws page-view dashboards never surface.

## 17. End-to-End Applied Scenario

**Hypothetical scenario:** Minh Phat Corp has 16 dev teams. The IDP provides a service catalog, two HTTP templates, a dev/test namespace API, standard pipelines, and observability links. Several teams prepare to build staging and production services.

Problems emerge:

- Current roadmap is a table of plugin names and target dates with no commitment tiers.
- Portal fails to clarify production sits outside namespace API scope.
- Users drop requests into chat; many messages lack owners or statuses.
- One team mistakes "Support PostgreSQL" on the roadmap for a live offering.
- Provisioning errors force pinging individual platform engineers because no request ID or status page exists.

### 17.1. Redesigning the Product Promise

The platform team publishes:

> "The IDP supports self-service HTTP service bootstrapping and standard namespace provisioning in dev/test for eligible teams. Workflows return a request ID, live status, and READY outcome once environments are genuinely usable. Production and stateful databases sit outside this offering; related needs enter through a dedicated evaluation workflow."

This is actionable: who can use it, what it does, completion criteria, limits, and next steps.

### 17.2. Shifting the Roadmap to Outcomes

Instead of "PostgreSQL Plugin — June," the roadmap states:

| Problem | Status | Expected outcome | Limits / dependencies |
| --- | --- | --- | --- |
| Users lack quota info during namespace creation | In progress | Cut errors and repeat support asks | Dev/test only |
| Several teams want staging environments | Discovery | Verify volume, policies, cost, ownership | No release commitment yet |
| Service catalog lacks reliable owners | Planned | Raise valid owner/runbook lookup rate | Depends on team registry source |
| Production PostgreSQL | Candidate | Assess demand and ops requirements | No offering or launch date yet |

Each row lists an owner and feedback channel. Users tell instantly what works today versus what remains under study.

### 17.3. Redesigning Intake

The team establishes **Help & Requests** with paths for "Report bug," "Incident," "Permissions/quota," "Propose capability," "How-to guide," and "Deprecation issue." Users view request IDs and live statuses.

Feature requests undergo periodic product-owner triage by impact, frequency, scope, and TCO. Real incidents route straight to incident response—never waiting for roadmap meetings.

### 17.4. Running a Pilot and Reviewing Feedback

One month after publishing clear scope and intake:

| Illustrative metric | Before | After | Interpretation |
| --- | ---: | ---: | --- |
| Environment requests filed to wrong ticket type | 18/60 | 6/58 | Signal of clearer scope info |
| Product requests showing owner and next step | 8/25 | 23/26 | Transparency improvement |
| Repeat asks "Is production supported yet?" | 14 times | 4 times | Follow up across segments |
| In-scope self-service namespace completion | 35/45 | 43/49 | Workflow may have improved; don't credit docs alone |
| Out-of-scope production requests | 15 | 16 | Unserved demand persists |

**All numbers are examples.** Fewer questions do not automatically prove faster user task completion. Combine surveys, journey p75 durations, and guardrails before expanding offerings.

The biggest win is that users **know what to expect today, where unsupported requests go, and how they will receive answers**.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Roadmap lists only tools | Users cannot infer impact or scope | Write problem statements and outcomes |
| Treating every roadmap item as a dated promise | Trust collapses when discovery shifts | Separate candidate, planned, committed, released |
| Listing pilot features in catalog as supported | Users depend on unsupported tooling | Publish preview status, limits, and accountabilities |
| Failing to state production is out of scope | Users discover limits too late | Show exclusions upfront on offerings, forms, and APIs |
| Advertising "24/7 support" without real on-call | Creates unfulfilled expectations | Specify channels, hours, severities, and owners |
| One chat room for all requests | Incidents, bugs, and ideas collide | Single intake entry with distinct routing paths |
| Acknowledging tickets then going silent | Requesters left guessing outcomes | Statuses, owners, review cycles, closed-loop replies |
| Rejecting with bare "not on roadmap" | Users miss rationale and alternatives | Explain decision and next path |
| Failing to link duplicate requests | Distorts demand frequency | Deduplicate, link subscribers and evidence |
| Ignoring out-of-scope volume | Reports high self-service rate despite low coverage | Track coverage and completion side by side |
| Changing templates/APIs unannounced | Breaks dependent teams' workflows | Version, release notes, migration guides |
| Unclear doc and support owners | Content goes stale unmaintained | Assign owners and audit cadences |
| Equating response time with fix/delivery time | Requesters misread commitments | Separate time definitions and certainty tiers |

## 19. Applied Exercise

You are the platform product owner of an IDP supporting two offerings: **Create HTTP Service Dev/Test** and **Provision Namespace Dev/Test**. The company has 20 app teams. This quarter, 5 teams ask for production databases, 8 teams want a Node.js template, 3 teams hit frequent permission errors, a service catalog shows stale owners, and an incident took down the namespace API.

### Tasks

1. Draft a **Support Scope** page listing standard, assisted, preview, and out-of-scope items across permissions, workloads, environments, quotas, and ownership.
2. Create three roadmap items framed by **problem and outcome**; assign horizons, statuses, and certainty tiers.
3. Design a single "Help & Requests" entry point routing separately for incidents, bugs, access, and capability requests.
4. Describe the state machine of a feature request from submission to decision; explain when backlog entry is not a delivery commitment.
5. Write a sample response for an unsupported production database request with rationale and next steps.
6. Draft release notes when the HTTP template changes its default runtime and an API version nears deprecation.
7. Propose four metrics for scope/intake clarity and three metrics for golden path outcomes/guardrails.
8. Propose a review cadence and accountable owners for keeping roadmap, support docs, and product status current.

### Suggested Answers

**Support scope:** Supported scope covers stateless HTTP services and standard dev/test namespaces with published IAM, quotas, owners, and pipelines. Production databases sit outside this offering; route to existing production resource workflows or evaluate as a new capability. Never call production a policy violation merely because self-service lacks it.

**Roadmap:** Route frequent permission errors into bug/reliability triage; if critical, prioritize by risk. Validate Node.js template demand, runtime maintenance, and support cost before committing. Place production databases in discovery to examine backups, restores, data rules, SLOs, and ownership.

**Intake:** Route incidents straight to on-call; bugs to technical triage with request ID; access to IAM; feature requests to product discovery. Every request displays owner, status, and next-step notice.

**Metrics:** Misrouted tickets; acknowledgment time; share of requests with clear next step; rate of users identifying scope correctly; self-service completion rate; p75 from start to READY; permission/quota errors or unowned resources. Never rely on roadmap page views alone.

## 20. Credible Publishing Checklist

| Question | Passing criteria |
| --- | --- |
| Is the roadmap framed around needs and outcomes? | Every item states problem and beneficiary group |
| Are horizons separated from commitments? | Discovery/planned/committed/released clearly marked |
| Does every offering define concrete scope? | Runtimes, environments, data, quotas, versions |
| Are limits visible before action? | Forms, catalog, and API docs surface exclusions |
| Are owner and support tiers clear? | Channels, hours, severities, SLIs/SLOs if applicable |
| Are request types routed appropriately? | Incidents, bugs, access, exceptions, ideas, docs split |
| Can users look up their requests? | Request ID, owner, status, next step |
| Does triage rely on evidence? | JTBD, impact, reach, frequency, TCO, risk |
| Do rejections still receive answers? | Rationale, alternatives, next review date |
| Are change/retirement workflows defined? | Release notes, versioning, migrations, notices |
| Is communication quality measured? | Scope clarity, misrouting, support load, feedback |
| Are periodic updates assigned? | Owners, review dates, change history |

## 21. Key Takeaways

- **Roadmap** publishes direction and commitment tiers; **catalog/offerings** describe what is usable today; **support contracts** define operational boundaries and accountabilities.
- Present roadmaps by **users, problems, outcomes, scope, and certainty**. Discovery, plans, and supported features must never read alike.
- Support boundaries must be clear across workloads, environments, data, quotas, versions, lifecycle, and escalation paths. **Out of scope** differs from **policy violation**.
- One easy-to-find intake door can route cleanly into distinct workflows for incidents, bugs, access, exceptions, and product ideas.
- **Acknowledged ≠ Accepted, Accepted ≠ Committed, Committed ≠ Released.** Each state requires an owner, visible status, and response window.
- Declining or deferring demand still merits clear rationale and next steps. Recurring requests fuel product discovery.
- Update roadmap, offering status, release notes, and docs whenever scope or lifecycle shifts; proactively alert dependent teams.
- Measure **information clarity, intake quality, self-service completion, and operational guardrails** together to confirm transparency truly helps developers work better.

**Self-check question:** A dev team sees "Production PostgreSQL — Next" on the roadmap and schedules go-live in two months, even though the product currently supports dev/test only. How would you fix your published comms and intake flow to prevent that misunderstanding while capturing useful demand signals from the team?
