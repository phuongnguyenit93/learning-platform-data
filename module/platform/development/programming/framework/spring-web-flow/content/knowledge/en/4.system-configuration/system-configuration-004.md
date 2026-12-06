# Registering FlowDefinitionRegistry and the Base Directory

When building a **Spring Web Flow** application, writing an XML file containing `view-state`, `action-state`, `transition`, and `subflow-state` elements only defines the journey. For the application to actually **launch a flow from a URL**, resume it across multiple requests, or **call a subflow from a parent flow**, Spring Web Flow must be able to look up the corresponding definition. The component responsible for managing these definitions is **`FlowDefinitionRegistry`**.

In the **System Configuration** chapter, this topic focuses on how to **register the flow registry and configure the root directory** using `base-path`, while clarifying the differences between *flow ID*, *XML file path*, *URL path*, and *view name*. Understanding those boundaries prevents "flow not found" errors even when the XML file sits on disk, subflow lookup failures, or discrepancies when moving from development to real deployment.

## 1. What Role Does FlowDefinitionRegistry Play?

`FlowDefinitionRegistry` is the **registry of flow definitions** that Spring Web Flow looks up by ID. Each definition describes a journey with its own states, events, transitions, variables, and interaction rules.

For example, an e-commerce application might have three flows:

- `checkout`: order entry, confirmation, and completion.
- `addressVerification`: address verification, reusable from multiple parent flows.
- `registration`: multi-step account registration.

`FlowExecutor` uses the registry to retrieve a `FlowDefinition` when launching a flow by ID. When an execution enters a `subflow-state`, the infrastructure must also resolve the reference to the subflow definition.

```mermaid
flowchart TD
    R["HTTP request<br/>/checkout"] --> M["FlowHandlerMapping"]
    M --> A["FlowHandlerAdapter"]
    A --> X["FlowExecutor"]
    X --> REG["FlowDefinitionRegistry"]
    REG --> C["FlowDefinition: checkout"]
    REG --> V["FlowDefinition: addressVerification"]
    REG --> G["FlowDefinition: registration"]
    C --> E["checkout FlowExecution<br/>state + flowScope"]
    E -->|"subflow-state"| V
```

Specifically, **the registry holds definitions, not per-user data**. A `FlowExecution` is an individual run with an active state, `flowScope` data, and persistence/recovery governed by `FlowExecutionRepository` configuration.

| Concept | Responsibility | Example |
| --- | --- | --- |
| `FlowDefinitionRegistry` | Registers and looks up flow definitions | Finding the flow with ID `checkout` |
| `FlowDefinition` | Blueprint of states/events/transitions | XML describing the checkout process |
| `FlowExecutor` | Launches, resumes, and drives executions | Handling events `next`, `back` |
| `FlowExecutionRepository` | Stores, retrieves, and manages executions per configuration | Restoring a flow across requests/sessions |
| `FlowHandlerMapping` | Connects MVC requests to handlers for registered flows | Matching the flow launch URL |
| `FlowHandlerAdapter` | Bridges MVC handler and executor | Launching/resuming per HTTP request |

Do not confuse **flow registration** with **session storage**. Changing `base-path` helps the engine find definition files; it does not alter session lifetime, the number of retained executions, or snapshot strategies.

## 2. Four Easily Confused Names and Paths

Suppose a project has the file:

```text
src/main/webapp/WEB-INF/flows/checkout/checkout-flow.xml
```

When the registry registers ID `checkout`, the related values are:

| Value | Example | Purpose |
| --- | --- | --- |
| **Resource path** | `/WEB-INF/flows/checkout/checkout-flow.xml` | Location of the XML inside web application resources |
| **Registry base path** | `/WEB-INF/flows` | Root directory for resolving relative flow resources |
| **Flow ID** | `checkout` | Key for looking up the definition in the registry |
| **Flow URL** | `/checkout` in a common Spring MVC setup | HTTP entry point recognized by the handler mapping |
| **View name** | `checkout/form` | View name resolved to a template by a view resolver |

The relationship among them is not arbitrary string concatenation. `FlowHandlerMapping` and application configuration determine which URL maps to which flow ID. `ViewResolver` determines which JSP or Thymeleaf file corresponds to `view="checkout/form"`. `FlowDefinitionRegistry` is solely responsible for looking up **flow definitions** by registered ID and resource.

