# Distinguishing Developer Portal, Internal Developer Platform, and Execution Systems

## Learning Objectives

After this lesson, you will be able to:

1. Explain **developer portal**, **internal developer platform (IDP)**, and **execution systems** by the actual responsibilities of each layer.
2. Identify what role Backstage plays in a platform engineering architecture, including the Software Catalog, Software Templates, TechDocs, and plugins.
3. Trace a self-service request from the user interface down to the tools that actually create resources, run pipelines, and operate applications.
4. Distinguish ownership metadata in the Catalog from access permissions, and distinguish information displayed on the portal from actual system state.
5. Design appropriate integration, authorization, and observability boundaries when building a secure developer portal.

## 1. The Problem: One Experience, Many Responsibilities

Suppose a developer newly joins a team and needs to create a payment service. They want to know the architecture standards, who owns related services, which project templates are supported, how to provision a test environment, how to deploy, and where to view deployment status. If every activity requires searching a wiki, asking an operations team, or opening a separate tool, wait times and errors increase.

Platform engineering aims to turn shared capabilities into **self-service internal products**. Backstage helps bring many of those capabilities into a unified experience. However, to understand the architecture, we must separate three questions:

- **Where do I search and interact?** → Developer portal.
- **What self-service capabilities, standards, and usage contracts does the organization provide?** → Internal developer platform.
- **What actually runs the work and modifies source code, infrastructure, or workloads?** → Execution systems.

These three concepts may reside within the same product or a group of services; this is a classification of **responsibilities**, not a rule requiring three separate applications to be deployed.

## 2. Three Core Concepts

### 2.1. Developer Portal: The Entry Point for Developers

A **developer portal** is a centralized interface for developers to discover, understand, and use the organization's software delivery capabilities. A portal can provide a web UI, search, documentation, self-service forms, service detail pages, operational links, and permission-controlled actions.

With **Backstage**, common components are:

- **Software Catalog:** Represents and queries entities such as Component, API, System, Resource, and Group; shows metadata, relationships, accountable owners, and links.
- **Software Templates (Scaffolder):** Provides forms and workflows to initialize projects or standardized tasks; actions can generate code, create repositories, register in the Catalog, or call external services.
- **TechDocs:** Enables writing, publishing, and searching technical documentation in a *docs as code* approach.
- **Plugins and integration pages:** Bring data from CI/CD, Kubernetes, observability, incident management, or internal tools into the same experience.

The core value of a portal is **discoverability and ease of use**. A portal may include a backend and execute certain operations; having a polished UI, a rich Catalog, or a "Deploy" button alone does not prove the organization has a complete self-service platform.

### 2.2. Internal Developer Platform: The Internal Capabilities Product

An **internal developer platform (IDP)** is the collection of capabilities, tools, documentation, interfaces, and workflows designed and operated as a product for internal development teams. As framed by CNCF TAG App Delivery, a platform can offer a portal, APIs, CLIs, standards, templates, and "golden paths"—supported paths for solving common needs.

A typical IDP can provide:

- Service scaffolding with standard code structure, tests, pipelines, and default policies.
- Environment provisioning, secrets configuration, access permissions, and approved resources.
- Standardized deployment paths, configuration management, rollback, and observability.
- Self-service APIs or CLIs; quota control, policies, approvals, auditing, and resource lifecycle management.
- A platform team accountable for service quality, user experience, support, and product improvement.

An IDP **can operate without a portal UI**: development teams can still use APIs, CLIs, or GitOps workflows. Conversely, a portal containing only a directory of links and docs is not enough to ensure a reliable self-service IDP.

The acronym **IDP** is sometimes used inconsistently for *internal developer portal*. In this lesson, **IDP always means internal developer platform**; when reading vendor documentation, check the specific definition used.

### 2.3. Execution Systems: Where the Work Actually Happens

**Execution systems** are the services, engines, controllers, agents, or environments responsible for processing specific requests and changing actual state. Depending on the task, these may include:

| Task Type | Execution System Examples | Observable Outcome |
| --- | --- | --- |
| Build, test, packaging | GitHub Actions runner, GitLab Runner, Jenkins agent | Test results, artifacts, or images |
| Release, deployment sync | Argo CD, Flux, internal release systems | Synced version, rollout status |
| Infrastructure creation and changes | Terraform/OpenTofu running in pipelines; cloud provider APIs | Resources created, modified, or destroyed |
| Workload orchestration and runtime | Kubernetes API, controllers, scheduler, kubelet | Pods, Deployments, Services, and runtime health |
| Background business jobs | Queue workers, workflow engines, or job runners | Tasks completed, failed, or needing retry |

There is no single "execution system" for everything. For example, GitHub Actions might run Terraform; Terraform calls cloud APIs; Argo CD reconciles desired state; Kubernetes controllers continue managing workloads. Each tool owns one slice of the execution chain.

### 2.4. Quick Comparison Table

| Criterion | Developer Portal | Internal Developer Platform | Execution Systems |
| --- | --- | --- | --- |
| Primary question | "Where do I find and request things?" | "What capabilities am I provided, under which contracts and standards?" | "What executes the operation and reflects real state?" |
| Primary users | Developers, tech leads, ops teams | Development teams as internal customers; platform team builds and operates | Pipelines, controllers, operators, jobs, and administrators |
| Common interfaces | UI, search, Catalog, forms, overview pages | APIs, CLIs, templates, golden paths, policies, portal | Runners, APIs, agents, controllers, runtimes |
| Core responsibility | Discovery, guidance, requests, presentation | Designing and delivering reliable self-service capabilities | Performing work, recording status, retrying, or reconciling |
| Evidence of operation | Finding services, docs, and request flows | End-to-end self-service workflows running to standard | Logs, artifacts, resources, and status from target systems |
| Examples | Backstage | Internal platform combining Backstage, provisioning APIs/provisioners, CI/CD, policies | Jenkins, GitHub Actions, Argo CD, Kubernetes, cloud APIs |

A simple check: **portal is the entry experience, platform is the provided capability, execution is the work performed**. This phrasing helps separate responsibilities, though in real implementations technical boundaries can overlap.

## 3. Reference Architecture Diagram

~~~mermaid
flowchart TB
    D["Developer"] --> P["Developer portal<br/>Backstage UI + backend"]
    P --> C["Software Catalog / TechDocs<br/>Query metadata and docs"]
    P --> T["Software Templates / plugins<br/>Submit self-service requests"]
    T --> A["IDP capabilities<br/>APIs, policies, golden paths, access control"]
    A --> E["Execution systems<br/>SCM, CI, CD, IaC, cloud APIs"]
    E --> R["Real resources / workloads<br/>Repos, artifacts, environments, Kubernetes"]
    E -. "Status, events, logs, links" .-> P
    R -. "Metrics and health" .-> P
~~~

The diagram shows the **flow of responsibilities**, without mandating a single centralized "IDP API." In smaller organizations, a Scaffolder action might call GitHub or pipeline APIs directly. As scale grows, platform teams often add dedicated provisioning, policy, and workflow services for reuse across portal, CLI, or API. Regardless of the path, you must know which system authenticates, authorizes, executes, stores state, and handles errors.

## 4. End-to-End Example: Creating and Deploying a Service

Consider the request: "Create a Spring Boot service named *payment-api* with a repository, pipeline, TechDocs, and a test environment."

**Step 1 — Discover and submit via portal.** The developer signs in to Backstage, reads standards in TechDocs, checks existing services in the Software Catalog, and selects the "Spring Boot Service" template. The form collects service name, owning team, and target environment. The portal can validate formats and preview the request.

**Step 2 — Enforce platform contracts.** The self-service capability checks permissions, quotas, naming rules, owning team, environment provisioning eligibility, and any required approvals. These checks may live in the Backstage backend, a dedicated platform service, or individual target APIs. A team name picked in a form must never be treated as proof that the caller has permission to create resources.

**Step 3 — Prepare repository.** The Scaffolder can use a code skeleton, populate parameters, create a repository on GitHub/GitLab, and add build, test, and Catalog descriptor files. If this step runs in the Backstage backend, that backend is **executing a template action**; the Git provider remains where the repository is created and stored.

