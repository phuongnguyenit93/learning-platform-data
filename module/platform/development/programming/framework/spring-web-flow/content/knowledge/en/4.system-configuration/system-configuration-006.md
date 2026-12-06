# Creating FlowExecutor and Binding the Registry in Spring Web Flow

A Spring Web Flow application can contain many journeys such as account registration, room booking, and checkout. Each journey is described by a **flow definition**, typically an XML file composed of states, events, and transitions. For the application to execute those definitions, two central components are needed: **FlowDefinitionRegistry** to register and look up flow definitions, and **FlowExecutor** to launch or resume flow executions based on the registered definitions.

This lesson belongs to the **System Configuration** chapter of the `SPRING_WEB_FLOW` module. You will configure the registry and executor using the XML namespace or Java Config, bind the executor to the registry, organize flow locations and IDs, customize flow builder services, listeners, and the execution repository, and wire those beans into Spring MVC.

## 1. What Roles Do the Flow Registry and FlowExecutor Play?

`FlowDefinitionRegistry` is where the flow definitions that the application allows to be looked up are registered. Each flow is identified by a **flow ID**. The registry knows which resource holds each flow and supplies the definition when a component looks it up by ID.

`FlowExecutor` is the central service coordinating flow execution. It receives requests to launch a new flow or resume an existing execution, fetches the definition through the registry, and works with the repository to save or restore execution state.

| Component | Responsibility | Example |
|---|---|---|
| **`Flow definition`** | Describes states, events, transitions, actions, and views | `booking.xml` |
| **`FlowDefinitionRegistry`** | Registers and looks up definitions by flow ID | ID `booking` points to `booking.xml` |
| **`FlowExecutor`** | Launches or resumes flow executions | Start `booking`, process event `confirm` |
| **`FlowExecutionRepository`** | Stores and restores execution state per configuration | Preserves executions/snapshots across requests |
| **`FlowHandlerMapping`** | Maps MVC URLs to flow IDs | URL `/booking` resolves to flow `booking` |
| **`FlowHandlerAdapter`** | Forwards MVC requests into `FlowExecutor` | Invokes executor to launch/resume |

You can remember this in one sentence: **the registry tells you which flows can be found; the executor uses those flows to run the journey**. The registry does not process events itself, and the executor does not scan your project directories if flows have not been registered.

### 1.1. Processing Sequence When a Browser Launches a Flow

~~~mermaid
flowchart TD
    A["GET /booking"] --> B["Servlet container / Filter chain"]
    B --> C["DispatcherServlet"]
    C --> D["FlowHandlerMapping"]
    D -->|"Flow ID = booking"| E["FlowHandlerAdapter"]
    E --> F["FlowExecutor"]
    F --> G["FlowDefinitionRegistry"]
    G --> H["booking flow definition"]
    H --> I["Create flow execution"]
    I --> J["Initial state and view"]
    J --> K["HTTP response"]
~~~

This diagram shows the primary wiring inside a Spring MVC application. The registry and executor are the Web Flow configuration layer; the mapping and adapter are the integration layer enabling HTTP requests to enter a flow. Testing `FlowExecutor` directly can verify execution without simulating full URL routing.

## 2. Registering Flows via the XML Namespace

Spring Web Flow provides the `webflow-config` namespace. Minimal configuration consists of `flow-registry` and `flow-executor`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xsi:schemaLocation="
           http://www.springframework.org/schema/beans
           http://www.springframework.org/schema/beans/spring-beans.xsd
           http://www.springframework.org/schema/webflow-config
           http://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd">

    <webflow:flow-registry id="flowRegistry">
        <webflow:flow-location
            id="booking"
            path="/WEB-INF/flows/booking/booking.xml" />
    </webflow:flow-registry>

    <webflow:flow-executor
        id="flowExecutor"
        flow-registry="flowRegistry" />

</beans>
~~~

In this example:

- `flow-registry` creates a bean with ID `flowRegistry`.
- `flow-location` registers the flow definition file at the given path.
- `id="booking"` sets an explicit flow ID of `booking`.
- `flow-executor` creates the `flowExecutor` bean and references the registry via `flow-registry`.

If `id` is omitted on `flow-location`, SWF can infer a flow ID by convention from the path or filename. Assigning an explicit ID avoids confusion between filenames, directories, and URLs.

### 2.1. Resource Paths Differ from Browser URLs

