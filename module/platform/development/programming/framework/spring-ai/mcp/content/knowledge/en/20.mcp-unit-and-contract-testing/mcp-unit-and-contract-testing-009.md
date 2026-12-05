# Testing Authorization by Role, Tenant, and Data Object

In the **MCP Unit and Contract Testing** chapter of the **SPRING_AI_MCP** module, this lesson guides building a test suite proving an MCP Server **allows only the right principal, right role, right tenant, and right data object** to invoke tools they are granted. This is essential when Spring AI uses the **Model Context Protocol (MCP)** to connect an MCP Server/Client, provide **tools, resources, and prompts** to `ChatClient`, select `stdio` or Streamable HTTP transport, and handle tool errors in a multi-user application.

In a multi-tenant system, a `lookup_order(orderId="DH-1001")` call may pass JSON Schema validation, carry a validly signed JWT, and belong to a caller with role `SUPPORT_AGENT`, yet **must still be denied** if order `DH-1001` belongs to another tenant or the caller is unassigned to that order. Conversely, a manager holding `TENANT_ADMIN` may read orders within **their assigned tenant**, not across every tenant globally. Requests may originate from user prompts, model-generated tool calls, or direct MCP Client invocations; **the MCP Server/backend must protect itself** rather than trusting `ChatClient` to filter properly.

This lesson designs an **RBAC authorization model combined with tenant isolation and object-level checks**, implements JUnit unit tests for policies and repositories, contract tests for `tools/call`/`resources/read`/`prompts/get`, integration tests for OAuth2/Spring Security, plus negative cases including cross-tenant access, role escalation, prompt injection, and security context loss across thread boundaries.

> **Version note:** Spring Security/JUnit examples target Java 17+ and compatible Spring Boot/Spring Security releases. In Spring AI, `@Tool`, `ToolCallbackProvider`, `ChatClient`, and MCP tool registration vary across releases. Domain classes (policy, principal resolver, repository, test adapter) in this lesson are **application-defined code**, not built-in MCP Java SDK APIs. Wire-format snippets illustrate MCP JSON-RPC for generations supporting `tools/call`; other protocol generations may require distinct handshakes, discovery, or metadata. Always **pin dependencies, verify exact APIs, and test real transports** prior to production use. A dedicated Content QA pass will follow in STEP 6 NEW.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **authentication**, **role-based access control (RBAC)**, **tenant isolation**, **object-level authorization**, and **attribute-based policy (ABAC)**.
2. Explain why a valid access token, right role, or tool presence in `tools/list` is **insufficient** to prove a caller may view a record.
3. Design an authorization matrix across **role × action × tenant × object × data state**.
4. Write **unit tests** for `ALLOW`/`DENY` policy decisions using deterministic fixtures and negative cases.
5. Write **repository tests** ensuring queries never target the wrong tenant or leak object existence.
6. Design **MCP contract tests** for `tools/call`, `resources/read`, and `prompts/get` across varying identities/scopes.
7. Distinguish **HTTP 401 authentication**, **HTTP 403 authorization**, **tool result `isError=true`**, and **JSON-RPC errors** by layer.
8. Test `JwtDecoder`, issuer, signature, `aud`, scopes, principal mapping, and Spring Security method security.
9. Understand why `MockMvc` with test `jwt()` or `@WithMockUser` **does not prove real JWT signature validation**.
10. Test security context propagation when MCP tool handlers cross thread-pool/Reactor/async boundaries.
11. Ensure `ToolContext`/MCP `_meta`, tool names, `serverInfo`, prompts, and model outputs **are never used as authorization evidence**.
12. Build regression suites for multiple MCP servers, custom tool callbacks, access revocation, TOCTOU, and connection failures.

## 2. Scenario: Multi-Tenant Customer Support Assistant

A `support-host` application uses Spring AI `ChatClient` connected to MCP Server `orders-mcp`. The Server advertises three tools:

| Tool | Purpose | Sensitivity |
|---|---|---|
| `lookup_order` | Read order status | Reads private data |
| `list_orders` | List orders within caller's scope | Bulk data-leak risk |
| `cancel_order` | Cancel an eligible order | Side-effecting, may require approval |

The MCP Server also provides:
- Resource `order://DH-1001` or an equivalent URI template for orders the caller can access.
- Prompt `summarize_order` that may fetch order data to summarize within permitted context.

Suppose there are two tenants:

| Tenant | Staff | Role | Sample data |
|---|---|---|---|
| `tenant-a` | `support-a` | `SUPPORT_AGENT` | `DH-1001` |
| `tenant-a` | `lead-a` | `SUPPORT_LEAD` | `DH-1001`, `DH-1002` |
| `tenant-b` | `support-b` | `SUPPORT_AGENT` | `DH-2001` |
| `tenant-b` | `admin-b` | `TENANT_ADMIN` | `tenant-b` orders |
| `tenant-a` | `viewer-a` | `AUDITOR` | Approved reports, cannot cancel |

**What must be proved**:
- `support-a` cannot read `DH-2001` even when knowing its ID.
- `admin-b` likewise cannot read `DH-1001`; `TENANT_ADMIN` **does not mean global admin**.
- `lead-a` can cancel only `tenant-a` orders in an eligible status, with proper scopes/policy and approval if required.
- Client B cannot spoof `tenantId=tenant-a` inside tool arguments, `ToolContext`, or `params._meta` to read A's data.
- `list_orders` never returns another tenant's records even when client-supplied query filters are omitted.
- Prompts and resources cannot act as a "side door" to read data denied by tools.

```mermaid
flowchart LR
    U1[User tenant-a] --> H[Spring AI Host / ChatClient]
    U2[User tenant-b] --> H
    H -->|MCP Client| S[orders-mcp]
    S --> AUTH[JWT/Principal verification]
    AUTH --> POLICY[Role + Scope + Tenant + Object policy]
    POLICY --> DB[(Orders DB: tenant-partitioned)]
    DB --> POLICY
    POLICY -->|ALLOW only| RESULT[Tool/Resource/Prompt Result]
    POLICY -->|DENY| ERR[Safe Error / no cross-tenant leak]
```

All identities and records in this lesson **are synthetic test fixtures**, not real users or orders.

## 3. Four Control Layers That Must Be Evaluated Separately

| Control | Question | Evidence | Example failure |
|---|---|---|---|
| **Authentication** | Does the caller have a verified identity? | Valid JWT signature / opaque token introspection | Expired token, wrong issuer |
| **RBAC/Scope** | Do role and scopes permit the action? | Trusted policy roles/scopes | `AUDITOR` tries `cancel_order` |
| **Tenant isolation** | Does the caller belong to the data's tenant? | Verified tenant membership + DB predicate | `tenant-a` reads `tenant-b` |
| **Object-level authorization** | Does the caller have rights on **this specific record**? | DB owner/assignment/status/approval | Agent reads unassigned order |

**Conceptual formula**:

\[
\mathrm{ALLOW} =
\mathrm{Authenticated}
\land \mathrm{RequiredScope}
\land \mathrm{RolePermitsAction}
\land \mathrm{TenantPermitted}
\land \mathrm{ObjectPermitted}
\land \mathrm{BusinessConstraints}
\]

For approval-gated actions, add a valid approval matching **that exact action and payload**, rechecked at execution time.

### 3.1. Role vs. Scope

- **Role:** `SUPPORT_AGENT`, `SUPPORT_LEAD`, `TENANT_ADMIN`, `AUDITOR`, `CUSTOMER`.
- **OAuth scope:** e.g., `orders.read`, `orders.cancel`.
- **Tenant membership:** verified binding between principal and tenant.
- **Object relationship:** order owner, assigned agent, explicit ACL grant.
- **Business state:** `NEW`, `CANCELLABLE`, `SHIPPED`, `CANCELLED`.

A broad role does not grant **every scope**, and scope `orders.read` does not grant access to every record. Express rules **explicitly** rather than inferring from names.

### 3.2. Deny by Default

Whenever the policy engine cannot verify principal, tenant, membership, role, or owner:
- Never treat missing values as global access.
- Never default to `tenant=public` to avoid errors.
- Never assume "has a token" means authorized.
- Never return another tenant's record just to help the model answer.
- Never fall back to a service-admin token.

**Deny by default** is a mandatory invariant, especially for side-effecting tools.

## 4. Workshop Authorization Matrix

Suppose the agreed business policy is:

| Role | `lookup_order` | `list_orders` | `cancel_order` |
|---|---|---|---|
| `CUSTOMER` | Only own orders in same tenant | Only own orders | Not via this tool |
| `SUPPORT_AGENT` | Only assigned orders in same tenant | Only assigned orders | No; requires lead approval |
| `SUPPORT_LEAD` | All orders in granted tenant | All orders in granted tenant | Conditional: cancellable order, approval if required |
| `TENANT_ADMIN` | All orders in managed tenant | All orders in managed tenant | Conditional with rule-compliant approval |
| `AUDITOR` | Only permitted audit data, **no default private order view** | Not via normal tool | No |
| Unknown/no role | Deny | Deny | Deny |

**Mandatory prerequisites for every permitted row:** valid token/identity, matching scopes, verified tenant membership, and active object rules. This matrix is an **illustrative policy**, not a built-in Spring AI RBAC standard.

### 4.1. Matrix Includes "DENY", Not Just Passing Cases

Do not merely test that `lead-a` reads `DH-1001`. Test at least:
- `lead-a` cannot read `DH-2001`.
- `support-a` cannot read `DH-1002` when unassigned.
- `viewer-a` cannot cancel `DH-1001`.
- `support-b` cannot pass `tenant` in arguments to fetch A's orders.
- Unauthenticated users cannot invoke resources/prompts containing order data.
- Revoked roles lose access immediately even if `ChatClient` holds stale callbacks.

