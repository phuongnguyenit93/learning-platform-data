# Design Guidelines, Automated Checks, and REST API Contract Review

An API can pass unit tests and still frustrate integrators: endpoints use verbs in URIs instead of nouns, the same error returns inconsistent JSON shapes, `POST` creates an order without `Location`, `401` omits `WWW-Authenticate`, or changing a response property from `string` to `number` breaks legacy clients. Relying solely on manual visual checks on release day leaves each team applying its own conventions, and contract-breaking changes are caught only after clients have already integrated.

**Design guidelines** define what an API *should look like*; **automated checks (linting, schema validation, compatibility checks, contract tests)** turn machine-checkable rules into mandatory gates; **contract review** resolves what machines cannot: business meaning, safety, upgradability, and developer experience. These three practices reinforce one another rather than serving as three labels for the same task.

This lesson belongs to the **Documentation and Developer Experience** chapter of the `INTEGRATION_API_REST` module: designing REST APIs around resources, URIs, HTTP methods/statuses, clear data contracts, pagination, caching, idempotency, OpenAPI, authentication, authorization, errors, and testing with Java/Spring or equivalent stacks. The running example is `orders-api` serving web, mobile, and partner clients: `GET /v1/orders`, `GET /v1/orders/{orderId}`, `POST /v1/orders`, `PATCH /v1/orders/{orderId}`. Exercises and tools are **illustrative patterns**—no single ruleset fits every organization.

## 1. Learning Objectives

After this lesson, learners can:

1. Build an **API style guide** with severity levels, good/bad examples, and rules covering URIs, methods, statuses, headers, media types, pagination, authentication, errors, and versioning.
2. Author an OpenAPI 3.1 contract consistently describing requests/responses, statuses, headers, schemas, security, and examples.
3. Distinguish **valid OpenAPI**, **lint-clean**, **backward-compatible**, and **server runtime conformance**.
4. Use linters such as Spectral, govern internal rules, report findings on PRs, and build CI quality gates with explicit exception paths.
5. Assess backward compatibility impact on existing clients, including changes that appear to be "docs-only edits".
6. Write contract/conformance tests with Java/Spring MockMvc and live HTTP, covering authentication, authorization, idempotency, and error handling.
7. Run risk-based reviews, capturing decisions, evidence, and rollout/rollback plans prior to API publication.

## 2. Why Must Guidelines Be Tied to the API Lifecycle?

Suppose three teams build parts of `orders-api`:

- Team A writes `GET /v1/orders/{id}`, returning `404` when absent and `application/problem+json` for errors.
- Team B writes `POST /v1/getOrder`, returning `200` with `{"success":false,"error":"NOT_FOUND"}`.
- Team C requires `X-Api-Key` on certain routes while OpenAPI documents only OAuth bearer auth.

Each piece of code works in isolation, yet SDKs/clients need custom branches everywhere, docs become unpredictable, monitoring loses uniformity, and server changes turn risky. Good guidelines create **predictability** for API users; good quality gates catch divergence **early**, before clients depend on quirks.

### 2.1. Four Assurance Layers

| Layer | Question to answer | Example | Implementation layer |
|---|---|---|---|
| **Design guide** | What patterns should URIs, methods, errors, pagination, auth follow? | "Resources are plural nouns; use `PATCH` for partial updates" | Style docs, ADRs, examples |
| **Static checks** | Is the spec valid and complete on machine-checkable parts? | Every operation has `operationId`, 401/403 responses documented, schemas typed | OpenAPI parser/schema validator, linter |
| **Compatibility checks** | Could a contract change break existing clients? | Removed response field, changed field type, dropped status/header, tightened auth | Diff two OpenAPI versions, versioning policy |
| **Runtime conformance** | Does the API actually return what the published contract promises? | `POST` returns `201` with `Location`, 401 includes challenge | MockMvc, integration tests, consumer/provider tests |

**Contract review** cuts across all four layers: humans decide whether to introduce a new method, response, or semantic rule; an automated rule cannot judge whether "CONFIRMED orders may be canceled" makes business sense.

```mermaid
flowchart LR
    A[API proposal & style guide] --> B[OpenAPI draft]
    B --> C[Parse + schema validation]
    C --> D[Lint: design/security/documentation]
    D --> E[Compatibility diff]
    E --> F[Human contract review]
    F --> G[Implementation + provider tests]
    G --> H[Consumer/smoke tests]
    H --> I[Release + observability]
    I -. Feedback/ADR .-> A
```

Never treat "OpenAPI valid" as proof that an API meets standards. For instance, the spec below is syntactically valid yet miserable to use:

```yaml
paths:
  /v1/doAction:
    post:
      responses:
        "200":
          description: OK
```

It reveals nothing about the action, request body, auth, response body, or error contract. A linter can flag missing `operationId`, tags, schemas, or security, yet reviewers still must validate **resources and semantics**.

### 2.2. Rule ID, Rationale, Severity, and Exception Handling

A rule should have clear structure:

| Attribute | Example |
|---|---|
| Rule ID | `REST-URI-001` |
| Name | Resource-oriented URIs; avoid arbitrary RPC verbs |
| Rationale | Reduces client special cases and leverages HTTP methods |
| Severity | `MUST` for new APIs; `SHOULD` for legacy |
| Scope | Public REST JSON APIs, excluding approved webhook callbacks |
| Automatable? | Partial: naming/path syntax automated; semantics require human review |
| Compliant example | `POST /v1/orders` |
| Violating example | `POST /v1/createOrder` |
| Owner/exception | API governance; time-bound ADR |

Distinguish **MUST** (merge blocker absent a formal waiver), **SHOULD** (recommended, warning with owner), and **MAY** (optional). Do not invent hundreds of rules merely because the tool allows it; prioritize rules that measurably improve correctness, security, and DX.

## 3. Minimum Style Guide for REST APIs

A style guide must stay consistent from resource modeling down to HTTP edge cases. The table below is a **reference baseline** applied to `orders-api`.

| Topic | Recommended rule | Good example | Common pitfall |
|---|---|---|---|
| Resource/URI | Plural nouns, path IDs for members | `/v1/orders/{orderId}` | `/getOrder`, `/orders/delete/42` |
| Method | Follow HTTP semantics | `GET` read, `POST` create, `PATCH` update, `DELETE` delete | Mutating state via GET |
| Success status | Code reflects real outcome | `201 + Location` on create, `202` async accept, `204` empty | Returning `200` for everything |
| Error status | Distinguish 400, 401, 403, 404, 405, 409, 412, 415, 422, 429, 5xx | `401 + WWW-Authenticate` | Returning `200 {"success":false}` |
| Media type | JSON for success, Problem Details for contract errors | `application/json`, `application/problem+json` | JSON body served as `text/plain` |
| Headers | Use standard headers and document semantics | `Location`, `ETag`, `If-Match`, `Cache-Control`, `Vary` | Putting ETag only in body |
| Pagination | Deterministic sort, clear cursor/offset semantics and limits | `GET /v1/orders?limit=20&cursor=...` | Unbounded page size, nondeterministic sort |
| Filtering/sorting | Typed params and allowlisted fields | `sort=createdAt:desc` (if defined by contract) | Passing raw SQL column names unchecked |
| Idempotency | Non-idempotent mutations accept keys when safe retry needed | `Idempotency-Key` on payment/order creation | Using `X-Request-ID` as dedupe key |
| Authentication | Document bearer scheme; validate issuer/audience/scopes | `Authorization: Bearer ...` | Trusting `Origin` or client-supplied roles |
| Authorization | Enforce at resource/tenant level, not coarse scopes alone | User reads only orders in their tenant | Any scope holder can read all orders |
| Version/deprecation | Define compatibility windows, sunset, and migration | `/v1` with migration changelog | Silently changing schemas |
| Observability | Correlation IDs; trace context; structured errors | `X-Correlation-ID`, W3C `traceparent` | Logging JWTs and sensitive bodies |

### 3.1. URIs Do Not Embed Actions; Methods Do Not Replace Statuses

```http
GET /v1/orders/ord_42 HTTP/1.1
Accept: application/json
Authorization: Bearer <token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-7"
Cache-Control: private, no-store

{"id":"ord_42","status":"PENDING","version":7}
```

`GET` has safe semantics; if a server executes a business mutation upon receiving `GET /v1/orders/{id}?cancel=true`, client prefetchers, crawlers, or caches can trigger unintended side effects. Model state transitions with dedicated methods/contracts—for instance, `POST /v1/orders/{id}/cancellation-requests` when cancellation is modeled as a business resource.

For `POST /v1/orders`:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Authorization: Bearer <token>
Idempotency-Key: 8d1b8c40-5048-41da-a909-030e6436f9cb

