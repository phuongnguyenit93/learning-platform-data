# Flow Not Found Due to Path or Identifier Issues in Spring Web Flow

A common issue when deploying **Spring Web Flow (SWF)**: the flow XML file exists, the application starts without any obvious error, yet accessing `/registration` returns **404**. In another case, the first page renders normally, and only when clicking **Continue** does a "flow not found" or "flow execution not found" error appear. These two symptoms can look similar to the user, yet they occur at completely different layers of the system.

This lesson belongs to the **Troubleshooting** chapter of `SPRING_WEB_FLOW`. When using Spring Web Flow to manage multi-step journeys through **states, events, transitions, and subflows**, accurately resolving the flow is the first step before addressing **form binding, validation, scope/session, Spring MVC integration, or error recovery**. The goal of this lesson is to determine *which step failed*, gather the corresponding evidence, and fix the right configuration or path.

## 1. Understanding the Path from URL to Running Flow

A request starting a flow typically travels through this chain:

```mermaid
flowchart TD
    A["Browser: GET /registration"] --> B["DispatcherServlet"]
    B --> C{"FlowHandlerMapping\nrecognizes URL?"}
    C -->|"No"| D["Another HandlerMapping\nor 404"]
    C -->|"Yes"| E["FlowHandlerAdapter"]
    E --> F["FlowExecutor"]
    F --> G{"FlowDefinitionRegistry\nhas flow ID?"}
    G -->|"No"| H["Flow definition not found"]
    G -->|"Yes"| I["Launch/resume execution"]
    I --> J{"Valid execution key?\n(if resuming)"}
    J -->|"No"| K["Execution not found /\ncannot be restored"]
    J -->|"Yes or new launch"| L["Process state/event\nand render view"]
```

Each node has a distinct responsibility:

| Component | Function | When an Error Occurs |
|---|---|---|
| `DispatcherServlet` | Receives requests belonging to the Spring MVC application | The URL may not be hitting the right servlet |
| `FlowHandlerMapping` | Interprets the URL into a flow ID and selects a flow handler | The URL does not match any registered flow |
| `FlowDefinitionRegistry` | Stores flow definitions by ID | Missing flow ID, wrong path registered, wrong name |
| `FlowHandlerAdapter` | Connects the flow handler to the executor | Handler is found but not handled properly |
| `FlowExecutor` | Starts or resumes a flow execution | Execution not found, invalid event, action error |
| Execution repository | Saves/restores an execution's state by key | Stale, wrong, expired, or evicted key |

**Diagnosis must start from the observed symptom**, rather than assuming every 404 or every exception containing the word "flow" is caused by a missing XML file.

## 2. Distinguishing Four Commonly Confused Identifiers

Suppose the application registers a flow with ID `registration`, containing states `contact`, `address`, and `review`.

| Concept | Illustrative Value | Meaning |
|---|---|---|
| **Flow ID** | `registration` | The flow definition name known to the registry |
| **URL/lookup path** | `/registration` | The HTTP path used by MVC/URL handler to select the flow |
| **State ID** | `contact`, `review` | Current position inside a flow |
| **Execution key** | `execution=<opaque-key>` | Reference key for a specific running instance of a flow |
| **Event ID** | `next`, `back`, `confirm` | Action requesting a transition |

The Flow ID identifies the **journey template**. The execution key points to **an in-progress journey**. State IDs and event IDs belong to the logic inside the flow.

For example, two browser tabs for the same user can both use flow ID `registration` while having two separate executions with independent draft data. Hardcoding `execution=e1s1` in a link or form can cause the next request to point to a nonexistent execution. `e1s1` is only an example format, **not a key to fabricate or hardcode**.

Another common misconception is assuming that state `review` has a public URL `/registration/review`. SWF normally manages states via execution and events; merely having `<view-state id="review">` in XML **does not automatically expose an endpoint** `/registration/review`.

## 3. Identifying Symptoms Before Making Fixes

Not every "flow not found" error shares the same root cause.