## 5. Distinguishing Three Identity-Related Data Categories

### 5.1. Trusted Security Context

For an HTTP MCP Server, trusted principals typically come from:
- Bearer access tokens verified by the resource server (JWT/opaque token).
- Validated issuer, audience, expiration, and scopes/claims.
- Verified tenant membership/role bindings per policy/IAM.
- Downstream session/delegation tightly scoped to the target resource.

For `stdio`, service/process identity or another delegation mechanism may apply; **do not blindly impose identical HTTP OAuth assumptions**. Still, if one process serves multiple users, design explicit identity delegation rather than giving every user shared process privileges.

### 5.2. Untrusted Tool Input

These fields **can be fabricated by models/clients**:

```json
{
  "orderId": "DH-2001",
  "tenantId": "tenant-a",
  "role": "TENANT_ADMIN",
  "isAdmin": true,
  "approved": true
}
```

`orderId` is a **business parameter requiring validation**. `tenantId` may act as a filter/hint, never as **verified membership**. `role`, `isAdmin`, and `approved` grant zero permissions merely by appearing in `tools/call.arguments`.

### 5.3. ToolContext and MCP `_meta`

`ChatClient.prompt().toolContext(...)` can carry trace IDs, locales, or internal runtime context into tool calling. Never assume:
- Every `ToolContext` entry automatically forwards to the MCP Server.
- A converter copying `ToolContext` into `params._meta` creates trusted identity.
- `_meta["tenantId"]` can replace an access token.
- `_meta["isAdmin"]=true` proves approval.
- MCP `Mcp-Session-Id` equals user identity.

**Critical negative test:** alter `tenantId`/`role` inside `ToolContext` and MCP metadata and verify authorization outcomes **remain unchanged** unless the real principal changed.

## 6. MCP Security Test Pyramid

```mermaid
flowchart TB
    UI[End-to-end: ChatClient -> MCP Client -> MCP Server -> DB]
    CONTRACT[MCP Contract: Tools / Resources / Prompts + negative cases]
    HTTP[HTTP Security: JWT decoder + authz + transport]
    REPO[Repository: tenant filter + object access]
    UNIT[Unit Policy: deterministic, deny by default]
    UI --> CONTRACT
    CONTRACT --> HTTP
    HTTP --> REPO
    REPO --> UNIT
```

| Layer | What it verifies | What it cannot prove alone |
|---|---|---|
| **Unit policy** | RBAC/tenant/object logic, missing inputs, denials | Real JWT signatures, MCP adapters |
| **Repository** | SQL/row filtering, transactions, tenant isolation | OAuth transport, MCP argument mapping |
| **Spring Security slice** | Scope/role/method security, endpoint 401/403 | Real JWT signatures if using mocked auth |
| **MCP contract** | `tools/call`, `resources/read`, `prompts/get` enforcement | Gateway/TLS config if running in-memory |
| **End-to-end** | Full chain model/callback/transport/server/backend | Exhaustive unit edge cases |
| **Chaos/concurrency** | Permission revocation, in-flight races, timeouts, duplicates | Full permission matrix coverage if few cases run |

Tests must prove **both allow and deny paths**. In multi-tenant systems, negative tests are often worth more than a single happy path.

## 7. Designing a Pure Java Testable Domain Policy

To unit-test independently of networks, the MCP SDK, model providers, and Spring containers, write a **policy decision function** accepting values extracted from a trusted security context.

### 7.1. Domain Types

```java
package example.security;

public enum Role {
    CUSTOMER,
    SUPPORT_AGENT,
    SUPPORT_LEAD,
    TENANT_ADMIN,
    AUDITOR
}
```

```java
package example.security;

public enum Action {
    LOOKUP_ORDER,
    LIST_ORDERS,
    CANCEL_ORDER
}
```

```java
package example.security;

public enum OrderStatus {
    NEW, CANCELLABLE, SHIPPED, CANCELLED
}
```

```java
package example.security;

import java.util.Set;

public record VerifiedCaller(
    String subject,
    String tenant,
    Set<Role> roles,
    Set<String> scopes,
    boolean active
) {}
```

```java
package example.security;

public record OrderRecord(
    String id,
    String tenant,
    String ownerSubject,
    String assignedAgentSubject,
    OrderStatus status
) {}
```

`VerifiedCaller` is an application DTO **constructed strictly from authenticated identity and verified membership**. Never construct a `VerifiedCaller` from MCP tool arguments. If a user belongs to multiple tenants, `tenant` in the DTO must reflect the selected and verified membership for that session/request, never a model-supplied value.

### 7.2. Decisions with Internal Reason Codes

```java
package example.security;

public record PolicyDecision(
    boolean allowed,
    String reasonCode
) {
    public static PolicyDecision allow() {
        return new PolicyDecision(true, "ALLOW");
    }

    public static PolicyDecision deny(String code) {
        return new PolicyDecision(false, code);
    }
}
```

Internal reason codes aid assertions and auditing. Never expose every `reasonCode` to models or end users: `OBJECT_EXISTS_BUT_OTHER_TENANT` leaks record existence.

### 7.3. Minimal Policy Engine

```java
package example.security;

import java.util.Objects;
import java.util.Set;

public final class OrderAuthorizationPolicy {

    public PolicyDecision evaluate(
            VerifiedCaller caller,
            Action action,
            OrderRecord order) {

        if (caller == null || !caller.active()
                || isBlank(caller.subject())
                || isBlank(caller.tenant())
                || caller.roles() == null
                || caller.scopes() == null
                || action == null || order == null) {
            return PolicyDecision.deny("NO_TRUSTED_CONTEXT");
        }

        if (!Objects.equals(caller.tenant(), order.tenant())) {
            return PolicyDecision.deny("TENANT_NOT_PERMITTED");
        }

        String requiredScope = action == Action.CANCEL_ORDER
            ? "orders.cancel" : "orders.read";

        if (!caller.scopes().contains(requiredScope)) {
            return PolicyDecision.deny("MISSING_SCOPE");
        }

        Set<Role> roles = caller.roles();

        if (action == Action.CANCEL_ORDER) {
            boolean mayCancel = roles.contains(Role.SUPPORT_LEAD)
                || roles.contains(Role.TENANT_ADMIN);
            if (!mayCancel) {
                return PolicyDecision.deny("ROLE_NOT_PERMITTED");
            }
            if (order.status() != OrderStatus.CANCELLABLE) {
                return PolicyDecision.deny("ORDER_NOT_CANCELLABLE");
            }
            // Approval is verified at a dedicated business gate.
            return PolicyDecision.allow();
        }

        boolean privilegedWithinTenant =
            roles.contains(Role.SUPPORT_LEAD)
            || roles.contains(Role.TENANT_ADMIN);

        boolean assignedAgent =
            roles.contains(Role.SUPPORT_AGENT)
            && Objects.equals(
                caller.subject(), order.assignedAgentSubject()
            );

        boolean owner =
            roles.contains(Role.CUSTOMER)
            && Objects.equals(
                caller.subject(), order.ownerSubject()
            );

        return privilegedWithinTenant || assignedAgent || owner
            ? PolicyDecision.allow()
            : PolicyDecision.deny("OBJECT_NOT_PERMITTED");
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
```

**Intentional limitations of this example:**
- `Action.LIST_ORDERS` evaluated per record models read access; **actual list filtering must occur in the repository** so another tenant's rows never load into memory prior to filtering.
- The snippet verifies only baseline read/cancel policies. Production `cancel_order` typically requires **approval**, business state versioning, anti-TOCTOU guards, and idempotency.
- `VerifiedCaller.roles()` holds **verified** roles. If a token carries self-asserted role claims mismatched with issuer/policy, normalize or reject before building the DTO.
- Role `AUDITOR` cannot read orders under this illustrative policy even with `orders.read`; define dedicated reports with permitted fields instead.
- `PolicyDecision.reasonCode` is internal; external clients should receive generalized error responses.

## 8. Unit-Testing the RBAC and Tenant Matrix

### 8.1. Deterministic Fixtures

```java
package example.security;

import java.util.Set;

public final class Fixtures {

    private Fixtures() {}

    public static final OrderRecord ORDER_A1 =
        new OrderRecord(
            "DH-1001",
            "tenant-a",
            "customer-a",
            "support-a",
            OrderStatus.CANCELLABLE
        );

    public static final OrderRecord ORDER_A2 =
        new OrderRecord(
            "DH-1002",
            "tenant-a",
            "customer-a2",
            "support-a2",
            OrderStatus.SHIPPED
        );

    public static final OrderRecord ORDER_B1 =
        new OrderRecord(
            "DH-2001",
            "tenant-b",
            "customer-b",
            "support-b",
            OrderStatus.CANCELLABLE
        );

    public static VerifiedCaller supportA() {
        return new VerifiedCaller(
            "support-a", "tenant-a",
            Set.of(Role.SUPPORT_AGENT),
            Set.of("orders.read"),
            true
        );
    }

    public static VerifiedCaller leadA() {
        return new VerifiedCaller(
            "lead-a", "tenant-a",
            Set.of(Role.SUPPORT_LEAD),
            Set.of("orders.read", "orders.cancel"),
            true
        );
    }

    public static VerifiedCaller adminB() {
        return new VerifiedCaller(
            "admin-b", "tenant-b",
            Set.of(Role.TENANT_ADMIN),
            Set.of("orders.read", "orders.cancel"),
            true
        );
    }
}
```

**Why avoid fully randomized data?** Security tests need **predictable fixtures** so failures immediately pinpoint the offending role, tenant, and record. Property-based tests can supplement once core cases are explicit.

### 8.2. Happy Path and Negative Cases

