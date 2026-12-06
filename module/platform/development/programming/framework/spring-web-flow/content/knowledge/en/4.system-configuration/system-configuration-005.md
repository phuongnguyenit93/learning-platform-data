# Registering Flows by Resource, Path Pattern, and Explicit Identifier in Spring Web Flow

An application built with **Spring Web Flow (SWF)** can contain many journeys: account registration, appointment booking, checkout, and profile updates. Each journey is described by a flow definition, typically written in an XML file. However, **putting an XML file into the project is not enough** for Spring MVC to run a flow. The application must **register** those definitions, associate them with **flow IDs**, and connect the registry to `FlowExecutor` and the HTTP layer.

In the **System Configuration** chapter of the **SPRING_WEB_FLOW** module, this lesson focuses on three ways to manage flow definitions: **registering individual XML resources**, **registering via path patterns**, and **assigning explicit flow identifiers**. These decisions directly affect how browsers access a journey, how parent flows invoke subflows, how misconfigured files are detected, and how tests are written. Once the registry is configured properly, you have a stable foundation for developing states, events, transitions, form binding, validation, scopes, sessions, and flow recovery.

> The XML examples below illustrate configuration using the `spring-webflow-config` namespace of **Spring Web Flow 2.x**. Compatibility among Spring Framework, the Servlet API (`javax`/`jakarta`), and Web Flow versions must be verified in your actual project. Do not treat a Web Flow 2.x configuration snippet as proof that it runs verbatim on every Spring Boot version.

## 1. What Does Registering a Flow Mean?

Suppose a project contains the following files:

~~~text
src/main/webapp/
└── WEB-INF/
    └── flows/
        ├── registration/
        │   └── registration.xml
        ├── booking/
        │   └── booking.xml
        ├── checkout/
        │   └── checkout.xml
        └── shared/
            └── address-check.xml
~~~

These files are only **definition resources**. The application must tell Spring Web Flow which files can be built into flows and **which ID is used to call each flow**.

Distinguish the following concepts:

| Concept | Example | Responsibility |
|---|---|---|
| XML resource | `/WEB-INF/flows/booking/booking.xml` | Holds the states, events, transitions, and configuration inside the flow |
| Flow ID | `booking` | Logical name used to look up the flow definition |
| `FlowDefinitionRegistry` | Bean `flowRegistry` | Stores and finds flow definitions by ID |
| `FlowExecutor` | Bean `flowExecutor` | Starts, resumes, and terminates flow executions |
| Entry URL | `/booking` | HTTP path configured to resolve to the flow |
| Execution key | `execution=<opaque-key>` | Reference to a specific execution/snapshot |

For example, `booking.xml` can be registered under flow ID `booking`, and the browser issues `GET /booking` to start it. However, the filename, ID, and URL **are not automatically identical in every configuration**. The registry determines the ID, while `FlowHandlerMapping` and `FlowUrlHandler` determine how URLs are interpreted.

~~~mermaid
flowchart TD
    R1["registration.xml"] --> REG["FlowDefinitionRegistry"]
    R2["booking.xml"] --> REG
    R3["checkout.xml"] --> REG
    REG --> EX["FlowExecutor"]
    H["GET /booking"] --> MAP["Spring MVC FlowHandlerMapping"]
    MAP --> ADAPTER["FlowHandlerAdapter"]
    ADAPTER --> EX
    EX --> FLOW["Flow definition booking"]
    FLOW --> STATE["Current state and transitions"]
    STATE --> VIEW["Render view / redirect"]
~~~

**The registry stores flow definitions; it is not where individual users' drafts live.** When a user opens two browser tabs and starts two independent `booking` journeys, both share the same flow definition yet can have **two separate flow executions and two separate `flowScope` instances**.

## 2. Three Registration Strategies and When to Choose Each

| Strategy | Main Configuration | When Is It Appropriate? | What to Verify |
|---|---|---|---|
| Explicit resource | `<webflow:flow-location .../>` | Few flows, stable URL/API contracts, need exact control | Is the file loaded and is the ID right? |
| Path pattern | `<webflow:flow-location-pattern .../>` | Many flows following the same file/folder convention | Which files does the pattern match, and what IDs are generated? |
| Explicit identifier | `id` attribute on `flow-location` | Want logical names decoupled from filenames | Do URLs and subflow references use the right ID? |

