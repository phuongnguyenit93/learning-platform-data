# Managing Catalog Changes Without Breaking Active Contracts

A tool catalog frequently changes across product releases, user permissions, tenants, or external integrations. A new tool may be added, a description improved, a schema extended, and an old callback replaced. If the catalog is mutated in place while a conversation is active, the model might have seen the old schema while the application resolves the name to the new callback. As a result, a single tool call can end up interpreted under two incompatible contracts.

To prevent this bug, manage the catalog as a versioned contract. Each conversation request should use an immutable snapshot containing matching tool definitions and callbacks. When releasing changes, create a new snapshot and route new requests to that version while in-flight requests continue using the snapshot they captured. For breaking changes, keep the old version during a transition period or publish a new tool name.

In the `SPRING_AI_TOOL_CALLING` module, the model sees only the names, descriptions, and schemas of tools supplied by the application. `ToolCallbackResolver` helps map a name to a callback, yet the resolver itself does not manage schema compatibility, access permissions, or version lifecycles. Those responsibilities belong to the catalog management layer and the application.

## 1. A Tool Catalog Is a Contract, Not Just a List of Callbacks

Each catalog entry should be managed with the following attributes:

| Component | Meaning | Example |
|---|---|---|
| Tool name | Identifier sent by the model in a tool call | `getOrderStatus` |
| Description | Purpose and usage conditions | Look up order status by order ID |
| Input schema | Input fields, types, and constraints | `orderId: string` |
| Result contract | Structure or semantics of callback output | `status`, `carrier`, `estimatedDelivery` |
| Callback implementation | Java code implementing the contract | `OrderStatusToolV1` |
| Catalog version | Version of the snapshot containing the tool | `catalog-2026-11-27.3` |
| Contract version | Tool-specific contract version | `getOrderStatus:v1` |
| Availability policy | Conditions for including the tool in a request | Role, tenant, feature flag |

Spring AI's `ToolDefinition` holds the three pieces visible to the model: `name`, `description`, and `inputSchema`. `ToolCallback` additionally holds execution metadata and the two `call(...)` methods. Callback output is also part of the application-level contract, even though it is not described in the input schema.

```mermaid
flowchart TD
    A[Tool catalog source] --> B[Validate names and contracts]
    B --> C[Build immutable catalog snapshot]
    C --> D[Select snapshot for request]
    D --> E[Filter by user, tenant and feature policy]
    E --> F[Expose tool definitions to model]
    F --> G[Model returns tool call]
    G --> H[Execute matching callback from same snapshot]
    H --> I[Return result under the same contract]
    J[Catalog update] --> K[Build and validate new snapshot]
    K --> L[Atomically publish for new requests]
    L --> D
```

The key point is that a snapshot contains both the definitions and their corresponding implementations. Never read tool definitions from version A and then resolve callbacks from a global catalog that has already moved to version B.

## 2. Why Can In-Place Catalog Updates Break Contracts?

Suppose the model receives the `getOrderStatus` tool with this schema:

```json
{
  "type": "object",
  "properties": {
    "orderId": { "type": "string" }
  },
  "required": ["orderId"],
  "additionalProperties": false
}
```

The model returns a tool call:

```json
{
  "name": "getOrderStatus",
  "arguments": "{\"orderId\":\"ORD-2048\"}"
}
```

Meanwhile, the application updates the callback to a new version that requires `regionCode`, reinterprets `orderId`, or returns a different result structure. If the resolver looks up solely by the name `getOrderStatus`, the new callback could receive arguments generated against the old schema.

Common risks include:

- **Schema and callback version drift:** the model sends fields from the old schema, while the new callback expects new fields.
- **Parameter semantics change:** the same `customerId` meant an internal ID in one version and a public code in another.
- **Result structure change:** the model expects `status`, while the new callback returns only `state`.
- **Mid-request permission shifts:** a new tool becomes globally visible, allowing old requests or other tenants to resolve it.
- **Unsynchronized caches:** node A updated the callback while node B still serves the old schema or resolver.
- **Active conversations:** conversation history or tool calls were generated under the old catalog, while the next turn uses the new catalog.

A unique tool name only distinguishes callbacks within a single tool set. It does not guarantee that two implementations sharing a name share a compatible contract.

## 3. Distinguishing Catalog Version from Tool Contract Version

