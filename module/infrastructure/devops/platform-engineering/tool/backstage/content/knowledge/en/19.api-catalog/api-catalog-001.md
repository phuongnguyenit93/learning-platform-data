# Modeling the API Entity and Required Metadata

## Lesson Objectives

After this lesson, you will be able to:

- Explain the role of the API entity in the Software Catalog and distinguish it from the Component that provides the API.
- Declare an API entity with properly structured `apiVersion`, `kind`, `metadata`, and `spec`.
- Choose appropriate `spec.type`, `lifecycle`, `owner`, `system`, and `definition` values.
- Organize metadata including `name`, `title`, `description`, `tags`, `labels`, `annotations`, and `links`.
- Store the API definition inline within the descriptor or reference an external OpenAPI/AsyncAPI file.
- Link an API with Components that provide or consume it using `providesApis` and `consumesApis`.
- Inspect relations, ingestion sources, and API entity quality in the DEVOPS_BACKSTAGE portal.

## 1. The API Entity in the Software Catalog

The Software Catalog does more than store a list of repositories or services. The Catalog also models the interfaces that Components expose for other systems to use. In Backstage, such an interface is described using an entity with kind `API`.

An API entity represents **the contract of an API**: its format, contract version, lifecycle state, owning group, related system, and definition content. The contract can use OpenAPI, AsyncAPI, GraphQL, Protocol Buffers/gRPC, or another format defined by organizational convention.

An API entity helps developers answer key questions:

- What does this API do and what standard describes it?
- Which group is responsible for maintaining the API?
- Which System does the API belong to?
- Which Component provides the API and which Components are consuming it?
- What is the current contract version and base endpoint?
- Is the API in experimental, production, or deprecated stage?

An API entity is a contract description in the Catalog. It does not create HTTP endpoints, deploy a service, issue API keys, or replace an API Gateway. Those responsibilities still belong to the service runtime, gateway, identity provider, and corresponding infrastructure.

### 1.1. Distinguishing an API Entity from a Component

These two entities are related but represent different concepts:

| Entity | Description | Example |
| --- | --- | --- |
| Component | A unit of software that is built, deployed, or operated. | orders-service, checkout-service. |
| API | A communication contract that a Component exposes or consumes. | orders-api, inventory-events. |

A Component can provide multiple APIs. Another Component can consume multiple APIs. A single API can also be used by multiple Components. Separating these entities allows the Catalog to represent relationships between services without embedding entire contracts inside Component metadata.

```mermaid
flowchart LR
    A[Component: orders-service] -->|providesApi| B[API: orders-api]
    C[Component: checkout-service] -->|consumesApi| B
    D[Component: fulfillment-service] -->|consumesApi| B
    B -->|partOf| E[System: commerce-platform]
```

### 1.2. An API Entity Is Not an API Implementation

An API definition may contain paths, operations, messages, schemas, server URLs, or services/methods within the contract. This content helps developers understand how to integrate and allows UIs/plugins to render documentation.

The Catalog does not verify that endpoints are running, check that every operation is callable, or guarantee that the runtime complies with the contract. To verify the runtime, you must combine health checks, contract tests, API gateways, monitoring, or specialized tools.

## 2. Standard Structure of an API Entity

An API entity uses the common Software Catalog envelope:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API

metadata:
  name: orders-api
  description: HTTP API contract for order operations.

spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-orders
  system: commerce-platform
  definition: |
    openapi: 3.0.3
    info:
      title: Orders API
      version: 1.4.0
    servers:
      - url: https://api.acme.example.com/orders/v1
    paths: {}
```

Root fields:

| Field | Required? | Meaning |
| --- | --- | --- |
| apiVersion | Yes | Catalog descriptor version. For the standard API kind, use backstage.io/v1alpha1. |
| kind | Yes | Must be API. |
| metadata | Yes | Identification and descriptive information for the API. |
| spec | Yes | Properties specific to the API entity. |

For kind API, the primary fields under `spec`:

| Field | Required? | Meaning |
| --- | --- | --- |
| type | Yes | Contract format, e.g., openapi, asyncapi, graphql, grpc. |
| lifecycle | Yes | Lifecycle state of the API. |
| owner | Yes | Group or User responsible for the API. |
| system | No | System to which the API belongs. |
| definition | Yes | Contract content corresponding to type. |

`spec.type`, `spec.lifecycle`, `spec.owner`, and `spec.definition` are required for an API entity to be complete and meaningful. `spec.system` is useful when an organization models APIs under larger products or systems.

## 3. Declaring Metadata

Metadata helps users identify, search, categorize, and access information related to an API. `metadata.name` is the machine identifier used in entity references; the remaining fields add display and integration context.

### 3.1. name and namespace

`metadata.name` is the identifier of the API entity. The name must be stable, unique within the same kind and namespace, and case-insensitive. By default rules, names are 1 to 63 characters long and use letters, digits, hyphens, dots, or underscores according to Catalog rules.

Example:

```yaml
metadata:
  name: orders-api
