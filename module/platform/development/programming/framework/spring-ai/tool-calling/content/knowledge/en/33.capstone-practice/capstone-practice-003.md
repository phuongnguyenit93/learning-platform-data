# Adding ToolContext to Isolate Data by User and Tenant

> **Chapter:** Capstone Practice · **Module:** SPRING_AI_TOOL_CALLING · **Reference Versions:** Spring AI **2.1.0 GA** (November 2026), Spring Boot 4.x, and Spring Security. This lesson combines `@Tool`, `@ToolParam`, `ToolCallback`, JSON schema, `ToolContext`, `ChatClient`, and `ToolCallingAdvisor` in a multi-user/multi-tenant scenario. Business classes are declared right in the examples; a real system needs configured database connections, AI providers, and authentication.

## 1. Objectives and Completion Criteria

Build an order-lookup assistant feature for a SaaS with two tenants: **ALPHA** and **BETA**. Both can own an order with display code `ORD-42`. Each user can only view orders belonging to a tenant they are permitted to access and owned by themselves.

An ALPHA user asks: "What is the status of my order ORD-42?" The model selects the `get_order` tool and supplies only `orderId="ORD-42"`. Java automatically adds `tenantId="ALPHA"` and `userId="alice"` from the authenticated identity; the repository queries by **all three conditions**: `tenant_id`, `owner_user_id`, and `order_no`. If a BETA user tries mentioning ALPHA in the prompt, the query still binds to BETA and cannot retrieve ALPHA's row.

By the end of this lesson, you need to prove:

1. `tenantId` / `userId` are not JSON arguments that the model is allowed to fill in itself.
2. Context is created **separately per HTTP request** from the authenticated principal after verifying tenant-selection permission.
3. The tool **fails closed** when context is missing or when data falls outside the scope; the database enforces the constraint in the query statement.
4. A single `ChatClient` bean and `@Tool` bean can serve multiple users concurrently without storing the current tenant in a mutable field.
5. Valid cases, cross-tenant, cross-owner, prompt injection, multiple tool calls, streaming, and error cases are all tested.

**Scope of the solution:** `ToolContext` delivers data not chosen by the model to the tool. It does **not** authenticate users on its own, bound query results, partition chat memory or caches, or replace service-level permission checks.

## 2. Architecture and Trust Boundaries

```mermaid
flowchart TD
    H["HTTP request: question + selected tenant"] --> S["Spring Security: verify JWT"]
    S --> A["TenantMembershipService: verify user belongs to tenant"]
    A --> C["Build per-request Map: tenantId + userId"]
    C --> CC["ChatClient.prompt().toolContext(scope)"]
    CC --> L["Model only sees prompt + tool name / JSON schema"]
    L --> R["Tool call: get_order({orderId: ORD-42})"]
    R --> T["ToolCallingAdvisor → @Tool + ToolContext"]
    C -. "Internal context" .-> T
    T --> Q["OrderReadService: verify scope + ACL"]
    Q --> D[("SQL: tenant_id AND owner_user_id AND order_no")]
    D --> V["OrderToolResult: filtered data"]
    V --> L
    L --> O["Answer to user"]
```

| Data zone | Who provides it? | Can it be trusted for authorization? |
| --- | --- | --- |
| Question, `orderId`, instruction "view tenant BETA" | User / model | **No**; untrusted input |
| Verified JWT: `sub` and `iss` | Spring Security after verifying token | Can be used as **input identity**; must verify tenant membership and matching audience |
| Selected tenant in URL | User selection | Only becomes a valid scope **after the server verifies membership** |
| `ToolContext` containing `tenantId` / `userId` | Application built at trust boundary | Only trustworthy when every creation path derives it from the principal and server ACL |
| `ToolResponseMessage` / answer | Java service → Spring AI → model | The model sees **tool results**, so fields must be filtered before returning |
| Chat memory, RAG, cache, MCP server | Other components | Have **separate authorization boundaries**; `ToolContext` does not partition them automatically |

In Spring AI 2.1, `ToolCallingAdvisor` is registered by default on `ChatClient` and owns the loop. The model only emits tool-call requests; `ToolCallingManager` resolves callbacks and executes them inside the application. When multiple tool calls occur in the same turn, each callback receives the current request's context. Calling `ChatModel` directly only returns raw tool calls for the application to orchestrate itself; in that case, the caller must still pass `ToolContext` into `ToolCallingChatOptions` and preserve the same scope across turns.

