# Fragmentation of Information, Ownership, and Development Tools

## Learning Objectives

After this lesson, you will be able to:

- Identify three common types of fragmentation in an engineering organization: **software information**, **ownership/accountability**, and **development tools**.
- Explain why having Git, CI/CD, monitoring, and a wiki does not guarantee developers can find what they need when they need it.
- Distinguish **service owner** from code author, on-call responder, and system access administrator.
- Describe the roles of **Backstage Software Catalog**, **Software Templates**, **TechDocs**, plugins, and integrations in building a developer portal.
- Propose how to organize metadata, maintain data freshness, and define evaluation metrics for a self-service portal.

## 1. An Organization with Many Tools Can Still Lack a Starting Point

Suppose a company has multiple development teams and dozens of services. Source code lives in Git, pipelines run in a CI system, applications deploy to Kubernetes, logs are stored in an observability platform, dashboards reside elsewhere, and documentation is written in wikis and repositories. Each tool handles its own part well, yet no single tool fully answers the question:

> "What does this service do, who is responsible for it, which systems does it relate to, where is its documentation, and where do I go to take the next step?"

Example: At 9:00 AM, an alert fires for a payment error. The on-call engineer knows the deployment name `checkout-api`, but the dashboard does not indicate the repository. The repository has many contributors, yet it is unclear which team currently owns the service. The incident runbook sits on a renamed wiki page; the pipeline URL is buried in an old chat thread. The team's first task becomes **hunting down information** before they can **resolve the incident**.

This is the problem an *internal developer portal* like **Backstage** addresses: creating a consistent entry point for developers to discover software, understand accountability, locate docs, and navigate to tools or self-service workflows. Backstage does not automatically fix broken engineering processes; its effectiveness depends on data, integrations, and how the organization maintains them.

## 2. Three Types of Fragmentation to Solve

### 2.1. Information Fragmentation: Knowing Data Exists but Not Where to Find It

Critical information often appears across many places in inconsistent formats:

| Developer Question | Common Sources | Pain Point Without Connection |
| --- | --- | --- |
| What is this service used for? | README, wiki, architecture docs | Conflicting or outdated descriptions |
| Where are the source code and APIs? | Git, API gateway, OpenAPI | Hard to map deployment names to repository names |
| Which version is currently running? | CI/CD, deployment environments | Must know the exact project, cluster, or namespace |
| What is the operational health? | Logs, metrics, tracing, alerts | Must manually piece together links without service context |
| How to make changes safely? | Runbooks, policies, incident history | Scattered procedures and difficulty identifying the latest version |

The core problem is not just the volume of documentation. It is also the lack of a **shared identifier** for the same software entity. A service might be named `checkout-api` in source code, `payment-gateway` on dashboards, and `checkout-service` in docs. Without a mapping convention, users must deduce on their own that these names refer to the same thing.

A useful portal needs an entity directory, sufficiently reliable metadata, and links pointing back to authoritative sources. **The portal is the discovery point; Git repositories, CI/CD, and observability systems can remain the systems of record** for each type of information.

### 2.2. Ownership Fragmentation: "Who Is Responsible?" Has No Clear Answer

A repository has a creator, pull request reviewers, access administrators, and an operations team. Those roles can differ from the **team with long-term accountability for the service**.

Distinguish these concepts:

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Service owner** | Who is accountable for the lifecycle, quality, and maintenance of the service? | `team-checkout` |
| **Code maintainer/reviewer** | Who regularly maintains code and reviews changes? | Reviewer group configured in the repository |
| **On-call responder** | Who is currently on rotation to respond to incidents right now? | Person on duty in the on-call schedule |
| **Access administrator** | Who has authority to grant or revoke tool permissions? | Platform or security administrator |
| **Business stakeholder** | Who represents business needs and priorities? | Payments product owner |

Without a defined owner, questions like "who approves upgrades?", "who updates the runbook?", or "who responds to a security vulnerability?" get bounced across multiple teams. Accountability breaks down easily during staff turnover or when a project transitions from build phase to operations.

