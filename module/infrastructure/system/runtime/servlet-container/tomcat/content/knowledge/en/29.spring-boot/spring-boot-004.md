# Configuring server.* and Verifying Documentation for the Exact Version

A Spring Boot project can be packaged as an executable JAR with **embedded Tomcat**, or as a WAR running inside an **externally installed Tomcat**. The very same line `server.port=9090` in `application.yaml` can control the HTTP port of embedded Tomcat yet **does not** change the Connector port declared in `$CATALINA_BASE/conf/server.xml` of an external Tomcat. Similarly, a blog snippet using `server.forward-headers-strategy` may be accurate for Spring Boot 3.5 yet already have a replacement key in Spring Boot 4.2. If you blindly copy configuration from an unversioned post, the application may start up without behaving as expected.

This lesson belongs to the **Spring Boot** chapter in module `RUNTIME_SERVLET_CONTAINER_TOMCAT`. The goal is to understand how Spring Boot maps the **`server.*`** group to Apache Tomcat's Servlet web server, Connector, Context, Session, TLS, forwarded headers, logging, and shutdown, while building a verification workflow for **the exact Spring Boot version, Tomcat, JDK, and deployment model** before applying changes to staging/production.

**Version convention:** default examples in this lesson use **Spring Boot 4.2.0 + Tomcat 11.0.x + Jakarta Servlet 6.1**. For comparison, **Spring Boot 3.5.16 + Tomcat 10.1.x + Servlet 6.0** is used. These are the two branches recorded in official Spring Boot documentation at the reference check date **28/11/2026**; do not apply one branch's parameters to the other. All ports, timeouts, and thread counts in lab exercises are illustrative values, not universal tuning for every system.

**Core principle:** before changing any property, answer four questions: **is the property name exact for the current version?**; **does Spring Boot actually own that component?**; **which configuration source wins at startup?**; and **has the effective runtime value been measured?**

## 1. From Spring Boot Property to Tomcat Runtime

### 1.1. Spring Boot Is Not a Second Servlet Container

In the Spring MVC/Servlet stack, Spring Boot auto-configuration normally creates and configures an embedded Tomcat when the application runs as an executable process with the right starter. Tomcat remains responsible for:

- Socket/Connector accept, HTTP parsing, TLS, and keep-alive.
- Thread/executor coordination for request execution.
- Servlet container Context, Filter, Servlet, and Session.
- Resource loading, JSP/WebSocket if corresponding dependencies exist.
- Application lifecycle and access logs.

Spring MVC provides `DispatcherServlet`, routing, controllers, argument binding, and the application layer. `server.*` properties are Spring Boot's mechanism for **grouping configuration options** across multiple web servers into a convenient configuration interface; they do not alter Tomcat's underlying nature.

### 1.2. Configuration Flow in Embedded Mode

```mermaid
flowchart TD
    A[application.yaml, env, CLI, config data] --> B[Spring Environment]
    B --> C[ServerProperties and TomcatServerProperties]
    C --> D[Auto-configuration / factory customizers]
    D --> E[TomcatServletWebServerFactory]
    E --> F[Tomcat Connector / Context / Engine]
    F --> G[HTTP request: Filter → DispatcherServlet → Controller]
```

When the application context creates the embedded server, Spring Boot reads and binds properties into the corresponding configuration objects, then configures Tomcat components. Certain other settings still must be passed via Java customizers if no supported property exists.

### 1.3. Deployment Flow into External Tomcat

```mermaid
flowchart TD
    A[server.xml, context.xml, Tomcat service environment] --> B[External Tomcat Connector and Host]
    B --> C[Deploy WAR → Context]
    C --> D[SpringBootServletInitializer initializes Spring context]
    D --> E[Spring MVC Filter / Servlet / Application beans]
    F[WAR application.yaml] --> D
```

In this second diagram, Connector/TLS/port/acceptCount/threads are managed by **external Tomcat**, not by a `TomcatServletWebServerFactory` created by the WAR. Some application-level or servlet-level Spring properties still take effect, but you must not assume all `server.*` keys control the external container.

### 1.4. Classification by Owner

| Item | Embedded Tomcat Run by Spring Boot | WAR on External Tomcat |
|---|---|---|
| HTTP listen port/address | Usually via `server.port`, `server.address` | External `server.xml` / service |
| Connector threads, connections | `server.tomcat.*` and customizer | External Connector/Executor |
| Inbound Connector SSL | `server.ssl.*` or SSL bundle | External SSLHostConfig/keystore |
| Context root | `server.servlet.context-path` | WAR/Context name set by container deploy |
| Spring MVC routing | `spring.mvc.*` | Still managed by Spring MVC |
| App log levels | `logging.*` | App logging; Catalina/JULI separate |
| Servlet session state | Servlet Manager and app/container config | External Context Manager and app |
| Servlet/JSP resource mappings | Spring Boot + Tomcat | WAR/context and container |
| Forwarded headers | Spring strategy or container valve | Coordinate Tomcat valve, Spring Filter, and proxy |
| Connector shutdown | Spring Boot server lifecycle | External Tomcat/container lifecycle |

**Note:** this is a practical classification, not an absolute guarantee that every property is ignored in a WAR. When in doubt, check auto-configuration conditions/source code for the exact version and verify at runtime.

## 2. Select the Exact Documentation Branch Before Configuring

### 2.1. Important Version Matrix

| Item | Spring Boot 3.5.16 | Spring Boot 4.2.0 |
|---|---|---|
| Spring Framework | 6.2.x | 7.1.x |
| Minimum Java | 17 | 17 |
| Default embedded Tomcat servlet container | Tomcat 10.1.x | Tomcat 11.0.x |
| Servlet specification | 6.0 | 6.1 |
| Jakarta namespace | `jakarta.servlet.*` | `jakarta.servlet.*` |
| Standard properties reference | `/spring-boot/3.5/appendix/application-properties/` | `/spring-boot/4.2/appendix/application-properties/` |
| Servlet webserver customizer class | Check imports per Boot 3.5 API | Check imports per Boot 4.2 API |
| Forwarded header strategy property | `server.forward-headers-strategy` | `server.request.header.forwarded.strategy` |
| Redirect context root option | `server.tomcat.redirect-context-root` | `server.tomcat.servlet.redirect-context-root` |
| `server.tomcat.remoteip.internal-proxies` | Regex trust pattern per appendix | Supports CIDR list or regex per appendix |

**Do not conclude** "Boot 3.x runs on Tomcat 11" simply because you can force a newer dependency into the build. The BOM-managed Boot baseline and compatible Jakarta Servlet API are what decide compatibility. Spring Boot 3.5 officially supports embedded Tomcat 10.1; Spring Boot 4.2 supports embedded Tomcat 11.

### 2.2. Which Spring Boot Version Is Actually Running?

You can check via authorized project sources:

- Maven parent/plugin/BOM version.
- Gradle Spring Boot plugin and dependency management.
- Effective dependency tree/resolved runtime classpath.
- Startup banner/log or actuator build/info if configured by your organization.
- Package metadata inside the executable JAR/WAR.
- Runtime classpath or Software Bill of Materials report.

Do not take a version number from the most recently opened docs tab and assume it is the application's version. If a build pins a version differing from the BOM, inspect actual resolved dependencies.

### 2.3. Access Documentation via Version-Pinned URLs

Use fixed paths:

```text
https://docs.spring.io/spring-boot/4.2/appendix/application-properties/
https://docs.spring.io/spring-boot/4.2/how-to/webserver.html
https://docs.spring.io/spring-boot/4.2/reference/web/servlet.html
https://docs.spring.io/spring-boot/4.2/reference/features/external-config.html

https://docs.spring.io/spring-boot/3.5/appendix/application-properties/
https://docs.spring.io/spring-boot/3.5/system-requirements.html

https://tomcat.apache.org/tomcat-11.0-doc/config/http.html
https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
```

Using `docs.spring.io/spring-boot/reference/...` **without pinning a version** can send you to newer stable docs than what your app runs. Likewise, Tomcat 11 and Tomcat 10.1 docs have changed defaults, APIs, and access logging units compared to Tomcat 9.

### 2.4. Distinguish Spring Boot, Spring Framework, and Tomcat Docs

- **Spring Boot Common Application Properties:** property existence, description, Spring Boot default, binder type.
- **Spring Boot How-To:** customizer recipes or packaging exceptions.
- **Spring Boot API:** exact class/method/package for writing Java config.
- **Spring Framework docs:** `DispatcherServlet`, MVC mappings, filters, and lifecycle.
- **Apache Tomcat Connector/Context docs:** low-level behavior and Connector attributes.
- **Container/runtime docs:** Docker/Kubernetes, ingress/health/shutdown/ports.
- **Release notes + deprecated props:** property renames or removed features.

A property named similarly to a Tomcat attribute that does not appear in the Boot appendix is **not automatically** bound. Find the owner or use a valid customizer.

### 2.5. Do Not Copy Tomcat Defaults as Spring Boot Defaults

For instance, Tomcat 11 documentation describes a `connectionTimeout` code default of 60 seconds, while the distribution's `server.xml` typically sets 20 seconds. Embedded Spring Boot follows its own Connector-building sequence and may override it. To know the actual timeout, inspect Boot config and the runtime Connector rather than guessing from either doc alone.

## 3. `server.*` Syntax and How Spring Binds Values

### 3.1. Configuration via YAML

Example **Spring Boot 4.2 embedded Tomcat**:

```yaml
server:
  port: 8088
  address: 127.0.0.1
  servlet:
    context-path: /orders
    session:
      timeout: 30m
      cookie:
        http-only: true
        same-site: lax
  tomcat:
    threads:
      max: 160
      min-spare: 16
    max-connections: 4096
    accept-count: 100
    connection-timeout: 20s
    keep-alive-timeout: 15s
    max-keep-alive-requests: 100
  compression:
    enabled: true
    min-response-size: 2KB
```

This is a **lab example config**, not a production profile guaranteed safe for every workload. `address: 127.0.0.1` makes the app listen only on loopback on that machine, unsuitable for containers if an LB connects via pod IP. `same-site: lax` must be checked against session/auth/cross-site policies.

### 3.2. Equivalent Properties Form

