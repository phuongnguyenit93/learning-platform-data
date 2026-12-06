# Security Schemes, Requirements, and Scope Descriptions in OpenAPI

## 1. Why Must an API Security Contract Describe Three Distinct Layers?

An order REST API might expose a public product catalog, require user login to view orders, and allow only internal services to run reconciliation jobs. Putting a padlock icon in Swagger UI is not enough to describe those constraints.

In **OpenAPI 3.1**, distinguish:

| Component | Where It Lives | Question It Answers |
| --- | --- | --- |
| **Security Scheme Object** | `components.securitySchemes` | **Which mechanism** does the API accept for credentials: Bearer, API key, OAuth 2.0, OpenID Connect, mTLS...? |
| **Security Requirement Object** | `security` at root or per operation | **Which schemes** does this operation require, how are they combined via **AND/OR**, and which scopes are needed? |
| **Scopes & Scope Descriptions** | Declared in `flows.*.scopes`; referenced in `security` | What **meaning and boundary** does a named permission have, and which permissions does an operation require? |

This is the **OpenAPI Contracts** chapter of the **INTEGRATION_API_REST** module: learning to build REST APIs around resources, URIs, HTTP methods and statuses, pagination/caching/idempotency, authentication/authorization, error handling, and testing with Java/Spring or equivalent technology.

**Lesson objectives:** accurately read and write `securitySchemes`, `security`, and OAuth scopes; distinguish authentication from authorization; design security requirements for public, user-facing, and machine-to-machine endpoints; implement the matching policy in Spring Security; and test so the spec never drifts from runtime.

Starter example:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
components:
  securitySchemes:
    accessToken:
      type: http
      scheme: bearer
      bearerFormat: JWT
security:
  - accessToken: []
```

The `accessToken` block **defines** a bearer token delivery mechanism; `security` **applies** that mechanism by default to operations. The `[]` after `accessToken` does not mean "public endpoint"; it is an **empty scope list** for an `http` scheme. If you want to require scopes like `orders:read` under OpenAPI semantics, declare an appropriate **OAuth 2.0 or OpenID Connect** scheme rather than putting scopes on an `http` bearer scheme.

## 2. Security Schemes: Declaring How Credentials Are Presented

### 2.1. Common Scheme Types

| `type` | Notable Properties | Use When | Safety Notes |
| --- | --- | --- | --- |
| `http` | `scheme: bearer` (optionally `bearerFormat: JWT`) | API accepts `Authorization: Bearer ...` | `bearerFormat` is a doc hint only; does not verify JWTs |
| `http` | `scheme: basic` | Legacy/special systems using HTTP Basic | HTTPS only; weigh risks of long-lived passwords |
| `apiKey` | `name`, `in: header/query/cookie` | Application-managed API keys | Prefer headers when suitable; avoid keys in URLs/queries |
| `oauth2` | `flows` with URLs and `scopes` | API uses OAuth 2.0 and scope-based permissions | Resource server must verify access tokens and scopes |
| `openIdConnect` | `openIdConnectUrl` | Uses OIDC Discovery to describe the mechanism | Never send an ID token instead of an access token to APIs |
| `mutualTLS` | mTLS scheme (OpenAPI 3.1) | Authenticates clients via TLS certificates | Requires real TLS/mTLS and trust-chain configuration |

Scheme names (`accessToken`, `ordersOAuth`, `internalMtls`) are **local reference keys** inside the document, not protocol tokens or scopes. Every reference in a Security Requirement Object must match a defined scheme name.

### 2.2. HTTP Bearer and API Key

```yaml
components:
  securitySchemes:
    bearerAccess:
      type: http
      scheme: bearer
      bearerFormat: JWT
      description: |
        Send the access token in Authorization: Bearer <token>.
        Token must be valid for issuer, audience, expiry, and API policy.
    partnerApiKey:
      type: apiKey
      in: header
      name: X-Partner-Key
      description: Partner key issued and rotated per policy.
