# Registering OpenAPI, AsyncAPI, or GraphQL Definitions by Supported Renderer

## Learning Objectives

After completing this lesson in the **API Catalog** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Explain the role of the `API` entity kind in the Software Catalog and how APIs link to Components.
2. Create an API entity with the required fields `type`, `lifecycle`, `owner`, and `definition`.
3. Select the proper `spec.type` for OpenAPI, AsyncAPI, or GraphQL based on the renderer capabilities of the API Docs plugin.
4. Place an API definition inline inside the descriptor or reference an external file using the appropriate placeholder.
5. Install and configure the API Docs frontend to render API definitions and providing/consuming API relationships.
6. Link Components to APIs via `providesApis` and `consumesApis`.
7. Verify API contracts, server URLs, `$ref`, Catalog locations, and renderer output.
8. Design processes to manage versions, owners, lifecycles, and compatibility changes for APIs.

## 1. What Problem Does the API Catalog Solve?

In DEVOPS_BACKSTAGE, the Software Catalog manages more than services and libraries. It also describes the interfaces that Components provide or consume. The API Catalog brings API contract definitions into the same software management model, helping developers discover APIs, inspect schemas, and identify relationships between services.

For example, a Payments system might consist of:

- Component `payments-api` providing a REST API for payment applications.
- Component `payment-events` emitting `PaymentCreated` events to a message broker.
- Component `checkout-service` consuming the payment API and customer events.
- The Payments team owning the API and handling contract changes.

If API documentation links are only kept in a README, the Catalog cannot represent provider/consumer relationships and API Docs has no machine-readable definition to render. When registering an entity with kind `API`, Backstage can display the API in lists, dedicated API pages, and related Component tabs.

An API entity describes the contract and ownership at the Catalog level. It does not create endpoints, validate runtime requests, or replace an API Gateway, IAM, or service authorization.

## 2. Entity Kind API in the Software Catalog

An API entity uses the common Catalog envelope:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-rest
  namespace: default
  title: Payments REST API
  description: API for managing payment transactions
  tags:
    - payments
    - rest
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  system: system:default/payments-platform
  definition: |
    openapi: 3.0.3
    info:
      title: Payments REST API
      version: 1.4.0
    servers:
      - url: https://api.example.com/payments/v1
    paths: {}
~~~

Key fields:

| Field | Required | Meaning |
| --- | --- | --- |
| apiVersion | Yes | Catalog descriptor version |
| kind | Yes | Must be API |
| metadata.name | Yes | API identifier within the namespace |
| metadata.namespace | No | Namespace; defaults to default |
| metadata.title | No | Display title |
| metadata.description | No | API description |
| spec.type | Yes | API definition format |
| spec.lifecycle | Yes | API lifecycle state |
| spec.owner | Yes | Responsible User or Group |
| spec.system | No | System to which the API belongs |
| spec.definition | Yes | Contract content matching the spec.type format |

The Catalog descriptor format requires `spec.type`, `spec.lifecycle`, `spec.owner`, and `spec.definition`. `spec.system` is optional. Values for `owner`/`system` must point to valid entity references for the Catalog to generate the corresponding relations.

### 2.1. spec.type Determines How definition Is Interpreted

The Catalog accepts organization-defined `type` values, but the API Docs plugin only includes built-in renderers for certain formats. Current API Docs documentation supports:

| spec.type | Contract Format | API Docs Renderer |
| --- | --- | --- |
| openapi | OpenAPI 2 (Swagger) and OpenAPI 3 | OpenAPI viewer |
| asyncapi | AsyncAPI 2 and AsyncAPI 3 | AsyncAPI viewer |
| graphql | GraphQL schema | GraphQL viewer |
| grpc or other types | Can be stored by the Catalog if descriptor is valid | Rendered as plain text unless an extended renderer is present |

The Catalog schema recognizes types like `grpc` or `trpc`, but that does not mean the API Docs frontend has a rich renderer for them out of the box. Entity storage and definition rendering are two separate layers.

This lesson focuses on the three built-in renderers: OpenAPI, AsyncAPI, and GraphQL. If your organization uses other formats, you can extend API Docs with a custom renderer/plugin or accept plain-text rendering.

### 2.2. spec.lifecycle Describes Maturity

Common values:

- `experimental`: API under experimentation; contract is subject to change.
- `production`: API actively maintained with operational commitments.
- `deprecated`: API in the process of being retired.

The Catalog allows organizations to build an appropriate lifecycle taxonomy. Standardize how these values are used across APIs and Components so developers understand stability expectations.

