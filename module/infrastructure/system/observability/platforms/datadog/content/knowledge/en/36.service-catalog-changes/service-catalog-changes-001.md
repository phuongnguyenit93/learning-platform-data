# Catalog in the Internal Developer Portal and the entity model

When Checkout starts slowing down, the on-call team needs more than a latency chart. They need to know who owns the service, where the source code lives, which runbook to use, which database or queue it depends on, and which part of the system recent changes relate to.

Datadog Catalog brings that context together around **entities**. An entity represents a technical object with an identity, metadata, and relationships to other objects. Combining team-managed definitions with telemetry helps operators go from a component name to evidence and the responsible owner.

This lesson belongs to the Catalog and changes topic, focusing on the foundations of the Internal Developer Portal, the entity model, and how to organize a set of components useful for system observability.

After this lesson, you can:

- Explain the role of Catalog in the Internal Developer Portal.
- Distinguish between entity, metadata, telemetry, and relationship.
- Choose the appropriate entity kind for a service, system, API, datastore, queue, and frontend.
- Read the v3 definition structure at a foundational level.
- Link an entity's identity with observability data sources.
- Prepare a small model with sufficient owners, documentation, and relationships for investigation.

System names, teams, paths, and YAML values in this lesson are self-constructed examples. The examples use schema v3; when practicing, confirm the version and features supported by your organization's Datadog site.

## 1. Where does Catalog fit in the Internal Developer Portal?

### 1.1. The Internal Developer Portal brings together technical context and workflows

