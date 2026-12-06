# Consumer-Driven Contracts and Verifying Consumer Expectations

## 1. An API That "Matches the Schema" Yet Breaks Partner Systems

The **Order Service** team provides an API for the warehouse system, the payment application, and the admin portal. Each party only uses part of the functionality:

- The warehouse needs to read `id`, `status`, and `items[].sku` to prepare shipments.
- Payments needs `id`, `totalMinor`, `currency`, and the error code when the state does not allow payment.
- The admin portal needs the order list, pagination, newest-first ordering, and cancellation messages.

The provider releases a fix that "does not change the JSON Schema": every `GET /orders/{id}` still returns a valid object, but the default `status` of an order is changed from `confirmed` to `accepted` in a state transition flow. The warehouse system only processes `confirmed`, so it stops dispatching goods. The API still returns `HTTP 200`, HTTP metrics report no errors, yet **the integration has broken semantically**.

Another issue: the provider changes `409 ORDER_NOT_CANCELLABLE` to `422 INVALID_ORDER_STATE` to "standardize errors". The payment client previously branched on `409 + code`, so it begins retrying instead of displaying a recovery step. This is a change to **consumer behavior**, even if the provider considers the new error more accurate.

**Consumer-driven contract testing (CDC)** helps parties concretely record the interactions a consumer depends on, and then lets the **provider run verification against the real implementation** before releasing a change. However, CDC is not a mathematical proof that every interaction is safe; it is a testing layer with a clear scope and must be combined with business logic, access control, concurrency, performance, and reliability testing.

In the **Contract Testing and Design Quality Evaluation** chapter of the `INTEGRATION_API_FUNDAMENTALS` module, this lesson builds the foundation for applying CDC when an API serves as a **communication contract between systems**: from request-response, HTTP, and errors to versioning, compatibility, security, and operational trade-offs.

## 2. Distinguishing Consumer, Provider, Interaction, and Contract

| Term | Meaning | Example |
| --- | --- | --- |
| **Consumer** | Software that calls an API or processes a message/event provided by another party. | Warehouse Client calling Orders API. |
| **Provider** | Service responsible for implementing the API or emitting messages according to the contract. | Order Service. |
| **Interaction** | A specific communication scenario: request, response, or message along with related conditions. | `GET /orders/ORD-42` returning `200` with `status:"confirmed"`. |
| **Contract** | The set of expectations that consumer and provider must both satisfy; can be represented as test data. | The `200`, `404`, and `409` interactions required by Warehouse Client. |
| **Consumer test** | Runs consumer code against a mock configured with expectations and records the contract. | Client parsing `Order.status` from the mock. |
| **Provider verification** | Replays those contract expectations against the actual provider implementation in a controlled environment. | Calling the test service deployment to confirm `200` returns the expected response. |
| **Provider state** | Input data/permission preconditions for an interaction. | "Order ORD-42 exists in tenant A and is confirmed". |
| **Contract broker/repository** | Storage for contracts, versions, and verification results to coordinate across multiple parties. | A system storing pacts and the compatibility matrix. |

"Consumer" is a **role at a communication boundary**, not the fixed name of an organization. Order Service is a *provider* to Warehouse Client, but a *consumer* when calling Payment API.

### 2.1. Two-Way Responsibility Diagram

```mermaid
sequenceDiagram
    participant C as Consumer application
    participant M as Mock provider
    participant P as Provider application
    participant R as Contract repository
    C->>M: Request from real consumer code
    M-->>C: Response per expectations
    C->>R: Publish contract version
    P->>R: Fetch relevant contracts
    P->>P: Setup provider state
    P->>P: Verify request/response behavior
    P->>R: Publish verification result
    Note over C,P: CI checks compatibility before deployment
```

In this workflow, the **consumer designs expectations based on its needs**; the provider retains ownership of the implementation and decides how to satisfy the agreed expectations. Consumers should not be allowed to add unlimited requirements to a contract without provider review.

### 2.2. A Contract Must Be Specific Enough Without Being Overly Rigid

The warehouse needs `id` and `status`, not a base64 string of product images. If the contract requires the provider to return **every field, the exact order of JSON properties, the same timestamp, and the same random ID**, a harmless additive field change can break the test. Conversely, a matcher that only checks "the response is any object" fails to protect the consumer when the `status` field is removed.

The goal is to capture the **interface invariants that the consumer actually needs**, with appropriate types and strictness.

## 3. How CDC Differs from OpenAPI, Schema Validation, Integration, and End-to-End Testing

These techniques complement one another:

| Technique | Core Question | Source of Expectations | Main Limitation |
| --- | --- | --- | --- |
| **OpenAPI/specification review** | Which paths, schemas, statuses, and headers does the API declare? | Provider and parties reviewing the public contract. | A spec alone does not prove the server implements it correctly. |
| **Schema validation** | Does the body match the shape, range, and required fields? | JSON Schema/OpenAPI/IDL. | Does not capture business effects or retry semantics. |
| **Consumer-driven contract** | Does the provider satisfy the exact interactions consumers depend on? | Consumer examples + matchers + provider state. | Misses things consumers did not record and untested interactions. |
| **Provider unit/component test** | Do domain services/handlers satisfy invariants and rules? | Provider business logic. | May bypass HTTP serialization or the gateway. |
| **Integration test** | Do DB, auth, queue, gateway, and service work together properly? | System/test scenario. | Test environments do not represent all of production. |
| **End-to-end test** | Does a business flow across multiple components succeed? | User/business journey. | Expensive, slow, hard to isolate root cause, prone to flakiness. |
| **Load/security/fault test** | How does it behave under load, faults, races, and unauthorized actors? | Threat model/SLO/domain invariants. | Must be designed separately; not automatically provided by CDC. |

### 3.1. CDC Does Not Replace the Public API Specification

If a provider has ten consumers and only three publish CDCs, removing a field **that does not appear in those three contracts** can still break the other seven or violate the public OpenAPI spec. Therefore, the provider must cross-check **contract tests, API specifications, versioning policy, and actual usage**.

### 3.2. CDC Is Not a Mini End-to-End Test

A consumer test usually runs only the consumer against an isolated mock; provider verification runs the provider with prepared state and does not necessarily call all production dependencies. This reduces complexity and speeds up feedback, but does not prove DNS/TLS, queue delivery, production tenant data, or real financial transactions.

### 3.3. CDC and Compatibility Diff Do Not Catch the Same Bugs

An OpenAPI diff can detect "changing a required field to optional" or "removing status `409`", but will not detect a provider changing the value of `status:"confirmed"` to `"accepted"` in a single business state if the enum still allows both. A CDC scenario targeting that case will catch it. Conversely, if CDC has no interaction covering another public endpoint, a spec diff can spot changes that CDC misses.

## 4. Choosing the Right Boundaries and Contract Ownership

CDC is useful when there is a **stable communication boundary** between independently deployed teams or services:

- Frontend ↔ Backend-for-frontend/Orders API.
- Order Service ↔ Payment Provider.
- Warehouse Worker ↔ Catalog API.
- Event consumer ↔ Event producer.
- B2B partner ↔ Versioned public API.

It is unnecessary to create CDC for every internal function call inside a monolith, because the cost of maintaining contracts and versioning may outweigh the benefit. Within a single codebase built and deployed as one unit, unit/integration tests may fit better; with multiple long-lived consumer versions coexisting, CDC delivers clear value.

### 4.1. Who Owns What?

| Responsibility | Consumer | Provider | Integration Platform |
| --- | --- | --- | --- |
| Identify required data | Leads. | Reviews reasonableness. | Supports public standards. |
| Write consumer interaction tests | Leads. | May review and advise. | Provides tooling. |
| Build provider states | Describes data state requirements. | Leads safe state setup. | Provides test fixtures. |
| Verify on provider | Follows results. | Responsible for running and fixing. | Manages CI/broker. |
| Detect breaking changes | Reports unmet requirements. | Decides migration/versioning. | Assesses rollout risk. |
| Security and data privacy | Never puts secrets in contracts. | Enforces authorization. | Protects repository and logs. |
| Release/deploy | Owns consumer version. | Owns provider version. | Sets up appropriate compatibility gates. |

**A contract file does not give the consumer the right to dictate every behavior the provider must implement.** Contracts are agreed through review, product constraints, versioning, and clear ownership, especially when a consumer asks for data the provider is not permitted to expose.

## 5. Going from User Journey to Testable Expectations

Suppose Warehouse Client has the following workflow:

```text
1. Receive order ID from queue.
2. GET /v1/orders/{orderId}.
3. If status=confirmed, prepare shipment.
4. If 404, record not found / not disclosed.
5. If 429 or 503, backoff and retry with a bound.
6. If status=cancelled, do not ship.
```

Expectations worth capturing in the consumer contract:

| Consumer Need | Interaction | What to Verify |
| --- | --- | --- |
| Existing confirmed order | `GET /orders/ORD-42`, provider state confirmed | `200`, body has `id`, `status:"confirmed"`, and fields used by warehouse. |
| Cancelled order | `GET /orders/ORD-42`, provider state cancelled | `200`, `status:"cancelled"`. |
| Order absent within allowed scope | Provider state absent | `404`/Problem Details per contract. |
| Rate limit exceeded | Provider state quota exceeded if reproducible | `429` and `Retry-After` if consumer depends on it. |
| Provider temporarily unavailable | Can be simulated via suitable state/fault harness | `503`/error body policy; client backoff. |

Things that **do not need** to be recorded if the consumer does not use them:

- Every field of the order and nested customer profile.
- Exact `createdAt` down to the millisecond if the warehouse does not rely on it.
- `X-Request-ID` having to match one fixed string.
- Ordering of JSON object keys.
- A specific random ID like `ORD-42` across all production responses.

### 5.1. When Must Matching Be Stricter?

If the warehouse generates a picking list only when `status:"confirmed"`, that value is **real semantics**, so do not use an "any string" matcher. If the consumer computes money from `totalMinor`, it must check data type, unit, currency, and bounds, not merely property presence. If `nextCursor` is an opaque string, matching the exact token may be unnecessary, but cursor presence/absence per case must be checked.

### 5.2. An Interaction Is Not Only the Happy Path

The consumer needs to know how to branch on `200`, `404`, `409`, `429`, `503`, and network timeouts. **Not all of them should share the same provider state**: each case needs reproducible preconditions or a dedicated test harness, avoiding tests that rely on leftover data from a previous test.

