# Tracking an Entity from Source to Published Data in the Catalog

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage builds a developer portal by combining the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service experience. The Catalog is only truly useful when users know where an entity comes from, who is responsible for it, how the data is processed, and whether the displayed state reflects the current source.

An entity does not appear in the Catalog merely because a team created a YAML file. The entity must go through source registration, discovery, processing, validation, relation linking, and persistence. Afterward, the Catalog continues refreshing data when the source changes and handles cases when the source is removed.

This lesson belongs to the **Entity Lifecycle** chapter, focusing on the journey:

**Origin → registration/discovery → ingestion → processing → validation → stitching/relations → Catalog persistence → publication and refresh.**

After this lesson, learners can:

- Distinguish between an entity descriptor, a location, an entity provider, and a persisted Catalog entity.
- Describe the main stages in the entity lifecycle.
- Explain the roles of processors, policies, relations, and Catalog refresh.
- Track changes, processing errors, orphaned entities, and entity removal.
- Diagnose data desynchronization between a repository and the Catalog UI.

## 2. What Is an Entity and Where Is the Source Data?

An **Entity** is a structured unit of data in the Software Catalog. Common kinds include:

- **Component:** a service, website, worker, library, or software component.
- **API:** a communication contract that is provided or consumed.
- **Resource:** a database, queue, bucket, or infrastructure resource.
- **System:** a collection of entities working together to serve a product/capability.
- **Domain:** a broad business boundary.
- **Group/User:** organizational and owner information.

An entity is typically described in YAML or JSON following Backstage's descriptor format. Example `catalog-info.yaml` file in a repository:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  namespace: commerce
  title: Orders API
  description: API for receiving and managing the order lifecycle
  annotations:
    github.com/project-slug: acme/orders-api
spec:
  type: service
  lifecycle: production
  owner: group:commerce/orders-team
  system: system:commerce/commerce-platform
~~~

This file is the **declarative source** owned by the development team or source management system. The Catalog backend reads the descriptor and processes it to produce Catalog data. The data displayed in the Catalog may include normalized fields, computed relations, and backend-managed metadata.

Therefore, it is important to distinguish:

| Concept | Meaning |
| --- | --- |
| Descriptor/source | Content declared by a repository or data source |
| Location | An address or source used by the Catalog to read/discover descriptors |
| Entity provider | A component that discovers/synchronizes entities from an external system |
| Catalog processing | The backend workflow that processes and validates entities |
| Catalog entity | An entity that has been processed and stored in the Catalog |
| Entity relation | A relationship determined from references between entities |

A descriptor may be syntactically valid but not yet registered; a registered location may contain an invalid descriptor; an ingested entity may still have errors or missing relations. Tracking the lifecycle helps pinpoint the exact state of each case.

## 3. Big Picture of the Entity Lifecycle

~~~mermaid
flowchart TD
  Repo["Repository / data source"]
  Register["Register Location<br/>or configure Provider"]
  Discover["Discover entities and sources"]
  Read["Read descriptor<br/>YAML / JSON"]
  Process["Catalog processors<br/>read, normalize, enrich"]
  Validate["Schema validation<br/>and entity policies"]
  Stitch["Stitching<br/>normalize entity, relations, metadata"]
  Persist["Persist entity and status<br/>in Catalog database"]
  Publish["Catalog API / UI<br/>per access permissions"]
  Refresh["Refresh / re-sync"]
  Change["Source changes"]
  Remove["Source removed / entity deleted"]
  Error["Processing errors<br/>and error status"]
  Repo --> Register --> Discover --> Read --> Process --> Validate --> Stitch --> Persist --> Publish
  Persist --> Refresh
  Refresh --> Discover
  Repo --> Change --> Refresh
  Register --> Remove
  Read -. error .-> Error
  Process -. error .-> Error
  Validate -. rejected .-> Error
~~~