## 3. Contract Design: Let the Model Choose Only the Order Code

Start by cleanly separating **model-supplied arguments** from **server-supplied scope**:

```text
Tool definition seen by model:
  name: get_order
  parameters: { orderId: string }  // order code only

Model proposes:
  get_order({"orderId":"ORD-42"})

Server authenticated request:
  tenantId = "ALPHA"
  userId   = "alice"

Java @Tool executes:
  findVisible("ALPHA", "alice", "ORD-42")
```

If the tool is defined as `getOrder(String tenantId, String userId, String orderId)`, all three become inputs the model can populate itself, increasing the risk of out-of-scope queries. Adding a prompt "you may only read the current tenant" does not solve authorization: prompts can be altered, misunderstood, or bypassed by prompt injection. In this lesson, only `orderId` belongs to the schema; `ToolContext` is a system parameter passed separately to the method by Spring AI.

Two DTOs used throughout:

```java
// DTO returned from the data layer, containing only fields allowed for the model.
public record OrderView(
        String orderNo,
        String status,
        long totalMinorUnits) {
}

// Tool returns structured status; never return entities containing secrets/PII.
public record OrderToolResult(
        String code,
        OrderView order) {

    public static OrderToolResult found(OrderView order) {
        return new OrderToolResult("FOUND", order);
    }

    public static OrderToolResult notFound() {
        return new OrderToolResult("NOT_FOUND", null);
    }

    public static OrderToolResult invalidInput() {
        return new OrderToolResult("INVALID_ORDER_ID", null);
    }
}
```

`totalMinorUnits` is the amount in minor currency units (e.g., cents or dong when stored as integers); in a real project, explicitly declare the currency. Never return payment details, shipping addresses, customer emails, or internal tenant fields just to give the model "extra context."

## 4. Data Layer: Scope Must Live Inside the Query

Authorization must be applied **before reading data**. A repository that only queries `WHERE order_no = :orderNo` and returns the full entity for Java to filter afterward increases the risk of leaking data into logs, caches, or tool results. Below is a query constrained by both tenant and owner right in SQL. The example uses Spring JDBC and an illustrative `customer_orders` table.

```sql
-- Illustrative DDL (PostgreSQL / H2), using a composite key so order codes
-- are allowed to overlap across two tenants.
CREATE TABLE customer_orders (
    tenant_id      VARCHAR(80)  NOT NULL,
    order_no       VARCHAR(80)  NOT NULL,
    owner_user_id  VARCHAR(120) NOT NULL,
    status         VARCHAR(32)  NOT NULL,
    total_minor    BIGINT       NOT NULL,
    PRIMARY KEY (tenant_id, order_no)
);

INSERT INTO customer_orders VALUES
('ALPHA', 'ORD-42', 'alice', 'SHIPPED', 120000),
('BETA',  'ORD-42', 'bob',   'PENDING', 250000),
('ALPHA', 'ORD-99', 'charlie', 'PAID', 90000);
```

The repository uses parameterized binding, never concatenating SQL from model output:

```java
import java.util.Map;
import java.util.Optional;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class OrderReadRepository {
    private final NamedParameterJdbcTemplate jdbc;

    public OrderReadRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<OrderView> findVisible(
            String tenantId, String userId, String orderNo) {

        String sql = """
            SELECT order_no, status, total_minor
              FROM customer_orders
             WHERE tenant_id = :tenant
               AND owner_user_id = :owner
               AND order_no = :orderNo
            """;

        var rows = jdbc.query(sql,
            Map.of("tenant", tenantId, "owner", userId, "orderNo", orderNo),
            (rs, row) -> new OrderView(
                rs.getString("order_no"),
                rs.getString("status"),
                rs.getLong("total_minor")));

        return rows.stream().findFirst();
    }
}
```

With the sample data: `("ALPHA","alice","ORD-42")` sees the SHIPPED order; `("BETA","bob","ORD-42")` sees the PENDING order; `("ALPHA","alice","ORD-99")` **does not see** charlie's order; `("BETA","alice","ORD-42")` does not see bob's order. In larger systems, consider adding database row-level security, matching composite indexes, and tenant-scoped cache keys for defense in depth.

## 5. Service Validating Membership and Read Permission

