# Reading Entities, Processing Status, and Source Links

## Learning Objectives

After completing this lesson in the **Software Catalog** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Read a Backstage entity across its apiVersion, kind, metadata, spec, relations, and status sections.
2. Uniquely identify an entity using the kind, namespace, and name triple; look it up via the Catalog UI or REST API.
3. Explain how entities move through ingestion, processing, and stitching, as well as why Catalog data can update with a delay.
4. Distinguish Catalog processing status, orphan status, runtime status, and build/deployment status.
5. Follow links from an entity to its managing location, source code repository, TechDocs, and DevOps tools.
6. Troubleshoot missing entities, stale metadata, missing relations, or unreadable YAML sources.

## 1. What Is an Entity and Where Is It Read From?

The **Software Catalog** is a directory of entities describing an organization's software and technical ecosystem. An entity can represent a service, website, library, API, system, infrastructure resource, group, or user. Entities help developers locate software, know who is responsible, understand dependencies, and open the right related tools.

Backstage typically stores entity definitions as YAML inside repositories, close to the source code the entity describes. The file is commonly named catalog-info.yaml, though neither filename nor path is forced into a single convention. The YAML file is registered or discovered by the Catalog; the Catalog reads, processes, stitches relations, and serves the finalized entity via its API.

Distinguish three things:

- **Entity descriptor:** the YAML/JSON data describing an entity.
- **Entity in the Catalog:** the result after ingestion, processing, and stitching by the Catalog.
- **Entity page:** the Backstage UI displaying entity data, relations, warnings, and plugin cards.

These three are related but not identical. A syntactically valid YAML file is not guaranteed to appear as an entity in the Catalog. Likewise, an entity displayed in the UI does not prove every annotation or relation reflects the latest state at the source.

## 2. Reading Entity Structure

A standard entity has an outer structure consisting of apiVersion, kind, metadata, and spec. The Catalog can also add relations, status, and computed data during processing.

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  namespace: default
  name: payment-api
  title: Payment API
  description: Payment processing API
  tags:
    - java
    - spring-boot
  labels:
    example.com/criticality: high
  annotations:
    github.com/project-slug: acme/payment-api
    backstage.io/techdocs-ref: dir:.
    backstage.io/source-location: url:https://github.com/acme/payment-api/
  links:
    - url: https://grafana.example.com/d/payment-api
      title: Service dashboard
      icon: dashboard
      type: monitoring
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: commerce
  providesApis:
    - payment-api
  dependsOn:
    - resource:default/payments-db
~~~

This example illustrates a Component; Group payments, System commerce, API payment-api, and Resource payments-db must exist or be appropriately registered in the Catalog so those references can navigate to the corresponding entities.

### 2.1. apiVersion and kind

- apiVersion indicates the descriptor model version. Built-in entities typically use backstage.io/v1alpha1.
- kind specifies the entity type, such as Component, API, System, Domain, Resource, Group, User, or Location.
- kind is not spec.type. Component is the entity kind, whereas spec.type: service describes the Component's classification per organizational convention.

By default, the Catalog allows certain common kinds from locations, typically Component, API, and Location. To ingest additional kinds, configure catalog.rules or rules on the location. When declaring catalog.rules, that list overrides the defaults; be sure to retain any default kinds the organization still wants to accept.

### 2.2. metadata: Identity, Description, and Links

| Field | Meaning | Usage |
| --- | --- | --- |
| metadata.name | Entity's identifying name in the namespace | Used to construct the entity reference |
| metadata.namespace | Naming scope | Defaults to `default` if omitted |
| metadata.title | Friendly display name | Can differ from name |
| metadata.description | Short description | Helps users understand the entity |
| metadata.tags | List of tags | Categorization and filtering |
| metadata.labels | Key/value metadata | Classification per organizational conventions |
| metadata.annotations | Key/value tool integrations | Supplies info to plugins or the Catalog |
| metadata.links | Additional links | Dashboards, runbooks, API docs, or external systems |

name should be stable and follow naming rules. title can be changed for readability without altering the entity reference. Avoid stuffing rapidly changing operational data into description.

labels usually fit categorization and filtering. annotations fit integration-specific semantics such as repository slugs, source locations, or TechDocs references. Annotations do not create plugins on their own and do not verify that external systems are up.

