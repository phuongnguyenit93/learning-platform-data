# Reusing Schemas, Responses, and Security Mechanisms in Specifications

An ordering platform exposes `GET /v1/orders/{orderId}`, `POST /v1/orders`, `GET /v1/customers/{customerId}`, and `GET /v1/inventory`. These four endpoints share common concepts such as monetary values, pagination metadata, authentication errors, and how bearer tokens are sent. If authors copy-paste the `Money` schema, the `401` error definition, and the `Authorization` description into every operation, the documentation quickly **diverges**: one endpoint treats `amount` as a number while another treats it as a string; one returns Problem Details while another returns `{"error": "..."}`; and the same token is documented with two conflicting delivery rules.

OpenAPI lets you declare reusable building blocks inside `components` and **reference** them with `$ref`. Three groups are especially vital for a consistent integration contract:

- **Schemas**: shape, types, constraints, and semantics of exchanged data.
- **Responses**: the contract of an HTTP response per status code, including description, headers, media types, and body schemas.
- **Security schemes**: how callers present credentials or request access, selected per operation via **security requirements**.

Key principle: **reusing descriptions does not guarantee runtime compliance**. The server must still validate data, enforce resource-level authorization, and return the right errors; clients must still inspect responses and handle credentials safely.

This lesson belongs to the chapter **Specifications and Documentation for Integration** in the **INTEGRATION_API_FUNDAMENTALS** module. The module builds the foundation of API design as a communication contract between systems, from request–response, data exchange, and HTTP to errors, versioning, security, reliability, and performance. Here, we learn how to turn repeated commitments into **one clear source of definition** while preserving space for necessary business differences.

All endpoints, tokens, scopes, quotas, URLs, and IDs in this lesson are **illustrative examples**. Syntax primarily uses **OpenAPI 3.1**, whose Schema Object aligns with JSON Schema 2020-12 per the default OpenAPI 3.1 dialect. Do not assume illustrative choices represent standard security configurations or limits for every API.

## 1. How Repeating Contracts Causes Errors

Suppose the Order API team writes separate `total` schemas across three endpoints:

```yaml
# GET /v1/orders/{id}
total:
  type: object
  required: [amount, currency]
  properties:
    amount: {type: string}
    currency: {type: string}

# POST /v1/orders
total:
  type: object
  properties:
    amount: {type: number}
    currency: {type: string, enum: [VND]}

# GET /v1/orders
total:
  type: string
```

These descriptions contradict one another, even though all three operations refer to the **same monetary concept**. Client SDK authors are forced to guess which type is right, and request validation and code generation diverge.

Similarly, if each endpoint copy-pastes `401`/`403` differently, consumers may confuse **missing authentication** with **insufficient permissions**. If token usage is described in separate prose on every page, one team may omit TLS constraints or expired-token handling.

### 1.1. Three Distinct Reuse Layers

| Layer | What is reused? | Typical declaration location |
| --- | --- | --- |
| **Data structures** | `Money`, `Order`, `PageInfo`, `Problem` | `components.schemas` |
| **HTTP contracts** | `Unauthorized`, `Forbidden`, `RateLimited`, `OrderRead` | `components.responses` |
| **Authentication models** | `bearerAuth`, `apiKeyAuth`, `oauth2` | `components.securitySchemes` |

Depending on the version, OpenAPI also supports `components.parameters`, `requestBodies`, `headers`, `examples`, `links`, `callbacks`, and `pathItems` to cut duplication. This lesson focuses on the three primary layers while showing how to combine the rest appropriately.

### 1.2. Over-Reuse Is Harmful Too

Not every object that looks similar shares the same contract:

- `CreateOrderRequest` and `OrderResponse` differ on server-assigned fields like `id`, `createdAt`, and `status`.
- `CustomerPublic` and `CustomerInternal` carry different visibility rules.
- `Money` can be shared when units, precision, and semantics match, but must not be "shared" if one API stores **VND** while another stores **cents**.
- `POST`'s `201 Created` carries `Location`, whereas `GET`'s `200 OK` may not; sharing one response would obscure that difference.

**Consolidate only when components genuinely share the same meaning and evolution policy.** Reuse is a tool to keep contracts consistent—not a goal to minimize YAML lines at all costs.

## 2. Structure of `components` and How `$ref` Works

A minimal document can be structured as follows:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: "1.0.0"
servers:
  - url: https://api.orders.example
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema: {type: string}
      responses:
        "200":
          $ref: "#/components/responses/OrderRead"
        "401":
          $ref: "#/components/responses/Unauthorized"
components:
  schemas:
    Order:
      type: object
      required: [id]
      properties:
        id: {type: string}
  responses:
    OrderRead:
      description: Order retrieved
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/Order"
    Unauthorized:
      description: Valid authentication credentials missing
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
security:
  - bearerAuth: []
```

**`components` alone does not create active routes, responses, or security constraints.** A component takes effect only where an operation or schema actually **references or applies** it. For example, declaring `bearerAuth` does not mean the API requires a bearer token unless a matching `security` requirement is applied.

### 2.1. `$ref` Is a Reference, Not Manual Copy-Paste

```yaml
schema:
  $ref: "#/components/schemas/Order"
```

`#/components/schemas/Order` is an **internal JSON Pointer** (a fragment resolving from the document root to the component). Tools resolve it to the exact `Order` definition.

Other examples:

```yaml
responses:
  "401":
    $ref: "#/components/responses/Unauthorized"
  "403":
    $ref: "#/components/responses/Forbidden"
```

Do not reference `#/components/schemas/Unauthorized` in place of a **Response Object** when reusing a full HTTP response. **Schema Object** and **Response Object** have distinct roles and shapes.

### 2.2. Component Names and JSON Pointers

Choose readable names with clear ownership and distinctions:

```text
components.schemas.Order
components.schemas.Money
components.schemas.Problem
components.responses.OrderRead
components.responses.Unauthorized
components.securitySchemes.bearerAuth
```

Component names are **reference keys**, not automatically class names in every language. However, codegen tools often derive model names from them, so renaming a component even when wire JSON is unchanged can **break generated SDK source code**—a form of tooling compatibility impact.

If a JSON Pointer token contains `~` or `/`, it must be escaped per JSON Pointer rules (`~0` for tilde, `~1` for slash). In practice, keep component names simple and stable for readability and parser reliability.

### 2.3. Internal `$ref` vs External File References

Multi-team specs often split out `schemas/order.yaml`, `responses/errors.yaml`, or a `common` directory. Technically, references can use relative URIs such as:

```yaml
schema:
  $ref: "./schemas/order.yaml"
```

When adopting external references, check:

- Paths resolve **relative to the current document's location** per URI resolution rules.
- Do your linter, codegen, and bundler tools support external references and the exact OpenAPI/JSON Schema version?
- Does the published documentation bundle all dependencies, avoiding unreachable internal file links?
- Can every reference resolve offline in CI, and are common schema versions pinned?
- Are consumers protected from fetching untrusted external URIs when parsing or bundling specs?

External examples here only demonstrate syntax; this lesson **does not create or read external files**. For standalone documents, `#/components/...` is usually simpler to test.

### 2.4. Do Not Abuse `$ref` for Arbitrary "Inheritance"

Distinguish clearly between:

- **Reference Objects** in positions like responses/parameters have strict rules on sibling fields alongside `$ref`; do not arbitrarily add properties expecting them to override the target.
- **OpenAPI 3.1 Schema Objects** follow JSON Schema semantics, where `$ref` can combine with sibling schema keywords per the dialect.

To avoid tool discrepancies, a clean habit is to **reference Response Objects intact wherever status contracts match**, and create a separate component or inline response whenever descriptions, headers, or bodies differ rather than relying on unsupported overrides. For Schema Objects, combine keywords only when JSON Schema semantics apply and you have tested your validator and codegen.

### 2.5. A Document Can Be Syntactically Valid Yet Have Broken `$ref`s

Example:

```yaml
schema:
  $ref: "#/components/schema/Order"
```

This fails because the standard section is `components/schemas` (plural). Similar errors occur when referencing an undeclared `OrderDetail` or creating circular references that some SDK generators cannot handle. Thus **linting and reference resolution** are mandatory pre-publish checks, not optional steps.

## 3. Reusing `components.schemas`: Choosing the Right Data Boundaries

Schemas describe the **type, shape, and constraints** of request/response bodies, parameters, event payloads, or nested structures. A good schema carries **stable semantics** suited to all its reuse sites.

### 3.1. Example: `Money` as a Shared Schema

```yaml
components:
  schemas:
    Money:
      type: object
      description: >
        Monetary amount in the specified currency.
        amount is a decimal string, not a floating-point number.
      required: [amount, currency]
      properties:
        amount:
          type: string
          pattern: '^(0|[1-9][0-9]*)(\.[0-9]{1,2})?$'
          examples: ["299000.00"]
        currency:
          type: string
          enum: [VND]
      additionalProperties: false
```

In this illustrative module, only `VND` is supported, with up to two fractional digits for representation and separate rounding/unit policies documented in the contract. A regex **never replaces business validation**: rules for negative amounts, upper bounds, and units are still needed. Never modify a shared `Money` globally to add foreign currencies before every endpoint referencing it supports the new semantics.

`Money` can be referenced inside multiple schemas:

```yaml
components:
  schemas:
    OrderItem:
      type: object
      required: [sku, quantity, unitPrice]
      properties:
        sku: {type: string}
        quantity: {type: integer, minimum: 1}
        unitPrice:
          $ref: "#/components/schemas/Money"
    Order:
      type: object
      required: [id, total, items]
      properties:
        id: {type: string}
        total:
          $ref: "#/components/schemas/Money"
        items:
          type: array
          items:
            $ref: "#/components/schemas/OrderItem"
```

