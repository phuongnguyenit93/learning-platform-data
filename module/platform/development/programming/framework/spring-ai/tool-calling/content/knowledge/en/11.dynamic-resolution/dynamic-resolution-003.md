# Creating a Custom Resolver for a Dynamic Tool Catalog

In a small application, the tool list is usually declared statically using `@Tool`, `FunctionToolCallback`, or `ToolCallback` beans. As a system grows with multiple business domains, plugins, tenants, or configuration-driven integrations, registering every callback at startup becomes difficult to manage. In that situation, the application can use `ToolCallbackResolver` to look up callbacks by name at execution time.

`ToolCallbackResolver` is a small yet crucial extension point in Spring AI: it takes a tool name and returns the matching `ToolCallback`, or `null` if none is found. A custom resolver can query a catalog in a database, registry, plugin configuration, or remote service, and then build or retrieve a callback constructed from the tool's metadata.

In the `SPRING_AI_TOOL_CALLING` module, the resolver only handles the step of mapping a name to a callback. The application remains responsible for exposing the right tools to the model, validating inputs, enforcing permissions, executing business logic, bounding call counts, and handling errors.

## 1. Where Does ToolCallbackResolver Fit in the Tool Calling Lifecycle?

A `ToolCallback` holds both the definition visible to the model and the application-side execution logic. The definition includes the name, description, and input JSON Schema. When the model emits a tool call, `ToolCallingManager` needs to find the callback with a matching name to execute it.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Application / ChatClient
    participant M as Model
    participant T as ToolCallingManager
    participant R as ToolCallbackResolver
    participant C as ToolCallback
    participant S as Business Service

    U->>A: Business operation request
    A->>M: Prompt + tool definitions
    M-->>A: Tool call: name + JSON arguments
    A->>T: Orchestrate tool call
    T->>R: resolve(toolName)
    R-->>T: ToolCallback or null
    T->>C: call(arguments, ToolContext)
    C->>S: Check permissions and execute
    S-->>C: Result
    C-->>T: Tool result
    T->>M: Send tool result
    M-->>A: Final answer
    A-->>U: Response
```

The resolver contract is concise:

```java
package org.springframework.ai.tool.resolution;

import org.springframework.ai.tool.ToolCallback;

public interface ToolCallbackResolver {
    ToolCallback resolve(String toolName);
}
```

In the Spring AI API, `resolve` may return `null` when a tool is not found. Therefore, a resolver should never fabricate a dummy callback for an invalid name. Returning `null` lets `ToolCallingManager` continue through other resolution strategies if the resolver is composed inside a `DelegatingToolCallbackResolver`, or report a missing-callback error at execution time.

## 2. When Do You Need a Custom Resolver?

The default resolver is usually sufficient when an application has a fixed set of callbacks. Spring Boot can build a `StaticToolCallbackResolver` from `ToolCallback` beans and callbacks supplied by `ToolCallbackProvider`; MCP providers are excluded from static enumeration to avoid connecting and listing tools prematurely. A custom resolver becomes useful when the tool catalog changes via configuration or is managed outside the application.

| Catalog Source | How the Resolver Can Work |
| --- | --- |
| Database | Look up active tools by name, read description/schema/version, and create callbacks |
| Plugin registry | Look up installed plugins, verify status, and obtain the corresponding callback |
| Service registry | Find registered adapters or endpoints, then create proxy callbacks |
| Per-tenant configuration | Look up integration settings by namespace; tenant permissions must still be verified at execution time |
| Large catalog | Use versioned or TTL-based caching to avoid querying a remote registry on every call |

Do not introduce a resolver just because you can. If the tool list is small and stable, passing callbacks directly via `.tools(...)` is simpler and makes request permissions explicit. A resolver makes sense when mapping a name to a callback genuinely needs to happen dynamically.

## 3. API Differences Between Spring AI 1.x and 2.x

`ToolCallbackResolver` has existed since Spring AI 1.0, but how it integrates with requests has evolved across generations.

| Version | How the Resolver Is Used |
| --- | --- |
| Spring AI 1.0.x | Clients could supply tool names to `ChatClient` or `ChatModel`; the server-side resolver mapped those names to callbacks for execution |
| Spring AI 2.0.x and 2.1.x | The primary model is registering `ToolCallback` explicitly with the request or client. The resolver is still used for name-based lookup and fallback when enabled |

In Spring AI 2.x, `spring.ai.tools.resolution.fallback.enabled` defaults to `false`. Only when this property is enabled will `ToolCallingManager` try looking up a tool by name through the resolver if the model requests a tool not present in the request's callback list. You can enable it in configuration:

```yaml
spring:
  ai:
    tools:
      resolution:
        fallback:
          enabled: true