| Symptom | Layer to Check First | Common Possibilities |
|---|---|---|
| GET entry point `/registration` returns 404 | MVC/FlowHandlerMapping | Wrong URL, wrong flow ID, unregistered flow, request never reached servlet |
| GET another URL still works via MVC normally | Registry + flow mapping | Specific flow is missing or registered under a different ID |
| Error looking up flow definition | `FlowDefinitionRegistry` | Parent flow/subflow ID or registry configuration mismatch |
| First page opens, but subsequent POST fails | Execution URL + repository + session | Missing/stale/wrong execution key, session changed |
| POST returns 403 before entering flow | Spring Security/CSRF | Invalid token or insufficient permissions |
| URL is recognized, but page returns 500 | Adapter/executor/action/view | Missing bean, exception, rendering error, or incompatible configuration |
| POST re-renders current page without advancing | Binding/validation/event | Wrong event ID submitted or validation failed |
| Fails only in production | Context path, proxy, deployment | URL rewrite, stripped query string, case differences, environment config |

**An HTTP 404 does not by itself prove the registry is missing the flow.** Another controller, security filter, reverse proxy, or view layer can also produce an error response depending on application configuration. Inspect the actual request and logs at the relevant processing layer.

## 4. Checking the Registry: Having the XML File Is Not Enough

Suppose the definition file exists at:

```text
src/main/webapp/WEB-INF/flows/registration/registration.xml
```

A Spring Web Flow 2.x configuration using XML might register it as follows:

```xml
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
            id="registration"
            path="/WEB-INF/flows/registration/registration.xml"/>
    </webflow:flow-registry>

    <webflow:flow-executor id="flowExecutor"
                           flow-registry="flowRegistry"/>

    <bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
        <property name="flowRegistry" ref="flowRegistry"/>
        <property name="order" value="0"/>
    </bean>

    <bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
        <property name="flowExecutor" ref="flowExecutor"/>
    </bean>
</beans>
```

In this example, `registration` is the **ID used for lookup**; `/WEB-INF/flows/registration/registration.xml` is where the **XML definition** is read from. Simply placing a file inside a `registration` folder does not guarantee the registry has ID `registration` if you configured a different ID.

### Error 4.1: Registered ID Does Not Match Requested ID

```xml
<!-- The actual ID known to the registry is register, not registration -->
<webflow:flow-location
    id="register"
    path="/WEB-INF/flows/registration/registration.xml"/>
```

When the URL handler resolves the request to flow ID `registration`, the lookup fails even though the XML file exists and is readable.

There are two valid fixes: change the registered ID back to `registration` if that is the intended URL contract, or update the entry point/URL handler to request ID `register`. Choose one explicit naming contract; do not scatter speculative changes across URLs, files, states, and beans.

### Error 4.2: Declared File Path Is Incorrect

```xml
<!-- Incorrect if the actual file is under WEB-INF/flows/registration/ -->
<webflow:flow-location
    id="registration"
    path="/WEB-INF/flow/registration/registration.xml"/>
```

`flow` and `flows` are different. Always compare against **the actual file path inside the deployment package**, not just the source directory. When packaged as a WAR/JAR, resource locations can differ depending on the build setup, web application context, and resource loading mechanism.

A typical symptom is an error loading or parsing the flow definition at startup or when the registry is used. Check resource-related logs, not just the final HTTP status.

### Error 4.3: Using flow-location-pattern and Guessing the Generated ID

Pattern-based registration is convenient when there are many flows, but how IDs are derived from filenames and directories depends on configuration and the registry builder. For example:

```xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location-pattern
        value="/WEB-INF/flows/**/*-flow.xml"/>
</webflow:flow-registry>
```

If the file is named `registration-flow.xml`, **do not assume** the registry automatically generates ID `registration`. With patterns, verify the exact list of IDs actually registered by the registry; if you want strict control over identifiers and URLs, an explicit `<webflow:flow-location id="..." path="..."/>` declaration is usually easier to troubleshoot.

### Error 4.4: Flow Loaded into the Wrong Spring Context

The registry may be declared in a configuration file that was never imported, or loaded into a context not used by `DispatcherServlet` for mapping/adapter resolution. In that case, editing the flow file path alone will not fix the problem.

Verify that the application actually instantiates `flowRegistry`, `flowExecutor`, `FlowHandlerMapping`, and `FlowHandlerAdapter` within a valid MVC configuration. With Spring Boot, **do not assume** SWF automatically registers all beans just because the dependency is present; configuration depends on the version and the application's integration setup.

## 5. Checking Actual URL, Context Path, and Servlet Mapping

The URL visible in the browser can differ from the **lookup path** received by `FlowHandlerMapping`.