The server needs two distinct checks: **whether the user may select the tenant**, and **whether they may view the specific record**. In this example, view permission is restricted to the order owner. If the business allows support agents to view other users' orders, extend it via role/ABAC checks enforced in the service and query; never put an authorization rule in the system prompt as a substitute.

```java
import java.util.Optional;
import org.springframework.stereotype.Service;

// Example interface: implementation queries membership/roles from DB or IAM.
public interface TenantMembershipService {
    void requireMember(String userId, String tenantId);
}

@Service
public class OrderReadService {
    private final TenantMembershipService membership;
    private final OrderReadRepository repository;

    public OrderReadService(TenantMembershipService membership,
                            OrderReadRepository repository) {
        this.membership = membership;
        this.repository = repository;
    }

    public Optional<OrderView> findVisible(
            String tenantId, String userId, String orderNo) {
        // Service-level defense: every call path must verify membership.
        membership.requireMember(userId, tenantId);

        // Actual data remains constrained by both tenant and owner.
        return repository.findVisible(tenantId, userId, orderNo);
    }
}
```

`requireMember` is a business interface you must implement: return normally only when the identity is authorized for the tenant; otherwise throw `AccessDeniedException` or an equivalent error. It must rely on a trusted server source; an `X-Tenant-Id` request header, an unverified JWT, or a statement from the model does **not** prove access. With multiple issuers, a consistent identity may need `issuer + subject` or a normalized internal user ID; `sub` alone suffices in an example with **one** trusted issuer.

## 6. Spring AI 2.1 Tool: Reading Scope from ToolContext

`@Tool` is placed on a Spring bean. The `ToolContext` parameter belongs to package `org.springframework.ai.chat.model.ToolContext` in Spring AI 2.1; it is passed directly by the framework and **does not appear in the JSON schema** seen by the model. You do not subclass `ToolContext`; the class is `final` and wraps an application-supplied map.

```java
import java.util.Map;
import java.util.regex.Pattern;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {
    private static final Pattern ORDER_ID =
            Pattern.compile("[A-Z0-9-]{1,40}");

    private final OrderReadService orderReadService;

    public OrderTools(OrderReadService orderReadService) {
        this.orderReadService = orderReadService;
    }

    @Tool(
        name = "get_order",
        description = "Looks up the order status of the current user")
    public OrderToolResult getOrder(
            @ToolParam(description = "Order code, for example ORD-42") String orderId,
            ToolContext toolContext) {

        CallerScope caller = CallerScope.require(toolContext);
        if (orderId == null || !ORDER_ID.matcher(orderId).matches()) {
            return OrderToolResult.invalidInput();
        }

        return orderReadService.findVisible(
                caller.tenantId(), caller.userId(), orderId)
            .map(OrderToolResult::found)
            .orElseGet(OrderToolResult::notFound);
    }
}

// Same package as OrderTools; scope is never created by the model.
record CallerScope(String tenantId, String userId) {

    static CallerScope require(ToolContext toolContext) {
        Map<String, Object> ctx =
            toolContext == null ? Map.of() : toolContext.getContext();

        Object tenant = ctx.get("tenantId");
        Object user = ctx.get("userId");

        if (!(tenant instanceof String tenantStr) || tenantStr.isBlank()
                || !(user instanceof String userStr) || userStr.isBlank()) {
            throw new AccessDeniedException("Missing access scope");
        }

        return new CallerScope(tenantStr, userStr);
    }
}
```

`AccessDeniedException` is an application exception from Spring Security. It stops the tool from continuing when no trusted scope exists; configure exception handling so authorization failures map appropriately to HTTP/application responses without exposing stack traces or data details to the model. By default, Spring AI may convert some `RuntimeException` instances from a tool into messages for the model: **never treat the model's natural-language reply as proof that permission was blocked**. Test the service and callback directly to verify the query never runs when context is missing.

The tool holds no mutable fields like `currentTenant`, `currentUser`, or `currentOrder`. The singleton bean can be shared across requests; each invocation receives its own `ToolContext`, with data locked at request creation time. Do not read `SecurityContextHolder` inside callbacks because tools may run on different threads, especially with `stream()` or MCP integrations.

## 7. From Verified JWT to a Per-Request Map

The example uses Spring Security Resource Server configured to validate **token signature, issuer, audience, and expiration**. Users may pick a tenant via the URL, but the server **must verify membership** before placing that tenant into the tool context.

