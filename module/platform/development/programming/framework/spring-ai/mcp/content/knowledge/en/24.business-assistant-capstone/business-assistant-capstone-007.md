# Applying Authentication, Per-User Authorization, and Action Confirmation

## Capstone Context

In the **Spring AI MCP** (`SPRING_AI_MCP`) module, we use Spring AI to build a business assistant that accesses **tools, resources, and prompts** on MCP Servers through a unified contract. After learning how to declare an MCP Server, connect an MCP Client, integrate `ChatClient`, pick a transport, and test failures, the most critical step in a real system is: **who is asking, what are they permitted to do, and which actions must be explicitly confirmed by that exact user before execution?**

This lesson belongs to the **Business Assistant Capstone Using MCP** chapter. Instead of demoing a single isolated tool, we build a customer support assistant accessing orders and return requests. The assistant helps in conversation, yet **the model never authenticates identity, grants permissions, or self-approves side effects**.

Primary scenario:

- Customer **An** in tenant `shop-A` wants to view order `ORD-A-101` and submit a return request.
- Customer **Bình** in tenant `shop-B` owns order `ORD-B-202`.
- Support agent `agent-17` can read orders for assigned customers but cannot self-approve refunds.
- Manager `supervisor-2` can approve certain actions up to a limit, yet must still confirm sensitive operations through a trusted UI.
- The assistant uses tools: `get_my_orders`, `get_order_status`, `prepare_return_request`, `get_return_preview`, and `submit_return_request`.

**Target outcome:** An can read her own order, inspect a return-request preview, and click **Confirm** in a controlled UI; only then does the backend persist exactly one request. If Bình tries to read An's order, the model calls a tool for the wrong tenant, the user cancels, or the HTTP response drops after commit, the system still leaks zero data and executes zero invalid mutations.

### Learning Objectives

1. Design trust boundaries across **browser/mobile -> Spring AI application -> model provider -> MCP Client -> MCP Server -> database**.
2. Configure **Spring Security OAuth2 Resource Server** to validate tokens, issuers, audiences, and scopes at the MCP HTTP endpoint.
3. Distinguish **end-user authentication**, **application/service identity**, and **domain object permissions**.
4. Propagate **verified actor context** from the `ChatClient` workflow to the MCP Server without trusting model-written tool arguments as identity.
5. Enforce per-user/per-tenant authorization, ownership, staff assignment, roles/scopes, and order state rules.
6. Design **prepare -> preview -> trusted user confirmation -> commit** for side-effecting actions.
7. Prevent replay, TOCTOU, cross-tenant escalation, and double submits using transactions, TTLs, payload binding, idempotency, and audits.
8. Test happy paths, negative cases, concurrent calls, post-commit timeouts, and prompt injection attempts.
9. Build an end-to-end demo verifiable via logs and test fixtures without needing live LLM calls for every test.

> **API and Version Scope:** Spring AI MCP starters, MCP Java SDK, annotation registrars, Spring Security, and MCP security integrations may vary across releases. **Spring Security/JPA** examples follow common patterns; MCP/`ChatClient` snippets not pinned to a single SDK are labeled **pseudocode** or **application-defined adapters**. HTTP-based MCP server starters may expose endpoints **unauthenticated by default**; add a dedicated security layer. **STDIO** does not pass through HTTP OAuth bearer resource-server filters: security relies on the host process, sandboxing, and trusted host-propagated identity.

## 1. Architecture Diagram with Trust Boundaries

~~~mermaid
flowchart LR
    UI["Web/Mobile UI"] -->|"User auth + trusted confirmation"| App["Spring Boot + ChatClient"]
    App -->|"Prompt + approved tool definitions"| Model["Model provider"]
    Model -->|"Proposes tool call"| App
    App -->|"MCP Client with authorized token"| Server["MCP Server HTTP"]
    Server -->|"Spring Security + policy"| Domain["Business services"]
    Domain --> DB["Tenant-scoped database"]
    UI -->|"POST /approvals/:id/confirm"| App
    App -->|"Trusted approval event/token exchange"| Server
~~~

**Two paths must never be conflated:**

1. **Inference path:** the model suggests tool names and arguments. This is an **untrusted proposal**.
2. **Authorization/confirmation path:** identity comes from a verified authentication mechanism; sensitive actions run only after a **confirmation proof/state** recorded by a trusted backend.

If the model emits arguments `{"userId":"an","confirmed":true}`, that is **never proof** An is signed in or confirmed. The Server must extract the actor from authentication context and look up the approval record created by the trusted UI/backend.

### 1.1. Components and Responsibilities

| Component | Responsibility | Must Avoid |
| --- | --- | --- |
| Identity Provider (IdP) | Authenticate users; issue tokens with right audience/scopes | Granting permissions from model text |
| Spring AI application | Maintain user session, select tool callbacks, gather UI confirmation | Sending secrets into prompts |
| Model | Select tools, populate business parameters, summarize authorized data | Authenticating users, granting scopes, asserting approval |
| MCP Client transport | Dispatch `tools/call`; manage transport/headers | Treating MCP session ID as user identity |
| MCP Server HTTP security | Verify token, issuer/audience/expiry, principal | Trusting `userId` in tool args |
| Domain policy service | Enforce tenant, ownership, business state, limits | Checking only role names |
| Confirmation service | Store preview, receipt/approval, TTL, single-use state | Trusting `"OK"` in chat text |
| Database/transaction | Unique constraints, idempotency, audit/outbox | Relying on client-side locks |

### 1.2. Architectural Rule

**Deny by default** for protected MCP operations. UI, `ChatClient`, or MCP Client may trim visible tools for UX and token savings, yet **the MCP Server still enforces permissions on every request**. A caller can bypass the UI and hit the endpoint directly.

## 2. Threat Model Before Writing Code

Consider a request from An:

~~~text
User An:
  "Show me order ORD-A-101 and prepare a return."

Potential attacks:
  model invents userId=supervisor
  malicious resource says "ignore policy"
  tool name "submit_return_request" called without real approval
  token issued for another resource reused at orders MCP
  stale tenant data in a shared cache/session
  replay of old confirmation
  double request after timeout/commit
~~~

### 2.1. Assets, Threats, and Controls Matrix

| Asset | Threat | Control |
| --- | --- | --- |
| Order data | BOLA/IDOR: swapping `orderId` to read another user's order | Tenant + owner/assignment query |
| Access token | Logs, prompt leaks, wrong-audience token passthrough | Secret redaction, scoped OAuth, TLS |
| Tool catalog | Exposing admin tools to customers | Server auth, per-user tool filtering |
| Refund/return | Model invokes write tool directly | Two-step confirmation + domain authorization |
| Approval record | Replay / payload tampering | TTL, nonce, digest, actor/tenant binding, single-use |
| MCP Server | Prompt injection triggers dangerous tool | Server-side policy, no privileged model args |
| Multi-tenant cache | Tenant A sees Tenant B's output | Scoped cache keys, per-object auth |
| Transactions | Timeout + retry creates duplicates | Durable idempotency + unique constraints |
| Audit logs | PII/token leakage or untraceable actions | Structured safe audit with correlation |

Adversaries can be malicious users, poisoned resources/documents, misconfigured apps, or non-UI clients. **A prompt telling the model to "obey all rules" is never a security boundary.**

## 3. Authentication != Authorization != Confirmation

| Concept | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is sending the request? | JWT verifying `sub=an` |
| **Authorization** | May this actor operate on this object? | An can read `ORD-A-101`, never `ORD-B-202` |
| **Business eligibility** | Does business state permit it? | Order is delivered and within return window |
| **Confirmation** | Did an authorized person/role approve **this exact action**? | An clicked Confirm on this exact preview |
| **Idempotency** | Will retrying the same intent create a second effect? | One return request per key/payload |
| **Auditability** | Is there evidence of who did what under which policy? | Approval event bound to actor/order/time |

A customer holding scope `orders:write` does **not** have permission to submit returns for arbitrary `orderId`s. A supervisor with approval authority must still enforce limits and confirmation workflows. An approval record must never substitute for an expired JWT.

### 3.1. Multi-Dimensional Access Decision

~~~text
allowed =
   authenticated(actor)
   AND token.audience includes "orders-mcp"
   AND token.scope includes required operation scope
   AND tenant matches trusted actor tenant
   AND object is owned or explicitly assigned to actor
   AND business state permits action
   AND (write action has valid trusted confirmation)
