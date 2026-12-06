# Representing Provided or Consumed APIs

## 1. APIs in the Backstage System Model

In the **DEVOPS_BACKSTAGE** module, the Software Catalog describes software pieces, owning teams, systems, and relationships between them so developers can explore architecture from a developer portal. A system may comprise multiple services; services communicate over REST, GraphQL, gRPC, or messages/events. If the Catalog only records repository names and owners, readers still do not know which service provides which contract and which services depend on that contract.

Backstage represents software interfaces using entities of **kind `API`**. An API entity describes the communication contract, format, and ownership/lifecycle information of an API. A Component or System can declare which APIs it provides and which APIs it consumes. From there, the Catalog generates relations allowing users to trace paths between implementations and contracts.

Three concepts to separate:

- **API entity:** describes the contract and metadata of an interface, such as OpenAPI, AsyncAPI, GraphQL, or gRPC.
- **Component entity:** describes a unit of software such as a backend service, website, or library.
- **Provides/consumes relations:** indicate which component or system provides or depends on which API entity.

An API entity is not a runtime service, API gateway, or endpoint proxy. It enables the Catalog to store and display contracts along with relationships; actual request execution remains handled by applications, gateways, or real infrastructure.

## 2. How Does an API Entity Describe a Contract?

An API entity uses `apiVersion: backstage.io/v1alpha1` and `kind: API`. Core fields reside in `spec`:

| Field | Required? | Meaning |
| --- | --- | --- |
| `spec.type` | Yes | Format of the API definition, e.g., `openapi`, `asyncapi`, `graphql`, `grpc` |
| `spec.lifecycle` | Yes | Lifecycle state, e.g., `experimental`, `production`, `deprecated` |
| `spec.owner` | Yes | EntityRef of the team/person responsible for the API |
| `spec.system` | No | System to which the API belongs |
| `spec.definition` | Yes | Contract content in the format indicated by `spec.type` |

Example OpenAPI API:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payment-api
  namespace: payments
  description: Contract for payment operations
  tags:
    - payments
    - rest
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-payments
  system: system:payments/payment-platform
  definition: |
    openapi: 3.0.3
    info:
      title: Payment API
      version: 1.0.0
      description: API for creating and querying payment transactions
    servers:
      - url: https://api.example.com/payments
    paths:
      /transactions:
        post:
          summary: Create a payment transaction
          responses:
            '201':
              description: Transaction created
            '400':
              description: Invalid request data
      /transactions/{transactionId}:
        get:
          summary: Query a transaction
          parameters:
            - name: transactionId
              in: path
              required: true
              schema:
                type: string
          responses:
            '200':
              description: Transaction details
            '404':
              description: Transaction not found
~~~

In this example:

- `metadata.name` and `metadata.namespace` identify the API entity in the Catalog.
- `spec.type: openapi` states that `definition` is an OpenAPI contract.
- `spec.lifecycle` states that the API is in production.
- `spec.owner` identifies the responsible team; `spec.system` places the API in the payment system.
- `spec.definition` holds endpoint descriptions, methods, requests/responses, and the server base URL.

With OpenAPI 3.x, the base URL is typically described in `servers`; with Swagger/OpenAPI 2.0, use `host`, `basePath`, and `schemes`. With AsyncAPI, declare servers following AsyncAPI structure. A contract lacking a server address may cause some UIs or tools to fall back to the Backstage base URL, so declare endpoints matching the real API.

### 2.1. Common API Types

| `spec.type` | Described Contract | Usage Example |
| --- | --- | --- |
| `openapi` | HTTP API per OpenAPI 2/3 | REST service |
| `asyncapi` | Asynchronous communication per AsyncAPI | Kafka, AMQP, event-driven API |
| `graphql` | GraphQL schema | GraphQL server |
| `grpc` | Protocol Buffers used with gRPC | Service-to-service RPC |

The Catalog accepts string values for type, so organizations can establish their own taxonomy. However, UIs and plugins can only provide specialized rendering/features when they understand that format. Standardize type values across the organization so the same kind of contract is not recorded under multiple different names.

### 2.2. Importing Definitions from Separate Files into the Catalog

You do not need to embed an entire OpenAPI or AsyncAPI spec inside `catalog-info.yaml`. Descriptors support `$text`, `$json`, and `$yaml` placeholders. For example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payment-api
  namespace: payments
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-payments
  definition:
    $text: ./spec/openapi.yaml
~~~

In the repository structure:

~~~text
payment-service/
├── catalog-info.yaml
└── spec/
    └── openapi.yaml
~~~

Relative paths are resolved from the location of the `catalog-info.yaml` containing the placeholder. This allows contracts to be reviewed, versioned, and managed alongside source code. If fetching definitions from hosts outside standard integrations, the backend may need hosts/paths declared in `backend.reading.allow`; allow only genuinely trusted sources to restrict the backend from reading arbitrary content.

## 3. Component Declaring Provided APIs

In a Component descriptor, `spec.providesApis` is an array of EntityRefs pointing to API entities provided by the component.

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
  namespace: payments
  description: Backend service processing payment transactions
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
  system: system:payments/payment-platform
  providesApis:
    - payment-api
    - api:shared/refund-api
~~~

Here:

- `payment-service` is the implementation component.
- `payment-api` is an API entity in the same `payments` namespace; `providesApis` defaults the kind to `API` and the namespace to the declaring component's namespace.
- `api:shared/refund-api` references an API entity in namespace `shared`.

Declaring `providesApis` does not contain the OpenAPI contract itself. It only links the Component to the API entity; the contract content resides in `spec.definition` of the API entity.

### 3.1. Relations Generated in the Catalog

When the Catalog processes the entity, common relations generated from `spec.providesApis` are:

- `providesApi`: from Component to API.
- `apiProvidedBy`: inverse direction from API to Component.

~~~mermaid
flowchart LR
    C["Component<br/>payment-service"] -- "providesApi" --> A["API<br/>payment-api"]
    A -- "apiProvidedBy" --> C
~~~

These relations help viewers on a Component page see which contracts the service exposes; from an API page, users can also find the implementation providing that API.

## 4. Component Declaring Consumed APIs

`spec.consumesApis` is an array of EntityRefs pointing to API entities used by the Component. This is how contract-level dependencies are expressed instead of merely writing a service or repository name.

Example Checkout service using Payment API and Customer API:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
  namespace: storefront
  description: Orchestrates the checkout flow
spec:
  type: service
  lifecycle: production
  owner: group:default/team-commerce
  system: system:storefront/commerce-platform
  consumesApis:
    - api:payments/payment-api
    - api:shared/customer-api
~~~

The Catalog generates common relations:

- `consumesApi`: from consuming Component to API.
- `apiConsumedBy`: inverse direction from API to consuming Component.

~~~mermaid
flowchart LR
    C["Component<br/>checkout-service"] -- "consumesApi" --> A["API<br/>payment-api"]
    A -- "apiConsumedBy" --> C
~~~

From the API entity's perspective, the `apiConsumedBy` relation shows which components depend on the contract. This is valuable when preparing a breaking change or retiring an API: the owning team can locate consumers to notify, coordinate migration, and plan deprecation.

## 5. Combining `providesApis` and `consumesApis` in a System

Suppose a commerce platform has:

- `payment-service` providing Payment API.
- `checkout-service` consuming Payment API.
- `refund-service` also consuming Payment API and providing Refund API.
- `customer-service` providing Customer API.

The descriptors can form the model:

~~~mermaid
flowchart LR
    PS["payment-service"] -- "providesApi" --> PA["Payment API"]
    CS["checkout-service"] -- "consumesApi" --> PA
    RS["refund-service"] -- "consumesApi" --> PA
    RS -- "providesApi" --> RA["Refund API"]
    CS -- "consumesApi" --> CA["Customer API"]
    CU["customer-service"] -- "providesApi" --> CA
~~~

This model separates three questions:

1. **What contract exists?** Inspect the API entity and `spec.definition`.
2. **Who provides the contract?** Inspect the Component/System declaring `spec.providesApis`, or the `apiProvidedBy` relation from the API.
3. **Who depends on the contract?** Inspect `spec.consumesApis`, or the `apiConsumedBy` relation from the API.

The relation graph in the Catalog does not prove that actual requests are succeeding, nor does it replace a service mesh, tracing, or runtime dependency monitoring. It reflects metadata declared by teams and processed by the Catalog.

## 6. Distinguishing API Relations from `dependsOn`

`spec.dependsOn` is a general dependency relation between entities; `spec.providesApis` and `spec.consumesApis` specifically describe providing/consuming an API contract.

| Field | Purpose | Example |
| --- | --- | --- |
| `providesApis` | Component/System exposes an API entity | payment-service provides payment-api |
| `consumesApis` | Component/System uses an API entity | checkout-service calls payment-api |
| `dependsOn` | General dependency on a Component, Resource, or other entity | payment-service depends on payment-db |

