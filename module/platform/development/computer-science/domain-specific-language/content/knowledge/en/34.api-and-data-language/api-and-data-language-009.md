# API Documentation

An API (Application Programming Interface) is a contract published by a component so other components can use its functionality or data. **API documentation** explains that contract: what the API can do, how to call it, what permissions are required, what data it accepts, what results it returns, and how errors are handled. In a DSL (Domain-Specific Language) ecosystem, API documentation also describes the syntax, data types, constraints, and semantics provided by the compiler, runtime, or generated services.

Good API documentation helps users integrate correctly from the start, reduces back-and-forth questions, highlights incompatible changes, and promotes safe API usage. Documentation must serve diverse audiences: developers calling the API, system architects, operators, administrators, and automated tools such as SDK generators or contract validators.

When APIs are described with a DSL, the same definition can serve as the source for generating contracts, schemas, documentation, client stubs, server stubs, and tests. This approach reduces the risk of documentation drifting from the implementation, though it works well only when metadata is sufficiently rich, examples can be run or verified, and pipelines update documentation alongside API releases.

## 1. What is API Documentation?

API documentation is the collection of information describing how a consumer interacts with a provider. Documentation can include guide pages, per-operation references, data schemas, request/response examples, error descriptions, authentication policies, usage limits, and upgrade guides.

Example of an order management API:

~~~http
GET    /orders/{orderId}
POST   /orders
PATCH  /orders/{orderId}
DELETE /orders/{orderId}
~~~

Listing methods and paths alone is insufficient. Users need to know what type `orderId` has, what fields the request body contains, which fields are required, what structure the response has, which errors can occur, and what permissions are required.

### 1.1. Documentation explains the contract

The API contract defines behavior observable from the consumer side. Documentation must explain the contract in a way that lets users predict outcomes without reading the implementation.

### 1.2. Documentation is not just an endpoint list

An API may have many shared concepts: authentication, pagination, error envelopes, rate limits, version headers, idempotency, and data rules. These parts should be explained once at the API or service level and linked from individual operations.

### 1.3. Documentation and implementation

The implementation can change internally as long as the public contract is preserved. If observable behavior changes, documentation and the contract version must be updated. Documentation should not be used to rationalize actual behavior that violates the contract.

## 2. Who Uses API Documentation?

Different reader groups have different questions:

| Audience | What they need to know |
|---|---|
| API consumer/developer | How to call, input/output data, and examples |
| Solution architect | Capabilities, limits, dependencies, and integration patterns |
| Frontend/mobile developer | Requests/responses, error handling, pagination, and authentication |
| Backend developer | Contracts, schemas, semantics, and compatibility |
| Operator/SRE | Timeouts, retries, rate limits, observability, and availability |
| Security engineer | Authentication, authorization, scopes, and sensitive data |
| Product owner | Business behavior and supported constraints |
| Tooling/compiler author | Metadata, schemas, and code-generation rules |

### 2.1. Start from the reader's task

Readers generally do not want to know which classes organize the implementation. They want to complete a task: create an order, list items, update a status, or receive events. Documentation should be organized by tasks and resources while still providing detailed per-operation references.

### 2.2. Distinguish tutorials, guides, and references

- **Tutorial:** step-by-step walkthrough to complete a first task.
- **How-to guide:** solves a specific need, such as filtering a list or handling webhooks.
- **Reference:** complete description of operations, parameters, requests, responses, errors, and schemas.
- **Conceptual guide:** explains models, terminology, and design decisions.

These content types complement one another. References are precise, yet do not replace tutorials for newcomers; tutorials are easy to follow, yet cannot cover every edge case.

## 3. Contract-First and Documentation-First

With contract-first, teams design the API contract first and then implement providers and consumers against that contract. Documentation-first extends this approach by writing usage flows, examples, and descriptions before implementation is finished.

Conceptual workflow:

~~~text
Use cases and domain model
          |
          v
API contract / DSL definition
          |
          +----------+
          |          |
          v          v
     Implementation  Documentation
          |          |
          +----+-----+
               |
               v
        Contract validation
               |
               v
        Release API and docs
~~~

### 3.1. Benefits

- Consumers can review the API before the provider finishes.
- Teams catch awkward field names, data types, or semantics early.
- Server stubs, client SDKs, and tests can be generated from the same contract.
- Documentation and implementation share a single source of definition.
- Breaking changes can be caught in reviews and CI.