This second snippet shows placing `$ref` inside properties and `array.items`, **assuming** all schemas live in the same document. It is not two separate `components` blocks to paste verbatim without merging keys.

### 3.2. Separating Request Models and Response Models

Do not assume one `Order` schema works unchanged for both creation and retrieval:

```yaml
components:
  schemas:
    CreateOrderRequest:
      type: object
      required: [customerId, items]
      properties:
        customerId: {type: string}
        items:
          type: array
          minItems: 1
          items: {$ref: "#/components/schemas/OrderItemInput"}
    OrderResponse:
      type: object
      required: [id, status, createdAt, total]
      properties:
        id: {type: string}
        status: {type: string, enum: [created, confirmed, cancelled]}
        createdAt: {type: string, format: date-time}
        total: {$ref: "#/components/schemas/Money"}
```

`CreateOrderRequest` prevents callers from choosing `id`, `status`, or `createdAt`. `OrderResponse` documents the fields the server guarantees to provide. Splitting schemas mitigates **mass assignment** and protects business state.

Where two schemas overlap significantly, share small sub-components like `OrderItemInput`/`Money` or use controlled composition. **Never sacrifice clarity between write models and read models** just to reuse a single class everywhere.

### 3.3. `required` Means Presence; `null` Is a Value

```yaml
type: object
required: [id, note]
properties:
  id: {type: string}
  note:
    type: [string, "null"]
```

In OpenAPI 3.1 / JSON Schema, `required` mandates **the property exists**, while `type: [string, "null"]` permits **a null value**. `{"id":"ord_1042"}` fails this schema, whereas `{"id":"ord_1042","note":null}` passes.

If `note` is optional, omit it from `required`; do not mechanically carry over OpenAPI 3.0's `nullable: true` into a 3.1 document. Never cite `default` as proof the server auto-populates missing values, as JSON Schema `default` does not require validators to mutate payloads.

### 3.4. Shared Schemas Have Wide Blast Radius

Changing `Money.amount` from `string` to `number` impacts every request and response referencing `Money`. A small edit in `components.schemas` can ripple across dozens of operations.

Therefore, before modifying a shared schema:

1. List **all direct and indirect reference sites**.
2. Classify impact separately across requests and responses.
3. Compare old vs new contracts against consumer compatibility requirements.
4. Run fixtures on every endpoint using the schema, checking errors and business behavior.
5. Version or create a new component like `MoneyV2` if legacy semantics cannot be preserved.

Even renaming `Money` in the spec without changing wire JSON can rename SDK classes; assess **developer experience and codegen** impact.

## 4. Schema Composition with `allOf`, `oneOf`, and `anyOf`

Reuse extends beyond direct `$ref` pointers. JSON Schema supports composition, yet **each keyword has distinct semantics** rather than acting as automatic class inheritance.

### 4.1. `allOf`: Must Satisfy Every Sub-Schema

```yaml
components:
  schemas:
    Identified:
      type: object
      required: [id]
      properties:
        id: {type: string}
    Timestamped:
      type: object
      required: [createdAt]
      properties:
        createdAt: {type: string, format: date-time}
    OrderMetadata:
      allOf:
        - $ref: "#/components/schemas/Identified"
        - $ref: "#/components/schemas/Timestamped"
```

`{"id":"ord_1042","createdAt":"2026-11-27T10:00:00Z"}` satisfies both sub-schemas. However, `allOf` **does not merge** definitions by copying and overriding matching properties; constraints apply **simultaneously**. If one branch requires `status` to be a string and another requires `status` to be an integer, their intersection admits **no valid values**.

**Be careful with `additionalProperties: false`** inside a sub-schema: it cannot "see" properties declared in sibling `allOf` branches. JSON Schema 2020-12 provides `unevaluatedProperties` for certain cases, though combinations must be tested against your validator and checked for tool support. Never assume OOP-style inheritance.

### 4.2. `oneOf`: Exactly One Branch

```yaml
components:
  schemas:
    PaymentMethod:
      oneOf:
        - $ref: "#/components/schemas/CardPayment"
        - $ref: "#/components/schemas/BankTransfer"
```

Valid only if the instance matches **exactly one** sub-schema. If two branches are too similar and both match, validation fails. For discriminated unions, define an explicit discriminator property, mapping, and matching schema structure instead of forcing consumers to guess variants from incidental fields.

### 4.3. `anyOf`: At Least One Branch

`anyOf` allows an object to match **one or more** branches. Do not use `anyOf` when business rules allow **strictly one variant**, and do not use `oneOf` when variants are expected to overlap. Pick keywords by the set of valid instances, not codegen preferences.

### 4.4. What Should Be Reused vs Kept Separate?

| Case | Usually better design |
| --- | --- |
| Currency/timestamps/IDs sharing exact semantics | Shared Schema Object |
| Creation request vs read response with different required fields | Separate schemas reusing shared sub-schemas |
| Two endpoints returning completely different `200` bodies | Separate Response Objects |
| Multiple endpoints sharing identical `401` headers and body | Shared Response Object |
| GET endpoint using bearer auth vs webhook using HMAC | Separate security schemes/profiles |
| Two event types sharing envelope fields with distinct payloads | Shared event envelope + per-type data schema |

**The ideal unit of reuse is a concept with clear semantics and ownership**, not arbitrary duplicate YAML blocks.

## 5. Reusing Responses: More Than Just a Body Schema

A `Response Object` is more than a JSON schema. It has a mandatory description and may define **headers, content, and links**; placed in `components.responses`, it models **a complete HTTP response contract** referenced under status codes.

### 5.1. `200` Pattern with Body

```yaml
components:
  responses:
    OrderRead:
      description: Retrieved order within authorized scope
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/Order"
```

Usage:

```yaml
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      responses:
        "200":
          $ref: "#/components/responses/OrderRead"
```

**The status code `"200"` lives under `operation.responses`**, not inside the `OrderRead` component itself. Syntactically a Response Object can sit under multiple codes, yet **should not** be reused across different HTTP semantics.

### 5.2. `201 Created` Often Needs `Location`

```yaml
components:
  responses:
    OrderCreated:
      description: Order created successfully
      headers:
        Location:
          description: URI of the newly created order resource
          schema: {type: string, format: uri-reference}
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/Order"
```

Do not reuse `OrderRead` for `OrderCreated` when you need to document `Location` or resource creation semantics. Conversely, do not force `Location` onto `200 OK` responses simply because both return the `Order` schema.

### 5.3. Responses Without a Body

```yaml
components:
  responses:
    NoContent:
      description: Operation succeeded with no response body representation
```

`204 No Content` carries no message content. If `DELETE` returns `204`, the component must **omit `content`** rather than attaching JSON or error schemas.

Reusable responses do not mean **every status has a body**. Statuses like `304 Not Modified` also carry specific HTTP semantics; never add a JSON body just because you are reusing a common template.

### 5.4. Common Errors Using Problem Details

```yaml
components:
  schemas:
    Problem:
      type: object
      description: Problem Details per RFC 9457 with stable extension code
      properties:
        type: {type: string, format: uri}
        title: {type: string}
        status: {type: integer, minimum: 100, maximum: 599}
        detail: {type: string}
        instance: {type: string, format: uri-reference}
        code: {type: string}
      additionalProperties: true
  responses:
    Unauthorized:
      description: Missing or invalid authentication credentials
      headers:
        WWW-Authenticate:
          description: HTTP authentication challenge matching scheme
          schema: {type: string}
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    Forbidden:
      description: Caller is authenticated but lacks permission
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    RateLimited:
      description: Request limit exceeded per policy
      headers:
        Retry-After:
          description: Wait duration or timestamp in HTTP syntax
          schema: {type: string}
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
```

**`Problem` in this example is an abbreviated schema**, not requiring all fields on every response: RFC 9457 defines specific semantics, and `code` is an application extension. In practice, define concrete `type`/`code` values, rules preventing internal data leaks, and per-error examples; reusing the base schema alone **does not distinguish `INVALID_TOKEN` from `INSUFFICIENT_SCOPE`**.

### 5.5. Applying Shared Error Responses in an Operation

```yaml
responses:
  "200":
    $ref: "#/components/responses/OrderRead"
  "401":
    $ref: "#/components/responses/Unauthorized"
  "403":
    $ref: "#/components/responses/Forbidden"
  "429":
    $ref: "#/components/responses/RateLimited"
```

This is an `operation.responses` fragment. It does not imply every endpoint **must** list all of these statuses, nor that `401` and `403` behave identically regardless of resource-hiding policies. Each endpoint must document **the errors it can actually emit**.

### 5.6. When Responses Need Operation-Specific Descriptions

A `409 Conflict` could mean:

- Order state forbids confirmation.
- Idempotency key is currently in progress.
- Business uniqueness was violated.

All three can share the `Problem` schema while **not necessarily sharing one Response Object** if they need distinct descriptions, headers, or examples. Create `OrderConflict`, `IdempotencyInProgress`, or inline the operation response while referencing `Problem` via `$ref`.

**Reuse the schema when body shapes match; reuse the response only when the entire HTTP response contract shares the same meaning.**

## 6. Security in OpenAPI: Declaring a Scheme vs Requiring It

OpenAPI separates two concepts:

1. **Security Scheme Object** under `components.securitySchemes` describes **the credential mechanism**: HTTP bearer, API key, OAuth 2.0, OpenID Connect, or mutual TLS per the supported OpenAPI version.
2. **Security Requirement Object** inside the `security` array specifies **which scheme and scopes an operation requires**. `security` can be placed at the document root as a default or on an individual operation as an override.

This is the most critical boundary in security reuse. Defining `bearerAuth` **does not protect any route** unless operations apply it, and declaring `security` **does not replace server-side authentication/authorization middleware**.

### 6.1. HTTP Bearer Token

```yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
      description: >
        Send access token in Authorization: Bearer <token> header.
        HTTPS only; token is verified for issuer, audience,
        expiration, signature, and API permission policies.
security:
  - bearerAuth: []
```

Here:

- `type: http` and `scheme: bearer` describe HTTP bearer authentication.
- `bearerFormat: JWT` is a **hint for tooling and docs**, not an OpenAPI rule that automatically validates JWT signatures, and bearer tokens do not always have to be JWTs.
- `bearerAuth: []` is a **Security Requirement Object** referencing the scheme name; the empty array here **does not mean the endpoint is public**. It is an empty scope list for a scheme that does not use OAuth scopes.
- Send via `Authorization: Bearer <token>` over appropriate TLS. Never pass tokens in URL queries, logs, or documentation examples using live tokens.

**Authentication** verifies the token and principal; **authorization** decides whether that principal may read `ord_1042` or create orders in this tenant. Schemas only describe the **contract**; they never replace object-level authorization checks.

### 6.2. API Key in Header

```yaml
components:
  securitySchemes:
    partnerApiKey:
      type: apiKey
      in: header
      name: X-Partner-API-Key
      description: >
        Integration key issued to partners. Must follow lifecycle
        management, key rotation, scoped permissions, and HTTPS transport.
security:
  - partnerApiKey: []
```

With `type: apiKey`, `in` specifies key placement: `query`, `header`, or `cookie`. This example uses **header** to avoid leaking keys in URLs, browser histories, and logs. Issuance, permission scoping, rotation, revocation, and rate limits require separate contracts and implementations.

Do not confuse an arbitrary header declared in `components.parameters` with a **security scheme**: header parameters describe protocol inputs, whereas security schemes tell tools **this is a credential** and enable appropriate auth flows.

### 6.3. OAuth 2.0 Client Credentials and Scopes

```yaml
components:
  securitySchemes:
    ordersOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.orders.example/oauth2/token
          scopes:
            orders:read: Read orders within authorized scope
            orders:write: Create and update authorized orders
            inventory:read: Read inventory within authorized scope
```

This example uses **client credentials** for server-to-server integration. Choosing a flow depends on caller type and your actual OAuth architecture; web/mobile apps acting on behalf of users typically need a user-facing flow such as authorization code with PKCE, never embedding client secrets inside public apps.

Strings like `orders:read` and `orders:write` are **scope names defined by the illustrative authorization server/API**. Having a `scope` does not automatically grant access to every order: the server must still check tenant, resource ownership, business roles, and resource state.

### 6.4. OpenID Connect and Mutual TLS

OpenAPI 3.1 also models other scheme types. Examples:

```yaml
components:
  securitySchemes:
    oidc:
      type: openIdConnect
      openIdConnectUrl: https://identity.example/.well-known/openid-configuration
    clientCertificate:
      type: mutualTLS
```

These are **scheme definitions**, not TLS configurations or permission to swap ID tokens for access tokens. With OIDC, distinguish **login/identity verification** from **API authorization**; only accept the token type specified by the contract. With mutual TLS, the server/gateway must actually require, verify, and bind client certificates to principals; writing `type: mutualTLS` in YAML does not turn on client certificate enforcement.

### 6.5. Never Hardcode Credentials in Examples

Wrong:

```http
Authorization: Bearer eyJhbGciOi...<real-token-copied-from-production>
X-Partner-API-Key: live-secret-value
```

Better:

```http
Authorization: Bearer <access-token>
X-Partner-API-Key: <redacted-api-key>
```

Use clear placeholders, sandbox environments, and synthetic data. If a real credential ever leaks into docs or Git, **revoke and rotate it**—merely deleting the line in a new commit is not enough.

## 7. `security` Logic: OR, AND, Inheritance, and Public Endpoints

`security` is an **array of Security Requirement Objects**. In OpenAPI:

- **Separate array elements = alternatives (OR)**.
- **Multiple scheme keys inside one object = simultaneous requirements (AND)**.

Read semantics carefully, because a single YAML hyphen changes the meaning completely.

### 7.1. OR: Accept Either Bearer or API Key

```yaml
security:
  - bearerAuth: []
  - partnerApiKey: []
```

This means **either option** satisfies the operation's security requirement—not that callers must send both. Use OR only when the system genuinely supports equivalent credential types under aligned permission policies; never assume one credential automatically inherits the other's permissions.

### 7.2. AND: Require Bearer and API Key Together

```yaml
security:
  - bearerAuth: []
    partnerApiKey: []
```

Two schemes inside one object mean **both must be satisfied simultaneously**. If the gateway checks `X-Partner-API-Key` while the backend validates bearer tokens, establish clear trust boundaries and identity forwarding; never assume declaring AND creates true two-factor security by itself.

### 7.3. OAuth 2.0 Scopes in Requirements

```yaml
security:
  - ordersOAuth: [orders:read]
```

The client needs a credential matching `ordersOAuth` with the `orders:read` scope. Writing:

```yaml
security:
  - ordersOAuth: [orders:read, inventory:read]
```

creates **one option requiring both scopes**, not a choice between them. If business rules allow **either** `orders:read` **or** `orders:admin`, use two separate requirement objects:

```yaml
security:
  - ordersOAuth: [orders:read]
  - ordersOAuth: [orders:admin]
```

And ensure `orders:admin` is declared in the scheme's scope catalog (if supported by the provider) and enforced at runtime. In real APIs, never invent scope names inside operations without authorization-server policy backing them.

### 7.4. Inheritance and Overrides

A spec can set a document-wide default:

```yaml
security:
  - bearerAuth: []
```

Operations without their own `security` **inherit this default**. If an operation declares its own `security`, it **replaces the root requirement entirely**—never merging or appending automatically.

Example:

```yaml
paths:
  /v1/orders:
    get:
      security:
        - ordersOAuth: [orders:read]
      responses:
        "200": {description: Authorized order list returned}
```

This `GET` operation **requires only `ordersOAuth` per its own requirement**, without also requiring `bearerAuth` from the root. To achieve **AND** or **OR**, declare it explicitly inside the operation.

### 7.5. `security: []` vs `security: [{}]`

Two forms commonly confused:

```yaml
# Operation clears OpenAPI security requirements
security: []
```

An empty array **removes root-level security requirements** for that operation; use it only when an endpoint legitimately requires no credentials, such as an approved public health check.

```yaml
# Anonymous access option alongside an authenticated option
security:
  - {}
  - bearerAuth: []
```

An empty object represents an **anonymous access option**; the array offers both anonymous and bearer options—meaning **optional authentication** under the contract, not logged-in-only access.

By contrast:

```yaml
security:
  - bearerAuth: []
```

**requires bearer authentication**, even though the scheme's scope list is empty. Never see `[]` there and assume the endpoint is public.

### 7.6. Do Not Substitute Security Schemes for Data Permissions

Example:

```text
GET /v1/orders/ord_1042
Authorization: Bearer <valid-token>
```

A valid token does not mean the caller may read `ord_1042`. The server must still check **tenant, principal, resource, and role**, returning `403` or `404` per anti-enumeration policy. OpenAPI's `security` mechanism expresses operation-level credential/scope requirements; **it does not model all object-level authorization**.

## 8. Reused Security Responses Must Match Runtime

An `Unauthorized` component may document `401` with `WWW-Authenticate`, leaving two independent checks:

1. **Does runtime actually return `401` and the right challenge** when credentials are missing or invalid under the HTTP auth scheme?
2. **Does OpenAPI accurately describe** that status, header, and body?

If a public operation declares `security: []`, do not blindly inject `401` into its responses as if a token were always required. If an endpoint permits anonymous callers yet alters responses based on credentials, document that specific behavior.

### 8.1. `401` and `403`

| Status | Typical meaning | Contract guidance |
| --- | --- | --- |
| `401 Unauthorized` | Missing or invalid credentials for a protected resource | Include matching `WWW-Authenticate` challenge and safe error body |
| `403 Forbidden` | Server understood request but denies access | Discourage blind retries with the same token; avoid leaking tenant/resource info |
| `404 Not Found` | Resource missing or hidden by visibility policy | Do not reveal existence when unauthorized |
| `429 Too Many Requests` | Request limit exceeded | Include `Retry-After` if applicable and clear quota scope |

Do not assume **every `401` shares the same JSON code**, or return `403` for invalid token signatures without explanation. Align authentication middleware, gateway, authorization service, and API schema.

