# View Errors, Faces Resources, and `ViewResolver` Configuration

## 1. Objectives and Scope

The flow reaches state `enterDetails`, yet the user gets a 404. A Faces page displays the form, yet the Ajax button does not respond. An MVC controller resolves a template cleanly, while the same view name fails inside Web Flow. These symptoms can originate at different boundaries even though all are loosely described as "UI errors".

In **SPRING_WEB_FLOW**, you must trace the path from request to flow, from state to view, and from HTML to additional browser-loaded assets. Fixing the right boundary preserves coordination via states, events, transitions, and subflows instead of scattering extra navigation logic into controllers to hide the failure.

After this lesson, you will be able to:

- Distinguish state selection errors, view resolution errors, template rendering errors, and resource loading errors.
- Recognize the difference between flow-relative view paths and logical view names resolved through MVC `ViewResolver`s.
- Wire a `ViewResolver` properly into flow-builder configuration, checking ordering and context scope.
- Inspect Faces integration, resource handlers, and JavaScript/CSS assets.
- Gather minimal evidence, apply targeted fixes, and verify both initial and follow-up requests.

Examples reference Spring Web Flow 3.0.x, Spring Framework 6, and Jakarta Faces 4. Apply the Faces sections only if your application actually uses Faces; an MVC app with JSP or another template engine does not need Faces added to fix view errors. Configuration snippets are practical examples, not configurations tested against one specific project during authoring.

## 2. Separate Four Error Categories Before Making Fixes

| Boundary | Question | Clues to Look For |
|---|---|---|
| Routing and execution | Did the request reach the right flow and execution? | Wrong handler, flow/execution not found, redirect back to start |
| View selection and resolution | Which view does the state ask for, and what resolves it? | Wrong logical name, wrong prefix/suffix, unsuitable view factory |
| Template rendering | Template was found, yet can it render the UI? | Parse errors, missing includes, EL, model, or renderer bugs |
| Client resource loading | HTML loaded, yet do scripts/CSS load and run? | 404 on assets, HTML returned instead of JS, console errors, or CSP |

A 404 on a page request and a 404 on a JavaScript file are not the same error. Nor does an exception on a Facelets model property mean `ViewResolver` failed to locate the template.

```mermaid
flowchart TD
    A[Request starts or resumes flow] --> B{Right handler and execution?}
    B -->|No| C[Check URL, mapping, session, and key]
    B -->|Yes| D{Right state and view ID?}
    D -->|No| E[Check event, transition, and view expression]
    D -->|Yes| F{Template resolved?}
    F -->|No| G[Check view factory, resolver, and paths]
    F -->|Yes| H{Rendered cleanly?}
    H -->|No| I[Check template, EL, model, and runtime]
    H -->|Yes| J{Assets load and run?}
    J -->|No| K[Check resource handler, proxy, and filters]
    J -->|Yes| L[Check postback, Ajax, and view state]
```

State names and view names can differ. When diagnosing, record both rather than writing "stuck at details step". For subflows, also identify the active flow; views belonging to a child flow do not necessarily sit next to the parent flow's XML.

## 3. Gather Minimal Evidence

Before editing configuration, record one concrete failing occurrence:

```text
Request correlation ID: req-view-17
Action: launch registration flow then click next
Flow ID: registration
Active state: enterDetails
Requested View ID: registration/details
Expected technology: JSP via MVC ViewResolver
Page request: GET /learning/spring/registration?execution=...
Page response: HTTP 500
Related cause: forward path to JSP does not exist
Failing sub-resource: none observed yet
```

This is an application-collected diagnostic template, not a default Spring Web Flow log format. Redact execution keys in shared reports if not needed.

Useful evidence includes actual URL, status, redirect chain, content type, selected handler, active flow/state, view ID, and cause chain. For Faces or Ajax, include the first failing asset request and browser console output.

Read exceptions down to the first meaningful cause, then compare with configuration. Never grab a random snippet off the internet and paste a fix meant for a different stack version or view technology.