### 3.2. What contracts cannot decide alone

A contract can describe types and responses, yet business decisions are still needed—such as which state transitions are allowed, how long idempotency remains valid, whether data is strongly or eventually consistent, or when an operation is considered complete. These semantics must be written explicitly.

### 3.3. Contracts are not implementation details

Do not expose table names, internal classes, or storage structures if consumers do not need to depend on them. Contracts should maintain an abstraction level appropriate for long-term supportability.

## 4. Structure of an API Documentation Suite

An API documentation suite can be organized into the following sections:

1. Overview: what problem the API solves and who it is for.
2. Getting started: registration, credentials, and the first request.
3. Authentication and authorization: how to authenticate and permissions.
4. Core concepts: resources, identifiers, states, and terminology.
5. API reference: operations, parameters, requests, and responses.
6. Data models: schemas, fields, enums, and constraints.
7. Errors: error codes, structures, and remediation.
8. Guides: pagination, filtering, webhooks, uploads, or workflows.
9. Limits: rate limits, payload limits, timeouts, and quotas.
10. Versioning: compatibility, deprecation, and migration.
11. Changelog: changes by release.
12. Support: status page, contacts, and issue-reporting process.

### 4.1. Overview

The overview should answer what purpose the API serves, what capability groups exist, which base URLs or protocols are used, whether a sandbox environment is available, and where readers should start.

### 4.2. Getting started

Getting started should take readers from an unconfigured state to their first successful request. Guides need prerequisites, how to obtain credentials, installing an SDK or sending an HTTP request, and how to recognize a successful result.

### 4.3. API reference

References should have a consistent structure across all operations so readers can compare easily and machines can render UIs.

### 4.4. Guides and conceptual docs

Guides explain workflows spanning multiple endpoints. Conceptual docs explain ideas such as idempotency, asynchronous operations, resource lifecycles, or consistency models.

## 5. Describing an API Operation

Each operation should have a minimum set of information:

| Attribute | Content |
|---|---|
| Operation ID | Unique, stable identifier |
| Name and summary | Concise action description |
| Description | Detailed behavior and semantics |
| Method/route | HTTP method and path, or RPC method |
| Parameters | Path, query, header, cookie, or input arguments |
| Request body | Schema, media type, and requiredness |
| Responses | Status/result, headers, and body schema |
| Authentication | Mechanisms and required permissions |
| Errors | Possible errors |
| Examples | Request, response, and error scenarios |
| Limits | Timeouts, payload size, rate limits, or pagination caps |
| Lifecycle | Stable, beta, deprecated, or sunset |

### 5.1. Operation ID

Operation IDs must be unique within the API scope and stable across builds if the contract has not changed. SDK generators can use them to derive method names; tests and telemetry can use them as identifiers.

### 5.2. Summary and description

Summaries should be short and describe the action. Descriptions explain effect, conditions, side effects, permissions, consistency, and special cases.

Example:

**Summary:** Create a new order.

**Description:** Creates an order in the PENDING state. The request requires at least one line item. The operation supports an idempotency key so clients can retry safely within the published retention window.

### 5.3. Method and route

For REST, the method and route describe the operation on a resource. Documentation must specify which path parameter identifies the resource and whether the method reads, creates, replaces, or partially updates the resource.

### 5.4. Side effects

Operations can create data, send notifications, charge money, or trigger workflows. Side effects must be documented so consumers do not assume a request only affects the response.

### 5.5. Synchronous and asynchronous

An operation can complete immediately or return a job/resource for background processing. If asynchronous, describe how to check status, completion events/webhooks, and behavior when a job fails.

## 6. Describing Parameters

Parameters can live in path, query, header, cookie, or RPC inputs. Each parameter should include name, location, type, requiredness, default, constraints, and meaning.

Example:

| Parameter | Location | Type | Required | Description |
|---|---|---|---|---|
| `orderId` | Path | `OrderId` | Yes | Order identifier |
| `expand` | Query | `String[]` | No | Relations to expand |
| `If-Match` | Header | `ETag` | No | Version-based conditional update |
| `Idempotency-Key` | Header | `String` | Per policy | Key identifying retry operations |

### 6.1. Path parameters

Path parameters typically identify a resource or sub-element. Describe format, uniqueness scope, case sensitivity, and handling of non-existent IDs.

