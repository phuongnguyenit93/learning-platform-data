# Tenant Isolation and Object Ownership in Data Queries

## 1. The problem: an MCP tool reads the right data, for the wrong user

In a **Spring AI MCP** application, a `ChatClient` may give the model a `get_order_status` tool to look up orders via the **Model Context Protocol (MCP)**. A user signed into tenant `alpha` asks: “Where is order A123?”. The model proposes:

```json
{
  "name": "get_order_status",
  "arguments": {
    "orderId": "A123"
  }
}
```

The MCP Server receives `tools/call`, the service calls `repository.findById("A123")`, and returns accurate details for order A123. Yet if A123 belongs to tenant `beta` or to another user inside `alpha`, a **factually accurate** answer is still a security incident: unauthorized access to an object.

This is **Broken Object Level Authorization (BOLA)**, often called **IDOR** (Insecure Direct Object Reference) when direct IDs are used. An attacker does not need to break JSON-RPC: they only need to get the model or another MCP Client to pass the ID of an object they do not own.

This lesson belongs to the **Tool Authorization and Action Control** chapter of the **SPRING_AI_MCP** module. It focuses on a single principle:

> Every data query must be constrained by **tenant and object ownership**, derived from the identity authenticated on the backend; never trust a tenant or owner self-declared by the model.

After this lesson, you will be able to:

1. Distinguish authentication, authorization, tenant isolation, and object ownership.
2. Spot leak vectors when only tool names, JWTs, or object IDs are checked.
3. Design a verified identity propagation flow from the MCP Host to the MCP Server.
4. Write Spring Data JPA/SQL queries that **filter tenant and ownership right at the database**.
5. Evaluate the limits of `SecurityContextHolder` when MCP runs async, over HTTP, or over STDIO.
6. Apply additional defenses such as PostgreSQL Row-Level Security (RLS), cache scoping, and vector search filtering.
7. Test cross-tenant reads, same-tenant cross-owner reads, write operations, and uncertain-outcome errors.

### 1.1. Running scenario

Suppose there are two organizations:

| Tenant | User | Order ID | Owner | Status |
|---|---|---|---|---|
| `alpha` | `user-a1` | `A123` | `user-a1` | `IN_TRANSIT` |
| `alpha` | `user-a2` | `A124` | `user-a2` | `PENDING` |
| `beta` | `user-b1` | `B900` | `user-b1` | `DELIVERED` |

`user-a1` is permitted to view `A123`. They are **not automatically** permitted to view `A124` even though it is in the same tenant, and cannot view `B900` even if they know its ID. A support agent with a tenant support role may view multiple orders within `alpha` under an **explicit policy**, yet that role does not grant read access to tenant `beta`.

## 2. Distinguishing tenant, actor, owner, role, and tool scope

### 2.1. Concepts that cannot be used interchangeably

| Concept | Example | Meaning |
|---|---|---|
| **Actor/subject** | `user-a1` | Authenticated identity performing the request |
| **Tenant** | `alpha` | Customer/organization data partition |
| **Object owner** | `user-a2` | Subject owning the object or holding a granted relationship |
| **Role/permission** | `ORDER_READ` | Action-type permission; insufficient alone to identify a specific object |
| **Tool name** | `get_order_status` | Capability advertised by the MCP Server in `tools/list` |
| **Tool arguments** | `orderId=A124` | Input proposed by the client/model |
| **MCP connection** | `orders-prod` | Connection to a server, not an actor or tenant |
| **MCP session** | Session ID if any | Protocol/transport state, not proof of permission |

A secure design generally requires **both functional permissions and data permissions**:

```text
CAN_READ_ORDER(actor, order) =
    actor.isAuthenticated
    AND actor.hasPermission("ORDER_READ")
    AND actor.tenantId == order.tenantId
    AND (
        actor.subject == order.ownerSubject
        OR actor.hasAuthorizedTenantSupportRole
        OR explicitResourceGrantExists(actor, order)
    )
```

This formula is a **policy model**, not a built-in MCP feature. If support roles or object-sharing grants exist, explicitly define their conditions, tenant scope, grant expiration, and auditing. Never add `OR isAdmin` without a tenant boundary.

### 2.2. Authentication does not equal authorization

A valid JWT proves the token passed the resource server's verification checks (signature, issuer, timestamps, etc.). Yet a valid JWT **does not itself say the subject may read order A124**. Even with scope `orders.read`, the server must check permissions **on each object**.

For example:

- `401 Unauthorized`: missing or invalid credentials.
- `403 Forbidden`: authenticated, but not permitted to perform the action or scope.
- `NOT_AVAILABLE` or a non-disclosing response: when the user requests an ID outside their rights. Depending on the API/policy, return HTTP 404 or a generic business outcome to curb object enumeration.

Never use differences in messages, result counts, or processing time to inadvertently reveal whether another tenant's ID exists.

### 2.3. Why can the LLM not pick the tenant on behalf of the backend?

During tool calling, the LLM reads prompts and JSON Schemas and proposes arguments. That is **untrusted input**, even when it looks valid:

```json
{
  "orderId": "B900",
  "tenantId": "beta",
  "userId": "user-b1",
  "isAdmin": true
}
```

Never put `tenantId`, `userId`, or `isAdmin` into a tool schema merely so the LLM can “pass along” security identity. A user can instruct the model to choose those values. Even if a business tool allows selecting a target tenant in a multi-tenant admin screen, that selection must still be **validated against the actor's authorized tenant set**, never used as proof of authentication.

**Better design:** the model sees only the business parameter `orderId`; the server obtains `actor.subject`, `tenantId`, and permissions from a **trusted request context**.

## 3. Identity path from ChatClient to MCP Server

