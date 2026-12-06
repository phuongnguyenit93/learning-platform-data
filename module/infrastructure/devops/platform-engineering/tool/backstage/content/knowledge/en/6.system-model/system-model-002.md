# Modeling Services, Websites, Libraries, and Data Jobs with Component

## 1. What Is a Component in the Software Catalog?

In Backstage, **Component** is an entity kind used to describe a unit of software developed, owned, or managed as part of a system. A Component can be a standalone service, a website, a shared library, a worker, or a data processing pipeline. Therefore, a Component should not be understood merely as a microservice with HTTP endpoints.

In the **DEVOPS_BACKSTAGE** module, the Software Catalog provides a map of software and ownership relationships so developers can find the right service, TechDocs documentation, APIs, resources, and responsible teams. When Components are modeled accurately, Software Templates can generate consistent metadata; DevOps plugins can attach deployment or pipeline statuses to the right software unit.

A Component entity has three layers of information to distinguish:

- `kind: Component` identifies the **Catalog entity kind**.
- `spec.type` describes the **software form** according to the organization's agreed taxonomy, such as `service`, `website`, `library`, `data-pipeline`, or `worker`.
- Other metadata and spec fields specify the name, description, owner, lifecycle, System, dependencies, and related APIs.

Key point: `service`, `website`, `library`, or `data-pipeline` are not separate `kind`s in the Catalog. They are values of `spec.type` on the same `Component` kind. Backstage allows organizations to define an appropriate type taxonomy; therefore, teams and plugins should agree on naming conventions rather than inventing a new type arbitrarily per repository.

## 2. Distinguishing Kind, Type, and Related Entities

The Catalog has multiple kinds, each expressing a different role. Component is the software unit; other entities describe contracts, organizational groups, system scopes, or resources used by the software.

| Entity kind | Used to describe | Examples |
| --- | --- | --- |
| `Component` | Software developed or managed as a unit | Service, website, library, data pipeline |
| `API` | Communication contract provided or consumed by a Component | REST API, GraphQL API, event schema |
| `Resource` | Infrastructure or data resource that software depends on | Database, bucket, message queue, cluster |
| `System` | Group of Components, APIs, and Resources forming a system | Commerce Platform, Data Platform |
| `Domain` | Larger business capability scope that may include multiple Systems | Commerce, Customer Experience |
| `Group` / `User` | Teams and individuals holding responsibility or ownership | Platform Team, Data Engineering |

Classification examples:

- `checkout-api` is a Component of type `service`; its HTTP contract is a separate `API` entity.
- `storefront` is a Component of type `website`; the database accessed by the website is a `Resource`.
- `shared-design-system` is a Component of type `library`; it does not need to run as a service to be managed in the Catalog.
- `daily-sales-aggregation` is a Component of type `data-pipeline` if the pipeline code is developed, versioned, and owned as a software product. The data warehouse read/written by the pipeline is a `Resource`.

Do not create a Component for every function, database table, job run, or pod. Choose units with genuine identity and management lifecycles. A pipeline can be a Component, whereas individual runs of the pipeline are typically operational data in the orchestration system, not new Catalog entities.

## 3. Common Conventions of a Component Descriptor

Component information is usually declared in `catalog-info.yaml` placed in a repository or location readable by the Catalog. A minimal descriptor has the structure:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payment processing API
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

Key fields:

| Field | Role | Notes |
| --- | --- | --- |
| `apiVersion` | Entity schema version | Typically `backstage.io/v1alpha1` for standard descriptors |
| `kind` | Entity kind | Always `Component` in this lesson |
| `metadata.name` | Component identifier name | Choose a stable, understandable name; avoid embedding environment names unless it is a separate entity |
| `metadata.namespace` | Namespace | If omitted, the Catalog uses the default namespace `default` |
| `metadata.title` | Friendly display name, if needed | Does not replace `metadata.name` in machine relations |
| `metadata.description` | Functional description | Write concisely from a developer portal user's perspective |
| `metadata.tags` | Classification/search labels | E.g., `payments`, `critical`, `data` |
| `metadata.annotations` | Integration metadata following annotation conventions | String key/value pairs, usually namespaced to the owning system |
| `spec.type` | Software classification | Follows the organization's agreed taxonomy |
| `spec.lifecycle` | Lifecycle stage | Commonly `experimental`, `production`, `deprecated` |
| `spec.owner` | Responsible entity | Should point to a `Group` or `User` recognized by the Catalog |
| `spec.system` | System containing the Component | Helps browse components by system |