```

If creating `ToolCallingManager` manually, the builder also provides `.resolutionFallbackEnabled(true)`. Always verify the exact API against your project's dependency version.

A common misconception: the resolver does not automatically publish the entire tool catalog to the model. The model must be given tool definitions through the request or a separate discovery/publication mechanism. The resolver handles finding the callback when the application needs to execute a tool name. For large catalogs, you can use search or progressive disclosure to include only relevant tools in a request; the resolver then handles resolving callbacks by name.

<badge color="warning">Security Note</badge>

When resolution fallback is enabled in Spring AI 2.x, any tool the resolver can return becomes executable if the model requests the matching name, even if the request did not attach that callback. Do not enable global fallback if the resolver exposes data-writing, administrative, or high-impact tools without proper scoping and authorization checks.

## 4. Designing a Dynamic Tool Catalog

Never store arbitrary Java code or executable expressions in a database and evaluate them directly. The catalog should store metadata and an operation key; the application maps that key to an explicitly coded and allowlisted adapter.

For example, a catalog record can include:

| Field | Meaning |
| --- | --- |
| `name` | Stable, unique tool name, such as `crm.customer.lookup` |
| `description` | Description of purpose and how the model should use the tool |
| `inputSchema` | Input JSON Schema |
| `operationKey` | Key pointing to an allowlisted business adapter |
| `permissionKey` | Business permission required to invoke the tool |
| `version` | Configuration version used to invalidate/refresh the callback cache |
| `enabled` | Flag indicating whether resolution is allowed |

Tool descriptor DTO:

```java
public record DynamicToolSpec(
        String name,
        String description,
        String inputSchema,
        String operationKey,
        String permissionKey,
        long version,
        boolean enabled) {
}
```

The repository returns only tools currently permitted for resolution:

```java
import java.util.Optional;

public interface DynamicToolCatalog {
    Optional<DynamicToolSpec> findEnabledByName(String toolName);
}
```

`operationKey` is not an arbitrary URL or user-configured class name. For instance, `crm.customer.lookup` can map to a `CustomerGateway` adapter registered in application code. This lets you update descriptions, schemas, or tool status without turning the database into an arbitrary code execution engine.

## 5. Building a ToolCallback from a Dynamic Descriptor

To illustrate completely, let us build a shared callback for tools defined in the catalog. The callback holds a `ToolDefinition` constructed from metadata and forwards JSON arguments to a controlled executor.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Map;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.execution.ToolExecutionException;
import org.springframework.ai.tool.metadata.ToolMetadata;

public final class CatalogToolCallback implements ToolCallback {

    private final DynamicToolSpec spec;
    private final ToolDefinition definition;
    private final ToolMetadata metadata;
    private final ObjectMapper objectMapper;
    private final JsonSchemaValidator schemaValidator;
    private final DynamicToolExecutor executor;

    public CatalogToolCallback(
            DynamicToolSpec spec,
            ObjectMapper objectMapper,
            JsonSchemaValidator schemaValidator,
            DynamicToolExecutor executor) {
        this.spec = spec;
        this.definition = ToolDefinition.builder()
                .name(spec.name())
                .description(spec.description())
                .inputSchema(spec.inputSchema())
                .build();
        this.metadata = ToolMetadata.builder().build();
        this.objectMapper = objectMapper;
        this.schemaValidator = schemaValidator;
        this.executor = executor;
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return definition;
    }

    @Override
    public ToolMetadata getToolMetadata() {
        return metadata;
    }

    @Override
    public String call(String toolInput) {
        return call(toolInput, new ToolContext(Map.of()));
    }

    @Override
    public String call(String toolInput, ToolContext toolContext) {
        try {
            JsonNode arguments = objectMapper.readTree(toolInput);
            schemaValidator.validate(spec.inputSchema(), arguments);

            ToolContext context = toolContext != null
                    ? toolContext
                    : new ToolContext(Map.of());

            Object result = executor.execute(spec, arguments, context);
            return objectMapper.writeValueAsString(result);
        }
        catch (ToolExecutionException exception) {
            throw exception;
        }
        catch (Exception exception) {
            throw new ToolExecutionException(
                    definition,
                    new IllegalStateException("Tool execution failed", exception));
        }
    }
}
```

