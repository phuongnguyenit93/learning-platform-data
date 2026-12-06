# Verifying Configuration with a Minimal Launch Request

In the **System Configuration** chapter, this lesson uses a minimal HTTP request to confirm Spring Web Flow is properly wired to Spring MVC. The goal is to verify the end-to-end path from launch URL, flow definition registry, and flow executor through to the first view. This is the foundational check for the **SPRING_WEB_FLOW** module: modeling multi-step web journeys with states, events, transitions, and subflows before expanding into form binding, validation, scopes, sessions, and error handling.

An application can start up cleanly yet still fail to run flows because the registry cannot find a definition, the handler mapping misses the URL, or the view resolver cannot locate the view. Always verify with a real request rather than relying solely on successful application startup.

## Learning Outcomes

After this lesson, you will be able to:

- Register a flow XML file in **FlowDefinitionRegistry**.
- Connect **FlowExecutor**, **FlowHandlerMapping**, and **FlowHandlerAdapter** to Spring MVC.
- Create a flow with an initial view-state to test the launch path.
- Send **GET /checkout** and recognize the response indicating the flow has launched.
- Distinguish routing errors, flow-loading errors, and view-resolution errors.

## What Does a Launch Request Verify?

Under default configuration, the URL carries the flow ID. For example, **GET /checkout** asks Spring Web Flow to launch the flow with ID **checkout**.

1. **DispatcherServlet** receives the request.
2. **FlowHandlerMapping** recognizes the URL and selects the matching flow handler.
3. **FlowHandlerAdapter** passes the request to **FlowExecutor**.
4. **FlowExecutor** asks **FlowDefinitionRegistry** for the **checkout** flow definition, then creates a new flow execution.
5. The flow enters its first state. In this example, that is a **view-state**.
6. Spring Web Flow generates an execution URL containing an execution key so subsequent requests can resume the exact same flow execution. The initial view is resolved and rendered per your MVC configuration.

Overview flow:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant D as DispatcherServlet
    participant M as FlowHandlerMapping
    participant A as FlowHandlerAdapter
    participant R as FlowDefinitionRegistry
    participant E as FlowExecutor
    participant V as ViewResolver

    B->>D: GET /checkout
    D->>M: Find handler
    M-->>D: Flow handler for checkout
    D->>A: Dispatch request
    A->>R: Look up checkout definition
    R-->>A: Flow definition
    A->>E: Launch flow
    E-->>A: Execution pauses at view-state
    A-->>B: Redirect with execution key
    B->>D: GET execution URL
    D->>A: Resume execution
    A->>V: Resolve flow/start
    V-->>B: View content
~~~

The execution key is tied to a specific flow execution. When testing manually with a browser or **curl**, preserve the session cookie between the launch request and the follow-up request. If the session is lost, the application may no longer find the corresponding execution.

## 1. Preparing Dependencies and Flow Location

The application needs Spring MVC and Spring Web Flow on the classpath. Example Maven dependency for Spring Web Flow:

~~~xml
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-webflow</artifactId>
    <version>${spring-webflow.version}</version>
</dependency>
~~~

Declare a property or dependency management entry to specify the exact version. The Spring Web Flow version must be compatible with the Spring Framework/Spring MVC version in use; do not pick an arbitrary version just to make the dependency resolve.

In this example, place the flow at:

~~~text
src/main/webapp/
└── WEB-INF/
    ├── flows/
    │   └── checkout-flow.xml
    └── views/
        └── flow/
            └── start.jsp
~~~

The filename **checkout-flow.xml** registers flow ID **checkout** under the registry configuration below. If your project stores flows in another directory, **basePath** and the location pattern must match the actual location.

## 2. Connecting Spring Web Flow to Spring MVC

You can use Java configuration via **AbstractFlowConfiguration**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.execution.FlowExecutor;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;

@Configuration
public class WebFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .setBasePath("/WEB-INF/flows")
                .addFlowLocationPattern("/**/*-flow.xml")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor() {
        return getFlowExecutorBuilder(flowRegistry()).build();
    }

    @Bean
    public FlowHandlerMapping flowHandlerMapping() {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setOrder(-1);
        mapping.setFlowRegistry(flowRegistry());
        return mapping;
    }

    @Bean
    public FlowHandlerAdapter flowHandlerAdapter() {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor());
        return adapter;
    }
}
~~~

Four beans handle four connected responsibilities:

| Component | Responsibility |
|---|---|
| **FlowDefinitionRegistry** | Locates and supplies flow definitions by ID. |
| **FlowExecutor** | Creates, resumes, and manages flow executions. |
| **FlowHandlerMapping** | Maps URLs to flow handlers. |
| **FlowHandlerAdapter** | Translates Spring MVC requests into flow launch or resume operations. |

**mapping.setOrder(-1)** gives the flow handler mapping high priority so flow URLs are evaluated ahead of lower-priority handler mappings. If another controller also handles **/checkout**, review mapping order and URL scopes to prevent conflicts.

**WebFlowConfig** must be loaded into the web application context serving **DispatcherServlet**. At the same time, the application needs appropriate Spring MVC configuration and a view resolver. For example, with JSP:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.EnableWebMvc;
import org.springframework.web.servlet.view.InternalResourceViewResolver;

@Configuration
@EnableWebMvc
public class WebMvcConfig {

    @Bean
    public InternalResourceViewResolver viewResolver() {
        InternalResourceViewResolver resolver =
                new InternalResourceViewResolver();
        resolver.setPrefix("/WEB-INF/views/");
        resolver.setSuffix(".jsp");
        return resolver;
    }
}
~~~

