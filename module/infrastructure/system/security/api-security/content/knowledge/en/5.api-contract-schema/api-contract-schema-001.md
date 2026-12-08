# OpenAPI or schema as the contract source

## 1. A contract is a technical commitment between parties

An API contract describes how one party is allowed to communicate with the other: which endpoints exist, which HTTP methods are used, what data is sent, what results are returned, how errors are represented, and which technical conditions must be satisfied. The contract serves as a shared baseline for the API development team, integration teams, testers, operations, and service consumers.

Within the scope of **SECURITY_API_SECURITY**, a contract is also part of security design. By clearly describing requests, responses, data types, limits, authentication mechanisms, and error behavior, the development team can detect issues early, such as:

- An endpoint accepting additional privileged properties that the client should not control.
- A response returning internal fields or sensitive data beyond what is needed.
- Pagination parameters, payload sizes, or filters lacking limits.
- A sensitive operation missing an authentication requirement or a description of required permissions.
- A schema accepting data that is invalid in type, range, or structure.
- Implementation teams having different understandings of statuses, errors, or compatibility rules.

**OpenAPI** is a widely used specification format for describing HTTP APIs. An OpenAPI document can contain paths, operations, parameters, request bodies, responses, security schemes, and data schemas. For JSON-based APIs, schemas are typically represented using the Schema Object in OpenAPI and are closely related to JSON Schema.

The phrase "OpenAPI or schema as the contract source" emphasizes one principle: a contract needs a clearly managed single source of truth. If each team maintains its own separate description, documentation, source code, SDKs, and runtime behavior easily drift apart. However, a schema only describes structure and part of the data constraints; it does not by itself fully describe all business rules or enforce authorization.

After this lesson, learners will be able to:

1. Explain the role of OpenAPI and schemas in defining an API contract.
2. Identify which document is the source of truth and how other artifacts are generated or verified from that source.
3. Describe endpoints, requests, responses, errors, and authentication mechanisms consistently.
4. Design schemas that restrict unexpected data and avoid exposing sensitive properties.
5. Distinguish structural validation from authorization and business validation.
6. Control contract changes, run compatibility testing, and integrate contracts into the development workflow.

## 2. Choosing the source of truth and defining contract boundaries

### 2.1. A single source of truth with an owner

A project may store its contract in the form of:

- An OpenAPI YAML or JSON document.
- Standalone schemas, such as JSON Schema, referenced from API documentation.
- Another protocol specification suited to the system, provided its management and verification processes are clearly defined.

For REST APIs over HTTP, OpenAPI is usually suitable because it describes both the HTTP protocol and data structures. If an organization chooses standalone schemas, an API-level document is needed to link them with methods, paths, status codes, content types, and security requirements.

The source of truth should have:

- **Owner:** the team or individual responsible for the contract.
- **Version:** the specification version and the API version being described.
- **Location:** a location with version control, edit permissions, and change history.
- **Review:** a process for reviewing changes that affect consumers, security, and operations.
- **Validation:** tools to check syntax, design rules, and compatibility.
- **Release mapping:** a way to determine which contract corresponds to the deployed API release.

API documentation, controller source code, DTOs, README examples, and gateway schemas should not become independent sources of truth without a synchronization mechanism. If multiple technical artifacts must exist, it must be made clear which one is the source of truth and which ones are generated or verified from it.

### 2.2. What does a contract describe?

A good API contract typically describes:

| Category | Contents |
|---|---|
| API Identification | Name, version, description, servers, or environments |
| Operation | Path, HTTP method, operationId, tags, and description |
| Input | Path/query/header/cookie parameters, request body, and content types |
| Output | Status codes, response headers, body, and content types |
| Schema | Data types, properties, required fields, limits, enums, and nested structures |
| Security | Authentication mechanisms and security requirements at the API or operation level |
| Errors | Error codes, error structure, and conditions under which errors can occur |
| Examples | Sample requests/responses, success and failure scenarios |
| Operations | Pagination, size limits, timeouts, or retry mechanisms where appropriate |
| Evolution | Versioning, compatibility rules, and deprecation policies |

Not every rule can be expressed directly in OpenAPI. For example, "only the order owner or an assigned staff member may view the order" needs to be described in the business description, an extension, or related documentation; more importantly, that rule must be enforced on the server and backed by tests. A description in YAML does not automatically create access control.

### 2.3. Distinguishing three layers

Three layers must be separated to avoid placing unrealistic expectations on schemas:

1. **Protocol contract:** HTTP methods, paths, parameters, headers, status codes, content types, requests, and responses.
2. **Data contract:** data structures, types, limits, field relationships, and value representations.
3. **Business/security contract:** who can do what on which objects, which states are valid, approval conditions, business limits, and side effects.