## 6. Consumer Test: Using Real Code to Call an Expectation-Based Mock

The example below is **Pact-style TypeScript pseudocode**, intentionally separating framework adapter details so the reader can focus on the mechanism. APIs named `contractMock`, `recordContract`, and `OrdersClient` are **not exported APIs of any specific library**:

```typescript
test("warehouse can load a confirmed order", async () => {
  const contractMock = createContractMock();

  contractMock.expectInteraction({
    description: "get a confirmed order",
    providerState: "order ORD-42 is confirmed for tenant A",
    request: {
      method: "GET",
      path: "/v1/orders/ORD-42",
      headers: {
        Accept: "application/json"
      }
    },
    response: {
      status: 200,
      headers: {
        "Content-Type": "application/json"
      },
      body: {
        id: like("ORD-42"),
        status: equal("confirmed"),
        items: eachLike({
          sku: like("SKU-12"),
          quantity: integer(2)
        }, { min: 1 })
      }
    }
  });

  await contractMock.withServer(async (baseUrl) => {
    const client = new OrdersClient({
      baseUrl,
      tokenProvider: () => "test-token"
    });
    const order = await client.getOrder("ORD-42");
    expect(order.status).toBe("confirmed");
    expect(order.items[0].sku).toBeTruthy();
  });

  await contractMock.verifyAllExpectedCalls();
  await recordContract(contractMock, "warehouse-client", "order-service");
});
```

### 6.1. Four Stages of a Consumer Test

1. **Arrange:** declare provider state, request matcher, and response expectation.
2. **Act:** run **real consumer code** through the HTTP client/SDK against the mock endpoint.
3. **Assert:** verify the consumer makes the right decision (receives confirmed, no parse error) and the mock recorded the interaction.
4. **Publish:** export the versioned contract for provider verification.

If a test just constructs a JSON object manually and runs `expect(body).toEqual(body)`, it does not test the SDK's URI/query/header serialization. Using the consumer's real call path catches these discrepancies early.

### 6.2. A Mock Is a Test Subject, Not Proof About the Provider

The test above turns green when the mock meets expectations. Only when **provider verification** runs the same interaction against the real Order Service do you know whether the provider handler and serialization actually match. Running consumer tests against a mock thirty times cannot replace that step.

### 6.3. Assigning Responsibility When Tests Fail

- Consumer test fails because the SDK called the wrong URL → fix the consumer/SDK.
- Consumer test fails because expectations conflict with agreed needs → review the contract.
- Provider verification fails because the server omitted a field → provider fixes the implementation or plans a migration.
- Provider verification fails because the state was not set up → fix test setup; **do not treat it as proof the server is broken** if the interaction never actually ran properly.

## 7. Provider Verification: Executing Expectations Against the Real API

A provider verifier reads interactions from a published contract and sends requests to Order Service in a test environment:

```mermaid
sequenceDiagram
    participant V as Provider verifier
    participant S as State setup handler
    participant P as Order Service
    participant D as Test database
    V->>S: Setup "order ORD-42 confirmed for tenant A"
    S->>D: Seed deterministic data
    S-->>V: Setup complete
    V->>P: GET /v1/orders/ORD-42 + test auth
    P->>D: Read order with tenant scope
    D-->>P: Confirmed order
    P-->>V: HTTP 200 + JSON body
    V->>V: Match expected status/body/headers
    V->>S: Cleanup or reset isolated fixture
```

Verification does not necessarily need all real microservices running. The provider can run in a test environment with a controlled database and stubs for downstreams outside the boundary under test; **however, the HTTP handlers, serialization, and security policies being checked must be real code**.

### 7.1. What Should Provider Verification Check?

- Request method, path, query, relevant headers, and body per the interaction.
- Status and response headers the consumer depends on.
- Required properties, types, enum/business values, and matching rules.
- Correctness of the provider state when selecting the scenario.
- At least the security decisions and transformations belonging to the provider boundary under test.
- Distinguishing **setup/test harness** errors from implementation bugs.

Do not assume a passing provider verification confirms **database uniqueness, transaction isolation, or SLAs**; those tests must be added at another layer.

### 7.2. Mock and Provider Verification Can Share the Same Contract

That is a key benefit of CDC: the consumer does not write one mock response while the provider guesses expectations separately. The contract can be published in a framework format such as Pact; the provider fetches that exact artifact/version and verifies it against its own code.

## 8. Provider States: Preconditions Must Be Deterministic and Isolated

A "successful GET order" interaction needs more than a request URL. It needs **the state of the world before the request**:

```text
Provider state:
  "order ORD-42 is confirmed for tenant A"

Setup:
  - Tenant A exists.
  - Test token has permission to read orders of tenant A.
  - ORD-42 exists, belongs to tenant A, status confirmed.
  - At least one valid order line exists.

When:
  GET /v1/orders/ORD-42

Then:
  HTTP 200
  status = confirmed
  items have valid sku/quantity
```

### 8.1. What Should State Setup Do?

The provider team usually owns a state handler that sets up fixtures via repositories, test factories, or an authorized internal API:

```typescript
const providerStates = {
  "order ORD-42 is confirmed for tenant A": async () => {
    await resetIsolatedTestScope("contract-test-run-17");
    await fixtures.createTenant("tenant-A");
    await fixtures.createOrder({
      id: "ORD-42",
      tenantId: "tenant-A",
      status: "confirmed",
      items: [{ sku: "SKU-12", quantity: 2 }]
    });
  },
  "order ORD-42 does not exist for tenant A": async () => {
    await resetIsolatedTestScope("contract-test-run-17");
    await fixtures.createTenant("tenant-A");
  }
};
```

This is **pseudocode**, not Pact's specific state callback API. Fixture names may need parameters or dynamically generated IDs for parallel execution. Test data here is completely synthetic.

### 8.2. Repeatability and Isolation

A test must not depend on another test having created `ORD-42` or on real production data. Isolate transactions/tenants, perform proper teardown/resets, use a stable test clock, seed IDs, and handle parallel runs. If verification jobs overwrite shared data, reports can become *flaky* and mask real failures.

### 8.3. Provider State Names Are Semantic, Not Consumer-Controlled SQL Scripts

The consumer says **"order confirmed in tenant A"**, not asking the provider to run a specific SQL statement. The provider is free to change schemas or storage and use a new handler as long as equivalent business conditions are established. Never let consumers pass raw SQL, DB credentials, or arbitrary test code through contracts.

### 8.4. State Handlers Should Not Bypass What Is Being Tested

Direct DB seeding makes sense to test a GET response, but if the test goal is "POST order creation actually commits", the state handler must not pre-create that side effect and claim POST succeeded just because GET finds the record. Distinguish **preconditions for verification to run** from **postconditions the provider must produce**.

## 9. Matching Rules: Strict Where Needed, Flexible Where Sensible

Overly strict expectations cause false failures; overly loose expectations miss breaking changes.

| Data | Usually Sensible Matcher | Avoid |
| --- | --- | --- |
| HTTP status | Match **exact** `200`, `201`, `409`... per scenario. | Checking only "any 2xx" if consumer needs the body. |
| HTTP method/path | Match exact operation/route. | Accepting any path containing `orders`. |
| Server-assigned ID | Check nonempty string/committed format. | Hardcoding a random production ID. |
| `status` used for business decisions | Exact match on value promised in that state. | "Any string" when client requires `confirmed`. |
| `quantity` | Integer, positive bound if consumer relies on it. | Any number including negatives if contract forbids it. |
| `createdAt` | Date-time format if consumer parses it. | One fixed timestamp across every run. |
| `items[]` | Array with each item having required shape; min count if needed. | Requiring exactly three items when consumer needs at least one. |
| `Content-Type` | Appropriate media type, optionally with parameters. | Exact string comparison ignoring charset policy. |
| `Retry-After` | Contract may require valid syntax/parseable header. | Requiring delay always equal to 10 if unpromised. |
| Unknown response fields | Usually allow extra fields per contract. | Requiring body to have exact N keys if additive evolution is allowed. |

### 9.1. Type Matching vs Exact Value

Suppose the consumer uses:

```json
{"status":"confirmed","totalMinor":125000,"currency":"VND"}
```

A `string` type matcher for `status` would accept `"cancelled"`; the test still passes even though the consumer acts wrongly. Match exact `"confirmed"` in the corresponding provider state. Conversely, an exact `totalMinor=125000` matcher is sometimes too tight if that exact number is not a business promise of the scenario; if the consumer computes taxes/reconciles amounts, then **deterministic fixtures** are needed to verify exact values.

### 9.2. Arrays and Ordering

For a collection where the API promises `createdAt DESC, id DESC` sorting, include tests that check order, not just element types. When `items` is an unordered set with no guaranteed order, asserting `items[0].id==="ORD-1"` can be brittle. Base the decision on **contract ordering**, not simply which matchers a framework offers.

### 9.3. Headers Have Their Own Semantics

`Content-Type: application/json; charset=utf-8` may be compatible with a JSON consumer; media type checks should understand parameters. `ETag`/`Location`/`Retry-After`/`Link` carry workflow semantics that must be tested functionally, not merely checked for being a string.

## 10. Capture What Consumers Need Without Weakening the Public Contract

CDC typically follows the principle that **consumers specify the minimum needed to operate correctly**. For example, a consumer only needs:

```json
{
  "id":"ORD-42",
  "status":"confirmed"
}
```

The provider may return additional fields:

```json
{
  "id":"ORD-42",
  "status":"confirmed",
  "createdAt":"2026-11-27T09:00:00Z",
  "totalMinor":125000,
  "currency":"VND"
}
```

If the contract/public schema permits additive response fields, the consumer should **ignore properties it does not use** instead of failing on extra fields. That does not, however, give the provider permission to drop `currency` if **another consumer** or the public OpenAPI contract still promises it.

### 10.1. Do Not Use CDC to Excuse Missing Tests

Suppose the provider wants to remove `GET /orders/{id}` and no consumer in the Pact Broker has an interaction for it because one partner is not connected to the Broker. A "green Broker" does not mean removal is safe. Use API inventory, controlled logs, version/deprecation announcements, and separate contract conformance checks.

### 10.2. Never Write a Contract Where "Every Field Is Optional"