`spec.type` and `spec.lifecycle` are two distinct concepts. `type: service` indicates what kind of software it is; `lifecycle: production` indicates what stage it is in. A website can have lifecycle `experimental`, a library can be `production`, and a pipeline can be marked `deprecated` while awaiting replacement.

Lifecycle values are common lifecycle conventions, not automated deployment statuses. Marking `production` does not prove the application is healthy; operational status must be supplied by monitoring/deployment systems and corresponding integration plugins.

## 4. Modeling a Service with Component

Services are a common Component use case. A service may expose REST/GraphQL APIs, process business logic, or run in the background. Describe a service with a descriptor containing owner, lifecycle, System, and key dependencies.

Example `catalog-info.yaml` for `checkout-api`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  description: Shopping cart and payment processing service
  tags:
    - commerce
    - payments
spec:
  type: service
  lifecycle: production
  owner: group:default/commerce-team
  system: system:default/commerce-platform
  providesApis:
    - checkout-http
  dependsOn:
    - resource:default/payments-db
```

In this example, the service provides API `checkout-http` and depends on database `payments-db`. The short reference `checkout-http` in `providesApis` is resolved according to Catalog entity reference rules; when data is shared across systems or context is unclear, you can write the full form `api:default/checkout-http` for readability and to avoid ambiguity.

If the API is a contract that needs independent management, declare a separate `API` entity and reference it from the Component. Do not stuff OpenAPI documents, endpoints, or entire schemas into the service's `metadata.description`. An API entity enables the Catalog to show who provides and who consumes that contract.

Example API descriptor using OpenAPI:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: checkout-http
  description: HTTP contract of the Checkout service
spec:
  type: openapi
  lifecycle: production
  owner: group:default/commerce-team
  definition: |
    openapi: 3.0.0
    info:
      title: Checkout API
      version: 1.0.0
    paths: {}
```

The empty `paths` section is only a placeholder for the structural example; a real descriptor must contain a valid API definition or reference content managed appropriately. Component `checkout-api` can reference this entity via `providesApis`, while website `storefront` uses `consumesApis`.

## 5. Modeling a Website with Component

A website is a Component even if it is built into static assets and distributed via a CDN rather than running a dedicated backend. Use a consistent type such as `website` so users can filter and identify application types.

Example website `storefront` belonging to Commerce Platform:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: storefront
  description: Customer-facing e-commerce website
  tags:
    - commerce
    - frontend
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: website
  lifecycle: production
  owner: group:default/commerce-team
  system: system:default/commerce-platform
  consumesApis:
    - api:default/checkout-http
```

`consumesApis` expresses that the website uses the API contract. If you need to express a dependency on a specific Component or Resource such as a CDN, storage bucket, or backend service, you can use `dependsOn` with the appropriate entity reference. Only declare relations that the team can maintain accurately.

The `backstage.io/techdocs-ref` annotation in the example above is optional and only appropriate when the repository actually contains TechDocs documentation at the corresponding location. If documentation resides in another repository or location, the TechDocs configuration must point to the real source; do not copy annotations from examples mechanically.

In a large portal, a frontend website and a backend API are usually two different Components because they have separate repositories, owners, pipelines, lifecycles, or operational permissions. If they are developed and released as a single unit, you can consider modeling according to actual product boundaries. The Catalog should reflect how the organization manages software, not impose one Component per container or one Component per route.

## 6. Modeling a Shared Library with Component

A library typically has no endpoint or standalone running process. It is still a unit of software with source code, versions, an owner, dependencies, and a release lifecycle, so it can be represented by a Component with `spec.type: library`.

Example `shared-design-system`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: shared-design-system
  description: Shared UI component and token kit for the portal
  tags:
    - frontend
    - ui
    - shared
spec:
  type: library
  lifecycle: production
  owner: group:default/design-platform-team
  system: system:default/developer-experience
```

When modeling a library, pay attention to:

- **Owner:** the team responsible for releasing, addressing vulnerabilities, and supporting consumers.
- **Lifecycle:** whether the library is experimental, officially in use, or deprecated.
- **Dependency:** which Components depend on the library, if the organization maintains this relation in the Catalog.
- **Repository and docs:** links to source code, usage guides, changelogs, or TechDocs via appropriate metadata/annotations.

