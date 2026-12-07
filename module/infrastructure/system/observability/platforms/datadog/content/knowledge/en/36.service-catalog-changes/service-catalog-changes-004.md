# Discovering entities from telemetry and proactively enriching metadata

A service appears in Catalog with latency and error rate, yet has no owner or runbook. A database is visible through application calls, yet its name is hard to understand. A critical cron job has no traces yet and does not appear where operations teams search.

Three situations call for different approaches. **Discovery from telemetry identifies observed activity; proactive metadata explains the object, responsibility, and how to operate it.** Catalog is useful when both parts are linked under the right identity.

This lesson belongs to the Catalog and changes content in Datadog. Its focus is the workflow from a discovered entity to an entry with a verifiable owner, documentation, and telemetry link.

After this lesson, you can:

- Distinguish auto-discovered entities, inferred dependencies, and proactively declared entities.
- Identify the data source making an entity appear.
- Reconcile names of services, frontends, datastores, and queues before adding metadata.
- Add owner, contact, runbook, and repository without creating unintended duplicates.
- Choose a definition management source and verify synchronization.
- Troubleshoot cases with an entity missing data, or telemetry missing the expected entity.

Service names, tags, URLs, and YAML in this lesson are self-constructed examples. Illustrative definitions use v3; when practicing, use the schema and features supported by your organization's Datadog site.

## 1. Distinguishing discovery from data enrichment

### 1.1. Two foundational questions

```text
Discovery:
  which objects is the system currently observing?

Enrichment:
  what does that object do, who owns it,
  and which documentation should be viewed when issues occur?
```

An entry with telemetry but no owner can still assist technical analysis. Yet when response is needed, on-call engineers struggle to know who is responsible.

An entry with an owner and runbook yet no telemetry is still useful for an inventory. However, it is not enough to draw conclusions about runtime quality.

### 1.2. Three input types to recognize

| Input type | What already exists | What still needs verification |
| --- | --- | --- |
| Entity discovered from observed service | Identity and some activity data | Metadata, scope, and whether naming is consistent |
| Inferred dependency | Caller-side evidence of the dependency | Peer identity, owner, and level of direct observation |
| Proactively declared entity | Component definition per inventory | Which telemetry source will link, what current limitations exist |

These types can complement one another. A datastore inferred from APM can be enriched with metadata without turning it into a separate object under a different name.

### 1.3. General workflow

```mermaid
flowchart LR
    A[Telemetry or known inventory] --> B[Find existing entity]
    B --> C[Reconcile kind and identity]
    C --> D[Identify source and observation scope]
    D --> E[Enrich metadata]
    E --> F[Verify entity after sync]
    F --> G[Record owner and definition location]
```

Identity reconciliation comes before adding metadata. Skipping it can create a well-documented entry sitting alongside the entity holding real data.

## 2. Which telemetry sources help discover entities?

### 2.1. APM, USM, and RUM

Catalog automatically discovers entities from APM, Universal Service Monitoring, and RUM. APM/USM can identify services, datastores, queues, inferred dependencies, and endpoints; RUM provides frontend apps. [Discover Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/discover_entities/).

Example:

```text
APM:
  checkout-api and dependencies identified from traces.

USM:
  services and relationships observed across the application network.

RUM:
  frontend application sending user-experience data.
```

Simply installing the Datadog Agent does not mean every telemetry type and every component appears automatically in full. Check which sources are actually configured.

### 2.2. Instrumentation affects result quality

APM uses traces and related data to discover entities and dependencies. USM observes golden signals and dependencies using eBPF without requiring application code instrumentation. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/).

For example, an outbound span with complete database attributes helps identify the datastore better than a generic span lacking a target.

An application service with a stable name helps teams find data and attach metadata. Names changing per pod or version can make the inventory hard to read if they do not fit the chosen service model.

### 2.3. An inferred dependency is not a directly instrumented dependency