**Step 4 — Build and test.** A push event or workflow trigger starts CI. The runner fetches code, runs tests, builds a container image, records logs, and stores artifacts. The authoritative job status lives in the CI system, not in the Catalog.

**Step 5 — Provision infrastructure and deploy.** A pipeline or provisioner can run IaC to create a database or namespace. Under a GitOps model, the workflow updates desired configuration in a repository; Argo CD or Flux syncs it to the cluster; Kubernetes controllers execute the rollout and keep workloads running. A "Deploy" action in the portal is only the **input to this chain**.

**Step 6 — Observe and feed back.** Backstage displays links to the repository, CI runs, CD status, metrics dashboards, and docs. To verify whether a deployment succeeded, consult the appropriate tool's status: a completed pipeline does not mean Pods are ready; running Pods do not prove the API meets business requirements.

**Step 7 — Lifecycle management.** When ownership changes, APIs evolve, a service is retired, or an environment is deleted, workflows update both metadata and real resources according to policy. Removing an entry from the Catalog **does not automatically delete** the corresponding repository, environment, or workload.

### Outputs and Responsibilities in the Same Request

| Output | Where Users Access It | Primary Owner |
| --- | --- | --- |
| Spring Boot template and standards | Backstage Templates, TechDocs | Platform team managing templates and rules |
| *payment-api* record, team owner, docs | Backstage Catalog, TechDocs | Registered metadata source; content-owning team |
| Repository and code access permissions | Link from Backstage | Git provider and repository policies |
| Tests and container image | Portal plugin or link | CI runner and artifact registry |
| Cloud resources | Platform form or dashboard | Provisioner/IaC and cloud APIs |
| Currently deployed version | CD plugin or dashboard | CD controller and target infrastructure |
| Pods, runtime errors, SLOs | Kubernetes/observability plugins | Kubernetes and logging, metrics, tracing systems |

## 5. Where Does Backstage Fit in the Architecture?

Backstage is an **open-source framework for building a developer portal**, not a bundled CI/CD suite, orchestrator, or turnkey IDP. It includes a frontend, backend, plugin system, and built-in features to integrate multiple data sources and workflows.

### Software Catalog: Map of Software and Ownership Relations

The Catalog records software entities, links, and metadata. Example **catalog-info.yaml** for a Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: Payment processing API for the commerce system
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: commerce
~~~

The example assumes Group **payments** and System **commerce** exist, the repository contains matching documentation config, and the location is registered for Catalog ingestion. The **spec.owner** field describes the accountable team for the service; Backstage can generate an **ownedBy** relation so readers know whom to contact.

Distinguish three datasets:

- **Catalog metadata:** Name, type, lifecycle, owner, relationships, annotations, links.
- **Deployment specification:** Image, replicas, resource limits, environment, rollout strategy, runtime policies.
- **Runtime state:** Actual running version, Pod readiness, failed jobs, logs, and metrics.

These three datasets can be connected via plugins, but they are not interchangeable. In particular, **spec.owner is not an RBAC policy**: being declared owner does not mean every team member automatically has permission to deploy or access production.

### Software Templates: Standardizing Requests and Coordinating Actions

A template defines inputs to collect and steps to execute. A template can generate a project skeleton, commit config, publish to a Git provider, and register the result in the Catalog. Clicking "Create" launches a **Scaffolder task**; the backend executes configured actions. When actions call CI, environment provisioning APIs, or source management systems, responsibilities on those service sides remain.

Templates deliver a good experience when every part has a clear contract: valid parameters, required permissions, returned errors, outputs, and recovery steps. Self-service at scale also requires lifecycle governance, ownership, controlled idempotency/repeatability, and handling partially created resources.

### TechDocs: Knowledge Close to Source Code

TechDocs turns Markdown docs managed alongside code into searchable documentation pages inside Backstage. Docs can describe operations, API contracts, incident procedures, and golden paths. TechDocs itself does not execute pipelines; documentation is useful when maintained and linked to services with clear owners.

### Plugins: Unifying Experience Without Replacing Source Systems

Plugins can present CI status, Kubernetes resources, alerts, or incidents right on a Catalog page. Another plugin might trigger controlled commands. Even when data appears in the portal, the **authoritative source of truth for results** typically remains the system that performed the work. When designing plugins, specify access permissions, data sources, sync latency, error handling, and deep links back to source systems.

