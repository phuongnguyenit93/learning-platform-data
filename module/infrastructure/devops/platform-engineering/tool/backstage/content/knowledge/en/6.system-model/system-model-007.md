# Declaring Dependencies with `dependsOn` and Supporting Relation Fields

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** System Model  
> **Objective:** Build a developer portal with Backstage, combining the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience. This lesson focuses on modeling relations between entities so users understand what a component needs, which APIs it provides, which system it belongs to, and which team to contact.

## 1. Why Declare Relations in the Software Catalog?

A useful Software Catalog needs to describe more than just the name and description of each service. When a team operates a portal, they need to answer questions such as:

- Which databases and services does `payments-api` depend on?
- Which Components are consuming the identity API?
- Which APIs are provided by a component?
- Which System does a component belong to, and which Group is accountable?
- If a Resource experiences an incident, which components might be affected?
- Which members and child groups belong to a group?

Backstage represents these connections using **entity relations**. Relations are formed from fields in an entity's spec, and the Catalog populates them into the data model so UIs and plugins can read, display, or query them.

`spec.dependsOn` is the field commonly used to describe dependencies between Components and Resources. However, a solid model also requires other relation fields such as `providesApis`, `consumesApis`, `system`, `subcomponentOf`, `owner`, and organizational relations.

For example, a payment service may:

- depend on an identity service and a database;
- consume the identity API;
- provide the payment API to other components;
- belong to the commerce System;
- be owned by the Payments Group.

If you record only the service name and omit these relations, the Catalog can still list the entity, but it struggles to show structure and impact across parts of the system.

## 2. Entity References and Directed Relations

A relation in the Catalog has three key parts:

| Element | Meaning |
| --- | --- |
| Source entity | The entity declaring or holding the relation |
| Relation type | The relationship type, e.g., `dependsOn`, `ownedBy`, `consumesApi` |
| Target reference | The entity at the other end of the relation |

Relations are **directed**. If component A depends on resource B, the relation goes from A to B with type `dependsOn`. In the reverse direction, B has a `dependencyOf` relation pointing back to A.

~~~mermaid
flowchart LR
  A["Component<br/>payments-api"] -->|"dependsOn"| B["Resource<br/>payments-db"]
  B -->|"dependencyOf"| A
  A -->|"consumesApi"| C["API<br/>identity-api"]
  C -->|"apiConsumedBy"| A
  D["Component<br/>identity-service"] -->|"providesApi"| C
  C -->|"apiProvidedBy"| D
~~~

In the diagram:

- `payments-api` needs `payments-db` to operate.
- `payments-api` consumes the identity API.
- `identity-service` provides the identity API.

Inverse relations let users traverse in both directions. When viewing a database, they can find which components depend on that database; when viewing a component, they can see which assets the component requires.

### 2.1. How Is an Entity Reference Structured?

A full entity reference typically has the form:

~~~text
kind:namespace/name
~~~

Examples:

~~~text
component:default/payments-api
resource:default/payments-db
api:default/identity-api
group:default/payments
system:default/commerce
~~~

Meaning of each part:

- `kind` identifies the entity kind: `Component`, `Resource`, `API`, `Group`, `System`...
- `namespace` partitions entity names; many smaller Catalogs only use the `default` namespace.
- `name` is the technical name in `metadata.name`, not `metadata.title`.

Some fields permit shorthand references and apply a default kind or namespace. When learning to model and when avoiding ambiguity between entity kinds sharing a name, use full references. Specifically, do not guess the target kind solely from a name like `payments-db`; inspect the target entity and the schema of the field being used.

The name in a reference must match the actual entity in the Catalog. If the namespace or kind is wrong, the relation may point to a different identifier than the author intended.

## 3. Declaring Dependencies with `spec.dependsOn`

`spec.dependsOn` is a list of entity references describing the Components or Resources that the current entity needs in order to operate. This is a general relation that can describe examples such as:

- A website needing a component library during build.
- A backend service using a database.
- A component needing an internal service to perform business logic.
- A resource depending on another foundational resource.