Datadog Internal Developer Portal, abbreviated as IDP, combines software metadata, telemetry, and workflows. Its components include Catalog, Scorecards, Self-Service Actions, Engineering Reports, and Overview Pages. [Getting Started with Internal Developer Portal](https://docs.datadoghq.com/getting_started/internal_developer_portal/).

You can understand each role through these questions:

| Component | Typical question |
| --- | --- |
| Catalog | What components do we have, who owns them, and how are they related? |
| Scorecards | Which operational standards do those components meet? |
| Self-Service Actions | What standardized tasks can developers execute? |
| Engineering Reports | How are engineering quality or practices changing? |
| Overview Pages | Which components and tasks should my team pay attention to? |

This lesson focuses on Catalog. An inventory with clear identity and ownership is the foundation so that the remaining activities target the right objects.

### 1.2. Catalog is the entry point for understanding what is running

Catalog provides views covering ownership, reliability, performance, security, costs, software delivery, relationships, and infrastructure. [Datadog Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/).

Not every entity automatically has complete data across every view. Context quality depends on connected sources, added definitions, and available telemetry.

For example, a service declared before instrumentation may already have an owner and runbook, yet lack traces for analyzing latency.

### 1.3. A concrete usage outcome

In a slow Checkout scenario, the on-call engineer wants to follow this chain:

```text
Entity Checkout
  → owner and contact channels
  → appropriate dashboard or monitor
  → related dependencies
  → logs/traces in the right environment
  → runbook or source code to inspect
```

If someone has to ask multiple people just to find an owner or runbook, Catalog metadata is not yet serving that operational scenario well.

The goal is not to fill every field at all costs. Prioritize data that helps engineers answer questions and take the next step.

## 2. Entity, metadata, telemetry, and relationship

### 2.1. An entity is an identified object

Examples:

```text
service:checkout-api
queue:order-events
datastore:orders-postgres
system:checkout
```

The `kind:name` notation in this lesson is used to identify the kind and name when referencing. When using tools or APIs, follow the reference format required by the schema and actual objects.

An entity does not necessarily equal one process or one container. It represents a meaningful component in the model managed by the organization.

### 2.2. Metadata explains the object

Metadata can answer:

- What is the human-readable name?
- What does this component do?
- Which team is responsible?
- Where are the runbook and repository located?
- Which lifecycle stage is it in?
- How critical is the component according to internal conventions?

Good documentation should describe functionality, not merely repeat the name:

```text
Name:
  checkout-api.

Less useful description:
  Checkout service.

More specific description:
  receives order requests, validates data,
  and coordinates payment confirmation.
```

### 2.3. Telemetry reflects observed activity

Telemetry includes data such as requests, errors, duration, logs, traces, or frontend experience.

Example:

```text
Metadata:
  Checkout is owned by team checkout-platform.

Telemetry:
  Checkout error rate increased starting at 14:05 in prod.

Combined data:
  identifies the affected part and the team needed for investigation.
```

A valid owner does not prove a service is healthy. A service having traces does not automatically guarantee its owner, documentation, and runbook are filled in correctly.

### 2.4. Relationships describe connections between objects

There are at least two meanings that should be separated:

```text
Component of:
  checkout-api belongs to system checkout.

Dependency:
  checkout-api needs orders-postgres to process work.
```

Belonging to the same system does not mean two components call each other directly. Conversely, a service can depend on a shared component located in another system.

When reading a graph, identify which relationship type each edge describes.

## 3. Choosing the entity kind based on the object being modeled

### 3.1. Native kinds

Catalog includes native kinds such as service, system, API, datastore, queue, and frontend. [Datadog Native Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/native_entities/).

| Kind | Meaning in the example model | Illustrative object |
| --- | --- | --- |
| Service | Component performing a unit of work | checkout-api |
| System | Group of components coordinating for a broader function | checkout |
| API | Logical group of endpoints or exposed interface | checkout-public-api |
| Datastore | Data storage component | orders-postgres |
| Queue | Component transmitting or buffering messages | order-events |
| Frontend | User-facing application | checkout-web |

The table describes modeling options; it does not require every application to have all kinds.

### 3.2. A service is not identical to an API

A service may implement multiple endpoints and background tasks. An API represents a logical interface used by users or other components.

Example:

```text
Service checkout-api:
  implements request processing.

API checkout-public-api:
  interface consisting of endpoints serving ordering.

An implementation change:
  may change the service's code.

An interface change:
  may change how clients use the API.
```

The two objects are related but serve different questions. If an organization does not yet need to manage APIs as separate objects, it can start with services and interface documentation.

### 3.3. A system is not identical to a host

In the example, system `checkout` is a group of components serving the Checkout capability:

```text
checkout-web
checkout-api
checkout-worker
order-events
orders-postgres
```

These components may run across multiple hosts or clusters. The system name does not describe a specific machine and does not dictate deployment placement.

### 3.4. Datastores and queues have their own lifecycles

A shared database may serve multiple services. A queue may connect producers and consumers belonging to different teams.

Treating everything as a “service” just to have one uniform list makes readers lose information about roles and responsibilities.

In the example model:

```text
checkout-api:
  receives requests and emits events.

order-events:
  delivers events to the processing side.

checkout-worker:
  receives events and performs background work.

orders-postgres:
  stores order state.
```

Describing these roles helps determine the investigation direction when delays or lost work occur.

### 3.5. Custom entities need a clear reason for use

Starting from the v3 model, Catalog allows creating custom entity types to represent objects that do not fit native kinds, such as a library, pipeline, or ML model. The type must be created before adding entities of that type. [Datadog Custom Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/custom_entities/).

For example, a team may want to manage a shared library with an owner and upgrade policy. However, an ordinary classification tag does not necessarily need to become a new entity kind.

Before creating a custom type, ask:

```text
Does it need its own identity?
Does it have its own owner and lifecycle?
Are there relationships that need to be queried?
Who will maintain the definition?
Which operational question cannot be solved with existing kinds?
```

## 4. Identity is the bridge between definitions and telemetry

### 4.1. Technical name and display name serve two roles

Schema v3 has `metadata.name` for the entity name, `displayName` for the human-readable name, and `metadata.id` generated by Datadog. [Datadog Metadata Schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json).

Example:

```yaml
metadata:
  name: checkout-api
  displayName: Checkout API
```

`displayName` helps readers recognize the component. It is not a substitute for matching telemetry identifiers.

Do not place an internal ID into a read-only field managed by Datadog. If you need to store a custom reference code, choose an extension approach that fits the schema and agreed conventions.

### 4.2. Matching names with data sources

To automatically link an entity to telemetry, the definition name must match the primary identifier of the data source. For most services, that is the `service` tag value. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/).

Example:

```text
APM:
  service:checkout-api

Definition:
  kind: service
  metadata.name: checkout-api
```

If the definition is named `checkout-backend` while APM uses `checkout-api`, adding a good description does not fix the identity link.

### 4.3. Environments and versions do not automatically become new entities

Suppose telemetry contains:

```text
service:checkout-api
env:prod
version:2027.01.17
```

