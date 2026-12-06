# Checking Configuration When Deploying as a WAR or Spring Boot App

Spring Web Flow runs inside a Spring MVC web application. A flow may be defined properly and still fail after deployment if the servlet does not receive requests, the flow registry cannot find definition files, handler mappings are misordered, or views are missing from the packaged artifact. Therefore, deployment verification must cover Spring MVC configuration, flow resources, views, sessions, and the servlet container environment.

This lesson belongs to the **Spring MVC Integration** chapter of the **Spring Web Flow** module. The module teaches modeling multi-step web journeys with states, events, transitions, and subflows; practicing form binding, validation, scope and session management, Spring MVC integration, testing, and recovering flows on errors.

## 1. Components That Must Work Together

When a request enters a flow, Spring MVC accepts the request via `DispatcherServlet`. Handler mapping recognizes the URL as belonging to a flow and picks `FlowHandlerAdapter`. The adapter passes the request to `FlowExecutor`, which coordinates restoring or launching the flow execution. The flow registry provides flow definitions; flow builder services supply components needed while building flows, such as the view factory and conversion service.

Primary components:

| Component | Role during deployment |
|---|---|
| `DispatcherServlet` | Spring MVC request entry point |
| `FlowHandlerMapping` | Recognizes URLs mapped to flows |
| `FlowHandlerAdapter` | Forwards routed requests to `FlowExecutor` |
| `FlowExecutor` | Launches or resumes flow executions |
| `FlowDefinitionRegistry` | Registers and looks up flow definitions |
| `FlowExecutionRepository` | Saves and restores flow execution state across requests |
| `FlowBuilderServices` | Supplies services used when building flows, such as view factory and conversion service |
| `ViewResolver` / view technology | Locates and renders views requested by flows |

Request path overview:

~~~mermaid
flowchart TD
    A["Browser sends request"] --> B["Servlet container"]
    B --> C["DispatcherServlet"]
    C --> D["FlowHandlerMapping"]
    D --> E["FlowHandlerAdapter"]
    E --> F["FlowExecutor"]
    F --> G["FlowExecutionRepository"]
    F --> H["FlowDefinitionRegistry"]
    F --> I["Flow state / event / transition"]
    I --> J["ViewResolver and view"]
    J --> K["Response to browser"]
~~~

`FlowHandlerMapping` and `FlowHandlerAdapter` are the bridge between Spring MVC and Web Flow. If either is missing or references the wrong registry/executor, flow URLs can be routed to a regular controller or fail with no handler found.

## 2. Checking Configuration in Traditional WAR Packaging

For a Spring MVC application deployed as a WAR to Tomcat, Jetty, or a compatible servlet container, verify that the servlet is registered and the Spring application context initializes properly.

Typical `web.xml` configuration:

~~~xml
<web-app>
    <context-param>
        <param-name>contextConfigLocation</param-name>
        <param-value>/WEB-INF/spring/root-context.xml</param-value>
    </context-param>

    <listener>
        <listener-class>
            org.springframework.web.context.ContextLoaderListener
        </listener-class>
    </listener>

    <servlet>
        <servlet-name>dispatcher</servlet-name>
        <servlet-class>
            org.springframework.web.servlet.DispatcherServlet
        </servlet-class>
        <init-param>
            <param-name>contextConfigLocation</param-name>
            <param-value>/WEB-INF/spring/mvc-context.xml</param-value>
        </init-param>
        <load-on-startup>1</load-on-startup>
    </servlet>

    <servlet-mapping>
        <servlet-name>dispatcher</servlet-name>
        <url-pattern>/</url-pattern>
    </servlet-mapping>
</web-app>
~~~

This minimal example illustrates the two application contexts:

- The root context is created by `ContextLoaderListener`, typically holding services, repositories, and shared beans.
- `DispatcherServlet` creates the servlet context, holding Spring MVC configuration such as handler mappings, handler adapters, and view resolvers.
- The servlet context can access beans from the root context via the parent–child context hierarchy.
- `FlowHandlerMapping` and `FlowHandlerAdapter` beans must be registered in the context `DispatcherServlet` uses to route and handle requests. The flow registry and executor can live in that same context or in a parent context visible to the servlet context.

Do not declare the same bean in both the root context and servlet context unintentionally, as that can create two instances with different state or configuration.

### Flow Registry and Handler Configuration

Example XML configuration for Web Flow:

~~~xml
<webflow:flow-registry id="flowRegistry"
                       base-path="/WEB-INF/flows">
    <webflow:flow-location-pattern value="/**/*-flow.xml" />