```

Bearer travels in `Authorization: Bearer <synthetic-access-token>`; the API key in this example travels in `X-Partner-Key: <synthetic-key>`. With `apiKey`, OpenAPI uses an **empty** scope list; any key permissions must be explained and enforced separately rather than writing `partnerApiKey: [orders:read]`. Avoid putting keys in query strings because URLs easily leak into logs and browser history.

### 2.3. OAuth 2.0: Flows and Scope Catalog

Example Authorization Code flow (with PKCE per modern policy) for interactive clients acting on behalf of a user:

```yaml
components:
  securitySchemes:
    ordersOAuth:
      type: oauth2
      description: |
        Access token issued by the Authorization Server for Orders API.
        Scopes represent minimum token permissions, not order ownership.
      flows:
        authorizationCode:
          authorizationUrl: https://auth.example.test/oauth2/authorize
          tokenUrl: https://auth.example.test/oauth2/token
          scopes:
            orders:read: Read orders the subject is permitted to access.
            orders:write: Create or update orders within permitted scope.
            orders:reconcile: Request order reconciliation with dedicated operational privileges.
```

`scopes` is a **map from scope name → description**, not a `true/false` list; real permissions are granted by the Authorization Server and verified by the Resource Server.

Authorization Code describes how to **obtain a token**; browser/mobile clients need PKCE, redirect URIs, `state`, and secure token handling. The Resource Server must still verify tokens.

For machine-to-machine services, you can describe `clientCredentials`:

```yaml
components:
  securitySchemes:
    machineOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.example.test/oauth2/token
          scopes:
            inventory:read: Read inventory assigned to the service principal.
            inventory:reserve: Reserve inventory within service scope.
```

`clientCredentials` represents a **service principal**, not a buyer; do not automatically grant read access across all tenants.

Do not favor OAuth Implicit or Resource Owner Password Credentials for new designs; choose flows based on the client and Authorization Server, not Swagger UI convenience.

### 2.4. OpenID Connect and mTLS

```yaml
components:
  securitySchemes:
    companyOidc:
      type: openIdConnect
      openIdConnectUrl: https://auth.example.test/.well-known/openid-configuration
    internalMtls:
      type: mutualTLS
      description: Requires a client certificate from a trusted enterprise CA.
```

OIDC Discovery supplies metadata; the API must still verify access tokens for issuer/audience/permissions. **An ID token does not replace an access token.**

Declaring `mutualTLS` does not configure TLS, trust chains, or certificate rotation. Never trust `X-Client-Cert` from a client unless the gateway validates the certificate and strips spoofed headers.

## 3. Security Requirements: Combining Schemes with AND and OR

A Security Requirement Object is a **map from scheme name → list of required scopes**. The `security` field is an **array of objects**. Core OpenAPI rules:

- **Multiple elements in the `security` array** represent **OR** alternatives: satisfying **one** Security Requirement Object suffices.
- **Multiple schemes within the same object** represent **AND**: **all** of them must be satisfied.
- **Multiple scopes in the list of an OAuth2/OIDC scheme** must all be satisfied within that requirement.
- For non-OAuth2/OIDC schemes, the scope list must be **`[]`**; never invent fake scopes to disguise authorization.

### 3.1. One Required Mechanism

```yaml
security:
  - ordersOAuth:
      - orders:read
```

The operation requires an OAuth token with scope `orders:read`. Documentation alone does not guarantee token validity; the server must check signature/issuer/audience/expiry/scopes and resource permissions.

### 3.2. OR: Either of Two Mechanisms

```yaml
security:
  - ordersOAuth: [orders:read]
  - partnerApiKey: []
```

Meaning: accept either an **OAuth token with `orders:read`** **or** a valid **partner API key**, if API policy genuinely allows both. This is **not** "must present both a key and an OAuth token".

### 3.3. AND: Multiple Mechanisms Simultaneously

```yaml
security:
  - internalMtls: []
    machineOAuth: [inventory:reserve]