### 6.2. Query parameters

Query parameters typically control filtering, sorting, pagination, projection, or expansion. Specify syntax, types, defaults, limits, and how multiple values combine.

### 6.3. Header parameters

Headers can control content negotiation, conditional requests, tracing, idempotency, or versioning. Documentation should distinguish client-supplied headers from server-returned headers.

### 6.4. Required, optional, and default

Do not merely write "optional." Explain whether omitting a parameter causes the server to apply a default, skip filtering, or pick another behavior. If a default changes across versions, that can be a semantic breaking change.

### 6.5. Encoding and format

For dates, timestamps, decimals, binary data, or enums, documentation must state exact formats—for example, whether timestamps use ISO 8601 UTC or allow offsets, and whether decimals use JSON numbers or strings to preserve precision.

## 7. Request Bodies and Data Schemas

Request schemas describe the data structure sent by consumers. Distinguish objects, arrays, scalars, enums, unions, and references to shared schemas.

Order creation request example:

~~~json
{
  "customerId": "cus-204",
  "items": [
    {
      "productId": "prd-18",
      "quantity": 2
    }
  ],
  "currency": "VND"
}
~~~

### 7.1. Field descriptions

Each field should have a brief description, type, requiredness, constraints, format, and example. Field names alone do not convey business meaning.

### 7.2. Required and optional fields

Required means consumers must send the field per the contract. Optional means it may be omitted. Distinguish optional from nullable: a field may be omitted, may appear as `null`, or both depending on the schema.

### 7.3. Nullability

For instance, `middleName` may be optional yet required to be a string if sent; or it may accept `null` to clear the value. These two semantics differ and must be documented clearly.

### 7.4. Constraints

Constraints can include min/max, length, patterns, formats, uniqueness, enum values, and cross-field relationships. Provide both machine-readable rules and human-readable descriptions.

### 7.5. Reusable schemas

Types such as `Money`, `Address`, `Error`, and `Page<T>` can be reused across multiple operations. Documentation should provide dedicated schema pages linked from individual requests/responses to avoid duplicating descriptions.

### 7.6. Composition

Schemas can inherit or compose using constructs like `all-of`, `one-of`, or discriminated unions. Documentation must explain how concrete variants are identified, especially when payloads contain multiple resource kinds.

## 8. Responses and Statuses

Response documentation must describe observable success and failure outcomes.

Order creation response example:

~~~json
{
  "id": "ord-901",
  "status": "PENDING",
  "currency": "VND",
  "total": {
    "amount": "250000",
    "currency": "VND"
  },
  "createdAt": "2026-11-15T03:15:00Z"
}
~~~

### 8.1. Success responses

For each response, describe the status code or result type, schema, headers, return conditions, and fields that may be absent.

### 8.2. Partial responses

An API can return abbreviated data, optionally expanded fields, or partial results. Documentation must explain which fields may be omitted and how to recognize an incomplete response.

### 8.3. Empty responses

Operations such as delete or update may return responses without a body. State the status code, headers, and whether clients should read a body.

### 8.4. Asynchronous responses

If an operation returns `202 Accepted`, documentation must describe the job ID, status-check URL, terminal states, polling retries, and completion events/webhooks if available.

### 8.5. Consistency

After creating or updating a resource, the API may return the committed state while read replicas or search indexes have not yet caught up. If eventual consistency applies, describe the expected propagation window or conditions for observing new data.

## 9. Error Documentation

Consumers need to know which errors can occur and how to handle them. Documentation should distinguish request, authentication, permission, conflict, limit, business, and system errors.

Error response example:

~~~json
{
  "error": {
    "code": "ORDER_NOT_FOUND",
    "message": "The requested order does not exist.",
    "requestId": "req-71a2",
    "details": {
      "orderId": "ord-901"
    }
  }
}
~~~

### 9.1. Stable error codes

Clients should rely on machine-readable codes rather than parsing free-form messages. Messages may be improved or localized without changing the contract.

### 9.2. HTTP statuses and domain errors

HTTP status represents the protocol outcome category; error code describes the specific business cause. For example, multiple domain errors can share status `409 Conflict` while having distinct codes.

### 9.3. Retryability

Documentation should state which errors are retryable, which require fixing the request, and which require waiting or contacting support. Do not advise retrying every `5xx` or timeout without idempotency.

### 9.4. Validation errors

