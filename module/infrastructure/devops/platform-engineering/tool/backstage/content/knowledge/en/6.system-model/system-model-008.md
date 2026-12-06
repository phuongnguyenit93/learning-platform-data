# Reading the Catalog Graph and Verifying Bidirectional Relations

## 1. Lesson Objectives

Backstage's Software Catalog does more than list services. Each entity also links to other entities: which System a Component belongs to, which Group owns it, which APIs it provides, which APIs it consumes, and which Resources it depends on. Once links are fully processed, developers can view the **catalog graph** — a graph describing the structure and relationships of software across the organization.

In the **DEVOPS_BACKSTAGE** module, this graph serves as the shared context layer for the developer portal. Users can start from a service and navigate to the responsible team, business system, APIs, and related resources; from a Group, they can traverse backward to find services owned by that team. Software Templates can generate metadata and relations right at repository creation, while TechDocs and DevOps plugins attach their experiences to the same entities.

This lesson focuses on **reading relation directions and verifying reciprocal relation pairs**. After this lesson, you will be able to:

- Distinguish nodes (entities) and edges (relations) in the Catalog graph.
- Read the structure of `relations` consisting of `type` and `targetRef`.
- Understand relation pairs such as `ownedBy`/`ownerOf`, `partOf`/`hasPart`, `dependsOn`/`dependencyOf`.
- Build a small graph from metadata of Component, System, Domain, API, Resource, and Group entities.
- Verify relations on both source and target entities via the UI or Catalog API.
- Isolate issues when an entity has metadata yet relations do not appear or are only visible in one direction.

## 2. What Is the Catalog Graph?

### 2.1. Nodes and Edges

The Catalog graph has two components:

- **Node:** an entity recognized by the Catalog, e.g., `component:default/payments-api`, `system:default/checkout`, `group:default/payments`.
- **Edge:** a relation describing a directed connection between two entities, e.g., Component `payments-api` has an `ownedBy` relation pointing to Group `payments`.

An edge can be represented as a triple:

```text
(source entity) -- relation type --> (target entity)
```

Example:

```text
component:default/payments-api
    -- ownedBy -->
group:default/payments
```

This means Component `payments-api` is owned by Group `payments` according to Catalog metadata. When reading the graph, identify all three elements: **source entity**, **relation type**, and **target entity**. Seeing two entity names alone is not enough to conclude how they relate.

### 2.2. The Graph Is Generated from Metadata

The Catalog graph is built from entity descriptors, references in `spec`, and Catalog processing results. For example, when a Component declares:

```yaml
spec:
  owner: group:default/payments
  system: system:default/checkout
```

The Catalog can generate relations from the Component to the Group and System. Once target entities are ingested and references resolve successfully, the Catalog processes relations so related entities can also express the inverse direction.

The graph is a **metadata relation model** provided by the Catalog. Do not mistake it for a separate graph database that must be deployed. Backstage stores entities through the Catalog backend and database service; relations are constructed, stored alongside entity data, and served via the Catalog API for frontend/plugins to render.

### 2.3. Entity References Identify Nodes

Entities are typically identified by:

```text
<kind>:<namespace>/<name>
```

Examples:

| Entity reference | Node |
| --- | --- |
| `component:default/payments-api` | Component implementing the payment API |
| `group:default/payments` | Responsible team |
| `system:default/checkout` | Checkout system |
| `domain:default/commerce` | Commerce business domain |
| `api:default/payments-api` | API contract |
| `resource:default/payments-db` | Database Resource |

`kind`, `namespace`, and `name` together identify an entity. Using the wrong namespace or referencing a non-existent name prevents the Catalog from creating the expected link. In this lesson's examples, entities omit namespace and therefore use the default namespace `default`.

## 3. Bidirectional Relations: Understanding Direction Correctly

### 3.1. Bidirectional Does Not Mean Two Independent Declarations

A relation has a direction. For example, a Component has an `ownedBy` relation pointing to a Group:

```text
Component -- ownedBy --> Group
```

From the Group's perspective, the reciprocal relation is `ownerOf`:

```text
Group -- ownerOf --> Component
```

These are two views of the exact same relationship. Normally, authors only declare metadata on the source entity per the kind's schema; Catalog processing/stitching generates and exposes the reciprocal relation. **Do not manually declare both directions as two separate dependencies** when the schema already defines a standard relation.

When verifying, open both entities and confirm the relation on both sides. If a Component shows `ownedBy` Group, but the Group cannot trace `ownerOf` Component, check processing status, target entity ingestion, and relation errors instead of adding an arbitrary reverse declaration.