{"items":[{"sku":"SKU-42","quantity":2}]}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_43
Content-Type: application/json
ETag: "order-1"
Cache-Control: private, no-store

{"id":"ord_43","status":"PENDING","version":1}
```

`Location` is a URI reference to the newly created resource; it may be relative, provided it resolves properly against the public URL behind any reverse proxy. The backend must **enforce** idempotency keys (scoped to caller/tenant, payload fingerprinting, outcome/TTL persistence, concurrent attempt handling). Documenting a header without persisting outcomes is an empty promise.

### 3.2. Error Headers and Statuses Are Part of the Contract

Distinguish these scenarios:

- `400 Bad Request`: malformed JSON, syntactic parameter errors, or request validation per contract.
- `401 Unauthorized`: missing/invalid credentials; for HTTP Bearer, include an appropriate `WWW-Authenticate` challenge.
- `403 Forbidden`: valid credentials but insufficient permissions; 404 may be used per policy to conceal resource existence.
- `404 Not Found`: resource absent or intentionally hidden.
- `405 Method Not Allowed`: include `Allow` listing supported methods.
- `406 Not Acceptable`: unable to produce a representation matching `Accept`.
- `409 Conflict`: business state conflict.
- `412 Precondition Failed`: `If-Match` does not match the current representation validator.
- `415 Unsupported Media Type`: request `Content-Type` is unsupported.
- `422 Unprocessable Content`: syntactically valid content rejected by defined semantic rules.
- `428 Precondition Required`: conditional update required but omitted by client (if enforced by API).
- `429 Too Many Requests`: rate limit exceeded; include `Retry-After` when a sensible retry window exists.
- `502/503/504`: bad gateway, temporary unavailability, or upstream timeout per component role; never turn backend credential errors into a client 401.

Problem Details example per RFC 9457:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store
X-Correlation-ID: 3d712af1-cae8-4e96-b29e-2ad0c8f960b8

{
  "type": "https://api.example.com/problems/version-conflict",
  "title": "Order version changed",
  "status": 412,
  "detail": "Refresh the order before applying a new change"
}
```

Problem Details **does not** replace HTTP status codes: `status` in the body must match the HTTP status, and the server must never place stack traces, JWTs, secrets, or internal hostnames in `detail`. Clients must inspect response statuses/headers accurately rather than just checking a `success` boolean.

### 3.3. Pagination, Caching, and Concurrency Are Semantic Rules

A `GET /v1/orders?limit=20&cursor=...` endpoint must specify:

- Valid `limit` range, default, and max; opaque cursor with clear expiry/validation policy.
- Deterministic, stable sort order. When sorting by `createdAt` and orders can share timestamps, add a tie-breaker such as ID to prevent duplicates/skips.
- Cursors generated and verified server-side; never trust raw query expressions or client-supplied SQL. Tenant/owner filtering must apply on **every page**.
- Schema and semantics for body and next-page link/`nextCursor`; never silently switch from cursor to offset.
- `ETag`/`If-None-Match` for GET and `ETag`/`If-Match` for PATCH/PUT serve distinct use cases. `If-Match` applies **strong comparison**; avoid checking version outside the transaction and updating afterward (TOCTOU).
- `Cache-Control: private` / `no-store` appropriate for user data; add `Vary` when representations genuinely depend on request headers, notably `Origin` for CORS. Never assume an `ETag` makes a response publicly cacheable.

Automated rules can catch missing `cursor` schemas, missing `limit` bounds, or omitted `ETag` headers; they **cannot prove** stable pagination or atomic optimistic locking without integration tests.

## 4. Writing a Testable OpenAPI 3.1 Contract

OpenAPI is the interface linking designers, implementers, clients, SDK generators, test harnesses, and review tools. An OpenAPI file **is not an implementation**: it must be precise enough for callers to use without guessing, and verified against live server behavior.

The concise yet consistent excerpt below covers creating and reading orders. Domain `example.com`, keys, and payloads are synthetic, not a live production endpoint.

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
  description: REST API for creating and reading orders.
servers:
  - url: https://api.example.com
security:
  - bearerAuth: []
tags:
  - name: Orders
    description: Order resources and their lifecycle.
paths:
  /v1/orders:
    post:
      tags: [Orders]
      operationId: createOrder
      summary: Create an order
      description: >
        Idempotency-Key is required for safe retries; the server scopes
        the key to the authenticated caller and request fingerprint.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          description: Opaque idempotency key; reuse for retrying the same request.
          schema:
            type: string
            minLength: 8
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrder'
            example:
              items:
                - sku: SKU-42
                  quantity: 2
      responses:
        '201':
          description: Order created
          headers:
            Location:
              required: true
              description: Relative or absolute URI of the created resource.
              schema:
                type: string
            ETag:
              description: Current strong representation validator.
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          $ref: '#/components/responses/Problem400'
        '401':
          $ref: '#/components/responses/Problem401'
        '403':
          $ref: '#/components/responses/Problem403'
        '409':
          $ref: '#/components/responses/Problem409'
        '429':
          $ref: '#/components/responses/Problem429'
  /v1/orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        description: Opaque order identifier.
        schema:
          type: string
          minLength: 1
    get:
      tags: [Orders]
      operationId: getOrder
      summary: Get one order
      description: Only the order owner or authorized tenant member can read it.
      responses:
        '200':
          description: Order representation
          headers:
            ETag:
              description: Current representation validator.
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          $ref: '#/components/responses/Problem401'
        '403':
          $ref: '#/components/responses/Problem403'
        '404':
          $ref: '#/components/responses/Problem404'
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    CreateOrder:
      type: object
      additionalProperties: false
      required: [items]
      properties:
        items:
          type: array
          minItems: 1
          items:
            type: object
            additionalProperties: false
            required: [sku, quantity]
            properties:
              sku:
                type: string
                minLength: 1
              quantity:
                type: integer
                minimum: 1
    Order:
      type: object
      additionalProperties: false
      required: [id, status, version]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [PENDING, CONFIRMED, CANCELLED]
        version:
          type: integer
          minimum: 1
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
  responses:
    Problem400:
      description: Invalid request
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Problem401:
      description: Missing or invalid bearer token
      headers:
        WWW-Authenticate:
          description: Bearer authentication challenge.
          schema:
            type: string
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Problem403:
      description: Authenticated caller lacks permission
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Problem404:
      description: Order not found or not visible
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Problem409:
      description: Order state or idempotency conflict
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Problem429:
      description: Rate limit exceeded
      headers:
        Retry-After:
          description: Retry guidance when available.
          schema:
            type: string
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
```

This is a learning contract deep enough for linting and contract tests, **not a production payment system spec**. For instance, `Order.additionalProperties: false` blocks new response properties for strict schema validators/consumers, meaning **even adding a response field can be breaking** when clients rely on closed schemas. Organizations must establish a response extensibility policy and test real clients rather than assuming "adding fields is always compatible".

### 4.1. OpenAPI Parts Requiring Human Review

| OpenAPI section | Review questions |
|---|---|
| `paths`/methods | Do URIs model resources and do methods obey safe/idempotent semantics? |
| `operationId` | Are names unique and stable for SDKs/codegen? |
| `tags`/summary/description | Do users understand operations and side effects? |
| `parameters` | Do path/query/header params specify types, required/default/bounds, and valid examples? |
| `requestBody` | Media types, schemas, validation, idempotency, and sensitive data? |
| `responses` | Are all success/error statuses, headers, and schemas covered? |
| `components.securitySchemes`/`security` | Are auth mechanisms described and resource-level permissions explained? |
| `schemas` | Optional/required/null, enums, formats, constraints, forward compatibility? |
| `examples` | Schema-valid, free of tokens/PII/production secrets? |
| `servers` | No leaked DB/internal hostnames; public URLs match environments? |

A change can break clients even when an OpenAPI diff appears purely "additive": the server capping `limit` lower, altering pagination sort order, changing default caching, swapping 404/403 behavior, tightening idempotency requirements, or changing retry semantics. Reviewers must inspect **actual behavior** alongside schemas.

## 5. Automated Checks: Linting Differs from Validation and Contract Testing

An effective pipeline separates questions so failures remain actionable:

1. **YAML/JSON parsing:** is the text structurally valid? Do parsers silently accept duplicate keys? Choose parsers/validators with strict duplicate-key policies.
2. **OpenAPI schema validation:** does it conform to OpenAPI 3.1, resolve `$ref`/schema/operation objects cleanly, and declare path parameters consistently?
3. **Style linting:** does the spec obey naming conventions, `operationId`, summaries, security, statuses/headers, media types, and pagination bounds?
4. **Security policy scanning:** any non-TLS HTTP server URLs outside exceptions; leaked secrets in examples; missing security declarations or auth responses? Static findings need human review to rule out false positives.
5. **Compatibility diff:** are changes compared against the **client-facing released baseline**, not just a developer's branch?
6. **Runtime contract tests:** does the implementation return the exact methods/statuses/headers/bodies promised by the spec? Are side effects, auth/tenant isolation, and retries right?

Passing steps 1–5 **does not prove** step 6; green runtime tests **do not prove** compatibility with older clients if a needed response field was dropped.

### 5.1. Spectral: Extending Built-in Rules with Internal Rules

Example `.spectral.yaml` ruleset (illustrative documentation content; you do not need to create this file while reading):

```yaml
extends:
  - spectral:oas

