# Avoiding Confusion Between Spring Boot Properties and Native Connector Attributes

A Spring Boot project can run via `java -jar app.jar` with **embedded Tomcat**, or be packaged as a `.war` and deployed onto **standalone Tomcat**. Both run modes involve Servlets, Connectors, and HTTP requests, yet **who creates the Connector and reads its configuration differs completely**. This explains a very common operational mistake: an engineer sets `server.tomcat.threads.max=300` in `application.yml`, redeploys the WAR to standalone Tomcat, and wonders why request-processing threads remain governed by `server.xml`.

This lesson belongs to the **Spring Boot** chapter of the Apache Tomcat architecture and operations module. Its goal is distinguishing **Spring Boot properties** (bound by Spring `Environment` and translated into runtime config by auto-configuration) from **native Tomcat Connector attributes** (configured via `server.xml`, Java APIs, or JMX depending on the attribute). The lesson provides a mapping table, embedded/external WAR examples, pitfalls around timeouts/units/queues, how customizers work, effective-value verification, and hands-on labs comparing both models.

**Version scope:** primary configuration examples and Java APIs use **Spring Boot 3.5** paired with **Tomcat 10.1**. Spring Boot 4.x advances the Servlet/Jakarta EE baseline and typically pairs with **Tomcat 11**; property names, APIs, and defaults can change. Verify all critical settings against *Common Application Properties*, Javadoc, and the Tomcat Configuration Reference for **the exact version being deployed**.

> **Rule of thumb:** never ask "is this property in the config file?" before answering "**which process creates the Connector and who owns it?**". A Boot property is not an automatic XML alias valid across every deployment model.

## 1. Two Distinct Configuration Mechanisms

In an embedded application, Spring Boot constructs `TomcatServletWebServerFactory`, which then configures Tomcat and its Connector from properties bound in `Environment`.

~~~mermaid
flowchart TD
    P["application.yml / environment / CLI"] --> B["Spring Boot Environment"]
    B --> C["ServerProperties / TomcatProperties"]
    C --> F["TomcatServletWebServerFactory"]
    F --> T["Embedded Tomcat"]
    T --> N["Connector + ProtocolHandler"]
    N --> R["HTTP requests"]
~~~

With standalone Tomcat, the container normally boots from `$CATALINA_BASE/conf/server.xml`. A WAR loads only as an application inside an existing Context.

~~~mermaid
flowchart TD
    X["server.xml / conf / Tomcat startup"] --> S["Standalone Tomcat Service"]
    S --> N["Connector + ProtocolHandler"]
    W["Spring Boot WAR"] --> A["Spring ApplicationContext / Servlet"]
    S --> A
    N --> A
    Y["application.yml in WAR"] --> A
    Y -. "Does not automatically alter native Connector" .-> N
~~~

These two configuration paths have **different owners**. Even though the WAR still reads `application.yml` to configure beans, databases, logging, or business logic, it does not recreate the HTTP Connector owned by the external container.

## 2. Ownership Matrix: Who Decides Each Property?

| Execution Mode | Who Creates the HTTP Connector? | Primary Configuration Location | Does `server.tomcat.*` Affect the Connector? |
|---|---|---|---|
| Boot executable JAR, embedded Tomcat | Spring Boot/Tomcat factory | `application.yml`, Boot customizers | **Yes**, for supported properties |
| Boot executable WAR run via `java -jar` | Embedded runtime started by Boot | Boot properties/customizers | **Yes**, when running in embedded mode |
| WAR deployed to standalone Tomcat | Tomcat container | `$CATALINA_BASE/conf/server.xml`, container setup | **Not directly** for the container's Connector |
| Multiple WARs in one standalone Tomcat | Tomcat container | One or more admin-managed Connectors | Individual WARs cannot alter the shared Connector |
| Boot WebFlux with Reactor Netty | Netty, not Tomcat Servlet | `server.netty.*` and Netty customizers | Tomcat properties do not apply |

**Never decide from the file extension alone.** One WAR can support both executable execution and external container deployment; check **how the process is actually launched**.

### 2.1. Real-World Scenario

A system runs:

- `orders.jar` in an OCI container started via `java -jar`: Boot creates the embedded Connector.
- `billing.war` inside `/opt/tomcat/webapps`: external Tomcat creates the Connector.
- An outer reverse proxy terminates TLS and forwards HTTP to both apps.

If both teams add `server.port=9090` in their app config files, `orders.jar` changes its embedded port, whereas `billing.war` does not change external Tomcat's port. For `billing.war`, admins must adjust the container Connector/binding or route the LB per architecture.

## 3. What Is a Spring Boot Property?

Spring Boot uses `Environment`, `ConfigurationProperties`, and auto-configuration to bind structured settings, for example:

~~~yaml
server:
  port: 8080
  tomcat:
    threads:
      max: 180
      min-spare: 16
    max-connections: 4000
    accept-count: 120
~~~

Keys like `server.tomcat.threads.max` are **Spring Boot's configuration API**, not field names natively parsed by Tomcat's XML parser.

### 3.1. What Is a Tomcat Connector Attribute?

In an external `server.xml`, a Connector might read:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           maxThreads="180"
           minSpareThreads="16"
           maxConnections="4000"
           acceptCount="120" />
~~~

Attributes like `maxThreads` or `acceptCount` belong to the **Tomcat Connector/`ProtocolHandler` API**; there is no `server.tomcat.` namespace in XML.

### 3.2. Why Don't Names Match Identically?

Spring Boot organizes settings into application-oriented groups: `server.tomcat.threads.max`, `server.tomcat.accesslog.enabled`, `server.servlet.session.*`. Tomcat organizes by `Connector`, `Host`, `Context`, `Valve`, `Engine`, and `Executor` components.

A Boot property may:

1. Map nearly directly to one Connector attribute.
2. Bind into a different Java object/component rather than the Connector.
3. Abstract multiple configuration steps.
4. Lack a 1-to-1 Connector attribute.
5. Apply only when an embedded server factory is actually constructed.

Therefore you cannot invent arbitrary keys by converting "camelCase to kebab-case and prepending `server.tomcat`."

## 4. Common Property Mapping Table

Entries below follow **Spring Boot 3.5 and Tomcat 10.1**; verify against your exact version before applying.

