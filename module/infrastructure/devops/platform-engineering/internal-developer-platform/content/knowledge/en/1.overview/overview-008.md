# Organizational Prerequisites Before Building an IDP

An **Internal Developer Platform (IDP)** can help development teams self-create services, provision resources, and deploy software along **golden paths**. Yet an organization does not become ready to build an IDP simply because it already has Kubernetes, Terraform, CI/CD, or a developer portal. Larger challenges typically lie in **ownership, shared standards, decision-making, operational capacity, and understanding developer needs**.

Therefore, the right question before investing is not merely "Which tools should we install?", but:

> **Does the organization have a sufficiently significant, recurring problem worth solving with a shared platform, someone accountable for that product, and the ability to sustain commitments to the teams using it?**

This lesson belongs to the **Overview** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. It outlines the prerequisites **needed to start responsibly**, capabilities that **can mature gradually**, how to validate readiness, and how to pick a small yet valuable IDP pilot. Its scope covers service catalogs, templates, self-service APIs, guardrails, platform operations, and measuring developer experience, while emphasizing that **not every component must be completed on day one**.

## 1. Distinguishing "ready to start" from "already a complete platform"

An IDP usually evolves across multiple iterations with internal users. Requiring dozens of strict technical prerequisites upfront traps organizations in one of two extremes:

- **Going too big too early:** buying or deploying a portal, building a full catalog and workflow engine before understanding which tasks cost developers time.
- **Delaying indefinitely:** assuming company-wide standardized cloud architecture, a complete service catalog, and a large SRE team are required before starting a single self-service workflow.

A practical approach splits prerequisites into three tiers:

| Tier | Meaning | Examples |
| --- | --- | --- |
| **Minimum starting prerequisites** | Without these, pilots easily lack customers, owners, or safe operability. | Concrete problem, pilot team, decision-maker, execution owner, permission scope, and outcome metrics. |
| **Capabilities built with the pilot** | Need not exist beforehand, yet must be built so the pilot yields usable results. | Simple API or CLI, tested template, workflow status, permission/quota checks, support runbook. |
| **Later maturity capabilities** | Valuable as scope and adopting teams grow. | Org-wide catalog, multiple golden paths, scorecards, granular chargeback, marketplace, multi-cloud support. |

**"Readiness" is not a one-time certificate.** Many assumptions about demand, reliability, and cost can only be verified once real users run tasks through an initial platform version.

## 2. A clear, recurring, worthwhile developer problem

The first prerequisite is **a real journey experiencing friction**, not merely a desire to "modernize DevOps."

Common signals include:

1. Creating a new service requires copying configs from multiple repositories, asking specialists, and manually editing pipelines.
2. Provisioning staging databases or namespaces requires many tickets despite nearly identical inputs and rules.
3. Teams do not know who owns a service, where dashboards live, who may deploy, or who to page on failures.
4. Teams have inconsistent setups for logging, identity, backups, and security checks.
5. Infrastructure teams answer many identical requests, leaving no capacity to improve shared tooling.
6. New hires take days to ship their first service even when the business task is simple.

These symptoms are **hypotheses**, not proof that an IDP must be built. Processes must be observed to locate waits and pinpoint causes: missing permissions, stale docs, approval flows, infrastructure limits, or technical misconfigurations.

### Find a specific journey rather than a vague "DevOps problem"

| Vague description | Verifiable description |
| --- | --- |
| "Developer productivity is low." | "Creating an HTTP service and deploying to staging takes 7 manual steps across 4 systems." |
| "Provisioning is too slow." | "Standard-plan staging PostgreSQL requests wait for triage and approval despite being within quota." |
| "Standards are missing." | "New services lack consistent health checks and recorded owners." |
| "We need a developer portal." | "During incidents, on-call responders lose significant time hunting for owners, runbooks, and running versions." |

Narrow scope lets the platform team define **start points, completion criteria, and metrics**. For example: from a developer submitting a valid request until the staging API has a healthy endpoint, dashboard, and owner.

## 3. Knowing who the internal customers are and where they need autonomy

An IDP is a product serving internal users. Without concrete users, implementation teams easily optimize for their own technology preferences.

### User segments

| User group | Primary needs | How to research |
| --- | --- | --- |
| **Newly onboarded developers** | Initialize, test, deploy, and find docs without asking dozens of people. | Observe onboarding and time to first deployment. |
| **Developers on established product teams** | Ship frequently, adjust configs, view status, troubleshoot failures. | Analyze real workflows, CI/CD logs, and interviews. |
| **Tech leads / service owners** | Visibility into owners, dependencies, standards, permissions, and resource costs. | Inspect service management flows and operational reviews. |
| **Platform / infrastructure engineers** | Cut repetitive tickets, standardize provisioning, gain error visibility. | Categorize support requests and manual handling time. |
| **SRE / security** | Safeguard reliability, permissions, and policies as change pace grows. | Review incidents, policy exceptions, alerts, and audit evidence. |