</webflow:flow-registry>

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry" />

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="order" value="-1" />
    <property name="flowRegistry" ref="flowRegistry" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
~~~

Items to verify:

1. Web Flow namespace and schema are declared properly in the configuration XML file.
2. `base-path` points to the actual directory containing flow definitions inside the packaged WAR.
3. `flow-location-pattern` matches flow filenames, such as `booking-flow.xml`.
4. `FlowHandlerMapping` references the right `flowRegistry`.
5. `FlowHandlerAdapter` references the right `flowExecutor`.
6. `FlowHandlerMapping`'s order lets it recognize flow URLs before catch-all mappings that might match the same path.
7. Views referenced in flow definitions exist and are resolved by the view resolver.

The `order` value depends on all handler mappings in the application. Setting `-1`, for example, gives the flow mapping higher priority than default mappings at order `0`; double-check if your application already registers custom mappings with higher priority.

For JSP, the view resolver typically points to a directory blocked from direct browser access:

~~~xml
<bean class="org.springframework.web.servlet.view.InternalResourceViewResolver">
    <property name="prefix" value="/WEB-INF/views/" />
    <property name="suffix" value=".jsp" />
</bean>
~~~

For instance, view `booking/review` maps to `/WEB-INF/views/booking/review.jsp`. The actual path must match how the application organizes views and how flows declare them.

## 3. Checking Configuration When Running with Spring Boot

Spring Boot auto-configures `DispatcherServlet` and many core Spring MVC components. However, never assume all Spring Web Flow configuration appears automatically just by adding the dependency. The application must still register the flow registry, flow executor, `FlowHandlerMapping`, and `FlowHandlerAdapter` according to your library version.

One integration approach keeps Web Flow configuration in XML and imports it into Boot's application context:

~~~java
@SpringBootApplication
@ImportResource("classpath:/spring/webflow-config.xml")
public class BookingApplication {

    public static void main(String[] args) {
        SpringApplication.run(BookingApplication.class, args);
    }
}
~~~

The imported XML file must declare the required registry/executor and handler mapping/adapter beans. With Java configuration, you can declare the two MVC beans once `FlowDefinitionRegistry` and `FlowExecutor` are available:

~~~java
@Configuration
public class WebFlowMvcConfiguration {

    @Bean
    public FlowHandlerMapping flowHandlerMapping(
            FlowDefinitionRegistry flowRegistry) {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setFlowRegistry(flowRegistry);
        mapping.setOrder(-1);
        return mapping;
    }

    @Bean
    public FlowHandlerAdapter flowHandlerAdapter(
            FlowExecutor flowExecutor) {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor);
        return adapter;
    }
}
~~~

The Java snippet shows only the Spring MVC wiring. The application still needs to create `FlowDefinitionRegistry`, `FlowExecutor`, and configure `FlowBuilderServices` appropriately. APIs for creating registries and builders can differ across Spring Web Flow versions, so follow the documentation for your chosen version.

Never add `@EnableWebMvc` mechanically to a Boot application. That annotation hands full MVC configuration control back to the application and can disable parts of Boot's MVC auto-configuration. Use it only when intentionally managing all MVC configuration and verifying all views, static resources, message converters, and handler mappings.

## 4. Choosing Flow Definition and View Locations per Packaging Style

A frequent mistake is resource path configuration that works in the IDE but vanishes after packaging.

| Deployment type | Typical resource locations | What to verify |
|---|---|---|
| Traditional WAR | Flows under `/WEB-INF/flows`, JSP views under `/WEB-INF/views` | Files land in the expected paths inside the WAR |
| Boot executable JAR | Flow definitions on classpath, e.g., `src/main/resources/flows` | Registry uses classpath paths and patterns match resources in the JAR |
| Boot executable WAR | Flow definitions on classpath or explicitly configured web app location | Test both running via `java -jar` and deploying to a servlet container |

If flow definitions reside in `src/main/resources/flows`, the registry can use a classpath base path such as `classpath:/flows`. Verify that resource-scanning patterns work with your packaging format, especially when running from a JAR. Never assume `/WEB-INF/...` paths are always accessible as filesystem paths inside an executable JAR.

For JSP views, note Spring Boot's packaging limitation: JSPs are poorly suited to executable JARs running embedded containers. When JSPs are required, deploy as a WAR onto a servlet container that supports JSP. If deploying as an executable JAR, prefer a view technology well supported in that model, such as Thymeleaf, with the matching view resolver configured.

