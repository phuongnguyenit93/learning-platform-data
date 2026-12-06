# What Is a Golden Path and What Components Does It Include?

## Learning Objectives

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an Internal Developer Platform (IDP) is designed as **an internal product for developers**: enabling development teams to create services, provision resources, deploy, and operate through proven organizational practices. This lesson focuses on the **golden path** — the experience layer connecting the service catalog, templates, self-service APIs, guardrails, application runtime, and developer experience measurement into one consistent workflow.

After this lesson, you will be able to:

- Explain what a golden path is, when it should be built, and why it is valuable for an IDP.
- Identify the components needed for a golden path to work end-to-end.
- Describe the developer journey of creating, deploying, and operating a service through a practical example.
- Distinguish responsibilities belonging to the platform team from remaining responsibilities of the development team.
- Propose ways to implement, measure, and improve a golden path without turning it into a rigid process.

## 1. What Is a Golden Path?

A **golden path** is **an organizationally recommended and fully supported way** to complete a common engineering need, such as:

- Creating a new REST API and deploying it to a staging/dev environment.
- Deploying a queue-processing worker with monitoring and alerting.
- Creating a web application with standard environments, pipelines, and security configurations.
- Requesting a managed database with permissions and backups configured according to policy.

A good golden path brings together **sensible defaults, automated tooling, concise documentation, safety guardrails, and operational support** into a repeatable flow. Developers focus on business logic, while the platform handles repetitive and complex infrastructure steps.

You can think of a golden path as a well-maintained road: a clear starting point, clear signposts, support when incidents occur, and a path leading to a usable result. However, **a golden path is the preferred choice, not a mandate that every project must follow the exact same route**. When requirements genuinely differ, the organization needs an exception process with an owner, justification, and appropriate controls.

### What Problems Does a Golden Path Solve?

Before an IDP, creating a service often required developers to stitch together many tasks manually: choosing a repository structure, requesting cloud permissions, writing IaC, assembling CI/CD, configuring secrets, deploying workloads, registering DNS, adding logging, and figuring out on-call operations. Teams easily drifted toward inconsistent standards, spent time asking around, and repeated configuration mistakes.

A golden path improves three areas:

1. **Speed and focus:** reduces decisions unrelated to business value; resources and pipelines are created via self-service.
2. **Consistency and control:** good configurations serve as defaults; security and quality checks are placed at appropriate points in the workflow.
3. **Long-term operability:** generated services come with ownership, metadata, monitoring, upgrade processes, and incident support.

A template that generates code in a few seconds is **not enough** to be called a golden path if the resulting service cannot be deployed, lacks appropriate access permissions, or has no clear way to be operated.

### How Do Golden Paths, Templates, and an IDP Differ?

| Concept | Role | Example |
|---|---|---|
| **Internal Developer Platform (IDP)** | An internal product providing self-service capabilities and experiences for development teams | Portal, platform APIs, provisioning mechanisms, catalog, and operations |
| **Golden path** | The recommended journey to solve a need from start to a usable outcome | Create API → test → provision resources → deploy → observe |
| **Software template/scaffolder** | An automated starting point that generates source code or configuration from a pattern | Sample repository with folder structure, Dockerfile, pipeline |
| **Service catalog** | The place to discover and understand services, owners, dependencies, and operational links | Information page for `orders-api` and its owning team |
| **Guardrail** | Limits and checks that reduce risk during self-service | Quotas, least-privilege rules, image and secret checks |
| **Platform API** | A programmatic interface to execute platform capabilities under clear contracts | Requesting an environment, database, or deployment |

A template is **one component** of a golden path; a golden path is **an end-to-end experience** running across multiple IDP capabilities.

## 2. What Components Make Up a Complete Golden Path?

Every organization has a different architecture and maturity level. The list below represents **capabilities that need to be designed or clearly connected**; you do not necessarily have to buy or build a separate tool for every item.