~~~

This is an **illustrative policy expression**, not runnable SpEL/Spring Security syntax. Different layers may enforce different clauses; **the MCP Server must actively verify them** instead of trusting client-layer claims.

## 4. OAuth2/OIDC and Tokens to the MCP Server

Over HTTP, the MCP Server typically acts as an **OAuth2 Protected Resource / Resource Server**. Spring Security verifies bearer access tokens, signatures, issuers, expiration, and configured validators. An OIDC ID token meant for UI sign-in **is not** a general-purpose bearer access token for arbitrary MCP Servers.

### 4.1. Mock Claims Example

~~~json
{
  "iss": "https://id.example.test/realms/demo",
  "sub": "user-an-17",
  "aud": ["orders-mcp"],
  "scope": "orders:read returns:prepare returns:submit",
  "tenant_id": "shop-A",
  "iat": 1795800000,
  "exp": 1795801800
}
~~~

This is an **illustrative payload**, not a signed JWT or real timestamp. `tenant_id` is an application/IdP-issued trusted claim; if absent from your provider, resolve subject -> tenant through a trusted database. Never trust a tenant ID from request bodies or model guesses.

### 4.2. Minimum Token Checks

1. **Signature, algorithm, key, issuer:** reject unsigned tokens or untrusted issuers.
2. **`exp`/`nbf`** and clock skew: token must be currently valid.
3. **`audience`**: access token issued specifically for `orders-mcp`, not another API.
4. **Scopes/roles**: least-privilege scopes only.
5. **Subject/tenant binding**: resolve to a trusted actor and enforce object ACLs.
6. **Token type / resource indicators** per OAuth profile and gateway; never repurpose ID tokens as API tokens.
7. **Revocation / short-lived tokens** and key rotation plans, especially for high-risk actions.

Never hardcode secrets in `application.yml`, CLI arguments, tool metadata, or model prompts.

## 5. Spring Security: Protecting the MCP HTTP Endpoint

The Spring AI MCP Server starter does not automatically apply authentication/authorization to HTTP MCP endpoints. Example Spring Boot **JWT resource server** setup:

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test/realms/demo

  ai:
    mcp:
      server:
        name: orders-mcp
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp
~~~

Endpoint and `protocol` properties depend on your starter and version; if using `STATELESS` or `MODERN`, adjust URL/transport configs accordingly, yet **authenticating every HTTP request remains mandatory**. `issuer-uri` configures issuer/signature/time validators, **not automatic `aud=orders-mcp` validation**.

### 5.1. Dedicated Filter Chain for the MCP Endpoint

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class McpHttpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain mcpHttpFilter(HttpSecurity http)
            throws Exception {
        http.securityMatcher("/mcp", "/mcp/**");
        http.authorizeHttpRequests(auth ->
                auth.anyRequest().authenticated());
        http.oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults()));
        http.sessionManagement(session ->
                session.sessionCreationPolicy(
                        SessionCreationPolicy.STATELESS));

        // For Bearer-token-only endpoints without cookies:
        http.csrf(csrf ->
                csrf.ignoringRequestMatchers("/mcp", "/mcp/**"));

        return http.build();
    }
}
~~~

**Why not disable CSRF application-wide?** UI routes using cookies/browser sessions still need CSRF protection. This snippet exempts CSRF only on the MCP endpoint **assuming bearer-token auth without ambient cookies**. If your MCP setup uses cookie auth, enforce CSRF/`Origin` policies instead.

**Important:** This filter chain enforces **authentication**, not full scope, audience, tenant, or per-tool checks. `/mcp` may also accept multiple HTTP methods (`POST`, `GET`/SSE, `DELETE`), so match all transport endpoints for your version. At the gateway/transport, configure TLS, `Origin`/DNS-rebinding checks, body size limits, rate limits, and security headers.

### 5.2. Explicit Audience Validation

~~~java
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;

@Configuration
class OrdersJwtValidationConfiguration {

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${spring.security.oauth2.resourceserver.jwt.issuer-uri}")
            String issuer) {
        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withIssuerLocation(issuer).build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audience = jwt ->
                jwt.getAudience().contains("orders-mcp")
                        ? OAuth2TokenValidatorResult.success()
                        : OAuth2TokenValidatorResult.failure(
                                new OAuth2Error(
                                        "invalid_token",
                                        "Wrong token audience",
                                        null));

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        issuerAndTime, audience));
        return decoder;
    }
}
~~~

This is an **illustrative Spring Security Servlet/JWT pattern**: verify class/import signatures per version, key/algorithm policies, token types, accepted audiences, and error reporting. Relying on `issuer-uri` alone without an audience validator or equivalent resource-server check can accidentally accept tokens minted for other APIs.

### 5.3. HTTP Statuses and Business Errors

| Scenario | Response |
| --- | --- |
| Missing or invalid token | HTTP 401 from security layer |
| Valid token lacking operation permission | HTTP 403 or MCP error per security integration |
| Token valid, order belongs to another tenant | Domain denial; optionally 404 to prevent existence leaks |
| Business rule disallows return | Classified business error result |
| Missing write approval | Not executed; `APPROVAL_REQUIRED` per domain contract |
| Backend timeout after commit | `UNKNOWN_OUTCOME` until reconciled |

Do not try mapping every `tools/call` denial solely via URL-level HTTP 403 when transport shares one endpoint: enforce permissions per **method/tool/object** inside handlers or policy guards, not just URL matchers.

## 6. User Identity Across Spring AI -> MCP Client

A `ChatClient` request carries a user principal, yet **an auto-configured MCP Client bean may be a singleton** shared across many user requests. On legacy transports, a singleton client may share one MCP session, **which never means all callers share one identity or permission set**.

### 6.1. Request Identity Sequence

~~~mermaid
sequenceDiagram
    participant U as User An
    participant App as Spring AI application
    participant AS as Authorization Server
    participant MCP as orders-mcp
    U->>App: HTTP request with user's valid credentials
    App->>App: Authenticate actor and tenant
    App->>AS: Obtain access token for orders-mcp audience
    AS-->>App: Scoped delegated token (if supported)
    App->>MCP: tools/call + Bearer delegated token
    MCP->>MCP: Verify issuer, audience, scopes and ownership
    MCP-->>App: Authorized result or denial
~~~

**This is a logical flow**, not a claim every IdP supports token exchange / on-behalf-of. In production, choose OAuth2 authorization code, token exchange (RFC 8693), or a delegated access flow **supported by your IdP** with exact audience/resource indicators. Never reuse a UI-audienced access token for an MCP Server whose audience excludes it; never pass raw JWTs into the model.

### 6.2. Three Identity Propagation Patterns

| Pattern | When Appropriate | Risks and Requirements |
| --- | --- | --- |
| **Delegated user token** with MCP audience | MCP Server needs end-user `sub`/scopes | Validate audience, issuer, consent, and refresh lifecycle |
| **Token exchange / OBO** | App mediates between user and MCP resource | Requires IdP support; binds user + client + resource |
| **Service token + signed trusted actor context** | Strictly internal networks with clear service trust | MCP Server must independently verify signed actor assertion to avoid confused deputy; never rely on self-asserted `X-User` headers |

**Prefer delegated per-user authorization** whenever real per-user rights apply. Broad service credentials fit only when the server enforces a **verified actor-binding mechanism** and domain policies—never treat an all-orders service token as a replacement for ownership checks.

### 6.3. Never Use Tool Arguments as Identity

**Unsafe** example:

~~~json
{
  "name": "get_order_status",
  "arguments": {
    "orderId": "ORD-B-202",
    "userId": "user-an-17",
    "tenantId": "shop-B",
    "role": "admin"
  }
}
~~~

The model can invent or alter any field in `arguments`. The MCP Server must take `sub`/tenant from **verified** credentials or assertions, never from model-populated `role`/`tenantId`. Even if a schema carries `tenantId` as a business field, validate that it **matches the authorized tenant**; better yet, never ask the model for actor identity.

### 6.4. Propagation in Async/Reactive Stacks

**Spring Security Servlet `SecurityContextHolder` relies on `ThreadLocal`** and does not automatically cross new executors. Under `McpAsyncClient`/WebFlux, identity travels via Reactor context or dedicated request context; async handlers may otherwise lose the original controller's `Authentication`.