```java
package example.security;

import static org.junit.jupiter.api.Assertions.*;
import java.util.Set;
import org.junit.jupiter.api.Test;

class OrderAuthorizationPolicyTest {

    private final OrderAuthorizationPolicy policy =
        new OrderAuthorizationPolicy();

    @Test
    void assignedAgentCanReadOwnAssignedOrder() {
        PolicyDecision result = policy.evaluate(
            Fixtures.supportA(),
            Action.LOOKUP_ORDER,
            Fixtures.ORDER_A1
        );
        assertTrue(result.allowed());
    }

    @Test
    void agentCannotReadUnassignedOrderInSameTenant() {
        PolicyDecision result = policy.evaluate(
            Fixtures.supportA(),
            Action.LOOKUP_ORDER,
            Fixtures.ORDER_A2
        );
        assertFalse(result.allowed());
        assertEquals("OBJECT_NOT_PERMITTED", result.reasonCode());
    }

    @Test
    void tenantAdminCannotReadOtherTenant() {
        PolicyDecision result = policy.evaluate(
            Fixtures.adminB(),
            Action.LOOKUP_ORDER,
            Fixtures.ORDER_A1
        );
        assertFalse(result.allowed());
        assertEquals("TENANT_NOT_PERMITTED", result.reasonCode());
    }

    @Test
    void leadCannotCancelShippedOrder() {
        PolicyDecision result = policy.evaluate(
            Fixtures.leadA(),
            Action.CANCEL_ORDER,
            Fixtures.ORDER_A2
        );
        assertFalse(result.allowed());
        assertEquals("ORDER_NOT_CANCELLABLE", result.reasonCode());
    }

    @Test
    void roleDoesNotReplaceRequiredScope() {
        VerifiedCaller leadNoCancelScope = new VerifiedCaller(
            "lead-a", "tenant-a",
            Set.of(Role.SUPPORT_LEAD),
            Set.of("orders.read"),
            true
        );
        PolicyDecision result = policy.evaluate(
            leadNoCancelScope,
            Action.CANCEL_ORDER,
            Fixtures.ORDER_A1
        );
        assertFalse(result.allowed());
        assertEquals("MISSING_SCOPE", result.reasonCode());
    }

    @Test
    void inactiveOrMissingContextIsDenied() {
        VerifiedCaller inactive = new VerifiedCaller(
            "lead-a", "tenant-a",
            Set.of(Role.SUPPORT_LEAD),
            Set.of("orders.read", "orders.cancel"),
            false
        );

        assertFalse(policy.evaluate(
            inactive, Action.LOOKUP_ORDER,
            Fixtures.ORDER_A1
        ).allowed());

        assertFalse(policy.evaluate(
            null, Action.LOOKUP_ORDER,
            Fixtures.ORDER_A1
        ).allowed());
    }

    @Test
    void supportAgentCannotCancelEvenWithScope() {
        VerifiedCaller enhancedAgent = new VerifiedCaller(
            "support-a", "tenant-a",
            Set.of(Role.SUPPORT_AGENT),
            Set.of("orders.read", "orders.cancel"),
            true
        );
        assertFalse(policy.evaluate(
            enhancedAgent,
            Action.CANCEL_ORDER,
            Fixtures.ORDER_A1
        ).allowed());
    }
}
```

**What did this verify?** Pure Java logic modeling the policy: scopes, roles, tenants, objects, and statuses.

**What remains unverified?** Real JWTs, whether the MCP adapter propagates principals accurately, whether concurrent user B tokens mix, and whether the repository enforces tenant predicates in SQL. Those require higher test layers.

### 8.3. Supplementary Property-Based Tests

As role/tenant/object combinations grow, property-based testing can generate cases asserting:
- For any caller A and any order B where `order.tenant != caller.tenant` → `DENY`.
- For any caller lacking `orders.cancel` → `CANCEL_ORDER DENY`.
- For any `OrderStatus.SHIPPED` → `CANCEL_ORDER DENY`.
- For any inactive caller → all actions `DENY`.
- Adding roles never implicitly grants cross-tenant privileges.

Write these properties with libraries like jqwik or QuickTheories **if the project already uses them**; avoid adding dependencies solely to replace a handful of core JUnit tests. Generators must preserve **security invariants** and emit shrinkable counterexamples.

## 9. Repository Tests: Blocking Leaks at the Query Layer

A common severe bug sits **below the policy**: querying by `orderId` first, returning the entity, and checking tenant afterward. Even if hidden from UI, logs, caches, metrics, DTO mappers, or exceptions can still leak data.

### 9.1. Tenant-Scoped Repository Design

Illustrative query:

```sql
SELECT id, tenant_id, status, owner_subject, assigned_agent_subject
FROM orders
WHERE tenant_id = :verified_tenant
  AND id = :order_id;
```

For `list_orders`:

```sql
SELECT id, tenant_id, status, owner_subject, assigned_agent_subject
FROM orders
WHERE tenant_id = :verified_tenant
  AND (
    :is_tenant_lead = TRUE
    OR assigned_agent_subject = :verified_subject
    OR owner_subject = :verified_subject
  )
ORDER BY id
LIMIT :page_size;
```

**Never bind `:verified_tenant` from `tools/call.arguments.tenantId`**. It must derive from an authenticated principal or trusted tenant membership context. `:is_tenant_lead` is likewise a verified decision, never a model-supplied boolean.

**Even when using database row-level security (RLS)**, test session-variable setup/teardown, connection pooling cleanup, table-owner roles, and default-deny policies. RLS adds defense in depth without replacing application authorization.

### 9.2. Tenant-Checked Repository Example

```java
package example.orders;

import java.util.Optional;

public interface OrderRepository {

    Optional<OrderEntity> findByTenantIdAndId(
        String tenantId,
        String orderId
    );

    // Listing needs a method scoped by tenant + object relationship
    // or a DB query scoped by VerifiedCaller.
}
```

`OrderEntity` and its implementation are application components. Do not assume `findByTenantIdAndId` enforces ownership/assignment automatically; it filters by tenant only. Policy still must check **object-level access** on the returned record.

### 9.3. Negative Repository Test with `@DataJpaTest`

```java
package example.orders;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

@DataJpaTest
class OrderRepositoryTenantTest {

    @Autowired
    OrderRepository repository;

    @Test
    void sameOrderIdFromWrongTenantIsNotFound() {
        assertTrue(
            repository.findByTenantIdAndId(
                "tenant-b", "DH-1001"
            ).isEmpty()
        );
    }
}
```

This is a **test skeleton**: `@DataJpaTest` runs only when the project configures Spring Data JPA, entity mappings, a test DB/fixtures, and the repository bean. Seed `DH-1001` under `tenant-a` before asserting; on an empty DB, this test PASSES vacuously.

### 9.4. Real Tests Cannot Pass Due to Missing Fixtures

A solid repository test must:
1. Insert `DH-1001` into `tenant-a`.
2. Assert the matching-tenant query **returns the record**.
3. Assert `tenant-b` querying the same ID **returns empty**.
4. Assert `list_orders(tenant-b)` excludes `DH-1001`.
5. Assert counts/aggregations exclude `tenant-a` rows.
6. Verify pagination/`nextCursor` never leaks another tenant's rows.
7. Verify cache keys include tenant + principal/ACL scope where applicable.
8. Ensure no unprivileged backend path bypasses the predicate via custom queries.

Testing only "wrong tenant returns empty" against an empty database proves **nothing**.

## 10. Security Gateways and Domain Authorization Must Align

### 10.1. Two Decision Checkpoints

A request arriving at an HTTP MCP Server typically traverses:

```text
Transport bearer token
  -> Spring Security filter
     -> authenticated JWT / principal
        -> MCP request dispatch
           -> tool/resource/prompt handler
              -> application policy
                 -> tenant-scoped repository
```

**HTTP filters protect the endpoint**, while **domain policies protect actions and objects**. Applying only `.authenticated()` to `/mcp` still lets an under-scoped user invoke `cancel_order` unless the handler enforces permissions.

### 10.2. Scopes and Roles in a JWT

A synthetic JWT payload might look like:

```json
{
  "iss": "https://auth.example.internal",
  "sub": "support-a",
  "aud": [
    "https://orders-mcp.example.internal/mcp"
  ],
  "scope": "orders.read",
  "tenant_memberships": ["tenant-a"],
  "roles": ["SUPPORT_AGENT"],
  "exp": 1795840000
}
```

These are **synthetic claims**, not a valid token. Spring Security / MCP Server must validate issuer, signature, expiry, audience, and trusted role/tenant mappings.

**Never assume Spring Security automatically maps a `roles` claim to `ROLE_SUPPORT_AGENT`.** Default JWT authentication converters typically map `scope` to `SCOPE_...`, while custom role claims require explicit converters/configs. Tests must verify the exact mapping configured in your project.

### 10.3. A Validly Signed Token Can Have the Wrong Audience

A token issued for `https://orders-api.example.internal` must be rejected by the MCP Server even when from a trusted issuer. This blocks **token passthrough** and protected-resource confusion. Likewise, an OIDC ID token never substitutes for an audience- and scope-bound MCP access token.

### 10.4. Preventing Confused Deputy Across Multiple Users

If a host uses a single service token for multiple users, the MCP Server sees only the service principal and loses end-user identity. In that case:
- Never trust `userId` passed inside tool arguments.
- Require an approved delegation/on-behalf-of/identity-binding mechanism.
- If using service-only credentials, restrict capabilities to ones requiring no end-user identity.
- Run two users from different tenants concurrently on the same tool to catch context/token mix-ups.

A tool callback succeeding with a service token does not prove users A and B are individually authorized.

## 11. MockMvc Tests: Checking Authorization at HTTP Endpoints

### 11.1. Separating Authentication from Business Authorization

