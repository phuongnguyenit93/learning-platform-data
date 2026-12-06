# Structure of catalog-info.yaml with apiVersion, kind, metadata, and spec

> **Chapter: Software Catalog.** In the **DEVOPS_BACKSTAGE** module, the Software Catalog is the central directory describing software components, APIs, resources, systems, and owning teams. The `catalog-info.yaml` file is a common way to declare entities in YAML. Understanding the four root fields `apiVersion`, `kind`, `metadata`, and `spec` helps you describe data consistently, link ownership accurately, and integrate the Catalog with DevOps tools.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Read and explain the role of the four root fields in an entity descriptor.
2. Write a valid `catalog-info.yaml` for a `Component`, including identifier, description, tags, annotations, and `spec` details.
3. Distinguish shared metadata from business attributes that depend on each `kind`.
4. Declare owner, system, APIs, and dependencies using entity references.
5. Identify YAML errors, schema errors, reference errors, and Catalog ingestion errors.
6. Design metadata for Software Catalog, TechDocs, CI/CD, observability, and the developer portal's self-service experience.

## 2. What Is catalog-info.yaml?

`catalog-info.yaml` is a YAML file containing one or more entity descriptions that the Backstage Software Catalog can read from a registered location. Typically, each file describes a single entity such as a Component, API, Resource, or Group.

An entity descriptor in Backstage format has four root fields:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

General structure:

```yaml
apiVersion: <entity-descriptor-api-version>
kind: <entity-kind>
metadata:
  name: <entity-name>
  # Other optional metadata
spec:
  # Kind-specific business attributes
```

The four fields answer four distinct questions:

| Field | Question | Meaning |
|---|---|---|
| `apiVersion` | Which format version does this descriptor follow? | Schema version of the entity descriptor |
| `kind` | What type of entity is this? | Component, API, Resource, Group, System, Domain... |
| `metadata` | How is the entity identified and described? | Name, namespace, description, tags, annotations, labels, links... |
| `spec` | What business attributes and relations does the entity have? | Owner, type, lifecycle, system, dependencies... depending on kind |

The Catalog processes the descriptor into an entity for storage, indexing, and relation generation. Fields such as `relations`, `status`, `uid`, or management source metadata may appear in the entity after processing; typically these are generated or managed by the Catalog rather than manually added by you in `catalog-info.yaml`.

## 3. apiVersion: Entity Format Version

`apiVersion` specifies the schema/format of the entity descriptor. For standard catalog entities, the commonly used value is:

```yaml
apiVersion: backstage.io/v1alpha1
```

This is the API version of the **entity descriptor**, not the backend REST API version, not the Backstage package version, and not the Kubernetes version.

Distinguish this from a Software Template: a Scaffolder template may use `apiVersion: scaffolder.backstage.io/v1beta3`. That is a separate format for Template descriptors, even though Templates are also managed by the Catalog as entities. Do not replace a Component's `apiVersion` with the Template version.

When writing YAML, use the exact value required by the schema of the corresponding kind. If changing `apiVersion`, ensure the running Backstage/plugin version supports that format.

## 4. kind: The Type of Entity Being Described

`kind` tells the Catalog which group the entity belongs to and therefore determines the corresponding `spec` structure.

Common kinds:

| Kind | Description | Example |
|---|---|---|
| `Component` | A software component that can be developed, operated, or deployed | Website, backend service, library |
| `API` | An interface that a system provides to consumers | REST API, GraphQL API, gRPC API |
| `Resource` | Infrastructure or resource used by software | Database, bucket, queue, cluster |
| `System` | A group of Components/APIs/Resources forming a system | Payment Platform |
| `Domain` | A broader business scope containing related Systems | Commerce, Identity |
| `Group` | A team or organizational unit with responsibility | Payments Team, Platform Team |
| `User` | A user identity in the Catalog | A development team member |
| `Location` | A reference to a source that may contain entity descriptors | Repository or catalog file URL |

Example `kind: Component`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

`kind` is part of the entity's identity. `component:default/payments-service` and `resource:default/payments-service` are two different entities even though they share the same namespace and name, because their kinds differ.

