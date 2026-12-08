# Context Path, Port, Bind Address, and Error Pages

When using **Spring Boot with Embedded Apache Tomcat**, an application can run via `java -jar` without manually deploying a WAR into `webapps`. This convenience does not eliminate Tomcat's concepts: the **Connector** still opens a socket to listen for HTTP, the **Context** still has a context path, Spring MVC's `DispatcherServlet` still maps requests to Controllers, and errors still pass through multiple handling layers across the servlet container, Spring MVC, or reverse proxies.

Four of the most easily confused operational settings are:

- **`server.port`:** which TCP port does Tomcat listen on?
- **`server.address`:** which address/interface does Tomcat bind to?
- **`server.servlet.context-path`:** which URL prefix does the app occupy inside the servlet container?
- **Error pages/`/error`:** when a URL is not found, code throws an exception, or the Connector rejects a request, which component produces the HTTP status and response body?

These are not merely URL cosmetics. Misconfiguration can cause `Connection refused`, widespread 404s behind a reverse proxy, unintended Internet exposure of application ports, HTTP redirects instead of HTTPS, leaked stack traces in error responses, or health endpoints unreachable by orchestrators.

**Version scope:** the main hands-on section uses **Spring Boot 4.2.x**, Spring MVC, **Embedded Tomcat 11.x / Servlet 6.1**, and Java 17+. The comparison section covers Spring Boot **3.5.x** with Tomcat 10.1/Servlet 6.0. Specifically, Boot 4 uses **`spring.web.error.*`** properties whereas Boot 3 uses **`server.error.*`**; never copy error configuration between the two branches without verifying metadata/properties for the running version.

## Learning Objectives

After this lesson, you can:

- Describe the path **client → proxy → Tomcat Connector → Servlet Context → Spring MVC Controller**.
- Distinguish port, bind address, context path, `DispatcherServlet` path, and public URL behind a reverse proxy.
- Configure `server.port`, `server.address`, and `server.servlet.context-path` via YAML, properties, command line, and environment variables.
- Interpret `server.port=0`, `server.port=-1`, and omitted port configurations accurately.
- Explain the differences among binding `127.0.0.1`, `0.0.0.0`, a specific IP, and Docker/Kubernetes network namespaces.
- Calculate exact Actuator URLs on the shared main port vs. a separate management port.
- Distinguish **404 from MVC**, **400 from Tomcat parser**, **502/504 from proxy**, **401/403 from security**, and **500 from exceptions**.
- Customize status-specific HTML error pages and JSON error responses using `@RestControllerAdvice`/`ProblemDetail`.
- Use `spring.web.error.*` properly on Boot 4 and `server.error.*` on Boot 3.
- Understand `ErrorPageRegistrar` and the limitations of error dispatch once a response is committed.
- Configure the `X-Forwarded-*` trust chain when TLS terminates at a proxy.
- Diagnose bind failures, wrong URL prefixes, wrong HTTP schemes, exposed admin endpoints, and error page bugs.
- Execute smoke tests, negative test cases, and create a safe deployment checklist.

## 1. Four Layers Determining Whether a URL Works

Suppose a user accesses:

~~~text
https://shop.example.test/catalog/items/42
   |        |             |       |
   |        |             |       +-- @GetMapping("/items/{id}")
   |        |             +---------- Context path /catalog
   |        +------------------------ Public hostname (DNS/proxy)
   +-------------------------------- HTTPS served by reverse proxy or Tomcat
~~~

A production topology might look like:

~~~text
Browser
  |
  | HTTPS :443, Host: shop.example.test
  v
Reverse proxy / Load balancer
  |
  | HTTP :8080 over private network
  | Forwarded / X-Forwarded-* normalized by proxy
  v
Embedded Tomcat Connector 10.20.0.11:8080
  |
  +-- Catalina Context path "/catalog"
        |
        +-- Spring MVC DispatcherServlet
              |
              +-- @GetMapping("/items/{id}")
                    |
                    +-- JSON response or exception/error handling
~~~

For a request to succeed, **every** layer must agree: actual target IP and port, proxy routing/rewrites, context path, servlet mapping, and Spring MVC route. Changing `server.port` does not change the context path; changing `context-path` does not automatically change the public port or Nginx config; editing `@GetMapping` does not open another Connector.

### 1.1. Table of Easily Confused Concepts

| Concept | Example | Who Configures It? |
|---|---|---|
| Public scheme/host/port | `https://shop.example.test:443` | DNS, reverse proxy/LB, and TLS policy |
| Backend bind address | `127.0.0.1` or `0.0.0.0` | `server.address`/Tomcat Connector |
| Backend listening port | `8080` | `server.port`/Connector |
| Servlet context path | `/catalog` | `server.servlet.context-path` or external container |
| `DispatcherServlet` mapping | `/` or `/api` | Spring MVC/`spring.mvc.servlet.path` |
| Controller mapping | `/items/{id}` | `@GetMapping`/`@RequestMapping` |
| Default error handler path | `/error` | Boot error handling; property varies by version |
| Actuator base path | `/actuator` | `management.endpoints.web.base-path` |

## 2. Version Matrix: Boot 4 and Boot 3 Do Not Share One Error Property Table

| Aspect | Spring Boot 3.5.x | Spring Boot 4.x |
|---|---|---|
| Typical servlet runtime | Tomcat 10.1, Servlet 6.0 | Tomcat 11.0, Servlet 6.1 |
| Minimum Java | Java 17 | Java 17 |
| Common Web MVC starter | `spring-boot-starter-web` | `spring-boot-starter-webmvc` (old **web** deprecated) |
| Context path | `server.servlet.context-path` | Unchanged |
| Port/bind | `server.port`, `server.address` | Unchanged |
| Default error path | `server.error.path` | `spring.web.error.path` |
| Include error message | `server.error.include-message` | `spring.web.error.include-message` |
| Include stack trace | `server.error.include-stacktrace` | `spring.web.error.include-stacktrace` |
| Whitelabel page | `server.error.whitelabel.enabled` | `spring.web.error.whitelabel.enabled` |
| `ErrorPageRegistrar` Java package | `org.springframework.boot.web.server` | `org.springframework.boot.web.error` |

The difference **is not just `javax.servlet` changing to `jakarta.servlet`** (that migration happened earlier in Boot 3). Spring Boot 4 modularized several modules, renamed starters, and relocated certain packages and properties. Whenever a guide or blog uses `server.error.*`, check whether it was written for Boot 3 or 4 before applying it; an unbound property can leave you thinking stack traces are disabled while defaults remain active.

In the following examples, **do not mix Boot 3.5 and Boot 4 in the same project**. If your system runs Boot 3.5, keep dependencies and properties on that branch and use this conversion table as a migration guide rather than independently bumping Tomcat to 11 before the framework supports it.

## 3. Sample Maven Project: Spring Boot + Embedded Tomcat

In a **separate practice project**, create the layout:

~~~text
spring-boot-url-lab/
  pom.xml
  src/main/java/com/example/catalog/CatalogApplication.java
  src/main/resources/application.yml
  src/main/resources/public/error/404.html
~~~

`pom.xml` for Spring Boot 4.2.0 (a specific learning release, not a substitute for patch policy):

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>spring-boot-url-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`spring-boot-starter-webmvc` pulls in Spring MVC and Embedded Tomcat via Boot dependency management. **Do not** simultaneously force a custom `tomcat-embed-core` version without justification and compatibility tests; doing so can create Servlet API/Catalina internals mismatches. When a project uses the Spring Boot BOM, let the BOM govern versions and apply patches per your organization's support matrix.

### 3.1. A Controller to Verify URLs and Errors

`CatalogApplication.java`:

~~~java
package com.example.catalog;

import java.util.Map;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@SpringBootApplication
public class CatalogApplication {

    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }

    @RestController
    static class CatalogController {
        // Mapping does NOT include /catalog itself: Context already handles that prefix.
        @GetMapping("/hello")
        public Map<String, String> hello() {
            return Map.of("message", "Hello from Spring Boot Tomcat");
        }

        @GetMapping("/items/{id}")
        public Map<String, Object> item(@PathVariable long id) {
            if (id != 42L) {
                throw new ItemNotFoundException();
            }
            return Map.of("id", id, "name", "Demo item");
        }
    }

    static final class ItemNotFoundException extends RuntimeException {
        private static final long serialVersionUID = 1L;
    }

    @RestControllerAdvice
    static class ApiErrorAdvice {
        @ExceptionHandler(ItemNotFoundException.class)
        public ResponseEntity<ProblemDetail> notFound(
                ItemNotFoundException ignored) {
            ProblemDetail body = ProblemDetail.forStatusAndDetail(
                    HttpStatus.NOT_FOUND, "Item does not exist");
            body.setTitle("Item not found");
            return ResponseEntity.status(HttpStatus.NOT_FOUND).body(body);
        }
    }
}
~~~

