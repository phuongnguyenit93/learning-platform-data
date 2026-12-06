# Distinguishing Declared Data from System-Generated Relations and Status

## Learning Objectives

After completing this lesson in the **Software Catalog** chapter, you will be able to:

1. Distinguish data declared by the development team in `catalog-info.yaml` from data added by Backstage during entity processing.
2. Explain why `spec.owner`, `spec.system`, and other references generate `relations` in entities returned by the Catalog API.
3. Read directed relations such as `ownedBy`, `partOf`, `dependsOn` alongside their corresponding inverse relations.
4. Distinguish `spec.lifecycle`, Catalog processing status, orphan markers, and service runtime health.
5. Identify the right place to fix when an owner, relation, or status does not display as expected.

In the **DEVOPS_BACKSTAGE** module, the Software Catalog provides a shared model for discovering services, APIs, resources, systems, domains, and owning teams. To use the Catalog accurately, you must understand which data is a contract declared by software teams, which data is processed output, and which data reflects system-managed state. Confusing these layers can lead teams to try editing `relations` directly in YAML, mistake `lifecycle: production` for a healthy service, or mistakenly delete an entity after a single failed processing cycle.

## 1. An Entity Has Multiple Data Layers

A Backstage entity usually starts from a descriptor, such as `catalog-info.yaml` in a repository. The descriptor declares the identity, metadata, and specification of a software asset. The Catalog ingests the descriptor, validates it, runs processors, generates relations, and stitches the results to serve via the Catalog API.

```mermaid
flowchart TB
  SRC["Team-managed descriptor<br/>catalog-info.yaml"] --> ING["Ingestion<br/>Location / Entity Provider"]
  ING --> RAW["Raw entity"]
  RAW --> PROC["Processing<br/>validation + processors"]
  PROC --> REL["Relations and processing errors"]
  PROC --> PROCENT["Processed entity"]
  REL --> STITCH["Stitching"]
  PROCENT --> STITCH
  STITCH --> FINAL["Final entity"]
  FINAL --> API["Catalog API"]
  API --> UI["Catalog UI / plugins"]
  RUNTIME["Git / CI/CD / Kubernetes / Monitoring"] --> PLUGIN["Plugins querying live data"]
  UI --> PLUGIN
```

Information can be categorized into three layers:

| Layer | Examples | Who Is Responsible? |
| --- | --- | --- |
| **Declared data** | `metadata.name`, `spec.type`, `spec.lifecycle`, `spec.owner`, `spec.dependsOn` | Team owning the descriptor or authoritative data source |
| **Catalog-generated or aggregated data** | `relations`, location-management metadata, orphan markers, processing status/errors | Catalog backend, entity providers, and processors |
| **Operational status from external systems** | Running pipelines, deployments, pod health, error rates, alerts | CI/CD, Kubernetes, and observability platforms; typically queried by plugins |

An entity read from the Catalog API can contain both declared fields and processed fields. Therefore, never inspect a JSON response and assume every field in it was written inside `catalog-info.yaml`.

## 2. Declared Data in the Descriptor

The descriptor represents information the team intends to publish and maintain. Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  namespace: default
  title: Invoice API
  description: Service for issuing and querying invoices
  tags:
    - java
    - spring-boot
  annotations:
    backstage.io/techdocs-ref: dir:.
    github.com/project-slug: example-org/invoice-api
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
  system: billing
  providesApis:
    - invoice-api
  consumesApis:
    - customer-api
  dependsOn:
    - resource:default/invoice-db