Example of `payments-api` depending on an identity component and a database resource:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payment processing API
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
  dependsOn:
    - component:default/identity-service
    - resource:default/payments-db
~~~

Both items in `dependsOn` play the same syntactic role: each item is an entity reference. The entity kind is stated explicitly so both the Catalog and readers understand the target accurately.

With the descriptor above, relations are generated in this direction:

~~~text
component:default/payments-api
  --dependsOn--> component:default/identity-service

component:default/payments-api
  --dependsOn--> resource:default/payments-db
~~~

On the target side, the corresponding inverse relations are:

~~~text
component:default/identity-service
  --dependencyOf--> component:default/payments-api

resource:default/payments-db
  --dependencyOf--> component:default/payments-api
~~~

Inverse relations are generated by the Catalog in its relational model. Authors do not need to manually add a `relations` field to the descriptor to produce them.

### 3.1. Distinguishing `dependsOn` and `dependencyOf`

These two names represent two perspectives of the same dependency meaning:

| Field in Descriptor | How to Read from Current Entity | Generated Relations |
| --- | --- | --- |
| `spec.dependsOn: [B]` | A needs B | A `dependsOn` B; B `dependencyOf` A |
| `spec.dependencyOf: [A]` | Current entity is a dependency of A | B `dependencyOf` A; A `dependsOn` B |

For example, if you want to declare from the database side that `payments-api` uses it, you can describe:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
spec:
  type: database
  owner: group:default/payments
  dependencyOf:
    - component:default/payments-api
~~~

Both representations can describe the relation. Within a system, choose a consistent declaration side based on the authoritative source of truth and avoid having multiple repositories manage the same relation from opposite directions. Declaring both sides for the same edge typically increases synchronization effort and easily creates hard-to-maintain data.

### 3.2. Choosing the Right Dependency Type

`dependsOn` expresses a general dependency need and does not automatically describe every technical detail of the dependency. For example, this relation alone does not tell you:

- which specific API or endpoint is called;
- whether the dependency is required at runtime or only at build time;
- minimum/maximum library versions;
- timeouts, retries, SLAs, or criticality;
- the dependency's health status;
- whether the dependency can be replaced by another system.

If these details are needed, use API entity definitions, additional metadata following organizational conventions, specialized service dependency systems, or integration plugins. Do not cram every operational attribute into a `dependsOn` list.

`dependsOn` also does not automatically scan source code to infer relations. System owners must declare or sync relations from an authoritative data source.

## 4. Commonly Used Supporting Relation Fields

Fields in `spec` are chosen based on the semantics of the relation. Do not use `dependsOn` for every link simply because it is familiar.

### 4.1. API Relations: `providesApis` and `consumesApis`

Use these when modeling API entities explicitly:

- `providesApis`: Which APIs does the Component or System provide?
- `consumesApis`: Which APIs does the Component or System consume?

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: identity-service
spec:
  type: service
  lifecycle: production
  owner: group:default/identity
  providesApis:
    - api:default/identity-api
~~~

Another Component consuming that API:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  consumesApis:
    - api:default/identity-api
~~~

The API is also described as a separate entity:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: identity-api
  description: Internal identity authentication API
spec:
  type: openapi
  lifecycle: production
  owner: group:default/identity
  system: system:default/identity
  definition: |
    openapi: 3.0.0
    info:
      title: Identity API
      version: 1.0.0
    paths: {}
~~~

Typically generated relations:

| Source Field | Relation from Source | Inverse Relation |
| --- | --- | --- |
| `providesApis` | `providesApi` | `apiProvidedBy` |
| `consumesApis` | `consumesApi` | `apiConsumedBy` |

Using a separate API entity enables the Catalog to represent API contracts, formats such as OpenAPI/AsyncAPI/GraphQL, owners, and components providing or consuming that contract. `consumesApis` expresses API consumption more clearly than recording the API as a generic dependency.

### 4.2. Hierarchical Relations: `system` and `subcomponentOf`

`spec.system` specifies the System to which an entity belongs. Components, APIs, or Resources can use this field to attach to a System. A System can belong to a Domain via `spec.domain`.