**The path `/WEB-INF/flows/...` is not a public URL for a browser to open the XML directly.** In a standard servlet application, resources under `WEB-INF` are not served directly to browsers; the engine reads them as internal resources.

## 3. How Should the Base Directory Structure Be Organized?

A common structure for a WAR-packaged web application:

```text
src/
└── main/
    └── webapp/
        └── WEB-INF/
            ├── flows/
            │   ├── checkout/
            │   │   └── checkout-flow.xml
            │   ├── address-verification/
            │   │   └── verify-flow.xml
            │   └── registration/
            │       └── registration-flow.xml
            └── views/
                ├── checkout/
                │   ├── form.jsp
                │   └── review.jsp
                └── address/
                    └── confirm.jsp
```

In this example:

- **Flows directory:** `/WEB-INF/flows`, containing XML definitions.
- **Views directory:** `/WEB-INF/views`, containing presentation templates; this is not where `FlowDefinitionRegistry` looks for definitions.
- **Filenames:** names like `checkout-flow.xml` or `verify-flow.xml` can be used. When registered explicitly, filenames are **not required** to match the flow ID.
- **Subfolders:** help group flows; they do not automatically become part of the ID if you specify an explicit `id`.

This directory is an **application resource base path**, not a "root disk folder" on the host machine. When deployed, the `base-path` must resolve through the appropriate resource loader; never couple it to an absolute path on a developer workstation.

### Why Group Flows Under One Directory?

When definitions reside in a clear location, registration, access review, testing, and change auditing become much easier. You can immediately see which subflows belong to which journey and keep navigation XML separate from JSPs, JavaScript, or service configuration.

However, **having a base path does not force every flow to live in a single physical directory**. Spring Web Flow can be configured to register resources by specific paths or matching patterns. What matters is that every required resource is actually registered in the registry used by `FlowExecutor`.

## 4. Registering FlowDefinitionRegistry in XML

In applications using XML configuration with **Spring Web Flow 2.x**, the `webflow-config` namespace provides the `<webflow:flow-registry>` element. Explicit configuration example:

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

    <webflow:flow-registry id="flowRegistry"
                           base-path="/WEB-INF/flows">
        <webflow:flow-location
            id="checkout"
            path="checkout/checkout-flow.xml" />

        <webflow:flow-location
            id="addressVerification"
            path="address-verification/verify-flow.xml" />

        <webflow:flow-location
            id="registration"
            path="registration/registration-flow.xml" />
    </webflow:flow-registry>

    <webflow:flow-executor id="flowExecutor"
                           flow-registry="flowRegistry" />
</beans>
```

In this example:

1. `id="flowRegistry"` sets the **Spring bean name** for the registry.
2. `base-path="/WEB-INF/flows"` specifies the **common root** for resolving relative `path` values.
3. `<webflow:flow-location>` registers each definition from an XML resource.
4. `id="checkout"` assigns the **flow ID** inside the registry, distinct from the registry bean name.
5. `flow-registry="flowRegistry"` on the executor connects the execution engine to the registered registry.

For those three flows, the resolved resource paths from the base path are:

```text
base-path: /WEB-INF/flows

checkout:
  checkout/checkout-flow.xml
  → /WEB-INF/flows/checkout/checkout-flow.xml

addressVerification:
  address-verification/verify-flow.xml
  → /WEB-INF/flows/address-verification/verify-flow.xml

registration:
  registration/registration-flow.xml
  → /WEB-INF/flows/registration/registration-flow.xml
```

**Version note:** this example follows the XML configuration style common in Spring Web Flow 2.x. Compatibility with Spring Framework, Spring MVC, XML namespaces, and Jakarta/Javax libraries depends on the exact dependency versions used in your project. Do not mix configuration snippets across different Spring generations without checking dependencies.

## 5. What Does `base-path` Actually Do?

The registry's `base-path` attribute **shortens and standardizes resource declarations**. Instead of repeating the full directory prefix for every file, you specify only the relative part:

```xml
<webflow:flow-registry id="flowRegistry"
                       base-path="/WEB-INF/flows">
    <webflow:flow-location
        id="checkout"
        path="checkout/checkout-flow.xml" />
</webflow:flow-registry>
```

Compare this with specifying the full resource path directly without a shared base path:

```xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
        id="checkout"
        path="/WEB-INF/flows/checkout/checkout-flow.xml" />