```

`metadata.namespace` is optional. If omitted, the entity belongs to the `default` namespace. When an organization has multiple teams or environments that might collide in naming, namespaces help avoid conflicts:

```yaml
metadata:
  namespace: commerce
  name: orders-api
```

The full entity reference in this example is `api:commerce/orders-api`. If the namespace is `default`, the shorthand `orders-api` can be used in many descriptors.

### 3.2. title and description

`metadata.title` is a human-friendly display name that can include spaces and special characters. `metadata.description` is a short summary of the API's purpose.

```yaml
metadata:
  name: orders-api
  title: Orders API
  description: >
    Provides operations to create, query, and update orders
    for applications in the Commerce Platform.
```

Write descriptions so consumers understand what business domain the API serves. Avoid generic descriptions like `REST API`, as they do not explain what problem the API solves.

### 3.3. tags

`metadata.tags` is a list of strings that helps categorize and search for entities:

```yaml
metadata:
  tags:
    - commerce
    - orders
    - rest
    - openapi
```

Tags are not a mandatory taxonomy in Backstage. DEVOPS_BACKSTAGE should standardize naming conventions across teams—for example, using `rest` instead of mixing `REST`, `rest-api`, and `http-api` when they express the same concept.

### 3.4. labels

`metadata.labels` are key/value pairs suitable for classification data that needs filtering by a specific value:

```yaml
metadata:
  labels:
    acme.io/business-domain: commerce
    acme.io/exposure: internal
```

Unlike tags, which are keyword lists, labels have keys and values. Use an organization-managed domain prefix to avoid key collisions with plugins or other teams.

### 3.5. annotations

`metadata.annotations` stores non-identifying metadata strings, commonly used to link an entity with external systems:

```yaml
metadata:
  annotations:
    acme.io/api-review: quarterly
    acme.io/contract-repository: https://github.com/acme/api-contracts
```

Annotations are suited for integration information, system paths, or reference keys. Only use the `backstage.io/` prefix for annotations defined by Backstage; organization-specific annotations should use your own domain.

Do not put tokens, passwords, private keys, or credentials into annotations. Entity metadata can be read by many users and plugins in the portal.

### 3.6. links

`metadata.links` contains external links useful to readers:

```yaml
metadata:
  links:
    - url: https://docs.acme.example.com/orders-api
      title: Integration Documentation
      icon: docs
      type: documentation
    - url: https://status.acme.example.com
      title: Service Status
      icon: dashboard
      type: monitoring
```

Each link requires `url`; `title`, `icon`, and `type` are optional. Links provide navigation and context. If a standard Backstage annotation exists for a specific purpose, prefer the annotation rather than creating a duplicate link with the same meaning.

## 4. Modeling Fields in spec

### 4.1. spec.type — Contract Format

`spec.type` indicates the format followed by `spec.definition`. Backstage accepts string values and allows organizations to build their own taxonomy. Common values include:

| Type | Format | Use Case |
| --- | --- | --- |
| openapi | OpenAPI 2 or 3, YAML or JSON | HTTP/REST API. |
| asyncapi | AsyncAPI 2 or 3 | Event-driven API, message channels, and event contracts. |
| graphql | GraphQL schema | GraphQL query API. |
| grpc | Protocol Buffers | Service and message contracts for gRPC. |

Some Backstage plugins or widgets recognize `openapi` to display the API definition using the corresponding viewer. For custom types, the Catalog can still store the entity, but specialized UI rendering requires a plugin that understands that type.

Do not use `spec.type` as a substitute for framework names or deployment environments. Details like `spring-boot`, `kubernetes`, or `internal` belong in `tags` or `labels`.

### 4.2. spec.lifecycle — API Lifecycle

`spec.lifecycle` indicates what stage the API is currently in:

| Common Value | Meaning |
| --- | --- |
| experimental | Experimental API, without the same stability guarantees as a production API. |
| production | API that is operated and actively maintained. |
| deprecated | API at the end of its lifecycle and subject to future removal. |

The Catalog accepts string lifecycle values. Organizations can extend the taxonomy, but must standardize it across teams. Do not use `lifecycle` as a substitute for contract version: `production` does not mean the API is version `1.0`.

When an API is replaced, clearly document the sunset timeline and migration guide in the description or linked documentation. Also update `lifecycle` and the contract so consumers are aware of its status.

### 4.3. spec.owner — Responsible Group

`spec.owner` is an entity reference to the Group or User ultimately responsible for the API:

```yaml
spec:
  owner: group:default/team-orders