| Component | Question to Answer | Outcome Developers Receive |
|---|---|---|
| **1. Entry point and documentation** | Where to start, which service type to choose, what to prepare? | Clear guidance, examples, applicability conditions, how to request support |
| **2. Service catalog and ownership** | Which team owns the service, who operates it, what does it depend on? | Service record, repository link, dashboards, runbooks, and owner |
| **3. Template and bootstrap** | How to generate initial code and configuration to standard? | Repository, project structure, sample tests, pipeline, manifests |
| **4. Self-service portal/API** | How to request an environment or resource? | Authenticated UI or API with input validation and task status |
| **5. Provisioning and configuration** | Who provisions permissions, resources, networking, secrets, and quotas? | Resources provisioned via automation/IaC with traceability |
| **6. CI/CD and release** | How to test, build artifacts, and promote to environments? | Pipeline, artifacts, rollout/rollback mechanisms, path to production |
| **7. Guardrails and security** | What are the safe defaults and where are approvals required? | Security rules, least privilege, policy checks, audit |
| **8. Runtime and operations** | After deployment, how do we know the service is healthy or failing? | Health checks, logs, metrics, traces, alerts, SLOs, and runbooks |
| **9. Support and exception mechanisms** | What to do if the golden path does not fit? | Support channel, exception workflow, handling owner |
| **10. Measurement and improvement** | Does the golden path genuinely improve developer experience? | Experience metrics, feedback, improvement backlog, path versioning |

These components are interconnected. For example, a template should pre-populate a catalog identifier; the pipeline should update the deployed artifact version; dashboards should be linked from the catalog; and the provisioning API should enforce the same guardrails published in the portal.

### 2.1. Discoverable Entry Point and Task-Oriented Documentation

Developers need answers to practical questions: "Which workload type should I create?", "Is PostgreSQL supported?", "Which environments are provisioned automatically?", "Under what conditions can I deploy to production?".

The entry point is usually a **developer portal**, though it can also be a CLI or API where appropriate. Each golden path should clearly document:

- Use case and scope boundaries, such as "Stateless HTTP API running on a managed runtime."
- Required inputs and default values.
- Automated steps and decisions the user still needs to make.
- Expected outcomes upon completion, verification steps, troubleshooting, and support channels.
- Template/path version and notices for breaking changes.

The most useful documentation is typically **task-oriented guidance** embedded directly on the template selection and result screens, rather than a long handbook that is hard to find.

### 2.2. Service Catalog and Ownership

A service catalog is more than a list of application names. For each service, the catalog should help answer:

- **Who is responsible?** Owning team, contact channel, criticality tier.
- **What does the service do?** Brief description, workload type, key APIs or events.
- **Where does it live?** Repository, pipeline, artifacts, environments, and endpoints.
- **How is it operated?** Dashboards, alerts, SLOs, runbooks, deployment history.
- **What does it depend on?** Databases, message brokers, upstream/downstream services.

A catalog is only trustworthy if it has ownership validation and metadata synchronization from authoritative sources. Avoid building a catalog that relies entirely on manual entry and quickly becomes stale.

### 2.3. Service Creation Templates and Standard Configuration

Templates reduce rework whenever a new project starts. A typical backend template can generate:

- Minimal application code, such as a health endpoint and an example API.
- Directory conventions, linting, unit tests, and dependency management.
- A Containerfile/Dockerfile or equivalent build configuration.
- A pipeline with testing, scanning, and artifact publishing stages.
- Declarative deployment manifests and environment configurations.
- Service catalog descriptor, owner, dashboard link, and README/runbook.

**Defaults must be runnable**: a template that merely copies configuration snippets while forcing developers to manually edit dozens of placeholders creates a new "configuration minefield." Templates also need versioning, changelogs, automated testing, and upgrade mechanisms for previously generated services.

### 2.4. Self-Service APIs and Orchestrators

The developer portal/CLI is the interface; the **platform API** and orchestrator execute resource or environment requests. A sound API contract requires:

- **Requester identity** (SSO/OIDC or internal auth) and team/project-based authorization.
- **Declarative inputs**: resource type, environment, capacity/quota, ownership labels, data classification.
- **Pre-execution policy checks** with actionable error messages.
- **Asynchronous operations** for long-running tasks, with a queryable request ID and status.
- **Idempotency** or duplicate-prevention when users retry; error handling and compensation when multi-step flows fail.
- **Audit logs**: who requested what, what changed, when, and with what outcome.

The IDP should expose a stable self-service model regardless of whether Terraform, Crossplane, Kubernetes operators, cloud APIs, or existing provisioning systems run underneath. Individual developers should not have to understand all internal details of those tools directly.

### 2.5. Resource Provisioning and Configuration Management

Provisioning turns a request into usable resource state. This capability may cover namespaces/projects, IAM, network policies, DNS, databases, secret references, storage, and resource limits.

Key design decisions include:

- **Infrastructure as Code (IaC):** configurations managed as code with change history and auditability.
- **State and drift management:** knowing whether actual resources diverge from desired state and having safe reconciliation mechanisms.
- **Resource lifecycle:** creation, updates, scaling, decommissioning; time-to-live (TTL) for temporary test resources where appropriate.
- **Environment differentiation:** development environments can be provisioned quickly by default; production requires controls matched to risk.
- **Access control:** least-privilege access for workloads and operators; never embedding tokens/secrets in repositories.

A "Create database" button is only good self-service when the user also knows when it is ready, how to retrieve the endpoint/secret reference, what the backup policy is, and how to delete it safely.

### 2.6. CI/CD, Artifacts, and Deployment

A golden path needs a clear route from commit to a verifiable deployment. A sample pipeline typically includes:

1. Formatting checks, linting, and unit tests.
2. Code, dependency, and container image analysis according to applicable policy.
3. Building a versioned artifact and pushing it to a trusted registry.
4. Deploying to a test environment and running smoke/integration tests.
5. Evaluating production readiness conditions and obtaining approval when policy requires it.
6. Rolling out with an appropriate strategy, verifying health, and enabling rollback.

Organizations can use direct CI/CD or GitOps to synchronize desired configuration to environments. **GitOps is an implementation choice**, not the definition of a golden path. What matters is a clear, repeatable, traceable process with recovery paths when a release fails.

### 2.7. Guardrails: Safe by Default

Guardrails are built into the golden path to reduce risk without forcing users to memorize every rule. Examples include:

- Repositories and pipelines enforce baseline checks matching service criticality.
- Workloads run with restricted privileges; IAM permissions follow least privilege.
- Secrets are injected from a secret management system rather than stored in Git.
- Registries and artifacts are managed; images have clear provenance.
- Policies validate namespaces, quotas, networking, runtime configuration, and data classification.
- Sensitive operations are audited; high-risk changes have appropriate approval gates.

Distinguish between **recommended defaults**, **risk-acceptable warnings**, and **mandatory rules**. If every action requires manual approval, the golden path will fail its self-service goal.

### 2.8. Observability and Operations

After a service is running, the golden path continues. Services should include:

- Readiness/liveness endpoints and checks suited to the runtime.
- Structured logs, metrics, traces, or correlation IDs where needed.
- Baseline dashboards for traffic, latency, errors, and resource saturation.
- Alerts with clear owners and remediation guidance, avoiding noisy alerts.
- SLOs/SLIs matched to service criticality; incident response procedures.
- Ways to inspect running versions, change history, rollback options, and runbook links.

For example, for a customer-facing API, SLIs might measure the proportion of valid requests handled successfully and latency at an appropriate percentile. SLO thresholds should be defined by the service owner and stakeholders rather than applying a single number to every workload.

### 2.9. Support, Exceptions, and Upgrade Lifecycle

Some workloads have special requirements around runtimes, data, or legacy systems. A mature golden path clearly specifies:

- When it applies and when another path should be chosen.
- How to request support or an exception, who approves, and how risk is assessed.
- Support for older versions, upgrade schedules, and deprecation timelines.
- Feedback loops so the platform team spots recurring issues and improves the path.

Going off the golden path should not automatically be treated as developer error: legitimate exceptions provide valuable data to identify the next golden path the platform team needs to build.

## 3. Standard Journey from Idea to Operational Service

The diagram below shows a reference architecture. **Each block represents a responsibility**, not necessarily a standalone product.

~~~mermaid
flowchart TD
    A["Developer: select golden path"] --> B["Portal / CLI"]
    B --> C["Template + input validation"]
    C --> D["Create repository and catalog descriptor"]
    C --> E["Platform API / orchestration"]
    E --> F["Policy, permissions, and quota"]
    F --> G["IaC / resource provisioning"]
    D --> H["CI: test, scan, build artifact"]
    G --> I["Environment ready"]
    H --> J["CD / GitOps: deploy"]
    I --> J
    J --> K["Runtime + health checks"]
    K --> L["Catalog: owner, links, version"]
    K --> M["Logs, metrics, traces, alerts"]
    L --> N["Feedback and golden path improvement"]
    M --> N
~~~

Typical stages:

| Stage | Developer Action | Platform Handling | Evidence of Success |
|---|---|---|---|
| **Discover** | Selects "Create HTTP API" | Displays support scope, cost/quota, prerequisites | Correct service type selected |
| **Declare** | Enters name, owner, runtime, environments, and resource profile | Validates schema, permissions, naming, and conflicts | Valid inputs and confirmed owner |
| **Bootstrap** | Confirms creation | Generates repo, configs, pipeline, descriptor | Linked repo and catalog entry |
| **Provision** | Tracks request | Executes IaC/cloud APIs, grants permissions, secret references, quota | Operation reports ready with endpoints/references |
| **Build & Test** | Commits business code | Runs tests, scans, and builds artifact | Versioned artifact produced |
| **Deploy** | Triggers or promotes deployment per permissions | CD/GitOps rollout, policy gates, health checks | Working endpoint and deployment history |
| **Operate** | Monitors and handles incidents | Dashboards, alerts, logs, runbooks, rollback | Health signals and clear owner |
| **Improve** | Reports friction or new needs | Measures friction, upgrades template, expands use cases | Golden path updated under version control |

### Definition of "Done" Should Cover the Whole Journey

A "Create API Service" golden path should not report success right after creating the repository. For this use case, a reasonable **Definition of Done** might be:

- Repository created from a supported template version.
- Service catalog entry exists with an owner and links to related resources.
- CI has passed at least once; an identifiable artifact has been built.
- Target environment is provisioned with appropriate policies and secret references.
- First deployment exposes a working endpoint and passes health checks.
- Baseline dashboard, log access, rollback path, and operator documentation are available.
- Status and resources are reflected in the portal so the requester can verify them independently.

For a "Create Library Repository Only" golden path, the completion criteria will differ. Define outputs around the **user's job-to-be-done** instead of reusing the same checklist for every path.

## 4. End-to-End Example: Self-Service Creation of `orders-api`

Suppose a development team wants to build an HTTP API for order processing. Previously, they had to manually create a repository, request a namespace, configure a pipeline, create secrets, write deployment manifests, and ask around for log access.

With the **"HTTP API on Managed Container Platform"** golden path, a developer opens the portal, selects the template, and submits the request. The data below is an **illustrative IDP input contract manifest**, not an official schema of Backstage, Kubernetes, or any cloud provider:

~~~yaml
apiVersion: platform.example/v1
kind: ServiceRequest
metadata:
  name: orders-api
spec:
  template: http-api
  templateVersion: "2.1"
  owner: team-checkout
  runtime: container
  language: java
  environments:
    - dev
    - staging
  resourceProfile: small
  exposure: internal
  dataClassification: internal
  capabilities:
    observability: standard
    deployment: rolling