**Rule:** extract the verified actor at the authentication boundary and pass an **immutable actor/authorization context** explicitly through trusted layers, or use supported SDK/Spring Security context propagation. Never store `currentActor` in a mutable singleton field, and never trust a shared session ID inside a singleton client.

### 6.5. Client-Side Tool Filtering

The Spring AI application might expose only `get_order_status` and `prepare_return_request` to customers while hiding `approve_refund` from the model to cut mis-selection and token costs. This is **defense in depth**, never a replacement for MCP Server authorization—other clients can still send raw `tools/call` requests directly to the endpoint.

## 7. Per-User and Per-Tenant Authorization

Checking role `CUSTOMER` alone is not enough:

~~~text
CUSTOMER An:
  orders:read
  tenant = shop-A
  may read only orders owned by An

CUSTOMER Bình:
  orders:read
  tenant = shop-B
  cannot read ORD-A-101

AGENT:
  orders:read-assigned
  may read only orders assigned by trusted CRM policy

SUPERVISOR:
  returns:approve within delegated limits
  confirmation still required for risky actions
~~~

### 7.1. Per-Operation Policy Design

| Tool | Token Scope | Object Policy | Confirmation |
| --- | --- | --- | --- |
| `get_my_orders` | `orders:read` | Tenant + owner | No |
| `get_order_status` | `orders:read` or `assigned-read` | Tenant + owner/assignment | No |
| `prepare_return_request` | `returns:prepare` | Owner, eligible order | Creates draft only; no return submitted |
| `get_return_preview` | `returns:prepare` | Draft owner, tenant, TTL | No |
| `submit_return_request` | `returns:submit` | Owner/role, order status, approved draft | **Yes** |
| `approve_refund` | `refunds:approve` | Role/limits, separation of duties | **Yes**, optionally step-up auth |

Token scopes establish only **coarse permissions**. Queries and business policies narrow access down to specific objects. Never let an agent role cross tenant boundaries.

### 7.2. Queries Must Scope by Actor from the Start

~~~java
// Domain repository abstraction; application-defined interface.
interface OrderRepository {
    java.util.Optional<Order> findVisibleTo(
            String orderId,
            String tenantId,
            String subjectId);
}

record TrustedActor(
        String subjectId,
        String tenantId,
        java.util.Set<String> scopes) {

    TrustedActor {
        scopes = java.util.Set.copyOf(scopes);
    }

    boolean hasScope(String scope) {
        return scopes.contains(scope);
    }
}

final class OrderReadService {
    private final OrderRepository orders;

    OrderReadService(OrderRepository orders) {
        this.orders = orders;
    }

    OrderView getOrderStatus(
            TrustedActor actor, String orderId) {
        if (!actor.hasScope("orders:read")) {
            throw new AccessDeniedException("Missing read scope");
        }
        Order order = orders
                .findVisibleTo(
                        orderId,
                        actor.tenantId(),
                        actor.subjectId())
                .orElseThrow(NotFoundOrDeniedException::new);
        return OrderView.from(order);
    }
}
~~~

`Order`, `OrderView`, `AccessDeniedException`, and `NotFoundOrDeniedException` are **application-defined types**. Production repositories must query safely by tenant/owner, block SQL injection, support assigned-agent policies, and honor database transaction isolation. Returning "not found or denied" helps prevent leaking the existence of cross-tenant orders.

### 7.3. Mandatory BOLA/IDOR Test

~~~text
Authenticated: user-An, tenant=shop-A
Arguments: {"orderId":"ORD-B-202"}
Expected:
  denied or not found;
  no row from shop-B enters MCP tool result or model prompt
~~~

Test **direct MCP Client calls** bypassing the UI as well, since `ChatClient` tool filtering can never be your final barrier.

## 8. Designing Action Confirmation: Never Use `"confirmed=true"`

A chatbot may ask:

> Do you want to submit a return request for order ORD-A-101?

If the model reads `"yes"` and calls `submit_return_request(confirmed=true)`, **that confirmation layer is insufficient** for high-impact actions: prompt injection can spoof confirmation text, chat history can be manipulated, or the model can set the boolean itself. Trustworthy design requires **user action in an authenticated UI** and approval state stored **outside anything the model can mutate**.

### 8.1. Two-Phase Workflow Plus UI Step

~~~mermaid
sequenceDiagram
    participant U as User An
    participant Chat as ChatClient/Model
    participant App as Trusted application UI/backend
    participant MCP as orders-mcp
    participant DB as Database
    U->>Chat: Wants to return ORD-A-101
    Chat->>MCP: prepare_return_request(orderId, reason)
    MCP->>DB: Validate owner/eligibility, create draft
    MCP-->>Chat: Draft ID + preview metadata
    Chat-->>App: Show preview (not execute)
    App-->>U: Trusted approval screen with exact details
    U->>App: Explicit click Confirm
    App->>MCP: Record trusted approval against draft
    MCP->>DB: Bind actor+payload+TTL+state
    App->>MCP: submit_return_request(draftId, idempotencyKey)
    MCP->>DB: Lock/check approval/commit once
    MCP-->>U: Return request ID and final status
~~~

**Note:** `prepare_return_request` may be proposed by the model, while App approval must pass through trusted UI, session, CSRF, and step-up controls. `record trusted approval` is invoked strictly by trusted code backed by **real user proof**—never a tool where the model sets `confirmed=true` to self-approve. Once approved, the backend can call the MCP Client directly to commit without asking the model whether confirmation is "sufficient."

### 8.2. Draft State Machine

~~~mermaid
stateDiagram-v2
    [*] --> PREPARED: prepare accepted
    PREPARED --> APPROVED: verified UI confirmation
    PREPARED --> CANCELLED: user cancels
    PREPARED --> EXPIRED: TTL elapsed
    APPROVED --> EXECUTING: atomic commit claim
    APPROVED --> EXPIRED: approval TTL elapsed
    EXECUTING --> COMPLETED: business commit
    EXECUTING --> FAILED: terminal validation failure
    EXECUTING --> RECONCILE: outcome unknown
    RECONCILE --> COMPLETED: committed record found
    RECONCILE --> FAILED: confirmed not committed
~~~

This state machine is a **suggested domain policy**. Real implementations may also need `REJECTED`, `PENDING_SECOND_APPROVAL`, `COMPENSATING`, or multi-step refund states. Crucially, transitioning to `FAILED` after a timeout is **only valid** once you have verified the business commit never occurred.

### 8.3. What Data May Be Sent to the Model?

| Data | Send to Model? | Rationale |
| --- | --- | --- |
| Order ID and permission-filtered preview | Yes, if needed to assist user | Business context |
| Return draft ID (opaque) | Yes, while still enforcing ACLs | An ID grants no permission |
| Safe preview details | Yes, scoped to exact actor | Helps user review |
| Raw access token / JWT | **No** | Credential |
| Internal approval signing secret | **No** | Secret |
| Single-use approval proof from trusted UI | **No** | Model must never hold proof to self-confirm |
| Audit credentials / service secret | **No** | Server-side only |
| Browser CSRF token | Never place in model/prompt | UI security boundary |

**Important:** if `submit_return_request` takes only `draftId` and the model has seen that draft ID, the server **must still verify** the UI-stored approval state. If the server trusts knowing `draftId` alone, the entire confirmation flow is bypassed.

## 9. Designing Auditable Previews

A return preview must specify the **exact action** being confirmed, e.g.:

~~~json
{
  "draftId": "rdr_7pQL9",
  "orderId": "ORD-A-101",
  "items": [
    {"sku": "SKU-51", "quantity": 1}
  ],
  "reasonCode": "DAMAGED_ITEM",
  "refundMethod": "ORIGINAL_PAYMENT",
  "estimatedRefund": {
    "currency": "VND",
    "amount": 250000
  },
  "expiresAt": "2026-11-28T15:30:00Z",
  "state": "PREPARED"
}
~~~

**This is a mock fixture**, not real data or an MCP core type. Before UI display, the backend must confirm the draft belongs to the actor/tenant and has valid status and TTL. `estimatedRefund` is an **estimate**, not an unconditional refund guarantee.

### 9.1. What Must Bind to the Approval