Key point: `@GetMapping("/hello")` is an **in-application mapping**, whereas `/catalog` comes from the container context path; writing `@GetMapping("/catalog/hello")` as well would produce `/catalog/catalog/hello`. `@RestControllerAdvice` handles **exceptions from targeted controllers**, not every HTTP 400/404 coming from the Connector or proxy.

### 3.2. `application.yml` Configuration for Boot 4

~~~yaml
# application.yml - Spring Boot 4.x
server:
  port: ${HTTP_PORT:8080}
  address: ${HTTP_BIND_ADDRESS:127.0.0.1}
  servlet:
    context-path: /catalog

spring:
  web:
    error:
      include-message: never
      include-stacktrace: never
      include-exception: false
      whitelabel:
        enabled: true
~~~

The two placeholders `${HTTP_PORT:8080}` and `${HTTP_BIND_ADDRESS:127.0.0.1}` read from the environment if defined, falling back to the value after `:` otherwise. In a **local lab**, `127.0.0.1` restricts access. In containers or when an LB connects from another host, pick the bind address per topology (sections 7 and 20); do not copy `127.0.0.1` blindly into production containers and wonder why the Pod Service fails to connect.

Try running:

~~~bash
# Only inside the lab project containing pom.xml and the two source files above.
mvn spring-boot:run

# Or package and run via JVM without needing standalone Tomcat.
mvn package
java -jar target/spring-boot-url-lab-1.0.0-SNAPSHOT.jar
~~~

In another terminal:

~~~bash
curl -i http://127.0.0.1:8080/catalog/hello
curl -i http://127.0.0.1:8080/catalog/items/42
curl -i http://127.0.0.1:8080/catalog/items/99
curl -i http://127.0.0.1:8080/hello
~~~

Expected: the first two return 200 and JSON; item 99 returns 404 with `ProblemDetail` produced by `ApiErrorAdvice`; `/hello` lacks the context path and usually returns 404 from the container side. Exact headers, body, and media type also depend on Content Negotiation and auto-configuration.

**Do not claim these sample snippets were compiled/executed inside this document**: commands are instructions for a separate lab project; run and test on the exact Spring Boot/JDK version your environment uses.

## 4. `server.port`: TCP Listener, Not a URL Prefix

A Spring Boot servlet web application defaults to HTTP port **8080** unless overridden. When Tomcat initializes its Connector, `server.port` defines the port for the application's primary traffic.

~~~properties
server.port=8080
~~~

or:

~~~yaml
server:
  port: 9090
~~~

| Configuration | Effect | Verification Example |
|---|---|---|
| Omitted | Typically HTTP `8080` | `http://localhost:8080/...` |
| `server.port=9090` | Listens on `9090` | `http://localhost:9090/...` |
| `server.port=0` | OS allocates a free port at bind time | Retrieve actual port after server start |
| `server.port=-1` | Disables HTTP endpoints while keeping `WebApplicationContext` | No primary HTTP listening port |
| `spring.main.web-application-type=none` | Does not start a web server | Used for CLI/workers; differs from `server.port=-1` |

### 4.1. Random Port for Running Integration Tests

`server.port=0` asks the operating system to pick a port at bind time, avoiding conflicts when tests run in parallel. **Do not** assume the port will stay 8080 or 0 after startup; retrieve it from `WebServerInitializedEvent`, `WebServerApplicationContext.getWebServer().getPort()`, or via Spring Boot's random port test annotation.

~~~properties
# Test-only; actual port is allocated at startup.
server.port=0
~~~

Using port 0 in production is inconvenient if the LB/service discovery does not learn the actual port dynamically. In Kubernetes, keep a stable backend port and align Service/`containerPort`/probes consistently.

### 4.2. Disabling HTTP While Keeping Application Context?

With `server.port=-1`, Spring Boot can still create a **web-aware application context**, yet opens no primary HTTP Connector. This fits certain integration tests yet differs from `spring.main.web-application-type=none`: the latter creates no web server at all. If you need a background worker serving no HTTP, choose the right mode rather than using `-1` as a way to "hide an admin API."

### 4.3. Changing Port at Runtime?

Editing `application.yml` while a process is running **does not** make Tomcat automatically rebind its Connector. In standard Boot configs, the value is bound when the application starts. Changing ports requires a planned restart/rolling deployment synchronized with Service/LB/probes, avoiding turning readiness green before traffic routes to the new port.

## 5. `server.address`: Which Network Interface to Bind?

`server.address` specifies **the local address the Connector binds to** when listening. It is not the public hostname in URLs, does not manage DNS, and does not create a reverse proxy.

| Value | Typical Meaning | Notes |
|---|---|---|
| `127.0.0.1` | IPv4 loopback only inside the **process's network namespace** | Other hosts/containers normally cannot connect directly |
| `0.0.0.0` | All available IPv4 interfaces per OS | May widen exposure unless protected by firewalls/port publishing |
| Specific private IP | Binds a single interface/private address | IP must exist inside the namespace; pod IPs can change |
| `::1` | IPv6 loopback | Requires IPv6 stack and matching clients |
| Omitted | Lets server/OS pick default listen address | Do not assume this guarantees "local only" |

### 5.1. Do Not Confuse Bind Address with the `Host` Header

~~~text
Connector bind 127.0.0.1:8080
    Request Host: shop.example.test
~~~

Tomcat can still receive `Host: shop.example.test` from a client connecting **via 127.0.0.1**, because bind address belongs to the **socket**, whereas the HTTP `Host` header belongs to the **protocol request**. Client-supplied header values are not inherently trustworthy. Never set `server.address=shop.example.test` to "validate public host": if that name resolves to an IP not owned by the machine, startup fails; if it does resolve, it still provides zero defense against header spoofing.

### 5.2. Port Differs from Bind Address Differs from Network Policy

`server.port=8080` says nothing about whether the app is public. `server.address=0.0.0.0` may be necessary for a container to accept traffic from Docker/Kubernetes Services, yet **must** be paired with proper firewalls/ingress network policies/TLS/auth. `server.address=127.0.0.1` restricts reachability within one namespace; if a sidecar shares that namespace, the sidecar can still call loopback. Never treat bind IP as an authorization substitute.

### 5.3. Verifying the Actual Socket

On Linux where diagnostics are authorized:

~~~bash
# Example only; use ss or equivalent tool on the target OS.
ss -ltnp | grep ':8080'
~~~

Seeing `127.0.0.1:8080` means IPv4 loopback only; seeing `0.0.0.0:8080` means listening on all IPv4 interfaces. Command output reflects the **namespace where the command runs**. With containers, running `ss` on the host does not always show container sockets; inspect the container namespace/runtime when needed.

## 6. Context Path: Application Prefix Managed by the Servlet Container

`server.servlet.context-path=/catalog` mounts the application's Context under `/catalog`:

~~~yaml
server:
  servlet:
    context-path: /catalog
~~~

| Controller Mapping | Context Path | Full Backend URL |
|---|---|---|
| `@GetMapping("/hello")` | None/`""` | `/hello` |
| `@GetMapping("/hello")` | `/catalog` | `/catalog/hello` |
| `@GetMapping("/items/{id}")` | `/catalog` | `/catalog/items/42` |
| `@GetMapping("/")` | `/catalog` | `/catalog/` |

**Context path is neither a port nor a physical directory path.** It is the URL prefix of the web application inside Tomcat; when a Servlet runs, `request.getContextPath()` reflects the active Context. The root context value is normally an empty string—do **not** habitually put `/` when configuring properties in all scenarios.

### 6.1. Why Adding the Prefix Twice Causes 404

~~~java
// Wrong if context-path is already /catalog and the desired public URL is /catalog/hello:
@GetMapping("/catalog/hello")
// Result can become /catalog/catalog/hello.
~~~

If you change `server.servlet.context-path` to `/v2`, application routes remain `/hello`, while external URLs become `/v2/hello`. You must update reverse proxies, OAuth redirect URIs, callbacks/webhooks, client SDKs, SPA assets, cookie paths, CORS, and health probes. Never treat context path as an "internal change invisible to clients."

### 6.2. Context Path Is Not Spring MVC `DispatcherServlet` Path

These two properties serve different roles:

~~~properties
server.servlet.context-path=/catalog
spring.mvc.servlet.path=/api
~~~

In a compatible configuration, controller mapping `/items/42` may be served at `/catalog/api/items/42`. `/catalog` is container-managed, while `/api` is the `DispatcherServlet` mapping prefix. However, Spring Boot/Spring MVC defaults to `PathPatternParser`, which has constraints when combined with non-root servlet paths; documentation recommends verifying `spring.mvc.pathmatch.matching-strategy` or avoiding unnecessary combinations.

If you only need a public URL prefix, usually pick **either** a context path or an MVC prefix rather than configuring both and hoping endpoints resolve properly. `spring.webflux.base-path` belongs to **WebFlux**, not a direct substitute for `server.servlet.context-path` in Spring MVC/Tomcat.

## 7. Externalized Config, Environment Variables, and Precedence

Boot supports externalized configuration from `application.properties`, `application.yml`, profile-specific files, environment, Java system properties, and command-line args. Examples:

~~~bash
# Inherits application.yml; command-line options take precedence per Boot rules.
java -jar target/spring-boot-url-lab-1.0.0-SNAPSHOT.jar \
  --server.port=9090 \
  --server.servlet.context-path=/inventory
~~~

~~~bash
# Linux shell; environment variables use relaxed binding.
export SERVER_PORT=9090
export SERVER_ADDRESS=127.0.0.1
export SERVER_SERVLET_CONTEXT_PATH=/inventory
java -jar target/spring-boot-url-lab-1.0.0-SNAPSHOT.jar
~~~

On Windows PowerShell, variable syntax differs:

~~~powershell
$env:SERVER_PORT = "9090"
$env:SERVER_SERVLET_CONTEXT_PATH = "/inventory"
java -jar target/spring-boot-url-lab-1.0.0-SNAPSHOT.jar
~~~

**Watch precedence:** if `application.yml` uses placeholder `${HTTP_PORT:8080}`, then `HTTP_PORT` supplies that inline value; if `SERVER_PORT` or `--server.port=...` also exists, the outcome follows Spring `Environment` **precedence**. Do not assert final values from a single file when deployments involve Helm/ConfigMaps/secrets/CLI/profiles; verify startup config on the live instance through a **safe channel**, avoiding public `/actuator/env` since it can contain sensitive settings.

### 7.1. Dev/Prod Profiles

~~~yaml
# application-dev.yml - DEV ONLY
server:
  port: 8080
  address: 127.0.0.1
  servlet:
    context-path: /catalog
~~~

~~~yaml
# application-prod.yml - deployed via private network/container
server:
  port: 8080
  address: 0.0.0.0
  servlet:
    context-path: /catalog
~~~

These two files are **examples for a lab project**, not files to write into the lesson repository. Activate the intended profile through the pipeline, e.g., `SPRING_PROFILES_ACTIVE=prod`. Binding all IPv4 interfaces in a container **must** be accompanied by network policies, TLS/proxies, and no direct public exposure.

## 8. URL Matrix: Changing One Layer Does Not Automatically Change the Other Three

Suppose the Controller always has:

~~~java
@GetMapping("/hello")
public String hello() { return "hello"; }
~~~

Valid backend URLs depend simultaneously on configuration:

| `server.address` | `server.port` | `context-path` | URL Called from **Same Namespace/Host** |
|---|---:|---|---|
| `127.0.0.1` | 8080 | `""` | `http://127.0.0.1:8080/hello` |
| `127.0.0.1` | 8080 | `/catalog` | `http://127.0.0.1:8080/catalog/hello` |
| `127.0.0.1` | 9090 | `/catalog` | `http://127.0.0.1:9090/catalog/hello` |
| `0.0.0.0` | 8080 | `/catalog` | Client calls **actual IP/hostname**, not `0.0.0.0` as target address |
| Specific bound private IP | 8080 | `/catalog` | `http://<private-IP>:8080/catalog/hello` from permitted networks |

`0.0.0.0` is a **wildcard bind address**, not a DNS host for clients. When a test works from localhost yet fails from another pod, inspect **interfaces, network namespaces, firewalls, Service `targetPort`, and ingress**, not just the Spring Controller.

## 9. Actuator: Admin Endpoints Can Have Different Paths from the App

When adding the Spring Boot Actuator dependency and enabling endpoints, the default URL is `/actuator/{id}`, such as `/actuator/health`. Yet the complete URL depends on whether a separate management port or shared app port is used.

### 9.1. Management Sharing the Application Port

~~~yaml
server:
  port: 8080
  servlet:
    context-path: /catalog

management:
  endpoints:
    web:
      base-path: /actuator
~~~

When management shares the **same port**, URLs normally look like:

~~~text
Application: http://127.0.0.1:8080/catalog/hello
Actuator:    http://127.0.0.1:8080/catalog/actuator/health
~~~

Here `management.endpoints.web.base-path` is relative to `server.servlet.context-path` on the servlet stack. Do not point a health probe to `/actuator/health` forgetting the `/catalog` prefix when probing the shared port.

### 9.2. Management Using a Separate Port

~~~yaml
server:
  port: 8080
  address: 0.0.0.0
  servlet:
    context-path: /catalog

management:
  server:
    port: 9001
    address: 127.0.0.1
  endpoints:
    web:
      base-path: /actuator
~~~

In this model:

~~~text
Application: http://<backend-ip>:8080/catalog/hello
Management:  http://127.0.0.1:9001/actuator/health
~~~

With a separate `management.server.port`, the management base path is relative to `management.server.base-path`, **not** the main server's `server.servlet.context-path`. Property `management.server.address` can bind a different address only when the **management port also differs** from the main port, per Actuator docs.

**Security:** `management.server.address=127.0.0.1` suits a sidecar or local scrape, yet if a Kubernetes readiness probe hits **Pod IP** from the node, the probe may fail to reach a loopback-only port. Never expose management endpoints publicly just to make health checks easier; design networking and endpoint exposure/authorization to match actual topology.

### 9.3. Do Not Confuse `server.port=-1` with `management.server.port=-1`

- `server.port=-1`: does not open the primary HTTP Connector; does not guarantee no separate management connector exists.
- `management.server.port=-1`: disables HTTP management endpoints per Actuator docs; does not disable the main application port.
- `management.endpoints.web.exposure.*`: controls **which management endpoints are exposed**, not the `/catalog` application port.

Safe practice exposes only genuinely needed endpoints, favoring health/readiness and metrics on a secured management network; avoid exposing `env`, `configprops`, `heapdump`, `loggers`, or runtime-mutating operations publicly.

## 10. Reverse Proxy and Context Path: Preserve Prefix or Strip Prefix?

Suppose users request:

~~~text
Public URL:  https://shop.example.test/catalog/hello
Backend URL: http://127.0.0.1:8080/catalog/hello
~~~

If Backend Tomcat **already** sets `server.servlet.context-path=/catalog`, the reverse proxy must preserve `/catalog` when forwarding upstream. Illustrative Nginx snippet (omitting TLS, server block, and required security headers):

~~~nginx
location /catalog/ {
    proxy_pass http://127.0.0.1:8080;
    proxy_set_header Host $host;
}
~~~

With `proxy_pass` having **no URI suffix** as shown, Nginx passes the original URI intact to upstream per its rewrite rules; `/catalog/hello` is normally preserved. Check full Nginx config including `location /catalog` (without trailing slash) when designing canonical path redirects.

Second model:

~~~text
Public URL:  /catalog/hello
Proxy strips /catalog before sending to backend
Backend URL: /hello
Backend context path: "" (root)
~~~

Here, if Boot still sets `server.servlet.context-path=/catalog`, the backend sees `/hello`, **fails to match Context**, and returns 404. Both models are valid, yet you must never **both strip the prefix at the proxy and expect Tomcat to require that prefix**.

### 10.1. Public URL Is Not Necessarily the Backend URL

Example with SSL termination:

~~~text
Browser --> HTTPS shop.example.test:443 /catalog/hello
Proxy   --> HTTP 10.20.0.11:8080 /catalog/hello
~~~

`server.port=8080` is the **backend port**, not public port 443. `server.servlet.context-path=/catalog` is the **backend Context**, not a rule Nginx auto-discovers. If the app emits absolute redirects to `http://10.20.0.11:8080` or drops `/catalog`, inspect **forwarded headers/trust**, host/scheme/port reconstruction, and URL generation code—do not arbitrarily change `server.port` to 443.

### 10.2. `X-Forwarded-Prefix` Is Metadata, Not an Automatic Rewrite

