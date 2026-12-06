# Modeling Infrastructure Resources with Resource in Backstage

## 1. Objectives and Context

A software service typically depends on multiple infrastructure resources: databases, object storage, event queues, caches, private networks, Kubernetes clusters, or CDNs. When these resources are recorded only in Terraform, deployment manifests, or scattered operational docs, developers struggle to answer quickly: which infrastructure is a service using, who is responsible, which system does a resource belong to, and if a resource fails, which components could be affected?

In the **Backstage Software Catalog**, the **Resource** entity kind represents physical or virtual infrastructure that a Component requires to operate. Bringing Resources into the same Catalog alongside Components, APIs, and Systems creates a relational model to discover the infrastructure footprint and build operational tooling. This is part of the `DEVOPS_BACKSTAGE` module, aiming for a self-service experience with ownership metadata, Software Templates, TechDocs, DevOps plugins, and system integrations.

After this lesson, you will be able to:

1. Distinguish Resource from Component, API, and System.
2. Create a Resource descriptor with `catalog-info.yaml` and declare required fields correctly.
3. Attach owner, system, type, and metadata for discovery or linking infrastructure tools.
4. Describe `dependsOn` / `dependencyOf` relations between Components and Resources.
5. Build a resource catalog with clear naming, type, owner, and update lifecycle conventions.
6. Determine which data belongs in the Catalog and which data remains in Terraform, cloud providers, or operational plugins.

## 2. Where Does Resource Fit in the System Model?

Backstage models the software ecosystem using interrelated entities:

| Entity | Represents | Examples |
| --- | --- | --- |
| **Component** | A unit of software being developed or operated | `payment-api`, website, library, data pipeline |
| **API** | Contract or interface provided/consumed by a Component | REST API, GraphQL schema, event contract |
| **Resource** | Physical or virtual infrastructure needed for a Component to operate | PostgreSQL database, S3 bucket, Pub/Sub topic, CDN, Kubernetes cluster |
| **System** | Group of Components and Resources collaborating to deliver a function | `commerce`, `identity`, `observability` |
| **Domain** | Group of Systems by business context | `payments`, `customer-experience` |

Resources help answer the question **“What infrastructure does this software need to operate?”**. For example, `payment-api` uses a database to store transactions, a topic to publish events, and a secret store to retrieve credentials. These resources can be modeled as separate Resources and linked to the Component.

Illustrative diagram:

```mermaid
flowchart TD
    D["Domain: commerce-domain"] --> S["System: commerce"]
    S --> C["Component: payment-api"]
    S --> R1["Resource: payments-db"]
    S --> R2["Resource: payment-events"]
    S --> R3["Resource: private-network"]
    C -->|"dependsOn"| R1
    C -->|"dependsOn"| R2
    R1 -->|"dependsOn"| R3
```

The diagram shows logical relations in the Catalog. It is not a real-time deployment diagram and does not assert that all resources reside on the same physical infrastructure.

### 2.1. How Is a Resource Different from a Component?

A `Component` is software that a team builds or maintains, such as `payment-api`. A `Resource` is infrastructure that the software needs to use, such as database `payments-db`. One database may serve multiple Components; therefore, modeling it as a separate entity lets teams see which components depend on the same resource.

Do not use Resource to describe everything appearing in a cloud account. Prioritize resources with operational or architectural significance to development teams: resources that have an owner, can impact services, require monitoring, or need links to runbooks and management tools. Ephemeral objects, overly granular internal details, or constantly changing items can continue to be managed in specialized systems.

### 2.2. How Is a Resource Different from a System?

A `System` is a boundary grouping Components and Resources that collaborate to provide a function. A `Resource` is a specific infrastructure element within that boundary. The Resource's `spec.system` field links it to the System entity; the Catalog relation is represented by `partOf` and its inverse `hasPart`.

### 2.3. A Resource Is Not an API

An API describes a communication contract between components, such as REST endpoints or event schemas. A Resource describes infrastructure supporting operations, such as a message broker or database. A service can both `consumesApi` from another Component and `dependsOn` Resources like databases and queues.

## 3. Resource Entity Structure

### 3.1. Envelope and Required Fields

