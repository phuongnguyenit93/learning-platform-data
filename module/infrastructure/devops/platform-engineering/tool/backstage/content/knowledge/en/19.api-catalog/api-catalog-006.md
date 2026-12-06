# Managing API Contract Versions and Lifecycle States

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** API Catalog  
> **Objective:** Model APIs in the Backstage Software Catalog, distinguish contract versions from Catalog identifiers, manage compatible and breaking changes, link APIs with providing/consuming components, and coordinate lifecycles from experimental through production, deprecated, and sunset.

## 1. What Does the API Catalog Manage?

The API Catalog is how organizations structure the interfaces that services or components expose to other systems. An API entity in Backstage describes a consumable contract, its accountable owner, related System, and lifecycle state. The contract can be OpenAPI, AsyncAPI, GraphQL, gRPC/Protocol Buffers, or another convention adopted by the organization.

In DEVOPS_BACKSTAGE, the API Catalog helps developers answer:

- Which APIs exist and what purpose do they serve?
- Which team is responsible for the contract?
- Which Component provides the API?
- Which Components are consuming the API?
- Is the API in experimental, production, or deprecated stage?
- Which contract version is currently supported?
- Which version should consumers migrate to when an API is scheduled for retirement?

The Backstage Catalog stores metadata and relationships for software discovery. It does not replace an API gateway, schema registry, runtime telemetry, or contract publishing platform. The source of truth for contracts should still live in Git or a dedicated registry; the Catalog provides a unified view and links back to that source.

## 2. Distinguishing Three Commonly Confused Versions

An API in Backstage can feature several fields containing the word "version," yet they describe different layers:

| Field | Example | Meaning |
| --- | --- | --- |
| Entity apiVersion | backstage.io/v1alpha1 | Descriptor format version of the Backstage Catalog |
| Contract version | info.version: 2.1.0 | API contract version declared inside OpenAPI/AsyncAPI |
| API specification version | openapi: 3.1.0 | Version of the OpenAPI specification standard used to author the contract |

For example, `apiVersion: backstage.io/v1alpha1` does not mean the business API is at version 1.0. It tells the Catalog to parse the descriptor using Backstage's API entity schema.

Likewise, `openapi: 3.1.0` is the version of the OpenAPI standard. The Payments API contract version is declared separately under `info.version`, such as `2.1.0`.

Meanwhile, the Catalog entity identifier is the tuple of `kind`, `namespace`, and `name`—for example, `api:default/payments-api-v2`. This is the key identifying the API entity in the Catalog, not the SemVer string of the OpenAPI document.

Do not invent a `spec.version` field expecting the Catalog to treat it as a standard version field. By default, an API entity's core fields are `spec.type`, `spec.lifecycle`, `spec.owner`, `spec.system` (optional), and `spec.definition`; contract versions live inside the definition content or in organization-defined metadata.

## 3. API Entity Structure in the Software Catalog

An API entity uses `apiVersion: backstage.io/v1alpha1` and `kind: API`. Key fields:

| Field | Required | Role |
| --- | --- | --- |
| metadata.name | Yes | Entity identifier within the namespace |
| metadata.namespace | No | Namespace; defaults to default |
| metadata.description | No | API description |
| metadata.tags | No | Keywords for search and classification |
| metadata.links | No | Links to portal, changelog, or migration guide |
| spec.type | Yes | Contract format: openapi, asyncapi, graphql, grpc... |
| spec.lifecycle | Yes | API lifecycle state |
| spec.owner | Yes | Responsible User or Group |
| spec.system | No | System to which the API belongs |
| spec.definition | Yes | Contract content matching spec.type |

Example descriptor:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
  description: API for processing payments and querying transactions
  tags:
    - payments
    - public-api
    - rest
  links:
    - url: https://docs.example.com/payments/migration
      title: Migration guide
      type: documentation
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
  definition:
    $text: ./apis/payments/openapi.yaml
~~~

`spec.owner` is the ultimately accountable group and point of contact during incidents or change requests. `spec.system` links the API to a business System. Use full references such as `group:default/payments` and `system:default/commerce` in descriptors to minimize namespace confusion.

`spec.definition` can hold contract content inline or use `$text` to load content from a file relative to the descriptor. Referencing a file keeps contracts independently reviewable and usable by CI lint/test tools.