```

Each field serves a distinct purpose:

- `apiVersion` and `kind` specify the model version and entity type.
- `metadata.name` together with `metadata.namespace` form the entity identifier. Namespace typically defaults to `default` if omitted; using full refs improves readability and prevents mistakes across multiple namespaces.
- `title`, `description`, and `tags` help humans find and understand the asset.
- `annotations` provide integration keys or hints for plugins, such as documentation location and repository identifier. Some annotations are declared by authors; others are managed by the Catalog.
- `spec.type` classifies the component per organizational conventions.
- `spec.lifecycle` describes the declared lifecycle stage, such as `experimental`, `production`, or `deprecated`.
- `spec.owner` references the primary responsible User or Group.
- `spec.system`, `providesApis`, `consumesApis`, and `dependsOn` declare semantic links between entities.

Values in `spec` are input data for the Catalog to interpret. They are not always the final representation displayed by the frontend. In particular, declaring a reference does not create the target entity; the referenced Group, API, System, or Resource must exist in the Catalog with a matching entity ref.

### Distinguishing Field, Annotation, and Relation

| Item | Purpose | Example |
| --- | --- | --- |
| `spec.owner` | Declares the responsible entity | `group:default/team-billing` |
| `metadata.annotations` | Supplies key/value metadata for integrations | `backstage.io/techdocs-ref: dir:.` |
| `relations` | Describes Catalog-processed relationships between two entities | `ownedBy` pointing to `group:default/team-billing` |

`spec.owner` is the source declaration. `relations` is the processed relationship derived from that declaration. The two fields are connected but do not replace each other.

## 3. How Are Relations Generated?

Relations are directed edges in the Software Catalog graph. Each relation has:

- **Source:** the entity currently being read, i.e. the entity holding the relation.
- **Type:** the relationship type from source to target.
- **Target:** the referenced entity, represented by `targetRef`.

For example, when a component declares `spec.owner: group:default/team-billing`, a processor can generate an `ownedBy` relation from the component to the group. When reading the Group entity, the Catalog can expose the inverse relation `ownerOf` pointing back to the component.

Standard relations are typically generated from the following declared fields:

| Source Field | Relation on Declaring Entity | Inverse Relation on Target Entity |
| --- | --- | --- |
| `spec.owner` | `ownedBy` | `ownerOf` |
| `spec.system` | `partOf` | `hasPart` |
| `spec.domain` or `spec.subdomainOf` depending on entity kind | `partOf` | `hasPart` |
| `spec.providesApis` | `providesApi` | `apiProvidedBy` |
| `spec.consumesApis` | `consumesApi` | `apiConsumedBy` |
| `spec.dependsOn` | `dependsOn` | `dependencyOf` |
| `spec.memberOf` | `memberOf` | `hasMember` |
| `spec.parent` / `spec.children` | `childOf` / `parentOf` | Corresponding inverse relation |

These are common well-known relations; exact generation depends on entity `kind`, processors, and schema. Do not apply a `spec` field to any entity kind whose descriptor format does not support that field.

### Example Processed Output

From the `invoice-api` descriptor, the final entity returned by the Catalog API may include data similar to:

```json
{
  "kind": "Component",
  "metadata": {
    "name": "invoice-api",
    "namespace": "default",
    "title": "Invoice API",
    "annotations": {
      "backstage.io/techdocs-ref": "dir:.",
      "backstage.io/managed-by-location": "url:https://github.com/example-org/invoice-api/blob/main/catalog-info.yaml"
    }
  },
  "spec": {
    "type": "service",
    "lifecycle": "production",
    "owner": "group:default/team-billing",
    "system": "billing"
  },
  "relations": [
    {
      "type": "ownedBy",
      "targetRef": "group:default/team-billing"
    },
    {
      "type": "partOf",
      "targetRef": "system:default/billing"
    },
    {
      "type": "providesApi",
      "targetRef": "api:default/invoice-api"
    },
    {
      "type": "consumesApi",
      "targetRef": "api:default/customer-api"
    },
    {
      "type": "dependsOn",
      "targetRef": "resource:default/invoice-db"
    }
  ]
}
```

This is an illustrative response explaining the difference between `spec` and `relations`, not JSON to copy into a descriptor. `relations` is a read-only list on entities retrieved from the Catalog API. Inverse relations are represented on the entity at the other end once those relations are generated.

### Directed Relations

Read relations from the right entity's perspective:

```mermaid
flowchart LR
  C["Component<br/>invoice-api"] -->|"ownedBy"| G["Group<br/>team-billing"]
  G -->|"ownerOf"| C
  C -->|"partOf"| S["System<br/>billing"]
  S -->|"hasPart"| C
  C -->|"dependsOn"| R["Resource<br/>invoice-db"]
  R -->|"dependencyOf"| C
  C -->|"providesApi"| A["API<br/>invoice-api"]
  A -->|"apiProvidedBy"| C
```

`ownedBy` and `ownerOf` are not interchangeable ways to write the same direction. When querying the component, `ownedBy` points to the Group; when querying the Group, `ownerOf` points to the component. The same applies to all other inverse relation pairs.

A relation also does not imply that the target system is operational. `dependsOn` indicates a modeled dependency; it does not prove the database is reachable. `providesApi` indicates the component provides an API per the Catalog model; it does not prove the endpoint currently returns HTTP 200.

## 4. Relations Are Not a Field for Authors to Maintain Manually

Do not add `relations` to `catalog-info.yaml` as if it were normal source data. Descriptors declare relationships using semantically appropriate `spec` fields; processors interpret them and the Catalog stores the processed relations.

Proper example in a descriptor:

```yaml
spec:
  owner: group:default/team-billing
  system: system:default/billing
  dependsOn:
    - resource:default/invoice-db