`JsonSchemaValidator` and `DynamicToolExecutor` are application-defined abstractions. The validator validates JSON against the vetted schema. The executor maps `operationKey` to an allowlisted adapter, verifies permissions, and executes business logic. `ObjectMapper` serializes the result to JSON text to return to the model.

Example of the two application interfaces:

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.ai.chat.model.ToolContext;

public interface JsonSchemaValidator {
    void validate(String schema, JsonNode arguments);
}

public interface DynamicToolExecutor {
    Object execute(
            DynamicToolSpec spec,
            JsonNode arguments,
            ToolContext toolContext);
}
```

This callback illustrates one way to materialize a dynamically defined schema catalog. If a tool has a stable Java DTO, prefer `FunctionToolCallback` or `MethodToolCallback` to leverage built-in type conversion and schema generation. A custom callback fits best when the input structure is truly configured dynamically and must be validated against a JSON Schema.

## 6. Writing a Catalog Lookup Resolver with Version-Based Caching

The resolver looks up a tool by name, checks its status, and then uses a factory to create the callback. Because `resolve` is a synchronous call, avoid calling a slow remote registry on every lookup. Caching by name and version avoids recreating callbacks on each invocation while still replacing the callback whenever metadata or schema changes.

```java
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.resolution.ToolCallbackResolver;

public final class CatalogToolCallbackResolver implements ToolCallbackResolver {

    private final DynamicToolCatalog catalog;
    private final CatalogToolCallbackFactory callbackFactory;
    private final ConcurrentMap<String, CachedCallback> cache =
            new ConcurrentHashMap<>();

    public CatalogToolCallbackResolver(
            DynamicToolCatalog catalog,
            CatalogToolCallbackFactory callbackFactory) {
        this.catalog = catalog;
        this.callbackFactory = callbackFactory;
    }

    @Override
    public ToolCallback resolve(String toolName) {
        if (toolName == null || toolName.isBlank()) {
            return null;
        }

        Optional<DynamicToolSpec> result = catalog.findEnabledByName(toolName);
        if (result.isEmpty()) {
            cache.remove(toolName);
            return null;
        }

        DynamicToolSpec spec = result.get();
        return cache.compute(toolName, (name, current) -> {
            if (current != null && current.version() == spec.version()) {
                return current;
            }
            return new CachedCallback(
                    spec.version(), callbackFactory.create(spec));
        }).callback();
    }

    public void evict(String toolName) {
        cache.remove(toolName);
    }

    private record CachedCallback(long version, ToolCallback callback) {
    }
}
```

Factory creating callbacks from metadata returned by the catalog:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.stereotype.Component;

@Component
class CatalogToolCallbackFactory {

    private final ObjectMapper objectMapper;
    private final JsonSchemaValidator schemaValidator;
    private final DynamicToolExecutor executor;

    CatalogToolCallbackFactory(
            ObjectMapper objectMapper,
            JsonSchemaValidator schemaValidator,
            DynamicToolExecutor executor) {
        this.objectMapper = objectMapper;
        this.schemaValidator = schemaValidator;
        this.executor = executor;
    }

    ToolCallback create(DynamicToolSpec spec) {
        return new CatalogToolCallback(
                spec, objectMapper, schemaValidator, executor);
    }
}
```