`X-Forwarded-Prefix` can inform the application of a public prefix under certain forwarded-header handlers, yet it **does not force the proxy to strip URIs** nor magically alter the Catalina Context path. If both proxy and app prepend prefixes, redirects can become `/catalog/catalog/login`. Accept the header only from verified proxies, test with clients attempting forged headers, and verify actual redirects.

## 11. Error Pages: Errors Can Originate at Many Layers

| Error Source | Example | Typical Responder | Runs Spring `/error`? |
|---|---|---|---|
| Proxy/LB | Upstream unreachable, connect/read timeout, TLS handshake failure | Nginx/LB, usually 502/503/504 | **No**, request never reached Spring Boot |
| Tomcat Connector/parser | Malformed HTTP request line, oversized header, invalid protocol | Tomcat HTTP parser/Connector | Not guaranteed to pass `DispatcherServlet`/Boot error handling |
| Spring Security | Unauthenticated or insufficient permissions | Security filters/entry point/access denied | Depends on Security setup; not always via Boot `/error` |
| MVC routing | No matching Controller or static resource | Spring MVC/Servlet error dispatch | Typically enters Boot error machinery |
| MVC validation/conversion | Invalid request data, type mismatch | MVC exception resolvers or app advice | May be handled before `/error` |
| Business exception | `ItemNotFoundException` | `@ExceptionHandler` or `@ControllerAdvice` | If handler returns response, `/error` is skipped |
| Unhandled exception | `NullPointerException`/DB failure | Error dispatch/Boot default handler if uncommitted | May route to `/error` |
| Committed response | Streaming sent partial body then failed | Cannot change already-sent HTTP status/headers | Error page may fail to render |

**Never rely on one mechanism to handle all error layers.** Adding `error/404.html` will not change a reverse proxy's 502 page, and `@RestControllerAdvice` cannot "catch" malformed HTTP requests rejected by Tomcat before building a valid servlet request.

### 11.1. Status Codes Carry Distinct Meanings

- **400**: invalid request at parser/validation/client contract.
- **401**: client unauthenticated per required scheme.
- **403**: authenticated identity lacks permission or rejected by policy.
- **404**: resource or route does not exist / intentionally hidden.
- **405**: path may exist, yet HTTP method is unsupported.
- **500**: unhandled internal server error.
- **503**: service temporarily unavailable, e.g., overload/draining.
- **502/504**: typically generated by reverse proxy when backend returns invalid response or exceeds deadline.

Do not turn exceptions into `200 OK` with an `"error"` string to look "friendly": clients, retries, and metrics will misread it as success. Do not map **every exception** to 400: coding/DB failures are server errors and must preserve 5xx semantics with internal traces logged safely.

## 12. Spring Boot Default Error Handling

In a servlet app with Spring MVC and error auto-configuration, Boot registers a default error handler at **`/error`** (inside the Context) and can route Servlet error dispatches to `BasicErrorController`. Typically:

- Clients wanting **HTML** (`Accept: text/html`) may receive the whitelabel error page if no custom page is configured.
- Clients wanting **JSON** (`Accept: application/json`) receive a machine-readable response with appropriate status/details.
- `@ExceptionHandler`/`@ControllerAdvice` can handle exceptions **before** a global error page is needed.
- Exact page/JSON shape depends on Boot version, content negotiation, and Spring MVC/Security configuration.

~~~bash
# Boot lab server with context path /catalog.
curl -i -H 'Accept: application/json' \
  http://127.0.0.1:8080/catalog/unknown

curl -i -H 'Accept: text/html' \
  http://127.0.0.1:8080/catalog/unknown
~~~

The default error handler's **public path** is usually `/catalog/error` under Context path `/catalog`. However, **users should not invoke `/error` directly as a business endpoint**; it exists for container error dispatches and request error attributes. A direct `GET /catalog/error` does not accurately simulate 404/500 error paths.

### 12.1. Content Negotiation and Exception Resolution

With `@RestControllerAdvice`, a domain error can return `ProblemDetail` without hitting `BasicErrorController`. Certain validation/missing-resource errors are handled by Spring MVC resolvers, while 400 parser errors never enter MVC. Therefore **never** assume two 404 requests always share identical body, headers, or content type.

## 13. Custom HTML Error Page by Status: `/error/404.html`

To present friendly HTML pages to browser users, Spring Boot supports placing static HTML under an `error` directory inside static resource locations:

~~~text
src/main/resources/public/error/404.html
src/main/resources/public/error/5xx.html
~~~

Or template views under `src/main/resources/templates/error/404.html`/`5xx.html` when a template engine is present. Specific statuses use names like `404.html`; status groups can use `4xx.html`/`5xx.html`.

Example **lab file** `public/error/404.html`:

~~~html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Page Not Found</title>
</head>
<body>
    <h1>Page Not Found</h1>
    <p>This path does not exist or has changed.</p>
    <a href="/catalog/">Back to application</a>
</body>
</html>
~~~

In a lab with fixed context path `/catalog`, that link works; in production apps deployed under varying base paths, **do not hardcode `/catalog/`** if the path changes via environment/proxy. Use a template engine, context-relative link helper, or app-configured public URL.

### 13.1. Conditions for Custom HTML to Work

1. Corresponding MVC/error auto-configuration exists on the classpath.
2. File resides in properly packaged static resources, e.g., `public/error/404.html`.
3. HTTP request actually enters Boot's error handling path.
4. Client accepts HTML per Content Negotiation.
5. Security does not inadvertently block error dispatches or static resources.
6. No custom `ErrorController` overrides all behavior.

A `404.html` page does not make 404 endpoints return clean JSON for API clients; APIs need their own error contract. When styling error pages with CSS/JS, remember asset paths include context path and may fail if the asset service itself is down.

## 14. JSON Error Contract with `@RestControllerAdvice` and `ProblemDetail`

For REST APIs, returning a consistent response usually matters more than HTML. Example from section 3:

~~~java
@RestControllerAdvice
static class ApiErrorAdvice {
    @ExceptionHandler(ItemNotFoundException.class)
    ResponseEntity<ProblemDetail> notFound(ItemNotFoundException ex) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND, "Item does not exist");
        body.setTitle("Item not found");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(body);
    }
}
~~~

This is a **fragment repeating the logic from the full class**, not a standalone compilable file. `ProblemDetail` per RFC 9457 typically includes `type`, `title`, `status`, `detail`, and optionally `instance`.

Illustrative response:

~~~json
{
  "type": "about:blank",
  "title": "Item not found",
  "status": 404,
  "detail": "Item does not exist"
}
~~~

**Never return raw SQL/JDBC messages or stack traces to clients.** Error responses can include a safe `requestId` for customer support, yet never expose JWTs, session IDs, SQL queries, passwords, internal file paths, or privileged correlation tokens in the body. Keep root causes inside access-restricted application logs/traces.

### 14.1. Not Every 404 Triggers Domain Advice

- `/catalog/items/99` throws `ItemNotFoundException` → advice can generate `ProblemDetail`.
- `/catalog/typo` has no handler → Boot/Spring resource routing, likely entering global error route.
- `/typo` omits `/catalog` → request may never enter the Context.
- `/catalog/items/42` with an unsupported HTTP method → 405 from Spring MVC.

To enforce one consistent JSON error schema across **all 404 sources**, coordinate MVC error handling, security errors, servlet error dispatches, and proxies (when present) under one contract rather than writing a single exception handler.

## 15. Spring Boot 4 Error Properties and Migrating from Boot 3

**Spring Boot 4.x:**

~~~yaml
spring:
  web:
    error:
      path: /error
      include-exception: false
      include-message: never
      include-binding-errors: never
      include-stacktrace: never
      whitelabel:
        enabled: true
~~~

**Spring Boot 3.5.x — use only in Boot 3 projects:**

~~~yaml
server:
  error:
    path: /error
    include-exception: false
    include-message: never
    include-binding-errors: never
    include-stacktrace: never
    whitelabel:
      enabled: true
~~~

These two configurations serve equivalent purposes, **yet use different prefixes**. Keep `never` for message/stacktrace/binding details in production to prevent leaking implementation details, validation inputs, or sensitive info. When debugging details are needed, enable backend logging/tracing under proper access controls rather than shipping full exceptions to clients.

| Property (Boot 4) | Default per Boot 4 Docs | Effect |
|---|---|---|
| `spring.web.error.path` | `/error` | Internal URI of the error controller |
| `spring.web.error.include-exception` | `false` | Whether to include exception class name in response |
| `spring.web.error.include-message` | `never` | When to include error message |
| `spring.web.error.include-binding-errors` | `never` | When to include validation/binding errors |
| `spring.web.error.include-stacktrace` | `never` | When to include stack trace |
| `spring.web.error.include-path` | `always` | When to include request path in default error attributes |
| `spring.web.error.whitelabel.enabled` | `true` | Whether to enable default browser error view |