```properties
server.port=8088
server.address=127.0.0.1
server.servlet.context-path=/orders
server.servlet.session.timeout=30m
server.servlet.session.cookie.http-only=true

server.tomcat.threads.max=160
server.tomcat.max-connections=4096
server.tomcat.accept-count=100
server.tomcat.connection-timeout=20s
server.tomcat.keep-alive-timeout=15s
server.tomcat.max-keep-alive-requests=100

server.compression.enabled=true
server.compression.min-response-size=2KB
```

A Spring `Environment` can merge multiple sources, yet you should standardize management to avoid duplicate values and confusing precedence.

### 3.3. Relaxed Binding

Spring Boot supports relaxed binding of configuration properties. Equivalent examples in appropriate environments:

```text
application.properties: server.tomcat.threads.max=160
application.yaml:       server.tomcat.threads.max (nested keys)
OS environment:         SERVER_TOMCAT_THREADS_MAX=160
Command-line option:    --server.tomcat.threads.max=160
```

For environment variable mapping: replace dots with underscores, remove dashes in key names, and uppercase. Names containing digits/maps/indexes must follow specific binder rules—do not apply a naive regex to every complex property.

### 3.4. Units Must Be Explicit

The Spring Boot binder understands `Duration` and `DataSize` types for many properties. Always specify units:

```yaml
server:
  tomcat:
    connection-timeout: 20s
    keep-alive-timeout: 15s
  compression:
    min-response-size: 2KB
  servlet:
    session:
      timeout: 30m
```

If you write `connection-timeout: 20` or `min-response-size: 2048`, the default unit depends on the field type and version. Do not assume every bare number means milliseconds or bytes: read the property appendix and binder docs for that branch.

### 3.5. Negative Values and Boundary Values

Examples:

- `server.port=0`: lets the OS pick a random port when the embedded server starts, useful for integration tests.
- `server.port=-1`: Spring Boot supports running without listening on an HTTP port while keeping a `WebApplicationContext` in certain cases.
- `server.tomcat.max-keep-alive-requests=-1`: unlimited requests per connection per the option.
- `server.tomcat.keep-alive-timeout=-1`: infinite timeout per Tomcat/Boot documentation.

Do not use "special" values in production without a clear goal, resource limits, and a runbook.

### 3.6. Not Every `server.*` Key Is for Tomcat

| Namespace | Intended For |
|---|---|
| General `server.*` | HTTP server semantics supported by Boot abstractions |
| `server.servlet.*` | Servlet application/Context/session/cookie |
| `server.tomcat.*` | Embedded Tomcat-specific settings |
| `server.jetty.*` | Jetty-specific; does not configure Tomcat |
| `server.netty.*` | Reactor Netty-specific; does not configure Servlet Tomcat |
| `server.reactive.*` | Reactive session/app semantics |
| `management.server.*` | Management/Actuator HTTP server in supported models |
| `spring.mvc.*` | Spring MVC `DispatcherServlet` and mappings |
| `spring.servlet.*` | Servlet utilities such as encoding/multipart depending on version |
| `logging.*` | Application logging configuration |
| `spring.lifecycle.*` | Spring bean lifecycle/shutdown phases |

Having a key sitting in the same `application.yaml` **does not prove** it is consumed by the right stack.

## 4. Port, Bind Address, and Application Context Path

### 4.1. Which Port Does `server.port` Control?

In embedded Tomcat:

```yaml
server:
  port: 9090
```

This corresponds to the main server's HTTP connector port. The default value documented in Spring Boot 4.2 is `8080`. A separate management HTTP connector can use `management.server.port`.

In an external Tomcat WAR: to change the port, you must modify the Connector in `server.xml` or the equivalent container config, not just `application.yaml`.

### 4.2. `server.address` and Network Surface

```yaml
server:
  address: 127.0.0.1
  port: 9090
```

Binding loopback is useful for local dev or when a reverse proxy runs on the same host. In containers, an LB normally connects to the pod IP, so binding loopback causes `connection refused` from outside. By default when `server.address` is unset, the bind address is determined by the server/platform; verify at runtime instead of guessing.

### 4.3. `server.servlet.context-path` Is Not a Spring MVC Route Prefix

```yaml
server:
  servlet:
    context-path: /orders
```

With embedded Tomcat, the app URL takes the form:

```text
http://127.0.0.1:9090/orders/api/v1/items
                              ^ app context root
```

Controller:

```java
@RestController
@RequestMapping("/api/v1/items")
class ItemController {
    @GetMapping
    List<String> list() {
        return List.of("a", "b");
    }
}
```

Do not manually prepend `/orders` to `@RequestMapping` when `context-path` already handles the prefix.

### 4.4. Distinguishing Four Types of Paths

| Configuration | Scope | Example |
|---|---|---|
| `server.servlet.context-path` | Servlet Context root | `/orders` |
| `spring.mvc.servlet.path` | `DispatcherServlet` mapping path | `/mvc` |
| `@RequestMapping` | Controller path | `/api/items` |
| `management.endpoints.web.base-path` | Actuator endpoints | `/actuator` |

When Actuator uses the **same** main port, `base-path` is normally relative to the servlet context path. When using a separate `management.server.port`, management `base-path` has a different scope; check the Management endpoints docs.

### 4.5. WAR on External Tomcat

Filename `orders.war` normally sets context path `/orders`; `ROOT.war` creates the root context unless overridden by Context configuration. Host/Manager Context configuration decides; merely putting `server.servlet.context-path=/foo` inside the WAR does not make Tomcat automatically deploy to `/foo`.

To preserve the same URL when moving JAR→WAR, plan carefully:

```text
Embedded: context-path=/orders, JAR on :8080
External: orders.war deployed as /orders, Connector :8080
Edge: preserve /orders or deliberately rewrite path
```

Do not configure context-path twice and accidentally create `/orders/orders`.

## 5. Externalized Configuration: Why YAML Looks Right Yet Runtime Differs

### 5.1. Not Only `application.yaml` Is Read

Spring Boot has many `PropertySource` layers with precedence. Common examples:

- Default values set by `SpringApplication`.
- Config data inside the JAR/WAR.
- External and profile-specific config data.
- OS environment variables.
- JVM system properties.
- Servlet init parameters/JNDI in deployed WARs.
- Spring `SPRING_APPLICATION_JSON`.
- Command-line arguments (if enabled).
- Test-specific config sources in test environments.

The exact order is **defined by versioned Externalized Configuration docs**. Do not memorize a simplified list and use it to arbitrate cases involving `@PropertySource`, imports, profiles, tests, or application JSON.

### 5.2. A Clear Override Example

Inside the WAR/JAR:

```yaml
server:
  port: 8080
```

Deployment environment:

```bash
export SERVER_PORT=9090
java -jar orders.jar
```

Embedded Tomcat normally listens on 9090 because the environment source overrides the file. If run with:

```bash
java -jar orders.jar --server.port=9191
```

the command-line option overrides file-based config and normally overrides environment sources per the documentation. Thus you must never check only the Git version of `application.yaml` and assert runtime is using 8080.

### 5.3. Profile-Specific Config

```yaml
# application.yaml
server:
  port: 8080
---
spring:
  config:
    activate:
      on-profile: staging
server:
  port: 9080
```

If `staging` is an active profile, the value 9080 from that document can apply unless a higher-priority property source overrides it. Note that the YAML multi-document separator `---` behaves differently from three separate YAML files.

Do not place plaintext production passwords/keystores inside a profile-specific JAR file simply because the filename contains "prod."

### 5.4. Config Import and Location

`spring.config.location` and `spring.config.additional-location` can alter config source locations, while `spring.config.import` brings additional documents into the loading process. If external config is missing or profile activation behaves unexpectedly, the server may fall back to surprising defaults.

For multi-layered deployments, capture a manifest showing:

```text
Build artifact: orders.jar
Spring Boot: 4.2.0
Active profiles: staging
Config locations: internal + external mounted directory
Overrides: OS env + trusted secret manager
Effective server port: 9080
Effective context path: /orders
Effective connector timeout: verified at runtime
```

Never log sensitive configuration values.

### 5.5. One Config Directory with Two Formats

If both `application.properties` and `application.yaml` exist in the same location, precedence is defined by Spring Boot; do not keep both to "see which one wins." Standardize on one format to prevent maintenance confusion, or prove precedence via runtime property origin.

## 6. Connector Capacity: Threads, Connections, and Accept Backlog

### 6.1. Basic Embedded Tomcat Properties

Per the Spring Boot 4.2 property appendix:

| Property | Appendix Default | Function |
|---|---:|---|
| `server.tomcat.threads.max` | 200 | Request worker thread cap in the corresponding pool model |
| `server.tomcat.threads.min-spare` | 10 | Minimum spare threads |
| `server.tomcat.max-connections` | 8192 | Simultaneous connections accepted/processed by Connector |
| `server.tomcat.accept-count` | 100 | Desired backlog when capacity hits limit |
| `server.tomcat.max-keep-alive-requests` | 100 | Requests reused per HTTP/1.x connection |
| `server.tomcat.processor-cache` | 200 | Cached idle processor objects |
| `server.tomcat.threads.max-queue-capacity` | 2147483647 | Backing queue capacity setting per implementation |
| `server.tomcat.mbeanregistry.enabled` | false | Enables embedded Tomcat MBean registration per Boot |

These defaults come from the **Boot 4.2 Appendix** and do not automatically apply when using a shared Executor or Spring virtual threads. Do not apply them to Tomcat 9 or external servers.

### 6.2. `maxConnections` Differs from `threads.max`

```mermaid
flowchart LR
    C[Clients and upstream proxies] --> S[TCP socket accept, max-connections]
    S --> I[Idle keep-alive sockets]
    S --> W[Request processing executor]
    W --> A[Servlet / Controller / JDBC]
```

Tomcat NIO can keep thousands of **idle** HTTP keep-alive sockets open without holding a separate request worker thread for each socket. If `maxConnections` hits its ceiling while busy threads are low, raising `threads.max` usually will not fix the real bottleneck.

### 6.3. `accept-count` Is Not an Application Request Queue

`server.tomcat.accept-count` maps to Tomcat/OS listen backlog semantics; the OS may cap the effective value via kernel settings. It does not mean a Spring MVC business queue holding 100 parsed HTTP requests. Increasing backlog can make clients wait longer rather than making the application process faster.