You do not need to declare an `API` entity just because a library exports functions. API entities in the Catalog typically describe communication contracts between software pieces, specifically APIs that can be provided/consumed. For libraries, package/version details and documentation can be managed via metadata, repository links, or specialized integrations.

## 7. Modeling Data Jobs and Pipelines with Component

Data jobs typically have source code, schedules, inputs, outputs, owners, and infrastructure dependencies. If a pipeline or job is independently developed and managed software, represent it with a Component. The organization can standardize types such as `data-pipeline`, `data-job`, `batch-job`, or `stream-processor`.

Example daily sales aggregation pipeline:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: daily-sales-aggregation
  description: Aggregates order data into daily revenue metrics
  tags:
    - data
    - batch
    - analytics
  annotations:
    example.com/schedule: "0 2 * * *"
spec:
  type: data-pipeline
  lifecycle: production
  owner: group:default/data-engineering
  system: system:default/analytics-platform
  dependsOn:
    - resource:default/orders-warehouse
    - resource:default/sales-metrics-bucket
```

The `example.com/schedule` annotation is only an illustrative example for custom organizational metadata. The Catalog does not interpret or execute cron expressions from this annotation. A plugin integrating with Airflow, Argo Workflows, Dagster, or the actual scheduler must read information from the source system and provide run status, schedule, last run, or links to the operational UI.

Distinguish three commonly confused objects:

1. **Pipeline code/job definition:** versioned source code and workflow configuration with an owner and lifecycle — typically a Component of type `data-pipeline` or `data-job`.
2. **Data/infrastructure resources:** warehouses, databases, buckets, queues, clusters — typically `Resource` entities.
3. **Individual execution runs:** run ID, status, start/end times, logs, and outputs — typically belong to orchestration/observability systems; do not create a new Component entity for every run.

If a data job is merely an internal step within a larger pipeline and has no separate ownership or lifecycle, it does not necessarily require a separate Component. You can keep it within the orchestrator's workflow model and link the overall pipeline to its input/output Resources.

Example Resource representing the warehouse used by the pipeline:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: orders-warehouse
  description: Order data warehouse for analytics
spec:
  type: data-warehouse
  owner: group:default/data-engineering
  system: system:default/analytics-platform
```

`Resource` describes resources that are used or operated; it does not replace the Component containing the pipeline code. The value `spec.type: data-warehouse` is also a taxonomy choice made by the organization for Resources.

## 8. Connecting Component with System, API, Resource, and Owner

A Component can belong to a System, be owned by a Group, consume APIs, and depend on Resources. Common relation fields in `spec` include:

| Component Field | Meaning | Relation Typically Created by Catalog |
| --- | --- | --- |
| `owner` | Responsible Group or User | `ownedBy` / `ownerOf` |
| `system` | System to which the Component belongs | `partOf` / `hasPart` |
| `subcomponentOf` | Parent Component if hierarchical | `partOf` / `hasPart` |
| `dependsOn` | Component or Resource it depends on | `dependsOn` / `dependencyOf` |
| `providesApis` | APIs provided by the Component | `providesApi` / `apiProvidedBy` |
| `consumesApis` | APIs consumed by the Component | `consumesApi` / `apiConsumedBy` |

For example, Commerce Platform may include a website, checkout service, shared library, and data resources. The Components declare `system: system:default/commerce-platform` so the Catalog groups them into the same System.

```mermaid
flowchart TB
    TEAM[Group: commerce-team] -->|owns| WEB[Component: storefront<br/>type=website]
    TEAM -->|owns| API[Component: checkout-api<br/>type=service]
    TEAM -->|owns| LIB[Component: shared-design-system<br/>type=library]
    TEAM -->|owns| JOB[Component: daily-sales-aggregation<br/>type=data-pipeline]
    SYS[System: commerce-platform] --> WEB
    SYS --> API
    SYS --> LIB
    SYS --> JOB
    WEB -->|consumes API| CONTRACT[API: checkout-http]
    API -->|provides API| CONTRACT
    API -->|depends on| DB[Resource: payments-db]
    JOB -->|depends on| WH[Resource: orders-warehouse]
```

The diagram illustrates logical relations; target entities must exist in the Catalog for relations to resolve. `spec.system` is the way to group Components by System; do not use `subcomponentOf` just to group Components that have no real parent-child relationship.