OpenAPI can describe most of the protocol contract, many parts of the data contract, and some security information at a declarative level. The business/security contract usually requires supplementary documentation and always requires server-side enforcement.

## 3. Basic structure of an OpenAPI document

An OpenAPI document typically contains the following main components:

| Component | Role |
|---|---|
| `openapi` | OpenAPI specification version used to interpret the document |
| `info` | Title, description, and version of the API document |
| `servers` | Server addresses being described |
| `paths` | HTTP paths and operations |
| `components` | Reusable schemas, parameters, responses, request bodies, and security schemes |
| `security` | Default authentication requirements at the document level |
| `tags` | Operation groups used to organize documentation |
| `externalDocs` | Links to supplementary documentation |
| `webhooks` | Description of webhooks sent by the API, if using a supported version |

An abbreviated structure:

```yaml
openapi: 3.1.0
info:
  title: Order API
  version: 1.0.0
  description: Order management API
servers:
  - url: https://api.example.com
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Get order information
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        "200":
          description: Order found
        "404":
          description: Order not found
components:
  schemas: {}
```

This is only a structural example. In a real document, responses need to describe schemas and content types; sensitive operations need to declare security requirements; and parameters need to accurately describe serialization and limits.

### 3.1. Paths and operations

Each path and HTTP method pair forms an operation. For example:

- `GET /v1/orders/{orderId}`: read a single order.
- `POST /v1/orders`: create an order.
- `PATCH /v1/orders/{orderId}`: partially update order information.
- `POST /v1/orders/{orderId}/refund`: request a refund.

Avoid using a single generic endpoint with an arbitrary payload to perform multiple sensitive actions if doing so blurs permissions, states, and auditing. Different operations usually have different conditions and consequences, so they should have distinct operations.

Each operation should have a stable and unique `operationId` within the document. This name supports SDK generation, test linking, and log lookup. Avoid renaming it arbitrarily because consumers may depend on the operation name generated in client code.

### 3.2. Parameters and request body

OpenAPI distinguishes parameters by location:

- `path`: part of the URL path, usually identifying an object.
- `query`: filtering, sorting, pagination, or query options.
- `header`: control information or request metadata.
- `cookie`: values passed via cookies when used by the API.

A parameter needs to describe `name`, `in`, `required`, `description`, `schema`, and serialization style when needed. Path parameters must always have `required: true`.

The request body describes the content sent in the body, usually per media type such as `application/json` or `multipart/form-data`. Do not describe the body with only a generic sentence; the schema must specify which fields are required, which are optional, and which values are accepted.

### 3.3. Responses and status codes

Each operation should describe meaningful status codes:

- `2xx`: processing succeeded.
- `3xx`: redirect if the API actually uses redirects.
- `4xx`: invalid request, unauthenticated, insufficient permissions, object not found, conflict, or limit exceeded.
- `5xx`: server or dependency error.

Do not use `200` for every outcome and embed business error codes in the body without a clear convention. Status codes help clients, gateways, monitoring, and operators distinguish outcome types. Also avoid leaking internal details through error responses.

For each response, describe:

- Status code.
- Meaning and conditions under which it occurs.
- Important headers such as `Location`, `ETag`, `Retry-After`, or a correlation ID when present.
- Media type.
- Body schema if present.
- Which fields are returned and whether any are sensitive.

## 4. Designing data schemas with clear constraints

A schema is a structured description of data. A good schema helps parties agree on data types, required fields, valid values, and object shapes.

### 4.1. Common keywords

| Keyword | Meaning |
|---|---|
| `type` | Data types such as `object`, `array`, `string`, `integer`, `number`, `boolean` |
| `properties` | Fields of an object |
| `required` | List of required properties |
| `additionalProperties` | Whether properties outside the declared list are allowed |
| `enum` | Set of allowed values |
| `const` | A single allowed value in supported JSON Schema dialects |
| `format` | Format hint or constraint such as `date-time`, `email`, `uuid` |
| `minimum`, `maximum` | Numeric bounds |
| `minLength`, `maxLength` | String length bounds |
| `pattern` | Regular expression describing a string |
| `minItems`, `maxItems` | Array item count bounds |
| `items` | Schema for each element in an array |
| `minProperties`, `maxProperties` | Object property count bounds |
| `oneOf`, `anyOf`, `allOf`, `not` | Combining or excluding schemas |

Keywords only take effect according to the dialect and specification version used by the document. Configure validators for the exact version; do not assume all tools interpret every keyword identically.

### 4.2. Required does not mean non-null

A property can be:

- Required to be present.
- Allowed to be absent.
- Allowed to be present with a `null` value.
- Only returned by the server.
- Only sent by the client to the server.

These are distinct concepts. For example, in OpenAPI 3.1:

```yaml
CustomerInput:
  type: object
  additionalProperties: false
  required:
    - email
  properties:
    email:
      type: string
      format: email
    displayName:
      type: ["string", "null"]
      maxLength: 120
```

In this example, `email` must be present and does not accept `null` because its type is only string. `displayName` may be omitted; if present, it may be a string or null. `required` controls the presence of a property, while the `type` list determines whether a null value is accepted.

In OpenAPI 3.0, nullable is declared differently, typically using `nullable: true` alongside a single type. Do not copy nullable syntax between 3.0 and 3.1 without checking the version and tooling.

### 4.3. Input limits

Schemas should declare limits aligned with business requirements:

```yaml
pageSize:
  type: integer
  minimum: 1
  maximum: 100

description:
  type: string
  minLength: 1
  maxLength: 2000

items:
  type: array
  minItems: 1
  maxItems: 50
  items:
    type: string
    format: uuid
```

Limits in the schema assist clients and validators, but the server must still enforce them. If the server accepts an unbounded `pageSize` even though OpenAPI specifies a maximum of 100, the contract and implementation have drifted apart.

Consider limits for:

- Request body size and individual text fields.
- Number of elements in lists.
- Nesting depth of objects.
- Number of filters, sort keys, and query values.
- File size and number of uploaded files.
- Number of exported or batch results.
- Numeric values, precision, and rounding rules.

Do not set overly permissive limits just for "ease of use". Limits must reflect processing capacity and business requirements, and then be tested at both the server and gateway.

### 4.4. additionalProperties and unexpected data

For objects received from clients, `additionalProperties: false` can help reject undeclared fields. This is useful for catching typos, preventing clients from sending privileged properties, and reducing mass assignment risk.

Example:

```yaml
ProfileUpdate:
  type: object
  additionalProperties: false
  properties:
    displayName:
      type: string
      maxLength: 80
    phone:
      type: string
      maxLength: 30
```

A payload containing `role`, `tenantId`, or `isAdmin` will not match the schema above. However, this is only effective if the validator is actually invoked and the behavior for unknown fields is defined. If the application ignores unknown properties instead of rejecting them, that behavior must be documented and tested consistently.

Not every object should be completely closed. Some APIs need extensible metadata or key-value maps. In those cases, restrict the value type and bounds:

```yaml
labels:
  type: object
  maxProperties: 20
  additionalProperties:
    type: string
    maxLength: 100
```

Do not use `additionalProperties: true` for sensitive payloads purely for convenience. If extensibility is needed, clearly define the namespace, data types, and ownership of each property.

### 4.5. readOnly and writeOnly

`readOnly` and `writeOnly` express the direction of property usage:

- `readOnly: true`: the property is only meaningful in responses.
- `writeOnly: true`: the property is only meaningful in requests, such as a password during account creation.

Example:

```yaml
Account:
  type: object
  properties:
    id:
      type: string
      format: uuid
      readOnly: true
    email:
      type: string
      format: email
    password:
      type: string
      writeOnly: true
```

These are contract metadata and do not automatically protect data at runtime. The server must avoid returning passwords, hashes, secrets, or internal fields in responses. If the same object is used for both requests and responses, check how validators, generators, and frameworks interpret these properties. For APIs with significant differences between input and output, define separate schemas such as `AccountCreateRequest`, `AccountUpdateRequest`, and `AccountResponse`.

### 4.6. Composition: allOf, oneOf, and anyOf

Composition keywords support reuse and representing variants:

- `allOf`: data must satisfy all combined schemas.
- `oneOf`: data must satisfy exactly one schema.
- `anyOf`: data must satisfy at least one schema.

For example, a payment method can be either a card or a bank transfer:

```yaml
PaymentMethod:
  oneOf:
    - $ref: "#/components/schemas/CardPayment"
    - $ref: "#/components/schemas/BankTransfer"
  discriminator:
    propertyName: methodType
    mapping:
      card: "#/components/schemas/CardPayment"
      bank_transfer: "#/components/schemas/BankTransfer"
```

Each variant's schema should have `methodType` with its corresponding fixed value and appropriate property restrictions. If `oneOf` has overlapping branches, data may match multiple schemas and be rejected. A discriminator helps some tools select the variant, but it does not replace payload validation.

Test composition using the exact validator used in CI and runtime. Different generators handle `allOf`, `oneOf`, discriminators, or nested schemas differently; do not assume generated code always matches the intended meaning of the document.

## 5. Distinguishing OpenAPI and JSON Schema versions

OpenAPI and JSON Schema are related, but not every version uses the same dialect.