`spec.subcomponentOf` expresses that a Component is part of a parent Component.

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-worker
spec:
  type: service
  lifecycle: production
  owner: group:default/commerce
  system: system:default/commerce
  subcomponentOf: component:default/checkout-platform
~~~

These fields generate belonging relations such as `partOf` and the inverse `hasPart`. They help model organizational and product structures.

Do not confuse:

- `system`: component belongs to a System at the product/system level.
- `subcomponentOf`: component is part of another Component.
- `dependsOn`: component needs another component or resource to operate.

A component can simultaneously belong to a System, be a subcomponent of a Component, and depend on multiple Resources. The three relations answer three different questions.

### 4.3. Ownership Relations: `owner`

`spec.owner` references the User or Group holding ultimate responsibility for the entity. For example:

~~~yaml
spec:
  owner: group:default/payments
~~~

The Catalog typically generates relations:

- `ownedBy`: current entity is under the responsibility of the User/Group.
- `ownerOf`: User/Group is the owner of the entity.

Owner helps users know which team to contact when incidents happen or changes are needed. **Owner does not automatically grant runtime permissions.** Plugins or backends must still check authorization according to the organization's own policies.

### 4.4. Organizational Relations: `memberOf`, `parent`, and `children`

User and Group entities can describe membership and group hierarchy relations:

- `spec.memberOf`: which Groups a User or Group belongs to.
- `spec.parent` and `spec.children`: describe parent/child structure of Groups where supported by the schema.

Corresponding relations typically include:

| Field | Relation from Current Entity | Inverse Relation |
| --- | --- | --- |
| `memberOf` | `memberOf` | `hasMember` |
| `parent` / `children` | `childOf` / `parentOf` | `parentOf` / `childOf` |

Example of a User belonging to Group Payments:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: linh.nguyen
spec:
  profile:
    displayName: Linh Nguyen
  memberOf:
    - group:default/payments
~~~

Organizational relations are typically populated from an identity provider or configured catalog location. When synchronizing users and groups from LDAP/SCIM/SSO, clearly understand which source is authoritative to avoid creating duplicate group records or conflicting membership relations.

## 5. Summary Table of Fields and Relations

The table below summarizes common relations in the default Catalog model. Supported fields depend on the kind, `apiVersion`, schema, and processors handling the entity.

| Field in `spec` | Typically Declared On | Target | Relation from Source | Inverse Relation |
| --- | --- | --- | --- | --- |
| `dependsOn` | Component, Resource | Component, Resource | `dependsOn` | `dependencyOf` |
| `dependencyOf` | Component, Resource | Component, Resource | `dependencyOf` | `dependsOn` |
| `providesApis` | Component, System | API | `providesApi` | `apiProvidedBy` |
| `consumesApis` | Component, System | API | `consumesApi` | `apiConsumedBy` |
| `system` | Component, API, Resource | System | `partOf` | `hasPart` |
| `subcomponentOf` | Component | Component | `partOf` | `hasPart` |
| `domain` | System | Domain | `partOf` | `hasPart` |
| `owner` | Multiple kinds | Group, User | `ownedBy` | `ownerOf` |
| `memberOf` | User, Group | Group | `memberOf` | `hasMember` |
| `parent` / `children` | Group | Group | `childOf` / `parentOf` | `parentOf` / `childOf` |

Note: This table is a conceptual map for choosing the right relation. Check the descriptor format and schema for each kind before adding fields. Not every field is allowed on every entity type.

## 6. Modeling a Complete Payment System

Suppose the portal needs to describe part of a commerce system:

- `payments-api`: component processing payment transactions.
- `payments-db`: resource storing transaction data.
- `identity-service`: authentication component.
- `identity-api`: API provided by `identity-service`.
- `commerce`: System grouping commerce-related components.

### 6.1. Payment Component

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Processes payment transactions and statuses
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
  dependsOn:
    - component:default/identity-service
    - resource:default/payments-db
  consumesApis:
    - api:default/identity-api
  providesApis:
    - api:default/payments-api
~~~

### 6.2. Database Resource

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
  description: PostgreSQL database storing payment transactions
spec:
  type: database
  owner: group:default/payments
  system: system:default/commerce