```

After processing, the Catalog creates `ownedBy`, `partOf`, and `dependsOn` on the corresponding entity, along with inverse relations on the target entities.

If a relation displays incorrectly, check:

1. Which `spec` field is the source generating that relation?
2. Does the entity ref have the right `kind`, `namespace`, and `name`?
3. Has the target entity been registered and processed in the Catalog?
4. Is any custom processor modifying or emitting relations?
5. What relations is the final entity currently returning in the Catalog API?

If an organization needs a custom relation not supported by the standard model, consider a custom entity processor or Catalog extension mechanism appropriate for your running version. Clearly define semantics, direction, valid entity kinds, and how plugins consume it. Never edit the Catalog database directly to force a relation to appear.

## 5. Catalog-Managed Metadata

Certain metadata in a final entity is added by the Catalog to manage provenance and entity lifecycle. These are not fields application teams should set arbitrarily.

| Metadata/annotation | Role | How to Handle |
| --- | --- | --- |
| `metadata.uid` | Internal entity identifier in the Catalog | Leave managed by Catalog |
| `metadata.etag` | Version marker used in APIs and synchronization | Leave managed by Catalog |
| `backstage.io/managed-by-location` | Direct location managing/ingesting the entity | Inspect registration source when tracing provenance |
| `backstage.io/managed-by-origin-location` | Origin location leading to the entity in registration flows | Use to understand origin |
| `backstage.io/orphan` | Marks entities that have lost management links from parent sources | Investigate source relations and orphan policy |

`backstage.io/source-location` and `backstage.io/techdocs-ref` are examples of navigation/integration annotations that can be declared in descriptors. They differ from `managed-by-*` annotations maintained by the Catalog.

Never manually set `metadata.uid`, `etag`, `managed-by-location`, or `backstage.io/orphan` in a descriptor file to alter Catalog state. If you need to change where an entity is managed, do so via location/provider registration workflows and inspect the data source.

## 6. Distinguishing Lifecycle, Processing Status, Orphan, and Runtime Health

The word "status" can carry several meanings. When reading an entity page, identify which layer a status refers to.

| Concept | Source | What Question Does It Answer? | Can It Conclude a Service Is Healthy? |
| --- | --- | --- | --- |
| `spec.lifecycle` | Descriptor or declarative source | Which product lifecycle stage is the service in? | No |
| Catalog processing status/errors | Catalog backend | Was the entity ingested and processed successfully? | No |
| `backstage.io/orphan` | Catalog stitching | Is the entity still retained by a parent source in the management graph? | No |
| Runtime health / deployment status | Kubernetes, CI/CD, monitoring, or plugins | How are the application, pipeline, or workload performing right now? | Potentially, within the signal's scope and timestamp |

### 6.1 `spec.lifecycle` Is Owner-Declared Classification

Example:

```yaml
spec:
  lifecycle: production
```

The value `production` states that the component has reached production stage and is maintained per organizational convention. It is not a health check result. A service can have `lifecycle: production` while its deployment is failing, its database has lost connectivity, or its error rate is spiking.

Conversely, a component with `lifecycle: experimental` may run reliably in a sandbox environment. Lifecycle supports classification and lifecycle governance, not replacing metrics or deployment status.

### 6.2 Processing Status Reflects the Catalog Cycle

The Catalog ingests and processes entities asynchronously. When a descriptor is unreadable, YAML is invalid, or references/processors fail, the Catalog can record a processing error. For many error types, the final entity may include a `status` field describing the issue; the UI can display errors via components like `EntityProcessingErrorsPanel`.

An important detail: if a new processing run fails, the Catalog may retain the latest successfully processed final entity rather than replacing it with a broken version. Therefore, the entity page may still open and show stale data while processing status reports an error. "Entity still appears" does not mean "data was just updated successfully".

When investigating, inspect processing status/errors, backend events/logs, and the entity's update timestamp. Never assume processing succeeded merely because the Catalog API returns an entity.

### 6.3 Orphan Is a Management Relationship State

During processing, the Catalog tracks internal links from parent entities to child entities emitted by processors. If a child entity is no longer retained by any parent source, it can become orphaned. Stitching will add the annotation:

```yaml
metadata:
  annotations:
    backstage.io/orphan: 'true'