The two version types serve different purposes:

- **Catalog version** identifies a snapshot of the entire set of tools published at a point in time.
- **Tool contract version** identifies a single tool's contract, covering its name, input schema, semantics, and output.

Example:

| Catalog | Tool | Contract |
|---|---|---|
| `catalog-17` | `getOrderStatus` | `v1` |
| `catalog-18` | `getOrderStatus` | `v1` |
| `catalog-18` | `searchOrders` | `v2` |
| `catalog-19` | `getOrderStatus` | `v2` |

`catalog-18` can simply add a new tool without changing the `getOrderStatus:v1` contract. In that case, old and new requests can safely share the `v1` implementation if policy permits. When `getOrderStatus` undergoes an incompatible schema change, publish contract `v2` and retain `v1` during the transition period.

You do not need to put a version suffix in every tool name. For backward-compatible changes, keep the name stable. For breaking changes, introducing a new name like `getOrderStatusV2` clearly lets the model distinguish between the two capabilities. Versioned names must also obey uniqueness within the supplied tool set.

## 4. Classifying Compatible vs. Breaking Changes

Before publishing a new catalog, evaluate both the input schema and the output and semantics.

| Change | Typical Assessment | Conditions to Verify |
|---|---|---|
| Adding a new tool with a unique name | Compatible with existing tools | No name collisions; expose only to eligible requests |
| Improving description without changing behavior | Usually compatible | Verify whether model tool selection shifts |
| Adding an optional input field | Usually backward compatible | Old/new callback handles omitted field; provider supports the schema |
| Adding a required input field | Breaking change | Old models or clients will not know to send the new value |
| Removing or renaming an input field | Breaking change | Old tool calls may still send the old field; strict schemas may reject |
| Changing data type or unit | Breaking change | For example, changing `weight` from kilograms to grams alters meaning without changing the name |
| Narrowing an enum or value domain | Potentially breaking | Old models may send values that used to be valid |
| Expanding an enum | Conditional | Downstream callbacks/services must accept the new values |
| Adding a field to JSON result | Usually compatible if consumers ignore unknown fields | Check prompts, parsers, and strict consumers |
| Removing or changing type of a result field | Breaking change | Models or application code may depend on the old field |
| Changing semantics or side effects | Breaking even when schema is unchanged | Review authorization, confirmations, and business behavior |

"Adding an optional field" is compatible only if the callback provides a safe default and the provider/model accepts the optional representation. Some strict modes impose specific rules around `required`, nullable types, and `additionalProperties`; test the final schema against each model provider.

Changing a description can also alter which tool the model picks. Even though it does not break JSON structure, it remains a behavioral change that should be tested against representative prompts.

## 5. Using an Immutable Snapshot Per Request

Each request should capture a snapshot before calling the model. The snapshot keeps the callback list and version fixed throughout the entire tool calling loop.

Example of a simple snapshot class:

```java
public final class ToolCatalogSnapshot {

    private final String version;
    private final List<ToolCallback> callbacks;
    private final Map<String, ToolCallback> callbacksByName;

    public ToolCatalogSnapshot(String version, List<ToolCallback> callbacks) {
        this.version = Objects.requireNonNull(version);
        this.callbacks = List.copyOf(callbacks);

        Map<String, ToolCallback> index = new LinkedHashMap<>();
        for (ToolCallback callback : this.callbacks) {
            String name = callback.getToolDefinition().name();
            if (index.putIfAbsent(name, callback) != null) {
                throw new IllegalArgumentException("Duplicate tool name: " + name);
            }
        }
        this.callbacksByName = Map.copyOf(index);
    }

    public String version() {
        return version;
    }

    public List<ToolCallback> callbacks() {
        return callbacks;
    }

    public Optional<ToolCallback> find(String name) {
        return Optional.ofNullable(callbacksByName.get(name));
    }
}
```

The snapshot uses `List.copyOf` and an unmodifiable map after construction. Duplicate-name validation happens before the snapshot enters service. Callbacks inside should also be immutable with respect to `ToolDefinition`, schema, and contract version; never mutate a definition after publishing it.

An application service selects the snapshot, enforces permissions, and registers the exact callback list for the request:

```java
public String ask(String question, AuthenticatedUser user) {
    ToolCatalogSnapshot snapshot = catalogService.snapshotFor(user);

    Map<String, Object> trustedContext = Map.of(
            "userId", user.userId(),
            "tenantId", user.tenantId(),
            "catalogVersion", snapshot.version());

    return chatClient.prompt()
            .user(question)
            .toolContext(trustedContext)
            .tools(snapshot.callbacks())
            .call()
            .content();
}
```

In this example, `catalogService.snapshotFor(user)` returns a snapshot already filtered by server-side policy. The model sees only the tool definitions in `snapshot.callbacks()`. The callbacks from that snapshot execute throughout the same request. `catalogVersion` in `ToolContext` is helpful for logging and consistency checks; never use it as a substitute for authorization.

Note: in Spring AI 2.1, per-request `.tools(...)` appends to the client's `defaultTools(...)` rather than replacing the default list. If strict per-request catalog control is needed, keep that client free of default tools outside the snapshot. Reserve default tools for a small, stable set permitted across all requests.

## 6. Publishing a New Catalog Atomically

Never mutate individual entries inside a map being read concurrently by active requests. Build a complete snapshot, validate it, and swap the active pointer atomically.

```java
@Component
public class ActiveToolCatalog {

    private final AtomicReference<ToolCatalogSnapshot> active;

    public ActiveToolCatalog(ToolCatalogSnapshot initialSnapshot) {
        this.active = new AtomicReference<>(initialSnapshot);
    }

    public ToolCatalogSnapshot current() {
        return active.get();
    }

    public void publish(ToolCatalogSnapshot next) {
        Objects.requireNonNull(next);
        validateBeforePublish(next);
        active.set(next);
    }

    private void validateBeforePublish(ToolCatalogSnapshot snapshot) {
        if (snapshot.callbacks().isEmpty()) {
            throw new IllegalArgumentException("Tool catalog must not be empty");
        }
        // Perform contract checks, policy checks, and compatibility checks here.
    }
}
```

A request calls `current()` once and holds that snapshot reference for the entire loop. When `publish(next)` occurs, new requests receive the new snapshot while in-flight requests retain their reference to the old snapshot. Never mutate callbacks or maps inside an older snapshot.

In multi-instance deployments, `AtomicReference` guarantees atomicity only within a single JVM. A shared release mechanism is also needed:

1. Store the catalog version and snapshot contents in a central data store.
2. Validate and mark the new version as `READY`.
3. Broadcast the new catalog version event over a message bus or invalidation mechanism.
4. Each instance loads and validates the new snapshot, then atomically swaps its local reference.
5. Track which version each instance is serving and alert if any instance lags behind for too long.

Do not let instances receive the event before snapshot data has been committed. Events should carry an immutable version or ID so consumers fetch the exact finalized snapshot.

## 7. Role and Limitations of ToolCallbackResolver

`ToolCallbackResolver` is the interface for resolving a tool name into a callback:

```java
public interface ToolCallbackResolver {
    @Nullable
    ToolCallback resolve(String toolName);
}
```

Spring AI provides `StaticToolCallbackResolver` to resolve from a static callback list. In current Spring Boot auto-configuration, the default resolver is built from `ToolCallback` beans and tools provided by `ToolCallbackProvider` (certain MCP providers are excluded from eager listing to avoid network calls at startup).

For versioned catalogs, you can build a resolver backed by a snapshot:

```java
public final class SnapshotToolCallbackResolver implements ToolCallbackResolver {

    private final ToolCatalogSnapshot snapshot;

    public SnapshotToolCallbackResolver(ToolCatalogSnapshot snapshot) {
        this.snapshot = Objects.requireNonNull(snapshot);
    }

    @Override
    public ToolCallback resolve(String toolName) {
        return snapshot.find(toolName).orElse(null);
    }
}
```

This resolver is bound to a specific snapshot. If you use such a resolver in a custom tool-calling loop, ensure the exact same snapshot generated the tool definitions sent to the model.

Never assume a global singleton resolver can preserve every request's contract. The `resolve(String toolName)` signature receives only the name—no catalog version, session ID, tenant, or request context. If the same name exists in `v1` and `v2`, a global resolver cannot tell from the name alone which schema the model used to generate the tool call.

Therefore:

- For requests needing per-request catalogs or permissions, select the snapshot in the application service and pass the explicit callback list via `.tools(...)`.
- For custom loops, construct a resolver bound to the request/session snapshot and pass that resolver into the loop's `ToolCallingManager`.
- Use a global resolver only for names with stable semantics, or when names include explicit versions and access policies are strictly controlled.
- Never cache solely by name if callbacks can vary by version, tenant, or permission.

## 8. Understanding Resolution Fallback Correctly in Spring AI 2.x

In Spring AI 2.1, `ToolCallingManager` executes callbacks attached to the request. If the model requests a name absent from the request's callback list, the fallback mechanism can look up that name through `ToolCallbackResolver`, though fallback is disabled by default.

```yaml
spring:
  ai:
    tools:
      resolution:
        fallback:
          enabled: false
```

Enable fallback only when the application genuinely needs that behavior and strictly controls the entire set of callbacks the resolver can return:

```yaml
spring:
  ai:
    tools:
      resolution:
        fallback:
          enabled: true
```

Or when constructing `ToolCallingManager` manually:

```java
ToolCallingManager manager = ToolCallingManager.builder()
        .toolCallbackResolver(snapshotResolver)
        .resolutionFallbackEnabled(true)
        .build();
```

Fallback expands the scope of executable tools: the model can invoke a callback the current request did not attach if the resolver finds the name. If the global resolver contains data-deletion, refund, or account-mutation tools, enabling fallback can bypass the request's intended tool-list restriction. Never use fallback as an automatic catalog-update mechanism across tenants.

## 9. Important Differences Between Spring AI 1.x and 2.x

Dynamic examples must be interpreted according to the exact version:

| Aspect | Spring AI 1.x | Spring AI 2.x |
|---|---|---|
| Name-based resolution | Included `toolNames(...)` and `SpringBeanToolCallbackResolver` for function beans | The name-resolved function bean resolver pattern was removed |
| Function-bean tools | Could register `Function`, `Supplier`, `Consumer`, `BiFunction` and resolve by bean name | Register explicit callbacks via `FunctionToolCallback` or `ToolCallback` beans |
| Per-request tools | Passed callbacks or names using the version's API | `.tools(...)` / `.defaultTools(...)` with POJOs, `ToolCallback`, `ToolCallbackProvider` |
| Resolver | `DelegatingToolCallbackResolver` composing child resolvers was common | `ToolCallbackResolver` still exists for dynamic resolution and resolution fallback; request callbacks form the default execution scope |
| Fallback | Name-based bean resolution tied to the legacy resolver | Resolver fallback for callbacks outside the request is disabled by default since 2.0.1 |

Spring AI 2.0 removed `SpringBeanToolCallbackResolver` and the `toolNames(...)` API for resolving bare function beans by name. When upgrading, convert function beans into explicit `ToolCallback` beans or pass callbacks/`@Tool` objects directly. Never copy 1.x examples into a 2.x application without checking the API.

## 10. Preserving Compatibility with Adapters and Aliases

When a contract change cannot be made additively, maintain an adapter for the old version during the transition period.

For example, the old contract accepts `orderId`; the new contract adds `includeShipment` and returns shipping data:

```java
public record OrderStatusRequestV1(String orderId) {}

public record OrderStatusRequestV2(
        String orderId,
        boolean includeShipment) {}

public record OrderStatusResponseV1(
        String orderId,
        String status) {}

public record OrderStatusResponseV2(
        String orderId,
        String status,
        ShipmentSummary shipment) {}
```

You can keep both tool definitions in parallel:

```java
ToolCallback orderStatusV1 = FunctionToolCallback
        .builder("getOrderStatus", (OrderStatusRequestV1 request) ->
                orderService.findStatusV1(request.orderId()))
        .description("Look up order status by order ID.")
        .inputType(OrderStatusRequestV1.class)
        .build();

ToolCallback orderStatusV2 = FunctionToolCallback
        .builder("getOrderStatusV2", (OrderStatusRequestV2 request) ->
                orderService.findStatusV2(request.orderId(), request.includeShipment()))
        .description("Look up order status and optional shipping details.")
        .inputType(OrderStatusRequestV2.class)
        .build();
```

The application can include both callbacks in the catalog during migration, or serve `v1`/`v2` by user cohort. The `v1` adapter can call the new service internally and map the result back to `OrderStatusResponseV1`, preserving the legacy contract while internal logic upgrades.