### 6.4. Relationship with the JDBC Pool

An example:

```text
Tomcat threads.max          = 200
JDBC pool max               = 20
Average requests waiting DB = 120
CPU                         = 20%
p99 request latency         = 4 seconds
```

This is likely a DB pool bottleneck, not a lack of Tomcat threads. Increasing threads to 400 may increase queueing at the DB and worsen p99. Always measure CPU, busy threads, request latency, DB pool pending/acquire time, and downstream timeouts.

### 6.5. Virtual Threads

Spring Boot 4.2 provides `spring.threads.virtual.enabled=true`; the documentation explicitly notes that `server.tomcat.threads.max` and `server.tomcat.threads.min-spare` **have no effect when virtual threads are enabled**.

```yaml
spring:
  threads:
    virtual:
      enabled: true
```

Do not treat virtual threads as unlimited compute/memory or expect them to automatically make JDBC non-blocking. Set concurrency limits/backpressure downstream, and measure GC, pinning/CPU, and thread-related instrumentation per JDK/version.

## 7. Connection Timeout and HTTP Keep-Alive

### 7.1. Do Not Confuse the Two Timers

- `server.tomcat.connection-timeout`: time the Connector waits for the request URI line after accept (per Tomcat/Boot docs).
- `server.tomcat.keep-alive-timeout`: wait time for **the next request** on an HTTP connection that already finished a prior request.

When keep-alive timeout is not set explicitly, it inherits connection timeout per docs. It is **not the maximum execution time of a Controller method**.

### 7.2. Illustrative Configuration

```yaml
server:
  tomcat:
    connection-timeout: 20s
    keep-alive-timeout: 15s
    max-keep-alive-requests: 100
```

Keeping HTTP keep-alive longer reduces connect/handshake churn under continuous traffic, yet consumes sockets/FDs/native state when many clients are idle. If Nginx upstream cache TTL exceeds backend keep-alive, stale reuse/resets can occur; coordinate proxy and backend timeouts.

### 7.3. Some Timeouts Are Not Under `server.tomcat.*`

| Event | Relevant Configuration to Check |
|---|---|
| JDBC connection acquisition | DataSource/pool config, JDBC driver |
| HTTP outbound call | HTTP client connect/read/request timeout |
| Async Servlet lifecycle | Servlet async timeout/Connector customizer |
| WebSocket inactivity | Jakarta WebSocket session idle + proxy |
| Nginx waiting for response | `proxy_read_timeout` |
| LB HTTP idle | Cloud LB/ingress config |
| Business deadline | App service timeout/cancellation |
| Graceful shutdown phase | `spring.lifecycle.timeout-per-shutdown-phase` |

Do not increase connection timeout to cure a 30-second slow database query.

### 7.4. `-1` Is Not a Default Optimal Value

`server.tomcat.keep-alive-timeout=-1` can wait indefinitely. On a public service this can hold idle connections open for a long time, raising FD/resource pressure and hindering draining. Choose finite timeouts via benchmarks rather than copying "infinite" settings from a blog post.

## 8. HTTP/2, TLS, and SSL Bundles

### 8.1. `server.http2.enabled`

Spring Boot 4.2 documents:

```yaml
server:
  http2:
    enabled: true
```

This property requests HTTP/2 support **if the environment/server supports it**; it does not guarantee every external Internet client speaks HTTP/2. HTTP/2 depends on TLS/ALPN, protocol support, and the proxy chain.

If client→CDN uses HTTP/2 while CDN→Tomcat uses HTTP/1.1, enabling HTTP/2 on Tomcat does not change HTTP/2 at the edge. Verify at the exact hop using `curl --http2 -I ...`, reverse proxy status, and Tomcat config.

### 8.2. Spring Boot SSL

Key concepts:

- `server.ssl.*`: configures inbound TLS on the embedded web server.
- `server.ssl.bundle`: name of an SSL bundle declared under `spring.ssl.bundle.*`.
- `server.ssl.client-auth`: mTLS client authentication mode when valid trust material exists.
- `management.server.ssl.*`: separate TLS for the management server if running on a separate port.

Do not mistake `server.ssl.enabled=true` in a default table for a server automatically speaking HTTPS—certificate/key material and a properly configured Connector are required; if TLS is unconfigured, the service may still serve HTTP.

### 8.3. Conceptual SSL Bundle Example

```yaml
spring:
  ssl:
    bundle:
      pem:
        orders:
          keystore:
            certificate: /run/secrets/tls/tls.crt
            private-key: /run/secrets/tls/tls.key

server:
  port: 8443
  ssl:
    bundle: orders
  http2:
    enabled: true
```

This is a **Spring Boot 4.x illustration**. Before using it, check SSL Bundle docs for your exact version, secret formats, and filesystem permissions. Never keep private keys in Git/JARs, and do not issue self-signed certificates for production.

### 8.4. TLS Termination at the Reverse Proxy

More commonly:

```text
Public client --HTTPS--> LB/Ingress --HTTP or TLS/mTLS--> embedded Tomcat
```

If TLS terminates at the LB, `server.ssl.*` may be unnecessary on the app unless the backend hop must be encrypted. However, Spring MVC still needs to know the public scheme is `https` when generating redirects, cookies, and absolute URLs—solve this using forwarded headers **from a trusted proxy**, not by faking server HTTPS wrongly.

## 9. Reverse Proxies and Forwarded Headers by Boot Version

### 9.1. Common Scenario

Client accesses:

```text
https://shop.example.test/orders
```

Proxy forwards the request to:

```text
http://10.0.2.15:8080/orders
```

If the app does not handle forwarded headers properly, redirects may become `http://10.0.2.15:8080/login`, `Secure` cookies may not apply as expected, CSRF/OAuth callback URIs break, or WebSocket upgrades fail.

### 9.2. Property Differences Between Branches 3.5 and 4.2

**Spring Boot 3.5:**

```yaml
server:
  forward-headers-strategy: native
```

**Spring Boot 4.2:**

```yaml
server:
  request:
    header:
      forwarded:
        strategy: native
```

Common values: `native` (container-specific handling), `framework` (Spring `ForwardedHeaderFilter`/stack), `none`. Do not arbitrarily stack `native` and `framework` together or treat them as a substitute for protecting the trust boundary.

### 9.3. You Must Protect the Proxy Trust Chain

Headers such as `X-Forwarded-For`, `X-Forwarded-Proto`, and `Forwarded` can be spoofed by clients if the edge does not strip/sanitize them. Therefore:

1. Never expose backend ports directly to untrusted networks.
2. Trust only proxies on a verified list.
3. Have the edge overwrite/strip untrusted client-supplied forwarded headers.
4. Have the proxy send accurate proto/host/port to avoid Host header injection.
5. Pick a single forwarded-header handling strategy.
6. Verify `request.isSecure()`, scheme, remote IP, redirects, and cookie flags.

Do not simply configure "trust all proxies" to stop a redirect loop.

### 9.4. `remoteip.internal-proxies` Changed Its Expression Format

The Spring Boot 3.5 appendix describes `server.tomcat.remoteip.internal-proxies` as a **regex**. The Boot 4.2 appendix allows a **comma-separated CIDR list or regex**, with the new default described using CIDRs.

Do not copy a long regex verbatim from a Boot 3.5 guide assuming it matches all CIDRs in Boot 4.2. Check your version and actual proxy path: Kubernetes/ingress CIDRs differ from VM private networks. Always verify which layer sits in front of Tomcat and which layer sanitizes headers.

### 9.5. Redirect Context Root Property Was Renamed

Boot 3.5:

```properties
server.tomcat.redirect-context-root=false
```

Boot 4.2:

```properties
server.tomcat.servlet.redirect-context-root=false
```

Tomcat has a mechanism to redirect and append a trailing slash at the Context root; in TLS-terminated-at-proxy topologies, Boot docs note considering setting this to false so scheme/redirects behave properly. Yet the decision must align with actual routing rather than toggling it to hide `X-Forwarded-*` bugs.

### 9.6. When to Use `framework`?

If the application needs Spring handling instead of container native (for example applying forwarded header semantics to certain APIs per Spring Framework), you can select:

```yaml
server:
  request:
    header:
      forwarded:
        strategy: framework
```

This is Boot 4.2 syntax. Do not stack a custom `ForwardedHeaderFilter` and `RemoteIpValve` if you do not understand their ordering; double processing can corrupt request scheme/client IP and widen the spoofing surface.

## 10. Headers, URL Parser, and Body Limits

### 10.1. Boot 4.2 Request Header Limit

```yaml
server:
  max-http-request-header-size: 8KB
```

The appendix documents an **8KB** default. With Tomcat, this limit applies to the combined request line + header names/values per Tomcat semantics, differing from some other implementations. Raising it to 1MB because of huge cookies can create memory pressure under high concurrency.

### 10.2. HTTP Response Header Limit

```yaml
server:
  tomcat:
    max-http-response-header-size: 8KB
```

The response header limit is separate from the request header limit. If an app emits many `Set-Cookie` headers or an overly long `Content-Security-Policy`, assess the actual requirement before increasing it. Do not treat the response header limit as a fix for large HTTP body payloads.

### 10.3. Form Field, Parameter, and Multipart Part Counts

Examples of keys present in the Boot 4.2 appendix:

```yaml
server:
  tomcat:
    max-http-form-post-size: 2MB
    max-parameter-count: 1000
    max-part-count: 50
    max-part-header-size: 512B
    max-swallow-size: 2MB
```

Values from the Boot 4.2 appendix serve as **illustrative defaults**, not necessarily suitable for every form. Specifically, `max-parameter-count` in the Boot 3.5 appendix is documented as **10000**, whereas in Boot 4.2 it is **1000**—a change that can affect apps receiving forms/queries with many parameters after an upgrade.

### 10.4. Multipart Uses a Different Namespace