`include-message` and `include-stacktrace` have modes toggling always/never or request-parameter triggers depending on version. **Never** set `always` or allow clients to request stack traces via query parameters in production for convenience. Attackers can deliberately fire malformed requests, harvest messages/traces, and map classes, SQL, filesystems, service names, or internal structure.

### 15.1. Changing Error Path Does Not Create a New Public URL for All Errors

~~~properties
# Spring Boot 4.x
spring.web.error.path=/failure
server.servlet.context-path=/catalog
~~~

In a servlet setup, the internal error controller path becomes `/catalog/failure`, **not** `/failure` on the main host. Changing this does not alter Nginx's 502 page, turn missing Controller mappings into handlers, or let Spring Boot catch Connector parser errors. If the app has a `@GetMapping("/failure")` or security rule matching that path, check for collisions.

### 15.2. Disabling Whitelabel Does Not Disable Error Handling

~~~properties
spring.web.error.whitelabel.enabled=false
~~~

This property turns off **the default HTML whitelabel view** on Boot 4. Spring Boot still performs error dispatch/JSON handling; browsers may see the servlet container's fallback error page if no custom view exists. For clean UX and controlled disclosure, provide `error/404.html`/`5xx.html` or an `error` view **before** disabling whitelabel in production. This does not stop exception details in JSON; control those via the corresponding `include-*` properties.

## 16. `ErrorPageRegistrar`: Registering Error Pages at the Servlet Container Layer

MVC error pages are not the only option. Spring Boot supports `ErrorPageRegistrar` to register `ErrorPage` entries on the embedded servlet container, useful when execution does not pass through Spring MVC or requires container error mapping.

Example **Spring Boot 4.x**:

~~~java
package com.example.catalog;

import org.springframework.boot.web.error.ErrorPage;
import org.springframework.boot.web.error.ErrorPageRegistrar;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;

@Configuration(proxyBeanMethods = false)
public class ContainerErrorPageConfiguration {

    @Bean
    ErrorPageRegistrar serviceUnavailablePage() {
        return registry -> registry.addErrorPages(
                new ErrorPage(HttpStatus.SERVICE_UNAVAILABLE, "/errors/503"));
    }
}
~~~

**This example only registers the mapping**; it does not create the response handler. In a real project, `/errors/503` needs a matching Servlet/Controller or resource; return status 503 properly, avoid redirect/dispatch loops through other error paths, and test with scenarios actually triggering `sendError(503)` or container error dispatch. Do not map arbitrarily onto `/error` if Boot manages that path, as routing conflicts can arise.

In **Boot 3.5**, `ErrorPage`, `ErrorPageRegistrar`, and `ErrorPageRegistry` live in package `org.springframework.boot.web.server`; in **Boot 4**, they live in `org.springframework.boot.web.error`. Java configuration copied from older posts can fail immediately at compilation with class-not-found errors.

### 16.1. Error Dispatch and Filters

The Servlet container defines dispatcher types such as `REQUEST`, `FORWARD`, `INCLUDE`, `ASYNC`, and `ERROR`. A Filter registered for `REQUEST` does not automatically run during dispatch to the error page:

~~~java
// Example of one dispatcher type, not a complete Filter setup.
jakarta.servlet.DispatcherType.ERROR
~~~

When using `FilterRegistrationBean` to apply security/correlation/request context during error dispatches, set dispatcher types intentionally. Do not enable every dispatcher type on every Filter without checking for recursion, duplicate audit logs, or security rules; conversely, do not omit `ERROR` if error handlers need security enforcement and request IDs.

### 16.2. Boot Executable JAR vs. External WAR Deployment

When running embedded Tomcat, Boot registers error pages directly with the servlet container. When **deploying a WAR to standalone Tomcat**, Boot uses an error-page filter/forward mechanism per documentation to handle container registration constraints externally. A **committed** response cannot simply forward to an HTML page and preserve error status semantics; an error filter cannot undo bytes already flushed to the client.

## 17. Production Error Pages: Avoiding Data Leaks and Broken HTTP Semantics

**A good error page must:**

1. Preserve accurate HTTP status codes—never convert every error into 200.
2. Provide a brief public message without leaking stack traces/SQL/credentials.
3. Include a non-secret correlation/request ID for log lookup.
4. Exclude request bodies, cookies, `Authorization` headers, or raw personal data.
5. Work even when databases, template engines, or downstream services fail; static error pages are far more reliable than error views calling the DB.
6. Avoid infinite redirects to an error path that is also failing.
7. Provide HTML for browsers and machine-readable bodies for API clients.
8. Be verified through both the real public URL (HTTPS, context path, `Host` header) and direct backend calls where authorized.

### 17.1. Do Not Count Errors Solely from Error Body Hits

Proxies can return `502` before reaching Tomcat; Tomcat can return `400` before `DispatcherServlet`; application advice can return `404` as `ProblemDetail`; Spring Boot can return `500` through `/error`. A dashboard counting only hits to `/error` will miss many failures. Correlate **proxy access logs, Tomcat access logs/`GlobalRequestProcessor` metrics, Spring MVC observations, and application logs** across the same time window.

### 17.2. Streaming and Committed Responses

If the server already flushed HTTP 200 and part of the body to the client and an error occurs mid-stream (SSE/streaming/large download), it cannot validly change the status to 500 on that already-committed response. Use protocol/application-level error signaling matching the stream type, log the failure, and monitor client disconnects. A `5xx.html` page cannot "replace" bytes already transmitted.

### 17.3. 404 Is Not Always an Application Fault

A bot scanning `/wp-admin` against a Java app generates many HTTP 404s without indicating a business failure. Conversely, a broken route after changing context path can trigger **widespread user-facing 404s**. When analyzing, separate:

- Legitimate 404s for non-existent resources.
- 404s from clients/SDKs using stale base URLs.
- 404s from broken proxy path rewriting.
- 404s from mismatched Controller mappings or WAR context paths.
- 404s from security intentionally hiding protected resources.

Never turn all 404s into 500s just to "spot them easily on alerts": that breaks HTTP semantics and can trigger unwanted client retries.

## 18. Forwarded Headers, HTTPS Termination, and Spoofing Risks

When a proxy accepts public HTTPS and connects to backend HTTP, Tomcat sees:

~~~text
request.getScheme()     -> "http"
request.getServerPort() -> 8080
request.getRemoteAddr() -> proxy private IP
~~~

Yet the browser expects:

~~~text
https://shop.example.test/catalog/hello
~~~

Spring Boot offers `server.forward-headers-strategy` to integrate handling for `Forwarded` and `X-Forwarded-*`:

| Value | Concept | Appropriate When |
|---|---|---|
| `none` | Do not use Boot's automatic forwarded-header handling | No trusted proxy exists or manual config handles everything |
| `native` | Use web server's native support, e.g., Tomcat's `RemoteIpValve` | Letting Tomcat normalize IP/scheme for trusted proxies |
| `framework` | Use Spring Framework's mechanism, e.g., `ForwardedHeaderFilter` | Needing framework-level forwarding with protected trust boundaries |

~~~properties
# Example Boot behind trusted proxy; enable only when edge sanitizes forwarded headers.
server.forward-headers-strategy=native
~~~

**Important:** turning on forwarded headers does not make incoming headers trustworthy. If an app can be hit directly from the Internet and a client sends `X-Forwarded-Proto: https` or `X-Forwarded-Host: evil.example`, redirects, links, and cookies can be corrupted. Enforce firewalls/private upstreams, configure the proxy to **strip and overwrite** client headers, and restrict Tomcat's trusted proxy sources.

### 18.1. Tomcat `RemoteIpValve` and Internal Proxies

Spring Boot exposes properties under `server.tomcat.remoteip.*` for Tomcat when using the corresponding strategy. Example:

~~~properties
server.forward-headers-strategy=native
server.tomcat.remoteip.remote-ip-header=x-forwarded-for
server.tomcat.remoteip.protocol-header=x-forwarded-proto
~~~

`server.tomcat.remoteip.internal-proxies` configures a **regex** for trusted proxy IPs per the branch's Boot/Tomcat integration. **Never** set it empty just to "trust every proxy" in production; even defaults may be broader than your real topology. With multi-hop LBs, test the `X-Forwarded-For` chain, client IP, and `Host`/scheme/port across the full path.