Ensure **at least one pilot team commits to participating**: describing problems, using real features, reporting bugs, and accepting some changes in workflow. "Potential users" cannot substitute for committed pilot users.

### Don't just ask "Which features do you want?"

Users may immediately ask for a portal or a button. Probe deeper:

- How did the last time you performed this task actually unfold?
- Which steps required another person? How long did you wait, and why?
- What information had to be re-entered or hunted across multiple places?
- When something failed, who and which system helped you find the cause?
- Which fix would save the most noticeable time?

Observing a single real task usually yields better data than a wish list of features.

## 4. Sponsorship and decision authority, not just a volunteer group

A shared platform typically connects multiple systems and teams: Git, CI/CD, cloud, IAM, networking, observability, security, and finance. Without a **sponsor** and decision-making mechanism, every integration can stall because nobody has authority to change standards.

Minimum organizational conditions:

- **Clear sponsor:** can prioritize capacity and unblock cross-team dependencies; need not be an executive in every company.
- **Product owner:** decides target users, pilot scope, and feature priority—not merely accepting a technical backlog.
- **Technical/operational owner:** holds sufficient authority to build, deploy, monitor, and fix released capabilities.
- **Policy alignment mechanism:** who defines permissions, quotas, data security, runtime standards, and exceptions?
- **Consumer agreements:** who joins the pilot, provides feedback, and owns applications after resources are provisioned?

### Distinguishing sponsor, product owner, and platform engineer

| Role | Primary decisions | What not to assume |
| --- | --- | --- |
| **Sponsor** | Investment level, relative priority, resolving cross-department dependencies. | Directly designing every API or handling tickets. |
| **Platform product owner** | Which journeys come first, success criteria, support direction, adoption. | Someone merely scheduling meetings without understanding users. |
| **Platform technical owner** | Capability architecture, interfaces, versioning, technical reliability. | Unilaterally deciding business rules or security policies. |
| **Security / compliance authority** | Mandatory constraints, exceptions, control evidence. | Manually approving every routine, compliant task. |
| **Application service owner** | Service needs and behavior, data, releases, application SLOs. | Offloading all production accountability onto the platform team. |

In small organizations, one person may wear multiple hats. What matters is that **decisions and accountabilities are clearly distinguished**, not creating a new department.

## 5. Minimum accountability model and support contract

An IDP reduces manual intervention, yet developers cannot be abandoned when backends break. Before allowing users to self-create resources, clarify **who owns the resource, who owns the capability, who handles failures, and who may decommission**.

Reference split:

| Task | Application team | Platform team | Security / SRE / Infra |
| --- | --- | --- | --- |
| Select workload type, resources, and environment | Decides per application needs. | Publishes supported options. | Advises on limits and risks. |
| Design resource-provisioning APIs | States needs and tests. | **Owns contract, workflow, operations.** | Defines policies and infra capabilities. |
| Database schema and business data | **Owns contents and correctness.** | Supplies provisioning and migration tooling if supported. | Supports backups and security per agreement. |
| Authorize resource provisioning | Accurately declares owner and purpose. | Enforces permissions in API/backend. | Defines controls and grants authoritative identities. |
| Provisioning workflow failures | Provides request ID and symptoms. | **Investigates, recovers, or guides retries.** | Joins if caused by owned cloud/runtimes. |
| Production business-logic bugs | **Investigates and fixes.** | Assists if shared-layer signs appear. | Collaborates per on-call model. |
| Decommission resources | Confirms dependencies and data rules. | Executes safe deletion per policy. | Cross-checks permissions, backups, retention. |

Every capability needs a **technical owner, support channel, realistic operating hours or response expectation, and incident handling path**. 24/7 on-call is not mandatory immediately if a pilot serves staging during business hours, provided users know those limits.

## 6. A team capable of sustaining the product over time

Writing a provisioning script can be finite work; **operating a platform capability** is a long-term commitment. Cloud provider upgrades, policy updates, template testing, workflow recovery, and integration fixes do not stop after launch.

The organization must answer:

1. Who has dedicated time and priority authority to build, maintain, process feedback, and handle pilot incidents?
2. Which existing operational tasks must be reduced or handed off to free capacity for the product?
3. Who understands Git/CI/CD, IAM, IaC, runtimes, and telemetry well enough to cover the chosen journey?
4. Who can design **usable interfaces and stable contracts**, rather than just working infrastructure?
5. When initial builders rotate teams, will documentation, tests, and operational permissions suffice for successors?

**A large platform team is not required.** A small team with clear ownership and sensible scope usually outperforms a large team stuck processing tickets. However, relying on a single person to maintain critical provisioning without knowledge backup or support procedures is a risk worth flagging.

### Platform Engineering is a product discipline, not just infrastructure work

Useful skills can include:

- **Product discovery:** interviews, journey observation, impact prioritization, documentation.
- **Software engineering:** API contracts, versioning, error handling, testing, workflow design.
- **Cloud/IaC/CI-CD:** resource provisioning, deployments, permissions, source-system integrations.
- **Security/reliability:** right-sized threat modeling, auditing, incidents, observability, retries.
- **Developer experience:** CLI/UI, error messages, practical guides, feedback loops.