### 3.2. Common Relation Pairs

| Relation from Source Entity | Reciprocal Relation on Target Entity | Meaning |
| --- | --- | --- |
| `ownedBy` | `ownerOf` | Component/API/Resource is owned by a User or Group |
| `partOf` | `hasPart` | Entity is part of a System or Domain |
| `dependsOn` | `dependencyOf` | Source entity depends on target entity |
| `providesApi` | `apiProvidedBy` | Component provides an API |
| `consumesApi` | `apiConsumedBy` | Component consumes an API |
| `memberOf` | `hasMember` | User or Group is a member of a Group |
| `childOf` | `parentOf` | Child Group belongs to parent Group |

Relation names express **perspective and direction**, not two different actions. For example, if Component A `dependsOn` Resource B, then B can be viewed from the reverse side as `dependencyOf` A. This does not mean Resource B declared a new dependency itself.

Some relations also depend on specific kinds and schemas. Inspect entity descriptors, relations returned by the Catalog, and System Model documentation when adding new entity kinds or custom processors.

### 3.3. Reading the Direction of Key Relations

- `ownedBy`: starts from software, goes to the responsible group/person.
- `ownerOf`: starts from the group/person, goes to the software they own.
- `partOf`: goes from a component up to its containing System/Domain.
- `hasPart`: goes from a System/Domain down to inner components.
- `dependsOn`: goes from the dependent component to the API/Resource/Component it needs.
- `dependencyOf`: goes from the dependency back to the entities using it.
- `providesApi`: goes from the providing Component to the API.
- `apiProvidedBy`: goes from the API back to the providing Component.
- `consumesApi`: goes from the consuming Component to the API.
- `apiConsumedBy`: goes from the API to the Components consuming it.

Always read using the pattern “A has relation X to B”. This phrasing eliminates ambiguity when the UI draws arrows in one direction or when you inspect relations from a target entity's page.

## 4. Example Model: Checkout System

Suppose an enterprise has Domain `commerce`, System `checkout`, Component `payments-api`, API `payments-api`, Component `checkout-web`, Resource `payments-db`, and Group `payments`.

```mermaid
flowchart TB
    D["Domain: commerce"]
    S["System: checkout"]
    C["Component: payments-api"]
    W["Component: checkout-web"]
    A["API: payments-api"]
    R["Resource: payments-db"]
    G["Group: payments"]

    S -->|"partOf"| D
    C -->|"partOf"| S
    W -->|"partOf"| S
    C -->|"ownedBy"| G
    C -->|"providesApi"| A
    W -->|"consumesApi"| A
    C -->|"dependsOn"| R
```

In this graph:

- `payments-api` is part of `checkout`.
- `checkout-web` is also part of `checkout`.
- `payments-api` is owned by Group `payments`.
- `payments-api` provides API `payments-api`.
- `checkout-web` consumes that API.
- `payments-api` depends on Resource `payments-db`.
- System `checkout` is part of Domain `commerce`.

Viewed from the reverse direction, Group `payments` can trace to Component `payments-api` via `ownerOf`; API `payments-api` can trace to its providing Component via `apiProvidedBy` and its consuming Component via `apiConsumedBy`; Resource `payments-db` can trace to entities depending on it via `dependencyOf`.

This is a metadata graph. It describes relations declared and processed in the Catalog; it does not prove that the service is running, the API is healthy, or the database has active connections. To know runtime status, integrate corresponding monitoring/plugins.

## 5. Declaring Metadata so the Catalog Generates Relations

### 5.1. Group and Membership Relations

Example Group `payments` with member User `linh`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  description: Team developing and operating payments
spec:
  type: team
  profile:
    displayName: Payments Team
  parent: group:default/engineering
  children: []
  members:
    - user:default/linh
```

User `linh` must be ingested into the Catalog for membership relations to resolve. `parent` specifies the parent Group; `members` lists member Users or Groups. Reciprocal relations can be observed from related entities as `memberOf`, `hasMember`, `childOf`, or `parentOf`, depending on which direction is inspected.

### 5.2. System and Domain

```yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
  description: Commerce business domain
spec:
  owner: group:default/engineering
---
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: checkout
  description: Payment processing system
spec:
  domain: domain:default/commerce
  owner: group:default/payments
```

In this example, System `checkout` belongs to Domain `commerce` and is owned by Group `payments`. When the Catalog processes references, the System gets a `partOf` relation to the Domain; the Domain gets a reciprocal `hasPart` relation to the System.

### 5.3. Component Providing an API and Depending on a Resource

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Service processing payment transactions
  tags:
    - payments
    - backend
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/checkout
  providesApis:
    - api:default/payments-api
  dependsOn:
    - resource:default/payments-db
```