Validation errors should pinpoint the invalid field or path, expected constraint, and rejected value when displaying it is safe.

### 9.5. Request IDs

Request IDs help support and operators locate server logs. Documentation must state whether clients obtain the ID from a response header or body and instruct them to include it when reporting issues.

## 10. Authentication and Authorization

API documentation must describe how requests are authenticated and which permissions each operation requires.

Common mechanisms:

- API keys.
- Bearer tokens/OAuth 2.0.
- OpenID Connect.
- Mutual TLS.
- Service accounts or workload identities.

### 10.1. Authentication

Authentication identifies who the client or user is. Documentation must specify how to obtain credentials, where to pass them, lifetimes, refresh flows, and revocation.

### 10.2. Authorization

Authorization determines what a principal is permitted to do. Scopes, roles, resource ownership, or policies can be used. Each operation should list required scopes or permissions.

### 10.3. Request example with bearer token

~~~http
GET /v1/orders/ord-901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Placeholders must be clearly marked, and real tokens must never appear in documentation or test fixtures.

### 10.4. Credential safety

Do not put real secrets in examples, screenshots, logs, or URL queries. Guides should recommend secret managers or environment variables on clients/servers as appropriate.

### 10.5. Sandbox credentials

If a sandbox exists, distinguish sandbox credentials from production credentials, base URLs, synthetic data, and test-environment limits.

## 11. Rate Limits, Timeouts, and Retries

APIs may limit request counts, payload sizes, processing times, and concurrency.

### 11.1. Rate limits

Documentation must describe limits by principal, API key, tenant, or endpoint; time windows; responses when exceeded; and headers reporting remaining quota if provided.

### 11.2. Retry policy

Clients should retry with exponential backoff and jitter when errors are known to be transient. For creation or payment operations, idempotency keys are required to prevent duplicate effects.

### 11.3. Timeouts

Distinguish client timeouts, server processing timeouts, and asynchronous job deadlines. If a client times out, the server may still complete the operation; documentation must explain how to check status before resending.

### 11.4. Idempotency

Idempotency keys allow identifying retries of the same operation. Documentation must describe key scope, retention duration, behavior when the same key is sent with a different payload, and the response returned on replay.

### 11.5. Pagination limits

For list APIs, state default/maximum page sizes, offset vs. cursor, how to fetch subsequent pages, and the meaning of total counts. Link to a shared pagination guide when helpful.

## 12. Webhooks and Event APIs

Not all APIs are called directly by consumers. Webhooks or event APIs let providers push notifications when an event occurs.

Webhook documentation must describe:

- Event types and payload schemas.
- How to register an event-receiving endpoint.
- How to verify signatures or sender identity.
- Retries and acknowledgement timeouts.
- Ordering, duplicate delivery, and idempotency.
- How to replay or retrieve missed events.
- Event schema versioning and deprecation.

### 12.1. Webhook signatures

Providers can sign payloads with a secret so consumers verify origin and integrity. Documentation must specify the algorithm, headers, canonicalization, and replay protection.

### 12.2. Duplicate delivery

Webhooks are often redelivered if the provider does not receive an acknowledgement. Consumers should deduplicate by event ID and handle deliveries idempotently.

### 12.3. Acknowledgement

Documentation must state which status codes count as successful receipt, maximum response time, and whether the provider retries on `4xx` or `5xx` responses.

### 12.4. Event schemas

Event APIs need dedicated documentation for event types, versions, envelopes, correlation, and causation metadata. Do not document webhooks as simple REST callbacks if semantics involve complex ordering or delivery guarantees.

## 13. REST, RPC, and GraphQL API Styles

Documentation must reflect the actual communication model.

### 13.1. REST

REST-style APIs are typically organized around resources and HTTP methods. Documentation needs to describe resource identities, representations, status codes, headers, pagination, filtering, and conditional requests.

### 13.2. RPC

RPC describes operations or methods. Documentation needs to emphasize input/output types, error models, timeouts, streaming, and call semantics.

### 13.3. GraphQL

GraphQL documentation typically centers on schema types, fields, queries, mutations, subscriptions, arguments, and directives. Documentation must explain nullability, resolver behavior, pagination conventions, and field-level authorization if applicable.

### 13.4. Event-driven APIs

Event-driven contracts describe channels/topics, producers, consumers, event schemas, delivery, and ordering. Consumers must know that events can arrive late, duplicated, or out of order.