Distinguish between:

- Service is the object whose identity you are defining.
- Environment is the deployment context to filter by when viewing data.
- Version is the change context across releases.

Do not create a new entity for every version just to record each deployment. First define what the organization considers a “service” and apply a consistent convention.

If the architecture truly has independent services per environment or region, make an explicit naming and modeling decision rather than inferring from a set of tags.

### 4.4. Inferred entities must follow the actual inferred identifier

For datastores or queues inferred from telemetry, do not assume the team's preferred name is the identifier Datadog is using.

Reconciliation workflow:

```text
1. Open the discovered entity.
2. Note its actual kind and identifier.
3. Inspect the source or related peer tags.
4. Add metadata or use supported naming rules.
5. Confirm telemetry is linked to the right object.
```

Do not create an extra nicely named datastore and assume it has merged with the inferred datastore. The declared object and the observed object may remain separate.

## 5. Catalog is populated from multiple sources

### 5.1. Auto-discovery from telemetry

Catalog can discover entities from APM, USM, and RUM; APM/USM also infer dependencies such as datastores, queues, or external providers even when they are not directly instrumented. RUM provides frontend apps. [Discover Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/discover_entities/).

What gets discovered depends on telemetry quality and coverage. Not seeing an edge on the map is not enough to conclude there is no dependency.

A job that runs only at month-end might not appear in the currently viewed time range. An uninstrumented call path might not provide sufficient evidence.

### 5.2. Declaring entities and adding metadata

You can declare entities via the UI or manage definitions as code, then import via GitHub, GitLab, Terraform, or the appropriate API. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/).

Declarative definitions are useful when:

- The component does not yet have telemetry.
- Ownership and documentation need to be added.
- You want to model a known system or relationship.
- You want to keep definitions alongside the review workflow in a repository.

Declaring a service does not install the Agent, instrument the application, or generate traces on its own. It only creates or enriches the object with metadata according to the configured import mechanism.

### 5.3. Importing from other inventories

Catalog supports importing from sources such as Backstage or ServiceNow. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/).

When another inventory already exists, decide upfront:

```text
Which source manages identity?
Which source manages ownership?
Which source manages links and descriptions?
Which fields are enriched in Datadog?
Who resolves conflicts when two sources differ?
```

A technically successful sync pipeline does not prove the data semantics are consistent.

### 5.4. Choosing an authoritative source to avoid overwrites

Datadog notes that updating the same definition via source code integration and the API can cause unintended overwrites. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/).

Example management decision:

```text
Checkout definition:
  managed via repository.

Changing ownership:
  edit in the reviewed definition.

Verification:
  inspect Catalog after that source syncs.

Without agreement:
  avoid having another API job periodically write back the old owner.
```

This principle makes data explainable and provides a clear place to make edits.

## 6. Reading the v3 definition structure

### 6.1. Main sections

The base v3 schema requires `apiVersion`, `kind`, and `metadata`; sections such as `spec`, `integrations`, `datadog`, or `extensions` serve specific contexts. [Datadog Entity Schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/entity.schema.json).

```yaml
apiVersion: v3
kind: service
metadata:
  name: checkout-api
spec:
  lifecycle: production
```

The YAML has a structure similar to familiar resource declarations, but this is a Catalog definition. It is not a Kubernetes Deployment and does not deploy workloads.

### 6.2. Metadata and spec

| Section | Answers | Example |
| --- | --- | --- |
| apiVersion | Which schema version does the definition use? | v3 |
| kind | What kind of entity is this? | service |
| metadata.name | What is the technical identity? | checkout-api |
| metadata.displayName | What is the human-readable name? | Checkout API |
| metadata.owner | Which team is responsible? | checkout-platform |
| metadata.links | Where are docs and source code? | runbook, repo |
| spec.lifecycle | Which lifecycle stage is it in? | production |
| spec.tier | How critical is it per conventions? | "1" |
| spec.dependsOn | Which entities does it depend on? | datastore:orders-postgres |
| spec.componentOf | What object is it a component of? | system:checkout |

These relationship fields are supported in the v3 service schema. [Datadog Service Schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/service.schema.json).

`tier` and `lifecycle` need shared conventions. If each team interprets tier “1” differently, the value may pass schema validation yet be hard to use for prioritization.