**Resource-based registration** and **explicit identifiers** are not mutually exclusive: you commonly use `flow-location` with both `id` and `path`. Conversely, pattern scanning reduces configuration lines, but demands strict file-organization discipline and registry tests.

Practical selection rules:

1. Start with **explicit** registration if you have only a few critical flows and require strict URL control.
2. Use a **pattern** when the project already has naming conventions, uniform folder structure, and tests verifying the discovered flow set.
3. Assign an **explicit ID** to flows with public URL contracts or long-lived subflow references from other flows, avoiding unintended ID changes when reorganizing files.

## 3. Minimal XML Configuration: flow-registry and flow-executor

The example below uses Spring Beans and the Spring Web Flow namespace:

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

    <!-- 1. Register each flow's definition. -->
    <webflow:flow-registry id="flowRegistry">
        <webflow:flow-location
            id="registration"
            path="/WEB-INF/flows/registration/registration.xml"/>
        <webflow:flow-location
            id="booking"
            path="/WEB-INF/flows/booking/booking.xml"/>
        <webflow:flow-location
            id="checkout"
            path="/WEB-INF/flows/checkout/checkout.xml"/>
    </webflow:flow-registry>

    <!-- 2. Executor needs the registry to look up definitions. -->
    <webflow:flow-executor
        id="flowExecutor"
        flow-registry="flowRegistry"/>

</beans>
~~~

In this configuration:

- `id="flowRegistry"` on `<flow-registry>` is the **Spring bean name** of the registry.
- `id="booking"` on `<flow-location>` is the **identifier of a flow** inside the registry; it is not a Spring bean name.
- `path="/WEB-INF/flows/booking/booking.xml"` is the **XML resource path** within the configured web application context.
- `flow-registry="flowRegistry"` on the executor is a **reference to the registry bean**, not a reference to a flow with ID `flowRegistry`.

Because both attributes are named `id` in different scopes, confusion is common. One registry can hold many flow IDs, and one executor can manage many executions of those flows.

### 3.1. Checking the Actual Resource Location

The `/WEB-INF/flows/...xml` path applies when the application packages those files as **web application resources** accessible to the context's resource loader. With other layouts and packaging (for example classpath resources in a JAR), use the appropriate resource location and verify runtime loading.

For example, if the project places XML files under `src/main/resources/flows`, do not keep `/WEB-INF/flows` just because the example above uses it. Depending on the resource loader and version, you can use a classpath path, but you must verify how `flow-location` in your running version resolves that resource.

**Never treat a filesystem path on a developer machine as a production path** without checking the packaged artifact. A file existing in the source tree does not prove the servlet container or classpath can see it at runtime.

### 3.2. Why Use a Registry Even for a Single Flow?

The registry cleanly separates **finding definitions** from **executing definitions**. When you later add `address-check` as a subflow or add `checkout`, you can expand the registered flows without turning a controller into an `if/else` lookup table for XML files.

In addition, the registry gives you a single place to verify automatically: how many IDs exist, which files are referenced, and whether any definitions are missing.

## 4. Registering a Flow by Specific Resource

Suppose a specialized checkout flow lives under an obscure filename:

~~~text
/WEB-INF/flows/checkout/secure-checkout-v2.xml
~~~

You can choose a stable flow ID:

~~~xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
        id="checkout"
        path="/WEB-INF/flows/checkout/secure-checkout-v2.xml"/>
</webflow:flow-registry>
~~~

Users and other flows can continue referencing flow ID `checkout` per the application contract. If the file is internally renamed to `checkout-main.xml`, you only need to update `path` (provided its contents and dependencies remain valid); the logical name `checkout` does not need to change.

**Advantages of explicit declaration:**

- Easy to see every flow ID and its corresponding resource during configuration reviews.
- Full control over IDs independent of file locations.
- Does not accidentally register experimental XML files sitting in a directory tree.
- Easy to write registry tests and maintain URL compatibility during refactoring.
- Well suited for business-critical flows or flows invoked by other flows.

**Disadvantage:** adding a new flow requires editing the registration configuration. If a project has hundreds of flows following a clear convention, explicit declarations can become verbose and harder to maintain.