rules:
  orders-operation-summary:
    description: Each REST operation must have a human-readable summary.
    severity: error
    given: "$.paths[*][get,post,put,patch,delete]"
    then:
      field: summary
      function: truthy

  orders-operation-id:
    description: Each operation needs a stable operationId for SDKs.
    severity: error
    given: "$.paths[*][get,post,put,patch,delete]"
    then:
      field: operationId
      function: truthy

  orders-operation-tags:
    description: API operations must be grouped for documentation.
    severity: warn
    given: "$.paths[*][get,post,put,patch,delete]"
    then:
      field: tags
      function: length
      functionOptions:
        min: 1
```

This example is intentionally minimal: `spectral:oas` includes standard rules depending on version, and the two custom rules on `summary`/`operationId` may **overlap** built-in rules. In real projects, audit the default ruleset and add custom rules only where scope or severity differs to avoid duplicate noise. Verify JSONPath expressions and rule functions against the **pinned** Spectral version rather than assuming cross-version compatibility.

Run in a pipeline with a locked CLI installation:

```bash
# Executed in CI or the project's dev environment.
spectral lint -r .spectral.yaml api/openapi.yaml
```

Interpreting output: the linter prints line/path, rule ID, severity, and message. Warnings can require an owner/waiver or comment on PRs; errors fail CI. Rules that are **not machine-checkable**—like "does the URI fit the business domain?"—belong on a reviewer checklist rather than forcing a brittle regex and pretending it guarantees quality.

#### Good Custom Rules Include Positive and Negative Cases

| Check | Passing example | Failing example | Limitation |
|---|---|---|---|
| `operationId` present, unique | `getOrder` | Missing or duplicate `getOrder` | Cross-version stability needs diffing |
| Non-empty `summary` | "Get one order" | `summary: ""` | Prose clarity needs human review |
| `tags` grouped | `tags: [Orders]` | Missing tags | Tag group must match domain |
| Error responses typed | `application/problem+json` | Only `description` on body-bearing errors | Rule must know which endpoints emit bodies |
| Trusted `servers` | `https://api.example.com` | `http://public-api...` without exception | Cannot check live network topology |
| `GET` omits request body per policy | GET uses query/path only | GET body for complex filtering | HTTP semantics/compatibility have exceptions; review |
| `POST 201` includes `Location` | Header documented | Creates resource without header | Static rules cannot inspect runtime code |

Do not force every API into a single "fixed list of statuses". A `GET` search endpoint and an async `POST` job have different contracts. Lint policies need scopes/exceptions so `security: []` is not falsely blocked on approved public endpoints.

### 5.2. Quality Gates: What Blocks Merge vs. What Warns?

| Gate | Recommended level | Example outcome |
|---|---|---|
| Unparseable YAML/JSON, broken `$ref`, invalid OAS schema | **Block** | Spec is unusable |
| Real API key/private key/token leaked in spec/examples | **Block + secret rotation** | Do not merely delete example: rotate compromised secrets |
| Removing an endpoint/response field used by consumers | **Block within same API version**, unless approved migration | Breaking change |
| Missing `operationId` or core request/response schemas | **Block** for new APIs | Unstable SDK/codegen and contract |
| Missing summary/tag or unhelpful examples | Warn or block by maturity | Poor DX; needs an owner |
| Semantics impossible to verify automatically | Mandatory human review | Decisions on side effects, permissions, caching |
| Conformance or security test failure | **Block** | Implementation diverges from contract or carries risk |
| Key consumers untested on schema edits | Block or release condition | Risk of breaking clients |

Set severity based on risk and rule reliability. On legacy APIs with existing debt, do not flip every rule to `error` overnight and then disable the linter when PRs cannot merge. Use a **debt-reduction baseline/budget**: record existing violations with owners; forbid new violations; gradually promote warnings to errors. Never grant indefinite waivers or allow critical security violations.

### 5.3. Controlled Exceptions Instead of Silencing Rules

An exception record should specify:

```yaml
# Example waiver record in a governance workflow.
ruleId: REST-URI-001
scope: POST /v1/payments/{paymentId}/capture
reason: Existing client protocol treats capture as an explicit command.
owner: payments-platform
approvedBy: api-architecture-reviewer
trackingIssue: API-742
expiresOn: 2027-02-01
mitigation: Document side effects and require idempotency.
```

This **is not** a built-in Spectral waiver schema; you must define how CI reads waiver records and maps them to lint findings if automated. Never treat `# spectral:disable` comments or excluding files from scans as "reviewed". Security waivers require an extra security reviewer and compensating controls; leaked secrets **can never be waived** on paper.

## 6. Checking Backward Compatibility Before Merging

OpenAPI diffs must compare two **meaningful contracts**: the `baseline` currently used by clients and the `candidate`. Comparing only against a main branch containing unreleased commits can miss impact on older mobile apps/SDKs. Clients generally upgrade slower than servers, so compatibility windows and version support must be clearly published.

### 6.1. Change Impact Matrix

| Change | Risk to old consumers | Conditions / handling |
|---|---|---|
| Remove `GET /v1/orders/{id}` | **Breaking** | Needs version/migration; never delete silently |
| Change `200` to `204` on GET | **Breaking** if clients expect JSON | Preserve old status or bump version |
| Change `Order.version` from integer to string | **Breaking** | Introduce new field/version and roll out migration |
| Make previously optional request field required | **Breaking** | Provide default/server fallback or bump version |
| Remove response property read by clients | **Breaking** | Retain/deprecate and provide migration |
| Add required response field to closed `additionalProperties:false` object | **Potentially breaking** | Test old validators/SDKs; review response extensibility |
| Add optional response field to open object | Usually lower risk, yet **not guaranteed** | Exhaustive decoders may fail |
| Add enum value `ON_HOLD` | Risky for exhaustive switch clients | Define open/closed enum policy and test consumers |
| Narrow max query `limit` 100 → 20 | Behavioral breaking risk | Audit clients requesting limit 100 |
| Newly require `If-Match`/idempotency key | **Breaking** for existing callers | Migration/deprecation/feature handshake |
| Tighten rate limits or alter `Retry-After` semantics | Operational risk | Monitor telemetry and align SLAs |
| Add a new endpoint | Usually additive | Check path/routing/security conflicts |
| Add status 202 alongside 201 on same operation | Potentially breaking | Can existing clients poll asynchronously? |
| Loosen permissions (drop tenant check) | **Security regression**, not "good compatibility" | Must block and fix |
| Fix typo in description | Usually non-breaking at runtime | Still lint/review; affects generated docs |

**Request/response asymmetry matters:** on **requests**, accepting wider inputs or optional fields usually increases compatibility; on **responses**, emitting new fields or enum values can crash strict consumers. No diff tool understands every client's codebase, so pair diffs with **consumer tests** and clear policies.

### 6.2. OpenAPI 3.1 Schema Evolution

OpenAPI 3.1 builds on JSON Schema 2020-12 for schema semantics. Example nullable field:

```yaml
properties:
  deliveryNote:
    type: [string, "null"]
    description: Optional note; null means it was explicitly cleared.
```

Distinguish:

- **Missing property:** key `deliveryNote` absent from object; may mean leave unchanged.
- **Present property with `null`:** key present with value `null`; may mean clear the note.
- **Empty string `""`:** a string exists; may fail validation.

Changing the meaning of `null`/missing is a **behavioral breaking change** even if the schema permits both. OpenAPI 3.0 commonly uses `nullable: true`; do not mix 3.0 and 3.1 schema syntax carelessly. Validators and code generators must support the chosen dialect, and Java/Jackson JSON serialization tests must verify whether nulls are omitted.

### 6.3. API Versioning and Deprecation Lifecycle

URI versioning like `/v1` makes major contracts obvious to clients; some systems use header or media-type versioning. **No single versioning scheme is mandatory for all REST APIs.** What matters is a clear contract, avoiding major version bumps for every minor field addition, and a transparent support policy.

A typical workflow:

1. Mark deprecated operations/fields in OpenAPI (`deprecated: true`), noting the replacement API and target dates.
2. Announce in changelogs, the developer portal, SDK release notes, and support channels; monitor consumer usage and support windows.
3. If emitting HTTP `Deprecation`/`Sunset` headers, follow their respective RFC syntax and document policy; headers **do not force** clients to migrate on their own.
4. During transition, maintain the old contract or a clear adapter; test side-by-side in staging/canary.
5. Remove the field/endpoint only after gathering consumer evidence and approving rollback/version decisions.

Merging just because a diff tool reported zero breaking changes **is not enough** for a safe rollout; inspect analytics/SDK behavior, auth scopes, caching, pagination, and non-schema impacts.

## 7. API Security in Style Guides and Static Reviews

Security rules must stem from a threat model rather than merely checking whether `securitySchemes` appears in OpenAPI. Declaring `security: - bearerAuth: []` means clients send a Bearer token—it **does not prove** the server validates JWT signatures, issuers, audiences, expiries, and object ownership.

| Rule | What static checks verify | Mandatory runtime/security tests |
|---|---|---|
| All private operations declare security | Catches unauthenticated docs (accounting for global security) | 401 on missing/invalid token |
| JWT issuer/audience/key policy documented | Docs and config reference exist | 401 on bad signature/foreign issuer/wrong audience |
| Resource authorization | Description states tenant/owner/scope | 403/404 when accessing another tenant's order |
| Mutations require idempotency | Header/description present in contract | Concurrent/key-reused retries with same/different payloads create no duplicates |
| Input validation | Schema types/formats/min/max | Backend enforces and returns 400/422 properly |
| Safe queries/filters | Typed and allowlisted parameters | No SQL injection/SSRF/arbitrary URL fetching |
| Origin-based CORS policy | Trusted origins and required headers documented | OPTIONS/actual responses on allowed vs. foreign origins; no wildcard + credentials |
| Errors never leak internals | Problem Details schema, secret-free examples | Real 4xx/5xx responses omit stack traces/tokens |
| Rate limiting | Contract includes 429 and retry guidance | Quotas per identity/tenant; unbypassable via spoofed headers |
| Sensitive-data caching | 200/304 and headers documented where applicable | Real `Cache-Control`/`Vary`; CDN never mixes tenants |

**Scan examples and spec files for tokens/private keys**, using Git/CI-grade secret scanners rather than naive `"password"` regexes. If a real secret was ever committed, revoke/rotate it via incident procedures; deleting it from an example does not undo exposure.

Granting a "security waiver" such as allowing unauthenticated `GET /v1/orders/{id}` because "a partner needs a demo" alters the security boundary, not a style preference. Provide a public demo endpoint backed by synthetic data, sandbox identities, and isolated scopes instead of turning off production auth.

## 8. Contract Review: Who Reviews What, When, and Based on What Evidence?

Effective API contract review starts **before coding** client-facing decisions. Reviewing only after implementation is complete forces a bad choice: break clients with an unvetted design or rework large amounts of code.

### 8.1. Workflow from Proposal to Release

```mermaid
flowchart TD
    A[API proposal / user journey] --> B[OpenAPI draft + examples]
    B --> C[Static validate + lint]
    C -->|Fail| B
    C -->|Pass| D[Compatibility report + consumers]
    D --> E{Risk level?}
    E -->|Low| F[API owner review]
    E -->|Medium/High| G[Cross-team architecture + security + consumer review]
    F --> H[Approved contract revision]
    G --> H
    H --> I[Implement + contract/conformance tests]
    I --> J[Canary + documentation + SDK release]
    J --> K[Observe usage, deprecation and errors]
    K -.-> A
```

A change proposal should supply at least:

1. **Goals and consumers:** who needs the feature, which web/mobile/partner clients consume it, and whether async use cases exist.
2. **API diff:** new methods/URIs, statuses, request/response schemas, error contract, headers, security, and concrete examples.
3. **Behavioral semantics:** side effects, ordering/pagination, idempotency, caching/ETag, retries, timeout budgets, rate limiting, consistency, and transaction boundaries.
4. **Compatibility analysis:** released baseline, existing clients/SDKs, automated diff results, and non-schema risks.
5. **Security/privacy:** authentication, scopes, object-level authorization, tenant isolation, data classification, log/baggage/trace redaction, CORS.
6. **Evidence:** lint/schema checks, planned tests, API mocks/prototypes, rollout/canary, migration/rollback plans, and owned decisions or waivers.

### 8.2. Roles and Responsibilities

| Role | Primary questions | Sign-off criteria |
|---|---|---|
| **API owner** | Resource model, semantics, SLOs, maintenance, versioning? | Endpoint, status, and migration decisions |
| **Consumer representative** (web/mobile/partner) | Can clients call without guessing? Will SDKs/generators break? | Suitable use cases, examples, and contract tests |
| **Security reviewer** | Who can call, tenant isolation, PII/secrets, auth, and abuse? | Sufficient threat model and security tests |
| **Architecture/API governance** | Alignment with style guide, versioning/deprecation, exceptions? | Concluded ADR/waiver/review |
| **QA/SDET** | Negative cases, contract coverage, CI reliability, side effects? | Clear test plan and evidence |
| **SRE/platform** | Rate limits, caching, timeouts, 5xx, telemetry, rollout? | Feasible SLOs, canary, runbook, and rollback |
| **Documentation/DX owner** | Examples, quickstarts, changelogs, error/help pages? | Spec and portal synchronized |

Not every edit needs seven approvers. Fixing a typo in a description needs owner + lint; changing authentication, dropping fields/endpoints, altering payment idempotency, or changing tenant permissions requires cross-functional review.

### 8.3. Classifying Change Risk Levels

| Level | Examples | Review/gate |
|---|---|---|
| **Low** | Fix description, add non-sensitive example, clarify FAQ | Lint + owner review |
| **Medium** | Add endpoint, add optional request parameter, adjust rate limit with notice | Owner + consumer + conformance tests |
| **High** | Change status/response enum, add required field, alter pagination/cache/error semantics | Compatibility review, migration, and client tests |
| **Critical** | Remove auth, change issuer/key policy, alter tenant permissions, payment/idempotency APIs, data exposure | Security approval, threat model, canary/incident readiness |

Assess risk by **potential blast radius**, not YAML line count. A single-line change like `security: []` can be far more dangerous than adding 200 lines of schema for a new endpoint.

### 8.4. Sample PR/ADR Content

```markdown
## API change
- Contract: Orders API, /v1/orders/{orderId}
- Change: Add optional deliveryNote to Order response
- Motivation / consumers: Mobile checkout + partner dashboard

## Compatibility
- Baseline: OpenAPI artifact from last production release
- Automated diff: No structural breaking changes reported
- Behavioral risk: Strict decoders may reject new response property
- Clients tested: Android N-1, iOS N-2, Web current, partner sandbox

## Security and behavior
- Auth: Bearer JWT, orders:read, tenant ownership enforced
- Cache: private/no-store unchanged
- Error contract: Problem Details unchanged
- Idempotency/pagination: not affected

## Evidence
- OpenAPI validation/lint: pass
- Provider/consumer tests: pass
- Security checks: pass
- Rollout/rollback: enable in canary; monitor 4xx, 5xx, client parse errors
- Reviewers: API owner, mobile representative
```

The block above is a sample PR description; "No structural breaking changes" is not an absolute guarantee. Reviewers must check whether strict clients were tested and whether `additionalProperties:false` existed in the prior schema.

## 9. Integrating Quality Gates into CI and Developer Workflows

The goal is **early, reproducible feedback**: developers spot lint failures locally or on PRs before writing implementation code; reviewers do not have to memorize every `operationId`/status detail; CI checks specs and code against the exact same revision.

### 9.1. Reference Repository Structure

```text
orders-api/
  api/
    openapi.yaml              # Candidate contract
    released-openapi.yaml     # Illustrative baseline; in practice fetched from release registry
    examples/
      create-order.json
      order.json
  docs/
    api-style-guide.md
    changelog.md
    adr/
  .spectral.yaml
  package.json
  package-lock.json
  pom.xml                     # Or build.gradle(.kts)
  src/
    main/java/...
    test/java/...
```

This is an **illustrative** structure and does not require creating extra files for this lesson. Organizations may keep OpenAPI specs in a separate repo and import them into services. What matters is storing/publishing the released baseline with a version tag or immutable digest rather than picking an arbitrary commit.

### 9.2. Example Version-Controlled CI Script