The diagram illustrates key responsibilities, not a guarantee of identical internal hook invocation order across every Backstage version. The Catalog backend handles entity refresh and processing according to the pipeline of the running version; when developing plugins or processors, use the API for the corresponding version.

The lifecycle can be divided into six stages:

1. **Source declaration and ownership:** the descriptor resides in a repository, or data is managed by an external system.
2. **Registration/discovery:** the Catalog knows which source to read via a location or provider.
3. **Processing and validation:** parsers, processors, schemas, and policies participate in processing the entity.
4. **Stitching and persistence:** the Catalog finalizes metadata/relations and persists the entity.
5. **Publication:** users and plugins read the entity through the Catalog API/UI according to granted permissions.
6. **Lifecycle maintenance:** refreshing when the source changes, handling errors, orphans, or entity removal.

## 4. Stage 1 — Declaring and Managing the Origin Source

### 4.1. Descriptor Alongside Source Code

A common convention is placing `catalog-info.yaml` at the root of a Component repository:

~~~text
orders-api/
├── catalog-info.yaml
├── package.json
├── src/
└── docs/
    ├── mkdocs.yml
    └── index.md
~~~

Benefits:

- Metadata changes alongside source code and is reviewed through pull requests.
- The owner team can update the owner, description, tags, annotations, and relations.
- The Catalog can read the descriptor from the repository via the configured location/provider.
- Software Templates can pre-generate descriptors following organizational conventions.

The descriptor should include an owner and metadata according to organizational conventions. Do not embed tokens, passwords, private keys, or sensitive operational details in the file because its contents may be stored in Git and exposed through the Catalog.

### 4.2. Registering a Location

A **Location** describes a source containing one or more descriptors that the Catalog needs to read. You can register a URL pointing directly to a file, or a repository/directory-style location depending on backend capabilities and configuration.

Example URL location configuration:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/orders-api/blob/main/catalog-info.yaml
      rules:
        - allow: [Component]
~~~

This is an illustrative example. Actual location configuration depends on SCM integration, backend permissions, location type, and the organization's Catalog policies. Do not overly broaden allow rules; only allow the necessary kinds from trusted sources.

Locations can be registered through the Backstage Import UI or APIs/automation workflows established by the organization. Registration tells the Catalog which source to read; it does not automatically guarantee that every descriptor in that source is valid.

### 4.3. Entity Provider

For large systems, manually registering individual repositories is not convenient enough. An **Entity provider** can discover or synchronize entities from an external source, for example:

- An SCM provider scanning organizations/repositories for descriptors.
- A CMDB or service registry providing a list of services.
- An identity source synchronizing Groups and Users.
- An internal platform discovering workloads/resources and sending metadata to the Catalog.

A provider manages the set of entities it owns and emits changes according to the Catalog's mechanism. Clearly define which provider is the source of truth and how the provider represents adding, updating, and removing entities.

### 4.4. Differences Between Location and Provider

| Criterion | Location | Entity Provider |
| --- | --- | --- |
| Purpose | Declare a specific source for the Catalog to read | Automatically discover/sync entities from an external source |
| Scope | Can be a single descriptor or a source containing multiple descriptors | Usually manages a set of entities periodically or via events |
| Usage | Import a repository/file, declare a location | Sync a Git organization, CMDB, or identity source |
| Lifecycle | Registered and can be unregistered | Provider emits changes according to its ownership |

Do not manually create locations for individual entities if a provider already manages the same source, unless there is a clear intent. Having multiple managing sources for an entity can cause ownership conflicts or confusion during removal.

## 5. Stage 2 — Ingestion and Entity Discovery

After a source is registered or discovered by a provider, the Catalog begins reading descriptors.

At this step, distinguish between:

- **Accessible source:** the backend has permission to read the repository/URL/API.
- **Discovered descriptor:** the Catalog knows which file or record to process.
- **Parsed entity:** YAML/JSON data is converted into an entity structure.
- **Processable entity:** the data has enough information to proceed to subsequent steps.

