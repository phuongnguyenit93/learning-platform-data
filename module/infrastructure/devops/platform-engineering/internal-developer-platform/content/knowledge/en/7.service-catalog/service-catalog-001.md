# The Role of the Software Catalog in Discovery and System Comprehension

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a software catalog is and why it is a foundational component of an **Internal Developer Platform (IDP)**.
2. Use the catalog to answer three groups of questions: **where to find something**, **how the system works**, and **whom to contact or what action to take**.
3. Distinguish a software catalog from a service registry, a CMDB, a source code repository, and a documentation portal.
4. Identify the entity types, relationships, and metadata needed for a useful, trustworthy catalog.
5. Describe how to integrate the catalog into development, operations, and developer experience measurement workflows.

## 1. The Problem: Many Services, No Shared Map

An organization has hundreds of repositories, Kubernetes workloads, APIs, databases, pipelines, and dashboards. Data about them is often scattered across Git, wikis, CI/CD systems, monitoring tools, cloud infrastructure, and team members' heads.

When taking on a request, developers often have to find the answers themselves:

- Which service handles this feature? Does the repository name match the running service name?
- Who owns the service? Whom do I contact during an incident or when an API contract needs to change?
- Which business system does the service belong to, and which APIs or resources does it depend on?
- Where are the architecture documentation, runbook, dashboard, and deployment pipeline?
- Is the service experimental, in production, or deprecated?

If every question leads to asking colleagues, checking multiple tools, or reading source code from scratch, the cost of understanding the system grows with the number of services and teams. This becomes especially acute during onboarding, incident response, system changes, or ownership handovers.

A **software catalog** solves this problem by providing **a unified lookup point for software components, metadata, and the relationships between them**. The catalog helps people and tools find the right entity, understand its context, and navigate to the corresponding tool to take action.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the catalog is part of the mindset of **designing the IDP as an internal product**: developers need to discover services on their own, create new services, request resources, and deploy along standard golden paths with clear guardrails. The catalog is the information foundation that makes those self-service capabilities easier to find, easier to use, and safer.

## 2. What Is a Software Catalog?

A software catalog is a **structured directory** of the software entities an organization needs to manage and discover. Each entity has a stable identity, kind/type, description, owner, lifecycle state, operational links, and relationships to other entities.

A catalog should not be understood merely as a list of service names. A valuable record puts a service in context: which system it serves, which APIs it provides, which resources it uses, who is accountable, and where to find evidence.

| Concept | Question It Answers | Typical Role |
|---|---|---|
| **Software catalog** | What components exist, who owns them, and how are they related? | Looking up entities, links, and technical context |
| **Service registry / service discovery** | Which instances/endpoints are currently available for an application to call? | Discovering service addresses at runtime; usually updated from runtime state |
| **CMDB / asset inventory** | What assets or configuration items exist, and what are their management relationships? | Asset inventory, change control, supporting IT operations |
| **Source code repository (Git)** | Where are the source code and change history? | Codebase, versioning, reviews; does not express the full topology by itself |
| **Documentation portal (wiki/docs)** | Where are processes, designs, and guides written? | Explanatory content; often lacks standardized entity and relationship models |

These systems **complement** one another. A catalog typically displays links to Git, dashboards, the CMDB, documentation, pipelines, and runtime tools; it does not need to duplicate all data from those sources.

### Software Catalog and Service Catalog in an IDP

The two terms are sometimes used interchangeably, but they can have different emphases:

- A **software catalog** maps what the organization builds and operates: components, APIs, systems, resources, teams, and dependencies.
- A **platform service catalog** describes the capabilities the platform offers to users: creating a service from a template, provisioning a database, creating an environment, requesting access, or configuring a pipeline.

In a complete IDP, users can **find an existing service** in the software catalog, or **choose a self-service capability** to create a new service. Once created, the new service should be registered into the software catalog through an automated flow.

## 3. Three Core Values: Discovery, Comprehension, and Navigation

| Need | User's Question | What the Catalog Must Provide |
|---|---|---|
| **Discoverability** | "Which service handles orders?" | Name, description, keywords, business domain, filters, provided APIs |
| **Comprehension** | "What is this service, what does it depend on, and who is affected by it?" | System, owner, lifecycle, dependencies, relationship diagram, docs, runbook |
| **Navigation** | "Where do I deploy, investigate errors, or request a change?" | Links to repository, CI/CD, dashboard, runbook, API spec, IDP workflows |

