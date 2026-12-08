# Contract tests between producer and consumer

In a multi-service system, the producer (the service providing an API) and the consumer (the service or application calling the API) are often developed, tested, and deployed at different times. A producer may change an endpoint or schema without knowing which fields a consumer depends on; a consumer may also make false assumptions about status codes, headers, or authentication requirements. A seemingly small change can therefore break integrations or introduce security vulnerabilities.

**Contract tests** verify the commitments at the communication boundary between both sides. These tests confirm that requests sent by the consumer match the contract and that responses returned by the producer satisfy what the consumer expects. In API Security, the contract must also express authentication requirements, required permissions, rejection behavior, input data limits, and which fields are permitted in responses.

Contract tests catch incompatibilities early, but they do not prove the system's full authorization logic or overall security. Object-level permission checks, business state checks, SSRF defenses, and resource limits still require dedicated tests.

## 1. Producer, consumer, and API contract

The producer is the component that owns and implements the API. The consumer is the component that calls that API. One producer may serve many consumers, and one consumer may call many producers.

An API contract describes how both sides communicate without depending on either application's internal structure. An HTTP contract typically covers:

| Component | What must be defined |
| --- | --- |
| Endpoint | Path, HTTP method, query parameters, path parameters, and content types. |
| Request | Headers, body structure, required fields, data types, length limits, and value ranges. |
| Response | Status codes, headers, schemas, nullability, and field meanings. |
| Security | Authentication mechanisms, required scopes or permissions, behavior for missing/invalid credentials, and insufficient permissions. |
| Error | Error structure, stable error codes, and status codes per scenario. |
| Operational behavior | Timeouts, pagination, rate limits, retries, idempotency, and related headers such as `Retry-After`. |

The contract should describe externally observable behavior. It should not force consumers to know database table names, internal classes, how the producer implements authorization, or service topology.

### 1.1. How do contract tests differ from other test types?

| Test type | Core question | Scope |
| --- | --- | --- |
| Unit test | Does a function or component handle its own logic properly? | A single unit of code, usually isolating dependencies. |
| Integration test | Do components work together when genuinely connected? | Multiple components, potentially including databases, brokers, or HTTP servers. |
| Contract test | Do requests and responses between two parties follow agreed commitments? | The producer-consumer communication boundary. |
| End-to-end test | Does the full business flow work in a near-production environment? | Multiple participating services and infrastructure. |

Contract tests are typically faster and more focused than end-to-end tests. They can run without spinning up the entire system, yet still require producer verification to confirm the provider actually satisfies the contract.

## 2. Two approaches to building contracts

### 2.1. Producer-published contracts

The producer defines the API contract using a specification such as OpenAPI or JSON Schema. Consumers generate clients, validate schemas, or write tests based on the published specification. The producer verifies that its implementation complies with the specification.

This approach fits well when the producer is the formal API owner, serves many consumers, or publishes APIs to external partners. OpenAPI specifications can describe paths, methods, schemas, responses, and security schemes; schema validation tools can detect malformed requests or responses.

### 2.2. Consumer-driven contracts (CDC)

With consumer-driven contracts, each consumer describes the interactions it actually uses. Tools such as Pact record request/response expectations during consumer tests. The producer then runs provider verification to confirm the current build meets those expectations.

CDC is helpful when a producer serves multiple consumers with differing needs. Contracts focus on the communication consumers actually rely on, avoiding forcing the producer to commit to every implementation detail. On the other hand, multiple contracts must be managed and all key consumers must be represented.

The two approaches can be combined: OpenAPI serves as the public API specification, while CDC verifies concrete interactions between known consumers and the producer. Do not treat a valid OpenAPI file alone as proof that all consumers are using the API properly.

## 3. Describing security in API contracts

In the API Security module, contracts must clearly state observable security commitments. At a minimum, clarify:

- Which credential types an endpoint requires and where credentials are sent.
- Which permissions or scopes are needed for the operation.
- How requests with missing or invalid credentials are handled.
- What response an authenticated caller receives when lacking permission.
- Under what resource-hiding policy the producer returns `404` instead of `403`.
- Which fields are accepted, rejected, or ignored, and which fields are allowed in responses.
- How validation errors, oversized payloads, rate limits, and business errors follow stable schemas.