## 4. Organizing Contracts in a Repository

For a service with multiple APIs or multiple major versions, organize files so they are easy to review without confusing sources:

~~~text
payments-api/
├── catalog-info.yaml
├── apis/
│   ├── payments/
│   │   ├── v1/
│   │   │   └── openapi.yaml
│   │   └── v2/
│   │       └── openapi.yaml
│   └── events/
│       └── asyncapi.yaml
├── docs/
│   ├── api-overview.md
│   └── migration-v1-to-v2.md
└── .github/
    └── workflows/
        └── api-contract.yml
~~~

Conventions:

- Place each contract near the service or component that owns it.
- Use directories per API name and major version when multiple major versions coexist.
- Do not overwrite old contracts when support history must be preserved; retain release tags or versioned files.
- Use `catalog-info.yaml` to declare API entities and link to the exact definition files.
- Use pull requests to review contract changes prior to publishing.

If multiple API entities reside in one repository, you can maintain separate descriptors or multi-document YAML files per Catalog conventions. What matters is that each API entity maintains a stable identity and its `definition` points to the right contract.

## 5. Setting the Contract Version in OpenAPI

OpenAPI 3.x example for Payments API v1:

~~~yaml
openapi: 3.1.0
info:
  title: Payments API
  version: 1.8.2
  description: API for payment processing
servers:
  - url: https://api.example.com/v1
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
                  $ref: '#/components/schemas/Payment'
components:
  schemas:
    Payment:
      type: object
      required:
        - id
        - amount
      properties:
        id:
          type: string
        amount:
          type: number
        currency:
          type: string
~~~

Here:

- `openapi: 3.1.0` is the OpenAPI specification version.
- `info.version: 1.8.2` is the Payments API contract version.
- `servers.url` specifies the actual base URL used by consumers.
- `paths` and `components` describe operations, requests, responses, and schemas.

When releasing compatible changes, update `info.version` according to your organization's SemVer conventions. Do not bump `info.version` while forgetting to update the actual schemas or endpoints; the version must reflect the reviewed and released contract.

If the API supports multiple deployment environments, declare server variables or separate environment documentation. Never use the Backstage URL as the API base URL; `servers` must point to the real API runtime.

## 6. Referencing a Contract from an API Entity with $text

An API entity can reference an OpenAPI file instead of embedding the full contents in the descriptor:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api-v1
  title: Payments API v1
  description: REST contract for major version 1
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
  definition:
    $text: ./apis/payments/v1/openapi.yaml
~~~

The Catalog substitutes `$text` with the contents of the referenced file and stores it in `spec.definition`. Relative paths are resolved from the directory containing the `catalog-info.yaml` descriptor.

If using URLs outside standard SCM integrations, the backend may require `backend.reading.allow` configured for the corresponding host/path. Only allowlist trusted sources; never let descriptors arbitrarily reference uncontrolled hosts.

For OpenAPI specs with many `$ref` pointers to other files, inspect your pipeline's bundling/resolution mechanism and how descriptors are processed. You can build a single bundled contract artifact so both the Catalog and consumer tools read a consistent file.

## 7. Managing SemVer and Compatibility Rules

SemVer has the form `MAJOR.MINOR.PATCH`:

| Segment | When to Increment | Example |
| --- | --- | --- |
| MAJOR | Breaking changes incompatible with consumers | 1.8.2 → 2.0.0 |
| MINOR | Backward-compatible functionality additions | 1.8.2 → 1.9.0 |
| PATCH | Backward-compatible contract bug fixes | 1.8.2 → 1.8.3 |

Specific rules must be published alongside your organization's API governance. Even seemingly compatible changes can break generated clients or clients enforcing strict validation.

Examples of changes generally considered breaking:

- Removing or renaming an endpoint, method, or operation.
- Removing a response field that consumers rely on.
- Changing the data type or semantics of a field.
- Turning an optional request parameter into a required one.
- Narrowing the set of enum values a consumer can send.
- Changing authentication, authorization, or error contracts in ways current consumers cannot satisfy.
- Changing the semantics of an operation even if the schema remains unchanged.

Changes generally considered compatible:

- Adding a new endpoint.
- Adding a new operation.
- Adding an optional request field.
- Editing descriptions or examples without altering semantics.
- Fixing implementation bugs without changing the published contract.