### 2.3. spec: Kind-Specific Semantics

spec varies by kind. For Component, common fields include:

- type: Component type such as service, website, or library.
- lifecycle: lifecycle stage such as experimental, production, or deprecated.
- owner: primary responsible entity.
- system: System the Component belongs to.
- providesApis, consumesApis: APIs provided or consumed by the Component.
- dependsOn: entities the Component needs to operate.

For API, spec can describe API type, definition format, or protocol. For Group/User, spec describes organizational info and membership relations. Do not apply a single spec schema across all kinds.

### 2.4. relations: Catalog-Generated Relationships

relations typically appear in entities returned by the Catalog API. Relations are generated from information in spec or by processors. Example:

~~~yaml
relations:
  - type: ownedBy
    targetRef: group:default/payments
  - type: partOf
    targetRef: system:default/commerce
  - type: providesApi
    targetRef: api:default/payment-api
  - type: dependsOn
    targetRef: resource:default/payments-db
~~~

In current APIs, the relation target is represented by targetRef, a full entity reference. Integration consumers should read relation.targetRef; do not rely on the deprecated legacy relation.target structure.

### 2.5. status: Status Information Attached to the Entity

status can contain status items generated by the Catalog or extensions. One type used by Backstage is backstage.io/catalog-processing, which surfaces errors during ingestion/processing, such as an unreadable repository or invalid YAML syntax.

~~~yaml
status:
  items:
    - type: backstage.io/catalog-processing
      level: error
      message: 'NotFoundError: File not found'
      error:
        name: NotFoundError
        message: File not found
~~~

This illustrates a status item that may appear in an entity returned by the Catalog; do not manually add this status to catalog-info.yaml as if it were team-owned metadata.

Backstage documentation currently describes the status model as evolving and warns that its structure may change. When building custom integrations, verify the docs and schema for your installed version; avoid hard dependencies on internal status items without a stable contract. On the entity page, processing errors are displayed by the `EntityProcessingErrorsPanel` component if included in the page layout.

## 3. Entity Reference: Identifying Exactly One Entity

An entity is uniquely identified by three parts:

\[
\text{EntityRef} = \text{kind}:\text{namespace}/\text{name}
\]

Examples:

~~~text
component:default/payment-api
group:default/payments
system:default/commerce
resource:default/payments-db
~~~

The full string format typically follows `[kind:][namespace/]name`. In descriptors, some contexts allow omitting kind or namespace because the Catalog can infer defaults. However, when passing entity references between APIs, plugins, and external systems, always use all three parts.

For example, payment-api may be inferred in a specific field's context, but component:default/payment-api is unambiguous when persisted in API contracts or logs. Entity refs should be normalized to lowercase per Backstage rules; receivers should handle them case-insensitively to avoid mismatches from senders.

**Common mistake:** two entities sharing the same metadata.name but differing in kind or namespace are not the same entity. When investigating 404s or misdirected relations, verify all three parts instead of looking only at the display name.

## 4. What Stages Does the Catalog Use to Process Entities?

Entities do not go straight from YAML to the UI page. The Catalog backend processes them in three main stages:

~~~mermaid
flowchart LR
    S["Data sources<br/>Git / app-config / provider"] --> I["Ingestion<br/>Entity Providers"]
    I --> P["Processing<br/>Policies + Processors"]
    P --> T["Stitching<br/>Combine entity, errors, relations"]
    T --> API["Final Entity<br/>Catalog REST API"]
    API --> UI["Catalog UI / Plugins"]
    P -. "Child entities, relations, errors" .-> T
~~~

### 4.1. Ingestion — Receiving Data

Entity Providers pull data from authoritative sources, transform them into entities, and notify the Catalog of added, updated, or deleted entities. Common sources are YAML files in Git, static locations in app-config, and integrated organizational or SCM systems.

At this stage, the Catalog performs basic checks to ensure entities have a minimal structure, such as having kind and metadata.name. More detailed validation rules are applied during processing.

Two source patterns are common:

- **Registered Location:** a URL/file or Location entity pointing to descriptors.
- **Entity Provider:** an integration actively emitting entities from external systems such as SCM, LDAP, or CMDB.

