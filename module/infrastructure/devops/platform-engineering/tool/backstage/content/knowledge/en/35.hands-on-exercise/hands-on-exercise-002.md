# Modeling a Java System with Component, API, Resource, and Owners

Backstage's Software Catalog helps platform teams and developers quickly answer questions such as: what does this service do, who is responsible for it, what APIs does it provide, what databases or message brokers does it depend on, and where is its technical documentation located? For the Catalog to be useful, metadata must accurately describe software boundaries and relationships between components rather than merely creating a list of repositories.

This hands-on exercise belongs to the **Hands-on Exercise** chapter of the DEVOPS_BACKSTAGE module, where learners build a developer portal using Software Catalog, ownership metadata, Software Templates, and TechDocs as a self-service experience, while learning about plugin development, DevOps tool integration, identity management, and secure portal deployment. This exercise focuses on modeling a Java system using **Component**, **API**, **Resource**, **System**, and **Group** entities, registering the metadata in the Backstage Catalog, and verifying ownership and dependency relations.

## 1. Exercise Objectives

After completing this exercise, learners will be able to:

1. Distinguish between Component, API, Resource, System, and Group in the Software Catalog.
2. Model a Java/Spring Boot application along with its API and dependent infrastructure.
3. Declare an owner using an entity reference to an existing Group or User in the Catalog.
4. Create semantically correct `providesApis`, `dependsOn`, and `system` relationships.
5. Register descriptors in the Catalog and verify the results in the Backstage UI.
6. Detect entity reference errors, missing owners, duplicate descriptors, or missing relations.
7. Maintain metadata with clear ownership, source of truth, and update workflows.

## 2. Scenario: Java Order Service

You are joining the platform team of an e-commerce organization. The system has a Java service named `order-service`, built with Spring Boot. The service receives order creation requests, persists data into PostgreSQL, and publishes events for downstream systems to process orders.

Modeling scope:

| Component | Role | Entity in Catalog |
| --- | --- | --- |
| order-service | Java application running in production | Component |
| order-api | HTTP contract provided by the service | API |
| orders-db | Database storing orders | Resource |
| order-events | Topic publishing order events | Resource |
| order-platform | Group of components belonging to the ordering flow | System |
| team-commerce | Team technically responsible | Group |

Relationship diagram:

~~~mermaid
flowchart TD
    G["Group: team-commerce"] -->|owns| C["Component: order-service"]
    S["System: order-platform"] -->|contains| C
    C -->|provides| A["API: order-api"]
    C -->|depends on| D["Resource: orders-db"]
    C -->|depends on| Q["Resource: order-events"]
~~~

In Backstage, relations are usually inferred from references in `spec`; learners do not manually declare a `relations` list in descriptors. Catalog processors parse entity references and generate the corresponding relations.

## 3. Understanding Each Entity Kind

### Component

A Component represents an identifiable and independently manageable software unit, such as a service, website, library, or worker. For this exercise, `order-service` is a Component with:

- Name and functional description.
- Component type, for example `service`.
- Lifecycle, for example `production`.
- Owner as a Group.
- System to which the component belongs.
- APIs provided by the component.
- Resources on which the component depends.

A Component describes software and operational metadata. It does not automatically create a Kubernetes Deployment, VM, or database.

### API

An API describes the contract that a component provides or consumes. The contract may use OpenAPI, AsyncAPI, GraphQL, gRPC, or another appropriate format. In this exercise, `order-api` describes the order creation endpoint using OpenAPI.

An API entity is metadata and a contract in the Catalog. Creating the entity does not automatically deploy an endpoint or guarantee that the service is serving the exact contract. You need to link the API to the Component via `providesApis` and keep the definition synchronized with the code.

### Resource

A Resource represents an infrastructure resource used by software, such as a database, bucket, queue, topic, cache, or cluster. This exercise creates two Resources:

- orders-db: PostgreSQL database.
- order-events: Kafka topic.

A Resource describes a resource and dependency relationships. It does not provision the database/topic, issue credentials, or prove that the resource is healthy.

### Group and owner