```

Meaning: requires **mTLS** **and** an OAuth token with `inventory:reserve`. Suitable for sensitive machine-to-machine endpoints when the server/gateway actually checks both, including certificate identity and token scopes.

**Common mistake:** writing `security: [{ordersOAuth: [orders:read]}, {ordersOAuth: [orders:write]}]` when both scopes are intended. That structure is **OR**: a token only needs one of the two. The right form is **a single object** with `ordersOAuth: [orders:read, orders:write]`.

## 4. Application Scope: Root, Operation, and Public Endpoints

OpenAPI allows `security` on the **OpenAPI Object (root)** and on an **Operation Object**. When an operation has its own `security` field, it **completely overrides** root security for that operation rather than merging with it.

In section 6's example, root sets `security: [{ordersOAuth: [orders:read]}]`. `GET /api/orders/{id}` inherits this requirement; `POST /api/orders` explicitly declares `orders:write` and therefore does **not automatically inherit** `orders:read`; `GET /api/catalog/products` sets `security: []` to be public.

### 4.1. `security: []` vs. `security: [{}]`

`security: []` means no security requirements for the operation, removing inherited authentication requirements.

```yaml
security:
  - {}
  - bearerAccess: []
```

This is **OR**, where `{}` permits callers **without credentials** while Bearer is optional. Useful for public content that can personalize responses when middleware supports optional auth; `security: [{}]` also permits anonymous callers.

Omitting `security` at both root and operation levels means OpenAPI states no security requirement; if the backend enforces auth, the contract is incomplete.

### 4.2. An Operation Requiring Multiple Permissions

`security: [{ordersOAuth: [orders:read, orders:reconcile]}]` requires **both scopes**, but only do this when business logic truly needs both; do not require `read` merely because the path includes `orders`.

### 4.3. Do Not Replace Security with a Schema/Parameter

Declaring `Authorization` as an ordinary `parameters` header **does not replace** Security Scheme/Requirement Objects. Use `security` so docs tools, SDKs, and tests understand the authentication contract properly.

## 5. Writing Useful Scope Descriptions for API Consumers

### 5.1. Scopes Do Not Equal "Resource Ownership"

A token with `orders:read` may only grant capability to **attempt reading** orders; which tenant owns `ord-123`, whether the caller may see it, and which fields may be disclosed still depend on **resource-level authorization**.

```text
Valid access token?
  -> Issuer, audience, signature, exp/nbf valid?
  -> Has scope orders:read?
  -> Principal/token permitted to view that tenant and specific order?
  -> Policy for hiding/returning fields by role and status?
```

A scope is a **permission claim granted to a token**, not a blanket pass for every object whose URI a client can guess. If a service only checks `orders:read` and calls `findById(id)` without checking tenant/owner, **Broken Object Level Authorization (BOLA/IDOR)** still occurs no matter how clean the OpenAPI file looks.

### 5.2. How to Write Scope Descriptions

Descriptions should state **action, resource, boundary, and exceptions**.

| Scope | Scoped Description |
| --- | --- |
| `orders:read` | Read orders belonging to the granted tenant/scope |
| `orders:write` | Create/modify permitted orders; does not grant refund rights |
| `orders:reconcile` | Reconcile assigned orders with dedicated operational privilege and audit |
| `payments:refund` | Request refunds within allocated limits |

A scope should have a **stable name** and narrow enough semantics to govern. Never silently widen `orders:read` from "read own tenant's orders" to "read every order system-wide" under the same name.

### 5.3. Scopes in OpenAPI vs. Scopes in Tokens

`security: [{ordersOAuth: [orders:read]}]` only announces the **requirement**. It does not register scopes on the Authorization Server, issue tokens, or verify JWTs. The Resource Server must validate tokens **intended for this API** and extract permissions per the provider's contract.

In Spring Security, JWT scopes from `scope` or `scp` claims are commonly mapped to `SCOPE_`-prefixed authorities by default converter settings. If a provider uses a different claim, format, or tenant separation, **configure and test the converter explicitly**. Never accept an arbitrary JWT carrying `scp=orders:read` if issuer/audience/signature are wrong.

**OIDC note:** OIDC `openid` is normally a **login/identity workflow** scope, not a permission to access order resources. With `openIdConnect` schemes, scope lists in Security Requirement Objects must match provider metadata and real policies.

### 5.4. Distinguishing Scope, Role, and Business Policy

```mermaid
flowchart TD
    A[HTTP request] --> B{Access token valid for this API?}
    B -->|No| C[401 with appropriate challenge]
    B -->|Yes| D{Has required scope?}
    D -->|No| E[403: insufficient scope]
    D -->|Yes| F{Valid tenant, owner, role, state, and limits?}
    F -->|No| G[403 or 404 per policy]
    F -->|Yes| H[Execute operation]