The `spec.owner` metadata in the Backstage Software Catalog represents the **declared organizational ownership relationship**. It supports discovery and responsibility routing, but **does not grant permissions itself**, nor does it replace RBAC, on-call schedules, or approval workflows. Identity management and authorization must be designed separately for the portal and integrated systems.

### 2.3. Tooling Fragmentation: A Single Task Requires Multiple Interfaces

A service's lifecycle typically passes through:

```mermaid
flowchart LR
    A[Project initialization] --> B[Coding and review]
    B --> C[Build and test]
    C --> D[Deployment]
    D --> E[Observability and incident response]
    E --> F[Documentation updates]
    F --> B
```

Each step may belong to a separate system with its own accounts, naming schemes, permission models, and navigation. Newcomers must learn not only how to use each tool, but also **how to locate the right resource inside each tool**. When different teams write their own scripts and guides, the same task—such as creating a new service—can yield widely varying results.

The consequences are constant *context switching*, repetitive manual processes, higher risk of skipping security steps, and difficulty upholding shared engineering standards. The goal of a developer portal is to establish a unified starting point, connect tools, and automate selected workflows. It is not necessary to bring every feature of every tool into the portal.

## 3. Impact on Day-to-Day Work

All three forms of fragmentation often appear together, turning a small task into multiple rounds of searching and confirmation.

| Scenario | When Information Is Fragmented | Desired Outcome |
| --- | --- | --- |
| New engineer onboarding to a service | Ask colleagues to locate repos, dashboards, environments, and runbooks | Open the service page, read description, owner, docs, and relevant links |
| Receiving a production alert | Unclear which service and team correspond to the deployment name | Navigate from the service entity to owning team, dashboards, and runbook |
| Creating a new API | Copy an old project manually, set up CI and docs by hand | Pick an agreed template, enter parameters, receive initial project structure |
| Assessing an architectural change | Unclear which dependent services or APIs are affected | Look up declared relationships among entities |
| Auditing engineering standards | No consistent list of services or owner/lifecycle data | Filter the catalog by team, service type, and lifecycle stage |

Observable costs include time spent finding the right person, time to onboard new developers, manual steps to create a service, incident response time, and number of unowned components. Avoid assuming fixed improvement percentages upfront: measure your organization's own baseline before rollout.

## 4. Root Causes Go Beyond Simply Lacking a New Tool

Common root causes fall into four categories:

1. **Lack of a unified software model.** No standard registry exists for services, websites, libraries, APIs, systems, and teams; each tool uses a different identifier.
2. **Lack of accountability for metadata maintenance.** Details exist at project creation time, but nobody updates them when a repo is renamed, a system is retired, or ownership shifts.
3. **Tools adopted for isolated local needs.** Teams pick separate CI, dashboards, wikis, or scripts without a connected user experience.
4. **Unstandardized self-service workflows.** Project creation, service registration, resource provisioning, or documentation publishing depend on experienced individuals and manual steps.

A static page of links can reduce initial lookup time, but it fails to address these root causes without an entity model, data maintenance mechanisms, and clear coordination processes.

## 5. Which Parts of the Problem Does Backstage Solve?

Backstage is a platform for building a **developer portal**. Within the `DEVOPS_BACKSTAGE` module, the portal is envisioned as a self-service experience combining the following capabilities:

| Capability | Role in Addressing the Problem | Conditions to Be Effective |
| --- | --- | --- |
| **Software Catalog** | Model, search, and link software entities, groups, systems, and APIs | Reliable metadata, identifiers, and maintenance processes |
| **Ownership metadata** | Display who is accountable, lifecycle status, component type, and relationships | Teams/Groups are well-defined and updated upon org changes |
| **Software Templates** | Provide flows to scaffold, configure, and register projects from templates | Templates reflect maintained standards and have proper permissions |
| **TechDocs** | Bring technical documentation into the same context as the software entity | Documentation content has owners and is published via a proper workflow |
| **Plugins and DevOps integrations** | Surface or link Git, CI/CD, deployment, monitoring, and other tool status | Integrations have configuration, authorization, and clear error handling |
| **Identity and security** | Authenticate users, enforce access policies, and control actions | Suitable identity model, authorization, and secrets management |