A Group represents a group of people in the organization, such as `team-commerce`. The `owner` field on a Component, API, or Resource points to a Group or User entity in the Catalog.

For production services, using a Group as the owner is generally more suitable than an individual because responsibility is maintained when members change teams or leave. A Group needs to be registered and synchronized with the identity/organization source according to the organization's process.

**Owner is accountability metadata, not an access control mechanism.** Declaring an owner pointing to `team-commerce` does not automatically grant permission to deploy, read secrets, or administer the database. Authorization must still be enforced by the corresponding IAM, RBAC, and policy systems.

### System

A System groups Components, APIs, and Resources that share a common business purpose. `order-platform` helps users see all components involved in the ordering flow. A System has its own owner, usually the team responsible end-to-end.

## 4. Metadata Directory Structure

In the example repository, create separate descriptors:

~~~text
order-service/
  catalog-info.yaml
  pom.xml
  src/
    main/
      java/
  docs/
    index.md

platform-catalog/
  org/
    team-commerce.yaml
  systems/
    order-platform.yaml
  apis/
    order-api.yaml
  resources/
    orders-db.yaml
    order-events.yaml
~~~

`catalog-info.yaml` describes the Component of the application repository. Shared entities such as Group, System, API, and Resource can be managed in the organization's catalog repository. Files may be organized differently as long as all descriptors are registered in the Catalog and references point to the correct entities.

Do not include database passwords, tokens, private keys, or connection strings containing credentials in descriptors. Catalog metadata can be visible to many portal users.

## 5. Creating a Group as Owner

Create the file `org/team-commerce.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-commerce
  namespace: default
  description: Team developing and operating the e-commerce flow
spec:
  type: team
  profile:
    displayName: Commerce Team
    email: commerce-team@example.com
  children: []
~~~

Explanation:

- `kind: Group` declares a group in the Catalog.
- `metadata.name` is the entity identifier.
- `metadata.namespace` places the entity in the `default` namespace.
- `spec.type` describes the group type, for example `team`.
- `profile` contains display information.
- `children: []` indicates the group currently has no declared child groups.

The email in the example uses an illustrative domain. In real deployments, obtain information from an approved directory or organizational source; do not create a fake Group just to clear an owner reference error.

If the organization already has Groups synchronized from LDAP, GitHub, Microsoft Entra ID, or another identity source, use the exact existing entity reference instead of creating a duplicate `team-commerce`.

## 6. Creating a System for the Ordering Flow

Create the file `systems/order-platform.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: order-platform
  namespace: default
  description: Order intake and processing system
spec:
  owner: group:default/team-commerce
~~~

A System helps group components with business relationships. The owner of a System may be the team responsible end-to-end; individual Components can still have separate owners if the organization divides responsibility by service.

## 7. Declaring an API with OpenAPI

Create the file `apis/order-api.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: order-api
  namespace: default
  description: API for creating and querying orders
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-commerce
  definition: |
    openapi: 3.0.3
    info:
      title: Order API
      version: 1.0.0
    paths:
      /orders:
        post:
          operationId: createOrder
          summary: Create an order
          requestBody:
            required: true
            content:
              application/json:
                schema:
                  $ref: '#/components/schemas/CreateOrderRequest'
          responses:
            '201':
              description: Order created
            '400':
              description: Invalid request data
    components:
      schemas:
        CreateOrderRequest:
          type: object
          required:
            - customerId
            - items
          properties:
            customerId:
              type: string
            items:
              type: array
              items:
                type: object
                required:
                  - sku
                  - quantity
                properties:
                  sku:
                    type: string
                  quantity:
                    type: integer
                    minimum: 1
~~~

`spec.definition` is the contract content stored as a YAML string. `spec.type: openapi` indicates the format. If the service uses AsyncAPI for Kafka events, a separate API entity can be created with the appropriate `type` and corresponding `definition`; do not describe an event contract as a REST API just to reuse one type.

When the API changes, update the contract alongside the code review process. Check breaking changes, version, owner, and related consumers. A syntactically valid descriptor can still describe a different API from what is actually running.

## 8. Declaring Resources for PostgreSQL and Kafka

Create the file `resources/orders-db.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: orders-db
  namespace: default
  description: PostgreSQL database storing order information
