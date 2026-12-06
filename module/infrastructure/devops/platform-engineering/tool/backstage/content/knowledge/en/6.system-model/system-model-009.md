# Designing Entity Granularity Aligned with Real Ownership and Lifecycles

## Learning Objectives

After this lesson in the **System Model** chapter, you will be able to:

1. Choose appropriate boundaries between Domain, System, Component, API, and Resource in the Software Catalog.
2. Determine when a piece of software or resource should be a separate entity versus merely a field, annotation, or documentation.
3. Design entities aligned with ownership accountability, rate of change, and real-world lifecycles.
4. Avoid over-modeling down to every repository, container, or cloud resource, while recognizing when a single entity bundles too many independent units.
5. Use Catalog relations to represent system structure and validate the model through an end-to-end example.

In the **DEVOPS_BACKSTAGE** module, Backstage helps developers discover services, APIs, documentation, owners, and DevOps tools from a unified portal. Experience quality depends directly on the Software Catalog model. If entities are too coarse, users cannot tell precisely which part is being referred to; if entities are too granular, the Catalog fills up with objects lacking accountable owners or independent lifecycles. This lesson focuses on choosing the right level of granularity so the Catalog reflects how the organization truly builds and operates software.

## 1. An Entity Is a Meaningful Unit for Users

In Backstage, an **entity** is an identified object in the Catalog with metadata, specifications, and relations. An entity is not just a YAML file or a line in a repository. It represents a concept that users need to search for, understand, contact, manage, or connect to engineering workflows.

A useful model must help answer concrete questions:

- Which software delivers this business function?
- Which team is accountable when changes or incidents occur?
- Which components are deployed independently?
- Which APIs are exposed for other teams to consume?
- Which infrastructure resources serve the system?
- Which docs, pipelines, dashboards, and dependencies are associated?

Entity granularity should derive from **ownership and lifecycle boundaries**, not solely from how source code or infrastructure is organized into directories.

For example, a monorepo might contain three services that are deployed, owned, and released independently. In that case, a single Component entity for the whole repository may not be granular enough. Conversely, a service running multiple containers, replicas, and pods may only need one Component representing the software; pods are runtime state managed by Kubernetes, not necessarily Catalog entities.

### Modeling Units Are Not Identical to Storage Units

| Concept | Can Be a Separate Entity? | Considerations |
| --- | --- | --- |
| Git Repository | Can contain one or more Components; not automatically a Component | Is the repository an independent unit of ownership, release, and operations? |
| Deployable service | Usually fits Component | Does it have its own owner, lifecycle, docs, and operational activities? |
| Shared library | Can be Component of type `library` | Does it have its own versions, maintainers, and consumer teams? |
| API contract | Fits API when needing discovery as a contract | Does it have consumers, versions, owner, and contract definition? |
| Shared database | Can be Resource | Does it have its own owner, identity, and dependency relations? |
| Pod or replica | Usually runtime data | Changes constantly; Kubernetes plugin is usually better than Catalog entities |
| Config file | Usually part of Component/Resource | Does it need discovery, ownership, and governance as a separate asset? |

There is no universal “one Component per repository” or “one entity per deployment” rule for every organization. Examine who is accountable, who needs to locate the object, and whether changes to it are independent from the rest.

## 2. Core Entity Kinds and Their Boundaries

The Backstage Software Catalog provides standard kinds to model different views of a system:

| Kind | Represents | Main Question |
| --- | --- | --- |
| **Domain** | A large business capability area or organizational scope | What capability areas does the organization have? |
| **System** | A collection of software and resources collaborating to deliver a capability | Which components together form a system? |
| **Component** | A software unit such as service, website, library, application, or pipeline | Which concrete software is being built and maintained? |
| **API** | Communication contract provided or consumed by components | Which interface is exposed to consumers? |
| **Resource** | Infrastructure or data resource used by software | Which resources does the software depend on? |
| **Group** | Team or organizational unit | Which team is accountable? |
| **User** | A user in the organizational model | Who is a member or contact? |

These kinds describe distinct facets. A Component does not replace an API contract; a System is not a large repository; a Resource is not every running pod; a Group represents organizational structure rather than directly granting permissions in target systems.

### Domain: Business Capability Boundary