## 6. Trust Boundaries and Authorization

A portal reduces manual steps while concentrating significant capabilities into a single entry point. Therefore, permissions must be enforced where actions actually take effect.

1. **Identity authentication:** Verify the user and map identities/groups via organizational mechanisms. Signing in to Backstage does not automatically grant permissions on cloud or cluster targets.
2. **Action- and resource-based authorization:** Check whether the user is allowed to create repositories, deploy to production, or view secrets. Use the Backstage permission framework where supported and enforce checks again at target APIs.
3. **Least privilege:** Action, runner, and service account tokens must have scoped permissions only; avoid shared tokens with full cloud admin rights. Store secrets in a secret manager or supported secret store, never in Catalog annotations or logs.
4. **Audit trail:** Correlate requests, requesters, approvals, task IDs, CI runs, deployment revisions, and modified resources for incident traceability.
5. **Long-running operations and partial failures:** Design *queued/running/succeeded/failed* states, timeouts, controlled retries, idempotency, and remediation guidance. Creating a repository successfully while failing to provision a database is a **partial** outcome, never a "service fully created" result.
6. **Critical change flows:** Use policies, reviews, approvals, or GitOps where appropriate; avoid designing portal buttons that bypass pipeline and infrastructure controls.

Example: A developer may view *payment-api* in the Catalog without having permission to deploy to production. The portal might show a deployment request button, yet the Scaffolder/platform backend API and CD system must deny the action when appropriate permissions are missing. Do not hide UI buttons in the frontend and treat that as security.

## 7. Who Owns the Source of Truth?

The term *source of truth* must be paired with the **specific type of information** being asked about. Portals often aggregate data, cache responses, or sync periodically; displayed data can lag behind reality.

| Question | Source to Check | Role of Backstage |
| --- | --- | --- |
| Under what name and owner is this service registered? | Entity definition source, Catalog processing | Index and display metadata and relations |
| Which commit is the code currently at? | Git repository | Open links and show integrated metadata |
| Which build produced the image? | CI system, artifact registry | Link to logs and artifacts |
| Which version is running in the cluster? | CD system, Kubernetes API | Display status fetched by plugins |
| Who is allowed to deploy to production? | IAM, policy engine, and deployment system | Surface or enforce integrated checks |
| How severely is an incident impacting users? | Observability, alerting, incident system | Provide observation entry points, links, and context |

Good designs clearly indicate data sources, refresh intervals, and "unknown" states. A green status card in the portal does not replace checking deployment revisions, readiness, or appropriate health metrics.

## 8. Identifying Boundaries Through Scenarios

**Scenario A — "We installed Backstage, so do we have an IDP now?"**

Not necessarily. If Backstage only lists repositories and wikis, the organization has a useful developer portal. To have an IDP, clarify which real self-service capabilities are provided, how standards are automatically enforced, who operates them, and under what contracts users receive outcomes.

**Scenario B — "Clicking Deploy in Backstage makes Backstage the deployment tool?"**

Not necessarily. A plugin may send a request to a release system; Scaffolder may run a backend action; Argo CD or a pipeline then drives the deployment. To know what executes it, trace the request ID through logs, resources, and status across each system.

**Scenario C — "Declaring spec.owner in the Catalog finishes authorization?"**

No. Owner is an accountability relationship. Authorization requires identity, policies, and checks in the backend/target systems. Editing metadata must never act as a shortcut to self-grant sensitive permissions.

**Scenario D — "Seeing a green pipeline means the application is healthy?"**

Not enough. CI passing may only prove build/tests succeeded. CD synced may not guarantee readiness; good readiness does not guarantee business metrics meet expectations. Verify results at each layer.

**Scenario E — "Can we build an IDP without Backstage?"**

Yes. A platform can provide CLIs, APIs, GitOps, and docs with its own self-service experience. Backstage is a strong option for building a unified portal on top of those capabilities, not a mandatory prerequisite for platform engineering.

**Scenario F — "Does the portal need to connect directly to every system?"**