Common issues:

| Issue | Symptom | Remediation |
| --- | --- | --- |
| Wrong URL or missing file | Backend cannot read the descriptor | Check target, branch, path, and access permissions |
| Private repository | Opens locally, but backend cannot access it | Configure backend credentials/service integration |
| File not discovered by provider | Repository exists, but entity does not appear | Check discovery filters, branch, path, and SCM permissions |
| Disallowed location | Import rejected by rule/permission | Check allowed locations/kinds and security policies |
| Content is not valid YAML/JSON | Parse error | Check encoding, indentation, duplicate keys, and structure |

**Note:** Just because a user's browser can access a repository does not mean the Catalog backend can access it too. Source reading happens in the backend environment and requires the corresponding credentials/configuration.

## 6. Stage 3 — Processing, Schema Validation, and Policies

After an entity is discovered, Catalog processing applies the appropriate processing steps.

### 6.1. Catalog Processors

Processors participate in the pipeline to handle locations/entities, normalize or enrich data, and emit related information such as relations. Examples:

- Processing a location pointing to other descriptor files.
- Normalizing metadata according to conventions.
- Reading supported annotations and creating relations.
- Detecting processing errors or invalid data sources.

Processors should be deterministic, safe to run repeatedly, and avoid unnecessary side effects. When calling external services, restrict sources, enforce authentication, set timeouts, handle errors, and avoid logging secrets.

### 6.2. Schema Validation

Schema validation checks the entity against its kind schema. Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
spec:
  type: service
  lifecycle: production
  owner: group:commerce/orders-team
~~~

If `metadata.name` is set to an object or `labels` is set to an array instead of a key/value map, the entity may fail validation. Schema validation checks structure and data types; it does not by itself prove that the owner is actually taking responsibility.

### 6.3. Entity Policies

Entity policies enforce acceptance conditions based on organizational conventions. Examples:

- A Component must have an owner.
- Lifecycle only accepts published values.
- A production Component must belong to a System.
- Namespaces or annotations must follow regulations.

Illustrative policy example:

~~~ts
import type { Entity } from '@backstage/catalog-model';
import type { EntityPolicy } from '@backstage/plugin-catalog-node';

export class RequireOwnerPolicy implements EntityPolicy {
  async enforce(entity: Entity): Promise<void> {
    if (entity.kind !== 'Component') {
      return;
    }

    const owner = entity.spec?.owner;
    if (typeof owner !== 'string' || owner.trim() === '') {
      throw new Error('Component must declare spec.owner');
    }
  }
}
~~~

The policy registration API varies across backend generations and Catalog versions. The example above illustrates the validation logic; use the policy registration method appropriate for your project's version. Checking whether the owner exists and whether the relation resolves is additional work at the Catalog processing/relation layer, not just a string check.

### 6.4. Processing Outcomes

An entity may be processed successfully, have processing warnings/errors, or be rejected by validation/policies. When encountering errors, check the processing status and backend logs. Do not fix data issues by bypassing policies or disabling processors without identifying the root cause.

## 7. Stage 4 — Stitching, Relations, and Catalog-Managed Metadata

After processing steps, the Catalog finalizes the entity so it can be stored and queried. A key part is **stitching**: combining entity data with relation information and metadata computed/managed by the Catalog.

Example Component declaration:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  namespace: commerce
spec:
  type: service
  lifecycle: production
  owner: group:commerce/orders-team
  system: system:commerce/commerce-platform
  providesApis:
    - api:commerce/orders-http-api
  dependsOn:
    - resource:commerce/orders-db
~~~

From the references, the Catalog can construct relations such as:

- Component belongs to a System.
- Component is owned by a Group.
- Component provides an API.
- Component depends on a Resource.

An entity reference typically takes the form:

~~~text
<kind>:<namespace>/<name>
~~~