### 13.5. Do not force every API into one mold

REST, RPC, GraphQL, and event APIs have different semantics. Shared principles for schemas, examples, security, and versioning can apply, while the reference structure should suit the protocol.

## 14. Documenting Data and Domain Models

In API and data DSLs, schemas are often the centerpiece of documentation. Data types should be described at a level humans understand, not merely as underlying primitive types.

Example:

~~~text
type Money {
    amount: Decimal
    currency: CurrencyCode
}

type OrderStatus =
    PENDING | PAID | SHIPPED | CANCELLED
~~~

Documentation should explain:

- Which precision/scale and rounding convention `amount` uses.
- Whether `currency` uses ISO codes or a custom value set.
- Which state transitions `OrderStatus` permits.
- Which fields are client-writable and which are server-managed only.
- Which fields may be `null` or absent.

### 14.1. Identifiers

IDs need explicit format, uniqueness scope, and semantics. Do not assume IDs increment sequentially or encode business data unless the contract guarantees it.

### 14.2. Enums

Enums must describe the meaning of each value and behavior when the server adds new values. Clients should handle unknown enums safely if the API permits extension.

### 14.3. Date/time

Distinguish date-only, local date-time, and instant. Specify timezone, format, precision, and daylight saving handling if applicable.

### 14.4. Decimals and money

For currency, document currency, precision, rounding, and JSON representation. If strings represent decimals, explain why and specify the format.

### 14.5. Binary and files

Uploads/downloads must document content types, maximum sizes, streaming, checksums, multipart structure, and temporary URL expirations if used.

## 15. Runnable Request/Response Examples

Examples are one of the most valuable parts of API documentation. Good examples show both syntax and behavior.

### 15.1. Requests with curl

~~~bash
curl --request POST \
  --url https://api.example.test/v1/orders \
  --header "Authorization: Bearer $API_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Idempotency-Key: order-create-2026-001" \
  --data '{
    "customerId": "cus-204",
    "items": [
      {"productId": "prd-18", "quantity": 2}
    ],
    "currency": "VND"
  }'
~~~

Examples should use fake domains and credential placeholders. When copy-pasted, readers should know which base URL, token, and IDs to substitute.

### 15.2. Success responses

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord-901

{
  "id": "ord-901",
  "status": "PENDING",
  "createdAt": "2026-11-15T03:15:00Z"
}
~~~

### 15.3. Error responses

~~~http
HTTP/1.1 422 Unprocessable Entity
Content-Type: application/json

{
  "error": {
    "code": "INVALID_QUANTITY",
    "message": "Quantity must be greater than zero.",
    "requestId": "req-71a2"
  }
}
~~~

### 15.4. Minimal and complete examples

Minimal examples help beginners start quickly. Complete examples should show optional fields, pagination, error handling, or complex cases. Both should be clearly labeled.

### 15.5. Example values and synthetic data

Examples should use synthetic data consistent across pages and contain no real personal data. If formats have special rules, examples must conform to schemas so they can be used in contract tests.

## 16. Generating Documentation from a DSL

When API contracts are declared in a DSL, compilers or documentation generators can produce references automatically.

Illustrative syntax example:

~~~text
@apiGroup("Orders")
@summary("Create an order")
@description("Creates a new order in PENDING state.")
@security(scope = "orders.write")
@idempotency(required = true, ttl = 24h)
operation createOrder {
    method POST
    path "/v1/orders"
    request CreateOrderRequest
    response 201 Order
    errors [400, 401, 403, 409, 422]
}
~~~

Annotations supply metadata for the documentation generator. The grammar and metamodel can validate schema names, response types, operation IDs, and references.

### 16.1. Documentation comments

Descriptions can be attached to operations, types, or fields via structured comments or annotations. Define which comments are retained in the metamodel and how they link to generated docs.

### 16.2. Typed metadata

Attributes such as `deprecated`, `since`, `security`, `rateLimit`, and `example` should be strongly typed rather than free-form strings. Compilers can validate them and generators can render them uniformly.

### 16.3. Source of truth

Clarify whether the DSL contract or the implementation is the source of truth. If contract-first, implementations must be checked against the contract. If reverse-generated from code, provide mechanisms for metadata that cannot be inferred from source.

### 16.4. Do not let annotations replace explanations