spec:
  type: database
  owner: group:default/team-commerce
  system: system:default/order-platform
~~~

Create the file `resources/order-events.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: order-events
  namespace: default
  description: Kafka topic publishing order lifecycle events
spec:
  type: kafka-topic
  owner: group:default/team-commerce
  system: system:default/order-platform
~~~

The `spec.type` value of a Resource is the resource type according to organizational convention; values such as `database`, `kafka-topic`, `bucket`, or `cache` should be used consistently. Do not place URIs with credentials or sensitive information in metadata. If links to dashboards or documentation are needed, use annotations/links that contain no secrets.

## 9. Creating a Component for the Java Order Service

In the `order-service` repository, create `catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-service
  namespace: default
  title: Java Order Service
  description: Spring Boot service receiving and processing orders
  tags:
    - java
    - spring-boot
    - orders
  annotations:
    github.com/project-slug: acme/order-service
spec:
  type: service
  lifecycle: production
  owner: group:default/team-commerce
  system: system:default/order-platform
  providesApis:
    - api:default/order-api
  dependsOn:
    - resource:default/orders-db
    - resource:default/order-events
~~~

Explanation of important fields:

- `metadata.name`: stable identifier name of the Component.
- `metadata.title`: friendly name for display.
- `metadata.description`: main function of the service.
- `metadata.tags`: keywords to assist searching and categorization.
- `github.com/project-slug`: annotation integrating the repository with the GitHub provider/plugin if configured in the system.
- `spec.type: service`: Component type.
- `spec.lifecycle: production`: lifecycle of the service.
- `spec.owner`: responsible Group.
- `spec.system`: System containing the Component.
- `spec.providesApis`: APIs provided by the service.
- `spec.dependsOn`: Resources on which the service depends.

If the Component consumes another service's API, `consumesApis` can be added with a real entity reference:

~~~yaml
  consumesApis:
    - api:default/customer-api
~~~

Only add the reference when `api:default/customer-api` is already registered and is an API that the service actually calls. A wrong or non-existent reference will create a missing relation or processing warning; do not add fake API names to make the Catalog graph look complete.

## 10. Understanding Entity References and Namespaces

A full entity reference has the form:

~~~text
<kind>:<namespace>/<name>
~~~

Examples:

| Reference | Meaning |
| --- | --- |
| group:default/team-commerce | Group team-commerce in the default namespace |
| system:default/order-platform | System order-platform |
| component:default/order-service | Component order-service |
| api:default/order-api | API order-api |
| resource:default/orders-db | Resource orders-db |

If the namespace is omitted in certain cases, the Catalog may use the default namespace `default`. In this hands-on exercise, use full references to reduce confusion when the organization has multiple namespaces.

An entity reference distinguishes `kind`, `namespace`, and `name`. A Component named `order-service` is not the same entity as a Resource or API with the same name. Name entities consistently and avoid creating two entities with duplicate identifiers.

## 11. Registering Descriptors in the Software Catalog

Backstage only displays an entity after the descriptor is ingested into the system by a Catalog location/provider and successfully processed by a processor.

There are several common registration methods:

### Method A — Catalog Import

1. Open the Backstage portal.
2. Go to Catalog and select the import/register component feature according to the portal configuration.
3. Provide the repository URL containing `catalog-info.yaml`.
4. Preview the entity and any validation errors.
5. Confirm registration according to granted permissions.
6. Open the newly registered Component and check the owner, API, Resource, and System.

Catalog Import is typically suitable for developers registering a new repository. The actual workflow may vary depending on plugins, providers, and organizational policies.

### Method B — Static Catalog Locations

For catalogs managed by the platform team, locations can be declared in the Backstage configuration:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/org/team-commerce.yaml
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/systems/order-platform.yaml
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/apis/order-api.yaml
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/resources/orders-db.yaml
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/resources/order-events.yaml
    - type: url
      target: https://github.com/acme/order-service/blob/main/catalog-info.yaml
~~~