A Resource descriptor shares the same basic envelope as other Catalog entities:

- `apiVersion`: descriptor format version, commonly `backstage.io/v1alpha1`.
- `kind`: must be `Resource`.
- `metadata`: entity identification and descriptive information.
- `spec`: properties modeling the Resource.

In the default Resource spec, the following fields are meaningful:

| Field | Required? | Meaning |
| --- | --- | --- |
| `spec.type` | Yes | Resource classification, e.g., `database`, `s3-bucket`, `kubernetes-cluster` |
| `spec.owner` | Yes | Entity reference of the User or Group holding ultimate responsibility |
| `spec.system` | No | Entity reference to the System to which the Resource belongs |
| `spec.dependsOn` | No | List of Components or Resources that this Resource needs |
| `spec.dependencyOf` | No | List of Components or Resources that need this Resource |

Backstage does not enforce a fixed enum for `spec.type`. The organization needs to agree on a shared vocabulary so teams declare types consistently and plugins can filter or display by type. `spec.owner` is required; owner should point to a Group or User entity registered in the Catalog.

By default, Resource **does not have** `spec.lifecycle`, `spec.environment`, or `spec.region` fields in the core schema. If you need to represent environment, cloud region, or additional classifications, you can standardize metadata label/annotation conventions or extend the schema as needed. Do not add arbitrary `spec` fields to descriptors without a schema/plugin handling them.

### 3.2. Example Resource for a Database

Suppose a commerce system has a PostgreSQL database used by the payment service. The resource's `catalog-info.yaml` file might look like this:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
  description: PostgreSQL database storing payment transactions
  tags:
    - postgresql
    - database
  labels:
    example.com/environment: production
    example.com/region: ap-southeast-1
  annotations:
    example.com/iac-repository: https://github.com/example-org/platform-infra
    example.com/terraform-workspace: production/payments
  links:
    - url: https://runbooks.example.com/payments/database
      title: Database runbook
      type: runbook
spec:
  type: database
  owner: group:default/payments-platform
  system: commerce
```

Explanation:

- `metadata.name` is the stable name used to reference the entity, here `payments-db`.
- `metadata.description` explains the purpose of the resource.
- `metadata.tags` helps users search and identify technologies.
- `metadata.labels` stores labels per organizational conventions; this example uses environment and cloud region.
- `metadata.annotations` attaches metadata so tools or plugins can look up the infrastructure repository and Terraform workspace.
- `metadata.links` provides a link to the runbook.
- `spec.type` classifies the Resource as `database`.
- `spec.owner` points to group `payments-platform`, the accountable contact for the resource.
- `spec.system` attaches the Resource to System `commerce`.

`payments-platform` and `commerce` must be valid entities in the Catalog for owner/system relations to resolve. The example only illustrates metadata; URLs, repositories, group names, and cloud regions must be replaced with the organization's actual values.

The `ownedBy` relation helps viewers know who is responsible and which team to contact for support. In the Catalog model, owner is metadata for responsibility identification; it **does not automatically grant permissions** to access databases, cloud consoles, or runtime systems. Actual permissions are still governed by IAM, cloud policies, and each system's permission policies.

### 3.3. Example Resources for Object Storage and Message Broker

The same structure can be used to model other resource types:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payment-receipts
  description: Object storage for payment receipts
  tags: [object-storage, s3]
  labels:
    example.com/environment: production
spec:
  type: s3-bucket
  owner: group:default/payments-platform
  system: commerce
```

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payment-events
  description: Topic publishing payment status events
  tags: [messaging, events]
  labels:
    example.com/environment: production
spec:
  type: message-broker-topic
  owner: group:default/payments-platform
  system: commerce
```

`s3-bucket` and `message-broker-topic` are type values chosen by the organization. Backstage does not automatically create buckets or topics when reading descriptors; provisioning operations are still performed by Terraform, Pulumi, cloud APIs, or infrastructure workflows.

## 4. Connecting Resources with Components and Systems

### 4.1. Declaring Dependencies from a Component

A Component can declare the Resources it needs through `spec.dependsOn`. For example, `payment-api` depends on a database and event topic:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: Payment transaction processing API
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: commerce
  dependsOn:
    - resource:default/payments-db
    - resource:default/payment-events
    - resource:default/payment-receipts
```

