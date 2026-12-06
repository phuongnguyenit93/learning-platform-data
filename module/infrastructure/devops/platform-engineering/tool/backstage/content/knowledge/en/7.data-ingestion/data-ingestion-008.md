# Handling Metadata Errors, Duplicate Entities, and Source Conflicts

## Learning Objectives

After this lesson, you will be able to:

- Describe an entity's lifecycle in the Software Catalog from when it is fetched from a data source until it appears via the Catalog API.
- Distinguish syntax/metadata format errors, validation errors, processing errors, and entity linking errors.
- Identify duplicate entities via the identifier triplet **kind**, **metadata.namespace**, and **metadata.name**.
- Explain why two Entity Providers must not co-own an entity and how to handle multiple systems describing the same service.
- Choose the right place to fix errors: data source, Entity Provider, Processor, catalog rules, or operational processes.
- Handle orphans, update/delete entities at the authoritative source, and set up observability to detect ingestion failures early.

## 1. Why Can Catalog Data Become Wrong or Conflicted?

Backstage's Software Catalog aggregates information about Components, APIs, Systems, Domains, Resources, Users, Groups, and other entity kinds. Information can arrive from `catalog-info.yaml` files in Git, static location configs, source control systems, LDAP/IdP, CMDBs, cloud platforms, or internal services.

Each source may follow different naming conventions, schemas, update cadences, and ownership rules. When this data enters the Catalog, several issues commonly arise:

- A YAML file fails to parse, lacks `kind` or `metadata.name`, or has a field of the wrong type.
- An entity shares a name with an entity already loaded from another location.
- A provider emits the same entity multiple times within one batch or across pages.
- Two different providers both try to claim the same entity ref.
- `spec.owner` points to a non-existent Group, or a `dependsOn` relation points to a deleted entity.
- A remote source becomes temporarily unreachable, causing a new sync to fail even though the previous record was valid.
- A child entity is no longer emitted by its parent/provider, leading to an orphaned state.

These situations are not the same class of failure and should not be addressed with a blanket delete or single YAML edit. You must determine **which source created the entity, which stage is failing, and who has authority to update that source**.

## 2. The Catalog Processes Data in Multiple Stages

An entity does not appear instantly in the Catalog API the moment a file is registered. The overall flow has three stages:

~~~mermaid
flowchart TD
    S[Git, CMDB, LDAP, app-config, external APIs] --> P[Entity Provider / Location]
    P --> I[Ingestion: receive raw entity]
    I --> Q[Processing queue]
    Q --> V[Policies and Processors]
    V -->|Entity, relation, error, child entity| T[Stitching]
    T --> DB[(Final Catalog entities)]
    DB --> API[Catalog API and UI]
    V -->|Processing error| ERR[Processing status / Events / Logs]
~~~

### 2.1. Ingestion — Accepting Raw Data

An Entity Provider or Location mechanism fetches data from an external source and introduces the raw entity into the Catalog. At this step, the system performs preliminary shape checks, such as verifying `kind`, `metadata.name`, and basic required fields.

Passing ingestion **does not mean the entity is completely valid**. The entity must still go through policies and processors for validation, transformation, and enrichment.

### 2.2. Processing — Validating, Transforming, and Creating Relations

The Catalog runs policies and processors on the raw entity. Processors can:

- Parse or normalize entity contents.
- Add annotations, labels, or derived data.
- Emit relations such as `ownedBy`, `dependsOn`, `partOf`.
- Emit child entities, such as an API or Component inferred from a descriptor source.
- Emit errors if the entity has an invalid shape or violates a contract checked by the processor.

If processing produces errors, the broken entity does not overwrite the last successfully processed version. This ensures a single failed sync does not immediately wipe valid data that users are viewing.

### 2.3. Stitching — Assembling the Final Result

Stitching combines the processed entity with relations and auxiliary data to construct the final entity. Only after completing this stage is the entity served via the Catalog API.

Therefore, when an entity fails to appear, determine whether it:

1. Has not been emitted by the provider/location yet.
2. Entered ingestion but has not finished processing.
3. Was rejected by a policy/processor or encountered an error.
4. Was processed but has not finished stitching.
5. Existed previously but was deleted, orphaned, or stopped being emitted by its owning source.

Do not conclude "the Catalog didn't read the file" solely because the entity is missing from the UI.

## 3. Distinguishing Location, Entity Provider, and Processor

