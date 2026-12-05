# Configuring Exposure for the modulith Endpoint

## 1. What Is the `modulith` Endpoint Used For?

In the **Module Actuator** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**, we learn how to publish the application module model from a Spring Boot application via **Spring Boot Actuator**. When properly configured, the HTTP endpoint:

```http
GET /actuator/modulith
```

returns module structural information: module names, base packages, dependent modules, and dependency types. This allows development/operations teams to cross-check the actual module graph in the running application version against the agreed design.

Important point: **exposing the `modulith` endpoint publishes architectural metadata**; it does not mean automatically enabling traces, exporting event metrics, or generating a graphical web page. Tracing, event metrics, and context propagation use their respective observability infrastructure, whereas the `modulith` endpoint primarily returns the **static structural model** recognized by Spring Modulith.

After this lesson, you will be able to:

- Choose the right dependencies to register Modulith Actuator.
- Distinguish **registration**, **access allowance**, and **HTTP exposure**.
- Configure `application.yml`/`application.properties` to access the endpoint.
- Understand how the URL changes when adjusting ports, context path, or management base path.
- Inspect the returned JSON and troubleshoot `404`, `401`, `403`, and incorrect module graphs.
- Apply safe publication practices in production environments.

## 2. Workflow: From Code to HTTP Endpoint

```mermaid
flowchart LR
    A["Packages / APIs / dependencies in source code"] --> B["Spring Modulith: ApplicationModules"]
    B --> C["spring-modulith-actuator"]
    C --> D["Spring Boot Actuator: endpoint id = modulith"]
    D --> E{"Does HTTP exposure allow modulith?"}
    E -->|Yes| F["GET /actuator/modulith"]
    E -->|No| G["Endpoint unavailable over HTTP"]
    F --> H["JSON: modules and dependencies"]
```

Three configuration layers to distinguish:

| Layer | Question | Condition |
| --- | --- | --- |
| **Endpoint registration** | Does the application have `ApplicationModulesEndpoint`? | `spring-modulith-actuator` with Spring Boot Actuator support, or `spring-modulith-starter-insight` |
| **Endpoint access** | Is the endpoint allowed to operate? | `management.endpoint.*.access` and `management.endpoints.access.*` properties if supported by the Spring Boot version, plus other protection mechanisms |
| **Exposing over HTTP** | Is there an HTTP route to this endpoint? | `management.endpoints.web.exposure.include` contains `modulith`, not excluded by `exclude`, and the application has an HTTP server |

Registering the endpoint bean alone is not enough to call the URL. Likewise, adding `modulith` to `include` does not create the endpoint if the Modulith Actuator dependency is missing.

## 3. Adding Dependencies to Enable Modulith Actuator

### Option A — Only the Module Structure Endpoint Is Needed

If the goal is only to view the application module graph via Actuator, add **two runtime dependencies**:

```groovy
// build.gradle (Groovy DSL)
// Example using Spring Modulith 2.1.1; choose a version compatible
// with the Spring Boot version used in your project.
dependencies {
    implementation platform('org.springframework.modulith:spring-modulith-bom:2.1.1')

    runtimeOnly 'org.springframework.modulith:spring-modulith-actuator'
    runtimeOnly 'org.springframework.boot:spring-boot-starter-actuator'
}
```

If the project uses Maven, manage versions using the Spring Modulith BOM:

```xml
<!-- pom.xml: place inside <dependencyManagement> -->
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>2.1.1</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<!-- Place inside <dependencies> -->
<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-actuator</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
```

This example assumes the project already configures Spring Boot, a web application, and Spring Boot dependency version management in the standard way. Use a **Spring Modulith release line compatible with your Spring Boot release line**; do not blindly use the latest version if the project is still on an older Boot line. Version `2.1.1` here is an example per the Spring Modulith documentation, not a fixed requirement for all projects.

### Option B — Already Using Spring Modulith Observability

If the system needs both the module Actuator and instrumentation for inter-module interactions, use the starter:

```groovy
dependencies {
    implementation platform('org.springframework.modulith:spring-modulith-bom:2.1.1')
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

`spring-modulith-starter-insight` already pulls in Modulith Actuator, observability, and Spring Boot Actuator. Therefore, **there is no need to add** `spring-modulith-actuator` again if this starter is already in the application. To send traces/metrics to a real monitoring system, you still need a separate tracer, exporter, or registry configuration.

> **Distinction:** Adding dependencies is a build-time action; `management.endpoints.web.exposure.include` is a runtime configuration deciding which endpoints can be called over HTTP while the application is running.

## 4. Configuring `application.yml` to Expose `modulith`

### 4.1. Minimal Configuration

Spring Boot only exposes the `health` endpoint over HTTP by default. To expose Modulith Actuator, declare:

```yaml
# src/main/resources/application.yml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,modulith"
```

Or use the equivalent `application.properties`:

```properties
management.endpoints.web.exposure.include=health,info,modulith
```

With this configuration, if the application runs at `http://localhost:8080` and keeps the default management base path:

| URL | Purpose |
| --- | --- |
| `GET http://localhost:8080/actuator` | Discovery endpoint, typically listing available actuator links |
| `GET http://localhost:8080/actuator/health` | Application health status |
| `GET http://localhost:8080/actuator/info` | Application info if an info contributor is configured |
| **`GET http://localhost:8080/actuator/modulith`** | **Application module model and dependencies** |

There is no need to expose `metrics`, `prometheus`, or `traces` just to access the module structure. Those endpoints/registries serve other monitoring needs.

### 4.2. How Do `include` and `exclude` Interact?

`management.endpoints.web.exposure.include` is the list of IDs published over the web; `exclude` is the exclusion list, which takes higher precedence than `include`.

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,modulith"
        exclude: "modulith"
```

In the example above, `modulith` is **not exposed** because it appears in `exclude`. When checking configuration, consider shared config, environment variables, and active profiles.

You should not use `include: "*"` as a default choice for production. The `*` character in YAML must also be quoted, and exposing all endpoints can reveal a lot of unnecessary sensitive operational information.

### 4.3. Difference Between Exposure and Access

In Spring Boot versions with the **endpoint access** mechanism, such as Spring Boot 4.x, you can restrict the endpoint to read-only mode:

```yaml
management:
  endpoint:
    modulith:
      access: read-only
  endpoints:
    web:
      exposure:
        include: "health,modulith"
```

Because `modulith` only provides structural read operations, `read-only` fits this purpose. However, access configuration **does not replace HTTP authentication and authorization**. If `management.endpoints.access.default=none` or the maximum access level forbids the endpoint, adding the ID to `include` is still not enough; check the active access rules.

The `management.endpoint.<id>.access` property belongs to newer Spring Boot versions; for Spring Boot 3.x, refer to the documentation of the version you are using instead of copying this configuration verbatim.

## 5. Customizing the Endpoint Port and Path

### 5.1. Using the Same Port as the Application

Suppose:

```yaml
server:
  port: 8080
  servlet:
    context-path: "/shop"

management:
  endpoints:
    web:
      exposure:
        include: "health,modulith"
```

For a **Spring MVC/Servlet** application, the endpoint is located at:

```text
http://localhost:8080/shop/actuator/modulith
```

Because they share the same port, `/actuator` is placed relative to `server.servlet.context-path`. If using Spring WebFlux, consider `spring.webflux.base-path` accordingly.

### 5.2. Changing the Management Base Path

```yaml
management:
  endpoints:
    web:
      base-path: "/manage"
      exposure:
        include: "health,modulith"
```

When the application uses port 8080 with no additional context path, the endpoint becomes:

```text
http://localhost:8080/manage/modulith
```

`base-path` is the shared prefix for Actuator endpoints, not a module name. If there is an ingress, reverse proxy, or URL rewrite, verify the actual path clients access through that infrastructure.

### 5.3. Separating the Management Port from the Application Port

A configuration for development or systems with a dedicated operations network:

```yaml
server:
  port: 8080

management:
  server:
    port: 9090
    address: "127.0.0.1"
  endpoints:
    web:
      base-path: "/manage"
      exposure:
        include: "health,modulith"
```

Then:

```text
Business application: http://localhost:8080/
Module Actuator:      http://127.0.0.1:9090/manage/modulith
```

`management.server.address` only configures a separate bind address when the management port differs from the main port. The value `127.0.0.1` means it can only be accessed within the same host/network namespace; when running in containers, Kubernetes, or when an external monitoring system needs access, choose an appropriate bind address and network policy. This configuration **does not automatically protect the endpoint from all access on the same host**.

### Quick URL Reference Table

| Condition | Example URL |
| --- | --- |
| Default, application port `8080` | `http://localhost:8080/actuator/modulith` |
| `server.servlet.context-path=/shop`, same port | `http://localhost:8080/shop/actuator/modulith` |
| `management.endpoints.web.base-path=/manage`, same port | `http://localhost:8080/manage/modulith` |
| `management.server.port=9090` | `http://localhost:9090/actuator/modulith` |
| Management port `9090`, base path `/manage` | `http://localhost:9090/manage/modulith` |