Choose the kind according to the nature of the object. An API provided by a service should usually have its own `API` entity so consumers can reference it; a shared database should be described as a `Resource` instead of cramming all database details into the Component's description.

## 5. metadata: Identity and Descriptive Information

`metadata` contains fields that identify the entity and metadata shared across multiple kinds. Among these, `metadata.name` is the key identifying field.

### 5.1 name and namespace

Example:

```yaml
metadata:
  name: payments-service
  namespace: default
```

- `name` is the entity name within the corresponding namespace and kind.
- `namespace` partitions entities into naming scopes. If omitted, the default namespace is usually `default`.
- A full entity reference typically takes the form `kind:namespace/name`.

Examples:

```text
component:default/payments-service
group:default/payments-team
api:default/payments-api
resource:default/payments-db
```

Use stable, readable, and consistent names. Lowercase letters, numbers, and hyphens make entity names easy to use in URLs, scripts, and integration configs. Avoid using display names with spaces as `metadata.name`; human-friendly names belong in `metadata.title`.

### 5.2 title and description

`title` is the display name for users; `description` summarizes the entity's function or purpose.

```yaml
metadata:
  name: payments-service
  title: Payments Service
  description: Backend handling the payment lifecycle for the online store
```

Write short, specific descriptions that help developers decide whether to open the entity. Do not stuff constantly changing details such as the latest release version or pipeline status into the description if that data already has a dedicated integration source.

### 5.3 tags and labels

`tags` is a list of strings convenient for categorization and search:

```yaml
metadata:
  tags:
    - payments
    - backend
    - java
```

`labels` is a key/value map for attaching structured metadata:

```yaml
metadata:
  labels:
    company.example.com/criticality: high
    company.example.com/runtime: kubernetes
```

Both help with searching/filtering and applying internal conventions. Standardize tag/label names across the organization; avoid creating multiple variants with the same meaning like `payment`, `payments`, and `pay` without good reason.

### 5.4 annotations

`annotations` is a string key/value map typically used to integrate Catalog entities with plugins or external systems:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
    github.com/project-slug: acme/payments-service
```

Examples:

- `backstage.io/techdocs-ref` specifies the TechDocs documentation source.
- `github.com/project-slug` allows the GitHub plugin to link the entity to a repository.
- Other annotations depend on plugins, providers, and organizational conventions.

Annotations are metadata, not a place to store secrets. Never put access tokens, passwords, private keys, or credentials in annotations or labels because they can be exposed through the Catalog API and UI.

Annotation names should follow namespace conventions to avoid collisions. Only use annotations understood by the corresponding plugins; adding an arbitrary string does not automatically create an integration.

### 5.5 links

`metadata.links` can provide links to dashboards, runbooks, repositories, or operational tools:

```yaml
metadata:
  links:
    - url: https://github.com/acme/payments-service
      title: Source Repository
      icon: github
      type: repository
    - url: https://monitoring.example.com/d/payments
      title: Service Dashboard
      icon: dashboard
      type: dashboard
```

URLs should point to resources that users are permitted to access. Links in the Catalog only aid navigation; they do not grant access permissions to users and do not prove that the external resource is currently operational.

## 6. spec: Kind-Specific Business Attributes

`spec` describes the entity's type, lifecycle, ownership, and relations. Unlike `metadata`, which has many shared fields, the structure of `spec` depends on `kind` and its corresponding schema.

For a Component, common fields include:

| Field | Meaning | Example |
|---|---|---|
| `type` | Component classification | `service`, `website`, `library` |
| `lifecycle` | Lifecycle stage | `experimental`, `production`, `deprecated` |
| `owner` | Responsible User/Group | `group:default/payments-team` |
| `system` | System containing the Component | `system:default/payments` |
| `subcomponentOf` | Parent Component, if any | `component:default/payments-platform` |
| `providesApis` | APIs provided by the Component | `api:default/payments-api` |
| `consumesApis` | APIs consumed by the Component | `api:default/customer-api` |
| `dependsOn` | Entities the Component depends on | `resource:default/payments-db` |

Values in the table are examples. Some fields may be required by schemas, policies, or organizational conventions; check the schemas and rules enforced by your Catalog.

### 6.1 owner: Ownership Responsibility

`owner` usually references a `Group` or `User`:

```yaml
spec:
  owner: group:default/payments-team