A conceptual connection model:

```mermaid
flowchart TB
    Dev[Developer] --> Portal[Backstage Developer Portal]
    Portal --> Catalog[Software Catalog]
    Portal --> Templates[Software Templates]
    Portal --> TechDocs[TechDocs]
    Portal --> Plugins[Plugins and integrations]
    Repo[Repositories and metadata] --> Catalog
    Repo --> TechDocs
    Templates --> Repo
    Plugins --> Tools[Git, CI/CD, deployment, observability]
    Catalog --- Groups[Owning groups and software relations]
```

The diagram shows typical roles rather than a mandatory data flow for every installation. For instance, templates can create repositories and register entities, while TechDocs documentation might be built in a separate pipeline depending on deployment architecture.

### 5.1. Software Catalog: A Contextual Map of Services

The Catalog helps answer "what exists?", "who owns it?", and "how are things related?". Common entity kinds include:

- `Component`: A software piece such as a backend service, website, or library.
- `API`: An interface provided or consumed by a software component.
- `System`: A group of components working together to perform a larger function.
- `Domain`: A business or technical boundary used to group systems.
- `Group` and `User`: Teams and individuals in the organization, used to display accountability relationships.
- `Resource`: Infrastructure resources such as databases or queues, when the organization chooses to model them.

Not every entity needs every relationship declared upfront. Choose the minimum manageable data and expand only when there is a clear lookup need.

### 5.2. Software Templates: Standardizing Repetitive Actions

A template can guide users to enter a project name, owning team, and required parameters, then generate repository structure or execute configured automation steps. The value lies in a **repeatable process**, such as generating test configurations, metadata files, and starter doc skeletons together.

However, templates do not automatically bring legacy services into consistency; a separate strategy is needed to onboard existing services and maintain templates as standards evolve.

### 5.3. TechDocs and Plugins: Information Living Alongside the Entity

TechDocs lets users read technical guides within the context of a component page. A plugin can add pipeline status or links to the corresponding observability system. Both capabilities deliver value when links between documentation, dashboards, and entities are **accurate and maintained**. If links are broken or metadata is wrong, presenting them in a polished UI does not fix the underlying problem.

## 6. Example: Defining Ownership for `checkout-api`

Suppose the organization agrees that `team-checkout` has long-term responsibility for the `checkout-api` service. In Backstage, a component can be described with declarative metadata as follows:

```yaml
# catalog-info.yaml in the checkout-api repository (illustrative example)
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  title: Checkout API
  description: Service handling the order payment flow
  tags:
    - java
    - spring-boot
spec:
  type: service
  lifecycle: production
  owner: group:default/team-checkout
  system: checkout
```

Field meanings:

| Field | Meaning | Notes |
| --- | --- | --- |
| `kind: Component` | Identifies this as a software component | Entity kind should match the purpose |
| `metadata.name` | Stable identifier of the component in the catalog | Follow naming conventions and avoid duplicates |
| `spec.type: service` | Classifies the component as a service | Type values are conventions maintained by the organization |
| `spec.lifecycle: production` | Indicates the declared lifecycle stage | Must be updated when reality changes |
| `spec.owner` | References the accountable Group | That Group must be registered/synced for useful navigation |
| `spec.system` | Associates the component with a business/technical system | The `checkout` system needs a matching definition |

A corresponding Group entity can be declared or ingested into the catalog via an org sync mechanism:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-checkout
spec:
  type: team
  profile:
    displayName: Checkout Team
  children: []