Machine-readable metadata can generate tables and schemas, but extended semantics like eventual consistency, side effects, or retry behavior still require prose and examples.

## 17. OpenAPI, AsyncAPI, and Interchange Formats

Machine-readable description formats enable sharing API contracts with external tools.

### 17.1. OpenAPI

OpenAPI is commonly used to describe HTTP APIs: paths, operations, parameters, request bodies, responses, schemas, security schemes, and metadata. From a DSL contract, generators can emit OpenAPI documents for use with documentation UIs, client generators, and contract tooling.

### 17.2. AsyncAPI

AsyncAPI describes asynchronous APIs such as message channels, operations, servers, message schemas, and security. It fits event/message-driven contracts better than forcing everything into HTTP endpoints.

### 17.3. Schema formats

JSON Schema or equivalent schema formats can represent objects, properties, constraints, and composition. Define the supported subset and semantics when translating from the DSL to the schema format.

### 17.4. Mappings are not always one-to-one

A DSL may contain domain types or semantics not directly expressible in OpenAPI/AsyncAPI. Generators may need extension metadata, supplemental descriptions, or warnings about limitations. Never silently drop important constraints.

### 17.5. Validating generated contracts

Generated OpenAPI/AsyncAPI documents must be parsed and validated with appropriate tools. New contracts can be compared against previously published contracts to catch breaking changes.

## 18. API Documentation in IDEs and Developer Portals

Documentation can be surfaced through websites, IDEs, command lines, or internal portals.

### 18.1. Reference sites

Reference sites should support searching by operation, schema, tag, and error code. Navigation should allow jumping from endpoints to schemas, from schemas to operations using them, and back.

### 18.2. IDE integration

IDEs can show documentation on symbol hover or during completion. If the DSL is the contract source, a language server can surface descriptions, types, examples, and deprecation metadata directly in the editor.

### 18.3. Developer portals

Portals can consolidate API catalogs, owners, environments, access requests, status, changelogs, and documentation. Access controls must separate internal content from public content.

### 18.4. Try it out

Interactive consoles let readers send sample requests. They need sandboxes, fake data, limited credentials, and prominent warnings if operations have side effects. Never point interactive consoles to production by default.

### 18.5. Search and deep links

Each operation and schema should have a stable URL for sharing in issues, code reviews, and support tickets. Search should recognize domain terms and common aliases.

## 19. Docs as Code

Docs as Code manages documentation using workflows similar to source code: stored in version control, reviewed via pull requests, validated in CI, and released by version.

### 19.1. Benefits

- Documentation changes have history and reviewers.
- Docs can be versioned alongside the API.
- Links, examples, and generated references can be checked automatically.
- Contracts and prose can be reviewed in the same pull request.
- Release notes are easy to derive from merged changes.

### 19.2. Repository organization

Docs can live in the same repository as the DSL/API contract or in a dedicated repository. Co-location keeps releases synchronized; a separate repository can fit when multiple APIs share one portal.

### 19.3. Reviewing documentation changes

Reviewers should check whether changes reflect actual behavior, whether examples run, whether breaking changes are called out, and whether security guidance is sound.

### 19.4. Generated vs. handwritten content

Generated references should be marked so manual edits are not overwritten. Conceptual and how-to prose can be handwritten while linking to exact operations/schemas.

## 20. Versioning and Compatibility of Documentation

Documentation must reflect the API version consumers actually use.

### 20.1. Versioned docs

Documentation can be served for supported versions, such as `/docs/v1` and `/docs/v2`. Default pages should indicate the latest version and the support status of older versions.

### 20.2. Breaking changes

Changes that can break consumers:

- Removing an operation or field.
- Renaming or changing a field's type.
- Making an optional field required.
- Changing semantics or side effects.
- Changing error codes or status behavior.
- Narrowing accepted enum values.
- Changing default or pagination behavior.

Not every additive change is safe: clients may fail on new enum values or new fields if parsers/SDKs are strict.

### 20.3. Deprecation

When an operation or field is scheduled for removal, documentation must state its deprecated status, deprecation start version, replacement option, and sunset date if determined.

### 20.4. Migration guides

Migration guides should include before/after examples, code changes, data migration steps, and ordered rollout instructions. For multi-service APIs, clarify the overlap period between older consumers and newer providers.

### 20.5. Changelogs

