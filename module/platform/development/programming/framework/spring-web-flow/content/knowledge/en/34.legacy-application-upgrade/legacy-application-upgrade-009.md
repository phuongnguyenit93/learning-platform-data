# Upgrading Jakarta Faces and Related Component Libraries

Upgrading Faces views in a Spring Web Flow application is not merely changing the JSF dependency. The Faces implementation, Servlet container, CDI, Expression Language, component library, and Spring Faces integration layer all participate in a single request. A page that renders fine on initial GET can still fail on postback, validation, state transition, or Ajax submission.

Within the **Legacy Application Upgrade** chapter of the **SPRING_WEB_FLOW** module, this lesson covers selecting a compatible version set, migrating code and configurations to Jakarta, and re-verifying multi-step journeys. The goal is to preserve navigation across states, events, transitions, and subflows while safeguarding binding, validation, scopes, and recovery paths when legacy sessions are no longer compatible.

## 1. Identify Which Layers Must Upgrade Together

An application may use Faces as its component library while Spring Web Flow orchestrates the journey through Spring MVC. Therefore, examine the entire request path:

```mermaid
flowchart TD
    A[Browser: HTML, JavaScript, Ajax] --> B[Servlet container and filters]
    B --> C[Spring MVC DispatcherServlet]
    C --> D[JsfFlowHandlerAdapter and FlowExecutor]
    D --> E[States, events, transitions, subflows]
    E --> F[Spring Faces: lifecycle and views]
    F --> G[Jakarta Faces implementation]
    G --> H[PrimeFaces, OmniFaces, or custom components]
    G --> I[CDI, EL, and Bean Validation as needed]
    E --> J[Business services and data]
```

Before making edits, separate four resource groups:

| Group | Examples to Inventory |
| --- | --- |
| Runtime | JDK, container, Servlet, EL, CDI, Bean Validation |
| Orchestration framework | Spring Framework, `spring-webflow`, `spring-faces` |
| UI layer | Faces API/implementation, XHTML, component libraries, themes, JavaScript |
| Live state | HTTP sessions, Faces view state, Web Flow executions and snapshots |

Never treat a compile-clean build as proof that the entire group is compatible. Custom components or third-party JARs may load only during rendering, view restoration, or event processing.

## 2. Select Targets From a Sourced Compatibility Matrix