The path in `flow-location` is **the resource location Spring reads when building the registry**, not necessarily a browser URL. For example, `/WEB-INF/flows/booking/booking.xml` is a file inside the web application; browsers do not access files under `WEB-INF` directly.

| Value | Example | Where It Is Used |
|---|---|---|
| Resource path | `/WEB-INF/flows/booking/booking.xml` | `flow-location` |
| Flow ID | `booking` | Registry and flow launch calls |
| External URL | `/booking` | HTTP routing through Spring MVC |
| Flow execution key | `e1s1` (illustrative) | Identifying the execution/snapshot on continuation |

External URLs are governed by `FlowHandlerMapping`, servlet mappings, context paths, and flow handlers. Never treat the XML resource path as a public URL.

### 2.2. Registering Multiple Flows

One registry can manage multiple flow definitions:

~~~xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
        id="booking"
        path="/WEB-INF/flows/booking/booking.xml" />
    <webflow:flow-location
        id="registration"
        path="/WEB-INF/flows/registration/registration.xml" />
    <webflow:flow-location
        id="checkout"
        path="/WEB-INF/flows/checkout/checkout.xml" />
</webflow:flow-registry>

<webflow:flow-executor
    id="flowExecutor"
    flow-registry="flowRegistry" />
~~~

Flows with distinct IDs are looked up independently. Place each flow in its own directory to hold its definition and related resources such as JSPs, message bundles, or subflows. If two flows share an ID, the registry cannot distinguish them as intended; choose unique IDs or configure `base-path` so IDs are derived from the directory layout.

## 3. Using base-path and Location Patterns

When a project has many flows, declaring each `flow-location` explicitly can grow lengthy. `base-path` sets a root directory; paths inside each location become relative to that directory.

~~~xml
<webflow:flow-registry
    id="flowRegistry"
    base-path="/WEB-INF/flows">
    <webflow:flow-location path="/booking/booking.xml" />
    <webflow:flow-location path="/registration/registration.xml" />
    <webflow:flow-location path="/checkout/checkout.xml" />
</webflow:flow-registry>
~~~

With `base-path="/WEB-INF/flows"`, locations resolve relative to that root folder. Under the registry's `base-path` ID convention, the relative folder path can become the flow ID. With the structure above, the IDs are typically `booking`, `registration`, and `checkout`. If you need an ID that differs from the convention, specify `id` explicitly.

### 3.1. Automatic Pattern-Based Registration

You can register every flow file matching a location pattern:

~~~xml
<webflow:flow-registry
    id="flowRegistry"
    base-path="/WEB-INF/flows">
    <webflow:flow-location-pattern
        value="/**/*-flow.xml" />
</webflow:flow-registry>
~~~

With the layout:

~~~text
/WEB-INF/flows/
  booking/
    booking-flow.xml
  registration/
    registration-flow.xml
  checkout/
    checkout-flow.xml
~~~

The pattern finds files ending with `-flow.xml` across the directory tree. The base path enables IDs to be generated from the relative directory path, such as `booking`, `registration`, and `checkout`.

Location patterns work well when naming conventions are uniform. If non-flow XML files exist or certain flows require special IDs, use explicit location entries. After adding a new file, verify the registry actually picks up the flow rather than assuming disk presence is enough.

### 3.2. Assigning a Custom Flow ID

If the filename or directory structure does not match the ID you want to expose, specify `id`:

~~~xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
        path="/WEB-INF/flows/hotel/reserve-room.xml"
        id="bookHotel" />
</webflow:flow-registry>
~~~

In this configuration, the flow ID is `bookHotel`, even though the file is named `reserve-room.xml` inside the `hotel` directory. Other components must use the exact ID `bookHotel` for lookups and routing.

## 4. Creating FlowExecutor and Binding It to the Registry

Once the registry holds the definitions, create `FlowExecutor` and pass the registry into its configuration:

~~~xml
<webflow:flow-executor
    id="flowExecutor"
    flow-registry="flowRegistry" />
~~~

This link is the core point of the lesson. The executor needs the registry to look up flow definitions by ID when a launch request arrives. When resuming an execution, the executor also coordinates with the flow execution repository to restore saved state.

In a real application, place both beans in an application context visible to the Web Flow integration components. In a Spring MVC app with parent/child contexts, the context containing `FlowHandlerAdapter` must be able to access `flowExecutor`, and the executor must reference the intended registry. Beans inside a child context are not automatically visible to the parent context.