One person need not master everything, but the **delivery group must have access to these skills** through collaboration and committed support.

## 7. Shared technical standards stable enough for the first journey

Self-service thrives when requests divide into **common patterns, valid parameters, and exceptions**. If every service requires wholly different creation, permissions, pipelines, and runtimes, a single golden path becomes bloated and hard to use.

Items to clarify for **a first workload type**:

| Standard | Minimum questions |
| --- | --- |
| **Service identity** | How are services named and identified? Where is the owning team stored? |
| **Source control** | Where are repositories created, who manages permissions, how is branch protection applied? |
| **Build & artifacts** | How are builds/tests run, how are outputs stored and traced by version/digest? |
| **Runtime** | Which workload types are supported, how are deployments, health checks, and quotas handled? |
| **Identity & secrets** | How do workloads get identities, least privilege, and secret references? |
| **Resource plans** | Which databases/queues/buckets are allowed, in what sizes and limits? |
| **Observability** | What default logging, metrics, traces, dashboards, and alerts are included? |
| **Support & lifecycle** | On creation failure or service retirement, what are the resolution and teardown paths? |

Not every team needs to standardize on one programming language or framework. You can start with **one narrow golden path**, such as an HTTP API on a widely used runtime, while providing sensible exception paths.

### Standardization vs. forced uniformity

A platform can offer distinct templates for HTTP, worker, and batch workloads while sharing IAM, CI building blocks, telemetry, and deployment contracts. Standardize **repetitive decisions users prefer not to solve repeatedly**, while preserving autonomy over business logic, domain data, and specialized workload needs.

If teams must work around policies using custom configurations to get valid work done, the golden path lacks needed capabilities or its design scope is mismatched.

## 8. Technical foundation sufficient for safe provisioning and deployment

There is no mandatory toolset for every IDP. Yet self-service journeys must have a **reliable execution path** connected to existing source systems.

| Foundation capability | Possible implementations | What must be verified |
| --- | --- | --- |
| **Code and config storage** | Git hosting, repository templates, GitOps if appropriate. | Create/edit permissions, audit, versioning, name-collision prevention. |
| **Build/test/release** | CI/CD or equivalent build service. | Traceable artifacts, clear errors, test results, proper rollback paths. |
| **Provisioning** | Terraform/OpenTofu, Pulumi, cloud APIs, operators, or managed services. | Repeatable create/update/delete, status tracking, drift control. |
| **Identity and permissions** | Identity provider, IAM, workload identity, policy engine. | Least privilege, team/environment scoping, auditing. |
| **Secrets** | Secrets manager, external secrets, or managed equivalents. | No secret leakage; rotation and proper access permissions. |
| **Runtime** | PaaS, Kubernetes, VMs, serverless, or other systems. | Deployability, health/status, resource limits, logs. |
| **Observability** | Logs/metrics/traces, alerting, runbooks. | Tracing failures in both platform workflows and consuming services. |
| **API/workflow** | Simple API, job queue, CI pipeline, workflow engine, or reconciliation controller. | Request IDs, status, idempotency, error handling, recoverability. |

**Kubernetes, service meshes, microservices, or a custom portal are not mandatory.** If a company runs on PaaS and GitHub Actions, a self-service API with templates and policies can still support a pilot.

### Technical blockers that can halt a pilot

- No way to grant execution identities narrower permissions than cloud-wide administrator.
- Resources do not expose status, leaving no way to verify whether creation succeeded.
- No secure secrets manager exists, yet provisioning must generate credentials.
- No clear source of truth holds owner details and allowed environments.
- Inability to distinguish "request accepted" from "resource ready."

When blockers arise, **narrow pilot scope or build the necessary safety baseline first**—never "solve" them by hardcoding passwords or granting overly broad cloud privileges.

## 9. Minimum identity, ownership, and metadata

A complete service catalog is not an entry prerequisite, yet a workflow should never create resources without knowing **who requested them**, **who owns them**, and **which environment they belong to**.

At minimum, define:

- **Actor:** user or service account initiating the request.
- **Owner team:** team with long-term accountability for the service or resource.
- **Service identity:** stable logical identifier linking repository, deployments, and dependencies.
- **Environment:** staging, production, or another policy-governed logical context.
- **Resource identity:** provider/IaC ID linked to owner, environment, and plan.
- **Workflow run ID:** connecting inputs, policy decisions, statuses, approvers, and outcomes.

### Data sources must be clear

| Attribute | Possible source | Quality question |
| --- | --- | --- |
| Team membership and identity | Identity provider or group management system. | Is the data current and actively maintained? |
| Service owner | Metadata file in repository, catalog, or internal registry. | When teams reorganize, who edits and approves changes? |
| Repository / artifact | Git and build registry. | Are revisions and traceability identifiers preserved? |
| Existing resources | Cloud APIs, IaC state, or resource inventory. | Can resources created outside the IDP be detected? |
| Deployment and health | CI/CD, runtime, monitoring. | Does observed data carry timestamps and detect staleness? |