### 3.1. Discovery: From Technical Names to Business Purpose

A new developer might know the business term "checkout" without knowing the repository is named `order-command-svc`. A good catalog allows searching by **description, fuzzy name, tag, business system, owning team, or API**. The search experience typically includes:

- Results matching name and description; supporting related keywords, aliases, or business terms if configured.
- Filters by entity kind, team, domain/system, lifecycle, environment, or technology.
- Results with brief context: what the entity does, who owns it, and its current lifecycle stage.
- Detail pages with clear paths to related documentation and tools.

For example, searching for "payment" can lead to the commerce system, the checkout API, the transaction processing service, and the responsible team. Searchability depends heavily on **description quality and metadata conventions**, not just the search engine itself.

### 3.2. System Comprehension: Turning a List into a Relationship Map

A catalog should represent the system as an **entity graph**: a system contains multiple components, components provide/consume APIs, depend on other components or resources, and are owned by a group.

~~~mermaid
flowchart LR
    D[Developer] -->|Search| C[Software catalog]
    C --> S[System: Commerce]
    S --> A[Component: checkout-api]
    A -->|dependsOn| P[Component: pricing-api]
    A -->|dependsOn| R[Resource: orders-db]
    A -->|providesApi| API[API: checkout]
    A -->|ownedBy| T[Team: checkout-team]
    A -->|links| O[Docs / Runbook / CI-CD / Dashboard]
~~~

This diagram is a simplified example. In practice, relationships can be declared in metadata, inferred from integrated sources, or aggregated from multiple systems. They must be verified, especially when used for impact analysis.

**Operational scenario:** A dashboard alerts that the HTTP 5xx error rate is rising on `checkout-api`. From the component page in the catalog, the on-call engineer can:

1. Identify the owning team and on-call contact channel.
2. Open the runbook, dashboard, and logs linked to the component.
3. Inspect dependencies such as `pricing-api` and `orders-db` to narrow down the root cause.
4. Find APIs provided by the component and recorded consumers to estimate the blast radius.
5. Open the associated repository and pipeline to review recent changes or execute a rollback through an authorized process.

The catalog helps shorten the time to **locate information and accountable owners**. It does not guarantee by itself that all dependencies have been declared or that every link is still accurate.

### 3.3. Navigation: The Entry Point of the IDP Experience

From a service page, a developer can navigate to:

- **Create new:** standard platform-approved templates (golden paths) that automatically create the repository, CI/CD, and catalog descriptor.
- **Change:** pull requests, API contract docs, review workflows, and migration guides.
- **Deploy:** deployment pipelines or workflows per environment; policy and access checks.
- **Operate:** logs, traces, metrics, alerts, SLOs, runbooks, and support channels.
- **Provision resources:** workflows to request a database, queue, secret, or environment within platform guardrails.

The catalog **is only a navigation hub and context source**; granting permissions or executing deployments must still be controlled by authoritative identity, policy, and workflow systems. Seeing an action button does not implicitly grant permission to execute that action.

## 4. The Data Model That Makes a Catalog Valuable

The model can vary across products. For example, Backstage models entities such as Component, API, Resource, System, Domain, Group, and User. The core value lies in **each entity having a clear identity and semantic relationships**, independent of the tool name.

| Entity | Meaning | Example |
|---|---|---|
| **Component** | An independently developed/deployed software unit or one with a distinct technical responsibility | `checkout-api`, `pricing-worker` |
| **API** | A communication contract that is provided or consumed | `checkout-public-api` |
| **Resource** | An infrastructure resource used by software | `orders-db`, `payment-queue` |
| **System** | A collection of components/resources forming a larger capability | `commerce` |
| **Domain** | A business or technical scope encompassing multiple systems | `retail` |
| **Group / User** | A team or individual assigned an ownership role | `checkout-team` |
| **Template** | A blueprint for creating a new component via self-service | `nodejs-service-template` |

Common relationships:

- **partOf / hasPart:** which system a component belongs to.
- **ownedBy / ownerOf:** who is responsible for maintaining metadata, supporting changes, and handling incidents.
- **providesApi / apiProvidedBy; consumesApi / apiConsumedBy:** contract boundaries between systems.
- **dependsOn / dependencyOf:** which components or resources a component depends on.