### 4.1. Do Not Confuse Resource Paths with Public URLs

The path:

~~~text
/WEB-INF/flows/checkout/secure-checkout-v2.xml
~~~

is not a URL that a form should POST to. Typically, `WEB-INF` is not served as a public browser resource. When the registry contains ID `checkout` and MVC mapping is configured properly, the entry point can be:

~~~text
GET /checkout
~~~

Subsequent requests use the **flow execution URL** generated by SWF. Never put XML resource paths directly into an HTML `<form action>`.

## 5. Registering by Path Pattern

When many flows follow a naming convention, the Web Flow namespace supports `flow-location-pattern` to discover files matching a pattern.

Suppose files are organized like this:

~~~text
/WEB-INF/flows/
├── registration/
│   └── registration-flow.xml
├── booking/
│   └── booking-flow.xml
├── checkout/
│   └── checkout-flow.xml
└── shared/
    └── common-config.xml
~~~

We only want files ending in `-flow.xml`, excluding `common-config.xml`. Example configuration:

~~~xml
<webflow:flow-registry id="flowRegistry"
                       base-path="/WEB-INF/flows">
    <webflow:flow-location-pattern
        value="/**/*-flow.xml"/>
</webflow:flow-registry>
~~~

Here:

- `base-path` specifies the **base location for resource scanning** in this registry configuration.
- `value` is a **resource path pattern**, not a `@RequestMapping` route wildcard.
- `**` traverses nested directory levels according to the underlying path pattern matcher.
- The `-flow.xml` suffix is a **project-chosen naming convention**, not a mandatory extension required by Spring Web Flow.

**Note:** how each discovered resource's **flow ID** is derived depends on the flow registry builder's rules, its path relative to `base-path`, and your actual setup. Do not jump to the conclusion that `booking-flow.xml` definitely receives ID `booking` or `booking-flow` without checking. Use registry tests or appropriate logs to confirm the actual registered IDs before building URLs and subflow references around them.

### 5.1. What Risks Come from Overly Broad Patterns?

This pattern may scan more than intended:

~~~xml
<webflow:flow-location-pattern value="/**/*.xml"/>
~~~

If the scanned tree contains test XMLs, metadata, fragments, or configurations that are not flow definitions, trying to build them all as flows can cause build/parsing errors or register unintended flows.

Even if every file is a flow, scanning too broadly can cause **internal** flows to be registered under IDs that URL handlers unexpectedly expose. Registering a flow **does not grant business authorization by itself**, yet unintended registration is a configuration risk worth minimizing.

Best practices:

1. Dedicate a separate folder for registerable flow XMLs.
2. Adopt a clear naming convention like `*-flow.xml` if it suits the project.
3. Keep test fixtures or non-flow XML fragments out of the scan area.
4. Verify the list of IDs after registration.
5. Audit URL handling and security policies for flows launchable over HTTP.

### 5.2. Patterns Across Nested Directories

If two groups contain similarly named files:

~~~text
/WEB-INF/flows/customer/details-flow.xml
/WEB-INF/flows/admin/details-flow.xml
~~~

you must know how the registry generates flow IDs. If the ID mechanism maps both resources to the same ID, you risk **identifier collisions**, registration failures, or unexpected behavior. Do not guess by renaming files at random before verifying the exact derivation rule.

Options:

- Assign explicit IDs via `flow-location` for sensitive flows.
- Adjust directory layout or naming conventions so derived IDs stay distinct under the registry rules.
- Split scan scopes or registries by application structure when needed.
- Add tests asserting **no duplicate IDs** and verifying the expected set of flows.

## 6. Explicit Identifiers: Contracts More Stable Than Filenames

A flow's logical name can appear in many places:

- URLs interpreted by `FlowHandlerMapping` and `FlowUrlHandler`.
- The `subflow` attribute inside `subflow-state`.
- Code or configuration generating links to the flow.
- Assertions in integration and flow tests.
- Internal documentation linking to the journey.

Therefore, changing a flow ID can be a **breaking contract change** even though it only modifies a short string in configuration XML.

For example, to establish a short, stable ID:

~~~xml
<webflow:flow-location
    id="address-check"
    path="/WEB-INF/flows/shared/address-validation-flow.xml"/>
~~~

Parent flow calling the subflow:

~~~xml
<subflow-state id="verifyAddress" subflow="address-check">
    <input name="address" value="draft.address"/>
    <transition on="verified" to="review"/>
    <transition on="rejected" to="editAddress"/>
</subflow-state>
~~~

Distinguish:

- `id="verifyAddress"`: **state name inside the parent flow**.
- `subflow="address-check"`: **flow ID used by the registry to look up the subflow**.
- `address-validation-flow.xml`: **XML filename**, not the state name.
- `verified`/`rejected`: **events that the subflow can return** per its contract.

**There is no need to change `subflow="address-check"`** just because the file moves directories, as long as the registry still maps that ID to the new resource.

### 6.1. When Is Path-Derived ID Generation Acceptable?

When a project enforces a long-term convention, registers all flows by pattern, catches accidental ID changes with registry tests, and has no critical public/subflow links tied to generated names, path-derived IDs can save configuration effort.

Still, for flows already referenced by users or other flows, an explicit ID makes directory restructuring far safer. **Renaming a file** no longer forces **changing a URL**.

## 7. Connecting the Registry to Spring MVC

Registering flow definitions does not mean HTTP requests can reach them yet. In a Spring MVC application, configure the corresponding components:

~~~xml
<!-- After creating flowRegistry and flowExecutor... -->
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry"/>
    <property name="order" value="0"/>
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor"/>
</bean>
~~~

Division of responsibilities:

| Component | Question It Answers |
|---|---|
| `FlowDefinitionRegistry` | "Does flow ID `booking` exist?" |
| `FlowHandlerMapping` | "Does this request URL correspond to a registered flow?" |
| `FlowHandlerAdapter` | "How does Spring MVC hand off the request to the executor?" |
| `FlowExecutor` | "Which execution should launch or resume, and what are the next state and events?" |

Example sequence:

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant MVC as DispatcherServlet
    participant MAP as FlowHandlerMapping
    participant EX as FlowExecutor
    participant REG as FlowRegistry

    C->>MVC: GET /booking
    MVC->>MAP: Find handler
    MAP->>REG: Check resolved flow ID
    REG-->>MAP: booking definition exists
    MAP-->>MVC: FlowHandler booking
    MVC->>EX: Launch via FlowHandlerAdapter
    EX->>REG: Fetch booking definition
    REG-->>EX: Flow definition
    EX-->>C: Render initial state and execution URL
~~~

This diagram is conceptual; the exact point at which the registry is queried is an implementation detail. What stays constant is that **URL mapping** and **flow execution** belong to separate components.

### 7.1. HandlerMapping Order and URL Conflicts

Spring MVC might have a controller with `@GetMapping("/booking")` alongside flow ID `booking`. When both exist, two handlers compete for the same URL. The outcome depends on `HandlerMapping` order and matching rules—Spring does not magically assume "GET goes to controller, POST goes to flow."

Separate routes clearly:

~~~text
GET /booking             -> Spring Web Flow entry point
GET /booking-information -> Overview page served by an MVC controller
POST /api/bookings       -> Separate REST API
~~~

If your application uses custom path mapping, the URLs will differ; the example above simply illustrates **avoiding overlapping responsibilities**.

### 7.2. Context Path and Servlet Mapping

A browser request:

~~~text
https://example.test/shop/booking
~~~

may consist of context path `/shop` and lookup path `/booking`. If `DispatcherServlet` is mapped under a prefix or a reverse proxy rewrites URLs, the path segment `FlowUrlHandler` uses to extract the flow ID can change.

**Do not alter the flow ID just because there is a context path prefix.** Inspect the actual mapping first. URLs in proxy logs, URLs seen by the servlet, and the resolved flow ID do not necessarily share the exact same shape.

## 8. How Does FlowUrlHandler Relate to Identifiers?

`FlowHandlerMapping` collaborates with SWF's URL-handling strategy—typically `DefaultFlowUrlHandler`—to extract the **flow ID** from a request. This component also builds flow-entry URLs and execution-continuation URLs.

Suppose the registry holds ID `booking`, yet the product wants to publish:

~~~text
/journeys/booking
~~~

Simply renaming `booking.xml` to `journeys-booking.xml` will **not automatically create the new URL**. You must update routing/URL handling consistently so that:

1. Incoming URLs resolve to flow ID `booking`.
2. Continuation URLs generated by SWF still point to an endpoint recognized by the mapping.
3. Query parameters/execution keys survive redirects and proxies.
4. HTTP tests both launch the flow and POST to subsequent steps cleanly.

If **only inbound URL parsing** is customized while form actions still emit old paths, users may reach step 1 and then fail when clicking `next`.

### Do Not Confuse Flow IDs with Execution Keys

Example:

~~~text
/booking?execution=<opaque-key>
~~~

- The path portion identifies the flow ID according to the active URL handler.
- The `execution` parameter (or equivalent mechanism) locates a **specific active execution**.
- Events such as `next` and `back` are submitted according to form/HTTP conventions.

Never put execution keys into `flow-location` `id` attributes; the registry holds shared definitions, not a new ID per request.

## 9. Combining flow-location and flow-location-pattern

A common requirement arises:

- Scan standard flows under `/WEB-INF/flows/public`.
- Explicitly register an exceptional flow with a custom contract ID.
- Exclude XML fragments or test fixtures from the registry.

By design, a registry can combine registration mechanisms supported by your namespace/version. However, if **the same file is both explicitly declared and matched by a pattern**, there is a risk of double registration or flow ID collision.

Example with **non-overlapping scopes**:

~~~text
/WEB-INF/flows/
├── standard/
│   ├── contact-flow.xml
│   └── order-flow.xml
└── special/
    └── secure-checkout.xml
~~~

Illustrative configuration:

~~~xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location-pattern
        value="/WEB-INF/flows/standard/*-flow.xml"/>

    <webflow:flow-location
        id="checkout"
        path="/WEB-INF/flows/special/secure-checkout.xml"/>
</webflow:flow-registry>
~~~

In this example, the pattern matches only the two files in `standard`, while the explicit declaration targets `special`. **After applying it**, inspect the actual list of flow IDs; never rely on differing filenames alone as proof that IDs will not collide.

If the project uses `base-path`, verify how `value` is resolved relative to `base-path` in your schema/version rather than mixing relative and absolute paths arbitrarily.

## 10. Organizing Flow XMLs by Module and Path

Three common project layouts:

### 10.1. All Flows Under WEB-INF

~~~text
src/main/webapp/WEB-INF/flows/
    registration/registration.xml
    booking/booking.xml
    checkout/checkout.xml
~~~

Well suited for WAR applications using the servlet web resource loader, especially when traditional Spring MVC setups already reference `/WEB-INF/flows`.

### 10.2. Flows Under Classpath Resources

~~~text
src/main/resources/flows/
    registration.xml
    booking.xml
~~~

Suitable for classpath-packaged architectures, provided your version and resource loader allow the registry to load them as configured. Verify the post-build classpath path—never include `src/main/resources` in runtime resource URLs.

### 10.3. Each Module Contributes a Group of Flows

~~~text
application-web/
    src/main/webapp/WEB-INF/flows/
application-feature-booking/
    src/main/resources/flows/booking/
application-feature-registration/
    src/main/resources/flows/registration/
~~~

Each module can carry its own resources or config. What must be aligned across modules is:

- Which flows belong to the registry used by MVC/`FlowExecutor`.
- Naming conventions for IDs so features do not collide.
- How resources are loaded once modules are packaged.
- Subflow reference contracts across modules.
- Tests covering actual packaged artifacts.

Do not assume a pattern on `/WEB-INF/flows` can scan resources buried inside every dependency JAR. Those are **two different resource roots** with context-dependent lookup rules.

## 11. Common Errors and How to Diagnose Them

### 11.1. XML File Exists, Yet the Flow Is Not Found

**Symptom:** `GET` on the entry URL returns 404 or logs report an unknown flow ID.

**Check:**

- Is `FlowHandlerMapping` registered in the Spring MVC context?
- What flow ID does the URL handler extract from the request?
- Does the registry contain that ID?
- Was the XML resource included in the deployment and loaded without error?
- If using a pattern, does it actually match the file path?

Do not just check `File.exists()` in the source tree and conclude the problem is in MVC.

### 11.2. Other Flows Open, Yet a Newly Added Flow Does Not