</webflow:flow-registry>
```

Both configurations express the same intent in a web application where the resource loader can find `/WEB-INF/flows/checkout/checkout-flow.xml`.

### Misconceptions to Avoid

- **Not an OS environment variable:** `base-path` here is a Web Flow resource setting, not `PATH`, the Java process working directory, or an API base URL.
- **Not a user-facing URL path:** `/WEB-INF/flows` is not used as a URL prefix to trigger flows.
- **Does not decide the flow ID on its own:** `base-path` chooses where to look for files, whereas `id` in an explicit registration determines how the flow is looked up.
- **Not a ViewResolver base path:** JSPs can live under `/WEB-INF/views` and be resolved via their own prefix/suffix.
- **Cannot fix an unpackaged resource:** if the XML is missing from the WAR or outside the runtime resource path, changing `base-path` alone will not make the file appear.

If you deploy as an executable JAR or put XML files on the classpath instead of under `webapp`, configure resource paths suited to **that packaging format**. Do not copy `/WEB-INF/flows` into an app without servlet webapp resources and assume it will work out of the box.

## 6. Explicit Registration with `flow-location`

`<webflow:flow-location>` is ideal when you want **stable, contract-defined identifiers**:

```xml
<webflow:flow-location id="checkout"
                       path="checkout/checkout-flow.xml" />
```

Advantages:

- You know the exact ID that `FlowExecutor` uses to launch the flow.
- Parent flows can reference `subflow="addressVerification"` without depending on how filenames are converted into IDs.
- Easier root-cause debugging when the registry is missing a resource or folders are reorganized.
- Easier maintenance for public flows or flows acting as navigation APIs for other modules.

For example, if you rename `checkout-flow.xml` to `order-checkout.xml`, you can keep `id="checkout"` and update only the `path` in the registry. Callers using ID `checkout` need no changes as long as the flow contract stays compatible.

### Flow IDs vs. State IDs and Bean Names

```text
Registry bean:          flowRegistry
Executor bean:          flowExecutor
Flow ID:                checkout
State ID in checkout:   enterDetails
Subflow ID:             addressVerification
State calling subflow:  verifyAddress
View name:              checkout/details
```

These identifiers operate at different layers of responsibility. `FlowExecutor` looks up flows by **Flow ID**; `to="enterDetails"` finds a **state inside the current flow**; `<subflow-state subflow="addressVerification">` resolves a **subflow definition**. Therefore, never substitute `enterDetails` for `checkout` in a URL or `verifyAddress` for `addressVerification` in the registry.

## 7. Pattern-Based Registration with `flow-location-pattern`

When a module contains many flows following a consistent naming convention, listing every file individually can become verbose. The Web Flow namespace supports `<webflow:flow-location-pattern>` to discover resources matching a pattern.

Example:

```xml
<webflow:flow-registry id="flowRegistry"
                       base-path="/WEB-INF/flows">
    <webflow:flow-location-pattern
        value="/**/*-flow.xml" />