## 4. Three Commonly Confused Path Spaces

### 4.1. Flow-Relative Views

Suppose a flow lives at:

```text
/WEB-INF/flows/registration/registration-flow.xml
```

With the default flow-resource MVC view mechanism, views are resolved relative to the flow's directory; `MvcViewFactoryCreator`'s default suffix is `.jsp`. Example to check:

```xml
<view-state id="enterDetails" view="details.jsp"/>
```

Expected template under this packaging:

```text
/WEB-INF/flows/registration/details.jsp
```

Do not assume a resolver bean with prefix `/WEB-INF/views/` automatically applies to this path. `MvcViewFactoryCreator` supports both its default convention and delegating to MVC resolvers; see [MvcViewFactoryCreator 3.0.0 Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/mvc/builder/MvcViewFactoryCreator.html).

### 4.2. Logical View Names via MVC Resolver

If the application intentionally configures a resolver with:

```text
prefix = /WEB-INF/views/
suffix = .jsp
```

then the logical name:

```text
registration/details
```

maps under that sample config to:

```text
/WEB-INF/views/registration/details.jsp
```

Two common errors when using suffix-appending resolvers:

| Value Passed to Resolver | Likely Resolved Path | Problem |
|---|---|---|
| `registration/details.jsp` | `/WEB-INF/views/registration/details.jsp.jsp` | Double suffix |
| `/WEB-INF/views/registration/details` | `/WEB-INF/views//WEB-INF/views/registration/details.jsp` | Duplicate prefix |

This table illustrates sample resolver concatenation; not every resolver or template engine behaves identically. Identify which resolver actually received the view ID.

### 4.3. Faces View IDs and Resource URLs

In a properly integrated Faces environment, a `view-state` can target Facelets:

```xml
<view-state id="enterDetails" view="details.xhtml"/>
```

A `.xhtml` filename does not automatically turn on the Faces lifecycle. If the flow is still built with an unsuitable MVC/JSP view factory, changing the suffix to `.xhtml` is not enough to render Faces components.

Moreover, a flow page URL and a Faces asset URL are two distinct request types. Template `details.xhtml` is not a JavaScript asset served by a resource handler, and a resource URL is not a logical view name fed to a JSP resolver.

## 5. Wiring the MVC Resolver into the Right Flow Builder Config

### 5.1. Symptom: Controller Works, Flow Fails

A `@Controller` can use a resolver discovered by `DispatcherServlet`, while Web Flow's registry uses a different `FlowBuilderServices`. Thus, "a resolver bean exists in the application context" does not prove the flow was built with that resolver.

Chain to verify:

```text
Flow registry used by executor
  → FlowBuilderServices of that registry
  → MvcViewFactoryCreator
  → Actual list of ViewResolvers
  → Selected view and rendered resource
```

Pay special attention when multiple registries, multiple servlet contexts, or profiles exist. A similarly named bean in another context may not serve the failing request.

### 5.2. Explicit Wiring Example for JSP

The snippet below illustrates flow building and JSP resolution. It assumes web handlers, servlet container, and JSP runtime are configured in the rest of the application.

```xml
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xsi:schemaLocation="
         http://www.springframework.org/schema/beans
         https://www.springframework.org/schema/beans/spring-beans.xsd
         http://www.springframework.org/schema/webflow-config
         https://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd">

    <bean id="flowJspResolver"
          class="org.springframework.web.servlet.view.InternalResourceViewResolver">
        <property name="prefix" value="/WEB-INF/views/"/>
        <property name="suffix" value=".jsp"/>
        <property name="order" value="2147483647"/>
    </bean>

    <bean id="mvcViewFactoryCreator"
          class="org.springframework.webflow.mvc.builder.MvcViewFactoryCreator">
        <property name="viewResolvers">
            <list>
                <ref bean="flowJspResolver"/>
            </list>
        </property>
    </bean>

    <webflow:flow-builder-services id="mvcFlowBuilderServices"
        view-factory-creator="mvcViewFactoryCreator"/>

    <webflow:flow-registry id="mvcFlowRegistry"
        flow-builder-services="mvcFlowBuilderServices">
        <webflow:flow-location id="registration"
            path="/WEB-INF/flows/registration/registration-flow.xml"/>
    </webflow:flow-registry>

    <webflow:flow-executor id="flowExecutor"
        flow-registry="mvcFlowRegistry"/>
</beans>
```