```

Scopes are often checked at the gateway or `SecurityFilterChain`, whereas ownership and business state are checked in the service holding authoritative data. In multi-service flows, decide which service owns authorization checks and never trust a claim self-asserted by the caller in the body.

## 6. Complete Small-API OpenAPI 3.1 Example

This example models three operation groups: **public catalog**, **user orders**, and **internal reconciliation**. The document serves as a contract foundation; `.example.test` URLs are illustrative only.

```yaml
openapi: 3.1.0
info:
  title: Order Service
  version: 1.0.0
servers:
  - url: https://api.example.test

components:
  securitySchemes:
    ordersOAuth:
      type: oauth2
      description: Access token for Order Service.
      flows:
        authorizationCode:
          authorizationUrl: https://auth.example.test/oauth2/authorize
          tokenUrl: https://auth.example.test/oauth2/token
          scopes:
            orders:read: Read orders within permitted scope.
            orders:write: Create or update orders per business rules.
        clientCredentials:
          tokenUrl: https://auth.example.test/oauth2/token
          scopes:
            orders:reconcile: Reconcile orders under granted operational privilege.
    internalMtls:
      type: mutualTLS
      description: Trusted client certificate for internal endpoints.
security:
  - ordersOAuth: [orders:read]

paths:
  /api/catalog/products:
    get:
      operationId: listCatalog
      security: [] # Public, overrides root requirement
      responses:
        '200': { description: Public product catalog }
  /api/orders/{id}:
    get:
      operationId: getOrder
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string }
      responses:
        '200': { description: Order visible to the caller }
        '401': { description: Missing/invalid credentials }
        '403': { description: Insufficient scope or authorization }
        '404': { description: Order not found or hidden }
  /api/orders:
    post:
      operationId: createOrder
      security:
        - ordersOAuth: [orders:write]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [productId, quantity]
              properties:
                productId: { type: string }
                quantity: { type: integer, minimum: 1 }
      responses:
        '201': { description: Order created }
        '401': { description: Missing/invalid credentials }
        '403': { description: Insufficient scope or business permission }
  /api/internal/orders/reconcile:
    post:
      operationId: reconcileOrders
      description: Only authorized operations services may call this endpoint.
      security:
        - internalMtls: []
          ordersOAuth: [orders:reconcile]
      responses:
        '202': { description: Reconciliation accepted }
        '403': { description: Not permitted }
```

Reading the logic accurately:

1. By default, operations require `ordersOAuth` with `orders:read`.
2. `GET /api/catalog/products` uses `security: []`, **requiring no** token.
3. `POST /api/orders` overrides with `orders:write` (does not automatically include `orders:read`).
4. `POST /api/internal/orders/reconcile` requires **mTLS AND OAuth** with `orders:reconcile`.

Even though the spec includes `mutualTLS`, this example **does not yet implement ingress mTLS or service delegation policies**. A valid spec is only the starting point; verify runtime and any direct paths bypassing the gateway.

## 7. Authentication and Authorization Errors in the HTTP Contract

With Bearer/OAuth, distinguish missing/invalid credentials from a valid token with insufficient permissions:

```http
GET /api/orders/ord-123 HTTP/1.1
Authorization: Bearer <invalid-synthetic-token>
```

Typical result for an invalid token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Valid authentication credentials are required.",
  "code": "AUTHENTICATION_REQUIRED"
}
```

A valid token lacking `orders:write` on POST can receive:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Forbidden",
  "status": 403,
  "detail": "Insufficient permission to perform this operation.",
  "code": "ACCESS_DENIED"
}
```

`WWW-Authenticate` follows Bearer Token Usage (RFC 6750); only advertise `scope` when safe. Sensitive APIs may return `404` to conceal resources under a consistent policy.

Never return access tokens, sensitive JWT claims, signature verification internals, or stack traces in bodies/headers. `bearerFormat: JWT` in OpenAPI **does not turn an unverified JWT into a trusted credential**.

## 8. Java/Spring Security: Enforce, Don't Just Describe

The configuration below illustrates **Java 17+, Spring Boot 3, and Spring Security 6** using OAuth2 Resource Server JWT Bearer tokens. It enforces the **public catalog, order read with read scope, and order create with write scope** from section 6. The mTLS reconciliation route must be configured separately and is **denied by default** in this example.

### 8.1. Resource Server Configuration

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
```