### 2.3. spec.owner Is the Responsible Contact

Example:

~~~yaml
spec:
  owner: group:default/payments
~~~

The owner informs users which team is responsible when an API fails or needs changes. This is ownership metadata in the Catalog; it does not grant endpoint access or replace API Gateway permissions.

## 3. The API Docs Plugin and Renderers

An API entity can be stored in the Catalog even if the frontend does not have API Docs installed. For users to view contracts with a rich UI, the app needs the `@backstage/plugin-api-docs` package integrated.

### 3.1. Installing the Frontend Plugin

In a Backstage app without the plugin:

~~~bash
yarn --cwd packages/app add @backstage/plugin-api-docs
~~~

Apps scaffolded with `@backstage/create-app` usually include the API Docs plugin already, so check existing dependencies and configuration before reinstalling.

API Docs provides:

- A standalone API listing page.
- An API tab on Catalog entities.
- Renderers selected by `spec.type`.
- Entity cards displaying Components that provide or consume the API.

### 3.2. Registering Display Extensions

For apps configured with frontend extensions, you can enable API Docs contents and cards:

~~~yaml
app:
  extensions:
    - entity-content:api-docs/definition
    - entity-content:api-docs/apis
    - entity-card:api-docs/providing-components:
        config:
          filter:
            kind: api
    - entity-card:api-docs/consuming-components:
        config:
          filter:
            kind: api
~~~

`entity-content:api-docs/definition` displays the API definition on the API entity page. `entity-content:api-docs/apis` provides related API content on entity pages according to the plugin's extensions. The two entity cards display providing or consuming Components.

Extension registration can differ between the new frontend system and legacy apps. Cross-check against your app structure and the installed version of `@backstage/plugin-api-docs`. Do not copy new extension configurations into a legacy app without checking the corresponding APIs.

### 3.3. Renderers Are Selected by spec.type

The renderer does not infer format from file names or extensions. For example:

- Definition is OpenAPI YAML but `spec.type: asyncapi`: the renderer will process the wrong format.
- Definition is GraphQL SDL but `spec.type: openapi`: the OpenAPI viewer cannot parse the schema.
- Definition is gRPC without a gRPC renderer: API Docs renders plain text.

Therefore, `spec.type` must accurately describe the content in `spec.definition`.

## 4. Registering the API Entity in the Catalog

You can place the API descriptor in the same repository as the Component or in a dedicated contract repository. What matters is that the Catalog can read the descriptor file and any referenced definitions.

### 4.1. Separate API Descriptor

Example structure:

~~~text
payments-api/
  catalog-info.yaml
  apis/
    payments-rest-api.yaml
    openapi/
      payments-v1.yaml
~~~

The `apis/payments-rest-api.yaml` file contains the API entity; `openapi/payments-v1.yaml` holds the contract. The Catalog location must point to the API descriptor, and rules must allow kind `API`.

Example location registration in a development environment:

~~~yaml
catalog:
  locations:
    - type: file
      target: ../../payments-api/apis/payments-rest-api.yaml
      rules:
        - allow:
            - API
~~~

In production, use a URL location or a Catalog provider matching your SCM. The host must be configured in integrations and allowed to be read by the backend.

### 4.2. Registering Multiple Descriptors

If a repository contains multiple APIs, you can register each descriptor individually or use an appropriate provider/discovery mechanism. Each entity requires a unique entity reference in the Catalog.

Avoid registering the same API descriptor from multiple locations unnecessarily. Duplicate ingestion can cause ownership conflicts or make troubleshooting difficult when a location is removed.

### 4.3. API Entities Do Not Have to Live Inside Component Descriptors

Component and API are two separate entities. A Component can declare relationships to an API using `providesApis` or `consumesApis`, while the API entity stores the contract in `spec.definition`.

This separation allows one API to be linked to multiple consuming components without duplicating the contract in each Component.

## 5. Registering OpenAPI

OpenAPI describes HTTP APIs in YAML or JSON. The API Docs plugin supports OpenAPI 2 and OpenAPI 3.

### 5.1. Inline OpenAPI 3 in an API Entity