Consider the path layers:

```text
https://example.test/app/registration?execution=<key>
                     └───┬───┘
                   context path /app

Path inside application: /registration
Execution continuation part: ?execution=<key>
```

If the deployment runs under `/app`, requesting `https://example.test/registration` may never reach the application. Conversely, if a form prepends `/app` twice, `/app/app/registration` may also fail to match the flow.

### URL Checklist

1. Copy the **exact actual URL** from the browser address bar or Network tab, including path, query string, and HTTP method.
2. Verify the application's **context path** and `DispatcherServlet`'s **servlet mapping**.
3. Verify any rewrites from reverse proxies and what path/query reaches the application.
4. Match the flow name resolved by `FlowUrlHandler` from the request against registered IDs.
5. Check case sensitivity, hyphens, underscores, trailing `/`, and URL encoding.
6. Distinguish the flow entry URL from the form submission URL continuing an execution.

**Examples of differences that can matter:**

| Received URL | Expected Flow ID in Example | What to Check |
|---|---|---|
| `/registration` | `registration` | Valid start path if mapping is configured accordingly |
| `/Registration` | Do not assume `registration` | Case sensitivity and lookup rules |
| `/registration/` | Depends on config | Is the trailing slash normalized? |
| `/register` | Possibly `register` | Does the actual URL match the ID? |
| `/registration/review` | Do not infer state automatically | Is a separate mapping published? |
| `/app/registration` | Possibly `registration` | Is `/app` the context path or part of the route? |
| `/registration?execution=...` | `registration` + execution key | Are the key and session valid? |

Exact behavior depends on Spring MVC/SWF version, `FlowUrlHandler`, path-matching rules, and deployment configuration. Do not force all of the URLs above into a fixed assumption without evidence from the system.

### What Role Does FlowUrlHandler Play?

`FlowHandlerMapping` works with a `FlowUrlHandler` (commonly `DefaultFlowUrlHandler`) to interpret URLs into flow IDs. The URL handler is also involved in generating launch and **execution continuation** URLs.

If an application customizes URLs—for instance, exposing `/journeys/registration` while the flow ID is `registration`—there must be a consistent rule in both directions:

- **Receiving requests:** `/journeys/registration` must resolve to flow ID `registration`.
- **Building continuation URLs:** the form's action must point back to the route that recognizes the current execution.

Fixing only one direction can make GET open the flow while POST `next` returns 404. When troubleshooting, inspect the **rendered form action URL**, not only the initial request URL.

## 6. Checking FlowHandlerMapping and HandlerMapping Order

Spring MVC can have multiple `HandlerMapping` beans: annotated controllers, static resources, and SWF's handler. `DispatcherServlet` evaluates them in configured order, where a **lower `order` value takes precedence**.

A minimal SWF-side configuration:

```xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry"/>
    <property name="order" value="0"/>
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor"/>
</bean>
```

Errors to check:

- `FlowHandlerAdapter` is present without `FlowHandlerMapping`: MVC has no mechanism to recognize URLs as flows.
- The mapping references a **different registry** than the one used to build the executor: mapping and executor may disagree on available flows.
- Mapping/adapter beans are created in a context outside `DispatcherServlet`'s request-handling configuration.
- Both a `@GetMapping("/registration")` controller and a flow own `/registration`: the controller mapping may win depending on order.
- A broad controller route or custom `HandlerMapping` shadows the flow endpoint.

If a request is handled by another controller, you may see a 200 or 404 response with **no flow execution ever started**. Observe which handler MVC actually selected, not just the response status.

### Avoiding URL Conflicts with Controllers

Example:

```java
@Controller
class RegistrationLandingController {
    @GetMapping("/registration")
    String index() {
        return "registration/landing";
    }
}
```

If the flow has ID `registration` and is also exposed at this URL, decide clearly whether the endpoint belongs to the **landing controller** or the **flow**. You can move the landing page to `/registration-info` and keep `/registration` as the flow entry point, or configure a different flow URL consistently.

## 7. Flow Definition Not Found vs. Execution Not Found

This is the most important diagnostic boundary.

### 7.1. Flow Definition Not Found

The registry has no definition matching the requested ID. Depending on the API call site or configuration, lookup may raise an exception like **`NoSuchFlowDefinitionException`** or fail handler resolution in MVC.