With the configuration above, view name **flow/start** resolves to **/WEB-INF/views/flow/start.jsp**. If the project uses Thymeleaf or another view technology, apply the same principle: flow view names must be resolvable by the configured view resolver.

## 3. Creating a Minimal Flow

Create **checkout-flow.xml**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="start" view="flow/start">
        <transition on="continue" to="done"/>
    </view-state>

    <end-state id="done" view="flow/done"/>
</flow>
~~~

The first state is **start**. When the flow launches, Spring Web Flow enters this **view-state** and asks MVC to resolve view **flow/start**. The **continue** transition illustrates how an event moves the flow to the end state **done**. That event is not required for the launch test itself; it simply ensures the flow has a valid outgoing path.

Create the initial view at **WEB-INF/views/flow/start.jsp**:

~~~jsp
<!doctype html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Spring Web Flow startup check</title>
</head>
<body>
    <h1>Checkout flow launched</h1>
    <p>The application located the flow definition and resolved the initial view.</p>
</body>
</html>
~~~

If you want to test transitions after the launch test passes, create **WEB-INF/views/flow/done.jsp** and send the **continue** event from the first view. You can use a Spring MVC/Spring Web Flow form to fire the event; in that case, also verify event naming, binding, and execution tokens. Those belong to the next interactive testing step, not the baseline requirement for verifying the initial launch request.

## 4. Sending the Launch Request

Start the application and send a request to the flow ID:

~~~bash
curl -i -c cookies.txt http://localhost:8080/app/checkout
~~~

Replace **/app** with your application's actual context path. With default configuration and a flow pausing at a **view-state**, the first response is normally a redirect to a URL carrying an execution key. Illustrative example:

~~~http
HTTP/1.1 302 Found
Location: /app/checkout?execution=e1s1
Set-Cookie: JSESSIONID=...
~~~

The execution key and session ID vary on every run. Read the actual **Location** header in the response rather than hardcoding **e1s1** in test scripts.

Follow up with a request to the URL in the **Location** header while sending back the session cookie:

~~~bash
curl -i -b cookies.txt "http://localhost:8080/app/checkout?execution=<execution-key>"
~~~

The expected result is the HTML content of **start.jsp**. To let **curl** follow redirects automatically, add **-L** while preserving cookies via **-c cookies.txt -b cookies.txt**; however, issuing the first request separately makes the status code and **Location** header easy to inspect.

## 5. Automating the Check with MockMvc

A small integration test catches URL mapping or flow-launch bugs early. The example below assumes **WebMvcConfig** and **WebFlowConfig** are loaded in the same web application context:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.web.WebAppConfiguration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

@SpringJUnitConfig(classes = {
        WebMvcConfig.class,
        WebFlowConfig.class
})
@WebAppConfiguration
class CheckoutFlowStartupTest {

    @Autowired
    private WebApplicationContext context;

    private MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        mockMvc = MockMvcBuilders.webAppContextSetup(context).build();
    }

    @Test
    void launchesCheckoutFlow() throws Exception {
        mockMvc.perform(get("/checkout"))
                .andExpect(status().is3xxRedirection())
                .andExpect(header().string(
                        "Location",
                        containsString("execution=")));
    }
}
~~~

This test verifies that the URL is handled as a flow launch request and that the response includes an execution key under default redirect behavior. If your application customizes **FlowUrlHandler**, redirect behavior, or the flow endpoint, adjust the assertions to match that configuration's URL contract.

You can extend the test by reusing the **MockHttpSession** between the first and second requests and asserting that the initial view is returned. When testing request sequences, reuse the same session to simulate a browser; if each request creates a fresh session, the flow execution may no longer be found.

## 6. Interpreting Results and Troubleshooting Common Errors

| Symptom | Where to Check |
|---|---|
| **404 Not Found** at **/checkout** | **FlowHandlerMapping** not loaded, URL does not match flow ID, or flow not registered in the registry. |
| Error parsing flow XML | Check XML syntax, namespaces, schema, and state/transition names. |
| **500 Internal Server Error** entering the initial view | Check view name, view resolver prefix/suffix, JSP path, and web context setup. |
| Redirect lacks an execution key | Check whether the flow ends immediately, and inspect custom **FlowHandler**/**FlowUrlHandler** and actual responses. |
| Follow-up request reports execution not found | Resubmit the session cookie, preserve the session, and use the exact execution key from the launch response. |
| **/checkout** handled by another controller | Check **HandlerMapping** order, controller URL mappings, and **FlowHandlerMapping** configuration. |

Read logs from the outside in: did the request reach **DispatcherServlet**, which handler was selected, did the flow ID resolve, did the flow enter its initial state, and finally did the view name resolve? Tracing in that order isolates the exact configuration layer instead of changing multiple components at once.

## 7. Limits of the Launch Check

A successful launch request proves the basic integration path between Spring MVC and Spring Web Flow: the URL is routed, the flow definition is found, an execution is created, and the first state can run. Once the initial view renders, your view resolver setup is confirmed working as well.

This test does not yet prove form binding, validation, event transitions, subflows, **viewScope**/**flowScope**/**conversationScope** lifetimes, or mid-journey error recovery. Those require dedicated requests and assertions. In particular, when testing multi-step journeys, preserve both the session and execution key across requests so you test a single continuous flow execution.

Keep the **GET /checkout** request as a quick smoke test after every change to the registry, executor, handler mapping, or view resolver. Once this check is solid, you can layer on tests for the **continue** event, form data, validation errors, and subflow invocations to verify the entire multi-step web journey.
