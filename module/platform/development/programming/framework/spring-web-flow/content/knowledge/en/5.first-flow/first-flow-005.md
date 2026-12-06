# Creating a view-state and Corresponding Views

**Spring Web Flow (SWF)** models multi-screen web journeys using `state`, `event`, and `transition`. For instance, the user enters information, clicks **Continue** to review, clicks **Back** to edit, or clicks **Finish** to complete. With regular controllers alone, developers have to wire URLs and state flags manually; with Web Flow, the navigation graph is declared explicitly.

This lesson belongs to the **First Flow** chapter of the `SPRING_WEB_FLOW` module. You will create two `view-state`s connected to two HTML pages, add two `end-state`s, introduce a JavaBean into the flow, and configure Spring MVC so the views can render. This also forms the foundation for learning form binding, validation, flow scope, HTTP sessions, subflows, testing, and flow recovery on errors.

Examples use **Java 17, Spring Framework 6.x, Spring Web Flow 3.x, Spring MVC, and Thymeleaf**. For Web Flow 2.5/Spring 5 or Web Flow 4/Spring 7, match the corresponding Java versions, Servlet API, and configuration style. The content focuses on **rendering and navigation**, without a database or real business operations yet.

## 1. Objectives and expected outcomes

After this lesson, you will be able to:

1. Distinguish **flow ID**, **state ID**, **view ID**, and **template file**.
2. Write `<view-state>` with `id`, `view`, and `model` attributes.
3. Place Thymeleaf files where `ViewResolver` finds them.
4. Send events from submit buttons named `_eventId_next`, `_eventId_back`, or `_eventId_finish`.
5. Carry a Java object across two screens using a flow variable instead of storing it in a singleton controller.
6. Connect `FlowRegistry`, `FlowExecutor`, `FlowHandlerMapping`, and `FlowHandlerAdapter` with Spring MVC.
7. Recognize common flow URL, view resolution, event, and binding errors.
8. Verify the journey using a browser and flow tests.

The happy path to observe:

~~~text
GET /signup
  -> enterDetails: enter full name and email
  -> click Continue (_eventId_next)
  -> review: review entered details
  -> click Finish (_eventId_finish)
  -> completed: completion screen
~~~

At `review`, the user can click **Back** to edit. At `enterDetails`, they can click **Cancel** to end via another branch.

## 2. How does a view-state differ from a view?

A `view-state` is a **flow state** that, upon entry, renders a view and waits for the next request. `view` is the **logical UI name** mapped by Spring MVC's `ViewResolver` to HTML/JSP/Thymeleaf or another view technology.

| Concept | Example | Role |
| --- | --- | --- |
| **Flow definition** | `signup-flow.xml` | Defines the entire journey |
| **Flow ID** | `signup` | Name used to locate and start the flow |
| **View-state ID** | `enterDetails` | State waiting for user interaction |
| **View ID** | `signup/details` | Logical name received by the view resolver |
| **Physical template** | `templates/signup/details.html` | UI file that gets rendered |
| **Event** | `next` | Signal sent from the request |
| **Transition** | `on="next" to="review"` | Specifies the target state |
| **End-state** | `completed` | Terminates the execution |

The easiest point of confusion: **`id="enterDetails"` does not force the view to be named `enterDetails.html`**. You can set `view="signup/details"` and let Thymeleaf locate `classpath:/templates/signup/details.html`.

~~~mermaid
flowchart LR
    A["Flow ID: signup"] --> B["view-state: enterDetails"]
    B --> C["View ID: signup/details"]
    C --> D["Thymeleaf ViewResolver"]
    D --> E["templates/signup/details.html"]
~~~

A flow definition can contain multiple view-states using different views; a single view can also be reused by multiple states if you choose to do so. However, using clear view names from the start makes debugging easier.

### 2.1. Navigation diagram for this lesson

~~~mermaid
stateDiagram-v2
    [*] --> enterDetails
    enterDetails --> review: next
    enterDetails --> cancelled: cancel
    review --> enterDetails: back
    review --> completed: finish
    completed --> [*]
    cancelled --> [*]
~~~

The two states `enterDetails` and `review` are **view-state**s; `completed` and `cancelled` are **end-state**s. In this example there is no `action-state` because querying or saving data is not needed yet—only navigation and display.

## 3. Organizing files for your first flow

Suggested structure for a Spring Boot project with Web Flow:

~~~text
src/main/java/com/example/firstflow/
  FirstFlowApplication.java
  SignupDraft.java
  config/SignupWebFlowConfig.java

src/main/resources/
  flows/signup/signup-flow.xml
  templates/signup/details.html
  templates/signup/review.html
  templates/signup/completed.html
  templates/signup/cancelled.html
  application.properties
~~~