Questions to answer:

- What ID was actually requested?
- Does the registry contain that ID?
- Where is that ID's XML file loaded from?
- Is there a mismatch between parent flow, subflow, and the flow ID used in the URL?

**Do not touch session or execution key settings** when the core problem is that the registry lacks the flow definition.

### 7.2. Flow Execution Not Found or Cannot Be Restored

The definition may exist, yet the request sends a key referencing an execution that is no longer valid, such as:

```http
POST /registration?execution=<stale-or-invalid-key>
Content-Type: application/x-www-form-urlencoded

_eventId_next=&email=lan@example.test
```

This can occur because the session expired, the execution repository evicted the snapshot, the key was altered, the session cookie was lost, or the user resubmitted an old URL in a way the application does not support.

This belongs to **execution restoration**, not flow definition registration. Check:

- Are session/cookies preserved from GET to POST?
- Does the form use the **flow execution URL** generated by SWF?
- Does the application issue a new execution key after each step?
- How many snapshots/executions does the repository retain in history?
- Is there an expiration/redirect policy back to the start step?
- In a multi-node environment, is session sharing or sticky-session routing configured properly?

Do not silently start a brand-new flow to "rescue" a failed POST and quietly discard the user's input. If restarting is allowed, display a clear message and provide draft recovery if the business requirements call for it.

### 7.3. Wrong Subflow ID

A parent flow might contain:

```xml
<subflow-state id="verifyAddress" subflow="address-verification">
    <transition on="verified" to="review"/>
</subflow-state>
```

`address-verification` is the **subflow ID** resolved according to the application's registry rules. If the registry only has ID `addressVerification`, the error only appears upon entering the subflow, even though the parent flow already ran through several screens earlier.

How to verify:

1. Find `subflow="..."` in the **flow definition under inspection**.
2. Compare the subflow name against the registry.
3. Check the subflow's resource path.
4. After fixing the ID, verify the subflow's `input`/`output` contract and return transitions to the parent flow.

Do not confuse `id="verifyAddress"` on **`subflow-state`** with `subflow="address-verification"`: one is the state name in the parent flow, the other is the subflow identifier.

## 8. A Repeatable 7-Step Diagnostic Workflow

Use the same workflow from local to staging/production, prioritizing checks that quickly prove or disprove a hypothesis.

### Step 1: Identify the First Failing Request

Record the called URL, HTTP method, status, redirect `Location` (if any), and user action right before the failure. Separate **GET to start the flow** from **POST to continue the flow** into two distinct tests. Do not log full tokens, cookies, or execution keys to shared systems.

Example using `curl` to check a public entry point:

```bash
curl -i 'http://localhost:8080/my-app/registration'
```

`/my-app` is only an illustrative context path. If the flow requires authentication, the response may be a login redirect or 401/403 by policy; recognize that before calling it a routing error.

### Step 2: Confirm the Servlet Received the Request

Check `DispatcherServlet` mapping, context path, server/port, and reverse proxy. If the request never reaches the right application, changing `flowRegistry` will have no effect.

### Step 3: Confirm the Requested Flow ID

Check how `FlowUrlHandler` extracts the lookup path. Verify exact characters, case sensitivity, and URL prefixes; avoid assuming flow IDs derive automatically from directory names.

### Step 4: Confirm the Registry Actually Knows That ID

Review `flow-registry`, `flow-location`/`flow-location-pattern`, resource paths, and flow-loading logs. For applications where programmatic verification is helpful, you can use the following **API illustration** inside a properly wired test:

```java
@Autowired
FlowDefinitionRegistry flowRegistry;

@Test
void registrationFlowIsRegistered() {
    FlowDefinition definition =
            flowRegistry.getFlowDefinition("registration");

    assertNotNull(definition);
    assertEquals("registration", definition.getId());
}
```

Imports, API versions, test context, and how the registry is built depend on your project. What must be verified is that **the actual registry** used by MVC contains the ID `registration`, not a separate mock/test registry.

### Step 5: Confirm MVC Selects the Right FlowHandler

Even if the registry has the flow, `FlowHandlerMapping` must still be present and receive the request. Enable targeted logging or inspect the resolved handler in an integration test to confirm the request routes to SWF's handler.

If the request is claimed by another controller, resolve the URL/mapping conflict before diagnosing actions inside the flow.