In this example, `version` must be incremented whenever the name, description, schema, permission, or operation changes. This cache avoids rebuilding callback instances, though the resolver still queries the catalog on each `resolve`; if the catalog is remote, add metadata/TTL caching at the catalog layer or use a synchronized local registry. When a tool is deleted or disabled, the resolver removes it from the cache and returns `null`. In multi-instance deployments, you need synchronized invalidation or a TTL; a local cache does not automatically know when another instance updates the catalog. You can use Caffeine, Redis, or domain events to manage caching at your system's scale.

## 7. Registering the Resolver with Spring Boot

When using Spring Boot auto-configuration, you can provide a `ToolCallbackResolver` bean to replace the default resolution strategy. If the application still has static callbacks, combine your dynamic resolver with `StaticToolCallbackResolver` to preserve lookup for callback beans.

```java
import java.util.List;

import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.resolution.DelegatingToolCallbackResolver;
import org.springframework.ai.tool.resolution.StaticToolCallbackResolver;
import org.springframework.ai.tool.resolution.ToolCallbackResolver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ToolResolutionConfiguration {

    @Bean
    ToolCallbackResolver toolCallbackResolver(
            DynamicToolCatalog catalog,
            CatalogToolCallbackFactory callbackFactory,
            List<ToolCallback> staticCallbacks) {

        ToolCallbackResolver dynamicResolver =
                new CatalogToolCallbackResolver(catalog, callbackFactory);
        ToolCallbackResolver staticResolver =
                new StaticToolCallbackResolver(staticCallbacks);

        return new DelegatingToolCallbackResolver(
                List.of(dynamicResolver, staticResolver));
    }
}
```

`DelegatingToolCallbackResolver` tries resolvers in order and returns the first callback found. In the example, the dynamic catalog takes precedence over static callbacks. If tool names could collide between the two sources, enforce namespacing or detect duplicates while loading the catalog; do not rely on resolver order to mask conflicts.

If the application also uses `ToolCallbackProvider`, include provider-supplied callbacks in the corresponding static strategy or use auto-configuration appropriate to your Spring AI version. Whenever replacing the default resolver bean, double-check every callback source the application needs to keep.

## 8. ToolContext and Authorization When the Resolver Receives No Context

The `resolve(String toolName)` signature receives only the tool name. The resolver does not receive `ToolContext`, principal, or tenant. This is a critical design constraint:

- The resolver can look up tool metadata by global name, verify the tool is active, and create the callback.
- The callback receives `ToolContext` at execution time via `call(String, ToolContext)`.
- The executor must extract the principal and tenant from the application-supplied context, then verify permissions for the specific tool and resource.

Do not use `ThreadLocal`, per-request static variables, or assume the resolver always runs on the same thread to pass tenant info. Blocking, async, and reactive flows can switch threads; doing so easily leaks context across requests.

Example of an executor verifying permissions before calling the adapter:

```java
import org.springframework.security.access.AccessDeniedException;

public Object execute(
        DynamicToolSpec spec,
        JsonNode arguments,
        ToolContext toolContext) {

    Object principalValue = toolContext.getContext().get("principalId");
    Object tenantValue = toolContext.getContext().get("tenantId");

    if (!(principalValue instanceof String principalId) || principalId.isBlank()
            || !(tenantValue instanceof String tenantId) || tenantId.isBlank()) {
        throw new AccessDeniedException("Missing authenticated context");
    }

    permissionService.assertCanInvoke(
            principalId, tenantId, spec.permissionKey());

    return operationRegistry.execute(
            spec.operationKey(), tenantId, arguments);
}
```

`permissionService` and `operationRegistry` are application components. The registry maps only registered `operationKey` values to trusted adapters. The underlying service must still check permissions on each record; permission to invoke a tool does not imply permission to access every resource.

Clearing caches or disabling a tool only prevents subsequent resolutions. A callback already attached to a request prior to revocation may still be invoked; therefore, the executor must re-verify tool status and permissions immediately before performing any side effect.

If the tool catalog differs per tenant or user, do not let a global resolver attempt to choose callbacks based on a request context it does not receive. Choose one of the following approaches instead:

1. Build the list of permitted callbacks for the request after authenticating the user, then pass it via `.tools(...)`.
2. Use stable namespaced tool names, while the callback enforces tenant checks via `ToolContext`.
3. If tool schemas and capabilities genuinely differ per tenant, construct callbacks from verified configuration and expose only the matching callbacks in that request.