If every field is optional, a provider returning `{}` could pass a very weak matcher. CDC must define the **minimum viable expectations** of each workflow, especially IDs, money/currency, status, pagination continuation, and critical error codes.

## 11. Request Contracts: What Must the Consumer Actually Send?

CDC does not only verify **responses**. A consumer may also need to ensure its own SDK/HTTP client builds the request properly:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: checkout-operation-771

{
  "externalOrderId": "000771",
  "items": [{"sku": "SKU-12", "quantity": 2}],
  "currency": "VND"
}
```

Aspects to verify:

| Component | What the Consumer Contract May Need | Common Bug |
| --- | --- | --- |
| HTTP method | `POST` for resource creation. | SDK calls `PUT`/GET for wrong operation. |
| Path and path parameter | `/v1/orders/{id}`, ID properly percent-encoded. | Characters `/` or `?` alter the URI path. |
| Query | `limit` and `cursor` with right type and encoding. | Wrong param name `pageToken`; dropping filter on next page. |
| `Accept` | Supported JSON/schema version response. | Server returns another media type that breaks SDK parsing. |
| `Content-Type` | JSON body interpreted properly. | Unintended `application/x-www-form-urlencoded`. |
| `Authorization` | Transport credential present when needed. | Missing header or accidentally forwarded to another host. |
| `Idempotency-Key` | Stable key scoped to one logical operation. | Generating a new key on every retry. |
| JSON body | String `externalOrderId` preserving leading zeros; integer `quantity`. | Serializer converts ID to number or omits fields vs null. |

### 11.1. Should Contracts Contain Real Credentials?

No. Tests only need fake tokens for consumer mocks (if the mock does not verify JWTs) and an injection mechanism for test credentials during provider verification. Never store real access tokens, API keys, or secrets in contract artifacts or CI logs.

### 11.2. Request Matchers Must Allow Valid Variability

An idempotency key across distinct business operations can vary. The contract should check **key presence/valid format**, except in specific replay scenarios using the same key. Requiring literal `Idempotency-Key: checkout-operation-771` on every business request would force distinct valid orders to share a key. Distinguish **example values used by the verifier to send requests** from **matching rules reflecting commitments**.

### 11.3. URL Encoding Is a Real Integration Bug

If a user-provided reference has value `A/B 001`, the path segment must be encoded according to URI semantics. A client calling `/orders/A/B 001` may misroute; include fixtures with reserved characters in contract tests to verify serializer/transport behavior. Do not treat "both types are string" as proof the URL is constructed properly.

## 12. Response Contracts: Status, Body, Headers, and Semantics

For a create API:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-42
Content-Type: application/json
ETag: "order-42-v1"

{
  "id": "ORD-42",
  "status": "created",
  "externalOrderId": "000771"
}
```

A consumer may need the body, status, and `Location`. If the SDK strips response headers and only returns `Order`, a consumer wanting conditional updates with `If-Match` will not receive the ETag.

### 12.1. Contracts Need More Than Just "2xx"

| Status | Meaning in Interaction | Why Test Specifically? |
| --- | --- | --- |
| `200 OK` | Reading a representation or completing an operation with body. | Parser/model, field semantics. |
| `201 Created` | Resource created. | Location, ID, and resource creation postcondition. |
| `202 Accepted` | Work accepted for deferred processing. | Client must track operation, not treat as immediate business success. |
| `204 No Content` | Success with no response body. | Client must not call `response.json()`. |
| `304 Not Modified` | Conditional GET returning no new representation. | Cache/ETag/authorization; do not interpret as empty page. |
| `409 Conflict` | Conflict with state or business key. | Recovery differs from transient retry. |
| `412 Precondition Failed` | `If-Match`/precondition unsatisfied. | Re-fetch/review state, avoid lost updates. |
| `429 Too Many Requests` | Rate/quota exceeded per scope policy. | Backoff, `Retry-After`, retry budget. |
| `503 Service Unavailable` | Service temporarily unable to process. | Retry policy differs from validation errors. |

If a consumer checks `statusCode === 201` to confirm order creation, a provider switching to `202` requires a compatibility plan and operation monitoring; "both are 2xx" is not proof of CDC compatibility.

### 12.2. Response Schemas May Accept Additive Fields, Not Semantic Shifts

Adding an optional `deliveryInstructions` field can be additive if it does not break strict client parsers. However, changing `totalMinor` from "minor currency units" to "major currency units" under the same numeric field/type is a semantic break that numeric schema matchers miss. CDC needs value-level assertions or provider semantic tests for data the consumer calculates with.

## 13. Error Contracts: Consumers Handle Actions, Not Just Exceptions

An error following **Problem Details (RFC 9457)**:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.shop.example/problems/order-duplicate",
  "title": "External reference already exists",
  "status": 409,
  "code": "EXTERNAL_ORDER_DUPLICATE",
  "externalOrderId": "000771"
}
```

`code` and `externalOrderId` are **API extension members**, not required RFC 9457 members. The provider must avoid putting other tenants, PII, or internal stack traces into error bodies.

### 13.1. What to Check

- HTTP status `409` matching the documented duplicate error.
- `Content-Type` of `application/problem+json` if the consumer parses by media type.
- Stable `type` or `code` for machine handling.
- `title`/`detail` allowed to vary/localize if documented as human-readable only.
- No unauthorized information leaked when the resource belongs to another tenant.
- If recovery links/references are provided, proper permissions and clear semantics.

### 13.2. Do Not Assert Exact Error Objects Just Because the Mock Has an Example

If a test requires `title === "External reference already exists"`, copy edits or localization can break the contract unnecessarily. Conversely, if a test checks only HTTP `409` without `code`, the consumer cannot distinguish a business duplicate from a request state conflict. Good expectations assert **HTTP status + stable identifier + required fields**, while allowing unrelated extensions.

### 13.3. The HTTP Gateway Is Another Boundary

Provider contracts typically test the application directly, whereas a production gateway can return `502/503/504` with HTML or an empty body. Consumers must test network and gateway errors separately; do not assume every non-2xx response is Problem JSON. If the gateway is part of the public API contract, test it at the integration/edge layer as well.

## 14. Testing Security Boundaries: Where CDC Helps and Where It Falls Short

A CDC interaction can specify "caller lacks permission to read order" and expect `403` or `404` per policy. However, provider state mocks can accidentally grant a test user "superadmin", turning every `GET` green. Therefore:

1. **Consumer tests** verify the client sends the bearer header and handles deny responses.
2. **Provider verification** can use real test identities/scopes to verify selected documented access scenarios.
3. **Security tests** must cover object-level authorization, tenant isolation, revoked tokens, invalid audience, replay, injection, and leaks via error messages/caches.

### 14.1. Never Derive Identity from the Request Body or Query

```http
GET /v1/orders/ORD-42?tenantId=tenant-A HTTP/1.1
Authorization: Bearer <tenant-B-token>
```

A provider must determine tenant scope from the **authenticated identity**, not from caller-supplied query parameters. Allowing a `tenantId` query parameter in the contract does not mean authorization can be overridden.

### 14.2. `403` and `404` Per Policy

For an object belonging to another tenant, the provider may choose `404` to avoid disclosing existence, or `403` if that is the published policy and causes no unintended disclosure. Tests must agree on the policy rather than asserting an arbitrary status. **Do not simulate "tenant-B cannot access A" while actually calling a public ID in the same tenant**.

### 14.3. Sample Data in Contracts Needs Security Hygiene

The contract repository/Broker stores request bodies and expected responses, so exclude real JWTs, secrets, customer emails, addresses, phone numbers, or payment details. Use synthetic fixtures, redaction, and artifact access control. If provider states accept parameters, ensure attackers cannot inject SQL/scripts or alter production data via test endpoints.

## 15. Idempotency: Expectations Differ from Exactly-Once Guarantees

A consumer creates an order via HTTP `POST`; if the response is lost after the provider commits, retrying could create duplicate effects. A contract can describe:

```text
Given:
  no order with externalOrderId "000771" in tenant A

When:
  POST /orders with Idempotency-Key=K, body X

Then:
  initial request creates one order

When retry:
  POST same K and same canonical logical request X

Then:
  provider returns result/reference to same logical operation
  without creating a second order
```

### 15.1. Why Static Interactions Are Not Enough

A static mock can always return `ORD-42` for every `POST` without storing state. The consumer test sees the same ID, **which proves nothing about provider deduplication**. Even single-request provider verification does not test:

- Two requests with the same key arriving **concurrently**.
- Same key with a **different payload**.
- Different keys with the same **business reference**.
- Server crash after DB commit before sending the response.
- TTL expiration and replay policy.
- Duplicate events/outbox emissions during retries.

These properties require provider integration, concurrency, and fault-injection tests alongside CDC for error/result contracts.

### 15.2. Do Not Force Every Provider to Return the Same Status on Replay

A provider may replay the original `201` response or return `200` with the existing resource per contract. Consumers need to know the **committed behavior**, rather than treating multiple 2xx codes as bugs if allowed by the spec. However, an overly broad mock accepting "any 200 or 201" will miss semantic breaks when the client only handles 201.

### 15.3. Idempotency Does Not Replace Business Uniqueness

Two different keys with the same `externalOrderId` still require a uniqueness invariant within the tenant if the business contract demands it. CDC can verify the client handles `409 EXTERNAL_ORDER_DUPLICATE`, while the provider needs DB unique constraints and transactions under concurrency.

## 16. Pagination: Testing True Continuation Semantics

A Warehouse Client iterates through orders via cursor:

```http
GET /v1/orders?limit=2&sort=createdAt:desc,id:desc HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"ORD-43","createdAt":"2026-11-27T09:01:00Z"},
    {"id":"ORD-42","createdAt":"2026-11-27T09:00:00Z"}
  ],
  "pageInfo": {
    "hasNextPage": true,
    "nextCursor": "opaque-C1"
  }
}
```

Then:

```http
GET /v1/orders?limit=2&sort=createdAt:desc,id:desc&cursor=opaque-C1 HTTP/1.1
Authorization: Bearer <access-token>
```

```json
{
  "items":[{"id":"ORD-41","createdAt":"2026-11-27T08:59:00Z"}],
  "pageInfo":{"hasNextPage":false,"nextCursor":null}
}
```

### 16.1. Necessary Consumer-Driven Expectations

- Client passes back the exact cursor returned by the provider without inventing offsets.
- Preserves filters, sorting, and tenant scope across pages.
- Does not stop simply because `items.length < limit` when `hasNextPage=true`.
- Stops when `hasNextPage=false` or at the contract terminal condition.
- Enforces max pages/deadlines and detects cursor loops to prevent infinite loops.
- Handles `INVALID_CURSOR`/`CURSOR_EXPIRED` per the error contract.
- Does not leak sensitive tokens/cursors in logs.

### 16.2. What Does Provider Verification Need?

Provider states must seed at least three properly sorted orders, including tied timestamps when testing tie-breakers; verify initial responses, terminal cursors, and cursor-mismatch states. An overly loose matcher on `items[]` could accept "page 2 repeating page 1". For the **same dataset**, verify ID sets and ordering in cross-page integration tests.

### 16.3. Snapshots vs Live Data Are Not Schema Properties

A keyset cursor does not guarantee single-pass completeness when mutable sort keys like `updatedAt` change. CDC can capture specific snapshot/watermark expectations if the provider commits to them; otherwise, the consumer must design deduplication, checkpoints, and reconciliation. Do not assume every client needs **snapshot isolation**, nor promise it simply because a page-1 contract test passed.

## 17. Async Operations: State Contracts Used by Consumers

A consumer creates an export:

```http
POST /v1/exports HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: export-20261127
Content-Type: application/json