### Step 6: If GET Succeeds but POST Fails, Check Execution

Extract the fresh action URL from the rendered HTML form; preserve session, cookies, and CSRF; submit a valid event name. Do not reuse execution keys copied from examples, other tests, or prior sessions.

### Step 7: Retry the Exact Action, Then Lock the Fix with Tests

After changing configuration, re-run the failing request **and** a complete happy path across multiple states. Write a regression test covering the URL, flow ID, and event that failed; also check neighboring controller URLs to ensure the fix introduced no new conflicts.

```mermaid
flowchart TD
    A["Observe failing request"] --> B{"Did entry GET reach DispatcherServlet?"}
    B -->|"No"| C["Fix context path / servlet mapping / proxy"]
    B -->|"Yes"| D{"Is Flow ID in registry?"}
    D -->|"No"| E["Fix ID / flow-location / resource path"]
    D -->|"Yes"| F{"Did MVC select FlowHandler?"}
    F -->|"No"| G["Fix mapping, context, or handler order"]
    F -->|"Yes"| H{"Resuming execution?"}
    H -->|"Yes"| I["Check key, session, form action"]
    H -->|"No"| J["Check executor, view, action"]
    I --> K["HTTP regression test"]
    J --> K
    C --> K
    E --> K
    G --> K
```

## 9. Using Logs and Observing the Right Layer

In development or test environments, you can temporarily raise log levels for these packages:

```properties
# Example logging configuration in a Spring Boot application.
logging.level.org.springframework.web.servlet=DEBUG
logging.level.org.springframework.webflow=DEBUG
```

When deeper detail is needed, you can temporarily use `TRACE` on a narrow logger related to mapping or execution; enable it only in environments with restricted access. **Do not enable raw full-request/response logging in production** if it risks exposing cookies, CSRF tokens, execution keys, form fields, or personal data.

Look for evidence by layer:

| Log Group | Useful Evidence |
|---|---|
| Servlet/MVC mapping | Path received by `DispatcherServlet`, which handler was selected |
| SWF registry / flow builder | Definition resource loaded, actual flow ID, parse errors |
| SWF execution | Whether the flow launched or resumed, which state/event was processed |
| View rendering | Whether the view name/template was found |
| Security filter | Request blocked due to authentication/authorization/CSRF |
| Proxy/server | URL rewrites, dropped query string, routed to wrong service/node |

If there is a stack trace, read **the exception type and deepest cause**. A 500 caused by a missing bean inside an action can happen after the flow has already been resolved properly; changing the flow ID will only waste time.

### Be Careful with Logs in Multi-Session Environments

Use an application-issued correlation ID/request ID to trace a request sequence, combined with timestamps and flow IDs. Log execution keys only in truncated or hashed form if strictly necessary and permitted by security policy. Do not use user email addresses as correlation IDs.

## 10. Testing to Catch Errors Before Deployment

There are at least three boundaries worth testing:

| Test Type | Verifies | Not Enough to Prove |
|---|---|---|
| Registry test | Flow ID has a valid definition | That MVC recognizes the URL |
| Flow execution test | State/event/transition, flow scope, subflow | Public URL, session, view rendering |
| HTTP integration test | GET/POST through MVC, handler, execution URL, security | Every internal branch and full browser behavior |

### 10.1. Registry Test

Start with an assertion that looks up the real ID as shown in Step 4. If using patterns, verify the IDs actually declared/registered rather than assuming filenames turn into the expected URLs.

This test catches wrong IDs and missing flow resources before opening a browser.

### 10.2. Flow Engine Test

With SWF's flow test support, you can start a flow by its provided ID/definition, fire the `next` event, and assert the resulting state. This is valuable for navigation logic, but **does not go through `DispatcherServlet`**. Such a test can PASS while the public endpoint still returns 404 due to a missing `FlowHandlerMapping`.

### 10.3. HTTP Testing Through Spring MVC

A test skeleton using `MockMvc` when the project has SWF and MVC configured in the web application context:

```java
@SpringBootTest
@AutoConfigureMockMvc
class RegistrationEntryIT {

    @Autowired
    MockMvc mvc;

    @Test
    void registrationUrlResolvesToFlow() throws Exception {
        MvcResult result = mvc.perform(get("/registration"))
                .andReturn();

        // Illustrative only; assert against the real view/redirect
        // and security contract in your project.
        assertThat(result.getResponse().getStatus())
                .isBetween(200, 399);

        // Verify the actual handler is an SWF handler
        // or verify the flow-specific view/form.
        assertThat(result.getHandler()).isNotNull();
    }
}
```

