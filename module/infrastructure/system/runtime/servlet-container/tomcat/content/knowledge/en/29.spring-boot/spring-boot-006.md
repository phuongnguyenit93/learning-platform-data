# Adding Connectors, Valves, and Session Configuration

## 1. Problem to Solve

A **Spring Boot application using embedded Apache Tomcat** often only needs `server.port` declared to start accepting HTTP requests. As operational requirements grow more complex, the development team may need to add an internal HTTP or HTTPS Connector, attach an `AccessLogValve` or `RemoteIpValve`, adjust session timeout/cookie flags, configure the Session Manager, or share session state across replicas.

Previously, when deploying a WAR onto standalone Tomcat, these needs were typically solved in `server.xml`, `context.xml`, or `web.xml`. In Spring Boot running `java -jar`, **Spring Boot creates and owns Tomcat's lifecycle**, so you must use **configuration properties, Java customizers, and the Servlet API**. Editing `server.xml` on an external Tomcat installation does not alter the embedded server.

This lesson belongs to the **Spring Boot** chapter of module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, within the learning path on Apache Tomcat architecture and operations as a Servlet container for Java web applications: from Connectors, Servlet lifecycle, classloaders, WARs, sessions/JNDI to TLS, logging, monitoring, and production troubleshooting. The immediate scope is **adding Connectors, placing Valves at the right level, and configuring HTTP sessions** for Spring Boot on Tomcat.

**Guiding principle:** use Spring Boot properties whenever possible; drop down to the Tomcat API only when truly needed; keep a single authoritative source of configuration; verify effective configuration through runtime checks and test requests. Adding a new listener or Valve can change the security boundary for **every endpoint**, not just the feature you intended to add.

## 2. Learning Objectives

After this lesson, readers can:

1. Describe how Spring Boot creates `TomcatServletWebServerFactory` and configures Tomcat during startup.
2. Distinguish **primary Connector**, **additional Connector**, virtual `Host`, `Context`, `Executor`, and the HTTP request path.
3. Configure port, address, threads, connection limits, and TLS/HTTP/2 via properties or Connector customizers.
4. Add an extra Connector using `addAdditionalTomcatConnectors`, understanding its impact on all applications/routes and network boundaries.
5. Explain Catalina pipeline ordering and distinguish **Engine Valve**, **Host Valve**, **Context Valve**, and **Servlet Filter**.
6. Configure `AccessLogValve`, `RemoteIpValve`, and other Valves intentionally while avoiding logging secrets or trusting spoofed forwarded headers.
7. Set session timeout, cookie name/path/`Secure`/`HttpOnly`/`SameSite`, and session tracking using Spring Boot properties or the Servlet API.
8. Distinguish Tomcat in-memory sessions, persistence across restarts, sticky sessions, and Spring Session/external stores.
9. Understand session fixation, session ID rotation, logout invalidation, expiry, and `SameSite` limitations.
10. Design integration tests, JMX/metrics, and a production misconfiguration runbook.

## 3. Compatibility Framework and Terminology

Java examples in this lesson target **Spring Boot 3.x with embedded Tomcat 10.1.x and the Jakarta Servlet API** as a reference stack. Spring Boot 4.x, Tomcat 11, newer JDKs, or custom dependency sets may use similar APIs/properties yet **should not be assumed identical**. Tomcat 9 and Spring Boot 2.x belong to the `javax.servlet.*` era; Tomcat 10+ uses `jakarta.servlet.*`. Meanwhile, JDBC `javax.sql.DataSource` is a Java SE API and does not change to `jakarta.sql`.

| Component | Role | Do Not Confuse With |
|---|---|---|
| **Connector** | Protocol, socket/listener, HTTP parsing, and request processing | Spring MVC controller or ingress port |
| **Executor** | Pool executing Connector tasks/requests per config | JDBC connection pool |
| **Engine** | Catalina container holding Hosts, Engine-level pipeline | Servlet Context |
| **Host** | Virtual host holding one or more Contexts | DNS/Ingress Host rule |
| **Context** | One web application and its Catalina pipeline | Spring `ApplicationContext` |
| **Valve** | Tomcat Catalina pipeline component | Jakarta Servlet `Filter` |
| **Manager** | Tomcat component managing `HttpSession` for a Context | Tomcat Manager webapp or Spring Boot Actuator |
| **CookieProcessor** | Tomcat cookie parsing/generation behavior | Browser cookie store or servlet `Cookie` object |
| **Session store** | Storage backing session state | JPA persistence context or Spring bean scope |

### 3.1. Initialization Flow

~~~mermaid
flowchart TD
    MAIN[SpringApplication.run] --> CTX[Servlet application context]
    CTX --> FACT[TomcatServletWebServerFactory]
    PROPS[server.* configuration properties] --> FACT
    CUST[WebServerFactoryCustomizer beans] --> FACT
    FACT --> TOM[Embedded Tomcat Server]
    TOM --> CON[Primary and additional Connectors]
    TOM --> EN[Engine and Host]
    EN --> WEB[Servlet Context]
    WEB --> PIPE[Valves, Filters, Servlets]
    WEB --> SM[Session Manager and cookies]
~~~

The diagram illustrates relationships, not the exact invocation order of every initialization callback. Some customizers, registration beans, and `ServletContext` initializers run at different phases; do not assume every component can be modified after the Connector has bound.

### 3.2. How Does It Differ from Standalone Tomcat?

In standalone Tomcat, you might write:

~~~xml
<Connector port="8443" SSLEnabled="true" ... />
<Engine ...>
    <Valve className="org.apache.catalina.valves.AccessLogValve" ... />
</Engine>
~~~

In embedded Spring Boot, **do not copy that XML next to the JAR expecting Tomcat to load it**. There are two mechanisms:

- **Properties**: `server.port`, `server.ssl.*`, `server.tomcat.threads.*`, `server.servlet.session.*`, `server.tomcat.accesslog.*`.
- **Programmatic**: `WebServerFactoryCustomizer<TomcatServletWebServerFactory>`, `TomcatConnectorCustomizer`, `TomcatContextCustomizer`, and Servlet/Filter registrations.

The development team must know exactly **what Spring Boot manages and what the Tomcat API manages**, avoiding conflicting values in two places.

## 4. Configuring the Primary Connector with Spring Boot

Here is an `application.yml` example for a web app using Tomcat NIO:

~~~yaml
server:
  address: 0.0.0.0
  port: 8080
  servlet:
    context-path: /orders
  tomcat:
    threads:
      max: 200
      min-spare: 20
    max-connections: 8192
    accept-count: 100
    connection-timeout: 20s
~~~

Numbers are **illustrative only**, not an optimal production baseline. Property keys and types must be verified against the **Spring Boot Reference/Configuration Metadata of the deployed version**.

| Property | Meaning | What Must Be Verified |
|---|---|---|
| `server.address` | IP/interface for the primary listener when supported | Actual bind inside container/OS |
| `server.port` | Primary Connector port | Host-port mapping and ingress/service ports |
| `server.servlet.context-path` | Web application Context path | Actual URL and proxy rewrite |
| `server.tomcat.threads.max` | Maximum Tomcat processing threads in the corresponding setup | Whether a shared/custom Executor changes behavior |
| `server.tomcat.threads.min-spare` | Target spare threads | JVM threads and memory headroom |
| `server.tomcat.max-connections` | Connector connection limit | TCP connections differ from active requests |
| `server.tomcat.accept-count` | Connection-accept backlog | OS backlog is not a Servlet work queue |
| `server.tomcat.connection-timeout` | Connector/read timeout per protocol | Not a JDBC query timeout |

### 4.1. Connectors Differ from Sessions

A Connector governs **how requests reach the application**. A session is data whose lifecycle lives in the **Servlet Context/Manager**; adding a second Connector usually **does not create a separate session store** if both connectors enter the same Context/Manager. Conversely, two JVM replicas using the same port and cookie name **do not automatically share session state**.

### 4.2. HTTP/2, Keep-Alive, and Worker Threads

One TCP connection can carry multiple requests over time; with HTTP/2 it can multiplex concurrent streams. Tomcat NIO supports non-blocking socket processing, yet does not automatically turn synchronous servlets/JDBC into non-blocking I/O. Hence `maxConnections`, `maxThreads`, active request count, and JDBC pool size are distinct resources and limits.

Raising `maxThreads` to "cure" JDBC pool exhaustion may simply create more threads waiting on `DataSource.getConnection()`. Inspect CPU, request latency, Executor saturation, and downstream connection pools together.

### 4.3. Setting a Context Path Does Not Change the Port

If the app has MVC mapping `/api/items` and Context path `/orders`, the direct URL is:

~~~http
GET /orders/api/items HTTP/1.1
Host: 127.0.0.1:8080
~~~

If ingress strips or duplicates the prefix, the public URL can differ. A 404 in this situation does not prove the Connector is not listening.

## 5. Adding a Second Connector via `TomcatServletWebServerFactory`

Some applications require an extra internal HTTP listener or an HTTPS endpoint on a different port. Spring Boot has no universal `server.ports=[8080,9090]` property to serve one servlet app over two HTTP Connectors. Use an **additional Tomcat Connector** only when genuinely required and with explicit network controls.

### 5.1. Example Creating a Second Listener on Loopback

~~~java
package com.example.orders.config;

import org.apache.catalina.connector.Connector;
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ExtraConnectorConfiguration {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
            extraConnector() {
        return factory -> {
            Connector connector = new Connector(
                    "org.apache.coyote.http11.Http11NioProtocol");
            connector.setPort(9091);
            connector.setScheme("http");

            boolean boundToLoopback =
                    connector.setProperty("address", "127.0.0.1");
            if (!boundToLoopback) {
                throw new IllegalStateException(
                        "Cannot configure extra connector address");
            }
            factory.addAdditionalTomcatConnectors(connector);
        };
    }
}
~~~

Meaning and constraints:

- `server.port=8080` still controls the **primary Connector**; the snippet adds a TCP HTTP Connector on port 9091 to embedded Tomcat.
- `127.0.0.1` suits a same-network-namespace experiment; in Kubernetes or containers, loopback is not reachable from a Pod/sidecar in another network namespace. Choose the interface per real architecture and firewall/security policy.
- `Connector.setProperty("address", ...)` delegates down to the protocol handler depending on version; **verify** the actual socket with OS/HTTP checks rather than assuming error-free Java execution means it bound as intended.
- **All routes of the same embedded web app can be served via the additional Connector**, not just `/actuator/health`. Never open an unencrypted listener on a public interface thinking it "only exposes health."
- The Java class above does not run standalone: a Spring Boot servlet app and matching Tomcat dependency are required.

### 5.2. Conditional Configuration

When adding a Connector for only one environment, you can pair `@ConditionalOnProperty` with validated configuration properties rather than hardcoding everywhere. Conceptual example:

~~~yaml
app:
  extra-connector:
    enabled: false
    port: 9091
~~~

`app.extra-connector.*` is a **user-defined** namespace, not properties Spring Boot natively recognizes. To make it work, you need `@ConfigurationProperties` or code reading and applying the values. Where possible, keep it disabled by default and enable only via approved configuration.

### 5.3. Why Not Use an Additional Connector to "Make an Actuator-Only Port"?

An additional Connector on the same Tomcat normally maps to the same Engine/Host/Context; it **does not separate webapp endpoint permissions by port**. If the goal is a dedicated management listener, Spring Boot Actuator offers `management.server.port` when supported, creating a separate management web context. You still must protect it with authentication, authorization, and network policy.

~~~yaml
management:
  server:
    port: 9092
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
~~~

Illustrative config: for `prometheus` to work, Actuator and the appropriate registry dependency are required, and **exposure does not equal authorization**. Management port 9092 must never be opened publicly simply because it is labeled "management."

### 5.4. If an HTTP→HTTPS Redirect Is Needed

One pattern uses a primary HTTPS listener and a secondary HTTP listener solely for redirects; however, **adding an HTTP Connector does not automatically create redirects**. You must configure secure scheme/port, Servlet security constraints, proxy/ingress redirects, or appropriate handlers, and test redirects across all routes.