The Resource Server must configure a trusted issuer and verify signature, expiry, and issuer via the chosen mechanism. **The audience for Order Service must also be verified per the token contract**, e.g., with a custom JWT validator or configuration matching your Spring Boot version; do not treat `issuer-uri` alone as sufficient to reject tokens issued for other APIs. For opaque tokens, use introspection instead of JWT decoding per the Authorization Server contract.

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http) throws Exception {
        http
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/api/catalog/products").permitAll()
                .requestMatchers(HttpMethod.GET,
                    "/api/orders/*").hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST,
                    "/api/orders").hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Important limitations:**

- Disabling CSRF is **only appropriate when the API is purely stateless Bearer and does not rely on cookies/sessions for authentication**. If using cookies or browser-session auth, re-evaluate CSRF.
- `/api/internal/orders/reconcile` is currently `denyAll()`: implementing **mTLS AND OAuth** requires adding certificate verification at a trusted ingress/server and binding service identity **together with** scopes in runtime policy. Never add `hasAuthority("SCOPE_orders:reconcile")` alone and claim mTLS is verified.
- HTTP matchers must match **all real routes** (including versions/prefixes and generated endpoints); Spring authorization does not read `security` from OpenAPI automatically.
- Authority names like `SCOPE_orders:read` depend on converters and provider claims. Test real tokens and configs to avoid skipping scopes or accidentally accepting wrong roles.

### 8.2. Object-Level Authorization in the Service

After the filter layer, controllers/services must still check the **specific order**:

```java
package example.orders.api;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderReadController {

    private final OrderQueryService service;

    public OrderReadController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderView> get(
            @PathVariable("id") String id,
            @AuthenticationPrincipal Jwt jwt) {

        // Service derives permitted scope from trusted identity.
        // Never trust tenantId supplied by caller in body/query.
        OrderView view = service.findVisibleTo(
                jwt.getSubject(), jwt.getClaimAsString("tenant_id"), id);
        return ResponseEntity.ok(view);
    }
}

interface OrderQueryService {
    OrderView findVisibleTo(String subject, String tenantId, String orderId);
}

record OrderView(String id, String status) {}
```

`tenant_id` in this example is a **provider-specific contract claim**, not a mandatory JWT/OAuth claim. Verify the issuer and how tenants map to actual permissions; services should not rely solely on a claim value to replace all data policies.

Here, the filter checks `orders:read` while `findVisibleTo` enforces object-level authorization. Another user's resource must be denied/hidden per policy even when the token carries the read scope.

## 9. Testing Consistency Between OpenAPI and Runtime

### 9.1. Specification Verification Checklist

| Static Check (lint/contract review) | Bug Caught |
| --- | --- |
| Every name in `security` points to `components.securitySchemes` | Referencing a nonexistent scheme |
| `http`/`apiKey`/`mutualTLS` have scope list `[]` | Assigning OAuth scopes to an incompatible scheme |
| Scopes used in requirements are defined/supported by the provider | Typos or requiring unissued scopes |
| Public operations explicitly set `security: []` when root has auth | Accidentally inheriting authentication requirements |
| Operation overriding root includes **all** needed options | Accidentally dropping mTLS or a second scope |
| AND/OR uses the right list vs. object placement | Allowing either of two when both are required |
| `401`, `403`, and business error codes documented | SDKs/clients mishandling errors |
| OAuth/OIDC URLs use HTTPS and contain no secrets | Credential leaks in specs or insecure flows |

Linters only catch structural/contract issues; they **do not prove** permission checks work. Never put real API keys, client secrets, or access tokens into OpenAPI files, request examples, CI logs, or Swagger UI demos.

### 9.2. Testing Spring Security with MockMvc

The example below uses `spring-security-test`, JUnit 5, and a Spring Boot app with section 8's `SecurityFilterChain`. `jwt()` creates a **mock** security principal to verify scope/HTTP policy mappings, **without verifying real JWT signatures or audiences**.