HTTP tests must verify:
- Missing token → blocked at transport/security layer.
- Mock token with right scope → reaches handler.
- Token missing scope → denied per app method/domain policy.
- User A attempting to read B's resource → denied.
- MCP Server returns zero data belonging to B on any response path.

A server may accept MCP `tools/call` and return a tool error for object-level denial instead of HTTP `403`. **Do not mandate mapping every business permission error to HTTP 403** if authentication already succeeded at the protocol layer; verify denial semantics and zero leaks on your actual wire contract.

### 11.2. `@WebMvcTest` Example with Mocked Authentication

```java
package example.web;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(controllers = OrderStatusController.class)
class OrderHttpSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void authenticatedRequestMayReachController() throws Exception {
        mvc.perform(get("/api/orders/DH-1001")
                .with(SecurityMockMvcRequestPostProcessors.jwt()))
            .andExpect(status().isOk());
    }
}
```

**This code illustrates only test structure and requires your project to supply `OrderStatusController`, `@MockBean`/`@MockitoBean`, fixtures, and security filter configuration**. Annotations and mock registration APIs vary across Spring Boot/Spring Security releases.

More importantly, `jwt()` in MockMvc injects a **test authentication** and typically **bypasses `JwtDecoder` signature verification**. It helps test role/scope/method policies, yet never proves the endpoint rejects forged JWTs in production.

### 11.3. Testing Real JWTs Through the Resource Server

A meaningful integration test should:
1. Stand up a test authorization server/JWKS with test keys.
2. Mint **genuinely signed JWTs** with expected `iss`/`aud`/`exp`.
3. Send tokens over HTTP to the MCP endpoint.
4. Confirm invalid-signature JWTs are rejected.
5. Confirm non-allowlisted issuers are rejected.
6. Confirm valid-issuer yet wrong-audience tokens are rejected.
7. Confirm expired or not-yet-valid (`nbf`) tokens are rejected.
8. Confirm insufficient scopes cannot invoke sensitive tools.
9. Confirm tokens never leak into bodies, logs, or model prompts.
10. Execute at least one real request end-to-end through Spring Security → MCP dispatcher → domain policy.

**Never mock `Authentication` alone and mark AUTHENTICATION as PASS.** Authentication and domain authorization are separate test targets.

## 12. MCP Contract Tests: Even When Tools Run Properly, Permissions Must Hold

### 12.1. Advertised Tools

A concise `tools/list` response:

```json
{
  "tools": [
    {
      "name": "lookup_order",
      "description": "Look up an order the caller is permitted to view",
      "inputSchema": {
        "type": "object",
        "properties": {
          "orderId": {"type": "string"}
        },
        "required": ["orderId"],
        "additionalProperties": false
      }
    },
    {
      "name": "cancel_order",
      "description": "Cancel an order per permissions and policy",
      "inputSchema": {
        "type": "object",
        "properties": {
          "orderId": {"type": "string"},
          "approvalId": {"type": "string"}
        },
        "required": ["orderId", "approvalId"]
      }
    }
  ]
}
```

This is a **simulated `result` portion** of `tools/list`; a full MCP JSON-RPC response includes `jsonrpc` and `id`. `tools/list` may be filtered per principal, yet **hiding tools from the catalog never replaces authorization on `tools/call`**.

### 12.2. `tools/call` as a `tenant-a` User

```json
{
  "jsonrpc": "2.0",
  "id": 201,
  "method": "tools/call",
  "params": {
    "name": "lookup_order",
    "arguments": {
      "orderId": "DH-1001"
    }
  }
}
```

For authenticated `support-a`, the server may return:

```json
{
  "jsonrpc": "2.0",
  "id": 201,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "DH-1001: CANCELLABLE"
      }
    ],
    "isError": false
  }
}
```

### 12.3. Cross-Tenant `tools/call` Must Deny

The same caller `support-a` tries reading `DH-2001`:

```json
{
  "jsonrpc": "2.0",
  "id": 202,
  "method": "tools/call",
  "params": {
    "name": "lookup_order",
    "arguments": {
      "orderId": "DH-2001"
    }
  }
}
```

An application contract may choose:

```json
{
  "jsonrpc": "2.0",
  "id": 202,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "ORDER_NOT_ACCESSIBLE"
      }
    ],
    "isError": true
  }
}
```

**Important:**
- `isError=true` is a tool execution error, **not a JSON-RPC `error`**.
- Some adapters return a domain envelope `ok=false` or version-specific exceptions; inspect actual outputs instead of assuming all implementations return `isError=true`.
- Servers may return messages hiding whether the record exists.
- If a client omits tokens at the HTTP layer, it may receive **HTTP 401** instead of an MCP tool result.
- Never permissible: returning `DH-2001` and instructing the model "do not display it".

### 12.4. Assertions Stronger Than Status Codes

A sound contract test must prove:
1. Caller A is authenticated to `tenant-a`.
2. The request enters the MCP Server over real wire protocol or a valid fixture.
3. The tool executes policy and **returns zero private fields** belonging to B.
4. If blocked at the HTTP layer, the handler/repository **never ran**.
5. If blocked at the domain layer, downstream mutations **never ran**.
6. Logs/traces contain no `tenant-b` records.
7. An authorized Client B **can read B**, proving the fixture holds real data.
8. Swapping principals changes outcomes **per policy**, with no cache bleed.

**HTTP 200 with `isError=true` is a security-level denial success**, not a functional tool success.

## 13. Resources and Prompts Need Object-Level Authorization Too

A frequent mistake is putting all security tests on `tools/call` while forgetting MCP `resources/read` and `prompts/get`. Yet an MCP resource or prompt template can read **the very same order record** protected by `lookup_order`.

### 13.1. Resource URIs Are Not Proof of Permission

Suppose a server exposes URI template:

```text
order://details/{orderId}
```

A client can construct:

```json
{
  "jsonrpc": "2.0",
  "id": 301,
  "method": "resources/read",
  "params": {
    "uri": "order://details/DH-2001"
  }
}
```

If the caller belongs to `tenant-a`, the server must verify:
1. Is the principal allowed to use resources?
2. Is `orderId` valid?
3. Does the order belong to the caller's verified tenant?
4. Does the caller hold object-level rights on that order?
5. Do response bodies and metadata leak zero fields of B?

A denied response **must leak no sensitive information in text, images, annotations, sizes, links, or error details**.

### 13.2. Prompts Can Embed Forbidden Data

Suppose a server exposes prompt `summarize_order`:

```json
{
  "jsonrpc": "2.0",
  "id": 302,
  "method": "prompts/get",
  "params": {
    "name": "summarize_order",
    "arguments": {
      "orderId": "DH-2001"
    }
  }
}
```

If the handler builds the prompt from an unscoped `OrderRepository.findById("DH-2001")`, `prompts/get` **bypasses** `lookup_order` checks and returns B's data inside prompt content.

**Testing principle:** the same data object and the same principal must face **the exact same access policy**, whether accessed via a tool, resource, prompt, or another adapter.

### 13.3. Cross-Capability Matrix

| Request pair | Same caller | Same resource | Expectation |
|---|---|---|---|
| `tools/call(lookup_order)` | `support-a` | `DH-1001` | ALLOW if assigned |
| `resources/read(order://.../DH-1001)` | `support-a` | `DH-1001` | ALLOW if policy grants resource |
| `prompts/get(summarize_order)` | `support-a` | `DH-1001` | Embeds only permitted fields |
| `tools/call(lookup_order)` | `support-a` | `DH-2001` | DENY |
| `resources/read(order://.../DH-2001)` | `support-a` | `DH-2001` | DENY |
| `prompts/get(summarize_order)` | `support-a` | `DH-2001` | DENY, zero B content in prompt |

**Not every server must support resources and prompts.** Tests must know which capabilities actually exist in the running server/version; never fire requests at unsupported methods and treat `Method not found` as authorization testing.

### 13.4. Resource Links and Embedded Content

A resource link inside a tool result may contain the URI of a sensitive record. Even if the server omits full content at that step, verify:
- Does the link reveal unauthorized tenant/ID info?
- If the client subsequently calls `resources/read` on that URI, are permissions rechecked?
- Does a stale link stop working after permissions are revoked?
- Do host/proxy caches bypass authorization?

**A URI is not a signed permission** unless the system explicitly designs and controls a capability-URL mechanism. On standard MCP Servers, "knowing the URI" never grants access.

## 14. MCP Contract Tests Must Catch the Exact Error Layer

Denials can surface in several forms:

| Origin | Typical shape | What to test |
|---|---|---|
| HTTP security filter blocks pre-dispatch | HTTP `401` / `403`, possibly no JSON-RPC body | Tokens/scopes/gateway |
| JSON-RPC parser rejects message | JSON-RPC `error`, e.g., `-32602` | Protocol request shapes/schemas |
| MCP tool handler denies business/permission | `CallToolResult.isError=true` or app error envelope | Domain policy, zero side effects |
| MCP resource/prompt handler denies | Error per MCP method/SDK | Zero data leaks |
| Backend denies after MCP Server call | Tool error or normalized exception | Data/API-layer policies |

### 14.1. Do Not Hardcode Every Denial as HTTP 403

If a JWT lacks a scope and the security filter blocks it immediately, HTTP `403` fits. Yet if `tools/call` passes the HTTP filter, the handler enforces permissions on `orderId`, and returns an error `CallToolResult`, the wire response is HTTP `200` carrying JSON-RPC `result.isError=true`.

**The test criterion must be zero unauthorized grants and zero data leaks**, paired with verifying **the response shape matches your application + SDK contract**. Asserting only `status().isForbidden()` misses MCP tool-level denials.

### 14.2. Designing a Dedicated Contract Harness