## 6. Testing the Endpoint and Reading the Response

Start the application, then use a browser or the command line:

```bash
# View HTTP status, headers, and body (local environment).
curl -i http://localhost:8080/actuator/modulith

# View endpoints linked from discovery.
curl -i http://localhost:8080/actuator
```

If exposed and the caller has access permission, `GET /actuator/modulith` typically returns `200 OK` with JSON in the form:

```json
{
  "order": {
    "displayName": "Order",
    "basePackage": "com.example.shop.order",
    "dependencies": [
      {
        "target": "payment",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "payment": {
    "displayName": "Payment",
    "basePackage": "com.example.shop.payment",
    "dependencies": []
  },
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.example.shop.inventory",
    "dependencies": [
      {
        "target": "order",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
```

This is **illustrative** data for an application with three modules: `order`, `payment`, and `inventory`. Actual results depend on each system's packages, APIs, and dependencies.

| JSON Path | Meaning |
| --- | --- |
| `$.order`, `$.payment` | Technical identifier of the module |
| `$.order.displayName` | Display name |
| `$.order.basePackage` | Root package of the module |
| `$.order.dependencies[]` | Dependencies **outgoing from** the `order` module |
| `$.order.dependencies[].target` | Target module depended upon, e.g., `payment` |
| `$.order.dependencies[].types[]` | Dependency types, commonly `DEFAULT`, `USES_COMPONENT`, or `EVENT_LISTENER` |
| `parent`, `nested` if present | Nested module structure |

`order` depends on `payment` through a Spring bean, while `inventory` depends on `order` by listening to an event published by `order`. Dependency direction here reflects **source-code/module relationships**, which may differ from runtime event propagation direction.

### When Can You Trust the Data?

The endpoint shows the **structure detected by Spring Modulith from the running version of the application**. It does not prove that every dependency was invoked during a specific request, or that an event listener finished successfully. If runtime execution data is needed, you must use appropriate module observations/traces, event metrics, logs, and event publication statuses.

In particular, if you customized how Spring Modulith detects modules in test code, you must move production-applicable customizations into **production sources** so Actuator reflects the same expected structure.

## 7. Authorization and Securing `/actuator/modulith`

The module graph JSON reveals business blocks, packages, and dependency relationships. Even though the endpoint is read-only, this is still internal architectural information, so by default allow access only to appropriate operations personnel/tools.

### 7.1. Three Lines of Defense

1. **Minimal exposure:** Include only `modulith` and a few necessary endpoints in `include`.
2. **Network boundary:** Place management on a separate management port, internal network, firewall, or ops-only ingress.
3. **HTTP authentication/authorization:** Use Spring Security or gateway authentication. If the application declares its own `SecurityFilterChain`, explicitly control permissions for Actuator because Spring Boot's default security auto-configuration may back off.

The example below illustrates an endpoint protection policy in **Spring Boot 3.x / Spring Security 6**; adjust the `EndpointRequest` package import when migrating to Spring Boot 4:

```java
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration(proxyBeanMethods = false)
class HttpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
        http.securityMatcher(EndpointRequest.toAnyEndpoint());
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(EndpointRequest.to("health")).permitAll()
            .requestMatchers(EndpointRequest.to("modulith")).hasRole("OPS")
            .anyRequest().denyAll());
        http.httpBasic(withDefaults());
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth.anyRequest().authenticated());
        http.httpBasic(withDefaults());
        return http.build();
    }
}
```

This snippet illustrates **how to apply the policy**; it does not create the `OPS` account/role. Integrate a real identity source; when using OAuth2, SSO, or a gateway, substitute the appropriate authentication mechanism. Adding only a chain for Actuator while omitting all remaining application security rules can introduce vulnerabilities.

In production environments, avoid enabling the endpoint in public places. Put it behind role-based authentication and authorization, TLS, and access monitoring. Do not store credentials directly in `application.yml` or commit credentials to the repository.