This is an illustrative configuration. URLs must point to descriptors accessible by the Catalog backend; private repositories require appropriate integration/credentials. Do not put access tokens in URLs. In large organizations, a GitHub/GitLab discovery provider or directory sync source can be used instead of manually declaring each file.

### Method C — Discovery Provider

A discovery provider scans repositories according to configured rules and finds descriptors such as `catalog-info.yaml`. This reduces manual registration effort, but requires controlling repository scope, branch, path, ownership, and import permissions.

Do not enable organization-wide discovery without defining a trust policy. An untrusted repository could declare misleading metadata or introduce inappropriate information into the portal.

## 12. Verifying Results in the Catalog UI

After descriptors are registered and processed:

1. Search for `order-service` in the Catalog.
2. Open the Component page.
3. Check `title`, `description`, `type`, `lifecycle`, and `tags`.
4. Check that Owner displays Commerce Team.
5. Open the owner link to confirm the Group exists.
6. Check that System is `order-platform`.
7. Check that the provided API is `order-api`.
8. Check that Dependencies include `orders-db` and `order-events`.
9. Open each API/Resource to check metadata and owner.
10. View the relation graph to confirm bidirectional relations inferred by the Catalog.

If the Catalog shows a processing error, open the error details and fix the source descriptor. Do not just edit the entity in the Catalog database, because the next refresh will re-read the metadata source.

## 13. Verifying via the Catalog API

In a development environment, entities can be read via the Catalog REST API. For example, with Backstage running at `http://localhost:7007`:

~~~bash
curl -sS \
  http://localhost:7007/api/catalog/entities/by-name/component/default/order-service
~~~

Read the API entity:

~~~bash
curl -sS \
  http://localhost:7007/api/catalog/entities/by-name/api/default/order-api
~~~

Read the Resource:

~~~bash
curl -sS \
  http://localhost:7007/api/catalog/entities/by-name/resource/default/orders-db
~~~

Read the Group owner:

~~~bash
curl -sS \
  http://localhost:7007/api/catalog/entities/by-name/group/default/team-commerce
~~~

The URLs above are examples for a local instance. For a portal with authentication, use the configured authentication mechanism and do not record tokens in shell history or documentation. The Catalog API response may contain `relations`; use these relations to verify owner, system, API, and dependencies.

An expected Component result has equivalent relations:

~~~json
{
  "kind": "Component",
  "metadata": {
    "name": "order-service",
    "namespace": "default"
  },
  "relations": [
    {
      "type": "ownedBy",
      "targetRef": "group:default/team-commerce"
    },
    {
      "type": "partOf",
      "targetRef": "system:default/order-platform"
    },
    {
      "type": "providesApi",
      "targetRef": "api:default/order-api"
    },
    {
      "type": "dependsOn",
      "targetRef": "resource:default/orders-db"
    }
  ]
}
~~~

The JSON illustrates only part of the response. The Catalog may return an additional relation to `order-events` and other metadata; the order of relations should not be used as a verification condition.

## 14. Troubleshooting Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Owner displays Unknown or reference does not resolve | Group is not registered or has wrong namespace/name | Register the Group from the correct source and fix the reference |
| Component does not display API | `providesApis` has wrong ref or API entity is not yet ingested | Check the API entity and entity reference |
| Resource does not appear in Dependencies | Resource is not registered or `dependsOn` has wrong kind/name | Check the Resource descriptor and reference |
| System does not link to Component | `spec.system` has wrong reference or System does not exist yet | Check the System entity and namespace |
| Entity processing error | Malformed YAML, invalid schema field, or invalid annotation | Read the processing error and fix the source descriptor |
| Two entities with the same identifier | Multiple locations/providers declare the same kind/namespace/name | Choose a single source of truth and remove duplicate registration |
| Stale entity not updating | Refresh/discovery has not run or metadata source has not changed | Check location/provider and refresh state |
| API page does not show correct definition | `spec.type`/`definition` mismatch or contract not updated | Check OpenAPI and synchronize with code |

### Ordered Debugging Checklist