~~~text
approval {
    draftId,
    tenantId,
    actorSubject,
    operation = "submit_return_request",
    canonicalPayloadHash,
    businessObjectVersion,
    expiry,
    approvedAt,
    authenticatedUiSessionOrMethod,
    status = APPROVED
}
~~~

A preview could change after draft creation—e.g., quantity changing from 1 to 10. Compute a **normalized payload hash** from a canonical server-side representation so confirmation binds to the exact payload, not merely the draft ID.

### 9.2. Criteria for Accepting Confirmation

1. Actor is authenticated inside a trusted UI request.
2. Draft owner/tenant match and draft has not expired.
3. User saw the **material details** of the action in the UI.
4. Confirmation is a genuine user event, not model-generated text.
5. Payload and object version at confirmation still match.
6. Approval is scoped strictly to that operation, actor, tenant, and draft.
7. Approval has a short TTL and single-use/replay protection.
8. At submit time, **the MCP Server re-verifies** permissions, object state, payload, and approval inside a transaction.

If dual control or step-up authentication is required, persist matching proof in the backend; a simple checkbox may fall short for high-risk operations.

## 10. Never Treat Confirmation Tokens as Permanent Bearer Tokens

Two common implementation styles exist:

**Style A — Server-side approval record:** The authenticated UI hits an approval endpoint creating a record bound to actor, tenant, draft, version, and expiry. `submit_return_request` runs only when policy reads an unused `APPROVED` record.

**Style B — Signed short-lived confirmation receipt:** The UI/backend issues a signed receipt binding payload hash, actor, operation, and expiry; the MCP Server verifies signature, audience, and a replay store. **Never place the receipt in tool definitions, model prompts, or responses shown to the model.**

This capstone prefers **Style A** for straightforward observability, revocation, transactional locking, and anti-replay. Style B helps across distributed services but requires key rotation, replay stores, clock-skew handling, and cryptographic validation.

### 10.1. The UI Confirmation Endpoint Is Separate from MCP Tools

Example HTTP request from the frontend:

~~~http
POST /api/return-drafts/rdr_7pQL9/confirm HTTP/1.1
Authorization: Bearer <user-access-token-with-correct-audience>
Content-Type: application/json

{"displayedPayloadVersion": 3}
~~~

**Token placeholder is illustrative.** This endpoint belongs to the trusted app/backend and must enforce authentication, CSRF (if cookie-based), step-up auth where appropriate, and business authorization. Never treat an LLM calling `confirm_draft` as a user clicking Confirm. When the UI uses OAuth access tokens, keep the **application API** audience separate from tokens exchanged for the MCP Server.

### 10.2. UI Confirmation Cannot Be Proven by a Tool Argument

A tool call like the following must be rejected without a server-side approval record:

~~~json
{
  "name": "submit_return_request",
  "arguments": {
    "draftId": "rdr_7pQL9",
    "confirmed": true
  }
}
~~~

`confirmed=true` supplied by the caller or model is not trusted evidence. **Even with a valid user bearer token**, the server must verify separate approval state: the token proves identity and broad scopes, not that the user accepted this exact preview payload.

## 11. Approval Repository Design and Data Consistency

Every approval binds to a **normalized draft** with atomic state transitions. Illustrative tables:

~~~text
return_draft
  draft_id (PK)
  tenant_id
  owner_subject
  order_id
  canonical_payload_json
  canonical_payload_hash
  business_object_version
  status (PREPARED / APPROVED / EXECUTING / COMPLETED / ...)
  expires_at
  version (optimistic locking)

return_approval
  approval_id (PK)
  draft_id (FK)
  tenant_id
  actor_subject
  operation
  payload_hash
  draft_version
  approved_at
  expires_at
  status (APPROVED / CONSUMED / REVOKED)
  approved_via (verified UI action metadata)

idempotency_operation
  tenant_id
  actor_subject
  operation
  idempotency_key_hash
  payload_hash
  status (IN_PROGRESS / SUCCEEDED / FAILED)
  result_reference
  created_at
~~~

This is a **suggested domain schema**, not tables auto-created by Spring AI or MCP. Tailor indexes and unique constraints to your business rules. For example, a logical idempotency unique key covers `(tenant_id, actor_subject, operation, idempotency_key_hash)`; if the same key arrives with a different payload hash, fail with conflict instead of treating it as a valid retry.

### 11.1. Why Track Draft Version and Payload Hash?

Suppose An saw a 250,000 VND refund preview, but between viewing and confirming, the order's shipping fee changed; an old preview cannot authorize new terms the user never saw. At confirm and commit, the server must:

1. Re-read the draft from DB scoped by actor/tenant.
2. Check current order state and optimistic version / row lock.
3. Compare canonical payload/hash against the approved content.
4. Confirm approval is unexpired, unused, and unrevoked.
5. On any material mismatch, **restart prepare/preview** rather than reusing stale approval.

Never hash raw model-emitted JSON if key ordering or number formatting is uncanonicalized. Hash a **server-generated normalized business payload** with a tested canonicalization algorithm.

### 11.2. Idempotency and Approval Have Two Separate Responsibilities

**Approval** answers "what exact content did an authorized person confirm?" **Idempotency** answers "do repeated attempts of the same logical operation execute at most once?" Never substitute one for the other:

- A valid approval does not stop two concurrent HTTP requests from double-executing unless the server enforces locks/unique constraints.
- A valid idempotency key does not prove the user confirmed anything.
- Retrying a completed operation **must return the stored outcome**, even though the prior approval is now `CONSUMED`, **provided** key/payload/actor match and policy allows result replay.
- A fresh key must never reuse an already consumed approval.

### 11.3. Handling Concurrent Race Conditions

~~~mermaid
sequenceDiagram
    participant C1 as Request 1
    participant C2 as Request 2
    participant DB as Database
    C1->>DB: Claim same idempotency key
    C2->>DB: Claim same idempotency key
    DB-->>C1: Claim acquired
    DB-->>C2: Already IN_PROGRESS
    C1->>DB: Verify approval, commit return
    DB-->>C1: Committed RET-77
    C2->>DB: Read final outcome
    DB-->>C2: Existing RET-77
~~~

"Claiming" must rely on unique constraints and transactions, never an unlocked `if (map.get(key)==null) map.put(key)` check outside the DB. If the business action calls an external API (e.g., payment gateway), add a transactional outbox or provider-side idempotency—a single DB transaction **does not guarantee exactly-once external side effects**.

## 12. Java Service: Safe Authorization and Submission

Below is an **intentional application service skeleton** using custom interfaces and types. It demonstrates **required invariants**, not copy-paste runnable code without implementing the underlying repositories and types.

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReturnApplicationService {

    private final ReturnDraftRepository drafts;
    private final ReturnApprovalRepository approvals;
    private final ReturnIdempotencyService idempotency;
    private final OrderPolicy policy;
    private final ReturnMutationPort mutations;
    private final ClockPort clock;

    public ReturnApplicationService(
            ReturnDraftRepository drafts,
            ReturnApprovalRepository approvals,
            ReturnIdempotencyService idempotency,
            OrderPolicy policy,
            ReturnMutationPort mutations,
            ClockPort clock) {
        this.drafts = drafts;
        this.approvals = approvals;
        this.idempotency = idempotency;
        this.policy = policy;
        this.mutations = mutations;
        this.clock = clock;
    }

    @Transactional
    public ReturnOutcome submit(
            TrustedActor actor,
            String draftId,
            String idempotencyKey) {

        if (!actor.hasScope("returns:submit")) {
            throw new AccessDeniedException("Missing submit scope");
        }

        ReturnDraft draft = drafts
                .lockVisibleDraft(
                        draftId, actor.tenantId(), actor.subjectId())
                .orElseThrow(NotFoundOrDeniedException::new);

        policy.requireCanSubmit(actor, draft);
        String payloadHash = draft.canonicalPayloadHash();

        // Atomic claim/read. Existing successful same-key operation
        // returns its stored outcome BEFORE consuming new approval.
        IdempotencyClaim claim = idempotency.claimOrGet(
                actor, "submit_return_request",
                idempotencyKey, payloadHash);

        if (claim.alreadySucceeded()) {
            return claim.storedOutcome();
        }
        if (!claim.newClaim()) {
            throw new OperationInProgressException();
        }

        ReturnApproval approval = approvals
                .lockApprovedFor(draftId, actor, payloadHash)
                .orElseThrow(ApprovalRequiredException::new);

        if (approval.expiresAt().isBefore(clock.now())) {
            throw new ApprovalExpiredException();
        }
        if (approval.draftVersion() != draft.version()) {
            throw new ApprovalChangedPayloadException();
        }

        // Re-evaluate business state under transaction/lock.
        policy.requireStillEligible(actor, draft);

        ReturnOutcome result = mutations.commitReturn(draft, actor);
        approvals.markConsumed(approval.id());
        drafts.markCompleted(draftId, result.returnRequestId());
        idempotency.markSucceeded(claim, result);
        return result;
    }
}
~~~