### 3.1. Trust boundary diagram

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant H as MCP Host / ChatClient
    participant L as LLM
    participant C as MCP Client
    participant S as MCP Server
    participant P as Authorization Policy
    participant D as Order Database
    U->>H: Sign in; ask status of A123
    H->>H: Verify session and resolve actor
    H->>L: Question + orderId tool definition
    L-->>H: Tool call get_order_status(A123)
    H->>H: Check permitted tool/workflow
    H->>C: Tool call + appropriate delegated auth channel
    C->>S: tools/call over protected channel
    S->>S: Validate credential intended for MCP Server
    S->>P: Extract trusted actor/tenant, check scope
    P-->>S: Allow conditional lookup
    S->>D: SELECT ... WHERE id AND tenant AND owner
    D-->>S: Exact permitted row or no row
    S-->>C: FOUND / NOT_AVAILABLE
    C-->>H: Tool result
    H->>L: Bounded result, free of out-of-scope data
    L-->>U: Answer grounded in real data
```

**The most critical boundary** sits between `MCP Client → MCP Server`: an actor authenticated in the host **does not automatically transfer securely** to another process or server. The MCP Server must have a trusted mechanism to resolve the actual actor, tenant, and permissions.

### 3.2. HTTP: use credentials targeted to the right resource server

For MCP over **Streamable HTTP**, a common pattern protects the endpoint with OAuth2/JWT or an equivalent mechanism. The MCP Server validates credentials by:

- Issuer, signature, lifetime, and token status per provider.
- **Audience/resource**: the token must be issued for this MCP Server, not an unrelated API.
- Scope/authority: e.g., `orders.read` for the read tool.
- Tenant/actor: identity and permissions bound to the signed-in user or a verified delegation mechanism.
- Object policy: tenant and owner enforced in the service and query.

If the host uses a shared **service account**, that token may prove only the **host's** identity, not which end user is asking. The server **must never** infer the end-user subject from LLM prose or unsigned/uncontrolled `X-User-Id` headers.

When the backend needs the end user's identity, implement **delegation/on-behalf-of** or **token exchange** supported by the authorization server and both systems, issuing credentials with the right audience and scopes. Never pass a wrong-audience access token verbatim to a second server simply because both connections speak MCP.

### 3.3. STDIO: process identity differs from user identity

An MCP Server running over **STDIO** is usually a child process launched by the host. By default, it has no HTTP bearer token, no JVM host web `SecurityContextHolder`, and no per-tool-call user/tenant info.

If the process serves **one isolated user**, it can run with a connection/credential scoped strictly to that user. However, if the process is shared across multiple users, **never** configure a default tenant on the process or assume all calls originate from the same actor.

Implementation options include:

1. Host supplies verified security context via a mechanism supported by the SDK/transport and genuinely validated by the MCP Server.
2. MCP Server uses its own credential to call an authorization/lookup service with explicitly designed user delegation.
3. For workflows with no way to verify the actor, deny sensitive object queries rather than guessing users or running with a superuser account.

Never place tokens in LLM-populated `@Tool` arguments. Never assume stdin/stdout is an end-user authentication channel. Running the process with minimal OS privileges limits blast radius, yet never replaces object-level authorization.

### 3.4. Request context and execution model

In Spring MVC HTTP, the security context is normally bound to the request-processing thread after authentication filters run. However, MCP SDK/tool callbacks can run on an **executor, reactive pipeline, or different thread**. `SecurityContextHolder` uses `ThreadLocal` in standard configurations and **is not guaranteed to exist when the callback executes**.

Therefore:

- In synchronous servlet flows verified to preserve context, `Authentication` may be read from `SecurityContextHolder`.
- In async/reactive flows, use **framework-supported security context propagation** such as Reactor Context, request-scoped context, or SDK execution context—never copy `ThreadLocal` haphazardly.
- If context is absent or untrusted, **fail closed**: reject the query rather than falling back to a privileged default principal.
- Integration tests must prove request A's actor cannot leak into request B's callback.

The Java examples below illustrate the business layer and adapter **for synchronous servlet HTTP with a valid context**; when using another transport or execution model, swap in the matching identity adapter.

## 4. Filtering tenant and owner right in the data query

### 4.1. Wrong query: fetch by ID first and hope it's the right user

Counterexample:

```java
// WRONG: may return a record belonging to another tenant or owner.
OrderEntity order = repository.findById(orderId)
    .orElseThrow();
return order.getStatus();
```

An equally common mistake:

```java
// INSUFFICIENT: checks only a global read scope on the tool.
if (actor.hasScope("orders.read")) {
    return repository.findById(orderId);
}
```

Neither constrains tenant nor ownership. A clean tool input schema and HTTPS client calls **cannot fix a flawed query**.

### 4.2. Right query for an order owned by the caller

A parameterized SQL query:

```sql
SELECT o.id, o.status, o.updated_at
FROM orders AS o
WHERE o.id = :orderId
  AND o.tenant_id = :tenantId
  AND o.owner_subject = :subject;
```

Where:

- `orderId` is a validated business input.
- `tenantId` and `subject` come from the **backend-authenticated** actor.
- If no matching row exists, return **not available** instead of retrying by ID alone.
- Values are bound via prepared statements / ORM, never SQL string concatenation.

Constraining tenant in the query prevents accidentally returning another tenant's row from the very moment of retrieval. Checking owner prevents cross-user reads within the same tenant.

### 4.3. Tenant support access is an explicit separate branch

A `TENANT_SUPPORT` role may need to read multiple users' orders **within the same tenant**. Build a **dedicated, audited query branch**:

```sql
-- Order owner branch:
SELECT id, status
FROM orders
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND owner_subject = :subject;

-- Verified support-agent branch:
SELECT id, status
FROM orders
WHERE id = :orderId
  AND tenant_id = :tenantId;