- **OpenAPI 3.0.x:** the Schema Object is based on a subset and custom extensions relative to JSON Schema. Some modern JSON Schema keywords are not supported as in 3.1; nullable syntax typically uses `nullable: true`.
- **OpenAPI 3.1.x:** the Schema Object is aligned with JSON Schema 2020-12 and declares a dialect. Union type syntax, such as `type: ["string", "null"]`, can be used per JSON Schema.
- **Standalone JSON Schema:** the document should declare or identify the appropriate dialect, for example via `$schema`. Do not drop a standalone schema into OpenAPI and assume every tool will interpret it identically.

Examples of the two nullable styles:

```yaml
# OpenAPI 3.0.x
displayName:
  type: string
  nullable: true
```

```yaml
# OpenAPI 3.1.x
displayName:
  type:
    - string
    - "null"
```

Do not mix syntaxes just because they look similar. Before upgrading the OpenAPI version, verify that the parsers, linters, code generators, validators, gateways, and API documentation tools in use support the new version.

### 5.1. Format is not always an enforced check

`format: email`, `format: uuid`, or `format: date-time` describes formatting semantics. Depending on the validator and its configuration, `format` may be treated only as an annotation or checked as an assertion. Therefore:

- Do not assume writing `format: email` means the server has verified the email.
- Check the validator configuration to see whether format is enforced.
- Perform additional business checks, such as whether the email is verified or belongs to an allowed domain.
- Avoid using `format` as a substitute for length limits, ownership checks, or state validation.

A schema can verify that a string looks like a UUID; it cannot verify that the UUID belongs to the caller of the API.

## 6. Describing security in OpenAPI

OpenAPI can declare how clients authenticate with an API through `components.securitySchemes` and `security`.

Common types include:

- HTTP authentication, such as `bearer`.
- API keys passed via header, query, or cookie.
- OAuth 2.0 with appropriate flows.
- OpenID Connect discovery.

Example bearer token declaration:

```yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT

security:
  - bearerAuth: []
```

This declaration states that the client needs to send a bearer token. `bearerFormat: JWT` is a format hint; it does not fully define how to verify the signature, issuer, audience, expiration, algorithm, or revocation status. Token verification steps must be implemented in the authentication system.

`security` can be placed at the document level to apply by default across operations. An operation can override that requirement. For example, `security: []` on an operation means that operation does not require the security scheme inherited from the document level. Carefully review exceptions such as health checks or public endpoints to avoid accidentally dropping authentication.

With OAuth 2.0, OpenAPI can describe flows and scopes. Scopes indicate the permission range granted in the token, but they do not replace object-level authorization or business rule checks. A token with scope `orders:read` does not mean the subject can view every order.

### 6.1. A security scheme is not a complete authorization policy

Distinguish between:

- **Authentication:** verifying the identity or credentials of the caller.
- **Function-level authorization:** is the caller allowed to invoke this function?
- **Object-level authorization:** does the caller have permission on the specific object?
- **Property-level authorization:** which fields is the caller allowed to read or modify?
- **Workflow authorization:** is the action valid in the current state and in the proper sequence?

OpenAPI can describe security schemes and some scopes. However, checking owner, tenant, state, limits, relationships between objects, and separation of duties generally requires server-side business logic.

Operation descriptions or vendor extensions can be used to document required permissions:

```yaml
paths:
  /v1/orders/{orderId}/refund:
    post:
      summary: Request an order refund
      description: |
        The caller must have refund permission within the assigned scope.
        The server checks permission on orderId, payment status,
        eligible remaining amount, and approval requirements.
      x-required-permissions:
        - orders:refund
```

`x-required-permissions` is an organization-defined extension. Generic OpenAPI tools may not understand it, and it does not enforce permissions by itself. Conventions, validators, or internal documentation are needed for this extension, along with tests verifying the corresponding logic in the application.

## 7. Secure contracts by endpoint, object, and property

A contract that only states "the endpoint requires a bearer token" is insufficient for a business API. Every operation must be reviewed in terms of input data, output data, actors, and objects.

### 7.1. Request schemas must reflect data ownership

Do not allow clients to control fields that the server must determine itself, such as:

- `ownerId`, `tenantId`, `createdBy`.
- `role`, `isAdmin`, `approvedBy`.
- `balance`, `creditLimit`, `internalStatus`.
- `paymentStatus`, `refundStatus`, `riskScore`.

These fields are typically controlled by the server or an approval workflow. If the client needs to specify a reference, the server must verify that the caller is authorized to use that reference.

Instead of accepting a full database object, design request DTOs tailored to the specific action. For example, `OrderCreateRequest` only contains products, shipping address, and necessary information; the server determines the owner, tenant, applied price, and initial status.

### 7.2. Response schemas must restrict returned data

Do not directly return database entities or records if they contain internal fields. Define clear response DTOs:

- Include only fields the consumer needs.
- Exclude secrets, password hashes, tokens, or internal notes.
- Separate customer responses from staff responses if permissions and data needs differ.
- Clearly define which data may be null, hidden, or absent in a given state.
- Do not let a shared schema inadvertently expand responses when new columns are added to an entity.

