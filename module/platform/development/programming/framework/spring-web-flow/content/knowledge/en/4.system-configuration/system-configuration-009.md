# XML Configuration Equivalent to Java Configuration

In Spring Web Flow, a multi-step web journey is modeled using flows, states, events, transitions, and subflows. For example, a booking process might walk through service selection, entering details, confirmation, and completion. Spring needs a set of beans to locate flow definitions, execute flows, and connect Spring MVC HTTP requests to those flows.

This infrastructure bean group can be declared with either XML or Java configuration. Both declarations produce the same runtime structure if they register the same components and configuration values. This lesson places both approaches side by side so you can read an XML-based project, write new configuration in Java, or migrate incrementally without altering flow behavior.

## 1. Distinguishing Infrastructure Configuration from Flow Definitions

Before comparing them, separate two layers that commonly appear together in a Spring Web Flow application:

- **Spring infrastructure configuration** declares the registry, executor, and Spring MVC integration components. This is the part you can write as XML bean configuration or Java configuration.
- **Flow definitions** describe the states, events, transitions, actions, subflows, and views of a journey. Spring Web Flow typically stores these definitions in XML files such as **booking-flow.xml**.

Java configuration does not automatically turn the contents of **booking-flow.xml** into Java code. In this lesson's examples, Java configuration only replaces the infrastructure bean declarations; the registry still reads the flow definition files.

| Component | Role |
|---|---|
| **FlowDefinitionRegistry** | Locates and registers flow definitions so the application can look them up by flow id. |
| **FlowExecutor** | Launches, resumes, and manages flow execution. |
| **FlowHandlerMapping** | Recognizes URLs belonging to a flow and selects the appropriate flow handler. |
| **FlowHandlerAdapter** | Dispatches mapped requests to **FlowExecutor** for handling. |
| Flow definition | Describes the states, events, and transitions of each journey. |

You can picture the request path as follows:

~~~text
HTTP request
    |
    v
FlowHandlerMapping
    |
    v
FlowHandlerAdapter
    |
    v
FlowExecutor ------> FlowDefinitionRegistry
    |                         |
    |                         v
    |                  booking-flow.xml
    v
State / Event / Transition
    |
    v
Spring MVC view
~~~

The registry and executor form the foundation for running flows. The mapping and adapter connect that foundation to Spring MVC. When replacing XML bean configuration with Java configuration, this relationship must stay intact.

## 2. Preparing the Flow Definition Directory

Suppose the application stores flows in the following directory:

~~~text
src/main/webapp/
└── WEB-INF/
    └── flows/
        ├── booking/
        │   └── booking-flow.xml
        └── registration/
            └── registration-flow.xml
~~~

The registry needs to know the root folder and file-matching rule. In this example, the base path is **/WEB-INF/flows** and the pattern **/**/*-flow.xml** matches files ending in **-flow.xml** across subdirectories.

Flow IDs are often derived from the file location or filename according to the registry's rules. Therefore, whenever you change the base path or pattern, re-verify flow launch URLs and how your application references flow IDs. A registry that fails to find files can cause flow URLs to error even when other controllers and views still work.

## 3. Declaring with XML

Spring Web Flow provides the **webflow-config** namespace to declare infrastructure beans. A minimal setup can live in the Spring MVC application context:

~~~xml
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xsi:schemaLocation="
           http://www.springframework.org/schema/beans
           https://www.springframework.org/schema/beans/spring-beans.xsd
           http://www.springframework.org/schema/webflow-config
           https://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd">

    <webflow:flow-registry id="flowRegistry"
                           base-path="/WEB-INF/flows">
        <webflow:flow-location-pattern value="/**/*-flow.xml"/>
    </webflow:flow-registry>

    <webflow:flow-executor id="flowExecutor"
                           flow-registry="flowRegistry"/>

    <webflow:flow-handler-mapping order="-1"
                                  flow-registry="flowRegistry"/>

    <webflow:flow-handler-adapter flow-executor="flowExecutor"/>

</beans>
~~~

Meaning of each declaration:

1. **flow-registry** scans flow files according to the base path and location pattern.
2. **flow-executor** uses the registry to locate flows and manage executions.
3. **flow-handler-mapping** maps URLs to flows. The **order** value determines when this mapping is evaluated relative to other Spring MVC handler mappings.
4. **flow-handler-adapter** receives mapped requests and invokes the executor.