For example, `component:commerce/orders-api`, `group:commerce/orders-team`, `system:commerce/commerce-platform`. If the namespace is omitted, the Catalog uses the default namespace `default`; therefore, namespaces should be standardized across the organization.

### Catalog-Managed Metadata

The Catalog may add metadata for identification, versioning, managing source, and status. Some common system annotations may include:

- `backstage.io/managed-by-location`: information about the location managing the entity.
- `backstage.io/managed-by-origin-location`: the initial origin location in related management flows.
- `backstage.io/orphan`: marks an entity identified as an orphan.

Exact names and detailed behavior depend on the version and processing flow. Catalog-managed fields/annotations should not be manually edited in the descriptor if Backstage documentation designates them as internal metadata. During investigation, they can be used to understand where an entity came from and its status.

## 8. Stage 5 — Persistence and Publication in the Catalog

Once processing completes, the Catalog persists the entity along with related information in backend storage. Users and plugins can query the data via the Catalog API or the Software Catalog UI.

**Publishing in the Catalog does not mean the data is public on the Internet.** Visibility of an entity depends on application configuration, permission policies, authentication, and other access layers. Namespace, Domain, or System do not inherently create security boundaries.

### What Users See

On an entity page, users can view:

- Name, title, description, kind, and namespace.
- Owner, lifecycle, type, tags, and labels.
- Related Domain/System.
- Provided or consumed APIs.
- Resources and dependencies.
- Annotations/links understood by corresponding plugins.
- TechDocs or repository links if configured.

The UI may display differently depending on installed plugins, user permissions, and portal configuration.

### Catalog API

Plugins can query the Catalog API to find entities or relations instead of reading files directly from repositories. Conceptual query example:

~~~ts
// Illustrating a query from a client configured in the application
const entities = await catalogApi.getEntities({
  filter: {
    kind: 'Component',
    'metadata.namespace': 'commerce',
  },
});
~~~

The snippet only illustrates the query intent. Filter syntax and client APIs must be checked against the Catalog client package/version in use. Plugins should use supported APIs and not access the internal Catalog database directly.

## 9. Stage 6 — Refreshing When the Source Changes

The Catalog does not ingest only once. The backend typically refreshes entities periodically or via provider mechanisms to detect changes from the source.

For example, the development team updates the descriptor:

~~~diff
 metadata:
   name: orders-api
-  description: API quản lý đơn hàng
+  description: API quản lý vòng đời đơn hàng và trạng thái giao dịch
 spec:
   owner: group:commerce/orders-team
~~~

When the source is refreshed:

1. The Catalog/provider detects that the source or entity has changed.
2. The descriptor is read and reprocessed.
3. Schemas, policies, and processors are applied per the pipeline.
4. Relations/metadata are recomputed if needed.
5. The persisted entity is updated, and the UI/API reflects the new state after a successful refresh.

Refresh frequency and the time it takes for data to appear depend on the provider, location, backend configuration, and system load. Do not commit to a fixed update time without configuring and measuring in practice.

### Changes to Monitor

| Change at Source | Possible Impact in Catalog |
| --- | --- |
| Change description/title | Displayed content is updated |
| Change owner | Ownership relation changes; verify the new Group/User |
| Change System | System membership relation is updated |
| Add/remove API or Resource reference | Provided/consumed/dependency relations change |
| Change location/branch/path | Catalog may need to read the new source or update the managing source |
| Delete descriptor | Entity may be removed when the managing source emits the corresponding change |
| Provider no longer discovers entity | Catalog handles the entity no longer belonging to the provider's managed set per provider semantics |

Do not edit data directly in the Catalog database to force UI updates. Fix the owning source or provider/location configuration and let the Catalog reprocess.

## 10. Orphaned Entities, Unregistering, and Deleting Entities

### 10.1. What Is an Orphaned Entity?