Most likely the registry is wired properly, while the new file fails to match the pattern, sits outside `base-path`, or was registered under a different ID. Start from **the ID recognized by the registry** and **the resource actually loaded by the builder**.

### 11.3. Wrong Flow ID After Renaming a Folder or File

When IDs are derived from resource paths, renaming a file or changing its relative location can alter the ID. Existing URLs or `subflow="..."` attributes will stop matching.

To prevent regressions, assign explicit IDs to critical contracts and write regression tests asserting those IDs.

### 11.4. Two Flows Produce Duplicate IDs

This can happen when a pattern matches two files with similar names/conventions, or an explicit declaration reuses an auto-derived ID. Inspect the configuration and ID derivation rules; never assume one flow will quietly "win" without side effects.

### 11.5. XML Parse Error or Missing Spring Bean When Building the Flow

If the resource is found yet its XML namespace/schema is wrong, a referenced Spring bean is missing, or an expression is invalid, the error occurs **after resource lookup succeeds**. Read the root cause in the logs to pinpoint whether it is a parser/builder failure or a missing dependency.

### 11.6. Entry GET Works, Subsequent POST Fails

This usually points to an **execution key**, session, or form action URL issue—not a registry ID issue.

Check:

1. Does the form use the `flowExecutionUrl` provided by SWF rather than a hardcoded URL?
2. Is the execution key still valid and tied to the right session?
3. Does the request send the expected event name, such as `_eventId_next`?
4. Does any reverse proxy preserve both the path and the query string?
5. Is Security/CSRF blocking the request before it reaches the flow?

### 11.7. Subflow Not Found During Transition

The parent flow may be registered and run through several steps before failing at `<subflow-state>`. Compare the `subflow` attribute with the flow IDs in the registry. **Do not confuse the `subflow-state` ID with the subflow's flow ID.**

### 11.8. Pattern Scans Non-Flow XMLs

Tighten your globs and separate directories. A shared configuration file should never accidentally become a public flow definition. If you need flow inheritance or auxiliary resources, use the appropriate mechanism for model/parent resources instead of scanning all XMLs.

## 12. Testing the Registry: Verifying IDs Actually Exist

Identifier issues are ideal targets for **automated tests**, as they can be caught before opening a browser.

Example test using Spring Test against the application's real registry:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;

// Load the actual configuration that creates your project's flowRegistry.
@SpringJUnitConfig(locations = "classpath:/spring/flow-config.xml")
class FlowRegistryConfigurationTest {

    @Autowired
    private FlowDefinitionRegistry flowRegistry;

    @Test
    void importantFlowIdsAreRegistered() {
        assertTrue(flowRegistry.containsFlowDefinition("registration"));
        assertTrue(flowRegistry.containsFlowDefinition("booking"));
        assertTrue(flowRegistry.containsFlowDefinition("checkout"));
    }

    @Test
    void bookingFlowIdHasExpectedIdentity() {
        assertEquals(
            "booking",
            flowRegistry.getFlowDefinition("booking").getId()
        );
    }
}
~~~

This example assumes a **compatible JUnit Jupiter / Spring Test setup** with the Spring config file on the classpath at the specified location. If your application loads `/WEB-INF/flows` requiring a `ServletContext`, the test context must configure a web application context; a plain `@SpringJUnitConfig` alone may not suffice.

**When using patterns**, extend the test to assert *the exact expected list of flow IDs* rather than checking just one ID. If your version's registry API exposes all registered IDs, compare them against the expected set.

Illustrative list assertion:

~~~java
// Run only when your version's FlowDefinitionRegistry
// provides getFlowDefinitionIds().
assertThat(flowRegistry.getFlowDefinitionIds())
    .contains("registration", "booking", "checkout")
    .doesNotContain("test-flow", "common-config");
~~~

This snippet uses AssertJ syntax for illustration; add the matching import and dependency if you use it. As the project grows intentionally, tailor assertions to the contract rather than freezing an immutable ID list unnecessarily.

### 12.1. What Does a Flow Execution Test Verify?

A flow execution test that loads XML and calls `startFlow()` and `signalEvent("next")` proves the definition is executable and transitions work inside the test harness.

However, if the test loads XML directly via `getResource(...)`, it **does not necessarily prove** that `FlowHandlerMapping` in runtime can open `/booking`. Registry and HTTP mapping require separate tests.

