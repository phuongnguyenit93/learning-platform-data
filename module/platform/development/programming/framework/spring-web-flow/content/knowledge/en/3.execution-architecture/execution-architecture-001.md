# FlowDefinitionRegistry and Definition Lookup

## 1. Role in Spring Web Flow Execution Architecture

In **Spring Web Flow**, a multi-step web journey is described by a **flow definition**: a collection of `state`s, `event`s, `transition`s, and optionally `subflow`s. For example, a checkout journey includes viewing the cart, entering an address, confirming, and completing the order. A Spring MVC controller does not need to maintain a series of navigation conditions for each step; Web Flow uses the definition to decide the next step.

`FlowDefinitionRegistry` is **the place to register and look up flow definitions by ID** in the application. When Web Flow needs to handle a flow named `checkout`, or when the `checkout` flow calls the `address` subflow, the system must find the corresponding definition. The registry handles this task.

> **Important distinction:** The registry stores/looks up **process templates** (`FlowDefinition`), not **the running progress of individual users** (`FlowExecution`). Two users opening the same `checkout` flow can share the same definition while having two separate executions with their own state and data.

After this lesson, you will be able to:

- Explain the relationship between `FlowDefinitionRegistry`, `FlowDefinition`, `FlowExecutor`, Spring MVC, and the execution repository.
- Register flows with explicit IDs, register using path patterns, and understand the effect of `base-path`.
- Look up definitions via the API, use parent registries, and recognize missing or unbuildable definition errors.
- Test registry configuration and diagnose cases where a URL or subflow cannot find a flow.

## 2. Where Does the Registry Sit in the Path of a Request?

The diagram below illustrates a typical Spring MVC integration:

```mermaid
flowchart TD
    A["Browser: /checkout"] --> B["DispatcherServlet"]
    B --> C["FlowHandlerMapping"]
    C -->|Look up ID checkout| D["FlowDefinitionRegistry"]
    D -->|FlowDefinition checkout| C
    C --> E["FlowHandlerAdapter"]
    E --> F["FlowExecutor"]
    F -->|Start new flow| D
    F --> G["FlowExecution"]
    G --> H["State / event / transition"]
    H --> I["Rendered view"]
    I -->|User event| B
    F <--> J["FlowExecutionRepository"]
```

1. `FlowHandlerMapping` checks whether the request path matches a flow ID in the registry. For example, a request to `/checkout` can be mapped to the flow ID `checkout`.
2. `FlowHandlerAdapter` delegates handling to `FlowExecutor`. The adapter determines when to launch a new execution or resume an existing execution based on request information.
3. When starting a new execution, `FlowExecutor` needs the flow definition; the registry is the component that provides that definition.
4. The running `FlowExecution` tracks the current state, handles events, transitions, inputs, outputs, and scopes; `FlowExecutionRepository` is responsible for saving/restoring executions according to the configured mechanism.
5. When a `subflow-state` is encountered, the system needs the subflow definition by ID. The registry allows flows to reference each other by name rather than by physical file path.

You should not infer that every request resuming a flow has to re-read XML and rebuild the definition. The registry and `FlowDefinitionHolder` can hold the built definition; depending on configuration, it can be lazily loaded or refreshed in development mode. A resuming flow also retrieves the existing execution from the repository.

| Component | Responsibility | Example |
| --- | --- | --- |
| `FlowDefinitionRegistry` | Register and look up flow definitions by ID | `checkout` → checkout definition |
| `FlowDefinition` | Describe states, events, transitions, and behavior of a flow type | Definition containing `cart`, `collectAddress`, `review` |
| `FlowExecutor` | Launch, resume, and coordinate flow execution | Receive the `submit` event |
| `FlowExecution` | A specific run with its own state and data | User A's checkout run |
| `FlowExecutionRepository` | Manage saving and restoring executions | Restore the execution when the user sends the next request |
| `FlowHandlerMapping` / `FlowHandlerAdapter` | Connect flows to Spring MVC's dispatch mechanism | URL `/checkout` leads to flow ID `checkout` |