### 8.2. `401` Example with Problem Details

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.orders.example/problems/unauthorized",
  "title": "Valid authentication credentials missing",
  "status": 401,
  "code": "UNAUTHORIZED"
}
```

This is an illustrative response. Implementations must handle expired/invalid/wrong-audience/insufficient-scope tokens per policy, withhold attacker-helpful internals, and avoid logging tokens.

### 8.3. Do Not Use Shared Responses to Mask Business Differences

If one endpoint returns `403` for missing `orders:write` while another returns `403` because the user is outside the order's tenant, both may share the `Problem` schema while needing distinct **error types/codes and descriptions** so consumers know what action is permitted. Reuse at the **schema** level is broader than reuse at the **full response** level.

## 9. Also Reusing `parameters`, `requestBodies`, `headers`, and `examples`

Two endpoints sharing the same pagination contract should not copy-paste `limit`/`cursor` constraints repeatedly:

```yaml
components:
  parameters:
    PageLimit:
      name: limit
      in: query
      description: Maximum records per page
      schema: {type: integer, minimum: 1, maximum: 100, default: 20}
    PageCursor:
      name: cursor
      in: query
      description: Server-issued opaque cursor
      schema: {type: string}
```

Usage:

```yaml
parameters:
  - $ref: "#/components/parameters/PageLimit"
  - $ref: "#/components/parameters/PageCursor"
```

A **Parameter Object** combines `name` and `in`: two parameters with the same name in different locations are distinct parameters. Path-level parameters apply across operations; operation-level parameters override matching `(name, in)` pairs within OAS rules. Never use a parameter `$ref` as a substitute for a request body schema.

### 9.1. Reusable Request Body

```yaml
components:
  requestBodies:
    CreateOrder:
      required: true
      description: Payload required to create an order
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/CreateOrderRequest"
```

Usage:

```yaml
requestBody:
  $ref: "#/components/requestBodies/CreateOrder"
```

Note: `required: true` on a request body component requires **the request body itself to be present**, distinct from `required` on **properties inside the JSON schema**. Having a required body does not mean every property inside it is required.

### 9.2. Shared Response Headers

```yaml
components:
  headers:
    RequestId:
      description: Correlation ID for tracing requests across systems
      schema: {type: string}
```

Reused inside a response:

```yaml
headers:
  X-Request-Id:
    $ref: "#/components/headers/RequestId"
```

A Header Object inside `components.headers` does not define its own header name, since the name comes from the map key inside `Response Object.headers`. Renaming `X-Request-Id` to another name is a separate contract decision.

### 9.3. Examples and Schemas Must Align

```yaml
content:
  application/json:
    schema:
      $ref: "#/components/schemas/Order"
    examples:
      confirmed:
        summary: Confirmed order
        value:
          id: ord_1042
          status: confirmed
          total:
            amount: "299000.00"
            currency: VND
```

Examples clarify shape, yet **nice examples do not replace schemas**. Validate examples against schemas and field-permission logic in CI. Avoid putting real customer emails, tokens, orders, or IDs into public documentation.

## 10. Complete OpenAPI 3.1 Example: Reusing Schemas, Responses, and Security

The example below models an API with two operations: reading an order and creating an order. It is a **structurally complete OpenAPI illustration**, not a server implementation. All paths, token URLs, statuses, and limits are chosen for study.

```yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: "1.0.0"
  description: >
    API illustrating reuse of schemas, responses,
    parameters, requestBodies, and securitySchemes.
servers:
  - url: https://api.orders.example

security:
  - ordersOAuth: [orders:read]

paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Read an authorized order
      parameters:
        - $ref: "#/components/parameters/OrderId"
      security:
        - ordersOAuth: [orders:read]
      responses:
        "200":
          $ref: "#/components/responses/OrderRead"
        "401":
          $ref: "#/components/responses/Unauthorized"
        "403":
          $ref: "#/components/responses/Forbidden"
        "404":
          $ref: "#/components/responses/NotFound"
        "429":
          $ref: "#/components/responses/RateLimited"

  /v1/orders:
    post:
      operationId: createOrder
      summary: Create an order
      parameters:
        - $ref: "#/components/parameters/IdempotencyKey"
      requestBody:
        $ref: "#/components/requestBodies/CreateOrder"
      security:
        - ordersOAuth: [orders:write]
      responses:
        "201":
          $ref: "#/components/responses/OrderCreated"
        "400":
          $ref: "#/components/responses/BadRequest"
        "401":
          $ref: "#/components/responses/Unauthorized"
        "403":
          $ref: "#/components/responses/Forbidden"
        "409":
          $ref: "#/components/responses/OrderConflict"
        "422":
          $ref: "#/components/responses/UnprocessableOrder"
        "429":
          $ref: "#/components/responses/RateLimited"

components:
  securitySchemes:
    ordersOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.orders.example/oauth2/token
          scopes:
            orders:read: Read permitted orders
            orders:write: Create permitted orders

  parameters:
    OrderId:
      name: orderId
      in: path
      required: true
      description: Opaque order ID
      schema: {type: string, minLength: 1}
    IdempotencyKey:
      name: Idempotency-Key
      in: header
      required: true
      description: >
        Stable key for a logical create operation;
        namespace, fingerprint, and retention follow the API contract.
      schema: {type: string, minLength: 1, maxLength: 128}

  requestBodies:
    CreateOrder:
      required: true
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/CreateOrderRequest"
          examples:
            simple:
              value:
                externalOrderId: ext_1042
                customerId: cus_203
                items:
                  - sku: SKU-101
                    quantity: 3

  schemas:
    Money:
      type: object
      required: [amount, currency]
      properties:
        amount:
          type: string
          pattern: '^(0|[1-9][0-9]*)(\.[0-9]{1,2})?$'
        currency:
          type: string
          enum: [VND]
      additionalProperties: false

    OrderItemInput:
      type: object
      required: [sku, quantity]
      properties:
        sku: {type: string, minLength: 1}
        quantity: {type: integer, minimum: 1}
      additionalProperties: false

    CreateOrderRequest:
      type: object
      required: [externalOrderId, customerId, items]
      properties:
        externalOrderId: {type: string, minLength: 1, maxLength: 64}
        customerId: {type: string, minLength: 1}
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            $ref: "#/components/schemas/OrderItemInput"
      additionalProperties: false

    Order:
      type: object
      required: [id, status, total, createdAt]
      properties:
        id: {type: string}
        status:
          type: string
          enum: [created, confirmed, cancelled]
        total:
          $ref: "#/components/schemas/Money"
        createdAt: {type: string, format: date-time}
      additionalProperties: false

    Problem:
      type: object
      properties:
        type: {type: string, format: uri}
        title: {type: string}
        status: {type: integer, minimum: 100, maximum: 599}
        detail: {type: string}
        code: {type: string}
      additionalProperties: true

  responses:
    OrderRead:
      description: Order retrieved
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/Order"
    OrderCreated:
      description: Order created successfully
      headers:
        Location:
          description: URI of the new order
          schema: {type: string, format: uri-reference}
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/Order"
    BadRequest:
      description: Malformed request syntax
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    Unauthorized:
      description: Valid credentials missing
      headers:
        WWW-Authenticate:
          description: Challenge matching the active scheme
          schema: {type: string}
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    Forbidden:
      description: Insufficient permissions for the operation or resource
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    NotFound:
      description: Visible resource not found
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    OrderConflict:
      description: State or business uniqueness conflict
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    UnprocessableOrder:
      description: Syntactically valid input failing business rules
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    RateLimited:
      description: Request rate limit exceeded
      headers:
        Retry-After:
          description: Delta-seconds or HTTP-date
          schema: {type: string}
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
```

### 10.1. Reading the Example as a Dependency Graph

```mermaid
flowchart TD
    G["GET /v1/orders/{orderId}"]
    P["POST /v1/orders"]
    R1["components.responses.OrderRead"]
    R2["components.responses.OrderCreated"]
    R3["Common error responses"]
    O["components.schemas.Order"]
    M["components.schemas.Money"]
    CR["components.requestBodies.CreateOrder"]
    S["components.schemas.CreateOrderRequest"]
    A["components.securitySchemes.ordersOAuth"]
    G --> R1 --> O --> M
    P --> R2 --> O
    G --> R3
    P --> R3
    P --> CR --> S
    G -->|"security requirement: orders:read"| A
    P -->|"security requirement: orders:write"| A