A Domain groups Systems related to a capability area or business context. Examples: Billing, Customer Management, Fulfillment. Domains are useful when the organization wants to browse the Catalog by major responsibility areas, coordinate between product and platform teams, or view related systems serving the same capability.

Avoid creating Domains for individual services or small teams if they do not represent a meaningful capability area. Domains typically change more slowly than the Components inside them.

### System: Boundary of a Shared-Purpose System

A System is a collection of Components, APIs, and Resources collaborating to deliver a capability. For example, Billing System may consist of Invoice API, Payment Worker, Billing Web, and Invoice Database.

A System should have a clear name, description, owner, and scope so users understand its shared purpose. Components inside can still be deployed, released, or transferred independently.

Do not lump an entire department's applications into one System if they lack a shared operational purpose or clear system relationships. Nor do you need to create a System for every Component: a standalone service can still be a valid Component without needing its own System.

### Component: Software Unit with Clear Accountability

A Component is software that is built and maintained, such as:

- Standalone service like `invoice-api`.
- Background worker like `invoice-reconciliation-worker`.
- Website or frontend like `billing-portal`.
- Library shared across services like `billing-client`.
- Mobile application or pipeline meaningful in the Catalog.

A Component is appropriate as a separate entity when it has a stable identity, identifiable owner, dedicated documentation or workflows, and changes to it matter to Catalog users. Two services in the same repository can still be two Components if they have independent operational boundaries. Multiple repositories can contribute to a single Component if they belong to the same software unit as managed by the organization.

### API: Communication Contract

An API is an entity representing a contract, such as OpenAPI REST, AsyncAPI, or GraphQL schema. An API can be provided by one Component and consumed by other Components.

Create a separate API entity when a contract has consumers needing discovery, has versions or lifecycles needing management, has a distinct owner or documentation, or needs explicit linking to providers/consumers. An internal endpoint with no meaning as an independent contract can simply be documented within the Component docs.

### Resource: Resources Used by Software

A Resource represents infrastructure or data resources meaningful to software, such as databases, buckets, queues, or platform resources. Resources typically help answer “what does this service depend on?” and “who is responsible for this resource?”.

There is no need to turn every pod, container, ephemeral volume, or metric series into Resource entities. For continuously changing objects, plugins and runtime systems provide more appropriate visibility. A shared database can be a separate Resource because it has an owner, lifecycle, access policies, and multiple consumers.

### Group and User: Organizational Accountability Boundaries

Group and User represent organizational structure, typically synchronized from an IdP or HR source. Components, APIs, Systems, Domains, and Resources can reference owners. Choose a group capable of maintaining the asset and handling requests, rather than assigning an individual who may change roles.

Owner in the Catalog is accountability metadata. It does not replace Backstage permissions, repository permissions, cloud permissions, or deployment rights.

## 3. Deciding Granularity by Accountability and Lifecycle

A separate entity should be considered when one or more of these signals apply:

1. **Distinct owner:** a different team is accountable and handles changes/incidents separately from the parent object.
2. **Distinct lifecycle:** can be created, released, deprecated, handed off, or retired independently.
3. **Independent change:** can change or deploy without releasing the entire system.
4. **External consumers:** other teams need to discover and use it as an asset.
5. **Dedicated docs and operations:** has its own runbooks, SLOs, dashboards, pipelines, or guides.
6. **Relations worth displaying:** dependencies, provider/consumer links, or ownership relations add value to the Catalog graph.

These are decision signals, not strict prerequisites that must all be met. An entity can still be useful without independent deployment, such as a library with its own versions and consumers.

Conversely, keep information as a field, annotation, or documentation if:

- The value merely describes an attribute of a parent entity, without independent owner/lifecycle.
- The object is too short-lived or changes too rapidly to maintain in the Catalog.
- No users need to search for or navigate to it as a standalone asset.
- Splitting it out creates duplicate metadata without improving operational decisions.

### Decision Flow