</webflow:flow-registry>
```

The idea: every resource matching `*-flow.xml` under the base directory is considered for registration. In the example directory:

```text
/WEB-INF/flows/checkout/checkout-flow.xml
/WEB-INF/flows/address-verification/verify-flow.xml
/WEB-INF/flows/registration/registration-flow.xml
```

**Important check:** **IDs are derived from the path according to Web Flow's conventions**—do not assume the generated ID equals the filename, folder name, or whatever name your team intended. With different patterns and folder layouts, the resulting ID may differ from your guess. After configuring it, inspect the actual list of flow IDs from the registry and verify whether `checkout`, `addressVerification`, and `registration` exist; adjust folder conventions or use explicit declarations if stable IDs are required.

### When to Use Patterns vs. Explicit Declarations?

| Requirement | Explicit `flow-location` | `flow-location-pattern` |
| --- | --- | --- |
| Few flows, IDs must be crystal clear | Very well suited | May be unnecessarily indirect |
| Move/rename files while keeping IDs | Easy to control | Must verify impact on ID derivation |
| Many flows with uniform naming conventions | Verbose if listed one by one | Convenient |
| Auditing which flows are public/registered | Listed explicitly | Must constrain pattern to avoid unintended files |
| Diagnosing duplicate IDs | Easy to spot in config | Must inspect derived IDs |
| Testing subflow lookups | Easy to assert ID | Must assert the IDs generated by the registry |

When mixing patterns and explicit declarations in the same registry, make sure they do not accidentally register **the same ID** or **the same file twice** with conflicting contracts. Avoid overly broad patterns that sweep in sample XMLs, drafts, or non-flow resources.

## 8. Interaction with FlowExecutor and Spring MVC

Registering `FlowDefinitionRegistry` alone is not enough for HTTP requests to enter a flow. In a Spring MVC-integrated application, configure the connecting components:

```xml
<!-- These beans live in the WebApplicationContext
     actually used by DispatcherServlet. -->

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <property name="order" value="0" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
```

A typical HTTP processing sequence:

```mermaid
sequenceDiagram
    participant Browser
    participant MVC as DispatcherServlet
    participant Mapping as FlowHandlerMapping
    participant Adapter as FlowHandlerAdapter
    participant Executor as FlowExecutor
    participant Registry as FlowDefinitionRegistry
    Browser->>MVC: GET /checkout
    MVC->>Mapping: Select handler
    Mapping->>Registry: Look up Flow ID checkout
    Registry-->>Mapping: FlowDefinition
    MVC->>Adapter: Handle flow request
    Adapter->>Executor: Launch execution
    Executor->>Registry: Get checkout definition
    Executor-->>Adapter: State/render result
    Adapter-->>Browser: HTTP response
```

The `/checkout` URL example applies only when the application's handler mapping actually maps that path to Flow ID `checkout`. If the same URL is also handled by a `@Controller`, `HandlerMapping` precedence can route requests to the other handler.

**Required wiring:** the mapping must reference the right registry; the adapter must reference the right executor; the executor must use the right registry. An application can contain multiple beans of the same type or multiple application contexts, so verify **which set of beans** `DispatcherServlet` sees.

### How Does ViewResolver Fit In?

Once the engine finds and runs a flow, a `view-state` such as:

```xml
<view-state id="enterDetails" view="checkout/details" />
```

must resolve to an actual view. That belongs to the view-creation/`ViewResolver` infrastructure (typically via `MvcViewFactoryCreator` in an MVC setup), **not to `FlowDefinitionRegistry`**.

A perfectly configured registry can still produce rendering errors if the view name is wrong or the JSP/Thymeleaf template is missing. Therefore, testing "flow lookup" and "view rendering" should be two distinct assertions.

## 9. Parent Flow Calling a Subflow: Why Registry IDs Matter So Much

Suppose `checkout` has a state:

```xml
<subflow-state id="verifyAddress" subflow="addressVerification">
    <input name="address"
           value="flowScope.checkoutForm.shippingAddress" />
    <transition on="verified" to="reviewOrder" />
    <transition on="rejected" to="editAddress" />
</subflow-state>
```

Here:

1. `verifyAddress` is the state ID inside the parent flow.
2. `subflow="addressVerification"` references **the subflow's Flow ID**.
3. The registry must know a definition with that matching ID, such as:

```xml
<webflow:flow-location id="addressVerification"
                       path="address-verification/verify-flow.xml" />
```

4. Input `address` is mapped from the parent flow's scope into the subflow's input contract.
5. When the subflow ends with end-state/outcome `verified` or `rejected`, the parent flow takes the corresponding transition.

Forgetting to register the subflow causes the call to fail resolution even though `checkout`'s XML and `to="verifyAddress"` are completely valid. When using patterns, the derived ID must match the configured reference; never assume `subflow="addressVerification"` works just because `verify-flow.xml` exists on disk.

### Declaring Inputs Inside the Subflow

```xml
<input name="address"
       type="java.lang.String"
       required="true" />
```

The registry's job is to locate **the subflow definition**, whereas validating the `address` input happens during subflow startup and input mapping. Do not change `base-path` to fix missing/invalid input errors: those two error categories sit at completely different boundaries.

## 10. FlowBuilderServices and Supporting Components

In extended setups, a registry can be configured to use a `flow-builder-services` bundle when constructing flows:

```xml
<webflow:flow-builder-services id="flowBuilderServices" />

<webflow:flow-registry id="flowRegistry"
                       base-path="/WEB-INF/flows"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location id="checkout"
                           path="checkout/checkout-flow.xml" />