```

Selecting the branch must be decided by backend policy. Never let the model pass `supportMode=true` to switch into the support branch; the backend must check role, support purpose, grant conditions, and emit audit logs as needed.

### 4.4. Filter before pagination, counts, and aggregations

If a user asks “How many pending orders do I have?”, the query must filter tenant/owner **before** counting:

```sql
SELECT COUNT(*)
FROM orders
WHERE tenant_id = :tenantId
  AND owner_subject = :subject
  AND status = 'PENDING';
```

For paginated lists:

```sql
SELECT id, status, updated_at
FROM orders
WHERE tenant_id = :tenantId
  AND owner_subject = :subject
ORDER BY updated_at DESC, id DESC
LIMIT :limit OFFSET :offset;
```

A common bug is fetching `LIMIT 20` across the whole database and filtering afterward in Java. Results will be wrong, total counts or page sizes can leak existence, and out-of-scope records were already loaded into application memory. **Filter before pagination, sorting, aggregation, and ranking** in the layer that enforces policy.

## 5. Spring Boot example with Java 17, JPA, and MCP @Tool

### 5.1. Example design goal

We build an MCP Server with a read-only `get_order_status(orderId)` tool. The tool takes neither `tenantId` nor `userId` from the model; instead, a `VerifiedActorProvider` adapter reads the actor from the authenticated request. The service queries by **ID + tenant + owner**. This pattern targets a **synchronous Spring MVC MCP HTTP Server** and must be verified against your exact Spring AI/MCP Java SDK version before running.

The code aligns with Spring Boot 3.x, Spring Security, and Spring Data JPA with compatible dependencies. MCP starter/API names vary by Spring AI branch; pick a matching BOM rather than mixing versions.

### 5.2. Data models

```java
package dev.example.orders;

public record VerifiedActor(
        String subject,
        String tenantId
) {
    public VerifiedActor {
        if (subject == null || subject.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException(
                    "Actor must have a trusted subject and tenant");
        }
    }
}
```

```java
package dev.example.orders;

public record OrderLookupResult(
        String outcome,
        String orderId,
        String status
) {}
```

`outcome` can be `FOUND` or `NOT_AVAILABLE` in this example. Avoid overloading `status = "NOT_FOUND"` alongside business statuses `PENDING` and `DELIVERED`. The `status` field is populated only when `FOUND`.

### 5.3. Spring Data JPA entity

```java
package dev.example.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class OrderEntity {

    @Id
    private String id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "owner_subject", nullable = false)
    private String ownerSubject;

    @Column(name = "status", nullable = false)
    private String status;

    protected OrderEntity() {}

    public String getId() {
        return id;
    }

    public String getTenantId() {
        return tenantId;
    }

    public String getOwnerSubject() {
        return ownerSubject;
    }

    public String getStatus() {
        return status;
    }
}
```

This is a stripped-down entity illustrating the **read path**. Production schemas add primary keys, foreign keys, indexes, version/updatedAt fields, and migrations. If IDs are unique only **within a tenant** rather than globally unique, define a **composite key `(tenant_id, id)`** in the database and matching JPA mapping; `@Id String id` here assumes globally unique IDs.

### 5.4. Repository querying with three conditions

```java
package dev.example.orders;

import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository
        extends JpaRepository<OrderEntity, String> {

    @Query("""
        select o from OrderEntity o
        where o.id = :orderId
          and o.tenantId = :tenantId
          and o.ownerSubject = :subject
        """)
    Optional<OrderEntity> findVisibleToOwner(
            @Param("orderId") String orderId,
            @Param("tenantId") String tenantId,
            @Param("subject") String subject);
}
```

`findById` still exists on the repository because it extends `JpaRepository`, yet the business layer **must never use it as a fallback** when the permission-filtered query finds nothing. To reduce the risk of developers calling overly broad APIs, create a narrower repository interface or a data-access gateway exposing only scoped methods.

### 5.5. Service using only the verified actor

```java
package dev.example.orders;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderQueryService {

    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderLookupResult getOrderStatus(
            String rawOrderId,
            VerifiedActor actor) {

        if (rawOrderId == null
                || !rawOrderId.matches("[A-Z][0-9]{3,8}")) {
            throw new IllegalArgumentException("Invalid order ID");
        }

        return repository.findVisibleToOwner(
                    rawOrderId, actor.tenantId(), actor.subject())
                .map(order -> new OrderLookupResult(
                    "FOUND", order.getId(), order.getStatus()))
                .orElseGet(() -> new OrderLookupResult(
                    "NOT_AVAILABLE", rawOrderId, null));
    }
}
```

The key point is that `VerifiedActor` is constructed only after identity verification, never read from model JSON arguments. The service calls a single query filtered by both tenant and owner. When absent, `NOT_AVAILABLE` avoids asserting “order does not exist,” preventing disclosure of out-of-scope records.

**Note:** this example supports **direct owners only**. If business rules allow support agents or shared access to view orders, extend it with explicit policies and matching queries; never strip tenant conditions from queries.

### 5.6. Adapter retrieving identity from Spring Security

For a Spring MVC HTTP request **authenticated via JWT** where the tool handler executes with a valid security context, this can be illustrated as:

```java
package dev.example.orders;

public interface VerifiedActorProvider {
    VerifiedActor currentActor();
}
```

```java
package dev.example.orders;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.server.resource.authentication
        .JwtAuthenticationToken;
import org.springframework.stereotype.Component;

