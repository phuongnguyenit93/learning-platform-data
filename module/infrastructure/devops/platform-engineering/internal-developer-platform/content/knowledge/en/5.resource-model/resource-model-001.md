# Defining Services, Components, Systems, Resources, and Environments

In an **Internal Developer Platform (IDP)**, developers need to answer very practical questions: “Which part of the product am I developing?”, “Who is responsible for operating it?”, “What database does this application need?”, “Which version is running in production?”, and “Can I provision a testing environment on my own while still complying with organizational policies?”. A unified resource model enables the platform to answer these questions using structured data, instead of manually piecing together information from repositories, pipelines, Kubernetes, cloud accounts, and scattered documentation.

This lesson focuses on the five foundational concepts of the **resource model**: **system**, **service**, **component**, **resource**, and **environment**. These form the core for designing a service catalog, templates, and self-service APIs for creating services, provisioning resources, and deploying along golden paths. Specific names and boundaries may vary between organizations; what matters is aligning on consistent definitions, relationships, and lifecycles for the IDP you are building.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish the five entities and explain why they should not be collapsed into a single “application” record type.
2. Model a business capability into a system, services, components, resource dependencies, and execution environments.
3. Distinguish a **logical definition** from an **actual instance** that has been provisioned or deployed.
4. Outline how a service catalog, self-service API, infrastructure provisioning workflows, and deployment systems share a single data model.
5. Identify common design pitfalls: duplicate entities, missing owners, confusing environment names with infrastructure clusters, or confusing a created state with a ready state.

## 2. Why Does an IDP Need a Shared Model?

Suppose a product team building a rental platform has a repository containing a booking API and a notification worker. The team uses PostgreSQL to store bookings, a queue for asynchronous tasks, and runs the system across three environments: dev, staging, and production.

If every tool uses different terminology, a simple operation like “deploy the booking API to staging” may require developers to figure out on their own:

- Which repository contains the API code, and which code belongs to the worker?
- Are the API and worker part of the same business service or two independent services?
- Where is the staging database located, and who has permission to create and administer it?
- Which configurations and access permissions are allowed in staging?
- After deployment, where can the version, endpoint, logs, and support contacts be found?

An IDP acts as an **internal product** when it allows development teams to express *intent* in a unified language, while the platform translates that intent into controlled operations. The shared model acts as a “data contract” for the user interfaces and backend controllers behind it.

An important distinction:

- The **logical model** describes which entities exist in the product, what they mean, and the relationships between them.
- The **desired state** describes what configuration the organization wants an entity to have.
- The **observed (actual) state** reflects what infrastructure and deployment systems have actually created, along with their operational health at the time of observation.

For example, “the booking service needs PostgreSQL in staging” is intent. “The database instance has been created, but access permissions have not been granted yet” is an actual state that does not yet meet the requirement. A good IDP surfaces both.

## 3. The Five Core Entities

| Entity | Question it answers | Example in the rental product | Should not be confused with |
| --- | --- | --- | --- |
| **System** | Which business capability or boundary is being managed? | Booking management system | A cluster, a repository, or an environment |
| **Service** | What software capability is exposed to other consumers? | Booking service, providing an HTTP API and emitting events | A single individual process or container |
| **Component** | Which source code/artifact unit makes up the service and can be built, released, or deployed? | <code>booking-api</code>, <code>booking-worker</code> | The entire business service |
| **Resource** | Which technical dependency or infrastructure capability needs to be provisioned/managed? | PostgreSQL, event queue, object storage | The business service that uses it |
| **Environment** | Which execution scope with specific configuration, permissions, and policies? | <code>dev</code>, <code>staging</code>, <code>production</code> | A specific region, namespace, or cluster |

The table above is a **recommended convention** for an IDP aimed at self-service. Some existing catalogs use the word “component” for what other teams call a “service”; Kubernetes also has its own object named <code>Service</code>. When integrating tools, you must clearly define **the meaning of each entity in the IDP**, rather than inferring it simply because two tools share the same word.

### 3.1. System: Capability Boundary

A **System** is a group of software capabilities serving a business goal or a relatively stable product scope. It helps users navigate the catalog by purpose: booking, payment management, asset search, or account administration.

For example, the **Booking Management** system may contain:

- A service that receives and validates booking requests.
- A service that manages payment status.
- A service that sends rental schedule notifications.