Be cautious when adding response fields or enum values. Clients may use strict schema validation, generated enums, or exhaustive switches, meaning additions are not always safe for every consumer. Check your compatibility policy and supported client types.

## 8. Choosing an API Versioning Strategy

Not every patch or minor bump requires creating a new API entity in the Catalog. Backstage recommends modeling major versions as separate API entities when needed, while avoiding creating entities for every minor or patch change.

| Strategy | Example | When Appropriate |
| --- | --- | --- |
| One entity per API product | `api:default/payments-api`, definition has `info.version: 1.8.2` | Only one major version is supported or the Catalog only needs to represent the current version |
| One entity per major version | `payments-api-v1`, `payments-api-v2` | Two major versions coexist and consumers need to select a contract explicitly |
| One entity per patch | `payments-api-v1-8-2` | Usually too granular and unsuitable for modeling the Catalog graph |

Example of two major versions supported in parallel:

~~~text
API entities
├── api:default/payments-api-v1
│   ├── contract info.version: 1.8.2
│   └── lifecycle: deprecated
└── api:default/payments-api-v2
    ├── contract info.version: 2.1.0
    └── lifecycle: production
~~~

Each major version has its own contract, consumer relations, and deprecation plan. Minor/patch releases continue to be tracked via `info.version`, Git tags, release notes, or an API registry.

## 9. Distinguishing Catalog Lifecycle from Contract Version

`spec.lifecycle` describes the lifecycle state of the API entity. It does not replace the contract version:

| Lifecycle | Meaning |
| --- | --- |
| experimental | API under experimentation without full stability commitments |
| production | API maintained and supported as an official interface |
| deprecated | API at the end of its lifecycle and subject to future sunsetting |

The Catalog accepts other lifecycle values defined by your organization's taxonomy, though the three above are the most common. Clearly define the meaning, transition criteria, and owner responsibilities for each state.

For instance, an API may still carry contract version `1.8.2` while its lifecycle is already `deprecated`. The contract version indicates which schema is published; the lifecycle indicates the support status of that API entity.

Backstage does not automatically transition an API to `deprecated` once a contract reaches a certain age, nor does the Catalog block runtime requests when lifecycle changes. Owners and CI/release workflows must manage transitions; the API gateway or runtime platform enforces sunset policies.

## 10. Designing a Deprecation and Sunset Process

Deprecation requires a transition period for consumers. A practical workflow includes:

1. **Announcement:** publish notice that the API/operation will be deprecated and why.
2. **Replacement designation:** identify the new major version or endpoint.
3. **Timeline publication:** state the expected sunset date.
4. **Migration guide:** provide request/response mapping tables and code examples.
5. **Consumer tracking:** identify which components still rely on the old version.
6. **Migration support:** coordinate with consumer owners and provide a test environment.
7. **Decommissioning:** execute only after policy, notice, and support conditions are met.
8. **Catalog cleanup:** update or remove the API entity from its management source once the API is truly shut down and no longer needs visibility.

You can use internal-convention annotations to publish dates and replacement APIs:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api-v1
  annotations:
    platform.example.com/sunset-date: '2027-06-30'
    platform.example.com/replaced-by: 'api:default/payments-api-v2'
  links:
    - url: https://docs.example.com/payments/v1-to-v2
      title: Migration guide
      type: documentation
spec:
  type: openapi
  lifecycle: deprecated
  owner: group:default/payments
  system: system:default/commerce
  definition:
    $text: ./apis/payments/v1/openapi.yaml
~~~

Annotations like `platform.example.com/sunset-date` and `platform.example.com/replaced-by` are examples of organization-defined metadata, not standard annotations natively understood by Backstage. They can be surfaced via custom plugins, queries, or governance reports.

### 10.1. API-Level vs. Operation-Level Deprecation

Distinguish two scopes:

- `spec.lifecycle: deprecated` marks the entire API entity in the Catalog.
- The `deprecated: true` field on an OpenAPI operation marks that specific operation as deprecated in the contract.

Example:

~~~yaml
paths:
  /legacy-payments:
    get:
      operationId: listLegacyPayments
      deprecated: true
      summary: List transactions via legacy API
      responses:
        '200':
          description: Transaction list