Fields in `spec` are the sources generating relations:

| Field | Relation on Component | Target Entity |
| --- | --- | --- |
| `owner` | `ownedBy` | `group:default/payments` |
| `system` | `partOf` | `system:default/checkout` |
| `providesApis` | `providesApi` | `api:default/payments-api` |
| `dependsOn` | `dependsOn` | `resource:default/payments-db` |

Target entities must exist or be brought into the Catalog so relations can be resolved. A descriptor that merely declares a reference does not automatically create missing Groups, Systems, APIs, or Resources.

### 5.4. Component Consuming an API

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-web
  description: User interface for the checkout flow
spec:
  type: website
  lifecycle: production
  owner: group:default/checkout
  system: system:default/checkout
  consumesApis:
    - api:default/payments-api
```

When the Catalog processes the entity, `checkout-web` gets a `consumesApi` relation to API `payments-api`. From the API entity, the inverse `apiConsumedBy` relation enables finding components consuming the API. This is useful when changing an API contract: development teams can discover affected consumers.

### 5.5. Target API and Resource

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
  description: API contract of the payment service
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  definition: |
    openapi: 3.0.3
    info:
      title: Payments API
      version: 1.0.0
    paths:
      /payments:
        post:
          responses:
            '200':
              description: Accepted
---
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
  description: PostgreSQL storing transactions
spec:
  type: database
  owner: group:default/payments
  system: system:default/checkout
```

This example combines multiple YAML documents in a single source. If descriptors reside in separate files, each file must be registered/ingested via an appropriate location or provider. Ingesting only the Component without ingesting the Group, System, API, and Resource will leave references unable to resolve completely.

## 6. Verifying Relations on an Entity

### 6.1. Starting from the Source Entity

In the Backstage frontend:

1. Open **Catalog**.
2. Search for an entity, e.g., `payments-api`.
3. Open the Component detail page.
4. Inspect the relations display area on the entity.
5. Verify that target owner, System, API, and Resource match declared metadata.
6. Open each target entity to verify the reciprocal relation direction.

Specific tab names, cards, or layouts may vary by frontend version and how the app configures entity pages. What matters is verifying the entity reference and relation type on both sides.

### 6.2. Verifying via the Catalog API

The Catalog backend provides an endpoint to fetch entities by identifier. Example with a local backend on port `7007`:

```bash
# Fetch Component payments-api
curl -s http://localhost:7007/api/catalog/entities/by-name/component/default/payments-api

# Fetch Group payments
curl -s http://localhost:7007/api/catalog/entities/by-name/group/default/payments
```

The entity response contains a `relations` field representing relations processed by the Catalog for that entity. You can filter the relevant part with `jq`:

```bash
curl -s http://localhost:7007/api/catalog/entities/by-name/component/default/payments-api |
  jq '{entity: .metadata.name, relations: .relations}'
```

For the Component, you expect to see relations such as `ownedBy`, `partOf`, `providesApi`, and `dependsOn`, with accurate target references. For Group `payments`, check `ownerOf` pointing back to Component `payments-api`. API entity `payments-api` should show `apiProvidedBy` to the providing Component and `apiConsumedBy` to the consuming Component if both source entities have been ingested and processed successfully.

### 6.3. Verifying with Filter Queries

You can search Components by owner to cross-check the list owned by a Group:

```http
GET /api/catalog/entities?filter=kind=component&filter=spec.owner=group:default/payments
```

This query checks `owner` metadata on matching Components. To verify bidirectional relations, you still need to read the Group entity and its `relations` field; filtering by `spec.owner` only proves entities contain matching owner metadata, and does not replace checking relations processed by the Catalog.

### 6.4. Bidirectional Verification Matrix

| Relation to Verify | Read Source Entity | Open Target Entity and Check |
| --- | --- | --- |
| Ownership | Component → `ownedBy` Group | Group → `ownerOf` Component |
| System membership | Component → `partOf` System | System → `hasPart` Component |
| Domain membership | System → `partOf` Domain | Domain → `hasPart` System |
| Dependency | Component → `dependsOn` Resource | Resource → `dependencyOf` Component |
| API provider | Component → `providesApi` API | API → `apiProvidedBy` Component |
| API consumer | Component → `consumesApi` API | API → `apiConsumedBy` Component |
| Group membership | User → `memberOf` Group | Group → `hasMember` User |
| Group hierarchy | Child Group → `childOf` Parent Group | Parent Group → `parentOf` Child Group |