Distinguish the **owner** from the "most recent committer." The owner is an organizationally confirmed point of accountability, ideally a stable team/group. Beyond the primary owner, an organization can maintain other roles such as security reviewer, on-call responder, or business contact.

### Minimum Metadata Set for a Component

| Field | Why Is It Needed? | Recommended Quality Rule |
|---|---|---|
| Stable ID, kind, namespace | Avoid confusing two entities with the same name | Unique per kind/namespace; standardized casing and characters |
| Display name, description, keywords | Enable searching by purpose rather than just code name | Clearly describes what the component does |
| Owner | Users know whom to ask | References a real group; do not leave owner as "unknown" long-term |
| System/domain | Places the component in context | References a valid system; have a rule for unclassified items |
| Lifecycle | Distinguishes experimental, production, deprecated | Values come from a standardized vocabulary |
| Repository and documentation | Navigates to evidence and guides | Valid URLs, checked periodically |
| Runbook, dashboard, pipeline | Supports incident response and deployment | Required based on criticality, e.g., production services |
| APIs and dependencies | Understand relationships and impact analysis | Relationships have provenance and are kept updated |
| Sync timestamp/source | Assess trustworthiness | Display source and freshness appropriate to each field |

Not every organization needs all metadata from day one. Start with **a small set of fields that are accurate and genuinely used**, then add fields driven by real user questions.

## 5. Example Entity Declarations Using the Backstage Model

The example below illustrates how a catalog can model a system, a component, and the API that the component provides. This is sample data; group names, links, and dependencies must be replaced with real data in practice.

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce
  description: System serving the order placement journey
spec:
  owner: group:default/commerce-team
---
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  description: Validates shopping cart and creates orders
  tags: [checkout, commerce]
  annotations:
    github.com/project-slug: example-org/checkout-api
  links:
    - url: https://example.org/runbooks/checkout-api
      title: Checkout Runbook
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  providesApis:
    - checkout-public-api
  dependsOn:
    - component:default/pricing-api
    - resource:default/orders-db
---
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: checkout-public-api
  description: Public API contract for checkout
spec:
  type: openapi
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  definition:
    $text: https://example.org/openapi/checkout.yaml
~~~

When ingesting compatible declarations, the catalog can build entity pages and relationships:

- Component **checkout-api** belongs to system **commerce**, with owner **checkout-team**.
- The component provides **checkout-public-api** and declares dependencies on **pricing-api** and **orders-db**.
- Users can open the runbook, locate source code, or follow relationships to explore other entities.

In Backstage-style entity reference syntax, a ref can include **kind:namespace/name**. Shorthand values like **commerce** or **checkout-public-api** are resolved according to the default rules of the corresponding field. Referenced entities (group, `pricing-api`, `orders-db`, etc.) must be registered or created by an integrated source for the linked pages to be complete.

**Note:** Declaring a dependency in YAML only reflects what the maintainer declared. It does not replace verification via telemetry, actual service discovery, or call-flow analysis. A dependency absent from the catalog does not mean it does not exist.

### Where Does Metadata Come From?

Two approaches are commonly combined:

**Declared alongside source code (catalog-as-code).** Descriptor files live in the repository, change via pull requests, and are reviewed alongside service changes. This fits owner, description, documentation, and relationships well understood by the development team.

**Automated synchronization (discovery / ingestion).** Integrators read information from Git, Kubernetes, cloud, IaC, CI/CD, API registries, or monitoring and map it into entities and metadata. This fits information managed by other tools that changes frequently.

In both cases, you must decide **which source is authoritative for each field**. For example, the owner can be declared and approved in Git; workload state comes from Kubernetes; on-call schedule information comes from the on-call system. If two sources conflict, precedence rules must be clear, traceable, and display the last updated timestamp.

## 6. From Raw Data to a Trustworthy Search Experience

A well-operated catalog typically follows this flow:

~~~mermaid
flowchart LR
    A[Git / IaC / Cloud / K8s / CI-CD] --> B[Ingest & sync]
    B --> C[Normalize identities & metadata]
    C --> D[Validate schema / owner / links]
    D --> E[Entity graph and search index]
    E --> F[Catalog pages / API]
    F --> G[Developer / SRE / Template / Workflow]
    G -. Report inaccurate data .-> C
~~~

### 6.1. Identity Normalization