| Spring Boot (Embedded) | Tomcat Connector / Component | Meaning | Common Pitfall |
|---|---|---|---|
| `server.port` | `Connector port` | Default HTTP server port | External WAR does not change host port |
| `server.tomcat.threads.max` | `maxThreads` | Internal Connector worker thread cap | Shared Executor/virtual threads can make this ineffective |
| `server.tomcat.threads.min-spare` | `minSpareThreads` | Minimum idle workers | Not "min concurrent requests" |
| `server.tomcat.max-connections` | `maxConnections` | Processed connection ceiling | Not requests per second |
| `server.tomcat.accept-count` | `acceptCount` | OS-managed connection backlog | OS may alter how it is applied |
| `server.tomcat.connection-timeout` | `connectionTimeout` | Wait for initial request line after accept | Not a business request execution deadline |
| `server.tomcat.keep-alive-timeout` | `keepAliveTimeout` | Wait for next request on keep-alive | Differs from JDBC and proxy timeouts |
| `server.tomcat.max-keep-alive-requests` | `maxKeepAliveRequests` | Max requests reused per connection | Not a throughput cap |
| `server.tomcat.max-http-form-post-size` | `maxPostSize` and form parsing semantics | Limit on form body parsed by Tomcat | Does not replace `spring.servlet.multipart.max-file-size` |
| `server.tomcat.max-swallow-size` | `maxSwallowSize` | Bytes Tomcat drains when rejecting/aborting upload | Not max upload size |
| `server.tomcat.accesslog.enabled` | Creates/enables `AccessLogValve` | HTTP request access log | Not `logging.level.*` |
| `server.tomcat.accesslog.pattern` | `AccessLogValve.pattern` | Access log format | Avoid logging secrets or PII queries |
| `server.servlet.context-path` | Context path | Embedded app Context path | External WAR path follows deploy/context config |
| `server.forward-headers-strategy` | `ForwardedHeaderFilter`/`RemoteIpValve` per strategy | Interprets proxy forwarded headers | Never trust client headers outside trust boundary |

**Note:** the table shows configuration intent, not a promise that Boot calls a single fixed setter across all versions/protocols. Verify **runtime effective state** rather than matching names on paper.

## 5. Four Configuration Layers That Must Not Be Mixed

A single system often needs configuration at multiple layers:

| Layer | Examples | Owner |
|---|---|---|
| Spring application | `spring.datasource.hikari.maximum-pool-size`, `spring.mvc.*` | Spring Boot and libraries |
| Embedded web server | `server.tomcat.threads.max`, `server.port` | Spring Boot when building Tomcat |
| Standalone Tomcat | `server.xml` `Connector maxThreads`, `Engine`, `Host` | Container administrator |
| Infrastructure | LB idle timeout, Kubernetes Service port, ingress body size | Platform/network team |

Changing one layer does not automatically change another:

- Raising Tomcat `maxThreads` does not enlarge the Hikari connection pool.
- Enlarging the Hikari pool does not expand the Connector accept backlog.
- Raising `server.tomcat.max-http-form-post-size` does not let ingress accept larger uploads.
- Changing `server.port` does not fix a misconfigured Kubernetes Service `targetPort`.
- Extending reverse proxy timeouts does not speed up slow business code inside Servlets.

### 5.1. Example Timeout Stack

~~~text
Client timeout:           3s
Reverse proxy timeout:    5s
Tomcat connectionTimeout: 20s
DB query timeout:         30s
~~~

These timers guard **different events**. `connectionTimeout=20s` in Tomcat does not mean clients wait up to 20 seconds for an SQL query; the client may hang up at 3 seconds while the app keeps processing unless explicit cancellation/deadlines exist.

## 6. Sample `application.yml` for Embedded Tomcat

Example specifically for **Spring Boot 3.5 + embedded Tomcat 10.1** in a lab:

~~~yaml
server:
  port: 8080

  tomcat:
    threads:
      max: 180
      min-spare: 16
    max-connections: 4000
    accept-count: 120
    connection-timeout: 20s
    keep-alive-timeout: 10s
    max-keep-alive-requests: 100

    accesslog:
      enabled: true
      directory: logs
      prefix: requests
      suffix: .log
      pattern: '%h %l %u %t "%r" %s %b %D'

spring:
  application:
    name: orders-api
~~~

**These are illustrative values**, not production recommendations. Measure and approve configurations only after understanding load profiles, CPU, database pools, GC, and resource limits.

### 6.1. Conditions for This Sample to Take Effect

- The app runs as a **Servlet web application**, not reactive Netty or non-web mode.
- Embedded Tomcat is selected by dependencies/auto-configuration.
- The Boot version supports these exact keys.
- No higher-precedence property source or Java customizer overrides them.
- Virtual threads or shared Executors do not render thread limits inapplicable.
- You are checking the **real traffic-serving Connector**, not a separate management port.

### 6.2. `Duration` Units

Boot 3.5 accepts `Duration` values like `20s`, `500ms`, `1m` for properties typed as `Duration`. Equivalent Tomcat XML attributes like `connectionTimeout="20000"` use **milliseconds**.

~~~text
Boot:   server.tomcat.connection-timeout=20s
Tomcat: connectionTimeout="20000"

Boot:   server.tomcat.keep-alive-timeout=10s
Tomcat: keepAliveTimeout="10000"
~~~

Never drop `"20s"` directly into XML where Tomcat expects integer milliseconds, and never write `20000` in Boot assuming the default unit is seconds. Check docs and default units for each property.

## 7. Sample External Tomcat Configuration (WAR Deployment)

When the same Spring Boot application is packaged as a WAR and placed inside standalone Tomcat, Connector config lives on the **Tomcat host**:

~~~xml
<!-- Fragment inside $CATALINA_BASE/conf/server.xml -->
<Service name="Catalina">
    <Connector port="8080"
               protocol="HTTP/1.1"
               maxThreads="180"
               minSpareThreads="16"
               maxConnections="4000"
               acceptCount="120"
               connectionTimeout="20000"
               keepAliveTimeout="10000"
               maxKeepAliveRequests="100" />

    <!-- Full Engine/Host/Realm configured per existing server.xml -->
</Service>
~~~

This is an illustrative fragment only; never replace a real `server.xml` with a snippet missing `Engine`/`Host`.

Inside a WAR, `application.yml` still governs databases, beans, logging, feature flags, application auth, and Servlet-side properties; yet **a WAR cannot safely alter a shared Connector serving sibling apps**.

### 7.1. Responsibilities of Both Teams

- **Application team:** ship container-compatible WARs, configure beans/Servlets/security, bound per-request resources.
- **Platform/container team:** manage Tomcat versions, JVM, Service/Connector/Executors, TLS, `AccessLogValve`, JNDI, lifecycle, and reverse proxies.

Editing Connector XML on external Tomcat impacts **every webapp sharing that Connector**. Evaluate blast radius, maintenance windows, and rollbacks.

## 8. WAR Run via `java -jar` Differs from External WAR Deploy

A Spring Boot application can build an executable WAR:

~~~bash
# Uses embedded server if the WAR was built with executable support:
java -jar orders.war
~~~

Or deploy externally:

~~~text
$CATALINA_BASE/webapps/orders.war
~~~

Same artifact, yet **different startup mechanics**. `java -jar` has Spring Boot bootstrap the embedded server; deploying onto external Tomcat uses the pre-existing server calling the app via the Servlet initialization contract.

Signals to inspect:

- Does the process command line show `org.apache.catalina.startup.Bootstrap` or `java -jar`?
- Does Tomcat's `server.xml` define a Connector shared across apps?
- Does Spring Boot instantiate an embedded `ServletWebServerApplicationContext` or attach to an external `ServletContext`?
- Which process owns the listening HTTP port?
- Do multiple WARs share the server?

**Never use filename or Maven packaging alone** to decide where to tune `maxThreads`.

## 9. You Cannot "Freely Translate" Every Connector Attribute into Spring Boot

Misconfigured property paths (not merely casing differences):

~~~yaml
server:
  tomcat:
    worker-threads: 300
    connection:
      timeout: 20s
    socket:
      so-timeout: 5000
~~~

Never guess that `Connector.fooBar` becomes `server.tomcat.foo-bar` or `server.tomcat.socket.foo-bar`. Boot binds only properties defined by that release, and many Connector attributes have no 1-to-1 property mapping. **Relaxed binding** converts camelCase/kebab-case/underscores for an *already existing* property (e.g., `connectionTimeout` vs. `connection-timeout` at the same level), yet cannot repair a **wrong namespace hierarchy** like `connection.timeout` instead of `connection-timeout`.

### 9.1. Two References to Cross-Check

1. **Spring Boot Common Application Properties:** published keys, types, defaults, and notes.
2. **Tomcat Configuration Reference:** which attributes, protocols, and units each Connector/`ProtocolHandler` accepts.

If Boot lacks a property, embedded mode can use an official API customizer; external Tomcat must be configured at the container. Before coding, confirm whether the attribute belongs to Connector, Context, Host, Engine, or Valve.

### 9.2. Legacy Keys After Upgrades

`server.tomcat.max-threads` appeared in older Spring Boot examples; in Boot 3.5, the documented key is **`server.tomcat.threads.max`**. Never assume Boot 3/4 honors all legacy aliases indefinitely.

## 10. Property Precedence: `application.yml` May Not Win

Spring Boot merges many property sources: config files, profile-specific configs, environment variables, system properties, and command-line arguments.

~~~yaml
# application.yml
server:
  tomcat:
    threads:
      max: 180
~~~

Yet launching with:

~~~bash
java -jar orders.jar --server.tomcat.threads.max=240
~~~

causes Boot to bind **240** instead of 180, because command-line options outrank config files.

In container environments, an env var such as:

~~~text
SERVER_TOMCAT_THREADS_MAX=240
~~~

also binds via relaxed binding to the matching property. Verify name mappings and actual sources rather than trusting one line of YAML.

### 10.1. How to Hunt Down Overrides

- Is `application-prod.yml` or another profile active?
- Are `spring.config.import`, config trees, system properties, or CLI args present?
- Is `SPRING_APPLICATION_JSON` or injected secrets overriding values?
- Is YAML indentation aligned under the right namespace?
- Does this Boot version support the key?
- Is the app embedded or an external WAR?
- Did a customizer/third-party library mutate the Connector?
- Which actual Connector/port serves runtime traffic?

**Find the final owner of the value**, not just where a developer typed a key.

## 11. `Environment` Having a Value Does Not Prove the Connector Changed

Code such as:

~~~java
String configured = environment.getProperty(
    "server.tomcat.threads.max");
~~~

may return `"240"`. That proves only that Spring `Environment` holds the property—**not that the runtime Connector uses 240 threads**.

Reasons:

- Running as a WAR in external Tomcat, where Boot does not create the Connector.
- Virtual threads or a shared Executor is enabled.
- A customizer overwrote the setting after binding.
- Another Connector or separate management port exists.
- The actual server is Netty/Jetty.
- Auto-configuration skipped applying the property because conditions failed.

Verify the full chain:

~~~text
Effective Spring Environment
          |
          v
Boot embedded factory / configuration path
          |
          v
Actual Tomcat Connector / ProtocolHandler / Executor
~~~

## 12. Embedded Tomcat: Use Customizers When No Boot Property Exists

In **Spring Boot 3.5**, `TomcatServletWebServerFactory` supports `addConnectorCustomizers` to customize an embedded server's Connector.

Example changing the HTTP header count limit (verify exact attribute for your Tomcat version):

~~~java
package com.example.orders.config;

import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class EmbeddedTomcatConfig {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
            connectorLimits() {

        return factory -> factory.addConnectorCustomizers(
            connector -> {
                // Native Tomcat attribute, not a Boot key.
                connector.setProperty("maxHeaderCount", "100");
            }
        );
    }
}
~~~

This illustrates the **customizer API**, not a standard threshold for every system.

### 12.1. Conditions for Effectiveness

- Customizer runs only when Boot creates **embedded Tomcat**.
- Does not alter the HTTP Connector of external Tomcat hosting a WAR.
- With multiple Connectors, do not assume the default customizer hits every Connector.
- In Boot 4, packages/APIs may differ; read Javadoc for the exact release.

### 12.2. Do Not Set One Limit in Two Places

If `server.tomcat.threads.max` is already set, avoid adding a Java customizer setting `maxThreads` for the same purpose without justification; doing so obscures precedence. When unavoidable, document precedence explicitly and inspect runtime state to verify.

## 13. Multiple Connectors Do Not Share Every Setting

An embedded Tomcat can have a default Connector and a second Connector:

~~~java
Connector extra = new Connector(
    "org.apache.coyote.http11.Http11NioProtocol");
extra.setPort(9080);

// Must explicitly configure constraints and TLS/proxy policies separately.
// addAdditionalTomcatConnectors(...) is called on the factory.
~~~

A newly added Connector does not necessarily inherit all `server.tomcat.*` values from the default Connector. Always verify:

- Which port receives production traffic?
- What timeouts, `maxConnections`, and backlog apply on 8080 vs. 9080?
- Is a shared Executor used?
- Was plaintext HTTP accidentally exposed publicly?
- Are JMX metrics inspected on the exact target Connector?

## 14. Shared Executor: Connector `maxThreads` May Be Ignored

Tomcat can share one `<Executor>` across multiple Connectors.

~~~xml
<Service name="Catalina">
    <Executor name="sharedWorkers"
              namePrefix="tomcat-shared-"
              maxThreads="240"
              minSpareThreads="20" />

    <Connector port="8080"
               protocol="HTTP/1.1"
               executor="sharedWorkers"
               maxThreads="180" />
</Service>
~~~