The registry is typically configured as an application bean, serving many concurrent requests. It does not replace `flowScope`, `viewScope`, `conversationScope`, or HTTP session; those are where data for **each execution** can live.

## 3. The FlowDefinitionRegistry Lookup API

The main types live in the `org.springframework.webflow.definition` and `org.springframework.webflow.definition.registry` packages:

- `FlowDefinitionRegistry`: registry interface, extending `FlowDefinitionLocator`.
- `FlowDefinitionLocator`: provides the `getFlowDefinition(String id)` method.
- `FlowDefinition`: the retrieved definition.
- `FlowDefinitionRegistryImpl`: the common registry implementation.
- `FlowDefinitionHolder`: an object holding a flow definition, which can support lazy loading and refresh.

Methods you should understand:

| API | Purpose / Notes |
| --- | --- |
| `getFlowDefinition(String id)` | Retrieve a definition by ID; may throw `NoSuchFlowDefinitionException` or `FlowDefinitionConstructionException`. |
| `containsFlowDefinition(String id)` | Check whether the registry can resolve the ID; considers the parent registry when configured. |
| `getFlowDefinitionIds()` | List IDs registered in the registry; do not treat this as a guarantee to list every ID across the entire parent/child tree. |
| `getFlowDefinitionCount()` | Number of definitions registered in the registry. |
| `registerFlowDefinition(FlowDefinition)` | Directly register a created definition. |
| `registerFlowDefinition(FlowDefinitionHolder)` | Register via a holder, useful for lazy loading/refresh. |
| `setParent(FlowDefinitionRegistry)` / `getParent()` | Establish a child registry → parent registry relationship. |

Example: in a diagnostic component or test that has `FlowDefinitionRegistry` injected by Spring:

```java
import org.springframework.webflow.definition.FlowDefinition;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.definition.registry.NoSuchFlowDefinitionException;

public final class FlowLookup {
    private final FlowDefinitionRegistry registry;

    public FlowLookup(FlowDefinitionRegistry registry) {
        this.registry = registry;
    }

    public FlowDefinition requireFlow(String flowId) {
        if (!registry.containsFlowDefinition(flowId)) {
            throw new IllegalArgumentException("Unknown flow ID: " + flowId);
        }
        return registry.getFlowDefinition(flowId);
    }

    public String describeCheckout() {
        FlowDefinition definition = requireFlow("checkout");
        return definition.getId();
    }
}
```

In real applications, you usually let Web Flow perform the lookup automatically rather than calling the registry directly in each controller. The illustrative example above shows that **ID is the lookup key**. If you only want to catch errors using the native API, you can call `getFlowDefinition(flowId)` and catch `NoSuchFlowDefinitionException`. Calling `contains...` followed by `get...` is not an atomic operation, so do not rely on it as a guarantee that the definition cannot change between the two calls.

### Two Different Lookup Errors

**Definition does not exist:** `NoSuchFlowDefinitionException` means the requested ID cannot be resolved from the registry in use, including any applicable parent registry. Check the ID name, resource path, the registry being injected, and parent configuration.

**Resource exists but definition cannot be built:** `FlowDefinitionConstructionException` usually indicates an error while building the flow (such as invalid XML, bad state references, or a flow builder service configuration error). In this case, fixing the URL or changing the ID is not enough; read the root cause in the stack trace and inspect the flow resource.

Additionally, **failing to find an HTTP handler for a URL** is an issue in `FlowHandlerMapping` / the handler mapping chain; it may route to a different handler or produce a no-handler-found error before an explicit `getFlowDefinition` call is even made. Do not equate every 404 error with `NoSuchFlowDefinitionException`.

## 4. Registering Definitions and Determining Flow IDs

The registry needs to know **where the definition resource is located** and **which ID will be used to invoke it**. Spring Web Flow supports declaration via XML namespace or Java configuration.

### 4.1. Explicit Registration in XML

Suppose the application has the following structure:

```text
src/main/webapp/WEB-INF/flows/
├── checkout/
│   └── checkout-flow.xml
└── address/
    └── address-flow.xml
```