The name "Jakarta Faces" alone does not tell you which Java packages are used. Faces 2.3 belonged to Jakarta EE 8 yet stayed on `javax.*`; the shift to `jakarta.faces.*` happened in Faces 3.0. See [Jakarta Server Faces 3.0](https://jakarta.ee/specifications/faces/3.0/).

Key milestones to distinguish:

| Faces Milestone | Impact on Upgrade |
| --- | --- |
| Faces 3.0 | Shifts Java namespace from `javax.faces` to `jakarta.faces` |
| Faces 4.0 | Removes native managed beans, JSP support, and several legacy APIs; introduces new Facelets URNs |
| Faces 4.1 | Part of Jakarta EE 11; requires Java SE 17 or higher |

Changes in Faces 4.0 are listed in the [Faces 4.0 specification page](https://jakarta.ee/specifications/faces/4.0/); the minimum Java version for Faces 4.1 is specified in the [Faces 4.1 specification page](https://jakarta.ee/specifications/faces/4.1/).

Spring Web Flow also sets its own baselines:

| Web Flow Line | Documented Requirements | Impact on Faces Integration |
| --- | --- | --- |
| Web Flow 3.0 | Java 17+, Spring Framework 6.0+ | Integration requires Faces 4.0+ |
| Web Flow 4.0 | Java 17+, Spring Framework 7.0, Servlet 6.1 | Integration requires Faces 4.1+ |

Cross-check the [Web Flow 3.0 Guide](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) and the [Web Flow 4.0 Guide](https://docs.spring.io/spring-webflow/docs/current/reference/). The `+` sign indicates the minimum stated in docs, not proof that every future version combination has been tested together.

An upgrade target must lock both patch versions and runtime providers. For example, targeting Web Flow 3.0/Faces 4.0 on Jakarta EE 10 is a distinct scope from Web Flow 4.0/Faces 4.1 on Servlet 6.1. Do not pair Web Flow 4.0 with a runtime supplying only Faces 4.0 and expect import fixes alone to suffice.

The Faces 4.1 specification rests on Servlet 6.1, EL 6.0, CDI 4.1, and Bean Validation 3.1. Those are the layers to align if assembling a runtime on a plain servlet container instead of using an application server providing the corresponding Jakarta platform. See [related technologies in the Faces 4.1 spec](https://jakarta.ee/specifications/faces/4.1/jakarta-faces-4.1.html).

## 3. Inventory Dependencies and Runtime Ownership

List versions that are actually resolved and packaged, not just directly declared dependencies.

Check the following:

- `spring-webflow` and `spring-faces` use the same matching release.
- Only one Faces implementation is present in the application classloader: Mojarra or MyFaces according to the verified target.
- No component JAR still references `javax.faces.*` on a Jakarta runtime.
- Do not unintentionally package an extra Faces/CDI/EL copy alongside server-provided ones.
- Extension, theme, and custom component libraries are upgraded to compatible versions.
- No legacy artifacts were manually dropped into `WEB-INF/lib` outside the dependency tree.

Illustrative commands for a Maven project:

```text
mvn dependency:tree
mvn help:effective-pom
jar tf application.war
```

These are inventory guidelines, not proof that commands were executed for any specific application. If the project uses another build tool, obtain an equivalent report of resolved dependencies and final artifact contents.

### 3.1. Server-Provided or Application-Packaged?

| Deployment Style | Questions to Answer |
| --- | --- |
| Jakarta EE server supplies Faces/CDI/EL | Do server-provided versions match the target? Which APIs use `provided` scope? |
| Servlet container with app-supplied runtime | Are the required Faces, CDI, and EL implementations included? Who bootstraps them? |
| App intentionally overrides server implementation | Is there an official mechanism to disable or isolate the server module? |

Adding only `jakarta.faces-api` does not provide a runnable Faces implementation. Conversely, bundling two implementations does not improve compatibility; it can cause duplicate factories, service providers, or classes.

Do not add legacy JSF JARs just to silence `ClassNotFoundException: javax.faces...` in a Jakarta app. That exception usually signals a dependency not yet migrated to the right generation.

### 3.2. Example: Selecting the Right Component Variant

Some PrimeFaces lines publish dedicated Jakarta artifacts via a classifier. The following snippet applies only to versions that actually publish that variant:

```xml
<dependency>
    <groupId>org.primefaces</groupId>
    <artifactId>primefaces</artifactId>
    <version>${primefaces.version}</version>
    <classifier>jakarta</classifier>
</dependency>
```

PrimeFaces 15.0.0's POM builds an artifact with the `jakarta` classifier. This is a concrete packaging example, not a recommendation to pick that exact version for every project or a claim that all PrimeFaces lines use the same convention. See [PrimeFaces 15.0.0 POM](https://github.com/primefaces/primefaces/blob/15.0.0/primefaces/pom.xml).

## 4. Selective Namespace Migration: Java, Descriptors, and Facelets

Different namespaces exist; they cannot be converted with one global string replacement.

| Category | Example Conversion |
| --- | --- |
| Migrated Java EE packages | `javax.faces.context.FacesContext` → `jakarta.faces.context.FacesContext` |
| Servlet API | `javax.servlet.*` → `jakarta.servlet.*` when moving to a matching Jakarta runtime |
| Validation API | `javax.validation.*` → `jakarta.validation.*` |
| Inject/CDI | Corresponding imports move to `jakarta.inject.*`, `jakarta.enterprise.*` |
| Jakarta EE descriptors | XML namespaces/schemas must match the descriptor version |
| Faces tag libraries | e.g., `jakarta.faces.html`, `jakarta.faces.core`, `jakarta.faces.facelets` |
| Third-party tag libraries | Follow each library's docs; do not guess from Java packages |

Java SE packages such as `javax.sql.DataSource`, `javax.naming.*`, `javax.crypto.*`, or `javax.xml.parsers.*` must never be changed to an invented `jakarta` name.

Beyond source imports, inspect class names in XML, reflection, service providers, annotations, custom renderers, converters, validators, and listeners. A precompiled class does not change its binary references merely because application source updated its imports.

### 4.1. Descriptors Must Align Namespace and Version

Minimal example for `faces-config.xml` targeting Faces 4.0:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<faces-config xmlns="https://jakarta.ee/xml/ns/jakartaee"
              xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
              xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
                                  https://jakarta.ee/xml/ns/jakartaee/web-facesconfig_4_0.xsd"
              version="4.0">
</faces-config>
```

This shows only the namespace skeleton. When editing real files, keep all necessary application, factory, converter, validator, and resource handler registrations. Never replace an existing config with an empty file.

Choose the right schema for your target; do not bump `version` alone while leaving an older generation's namespace or schema. Library and CDI descriptors must also match the target runtime.

### 4.2. Tag Namespaces Are Not Download URLs

A Facelets page for Faces 4 may use:

```xml
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html"
      xmlns:f="jakarta.faces.core"
      xmlns:ui="jakarta.faces.facelets"
      xmlns:p="http://primefaces.org/ui">
</html>
```

The `p` namespace must be supported by the chosen component library. Do not rename it to `jakarta.primefaces` or assume all legacy URIs change just like Java packages.

In Faces 4.0, legacy Faces tag library URIs remain supported according to the Jakarta EE 10 migration guide, though moving to the new URNs is recommended where appropriate. Thus, seeing an old URI in XHTML does not automatically prove it is the cause of a failure. See [Faces 4.0 guidance in Jakarta EE 10](https://jakarta.ee/news/developer-guide-for-jakarta-ee-10-and-microprofile-6.0/).

## 5. Migrating Beans and Scopes Without Creating Two Owners

Faces 4.0 removes native managed beans. A class using `javax.faces.bean.ManagedBean` cannot simply be edited to `jakarta.faces.bean.ManagedBean` and keep working as before.

Before migrating, classify each object:

| Current Object | Post-Upgrade Owner to Establish |
| --- | --- |
| Standalone JSF page bean | Can move to CDI if appropriate and a CDI runtime exists |
| Spring business service | Remains Spring-managed, preserving transactions and DI |
| DTO created by Web Flow `<var>` | Remains owned by the flow; do not slap on `@Named` or `@Component` |
| Data shared across states/subflows | Preserve Web Flow scopes and mappings per journey contract |
| Converter/validator needing injection | Choose a management mechanism supported by Faces/CDI or the active integration |

### 5.1. Example Standalone Page Bean Using CDI

```java
import java.io.Serializable;
import jakarta.faces.view.ViewScoped;
import jakarta.inject.Named;

@Named("legacyPage")
@ViewScoped
public class LegacyPage implements Serializable {
    private static final long serialVersionUID = 1L;

    private String filter = "";

    public String getFilter() {
        return filter;
    }

    public void setFilter(String filter) {
        this.filter = filter;
    }
}
```

This example applies to a CDI-managed page bean. `jakarta.faces.view.ViewScoped` is a CDI scope requiring serializability and proxyability; it is not Web Flow's `viewScope`. See the [ViewScoped API](https://jakarta.ee/specifications/faces/4.1/apidocs/jakarta.faces/jakarta/faces/view/ViewScoped.html).

`@Named` does not automatically turn a Spring service into a CDI bean. If a CDI bean needs to call a Spring service, a properly configured and tested integration mechanism is required; do not switch `@Autowired` to `@Inject` assuming everything wires itself.

### 5.2. Flow DTOs Should Keep Explicit Ownership

```xml
<var name="registrationForm" class="example.RegistrationForm"/>
```

If XHTML resolves `registrationForm` from the flow, adding a CDI bean with the same name can create two instances with conflicting lifecycles. A classic symptom is the view displaying data from one instance while actions read another.

Similarly, Faces' `jakarta.faces.flow.FlowScoped` is not Spring Web Flow's `flowScope`. Swapping annotations by name similarity does not preserve transitions, subflow inputs/outputs, or cleanup timing.

If the app uses `SpringBeanFacesELResolver` to look up Spring services from Faces, verify it in the active config and service-bearing context. That resolver handles Spring bean lookup, not a full CDI runtime. See [Spring Framework JSF Integration](https://docs.spring.io/spring-framework/reference/6.2/web/integration.html).

## 6. Preserve the Faces–Spring Web Flow Integration Layer

### 6.1. Initialize FacesServlet, While Keeping the Flow Request Path

With Web Flow/Faces integration, `FacesServlet` must be initialized so the Faces runtime bootstraps. However, flow requests normally route through Spring's `DispatcherServlet`; do not rewrite form actions to hit `FacesServlet` URLs directly.

Illustrative servlet snippet in a Jakarta `web.xml`:

```xml
<servlet>
    <servlet-name>Faces Servlet</servlet-name>
    <servlet-class>jakarta.faces.webapp.FacesServlet</servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>Faces Servlet</servlet-name>
    <url-pattern>*.faces</url-pattern>
</servlet-mapping>
```

This is an excerpt, not a complete `web.xml`. Retain your application's `DispatcherServlet` mappings and config. Inspect component-library filters: a filter mapped solely to `FacesServlet` by servlet name may not run on requests routed through `DispatcherServlet`.

### 6.2. Use Dedicated Integration Components

Items to retain after updating dependencies:

- Faces-specific flow builder services instead of plain MVC view factory configuration.
- `FlowFacesContextLifecycleListener` for the `FacesContext` lifecycle on Web Flow requests.
- `JsfFlowHandlerAdapter` for Faces-aware Ajax detection.
- Handlers serving Faces/component resources under appropriate mappings.

`FlowFacesContextLifecycleListener` creates `FacesContext` on request entry and releases it afterward. `JsfFlowHandlerAdapter` replaces the default Ajax handler with one tailored for JSF. See the [FlowFacesContextLifecycleListener API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/faces/webflow/FlowFacesContextLifecycleListener.html) and [JsfFlowHandlerAdapter API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/faces/webflow/JsfFlowHandlerAdapter.html).

Example Java configuration for flow integration; the MVC context and servlet bootstrap must still be supplied by the application:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.faces.config.AbstractFacesFlowConfiguration;
import org.springframework.faces.webflow.FlowFacesContextLifecycleListener;
import org.springframework.faces.webflow.JsfFlowHandlerAdapter;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;

@Configuration
public class FacesFlowConfig extends AbstractFacesFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .setBasePath("/WEB-INF/flows")
                .addFlowLocationPattern("**/*-flow.xml")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor() {
        return getFlowExecutorBuilder(flowRegistry())
                .addFlowExecutionListener(new FlowFacesContextLifecycleListener())
                .build();
    }

    @Bean
    public FlowHandlerMapping flowHandlerMapping() {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setOrder(-1);
        mapping.setFlowRegistry(flowRegistry());
        return mapping;
    }

    @Bean
    public JsfFlowHandlerAdapter flowHandlerAdapter() {
        JsfFlowHandlerAdapter adapter = new JsfFlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor());
        return adapter;
    }
}
```

`AbstractFacesFlowConfiguration` provides builders for Faces integration and corresponding resource-handling beans. Do not register duplicate resource handlers if your existing setup already provides them. See [AbstractFacesFlowConfiguration API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/faces/config/AbstractFacesFlowConfiguration.html).

Flow forms must post back to a URL carrying the proper execution key. `FlowViewHandler` participates in supplying this action URL to JSF forms. If a page renders yet submitting opens a brand-new flow or lands on a standalone JSF page, inspect the form action and integration chain before editing transitions. See [FlowViewHandler API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/faces/webflow/FlowViewHandler.html).

## 7. Upgrade Component Libraries by Change Group

Switching to a Jakarta JAR only solves one layer of binary compatibility. Component APIs, renderers, JavaScript, and CSS can still evolve independently.

Inventory components actually in use:

| Group | What to Check When Upgrading |
| --- | --- |
| Input/converter | Value types, conversion, error messages, renamed attributes |
| Data table/tree | Selection, lazy models, row keys, sorting/filtering, pagination state |
| Ajax/dialog | `process`/`update` scopes, widget APIs, dynamic content, enclosing forms |
| Upload/download | Multipart handling, filters, Servlet mappings, file APIs, validation |
| Theme/CSS | Theme names, DOM structure, icons, custom selectors |
| Custom components | Base classes, renderers, taglibs, resource dependencies, JavaScript |

Read the migration guide for every major version crossed, not only the final target's release notes.

For example, in the PrimeFaces 14 → 15 guide: legacy Apache Commons FileUpload support was removed; several file validation attributes moved to `p:validateFile`; themes and paginator element structures also changed. These are behavioral/API changes to fix and test, not errors solved by adding missing dependencies. See [PrimeFaces 15 Migration Guide](https://github.com/primefaces/primefaces/blob/15.0.0/docs/migrationguide/15_0_0.md).

If using OmniFaces, match it to your runtime too. OmniFaces 4.x specifies minimums of Java 11/Faces 3.0/CDI 3.0, while 5.x raises minimums to Java 17/Faces 4.1/Servlet 6.1/CDI 4.1. That is no reason to blindly adopt the same major everywhere. See [OmniFaces minimum requirements](https://omnifaces.org/).

OmniFaces 5.0 also changes tag namespaces and removes APIs deprecated in the prior line. If upgrading utility libraries alongside Faces, separate these changes in your checklist so taglib errors are not mistaken for Web Flow failures. See [OmniFaces 5.0 changes](https://showcase.omnifaces.org/whatsnew).

If a legacy component library lacks a Jakarta-compatible release, formalize the path forward: replace the component, swap the library on affected pages, or keep the old app on an isolated runtime during transition. Mixing `javax` JARs into a Jakarta classloader does not build a compatibility bridge.

## 8. Use a Small Flow Screen as a Verification Checkpoint

Pick a flow with at least two steps, one validated input, one state-transition button, and one Ajax request. It should exercise enough of the lifecycle to expose lifecycle bugs rather than checking static rendering alone.

### 8.1. Flow-Owned Form

```java
package example;

import java.io.Serializable;
import jakarta.validation.constraints.NotBlank;

public class RegistrationForm implements Serializable {
    private static final long serialVersionUID = 1L;

    private String displayName;

    @NotBlank
    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

This DTO has no `@Named` or `@Component`; it is instantiated by the flow. Bean Validation requires a matching provider and integration in the target runtime, not just the annotation API on the classpath.

### 8.2. Flow Definition

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="details">

    <var name="registrationForm" class="example.RegistrationForm"/>

    <view-state id="details" view="details.xhtml">
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review" view="review.xhtml">
        <transition on="back" to="details"/>
        <transition on="confirm" to="done"/>
    </view-state>

    <end-state id="done"/>
</flow>
```

This example verifies UI and navigation only; it does not persist business data on confirm. In real flows, preserve service actions and test transactions/idempotency separately.

### 8.3. Input Page Using Faces and PrimeFaces

```xml
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html"
      xmlns:p="http://primefaces.org/ui">
<h:head>
    <title>Faces Upgrade Verification</title>
</h:head>
<h:body>
    <h:form id="registration">
        <p:messages id="messages"/>
        <p:outputLabel for="displayName" value="Display Name"/>
        <p:inputText id="displayName"
                     value="#{registrationForm.displayName}"
                     required="true"/>
        <p:commandButton id="next"
                         value="Continue"
                         action="next"
                         process="@form"
                         update="@form"/>
    </h:form>
</h:body>
</html>
```

The minimal review page can use non-Ajax commands to isolate full-page submission paths:

```xml
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html">
<h:head><title>Review</title></h:head>
<h:body>
    <h:form id="review">
        <h:outputText value="#{registrationForm.displayName}"/>
        <h:commandButton id="back" value="Back" action="back"/>
        <h:commandButton id="confirm" value="Confirm" action="confirm"/>
    </h:form>
</h:body>
</html>
```

`action="next"`, `back`, and `confirm` are outcomes translated into flow events by the integration layer. Never add competing Faces navigation rules with the same names just to force the next view to appear; verify the flow actually transitions to the right state.

## 9. Diagnosing Postbacks, Ajax, and Resources After Upgrading

An initial GET request does not traverse the full Faces lifecycle. Exercise invalid submissions, valid submissions, back navigation, Ajax, and flow completion.

### 9.1. Distinguish State Types

| Component | Role |
| --- | --- |
| Faces view state | Restores the component tree and view state |
| Web Flow execution key | Resumes the right journey execution/snapshot |
| HTTP session/cookie | Binds the request to a server-side session |
| CSRF token | Validates requests per the app's protection mechanism |

These values are not interchangeable. Never hardcode tokens copied from an older release into new tests; extract them from the current response/form and keep the same session during replay.

### 9.2. For Ajax, Inspect Both Response and Payload

If clicking Next does not transition screens, check:

1. Did component JavaScript load cleanly with zero console errors?
2. Does the form action route through `DispatcherServlet` and carry the execution key?
3. Did the request submit the expected inputs, source component, view state, and partial-request markers?
4. Does the `process` scope include inputs that must update the model?
5. Is the response in the partial-response/redirect format expected by the Faces client?
6. Did a validation error prevent the action from executing?
7. Does the `update` target exist with the actual client ID after component tree changes?

`update="@form"` controls only what gets re-rendered; it does not mean every input was processed. Nor is `immediate="true"` a blanket fix for a non-firing button, because it shifts phase execution and can skip model updates required by the journey.

### 9.3. For Resources, HTTP 200 Is Not Enough

Inspect generated resource URLs, library names, query strings, and reverse-proxy path mappings. A JavaScript request returning HTTP 200 whose body is a login page is still broken.

Avoid loading Faces/component JavaScript from a new JAR alongside a manually copied old file or stale CDN cache. Outdated CSS can also leave a component functionally intact yet broken in layout, hit targets, or keyboard usability.

## 10. Building a Journey-Contract Regression Suite

Layer tests so you can immediately pinpoint where failures occur:

| Layer | Required Evidence |
| --- | --- |
| Dependencies & packaging | Matching namespaces, matching component variants, no duplicate implementations |
| Bootstrap | Faces/CDI/EL and Spring contexts initialize on the chosen runtime |
| Flow execution | States, events, transitions, subflows, and inputs/outputs remain intact |
| Faces lifecycle | Restore view, decode, conversion, validation, and model update succeed |
| Browser/components | Ajax, widgets, resources, dialogs, uploads, and CSS work |
| Services | Commits and duplicate-write guards honor contracts |

Flow execution tests with mocked views do not prove renderers, JavaScript, or real view restoration work. Include tests on a runtime with Faces bootstrapped plus representative browser scenarios.

Test sequence for the small flow in Section 8:

```text
S1. Open details in a fresh session; capture form and tokens from the response.
S2. Submit an empty name via the Ajax command.
    Expected: remains on details, displays validation message, does not advance to review.
S3. Enter a valid name and trigger Next with current payload/tokens.
    Expected: flow reaches review, name is accurate, zero JS/partial-response errors.
S4. Click Back via full-page command.
    Expected: returns to details, model preserves the name.
S5. Edit the name, submit Next, then Confirm.
    Expected: ends with expected outcome and only the intended side effects.
S6. Reopen the old URL or tab.
    Expected: responds per expired execution/view policy with no duplicate confirmation.
```

Expand coverage to real components in use: lazy table sort/filter, selection, custom converters, uploads, dynamic dialogs, and composite components. When subflows exist, verify parent data prior to call, child inputs, and outputs upon child completion.

For rolling deployments, add a scenario creating a view/execution on the old version and submitting after version cutover. Only mark cross-version session continuation as supported when verified along that exact deployment path.

## 11. Deploying and Recovering When Old Views/Sessions Are Incompatible

Faces view state and Web Flow snapshots can embed state tied to Java classes, component trees, renderers, or flow definitions from the previous version. Changing packages from `javax` to `jakarta`, swapping components, or altering models can render that state unrestorable.

Never treat keeping the same session cookie or `serialVersionUID` as proof of compatibility. Nor should you catch every restore error and blindly replay confirmation events, because business actions may already have committed before the response failed.

Choose an explicit deployment policy:

| Policy | Conditions and Behaviors to Clarify |
| --- | --- |
| Drain old executions on the old cluster | Stop routing new journeys to the old cluster, keep routing consistent, and enforce a drain window |
| Start fresh executions on the new cluster | Persist durable drafts, check authorization on reopen, and communicate clearly to users |
| Resume old state directly | Use only with tested, compatible designs for Faces state, models, and executions |

When two clusters run incompatible runtimes, isolate session/snapshot storage appropriately. Sticky sessions alone do not guarantee a new node can deserialize old objects if a shared store holds state from the prior release.

Rollback plans must also account for state created by the new release. Reverting binaries to the old release does not mean the old release can read new views or sessions. Prepare ways to look up business outcomes, recover from drafts, and clean up temporary state under your chosen policy.

## 12. Quick Diagnostics and Upgrade Exercise

| Symptom | First Place to Check |
| --- | --- |
| `ClassNotFoundException` mentioning `javax.faces` | Legacy component/custom JAR or transitive dependency from the wrong generation |
| `NoSuchMethodError` in Faces/components | API and implementation mismatch, duplicate JARs, or incompatible extension |
| Bean fails to resolve or state splits in two | Spring/CDI/Web Flow ownership, bean names, and EL resolvers |
| Missing required CDI provider/context | Runtime and CDI bootstrap setup, not just annotations/imports |
| Unknown tag or attribute | Taglib namespace, component version, removed attributes |
| Renders fine yet postback starts a new flow | Form action, execution key, adapter, and integration wrappers |
| Ajax receives full HTML or login page | Adapter, filters/security, mappings, and partial request/response handling |
| View expired after deployment | Legacy session state, routing, and compatibility policy |
| Upload broken after component upgrade | Upload API, multipart handling, filters, and file validation per migration guide |
| Broken layout despite zero server errors | Themes, resource caching, DOM/CSS selectors, and custom JavaScript |

### Hands-On Exercise

Suppose a legacy application has a registration flow using JSF, PrimeFaces, Spring services, and a standalone page using a native managed bean:

1. Choose Web Flow/Faces/runtime targets, documenting exact versions and providers for every API/implementation.
2. Build a dependency inventory, identifying Jakarta variants of components and custom JARs needing updates.
3. Selectively migrate imports/descriptors; leave Java SE packages untouched.
4. Move the standalone page bean to an appropriate management model; keep flow DTOs instantiated by Web Flow.
5. Verify `FacesServlet` bootstrap, Faces builder services, listeners, adapters, and resource handling.
6. Build the small flow from Section 8 and test validation, Ajax, postbacks, and data retention on Back.
7. Reintroduce complex components one by one, updating according to each version line's migration guide.
8. Test post-deploy legacy session handling, recovery paths, and the planned rollback path.

### Completion Criteria

- Version set is grounded in official Web Flow, Faces, runtime, and component library docs.
- Deployed artifacts contain no unintended conflicting runtimes or namespaces.
- Every model or bean has clear ownership and scope.
- Binding, validation, postbacks, Ajax, and subflows have test evidence on critical protected paths.
- Flows continue orchestrating via states, events, and transitions; no competing navigation rules are added to mask integration errors.
- Old sessions either resume or terminate/recover per a verified policy.

An upgrade is complete when users complete the entire journey on the new runtime, data and side effects remain accurate, and unrecoverable states are handled cleanly. Updating namespaces and dependencies is only the opening step; the contract among Faces, component libraries, and Spring Web Flow determines whether the application works correctly after migration.