{"type":"orders","format":"csv"}
```

The provider may return:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-11
Content-Type: application/json

{"id":"OP-11","status":"queued"}
```

The consumer must poll status until `succeeded`, `failed`, or `cancelled` per contract; `202` only means the request was accepted for deferred processing, not that the file is ready.

### 17.1. Useful Interactions

| Provider State | Request | Expected Behavior |
| --- | --- | --- |
| Job just accepted | `GET /operations/OP-11` | `200` + `queued`. |
| Worker processing | `GET` operation | `200` + `running`, optional progress. |
| Completed with result | `GET` operation | `200` + `succeeded` + result link/ref. |
| Terminal failure | `GET` operation | `200` + `failed` + safe error code. |
| Validly cancelled | `GET` operation | `200` + `cancelled`. |
| Cancellation requested, pending | `POST` cancellation | `202` + `cancellation_requested` if supported by contract. |

### 17.2. Do Not Turn Mock Event Sequences into SLAs

A mock can return `succeeded` on the third GET. This helps test UI flows, **not prove** production operations finish within three polls. Separate timeouts, retries, backoff, and monitoring are needed; states may last longer or end in failure/cancellation.

### 17.3. Cancellation Races Cannot Be Proven by Sequential GETs

If a worker finishes at the same moment the consumer cancels, the state machine must protect valid terminal transitions. CDC testing `POST cancellation → 202` checks the interface; provider concurrency tests must verify an operation cannot become both `succeeded` and `cancelled` for the same logical operation under the model.

## 18. Message Consumer-Driven Contracts: Events Differ from Request-Response

In asynchronous integration, one service **emits a message** that another service **receives and processes**:

```json
{
  "eventId": "evt-102",
  "eventType": "order.confirmed",
  "occurredAt": "2026-11-27T09:00:00Z",
  "order": {
    "id": "ORD-42",
    "status": "confirmed"
  }
}
```

Warehouse Worker is the **message consumer**; Order Service is the **message provider/producer**. The consumer can write a contract for event shape, headers/content type, or metadata, and the provider verifies it can genuinely **produce the contracted message** in a given provider state.

### 18.1. What Does a Message Contract Check?

- Event type and payload fields used by the consumer.
- Proper data types/units; non-empty `eventId`, valid `occurredAt` format.
- `status` enum having accepted values for the scenario.
- Message metadata/headers the consumer relies on, such as event version.
- Ability to produce the event from the corresponding provider state.

### 18.2. A Message Contract Does Not Verify Delivery

Even when the provider generates schema-compliant messages, that **does not prove**:

- The broker delivers exactly once.
- Events arrive at the consumer in emission order.
- Webhook callbacks carry valid HMAC signatures in production.
- Consumers handle duplicates without issuing duplicate business effects.
- The outbox commits atomically with the DB transaction.
- Dead-letter queues, retries, and retention lose no events.

Separate event integration, replay/dedup, signature/security, and fault-injection tests are needed.

### 18.3. Assign Webhook Roles Properly

For `POST /partner-webhook`, **Order Service** initiates the HTTP callback, yet under a **message contract**, Order Service is the *producer/provider* of the event and the partner is the *consumer*. The partner may host an HTTP endpoint to receive it; do not confuse "the receiver runs an HTTP server" with the role of "API provider" across the whole CDC architecture.

## 19. Contracts for Change: Additive Fields, Enums, and Error Codes

A provider updates JSON:

```json
{
  "id": "ORD-42",
  "status": "confirmed",
  "warehouseZone": "HCM-A"
}
```

If `warehouseZone` is optional/additive and the consumer ignores unknown fields, the change is **usually compatible** with minimal CDC. Still, reconsider if strict client deserializers reject unknown fields or the field leaks sensitive data.

### 19.1. Commonly Dangerous Changes

| Change | Impact on Consumer | Can CDC Catch It? |
| --- | --- | --- |
| Removing required `status` | Client cannot decide state. | Yes, if expectations require the field. |
| Changing `status` from `confirmed` to `accepted` in a scenario | Client fails to handle new state. | Yes, with exact matchers/behavior assertions. |
| Changing `totalMinor` from integer to string | Parser/arithmetic can fail. | Yes, with strict type matchers. |
| Changing `totalMinor` units to major currency while still integer | Silent monetary errors. | Only if semantic values/rules are tested. |
| Adding an optional response field | Usually harmless. | Overly strict matchers may fail falsely. |
| Removing `409 EXTERNAL_ORDER_DUPLICATE` | Client loses its conflict branch. | Yes, if error interactions are recorded. |
| Changing default sort/pagination scheme | Can drop/duplicate records. | Only if sort and multi-page behavior are tested. |
| Increasing p99 latency from 300ms to 20s | Breaks client timeouts/budgets. | No from typical CDC; requires performance/SLO tests. |
| Changing quota policy | Client hits `429` more often. | Can check error shape, not load impact. |

### 19.2. "Consumer Does Not Require It" Is Not "Provider May Freely Delete It"

One consumer-driven contract may omit `currency` because the warehouse does not use it, whereas Payment Consumer and public OpenAPI still require `currency`. The provider must review **all relevant contracts and public commitments**, not just the largest client's pact.

### 19.3. Unknown Enum Values Are Not Always Safe

Adding `"refunded"` to the `status` enum can break generated SDKs using exhaustive switches. You can adopt an "unknown state" pattern or version/feature negotiation, but consumers must design and test it explicitly. Do not assume adding an enum member is backward-compatible like adding an optional object property.

## 20. CDC Does Not Prevent Provider Implementation Improvements

One advantage of CDC is that the provider can change DB schemas, caches, languages, or queue implementations while preserving the **observable contract**.

```text
Before:
  Order API → monolithic SQL database
After:
  Order API → order service + cache + event stream

Consumer expectation:
  GET confirmed order → 200 + id/status/items per contract
```

As long as consumer tests do not lock down SQL queries, internal class names, or unpromised ordering, the provider is free to refactor. Architectural changes can, however, introduce **eventual consistency, stale reads, or new retry behaviors**; if the consumer relies on "a successful POST is immediately visible via GET", that is an observable guarantee that must be verified or explicitly renegotiated.

### 20.1. What Consumers Should Not Control

- Which DB table names or indexes the provider uses.
- Whether a worker uses RabbitMQ, Kafka, or an in-process queue.
- Internal serialization frameworks or ORMs.
- Internal exception names or stack traces.
- Retry attempts between internal dependencies when observable results stay correct.

### 20.2. What Providers Must Still Preserve

- Committed HTTP statuses, headers, media types, and fields.
- Documented business postconditions and error semantics.
- Authorization, tenant isolation, and privacy invariants.
- Idempotency, consistency, ordering, and retention when part of the contract.
- Agreed performance/SLOs, rate limits, and compatibility policies.

## 21. Multiple Consumers, Multiple Versions: Compatibility Is a Matrix

Suppose we have:

- Warehouse Client versions `1.8` and `2.0`.
- Payment Adapter versions `3.4` and `3.5`.
- Order Service provider versions `5.2` and `5.3`.

You cannot simply say "provider version 5.3 passed contract tests" without specifying **which consumer version**, **which contract content**, and **which environment**.

| Consumer Version | Contract Revision | Provider 5.2 | Provider 5.3 |
| --- | --- | --- | --- |
| Warehouse 1.8 | `CW-18` | PASS | PASS |
| Warehouse 2.0 | `CW-20` | FAIL | PASS |
| Payment 3.4 | `CP-34` | PASS | FAIL |
| Payment 3.5 | `CP-35` | PASS | PASS |

In this illustrative matrix, provider 5.3 is **not yet safe to deploy to an environment still running Payment 3.4**, even though it passed all latest contracts. Likewise, Warehouse 2.0 cannot be deployed if the environment only has provider 5.2.

### 21.1. Consumer "Latest" Is Not the Running Set of Consumers

A mobile app can remain on user devices for months, backend workers can lag in upgrades, and B2B partners follow their own release schedules. Compatibility gates must evaluate the **versions actually running or about to communicate in the target environment**, not merely the latest main branch.

### 21.2. Consumer Version Differs from Contract Revision

A consumer may change UI without altering interactions, or change one URL/header so the contract revision differs within the same major version. Attach to each contract:

- Consumer name/identity.
- Consumer source revision/build version.
- Provider name.
- Pact/contract content hash/version.
- Branch/environment/deployment context when applicable.
- Creation/publish timestamp and verification provenance.

### 21.3. A Verification Result Applies Only to That Exact Combination

A PASS of provider `5.2` against contract `CW-18` **does not prove** provider `5.3` passes `CW-18`. A provider refactor might drop a field. Whenever releasing new code, verify relevant contracts for the new provider build or apply a clearly defined compatibility proof mechanism.

## 22. Contract Repository/Broker and Pre-Deployment Gates

A Pact-style broker stores contract versions alongside provider verification results. General flow:

```mermaid
flowchart LR
    C["Consumer CI build"] --> P["Publish pact + version"]
    P --> B["Contract Broker"]
    V["Provider CI verification"] --> B
    B --> M["Matrix verified combinations"]
    M --> G{"Deployment target compatible?"}
    G -->|Yes| D["Deploy + record deployment"]
    G -->|No or Unknown| H["Block/review/run verification"]
```

A critical pre-deploy question is:

> *"Has the version about to be deployed been verified compatible with the partner versions that will run alongside it in the target environment?"*

Systems with tooling like Pact Broker provide **deployability checks** (*can-i-deploy*) based on the verification matrix and version/deployment records. CLI/API syntax and branch/environment selectors vary across tooling versions, so this describes the **principle** rather than guaranteeing any single exact command works verbatim.

### 22.1. States to Distinguish Clearly

| Situation | Appropriate Decision |
| --- | --- |
| New provider build PASSES all relevant consumer versions | Evidence of compatibility against known contracts. |
| A consumer contract FAILS | Block deployment or require an approved exception/migration. |
| No verification result exists for the combination | **UNKNOWN**; never treat as PASS. |
| Consumer has not published a contract | Supplement/evaluate with OpenAPI/spec tests and operational data. |
| Provider state setup failed | Verification unconfirmed; fix harness and rerun. |
| Critical security bug in an old release | Consider hotfix and special migration; do not keep a vulnerability just to keep the matrix green. |

### 22.2. Record Actually Deployed Versions

If the broker knows Consumer 3.5 was built while production still runs 3.4, a compatibility gate looking only at "latest published" will make wrong decisions. Report deployments/releases accurately per environment and update them on rollbacks, canaries, or coexisting versions.

### 22.3. A Gate Is Evidence, Not Absolution

The matrix only covers published and verified interactions. It does not evaluate untested business invariants, data leaks, performance regressions, or clients outside the broker. The gate belongs alongside OpenAPI diffs, unit/integration/security tests, monitoring, and release reviews.

## 23. Branches, Ephemeral Environments, and Contract Lifecycle

A common operational mistake: a developer on an experimental branch publishes a new pact, provider main has not implemented the feature yet, and all production deployments get blocked even though the experimental contract **does not represent any running consumer**.

Distinguish clearly:

1. **Branch contract**: expectations from unreleased code.
2. **Released consumer version**: artifact ready for use.
3. **Deployed consumer version**: version actually running in the target environment.
4. **Provider candidate**: build currently being verified.
5. **Provider deployed version**: build currently serving traffic.

### 23.1. A Coordinated Pipeline

```text
Consumer PR:
  consumer tests against mock
  → publish candidate contract tagged/linked to branch + commit
  → optionally trigger provider verification on test build

Provider PR:
  verify relevant active/current consumer contracts
  → publish results for provider candidate source version

Deploy consumer:
  check candidate compatibility with provider version(s)
  in target environment → deploy → record deployment

Deploy provider:
  check compatibility with consumer versions in target environment
  → deploy → record deployment
```

Do not run provider verification only once a week and assume all mid-week consumer commits are compatible. At the same time, full-system E2E is unnecessary on every contract PR when fast, properly scoped provider verification is in place.

### 23.2. Handling Branch Renames or Merges

Establish policies for branch selection, pending/WIP pacts, retention, and promotion. A pending contract can signal that the provider does not yet support a new feature **without blocking main builds immediately**, depending on CI policy and tooling support. Once a consumer depending on that feature is ready to deploy, verified provider support is mandatory. Never use "pending" to bypass a breaking change in production.

### 23.3. Control Version Metadata Carefully

If CI tags every build as `version=latest`, the broker cannot distinguish passing combinations. Use immutable commit hashes or artifact versions, preserving source metadata and environment tags. Contract artifacts can be pruned under retention rules without deleting evidence needed by a still-running version.

## 24. Provider States in CI: Avoiding Flaky Verification

Many apparent CDC incompatibilities actually stem from **test isolation issues**:

```text
Verifier A: seed ORD-42 status=confirmed
Verifier B: seed ORD-42 status=cancelled
Verifier A: GET ORD-42 → cancelled
→ Random FAIL
```

Under parallel execution, state setup requires:

- Dedicated test namespaces/tenants or unique IDs.
- Reliable transaction rollback/reset; no leftover fixtures from prior runs.
- Fake clocks or sensible tolerances for timestamps.
- Zero reliance on test execution order.
- Per-interaction credentials/scope verification.
- Bounded waits and budgeted eventual consistency polling if the contract allows it.
- No uncontrolled shared mutable external sandbox data.
- Distinguishing state/setup failures from HTTP contract failures.

### 24.1. Why Avoid Unconditional `sleep(5000)`?

An async job may finish in 2s on a dev machine and 8s in CI. `sleep(5000)` makes tests both slow and flaky. If the contract promises eventual consistency within a deadline, poll with a **finite deadline**, interval/backoff, and clear exit condition instead of treating a fixed delay as a guarantee.

### 24.2. Seeded Data vs Real Runtime Paths

Provider tests can seed preconditions directly in the DB, but should not intentionally bypass **HTTP serialization or authorization middleware** when that is the boundary under verification. Calling an in-memory controller function and constructing a synthetic response object misses real path and header encoding.

### 24.3. Keep Business Values Deterministic

When pricing/tax logic is involved, use reproducible unit prices, currencies, rounding policies, and expected totals. For values tied to "current time", inject a test clock or time provider. Avoid random IDs or sequences in exact response matchers unless required by the contract.

## 25. CDC and Test Quality: Guarding Against Brittleness and Under-Specification

Two extremes:

**Too strict:**

```text
Body must have exact 12 keys, in exact order
Request ID is always "req-1"
createdAt is always "2026-11-27T09:00:00Z"
Error detail must match character-for-character
```

**Too loose:**

```text
HTTP response is any 2xx
Body is any object
status is any string
items is any array
```

### 25.1. An Expectations Evaluation Rubric

| Criterion | Practical Question |
| --- | --- |
| **Relevance** | Does the consumer genuinely use this field/status to make a decision? |
| **Precision** | Does the matcher catch invalid values that would break the workflow? |
| **Flexibility** | Can the provider evolve implementation/unrelated fields safely? |
| **Determinism** | Are state, clock, and data fixtures repeatable? |
| **Recoverability** | Are errors, retries, and timeouts handled appropriately? |
| **Security** | No secrets, PII, or cross-tenant data; proper auth scope? |
| **Traceability** | Can each interaction be traced to a workflow and consumer version? |
| **Maintainability** | Are there clear owners and update/deprecation policies for contracts? |
| **Coverage** | Are positive, negative, and key business states covered? |
| **Deployability** | Do provider verification results match the target co-running environment? |

### 25.2. Ask "What Would Break?"

For each expectation, ask: **if the provider returns a different value and the test still PASSES, does the consumer suffer?** If yes, the matcher is too weak. If the provider changes an unused field and the test FAILS, the matcher may be too strict.

### 25.3. Avoid Mirroring Internal Implementation Details

Consumer tests should call `getOrder()` just like real clients, without touching the provider's repository/ORM directly. Provider tests may set up state via internal fixtures, but contract assertions must observe behavior at the boundary. That preserves backend refactoring freedom.

## 26. CDC Coverage: Measure Behavioral Risk Rather Than Raw Interaction Count

A project with 2,000 redundant interactions is not necessarily safer than one with 100 well-targeted scenarios.

Build a **coverage matrix**:

| Dimension | Examples to Cover |
| --- | --- |
| Operations | GET item, POST create, conditional PATCH, GET list, cancel/async. |
| HTTP statuses | 200, 201, 202, 204, 404, 409, 412, 422, 429 per consumer needs. |
| Domain states | created, confirmed, cancelled, shipped, failed. |
| Data shape | Required/optional/null/unknown fields, empty/full arrays, Unicode. |
| Authorization | Authorized/denied/other tenant, depending on test layer. |
| Pagination | First/middle/final pages, invalid cursor, sort ties. |
| Retry/timeout | Lost response, 429/503/backoff, idempotent replay at integration layer. |
| Events | Message variants, metadata, signature/dedup in supplementary tests. |
| Versions | Active consumer releases against provider candidate. |

### 26.1. Useful Metrics

- Percentage of **relevant contract versions** verified against the provider candidate.
- Number of interaction failures by consumer and root cause.
- Field/status breaking changes caught prior to release.
- Provider verification CI runtime and flakiness rate due to state setup.
- Deployments blocked by missing verification vs genuine failures.
- Consumers/SDK versions lacking contracts or pinned to old versions.
- Production contract drift incidents and time to recover.

Never report "100% tests pass" without stating **which tests, which revisions, which environment, and what remains uncovered**.

## 27. Combining CDC with OpenAPI So Public Contracts Are Not Neglected

A two-track model:

```mermaid
flowchart TD
    S["OpenAPI public contract"] --> L["Lint + schema compatibility diff"]
    S --> D["Docs/SDK generation"]
    C["Consumer scenarios"] --> P["Publish consumer contracts"]
    P --> V["Provider verification"]
    L --> G["Release gate"]
    V --> G
    T["Security + concurrency + performance tests"] --> G
    G --> R["Release + monitoring"]
```

OpenAPI covers **broad public obligations**, whereas CDC highlights **what existing consumers actively depend on**. When the two conflict, review explicitly rather than assuming Pact always overrides OpenAPI or vice versa.

### 27.1. An Enum Change Example

Suppose the provider plans to add `"refunded"` to Order status:

- **Spec diff:** identifies the expanded enum and evaluates compatibility.
- **Consumer contracts:** Warehouse Client uses an exhaustive switch handling only created/confirmed/cancelled and may need an unknown/fallback state.
- **Provider verification:** confirms legacy states are still served properly under existing provider states.
- **New consumer tests:** test unknown enum/recovery behavior if permitted by the contract.
- **Release policy:** consider feature flags or phased rollout across consumer versions.

A CDC interaction using only `status:"confirmed"` will not automatically verify whether the consumer survives `"refunded"`; add fallback scenarios or version negotiation.

### 27.2. Adding an Optional Field Still Requires Review

Even when CDC matchers ignore unknown fields, a new field can inflate payloads, leak sensitive data, alter caching behavior, or break strict JSON deserializers. Evaluate changes across spec, schema, security, and SDK compatibility layers.

## 28. When Contract Tests FAIL: Classify and Fix at the Right Layer