If a service calls another service's API, `consumesApis` expresses the contract relationship accurately. If a service needs a database, queue, or infrastructure resource, `dependsOn` is more appropriate. Both relation types can appear together on the same Component because they describe different aspects.

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
  namespace: storefront
spec:
  type: service
  lifecycle: production
  owner: group:default/team-commerce
  consumesApis:
    - api:payments/payment-api
  dependsOn:
    - resource:storefront/checkout-db
    - resource:storefront/order-queue
~~~

## 7. Default Namespaces and EntityRefs in API Fields

`providesApis` and `consumesApis` accept EntityRefs. According to descriptor rules:

| Field | Default Kind | Default Namespace |
| --- | --- | --- |
| `spec.providesApis` | `API` | Namespace of the declaring Component/System |
| `spec.consumesApis` | `API` | Namespace of the declaring Component/System |
| `spec.owner` | `Group` or `User` | `default` |
| `spec.system` | `System` | Namespace of the declaring entity |

Example of a Component in namespace `storefront`:

~~~yaml
spec:
  providesApis:
    - checkout-api
  consumesApis:
    - payments/payment-api
    - api:shared/customer-api
~~~

These references are interpreted as follows:

| String | Full EntityRef |
| --- | --- |
| `checkout-api` | `api:storefront/checkout-api` |
| `payments/payment-api` | `api:payments/payment-api` |
| `api:shared/customer-api` | `api:shared/customer-api` |

In an API entity's descriptor, `spec.owner` defaults to namespace `default`, while `spec.system` defaults to the API's namespace. When writing documentation or integrating across multiple namespaces, use full EntityRefs so readers do not have to infer context.

## 8. API Entities Have Their Own Lifecycle

API contracts have their own lifecycle and owner, similar to Components. For example:

| Lifecycle | Practical Meaning |
| --- | --- |
| `experimental` | API under experimentation; contract may change with no stability guarantee |
| `production` | API is maintained and used in production |
| `deprecated` | API is being phased out; consumers need a migration plan |

When an API transitions to `deprecated`, the owning team should update migration documentation, point to a replacement API if available, and review consumers recorded by the Catalog via `apiConsumedBy`. Changing lifecycle in the Catalog does not automatically block traffic or migrate clients; runtime changes must be rolled out in services/gateways and communicated to consumers.

An API entity can be maintained independently of its implementing Component. This is useful when a contract is shared by multiple implementations, when an API outlives a specific service, or when tracking a contract across a backend replacement.

## 9. Ingesting APIs into the Catalog and Verifying Relations

A typical rollout workflow includes:

1. Create a descriptor for the API entity with `spec.type`, `spec.lifecycle`, `spec.owner`, and `spec.definition`.
2. Register the API descriptor or let a Catalog provider discover it from a configured Git source.
3. Update the providing Component's descriptor with `spec.providesApis`.
4. Update consuming Components' descriptors with `spec.consumesApis`.
5. Wait for the Catalog to ingest, process, and stitch entities/relations.
6. Open the API and Component pages in the portal to verify definitions and bidirectional relations.

Example repository structure:

~~~text
payment-service/
├── catalog-info.yaml
├── api/
│   ├── catalog-info.yaml
│   └── openapi.yaml
└── src/
~~~

Here the component's `catalog-info.yaml` declares `providesApis`; the file in `api/` describes the API entity and references `openapi.yaml`. When using multiple descriptors, ensure Catalog locations or providers discover all required files.

### 9.1. Verifying in the UI

The API entity page should show:

- Contract name and description.
- API format and lifecycle.
- Owner and system.
- Contract contents if the UI has an appropriate viewer/plugin.
- Component/System providing the API.
- Components/Systems consuming the API.

The Component page should display provided and consumed APIs along with related entities. Exact UI depends on frontend plugins and the Backstage version.

### 9.2. Verifying via the Catalog API

The Catalog API returns entities after ingestion, processing, and stitching. You can query entities by filter or fetch a known set of EntityRefs using the batch endpoint:

~~~http
POST /api/catalog/entities/by-refs
Content-Type: application/json

{
  "entityRefs": [
    "api:payments/payment-api",
    "component:payments/payment-service",
    "component:storefront/checkout-service"
  ],
  "fields": [
    "kind",
    "metadata.name",
    "metadata.namespace",
    "spec",
    "relations"
  ]
}
~~~