```

This identifies the team responsible for the service. For the link to be meaningful, the corresponding Group entity must exist and be ingested by the Catalog. If owner references a nonexistent entity, the relationship may not resolve as expected.

Ownership helps locate maintainers, govern the catalog, and support operational workflows. It does not replace authorization: the backend must still verify permissions before allowing users to run sensitive actions.

### 6.2 system and lifecycle

`system` groups components belonging to the same system:

```yaml
spec:
  system: system:default/payments
  lifecycle: production
```

`lifecycle` represents the development/operational stage according to organizational convention. Values like `experimental`, `production`, and `deprecated` are common, though organizations may define their own conventions. Lifecycle is governance metadata; it does not automatically reflect health checks or live deployment status.

### 6.3 API and Dependency Relations

Example of a Component providing an API and using a database:

```yaml
spec:
  providesApis:
    - api:default/payments-api
  dependsOn:
    - resource:default/payments-db
```

Another Component can consume the API:

```yaml
spec:
  consumesApis:
    - api:default/payments-api
```

Relation fields use entity references, enabling the Catalog to create relations between entities and display dependency graphs. Verify the spelling, kind, namespace, and name of referenced entities. Declaring a ref does not automatically create the target entity.

## 7. A Complete catalog-info.yaml for a Component

The following example combines the fields covered so far:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  namespace: default
  title: Payments Service
  description: Backend handling the payment lifecycle for the online store
  tags:
    - payments
    - backend
    - java
  labels:
    company.example.com/criticality: high
    company.example.com/runtime: kubernetes
  annotations:
    backstage.io/techdocs-ref: dir:.
    github.com/project-slug: acme/payments-service
  links:
    - url: https://github.com/acme/payments-service
      title: Source Repository
      icon: github
      type: repository
    - url: https://monitoring.example.com/d/payments
      title: Service Dashboard
      icon: dashboard
      type: dashboard
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: system:default/payments
  providesApis:
    - api:default/payments-api
  dependsOn:
    - resource:default/payments-db
```

Reading from top to bottom:

1. `apiVersion` selects the descriptor format.
2. `kind` declares this is a Component.
3. `metadata.name` and `metadata.namespace` form the entity ref `component:default/payments-service`.
4. `title`, `description`, `tags`, and `labels` help users discover and understand the entity.
5. `annotations` connect to TechDocs and the GitHub integration if those plugins are configured.
6. `links` provide links to the repository and dashboard.
7. `spec` describes the service type, lifecycle, owning group, System, provided API, and dependent Resource.

This is an illustrative example. In practice, keep only annotations/fields that match your organization's plugins and real data. Referenced entities such as `payments-team`, `payments`, `payments-api`, and `payments-db` must be registered separately in the Catalog.

## 8. spec Varies by kind

Do not copy a Component's `spec` verbatim to every entity. Each kind has its own business model.

### 8.1 API

API describes the contract used by consumers. Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
  title: Payments API
  description: API for creating and querying payments
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  definition: |
    openapi: 3.0.0
    info:
      title: Payments API
      version: 1.0.0
    paths:
      /payments:
        get:
          summary: List payments
          responses:
            '200':
              description: List of payments
```

`spec.type` here indicates the API format, while `definition` contains the contract specification. Do not confuse an API's `spec.type: openapi` with a Component's `spec.type: service`.

### 8.2 Resource

Resource describes infrastructure resources that Components may use:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
  description: Database serving the Payments Service
spec:
  type: database
  owner: group:default/payments-team
  system: system:default/payments
```

A `Resource` is not a service code repository. It can represent a database, message broker, object storage, or other infrastructure resource by convention.

### 8.3 Group

Group describes a responsible team:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments-team
  description: Team developing and operating the payment system
spec:
  type: team
  profile:
    displayName: Payments Team
    email: payments-team@example.com
  children: []
  members:
    - user:default/alex
```

Group has its own fields such as `profile`, `children`, and `members`. In deployments integrated with an IdP, Group/User entities can be synced automatically; do not manually create duplicates if an official identity source already exists.

### 8.4 System and Domain

System groups architecturally related entities:

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: payments
  description: Payment processing system
spec:
  owner: group:default/payments-team
  domain: domain:default/commerce
```