</webflow:flow-registry>
```

`flow-builder-services` is a central place to configure services used during flow building, such as expression evaluation, conversion/binding, and view creation according to what your Web Flow version supports.

For example, when integrating with MVC, a project can plug in `MvcViewFactoryCreator` and `ViewResolver`s for JSP/Thymeleaf, or customize a conversion service for forms. These settings **do not change the meaning of `base-path`**; they affect how flows operate once definitions are built.

Because APIs and XML namespaces differ across Spring versions, add specific attributes only after confirming the bean types, properties, and dependencies supported by your project's version. A Spring Core/MVC `ConversionService` does not automatically share the same interface as the Spring Binding conversion service used by some Web Flow versions.

## 11. Testing FlowDefinitionRegistry Right at Startup

Because registry setup is **foundational configuration**, tests should run early upon Spring context initialization, before running extensive navigation or HTTP tests.

### 11.1. Asserting Registered IDs

JUnit 5 example with Spring TestContext demonstrating lookup via the `FlowDefinitionRegistry` interface:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.test.context.junit.jupiter.SpringExtension;
import org.springframework.webflow.definition.FlowDefinition;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;

@ExtendWith(SpringExtension.class)
@ContextConfiguration(locations = "classpath:/spring/webflow-config.xml")
class FlowRegistryIntegrationTest {

    @Autowired
    private FlowDefinitionRegistry flowRegistry;

    @Test
    void requiredFlowsCanBeResolved() {
        FlowDefinition checkout =
            flowRegistry.getFlowDefinition("checkout");
        FlowDefinition address =
            flowRegistry.getFlowDefinition("addressVerification");

        assertNotNull(checkout);
        assertNotNull(address);
        assertEquals("checkout", checkout.getId());
        assertEquals("addressVerification", address.getId());
    }
}
```

This example assumes **an application with the appropriate Spring Test context and sample resources**. Adjust the `classpath:/spring/webflow-config.xml` path, application context components, and dependencies to match your project. In projects using `/WEB-INF/flows`, a plain test context without a `ServletContext` may not resolve resources the same way as the web runtime; in that case, use a web test context or arrange test resources with matching resolution semantics.

### 11.2. Checking the Flow ID List When Using Patterns

If the registry uses `flow-location-pattern`, inspect the actual registered IDs rather than assuming them:

```java
String[] registeredIds = flowRegistry.getFlowDefinitionIds();

assertTrue(java.util.Arrays.asList(registeredIds)
    .contains("checkout"));
assertTrue(java.util.Arrays.asList(registeredIds)
    .contains("addressVerification"));
```

At the same time, you can assert that unintended IDs—such as experimental flows or drafts—do not appear. If the registry API in your version differs from this snippet, check the actual interface rather than guessing method names.

### 11.3. Testing Launch and Subflow Calls

Resolving the definition only verifies the registry; next, flow execution tests should:

1. Launch the `checkout` flow by ID.
2. Send an event to enter `verifyAddress`.
3. Confirm the engine invokes `addressVerification` and passes the input.
4. Simulate the subflow ending with `verified` and `rejected`.
5. Verify the parent flow transitions to `reviewOrder` or `editAddress` as expected.

This test catches issues that `getFlowDefinition("checkout")` cannot detect, such as wrong subflow references, missing required inputs, or outcomes lacking transitions.

## 12. Common Base Directory and Registration Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Registry bean creation fails | Invalid config XML, namespace, or resource path | Check schema, base path, and actual files in the artifact |
| Flow file exists locally but cannot be found at runtime | File not packaged into WAR/JAR, or different resource loader | Inspect built artifact structure and resource location |
| `getFlowDefinition("checkout")` not found | Registered ID differs from `checkout` or flow not registered | Check `flow-location` and actual ID list |
| Pattern config misses some flows | Pattern does not match filename/location | Test pattern against real folder tree, verify IDs |
| Pattern picks up unwanted flows | Pattern is too broad | Narrow folder/pattern and assert the ID list |
| Two resources produce duplicate IDs | Duplicate `id` config or ID derivation collision | Rename ID/path or declare explicitly |
| `GET /checkout` hits a regular controller | Another handler mapping claims the URL | Check `FlowHandlerMapping` and `order` precedence |
| `GET /checkout` fails to launch flow | Adapter/executor/registry wired incorrectly | Inspect beans in the `WebApplicationContext` |
| Parent flow runs, but subflow call fails | `subflow` ID missing from registry | Look up the subflow ID independently |
| Correct state reached, but view does not render | Missing view resolver or template | Check `MvcViewFactoryCreator`, view name, and template file |
| Fails only after deployment | Absolute path, packaging, case sensitivity, or different servlet context | Verify resources in the actual target runtime |