Closed response schemas help detect unintended changes. However, response filtering and authorization must still be performed on the server; documentation does not prevent a framework from serializing extra fields if the code returns the wrong object.

### 7.3. Schemas cannot replace object relationship checks

For example, `orderId` having a valid UUID format does not prove the caller owns the order. Similarly, `customerId` having the right type does not prove the caller is allowed to create an order for that customer.

The server needs to check:

1. Caller identity and tenant context.
2. Whether the object exists and falls within the allowed scope.
3. Whether the caller has permission to perform the specific action on the object.
4. Whether relationships between objects are valid.
5. Whether the current state permits the action.

This is how BOLA/IDOR and business authorization flaws are reduced.

## 8. Contract example for an orders API

The example below uses OpenAPI 3.1.0 to describe two operations: reading an order and requesting a refund. Request and response schemas are separated, unexpected fields are restricted, and the security scheme is declared at the document level.

```yaml
openapi: 3.1.0
info:
  title: Order API
  version: 1.0.0
  description: API for reading orders and requesting refunds.
servers:
  - url: https://api.example.com
security:
  - bearerAuth: []
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Get order information
      parameters:
        - name: orderId
          in: path
          required: true
          description: ID of the order to read.
          schema:
            type: string
            format: uuid
      responses:
        "200":
          description: Order returned.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderResponse"
        "401":
          $ref: "#/components/responses/Unauthorized"
        "403":
          $ref: "#/components/responses/Forbidden"
        "404":
          $ref: "#/components/responses/NotFound"
        "429":
          $ref: "#/components/responses/TooManyRequests"

  /v1/orders/{orderId}/refund:
    post:
      operationId: requestOrderRefund
      summary: Request a refund
      description: |
        The server checks the caller's permission on the order, payment
        status, eligible remaining amount, and approval requirements.
        A format-valid orderId does not mean the caller has permission
        to refund that order.
      x-required-permissions:
        - orders:refund
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            format: uuid
        - name: Idempotency-Key
          in: header
          required: true
          description: Unique key for a logical refund request.
          schema:
            type: string
            minLength: 16
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/RefundRequest"
      responses:
        "202":
          description: Refund request accepted.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/RefundAccepted"
        "400":
          $ref: "#/components/responses/BadRequest"
        "401":
          $ref: "#/components/responses/Unauthorized"
        "403":
          $ref: "#/components/responses/Forbidden"
        "404":
          $ref: "#/components/responses/NotFound"
        "409":
          description: Order state does not allow refunding or idempotency key conflict.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ApiError"
        "422":
          description: Structurally valid data that fails business rules.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ApiError"
        "429":
          $ref: "#/components/responses/TooManyRequests"

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT

  schemas:
    OrderResponse:
      type: object
      additionalProperties: false
      required:
        - id
        - status
        - total
        - currency
      properties:
        id:
          type: string
          format: uuid
          readOnly: true
        status:
          type: string
          enum: [pending, paid, fulfilled, cancelled, refunded]
          readOnly: true
        total:
          type: number
          minimum: 0
          readOnly: true
        currency:
          type: string
          pattern: "^[A-Z]{3}$"
          readOnly: true

    RefundRequest:
      type: object
      additionalProperties: false
      required:
        - amount
        - reason
      properties:
        amount:
          type: number
          exclusiveMinimum: 0
          description: Requested refund amount; server verifies the eligible remaining balance.
        reason:
          type: string
          enum: [duplicate, customer_request, damaged, other]
        note:
          type: string
          maxLength: 500

    RefundAccepted:
      type: object
      additionalProperties: false
      required:
        - refundRequestId
        - status
      properties:
        refundRequestId:
          type: string
          format: uuid
          readOnly: true
        status:
          type: string
          enum: [accepted, pending_approval]
          readOnly: true

    ApiError:
      type: object
      additionalProperties: false
      required:
        - code
        - message
      properties:
        code:
          type: string
        message:
          type: string
        traceId:
          type: string
          readOnly: true

  responses:
    BadRequest:
      description: Invalid request.
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/ApiError"
    Unauthorized:
      description: Missing or invalid authentication credentials.
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/ApiError"
    Forbidden:
      description: Caller is not permitted to perform the action.
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/ApiError"
    NotFound:
      description: Resource not found or not visible within the caller's scope.
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/ApiError"
    TooManyRequests:
      description: Request limit exceeded.
      headers:
        Retry-After:
          schema:
            type: integer
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/ApiError"
```

The example illustrates several design points:

- `RefundRequest` only accepts `amount`, `reason`, and `note`; it does not accept `approvedBy`, `status`, `tenantId`, or `ownerId`.
- `additionalProperties: false` makes clear that fields outside the contract are not accepted under this schema.
- `OrderResponse` returns only selected fields; it does not use an internal entity as the response.
- `Idempotency-Key` is described as a required header for the refund operation.
- The security scheme describes a bearer token, while refund permissions per object and state must be checked by the server.
- `202` indicates the request has been accepted for processing; it does not assert that the external refund transaction has completed.
- `404` can be used to avoid disclosing the existence of objects outside the caller's scope if the security policy chooses that response behavior. This behavior must be consistent and tested.

This is a design example for learning purposes. An actual production contract needs to be adjusted for the system's business logic, currency rules, idempotency handling, error conventions, and resource disclosure policy.

## 9. From contract to implementation

There are two common approaches:

### 9.1. Contract-first

The team defines or updates the contract before implementing. Parties review paths, schemas, permissions, errors, and compatibility; once agreed, the server and client teams implement against the contract.

Reference workflow:

1. Gather business requirements and identify consumers.
2. Identify operations, actors, objects, and states.
3. Write the OpenAPI document or schemas.
4. Review API design, data, security, and operability.
5. Lint and validate the document.
6. Generate stubs, DTOs, SDKs, or documentation if appropriate.
7. Implement the server according to the contract.
8. Test the implementation against the contract.
9. Compare the new contract against the previously released version.
10. Release the documentation alongside the API version and store evidence.

The advantage of contract-first is that parties can spot disagreements before writing extensive code. Consumers can preview the API and create mock servers or test clients while the backend is under development.

### 9.2. Code-first

The team writes controllers, DTOs, or annotations first and then generates OpenAPI from code. This approach works when the framework has strong specification generation capabilities and the team follows clear contract review rules.

Risks arise when the generated document reflects code types but lacks business descriptions, permissions, limits, or actual responses. Annotations may also fail to express validation rules enforced in the service layer.

Even with code-first, the published OpenAPI document must still be reviewed and checked as a versioned artifact. Do not treat generator output as completely accurate without verification.

### 9.3. Do not maintain two independent sources

A common problem occurs when a team edits OpenAPI and manually edits DTOs or documentation without cross-checking. The results are:

- OpenAPI states `status` is read-only, but the server allows clients to modify it.
- The schema specifies `maxLength: 100`, but the server accepts 10,000 characters.
- Actual responses contain extra sensitive fields absent from the schema.
- A new operation is implemented without being documented.
- SDKs generated from an older contract send payloads that are no longer valid.

Clearly define the source of truth, the direction of artifact generation, and drift detection. If using code-first, the generated OpenAPI document must be inspected and published as the canonical contract. If using contract-first, the implementation needs contract tests or schema validation to detect divergence.

## 10. Contract validation and runtime validation

### 10.1. Document validation

Document validation checks whether the OpenAPI or schema document is valid against the specification and project rules. This can include:

- YAML/JSON syntax.
- OpenAPI version and schema dialect.
- Whether `$ref` references resolve properly.
- Whether `operationId` values are unique.
- Whether path parameters are declared properly.
- Whether responses have appropriate descriptions.
- Whether security schemes are referenced properly.
- Whether schemas contain incompatible keywords or ambiguous structures.
- Organizational rules for naming, descriptions, examples, and tags.

Linters can catch contracts missing error responses, lacking operation descriptions, or using overly broad schemas. This checks specification quality; it does not prove the server complies with the contract.

### 10.2. Runtime request validation

The server must verify actual requests:

- `Content-Type` and body size.
- Types, structure, and required fields.
- Enum values, numeric ranges, and string lengths.
- Item counts, `pageSize`, and resource limits.
- Unexpected fields according to policy.
- Formatting and consistency across fields.

Validation should occur before data enters sensitive processing layers. Invalid data should be rejected with a consistent response that does not expose stack traces or internal details.

Not all validation is suitable for the gateway. The gateway can check general conditions such as body size, content type, or rate limits; rules that depend on data and state usually need to run in the service that owns the business logic.

### 10.3. Business validation and authorization

A schema can verify that `amount` is a positive number. It cannot verify:

- That the amount does not exceed the paid amount still eligible for a refund.
- That the order belongs to a tenant the caller is permitted to handle.
- That the requester has the refund role.
- That the transaction creator is not self-approving if policy forbids it.
- That the order is in a state that permits refunding.
- That the transaction has not already been processed by a prior request.

These conditions must be checked in server-side business logic and authorization. Do not rely on client-side validation, OpenAPI descriptions, or a valid token to skip those checks.

### 10.4. Response validation

Checking responses helps detect when the server returns an invalid schema or leaks unexpected fields. In test environments, responses can be validated against OpenAPI to check:

- Status code matches the scenario.
- `Content-Type` is correct.
- Body conforms to the schema.
- No sensitive properties outside the contract are present.
- Response does not disclose resources outside the caller's scope.
- Important headers are returned properly.