Do not retain old aliases indefinitely if they make model selection ambiguous. Descriptions must clearly explain scope and when to use each version. Remove old aliases and callbacks only after the transition window ends and no active requests/sessions still depend on `v1`.

## 11. Rollout Workflow for Catalog Changes

A release workflow can be broken into stages:

1. **Design:** document tool name, schema, result contract, side effects, permissions, and current version.
2. **Classify the change:** determine whether it is additive or breaking; if breaking, create a new contract version or tool name.
3. **Build in parallel:** create the new callback while keeping the old callback intact. Never mutate a callback object serving live requests.
4. **Pre-publish checks:** validate unique names, JSON schemas, compatibility fixtures, authorization, and output behavior.
5. **Canary:** expose the new catalog to a small cohort of requests/tenants via server-side policy or feature flags.
6. **Observe:** measure call volume, deserialization errors, business errors, callback latency, and model mis-selection rates by catalog version.
7. **Expand:** grow the cohort once metrics stabilize; keep the ability to roll back to the previous snapshot.
8. **Deprecate:** mark the old tool deprecated in administrative metadata and stop exposing it to new requests once traffic drops to an acceptable threshold.
9. **Retire:** remove the old callback after active requests/sessions, conversation data, and remaining dependent consumers have expired.

Never delete the old callback immediately after publishing a new schema. In-flight requests may still hold the old snapshot; multi-turn conversations or integrated clients can also continue emitting the old name.

## 12. Rollback and Cache Management

Rollback should mean switching the active pointer back to an already-verified snapshot, not patching individual callbacks in place.

A snapshot should record:

- Immutable version and creation timestamp.
- Hash of the list of names, descriptions, and schemas.
- Contract version of each tool.
- Release source and rollout status.
- Compatibility verification results.

Callback caches should be keyed by at least `catalogVersion + toolName`, or by contract version/schema hash. Caching solely by name can serve a stale or newer callback that mismatches the schema the request actually saw.

In multi-instance deployments:

- Use versioned invalidation events so every node learns about new snapshots.
- Retain the prior snapshot for the rollback window.
- Do not rely solely on TTL when updates require rapid synchronization.
- Emit metrics for each instance's active version.
- If a node fails to load a new snapshot, keep the last valid snapshot and report a stale status; never serve a half-old, half-new catalog.

If a conversation session must preserve its contract across multiple requests, store the catalog version in session state and select the matching snapshot on subsequent requests. If the old version has already been retired, the application needs an explicit migration policy such as adapter mapping or starting a new conversation. Never silently route an old tool call to a callback with different semantics.

## 13. Authorization Must Still Be Checked at Execution Time

Catalogs can be filtered by role or tenant to reduce the tools visible to the model. However, a tool appearing in a snapshot does not prove the user still holds permission when the callback executes.

Maintain two layers:

- **Exposure policy:** determines which tools appear in the request's tool definitions based on principal, tenant, feature flags, and use case.
- **Execution authorization:** the callback/service re-verifies user, tenant, resource, and action right before execution.

Permissions can be revoked after a request starts. For sensitive operations, the service must evaluate the latest policy at execution time. `ToolContext` should carry authenticated identity and catalog version for tracing; never accept `userId`, `tenantId`, roles, or permissions from model-generated arguments.

In particular, never enable global resolver fallback simply to "make tools easier to find." When fallback is required, the resolver must return only callbacks within an allowlist matching the security boundary. Because `resolve(String)` receives no request context, per-tenant/per-user filtering must happen before constructing a per-request resolver or inside the callback using trusted context.

## 14. Contract Testing Before and After Updates

Catalog testing must verify not only that callbacks run, but also that schemas seen by the model still match their implementations.

| Test Category | Content | Expectation |
|---|---|---|
| Snapshot | Build snapshot from callback list | Unique names; immutable list and map |
| Schema contract | Compare `ToolDefinition.inputSchema()` with fixture | No unintended breaking changes |
| Result contract | Inspect JSON/text results | Legacy fields and semantics remain intact in old versions |
| Request binding | Capture v1 snapshot then publish v2 | v1 requests still invoke v1 callbacks |
| New request | Create request after publish | Receives v2 callbacks and schemas |
| Resolver | Look up names present/absent in snapshot | Returns exact callback or `null` |
| Fallback | Callback absent from request | Does not execute when fallback is off; executes only if policy allows when on |
| Rollback | Switch active snapshot to prior version | New requests use verified prior version |
| Cache | Same name across two contract versions | Never returns a callback from the wrong cached version |
| Tenant | Two tenants with distinct catalogs | No cross-tenant tool or data leakage |
| Concurrency | Concurrent requests during publish | Each request uses one consistent snapshot |
| Session migration | Conversation still holds old version | Explicit adapter or expiration policy applies |