Do not take `%{X-Forwarded-For}i` from access logs as a **verified client IP**; without trust processing, it is merely a raw request header string. IPs used for auditing, rate limiting, and security must follow the same trust chain.

### 18.2. Redirects and Cookies Behind a Proxy

Wrong scheme/host usually manifests as:

- Redirecting from `https://...` to `http://internal-ip:8080`.
- OAuth/OIDC callback URLs carrying the wrong public hostname.
- Browsers refusing `Secure` cookies / login loops.
- Links to error pages or assets missing `/catalog` or doubling the prefix.
- CORS/preflight failures after domain/port changes.

To fix, determine who **terminates TLS**, who rewrites URLs, who sets forwarded headers, and where Boot/Tomcat processes them. Never "quick-fix" by hardcoding public host/scheme across Controllers or disabling TLS certificate checks.

## 19. TLS on Tomcat vs. Public Port Are Two Different Stories

~~~text
Option A:
Browser HTTPS:443 -> Proxy TLS termination -> Tomcat HTTP:8080 private

Option B:
Browser HTTPS:8443 -> Tomcat HTTPS Connector:8443 directly
~~~

When Tomcat accepts direct HTTPS, Spring Boot supports `server.ssl.*` or **SSL bundles**. Illustrative example referencing an externally managed/created bundle:

~~~yaml
server:
  port: 8443
  ssl:
    bundle: web-tls
~~~

`web-tls` must exist and point to valid certificates/private keys. A `server.ssl.bundle` line does not create a certificate; verify TLS with an HTTPS client checking hostname/CA/certificate. When using an SSL bundle, do not mix discrete keystore/PEM properties under `server.ssl` in ways Boot does not support.

### 19.1. Binding Loopback Does Not Encrypt Traffic

`server.address=127.0.0.1` restricts the listening interface yet **does not** encrypt HTTP payloads; between a proxy and Tomcat on separate hosts, evaluate internal TLS, mTLS, private networking, or VPNs per trust requirements. Setting `server.port=8443` without enabling SSL still serves **plaintext HTTP** on port 8443. A port number is not proof of TLS.

## 20. Docker and Kubernetes: Bind Address Inside Containers

A common pitfall: `curl localhost` works **inside the container**, yet Docker `-p` or a Kubernetes Service hits `Connection refused`. Often Spring Boot bound `127.0.0.1` **inside the container**, while NAT/Pod networking connects via another interface address.

### 20.1. Local Docker Lab

Assuming a validly built `catalog-lab:local` image:

~~~bash
docker run --rm \
  -p 127.0.0.1:8080:8080 \
  -e HTTP_BIND_ADDRESS=0.0.0.0 \
  -e HTTP_PORT=8080 \
  catalog-lab:local
~~~

In this example:

- `HTTP_BIND_ADDRESS` is the variable read by our sample `application.yml`; Boot binds all IPv4 interfaces **inside the container**.
- Docker's `-p 127.0.0.1:8080:8080` publishes **only on the host loopback** (when runtime/network mode supports it and is configured properly).
- The two choices mean **different things** and do not conflict.
- Switching Docker publish to `-p 8080:8080` on many hosts exposes the port across interfaces: enforce firewall/policies accordingly.

Never assume a port listening only on localhost inside a container is reachable from the Docker host via `-p`. Test **both** `curl` inside the container and from the actual health checker/proxy/client vantage point.

### 20.2. Kubernetes Deployment/Service

Illustrative container **fragment** inside a Deployment (not a complete manifest):

~~~yaml
containers:
  - name: catalog
    image: registry.internal.example/catalog:1.0.0
    ports:
      - name: http
        containerPort: 8080
    env:
      - name: HTTP_BIND_ADDRESS
        value: "0.0.0.0"
      - name: HTTP_PORT
        value: "8080"
    readinessProbe:
      httpGet:
        path: /catalog/hello
        port: http
      initialDelaySeconds: 5
      periodSeconds: 10
~~~

This is solely a **readiness demo** using `/catalog/hello`. Production requires a dedicated readiness endpoint that does not run heavy DB queries, does not create sessions, and stops returning 200 while draining. `containerPort` is container port metadata; it **does not change `server.port`** nor permit Ingress/Service traffic if `targetPort`, firewall, or bind address is wrong.

**Differences across the three network layers:**

~~~text
Tomcat in Pod:       0.0.0.0:8080  (listens inside Pod namespace)
Kubernetes Service:  ClusterIP:80 -> PodIP:8080
External Ingress/LB: HTTPS:443 -> Service
~~~

`server.port=8080` is not public port 443. Changing container port to 9090 while the Service still points `targetPort=8080` can leave the Pod Running while client requests fail. If a health probe calls `/actuator/health` when Actuator actually sits at `/catalog/actuator/health` or admin port 9001, readiness fails even though the Controller is up.

### 20.3. Multi-Container Pods and Loopback

Containers in the same Pod share a network namespace, so a sidecar can call Pod loopback. With `management.server.address=127.0.0.1` and `management.server.port=9001`, a sidecar in the Pod can read metrics/health, yet a node/network probe targeting **PodIP:9001** cannot connect. Place probes according to real network semantics rather than relaxing bind restrictions just to make dashboards green.

## 21. Deploying a WAR to Standalone Tomcat vs. Running an Embedded JAR

Spring Boot can be packaged as an **executable JAR** (Embedded Tomcat) or a **WAR** deployed onto a compatible standalone Tomcat. Network and context properties do not carry the same authority in both models.

| Configuration | Executable JAR / Embedded Tomcat | WAR in External Tomcat |
|---|---|---|
| `server.port` | Boot configures Embedded Connector listening port | **External Tomcat `server.xml`** controls actual port |
| `server.address` | Boot controls Embedded Connector bind address | External Tomcat Connector/OS config decides |
| `server.servlet.context-path` | Boot sets embedded app context path | Usually determined by WAR name/Context descriptor/Host deploy |
| Error pages | Boot registers error pages on embedded server | Uses error page filter/forward, subject to Servlet committed-response limits |
| TLS/Connector | Boot config or framework customizer | Tomcat server config, proxy, and external ops |

For instance, a WAR named `catalog.war` usually deploys under Context `/catalog` under standard Host auto-deploy rules; `ROOT.war` becomes the root Context. Still, Context descriptors and external Tomcat policies can override this. Do not edit `server.servlet.context-path` inside a WAR expecting it to alter every Context path managed by an external container.

**Check point:** when the same app runs both as a JAR under `/catalog` and a WAR under `/catalog`, do not let identical URLs fool you into assuming identical control over ports/Context/error handling. Deployment docs and contracts must state explicitly **who owns the Tomcat container** and which config source governs runtime.

## 22. Observability: Knowing Exactly Which Port/Path Failed

For rapid triage, correlate fields along client → proxy → Tomcat → MVC:

- Public URL (scheme/host/path), backend node, listening port, and actual context path.
- HTTP method, response status, latency, and controlled trace/request ID.
- Proxy upstream connect/read status, retry count, upstream host.
- Tomcat access log/Connector request counts and parsing/connection errors.
- Spring MVC Controller route or exception category, not just message text.
- Artifact version, Spring Boot/Tomcat version, active profile, and startup timestamp.
- Error request counts by status/route, not just `/error` invocation counts.

### 22.1. Tomcat Access Logs in Spring Boot

Example for Boot 4 running embedded Tomcat 11:

~~~yaml
server:
  tomcat:
    accesslog:
      enabled: true
      pattern: "%a %t %m %U %s %B %{ms}T"
~~~

`%{ms}T` reports elapsed time in **milliseconds** on Tomcat 10.1/11; do not blindly copy `%D` from Tomcat 9 docs (in Tomcat 9 `%D` is milliseconds, whereas in Tomcat 10.1/11 it is microseconds). The pattern intentionally omits query strings, cookies, and `Authorization` headers. Still, `%U` can contain sensitive data if the app puts tokens/user IDs in URL paths; consider masking and retention.

Tomcat `AccessLogValve` does not use the application logger to write files; in containers, ensure the platform collects **access log files** rather than reading stdout alone. If a proxy rejects a request before Tomcat, **no** matching Tomcat access log line will exist.

### 22.2. Errors in Metrics vs. Access Logs

- `spring.mvc`/HTTP server observations count requests handled by the app; they may miss TCP handshake failures.
- Tomcat Connectors maintain their own counters, e.g., MBeans `Catalina:type=GlobalRequestProcessor,*`.
- Reverse proxies record 502/504 even when Tomcat never returned 502/504.
- Exceptions caught by `@ControllerAdvice` may need proper instrumentation so metrics classify exceptions as expected.