```java
package example.orders.security;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderSecurityContractTest {

    @Autowired MockMvc mvc;

    @Test
    void noTokenIs401() throws Exception {
        mvc.perform(get("/api/orders/ord-123"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void wrongScopeIs403() throws Exception {
        mvc.perform(get("/api/orders/ord-123")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_catalog:read"))))
            .andExpect(status().isForbidden());
    }
}
```

This test assumes matching app configuration and dependencies; `jwt()` does not sign real tokens. Supplement it with tests using access tokens issued by a test Authorization Server (checking signature, `iss`, `aud`, `exp`), tenant/owner permission tests with real fixtures, and mTLS tests through real ingress/TLS termination. Also test:

- **Catalog without a token** remains accessible.
- A token with `orders:read` that **does not own** `ord-123` is still rejected.
- POST creating an order with `orders:read` but lacking `orders:write` returns `403`.
- Operations requiring **mTLS AND OAuth** fail when only one is supplied.
- Tokens from another issuer or audience are rejected even if they have the right scope.
- `WWW-Authenticate` and Problem Details for `401`/`403` never leak tokens or stack traces.

### 9.3. Testing OR and Optional Authentication

For an operation with:

```yaml
security:
  - ordersOAuth: [orders:read]
  - partnerApiKey: []
```

Test **each branch independently**: valid OAuth or valid API key succeeds; missing/invalid on both is rejected. For `security: [{}, {ordersOAuth: []}]`, anonymous callers are allowed; whether an invalid token falls back to anonymous or fails must be explicitly decided by middleware/policy.

## 10. Practice Exercise: Spotting Misplaced Security Requirements

Given an abbreviated spec:

```yaml
components:
  securitySchemes:
    bearerAccess:
      type: http
      scheme: bearer
    ordersOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.example.test/oauth2/token
          scopes:
            orders:read: Read permitted orders.
            orders:write: Write permitted orders.
security:
  - ordersOAuth: [orders:read]
paths:
  /api/catalog:
    get:
      responses:
        '200': { description: Catalog }
  /api/orders:
    post:
      security:
        - ordersOAuth: [orders:write]
        - ordersOAuth: [orders:read]
      responses:
        '201': { description: Created }
```

**Questions:** (1) Is `/api/catalog` truly public under this contract? (2) Does `POST /api/orders` currently require both scopes or either one? (3) If a valid Bearer token without OAuth scope conditions is needed, which scheme and requirement should be used? (4) Add tests for a read-only token, a write-only token, a token missing permissions, and an order belonging to another tenant.

**Answers:** (1) No; it inherits root `orders:read` and needs `security: []` on GET catalog. (2) It is currently **OR**, so either scope suffices; if both are truly required, use **one object** `ordersOAuth: [orders:read, orders:write]`. (3) Use `bearerAccess: []`, while enforcing Bearer validation at runtime and never accepting arbitrary JWTs from other issuers. (4) Test each case according to the chosen AND/OR logic, and always test object-level authorization even when scopes match.

## 11. Conclusion and Checklist

- [ ] Define each mechanism once in `components.securitySchemes`; reference exact names.
- [ ] Use **OAuth2/OIDC** schemes when requiring scopes in OpenAPI; other schemes use `[]`.
- [ ] Distinguish OR across objects in `security` array from AND within the **same object** and scope list.
- [ ] Remember operation `security` **overrides** root; use `security: []` for public and `{}` when anonymous access is genuinely an option.
- [ ] Describe scopes by operation and real boundary, separate from ownership, tenant checks, and business invariants.
- [ ] Verify tokens for issuer, audience, signature/expiry; never treat ID tokens as API access tokens.
- [ ] Distinguish `401` from `403`, include valid challenges, and never leak secrets.
- [ ] Ensure Spring Security, ingress mTLS, service authorization, and tests all match OpenAPI.

**Takeaway:** `securitySchemes` describes **mechanisms**, `security` describes **conditions to invoke an operation**, and scopes describe **permissions granted under an applicable mechanism**. OpenAPI is an inspectable contract, not an authorization engine: an endpoint is only safe when **runtime actually verifies the required schemes, scopes, and per-resource permissions**.