### 6.3. kind and type do not have the same meaning

Example:

```text
kind: service
spec.type: web
```

`kind` selects the entity kind. `spec.type` describes the service type in the definition.

Do not change `kind` to `web` just because it is a web service. Also do not assume every field named “type” across Datadog products carries the same meaning.

### 6.4. A service definition with sufficient context

```yaml
apiVersion: v3
kind: service
metadata:
  name: checkout-api
  displayName: Checkout API
  description: Tiep nhan yeu cau dat hang va dieu phoi xac nhan thanh toan.
  owner: checkout-platform
  additionalOwners:
    - name: platform-operations
      type: operator
  tags:
    - domain:commerce
    - product:checkout
  contacts:
    - name: Checkout support
      type: email
      contact: checkout@example.com
  links:
    - name: Checkout runbook
      type: runbook
      url: https://docs.example.com/runbooks/checkout
    - name: Checkout source
      type: repo
      url: https://git.example.com/commerce/checkout
spec:
  lifecycle: production
  tier: "1"
  type: web
  languages:
    - java
  dependsOn:
    - datastore:orders-postgres
    - queue:order-events
  componentOf:
    - system:checkout
```

Metadata fields such as owner, additionalOwners, contacts, and links are described in [Metadata Schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json). The URLs and email in the example are placeholders to be replaced with real internal sources.

This is an illustrative definition. It has not verified that the datastore and queue names match entities inferred from the organization's telemetry.

### 6.5. Reading YAML through operational questions

From the example, readers should be able to answer:

```text
What does the component do?
  receives and coordinates order requests.

Who is primarily responsible?
  checkout-platform.

Who supports operations?
  platform-operations.

Which docs should be viewed?
  runbook and source links.

Which system does it belong to?
  checkout.

What does it depend on?
  orders-postgres and order-events as declared.
```

If reality differs from the YAML answers, update the data at the chosen authoritative source. A valid schema does not prove the content is still accurate.

## 7. Modeling a Checkout system

### 7.1. Declaring the set of components

The v3 system schema uses `spec.components` to list components. [Datadog System Schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/system.schema.json).

```yaml
apiVersion: v3
kind: system
metadata:
  name: checkout
  displayName: Checkout System
  description: Cac thanh phan phuc vu luong dat hang.
  owner: checkout-platform
spec:
  lifecycle: production
  tier: "1"
  components:
    - service:checkout-api
    - service:checkout-worker
    - queue:order-events
    - datastore:orders-postgres
```

This list states that these objects participate in the system. It does not state that every component calls every other component directly.

### 7.2. Adding the referenced entities

Minimal example for the remaining entities:

```yaml
apiVersion: v3
kind: service
metadata:
  name: checkout-worker
  owner: checkout-platform
spec:
  lifecycle: production
  dependsOn:
    - queue:order-events
    - datastore:orders-postgres
  componentOf:
    - system:checkout
---
apiVersion: v3
kind: queue
metadata:
  name: order-events
  owner: messaging-platform
---
apiVersion: v3
kind: datastore
metadata:
  name: orders-postgres
  owner: database-platform
```

The definitions use hypothetical names and owners. Before importing, reconcile against existing entities to avoid creating a parallel object for an already-discovered component.

In practice, queue and datastore metadata should also include appropriate descriptions, documentation, and contact channels.

### 7.3. Two diagrams for two relationship types

**Component organization**:

```mermaid
flowchart TB
    S[system:checkout]
    S --> A[service:checkout-api]
    S --> W[service:checkout-worker]
    S --> Q[queue:order-events]
    S --> D[datastore:orders-postgres]
```

Arrows in the diagram above mean the system includes the component.

**Illustrative processing flow**:

```mermaid
flowchart LR
    U[Frontend Checkout] --> A[checkout-api]
    A --> D[(orders-postgres)]
    A --> Q[order-events]
    Q --> W[checkout-worker]
    W --> D
```

Arrows in the second diagram illustrate processing or data transfer direction. It is not by itself a snapshot of an observed dependency map.

Labeling diagrams helps prevent readers from inferring runtime call direction from a system's component list.

### 7.4. Observed relationships and declared relationships

The v3 entity model supports declared relationships to supplement the topology inferred from APM and USM. [Datadog Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/).

Example:

```text
Observed:
  recent traces show checkout-api calling orders-postgres.

Declared:
  checkout-worker depends on order-events per architecture.

Things to check:
  was the worker active during the viewed window?
  does instrumentation capture that processing path?
```

A declared relationship must be maintained when architecture changes. An observed relationship must be understood by its source and time range.

### 7.5. Shared components need their own ownership

A database may be operated by team database-platform while belonging to the Checkout functional flow. There is no contradiction here.

Responsibilities can be separated:

| Object | Responsible team in the example |
| --- | --- |
| Checkout system | Coordinates Checkout functionality and quality goals |
| checkout-api | Service code and operations |
| order-events | Messaging platform or agreed owner |
| orders-postgres | Datastore operations within scope of responsibility |

System membership does not automatically transfer all responsibility to the same team.

## 8. Ownership must lead to people who can take action

### 8.1. An owner is a responsibility link

Datadog recommends using Teams and keeping handles exact when declaring ownership. You can set a primary owner and add other owners when needed. [Define ownership for Catalog entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/ownership/).

Example:

```text
Team name:
  Checkout Platform.

Team handle:
  checkout-platform.

Entity owner:
  checkout-platform per supported reference conventions.
```

If YAML uses a name different from the actual Team, readers may see an owner string while the required link does not work as expected.

### 8.2. Owner, contact, and on-call schedule must be distinguished

```text
Owner:
  the team responsible for the entity.

Contact:
  how to reach out or where to find support.

On-call schedule:
  who is currently responsible for responding right now.

Notification target:
  where alerts are actually routed in configuration.
```

Adding an owner does not mean every monitor has been configured to route to the right people. Check notification flows and on-call setup if you want to use ownership during incident response.

### 8.3. Avoid overly vague ownership

A service with multiple stakeholders still needs clarity on who is primarily responsible for common decisions.

Example:

```text
Checkout code error:
  team checkout-platform leads.

PostgreSQL operational error:
  team database-platform collaborates.

Unclear integration error:
  Checkout owner coordinates investigation per the runbook.
```

Having multiple owners does not replace assigning responsibility. Newcomers need to know the first step without guessing from a long list.

### 8.4. Inheritance must be verified with actual values

V3 includes metadata inheritance from referenced systems or entities. [Datadog Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/).

If used, check the effective owner, links, and values actually resolved on each component. Pay special attention to shared objects belonging to multiple systems or having their own metadata.

In this lesson, key owners are written explicitly for readability. Do not treat a system's owner as proof that every datastore already has the right operational owner.

## 9. Understand schema versions before copying examples

### 9.1. V3 and earlier versions have different structures

Some key mappings from v2.x to v3:

| Legacy structure | V3 |
| --- | --- |
| schema-version | apiVersion |
| dd-service | metadata.name |
| team | metadata.owner |
| links, contacts, description, tags at old level | Inside metadata |
| lifecycle, tier, languages, type | Inside spec |
| application used to group services | Separate system model |

These changes are documented in [Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/).

Do not mix two schemas into one document:

```text
Having apiVersion: v3
yet still placing dd-service at the root,
or placing team in the v2 structure.
```

When reading older documentation labeled Service Catalog, first determine the version and entity kind of the example.

### 9.2. Support depends on site and features

Current documentation notes Preview status for the new Catalog experience and schema v3 limitations on certain Datadog sites. [Datadog Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/).

When practicing:

1. Confirm your organization's site and UI.
2. Check which definition version is accepted.
3. Use the corresponding schema.
4. If v2.x already exists, plan migration separately.
5. Do not replace the entire inventory just because this lesson uses v3.

The model of identity, ownership, and relationships remains valuable even when an organization does not yet use all v3 capabilities.

### 9.3. Schema validation and semantic checks are two different tasks

Schema validation can catch missing fields, misplaced fields, or mismatched value types.

It does not guarantee:

- The team handle exists and is still accurate.
- The runbook is accessible.
- The service name matches telemetry.
- Declared dependencies match architecture.
- The tier reflects actual criticality.
- Data is fresh enough for investigation.

A schema-valid definition is a necessary technical condition. For Catalog to be useful, add verification of content and usability.

## 10. Using Catalog to start investigations and view changes

### 10.1. From entity to signals

Suppose an on-call engineer receives a slow Checkout alert:

```text
1. Open the right service entity.
2. Select the right environment or data scope.
3. Check the owner and runbook.
4. View latency, traffic, errors, and related monitors.
5. Check dependencies showing corresponding behavior.
6. Open logs/traces for the same time window.
```

Catalog provides the context to start. Logs, metrics, and traces remain the place to inspect behavior and concrete evidence.

### 10.2. Wrong entity identity misleads investigation

Example:

```text
Alert:
  service:checkout-api, env:prod.

Wrong entity opened:
  a checkout-backend object not linked to telemetry.

Result:
  has an owner but shows no data needed for investigation.
```

Do not conclude a service has no errors just because the wrong entity opened lacks charts. Reconcile name, kind, and source first.

### 10.3. Recent changes near an incident are a lead, not a root-cause conclusion

A reliability view can help surface whether a component had a recent deploy or failing monitors. [Datadog Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/).

If a deploy occurred before latency increased, that is a hypothesis to test:

```text
Deployment:
  new version at 14:00.

Signal:
  latency increased at 14:05.

Things to compare:
  which version is receiving traffic?
  which dependency is slow?
  which region is affected?
  does rollback or a config change alter the trend?
```

Catalog helps connect software context with observability. It does not by itself prove a deploy caused every nearby fluctuation.

### 10.4. Dependency relationships help scope investigations

If checkout-api depends on orders-postgres and both show abnormal behavior, the on-call engineer has an additional direction to inspect.

However, a dependency graph does not mean every error propagates across every edge. Inspect requests, queries, queue lag, or traces matching the current situation.

Maintain the distinction between “has a relationship” and “has evidence of impact along that relationship”.

## 11. Practicing creating a small inventory

### 11.1. Start from questions, not from hundreds of entities

Choose one capability:

```text
Checkout:
  one system;
  two services;
  one queue;
  one datastore.
```

Questions to answer:

- Where does a newcomer find the owner?
- What is the first runbook?
- Which services send and receive events?
- Which datastore needs coordination when errors occur?
- Which name is used to filter telemetry?

If a small model cannot answer these, scaling across the whole organization will magnify the problem.

### 11.2. Prepare an identity table

| Kind | Planned name | Identity verification source | Planned owner |
| --- | --- | --- | --- |
| system | checkout | Functional grouping decision | checkout-platform |
| service | checkout-api | telemetry service tag | checkout-platform |
| service | checkout-worker | telemetry service tag | checkout-platform |
| queue | order-events | Actual queue entity or identifier | messaging-platform |
| datastore | orders-postgres | Actual datastore entity or identifier | database-platform |

The “verification source” column helps avoid building an inventory of names the team merely imagined.

### 11.3. Create via UI or prepare a definition

The UI provides **Catalog Setup & Config → Create a New Entry → Kind**, letting you enter metadata and inspect the generated YAML/JSON. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/).

In a permitted environment:

1. Search for an existing entity first.
2. Select the appropriate kind.
3. Enter the exact identifier name.
4. Add the owner and key links.
5. Inspect the definition and schema errors.
6. Save if within the permitted practice scope.
7. Reopen the entity to verify.

If the task is design-only, completing the table and illustrative YAML is sufficient; there is no need to create real resources.

### 11.4. Check both metadata sources and telemetry sources

After the entity is imported in the exercise, verify:

```text
Identity:
  right kind and name.

Metadata:
  right owner and links.

Authoritative source:
  know where to edit the definition.

Telemetry:
  right service and viewed scope.

Relationships:
  distinguish system membership and dependencies.

Limitations:
  what is not yet instrumented or lacks data.
```

An entity without telemetry can still be useful for an inventory. Explicitly record that status so readers do not expect data that has not been collected.

## 12. Keeping Catalog useful across the software lifecycle

### 12.1. Software changes should accompany related metadata updates

Events that should trigger a definition review:

- Transferring ownership to another team.
- Renaming a service or instrumentation.
- Splitting or merging services.
- Changing databases, queues, or interfaces.
- Moving repositories or runbooks.
- Moving a component to deprecated status.
- Decommissioning a component.

Not every deploy requires editing Catalog. Update it when identity, responsibility, documentation, or architectural model changes.

### 12.2. A definition source needs an owner

Record template:

```text
Entity:
  service:checkout-api.

Definition source:
  repository and managed path.

Responsible team:
  checkout-platform.

Review triggers:
  changes in ownership, naming, dependencies, or lifecycle.

Verification:
  actual entity matches definition and telemetry.
```