An entity can become an **orphan** when it is no longer referenced by another entity in the way the Catalog uses to determine parent/source relationships. For example, a Component previously belonged to a System, or was emitted by a parent Location, and the parent/reference was removed. The Catalog can mark the entity as an orphan so administrators know to review it.

Orphan status does not necessarily mean the entity is broken or no longer in use. A root, standalone Component or one not yet linked from another entity may need to be retained according to the organizational model. Treat orphan status as a governance signal, not an automatic deletion command.

### 10.2. Why Does an Entity Become an Orphan?

- The referencing System, Domain, or parent Location was removed.
- A Component was moved to another System, but the old reference was not updated.
- The source entity was deleted, or the provider no longer discovers it.
- The Owner/Group was removed or failed to synchronize.
- Relations between entities were changed or could not be resolved.

### 10.3. Workflow for Handling Orphans

1. Identify the entity reference and managing source.
2. Check whether the repository/descriptor or provider source still exists.
3. Confirm whether the entity is still in use and has a responsible owner.
4. If the entity is still valid, add the missing relations or restore the source.
5. If the entity is no longer in use, follow the unregister/delete workflow according to permissions and organizational policies.
6. Verify that the Catalog has refreshed and no invalid relations/references remain.

### 10.4. Unregistering a Location and Deleting Entities

Unregistering a location removes the managing source from the Catalog. Entities managed by that location may be removed or require handling according to the Catalog's ownership/source tracking mechanism. For providers, the provider must emit changes according to its managed-entity-set contract.

Before unregistering:

- Identify which entities are managed by the location/provider.
- Check whether the entity is also managed by another source.
- Assess dependencies and impact on users.
- Confirm execution permissions and notify owners.
- After the operation, check entity status, relations, and related pages.

Do not delete entities directly in the database. Use the API/UI/location-or-provider management workflow supported by your running Backstage version.

## 11. Error Handling and Monitoring Ingestion Health

An entity may fail to be published as expected due to errors at any stage. Categorizing errors by source helps shorten investigation time:

| Stage | Typical Error | What to Check |
| --- | --- | --- |
| Source | Repository/file deleted, wrong branch, missing SCM permissions | URL, credentials, branch, file path |
| Registration | Location not registered or rejected by rules | Location, provider config, allowed kinds |
| Parsing | Invalid YAML/JSON syntax | Indentation, encoding, duplicate keys |
| Processing | Processor error or external API timeout | Plugin config, logs, retries, network |
| Validation | Schema mismatch or entity policy violation | Kind schema, fields, policy errors |
| Stitching/relations | Owner/System/API/Resource fails to resolve | Entity reference, namespace, target entity |
| Persistence/API | Database, query, or permission error | Backend logs, storage health, auth/permissions |
| Refresh | Entity not updated or stale | Provider schedule, refresh status, current source |

### Entity-Level Observability

When investigating an entity, record:

- Full entity reference: e.g., `component:commerce/orders-api`.
- Location/provider managing the entity.
- Timestamp of the most recent source change.
- Processing status and latest errors.
- Responsible owner.
- Relations to Domain/System/API/Resource.
- Most recent descriptor change in the repository.

### System-Level Observability

The Platform team should monitor:

- Number of ingested entities by kind and source.
- Number of entities currently having processing errors.
- Refresh duration and average processing time.
- Failing or non-updating providers/locations.
- Number of orphaned entities and orphan age.
- Percentage of Components with valid owner/System.
- Percentage of critical metadata updated per conventions.

Do not measure only entity count. A Catalog with thousands of entities where most lack owners or have broken relations is still a low-quality Catalog.

## 12. Example Lifecycle of Orders API

Suppose the Commerce team owns the `acme/orders-api` repository.

**Step 1 — Declaration:** The team adds `catalog-info.yaml` to the repository root with name, namespace, owner, System, and API/Resource references.

**Step 2 — Registration:** The repository is imported or discovered by an SCM entity provider.