In the response, verify:

- The API entity has the expected `spec.definition` and `spec.type`.
- The providing Component has a `providesApi` relation pointing to the API.
- The consuming Component has a `consumesApi` relation pointing to the API.
- The API has the inverse `apiProvidedBy` and `apiConsumedBy` relations.

The Catalog API typically resides at `{backend.baseUrl}/api/catalog`, though actual URLs depend on reverse proxy and backend configuration. Some endpoints require a Backstage bearer token; use appropriate tokens only and never log tokens.

### 9.3. Validating Descriptors and Contracts

The Catalog's `POST /validate-entity` endpoint can check whether an entity conforms to schema. Schema validation does not replace validating OpenAPI/AsyncAPI against their respective specifications, nor does it verify that runtime endpoints are operational. Include an independent contract check step in the repository's pipeline.

## 10. Common Errors When Representing APIs

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Component does not show provided API | Incorrect API EntityRef or `providesApis` not declared | Check kind, namespace, name, and Catalog location of the API |
| API does not show consumers | Component missing `consumesApis` or referencing wrong namespace | Check each consumer's descriptor and relations after Catalog stitching |
| API entity is invalid | Missing `spec.type`, `lifecycle`, `owner`, or `definition` | Add required fields for the API kind |
| Viewer does not display OpenAPI | Wrong `spec.type`, invalid OpenAPI definition, or viewer plugin not installed | Check schema, contract, and UI plugin |
| API link opens wrong host | OpenAPI missing `servers` or Swagger 2 missing host/basePath/schemes | Declare accurate base URLs in the definition |
| API definition not loaded from file | Incorrect relative path or backend not allowed to read external host | Check descriptor path and `backend.reading.allow` |
| Duplicate API names | Namespace or kind not explicitly specified | Use full EntityRefs |
| Consumers still call deprecated API | Lifecycle is only Catalog metadata | Coordinate migration in code, gateway, and release process |
| Catalog relations do not reflect runtime | Declared metadata is stale or only describes logical dependencies | Sync owners/descriptors and use monitoring/tracing for runtime state |

## 11. API Modeling Principles for DEVOPS_BACKSTAGE

1. **One contract has one clear API entity:** keep name, namespace, and owner stable for consumers to reference.
2. **Separate contract from implementation:** the API entity describes the interface; the Component describes the software implementing it.
3. **Use `providesApis` on the provider side:** components or systems declare APIs they expose.
4. **Use `consumesApis` on the consumer side:** consumers declare contracts they depend on.
5. **Use full EntityRefs across namespaces:** avoid relying on field-level default namespaces.
6. **Manage definitions as code:** version OpenAPI/AsyncAPI/GraphQL/Protobuf and review changes alongside the repository.
7. **Set meaningful owners and lifecycles:** consumers know whom to contact and what stage the API is in.
8. **Distinguish metadata from runtime truth:** Catalog relations aid discovery but do not prove requests succeed.
9. **Track consumers before breaking changes:** use `apiConsumedBy` relations to plan migrations.
10. **Do not use owner as authorization:** permission to call an API is still enforced at the gateway/service and auth systems.

## 12. Guided Practice Exercise

Design an API model for a commerce system consisting of `payment-service`, `checkout-service`, `refund-service`, and `customer-service`:

1. Create API entity `payment-api` with an OpenAPI definition having endpoints to create and query transactions.
2. Create API entity `customer-api` in namespace `shared`.
3. Declare `payment-service.spec.providesApis` referencing `payment-api`.
4. Declare `checkout-service.spec.consumesApis` referencing `payment-api` and `customer-api`.
5. Declare `refund-service` consuming Payment API and providing Refund API.
6. Use `dependsOn` for databases or queues to distinguish infrastructure dependencies from API contracts.
7. Ingest the descriptors into the Catalog and verify bidirectional relations on API/Component pages.
8. Mark Payment API as `deprecated`, identify consumers, and write a migration plan to a replacement API.

**Expected outcome:** learners can design API entities, link Components/Systems with APIs using `providesApis` and `consumesApis`, read the Catalog relation graph, and distinguish contract models from actual operational state.

## References

- [Backstage – Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Well-known Relations between Catalog Entities](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage – Entity References](https://backstage.io/docs/features/software-catalog/references/)
- [Backstage – Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
- [Backstage – Viewing Entity Relationships](https://backstage.io/docs/getting-started/viewing-entity-relationships/)
- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