A System is useful for aggregating architecture documentation, accountable owners, related services, risks, and operational status at the capability level. It typically outlives a single repository or a single deployment.

**Boundary to clarify:** a system may depend on another system, but calling the API of a service belonging to another system **does not automatically make** that service a member of the current system. **Belonging to** and **depending on** are two distinct relationship types.

**Signals to create a separate system:** a clear business scope, a capability-level accountable owner, a cohesive set of related services, and distinct lifecycle governance needs. Do not create a new system just because another namespace was added.

### 3.2. Service: Software Capability with a Usage Contract

A **Service** represents a software capability that other systems, users, or internal components can consume through a relatively stable **contract**: an HTTP API, RPC, event messages, scheduled jobs, or a functional interface.

For a service, the catalog should answer:

- What does it do, who consumes it, and which system does it belong to?
- Which team is responsible for changing and operating it?
- What are its interaction contract, documentation, dependencies, and operational expectations?
- Which environments is the service deployed in, and what is its status?

A service **does not have** to expose an HTTP endpoint. For instance, a notification delivery service might consume events and send emails without exposing a public API. Conversely, a large system should not be treated as a single service simply because all its code lives in one repository.

**Criteria for splitting services:** consider business responsibility, independent consumer interfaces, independent release/operational cadence, and ownership. Do not split purely to follow a “one container per microservice” rule.

In our running example, **booking** is the service responsible for receiving requests, validating conditions, and recording bookings.

### 3.3. Component: Technical Unit of Work

A **Component** is a software unit with an identifiable technical origin and lifecycle: source code, build process, artifact, tests, or deployment method. Depending on organizational standards, a component can be an API, worker, web frontend, scheduled job, or shared library.

The **booking** service may be implemented by:

- **booking-api**: handles HTTP requests, validates inputs, and creates bookings.
- **booking-worker**: processes booking events, sends notifications, and updates asynchronous tasks.

These two components may live in the same or different repositories, use the same or different pipelines, and release on the same or different cadences. Identifying components allows the catalog to connect a business capability directly to the actual running artifacts, source code, pipelines, and deployment information.

Do not assume a service–component relationship is always one-to-one. One service may consist of multiple components; conversely, a shared library should not be labeled as a “running service” just because multiple services depend on it. For shared units, describe them clearly as a **package/library** and model dependency relationships from the services that consume them.

**Quick distinction:** changes to a *business contract* are usually discussed at the service level; changes to *source code, images, or jobs* are usually performed at the component level. Both changes may happen together, but they do not apply to the same entity.

### 3.4. Resource: Dependency to Be Provisioned and Managed

A **Resource** is an infrastructure capability or technical service used by a workload: a database, queue, storage bucket, cache, service account, certificate, quota, or an external managed service. In an IDP, “resource” here is a **dependency-modeling concept**, not necessarily a specific Kubernetes or cloud provider resource type.

Two layers should be distinguished:

1. **Logical requirement/resource**: “booking needs a PostgreSQL database with an appropriate service tier and backup policy.”
2. **Provisioned resource instance**: a specific database, provider-assigned identifier, deployment region, endpoint, status, expiration, and applied configuration.

This separation allows developers to request “a database for staging” without having to manually choose every database creation command, subnet, backup rule, or access procedure. The platform can use templates, policies, and provisioning controllers to fulfill it.

A resource can be:

- **Dedicated**: a separate instance for a service or team.
- **Shared**: multiple services using a single instance, with clear quotas, isolation, and management responsibilities.
- **Managed external**: not directly created by the platform, but the platform manages bindings, access policies, and integration status.

**Do not store secrets directly in the catalog.** The catalog may hold a reference to a secret-provisioning mechanism or an authorized binding; password/token values belong in an appropriate secrets management system.

### 3.5. Environment: Execution and Policy Boundary

An **Environment** is a deployment scope with a defined purpose, configuration, access permissions, and operational rules. For example:

| Environment | Purpose | Typical characteristics |
| --- | --- | --- |
| **dev** | Rapid experimentation during development | Synthetic data, low cost, self-service creation/destruction |
| **staging** | Integration and release validation | Production-like configuration, contract and migration testing |
| **production** | Serving real users | Strict permissions, monitoring, backups, controlled change process |

This is a common convention, **not an immutable definition**. An organization may add preview, sandbox, performance-test, or customer-specific environments.