This example is a **guiding skeleton**, not a standalone runnable test class; you must add imports, dependencies, and appropriate Spring MVC/SWF configuration. Asserting that the handler is **not null** only proves some handler matched, not that it was a **FlowHandler**. A complete integration test should verify SWF's handler specifically or check flow-specific response content; likewise, do not treat every 302 as success if it is an unexpected redirect to a login page.

When testing JSP views with `MockMvc`, note that `MockMvc` may return a **forward to the JSP** without rendering the JSP into full HTML. To verify rendered HTML, use an appropriate servlet container test.

### 10.4. Testing GET → POST → Back

A server-level end-to-end scenario:

1. GET `/registration` with a test session and verify the flow starts properly.
2. Read the form action URL or execution key from the response.
3. POST to that URL, preserving session/cookies and CSRF token if required; send `_eventId_next` with valid fields.
4. Inspect the response and confirm transition to the new state, not merely HTTP 200.
5. Submit `_eventId_back`, confirming it returns to the previous state while preserving entered data.
6. Start a second flow in the same session, confirming data from the two executions does not overwrite each other.

In step 3, the form URL must come from the framework. When the execution repository issues a new snapshot key, the test must use the URL returned **by the new state**, rather than replaying an old key in a way the application does not allow.

### 10.5. Key Regression Cases

| ID | Scenario | Expectation to Prove |
|---|---|---|
| R01 | GET published flow URL | MVC selects the flow and renders/redirects per contract |
| R02 | GET unregistered flow ID | Does not accidentally match another flow; responds per contract |
| R03 | Change flow-location to wrong path (config test) | Registry test detects the failure |
| R04 | Controller shares the same URL as a flow | Test verifies which handler is chosen |
| R05 | POST form using valid execution key | Resumes flow without unintended new launch |
| R06 | POST with nonexistent/expired key | Displays error or redirects safely |
| R07 | POST missing CSRF | Blocked when security requires it |
| R08 | Transition into subflow with valid ID | Subflow starts and returns properly to parent flow |
| R09 | URL under deployment context path | Proxy/servlet resolves accurately |
| R10 | Two flow executions in the same session | No data leakage between executions |
| R11 | Static resource / neighboring controller URLs | Not mistakenly intercepted by flow mapping |

You do not need to repeat every case at every layer. Combinatorial state branches belong in flow tests; URLs, sessions, form actions, and security belong in HTTP tests.

## 11. Fixes That Easily Introduce More Bugs

### 11.1. Renaming the XML File Without Updating the Registry ID

Filename and flow ID can differ. Renaming only the file without updating `path` can prevent the definition from loading. Changing the ID without updating URLs/subflow references can break request matching. Each change must be cross-checked against every relationship.

### 11.2. Adding a Catch-All Controller Forwarding Every URL to a Flow

A catch-all controller easily shadows other routes, obscures mapping issues, and can trigger redirect loops. It is better to configure `FlowHandlerMapping` and `FlowUrlHandler` properly and separate MVC controller endpoints from flow endpoints cleanly.

### 11.3. Faking an Execution Key to Make POST "Work"

Never fabricate `execution=e1s1` and reuse it across sessions. Keys can be tied to repositories/sessions/snapshots and change per request. In tests, extract them from responses; when rendering forms, use the URL generated by SWF.

### 11.4. Silently Opening a New Flow When a Stale POST Fails

Doing so can silently wipe out all draft data the user entered. Handle timeouts or invalid execution keys according to an explicit contract: inform the user the session expired, route back safely, or restore persisted draft data if the system actually supports it.

### 11.5. Weakening Security Because POST Returned 403

A 403 caused by CSRF or authorization should not be solved by disabling filters across endpoints. Check tokens, sessions, permissions, and flow URLs before altering security policy.

### 11.6. Equating Every 404 with a Flow Engine Bug

If `DispatcherServlet` never received the request, no amount of fixing the flow definition will help. Verify each layer from server/proxy to Spring MVC before moving into registry/executor diagnostics.