Setting **order="-1"** ensures the flow mapping is checked early in this example configuration. The right value depends on the ordering of other **HandlerMapping** beans in your application. If both a controller and a flow can match the same URL, check mapping precedence so requests do not hit the wrong handler.

Applications needing to customize how flows are built can declare additional flow builder services, for example to configure a view factory, expression parser, conversion service, or binding. Add those components only when customization is truly needed; the basic configuration above demonstrates the core beans for integrating flows with Spring MVC.

## 4. Equivalent Declaration with Java Configuration

On Spring Web Flow versions supporting **AbstractFlowConfiguration**, you can extend this class to build the registry and executor using Web Flow's builders. The mapping and adapter are declared as regular Spring beans.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;

@Configuration
public class WebFlowConfiguration extends AbstractFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .setBasePath("/WEB-INF/flows")
                .addFlowLocationPattern("/**/*-flow.xml")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor(FlowDefinitionRegistry flowRegistry) {
        return getFlowExecutorBuilder(flowRegistry).build();
    }

    @Bean
    public FlowHandlerMapping flowHandlerMapping(
            FlowDefinitionRegistry flowRegistry) {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setOrder(-1);
        mapping.setFlowRegistry(flowRegistry);
        return mapping;
    }

    @Bean
    public FlowHandlerAdapter flowHandlerAdapter(FlowExecutor flowExecutor) {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor);
        return adapter;
    }
}
~~~

The **@Bean** methods correspond directly to the XML configuration:

- **flowRegistry()** creates the registry with the same base path and location pattern.
- **flowExecutor(...)** creates the executor using the registry injected by Spring.
- **flowHandlerMapping(...)** registers the mapping with the same order and registry.
- **flowHandlerAdapter(...)** wires the adapter to the executor.

Parameters on **@Bean** methods are injected by type by Spring. This style makes bean dependencies explicit and avoids instantiating beans manually by calling configuration methods from elsewhere. The application still requires appropriate Spring MVC configuration; the class above covers only the Spring Web Flow integration layer.

If a project uses an older Spring Web Flow release without **AbstractFlowConfiguration** or its builders, check the API of your exact version. Never copy Java configuration from a newer release into an older project without verifying that the classes and methods exist.

## 5. Comparing XML and Java Configuration

| Task | XML Configuration | Java Configuration |
|---|---|---|
| Create registry | **<webflow:flow-registry>** | **getFlowDefinitionRegistryBuilder()** |
| Set flow directory | **base-path** attribute | **setBasePath(...)** |
| Locate flow files | **<webflow:flow-location-pattern>** | **addFlowLocationPattern(...)** |
| Create executor | **<webflow:flow-executor>** | **getFlowExecutorBuilder(...).build()** |
| Map URLs | **<webflow:flow-handler-mapping>** | **FlowHandlerMapping** bean |
| Handle flow requests | **<webflow:flow-handler-adapter>** | **FlowHandlerAdapter** bean |
| Reference dependencies | **ref** or namespace attributes | **@Bean** method parameters or dependency injection |

What must stay consistent is the **dependency graph**. The executor must use the exact same registry used by the mapping, and the adapter must use the executor managed by the application. If Java configuration builds a separate registry for the executor while the mapping points to a different registry, URLs may be recognized against one set of flows while the executor looks up another.

The main differences lie in expression style:

- XML expresses bean relationships via elements and attributes. It is declarative and centralized when the project already manages its Spring context with XML.
- Java configuration expresses beans as methods and dependencies as typed parameters. IDEs provide stronger navigation, refactoring, and type checking, and it pairs cleanly with Spring profiles or conditional configuration.
- Both are managed by Spring in the application context. Flow lifecycles, states, events, transitions, subflows, binding, and validation do not change just because the bean declaration style changes.

## 6. Choosing a Configuration Style for Your Project

Keep XML bean configuration when the application already has a stable XML structure, operations teams are used to declarative config, or migrating brings no clear benefit. The Spring Web Flow namespace keeps configuration concise and directly conveys each bean's purpose.

Java configuration fits well when most of the application context already uses **@Configuration**, when organizing configuration by class, or when you want type-safe dependency injection and environment-conditional wiring. Java configuration is also convenient when the registry or executor must be built dynamically from other beans.