~~~

An API can remain in `production` lifecycle while a single operation is deprecated. Conversely, when an entire major version is being retired, transition the API entity to `deprecated` lifecycle and provide migration details.

## 11. Linking APIs with Provider and Consumer Components

API entities describe contracts; Component entities describe software implementing or consuming contracts. Backstage generates relations from Component fields:

- `spec.providesApis`: APIs provided by the Component.
- `spec.consumesApis`: APIs consumed by the Component.

Example Component Payments API providing two major versions:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
  providesApis:
    - api:default/payments-api-v1
    - api:default/payments-api-v2
~~~

A consumer component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout
  system: system:default/commerce
  consumesApis:
    - api:default/payments-api-v2
~~~

The Catalog creates `providesApi`/`apiProvidedBy` and `consumesApi`/`apiConsumedBy` relations. Consequently, owners can identify which components provide an API and which components declare they are consuming it.

Do not declare a consumption relation directly from one API entity to another as if a contract calls a contract. Consumption relations normally belong to the Component making requests.

## 12. Using the Catalog Graph to Coordinate Migrations

When `payments-api-v1` transitions to `deprecated`, the owner can query Components with a `consumesApi` relation to v1. From that list, create a migration plan per consumer team.

Example tracking table:

| Consumer | Owner | API Used | Migration Status |
| --- | --- | --- | --- |
| checkout-service | group:default/checkout | v1 | Migrating to v2 |
| invoice-service | group:default/billing | v1 | Testing |
| reporting-service | group:default/data | v2 | Migrated |
| mobile-bff | group:default/mobile | v1 | Needs release confirmation |

Catalog relations only reflect metadata declared and processed in the Catalog. They do not prove all runtime traffic is captured, nor do they guarantee the consumer list is complete if a component has omitted `consumesApis`.

To decide whether an API is ready to sunset, combine:

- The Catalog graph to identify owners and declared consumers.
- API gateway/service mesh telemetry to verify actual runtime traffic.
- Access logs or client identities to detect unregistered consumers.
- Release/deployment inventories to know which client versions are running.
- Confirmation from consumer owners per migration procedures.

Never shut down an API solely because no consumer relations remain in the Catalog; always check live traffic and consumers outside Backstage.

## 13. Managing Versions by API Format

Different formats express versions differently:

| Format | Common Location | Notes |
| --- | --- | --- |
| OpenAPI | info.version | `openapi` is the OpenAPI specification version, not the contract version |
| AsyncAPI | info.version | `asyncapi` is the AsyncAPI specification version |
| GraphQL | Schema, changelog, and schema registry releases/tags | GraphQL typically evolves by adding fields/arguments and deprecating old fields |
| gRPC/Protobuf | Package/version namespace, e.g., `payments.v1`, plus release metadata | Follow Protocol Buffers and gRPC compatibility rules |

AsyncAPI example:

~~~yaml
asyncapi: 3.0.0
info:
  title: Payment Events
  version: 2.0.1
servers:
  production:
    host: events.example.com
    protocol: kafka
channels:
  paymentCreated:
    address: payment.created
    messages:
      PaymentCreated:
        $ref: '#/components/messages/PaymentCreated'
components:
  messages:
    PaymentCreated:
      payload:
        type: object
        properties:
          paymentId:
            type: string
          amount:
            type: number
~~~

Protobuf example with package version:

~~~protobuf
syntax = "proto3";

package payments.v1;

service PaymentService {
  rpc GetPayment(GetPaymentRequest) returns (GetPaymentResponse);
}

message GetPaymentRequest {
  string payment_id = 1;
}

message GetPaymentResponse {
  string payment_id = 1;
  string status = 2;
}
~~~

Do not mechanically apply `info.version` across every format. Identify each format's official versioning mechanism, release rules, and how Catalog entities represent major versions.

## 14. CI Workflow for Checking API Contract Changes

CI must inspect contracts before updating API entities or releasing services. A pipeline can include:

~~~mermaid
flowchart TD
  PR["Pull request changing contract"]
  Lint["Lint and validate schema"]
  Diff["Compare against released contract"]
  Compat{"Breaking change?"}
  Bump["Check version bump"]
  Review["Owner/API review"]
  Test["Contract & integration tests"]
  Publish["Publish contract/release"]
  Catalog["Update API entity and relations"]
  Fail["Fail pipeline / require major version"]

  PR --> Lint --> Diff --> Compat
  Compat -->|Yes| Fail
  Compat -->|No| Bump --> Review --> Test --> Publish --> Catalog