```bash
#!/usr/bin/env bash
set -euo pipefail

# Install from lockfile; never use floating "latest".
npm ci

# 1. Validate/lint OpenAPI with internal ruleset.
./node_modules/.bin/spectral lint \
  -r .spectral.yaml api/openapi.yaml

# 2. Check breaking changes against released baseline.
# Example using oasdiff CLI pinned in the CI image.
# Verify exact syntax/flags like --fail-on for the installed version.
oasdiff breaking \
  --fail-on ERR \
  api/released-openapi.yaml \
  api/openapi.yaml

# 3. Verify implementation and conformance (if project uses Maven).
./mvnw -B verify
```

**Prerequisites:** `@stoplight/spectral-cli` is a version-locked dev dependency in `package.json`; `oasdiff` comes from a pinned binary/container image; `released-openapi.yaml` must reflect **the live released version**, not an arbitrary latest spec. Verify OpenAPI document/schema validity separately with a tool supporting dialect 3.1 (if the linter does not cover everything), and never assume diff CLI flags stay identical across versions.

A real pipeline might look like:

```yaml
# Provider-agnostic CI pseudocode in YAML.
stages:
  - validate-source-and-secrets
  - validate-openapi-schema
  - lint-design-rules
  - check-release-compatibility
  - test-server-http-contract
  - test-consumer-compatibility
  - publish-preview-docs
  - review-and-approve
  - publish-versioned-contract
```

Never publish modified OpenAPI contracts before implementation, security tests, and consumer gates pass—unless explicitly tagged as a **preview**. Design-first teams may publish **draft/spec previews** for review/mocking ahead of code, yet never present drafts as active production contracts.

### 9.3. Developer Feedback: Errors Must Be Actionable

A good lint report does not stop at "rules failed". It gives:

```text
api/openapi.yaml: path /v1/orders, method POST
ERROR REST-OP-001: operationId is required.
WHY: Generated SDKs and client references need a stable operation name.
FIX: Add operationId: createOrder (unique, stable).
DOC: API style guide / operations / operationId.
```

Tools can post inline PR annotations, build preview docs, and render changelog diffs. Keep output consistent between local machines and CI by pinning tool versions and ruleset revisions so developers never see conflicting lint results. When upgrading linters or OpenAPI validators, run dry-runs/baselines to measure false positives before enabling merge blocks repo-wide.

### 9.4. Diff Reports Should Separate Three Finding Types

- **Structural changes:** added/removed operations, request/response properties, types, required flags, enums, security declarations, statuses/media types.
- **Potential breaking changes:** items flagged by the diff tool that may affect clients; reviewers classify by request/response role and consumer usage.
- **Behavioral/security changes:** altered tenant permissions, idempotency, cursor semantics, error mappings, rate limits, cache TTLs, transaction side effects. Generally requires tests and human review even when OpenAPI diffs report nothing.

Never write a CI rule saying "no diff errors ⇒ auto-publish to production" for APIs with live users. Diffs are one input into release decisions.

## 10. Java/Spring Testing: The Spec Must Match Real HTTP

Linters check YAML, not Java code. A Spring controller can match a JSON schema while getting `201/Location` or `401/WWW-Authenticate` wrong; likewise, a spec can look pristine while the service skips tenant checks. Test at the **observable HTTP boundary** alongside business tests.

### 10.1. Sample Controller for Part of the Contract

```java
package com.example.orders.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import java.net.URI;
import java.util.List;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record OrderItem(@NotBlank String sku, @Min(1) int quantity) {}
record CreateOrderRequest(List<@Valid OrderItem> items) {}
record OrderView(String id, String status, long version) {}

interface OrderService {
    OrderView create(CreateOrderRequest request);
    OrderView get(String orderId);
}

@RestController
@RequestMapping("/v1/orders")
public class OrderController {
    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrderRequest input) {
        OrderView created = orders.create(input);
        return ResponseEntity
                .created(URI.create("/v1/orders/" + created.id()))
                .eTag("\"order-" + created.version() + "\"")
                .cacheControl(CacheControl.noStore())
                .body(created);
    }

    @GetMapping(value = "/{orderId}",
                produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderView> get(
            @PathVariable String orderId) {
        OrderView view = orders.get(orderId);
        return ResponseEntity.ok()
                .eTag("\"order-" + view.version() + "\"")
                .cacheControl(CacheControl.noStore())
                .body(view);
    }
}
```

This controller illustrates `201`/`Location`/`ETag`, `200`, and media types; **it is not a complete implementation** of the spec in section 4. It still needs `@NotEmpty` on `items` to match `minItems: 1`, `sku`/quantity bounds, required `Idempotency-Key`, status mappings, and Problem Details. That is the exact value of conformance testing: mismatches **between spec and code** are caught before release. If `POST` tests omit checking the idempotency header, a green 201 test hides the fact that retry protection is missing.

Using `@Valid` on list elements requires a Jakarta Bean Validation provider (e.g., `spring-boot-starter-validation`). Jackson JSON serialization of records and null/missing behavior must be tested directly; Java types alone do not guarantee every OpenAPI constraint is enforced.

### 10.2. MockMvc: Test the HTTP Contract, Not Just Service Methods

The example below assumes Spring Boot 3.4+/Spring Framework 6.2+ (using `@MockitoBean`); on older Boot versions, use the appropriate bean-mocking annotation. `@AutoConfigureMockMvc(addFilters=false)` **is strictly for isolated MVC contract tests**: it skips JWT/CORS/Security filters. Run separate security tests with real filters as shown in section 10.4.

```java
package com.example.orders.api;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@AutoConfigureMockMvc(addFilters = false)
class OrdersHttpContractTest {
    @Autowired MockMvc mvc;
    @MockitoBean OrderService orders;

    @Test
    void postCreatesResourceAndReturnsLocation() throws Exception {
        when(orders.create(any(CreateOrderRequest.class)))
            .thenReturn(new OrderView("ord_43", "PENDING", 1));

        mvc.perform(post("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", "8d1b8c40-5048-41da-a909-030e6436f9cb")
                .content("""
                    {"items":[{"sku":"SKU-42","quantity":2}]}
                    """))
            .andExpect(status().isCreated())
            .andExpect(header().string(HttpHeaders.LOCATION,
                    "/v1/orders/ord_43"))
            .andExpect(header().string(HttpHeaders.ETAG,
                    "\"order-1\""))
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.id").value("ord_43"));
    }

    @Test
    void getReturns200JsonAndEtag() throws Exception {
        when(orders.get("ord_43"))
            .thenReturn(new OrderView("ord_43", "PENDING", 1));

        mvc.perform(get("/v1/orders/ord_43")
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_JSON))
            .andExpect(header().string(HttpHeaders.ETAG,
                    "\"order-1\""))
            .andExpect(jsonPath("$.status").value("PENDING"));
    }

    @Test
    void rejectsUnsupportedRequestMediaType() throws Exception {
        mvc.perform(post("/v1/orders")
                .contentType(MediaType.TEXT_PLAIN)
                .content("not-json"))
            .andExpect(status().isUnsupportedMediaType());
    }

    @Test
    void rejectsUnsupportedAccept() throws Exception {
        mvc.perform(get("/v1/orders/ord_43")
                .accept(MediaType.APPLICATION_XML))
            .andExpect(status().isNotAcceptable());
    }

    @Test
    void rejectsUnsupportedMethodWithAllow() throws Exception {
        mvc.perform(put("/v1/orders/ord_43")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{}"))
            .andExpect(status().isMethodNotAllowed())
            .andExpect(header().exists(HttpHeaders.ALLOW));
    }
}
```

For `405`, production tests should parse `Allow` as a **set of methods** (e.g., GET/HEAD and whatever else the framework supports) rather than matching a fixed-order string. `406` triggers when the client requests XML while the controller only `produces=application/json`; `415` triggers when the request body is `text/plain` while the controller only `consumes=application/json`. Never confuse `Accept` errors with `Content-Type` errors.

### 10.3. Red Tests: Detecting Gaps Between Spec and Implementation

Look back at OpenAPI in section 4: `Idempotency-Key` is required; `CreateOrder.items` has `minItems: 1`. Yet the sample controller lacked `@RequestHeader` and `@NotEmpty`. Two tests **expected to fail against the intentionally incomplete code**:

```java
@Test
void missingIdempotencyKeyMustFailContract() throws Exception {
    mvc.perform(post("/v1/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"items":[{"sku":"SKU-42","quantity":2}]}
                """))
        .andExpect(status().isBadRequest());
}

@Test
void emptyItemsMustFailContract() throws Exception {
    mvc.perform(post("/v1/orders")
            .header("Idempotency-Key", "contract-test-key-42")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"items\":[]}"))
        .andExpect(status().isBadRequest());
}
```

Against the incomplete controller, if the mocked service is invoked unstubbed, the error might surface as 500 instead of 201; the test still flags an unenforced contract, though you must inspect the cause to avoid misdiagnosis. One fix:

```java
// With Jakarta Validation:
record CreateOrderRequest(
    @jakarta.validation.constraints.NotEmpty
    List<@Valid OrderItem> items) {}

// Add to create method signature alongside @Valid @RequestBody input:
@RequestHeader("Idempotency-Key") String idempotencyKey
```

This is a **change fragment**, not a complete Java method. After fixing, the service must actually persist/use `idempotencyKey` to guarantee safe retries rather than merely checking header presence. Add tests for:

- Same user/tenant + same key + payload → same outcome, **no extra order created**.
- Same key + different payload → conflict per contract, no side effect.
- Two concurrent requests with same key → side effect executes at most once (atomic idempotency).
- Invalid/overlong key → documented validation error; never treat keys as access credentials.

Thus **contract review + automated tests** catch defects that a simple "POST returns JSON" test misses.

### 10.4. Security Contracts Must Be Tested with Real Filters

A separate suite runs `@SpringBootTest + @AutoConfigureMockMvc` with the live `SecurityFilterChain` intact:

```java
// Fragment inside an integration test with injected mockMvc
// and configured resource server + spring-security-test.
mockMvc.perform(get("/v1/orders/ord_43"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            org.hamcrest.Matchers.startsWith("Bearer")));

mockMvc.perform(post("/v1/orders")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read")))
        .contentType(MediaType.APPLICATION_JSON)
        .header("Idempotency-Key", "contract-test-key-42")
        .content("{\"items\":[{\"sku\":\"SKU-42\",\"quantity\":1}]}"))
    .andExpect(status().isForbidden());
```

`spring-security-test`'s `jwt()` mocks an Authentication for certain tests; it **does not verify real JWT/JWKS signatures**. Add dedicated tests using real test tokens for keys/issuer/audience/expiry, scopes, and **order ownership/tenant isolation** inside the service. If using session cookies, evaluate CSRF and cookie attributes—never disable CSRF globally just to make POST tests easier.

Domain errors like missing resources, stale `If-Match` versions, idempotency conflicts, and rate limiting need a unified Problem Details exception handler. Assert `401/403/404/409/412/429` for status, `Content-Type: application/problem+json` per contract, `WWW-Authenticate`/`Retry-After` headers where applicable, and **zero leaked tokens/stack traces**. For cross-origin frontends, verify CORS on both preflight and actual error responses.

### 10.5. Provider vs. Consumer Tests Differ

| Test type | Who runs it | What it catches | What it cannot replace |
|---|---|---|---|
| **Provider conformance** | Server team | Real status/header/media type/schema matches OpenAPI | Business auth/idempotency unless explicitly tested |
| **Consumer-driven contract** | Client/partner + provider verification | Requests/responses consumers genuinely depend on | Full spec and unregistered clients |
| **Schema-based response validator** | API test pipeline | Bodies satisfy JSON Schema (types/required/enums) | Semantics/ownership and transactions |
| **Security integration** | Backend/security | JWT/tenant/scopes, abuse, data leaks | Client parsing compatibility |
| **Browser/gateway E2E** | Frontend/platform | CORS, redirects, CDN, `Location`, edge errors | Exhaustive coverage across every endpoint |

Suppose an older mobile client accepts only `PENDING|CONFIRMED|CANCELLED` for `Order.status`. The provider adds `ON_HOLD` to responses; a diff tool warns of compatibility risk, yet **consumer tests** prove whether the legacy mobile parser/switch breaks. Conversely, passing consumer tests for a few UI screens does not prove the API isolates every tenant or prevents BOLA.

An OpenAPI mock server unblocks frontend work early, yet **green mocks never prove the real backend** implemented the contract. Once implemented, run provider verification against the same contract revision; on release candidates, test critical partners/SDKs over real HTTP.

### 10.6. Measuring Drift Between Generated OpenAPI and Design Specs

Two valid models exist:

- **Design-first:** author and review OpenAPI first; implementations/tests target the approved contract; server interfaces/stubs may be generated, yet conformance tests remain mandatory.
- **Code-first:** generate OpenAPI from annotations/schemas; review the generated spec diff, never treating annotations as proof of correct business semantics.

**Dual source-of-truth risk:** one OpenAPI file is edited by hand while the docs portal publishes an OpenAPI spec generated from stale Spring code; CI lints only the manual file and ships docs that diverge from the server. Enforce a single publication path: API definition → validated build artifact → preview → production API registry/portal, stamped with version/digest per release. In code-first, diff the generated spec against the published baseline; in design-first, test runtime against the approved spec.

## 11. Reviewing Contracts with Pagination, Caching, and Async Jobs

These topics are frequently overlooked when reviews focus solely on basic CRUD methods/statuses/headers.

### 11.1. Pagination and Filtering

Example:

```http
GET /v1/orders?limit=20&cursor=eyJvZmZzZXQiOj... HTTP/1.1
Accept: application/json
Authorization: Bearer <token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [{"id":"ord_42","status":"PENDING","version":7}],
  "nextCursor": "eyJjdXJzb3IiOi4uLiJ9"
}
```

Contract review must ask:

1. What are max/min/default `limit`; does exceeding max return 400/422 or clamp? Choose and document.
2. Is the cursor opaque/signed/TTL-bound/tenant-scoped? Can clients inspect or forge cursor contents? Never treat base64 as security.
3. Do sort order and tie-breakers prevent duplicates/skips under concurrent writes? Are snapshot or eventual consistency semantics documented?
4. If filters/sort change between pages, how is the cursor rejected? Is a Problem Details error defined?
5. Should clients expect `nextCursor:null` or an omitted field on the last page? This impacts schemas, tests, and backward compatibility.

Linters can enforce `schema.minimum/maximum` on query params and `nextCursor` in responses. Only integration tests with concurrent inserts/deletes verify stability and tenant isolation.

### 11.2. Caching, ETag, and Conditional Requests

```http
GET /v1/orders/ord_42 HTTP/1.1
If-None-Match: "order-7"
Authorization: Bearer <token>
```

When the representation is unchanged per validator and policy permits, the server may return bodyless `304 Not Modified` with appropriate headers. When updating:

```http
PATCH /v1/orders/ord_42 HTTP/1.1
Content-Type: application/json
If-Match: "order-7"
Authorization: Bearer <token>

{"deliveryNote":"Gate B"}
```

If the version changed, return `412` and **perform no mutation**. Reviews must check strong ETag semantics, atomic concurrency, cache keys, and `Vary`; never let CDNs publicly cache order data by URL without auth context. Contract tests verify statuses/ETags; integration tests verify real update races. Linters cannot prove atomic transactions.

### 11.3. Asynchronous Jobs

For long-running reports:

```http
POST /v1/report-jobs HTTP/1.1
Content-Type: application/json
Authorization: Bearer <token>
Idempotency-Key: report-42

{"reportType":"SALES","period":"2026-11"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job_42
Content-Type: application/json

{"id":"job_42","status":"QUEUED"}
```

`202` confirms asynchronous acceptance, not completion. Reviews must specify `GET /v1/report-jobs/{id}`, states, retries, timeout/expiry, cancellation API, owner/tenant security, and resubmission idempotency. Never convert a 10-minute `POST` into a synchronous request merely by raising gateway timeouts. Background workers need their own job deadlines/policies and cross-queue telemetry.

## 12. Common Governance Failures and How to Fix Them

### 12.1. Linter Passes Yet Production Breaks

| Symptom | Possible root cause | Fix |
|---|---|---|
| OpenAPI valid yet server returns `200` instead of `201` | Spec-only linting, no HTTP provider conformance | Test status/Location with MockMvc and live HTTP |
| Diff tool reports no breaks yet mobile crashes | Exhaustive switch on new enum; closed response schema | Consumer tests on old SDKs/mobile, response extensibility policy |
| Gateway returns 401 on preflight | CORS runs after auth or ingress blocks OPTIONS | Test preflight through gateway; order CORS before Security |
| `401` returns HTML instead of Problem Details | Error handler/framework path differs from success path | Test error paths, content types, WWW-Authenticate |
| Changing `limit` duplicates paged records | Diff inspects schemas only, unaware of ordering semantics | Integration tests with concurrent inserts/cursor contracts |
| Two retried POSTs create two payments | `Idempotency-Key` documented, backend never stores keys | Atomic idempotency store and concurrency tests |
| Stale `ETag` still updates DB | `If-Match` checked before transaction (TOCTOU) | Conditional atomic update and race tests |
| Public spec contains internal host/real test token | CI does not scan examples/secrets | Secret scanning, redaction, rotate exposed keys |
| `GET /v1/orders/{id}` leaks another tenant's order | Scope-only auth, missing BOLA check | Object-level ownership tests across two tenants |
| 503/504 spike after release despite lint-clean API | Timeout budgets/retry storms/circuit breakers unreviewed | SLOs, load tests, gateway/latency monitoring |
| Docs mark `deprecated` yet SDK keeps hitting old endpoint | Missing consumer migration/changelog | Usage metrics, deprecation window, SDK release plan |