An application can combine XML and Java configuration—for example, keeping flow definitions in XML while declaring the registry, executor, and MVC integration in Java. This hybrid approach is common and never requires rewriting states or transitions in Java.

When mixing both styles, ensure each infrastructure bean is registered through only one intentional path. Two definitions with the same name can cause silent overrides or startup conflicts depending on context initialization. Also verify that **FlowHandlerMapping** and **FlowHandlerAdapter** live in a context visible to **DispatcherServlet**; root-context beans only work if the MVC context can access them.

## 7. Common Configuration Errors

### Registry Cannot Find Flows

Check the base path, location pattern, file location inside the packaged artifact, and filenames. Configured paths must match how the application deploys resources at runtime, not merely paths inside your IDE.

### Flow URL Is Intercepted by Another Controller First

Check the **order** of **FlowHandlerMapping** relative to other **HandlerMapping** beans. If a controller claims the URL first, requests never reach **FlowHandlerAdapter**, even when the registry and executor are configured properly.

### Mapping and Executor Use Different Registries

Ensure both reference the same **FlowDefinitionRegistry** bean. In Java configuration, inject the registry as a method parameter; in XML, use the same bean ID in the reference attributes.

### Beans Are Not in the Right Application Context

Inspect the root context and servlet context hierarchy. Mapping and adapter must be registered where Spring MVC uses them. If configuration sits in an isolated context invisible to **DispatcherServlet**, flow URLs will not be handled as expected.

### Confusing Flow Definitions with Bean Configuration

Switching infrastructure config to Java does not eliminate flow definition files. The registry still needs to load definitions containing states, transitions, and events. If a pattern points to an empty directory or misses filenames, successful bean creation alone does not prove flows can run.

### Incompatible Library Versions

Configuration classes, namespaces, and builders must match the Spring Web Flow and Spring Framework versions in your application. Mixing incompatible versions can cause context startup failures or runtime request errors. Manage dependencies using a mutually compatible version set.

## 8. Verifying Configuration After Deployment

After writing XML or Java configuration, verify in this order:

1. **Start the application context.** Confirm Spring creates the registry, executor, mapping, and adapter without bean or schema errors.
2. **Verify the registry loads flows.** Check startup logs or query the registry in a test to confirm expected flows are registered.
3. **Open the flow launch URL.** Confirm the request is matched by **FlowHandlerMapping** and the flow renders the right initial view.
4. **Submit events to transition states.** Verify transitions, form binding, and validation follow the flow definition.
5. **Verify subflows and flow completion.** Ensure subflows return results to the parent flow and the main flow terminates cleanly.
6. **Verify session continuation.** Submit multiple requests within the same session and test refresh or Back behavior per application policy.

A useful integration test walks through at least one multi-step journey rather than only asserting that the application context boots. A context can create all beans while the registry still misses files, mappings have the wrong order, or views fail to resolve.

## 9. Migrating from XML to Java Configuration

When migrating, convert piece by piece so comparisons remain easy:

1. Record the current bean IDs, base path, location pattern, referenced registry, and handler mapping order.
2. Create the **FlowDefinitionRegistry** bean via the builder with the exact same base path and pattern.
3. Create **FlowExecutor** backed by that registry, preserving any executor options and listeners the project uses.
4. Create **FlowHandlerMapping** and **FlowHandlerAdapter**, keeping the same mapping order and dependencies.
5. If the legacy XML defines custom flow builder services or listeners, port each setting using the corresponding API of your Spring Web Flow version.
6. Re-run tests for startup, flow launch, event submission, validation, subflows, and flow completion.
7. Once Java configuration is verified working, remove the replaced XML infrastructure declarations to avoid duplicate bean registrations.

Do not change flow URLs, file locations, flow IDs, and bean configuration style all at once if your goal is solely to switch configuration style. Keeping those values constant makes it far easier to isolate migration issues.

## 10. Key Takeaways

XML and Java configuration are two ways to declare the same Spring Web Flow infrastructure. When comparing them, trace four responsibilities: the registry finds flow definitions, the executor manages execution, the handler mapping recognizes URLs, and the handler adapter dispatches requests to the executor. States, events, transitions, and subflows are still loaded by the registry from the configured locations.

Choose a configuration style based on how your project organizes its application context, then keep dependencies and handler ordering consistent. Testing a multi-step journey from launch through completion is the surest way to verify the configuration actually works.