### 4.1. Creating FlowExecutor with Java Config

If the application uses Java Config, extend `AbstractFlowConfiguration` and declare both beans:

~~~java
package com.example.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;

@Configuration
public class WebFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
            .addFlowLocation(
                "/WEB-INF/flows/booking/booking.xml",
                "booking")
            .addFlowLocation(
                "/WEB-INF/flows/registration/registration.xml",
                "registration")
            .build();
    }

    @Bean
    public FlowExecutor flowExecutor() {
        return getFlowExecutorBuilder(flowRegistry()).build();
    }
}
~~~

`getFlowDefinitionRegistryBuilder()` creates a registry builder; `addFlowLocation(path, id)` registers a file and assigns an ID; `getFlowExecutorBuilder(flowRegistry())` creates an executor builder bound to that registry. Spring manages the beans via `@Bean`.

This is an alternative to the XML configuration in earlier sections. Do not declare two duplicate registries or executors in the same context without a clear reason; when mixing XML and Java Config, ensure every bean ID is unique and the executor points to the right registry.

## 5. Customizing FlowBuilderServices

`FlowBuilderServices` provides services used by SWF when **building flow definitions**. If `flow-builder-services` is not specified, the registry uses default implementations. When customization is needed, you can configure a conversion service, expression parser, or view factory creator.

~~~xml
<webflow:flow-builder-services
    id="flowBuilderServices"
    conversion-service="conversionService"
    expression-parser="expressionParser"
    view-factory-creator="viewFactoryCreator" />

<webflow:flow-registry
    id="flowRegistry"
    flow-builder-services="flowBuilderServices">
    <webflow:flow-location
        id="booking"
        path="/WEB-INF/flows/booking/booking.xml" />
</webflow:flow-registry>
~~~

The `conversionService`, `expressionParser`, and `viewFactoryCreator` beans must be declared separately. Configure only the services you actually need to customize; not every project needs a custom expression parser or view factory.

| Service | Role During Flow Building | When Customization Is Needed |
|---|---|---|
| `ConversionService` | Converts data types when handling request parameters, actions, and binding | Custom domain types or specialized formatting rules |
| `ExpressionParser` | Parses and evaluates expressions inside flows | Need an EL parser or config other than the default |
| `ViewFactoryCreator` | Creates view factories for view-states | Need to integrate custom view technologies or resolvers |
| Development mode | Enables hot reloading of flow definitions and dependent resources in development | Enable only in development, never casually in production |

In Spring MVC applications, the default view factory typically creates Spring MVC–integrated view factories. If using custom resolvers or view technologies, configure the matching view factory and test actual view rendering.

### 5.1. Java Config for FlowBuilderServices

~~~java
@Bean
public FlowBuilderServices flowBuilderServices() {
    return getFlowBuilderServicesBuilder()
        .setConversionService(conversionService())
        .setExpressionParser(expressionParser())
        .setViewFactoryCreator(viewFactoryCreator())
        .build();
}

@Bean
public FlowDefinitionRegistry flowRegistry() {
    return getFlowDefinitionRegistryBuilder(flowBuilderServices())
        .addFlowLocation(
            "/WEB-INF/flows/booking/booking.xml",
            "booking")
        .build();
}
~~~

This snippet illustrates passing builder services into the registry builder. The `conversionService()`, `expressionParser()`, and `viewFactoryCreator()` methods must return compatible implementations declared in your application configuration. This extends the Java Config from Section 4 rather than forming a standalone configuration class without those supporting beans.

## 6. Attaching Listeners and Configuring the Repository on FlowExecutor

Beyond the registry, the executor can also be configured with execution lifecycle listeners and execution/snapshot storage limits.

### 6.1. Flow Execution Listeners

Listeners observe events during a flow execution's lifecycle, which is useful for auditing, security integration, or cross-cutting infrastructure logic that needs to run at specific points.

~~~xml
<webflow:flow-executor
    id="flowExecutor"
    flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="auditFlowListener" />
        <webflow:listener
            ref="securityFlowListener"
            criteria="booking,checkout" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>
~~~

Listener beans must implement the listener interface required by your SWF version. The `criteria` attribute restricts a listener to a subset of flow IDs; if criteria are omitted, the listener applies per the executor's default configuration.