These three mechanisms participate in ingestion but carry distinct roles.

| Mechanism | Role | When to Use |
| --- | --- | --- |
| **Location** | Registers a place containing entity descriptors, usually a URL to `catalog-info.yaml` | When dev teams manage metadata alongside their repository |
| **Entity Provider** | Syncs an entity set from an authoritative source; tracks which entities belong to the provider | When data lives in CMDB, LDAP, SCM discovery, cloud APIs, or internal systems |
| **Processor** | Runs inside the processing loop to validate, transform, add relations, or emit child entities | When processing raw entities already brought into the Catalog |

An important design rule: if the goal is to **read an external system and synchronize entities from it**, an Entity Provider is usually the right choice. Processors are invoked repeatedly in the processing loop for ingested entities; never turn a processor into an arbitrary crawler calling many external APIs.

A processor is also not the right place to query the Catalog to validate every relation. Making network calls or querying the Catalog inside the processing loop can slow the entire pipeline, create heavy load, and introduce race conditions. To cross-check data from an external system, sync the data via a provider or separate job and run appropriate checks there.

## 4. Entity Identity: What Actually Counts as a Duplicate?

The Catalog identifies an entity by the triplet:

~~~text
kind + namespace + name
~~~

Examples:

| Entity ref | Meaning |
| --- | --- |
| `component:default/checkout-api` | Component named `checkout-api` in namespace `default` |
| `api:default/checkout-api` | API with the same name but different kind, thus a distinct entity |
| `component:payments/checkout-api` | Component with the same name but in namespace `payments` |
| `component:default/order-api` | A different Component |

Entity names are unique within a kind and namespace. Default name comparisons are case-insensitive. When exchanging entity refs across systems, normalize to lowercase and include all three components.

For example, two files both declaring:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  namespace: default
  description: Order checkout processing API
  annotations:
    github.com/project-slug: acme/checkout-api
spec:
  type: service
  lifecycle: production
  owner: group:default/team-checkout
~~~

Both represent `component:default/checkout-api`, even if located in two different repositories or URLs.

Conversely, two entities with identical `metadata.name` but different kind or namespace do not share an entity ref. They can still confuse users, so organizations should define clear namespace and naming conventions.

## 5. Common Types of Duplicates and Source Conflicts

### 5.1. Multiple Files Declaring the Same Entity

A Component might be declared in its primary repository's `catalog-info.yaml` while also appearing in an aggregated file maintained by the platform team. If files declare the same `metadata.name`, the Catalog's static location handling detects the duplicate, processes one copy, and ignores the rest; this condition is logged for investigation.

Do not rely on "whichever gets picked first" as a precedence policy. Keep one authoritative descriptor per entity ref and delete or adjust the redundant copy.

### 5.2. One Provider Emitting Duplicate Entities in the Same Batch/Page

A provider might accidentally read a record twice due to pagination, duplicate source rows, or retry logic. Especially with incremental entity providers, each page or event should contain any entity ref at most once.

Current versions handling intra-page duplicates keep the last occurrence and log a warning. If upstream record order is unstable, entity content can flip between syncs. This is not a reliable source selection mechanism; the provider must still deduplicate before submitting data.

### 5.3. Two Providers Claiming the Same Entity Ref

Each Entity Provider has a stable identifier and manages its own entity set. The Catalog tracks which entity belongs to which provider; two providers must not emit the same entity. Example:

- `GitHubDiscoveryProvider` emits `component:default/checkout-api`.
- `CMDBProvider` also emits `component:default/checkout-api`.

This is an ownership conflict. The Catalog has no "newer provider wins" rule to merge two records into one entity. Source ownership boundaries must be redesigned.

### 5.4. Business Duplicate with Different Entity Refs

Two systems might emit:

- `component:default/checkout-api`
- `component:default/checkout-service`

The Catalog treats these as two separate entities. In business terms, however, they may represent the same service. This kind of duplicate cannot be caught by uniqueness constraints; reconcile via business identifiers, repository URLs, cloud resource IDs, or canonical service codes.

## 6. Choosing One Authoritative Source per Entity

Before writing a provider, agree on who owns which data. One model could be:

| Information Type | Authoritative Source | Examples |
| --- | --- | --- |
| Service name, description, and lifecycle | Repository metadata or service registry | `metadata.name`, `description`, `lifecycle` |
| Owning team | Organizational directory/IdP | Group, User, membership |
| Deployment status | CI/CD | Builds, deployments, environments |
| Infrastructure resources | CMDB or cloud inventory | Databases, clusters, queues |
| API contracts | Repository OpenAPI/AsyncAPI | API definitions and versions |