Not necessarily. Many organizations adopt platform APIs or dedicated integration backends to centralize policies, control credentials, and normalize errors; other integrations can call source APIs directly. The decision depends on reuse, security, operations, and complexity.

## 9. How to Decompose a New Self-Service Capability

When asked to "self-provision preview environments for pull requests," answer each design question in order:

| Design Question | Example Answer |
| --- | --- |
| Where do users discover it? | Backstage, temporary environments section; documentation in TechDocs |
| What is the platform contract? | Accepts repository/PR, selects environment tier, max TTL, cost quota |
| Who is authorized to request it? | Repo-owning team, governed by IAM policies and quotas |
| Which tools execute it? | CI builds image, provisioner allocates resources, CD controller deploys |
| How is success defined? | Returned URL; workload ready; smoke tests pass |
| Where do status and logs live? | Workflow ID, CI run, deployment, and observability dashboards |
| How does teardown happen? | Job/controller cleans up resources when PR closes or TTL expires |
| How are mid-flight failures handled? | Request has clear state, supports safe retry and cleanup |

This is how a button is turned into an **operable platform product**. The portal delivers the experience; the IDP defines and maintains the service; execution systems deploy and reclaim resources.

## 10. Validating Design and Success Criteria

Do not evaluate the entire architecture solely by installed plugin counts or documentation pages. Useful measures include:

- **Portal:** Percentage of services with valid owners and findable docs; rate at which users reach the right resource; form completion rate; experience satisfaction.
- **Platform:** Time from request to usable environment; self-service flow success rate; requests needing manual intervention; golden path adoption; incident recoverability and cost.
- **Execution:** Pipeline pass/fail rate; build and rollout durations; controller reliability; resource status; runtime errors and recovery time.

One incident can degrade multiple metrics, so identify the right owner to fix it. For instance, users failing to find a template is a discovery/experience issue; a template API call rejected by quota is a platform contract or policy issue; a down runner is an execution-layer issue.

## 11. Applied Exercise

An enterprise runs Backstage with Catalog, TechDocs, and a "Create Service" page. The service-creation button successfully creates a GitHub repository, yet development teams must write pipelines manually, request databases via tickets, message someone to deploy, and cannot track results from the portal.

Identify:

1. Which developer portal capabilities are already in place?
2. Which capabilities are missing for the "create a running service" journey to become self-service?
3. Which execution systems would each new step use, and where would status come from?
4. Where are checks needed for permissions, secrets, approvals, and cleanup?

**Reference check:** The portal already provides discovery, documentation, and repository scaffolding. The IDP still needs contracts for pipeline/environment creation, provisioning, policies, lifecycle, and operational support. CI/CD, IaC, cloud APIs, and runtimes produce real outcomes; the portal needs to display those outcomes via traceable request IDs or links.

## 12. Key Distinctions to Remember

- **Developer portal** answers where developers go to discover, request, and track work.
- **Internal developer platform** is the shared capability product helping development teams self-serve under clear standards; the portal can serve as one of its front doors.
- **Execution systems** are the tools and environments performing actual work, from builds and provisioning to rollouts and running workloads.
- **Backstage** is a framework for building a developer portal. Catalog, Templates, TechDocs, and plugins connect the experience, but policies, execution systems, and lifecycles must also be designed to achieve reliable self-service journeys.
- **Ownership metadata, execution permissions, and runtime state** are three distinct categories of information. Distinguishing them keeps architectures accountable and more secure.

## References

1. [Backstage — What is Backstage?](https://backstage.io/docs/overview/what-is-backstage/) — purpose and capabilities of Backstage.
2. [Backstage — Software Catalog descriptor format](https://backstage.io/docs/features/software-catalog/descriptor-format/) — entity structure and owner field.
3. [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/) — template workflows and Scaffolder.
4. [Backstage — TechDocs](https://backstage.io/docs/features/techdocs/) — docs-as-code documentation.
5. [Backstage — Permission framework](https://backstage.io/docs/permissions/overview/) — authorization for data and actions.
6. [CNCF TAG App Delivery — Platforms Glossary](https://tag-app-delivery.cncf.io/wgs/platforms/glossary/) — definitions of platform, platform engineering, and platform team.