Listeners do not replace business services and should not be used to hide critical data writes away from `action-state`s. Keep business logic in services and actions; reserve listeners for cross-cutting concerns across the execution lifecycle.

### 6.2. Limiting Executions and Snapshots

The executor's repository manages execution state and snapshot history. You can configure limits in XML:

~~~xml
<webflow:flow-executor
    id="flowExecutor"
    flow-registry="flowRegistry">
    <webflow:flow-execution-repository
        max-executions="5"
        max-execution-snapshots="20" />
</webflow:flow-executor>
~~~

- `max-executions` caps how many flow executions are retained per user HTTP session; when exceeded, the oldest execution may be evicted.
- `max-execution-snapshots` caps how many historical snapshots are stored per flow execution.
- Snapshots support browser Back-button navigation. If snapshots are disabled, an execution key pointing to an unstored snapshot may no longer work.

The values `5` and `20` are merely illustrative. Choose limits based on how many wizards a user might open concurrently, journey length, flow-scope data size, and browser history expectations. Too many snapshots increase storage overhead; too low a limit may prevent users from resuming older executions.

### 6.3. Equivalent Configuration in Java

~~~java
@Bean
public FlowExecutor flowExecutor() {
    return getFlowExecutorBuilder(flowRegistry())
        .addFlowExecutionListener(auditFlowListener())
        .setMaxFlowExecutions(5)
        .setMaxFlowExecutionSnapshots(20)
        .build();
}
~~~

These methods belong to the Spring Web Flow 2.5.x builder API. If you need to scope a listener by flow ID, the builder also provides an overload accepting criteria. Pick either XML or Java Config as the single source of truth for executor settings to avoid conflicting values across two sources.

## 7. Connecting the Registry and Executor to Spring MVC

The registry and executor do not turn into HTTP endpoints on their own. In Spring MVC, the two key integration components are:

- `FlowHandlerMapping`: identifies which URLs correspond to flow IDs in the registry.
- `FlowHandlerAdapter`: accepts flow handlers and forwards requests to `FlowExecutor`.

Condensed MVC configuration snippet:

~~~xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <property name="order" value="-1" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
~~~

`FlowHandlerMapping` uses the registry to resolve flows by URL; `FlowHandlerAdapter` uses the executor to launch or resume flow executions. `HandlerMapping` order must be designed alongside your other MVC controllers to prevent URL collisions.

Imagine a `GET /booking` request mapped to flow ID `booking`. When the form fires the next event, the request resumes the execution through the SWF-generated URL. Mapping and adapter handle the HTTP layer; the executor handles the flow runtime.

### 7.1. Which ApplicationContext Holds the Beans?

Traditional Spring MVC applications typically have a root application context and a child context tied to `DispatcherServlet`. Beans in the root context are visible to the child context; the reverse is not automatically true.

You can place the registry and executor in a shared root context, or in the MVC context if all required components can access them there. What matters is that the context holding `FlowHandlerMapping` and `FlowHandlerAdapter` can see the exact `flowRegistry` and `flowExecutor` beans.

If an application has multiple `DispatcherServlet`s or multiple registries, use explicit bean IDs/qualifiers and clear mapping setups. Avoid letting an adapter accidentally pick up an executor wired to a different application's registry.

## 8. Verifying Configuration After Creating the Registry and Executor

After configuring, do not check only that the application starts without crashing. Verify that the registry contains the expected flow IDs and the executor can use that registry.

Verification steps:

1. Confirm the resource path points to the real flow XML file.
2. Confirm the flow ID was generated as expected from `id`, filename, or `base-path`.
3. Verify the registry contains the required ID.
4. Launch the flow via `FlowExecutor` or an MVC request.
5. Submit an event to resume the flow and verify the execution is restored.
6. Check the view factory if the flow enters a `view-state` but fails to render.
7. Test listeners and repository limits if customized.

An integration test can verify that the registry is injected properly:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;

@SpringJUnitConfig(WebFlowConfig.class)
class WebFlowConfigurationTests {

    @Autowired
    private FlowDefinitionRegistry flowRegistry;

    @Test
    void bookingFlowIsRegistered() {
        assertTrue(flowRegistry.containsFlowDefinition("booking"));
    }
}
~~~