```

The owner is the point of contact for incident handling, contract changes, consumer support, and maintaining API quality. Point to a `Group` rather than an individual if the API is maintained by a team.

The Catalog creates an `ownedBy` relation from the API to the owner and a reverse `ownerOf` relation. Owner information primarily displays accountability in Backstage; it does not grant permission to call the API, replace runtime authorization, or replace repository permissions.

### 4.4. spec.system — Grouping APIs into a System

`spec.system` is an entity reference to the System to which the API belongs:

```yaml
spec:
  system: commerce-platform
```

A System groups related Components and APIs into a larger product or system. When `spec.system` is declared, the Catalog creates a `partOf` relation from the API to the System and a reverse `hasPart` relation.

Only declare a System if that System entity exists in the Catalog. Use the full entity reference if the API and System are in different namespaces.

### 4.5. spec.definition — API Contract

`spec.definition` contains the API definition content and is a required field. The content must match `spec.type`.

For OpenAPI 3, `definition` typically includes:

- `openapi`: OpenAPI version.
- `info`: title, contract version, and description.
- `servers`: base URLs of the API.
- `paths`: paths and operations.
- `components`: schemas, security schemes, and reusable components.

Condensed example:

```yaml
spec:
  type: openapi
  definition: |
    openapi: 3.0.3
    info:
      title: Orders API
      version: 1.4.0
    servers:
      - url: https://api.acme.example.com/orders/v1
    paths:
      /orders:
        get:
          operationId: listOrders
          summary: List orders
          responses:
            '200':
              description: List of orders
```

Set the base URL directly inside `definition`. For OpenAPI 3, use `servers`; for OpenAPI 2, use `host`, `basePath`, and `schemes`; for AsyncAPI, use `servers`. If the base URL is missing, some widgets such as the OpenAPI viewer may fall back to the Backstage instance URL, causing API try-out examples to target the wrong destination.

## 5. Inline API Definition vs. File Reference

There are two common ways to provide `definition` for an API entity.

### 5.1. Embedding definition Inside the Descriptor

For short contracts or when a self-contained file is needed, you can use a block scalar:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: inventory-api
  description: Inventory lookup API.
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-inventory
  definition: |
    openapi: 3.0.3
    info:
      title: Inventory API
      version: 2.1.0
    servers:
      - url: https://api.acme.example.com/inventory/v2
    paths:
      /items/{itemId}:
        get:
          operationId: getInventoryItem
          parameters:
            - name: itemId
              in: path
              required: true
              schema:
                type: string
          responses:
            '200':
              description: Inventory details
```

The advantage is that the entire entity is easy to read in a single file. The drawback is that the descriptor can become long and hard to reuse when multiple tools need the same contract.

### 5.2. Using $text to Reference an OpenAPI File

For large contracts, store the API definition in a separate file in the repository:

```text
orders-api/
├── api-info.yaml
├── catalog-info.yaml
└── openapi.yaml
```

In `api-info.yaml`, use `$text`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: orders-api
  title: Orders API
  description: HTTP API contract for order operations.
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-orders
  system: commerce-platform
  definition:
    $text: ./openapi.yaml
