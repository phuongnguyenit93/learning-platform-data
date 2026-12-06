# Organizing Components into Systems and Domains in the Backstage Software Catalog

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage is used to build a developer portal combining the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service experience. Once the Catalog holds many Components, APIs, Resources, and Groups, users need to understand which business capabilities those components belong to and how they work together. The two entity kinds **Domain** and **System** organize this picture.

This lesson belongs to the **System Model** chapter, focusing on how to organize Components into Systems and Domains. After this lesson, learners will be able to:

- Distinguish Domain, System, Component, API, Resource, and Group.
- Design Domain boundaries aligned with business capabilities.
- Group related Components into Systems and express relations between them.
- Declare appropriate entity descriptors and entity references.
- Verify relations, ownership, and how the Catalog displays the system model.

## 2. Why Do We Need the Domain and System Model?

When an organization has only a handful of services, a list of Components may suffice for searching. When there are hundreds of services, users typically need to answer higher-level questions:

- Which services together support e-commerce capabilities?
- Which system provides login and identity management experiences?
- Which Components belong to a product or platform?
- Which APIs or Resources does a System depend on?
- Which team is responsible for each Domain and System?
- When an API or database changes, which systems might be impacted?

If you only attach tags or labels like `commerce`, `identity`, `payments`, those values assist filtering and searching but do not fully express relationships between entities. **Domain and System are entities with identities and relations in the Catalog**, enabling clear modeling of business structures and system structures.

## 3. Distinguishing Domain, System, and Related Entities

### Domain: Business Capability Scope

**Domain** represents a major business area or capability that the organization cares about, such as Commerce, Identity, Customer Experience, or Developer Platform. Domains help teams understand which business area a service serves and who is accountable for that scope.

A Domain typically has a Group as its owner. A Domain can encompass multiple Systems. A Domain does not necessarily correspond to a single team, repository, or deployed application.

### System: Group of Collaborating Components

**System** is a collection of related software entities working together to deliver a product or capability. For example, Commerce Platform may include Orders API, Payments API, Invoice Worker, Orders Database, and related API contracts.

A System typically belongs to a Domain and has its own owner. The System owner is accountable at the system level; owners of individual Components may be different specialized teams.

### Component: Software Unit

**Component** describes a software unit that can be developed, owned, and operated, such as a backend service, website, worker, or library. A Component can be attached to a System via `spec.system`.

### API and Resource

- **API** describes a communication contract provided or consumed by a component, such as a REST API, GraphQL API, or event contract.
- **Resource** describes infrastructure resources used by software, such as a database, message queue, object storage, or cluster.

APIs and Resources can be modeled as separate entities so users can see relationships and dependencies. Specific linking must follow the schema of each kind and Catalog version.

### Group: Owning Team

**Group** represents a group of people in the organization, such as Payments Team or Platform Team. Group is typically the target of `spec.owner`. Group expresses organizational responsibility, whereas Domain and System express business/system boundaries.

| Entity | Main Question | Example |
| --- | --- | --- |
| Domain | Which business area is the organization serving? | `commerce` |
| System | Which components together form a capability/product? | `commerce-platform` |
| Component | Which specific software unit is being developed/operated? | `orders-api` |
| API | Which communication contract is exposed? | `orders-http-api` |
| Resource | Which resource is used or depended upon? | `orders-db` |
| Group | Which team is accountable? | `orders-team` |

## 4. Overall Relationship Picture

A simple model can be represented as follows:

~~~mermaid
flowchart TD
  D["Domain: commerce"]
  S["System: commerce-platform"]
  C1["Component: orders-api"]
  C2["Component: payments-api"]
  C3["Component: invoice-worker"]
  A["API: orders-http-api"]
  R["Resource: orders-db"]
  G1["Group: commerce-team"]
  G2["Group: orders-team"]
  G3["Group: payments-team"]
  D -->|"System belongs to Domain"| S
  S -->|"includes"| C1
  S -->|"includes"| C2
  S -->|"includes"| C3
  C1 -->|"provides API"| A
  C1 -->|"depends on"| R
  D -.->|"owner"| G1
  C1 -.->|"owner"| G2
  C2 -.->|"owner"| G3
~~~

The diagram shows two distinct kinds of information:

- **Business/system structure:** Domain groups Systems; System groups related components.
- **Accountability:** Domain, System, and Component can each have their own owner, typically a Group.

Do not assume that every Component within a System must be owned by the same Group. A System can have a coordinating owner at the system level, while individual Components are assigned to specialized teams.

## 5. Designing Domain Boundaries

Domain boundaries should reflect stable business capabilities rather than repository layouts or temporary department names.

For example, a commerce organization might define:

| Domain | Scope | Example Systems |
| --- | --- | --- |
| `commerce` | Ordering, payments, shopping cart, invoicing | Commerce Platform, Checkout |
| `identity` | Sign-in, authentication, authorization, identity profiles | Identity Platform, Access Management |
| `customer-experience` | Website, mobile app, notifications, customer experience | Customer Portal, Notification Experience |
| `developer-platform` | Tools and services supporting development teams | Backstage Portal, CI Platform |

### Criteria for Defining a Domain

1. **Clear business capability:** users understand what the Domain is responsible for.
2. **Relatively stable boundaries:** the Domain does not change merely because a team is renamed.
3. **Identified accountable owner:** designate a Domain owner with coordination and governance authority.
4. **Can contain multiple Systems:** a Domain should not be so small that every Component becomes a Domain.
5. **No arbitrary overlap:** if a capability sits between two Domains, determine the primary owning Domain and model appropriate relations.

A Domain is not an arbitrary classification label. Once a Domain entity is created, use standard Catalog relations to link Systems; do not create an extra `domain` label containing the Domain name as an unsynchronized duplicate.

## 6. Designing System Boundaries

A System groups related Components, APIs, and Resources to deliver a capability or product. System boundaries should be clear enough for users to understand what the system does, yet not so broad that the entire organization has only one System.

Examples:

- **Commerce Platform** may include Orders API, Payments API, Invoice Worker, and related data resources.
- **Identity Platform** may include Authentication Service, User Profile Service, and authentication APIs.
- **Backstage Portal** may include the frontend portal, backend portal, and internal plugins of the developer portal.

### Criteria for Defining a System

- Components collaborate to deliver a describable product/capability.
- Sufficiently clear operational scope or system-level accountability.
- A System-level owner exists, even if Components belong to different teams.
- Important APIs, Resources, and dependencies can be identified.
- Boundaries are useful for discovery, change planning, and impact analysis.

Do not equate a System in the Catalog with a process, Kubernetes cluster, deployment namespace, or repository. A System can be deployed across multiple clusters, span multiple repositories, and contain multiple independent services.

## 7. Declaring a Domain Entity

A Domain descriptor uses `kind: Domain`. Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
  namespace: default
  title: Commerce
  description: Business capabilities for orders, payments, and commerce transactions
spec:
  owner: group:default/commerce-leadership
~~~

Explanation:

- `kind: Domain` specifies the entity kind.
- `metadata.name` is the Domain's identifier within the namespace.
- `title` and `description` help users understand the scope.
- `spec.owner` points to the Group responsible for the Domain.

If `metadata.namespace` is omitted, the Catalog uses the default namespace `default`. The example above declares it explicitly so readers see the full entity reference:

~~~text
domain:default/commerce
~~~

Do not name a Domain after an email address, individual's name, or temporary team name. If accountability changes, simply transfer the owner via workflow without changing the Domain identifier.

## 8. Declaring a System and Linking It to a Domain

A System descriptor uses `kind: System`. The `spec.domain` field links a System to a Domain:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce-platform
  namespace: default
  title: Commerce Platform
  description: Platform providing ordering and payment capabilities
spec:
  owner: group:default/commerce-platform-team
  domain: domain:default/commerce
~~~

The System's entity reference:

~~~text
system:default/commerce-platform
~~~

In this example, the Domain owner is `commerce-leadership`, while the System owner is `commerce-platform-team`. The two Groups can differ because Domain governance and System operations carry different responsibilities.

One Domain can link to multiple Systems. Each System attaches to the appropriate Domain via `spec.domain`. If a System serves multiple Domains, identify the primary owning Domain and express collaborative relations through appropriate entity modeling; avoid creating duplicate System copies just to appear under multiple Domains.

## 9. Attaching a Component to a System

For a Component, `spec.system` references the System to which the Component belongs:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  namespace: default
  title: Orders API
  description: API receiving and managing order lifecycles
spec:
  type: service
  lifecycle: production
  owner: group:default/orders-team
  system: system:default/commerce-platform
~~~

The Component's entity reference is:

~~~text
component:default/orders-api
~~~

A Component can have a different owner from the System's owner. This is normal in organizations where multiple teams contribute to one product.

Example of another Component in the same System:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-worker
  namespace: default
spec:
  type: worker
  lifecycle: production
  owner: group:default/billing-team
  system: system:default/commerce-platform
~~~

Both Components belong to Commerce Platform while keeping separate owners. The Catalog can present them within the same System boundary while preserving each component's accountability information.

## 10. Linking APIs, Resources, and Dependencies

The system model becomes much more useful when it expresses not only Component groupings, but also contracts and dependencies.

### APIs Provided or Consumed by a Component