~~~

### 6.3. Identity Component

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: identity-service
  description: Authentication and identity management service
spec:
  type: service
  lifecycle: production
  owner: group:default/identity
  system: system:default/commerce
  providesApis:
    - api:default/identity-api
~~~

### 6.4. Identity API

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: identity-api
  description: Internal authentication API contract
spec:
  type: openapi
  lifecycle: production
  owner: group:default/identity
  system: system:default/commerce
  definition: |
    openapi: 3.0.0
    info:
      title: Identity API
      version: 1.0.0
    paths: {}
~~~

The descriptors are independent entities. They can reside in the same repository or across locations ingested by the Catalog, provided references and data source access permissions are properly configured.

### 6.5. Expected Resulting Graph

~~~mermaid
flowchart TB
  Payments["Component<br/>payments-api"]
  Identity["Component<br/>identity-service"]
  DB[("Resource<br/>payments-db")]
  IdentityAPI["API<br/>identity-api"]
  PaymentAPI["API<br/>payments-api"]
  System["System<br/>commerce"]

  Payments -->|"dependsOn"| Identity
  Payments -->|"dependsOn"| DB
  Payments -->|"consumesApi"| IdentityAPI
  Identity -->|"providesApi"| IdentityAPI
  Payments -->|"providesApi"| PaymentAPI

  Payments -->|"partOf"| System
  Identity -->|"partOf"| System
  DB -->|"partOf"| System
  IdentityAPI -->|"partOf"| System
~~~

The diagram depicts edges in the relation directions generated from descriptors. When viewed from the entity at the other end, the Catalog can supply the corresponding inverse relation. The graph does not itself assert that an API is healthy, a database is available, or requests are flowing through a component; it only describes declared and processed relations.

## 7. How Do the `relations` Field and Root `relations` Field Differ?

A common point of confusion is `spec.dependsOn` versus the root `relations` field.

In YAML descriptors, Catalog maintainers declare input fields such as:

~~~yaml
spec:
  dependsOn:
    - resource:default/payments-db
~~~

The Catalog processes the entity and generates relations. An entity read from the Catalog API may look like:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  dependsOn:
    - resource:default/payments-db
relations:
  - type: dependsOn
    targetRef: resource:default/payments-db
~~~

`relations` at the root is relational data generated and returned by the Catalog. It is a read-only field in standard descriptors; do not manually write `relations` into `catalog-info.yaml` in place of `spec.dependsOn`. Processors can derive relations from multiple sources, such as entity metadata, `CODEOWNERS` files, or custom processors. When writing plugins that consume the Catalog model, use the relations provided by the Catalog as the relation data source rather than assuming a single field in YAML is the only source.

An entity may hold a relation even if that relation did not come directly from the field the author is inspecting. Therefore, plugins should handle absent `relations`, ungenerated relations, or unsynchronized targets.

## 8. Reading Relations in Plugins and the Portal UI

When a plugin needs to display dependencies, it can fetch the entity from the Catalog API and filter for the relevant relations.

Illustrative TypeScript example showing how to extract direct dependencies from an entity:

~~~typescript
type EntityRelation = {
  type: string;
  targetRef: string;
};

type CatalogEntitySummary = {
  kind: string;
  metadata: {
    name: string;
    namespace?: string;
  };
  relations?: EntityRelation[];
};

function getDependencies(entity: CatalogEntitySummary): string[] {
  return (entity.relations ?? [])
    .filter(relation => relation.type === 'dependsOn')
    .map(relation => relation.targetRef);
}
~~~

This snippet only illustrates how to read received data; in real plugins, use the Catalog entity types from the Backstage packages matching your version. Do not build custom types when official types exist.

An entity page can present:

- List of direct dependencies.
- List of components depending on the current entity (`dependencyOf`).
- Provided and consumed APIs.
- System, Domain, and owner.
- Links to target entities for navigation.

Useful display formats:

| Display Format | When Useful |
| --- | --- |
| Relation list | Quickly viewing what a component needs or provides |
| Dependency graph | Understanding connections across multiple services/resources |
| Target entity page | Investigating a specific dependency |
| Filter by relation type | Focusing on APIs, ownership, or dependencies |
| Reverse lookup | Finding components affected when a resource has an incident |