```mermaid
flowchart TD
  START["An object to consider for the Catalog"] --> ID{"Has stable identity and standalone meaning?"}
  ID -- "No" --> FIELD["Keep as field, annotation, or documentation"]
  ID -- "Yes" --> OWNER{"Has identifiable owner and accountability?"}
  OWNER -- "No" --> REVIEW["Clarify ownership and data source first"]
  OWNER -- "Yes" --> LIFE{"Has independent lifecycle, changes, or consumers?"}
  LIFE -- "Yes" --> ENTITY["Consider separate entity, pick right kind"]
  LIFE -- "No" --> RUNTIME{"Changes rapidly at runtime?"}
  RUNTIME -- "Yes" --> PLUGIN["Put into plugin/runtime integration"]
  RUNTIME -- "No" --> FIELD
```

If an owner has not been identified yet, clarify accountability before expanding the Catalog. Entities lacking valid owners reduce the portal's value because users do not know whom to contact when data is wrong.

## 4. Example Model of a Billing System

Suppose an enterprise provides invoice issuance capabilities. A reasonable model might include:

```mermaid
flowchart TB
  D["Domain: billing"]
  D --> S["System: billing-platform"]
  S --> C1["Component: invoice-api"]
  S --> C2["Component: invoice-worker"]
  S --> C3["Component: billing-portal"]
  S --> A1["API: invoice-api"]
  S --> A2["API: customer-api"]
  S --> R1["Resource: invoice-db"]
  S --> R2["Resource: invoice-events"]
  C1 -->|"providesApi"| A1
  C1 -->|"consumesApi"| A2
  C1 -->|"dependsOn"| R1
  C2 -->|"dependsOn"| R2
  C3 -->|"consumesApi"| A1
```

The model above illustrates structure; it does not mean every relation must be declared directly on the System. Components declare APIs they provide/consume and Resources they depend on; the Catalog processes the corresponding relations. Domain and System organize assets at higher levels.

### Why Choose These Boundaries?

| Object | Kind | Reason to Separate |
| --- | --- | --- |
| Billing | Domain | Business domain spanning multiple related Systems |
| Billing Platform | System | Groups components serving invoice issuance together |
| Invoice API service | Component | Has separate deploy, owner, pipeline, and runbook |
| Invoice Worker | Component | Has separate processing schedule, scaling, and operations |
| Billing Portal | Component | Frontend with separate releases and documentation |
| Invoice API contract | API | Consumers need to inspect contract and versions |
| Customer API contract | API | Has distinct provider and consumers |
| Invoice database | Resource | Resource with distinct permissions, backups, owner, and lifecycle |
| Invoice event queue | Resource | Resource used by multiple workers or services |
| Kubernetes pod | Do not create Catalog entity in this model | Pod is a short-lived runtime instance; inspect via Kubernetes plugin |

If Invoice API and Worker are actually released as a single artifact with no separate owner or operations, consider a single Component with documentation describing internal processes. The model must reflect how teams truly share accountability rather than mechanically copying an example diagram.

## 5. Descriptor and Relation Examples

### Domain

```yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: billing
  title: Billing
  description: Invoice issuance and management capabilities
spec:
  owner: group:default/business-platform
```

Domain expresses the business area and accountable owner at the domain level.

### System

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: billing-platform
  title: Billing Platform
  description: Services and resources supporting billing workflows
spec:
  owner: group:default/team-billing
  domain: billing
```

System references Domain via `spec.domain`. The Catalog processes a `partOf` relation from System to Domain and its corresponding inverse relation.

### Component

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  title: Invoice API
  description: API for issuing and querying invoices
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
  system: billing-platform
  providesApis:
    - invoice-api
  consumesApis:
    - customer-api
  dependsOn:
    - resource:default/invoice-db
```

Component has owner, lifecycle, System, provided/consumed APIs, and dependencies. Values in `spec` are declarations; final relations are computed by the Catalog.

### API

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: invoice-api
  description: REST contract for invoicing operations
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-billing
  definition:
    $text: ./openapi.yaml
```

The API entity has its own contract and owner. The Component provides the API via `providesApis`; consumer components reference it via `consumesApis`. The contract definition can be sourced from a file in the repository using descriptor-supported referencing mechanisms.

### Resource

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: invoice-db
  description: PostgreSQL database storing invoice data
spec:
  type: database
  owner: group:default/data-platform
```

The Resource has its own identity and owner. Components declare `dependsOn` to the Resource; the inverse `dependencyOf` relation lets users see consumers. Runtime details such as engine version, connection status, or storage usage can be fetched by plugins from database management systems.

Descriptors are standalone examples. When deploying, ensure entities are registered, references match accurately, and contract files actually exist.