Beyond flow definitions and views, verify related resources:

- Message bundles for validation messages and UI labels.
- Templates, fragments, and static assets such as CSS, JavaScript, and images.
- Locale, timezone, and conversion service configuration files if used by flows.
- Uploaded files or template files read by flow actions.
- Flow IDs, view names, and relative paths across flows/subflows.

## 5. Checking Dependencies and Version Compatibility

Spring Web Flow depends on Spring Framework, Spring MVC, and the Servlet API. Before deploying, verify that all versions are mutually compatible.

Points to review:

- The Spring Web Flow version is compatible with the Spring Framework and Spring MVC versions in use.
- Spring Boot's BOM manages Boot dependencies, but never assume it manages the Spring Web Flow version. Inspect dependency management and declare the Web Flow version explicitly if needed.
- The Java version satisfies the requirements of the chosen Spring Framework and Spring Boot versions.
- The Servlet API matches the namespace used by your container and libraries. Never mix `javax.servlet` and `jakarta.servlet` incompatibly.
- In a WAR deployed to an external container, servlet container dependencies are normally scoped as `provided` so a second servlet container is not packaged into the app.
- Avoid bundling multiple differing versions of the same Spring library inside a WAR or executable JAR.

With Maven, the Web Flow dependency can be declared as follows, selecting the version per your project's compatibility matrix:

~~~xml
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-webflow</artifactId>
    <version>${spring-webflow.version}</version>
</dependency>
~~~

Do not inspect the dependency tree only on a developer machine. Inspect the final packaged artifact to catch excluded, duplicate-version, or missing libraries.

## 6. Servlet Mapping and Handler Ordering

`FlowHandlerMapping` must match flow URLs before a catch-all handler mapping intercepts them. If a controller has a broad mapping such as `/**` or shares the flow's path, requests can be misrouted.

When reviewing, check:

1. Are flow URLs recognized by `FlowHandlerMapping`?
2. Is handler mapping order prioritized properly?
3. Do any controller URLs collide with flow URLs?
4. Does the servlet mapping match the deployed context path and servlet path?
5. Are static resources accidentally captured by the flow handler mapping?
6. Do internal forwards to JSPs still work?

In typical Spring MVC apps, servlet mapping `/` integrates more cleanly with view resolvers than `/*`. Mapping `/*` can intercept forwarded requests to JSPs and other servlets, causing subtle rendering failures. If the app has multiple `DispatcherServlet` instances or separate servlets, clarify which servlet owns flows.

## 7. Sessions, Execution Repository, and Multi-Node Deployment

Flow executions must be persisted and restored across requests. Repository and conversation manager configuration governs how execution state is managed. In common web setups, conversation state is stored in the HTTP session, so session timeouts or lost sessions prevent users from resuming older flows.

In load-balanced multi-node environments:

- If sessions live in each node's local memory, enable sticky routing such as session affinity so requests for a session reach the same node.
- If infrastructure provides shared sessions or replication, verify that session data and stored objects are serializable per platform requirements.
- Verify timeout policies, session cookies, HTTPS, and `SameSite` settings match how the app is accessed.
- Never store large business payloads or long-lived secrets in flow scope or session just to avoid re-querying.
- If users must resume applications after session expiration, save durable drafts in a database and launch a fresh flow execution after authenticating the user.

Session affinity keeps requests hitting the same state in local-session models, but it does not replace recovery design when a node restarts or a session expires. Test both node-restart behavior and resuming a stale execution URL.

## 8. Request and Data Security for Flows

Flow URLs are web application endpoints and must follow the same security policies as other controllers.

- Enforce authentication and authorization on both flow launch URLs and execution continuation URLs.
- For POST forms, keep Spring Security CSRF protection enabled and ensure tokens render in forms.
- Never exclude all flow paths from the security filter chain simply to bypass binding issues.
- Enforce resource access permissions in business services at every critical step; knowing an execution key does not imply permission to read or mutate data.
- Escape rendered content and encode data embedded in URLs.
- Use HTTPS, secure session cookies, and session lifetimes matching application policy.
- For file uploads, validate size, content type, and permissions; never trust client-supplied filenames.

When using filters such as `CharacterEncodingFilter`, security filters, or multipart support, verify filter ordering so requests are decoded, authenticated, and multipart-parsed before flows process data. With Spring Boot, configure filters and multipart support using Boot's configuration properties/beans rather than registering duplicate servlets or filters.