```

Changing `Money` indirectly affects both `OrderRead` and `OrderCreated`. Changing `ordersOAuth` or its scopes affects every operation referencing it. That is **why reuse must always be paired with impact analysis**.

### 10.2. What the Example Does Not Guarantee

This specification alone does not fully describe or enforce:

- Business rules computing totals from items, taxes, discounts, or inventory.
- How tenant/ownership checks verify `orderId` and `customerId`.
- Specific application error codes and every retry/idempotency scenario.
- TLS settings, OAuth authorization server config, key rotation, and token issuance policies.
- `Idempotency-Key` TTL, rate quotas, pagination, and operational SLOs.
- Detailed security challenges for invalid bearer tokens or insufficient scopes.
- Runtime validators, server code, or actual test suites.

**A well-structured OpenAPI file is still only a specification.** Turning it into a trustworthy contract requires connecting schemas to server behavior, tests, and operational docs.

## 11. Reuse and Managing Contract Changes

A shared component acts like an **internal public API inside the spec**: editing it alters multiple endpoints simultaneously. Every component therefore needs **clear ownership, semantics, versioning, and stability expectations**.

### 11.1. When to Edit a Component vs Create a New One

| Change | Usually appropriate option | Rationale |
| --- | --- | --- |
| Fix description typo without altering meaning | Edit shared component | Maintains consistency |
| Add valid example without altering schema | Edit shared component + test examples | Improves docs |
| Change `Money.amount` from string to number | Create `MoneyV2`/version if old contract cannot be kept | Could break every consumer |
| Add `required` field to shared request schema | Review all endpoints/consumers; consider separate schema | Previously valid requests get rejected |
| Separate `403` for specific business rules | Keep shared `Problem`, create dedicated response | Avoid forcing distinct errors into one response |
| Switch bearer to OAuth scopes | Analyze security requirements/rollout; support transition per policy | Existing clients may lose access |
| Add required response header for one operation only | Separate response component or inline | Avoid misapplying headers elsewhere |

### 11.2. Beware "Edit One Place, Break Dozens of Routes"

Suppose `Money.amount` originally allowed decimal strings with two fractional digits, and another team wants to enforce a `minimum`. Editing the shared component without distinguishing **response schemas** from **request schemas** risks:

- A `GET` endpoint returning historical data that fails the new validation.
- A `POST` endpoint rejecting amounts that were previously valid.
- Generated SDKs changing types or annotations.
- Signed partner contract tests failing compatibility checks.

Solution: build a **dependency map from `$ref`s**, assess request vs response impacts, run contract diffs, and classify breaking changes before merging.

### 11.3. Consistency Does Not Mean Everything Looks Identical

Do not create a `Generic200Response` with `schema: {type: object}` and force every endpoint onto it, because:

- SDKs cannot generate useful typed models.
- API docs cannot list required fields.
- Validation misses shape defects.
- Business failures risk getting buried inside `200` bodies.

**Reusing stable primitives like `Problem` or `Money` while keeping semantically accurate per-endpoint responses** beats one generic "mega-component."

## 12. Writing Usable Security Contracts for Integrators

A Security Scheme Object can be syntactically valid yet give implementers too little guidance. Integration docs must clarify:

| Consumer question | What documentation must state clearly |
| --- | --- |
| Where do I get credentials? | Authorization server / onboarding / client registration, using valid environment URLs only |
| Which scheme applies to a route? | Bearer/API key/OAuth2/mTLS and operation OR/AND rules |
| What scope does the credential carry? | Scopes, audience, tenant, and resource permissions per policy |
| How is the credential sent? | Exact header and HTTP syntax; never in URLs or logs |
| What when credentials expire? | Refresh/reissue flow and bounded retries |
| What when scopes are missing? | `403`/appropriate error code; never switch identities to bypass checks |
| What when a token is rejected? | `401`/challenge; never infinitely retry the same token |
| How do key rotation/revocation work? | Transition window, update steps, error signals, runbooks |
| Are TLS client certificates needed? | Config outside OpenAPI plus trust and certificate rotation |
| Are sandbox/test accounts available? | Synthetic data usage, test quotas, and environment resets |

**Never include real client secrets, private keys, or live tokens in OpenAPI.** Those belong in secret management; specs describe only the **public protocol and configuration** needed to connect.

### 12.1. Confusing ID Tokens with Access Tokens

An integration authenticating via OpenID Connect receives both an ID token and an access token. An ID token attests authentication session details **for the relying party**, not necessarily authorization to call Orders API. Specify **the exact token type, issuer, audience, and scopes/claims** accepted by the API.

Never write:

```text
Any valid JWT bearer token is accepted.
```

Because a validly signed JWT with the **wrong audience** or an untrusted issuer must still be denied access to resources.

### 12.2. API Keys Do Not Replace Object-Level Authorization

Partner X's API key must not read Partner Y's orders merely because the key is valid. Even when the spec declares:

```yaml
security:
  - partnerApiKey: []
```

the backend must still verify the authenticated `partnerId`/`tenantId` and resource ownership, never trusting a tenant name passed in a query or body as proof of identity.

### 12.3. Reusing a Scheme Does Not Mean Sharing One Permission Policy

Two endpoints can share `ordersOAuth` while requiring different scopes:

```yaml
# Read order
security:
  - ordersOAuth: [orders:read]

# Create order
security:
  - ordersOAuth: [orders:write]
```

The token issuance mechanism is shared, **required permissions differ**. While an authorization server or API may implement scope hierarchies, OpenAPI does not automatically assume `orders:write` implies `orders:read` unless explicitly modeled and implemented.

### 12.4. Catching Accidental Public Exposure During Refactors

An easy mistake:

```yaml
# At root level:
security:
  - bearerAuth: []

# On an operation copy-pasted from health check:
security: []
```

The second operation **clears the default auth requirement**. If the author mistakenly thinks `[]` means "inherit," the docs claim the endpoint needs no credentials while the server still enforces auth—or worse, gateways/generators consume the spec to generate policies and accidentally open the live route.

Add a **lint rule** flagging `security: []` or `security: [{}]` on routes outside an approved public allowlist; still review manually before blocking, since legitimate public endpoints exist.

## 13. From Copy-Paste to Components: A Controlled Refactor

Suppose a spec currently defines three endpoints:

```text
GET /v1/orders/{id}
GET /v1/orders
POST /v1/orders
```

Each inline-defines `401`, `403`, `Problem`, and security. We want to eliminate duplication without changing meaning.

### 13.1. Before Refactor: Divergent Error Descriptions

```yaml
# Fragment on GET /v1/orders/{id}
responses:
  "401":
    description: Missing token
    content:
      application/json:
        schema:
          type: object
          properties:
            message: {type: string}

# Fragment on GET /v1/orders
responses:
  "401":
    description: Unauthorized
    content:
      application/problem+json:
        schema:
          type: object
          properties:
            code: {type: string}
```

This could be a **documentation bug**, or **two genuinely different runtime contracts**. Do not "standardize" the spec by blindly switching everything to Problem Details if a legacy endpoint still returns `{"message":"..."}`.

### 13.2. Refactor in the Right Order

1. **Observe and confirm runtime**: exact statuses, headers, media types, and bodies of each endpoint.
2. If runtime differs, decide between **backend migration** or keeping separate components; never erase differences on paper alone.
3. Extract a shared `Problem` schema where body contracts align.
4. Extract a shared `Unauthorized` Response Object only when status semantics, headers, and content truly match.
5. Define shared `securitySchemes`, then apply per-operation `security` requirements and exact scopes.
6. Replace copy-paste with `$ref`; **compare resolved contracts before vs after** rather than diffing raw YAML text alone.
7. Run provider/consumer tests and check whether generated SDKs changed.

### 13.3. Normalization Workflow Diagram

```mermaid
flowchart TD
    A["Operations with copy-pasted definitions"]
    B["Check current runtime contracts"]
    C{"Truly identical semantics?"}
    D["Define shared schema / response / scheme"]
    E["Keep separate components or plan API migration"]
    F["Replace with $ref + declare security requirements"]
    G["Resolve refs + lint + contract tests"]
    H{"Consumer/server behavior still valid?"}
    I["Publish versioned specification"]
    J["Fix mapping/docs or roll back"]
    A --> B --> C
    C -->|"Yes"| D --> F
    C -->|"No"| E --> G
    F --> G --> H
    H -->|"Yes"| I
    H -->|"No"| J --> B
```

### 13.4. Verifying Equivalence of a Refactor

If the goal is **purely reorganizing the spec**, the resolved output should express **the exact same API contract**: identical request/response shapes, status codes, headers, security requirements, examples, and critical descriptions. Flipping `security: []` to bearer-required inside a refactor is **not a cosmetic edit**, even if well-intentioned; it is a contract change requiring review and rollout.

## 14. Static OpenAPI Checks: Linting, Bundling, and Reference Resolution

Once components are extracted, the most common bugs are **broken references**, **mismatched deduplication**, or **declared schemes left unapplied**.

### 14.1. Steps to Include in CI

| Step | Goal | Sample failure |
| --- | --- | --- |
| Parse YAML/JSON | Valid syntax | Bad indentation, duplicate keys silently overwritten |
| Validate OpenAPI structure | Objects in valid slots, version-compliant fields | `components.schema` instead of `components.schemas` |
| Resolve `$ref` | Every pointer reaches an existing target of right type | `#/components/responses/Missing` |
| Bundle if multi-file | Package dependencies, verify versions | `./schemas/common.yaml` missing at publish |
| Schema validation | Required/types/composition match JSON Schema dialect | Conflicting `allOf` yielding unsatisfiable schema |
| Lint conventions | Naming, `operationId`, errors, descriptions, security policies | Public route outside allowlist |
| Validate examples | Examples match schemas and media types | Numeric `amount` when schema requires string |
| Check generated SDK | Model/operation names and type changes | Component rename alters SDK type |
| Semantic/contract tests | Runtime matches contract | API returns old error JSON despite docs switching to Problem |
| Security review | Authorization and secret hygiene | `security: []` falsely marks endpoint public |

A linter does not know all business semantics. Seeing "valid OpenAPI" confirms only that **the spec satisfies structural rules checked by the tool**, not that endpoints behave accurately, meet SLOs, or enforce authorization.

### 14.2. Custom Project Lint Rules

Example CI requirements:

```text
LINT-01: Every operation has a unique, stable operationId.
LINT-02: Every $ref resolves to a target of the matching object type.
LINT-03: No 204 response declares a content body.
LINT-04: Every operation has an explicit security policy (root or override).
LINT-05: security: [] is allowed only on the public allowlist.
LINT-06: No real credentials appear in examples.
LINT-07: Every error response has a description.
LINT-08: Problem responses use application/problem+json properly.
LINT-09: Shared components declare an owner/version or change policy.
LINT-10: No duplicate/conflicting component names after bundling.
```

This is a **suggested ruleset**, not configuration syntax for any specific linter. Tools catch only part of what matters; pair them with tests. Pattern-based secret scanners can miss live tokens or trigger false positives, so human security workflows remain necessary.

### 14.3. Validating Examples Against Schemas and Semantics

Given `Money` specifies `amount` as a string:

```json
{"amount":"299000.00","currency":"VND"}
```