Entity references have the form `kind:namespace/name`. When namespace is omitted in simple examples, the Catalog typically uses the `default` namespace; writing it out in full as above makes descriptors easier to read and reduces confusion when an organization has multiple namespaces.

### 4.2. Bidirectional Relations

From the Component's `spec.dependsOn`, the Catalog generates a `dependsOn` relation directed from the Component to the Resource and an inverse `dependencyOf` relation when querying the Resource. As a result, from the `payments-db` page, users can trace back which Components depend on the database.

| Source Entity | Declaration | Generated Relation |
| --- | --- | --- |
| `Component:payment-api` | `dependsOn: [resource:default/payments-db]` | Component `dependsOn` Resource |
| `Resource:payments-db` | Inverse relation inferred by Catalog | Resource `dependencyOf` Component |
| `Resource:payments-db` | `dependsOn: [resource:default/private-network]` | Resource depends on another Resource |

A Resource can also use `spec.dependsOn` to express that a resource requires another infrastructure resource, such as a database requiring a private network. The `spec.dependencyOf` field can be used when the declaring source wants to describe which Components/Resources need that Resource itself. In typical modeling, declare the relation from the dependent entity's side and let the Catalog generate the inverse direction; avoid maintaining two conflicting declarations.

For example, adding a dependency relation to Resource `payments-db`:

```yaml
spec:
  type: database
  owner: group:default/payments-platform
  system: commerce
  dependsOn:
    - resource:default/private-network
```

This is the `spec` section of a Resource descriptor; `private-network` must be registered in the Catalog with a valid owner/type.

### 4.3. Linking with a System

The `spec.system` field of Components and Resources groups them into the same System:

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce
  description: System handling commerce operations
spec:
  owner: group:default/commerce-platform