An environment **is not synonymous** with a single cluster, namespace, cloud account, or region. Production may span multiple clusters; a shared cluster may host multiple logical environments if isolation meets policy requirements. The environment model should describe **boundaries of purpose and governance**, while mapping to physical infrastructure belongs to the deployment layer.

An environment provides the context to answer: *which component version is running here, which resource instances is it bound to, and which rules currently apply?*

## 4. Relationships Connecting the Five Entities

The five entity types are not five independent lists. The value of the model comes from **typed, meaningful relationships**.

~~~mermaid
flowchart TD
    SYS["System: Booking Management"] -->|"contains"| SVC["Service: booking"]
    SVC -->|"implementedBy"| API["Component: booking-api"]
    SVC -->|"implementedBy"| WORKER["Component: booking-worker"]
    SVC -->|"requires"| DB["Logical resource: booking-data"]
    SVC -->|"requires"| MQ["Logical resource: booking-events"]
    API -->|"has deployment at"| DEP["Deployment: booking-api / staging"]
    STAGE["Environment: staging"] -->|"contains"| DEP
    DB -.->|"provisioned as"| DBI["DB instance: booking-data / staging"]
    STAGE -->|"managed within scope"| DBI
    DEP -->|"bound to"| DBI
~~~

*Deployment* and *resource instance* in the diagram are **supporting entities** that describe what is actually running. They do not replace the five core concepts; they bridge logical definitions to infrastructure and observed state.

| Relationship | Meaning | Example |
| --- | --- | --- |
| System **contains** Service | Which business capability scope a service belongs to | <code>booking</code> belongs to <code>rental-core</code> |
| Service **implementedBy** Component | Which technical components implement a capability | <code>booking</code> consists of <code>booking-api</code> and <code>booking-worker</code> |
| Service **requires** Resource | Which technical dependencies a service needs | <code>booking</code> needs a database and a queue |
| Component **deployedTo** Environment | Which scope a specific artifact runs in | <code>booking-api</code> runs in <code>staging</code> |
| Resource **provisionedIn** Environment | Which scope a resource instance exists in | staging database separated from production database |
| Deployment **boundTo** Resource instance | Which instance a deployment uses | staging API is granted access to the staging database |

### 4.1. Belonging Differs from Depending

A service can belong to **System A** while calling a service in **System B**. The catalog needs to store both:

- **Member/ownership**: which scope an entity is managed within and who takes accountability.
- **Dependency**: which services or resources an entity requires to perform its work.

Treating every dependency as an ownership relationship causes the catalog to end up with multiple owners for the same service, complicating access control, incident coordination, and cost attribution.

### 4.2. Logical Relationships Differ from Per-Environment Bindings

Declaring “booking needs a database” does not specify **which database instance** staging booking will use. This connection is resolved during resource provisioning and deployment:

- **Logical**: <code>booking → booking-data</code>.
- **Staging**: <code>booking-api@staging → booking-data@staging</code>.
- **Production**: <code>booking-api@production → booking-data@production</code>.

Separating these two layers allows the same service definition to be used consistently across environments while preventing staging configurations from accidentally pointing to production data.

## 5. Example Catalog Specification for a Booking Service

Below is **illustrative YAML for a custom-designed model**, not an official schema of Backstage, Kubernetes, or a specific IDP product. Use these entities and references for design discussions; before applying them in production, define the corresponding schemas, validation, write permissions, and controllers.

~~~yaml
apiVersion: idp.example/v1
kind: System
metadata:
  name: rental-core
spec:
  displayName: Quan ly dat cho
  description: Nang luc xu ly yeu cau dat cho
  owner: team-rentals
---
apiVersion: idp.example/v1
kind: Service
metadata:
  name: booking
spec:
  system: rental-core
  owner: team-rentals
  description: Tiep nhan va xu ly don dat cho
  interface:
    type: http-api
    path: /bookings
  components:
    - booking-api
    - booking-worker
  requires:
    - booking-data
    - booking-events
---
apiVersion: idp.example/v1
kind: Component
metadata:
  name: booking-api
spec:
  service: booking
  type: api
  sourceRef: repo:booking/source/api
  artifactType: container-image
---
apiVersion: idp.example/v1
kind: Component
metadata:
  name: booking-worker
spec:
  service: booking
  type: worker
  sourceRef: repo:booking/source/worker
  artifactType: container-image
---
apiVersion: idp.example/v1
kind: Resource
metadata:
  name: booking-data
spec:
  type: relational-database
  engine: postgresql
  owner: team-rentals
  service: booking
  environmentScoped: true