## 6. Choosing Lifecycle Based on Real Lifecycles

Lifecycle is how the organization classifies the existence stage of an entity. Backstage does not enforce a single business state set for all organizations; values are usually standardized in internal conventions.

A common value set:

| Lifecycle | Suggested Meaning | Governance Action |
| --- | --- | --- |
| `experimental` | Under experimentation, no full support commitment | Owner experiments, limits consumers and usage scope |
| `production` | Officially in use with operational accountability | Has owner, runbook, support, and change process |
| `deprecated` | Announced as no longer recommended or being phased out | Publish replacement plan and migration timeline |

Organizations can use a different value set if standardized. What matters is that the same lifecycle carries consistent meaning across teams.

Lifecycle is not:

- Current deployment status.
- CI pipeline status.
- Pod or health check status.
- User access permissions.
- Incident severity.

For example, Component `invoice-api` can keep `lifecycle: production` throughout its active lifetime, while its deployment shifts from healthy to degraded and recovers. To represent health, use plugins and timestamped runtime data.

### Lifecycles at Different Levels

Domain, System, Component, API, and Resource do not necessarily share identical lifecycles. An API may be `deprecated` while the Component remains `production` because the service continues serving a newer API version. A database Resource may be replaced before the Component is retired. Avoid automatically copying a System's lifecycle down to every child entity if doing so erases real distinctions.

When deprecating, determine:

1. Which entity is being deprecated: Component, API, Resource, or the entire System?
2. Who is the owner approving and communicating?
3. Which consumers depend on it?
4. Is there a replacement or migration path?
5. When will the entity be removed from sources and the Catalog?

## 7. Owner and Accountability Are More Than One Field

Owner should be a team capable of long-term accountability. A team may rename or merge, requiring processes to transfer metadata and permissions in external systems.

| Type of Responsibility | Example | Where to Express It? |
| --- | --- | --- |
| Business/technical owner of Component | Team Billing | `spec.owner` |
| Owner of API contract | Team API Platform or Team Billing | API's `spec.owner` |
| Owner of System | Billing Platform Operations Team | System's `spec.owner` |
| Owner of database Resource | Data Platform | Resource's `spec.owner` |
| Group membership | Team Billing has member Users | Group/User entities synced from org source |
| Execution permissions | Who can deploy to production or modify database? | Permission policies and target system permissions |

An asset can have a different owner than its containing System. For instance, Billing System belongs to Team Billing, while the database is managed by Data Platform. The model should preserve this boundary so operational requests reach the right team.

Do not assign a generic owner like `platform` to every entity solely because Platform Engineering manages Backstage. The team building the portal is not automatically accountable for every registered service.

## 8. When Is a Model Too Granular or Too Coarse?

### Overly Granular Model

Signs:

- Catalog contains entities for individual pods, replicas, temporary build artifacts, or config files.
- Most entities lack dedicated owners.
- Metadata repeats and updates simultaneously with a parent entity.
- Users must click through multiple intermediate entities before reaching the real service.
- Entities constantly appear and disappear due to runtime changes.

Remediation is to fold objects lacking independent lifecycles into their parent entity or display them via runtime plugins. Keep separate only assets that genuinely have distinct consumers, owners, or operational workflows.

### Overly Coarse Model

Signs:

- One Component represents multiple services that deploy and transfer independently.
- Generic owners leave it unclear who handles incidents.
- API providers/consumers cannot be linked accurately.
- Shared Resources lack separate owners, obscuring dependencies and accountability.
- One part's lifecycle drags along another's even though they change independently.

Remediation is to split entities along meaningful boundaries, then model relations between them. Do not split solely to increase entity count; each new entity needs a clear identity, owner, and search/navigation benefit.

### Quick Evaluation Matrix

| Question | If “Yes” | Consideration |
| --- | --- | --- |
| Has a different owner from parent entity? | Independent accountability | Separate entity |
| Can be released/deprecated separately? | Independent lifecycle | Separate entity |
| Has external consumers needing to find it? | Discovery need | Separate API or Component |
| Only a short-lived runtime instance? | No stable identity | Runtime plugin |
| Only a descriptive attribute? | No separate lifecycle | Field/annotation |
| Same owner, same release, and same runbook? | Usually changes together | Can keep together in Component |