~~~

From this declaration, the portal can show a preview: which files will be generated, which resources will be provisioned, which policies apply, and whether approvals are needed. The developer confirms; the platform API verifies `team-checkout` permissions, prevents naming collisions, and starts the operation.

### Initialized Repository

An example structure might look like:

~~~text
orders-api/
├── src/
│   ├── main/
│   └── test/
├── deploy/
│   ├── base/
│   └── environments/
│       ├── dev/
│       └── staging/
├── .github/workflows/ci.yml
├── catalog-info.yaml
├── Dockerfile
└── README.md
~~~

File names and tools depend on the ecosystem. What must remain consistent is that **tests, build, deployment, ownership, and operational docs** each have a clear location managed under version control.

### Automated Provisioning and Deployment

On the platform side, the operation may execute:

1. Create deployment spaces for `orders-api` in `dev` and `staging` within quota.
2. Assign a least-privilege service account and create references to the secret store.
3. Initialize the pipeline and deployment configuration suited to the runtime.
4. Register `orders-api` in the catalog with `team-checkout` as owner.
5. After the first commit: run tests, scan artifacts, build the image, and deploy to `dev`.
6. Verify readiness and smoke tests; surface endpoint, dashboard, and log links.

When using an asynchronous operation API, the response might look like this (status codes and paths are illustrative):

~~~http
POST /platform/v1/service-requests
Idempotency-Key: req-orders-api-team-checkout-001

HTTP/1.1 202 Accepted
Location: /platform/v1/operations/op-4831
Content-Type: application/json

{"operationId":"op-4831","state":"PENDING"}
~~~

The user then polls or watches status until the operation transitions to **READY** or **FAILED**. On failure, the portal must display the failed step, a clear explanation, which parts were provisioned, and the next action. Never show "Created successfully" if infrastructure or deployment is still incomplete.

### Verifiable Outcome

The user opens the `orders-api` catalog entry and sees the repo, owner, pipeline, `dev` environment, endpoint, dashboard, runbook, and running version. When a database is needed, they select a policy-compliant capability; when promoting to production, the golden path presents the corresponding security requirements and approvals.

That is the true value of a golden path: a business request enters **a deployable, observable, and maintainable system** with minimal manual steps and a clear contract of responsibilities.

## 5. Responsibility Boundaries: Platform Team and Product Teams

A golden path succeeds when there is a clear split between "what the platform provides" and "what product teams own."

| Area | Primary Platform Team Responsibility | Primary Development Team Responsibility |
|---|---|---|
| Self-service experience | Portal, APIs, templates, docs, and support | Providing accurate inputs and UX feedback |
| Environment standards | Runtime, automation, quotas, provisioning methods | Selecting appropriate resource profiles, declaring needs |
| Security | Guardrails, integrated identity, scanners, and policies | Data classification, protecting business data, fixing code findings |
| CI/CD | Building reference pipelines and release mechanisms | Maintaining business tests, reviewing changes, deciding release timing |
| Observability | Providing collectors, sample dashboards, and alerting platform | Defining business SLIs/SLOs, debugging errors, handling service incidents |
| Lifecycle | Golden path versioning, platform upgrades, migration tooling | Upgrading application versions and executing announced migrations |
| Catalog | Providing schema, synchronization, and platform data quality | Maintaining service owner, description, dependencies, and runbooks |

This model also requires explicit agreements on support boundaries and escalation. For example, the platform team owns failures in a resource provisioning controller; the development team owns API logic returning wrong business results. For cross-layer issues, there must be a collaborative triage mechanism rather than bouncing responsibility back and forth.

## 6. Designing a Golden Path as an Internal Product

### Step 1. Choose High-Value, Recurring Use Cases

Do not start with a shopping list of tools to install. Interview development teams and observe actual workflows:

- What do they most frequently request and where do they lose the most time?
- Which steps are repeated across teams?
- Which areas frequently cause operational incidents or security risks?
- Which workloads are common enough to standardize without supporting too many variants?

For many organizations, sensible initial use cases are **creating a standard HTTP API**, **creating a worker**, or **provisioning a managed database**. Prioritize one small, complete path before opening dozens of poorly supported templates.

### Step 2. Define the Experience "Contract"

Specify clearly:

1. **Audience:** who can use it, required skills/access.
2. **Inputs:** required fields, default values, policies, and limits.
3. **Outputs:** repository, environments, endpoints, catalog entry, alerts.
4. **Failure behavior:** progress tracking, retries, rollback/compensation, notifications, and support.
5. **Ownership:** who maintains the platform, who operates the service, who handles incidents.
6. **Versioning:** stability of APIs/templates and migration plans.

A clear contract allows the portal, CLI, and automation to share the same underlying platform capabilities without tight coupling to a single UI.

### Step 3. Deliver a "Minimum Viable End-to-End Product"

Start with one path from repo creation to a working test deployment with ownership, logs, health checks, error remediation, and a support contact. Only once this path reaches acceptable reliability should you expand to databases, production promotion, multi-region setups, or specialized workloads.

Automation should prioritize repetitive and error-prone tasks. A well-justified manual checkpoint can still be acceptable during early rollout, as long as users can see its status and turnaround time.

### Step 4. Build Guardrails and Exception Paths Together

Embed security principles into templates, APIs, pipelines, and runtimes; validate early to provide clear errors. For example, if an owner is invalid or requested resources exceed quota, fail immediately at submission rather than letting a Terraform job run and fail minutes later.

At the same time, define unsupported cases and an exception workflow. Record exception reasons, impact, and approvers so the team sees when a new golden path should be added.

### Step 5. Operate, Measure, and Version Releases

The platform team must manage golden paths like a product: with a dedicated owner, backlog, versioning, changelogs, migration docs, support channels, and feedback loops. Every change to a template or policy should be tested by scaffolding a sample service and walking the minimum journey end-to-end.

Manage compatibility carefully: updating a template **does not automatically update previously generated repositories**. Decide on upgrade mechanisms: migration tools, automated pull requests, dependency updates, or versioned guides. For breaking changes, announce ahead of time and maintain a reasonable transition path.

## 7. Measuring Whether the Golden Path Improves Experience

Do not simply count templates or generated services. A golden path can have high usage while still forcing developers to spend hours configuring things or hitting frequent errors. Combine **user outcomes**, **platform reliability**, and **service quality**.

| Metric | Suggested Definition | What to Watch For |
|---|---|---|
| **Time to first healthy deployment** | From service request submission to first deployment passing health checks | Define start/end clearly; segment by workload type |
| **Self-service completion rate** | Requests completed without manual intervention / total valid requests | Exclude intentional cancellations or track separately |
| **Golden path adoption** | Proportion of new in-scope services created via the golden path | Denominator must be eligible use cases, not all services |
| **Provisioning success rate** | Proportion of provisioning operations completing successfully | Separate input/policy errors from platform failures |
| **Wait time and handoffs** | Time waiting for approvals/support and number of teams contacted | Surfaces organizational friction beyond tooling |
| **Deployment reliability** | Failed deployment rate, recovery time, and relevant health signals | Segment by team, service type, and criticality |
| **Developer satisfaction** | Feedback on discoverability, usability, reliability, and sense of control | Combine periodic surveys with interviews; never evaluate individuals |

A commonly referenced group of delivery metrics is **DORA metrics**: deployment frequency, lead time for changes, change failure rate, and time to restore service. They reflect the broader software delivery system and should not be attributed solely to the golden path.

**Hypothetical example:** before adopting a golden path, a team needed multiple permission requests and manual configurations before deploying an API to `dev`. Afterward, most teams used the portal and had a running service with catalog and dashboards ready within the same work session. To confirm improvement, the platform team must capture before/after measurements using consistent definitions, including wait times and failures; this example is not a universal time guarantee.