These failures demonstrate the natural limits of static checking. Automation ensures **we never forget what is machine-checkable**; reviewers and runtime tests ensure **semantics are enforced**. Trying to cram every semantic rule into JSONPath triggers false positives, waiver abuse, and distrust in the pipeline.

### 12.2. New Rules Trigger Too Many Legacy Violations

A practical rollout:

1. Run new rules in **report-only** mode on published APIs; triage by criticality and frequency.
2. Refine inaccurate rules and add "pass/fail" examples; fix scopes so intentionally public endpoints are not flagged.
3. Baseline existing violations with owners, reasons, and deadlines; block **new violations** on PRs.
4. Promote critical rules from warning to error once remediation guides and debt-paydown budgets exist.
5. Track expiring waivers and repeat incidents; tighten exemptions over time.

Never classify **credential exposure, auth bypasses, or broken tenant isolation** as "acceptable legacy style debt". Such findings require urgent security remediation or blocking publication.

### 12.3. CI Fails Due to Validator/Linter Divergence

When local passes and CI fails:

- Verify lockfiles/tool/container digests; **same parser version and OpenAPI dialect**.
- Verify `$ref` paths resolve cleanly from the working directory without relying on local paths or case-insensitive filesystems.
- Check OpenAPI 3.1 vs. 3.0: `type: [string, "null"]` and JSON Schema 2020-12 may not be supported by older tools.
- Verify the custom ruleset actually loaded; never let CI silently fall back to defaults when a file is missing.
- Verify the diff baseline is the actual released contract rather than the candidate. If a diff tool exits 0 despite breaking changes, configure fail thresholds properly.
- On false positives, capture a minimal reproducer, file an issue with the rule owner, and issue a time-bound waiver—never skip the whole job.

**Never tweak tools or rulesets in a sneaky commit just to turn the pipeline green.** Changing rule severities, waiver lists, or compatibility policies is itself a governance change requiring review.

### 12.4. Drift Between Docs and Reality

Common culprits: design-first specs go un-updated when code changes; code-first OpenAPI generation loses business prose; gateways rewrite `Location`/CORS/statuses; staging runs a different API than production; CI publishes docs from the wrong branch.

Countermeasures:

1. Publish contracts with **versions/digests** tied to service releases; keep baselines immutable.
2. Run provider conformance against the exact published contract artifact; test high-risk endpoints through the gateway.
3. Label PR preview docs clearly as "draft/unreleased"; never ship unapproved drafts to production SDKs.
4. Run consumer/Pact tests against supported consumers rather than validating only an idealized mock.
5. Track HTTP drift incidents (status/media type/header mismatches) and convert each incident into a regression test.

### 12.5. Improving Developer Experience, Not Just Lint Scores

Truly helpful documentation also requires:

- **Quickstart**: first endpoint, how to obtain sandbox tokens, curl/JavaScript/Java snippets, test environments, and common error messages.
- **OpenAPI-driven reference**: schemas, parameters, media types, response headers, pagination, rate limits, and authentication rendered consistently.
- **Changelogs and migration guides**: client-impacting changes, SDK upgrades needed, deprecation dates.
- **Tested examples**: JSON requests/responses matching schemas, free of tokens/PII/sensitive production URLs.
- **Support model**: response correlation IDs, bug reporting steps, error codes, SLAs, and contact channels.
- **Sandbox/try-it**: limits, synthetic data, zero accidental live transactions or admin privileges.

Never mistake having `operationId`/tags/summaries for good documentation. Reviewers should walk through one end-to-end use case **like a brand-new user**: obtain a sandbox token, POST an order, follow `Location`, GET it back, handle 409/429, and retry safely.

## 13. Measuring the Effectiveness of an API Contract Governance Program

Avoid merely counting rules or lint errors—more rules do not automatically make APIs easier to integrate. Useful tuning signals:

| Signal | What we want to know | Cautious interpretation |
|---|---|---|
| **PR feedback lead time** | How fast do developers see contract errors? | Separate CI execution time from human review time |
| **New lint violations per PR** | Are guidelines adopted early? | Spikes may also indicate noisy/new rules |
| **Open high-risk waivers** | Is unaddressed risk piling up? | Segment by owner/expiry/risk; waivers are not equal |
| **Breaking changes caught before release** | Are diffs/consumer tests preventing incidents? | Correlate with real incidents; don't game report counts |
| **Contract-related production incidents** | How much real status/schema/header drift occurs? | Track root causes and blast radius |
| **SDK/client upgrade friction** | How smoothly do clients migrate? | Watch support tickets, upgrade duration, and version errors |
| **Provider/consumer test coverage** | How well are real use cases protected? | High test counts do not guarantee security/semantics |
| **Docs usability** | Can newcomers integrate successfully? | Run task-based usability tests, not just page views |

The objective is **fewer contract incidents and smoother integration**. If teams repeatedly request waivers for bad rules, fix the rules/enforcement instead of piling on penalties. If static checks pass while clients hit 401/405/406/415, add conformance tests.

## 14. Practice Exercises

### Exercise 1 — Write a Tiered Style Guide with Examples

A new project has these endpoints:

```text
GET  /v1/getAllOrders
POST /v1/createOrder
GET  /v1/orders/{orderId}
POST /v1/orders/{orderId}/delete
POST /v1/payments/{paymentId}/capture
```

Propose resource/URI/method rules for each endpoint, assigning `MUST`/`SHOULD`, valid examples, statuses/headers to verify, and where exception review applies. For `capture`, discuss why it is a side-effecting command and how to model it as a resource (e.g., capture request) if the org prioritizes resource modeling.

*Evaluation hints:* `GET /v1/orders`, `POST /v1/orders`, `DELETE /v1/orders/{orderId}` are standard choices; payment capture needs business/idempotency analysis and must never become GET due to client retries. URI-naming regexes alone cannot prove safety when side effects exist.

### Exercise 2 — Fix a Non-Compliant OpenAPI Draft

Inspect the draft:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/createOrder:
    post:
      summary: Create
      requestBody:
        content:
          text/plain:
            schema:
              type: string
      responses:
        '200':
          description: OK