### 12.2. What Does an HTTP Integration Test Verify?

A Spring MVC integration test can:

1. `GET` the flow entry URL.
2. Verify the handler, view, or redirect matches the expected flow.
3. Extract the flow execution URL rendered by the page.
4. `POST` the `next` event with the session and CSRF token if required.
5. Assert both the new state and updated data, not merely the HTTP status.
6. Test an invalid URL or unregistered flow ID to confirm the expected response.
7. Test adjacent controller routes to confirm flow mapping does not hijack them.

**Never hardcode keys** like `execution=e1s1`; keys are issued dynamically by the active repository/snapshot strategy.

## 13. A Test Matrix for the Three Strategies

| ID | Scenario | Expected Result |
|---|---|---|
| R01 | `flow-location` has valid ID and path | Registry resolves the definition via that ID |
| R02 | XML file is renamed while keeping old path | Build/registry test catches the missing resource |
| R03 | ID stays fixed while path is updated to new file | ID contract remains stable |
| R04 | Pattern matches newly added flow | Flow is registered under the verified expected ID |
| R05 | Pattern ignores XML fragment | Fragment is not registered as a flow |
| R06 | Two files produce duplicate IDs | Test/config detects the collision instead of relying on ambiguity |
| R07 | Parent flow invokes valid subflow ID | Subflow is found and transitions back to parent |
| R08 | Parent flow uses invalid subflow ID | Test catches the subflow lookup failure |
| R09 | `GET` entry URL of registered flow | MVC selects the flow handler and starts the flow |
| R10 | `GET` non-flow URL | Flow mapping does not intercept it mistakenly |
| R11 | `POST` with valid continuation URL/key | SWF resumes the right execution |
| R12 | Context path or servlet prefix changes | URL handler still resolves paths per deployment |
| R13 | Missing CSRF or authorization | Request is blocked according to security policy |
| R14 | Packaged deployment layout changes | Registry still reads resources in the target runtime |

Adapt this matrix to your number of flows and application risk profile. Pattern-based registration typically needs more tests around **scanned resources and derived IDs** than explicit configuration.

## 14. Security, Lifecycle, and Scalability

Flow registration is a configuration step, not an authorization control. Even if an `admin-review` flow is recognized from a URL by the registry, unauthorized users must still be blocked at the security or service layer.

### 14.1. Protect Operations, Not Just URLs

- Apply authentication and authorization appropriately at endpoints, states/actions, and business logic.
- Enforce CSRF checks on state-changing requests per application policy.
- Bind only allowed fields on each `view-state`.
- Validate data and re-verify permissions when services persist changes.
- Avoid placing sensitive details in URLs, error messages, or uncontrolled logs.

### 14.2. Scopes and Sessions Are Not Solved by the Registry

`FlowDefinitionRegistry` does not store each user's `draft`. At runtime, each execution manages its scopes through SWF's lifecycle. Use `flowScope` or `conversationScope` appropriately; avoid a single `sessionScope.currentDraft` shared across tabs if the application permits multiple independent forms.

### 14.3. More Flows Does Not Mean Unbounded Executions

The registry may hold many flow definitions, while each user can start multiple **flow executions**. Session/repository limits, snapshot history, memory bounds, and timeouts must be designed separately. Never try to tune execution limits by changing how many flows a pattern registers.

### 14.4. Multi-Node Deployments and Version Rollouts

A deployment may change flow IDs or XML files between application versions. Users holding active executions may fail to resume on a node running a different definition. Plan compatible rollout strategies, session routing, and clean handling for unrecoverable executions.

**Do not silently start a fresh flow and discard old data** whenever a key expires. If draft persistence exists, notify users and recover according to an explicit design.

## 15. Exercise: Registering a Booking System with a Subflow

Suppose you have three requirements:

- `appointment`: main appointment-booking journey.
- `address-check`: address-validation subflow.
- `cancel-request`: cancellation request journey, openable from its own page.

File layout:

~~~text
/WEB-INF/flows/
├── appointment/
│   └── appointment-flow.xml
├── shared/
│   └── address-validation-flow.xml
└── cancellation/
    └── cancel-request-flow.xml
~~~

**Part A — Explicit Declaration**