Each provider has its own identity and manages the set of entities it emits. When a provider signals entity deletion, the Catalog can delete that entity along with dependent data generated from it. Therefore, understand source ownership before modifying or deleting registrations.

### 4.2. Processing — Validation and Transformation

The Catalog picks up each unprocessed entity that is due and runs it through policies and processors. Processors can:

- Validate structure and schema.
- Normalize or enrich data.
- Generate relations from fields in spec.
- Emit related entities.
- Detect and record processing errors.

If a processor emits an error, the new entity does not replace the previous valid version in the final catalog when that prior version can be preserved. Thus, an entity still appearing in the Catalog does not mean the most recent sync succeeded.

### 4.3. Stitching — Assembling the Final Entity

Stitching combines processed entity data, errors, and incoming/outgoing relations with other entities to build the final object returned by the Catalog API. The Catalog's search/filter index is also updated from the stitched entity.

An entity only becomes visible via the Catalog API after completing this step. Pending or failed entities may not appear in standard Catalog listings yet.

### 4.4. Eventual Consistency

The Catalog continuously reflects external data sources. Changes to YAML, Git providers, Groups, or processors can take some time to pass through ingestion, processing, and stitching.

When a user just edited a file but the UI has not changed, distinguish between:

- The change has not been detected by the provider yet.
- The entity is queued for processing.
- Processing hit an error, so the old valid version remains displayed.
- Processing finished, but the stitched entity or query index has not reflected it as expected yet.
- The UI/plugin is caching data or displaying a different source.

Do not assume by default that this is a frontend bug.

## 5. Reading Processing Status and Finding Errored Entities

### 5.1. Processing Errors on Existing Entities

When the Catalog cannot read a new source or process a new version, the old entity may remain in the final catalog. The `backstage.io/catalog-processing` status item can explain the error. Examples:

| Status | Meaning to Investigate | First Action |
| --- | --- | --- |
| error with NotFoundError | Source or file is no longer reachable | Check URL, branch, path, and read permissions |
| error with YAML parse error | Descriptor has syntax or structural error | Check YAML, indentation, and data types |
| error with validation error | Entity violates policy/schema | Cross-check kind, apiVersion, and required fields |
| error from processor | Enrichment or relation generation logic failed | Check backend logs and processor name |
| No processing error status | No processing error surfaced on the entity yet | Continue checking source, location, and provider |

Do not infer that the absence of an error status means all DevOps systems are healthy. Catalog status is not deployment health, CI status, or uptime.

### 5.2. Entity Not Yet Appearing in the Catalog

If an entity is completely missing from `/catalog`, look in the unprocessed area. The **Catalog Unprocessed Entities** plugin helps distinguish:

- **Failed:** entity has validation or parsing errors preventing processing from completing.
- **Pending:** entity was discovered or queued but has not finished processing.

The plugin can display the raw entity as JSON so operators can inspect the input data. Depending on version and app setup, you need the frontend package `@backstage/plugin-catalog-unprocessed-entities` and backend module `@backstage/plugin-catalog-backend-module-unprocessed`; the standalone page may be disabled by default, or the tab may appear inside DevTools if the corresponding plugin is installed.

Enabling diagnostic plugins does not automatically fix YAML or permissions. It helps pinpoint where the entity is stuck so you can fix the right source.

### 5.3. Orphan Entities

An orphan entity is an entity no longer kept alive by any registered location or config location. The Catalog can automatically add the annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/orphan: 'true'
~~~

This annotation is managed by the Catalog; never add it manually to a descriptor. Orphaning happens when a parent Location stops referencing a child file, a metadata file is moved without updating registration, or a discovery processor no longer finds the entity.

Orphan **does not mean processing error**:

- Processing error: the source cannot be read or new data failed processing.
- Orphan: the entity is no longer kept active by a registered location/source.
- Missing entity: the entity is absent from the final catalog, possibly because it has not been ingested, is pending, failed, was deleted, or is disallowed.

By default, the Catalog has a cleanup strategy for orphans; this can be changed to `catalog.orphanStrategy: keep` if the organization wants to retain orphan entities for operator handling. Before deleting, determine the root cause and owning source.