When a Connector references an `Executor`, Tomcat docs state that thread limits on the Connector itself **are ignored**; inspect the `Executor` instead. Seeing `maxThreads=-1` on the Connector in JMX can indicate an `Executor` manages workers rather than a missing setting.

### 14.1. Embedded Mode Can Also Be Affected

Even when `server.tomcat.threads.max=180` is bound, a customizer or special configuration can attach a shared Executor. Never check only Boot `Environment`; inspect the actual worker pool.

### 14.2. Do Not Confuse Three Separate Thread Pools

~~~text
server.tomcat.threads.max
spring.task.execution.pool.max-size
spring.task.scheduling.pool.size
~~~

The two `spring.task.*` groups govern Spring's async task and scheduler pools, not Tomcat's request worker pool.

## 15. Virtual Threads: Another Reason Thread Limits Stop Applying

With Java 21+ and supportive Spring Boot releases:

~~~yaml
spring:
  threads:
    virtual:
      enabled: true
~~~

Spring Boot 3.5 docs state clearly that `server.tomcat.threads.max` and `server.tomcat.threads.min-spare` **no longer act as normal thread-pool limits when virtual threads are enabled**.

That does not mean:

- CPU compute capacity magically multiplies.
- The JDBC pool gains extra Connections.
- Downstream HTTP services gain capacity.
- Requests can run unboundedly.
- Timeouts, cancellation, or bulkheads are no longer needed.

### 15.1. Why Does the Thread Model Matter?

Virtual threads reduce the cost of many concurrent blocking tasks compared to platform threads in suitable workloads. Still, JDK version, pinning, CPU, GC, and dependency waits govern real throughput. If 1,000 virtual-thread requests contend for a 24-connection JDBC pool, the database remains the bottleneck.

### 15.2. Never Judge Capacity Solely by "Busy Thread Count"

Under virtual threads, platform thread counts no longer mirror in-flight requests directly. Measure p95/p99, throughput, active requests, DB pool waiters, CPU/GC, and virtual-thread pinning using JFR/appropriate tools.

## 16. Timeouts: Same Word, Different Clocks

| Property / Attribute | What Is It Waiting For? |
|---|---|
| Boot `server.tomcat.connection-timeout` | Connector waiting for initial HTTP request line after accept |
| Tomcat `connectionTimeout` | XML equivalent, in milliseconds |
| Boot `server.tomcat.keep-alive-timeout` | Waiting for the next request on a keep-alive connection |
| Tomcat `keepAliveTimeout` | XML equivalent, in milliseconds |
| Servlet async timeout | Deadline for a Servlet async request |
| DB query/socket timeout | Deadline inside JDBC/network client |
| Reverse proxy read/idle timeout | Deadline at the proxy/upstream |
| Client timeout | Wait limit on the client |

### 16.1. Common Misconception

> Set `server.tomcat.connection-timeout=5s` to cancel any request taking longer than five seconds.

False: Tomcat's `connectionTimeout` is not a **business request execution deadline**. A request already executing controller code can spend 30 seconds in SQL despite a 5-second `connectionTimeout`, governed instead by client, proxy, app, DB, and async deadlines.

### 16.2. Keep-Alive Is Not Max Request Duration

`keepAliveTimeout` governs idle time between two HTTP requests on the same connection. If a reverse proxy reuses upstream connections longer than Tomcat permits, connection resets can occur; align timeout/retry policies across the topology.

## 17. TLS: Boot `server.ssl.*` Does Not Configure External Connectors

On embedded Tomcat, Spring Boot provides `server.ssl.*`, e.g., using a lab keystore:

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: classpath:lab-keystore.p12
    key-store-type: PKCS12
    key-store-password: REPLACE_USING_SECRET_SOURCE
~~~

In embedded mode, Boot configures the web server/Tomcat TLS components.

With **external Tomcat**, TLS Connectors live in `server.xml` and the container's `SSLHostConfig`/certificate setup, or TLS terminates at ingress/LB. `server.ssl.enabled=true` inside a WAR will not open an HTTPS Connector on the host.

**Never store real passwords in `application.yml` or committed code.** Use secret management per platform policy.

### 17.1. TLS Termination at the Reverse Proxy

~~~text
Browser --- HTTPS ---> Load balancer
                         |
                         +--- HTTP over private network ---> Tomcat
~~~

Public origins can serve HTTPS while Tomcat serves internal HTTP. Do not needlessly enable TLS inside embedded Boot just to "match the public URL"; align forwarded headers and trust boundaries instead.

Where end-to-end encryption is required, configure dedicated TLS on the LB → Tomcat hop.

## 18. Forwarded Headers: Boot Property vs. Tomcat/Proxy Trust

Spring Boot provides `server.forward-headers-strategy`. With embedded Tomcat, `native` mode uses container support such as `RemoteIpValve`, whereas `framework` mode uses Spring Framework handling where supported.

Example embedded behind a trusted reverse proxy:

~~~yaml
server:
  forward-headers-strategy: native
~~~

Still, **never trust arbitrary `X-Forwarded-For` or `X-Forwarded-Proto` sent by Internet clients**.

Checklist:

- Clear trust boundary between Internet and trusted proxies.
- Proxy strips/overwrites incoming forwarded headers.
- Trusted/internal proxies configured accurately.
- Verify `request.getScheme()`, `isSecure()`, redirect URLs, and `Secure` cookies.
- In external WARs, container `RemoteIpValve`/Connectors belong to host administration.
- A proxy bug can cause redirect loops even when `server.tomcat.*` looks clean.

### 18.1. Context Path Also Depends on Deployment

`server.servlet.context-path=/orders` has clear semantics in an embedded Servlet Boot app. In an external WAR, Tomcat deployment naming/Context descriptors decide the Context path, while proxy public path rewrites may add another layer. Do not edit `server.port` or `context-path` inside a WAR expecting the external container path to shift automatically.

## 19. Access Logs Are Neither JULI Nor `logging.level`

In embedded Boot:

~~~yaml
server:
  tomcat:
    accesslog:
      enabled: true
      directory: logs
      pattern: '%h %l %u %t "%r" %s %b %D'
~~~

Boot creates an `AccessLogValve` for access logging. **This is not an application logging level.** The following configures a completely different layer:

~~~yaml
logging:
  level:
    root: INFO
    org.springframework.web: DEBUG
~~~

| Log Type | Content | Where Configured? |
|---|---|---|
| HTTP access log | Method, path, status, duration, bytes | Boot `server.tomcat.accesslog.*` embedded or Tomcat `AccessLogValve` |
| Application log | Exceptions, business events, trace IDs | Spring `logging.*`, framework/backend |
| Tomcat internal JULI log | Container lifecycle, connector/protocol errors | Container `logging.properties`/JULI or integration |
| Reverse proxy access log | Client-facing request/response timing | Nginx/Apache/LB config |