### Continuous Improvement Loop

A practical feedback loop:

1. Observe where users drop off or file support tickets.
2. Gather context from telemetry and a few direct user conversations.
3. Categorize root causes: confusing docs, incomplete template, unclear policy, API bug, or architectural limitation.
4. Prioritize high-impact improvements, release a new version, and re-verify the full journey.
5. Track whether support requests, completion time, and satisfaction genuinely improve.

Treat platform-consuming teams as **internal customers**: discoverability, reliability, and support quality are core parts of the product.

## 8. Common Pitfalls and How to Avoid Them

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Offering only a repo-scaffolding template | After creation, developers still handle permissions, infra, deploy, and monitoring manually | Define outputs through to a usable, running application state |
| Forcing every workload into one mold | Specialized workloads are blocked; teams build workarounds | Define clear applicability scope and managed exceptions |
| Weak or missing security defaults | Every team repeats the same misconfigurations | Embed sensible policies into bootstrap, provisioning, and pipelines |
| Polished portal over unreliable APIs/automation | False success states and high support ticket volume | Design stateful operations with retries, idempotency, and observability |
| Excessive manual approvals across all environments | Self-service turns into a new ticket queue | Tier controls by risk; automate common low-risk requests |
| Catalog missing owners or containing stale data | Nobody knows whom to contact during incidents | Enforce ownership at creation and sync metadata automatically |
| No template upgrade strategy | Older services drift far from current standards | Maintain versions, changelogs, migration paths, and support policies |
| Counting creations without measuring completion | Wait times and downstream failures stay hidden | Measure the end-to-end journey and interview users |

## 9. Golden Path Evaluation Checklist

Use these questions before publishing an internal golden path:

- [ ] Target audience, use cases, supported scope, and exception criteria are documented.
- [ ] Users can discover the path in the portal/CLI/docs and understand required inputs.
- [ ] There is a path owner, support channel, versioning scheme, and changelog.
- [ ] Template generates runnable code, configuration, and sample tests, with an upgrade path.
- [ ] API/automation provisions resources with authorization, quotas, policies, and traceable status.
- [ ] CI/CD builds artifacts with clear provenance and deploys to target environments.
- [ ] Secrets, permissions, security checks, and approval gates match risk levels.
- [ ] Service catalog records owner, repository, environments, pipeline, and operational links.
- [ ] Workloads include health checks, logs/metrics, actionable alerts, and rollback support.
- [ ] Success and failure states are easy to verify, with clear error messages and recovery paths.
- [ ] Completion criteria from the developer's perspective and improvement metrics are defined.

## 10. Self-Check Questions

1. Is a template that generates Java code and a Dockerfile already a complete golden path? Which components are still missing to achieve the goal "create an API and deploy it to dev"?
2. Why does the service catalog need an owner and links to pipelines, dashboards, and runbooks created as part of the service creation journey?
3. When a user clicks "Create service" and provisioning takes several minutes, what mechanisms should the platform API provide to prevent duplicates and aid failure tracking?
4. In production environments, which guardrails should be automated and which cases might warrant approval? What risk factors should guide that choice?
5. If template usage rises while support tickets also rise, what should you measure and investigate before declaring the golden path a success?

**Practical exercise:** Pick a common service type in your organization, write down the current 5–7 steps to create and deploy it, and highlight repetitive steps and waiting points. Then sketch a minimal golden path covering inputs, automation, guardrails, catalog integration, Definition of Done, and two experience metrics.

## Conclusion

A golden path is **a supported, end-to-end default journey** for a common development need. On an IDP, it connects **service catalog, templates, self-service APIs, provisioning, CI/CD, guardrails, runtime/observability, support, and user feedback** into a coherent experience. Its ultimate value lies in enabling development teams to create, deploy, and operate services safely with fewer repetitive steps — while preserving choice and clear processes whenever the standard path does not fit.