If multiple sources carry complementary data for the same service, there are three design patterns:

1. **Pick one source as the entity owner.** That provider or location emits the primary entity; remaining data is added in a controlled enrichment step or displayed via another integration.
2. **Merge data before emitting the entity.** One provider calls the necessary sources, applies per-field precedence rules, and emits exactly one normalized entity.
3. **Create separate entities when they represent genuinely distinct objects.** Use different namespaces or kinds only when modeling distinct entities, never use namespaces to hide duplicates.

For example, the repository can be authoritative for name, description, and owner; the CMDB supplies cloud resource IDs; CI/CD provides live deployment status. Never let three independent systems all emit the same Component ref.

### 6.1. Precedence Rules Must Be Explicit per Field

If merging multiple sources is unavoidable, document:

- Which source determines `metadata.name`, `namespace`, and `kind`.
- Which source has authority to update `spec.owner`.
- Which source manages `lifecycle`, `system`, `domain`, and `tags`.
- Which fields are derived by Catalog processors versus declared by providers.
- What happens when one source lacks data or goes offline.

Avoid generic rules like "any non-empty value overwrites." For instance, an owner in a CMDB may be staler than the owner in the repository; blind overwriting yields wrong UI data even when both sources are healthy.

### 6.2. Provider Identifiers Must Be Stable

A provider needs a stable, unique identifier in the Catalog runtime. The provider name should not change on every deployment or at runtime, because the Catalog uses it to track the entity set managed by that provider.

If a single provider manages multiple tenants or data regions, clearly map each provider instance to its dataset. Never run multiple instances with identical identifiers and overlapping data scopes.

## 7. Handling Metadata Errors by Severity

Not every metadata error warrants immediately dropping an entity. Classify them:

| Error Type | Example | Appropriate Handling |
| --- | --- | --- |
| Syntax error | Bad YAML indentation, missing colon | Fix in repository/source; monitor parse errors |
| Missing required identifier | Missing `kind` or `metadata.name` | Cannot form a valid entity; fix descriptor |
| Wrong shape/type | `metadata.tags` is a string instead of an array | Fix source schema or provider mapping |
| Disallowed kind | Provider emits `Group` but Catalog rules forbid it | Update rules per policy or fix entity kind |
| Invalid entity ref | Malformed owner reference or invalid name | Normalize data and validate before emitting |
| Relation target not found | `spec.owner` points to a Group not synced yet | Treat as soft link error; sync owner or warn |
| Source temporarily unavailable | Git/CMDB timeout | Retry with backoff, preserve prior good data, and alert |

### 7.1. Hard Errors vs. Soft Errors

**Hard errors** occur when data fails the shape/contract the system requires to read it safely—such as an invalid `metadata.name` type or unparseable required structure. These errors can cause entity processing to fail.

**Soft errors** involve dependencies on data or relations that change over time—for instance, `spec.owner` referencing a Group not yet in the Catalog, or a `dependsOn` relation pointing to a service undergoing migration. Processors should not throw hard errors merely because a target entity has not appeared yet.

The Catalog is an eventually consistent system: data from sources is synced and processed gradually. If a processor rejects an entity simply because a relation target is temporarily missing, the entity may fail ingestion even though its descriptor never changed and remains structurally valid. Instead, allow the entity through the pipeline and surface missing relations via external checks or UI warnings for owners to fix.

### 7.2. Placing Validation in the Right Layer

- **Data source:** check required fields, mappings, and identifiers before emitting entities.
- **Entity Provider:** normalize external data, deduplicate, enforce source ownership rules, and manage retries.
- **Catalog policy:** enforce shape rules and allowed entity kinds.
- **Processor:** enrich, build relations, emit child entities, or raise hard errors when data contracts are truly broken.
- **Dedicated quality job:** detect non-existent owners, broken relations, non-standard tags, business duplicates, or stale metadata.
- **UI/notifications:** alert owning teams and guide them to fix the source.

Do not query the Catalog API or external systems per entity inside a processor solely to verify relations. Doing so slows the processing loop and creates hidden coupling between entities.

### 7.3. Checking Catalog Rules When a Kind Is Rejected