In many architectures, handling HTTP→HTTPS at trusted ingress is easier to control than opening an extra HTTP listener inside the embedded JVM. Do not set `redirectPort` assuming all requests redirect automatically; Tomcat uses it only under matching security constraints.

## 6. TLS and HTTP/2 for Connectors

### 6.1. A Primary HTTPS Connector

If Tomcat terminates TLS directly, Spring Boot can configure a keystore:

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: file:/run/secrets/server-tls.p12
    key-store-type: PKCS12
    key-store-password: LAB_ONLY_REPLACE_WITH_SECRET
  http2:
    enabled: true
~~~

Lab sample; real keystores, certificates, private keys, and passwords must come from secret management with protected access. Certain Spring Boot versions also support **SSL bundles** for certificate management; use APIs/metadata matching your version.

Notes:

- `server.ssl.*` primarily affects the Spring Boot-configured Connector; **do not assume** the additional Connector from section 5 automatically inherits all SSL settings.
- HTTP/2 over TLS requires compatible ALPN/TLS/JDK and client support. Setting `server.http2.enabled=true` does not guarantee clients actually negotiate `h2`.
- Multiple SSL connectors, virtual hosts, and certificate rotation require tested customization and lifecycle handling—not merely calling `setScheme("https")`.
- `connector.setSecure(true)` or `setScheme("https")` **does not establish a TLS handshake**. HTTPS requires a properly configured protocol handler and `SSLHostConfig`/certificates.

### 6.2. TLS Termination at the Reverse Proxy

~~~mermaid
flowchart LR
    C[Client HTTPS] --> P[Trusted Ingress TLS]
    P -->|HTTP or mTLS/private HTTPS| T[Tomcat Connector]
    T --> V[Valve pipeline]
    V --> APP[Servlet application]
~~~

When TLS terminates at ingress, `server.ssl.enabled` may be unnecessary on the backend HTTP listener if your security architecture allows it. Still, Tomcat needs to know the **public request's** scheme, host, and port if the app generates absolute redirects, callback URLs, or `Secure` cookies.

### 6.3. Adding a Secondary HTTPS Connector Is More Complex Than Opening HTTP

For an additional HTTPS Connector, you must configure `SSLHostConfig`, certificates/keys, protocols/ALPN, and cipher suites compatible with the Tomcat version rather than copying legacy attributes into `Connector.setProperty` arbitrarily. Prefer framework-supported SSL Bundle APIs where appropriate; if complex multi-HTTPS listeners are required, consult Tomcat `SSLHostConfig` docs and ops requirements before writing a customizer.

Never copy private keys into Java source or log secrets. Test HTTPS using `openssl s_client` or an authorized HTTP client, verifying public hostname certificates, SNI, and negotiated protocol.

### 6.4. Configuration Scope Across Multiple Connectors

| Setting | Affects All Connectors? | What to Do |
|---|---|---|
| Context/session cookie | Usually applies to the same served Context | Test per listener and public URL |
| Engine/Context Valve | Inside the shared pipeline at its level | Verify requests pass those levels |
| Listener port/bind address | Per Connector | Inspect every socket |
| TLS/`SSLHostConfig` | Per Connector or TLS host config level | Test handshake per port |
| HTTP/2/ALPN | Per protocol handler/Connector | Test negotiation separately |
| Timeouts/keep-alive | Can differ per Connector | Do not assume extra Connectors inherit defaults |
| Proxy/ingress exposure | Depends on routing/network | Network policy, firewall, ingress rules |

**Remember:** adding a Connector does not create a new servlet app, yet it can create **a new entry path** into the same app, potentially bypassing authentication/auth proxies placed on the primary path if the network is unprotected.

## 7. What Is a Valve in Tomcat?

A Valve is a component of the **Catalina pipeline** that can process a request before/after the next component inside an Engine, Host, or Context. Depending on type, a Valve can read/modify request metadata, record access logs, reject requests, or perform other container-level actions.

~~~mermaid
flowchart TD
    N[Connector and Coyote processing] --> E[Engine pipeline]
    E --> HV[Host pipeline]
    HV --> CV[Context pipeline]
    CV --> F[Jakarta Servlet Filters]
    F --> S[Servlet / Spring MVC DispatcherServlet]
    S --> F
    F --> CV
    CV --> HV
    HV --> E
~~~

Conceptual diagram; the real pipeline includes specialized basic Valves at each container level and may contain authentication/realm/caching/error valves. A request **rejected at the Connector/parser or TLS layer** may never enter Engine/Context; no Valve is guaranteed to observe every TCP/TLS failure.

### 7.1. How Does a Valve Differ from a Filter?

| Property | Tomcat Valve | Servlet Filter |
|---|---|---|
| API | Tomcat Catalina-specific | Jakarta Servlet standard |
| Attached at | Engine, Host, Context pipeline | Web application / URL, dispatcher mappings |
| Timing | Can run before the Servlet filter chain | After the request maps to a webapp |
| Scope | Engine/Host/Context level | Per Filter registration in the app |
| Portability | Tightly coupled to Tomcat | Generally portable across Servlet containers |
| Use cases | Access logging, trusted proxy handling, container-level policies | Request IDs, app-level authentication, body validation, MDC |
| Compatibility | Check Tomcat version/native API | Check Servlet/Jakarta API version |

When functionality belongs wholly to the business/web application, prefer **Filters/Spring Security filter chain** to reduce coupling to Tomcat internals. Use Valves for genuinely container-level capabilities or Tomcat-specific requirements.

### 7.2. Engine, Host, and Context Valves

- **Engine Valve:** affects the Engine pipeline, potentially covering multiple Hosts/Contexts within the same Engine.
- **Host Valve:** applies to a specific Host, useful for virtual host/access policies.
- **Context Valve:** applies to one web application, usually the natural scope for embedded Spring Boot.

Spring Boot's factory exposes helpers like `addEngineValves(...)`, `addContextValves(...)`, and `addContextCustomizers(...)`. Complex Host-level config may require dedicated customizers/mechanisms; do not invent a `server.tomcat.host.valve` property if Spring Boot does not declare one.

## 8. Adding an `AccessLogValve` via API

Spring Boot provides `server.tomcat.accesslog.*`; consider using properties first before manually adding objects.

~~~yaml
server:
  tomcat:
    accesslog:
      enabled: true
      directory: logs
      prefix: access-safe.
      suffix: .log
      pattern: '%t %m %s %D'
~~~

The pattern above **intentionally omits** raw URL paths/queries, Authorization/Cookie headers, and users: in systems carrying tokens/PII in URLs, `%r`, `%q`, `%U`, or `%{Authorization}i` risk logging secrets. Set retention/permissions and confirm the effective directory in embedded runtime; a relative `logs` directory is not necessarily `$CATALINA_BASE/logs` of an external install.

### 8.1. Adding a Context `AccessLogValve` in Java

When logic/attribute-based configuration exceeds what properties express:

~~~java
package com.example.orders.config;

import org.apache.catalina.valves.AccessLogValve;
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class SafeAccessLogConfiguration {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
            safeAccessLogValve() {
        return factory -> {
            AccessLogValve valve = new AccessLogValve();
            valve.setDirectory("logs");
            valve.setPrefix("access-safe.");
            valve.setSuffix(".log");
            valve.setRotatable(true);
            valve.setPattern("%t %m %s %D %{safeRoute}r %{requestId}r");
            factory.addContextValves(valve);
        };
    }
}
~~~

**Pick one access log mechanism:** if `server.tomcat.accesslog.enabled=true` is set while a customizer adds another `AccessLogValve`, the app may write **two entries** per request. Check all Valves across Engine/Host/Context as well as proxy access logs.

`%{safeRoute}r` and `%{requestId}r` read **request attributes**—only safe if generated by server-side code without copying raw client-controlled paths/headers. If a Filter did not run because the request was rejected early, these attributes may be absent; do not fall back to raw URLs.

### 8.2. Illustrative `RequestIdFilter`

~~~java
package com.example.orders.web;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;

public final class RequestIdFilter implements Filter {

    @Override
    public void doFilter(ServletRequest input, ServletResponse output,
                         FilterChain chain)
            throws IOException, ServletException {
        HttpServletRequest request = (HttpServletRequest) input;
        HttpServletResponse response = (HttpServletResponse) output;

        String id = UUID.randomUUID().toString();
        request.setAttribute("requestId", id);
        response.setHeader("X-Request-ID", id);
        chain.doFilter(request, response);
    }
}
~~~

This snippet **only defines the Filter**; it does not register it yet. In Spring Boot use `FilterRegistrationBean` or a supported framework registration mechanism rather than assuming any `Filter` implementation class is auto-discovered. With async dispatch, MDC/correlation context needs separate propagation; if populating MDC, clean up in `finally`.

### 8.3. Registering the Filter in Spring Boot

~~~java
import com.example.orders.web.RequestIdFilter;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;

@Configuration(proxyBeanMethods = false)
public class WebFilterConfiguration {

    @Bean
    FilterRegistrationBean<RequestIdFilter> requestIdFilterRegistration() {
        FilterRegistrationBean<RequestIdFilter> bean =
                new FilterRegistrationBean<>();
        bean.setFilter(new RequestIdFilter());
        bean.addUrlPatterns("/*");
        bean.setOrder(Ordered.HIGHEST_PRECEDENCE);
        return bean;
    }
}
~~~

In a Spring MVC app, the **route template** is only known after `HandlerMapping` selects a handler. To log `safeRoute`, read it from framework metadata once routing completes or set a bounded route code inside a controller/interceptor, ensuring the attribute is written before `AccessLogValve` finalizes the entry. Do not copy `request.getRequestURI()` raw into `safeRoute`.

### 8.4. Access Log at Engine or Context?

A Context `AccessLogValve` focuses on requests entering that Context. To observe requests that fail to map to the application, consider Engine/Host access logging as needed. However, requests failing HTTP parsing or TLS handshakes **may never reach the Engine**, so separate Connector/proxy metrics and logs are still needed; placing a Valve higher up does not guarantee visibility into all TCP events.

## 9. `RemoteIpValve` and Forwarded Headers

When TLS terminates at a reverse proxy, Tomcat may see scheme `http`, remote address as the proxy IP, and an internal local port. `RemoteIpValve` interprets forwarded headers **within trusted proxy boundaries**, giving downstream components accurate configured client-facing addresses and schemes.

### 9.1. Preferred Approach: Spring Boot Property

~~~yaml
server:
  forward-headers-strategy: native
~~~

In several Spring Boot + Tomcat configurations, `native` uses Tomcat's native handling (such as `RemoteIpValve`). `framework` uses Spring Framework's handler. **Never enable both blindly**: double processing of forwarded headers or mismatched trust boundaries can cause redirect loops, wrong client IPs, and security flaws.

### 9.2. Adding `RemoteIpValve` via API When Custom Policy Is Needed

~~~java
package com.example.orders.config;

import org.apache.catalina.valves.RemoteIpValve;
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class TrustedProxyConfiguration {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
            trustedProxyValve() {
        return factory -> {
            RemoteIpValve valve = new RemoteIpValve();
            valve.setRemoteIpHeader("x-forwarded-for");
            valve.setProtocolHeader("x-forwarded-proto");
            // Illustrative only: one ingress IP in a lab network.
            valve.setInternalProxies("10\\.0\\.0\\.10");
            factory.addEngineValves(valve);
        };
    }
}
~~~

Because this is a **Java string**, regular expression backslashes must be escaped (`\\`) properly. Real values must match your trusted proxy topology rather than copying a lab regex to production. Ensure ingress **strips/overwrites client-supplied forwarded headers**, and Tomcat is not directly reachable publicly on any listener where attackers could inject fake headers.

**Choose only one strategy:** if manually attaching a custom `RemoteIpValve`, check `server.forward-headers-strategy` to prevent a second `RemoteIpValve`. Also test `Forwarded` vs. `X-Forwarded-*`, multi-hop proxies, IP trust lists, `Secure` cookies, and URL redirects.

### 9.3. Why Should You Not Trust All Proxies?

If you let Tomcat trust `X-Forwarded-For: 127.0.0.1` from the Internet, attackers can spoof client IPs, corrupting audits, rate limiting, or IP-based authorization logic. Similarly, a spoofed `X-Forwarded-Proto: https` can skew redirects, cookies, and security assumptions.