Common status codes include:

| Status | Meaning in the contract | What the consumer must handle |
| --- | --- | --- |
| `200` / `204` | Operation succeeded, with or without a response body | Read the response per schema or handle an empty body. |
| `400` / `422` | Malformed request or failed validation/business rules per API convention | Display controlled input errors; do not retry futilely. |
| `401` | Missing or unacceptable credentials | Prompt re-authentication or handle expired credentials. |
| `403` | Authenticated but not permitted to perform the action | Do not repeat the request with the same permissions. |
| `404` | Resource not found or producer intentionally hides its existence | Treat as unavailable resource per API policy. |
| `413` | Request body exceeds limit | Reduce payload size or abort operation. |
| `429` | Rate limit or quota exceeded | Honor `Retry-After` if provided by the producer. |

Contracts should specify consistent behavior without exposing sensitive internal reasons such as which user ID owns a resource or which policy engine denied access. An error response can supply a stable error code and safe message while keeping investigative details in server-side logs.

## 4. OpenAPI example for an endpoint with security requirements

Suppose `orders-service` provides an endpoint to update a shipping address. Consumers need to know that tokens must be sent via Bearer Authentication, the body contains only the `address` field, and the response does not expose the entire order entity.

The OpenAPI 3.1 snippet below is an abbreviated example:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /api/orders/{orderId}/shipping-address:
    patch:
      operationId: changeShippingAddress
      summary: Change an order shipping address
      description: Requires an access token with the orders:write permission.
      security:
        - BearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            format: uuid
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [address]
              properties:
                address:
                  type: string
                  minLength: 1
                  maxLength: 200
      responses:
        '200':
          description: Address changed
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderAddressView'
        '401':
          description: Missing or invalid access token
        '403':
          description: Authenticated caller lacks the required permission
        '404':
          description: Order not found or not visible to the caller
        '422':
          description: Address does not satisfy business validation
        '429':
          description: Request quota exceeded
          headers:
            Retry-After:
              schema:
                type: string
components:
  securitySchemes:
    BearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
      description: Access token must carry the orders:write permission.
  schemas:
    OrderAddressView:
      type: object
      additionalProperties: false
      required: [id, status, shippingAddress]
      properties:
        id:
          type: string
          format: uuid
        status:
          type: string
        shippingAddress:
          type: string