Domain describes a broader business scope:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
  description: Commercial business capabilities
spec:
  owner: group:default/platform-team
```

System and Domain help users explore software structure from a business perspective. If the organization does not use these two kinds, there is no need to create entities just to make YAML longer.

## 9. Entity References and Relations in the Catalog

An entity reference is how one entity points to another. The full form is typically:

```text
<kind>:<namespace>/<name>
```

Examples:

| Reference | Target Entity |
|---|---|
| `group:default/payments-team` | Owning Group |
| `system:default/payments` | System containing the Component |
| `api:default/payments-api` | Provided API |
| `resource:default/payments-db` | Dependent Resource |
| `component:default/payments-service` | Component |

Relations are declared in `spec` or inferred by Catalog processors. Once entities are ingested, the Catalog can display relations such as ownership, API provider/consumer, dependencies, and membership.

Logical diagram of the example:

```mermaid
flowchart TD
    G["Group<br/>payments-team"] -->|"owns"| C["Component<br/>payments-service"]
    S["System<br/>payments"] -->|"groups"| C
    C -->|"provides"| A["API<br/>payments-api"]
    C -->|"depends on"| R["Resource<br/>payments-db"]
    D["Domain<br/>commerce"] -->|"contains"| S
```

The diagram illustrates the meaning of the references in the example, not a guarantee that every edge is generated from a single field. Some relations are inverses inferred by the Catalog once both target and source entities have been processed.

Common reference errors:

- Wrong kind: writing `component:...` when the target is a `resource`.
- Wrong namespace: the entity is in `default`, but the ref points to another namespace.
- Wrong name: using the display name instead of `metadata.name`.
- Missing target entity: declaring an owner/API/Resource without registering its corresponding descriptor.
- Confusing a repository URL with an entity reference: a URL is metadata/link or a location; an entity reference is an internal Catalog identifier.

## 10. Valid YAML Does Not Guarantee a Valid Entity

There are multiple layers of validation:

1. **YAML syntax:** correct indentation, colons, quotes, and data types.
2. **Descriptor structure:** all root fields present with correct types.
3. **Kind schema:** `spec` contains fields valid for the kind and version schema in use.
4. **Catalog rules:** whether the location is allowed to provide that kind, and whether any policy/processor rejects it.
5. **References:** owner, system, API, and dependencies can be resolved to corresponding entities.
6. **Integrations:** whether annotations, URLs, TechDocs sources, or repositories actually work.

Syntax error example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
name: payments-service  # Wrong indentation: name must be nested under metadata
spec:
  type: service
```

Fixed:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
spec:
  type: service
```

Example of syntactically valid YAML with the wrong type:

```yaml
metadata:
  name: payments-service
  tags: payments
```

`tags` is a list of strings, so it must be declared as:

```yaml
metadata:
  name: payments-service
  tags:
    - payments
```

A file may parse as YAML yet still be rejected by the Catalog due to a missing `kind`, wrong `apiVersion`, missing `metadata.name`, or a `spec` that violates the schema. Conversely, an entity may be ingested, yet an owner relation remains unresolved because the target entity does not exist yet.

## 11. From Descriptor File to Software Catalog

`catalog-info.yaml` does not automatically appear in the UI simply because it was committed to Git. Backstage needs to know which location or provider supplies the file.

High-level processing flow:

```mermaid
flowchart TD
    A["catalog-info.yaml<br/>in repository"] --> B["Location / Entity Provider"]
    B --> C["Catalog processing pipeline"]
    C --> D["Parse YAML + validate schema"]
    D --> E["Processors enrich entity<br/>and build relations"]
    E --> F["Catalog database"]
    F --> G["Catalog API"]
    G --> H["Backstage frontend"]
    D -->|"Parse/schema error"| X["Processing error"]
    E -->|"Missing/wrong reference"| Y["Unresolved relation<br/>or processing warning"]