## 6. Source Links: Where Did the Entity Come From?

An entity page often displays several kinds of links. Not all links carry the same meaning.

| Link Type | Annotation or Field | Meaning |
| --- | --- | --- |
| Where the Catalog manages the entity | backstage.io/managed-by-location | Location the Catalog uses to fetch the entity |
| Original registration location | backstage.io/managed-by-origin-location | Initial location leading to the entity; may differ from current managing location |
| Entity source code | backstage.io/source-location | Location referencing the source repository or directory |
| View descriptor | backstage.io/view-url | Canonical URL to view the metadata file |
| Edit descriptor | backstage.io/edit-url | URL opening the metadata file in edit mode |
| Documentation source | backstage.io/techdocs-ref | TechDocs source location |
| GitHub repository | github.com/project-slug | Repository slug recognized by the GitHub plugin |

### 6.1. managed-by-location and managed-by-origin-location

These two annotations are added automatically by the Catalog during ingestion and should generally not be written manually.

- `backstage.io/managed-by-location` points to the location where the entity is currently managed/found.
- `backstage.io/managed-by-origin-location` points to the location where initial registration led to the entity.

In simple cases, both values are identical. If the root location points to another Location or an intermediate location, they can differ.

The value has the form `type:target`, e.g. `url:https://github.com/acme/payment-api/blob/main/catalog-info.yaml`. Do not naively split the string on every `:` because the target itself can contain colons.

A single location can be the source for multiple entities; therefore, do not assume every location annotation maps to one unique file.

### 6.2. source-location, view-url, and edit-url

If metadata is managed centrally in a separate repository while source code resides in each service's repository, `backstage.io/source-location` links to where the source code lives.

If an entity is generated from Jsonnet, Helm, templates, or a central file rather than a `catalog-info.yaml` inside the service repo, `backstage.io/view-url` and `backstage.io/edit-url` can customize the metadata view/edit links.

Example:

~~~yaml
metadata:
  annotations:
    backstage.io/view-url: https://github.com/acme/platform-catalog/blob/main/services/payment-api.yaml
    backstage.io/edit-url: https://github.com/acme/platform-catalog/edit/main/services/payment-api.yaml
    backstage.io/source-location: url:https://github.com/acme/payment-api/
    github.com/project-slug: acme/payment-api
~~~

`source-location` is a location reference. If the URL points to a directory, end it with a `/` so relative path resolution behaves reliably.

### 6.3. TechDocs Link

`backstage.io/techdocs-ref` indicates the documentation source location for TechDocs to read and build docs pages. A common value is `dir:.`, meaning the directory relative to `catalog-info.yaml` containing `mkdocs.yml`.

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

If documentation lives in another repository or entity, `backstage.io/techdocs-entity` and `backstage.io/techdocs-entity-path` may be needed depending on the supported model. Do not confuse `techdocs-ref` with a source code link: a service can have source code in repo A and docs in repo B.

### 6.4. Links in metadata.links

When you simply need a URL to a dashboard, runbook, or external system, `metadata.links` is usually easier to read than inventing new annotations:

~~~yaml
metadata:
  links:
    - url: https://grafana.example.com/d/payment-api
      title: Metrics dashboard
      icon: dashboard
      type: monitoring
    - url: https://runbooks.example.com/payment-api
      title: Incident runbook
      type: runbook
~~~

These links are display metadata; they do not verify permissions or URL availability. If a dashboard is sensitive, the dashboard system itself must enforce its own authentication/authorization.

## 7. Reading Relations to Understand the Software Ecosystem

The Catalog builds a graph of entities and relations. Each relation has:

- **Source:** the entity holding the relation.
- **Type:** the meaning of the relationship.
- **Target:** the referenced entity, represented by `targetRef`.

Relations typically come in inverse pairs. For example, a Component is `ownedBy` a Group, while the Group can have `ownerOf` pointing to the Component. Relations are directed; do not assume a relation is always written as two independent symmetric lines in descriptors.

### 7.1. Common Relations

| Relation | Inverse Relation | Meaning |
| --- | --- | --- |
| ownedBy | ownerOf | Entity is the responsibility of a User/Group |
| partOf | hasPart | Entity is part of a System/Domain or other structure |
| providesApi | apiProvidedBy | Component provides an API |
| consumesApi | apiConsumedBy | Component consumes an API |
| dependsOn | dependencyOf | Entity depends on another entity |
| memberOf | hasMember | User or Group is a member of a Group |