Datadog analyzes outbound requests from instrumented services to infer databases, queues, or external APIs, even when the dependency itself is not instrumented. [Inferred services](https://docs.datadoghq.com/tracing/services/inferred_services/).

Example:

```text
checkout-api is instrumented.
It calls PostgreSQL.

Observable from checkout-api's side:
  calls, duration, and errors on the client side.

Not automatically proven to exist:
  monitoring of all internal database queries,
  lock data, or all database processes.
```

When seeing a datastore in Catalog, determine the insight source before expecting deep internals data.

### 2.4. Performance views depend on the discovery source

If an entity is discovered only via USM, the performance view uses USM metrics. If APM exists, the view uses APM trace metrics per Catalog mechanics. [Discover Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/discover_entities/).

Therefore, two entities in the same list may not offer the same level of investigative detail.

In practice records, note:

```text
Entity source:
  APM / USM / RUM / import / definition.

Available data:
  metrics, traces, logs, or metadata.

Missing data:
  parts not yet collected or not yet linked.
```

### 2.5. Not seeing an entity does not prove the component does not exist

Hypotheses to check:

- No activity occurred within the viewed window.
- Data is going to another organization or site.
- Name or tag differs from what the team is searching for.
- Collection source is not enabled.
- Spans lack attributes needed to infer the dependency.
- Component only has metadata in another inventory.
- Entity already exists under another kind or another inferred identifier.

Start with a specific hypothesis rather than creating a new definition immediately just because searching by a preferred name returned nothing.

## 3. Reconciling identity before adding metadata

### 3.1. Definition name must match the source to link

To automatically correlate an entity with telemetry, the name in the definition must match the source's primary identifier. For most services, that is the `service` tag value. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/).

Example:

```text
Telemetry:
  service:checkout-api

Definition:
  kind: service
  metadata.name: checkout-api
```

If setting `metadata.name: checkout-backend`, an explicit identity decision or remapping is needed. Adding `displayName: Checkout API` alone does not fix that technical link.

### 3.2. Unified Service Tagging keeps context consistent

Unified Service Tagging uses three tags `env`, `service`, and `version` to connect telemetry and view data by environment or release. `version` is expected to change per deployment. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Example configuration values for an application using a Datadog SDK:

```text
DD_SERVICE=checkout-api
DD_ENV=prod
DD_VERSION=2027.02.03
```

These are illustrative values only. Setting variables does not install the SDK, enable log collection, or fully configure every source.

If logs use `checkout` while traces use `checkout-api`, Catalog metadata does not automatically guarantee all links match. Check naming at data collection or processing points.

### 3.3. Separate technical names from human-readable names

Metadata schema includes `name`, `displayName`, owner, links, and contacts; some attributes like ID are managed by Datadog. [Metadata Schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json).

```yaml
metadata:
  name: checkout-api
  displayName: Checkout API
```

Display names help humans read. Technical identities connect the right objects. Keep those two roles separate.

### 3.4. Build a source reconciliation table

| Planned object | Kind | Observed identifier | Evidence to record |
| --- | --- | --- | --- |
| Checkout API | service | checkout-api | service tag and one representative trace |
| Order worker | service | order-worker | Data from most recent run |
| Orders database | datastore | Take directly from inferred entity | Active peer identity |
| Event queue | queue | Take directly from inferred entity | Peer identity and related spans |
| Checkout Web | frontend | RUM app name or ID | Application in Manage Applications |

This table does not require storing sensitive data. The goal is recording connection points and verification locations clearly enough for someone else to double-check.

## 4. Understanding names of inferred datastores and queues

### 4.1. Span attributes are mapped to peer tags

Datadog uses span attributes to generate `peer.*` tags for inferred entities. For example, database attributes contribute to `peer.db.name`, while messaging attributes contribute to `peer.messaging.destination`. [Inferred services](https://docs.datadoghq.com/tracing/services/inferred_services/).

Illustrative table:

| Meaning | Common peer tag |
| --- | --- |
| Database name | peer.db.name |
| Database management system | peer.db.system |
| Messaging destination | peer.messaging.destination |
| Messaging system | peer.messaging.system |
| Target host | peer.hostname |

Actual attributes depend on instrumentation and collection paths. Do not add a peer tag into Catalog metadata expecting it to substitute for missing span data.

### 4.2. Inferred entity names may be a combination of peer tags

Definitions for inferred datastores or queues must match the exact peer identity APM uses. Native entities documentation illustrates names formatted as combinations of peer tags, differing from manually declared entity names. [Native Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/native_entities/).

Hypothetical example reconciled on an entity:

```text
Datastore identity:
  peer.db.name:orders,peer.db.system:postgresql

Queue identity:
  peer.messaging.destination:order-events
```

This illustrates identifier format, not a mandatory formula for every PostgreSQL instance or queue.

The safe way to do the exercise is copying the exact identifier of the existing entity rather than guessing from a dashboard title or host name.

### 4.3. Example adding metadata to an inferred datastore

```yaml
apiVersion: v3
kind: datastore
metadata:
  name: "peer.db.name:orders,peer.db.system:postgresql"
  displayName: Orders PostgreSQL
  description: Luu trang thai don hang cua luong Checkout.
  owner: database-platform
  links:
    - name: Orders database runbook
      type: runbook
      url: https://docs.example.com/runbooks/orders-db
spec:
  lifecycle: production
  tier: "1"
```

The `name` value is appropriate only if it matches the exact inferred entity in the practice environment. URL and owner are placeholders.

If you manually declare a datastore named `orders-postgres`, you are assigning a different identity. Do not assume two identities merge automatically simply because both describe the same physical database.

### 4.4. Example for a queue

```yaml
apiVersion: v3
kind: queue
metadata:
  name: "peer.messaging.destination:order-events"
  displayName: Order Events Queue
  description: Truyen su kien don hang cho cac worker xu ly.
  owner: messaging-platform
  links:
    - name: Order event operations
      type: runbook
      url: https://docs.example.com/runbooks/order-events
```

Identity still needs confirmation. An identical queue name across multiple systems or environments requires inspecting full context before assigning an owner or runbook.

### 4.5. Metadata does not unlock deeper observability products on its own

A datastore can display additional Database Monitoring data when that source is enabled; a queue can display additional Data Streams Monitoring data when configured. Without them, the page may still rely on inferred trace data. [Native Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/native_entities/).

Adding metadata is not equivalent to deploying DBM or DSM. Record those two workstreams separately to plan accurately.

## 5. Checking the inference path when a dependency has not appeared

### 5.1. Start from a real call

For instance, a database does not appear as expected:

```text
1. Find a Checkout request that accesses the database.
2. Open the trace and related outbound span.
3. Check the source service name.
4. Check present database or peer attributes.
5. Reconcile against entities created from that source.
```

If the trace only contains high-level spans without recording database calls, there is insufficient evidence to expect Catalog to infer the datastore.

### 5.2. Check Agent, SDK, or Collector per the active path

Agent v7.60.0 and above enable the configurations needed for inferred services by default per documentation. For older Agents or OpenTelemetry Collector paths, follow corresponding guides; inference configuration across paths can differ. [Inferred services](https://docs.datadoghq.com/tracing/services/inferred_services/).

Do not paste an Agent's `apm_config` setting into a Collector and treat that as completion.

In the investigation record, note:

```text
Ingestion path:
  SDK → Agent → Datadog
  or
  OpenTelemetry → Collector → Datadog.

Relevant versions:
  record running versions.

Evidence:
  whether spans have the required attributes.

Next step:
  consult the exact documentation for that path.
```

### 5.3. Do not use arbitrary service overrides to make dependencies look cleaner

An auxiliary service name generated from an integration or override can make the inventory hard to understand. Before changing it, determine whether it is a real organizational service or how instrumentation historically named outbound operations.

The goal is keeping the model consistent, not renaming things merely to reduce entity count. Existing assets using the old name, such as monitors or dashboards, must be accounted for when making changes.

### 5.4. Record limitations when data is insufficient

A sound conclusion:

```text
Could not confirm the dependency in telemetry for the viewed window.
Architecture declares a database dependency.
Need to check outbound call instrumentation and actual activity.
```

This phrasing keeps architecturally known relationships separate from relationships backed by observational evidence.

## 6. Reconciling frontends discovered from RUM

### 6.1. Use the RUM application identity

A frontend entity can link via the RUM application's name or ID. You can retrieve the info in Manage Applications or start from an existing frontend in Catalog. [Native Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/native_entities/).

Example using a reconciled name:

```yaml
apiVersion: v3
kind: frontend
metadata:
  name: checkout-web
  displayName: Checkout Web
  description: Giao dien dat hang cho nguoi dung.
  owner: frontend-commerce
  links:
    - name: Frontend runbook
      type: runbook
      url: https://docs.example.com/runbooks/checkout-web
spec:
  type: browser
  lifecycle: production
```

If using ID, documentation shows the name format `rum_application:<APPLICATION_ID>`. Choose the identification matching the actual entity; do not create both and assume they are one.

### 6.2. Do not look only at display name

A RUM app and a backend service may both contain the word “Checkout”. They remain two different objects, with potentially different data sources and owners.

Comparison table:

```text
Frontend:
  RUM app name/ID, user-experience data.

Backend:
  service tag, request-processing data.

Linkage:
  confirm via configuration and appropriate data,
  not solely because display names look similar.
```

When investigating slowness, frontend shows what users experience; backend shows what the application processes. Catalog metadata needs to direct the right people to the right source.

## 7. Importing entities from logs and infrastructure telemetry

### 7.1. Not every source follows the exact same flow

Besides APM/USM/RUM, Catalog has import flows from sources such as logs or infrastructure metrics containing appropriate service identifiers. In **Import Entries**, Datadog looks for valid `DD_SERVICE` values and imports them as `kind:service`. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/).

Do not assume a log line with any application-name field will automatically become an entity as intended. Check the actual source used by the import flow and the recognized tags.

### 7.2. Check tag quality before importing

Suppose data contains these values:

```text
checkout-api
order-worker
test-temp-123
unknown
container-7f6d9
```

Not every value should be treated as a business-meaningful service. Ask:

- Is the name stable across deployments?
- Is this a real service or a container instance?
- Are there values caused by unintended default configs?
- Is the service within inventory scope?
- Does the same component appear under multiple spellings?

The import flow reflects input data. It does not replace standardizing naming.

### 7.3. Scoped import practice workflow

In a permitted environment:

1. Pick one source and a small, well-understood set of services.
2. Write down the expected names.
3. Open Catalog Setup/Import Entries.
4. Select the appropriate data source.
5. Review discovered entries before importing.
6. Reconcile against existing entities.
7. After import, add metadata for objects needing management.

Imported entries may expire if they have not been enriched with metadata such as owner or contacts. [Discover Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/discover_entities/).

Therefore, importing is not the final step of the inventory workflow.

### 7.4. Avoid expanding beyond the target

Suppose you only need to register two workers lacking APM. There is no need to import thousands of service values from all logs just to be sure you found them.

A small scope helps:

```text
Verify each name individually.
Confirm the right owner.
Locate the telemetry source.
Spot duplicate entries or wrong names.
Keep metadata enrichment completable.
```

Once the workflow yields clear results, expand by service group or standardized source.

## 8. Adding metadata by operational priority

### 8.1. The first fields should help responders act

| Metadata | Practical value to provide |
| --- | --- |
| Description | Functionality and boundaries of the component |
| Owner | Responsible team |
| Contact | How to reach support |
| Runbook | Steps for handling common scenarios |
| Repository | Where to find source code or config |
| Dashboard | Appropriately scoped observability data |
| Lifecycle | Whether component is experimental, production, or deprecating |
| Tier | Criticality level per shared convention |

Metadata should be added together with someone who understands the service. A well-formed link pointing to an obsolete document does not help responders act.

### 8.2. Service enrichment template

Suppose entity `service:checkout-api` already has APM:

```yaml
apiVersion: v3
kind: service
metadata:
  name: checkout-api
  displayName: Checkout API
  description: Xu ly yeu cau dat hang va tra ket qua xac nhan.
  owner: checkout-platform
  tags:
    - domain:commerce
    - product:checkout
  contacts:
    - name: Checkout support
      type: email
      contact: checkout@example.com
  links:
    - name: Checkout incident runbook
      type: runbook
      url: https://docs.example.com/runbooks/checkout-api
    - name: Checkout source
      type: repo
      url: https://git.example.com/commerce/checkout
    - name: Checkout service dashboard
      type: dashboard
      url: https://observability.example.com/checkout
spec:
  lifecycle: production
  tier: "1"
```

Metadata fields are structured per [Metadata Schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json). Example URLs and contact must be replaced with real sources.

The goal is enriching the reconciled entity, not creating a second service under another name.

### 8.3. Owner must match a real Team

When managing via files, the handle in metadata must match a Datadog Team. Datadog recommends using teams, with a primary owner and additional owners when needed. [Define ownership for Catalog entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/ownership/).

Example:

```text
Team name:
  Checkout Platform.

Handle:
  checkout-platform.

Metadata:
  owner: checkout-platform.
```

Check the link to the Team after import. Do not only verify that the owner string appears on screen.

### 8.4. Documentation needs the right context

A Checkout runbook may need to specify:

- How to select the environment.
- Starting dashboard or query.
- Key dependencies.
- Rollback or coordination scenarios.
- Who is responsible for updates.

Do not copy the entire runbook into the description. Description helps identify the component; links take readers to the right guides.

### 8.5. Metadata tags do not automatically fix telemetry tags

Adding `product:checkout` or `env:prod` to the definition does not prove every span, log, and metric carries that tag.

Separate the tasks:

```text
Metadata:
  organizes and describes the entity.

Telemetry tagging:
  defines the context of collected data.

Correlation:
  verifies the two meet at the right identity.
```

If you need to filter logs by a tag, verify the tag actually exists in logs rather than only looking at the definition.

## 9. Choosing a definition management source and verifying sync

### 9.1. UI for guided operations

Catalog allows creating or editing metadata via UI, selecting Kind, and viewing YAML/JSON; the editor can highlight invalid data. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/).

An exercise adding an owner:

```text
Open the verified entity.
Check the current definition source.
Choose an edit method matching the authoritative source.
Fill in owner and links.
Review the definition.
Save within permitted scope.
Reopen to verify.
```

If the definition is synced from a repository, editing at the source per the team's workflow keeps changes durable.

### 9.2. Managing as code for clear history

Datadog accepts `service.datadog.yaml` or `entity.datadog.yaml` files, which may contain multiple YAML documents separated by `---`. Source code integration scans repositories granted read access. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/).