```

OpenAPI describes Bearer Authentication and expected responses. Because `BearerAuth` is an HTTP bearer scheme, scope lists are not expressed using OpenAPI's OAuth2 scope syntax; the `orders:write` permission is documented in the operation and security scheme descriptions. If an API uses OAuth2 flows, `type: oauth2` and scopes can be declared so tools understand scopes directly.

`additionalProperties: false` makes clear that requests/responses neither accept nor publish out-of-schema fields. When applying this to real APIs, decide whether the producer rejects or ignores unknown fields and ensure the implementation and contract agree. OpenAPI is a specification; it does not enforce authorization or filter data on its own.

## 5. Consumer-driven contracts with Pact

Pact is a widely used tool for consumer-driven contract testing. Consumers write tests against a mock provider. Tests describe the requests and responses the consumer needs; Pact generates a contract for the provider to verify later.

An interaction typically has these elements:

1. **Provider state:** data state prepared at the provider, such as an order existing in the caller's tenant and the caller having address-change permission.
2. **Request:** method, path, query, headers, and body sent by the consumer.
3. **Expected response:** status code, headers, and body the consumer needs to handle.
4. **Matching rules:** flexible matching rules for dynamic values such as UUIDs, timestamps, or formatted strings.

The example below illustrates the contents of an interaction, not a complete framework-generated Pact file:

```json
{
  "description": "consumer changes an order shipping address",
  "providerStates": [
    {
      "name": "order belongs to tenant-a and caller has orders:write"
    }
  ],
  "request": {
    "method": "PATCH",
    "path": "/api/orders/7b6d8f6e-ff2b-4c13-8b8c-61c8f3f1d001/shipping-address",
    "headers": {
      "Content-Type": ["application/json"],
      "Authorization": ["Bearer test-token"]
    },
    "body": {
      "address": "12 Nguyen Hue, District 1"
    }
  },
  "response": {
    "status": 200,
    "headers": {
      "Content-Type": "application/json"
    },
    "body": {
      "id": "7b6d8f6e-ff2b-4c13-8b8c-61c8f3f1d001",
      "status": "PROCESSING",
      "shippingAddress": "12 Nguyen Hue, District 1"
    }
  }
}
```

In consumer tests, tokens should be test-only dummy credentials or issued by a test identity provider. Never store real access tokens, real API keys, or real personal data in Pact files. If a contract must check the `Authorization` header, use a matcher to validate Bearer token format without tying to a specific secret value.

### 5.1. Provider verification

After consumer tests produce contracts, the provider runs verification against its real implementation. Provider state handlers set up the appropriate data and permissions for each interaction. Provider verification sends contract requests to the running provider in a test environment and compares actual responses against expectations.

In the example above, the provider state can create an order in `tenant-a`, assign ownership to a test user, and grant `orders:write`. The provider verifies that a valid request returns the expected schema. Another interaction can set up a state where the caller lacks permission and expect `403`, or where the resource belongs to another tenant and expect `404` per the API's resource-hiding policy.

Provider verification must run against the provider build corresponding to the code about to be deployed. Verifying only a mock or an older build does not prove the production build satisfies the contract.

## 6. Testing contracts for security commitments

Contract tests should cover both success flows and security responses that consumers must handle. They can be grouped into these categories:

| Category | Scenario in contract test | What to verify |
| --- | --- | --- |
| Authentication | Missing token, expired token, or wrong audience | Producer returns `401` per error contract with no side effects. |
| Function authorization | Valid token missing `orders:write` | Producer returns `403` or published behavior; order remains unchanged. |
| Object authorization | User in another tenant accesses `orderId` | Producer returns `404` or `403` consistently; returns no data from the other tenant. |
| Request schema | Missing `address`, wrong type, over-length string, or extra `ownerId` | Producer enforces schema rules and blocks mass assignment. |
| Business validation | Order is in a state disallowing address changes | Returns published business error code and preserves data state. |
| Response schema | Producer adds internal field like `paymentToken` or `ownerId` | Contract or security tests catch the disallowed field. |
| Resource limits | Oversized payload or exceeded quota | Producer returns `413`/`429` and retry headers per contract. |

Some cases require verification at multiple layers. For example, a contract test can confirm the consumer receives `403` when missing a scope, while dedicated authorization tests must still prove the service cannot read another tenant's objects even via direct backend calls or internal network paths.

### 6.1. Provider states must accurately reflect trust boundaries

Provider states are test setup data, not a production security mechanism. State handlers may create users, dummy tokens, roles, tenants, and required records. When testing object permissions, prepare at least two tenants or two owners to confirm data isolation.

Do not let consumers dictate provider states by sending arbitrary `X-User-Id` or `X-Tenant-Id` headers. In verification environments, the test harness must establish identity via the system's trusted pathway, such as a test issuer, verified fixtures, or a test authentication mechanism restricted to the test profile.

If a provider state creates data without setting up identity/permissions, tests may accidentally validate an endpoint that allows unrestricted access. Conversely, if the state grants overly broad permissions, tests may miss missing object or tenant checks.

## 7. Backward compatibility and managing schema changes

Contract tests are especially valuable when a producer changes an API. A change compatible with one consumer can break another, because each consumer uses only part of the contract.

| Change | Compatibility risk |
| --- | --- |
| Add optional response field | Usually compatible if consumers ignore unknown fields; can break strict parsers or schemas forbidding extra fields. |
| Add required request field | Usually breaks old consumers because old requests omit the new field. |
| Remove or rename field | Breaks consumers reading that field. |
| Change data type or nullability | Can cause client parse failures or incorrect handling. |
| Narrow length/value limits | Can reject previously valid requests. |
| Change enum | Adding values can break consumers assuming closed enums; removing values always risks breaking integrations. |
| Change status code or error schema | Can cause consumers to retry incorrectly or mishandle security errors. |
| Increase required scope or change security scheme | Can strip existing consumers of permission to call the API. |
| Change response to expose extra sensitive fields | Security risk even if technically schema-valid. |

Do not conclude a change is safe merely because the JSON Schema remains valid. Consider how consumers actually parse and use the data, as well as the permissions and data exposed by the API. For breaking changes, introduce a new API version or a time-bounded transition period while monitoring consumers on the older version.

### 7.1. Avoiding overly rigid contracts

Contracts should assert what consumers genuinely depend on, without locking unstable details. For example:

- Use matchers for UUIDs, timestamps, and dynamically generated values instead of hardcoding production values.
- Require only response fields the consumer actually uses, unless data policy mandates an exact field allowlist.
- Do not assert JSON object key ordering if the format does not guarantee order.
- Do not put internal database IDs, stack traces, or implementation details into public contracts.
- For responses containing sensitive data, validate with an allowlist schema or assert forbidden fields are absent rather than checking only that expected fields exist.

Overly tight contracts hinder legitimate producer evolution; overly loose contracts let dangerous regressions slip through. Strictness should reflect actual commitments between both parties and data sensitivity.

## 8. Integrating contract tests into CI/CD

A typical CDC workflow may include:

1. The consumer modifies code and runs consumer contract tests alongside unit tests.
2. Contracts are generated and published to a Pact Broker or equivalent contract repository, tagged with the consumer version and commit.
3. The producer runs provider verification against contracts currently in use by consumers.
4. Verification results are published, tagged with the provider version and environment.
5. The pipeline checks compatibility between the candidate consumer/provider versions and versions currently deployed.
6. Deployment proceeds only once required contracts are verified; monitor post-deploy results and keep rollback capability ready.

For OpenAPI-based contracts, pipelines can lint specifications, check breaking changes against prior versions, generate client/server stubs, validate schemas on sample requests/responses, and run provider integration tests. Both approaches can be combined to verify both the published specification and real consumer needs.

Results must be tied to a commit or artifact version. Storing only an unversioned "contract pass" flag can cause a pipeline to mistakenly reuse an old build's result to approve deploying a new build.

## 9. Common pitfalls in contract testing

- **Testing consumers only against mocks:** mocks respond according to consumer expectations without proving the real producer behaves that way. Provider verification is required.
- **Lacking clear provider states:** tests rely on pre-existing arbitrary data, become flaky, and may fail to test permissions accurately.
- **Testing only `200` status codes:** misses `401`, `403`, `404`, validation errors, and rate limits that consumers must handle.
- **Putting real tokens or real data in contracts:** leaks secrets into repositories, brokers, or pipeline logs.
- **Treating schemas as complete security:** schemas do not prove object authorization, tenant isolation, SSRF defense, or resource limits are enforced.
- **Ignoring older consumers:** running provider verification only against the latest consumer can break apps still running older versions.
- **Unnecessarily closing enums and response fields:** turns routine additive changes into breaking changes.
- **Not checking side effects:** an error response is returned, yet the database was modified before authorization finished.
- **Not versioning contracts:** stale test results may be misapplied to new artifacts.

## 10. Checklist for producers and consumers

**Consumers** must verify:

- [ ] Depend only on published endpoints, methods, headers, and fields.
- [ ] Send proper credentials and handle `401`, `403`, and `404` per the contract.
- [ ] Handle validation errors, quotas, and retries according to committed status codes/headers.
- [ ] Contract tests use dummy tokens and test data; no real secrets are included.
- [ ] Consumer tests reflect interactions the application actually uses.

**Producers** must verify:

- [ ] OpenAPI/JSON Schemas accurately reflect requests, responses, and security requirements.
- [ ] Provider verification runs against all supported consumer contracts.
- [ ] Provider states configure identity, roles, tenants, and data per test scenario.
- [ ] No side effects occur when authentication, authorization, or validation fails.
- [ ] Responses contain only permitted fields and error responses leak no internal details.
- [ ] Schema, status code, and required permission changes are checked for compatibility before deployment.
- [ ] Verification results are tied to the exact consumer, provider, and environment versions.

Contract tests establish a verifiable agreement between producer and consumer. When contracts cover schemas, error behavior, and security requirements, both sides can evolve independently with lower risk. Nevertheless, contracts verify behavior only at the communication boundary; producers must still enforce object-level permissions, data protection, and safety limits at runtime.