In this example flow, use a logical name matching the resolver:

```xml
<view-state id="enterDetails" view="registration/details"/>
```

`viewResolvers` is a list. When multiple resolvers exist, declare them in desired delegation order; do not assume an XML-injected list automatically re-sorts itself the way `DispatcherServlet` auto-detection does. Method signature and list order rules are described in [MvcViewFactoryCreator.setViewResolvers](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/mvc/builder/MvcViewFactoryCreator.html).

Resolver wiring only settles the view-resolution boundary. If the JSP is absent from the artifact, the JSP engine is missing, or the template contains tag/EL bugs, fix those issues once the right view is selected.

## 6. Resolver Order, Scope, and Context

### 6.1. Put Broad Catch-All Resolvers Last

A resolver returning `null` yields to the next resolver. However, `InternalResourceViewResolver` typically returns a view object without verifying whether the JSP file actually exists, so it must sit last in the chain. See [Spring Framework 6.0 InternalResourceViewResolver Javadoc](https://docs.spring.io/spring-framework/docs/6.0.0/javadoc-api/org/springframework/web/servlet/view/InternalResourceViewResolver.html).

Failure example:

```text
1. JSP resolver accepts every view name
2. Resolver for HTML templates

View name: reports/summary
JSP resolver returns a view forwarding to a missing JSP.
The HTML resolver behind it never gets a chance.
```

The fix should define which technology owns which views, order resolvers accordingly, and restrict view name patterns where supported. Do not simply lower every resolver's `order` to the same number.

Never use `resolveViewName != null` as proof a file exists. For JSPs, render/forward inside a real servlet environment to confirm the final output.

### 6.2. Right Prefix, Wrong Forward

If a view name matches a request-handling URL without an appropriate resource mapping, forwarding can loop back into the handler and trigger an infinite loop or circular view path error. Log the actual forward target path rather than looking only at the logical view name.

Paths under `/WEB-INF` protect internal templates. Typing `/WEB-INF/...` directly in the browser and receiving 404 does not prove the template cannot render via server-side dispatch.

### 6.3. Parent/Child Contexts and Profiles

Check these points against the application's actual runtime context:

- Is the resolver bean in a context visible to the flow configuration?
- Are there multiple `FlowBuilderServices` and registries; which registry does the executor use?
- Do deployment profiles alter prefixes, template locations, or view factory beans?
- Is Java/XML configuration loaded twice or creating two competing adapters?

Never assume a config file was loaded just because it exists on disk. Verify via startup logs, runtime bean inspection, or integration tests.

## 7. Issues Specific to Faces Integration

### 7.1. Roles That Must Align

In a Faces/Web Flow setup, verify each role instead of tweaking suffixes blindly:

| Role | What to Confirm |
|---|---|
| Faces runtime | Compatible API and implementation are initialized |
| Flow building | Uses a Faces-aware view factory builder service |
| Request lifecycle | `FacesContext` is created for flow requests and released properly |
| Web adapter | Handles flows and Ajax through Faces integration |
| Resource handling | JavaScript/CSS requests route to Faces `ResourceHandler` |

`FlowFacesContextLifecycleListener` creates the context for flow requests and releases it afterward; it is not a JSP resolver. See [FlowFacesContextLifecycleListener Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/faces/webflow/FlowFacesContextLifecycleListener.html).

If you hit a missing `FacesContext` error, inspect the real request path and lifecycle listener wiring. Never work around it by caching `FacesContext` in a singleton or sharing one context across requests.

### 7.2. XML Configuration Snippet to Cross-Check

The excerpt below targets the Faces branch, assuming `faces`, `webflow`, and `beans` namespaces are declared. Use it to audit an existing Faces configuration; do not drop these beans straight into the MVC/JSP example from Section 5 and let them compete over the same flow.

```xml
<faces:flow-builder-services id="facesFlowBuilderServices"/>

<webflow:flow-registry id="facesFlowRegistry"
    flow-builder-services="facesFlowBuilderServices">
    <webflow:flow-location id="registration"
        path="/WEB-INF/flows/registration/registration-flow.xml"/>
</webflow:flow-registry>

<bean id="facesContextListener"
      class="org.springframework.faces.webflow.FlowFacesContextLifecycleListener"/>

<webflow:flow-executor id="facesFlowExecutor"
    flow-registry="facesFlowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="facesContextListener"/>
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<faces:resources/>

<bean class="org.springframework.faces.webflow.JsfFlowHandlerAdapter">
    <property name="flowExecutor" ref="facesFlowExecutor"/>
</bean>
```

In Spring Web Flow's reference XML configuration, `JsfFlowHandlerAdapter` serves the Faces branch and `faces:resources` wires resource serving. `FacesServlet` initialization still follows your deployment model. See [Spring Web Flow 3.x: JSF Integration](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/).

When using Java config with `AbstractFacesFlowConfiguration`, the base class already registers the bean for Faces resource handling. Confirm that configuration actually loads before adding duplicate mappings. See [AbstractFacesFlowConfiguration Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/faces/config/AbstractFacesFlowConfiguration.html).

### 7.3. Version and Namespace Mismatches

When migrating legacy stacks to Jakarta, check API, implementation, servlet container, tag namespaces, and component libraries together. A JAR still referencing `javax.faces` on a `jakarta.faces` stack can trigger class-loading errors before any template renders.

Never add duplicate API JARs just to silence a missing-class error without checking the dependency graph. Know which artifacts the container provides and which the application packages.

If a page outputs raw unevaluated EL expressions or unrendered component tags, verify the view passed through the right rendering engine, namespaces match the runtime, and the file is not being served as static content.

## 8. Diagnosing Faces Resources

### 8.1. Start from the Rendered URL

Open browser Network tools and grab the script/CSS URL from HTML or outgoing requests. Trace:

```text
Public URL in browser
  → reverse proxy, context path
  → servlet mapping
  → Spring HandlerMapping or resource pipeline
  → JsfResourceRequestHandler
  → Faces ResourceHandler
  → asset in webapp or JAR
```

`JsfResourceRequestHandler` delegates to Faces `ResourceHandler` to serve webapp and classpath assets; see [JsfResourceRequestHandler Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/faces/webflow/JsfResourceRequestHandler.html).

Never guess URLs and hardcode library names, suffixes, or version parameters. Runtime-generated URLs depend on servlet mappings and context paths.

### 8.2. Check Library Names and Packaging Locations

Example Facelets snippet referencing an app resource:

```xml
<h:outputScript library="platform" name="booking.js" target="body"/>
```

Expected packaging layouts:

```text
In webapp:
  /resources/platform/booking.js

In library JAR:
  /META-INF/resources/platform/booking.js
```

The tag must appear on a Faces page with proper namespaces and `h:head`/`h:body` structure matching the target location. `library` and `name` resolve the `Resource` and generate its URL; see [Jakarta Faces 4.0 VDL h:outputScript](https://jakarta.ee/specifications/faces/4.0/vdldoc/h/outputScript.html).

If an asset belongs to a component library, verify the runtime JAR actually ships it. A file present in the source tree or a test-scoped dependency does not prove it exists in the deployed artifact.

### 8.3. Classify by Response

| Asset Request Outcome | Possibilities to Check | Decisive Evidence |
|---|---|---|
| 404 | Mapping or resource missing | Selected handler, resource name/library, and artifact contents |
| 302/303 to login | Security filter blocked resource | Redirect chain and access rules for required asset URLs |
| 200 with `text/html` | Returned login/error page or fallback | First bytes of response body and final URL |
| 403 | Access policy or proxy block | Filter/proxy logs by correlation ID |
| 500 | Resource handler/runtime initialization error | Server-side cause chain |
| 200 with JS, won't run | JavaScript error, CSP, or load order | Browser console and response headers |
| 304 | Browser used conditional cache | Verify cached version and content match |

Errors like `Unexpected token '<'` when loading a script usually mean the body starts with HTML, though still open the response to confirm. Never tweak MIME types to mark an HTML error page as JavaScript.

If assets must load before login, permit only the exact asset URL prefix your app uses. Never open the entire application path just to let one script load.

### 8.4. Proxies and Context Paths

An app running at root in local dev yet under `/learning` in deployment generates different URLs. Hardcoding `/resources/...` drops the context path or misses the expected servlet mapping.

Compare generated URLs before and after the proxy, checking scheme, host, path prefix, and query parameters. Only adjust forwarded headers or rewrites once you know which layer generated or altered the URL; do not change proxy and templates at the same time by trial and error.

## 9. Distinguish Missing Templates from Model and Scope Errors

If the template was found yet rendering fails complaining about a missing property, check:

- Do the variable name in the flow and the expression in the template match?
- Was the variable created before entering the view?
- Do getters/setters and types match the expression/component?
- Was a `viewScope` variable destroyed upon leaving a state when `flowScope` was needed across steps?
- Is a subflow view mistakenly assuming it sees all variables in the parent flow's `flowScope`?

Example:

```xml
<var name="registrationForm" class="example.RegistrationForm"/>
```

Illustrative template:

```xml
<h:inputText value="#{registrationForm.email}"/>
```

This declaration must sit in a flow with the matching model class exposing a readable `email` property. If the template uses `#{form.email}` while no `form` variable exists, adding another JSP resolver will never cure that EL error.

If the view name comes from an expression, record the evaluated expression value on the failing request. The expression might produce a bad path only for one role branch, one locale, or one subflow outcome; a file existing on another branch does not rule out the bug.

## 10. Targeted Logging and Artifact Inspection

### 10.1. Enable Logging at the Right Scope

If your app uses Spring Boot-style logging configuration, temporarily compare these logger groups:

```properties
logging.level.org.springframework.webflow=DEBUG
logging.level.org.springframework.web.servlet=DEBUG
logging.level.org.springframework.faces=DEBUG
```

This is a conditional logging example, not a Spring Web Flow-specific property, and does not apply verbatim to every logging setup. For Faces implementation internals, use your concrete Faces library's logger.

Look for checkpoints: which handler processed the request, flow/state before rendering, view ID, template/forward path, resource handler, and root exception. Do not assume `DEBUG` always prints every field; you may need breakpoints or extra inspection in a test environment.

Keep elevated logging bounded to diagnosis and scrub sensitive data from shared artifacts. Never dump entire forms, cookies, or `ViewState` into logs just to trace a template path.

### 10.2. Inspect the Packaged Artifact Instead of Only the Source Tree

In a WAR-packaged test project, inspect contents with a command like:

```powershell
jar tf .\build\libs\learning-web.war | rg 'WEB-INF/views|WEB-INF/flows|resources/platform|spring-faces|faces'
```

Artifact name and build folder are examples; use your project's actual paths. This command lists packaged entries, though it does not prove a handler selects them at runtime.

Verify exact casing, template directories, includes, and component JARs. Developing on Windows can mask filename case mismatches that Linux or a different packaging layout immediately exposes.

For JSPs, verify support for your packaging style and servlet container. For other template engines, check template locations and integration libraries. Never copy templates into multiple folders "just to make sure it's found", as that hides miswired view resolvers.

## 11. Three Sample Diagnostic Scenarios

### 11.1. MVC Controller Renders Cleanly, Flow Reports View Not Found

**Context:** A controller returns `registration/details` and works. A flow uses the same name yet fails upon entering `enterDetails`.

**Evidence to gather:** executor's registry, `FlowBuilderServices`, view factory, and the exact path the flow requested.

**Hypothesis:** The flow still resolves resources relative to the flow directory rather than delegating to the MVC resolver.

**Fix once confirmed:** Wire the resolver into `MvcViewFactoryCreator`, wire that factory into `FlowBuilderServices`, and attach it to the registry per architecture. Keep logical view names aligned with prefix/suffix.

**Verification:** Launch the flow over HTTP, render the packaged template, submit an event to advance, and navigate back. Do not stop merely because the application context booted cleanly.

### 11.2. Faces Page Appears, Yet Ajax Button Does Nothing

**Context:** Page HTML returns 200. Console shows script errors; the JavaScript request returns HTML content type.

**Evidence to gather:** runtime-generated script URL, redirect chain, initial response body bytes, and active filters.

**Hypothesis:** The asset request routed to a login page or HTML fallback instead of the resource handler.

**Fix once confirmed:** Fix mapping or security access rules for the exact resource group while keeping business pages protected. Never copy-paste JS files from another version manually to bypass the resource pipeline.

**Verification:** Asset loads with valid JS content, Ajax fires, partial response is valid, target DOM updates, and a second interaction succeeds.

### 11.3. Works Locally, Deployment Fails on Template or Include

**Context:** Dev machine finds `Details.xhtml`, while config references `details.xhtml`; deployed artifact holds mismatched casing or omits an include.

**Evidence to gather:** name in config, resolved URL/resource location, and deployed artifact contents.

**Hypothesis:** Packaging or filename case mismatch, not a transition error.

**Fix once confirmed:** Normalize filenames and paths, fix packaging rules if needed, and deploy the corrected artifact. Never add a controller redirect workaround just because the flow reached the right state while the template was missing.

**Verification:** Inspect the deployed artifact directly—including main template, includes, and assets—then walk through the multi-step journey again.

## 12. Post-Fix Verification and Preventing Recurrence

| Check | Proves | Limitation |
|---|---|---|
| Context startup | Beans and basic wiring are valid | Does not render templates |
| Calling resolver | Resolver recognizes view name | Non-null JSP `View` does not prove file exists |
| Non-servlet flow test | States/events work | May use mock views or skip real renderers |
| HTTP integration | Routing and forward/render in web runtime | Does not prove client JavaScript executes |
| Browser test | Assets, DOM, Ajax, and follow-up actions | Covers only tested scenarios and environments |
| Artifact inspection | Files and dependencies are packaged | Does not prove runtime handler mapping is right |

After a fix, re-run the exact failing path plus a continuation sequence: enter step → fill input → fire event → navigate back or forward. For Faces, verify real asset loading, visible validation errors, and clean follow-up postbacks without corrupted state.

If rendering fails after an action caused side effects, never assume a user browser reload is safe. Check whether the action already committed and enforce proper retry/idempotency rules; a view error does not automatically roll back persisted data.

If changes involve caching, separate browser cache, proxy cache, resolver cache, and flow definition cache. Clearing caches helps verify behavior without replacing proper deployment configuration. Never disable all caches permanently as a blanket fix.

### Practice Exercise

In a test project, intentionally introduce one failure at a time and restore it:

1. Append `.jsp` to a logical view name when the resolver already adds the suffix; capture the resolved path and fix the name.
2. Disconnect the registry from the intended `FlowBuilderServices`; prove the flow and controller no longer share the same resolution path.
3. Place a broad JSP resolver ahead of a specialized resolver; observe which resolver claims the view name.
4. If using Faces, break a resource's `library` or `name`; distinguish missing-resource errors from mapping errors.
5. Return an HTML response for a script URL in a test environment; identify it via content type and body.
6. Verify templates and resources inside the packaged artifact before re-running the journey over HTTP.

Completion criteria: you can explain which handler received the request, which view the state selected, which mechanism resolved the template, which asset failed, and what evidence proves the fix holds. When those boundaries are clear, UI failures stop getting patched with unrelated navigation or configuration hacks.