```

Group `commerce-platform` must exist in the Catalog. In this model, `payment-api`, `payments-db`, `payment-events`, and `payment-receipts` all belong to System `commerce`. The System page provides an overview of the software and infrastructure serving a function together. Individual Components can still have their own owners, while the System has an owner responsible at the system level.

## 5. Designing Taxonomy, Naming, and Metadata for Resources

### 5.1. Standardizing `spec.type`

Because `spec.type` is not constrained by a core enum, the organization needs to define a shared vocabulary. For example:

| Category | Suggested Type | Examples |
| --- | --- | --- |
| Databases | `database`, `relational-database`, `document-database` | PostgreSQL, MongoDB |
| Storage | `s3-bucket`, `object-storage`, `file-storage` | S3 bucket, Blob container |
| Messaging | `message-broker-topic`, `message-broker-queue` | Kafka topic, Pub/Sub topic |
| Cache | `cache`, `distributed-cache` | Redis cluster |
| Networking | `network`, `private-network`, `load-balancer` | VPC, subnet, load balancer |
| Compute | `kubernetes-cluster`, `compute-instance` | Cluster, VM |
| Edge | `cdn`, `dns-zone` | CDN distribution, DNS zone |
| Security | `secrets-store`, `key-management` | Secret manager, KMS key |

Do not let each team invent a different name for the same resource type, such as `postgres`, `postgres-db`, `database-postgres`, and `rdbms` all appearing without convention. Stable types enable consistent Catalog filtering, resource reporting, and plugin development.

### 5.2. Choosing Stable Entity Names

Resource names should reflect business or functional purpose, such as `payments-db`, `payment-events`, or `customer-profile-storage`. Avoid putting frequently changing information such as IP addresses, temporary hostnames, or instance IDs into the name if it forces continuous entity renames.

If the organization needs to distinguish resources by environment, you can:

- Use `metadata.labels` with conventions such as `example.com/environment: production`.
- Use separate namespaces if the organization genuinely needs to partition entities by Catalog namespace.
- Use entity names with an environment suffix when that is part of the resource's identity and referencing needs to be explicit.

Do not use `metadata.namespace` as an arbitrary substitute for cloud region or environment; Catalog namespace is part of the entity reference.

### 5.3. Metadata, Labels, and Annotations

Metadata fields serve different purposes:

- `description`: human-readable description.
- `tags`: search keywords, e.g., `postgresql`, `production`, `critical`.
- `labels`: structured labels for categorization, filtering, or internal tools.
- `annotations`: key/value pairs for plugin integration or pointing to external systems, e.g., Terraform workspace identifier.
- `links`: URLs for users to open dashboards, runbooks, or admin pages.

Namespace label/annotation keys under the organization's domain, such as `platform.example.com/iac-repository`, to avoid collisions with keys defined by Backstage or plugins. Store only metadata needed for discovery or integration; do not write passwords, access tokens, private keys, or authentication credentials into descriptors.

## 6. Resources in the Infrastructure Lifecycle

### 6.1. Catalog Describes; Infrastructure Tools Execute

A Resource entity is a metadata model of infrastructure meaningful to software. It does not replace provisioning tools or cloud platforms:

| Task | Appropriate System |
| --- | --- |
| Declare, create, and modify infrastructure | Terraform, Pulumi, CloudFormation, or provider APIs |
| Store provisioning state and drift | Terraform state, infrastructure management systems |
| Describe resources, owners, and relations to software | Backstage Resource in Software Catalog |
| Display metrics, runtime status, and deployment events | Monitoring, cloud APIs, and corresponding Backstage plugins |
| Incident response guides | TechDocs, runbooks, and incident management systems |

The Backstage Catalog builds a graph from descriptors and relations. It is suited for understanding the ecosystem, discovering owners and dependencies; the Catalog should not be treated as the single source of truth for continuously changing runtime state. Annotations can be used so plugins connect Resources to external tools and display the latest status.

### 6.2. Typical Management Flow

1. The platform team or owning team identifies operationally meaningful resources to include in the Catalog.
2. The team declares the Resource in `catalog-info.yaml`, specifying type, owner, system, and necessary metadata.
3. Register the descriptor in the Catalog via a Location, provider, or configured entity ingestion process.
4. Components declare `spec.dependsOn` pointing to the Resources they use.
5. The Catalog processes descriptors and creates relations so users can navigate between Component, Resource, System, and owner.
6. Plugins or extended links direct users to the IaC repository, cloud console, monitoring, or runbook.
7. When a resource changes owner, system, or management status, the team updates the source metadata and lets the Catalog resync.
8. When a resource is decommissioned, the team removes relations from Components, confirms no dependencies remain, and then removes the Resource from the registration source according to asset management procedures.

Descriptors should be managed as code: changed via pull requests, reviewed by owners, and stored in appropriate repositories. If a provider automatically discovers resources, clearly decide which metadata is managed by the provider and which is maintained by software teams to avoid overwriting each other.

### 6.3. Connecting DevOps Tools

Annotations and links connect Resources with specialized systems. For example:

```yaml
metadata:
  annotations:
    platform.example.com/iac-repository: https://github.com/example-org/platform-infra
    platform.example.com/terraform-workspace: production/payments
    platform.example.com/monitoring-dashboard: https://monitoring.example.com/d/payments-db
  links:
    - url: https://console.example.com/database/payments-db
      title: Cloud database console
      type: admin-dashboard