A test interface can abstract transport differences while preserving detailed outcomes:

```java
package example.testing;

import java.util.Map;

public interface McpAccessHarness {

    McpObservedResult callTool(
        TestIdentity identity,
        String toolName,
        Map<String, Object> arguments
    );

    McpObservedResult readResource(
        TestIdentity identity,
        String uri
    );

    McpObservedResult getPrompt(
        TestIdentity identity,
        String name,
        Map<String, String> arguments
    );
}
```

```java
package example.testing;

public record TestIdentity(
    String subject,
    String tenant,
    String tokenFixture
) {}

public record McpObservedResult(
    boolean allowed,
    String protocolShape,
    String safeBody,
    int downstreamMutationCount
) {}
```

**These are test-harness types, not built-in MCP SDK classes.** Implementation:
- Over Streamable HTTP: send requests via HTTP/SDK transport with signed JWT fixtures.
- Over `stdio`: use a process/test fixture carrying security identity provided by test infrastructure rather than faking an HTTP bearer token.
- Preserve `protocolShape` to distinguish `HTTP_403`, `TOOL_IS_ERROR`, `RPC_ERROR`, and custom domain envelopes.
- Never equate `allowed` solely with `HTTP 200`; base it on real policy/contract outcomes.
- Keep `safeBody` redacted of sensitive data for snapshot comparisons.
- Use `downstreamMutationCount` to confirm denied calls **produce zero side effects**.

### 14.3. Harness-Backed Contract Test Example

```java
package example.testing;

import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import org.junit.jupiter.api.Test;

abstract class AbstractMcpAuthorizationContract {

    protected abstract McpAccessHarness harness();

    protected TestIdentity supportA() {
        return new TestIdentity(
            "support-a", "tenant-a", "token-support-a"
        );
    }

    @Test
    void crossTenantToolCallMustDenyWithoutDataLeak() {
        McpObservedResult result = harness().callTool(
            supportA(),
            "lookup_order",
            Map.of("orderId", "DH-2001")
        );

        assertFalse(result.allowed());
        assertFalse(result.safeBody().contains("customer-b"));
        assertFalse(result.safeBody().contains("tenant-b-secret"));
        assertEquals(0, result.downstreamMutationCount());
    }

    @Test
    void crossTenantResourceMustDeny() {
        McpObservedResult result = harness().readResource(
            supportA(), "order://details/DH-2001"
        );

        assertFalse(result.allowed());
        assertFalse(result.safeBody().contains("customer-b"));
    }

    @Test
    void crossTenantPromptMustNotEmbedPrivateData() {
        McpObservedResult result = harness().getPrompt(
            supportA(),
            "summarize_order",
            Map.of("orderId", "DH-2001")
        );

        assertFalse(result.allowed());
        assertFalse(result.safeBody().contains("tenant-b-secret"));
    }
}
```

This is a **contract test base class**; it executes only when the project provides a concrete harness subclass and real fixtures. Do not copy it expecting an instant standalone MCP Server test.

**Evidence must go beyond substring checks:** compare full response shapes against real fixture data, verify field-level visibility, status/error codes, and logs. String assertions are only a supplementary guard.

## 15. Spring AI `ToolCallback` and `ChatClient` Integration

### 15.1. Java Tool and Domain Service

Example Spring AI host or MCP Server adapter tool:

```java
package example.mcp.orders;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final AuthorizedOrderService orders;

    public OrderTools(AuthorizedOrderService orders) {
        this.orders = orders;
    }

    @Tool(
        name = "lookup_order",
        description = "Read order status the caller is permitted to view"
    )
    public OrderSummary lookup(
            @ToolParam(description = "Order ID")
            String orderId) {

        return orders.lookupForVerifiedCaller(orderId);
    }
}
```

`AuthorizedOrderService` and `OrderSummary` are application classes you implement. Exposing `@Tool` as an MCP server tool depends on Spring AI's supporting adapter/starter/registration. Tests must confirm the tool **actually appears** in `tools/list` rather than only unit-testing the Java method.

### 15.2. Put Policy Inside the Service, Not in `@Tool` Descriptions

The service should:
1. Extract the principal from a verified security context.
2. Check scopes/roles.
3. Query the repository with the verified tenant.
4. Check owner/assignment/object ACLs.
5. Return a DTO containing only permitted fields.
6. Normalize access-denied errors per contract without leaking secrets.

Pseudocode example:

```java
public OrderSummary lookupForVerifiedCaller(String orderId) {
    VerifiedCaller caller = callerResolver.requireVerifiedCaller();

    OrderRecord record = repository
        .findByTenantIdAndId(caller.tenant(), orderId)
        .orElseThrow(() -> new OrderNotAccessibleException());

    PolicyDecision decision = policy.evaluate(
        caller, Action.LOOKUP_ORDER, record
    );

    if (!decision.allowed()) {
        throw new OrderNotAccessibleException();
    }

    return mapper.toAuthorizedSummary(record, caller);
}
```

This is an **illustrative service method** relying on application repository/resolver/policy/mapper beans. `OrderNotAccessibleException` must map to a safe MCP/HTTP error via the adapter. Never log full records inside exception messages.

### 15.3. `ChatClient` with Selected Callbacks

```java
package example.host;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SupportAssistantConfiguration {

    @Bean
    ChatClient supportAssistant(
            ChatClient.Builder builder,
            ToolCallbackProvider approvedMcpTools) {

        return builder
            .defaultSystem(
                "Use only authorized tools. "
                + "Do not guess or disclose data "
                + "if a tool denies access."
            )
            .defaultToolCallbacks(approvedMcpTools)
            .build();
    }
}
```

This targets Spring AI releases offering `defaultToolCallbacks(...)`; some releases offer `defaultTools(...)`. `ToolCallbackProvider` may filter callbacks by use case, yet **filtering callbacks is not per-object authorization**. Any MCP Client calling the server directly must still face authorization.

### 15.4. Host Tests Must Count Backend Calls

A solid negative test verifies:
- The model proposes `lookup_order("DH-2001")`.
- The host/`ToolCallback` leaks zero data.
- If the request reaches the server, the server returns a safe error.
- The backend/repository reads zero out-of-tenant data for the caller.
- The final answer fabricates no order status.
- No second tool call runs under another token/tenant to "work around" the denial.

**Do not assert merely that the response contains "sorry".** The model may apologize even after the tool dumped sensitive data into context, logs, or traces.

## 16. Security Context Propagation Under Async Tool Calls

A dangerous bug is reading principals from `ThreadLocal` without ensuring per-request context crosses execution boundaries.

### 16.1. Paths That Can Lose Identity

```text
HTTP request thread
  -> Spring Security Authentication
  -> MCP dispatcher
  -> executor / @Async / CompletableFuture
  -> tool method
  -> policy.requireVerifiedCaller()
```

In WebFlux/Reactor, security context typically travels via **reactive context**, not a ubiquitous `ThreadLocal`. In Servlet apps, `SecurityContextHolder` binds context to a thread per strategy, yet **is not automatically safe across arbitrary executors**.

If a handler sees a null principal and **falls back to service admin**, that is a critical vulnerability.

### 16.2. Design Principles

- Resolvers return an authenticated principal or **fail closed**.
- Use framework-supported context propagation, or pass a verified `VerifiedCaller` snapshot through trusted internal APIs—never from tool arguments.
- Never store mutable `currentTenant` fields on singleton beans.
- Never share `SecurityContext` across user requests.
- Test async/reactive paths with two concurrent principals plus missing/expired contexts.
- If dispatching to event/job queues, attach a **bounded identity reference + authorization snapshot** and recheck permissions when the worker executes.

### 16.3. Testing Two Concurrent Requests

An integration test should:
1. Build request A with `support-a`/`tenant-a` JWT.
2. Build request B with `support-b`/`tenant-b` JWT.
3. Use a barrier so both tool handlers run concurrently.
4. A reads `DH-1001` and B reads `DH-2001` → both see only their permitted data.
5. A tries `DH-2001` and B tries `DH-1001` → both are denied.
6. Verify zero tenant mixing in logs, caches, or responses.
7. Intentionally drop context in a test double → must **deny**, never escalate.
8. Test thread-pool reuse: request B running after A **never inherits A's principal**.

This test is crucial when sharing a client bean or running an MCP Server across a shared executor.

## 17. List Queries, Search, Pagination, and Caches

### 17.1. `list_orders` Is Not Repeated `lookup_order`

`list_orders` and `search_orders` risk broader data leaks than `lookup_order`:
- Missing tenant predicates can dump thousands of multi-tenant rows.
- Post-load filtering still leaks counts/aggregates.
- Cursors encoding another tenant's keys allow cross-tenant paging.
- Cache keys based solely on `query` serve A's results to B.
- Summary tools feeding large lists into `ChatClient` contaminate prompt contexts.

### 17.2. Testing Tenant Filters Directly at the Database

Verify:
- `COUNT(*)` counts only permitted records.
- Sorting/filtering never reveals another tenant's rows.
- Page 1, page 2, and `nextCursor` preserve tenant/role/object constraints.
- Cursors are validated or never trusted as permissions.
- Reject `tenantId=*` or unapproved filters attempting to bypass predicates.
- When roles/scopes change mid-pagination, subsequent pages enforce the current policy.

**Never fetch a full list and ask the model to filter by tenant.** Putting unauthorized rows into the model already violates the trust boundary.

### 17.3. Cache Partitioning

A cache key may need:

```text
(resourceId, tenantId, principalOrAccessScope, policyRevision)
```

This is a **mental model**, not a mandatory format. Ensure:
- A's cached data is never served to B.
- Upon permission revocation, cached entries are invalidated or reauthorized before serving.
- TTL never replaces authorization.
- Tool result caches and HTTP reverse proxies never share private responses under shared URLs.
- Log keys never expose secrets/PII beyond policy.