This example assumes `WebFlowConfig` defines a single `FlowDefinitionRegistry` bean or the target bean is unambiguously selected. If the context has multiple registries, add `@Qualifier("flowRegistry")`. The test verifies that the registry has the flow ID; it does not by itself prove views, HTTP routing, security, or full execution work end to end.

### 8.1. Distinguishing Registry Errors from Executor Errors

| Symptom | Layer to Check First | Common Cause |
|---|---|---|
| Flow ID not found | Registry | Missing `flow-location` or wrong ID |
| Cannot read flow XML | Flow builder/registry | Wrong resource path, invalid XML schema, or invalid flow definition |
| Registry finds the flow, yet it fails to launch | Executor or flow definition | Initialization error in definition, missing action/view dependency |
| Request URL does not enter the flow | MVC mapping | `FlowHandlerMapping` does not match path or handler order is wrong |
| Flow enters state, yet view fails to render | View factory/resolver | Wrong view name, resolver, or template path |
| Continuation request cannot find execution | Execution repository | Expired session/execution, stale key, or evicted snapshot |

When troubleshooting, separating errors by layer prevents you from tweaking the registry when the real bug is in URL mapping or view resolution.

## 9. Common Configuration Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Creating a flow file without adding it to the registry | Executor cannot look up the flow by ID | Add `flow-location` or a location pattern |
| Confusing resource paths with browser URLs | Browser URL returns 404 | Configure `FlowHandlerMapping` separately |
| Derived ID differs from expectations | URLs or executor calls use the wrong ID | Declare an explicit `id` or check `base-path` rules |
| Executor wired to the wrong registry | Flow not found or wrong definition loaded | Reference `flow-registry` explicitly |
| Two flows share the same ID | Registry ambiguity or startup failure | Assign unique IDs and organize directories |
| Overly broad location pattern | Non-flow XML files registered as flows | Use consistent suffixes/path patterns |
| Custom builder services not attached to registry | Flow uses default converter/view factory | Set `flow-builder-services` on the registry |
| Listener bean not declared | Application context fails to initialize | Register the listener bean and check interface compatibility |
| Snapshot limit set too low | Browser Back hits an unavailable snapshot | Increase `max-execution-snapshots` |
| Too many executions per session | Older executions get evicted early | Tune limits and guide users to save progress |
| Beans placed in the wrong application context | Mapping/adapter cannot see registry or executor | Check root/child context relationships |

## 10. Practice Exercise

Create a configuration for three flows: `registration`, `booking`, and `checkout`, with their files located in separate folders under `/WEB-INF/flows`.

Requirements:

1. Create `FlowDefinitionRegistry` and register the three files via the XML namespace.
2. Assign an explicit flow ID for at least one file whose filename differs from its ID.
3. Experiment with `base-path` and `flow-location-pattern`, then inspect the derived IDs.
4. Create `FlowExecutor` referencing the right registry.
5. Add an execution listener that monitors only the `checkout` flow.
6. Configure execution and snapshot limits suited to a multi-step wizard.
7. Write the equivalent Java Config using `AbstractFlowConfiguration`.
8. Connect `FlowHandlerMapping` and `FlowHandlerAdapter` so external URLs launch the flows.
9. Write an integration test verifying the registry contains all three IDs and launches the `booking` flow.
10. Deliberately break an ID or resource path, observe the error, and identify which layer owns the failure.

**Completion criteria:** you can explain where flow definitions are registered, how flow IDs are determined, how `FlowExecutor` retrieves definitions from the registry, how the repository persists executions, and how Spring MVC routes requests to the executor. Once those connections are clear, adding new flows or reorganizing resources will rarely trigger cascading configuration errors.

## References

- Spring Web Flow 2.5.1 Reference Guide — [System Setup](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/system-setup.html): FlowRegistry, FlowExecutor, locations, base path, builder services, listeners, and execution repository.
- Spring Web Flow 2.5.1 Reference Guide — [Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/spring-mvc.html): FlowHandlerMapping, FlowHandlerAdapter, and request dispatching.
- Spring Web Flow API — [FlowDefinitionRegistry](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/definition/registry/FlowDefinitionRegistry.html): looking up registered flow definitions.

*Compatibility note:* Java and XML snippets reference the Spring Web Flow 2.5.x API. When targeting another version, verify XML namespaces, packages, Servlet API (`javax.servlet` vs. `jakarta.servlet`), and compatible Spring Framework releases. Do not mix configuration snippets across library generations without checking dependencies.