In Spring XML configuration (the `webflow` namespace is `http://www.springframework.org/schema/webflow-config`):

```xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
        path="/WEB-INF/flows/checkout/checkout-flow.xml"
        id="checkout" />
    <webflow:flow-location
        path="/WEB-INF/flows/address/address-flow.xml"
        id="address" />
</webflow:flow-registry>

<webflow:flow-executor
    id="flowExecutor"
    flow-registry="flowRegistry" />
```

Here the filenames have the `-flow.xml` suffix, yet the **official IDs** remain `checkout` and `address` because the `id` attribute is explicitly set. When moving a file to another location, you can keep the same ID so you do not break the existing navigation contract, as long as you update `path` properly.

The snippet above is the bean configuration portion; the actual configuration file needs a root `beans` element along with the corresponding namespaces and schemas.

### 4.2. Registration via Java Configuration

The corresponding Java configuration pattern uses `AbstractFlowConfiguration`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;

@Configuration
public class CheckoutFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .addFlowLocation(
                        "/WEB-INF/flows/checkout/checkout-flow.xml",
                        "checkout")
                .addFlowLocation(
                        "/WEB-INF/flows/address/address-flow.xml",
                        "address")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor() {
        return getFlowExecutorBuilder(flowRegistry()).build();
    }

    @Bean
    public FlowHandlerMapping flowHandlerMapping() {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setFlowRegistry(flowRegistry());
        mapping.setOrder(0);
        return mapping;
    }

    @Bean
    public FlowHandlerAdapter flowHandlerAdapter() {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor());
        return adapter;
    }
}
```

`FlowDefinitionRegistry` is wired to `FlowExecutor` and `FlowHandlerMapping`. `FlowHandlerAdapter` is wired to `FlowExecutor`; this is the integration piece that lets Spring MVC dispatch requests to the Web Flow engine. The application still needs `DispatcherServlet`, a view resolver, and Spring/Web Flow dependencies compatible with the Spring version in use.

### 4.3. ID Conventions, Base Path, and Patterns

If `id` is not specified, Web Flow derives the ID from the filename (without the extension) or from the relative path under `base-path`, depending on the registration method and resource layout. This can easily lead to confusion when reorganizing directory structures.

Example using the Java builder:

```java
@Bean
public FlowDefinitionRegistry flowRegistry() {
    return getFlowDefinitionRegistryBuilder()
            .setBasePath("/WEB-INF/flows")
            .addFlowLocationPattern("/**/*-flow.xml")
            .build();
}
```

This configuration discovers files matching the pattern within the given resource area. When `base-path` is used, flows in subdirectories typically receive IDs based on their **relative logical path** from the base path, following Web Flow's ID naming rules. For instance, a project organizing each flow inside a `checkout/` folder can resolve to the ID `checkout`. Verify the actual IDs with `getFlowDefinitionIds()` and `containsFlowDefinition(...)`, especially with multi-level directory structures and cases where files sit directly at the base path.

When URLs, subflows, or external APIs depend on a stable ID, prefer `addFlowLocation(path, id)` / `flow-location id="..."` to eliminate ambiguity from filename conventions.

**Note:** Do not register the same flow twice via both an explicit `flow-location` and a pattern that covers that same file. Duplicate ID definitions can cause conflicts or unintended behavior depending on the registration mechanism; configure paths so they are easy to audit.

## 5. Example: Checkout Looking Up a Subflow

An ordering application has two definitions registered with IDs `checkout` and `address`. When the user clicks the continue button from the cart, the `checkout` flow enters the `collectAddress` state and calls the `address` flow.

**`checkout-flow.xml`** (abbreviated, focusing on state transitions):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="cart" view="checkout/cart">
        <transition on="next" to="collectAddress" />
    </view-state>

    <subflow-state id="collectAddress" subflow="address">
        <transition on="addressSaved" to="review" />
        <transition on="cancelled" to="cart" />
    </subflow-state>

    <view-state id="review" view="checkout/review">
        <transition on="editAddress" to="collectAddress" />
        <transition on="complete" to="finished" />
    </view-state>

    <end-state id="finished" />
</flow>
```