You can use the Catalog Graph plugin or build custom graph UIs as needed. When displaying multi-hop dependencies, limit node counts, handle cycles, and distinguish direct from transitive dependencies. Do not infer transitive dependencies merely by looking at a single edge.

## 9. Extending Relations for Custom Entity Kinds

The default model provides common kinds and relations. Organizations may want to declare custom kinds such as `Technology`, `Platform`, or `DataProduct`. Doing so requires extending the Catalog model so the schema knows which fields generate relations and which relations are allowed to connect two kinds.

Conceptual example: a Component depending on a `Technology`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: customer-portal
spec:
  type: website
  owner: group:default/customer-experience
  dependsOn:
    - technology:default/react
~~~

Do not assume `technology` is automatically accepted in `dependsOn` under the default model. Field schemas may restrict `allowedKinds`, and the Catalog must recognize the `Technology` kind.

In versions supporting Catalog model layers, you can declare kinds, schemas, relation fields, and relation pairs in a model layer. For instance, the model layer API is currently marked alpha in Backstage documentation; check your version before using it:

~~~typescript
model.addRelationPair({
  fromKind: ['Component', 'Resource'],
  toKind: 'Technology',
  description: 'A component or resource depends on a technology.',
  forward: { type: 'dependsOn', title: 'depends on' },
  reverse: { type: 'dependencyOf', title: 'dependency of' },
});
~~~

The snippet above only illustrates the relation pair part. The field's schema must also allow the corresponding target kind. A relation pair defines the forward/reverse relation pair; it does not replace the field's `allowedKinds` rule.

If the project uses processor-based Catalog extensions instead of model layers, implement and register processors according to that version's guide. Do not mix alpha model layer APIs with legacy processor examples without verifying compatibility.

## 10. Verifying and Troubleshooting Relation Issues

When a dependency does not appear in the UI, check in order:

1. **Descriptor:** Is the field under `spec` and spelled correctly?
2. **Kind:** Does the source entity kind support this field?
3. **Reference:** Are `kind`, `namespace`, and `name` accurate?
4. **Target:** Has the target entity been registered/ingested into the Catalog?
5. **Schema:** Is the target kind in the field's `allowedKinds`?
6. **Processor/model:** Does the Catalog have a processor or model layer generating that relation?
7. **Readback:** Does the entity returned by the Catalog API contain the expected relation?
8. **UI/plugin:** Is the UI filtering for the right relation type and direction?

Common issues:

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Dependency not visible | Field placed in wrong location or entity not re-ingested yet | Check `spec.dependsOn`, location, and refresh status |
| Relation points to wrong entity | Shorthand reference resolved to unexpected default kind/namespace | Use full reference `kind:namespace/name` |
| Target cannot be opened | Target entity does not exist or has not been ingested | Check target name, namespace, and Catalog source |
| API not shown in dependencies | Used `dependsOn` for an API instead of `consumesApis` | Declare `consumesApis` and an appropriate `API` entity |
| Only one direction visible | Model/custom kind lacks relation pair or UI filters only one relation type | Check relation pair, model layer, and returned relations |
| Wrong owner displayed | `spec.owner` does not point to the right User/Group | Check entity reference and identity sync source |
| Component attached to wrong System | `spec.system` has wrong namespace/name or System not synced yet | Check System entity and `partOf` relation |
| Graph too cluttered | Overly broad relations declared or UI loads all edges | Limit depth, relation types, and displayed node count |

Do not delete meaningful relations merely to make a graph look cleaner. Keep meaningful relations and use filters or presentation controls so users can focus on the information they need.

## 11. Hands-On Exercise: Modeling Payments Dependencies

### Requirements

Create a set of descriptors for `payments-api`, `payments-db`, `identity-service`, and `identity-api`. The goal is to express dependencies, API consumption/provision, ownership, and System membership.

### Steps