### 19.1. On External Tomcat

To enable access logs for a Host/Context, configure `AccessLogValve` in the container. Having `server.tomcat.accesslog.enabled=true` inside a WAR does not attach a Valve to standalone Tomcat.

### 19.2. Never Leak Sensitive Information

Never log raw `Authorization`, `Cookie`, session IDs, token-bearing query strings, or request bodies in access logs just to grab latency. Enforce retention, redaction, and access policies across logs and metrics.

## 20. Form POST, Multipart, Swallow Size, and Request Headers

The phrase "max-http-post-size" misleads operators because multiple limits live at different layers:

| Property | Role |
|---|---|
| `server.tomcat.max-http-form-post-size` | Limit on HTTP form data Tomcat parses itself |
| `server.tomcat.max-swallow-size` | Limit on bytes Tomcat swallows for aborted/rejected uploads |
| `spring.servlet.multipart.max-file-size` | Spring limit per **individual multipart file** |
| `spring.servlet.multipart.max-request-size` | Spring limit on **total multipart request** |
| `server.max-http-request-header-size` | Request header size limit per Boot/container support |
| Proxy `client_max_body_size`/equivalent | Ingress limit that can reject before Tomcat sees the request |

In Tomcat 10.1, `maxPostSize` does not cap **every** HTTP request body universally; it governs request bodies parsed by the Container for form parameters. To bound JSON bodies in the app, enforce request limits, controller validation/proxy policies, or streaming byte caps.

### 20.1. Separating Errors by Layer

If large uploads get HTTP 413 from the reverse proxy, bumping `server.tomcat.max-swallow-size` fixes nothing because the request **never reached Tomcat**. If Spring's multipart cap is tighter than Tomcat's, `MultipartResolver` throws the error. Log response owner, status, and request/ingress metrics to locate the exact layer.

### 20.2. Do Not Just Raise Caps

Raising upload/header caps increases heap/direct-buffer pressure, slow-client DoS exposure, and disk usage. Always pair limits with upper bounds, timeouts, streaming, and backpressure testing.

## 21. Distinguishing JVM Tuning from Tomcat Properties

Options such as:

~~~text
-Xms512m
-Xmx2g
-XX:MaxMetaspaceSize=512m
-XX:+HeapDumpOnOutOfMemoryError
~~~

are **JVM options**, not `server.tomcat.*`.

For embedded JARs, JVM flags go to the `java -jar` process. For external Tomcat, they go to the Tomcat container process (`setenv.sh`, systemd, container JVM args...). A WAR cannot raise `-Xmx` from `application.yml`.

Similarly, `spring.datasource.hikari.maximum-pool-size` configures the **database connection pool**, not `Connector.maxConnections`. Size both alongside workload and database capacity.

## 22. Proper Verification Chain: Environment → Factory → Runtime

Collect three pieces of evidence in order:

1. **Effective config source:** profiles, CLI, env, and config files actually loaded.
2. **Server ownership:** embedded Boot factory or external Tomcat startup?
3. **Runtime values:** which Connector/`ProtocolHandler`/Executor actually serves the real port and with what limits?

In a lab, check effective properties via `Environment` or secured Spring Boot Actuator endpoints first, then inspect live runtime via JMX or container instrumentation.

### 22.1. Spring Actuator `env`/`configprops` Is Not Final Proof

Endpoints like `/actuator/env` and `/actuator/configprops` reveal property sources and bound values, yet they **never confirm an external Connector was modified**.

**Never expose Actuator `env`/`configprops` to the public Internet.** Those endpoints can expose sensitive configs and metadata; enforce authentication, authorization, filtering/redaction, and auditing.

### 22.2. Inspecting Tomcat JMX

Common `ObjectName` patterns:

~~~text
Catalina:type=ThreadPool,name="http-nio-8080"
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
~~~

Exact names depend on Tomcat domain, port, protocol, Executor, and JMX setup. Browse live MBeans rather than hardcoding one name and concluding "no Connector exists" if absent.

Values to compare:

- Connector port, protocol handler, and local listen address.
- `maxThreads` and/or shared Executor max threads.
- `maxConnections`, currently open connections.
- Busy/current thread counts, if supported by the thread model.
- Request count/error count/processing time.
- Whether `AccessLogValve` is attached.
- Configured vs. effective timeout values (via JMX/API where exposed).

Check on **the exact process/node serving traffic**, especially across multiple replicas and rolling deployments.

## 23. Read-Only Tools to Verify in the Lab

Confirm **process and port** first. Example on a Linux lab:

~~~bash
# List JVMs in the current namespace.
jcmd -l

# TCP listeners and PIDs if permitted.
ss -lntp

# Call an authorized staging endpoint.
curl --silent --show-error --include \
  http://127.0.0.1:8080/actuator/health
~~~

`ss` proves the port is open, not that `maxThreads=180` or timeouts took effect. Use JMX/runtime APIs to observe the real Connector/`ProtocolHandler`/Executor.

### 23.1. Combining Evidence

- Boot startup logs show embedded ports, not every attribute.
- External Tomcat logs show process, Service, Connector, and WAR deploys.
- JMX shows thread pools, requests/connections, and shared Executors.
- Staging load tests reveal limit behavior alongside CPU, DB, and proxy telemetry.
- Log only **non-sensitive** config values; never log keystore passwords, auth headers, or secrets.

### 23.2. Match the Exact Serving Node

Across multiple replicas, never compare `Environment` from pod A against JMX Connector state from pod B. Record instance ID, release, and routing together.

## 24. `acceptCount` Is Not an Unbounded Business Request Queue

Three Tomcat concepts frequently conflated:

1. `maxThreads`: request-processing workers in the internal pool when used.
2. `maxConnections`: connections actively managed by the Connector.
3. `acceptCount`: OS connection backlog when limits fill; **not** an unbounded Java task queue.

~~~mermaid
flowchart LR
    C["Clients"] --> O["OS backlog / acceptCount"]
    O --> N["Connector / maxConnections"]
    N --> T["Worker threads / Executor"]
    T --> D["Database / downstream"]
~~~

Conceptual diagram; exact socket handling depends on Tomcat protocol handler and OS.

### 24.1. Misleading Configuration

~~~yaml
server:
  tomcat:
    threads:
      max: 500
    accept-count: 5000
~~~

Never add those two numbers together claiming "the system handles 5,500 concurrent requests." Sockets, idle keep-alives, in-flight requests, worker threads, CPU, JDBC connections, and OS backlog are distinct resources.

If the DB pool holds only 20 connections, inflating threads/backlog only pushes up p99 latency and timeouts with zero extra goodput.

## 25. Different Layers Can Sever Requests at Different Times

Example:

~~~text
Client timeout:                   5s
Reverse proxy upstream timeout:  10s
Tomcat connectionTimeout:        20s
Database query timeout:          30s
~~~

If SQL runs for 15 seconds, the client may time out at 5 seconds; the proxy closes upstream at 10 seconds; the JVM may keep running until the query finishes depending on cancellation policies. Never try fixing this by raising `server.tomcat.connection-timeout`.

### 25.1. Steps to Locate the Right Timeout

1. Identify the phase: accept, request-line parsing, body reading, keep-alive idle, app execution, JDBC, proxy, client.
2. Align timestamps across client, LB, Tomcat access log, and tracing.
3. Determine which component generated the HTTP status and timeout.
4. If the request never entered the Servlet, inspect Connector, proxy, and header/body limits.
5. If it entered the controller, inspect queries, remote calls, executors, and deadlines.
6. Tune the exact layer rather than setting every timeout to one number.

## 26. Diagnostic Matrix for "Set Property Yet Had No Effect"

| Symptom | Possible Causes | Verification |
|---|---|---|
| `server.port=9000` yet WAR runs on 8080 | External Tomcat governs the port | Process startup and `server.xml` |
| `server.tomcat.threads.max=300` yet JMX shows 200 | External WAR, override, customizer | Ownership + Env + JMX |
| JMX Connector shows `maxThreads=-1` | Shared Executor | Inspect Executor MBean |
| Virtual threads on; `threads.max` fails to cap load | Virtual thread model | JVM/JFR, runtime state |
| `connection-timeout=5s` yet controller runs 30s | Wrong timeout category | Trace request phase |
| Keep-alive tuned yet proxy still resets | LB idle timeout differs | Both ends of connection |
| `accesslog.enabled=true` yet no logs appear | External WAR, path, permissions | Valves and file placement |
| Form limit raised yet uploads still 413 | Proxy/multipart limit | Identify layer returning 413 |
| `server.ssl.enabled` inside WAR serves no HTTPS | External Connector host-managed | Tomcat/LB TLS |
| HTTP redirect behind HTTPS LB | Broken forwarded headers/trust | Proxy + `RemoteIpValve` |
| `server.tomcat.*` ignored in WebFlux | Reactor Netty does not use Tomcat | Web server runtime |
| Customizer bean never executes | External WAR/bean skipped | Bootstrap model |
| Port 8080 changed yet 9080 stayed fixed | Multiple connectors | Inventory/JMX |
| `application.yml` edited yet runtime keeps old value | Profile/env/CLI precedence | Effective property sources |
| Values/defaults shifted after upgrade | Different Boot/Tomcat version | Release notes/docs |

**When a setting has no effect, stop guessing keys.** Trace from property source to runtime owner before making further changes.

## 27. Lab 1: Modifying the Embedded Tomcat Connector

**Goal:** prove Boot `application.yml` configures the Connector created by the embedded server.

Prepare a Spring Boot **3.5** servlet app using embedded Tomcat on an isolated lab/staging host.

### Step 1 — Configure

~~~yaml
server:
  port: 9080
  tomcat:
    threads:
      max: 48
      min-spare: 8
    max-connections: 512
    accept-count: 60
    connection-timeout: 15s
    keep-alive-timeout: 8s
~~~

These limits are small purely for observation, not production recommendations.

### Step 2 — Start and Measure

~~~bash
java -jar orders-lab.jar
~~~

Record:

~~~text
Process command line:
Spring Boot version:
Tomcat version:
Active Spring profiles:
Embedded/External mode:
Connector port:
Connector maxThreads:
Connector minSpareThreads:
Connector maxConnections:
Connector acceptCount:
Connector timeouts:
~~~

Verify port 9080 via startup logs and socket listeners; verify worker limits via JMX/runtime instrumentation on the exact process.

### Step 3 — Property Precedence

Restart with:

~~~bash
java -jar orders-lab.jar --server.tomcat.threads.max=64
~~~

With no customizer overriding it, the default embedded Connector runtime value should reflect 64 instead of 48. Archive redacted screenshots/metrics and config versions for reproducibility.

### Step 4 — Clean Up Lab

Stop the app, close lab-only debug/JMX ports, remove temporary secret configs, and retain non-sensitive results.

## 28. Lab 2: WAR on Standalone Tomcat

**Goal:** prove Boot `Environment` can hold values that **never modify the external Connector**.

### Step 1 — Prepare

- Standalone Tomcat 10.1 with HTTP Connector port 8080 and `maxThreads=80` in lab `server.xml`.
- A compatible Spring Boot 3.5 WAR deployed via the external container's Servlet workflow.
- Inside the WAR's `application.yml`:

~~~yaml
server:
  port: 9999
  tomcat:
    threads:
      max: 999
~~~

### Step 2 — Deploy and Observe

Start external Tomcat and deploy the WAR. Expected:

~~~text
External Tomcat still listens on: 8080
External Connector maxThreads: 80

WAR Spring Environment may contain:
  server.port = 9999
  server.tomcat.threads.max = 999

Yet neither value changes the port or pool of the
external Tomcat-managed Connector.
~~~

If results differ, check whether `java -jar` actually ran or custom container hooks exist; never infer ownership from the `.war` extension alone.

### Step 3 — Change the True Owner

In an authorized lab, edit `maxThreads` in external `server.xml`, restart cleanly per change process, and inspect JMX. Remember this changes every WAR sharing that Connector; never do this ad-hoc in production.

## 29. Lab 3: Shared Executor and Virtual Threads

Two **independent** scenarios:

### 29.1. External Tomcat Shared Executor

- Configure `Executor maxThreads=96`.
- Point the Connector to that `executor` while setting `maxThreads=40` on the Connector.
- Inspect the Executor MBean, Connector MBean, and actual busy workers.

Expect Connector `maxThreads` no longer caps the shared pool. This is normal Tomcat behavior, not a Spring Boot bug.

### 29.2. Embedded Boot Virtual Threads

With Java 21+ and Boot 3.5, enable:

~~~yaml
spring:
  threads:
    virtual:
      enabled: true
server:
  tomcat:
    threads:
      max: 32
~~~

In an isolated lab, compare actual thread models, p95/p99, in-flight requests, and saturation under a bounded simulated blocking load. Never assume concurrency is capped at 32 solely because `threads.max` says 32.

Inspect processing times, JDBC pool/remote dependencies, and pinning if needed. Cap load safely and never load-test unauthorized services.

## 30. Lab 4: Separating Timeouts and Upload Limits

Lab experiments:

| Test | Adjustment | What to Observe |
|---|---|---|
| Client sends slow request line | `connection-timeout` | Request-line wait stage, not controller |
| Idle keep-alive | `keep-alive-timeout` | When idle connections close |
| Slow controller work | Deadlines/DB/client timeouts | Not cancelled by `connection-timeout` |
| Large form-urlencoded body | `max-http-form-post-size` | Tomcat form parsing limit |
| Oversized multipart upload | `spring.servlet.multipart.max-file-size` | App multipart limit |
| Tight proxy max body | Ingress body limit | Rejected before reaching Tomcat |

Record response status, server source, logs, timings, and metrics. Never send malformed traffic at production or third-party services.

## 31. Lab 5: Verifying Forwarded Headers and Proxy HTTPS

Lab topology:

~~~text
Browser -- HTTPS --> Proxy -- Private HTTP --> Tomcat
~~~

Verify:

1. `server.forward-headers-strategy` on embedded Boot; on external WAR check Tomcat Valves/config.
2. Browser receives proper `https://...` redirects with no HTTP ↔ HTTPS loop.
3. `request.getScheme()` and `isSecure()` follow trust policy semantics.
4. Session cookies carry `Secure`, `HttpOnly`, and `SameSite` appropriately.
5. Send spoofed `X-Forwarded-Proto` directly from an untrusted source in the lab; confirm the app does not trust it across the trust boundary.
6. Confirm `Host` headers/forwarded prefixes do not allow open redirects or break Context paths.

Never expose an external Connector to the Internet just to test forwarded headers; use an isolated lab proxy with explicit authorization.

## 32. Before/After Comparison Report Template

| Item | Embedded JAR | External WAR | Evidence |
|---|---|---|---|
| Process command line | `java -jar` | Tomcat `Bootstrap` | PID/command |
| Connector owner | Boot factory | Tomcat container | Runtime inspection |
| `server.port` effect | Effective where supported | Does not set external port | Listeners/JMX |
| `server.tomcat.threads.max` effect | Effective with compatible thread model | Does not configure external Connector | JMX/Executor |
| `server.tomcat.connection-timeout` | Boot passes to embedded Connector | Configured externally via `connectionTimeout` | Runtime/timeout lab |
| `server.tomcat.accesslog.enabled` | Boot configures access log | Governed by Host/Context Valve | Runtime Valve/files |
| TLS ownership | `server.ssl.*` or proxy | `SSLHostConfig` or proxy | Effective listener |
| Context path | Boot Servlet property | Tomcat deployment/Context | HTTP routes |
| DB pool | Spring/JNDI per app | Spring/JNDI per app | Datasource metrics |

Reports must record **version**, **profile**, **deployment mode**, **node/port**, **configured value**, **runtime value**, **HTTP test outcome**, and an assessment of whether the right owner was modified. Never fabricate numbers in production reports.

## 33. Runbook When Spring Boot Config "Has No Effect"

### Step A — Confirm the Symptom

- Capture property name, expected value, actual behavior, timestamp, and release.
- Clarify what is measured: socket listener, request workers, latency, access logs, redirects, TLS, or upload limits.
- Separate configuration issues from JDBC, CPU, GC, or proxy performance bottlenecks.
- Confirm tests target the exact node, port, and context.

### Step B — Identify Who Created the Connector

1. Inspect process command line: `java -jar` or Tomcat `Bootstrap`?
2. Confirm embedded servlet vs. external WAR; never guess from packaging alone.
3. Record Tomcat version, Spring Boot version, and server dependencies.
4. If WebFlux Netty, drop Tomcat Connector property hypotheses.
5. If external Tomcat, locate admin/`CATALINA_BASE/conf/server.xml` and all WARs sharing that Connector.

### Step C — Inspect Config Sources

1. Does the key exist in Common Application Properties for that version?
2. Are YAML indentation and `Duration`/size units valid?
3. Which profile is active?
4. Do environment, CLI, system properties, or config imports override it?
5. Does an embedded factory/customizer intervene?
6. Is a shared Executor, virtual threads, or another Connector involved?

### Step D — Verify Effective State

1. Check effective properties in Spring `Environment` (via secured Actuator if needed).
2. Check runtime Connector/`ProtocolHandler`/Executor via JMX/APIs.
3. Reproduce in an isolated lab under matching workload if needed.
4. Check network/proxy and JVM/container limits.
5. Classify root cause as **wrong property**, **wrong owner**, **override**, **wrong thread model**, **multiple connectors**, or **wrong timeout layer**.

### Step E — Fix and Verify

- Edit **the single right owning layer** using the exact property/attribute.
- Test in staging, canary, and keep rollback ready per policy.
- Record before/after runtime values, latency/errors/throughput, and side effects.
- If modifying shared external Tomcat, evaluate all affected WARs.
- Add automated regression checks or dashboards for the issue.
- Never sign off solely because YAML "looks right."

## 34. Changing Spring Boot/Tomcat Versions Can Change Names and Semantics

### 34.1. Spring Boot 3.5 and Tomcat 10.1

This pair anchors the examples in this lesson. Spring Boot 3.5 publishes `server.tomcat.threads.max`, `server.tomcat.accept-count`, `server.tomcat.connection-timeout`, `server.tomcat.keep-alive-timeout`, access log keys, and more.

Tomcat 10.1 uses Connector/`ProtocolHandler` attributes `maxThreads`, `acceptCount`, `connectionTimeout`, `keepAliveTimeout`, etc. The Java customizer example in section 12 follows Boot 3.5 packages.

### 34.2. Spring Boot 4.x and Tomcat 11

Spring Boot 4 bumps the Jakarta Servlet baseline to **Servlet 6.1** and defaults to the **Tomcat 11** line for embedded Servlet containers. Many familiar property names persist, yet defaults, packages, deprecated keys, Servlet requirements, and extension APIs must be re-verified.

**Never deploy a Spring Boot 4 WAR onto standalone Tomcat 10.1** merely because both share the Jakarta namespace; verify the Boot release's Servlet baseline first.

### 34.3. Safe Upgrade Procedure

1. Lock the version tuple: Java, Spring Boot, embedded/external Tomcat, Servlet API.
2. Diff Common Application Properties across both versions.
3. Check deprecations, renamed properties, and Java imports.
4. Verify Reactor Netty/Jetty if server implementations change.
5. Compare runtime default Connector settings rather than assuming from old config.
6. Run both embedded and external WAR labs if both modes are supported.
7. Test HTTP keep-alive, timeouts, header/form limits, access logs, and TLS/forwarded headers.
8. Evaluate performance and security regressions.
9. Prepare rollback and release-specific runbooks.

## 35. Anti-Patterns to Avoid