1. Confirm whether the descriptor is registered as a location.
2. Check processing status and parser/schema errors.
3. Check `apiVersion`, `kind`, `metadata.name`, `metadata.namespace`.
4. Check all references in `owner`, `system`, `providesApis`, `dependsOn`.
5. Confirm that referenced entities actually exist.
6. Check default namespace and spelling.
7. Check whether providers/discovery overwrite or create duplicates.
8. Refresh and verify via Catalog API/UI.

## 15. Accountable Ownership Metadata

An owner helps users know who can answer questions, handle incidents, or make change decisions. Owner metadata is only valuable when maintained.

### Recommended Rules

- A production Component must have a valid Group or User as its owner.
- Prefer Group for long-lived services.
- A Group must have a profile and members synchronized from a trusted source.
- An API/Resource can have a separate owner if responsibility differs from the Component.
- The owner of a System should be the team with end-to-end accountability.
- When teams change, update metadata via pull request or official synchronization source.
- Periodically review entities without an owner or with an inactive owner.

### Do Not Use Owner to Replace IAM

The following examples are incorrect:

- Assigning an owner to a Group and assuming all Group members automatically have deploy permissions.
- Allowing users to edit `catalog-info.yaml` to grant themselves production permissions.
- Using the `owner` field as the sole condition to grant secret read access.
- Putting credential lists into profiles or annotations.

Use the Backstage permission framework and IAM/RBAC systems to enforce authorization. Catalog owner supports accountability and routing to the responsible team.

## 16. Keeping Catalog Metadata Synchronized with the Java Repository

Metadata quickly becomes outdated if created only once. Placing `catalog-info.yaml` in the same repository as the code enables ownership, API, or dependency changes to be reviewed alongside software changes.

Recommended process:

1. Store `catalog-info.yaml` at the repository root.
2. Require pull requests when changing owner, API, or dependencies.
3. Review metadata changes by the service owner/platform team.
4. Run YAML/schema/reference checks in CI if the organization has a validator.
5. Use Catalog providers/discovery to update entities from the repository.
6. Monitor processing errors and orphan entities.
7. Periodically reconcile API definitions with built/published OpenAPI specs.

If the API contract is generated from source code or build artifacts, clearly define the source of truth and how the Catalog is updated. Avoid hand-editing an OpenAPI copy in the portal and letting the contract in code diverge.

### Metadata vs. Runtime Inventory

The Catalog describes declared state. It does not necessarily reflect every running Pod, instance, or runtime database. If runtime inventory is needed, integrate the Kubernetes plugin, cloud provider, or corresponding observability system; maintain a clear boundary between declared metadata and runtime data.

## 17. Scaling the Model as the System Grows

As the system adds services, it can be expanded with:

- `customer-service` with customer APIs.
- `payment-service` with payment APIs.
- `inventory-service` with its own database or Resource.
- AsyncAPI entities for event contracts.
- Resources for caches, buckets, or queues.
- Domains to group Systems by business domain.
- Child Groups by team or squad if the organization needs them.

Do not create entities for every library or database table if it does not help users understand ownership, dependencies, or operations. The Catalog needs enough detail for search and coordination, while avoiding becoming a noisy replica of the entire infrastructure.

### When to Create a New Component?

Create a Component when a software unit has its own meaningful identity, owner, lifecycle, or release boundary. Do not create a new Component just because a Java package or class is split out.

### When to Create a Resource?

Create a Resource when a resource has ownership, dependencies, or a lifecycle that needs to be looked up. Do not use a Resource to describe a small configuration without independent significance.

### When to Create an API?

Create an API entity when a contract is used by consumers or needs to be discovered, reviewed, and versioned. Do not create an API entity just to store an internal URL without a contract.

## 18. Step-by-Step Hands-on Exercise

### Part A — Prepare the Model

1. Identify the Java `order-service` repository.
2. Identify the owning team and check whether the Group exists in the Catalog.
3. Identify the business System.
4. List the APIs provided by the service.
5. List the Resources the service depends on.
6. Define the namespace and entity naming conventions.

### Part B — Create Descriptors

1. Create or confirm the Group `team-commerce`.
2. Create the System `order-platform`.
3. Create the API `order-api` with an OpenAPI definition.
4. Create the Resource `orders-db`.
5. Create the Resource `order-events`.
6. Create the Component `order-service` and declare owner, system, API, and dependencies.