## 9. Checking View Resolvers and MVC Integration

A flow can advance through the right states and still fail on render if the view resolver cannot locate templates or view names mismatch. Check:

- Do view IDs in flow definitions map to the right JSP/template files?
- Do view resolver prefixes and suffixes match packaged resource locations?
- Are JSPs kept under `WEB-INF` so they cannot be accessed directly outside MVC?
- Is the message source loaded to render conversion and validation errors?
- Does the locale resolver produce the expected user locale?
- Does the conversion service configured on the flow builder contain required converters?
- Are static resources served through matching paths and handlers?

For Spring Boot apps, verify view technology configuration when running from the actual packaged artifact. A page working in the IDE does not prove views will be found when running from a JAR/WAR or an external servlet container.

## 10. Pre- and Post-Deployment Verification Workflow

Verification can be split into three stages.

**Before packaging**

1. Confirm compatible versions of dependencies: Spring Web Flow, Spring MVC, Spring Boot, Java, and Servlet API.
2. Verify `FlowDefinitionRegistry` locates all flow definitions and subflows.
3. Verify `FlowExecutor`, `FlowHandlerMapping`, `FlowHandlerAdapter`, and mapping order.
4. Verify view resolvers, conversion services, message sources, and security.
5. Run flow tests covering happy paths, validation errors, and invalid events.

**After building the artifact**

1. Inspect the WAR/JAR to confirm flow definitions, views, message bundles, and required dependencies are present.
2. Verify no duplicate versions of Spring or Servlet API dependencies are packaged.
3. Verify resource path configuration matches the packaging layout.
4. For JSP, verify the app is packaged in a deployment format supporting JSP.

**After deploying to the environment**

1. Inspect startup logs to confirm the registry and flow builder initialized cleanly.
2. Visit a flow launch URL and verify the initial view renders.
3. Submit events via forms and links to confirm executions resume.
4. Test validation failures, back navigation, cancellation, and completion.
5. Test requests after session timeout and stale execution URLs.
6. Test multiple tabs and concurrent requests.
7. If running multiple nodes, test session routing and node-restart behavior.
8. Check logs, health endpoints, and error messages to ensure no stack traces or sensitive data leak.

Quick troubleshooting table:

| Symptom | First area to inspect |
|---|---|
| Flow URL returns 404 | `FlowHandlerMapping`, flow ID, servlet mapping, and flow registry |
| URL handled by a controller | Handler mapping order and wildcard mappings |
| Flow fails to launch | Flow definition location, registry, and startup logs |
| Flow runs but fails to render view | View ID, view resolver, and template/JSP location |
| Error when submitting form | `flowExecutionUrl`, event ID, binding, converters, validation, and CSRF |
| Works in IDE but fails when packaged | Resource paths, WAR/JAR contents, and dependencies |
| Requests fail to resume after a pause | Session timeout, execution repository, and conversation lifecycle |
| Errors appear only in multi-node setup | Session affinity, session replication, and serializability |

## 11. Deployment Checklist

Before releasing, review using this checklist:

- [ ] Flow registry locates root flows and subflows.
- [ ] Flow executor is configured with the right registry.
- [ ] `FlowHandlerMapping` and `FlowHandlerAdapter` are registered in the appropriate MVC context.
- [ ] Mapping order does not conflict with controllers or catch-all mappings.
- [ ] Servlet mapping and context path match the deployment environment.
- [ ] Flow definitions, JSPs/templates, message bundles, and static resources are present in the artifact.
- [ ] View resolvers, conversion service, and locale resolver work properly.
- [ ] Spring, Web Flow, Java, and Servlet API dependencies are compatible.
- [ ] Security, CSRF, HTTPS, and session cookies are configured.
- [ ] Session timeouts and expired-execution errors have clear handling paths.
- [ ] Primary paths, validation, multiple tabs, and concurrent requests are tested.
- [ ] The packaged artifact has been tested in a production-like environment.

## 12. Conclusion

Successful Spring Web Flow deployment requires coordination across the servlet container, Spring MVC, flow registry, flow executor, execution repository, and view technology. For traditional WARs, verify `web.xml`, application contexts, and resource locations inside the web application. For Spring Boot, `DispatcherServlet` is auto-configured, yet Web Flow integration still must be explicitly registered and verified.

Always test the actual packaged artifact rather than relying solely on IDE runs. When flow definitions, handler mappings, view resolvers, sessions, dependencies, and security are all verified after packaging, multi-step journeys operate reliably as they move from development into deployment.