This helps fix errors at the right source, avoiding UI edits that get overwritten back to old values by an automated source.

### 12.3. Metadata supports cost discussions but is not full allocation by itself

Knowing the owner and system helps identify whom to talk to when telemetry or infrastructure costs rise.

However, a Catalog tag does not by itself prove every log, trace, or resource has been accurately cost-allocated. Drawing conclusions requires corresponding data and attribution mechanisms.

In operations:

```text
Catalog:
  identifies components and responsibilities.

Cost/ingestion data:
  identifies growth sources and volume.

Decision:
  chooses adjustments that preserve needed observability.
```

### 12.4. Choose completion criteria tied to actual work

A set of internal criteria for a small inventory might be:

| Criterion | Evidence |
| --- | --- |
| Consistent identity | Entity matches telemetry |
| Actionable owner | Team exists and accepts responsibility |
| Investigation path | Appropriately scoped runbook or dashboard |
| Definition source | Clear place to edit and change history |
| Useful relationships | Explains functional flow |
| Clear limitations | Known un-observed gaps |

These are practical criteria proposed by this lesson, not a claim that all default Scorecard rules check these items.

## 13. Modeling and handoff exercise

### 13.1. Part A: classifying objects

For the following items, choose how to represent them and explain:

```text
An API handling order placement.
A public interface consisting of multiple endpoints.
A shared database.
An event-delivery queue.
A web application using RUM.
The entire Checkout capability.
A newly deployed version.
A runbook document.
```

Note that a version and a runbook do not have to be entities. They may be change context or metadata on another object, depending on needs.

### 13.2. Part B: mapping two relationship types

Draw separately:

```text
Organizational relationship:
  which components belong to system Checkout?

Dependency relationship:
  which component needs which component to work?
```

Mark each relationship as architecturally declared or confirmed by telemetry. If evidence is missing, mark what needs verification.

### 13.3. Part C: finding errors in a hypothetical inventory

Suppose:

```text
APM uses checkout-api.
Definition uses checkout-backend.
Owner is Checkout Team, while the Team handle is checkout-platform.
Runbook points to an outdated document.
System includes the database but not the queue.
Worker is not instrumented yet.
```

For each issue, record:

- Impact during investigation.
- Source that needs fixing.
- Evidence confirming the fix worked.
- Remaining limitations after the fix.

You do not need to instrument the worker right away during the modeling exercise. Separate metadata work from data collection work.

### 13.4. Handoff template

```text
System:
  checkout.

Entities:
  list of verified kinds and names.

Owners:
  primary team and collaborating parties.

Definitions:
  authoritative source and schema version.

Relationships:
  system membership and dependencies.

Observability:
  linked telemetry, scope, and missing parts.

Investigation:
  runbook, dashboard, and source code.

Next maintenance:
  which changes require updating the definition.
```

A newcomer receiving the handoff should be able to find the right component and start investigating without asking about the entire architecture again.

## 14. Common misconceptions

| Misconception | Appropriate understanding |
| --- | --- |
| Catalog is only a list of APM services | The entity model also includes system, API, datastore, queue, frontend, and custom types |
| One entity always equals one container | Entities represent objects per the management model |
| Declaring YAML automatically creates traces | Metadata and instrumentation are two separate tasks |
| Matching displayName is enough | Technical identifiers must match telemetry sources |
| Every version must have its own entity | Version is typically change context modeled intentionally |
| Belonging to the same system means calling each other | Membership and dependency are two different relationships |
| A declared edge proves current traffic exists | Check the source and observation window |
| Having an owner means all alerts reach the right on-call schedule | Check notification channels and configuration |
| Valid schema means metadata is still accurate | Verify content and usability |
| Updating the same definition from multiple sources always merges | Overwrites can occur; a clear authoritative source is needed |
| Not seeing an entity means the component does not exist | It may not yet be discovered, imported, or declared |
| More metadata is always more useful | Prioritize data that serves actual questions and actions |

Catalog is valuable when **identity connects to telemetry, ownership leads to responsibility, and relationships guide investigation**. Starting with a small model, using the right schema, and keeping data aligned with the software lifecycle builds the foundation for analyzing changes and operating systems based on data.