An upload typically requires:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 15MB
```

This is Spring Servlet multipart config, **not** `server.tomcat.max-http-form-post-size`. Identify the `Content-Type` (multipart vs. urlencoded), proxy max body size, disk temp directory, and thresholds across every hop. Do not increase just one value and assume 100MB uploads now work.

### 10.5. URI Encoding and Relaxed Characters

`server.tomcat.uri-encoding` defaults to `UTF-8`. Options `relaxed-path-chars` and `relaxed-query-chars` permit only a Tomcat-constrained character set; do not turn them on indiscriminately to bypass HTTP parser validation. If a client sends unencoded URIs, fix the client encoding first.

HTTP request smuggling and parser ambiguity are not solved by "allowing every special character."


## 11. Compression, Charset, and Response Behavior

### 11.1. Response Compression

Spring Boot provides the common group:

```yaml
server:
  compression:
    enabled: true
    min-response-size: 2KB
    mime-types:
      - text/html
      - text/plain
      - text/css
      - application/json
      - application/javascript
```

By default `server.compression.enabled=false` per the Boot 4.2 appendix. Enabling compression can reduce bandwidth while adding CPU cost and minor latency on very short responses. Measure empirically across JSON, HTML, streaming, and file/downloads.

**Do not compress every response blindly**: already-compressed content (PNG, ZIP) or responses mixing secrets with attacker-controlled input over TLS require evaluating risks like BREACH. With a CDN/reverse proxy already compressing, avoid double compression and verify the actual `Content-Encoding`.

### 11.2. Charset: Namespace Change from Boot 3.5 to 4.2

Boot 3.5:

```properties
server.servlet.encoding.charset=UTF-8
server.servlet.encoding.force-request=true
```

Boot 4.2:

```properties
spring.servlet.encoding.charset=UTF-8
spring.servlet.encoding.force-request=true
```

In Boot 4.2, `server.servlet.encoding.mapping.*` remains servlet-specific mapping, whereas the primary HTTP encoding filter configuration moved under `spring.servlet.encoding.*`. Do not search for or set `server.servlet.encoding.charset` in Boot 4.2 just because you saw it in an older blog.

### 11.3. URI Encoding Is Not Response Body Encoding

- `server.tomcat.uri-encoding`: decodes URIs in Connector/Tomcat.
- `spring.servlet.encoding.charset`: HTTP Servlet request/response character encoding in Spring Boot.
- `Content-Type: application/json;charset=UTF-8`: negotiated content type/serialization contract.
- `server.compression.*`: content compression, unrelated to encoding charset.

Garbled Vietnamese payload text may come from serializers/headers/browsers rather than Tomcat URI encoding.

### 11.4. Caching Resources

Boot 4.2 has:

```yaml
server:
  tomcat:
    resource:
      allow-caching: true
      cache-ttl: 5s
      cache-max-size: 10MB
```

This is Tomcat's static resource cache, not the Spring Cache abstraction or CDN cache. Do not use it to replace `Cache-Control`, ETags, versioned asset paths, or CDN policies. When deploying a new WAR, verify client cache invalidation separately.

## 12. `HttpSession` and Session Cookies

### 12.1. Session Timeout

```yaml
server:
  servlet:
    session:
      timeout: 30m
```

Per the Boot 4.2 appendix, the default is `30m`. This is the **Servlet session inactivity timeout**, not the time the server is allowed to spend processing a single request. Sessions expire after inactivity per Servlet Manager semantics.

If the app uses external Spring Session/Redis or SSO tokens, distinguish the lifetimes of `HttpSession`, session store TTL, and access tokens. Adjusting timeout at only one layer can cause unexpected logouts or sessions never revoking properly.

### 12.2. Important Cookie Attributes

```yaml
server:
  servlet:
    session:
      cookie:
        http-only: true
        secure: true
        same-site: lax
        path: /orders
```

Meaning:

- `HttpOnly`: mitigates cookie access via JavaScript.
- `Secure`: sends cookie only over HTTPS per browser semantics.
- `SameSite`: restricts cookie sending in cross-site contexts; check OAuth/OIDC redirects and embedding.
- `Path`: cookie scope aligned with Context/route.
- `Domain`: avoid widening cookie scope across unnecessary subdomains.

**Do not assume `secure: true` gives the app TLS on the backend**; the `Secure` cookie flag is a browser policy. With HTTPS at the LB and HTTP backend, the app needs proper forwarded-proto/secure request handling.

### 12.3. `server.servlet.session.persistent` Is Not HA

Boot 4.2 defaults to `server.servlet.session.persistent=false` and offers `server.servlet.session.store-dir` for container-supported persistence. Enabling persistence in a single embedded Tomcat **does not create cluster replication**, does not replace a shared session store, and does not keep sessions alive if a Pod/storage node is lost.

For multi-Tomcat clusters, choose an explicit architecture: stateless/JWT, Sticky + replication, or external Spring Session/shared store. Do not equate "session survives process restart on same disk" with "session survives instance failure."

### 12.4. Sessions and Actuator

Actuator health returning `UP` does not guarantee an `HttpSession` from node A can be read on node B. For session-based business flows, run a cookie-jar/marker test through the LB, verifying authentication and user state.

## 13. Access Logging, JULI, and the Embedded Tomcat Directory

### 13.1. Application Logs Differ from Access Logs

- `logging.level.*`: controls application/framework loggers.
- `server.tomcat.accesslog.*`: configures Tomcat `AccessLogValve` for request/response metadata.
- `catalina.*.log`/JULI: Tomcat internal logging in external deployments.
- Reverse proxy access log: a separate source that can capture 502/504 before requests reach Tomcat.
- Tracing/metrics: per-request latency/error histograms, not a replacement for raw logs.

Do not crank up `logging.level.org.apache.catalina=DEBUG` thinking you enabled HTTP access logs.

### 13.2. Boot 4.2 Access Log Example

```yaml
server:
  tomcat:
    basedir: /var/lib/orders/tomcat
    accesslog:
      enabled: true
      directory: logs
      prefix: orders_access
      suffix: .log
      pattern: '%h %t "%r" %s %b %{ms}T'
      rotate: true
      max-days: 14
```

Log path/retention values are illustrative; container images often have immutable root filesystems, requiring a writable volume or routing to a log collector. If `basedir` is unspecified, Boot embedded Tomcat may use a **temporary directory**; do not treat logs in temp as durable or guaranteed to be read by collectors.

### 13.3. Tomcat 11 Duration Tokens Must Have Units

In Tomcat 11 `AccessLogValve`:

- `%D`: processing duration in **microseconds**.
- `%T`: processing duration in **seconds**.
- `%{ms}T`: duration in **milliseconds**.
- `%F`: time until response commit in **milliseconds**.

The sample uses `%{ms}T` so pipelines parse the column as milliseconds and convert to seconds if storing Prometheus metrics. This is **not** browser end-to-end latency if an LB/network sits in front.

### 13.4. Handling Secrets and Retention

Do not log Cookie, Authorization, query strings, session IDs, or JWTs in access logs unless authorized with masking/sanitization. Enforce proper retention and ACLs; daily rotation does not guarantee deletion after that exact day count if a collector or external log pipeline retains copies.

### 13.5. External Tomcat Differs

When running an external WAR, `server.tomcat.accesslog.*` inside the WAR **does not replace** `AccessLogValve` on the Host/Engine/Context of external Tomcat. Edit the proper `server.xml`, `context.xml`, or platform-team-managed config under change control. Application request logging via Filter/Micrometer may exist independently of container access logs.

## 14. Graceful Shutdown and Application Lifecycle

### 14.1. `server.shutdown` and Phase Timeout

Both Boot 4.2 and Boot 3.5 appendices record `server.shutdown=graceful` as default for supported servers. You can declare explicitly:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

`spring.lifecycle.timeout-per-shutdown-phase` adjusts the deadline per Spring lifecycle phase group. **Do not** treat this figure as a guarantee that all WebSockets/DB transactions complete, nor as the cloud LB drain configuration.

### 14.2. Path of a Deployment Restart

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant L as Load balancer
    participant S as Spring Boot / embedded Tomcat
    participant D as Database
    O->>L: Remove or mark instance not ready
    Note over L,S: Wait for routing propagation
    O->>S: SIGTERM / graceful application stop
    S->>S: Stop accepting new requests; drain in-flight
    S->>D: Finish or rollback active transactions
    S-->>O: JVM process exits
    O->>L: Add replacement only after readiness
```

This is a target diagram. Ingress/Kubernetes readiness propagation and signal handling vary by environment. Do not assume a Spring Boot property replaces the LB stopping new requests.

### 14.3. Hard Crashes Differ from Graceful Shutdown

If a container receives `SIGKILL`, is OOMKilled, or the host crashes, lifecycle callbacks are not guaranteed to run. In-memory `HttpSession`, sockets, and in-flight request state can be lost. Stateful apps need session replication/external stores; transactions need idempotency and recovery logic.

### 14.4. WebSocket/SSE and Long-Running Requests

WebSocket connections and SSE streams can stay open for hours. HTTP graceful shutdown cannot migrate live sockets to another node. Clients must reconnect/re-auth with retry backoff and replay per business requirements. Do not stretch `timeout-per-shutdown-phase` toward infinity to hold unbounded sessions.

### 14.5. Embedded vs. External

- Embedded: Spring Boot participates in controlling the web server lifecycle.
- External: Tomcat service/Connector/Host lifecycle is managed by the container; `server.shutdown` inside a WAR is not a switch to restart all of Tomcat.
- Kubernetes/VM: readiness, drain timeout, stop signals, and kill deadlines have their own priorities.

Verify the **actual elapsed time from SIGTERM to socket closure** and the 5xx rate during rollouts.

## 15. Enabling Actuator and Observing Actual Configuration

### 15.1. Use Actuator with Appropriate Scope

Actuator exposes health, metrics, `env`, `configprops`, `conditions`, and other endpoints depending on dependencies/permissions.