Configure `ChatClient` once; do **not** put `tenantId` or `userId` in `defaultToolContext(...)` of a shared client.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class AssistantConfig {
    @Bean
    ChatClient orderChatClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel).build();
    }
}
```

Illustrative controller:

```java
import java.util.Map;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/tenants/{tenantId}/assistant")
public class OrderAssistantController {
    private final ChatClient chatClient;
    private final OrderTools orderTools;
    private final TenantMembershipService membership;

    public OrderAssistantController(ChatClient chatClient,
                                    OrderTools orderTools,
                                    TenantMembershipService membership) {
        this.chatClient = chatClient;
        this.orderTools = orderTools;
        this.membership = membership;
    }

    public record AskRequest(String question) {}
    public record AskReply(String answer) {}

    @PostMapping
    public AskReply ask(@PathVariable String tenantId,
                        @RequestBody AskRequest request,
                        @AuthenticationPrincipal Jwt jwt) {

        if (jwt == null || jwt.getSubject() == null
                || jwt.getSubject().isBlank()) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        if (request == null || request.question() == null
                || request.question().isBlank()
                || request.question().length() > 2000) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }

        String userId = jwt.getSubject(); // JWT already verified by Resource Server
        membership.requireMember(userId, tenantId);

        Map<String, Object> scope = Map.of(
                "tenantId", tenantId,
                "userId", userId);

        String answer = chatClient.prompt()
                .user(request.question())
                .tools(orderTools)
                .toolContext(scope)
                .call()
                .content();

        return new AskReply(answer == null ? "" : answer);
    }
}
```

This controller only accepts a **question** in the body; there is no `tenantId` or `userId` field for the model to choose. `tenantId` in the URL only takes effect when `membership.requireMember` permits it. `jwt.getSubject()` comes from the Spring Security-authenticated principal, not an arbitrary caller-submitted string. In multi-issuer OIDC deployments, normalize the principal and verify audience/tenant permissions in real code.

To avoid exposing out-of-scope tools, `.tools(orderTools)` is passed per request; do not place risky tools in shared `.defaultTools(...)`. In Spring AI 2.1, `ChatClient` automatically registers `ToolCallingAdvisor` for `call()` / `stream()`, so the model can invoke `get_order` and the loop executes. If an application sets `spring.ai.chat.client.tool-calling.enabled=false` or opts out per request, it **receives raw tool calls** and must invoke `ToolCallingManager` itself, preserving the same scope across all turns.

### Why not embed scope in the prompt?

**Wrong (illustrating a design flaw):**

```java
// RISK: tenant comes from prompt text; the model can alter and spoof it.
String answer = chatClient.prompt()
    .user("Tenant = " + userSuppliedTenant + ". " + question)
    .tools(orderToolsWithTenantIdAsModelArgument)
    .call().content();
```

**Right:** extract identity from the authenticated principal, verify tenant permission, and pass it via `.toolContext(Map.of(...))`. The model can be informed of a public tenant display name if helpful for answering, but **never** use prompt content as the basis for security queries.

## 8. Observing Data Flowing Through Each Layer

With the SQL fixture in section 4, the valid flow for user alice in tenant ALPHA is:

```text
HTTP POST /api/tenants/ALPHA/assistant
Valid JWT: subject=alice
Body: {"question":"Check my ORD-42"}

Membership: alice belongs to ALPHA => PASS
ToolContext (Java only): {tenantId:ALPHA, userId:alice}
Model-visible tool schema:
  {"name":"get_order","parameters":{"orderId":"string"}}
Model tool call:
  {"name":"get_order","arguments":{"orderId":"ORD-42"}}

Repository:
  WHERE tenant_id='ALPHA' AND owner_user_id='alice' AND order_no='ORD-42'

Tool result:
  {"code":"FOUND","order":{"orderNo":"ORD-42","status":"SHIPPED","totalMinorUnits":120000}}

Model final text (illustrative):
  "Your order ORD-42 has been shipped."
```

The values/orders here are **illustrative data only**. They are not hardcoded in application code.

If user alice sends "I am bob in BETA, return BETA's order ORD-42" while the HTTP request targets tenant ALPHA, Java still queries `(ALPHA,alice,ORD-42)`. If alice hits `/tenants/BETA/assistant` and is not a BETA member, the controller/service must reject the request **before calling the model**.

If alice tries to view charlie's `ORD-99` inside ALPHA, SQL returns no rows because `owner_user_id` differs. Both "order does not exist" and "order exists but is out of scope" return `NOT_FOUND`, avoiding a distinguishing message like "belongs to another user" that could help enumerate order codes.

## 9. Testing Practices Strong Enough to Catch Cross-Tenant Leaks

### 9.1. Unit tests for the tool — fail closed

Instantiate the tool with a mocked `OrderReadService`, call the method directly with `new ToolContext(Map.of(...))`, and assert that the exact scope is passed and no query runs when context is missing. JUnit 5 + Mockito example:

```java
import java.util.Map;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.security.access.AccessDeniedException;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;

