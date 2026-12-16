# Contracts at the API Gateway and Forwarding Services

## Lesson objectives

In a multi-service architecture, clients rarely call each backend service directly. Requests pass through an **API gateway**, which may authenticate, route, rewrite paths, add headers, enforce rate limits, translate protocols, or aggregate data from multiple services. A gateway is therefore an integration boundary with observable behavior. A route or forwarding rule change can break clients even when all downstream services continue operating normally.

This lesson belongs to the **Practical Automated Contract Testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract** module. It focuses on contracts between clients and the gateway, contracts between the gateway and downstream services, and testing request/response transformations in Spring Cloud Gateway.

After this lesson, you will be able to:

- Identify distinct contract boundaries in a client → gateway → downstream service flow.
- Distinguish the gateway's role as provider to external clients and consumer to downstream services.
- Decide when separate Pacts are needed per hop versus when integration tests are appropriate.
- Test path routing, HTTP methods, queries, headers, bodies, authentication, and response mapping.
- Write consumer contracts and provider verification in Pact JVM for a gateway.
- Use Spring Cloud Contract to describe downstream APIs and generate stubs for testing the gateway.
- Test timeouts, downstream failures, retries, fallbacks, and correlation IDs.
- Organize Pact Broker, versions, CI, and deployment gates for the gateway and related services.

## 1. Where does the gateway sit in the contract chain?

Suppose an e-commerce system has three components:

- **Checkout Web** is a client sending requests to fetch prices.
- **Edge Gateway** is the public API gateway running on Spring Cloud Gateway.
- **Pricing Service** is an internal provider supplying pricing data.

Request flow:

~~~text
Checkout Web
    |
    | GET /api/prices/sku-42
    v
Edge Gateway
    |
    | GET /prices/sku-42
    v
Pricing Service
    |
    | JSON price response
    v
Edge Gateway
    |
    | Public JSON response
    v
Checkout Web
~~~

A gateway may forward requests nearly verbatim or perform additional work:

- Routing by path, host, method, header, or query.
- Stripping or adding path prefixes.
- Validating tokens and forwarding identity claims.
- Adding trace or correlation headers.
- Enforcing rate limits and rejecting over-quota requests.
- Transforming requests/responses or standardizing errors.
- Calling multiple downstream services and aggregating responses.
- Applying timeouts, retries, circuit breakers, or fallbacks.
- Selecting backend versions or routing by tenant, region, or rollout policy.

These behaviors sit on the request path and directly affect clients. Whenever clients rely on gateway behavior, the gateway is a **provider contract boundary**.

## 2. A gateway can be both provider and consumer simultaneously

Within the same request flow, Edge Gateway holds two roles:

1. **Provider to Checkout Web:** exposes public endpoints, response shapes, status codes, and HTTP semantics used by clients.
2. **Consumer of Pricing Service:** sends internal requests and depends on responses returned by Pricing.

This can be expressed as two Pact relationships:

~~~text
Pact relationship A:
  Consumer: checkout-web
  Provider: edge-gateway
  Contract: public API called by Checkout

Pact relationship B:
  Consumer: edge-gateway
  Provider: pricing-service
  Contract: internal API called by the gateway
~~~

The two relationships should not be merged into a single Pact. They have different consumers, providers, and expectations.

| Boundary | Consumer | Provider | What to protect |
| --- | --- | --- | --- |
| Public edge API | Checkout Web | Edge Gateway | Public endpoints and responses received by clients |
| Internal pricing API | Edge Gateway | Pricing Service | Requests sent by the gateway and responses it requires |
| Internal inventory API | Edge Gateway | Inventory Service | Stock contract if the gateway calls this service |
| Gateway integration | Gateway with downstream test doubles | Service test servers | Routing, rewrites, headers, aggregation, and error mapping |

If a gateway acts purely as a transparent reverse proxy, some data may pass through almost untouched. You do not necessarily need an internal Pact relationship for every route if the gateway adds no consumer logic of its own and downstream contracts are verified elsewhere. Decide based on **actual dependency boundaries**, not service count.

## 3. Distinguishing public contracts from internal contracts

A common design mistake is treating Pricing Service's response as Checkout's direct contract even though Checkout calls only the gateway. That couples clients to Pricing's internal schema and makes the gateway difficult to evolve.

For instance, internal Pricing returns:

~~~json
{
  "sku": "sku-42",
  "basePriceMinor": 219000,
  "discountMinor": 20000,
  "currencyCode": "VND",
  "pricingSource": "campaign-engine",
  "calculatedAt": "2026-12-12T02:30:00Z"
}
~~~

The gateway can expose a more stable public response:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

Checkout needs only the final price and currency. The gateway can migrate to a different backend later without changing the public contract.

### 3.1. Public contracts describe what clients observe

A public contract should define:

- Public paths and HTTP methods.
- Query parameters and headers clients must send.
- Authentication/authorization behavior visible to clients.
- Status codes and response bodies.
- Error formats and stable error fields.
- Optional fields, nullability, and semantics.
- Response headers meaningful to clients, such as cache control or request IDs.
- Public constraints clients need to know, such as pagination or rate-limit responses.

A public contract does not need to expose internal service names, cluster URLs, database tables, or control headers exchanged between the gateway and Pricing if clients never observe them.

### 3.2. Internal contracts describe requests the gateway actually sends

An internal contract between Edge Gateway and Pricing may define:

- Internal paths, methods, and queries.
- Service authentication or identity context.
- Headers carrying tenant, locale, or correlation IDs.
- Request bodies after gateway transformation.
- Response data types and semantics.
- Status codes handled by the gateway.
- Error bodies if the gateway inspects them for mapping or fallbacks.

An internal contract can evolve independently of the public contract as long as the gateway preserves the expected public behavior.

### 3.3. The gateway must not leak internal details unintentionally

If a gateway forwards internal responses verbatim, clients start depending on fields meant solely for service-to-service communication. When Pricing renames a field, drops metadata, or changes backends, public clients break.

An intentional facade keeps public schemas stable, exposes only data clients are authorized to see, standardizes errors and status codes, decouples backend release velocity from clients, and lets the gateway aggregate multiple services without exposing internal topology.

If passthrough is an explicit requirement, document it as part of the public contract and test precisely which headers, statuses, and bodies are allowed through.

## 4. Route design in Spring Cloud Gateway

Spring Cloud Gateway typically declares routes via properties/YAML or Java DSL. For example, the gateway accepts public path `/api/prices/**` and forwards to Pricing Service with `/api` stripped:

~~~yaml
spring:
  cloud:
    gateway:
      routes:
        - id: pricing-route
          uri: http://pricing-service:8080
          predicates:
            - Path=/api/prices/**
          filters:
            - StripPrefix=1
~~~

Request:

~~~http
GET /api/prices/sku-42 HTTP/1.1
Host: api.example.test
~~~

After `StripPrefix=1`, downstream receives:

~~~http
GET /prices/sku-42 HTTP/1.1
Host: pricing-service:8080
~~~

This is an illustrative route. Verify actual path segments, backend context paths, service discovery, TLS, and route ordering in your application.

### 4.1. Routing is observable behavior and must be tested

A misconfigured route can send requests to the wrong service, strip too many or too few path segments, fail on trailing slashes, match a broad route ahead of a specific one, bind the wrong HTTP method, drop query strings, select the wrong backend by host/header, or bypass authentication on a route.

A consumer Pact at the public boundary catches wrong responses from the gateway, yet does not always pinpoint where routing went wrong. Gateway integration tests against downstream stubs verify that requests arrive with the right path, method, query, and headers.

### 4.2. Route order and specificity

When multiple routes have overlapping predicates, order and specificity determine matching. For example:

~~~yaml
routes:
  - id: price-detail
    uri: http://pricing-service:8080
    predicates:
      - Path=/api/prices/**
      - Method=GET

  - id: generic-api
    uri: http://legacy-api:8080
    predicates:
      - Path=/api/**
~~~

If the specific route is not matched as intended, requests fall through to the generic route. Write integration tests covering both specific and fallback routes, especially whenever configuration changes during refactoring.

## 5. Testing request transformations

A gateway can alter requests before forwarding them downstream. Those transformations must be intentional and tested.

| Component | Transformation example | What to verify |
| --- | --- | --- |
| Path | `/api/prices/sku-42` → `/prices/sku-42` | Correct path without losing resource ID |
| Query | Preserve `currency=VND`, add default page size | Query not lost or corrupted |
| Header | Add `X-Correlation-Id` | Downstream receives a valid ID |
| Identity | Translate verified claims into service context | Do not trust identity headers sent directly by clients |
| Body | Transform public DTO into internal request | Correct fields and semantics |
| Host | Route to backend host | Do not expose internal host to clients |
| Method | Preserve `GET`/`POST` or map by policy | Method stays within contract |
| Content type | Normalize JSON media type | Downstream parses body properly |

### 5.1. Do not trust client-supplied identity headers

Suppose a client sends:

~~~http
X-User-Id: admin
~~~

The gateway must never forward this value as an authenticated identity if clients can set the header themselves. The gateway must validate the token or session, extract trusted claims, and construct the service identity context per policy.

Tests should prove unauthenticated requests are rejected per the public contract, forged client identity headers are ignored or stripped, authenticated requests produce the right downstream context, and tokens/secrets are neither logged nor echoed back to clients.

Public Pact contracts can test statuses and errors for unauthenticated cases. Gateway integration tests must confirm internal identity headers are constructed safely without leaking credentials.

### 5.2. Query strings and encoding

Suppose a client calls:

~~~http
GET /api/prices/sku-42?currency=VND&region=vn-south
~~~

The gateway must preserve or transform queries as contracted. Common bugs include dropping queries during path rewrites, double-encoding or decoding special characters improperly, duplicating parameters, changing encoding so downstream parses differently, or leaking internal query parameters in public responses or logs.

Contracts should check query semantics and required values. Integration tests can inspect raw downstream requests whenever encoding is a critical part of behavior.

## 6. Testing responses and error mapping

A gateway can pass downstream responses through or translate them into public responses. Define an explicit policy.

For example, Pricing returns an internal error:

~~~json
{
  "code": "PRICE_RECORD_MISSING",
  "internalMessage": "No active row for sku-42",
  "database": "pricing-primary"
}
~~~

The gateway normalizes it into a public error:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://api.example.test/problems/price-not-found",
  "title": "Price not found",
  "status": 404,
  "code": "PRICE_NOT_FOUND",
  "requestId": "req-7f21"
}
~~~

Public clients need a stable format. Database names, hostnames, and internal exceptions must never leak.

### 6.1. Status code mapping must be consistent

| Downstream outcome | Gateway behavior options | What the public contract should state |
| --- | --- | --- |
| Pricing `200` | Return success response or mapped DTO | Status and public fields |
| Pricing `400` | Return normalized validation error | Public error code/fields |
| Pricing `401`/`403` | Depends on trust boundary and auth policy | Whether client needs login or lacks permission |
| Pricing `404` | Return public not-found | No internal leakage |
| Pricing `429` | Return rate-limit response or apply gateway policy | Retry guidance/headers if provided |
| Pricing `5xx` | Return stable upstream error | Client sees temporary failure |
| Pricing timeout | Gateway produces timeout/gateway error per policy | Status and request ID |
| Pricing connection failure | Gateway returns upstream failure per policy | Stable error envelope |

Never let the gateway emit arbitrary statuses from implicit exception mapping. Specify required mappings for clients and test every case where client behavior branches.

### 6.2. Error bodies are contracts too

If Checkout reads the `code` field to show messages or decide retries, `code` must be verified in Pact. If clients need only status and request ID, avoid locking down internal debug messages.

Never use an overly broad matcher across all errors if clients distinguish not-found, validation, unauthorized, and temporary upstream failures.

## 7. Writing Pacts for the public gateway API

Checkout is the consumer; Edge Gateway is the provider. The consumer Pact describes public endpoints Checkout actually calls.

Illustrative Pact JVM DSL example:

~~~java
@Pact(consumer = "checkout-web", provider = "edge-gateway")
RequestResponsePact readsPublicPrice(PactDslWithProvider builder) {
    return builder
        .given("sku-42 has a public VND price")
        .uponReceiving("checkout requests a product price")
        .path("/api/prices/sku-42")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "sku-42")
            .numberType("priceMinor", 199000)
            .stringValue("currency", "VND"))
        .toPact();
}
~~~

This is a conceptual example; imports, Pact DSL methods, and test runners must match your project's Pact JVM version.

Consumer tests must invoke Checkout's **gateway client adapter** against the Pact-managed mock server. Never hand-craft a Pact file and treat it as proof that the client sends the right request.

### 7.1. Describe only what Checkout depends on

If Checkout does not read `pricingSource`, `calculatedAt`, or internal debug fields, omit them from the public Pact even if Pricing returns them.

If Checkout needs an exact `currency` to format money, assert that expectation. If it only needs a number for `priceMinor`, a numeric type matcher fits. Examples are illustrative values; matchers define the actual constraints.

### 7.2. Gateway provider verification

Provider verification fetches Checkout's Pact and hits the real Edge Gateway. The gateway starts in the test environment, while Pricing can be replaced with a downstream test server when the goal is verifying public behavior and route integration.

Provider state:

~~~text
"sku-42 has a public VND price"
  -> prepare downstream response for Pricing
  -> enable route pricing-route
  -> configure test authentication if interaction requires it
~~~

The verifier calls public path `/api/prices/sku-42`. Tests confirm the gateway produces the expected response. When stubbing Pricing, ensure stubs replace only downstream dependencies behind the gateway; never mock the gateway's own controllers or filters.

### 7.3. When are end-to-end tests with real Pricing needed?

Pact provider verification of the gateway with downstream stubs proves the gateway meets its public contract under controlled downstream responses. It does not prove real Pricing in production works.

Supplement with selective integration/E2E tests running the gateway alongside real Pricing for critical paths, without turning every Pact interaction into a full-landscape test. Per-boundary testing isolates failures cleanly and reduces release coupling.

## 8. Writing a separate contract between gateway and downstream service

The gateway calls Pricing over an internal API. Edge Gateway is therefore a consumer of Pricing.

Example internal request:

~~~http
GET /prices/sku-42?region=vn-south HTTP/1.1
X-Correlation-Id: req-7f21
X-Tenant-Id: tenant-demo
~~~

Internal response:

~~~json
{
  "sku": "sku-42",
  "basePriceMinor": 219000,
  "discountMinor": 20000,
  "currencyCode": "VND"
}
~~~

Internal Pact relationship:

~~~text
Consumer: edge-gateway
Provider: pricing-service
Interaction: gateway retrieves internal price details
Provider state: sku-42 has an active price in vn-south
~~~

This contract allows Pricing to refactor its implementation while preserving the API the gateway relies on. It also lets the gateway catch incompatible Pricing candidates before deployment.

### 8.1. Do not reuse the public Pact as the internal Pact

The public Pact describes what Checkout needs. The internal Pact describes what the gateway needs from Pricing. The two responses can differ in fields, statuses, authentication, and versions.

Using the public Pact to verify Pricing directly bypasses the gateway facade and risks coupling clients to backend internals.

### 8.2. Gateway consumer tests must invoke the real adapter

If the gateway uses a `PricingClient` or `WebClient` wrapper, consumer Pact tests should invoke that adapter against the Pact mock server to verify URL/path and method, query parameters, headers/service authentication, request body serialization if any, response deserialization, and error mapping.

Mocking `PricingClient` in unit tests does not verify the HTTP requests the gateway actually emits to Pricing.

## 9. Testing forwarding with a downstream test server

Per-boundary Pact tests are essential, yet gateways also perform route transformations requiring dedicated integration tests.

A test server such as WireMock or MockWebServer can receive requests from the gateway and record the final path, query string, HTTP method, headers, body, and retry count.

Example scenario:

~~~text
Given:
  pricing downstream test server is listening
  gateway route /api/prices/** is active

When:
  send GET /api/prices/sku-42?region=vn-south to gateway

Then:
  downstream receives GET /prices/sku-42?region=vn-south
  header X-Correlation-Id is present
  body has no fields outside policy
  gateway returns the defined public response
~~~

This tests both sides of the gateway in one scenario, yet does not replace the Pact relationship between the gateway and Pricing. The test server proves only that the gateway emits requests matching the test's assumptions.

### 9.1. Configuring test routes with dynamic URIs

In Spring Cloud Gateway, tests can override route URIs to point at a WireMock server running on a dynamic port. Use property overrides or test route locators to avoid fixed-port dependencies.

Never hardcode a shared port if multiple CI workers run concurrently. Ensure the test server starts before gateway routes initialize, or refresh routes as supported by the framework.

### 9.2. Test the real converters and filters in use

If the gateway uses custom filters or global filters, tests must boot the real application configuration. Unit tests calling a path-rewrite helper directly do not prove the real filter chain runs in the expected order.

Test route predicates, filters, global filters, security chains, and exception handlers together wherever they influence public behavior.

## 10. Headers, correlation IDs, and observability

Gateways are the natural place to generate or accept request IDs, trace context, and correlation metadata.

Example:

~~~http
X-Correlation-Id: req-7f21
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Rules should clarify:

- If a client sends a valid correlation ID, does the gateway preserve or normalize it?
- If a client omits it, does the gateway generate a new ID?
- Which headers are forwarded downstream?
- Which headers must be stripped because they are untrusted?
- Does the response return a request ID so clients can report errors?
- Is trace context propagated across service boundaries?

Do not put fixed trace values into exact Pact matchers if consumers do not depend on fixed values. Assert header presence or format using appropriate matchers; gateway integration tests confirm headers forward downstream.

Observability metadata should not bloat public contracts. Expose only headers clients actively use or need for diagnostics.

## 11. Authentication, authorization, and tenant context

A gateway may validate tokens before forwarding requests to services. Contracts should separate two behaviors.

**Public edge behavior:**

- Missing credentials: unauthorized response per policy.
- Invalid credentials: rejected.
- Insufficient permissions: forbidden response.
- Valid credentials: request accepted.

**Internal forwarding behavior:**

- Gateway creates or forwards trusted identity context.
- Downstream accepts identity only from authenticated sources.
- Tenant context attaches accurately to the request.
- Spoofed client headers never overwrite identity claims.
- Tokens and secrets are never logged or returned to clients.

For example, the gateway may forward:

~~~http
X-Authenticated-Subject: user-42
X-Tenant-Id: tenant-demo
X-Correlation-Id: req-7f21
~~~

These are illustrative headers, not an automatic security standard. In production systems, secure the gateway-to-service channel, restrict which sources may send internal headers, and consider token exchange or signed internal identity assertions.

### 11.1. Never publish secrets into Pacts

Pact artifacts can live long-term in the Broker. Use dummy tokens or placeholders in contracts; real credentials are supplied only at runtime via a secret manager.

Contracts can verify behavior with and without authorization without embedding production bearer tokens.

## 12. Timeouts, retries, circuit breakers, and fallbacks

A gateway adds a network hop and must define policies for slow or failing downstream services.

### 12.1. Timeouts

If Pricing fails to respond within the allowed window, the gateway can return a stable public error. Contracts define the status and error body clients expect; integration tests simulate slow downstreams to verify the gateway does not hang indefinitely.

Never assert overly tight absolute durations in Pacts, since execution time varies by environment. Test timeout policies via integration tests with appropriate tolerances.

### 12.2. Retries and idempotency

Retries help for transient failures yet cause side effects on non-idempotent requests.

- `GET` requests can usually be retried per policy if service semantics allow.
- `POST` requests creating orders or payments must never retry blindly.
- When supporting `POST` retries, require idempotency keys and downstream deduplication.
- Gateways should not retry `4xx` validation/auth errors as if they were transient failures.
- Retry counts, backoff, and total timeouts must fit within the client's deadline.

Integration tests can configure downstream stubs to return `503` first and `200` on retry to verify retry counts. For side-effecting requests, tests must confirm a single logical operation does not create duplicate transactions.

### 12.3. Circuit breakers and fallbacks

When Pricing fails repeatedly, a circuit breaker can open and the gateway can return a fallback or service-unavailable error. Fallbacks require explicit semantics:

- Can stale cached data be returned?
- If so, does the response mark it as stale?
- May stale prices be used during checkout, or only for display?
- Can clients distinguish a fallback from a live response?
- Could the fallback inadvertently mask prolonged provider outages?

Never return dummy values like `0` merely to avoid errors. If fallback behavior is part of public semantics, capture it in contracts and test trigger conditions in integration tests.

## 13. Gateway aggregating multiple services

A BFF or API gateway can call Pricing and Inventory to build one response:

~~~text
Checkout
   |
   v
Edge Gateway
   |                 |
   v                 v
Pricing Service   Inventory Service
   |                 |
   +--------+--------+
            |
            v
      Public response
~~~

Public response might be:

~~~json
{
  "sku": "sku-42",
  "price": {
    "amountMinor": 199000,
    "currency": "VND"
  },
  "availability": {
    "available": true,
    "quantityBand": "IN_STOCK"
  }
}
~~~

This introduces at least three contract concerns:

1. Checkout ↔ Edge Gateway: public aggregate response.
2. Edge Gateway ↔ Pricing: price request/response.
3. Edge Gateway ↔ Inventory: stock request/response.

Gateway integration tests verify aggregation logic, such as one downstream timing out, a response missing fields, or mismatched currencies. Per-hop Pacts protect the structures and semantics the gateway depends on; aggregation tests protect composition rules.

### 13.1. Partial failures must be defined

If Pricing succeeds while Inventory fails, the gateway might fail the entire request, return price with unknown availability, return a partial response with status fields, or fall back to cache per policy.

Never let behavior depend accidentally on future completion order or unhandled exception mapping. Public contracts should reflect what clients receive in each meaningful state.

### 13.2. Do not turn Pacts into combinatorial tests for all downstream states

With three downstreams each having multiple states, combinations explode quickly. Use Pacts to protect each individual dependency contract the gateway consumes; use targeted integration tests for orchestration and partial-failure rules.

## 14. Using Spring Cloud Contract to describe downstream APIs

Spring Cloud Contract can be used when the provider owns the contract DSL and generates tests and stub artifacts. Abbreviated Groovy contract for Pricing:

~~~groovy
Contract.make {
    description "Pricing returns the active VND price for a SKU"

    request {
        method GET()
        urlPath("/prices/sku-42") {
            queryParameters {
                parameter("region", "vn-south")
            }
        }
        headers {
            header("X-Correlation-Id", $(consumer(regex('[a-zA-Z0-9-]+')),
                                               producer('req-7f21')))
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "sku-42",
            basePriceMinor: 219000,
            discountMinor: 20000,
            currencyCode: "VND"
        )
    }
}
~~~

This illustrates DSL syntax; matcher APIs and imports can vary by Spring Cloud Contract version. In real contracts, use matcher syntax matching your release train and project setup.

From this contract, the provider generates tests verifying the Pricing implementation. Stub artifacts can publish to a Maven repository for gateway integration tests.

### 14.1. Stubs help test the gateway but do not prove the real provider

Gateway tests using Pricing stubs confirm the gateway calls the right path/query/headers, parses responses per the internal contract, maps them to public responses, and handles stubbed statuses/errors.

They do not prove Pricing's database, repository, or business logic produces those responses accurately. Provider-generated tests must run inside the Pricing project against its real implementation.

### 14.2. Avoid stub drift

Stubs must be generated from reviewed, published contract versions. Never hand-edit stubs to make gateway tests pass while the contract or provider remains unchanged.

When gateway integration tests use stub artifacts, record the exact stub version and contract version for traceability. Passing tests against an outdated stub do not prove gateway compatibility with the latest contract.

## 15. Organizing the Pact Broker for the gateway

The Pact Broker requires consistent participant names and versions.

Example:

~~~text
checkout-web
  version: C220
  branch: main

edge-gateway
  version: G310
  branch: main

pricing-service
  version: P410
  branch: main
~~~

Relationships:

~~~text
checkout-web C220 -> edge-gateway G310
edge-gateway G310 -> pricing-service P410
~~~

The gateway is both provider and consumer, yet remains one participant version for a single gateway build. The same version `G310` can accumulate verification evidence on both sides:

- Gateway provider verification against Pacts published by Checkout.
- Gateway consumer verification via Pacts the gateway publishes for Pricing.

When the gateway changes, evaluate both sets of evidence. Running only public provider verification could let the gateway return valid public responses against stubs while sending broken internal requests to real Pricing.

### 15.1. Selectors must reflect supported versions

Gateway provider verification must fetch consumer Pact versions per policy, such as deployed/released versions and the main branch. Gateway consumer verification against Pricing likewise needs relevant internal Pacts/versions.

Do not verify only the latest Pact if older clients remain deployed. Conversely, do not retain expired consumer versions indefinitely once their support lifecycle ends.

### 15.2. `can-i-deploy` for the gateway

Before deploying `G310` to staging or production, the pipeline can check:

~~~bash
pact-broker can-i-deploy \
  --pacticipant edge-gateway \
  --version G310 \
  --to-environment production
~~~

This checks compatibility of the participant version against related versions in the environment based on Broker data and policy selectors. Ensure consumer/provider verification results are published, deployment/release records match real environments, and environments are configured properly.

If the gate fails because the gateway is incompatible with Checkout or Pricing, never force a deployment record to make Broker state look valid.

## 16. CI/CD across multiple projects

A typical CI flow splits by repository.

### 16.1. Checkout Web CI

~~~text
1. Run unit tests.
2. Run Checkout consumer Pact tests against mock gateway.
3. Generate Pact artifact for checkout-web version C220.
4. Publish Pact after tests pass.
5. Trigger provider verification for edge-gateway.
~~~

### 16.2. Edge Gateway CI

~~~text
1. Build gateway version G310.
2. Run unit tests for routes/filters/helpers.
3. Run gateway consumer Pact tests against mock Pricing.
4. Publish Pact edge-gateway -> pricing-service.
5. Run provider verification for edge-gateway against Checkout Pacts.
6. Run integration tests with downstream stubs to verify routing/rewrites/headers.
7. Publish consumer and provider verification results.
8. Run can-i-deploy for target environment before deploy.
~~~

If consumer Pact tests and provider verification live in the same Maven/Gradle project, separate them via lifecycles or profiles so developers get fast local runs while CI runs the full suite.

### 16.3. Pricing Service CI

~~~text
1. Build provider version P410.
2. Run unit/repository tests.
3. Run provider verification against Pacts published by edge-gateway.
4. Run Spring Cloud Contract generated tests if used by the project.
5. Publish verification results tagged with P410.
6. Publish stub artifacts per policy if needed by the gateway.
~~~

### 16.4. Deployment order and versioning

The gateway can deploy independently of Pricing, yet each candidate must be verified against the active downstream version or intended target version.

Example workflow:

1. Pricing updates its internal response, runs provider tests, and publishes verification.
2. Edge Gateway runs consumer verification against the Pricing candidate.
3. Gateway runs public provider verification against supported Checkout Pacts.
4. Gateway candidate passes `can-i-deploy` into the environment.
5. Deploy the exact gateway artifact and configuration version.
6. Confirm rollout succeeds.
7. Record deployment for the `edge-gateway` version.
8. If Pricing also deploys, record a separate deployment for the `pricing-service` version once Pricing deployment succeeds.

Never record `pricing-service P410` merely because `edge-gateway G310` deployed. Each participant record must reflect that participant's actual artifact and deployment.

## 17. Versioning gateway routes and configuration

Route configuration can change independently of application code. If configuration deploys as a separate artifact, it needs traceability.

Options include:

- Packaging route config inside the gateway artifact so the gateway version covers both code and config.
- Attaching an immutable config revision to deployment metadata.
- Auditing revision and rollout timestamps when configuration updates dynamically.
- Running route contract/integration tests against candidate configs before promotion.

Never let gateway version `G310` run with silently altered route configuration without traceability. Pact Broker participant versions typically identify application builds; config revisions may need supplemental tracking in your deployment system to investigate live behavior accurately.

### 17.1. Route rollouts and canaries

If a new gateway route serves only a fraction of traffic, define an environment or deployment model representing that state. Test routes for traffic hitting both old and new backends while both paths coexist.

Do not treat merged route config as already live in production. Deployment records should be written only after the configuration/version is actually applied according to rollout criteria.

## 18. Diagnosing contract failures at the gateway

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Checkout Pact fails while Pricing Pact passes | Public response or gateway mapping changed | Check public Pact and response transformation |
| Gateway consumer Pact fails against Pricing | Internal path, header, body, or response changed | Check internal Pact and gateway client adapter |
| Public Pact passes yet requests hit the wrong service | Tests miss real routing or stubs misconfigured | Integration-test routes against downstream test servers |
| Downstream receives wrong path | Wrong `StripPrefix`, `RewritePath`, or context path | Assert actual path at test server |
| Query dropped after forwarding | Filter or URI builder drops query parameters | Assert query at downstream |
| `401` returned despite valid token | Security filter or identity mapping bug | Test auth chain and token claims |
| Spoofed client headers trusted downstream | Gateway fails to strip/overwrite untrusted headers | Security integration test |
| Internal `404` leaks raw errors | Exception mapping not normalized | Check public error contract |
| Gateway times out yet client sees inconsistent `500` | Inconsistent timeout/error mapping | Test timeout and status mapping |
| Retries create duplicate orders | Non-idempotent retry without deduplication | Check idempotency keys and downstream call count |
| Gateway returns stale cache unmarked | Unclear fallback semantics | Test cache/fallback contracts and metadata |
| Stub test passes yet production fails | Outdated stub artifact or behavior drift | Compare contract/stub versions and provider verification |
| New route config missing in Broker | Config version/revision untracked | Check build and deployment metadata |
| `can-i-deploy` passes yet production routing fails | Contracts do not cover route/filter behavior | Add gateway integration tests for route policy |

## 19. Design mistakes to avoid

### 19.1. Testing the gateway solely with one end-to-end test

A single test spanning client → gateway → multiple services is useful, yet when it fails it is hard to tell which contract broke. Split Pacts by boundary and keep selective E2E tests for critical paths.

### 19.2. Mocking the gateway when verifying the gateway

If provider verification targets Edge Gateway yet tests replace the gateway with a mock, tests no longer verify the gateway. Mocks should replace only downstream dependencies behind the boundary under test.

### 19.3. Treating internal responses as the default public contract

This couples clients to internal schemas and makes swapping backends harder. Use passthrough only when it is an intentional API design decision.

### 19.4. Assuming per-service tests are sufficient

Pricing Pact passing and Checkout Pact passing do not prove route `/api/prices/**` maps properly. The gateway has its own behavior requiring integration tests.

### 19.5. Reusing one participant version across multiple builds

If gateway code `G310` was verified while a new candidate route config remains untested, do not treat the two combinations as one artifact. Identify build and config revisions distinctly.

### 19.6. Retrying all errors blindly

Retrying `401`, `404`, or validation errors rarely helps. Retrying non-idempotent `POST` requests risks duplicate side effects. Retry policies must consider status, method, idempotency, and deadlines.

## 20. Hands-on exercise

You have the following system:

~~~text
checkout-web -> edge-gateway -> pricing-service
                            -> inventory-service
~~~

Checkout calls the public endpoint:

~~~http
GET /api/catalog/sku-42?region=vn-south
~~~

The gateway calls both downstream services and returns an aggregated response.

### Part A — Define contract boundaries

1. Write consumer/provider names for the public Checkout → Gateway Pact.
2. Write consumer/provider names for the internal Gateway → Pricing Pact.
3. Write consumer/provider names for the internal Gateway → Inventory Pact.
4. List the public fields Checkout actually depends on.
5. List the internal headers/queries the gateway must forward.

### Part B — Test forwarding

6. Configure the Spring Cloud Gateway route for the public path.
7. Use WireMock/MockWebServer as downstream test servers.
8. Send a request containing query `region` and a correlation ID.
9. Verify the path, method, query, and headers received by each downstream.
10. Return Pricing `404` and Inventory `200`; verify public error or partial behavior per policy.
11. Simulate Pricing timeout and Inventory timeout; verify the gateway returns stable behavior.
12. Send a request with a spoofed identity header and verify the gateway does not trust that value.

### Part C — Pact, Broker, and CI

13. Write the public Pact for Checkout → Gateway.
14. Write internal Pacts for Gateway → Pricing and Gateway → Inventory.
15. Run provider verification for Gateway using downstream stubs.
16. Run provider verification for Pricing/Inventory using Pacts from Gateway.
17. Publish Pacts and verification results with immutable participant versions.
18. Run `can-i-deploy` for the gateway candidate targeting staging.
19. Deploy the gateway candidate, verify route rollout, and record deployment after success.
20. Simulate route config drift and determine how to trace the running revision.

**Passing criteria:** clear separation of public/internal contracts; tests prove the gateway routes and transforms requests properly; provider verification runs against the real gateway at the public boundary; downstream providers verify internal Pacts; CI records accurate versions and does not substitute a single end-to-end test for every boundary.

## Summary

**An API gateway is a contract boundary whenever clients rely on its public behavior, while simultaneously acting as a consumer of downstream services.** Therefore, separate public Pacts between clients and the gateway from internal Pacts between the gateway and each downstream provider. Use provider verification to test the gateway at its public boundary, consumer verification to test requests the gateway sends downstream, and integration tests with downstream test servers to protect routing, path rewrites, headers, authentication, timeouts, retries, fallbacks, and aggregation. Combining this evidence with Pact Broker selectors, immutable versions, `can-i-deploy`, and deployment records enables independent project evolution while preserving per-hop compatibility.