Payments API example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-rest
  namespace: default
  title: Payments REST API
  description: Read and create payment transactions
  tags:
    - payments
    - rest
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  system: system:default/payments-platform
  definition: |
    openapi: 3.0.3
    info:
      title: Payments REST API
      version: 1.4.0
      description: Contract for payment operations
    servers:
      - url: https://api.example.com/payments/v1
    paths:
      /payments:
        get:
          operationId: listPayments
          summary: List transactions
          responses:
            '200':
              description: Transaction list
              content:
                application/json:
                  schema:
                    type: array
                    items:
                      type: object
                      required:
                        - id
                      properties:
                        id:
                          type: string
                        status:
                          type: string
        post:
          operationId: createPayment
          summary: Create a transaction
          requestBody:
            required: true
            content:
              application/json:
                schema:
                  type: object
                  required:
                    - amount
                    - currency
                  properties:
                    amount:
                      type: number
                    currency:
                      type: string
          responses:
            '201':
              description: Transaction created
~~~

`definition` is a multi-line string containing OpenAPI YAML. Use the `|` block scalar to preserve the inner YAML structure.

### 5.2. Declaring the API Server

In OpenAPI 3, the API's base URL should be declared under `servers`:

~~~yaml
servers:
  - url: https://api.example.com/payments/v1
    description: Production
  - url: https://staging-api.example.com/payments/v1
    description: Staging
~~~

In OpenAPI 2.0 (Swagger), use `host`, `basePath`, and `schemes`. Without a base URL, some OpenAPI widgets may fall back to the Backstage base URL, causing API try-out links to target Backstage instead of the destination service.

Do not include API keys, bearer tokens, or real credentials in `servers`, security examples, or public descriptors. You can describe the API's security scheme using header/scheme names, but runtime secrets must be managed outside the Catalog.

### 5.3. Extracting the OpenAPI Definition to a Separate File

For large contracts, keep OpenAPI in a dedicated file for easier linting, reviewing, and reuse:

~~~text
payments-api/
  catalog-info.yaml
  apis/
    payments-api.yaml
  openapi/
    payments-v1.yaml
~~~

The API entity can reference the file contents using the `$text` placeholder:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-rest
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  definition:
    $text: ../openapi/payments-v1.yaml
~~~

The `$text` placeholder reads the file content and embeds it as a string. Relative paths are resolved relative to the directory of the descriptor containing the placeholder.

For definitions located at absolute URLs, the backend must have an appropriate integration or `backend.reading.allow` allowlist. Do not open read permissions to all hosts just so one API descriptor can load its contract.

### 5.4. Handling $ref in OpenAPI

OpenAPI often splits schemas across multiple files using `$ref`:

~~~yaml
paths:
  /payments:
    get:
      responses:
        '200':
          description: OK
          content:
            application/json:
              schema:
                $ref: ./components/payment-list.yaml
~~~

If you only embed the file with `$text`, inner `$ref` links may still point to other files, and resolution depends on the renderer/source. Backstage provides a Catalog backend module specifically for OpenAPI placeholders.

Install the module:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-openapi
~~~

Register it in the backend:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend-module-openapi'));
~~~

Then use `$openapi` in the API descriptor:

~~~yaml
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  definition:
    $openapi: ../openapi/payments-v1.yaml
~~~

The module registers a placeholder resolver for `openapi`, supporting resolution and bundling of `$ref` entries during definition processing. This is a Catalog backend processing mechanism; it does not replace validating the contract itself.

## 6. Registering AsyncAPI

AsyncAPI describes asynchronous interfaces such as message brokers, event-driven services, queues, or streams. The API Docs plugin supports AsyncAPI 2 and AsyncAPI 3.

### 6.1. Inline AsyncAPI 3

Payment events API example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payment-events
  namespace: default
  title: Payment Events
  description: Events emitted during the transaction lifecycle
  tags:
    - payments
    - events
spec:
  type: asyncapi
  lifecycle: production
  owner: group:default/payments
  system: system:default/payments-platform
  definition: |
    asyncapi: 3.0.0
    info:
      title: Payment Events
      version: 2.1.0
      description: Payment events contract
    defaultContentType: application/json
    servers:
      productionKafka:
        host: kafka.example.internal:9092
        protocol: kafka
        description: Kafka production cluster
    channels:
      paymentsCreated:
        address: payments.created
        messages:
          PaymentCreated:
            payload:
              type: object
              required:
                - paymentId
              properties:
                paymentId:
                  type: string
                amount:
                  type: number
                currency:
                  type: string
    operations:
      publishPaymentCreated:
        action: send
        channel:
          $ref: '#/channels/paymentsCreated'
        messages:
          - $ref: '#/channels/paymentsCreated/messages/PaymentCreated'
~~~

Key sections:

- `info`: contract title, version, and description.
- `servers`: broker/server and protocol.
- `channels`: channel/topic address and messages.
- `operations`: send or receive message operations.
- `messages`: payload and data schemas.