In production expose only necessary endpoints, for example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
```

This is a fragment for an application that has the Actuator dependency; without the Actuator starter, HTTP endpoints do not appear automatically. Never expose `env,configprops,beans,heapdump,threaddump` to the Internet because they are highly sensitive.

### 15.2. `env` and `configprops` Distinguish Sources from Bound State

- `/actuator/env`: properties in the Spring `Environment`, with property source/origin where available.
- `/actuator/configprops`: bound `@ConfigurationProperties` beans.
- `/actuator/conditions`: auto-configuration conditions and match/no-match reasons.
- `/actuator/health`: health contributors, not complete runtime connector settings.

These endpoints help when YAML says `server.port: 8080` yet the process listens on 9090 due to CLI/env overrides. **However**, seeing `server.tomcat.max-connections=4096` in Spring `Environment` does not prove an external Tomcat Connector actually uses 4096.

### 15.3. Sanitization and Security

Spring Boot Actuator sanitizes sensitive values in `env/configprops` by default. Never set `management.endpoint.env.show-values=always` in production just to debug. Even when authenticated, configuration views can reveal internal URLs and secrets.

If inspection is required, use a secured admin channel with tight roles, temporary exposure under change control, and access auditing.

### 15.4. Separate Management Port

```yaml
management:
  server:
    port: 9091
    address: 127.0.0.1
```

Spring Boot can create a separate management server in supported models. In that case `management.endpoints.web.base-path` does not necessarily share the `server.servlet.context-path` prefix as on a shared port; verify the actual URL. `management.server.address` is documented as requiring a separate management port.

If running in a container where Prometheus scrapes over the network, binding loopback can break scraping; protect via NetworkPolicy/Service/ACLs instead of making the management port public.

## 16. MBeans, Metrics, and Tomcat Runtime Correlation

### 16.1. Tomcat MBean Registry May Be Disabled by Default

Per the Boot 4.2 appendix:

```properties
server.tomcat.mbeanregistry.enabled=false
```

is the default. If Tomcat JMX MBeans are needed, consider:

```yaml
server:
  tomcat:
    mbeanregistry:
      enabled: true
```

Do not enable public remote JMX. Enabling the registry has overhead/management attack surface and does not replace Micrometer metrics.

### 16.2. `GlobalRequestProcessor` Differs from Application Metrics

Tomcat JMX exposes `requestCount`, `errorCount`, `processingTime`, and `maxTime`. In Tomcat, `errorCount` counts errors by container semantics, including status codes 400 and above, **not public 5xx SLOs**.

Spring Boot/Micrometer HTTP request metrics can track normalized routes/statuses/outcomes when properly instrumented, usually better suited for API p95/5xx calculations. Proxy logs capture 502/504 errors that never reached Tomcat.

### 16.3. Do Not Confuse `thread.max` with Actual Throughput

Runtime metrics to view side by side:

```text
RPS at edge and Tomcat
p50/p95/p99 request duration
HTTP status counts, 5xx and proxy timeouts
Tomcat busy threads/executor queue
Open TCP connections and keep-alive
JDBC pool pending/acquisition time
GC pauses, CPU, RSS, direct memory
TLS handshakes and connection churn
```

A workload with 200 Tomcat threads and a DB pool of only 20 can bottleneck at the database before CPU runs high. Never increase `server.tomcat.threads.max` before identifying the bottleneck.

### 16.4. JMX in External WARs

In external Tomcat, MBeans are mostly registered by the Tomcat container according to its own config; Boot's `server.tomcat.mbeanregistry.enabled` inside a WAR does not replace that mechanism. Inspect the actual JMX ObjectNames present on the JVM and their access controls.

## 17. When Properties Are Insufficient: `TomcatServletWebServerFactory` Customizer

### 17.1. Why Customizers Are Needed

Boot cannot provide a top-level property for every option across every Tomcat version. To tune a Connector, Context, Valve, or thread pool option not exposed in the appendix, Spring Boot provides `WebServerFactoryCustomizer<TomcatServletWebServerFactory>` for embedded servlet servers.

**Use imports matching your Boot version.** In Spring Boot 4.2, the Tomcat factory resides in package `org.springframework.boot.tomcat.servlet`; many Boot 3.x examples using the old package will not compile on Boot 4.x.

### 17.2. Boot 4.2 Java Example — Connector Async Timeout

```java
package com.example.orders.config;

import java.time.Duration;
import org.springframework.boot.tomcat.servlet.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.stereotype.Component;

@Component
public final class TomcatAsyncTimeoutCustomizer
        implements WebServerFactoryCustomizer<TomcatServletWebServerFactory> {

    @Override
    public void customize(TomcatServletWebServerFactory factory) {
        factory.addConnectorCustomizers(connector ->
                connector.setAsyncTimeout(Duration.ofSeconds(20).toMillis()));
    }
}
```

This example applies to **embedded Tomcat**. It sets the Connector's default async request timeout via Tomcat's API, **not** identical to a business timeout or database query timeout. The application can still set `AsyncContext.setTimeout()` individually. Do not put this class in an external WAR expecting it to modify the Tomcat service's Connector.

### 17.3. Watch Customizer Order

Spring Boot provides auto-configured customizers; user-defined customizers also apply according to order. The 4.2 Embedded Web Servers docs state that auto-configured customizers have order `0` and normally run before app-defined customizers unless explicit ordering is specified.

If multiple customizers write the same attribute, the result depends on ordering and factory logic; do not rely on "`application.yaml` always beats customizers." Verify order and **effective Connector attributes** via tests/runtime inspection.

### 17.4. When Is a Custom Factory Bean Needed?

A custom `TomcatServletWebServerFactory` bean can replace the default auto-configured factory, though Boot docs note auto-configured customizers still apply to that factory. This is a **last resort** when properties and customizers fall short.

Before using a custom factory, ask:

1. Does the option already exist in the Boot appendix?
2. Which Tomcat attribute does any property map to?
3. Can a small tested customizer handle it?
4. Do default Valves/Connectors need to be removed?
5. When Boot/Tomcat upgrades, will the API/hooks change?
6. Is this running on external Tomcat, where the factory will not run?

### 17.5. Every Customizer Should Have an Integration Test

A Spring `Environment` unit test only proves a property parsed. A test confirming connector effects must **start embedded Tomcat** with the real config and read runtime attributes via JMX or protocol checks, rather than just asserting on a property bean.

For example, setting `keepAliveTimeout=15s`, reusing HTTP/1.1, and watching idle socket closure; results can be affected by HTTP client pools/proxies and timing, so design isolated tests.

## 18. Traditional WAR Deployment: Do Not Put Config on the Wrong Layer

### 18.1. When to Choose External WAR?

An organization with an existing Tomcat service hosting multiple WARs, centrally managing TLS/JNDI/Connectors, or requiring hot deploys may choose WAR instead of executable JAR.

Spring Boot supports traditional deployment with `SpringBootServletInitializer`, `war` build packaging, and the Tomcat starter in `provided`/`providedRuntime` scope for the exact version.

### 18.2. Illustrative Entry Point

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(SpringApplicationBuilder builder) {
        return builder.sources(OrdersApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

This is skeleton code; matching Spring Boot version, Servlet API, and build dependencies are required. If a WAR can run via `java -jar` through build plugin support, that is the **embedded startup path**, distinct from external Tomcat deploying the same WAR.

### 18.3. Maven `provided` Scope

Example dependency snippet; verify the starter name for your Boot version:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-tomcat</artifactId>
    <scope>provided</scope>
</dependency>
```

In Boot 4.x, specialized starters (Web MVC/Servlet/runtime) have changed dependency names compared to Boot 3.x. Read **Traditional Deployment** and Dependency Versions for the exact 4.2/3.5 release. Do not copy dependency coordinates verbatim from a 3.x project and merge them into a 4.2 BOM.

### 18.4. What Still Belongs to the WAR?

The following are usually still managed by the Spring application:

- Spring MVC controllers, filters, validation.
- Application business beans/lifecycles.
- App-created DataSource config; or it may use a container JNDI DataSource.
- `logging.level.*` for app loggers per framework.
- `management.endpoint.*` per Actuator integration.
- Appropriate `spring.mvc.*` / serialization / multipart settings.

Items belonging to the Tomcat service/Context, such as Connector port and server-level Valves, must be configured externally.

### 18.5. Paths Under External WAR

Example:

```text
Tomcat Connector: :8080
WAR file: orders.war
Tomcat Context: /orders
Spring Controller: @GetMapping("/api/items")
Effective URL: http://host:8080/orders/api/items
```

Do not put `server.servlet.context-path=/orders` inside a WAR expecting the container to adopt it as the Context name. Check deployment descriptors and `server.xml`/`context.xml`.

### 18.6. JSP Limitations in Executable JARs

Spring Boot docs note that JSPs are **not supported in executable JARs** with embedded Tomcat; use WAR packaging if JSP is needed under supported layouts. This is a packaging constraint—no magic `server.*` property makes all JSPs work inside an executable JAR.

## 19. Mapping Table: Boot Property ↔ Tomcat Component

| Purpose | Spring Boot 4.2 Property | Related Tomcat Component |
|---|---|---|
| Listen port | `server.port` | Connector port |
| Bind interface | `server.address` | Connector address |
| Context root | `server.servlet.context-path` | Context path (embedded) |
| Session idle | `server.servlet.session.timeout` | Servlet Session Manager |
| Cookie flags | `server.servlet.session.cookie.*` | Servlet session cookie settings |
| HTTP/2 enable | `server.http2.enabled` | HTTP/2 UpgradeProtocol/ALPN |
| Inbound TLS | `server.ssl.*` / `server.ssl.bundle` | Connector SSLHostConfig |
| Worker threads | `server.tomcat.threads.max` | Internal executor/threads |
| Connection limit | `server.tomcat.max-connections` | Endpoint `maxConnections` |
| Listen backlog | `server.tomcat.accept-count` | Connector `acceptCount` |
| Initial request timeout | `server.tomcat.connection-timeout` | Connector `connectionTimeout` |
| Idle keep-alive | `server.tomcat.keep-alive-timeout` | Connector `keepAliveTimeout` |
| Reuse request count | `server.tomcat.max-keep-alive-requests` | Connector `maxKeepAliveRequests` |
| Request header size | `server.max-http-request-header-size` | Tomcat HTTP parser/header limit |
| Response header size | `server.tomcat.max-http-response-header-size` | Connector header limit |
| URL parameter count | `server.tomcat.max-parameter-count` | Connector parameter parser |
| Access log | `server.tomcat.accesslog.*` | `AccessLogValve` (embedded) |
| Request logging levels | `logging.level.*` | Spring/JUL/SLF4J loggers |
| Static resource cache | `server.tomcat.resource.*` | Tomcat WebResource cache |
| Forwarded headers | `server.request.header.forwarded.strategy` | `RemoteIpValve` or Spring handling |
| Servlet charset | `spring.servlet.encoding.*` | Spring encoding filter |
| Graceful shutdown | `server.shutdown` | Embedded server lifecycle |
| JMX MBeans | `server.tomcat.mbeanregistry.enabled` | Embedded Tomcat MBean registry |