Example source organization in a repository:

```text
One place managing checkout-api's definition.
One owner responsible for review.
One chosen synchronization path.
One verification step after changes.
```

Every repository does not have to contain only one entity. What matters is knowing which file is the authoritative source for each object.

### 9.3. Avoid multiple writers updating one definition

Datadog notes that using both source code integration and the Definition API for the same service can cause unintended overwrites. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/).

Example workflow failure:

```text
09:00:
  owner is edited in the UI.

09:10:
  an API job re-runs old data.

09:15:
  users see the owner reverted to before.
```

Before blaming cache, find the writer source and most recent sync. If multiple sources genuinely need to participate, establish clear field-management rules and responsibilities.

### 9.4. Check ingestion errors in the right place

For definitions imported via GitHub integration, documentation instructs searching validation errors in Event Management using `source:software_catalog` and `status:error`. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/).

Example filter:

```text
source:software_catalog status:error
```

Select a timeframe covering the sync run. Not seeing an event in a few minutes viewed is insufficient to conclude the entire pipeline is healthy.

### 9.5. Separate file acceptance from telemetry correlation

A definition can pass schema validation yet still mismatch data names. Thus, two separate outcomes are needed:

```text
Definition:
  accepted and stored with the right content.

Correlation:
  that entity displays or leads to the right telemetry.
```