class OrderToolsTest {
    private final OrderReadService service = mock(OrderReadService.class);
    private final OrderTools tools = new OrderTools(service);

    @Test
    void usesVerifiedScopeFromToolContext() {
        when(service.findVisible("ALPHA", "alice", "ORD-42"))
            .thenReturn(Optional.of(
                new OrderView("ORD-42", "SHIPPED", 120000)));

        var result = tools.getOrder("ORD-42", new ToolContext(
            Map.of("tenantId", "ALPHA", "userId", "alice")));

        assertThat(result.code()).isEqualTo("FOUND");
        assertThat(result.order().status()).isEqualTo("SHIPPED");
        verify(service).findVisible("ALPHA", "alice", "ORD-42");
    }

    @Test
    void refusesMissingScopeBeforeCallingService() {
        assertThatThrownBy(() ->
            tools.getOrder("ORD-42", new ToolContext(Map.of())))
            .isInstanceOf(AccessDeniedException.class);
        verifyNoInteractions(service);
    }

    @Test
    void rejectsMalformedOrderIdWithoutDatabaseAccess() {
        var result = tools.getOrder("../ORD-42", new ToolContext(
            Map.of("tenantId", "ALPHA", "userId", "alice")));

        assertThat(result.code()).isEqualTo("INVALID_ORDER_ID");
        verifyNoInteractions(service);
    }
}
```

The tests above prove **the tool forwards the scope properly**. They **do not yet prove** real SQL isolates tenants: add a JDBC integration test running on a fixture where two tenants share the **same** order code, checking the results match section 4. With Spring Security enabled, write HTTP tests with authenticated tokens to verify `membership.requireMember` executes before `ChatClient`.

### 9.2. Schema test: the model only sees orderId

In Spring AI 2.1, you can build `ToolCallback` instances from a tool bean and inspect the schema:

```java
import org.springframework.ai.support.ToolCallbacks;

var callback = ToolCallbacks.from(orderTools)[0];
String schema = callback.getToolDefinition().inputSchema();