## 12. Exercise: Diagnosing an Appointment Flow That Won't Open

Suppose a project intends to expose the **`appointment`** flow at `/appointment`, but the actual configuration is:

```xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
        id="appointments"
        path="/WEB-INF/flows/appointment/appointment.xml"/>
</webflow:flow-registry>
```

Meanwhile, the UI links to:

```html
<a href="/appointment">Book Appointment</a>
```

**Task 1 – Identify the root cause:** The registry has ID `appointments` (plural), whereas the URL is designed to resolve ID `appointment` (singular) under the assumed URL handler rules. Verify this using a registry test or mapping logs before making changes.

**Task 2 – Propose a fix:** If `/appointment` is the intended URL contract, change `id="appointments"` to `id="appointment"`. Keep `path` if the XML file path is already accurate, and check whether any other flow references the old ID.

**Task 3 – Verify with tests:** Write a registry test confirming ID `appointment` exists, add an HTTP test for GET `/appointment`, verify the request is handled by the right flow, and confirm advancing via the `next` event works.

**Task 4 – Introduce a second failure:** Once the first page opens, change the form to:

```html
<!-- Intentionally wrong: does not use the current execution URL -->
<form action="/appointment/review" method="post">
    <button name="_eventId_next">Continue</button>
</form>
```

Predict the impact: registering flow ID `appointment` **does not automatically register `/appointment/review`**. The request may fail to find a flow handler or be handled by another handler, depending on the application. Fix it by using the execution continuation URL provided by SWF.

**Task 5 – Introduce a subflow error:** Inside the `appointment` flow, reference `subflow="payment-check"` while the registry only has `paymentReview`. Observe why the initial steps succeed and the error only occurs when entering the subflow; fix the referenced ID to match the registry or register the subflow under the expected ID.

### Self-Check Questions

**1. If the flow XML is in the right folder but GET returns 404, what should you check first?** Check the actual URL, `DispatcherServlet`, `FlowHandlerMapping`, and the ID in the registry; the mere existence of the file does not prove valid mapping.

**2. Does `/appointment/review` automatically navigate to the `review` state?** No. States are managed by SWF through executions and events; public URLs are governed by mapping configuration.

**3. If GET succeeds but POST with an old `execution` fails, should you change the flow ID?** Not without evidence. Check the execution key, session, and repository first.

**4. Why can the same URL be handled by a controller instead of a flow?** Because multiple `HandlerMapping` beans exist and are evaluated in order; overlapping URLs make handler ownership ambiguous.

**5. Can every 403 be solved by changing `FlowHandlerMapping`?** No. A 403 usually stems from security policy; inspect authentication, authorization, and CSRF.

**6. What if the parent flow runs fine until entering a `subflow-state`, which then reports flow not found?** Check the subflow ID in the `subflow` attribute and verify it against the application's registry.

## 13. Troubleshooting Checklist for Flow Not Found

- [ ] Identify the first failing request: initial GET or continuation POST.
- [ ] Capture exact method, path, query, and status; redact sensitive tokens/cookies.
- [ ] Verify the request reaches `DispatcherServlet`.
- [ ] Confirm context path, servlet mapping, proxy rewrites, and slash/case handling.
- [ ] Check that `FlowUrlHandler` resolves the right flow ID.
- [ ] Verify the registry actually holds the flow ID and loads the right XML definition file.
- [ ] Verify `FlowHandlerMapping` and `FlowHandlerAdapter` live in a valid MVC context.
- [ ] Ensure no other controller or mapping unexpectedly claims the endpoint.
- [ ] Do not confuse flow ID with state ID, event ID, or execution key.
- [ ] If POST, confirm the action URL comes from SWF and session/key/CSRF are valid.
- [ ] If subflow, confirm the `subflow` attribute matches a registered subflow ID.
- [ ] If failing only in production, inspect the packaged artifact and actual deployment config.
- [ ] Have a registry test + HTTP test covering the failure path.
- [ ] After fixing, verify the flow progresses across steps without breaking other controllers.

**Takeaway:** "Flow not found" can mean **URL not recognized**, **flow definition missing from registry**, or **flow execution not found to resume**. All three are related yet require different fixes. Diagnosing sequentially from actual request → MVC mapping → flow ID/registry → executor/repository → state/event pinpoints the true cause and avoids unnecessary configuration changes.