The Catalog maintains an allowlist of ingestible kinds. The default configuration permits `Component`, `API`, and `Location`. If an organization declares `catalog.rules`, the new list replaces the default; therefore, you must re-add any default kinds you still wish to use.

Example allowing `Template` and `Group` as well:

~~~yaml
catalog:
  rules:
    - allow: [Component, API, Location, Template, Group]
~~~

If `catalog.rules` is an empty array, no kinds are allowed through those rules. An entity with a valid descriptor can still be rejected if its kind is missing from policy. Check both global rules and location-specific rules before modifying processors.

## 8. Example: Two Sources Both Supplying `checkout-api`

Suppose both Git and a CMDB contain records for the Checkout service.

Git source:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  namespace: default
  description: Order checkout processing API
  annotations:
    github.com/project-slug: acme/checkout-api
spec:
  type: service
  lifecycle: production
  owner: group:default/team-checkout
~~~

The CMDB source also tries to emit:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  namespace: default
  annotations:
    inventory.example.com/resource-id: svc-00421
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-operations
~~~

Both descriptors share entity ref `component:default/checkout-api`, yet disagree on owner. If both providers emit this entity, the Catalog hits an ownership conflict.

One resolution:

1. Git is the authoritative source for the `Component` entity and `spec.owner`.
2. The CMDB does not emit a duplicate Component ref.
3. The CMDB integration supplies supplementary data through a controlled merge design, or emits a separate `Resource` if the CMDB record genuinely represents a distinct resource.
4. If `resource-id` must live on the Component, select a single pipeline to update that field; document precedence rules and update responsibilities clearly.

There is no safe automatic choice between two conflicting owners. Data owners must confirm actual responsibility before updating the mapping.

## 9. Provider Mutations: Updating and Deleting the Right Entity Set

An Entity Provider communicates with the Catalog via `EntityProviderConnection`. Providers typically submit two types of mutations:

| Mutation | Meaning | Use Case |
| --- | --- | --- |
| `full` | Replaces the entire entity set managed by that provider with a new set | Small sources where fetching all data in one sync is easy |
| `delta` | Adds/updates specific entities and removes specific entities | Webhooks or sources emitting change events |

Example delta mutation:

~~~ts
await connection.applyMutation({
  type: 'delta',
  added: [updatedCheckoutEntity],
  removed: [],
});
~~~

When an entity is removed from the source:

~~~ts
await connection.applyMutation({
  type: 'delta',
  added: [],
  removed: [removedCheckoutEntity],
});
~~~

The snippets above illustrate mutation shapes; actual implementations must supply proper `DeferredEntity`/entity reference types and location keys matching the API version in use.

### 9.1. When to Use Full vs. Delta?

- `full` works when the provider can fetch the entire snapshot, normalize it, and resubmit the current entity set.
- `delta` works when the source emits reliable events and the provider can accurately identify added, updated, or deleted entities.
- If using delta while the backend is down during a `DELETE` event, the event may be missed and the Catalog retains stale data. Maintain a periodic reconciliation mechanism or source-of-truth audit.
- For very large paginated sources, consider an incremental entity provider to read in bursts and manage periodic marking/deletion.

Do not emit a massive batch solely to simplify code if it clogs the processing queue. Nor should you pick delta if the source has no way to recover missed events.

### 9.2. Deduplicate Before Calling Mutation

Before emitting data, a provider should:

1. Normalize `kind`, `namespace`, and `name`.
2. Build the canonical entity ref for each record.
3. Group records sharing the same ref.
4. Apply agreed record-selection or field-merging rules.
5. Log duplicate cases with source and record identifiers.
6. Emit only one entity per ref per batch/page/event.

Do not use "last item in array" as a precedence rule if upstream API ordering is unstable. When two records differ, detect the conflict and resolve via the authoritative source.

## 10. Orphans, Removed Providers, and Deletions

An orphan is an entity previously produced via a parent-child relationship in the processing graph that is no longer emitted or referenced by any parent in the internal graph.

For example, a Location points to a file containing a Component. When the Location is edited to remove that file's target line, the Component can become orphaned if no other parent retains it.

### 10.1. Orphans vs. Parse Errors

- If a parent stops emitting a child, the child can become orphaned.
- If a file is deleted or unreadable due to an error, that is a source ingestion/processing error; it should not automatically be treated as an orphan.
- If an Entity Provider removes an entity from its set, the Catalog applies provider-ownership deletion; the entity and derived data may be deleted if no other parent retains them.