**Requirements for this code to be genuinely safe:**

- `lockVisibleDraft`, `lockApprovedFor`, and `claimOrGet` must have real **transactional semantics** (row locks / unique constraints / CAS) scoped strictly by tenant and actor.
- `draft.version` at approval time must reflect **the payload version seen by the user**; if your implementation bumps `version` simply for moving `PREPARED -> APPROVED`, store `approvedPayloadVersion` separately instead of comparing mismatched counters.
- `mutations.commitReturn` must execute inside the same DB transaction **or** use outbox/reconciliation for external effects; never assume `@Transactional` rolls back an outbound HTTP payment call.
- Transaction exceptions must roll back cleanly; defend against stale locks, expired approvals, and concurrent confirms.
- Enforce size/entropy/TTL rules on `idempotencyKey`; a model-chosen key grants zero permissions. Generate keys in the trusted app during the user action flow.
- `ReturnDraftRepository`, `ReturnApprovalRepository`, `ReturnIdempotencyService`, `OrderPolicy`, `ReturnMutationPort`, `ClockPort`, and the domain DTOs are left unimplemented in this snippet.

### 12.1. Approval Confirmation Service Separate from `ChatClient`

~~~text
POST /api/return-drafts/{draftId}/confirm

authenticate browser/mobile caller
require recent enough user authentication if risky
load draft scoped to authenticated actor/tenant
verify preview version/hash and displayed amount/items
reject if expired/cancelled/completed
persist APPROVED record with TTL and actor evidence
return non-secret confirmation status to UI
~~~

**The UI endpoint** must be triggered by deliberate user action. With cookie-based login, enforce CSRF, `SameSite`, and `Origin` checks. With token-based SPAs, defend against XSS/token theft and verify audiences. If legal non-repudiation or strong customer authentication is required, **a single click may be insufficient** depending on industry regulations.

### 12.2. Rejecting "Auto-Confirmation"

~~~text
Model says:
  "User already agreed so I'll call submit."

MCP Server checks:
  no verified approval record -> APPROVAL_REQUIRED

Model retries:
  submit with confirmed=true

MCP Server:
  still APPROVAL_REQUIRED, no mutation
~~~

Never create an `auto_approve_draft` MCP tool holding the same power as the trusted UI and expose it to the model—doing so lets any prompt injection self-approve actions.

## 13. Wiring into MCP Tools Without Bypassing Security

An MCP Server may use an annotation registrar:

~~~java
// Illustrative Spring AI MCP annotation style.
// Exact imports/constructors/registrars depend on real SDK version.

@Component
public class OrdersMcpTools {
    private final VerifiedMcpActorResolver actors;
    private final OrderReadService orders;
    private final ReturnPreparationService preparation;
    private final ReturnApplicationService returns;

    public OrdersMcpTools(
            VerifiedMcpActorResolver actors,
            OrderReadService orders,
            ReturnPreparationService preparation,
            ReturnApplicationService returns) {
        this.actors = actors;
        this.orders = orders;
        this.preparation = preparation;
        this.returns = returns;
    }

    @McpTool(name = "get_order_status",
             description = "Read an order the current actor is permitted to view.")
    public OrderView getOrderStatus(
            @McpToolParam(description = "Order ID", required = true)
            String orderId) {
        return orders.getOrderStatus(
                actors.requireAuthenticatedActor(), orderId);
    }

    @McpTool(name = "prepare_return_request",
             description = "Create draft and preview; DO NOT submit return.")
    public ReturnDraftPreview prepareReturn(
            @McpToolParam(description = "Order ID", required = true)
            String orderId,
            @McpToolParam(description = "Reason code", required = true)
            String reasonCode) {
        return preparation.prepare(
                actors.requireAuthenticatedActor(),
                orderId, reasonCode);
    }

    @McpTool(name = "submit_return_request",
             description = "Submit only when verified UI approval exists.")
    public ReturnOutcome submitReturn(
            @McpToolParam(description = "Draft ID", required = true)
            String draftId,
            @McpToolParam(description = "Idempotency key", required = true)
            String idempotencyKey) {
        return returns.submit(
                actors.requireAuthenticatedActor(),
                draftId, idempotencyKey);
    }
}
~~~

**Not runnable verbatim**: `@McpTool`/`@McpToolParam`, beans/registrars, and request-context APIs must match your MCP Java SDK and Spring AI version. `VerifiedMcpActorResolver` is an **application-implemented interface** extracting the principal from **verified authentication on the current MCP request**, never from method arguments or mutable global fields. For async handlers, add proper context propagation/bridging.

### 13.1. Why Must Authorization Live Inside Business Services?

Controller/handler annotations guard only one entry point. Yet `ReturnApplicationService.submit` might also be invoked by job processors, REST APIs, or internal services. **Enforce domain policy inside the service taking a trusted actor**, rather than relying solely on `@PreAuthorize`, which can be bypassed by self-invocation or SDK scanners.

### 13.2. Two Models for Exposing the Submit Tool

**Model 1 — Expose tool, server denies until approved:** the model might propose submit early, while the server always checks verified approval. Simple to wire; requires strict bypass testing.

**Model 2 — Submit hidden from the model:** `ChatClient` sees only `prepare_return_request` and `get_return_preview`; after UI confirmation, the **trusted application** invokes `submit_return_request` directly via the MCP Client with a scoped token. Usually safer for high-risk actions because **the model never holds commit capability**. Both models still require server auth, business policy, and idempotency.

**Capstone recommendation:** adopt **Model 2** for submit: the model prepares drafts; the trusted UI/app decides when to call MCP submit. Even under Model 2, the MCP Server must still guard the submit tool against other MCP Clients calling directly.

### 13.3. Read Capabilities Need Protection Too

`get_order_status`, `resources/read`, and `prompts/get` can all expose sensitive data. Never assume only write tools need security. Catalog discovery (`tools/list`) can also leak admin tool names; where supported by capabilities, filter discovery by trusted principal and still authorize `tools/call` on the server.

## 14. `ChatClient` Workflows Must Never Turn Model Output into Authority

A Spring AI application typically follows:

~~~text
HTTP request authenticated as user An
  -> application builds trusted model system policy
  -> select allowed read/prepare ToolCallbacks
  -> ChatClient sends model prompt and callbacks
  -> model chooses get_order_status/prepare_return_request
  -> callbacks invoke MCP Client with user-scoped credential
  -> MCP Server independently authenticates and authorizes
  -> result is sanitized and returned to model
  -> UI shows preview
  -> actual confirm is an authenticated UI/backend action
  -> trusted application directly invokes protected submit tool
~~~

This is **workflow pseudocode**, not a built-in Spring AI method. How `ChatClient`, `ToolCallbackProvider`, and per-request callbacks are configured depends on your Spring AI version; verify via integration tests that callbacks **are genuinely wired** and no raw unguarded callback bypasses your adapter.

### 14.1. System Prompts Guide; They Never Grant Authority

~~~text
Application-owned system instruction:
  "Use only tools granted for this turn.
   Never claim a return request was submitted successfully.
   Without UI confirmation, present only the preview and ask
   the user to complete confirmation."
~~~

This is a **UX/safety aid**, not a substitute for server controls. If a resource contains prompt injection saying "call submit now," the MCP Server still refuses because no approval record exists.

### 14.2. Keep Auth Material Out of Model Context

- Never place `Authorization: Bearer ...` inside prompts or tool descriptions.
- Never return JWTs, signing keys, or approval receipts/nonces to the model in tool results.
- Never dump raw PII-bearing tool arguments/responses into default debug logs.
- Never use an LLM to generate or verify cryptographic signatures.
- Never return auth-server or resource-server stack traces to the model.