Trust policy must start from actual network access: who can reach the Connector, which proxies add headers, whether proxies strip spoofed user headers, and whether any path bypasses the proxy.

## 10. Custom Valves and Lifecycle Responsibilities

Tomcat-managed Valves are Catalina pipeline components with version-specific lifecycles and internals. When writing a custom Valve, account for:

- Thread safety: **a single Valve instance can handle many requests concurrently**.
- Never store mutable per-request data in instance fields.
- Never retain `Request`/`Response` or `HttpSession` past request completion.
- Never block all requests with slow I/O inside a Valve.
- If logging, never log request bodies, cookies, or credentials.
- Support dispatch/error/async paths as intended.
- Clean up resources on Context/Engine stop/restart.
- Respect Valve ordering and never accidentally skip `getNext().invoke(...)`.

### 10.1. Example Safe Duration-Measuring Valve

~~~java
package com.example.orders.tomcat;

import jakarta.servlet.ServletException;
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import org.apache.catalina.connector.Request;
import org.apache.catalina.connector.Response;
import org.apache.catalina.valves.ValveBase;

public final class DurationValve extends ValveBase {

    public DurationValve() {
        super(true);
    }

    @Override
    public void invoke(Request request, Response response)
            throws IOException, ServletException {
        long started = System.nanoTime();
        try {
            getNext().invoke(request, response);
        } finally {
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);
            // Emit safe metrics: duration + status/route code
            // instead of logging raw query/header/body.
            recordDuration(elapsedMs, response.getStatus());
        }
    }

    private static void recordDuration(long elapsedMs, int status) {
        // Illustrative hook; integrate MeterRegistry in a real application.
    }
}
~~~

This snippet illustrates Tomcat's API, not a complete server. `getNext()` must exist in a properly wired pipeline; metrics backends can fail or add overhead, so production code must prevent metrics from failing requests. Async callbacks can finish after `invoke` returns, so **measuring duration around `invoke` may not equal full end-to-end async request time**; use async-aware HTTP server metrics when needed.

### 10.2. Registering a Custom Context Valve

~~~java
@Bean
WebServerFactoryCustomizer<TomcatServletWebServerFactory>
        durationValveCustomizer() {
    return factory -> factory.addContextValves(new DurationValve());
}
~~~

This snippet assumes bean/customizer imports are present. Do not register the same Valve instance into multiple pipelines unless designed for reuse, and avoid duplicate timers/logging when the framework already emits HTTP metrics.

### 10.3. Do Not Replace Spring Security with Arbitrary Valves

A Valve can block requests at the container level, yet **does not integrate natively** with Spring Security's authentication context, CSRF, method security, or route authorization. Use the Spring Security filter chain for application authn/authz; a Valve should only supplement at the container layer for specific needs.

## 11. HTTP Session Lifecycle in Embedded Tomcat

When an app calls `request.getSession(true)` or a framework requires a session, the Servlet container may issue an `HttpSession` and session identifier. With cookie-based tracking, the identifier is usually sent via `Set-Cookie` and returned by the browser in `Cookie`. Subsequent requests look up the session via the **Manager of the matching Context**.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Embedded Tomcat
    participant M as Session Manager / store
    participant A as Servlet application
    B->>T: GET /orders/cart (no session cookie)
    T->>A: Servlet request
    A->>M: getSession(true)
    M-->>A: new session and ID
    A-->>T: response with updated state
    T-->>B: Set-Cookie: APPSESSION=<opaque-id>; Secure; HttpOnly
    B->>T: GET /orders/cart with Cookie
    T->>M: Lookup by session ID
    M-->>T: Existing session or missing/expired
    T->>A: Request with session context
~~~

The diagram illustrates cookie-based tracking: Tomcat does not automatically create a session for **every** HTTP request; if an app is stateless and never touches session mechanisms, no session may exist. The cookie holds only an **identifier**, typically not the entire server-side `HttpSession` object state.

### 11.1. Sessions Differ from Authentication

A session stores client state; authentication verifies identity and grants authority. An existing session does not mean the user is logged in. With Spring Security, session ID creation/rotation, security context, and session fixation protection depend on security configuration. Never place role/permission decisions in a session and skip required server-side checks.

### 11.2. Session Expiration

A session can expire after inactivity (`maxInactiveInterval`), via explicit `invalidate()` on logout, or via Manager/store eviction policies. **Timeout is normally an inactivity timeout**, not necessarily an absolute lifetime or token expiry. If business rules require an absolute login lifetime, enforce a separate policy at the application/security layer; `maxInactiveInterval` alone will not enforce it.

Tomcat session expiration may run via a background cycle or on access, depending on the Manager/implementation; do not expect objects to be purged at the exact millisecond the timeout expires.

### 11.3. Concurrent Requests Sharing One Session

A user may send two AJAX requests carrying the same session. Servlet containers can process them on separate threads, so **objects stored in a session are not inherently thread-safe**. For example, storing an `ArrayList` and mutating it across concurrent requests can trigger race conditions, lost updates, or errors.

For mutable session state, prefer small, immutable state or properly scoped synchronization; with distributed stores, understand concurrent update/versioning semantics. Never place a mutable JDBC `Connection` inside a session.

## 12. Session Properties in Spring Boot

Example `application.yml`:

~~~yaml
server:
  servlet:
    session:
      timeout: 30m
      persistent: false
      tracking-modes: cookie
      cookie:
        name: APPSESSION
        http-only: true
        secure: true
        same-site: lax
        path: /orders
~~~

Illustrative config for Spring Boot versions supporting these keys. Verify your version and **actual public URLs**:

| Property | Goal | Things to Watch |
|---|---|---|
| `server.servlet.session.timeout` | Max inactivity interval | Container may round to minutes; verify actual |
| `persistent` | Local Tomcat session persistence when supported by runtime | Does not equal a distributed shared store |
| `tracking-modes` | How the Servlet container tracks sessions | Prefer `COOKIE`, avoid URL rewriting containing session IDs |
| `cookie.name` | Session cookie name | Not a security barrier between two apps sharing domain/path |
| `cookie.http-only` | Prevents typical JavaScript from reading the cookie | Does not stop automatic sending or CSRF |
| `cookie.secure` | Browser sends cookie only over secure channels | Needs external HTTPS and accurate proxy topology |
| `cookie.same-site` | Cross-site cookie behavior | `Lax`/`Strict`/`None` per login/SSO workflows |
| `cookie.path` | Cookie URL path scope | Not a strict security boundary across apps on the same origin |

If unsure whether `same-site` or `tracking-modes` is supported in a Boot minor version, check configuration metadata and test `Set-Cookie`. YAML parsing cleanly is not proof a property bound.

### 12.1. Timeout and Units

Declaring:

~~~properties
server.servlet.session.timeout=30m
~~~

normally expresses 30 minutes of inactivity. The Servlet Context API `setSessionTimeout(int)` uses **minutes**, whereas `HttpSession.setMaxInactiveInterval(int)` uses **seconds**; never copy the number `30` between these two APIs without converting units.

Setting very short timeouts like a few seconds may hit Tomcat/Spring Boot rounding or minimum/default rules; verify `getMaxInactiveInterval()` and expiry behavior in the lab.

### 12.2. Cookie Path and `context-path`

If the app runs under `/orders`, cookie `Path=/orders` usually ensures browsers send it only to URLs under that prefix. If the public URL changes to `/api/orders` via ingress rewrite, test:

- What URL does the browser actually see and which cookie `Path` is sent?
- Is the backend Context path `/orders` or `/`?
- Does another app share the same cookie name/path/domain?
- Do login redirects, logout, and callback endpoints still receive the cookie?

Setting `Path=/` can send the cookie more broadly than needed; setting it too narrowly can drop sessions on certain routes. Cookie path **must not be treated as security isolation** in place of host separation and authz.

### 12.3. How to Choose `SameSite`?

| Value | General Effect | Risks / Tradeoffs |
|---|---|---|
| `Strict` | Cookie sending restricted on cross-site navigations | May break some login/SSO/return flows |
| `Lax` | Usually suitable for many webapps using top-level navigation | Does not replace CSRF defenses |
| `None` | Allows cross-site use cases | Modern browsers usually require `Secure`; higher CSRF risk without controls |

Browser rules evolve across versions; test live against OAuth/OpenID Connect, iframes, cross-origin POSTs, and mobile webviews. **`SameSite` is not a full substitute for CSRF tokens/Origin checks**, especially when valid cross-site flows exist.

### 12.4. `Secure` Cookies Behind TLS Termination

When the public site uses HTTPS while ingress connects to Tomcat over internal HTTP, setting `secure: true` protects cookies from browsers without needing the embedded Connector to terminate TLS itself. However, the app still needs accurate forwarded scheme/host handling to emit redirects/links/cookies and must reject spoofed headers.

**Do not enable `server.forward-headers-strategy=native` just to fix one cookie while ignoring ingress trust policy.**

### 12.5. Cookie Name and Session Collisions

Two applications on the same host/cookie domain can collide if sharing cookie name and path. A distinct name like `APPSESSION` helps differentiate, yet attackers or browsers can still send multiple cookies of the same name with different paths. Control domain/path, session ID entropy, host separation, and authentication; renaming the cookie **does not prevent session hijacking by itself**.

## 13. Changing Session Settings via `ServletContextInitializer`

Spring Boot supports `ServletContextInitializer` to configure the Servlet context at initialization time:

~~~java
package com.example.orders.config;

import jakarta.servlet.SessionCookieConfig;
import jakarta.servlet.ServletContext;
import org.springframework.boot.web.servlet.ServletContextInitializer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ServletSessionConfiguration {

    @Bean
    ServletContextInitializer sessionInitializer() {
        return (ServletContext context) -> {
            context.setSessionTimeout(30); // minutes
            context.setSessionTrackingModes(
                    java.util.EnumSet.of(
                            jakarta.servlet.SessionTrackingMode.COOKIE));

            SessionCookieConfig cookie = context.getSessionCookieConfig();
            cookie.setName("APPSESSION");
            cookie.setHttpOnly(true);
            cookie.setSecure(true);
            cookie.setPath("/orders");
        };
    }
}
~~~

Points to note:

1. `ServletContext`/`SessionCookieConfig` APIs have **invocation timing restrictions**: they must be configured during application initialization before the context completes. Calling them from a Controller while the server is running can throw `IllegalStateException` or have no effect.
2. Context path/cookie path must match public routing. Do not hardcode `/orders` when deploying under multiple paths without config.
3. If both `server.servlet.session.*` and `ServletContextInitializer` change the same value, verify ordering and **source of truth**; prefer simple properties and use code only when needed.
4. `setSessionTimeout` takes **minutes** in the Servlet API; `HttpSession.setMaxInactiveInterval` takes **seconds**.
5. Additional attributes such as `SameSite` can use Spring Boot properties or Tomcat `CookieProcessor` where appropriate; `SessionCookieConfig` API availability depends on the Servlet version.

### 13.1. When to Choose an Initializer?

Prefer it when applying logic from validated application config, coordinating session tracking with other registrations, or implementing initialization rules portable across Servlet containers. Do not write a `ServletContextInitializer` merely to set a property already supported by the framework.

## 14. Customizing the Tomcat Context Directly

For certain Tomcat-specific settings, you can use `TomcatServletWebServerFactory.addContextCustomizers(...)`.

~~~java
package com.example.orders.config;

import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ContextSessionConfiguration {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
            contextSessionCustomizer() {
        return factory -> factory.addContextCustomizers(context -> {
            context.setSessionTimeout(30); // Tomcat Context uses minutes
            context.setSessionCookieName("APPSESSION");
        });
    }
}
~~~

This is an **alternative** to the corresponding configurations in sections 12–13, not something to enable all at once. Here `Context` is `org.apache.catalina.Context`, not Spring's `ApplicationContext`.

### 14.1. Customizer Ordering Issues

Spring Boot runs configuration binding, factory customizers, Servlet Context initialization, and Tomcat context preparation in framework-defined order. If multiple components alter session timeout/cookie name, **the final value depends on application order**. Something working on one Boot minor version does not guarantee identical ordering across another.

Operational guidance:

- Use a single primary configuration approach whenever possible.
- If overriding is unavoidable, define bean ordering explicitly and verify the effective value.
- Test `Set-Cookie`, session creation/timeout, and JMX/session manager state.
- Document in code review which parameters are Tomcat-specific.

### 14.2. `CookieProcessor` and `SameSite` in Tomcat

Tomcat has `org.apache.tomcat.util.http.Rfc6265CookieProcessor` to process cookies and `SameSite` options. Programmatic usage on supported Tomcat versions:

~~~java
factory.addContextCustomizers(context -> {
    org.apache.tomcat.util.http.Rfc6265CookieProcessor processor =
            new org.apache.tomcat.util.http.Rfc6265CookieProcessor();
    processor.setSameSiteCookies("lax");
    context.setCookieProcessor(processor);
});
~~~

This snippet assumes `factory` is a `TomcatServletWebServerFactory`. **Do not** install a `CookieProcessor` just to set session cookie `SameSite` when `server.servlet.session.cookie.same-site` already suffices; `CookieProcessor` can alter how Tomcat handles **many other cookies**, not only session cookies. Test interactions with Spring Boot cookie customization and ordering.

### 14.3. Replacing the Session `Manager` via API

A Tomcat `Context` has a `Manager` (such as `StandardManager` or `PersistentManager`) managing session lifecycle and storage. Customizing the `Manager` may be needed for legacy migrations, yet it is a deeper intervention than properties:

- It can replace the default manager initialized by Boot/Tomcat.
- You must verify the session ID generator, expiration/background processing, persistence, classloader serialization, and shutdown behavior.
- It can conflict with Spring Session or a framework-specific session resolver.
- If using a shared session store, protect credentials, TTL, consistency, and outage behavior.

**Never create a new `Manager` after the Context is running** just to change a timeout; doing so can drop active sessions. Stick to lifecycle APIs/Context customizers and integration tests.

## 15. Per-Request Session Configuration: When Is It Needed?

`HttpSession` lets you adjust the inactivity timeout **for a specific session**:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

public final class SessionTimeoutService {

    public void shortenForSensitiveFlow(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.setMaxInactiveInterval(5 * 60); // seconds
        }
    }
}
~~~

This is an intentional choice: changing the session timeout affects every request sharing that session, not just one endpoint. With Spring Session/external stores, check the implementation's repository expiration semantics and session mutation persistence. Never use a short session timeout as a substitute for OAuth token or reset token expiry/revocation.

### 15.1. Checking a Session Without Creating One

~~~java
HttpSession existing = request.getSession(false);
if (existing != null) {
    int seconds = existing.getMaxInactiveInterval();
    // Log only safe classifications/values; never log the session ID.
}
~~~

`request.getSession(false)` checks whether a session exists **without forcing creation of a new session**. Calling `getSession(true)` inside a health check or a global Servlet Filter for every request can spawn massive numbers of unnecessary sessions, bloating heap/Redis traffic and emitting needless cookies.

### 15.2. Timeout Is Not an Absolute Deadline

If a user stays continuously active, the inactivity timeout resets per session access semantics. Business rules requiring users to re-authenticate after 12 hours regardless of activity need an absolute lifetime/re-authentication policy in the application/security layer; `maxInactiveInterval` alone will not satisfy that requirement.

## 16. Session Fixation, Logout, and Identifier Protection

A session ID is a **bearer credential** in many systems: anyone holding a valid ID can use that session unless other controls block them. Thus protecting transport and browser cookies is vital yet insufficient alone.

### 16.1. Rotating Session ID After Authentication

The Servlet API supports `HttpServletRequest.changeSessionId()` when a session exists. In applications using Spring Security, rely on the framework's **session fixation protection** rather than rolling your own login flow that bypasses CSRF/security context handling.

Illustrative Servlet API snippet:

~~~java
import jakarta.servlet.http.HttpServletRequest;

public final class SessionSecurity {

    public void rotateAfterAuthentication(HttpServletRequest request) {
        if (request.getSession(false) != null) {
            request.changeSessionId();
        }
    }
}
~~~

Invoke only at the designed successful-authentication step; do not rotate the ID on every request. Audit session-id-change events if required by business compliance, yet **never log the old or new session ID value**.

### 16.2. Logout

~~~java
var session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
~~~

In Spring Security, framework logout handlers can also clear security contexts, cookies, CSRF state, and remember-me tokens. Do not replace the entire workflow with a bare `invalidate()` call if other credentials remain valid.

### 16.3. Do Not Put Session IDs in URLs

The Servlet API includes URL rewriting mechanisms like `response.encodeURL(...)`, and legacy environments used `;jsessionid=...` when cookies were unavailable. Putting session IDs in URLs risks leakage in browser history, proxy/access logs, `Referer` headers, analytics, and support tickets.

Prefer `SessionTrackingMode.COOKIE` in appropriate webapps; confirm URLs do not contain session IDs when cookies are disabled. Rare apps requiring cookieless operation must perform a dedicated threat assessment rather than turning on URL rewriting by default for compatibility.

### 16.4. Do Not Mistake `Secure`/`HttpOnly`/`SameSite` for Authz

- `Secure` protects browser transmission over matching HTTPS channels.
- `HttpOnly` reduces browser JavaScript access to cookies, yet does not block all XSS/CSRF.
- `SameSite` limits certain cross-site cookie transmissions.
- `Path`/`Domain` control cookie scoping.

None of these attributes replace server-side authentication, authorization, session rotation, TLS, and CSRF defenses.

## 17. Local Session Persistence: Has Limitations

Standalone Tomcat offers Manager options that save sessions across stop/restart under specific lifecycles. Spring Boot offers session persistence options **when supported by the version and embedded container**:

~~~yaml
server:
  servlet:
    session:
      persistent: false
~~~

By default treat in-memory sessions as lost on process crash/restart unless persistence is configured and **tested in practice**.

### 17.1. Persistence Across Restarts Is Not HA

Serializing sessions to local disk and restoring them when the same instance restarts **does not solve**:

- Node deletion along with its ephemeral filesystem/container.
- Traffic shifting to another replica.
- Rolling deploys running parallel versions with different session classes/schemas.
- Disk full/permission denied errors.
- Abrupt failures without a clean shutdown.

If choosing local persistence, verify the file store directory, permissions, serialization, shutdown behavior, integrity, and retention. Session objects may hold PII/credentials; those files must be protected. Never mount a shared directory across multiple Tomcat Managers assuming concurrent reads/writes are safe.

### 17.2. Specifying the Store Directory

Some Spring Boot versions expose `server.servlet.session.store-dir` alongside persistent mode. Verify the **exact property/version** and runtime location: embedded temp directory, writable volume, log/backup placement, and permissions. Never manually edit `SESSIONS.ser` while Tomcat is running.

### 17.3. Session Serialization Can Fail

If objects placed in `HttpSession` are not serializable, or hold references to file handles, Spring beans, sockets, JDBC connections, executors, or classloaders, serialization can fail or produce unusable data after redeploy. Even when implementing `Serializable`, schema/`serialVersionUID` compatibility across releases must be checked.

Rather than storing huge object graphs, prefer small state/stable IDs or an external store with an explicit serialization contract.

## 18. Multiple Replicas: Sticky Sessions, Tomcat Cluster, or Spring Session?

A Spring Boot app running two instances:

~~~mermaid
flowchart TD
    C[Browser with APPSESSION cookie] --> LB[Load balancer]
    LB --> A[Tomcat instance A]
    LB --> B[Tomcat instance B]
    A --> MA[In-memory Session Manager A]
    B --> MB[In-memory Session Manager B]
    MA -.->|Not automatically shared| MB
~~~

If the first request creates a session on A, the next request hitting B **does not find the same state by default**, even when both nodes share cookie name, code, port, and session timeout. An intentional choice is required.

| Solution | Pros | Limitations |
|---|---|---|
| Local session + sticky routing | Simple, no extra store | Node failure/rebalance loses state; harder rolling deploys |
| Local persistence | Can recover on the same node/volume | Provides no cross-node sharing |
| Tomcat clustering/session replication | Native Tomcat capability | Complex clustering, serialization, failover, networking |
| **Spring Session with external repository** | Spring Session manages lifecycle, shared storage when configured | Adds Redis/DB dependency, serialization, TTL, security |
| Stateless auth/session-less API | Scales replicas easily when appropriate | Credential lifecycle, revocation, and CSRF/authorization tradeoffs |

**Choose one session authority** and know the actual implementation. Do not assume enabling Spring Session simultaneously keeps Tomcat `StandardManager` synced across both places; Spring Session normally wraps Servlet request session access via its own filter/repository.

### 18.1. Spring Session with Redis: Architecture Example

~~~mermaid
flowchart LR
    B[Browser] --> LB[Ingress]
    LB --> A[Spring Boot A]
    LB --> C[Spring Boot B]
    A --> SA[Spring Session filter/repository A]
    C --> SC[Spring Session filter/repository B]
    SA --> R[(Redis session store)]
    SC --> R
~~~

With Spring Boot 3.x and compatible dependency management, a Gradle build might add the corresponding libraries:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")
}
~~~

This is a **fragment**; the project needs the Spring Boot plugin, repositories, Java toolchain, and Redis client config. Depending on Spring Boot/Spring Session version, auto-configuration may rely on classpath and properties, or require declaring the repository via annotation/config. Adding the dependency alone is not enough if Redis cannot connect.

Illustrative lab environment config:

~~~yaml
spring:
  data:
    redis:
      host: redis.internal.test
      port: 6379
server:
  servlet:
    session:
      timeout: 30m
      cookie:
        http-only: true
        secure: true
        same-site: lax
~~~

Never put production Redis credentials in source. For Redis outside the trust boundary, ensure TLS/authentication, network ACLs, resource limits, high availability, and monitoring. If Redis slows down or goes down, **session-dependent requests can suffer** even when Tomcat workers are free.

### 18.2. Is Redis TTL Identical to Session Timeout?

Session expiry can involve `maxInactiveInterval`/TTL and how the repository refreshes access times. Do not assume exact second-level TTL matches if the repository uses cleanup jobs/expiry events or auxiliary keys. Test in staging:

1. Create a session.
2. Send a follow-up request after an interval and confirm state persists.
3. Wait past the inactivity timeout and confirm the session is no longer valid.
4. Restart one Tomcat node while keeping Redis up and test session continuity.
5. Test Redis outages, storage eviction, and failover behavior.

### 18.3. Session Serialization and Rolling Deploys

If the session store holds serialized Java objects, version A may fail to read objects written by version B when schemas/classnames change. Prefer compact session structures, managed serializer/schema versioning, and backward compatibility across rolling deployments.

Never store full domain entities, JPA lazy proxies, Spring beans, DB connections, or file handles in sessions. Moving to an external session store **does not automatically resolve** object-model coupling or deserialization risks.

### 18.4. When Is Stateless Better?

For machine-to-machine APIs or stateless JWT-based services, creating an `HttpSession` may be unnecessary. Still, token validation, revocation, clock skew, audience/scope, key rotation, and authorization must all be managed. "Stateless" does not mean skipping logging/auditing/security.

## 19. Tomcat Session `Manager` and Customization Limits

In Tomcat, a `Manager` belongs to a `Context`. With embedded Spring Boot, a default Context Manager usually handles sessions unless replaced by a framework.

### 19.1. Aspects of the `Manager`

- Generating high-entropy identifiers and validating session IDs.
- Storing and looking up sessions by ID.
- Tracking access/inactivity, expiration, and invalidation.
- Holding attributes, state size, and memory usage.
- Persistence if the `Manager` is configured and supported.
- Metrics like active session count, expired sessions, max active/processing.

Do not confuse this component with the **Tomcat Manager** webapp (deploying/undeploying WARs), nor with Spring Boot Actuator.

### 19.2. What Are the Risks of Replacing the `Manager`?

For special use cases, Tomcat's `Context.setManager(...)` accepts a `Manager` constructed via API before the Context starts. However:

1. Replacement timing must fall in the right lifecycle window.
2. The `Manager` must initialize alongside the Context and session ID generator.
3. Some managers have dedicated store/serialization/cluster settings.
4. Swapping the `Manager` once the server is already serving requests can **lose or break existing sessions**.
5. It may conflict with Spring Session and custom session wrappers.