After changing context path, record both **route template** and **public path**. Avoid attaching raw URLs/user IDs as high-cardinality metric labels or leaking PII in logs.

## 23. Smoke Tests: Verifying Both Success Paths and Error Paths

For the lab project on `127.0.0.1:8080`, Context `/catalog`:

~~~bash
# 200 + JSON from Controller.
curl --silent --show-error --include \
  http://127.0.0.1:8080/catalog/hello

# 200 + JSON from item 42.
curl --silent --show-error --include \
  http://127.0.0.1:8080/catalog/items/42

# 404 from domain exception, ProblemDetail body.
curl --silent --show-error --include \
  -H 'Accept: application/json' \
  http://127.0.0.1:8080/catalog/items/99

# 404 from unregistered URL inside Context.
curl --silent --show-error --include \
  -H 'Accept: text/html' \
  http://127.0.0.1:8080/catalog/not-found

# 404 due to missing context path.
curl --silent --show-error --include \
  http://127.0.0.1:8080/hello

# 405 when controller supports GET only.
curl --silent --show-error --include -X POST \
  http://127.0.0.1:8080/catalog/hello
~~~

**Tests must check status**, `Content-Type`, safe public fields, and consistency, not merely whether a body contains the word "error." For custom HTML, pass `Accept: text/html`; for JSON, pass `Accept: application/json`. Do not expect default Boot JSON to match custom `ProblemDetail` payloads unless the entire error contract is standardized.

### 23.1. Testing Port/Address

1. Set `HTTP_PORT=0` in a **lab test**, read the dynamic port from Spring Boot runtime/logs, and call that exact port.
2. Test starting on a port already bound by another process; confirm startup fails with `BindException` and the supervisor does not mark it ready.
3. Bind `127.0.0.1` and call from another network namespace; confirm connection fails as expected.
4. Bind `0.0.0.0` in a lab container with restricted firewall/publish rules; test from Docker host or Pod network.
5. Change context path to `/inventory` and verify the old URL `/catalog/hello` no longer maps.
6. If Actuator is enabled, verify same-port vs. separate-management-port endpoints against section 9's matrix.

### 23.2. Testing Through a Reverse Proxy

1. Call the **public HTTPS URL**, verifying responses succeed and `Location` headers never leak internal host/port.
2. Verify whether the proxy keeps `/catalog` or strips the prefix, and ensure backend Context matches.
3. Send forged forwarded headers **only in authorized staging**, verifying the edge proxy strips/overwrites them.
4. If returning 502/504, inspect proxy logs first; do not expect Boot `/error` to render the LB's 502 page.
5. Inspect real TLS certificates, `Secure` cookies/redirects, and appropriate HSTS policies.
6. Test 404 and 500 routes in the lab, confirming error pages leak neither stack traces nor secrets.

## 24. Symptom-Based Troubleshooting Table

| Symptom | Common Causes | Verification / Resolution |
|---|---|---|
| `Connection refused` on `:8080` | Different port, process not started, loopback bind, wrong namespace | Inspect startup logs, `ss -ltnp`, effective `server.port/address` |
| `BindException: Address already in use` | Port already held by another process | Pick another port, do not kill unrelated processes; use port 0 in tests |
| Boot logs started yet LB reports 502 | Loopback bind inside container, wrong Service `targetPort`, firewall | Check PodIP/backend IP and network policies |
| `/hello` returns 404 while `/catalog/hello` works | Context path `/catalog` is active | Fix client URL/proxy path; do not arbitrarily edit Controller |
| Only `/catalog/catalog/hello` works | Context path set while prefix hardcoded in Controller | Remove duplicated prefix in Controller mapping |
| Widespread 404s behind Nginx | Proxy strips `/catalog` yet Boot still requires context path | Pick one consistent rewrite model |
| 404 occurs only on external WAR | External Tomcat manages Context differently from embedded | Check WAR/context descriptor/Host config |
| Swagger/assets/links break after prefix change | Hardcoded absolute asset URLs or old OAuth callbacks | Test public URLs, link generation, and base path |
| Boot 4 keeps default error behavior despite `server.error.*` | Wrong Boot 3 property prefix | Switch to `spring.web.error.*` |
| Boot 3 ignores `spring.web.error.*` | Boot 4 docs applied to Boot 3 | Use `server.error.*` on Boot 3 |
| Custom 404 HTML fails to appear | Wrong static folder, JSON `Accept`, Security/filter block, proxy error | Check `public/error/404.html` and request stage |
| Client sees stack trace/message | Enabled `include-message/stacktrace` or Controller returns raw exception | Set `never`, use safe public message, inspect logs |
| Whitelabel disabled yet Tomcat HTML appears | No fallback error view provided | Add `error/404.html`/`5xx.html` or an `error` view |
| 502/504 never reaches `/error` | Proxy generated error before Spring Boot | Troubleshoot proxy/upstream and network path |
| 400 lacks Advice JSON | Tomcat parser rejected before `DispatcherServlet` | Check protocol/header limits and access/error logs |
| OAuth redirects to `http://:8080` | Forwarded scheme/host/port unhandled or unsanitized by proxy | Fix trust chain and public URL reconstruction |
| `/catalog/actuator/health` returns 404 | Actuator missing/disabled or separate management port | Check dependency, management port/base path |
| Actuator reachable only from sidecar | `management.server.address=127.0.0.1` | Check network namespace and probe location |
| Same URL returns 401/403 instead of 404 | Spring Security blocks before MVC/error | Check filter chain/auth policy; never disable security to debug URLs |
| Test with `server.port=0` calls 8080 | Using ephemeral port | Read actual local port after startup |
| Error response returns HTTP 200 | Advice/Controller returns body without setting status | Set `ResponseEntity.status`/`@ResponseStatus` properly |

### 24.1. Evidence-Based Investigation Order (No Guessing)

1. Record exact **public URL** (scheme, `Host`, port, path), status, and UTC timestamp.
2. Determine whether the proxy or Tomcat responded: response headers, proxy access/error logs, upstream status.
3. Inspect which address/port the Pod/VM/process actually listens on (`server.port/address`).
4. Verify whether `server.servlet.context-path` and `spring.mvc.servlet.path` apply.
5. Compute the real controller URL instead of guessing from the `@RestController` class name.
6. For 404s, check missing context, wrong prefix, missing mapping, static resources, and security paths.
7. For JSON/HTML errors, check `Accept`, custom error resources, `@ControllerAdvice`, and Boot major version.
8. Behind a proxy, check URI rewrites, forwarded headers, TLS termination, and cookies/redirects.
9. For Actuator errors, isolate management port/base path/exposure from the main server.
10. After fixing, test 200, 404, 405, 500 (in lab), readiness, logs/metrics, and rollback path.

## 25. Comprehensive Lab Exercise: Changing Port, Path, Bind, and Error Pages

**Environment:** JDK 17+, compatible Maven, Spring Boot 4.2.x lab, never touching production. Keep all edits inside the practice project rather than modifying operational config files of other teams.

### Phase A — Verify the Baseline Path

1. Create the Maven project and Java class from section 3, adding the listed `application.yml`.
2. Run `mvn spring-boot:run`, confirming Tomcat actually listens on `127.0.0.1:8080`.
3. Call `/catalog/hello`, `/catalog/items/42`, and `/catalog/items/99`.
4. Record status, `Content-Type`, JSON/body, and verify no sensitive fields leak.
5. Call `/hello`, explaining why no Context matches at that path.
6. Call `POST /catalog/hello`, distinguishing method error 405 from mapping error 404.

### Phase B — Change Port and Context Path

1. Run with `--server.port=9090 --server.servlet.context-path=/inventory`.
2. Verify `/inventory/hello` works and old `/catalog/hello` no longer matches.
3. Set `server.port=0` in a **separate test run**, capture the actual port from startup/runtime, and call it.
4. Set `server.address=127.0.0.1` and try connecting from another machine or container to observe network boundaries.
5. In a Docker lab with controlled port publishing, override bind to `0.0.0.0` and verify from the Docker host.
6. Document the three distinct inputs: public port, backend port, and servlet context path.

### Phase C — Error Pages and Content Negotiation