```

This annotation is added by the Catalog and should not be declared manually. Orphan does not necessarily mean the file was deleted or the service stopped running. It indicates the entity lost its management path from a parent source in the Catalog graph and needs review.

According to Backstage documentation, orphaned entities can be retained for inspection or automatically removed depending on `catalog.orphanStrategy` configuration; default behavior and actual configuration should be verified against your deployed version. When an entity becomes orphaned unexpectedly, locate the parent location, `targets` list, provider, or processor that previously emitted it.

### 6.4 Runtime Health Belongs to Operational Systems

Pipeline, deployment, pod, error rate, and latency states change rapidly. They should come from CI/CD, Kubernetes, or observability systems via plugins/backend integrations. The Catalog can hold stable identifiers so plugins know which resources to query.

For example, an annotation identifying a workload helps a plugin find the namespace and deployment. The plugin then queries the runtime system with appropriate permissions and displays when the data was fetched. Never write a manual `status: healthy` value in a descriptor to replace health checks.

## 7. Example: Handling an Ownership Change

Suppose `invoice-api` is handed over from `team-billing` to `team-finance`. The descriptor is the declarative source of the owner:

```yaml
spec:
  owner: group:default/team-finance
```

Expected flow:

1. The organization's administration team ensures `group:default/team-finance` exists in the Catalog, typically via an IdP sync provider.
2. The service owner opens a pull request updating `spec.owner` in the repository.
3. Reviewers confirm the handover and merge the change.
4. The Catalog detects the change, ingests it, and runs processors.
5. Processors generate an `ownedBy` relation to `team-finance`; the inverse `ownerOf` relation appears on the corresponding Group.
6. Catalog stitching updates the final entity and the API serves the new data after the processing cycle.
7. Users inspect both the component page and the Group page to confirm the bidirectional relations.

If the Group entity does not exist yet or the ref has the wrong namespace, the relation may not point to the entity users expect. Inspect both the owner declaration and the target entity.

**Changing `spec.owner` does not grant repository write access, deployment permissions, or Kubernetes access.** Actual permissions must be updated in Git providers, CI/CD, cloud, or identity systems through separate workflows.

## 8. Troubleshooting Common Scenarios

| Symptom | Layer to Inspect | Resolution Path |
| --- | --- | --- |
| `spec.owner` is right, but page does not show expected owner | Entity ref and relations | Check target Group/User, namespace, and processing errors |
| Component has `dependsOn`, but graph shows no dependency | Descriptor, processors, and target entity | Check ref syntax, supported kinds, and final entity |
| Group does not list component even though component declares owner | Inverse relations and processing | Read the Group entity from the Catalog API; inspect `ownerOf` |
| Lifecycle is `production`, yet service is down | Runtime integrations | Check CI/CD, Kubernetes, monitoring; lifecycle is not health |
| Entity has `backstage.io/orphan: 'true'` | Parent source/provider/processor | Find what previously emitted the entity and decide whether to re-register or remove |
| Entity still appears, yet shows a processing error | Processing status | Inspect ingest/processor errors, Git source, and latest final version |
| Relation still points to old owner after PR merge | Ingestion and processing delay | Check last sync time, events/logs, and entity API |

### Layered Investigation Flow

```mermaid
flowchart TD
  START["Information on entity page is wrong"] --> SOURCE["Check descriptor / authoritative source"]
  SOURCE --> VALID{"Declared data correct?"}
  VALID -- "No" --> FIX["Fix source and review"]
  VALID -- "Yes" --> PROC["Check ingestion, processors, and processing errors"]
  PROC --> ERR{"Errors or pending processing?"}
  ERR -- "Yes" --> REPAIR["Fix source/provider/processor; wait for re-processing"]
  ERR -- "No" --> REL["Read final entity and relations via Catalog API"]
  REL --> EXPECT{"Relations accurate?"}
  EXPECT -- "No" --> REF["Check entity ref, kind, namespace, and custom processors"]
  EXPECT -- "Yes" --> RUNTIME["If health is needed, query CI/CD / runtime / monitoring"]
  FIX --> PROC
  REPAIR --> REL
  REF --> PROC