### 10.2. Orphan Strategies

By default, the Catalog automatically cleans up orphaned entities. You can retain orphans for investigation with:

~~~yaml
catalog:
  orphanStrategy: keep
~~~

This is a deliberate operational choice: keeping orphans aids inspection and recovery, but can cause the Catalog to accumulate stale entities. Maintain a review and cleanup process after verification.

Another case is when a provider was previously installed and later removed from the backend. By default, entities supplied by that provider are deleted. To preserve data when the provider is no longer running, configure:

~~~yaml
catalog:
  orphanProviderStrategy: keep
~~~

Do not use these two options as a substitute for ownership governance. If a provider is removed during a migration, create a data handoff plan and confirm the new provider has taken ownership before retiring the old provider.

### 10.3. Deleting an Entity Actively Updated from a Source

Deleting an entity directly by UID via the Catalog API works for orphaned entities. If an entity is still managed by a Location or Provider, it may reappear on the next sync.

To remove a managed entity, remove it from its authoritative source or unregister its owning Location. For static locations declared in `app-config.yaml`, remove the location from configuration. Deleting database rows does not fix the source and rarely solves the issue permanently.

## 11. Detecting and Investigating Errors

### 11.1. On the Entity Page

Placing `EntityProcessingErrorsPanel` on the entity page lets users inspect processing errors attached to the entity. This helps owners spot metadata issues directly in service context.

A helpful message should state:

- Affected entity ref.
- Location or source that produced the entity.
- Data field/path with the problem.
- Reason validation or processing failed.
- How to fix at the source and which team owns it.

### 11.2. Logs and Catalog Error Events

The Catalog emits error events through the Events backend plugin. You can use the Catalog logging module to log these errors or register a custom subscriber to generate alerts/tickets.

Example logging module initialization:

~~~ts
const backend = createBackend();
backend.add(import('@backstage/plugin-events-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-logs'));
backend.start();
~~~

This example uses the modern backend system. For legacy apps, plugin/module registration may differ by version.

A custom subscriber can listen to the Catalog error topic and act per organizational policy, such as emitting structured logs or sending alerts to an incident management system. Never include confidential descriptor contents or credentials in events/notifications.

### 11.3. Investigation Questions in Order

| Question | Where to Check |
| --- | --- |
| What is the entity ref? | `kind`, `metadata.namespace`, `metadata.name` |
| Where did the entity originate? | Location annotation, origin location, and provider ID |
| Are there other copies? | Search for the ref across other locations/providers and source systems |
| Is the error in ingestion or processing? | Provider logs, Catalog processing errors, event logs |
| Was it rejected by policy? | Catalog rules and permitted entity types |
| Does the owner exist? | Group/User entity and generated relations |
| Is the entity orphaned? | `backstage.io/orphan` annotation and parent/source graph |
| Why does the entity reappear after deletion? | A Location or Provider source is still emitting the entity |

To pinpoint sources, never look at `metadata.name` alone. Combine entity ref with location/origin and provider ownership.

## 12. Safeguarding Data Quality as Sources Scale

As the Catalog connects to more Git hosts, LDAP, CMDBs, cloud inventories, and DevOps tools, establish these controls:

### 12.1. Standardize Data Contracts

- Define default namespaces and naming conventions.
- Standardize entity ref formatting and lowercase normalization.
- Specify required fields per kind.
- Standardize owner references, lifecycle, system, and domain values.
- Attach stable origin annotations for traceability.

### 12.2. Govern Source Ownership

- Each entity ref has only one provider/location responsible for emitting base data.
- Document the authoritative source for each field.
- Maintain a handoff procedure when transferring ownership between providers.
- Never allow two independent integrations to update the same ref without a controlled merge mechanism.

### 12.3. Pre- and Post-Ingestion Checks

- Validate YAML/schemas before merging into repositories.
- Deduplicate by entity ref before sending batches.
- Monitor parse, policy, and processor errors.
- Check for broken relations and missing owners via a dedicated job.
- Monitor orphaned entities and providers that stopped emitting data.
- Periodically reconcile source snapshots against the Catalog.

### 12.4. Safe Operations

Providers often require tokens to read SCM, CMDB, or IdP APIs. Grant read-only permissions when writes are unnecessary; scope repositories/organizations; manage tokens in a secret manager; set timeouts, retries, and backoff; never log tokens or sensitive full payloads.