Built-in relations are typically generated from fields in `spec`. For instance, `spec.owner` generates `ownedBy`; `spec.dependsOn` generates `dependsOn`; `spec.providesApis` generates `providesApi`.

### 7.2. Payment Service Graph Example

~~~mermaid
flowchart TD
    TEAM["Group: payments"] -->|"ownerOf"| SVC["Component: payment-api"]
    SYS["System: commerce"] -->|"hasPart"| SVC
    SVC -->|"providesApi"| API["API: payment-api"]
    SVC -->|"dependsOn"| DB["Resource: payments-db"]
    SVC -->|"dependsOn"| AUTH["Component: identity-service"]
~~~

From Component `payment-api`, a developer can trace its owner, provided API, dependent database, and authentication service. Selecting a related entity on the Catalog page lets them continue navigating through the graph.

### 7.3. Relations Can Be Dangling

A relation can reference an entity that does not yet exist in the Catalog. For instance, a Component declares `spec.owner: group:default/payments` before Group `payments` has been ingested. The relation can still be emitted; a missing target does not necessarily cause the source entity to disappear.

When investigating a relation whose target page cannot be opened:

1. Read the full `targetRef`.
2. Look up the target entity by kind, namespace, and name.
3. Check whether the target Group/User/Component has been ingested.
4. Check namespace and entity reference formatting.
5. Check the processor or model generating the relation.
6. Determine whether this is a temporary dangling reference or an actual metadata error.

Do not call the Catalog API from inside a processor solely to verify every target exists. The Catalog is eventually consistent; hard-failing relations just because a target entity has not appeared yet can cause race conditions and slow down processing. Relation quality can be audited via separate audit jobs, warning plugins, or governance workflows.

### 7.4. Ownership Is Not Runtime Permission

`ownedBy` expresses who is responsible for maintaining an entity and serves as the point of contact during incidents. It primarily helps humans understand ownership within the Catalog. Never use this relation to make runtime authorization decisions for Kubernetes, cloud, or CI/CD.

If a team should only deploy to a specific namespace, configure RBAC/IAM/policies in the execution system. The Catalog can supply owner context for user experiences, but it does not replace enforcement.

## 8. Reading Entities via the Catalog REST API

The Catalog backend exposes a JSON REST API. In many deployments, the base URL is `backend.baseUrl` plus `/api/catalog`; the exact URL may differ if a reverse proxy or deployment configures a custom prefix.

Useful endpoints:

| Endpoint | Purpose |
| --- | --- |
| GET /entities/by-query | Search entities by filter, text, fields, sort, and cursor |
| GET /entities/by-name/{kind}/{namespace}/{name} | Read one entity by entity reference |
| POST /entities/by-refs | Read a batch of entities by a list of refs |
| GET /locations/by-entity/{kind}/{namespace}/{name} | Find locations associated with an entity |
| POST /refresh | Request refreshing an entity by entityRef |
| POST /validate-entity | Validate a descriptor for schema errors via API |

Some endpoints may require an `Authorization: Bearer` header with a Backstage token depending on instance policy and configuration.

### 8.1. Reading a Single Entity

Example fetching Component `payment-api`:

~~~bash
curl -sS \
  "http://localhost:7007/api/catalog/entities/by-name/component/default/payment-api"
~~~

The result is the final JSON entity after processing and stitching, not the initial raw YAML. You may see `relations`, Catalog-added annotations, or `status` if processing errors occurred.

### 8.2. Searching Multiple Entities

Example finding Components with type `service`:

~~~bash
curl -sS \
  "http://localhost:7007/api/catalog/entities/by-query?filter=kind=component,spec.type=service&limit=20"
~~~

The response contains `items`, `totalItems`, and `pageInfo`. If `pageInfo.nextCursor` is present, use the cursor to fetch the next page. The `by-query` endpoint supports filtering, field selection, `orderField`, full-text search, and cursor pagination; avoid the legacy `/entities` endpoint for new queries when `by-query` is available.