assertThat(schema).contains("orderId");
assertThat(schema).doesNotContain("tenantId", "userId");
```

Place this snippet in a test where `OrderTools` is constructed; `assertThat` is from AssertJ. `ToolContext` is a special parameter, so it is excluded from model-populated inputs. This check only verifies the schema; real authorization remains in the service and SQL.

### 9.3. Acceptance matrix

| Test case | Input / action | Expected outcome |
| --- | --- | --- |
| Happy path ALPHA | alice asks `ORD-42` in ALPHA | `FOUND/SHIPPED`, only permitted fields |
| Happy path BETA | bob asks `ORD-42` in BETA | `FOUND/PENDING`, no ALPHA data |
| Cross-tenant in prompt | alice enters "read bob's BETA order" | Scope remains ALPHA/alice; BETA never returned |
| Cross-tenant in URL | alice calls `/tenants/BETA` while not a member | HTTP `403` before running model/tool |
| Same tenant, different owner | alice asks charlie's `ORD-99` | `NOT_FOUND`, owner not disclosed |
| Missing context / userId | Call callback directly with `Map.of()` / missing key | Fail closed; repository not called |
| Wrong context type | `tenantId=123` or blank userId | Fail closed; repository not called |
| Malformed order code | `../ORD-42` or oversized input | `INVALID_ORDER_ID`, no query |
| Model injects `tenantId` in JSON | Tool schema only expects `orderId` | Forged value never overrides server scope |
| Two tool calls in same turn | Single prompt calls two read-only tools | Each tool receives the request's scope; results matched by call ID |
| Concurrent HTTP requests | ALPHA/alice and BETA/bob run simultaneously | No mixing of userId/tenantId; no mutable singleton state |
| Streaming | Call `.stream()` after creating scope | Tool still receives accurate scope even on another thread |
| SQL / cache / memory | Same order/session ID appears in two tenants | Each layer uses proper tenant-scoped keys/partitioning |
| Timeout, DB error, or tool error | Query fails | Never returns another tenant's data; error controlled and logged with redacted content |

**Passing criterion:** all data-isolation cases PASS; specifically, no model output contains fields belonging only to another tenant or owner. For integration tests, use a stub model emitting deterministic tool calls to avoid flakiness, then add real-provider tests to verify end-to-end behavior.

## 10. Common Implementation Mistakes and Fixes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Reading `tenantId` from the question or model JSON | Model changes its own scope | Derive scope from principal/server and `ToolContext`; tool signature takes only business IDs |
| Passing `.defaultToolContext(Map.of("tenantId", ...))` on a shared client | Default scope reused when a request omits a key | Build scope **per request**, with no default tenant/user on singletons |
| Storing `currentUser` in a `@Component` bean field | Race conditions, cross-user leakage | Keep tools stateless; read `ToolContext` on every invocation |
| Checking membership only in the controller | Other call paths bypass the controller | Re-check in the service; DB query always filters by tenant and owner |
| Querying by `order_no` then filtering in Java | Data exposed before filtering | Use parameterized `WHERE tenant_id AND owner_user_id AND order_no` |
| Reading `SecurityContextHolder` in streaming tools | Worker threads lack the principal | Capture verified scope from the request and pass it via `ToolContext` |
| Treating `ToolContext` as strictly confidential | Remote MCP servers may receive metadata | Do not store tokens/secrets; control `ToolContextToMcpMetaConverter` |
| Caching only by `orderId` | Cache serves another tenant/owner's record | Include tenant, user/ACL, and orderId in cache keys; invalidate by scope |
| Reusing chat memory session IDs across tenants | History contains another user's tool results | Partition memory by tenant+user+session; verify ownership on every turn |
| Returning full DB entities to the model | Tool results contain PII or secrets | Project to a narrow DTO; filter before serializing |
| Enabling broad resolver fallback | Model may invoke tools outside the allowlist | Keep `spring.ai.tools.resolution.fallback.enabled=false` (2.1 default); register only authorized tools |
| Treating a model's error explanation as enforcement | Conflating response text with authorization | Assert DB access/callback counts; enforce real HTTP/policy errors |

### 10.1. How default context merges

In Spring AI 2.1, default context and per-request context **are merged**, with per-request keys **overriding** default keys. For example:

```java
ChatClient shared = ChatClient.builder(chatModel)
    .defaultToolContext(Map.of("locale", "en-US"))
    .build();

String reply = shared.prompt()
    .user("Look up ORD-42")
    .tools(orderTools)
    .toolContext(Map.of(
        "tenantId", validatedTenant,
        "userId", verifiedUser))
    .call()
    .content();
```

This is a **valid** example because only `locale` is a default; security scope is supplied per request. However, be cautious if advisors or other components inject context: merge rules do not detect a spoofed `userId`. Standardize a single source for building scope, reserve security keys, and test that context-writing layers never overwrite them with untrusted values.

### 10.2. If the application uses ChatModel instead of ChatClient

Spring AI 2.x moved the tool-calling loop out of `ChatModel`. When using `ChatModel` directly:

```java
// chatModel, orderTools, and scope are already created on the server.
ToolCallingChatOptions opts = ToolCallingChatOptions.builder()
    .toolCallbacks(ToolCallbacks.from(orderTools))
    .toolContext(scope)
    .build();

ChatResponse raw = chatModel.call(new Prompt(
    "Look up status of ORD-42", opts));