```

Task: redesign for `POST /v1/orders` creating a JSON resource; add `operationId`, tags, `requestBody.required` and schema, `201 + Location + JSON response`, at least 400/401/403/409/429 with Problem Details per contract, bearer security, idempotency key, and valid examples. Identify which rules a linter can check versus which require human review.

*Passing criteria:* valid 3.1 spec, clear resource model, never claim "POST is always idempotent" without a store, no real tokens in examples. Must include runtime tests for Location/201 and idempotency beyond YAML alone.

### Exercise 3 — Write a Spectral Ruleset and Positive/Negative Tests

Create custom rules checking `operationId`, `summary`, `tags`, and at least one rule for schema/headers/errors. For each rule write two minimal OpenAPI fixtures: one passing, one failing; verify with a pinned Spectral CLI. Discuss how a rule requiring "every operation must define 401" triggers false positives on public endpoints.

*Evaluation hints:* use valid JSONPath and functions in `given`/`then` with actionable messages; account for OpenAPI global `security` and operation-level `security: []`; avoid blocking public health endpoints with overly broad rules. Update rule owners/docs and know when to use warnings/waivers.

### Exercise 4 — Analyze a Non-Schema Breaking Change

In `v1`, `GET /v1/orders?limit=100` is allowed, sorting each page by `createdAt asc, id asc`. Backend wants to lower max limit to 20 and change sort to `updatedAt desc`, keeping the exact same JSON schema and 200 status.

Task: explain why schema diff reports "non-breaking" while clients may skip or duplicate orders; design a migration/compatibility policy and integration tests with concurrent inserts/updates.

*Evaluation hints:* max limits, sort/cursor order, and consistency semantics are part of the contract even when schemas do not change. Need consumer telemetry, changelogs, new endpoint/version vs. preserving old behavior, and pagination stability tests.

### Exercise 5 — Write MockMvc Conformance Tests

Extending `OrderController` in section 10, add required `Idempotency-Key`, non-empty `items`, and Problem Details error handling. Write tests for:

1. Successful POST → 201, right resource `Location`, `Content-Type: application/json`, ETag, and valid body.
2. POST missing key → 400 per contract, order-creation service not invoked.
3. POST wrong media type → 415.
4. GET `Accept: application/xml` when only JSON is supported → 406.
5. PUT on an endpoint supporting only GET/HEAD → 405 with `Allow`.
6. PATCH with stale `If-Match` → 412, DB version unchanged.
7. JWT missing scope → 403 with live security filters.

*Passing criteria:* keep MVC and Security tests focused; never mistake mocked `jwt()` for real signature verification; parallel integration tests prove atomic `If-Match` and idempotency. On test failures, classify cleanly as spec mismatch, handler mapping, validation, or auth.

### Exercise 6 — Review Enum Expansion and Nullable Fields

Mobile N-2 only recognizes `Order.status` values `PENDING`, `CONFIRMED`, `CANCELLED` and its parser rejects unknown values. Backend wants to add `ON_HOLD` and change `deliveryNote` from an optional string to a required nullable string.

Task: analyze breaking risk for both responses and requests, propose strategies to preserve the old contract or launch a new version, document `null`/missing semantics, and test N-2 clients with consumer contract tests.

*Evaluation hints:* enum expansion breaks exhaustive switches; required nullable response fields differ from optional fields in schema/semantics; servers must account for slow-upgrading clients. Diff tools raise signals; consumer tests verify concrete client behavior.

### Exercise 7 — Run a Contract Review for a Payment API

The payments team proposes adding `POST /v1/payments/{paymentId}/capture`, returning 200/409/503 without idempotency; tokens only need `payments:write` without merchant ownership checks; they want to ship this week.

Task: classify risk, name mandatory reviewers, and specify pre-merge evidence. Write a PR checklist covering payment semantics, IAM/merchant authorization, idempotency, timeout retries, webhook/event reconciliation, 409/5xx error contracts, and canary/rollback.

*Evaluation hints:* this is a **critical change**; enforce object-level ownership, guarantee capture never runs twice, establish a source of truth for transaction states and auditing. Never waive security for a shipping deadline.

### Exercise 8 — Build Quality Gates and Time-Bound Exceptions

An organization has 50 public/partner APIs; 30% of operations lack `operationId`, several legacy endpoints use verb URIs, and one response example accidentally contains a real API key. Design a 3-phase rollout for linting/compatibility reviews and define exception rules.

*Evaluation hints:* revoke/rotate exposed secrets and block publication immediately; hard-to-fix legacy style rules can be baselined with new-violation blocking, owners/expiries, and planned warning-to-error transitions; critical security flaws never receive permanent waivers. Preserve released baselines, pin tooling, test consumers, and report clear PR feedback.

### Exercise 9 — Diagnose "Spec Is Right, Frontend Fails"

OpenAPI says `POST /v1/orders` returns 201 with `Location`; the live Spring app returns 201 and `Location` in curl. Yet the browser at `https://app.example.com` throws a CORS error; the gateway adds `Access-Control-Allow-Origin: *`, but the frontend sends `credentials: include` and the server returns 401 on preflight.

Task: isolate each failure layer, propose browser/gateway tests, and fix the policy without accidentally opening resources to every origin. Explain why passing spec lint + curl does not prove browser integration works.

*Evaluation hints:* OPTIONS preflights must hit CORS handling before authentication; credentialed CORS requires exact ACAO + ACAC only when cookies are truly used; gateways must not emit duplicate headers. JWT/session/CSRF need independent protection. Actual 401/403 error responses also need CORS headers for allowed origins.

### Exercise 10 — Design Developer Onboarding from OpenAPI

You are tasked with documenting `orders-api` for a partner's first integration. Write a "10-minute happy path" and "10-minute error path": obtain sandbox token, GET paginated list, POST create order with Idempotency-Key, follow `Location` to resource, handle 409 and 429, record correlation ID when contacting support. Verify HTTP examples against a mock server or test sandbox.

*Passing criteria:* zero production secrets in docs, statuses/headers/schemas consistent with OpenAPI, accurate tenant permissions, never advise blind mutation retries, and clear remediation for bad tokens/scopes.

## 15. Contract Review and Handoff Checklist

| Category | Questions before approving |
|---|---|
| **Resource/URI** | Proper nouns, methods, safe/idempotent semantics? No leaked DB design in paths? |
| **HTTP statuses** | Success uses 200/201/202/204 properly; errors use 400/401/403/404/405/406/409/412/415/422/428/429/5xx per contract? |
| **Headers** | 201 has Location; 401 has WWW-Authenticate; 405 has Allow; ETag/If-Match/Cache-Control/Vary/Retry-After accurate where relevant? |
| **Media types** | Accept distinct from Content-Type; JSON success and Problem Details errors, never 200 with error payload? |
| **Schemas** | Types/required/null/default/enum/min/max/additionalProperties accurate; examples valid and free of PII/secrets? |
| **Pagination/caching** | Limit/default/max, cursor ordering/tie-breaker/tenant scope, ETag/cache key/public-private policy clear? |
| **Idempotency** | Key used where needed; scope/fingerprint/TTL/atomic commit/retry behavior documented and tested? |
| **Security** | JWT issuer/audience/signature/expiry/scopes, object ownership, CORS/CSRF, and rate limits actually tested? |
| **OpenAPI quality** | Parse/OAS 3.1 schema/ref valid; operationId/tags/summary/security/responses complete; tool and ruleset versions pinned? |
| **Compatibility** | Diffed against released baseline; breaking and behavioral reviews done; consumer/SDK versions tested? |
| **Review** | Owner, consumer, security, SRE/DX reviewers engaged by risk; ADRs/waivers have expiries and mitigations? |
| **Provider tests** | MockMvc and live HTTP verify status/headers/body/errors/security/side effects? Gateway/CORS tests included when needed? |
| **Docs** | Previews distinct from production; changelogs/migration, quickstarts, examples, and SDK docs in sync? |
| **Rollout** | Canary, SLO alerts, fallback/rollback, and adequate deprecation windows for consumers? |
| **Traceability** | Contract revision/digest tied to service build; lint/diff/test evidence and decisions stored in PR? |

### 15.1. "Definition of Done" for an API Change

A change is not finished simply because a PR merged. Ensure:

1. OpenAPI is reviewed and its revision stored; API docs and changelog/SDK guides are synchronized.
2. Static gates pass or owned, risk-assessed, time-bound waivers are approved; zero secret leaks or security blockers.
3. Compatibility diff ran against the **released baseline** and behavioral risks were reviewed with consumers.
4. Provider runtime tests, security/object-level auth tests, and critical consumer tests pass.
5. Canary/production rollout has telemetry, rollback, and deprecation notices if applicable.
6. Evidence and accountable owners remain traceable post-release for incident response.

**Do not automate business judgment by counting checkboxes.** Reviews must still ask whether a client can use the API safely, reliably, and predictably.

## 16. Further Reading and Related Standards

- **OpenAPI Specification 3.1** — operations, `requestBody`, `responses`, `headers`, `schemas`, `securitySchemes`, `$ref`, and JSON Schema alignment.
- **JSON Schema 2020-12** — `type`, `required`, `enum`, `additionalProperties`, constraints, and null/missing semantics.
- **RFC 9110 — HTTP Semantics** — methods, status codes, `Allow`, `Location`, conditional requests, and content negotiation.
- **RFC 9111 — HTTP Caching** — `Cache-Control`, `ETag`, and `Vary` in caching.
- **RFC 9457 — Problem Details for HTTP APIs** — `application/problem+json` and machine-readable error formats.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage** — `Authorization: Bearer` and `WWW-Authenticate`.
- **W3C Trace Context** — `traceparent`/`tracestate` when correlation and tracing span HTTP.
- **Spectral documentation — Rulesets / JSONPath / Functions** — OpenAPI linting and custom style rules.
- **oasdiff documentation — Changelog / Breaking Changes** — comparing contracts across versions per tool rules.
- **Spring Framework Reference — Web MVC and Testing / MockMvc** — mappings, validation, media types, HTTP contract assertions.
- **Spring Security Reference — OAuth2 Resource Server and Testing** — Bearer/JWT/authorization and testing security chains.
- **Consumer-driven contract testing guides** (e.g., Pact) — producer–consumer coordination, provider verification, and real client expectations.
- **OWASP API Security Top 10** — object-level authorization, authentication, resource consumption, and security misconfiguration.

**Conclusion:** Style guides define "good API design" for your organization; schema validation, linting, and compatibility diffs turn checkable rules into fast CI feedback; contract tests verify live implementations; and contract reviews resolve semantic, security, and migration decisions tools cannot infer. In the `INTEGRATION_API_REST` module, always evaluate changes as a **complete HTTP contract**—resources, URIs, methods, statuses, headers, media types, schemas, permissions, caching, retries, and side effects—and release only with evidence from both **machines and humans**.