**Table limitations:** not every property applies in external Tomcat. Settings checked at runtime may be overridden by another customizer or disappear when swapping the web server engine.

## 20. Properties Renamed or Changed Between 3.5 and 4.2

### 20.1. Key Migration Table

| Spring Boot 3.5 | Spring Boot 4.2 | Notes |
|---|---|---|
| `server.forward-headers-strategy` | `server.request.header.forwarded.strategy` | Boot 4.2 rename/deprecation |
| `server.tomcat.redirect-context-root` | `server.tomcat.servlet.redirect-context-root` | Moved to servlet-specific group |
| `server.tomcat.use-relative-redirects` | `server.tomcat.servlet.use-relative-redirects` | Moved to servlet-specific group |
| `server.tomcat.additional-tld-skip-patterns` | `server.tomcat.servlet.additional-tld-skip-patterns` | Moved to servlet-specific group |
| `server.servlet.encoding.charset` | `spring.servlet.encoding.charset` | Encoding filter namespace moved |
| `server.servlet.encoding.force-request` | `spring.servlet.encoding.force-request` | Verify sibling properties |
| `server.tomcat.remoteip.internal-proxies` regex | Same key, CIDR list or regex | Semantics and default description changed |
| `server.tomcat.max-parameter-count` default 10000 | Same key, default 1000 | Risk of rejecting large forms/queries |
| `server.tomcat.use-relative-redirects` default false | `server.tomcat.servlet.use-relative-redirects` default true | Review redirects/canonical URLs after upgrade |
| `server.tomcat.threads.max` default 200 | Same key, default 200 | No effect with virtual threads |

Old names may remain in 4.2's **Deprecated Application Properties** and temporarily work via compatibility/migration support. That **does not** make them safe to keep using. Update to the target version's standard name and remove legacy config after testing.

### 20.2. Dependency/API Changes Beyond Property Renames

When upgrading Boot 3.5 → 4.2, also review:

- Spring Framework 6.2 → 7.1 compatibility.
- Tomcat 10.1 → 11 and Servlet 6.0 → 6.1 behavior.
- Starter packaging/module splits and dependency names.
- Java imports for embedded Tomcat factory/customizers.
- Jackson/serialization framework version.
- Spring Security/session/CSRF behavior.
- Native/AOT build pipeline, if used.
- Jakarta APIs supplied by external WAR containers.
- Test/runtime tooling and Gradle/Maven plugin support.

Do not judge an upgrade ready merely because no `server.*` keys show errors in the IDE.

### 20.3. Properties Migrator Helps Yet Does Not Replace Review

Spring Boot provides `spring-boot-properties-migrator` to diagnose renamed/unsupported properties during upgrades, with options controlling warning/error failure levels. This is a **temporary** aid to be removed once migration per docs is complete.

Do not keep the migrator to force Boot 4.2 into permanently supporting 3.5 config. Nor assume it catches every semantic change such as altered defaults, Tomcat connector behavior, or external container ownership.


## 21. Documentation Verification Process Before Changing a Property

### 21.1. Six-Step Source Verification

**Step 1 — Record actual versions.** Identify Spring Boot plugin/BOM, resolved embedded Tomcat dependency, JDK, and Servlet version. Distinguish deployment mode: `java -jar` vs. external WAR.

**Step 2 — Pick versioned docs in the URL.** For example, if the build actually runs Boot 4.2, use `https://docs.spring.io/spring-boot/4.2/appendix/application-properties/` rather than a generic "Spring Boot latest" post or Boot 2.7 docs.

**Step 3 — Search the exact key.** Search `server.tomcat.keep-alive-timeout` verbatim rather than guessing from a similar key. If missing, check **Deprecated Application Properties**, the migration guide, and Configuration Metadata.

**Step 4 — Identify the key's owner.** Does it belong to the Spring Boot webserver factory, Spring MVC, Actuator, JDBC pool, or external Tomcat service? If it is an external WAR, check where the container actually configures the Connector.

**Step 5 — Read unit/default and dependencies.** For instance, Duration default units, `keepAliveTimeout` inheriting `connectionTimeout`, forwarded headers needing proxy trust, and `threads.max` having no effect when virtual threads are enabled.

**Step 6 — Prove via runtime/tests.** Use startup logs, protected actuator `env`/`configprops`/`conditions`, JMX, HTTP probes, and before/after performance. Only report PASS when the observed outcome matches, never just because the app starts cleanly.

### 21.2. Configuration Decision Record Table

| Field | Illustrative Value |
|---|---|
| Issue | HTTPS proxy → app redirects to HTTP |
| App version | Boot 4.2.0, Tomcat 11 |
| Deployment | Embedded JAR |
| Property | `server.request.header.forwarded.strategy` |
| Docs source | Boot 4.2 Common Application Properties + reverse proxy docs |
| Owner | Boot embedded server / Spring request handling |
| Trust constraint | Only ingress may write `X-Forwarded-*` |
| Proposed change | `strategy: native` in staging |
| Validation | Browser `Location`, `isSecure`, remote IP, OAuth callback |
| Rollback | Revert config value / release |
| Evidence | `curl` headers + proxy/access logs + config origin |

On Boot 3.5, the property field in this table would differ; that is why every change record must pin the version.

### 21.3. Using Metadata Does Not Replace Checking Official Sources

`spring-configuration-metadata.json` provided by libraries/starters powers IDE autocomplete for names, types, and deprecated replacements. However:

- Not every custom `@Value` property automatically generates metadata.
- Unupdated dependency metadata in an IDE can diverge from runtime.
- A third-party starter may expose properties outside Common Application Properties.
- A misspelled key may **not fail fast at startup by default**; some binders silently ignore unknown keys.

Therefore use metadata to catch typos early, yet verify startup/runtime and deprecated properties.

## 22. Lab 1 — Proving Port, Context Path, and Precedence

### 22.1. Objective

On staging/local Spring Boot 4.2 with embedded Tomcat:

1. Set port 8088 and context-path `/orders`.
2. Send a request and verify the actual URL.
3. Override via OS environment and CLI.
4. Confirm each property shows the right origin.
5. Reset config and confirm no stray overrides linger.

### 22.2. Minimal Test Application

```java
package com.example.orders;

import jakarta.servlet.http.HttpServletRequest;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}

@RestController
class ServerInfoController {
    @GetMapping("/_lab/server")
    Map<String, Object> serverInfo(HttpServletRequest request) {
        Map<String, Object> details = new LinkedHashMap<>();
        details.put("contextPath", request.getContextPath());
        details.put("scheme", request.getScheme());
        details.put("serverPort", request.getServerPort());
        details.put("secure", request.isSecure());
        details.put("requestURI", request.getRequestURI());
        return details;
    }
}
```

**Use this controller only in the lab**; never expose detailed internal topology in public production. The app requires Spring MVC + embedded Tomcat dependencies matching Boot 4.2; this is not a full build file.

### 22.3. `application.yaml` for the Lab

```yaml
spring:
  application:
    name: orders-lab

server:
  port: 8088
  address: 127.0.0.1
  servlet:
    context-path: /orders
  tomcat:
    threads:
      max: 80
    max-connections: 2048
    connection-timeout: 15s
```

These numbers are for illustration only; `maxConnections` 2048 is not a production recommendation.

### 22.4. Verify via HTTP

```bash
curl --silent --show-error --fail-with-body \
  'http://127.0.0.1:8088/orders/_lab/server'
```

Expected output:

```json
{
  "contextPath": "/orders",
  "scheme": "http",
  "serverPort": 8088,
  "secure": false,
  "requestURI": "/orders/_lab/server"
}
```

This is sample output; Jackson serialization and header forwarding may alter values behind a proxy. If only `/orders/orders/_lab/server` returns results, check for duplicate paths at the proxy or `@RequestMapping`.

### 22.5. Override via CLI

```bash
java -jar orders-lab.jar --server.port=9090
```

When run this way, the URL binds to `server.port=9090` unless blocked by OS/services or another configuration layer. If the old port is still occupied by a previous process, stop that process cleanly before restarting instead of launching two instances and concluding the override failed.

### 22.6. Override via Environment

```bash
SERVER_PORT=9191 java -jar orders-lab.jar
```

This is Linux Bash syntax; PowerShell/Windows uses different environment variable syntax. After testing, clear the environment override and confirm baseline behavior. In Kubernetes, values may come from ConfigMaps/Secrets, Helm/Kustomize, or container env; distinguish generated manifests from what the process actually receives.

### 22.7. Takeaway from the Lab

If `application.yaml` states 8088 while the process listens on 9191, that is **correct** when `SERVER_PORT=9191` wins. Do not edit source files to "fix" a valid override; identify the config owner and deployment spec.

## 23. Lab 2 — Distinguishing Boot `server.*` from External WAR

### 23.1. Objective

Package the same Servlet app as a WAR and deploy it to external Tomcat 11 via Context. Verify:

- Spring MVC controllers still run.
- HTTP port/Connector belong to external Tomcat.
- WAR context-path is governed by Tomcat deployment.
- External Host's `AccessLogValve` differs from logging properties inside the WAR.
- Boot server factory customizers do not control external Connectors.

### 23.2. Preparation

1. Use Spring Boot 4.2 and servlet WAR packaging per docs.
2. Spring application extends `SpringBootServletInitializer`.
3. Embedded Tomcat starter is a provided dependency per build tool/version.
4. Deploy `orders.war` onto a compatible Tomcat 11, keeping Connector `8080` managed by Tomcat.
5. Ensure the service does not expose public admin Manager/JMX.
6. Use a staging account and never modify a shared production Context.

### 23.3. Set an Intentionally Different Port Property

Inside the WAR:

```yaml
server:
  port: 9999
  servlet:
    context-path: /different
  tomcat:
    threads:
      max: 17
```

When the WAR runs **inside external Tomcat**, do not expect it to open port 9999, Context `/different`, or Connector `threads.max=17`. The app normally still runs at `http://localhost:8080/orders/_lab/server` given the Tomcat config and Context path above.