If you check only the Component page, you only see relations originating from the Component. Navigate to target entities to confirm the inverse direction.

## 7. Reading `relations` Data in Responses

### 7.1. Relation Structure

A relation in an entity response has the general form:

```json
{
  "type": "ownedBy",
  "targetRef": "group:default/payments"
}
```

- `type` is the relation name in the direction from the entity being viewed.
- `targetRef` is the entity reference at the other end of the relation.

For example, Component `payments-api` might return the list:

```json
{
  "relations": [
    {
      "type": "ownedBy",
      "targetRef": "group:default/payments"
    },
    {
      "type": "partOf",
      "targetRef": "system:default/checkout"
    },
    {
      "type": "providesApi",
      "targetRef": "api:default/payments-api"
    },
    {
      "type": "dependsOn",
      "targetRef": "resource:default/payments-db"
    }
  ]
}
```

This is an **illustrative response**, not data from a specific Backstage instance. Relation ordering, other relations, and entity contents depend on metadata, processors, providers, and portal configuration.

### 7.2. Checking Reciprocal Relations

To verify ownership, read the Component and Group:

- Component must have `ownedBy` targeting `group:default/payments`.
- Group must have `ownerOf` targeting `component:default/payments-api`.

To verify dependencies:

- Component must have `dependsOn` targeting the Resource.
- Resource must have `dependencyOf` pointing back to the Component.

To verify APIs:

- Provider Component has `providesApi` targeting the API.
- API has `apiProvidedBy` pointing back to the provider.
- Consumer Component has `consumesApi` targeting the API.
- API has `apiConsumedBy` pointing back to the consumer.

A relation missing on both sides usually indicates an issue in source declaration, ingestion, or reference processing. If one side has the relation while the other does not, inspect the full entity response, processing state, and data updates; do not rush to add manual reverse declarations.

## 8. Diagnostic Workflow When the Graph Is Incorrect

### 8.1. Source Entity Has No Relation

Check in order:

1. Does the descriptor file declare the right field? E.g., `spec.owner`, `spec.system`, `spec.dependsOn`.
2. Is the field valid in the schema for that kind? E.g., `providesApis` and `consumesApis` are Component fields.
3. Was the entity descriptor ingested by the Catalog?
4. Does the entity have any processing errors?
5. Does the reference have the right `kind`, `namespace`, and `name`?
6. Did a custom provider/processor filter out the entity or relation?

### 8.2. Target Entity Lacks the Inverse Relation

If a Component has `ownedBy` but the Group does not show `ownerOf`:

- Fetch the Group response via the Catalog API to verify the exact entity reference.
- Check whether the Group has been ingested and processed successfully.
- Check whether the relation on the Component points to the Group's exact namespace.
- Check whether recently updated data has been reprocessed by the Catalog.
- If using custom processors/providers, verify they do not drop or alter standard relations.

Similarly, if an API has `apiProvidedBy` but the Component does not show `providesApi`, inspect both the API entity and the Component source along with their processing statuses.

### 8.3. Relation Points to a Non-Existent Entity

A reference such as `group:default/payments` can only resolve if the Catalog holds the corresponding Group entity. Common errors:

- Target entity has not been registered yet.
- Wrong `kind`: using `user` when the target is `group`.
- Wrong namespace: `payments` resides in a namespace other than `default`.
- Misspelled name or inconsistent casing conventions.
- Source containing the target entity is not synced or was excluded from provider scope.

The fix is to correct the metadata or ingestion source, then wait for/trigger a refresh per configuration. Do not create dummy entities solely to make arrows appear on the graph.

### 8.4. Graph Appears One-Way Against User Expectations

First identify which entity you are viewing. Relations are returned from that entity's perspective; therefore, `ownedBy` on a Component and `ownerOf` on a Group are normal. If the UI draws arrows in one direction, cross-check `type` and `targetRef` from the API rather than inferring solely from node positions in a diagram.

Also distinguish metadata relations from runtime request flows. `dependsOn` states that an entity declares a dependency on another entity; it is not a trace of an HTTP request, nor does it prove the dependency is currently working.

## 9. Using the Graph to Answer Operational Questions

The Catalog graph supports architectural investigations and change planning:

| Question | Graph Traversal |
| --- | --- |
| Who owns this service? | Component → `ownedBy` → Group |
| Which services does this team manage? | Group → `ownerOf` → Component |
| Which system does this service belong to? | Component → `partOf` → System |
| Which components are in this system? | System → `hasPart` → Component |
| Which database does this service depend on? | Component → `dependsOn` → Resource |
| Which services does this database affect? | Resource → `dependencyOf` → Component |
| Which component provides this API? | API → `apiProvidedBy` → Component |
| Who are the consumers of this API? | API → `apiConsumedBy` → Component |
| Which groups does a member belong to? | User → `memberOf` → Group |

### 9.1. Impact Analysis When Changing an API

Suppose team `payments` is preparing to modify API `payments-api`. Before making changes, they need to know which components consume the API:

1. Locate entity `api:default/payments-api`.
2. Read `apiConsumedBy` relations.
3. Open each consumer Component to verify its owner and System.
4. Contact responsible teams using ownership metadata.
5. Cross-check with API documentation and test pipelines.

The graph provides the list of consumers declared in the Catalog. If a repository omitted `consumesApis`, or an entity has not been ingested yet, the graph may not reflect every real consumer. Therefore, combine metadata inspection with code search, API gateways, or telemetry when making high-impact changes.

### 9.2. Determining Resource Blast Radius

If Resource `payments-db` needs maintenance, start from the Resource and inspect `dependencyOf` relations. The list of dependent Components identifies which teams need coordination. The Catalog cannot know for sure whether a dependency is actively called at runtime; also verify application configuration, deployments, and observability before performing maintenance.

## 10. Hands-On Exercise: Building and Verifying the Checkout Graph

### Context

Build a graph consisting of:

- Domain `commerce`.
- System `checkout`.
- Group `payments`.
- Component `payments-api`.
- Component `checkout-web`.
- API `payments-api`.
- Resource `payments-db`.

### Steps

1. Declare and ingest Group `payments`; ensure the owner entity is present in the Catalog.
2. Declare Domain `commerce` and System `checkout`; link the System to the Domain.
3. Declare API `payments-api` and Resource `payments-db`.
4. Declare Component `payments-api` with `owner`, `system`, `providesApis`, and `dependsOn`.
5. Declare Component `checkout-web` with `owner`, `system`, and `consumesApis`.
6. Register the descriptors via Catalog locations or appropriate entity providers.
7. Open entity `payments-api`, verify `ownedBy`, `partOf`, `providesApi`, `dependsOn`.
8. Open Group `payments`, verify `ownerOf` points to `payments-api`.
9. Open System `checkout`, verify `hasPart` points to the declared Components.
10. Open API `payments-api`, verify `apiProvidedBy` and `apiConsumedBy`.
11. Open Resource `payments-db`, verify `dependencyOf` points to `payments-api`.
12. Record entity references and relation types; cross-verify both directions in a checklist.

### Completion Criteria

- All nodes have accurate entity references and exist in the Catalog.
- Relations on source entities have exact `type` and `targetRef`.
- Reciprocal relations appear on target entities per the standard model.
- Owner, system, API, dependency, and group membership relations are understood in the right direction.
- Learner can explain how relation metadata differs from runtime status.
- No manual inverse relation declarations are added to mask source or processing errors.

### Self-Check Questions

1. What fields make up a relation in a Catalog entity response?
2. Which relation on a Group corresponds to `ownedBy` on a Component?
3. Why are `partOf` and `hasPart` not two independent dependencies?
4. What question does `apiConsumedBy` help development teams answer?
5. If a source relation exists but its reciprocal relation is missing, what will you check?
6. Why can the Catalog graph not be treated as proof that a service is running?

## 11. Principles for Reading the Catalog Graph

- Start from the **entity reference**, not solely display names.
- Read relations using **source → type → target**.
- Verify relations on both source and target entities; understand inverse pairs in the right direction.
- Ensure target entities are ingested and references resolve properly.
- Use the Catalog API to inspect `relations` when the UI is not explicit enough.
- Use the graph to discover ownership, system structure, API consumers, and dependencies; use runtime tools to confirm live health.
- Keep metadata consistent in Git or authoritative sources so the graph accurately reflects software structure.

## References

- [Backstage — Software Catalog System Model](https://backstage.io/docs/features/software-catalog/system-model/): entity models, kinds, and relations.
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): how to declare entity descriptors and references.
- [Backstage — Catalog Concepts](https://backstage.io/docs/features/software-catalog/): concepts and using the Catalog.
- [Backstage — Catalog Architecture](https://backstage.io/docs/features/software-catalog/architecture/): ingestion, processing, stitching, and entity storage.
- [Backstage — Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/): querying entities and using the Catalog API.