### Part C — Register in the Catalog

1. Register the Group and System.
2. Register the API and Resources.
3. Register the Component from the Java repository.
4. Wait for the Catalog processor to process them.
5. Open the entity pages and check processing status.

### Part D — Verify Relations

1. Open the Component and verify the owner.
2. Open the Group and verify the Component is owned by it.
3. Open the System and verify the Component belongs to the system.
4. Open the API and verify owner/definition.
5. Open each Resource and verify owner/system.
6. View the relation graph and cross-check references in YAML.
7. Call the Catalog API to inspect relations if needed.

### Part E — Controlled Error Testing

1. Temporarily change the owner reference to a non-existent Group in a practice branch.
2. Observe the processing error and record the message.
3. Restore the correct reference.
4. Try changing `dependsOn` to the wrong kind or wrong namespace.
5. Verify the relation fails to resolve.
6. Restore the descriptor and confirm the Catalog returns to the correct state.

Perform error testing in a development environment or a separate branch. Do not corrupt production metadata or delete a Group used by multiple services.

## 19. Acceptance Checklist Table

| Item | Passing Criteria |
| --- | --- |
| Group | `team-commerce` exists and has appropriate profile/owner |
| System | `order-platform` exists and has a valid owner |
| Component | `order-service` is successfully ingested by the Catalog |
| API | `order-api` exists, with OpenAPI definition and owner |
| Database Resource | `orders-db` exists, type `database` |
| Event Resource | `order-events` exists, type `kafka-topic` |
| Ownership | Component/API/Resource point to the correct Group |
| System relation | Component and Resources are linked to the correct System |
| API relation | Component has `providesApi` to `order-api` |
| Dependency relation | Component has `dependsOn` to the two Resources |
| Traceability | Descriptors have a clear source repository |
| Security | No secrets or credentials in metadata |
| Maintainability | Owner and metadata update process are defined |

### Evidence to Save

- Reviewed YAML descriptors.
- Registered source URLs/locations.
- Catalog processing status.
- Screenshots or links to the Component, API, Resource, and Group pages.
- Catalog API response or relation graph.
- Reference error test and recovery results.
- Person/team responsible for maintaining metadata.

## 20. Common Design Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Not declaring an owner | Unknown responsible team | Use a valid Group/User reference |
| Owner pointing to a non-existent Group | Ownership relation does not resolve | Register the Group first or sync directory |
| Using free-text team name instead of entity reference | Catalog does not create ownership relation | Use `group:namespace/name` |
| Assuming owner grants deploy permission | Confuses accountability with authorization | Use IAM/RBAC/permission framework |
| Not linking API to Component | Users do not know which service provides which API | Declare `providesApis`/`consumesApis` |
| Declaring dependencies in plain text description | Does not create queryable relations | Use `dependsOn` with entity references |
| Putting secrets in annotations | Leaks credentials via the Catalog | Store only non-sensitive metadata/references |
| Creating duplicate entities from multiple locations | Duplicates/conflicts and unclear source of truth | Designate a single authoritative owner/source |
| Metadata not updated alongside code | Portal becomes inaccurate | Review descriptors with pull requests and CI |
| Creating too many granular entities | Catalog is hard to search and maintain | Model only units with meaningful ownership/dependency |

## 21. Expected Outcomes

The hands-on exercise is complete when learners can open the Backstage Catalog and navigate from the Java `order-service` to:

- The responsible Group `team-commerce`.
- The System `order-platform` containing the service.
- The API `order-api` with its OpenAPI contract.
- The Resources `orders-db` and `order-events` on which the service depends.

Learners must also be able to explain which relation is inferred from each YAML field, why owner does not replace IAM, and how to handle cases where an entity reference does not exist.

The Software Catalog is valuable when metadata accurately reflects software, contracts, resources, and organizational responsibilities. A clear Component/API/Resource model helps developers discover services, understand dependencies, and find the right owners; registering descriptors, verifying relations, and maintaining reviewed metadata sources turn the Catalog into a reliable operational map for the developer portal.