Response validation can incur overhead if enabled for every request in production. Choose an appropriate strategy: run it fully in CI/testing, enable it selectively, or use sampling and monitoring in production.

## 11. Contract testing

Contract testing checks alignment between a contract and an implementation, or between a provider and a consumer.

### 11.1. Provider contract tests

Provider tests verify that the actual API matches the documentation:

- Every operation is implemented.
- Valid requests are accepted.
- Schema-invalid requests are rejected per convention.
- Responses have the right status, headers, media type, and body.
- Error responses have a stable structure.
- Security schemes are properly enforced.
- Limits are enforced on the server.

### 11.2. Consumer contract tests

Consumer tests verify that the client only relies on the part of the contract it needs and that the provider meets agreed expectations. With multiple consumers, clearly distinguish shared commitments from consumer-specific behavior.

Do not let consumers rely on internal fields or undocumented behavior. If a client depends on an out-of-contract response field, a server change can break it even while the contract remains valid.

### 11.3. Security negative tests

For secure APIs, testing only happy paths is insufficient. Failure cases must be tested:

| Category | Test cases |
|---|---|
| Authentication | Missing token, expired token, wrong issuer or audience |
| Function authorization | Role not permitted to call the operation |
| Object authorization | ID belonging to another user or tenant |
| Property authorization | Sending extra `role`, `ownerId`, `tenantId`, `status`, or internal fields |
| Workflow | Invalid state transitions, bypassing approval, duplicate operations |
| Validation | Missing fields, wrong types, out-of-enum values, out-of-bounds values |
| Resource abuse | Large `pageSize`, oversized batch, huge body, rapid repeated requests |
| Response leakage | Checking sensitive fields, metadata, errors, and logs |
| Compatibility | Old consumers with new contract and new consumers with current provider |

These tests must use distinct test identities, objects, and tenants to detect cross-tenant or cross-user authorization flaws. A test using only a single account and a single object will rarely catch BOLA.

## 12. Managing contract changes and compatibility

API contracts are often used by consumers across multiple backend deployments. Therefore, changes must be evaluated for compatibility.

### 12.1. Changes that typically risk breaking clients

The following changes often break existing clients:

- Removing a path or operation.
- Changing an HTTP method or parameter type.
- Renaming a field or changing a data type.
- Adding a required field to a request.
- Narrowing an enum or value limits that clients currently send.
- Changing the meaning of a status code or error structure.
- Removing a response field that clients use.
- Changing security requirements such that existing consumers lose permission.
- Changing pagination or serialization behavior.

Adding a response field is generally considered compatible for many clients, but it is not always safe. Generated clients may reject unknown fields; closed schemas may cause older response validators to fail. Therefore, check how consumers and tooling handle `additionalProperties`.

### 12.2. Classifying changes

| Change type | Example | Required actions |
|---|---|---|
| Add standalone operation | Add metadata read endpoint | Review permissions and verify documentation |
| Add optional request field | Add optional `note` | Check defaults, validation, and consumers |
| Add required request field | Require `reason` | Potentially breaking; requires versioning or migration path |
| Remove response field | Drop `legacyCode` | Check consumers and deprecation window |
| Change type or enum | String to number | Usually breaking; requires migration plan |
| Change security requirement | Add scope or require auth | Check tokens and permissions across all consumers |
| Tighten limits | Reduce max page size from 500 to 100 | Check client behavior, load, and error messages |

### 12.3. Versioning and deprecation

APIs can be versioned in the path, header, or another mechanism defined by the organization. What matters is that:

- Consumers know which contract they are using.
- The provider can support the necessary transition period.
- Documentation states deprecation and sunset dates clearly.
- Logs or metrics identify consumers still using older versions.
- Emergency security changes have a dedicated handling process.

Do not bump versions for every minor change, and do not preserve compatibility by keeping insecure behavior alive. When a breaking change is needed to fix a vulnerability, assess the impact and coordinate a controlled migration path.

## 13. Automating contracts in CI/CD

A contract is only valuable when verified continuously. A reference pipeline:

```mermaid
flowchart TD
    A["Edit OpenAPI / schema"] --> B["Parse and validate"]
    B --> C["Lint design rules"]
    C --> D["Security and business review"]
    D --> E["Compatibility diff"]
    E --> F["Generate mocks, DTOs, or SDKs if needed"]
    F --> G["Build and contract tests"]
    G --> H["Check implementation drift"]
    H --> I["Publish contract with release"]
```

Steps can include:

1. **Parse:** can the YAML/JSON document be parsed?
2. **Spec validation:** is the structure valid for the target OpenAPI version?
3. **Lint:** are there design convention violations, missing descriptions, or overly broad schemas?
4. **Security review:** do operations have appropriate security requirements? Are there sensitive endpoints or privileged fields?
5. **Compatibility diff:** is the change breaking for released consumers?
6. **Generation:** generate mock servers, SDKs, DTOs, or documentation when used by the workflow.
7. **Contract tests:** does the implementation match requests, responses, and errors?
8. **Negative security tests:** are wrong permissions, cross-tenant objects, unknown fields, and limits tested?
9. **Drift check:** does the published documentation match the code and running API?
10. **Publish:** associate the contract with the corresponding artifact, version, and release.

Do not let a pipeline merely check that YAML parses successfully and conclude the contract is safe. Linting, compatibility checks, security reviews, and runtime tests address distinct classes of issues.

### 13.1. Managing artifacts and environments

Contracts should be stored alongside change history and be traceable to releases. If development, staging, and production environments use different server URLs, manage environment configurations cleanly. Avoid placing real secrets in `servers`, examples, defaults, or documentation.

A published contract should indicate:

- OpenAPI version and API version.
- Corresponding commit or release artifact.
- Release date and owner.
- Support/deprecation status.
- How consumers obtain the exact version.
- Validation and compatibility check results.

## 14. Common design mistakes

1. **Multiple sources of truth.** OpenAPI, DTOs, documentation, and gateway schemas are edited independently and gradually diverge.
2. **Overly broad schemas.** Objects accept any property or use a generic `object` type without constraining contents.
3. **Using entities as requests/responses.** Internal or privileged fields accidentally become part of the public contract.
4. **Confusing required with non-null.** A required property allows null, or an optional property is assumed by clients to always be present.
5. **Using the wrong dialect.** An OpenAPI 3.0 document contains keywords only supported in newer JSON Schema versions or vice versa.
6. **Assuming format implies validation.** `format: email` or `uuid` may only be an annotation in the validator configuration.
7. **Only declaring a bearer token.** Failing to verify function, object, property, and workflow authorization.
8. **Using scopes in place of object permissions.** A token with an order-read scope does not grant access to read every order.
9. **Describing limits without server enforcement.** The schema states a max page size, yet the backend accepts larger values.
10. **Missing error responses.** Consumers do not know how to handle 401, 403, 404, 409, 422, or 429.
11. **Using `additionalProperties: false` without checking the toolchain.** Gateways, validators, and generators may handle schema composition differently.
12. **Not validating responses.** The server returns additional sensitive data not described in the contract.
13. **Not checking compatibility.** A small schema change breaks older clients.
14. **Treating documentation as runtime control.** OpenAPI does not verify tokens, check ownership, lock transactions, or enforce resource limits by itself.
15. **Not managing versions.** Nobody knows which contract is running in which environment or which version consumers use.

## 15. OpenAPI or schema review checklist

Before accepting a contract change, check:

- [ ] Are the source of truth, owner, OpenAPI version, and API version defined?
- [ ] Does every operation have a clear path, method, operationId, and description?
- [ ] Do parameters declare appropriate location, type, required flag, and serialization?
- [ ] Do request bodies have media types, schemas, required flags, and limits?
- [ ] Do schemas distinguish required, nullable, readOnly, and writeOnly fields?
- [ ] Do client-supplied objects restrict unexpected properties?
- [ ] Are owner, tenant, role, status, and approval fields properly controlled?
- [ ] Do responses contain only data consumers need without leaking internal fields?
- [ ] Are status codes, response headers, and error schemas described?
- [ ] Are security schemes and security requirements applied to the right operations?
- [ ] Are function, object, property, and workflow authorization rules clearly documented?
- [ ] Are payload, page size, batch, and item count limits reasonable?
- [ ] Do validators, linters, and generators support the exact version/dialect?
- [ ] Are provider tests, consumer tests, and negative security tests in place?
- [ ] Are compatibility diffs and a deprecation/versioning plan in place?
- [ ] Can the published contract be traced back to a commit and release?

## 16. Conclusion

OpenAPI or schemas provide the foundation for describing an API contract in a structure that can be read, reviewed, verified, and automated. When managed as the source of truth, the contract aligns teams on endpoints, parameters, requests, responses, errors, data types, and authentication mechanisms. It also serves as input for documentation, SDKs, mocks, validation, and contract tests.

In API security, the value of a contract lies in clarifying what data is sent and returned, which limits are accepted, which operations require authentication, and which conditions must be verified. However, a schema does not prove object ownership, enforce authorization, validate business state, or protect resources by itself. Those conditions must be enforced on the server and verified with tests.

A trustworthy contract has a single source of truth, the right version, an owner, a review process, CI/CD checks, and verification against the implementation. When changing a contract, the team must assess impacts on consumers, security, and operations before release. In doing so, the contract becomes a practical part of API design and protection rather than just reference documentation.