The **catalog** can aggregate these links to assist discovery without necessarily acting as the source of truth for every attribute. Readiness means designating authoritative sources for critical fields and how stale metadata is caught—not manually entering every legacy service before starting.

## 10. Clear guardrails before enabling self-service

Self-service can remove repetitive manual approvals **when controls translate into explicit, automatically enforced rules**. Self-service never means anyone can spin up any resource freely.

Foundational questions:

1. **Who can create what?** Role/team, environment, resource type, and project scope.
2. **Maximum scale?** Quotas, sizes, budgets, regions, and resource TTLs.
3. **What data is processed?** Data classification, encryption, backups, retention, and cross-environment transfer rules.
4. **Who can modify/delete?** Production restrictions, revocation rights, impact on shared resources.
5. **Where do exceptions go?** Approver, duration, required context, and audit trail.
6. **Which enforcement points hold authority?** API, IAM, policy as code, CI/CD, cloud, or runtime admission.

### Risk-based tiering

| Request | Self-servable when compliant | Exception considerations |
| --- | --- | --- |
| Small staging database | Valid team, available quota, plan-compliant network/backups. | Exceeds quota or sensitive data. |
| Create test HTTP service | Valid template, owner, repository permissions, and image policies. | Workload requires elevated privileges. |
| Create preview environment | TTL, cost cap, isolation, no unauthorized sensitive data. | Special networking or production data. |
| Critical production database | Policy-compliant steps may self-serve. | Risk-based approval, retention/backup checks, destructive changes. |
| Delete resource | Verify ownership, consumers, backups, retention. | Irreversible data loss or shared resources. |

A policy matrix can split into an **auto-approved standard path** and a **human-decided exception path**. Neither force every production request through manual sign-off nor waive controls simply because an operation looks simple.

### Hiding a portal button is never enough

If the UI disables production options while the backend service account still holds unrestricted rights to create production databases, the guardrail is ineffective. Critical limits must be enforced at the **API and authoritative execution layers**, produce audit logs, and apply consistently across alternative access paths.

## 11. Sustainable funding model and operational capacity

IDP costs go well beyond servers, licenses, or initial coding time. Account for:

- **Development:** discovery, API design, templates, workflows, integrations, testing.
- **Operations:** monitoring, incident response, backups, dependency updates, CI/IaC upkeep.
- **Security & compliance:** reviews, exception handling, permission management, audit evidence.
- **Support & onboarding:** documentation, office hours, assisting new users, migration guides.
- **Evolution:** runtime upgrades, templates, backend APIs, deprecations, capability expansion.
- **Infrastructure consumption:** on-demand resources, ephemeral environments, logs, data retention.

### Someone must answer "who pays?"

| Question | Minimum decision |
| --- | --- |
| How is the platform team funded? | Is there ongoing post-pilot capacity, or only a short-term project budget? |
| Who bears resource consumption costs? | Defined team/service owner, cost center, or shared budget? |
| How are cost overruns handled? | Quotas, alerts, exception process, and resolution path. |
| Are unused environments cleaned up? | TTLs, owners, data retention rules, and reclamation workflows. |
| Should large parts be custom-built? | Weigh build, integration, maintenance, and lock-in costs against existing tools. |

**Never build an IDP on launch-only funding without ongoing operational capacity.** A workflow that worked great at launch turns into a new bottleneck once cloud APIs evolve and nobody maintains it.

### Value thinking, not paper ROI alone

A rough estimate might look at:

\[
\text{Handling time saved}
\approx \text{eligible requests}
\times \text{manual hours reduced per request}
\]

However, **wait hours do not automatically equal freed headcount hours**. If a developer waits six hours while working on another task, multiplying six hours by an hourly rate to claim hard cost savings is misleading. Gains may show up in lead time, predictability, fewer interruptions, reliability, and time-to-market. Track these benefits separately.

## 12. Baseline and a way to measure developer experience

Because the platform is a product for developers, define **what counts as improvement** beforehand. Complex analytics are unnecessary prior to a pilot; request logs, interviews, and CI logs often suffice early on.

| Dimension | Suggested metrics | Must agree on |
| --- | --- | --- |
| **Journey speed** | Time to first successful deployment; provisioning lead time. | Start trigger, completion criteria, calendar vs. business hours. |
| **Coordination** | Queue time, handoffs, clarification rounds. | Count only meaningful person/team transfers. |
| **Self-service** | Share of standard requests finished without manual steps outside the defined flow. | Denominator properly includes successes, failures, and abandonments. |
| **Reliability** | Workflow success/failure/stuck rates; API availability. | Separate proper policy rejections from system errors. |
| **Output quality** | Owner coverage, policy compliance, deployment health, orphaned resources. | Never trade safety for speed. |
| **Subjective experience** | Ease-of-use surveys, support requests, observing new users. | Segment by user type and workload. |
| **Adoption** | Number of teams and share of target tasks using the supported path. | High adoption alone does not prove effectiveness or satisfaction. |

