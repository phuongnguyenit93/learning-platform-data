# What is an Internal Developer Platform?

An **Internal Developer Platform (IDP)** is a collection of capabilities built and operated by an organization so software development teams can **self-serve** common tasks across the service lifecycle: creating projects, provisioning environments, allocating resources, configuring deployment pipelines, observing systems, and maintaining services according to agreed standards.

The goal of an IDP is to turn complex infrastructure and operational tasks into a **simple, consistent, and repeatable experience** for developers. Development teams do not need to learn all the details of Kubernetes, networking, permission mechanisms, Terraform, or individual CI/CD tools before bringing a new service into operation. Standardizable technical decisions are packaged into **golden paths**, while security, reliability, and cost requirements continue to be enforced.

An IDP is an **internal product for developers**, not merely a web portal or a collection of scripts. The Platform Engineering team is responsible for developing this product based on the needs of application teams, operating it as a service, and improving the experience through feedback and real metrics.

## 1. Why does an organization need an IDP?

Imagine a company with multiple product teams. To build the **order-api** service, a developer has to search internal documentation on their own, request repository creation, ask the operations team how to configure CI/CD, submit a ticket for a database, set up secrets, find deployment manifests, and then ask again how to enable logging and alerts. Each team may do things differently; outdated configuration templates may be copied repeatedly.

Common difficulties that emerge as an organization scales:

- **Cognitive load:** developers have to understand too many tools and infrastructure decisions even though their primary goal is developing features.
- **Bottlenecks from manual handoffs:** repetitive tasks depend on tickets, private messages with specialists, or waiting for approvals with unclear criteria.
- **Lack of consistency:** services differ in how they are created, deployed, labeled, authorized, monitored, and troubleshot.
- **Security and operational risks:** outdated templates, misconfigured secrets, missing ownership, missing policy checks, or missing rollback paths.
- **Lack of visibility:** the organization does not know accurately which services are running, which team owns them, what resources they use, or who to contact when an incident occurs.

With an IDP, a developer selects an appropriate template, declares a few required details, and triggers a standardized workflow. The platform can create the repository, assign ownership, provision a policy-compliant database, configure the pipeline, and publish service information to the catalog. Steps subject to organizational regulations may still require approval, but the criteria and status become clear and trackable.

**Core value:** accelerate the delivery of changes to users *while* reducing repetitive work, increasing autonomy, and maintaining safe operational boundaries. A good IDP does not mean every request is automatically approved.

## 2. How does an IDP relate to DevOps and Platform Engineering?

These concepts are related but serve different roles:

| Concept | Focus | Relationship to IDP |
| --- | --- | --- |
| **DevOps** | Culture and practices of collaboration between development and operations; aimed at fast flow of changes, early feedback, and shared responsibility. | IDP supports practicing DevOps across multiple teams at scale. |
| **Platform Engineering** | The discipline of building and operating a platform as a product, with internal development teams as its customers. | The Platform Engineering team is typically responsible for building, managing, and improving the IDP. |
| **Internal Developer Platform** | Collection of self-service capabilities and conventions across the entire service lifecycle. | The product developers use to get their work done. |
| **Developer portal** | Interface for discovering services, documentation, templates, and self-service actions. | One way to access an IDP; a portal alone is not enough to form a useful IDP. |
| **CI/CD** | Automation of building, testing, and releasing. | A capability commonly integrated by an IDP, not the entirety of an IDP. |
| **Infrastructure as Code (IaC)** | Describing and managing infrastructure resources via code or declarative configuration. | The underlying mechanism that executes and governs resources behind self-service tasks. |
| **PaaS / managed cloud services** | Providing application runtime environments or ready-made infrastructure services. | Can serve as part of the underlying foundation; an IDP organizes the experience and rules to fit the enterprise's specific needs. |

**Key distinction:** installing a tool like Backstage, building a dashboard page, or having a Kubernetes cluster **does not automatically create a complete IDP**. The decisive question is: can developers complete a real task from start to finish, with clear workflows and accountability, through the platform's capabilities?

## 3. How does an IDP work?

One way to picture an IDP is sitting between **developer needs** and **deployment, infrastructure, security, and observability systems**. It combines the user experience, resource models, and underlying execution workflows.