AsyncAPI 2 and AsyncAPI 3 have different structures. Declare the version in the file and use the matching validator; do not take a 2.x structure example and merely change `asyncapi` to `3.0.0`.

### 6.2. Extracting the AsyncAPI Definition to a Separate File

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payment-events
spec:
  type: asyncapi
  lifecycle: production
  owner: group:default/payments
  definition:
    $text: ../asyncapi/payment-events.yaml
~~~

If the contract uses multiple `$ref` entries, you can install `@backstage/plugin-catalog-backend-module-openapi` and use the `$asyncapi` placeholder:

~~~yaml
spec:
  type: asyncapi
  lifecycle: production
  owner: group:default/payments
  definition:
    $asyncapi: ../asyncapi/payment-events.yaml
~~~

The Catalog backend OpenAPI module also registers a placeholder resolver for AsyncAPI and handles reference resolution inside the definition. Even though the module name says OpenAPI, it provides the resolver for AsyncAPI as well.

### 6.3. Servers and Brokers Must Reflect Real Environments

Declaring `servers` helps both the renderer and readers understand which broker the API communicates with. Never write credentials, SASL passwords, or private keys into server URLs.

If multiple environments need to be described, use clear server names and descriptions. The contract should specify the protocol and address sufficiently for consumers to understand how to connect, while secrets are supplied via a secret store or runtime configuration.

## 7. Registering GraphQL

GraphQL definitions are typically SDL (Schema Definition Language) schemas. The API Docs plugin supports a GraphQL renderer to read types, queries, mutations, subscriptions, and relationships between types.

### 7.1. Inline GraphQL SDL

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: customer-graphql
  namespace: default
  title: Customer GraphQL API
  description: Schema for querying customer information
  tags:
    - customer
    - graphql
spec:
  type: graphql
  lifecycle: production
  owner: group:default/customer-platform
  system: system:default/customer-platform
  definition: |
    scalar DateTime

    type Customer {
      id: ID!
      name: String!
      email: String
      createdAt: DateTime!
    }

    type Query {
      customer(id: ID!): Customer
      customers(limit: Int = 20): [Customer!]!
    }

    type Mutation {
      updateCustomerName(id: ID!, name: String!): Customer!
    }
~~~

SDL describes the schema and data type contract. It does not fully describe the HTTP endpoint, auth policy, rate limits, or resolver implementation. Those operational details should be documented separately or managed with appropriate metadata/plugins.

### 7.2. GraphQL Definition in a Separate File

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: customer-graphql
spec:
  type: graphql
  lifecycle: production
  owner: group:default/customer-platform
  definition:
    $text: ../graphql/customer-schema.graphql
~~~

Use `$text` to embed SDL from a file as a string. Ensure the file is accessible to the URL Reader relative to the descriptor.

### 7.3. Validating GraphQL Schemas

When changing schemas, verify that:

- A `schema` block is explicitly declared if not using default conventions.
- Root `Query` exists.
- Types, fields, arguments, and scalars are validly defined.
- There are no duplicate type/field names or references to nonexistent types.
- Breaking changes are reviewed prior to release.
- The GraphQL renderer in Backstage displays the schema accurately as authored in source.

Do not confuse the GraphQL renderer displaying a schema with the endpoint being operational. For runtime testing, send queries to the GraphQL server in an appropriate environment and verify auth and responses separately.

## 8. Linking Components with APIs

A Component can provide or consume one or more APIs. Relationships are declared in `spec.providesApis` and `spec.consumesApis`.

### 8.1. Component Providing a REST API

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: default
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/payments-platform
  providesApis:
    - payments-rest
    - payment-events
~~~

Both API references in the example above are in the `default` namespace, so shorthand names can be used. In multi-namespace setups, use full entity references:

~~~yaml
providesApis:
  - api:default/payments-rest
  - api:default/payment-events
~~~

### 8.2. Component Consuming APIs

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
  namespace: default
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout
  consumesApis:
    - api:default/payments-rest
    - api:default/payment-events
~~~

The Catalog creates corresponding relations:

| Declaration | Relation on Component | Reverse Relation on API |
| --- | --- | --- |
| providesApis | providesApi | apiProvidedBy |
| consumesApis | consumesApi | apiConsumedBy |

With these relations, users can discover which Component provides an API and which Components depend on it. When an API contract changes, the owner can locate affected consumers to notify them and coordinate migration.

### 8.3. API Owner vs. Component Owner

A Component can provide an API owned by a platform team, or multiple Components can consume an API maintained by another team. Do not assume the API owner must match the Component owner.

Clearly assign roles:

- The API owner is responsible for the contract and compatibility.
- The Provider Component owner is responsible for implementing the API.
- The Consumer Component owner is responsible for updating when the contract changes.
- The System owner coordinates overall goals and architecture.

## 9. Managing Definition Sources and Placeholders

Catalog descriptors support placeholders to reference content from other files or URLs.

| Placeholder | Meaning | When to Use |
| --- | --- | --- |
| $text | Reads file content and embeds it as a string | GraphQL SDL, simple OpenAPI/AsyncAPI, or text files |
| $json | Reads and parses JSON content | JSON metadata or structured data |
| $yaml | Reads and parses YAML content | YAML structures embedded into the entity |
| $openapi | Resolves OpenAPI definition and `$ref` via backend module | Multi-file OpenAPI contracts |
| $asyncapi | Resolves AsyncAPI definition and `$ref` via backend module | Multi-file AsyncAPI contracts |

`$text`, `$json`, and `$yaml` are built-in substitutions in the descriptor format. `$openapi` and `$asyncapi` are registered by `@backstage/plugin-catalog-backend-module-openapi`.

### 9.1. Relative Paths

Example repository:

~~~text
payments-api/
  catalog-info.yaml
  apis/
    payments-api.yaml
  specs/
    openapi.yaml
~~~

In `apis/payments-api.yaml`, the path to the contract is:

~~~yaml
definition:
  $openapi: ../specs/openapi.yaml
~~~

Paths are resolved relative to the directory containing the descriptor with the placeholder. If you move the descriptor to another directory, update the path accordingly.

### 9.2. External URLs and Read Permissions

When using an absolute URL:

~~~yaml
definition:
  $text: https://contracts.example.com/payments/openapi.yaml
~~~

The Backstage backend needs permission to read that host. For hosts outside regular integrations, configure `backend.reading.allow` to restrict the necessary domain and paths:

~~~yaml
backend:
  reading:
    allow:
      - host: contracts.example.com
        paths:
          - /payments/
~~~

Do not add broad wildcards if only a specific host/path is required. Backend URL reading permissions affect multiple features such as Catalog processing and TechDocs; only permit trusted sources.

### 9.3. Controlling External $ref

OpenAPI/AsyncAPI can reference files from external hosts. Check:

- Is the URL permitted by the URL Reader?
- Does the file exist and return the expected content type/content?
- Are there circular `$ref` loops or dependency chains?
- Does it reference a private URL requiring credentials?
- Are there duplicate schema names or versions causing confusion?

Use the module resolver to bundle references where appropriate, and inspect the post-resolution output. Do not allow contracts to freely fetch files from arbitrary hosts.

## 10. Validating Contracts Before Registration

The Catalog can store an API entity that is structurally valid, yet that does not guarantee the OpenAPI/AsyncAPI/GraphQL contract is free of syntax or design errors.

### 10.1. Validating the Descriptor

Verify:

- `apiVersion` is `backstage.io/v1alpha1`.
- `kind` is `API`.
- `metadata.name` is valid and unique within the namespace.
- `spec.type` matches the `definition` content.
- `spec.lifecycle` is within the organizational taxonomy.
- `spec.owner` points to an existing User/Group.
- `spec.definition` contains valid content or a valid placeholder.
- `spec.system` points to a System if declared.

### 10.2. Validating OpenAPI

Use a version-compatible OpenAPI validator/linter to check:

- OpenAPI version and document structure.
- `info.title` and `info.version`.
- `servers` and base path.
- `paths`, `operationId`, and HTTP methods.
- Request/response schemas.
- That `$ref` links resolve.
- Security schemes are described without containing secrets.
- Response/error codes are sufficient for consumers to understand the contract.

You can use Redocly CLI or an OpenAPI validator standardized by your organization. Example:

~~~bash
npx @redocly/cli lint specs/openapi.yaml
~~~

### 10.3. Validating AsyncAPI

Use AsyncAPI CLI or a version-compatible validator to check:

- AsyncAPI version.
- `info` and contract version.
- Server, protocol, and address.
- Channels, messages, and payload schemas.
- Send/receive operation directionality.
- That `$ref` links resolve.
- Security schemes and broker bindings.

Example with AsyncAPI CLI:

~~~bash
npx @asyncapi/cli validate specs/asyncapi.yaml
~~~

Check the CLI version and command syntax in the toolchain pinned by your project. AsyncAPI 2 and 3 have different operation/channel models, so do not rely solely on YAML parsing succeeding.

### 10.4. Validating GraphQL

You can use a GraphQL parser/validator to:

- Parse SDL.
- Check root Query/Mutation/Subscription.
- Resolve type references.
- Check for duplicate definitions.
- Detect breaking changes compared to the previous schema version.
- Check naming conventions and deprecations.

These checks verify the schema. Integration tests still need to run queries/mutations against a live or sandbox endpoint to verify resolvers and authorization.

## 11. Integrating API Catalog into CI/CD

An API contract management pipeline can run on Pull Requests:

~~~mermaid
flowchart TD
    PR["Pull Request changing API contract"] --> DESC["Validate Catalog API descriptor"]
    DESC --> SPEC["Validate OpenAPI / AsyncAPI / GraphQL"]
    SPEC --> REF["Resolve file references and $ref"]
    REF --> COMPAT["Check for breaking changes"]
    COMPAT --> REVIEW["Owner and consumer review"]
    REVIEW --> MERGE["Merge contract"]
    MERGE --> CAT["Catalog ingests API entity"]
    CAT --> RENDER["API Docs renderer displays contract"]
~~~

CI steps should include:

1. Parse YAML and validate entity schema.
2. Check that the definition file exists and relative paths are accurate.
3. Run the validator according to `spec.type`.
4. Resolve/bundle `$ref` when the contract spans multiple files.
5. Compare against the released version to detect breaking changes.
6. Check `providesApis`/`consumesApis` and entity references.
7. Require API owner review for changes.
8. After merge, let the Catalog provider/location ingest the descriptor.
9. Confirm the API Docs renderer displays the contract accurately.

Do not publish a new production contract merely because the YAML parses. Schema changes can impact consumers; compatibility review and a versioning/deprecation plan are essential.

### 11.1. Versioning Contracts

`info.version` in OpenAPI/AsyncAPI or the schema's versioning convention is the contract version. `metadata.name` is the entity identifier in the Catalog. They serve different purposes:

- Changing `info.version` does not necessarily create a new API entity.
- Changing `metadata.name` creates a different entity reference and can break Component references.
- If two major versions must be maintained simultaneously, consider separate API entities for each contract/version according to organizational taxonomy.
- When retiring an old API, update `lifecycle` and notify consumers prior to removal.

### 11.2. Compatibility and Consumer Impact

Catalog relations help locate Components consuming an API. Before making breaking changes:

- Identify Components with `consumesApis` pointing to the API.
- Notify consumer owners.
- Check SDK/client versions.
- Provide a transition window.
- Keep the old API available during migration if needed.
- Only transition `lifecycle` to `deprecated` according to the agreed process.

The API Catalog helps visualize relationships; it does not analyze every contract change or automatically upgrade consumers. Compatibility checkers must be added to CI if the organization requires automated breaking-change detection.

## 12. Symptom-Based Troubleshooting

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| API entity does not appear in Catalog | Descriptor not registered or location does not allow kind API | Check location, allow rules, and processing status |
| Entity rejected | Missing spec.type, lifecycle, owner, or definition | Validate against API entity schema |
| API appears but wrong renderer | spec.type does not match definition content | Cross-check type and format |
| API Docs renders plain text | Type lacks a built-in renderer or plugin is not integrated | Check supported formats and frontend plugin |
| OpenAPI viewer fails to open | Invalid YAML, unsupported version, or broken $ref | Run OpenAPI linter and inspect resolved definition |
| AsyncAPI viewer error | Mixed AsyncAPI 2/3 syntax or invalid schema | Use a validator matching the exact version |
| GraphQL viewer does not show schema | Invalid SDL or definition is not GraphQL SDL | Parse/validate SDL |
| Server URL points to Backstage | OpenAPI missing servers or OpenAPI 2 missing host/basePath/schemes | Declare API base URL in definition |
| $text cannot read file | Wrong relative path or URL Reader lacks permission | Check path from descriptor and backend reading allow |
| $openapi does not work | Catalog OpenAPI module not installed/registered | Check package and backend registration |
| $ref not bundled | Used $text instead of proper resolver or ref is inaccessible | Use $openapi/$asyncapi and check URL Reader |
| Component missing API tab/relations | Wrong entity reference in providesApis/consumesApis | Check namespace, kind, name, and entity existence |
| API owner fails to resolve | Referenced Group/User does not exist | Check User/Group Catalog entities |
| New contract does not update in UI | Catalog has not refreshed or location/provider has not processed new version | Check processing status and refresh location |
| Definition leaks sensitive info | Tokens, internal URLs, or secrets committed into contract | Remove secrets, rotate exposed credentials, and review access |

### 12.1. API Entity Does Not Appear