| Failure | Possible Cause | Response |
| --- | --- | --- |
| Provider missing consumer-required field | Breaking implementation change or unagreed expectation. | Compare with public spec/consumer need; fix provider or migrate. |
| Consumer calls wrong path | Outdated SDK/client or URL encoding bug. | Fix consumer; check request serialization. |
| State handler failed to seed properly | Fixture/setup failure. | Fix test harness and rerun; do not blame provider code. |
| Assertion matches exact random timestamp | Brittle contract. | Relax matcher if exact timestamp is not promised. |
| Status `409` changed to `422` | Potential breaking error/recovery semantics. | Review/revert/version; do not loosen test to accept all 4xx. |
| Provider returns `200` instead of `201` | Changed creation semantics or replay policy. | Clarify contract and verify postconditions. |
| Gateway returns HTML `503` | Contract ignores edge failures. | Add fault/integration tests for consumer; review gateway policy. |
| Cursor test repeats the same page | Mock bug or provider pagination bug. | Inspect real server and continuation semantics. |
| Tenant A test reads tenant B | Severe authorization breach. | Block release/fix security; never loosen matcher. |
| Contract broker lacks result | Unknown compatibility, broken CI wiring/metadata. | Verify exact versions; never turn unknown into PASS. |

### 28.1. Never "Make It Green" by Deleting Important Assertions

If the provider stops returning `currency` that Payment Consumer uses for monetary math, removing the field from CDC just to make CI pass turns a visible failure into silent financial corruption. Treat it as a breaking change and handle migration properly.

### 28.2. A Good Failure Message Enables Recovery

Test failure output should report:

```text
Consumer: warehouse-client build 47c2
Provider candidate: order-service build b73f
Interaction: GET confirmed order
Provider state: confirmed order for tenant A
Mismatch: $.status expected "confirmed", actual "accepted"
Classification: semantic contract mismatch
Recommended next step: review state transition / consumer version
```

Never log bearer tokens, real customer data, or private DB rows in failure output. Keep example IDs synthetic.

## 29. When Is CDC Not the Best Fit?

Avoid forcing CDC where it adds little value:

- Provider and consumer belong to a single monolith deployed as one artifact where unit/component tests already cover boundaries and CDC overhead exceeds benefit.
- The consumer only calls an external API with minimal control and the provider will never consume or verify contracts; rely on API conformance/sandbox tests, backward-compatible SDK adapters, and monitoring instead.
- Consumers are unknown or there are huge numbers of anonymous public clients; OpenAPI, semantic versioning, usage telemetry, and public integration tests matter more than an incomplete set of CDCs.
- The main goal is proving **transaction invariants, load, resilience, or security**; CDC checks only part of the boundary and cannot replace specialized suites.
- Contracts change hourly during early prototyping with no independent consumers; wait for stabilization before operating broker/version gates.

CDC shines when teams deploy independently and need to know which change breaks a **specific consumer**, working best alongside **stable public contracts and business correctness testing**.

### 29.1. CDC Does Not Require a Specific Brand of Framework

An organization can use Pact, custom JSON interactions, contract fixtures, protobuf schema compatibility checks paired with provider verification, or other tools. **A framework name creates no value without the loop: consumer assertions → contract version → provider verification → rollout decision**.

### 29.2. Providers Cannot Verify Unregistered Clients

If external partners are not connected to the contract broker, the provider must still maintain public API compatibility, publish deprecations, provide sandboxes/staging and migration guides, and track endpoint/version usage in privacy-compliant ways. Treat CDC as **part of the evidence**, not an exhaustive map of ecosystem dependencies.

## 30. Contract Artifact Example: Describing Verifiable Expectations

To see the anatomy clearly, the following **JSON models an interaction contract**; it is **not a valid Pact JSON specification to upload directly to Pact Broker**. Its purpose is to make every component readable and traceable to tests:

```json
{
  "consumer": "warehouse-client",
  "consumerVersion": "2.4.1",
  "provider": "order-service",
  "interaction": {
    "description": "warehouse reads confirmed order",
    "providerState": {
      "name": "confirmed order exists for authorized tenant",
      "parameters": {
        "orderId": "ORD-42",
        "tenantFixture": "tenant-A"
      }
    },
    "request": {
      "method": "GET",
      "path": "/v1/orders/ORD-42",
      "headers": {
        "Accept": "application/json"
      }
    },
    "expectedResponse": {
      "status": 200,
      "headers": {
        "Content-Type": "application/json"
      },
      "bodyExample": {
        "id": "ORD-42",
        "status": "confirmed",
        "items": [
          {"sku": "SKU-12", "quantity": 2}
        ]
      },
      "matchingRules": {
        "$.id": "string, nonempty",
        "$.status": "exact 'confirmed'",
        "$.items": "array, min length 1",
        "$.items[*].sku": "string, nonempty",
        "$.items[*].quantity": "integer, >= 1",
        "additionalResponseProperties": "allowed"
      }
    }
  }
}
```

### 30.1. What Can This Contract Verify?

From the artifact above, a verifier can:

1. Prepare the state "confirmed order exists for tenant A".
2. Send `GET /v1/orders/ORD-42` with appropriate auth/test headers.
3. Verify `200` and `Content-Type`.
4. Parse JSON and match fields the consumer depends on.
5. Report results tied to consumer version and provider candidate.

### 30.2. The Artifact Does Not Dictate Storage Implementation

The consumer cannot require "provider must have an `orders` table with column `created_at`". It specifies observable behavior, not DB layout. The provider chooses fixtures, transactions, or test services to establish the state.

### 30.3. Matching Rules Must Use Real Library Capabilities

The string `"integer, >= 1"` above is **not a built-in matcher** in Pact or OpenAPI. When choosing a framework, translate it into matchers/validators that the framework actually supports. Some libraries only offer an integer matcher while range logic belongs in provider-side assertions or custom verifiers.

### 30.4. Impact of Content Type

If the provider switches `Content-Type` to XML, JSON body matchers lose meaning even if XML tags carry identical values. Media types are part of the wire contract and should not be ignored by automated test parsers.

## 31. Pseudocode Example: Consumer Test, Provider Verification, and CI Gate

The TypeScript example below uses an **illustrative test DSL** to show a framework-independent flow. Functions like `expectInteraction`, `verifyProvider`, and `publishVerification` are **pseudocode**, not Pact APIs guaranteed to run verbatim.

### 31.1. Consumer Interaction Test

```typescript
test("Warehouse uses confirmed status", async () => {
  await contractHarness.expectInteraction({
    provider: "order-service",
    description: "confirmed order",
    state: {
      name: "confirmed order exists for authorized tenant",
      params: { orderId: "ORD-42" }
    },
    request: {
      method: "GET",
      path: "/v1/orders/ORD-42",
      headers: {
        Accept: "application/json"
      }
    },
    response: {
      status: 200,
      body: {
        id: matchNonEmptyString("ORD-42"),
        status: matchExact("confirmed"),
        items: matchArrayWithMinimum(
          { sku: matchString("SKU-12"), quantity: matchPositiveInt(2) },
          1
        )
      }
    }
  });

  await contractHarness.withMock(async (baseUrl) => {
    const client = makeWarehouseOrdersClient(baseUrl, "test-token");
    const order = await client.getOrder("ORD-42");
    expect(order.status).toBe("confirmed");
    expect(order.items[0].sku).toBeTruthy();
  });

  await contractHarness.assertExpectedCallsReceived();
});
```

This is a **consumer test**: it validates consumer logic against a mock while producing contract data for the provider. It does not touch a real DB.

### 31.2. Provider Verification Runner

```typescript
test("Order service verifies warehouse contract", async () => {
  const providerBuild = process.env.PROVIDER_BUILD_ID;
  const contractRevision = await contractStore.fetchRelevantPact({
    consumer: "warehouse-client",
    provider: "order-service",
    environment: "staging"
  });

  const result = await contractVerifier.verifyProvider({
    target: "http://127.0.0.1:8000",
    contract: contractRevision,
    providerStateSetup: async (state) => {
      await fixtures.resetNamespace();
      if (state.name ===
          "confirmed order exists for authorized tenant") {
        await fixtures.createAuthorizedConfirmedOrder({
          id: state.params.orderId
        });
        return;
      }
      throw new Error("Unknown provider state: " + state.name);
    },
    authProvider: () => fixtures.getTenantATestBearerToken()
  });

  await contractStore.publishVerification({
    contractRevision,
    providerBuild,
    result
  });
  expect(result.success).toBe(true);
});
```

In real implementations:

- You may need to launch a test server deployment before running the verifier and manage ports/lifecycle.
- Some verifiers use different state setup URLs/callbacks or token injection hooks.
- Run provider state setup **before each interaction** and isolate/reset state cleanly.
- Manage test credentials securely; never commit them into contract files.
- `result.success` reflects only interaction verification, not full product correctness.

### 31.3. Release Gate Decision by Target Environment

```text
if no verification for selected (providerCandidate, activeConsumerVersions):
    BLOCK: UNKNOWN_COMPATIBILITY
else if any relevant contract verification fails:
    BLOCK: INCOMPATIBLE_CONTRACT
else if public API compatibility/security/integration gates fail:
    BLOCK: OTHER_RELEASE_RISK
else:
    ALLOW according to release policy
    record actual deployments after successful rollout
```

**Never mistake publishing a contract for verifying the provider.** Verification results must map to the exact provider source revision. Canary or multi-version provider rollouts must also consider which consumers hit which instance.

## 32. Case Study: Order API State Change Caught by CDC Before Release

### 32.1. Context

An e-commerce platform has three consumers:

| Consumer | Data Used | Business Action |
| --- | --- | --- |
| **Warehouse** | `Order.id`, `Order.status`, `items[].sku`. | Picks goods only when order is confirmed. |
| **Payment** | `Order.id`, `status`, `totalMinor`, `currency`. | Creates payment authorization if order is valid. |
| **Admin UI** | `status`, `createdAt`, `nextCursor`. | Displays order table and cancel actions. |

The provider wants to split `confirmed` into two new states:

```text
Old:
  created → confirmed → shipped

New:
  created → accepted → allocated → shipped
```

This may be a cleaner domain model separating "accepted" from "allocated", but if the provider swaps `confirmed` for `accepted` in `GET /orders/{id}` unannounced, the old Warehouse Client may **fail to pick orders**.