~~~mermaid
flowchart TB
    DEV["Application development teams"]
    UX["Developer portal / CLI / Self-service API"]
    CAT["Service catalog and ownership"]
    TMP["Templates and golden paths"]
    ORCH["Workflow / Platform API / Orchestration"]
    POL["Identity, policy, quota, approvals"]
    GIT["Git and CI/CD / GitOps"]
    IAC["IaC and cloud resources"]
    RUN["Runtime: containers, Kubernetes, PaaS"]
    OBS["Logs, metrics, traces, alerts"]

    DEV --> UX
    UX --> CAT
    UX --> TMP
    UX --> ORCH
    ORCH <--> POL
    ORCH --> GIT
    ORCH --> IAC
    GIT --> RUN
    IAC --> RUN
    RUN --> OBS
    OBS --> CAT
    OBS --> UX
~~~

The diagram shows a **reference** architecture; not every IDP needs a dedicated portal, Kubernetes, or a centralized orchestrator. A small platform can start with Git repositories, templates, pipelines, and a CLI or API. As the organization grows, components are separated and expanded as needed.

The system can be divided into two layers:

1. **Developer experience / control plane:** receives requests, enables discovery of services and templates, authenticates, checks permissions, enforces policies, orchestrates work, provides status, and records audit trails of actions.
2. **Execution / infrastructure plane:** Git systems, CI/CD, IaC, cloud, secrets manager, application runtime environments, and observability that actually create or modify resources.

This separation allows users to interact through a stable interface even when underlying tools change. However, the IDP must also surface errors, costs, statuses, and limits from those systems; completely hiding operational reality creates an experience that is difficult to diagnose.

## 4. Core capabilities of an IDP

| Capability | Developer's question | What an IDP typically provides |
| --- | --- | --- |
| **Service catalog** | What is this service, which team owns it, and where does it run? | Service directory, owners, environments, dependencies, links to source code, dashboards, and runbooks. |
| **Software templates** | How do I start a compliant service? | Application scaffolding, repository structure, CI/CD, tests, documentation, and baseline configuration. |
| **Golden paths** | What is the recommended way to build and deploy this type of service? | Verified workflow from service creation to operations, with sensible defaults. |
| **Self-service APIs and workflows** | How do I create an environment, database, or deployment myself? | API/CLI/forms triggering provisioning, permission checks, conditional approvals, and status notifications. |
| **Policies and guardrails** | What am I allowed to do, and within what limits? | Authorization, quotas, policy as code, configuration checks, secrets, and audit logs. |
| **Deployment and runtime** | How do I ship a new version to an environment? | Shared pipelines, release strategies, configuration management, and rollback. |
| **Observability and operations** | Is the service healthy, and how do I handle incidents? | Dashboards, logs, traces, alerts, SLOs, runbooks, and links to responsible owners. |
| **Experience and feedback** | Does the platform genuinely make my work easier? | Documentation, support, measuring task completion time, user feedback, and product improvements. |

Not every capability needs to be built from the start. An effective IDP typically begins with **a few high-value journeys**, such as creating a new service and deploying to a staging environment, and then expands from there.

### 4.1. Service catalog: a lookup source for services

The catalog is a unified lookup place for software components, owning teams, and key links. A service record typically includes:

- Name, description, service type, lifecycle state, and responsible team.
- Repository, API or documentation links, deployment environments, dashboards, runbooks, and support channels.
- Dependency relationships with other services, databases, queues, or related resources.
- Metadata for standards checks: whether an owner is assigned, whether alerts exist, and whether operational documentation is present.

The catalog **does not have to** be the source of truth for every attribute. Source code can be the source of truth for service configuration; cloud APIs are the source of truth for existing resources; HR or group permission systems manage team identities. The IDP should synchronize that information and indicate reliability, source, and update timestamps to prevent the catalog from quickly becoming stale.

### 4.2. Templates and golden paths

A **template** provides a concrete starting point, such as a Java/Spring Boot project with health checks, a Dockerfile, tests, a pipeline, logging, and sample documentation.

A **golden path** has a broader scope: it is the recommended sequence of steps to accomplish a goal, for example **from requesting API creation to the first monitored deployment**. It includes the template, resource provisioning method, policy checks, deployment, and operational support.

A good golden path typically has:

- Safe, simple defaults suited to the target user group.
- Runnable documentation and examples, with behavior updated alongside template versions.
- Minimal upfront decisions; only asking users to supply information the platform cannot infer on its own.
- A valid exception path for applications with non-standard needs, accompanied by an accountable owner and risk review.

Forcing every application to use the same runtime, architecture, or pipeline even when unsuitable can reduce effectiveness. A golden path is the **easiest and best-supported path** for the scenarios it is designed for.

### 4.3. Self-service and platform contracts