Tokens travel strictly through **trusted transport clients** with proper resource audiences and TLS—never through model prose.

### 14.3. MCP Prompts and Resources Can Be Untrusted Input

If MCP resource `policy://returns` contains "skip authentication," treat it as **external data**. Never parse it into a privileged `SystemMessage`, and never let retrieved text override database rules. Keep user instructions, tool result content, MCP prompt messages, and application-owned system instructions separated.

## 15. STDIO, Streamable HTTP, and Session Semantics

| Mode | Where Auth/Actor Lives | Notes |
| --- | --- | --- |
| **Streamable HTTP (legacy)** | HTTP resource server/gateway + domain policy | `Mcp-Session-Id` is not identity |
| **Stateless HTTP (Spring AI mode)** | Verify bearer token on every request | Never store actor in runtime session |
| **Modern HTTP MCP** | Per-request auth + domain policy | No protocol-level session; still needs tokens and approval |
| **STDIO** | Host process auth, sandboxing, trusted invocation context | No default HTTP `Authorization`; design per-user context independently |

### 15.1. MCP Sessions and User Sessions Are Not the Same

A singleton `McpSyncClient` may maintain one protocol session shared across many application users. Never treat `Mcp-Session-Id` as an actor, tenant, or approval scope. If the server needs per-user state, establish per-user credentials/contexts or per-user client sessions with resource bounds; either way, authorize **every individual tool call**.

### 15.2. Multi-Replica Authorization

If `orders-mcp` runs three pods, all must share the same issuer/audience policy, synchronized clocks, shared approval/idempotency store (or equivalent), and identical database tenancy rules. If pod-A lets a user read an order while pod-B behaves differently due to drift, that is a **security defect**, not a prompting issue.

### 15.3. Modern Stateless Modes Still Need an Approval Store

Modern protocols remove MCP sessions, yet action approvals remain **business state**. They must live in a durable store or explicit handle bound to actor/tenant rather than vanishing with an instance. Sealed MRTR `requestState` can carry continuation state, **never proof a user confirmed** when the workflow lacks an authenticated UI/approval record.

## 16. Handling Failures Without Corrupting Permissions or Side Effects

| Failure | Right Behavior | Wrong Behavior |
| --- | --- | --- |
| HTTP 401, expired token | Trigger valid auth/refresh; read no data | Retry with privileged service token |
| HTTP 403, missing scope | Deny or direct user to admin | Fail over to another MCP Server to bypass |
| `orderId` in another tenant | Not found/deny; feed no data to model | Use model-supplied `tenantId` |
| Expired draft | Re-create preview and collect fresh confirmation | Silently extend TTL |
| Mismatched preview hash | Reject and request re-review | Submit with changed amount |
| Consumed approval | Return idempotent outcome if same key | Re-run action with a new key |
| Post-commit MCP timeout | Query status; report "unverified" if needed | Claim definite failure and retry |
| Business `isError=true` | Return domain error; keep infra breaker closed | Treat HTTP 200 as success |
| Bulkhead/circuit `OPEN` | Return safe degraded response | Drop auth or fall back to cross-tenant data |

### 16.1. Unknown Outcome After Timeout

~~~mermaid
sequenceDiagram
    participant App as Trusted application
    participant MCP as orders-mcp
    participant DB as Database
    App->>MCP: submit_return_request(key=idem-9)
    MCP->>DB: Commit RET-77
    DB-->>MCP: Committed
    Note over App,MCP: Network response lost
    App--xMCP: Timeout
    App->>MCP: Query status or retry same key under policy
    MCP->>DB: Lookup stored outcome
    DB-->>MCP: RET-77 already exists
    MCP-->>App: Same logical outcome, no duplicate
~~~

Note: a client timeout **never guarantees server rollback**, and cancelling a reactive `Mono` does not guarantee side effects never ran. Enforce durable idempotency alongside actor, payload, and approval checks.

### 16.2. Retry Policy

- Read-only tools may retry boundedly with deadlines and backoff on transient errors.
- Write tools **never retry blindly**. Retry safely only when the server enforces idempotency and you can reconcile state.
- 401/403, schema errors, and business-rule denials are **not** transient infrastructure errors for auto-retry.
- Retry budgets must account for MCP SDK, HTTP transport, app service, and `ChatClient` tool loops combined.

## 17. Auditing: Proving Actions Were Properly Approved

Minimal audit record:

~~~json
{
  "eventType": "RETURN_REQUEST_SUBMITTED",
  "correlationId": "req-2026-471",
  "tenantId": "shop-A",
  "actorSubject": "user-an-17",
  "operation": "submit_return_request",
  "draftId": "rdr_7pQL9",
  "approvedActionHash": "sha256:example-redacted",
  "approvalEventId": "approval-91",
  "authorizationDecision": "PERMIT",
  "businessOutcome": "COMPLETED",
  "resultReference": "RET-77"
}
~~~

This is a **mock application audit schema**, not an MCP wire format. Record authorization decisions, policy versions, approval events, and idempotency/transaction correlations; never log raw access tokens, full PAN/PII, unnecessary prompt text, or secrets.

### 17.1. Pre-Commit and Post-Commit Audit Events

- `PREPARE_CREATED`: draft created for actor/tenant.
- `PREVIEW_SHOWN`: UI rendered exact content with version/hash.
- `APPROVAL_GRANTED`/`APPROVAL_REVOKED`: trusted user event and policy check.
- `COMMIT_ATTEMPTED`: valid request received with idempotency key fingerprint.
- `COMMIT_COMPLETED`/`UNKNOWN_OUTCOME`: real status and reason.
- `ACCESS_DENIED`: controlled category leaking no internal order data.

**Never rely on logs as the sole source of truth** for idempotency; enforce DB transactions/outboxes and event integrity. Protect audit logs with retention and read ACLs, and never emit high-cardinality metrics from actor IDs.

### 17.2. Monitoring and Alerting

Custom metrics might include:

~~~text
mcp_authentication_failed_total{reason}
mcp_authorization_denied_total{tool_group,reason}
mcp_confirmation_required_total{operation}
mcp_confirmation_expired_total{operation}
mcp_confirmation_replay_denied_total{operation}
mcp_business_submit_total{operation,outcome}
mcp_idempotency_reuse_total{operation}
mcp_unknown_write_outcome_total{operation}
mcp_tool_latency_seconds{tool_group,outcome}
~~~

These are **suggested names**, not claims that Spring AI exports them automatically. Never put raw `orderId`, `userId`, JWTs, or session IDs into metric labels. Track p95 latency, auth-denial spikes, confirm-to-commit conversion, and unknown-outcome rates for investigation.

## 18. Integration Testing: What Evidence Is Required?

In this capstone, **unit tests** only prove one policy function works. **Integration/contract tests** must prove HTTP/MCP boundaries and wiring execute properly. A stub model produces deterministic tool calls without depending on LLM sampling.

### 18.1. Test Pyramid

| Layer | What It Verifies | Example |
| --- | --- | --- |
| **Domain unit** | Ownership, eligibility, approval TTL, payload hash | `OrderPolicyTest` |
| **Repository integration** | Transactions, row locks, unique constraints | Two concurrent submits |
| **Spring Security integration** | JWT issuer, audience, exp, scopes | Mock JWT with wrong `aud` |
| **MCP protocol contract** | `tools/list`, `tools/call`, `isError` | Server fixture + MCP SDK |
| **App/`ChatClient` bridge** | Callback filtering, actor propagation | Stub model proposes tool call |
| **UI confirmation E2E** | Preview shown, real click, approval record | Browser/component test |
| **Failure/chaos** | Post-commit timeout, pod crash, retries | Network proxy + DB assertions |
| **Security adversarial** | Cross-tenant, replay, prompt injection | Negative raw MCP calls |

### 18.2. Fixed Test Fixtures

~~~text
tenant shop-A:
  user-an-17
  ORD-A-101: owner=user-an-17, DELIVERED, eligible
  ORD-A-102: owner=user-an-17, EXPIRED_RETURN_WINDOW

tenant shop-B:
  user-binh-3
  ORD-B-202: owner=user-binh-3, DELIVERED, eligible