### Quick Diagnostic Order

```text
1. Does the Spring context create the flowRegistry bean?
2. Which Flow IDs are currently in the registry?
3. Does the expected ID map to an actual XML resource?
4. Does FlowExecutor use that exact registry?
5. Are FlowHandlerMapping/Adapter present in the DispatcherServlet context?
6. If calling a subflow: does the registry have the subflow definition and are inputs valid?
7. If the flow runs but the page errors: do ViewResolver and templates work?
```

Do not start by editing controllers or business expressions when `FlowDefinitionRegistry` does not even hold the expected flow ID yet. Conversely, when `getFlowDefinition(...)` succeeds but a `view-state` fails to render, changing `base-path` will usually not solve the real issue.

## 13. Operations, Security, and Deployment Notes

**Resource packaging:** Flow XML files must exist inside the runtime-accessible artifact. For WARs, `/WEB-INF/flows` is a convenient location. For JARs or classpath resources, choose resource paths compatible with that packaging mechanism. Test in an environment close to production, not just in your IDE.

**Access control:** The registry makes definitions discoverable by lookup; it **does not authenticate users or decide who may run a flow**. URL protection, flow/state access rules, and data permissions must be configured in Spring Security and in services/flows as needed.

**Prevent accidental registration:** `flow-location-pattern` should not scan sample XMLs, drafts, or flows that must not be exposed. Having a flow in the registry does not necessarily expose it at a URL, yet overly broad automatic registration makes configuration harder to reason about.

**Do not store sensitive data in definitions:** XML files primarily hold flow structure, expressions, and bean names. API passwords, secret keys, or private user details must never be hardcoded in flow resources. Runtime data should have clear scope lifetimes and be protected by appropriate session/repository policies.

**Scalability:** Many requests can share the same `FlowDefinition`, while each user journey has its own `FlowExecution`. Avoid designing action beans that hold single-user state in mutable singleton fields; place per-user data in the flow model/scope or an appropriate persistence layer.

## 14. Practice Lab: Registering and Verifying a Registry

Create a small application with three XML files:

```text
/WEB-INF/flows/
  checkout/checkout-flow.xml
  address-verification/verify-flow.xml
  registration/registration-flow.xml
```

Perform these steps:

1. Register `flowRegistry` with `base-path="/WEB-INF/flows"` and three `flow-location` entries with IDs `checkout`, `addressVerification`, and `registration`.
2. Create `flowExecutor` referencing `flowRegistry`.
3. For Spring MVC, declare `FlowHandlerMapping` and `FlowHandlerAdapter` pointing to the matching registry and executor.
4. Write an integration test asserting all three IDs resolve successfully from the registry.
5. Have the `checkout` flow invoke `addressVerification` via `subflow-state`; test both the `verified` and `rejected` paths.
6. Rename `verify-flow.xml`, keep ID `addressVerification`, update `path`, and confirm callers still use the same ID.
7. Try switching to `flow-location-pattern`; record the actual generated IDs and verify compatibility with the `subflow` reference.
8. Intentionally configure a wrong resource path to observe the registry build error; restore the config and verify tests pass again.
9. Launch `checkout` over HTTP and distinguish mapping errors from view resolution errors.
10. Package the application and verify the XML files are present inside the artifact and found by the resource loader.

Success criteria: **the registry contains the exact required flow IDs**, XML definitions are found under the base directory, `FlowExecutor` launches flows, and the parent flow invokes the subflow via a stable ID. Testing both the happy path and configuration errors makes the system much easier to maintain as the number of flows grows.

In Spring Web Flow, `FlowDefinitionRegistry` bridges **definition resources** and **flow identifiers used by the engine**. The `base-path` attribute defines the resource root; `flow-location` or `flow-location-pattern` determines how definitions are registered; `FlowExecutor` and Spring MVC components bring those definitions into live web journeys. With clear IDs, paths, registry wiring, and resource packaging, flows and subflows can be reused, tested, and deployed consistently.