A Component can describe APIs it provides via `spec.providesApis`, or APIs it consumes via `spec.consumesApis`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
spec:
  type: service
  lifecycle: production
  owner: group:default/orders-team
  system: system:default/commerce-platform
  providesApis:
    - orders-http-api
~~~

The API entity can be declared separately:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: orders-http-api
  namespace: default
  title: Orders HTTP API
  description: HTTP contract for order management operations
spec:
  type: openapi
  lifecycle: production
  owner: group:default/orders-team
  definition: |
    openapi: 3.0.0
    info:
      title: Orders API
      version: 1.0.0
    paths: {}
~~~

The `definition` section in the example is only an illustrative skeleton. In real projects, replace it with a complete, valid OpenAPI document; do not use `paths: {}` as a production contract.

### Resources and Dependencies

A Resource can describe a database that a Component depends on:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: orders-db
  namespace: default
  title: Orders Database
  description: Database storing orders
spec:
  type: database
  owner: group:default/data-platform-team
  system: system:default/commerce-platform
~~~

The Component references the Resource via `spec.dependsOn`:

~~~yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/orders-team
  system: system:default/commerce-platform
  dependsOn:
    - resource:default/orders-db
~~~

The Catalog can generate the corresponding inverse relation showing which entities depend on the Resource. Verify entity references and schemas for each kind in the Backstage version in use.

## 11. Example Model for DEVOPS_BACKSTAGE

Developer Platform can be a Domain or a System depending on organizational scale. Suppose the organization has Domain `developer-platform`, containing System `backstage-portal` and System `ci-platform`.

~~~mermaid
flowchart TD
  D["Domain: developer-platform"]
  S1["System: backstage-portal"]
  S2["System: ci-platform"]
  FE["Component: backstage-frontend"]
  BE["Component: backstage-backend"]
  CAT["Component: catalog-plugin"]
  CI["Component: build-orchestrator"]
  D --> S1
  D --> S2
  S1 --> FE
  S1 --> BE
  BE --> CAT
  S2 --> CI
~~~

System `backstage-portal` may contain a frontend app, backend app, and internal plugins such as a Catalog extension, Software Templates action, or TechDocs integration. Depending on how the team manages them, a plugin can be modeled as a separate Component or simply as a package within a larger Component. Choose a level of detail that serves ownership and discovery; not every npm package needs to be an entity.

Example descriptor for Backstage backend:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: backstage-backend
  namespace: default
  title: Backstage Backend
  description: Backend serving APIs and integrations for the developer portal
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-engineering
  system: system:default/backstage-portal
~~~

To keep the model consistent, referenced Domains, Systems, Groups, and Components must be registered in the Catalog. Entity references must use the correct kind, namespace, and name.

## 12. Entity References and Common Mistakes

A full entity reference has the form:

~~~text
<kind>:<namespace>/<name>
~~~

Examples:

| Reference | Meaning |
| --- | --- |
| `domain:default/commerce` | Domain Commerce in namespace default |
| `system:default/commerce-platform` | System Commerce Platform |
| `component:default/orders-api` | Component Orders API |
| `group:default/orders-team` | Group Orders Team |
| `resource:default/orders-db` | Resource Orders Database |
| `api:default/orders-http-api` | API Orders HTTP |

Common mistakes:

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Using Domain to represent a team | Business boundaries mixed with org structure | Create a Group for the team and use `spec.owner` |
| Creating one Domain per Component | Overly fragmented taxonomy, hard to navigate | Group by stable business capabilities |
| Putting every Component into a single System | System loses discovery value | Split by products/capabilities with clear boundaries |
| Writing `spec.domain` on a Component instead of linking System | Relations do not follow the standard System model | Link Domain to System; Component references System |
| Putting System name into a label | Relation not managed by Catalog as an entity reference | Use `spec.system` per kind schema |
| Writing owner as free text | Cannot resolve Group/User | Use entity reference such as `group:default/orders-team` |
| Inconsistent namespaces | Reference points to wrong entity or not found | Standardize namespaces and verify references |
| Creating duplicate System copies for multiple teams | Duplicate Catalog entries and confusing ownership | Keep one System, define owner and collaborative relations |
| Assuming System is a Kubernetes namespace | Confuses business model with infrastructure deployment | Model cluster/namespace as Resource or appropriate metadata |

### Domain, System, Group, and Namespace Are Not Interchangeable

| Concept | Role |
| --- | --- |
| Domain | Grouping by business capability |
| System | Grouping collaborating software entities within a capability/product |
| Group | Organization and accountability of people |
| Namespace | Naming scope to identify entities in the Catalog |
| Kubernetes namespace | Workload partitioning inside a cluster |