```

This example only illustrates the **metadata model**; to appear in the portal, entities must be registered or ingested via a provider and processed successfully by Backstage. The `default` value is the namespace used in the example; real environments may follow different namespace conventions. The `system: checkout` field should also align with a matching System entity. Never store tokens, passwords, or secrets in catalog files.

Once the `checkout-api` page has its owner and links fully configured, users can start from the service name to see the responsible team, find source code, technical documentation, dashboards, or pipelines. Backstage serves as the **context hub**; modifying code, deploying, or handling alerts still follows the permissions and procedures of the respective tools.

## 7. Designing a Maintainable "Source of Truth"

The phrase *single source of truth* is often misunderstood to mean all data must be copied into one central database. For a developer portal, a more practical approach is **a single discovery point with multiple authoritative sources**:

- Repositories or catalog providers can be the authoritative source for service identifiers, metadata, and links.
- HR/identity systems or org directories can be the authoritative source for teams and members.
- CI/CD systems are the authoritative source for build and deployment status.
- Monitoring systems are the authoritative source for metrics, logs, and alerts.
- Documentation repositories and publishing workflows are the authoritative source for technical content.

To make these sources work together, **data ownership rules** are needed. For example: when transferring ownership, the handing-over team must update `spec.owner` in the same change workflow; when a service is decommissioned, its lifecycle status must be updated; when a dashboard moves, the service or integration owner must fix the link.

Clarify four governance questions early on:

1. Who creates a service record and who has permission to edit it?
2. Which changes require updating metadata or documentation?
3. Where is data validated automatically: schemas, owner references, links, or review workflows?
4. Who detects and cleans up stale, orphaned, or decommissioned records?

Without these rules, the catalog easily becomes yet another outdated directory. When data is maintained close to the workflows that create, modify, and retire software, quality remains sustainable.

## 8. Three Self-Service Journeys to Prioritize

### Journey A: Understanding an Existing Service

A user searches for `checkout-api` in the catalog, verifies its description and lifecycle, opens the owning team's page, reads TechDocs, and then navigates to the related repository or dashboard. This journey tests search quality, metadata accuracy, and cross-tool links.

**Success criteria:** An engineer unfamiliar with the project can identify the right accountable team and find primary documentation without asking across multiple chat channels.

### Journey B: Creating a New Service According to Organizational Standards

A user selects the appropriate Software Template and enters the service name, owner, and required parameters. The automated workflow scaffolds the project; the registration step adds the component to the catalog; starter docs outline testing, deployment, and documentation steps.

**Success criteria:** The new project has a clear identifier and owner, contains standard baseline components, and the user knows the next steps to bring it into operation. Sensitive actions must still obey designed access permissions and approvals.

### Journey C: Responding to an Incident

From a service name appearing in an alert, the on-call engineer opens the catalog to verify the system and owner, accesses the dashboard or runbook, and switches to the observability tool to investigate. When data is reliable, finding people and docs depends less on personal memory.

**Success criteria:** Information on the service page points to the right contacts and authoritative operational sources; all incident remediation changes are executed through authoritative systems.

## 9. How to Start Implementing to Solve the Right Needs

A Backstage adoption program can start narrow and expand:

| Phase | Actions to Take | Verifiable Outcome |
| --- | --- | --- |
| **Discovery** | List the most time-consuming questions; pick a representative group of services | Documented current journeys, bottlenecks, and baseline measurements |
| **Standardize metadata** | Agree on naming, type, lifecycle, owner, and reference rules | Pilot services have catalog records and reachable owners |
| **Connect docs/tools** | Add repository links, TechDocs, CI/CD, and dashboards based on priority needs | Users can complete the service-discovery journey |
| **Add self-service** | Build one Software Template for a common project-creation case | New projects are created consistently and registered in the catalog |
| **Operate and scale** | Audit stale data, enforce permissions, track usage and feedback | Information quality holds steady as service count grows |

Do not start by integrating every tool just because a plugin exists. Every integration must answer a specific user question and have an operational owner. For example, if the biggest pain point is not being able to find owners, standardizing ownership and the catalog delivers value before investing in a complex deployment dashboard.

**Security aspect:** The portal brings together valuable links and actions, so it needs proper authentication, access controls, sensitive data handling, and authorization for automated actions. Never assume that someone who can view a catalog record also has permission to deploy or read secrets for that service.

## 10. Measuring Effectiveness with Practical Metrics

Increasing the number of plugins or service pages does not prove a better experience. Measure both **data coverage** and **task completion**.

| Metric | Suggested Definition | What to Watch Out For |
| --- | --- | --- |
| Percentage of services with valid owner | Managed services with a resolvable owner / total services in scope | Define the authoritative service list clearly to avoid a flawed denominator |
| Percentage of up-to-date metadata | Records reviewed and verified in cycle / total records in scope | "Field populated" does not equal "accurate data" |
| Time to find owner and runbook | Time for participants to complete a sample lookup exercise | Measure the same task before and after changes |
| Time to initialize a service | From workflow start to having a standard initial repository/structure | Distinguish skeleton creation time from production readiness time |
| Template adoption rate | New services created via templates / total new services of the same type | Also track how many required manual fixes afterward |
| Journey success rate | Percentage of users who find information or complete self-service tasks | Combine practical observation with user feedback |

For example, if a team has 20 services in a pilot scope and 15 have valid owners, owner coverage is `15 / 20 = 75%`. This is only an **illustrative calculation**, not data on Backstage's effectiveness. The next step is identifying the five missing records and why owners could not be assigned, rather than merely reporting the percentage.

## 11. Common Misconceptions and Mistakes

| Misconception | Accurate Understanding |
| --- | --- |
| "Installing Backstage immediately gives a complete map of the system." | The Catalog requires declared, ingested, or synced data; quality depends on sources and operational processes. |
| "`spec.owner` tells you who is on call or who has production access." | Owner represents declared accountability; on-call schedules and access permissions are separate concepts. |
| "More plugins are always better." | Only integrate when it solves a specific journey; plugins also require maintenance, configuration, and access control. |
| "Metadata only needs to be registered once." | Services change continuously; updates are required when owners, lifecycles, dependencies, or links change. |
| "The portal replaces Git, CI/CD, monitoring, and source docs." | The portal primarily organizes experience, navigation, and connections; many actions and authoritative data stay in specialized tools. |
| "Templates guarantee every project stays standard forever." | Templates standardize at creation time; ongoing lifecycle, updates, and compliance still need separate processes. |

## 12. Applied Exercise: Designing a Starting Point for a Service

Choose a hypothetical service or one permitted in your learning environment. Complete the following table:

| Discovery Question | Details to Fill In |
| --- | --- |
| What is the service's canonical name? | Stable name in the catalog and any aliases currently in use |
| Who owns the service? | Group name, point of contact for metadata updates, and handover rules |
| Which system does the service belong to? | System name and key relationships to represent |
| Where does a newcomer start? | Catalog page, overview docs, repository, and local run guide |
| What to open during an incident? | Runbook, dashboards, log/tracing location, and on-call schedule if any |
| How to create a similar service? | Template or existing steps that need standardization |
| Which data could go stale? | Owner, lifecycle, doc paths, dashboards, system status |

From those findings, sketch a minimal catalog page for the service and choose **one journey** to improve first. Set a measurable criterion, such as: "A new engineer finds the owner and runbook in a lookup test without asking colleagues." Then specify who is responsible for keeping each piece of information updated.

## 13. Key Takeaways

Fragmentation costs organizations effort in **finding accurate information, identifying the right people, and navigating across tools**. The Software Catalog models entities and ownership; TechDocs brings documentation into service context; Software Templates standardize repetitive initialization steps; plugins connect needed DevOps systems. For a portal to remain useful long term, the organization also needs metadata conventions, data maintenance processes, appropriate identity and authorization, and metrics reflecting developers' actual work.

This knowledge forms the foundation for learning how to build the Software Catalog, develop plugins, integrate DevOps tools, manage identity, and deploy Backstage securely in the `DEVOPS_BACKSTAGE` module.