This matrix aids architectural discussion; final decisions should rely on ownership processes and how teams genuinely operate software.

## 9. Catalog Modeling Process

A practical workflow can follow these steps:

1. **Collect asset inventory:** services, websites, libraries, APIs, databases, queues, systems, and domains.
2. **Identify Catalog users:** developers, product owners, SREs, security, platform engineers, and governance teams.
3. **Define owners and sources of truth:** who edits metadata, what syncs Groups/Users, what manages runtime state.
4. **Choose kinds and boundaries:** apply Domain/System/Component/API/Resource according to real meaning.
5. **Define lifecycles:** align on meanings and state transition workflows.
6. **Model relations:** owner, part-of, provider/consumer, dependency, and membership.
7. **Pilot with a representative system:** test Catalog UI, search, entity pages, and navigation experience.
8. **Review granularity:** ask user teams whether entities help find the right people and assets or add noise.
9. **Establish maintenance processes:** review metadata, check for orphans, unowned entities, broken links, and deprecated assets.

### Model Quality Metrics

| Metric | Meaning |
| --- | --- |
| Percentage of entities with valid owners | Users know whom to contact |
| Percentage of Components with clear lifecycles | Commitment levels and lifecycle stages are clear |
| Percentage of APIs with providers and contracts | Consumers can discover and integrate |
| Percentage of relations with existing targets | Graph contains no dangling references |
| Percentage of unused entities not yet deprecated | Detects stale models or governance gaps |
| Number of short-lived runtime entities in Catalog | Signal of improper granularity modeling |

Do not optimize solely for entity count or field completion percentage. The goal is to help users make right decisions and locate owners faster.

## 10. Design Practice Exercise

**Context:** an e-commerce platform has three areas: Customer, Billing, and Fulfillment. Within Billing there are an invoice issuance API, a reconciliation worker, an admin UI, an invoice database, and an event queue. The services live in a monorepo, yet each service has its own pipeline, owner, and release schedule.

**Requirements:**

1. Propose Domains and Systems for the three business areas; explain System boundaries within Billing.
2. Decide how many Components to create in Billing and explain why a shared repository does not force a single Component.
3. Identify which API entities should be created and which Components provide/consume each API.
4. Choose Resource entities for the database and queue; indicate which runtime data should be fetched via plugins.
5. Assign owners and lifecycles for Domain, System, Component, API, and Resource.
6. Draw a relation diagram and describe at least one scenario where an API is deprecated while the Component remains in production.
7. Propose how to handle a Component losing its owner or a Resource becoming orphaned.

**Completion criteria:** the model has explainable boundaries; every key entity has an owner; relations reflect real dependencies/providers/consumers; lifecycles have consistent meaning; pods and metrics are not turned into dozens of Catalog entities; users can navigate from Domain to service, API, Resource, and owner.

## 11. Self-Check Questions

1. Why does a repository not automatically equal one Component?
2. When should you create a separate API entity instead of only listing endpoints in Component docs?
3. Along which boundary does a System differ from a Domain?
4. Why can a shared database be a separate Resource while a pod normally does not need an entity?
5. Which signals indicate a Component is bundling too many independent units?
6. Can an API's lifecycle differ from the lifecycle of the Component providing it?
7. Does owner in the Catalog automatically grant deployment permissions or resource access permissions?

**Hints:** model by accountability and lifecycle; separate API when contracts need consumer discovery and management; Domain groups Systems by business capability; Resource has separate owner/lifecycle while pods are runtime instances; split Component when releases, owners, or operations are independent; lifecycle reflects each individual entity; authorization must be enforced separately at the portal and target systems.

## References

- [Backstage – Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/) — entity structure and fields per kind.
- [Backstage – Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/) — relations across Component, API, Resource, System, Domain, and organization.
- [Backstage – Software Catalog](https://backstage.io/docs/features/software-catalog/) — overview of the Catalog model and experience.
- [Backstage – Catalog Concepts](https://backstage.io/docs/features/software-catalog/descriptor-format/#kind) — entity kinds and semantics.
- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/) — entity processing, relations, and lifecycle in the Catalog.

Examples in this lesson are reference models. Kinds, fields, relations, and lifecycles must be standardized according to the enterprise's Backstage version, metadata sources, and actual organization.