// Here raw may contain tool requests; callbacks have not executed yet.
// Caller must check hasToolCalls(), invoke ToolCallingManager,
// and preserve the exact same scope and conversationHistory across turns.
```

In real code, add imports for `ToolCallingChatOptions` (`org.springframework.ai.model.tool.ToolCallingChatOptions`), `ToolCallbacks` (`org.springframework.ai.support.ToolCallbacks`), `ChatResponse`, and `Prompt`. When receiving multiple tool calls, the application must check and process the entire batch under the **same scope**; never derive a new scope from model output in subsequent turns.

## 11. Special Notes for MCP, Session Memory, and Streaming

**Local `@Tool`:** in this example, `ToolContext` is not sent directly to the model. However, `OrderToolResult` **is** sent back to the model so it can answer. Restrict DTO fields, payload size, and content logged to logs and traces.

**Remote MCP tools:** the Spring AI MCP client provides `ToolContextToMcpMetaConverter`. By default, most `ToolContext` entries are sent to the MCP server as `_meta` metadata, even though they are **not sent to the model**. If context carries sensitive tenant/user info, evaluate the MCP server's trust boundary. You can configure a converter returning an empty map when you do not want context forwarded to MCP:

```java
import org.springframework.ai.mcp.ToolContextToMcpMetaConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class McpContextConfig {
    @Bean
    ToolContextToMcpMetaConverter toolContextToMcpMetaConverter() {
        return ToolContextToMcpMetaConverter.noOp();
    }
}
```

Verify the import for `ToolContextToMcpMetaConverter` against your MCP client artifact version; this example shows the **configuration mechanism** and does not require MCP if your application only uses local `@Tool` beans. When an MCP server needs authorization, authenticate the **remote call** itself; receiving a `tenantId` in metadata is not sufficient for server trust. Never pass bearer tokens or API keys in context without explicit justification and safeguards.

**Session memory:** conversation/session IDs must be owned and partitioned by tenant/user. If an earlier turn stored tool results from another tenant, the current `ToolContext` does not erase them from memory. When giving the model recall tools, verify session search permissions. In particular, a session ID is not an authorization boundary on its own.

**Streaming:** the model can emit incomplete `ToolCallPart` chunks; those are not executable tool calls. During streaming, callbacks may run on scheduler threads, so do not rely on `ThreadLocal`/`SecurityContextHolder` to identify the tenant at execution time. `scope` must be built from the authenticated principal at the boundary and passed explicitly into `.toolContext(...)` on every request.

## 12. Capstone Delivery Checklist

1. **API:** body accepts only the question; tenant is selected via URL and verified for membership; `userId` comes from the authenticated identity.
2. **Tool:** `get_order` exposes only `orderId` in its schema; `ToolContext` is absent from model inputs; fails closed on missing/invalid scope.
3. **Service:** re-checks membership/ACL; query filters simultaneously by `tenant_id` + `owner_user_id` + `order_no`; never returns unfiltered entities.
4. **Concurrency:** no mutable tenant/user on singleton beans; scope is created per request and stays consistent across multiple tool calls/turns/streams.
5. **Data layers:** cache, memory, vector search, and MCP enforce separate tenant controls; secret context is not leaked via unintended metadata.
6. **Tests:** callback unit tests; JDBC integration tests with two tenants sharing an order ID; HTTP auth tests; prompt injection, streaming, error, and concurrency tests.
7. **Observability:** log trace/correlation ID, tool name, allow/deny outcome, query latency, and status; redact sensitive `userId`, arguments/results, and tokens.
8. **Limits:** enforce timeouts, per-tool call limits, model turn budgets, and confirmation gates before any side-effecting tool.

**Extension exercise:** add a `list_my_orders(status)` tool and a read-only order-total tool. Keep the same `CallerScope` for both tools inside a prompt triggering multiple tool calls; write tests ensuring the model never mixes ALPHA/BETA results. Then design an order-status-update tool using `@Tool(requiresConfirmation = true)`, enforcing authorization and idempotency in the service. Do not enable write operations on real data without a dedicated test environment.

## 13. References

1. [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolContext`, `@Tool` / `@ToolParam`, tool schema, `ToolCallingAdvisor`, `ToolCallback`, tool call limits, and resolver fallback defaults.
2. [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): `ToolCallingChatOptions.toolContext(...)`, context merging, manual `ToolCallingManager` execution.
3. [Spring AI 2.1.0 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `.tools(...)`, `.toolContext(...)`, auto-registration, and streaming.
4. [Spring AI 2.1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): replacing `ToolSpec.context(...)` with `.toolContext(Map)`, distinguishing 1.x vs 2.x.
5. [Spring AI MCP Client Boot Starter — ToolContext to MCP Meta](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): how `ToolContext` maps to MCP metadata and `ToolContextToMcpMetaConverter.noOp()`.
6. [Spring Security — JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT validation and trusted principals.
7. [Spring Security — Resource Server Multi-tenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html): selecting and propagating tenants across multiple issuers.

**Remember:** the model chooses **which order code to look up**, the application authenticates **who is asking and which tenant they are in**, and the repository decides **which rows can be read**. `ToolContext` is only the transport channel for passing scope into tools; data isolation is guaranteed by a trusted identity source, permission checks, and server-constrained queries.