Establish naming conventions for components, systems, namespaces, and teams. Link multiple aliases to the same entity when needed. Do not mechanically equate repository, workload, and component: one repo may contain multiple services; one service may have multiple deployments or multiple repos.

### 6.2. Quality Checks at the Source

Descriptors can be validated in CI: valid schema, existing owner, valid system, well-formed URLs, lifecycle within the allowed value set. For production services, rules requiring a runbook and dashboard can be applied. Distinguish **blocking registration errors** from **quality warnings** so adoption does not stall.

### 6.3. Contextual Search

The index should cover names, descriptions, tags, aliases, and authorized relationships. Ranking can prioritize exact name matches, followed by descriptions and tags. Filters help users narrow results by team, system, or lifecycle. On the results page, concisely displaying owner, description, and status reduces wasted clicks.

### 6.4. Refreshing and Handling Disappearing Entities

Track sync timestamps, ingestion errors, and broken links. When a repository is deleted or a workload disappears, do not delete the entity immediately if doing so loses ownership history, documentation, and relationships. Use a deprecated/archived state, a grace period, or a confirmation workflow before retiring an entity.

### 6.5. Access Control

The catalog may contain sensitive metadata about architecture, resource locations, and operational paths. Apply role-based read permissions and data classification, and keep secrets, API keys, passwords, and tokens in a dedicated secret management system. Search results, catalog APIs, and integrated plugins must enforce the same visibility policies. Actions that create resources or deploy must be separately authorized in the execution systems.

## 7. The Catalog in the Developer Journey

Consider a developer tasked with adding a promotions feature to checkout:

| Step | Catalog Interaction | Value |
|---|---|---|
| 1. Discover | Search "checkout", filter by system `commerce` | No need to know the repository name upfront |
| 2. Identify contacts | View owner and responsible group | Ask the right people when clarification is needed |
| 3. Understand boundaries | Inspect APIs, `pricing-api`, `orders-db`, and architecture docs | Know where to edit and potential impacts |
| 4. Implement | Open the appropriate repository, contributor docs, and pipeline | Reduce context switching across tools |
| 5. Operate | Open SLOs, dashboards, and runbooks during testing and deployment | Have context to evaluate changes |
| 6. Maintain knowledge | Update metadata/APIs/dependencies via PR or integration | Future teammates access up-to-date information |

When a developer needs to **create a brand-new service**, the journey can start from a standard IDP template. The scaffolding workflow creates the repository, pipeline, default policies, and catalog descriptor. The entity is then ingested and appears in search. Thus, the catalog becomes part of the **service lifecycle**, not just manual data entry after deployment.

A good experience should let developers spot incorrect metadata, know who has permission to fix it, and have a short path to contribute a fix. If they encounter stale information with no way to fix it, trust in the catalog erodes quickly.

## 8. Common Pitfalls and How to Address Them

| Pitfall | Consequence | Remedy |
|---|---|---|
| Listing only service names | Can find a name but cannot understand the system | Add owner, description, system, lifecycle, and links |
| Entering data once and abandoning it | Owner, URLs, and dependencies quickly go stale | Catalog-as-code, scheduled ingestion, stale-data alerts |
| Each system uses different naming | Duplicate entities, poor search, broken relations | Identity rules and canonical references |
| Trying to cover everything upfront | Lots of metadata but low accuracy | Start with critical services and the questions that need answers |
| Treating declared relations as real-time topology | Impact analysis may be inaccurate | Display provenance and cross-check with telemetry |
| No owner for the catalog itself | Nobody accountable for data quality and integrations | Assign a product owner/platform team, define support and SLAs |
| Treating catalog read access as production action access | Risk of privilege escalation | Separate metadata read policies from action execution policies |
| Measuring entity count while ignoring UX | Large catalog yet developers still cannot find anything | Measure task success, time to find owner, link usefulness |

## 9. Measuring Effectiveness from an IDP Product Perspective

Because the IDP is an **internal product**, metrics must reflect how well it helps developers get work done. Useful measures include:

| Metric | Practical Definition | Meaning |
|---|---|---|
| **Catalog coverage** | Registered active in-scope services / total active services identified from an independent inventory | How much of the real system does the catalog reflect? |
| **Metadata completeness** | Share of entities with owner, description, lifecycle, and required links by kind | Do users have enough info to understand and act? |
| **Data freshness** | Share of entities verified/synced within the policy window per source type | How trustworthy is the information? |
| **Time to find owner** | Median time from starting a search to identifying the accountable group | Onboarding and incident effectiveness |
| **Search task completion rate** | Share of search sessions leading to a useful entity or action, measured via tasks and user feedback | Actual search quality |
| **Broken links and unresolved refs** | Share of broken URLs or unresolvable references | Catalog integrity |
| **Adoption and satisfaction** | Active users, developer feedback, task-based surveys | Is the catalog actually helping users? |

**Coverage example:** If an independent inventory identifies 120 active production services and the catalog has 102 corresponding services, coverage is **102 / 120 = 85%**. The denominator must have clear rules: how "active service" is defined, and whether jobs/batches, shared libraries, or test environments are counted. Taking the denominator only from the catalog itself yields a flattering but meaningless percentage.

Do not use page views or entity counts as the sole KPI. High page views can mean users have to search repeatedly. Combine product telemetry with short task-based surveys, such as: "Did you identify the right owner?" or "Did the dependency info help resolve your task?"

## 10. A Pragmatic Rollout Roadmap for an Organization

A practical approach:

1. **Pick priority user groups and scenarios.** For example: new developers discovering services and SREs finding owners during incidents.
2. **Establish the core data model.** Start with Component, System, Group, API, and Resource; define identity, owner, and lifecycle.
3. **Choose sources and governance responsibilities per field.** Prefer existing data from SCM, CI/CD, or infrastructure platforms; use in-repo declarations for team-owned data.
4. **Run a pilot on a few high-need systems.** Test search, navigation, access control, metadata, and user feedback in real scenarios.
5. **Integrate into golden paths.** New services from templates automatically include descriptors, owners, pipeline links, and default docs; CI validates them.
6. **Measure quality and expand.** Track coverage, time to find owner, ingestion errors, broken refs, and task completion before rolling out org-wide.

The platform team needs someone acting as product owner for the catalog: researching user needs, designing conventions, operating data pipelines, supporting development teams, and making trade-offs between data quality, maintenance cost, and automation depth.

## 11. Hands-On Exercise

**Context:** An organization has three components: `web-checkout`, `checkout-api`, and `pricing-api`; one resource `orders-db`; and two teams `web-team` and `commerce-team`. A newcomer only knows the keyword "order placement" ("đặt hàng").

**Requirements:**

1. Propose minimum metadata so the developer finds `checkout-api` using business keywords.
2. Diagram or list the relationships showing `web-checkout` consumes an API of `checkout-api`, and `checkout-api` depends on `pricing-api` and `orders-db`.
3. Identify the links needed for an on-call engineer troubleshooting 5xx errors on `checkout-api`.
4. Explain how to verify metadata does not go stale after `checkout-api` changes owning teams.
5. Choose two metrics to verify that the catalog genuinely reduces search effort.

**Suggested Solution:** Include keywords like "order placement" and "checkout" in the `checkout-api` description, attach system `commerce`, owner `commerce-team`, lifecycle, and repo/docs links. Declare the API provided by `checkout-api` and consumed by `web-checkout`; use `dependsOn` relations for `pricing-api` and `orders-db`. The service page should include dashboard, logs, runbook, on-call, and pipeline links. Owner should have an authoritative source, CI validation, or org directory sync; measure time to find owner alongside search task completion rate.

## 12. Self-Check Questions

1. Why is a list of repositories insufficient to be considered a useful software catalog?
2. Distinguish a dependency declared in the catalog from an actual connection observed in telemetry.
3. If the owner in Git differs from the owner in the on-call system, what mechanism does the catalog need to handle it?
4. Why must a "Deploy" action displayed in the IDP still verify permissions in the CI/CD or deployment system?
5. If catalog coverage reaches 100% yet developers still spend a lot of time finding a service, what factors should you investigate?

## Conclusion

A software catalog turns a scattered collection of services, APIs, resources, and teams into a **searchable map with accountable owners and actionable links**. Its greatest value lies not in record count, but in enabling developers to find the right component, understand system relationships, and continue their work smoothly.

In an Internal Developer Platform, the catalog is the knowledge layer connecting the **service catalog, templates, self-service APIs, policies, and platform operations**. To sustain long-term value, an organization must treat metadata as product data with clear owners, authoritative sources, update lifecycles, and user experience metrics.