```

These are custom keys defined by the organization; Backstage does not automatically understand these keys without a plugin or code reading them. A plugin can read annotations to call external APIs, authenticate using backend credentials, and display metrics or status. Do not embed tokens or credentials inside annotation URLs.

## 7. Practical Workflow: Modeling Infrastructure for `payment-api`

Suppose the payment service uses PostgreSQL, an event topic, and an S3 bucket. The goal is to build a graph so operators can see both software and related resources.

**Step 1 — Identify entities.** You need Group `payments-platform`, Group `payments-team`, System `commerce`, Component `payment-api`, and three Resources `payments-db`, `payment-events`, and `payment-receipts`. Group/System entities must be recognized by the Catalog beforehand or during the same ingestion process.

**Step 2 — Declare each Resource.** Each Resource has its own descriptor or is placed in a descriptor source supported by the Catalog. Ensure `spec.type` and `spec.owner` have valid values; use `spec.system` to link to the System.

**Step 3 — Declare the Component.** In the `payment-api` descriptor, add a `spec.dependsOn` list containing full entity references for the three Resources.

**Step 4 — Ingest descriptors into the Catalog.** Register the location/repository or use a configured provider. Monitor entity processing status to catch YAML errors, non-existent owners/systems, or incorrect references.

**Step 5 — Verify relations.** Open the Catalog page of `payment-api` and confirm the Resources appear in dependency relations. Open `payments-db` and check the inverse `dependencyOf` relation back to the Component.

**Step 6 — Add operational links.** Add runbook links, annotations pointing to the IaC repository, and monitoring dashboards. If live data is needed, configure the appropriate plugin to query external sources.

Expected outcome: team members can navigate from `payment-api` to find the database, queue, bucket, owning team, and related runbooks; from a Resource, they can trace back impacted Components when a resource encounters issues.

## 8. Model Quality Checks and Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Resource does not appear in Catalog | Descriptor not registered, provider not collecting, or invalid YAML file | Check Location/provider and processing status |
| Catalog reports missing `spec.owner` | Resource does not declare an owner | Add an entity reference to a valid Group/User |
| Resource has an owner but no owner relation appears | Referenced Group/User does not exist yet or wrong namespace/name | Check entity reference and Group/User registration source |
| Resource does not belong to expected System | `spec.system` missing or incorrect reference | Declare the exact System entity reference |
| Component does not show Resource in dependencies | `spec.dependsOn` has wrong kind, namespace, or name | Use `resource:default/<name>` and confirm the Resource is registered |
| Teams use different types for the same resource | No shared taxonomy exists | Publish a `spec.type` dictionary and standardize via review |
| Plugin cannot find dashboard or IaC workspace | Annotation key does not match plugin convention | Check key, URL, backend permissions, and external API |
| Dashboard shows stale data | Static descriptor mistaken for live runtime state source | Fetch fresh status via plugins/APIs of operational systems |
| Metadata contains credentials | Using Catalog as a secret store | Remove secrets from descriptors, rotate credentials, and use a secret manager |
| Retired Resource is still referenced | Dependencies and descriptor sources not updated | Remove relations, verify impact, then remove the entity per process |

### Resource Review Checklist

- [ ] `apiVersion` and `kind: Resource` are properly formatted.
- [ ] `metadata.name` is stable, clear, and unique within its namespace.
- [ ] `spec.type` follows the agreed taxonomy.
- [ ] `spec.owner` points to an existing Group/User.
- [ ] `spec.system` (if present) points to an existing System.
- [ ] `spec.dependsOn` / `spec.dependencyOf` use proper entity references.
- [ ] Labels and annotations use a custom namespace and have clear meaning.
- [ ] Runbook/dashboard/IaC links do not contain credentials.
- [ ] Dependent Components declare the corresponding Resource.
- [ ] Procedures exist for updating and decommissioning Resources.

## 9. Reinforcement Exercise

A platform team operates `customer-api`, which depends on a Redis cache, a PostgreSQL database, and a Kubernetes cluster. Do the following:

1. Choose consistent `spec.type` values for the three Resources.
2. Create three Resource descriptors with owner `group:default/customer-platform` and System `customer-experience`.
3. Write the `spec.dependsOn` section in Component `customer-api`.
4. Add a metadata label to distinguish staging/production environments.
5. Add an annotation pointing to the IaC repository and a link to a runbook.
6. Draw a graph showing how Component, Resource, System, and owner relate to one another.
7. Explain why CPU/memory status of the Kubernetes cluster should be fetched from a plugin or runtime API rather than hard-coded in `catalog-info.yaml`.

**Completion criteria:** descriptors contain the required fields, entity references are valid, dependency relations have clear direction, types are consistent, and Catalog metadata is distinguished from live infrastructure status.

## Official References

- [Backstage – System Model](https://backstage.io/docs/features/software-catalog/system-model/)
- [Backstage – Descriptor Format: Kind Resource](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Well-known Relations between Catalog Entities](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage – Creating the Catalog Graph](https://backstage.io/docs/features/software-catalog/creating-the-catalog-graph/)
- [Backstage – Catalog Model Layers and Relations](https://backstage.io/docs/features/software-catalog/catalog-model-layers/)