```

The Catalog reads the content of `openapi.yaml` and embeds it as a string in `spec.definition`. Relative paths are resolved from the directory containing the descriptor with the placeholder—in this example, the directory containing `api-info.yaml`.

The descriptor format supports three substitution placeholders:

| Placeholder | File Content Handling | Use Case |
| --- | --- | --- |
| $text | Reads content as plain text and embeds it as a string. | API definitions requiring a string, such as OpenAPI or GraphQL schema. |
| $json | Parses a JSON file into an object. | Metadata or JSON structures that need to be embedded as an object. |
| $yaml | Parses a YAML file into an object. | YAML data that needs to be embedded as an object. |

For `spec.definition`, `$text` is normally used because this field holds the definition as a string.

### 5.3. Referencing a File from an External URL

You can also reference a definition from a URL:

```yaml
spec:
  type: openapi
  definition:
    $text: https://contracts.acme.example.com/openapi/orders.yaml
```

If the URL is outside default integration sources like GitHub, the backend may require declaring the host in `backend.reading.allow`:

```yaml
backend:
  reading:
    allow:
      - host: contracts.acme.example.com
        paths:
          - /openapi/
```

Limit hosts and paths to only what is necessary. Do not open the allowlist too broadly or allow descriptors to arbitrarily load content from user-controlled URLs. The backend must only read from trusted sources to avoid SSRF risks and contract tampering outside the review process.

### 5.4. Managing the API Contract Version

In the standard API entity, the contract version typically lives inside `definition`, such as `info.version` in OpenAPI. `spec.type`, `spec.lifecycle`, and `metadata.name` serve different purposes:

| Field | Meaning |
| --- | --- |
| metadata.name | API entity identifier in the Catalog. |
| spec.type | Contract format. |
| spec.lifecycle | Lifecycle state of the API. |
| info.version in OpenAPI | Version of the described API contract. |

The standard API kind does not define a generic `spec.version` field. If your organization needs multiple API versions to coexist and be referenced independently, standardize a convention for separate entities—such as `orders-api-v1` and `orders-api-v2`—or follow your API platform's versioning convention. Do not add a custom `spec.version` field expecting all Backstage plugins to understand it.

## 6. Linking an API Entity with Components

An API entity has an owner and may belong to a System, but the Catalog also needs to know which Components provide or consume that API.

### 6.1. Component Providing an API with providesApis

In the Component descriptor of the service providing the API:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-service
  description: Backend service managing orders.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-orders
  system: commerce-platform
  providesApis:
    - api:default/orders-api
```

`spec.providesApis` is a list of entity references to the APIs provided by the Component. The Catalog creates the relations:

- `providesApi`: from the Component to the API.
- `apiProvidedBy`: from the API to the Component.

### 6.2. Component Consuming an API with consumesApis

In the Component descriptor of the service using the API:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
  description: Service orchestrating the checkout flow.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-checkout
  system: commerce-platform
  consumesApis:
    - api:default/orders-api
```

`spec.consumesApis` describes the APIs that the Component depends on to perform its function. The Catalog creates the relations:

- `consumesApi`: from the Component to the API.
- `apiConsumedBy`: from the API to the Component.

These are descriptive relations in the Catalog; they do not configure network routes, service discovery, or API call permissions. Runtime still requires proper DNS, gateway, authentication, and authorization.

### 6.3. Relationships Between API, Component, and System

With the descriptors above, the Catalog forms a graph:

```mermaid
flowchart TD
    API[API: orders-api] -->|ownedBy| O[Group: team-orders]
    API -->|partOf| S[System: commerce-platform]
    ORD[Component: orders-service] -->|providesApi| API
    CHECK[Component: checkout-service] -->|consumesApi| API
```

When reading relations from the API entity, you will see `ownedBy`, `partOf`, `apiProvidedBy`, and `apiConsumedBy`. Relations are inferred by Catalog processors and attached to the entity; do not declare the `relations` field directly in YAML descriptors.

## 7. Complete Example for DEVOPS_BACKSTAGE

Scenario: DEVOPS_BACKSTAGE manages an API for order operations. Team Orders is responsible for the contract, Orders Service implements the API, and Checkout Service consumes the API to create orders.

### 7.1. API Descriptor — api-info.yaml

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: orders-api
  title: Orders API
  description: >
    API for creating and querying orders in the Commerce Platform.
  tags:
    - commerce
    - orders
    - rest
    - openapi
  labels:
    acme.io/exposure: internal
  annotations:
    acme.io/contract-review: quarterly
  links:
    - url: https://docs.acme.example.com/orders-api
      title: Integration Guide
      icon: docs
      type: documentation
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-orders
  system: commerce-platform
  definition:
    $text: ./openapi.yaml
```