If you only need cookie name, timeout, and `SameSite`, **you do not need to replace the `Manager`**. If you need multi-replica session sharing, evaluate Spring Session/external repositories before building a Tomcat cluster manager yourself.

### 19.3. Active Sessions Do Not Equal Active Users

A single user can hold multiple devices and multiple sessions; a session can be anonymous; clients can reject cookies or bots can spawn many sessions. Thus `activeSessions=5000` does not mean 5,000 logged-in users. Use metrics with clear definitions, and never export session IDs as labels.

### 19.4. Session Size and Heap

If 10,000 sessions each retain an object graph averaging 50 KiB, the logical payload totals roughly **488 MiB** before object/class/Manager/GC overhead. This is an illustration rather than exact sizing, as shared references and object layouts differ.

If the app holds full order lists, cached reports, or large linked graphs in sessions, live heap after GC can climb. With Redis, memory shifts to the store rather than disappearing; monitor serialization size, network transfer, eviction, and latency.

## 20. Session Timeout and Store Behavior When the App Slows or Stops

In production, session behavior interacts with request latency, JVM pauses, thread pools, networks, and databases:

- **GC pauses:** can prolong request processing; do not automatically reset absolute session TTL policies.
- **Tomcat worker saturation:** requests bearing valid cookies can wait too long and expire before processing.
- **Session store timeout:** if Redis/DB fails to respond, the app may return 5xx; never silently spawn a brand-new empty session discarding prior state.
- **Rolling deploy:** a draining node must finish requests using sessions or support safe client retries.
- **Clock/TTL discrepancies:** nodes and stores may handle time differently; ensure consistent time and expiry semantics.

### 20.1. Session Store Timeout Is Not HTTP Connector Timeout

Tomcat's `server.tomcat.connection-timeout=20s` does not configure Redis read timeouts, JDBC borrow timeouts, or HTTP responses from a session repository. Every dependency needs its own timeout/circuit-breaker and failure policy.

### 20.2. Session Creation Causes Memory Pressure

If a filter or health endpoint always calls `getSession(true)`, the service can allocate vast numbers of unneeded sessions. With local Tomcat sessions, that consumes heap and drives GC pressure; with Redis, it amplifies writes and TTL keys. Gate session creation in controllers/security layers; for stateless APIs, configure security context/session creation appropriately.

## 21. Two Connectors on One App: Are Sessions Shared?

Suppose:

~~~text
Connector A: http://127.0.0.1:8080/orders/
Connector B: http://127.0.0.1:9091/orders/
Same Tomcat Engine/Host/Context and same Session Manager
~~~

Browser cookie matching **does not distinguish TCP ports**. A cookie with matching domain/path can be sent by the browser to both ports on the same host; in this lab example sharing the same Context/Manager, both can reference the same server-side session.

**Major risk:** if port B is unencrypted HTTP and browsers send a session cookie without `Secure`, the session identifier can leak in transit. With `Secure`, browsers normally withhold cookies over HTTP, though loopback/localhost has exceptions across browsers. Never treat a loopback lab as an Internet security model.

### 21.1. Aspects to Test

- Cookie `Secure`/`Path`/`Domain` after logging in via Connector A.
- Whether port B is reachable from the Internet/sidecars/cluster network.
- Whether port B bypasses ingress auth/WAF/TLS/rate limiting.
- If `X-Forwarded-Proto` arrives, which Connector is permitted to trust it?
- Do absolute redirects point to the wrong host/port?
- Do requests on B share the same Context/Manager or hit a custom Host?

If the actual goal is isolated administration, prefer a **secured management application context/port** or platform health check rather than treating a secondary Connector as a "security partition."

### 21.2. WebSockets and HTTP/2

Listeners can differ in WebSocket upgrade, TLS/ALPN, and HTTP/2 support. A session during a WebSocket handshake depends on browser cookie/security policies and implementation; do not equate session lifetime with WebSocket connection lifetime. Under HTTP/2, multiple streams on one TCP connection can still share the same application session; do not bound sessions by max TCP connections.

## 22. Configuring Actuator and Metrics for Connectors/Sessions

Metrics verify that runtime not only "started" but behaves properly under load.

| Group | Observations | Meaning |
|---|---|---|
| HTTP latency | p50/p95/p99, RPS, 4xx/5xx | Request SLOs across Connectors |
| Connector/thread pool | Current/busy threads, open connections, timeouts | Capacity/queueing |
| Access log | Rate/status, duration, request ID | Investigation and audit without logging secrets |
| Valve behavior | Count/latency, normalized forwarded client address | Whether the Valve is actively applying |
| Local sessions | Active/expired sessions, session timeouts | Heap and session retention |
| Spring Session repository | Store latency, failed operations, Redis connections, key TTL | HA session dependency |
| JVM | Heap/GC pauses, CPU/memory, threads | Tomcat's headroom to process and hold sessions |

Spring Boot Actuator/Micrometer can provide JVM, Tomcat, and HTTP server metrics depending on dependencies/version/enablement. Certain Tomcat session/connector metrics require the MBean registry or matching instrumentation; **do not assume every metric name appears automatically**.

### 22.1. Metric Names and Cardinality

Example metric:

~~~text
http.server.requests{method="GET",route="/orders/{id}",status="200"}
~~~

This is an illustrative format, not a fixed metric name across all Micrometer/OTel versions. **Never place session IDs, raw URLs, emails, access tokens, or `JSESSIONID` in labels.** Session IDs have high cardinality and are sensitive credentials.

### 22.2. Securing Actuator

Management endpoints can leak operational details, environment, bean configs, or heap dumps if exposed improperly. When using `management.server.port`, protect both network access and Spring Security authorization. Never open `/actuator/env` or `/actuator/heapdump` publicly just to inspect sessions.

### 22.3. JMX Validation

Tomcat exposes MBeans for `ThreadPool`, `GlobalRequestProcessor`, and `Manager`/`Context` depending on version and embedded JMX registration. If using an exporter, verify **actual object names and attributes**; do not write dashboards assuming standalone naming stays unchanged. With multiple Connectors, separate metrics by port/protocol and instance.

## 23. Consolidated Configuration for a Spring Boot App

This is a **reference baseline**, not a complete production manifest:

~~~yaml
server:
  address: 0.0.0.0
  port: 8080
  servlet:
    context-path: /orders
    session:
      timeout: 30m
      persistent: false
      tracking-modes: cookie
      cookie:
        name: APPSESSION
        http-only: true
        secure: true
        same-site: lax
        path: /orders
  tomcat:
    threads:
      max: 200
      min-spare: 20
    max-connections: 8192
    accept-count: 100
    accesslog:
      enabled: true
      directory: logs
      pattern: '%t %m %s %D'

# Use only when the app sits behind trusted ingress.
server.forward-headers-strategy: native

management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

**Sample limitations:**

- A `Secure` cookie requires testing under a public HTTPS scheme. If a lab runs only HTTP, browsers may not return the cookie as expected; do not disable `Secure` in production to "fix" tests.
- `server.forward-headers-strategy=native` is valid only when proxy trust policy and header normalization are designed and verified.
- `server.tomcat.accesslog.enabled=true` already creates an access logger; **do not add a second `AccessLogValve`** via code from section 8.
- This sample **does not** add Connector 9091, enable TLS on primary Tomcat, or configure a shared session store.
- `management.endpoints.web.exposure.include` controls exposure only, **not** authentication/authorization.
- When moving to Spring Session, verify TTL/cookie settings and version-specific auto-configuration; do not assume `persistent: false` governs the Redis store.

### 23.1. Checking Syntax and Precedence

In YAML, placing a dotted property name directly like `server.forward-headers-strategy` can still bind via Spring Boot property rules; however, to prevent scattered config sources, a clean tree without **repeating the `server` key** is easier to review. For production, merge cleanly:

~~~yaml
server:
  forward-headers-strategy: native
  port: 8080
  servlet:
    session:
      timeout: 30m
~~~

These two snippets **illustrate syntax**, not a recommendation to declare keys twice. Do not copy both blocks into the same file with duplicate keys expecting identical parser/merge behavior everywhere.

### 23.2. Minimal Java Customizer Layout

When needing **one** internal Connector and **one** custom Valve, organize code by responsibility:

~~~text
config/
  ExtraConnectorConfiguration.java
  SafeAccessLogConfiguration.java
  TrustedProxyConfiguration.java
  ServletSessionConfiguration.java
~~~

These filenames are structural examples; **do not create those files inside this lesson repo**. Never enable both `SafeAccessLogConfiguration` and `server.tomcat.accesslog.enabled=true`. Never enable `TrustedProxyConfiguration` alongside native forwarded-header auto-configuration that spawns a second Valve.

### 23.3. Establishing Authoritative Ownership

| Configuration | Preferred Owner |
|---|---|
| Default port/timeout/session policy | Spring Boot configuration |
| Uncommon extra port | Typed application configuration + customizer |
| TLS at ingress | Ingress secret/routing policy |
| TLS at Tomcat | Spring Boot SSL config/SSL Bundle/Tomcat `SSLHostConfig` |
| Session Redis credentials | Secret manager + Spring Redis client |
| HTTP access logging | Tomcat accesslog config or one single Valve |
| Trusted proxy list | Platform ingress policy and Tomcat/framework trust settings |
| JVM heap/GC | Deployment JVM options, not Connector properties |

## 24. Hands-On Exercise: Verifying Connectors and Sessions

Perform exercises only on **authorized Tomcat/Spring Boot staging or lab environments**. Never create unbounded sessions, expose public management/extra ports, or send real cookies/credentials to test endpoints.

### 24.1. A Lab Controller for Inspecting Sessions

~~~java
package com.example.orders.lab;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/lab/session")
public class SessionLabController {

    @PostMapping("/start")
    public Map<String, Object> start(HttpServletRequest request) {
        HttpSession session = request.getSession(true);
        session.setAttribute("testState", "started");
        return Map.of(
                "active", true,
                "maxInactiveIntervalSeconds",
                session.getMaxInactiveInterval());
    }

    @GetMapping("/inspect")
    public Map<String, Object> inspect(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return Map.of("active", false);
        }
        return Map.of(
                "active", true,
                "hasTestState",
                session.getAttribute("testState") != null,
                "maxInactiveIntervalSeconds",
                session.getMaxInactiveInterval());
    }

    @PostMapping("/end")
    public Map<String, Object> end(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }
        return Map.of("ended", true);
    }
}
~~~

This Controller is **for lab use only**; never expose it in production. It returns neither session IDs nor cookie values, only booleans and timeouts. If the app uses Spring Security/CSRF protection, POST requests require tokens or appropriate test mechanisms; **never disable CSRF in production** just to make `curl` work.

### 24.2. Starting the Application

In staging assume the server runs on `8080` with Context `/orders`:

~~~bash
java -jar orders.jar --server.port=8080
~~~

Illustrative command only. If the port is occupied by another process, Tomcat cannot bind; inspect the exact error and OS listeners rather than picking an arbitrary production port.

### 24.3. Checking Primary and Additional Connectors

With the loopback extra Connector `9091` from section 5:

~~~bash
# Inspect TCP listeners in a Linux lab environment
ss -ltn

# Primary Connector
curl --silent --show-error --include \
  http://127.0.0.1:8080/orders/lab/session/inspect

# Extra Connector (same namespace loopback)
curl --silent --show-error --include \
  http://127.0.0.1:9091/orders/lab/session/inspect
~~~

If the extra Connector binds `127.0.0.1`, tests from another host/container may fail to connect even though the server works fine. **Port 9091 serves the exact same app** in this illustrative setup: you will see the full route, not just a health endpoint. If you truly want health-only, use a different management architecture.

### 24.4. Checking Session Creation and Cookie Flags

In an appropriate HTTPS staging environment, create a cookie jar to test:

~~~bash
# Cookie jar holds ONLY dummy lab session; protect file and delete after lab.
curl --silent --show-error \
  --cookie-jar ./lab-session-cookies.txt \
  -X POST \
  https://staging.example.test/orders/lab/session/start

curl --silent --show-error \
  --cookie ./lab-session-cookies.txt \
  https://staging.example.test/orders/lab/session/inspect