## 9. Security When Enabling Dynamic Resolution

A resolver expands the set of tools an application can locate. If the catalog is unconstrained, the model could request operations beyond what the current user is allowed to perform.

- **Constrain catalog sources.** Read only from a trusted database/registry; verify signatures or admin permissions if metadata is imported from external systems.
- **Allowlist operations.** `operationKey` must map to an adapter registered in code. Never allow configuring arbitrary class names, scripts, SQL, or URLs for direct execution.
- **Validate schemas.** Validate JSON Schemas before saving and before using them; cap schema size, object depth, field count, and argument payload size.
- **Authorize at invocation time.** Check principal, tenant, permission key, and resource ownership using `ToolContext` and security services.
- **Bound the resolvable catalog.** Disable revoked tools, group tools narrowly, and avoid enabling global fallback for high-risk tools.
- **Prevent name collisions.** Tool names must be unique within the set provided to the model. Use namespaces such as `crm.customer.lookup` or `billing.invoice.read`.
- **Control caching.** When a tool's permissions are revoked or its schema changes, invalidate caches across all instances using your chosen mechanism.
- **Avoid logging sensitive data.** Log tool name, version, outcome, and correlation ID; do not log raw arguments, tokens, or full results by default.
- **Bound execution.** Enforce timeouts, rate limits, per-turn invocation caps, and idempotency for write operations.

In Spring AI 2.x, enabling `spring.ai.tools.resolution.fallback.enabled=true` means a tool in the resolver can execute even if the current request did not attach that callback. Only enable it when the returned catalog is strictly constrained and callbacks still enforce authorization at runtime. For sensitive operations, the safer approach is passing only permitted callbacks to the specific request.

## 10. Error Handling and Catalog Lifecycle

The resolver should distinguish the following scenarios:

| Scenario | Appropriate Behavior |
| --- | --- |
| Blank or malformed name | Return `null` without querying the data source |
| Tool does not exist | Return `null` to indicate no callback was found |
| Tool is disabled or revoked | Evict from cache and return `null` |
| Invalid metadata or schema | Do not create callback; log configuration error safely |
| Factory fails to create callback | Record configuration error and throw an appropriate exception; do not return an empty callback |
| JSON arguments violate schema | Callback rejects before invoking the adapter |
| Insufficient permissions | Executor denies before any side effect |
| Target service error | Throw `ToolExecutionException` so `ToolExecutionExceptionProcessor` handles it |

For a custom `ToolCallback`, when execution fails, throw `ToolExecutionException` bound to the callback's `ToolDefinition`. Depending on configuration, `ToolExecutionExceptionProcessor` can convert controlled errors into a message for the model or propagate them to the caller. Never include stack traces, SQL, secrets, or internal details in messages sent back to the model.

When updating the catalog, follow a versioning workflow:

1. Validate name, description, schema, operation key, and permission key.
2. Save the new version in an inactive state.
3. Run validation/contract tests against the schema and adapter.
4. Activate the new version and emit a cache invalidation event.
5. Retire the old version once all instances have updated.

Avoid editing an active schema in place without incrementing the version. If the model has already received the old schema while the callback is swapped mid-conversation, the model could send arguments that no longer match the new callback.

## 11. Testing the Resolver and Dynamic Callbacks

Test the resolver in isolation with a mock catalog, then test the callback with JSON fixtures and `ToolContext`. No real model calls are needed for these tests.

| Scope | Cases to Verify |
| --- | --- |
| Lookup | Valid name returns the right callback; unknown name returns `null` |
| Status | Disabled or revoked tools are no longer resolved |
| Cache | Same version reuses callback; new version creates a new callback |
| Invalidation | Deleting or disabling a tool evicts the cache entry |
| Schema | Valid schema is attached to `ToolDefinition`; invalid arguments are rejected |
| Executor | Operation key invokes only allowlisted adapters |
| Permissions | Missing principal, wrong tenant, or missing permission never invokes the adapter |
| Context | `ToolContext` reaches the callback and executor for the right invocation |
| Fallback | Spring AI 2.x resolves callbacks outside the request only when fallback is enabled |
| Conflicts | Duplicate names between the dynamic catalog and static callbacks are detected |
| Errors | Business errors are translated into a safe `ToolExecutionException` |