```

This workflow keeps fixes in the right place of responsibility: source metadata is fixed at the source; sync errors are handled in providers/processors; runtime health is fetched from operational systems.

## 9. Inspecting Entities via the Catalog API

When debugging, read the final entity via the Catalog API or developer portal UI. The API is commonly accessed at `/api/catalog/entities/by-name/{kind}/{namespace}/{name}`; exact paths and access permissions may vary by deployment configuration.

When reading the response, focus on:

- `metadata.name` and `metadata.namespace`: does the entity have the right identity?
- `metadata.annotations`: which annotations were declared in the descriptor versus managed by the Catalog?
- `spec`: are source fields like `owner`, `lifecycle`, `system`, and `dependsOn` accurate?
- `relations`: which relations did the Catalog create and where does `targetRef` point?
- `status`: are there any processing errors or warnings?

Example query to check owner and relations:

```bash
curl -H "Authorization: Bearer $CATALOG_TOKEN" \
  "https://portal.example.com/api/catalog/entities/by-name/component/default/invoice-api"
```

This is an illustrative example; API base URL, authentication, and Catalog read permissions depend on your environment. Never put real tokens in shell history or documentation.

You can check target entities by querying `group/default/team-billing`, `system/default/billing`, or the corresponding resource. When a relation has a `targetRef` whose target entity cannot be found, inspect the registration and sync process for that entity.

## 10. Catalog Data Design Principles

1. **Keep the descriptor as a declarative contract:** put only governed data with clear update workflows into the source.
2. **Use `spec` fields with proper semantics:** `owner` for responsibility, `lifecycle` for lifecycle stage, `dependsOn` for dependencies; do not overload one field with multiple meanings.
3. **Let the Catalog generate relations:** declare references at the source and let processors/stitching build the graph.
4. **Do not manually set managed metadata:** UID, ETag, managed-by, and orphan markers are managed by the Catalog.
5. **Separate processing status from runtime health:** a Catalog processing failure does not prove the app is down; successful processing does not prove the app is healthy.
6. **Use plugins for fast-changing data:** pipelines, deployments, and metrics should be queried from authoritative operational systems.
7. **Track data freshness:** know the last sync and fetch timestamps so users understand the currency of displayed values.
8. **Never use owner for implicit permissions:** authorization must be enforced on the backend and target systems.

## 11. Practice Exercise

**Context:** the Billing team has `invoice-api`, API `invoice-api`, API `customer-api`, Group `team-billing`, System `billing`, and Resource `invoice-db`. You need to model their relations and explain what Backstage generates automatically.

**Requirements:**

1. Write a descriptor for Component `invoice-api` with `owner`, `system`, `providesApis`, `consumesApis`, `dependsOn`, and `lifecycle`.
2. Write minimal descriptors for the referenced Group, System, API, and Resource entities so every `targetRef` has a matching entity.
3. List the relations you expect on the Component and the inverse relations on Group, System, API, and Resource.
4. Explain why `lifecycle: production` cannot be used as proof of a healthy deployment.
5. Describe how to investigate if the Catalog shows a processing error or the `backstage.io/orphan` annotation.

**Completion criteria:** learners can distinguish declared fields from processed relations; explain relation directions and `targetRef`; never write `relations`/orphan markers into descriptors; and know where to inspect processing errors versus where to retrieve runtime health.

## 12. Self-Check Questions

1. Why are `spec.owner` and the `ownedBy` relation connected yet not the same field?
2. When `invoice-api` declares `spec.dependsOn`, how does the Catalog process that data?
3. On which entity does `ownerOf` appear when a component has `ownedBy` pointing to a Group?
4. Can `spec.lifecycle: production` confirm that the current deployment succeeded? Why or why not?
5. When is the `backstage.io/orphan` annotation created, and how should it be handled?
6. Why can an entity still appear on a page even when the latest processing run failed?
7. If you want to add an internal relation type, which layer needs to be extended?

**Hints:** `spec` is source data; processors emit relations; inverse relations appear on the target entity; lifecycle is a lifecycle classification; orphan is added by stitching when an entity loses management links; the Catalog can keep the last successful final entity when new processing fails; custom relations require a supported processor/model extension mechanism.

## References

- [Backstage – Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/) — declared fields, relations, and read-only entity sections.
- [Backstage – Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/) — semantics and directions of standard relations.
- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/) — ingestion, processing, errors, stitching, and orphaning.
- [Backstage – Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/) — Catalog-managed annotations and integration annotations.
- [Backstage – Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/) — reading final entities from the Catalog API.

Examples in this lesson illustrate the standard Catalog model. Behavior of processors, providers, orphan cleanup, APIs, and custom plugins should be verified against your organization's deployed Backstage version and configuration.