If users are allowed to register URL locations, restrict allowed URL types and the scope the backend is permitted to read. The Catalog URL reader and location analysis can access external resources in backend context; `backend.reading.allow` and `catalog.location.analyze` permissions must be constrained according to the system threat model.

## 13. Troubleshooting Checklist

When an entity is broken, duplicated, or stops updating, use this checklist:

- [ ] Identify the complete entity ref: `kind`, `namespace`, and `name`.
- [ ] Identify the Location/provider owning the entity.
- [ ] Check syntax, schema, kind rules, and data types.
- [ ] Search for duplicates sharing the same entity ref in other locations and providers.
- [ ] Check whether the provider emitted duplicates within the same page/batch/event.
- [ ] Check whether multiple providers claim the same entity ref.
- [ ] Determine the authoritative source and per-field precedence rules.
- [ ] Classify as a hard error or soft relation error.
- [ ] Inspect entity processing errors, event logs, and orphan annotations.
- [ ] Fix at the owning source; delete an entity only after verifying no source re-emits it.
- [ ] Re-run sync or wait for processing/stitching to complete, then verify in the Catalog API/UI.

## 14. Hands-On Exercises

### Exercise A — Identifying Duplicate Entities

The Catalog receives four descriptors:

| Record | kind | namespace | name |
| --- | --- | --- | --- |
| A | Component | default | checkout-api |
| B | Component | default | Checkout-API |
| C | API | default | checkout-api |
| D | Component | payments | checkout-api |

Tasks:

1. Which records share the same entity ref under default rules?
2. Which records are distinct entities yet could cause user confusion?
3. If A and B come from two locations, how would you investigate which source is authoritative?

**Hint:** A and B collide in ref because name comparison is case-insensitive. C has a different kind; D has a different namespace. Identify the location/origin of A and B before deciding which one to fix.

### Exercise B — Two Providers Emitting the Same Component

The Git provider emits:

~~~yaml
kind: Component
metadata:
  name: orders-api
  namespace: default
spec:
  owner: group:default/team-orders
~~~

The CMDB provider emits:

~~~yaml
kind: Component
metadata:
  name: orders-api
  namespace: default
spec:
  owner: group:default/platform
~~~

Tasks:

1. Identify the entity ref and ownership problem.
2. Choose which source is authoritative for owner and explain why.
3. Design a way to pull the resource ID from the CMDB without creating a duplicate Component.
4. Explain how to detect if a provider is emitting duplicate entities within the same page.

### Exercise C — Handling a Missing Owner Error

A syntactically valid Component declares:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: report-api
spec:
  type: service
  lifecycle: production
  owner: group:default/team-analytics
~~~

However, Group `team-analytics` has not been synced into the Catalog yet.

Tasks:

1. Why can this be treated as a soft relation error?
2. Why should a processor not query the Catalog per entity to throw a hard error when the Group does not exist yet?
3. Propose a job or UI warning to alert about unresolved owner references.
4. Once the Group is ingested later, how can the relation be finalized in subsequent processing cycles?

### Exercise D — Entities Vanishing After Removing a Provider

A `cmdb-services` provider was removed from the backend after the platform team switched to a new integration. Several Components created by the old provider also disappeared.

Tasks:

1. Explain why entities may be deleted when a provider is no longer configured.
2. Distinguish `orphanProviderStrategy` from `orphanStrategy`.
3. Propose a sequence to transfer ownership to the new provider without unintended Catalog data loss.
4. Explain why deleting an entity by UID while a source still emits it will not solve the problem.

## 15. Key Takeaways

The Catalog is a multi-stage data sync system: **ingestion, processing, and stitching**. Entities are identified by the triplet **kind**, `namespace`, and `name`; matching display names do not guarantee matching entity refs, while identical refs require a single clear owning source. Entity Providers manage source datasets; Processors transform and enrich entities in the processing loop.

When handling metadata errors, distinguish structural failures from soft relation errors. When handling duplicates, deduplicate by ref and designate an authoritative source. When handling deletions or orphans, fix the root Location/Provider so stale data does not return. A reliable Catalog depends on metadata contracts, source ownership, error observability, and clear data handoff processes.

## Official References for Verification

- [The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/)
- [Incremental Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/incremental-entity-providers/)
- [Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Entity References](https://backstage.io/docs/features/software-catalog/references/)
- [Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