### Define "done" before measuring

For "create a new HTTP service," clarify:

- **Start:** when the developer opens docs or submits a valid request?
- **End:** repository created, green pipeline, or staging API genuinely healthy with logging?
- **Segments:** greenfield vs. existing services; staging vs. production; standard workloads vs. exceptions.

If definitions shift across measurements, before/after comparisons lose credibility.

**Never rely on portal logins as the sole metric.** A user might never open the portal yet use the self-service API heavily. Conversely, heavy portal traffic may reflect hard-to-find docs or frequently failing workflows.

## 13. Feedback and product-iteration mechanisms

Equally critical as source code is **the ability to learn from users**. IDPs often fail when platform teams build a long roadmap of capabilities and ask developers for input only after everything ships.

A simple feedback loop:

~~~mermaid
flowchart LR
    OBS["Observe developer journeys"]
    HYP["Formulate friction-reduction hypothesis"]
    PILOT["Design small capability"]
    USE["Pilot team uses in real work"]
    MEASURE["Measure task completion, lead time, errors, DX"]
    FIX["Improve or adjust scope"]
    OBS --> HYP --> PILOT --> USE --> MEASURE --> FIX --> OBS
~~~

To keep this loop running:

1. A staffed intake channel for requests and bugs, not an ignored backlog.
2. Authority within the platform team to prioritize fixing friction rather than blindly executing a fixed roadmap.
3. A pilot cohort willing to test and report honest outcomes.
4. Feedback triage: bugs, missing docs, ill-fitting workflows, valid exceptions, new capabilities.
5. Regular communication of changes, versions, and upgrade guidance for services on older templates.

Do not optimize the product by stuffing every exception into one shared API. When out-of-golden-path requests appear, evaluate whether they represent **a broad cohort worth standardizing** or call for an extension point or separate support path.

## 14. From organizational readiness to minimal self-service architecture

Once goals, users, owners, policies, and operational capacity are clear, choose how to implement. A minimal pilot architecture might look like:

~~~mermaid
flowchart TB
    DEV["Pilot developer team"]
    ACCESS["CLI / Portal form / Git declarative"]
    API["Self-service capability contract"]
    ID["Identity + authorization + quota"]
    WF["Workflow / job execution + status"]
    GIT["Git + template + CI-CD"]
    IAC["IaC / Cloud / managed service"]
    OBS["Logs, metrics, audit, status"]
    CAT["Catalog / resource owner metadata"]
    SUPPORT["Platform owner + support runbook"]

    DEV --> ACCESS --> API
    API <--> ID
    API --> WF
    WF --> GIT
    WF --> IAC
    WF --> OBS
    WF --> CAT
    SUPPORT -. "operates, investigates, updates" .-> WF
    SUPPORT -. "guides" .-> DEV
~~~

This is a **responsibility diagram**; several blocks can live inside the same service or pipeline. Notably, **a portal is not mandatory**. A well-contracted API or CI workflow can run a self-service pilot once controls and status visibility are in place.

### Example contract for the first journey

Suppose the pilot targets creating an HTTP service and provisioning staging PostgreSQL. The declaration below is **illustrative only**, not a standard format of any IDP product:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: ServiceRequest
metadata:
  name: orders-api
spec:
  owner: team-checkout
  environment: staging
  template:
    name: http-service
    version: "1"
  resources:
    database:
      engine: postgresql
      plan: small
  observability: standard
~~~

The backend must know:

- **Who submitted** the request, and whether that actor is permitted to create services and databases in staging?
- **Owning team** exists and links to the service/resource?
- **Template/plan** is still supported and valid for the environment?
- **Quotas, networking, IAM, secrets, backups** satisfy agreed policies?
- **Sequence and status**: repo created, database provisioning, deployed, deployment healthy?
- **On failure**: which partial resources were created, is retry safe, who supports?
- **Outputs**: how are repository, resource ID, dashboard, endpoint, and catalog location returned?

### Status must mirror reality

An asynchronous API might respond:

~~~json
{
  "requestId": "req-pilot-021",
  "status": "accepted",
  "statusUrl": "https://platform.example.org/requests/req-pilot-021"
}
~~~

**`accepted` is not `ready`.** The platform must track progress until the service or resource passes completion checks. Example URLs use `example.org` and do not represent a live system.

## 15. Readiness scorecard: self-assessment prior to piloting

A scorecard enables practical discussion and prevents overlooking non-technical constraints. It is a **suggested self-assessment tool**, not a certification standard or universal adoption threshold.

Score each criterion:

- **0 — Unclear:** no owner, decision, or evidence yet.
- **1 — Emerging:** direction exists, yet needs clarification or validation during the pilot.
- **2 — Ready to pilot:** explicit decision, evidence, and accountable owner within pilot scope.