matches the illustrative schema type, whereas:

```json
{"amount":299000,"currency":"VND"}
```

mismatches `amount`'s **type**. Wrong examples lead consumers to paste broken code assuming numbers are accepted; always validate schemas and examples together.

### 14.4. Test Live Responses, Not Just Files

An API might specify `401` with `application/problem+json` while the gateway emits HTML `401`; or promise `201` with `Location` while runtime omits the header. Run smoke and contract tests through the real gateway/proxy, not solely in-process unit tests.

## 15. Reusing Across Multiple APIs and Teams

Across a multi-API organization, teams often share libraries of `Problem`, `Money`, `PageInfo`, and common security schemes. However, referencing **a mutable file on a main branch** triggers cascading unintended changes.

### 15.1. Pick Concepts That Are Genuinely Shared

Good candidates to share:

- Primitives with unified semantics: `Money` under a single currency policy, shared `ErrorCode` namespaces.
- Standard envelopes: `Problem` and pagination metadata when APIs truly share the same contract.
- Security schemes integrating with a shared identity provider with clear scopes.
- Trace, request ID, and rate-limit headers defined consistently.

Avoid sharing solely due to matching names:

- CRM's internal `Customer` vs Billing's public `Customer`.
- Payment `status` vs order `status`.
- `CONFLICT` errors carrying different retry rules.
- `User` schemas containing PII on an endpoint needing only display names.

### 15.2. Pin Versions of Shared Components

When resolving external `$ref`s or consuming schema packages:

- Pin **versions or immutable artifacts** of shared contracts.
- Inspect release notes and diffs before upgrading dependencies.
- Never allow today's publish to resolve the same URI and silently pull a changed schema tomorrow.
- Ensure codegen and documentation portals consume **the exact same version**.
- Assign owners to approve breaking changes.

The version of a **shared schema package** and the **public API version** are separate concepts; bumping an internal package must never silently mutate wire contracts promised to consumers.

### 15.3. Avoid "Kitchen-Sink" Library Components

A `CommonObject` with 60 optional fields embedded across every endpoint makes documentation **imprecise**:

- Readers cannot tell which fields are actually returned.
- Consumers/SDKs handle excessive null checks.
- Security reviewers struggle to classify sensitive fields.
- Schema diffs lose precision per operation.

Prefer small, semantically crisp components, disciplined composition, and **endpoint-specific schemas** reflecting exact data contracts.

## 16. Security of the Specification Artifact and Processing Tools

OpenAPI files feed documentation portals, code generators, mock servers, and CI pipelines. Because specs act as **executable inputs to downstream tooling**, manage supply-chain and data risks carefully.

### 16.1. Keep Secrets and Real Sensitive Data Out

Specs frequently hold:

- Internal `servers.url` hostnames.
- `tokenUrl`/OIDC discovery URLs.
- Examples with customer payloads.
- Error descriptions revealing infrastructure topology.
- External `$ref`s to private URIs.

Not all of these are secrets, yet **access to documentation must match its environment**. Public docs should use approved hostnames, synthetic data, and never expose private internal endpoints.

### 16.2. Resolve External References Within Trust Boundaries

When a build pipeline ingests third-party specs, never let tools blindly fetch arbitrary remote `$ref`s over the network or read arbitrary local files without sandboxing. Enforce scheme/host/path allowlists, network controls, size limits, and recursion depth caps to mitigate SSRF, file disclosure, and DoS via reference graphs.

This is **document-processing security**, distinct from `securitySchemes` protecting the runtime API.

### 16.3. Spec-to-Gateway Automation Requires Review

Some platforms generate gateway rules, mock behaviors, or client SDKs from OpenAPI. Changing:

```yaml
security:
  - bearerAuth: []
```

to:

```yaml
security: []
```

on an operation can cause **spec-driven automation** to alter live route protection. Treat OpenAPI as configuration-grade code: changes require security review, approvals, and runtime access tests.

## 17. OpenAPI Version Changes and Tooling Compatibility

OpenAPI 3.0 and 3.1 look similar yet differ meaningfully. For toolchains targeting 3.0, never change `openapi: 3.0.3` to `openapi: 3.1.0` expecting every validator and codegen to behave identically.

### 17.1. Key Differences to Watch

| Topic | OpenAPI 3.0.x | OpenAPI 3.1 |
| --- | --- | --- |
| Schema Object | Subset/variant of JSON Schema with OAS-specific quirks | Aligns with JSON Schema 2020-12 under OAS default dialect |
| Nullable | `nullable: true` paired with single type | JSON Schema type arrays, e.g., `type: [string, "null"]` |
| `$ref` in Schema Objects | Sibling keywords may be ignored depending on tool/context | Modern JSON Schema semantics for Schema Objects |
| Security Schemes | HTTP/OAuth2/API key/OpenID Connect | Same types plus `mutualTLS` support |
| Root `webhooks` | No equivalent root keyword in 3.0 structure | Native root `webhooks` support in OpenAPI 3.1 |

**Never assume a tool claiming OpenAPI 3.1 support handles every JSON Schema 2020-12 feature.** Test `type` unions, `unevaluatedProperties`, `oneOf`, external references, and SDK generation directly.

### 17.2. Place `$ref` on the Right Object Type

Inside an OpenAPI 3.1 Schema Object, validators apply the active JSON Schema dialect. When `$ref` acts as a **Reference Object** substituting for a Response Object, Parameter Object, or Request Body Object, only Reference Object sibling keywords allowed by the spec apply; do not expect adding `content` next to `$ref` to override a referenced response.

Misplaced expectation:

```yaml
responses:
  "200":
    $ref: "#/components/responses/OrderRead"
    content:
      application/xml:
        schema: {type: object}
```

An author might expect `content` to override `OrderRead`, yet that is **not valid Response Object overriding via Reference Object**. If XML is required, define a Response Object supporting both media types, create a dedicated component, or inline the response rather than relying on an ignored sibling `content`.

### 17.3. Shared Error Responses Must Not Falsify Statuses or Bodies

A base `Problem` schema works across `400`, `401`, `403`, `409`, `422`, and `429`, provided:

- `status` inside Problem Details matches the actual HTTP status when sent.
- Error `type` and `code` identify the specific error.
- HTTP headers like `WWW-Authenticate` or `Retry-After` sit on the right responses.
- `204` and `304` never get a shared JSON error body attached.

Never write one `ErrorResponse` and blindly `$ref` it on every `4xx` without analyzing behavior.

### 17.4. "Single Source of Truth" Does Not Mean "Single File Only"

You can split sources across files and bundle into a single OpenAPI release artifact. What matters is the pipeline:

```text
Reviewed sources + pinned versions
    -> resolve $ref
    -> validate/schema lint/examples
    -> generate SDK/docs/tests
    -> publish immutable contract artifact
```

If the docs portal renders one bundle while partners run codegen against stale sources or floating external dependencies, **consistency breaks**. Publish one versioned artifact with clear checksums/identifiers and change history.

## 18. Practical Workflow for Choosing the Right Reuse Granularity

When you spot two similar YAML blocks, do not extract a component immediately. Walk through this process:

1. **Check semantics:** do both definitions mean the same thing, serve request vs response identically, and share an owner?
2. **Compare runtime behavior:** do both endpoints actually return the same status, headers, media types, schemas, and error codes?
3. **Evaluate security boundaries:** do they share scopes and field visibility? If not, keep them separate.
4. **Pick the right abstraction:** reuse primitives/schemas, responses, parameters, or security schemes rather than copying everything.
5. **Choose stable names:** name by domain meaning, such as `OrderRead` instead of `Response200`.
6. **Add references:** declare under `components` and use `$ref` on matching object types; for security, use `security` requirements instead of `$ref`.
7. **Check blast radius:** how many operations are affected if constraints tighten or loosen later?
8. **Lint and test:** resolve refs, validate examples, test SDKs, runtime auth, and consumer contracts.
9. **Publish/version:** ensure docs, codegen, and mocks consume the exact same contract artifact.
10. **Monitor drift:** when runtime or schemas change, re-run verification rather than patching one docs page alone.

### 18.1. Quick Decision Flowchart

```mermaid
flowchart TD
    A["Two similar definition blocks"]
    B{"Same semantics and owner?"}
    C{"Same HTTP response<br/>status/headers/body?"}
    D["Reuse schema/primitive"]
    E["Reuse Response Object"]
    F["Keep separate or versioned migration"]
    G{"Same security scheme<br/>but different scopes?"}
    H["Shared securityScheme<br/>per-operation requirement"]
    I["Separate security profile"]
    A --> B
    B -->|"No"| F
    B -->|"Yes"| C
    C -->|"Yes"| E
    C -->|"No"| D
    D --> G
    E --> G
    G -->|"Yes"| H
    G -->|"No"| I
```

This diagram is an analysis guide, not a rule that shared schemas mandate shared security schemes. APIs frequently share data schemas with completely different security profiles, or share security schemes across completely different business responses.

### 18.2. Pre-Publish Verification Sequence

Conceptual pipeline:

```text
parse(source)
  -> validateOpenApiVersionAndStructure()
  -> resolveAllReferences()
  -> verifyComponentNamesAndTypes()
  -> checkSecurityPolicyPerOperation()
  -> validateExamplesAgainstSchemas()
  -> compareResolvedContractToPreviousRelease()
  -> executeProviderAndConsumerContractTests()
  -> securityReviewForCredential/permissionChanges()
  -> publishVersionedArtifact()
```