**Note:** this experiment demonstrates ownership; it is not a recommendation to keep misleading properties inside production WARs. After the lab, remove settings outside app ownership to prevent operator confusion.

### 23.4. Inspect Runtime Properties on the Right Owner

- Inspect external `$CATALINA_BASE/conf/server.xml` to see the Connector port.
- Inspect Tomcat Manager (secured) or Context naming.
- Via JMX, inspect `Catalina:type=ThreadPool` and Connector metrics.
- Call the lab Controller to see actual `contextPath`/`serverPort`.
- Check the Tomcat Host access log for requests, not the app logger.
- If external Tomcat uses a shared Executor, inspect Executor attributes rather than Connector `maxThreads`.

### 23.5. Record the Differences

```text
application.yaml server.port:       9999
external server.xml Connector.port: 8080
observed HTTP listen:              8080

application.yaml context-path:      /different
deployed WAR Context:               /orders
observed request contextPath:       /orders
```

If observed results differ, inspect deployment descriptors, reverse proxy path rewrites, extra Connectors, or app-generated redirects. The goal is proving with data, not forcing output to match the example.

## 24. Lab 3 — Protecting Forwarded Headers Through a Proxy

### 24.1. Two Paths to Distinguish

Test the same endpoint:

```text
Direct (controlled local): http://127.0.0.1:8088/orders/_lab/server
Proxy HTTPS:               https://staging.example.test/orders/_lab/server
```

Through the proxy, the app is expected to recognize the external scheme/host/port accurately without leaking internal backend addresses in redirects.

### 24.2. Test Steps

1. In staging, allow only the LB/proxy to call the backend.
2. Configure the proxy to strip untrusted incoming forwarded headers.
3. Have the proxy set `X-Forwarded-Proto=https` and the right Host/Port for the public endpoint.
4. On Boot 4.2, use `server.request.header.forwarded.strategy=native` (or `framework` as needed).
5. Call the endpoint via proxy; verify `scheme=https` and `secure=true` when forwarded data is processed properly.
6. Check `Location` redirects from login/trailing slash and `Set-Cookie` flags.
7. Send a forged `X-Forwarded-Proto:http` from an untrusted client to the edge; the edge must overwrite/ignore it.
8. Inspect proxy logs and Spring request attributes to ensure no double processing.

### 24.3. Common Errors

| Error | Possible Cause |
|---|---|
| Redirect from HTTPS to HTTP | Forwarded proto not accepted/trusted |
| Login callback uses wrong port | Forwarded Host/Port mismatch |
| Spring sees proxy IP instead of client IP | `RemoteIpValve`/header trust misconfigured |
| Client spoofs Host via header | Proxy fails to sanitize input |
| Every request enters a redirect loop | Scheme processed twice or broken trust config |
| `Secure` cookie not sent | Actual public scheme is not HTTPS or flags/path wrong |

Never open trust to all `X-Forwarded-For` addresses via a "trust all" setting to fix IP logs. That is a security vulnerability, not merely an observability bug.

## 25. Lab 4 — Evidence-Based Tuning of Threads and Timeouts

### 25.1. Baseline Design

Run in staging with a representative workload:

```text
Request mix: 60% GET, 30% POST form, 10% upload
Steady rate: 100 RPS
Burst rate: 200 RPS for 30 s
Concurrent users: fixed test cohort
External dependencies: staging DB, no real payments
Metrics: edge RPS/5xx/p95/p99; Tomcat threads/conn;
         JDBC pool acquire latency; CPU/GC/RSS
```

Numbers are **illustrative test fixtures**. Never load-test shared production systems or third-party endpoints without approval.

### 25.2. Test One Change at a Time

| Round | Change | Question |
|---|---|---|
| Baseline | Current config | What are RPS/p95/5xx/headroom? |
| 1 | `threads.max` 80 → 160 | Does throughput improve, or does DB wait rise? |
| 2 | `keep-alive-timeout` 15s → 30s | How much does connection churn drop vs. idle FDs rise? |
| 3 | `max-connections` 2048 → 4096 | Were connection slots truly saturated? |
| 4 | `max-parameter-count` 1000 → 2000 | How many parameters do valid forms actually need? |
| 5 | `server.compression.enabled` false → true | Does bandwidth drop while CPU/p99 stays safe? |

Repeat each round under comparable traffic/data with cooldown and rollback. If `spring.threads.virtual.enabled=true` is set, `threads.max` no longer has the same semantics and requires a separate test suite.

### 25.3. Do Not Tune Based on a Single Request

One `curl` call cannot measure p99. Use an approved load tool and measure histograms per route/status. Combine JFR/GC/DB pool metrics whenever latency climbs despite low CPU.

### 25.4. Change Acceptance Criteria

PASS when:

- Target RPS is met without rising 5xx.
- p95/p99 remain stable or improve.
- Busy threads/DB pool/FD/heap headroom remain adequate.
- No new risks of timeouts, partial uploads, or parser abuse are introduced.
- New config explicitly records version and owner.
- Rollback is straightforward and results are reproducible.

## 26. Common Troubleshooting Scenarios

### 26.1. Port Remains 8080 Even Though YAML Says 9090

Hypotheses:

1. App is an **external Tomcat WAR**, where `server.xml` decides the port.
2. `SERVER_PORT` or `--server.port` is overriding it.
3. `application.yaml` was not loaded due to profile/location.
4. Multiple processes/services exist and requests hit an older instance.
5. Main and management ports are confused.
6. App runs WebFlux/Reactor Netty rather than Tomcat.

Resolution path: confirm deployment mode → check runtime startup args/profiles → check secured actuator env origin → inspect actual listening sockets/Connectors.

### 26.2. `server.tomcat.threads.max=500` Yet Requests Stay Slow

Check:

- Are virtual threads enabled (making the property ineffective as a pool max)?
- Is a shared Executor/customizer overriding it?
- Is there a bottleneck in the JDBC pool, outbound HTTP client, or broker?
- Are threads busy, or is there only idle connection pressure?
- CPU, GC pauses, per-route request latency histograms.
- Does the app execute synchronous blocking code inside request workers?

Do not raise `maxThreads`/DB pool in bulk before measuring, as the system can worsen.

### 26.3. Properties from a Boot 3.5 Blog Are Ignored in Boot 4.2

Check the exact key in the Boot 4.2 appendix, deprecated list, and `configprops`. For instance, `server.forward-headers-strategy` was replaced by `server.request.header.forwarded.strategy`; `server.tomcat.redirect-context-root` moved under `server.tomcat.servlet.*`.

Fix the names, run proxy redirect integration tests, and remove the migrator once done. Do not trust IDE autocomplete blindly if the resolved build version differs.

### 26.4. HTTP 400 After Upgrade

Categorize:

- Oversized headers: `server.max-http-request-header-size`.
- Form/query with too many parameters: `server.tomcat.max-parameter-count` (Boot 4.2 default differs from 3.5).
- Too many multipart parts: `server.tomcat.max-part-count`.
- Invalid path/query characters: client sent unencoded URIs.
- Proxy body/header limit differs from backend.

Read Tomcat access logs and Spring controller logs to see whether the request was rejected **before or after MVC**. Do not relax all parser limits just to hide a client bug.

### 26.5. Boot Actuator Is Unreachable

Possible causes: missing Actuator dependency, endpoint not exposed, blocked by security rules, different management port/address, wrong context path, or probes hitting a public proxy that does not route management endpoints.

Never open `management.endpoints.web.exposure.include=*` publicly for "quick debugging." Use least privilege, firewalls, TLS, and expose only required endpoints.

### 26.6. Access Logs Do Not Appear

- Is `server.tomcat.accesslog.enabled` enabled?
- Is the app embedded or an external WAR?
- Which `server.tomcat.basedir` is the directory relative to, and is the filesystem writable?
- Does the log writer have permissions/disk space?
- Do pattern and collector path match?
- Does the external Host already define another `AccessLogValve`?
- Are logs sitting inside an ephemeral temp path?

Do not delete or pull sensitive logs outside approved environments.

### 26.7. Session Cookies Fail Through an HTTPS Proxy

- Are `Secure`/`SameSite`/`Path`/`Domain` appropriate?
- Is forwarded proto handled correctly?
- Is the embedded or external WAR context path right?
- Is LB stickiness/session replication/external store configured?
- Do key/cookie names collide with another app on the same domain?
- Are browsers blocking third-party cookies or enforcing stricter SameSite rules?

HTTP 200 does not prove session continuity; test with a shared cookie jar and marker.

### 26.8. Graceful Shutdown Still Causes 502/504

- Did the LB stop sending **new requests** to the instance before SIGTERM?
- Are Kubernetes endpoint removal and termination grace sufficient?
- Is `spring.lifecycle.timeout-per-shutdown-phase` enough for in-flight tasks?
- Are there open WebSockets/SSE/live uploads?
- Does SIGTERM reach Java PID 1 directly?
- Do DB/broker consumers stop/commit/rollback cleanly?
- Do replacement nodes have proper warm-up/readiness?

Use rolling drain/canary with error-budget metrics rather than watching only process exit codes.

## 27. Production Review: Boot 4.2 Config Sample After Verification

### 27.1. Example Deployment Behind an Internal Reverse Proxy

Assume:

```text
Internet clients -> HTTPS ingress -> HTTP/1.1 Tomcat embedded :8080
Spring Boot 4.2, Java 21+, Tomcat 11
Session via external store or stateless identity
Management port only on private admin network
```

Illustrative YAML (limits must be benchmarked):

```yaml
spring:
  application:
    name: orders-api
  threads:
    virtual:
      enabled: false
  servlet:
    encoding:
      charset: UTF-8

server:
  port: 8080
  servlet:
    context-path: /orders
    session:
      timeout: 30m
      cookie:
        http-only: true
        secure: true
        same-site: lax

  request:
    header:
      forwarded:
        strategy: native

  tomcat:
    threads:
      max: 200
      min-spare: 10
    max-connections: 8192
    accept-count: 100
    connection-timeout: 20s
    keep-alive-timeout: 15s
    max-keep-alive-requests: 100
    max-parameter-count: 1000
    servlet:
      redirect-context-root: false
    accesslog:
      enabled: true
      pattern: '%h %t "%r" %s %b %{ms}T'
      rotate: true
      max-days: 14

  compression:
    enabled: true
    min-response-size: 2KB

  shutdown: graceful

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
```