**`address-flow.xml`**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="edit" view="address/edit">
        <transition on="save" to="addressSaved" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="addressSaved" />
    <end-state id="cancelled" />
</flow>
```

Both files only illustrate lookup, events, and transitions. A real feature needs model declarations, binding, validation, logic to save the address/order, access control, and proper error handling; the `complete` event in this example does not yet perform payment or order persistence logic.

Processing flow:

1. The initial request invokes flow ID `checkout`. The registry returns the checkout definition.
2. The user triggers the `next` event in the `cart` view; execution transitions to `collectAddress`.
3. `subflow="address"` points to a **definition ID**, not a controller bean name or arbitrary URL. The engine must resolve the `address` flow from the registered definitions.
4. When the subflow ends at `addressSaved`, the parent receives the corresponding outcome and transitions to `review`; if it ends at `cancelled`, the parent returns to `cart`.
5. Editing a view or sending an event affects the current execution. It does not create a new registry for that user.

For subflows that need data, you can declare `<input .../>` on `subflow-state` and `<output .../>` in the child flow, and use `flowScope` or `conversationScope` according to the data lifecycle. The registry only helps find the right definition to run; it does not perform data mapping between the two flows.

## 6. Parent Registry, Module Scope, and Reusability

A system may have shared flows (e.g., `login`, `address`) and specialized flows (e.g., `checkout`). `FlowDefinitionRegistry` supports linking a child registry to a parent registry. When the child registry cannot resolve an ID, it attempts to look it up in the parent registry.

```mermaid
flowchart TD
    A["checkoutRegistry (child)"] -->|ID not found| B["sharedRegistry (parent)"]
    A --> C["checkout"]
    B --> D["address"]
    B --> E["login"]
```

Java example:

```java
FlowDefinitionRegistry checkoutRegistry =
        getFlowDefinitionRegistryBuilder()
                .setParent(sharedRegistry)
                .addFlowLocation(
                        "/WEB-INF/flows/checkout/checkout-flow.xml",
                        "checkout")
                .build();
```

Here `sharedRegistry` is a parent registry already created and brought into this configuration scope. Calling `checkoutRegistry.getFlowDefinition("address")` can succeed by delegating the lookup up to the parent if the parent has `address` registered.

Keep in mind:

- The parent relationship is a **definition resolution mechanism**, not state inheritance for an execution.
- If the child registry registers an ID with the same name as the parent, lookup prioritizes the local registration before falling back to the parent. Avoid intentionally reusing duplicate IDs unless you thoroughly understand the resolution rules.
- `getFlowDefinitionIds()` reflects the registrations of that specific registry; use `containsFlowDefinition(id)` or `getFlowDefinition(id)` to check an ID expected to be resolved through the parent relationship.
- When modularizing, keep ID naming conventions clear (e.g., `order/checkout`, `account/register` if appropriate for routing) to minimize collisions.

## 7. How to Test and Diagnose Lookup Issues

### 7.1. Testing the Registry Directly in a Spring Test

The JUnit 5 example below assumes the test application can load `CheckoutFlowConfig` and the two `/WEB-INF/flows/...` resources within a web application context:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.web.SpringJUnitWebConfig;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.definition.registry.NoSuchFlowDefinitionException;

@SpringJUnitWebConfig(classes = CheckoutFlowConfig.class)
class FlowRegistryLookupTest {

    @Autowired
    private FlowDefinitionRegistry registry;

    @Test
    void registersBothFlows() {
        assertTrue(registry.containsFlowDefinition("checkout"));
        assertTrue(registry.containsFlowDefinition("address"));
        assertEquals("checkout",
                registry.getFlowDefinition("checkout").getId());
    }

    @Test
    void rejectsUnknownFlowId() {
        assertFalse(registry.containsFlowDefinition("unknown"));
        assertThrows(NoSuchFlowDefinitionException.class,
                () -> registry.getFlowDefinition("unknown"));
    }
}
```

This test verifies the **registry contract**; it does not yet verify view rendering, binding, validation, or state transitions. To test flow behavior, you need execution tests (such as Web Flow testing utilities like `AbstractXmlFlowExecutionTests`) or Spring MVC integration tests.