### 7.2. API Definition — openapi.yaml

```yaml
openapi: 3.0.3
info:
  title: Orders API
  version: 1.4.0
  description: HTTP API contract for order operations.
servers:
  - url: https://api.acme.example.com/orders/v1
paths:
  /orders:
    get:
      operationId: listOrders
      summary: List orders
      responses:
        '200':
          description: Returns a list of orders.
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/Order'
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
          description: Order created.
        '400':
          description: Invalid request payload.
components:
  schemas:
    Order:
      type: object
      required:
        - id
        - status
      properties:
        id:
          type: string
        status:
          type: string
          enum:
            - pending
            - confirmed
            - cancelled
    CreateOrderRequest:
      type: object
      required:
        - customerId
      properties:
        customerId:
          type: string
```

`info.version: 1.4.0` is the OpenAPI contract version. The base URL is in `servers`, and `spec.type: openapi` tells the Catalog how to interpret `definition`.

### 7.3. Provider Component — catalog-info.yaml

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-service
  title: Orders Service
  description: Backend service managing the order lifecycle.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-orders
  system: commerce-platform
  providesApis:
    - api:default/orders-api
```

### 7.4. Consumer Component — checkout-info.yaml

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
  title: Checkout Service
  description: Orchestrates the checkout flow and creates orders.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-checkout
  system: commerce-platform
  consumesApis:
    - api:default/orders-api
```

### 7.5. Registering the Descriptors in the Catalog

If files are stored separately, ensure the Catalog ingests both the API descriptor and the Component descriptors. Example location configuration pointing to files in repositories:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/orders-api/blob/main/api-info.yaml
    - type: url
      target: https://github.com/acme/orders-api/blob/main/catalog-info.yaml
    - type: url
      target: https://github.com/acme/checkout-service/blob/main/catalog-info.yaml
```

The paths and location types must match the SCM integration configured in the backend. If your organization uses a discovery provider or registers Locations through the Catalog UI, verify that all corresponding descriptors are discovered.

Once ingested successfully:

1. Search for `orders-api` with kind `API` in the Catalog.
2. Open the entity and inspect `type`, `lifecycle`, `owner`, `system`, and `definition`.
3. Verify that Orders Service appears in the list of Components providing the API.
4. Verify that Checkout Service appears in the list of Components consuming the API.
5. Open the definition and confirm the OpenAPI viewer reads the contract and base URL properly.

## 8. Verifying the API Entity via the Catalog

### 8.1. Verifying in the UI

In Backstage:

1. Open the Software Catalog.
2. Filter by kind `API` or search for `orders-api`.
3. Check `title` and `description` to confirm it is the right API.
4. Check `owner` and `System`.
5. Open the API definition and confirm the type/viewer.
6. Check relations to providing and consuming Components.

If the API entity does not appear, verify that the descriptor source is registered and that the Catalog has ingested the file.

### 8.2. Verifying via the Catalog API

The Catalog API provides an endpoint to query entities by filter. Local example:

```bash
curl -G \
  -H "Authorization: Bearer <BACKSTAGE_TOKEN>" \
  --data-urlencode "filter=kind=API,metadata.name=orders-api" \
  http://localhost:7007/api/catalog/entities/by-query