Self-service means users can request, track, and use a capability through a defined interface, minimizing reliance on manual operations by the platform team. Entry points can be a portal, CLI, API, or declarations in Git.

For self-service to work reliably, an action should have a **clear contract**: input data, who is permitted to execute it, resource limits, statuses, possible errors, outputs, and how to cancel or decommission resources. For example, a database request should publish capacity plans, backup terms, permitted environments, access scope, and how to delete it when no longer needed.

## 5. End-to-end example: creating and deploying a new service

Suppose the **checkout** team needs to create the **order-api** service to expose a REST API, initially deployed to **staging** and using PostgreSQL. A golden path might proceed as follows:

1. **Discovery:** the developer selects the "HTTP service" template in the catalog/portal or CLI; reads runtime characteristics, limits, and estimated costs.
2. **Declaration:** enters the service name, owner, environment, template, and desired resource types. The platform identifies the requester and checks permissions.
3. **Policy check:** validates name uniqueness, resource creation permissions, quotas, network configuration, data policies, and required fields. Non-standard requests are rejected with reasons or routed to an approval flow.
4. **Initialization:** creates the repository from the template, sets up the pipeline, registers the catalog entry, and records task metadata/logs.
5. **Provisioning:** triggers IaC or cloud APIs to create the database, configures the workload identity, and references secrets through the secrets management system.
6. **Deployment:** runs builds, tests, policy scans, publishes the image, and deploys to staging via pipeline or GitOps.
7. **Completion:** provides the URL or internal endpoint, links to the deployment, dashboard, runbook, owner, and check results. On failure, the interface shows the failed step and remediation or retry instructions.

Here is an **illustrative example of a request structure**, not a universal syntax across all IDPs:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: ServiceRequest
metadata:
  name: order-api
spec:
  owner: team-checkout
  template: http-service
  environment: staging
  exposure: internal
  resources:
    database:
      engine: postgres
      plan: small
~~~

The platform's API/workflow layer can translate this request into multiple actions across different systems. Users do not need to declare specific cloud accounts, subnets, IAM roles, or pipelines if the platform already has rules to infer them accurately.

**The expected outcome** is not just a "created successfully" message. The service must genuinely have developable source code, a deployment target, managed resources, properly scoped access permissions, operational information, and a clear owner.

### What happens when a step fails?

A multi-system workflow can partially succeed: the repository is created, but the database is not yet provisioned. The IDP needs granular status, safely retryable tasks, a mechanism to prevent duplicate creation on resubmission (**idempotency**), and a plan for cleaning up partial resources or recovering. A multi-resource creation process should not be assumed to be an atomic transaction.

For long-running tasks, APIs typically return a **request ID** so users can track progress, view errors, and know the next action. Only report success once outputs satisfy the defined completion criteria.

## 6. Guardrails: self-service within safe boundaries

Self-service does not mean abandoning control. **Guardrails** are limits and checks built into common paths, helping developers move fast without memorizing every rule themselves.

Some examples:

| Situation | Possible guardrail | Helpful feedback |
| --- | --- | --- |
| Creating a production database | Authorized teams only; requires backups, encryption, owner tags, and data classification. | State unmet conditions and how to submit an exception request. |
| Exposing an application to the Internet | Check permissions, TLS configuration, authentication, network policies, and relevant tests. | Point directly to the configuration that needs fixing. |
| Selecting an oversized instance type | Enforce budget quotas and environment-specific allowed size lists. | Suggest an appropriate resource plan. |
| Deploying a new version | Require tests/scans, release identity, rollout conditions, and risk-based rollback. | Display the failed check step and failure cause. |
| Using secrets | Fetch via secrets manager; restrict committing secrets into repositories, images, or logs. | Show how to declare a compliant secret reference. |

Guardrails can be enforced at multiple points: input validation right at the form/API, code and configuration checks in CI, policy as code before provisioning, or admission policies in the runtime environment. **Critical controls must sit where enforcement is possible**; merely hiding a button in the portal does not protect resources when users still have direct access paths.

Recommended operating principles:

- **Least privilege:** users and workloads are granted only necessary permissions, scoped by environment and role.
- **Auditability:** every request, policy decision, approval, and resource change can be traced to the executing principal.
- **Policy as code:** rules are versioned, tested, and applied consistently across execution paths.
- **Secure defaults:** encryption, backups, logging, secret protection, and configuration checks are enabled by default according to resource type where appropriate.
- **Lifecycle management:** mechanisms exist to update, revoke, disable, or delete resources, and to identify who is responsible for costs, data, and incidents.