### 32.2. OpenAPI Diff Alone Can Miss It

Suppose the old spec's `status` enum already included `accepted` experimentally, yet the provider had never returned it in the "order confirmed" scenario before. An OpenAPI diff sees no new enum value. Schema tests checking only enum membership all PASS.

The Warehouse contract defines this interaction:

```text
Given "order ORD-42 confirmed for tenant A"
When  GET /v1/orders/ORD-42
Then  HTTP 200
      $.status == "confirmed"
      $.items[*].sku is a valid nonempty string
```

The provider candidate returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ORD-42",
  "status": "accepted",
  "items": [{"sku":"SKU-12","quantity":2}]
}
```

CDC verification FAILS clearly:

```text
Interaction: warehouse reads confirmed order
Provider state: confirmed order for tenant A
Mismatch: $.status
Expected exact "confirmed"
Actual "accepted"
Provider candidate: order-service@new-build
Affected consumer: warehouse-client@deployed-version
```

### 32.3. Choose a Real Solution, Do Not Delete the Test to Turn It Green

The provider and consumers have several options:

1. **Preserve the external v1 contract**, mapping internal `accepted/allocated` to `confirmed` once the old business postcondition truly holds. Be careful not to report confirmed before stock allocation if the warehouse relies on that guarantee.
2. **Deploy the updated consumer first**, teaching it to understand `accepted/allocated` with safe policies, then switch the provider when the compatibility matrix permits.
3. **Create a new version/representation** if semantics and business postconditions changed substantially; support v1 during a migration window.
4. **Feature flag by consumer capability** if needed, with observability and a removal plan—never silent divergence that cannot be debugged.

**Do not** weaken the consumer contract to `status is any string` just to pass. Doing so removes the very safeguard preventing missed or erroneous picks.

### 32.4. Another Bug CDC Misses Unless Explicitly Captured

One night later, the provider changes default order list sorting from `createdAt DESC` to `updatedAt DESC`. Admin UI starts seeing duplicate/skipped records while paginating. If CDC has only one interaction `GET /orders?page=1` matching "items array" without checking order, it **fails to detect** the breaking behavior. Add interactions with multiple tied-timestamp records and multi-page integration tests under mutation.

### 32.5. How Should Verification Results Be Reported?

Do not say "CDC proves the whole API is non-breaking". Report instead:

```text
Provider candidate: order-service@sha-NEW
Verified:
  Warehouse deployed contract: FAIL (semantic status)
  Payment deployed contract: PASS
  Admin deployed contract: PASS for current interaction set