```

The endpoint returns the entity after processing and stitching, not just the raw YAML. In the response, check:

- `kind` is `API`.
- `metadata.name` and `metadata.namespace` are accurate.
- `spec.type`, `spec.lifecycle`, `spec.owner`, `spec.system`, and `spec.definition` are accurate.
- `relations` contains the relations inferred by the Catalog.

For the Catalog REST API endpoint, the actual path depends on `backend.baseUrl` and your backend deployment. The Bearer token must be a valid Backstage token if the endpoint requires authentication.

### 8.3. Checking Relations

Example excerpt of a relations response:

```json
{
  "relations": [
    {
      "type": "ownedBy",
      "targetRef": "group:default/team-orders"
    },
    {
      "type": "partOf",
      "targetRef": "system:default/commerce-platform"
    },
    {
      "type": "apiProvidedBy",
      "targetRef": "component:default/orders-service"
    },
    {
      "type": "apiConsumedBy",
      "targetRef": "component:default/checkout-service"
    }
  ]
}
```

This is an illustrative example of the relation structure. Actual results depend on ingested entities, entity references, and enabled processors. Current Catalog responses use `targetRef` as the target entity reference.

## 9. Governance Principles for Metadata and API Contracts

### 9.1. Choose an Owner Capable of Maintaining the API

The owner should be the team responsible for reviewing contracts, handling breaking changes, supporting consumers, and maintaining API quality. Do not assign a team just because they manage the repository if responsibility for the API belongs to another team.

`spec.owner` is ownership information for the Catalog. Permission to invoke the API must still be authenticated and authorized at the gateway/service.

### 9.2. Maintain a Consistent type and lifecycle Taxonomy

Establish shared conventions for:

- `spec.type`: `openapi`, `asyncapi`, `graphql`, `grpc`, and custom types if needed.
- `spec.lifecycle`: `experimental`, `production`, `deprecated`.
- `metadata.tags`: business domain, protocol, exposure level, or technology stack.
- `metadata.labels`: key/value attributes for filtering or internal conventions.

Avoid letting each team invent multiple variations of the same type or lifecycle. A stable taxonomy ensures search, reporting, and plugins behave consistently.

### 9.3. Keep the Contract Synchronized with the Runtime

The API definition must be updated alongside service changes. Best practices:

- Review the contract in the same pull request that changes endpoints.
- Run OpenAPI/AsyncAPI linting or schema validation in CI.
- Check backward compatibility before merging.
- Define breaking changes and a versioning policy.
- Update `lifecycle` when an API transitions to `deprecated`.
- Notify consumers and provide a migration guide.

Successful Catalog ingestion only confirms the descriptor was processed. It does not replace contract linting, compatibility tests, or runtime verification.

### 9.4. Do Not Publish Sensitive Data

API entities and definitions can be read by many portal users. Never store in them:

- API keys, access tokens, passwords, or private keys.
- Real `Authorization` headers.
- Personal data or sensitive production examples.
- Internal URLs not intended for users accessing the Catalog.

Only publish server URLs, schemas, examples, and annotations aligned with your organization's visibility policy. Real API protection still resides at the gateway and service layers.

## 10. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| API entity does not appear in Catalog | Descriptor file is not registered or Catalog ingestion failed. | Check Location/provider, processing status, and backend logs. |
| Catalog rejects the entity | Missing apiVersion, kind, metadata.name, or required spec fields. | Add the proper envelope and type, lifecycle, owner, and definition fields. |
| API entity has a type but no suitable viewer | spec.type is not supported by plugins/UI. | Standardize the type or develop a viewer for the custom format. |
| Definition does not render | Definition is empty, malformed, or does not match spec.type. | Check the contract file, YAML/JSON syntax, and corresponding schema. |
| OpenAPI viewer calls the wrong Backstage URL | Definition is missing servers or server URL is incorrect. | Declare the correct base URL in OpenAPI servers. |
| $text cannot read file | Wrong relative path or file is not in the expected source location. | Compute the path from the directory of the descriptor containing the placeholder and check the file in the repository. |
| $text from external host is denied | Host is not in backend.reading.allow or integration config. | Add an allow entry scoped to the exact host/path and verify read permissions. |
| Owner creates no relation | Group/User does not exist or entity reference has wrong namespace. | Check the owner entity and use a full entity reference. |
| System is not displayed | System entity has not been ingested or reference does not match. | Register the System and verify spec.system. |
| API has no providing Component | Component is missing spec.providesApis or reference is wrong. | Add the correct API entity reference to the Component descriptor. |
| API has no consumers | Consuming Component has not declared spec.consumesApis. | Update the consumer descriptor and ensure the entity is ingested. |
| Relation displays wrong namespace | Used a short reference while the entity is in another namespace. | Use the `api:<namespace>/<name>` form. |
| Duplicate API in Catalog | Two API entities share the same name in one namespace. | Choose stable names/namespaces and resolve duplicate ingestion sources. |
| OpenAPI changed but Catalog still shows old version | Location has not refreshed or ingestion source is not updated. | Check source URL, refresh processing, and CI contract publishing. |
| API marked production but not ready | Lifecycle is only metadata declared by the owner. | Verify through monitoring, tests, and release processes; update lifecycle if needed. |

## 11. Practice Lab: Modeling the Orders API

### Problem Statement

DEVOPS_BACKSTAGE needs to onboard the Orders API into the Software Catalog. The API is implemented by `orders-service`, belongs to System `commerce-platform`, is maintained by `team-orders`, and is consumed by `checkout-service`.

Create the API entity, metadata, OpenAPI definition, and links between the Components and the API.

### Step 1. Create the API Descriptor

- Use `apiVersion: backstage.io/v1alpha1` and `kind: API`.
- Set `metadata.name: orders-api`.
- Write clear `title`, `description`, and `tags`.
- Choose `spec.type: openapi`.
- Set `lifecycle`, `owner`, and `system`.
- Put the definition in `openapi.yaml` and reference it with `$text`.

### Step 2. Create the OpenAPI Definition

- Declare the OpenAPI version.
- Declare `info.title` and `info.version`.
- Set the base URL in `servers`.
- Define at least one path, operation, and response.
- Use schema components to reuse data structures.

### Step 3. Link the Providing Component

In the descriptor for `orders-service`, declare:

```yaml
spec:
  providesApis:
    - api:default/orders-api