Changelogs should categorize Added, Changed, Deprecated, Removed, Fixed, and Security items. Each entry should link to the relevant operation or schema.

## 21. Testing API Documentation

Documentation should be tested as part of the product.

Common checks:

1. Contract DSL parses and validates.
2. Generated OpenAPI/AsyncAPI/schemas are valid.
3. Operation IDs and schema references have no duplicates or dangling links.
4. Request/response examples match schemas.
5. Code samples run inside a sandbox or test harness.
6. Internal links and external references resolve.
7. Error codes in docs match the implementation contract.
8. Authentication scopes are completely documented.
9. Breaking changes are detected relative to the previous release.
10. Versioned documentation points to the matching API version.
11. Secrets or sensitive data do not appear in examples.
12. Generated docs build reproducibly.

### 21.1. Example validation

JSON examples can be parsed and validated against schemas. Code samples can run in CI using fake test credentials. This prevents stale or syntactically broken examples.

### 21.2. Contract tests

Contract tests confirm providers return responses matching the contract and consumer expectations. When APIs are generated from a DSL, the same schemas can generate test fixtures.

### 21.3. Link checking

Internal links must be verified whenever operations are renamed or versions change. Stable deep links prevent broken cross-references.

### 21.4. Accessibility

Documentation pages need proper heading hierarchies, readable tables, language-tagged code blocks, descriptive link labels, and keyboard/screen-reader usability. Information must not be conveyed solely by color.

## 22. Quality of Examples and Guides

Good examples must:

- Demonstrate a realistic task.
- Use fake yet valid data.
- Include all required headers and parameters.
- Show both success responses and key errors.
- Mark values that need replacement.
- Contain no real credentials.
- Align with the schema and version.

### 22.1. From simple to complete

Start with minimal examples so newcomers grasp structure, then expand to filtering, pagination, retries, or error handling.

### 22.2. Explain why

Do not just provide code. Explain why an idempotency key is needed, why a field is required, or when to choose cursor pagination over offset pagination.

### 22.3. Clearly mark placeholders

Placeholders like `<access-token>`, `YOUR_API_KEY`, or `$API_BASE_URL` should stand out. Avoid examples that look like real values yet cannot actually be used.

### 22.4. Error examples

Error examples help users design error handling. Include validation, authentication, authorization, not found, conflict, rate limit, and transient failure examples where relevant.

## 23. Governance and Ownership

API documentation needs designated owners. Without ownership, existing operations go un-updated when implementations evolve.

### 23.1. API owners

Each API or domain should have an owner responsible for contracts, documentation, versioning, and deprecation. Owners should be recorded in catalogs or metadata.

### 23.2. Review policy

Changes to public contracts require reviews from owners and impacted consumers. Security changes may require security review; breaking changes require a migration plan.

### 23.3. Publication policy

Not every API is public. Portals can classify public, partner, internal, and experimental APIs, each with its own review and access requirements.

### 23.4. Support lifecycle

Documentation should indicate whether an API is experimental, beta, stable, deprecated, or sunset. Each state needs clear meaning and transition criteria.

## 24. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Listing endpoints only | Users do not know schemas and semantics | Describe requests, responses, errors, and examples |
| Writing docs after implementation | Contracts and docs drift apart | Use contract-first or docs-as-code |
| Describing fields by name only | Business meaning is unclear | Document types, constraints, nullability, and examples |
| Not distinguishing optional/null | Consumers send or read data incorrectly | Clarify absent, `null`, and defaults |
| Lacking an error catalog | Clients cannot handle errors reliably | Use stable error codes and retry guidance |
| Unrunnable examples | Users waste time fixing samples | Validate examples in CI |
| Putting real secrets in samples | Credentials can be leaked | Use placeholders and sandbox credentials |
| Omitting rate limits/timeouts | Clients retry improperly or overload servers | Publish limits and retry semantics |
| Not versioning docs | Users on old versions read new contracts | Maintain docs per API version |
| Generated docs dropping semantics | Machine-generated docs miss critical rules | Supplement with prose and typed metadata |
| Lacking owners | Docs go stale with nobody updating them | Assign ownership and review policies |
| Not checking breaking changes | Consumers break after releases | Contract diffs and compatibility gates |

## 25. Comprehensive Example: Declaring an API and Docs in a DSL

Illustrative example of an API resource:

~~~text
@api(version = "v1")
@tag("Orders")
service OrderApi {

    @summary("Get an order")
    @description("Returns an order visible to the authenticated caller.")
    @security(scope = "orders.read")
    operation getOrder {
        method GET
        path "/orders/{orderId}"
        pathParam orderId: OrderId required
        response 200 Order
        errors [401, 403, 404]
    }

    @summary("Create an order")
    @description("Creates a new order in PENDING state.")
    @security(scope = "orders.write")
    @idempotency(required = true, ttl = 24h)
    operation createOrder {
        method POST
        path "/orders"
        request CreateOrderRequest
        response 201 Order
        errors [400, 401, 403, 409, 422]
    }
}

type CreateOrderRequest {
    customerId: CustomerId required
    items: OrderItem[] minItems(1) required
    currency: CurrencyCode required
}

type Order {
    id: OrderId
    status: OrderStatus
    total: Money
    createdAt: Instant
}
~~~

A documentation generator can produce the service page, per-operation pages, schema references, security summary, and example skeletons from metadata. Authors add prose covering semantics, retries, and consistency.

### 25.1. Generated operation page

The `createOrder` page can display method/path, `orders.write` scope, idempotency requirement, request schema, `201` response, error codes, and curl/JSON examples.

### 25.2. Generated schema page

The `CreateOrderRequest` page explains `customerId`, `items`, `currency`, requiredness, and `minItems(1)`. The `Order` page explains ID, status, total, and `createdAt`.

### 25.3. Contract checks

CI can parse the DSL, generate OpenAPI, validate schemas and examples, and diff against the previous contract version. If an operation is removed or field requiredness changes, the pipeline requires a breaking-change review.

## 26. Content Checklist for an Operation

Before publishing an operation, documentation should answer:

- What task does the operation solve?
- What is the method/path or RPC name?
- Which parameters are required, and what are their types and formats?
- Does the request body have a valid schema and example?
- What status, headers, and body does a successful response include?
- Are there asynchronous behaviors or side effects?
- Which error codes can occur?
- Which errors are retryable, and is an idempotency key needed?
- What authentication and scopes are required?
- What are the rate limits, timeouts, and payload limits?
- Are pagination/filtering/sorting semantics described?
- What are the version, lifecycle, and deprecation status?
- Are there links to schemas, guides, and the changelog?

This checklist keeps reference structures consistent; it does not replace reviewing semantics and reader experience.

## 27. API Documentation Design Principles

When building documentation for a DSL/API, apply these principles:

1. **Write for user tasks.** Combine tutorials, guides, concepts, and references.
2. **Treat the contract as the source definition.** Docs must match supported behavior.
3. **Document requests and responses completely.** Include types, formats, requiredness, nullability, and constraints.
4. **Explain business semantics.** Document side effects, consistency, state transitions, and async behavior.
5. **Use stable error codes.** Distinguish fixable errors, retryable errors, and permission errors.
6. **Publish security clearly.** Authentication, scopes, credential handling, and sensitive data.
7. **Provide verifiable examples.** Requests, responses, errors, and code samples must match the contract.
8. **Auto-generate structured sections.** Use DSL metadata/schemas to produce references and machine-readable specs.
9. **Add prose for semantics.** Do not expect generators to infer every business rule.
10. **Version documentation.** Tie docs to API releases and migration guides.
11. **Test docs in CI.** Validate schemas, examples, links, and compatibility.
12. **Assign owners and reviews.** Every API needs someone accountable for maintenance.
13. **Protect test environments.** Use sandboxes and synthetic credentials; never run destructive examples on production.
14. **Maintain good navigation and accessibility.** Search, deep links, headings, and code samples must be usable.

## 28. Conclusion

API documentation explains the contract between provider and consumer: what operations do, what data they accept, what results they return, what permissions they require, and how errors are handled. A useful documentation suite combines an overview, getting started, conceptual guides, operation references, data schemas, examples, security, limits, versioning, and changelogs.

In a DSL ecosystem, contracts can serve as the source for generating documentation, schemas, SDKs, and tests. This reduces drift, yet does not eliminate the need to explain business semantics in prose and examples. Documentation must be versioned, reviewed, tested, and released alongside the API; generated content must be verified and supplemented wherever metadata cannot capture full behavior.

When documentation is treated as part of the API contract with clear ownership, consumers integrate more safely, teams detect breaking changes earlier, and APIs have a far more manageable lifecycle.