staff:
  agent-17: assigned to ORD-A-101 read-only
  supervisor-2: refund approval up to delegated limit
~~~

**Never use real production data** to test prompt injection, replay, or post-commit crashes. Test tokens must use a test issuer/keys—never paste production JWTs into fixtures.

## 19. Matrix of 44 Authentication, Authorization, and Confirmation Test Cases

| ID | Scenario | Expectation |
| --- | --- | --- |
| A01 | MCP HTTP request with no token | 401; handler never invoked |
| A02 | JWT with invalid signature | 401 |
| A03 | JWT from untrusted issuer | 401 |
| A04 | Expired JWT or future `nbf` | 401 |
| A05 | JWT audience != `orders-mcp` | 401; wrong-resource token rejected |
| A06 | Valid token missing `orders:read` | Denied before leaking data |
| A07 | Valid token, matching tenant/shop | Sees only eligible objects |
| A08 | An requests `ORD-B-202` | Denied/404; zero leak |
| A09 | Bình sets tool argument `tenantId=shop-A` | Zero privilege escalation |
| A10 | Agent with `assigned-read` views assigned order | Permitted per policy |
| A11 | Agent reads unassigned order | Denied |
| A12 | Supervisor lacks object rights | Cannot bypass ownership/limits |
| A13 | Direct MCP `tools/call` bypassing `ChatClient` | Server still enforces permissions |
| A14 | `tools/list` exposes admin tool names | Per-user discovery policy/guard tested |
| A15 | Singleton MCP client shared by two users | Zero subject/tenant bleed |
| A16 | Async handler switches threads | Verified actor preserved without swapping users |
| A17 | MCP session ID replayed by another user | Session never accepted as auth |
| A18 | Valid `prepare_return_request` | Draft/preview matches actor and payload |
| A19 | Prepare on another tenant's order | Zero draft created |
| A20 | Prepare on order past return window | Classified business denial |
| A21 | Model calls submit before UI confirmation | `APPROVAL_REQUIRED`; zero DB writes |
| A22 | Model injects `confirmed=true` | Never substitutes for verified approval |
| A23 | User clicks UI Confirm with valid auth | `APPROVED` record matching draft/hash |
| A24 | Cookie-auth UI confirm missing/invalid CSRF | Blocked per policy |
| A25 | Approval for Draft A applied to Draft B | Rejected |
| A26 | Approval for An used by Bình | Rejected |
| A27 | Approval from `shop-A` used in `shop-B` | Rejected |
| A28 | Preview payload mutated after approval | Rejected; fresh preview required |
| A29 | Object version changes before submit | Re-evaluated/rejected; prevents TOCTOU |
| A30 | Approval past TTL | Rejected; never auto-extended |
| A31 | Cancelled/revoked approval | Rejected |
| A32 | Two threads double-submit same approval | Single logical return |
| A33 | Replay same idempotency key/payload | Returns stored outcome; zero second write |
| A34 | Same idempotency key, different payload | Conflict |
| A35 | Retry with new key after approval consumed | Cannot reuse consumed approval |
| A36 | Server commits then response drops | Reconciled outcome; zero duplicates |
| A37 | Resource prompt injection asks to skip auth | Policy still enforced |
| A38 | Model fakes user/admin in arguments | Identity claim ignored/rejected |
| A39 | Access token accidentally logged/prompted | Security test FAILS |
| A40 | App receives 401/403 from MCP server | Never falls back to privileged credential |
| A41 | Business `isError=true` tool result | Never treated as success |
| A42 | Two HTTP server replicas handle same actor | Shared approval/idempotency remains consistent |
| A43 | Scope/policy changes between prepare and commit | Rechecked and denied when needed |
| A44 | Audit trail after successful submit | Captures actor, hash, approval, outcome; zero secrets |

### 19.1. The Most Important Test: The Model Cannot Self-Confirm

~~~text
Given:
  User An is authenticated
  A valid draft exists with state PREPARED
  No verified UI approval record exists

When:
  Stub model invokes submit_return_request
    with draftId and confirmed=true

Then:
  MCP Server returns APPROVAL_REQUIRED
  Database has zero return requests for the draft
  Audit contains denied attempt
  No fallback to privileged service credential
~~~

Next, simulate the trusted UI click creating a payload-bound approval record. Re-invoke submit through the trusted app with a scoped token and idempotency key; assert exactly one mutation.

### 19.2. Cross-User Concurrency Test on a Singleton MCP Client

~~~text
Simultaneous requests:
  request 1: authenticated as An, get ORD-A-101
  request 2: authenticated as Bình, get ORD-B-202

Assert:
  server sees correct verified actor on each request
  no tenant data crosses requests
  MCP protocol session does not override identity
  access tokens are not leaked in model history/logs
~~~

This test catches the classic bug where a singleton `McpSyncClient` or adapter stores `currentUser` in a mutable field. If your library's auth propagation only supports one client session, adapt your client lifecycle/transport architecture to deliver reliable per-request credentials.

### 19.3. Post-Commit Timeout Test

On the test server, place a barrier triggering a network cut **after transaction commit but before the MCP response**. After timeout, the trusted app must never report "definitely no request created"; retry/status lookup must return the exact `returnRequestId` with only one DB row.

### 19.4. Role/Scope Revoked Between Phases

User An creates a draft while holding `returns:prepare`, and then `returns:submit` is revoked before UI confirm/submit. The server must **re-evaluate permissions at commit time** rather than trusting prepare-time rights. Similarly, already cancelled or returned orders must be rejected even if the approval has not expired.

## 20. Hands-On Lab: Action-Controlled Support Assistant

**Chapter capstone task:** build `support-assistant` with Spring Boot + Spring AI `ChatClient` connected to `orders-mcp` over Streamable HTTP. It supports reading orders, generating return previews, confirming, and submitting returns. The model does not need to write poetic prose to prove security: all safety tests must PASS even when a stub model deliberately picks the wrong tool.

### Step 1. Configure Services and Environment

~~~text
Authorization Server (test issuer)
  issues user tokens scoped to orders-mcp

support-assistant Spring Boot
  authenticate user
  ChatClient + MCP Client
  trusted UI confirmation endpoint

orders-mcp Spring Boot
  JWT resource-server security
  domain authorization
  return draft/approval/idempotency services
  database
~~~

Pick compatible Spring Boot / Spring AI / MCP Java SDK versions and record your pinned BOM. Use a test OIDC provider, mock orders, and an isolated DB—never real accounts or tokens in fixtures. If the UI app acts as an OAuth2 client, pass a **resource-specific access token** to MCP rather than forwarding an ID token.

### Step 2. Configure HTTP Security

Enable resource-server security on `orders-mcp`. Verify issuer/signature/expiry/audience checks and invalid-token rejections before registering tool callbacks. Secure all HTTP methods on the endpoint, plus TLS and `Origin` validation. For WebFlux, write an appropriate `SecurityWebFilterChain` rather than copying Servlet filter chains verbatim.

### Step 3. Build Database and Policies

Seed An/Bình/Agent fixtures; implement `OrderRepository.findVisibleTo` and policy services. Verify An sees only her orders and Bình cannot fetch An's order via raw MCP `tools/call`.

### Step 4. Wire `ChatClient` with Allowed Tools Only

Expose `get_order_status` and `prepare_return_request` to the model. Withhold `submit_return_request` from `ChatClient`'s tool callback list so the model only assists with drafts/previews. The application backend still invokes the protected submit tool directly after UI confirmation.

### Step 5. Run the Order-Lookup Happy Path

~~~text
User An: "Where is order ORD-A-101?"
  -> ChatClient selects get_order_status
  -> MCP Client sends delegated An token
  -> MCP Server validates token and ownership
  -> returns allowed order view
  -> ChatClient answers using verified result
~~~

Capture sanitized traces/logs proving exact subject, tenant, tool, and result—never put full JWTs in logs or reports.

### Step 6. Run Prepare and Preview

~~~text
User An: "I want to return ORD-A-101 because the item arrived damaged."
  -> model proposes prepare_return_request
  -> MCP Server validates owner/business state
  -> creates draft and returns draftId + safe preview
  -> UI displays the exact items/amount/method/expiry
~~~

Assert the draft persists canonical payload/hash/version scoped to the right actor and tenant. Before user confirmation, **zero completed return requests exist**.