---
apiVersion: idp.example/v1
kind: Resource
metadata:
  name: booking-events
spec:
  type: message-queue
  owner: team-rentals
  service: booking
  environmentScoped: true
---
apiVersion: idp.example/v1
kind: Environment
metadata:
  name: staging
spec:
  purpose: integration-validation
  classification: non-production
  policyProfile: staging-default
~~~

In this example:

- **System** defines the booking management capability group.
- **Service** defines the functionality and references to components and resources; it is not yet tied to a specific cluster.
- **Component** identifies the source code or technical artifact that needs to be built and deployed.
- **Resource** specifies the desired dependency type without containing database credentials.
- **Environment** describes the policy for staging; choosing the underlying infrastructure is handled through the platform's environment mapping mechanism.

Instance entities also need to be modeled, for example:

~~~yaml
# Illustrates a record created/managed by the deployment system
apiVersion: idp.example/v1
kind: Deployment
metadata:
  name: booking-api-staging
spec:
  componentRef: booking-api
  environmentRef: staging
  revision: a1b2c3d
  resourceBindings:
    booking-data: resource-instance:staging/booking-data
status:
  phase: Ready
  observedRevision: a1b2c3d
~~~

This example represents a **hypothetical state snapshot** after the deployment system has successfully reconciled. In a real system, <code>status</code> fields must be updated by an authoritative observation source; developers must not be allowed to mark <code>Ready</code> themselves by editing a file. With real data, <code>revision</code> should be an immutable artifact identifier verified by the build system.

### 5.1. Rules for Reading Records as a Developer

When viewing the <code>booking</code> service page, a developer should ideally be able to access from a single place:

1. **Purpose**: what the service does, its access contract, and where documentation lives.
2. **Ownership**: which team handles support requests or coordinates changes.
3. **Source code and CI**: which components are involved and which build produced the running artifact.
4. **Dependencies**: which databases, queues, and external services are used.
5. **Per environment**: revision, endpoint, resource bindings, status, and observability links.
6. **Self-service actions**: create an environment, request resources, deploy, or adjust permitted configurations.

The catalog page may simply be **an aggregated view** across multiple source systems. Not every data field should be manually entered or duplicated in the catalog.

## 6. Lifecycle: From Logical Request to Running Resources

A model is useful when it supports action. A typical self-service flow:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal as Portal/API
    participant Catalog as Catalog
    participant Controller as Platform Controller
    participant Infra as Infrastructure
    participant Delivery as CI/CD
    Dev->>Portal: Create booking service from template
    Portal->>Catalog: Register system, service, component, owner
    Dev->>Portal: Request database on staging
    Portal->>Controller: Request resource under policy
    Controller->>Infra: Provision and configure database
    Infra-->>Controller: Instance ID and status
    Controller-->>Catalog: Update binding and status
    Dev->>Portal: Deploy booking-api to staging
    Portal->>Delivery: Build/deploy selected revision
    Delivery-->>Catalog: Deployment, revision, check results
    Portal-->>Dev: Display results and observability links
~~~

**Step 1 — Declaration:** the template creates the repository and registers the system/service/component definitions with valid names, owners, and required references. The catalog verifies system existence and relationship consistency.

**Step 2 — Resource request:** the developer selects the dependency type and environment. The platform checks permissions, quotas, allowed configurations, and service tier.

**Step 3 — Provisioning:** an automated controller or workflow executes Infrastructure as Code or infrastructure APIs. This produces a resource instance with its own ID. If an external system responds slowly, the record may remain in <code>Provisioning</code> until verification completes.

**Step 4 — Binding:** the platform establishes a valid binding between the workload and the resource instance, such as injecting a secret reference or endpoint via a controlled configuration mechanism.

**Step 5 — Deployment:** the pipeline builds the component into an artifact with an immutable identifier and deploys it to the chosen environment. The deployment records the revision, timestamp, requester, reconciliation result, and health status.

**Step 6 — Observability and operations:** the catalog/portal links to logs, metrics, traces, documentation, cost dashboards, and runbooks. When a service change or deletion is requested, the platform uses relationships and owners to assess impact before acting.

An API-level success response only confirms **acceptance**; provisioning and deployment can be asynchronous. Therefore, an IDP needs explicit statuses such as <code>Requested</code>, <code>Provisioning</code>, <code>Ready</code>, <code>Failed</code>, and <code>Deleting</code> instead of immediately returning “success” upon request creation.