This is **quality-gate pseudocode**, not CLI commands for a particular tool. Real pipelines combine validators/linters, contract tests, and security checks.

### 18.3. Never Let Documented `security` Diverge from Live Policy

Watch out for three failure states:

| Documentation | Runtime | Risk |
| --- | --- | --- |
| Requires bearer | Public at runtime | **Vulnerability**: docs cannot protect an open endpoint |
| Public `security: []` | Requires bearer at runtime | **Broken integration**: clients fail to send tokens |
| Requires `orders:read` | Accepts any valid token | **Authorization flaw**: scopes go unenforced |

Always maintain **live authentication integration tests** per route: missing token, invalid token, missing scope, wrong tenant, and fully authorized token. OpenAPI defines expectations; tests verify enforcement.

## 19. Verification Matrix for Component Reuse and Security

When authoring tests, pin the **OpenAPI release artifact**, use isolated mock/real servers with test permissions and tokens, and match schema validator versions. The test IDs below are **contract test proposals**, not recorded test runs.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| REUSE-01 | `OrderRead` references `Order` | Reference resolves to the exact Schema Object |
| REUSE-02 | `Order.total` references `Money` | Property inherits shared types and constraints |
| REUSE-03 | `OrderItem` uses `array.items.$ref` | Every array item validates against target schema |
| REUSE-04 | `$ref` uses `components/schema` instead of `schemas` | CI reports unresolved reference |
| REUSE-05 | `$ref` targets nonexistent component | Build/lint fails |
| REUSE-06 | `Response Object` confused with `Schema Object` | CI rejects mismatched target type/structure |
| REUSE-07 | External `$ref` misses file during bundling | Publish fails; incomplete artifact blocked |
| REUSE-08 | External `$ref` points outside URI allowlist | Build sandbox blocks untrusted external fetch |
| REUSE-09 | Shared `Money` changes `amount` type | Schema diff flags every affected endpoint |
| REUSE-10 | Component `Money` renamed | Codegen/SDK impact evaluated, not treated as cosmetic |
| REUSE-11 | `CreateOrderRequest` omits server-owned `id` | Callers cannot mass-assign IDs in requests |
| REUSE-12 | `OrderResponse` requires `id,status,createdAt` | Runtime response includes all fields with right types |
| REUSE-13 | `note` is required yet nullable | Missing rejected; `null` accepted per schema |
| REUSE-14 | `allOf` branches hold conflicting constraints | Tests detect unsatisfiable schema or bad output |
| REUSE-15 | `oneOf` matches two branches simultaneously | Validator flags ambiguity/invalid instance |
| REUSE-16 | `additionalProperties: false` inside `allOf` | Tests reflect real JSON Schema rules, not OOP guesses |
| REUSE-17 | `201` references `OrderCreated` | Documents `Location` and `Order` body |
| REUSE-18 | `200` references `OrderRead` | Returns `Order` body without requiring `Location` |
| REUSE-19 | `204` uses `NoContent` | Sends no representation body |
| REUSE-20 | `304` conditional request | No JSON body added via shared template |
| REUSE-21 | `401` uses `Unauthorized` | Problem Details body and `WWW-Authenticate` per policy |
| REUSE-22 | `403` uses `Forbidden` | Not misdocumented as mere missing token |
| REUSE-23 | `429` uses `RateLimited` | `Retry-After` formatted per contract if emitted |
| REUSE-24 | Problem Details error uses `code` extension | Clients branch on stable `code`, not `title` |
| REUSE-25 | Operation `security` requires OAuth read scope | Missing scope rejected at runtime |
| REUSE-26 | `bearerAuth` declared with no `security` requirement | Lint flags endpoints falsely assumed protected |
| REUSE-27 | `security: [{bearerAuth: []}]` | Endpoint requires bearer, not public |
| REUSE-28 | `security: []` on operation | Overrides root; verified against public allowlist |
| REUSE-29 | `security: [{}]` | Anonymous option recognized properly, not bearer-only |
| REUSE-30 | Security array has two requirement objects | OR logic interpreted correctly |
| REUSE-31 | One requirement object has two scheme keys | AND logic interpreted correctly |
| REUSE-32 | `ordersOAuth: [orders:read, inventory:read]` | Both scopes required under that requirement |
| REUSE-33 | Two requirements for `orders:read` or `orders:admin` | OR options declared and backed by auth server |
| REUSE-34 | Root security bearer, operation security OAuth | Operation **overrides**, does not merge both |
| REUSE-35 | Client sends bearer token with wrong audience | Runtime rejects despite valid signature |
| REUSE-36 | Tenant A's API key queries Tenant B's order | Blocked by object-level authorization |
| REUSE-37 | API key passed in query when scheme specifies header | Query value rejected as credential |
| REUSE-38 | `bearerFormat: JWT` in docs | Does not replace signature, issuer, audience, expiry checks |
| REUSE-39 | OIDC ID token sent instead of access token | Only contract-approved token type accepted |
| REUSE-40 | `type: mutualTLS` without gateway cert verification | Security tests flag missing enforcement |
| REUSE-41 | `application/problem+json` becomes gateway HTML | Contract tests through gateway catch drift |
| REUSE-42 | Example `amount` is numeric while `Money` requires string | Example validation fails |
| REUSE-43 | RequestBody `required: true` vs missing JSON property | Tests distinguish both required layers |
| REUSE-44 | Shared `PageLimit` parameter across two routes | Identical min/max/default constraints verified |
| REUSE-45 | Response `$ref` with sibling `content` override | Lint/review flags non-semantic pattern |
| REUSE-46 | Sensitive data appears in examples or URIs | Secret scan/review blocks publish |
| REUSE-47 | Shared component bumps while API stays pinned | Pipeline pins artifact, avoids silent contract drift |
| REUSE-48 | OAS 3.0 tool parses 3.1 `type: [string,"null"]` | Compatibility test flags unsupported tool behavior |
| REUSE-49 | Backend `201` omits documented `Location` | Provider contract test fails |
| REUSE-50 | Lint passes "valid OpenAPI" yet route skips tenant check | Security test fails; lint alone is insufficient |
| REUSE-51 | Security changes from bearer to API key | Diff/approval captures consumer-impacting change |
| REUSE-52 | Shared error response with operation-specific codes | Live codes match per-operation docs |
| REUSE-53 | Operation-level security accidentally dropped in refactor | Tests confirm effective security policy unchanged |
| REUSE-54 | Caching across JSON/protobuf variants or permissions | Never serves wrong representation or tenant data |
| REUSE-55 | Schema source and published bundle versions differ | CI checks checksum/version, blocks mismatched publish |

### 19.1. Given–When–Then Acceptance Criteria

```text
AC-REUSE-01: Shared schemas resolve consistently
Given Money is declared at components.schemas.Money
And   Order.total and OrderCreated body reference Order/Money
When  tooling resolves all $ref pointers in OpenAPI
Then  every reference points to an existing target
And   Order.total.amount has type string per shared Money schema
And   response examples format amount as a string

AC-REUSE-02: Response Objects enforce exact semantics
Given GET order uses OrderRead and POST create uses OrderCreated
When  the server executes both operations successfully
Then  GET returns 200 with Order body matching schema
And   POST returns 201 with Location and Order body per contract
And   resource-creation headers/semantics are not misapplied to GET

AC-REUSE-03: Security requirement OR and AND logic
Given two Security Requirement Objects in a security array
When  tools/consumers evaluate security
Then  separate objects represent OR alternatives
And   multiple schemes in one object represent AND requirements
And   runtime enforces the matching policy

AC-REUSE-04: Operation override does not accidentally expose routes
Given root security requires bearerAuth
And   POST /v1/orders requires ordersOAuth with orders:write
When  the operation applies its own security
Then  effective requirement is ordersOAuth: [orders:write]
And   bearerAuth from root is not automatically added
And   tests for missing token, missing scope, and wrong tenant obey policy

AC-REUSE-05: No accidental public access via copy-paste
Given an endpoint exposes sensitive order data
When  an author accidentally sets security: []
Then  lint/security review flags the route outside the public allowlist
And   release is blocked unless public access is authorized at runtime and by policy

AC-REUSE-06: Shared error contracts stay situation-accurate
Given the API shares Problem schema and Unauthorized response
When  a client omits valid credentials
Then  the server returns 401 with appropriate WWW-Authenticate
And   the body conforms to application/problem+json schema
And   no tokens, secrets, or internal details leak

AC-REUSE-07: Refactor preserves contract behavior
Given three operations previously defined schemas/responses/security inline
When  the team refactors to components and $ref
Then  the resolved contract keeps identical expected behavior
And   provider and consumer contract tests continue passing
And   any intentional security/error differences are reviewed separately

AC-REUSE-08: Shared component edits evaluate full consumer blast radius
Given Money is referenced directly or indirectly by 15 operations
When  an author changes Money.amount from string to number
Then  dependency analysis identifies all affected operations
And   schema diff flags breaking candidates
And   release requires migration/versioning or keeping the old contract

AC-REUSE-09: Public docs contain zero live credentials
Given OpenAPI includes securitySchemes and request examples
When  docs pass through CI and pre-publish review
Then  examples contain only placeholders or approved sandbox credentials
And   live tokens, private keys, and real PII are excluded
And   any leaked secret triggers revocation per policy

AC-REUSE-10: Released spec is one consistent artifact
Given OpenAPI sources import multiple shared schema files
When  CI bundles and publishes version 1.0.0
Then  all external references resolve against pinned dependency versions
And   docs and SDK generation consume the exact same artifact
And   post-publish source edits never silently alter the released version
```