| Criterion group | Signs of scoring 2 for a pilot |
| --- | --- |
| **User problem** | One concrete, observed friction journey with an initial baseline. |
| **Pilot users** | A team committed to using the workflow and giving feedback. |
| **Sponsorship/product ownership** | Designated scope/priority approver and product/capability owner. |
| **Execution capacity** | People able to build, maintain, and support the flow within committed scope. |
| **Shared standards** | One standardized workload/resource plan and completion criteria. |
| **Identity/guardrails** | Working authentication, authorization, quotas/policies, audits, and exceptions. |
| **Data sources/ownership** | Defined service, team, environment, resource IDs, and minimal sources of truth. |
| **Technical path** | Reliable CI/IaC/cloud/runtime and status tracking sufficient for the pilot. |
| **Reliability/support** | Error handling, proper retry/idempotency, runbooks, and support owner. |
| **Measurement/feedback** | Defined success criteria, telemetry/logging, and feedback channel. |
| **Budget/lifecycle** | Ongoing maintenance time/budget, resource limits, and reclamation plan. |

The maximum score is **22 points**. Scores help highlight gaps and prioritize actions, yet **decisions must never rely on the total alone**. An organization scoring 19 while **lacking access controls on a production provisioning API** is unsafe; an organization scoring 14 with clear owners, guardrails, and a narrow staging scope can pilot successfully.

### Non-negotiable conditions

Before **launching a pilot that mutates real resources**, ensure at minimum:

1. **An identified user need and a committed pilot team.**
2. **Designated owners for product and technical decisions.**
3. **Published resource/environment scope and success criteria.**
4. **Sufficient identity, permissions, and guardrails for that scope.**
5. **Status tracking, error handling, and support contacts.**
6. **Appropriate resource, cost, security limits, and reclamation plans.**

If these are missing, run **prototypes in sandboxed simulations without real mutation rights**, rather than opening multi-team self-service on sensitive resources and adding controls later.

## 16. Picking an MVP: one complete journey beats many half-built features

An IDP **MVP (minimum viable product)** is not a portal packed with buttons lacking backends. A strong MVP is **one small journey developers can genuinely finish**, complete with guardrails, status, and support.

### Three common candidates

| MVP journey | Fits best when | Minimum outputs | Risks to verify |
| --- | --- | --- | --- |
| **Create HTTP service** | Org creates many services; pipelines and metadata are scattered. | Repo, template, pipeline, owner, staging deploy, observability links. | Overly broad templates, missing CI permissions, no upgrade path. |
| **Provision staging PostgreSQL** | Database tickets repeat; plans are fairly uniform. | Ready database, owner, secret reference, quota, backups, audit, deletion path. | Over-privileged provisioning, sensitive data, orphaned resources. |
| **Find service owner / runtime info** | Incidents stall hunting for owners, repos, and dashboards. | Minimal catalog with owner, environment, repo, dashboard, sync source. | Stale metadata or missing sync sources. |

With tight resources, pick **one** frequent, high-value journey rather than building everything in parallel. Selection criteria include user impact, standardizability, risk, dependencies, and maintenance cost.

### Define outcomes before writing UI

For example, "Create HTTP service" is complete only when:

1. Repository and service metadata exist with an assigned owner.
2. CI runs and reports clear errors/outputs.
3. Service deploys to staging and passes defined health criteria.
4. Baseline logging and dashboards are accessible within permissions.
5. Request and outputs are linked by request ID with no obvious orphaned resources.

If scope is too large, narrow the target to "create repository from template," **name the outcome honestly**, and do not market it as creating a production-ready service.

## 17. Gate-based pilot roadmap

Rather than promising a complete IDP by a fixed date, use **outcome gates (exit criteria)**. Activities may overlap in parallel depending on the organization.

~~~mermaid
flowchart LR
    A["Discover: problem and baseline"]
    B["Design: owner, contract, guardrails"]
    C["Build pilot: capability + backend workflow"]
    D["Pilot: real team uses and logs errors"]
    E["Evaluate: outcomes, compliance, support cost"]
    F{"Enough evidence to scale?"}
    G["Standardize + controlled expansion"]
    H["Adjust scope or pause investment"]
    A --> B --> C --> D --> E --> F
    F -->|"Yes"| G
    F -->|"Not yet"| H
    H -. "re-learn needs" .-> A
~~~

### Gate A — Is the problem understood?

There is a concrete journey, real users, mapped handoffs, baseline measurement, and an improvement hypothesis—for example, "cut wait time for policy-compliant staging PostgreSQL requests while preserving audit trails."

### Gate B — Can it be done safely?

Defined owners, identities, provisioning permissions, quotas, networking, backups, policies, scope bounds, and exception approvers. Until this holds, do not open to production or sensitive resources.

### Gate C — Can the capability recover from failures?

Test scenarios: invalid input, policy rejection, cloud timeout, duplicate submissions, partial resource creation before failure, cancellation, and decommissioning. Users must see status and next actions.