Resolver unit test example:

```java
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.ai.tool.ToolCallback;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@Test
void returnsNullWhenToolIsNotInCatalog() {
    when(catalog.findEnabledByName("crm.customer.unknown"))
            .thenReturn(Optional.empty());

    ToolCallback callback = resolver.resolve("crm.customer.unknown");

    assertThat(callback).isNull();
}

@Test
void reusesCallbackForSameCatalogVersion() {
    DynamicToolSpec spec = new DynamicToolSpec(
            "crm.customer.lookup",
            "Look up customer",
            "{\"type\":\"object\",\"properties\":{}}",
            "CRM_CUSTOMER_LOOKUP",
            "customer:read",
            4L,
            true);
    when(catalog.findEnabledByName(spec.name()))
            .thenReturn(Optional.of(spec));

    ToolCallback first = resolver.resolve(spec.name());
    ToolCallback second = resolver.resolve(spec.name());

    assertThat(second).isSameAs(first);
    verify(callbackFactory, times(1)).create(spec);
}
```

These tests assume `catalog`, `callbackFactory`, and `resolver` are initialized via Mockito fixtures. Add tests for version bumps, disabled tools, and executor permission denials. At the integration level, verify `ToolCallingManager` configuration to confirm resolution fallback matches the environment's expected setting.

## 12. Choosing a Tool Publication Strategy for Catalog Scale

Two tasks must be kept distinct: **publishing tool definitions** so the model knows names and schemas, and **resolving callbacks** so the application executes the right tool name. `ToolCallbackResolver` solves the second task.

| Requirement | Approach |
| --- | --- |
| Few tools, fixed permissions | Register callbacks directly via `.tools(...)` or `.defaultTools(...)` |
| Dynamic catalog, small per request | Query catalog after authentication, build an allowlisted callback list, and pass via `.tools(...)` |
| Large catalog, model discovers tools on demand | Use tool discovery / progressive disclosure to expose relevant tool groups; resolver handles name resolution at execution |
| Integrating tool names from a legacy system | Use a custom resolver to map published names to matching callbacks; control fallback and permissions |

When the catalog is very large, do not send every schema to the model on every request. You can provide a catalog search tool and then supply the selected tool definitions in the next turn. `ToolCallbackResolver` does not replace this discovery mechanism; it is the name-based dispatch component.

## 13. Implementation Workflow

1. Identify the catalog source and tool metadata format.
2. Design unique tool names, descriptions, JSON Schemas, operation keys, permission keys, and versions.
3. Create a repository/catalog to query active tools.
4. Create a factory that builds `ToolCallback` from validated metadata.
5. Implement `ToolCallbackResolver.resolve(String)` to look up, cache, and return `null` when missing.
6. Combine the dynamic resolver with a static resolver if the application still defines callback beans.
7. Configure how tool definitions are exposed to the model and decide whether resolution fallback is needed.
8. Enforce permissions inside the callback/executor using application-supplied `ToolContext`.
9. Add cache invalidation, timeouts, rate limits, logging, and invocation limits.
10. Test lookup, schema validation, caching, authorization, errors, and fallback behavior for your Spring AI version.

`ToolCallbackResolver` helps decouple tool catalogs from hardcoded startup wiring. A well-designed resolver only returns registered callbacks, while callbacks and backend services remain responsible for schema validation, authorization, and business side effects. By clearly separating tool publication from callback resolution and scoping fallback by request and tenant, an application can support dynamic tool catalogs while keeping execution control intact.

## References

- [Spring AI 2.1 — Tool Calling and Tool Resolution](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 1.0 — Tool Calling and name-based resolution](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [ToolCallbackResolver API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/resolution/ToolCallbackResolver.html)
- [DelegatingToolCallbackResolver API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/resolution/DelegatingToolCallbackResolver.html)
- [StaticToolCallbackResolver API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/resolution/StaticToolCallbackResolver.html)
- [ToolExecutionException API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/execution/ToolExecutionException.html)