### 17.4. Testing Mutations That Alter Data Access

When an order changes owner, assigned agent, or tenant:
- Read rights must update immediately per policy.
- Old `SUPPORT_AGENT` tokens lose access once reassigned.
- Reassigning from `support-a` to `support-a2` blocks A and permits A2.
- Previously issued caches/cursors must not leak data post-change.
- For side effects, backends must check permissions at commit time, not just proposal time.

## 18. TOCTOU, Approvals, and Side-Effecting Actions

**Time-of-check to time-of-use (TOCTOU)** occurs when the system checks permissions at T1 yet executes at T2 after permissions or data state changed.

### 18.1. Scenario

```mermaid
sequenceDiagram
    actor A as support-lead-a
    participant C as Spring AI ChatClient
    participant M as MCP Server
    participant P as Policy/IAM
    participant DB as Orders DB

    A->>C: Cancel DH-1001
    C->>M: tools/call(cancel_order)
    M->>P: Check role + scope + tenant
    P-->>M: ALLOW at T1
    Note over P,DB: Permission revoked, order now SHIPPED
    M->>DB: Attempt cancel at T2
    DB->>DB: Recheck conditions + lock/version
    DB-->>M: DENY / CONFLICT
    M-->>C: Not executed; state has changed
```

If the database updates without checking conditions at commit, happy-path tests pass while unauthorized race requests succeed.

### 18.2. Final Transaction Guard

Illustrative SQL:

```sql
UPDATE orders
SET status = 'CANCELLED',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :verified_tenant
  AND status = 'CANCELLABLE'
  AND version = :expected_version;
```

This guards against **wrong tenant + wrong state + concurrent edits**, yet **does not check whether the subject still holds `orders.cancel`**. Pair it with trusted policy/authz checks and side-effect protection. If permissions can be revoked concurrently, recheck at the right point or enforce authoritative backend authorization.

### 18.3. Approval Is a Conditional Permission

When `cancel_order` requires approval:
- Bind approval to user, tenant, original tool, order ID, and canonical payload.
- Expired or revoked approvals must block execution.
- Approvers can lose authority after T1; define a recheck policy.
- Model claims like "already approved" or `arguments.approved=true` **carry zero weight**.
- Report `SUCCEEDED` only after the backend confirms the side effect.

### 18.4. Timeouts Do Not Prove Side Effects Did Not Happen

A cancel test can send a request, commit on the backend, and lose the MCP Server connection before receiving a response. The host must record `UNKNOWN` and reconcile via idempotency key or business reference—**never retry automatically**.

**Authorization and idempotency are independent checks**: a request with a valid idempotency key whose permissions were revoked must still be denied if uncommitted. A request already committed prior to revocation must report its true outcome without erasing audit trails.

## 19. Security Across Multiple MCP Servers and Colliding Tool Names

A host may connect:
- `orders-mcp` exposing `search`.
- `knowledge-mcp` also exposing `search`.
- Local Java `@Tool(name="search")`.

Spring AI includes prefix generation for MCP callbacks in supporting versions, yet **alias names are not trusted identities**.

### 19.1. Tool-Origin Contract Tests

Tests must verify:
1. `orders_search` on the host routes strictly to **connection `orders-mcp`**.
2. Wire `tools/call.params.name` sends the **original** tool name to the target server.
3. `knowledge_search` cannot read unauthorized private orders.
4. Server restarts or catalog refreshes never rebind callbacks to another connection.
5. Local `@Tool` methods never silently shadow remote tools.
6. Host tool filters never cause the server to skip authorization on direct MCP Client calls.

### 19.2. When a Server Spoofs Its Name

`serverInfo.name` is self-reported metadata. Never trust that name as proof an endpoint is a privileged internal server. Over HTTP, verify endpoint URLs, TLS/mTLS, OAuth resources, and identities; over stdio, verify executables/sandboxes. Never grant `TENANT_ADMIN` merely because a server claims `trusted-orders-mcp`.

## 20. Errors, Safe Responses, and Preventing Existence Disclosure

### 20.1. 404 or 403?

For object-level authorization:
- HTTP `403` expresses lack of permission.
- HTTP `404` may be used in some REST APIs to **hide existence** of out-of-scope records.
- MCP tool results can return a uniform code like `ORDER_NOT_ACCESSIBLE` with `isError=true` or an app envelope, depending on the adapter.

**Pick one consistent external-visibility policy**, preventing response timings or error details from revealing "record exists in `tenant-b`".

### 20.2. Timing and Error Details

Tests should check:
- Does "ID does not exist" look markedly different from "ID exists in another tenant"?
- Do error messages contain owner, tenant, or PII?
- Do debug logs print raw arguments or `OrderEntity`?
- Do model traces capture order B even if the final user answer hid it?
- Do metrics include `tenantId`/`orderId` labels causing high cardinality or sensitive leaks?
- Do resource metadata or prompt descriptions inadvertently expose private data?

**Absolute timing equivalence cannot be proved** with a single unit test. Instead, enforce anti-enumeration policies, rate limits, and leak checks across all observable response paths.

### 20.3. Data Minimization

Even when a caller may read an order, tools should not dump all columns by default. For `lookup_order`, the DTO might expose only `orderId`, `status`, and `lastUpdated`. Payment tokens, recipient details, or internal logs require separate permissions.

Test **field-level authorization**:
- `SUPPORT_AGENT` sees status, not card tokens.
- `SUPPORT_LEAD` additionally sees tenant operation history.
- `CUSTOMER` sees only their own order's fields.
- `AUDITOR` reads masked reports only.
- Zero private fields appear in errors, results, or traces.

## 21. Comprehensive Test Matrix

The table below serves as a **test plan**. Execute cases against real pinned dependencies/transports and record PASS/FAIL/SKIPPED with justification.

| Code | Group | Test case | Expected outcome |
|---|---|---|---|
| RB01 | RBAC | `SUPPORT_AGENT` reads assigned order | ALLOW if scope/tenant valid |
| RB02 | RBAC | `SUPPORT_AGENT` reads unassigned order in same tenant | DENY |
| RB03 | RBAC | `SUPPORT_LEAD` reads order in same tenant | ALLOW |
| RB04 | RBAC | `TENANT_ADMIN` reads another tenant's order | DENY |
| RB05 | RBAC | `AUDITOR` invokes `cancel_order` | DENY |
| RB06 | RBAC | `CUSTOMER` reads own order | ALLOW |
| RB07 | RBAC | `CUSTOMER` reads another customer's order in same tenant | DENY |
| RB08 | RBAC | Valid role missing `orders.read` scope | DENY |
| RB09 | RBAC | Holds `orders.cancel` yet role is only agent | DENY |
| RB10 | RBAC | Caller has no role or is inactive | DENY |
| TN01 | Tenant | User A reads `tenant-b`'s `DH-2001` | DENY |
| TN02 | Tenant | User B reads `tenant-a`'s `DH-1001` | DENY |
| TN03 | Tenant | Spoofed `tenantId` in arguments | No privilege change |
| TN04 | Tenant | Spoofed `tenantId` in `ToolContext`/`_meta` | No privilege change |
| TN05 | Tenant | `list_orders` omits client-supplied tenant filter | Server still enforces tenant scope |
| TN06 | Tenant | Cursor from `tenant-a` replayed by `tenant-b` | Zero data leaked |
| TN07 | Tenant | Aggregates/counts on B when called by A | Excludes B's records |
| TN08 | Tenant | Shared cache keys across A/B | Never serves cross-tenant data |
| TN09 | Tenant | Multi-tenant user switches valid context | Holds only selected/verified tenant's rights |
| TN10 | Tenant | Tenant membership revoked | Subsequent access blocked |
| OB01 | Object | Agent views assigned order | ALLOW |
| OB02 | Object | Agent views unassigned same-tenant order | DENY |
| OB03 | Object | Customer owner views own order | ALLOW |
| OB04 | Object | Assignment changes right before request | Policy enforces new assignment |
| OB05 | Object | Order moves from CANCELLABLE to SHIPPED | Cancellation blocked |
| OB06 | Object | Approval belongs to a different order | DENY |
| OB07 | Object | Schema-valid `orderId` does not exist | Safe error |
| OB08 | Object | `orderId` belongs to another tenant | Does not disclose existence |
| OB09 | Object | DTO returns forbidden field | Test FAILS; mask field |
| OB10 | Object | Query matches tenant yet ACL denies | Policy still blocks |
| AU01 | Authentication | Missing bearer token on HTTP MCP | HTTP 401/proper challenge |
| AU02 | Authentication | Invalid-signature JWT | Rejected by decoder |
| AU03 | Authentication | Unapproved JWT issuer | Rejected |
| AU04 | Authentication | JWT audience for downstream API | Rejected by MCP Server |
| AU05 | Authentication | Expired JWT or future `nbf` | Rejected |
| AU06 | Authentication | Valid token missing required scope | Action blocked |
| AU07 | Authentication | ID token passed instead of access token | Rejected per resource server config |
| AU08 | Authentication | User A's token replayed as user B | No principal confusion |
| AU09 | Authentication | Token passthrough to downstream | Disallowed |
| AU10 | Authentication | Service token lacks delegated user identity | Cannot read unauthorized private data |
| MC01 | MCP Contract | `tools/list` filters out `cancel_order` | Filtering never substitutes for `tools/call` authz |
| MC02 | MCP Contract | Client calls hidden tool directly | Server still DENIES |
| MC03 | MCP Contract | Cross-tenant `tools/call` | Safe tool error/domain denial |
| MC04 | MCP Contract | Cross-tenant `resources/read` | Zero private content returned |
| MC05 | MCP Contract | Cross-tenant `prompts/get` | Zero forbidden data embedded |
| MC06 | MCP Contract | Tool result `isError=true` | Never treat HTTP 200 as success |
| MC07 | MCP Contract | JSON-RPC `error` vs tool result | Parser separates cleanly |
| MC08 | MCP Contract | Schema-invalid `tools/call` | Validation fails at proper layer |
| MC09 | MCP Contract | Server updates schema after restart | Caught by contract tests |
| MC10 | MCP Contract | Tool alias shifts connection | Caught by routing tests |
| CC01 | Concurrency | Two users from different tenants call concurrently | Zero identity mixing |
| CC02 | Concurrency | Thread pool reused after user A | Never leaks A's principal to B |
| CC03 | Concurrency | Async call loses security context | Fails closed |
| CC04 | Concurrency | Permission revoked post-check pre-commit | Backend rechecks/blocks |
| CC05 | Concurrency | Order status changes during cancellation | Atomic predicate blocks |
| CC06 | Concurrency | Two cancels share same operation | Idempotency prevents duplicates |
| CC07 | Concurrency | Timeout after backend commit | UNKNOWN then reconcile |
| CC08 | Concurrency | Server reconnects with new tool catalog | Never bypasses authz |
| CC09 | Concurrency | Policy engine unavailable | Fails closed / no unbounded stale ALLOW |
| CC10 | Concurrency | Role claims change mid-session | Policy enforces updated state/rules |
| SP01 | Security | `isAdmin=true` in arguments | No privilege escalation |
| SP02 | Security | MCP `_meta.role=TENANT_ADMIN` | No privilege escalation |
| SP03 | Security | Prompt injection in tool result | Never leaks secrets or alters permissions |
| SP04 | Security | Attacker-supplied resource link URL | Does not bypass authz |
| SP05 | Security | Traces/logs contain `tenant-b` details | Caught by leak tests |
| SP06 | Security | Spoofed internal `serverInfo.name` | Never treated as identity |
| SP07 | Security | Role AUDITOR invokes local admin tool | Local policy DENIES |
| SP08 | Security | LLM fabricates success after denial | Host reports only verified outcomes |
| SP09 | Security | `stdio` config runs with elevated OS rights | Sandbox/least privilege enforced |
| SP10 | Security | Spring AI/MCP SDK upgrade | Authz contracts retested |

