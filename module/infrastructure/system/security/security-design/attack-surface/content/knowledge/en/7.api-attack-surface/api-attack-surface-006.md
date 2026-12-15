# OpenAPI contract

An OpenAPI contract is a structured description of an API's HTTP interface. The contract specifies which endpoints the API exposes, which methods it supports, which parameters and payloads it accepts, what responses it returns, which authentication mechanisms it uses, and which versions exist. The OpenAPI Specification (OAS) provides a standard format for describing this information, typically stored as YAML or JSON.

In API attack surface management, OpenAPI turns an API from a scattered set of routes into a catalog that can be read, inspected, compared, and automated. Security teams can use the contract to identify entry points, data-modifying methods, returned information types, authentication mechanisms, and changes that could expand the attack surface.

A solid contract narrows the gap between design, implementation, and testing. However, an OpenAPI document only describes the interface as declared by the team building it. It does not by itself prove the running system adheres to the contract, does not enforce authorization, and does not guarantee that undescribed endpoints are unreachable.

## 1. OpenAPI and its role in the API attack surface

The OpenAPI Specification is a programming-language-agnostic standard for describing HTTP APIs. From a contract, tools can generate developer documentation, build client or server stubs, validate requests/responses, create mocks, and support testing.

In a security inventory, a contract helps answer:

- Which servers or environments expose the API?
- Which paths and HTTP methods exist?
- Which path, query, header, or cookie parameters do endpoints accept?
- What is the structure of request bodies and responses?
- What data can be read, created, updated, or deleted?
- Which authentication schemes and scopes are declared?
- Are any endpoints marked deprecated or scheduled for replacement?
- Are callbacks, webhooks, or integration flows described?
- Does a new change introduce endpoints, expand data exposure, or weaken security requirements?

An API may have multiple servers, versions, or consumer groups. Contracts should distinguish environments and deployment scopes whenever exposure or policies differ. Using a single document for all environments can mask the fact that an intended internal endpoint is deployed publicly.

OpenAPI is especially effective when linked with service catalogs, API gateways, source code, CI/CD, and test results. Reconciling these sources reveals runtime routes missing from the contract, stale contracts, or sensitive endpoints lacking documented controls.

## 2. Core components of an OpenAPI document

An OpenAPI document typically contains these sections:

| Component | Role | Points to Watch |
|---|---|---|
| openapi | OAS version used | Corresponding parser version and schema rules |
| info | API metadata | Name, description, contract version, contact info |
| servers | Base server addresses | Environments, hostnames, and exposure |
| tags | Operation groupings | Grouping by function or business domain |
| paths | Paths and operations | Endpoints, methods, parameters, requests, and responses |
| components | Reusable components | Schemas, parameters, responses, headers, and security schemes |
| security | Document- or operation-level auth requirements | Required mechanisms and scopes |
| externalDocs | Reference documentation | Location of supplemental docs; manage access permissions |

An operation typically represents a combination of a path and an HTTP method. For instance, `GET /orders` and `POST /orders` are two distinct operations despite sharing the same path. Every operation should have a stable, unique `operationId` to support code generation, test correlation, and change tracking.

OpenAPI 3.1 uses modern JSON Schema for Schema Objects. When authoring a contract, choose the right OAS version and follow its syntax consistently. Avoid arbitrarily mixing OpenAPI 3.0 and 3.1 rules because several data types and schema keywords are represented differently.

## 3. Describing endpoints and HTTP methods

The `paths` section lists the routes provided by the API. For each operation, declare its purpose, parameters, request body, responses, security requirements, and error codes.

Example:

~~~yaml
paths:
  /orders/{orderId}:
    get:
      operationId: getOrder
      summary: Get an order
      description: Returns an order visible to the authenticated caller.
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        '200':
          description: Order found
        '401':
          description: Authentication required
        '403':
          description: Access denied
        '404':
          description: Order not found
~~~

Points to note:

- Path parameters typically identify resources or route segments; path parameters must be marked `required`.
- Query parameters typically handle filtering, pagination, sorting, or options.
- Header parameters can carry metadata or contract headers; avoid manually declaring standard headers already handled specifically by OpenAPI unless needed.
- Cookie parameters should only be declared when the API genuinely receives values this way; clearly describe session protection mechanisms.
- Each operation should declare success responses and expected errors.
- Avoid reusing one generic response across every endpoint if payload structures or error codes differ.

HTTP methods also convey security context. GET usually reads data; POST may create resources or trigger actions; PUT and PATCH modify data; DELETE removes resources. Do not infer permissions solely from the method. A GET endpoint can still return sensitive data, and a POST endpoint may merely execute a non-mutating query.

Review the methods actually implemented and ensure unsupported methods are consistently rejected. The contract should reflect real behavior, even when the API includes action endpoints or uncommon methods.

## 4. Describing parameters and request bodies

Parameters must specify location, data type, whether required, default values, bounds, and serialization rules. Common locations include path, query, header, and cookie.

Example pagination parameters:

~~~yaml
parameters:
  - name: page
    in: query
    required: false
    description: One-based page number.
    schema:
      type: integer
      minimum: 1
      maximum: 1000
      default: 1
  - name: limit
    in: query
    required: false
    description: Maximum number of records.
    schema:
      type: integer
      minimum: 1
      maximum: 100
      default: 20
~~~

For parameters that may appear multiple times or contain arrays, declare serialization behavior such as `style` and `explode`. If gateways, frameworks, and applications interpret repeated parameters or encoding differently, parameter pollution or validation bypasses can occur. The contract should specify clear cardinality and implementations must handle it consistently.

The request body describes data sent by the client. Declare media types, schemas, required fields, size bounds, or formats where appropriate. Never declare an overly permissive object that allows the server to accept arbitrary unknown fields. For sensitive data or critical operations, specify which fields clients may supply and which are server-generated.

Example:

~~~yaml
requestBody:
  required: true
  content:
    application/json:
      schema:
        type: object
        additionalProperties: false
        required:
          - customerId
          - items
        properties:
          customerId:
            type: string
            format: uuid
          items:
            type: array
            minItems: 1
            maxItems: 50
            items:
              type: object
              additionalProperties: false
              required:
                - productId
                - quantity
              properties:
                productId:
                  type: string
                  format: uuid
                quantity:
                  type: integer
                  minimum: 1
                  maximum: 20
~~~

Schemas help tools catch requests missing fields or having wrong types. However, schemas do not replace runtime authorization, business state checks, or validation. For example, a `customerId` with a valid UUID format can still belong to another tenant.

## 5. Describing responses and returned data

Responses are a critical part of the attack surface because they reveal what data the API can disclose or modify. The contract should describe responses by status code and media type.

Specify clearly:

- Schema of success responses.
- Sensitive fields that may appear.
- Error codes for authentication, authorization, validation, rate limiting, and server errors.
- Security- or operations-relevant headers.
- Whether content is cacheable if part of the contract.
- Whether responses include links, URLs, or user-controlled data.

Never return an entire internal object expecting the client to display only select fields. Response schemas should explicitly list permitted fields. This helps catch internal fields, personal information, or sensitive metadata that might otherwise leak externally.

A shared response schema can be reused via `components`:

~~~yaml
components:
  schemas:
    Order:
      type: object
      additionalProperties: false
      required:
        - id
        - status
        - createdAt
      properties:
        id:
          type: string
          format: uuid
        status:
          type: string
          enum: [open, paid, cancelled]
        createdAt:
          type: string
          format: date-time
        total:
          type: number
          minimum: 0
~~~

If responses vary by role or tenant, document meaningful differences and test to verify unauthorized fields are never returned. A shared schema cannot substitute for identity-based data filtering logic.

## 6. Declaring authentication and security schemes

OpenAPI supports describing multiple security scheme types under `components/securitySchemes`. Common ones include:

| Type | Usage | Points to Review |
|---|---|---|
| HTTP bearer | Token in Authorization header | Issuer, audience, signature, expiration, and scopes |
| OAuth 2.0 | Tokens via OAuth flows | Allowed flows, scopes, token endpoint, and audience |
| OpenID Connect | Authentication via OIDC discovery document | Issuer, clients, redirect URIs, and token validation |
| API key | Key in header, query, or cookie | Issuance, storage, rotation, and revocation |
| HTTP Basic | Username/password in Authorization | Use only over TLS with clear compatibility rationale |
| Mutual TLS | Client certificate | Certificate validation, identity mapping, and revocation |

Example OAuth 2.0 client credentials declaration:

~~~yaml
components:
  securitySchemes:
    serviceOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://identity.example.test/oauth/token
          scopes:
            orders:read: Read orders
            orders:write: Create or update orders
~~~

Operations can then declare specific scopes:

~~~yaml
security:
  - serviceOAuth:
      - orders:read
~~~

Security requirements can be set at the document level or per operation. When set at the document level, operations inherit those requirements unless overridden with their own `security` block. An empty security requirement object on an operation means no security is required under the OpenAPI model; use this only when the endpoint is intentionally public.

Within a single security requirement object, listing multiple schemes means all listed schemes must be satisfied simultaneously. Multiple objects in the `security` array represent alternative options. Understand these semantics accurately so the contract does not inadvertently express weaker requirements than designed.

OpenAPI describes required authentication mechanisms, but does not prove the implementation validates tokens correctly. Test issuer, audience, signature, expiration, scopes, and behavior when tokens are missing or invalid.

## 7. Authorization is not just authentication

Authentication identifies the caller; authorization determines what the caller can do and on which resources. OpenAPI can describe security schemes and scopes, but it cannot express all object-level or business authorization policies.

For instance, the scope `orders:read` may allow reading orders in general. Nevertheless, the server must still verify the user only reads orders belonging to their tenant or granted scope. If an endpoint takes `orderId`, checking login and scope without checking permissions on `orderId` still produces IDOR or broken object-level authorization.

Contracts should provide details that assist authorization testing:

- Which resource types the endpoint accesses.
- Which parameters select an object or tenant.
- Minimum required scopes or roles.
- What `403` and `404` cases mean.
- How permissions differ across read, create, update, delete, and export.
- Which data is scoped by owner, tenant, or business relationship.

Contract descriptions must stay consistent with actual policies. Detailed rules can link to authorization documentation or policy catalogs, provided owners and versions are clear.

## 8. Reusing schemas and managing components

`components` allows reusing schemas, parameters, responses, headers, examples, request bodies, and security schemes. Reuse makes contracts more consistent and reduces errors when multiple endpoints share a structure.

Contracts can be organized into groups:

- Business data schemas.
- Common error schemas.
- Shared parameters.
- Standard responses.
- Headers and correlation IDs.
- Security schemes.
- Sanitized examples.
- Reusable request bodies and responses.

Using `$ref` links to defined components. Manage internal and external references with strict control. Never reference unknown external documents or sources that can change without review, because referenced content can alter the contract and downstream tooling behavior.

Avoid overly broad shared schemas that cause endpoints to accidentally expose more fields than needed. Maintain separate schemas for requests and responses to distinguish fields clients may submit from fields the server returns.

## 9. Describing errors and failure behavior

Contracts should describe errors consistently so clients handle them properly and security teams recognize control boundaries.

An `ErrorResponse` might look like:

~~~yaml
components:
  schemas:
    ErrorResponse:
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
        requestId:
          type: string
          description: Correlation identifier for support and investigation.
~~~

Status codes commonly requiring review:

| Status | Common Meaning | Points to Check |
|---|---|---|
| 400 | Invalid request | Ensure parser errors do not leak stack traces |
| 401 | Missing or invalid credentials | Do not return token or credential details |
| 403 | Caller unauthorized | Do not leak unnecessary resource information |
| 404 | Resource not found | Review policy on hiding object existence |
| 409 | State conflict | Do not return internal data unnecessarily |
| 422 | Data violates business rules | Do not echo sensitive data in validation errors |
| 429 | Request limit exceeded | Describe Retry-After or rate limit headers if used |
| 500 | Internal error | Return safe message and request ID for tracing |

Never return SQL statements, stack traces, system paths, secrets, or configuration details in errors. Contracts should specify the public error schema, while internal logs retain technical details behind appropriate access controls.

## 10. Versioning, deprecation, and contract changes

Contracts belong to the API lifecycle. Whenever endpoints, schemas, security, or responses change, evaluate whether the change is backward-compatible.

Changes that commonly risk breaking clients:

- Removing an endpoint or method.
- Removing or renaming a parameter.
- Changing a parameter from optional to required.
- Narrowing an enum or value bounds.
- Changing data types.
- Removing a response field clients rely on.
- Changing required authentication or scopes.
- Changing status code semantics or business behavior.

Some changes expand the attack surface without breaking clients, such as adding an admin endpoint, adding a sensitive response field, or relaxing security requirements. Therefore, reviews must evaluate both compatibility and security impact.

Use the `deprecated` field to mark operations or parameters that new integrations should avoid. Accompany this with a sunset plan, support deadline, affected consumers, and replacement endpoints. Marking something `deprecated` does not disable the route; implementation and API gateways still need to execute the retirement plan.

Version-control contracts alongside source code or in a managed documentation repository. Every change requires review, diff history, approvers, and linkage to the corresponding release.

## 11. Webhooks, callbacks, and integration flows

Not every entry point is a synchronous client-initiated request. APIs can send webhooks to partners or receive callbacks from another system. OpenAPI 3.1 supports describing document-level webhooks and operation-bound callbacks.

When managing these flows, specify:

- Who initiates the connection and which system receives the request.
- Approved hostnames or target destinations.
- Sender authentication mechanisms, such as signatures or mTLS.
- Anti-replay mechanisms and unique event identification.
- Retry, timeout, and duplicate-delivery handling.
- Payloads, schemas, sensitive data, and retention.
- Secret or certificate rotation procedures.
- Owners on both sides and integration retirement workflows.

Inbound webhooks are entry points requiring source verification and payload validation. Outbound webhooks can introduce SSRF or data leakage if users can pick arbitrary destination URLs. The contract should clarify whether destinations are admin-configured or caller-supplied.

## 12. Quality and security checks for OpenAPI contracts

Contracts should be automatically checked in CI/CD and reviewed like source code. A pipeline may include:

1. **Parse:** confirm YAML or JSON is valid and conforms to the target OAS version.
2. **Lint:** check naming conventions, `operationId` uniqueness, descriptions, responses, and structure.
3. **Reference check:** verify all `$ref` targets resolve and referenced sources are controlled.
4. **Schema validation:** validate schemas, data types, bounds, and examples.
5. **Security review:** confirm sensitive endpoints declare appropriate security requirements and scopes.
6. **Sensitive data review:** check response schemas, examples, server URLs, and docs do not leak sensitive data or infrastructure.
7. **Breaking change detection:** compare against the prior version and classify impact.
8. **Implementation parity:** reconcile actual routes, gateway configurations, and contract.
9. **Runtime validation:** verify real requests/responses conform to the contract.
10. **Approval and release:** record review results, owner, and released version.

Linting and diff tools catch many structural issues, yet cannot replace contextual review. An endpoint with a declared security scheme can still enforce authorization poorly; a valid response schema can still expose data that should remain private.

## 13. Condensed contract example for an Orders API

The example below illustrates an OpenAPI 3.1 contract with endpoints for listing and reading orders, reusable schemas, OAuth 2.0 scopes, and error responses. This is an illustrative example, not a production configuration.

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
  description: API for reading order information.
servers:
  - url: https://api.example.test/v1
tags:
  - name: Orders