1. Create a registry with `flow-location id="appointment"` pointing to `appointment-flow.xml`.
2. Register the subflow with `id="address-check"`, pointing to `address-validation-flow.xml`.
3. Register `cancel-request` using its corresponding path.
4. Wire the registry to the executor and configure `FlowHandlerMapping`/`FlowHandlerAdapter`.
5. Write tests asserting all three IDs resolve properly regardless of filename.

**Part B — Pattern Scanning**

1. Create a dedicated directory holding files following `*-flow.xml`.
2. Declare a `flow-location-pattern` scoped strictly to that directory.
3. Inspect which IDs the registry actually generates; **record the results before changing URLs or subflow references**.
4. Place a `common-config.xml` file in the directory tree to verify the pattern avoids registering it by mistake.
5. If derived IDs do not fit the application's contract, switch critical flows to explicit IDs or adopt a tested convention.

**Part C — Deliberate Fault Injection**

1. Change the `path` of `address-check` to a nonexistent location.
2. Observe the registry/build or execution test error; restore the valid file.
3. Change `subflow="address-check"` to an invalid ID and note which state reports the failure.
4. Add a `@GetMapping("/appointment")` controller on the same URL and inspect which handler wins.
5. Test `POST` `next` using the SWF-generated execution URL; do not hardcode keys.

### Review Questions

**1. How do `flow-location` and `flow-location-pattern` differ?** One explicitly identifies a resource; the other discovers resources by pattern, usually following a file/folder convention.

**2. Is `id="flowRegistry"` a flow ID?** No. That is the registry bean name; each `flow-location` can have its own flow ID.

**3. Why doesn't `appointment-flow.xml` guarantee the ID will be `appointment` when using a pattern?** Because IDs depend on the registry's ID derivation strategy and directory structure; you must verify the actual IDs.

**4. Can you rename an XML file without changing the flow URL?** Yes, as long as you preserve the ID and URL handler setup while updating the resource path.

**5. Once ID `appointment` is registered, is `/appointment/review` automatically generated as a URL?** No. `review` is an execution state; public URLs and execution continuation are governed by MVC/SWF URL handling.

**6. Why is a passing `startFlow()` test insufficient?** It may load XML directly without verifying the production registry, URL mapping, session, execution keys, or HTTP view rendering.

**7. When a parent flow calls a subflow with the wrong ID, should you fix the state ID or the `subflow` attribute?** Check `subflow` and the registry; the parent's state ID is a separate concept.

## 16. Registry Configuration Handoff Checklist

- [ ] Identified exactly which flows need to be registered.
- [ ] Every XML resource loads from a path present in the packaged runtime artifact.
- [ ] Flow IDs for public journeys and key subflows are explicitly defined.
- [ ] If using patterns, filename conventions and `base-path` are documented consistently.
- [ ] Patterns do not accidentally scan fixtures, fragments, or non-flow configs.
- [ ] No duplicate IDs or unintended overlap between patterns and explicit declarations.
- [ ] `FlowExecutor` uses the intended `FlowDefinitionRegistry`.
- [ ] `FlowHandlerMapping` and `FlowHandlerAdapter` are loaded in the right Spring MVC context.
- [ ] Controllers, REST routes, and flows do not compete unintentionally for the same URLs.
- [ ] Parent flows reference the exact registered IDs of subflows.
- [ ] Forms and redirects use the flow execution URL rather than XML resource paths.
- [ ] Context path, servlet mapping, proxy behavior, and execution keys have been tested over HTTP.
- [ ] Security, CSRF, authorization, and binder whitelists are properly applied.
- [ ] Both registry tests and flow/HTTP integration tests exist for primary paths.
- [ ] Changes to filenames, IDs, or directory layout are treated as contract changes with regression tests.

**Key takeaway:** `FlowDefinitionRegistry` defines **which flow definitions exist and what IDs they carry**; `flow-location` and `flow-location-pattern` are two resource registration mechanisms; explicit `id` attributes keep logical contracts stable when files move. From there, `FlowHandlerMapping`, `FlowHandlerAdapter`, and `FlowExecutor` bring those definitions into live HTTP journeys with their own states, events, data, and executions. Checking the boundaries from resource to registry to URL helps prevent many hard-to-diagnose configuration bugs.