~~~

Recommended steps:

1. **Parse/validate:** verify the contract complies with OpenAPI/AsyncAPI/GraphQL/Protobuf standards.
2. **Lint:** check naming, `operationId`, error schemas, security, and internal conventions.
3. **Diff:** compare the contract against the previously released version.
4. **Compatibility check:** classify breaking vs. non-breaking changes per policy.
5. **SemVer check:** verify MAJOR/MINOR/PATCH bump aligns with the diff result.
6. **Review:** API owner and consumer representatives review impactful changes.
7. **Test:** run contract tests, provider tests, and consumer-driven tests if applicable.
8. **Publish:** publish the contract artifact and changelog.
9. **Catalog update:** update the API entity definition, lifecycle, version metadata, and relations.

Tools like Spectral can be integrated for OpenAPI linting, or specialized diff tools for breaking-change detection. Tool outputs must be applied under organizational policy; do not assume every change flagged non-breaking by a tool is safe for all consumers.

## 15. Releasing a New Major Version

When a breaking change is needed, keep v1 and v2 running in parallel during migration:

1. Author the v2 contract and validate it independently.
2. Create API entity `payments-api-v2` with lifecycle `experimental`.
3. Link v2 to the providing Component using `providesApis`.
4. Have consumers test integration and run contract tests.
5. Once v2 meets operational readiness criteria, transition lifecycle to `production`.
6. Mark v1 as `deprecated`, adding a migration guide and sunset date.
7. Update `consumesApis` on each Component as migrations complete.
8. Monitor runtime traffic to verify no consumers still call v1.
9. Decommission v1 according to the announced schedule.
10. Remove the v1 entity from the Catalog once the source of truth no longer publishes it.

Do not rename `metadata.name` from `payments-api-v1` to `payments-api-v2` when introducing a new major API. Creating a new entity preserves relation history and allows both major versions to exist simultaneously.

## 16. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| API entity does not appear | Wrong `kind`/`apiVersion` in descriptor or missing required fields | Check `kind: API`, `spec.type`, `lifecycle`, `owner`, and `definition` |
| API definition is empty | Wrong `$text` path or backend cannot read file | Check relative path and SCM integration |
| API viewer does not show right endpoint | Missing `servers` or base URL | Declare OpenAPI `servers` or AsyncAPI `servers` |
| Catalog displays wrong version | Confused `openapi` with `info.version` or descriptor `apiVersion` | Inspect the exact version layer |
| Two major versions overwrite each other | Shared `metadata.name` | Assign distinct entity names per major version |
| Catalog has too many entities | Created entities for every patch/minor | Keep patch/minor inside contract releases; split entities only for major versions when needed |
| Consumer missing from API relations | Component has not declared `consumesApis` | Update consumer descriptor |
| Component missing as provider | Component lacks `providesApis` | Update provider descriptor |
| API marked deprecated yet traffic persists | Catalog lifecycle does not control runtime | Use telemetry and sunset procedures |
| Deleted API reappears | Source descriptor/provider still manages the entity | Update the source of truth and manage Location/provider |
| Version bumped without accurate contract update | Missing compatibility checks in CI | Add diff, SemVer policy, and contract tests |
| Consumers do not know how to migrate | Missing migration guide and replacement info | Add migration link, owner, and sunset date |

## 17. Practice Lab: Managing Payments API v1 and v2

### Objective

Create two API entities in the Catalog, manage parallel lifecycles, and coordinate consumer migration.

### Step 1 — Create Two Contracts

- `apis/payments/v1/openapi.yaml` with `info.version: 1.8.2` and server `/v1`.
- `apis/payments/v2/openapi.yaml` with `info.version: 2.0.0` and server `/v2`.
- Clearly document breaking changes in the v2 changelog.

### Step 2 — Create API Entities

Descriptor v1:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api-v1
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
  definition:
    $text: ./apis/payments/v1/openapi.yaml
~~~