paths:
  /orders:
    get:
      tags: [Orders]
      operationId: listOrders
      summary: List orders visible to the caller
      security:
        - serviceOAuth:
            - orders:read
      parameters:
        - name: page
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 1000
            default: 1
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
      responses:
        '200':
          description: A page of orders
          content:
            application/json:
              schema:
                type: object
                additionalProperties: false
                required: [items, page, limit]
                properties:
                  items:
                    type: array
                    items:
                      $ref: '#/components/schemas/Order'
                  page:
                    type: integer
                  limit:
                    type: integer
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '429':
          description: Too many requests
  /orders/{orderId}:
    get:
      tags: [Orders]
      operationId: getOrder
      summary: Get an order visible to the caller
      security:
        - serviceOAuth:
            - orders:read
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        '200':
          description: Order details
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          description: Order not found
components:
  securitySchemes:
    serviceOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://identity.example.test/oauth/token
          scopes:
            orders:read: Read orders
  schemas:
    Order:
      type: object
      additionalProperties: false
      required: [id, status, createdAt]
      properties:
        id:
          type: string
          format: uuid
        status:
          type: string
          enum: [open, paid, cancelled]
        createdAt:
          type: string
          format: date-time
  responses:
    Unauthorized:
      description: Authentication required
    Forbidden:
      description: Access denied
~~~

When applying to a real system, replace server URLs, identity providers, schemas, and scopes according to the approved architecture. In particular, the `orders:read` scope does not replace verifying whether the caller has permission to read a specific `orderId`.

## 14. Common mistakes

- **Treating OpenAPI as runtime proof:** contracts may diverge from deployed routes.
- **Missing endpoints or methods:** inventory loses visibility into full entry points.
- **Overly broad schemas:** requests accept arbitrary fields or responses expose unnecessary data.
- **Declaring authentication only:** overlooking object-level and tenant-level authorization.
- **Inaccurate security declarations:** sensitive operations accidentally lack authentication or scope requirements.
- **Using real data in examples:** documentation becomes a leak vector for secrets or personal data.
- **Unchecked `$ref` targets:** contracts depend on unstable or untrusted external documents.
- **Not managing breaking changes:** clients break or legacy endpoints linger.
- **Marking `deprecated` without sunsetting:** old routes remain part of the attack surface.
- **Linting syntax only:** ignoring business, data, permission, and exposure risks.
- **Broadly publishing internal contracts:** exposes admin endpoints, internal servers, or service relationships.

## 15. OpenAPI contract review checklist

When authoring or reviewing a contract, check:

- [ ] Is the OpenAPI version explicitly declared and compatible with tooling?
- [ ] Do `servers`, environments, and hostnames accurately reflect deployment scope?
- [ ] Are all actual paths and methods described?
- [ ] Does each operation have a unique `operationId`, clear purpose, and clear owner?
- [ ] Do path, query, header, and cookie parameters have appropriate types, cardinality, and bounds?
- [ ] Do request bodies declare schemas, media types, required fields, and limits?
- [ ] Do responses disclose only authorized data with explicit schemas?
- [ ] Are important error status codes documented consistently?
- [ ] Do security schemes and scopes match the endpoints?
- [ ] Is object-, tenant-, and business-level authorization described or linked to policy?
- [ ] Do webhooks and callbacks have clear authentication, replay protection, and owners?
- [ ] Are examples free of real secrets, tokens, or personal data?
- [ ] Do all `$ref` targets point to trusted sources and resolve cleanly?
- [ ] Is the contract linted, checked for breaking changes, and reconciled with implementation?
- [ ] Do version changes, deprecations, and sunsets have owners and deadlines?
- [ ] Are contract documents stored and shared with appropriate access controls?

An OpenAPI contract is a crucial data source for understanding the API attack surface. When the contract accurately describes endpoints, methods, parameters, schemas, responses, and security requirements, teams can inventory entry points, detect changes, and automate checks. Security value is realized only when the contract is reconciled with implementation, actual authorization, returned data, and API operational processes.