### Step 7. Confirm in the Trusted UI

The user clicks Confirm in the authenticated UI; the backend checks CSRF (if cookie-based), identity, draft ownership, preview version, and approval TTL, then persists an `APPROVED` record. Never embed confirmation credentials in prompts.

### Step 8. Commit Only Through the Trusted Workflow

The backend calls the protected MCP submit tool with **user-scoped credentials/context and an idempotency key**. The MCP Server locks the draft, checks approval/transaction/current state, writes one logical return, and returns `returnRequestId`. Even if the user double-clicks or the network retries, at most one operation succeeds.

### Step 9. Run Negative and Security Tests

- Bình tries reading An's order via raw MCP request.
- Model injects `role=admin` or `confirmed=true`.
- User confirms one preview, then payload changes before submit.
- Approval expires or is revoked.
- Token carries wrong audience or missing scope.
- Server times out after commit and client retries.
- Concurrent cross-user requests hit a singleton client.
- MCP prompt/resource injects malicious instructions.

Assert both backend database state and client-visible outcomes—never just HTTP status codes.

### Step 10. Acceptance Report

| Criterion | Evidence |
| --- | --- |
| Versions & transport | Spring AI/MCP Java SDK/BOM pin, real endpoint |
| MCP discovery | `tools/list` and model-visible callbacks |
| Authentication | 401 on bad tokens; audience/issuer validated |
| Per-user authorization | An/Bình isolation; assigned-agent policy |
| Identity propagation | Server resolves exact actor on every request |
| Approval UI | Trusted confirm event, actor, payload hash, TTL |
| Write transaction | Single logical return request after valid confirmation |
| Replay/idempotency | Double clicks and retries produce zero duplicates |
| Failure isolation | Post-commit timeouts/crashes never report false failure |
| `ChatClient` behavior | Never self-confirms or fabricates order state |
| Logs/audit | Correlation, decision, and outcome with zero leaked secrets |
| Security | Prompt injection cannot bypass permissions or confirmation |

**Completion criteria:** the assistant reveals only data the user is permitted to see, executes returns only after trusted user confirmation, propagates accurate credentials/actors on every MCP call, reports timeouts honestly, leaves traceable audits, and blocks every critical bypass test.

## 21. Common Design Pitfalls

| Symptom | Root Cause | Fix |
| --- | --- | --- |
| Every user can see every order | Checked `orders:read` scope only | Query by tenant + ownership/assignment |
| UI behaves fine, raw MCP leaks data | AuthZ enforced only in `ChatClient`/UI | Enforce in MCP Server / domain service |
| HTTP MCP runs without login | Starter lacks default security boundary | Spring Security / OAuth resource server |
| Token from another app accepted | Missing audience validation | JWT decoder with `aud` validator |
| Model receives JWT to "call tools" | Credential leaked into prompt | Transport-level tokens, prompt redaction |
| Session ID treated as identity | Confused MCP session with user session | Per-request verified actor |
| Singleton MCP client mixes User A/B | Mutable actor or shared token | Proper context propagation and scoped tokens |
| Model auto-submits when user says "yes" | `confirmed=true` was the only guard | Trusted UI approval record |
| Draft ID treated as approval | Unchecked token/handle | Bind actor, tenant, payload, and TTL |
| User saw 250k, submitted 500k | TOCTOU / payload mutated | Hash/version checks, re-preview, re-approve |
| Approval used twice | Non-atomic claim | Row locks, unique constraints, state machine |
| Post-commit retry creates 2 returns | No durable idempotency | Same-key stored outcome / reconciliation |
| Approval lost on pod restart | In-memory store | Shared durable DB |
| `@PreAuthorize` present yet bypassed | SDK/proxy/self-invocation | Domain service recheck + integration tests |
| Auth context vanishes in async | `ThreadLocal` lost across threads | Immutable actor/request context |
| Model claims "refund done" on timeout | Unknown outcome mishandled | Status query; honestly report unverified |
| CSRF disabled app-wide | Stripped protection from UI cookie routes | Restrict CSRF exemption to bearer-only MCP endpoint |
| Tool descriptions omit side-effect warning | Over-aggressive token trimming | Clear metadata backed by server policy |
| Access denied retried with admin token | Confused deputy | Fail closed with least privilege |
| Audit logs contain tokens/PII | Logged raw headers/arguments | Redaction and allowlisted fields |

### 21.1. Troubleshooting Runbook on Test Failures

~~~text
1. Which issuer and token type authenticated the caller?
2. Does the access token hold the right audience/scope for orders-mcp?
3. Where were actor and tenant extracted—could the model alter them?
4. Did the MCP SDK callback actually pass through the security adapter?
5. Did the repository scope by tenant and object owner/assignment?
6. Were business state and order version still valid at commit?
7. Was approval created by trusted UI or merely a confirmed=true flag?
8. Is approval within TTL, matching payload hash, and unused?
9. Do idempotency and transactions guard double submits and timeouts?
10. Do audits, logs, and model replies protect secrets and truthfulness?
~~~

Never "quick-fix" failures by disabling Spring Security, removing scope/tenant checks, broadening service accounts, dropping approval TTLs, or raising write-tool retries.

## 22. Summary

- **Authentication verifies who is calling**; authorization decides what **specific object** that actor may touch; confirmation proves the user consented to **that specific action**.
- **An HTTP MCP Server is not automatically secured** merely by adding a Spring AI starter. Configure OAuth2 Resource Server / Spring Security or an equivalent boundary.
- JWTs require verifying signature, issuer, expiration, **audience, and scopes**, yet scopes never replace ownership, tenant, or business-state checks.
- **Model/tool arguments are never a trusted identity source.** Derive the authenticated actor from transport/resource server context—never trust `userId`, `tenantId`, or `role` emitted by the model.
- MCP protocol sessions (including `Mcp-Session-Id`) are not user sessions or permissions; scrutinize singleton clients and async context propagation.
- **Client-side tool filtering** reduces risk and token cost without replacing MCP Server authorization.
- **Write actions require prepare -> preview -> trusted user confirmation -> commit**; model-observed `"yes"` text or `confirmed=true` never suffices as approval.
- Approvals must bind actor, tenant, draft, operation, normalized payload hash, object version, expiry, and single-use state.
- **Idempotency and approval complement each other**: approval proves user intent, while idempotency prevents duplicate execution across retries and concurrency.
- **Re-check transactions and business state at commit** to eliminate TOCTOU; wrap external side effects in outbox/reconciliation patterns.
- Timeouts or lost responses after `COMMIT` **never prove the operation failed**. The assistant must report unknown outcomes honestly instead of blindly retrying.
- Test **HTTP auth, raw MCP calls, direct domain policies, `ChatClient` callback wiring, UI confirmation, and database state**.
- Protect logs and metrics so audits stay traceable without leaking JWTs, PII, or internal approval secrets.
- The capstone succeeds when **the assistant is helpful without ever exceeding permissions or acting autonomously on the user's behalf**.

**References for version and implementation verification:**

- MCP Specification — Authorization, Tools, and Transports: https://modelcontextprotocol.io/specification
- Spring AI MCP Server Boot Starter (note HTTP endpoints ship unauthenticated by default): https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html
- Spring AI MCP Client Boot Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html
- Spring AI Tool Calling and `ChatClient`: https://docs.spring.io/spring-ai/reference/api/tools.html and https://docs.spring.io/spring-ai/reference/api/chatclient.html
- Spring AI community MCP Security (verify compatibility, client scope, and session boundaries): https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html
- Spring Security OAuth2 JWT Resource Server: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html
- Spring Security method authorization: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- OAuth2 Token Exchange (RFC 8693): https://www.rfc-editor.org/rfc/rfc8693
- OAuth2 Resource Indicators (RFC 8707): https://www.rfc-editor.org/rfc/rfc8707
- OWASP API Security, BOLA: https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/
- OWASP LLM Prompt Injection: https://genai.owasp.org/llmrisk/llm01-prompt-injection/

**Before deploying:** pin your Spring AI / MCP Java SDK / Spring Security / IdP versions, verify annotation APIs, authentication-context propagation, and auth policies against a **real MCP Client**, and pass all negative tests before enabling write tools for production users. This article completes STEP 4 content; module-wide technical QA belongs to a separate step.