In particular, a Catalog namespace **is not an authorization mechanism**. If you need to restrict who can view or edit entities, design permissions at the appropriate permission layer; do not rely on Domain, System, or namespace to protect data.

## 13. Registering Entities and Verifying the Model in the Catalog

Creating YAML files is only the first step. The Catalog backend must know the locations containing descriptors and ingest the entities.

Rollout workflow:

1. Create descriptors for Domains, Systems, Groups, and related Components/APIs/Resources.
2. Place descriptors in repositories following organizational conventions.
3. Register locations via import workflow, location config, or appropriate providers.
4. Verify the Catalog backend processes each entity successfully.
5. Open Domain and System pages to inspect related entities.
6. Check whether owners, relations, and references resolve properly.
7. Fix descriptors or data sources if unexpected orphan entities, missing relations, or duplicates appear.

Do not register multiple independent locations owning the exact same entity without clear intent. Define which source is the source of truth for each descriptor and who is authorized to change it.

### Verification Checklist

- Domain appears with accurate title, description, and owner.
- System displays under the appropriate Domain.
- Component appears under the declared System.
- Component owner resolves to a valid Group or User.
- APIs are linked to providing/consuming Components.
- Resources and dependencies display in the right direction.
- No entity references have wrong namespaces or kinds.
- No unexpected duplicate entities or orphan entities exist.

## 14. Governing the Model as the Organization Evolves

Domains and Systems reflect business architecture and therefore must be maintained as living assets.

### When a Component Moves to Another System

For example, Orders API is split out of Commerce Platform and moved to Order Management System:

1. Create and register the new System.
2. Verify the Domain and owner of the new System.
3. Update `spec.system` on the Component.
4. Inspect related dependencies, APIs, and Resources.
5. Update documentation and notify owners of dependent Systems.
6. Only decommission the old System once no entities reference it and its owner confirms.

### When Two Systems Merge

- Choose the target System and accountable owner.
- Migrate Components/Resources/APIs according to plan.
- Update references and dependencies.
- Mark the old System deprecated or remove it per Catalog workflow once no references remain.
- Record the architectural decision in TechDocs or a change log.

### When a Domain Changes

Domain changes affect multiple Systems and Catalog organization. Require approval at the Domain/Architecture level, perform impact analysis, and update System references. Do not change a Domain solely to reflect a department rename if the underlying business capability has not changed.

## 15. Hands-On Exercise

**Scenario:** A company has three business capabilities:

- Commerce: ordering, payments, invoicing.
- Identity: sign-in, account management, authorization.
- Developer Platform: Backstage, CI/CD, and technical documentation.

**Requirements:**

1. Create three corresponding Domains and assign Group owners.
2. Under Commerce, create System `commerce-platform` with Orders API, Payments API, and Invoice Worker.
3. Under Identity, create System `identity-platform` with Authentication Service and User Profile Service.
4. Under Developer Platform, create System `backstage-portal` and System `ci-platform`.
5. Attach each Component to the appropriate System using `spec.system`.
6. Model at least one provided API and one Resource that a Component depends on.
7. Verify entity references, owners, and relations after Catalog ingestion.
8. Write a scenario for moving a Component from one System to another and describe the update steps.

**Completion criteria:** Users can open a Domain to discover related Systems, open a System to see Components, and navigate from a Component to its owner, APIs, Resources, and dependencies. The model does not use labels instead of standard relations and does not confuse Group with Domain.

## 16. Domain and System Design Checklist

- [ ] Domain represents a business capability with clear boundaries.
- [ ] Every Domain has an accountable owner.
- [ ] System groups collaborating components for a specific product/capability.
- [ ] System is linked to Domain via `spec.domain`.
- [ ] Component is linked to System via `spec.system`.
- [ ] Group is used to represent owning teams; Domain is not used as a substitute.
- [ ] APIs and Resources are modeled when valuable for discovery/dependencies.
- [ ] Entity references use exact kind, namespace, and name.
- [ ] Descriptors are registered and ingested into the Catalog.
- [ ] Relations and owners resolve without unexpected duplicates/orphans.
- [ ] Procedures exist for updating when Components move Systems or Domains change.
- [ ] Access permissions are configured separately, not relying on namespaces.

## 17. Key Takeaways

**Domain** indicates which business capability scope applies; **System** indicates which software components together form a product or capability; **Component** is the concrete software unit; **API** and **Resource** describe contracts and infrastructure resources; **Group** identifies who is accountable. In Backstage descriptors, System links to Domain via `spec.domain`, while Component references System via `spec.system`. When entity references and owners are maintained consistently, the Software Catalog becomes a valuable architectural map for the developer portal and DevOps workflows.

## References

- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/)
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage — Well-known Entities](https://backstage.io/docs/features/software-catalog/well-known-entities/)
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