## 7. Design Decisions to Lock Down Early

### 7.1. Logical Identifiers and Instance Identifiers

Logical identifiers allow an entity to be referenced stably across repository moves, deployment region changes, or artifact updates. Instance identifiers must distinguish actual running deployments or provisioned resources across environments and governance scopes.

Illustrative naming convention:

| Role | Example identifier | Meaning |
| --- | --- | --- |
| Logical System | <code>system:rental-core</code> | A business capability |
| Logical Service | <code>service:rental-core/booking</code> | A service belonging to the system |
| Logical Component | <code>component:rental-core/booking/booking-api</code> | A software unit of the service |
| Logical Resource | <code>resource:rental-core/booking/booking-data</code> | The service's database requirement |
| Deployment instance | <code>deployment:staging/booking-api</code> | Running deployment in staging |
| Resource instance | <code>resource-instance:staging/booking-data</code> | Database provisioned for staging |

The format above is an **example**, not a universal standard. When designing your own, consider adding a namespace/tenant/organization if names can collide across teams, rules against reusing deleted IDs, and how display name changes are handled. References should use stable IDs rather than relying on mutable descriptions or titles.

### 7.2. Ownership and Accountability

You should be able to answer who is accountable for each entity type:

- **System owner**: accountable for product boundaries and coordination across services.
- **Service owner**: accountable for the service's contract, quality, and operations.
- **Component maintainer**: accountable for source code, builds, dependencies, and releases.
- **Resource owner/custodian**: accountable for data, cost, and service tier; the platform may operate the underlying infrastructure on behalf of the consuming team.
- **Environment operator**: accountable for policies, operability, and isolation of the execution scope.

Multiple roles may be held by the same team, but **their responsibilities are not identical**. For example, the platform team manages the managed PostgreSQL service, while the booking team is accountable for the data schema, backup requirements, and business correctness.

### 7.3. Which Information Is the Source of Truth?

Avoid creating multiple copies of information and allowing them to be edited independently. A commonly effective split:

| Information type | Usually appropriate authoritative source |
| --- | --- |
| Purpose, business relationships, owner, docs | Catalog and reviewed manifests |
| Source code, branch/revision, build artifact | Git and the build system |
| Database, cluster, and allocated quota status | Infrastructure controller / provider |
| Deployed revision, rollout outcome | Delivery / runtime system |
| Health, errors, latency, consumption | Observability and cost-metering systems |
| Secrets and credentials | Appropriate secret manager / IAM |

The catalog can aggregate data for searchability, but it must clearly define which source is authorized to **write** each field and the sync mechanism when a source lags or disconnects.

### 7.4. Environment Determines Policy, Not Functionality

The same service can operate across multiple environments. Valid variations include replica counts, resource sizing, endpoints, feature flags, and release policies. Changing environments **should not distort the fundamental contract** of a service.

For example, staging booking may use test data, fewer replicas, and a small database; production booking uses real data, strict backups, and recovery plans. Both remain the same **logical service**, with two distinct sets of **instances**.

### 7.5. Defining Lifecycles and Deletion Conditions

Logical entities and instances have different lifecycles:

| Entity | On creation | On change | On deletion |
| --- | --- | --- | --- |
| System | When a product scope is established | When accountability/scope shifts | Once related services are migrated or retired |
| Service | When a managed capability is needed | Contract, owner, dependencies | After consumers and data are handled |
| Component | When a separate software unit exists | Build, source, runtime configuration | When no longer used by any service |
| Logical resource | When a dependency is declared | Type, tier, policy | When no longer required |
| Resource instance | When provisioned in a specific scope | Configuration, capacity, backups | According to data safety and dependency procedures |
| Environment | When creating an operational scope | Policy, quota, infrastructure mapping | After auditing deployments/resource instances |

Deleting a logical resource manifest **should not by default** immediately delete a database containing production data. Retention, backups, dependencies, approvals, and deprovisioning procedures must be defined for each resource class.

## 8. Testing the Model Against Real-World Questions

A model may look clean in a diagram yet fail in day-to-day operations. Test whether the catalog/API can answer these requests:

| User request | What the IDP must resolve |
| --- | --- |
| “Who owns the booking API?” | Component → Service → owner and maintainer |
| “I want to deploy a new revision to staging” | Component + revision + Environment + deployment policy |
| “What resources does booking depend on?” | Service → Logical resource → Resource instance per environment |
| “What version is currently running in production?” | Service/Component → Deployment in production → observed revision |
| “Can the staging database be deleted?” | Resource instance → bindings → owner → retention/policy |
| “Which product does this service belong to?” | Service → System and dependency links to other systems |

If a question cannot be answered with data or requires manually cross-referencing different names, it signals that the model is missing an entity, relationship, or proper status source.

### 8.1. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using the repository name as the service ID | Moving/splitting repositories breaks links to the service | Keep service IDs stable and store repositories on components |
| Treating a container or pod as a service | A multi-process service gets split improperly; loses contract view | Separate logical service from component and deployment |
| Treating a cluster/namespace as an environment | Expanding to multiple clusters breaks the model | Model logical environments separately from infrastructure mappings |
| Using one resource ID for both staging and production without instance IDs | Hard to trace, high risk of cross-environment data wiring | Separate logical resources from per-environment instances/bindings |
| Storing only “database created” without dependency/binding | Unknown which workloads use it; deletions cause outages | Store relationships and check impact before deletion |
| Assigning every entity to the platform team | Blurs business and operational accountability | Separate business owners from infrastructure operators/custodians |
| Letting users manually update status to <code>Ready</code> | Catalog drifts out of sync with actual infrastructure | Have controllers update observed status from infrastructure |
| Storing passwords directly in catalog YAML | Secret leakage through Git, APIs, and logs | Store references and use authorization/secret manager mechanisms |

## 9. Short Exercise: Modeling a New Feature

**Context:** the product team wants to add an **asset return reminder** feature. It consumes events when a rental approaches its due date, schedules reminders, and sends notifications. It needs a queue and a store for processing state.

Sketch out:

1. Which system does this feature belong to? Is there a strong enough reason to create a new system?
2. Is this a new service or part of the existing booking service? Explain based on contract, owner, and independent releasability.
3. How many components are needed (e.g., worker and scheduler), and what are the build/deployment sources for each?
4. Which logical resources must be declared? Which are shared and which must be separated by environment?
5. When deploying to staging, which deployments, resource instances, and bindings need to be added?
6. Which fields must the catalog display to support operations and safe resource deletion?

**A reasonable reference solution:** keep the feature in the **Booking Management** system, and create a **rental-reminder** service if it has independent responsibility and lifecycle; include **reminder-scheduler** and **reminder-worker** components; require **reminder-queue** and **reminder-state** as logical resources. Deploy each component to staging and bind them to the staging resource instances. If the scope is small and tightly coupled to booking, it can stay inside the existing booking service with additional components; either choice requires consistent modeling of ownership and relationships.

## 10. Self-Check

**Question 1.** An API and a worker are deployed from two containers, both implementing the booking capability. Must you create two services?  
**Hint:** No. They can be two components of a single service if they share the same contract and scope of responsibility. Split services only when capability/lifecycle boundaries warrant it.

**Question 2.** Why should you not use the production cluster name as the environment ID?  
**Hint:** Because an environment describes operational scope and policy, whereas a cluster is an infrastructure choice that can change or have multiple instances.

**Question 3.** A database request has been accepted by the API but creation is not complete yet. Which status is accurate?  
**Hint:** <code>Requested</code> or <code>Provisioning</code> depending on progress; it must not be considered <code>Ready</code> until confirmed by observed state.

**Question 4.** When a staging database is shared by two services, who needs to know about it?  
**Hint:** The dependency/binding model, owners, and change/deletion workflows must reflect both consumers; a deletion request from service A must not break service B.

**Question 5.** Is a Repository a System?  
**Hint:** No. A repository is where source code is stored; one system may span multiple services and repositories, while a single repository may also contain multiple components.

## 11. Key Takeaways for Applying to an IDP

A **System** sets business context; a **Service** provides a capability with a usage contract; **Components** implement that capability; **Resources** satisfy technical dependencies; and **Environments** determine execution context, isolation, and policies. These concepts become useful when backed by **stable IDs, clear ownership, typed relationships, observable state, and consistent lifecycle governance**.

With a platform designed as an internal product, developers should declare intent using these five concepts and use self-service interfaces to go from service creation to resource provisioning and deployment. The platform is responsible for automating the technical steps, enforcing protective policies, and returning verifiable status evidence. This forms the data foundation for developing the service catalog, golden paths, self-service APIs, and developer experience metrics in the following sections.