### Example System Descriptor

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce-platform
  description: System supporting shopping and payment experiences
spec:
  owner: group:default/commerce-team
```

The System descriptor must be registered/ingested along with the Components referencing it. Similarly, the owner Group, APIs, and Resources referenced must be recognized by the Catalog. A syntactically valid reference string does not guarantee that the target entity exists.

## 9. Designing a Consistent `spec.type` Taxonomy

Backstage does not enforce a single type list for all organizations. Therefore, the platform team should publish an internal taxonomy, for example:

| Recommended Type | Meaning | Use Cases |
| --- | --- | --- |
| `service` | Software providing backend capabilities or business logic | REST service, worker service |
| `website` | Web interface application | Developer portal, storefront, admin UI |
| `library` | Package/library reused by consumers | SDK, shared UI library, domain package |
| `data-pipeline` | Data processing/movement/aggregation workflow | Batch/ETL pipeline |
| `data-job` | Standalone data job with its own owner and lifecycle | Scheduled reconciliation job |
| `stream-processor` | Stream data processing component | Event consumer/processor |
| `worker` | Background processing component not better described by a specific type | Background worker |

This is a suggested taxonomy, not a mandatory Backstage enum. Organizations may choose fewer types or use different names. What matters is:

- Use one type for the same meaning across the entire Catalog; avoid mixing `web`, `website`, and `frontend-app` if they do not express clear business differences.
- Do not use type to represent environments (`dev`, `staging`, `prod`), deployment statuses (`healthy`, `failed`), or owning teams. Those belong in lifecycle, metadata, relations, or appropriate operational systems.
- Do not create an overly broad type like `other` for every unclassified case; determine whether the Component actually fits the current taxonomy or needs a controlled addition.
- Document definitions and examples of each type in platform documentation, and update Software Templates so service creators choose the right values.

## 10. Metadata and Operational Integrations

Component descriptors should contain stable metadata that helps developers search and navigate. Continuously changing data such as CPU, replica counts, deployment status, or latest pipeline runs should be fetched from source systems via plugins, not manually written in `catalog-info.yaml`.

| Information | Appropriate Modeling Approach |
| --- | --- |
| Description and search labels | `metadata.description`, `metadata.tags` |
| Source repository | Annotations/links per the organization's source control integration conventions |
| TechDocs | `backstage.io/techdocs-ref` annotation when corresponding TechDocs config exists |
| Owner and System | `spec.owner`, `spec.system` |
| API contract | `API` entity and `providesApis`/`consumesApis` |
| Database, bucket, queue | `Resource` entity and `dependsOn` |
| Deployment status, build status | CI/CD, Kubernetes, or observability integration plugins |
| Data pipeline schedule and status | Scheduler/orchestrator integration plugin; annotations only for necessary static metadata |

Do not place passwords, access tokens, or credentials into annotations, tags, or `metadata.description`. These fields can be read by Catalog users and synchronized across multiple systems.

If custom metadata is needed, use annotations with a prefix under the organization's control, document the schema/meaning, and keep values simple. For dynamic, richly structured, or queryable data, build an appropriate API/plugin rather than turning `catalog-info.yaml` into an operational database.

## 11. Common Modeling Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating separate kinds like `Website` or `Library` instead of Component | Diverges from common Catalog model and makes built-in plugins hard to use | Use `kind: Component`, classify via `spec.type` |
| Setting `type: service` for everything | Difficult to filter websites, libraries, and pipelines; taxonomy loses meaning | Standardize specific types matching software nature |
| Using `spec.type` as operational status | Type changes with deployments and stops describing software type | Use appropriate integrations/annotations for dynamic status |
| Creating a Component for every job run | Catalog bloats, entities churn constantly | One Component per managed job/pipeline; runs live in the orchestration system |
| Declaring a database as a Component | Fails to distinguish software from infrastructure resources | Use `Resource` for databases, buckets, queues, clusters |
| Using display name as owner reference | Catalog cannot resolve the relation | Use an entity reference such as `group:default/commerce-team` |
| Omitting owner or system from metadata | Hard to determine accountability and system scope | Define owner/System and include in template/review workflows |
| Describing APIs in description | Does not create API provide/consume relations | Create `API` entities, use `providesApis`/`consumesApis` |
| Using `subcomponentOf` to group everything | Parent-child relations do not reflect real architecture | Use `spec.system` to group by System |
| Manually writing deployment status in YAML | Metadata quickly becomes stale | Sync status from CI/CD, Kubernetes, or monitoring plugins |

### Distinguishing a Pipeline from a Resource

Suppose a team has pipeline `daily-sales-aggregation` running on Airflow and writing output to `sales-metrics-bucket`:

- DAG code, transformation logic, and pipeline configuration have a repository, owner, version, and lifecycle: model as a **Component** of type `data-pipeline`.
- Output bucket: model as a **Resource**.
- Airflow scheduler, cluster, or warehouse can be represented as Resources if they need to be managed as infrastructure.
- DAG runs with status `success` or `failed` are operational data fetched by a plugin from Airflow, not new Components.

This separation helps users know who is accountable for the pipeline, which resources the pipeline depends on, and where current run status comes from.

## 12. Practice: Modeling a Small System

Practice building a Catalog for a hypothetical e-commerce system. The goal is to create Components of different types and express their relations within a System.

1. Create or identify Group `commerce-team` as owner and System `commerce-platform`.
2. Create Component `checkout-api` with `type: service`, owner `commerce-team`, System `commerce-platform`, providing API `checkout-http`.
3. Create Component `storefront` with `type: website`, in the same System and consuming `checkout-http`.
4. Create Component `shared-design-system` with `type: library`, owned by the team responsible for design platform; decide whether it belongs to the same System or is managed in a separate System in the Catalog.
5. Create Component `daily-sales-aggregation` with `type: data-pipeline`, owned by Data Engineering and linked to warehouse/bucket Resources.
6. Declare the referenced API and Resource entities, then register the descriptors in the Catalog.
7. Open the Catalog page and verify that each Component has accurate type, owner, lifecycle, System, and relations.
8. Test filtering by `type` or tags to check whether the taxonomy supports developer search needs.
9. Identify which information is static metadata and which information requires plugins to fetch dynamically from Git, CI/CD, Kubernetes, or schedulers.

Example expected result matrix:

| Component | `spec.type` | Owner | System | Key Relations |
| --- | --- | --- | --- | --- |
| `checkout-api` | `service` | `commerce-team` | `commerce-platform` | Provides `checkout-http`, depends on `payments-db` |
| `storefront` | `website` | `commerce-team` | `commerce-platform` | Consumes `checkout-http` |
| `shared-design-system` | `library` | `design-platform-team` | Per ownership decision | Used by frontend Components |
| `daily-sales-aggregation` | `data-pipeline` | `data-engineering` | `analytics-platform` | Depends on warehouse and metrics bucket |

After the exercise, test a Component with a reference to a non-existent entity. Observe how the Catalog handles unresolved relations and confirm that fixing the descriptor/ingesting the target entity is required. Do not treat valid YAML alone as proof that the entire Catalog graph is complete.

## 13. Checklist and Completion Criteria

Before adding a Component to the Software Catalog, confirm:

- [ ] The modeled unit has a clear enough identity, owner, or management lifecycle to exist as an entity.
- [ ] `kind` is `Component`; `spec.type` accurately describes the software form.
- [ ] Type adheres to the organization's taxonomy and is not used instead of environment or deployment status.
- [ ] `metadata.name` is stable, recognizable, and not confused with display name.
- [ ] `spec.owner` points to an appropriate Group/User already ingested by the Catalog.
- [ ] `spec.lifecycle` reflects development/release stage, not acting as a health status.
- [ ] `spec.system` and `subcomponentOf` are used with their true meaning; no artificial hierarchies are created.
- [ ] APIs and Resources are modeled as appropriate entities, with `providesApis`, `consumesApis`, and `dependsOn` relations as needed.
- [ ] Data pipelines/jobs are distinguished from infrastructure Resources and individual execution runs.
- [ ] Metadata does not contain secrets or continuously changing operational data.
- [ ] Descriptors are registered/ingested and relations to target entities are verified in the Catalog.

Learners complete the topic **System Model — Modeling Services, Websites, Libraries, and Data Jobs with Component** when they can choose appropriate Component boundaries, classify using `spec.type`, describe owner/lifecycle/System, and connect APIs/Resources with entity references. This forms the foundation for the Software Catalog in **DEVOPS_BACKSTAGE** to serve as a reliable software map for Software Templates, TechDocs, and DevOps integrations.