### Gate D — Do real users complete the task?

The pilot team runs operations **without the platform team hand-holding every step**. Observe onboarding, support pings, and self-resolution of common errors.

### Gate E — Is it worth scaling?

Compare baseline against pilot data: lead time, self-service completion, failure rate, guardrail compliance, feedback, and support cost. Expand only with solid evidence; otherwise refine contracts or pick a better problem.

## 18. Situational example: an organization with six backend teams

A hypothetical company has **six backend teams**, stable Git hosting and CI/CD, apps running on Kubernetes, and database provisioning handled via IaC tickets by two infrastructure engineers. Each staging request asks for database name, owning team, plan, and environment; fields are often queried back and forth.

### Current-state assessment

| Criterion | Hypothetical state | Action |
| --- | --- | --- |
| Concrete problem | Staging PostgreSQL tickets repeat; noticeable wait times. | Measure lead time and wait causes on a sample of comparable requests. |
| Pilot users | `team-checkout` ready to try a new API. | Pick one use case and one team champion. |
| Product/capability owner | Platform engineers exist, yet no priority decision-maker. | Designate product owner and capability operator. |
| Standards | Two common database plans exist. | Select one plan with clear quotas, backups, and policies as initial scope. |
| IAM/guardrails | IaC scripts hold broad rights without environment isolation. | Narrow execution rights; implement auth and quotas before opening API. |
| Metadata | Tickets name a team, yet no automated resource-owner link exists. | Define `teamId`/`resourceId` and metadata storage rules. |
| Status | IaC logs exist, invisible to developers during runs. | Add request ID, per-step status, and error messages. |
| Operations | Both specialists handle issues ad hoc in chat. | Write runbooks, support contract, and retry guidance. |

**Sensible conclusion:** the company can pilot **standard-plan staging PostgreSQL**, provided it fixes **broad permissions, ownership, and status visibility** before granting self-service over real infrastructure. It does not yet need a marketplace, full portal, or multi-cloud support.

### Proposed journey

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant IAM as Identity / Policy
    participant WF as Workflow
    participant Cloud as IaC / Database provider
    participant Meta as Resource inventory / Catalog

    Dev->>API: Request small staging PostgreSQL
    API->>IAM: Authenticate user, team, quota, and policy
    alt Rejected
      IAM-->>API: Reason and remediation
      API-->>Dev: Error / exception path
    else Valid
      IAM-->>API: Allow
      API->>WF: Start request ID
      API-->>Dev: Accepted + status link
      WF->>Cloud: Provision resource and permissions
      Cloud-->>WF: Provider ID + status
      WF->>Meta: Record owner, plan, environment
      WF-->>API: Ready or failed
      Dev->>API: Inspect result
      API-->>Dev: Status, resource ID, secret reference
    end
~~~

In this example, developers never receive plaintext database passwords in API history. Workflows handle retries and idempotency so timeouts never spawn duplicate databases. Demo figures do not represent an active production system.

## 19. When should you hold off on building a large-scale IDP?

Not every organization needs a large custom platform. Cases favoring lighter approaches:

1. **Few services, few teams, near-uniform needs:** a repository template, standard CI/CD, and clear docs deliver high value at low cost.
2. **The core issue is missing ownership or process:** a new portal will not fix teams failing to maintain metadata or approve access.
3. **Infrastructure already offers strong provider self-service:** supplement with guidance, policies, and a thin catalog rather than rebuilding everything.
4. **Nobody is committed to operating the product:** an unowned system turns from helper into a shared single point of failure.
5. **Requirements are unclear and no pilot team exists:** overly likely to optimize for tech rather than outcomes.
6. **Safe scoping of permissions/provisioning is not yet feasible:** fix IAM, policies, and minimal inventory before expanding self-service.

To avoid "building at all costs," compare at least three options: **improving current processes**, **leveraging existing self-service tools/services**, and **building custom IDP capabilities**. Long-term cost, control, complexity, and user value matter more than the most impressive architecture diagram.

## 20. Typical pitfalls before starting

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Picking a portal before picking a problem. | UI exists while work still flows through tickets. | Start with one journey delivering measurable outcomes. |
| Building the entire platform in one big bang. | Too many integrations; hard to prove value. | Pilot one capability and scale on evidence. |
| Claiming "having an API equals self-service." | API lacks permissions, status, and support; developers still ping experts. | Design contracts, guardrails, idempotency, and lifecycles. |
| Lacking a product manager/owner. | Backlog reflects tech hobbies or the loudest team's requests. | Assign an owner prioritizing by feedback and outcomes. |
| Platform team just takes tickets. | Bottleneck moves from infra team to platform team. | Automate compliant requests and run clear exception paths. |
| Missing resource ownership. | Unclear who pays or holds deletion rights. | Require owner, team, environment, and audit from creation. |
| Copying templates without versioning. | Outdated configs and security bugs spread and resist upgrades. | Testing, versioning, deprecation, and migration plans. |
| Enforcing business rules inside core platform. | App teams block on platform for domain changes. | Keep business logic in apps/domains; platform supplies primitives. |
| Checking policies only in the portal. | APIs/cloud can be called out of bounds. | Enforce permissions at backend/IAM/CI/IaC layers. |
| Missing runbooks and workflow status. | On failure, developers ping chat and retry blindly. | Expose per-step status, actionable errors, and support owner. |
| Measuring only usage counts or ticket counts. | Blind to errors, waits, and UX impact. | Track completion, lead time, reliability, compliance, and feedback. |
| Neglecting post-pilot maintenance capacity. | Capabilities break as underlying infra tools evolve. | Reserve capacity for operations, upgrades, and support. |