Descriptor v2:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api-v2
spec:
  type: openapi
  lifecycle: experimental
  owner: group:default/payments
  system: system:default/commerce
  definition:
    $text: ./apis/payments/v2/openapi.yaml
~~~

### Step 3 — Declare Provider and Consumer

Component Payments Service provides both APIs:

~~~yaml
spec:
  providesApis:
    - api:default/payments-api-v1
    - api:default/payments-api-v2
~~~

Component Checkout currently consumes v1:

~~~yaml
spec:
  consumesApis:
    - api:default/payments-api-v1
~~~

### Step 4 — Transition Lifecycles

After v2 passes contract tests and production readiness review:

- Transition v2 from `experimental` to `production`.
- Transition v1 from `production` to `deprecated`.
- Add the sunset date annotation and migration guide link to v1.
- Notify owners of all Components consuming v1.

### Step 5 — Verify Migration

- Locate all Components with a `consumesApi` relation to v1.
- Confirm each owner has updated their descriptor.
- Cross-check the Catalog against API gateway traffic.
- Only retire v1 once organizational sunset criteria are satisfied.
- Update source descriptors and remove the legacy entity from the Catalog when appropriate.

### Test Matrix

| Test Case | Expected Result |
| --- | --- |
| API descriptor has all required fields | Entity processed by Catalog |
| `info.version` increments patch | No new Catalog entity created |
| Major v2 released | Separate API entity created if parallel major versions are needed |
| Breaking change with only a minor bump | CI rejects per SemVer policy |
| Component declares `providesApis` | Catalog creates provider relation |
| Component declares `consumesApis` | Catalog creates consumer relation |
| v1 transitions to `deprecated` | Catalog displays `deprecated` state |
| Consumers still send v1 traffic | Do not execute sunset yet |
| All consumers migrated and traffic is 0 | v1 may be retired per procedure |

## 18. API Versioning and Lifecycle Management Checklist

- [ ] Every API has an API entity with `kind: API`.
- [ ] `spec.type`, `spec.lifecycle`, `spec.owner`, and `spec.definition` are declared.
- [ ] `spec.system` is declared if the API belongs to a System.
- [ ] Descriptor `apiVersion`, contract version, and specification version are clearly distinguished.
- [ ] Contracts are versioned per format and release conventions.
- [ ] OpenAPI includes `servers`; AsyncAPI includes runtime-appropriate `servers`.
- [ ] Contract sources are managed in Git or a versioned registry.
- [ ] API entities reference the right contract files.
- [ ] Major versions have separate entities when parallel discovery and support are needed.
- [ ] Minor/patch releases do not create new Catalog entities without a clear graph requirement.
- [ ] Providing Components declare `providesApis`.
- [ ] Consuming Components declare `consumesApis`.
- [ ] CI lints, validates, diffs, and enforces SemVer.
- [ ] Breaking changes undergo API owner and consumer reviews.
- [ ] `experimental`/`production`/`deprecated` lifecycles have clear transition criteria.
- [ ] Deprecated APIs include migration guides, replacements, and sunset dates.
- [ ] Runtime telemetry is checked prior to shutting down an API.
- [ ] Catalog lifecycle is never used as a runtime request-blocking mechanism.
- [ ] The source of truth is updated before deleting an API entity.

## References

- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/): API entity structure, `spec.type`, `spec.lifecycle`, `spec.owner`, `spec.definition`, and `$text`.
- [Backstage — Creating the Catalog Graph](https://backstage.io/docs/features/software-catalog/creating-the-catalog-graph/): recommendations for modeling major API versions and Component/API relationships.
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/): `providesApi`, `apiProvidedBy`, `consumesApi`, `apiConsumedBy`, and `partOf`.
- [Backstage — Entity References](https://backstage.io/docs/features/software-catalog/references/): identifying entities by kind, namespace, and name.
- [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/): Catalog ingestion, processing, and stitching.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): HTTP API contract definition.
- [AsyncAPI Specification](https://www.asyncapi.com/docs/reference/specification/latest): message-driven API contract definition.
- [Semantic Versioning](https://semver.org/): MAJOR, MINOR, and PATCH rules.

> **Version Note:** API entities currently use `backstage.io/v1alpha1`. Fields and API viewer behavior depend on the Backstage version and installed plugins. Verify the Catalog schema, contract tooling, and organizational API gateway policies before applying production workflows.