Check that the Catalog location points to the right descriptor file. If using a static location, ensure the `allow` rule includes `API`. If using a provider, verify the provider discovered the file and did not filter out the entity.

Then inspect the Catalog entity processing status for parser/processor errors. Do not focus on fixing the frontend renderer if the entity has not been ingested by the Catalog yet.

### 12.2. API Docs Renders Plain Text

Check:

1. Is the API Docs frontend plugin installed and registered?
2. Is the definition display extension enabled?
3. Is `spec.type` exactly `openapi`, `asyncapi`, or `graphql`?
4. Is the `spec.definition` content validly formatted?
5. Is the contract version within the range supported by the renderer?

Other types can still be stored by the Catalog, though API Docs renders them as plain text. A custom renderer is needed if specialized UI is desired.

### 12.3. OpenAPI $ref Errors

Check that `@backstage/plugin-catalog-backend-module-openapi` is installed and registered. Verify relative paths from the API descriptor, that files are readable, and that any external hosts are in the reading allowlist. If `$ref` points to a nonexistent file, the resolver cannot bundle the complete contract.

## 13. Security and Governance for API Definitions

API contracts typically do not contain secrets, yet they can still reveal architectural details such as internal hostnames, administrative endpoints, topic names, or sensitive data models.

Apply these principles:

- Never commit tokens, passwords, private keys, or credentials into definitions.
- Determine which API contracts may be visible to all developers and which require restricted read permissions.
- Avoid putting real data or PII in request/response examples.
- Audit server URLs and internal hosts before publishing entities.
- Scope `backend.reading.allow` to necessary hosts/paths.
- Review external `$ref` entries as untrusted input sources.
- Use API owners to govern contract changes.
- Update `lifecycle` when an API is deprecated.
- Never use `spec.owner` for runtime authorization.

The API Docs renderer displays contract definitions to users permitted to view the entity. It does not issue tokens or grant API call permissions. Runtime access must be enforced at the service, gateway, and identity provider layers.

## 14. Designing the API Catalog for DEVOPS_BACKSTAGE

A model for the Payments system might look like this:

| Entity | Kind | Relationship |
| --- | --- | --- |
| payments-api | Component | Provides Payments REST API and Payment Events |
| payments-rest | API / OpenAPI | HTTP contract for payment operations |
| payment-events | API / AsyncAPI | Message broker contract |
| checkout-service | Component | Consumes REST API and Payment Events |
| payments-platform | System | Groups Components and APIs belonging to the payment platform |

Source structure:

~~~text
payments-platform/
  catalog/
    payments-api-component.yaml
    checkout-component.yaml
    payments-rest-api.yaml
    payment-events-api.yaml
  contracts/
    openapi/
      payments-v1.yaml
    asyncapi/
      payment-events-v2.yaml
~~~

Component and API descriptors are registered in the Catalog. Contract files are referenced from API descriptors via `$openapi` or `$asyncapi`. The API Docs renderer displays the contracts; Catalog relations reveal providers and consumers.

### 14.1. Naming Conventions

- Use lowercase and hyphens for API entity names.
- Use clear namespaces when multiple domains/teams exist.
- Make `title` consumer-friendly, e.g., `Payments REST API`.
- Write `description` to state the scope of the contract rather than repeating the name.
- Use `tags` to aid searching by domain/protocol.
- Set `spec.type` to standard values recognized by renderers.
- Point `spec.owner` to the responsible Group.
- Link `spec.system` to the appropriate System.

### 14.2. Decoupling Contracts from Implementations

API definitions should be managed as contracts with their own lifecycles. A Component can change its implementation from Java to Go while keeping the API contract stable. Conversely, an API can change versions while the Component persists.

This separation helps:

- Consumers know which contract they rely on.
- Owners review breaking changes.
- Multiple Components provide/consume APIs in a clear model.
- API contracts be validated independently of implementation code.
- The Catalog maintain relationships across APIs, Components, Groups, and Systems.

## 15. Pre-Registration API Checklist