```

Key concepts:

- **Location:** a registered source for the Catalog to read descriptors from; for example, a file URL or file path depending on configuration.
- **Entity provider:** an integration component that syncs entities from external systems via its own mechanism.
- **Processor:** steps that process/validate/enrich data in the Catalog pipeline.
- **Catalog database/API:** stores and serves processed entities to the frontend and other plugins.

When an entity fails to appear, check the location/provider and processing status first. Valid YAML on a laptop does not prove the backend has permission to read that URL, file, or repository.

## 12. Descriptor Conventions for the DEVOPS_BACKSTAGE Portal

For the Software Catalog to be useful for self-service, metadata should answer common developer questions:

| User Question | Relevant Field or Integration |
|---|---|
| What is this component? | `metadata.title`, `metadata.description`, `spec.type` |
| Who is responsible? | `spec.owner` and Group/User entities |
| Which system does it belong to? | `spec.system` and System entity |
| What stage is it in? | `spec.lifecycle` |
| Which APIs does it use and what resources does it depend on? | `providesApis`, `consumesApis`, `dependsOn` |
| Where are the guides/docs? | `backstage.io/techdocs-ref` |
| Where are the source code and dashboards? | `metadata.links` and integration annotations |

Conventions an organization should agree on:

- Maintain a single authoritative source of metadata per entity; avoid declaring the same entity from multiple sources without precedence rules.
- Use stable `metadata.name` values with a clear namespace convention.
- Standardize owner references to Group/User entities synced from the identity system.
- Standardize tags, labels, and lifecycle values so search and categorization are meaningful.
- Only add annotations understood by active plugins; document conventions for internal annotations.
- Do not put secrets, tokens, sensitive personal information, or confidential operational data into Catalog metadata.
- Review changes to `catalog-info.yaml` via pull requests just like service code changes; validate schemas and policies before merging.
- Treat the Catalog as a description and discovery layer. Pipeline status, deployments, or health should come from integrations with live data sources, not hardcoded in `spec`.

## 13. Hands-On Exercise: Describing a Payments Service

### Requirements

Create a descriptor for a payment service with the following attributes:

- Technical name `payments-service`, title `Payments Service`.
- Type `service`, lifecycle `production`.
- Owner is `group:default/payments-team`.
- Belongs to `system:default/payments`.
- Provides `api:default/payments-api`.
- Depends on `resource:default/payments-db`.
- Has tags `payments`, `backend`, and a TechDocs annotation.

### Steps

1. Create `catalog-info.yaml` in the service's repository.
2. Fill in all four root fields and the required fields in `metadata` and `spec`.
3. Check indentation and data types for tags, labels, annotations, and links.
4. Cross-check entity references against existing Group, System, API, and Resource entities in the Catalog.
5. Register the location following your development environment's workflow.
6. Open the Catalog, find the Component, and verify the metadata.
7. Open the Relations/Dependencies tab (if available in the portal) to inspect the links.
8. If using a TechDocs annotation, ensure the documentation source exists and is published before concluding Docs are working.

### Expected Result

Entity `component:default/payments-service` appears in the Catalog with title/description/tags, its owner resolves, and relations to System, API, and Resource are properly displayed. If the entity appears but a relation is missing, check the target entity and reference instead of only debugging the UI.

### Self-Check Questions

1. Which version does `apiVersion` describe? How does it differ from a backend REST API version?
2. Why does `kind` affect the valid structure of `spec`?
3. Distinguish `metadata.title` from `metadata.name`.
4. When should `annotations` be used versus `labels`?
5. Why does `spec.owner` not mean members of the Group automatically have deployment permissions?
6. If `dependsOn` references a Resource not yet in the Catalog, what should you check?
7. Why can YAML that parses successfully still be rejected by the Catalog?

## 14. References

- [Software Catalog — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Software Catalog — Concepts](https://backstage.io/docs/features/software-catalog/system-model/)
- [Software Catalog — Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Software Catalog — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage — Catalog Model](https://backstage.io/docs/features/software-catalog/catalog-model/)

> **Version note:** descriptor schemas, processors, and policies may be extended by plugins or internal configurations. Check the documentation for your deployed Backstage version and organizational Catalog conventions. This lesson focuses on descriptor structure and understanding metadata/spec; a dedicated Content QA review has not yet been performed.