```

### Step 4. Link the Consuming Component

In the descriptor for `checkout-service`, declare:

```yaml
spec:
  consumesApis:
    - api:default/orders-api
```

### Step 5. Register and Inspect in the Catalog

- Register both the API descriptor and the Component descriptors.
- Find the API entity in the Catalog.
- Verify the definition and base URL.
- Check owner, System, and relations.
- Confirm `orders-service` provides and `checkout-service` consumes the API.

### Completion Criteria

- [ ] API entity has the correct `apiVersion` and `kind`.
- [ ] Metadata has appropriate `name`, `description`, and `tags`.
- [ ] `spec.type`, `lifecycle`, `owner`, and `definition` are declared.
- [ ] Definition is valid OpenAPI format and includes a base URL.
- [ ] `$text` references the correct file in the repository.
- [ ] Provider Component declares `providesApis`.
- [ ] Consumer Component declares `consumesApis`.
- [ ] Catalog generates owner, system, provider, and consumer relations.
- [ ] No credentials or sensitive data are present in the definition.

### Self-Check Questions

**1. What does an API entity represent?**

It describes the communication contract of an API, including definition format, owner, lifecycle, and related metadata.

**2. How does an API entity differ from a Component?**

A Component describes software that is deployed or operated; an API describes an interface that a Component exposes or uses.

**3. Which spec fields are required for the standard API kind?**

`type`, `lifecycle`, `owner`, and `definition`; additionally, the envelope requires `apiVersion`, `kind`, and `metadata`.

**4. Why should servers be declared in OpenAPI?**

So the viewer knows the actual base URL of the API. If missing, some tools may fall back to the Backstage instance URL.

**5. When should $text be used instead of embedding the definition?**

When the contract is large or managed as a separate file in the repository. `$text` reads the file and embeds its content as a string in `spec.definition`.

**6. What relations do providesApis and consumesApis create?**

The providing Component gets `providesApi` and the API gets `apiProvidedBy`; the consuming Component gets `consumesApi` and the API gets `apiConsumedBy`.

**7. Does spec.owner grant permission to call the API?**

No. Owner only describes responsibility in the Catalog. Runtime authentication and authorization must still be configured at the gateway/service.

## References

- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/): API entity structure, metadata, spec.type, lifecycle, owner, system, definition, and substitutions.
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/): providesApi, apiProvidedBy, consumesApi, apiConsumedBy, ownedBy, and partOf relations.
- [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/): REST API for querying processed entities in the Catalog.
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/): registering and configuring Catalog ingestion sources.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): OpenAPI structure, info, servers, paths, and schemas.
- [AsyncAPI Specification](https://www.asyncapi.com/docs/reference/specification/latest): contract structure for message-driven APIs.

## Conclusion

The API entity enables DEVOPS_BACKSTAGE to model communication contracts as assets with clear owners, lifecycles, formats, and relationships in the Software Catalog. `spec.type` defines the format, `spec.definition` holds the contract, and metadata describes and classifies the API. `providesApis` and `consumesApis` connect the API to the Components that provide and consume it. When descriptors are ingested and definitions are maintained alongside source code, developers can discover APIs, identify responsible teams, and understand dependencies across services directly within the portal.