**Step 3 — Ingestion:** The Catalog reads the descriptor through the location/provider.

**Step 4 — Processing/validation:** Processors handle the location and entity; the schema validates structure; policies check owner and lifecycle.

**Step 5 — Stitching:** The Catalog determines relations to Group, System, API, and Resource.

**Step 6 — Persistence/publication:** The entity is persisted and displayed in the Software Catalog according to access permissions.

**Step 7 — Refresh:** The team updates the description or moves the System; the Catalog re-reads the source and updates the entity/relations.

**Step 8 — Retirement:** When Orders API is replaced, the owner updates its lifecycle to deprecated, announces the replacement System, and handles dependencies. When the repository/descriptor is no longer managed, the team performs unregistration per the workflow and verifies that the Catalog has processed the removal.

~~~mermaid
sequenceDiagram
  participant Team as Commerce Team
  participant Git as Git Repository
  participant Provider as Catalog Location/Provider
  participant Catalog as Catalog Backend
  participant User as Developer Portal
  Team->>Git: Commit catalog-info.yaml
  Provider->>Git: Discover/read descriptor
  Provider->>Catalog: Emit location/entity
  Catalog->>Catalog: Process, validate, stitch
  Catalog->>Catalog: Persist entity and relations
  User->>Catalog: Query Catalog API
  Catalog-->>User: Entity + relations + status
  Team->>Git: Update owner/system/description
  Provider->>Catalog: Refresh changed source
  Catalog->>Catalog: Reprocess and update
~~~

## 13. Hands-on Exercise

**Scenario:** The Platform team manages the entities `orders-api`, `payments-api`, `commerce-platform`, and `orders-db`. The data is declared in Git. After a restructuring, Orders API no longer displays the old System, the owner reports an error, and the Catalog shows a processing error.

**Requirements:**

1. Draw the flow from the repository to the entity displayed in the Catalog.
2. Identify which location or provider manages Orders API.
3. Inspect the descriptor, schema, and entity policies.
4. Check whether the owner Group and System reference exist and have the correct namespace.
5. Identify which processors might create relations or transform metadata.
6. Explain stitching and persistence in this case.
7. Propose how to refresh after fixing the descriptor.
8. Distinguish between an orphaned entity and an entity deleted from its source.
9. Design a safe unregister workflow when the repository is no longer maintained.

**Completion criteria:** Learners identify which stage the entity stopped at, which data source needs fixing, which relations need restoring, and how to verify that the Catalog has updated. Do not modify the database directly or delete entities before confirming ownership.

## 14. Entity Lifecycle Operations Checklist

- [ ] Every entity has a clear declarative source or owning provider.
- [ ] Locations/providers have read access to the source and only discover necessary kinds.
- [ ] Descriptors have valid format and schema.
- [ ] Processors/policies apply to the right targets and version.
- [ ] Owner, Domain, System, API, and Resource references resolve.
- [ ] Entity processing status has no unresolved errors.
- [ ] Catalog-managed metadata is not manually edited in the source.
- [ ] Refreshes reflect source changes as expected.
- [ ] Orphaned entities are reviewed and handled by owners.
- [ ] Unregister/delete evaluates owning sources and dependency relations.
- [ ] Catalog API/UI displays accurately according to permissions.
- [ ] Ingestion, refresh, error, and orphan metrics are tracked.

## 15. Key Takeaways

The entity lifecycle begins at the **declarative source or provider**, passes through **registration, ingestion, processing, validation, stitching, and persistence**, is then **published via the Catalog API/UI**, and continues refreshing as the source changes. Locations/providers identify the source; processors transform data; schemas and policies validate correctness; stitching produces the complete entity along with its relations. Monitoring source ownership, processing status, refreshes, and orphans helps ensure the Catalog always reflects the current architecture and remains traceable when data errors occur.

## References

- [Backstage — Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — Catalog Concepts](https://backstage.io/docs/features/software-catalog/)
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage — Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