curl --silent --show-error \
  --cookie ./lab-session-cookies.txt \
  -X POST \
  https://staging.example.test/orders/lab/session/end
~~~

**Never use real user cookies.** The `lab-session-cookies.txt` file is still a test session credential—do not commit it, paste it into chat/tickets, and delete it safely afterward. With Spring Security, POST requests may require CSRF tokens and an authenticated test client; do not disable protections in production.

When inspecting the HTTP `Set-Cookie` header in browser dev tools, verify name, `Path`, `Secure`, `HttpOnly`, and `SameSite`. Never copy the session ID value into logs or shared documents.

### 24.5. Measuring Session Timeout

Try:

1. Create a session and inspect `maxInactiveIntervalSeconds`.
2. Send no requests for longer than the configured lab timeout.
3. Send `/inspect` with the old cookie.
4. Confirm the session is no longer active or the repository expired it per policy.
5. Repeat while sending periodic requests within the timeout to verify inactivity reset behavior.

With an external session store, TTL/repository eviction scheduling can cause slight real-world drift past expiry; know your implementation's exact semantics.

### 24.6. Testing Session Failover

Run two Spring Boot instances A and B with matching cookie domain/path yet **two local managers**:

- Create a session on A.
- Send a request carrying that cookie to B.
- Verify B does not automatically read A's state.

Then in a separate lab enable **Spring Session shared repository** and retest. Never use real customer sessions or deploy two versions with incompatible serializers.

### 24.7. Testing for Zero Session ID Leaks

Inspect all log sinks:

- Tomcat `AccessLogValve` and Nginx/ingress.
- Spring MVC/application logs.
- Distributed tracing/APM.
- Error responses.
- Metric labels.

Ensure `%{Cookie}i`, `%{JSESSIONID}c`, raw `Set-Cookie`, or session IDs never appear in centralized logs. You may test with completely inert synthetic canaries—never real credentials.

## 25. Hands-On Exercise: Valves and Forwarded Headers

### 25.1. Testing `AccessLogValve`

1. Enable `server.tomcat.accesslog.enabled=true` **or** add the Java Valve, never both at once.
2. Send a request with a dummy canary query parameter:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:8080/orders/lab/session/inspect?token=LAB_CANARY_NOT_A_SECRET'
~~~

3. Locate the entry in the actual sink and verify it logs only timestamp/method/status/duration, **never the canary query**.
4. Test 200/404 status requests and verify accurate HTTP status logging.
5. Verify no older Valve logs raw `%r` or `%q`.

Never put real tokens in URLs; even HTTPS does not prevent endpoints/proxies from logging query strings.

### 25.2. Testing `RemoteIpValve` in Staging

Configure a genuinely trusted ingress, send a public HTTPS request, and check:

- Does the scheme inside the app reflect external HTTPS?
- Do redirect URLs use the right hostname/port?
- Are `Secure` cookies and OAuth callbacks correct?
- Do logs record the remote IP per trust chain rather than forged input?

Send a forged `X-Forwarded-For` from **a client outside the trusted proxy**; confirm ingress strips/overwrites it and Tomcat does not let clients spoof internal IPs. On directly exposed connectors, verify how the Valve handles non-proxied requests.

### 25.3. Checking Valve Order and Duplication

In staging, inspect:

1. How many `AccessLogValve` instances actually exist across Engine/Host/Context?
2. How many `RemoteIpValve` or framework forwarded-header filters are active?
3. Is the Filter-generated request ID available by the time access logging runs?
4. Are exceptions/timeouts and 404s logged at the right level?
5. For async requests, does a custom timing Valve truly measure the full lifecycle?

If a single request creates two access log entries or client IPs are parsed twice, fix component count and order before raising log verbosity.

## 26. Troubleshooting Connectors, Valves, and Sessions

| Symptom | Possible Hypotheses | How to Verify Before Fixing |
|---|---|---|
| `Address already in use` at startup | Primary/extra Connector port collision or another process | `ss -ltn`, PID/container port mapping |
| `server.port` changes yet extra port stays same | Extra Connector hardcodes `setPort` | Check customizer and actual listeners |
| Added Connector unreachable externally | Bound to loopback, firewall/network policy, container mapping | Compare bind address and namespace |
| Secondary port serves every route | Connectors enter the same Context | Expected behavior; enforce network/authorization controls |
| HTTP on secondary listener does not redirect | Missing proxy redirect/security constraint | Inspect HTTPS routing and redirect mechanism |
| `setScheme("https")` yet TLS handshake fails | Missing real `SSLHostConfig`/certificate | Inspect listener TLS, keystore, protocol handler |
| `server.ssl.*` affects primary yet not extra port | SSL config does not auto-apply to extra Connectors | Inspect per-Connector SSL config |
| HTTP/2 not negotiated | TLS/ALPN/JDK/Connector mismatch | Run `curl -v --http2`/check ALPN and protocol |
| HTTP 404 despite port listening | Wrong Context path/proxy rewrite | Call `/orders/...` directly per mapping |
| Access log written twice per request | Both property and Java customizer create `AccessLogValve` | List active Valves and output sinks |
| Query/token leaked in logs | Pattern `%r`/`%q` or proxy logs | Audit each sink, remove raw input |
| Request ID missing in access log | Filter did not run, wrong dispatcher/order, early rejection | Check Context pipeline, filter registration, error paths |
| Remote IP remains ingress IP | Native strategy disabled or trust config mismatch | Check runtime Valve, network chain, `X-Forwarded-For` |
| Clients can spoof remote IP | Ingress fails to sanitize forwarded headers | Test spoofing in staging, fix trust boundary |
| HTTP↔HTTPS redirect loop | Scheme/forwarded headers mishandled or processed twice | Check proxy and Spring Boot strategy/Valve count |
| `Secure` cookie missing | Cookie config unbound or overwritten by framework | Inspect HTTP `Set-Cookie` over public HTTPS flow |
| Cookie not sent to route | `Path`/`Domain`/`SameSite`/`Secure` mismatch | Browser dev tools, public path, cross-site flow |
| Session lost when hitting another node | Unshared local sessions | Test A→B routing, stickiness, store |
| Session lost after restart | In-memory Manager/ephemeral files | Check persistence/Redis config, node lifecycle |
| `java:comp/env` missing resource | JNDI not set up, not a Session Manager bug | Inspect naming/`ContextResource` separately |
| Session expires too early | Wrong timeout units/clock/persistence/Redis TTL | Check `getMaxInactiveInterval()`, actual TTL/store behavior |
| Session never expires | App refreshes every call, background polling, huge timeout | Check access timeline, `maxInactiveInterval`, repository TTL |
| JSP page 404 after context change | Different MVC route/resource/packaging | Verify JSP support and Context path |
| Tomcat Manager 404 | Embedded JAR does not deploy Manager automatically | Use orchestration/Actuator appropriately |
| Spring Boot property does not bind | Wrong property name for Boot version | Check configuration metadata, startup logs, effective values |
| Java customizer never runs | Bean outside component scan, wrong server factory | Check app context, condition report, dependencies |
| `ServletContextInitializer` fails to set cookie | Misregistered or invoked past initialization | Check startup lifecycle, actual `Set-Cookie` |
| Valves run yet metrics are missing | Instrumentation/MBeans off or empty custom metric hook | Check Micrometer/JMX config, metric registry |
| Active session metric differs from user count | Anonymous/multi-device/expired sessions | Check metric definition and auth/user mapping |
| Redis session timeouts spike | Network/pool/store saturation | Check Redis client timeouts, pool, health, TTL |
| OOM under high session count | Oversized object graph/session cache | Inspect heap/GC/session counts, retained objects |

### 26.1. When Spring Boot Creates the Wrong Server

If the project uses Spring WebFlux/Netty or excluded the Tomcat starter, a `WebServerFactoryCustomizer<TomcatServletWebServerFactory>` bean may not run or affect the actual server. Check the dependency graph and startup logs to verify the **real embedded server** before debugging `server.tomcat.*` properties.

### 26.2. When the Controller Sees One Session Yet a Custom Valve Sees Another

A Tomcat Valve running before Servlet filters may not see application-set request attributes or interact with framework-specific session wrappers as expected. If Spring Session replaces `HttpSession` at the filter level, **reading/mutating Tomcat Manager sessions inside a Valve is unlikely to match the session seen by Controllers**. For app-level session semantics, use Servlet Filters/interceptors at the proper point or Spring Session APIs instead of relying on container internal request details.

### 26.3. When Customizer Order Becomes Unpredictable

Multiple beans customizing Connectors/Contexts can run in varying orders via `@Order`/`Ordered` or framework setup. Do not mix three configuration mechanisms for one value hoping order survives upgrades. Sustainable fix: pick **one owner** per setting and write an integration test verifying effective behavior.

## 27. Case Study: Adding a Health Port Accidentally Opened the Entire App

A team had:

~~~text
Public ingress HTTPS -> Tomcat 8080 -> /orders/**
Internal monitoring network -> Tomcat 9091
~~~

They added Connector 9091 assuming it was a "health-only port." Result:

- `GET /orders/actuator/health` returned health.
- `GET /orders/api/orders` **was also served by Tomcat on 9091**.
- Ingress WAF/authentication applied only on path 8080, leaving 9091 unprotected.

**Architectural mistake:** an additional Connector merely adds a port to the same Engine/Context; it creates no path-level access-control boundary.

### 27.1. Root Cause Analysis

~~~mermaid
flowchart LR
    IN[Public Ingress with auth/WAF] --> A[Connector 8080]
    MON[Internal network] --> B[Connector 9091]
    A --> CTX[Same Spring Boot Context]
    B --> CTX
    CTX --> API[All mapped application endpoints]
~~~

Separating listeners without separating security contexts creates a bypass path. If port 9091's network policy is loose, attackers can skip the ingress authentication layer. Depending on the app, Spring Security may still protect internal routes, yet you must never rely on that when auth lives only at ingress.

### 27.2. Better Design Approaches

1. If only readiness/liveness is needed: use framework/platform health probes and minimal exposure without adding an unnecessary listener.
2. If a separate management port is required: consider `management.server.port`, protecting both network and Spring Security for the management application context.
3. If an additional Connector is strictly required: restrict bind/network, audit every URL, review WAF/auth policy, and drop the "health-only" assumption.
4. Test via public, internal, and ingress-bypass paths within authorized scope.

### 27.3. Verification Test Proving the Flaw

In a lab, run:

~~~bash
curl -i http://127.0.0.1:8080/orders/lab/session/inspect
curl -i http://127.0.0.1:9091/orders/lab/session/inspect
~~~

If both map to the lab Controller, that proves **they share the same Context**. Never expose port 9091 to the Internet hoping route mappings restrict themselves.

## 28. Case Study: Sessions Vanishing When Scaling from One to Three Replicas

A Spring Boot MVC app previously ran on one Tomcat JVM. After scaling to three replicas, users occasionally had to log in again and shopping carts "disappeared" while the session cookie name stayed identical.

### 28.1. Hypotheses

| Hypothesis | Verification Check |
|---|---|
| Sessions are local to each JVM | Compare A→B requests and per-node `activeSessions` |
| Load balancer lacks stickiness or dropped stickiness | Trace routing/sticky cookie policy |
| Spring Session/Redis not enabled | Check runtime beans/repository/storage metrics |
| Redis works yet TTL is too short | Check key TTL, session repository timings |
| Cookie `Path`/`Domain`/`SameSite` wrong | Check browser dev tools and public routes |
| `Secure` cookie missing behind proxy | Check `Set-Cookie` over HTTPS ingress and trust settings |
| Rolling deploy serializer incompatibility | Check app versions/schemas/session errors |
| App creates a new session on every request | Trace session creation paths, filter/controller code |
| Auth session fixation/rotation misconfigured | Check Spring Security events and config |

### 28.2. Do Not Use "Increase Timeout" as a Universal Fix

When sessions are fragmented across local Managers, raising `server.servlet.session.timeout` from 30 minutes to 4 hours **does not let B see A's sessions**. If cookies are not sent due to a wrong `Path`, raising timeout is equally useless.

### 28.3. Fix the Root Cause

If requirements demand sessions survive replica failure, select a shared repository/HA solution and test TTL, consistency, serialized schemas, and Redis outages. If simple scaling with easily recreated state suffices, sticky sessions may work when node-crash session loss is acceptable. Document the tradeoff clearly in SLOs and UX.

## 29. Case Study: The Same Client IP Logged Differently

In staging, ingress logs showed client network `203.0.113.20` (documentation example address), yet Spring Boot/Tomcat access logs recorded `10.0.0.10`—the ingress IP. A developer added `RemoteIpValve` in code even though `server.forward-headers-strategy=native` was already enabled.

Afterward, several redirects used the wrong scheme and remote addresses became hard to explain.

### 29.1. Investigation Steps

1. Identify all trusted proxies the request traverses.
2. Confirm whether ingress strips/overwrites `X-Forwarded-*`/`Forwarded` from the Internet.
3. Check whether Boot's native strategy already created a Tomcat `RemoteIpValve`.
4. Check whether another manual Valve or framework `ForwardedHeaderFilter` exists.
5. Check the trust list/regex against **the direct hop IP** connecting to Tomcat.
6. Send real requests through ingress and lab requests to the direct listener to compare behavior.

### 29.2. Proper Fix

Pick a single trusted forwarded-header handling mechanism, remove the duplicate processor, and align trust policy with topology. If a direct Connector is exposed, close the bypass before trusting forwarded headers. Retest absolute redirects, `Secure` cookies, and audit logs after fixing.

Never set `setInternalProxies(".*")` loosely to "allow any valid IP": that trusts attacker-supplied forwarded headers if the Connector is reachable from untrusted networks.

## 30. Migrating from Standalone Tomcat Config to Spring Boot

An old `server.xml` might contain:

~~~xml
<Service name="Catalina">
    <Connector port="8080" maxThreads="200" />
    <Engine name="Catalina" defaultHost="localhost">
        <Valve className="org.apache.catalina.valves.RemoteIpValve"
               remoteIpHeader="x-forwarded-for"
               protocolHeader="x-forwarded-proto" />
        <Host name="localhost" appBase="webapps">
            <Valve className="org.apache.catalina.valves.AccessLogValve"
                   pattern="%t %m %s %D" />
        </Host>
    </Engine>
</Service>
~~~

And an old Context descriptor:

~~~xml
<Context>
    <Manager className="org.apache.catalina.session.StandardManager"
             maxActiveSessions="-1" />
</Context>
~~~

These are illustrative snippets, not complete safe configurations; do not set `maxActiveSessions=-1` as a production recommendation. With embedded Spring Boot, build a decision table:

| Legacy Capability | New Ownership Layer | Approach |
|---|---|---|
| Primary HTTP port | Embedded web server | `server.port` |
| Secondary HTTP | Additional Connector | `addAdditionalTomcatConnectors` + network policy |
| Worker threads | Connector/Executor | `server.tomcat.threads.max` or supported customizer |
| Reverse proxy IP/scheme | Trusted network boundary + Tomcat/Framework | `server.forward-headers-strategy` or one `RemoteIpValve` |
| Access log | Tomcat Valve | `server.tomcat.accesslog.*` or one programmatic Valve |
| Session timeout | Servlet context | `server.servlet.session.timeout` |
| Cookie name/`Secure`/`HttpOnly`/`SameSite` | Servlet/session config | `server.servlet.session.cookie.*` |
| Session persistence | Context `Manager` or Spring Session | Bounded local persistence or external repository |
| Dynamic WAR deployment | CI/CD/process orchestrator | Artifact/image rollout instead of enabling Manager |
| Public TLS | Ingress or embedded Connector | One clear certificate owner |

### 30.1. Do Not Translate XML Verbatim into Java

Embedded Tomcat does not automatically read `conf/server.xml` from old installations. Writing code to recreate every Engine/Host/Realm/Valve without asking if it is still needed increases coupling and upgrade risk. Drop obsolete components; prefer framework properties and sound security/HA design.

### 30.2. Do Not Mix External WAR and Embedded Java Execution

If one Spring Boot project builds as an executable WAR **and** deploys onto external Tomcat:

- Under `java -jar app.war`, embedded factory/customizers can run.
- When deployed as a WAR into external Tomcat, server/Connectors already exist; **do not expect `server.port` or `addAdditionalTomcatConnectors` to alter external `server.xml`**.
- App-level Servlet session policies/configs may still apply in some contexts, yet you must test container/application config order and avoid colliding with external `context.xml`/`Manager` settings.

Document the deployment mode explicitly in docs and integration tests; never use an executable-mode test result to sign off on external mode.

## 31. Post-Startup Configuration Verification Workflow

Reading `application.yml` and declaring "configured" is insufficient. Verify **four layers**:

~~~mermaid
flowchart LR
    SRC[Properties and Java code] --> APP[Spring Boot binding/customizers]
    APP --> JVM[Effective Tomcat/JVM components]
    JVM --> NET[Listening sockets and HTTP behavior]
    NET --> OBS[Metrics, logs and session validation]
~~~

### 31.1. Step 1 — Identify Process and Artifact

On the authorized host/container, check:

~~~bash
# Linux lab: JVM processes if JDK tools are installed
jcmd -l

# Actual listening ports
ss -ltn
~~~

Do not infer a Tomcat version from `/opt/apache-tomcat` when the app runs an executable JAR carrying its own `tomcat-embed-core`. Use the build dependency tree/SBOM and safe startup logs to determine the actual version.

### 31.2. Step 2 — Check HTTP Listeners

~~~bash
curl --silent --show-error --include \
  http://127.0.0.1:8080/orders/lab/session/inspect

curl --silent --show-error --include \
  http://127.0.0.1:9091/orders/lab/session/inspect
~~~

Test only in a lab where `SessionLabController` is registered. Distinguish HTTP `404` (wrong path/route) from `connection refused` (listener/network issue).

### 31.3. Step 3 — Verify Config Binding and Customizers

- Verify property names against Boot configuration metadata for the exact version.
- Confirm the `WebServerFactoryCustomizer` bean is inside component scan.
- If using `@ConditionalOnProperty`, confirm the condition actually matched.
- Read startup logs and actuator config reports **within authorized scope**.
- Verify ports, threads, valves, and session behavior with real tests without printing credentials/keystores.

Never expose `/actuator/env` publicly or dump all configuration values just to "debug." Those endpoints can leak sensitive data.

### 31.4. Step 4 — Test Errors/Timeouts

In staging, send synthetic 200/404/500 requests and check:

- Does the access log record entries with accurate status/duration?
- Are there one or two entries?
- Are query/header canaries leaked?
- Do Context/Engine Valves process the intended request groups?
- Are there pre-Servlet errors that Valves miss?
- For async requests, does a custom duration Valve measure the full request?

If correlation is needed, use a server-generated request ID with strict format validation rather than logging full URLs or session IDs.

### 31.5. Step 5 — Verify Sessions in a Real Browser

Cookie `Secure`/`SameSite` behavior depends on browsers and cross-site contexts; do not rely solely on `curl`. Test login/logout/refresh flows, redirects, iframes/SSO if used, `Path`/`Domain`, and behavior during a node rolling restart. Test one browser session across both public ingress and related routes.

### 31.6. Step 6 — Verify Performance and Capacity

A customizer changing `maxThreads`/`maxConnections` can shift saturation behavior. Measure under a consistent request workload:

- CPU quotas/throttling and GC pauses.
- Connector busy threads, connection counts, queues/rejections.
- JDBC/Redis connection pool pressure.
- Session count/size/TTL.
- p95/p99 latency and error rate.

Do not declare raising the thread pool a success simply because CPU sits idle: threads may be waiting on Redis/DB while tail latency worsens.

## 32. Production Runbook When Changing Connectors, Valves, or Session Policy

### 32.1. Before Making Changes

1. Identify environment and component owner: embedded Tomcat, ingress, Spring Security, Spring Session, or Redis.
2. Capture baseline: active listeners, JVM/Tomcat versions, session creation/expiry, p99 latency, and errors.
3. Explicitly record the change goal and **what must not change** (e.g., do not expose extra app routes to the Internet).
4. Audit code/property sources to avoid duplicate Valves or two session Managers.
5. Analyze impact on existing sessions, cookies, load balancers, clients, and firewall rules.
6. Prepare integration tests, canary rollout, and rollback.

### 32.2. When Adding a Connector

- Bind the right interface/port; not every `0.0.0.0` listener is appropriate.
- Enforce firewall/NetworkPolicy/Service/Ingress rules so auth/WAF cannot be bypassed.
- If HTTPS, test certificates, trust chains, SNI, and protocols/ALPN.
- Test primary and secondary ports on normal traffic, 4xx/5xx errors, and graceful shutdown.
- Monitor CPU/threads/connections when traffic hits the same Context from both ports.

### 32.3. When Adding a Valve

- Determine Engine/Host/Context scope.
- Ensure the Valve is thread-safe and does not block requests with long I/O.
- Verify the next Valve is invoked and errors propagate properly.
- Do not write headers/bodies/tokens to logs.
- Check for duplicate access logs, `RemoteIpValve`, and forwarded-header filters.
- Test pre-Context rejected requests, async/error dispatches, and HTTP/2 if applicable.

### 32.4. When Changing Sessions

- Verify whether storage is currently local or shared.
- Assess cookie name/path/domain impact: users may be logged out on change, and old sessions may leave cookies behind.
- Assess timeout effects on user activity, absolute auth lifetime, and long-running flows.
- With Redis, evaluate credentials/TLS, connection pools, TTL, HA, disaster recovery, and serializers.
- Test node failures/rolling deployments/session fixation protection.
- Monitor session store latency, heap usage, active sessions, and authentication errors.

### 32.5. During Canary

~~~mermaid
flowchart TD
    B[Baseline and tests pass] --> DEP[Deploy one canary instance]
    DEP --> READY[Readiness and listener/TLS checks]
    READY --> SMALL[Route controlled traffic]
    SMALL --> CHECK{Latency, errors, security, session OK?}
    CHECK -->|Yes| WIDEN[Expand rollout gradually]
    CHECK -->|No| ROLLBACK[Drain and restore previous version/config]
    WIDEN --> FINAL[Verify whole fleet and document]
~~~

Do not check only canary HTTP 200 and then push 100% of traffic. A cookie/forwarded-header change may fail only in login/cross-site flows; an additional Connector may create a bypass route only when real network paths reach the secondary port.

### 32.6. If Rollback Is Required

Rolling back code/properties does not restore invalidated sessions or changed Redis session schemas. When migrating session stores, plan compatibility, session drain/expiry, or an intentional re-login with proper communication.

For secondary Connectors, rollback must simultaneously review **Service/Ingress/NetworkPolicy/Firewall** rules so no stale port stays exposed after app changes. For TLS, credential/certificate rotation follows its own lifecycle.

### 32.7. Postmortem

Record:

~~~text
Change: Add additional Connector 9091
Expected: Internal check endpoint available
Observed: All application endpoints also exposed on 9091
Root cause: Same Tomcat Context shared by both Connectors
Mitigation: Close network access to 9091 and remove listener
Preventive control: Integration test and network security review
~~~

This is a **simulated** scenario. For a real incident, add timeline, source evidence, affected users, credential/log handling, and durable remediation plans.

## 33. Anti-Patterns to Avoid

**Anti-pattern 1 — Adding a Connector and assuming it serves only one URL.**  
An additional Connector belongs to the same server and can reach the same Context/routes. Use network controls and a proper management context.

**Anti-pattern 2 — Using `setScheme("https")` to "enable TLS."**  
Setting scheme creates neither `SSLHostConfig`, certificates, nor handshakes. Configure real HTTPS and test it.

**Anti-pattern 3 — Copying external `server.xml` or `context.xml` next to the JAR.**  
Embedded Spring Boot does not automatically read those files; configure via properties/API.

**Anti-pattern 4 — Registering the same `AccessLogValve` twice.**  
Combining `server.tomcat.accesslog.enabled=true` with a customizer adding a Valve can duplicate log entries and raise overhead/leakage risk.

**Anti-pattern 5 — Enabling `server.forward-headers-strategy=native` and adding an unchecked `RemoteIpValve`.**  
Double processing/trust mismatches can break scheme/IP/redirects/security.

**Anti-pattern 6 — Trusting all `X-Forwarded-For` headers.**  
Client-supplied headers are not true identity; trust only trusted proxies after ingress strips/overwrites incoming headers.

**Anti-pattern 7 — Replacing Spring Security's filter chain with a Valve.**  
A Tomcat Valve does not automatically integrate with session auth, CSRF, MVC routes, and method-level authorization.

**Anti-pattern 8 — Logging `Cookie` or `Set-Cookie` to debug sessions.**  
Session IDs are sensitive credentials; use request IDs and safe state flags instead.

**Anti-pattern 9 — Changing session timeout inside a Controller after a user hits an error.**  
`ServletContext` timeout can only be set during initialization; per-session `setMaxInactiveInterval` alters the entire session, not just one endpoint.

**Anti-pattern 10 — Treating `session.persistent=true` as cross-replica session sharing.**  
Local persistence may live on one node/volume only and provides no HA.

**Anti-pattern 11 — Storing large object graphs in `HttpSession`.**  
This inflates live heap, GC, network serialization, and Redis memory on shared stores.

**Anti-pattern 12 — `SessionCookieConfig.setSecure(false)` because the proxy uses HTTP backend.**  
Public HTTPS browsers still need `Secure`. Fix trust/forwarding and cookie semantics rather than stripping protection.

**Anti-pattern 13 — `SameSite=None` without `Secure` or CSRF defenses.**  
Most browsers require `Secure` for `None`, and it permits cross-site sending per policy.

**Anti-pattern 14 — Putting session IDs in URLs when browsers disable cookies.**  
URL rewriting leaks via history/`Referer`/access logs and analytics.

**Anti-pattern 15 — Treating Tomcat's Session `Manager` and Spring Session's repository as the same store.**  
The two layers have different lifecycles/metrics; reading the container `Manager` directly may miss state managed by Spring Session's filter.

**Anti-pattern 16 — Declaring a custom `TomcatServletWebServerFactory` bean without understanding its impact.**  
Custom factory beans can replace the auto-configured factory or omit defaults/auto-customizers unless handled properly. Prefer `WebServerFactoryCustomizer` for small adjustments.

**Anti-pattern 17 — Raising `maxThreads` to fix a Redis outage.**  
Blocked threads simply pile up; fix store recovery, timeouts/circuit breaking, and bounded concurrency.

**Anti-pattern 18 — Trusting config files over runtime tests.**  
A misspelled property still leaves the app on defaults; verify listeners, Servlet behavior, cookies, and metrics.

## 34. Production Checklist

### 34.1. Versions and Configuration Ownership

- [ ] Verified actual Spring Boot, embedded Tomcat, and JDK/Jakarta Servlet versions inside the artifact.
- [ ] Confirmed the app uses embedded Tomcat, not Netty/Jetty/Undertow or external WAR deployment.
- [ ] Cross-checked `server.tomcat.*` and `server.servlet.session.*` against configuration metadata of the exact Boot version.
- [ ] Separated Spring Boot properties from custom Tomcat Java code and ingress/load balancer config.
- [ ] Not expecting `server.xml`/`context.xml` from a standalone Tomcat to apply to an executable JAR.
- [ ] Every port, Valve, and session policy has a clear **source of truth** and owner.
- [ ] No duplicate customizers or conflicting overrides on the same setting.

### 34.2. Connectors and TLS

- [ ] Primary and additional ports verified via OS listeners, HTTP requests, and metrics.
- [ ] Additional Connectors have restricted bind addresses/network policies and cannot bypass ingress security.
- [ ] Clear operational justification exists for any extra listener; never assume it serves only management endpoints.
- [ ] TLS terminates at the authoritative layer with certs/keys kept out of source and logs.
- [ ] If using embedded HTTPS, `SSLHostConfig`/keystore/ciphers/ALPN are verified by real handshakes.
- [ ] HTTP/2 verified via negotiated protocol, not just an `enabled` property.
- [ ] Timeouts across Connector, proxy, and JDBC/Redis/HTTP clients are distinct by layer.
- [ ] `maxThreads`/`maxConnections`/`acceptCount` calibrated against CPU/DB capacity, never raised blindly.
- [ ] Rolling restart, readiness, and graceful drain plans cover Connector changes.

### 34.3. Valves and Proxy Headers

- [ ] Engine/Host/Context scope and execution order of every Valve are documented.
- [ ] No duplicate `AccessLogValve` or forwarded-header processing.
- [ ] `RemoteIpValve`/framework strategy uses a trusted proxy list matching network topology.
- [ ] Ingress strips/overwrites untrusted client-supplied headers.
- [ ] Verified scheme, remote address, redirect URLs, and `Secure` cookies via HTTPS ingress.
- [ ] Access logs contain no tokens, request queries, `Authorization`, `Cookie`, or `Set-Cookie`.
- [ ] Custom Valves are thread-safe with no per-request state in shared fields.
- [ ] Custom Valves introduce no I/O bottlenecks and handle errors plus `getNext()` properly.
- [ ] Application authn/authz uses Spring Security rather than homemade Valves.
- [ ] Visibility limits for pre-Servlet/Context rejections and async completion are understood.

### 34.4. Sessions and Cookies

- [ ] `server.servlet.session.timeout` is measured and understood as inactivity timeout.
- [ ] Know Servlet Context timeout uses minutes while `HttpSession.setMaxInactiveInterval` uses seconds.
- [ ] Cookie name, `Domain`, `Path`, `HttpOnly`, `Secure`, and `SameSite` match public URLs.
- [ ] Login/logout/refresh/SSO flows tested in real browsers, not just `curl`.
- [ ] Session ID rotates on authentication via the security framework.
- [ ] Logout invalidates state and related credentials, not merely sending an expired cookie.
- [ ] URL rewriting does not leak session IDs into URLs/access logs.
- [ ] Session IDs/PII never enter logs, traces, or metric labels.
- [ ] Session object graphs are kept small, avoiding mutable data races/concurrent edits.
- [ ] Explicitly distinguished local Tomcat `Manager` vs. Spring Session without mixing layers.
- [ ] Clear decision made among sticky routing, shared session store, or stateless design.
- [ ] With Spring Session/Redis: TTL, TLS/auth, outages/failover, and serialization compatibility are tested.
- [ ] Local persistence (if enabled) has proper storage permissions and is not mistaken for HA.
- [ ] Rolling deployments verify session continuity or intentionally plan for re-login.

### 34.5. Observability, Testing, and Release

- [ ] Collecting p95/p99 request latency, errors, connector/thread metrics, and session/store metrics.
- [ ] Tested startup port conflicts, SSL errors, and forwarded-header spoofing.
- [ ] Verified primary/secondary connectors serve expected app routes with proper exposure limits.
- [ ] Tested session create/inspect/expire/invalidate without leaking IDs in output.
- [ ] Tested multi-node, node shutdown, Redis outage, and serializer upgrades.
- [ ] Tested for duplicate Valves/logging and absence of sensitive query/header values.
- [ ] Tested Servlet filter registration/dispatcher/async behavior.
- [ ] Staging/canary rollout, baseline metrics, stop criteria, and rollback exist.
- [ ] Embedded Tomcat dependency patched per support/CVE policy, not just standalone external Tomcat.
- [ ] Production exposes no lab session Controllers, heapdump/env/manager endpoints, or unauthorized extra listeners.

## 35. Architectural Summary and Decision Principles

### 35.1. Choosing the Right Tool

| Need | Preferred Option | Drop to API Only When |
|---|---|---|
| Change HTTP port | `server.port` | An additional Connector or special protocol is needed |
| Tune worker threads | `server.tomcat.threads.*` | A special shared/custom Executor is used |
| Primary HTTPS listener | `server.ssl.*`/SSL Bundle | Complex multi-host/multi-cert `SSLHostConfig` is needed |
| Forwarded headers | `server.forward-headers-strategy` + trusted ingress | `RemoteIpValve` with specific trust policy is needed |
| Access logging | `server.tomcat.accesslog.*` | Engine/Context placement or custom attributes are needed |
| Business request handling | Servlet Filter/Spring MVC/Spring Security | Container-level Valve behavior is genuinely required |
| Session timeout | `server.servlet.session.timeout` | Per-session `setMaxInactiveInterval` is needed |
| Cookie `Secure`/`HttpOnly`/`SameSite` | `server.servlet.session.cookie.*` | Tomcat-specific cookie processing is required |
| Session create/invalidate | Servlet/Spring Security lifecycle | Specific reviewed integration is required |
| Session HA | Spring Session/external store or stateless design | Proven legacy Tomcat cluster requirement |
| Management endpoints | Secured Actuator | Deep Tomcat-specific management is required |

### 35.2. Flow of a Configuration Change

~~~mermaid
flowchart TD
    REQ[Requirement: new listener / Valve / session policy] --> OWNER{Which layer owns the feature?}
    OWNER -->|Spring Boot property| P[Bind and validate property]
    OWNER -->|Tomcat internal| J[Supported Java customizer/API]
    OWNER -->|Application security| A[Filter / Spring Security]
    OWNER -->|Network/TLS platform| INF[Ingress / secrets / firewall]
    P --> V[Verify effective runtime]
    J --> V
    A --> V
    INF --> V
    V --> T[Staging: HTTP, cookies, sessions, security and load]
    T --> CAN[Canary rollout with rollback]
~~~

### 35.3. Three Key Conclusions

**First — A Connector is not a webapp.** Adding Connector 9091 to embedded Tomcat can expose **the exact same routes** over a new port. TLS, bind addresses, access policies, and timeouts must be checked per Connector; never treat an extra listener as a default security boundary.

**Second — A Valve is not a Filter.** Valves reside in the Catalina pipeline (Engine, Host, or Context), while Servlet Filters belong to the webapp/framework. Use `AccessLogValve`/`RemoteIpValve` purposefully, avoiding duplicate configs and trusting spoofed forwarded headers; keep application authorization in Spring Security.

**Third — A session cookie is not a session store.** Cookies usually carry only the session identifier; data lives in the Tomcat `Manager` or Spring Session repository. Connectors in one JVM can reach the same Context/`Manager`, yet separate JVM replicas do not share sessions automatically. Cookie flags, expiration, session fixation, shared storage, and failover are distinct architectural decisions requiring testing.

Configuration is complete only when **runtime proves the intended behavior** via listener inspection, HTTP tests, cookie/TTL checks, JMX/metrics, and security review. Editing a property without observing its effect is not operational verification.

## References

- [Apache Tomcat — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): Connectors, thread/connection limits, TLS, and timeouts.
- [Apache Tomcat — Valve Component](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): `AccessLogValve`, `RemoteIpValve`, Engine/Host/Context pipeline.
- [Apache Tomcat — Manager Component](https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html): `StandardManager`, persistence, and session management.
- [Apache Tomcat — Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context, session cookies, `CookieProcessor`, and application resources.
- [Apache Tomcat — Executor Component](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html): request worker threads and shared Executors.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): session APIs, tracking, listeners, session cookie config, and filter lifecycle.
- [Spring Boot — Embedded Web Servers](https://docs.spring.io/spring-boot/reference/web/servlet.html#web.servlet.embedded-container): Tomcat customization, embedded servlet container configuration.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): `server.tomcat.*`, `server.servlet.session.*`, `server.ssl.*`.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property sources, precedence, and environment binding.
- [Spring Boot — Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html): management ports, health, metrics, and endpoint exposure.
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): lifecycle/draining during process deploys.
- [Spring Session — Reference](https://docs.spring.io/spring-session/reference/): `HttpSession` integration, Redis-backed sessions, expiration, and repository behavior.
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): session fixation, session creation, concurrent sessions, logout.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookie security, session identifiers, renewal, and expiration.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): never log session IDs, cookies, or secrets.

Code, addresses, ports, timeouts, proxy regexes, credential placeholders, and metrics in this lesson are **educational examples**, not configs verified on specific infrastructure. Before applying, verify against your **Spring Boot/Tomcat/JDK/Servlet versions, ingress topology, TLS policy, security configuration, and session store**. This lesson did not undergo academic Content QA/refactoring after writing; independent subject-matter review will be performed per the module's content creation workflow.