### 19.2. What Should Contract Tests Observe?

Tests must **check far more than OpenAPI prose**. Capture:

- Actual HTTP methods, paths, statuses, response headers, media types, and bodies.
- Request and response schema validation, including `required/null/enum/number` boundaries.
- Enforced scopes and object/tenant permissions.
- Error paths through the gateway/load balancer: `401`, `403`, `404`, `429`.
- Codegen output and backward compatibility with legacy SDKs/consumers.
- Repeated/concurrent calls and idempotency behavior on side-effecting operations.
- Clean `$ref` resolution and standalone bundle publishing.

A test asserting only `HTTP 200` proves neither complete fields, data privacy, nor proper security enforcement.

## 20. Practical Troubleshooting Scenarios

### Scenario A — "We added `bearerAuth` to `components`, so every route is protected"

The team defined:

```yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

without setting `security` at root or operation level, assuming generators enforce tokens automatically.

**Resolution:** A scheme only defines the mechanism. Add `security: [{bearerAuth: []}]` where required, then verify runtime authentication and authorization. Never infer active protection merely from a component's presence.

### Scenario B — "Two bullet points mean callers need both tokens"

An endpoint defines:

```yaml
security:
  - bearerAuth: []
  - partnerApiKey: []
```

The author assumed callers must supply both bearer token and API key.

**Resolution:** Two array entries express **OR**. If both are truly required simultaneously, place both keys in one requirement object—and confirm that policy is intentional and enforced at runtime.

### Scenario C — "Empty brackets in `bearerAuth: []` mean public"

A reviewer saw `bearerAuth: []` and proposed removing auth middleware because "the scope list is empty."

**Resolution:** That empty array lists OAuth scopes, not absent credentials. A public override is `security: []`; never confuse the two, especially if gateways generate policies from the spec.

### Scenario D — "Adding `security` on an operation appends to root security"

Root requires bearer auth; one operation adds `ordersOAuth: [orders:write]`, and the author expected the server to require **both**.

**Resolution:** Operation-level `security` **overrides** root. To enforce AND, declare both schemes inside one requirement object. If OAuth write alone is intended, keep the override and align docs and runtime.

### Scenario E — "Merge every `200` response into one component"

`GET /orders` returns a list, `GET /orders/{id}` returns an object, and `GET /health` returns health status. The team wants one `Generic200` with `type: object`.

**Resolution:** Schemas and semantics differ completely. Keep `OrderList`, `OrderRead`, and `HealthRead` distinct; reuse `Problem`, `PageInfo`, or `Money` only where concepts truly align. Overly broad schemas destroy validation and codegen value.

### Scenario F — "Shared 401 response says JSON, yet the gateway returns HTML"

OpenAPI declares `application/problem+json`, while the gateway returns an HTML page when tokens are missing.

**Resolution:** Documentation and runtime have drifted. Test through the live gateway; standardize gateway error formatting or deliberately update the contract. Using `$ref` alone did not fix runtime behavior.

### Scenario G — "Changing `Money.amount` in one place changes every endpoint"

A team switched `Money.amount` from `string` to `number` for easier math, unaware twenty operations referenced it.

**Resolution:** This is a wide-blast-radius breaking change. Map dependencies, check consumer precision handling, keep legacy `Money`, and introduce `MoneyV2`/API versioning rather than forcing all consumers to rewrite parsers for one team's convenience.

### Scenario H — "Using `allOf` like class inheritance with overrides"

A sub-schema sets `additionalProperties: false`, yet properties added in a sibling `allOf` branch fail validation.

**Resolution:** `allOf` intersects constraints rather than merging like OOP inheritance. Respect JSON Schema semantics, redesign composition, or use `unevaluatedProperties` if supported and tested by your tools—do not blindly drop unknown-field restrictions as a workaround.

### Scenario I — "`401` and `403` blur together"

Unauthenticated clients receive `403`, authenticated clients lacking scope receive `401`, and docs point both to one vague `AuthError` component.

**Resolution:** Clearly separate missing/invalid credentials from denied permissions. Reuse the base `Problem` body shape if appropriate, while ensuring statuses, headers, and error codes reflect reality and visibility policy. Clients must know not to retry `403` endlessly or swap credentials to bypass access checks.

### Scenario J — "Valid API key from another tenant still reads orders"

OpenAPI properly configures `partnerApiKey`, yet the backend only checks key validity without verifying which tenant owns `orderId`.

**Resolution:** That is an object-level authorization vulnerability. Security schemes cannot substitute for resource ownership checks. Enforce caller identity, tenant binding, and resource permissions on every operation, backed by cross-tenant tests.

### Scenario K — "Sharing one schema between create requests and responses"

`Order` has `id,status,createdAt,total`. Reusing it for `POST` allows callers to pass `status=confirmed`.

**Resolution:** Separate `CreateOrderRequest` and `OrderResponse`. Share only truly common sub-schemas, especially when read/write fields and permissions differ.

### Scenario L — "External `$ref` works locally, fails on the docs portal"

The spec references `./schemas/order.yaml`, yet publishing uploaded only the main OpenAPI file.

**Resolution:** Resolve/bundle references prior to publishing, pin dependency versions, and verify standalone artifacts and doc links instead of relying on local author directory layouts.

### Scenario M — "Adding XML `content` alongside a response `$ref`"

An operation puts `$ref` to `OrderRead` and adds a sibling `content` block expecting XML support.

**Resolution:** You cannot override a Reference Object that way. Define a dedicated Response Object supporting XML or create a separate component; configure linters/validators to catch this invalid pattern pre-publish.

### Scenario N — "Examples copied real money amounts and live tokens"

Someone pasted a production request into public OpenAPI docs for convenience.

**Resolution:** Replace with synthetic data and placeholders; never commit tokens or PII. If a live secret was published, revoke and rotate it per incident policy—deleting it from the latest commit alone is insufficient.

### Scenario O — "Tightening a shared component silently breaks producers"

`Problem` previously kept `code` optional, then someone made it required across all endpoints while early-stage gateway errors still omit `code`.

**Resolution:** Audit every producer and consumer of the shared schema, inspect live outputs, add adapters or versioning, and never tighten doc schemas in ways that make valid runtime responses non-conforming.

## 21. Component Design and Contract Reuse Checklist

1. **Shared semantics:** do the definitions truly share meaning and ownership?
2. **Right object type:** Schema Object, Response Object, Parameter, Request Body, or Security Scheme?
3. **Stable names:** do component names reflect domain concepts rather than HTTP status or codegen quirks?
4. **Accurate `$ref`s:** do URIs/JSON Pointers resolve cleanly to targets of the expected type?
5. **External references:** are dependency paths, host allowlists, and versions pinned?
6. **Schema shape:** are `required`, nullability, defaults, enums, numeric precision, and formats clear?
7. **Request/response separation:** are server-owned fields blocked from mass assignment in inputs?
8. **Composition:** are `allOf`/`oneOf`/`anyOf` chosen per JSON Schema semantics and tested?
9. **Closed schemas:** do `additionalProperties`/`unevaluatedProperties` behave as intended?
10. **Response bodies:** do `200`/`201`/`202`/`204`/`304` follow proper body semantics?
11. **Headers:** are `Location`, `WWW-Authenticate`, `Retry-After`, and `ETag` declared in the right places?
12. **Problem Details:** do shared errors provide stable `type`/`code` values without hiding business distinctions?
13. **Security schemes:** are bearer/API key/OAuth2/OIDC/mTLS typed properly with safe credential placement?
14. **Security requirements:** are OR across objects, AND within objects, and scopes modeled accurately?
15. **Overrides:** are operation-level `security` overrides reviewed thoroughly?
16. **Public endpoints:** are `security: []`/`[{}]` limited strictly to approved unauthenticated routes?
17. **Authn/authz:** does runtime verify tokens, scopes, object ownership, and tenant boundaries on every call?
18. **Credential hygiene:** are examples, logs, docs, and bundles free of real secrets and PII?
19. **Compatibility:** do shared component changes include dependency maps and request/response diffs?
20. **Tooling:** are OpenAPI versions, JSON Schema dialects, generators, linters, and bundlers compatible?
21. **Examples:** are examples syntax-valid, schema-valid, status-accurate, and synthetic?
22. **Runtime contract:** do live servers and gateways emit the documented media types, headers, bodies, and error codes?
23. **Consumer tests:** are old/new SDKs, strict parsers, unknown-field handling, and error branches tested?
24. **Release artifact:** do docs, codegen, mocks, and tests pin the exact same published OpenAPI version?
25. **Drift prevention:** are owners, CI gates, security reviews, and deprecation paths established for shared components?

## Key Takeaways

**Reuse in OpenAPI means reusing *contract meaning*, not merely deduplicating YAML.** `components.schemas` keeps shared data shapes and constraints consistent; `components.responses` reuses HTTP responses that genuinely share status-specific semantics, headers, and media types; `components.securitySchemes` defines credential mechanisms while `security` dictates where they apply along with OR/AND/scope logic.

Point `$ref` only at matching object types, separate request and response schemas when fields or permissions differ, and never force unrelated operations into one generic schema. Whenever a shared component changes, map its **full ripple impact**, verify OpenAPI/JSON Schema version compatibility, validate examples, run provider and consumer contract tests, and verify runtime authorization through the gateway. A strong specification tells integrators **what to send, what responses to expect, which credentials/permissions are required, and how errors behave**—while enabling controlled API evolution **without silently altering data meaning or opening security holes**.