| Anti-Pattern | Why It Is Wrong | Replace With |
|---|---|---|
| Adding `server.tomcat.*` to a WAR expecting shared Tomcat to change | WAR does not own external Connectors | Edit external container via change process |
| Inventing keys from XML camelCase | Boot does not bind every Tomcat attribute | Check property metadata/docs or customizers |
| Using unverified old Spring Boot 2 keys | Renames/deprecations may have changed them | Look up exact release docs |
| Reading `Environment` and declaring runtime changed | Values may never reach the Connector | JMX/Connector/Executor evidence |
| Raising `maxThreads` to fix DB pool exhaustion | Moves backlog onto JDBC | Measure DB waits/queries; set concurrency bounds |
| Treating `connectionTimeout` as a controller deadline | Guards a different request phase | Separate business/DB/client/proxy timeouts |
| Enabling virtual threads while trusting `threads.max` cap | Thread model changed | Runtime metrics and backpressure |
| Ignoring shared Executors | Connector attributes can be ignored | Tune/observe the Executor |
| Enabling Boot access logs in an external WAR | Container-level Valves have another owner | Host/Context `AccessLogValve` |
| Putting real keystore passwords in YAML | Leaks secrets in repos/logs | Secret manager/secure property source |
| Trusting all forwarded headers from the Internet | Host/scheme spoofing | Trusted proxy boundaries |
| Raising upload caps in Tomcat alone | Proxy/Spring multipart still enforce caps | Inspect the entire chain |
| Reading PID/port from a different node | Wrong evidence, misdiagnosis | Correlate exact node/release |
| Skipping tests after upgrades | Defaults/API/property semantics shift | Regression tests and JMX verification |

## 36. Pre-Production Checklist

### Identify Ownership

- [ ] Confirmed embedded JAR, executable WAR, or WAR in external Tomcat.
- [ ] Confirmed Servlet Tomcat vs. reactive Netty/Jetty.
- [ ] Boot version, Tomcat version, and Servlet baseline align.
- [ ] Identified exact process, port, Context, and Connector serving real traffic.
- [ ] If external, identified `CATALINA_BASE`, `server.xml`, and sibling WARs sharing the Connector.

### Properties and Units

- [ ] Every key exists in Common Application Properties for the running Boot version.
- [ ] Not converting XML camelCase to Boot kebab-case blindly without checking docs.
- [ ] Audited profile/config import/env/CLI overrides.
- [ ] Properly distinguished Boot `Duration` units vs. Tomcat XML integer milliseconds.
- [ ] Not confusing `server.tomcat.threads.max` with `spring.task.execution.*`.
- [ ] Not confusing `maxConnections`, `acceptCount`, and `maxThreads`.
- [ ] Checked for multiple Connectors, shared Executors, and virtual threads.
- [ ] Not confusing form POST, multipart, `maxSwallowSize`, and proxy body limits.
- [ ] Distinguished `connectionTimeout`, `keepAliveTimeout`, and business/DB/proxy timeouts.

### Security and Operations

- [ ] TLS configured on embedded Connector, external Tomcat, or proxy per real architecture.
- [ ] Forwarded headers trusted solely from authorized proxies.
- [ ] Cookie path/secure/redirects verified behind TLS termination.
- [ ] Zero credentials/keystore passwords in repos, startup logs, or public Actuator.
- [ ] `AccessLogValve`/logging belongs to the right container and logs no PII/tokens.
- [ ] JVM memory/GC flags and JDBC pools managed at their own layers.

### Verification

- [ ] Verified effective Spring property sources.
- [ ] Verified **runtime** Connector/`ProtocolHandler`/Executor via JMX/APIs.
- [ ] Tested ports, timeouts, header/body limits, access logs, and health.
- [ ] Tested staging on exact versions and realistic workload.
- [ ] Canary/rollback ready; external Connector edits assessed across all sibling WARs.
- [ ] Monitoring p95/p99, errors, CPU/GC, busy threads, and JDBC waits post-change.
- [ ] Recorded before/after evidence and configuration approver.

## 37. Learning Outcomes

Upon completion, learners can:

1. Explain how Spring Boot property binding differs from Tomcat Connector XML attributes.
2. Identify Connector ownership in embedded JAR, executable WAR, and external WAR modes.
3. Read the mapping from `server.tomcat.threads.max` to `maxThreads` and sibling keys.
4. Distinguish `maxThreads`, `maxConnections`, `acceptCount`, keep-alive, and initial request timeouts.
5. Explain why property names are not mechanically camelCase → kebab-case.
6. Place `application.yml` in the right scope and account for property source precedence.
7. Write a `TomcatServletWebServerFactory` customizer in embedded Boot 3.5 when genuinely needed.
8. Explain why shared Executors/virtual threads render Connector thread-pool properties ineffective caps.
9. Separate TLS, forwarded headers, `AccessLogValve`, and upload limits across architectural layers.
10. Inspect both Spring `Environment` **and** runtime JMX as proof a property took effect.
11. Run hands-on labs comparing embedded Tomcat against WARs in external containers.
12. Design regression tests and runbooks for Boot/Tomcat upgrades.

**Conclusion:** Proper configuration is more than typing the right key. You must know **who owns the component**, **which layer the property belongs to**, **its units and semantics**, and **whether runtime actually applied it**. Clearly separating Spring Boot properties from Tomcat Connector attributes avoids ineffective tuning, prevents multi-WAR surprises, and improves production reliability.

## References

- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `server.tomcat.*`, `server.ssl.*`, `server.forward-headers-strategy`, and defaults.
- [Spring Boot 3.5 — Embedded Web Servers](https://docs.spring.io/spring-boot/3.5/how-to/webserver.html): embedded server configuration, adding Connectors, and customizers.
- [Spring Boot 3.5 API — TomcatServletWebServerFactory](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/web/embedded/tomcat/TomcatServletWebServerFactory.html): `addConnectorCustomizers` and extension points.
- [Spring Boot 3.5 — Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html): `Environment`, profiles, property precedence, and relaxed binding.
- [Spring Boot 3.5 — SpringApplication / Virtual Threads](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html): `spring.threads.virtual.enabled` and thread-pool setting behavior.
- [Spring Boot 4.0 — Common Application Properties](https://docs.spring.io/spring-boot/4.0/appendix/application-properties/): cross-checking names/defaults when upgrading.
- [Spring Boot 4 — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html): Servlet baseline and embedded Tomcat 11.
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): `maxThreads`, `maxConnections`, `acceptCount`, `connectionTimeout`, `keepAliveTimeout`, and form limits.
- [Apache Tomcat 10.1 — Executor](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html): shared Executor and thread limits.
- [Apache Tomcat 10.1 — SSL/TLS Configuration](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html): TLS Connector/`SSLHostConfig`.
- [Apache Tomcat 10.1 — AccessLogValve](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): access logs and container Valves.
- [Apache Tomcat 10.1 — Monitoring and Management](https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html): JMX and runtime verification.