### 7.2. Quick Diagnostic Table

| Symptom | Likely Cause | Check Step |
| --- | --- | --- |
| URL `/checkout` does not enter the flow | `FlowHandlerMapping` is not registered, handler mapping order is wrong, or ID does not match | Verify the mapping bean, `flowRegistry`, servlet mapping, and ID `checkout` |
| `containsFlowDefinition("checkout")` is `false` | Resource is not registered or is registered under a different ID | Print `getFlowDefinitionIds()` in a test environment; inspect `id`, `path`, `base-path`, and pattern |
| Subflow reports `address` not found | Missing `address` definition in a resolvable registry | Check `subflow="address"`, `id="address"` registration, and parent relationship |
| ID exists but `getFlowDefinition` throws a construction error | Invalid XML, expression, state, bean, or FlowBuilder configuration | Inspect the root cause of `FlowDefinitionConstructionException` and the corresponding resource |
| Flow runs but does not return to the right step after subflow | Subflow `end-state` outcome does not match parent transition | Compare `addressSaved`/`cancelled` against `transition on="..."` |
| Reloading XML leaves old behavior intact | Definition is already built/held by the holder; development mode differs from production | Check development configuration and refresh mechanism; do not assume file edits take effect immediately |
| Resume fails after leaving a form open for a long time | Execution/key expired or repository no longer has the snapshot | Check `FlowExecutionRepository`, timeouts, and session configuration; do not confuse with a missing definition |

### 7.3. Minimum Checklist When Adding a Flow

1. Choose a business-meaningful ID and decide whether it appears in URLs or `subflow` references.
2. Save the flow XML in a loadable resource location and register `path + id` in the appropriate registry.
3. Verify `containsFlowDefinition(id)` and `getFlowDefinition(id)` in the application context.
4. Test a request starting the flow, sending a valid event, and confirming the next state.
5. If using a subflow, test outcomes for both the success path and the cancel/back path.
6. For real forms, verify that data binding/validation works in the right state and scope, then test resuming after a new request.

## 8. Design Principles to Keep

**The ID is a contract between components.** A flow XML file may be renamed or moved, but callers still look it up by ID. Name IDs intentionally and avoid letting directory refactors accidentally change URLs or `subflow` targets.

**Separate definition from execution.** The definition is the program describing the journey; an execution is a running session with current data and state. The registry solves **finding which program to run**; the repository solves **resuming which run**.

**Do not push fragmented navigation logic back into controllers.** Controllers/MVC handlers should act as web glue, while multi-step journeys are expressed using states, events, transitions, and subflows. Business services still perform real business logic, validation, and transactions; Web Flow does not replace the service layer.

**Preserve testability.** A lookup test catches wrong IDs/resources early; an execution test verifies state transitions; an integration test verifies request URLs and form flows end-to-end.

### Self-Check Questions

1. Two users are running `checkout` in different states. Does the registry need to store two separate `FlowDefinition` instances? Why or why not?
2. Your registry knows the ID `checkout`, yet `/checkout` still returns 404. Which components outside the registry should you check?
3. `checkout` calls `subflow="address"`, but only the parent registry has the `address` definition. What condition is required for the lookup to succeed?
4. When moving `checkout-flow.xml` to another directory while wanting to keep URLs and subflow references unchanged, what should you do?
5. Does changing `FlowExecutionRepository` alter the list of IDs returned by `FlowDefinitionRegistry`?

## References

- [Spring Web Flow Reference Guide — System Setup, Flow Registry and Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/)
- [Javadoc — FlowDefinitionRegistry](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/definition/registry/FlowDefinitionRegistry.html)
- [Javadoc — FlowDefinitionRegistryImpl](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/definition/registry/FlowDefinitionRegistryImpl.html)
- [Javadoc — FlowDefinitionHolder](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/definition/registry/FlowDefinitionHolder.html)

The examples illustrate common Spring Web Flow configuration patterns; when applying them, select Spring Web Flow, Spring Framework, and servlet library versions compatible with your project.