You can filter by relation, such as all Components owned by Group `payments`:

~~~text
/api/catalog/entities/by-query?filter=kind=component,relations.ownedBy=group:default/payments
~~~

Or find orphan entities:

~~~text
/api/catalog/entities/by-query?filter=metadata.annotations.backstage.io/orphan=true
~~~

When making actual URL requests, encode special characters if required by the client or proxy. Conditions within a single filter set are combined with AND; multiple filter sets are combined with OR.

### 8.3. Finding an Entity's Location

Example:

~~~bash
curl -sS \
  "http://localhost:7007/api/catalog/locations/by-entity/component/default/payment-api"
~~~

The endpoint returns locations associated with the entity, typically including `id`, `target`, and `type`. This is a clue to locate the source registered with the Catalog. If no location is found, check whether the entity was created by a provider or another flow, and inspect any `managed-by` annotations present.

### 8.4. Refresh Does Not Fix Source Data

The `POST /refresh` endpoint requests the Catalog to re-process an entity by `entityRef`. It does not fix YAML, grant Git access permissions, or create missing relations if the source data does not declare those relations.

Example body:

~~~json
{
  "entityRef": "component:default/payment-api"
}
~~~

After refreshing, still wait for processing and stitching to finish before reading the entity again. If the root cause is an unreachable repository, repeated refreshes will not solve the underlying problem.

## 9. Distinguishing Commonly Confused Statuses

| Concept | Where It Is Represented | Question It Answers |
| --- | --- | --- |
| Catalog processing status | `status.items`, processing error | Did the Catalog succeed in reading and processing the metadata? |
| Pending/failed unprocessed entity | Unprocessed Entities plugin/backend module | Is the entity missing from the final catalog because it is pending or failed? |
| Orphan | `backstage.io/orphan: 'true'` | Is the entity still kept alive by a registered location/source? |
| Build status | CI plugin or CI provider | Did the latest pipeline/build succeed or fail? |
| Deployment/runtime health | CD, Kubernetes, monitoring plugins | Is the workload running and healthy? |
| Ownership | `spec.owner` and `ownedBy` relation | Which team is responsible for the entity? |

A Component can simultaneously:

- Have a processing error status because the latest repository read failed.
- Still show metadata from the previous version.
- Have `ownedBy` pointing to Group `payments`.
- Have a CI card reporting the latest build succeeded from an older pipeline.
- Have a runtime dashboard reporting the workload is unhealthy.

These signals do not contradict each other when they come from different sources and update timestamps. The entity page should make data sources and update timestamps clear when plugins render dynamic status.

## 10. Practical Investigation Workflow

Suppose a developer reports: "payment-api still shows up in the Catalog, but the owner and repository link are outdated; the page also reports a processing error."

Follow these steps in order:

1. **Identify the entity:** use `component:default/payment-api` and verify kind/namespace/name.
2. **Read the entity JSON:** fetch the entity via `/entities/by-name/...` and inspect metadata, spec, relations, and status.
3. **Check processing errors:** read `status.items` and messages; if needed, check backend logs or related events.
4. **Trace the location:** check `managed-by-location`, `managed-by-origin-location`, and the `/locations/by-entity/...` endpoint.
5. **Check the source:** open the repository/branch/file, verify read permissions, path, YAML content, and latest commit.
6. **Check the owner entity:** verify `spec.owner` points to the right Group/User reference and that the target entity exists.
7. **Check orphan state:** if the orphan annotation is present, identify which parent location or provider stopped keeping the entity alive.
8. **Fix at the authoritative source:** update metadata in Git or the integration provider, never by directly editing the JSON returned from the API.
9. **Wait for processing or request a refresh:** then re-read the entity and confirm status/relations/links updated.
10. **Check source plugins:** verify repository links, TechDocs, CI/CD, or dashboards work with appropriate access permissions.

Do not delete an entity managed by an active source just to force a UI refresh. The entity can be re-emitted immediately by the provider/location. To remove an entity, unregister or update the owning location/provider; direct deletion is only appropriate in cases like orphan entities under governance workflows.

## 11. Checklist for Reading an Entity Before Assisting Development Teams