## 21. Launch readiness checklist for an investment decision

Before approving a pilot, the responsible team can check:

### Needs and product

- [ ] A concrete developer journey observed with real data and users.
- [ ] A pilot team and defined **usable** outcome.
- [ ] Designated product-direction owner and technical owner.
- [ ] Improvement hypothesis and before/after measurement plan.

### Permissions, engineering, and operations

- [ ] Defined actor identity, owning team, environment, and resource IDs.
- [ ] Least-privilege execution permissions, quotas, guardrails, audit, and exception path.
- [ ] Reliable backend able to create, check status, and decommission resources.
- [ ] Retry, idempotency, and partial-failure strategies.
- [ ] Documentation, runbooks, support channel, and capability operator.

### Resources and outcomes

- [ ] Ongoing maintenance budget and capacity, not just initial build cost.
- [ ] Cost caps, plans, or TTLs where resources need cleanup.
- [ ] Feedback intake, bug-fix, and version-management processes.
- [ ] Criteria to expand or halt the pilot based on outcomes, reliability, and compliance.

**If an item is missing, you do not automatically have to cancel the initiative.** Treat it as prep work, shrink scope, or run the pilot in a non-mutating sandbox until safety prerequisites are met.

## 22. Case study exercise

A company has four backend teams, two infrastructure engineers, and one part-time security specialist. Developers often wait for staging namespaces and databases; each team uses slightly different pipelines. Leadership wants to build a developer portal immediately, believing it will "finish the IDP in one quarter." There is no platform product owner, provisioning runs on an overly broad shared cloud account, and no lead-time metrics exist.

Construct a responsible investment decision:

1. **Diagnosis:** which journey should be observed first, and how do you separate ticket waiting from actual cloud provisioning duration?
2. **Readiness:** score Section 15's scorecard and highlight criteria that **cannot be skipped** before enabling real self-service.
3. **Organization:** who serves as sponsor, platform product owner, technical owner, guardrail authority, and pilot user? If one person holds multiple roles, how do you avoid conflicts?
4. **MVP:** choose between "create HTTP service" and "provision staging PostgreSQL"; justify via frequency, risk, standardizability, and measurability.
5. **Contract:** define inputs, outputs, identity, quotas, statuses, errors, retries, and lifecycle for the chosen capability.
6. **Portal or API first:** decide the right entry point for the pilot and explain why that choice does not lock in the entire IDP architecture.
7. **Operations:** describe what happens when the cloud creates the database yet the API times out; who investigates and how are duplicates prevented?
8. **Measurement:** select three flow/DX metrics, two reliability metrics, and two security/ownership metrics; define "done."
9. **Expansion gate:** state what evidence justifies continued investment vs. simply improving templates/processes instead of building a large platform.

**A strong proposal** need not pack in lots of technologies. It must clarify **users and problem**, **owners and decision authority**, **capability contract**, **safe execution path**, **support accountability**, **long-term cost**, and **how value is verified**.

## 23. Key takeaways

- **The first prerequisite for building an IDP is an observable, worthwhile developer problem**, not having picked Kubernetes, a portal, or a workflow engine.
- **An IDP is an internal product**: it requires pilot customers, a sponsor, product owner, technical owner, funding, and feedback loops to evolve continuously.
- **Start small** with one golden path or capability; an org-wide catalog and every integration are not needed on day one.
- **Never skip safety conditions**: permissions, policies, quotas, ownership, secrets, audit, execution status, and decommissioning must match pilot scope.
- **Self-service contracts** must cover inputs, usable outputs, errors, retries, idempotency, lifecycles, and support owners—not just UI buttons.
- **Keep boundaries clear**: the platform supplies shared technical mechanisms; applications retain business logic and service accountability per agreement.
- **Operations and measurement are prerequisites for investment**, spanning lead time, task completion, DX, reliability, policy compliance, cost, and maintenance.
- **A scorecard is a discussion tool**, not a rigid threshold; if a critical guardrail is missing, fix it or narrow scope before granting live self-service rights.

**Self-review question:** If an organization already has CI/CD and Kubernetes yet lacks an IDP owner, hasn't unified database provisioning permissions, and has never measured developer wait time, **which three prep tasks would you prioritize**, how would you scope the MVP, and what conditions would you set before enabling safe self-service for the first team?