If the application uses Spring Boot 3.x with a configured Java toolchain, plugins, and Maven Central, the illustrative Gradle dependencies are:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-thymeleaf'
    implementation 'org.springframework.webflow:spring-webflow:3.0.2'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

The snippet above is **not a complete Gradle file**. The Web Flow version must match the Spring Framework generation; this example uses SWF 3.x with Spring 6/Jakarta. Before implementing, verify the resolved version, patches, and actual servlet container. Spring Boot provides Spring MVC/Thymeleaf infrastructure, but **does not automatically register all Web Flow coordination beans**.

## 4. Creating an object to carry data between two views

An HTTP request does not preserve local variables from the previous request. To review data on the second screen, declare a JavaBean:

~~~java
package com.example.firstflow;

import java.io.Serializable;

public class SignupDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private String fullName;
    private String email;

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
~~~

This class has an implicit no-arg constructor, public getters/setters, and simple properties so Web Flow/Spring binder can operate on it. Implementing `Serializable` fits mechanisms that may snapshot/serialize flow state; if using a different repository, check its actual policy.

Never put the draft in a mutable field of a singleton controller or singleton Spring service. One server handles many users and many tabs: an execution's state should be managed by Web Flow.

## 5. Writing your first XML flow

Create `src/main/resources/flows/signup/signup-flow.xml` with:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- One SignupDraft per flow execution -->
    <var name="signup" class="com.example.firstflow.SignupDraft"/>

    <!-- First screen -->
    <view-state id="enterDetails"
                view="signup/details"
                model="signup">
        <binder>
            <binding property="fullName" required="true"/>
            <binding property="email" required="true"/>
        </binder>

        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <!-- Second screen -->
    <view-state id="review" view="signup/review">
        <transition on="back" to="enterDetails"/>
        <transition on="finish" to="completed"/>
    </view-state>

    <!-- Two end outcomes -->
    <end-state id="completed" view="signup/completed"/>
    <end-state id="cancelled" view="signup/cancelled"/>
</flow>
~~~

Explanation of declarations:

| XML snippet | Meaning |
| --- | --- |
| `<flow>` | Root of a flow definition |
| `<var name="signup".../>` | Creates a `SignupDraft` object used as the model across states |
| `<view-state id="enterDetails">` | First screen and event receiver |
| `view="signup/details"` | View ID requiring a matching resolver/template |
| `model="signup"` | Uses the `signup` object for form binding |
| `<binder>` | Allows only the listed properties |
| `<transition on="next" to="review"/>` | When receiving event `next`, transition to `review` |
| `bind="false"` | Skips form binding when cancelling |
| `<end-state id="completed".../>` | Ends the flow and renders the result |

The flow picks the initial state based on initial-state configuration. In this simple XML, **`enterDetails` is the initial state** by declaration order. If a larger flow definition needs an explicit initial state, check the schema of the Web Flow version you use.

### 5.1. Is the `view` attribute required?

Web Flow has a convention that derives the view ID from the state ID when `view` is omitted. For example:

~~~xml
<view-state id="enterDetails"/>
~~~

expects a logical view named `enterDetails`; that does not automatically map to `signup/details.html`. For your first lesson, **always write `view="signup/details"` explicitly** to avoid confusing state names with UI filenames.

### 5.2. Binding and validation are two distinct responsibilities

`model="signup"` tells the binder to populate form fields into the object. `<binding property="email" required="true"/>` is a binding rule; it **does not guarantee the email is properly formatted or that the sender is authorized to perform a business action**. As the project grows, you need validators, server-side checks, and CSRF protection if forms use HTTP sessions.

Because the binder only lists `fullName` and `email`, extra fields injected by the client should not be accepted to alter privileged data. Never use a JPA entity with sensitive properties directly as a form model without designing a clear whitelist.

## 6. Creating the four corresponding Thymeleaf views

With Spring Boot/Thymeleaf, logical view `signup/details` normally resolves to `classpath:/templates/signup/details.html`. We will create four templates matching the two `view-state`s and two `end-state`s.

### 6.1. `templates/signup/details.html` — input screen

~~~html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Enter Details</title>
</head>
<body>
    <h1>Step 1: Enter Details</h1>

    <form method="post"
          th:action="${flowExecutionUrl}"
          th:object="${signup}">
        <label for="fullName">Full Name</label>
        <input id="fullName" type="text"
               th:field="*{fullName}" maxlength="120" required>

        <label for="email">Email</label>
        <input id="email" type="email"
               th:field="*{email}" maxlength="200" required>

        <button type="submit" name="_eventId_next" value="next">
            Continue
        </button>
        <button type="submit" name="_eventId_cancel" value="cancel"
                formnovalidate>
            Cancel
        </button>
    </form>
</body>
</html>
~~~

Meaning of the attributes:

- `th:action="${flowExecutionUrl}"` obtains the URL to continue the **current execution** supplied by Web Flow; never hardcode the form action to an arbitrary controller.
- `th:object="${signup}"` binds to the flow object; `th:field="*{fullName}"` and `th:field="*{email}"` ensure the binder matches the right properties.
- `name="_eventId_next"` is the convention for sending event `next`; `name="_eventId_cancel"` sends event `cancel`.
- `formnovalidate` prevents browser-side HTML5 validation from blocking the Cancel button; the XML also has `bind="false"` on the cancel transition.

If Spring Security has CSRF enabled, POST requests must include a valid token. Thymeleaf and Spring Security can automatically insert a hidden CSRF token via `RequestDataValueProcessor` when using `th:action`; inspect the rendered HTML and actual configuration instead of disabling CSRF just to get an example running. Server-side validation errors should be rendered in the view; the minimal version above does not yet include an error display area.

### 6.2. `templates/signup/review.html` — review screen

~~~html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Review Information</title>
</head>
<body>
    <h1>Step 2: Review</h1>

    <dl>
        <dt>Full Name</dt>
        <dd th:text="${signup.fullName}">Entered full name</dd>
        <dt>Email</dt>
        <dd th:text="${signup.email}">Entered email</dd>
    </dl>

    <form method="post" th:action="${flowExecutionUrl}">
        <button type="submit" name="_eventId_back" value="back">
            Back
        </button>
        <button type="submit" name="_eventId_finish" value="finish">
            Finish
        </button>
    </form>
</body>
</html>
~~~

`review` is a view-state that only **reads the draft**, so it needs no new `model` or binder. With proper Spring MVC/Web Flow integration, the flow variable `signup` is exposed to the view. Use `th:text` to escape user-entered content; never render form data as raw HTML.

Clicking `back` returns the execution to `enterDetails`. The `SignupDraft` object remains in the flow, so the `th:field` inputs can redisplay the previously entered name and email.

### 6.3. `templates/signup/completed.html` — successful end

~~~html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head><meta charset="UTF-8"><title>Completed</title></head>
<body>
    <h1>Introductory flow completed</h1>
    <p>This example does not write data to a database yet.</p>
    <a th:href="@{/signup}">Start a new flow</a>
</body>
</html>
~~~

### 6.4. `templates/signup/cancelled.html` — cancelled

~~~html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head><meta charset="UTF-8"><title>Cancelled</title></head>
<body>
    <h1>Operation cancelled</h1>
    <p>The flow ended without creating a registration.</p>
    <a th:href="@{/signup}">Start over</a>
</body>
</html>
~~~

The two `end-state`s can have views to display immediate results upon termination, after which the execution may no longer exist. Any receipt or registration viewed later must be fetched from a database via a separate endpoint with authorization checks. Do not treat an old execution URL as a permanent link to view persisted data.

### 6.5. Must a view-state use Thymeleaf?

No. `view-state` only points to a **logical view**, and Spring MVC's `ViewResolver` can choose Thymeleaf, JSP, or another integrated view technology. If using JSP, map logical IDs to `/WEB-INF/jsp/...jsp` with a matching resolver; if using JSF, configure the appropriate generation of Spring Faces/JSF. The state/event/transition structure remains defined in Web Flow.

## 7. Bootstrapping Spring Boot

Create an application class in the parent package of `config` so Spring scans the Web Flow configuration:

~~~java
package com.example.firstflow;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class FirstFlowApplication {
    public static void main(String[] args) {
        SpringApplication.run(FirstFlowApplication.class, args);
    }
}
~~~

`@SpringBootApplication` provides basic Spring Boot configuration; it does **not** automatically turn every XML file ending in `-flow.xml` into an endpoint. You must register the Web Flow infrastructure.

## 8. Registering the flow with Spring MVC

For `/signup` to launch the flow, Spring MVC needs:

1. `FlowDefinitionRegistry` to load and identify `signup-flow.xml`.
2. `FlowExecutor` to start and resume flow executions.
3. `FlowHandlerMapping` to match incoming requests to flows.
4. `FlowHandlerAdapter` for Spring MVC to invoke the executor.
5. `MvcViewFactoryCreator` using the right `ViewResolver` when rendering view-states.

~~~mermaid
sequenceDiagram
    actor User as Browser
    participant MVC as DispatcherServlet
    participant Map as FlowHandlerMapping
    participant Adapter as FlowHandlerAdapter
    participant Engine as FlowExecutor
    participant Registry as FlowRegistry
    participant View as ViewResolver
    User->>MVC: GET /signup
    MVC->>Map: Find handler
    Map-->>MVC: signup flow handler
    MVC->>Adapter: Execute request
    Adapter->>Engine: Start signup flow
    Engine->>Registry: Load signup flow
    Registry-->>Engine: XML state machine
    Engine->>View: Render signup/details
    View-->>User: Screen 1 HTML
~~~

Java Config example on Spring Web Flow 3.x:

~~~java
package com.example.firstflow.config;

import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.ViewResolver;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.builder.MvcViewFactoryCreator;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;

@Configuration
public class SignupWebFlowConfig extends AbstractFlowConfiguration {
    private final ViewResolver thymeleafViewResolver;

    public SignupWebFlowConfig(
            @Qualifier("thymeleafViewResolver") ViewResolver resolver) {
        this.thymeleafViewResolver = resolver;
    }

    @Bean
    public MvcViewFactoryCreator signupViewFactoryCreator() {
        MvcViewFactoryCreator creator = new MvcViewFactoryCreator();
        creator.setViewResolvers(List.of(thymeleafViewResolver));
        creator.setUseSpringBeanBinding(true);
        return creator;
    }

    @Bean
    public FlowBuilderServices flowBuilderServices() {
        return getFlowBuilderServicesBuilder()
            .setViewFactoryCreator(signupViewFactoryCreator())
            .build();
    }

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder(flowBuilderServices())
            .addFlowLocation(
                "classpath:/flows/signup/signup-flow.xml", "signup")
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
~~~

This configuration is **illustrative of the Web Flow API**, omitting full security, metrics, exception handling, and session repository setup. If your project's Thymeleaf resolver bean has a different name, adjust `@Qualifier("thymeleafViewResolver")`; do not assume every application exposes the same bean name. At runtime, verify that `MvcViewFactoryCreator` actually uses the Thymeleaf resolver.

| Bean | Why is it needed? | Symptom when misconfigured |
| --- | --- | --- |
| `FlowBuilderServices` | Provides the view factory and flow-building services | Views/formatters not applied as expected |
| `flowRegistry` | Locates the `signup` flow definition | Flow ID does not exist |
| `flowExecutor` | Processes an execution and events | Cannot start or resume flows |
| `flowHandlerMapping` | Maps URLs to flows | Accessing `/signup` returns 404 or hits another handler |
| `flowHandlerAdapter` | Integrates with `DispatcherServlet` | MVC finds a handler but fails to execute it |
| `signupViewFactoryCreator` | Creates Web Flow views backed by Spring MVC resolvers | Wrong template or view fails to render |

**Do not add a `@GetMapping("/signup")` controller returning `signup/details`** when you want Web Flow to control the endpoint. A controller with the same URL can hijack the request, preventing states and events from running. Check MVC handler mappings and their ordering if conflicts occur.

### 8.1. Flow registry vs. view resolver

`addFlowLocation("classpath:/flows/signup/signup-flow.xml", "signup")` specifies:

- The XML file at `classpath:/flows/signup/signup-flow.xml`.
- The registered flow ID is `signup`.

Meanwhile, `view="signup/details"` does **not** look for HTML next to the XML file using that path. It passes a logical view ID to Spring MVC/Thymeleaf; with standard prefix/suffix, the file must live at `classpath:/templates/signup/details.html`. Distinguishing these two paths resolves most beginner errors.

### 8.2. Registering multiple flows

Later, you can add `booking`, `checkout`, or `profile` flows to the same registry. Flows may share state IDs like `review`, because each state ID is scoped to its own flow definition. However, **flow IDs must be distinct** so URLs and FlowRegistry select the right journey.

## 9. How are request events mapped to transitions?

When the user clicks **Continue**, the form submits data to `flowExecutionUrl`. The button name `_eventId_next` tells Web Flow an event `next` occurred; the engine checks whether the **current state** has a transition `on="next"`.

~~~mermaid
flowchart TD
    A["Browser submits details form"] --> B["POST flowExecutionUrl"]
    B --> C["Web Flow resolves execution and event next"]
    C --> D["Bind into SignupDraft"]
    D --> E{"Binding/validation valid?"}
    E -->|"No"| F["Stay in view-state enterDetails, show errors"]
    E -->|"Yes"| G{"Transition on=next exists?"}
    G -->|"No"| H["Invalid event, handle error per configuration"]
    G -->|"Yes"| I["Transition to view-state review"]
    I --> J["ViewResolver renders signup/review"]
~~~

### 9.1. Two common ways to send events

**Option 1 — button name carries the event name:**

~~~html
<button type="submit" name="_eventId_next">Continue</button>
~~~

**Option 2 — a shared field carries the event value:**

~~~html
<input type="hidden" name="_eventId" value="next">
<button type="submit">Continue</button>
~~~

Avoid mixing both approaches unnecessarily; doing so can make event selection unpredictable or dependent on request parsing order. For multi-button forms, Option 1 is very readable because each button declares its own event.

### 9.2. Transitions are server-side rules

`<transition on="next" to="review"/>` dictates that **only when the current state is `enterDetails`** and event `next` arrives does the flow move to `review`. The client has no right to send a `to=completed` parameter to force skipping steps. Still, the state graph **does not replace authorization**: if later the `finish` button actually creates a booking, the action must verify user permissions and business rules on the server.

### 9.3. Back event vs. browser Back button

When the user clicks the **Back** button inside the `review` form, it sends the `back` event. Web Flow executes the defined `review → enterDetails` transition.

When the user clicks the **browser's Back button**, the browser may load an old URL or snapshot. The result depends on the flow execution repository, snapshot limits, and history settings. You cannot assume browser Back always behaves like the `back` event; test it explicitly and design a friendly message if the execution has expired.

## 10. Requests, flow execution keys, and redirects

Web Flow typically tracks execution state across multiple HTTP requests. An illustrative sequence:

~~~text
1. GET  /signup
   -> Start execution, render enterDetails

2. POST /signup?execution=e1s1
   body: fullName=An&email=an@example.test&_eventId_next=next
   -> Bind data, event next, transition to review

3. GET  /signup?execution=e1s2
   -> Render review (under redirect-enabled configuration)

4. POST /signup?execution=e1s2
   body: _eventId_back=back
   -> Transition back to enterDetails
~~~

**This is only an example of URLs and execution keys.** Do not hardcode the `e1s1`/`e1s2` format or redirect order; those details depend on `FlowUrlHandler`, the repository, the browser, and the Spring MVC configuration of your version.

### 10.1. Why must you use `flowExecutionUrl`?

`flowExecutionUrl` is supplied to the view by Web Flow so the form resumes the **right flow execution**. If you write:

~~~html
<!-- Not recommended mid-flow -->
<form method="post" action="/signup">
~~~

the request may lack the proper execution key; Web Flow might treat it as starting a brand-new flow or behave unexpectedly. Use the view-integration expression to obtain the execution URL rather than building query strings manually in JavaScript.

### 10.2. How does Post/Redirect/Get (PRG) help?

In common configurations, Web Flow redirects after an event when the next step is a view-state, instead of leaving the user on a POST URL. The PRG pattern reduces the risk of re-submitting the previous form when refreshing the review screen.

However, **PRG does not replace idempotency** in the service if the `finish` or `confirm` event later writes to a database. Two requests can arrive concurrently, a request can retry after a connection drop, or the browser can revisit an old execution snapshot. Transaction protection must reside in the service/database.

### 10.3. How do scopes retain data?

`<var name="signup" class="...SignupDraft"/>` declares a flow variable, accessible in expressions as `signup` or `flowScope.signup`. The object is retained across states of the same execution according to the `flowScope` lifecycle and **is not permanently stored in a database**.

| Scope | Approximate lifetime | Suitable for this lesson? |
| --- | --- | --- |
| `requestScope` | One HTTP request | Temporary data; does not preserve drafts across steps |
| `viewScope` | While a single view-state is active | Screen-specific data |
| `flowScope` | One flow execution | **Suitable** for `SignupDraft` |
| `conversationScope` | Conversation spanning parent/subflows | Not needed in the basic example |
| HTTP `sessionScope` | Entire HTTP session | Should not replace flowScope for per-draft state |

Flow scopes are a Web Flow concept; they differ from `HttpSession` even though the underlying implementation may use the session to store executions. One session can hold multiple executions, so do not store `SignupDraft` as a shared session attribute if each tab needs an independent journey.

## 11. Browser testing walkthrough

In a project with the dependencies/configuration above installed, start the application according to your build system, such as `./gradlew bootRun` or `mvn spring-boot:run`. **These commands are instructions for the learner to run, not executed during authoring.**

Test in order:

1. Open `http://localhost:8080/signup`; adjust the address if the server uses a different port or context path.
2. Verify the page displays "Step 1: Enter Details". If you get a 404, diagnose routing/`FlowRegistry` first instead of editing templates.
3. Enter full name `An` and email `an@example.test`; click **Continue**.
4. Verify the `review` screen shows the right full name/email; inspect the actual URL and network tab to observe any redirect.
5. Click **Back**; the inputs on `enterDetails` still show the previous data.
6. Click **Continue**, then **Finish**; the browser displays `completed.html`.
7. Start a new flow; at the input step click **Cancel** and verify `cancelled.html`.
8. Send an event that does not exist or is not declared in the current state; the flow must not jump to an arbitrary state.
9. Open two tabs with two separate flow executions and enter two different names; confirm they do not share the draft.
10. Test session timeout, refresh, and browser Back; observe the message or behavior when the old execution snapshot is gone.

### 11.1. Completion indicators

| Scenario | Expected result |
| --- | --- |
| GET `/signup` | `enterDetails` and `details.html` |
| `next` event with valid data | `review` and `review.html` |
| `back` event from `review` | `enterDetails` with data preserved |
| `finish` event from `review` | `completed` and completion template |
| `cancel` event from `enterDetails` | `cancelled` |
| Undefined event | Does not transition to a forbidden state |
| Two independent flow executions | `SignupDraft` objects do not mix |
| Ended flow execution | Old URL is not treated as a long-lived receipt |

## 12. Common errors and diagnostics

| Symptom | Possible cause | How to inspect |
| --- | --- | --- |
| `GET /signup` returns 404 | Flow ID not registered, wrong URL, or wrong mapping | `flowRegistry`, `flowHandlerMapping`, XML path |
| Startup reports flow not found | Wrong `classpath:/flows/...` or invalid XML | Whether file is packaged, namespace/schema |
| 404 for HTML/template | View ID not recognized by resolver | `view="signup/details"` and `templates/signup/details.html` |
| `TemplateInputException` | Thymeleaf cannot find or parse template | Resolver prefix/suffix, template syntax |
| Clicking Continue stays on input page | Binder error, missing field, wrong event | `_eventId_next`, form submit, binding messages |
| Clicking Cancel blocked by HTML5 | `required` input blocks submission | `formnovalidate` and `bind="false"` |
| Review page missing name/email | Missing model or variable not exposed | `<var>`, `model`, `MvcViewFactoryCreator` |
| Browser Back shows expired error | Repository no longer holds snapshot | Flow execution repository, session timeout |
| Submitting receives HTTP 403 | Invalid CSRF token or URL policy | Security filter chain and rendered HTML |
| Unexpected views appear | Duplicate routes or multiple ViewResolvers | MVC handler mappings, bean config |
| Servlet `NoClassDefFoundError` | Mixing `javax.servlet` and `jakarta.servlet` | Java/Spring/SWF/container dependency tree |
| Data from tab A appears in tab B | State stored in singleton or shared session | Scope and bean structure |

### 12.1. Distinguishing "flow" errors from "view" errors

If **`FlowRegistry` cannot find `signup`**, the server never reaches template rendering; editing `view` will not solve it. Conversely, if the flow already entered `enterDetails` but Thymeleaf cannot find `signup/details`, routing and XML may already be right; fix **view resolution**.

~~~mermaid
flowchart TD
    A["Opening /signup fails"] --> B{"Does FlowHandlerMapping match /signup?"}
    B -->|"No"| C["Check URL/FlowRegistry/handler mapping"]
    B -->|"Yes"| D{"Is view-state enterDetails loaded?"}
    D -->|"No"| E["Check flow XML and state ID"]
    D -->|"Yes"| F{"Does Thymeleaf find signup/details?"}
    F -->|"No"| G["Check view resolver and template path"]
    F -->|"Yes"| H["Check HTML, form action, and event"]
~~~

Do not add a `@GetMapping("/signup")` controller just to return HTML if the lesson's goal is using Web Flow; doing so can mask infrastructure issues and bypass the state machine.

## 13. Testing view-states, views, and transitions

A project with valid flow XML can still fail at render time if `ViewResolver`, the model, or the execution URL is wrong. Therefore, test across multiple layers instead of looking only at whether the build succeeds.

### 13.1. Testing XML and the state machine

In a flow test using Web Flow's testing support (such as classes in `org.springframework.webflow.test.execution` for your version), verify:

1. Start the flow and assert the initial state is `enterDetails`.
2. Send event `next` with valid form data and assert state `review`.
3. Send event `back` and assert the state returns to `enterDetails`.
4. Send event `finish` from `review` and assert the flow ends at `completed`.
5. Launch another execution, send `cancel`, and assert it ends at `cancelled`.
6. Send event `finish` from `enterDetails`; the engine must not arbitrarily skip `review`.

Flow tests can stub contexts/services, letting you test states without running a browser. However, **without a real MVC ViewResolver**, these tests do not prove `signup/details.html` exists or that the HTML form sends the right events.

### 13.2. Testing MVC/HTTP integration

In Spring Boot tests using `MockMvc` or an HTTP client, verify:

- GET `/signup` through `DispatcherServlet`; check status, route, and rendered template.
- Inspect HTML forms for the current action URL and `_eventId_next`/`_eventId_cancel` fields.
- POST with the right execution key and CSRF token if security filters are active; verify the next state/view.
- Verify `signup.fullName` and `signup.email` values are retained when `back` is sent.
- Confirm a new execution does not inherit objects from a prior execution.

When using `MockMvc`, preserve cookies/session and follow the redirect chain across requests. A POST to `/signup` missing the execution key can behave differently from real browser interaction; **obtain the continuation URL from the response or Web Flow's test utilities**, never guess it.

### 13.3. Manual test matrix for data and security errors

| ID | Request / action | Expected result |
| --- | --- | --- |
| F01 | Open `/signup` | Input view appears |
| F02 | Submit valid name/email via `next` | Review view appears |
| F03 | Click `back` from review | Returns to form with data preserved |
| F04 | Click `cancel` on an empty form | Ends even though HTML form is incomplete |
| F05 | Click `finish` on review | `completed` end-state |
| F06 | Send `finish` from input state | Does not jump directly to completed |
| F07 | Send `role=ADMIN` outside binder | Does not modify privileged property |
| F08 | Send malformed email | Server validation rejects if validator is configured |
| F09 | Missing CSRF with security enabled | POST request blocked per security policy |
| F10 | Expired flow execution | Handled gracefully without leaking data |
| F11 | Two tabs, two flow executions | Draft data does not mix |
| F12 | Rename template without changing view ID | View resolution error is diagnosed |
| F13 | Remove flow XML from classpath | Registry reports missing flow at startup or lookup |
| F14 | Refresh and browser Back | Behaves per flow repository, no duplicate commits |

**Important note:** F08 only passes once you actually add server-side validation; HTML5 `type="email"` is not a trustworthy validator. F07 becomes critical when real models have sensitive properties; the initial `SignupDraft` lacks `role`, which also illustrates why unbindable properties should stay out of form models.

## 14. Extension: binding and validation errors on the input screen

When a user enters an invalid email or leaves their name blank, the desired behavior is to **stay in `enterDetails` and display errors**, rather than advancing to `review`. In the simple example, binder `required="true"` and HTML5 validation catch basic cases. Complete validation, however, requires server-side logic such as Jakarta Bean Validation (`@NotBlank`, `@Email`) and a validator properly configured/activated by Web Flow for your version.

Annotation example for a model under Spring Framework 6/Jakarta:

~~~java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

// Place these annotations directly on the appropriate SignupDraft properties.
@NotBlank
private String fullName;

@NotBlank
@Email
private String email;
~~~

This is a **field snippet**, not a full second class. Add an appropriate Bean Validation provider dependency and verify validation actually executes during flow binding. Do not assume annotations alone automatically block transitions in every configuration.

A Thymeleaf error-rendering snippet when Spring Bean Binding supporting `BindingResult` is configured:

~~~html
<p class="field-error" role="alert"
   th:if="${#fields.hasErrors('email')}"
   th:errors="*{email}">
    Invalid email.
</p>
~~~

Validation errors may reside in Web Flow's `MessageContext`; how they bridge to `#fields` depends on MVC/view integration. If the view displays nothing even though the transition did not advance, inspect **binder messages, MessageContext, view factory, and template** before assuming validation didn't run.

### 14.1. Why does the cancel event use `bind="false"`?

If the user has not entered full name/email and clicks **Cancel**, the request still goes to Web Flow. If the flow tries to bind/validate the entire form, missing fields could cause errors and stop it from reaching `cancelled`. In XML:

~~~xml
<transition on="cancel" to="cancelled" bind="false"/>
~~~

handles cancellation regardless of partially entered data. When adding a `back` event to a view-state with a form, you can similarly consider `bind="false"` if that action does not need to keep newly edited input.

### 14.2. Distinguishing validation from authorization

If the flow later performs a write, a syntactically valid email only proves the input is acceptable in shape; **it does not prove the user is permitted to create a booking or edit a profile**. The server must verify identity, object permissions, and business constraints before committing.

## 15. Guided extension exercises

### Exercise A — rename the view without changing the state

Requirement: change the view `signup/details` to `signup/contact` while keeping the `enterDetails` state.

Steps:

1. Update only `view="signup/contact"` in the XML.
2. Rename `details.html` to `contact.html` in the template directory.
3. Keep `<transition on="next" to="review"/>` unchanged, because transitions depend on **state IDs**, not template filenames.
4. Open `/signup` and verify the new UI renders and the `next` event still reaches `review`.

**Lesson:** view IDs are the UI mapping layer; state IDs are identifiers in the state machine.

### Exercise B — add a third view-state

Extend the journey:

~~~mermaid
stateDiagram-v2
    [*] --> enterDetails
    enterDetails --> choosePreference: next
    choosePreference --> enterDetails: back
    choosePreference --> review: next
    review --> choosePreference: back
    review --> completed: finish
    completed --> [*]
~~~

Add a `preference` field to `SignupDraft`, then create:

~~~xml
<view-state id="choosePreference"
            view="signup/preference"
            model="signup">
    <binder>
        <binding property="preference"/>
    </binder>
    <transition on="next" to="review"/>
    <transition on="back" to="enterDetails" bind="false"/>
</view-state>
~~~

Then update the `next` transition in `enterDetails` to `to="choosePreference"` and the `back` transition in `review` to `choosePreference`, and create `signup/preference.html` with a form that emits events. The snippet above only illustrates the new state; **do not paste it verbatim without updating the surrounding transitions**.

### Exercise C — display localized messages

Add `messages.properties` and `messages_vi.properties` with these keys:

~~~properties
signup.details.title=Enter Details
signup.review.title=Review
signup.completed.message=Completed.
~~~

Use Thymeleaf `th:text="#{signup.details.title}"` to render headings. Configure an appropriate `MessageSource`/`LocaleResolver`, then test `vi-VN` and `en-US`. To get proper localized versions, provide the matching resource bundles or explicit fallback; do not assume the UI translates itself automatically just because flow XML exists.

### Exercise D — add an action before completion

Replace the direct `finish` transition with an action to validate data or persist the result. Once saving to a database, design a transactional service, exception handling, idempotency, and access control; if the action fails, keep the journey in a safe state. This is the natural bridge to `action-state` and Web Flow error handling.

## 16. Self-check questions

**1. Is a `view-state` an HTML file?** No. It is a state in the flow definition; the `view` attribute references a logical view ID, and Spring MVC's `ViewResolver` locates the matching template.

**2. Why can `enterDetails` render `signup/details.html`?** Because the XML specifies `view="signup/details"` and the Thymeleaf resolver applies its prefix/suffix to find the file.

**3. If `details.html` is renamed without changing the view ID, what happens?** View resolution may fail; it is not a transition error because the state machine still uses the same state ID.

**4. How does `_eventId_next` differ from `to="review"`?** `_eventId_next` is how the client sends the `next` event; `to="review"` is the server-side rule determining the target state.

**5. Why avoid a shared `HttpSession` attribute for all drafts?** One session can hold multiple executions/tabs; `flowScope` isolates state per execution and reduces the risk of cross-tab data collision.

**6. When clicking `back` on the review screen, is the Java object recreated?** Normally no; the same flow execution retains the draft object. If the execution expired or a new flow was started, the state will differ.

**7. Is browser Back always equivalent to the `back` event?** No; browser history and snapshot/execution repositories have distinct semantics and must be tested explicitly.

**8. Why might a form sending the right event still not transition?** Binding/validation may have failed, no matching transition exists, or the execution URL is wrong.

**9. Can an end-state display HTML?** Yes, when configured with an appropriate `view`; however, after ending, do not treat the execution as long-term data storage.

**10. Can you drop an SWF 2.5 JAR into Spring MVC 6 just because the XML looks similar?** No. SWF 2.5 belongs to the Spring 5/`javax` generation; Spring 6 uses Jakarta and should be paired with SWF 3.x.

## 17. Self-completion checklist

- [ ] Flow XML file placed in the location loaded by the registry.
- [ ] Flow ID is `signup`; state IDs `enterDetails`, `review`, `completed`, `cancelled` are correct.
- [ ] Both `view-state`s have clear logical view IDs, distinct from state IDs where appropriate.
- [ ] Four HTML files exist matching the four declared `view`s.
- [ ] `SignupDraft` has getters/setters for both properties.
- [ ] `<var>` and `model` point to the same `signup` variable.
- [ ] Binder allows only editable fields.
- [ ] Events `next`, `back`, `finish`, `cancel` have accurate transitions.
- [ ] Forms use `flowExecutionUrl` instead of manually crafting execution keys.
- [ ] Thymeleaf resolver is wired into `MvcViewFactoryCreator`.
- [ ] `FlowRegistry`, `FlowExecutor`, and MVC handler beans initialize cleanly.
- [ ] GET `/signup` opens the input screen; POST events advance to the expected next view.
- [ ] Going back preserves data; cancelling terminates without writing data.
- [ ] Tested missing views, invalid events, and session timeouts.
- [ ] If Spring Security is used, CSRF is handled on all POST forms.
- [ ] Flow completion is clearly distinguished from a persisted business transaction.

## 18. References

1. [Spring Web Flow Reference Guide 3.0.2](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — Flow definitions, view-states, transitions, model binding, flow variables, and Spring MVC integration.
2. [Spring Web Flow 3.0.2 API](https://docs.spring.io/spring-webflow/docs/3.0.2/api/) — `FlowExecutor`, `FlowHandlerMapping`, `FlowHandlerAdapter`, and view factories.
3. [Thymeleaf + Spring Tutorial — Spring Web Flow Integration](https://www.thymeleaf.org/doc/tutorials/3.1/thymeleafspring.html#spring-webflow-integration) — Integrating Thymeleaf ViewResolver with Web Flow view rendering.
4. [Spring Framework — View Resolution](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-servlet/viewresolver.html) — How logical view names resolve to views.
5. [Spring Framework — Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html) — Binding and conversion for complex form model fields.
6. [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html) — Cross-site request forgery protection with cookies/sessions.

**Conclusion:** `view-state` defines an **interactive step in the flow**, the `view` attribute identifies **the screen to render**, and `ViewResolver` locates **the physical template**. When forms submit events to `flowExecutionUrl`, Web Flow determines transitions and keeps the model scoped to the execution. Mastering the boundary between states, views, and templates is the foundation for building multi-step flows with validation, subflows, sessions, and proper testing.