1. Create entity `payments-api` with owner `group:default/payments` and system `system:default/commerce`.
2. Declare `dependsOn` pointing to `identity-service` and `payments-db`.
3. Declare `consumesApis` pointing to `identity-api`.
4. Declare `providesApis` pointing to `payments-api` (API entity).
5. Create entity `payments-db` with kind `Resource`, type `database`, and an appropriate owner.
6. Create entity `identity-service` with `providesApis` pointing to `identity-api`.
7. Create entity `identity-api` with kind `API`, appropriate type, and a sample definition.
8. Register the descriptors into the Catalog via a configured location.
9. Read entities via the Catalog API or UI and verify forward/inverse relations.
10. Open the database entity page and verify which component has `dependencyOf` pointing to the database.

### Self-Check Questions

- Which field declares that `payments-api` depends on `payments-db`?
- Why should `identity-api` be referenced via `consumesApis`?
- When `payments-api` has `dependsOn` pointing to `payments-db`, what is the inverse relation name on the database?
- Why should you not manually add the root `relations` field to YAML descriptors?
- Does `spec.owner` automatically grant production deployment permissions to Group Payments?
- If `Technology` is a custom kind, what needs to be verified before using it as a dependency target?

### Completion Criteria

| Criterion | Evidence |
| --- | --- |
| Valid entity references | Kind, namespace, and name point to intended entities |
| Correct dependency direction | `payments-api` has `dependsOn` relations to database and identity service |
| Clear API relations | `identity-service` provides and `payments-api` consumes `identity-api` |
| Inverse relations exist | Database has `dependencyOf` pointing to `payments-api` |
| Sensible System and owner | Entities display correct System and owning Group |
| Plugin can read data | Component displays expected relations from Catalog response |

## 12. Misconceptions to Avoid

- **Confusing `dependsOn` with `consumesApis`:** use `consumesApis` when the relation is consuming an API entity.
- **Confusing `system` with `dependsOn`:** belonging to a System does not mean the entity depends on that System operationally.
- **Confusing `owner` with authorization:** owner represents accountability, not permission grant policy.
- **Manually writing `relations` in descriptors:** relations are data generated by the Catalog; descriptors declare fields in `spec`.
- **Treating relations as runtime status:** Catalog relations do not confirm a database is online or an API is healthy.
- **Uncontrolled shorthand references:** full references prevent kind and namespace mix-ups.
- **Assuming every custom kind automatically gets inverse relations:** schemas and models/processors must declare appropriate relation pairs.
- **Declaring dependencies without an owner:** relations may be technically accurate yet lack an accountable team to update them when the system changes.

## 13. Pre-Share Checklist for Catalog Relations

- [ ] Clearly identify source entity and target entity for each relation.
- [ ] Choose the field matching semantics: dependency, API, ownership, membership, or hierarchy.
- [ ] Use exact `kind:namespace/name` references, especially across namespaces.
- [ ] Verify the target kind is permitted by the field's schema.
- [ ] Verify the target entity is ingested and has a stable identifier.
- [ ] Do not write the root `relations` field into standard YAML descriptors.
- [ ] Verify both forward and inverse relations in Catalog responses.
- [ ] Synchronize ownership and membership with an authoritative identity source.
- [ ] Do not use owner relations in place of authorization.
- [ ] Distinguish declared dependencies from health, SLAs, and runtime telemetry.
- [ ] If adding custom kinds, declare schemas, allowed kinds, and relation pairs/processors per Backstage version.
- [ ] Review descriptor changes via Git to preserve history and accountability.

## References

- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/): entity structure, fields per kind, and generated relations.
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/): meaning and direction of common relations.
- [Backstage — Catalog Model Layers](https://backstage.io/docs/features/software-catalog/catalog-model-layers/): extending kinds, schemas, and relation pairs; marked alpha in current documentation.
- [Backstage — Entity References](https://backstage.io/docs/features/software-catalog/references/): how to reference entities in the Catalog.
- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/): documentation on the Software Catalog and entity discovery methods.

> **Version note:** Field schemas, relation pairs, and Catalog extension mechanisms may vary across Backstage versions. Examples here use descriptor format `backstage.io/v1alpha1` and common relation models; verify against the documentation of the version pinned in your repository before applying.