1. Create `src/main/resources/public/error/404.html` as in section 13.
2. Send requests to a non-existent path with `Accept: text/html` then `Accept: application/json`.
3. Compare with domain error `/items/99` returned by `@RestControllerAdvice`.
4. Change `spring.web.error.whitelabel.enabled=false` after adding the custom page; observe the difference.
5. Try `spring.web.error.path=/failure` in the lab and trigger a real error dispatch.
6. Verify responses contain no stack traces, SQL URLs, session IDs, or internal hosts.
7. If using a proxy lab, take the backend down to produce 502/504; confirm the **proxy** returns the error rather than Spring Boot.
8. Restore original config and save the before/after table.

### 25.1. Worksheet Table

| Scenario | Called URL | Actual HTTP Status | Response-Generating Component | Cause / Explanation |
|---|---|---|---|---|
| Successful GET | `/catalog/hello` | ... | MVC Controller | ... |
| Missing context | `/hello` | ... | Tomcat/Context mapping | ... |
| Item does not exist | `/catalog/items/99` | ... | Advice/`ProblemDetail` | ... |
| No matching route | `/catalog/nope` | ... | MVC/error handling | ... |
| POST to GET-only | `/catalog/hello` | ... | Spring MVC | ... |
| Port 9090 | `:9090/inventory/hello` | ... | Connector/MVC | ... |
| Loopback bind, called from another pod | PodIP:8080 | ... | Network/TCP | ... |
| Proxy backend down | Public URL | ... | Proxy/LB | ... |

The objective is **explaining which layer generated each error**, not merely tweaking paths until everything returns 200.

## 26. Production Checklist

- [ ] Confirmed app runs **Spring MVC/Servlet on Embedded Tomcat**, not confused with WebFlux/Netty or external WAR.
- [ ] Recorded Spring Boot, Java, and Tomcat/Servlet versions; confirmed Boot 4 uses `spring.web.error.*` and `webmvc` starter.
- [ ] `server.port` matches service discovery, `containerPort`, Service `targetPort`, and LB backend config.
- [ ] `server.address` binds the intended network interface without exposing internal ports publicly.
- [ ] Port/firewall/network policy rules verified from the client's and probe's real network namespaces.
- [ ] `server.servlet.context-path` aligns with public URL contracts, Controller mappings, assets, login redirects, and OAuth callbacks.
- [ ] No accidental prefix duplication between `@RequestMapping` and context path.
- [ ] If using `spring.mvc.servlet.path`, tested path matching compatibility and static/error routes.
- [ ] Explicit proxy **prefix preservation or stripping** model; not relying on `X-Forwarded-Prefix` to patch broken rewrites.
- [ ] `Forwarded`/`X-Forwarded-*` trust chain uses trusted sources, edge header sanitization, and network ACLs.
- [ ] Public SSL/TLS properly configured with verified certs/hostname; `server.port=443` alone is not treated as TLS.
- [ ] Actuator path/port/address calculated separately, aligned with health probes, and dangerous endpoints hidden.
- [ ] If management binds loopback, verified probes/sidecars connect from the appropriate network namespace.
- [ ] Custom 404 HTML placed in `public/error/404.html` or `error/404` template, tested with `Accept: text/html`.
- [ ] API errors follow an explicit schema, preserve statuses, and expose no exceptions/stack traces/credentials.
- [ ] `spring.web.error.include-message` and `include-stacktrace` remain `never` unless debugging under strict controls.
- [ ] `spring.web.error.whitelabel.enabled=false` is not treated as a substitute for custom error handling.
- [ ] Tested 400 parser, 401/403 security, 404 routing, 405 method, 500 app, and 502/504 proxy at their respective layers.
- [ ] Tested `ERROR` dispatcher and committed-response behavior if using `ErrorPageRegistrar`/Filters.
- [ ] Startup/readiness/termination/drain policy covers port, context path, or backend route changes.
- [ ] Access/proxy/application logs and metrics correlate via safe timestamps/request IDs without logging raw cookies/tokens.
- [ ] Final effective config verified on **live instances**, not assumed from one `application.yml` when env/CLI/profiles exist.
- [ ] Smoke tests run against localhost, internal network, and public HTTPS URLs before full fleet rollout.
- [ ] Canary, rollback, and owner designated for every URL/network/error contract change.

## 27. Misconceptions to Avoid

- **"Changing `server.port` changes the public port."** False behind a reverse proxy/LB: the edge usually decides the public port.
- **"`server.address=0.0.0.0` is the address clients should call."** False: that is a wildcard bind; clients connect via real IP/hostname.
- **"`127.0.0.1` in Docker means the Docker host."** False: loopback belongs to the container's network namespace.
- **"Context path is part of `@GetMapping`."** False: container context prefix and MVC route sit at two distinct layers.
- **"`spring.mvc.servlet.path` replaces `server.servlet.context-path` completely."** False: it governs `DispatcherServlet` mapping.
- **"Boot 4 uses `server.error.include-stacktrace` like Boot 3."** False: Boot 4 uses `spring.web.error.include-stacktrace`.
- **"Disabling whitelabel stops all error data leaks."** False: error JSON, custom advice, and proxy responses also matter.
- **"Adding `error/404.html` catches 404s everywhere."** False: proxies, Tomcat parsers, and dispatchers/filters have different scopes.
- **"Status 404 is always an app bug."** False: it can stem from stale routes, bots, proxy rewrites, or auth hiding resources.
- **"Error pages can replace a half-sent response."** False: committed responses cannot alter already-sent headers/status.
- **"Setting port 8443 enables HTTPS."** False: real TLS configuration/certificates are required.
- **"`X-Forwarded-For` is a trustworthy client IP."** False without proxy trust processing.
- **"Actuator is always at `/actuator/health` on the main port."** False when a context path or separate management port is configured.
- **"`server.port=-1` means no application context."** False: it differs from `web-application-type=none`.
- **"An external WAR reads `server.port` to change standalone Tomcat's port."** False: external Tomcat's Connector decides.
- **"Running `mvn spring-boot:run` successfully means production-ready."** False: TLS, access controls, readiness, performance, auditing, and deploy strategy are still needed.

## 28. Summary

- **`server.port`** chooses Embedded Tomcat's listening port; **`server.address`** chooses the bind interface; **`server.servlet.context-path`** chooses the web application URL prefix. They answer **three separate questions**.
- A Controller `@GetMapping("/hello")` inside Context `/catalog` normally has backend URL `/catalog/hello`; the public URL may differ in scheme/host/port as governed by the reverse proxy.
- In Spring MVC, distinguish Context path from `spring.mvc.servlet.path` and Actuator's `management.endpoints.web.base-path`.
- Boot 4 uses `spring.web.error.*`; Boot 3.5 uses `server.error.*`. Always consult error configuration for your **major version** rather than copying blindly.
- Custom error pages at `public/error/404.html` improve browser UX; `@RestControllerAdvice`/`ProblemDetail` give APIs a clear schema, yet neither controls parser/proxy/security rejections.
- Reverse proxies need a consistent prefix rewrite model, sanitized forwarded headers, and restricted trusted proxies.
- In Docker/Kubernetes, container-internal loopback binding differs from host port publishing and Service networking; test from the **client's actual vantage point**.
- Running Boot as an executable JAR/Embedded Tomcat differs from deploying a WAR onto external Tomcat in who controls Connectors, context paths, and error handling.
- Preserve accurate HTTP statuses, keep stack traces/secrets away from clients, test both 200 and error cases, and verify live state via sockets, logs, proxies, and health metrics.

## References

- [Spring Boot 4 — Servlet Web Applications: Embedded Servlet Container, Error Handling, Custom Error Pages](https://docs.spring.io/spring-boot/4.0/reference/web/servlet.html)
- [Spring Boot 4 — Common Application Properties](https://docs.spring.io/spring-boot/4.0/appendix/application-properties/index.html)
- [Spring Boot 4 — Embedded Web Servers How-To](https://docs.spring.io/spring-boot/4.0/how-to/webserver.html)
- [Spring Boot — Actuator: Monitoring and Management Over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot 4 — Developing Your First Application](https://docs.spring.io/spring-boot/4.0/tutorial/first-application/index.html)
- [Spring Boot 4 — System Requirements](https://docs.spring.io/spring-boot/4.0/system-requirements.html)
- [Spring Boot 3.5 — Common Application Properties (server.error.*)](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html)
- [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide)
- [Apache Tomcat 11 — HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)

When operating Spring Boot with Embedded Tomcat, **accurate paths and accurate network boundaries are part of correctness and security**. Distinguishing port, bind address, servlet context, MVC route, proxy public URL, and error-generating layer lets you resolve 404/502/504 issues with evidence instead of "fixing" them by opening ports, deleting context paths, or exposing error internals to the Internet.