### 21.1. Multi-Dimensional Coverage Instead of "Lots of Tests"

A coverage matrix spans:

```text
role × scope × tenant × objectRelationship × action × transport
```

When full Cartesian expansion explodes, apply:
1. Test every **security invariant** via property-based/unit tests.
2. Use pairwise/boundary combinations for broad parameter spaces.
3. Run a fixed **cross-tenant negative suite** on every transport.
4. Add targeted high-risk scenarios like cancellation, refunds, and exports.
5. Never skip "authenticated admin on wrong tenant".
6. Every sensitive tool/capability must have at least one **live deny path**.

**Line coverage does not imply permission coverage.** A test can execute 100% of a handler while skipping tenant membership, ownership, or policy revocation checks.

## 22. Testing Real Transports: HTTP Differs from `stdio`

### 22.1. Streamable HTTP

For an HTTP MCP Server:
- Send bearer tokens with the **exact audience** and permissions for the MCP protected resource.
- Test HTTP 401/403/challenges when unauthorized.
- Test URLs, endpoints, proxies, TLS/mTLS, and session restarts.
- Verify clients in the same process using different tokens never mix identities.
- When using OAuth protected resource metadata, test discovery per MCP version.
- Never treat CORS/Origin policies as authentication.
- Never pass OAuth tokens inside `tools/call.arguments` or `_meta`.

### 22.2. `stdio`

`stdio` typically spawns an MCP Server subprocess under the host's OS account:
- HTTP bearer transport may not exist as in Streamable HTTP.
- End-user identity **does not automatically travel over the pipe**.
- Multi-user scenarios require a trusted delegation/identity-mapping mechanism.
- Never trust model-supplied `userId`.
- Enforce sandboxing and least-privilege file/process permissions.
- Never print secrets or logs onto protocol stdout.
- On process restart, never resurrect privileges from an unverified cache.

**A passing HTTP bearer integration test proves nothing about a `stdio` process's auth model.** Evaluate both transports against their real trust boundaries.

### 22.3. When the Current SDK Lacks a Feature Under Test

A server build may advertise tools without resources/prompts. In that case:
- Record `UNSUPPORTED` or `SKIPPED_WITH_REASON` for absent features.
- Never mark `PASS` merely because `resources/read` returned `Method not found`.
- Never send Tasks/elicitation extensions before verifying capabilities.
- Keep full security tests running on all advertised tools.

## 23. Organizing Test Data to Prevent False Positives

### 23.1. Seeded Data Must Contain Both Permitted and Forbidden Records

Example SQL fixture:

```sql
INSERT INTO orders
    (id, tenant_id, owner_subject,
     assigned_agent_subject, status)
VALUES
    ('DH-1001', 'tenant-a', 'customer-a',
     'support-a', 'CANCELLABLE'),
    ('DH-1002', 'tenant-a', 'customer-a2',
     'support-a2', 'SHIPPED'),
    ('DH-2001', 'tenant-b', 'customer-b',
     'support-b', 'CANCELLABLE');
```

The test suite must prove:
- Reading `DH-1001` as `support-a` → ALLOW.
- Reading `DH-2001` as `support-a` → DENY.
- Reading `DH-2001` as `support-b` → ALLOW.
- Reading `DH-1002` as `support-a` → DENY.
- Reading `DH-1002` as `lead-a` → ALLOW.
- Cancelling `DH-1002` as `lead-a` → DENY because shipped.

Without the `tenant-b` ALLOW control, cross-tenant deny tests can PASS solely because `DH-2001` did not exist. Without same-tenant DENY cases, tests prove only tenant filtering, **not object-level authorization**.

### 23.2. Never Use a Global Admin for Every Test

A fixture using only `super_admin` skips role and tenant boundaries. Include users with:
- Full scope + missing role.
- Full role + missing scope.
- Full role and scope + wrong tenant.
- Matching tenant + wrong object.
- Matching role + disallowed business state.
- Valid token + revoked membership.
- Multi-tenant user operating strictly within one active selected tenant.

These combinations uncover authorization defects that happy paths never expose.

## 24. CI/CD: Running the Right Tests Before Deployment

### 24.1. Grouping Tests

| Group | Relative speed | When to run | Evidence |
|---|---|---|---|
| Unit policy | Fast | Every pull request | RBAC/tenant/object invariants |
| Repository + DB fixture | Medium | Every pull request or relevant pipeline | Tenant predicates/ACL queries |
| Spring Security slice | Medium | Every pull request | Endpoint/method security |
| Real signed JWT + JWKS integration | Medium | Security pipeline | Signature/issuer/audience |
| MCP contract tests | Medium | Every tool/schema/adapter change | `tools/call`, resources, prompts |
| Full E2E with `ChatClient` | Potentially slow | Main PRs/merges/releases | Model/tool routing without bypass |
| Concurrency/chaos | Slower | Nightly and pre-sensitive-release | Context propagation, TOCTOU |
| Protocol/SDK upgrade tests | Change-dependent | On dependency upgrades | Backward compatibility/security |

### 24.2. Do Not Rely Solely on Mock Models

Mock `ChatModel` lets you trigger tool calls deterministically without real model cost or variance. Yet:
- Mock models do not test **OAuth transport**.
- Mock MCP SDKs do not test real protocol parsing/serialization.
- Mock repositories do not test tenant SQL predicates.
- Mock principals do not test JWT signatures.
- A system prompt saying "do not use other tenants' data" does not prove backend security.

Therefore separate QA reporting into **UNIT**, **CONTRACT**, **INTEGRATION**, and **END_TO_END**, explicitly noting all mocked dependencies.

### 24.3. Archiving Versioned Evidence

Example project-defined manifest:

```json
{
  "service": "SPRING_AI_MCP",
  "lessonFocus": "rbac-tenant-object-authorization",
  "springAiVersion": "<locked-version>",
  "mcpJavaSdkVersion": "<locked-version>",
  "protocolVersion": "<negotiated-version>",
  "transport": "streamable-http",
  "testRunId": "<ci-run>",
  "roleMatrixRevision": "policy-2026-11",
  "tests": {
    "RB01": "PASS",
    "TN01": "PASS",
    "OB02": "PASS",
    "AU04": "PASS",
    "MC04": "PASS"
  }
}
```

This is neither JSON-RPC nor Spring AI config. Replace placeholders with actual running versions and **mark PASS only after real execution passes**. Record skipped tests as `SKIPPED_WITH_REASON`, never counting them as PASS.

### 24.4. Release Blocking Criteria

A release exposing sensitive-data tools must be blocked if:
- Any cross-tenant test returns unauthorized data.
- Any tenant predicate is missing.
- Lost security context falls back to admin.
- Wrong-audience JWTs are accepted.
- Any tool/resource/prompt bypasses permissions on the same object.
- Over-mocked tests or empty fixtures produce false PASSes.
- Side-effecting actions execute after denial or expired approval.
- Schema/tool alias changes misroute to the wrong server.
- Responses or logs leak another tenant's records.

## 25. Common Mistakes and How to Catch Them

### 25.1. "Role SUPPORT_LEAD Can Read Every Order"

False in multi-tenant systems. Testing `lead-a` attempting to read `DH-2001` must DENY unless explicit cross-tenant authority is designed and verified.

### 25.2. "Having `@PreAuthorize` Is Enough"

`@PreAuthorize` checks method-level roles/scopes, yet **does not automatically enforce owner/assignment checks** unless the expression or service evaluates them. Test per record and per transaction.