OpenAPI compatibility diff: PASS for schema checks performed
Security/concurrency/pagination tests: separately pending or passed
Decision: BLOCK provider deployment pending Warehouse migration
```

Such a report is **actionable**, pinpointing which consumer and requirement failed rather than creating the illusion of "all green" while blockers remain.

### 32.6. Design Lesson

CDC reveals **semantic breaking changes within a specific consumer workflow**, yet catches only what consumers recorded. Providers must still uphold public contracts, domain invariants, auth/tenant isolation, pagination semantics, and backward compatibility for unregistered clients. Separating "contract expectation" from "business correctness" clarifies where each bug belongs.

## 33. Test Matrix from Consumer Expectations to Provider Runtime

| Scenario | Consumer Test/Mock | Provider Contract Verification | Additional Tests Needed |
| --- | --- | --- | --- |
| GET confirmed order | Client parses `id`/`status`/`items`. | Confirmed provider state → `200` and exact fields. | State transitions/business correctness. |
| GET cancelled order | Consumer skips picking. | Provider returns `status:"cancelled"`. | Cancellation races and side effects. |
| 404 not found | Client handles absence safely. | Absent provider state → `404` per policy. | Cross-tenant privacy. |
| Unauthorized token | Consumer handles `401`. | Can verify with test identity. | Token signature, audience, expiry, rotation. |
| Cross-tenant ID | Client exposes no state. | Provider state B accessing A → deny. | Object-level authorization, brute-force resistance. |
| POST create | Client sends body/headers properly, parses `201`. | Provider creates/reads resource in test. | Transactions, uniqueness, durability. |
| Duplicate business key | Client handles `409 + code`. | State with existing key → conflict. | Concurrent inserts and DB unique constraints. |
| Same idempotency key | Client reuses key after timeout. | Sequential replay verifiable via setup. | Races, crash-after-commit, TTL, outbox. |
| Same key, changed payload | Client handles key conflict. | Provider rejects per fingerprint policy. | Storage atomicity and key scoping. |
| 422 validation error | Client adjusts input. | Provider returns expected code/schema. | Domain validators and edge cases. |
| 412 conditional update | Client re-fetches ETag. | Provider sees stale `If-Match` → `412`. | Concurrent lost-update tests. |
| 429 rate limit | Client backs off, parses `Retry-After`. | Quota-exceeded state can be seeded. | Real quota/window/load behavior. |
| 503 overload | Client stops retrying per budget. | Provider/gateway produces error shape. | Saturation/chaos tests. |
| Network timeout | Client avoids assuming definitive failure. | Not easily tested via HTTP response interaction. | Fault proxy, commit ambiguity. |
| Page 1 and next cursor | Client reads pageInfo, fetches next page. | Provider state has enough items for continuation. | Multi-page completeness and snapshot semantics. |
| Invalid cursor | Client recovers safely. | Provider returns stable cursor error. | Token tampering, tenant binding/expiry. |
| Default ordering | Client relies on sort order. | Provider state has tied keys, sorted response. | DB query/index changes, mutable data. |
| Empty collection | Client terminates cleanly. | `200 items=[]` if promised. | Cursor/total coherence. |
| 202 async task | Client polls operation. | Provider returns operation monitor shape. | Queue durability, worker failures, cancel races. |
| Operation failed | Client handles business failure inside GET 200. | Failed state → right body error code. | Retries and finality. |
| Event message schema | Consumer deserializes event. | Provider emits message matching contract. | Broker delivery, dedup, ordering. |
| Duplicate webhook | Consumer deduplicates event ID. | Message/event structure testable. | Delivery retries, ACK loss, outbox/inbox. |
| Signed webhook | Receiver validates signature. | Producer emits metadata/body per contract. | Real HMAC, timestamp replay, key rotation. |
| Additional response field | Client ignores if permitted. | Provider satisfies required matchers. | Strict SDK parsers and privacy review. |
| Unknown enum value | Client falls back safely. | Provider can emit new state if enabled. | Release/feature flags and compatibility. |
| Unknown error code | Client retains diagnostics without blind retry. | Provider uses spec error type/code. | Gateway/SDK fallback. |
| Big integer/string ID | Client preserves leading zeros/precision. | Provider returns expected wire types. | Cross-language numeric serialization. |
| Cache/ETag | Client handles `304` and validators. | Provider includes proper headers. | Cache partitioning, `Vary`/tenant security. |
| File/stream response | Client avoids unbounded buffering. | Provider content type and body semantics. | Backpressure, truncation, checksums/ranges. |
| SDK regeneration | Client builds against new models. | Provider verifies active contract versions. | Package/API surface/dependency compatibility. |

### 33.1. Prioritize by Risk

With limited capacity, start with interactions having **high business impact and high frequency**: payment/order creation, business conflicts, authorization, same-key retries, state transitions, and synchronization pagination. Then expand coverage for corner cases, gateway errors, and performance per threats and SLOs. Never skip negative cases merely because happy paths dominate traffic.

### 33.2. "Provider Verification PASS" Must Include Fixture Context

A valid report records the provider build, contract content revision, executed state handlers, and individual pass/fail assertions. Skipping an unconfigured provider state while reporting an overall PASS leaves the result unsubstantiated.

## 34. Practice Exercises

**Exercise 1 — Definitions.** In the flow where Warehouse Client calls Order Service, which side is consumer and which is provider? Do those roles stay fixed when Order Service calls Payment API?

**Exercise 2 — CDC vs OpenAPI.** Why is a passing provider verification with Warehouse Client insufficient to safely delete every field absent from the warehouse contract?

**Exercise 3 — Mock.** A consumer test passes against a mocked `GET /orders/ORD-42`. Does that prove the production provider returns `status:"confirmed"`?

**Exercise 4 — Provider state.** Which preconditions does a GET confirmed order interaction need? Why avoid relying on an order created by another test?

**Exercise 5 — Matchers.** If Warehouse Client only picks when `status="confirmed"`, is a "`status is string`" matcher enough? Why or why not?

**Exercise 6 — IDs.** The provider generates a different order ID per test run. Must production responses always equal `id==="ORD-42"`? When is an exact match necessary?

**Exercise 7 — Error codes.** A client branches on `409 + code EXTERNAL_ORDER_DUPLICATE`. What bugs can a test asserting only `status is 4xx` miss?

**Exercise 8 — 204.** A consumer calls `response.json()` on every 2xx response. The provider replaces `200 {}` with `204`. What is the impact?

**Exercise 9 — Authorization.** A mock verifies that an `Authorization` header is present. Is that enough to say Order Service blocks tenant B from reading tenant A's orders?

**Exercise 10 — Idempotency.** A mock always returns `ORD-42` for two POSTs. Does that prove no duplicate DB inserts occur after a lost response?

**Exercise 11 — Concurrency.** Two POSTs with different idempotency keys share the same business reference and arrive nearly simultaneously. Is a single contract test enough to stop duplicates? What else is needed?

**Exercise 12 — Cursors.** A mock returns `hasNextPage:true` with a repeating `nextCursor` forever. What safeguard must the consumer implement?

**Exercise 13 — Snapshots.** A provider uses a keyset cursor and deterministic tie-breaker sort. Can it guarantee each record is processed exactly once while `updatedAt` changes continuously?

**Exercise 14 — 202.** An export API returns `202` and an operation ID. Can the consumer assume the file is finished? Which additional states should CDC test?

**Exercise 15 — Events.** A provider emits a valid `order.confirmed` event, yet the broker delivers it twice. Does a passing message contract prove the consumer will not dispatch two shipments?

**Exercise 16 — Webhook roles.** Order Service sends an HTTP POST to Warehouse's webhook endpoint. Who is the message producer/provider in the CDC message contract? Who is the consumer?

**Exercise 17 — Additive fields.** A provider adds `warehouseZone` to JSON. Why avoid asserting "response has exact N properties", and when can a new field still pose risk?

**Exercise 18 — Enums.** A provider adds `status:"refunded"`. The consumer uses an exhaustive switch over the three legacy statuses. Is adding an enum member guaranteed backward-compatible?

**Exercise 19 — Contract versions.** Provider 5.3 PASSES Warehouse 2.0 yet FAILS Payment 3.4, while production still runs Payment 3.4. Should 5.3 be deployed immediately?

**Exercise 20 — UNKNOWN.** Contract Broker has no verification result for a running consumer. Should that be treated as PASS, FAIL, or UNKNOWN? What is the next step?

**Exercise 21 — Pending branches.** An unreleased consumer branch publishes a new contract not yet supported by provider main. Should all production releases be blocked immediately? What must hold before the new consumer deploys?

**Exercise 22 — Flaky provider states.** Two verification jobs simultaneously mutate `ORD-42` in a shared DB. Why do tests fail intermittently and how do you fix it?

**Exercise 23 — False positives.** A contract matches `totalMinor` only as an integer, and the provider changes its unit from minor to major currency. Can CDC stay green? What test is needed?

**Exercise 24 — False negatives.** A consumer test exact-matches the entire JSON body, and the provider adds a valid optional field. Does test failure automatically mean a breaking change?

**Exercise 25 — SLOs.** A provider PASSES all CDCs while p99 latency degrades from 200ms to 15s. Can you conclude design quality remains acceptable? What should be checked?

**Exercise 26 — Data hygiene.** A contract fixture contains a real production access token and real customer email. Should it be published to an internal Broker? What should be done?

**Exercise 27 — CDC insufficiency for public APIs.** A provider serves many anonymous/unknown consumers that do not publish contracts. Can v1 be removed just because the Broker shows no users?

**Exercise 28 — Triage.** Provider verification fails because the state handler forgot to create tenant A, returning `404` instead of `200`. What do you conclude and where do you fix it?

<details>
<summary>Answer Hints</summary>

1. Warehouse Client is the consumer; Order Service is the provider. When Order Service calls Payment API, Order Service becomes the consumer of Payment Provider at that boundary.
2. CDC only captures recorded interactions; other consumers, public OpenAPI commitments, versioning, and de facto dependencies still matter.
3. No. It only proves consumer code interacts with the mock; real-implementation provider verification is still required.
4. Order exists, belongs to the right tenant, has status confirmed, test principal is authorized, and items are valid. Use isolated deterministic state to prevent order/race dependencies.
5. No. Strings like cancelled/accepted still match while causing the consumer to misbehave. Exact `"confirmed"` matching is needed for that scenario.
6. Usually no need to fix a random ID; check type/format and identity relationship. An exact ID may be useful in deterministic fixtures to prove the requested resource was returned.
7. It could accept 403/422 or another code causing incorrect consumer recovery. Assert exact status and stable error type/code per contract.
8. `204` has no response body; `response.json()` may throw a parse error. Handle migration/versioning and align handlers with status semantics.
9. No. Test token signatures, audience, scopes, and object/tenant authorization against the real provider; header-presence mocks are insufficient.
10. No. A mock can be stateless; DB transactions, unique constraints, idempotency records, and crash/retry tests are needed.
11. No. Key-based idempotency does not prevent distinct-key business collisions; enforce scoped DB uniqueness and run concurrent integration tests.
12. Enforce max pages/deadlines, detect cursor loops, checkpoint progress, and stop/report errors instead of spinning forever.
13. No. Mutable sort keys can shift items across the cursor; use snapshots, change feeds, or reconciliation as required.
14. No. `202` only means accepted. Check queued/running/succeeded/failed/cancelled, plus cancellation_requested if supported, along with result/error references.
15. No. Consumer event-ID deduplication, inbox/transactions, retry/order tests, and delivery monitoring are required; valid message shape does not ensure exactly-once handling.
16. Order Service is the message producer/provider; Warehouse is the message consumer, even though Warehouse hosts the HTTP callback endpoint.
17. Strict exact-shape checks break on harmless additive fields; new fields still carry risk around PII, payload size, strict SDKs, caching, or schema policies.
18. No. Exhaustive switches/enum deserializers can crash; provide fallbacks, version/feature negotiation, and tests for unknown variants.
19. No by default. Maintain compatibility with running Payment 3.4 via migration/adapter or controlled exception before deploying.
20. UNKNOWN. Run verification for that exact version pair, verify metadata and target environment; never treat missing evidence as PASS.
21. Not necessarily block every production release just for an unreleased branch. Before the new consumer deploys, the target provider version must be verified/supported per policy; manage pending/WIP states carefully.
22. Shared state collisions cause races and flakiness. Use isolated namespaces/tenants/IDs, state resets, and proper coordination.
23. Yes. Numeric type matchers ignore units; add semantic fixtures/assertions and business contract tests for money/currency.
24. Not necessarily. If the contract permits additive fields and the consumer ignores them, overly strict matchers need fixing; still review security and SDK impact.
25. No. CDC does not verify SLOs; run load/performance/deadline tests, monitor latency, and assess consumer impact.
26. No. Use fake tokens and synthetic data, revoke/rotate exposed secrets, scrub artifacts/logs, and enforce access control and retention.
27. No. Maintain public compatibility, API inventory/telemetry, deprecation notices, and migration paths. Brokers rarely capture every consumer.
28. First classify as a setup/fixture failure, not proof of provider code failure. Fix the state handler/test environment and rerun; separate setup errors from genuine contract mismatches.

</details>

## 35. Consumer-Driven Contract Testing Implementation Checklist

1. **Boundaries:** Which consumers and providers deploy independently and need compatibility protection?
2. **Real needs:** Which user/business workflow does each interaction serve rather than synthetic toy examples?
3. **Contract ownership:** Consumers author expectations, providers review/verify, and who governs the broker and releases?
4. **Source of truth:** How does CDC relate to OpenAPI/public docs and compatibility policies?
5. **Coverage:** Are happy paths, validation, business conflicts, auth, rate limits, async flows, and pagination represented?
6. **Requests:** Do method/path/query/headers/body test real wire serialization produced by the consumer?
7. **Responses:** Do status, media type, required fields, and workflow headers have suitably precise matchers?
8. **Semantic matchers:** Are business states and money/currency verified semantically rather than purely by type?
9. **Flexibility:** Can additive fields, generated IDs, and timestamps vary when unpromised?
10. **Provider state:** Is setup deterministic, isolated, and independent of execution order or production data?
11. **Verifier:** Does it run against real provider code at the tested boundary with reports linked to builds/versions?
12. **Negative cases:** Are `400/401/403/404/409/412/422/429/503` branched per contract?
13. **Security:** Are identities, tenant scoping, and zero-leakage tested beyond CDC?
14. **Idempotency:** Are same-key replay, payload mismatch, and business uniqueness tested in integration/concurrency suites?
15. **Pagination:** Are sort tie-breakers, cursors, filters, expiry, and snapshot semantics documented and tested?
16. **Async:** Is `202` distinguished from terminal outcomes, with error and cancellation states handled?
17. **Messages:** Is event shape separated from broker delivery, with duplicate, out-of-order, and dedup tests?
18. **Unknowns:** Do clients safely fall back on unknown enums/error codes without dangerous automatic retries?
19. **Version metadata:** Are contracts, source commits, consumer versions, and provider builds stored immutably?
20. **Active consumers:** Do you track versions actually running in target environments rather than only `latest`?
21. **Compatibility gate:** Are FAIL and UNKNOWN handled explicitly with no greenwashing?
22. **CI:** Are consumer mock tests, publishing, provider verification, spec diffs, and security/integration gates wired up?
23. **Flakiness:** Are provider state setups, parallel isolation, clocks, and async deadlines controlled?
24. **Data hygiene:** Are artifacts, test logs, and reports free of production tokens and PII?
25. **Changes:** When contract tests FAIL, do teams review semantics/migrations instead of deleting assertions to turn CI green?
26. **Scale:** Do PR contract tests stay fast while deeper load/fault tests run on appropriate cadences?
27. **Observability:** Are mismatches, unverified versions, consumer adoption, and production drift monitored?
28. **Public clients:** Do you avoid mistaking a handful of registered consumer contracts for all public API obligations?
29. **Governance:** Are there deprecation/sunset processes and cleanup rules for retired consumer contracts?
30. **Evidence:** Do reports state clearly what was proven, test scope, and remaining uncovered risks?

## 36. References and Conclusion

- [Pact Documentation — Consumer Driven Contract Testing](https://docs.pact.io/): Pact concepts, interactions, provider states, provider verification, Broker, and version coordination principles.
- [Pact Broker](https://docs.pact.io/pact_broker): Managing contracts, verification results, versioning, and environment deployability checks.
- [Martin Fowler — Consumer-Driven Contracts](https://martinfowler.com/articles/consumerDrivenContracts.html): Contract design philosophy driven by consumer needs and cross-team responsibility.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): Machine-readable descriptions of HTTP operations, parameters, schemas, responses, and security schemes.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12): Data types, required/optional properties, composition, and validation rules relevant when building matchers.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, status codes, media types, conditional requests, `202`, and idempotent method semantics.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): `application/problem+json` error envelope, standard members, and application extensions.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): Conditional caching, `ETag`/`Vary`, and response privacy implications.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` and `429 Too Many Requests`.
- [CloudEvents Specification](https://github.com/cloudevents/spec): Optional event metadata format for message/event integrations; **not every webhook follows CloudEvents**.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): Risks around object-level authorization, resource consumption, and secure API design.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): Authorization, validation, secrets, and error handling when integrating REST APIs.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/): Further reading on distributed communication, consistency, event delivery, and race conditions.

**Key Takeaway:** **Consumer-driven contracts** turn what consumers actually depend on into executable, versioned interactions. **Mock-based consumer tests** verify that the consumer builds requests and handles responses as expected; **provider verification** checks those expectations against the real provider implementation under prepared provider states. **Brokers and compatibility gates** tell you which versions have evidence of working together in a target environment, where **UNKNOWN is never PASS**. CDC catches documented interface breaking changes effectively, yet **does not by itself prove end-to-end security, transactions, idempotency, event delivery, pagination consistency, or performance**. To make an API a trustworthy communication contract, combine CDC with OpenAPI, integration/concurrency/security testing, and evidence-driven release practices informed by active consumers.