- [ ] API descriptor uses `apiVersion: backstage.io/v1alpha1` and `kind: API`.
- [ ] `metadata.name` is unique within the namespace.
- [ ] `spec.type` matches the OpenAPI, AsyncAPI, or GraphQL definition.
- [ ] `spec.lifecycle` follows the organizational taxonomy.
- [ ] `spec.owner` references an existing User/Group.
- [ ] `spec.system` is accurate if the API belongs to a System.
- [ ] `spec.definition` contains valid content or a valid placeholder.
- [ ] OpenAPI includes `servers` or corresponding base URL configuration.
- [ ] AsyncAPI includes proper server/protocol/channel/operation definitions.
- [ ] GraphQL SDL parses and validates cleanly.
- [ ] `$ref` entries resolve and sources are within the allowlist.
- [ ] API Docs plugin and renderer extensions are enabled.
- [ ] Component `providesApis`/`consumesApis` reference the correct API entities.
- [ ] Catalog location/provider allows kind `API`.
- [ ] CI validates contracts and detects breaking changes.
- [ ] No secrets or sensitive data exist in the definition.
- [ ] API owner has reviewed changes.
- [ ] API Docs Reader displays the contract accurately after Catalog ingestion.

## 16. Hands-on Exercise

Team Payments has two Components:

- `payments-api` provides a REST API to create and query transactions.
- `checkout-service` consumes that REST API and listens to payment events.

The team wants to register three API entities:

1. `payments-rest`: OpenAPI 3 for REST endpoints.
2. `payment-events`: AsyncAPI 3 for Kafka topics.
3. `customer-graphql`: GraphQL schema for querying customer profiles.

Perform the following:

1. Create API descriptors with `metadata.name`, `spec.type`, `lifecycle`, `owner`, `system`, and `definition`.
2. Place contracts in separate files and reference them via `$openapi`, `$asyncapi`, or `$text`.
3. Install the Catalog OpenAPI backend module if `$ref` resolution is needed.
4. Install and enable the API Docs frontend plugin.
5. Configure renderer extensions for API entities.
6. Update `payments-api.spec.providesApis`.
7. Update `checkout-service.spec.consumesApis`.
8. Register API descriptor locations with rules allowing kind `API`.
9. Run the corresponding validators for OpenAPI, AsyncAPI, and GraphQL.
10. Inspect Catalog relations and renderer output.
11. Try an API type without a renderer to observe plain-text fallback.
12. Introduce a breaking schema field change and design a consumer review process.

**Reference Hints:**

- OpenAPI 2/3, AsyncAPI 2/3, and GraphQL have built-in renderers in the API Docs plugin.
- The Catalog can store other types, though renderers do not support all types by default.
- `spec.definition` is the contract; `$text` embeds a file as a string.
- `$openapi` and `$asyncapi` are registered by the Catalog OpenAPI backend module to process references.
- Components use `providesApis` and `consumesApis` to create relations with API entities.
- Owner is the responsible point of contact, not runtime access control.
- Check the API base URL in OpenAPI/AsyncAPI definitions and never put secrets in descriptors.

## 17. Key Takeaways

- The API Catalog stores contracts under entity kind `API`, separated from implementing Components.
- An API entity requires `spec.type`, `spec.lifecycle`, `spec.owner`, and `spec.definition`.
- Built-in API Docs renderers support OpenAPI 2/3, AsyncAPI 2/3, and GraphQL; other types may render as plain text.
- `spec.type` must precisely match the format inside `spec.definition`.
- Use `$text` to embed text files; use `$openapi`/`$asyncapi` when a resolver is needed for `$ref`.
- The API Docs frontend plugin provides an explorer page, API definition views, and entity cards.
- Components link to APIs via `providesApis` and `consumesApis`.
- `spec.owner` is the accountable contact, not a runtime authorization mechanism.
- Declare API base URLs in the contract; prevent widgets from unintentionally falling back to the Backstage URL.
- CI must validate descriptors, schemas, references, and breaking changes before merging.
- Never put credentials or sensitive data into API definitions.

## References

1. [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/) — API entity kind, required fields, `spec.definition`, and API base URL.
2. [Backstage — API Documentation Plugin](https://backstage.io/api/stable/modules/_backstage_plugin-api-docs.html) — OpenAPI 2/3, AsyncAPI 2/3, and GraphQL renderers; plain-text fallback for other formats.
3. [Backstage — API Docs Plugin Source README](https://github.com/backstage/backstage/blob/master/plugins/api-docs/README.md) — plugin installation, entity contents, and entity cards.
4. [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/) — installing the Catalog OpenAPI backend module and using `$openapi`/`$asyncapi`.
5. [Backstage — Catalog API](https://backstage.io/docs/features/software-catalog/api/catalog/) — API surface and how to access the Catalog.
6. [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/) — entity model, locations, processors, and relations.
7. [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) — HTTP API contract format.
8. [AsyncAPI Specification](https://www.asyncapi.com/docs/reference/specification/latest) — contract format for event-driven APIs.
9. [GraphQL Specification](https://spec.graphql.org/) — schema definition language and type system.