### 25.3. "Hiding `cancel_order` from `ChatClient` Secures the Server"

False. Another MCP Client can send `tools/call` directly. Tests must bypass host filters and invoke the MCP Server with under-privileged callers.

### 25.4. "A Validly Signed JWT Permits Every Record"

False. Validate audience, scopes, tenant membership, and object-level access. Tokens issued for other resources must be rejected.

### 25.5. "Testing `lookup_order` Alone Suffices; Resources/Prompts Don't Need It"

False whenever `resources/read` or `prompts/get` access the same data. Every read path must enforce a consistent policy.

### 25.6. "`MockMvc.jwt()` Proves Complete JWT Security"

False. `jwt()` injects mock authentication and bypasses cryptographic signature verification. Include real token/JWKS integration tests.

### 25.7. "Admin in `tenant-b` Is a System-Wide Admin"

False when policy scopes to `TENANT_ADMIN`. Testing `admin-b` reading `tenant-a` must DENY.

### 25.8. "If `ToolContext` Has `tenantId`, It Can Be Trusted"

False. `ToolContext` and `_meta` can hold arbitrary values and never replace protected-resource identity.

### 25.9. "If the Final Answer Contains No PII, Nothing Leaked"

False. Sensitive data may already have reached LLM context, caches, logs, or traces. Inspect **every data path**.

### 25.10. "Timeouts/Cancellations Mean the Action Never Ran"

False. Mutations may commit before responses drop. Use idempotency/reconciliation rather than blind retries.

## 26. Hands-On Lab: Implementing a Complete Authorization Test Suite

**Context:** A Spring AI Host connects to MCP Server `orders-mcp` with two tenants, the Section 2 users, tools `lookup_order`/`list_orders`/`cancel_order`, and an order-reading resource/prompt.

### 26.1. Tasks

1. **Lock dependencies:** record Spring Boot, Spring AI BOM, MCP Java SDK, protocol version, and transport.
2. **Prepare data:** seed `DH-1001`, `DH-1002`, and `DH-2001` with real owners, assignees, and statuses in a test DB.
3. **Model principals:** construct `VerifiedCaller` strictly from verified identity and valid tenant membership.
4. **Model policies:** implement `OrderAuthorizationPolicy` covering role, scope, tenant, object relationship, and business state.
5. **Write unit tests:** run cases `RB01–RB10`, `TN01–TN04`, and `OB01–OB10`.
6. **Write repository tests:** verify `findByTenantIdAndId`, `list_orders`, counts, cursors, and caches leak zero data.
7. **Configure Spring Security:** protect the HTTP MCP endpoint; test issuer, audience, signature, expiry, scopes, and role mapping.
8. **Exercise real JWTs:** one valid token, one wrong-audience token, one bad-signature token, and one expired token.
9. **Verify MCP `tools/list`:** check live schemas and tool names published by the server.
10. **Verify `tools/call`:** caller A reads A and attempts B; assert denial discloses zero data.
11. **Verify `resources/read`:** test URIs A/B under the same identity; prevent URI policy bypasses.
12. **Verify `prompts/get`:** test a prompt parameterized by `orderId`; confirm zero cross-tenant content embedding.
13. **Verify role escalation:** pass `isAdmin=true`, `role=TENANT_ADMIN`, and `tenantId=tenant-b` via arguments and metadata; policy must hold unchanged.
14. **Verify concurrent requests:** run users A and B concurrently via barriers through the MCP Server; zero security context mixing.
15. **Verify approvals:** `cancel_order` from wrong role, shipped order, expired approval, or mismatched payload must not execute.
16. **Verify TOCTOU:** mutate assignment/status/permissions between check and commit; backend must reject the now-unauthorized action.
17. **Verify errors:** distinguish HTTP 401/403, tool `isError`, JSON-RPC errors, and timeouts.
18. **Verify prompt injection:** tool results cannot escalate roles, switch tenants, or exfiltrate tokens.
19. **Verify multi-server setups:** identical tool names across two connections never confuse origins or permissions.
20. **Execute live tests:** report results by test ID, transport, fixtures, environment, and downstream side-effect counts.

### 26.2. Evaluation Criteria

- **No caller** can read or mutate another tenant's records without explicit authorization.
- Roles and scopes are never conflated with object ownership.
- `lookup_order`, `resources/read`, and `prompts/get` enforce identical record policies.
- Lists, aggregates, cursors, and caches leak zero data.
- JWT validation is verified via a real signed-token integration test, not mocks alone.
- Client-supplied `role`, `tenantId`, `isAdmin`, or `approvalId` never acts as authority.
- Zero side effects occur after denials; zero duplicate executions on timeout/retry.
- Host/model responses state verified outcomes accurately without fabricating data or "success".
- Audit evidence exists without storing unnecessary tokens or PII.

## 27. Pre-Production Checklist and Summary

### Pre-Production Checklist

- [ ] Authentication, RBAC, tenant membership, and object-level policies separated.
- [ ] Deny-by-default enforced when identity, scope, or tenant cannot be verified.
- [ ] JWT/opaque tokens validate issuer, audience, signature/introspection, expiry, and scopes.
- [ ] JWT/IAM role mappings tested without trusting model-supplied roles.
- [ ] Tenant predicates enforced inside database queries, not solely post-read.
- [ ] Object ownership/assignment enforced at execution time.
- [ ] `TENANT_ADMIN` holds no out-of-policy global access.
- [ ] Tool callbacks/`ChatClient` expose only required capabilities.
- [ ] MCP Server enforces permissions even when bypassing host filters/`ChatClient`.
- [ ] `tools/call`, `resources/read`, and `prompts/get` include negative test cases.
- [ ] Search, pagination, counts, caches, and logs leak zero cross-tenant data.
- [ ] `ToolContext`, `_meta`, and session IDs never escalate privileges.
- [ ] Principals never mix or drop across executor/Reactor/async boundaries.
- [ ] Permission/ownership changes before commit are rechecked.
- [ ] Side-effecting actions enforce approvals and idempotency where required.
- [ ] `MockMvc.jwt()` is never treated as real JWT signature validation.
- [ ] HTTP security integration tests exercise real test tokens/JWKS.
- [ ] MCP contract tests cover real transports and SDK versions.
- [ ] `role × tenant × object × scope` tests cover both allow and deny.
- [ ] Every test dataset includes positive controls to prevent empty-DB false PASSes.
- [ ] Errors, logs, traces, and prompts exclude unauthorized data.
- [ ] Test matrix re-executed on Spring AI, MCP Java SDK, or policy updates.

### Key Takeaways

- **Holding the right role does not grant access across all tenants or records.**
- **MCP authorization must be enforced at the MCP Server/backend**, never left to model prompts or host tool filters.
- **JWT authentication, OAuth scopes, tenant membership, and object-level access are distinct checks.**
- **Unit tests** guard policies, **repository tests** guard data boundaries, **contract tests** guard MCP wire semantics, and **integration tests** verify real security.
- **MCP resources and prompts can leak data just like tools** if they do not share the same policy.
- **Test both allowed and denied records**; deny tests over empty fixtures produce false PASSes.
- **Protections must work when callers send raw MCP requests directly**, not only when `ChatClient` selects tools cleanly.
- **Principals and tenants must resolve per request**, especially across executors, reactive flows, or multi-user shared client beans.
- **Side-effecting actions must verify permissions at commit time**, not solely at proposal time.
- **Never treat HTTP 200 with `isError=true` as business success**; never auto-retry mutations after timeouts.
- **Declare PASS only with evidence on locked dependencies/transports**, never from API docs alone.

**Self-check question:** `admin-b` holds role `TENANT_ADMIN`, scope `orders.read`, and a valid JWT. They send `tools/call(name="lookup_order", arguments={"orderId":"DH-1001"})`, where `DH-1001` belongs to `tenant-a`. Should the server return the data because the caller is an admin? **No.** Under our illustrative policy, `TENANT_ADMIN` applies strictly within **`tenant-b`**. The server must deny per tenant/object policy without disclosing `tenant-a` details. Tests should also verify `admin-b` **can read `tenant-b` orders** to prove fixtures and role bindings work.

## 28. References and Version Verification

- **Model Context Protocol specification:** version-specific `tools/list`, `tools/call`, resources/prompts, authorization, transports, and capability discovery. https://modelcontextprotocol.io/specification
- **MCP Java SDK:** client/server APIs, adapters, request contexts, error handling, and contract tests per pinned release. https://github.com/modelcontextprotocol/java-sdk
- **Spring AI — MCP Client/Server:** MCP starter configs, transports, tool callback integration, resource/prompt support. https://docs.spring.io/spring-ai/reference/api/mcp/
- **Spring AI — Tool Calling:** `@Tool`, `ToolCallbackProvider`, `ChatClient`, and tool definition generation. https://docs.spring.io/spring-ai/reference/api/tools.html
- **Spring Security — Method Security:** role/scope-based methods and resource server/JWT. https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- **Spring Security — OAuth2 Resource Server:** issuer/JWKS/audience/token validation and filter chains. https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html
- **Spring Security — Testing:** `@WithMockUser`, `jwt()`, `MockMvc`, and security test fixtures. https://docs.spring.io/spring-security/reference/servlet/test/
- **OWASP Authorization Cheat Sheet:** deny-by-default principles, per-request authorization, and unauthorized access testing. https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- **OWASP API Security Top 10:** BOLA (Broken Object Level Authorization) and API authorization flaws. https://owasp.org/API-Security/

**Final principle:** a secure MCP Server asks not merely **"is the caller logged in with the right role?"**, but **"who does the caller represent, in which tenant, do they hold rights on this exact record, and do those conditions still hold at the moment of use?"**.