If only the first outcome exists, metadata enrichment has not yet achieved its goal of connecting observational data.

## 10. When is service remapping needed?

### 10.1. Changing displayName and remapping are different actions

```text
Display name:
  helps readers recognize the object.

Service remapping:
  changes how identity is set on telemetry via rules.
```

Datadog service remapping supports renaming, merging, splitting, or correlating telemetry by tags; rules also exist for inferred entities, datastores, and queues. [Service remapping rules](https://docs.datadoghq.com/tracing/services/renaming_rules/).

If you only want the name on the page to be easier to read, first see if `displayName` suffices. If sources scatter the same service across multiple identities, a clearer naming/correlation plan is needed.

### 10.2. Remapping affects new data at intake

Remapping rules operate at intake and do not retroactively change historical data. Monitor queries and dashboards referencing old names do not update automatically. [Service remapping rules](https://docs.datadoghq.com/tracing/services/renaming_rules/).

Example:

```text
Before rule:
  telemetry carries service:checkout-old.

After rule takes effect:
  new data is processed under the new name.

What does not happen automatically:
  old data is not wholly rewritten;
  old queries do not automatically swap names.
```

This is a change to observational data and requires checking dependent assets. Do not use remapping as cosmetic decoration for Catalog.

### 10.3. Plan before merging names

A renaming record can include:

```text
Old identity.
New identity.
Entity kind.
Exact selection condition.
Affected telemetry sources.
Monitors, dashboards, SLOs, and queries to check.
Definition and ownership after rename.
Effective timestamp.
How to compare before/after data.
```

Two entries having similar names is not enough reason to merge them. They may be two independent services or share a name while belonging to different responsibility domains.

### 10.4. Check preview scope

When creating a rule, use the appropriate entity kind and identifier tags; display name is not a service-selection key in rules. Documentation also notes preview is not necessarily an exhaustive list when tag values vary widely. [Service remapping rules](https://docs.datadoghq.com/tracing/services/renaming_rules/).

Therefore, a preview looking right on the first few lines does not prove no unintended objects match. With wildcards or broad conditions, reconcile the value set and prepared targets.

This lesson does not create real remapping rules. This section helps recognize when an issue goes beyond ordinary metadata enrichment.

## 11. Confirming the entity has operational value

### 11.1. Use a concrete test scenario

Suppose a new engineer receives an alert:

```text
service:checkout-api
env:prod
latency increased during 14:00–14:15
```

From Catalog, that person needs to:

1. Find the right entity.
2. Confirm production data and viewed time window.
3. Open the Team owner.
4. Find the appropriate runbook.
5. Navigate to related logs or traces.
6. Understand observed dependencies.

If they must guess between two entities sharing a display name, identity or descriptions need clarification.

### 11.2. Post-enrichment evidence table

| Check | Evidence to have |
| --- | --- |
| Right entity | Kind and name match reconciled source |
| Metadata saved | Definition content or entity page reflects change |
| Meaningful owner | Opens the right Datadog Team |
| Useful links | Points to docs matching component and scope |
| Telemetry linked | Representative data exists for right service/environment |
| Dependencies understood | Distinguishes inferred vs architectural declarations |
| Clear edit source | Knows managing repository, UI, or automation |
| Limitations recorded | Knows uncollected or uninstrumented parts |

Not every entity needs every product. Readers need to know what they have and what is still missing.

### 11.3. Setup Guidance helps check completeness

Catalog includes Setup Guidance to reflect configurations or data detected for an entity. This panel is not product-billing proof; a Not Detected state may relate to the entity having no corresponding activity for a period. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/).

When an item lacks data, check actual sources rather than inferring from that status that the organization has not subscribed to or installed the product anywhere.

## 12. Investigating common scenarios

### 12.1. Traces exist, yet the expected entity cannot be found

Check in order:

```text
Right organization and site?
Right active time window?
What is the actual service tag?
Is there any remapping or override?
Searching under the right entity kind?
Does the definition name match?
```

A name in a repository is not necessarily the service tag being emitted.

### 12.2. Entity and owner exist, yet no traces appear

Possibilities:

- Entity was proactively declared.
- Source only has USM or another import source.
- Instrumentation is not yet active.
- Service did not run during the viewed window.
- Data resides under another identity.
- Wrong environment or filter.

Do not delete metadata simply because traces are missing. First identify why the entity exists and what sources are available.

### 12.3. Datastore appears twice

Example:

```text
Entity A:
  identity inferred from peer tags, has data.

Entity B:
  orders-postgres, team-created metadata, has no data.
```

Reconcile both identities and sources. The solution may be enriching the right inferred entity or following a supported naming/remapping plan.

Do not arbitrarily delete one of them based on name appearance alone. Inspect references, definition sources, and related data.

### 12.4. Just-edited owner reverted

Look for:

```text
Repository source.
API jobs.
Terraform or inventory import sources.
Most recent sync time.
Who edited and where.
```

Fix at the authoritative source instead of repeating the same UI edit without resolving the cause of overwrites.

### 12.5. Imported entry disappears or lacks context

Check whether the entry has managed metadata yet, whether the telemetry source is still active, and whether you are looking at the right view.

Keep a record of objects needing proactive management. Do not treat a point-in-time discovery list as the organization's complete long-term inventory.

## 13. Practice exercise: enriching a small Checkout set

### 13.1. Hypothetical data

```text
checkout-api:
  APM exists, missing owner and runbook.

order-worker:
  logs only, with stable service identifier.

orders datastore:
  inferred from APM, name is a combination of peer tags.

order-events queue:
  inferred from outbound/consumer spans.

checkout-web:
  RUM application exists, missing repository link.

nightly-reconcile:
  known job in inventory, no telemetry yet.
```

### 13.2. Plan for each object

| Object | Suggested action in lesson |
| --- | --- |
| checkout-api | Verify service tag, enrich metadata |
| order-worker | Check logs source and appropriate import flow |
| orders datastore | Capture exact peer identity, add owner/runbook |
| order-events queue | Reconcile identity and messaging team |
| checkout-web | Match RUM app name/ID, add links |
| nightly-reconcile | Proactively declare, explicitly note no telemetry yet |

Do not assume every object is brought in by the same mechanism.

### 13.3. Prepare evidence before making changes

For each row, record:

```text
Kind.
Actual name.
Discovery source.
One piece of telemetry or inventory evidence.
Expected owner.
Authoritative definition source.
Metadata to add.
Current limitations.
```

If a name is unverified, leave its status as “needs reconciliation”. Do not finalize YAML with a guessed name and treat it as confirmed fact.

### 13.4. Scoped update exercise

In a permitted test environment:

1. Pick an existing entity.
2. Add an owner and a runbook.
3. Verify the definition is accepted.
4. Reopen the entity and check telemetry.
5. Pick another entity without data to declare proactively.
6. Note differences between the two outcomes.

You do not need to enable numerous products or generate heavy traffic to finish the exercise. The goal is proving right identity and context.

### 13.5. Handoff template

```text
Entity:
  kind and technical name.

Source:
  APM, USM, RUM, import, or definition.

Added:
  owner, contacts, and links.

Correlation:
  which data was successfully reconciled.

Definition source:
  where to edit and sync workflow.

Limitations:
  uninstrumented or missing sources.

Ongoing owner:
  team responsible for maintenance.
```

## 14. Maintaining data after initial discovery

### 14.1. Discovery is continuous; ownership needs maintenance

A new service can appear when new telemetry starts. A renamed database or a transferred worker can make old metadata invalid.

Teams should have a way to review:

- New entities without owners.
- Entities with telemetry lacking runbooks.
- Definitions no longer matching active names.
- Decommissioned components still managed.
- Names spawned by overrides or inconsistent configs.
- Potentially conflicting writers.

These are operational criteria suggested by this lesson, not a claim that a default report always covers every case.

### 14.2. Measuring completeness on a defined set

Internal snapshot example:

```text
Inspection set:
  18 production entities belonging to Checkout.

With confirmed owner:
  12.

Without confirmed owner:
  6.
```

You can report 12/18 along with the list of six items needing work. Keep the production set definition and snapshot timestamp for future comparison.

A metadata completeness rate is not by itself a service quality rate. It reflects readiness of management context against chosen criteria.

### 14.3. Keep collection costs tied to observational purpose

Missing metadata rarely calls for increasing log or trace volume. First fix owners, links, and identities on existing sources.

If evidence to infer dependencies or investigate is genuinely missing, identify what data is needed and its operational value. Do not turn up every collection source just to make the Catalog list look fuller.

## 15. Pitfalls to avoid

| Misconception | Appropriate understanding |
| --- | --- |
| Discovered entity means all metadata is right | Needs confirmed owner, docs, and responsibility |
| Inferred datastore means full DBM exists | Check available insight sources |
| Creating a definition creates traces | Instrumentation is a separate task |
| Same displayName means same entity | Check kind and identity |
| Database name in YAML only needs to be readable | Inferred entities need exact peer identity |
| Metadata tags automatically fix log/trace tags | Must verify along the telemetry path |
| Every log line with an app name becomes an entity | Check supported import flows and identifiers |
| One-time import equals complete long-term inventory | Requires metadata and lifecycle management |
| Editing UI is enough despite a rewriting pipeline | Edit at authoritative source and prevent conflicts |
| Remapping only changes display name | It affects new data at intake |
| Remapping retroactively fixes all history and queries | History is not rewritten; old assets need review |
| Missing data means the component does not exist | Could be due to time range, source, or identity |
| Collecting more data always solves metadata better | Match the right task and observability purpose |

The complete workflow connects **verified entity → metadata with an accountable owner → properly scoped telemetry → clear place to edit**. When this chain works, Catalog helps newcomers learn the system and helps on-call engineers start investigations with reliable context.