- [ ] Identify full `kind:namespace/name`.
- [ ] Check `apiVersion`, `kind`, `metadata.name`, `metadata.namespace`.
- [ ] Read `title`, `description`, `tags`, `labels`, `annotations`, `links`.
- [ ] Check `spec.owner`, `spec.system`, `spec.type`, `spec.lifecycle`, and dependencies appropriate for the kind.
- [ ] Read `relations` by `type` and `targetRef`.
- [ ] Inspect `status.items` to identify Catalog processing errors if any.
- [ ] Check the `backstage.io/orphan` annotation.
- [ ] Identify `managed-by-location` and `managed-by-origin-location`.
- [ ] Open the right source location, metadata view/edit links, and TechDocs source.
- [ ] Cross-check CI/CD/runtime status in the corresponding source systems.
- [ ] If the entity does not appear, inspect Unprocessed Entities to distinguish pending from failed.
- [ ] Record the source of truth, commit, or update timestamp when reporting errors.

## 12. Practice Exercise

An entity returned from the Catalog API contains the following data:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-api
  namespace: default
  annotations:
    backstage.io/managed-by-location: url:https://git.example.com/platform/catalog.yaml
    backstage.io/managed-by-origin-location: url:https://git.example.com/platform/root-location.yaml
    backstage.io/orphan: 'true'
spec:
  type: service
  owner: group:default/commerce
relations:
  - type: ownedBy
    targetRef: group:default/commerce
  - type: dependsOn
    targetRef: resource:default/orders-db
status:
  items:
    - type: backstage.io/catalog-processing
      level: error
      message: 'NotFoundError: File not found'
~~~

Answer the following:

1. Which entity reference identifies this entity?
2. What do `managed-by-location` and `managed-by-origin-location` say about the source?
3. Does `backstage.io/orphan: 'true'` mean the entity has already been deleted from the Catalog?
4. What type of issue is `status.items` reporting?
5. Why does the entity still appear despite having a processing error?
6. What should be checked to find out why the owner or database dependency cannot be navigated to?
7. If you want to fix metadata, where should you make the change?

**Reference notes:**

- The entity ref is `component:default/order-api`.
- The two locations may differ because the origin location references another location.
- The orphan marker is a warning added by the Catalog when an entity is no longer kept alive by a location; the entity may still persist for a period depending on the orphan strategy.
- Processing status reports a source/file not found error; the Catalog may retain the previous valid entity version.
- Look up `group:default/commerce` and `resource:default/orders-db`, verifying the sources and relation targets.
- Fix the location or authoritative source file, then let the Catalog re-ingest, process, and stitch.

## 13. Key Takeaways

- An entity is a structured description; its entity reference is formed from kind, namespace, and name.
- The Catalog API returns the final entity after ingestion, processing, and stitching, not raw YAML.
- `status.items` reflects certain Catalog processing errors; it is not the application's runtime health.
- An older entity may remain visible when a new ingestion fails; always inspect status and source.
- `backstage.io/orphan` is managed by the Catalog and warns that the entity is no longer kept alive by a location.
- `managed-by-location`, `managed-by-origin-location`, `source-location`, `view-url`, `edit-url`, and `techdocs-ref` serve distinct linking purposes.
- Relations are directed edges in the entity graph; use full `targetRef` values and do not treat `ownedBy` as RBAC.
- Edit data at the authoritative source, then re-verify via the Catalog API after processing completes.

## References

1. [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/) — ingestion, processing, stitching, errors, and orphaning.
2. [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/) — entity structure and field meanings.
3. [Backstage — Entity References](https://backstage.io/docs/features/software-catalog/references/) — entity references by kind, namespace, and name.
4. [Backstage — Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/) — managed-by, source location, TechDocs, and source links.
5. [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/) — ownership, API, and dependency relations.
6. [Backstage — Well-known Statuses](https://backstage.io/docs/next/features/software-catalog/well-known-statuses/) — status items and `backstage.io/catalog-processing`; note that the documentation is evolving.
7. [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/) — querying entities, locations, relations, and the refresh API.
8. [Backstage — Unprocessed Entities](https://backstage.io/docs/next/features/software-catalog/unprocessed-entities/) — inspecting pending, failed, and raw entity data.
9. [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/) — Catalog overview and ways to ingest entities.