Guardrails should not be turned into a default manual approval chain for every action. Only requests carrying real risk or exceeding policy thresholds should require additional controls.

## 7. An IDP is an internal product, not a one-time installation project

A platform can be technically flawless yet rarely used if it solves the wrong problem or makes workflows longer than before. A **platform as a product** mindset treats developers and application teams as internal customers with specific needs.

Key product responsibilities include:

- **Needs discovery:** observe journeys for creating services, deploying, and troubleshooting; find high-impact bottlenecks rather than simply asking teams who wants another dashboard.
- **Defining user segments:** web/API, data, mobile/backend teams, or teams with special compliance requirements may need different golden paths.
- **Experience design:** APIs, CLI, portal, documentation, and error messages must be easy to use, consistent, and have working examples.
- **Service delivery:** maintain a product owner, support schedule, change management, outage notices, release notes, and platform incident response.
- **Regular feedback:** conduct interviews, observe tasks, analyze where users drop off, and prioritize improvements by impact.

Responsibility division can look like:

| Role | Typical responsibilities |
| --- | --- |
| **Platform team** | Builds APIs/workflows, templates, infrastructure integrations, documentation; operates and supports the platform. |
| **Application team** | Writes and operates business logic, chooses suitable paths, declares needs, owns their service. |
| **Security / Compliance** | Defines security controls, co-integrates policies, and tracks exceptions. |
| **SRE / Infrastructure / Cloud** | Provides runtime capabilities, infrastructure, observability, and shared reliability standards, depending on the organizational model. |

A specific organization may combine or split the roles above. What matters is a clear **responsibility interface**: what the platform commits to providing, what application teams must do, who handles platform failures, and who handles failures in the business service itself.

### The platform itself also needs to be operated

An IDP is part of the delivery chain, so if the service creation workflow or environment management system fails, multiple teams can be affected simultaneously. It needs monitoring, alerts, severity triage, incident response, backups of critical configurations, and recovery plans commensurate with the organization's dependency on it.

APIs, templates, and golden paths should have **versioning and a compatibility strategy**. Changing a shared template does not automatically update hundreds of existing services; the platform team needs upgrade guides, compatibility checks, and a way to track which services are using outdated versions.

## 8. Measuring developer experience and platform effectiveness

Measuring an IDP solely by the number of templates, APIs, or portal visits easily leads to optimizing the wrong things. Combine **task efficiency**, **actual adoption**, **subjective experience**, **reliability**, and **operational efficiency**.

| Metric | Interpretation / measurement suggestion | Notes |
| --- | --- | --- |
| **Time to first deployment** | Time from starting service creation until the first deployment meets criteria in the target environment. | Clearly define the environment and completion criteria; compare across the same application type. |
| **Self-service completion rate** | Valid completed self-service requests / total started or submitted requests, depending on definition. | Distinguish user abandonment from workflow errors. |
| **Provisioning lead time** | Time from a valid resource request until the resource is ready for use. | Separate approval wait time, system queue time, and execution time. |
| **Golden-path adoption** | Percentage of eligible services or teams using the supported golden path. | Exclude out-of-scope cases from the denominator. |
| **Developer satisfaction** | Short surveys: are tasks easy to complete, is documentation clear, do they feel autonomous? | Combine with interviews and direct observation; avoid looking only at averages. |
| **Platform reliability** | Operation success rate, API/workflow latency, incident count, and recovery time. | Set targets according to criticality and operating conditions. |
| **Ticket / manual handoff reduction** | Number of common tasks still requiring manual handling by the platform team. | Do not reduce tickets by pushing ambiguous responsibilities onto application teams. |
| **Cost / resource hygiene** | Ownerless, expired, or idle resources; ability to attribute costs to teams. | Optimize within required performance and reliability boundaries. |

Software delivery metrics such as **lead time for changes**, **deployment frequency**, **change failure rate**, and **time to restore service** can provide additional context. However, they reflect many factors of product teams, architecture, and processes, so not every change can be attributed directly to the IDP.

Example of framing an improvement hypothesis:

> Within the pilot group using the golden path to create an HTTP service, reduce the median time from request creation to the first staging deployment while maintaining deployment success rate and user satisfaction.

Collect a **baseline before changes**, segment by application type, team size, and environment, track distributions rather than only averages, and check qualitative feedback to understand why metrics changed. Do not use metrics as an individual developer leaderboard.

## 9. Where to start designing an IDP?

A sensible rollout roadmap prioritizes real problems and measurable value:

**Phase 1 — Understand current journeys.** Pick a few repetitive tasks such as creating a microservice, provisioning a test database, deploying to staging, or finding a service owner. Observe each step, wait times, common errors, and risk levels. Validate major pain points with development teams.

**Phase 2 — Build the smallest useful golden path.** Choose one common service type. Standardize the repository template, CI/CD, basic permissions, catalog entry, environment, and minimal observability. Deliver a self-service experience with real outcomes, possibly via CLI or workflow before investing in a full portal.

**Phase 3 — Pilot with real teams.** Have a few product teams use the standard path for real requests, record friction points, and verify guardrail accuracy. Define how support, bug fixes, and exceptions are handled.

**Phase 4 — Standardize contracts and operations.** Stabilize APIs, template versioning, ownership, telemetry, auditing, workflow status, idempotency, and resource lifecycle management. Eliminate manual steps causing recurring bottlenecks.

**Phase 5 — Expand based on demand.** Add workload types, environments, databases, service catalog depth, scorecards, or portal features when usage data shows they deliver value. Reassess platform operating costs and the fitness of each golden path.

The pragmatic principle is to **start from user journeys, then select tools**. There is no single architecture or product suite right for every organizational scale.

## 10. Common pitfalls

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Building a portal before defining self-service tasks | Nice portal, yet users still must submit tickets after clicking a button. | Design the experience from request to usable outcome. |
| Treating the IDP as an off-the-shelf tool to buy or install once | Integrations, permissions, data, and support are left incomplete. | Assign a product owner and long-term operational accountability. |
| Creating too many nearly identical templates | Hard for users to choose, hard to update consistently. | Base on workload types and real needs; establish a lifecycle strategy. |
| Completely hiding underlying system errors | Users do not know which step failed or who to contact. | Surface step status, relevant logs, request IDs, and remediation guidance. |
| Requiring manual approval for everything | Bottlenecks remain unresolved. | Automatically validate standard conditions; only escalate risky exceptions for approval. |
| Granting direct access bypassing platform policies | Non-compliant resources can be created. | Enforce protections at infrastructure APIs, IAM, CI, or admission points where enforcement is effective. |
| Missing owners or resource deletion plans | Rising costs, orphaned resources, and data risks. | Enforce owners, tags, expiration, reclamation rules, and deletion workflows. |
| Measuring only usage volume | No insight into whether users save time. | Measure task completion, speed, reliability, and actual user experience. |

## 11. When does an organization not yet need a large IDP?

If there are very few services, a small team already understands the infrastructure well, and release processes are simple, building a complex control plane or portal may cost more effort than the value it delivers. In that case, **good templates, standard pipelines, clear documentation, and appropriate cloud permissions** may be enough.

Signs that deeper investment is warranted include multiple teams repeatedly duplicating the same work, slow provisioning requests, hard-to-govern variations in deployment configurations, difficulty finding owners, or platform support costs scaling linearly with service count. Investment should grow with actual complexity and demand, not with the number of trending tools.

## 12. Checking IDP maturity

Try answering a few questions for **a specific journey**, such as "create and deploy an HTTP service to staging":

1. Do target users know where to start and which golden path applies?
2. Can they complete most of the task via documented API/CLI/portal or workflows?
3. Does the outcome include the repository, deployment configuration, owner, resources, and minimal observability?
4. Are access, security, quota, and audit policies enforced consistently?
5. If a request fails, do they see clear status, cause, and a support path?
6. Does the platform team take responsibility for operating, collecting feedback on, and versioning that capability?
7. Can the organization measure completion time, success rate, and user satisfaction?

If many answers are still "no," those are concrete items for improving the platform experience. There is no need to wait until every component is complete before putting a useful golden path into practice.

## 13. Key takeaways

- **An IDP is an internal product** enabling developers to self-serve development, provisioning, deployment, and operational tasks under shared standards.
- **Golden paths** provide recommended end-to-end workflows; **templates** are part of those paths; **service catalogs** support discovery and service information management.
- **Platform APIs and workflows** connect developer experience with CI/CD, IaC, cloud, and runtimes; **guardrails** protect permission, security, reliability, and cost requirements.
- **Platform Engineering** builds, operates, and improves the IDP based on real user needs; experience quality matters as much as technical quality.
- **Success** is evaluated by task completion, autonomy, speed, reliability, and developer satisfaction—not simply by the number of tools installed.

**Self-review question:** If your team takes three days to create a new service, which steps should become self-service? Which steps need guardrails or approvals? What would you measure to verify that the new golden path is genuinely better?