## 8. Common Troubleshooting

Inaccessibility of the endpoint usually relates to dependencies, exposure, path, or security. Read the **HTTP status code first**, then check in order.

| Symptom | Common Causes | How to Check / Resolve |
| --- | --- | --- |
| `404 Not Found` | Missing Modulith Actuator; `modulith` not exposed; `exclude` overrides `include`; wrong port/path | Check runtime dependencies, `include/exclude`, `management.server.port`, `management.endpoints.web.base-path`, context path |
| `401 Unauthorized` | Endpoint is protected; request lacks valid credentials | Send credentials/token via the expected mechanism; check identity provider and security filter |
| `403 Forbidden` | Caller is authenticated but lacks permission; blocked by web/gateway policy | Check roles, `SecurityFilterChain`, ACL/ingress policy |
| `modulith` link missing in `/actuator` | Endpoint not exposed or discovery disabled | Call `/actuator/modulith` directly to distinguish; check `management.endpoints.web.discovery.enabled` |
| Endpoint returns `200` but graph is wrong | Module detection differs from expectation; detection config is only in tests; app running stale artifact | Check package layout, `@ApplicationModule`/named interfaces, and production sources; verify deployed version |
| Endpoint has URL but connection refused | Application not running; port not listening; bound to `127.0.0.1`; firewall/network namespace | Check management server port and bind address, startup logs, and network policy |

### Step-by-Step Verification Workflow

**Step 1 — Determine whether the endpoint is registered.** Verify `spring-modulith-actuator` or `spring-modulith-starter-insight` is actually on the runtime classpath. Spring Boot Actuator must also be present.

**Step 2 — Inspect the effective configuration.** Check `management.endpoints.web.exposure.include` and `exclude`; remember that active profiles and environment variables can override `application.yml`. For Spring Boot versions supporting endpoint access, also check `management.endpoint.modulith.access` rules and maximum access level.

**Step 3 — Determine the exact URL.** Start with the management port (or application port if shared), followed by the context path/base path, and finally `modulith`.

**Step 4 — Distinguish network errors from authorization errors.** `curl -i` helps identify `404`, `401`, `403`; connection errors before HTTP suggest bind address, port, or proxy issues.

**Step 5 — Verify the content.** When returning `200`, compare module names and dependency edges against the expected architecture. Use Spring Modulith's architectural tests to verify boundaries; do not conclude based solely on JSON from a single run.

## 9. Practice Exercise

An ordering application has modules `order`, `payment`, and `inventory`. The application serves business traffic on port `8080`; the operations team wants to view the module graph on port `9090` at URL `/manage/modulith` without exposing all of Actuator.

**Requirements:**

1. Add the appropriate Actuator dependency in the Spring Modulith project.
2. Configure HTTP management to expose only `health` and `modulith`.
3. Test `GET http://localhost:9090/manage/modulith`; confirm the graph has three modules.
4. Describe how to protect the endpoint so only the operations team is allowed to view it.
5. Explain why the endpoint's JSON cannot replace traces or event metrics.

**Reference configuration:**

```yaml
server:
  port: 8080

management:
  server:
    port: 9090
  endpoints:
    web:
      base-path: "/manage"
      exposure:
        include: "health,modulith"
```

For production, add appropriate authentication/authorization policies and network boundaries. You can quickly verify with `curl -i http://localhost:9090/manage/modulith` after starting the app and obtaining access permissions.

## 10. Takeaways

- **To have the endpoint:** use `spring-modulith-actuator` with Spring Boot Actuator or `spring-modulith-starter-insight`.
- **To call it over HTTP:** add `modulith` to `management.endpoints.web.exposure.include` and ensure the endpoint is allowed to be active.
- **To call the right URL:** account for port, context path, management base path, and path mapping.
- **To operate safely:** keep exposure minimal, protect with authentication/authorization, and restrict network access.
- **To verify architecture:** compare JSON with the module model and `ApplicationModules.verify()` tests; use metrics/traces for runtime behavior.

## References

- [Spring Modulith – Production-ready Features: Application Module Actuator](https://docs.spring.io/spring-modulith/reference/production-ready.html)
- [Spring Modulith – Appendix: Starters and artifacts](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [Spring Modulith – Fundamentals: ApplicationModules and module detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Boot – Actuator Endpoints: access, exposure, security](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot – Monitoring and Management Over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html)