These lines are not a copy-ready production config. You must verify:

- Ingress CIDRs and header sanitization; `native` policy is only safe when proxy trust is locked down.
- Backend port is reachable only from ingress; if the backend hop is untrusted, use TLS/mTLS.
- Paths/redirects/cookies after HTTPS termination.
- Writable access log directory, collector, and data retention policy.
- JDBC thread/pool capacity and latency when one instance fails.
- External session store or token model.
- Readiness/probes and shutdown grace at the orchestration layer.
- Header/form limits supporting legitimate client contracts.
- Root/management endpoints are not public.

### 27.2. Do Not Copy One Block Verbatim Across Profiles

Staging may use a different port or logging level than production; local dev may bind `127.0.0.1`, whereas production Pods usually listen on the Pod interface. Use profile-specific config for controlled overrides, paired with policies preventing verbose logs or actuator `env` endpoints in production.

### 27.3. Version Snapshot for Every Release

So an on-call engineer can later check the exact docs, record metadata:

```text
Spring Boot version: 4.2.0
Spring Framework version: 7.1.x
Embedded Tomcat: 11.0.x (resolved exact patch)
JDK: 21.x or supported
Packaging: executable JAR
HTTP server: Tomcat NIO
Application profile: production
Config sources: mounted file + env + secret manager
Service/ingress routing: versioned manifest
Relevant docs: /spring-boot/4.2/, /tomcat-11.0-doc/
```

Do not write just "Spring Boot 4" or "Tomcat latest"; during incidents, minor/patch versions affect compatibility and CVE mitigation.

## 28. `server.*` Configuration and Upgrade Checklist

### Identifying Versions and Ownership

- [ ] Identified exact Boot version from build/runtime.
- [ ] Identified resolved Tomcat patch, JDK, and Servlet spec.
- [ ] Know whether the app runs as embedded JAR, executable WAR, or external WAR.
- [ ] Opened version-pinned docs, not just "latest."
- [ ] Classified common/Servlet/Tomcat/Actuator properties.
- [ ] Not using `server.port` to configure an external Tomcat Connector.
- [ ] Not relying on embedded customizers in an external WAR.
- [ ] Checked deprecated/renamed properties when upgrading.
- [ ] Inspected effective dependency tree and BOM/plugin compatibility.

### HTTP Connector, Networking, and Security

- [ ] Port and bind address align with ingress/container networking.
- [ ] Context path/`DispatcherServlet` path/Controller mappings do not collide.
- [ ] Thread/connection/backlog settings have benchmarks/headroom.
- [ ] Checked whether virtual threads are enabled and whether thread settings still apply.
- [ ] Distinguished connection timeout, keep-alive, and business timeouts.
- [ ] Header/form/multipart limits are not overly permissive.
- [ ] Verified HTTP/2 on the exact hop.
- [ ] TLS terminates at the proper layer with securely managed certs/keys.
- [ ] Forwarded headers are trusted only from trusted proxies.
- [ ] Management, JMX, and backend Tomcat ports are not publicly exposed.
- [ ] Session cookie `Secure`/`HttpOnly`/`SameSite`/`Path` are appropriate.
- [ ] Compression/encoding/caching do not break contracts or introduce side effects.

### Runtime Verification

- [ ] Know active profiles and actual config data sources.
- [ ] Cross-checked Env origin/Configprops against runtime settings.
- [ ] Verified actual listening socket/Connector port.
- [ ] Measured context path, scheme, redirects, and forwarded IPs in staging.
- [ ] Verified session timeout/cookies and failover state.
- [ ] Access logs record proper status/latency units without leaking secrets.
- [ ] Have public 5xx, p95/p99, RPS, and saturation dashboards.
- [ ] Confirmed default differences between Boot 3.5 and 4.2.
- [ ] Tested graceful shutdown with LB drain.
- [ ] Have rollback and recorded config diff after rollout.

### Migration 3.5 → 4.2

- [ ] Replaced `server.forward-headers-strategy` with `server.request.header.forwarded.strategy`.
- [ ] Replaced `server.tomcat.redirect-context-root` with `server.tomcat.servlet.redirect-context-root`.
- [ ] Replaced `server.tomcat.use-relative-redirects` with `server.tomcat.servlet.use-relative-redirects`.
- [ ] Replaced `server.tomcat.additional-tld-skip-patterns` with `server.tomcat.servlet.additional-tld-skip-patterns`.
- [ ] Reviewed `server.servlet.encoding.*` and `spring.servlet.encoding.*`.
- [ ] Verified `remoteip.internal-proxies` trust list/regex semantics.
- [ ] Checked `max-parameter-count` default change (10000 → 1000).
- [ ] Tested relative/absolute redirect changes and OAuth/cookie flows.
- [ ] Updated Tomcat customizer package imports for Boot 4.2.
- [ ] Tested request parsing, multipart, client uploads, and proxies.
- [ ] Removed the properties migrator once migration is complete.
- [ ] Evaluated startup, health, shutdown, capacity, and session continuity.

## 29. Key Takeaways

1. Spring Boot's `server.*` is a web server **configuration layer**; it does not replace Apache Tomcat or external container config files.
2. Embedded Boot and external WARs have **different Connector/Context/TLS ownership**; identify the deployment mode before editing a property.
3. Spring Boot 4.2.0 uses Tomcat 11/Servlet 6.1; Boot 3.5.16 uses Tomcat 10.1/Servlet 6.0 per official system requirements.
4. Always pin docs by version in the URL; property appendices, how-tos, APIs, migrations, and Tomcat docs answer different questions.
5. `server.port` does not control external Tomcat; `server.servlet.context-path` does not name the Context when a WAR is deployed by the container.
6. `server.tomcat.threads.max`, `max-connections`, and `accept-count` are three separate limits; 200 threads does not mean 200 sockets.
7. `connection-timeout` is not a business timeout; `keep-alive-timeout` waits for the next HTTP request.
8. `server.http2.enabled=true` takes effect only in a compatible environment/protocol and does not guarantee every hop uses HTTP/2.
9. HTTPS at the LB requires forwarded-proto/Host handling with a trust boundary; never accept spoofed `X-Forwarded` headers.
10. Spring Boot 4.2 uses `server.request.header.forwarded.strategy` instead of 3.5's `server.forward-headers-strategy`.
11. Several Tomcat properties moved into `server.tomcat.servlet.*`; defaults like `max-parameter-count` and redirect behavior can change.
12. In Boot 4.2, the Servlet encoding filter uses `spring.servlet.encoding.*`, unlike Boot 3.5's `server.servlet.encoding.*`.
13. Boot's `server.ssl.bundle` and `server.ssl.*` configure inbound TLS on the embedded server, not external Tomcat TLS.
14. `server.servlet.session.persistent=true` does not provide cluster HA; intentional state architecture is required.
15. `server.tomcat.accesslog.*` is embedded Tomcat's access log, distinct from `logging.level.*` and proxy logs.
16. `TomcatServletWebServerFactory` customizers apply to **embedded Tomcat**; use API/imports matching the Boot version.
17. `server.shutdown=graceful` still needs LB drain, deadlines, readiness, and app cleanup; hard crashes are a separate problem.
18. `/actuator/env` and `/actuator/configprops` help locate config sources, yet secrets must be protected and they do not replace runtime Connector inspection.
19. Invalid or legacy keys may be ignored or temporarily supported; startup success is **not** proof a config took effect.
20. Every change needs **evidence**: version, config source, units, runtime observation, tests, and rollback.

## Official References and Version Scope

Property names, defaults, and differences were verified against official documentation published as of **28/11/2026**. Branch-pinned URLs help avoid mixing docs when newer stable Spring Boot releases arrive. When using a different patch/feature release, recheck release notes, dependency versions, and deprecated property lists before applying.

### Spring Boot 4.2

- [Spring Boot 4.2 — System Requirements](https://docs.spring.io/spring-boot/4.2/system-requirements.html)
- [Spring Boot 4.2 — Common Application Properties](https://docs.spring.io/spring-boot/4.2/appendix/application-properties/)
- [Spring Boot 4.2 — Deprecated Application Properties](https://docs.spring.io/spring-boot/4.2/appendix/deprecated-application-properties/)
- [Spring Boot 4.2 — Embedded Web Servers How-To](https://docs.spring.io/spring-boot/4.2/how-to/webserver.html)
- [Spring Boot 4.2 — Servlet Web Applications](https://docs.spring.io/spring-boot/4.2/reference/web/servlet.html)
- [Spring Boot 4.2 — Traditional WAR Deployment](https://docs.spring.io/spring-boot/4.2/how-to/deployment/traditional-deployment.html)
- [Spring Boot 4.2 — Externalized Configuration](https://docs.spring.io/spring-boot/4.2/reference/features/external-config.html)
- [Spring Boot 4.2 — Actuator Endpoints](https://docs.spring.io/spring-boot/4.2/reference/actuator/endpoints.html)
- [Spring Boot 4.2 — Upgrading and Properties Migrator](https://docs.spring.io/spring-boot/4.2/upgrading.html)
- [Spring Boot 4.2 — SSL](https://docs.spring.io/spring-boot/4.2/reference/features/ssl.html)
- [Spring Boot 4.2 — Dependency Versions](https://docs.spring.io/spring-boot/4.2/appendix/dependency-versions/)

### Spring Boot 3.5 for Comparison

- [Spring Boot 3.5 — System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/)
- [Spring Boot 3.5 — Embedded Web Servers](https://docs.spring.io/spring-boot/3.5/how-to/webserver.html)
- [Spring Boot 3.5 — Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html)
- [Spring Boot 3.5 — Traditional Deployment](https://docs.spring.io/spring-boot/3.5/how-to/deployment/traditional-deployment.html)

### Apache Tomcat

- [Apache Tomcat 11 — HTTP Connector Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — HTTP/2 Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http2.html)
- [Apache Tomcat 11 — Context Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Valve Reference / AccessLogValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — SSL/TLS Configuration](https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html)
- [Apache Tomcat 11 — Monitoring and JMX](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 10.1 — HTTP Connector Reference](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html)