Keep fixtures for legacy tool calls to confirm new callbacks do not accidentally misinterpret old payloads. For description edits, run representative prompt suites to observe whether tool selection remains accurate. Live provider tests can run in a separate stage; snapshot and schema unit tests require no model calls.

## 15. Observing the Catalog in Production

Metrics and logs should include catalog version and contract version, not just tool names. Useful fields include:

- `catalogVersion`, `toolName`, `contractVersion`.
- Request/session correlation ID and properly normalized or anonymized tenant ID.
- Callback invocation counts, successes, failures, and authorization denials.
- Schema/deserialization errors and business error codes.
- Callback latency and timeout rates.
- Invocation rate of deprecated tools after publishing a new version.
- Active version per instance and synchronization status.

Do not log raw arguments or full results if they contain personal data, payment details, or secrets. You can log schema hashes and error codes to compare across releases without storing sensitive payloads.

Spring AI provides Micrometer observations for tool calls, capturing tool name, metadata, and execution duration. You can attach catalog version via observation conventions or application-layer instrumentation. Exporting arguments/results onto spans requires careful sensitive-data review; Spring AI keeps those contents disabled by default.

## 16. Update Patterns That Easily Break Contracts

| Practice | Problem | Better Management Approach |
|---|---|---|
| Mutating callbacks in a global map during active requests | Old schemas can invoke new implementations | Capture an immutable snapshot per request |
| Versioning schemas without versioning results | Model receives unexpected output structures | Version both input and result contracts |
| Caching callbacks solely by name | Can invoke the wrong implementation across catalog versions | Cache by catalog/contract version and schema hash |
| Enabling resolution fallback to discover all tools | Model can call tools omitted from the request | Keep fallback off or use a per-request allowlisted resolver |
| Changing parameter meaning while keeping the name | Tool call parses but executes wrong business logic | Create a new contract/name and keep an old adapter |
| Deleting old tools immediately after rollout | Active conversations or legacy consumers still call old names | Deprecate, monitor traffic, then retire |
| Updating only a single instance | Nodes serve inconsistent catalogs | Publish versioned snapshots and sync via events |
| Testing only JSON schemas | Misses description, result, or permission regressions | Contract-test full tool behavior |

## 17. Checklist for Safe Catalog Management

- Each snapshot has an immutable version and a callback list verified for unique names.
- Tool definitions and callback implementations belong to the same contract version.
- Each request captures one snapshot and uses it for the entire tool calling loop.
- Default tools contain only stable capabilities; catalog-driven tools are attached per request.
- Additive vs. breaking changes are classified for inputs, outputs, and semantics.
- Breaking changes use new names/contract versions and compatible adapters during transition.
- New snapshots are validated before publish and swapped active atomically.
- Cache keys include version; rollbacks revert to verified snapshots.
- Resolution fallback stays disabled unless clearly justified with a tight allowlist.
- Exposure policy and service-level authorization are tested independently.
- Tests cover in-flight requests, new requests, rollback, caching, tenants, and session migration.
- Metrics/logs record catalog version without leaking sensitive arguments or outputs.

## 18. References

- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallback`, `ToolDefinition`, `.tools(...)`, `.defaultTools(...)`, `ToolCallbackResolver`, and resolution fallback.
- [Spring AI 2.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/2.0/api/tools.html): tool calling and tool resolution architecture changes in the 2.x line.
- [Spring AI 1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html): dynamic resolution via `toolNames(...)`, `SpringBeanToolCallbackResolver`, and `DelegatingToolCallbackResolver` in the 1.x line.
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): removal of `SpringBeanToolCallbackResolver`/`toolNames(...)` and resolution fallback changes in 2.0/2.0.1.

Safe catalog management ensures every request sees and executes against the same contract. Immutable snapshots, tool versioning, parallel rollouts, tightly scoped resolvers, and compatibility tests allow an application to add or replace tools without breaking active conversations relying on earlier contracts.