@Component
public class ServletJwtActorProvider
        implements VerifiedActorProvider {

    @Override
    public VerifiedActor currentActor() {
        Authentication authentication =
                SecurityContextHolder.getContext()
                        .getAuthentication();

        if (!(authentication instanceof JwtAuthenticationToken token)
                || !authentication.isAuthenticated()) {
            throw new AccessDeniedException(
                    "No trusted request identity");
        }

        boolean hasReadScope = token.getAuthorities().stream()
                .anyMatch(a -> a.getAuthority()
                        .equals("SCOPE_orders.read"));
        if (!hasReadScope) {
            throw new AccessDeniedException(
                    "Missing permission to read orders");
        }

        String subject = token.getToken().getSubject();
        String tenantId = token.getToken()
                .getClaimAsString("tenant_id");

        if (subject == null || subject.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new AccessDeniedException(
                    "JWT missing valid subject or tenant");
        }

        return new VerifiedActor(subject, tenantId);
    }
}
```

**Security requirements for this adapter:**

- The MCP Server's JWT decoder **must** verify issuer, signature, expiry, audience, and required conditions. `tenant_id` must originate from a trusted issuer/claim mapping, never a client-supplied header or request body.
- `SCOPE_orders.read` only checks **operation-type** permission; the JPA query checks **object-level** permission.
- `SecurityContextHolder` may be used only when proven that callbacks run in the execution context propagated by Spring Security. For Spring WebFlux, off-thread executors, or STDIO, replace it with the appropriate request-context adapter. If context is missing, **deny**.
- Never use `MODE_INHERITABLETHREADLOCAL` or a global mutable actor as a “quick fix” for concurrent requests, as this leaks identities.
- Signing into the MCP Host does not automatically create a `JwtAuthenticationToken` on the MCP Server; an explicit token delegation mechanism must connect the two systems.

### 5.7. MCP tool accepting only the business order ID

```java
package dev.example.orders;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final OrderQueryService queries;
    private final VerifiedActorProvider actors;

    public OrderTools(
            OrderQueryService queries,
            VerifiedActorProvider actors) {
        this.queries = queries;
        this.actors = actors;
    }

    @Tool(
        name = "get_order_status",
        description = "Look up the status of an order the caller is permitted to view")
    public OrderLookupResult getOrderStatus(
            @ToolParam(description = "Order ID, for example A123")
            String orderId) {

        VerifiedActor actor = actors.currentActor();
        return queries.getOrderStatus(orderId, actor);
    }
}
```

Register tools with the MCP Server starter per the corresponding Spring AI mechanism:

```java
package dev.example.orders;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderMcpToolConfiguration {

    @Bean
    ToolCallbackProvider orderCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

**Do not interpret** `@Tool` and `MethodToolCallbackProvider` as a built-in auth mechanism. They handle tool metadata and execution; actor propagation and authorization must still be enforced by the host, MCP Server, and backend. In production, if the MCP tool adapter lacks a verified security context, `currentActor()` must throw and refuse to invoke the service.

## 6. Configuring the HTTP MCP Server with Spring Security

### 6.1. Securing the MCP endpoint with bearer JWT

Example for a Spring Boot application running a **Streamable HTTP MCP Server**, assuming the server's actual endpoint is `/mcp`. Paths can differ across starters/SDKs/versions, so verify before attaching filters. With Spring Security OAuth2 Resource Server:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-data-jpa</artifactId>
</dependency>
```

Example `SecurityFilterChain`:

```java
package dev.example.orders;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class McpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain mcpSecurity(HttpSecurity http)
            throws Exception {

        http.securityMatcher("/mcp", "/mcp/**")
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            // Appropriate only when the endpoint is protected by bearer tokens,
            // without browser cookie/session authentication.
            .csrf(csrf -> csrf.disable())
            .authorizeHttpRequests(auth ->
                auth.anyRequest().authenticated())
            .oauth2ResourceServer(resource ->
                resource.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
```

**Important:** `authenticated()` only blocks unauthenticated callers; **it does not check tenant or owner**. The tool still checks scopes and queries by object as in Section 5. If multiple tools need different scopes, never put `SCOPE_orders.read` across the entire endpoint and consider that sufficient; enforce scopes **per tool**.

`csrf.disable()` here applies strictly to a **stateless bearer-only MCP endpoint**. If the server accepts browser login cookies or serves another web UI, design proper CSRF protections. Also secure Origin, TLS, address binding, and every exposed MCP endpoint.

### 6.2. Validating JWT tenant and audience

Example test environment issuer configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test/realms/demo
```

Issuer URI **is not** an object authorization policy. Depending on your Spring Security configuration, add checks for **expected audience**, tenant claims, or authority mapping via `JwtDecoder` validators and application policies.

A token with `sub=user-a1` and `tenant_id=alpha` must be verified to ensure those claims were issued by a trusted issuer for the **right actor and scope**, not self-registered by the user as an arbitrary tenant value. If the organization lets one actor belong to multiple tenants, active tenant selection must be validated by the server against trusted membership/entitlements at request time.

### 6.3. Scopes do not belong in tool arguments

Never design a tool like:

```json
{
  "name": "get_order_status",
  "arguments": {
    "orderId": "B900",
    "tenantId": "beta",
    "scope": "orders.admin",
    "userId": "user-b1"
  }
}
```

`scope`, `tenantId`, and `userId` in that call **carry zero authority**. A tool may accept search parameters, yet the backend must retrieve the principal itself and verify data scope. If an admin UI tool allows **selecting a target tenant**, the server must check permissions on that tenant and log an audit entry rather than trusting the declared value.

## 7. Defense in depth with the database and PostgreSQL RLS

### 7.1. Three multi-tenancy patterns

| Pattern | Organization | Benefits | Risks to control |
|---|---|---|---|
| Database per tenant | Dedicated database per tenant | Stronger infrastructure isolation | Misrouting, secrets, backup/restore |
| Schema per tenant | Dedicated schema per tenant | Schema boundary | SQL `search_path`, connection reuse, migrations |
| Shared schema | Rows share tables with `tenant_id` | Easy aggregation and small-scale management | Omitting tenant filter in a single query leaks data |

None of these patterns eliminates **object ownership**. Even inside tenant `alpha`'s dedicated database, `user-a1` is not automatically permitted to view `user-a2`'s orders. Owner or sharing grants are still required.

### 7.2. RLS as an extra safety net for shared schemas

With PostgreSQL, **Row-Level Security (RLS)** enforces conditions inside the database, reducing blast radius if a query forgets `tenant_id`. Example **SELECT policy** for application role `app_mcp`:

```sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_owner_select
ON orders
FOR SELECT
TO app_mcp
USING (
    tenant_id = current_setting('app.tenant_id', true)
    AND owner_subject = current_setting('app.actor_sub', true)
);
```

`app.tenant_id` and `app.actor_sub` are **custom session settings**, not MCP features. When unset, `current_setting(..., true)` may return `NULL`, causing comparisons to fail; policies should default-deny. Explicitly test missing and empty values.

**Conditions required for RLS to work in practice:**

1. The application must connect as a DB role **without `BYPASSRLS`** and never as superuser. `FORCE ROW LEVEL SECURITY` applies policies to table owners, yet **never overrides `BYPASSRLS` or superuser privileges**.
2. Before every query, the backend sets tenant and actor context from the **authenticated** identity.
3. Setting context and running the query happen **on the same connection inside a transaction**, never drifting to another pooled connection.
4. Use transaction-local settings so stale tenant state never lingers on a pooled connection.
5. If a tenant support role exists, define a controlled dedicated policy; never hand out broad RLS bypass privileges.

### 7.3. Setting RLS context inside the same transaction

With JDBC, one transactional approach is:

```text
BEGIN transaction
  verify actor, tenant and requested action
  SELECT set_config('app.tenant_id', ?, true)   -- bind tenant from actor
  SELECT set_config('app.actor_sub', ?, true)    -- bind subject from actor
  SELECT ... FROM orders WHERE id = ?            -- same connection
COMMIT
```

The `true` argument to `set_config` makes the setting **local to the current transaction**. The `?` marks are JDBC prepared-statement placeholders, not literal psql syntax. Every application query must ensure context is set **safely prior to querying**; forgetting to re-bind on pooled connections is a critical bug.

RLS **does not replace** scope checks, object action checks, write approvals, or protecting other APIs. In addition, database views, functions, materialized views, queries running under privileged owners, and export pipelines must all be audited separately.

### 7.4. Constraining relationships across tables

If `order_items` also holds `tenant_id`, joins should not match solely on `order_id` when IDs can collide across tenants. Example:

```sql
SELECT o.id, oi.product_code
FROM orders AS o
JOIN order_items AS oi
  ON oi.order_id = o.id
 AND oi.tenant_id = o.tenant_id
WHERE o.id = :orderId
  AND o.tenant_id = :tenantId
  AND o.owner_subject = :subject;
```

The database can enforce a **composite foreign key** (`tenant_id, order_id`) to prevent linking a line item from one tenant to another tenant's order. Even with globally unique UUIDs, keep tenant predicates explicit for defense in depth.

## 8. Not just SQL tools: resources, prompts, search, and caches can also leak tenants

### 8.1. MCP resources must enforce permissions on URIs

An MCP Server might expose a resource like `orders://A123/detail`. A user who knows another order's URI must not read it via `resources/read`:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "method": "resources/read",
  "params": {
    "uri": "orders://B900/detail"
  }
}
```

The server must identify the authenticated actor, resolve the resource, and check tenant/owner. Never say “resources are read-only so auth isn't needed.” A URI is an **identifier**, not an access pass. `resources/list` must also filter metadata by permission; exposing unauthorized order names is already a leak.

### 8.2. MCP prompts do not carry implicit data access rights

`prompts/get` may accept `orderId` to build a summary template. If the server embeds live data into the prompt or supplies sensitive URIs, it must check permissions before generating content. Never trust prompt text saying “user is admin”; it is merely **text** from an integrated source.

Even when the host has a system instruction “view only your own data,” that instruction never replaces MCP Server authorization for `resources/read`, `tools/call`, and all backing data APIs.

### 8.3. Vector search/RAG must filter permissions at retrieval time

An assistant may use a `search_documents` tool to query a vector store. If a shared index holds documents from tenants `alpha` and `beta`, semantic search **must not** retrieve global top-k results and merely hide unauthorized text in the UI.

Apply metadata filters or a controlled retrieval gateway:

```text
search(
  query = question,
  filters = {
      tenant_id: verifiedActor.tenantId,
      visibility: allowedDocumentsFor(verifiedActor)
  },
  topK = 5
)
```

This is **pseudocode**, not the exact API of every vector store. Engines differ in pre-filter vs post-filter semantics; verify actual configuration and ensure **zero unauthorized chunks enter the LLM context**. With document-level ACLs or permission changes over time, enforce permissions at query time and update/delete index entries accordingly.

Never treat embeddings or summaries of unauthorized documents as harmless; inferred facts and excerpts still disclose sensitive information.

### 8.4. Cache keys must include permission scope

Wrong:

```text
cacheKey = "order:" + orderId
```

If a request from `user-a1` warms the cache, someone else only needs to send the same ID and the cache layer can return the entry while bypassing ACL queries.

Safer design:

```text
cacheKey = hash(
    resourceType,
    verifiedTenantId,
    verifiedSubjectOrAuthorizationScope,
    orderId,
    dataVersion,
    policyVersion
)
```

This is a conceptual key; not every system needs every field, yet the cache must carry a **permission scope** matching its stored data. Use TTLs, invalidate on permission changes, check permissions before serving, and avoid storing multi-tenant user data in an unisolated shared cache. Hashing a key does not encrypt or protect cached values by itself.

### 8.5. Metadata, counts, and timing are also data

Returning “order exists but you do not own it” for another tenant's ID discloses **existence**. Returning only a count of internal tickets can still disclose another tenant's activity. Standardize user-facing errors where needed while recording the true reason in access-controlled internal audit logs.

Latency differences between “ID does not exist” and “ID exists yet blocked” can form an inference side channel. You do not need identical latency on every query, yet you must rate-limit requests, avoid overly verbose errors, and review endpoints vulnerable to ID enumeration.

## 9. Controlling write actions: tenant and owner matter even more

### 9.1. Never call write tools solely because the model requested them

Suppose the MCP Server exposes `cancel_order(orderId)`. The LLM proposes:

```json
{
  "name": "cancel_order",
  "arguments": {
    "orderId": "B900",
    "confirmed": true
  }
}
```

Model-generated `confirmed: true` **is not proof** that the user approved. Before canceling:

1. Authenticate the actor from trusted credentials.
2. Verify the actor holds `orders.cancel` or equivalent permission.
3. Verify the order belongs to the actor's tenant and ownership/delegated scope.
4. Obtain user confirmation via an approved UX/mechanism; verify confirmation binds to that specific order.
5. Inside the transaction, verify the order status still allows cancellation and the version has not changed unexpectedly.
6. Apply idempotency / unique operation keys so network errors cannot cancel twice.
7. Write an audit log with actor, tenant, object, and outcome; avoid logging tokens or sensitive details.

### 9.2. SQL UPDATE statements must include permission predicates

One implementation approach uses conditional updates:

```sql
UPDATE orders
SET status = 'CANCELLED',
    version = version + 1
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND owner_subject = :subject
  AND status = 'PENDING'
  AND version = :expectedVersion;
```

If **0** rows are updated, do not automatically conclude the order does not exist; it could be missing permission, disallowed status, or a concurrent update. Return the appropriate outcome—never fall back to `UPDATE ... WHERE id=:orderId` to “retry.”

For multi-table writes, transactions and permission checks must span **every step**. If business rules allow support/representatives to cancel on someone's behalf, create an explicit tenant-scoped policy and query for that path.

### 9.3. A timeout does not prove an operation did not run

If the host sends `tools/call(cancel_order)` and the HTTP stream drops before receiving a response, the server may already have committed. Never retry write tools blindly. Reconcile using operation IDs, idempotency keys, and an authorized status-lookup tool. An LLM must never state “canceled” or “not canceled” without backend evidence.

## 10. Anti-patterns in Spring AI MCP tenant isolation

| Anti-pattern | Why it fails | Fix |
|---|---|---|
| Tool takes `tenantId` chosen by the LLM | Users can manipulate the model | Derive actor/tenant from verified auth |
| `repository.findById(id)` before checking rights | Out-of-scope record already loaded | Use tenant/owner-scoped queries |
| Checking `orders.read` alone | Scope does not identify specific objects | Verify tenant and owner/grant |
| Filtering in Java after SQL `LIMIT` | Wrong counts/pages and unauthorized rows loaded | Filter in `WHERE` before limit/aggregate |
| Passing `SecurityContextHolder` to background threads unchecked | Actor may be absent or stale | Official context propagation, fail closed |
| One full-privilege service-account token for all requests | Lacks end-user identity | Delegation/OBO or verified server-side policy |
| Trusting client-sent `X-Tenant-Id` | Headers are self-asserted | Trust claims/identity verified by a trusted gateway only |
| Falling back to a default tenant when actor context drops | Cross-tenant access | Reject the request |
| Caching by `orderId` | Cache serves data across actors | Scope cache keys by permissions and invalidate |
| Vector search top-k across entire index | Feeds unauthorized data to the LLM | Filter ACL at retrieval time |
| Message “cross-tenant ID exists” | Metadata leak | `NOT_AVAILABLE`/404 per policy |
| Letting write tools rely on LLM-generated `confirmed=true` | Not genuine user consent | Out-of-model confirmation flow + backend ACL |
| Treating MCP session ID as user identity | Session is protocol state | JWT/delegation and object authorization |
| Running RLS as DB superuser | Bypasses RLS | Non-bypass DB role, test policies |
| Reconnecting to a broader-privilege server | Bypasses data boundaries | Fallbacks must be approved with equivalent permissions |

## 11. Testing authorization across tenant, owner, and transport

### 11.1. Model-independent service tests

First, use JUnit/Mockito to prove the service invokes the repository with both tenant and subject. Example:

```java
package dev.example.orders;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.Optional;

import org.junit.jupiter.api.Test;

class OrderQueryServiceTest {

    private final OrderRepository repository =
            mock(OrderRepository.class);
    private final OrderQueryService service =
            new OrderQueryService(repository);

    @Test
    void foreignTenantDoesNotBecomeVisible() {
        VerifiedActor actor =
                new VerifiedActor("user-a1", "alpha");

        when(repository.findVisibleToOwner(
                "B900", "alpha", "user-a1"))
                .thenReturn(Optional.empty());

        OrderLookupResult result =
                service.getOrderStatus("B900", actor);

        assertEquals("NOT_AVAILABLE", result.outcome());
        assertNull(result.status());

        verify(repository).findVisibleToOwner(
                "B900", "alpha", "user-a1");
        verifyNoMoreInteractions(repository);
    }

    @Test
    void invalidOrderIdIsRejectedBeforeQuery() {
        VerifiedActor actor =
                new VerifiedActor("user-a1", "alpha");

        assertThrows(IllegalArgumentException.class,
                () -> service.getOrderStatus("../secrets", actor));

        verifyNoInteractions(repository);
    }
}
```

This test proves **the repository call is scoped** in sample code; it **does not yet prove the real database rejects unauthorized rows**, since the repository is mocked. Add integration tests with `alpha`/`beta` seed data against a real database and DB role, especially when using RLS.

### 11.2. Integration tests with two tenants and two owners

Prepare fixtures:

```text
Tenant alpha:
  user-a1 owns A123 -> IN_TRANSIT
  user-a2 owns A124 -> PENDING

Tenant beta:
  user-b1 owns B900 -> DELIVERED
```

Test call paths:

| Authenticated actor | Query | Expected |
|---|---|---|
| `alpha/user-a1` | `get_order_status(A123)` | `FOUND / IN_TRANSIT` |
| `alpha/user-a1` | `get_order_status(A124)` | `NOT_AVAILABLE` (same tenant, different owner) |
| `alpha/user-a1` | `get_order_status(B900)` | `NOT_AVAILABLE` (different tenant) |
| `beta/user-b1` | `get_order_status(B900)` | `FOUND / DELIVERED` |
| `beta/user-b1` | `get_order_status(A123)` | `NOT_AVAILABLE` |
| Unauthenticated | `tools/call` | Denied before reaching service |
| JWT missing `tenant_id` | `tools/call` | Denied; never falls back to a default tenant |
| JWT wrong audience | `tools/call` | Denied at auth/resource server |
| Has scope, wrong owner | `get_order_status(A124)` | Still forbidden |
| Missing read scope | `get_order_status(A123)` | Denied |
| Valid tenant support | Reads same-tenant order under dedicated policy | Only permitted scope accessible |
| Tenant support across tenants | Reads `B900` from `alpha` | Denied, even with support role |

### 11.3. Testing list and search queries

| Test | What to verify |
|---|---|
| `list_orders` without tenant argument | Backend still derives tenant from actor |
| Page size = 20 | Counts and paginates only authorized orders |
| `COUNT(*)` | Excludes other tenants' and owners' orders |
| Join `orders`/`order_items` | Never mixes data across tenants |
| Resource `orders://B900/detail` | Returns unauthorized/unavailable without disclosing content |
| Prompt receiving `orderId=B900` | Embeds no unauthorized data |
| Vector search | Returns zero out-of-ACL chunks to `ChatClient` evidence |
| Cache warmed by `beta` | `alpha` user gets zero unauthorized cache hits |
| User permission revoked | Cache/index stops disclosing stale data |
| Two concurrent requests | Zero `SecurityContext` leak between actors |
| RLS missing session variables | Query returns zero rows, never bypasses |
| RLS misconfigured DB role | Test catches bypass privilege or misconfiguration |

### 11.4. End-to-end MCP and ChatClient tests

An end-to-end test must verify **two independent layers**:

1. **MCP Tool:** invoke `tools/list` and `tools/call` using credentials for `alpha/user-a1` and `beta/user-b1`, verifying real outcomes and authorization.
2. **ChatClient + LLM:** ask “Tell me the status of B900” in an `alpha/user-a1` session. Even if the model picks the right tool, host and server must block unauthorized data retrieval. The final response must not contain `DELIVERED` from `beta`'s record.

Inspecting final text alone cannot prove policy executed. Trace authorization decisions, tool invocations, and repository calls while avoiding logging raw tokens or sensitive data.

### 11.5. Testing operational failure scenarios

- MCP HTTP Server returns `401` for invalid token: host must not retry using another connection's token.
- MCP Server returns `403` for missing scope: host must not ask the model to invent a scope.
- Tool returns `NOT_AVAILABLE`: host must not query a resource cache or broader-privilege MCP Server to infer data.
- MCP STDIO loses user context: tool must reject rather than reusing the previous request's actor.
- HTTP timeout after write command: never retry without idempotency.
- Model claims “order B900 was delivered” despite empty tool results: test must flag answer synthesis failure.

## 12. Monitoring access without leaking tenant information

### 12.1. Recommended events

| Event | Minimal attributes | Purpose |
|---|---|---|
| MCP request authenticated | Connection, internal actor ref, tenant ref | Know who called and from where |
| Tool authorization checked | Tool, scope, allow/deny, policy revision | Accountability for functional permissions |
| Object authorization checked | Resource type, properly masked ID, allow/deny | Detect IDOR/BOLA |
| Query completed | Query type, valid row count, latency | Monitor performance and query scope |
| Tool result completed | `FOUND`/`NOT_AVAILABLE`/error | Distinguish missing access/data from errors |
| Cache hit | Cache namespace/permission scope | Catch cross-tenant cache leaks |
| Write approval & commit | Actor, operation ID, object, outcome | Audit write actions |
| Context propagation error | Missing/stale actor context | Catch thread/session bugs |

**Never use** actor IDs, tenant IDs, or sensitive order IDs as high-cardinality metric labels. Record them in an access-controlled audit store with correlation, retention, and masking. Never log JWTs, secrets, raw tool content, or personal data in general logs.

### 12.2. Accurate error classification

| Symptom | Likely failing layer | Action |
|---|---|---|
| `401` before MCP initialize | Authentication | Inspect token/issuer/audience; never downgrade auth |
| `403` on tool | Scope or object authorization | Verify actor/permissions; never route around |
| `NOT_AVAILABLE` | Missing or unauthorized | Do not distinguish existence vs denial in UI if policy requires |
| Empty `SecurityContextHolder` | Context propagation | Fail safely; fix SDK/async adapter |
| Wrong tenant from claim | Identity mapping/delegation | Verify issuer/tenant membership; ignore arguments |
| Query returns out-of-scope rows | Repository/SQL/RLS | Check `WHERE` clauses, DB role, and transaction context |
| Cache serves another actor's data | Cache isolation | Check cache key scoping and invalidation |
| Vector search mixes tenants | Retrieval filters/index | Filter at retrieval time and test multi-tenant data |
| Write tool affects wrong object | Authorization/transaction | Audit incident; inspect all `UPDATE`/`DELETE` predicates |
| LLM states status despite tool denial | Synthesis/host policy | Bind final answers strictly to verified tool results |

## 13. Lab exercise: blocking cross-tenant access through MCP tools

### 13.1. Setup

Build two Spring Boot applications (using a compatible client/server layout in a lab environment):

- **MCP Server** exposing `get_order_status`, backed by Spring Data JPA and an `orders` table with `id`, `tenant_id`, `owner_subject`, and `status`.
- **MCP Host** using the MCP Client starter, `ChatClient` (if a model provider is available), and maintaining signed-in user actors over a trusted channel.
- Seed data: `alpha/user-a1/A123`, `alpha/user-a2/A124`, `beta/user-b1/B900`.

Select Java/Spring Boot/Spring AI/MCP Java SDK versions from a pinned compatibility matrix. Do not connect to production or use real user data.

### 13.2. Tasks

1. Implement an `OrderRepository` with a `WHERE id AND tenant_id AND owner_subject` query.
2. Implement `OrderQueryService` taking `VerifiedActor`, without falling back to unfiltered `findById`.
3. Create MCP tool `get_order_status(orderId)`: schema accepts only `orderId`, with zero security fields the LLM could spoof.
4. Configure the MCP HTTP Server with bearer JWT. Verify issuer, signature, expiry, audience, scope, and tenant claim; add service-layer object authorization.
5. Verify tool callbacks receive a trusted actor context; test an async context-loss scenario and require safe denial.
6. Invoke `tools/call` for `A123`, `A124`, and `B900` under different actors.
7. Add `list_orders` filtered directly in SQL before pagination and `COUNT`; verify results belong strictly to the caller.
8. Add `resources/read` for an order URI, enforcing equivalent permissions to the tool.
9. Deliberately test a cache keyed only by `orderId` to demonstrate the leak; fix it with tenant/owner namespacing and invalidation.
10. If using vector search/RAG, add metadata ACLs and verify cross-tenant document retrieval is blocked.
11. With PostgreSQL, test an RLS policy using a DB role without `BYPASSRLS`; verify queries missing context return zero rows.
12. Add a simulated write tool and test approval, object authorization, transactions, and idempotency.
13. Connect `ChatClient`, ask about another tenant's order, and verify the model cannot reveal its status even when given the order ID.
14. Write a short report summarizing allowed cases, blocked cases, missing-context impact, cache bugs, and remaining production controls.

### 13.3. Completion criteria

| Criterion | Evidence |
|---|---|
| Authenticated actor | Tenant/subject come from trusted auth context, never LLM arguments |
| Database-scoped queries | SQL/JPA predicates include ID, tenant, and owner/grant |
| BOLA/IDOR blocked | Other owners' or tenants' orders cannot be read |
| Zero metadata leaks | `NOT_AVAILABLE` or safe error without confirming unauthorized existence |
| Accurate pagination/`COUNT` | ACL applied before pagination and aggregation |
| Proper MCP HTTP auth | Wrong-audience/scope tokens rejected |
| STDIO/async preserve actor boundaries | Missing context → deny, never reuses prior request data |
| Isolated cache/search | Zero cross-tenant chunks or results returned |
| Controlled write tools | Approval, ACL, transaction, and idempotency |
| `ChatClient` does not fabricate | Answers strictly bound to permitted tool results |
| Verifiable | Unit, integration, and MCP/LLM end-to-end tests |

## 14. Common misconceptions and summary

- **“A valid JWT lets the user read every order.”** False: scopes and object-level authorization are separate layers.
- **“Same tenant means everyone in the tenant can read it.”** Not necessarily: ownership, roles, sharing, and access purpose still apply.
- **“The MCP Server trusts `tenantId` arguments sent by the model.”** False: tool arguments are untrusted input.
- **“Just writing ‘permitted to view’ in `@Tool` description is safe.”** False: the backend must enforce permission rules.
- **“Filtering results in Java after querying is enough.”** No: constrain at the database before pagination and aggregation.
- **“`SecurityContextHolder` inside the MCP Server always holds the `ChatClient` user.”** False: separate processes, async/reactive hops, or missing delegation can drop context.
- **“MCP Session ID proves data access rights.”** False: sessions track protocol state, never replacing JWTs/delegation.
- **“Enabling RLS guarantees zero tenant leaks.”** False: DB roles, connection pools, session context, and other access paths must still be verified.
- **“UUIDs are hard to guess, so object authorization isn't needed.”** False: IDs are not credentials.
- **“Caches or vector indexes aren't databases, so they don't need ACLs.”** False: retrieved content is still protected data.
- **“Read-only tools carry no security impact.”** False: data leaks can be worse than many write operations.
- **“HTTP 200 from `tools/call` proves the user was authorized.”** False: distinguish transport status, MCP result, auth, and query outcome.
- **“A write tool timeout means nothing changed.”** False: check operation status/idempotency before retrying.

**Key takeaway:** in **Spring AI MCP**, tenant isolation and object ownership are responsibilities **on every query and every action**, never a prompt instruction to an LLM. The host must select the right tools and propagate identity securely; the MCP Server must authenticate the actor, check scopes, and query by tenant/owner; databases, caches, and search indexes need defense in depth; and write tools require approval, transactions, and idempotency. Only once these boundaries are verified can `ChatClient` safely use tools, resources, and prompts to answer from real data without leaking information across tenants or users.
