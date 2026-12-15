# Scoping Requirements Before Choosing a Framework for Complex Demands

**`com.sun.net.httpserver.HttpServer`** in the **`jdk.httpserver` module** is a compact HTTP server included in the JDK. It is useful when you need a test endpoint, health check, embedded utility, or a small HTTP service with well-understood requirements. However, **"being able to accept HTTP requests" does not mean "having a complete web platform for complex production systems"**. Before deciding between the plain JDK server and switching to another framework/server, define the **scope**, **responsibilities you must build yourself**, and **verifiable criteria**.

Oracle's official documentation for `jdk.httpserver` confirms the API/SPI and default implementation are designed for **minimal HTTP semantics**, primarily serving **local testing, development, and debugging**; it is **not intended to be a full-featured, high-performance HTTP server**. That **does not mean `HttpServer` is legacy or deprecated**: it remains a public API supported on Java 17+ and JDK 26. Nor does it mean every real project must use Spring, Quarkus, or another framework.

**Lesson takeaway:**

> Choose architecture from **functional, security, operational, and real-load requirements**. Keep `HttpServer` when goals are small and constraints are controllable; choose a framework only when it eliminates more cost and risk than the dependencies and complexity it introduces.

This lesson belongs to the **Lightweight HTTP Server** group, focusing on **scoping before choosing a framework for complex requirements**, not a tutorial for a specific framework. All Java APIs presented remain applicable today. Two standalone Java 17+ demos at the end **compiled with `javac --release 17` and ran on JDK 24**: a transparent needs classifier (4/4 cases PASS) and a loopback HTTP server with 10 real HTTP checks PASS.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Accurately state what `HttpServer`, `HttpHandler`, `HttpExchange`, `HttpContext`, `Filter`, `Authenticator`, and `HttpsServer` provide.
2. Distinguish **built-in capabilities**, **capabilities implementable with bounded effort**, and **needs that warrant evaluating another server/framework**.
3. Identify the limits of **longest literal prefix** routing, method dispatch, path parameters, request parsing, body validation, and response serialization.
4. Evaluate security requirements: TLS, authentication, authorization, token/certificate lifecycles, CORS, CSRF, rate limits, request sizes, and path normalization.
5. Build a decision criteria table based on **SLOs, traffic, endpoint count, data sensitivity, dependencies, protocols, and operational capability**.
6. Know when a **reverse proxy/API gateway** is part of the solution, and when it does not solve business-layer concerns.
7. Avoid assuming that using `HttpServer` automatically includes HTTP/2, WebSockets, REST validation, or observability.
8. Avoid the opposite mistake: pulling in a heavy framework just for a localhost health endpoint.
9. Keep business logic decoupled from HTTP adapters so transports/frameworks can be swapped later.
10. Write an explicit "scope gate" check evaluating use cases without relying on magic thresholds like "over 10 routes = Spring".
11. Run an HTTP demo verifying URI literal prefixes, UTF-8 byte lengths, 405 methods, 413 request body limits, and resource cleanup.
12. Produce an engineering decision containing **assumptions, alternatives, measured evidence, exit criteria, and a migration plan**.

## 2. What Does HttpServer Actually Provide?

`HttpServer` lives in package `com.sun.net.httpserver`, **publicly exported** by module `jdk.httpserver`. The `com.sun` prefix here does not make it an unsupported internal package like `sun.*`. A Java 17+ program can do:

```java
HttpServer server = HttpServer.create(
        new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
server.createContext("/health", exchange -> {
    try (exchange) {
        byte[] body = "ok".getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders()
                .set("Content-Type", "text/plain; charset=utf-8");
        exchange.sendResponseHeaders(200, body.length);
        try (var output = exchange.getResponseBody()) {
            output.write(body);
        }
    }
});
server.start();
```

**This is only a code snippet** illustrating the API. A complete application must handle checked exceptions, manage `server.stop`, manage any executor, enforce deadlines, and bound request input. Complete standalone demos appear below.

### 2.1. Core Capabilities

| Area | Provided by JDK Server | What Else to Understand |
| --- | --- | --- |
| HTTP socket | `HttpServer.create/bind/start/stop`. | Choose bind address, port, backlog, shutdown policy. |
| Routing | `createContext(path, HttpHandler)`. | Longest literal prefix, case-sensitive; not a REST router. |
| Handler | `HttpHandler.handle(HttpExchange)`. | App must handle methods, validation, errors, and responses. |
| Request | `getRequestMethod`, `getRequestURI`, `getRequestHeaders`, `getRequestBody`. | Streams may be huge; app validates raw/encoded paths. |
| Response | `getResponseHeaders`, `sendResponseHeaders`, `getResponseBody`. | Fixed-length, chunked/no-body, and closing exchange properly. |
| Interception | `Filter`/`Filter.Chain`. | Does not automatically supply distributed tracing or full security filters. |
| Authentication hook | `HttpContext.setAuthenticator`, `BasicAuthenticator`. | Not equivalent to OIDC/OAuth2/RBAC/multi-tenant policies. |
| Concurrency | `setExecutor(Executor)`. | Thread pools, queue capacity, saturation, and shutdown still require management. |
| HTTPS | `HttpsServer` + `HttpsConfigurator`/`SSLContext`. | TLS policy, cert lifecycle, and reverse proxies remain deployment duties. |
| Provider SPI | `HttpServerProvider`. | Default provider is a simple server, not a full framework. |

### 2.2. Things You Should Not Expect "Out of the Box"

There is no basis for assuming `HttpServer` provides:

- Declarative routers like `GET /users/{id}` with type conversion and route constraints.
- Annotation-driven controllers, dependency injection, or a broad middleware ecosystem.
- JSON serialization/deserialization, schema validation, or OpenAPI contract generation.
- Request/response DTO binding and consistent structured error handling.
- Session/cookie/CSRF/OIDC/RBAC policies for end-user applications.
- HTTP/2 or WebSocket endpoint APIs in the **default minimal server**.
- Streaming multipart uploads, resumable transfers, or secure file-storage pipelines.
- Structured logs/metrics/traces, readiness/liveness dashboards, or production stack lifecycle management.
- API versioning, pagination, idempotency policies, retries/circuit breakers, or distributed transactions.
- Load shedding, DDoS mitigation, abuse detection, WAF, certificate rotation, or automated observability.

**Not built-in ≠ impossible.** An application can add libraries, filters, gateways, and custom code. The real decision is whether **the cost of building, testing, and operating those additions remains justified**.

## 3. Classifying Requirements into Three Tiers

Before comparing frameworks, classify requirements into three tiers:

| Tier | Description | Examples | Typically Reasonable Decision |
| --- | --- | --- | --- |
| **A — simple/fixed** | Few endpoints, internal/loopback, no sensitive workflows, short processing. | `/health`, diagnostic endpoint, test webhook in an isolated environment. | `HttpServer` may suffice with minimal guards. |
| **B — added guardrails, still bounded** | Some internal clients, method/path validation, input quotas, basic logs/metrics. | Few-route internal tool behind a trusted gateway. | Keep JDK server **if** auth, limits, operability, and ownership are proven. |
| **C — complex application system** | Multiple protocols, user identity/tenant isolation, public SLA, rich API, large team, or many integrations. | Public CRUD API, realtime WebSocket, multi-tenant service with RBAC and tracing. | **Evaluate** a full framework/server/gateway rather than building everything from scratch. |

This is a **design heuristic**, not a Java standard or rigid rule. An application with very few routes handling sensitive financial or personal data can still fall into Tier C. A system with many very simple generated endpoints might remain compact with the right approach.

### 3.1. Root Questions to Answer Before Picking Technology

Write a brief scope document:

1. Who are the clients (localhost CLI, private service, browser, partner, Internet)?
2. What is the data (public test data, PII, tokens, payment data, file uploads)?
3. What APIs are needed (GET/POST, JSON, streaming, multipart, WebSocket, SSE, HTTP/2)?
4. What are the request rates, p95/p99 latencies, concurrent connections, and payload sizes?
5. Is authN/authZ needed per user, role, tenant, or resource?
6. What are uptime, recovery, backup, rolling deploy, and audit targets?
7. Who owns dependency updates, certificates, and security patches?
8. Does a framework solve a large set of confirmed requirements, or merely add needless abstraction?

If you cannot answer these yet, do not start with "just use Spring to be safe" or "plain JDK is always lighter." Measure and lock down **mandatory** requirements first.

## 4. Routing Limits and HTTP Semantics

`HttpServer` picks an `HttpContext` by the **longest literal prefix** of the request URI path, **case-sensitively**, and **without percent-decoding the path** before matching. It does **not** select contexts by HTTP method or query string. For example:

| Registered Context | HTTP Request | What Happens |
| --- | --- | --- |
| `"/api"` | `GET /api2` | Matches `"/api"` by prefix despite differing segment. |
| `"/api/"` | `GET /api2` | Does not match `"/api/"`. |
| `"/users/"` | `GET /users/42` | Prefix matches, but you must parse `42` yourself. |
| `"/users/"` | `POST /users/42` | Still matches context; you must verify whether POST is allowed. |
| `"/hello"` | `GET /helloworld` | Matches `"/hello"`; exact-path check must live in the handler. |
| `"/HELLO"` | `GET /hello` | Does not match due to case sensitivity. |
| `"/api/"` | `GET /api/items?x=1` | Query string does not affect context selection. |
| `"/users/"` | `GET /users/%34%32` | Needs explicit raw/decoded path policy; do not assume suffix is `42`. |

### 4.1. When Is a Hand-Written Router Reasonable?

If you only have `GET /health` and `POST /task`, writing method and path checks is brief and transparent.

However, once you have:

- Dozens of routes with varying path variables and constraints.
- Multiple versions `/v1`, `/v2` with compatibility contracts.
- Content negotiation, DTO validation, pagination, and uniform error mapping.
- Annotations, cross-cutting auth/tracing, and API documentation.
- Multiple teams concurrently adding endpoints.

...a custom router quickly turns into a homegrown framework. The tipping point is not a fixed route count: look at **rate of change, recurring bugs**, and time spent testing and maintaining plumbing.

### 4.2. Path and Query Need a Unified Policy

`exchange.getRequestURI().getRawPath()` preserves percent-encoding; `getPath()` is decoded. If a reverse proxy matches raw paths while the application matches decoded paths, **route confusion** or path traversal can arise. Common bugs include:

- Double decoding.
- Inconsistent canonicalization of `/`, `..`, and encoded separators.
- Checking only `startsWith("/admin")` and accidentally admitting `/administrator`.
- Treating a query parameter as a routing security flag.
- Authorizing against a decoded path different from the path passed to the resource handler.

Even a framework requires configuring and testing these edges; nothing is "automatically 100% secure" just by using a declarative router.

## 5. HTTP Request/Response Lifecycle: Frequently Underestimated Responsibilities

An `HttpHandler` receives an `HttpExchange` representing **one HTTP request and response**. The handler must:

1. Check method/path, authentication, and authorization.
2. Validate headers, content type, size, and request format.
3. Read `getRequestBody()` with bounds, or stream large payloads.
4. Execute business logic through a separate service.
5. Set response headers before `sendResponseHeaders`.
6. Send the right status and response length.
7. Write output and close streams and the exchange even on error.

This is the "hidden" cost of handling an endpoint manually. Across many endpoints, a middleware abstraction quickly emerges—sometimes signaling that a framework deserves evaluation.

### 5.1. Response Length Is **Bytes**, Not Characters

`sendResponseHeaders(int,long)` has three modes:

| `responseLength` Value | Meaning | Risk If Misunderstood |
| --- | --- | --- |
| `>0` | **Exact** length in bytes. | Using `String.length()` with UTF-8 corrupts response or aborts connection. |
| `0` | Chunked response (unknown upfront length). | Mistaking `0` for an empty body. |
| `-1` | No response body. | Writing a body despite statuses like 204. |

JDK 26 defines constants `HttpExchange.RSPBODY_CHUNKED` and `RSPBODY_EMPTY` respectively, while **Java 17+ demos use `0` and `-1`** so `--release 17` compiles cleanly. Never present the newer constants as Java 17 APIs.

### 5.2. Once a Response Starts, Its Status Cannot Be Rewritten

After `sendResponseHeaders(...)`, the status has been sent. If a downstream operation fails mid-stream, you **cannot assume** you can send a fresh HTTP 500 body replacing the in-progress response. Plan for streaming error semantics, stream closing, correlation-ID logging, and client retries (where safe).

### 5.3. Body Quotas Must Be Enforced **While Reading**

`Content-Length` may be missing or inaccurate; never trust it blindly. Example:

```java
final int maxBytes = 32;
byte[] received;
try (var in = exchange.getRequestBody()) {
    received = in.readNBytes(maxBytes + 1);
}
if (received.length > maxBytes) {
    // Send 413; do not parse further.
}
```

This snippet needs `exchange` and proper I/O/response handling. It illustrates detecting overflow for small bodies, **not** a full production policy: you still need HTTP header limits, deadlines, streaming body parsers, proxy quotas, and flood protection.

## 6. Which Security Requirements Rapidly Expand Scope?

An Internet-facing endpoint has a vastly different attack surface than a localhost probe. These requirements typically push the choice from "write a couple handlers" to "evaluate a stack with integrated security":

| Requirement | What JDK Server Offers | What You Must Own |
| --- | --- | --- |
| HTTPS | `HttpsServer`/`HttpsConfigurator`/`SSLContext`. | Certificates, rotation, TLS policies, cipher/cert verification, termination. |
| Authentication | `HttpContext.setAuthenticator`, basic hooks. | OIDC/OAuth2/JWT sessions/cookies, login flows, token introspection/revocation. |
| Authorization | No built-in RBAC/ABAC policy engine. | Per-user/role/tenant/resource permission checks. |
| Rate limiting | No automatic application quotas. | Per-client/key/tenant limits, overload handling, distributed state if needed. |
| CORS | Set/check headers manually. | Accurate origins/methods/credentials/preflight caching. |
| CSRF | No automatic protection. | Token/SameSite/origin policies when using browser cookies. |
| Request validation | Body `InputStream` only. | JSON, schemas, multipart, limits, validation errors. |
| Secret management | Not handled by `HttpServer`. | Keystores/KMS, rotation, least privilege, audits. |
| Access logs & tracing | `Filter` + custom code. | PII redaction, correlation IDs, trace propagation, metrics. |
| Abuse prevention | Only sockets/threads and provider settings. | Bot/DoS defenses, IP/device/account quotas, egress/network policies. |

**Frameworks do not magically secure an application merely by adding a dependency.** For example, Spring Security or Quarkus security assists with building auth, yet the app must still configure providers, trust boundaries, resource-level authorization, token audience/issuer checks, audits, and secrets. Reverse proxies do not replace business authorization either.

### 6.1. CORS and CSRF Are Not Authentication

- **CORS** is primarily a browser policy restricting cross-origin JavaScript requests/responses; it **does not stop non-browser HTTP clients from sending requests**.
- **CSRF** exploits credentials automatically sent by browsers (e.g., cookies) and requires dedicated protection.
- **Authentication** establishes who the user/client is.
- **Authorization** decides which **specific resources** that client may access.

Never enable `Access-Control-Allow-Origin: *` and think an API is secured. Conversely, omitting CORS does not stop non-browser clients from calling a public HTTP endpoint.

### 6.2. Does Proxy TLS Termination Solve Everything?

A reverse proxy/gateway can handle edge TLS termination, client-side HTTP/2, rate limiting, coarse auth, or request-size caps. Still, a backend HTTP server must:

- Enforce business authorization.
- Separate trusted proxy headers from headers a client could spoof.
- Maintain its own connection/request timeouts.
- Protect sensitive traffic over internal networks via mTLS if required by the threat model.
- Not assume edge TLS termination gives the backend WebSocket/streaming support if the backend API lacks it.
- Protect against gateway bypasses, e.g., never exposing extra public backend ports.
- Provide readiness, deployment/rollback, and monitoring.

If **end-to-end HTTP/2** to the application is required, edge HTTP/2 with backend HTTP/1.1 is **not equivalent**. If backend WebSocket semantics are needed, the minimal JDK `HttpServer` API has no WebSocket endpoint abstraction via `createContext` alone.

## 7. Protocol and Media Requirements That Call for Stack Evaluation

| Category | Example Needs | Decision Question |
| --- | --- | --- |
| JSON REST API | DTO validation, content negotiation, OpenAPI, structured errors. | Is building custom middleware/DTOs + tests cheaper than using a framework? |
| Multipart/file uploads | Streaming GB files, checksums, resume, antivirus scanning. | Where do parser/quota/timeout/streaming ownership live? |
| Long-lived streaming | SSE or long responses. | Have executor, cancellation, proxy buffering, keep-alive, and reconnection been tested? |
| WebSocket | Bidirectional frames, ping/pong, subprotocols. | Do you need a real WebSocket server rather than chunked HTTP bodies? |
| HTTP/2 | Multiplexing/server push semantics per use case. | Is edge HTTP/2 enough, or does the backend need native H2? |
| gRPC | HTTP/2 framing, Protobuf, bidirectional streams. | Do you need a gRPC server stack instead of a plain `HttpHandler`? |
| API gateways | Global auth/routing/rate limits. | Does a standalone gateway fit, or is it overkill for a localhost app? |
| Static files | Cache, ETag, Range, MIME, path security. | `SimpleFileServer`/`jwebserver` are for dev/test; does production need a dedicated solution? |

`SimpleFileServer` and `jwebserver` in `jdk.httpserver` are simple file-serving tools for development and debugging. **Never treat them as a CDN or hardened static asset server.**

## 8. Load Capacity: Measure Before Choosing

A project with 2 endpoints can receive massive traffic; a project with 100 endpoints may receive almost none. Therefore, **route count is not a reliable proxy for load**.

Metrics you must know:

- **Target RPS/QPS**: average, peak, and burst.
- **p50/p95/p99 latency**: including backend dependency timeouts.
- **Concurrent requests/connections**: active, idle, streaming, and keep-alive.
- **Payload sizes**: p50/p99/max for both requests and responses.
- **SLO/error budget**: availability, timeout ratio, error rate, and recovery time.
- **Backpressure**: when executors/queues/connection caps saturate, what is returned instead of wedging the JVM?
- **Heap/GC/CPU**: measured under real load, not assumed safe because "JDK server is lightweight."

### 8.1. Backlog Is Not a Concurrency Cap

`HttpServer.create(address, backlog)` uses `backlog` for the **queue of TCP connections awaiting `accept`**. It is not thread pool size, request body limit, or max HTTP requests.

`setExecutor(executor)` dispatches handler tasks. With `Executors.newFixedThreadPool(4)`, worker threads are typically capped at 4 while the default task queue can grow **unboundedly**. If strict overload behavior is required, use a bounded queue, explicit rejection strategy, and connection caps rather than just tweaking thread counts.

### 8.2. Little's Law Is Only an Estimation Tool

In steady state, concurrent active requests are roughly:

```text
concurrency ≈ throughput (requests/second)
              × average response time (seconds)
```

**Hypothetical example:** 200 requests/second averaging 0.25 seconds implies roughly 50 concurrent requests in flight. This is not a real measurement of the demo server; never use it alone as a final queue size. Peak bursts, p99 latency, long-held connections, and downstream blocking require separate measurement.

### 8.3. Benchmarks Must Test Real Work

Do not benchmark `GET /health` and declare the server ready for large uploads, database transactions, or OIDC security. Compare alternatives running **identical application logic** with:

1. Realistic workload profiles (reads/writes, sizes, auth, dependencies).
2. Ramp-up, steady state, peak, and bursts.
3. p95/p99 latency and timeouts.
4. CPU/heap/GC/thread/connection metrics.
5. Failure injection: slow/unavailable downstream, client disconnects, malformed bodies.
6. Recovery time, resource cleanup, and graceful stop.
7. Reproducibility: JDK/provider version, host resources, server/gateway settings.

Conclusions apply **only to the measured workload and environment**. Never extrapolate laptop benchmarks directly to production.

## 9. Observability, Lifecycle, and Long-Term Operations

A production service needs more than `System.out.println("request")`:

| Aspect | Responsibilities to Own | Signals Pointing Toward Ecosystem/Framework |
| --- | --- | --- |
| Structured logging | Request ID, outcome, status, redaction, sampling. | Multiple teams / cross-service correlation. |
| Metrics | RPS, error rates, latency, saturation, JVM, queues. | SLOs/alerting needing exporters and dashboards. |
| Distributed tracing | Trace/span propagation, downstream timings. | Multiple services and data stores. |
| Health/readiness | Separate liveness from traffic readiness. | Orchestrator rolling deploys, traffic gating. |
| Graceful shutdown | Stop accepting, drain in-flight, close pools. | Zero-downtime rollouts, long-lived requests. |
| Security patching | JDK, frameworks, libraries, TLS, certificates. | Many dependencies / certificate rotation. |
| Configuration | Typed config, secret injection, feature flags. | Multiple environments/tenants. |
| Error handling | Exception → safe 4xx/5xx mapping, retry IDs. | API contracts and auditing. |

Spring Boot provides **Actuator** offering a health/metrics/management endpoint ecosystem; that is a **conditional, configurable capability**, not an automatic guarantee merely from importing Spring. Management endpoints can be sensitive and must restrict exposure and authorization. Quarkus offers a different REST, security, and observability ecosystem; evaluate against requirements and team skillset before choosing.

### 9.1. JDK 26 Changes HttpExchange Attribute Scoping

Per JDK 26 module docs, **before JDK 26** in the default implementation, `HttpExchange` attributes were shared with `HttpContext`. Starting in JDK 26, **they are per-exchange by default**. Use `exchange.getHttpContext().getAttributes()` for context-shared config/state; use `exchange.setAttribute/getAttribute` for per-exchange metadata.

System property `jdk.httpserver.attributes=context` restores the old behavior on the default provider. This is a compatibility switch, **not recommended for new code**. Part of scoping is verifying behavior across JDK/provider upgrades rather than accidentally sharing state across requests.

## 10. Three Architectural Options to Weigh

Never ask simply "JDK or Spring?" before knowing the requirements. There are at least three options:

### 10.1. Option A — Minimal JDK HttpServer

```text
localhost / isolated internal client
             |
             v
     JDK HttpServer
        + contexts
        + simple handlers
        + explicit limits
             |
             v
        domain service
```

**Suitable when:** few fixed endpoints; internal/dev/test purpose; no advanced protocols; narrow security surface; team explicitly owns method/input/close/timeout checks.

**Risk:** the team gradually builds a custom router, auth, tracing, body parsing, and config into an informal homegrown framework.

### 10.2. Option B — JDK HttpServer Behind a Gateway

```text
external clients
      |
      v
trusted gateway / reverse proxy
  TLS, request limits, coarse auth,
  rate limits, logging policies
      |
      v
JDK HttpServer on network/private interface
  exact paths, application authZ,
  bounded work, health/metrics
      |
      v
domain service
```

**Suitable when:** business logic stays simple while edge needs outgrow the minimal HTTP server. Must **verify in practice** that the gateway does not expose backend ports, header/trust policies are consistent, and backend business authorization remains sound.

**Risk:** assuming the gateway solves everything; the backend remains exposed to upload, memory, deadline, error-handling, or bypass-path risks.

### 10.3. Option C — Full Framework or Server Stack

```text
clients / gateway
       |
       v
full web/server stack
 routing, validation, security,
 serialization, middleware,
 telemetry and lifecycle
       |
       v
domain/application services
       |
       v
DB, queue, external APIs
```

**Suitable when:** business-rich APIs, OpenAPI/DTO validation, OIDC/RBAC, multi-tenancy, messaging integrations, strict operational SLOs, advanced client protocols, or multi-team maintenance.

**Risk:** larger dependency surface, framework upgrades, auto-configuration magic, startup/runtime footprint, learning curve, and security configuration complexity. **A feature-rich framework does not guarantee SLOs or security policies automatically.**

## 11. Choose Frameworks by Requirement Type, Not Brand Name

**Current** examples in the Java ecosystem:

| Option | Aspects to Evaluate | What NOT to Assume |
| --- | --- | --- |
| **Spring Boot MVC** | Web MVC, embedded server, data/security ecosystem, REST API, Actuator. | Every app needs Spring or becomes secure automatically. |
| **Spring WebFlux** | Reactive HTTP model for fitting use cases; Spring ecosystem. | High performance requires reactive, or all I/O is nonblocking. |
| **Quarkus REST** | Jakarta REST style, Vert.x-based REST layer, build-time integration. | Blocking JDBC/code on the event loop won't hurt throughput. |
| **Jakarta REST in a compliant server** | Standard API for REST resources and provider integration. | An API specification includes an HTTP server/ops stack by itself. |
| **Netty, Jetty, and server libraries** | Lower-level/customizable network/HTTP stacks for tailored apps. | Business validation, auth, and metrics come pre-wired out of the box. |
| **JDK HttpServer** | Minimal dependencies, explicit low-level control. | Drop-in replacement for an enterprise web framework. |

At evaluation time, check **documentation for the current version** compatible with your target JDK, its security/observability ecosystem, support lifecycle, and upgrade path. Do not pin framework versions in docs without an explicit version requirement or deployment target.

### 11.1. Spring Boot MVC vs. WebFlux: Do Not Pick Reactive on Instinct

If a service mostly makes blocking JDBC or legacy SDK calls, a reactive pipeline does not turn those calls nonblocking. Choosing WebFlux/Quarkus reactive requires understanding event loops vs. worker threads, backpressure, request cancellation, and blocking isolation.

For standard CRUD APIs with security/validation/transactions, Spring Boot MVC may be simpler to manage; for high-concurrency streaming with nonblocking dependencies, a reactive model may merit benchmarking. **This is an engineering hypothesis to test against your workload, not a benchmark result claimed by this article.**

### 11.2. Gateway vs. Framework Solve Different Problems

A gateway helps with:

- TLS termination and coarse-grained edge policies.
- Client-side HTTP/2 with backend HTTP/1.1 when protocol rules allow.
- Multi-service routing, basic rate limits, API keys, and request budgets.
- Centralized access logs.

A framework helps with:

- Request/DTO validation and handler/controller structure.
- Application authN/authZ and security policy integration.
- Transaction boundaries and structured API errors.
- Business- and dependency-level observability.

Both can **complement** each other. Never use a gateway to replace domain validation; never use a framework as an excuse to skip network security.

## 12. Seven-Step Decision Process Before Adding a Framework Dependency

A repeatable, reviewable decision process:

**Step 1 — Define boundaries.** List endpoints, clients, sensitive data, protocols, and deployment environments. Avoid expanding scope to "we might build everything later" without concrete requirements.

**Step 2 — Identify must-haves.** Explicitly list hard requirements like end-to-end HTTP/2, WebSocket, OIDC/RBAC, OpenAPI validation, multipart streaming, audit retention, SLOs, and compliance. One hard requirement can rule out a minimal server even with a single endpoint.

**Step 3 — Layer responsibilities.** Mark what the JDK provides, what a gateway can own, what the app must build, and what a framework supplies. Assign an owner/team to each layer.

**Step 4 — Build a minimal baseline.** Write a proof-of-concept with `HttpServer` and real input/output tests. Skip a framework if the baseline already satisfies verified requirements.

**Step 5 — Compare at least one alternative.** When scope exceeds the baseline, build an equivalent endpoint using a candidate framework/server while keeping domain logic identical. Measure complexity and failure modes, not just hello-world latency.

**Step 6 — Define exit criteria.** For example: "p99 under X ms at Y RPS, 95% of requests under Z bytes, per-tenant authZ tested, 0 unauthorized file reads, alerts have owners"; **X/Y/Z must come from product requirements**, not placeholder numbers here.

**Step 7 — Decide and record an ADR.** Document scope, assumptions, options, evidence, trade-offs, rollback, migration triggers, and review date. When new requirements arrive, update the ADR rather than endlessly patching a homegrown server.

### 12.1. Never Use a Fake Score to Justify Decisions

No universal `if (routes > 10) useFramework()` formula holds for all projects. Route count is one complexity signal, while **data sensitivity, security, protocols, and reliability** matter even more.

The first demo turns **explicit needs** into an **evaluation recommendation**, not a mandatory framework decree. That turns architecture choices into testable assumptions.

## 13. Program 1: ScopeGateDemo.java — Requirement-Driven Decisions

This program **does not start an HTTP server**. It uses Java 17 `record` and `enum` to model turning a scope review into explicit data, with no external dependencies. It intentionally classifies into three outcomes:

- `JDK_CANDIDATE`: small local use case with no signals demanding a larger stack.
- `JDK_WITH_EXPLICIT_GUARDS`: runs on a trusted network; still needs explicit auth, network policies, limits, and monitoring.
- `EVALUATE_STACK`: has requirements where the team should **evaluate** an appropriate framework/server/gateway—**not meaning the JDK minimal server is strictly incapable with custom code**.

### 13.1. Full Source

**File: `ScopeGateDemo.java`**

```java
import java.util.EnumSet;
import java.util.Set;
import java.util.stream.Collectors;

public final class ScopeGateDemo {
    enum Need {
        LOCAL_ONLY, FIXED_FEW_ROUTES, TRUSTED_NETWORK, BOUNDED_PAYLOADS,
        IDENTITY_RBAC, OPENAPI_CONTRACT, DISTRIBUTED_TRACING,
        WEBSOCKET, HTTP2_END_TO_END, LARGE_UPLOAD_STREAMING, HIGH_SLA
    }
    record Profile(String name, Set<Need> needs) {}
    enum Verdict {
        JDK_CANDIDATE, JDK_WITH_EXPLICIT_GUARDS, EVALUATE_STACK
    }

    private static final EnumSet<Need> ADVANCED = EnumSet.of(
            Need.IDENTITY_RBAC, Need.OPENAPI_CONTRACT, Need.DISTRIBUTED_TRACING,
            Need.WEBSOCKET, Need.HTTP2_END_TO_END,
            Need.LARGE_UPLOAD_STREAMING, Need.HIGH_SLA);

    static Verdict assess(Profile profile) {
        if (profile.needs().stream().anyMatch(ADVANCED::contains)) {
            return Verdict.EVALUATE_STACK;
        }
        if (profile.needs().contains(Need.TRUSTED_NETWORK)) {
            return Verdict.JDK_WITH_EXPLICIT_GUARDS;
        }
        return Verdict.JDK_CANDIDATE;
    }

    static String advancedReasons(Profile profile) {
        return profile.needs().stream()
                .filter(ADVANCED::contains)
                .map(Enum::name)
                .sorted()
                .collect(Collectors.joining(","));
    }

    private static void check(
            Profile profile, Verdict expected, String reasons) {
        Verdict actual = assess(profile);
        if (actual != expected
                || !advancedReasons(profile).equals(reasons)) {
            throw new AssertionError(profile.name() + " " + actual + " "
                    + advancedReasons(profile));
        }
        System.out.println(profile.name() + "=" + actual
                + (reasons.isEmpty() ? "" : "|" + reasons));
    }

    public static void main(String[] args) {
        check(new Profile("local_probe", EnumSet.of(
                Need.LOCAL_ONLY, Need.FIXED_FEW_ROUTES)),
                Verdict.JDK_CANDIDATE, "");
        check(new Profile("internal_tool", EnumSet.of(
                Need.FIXED_FEW_ROUTES,
                Need.TRUSTED_NETWORK, Need.BOUNDED_PAYLOADS)),
                Verdict.JDK_WITH_EXPLICIT_GUARDS, "");
        check(new Profile("public_api", EnumSet.of(
                Need.IDENTITY_RBAC,
                Need.OPENAPI_CONTRACT, Need.DISTRIBUTED_TRACING)),
                Verdict.EVALUATE_STACK,
                "DISTRIBUTED_TRACING,IDENTITY_RBAC,OPENAPI_CONTRACT");
        check(new Profile("realtime_product", EnumSet.of(
                Need.WEBSOCKET, Need.HTTP2_END_TO_END, Need.HIGH_SLA)),
                Verdict.EVALUATE_STACK,
                "HIGH_SLA,HTTP2_END_TO_END,WEBSOCKET");
        System.out.println("scopeChecks=4/4");
    }
}
```

### 13.2. Compile/Run

```bash
javac --release 17 -encoding UTF-8 ScopeGateDemo.java
java ScopeGateDemo
```

**Exact stdout verified on JDK 24:**

```text
local_probe=JDK_CANDIDATE
internal_tool=JDK_WITH_EXPLICIT_GUARDS
public_api=EVALUATE_STACK|DISTRIBUTED_TRACING,IDENTITY_RBAC,OPENAPI_CONTRACT
realtime_product=EVALUATE_STACK|HIGH_SLA,HTTP2_END_TO_END,WEBSOCKET
scopeChecks=4/4
```

### 13.3. Explanation and Limitations

**`local_probe`** uses localhost only with few routes, making it a candidate for the JDK minimal server. This verdict does not mean the service is ready for the public Internet.

**`internal_tool`** still serves network clients (even inside a trusted network) and thus requires explicit guardrails: network access control, appropriate auth, body quotas, timeouts, and logging. "Trusted network" **does not mean "every request is trusted"**.

**`public_api`** requires identity/RBAC, an API contract, and distributed tracing, warranting evaluation of a supporting stack. You might pick a framework or gateway + app combination, rather than claiming one short handler fulfills all three requirements.

**`realtime_product`** requires WebSockets, end-to-end HTTP/2, and a high SLA. Default JDK `HttpServer` does not offer that protocol stack out of the box, requiring explicit evaluation.

**`EVALUATE_STACK` does not automatically choose Spring/Quarkus/Netty or declare benchmark results.** This rule simply illustrates a **scope-gating process**. For real products, swap in your own `Need` values and criteria backed by cost and operational evidence rather than copying this classifier as an immutable company policy.

## 14. Program 2: HttpBoundaryProbeDemo.java — Proving JDK Scope via Real HTTP

This program uses **`HttpServer` and `HttpClient`, both built into JDK 17+**. It opens an HTTP socket on **loopback only**, lets the OS assign the port, and makes no Internet connections. It intentionally narrows business scope:

- `GET /health` returns a plain-text UTF-8 status.
- `POST /api/echo` accepts up to **32 bytes** for the demo and echoes them back.
- All other paths return 404.
- Wrong HTTP methods return 405 with `Allow: POST`.
- Blocks literal-prefix traps like `/healthcheck` or `/api/echoExtra` via exact raw-path checks.
- Sets client timeouts, a 2-thread executor, and `finally` shutdown.
- Does not pretend to offer JSON mapping, auth, OpenAPI, WebSockets, or distributed tracing.

### 14.1. Full Source

**File: `HttpBoundaryProbeDemo.java`**

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class HttpBoundaryProbeDemo {
    private static final int MAX_INPUT_BYTES = 32;

    static void reply(HttpExchange e, int code, String text) throws IOException {
        byte[] data = text.getBytes(StandardCharsets.UTF_8);
        e.getResponseHeaders().set("Content-Type", "text/plain; charset=utf-8");
        e.getResponseHeaders().set("X-Content-Type-Options", "nosniff");
        e.sendResponseHeaders(code, data.length == 0 ? -1 : data.length);
        try (var out = e.getResponseBody()) {
            out.write(data);
        }
    }

    static boolean method(HttpExchange e, String expected) throws IOException {
        if (expected.equals(e.getRequestMethod())) return true;
        e.getResponseHeaders().set("Allow", expected);
        reply(e, 405, "method-not-allowed");
        return false;
    }

    static void health(HttpExchange e) throws IOException {
        try (e) {
            if (!"/health".equals(e.getRequestURI().getRawPath())) {
                reply(e, 404, "path-not-found");
            } else if (method(e, "GET")) {
                reply(e, 200, "sẵn-sàng");
            }
        }
    }

    static void echo(HttpExchange e) throws IOException {
        try (e) {
            if (!"/api/echo".equals(e.getRequestURI().getRawPath())) {
                reply(e, 404, "path-not-found");
                return;
            }
            if (!method(e, "POST")) return;
            byte[] content;
            try (var input = e.getRequestBody()) {
                content = input.readNBytes(MAX_INPUT_BYTES + 1);
            }
            if (content.length > MAX_INPUT_BYTES) {
                reply(e, 413, "payload-too-large");
            } else {
                reply(e, 200, "echo:"
                        + new String(content, StandardCharsets.UTF_8));
            }
        }
    }

    static void noRoute(HttpExchange e) throws IOException {
        try (e) {
            reply(e, 404, "path-not-found");
        }
    }

    static HttpResponse<String> get(
            HttpClient client, String base, String path) throws Exception {
        return client.send(HttpRequest.newBuilder(URI.create(base + path))
                .timeout(Duration.ofSeconds(5)).GET().build(),
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }

    static HttpResponse<String> post(HttpClient client, String base,
                                     String path, String body)
            throws Exception {
        return client.send(HttpRequest.newBuilder(URI.create(base + path))
                .timeout(Duration.ofSeconds(5))
                .POST(HttpRequest.BodyPublishers.ofString(
                        body, StandardCharsets.UTF_8)).build(),
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }

    static void check(String label, int code, String text,
                      HttpResponse<String> response) {
        if (response.statusCode() != code || !text.equals(response.body())) {
            throw new AssertionError(label + " expected=" + code + "|"
                    + text + ", got=" + response.statusCode()
                    + "|" + response.body());
        }
        System.out.println(label + "=" + code + "|" + text);
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        server.setExecutor(executor);
        server.createContext("/health", HttpBoundaryProbeDemo::health);
        server.createContext("/api/echo", HttpBoundaryProbeDemo::echo);
        server.createContext("/", HttpBoundaryProbeDemo::noRoute);
        try {
            server.start();
            String base = "http://localhost:" + server.getAddress().getPort();
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(5)).build();
            check("health", 200, "sẵn-sàng",
                    get(client, base, "/health"));
            check("healthQuery", 200, "sẵn-sàng",
                    get(client, base, "/health?format=text"));
            check("literalPrefix", 404, "path-not-found",
                    get(client, base, "/healthcheck"));
            check("caseSensitive", 404, "path-not-found",
                    get(client, base, "/HEALTH"));
            check("echoUnicode", 200, "echo:Chào 😀",
                    post(client, base, "/api/echo", "Chào 😀"));
            check("inputLimit", 413, "payload-too-large",
                    post(client, base, "/api/echo", "a".repeat(33)));
            check("echoPrefix", 404, "path-not-found",
                    post(client, base, "/api/echoExtra", "x"));
            HttpResponse<String> badMethod = get(client, base, "/api/echo");
            check("wrongMethod", 405, "method-not-allowed", badMethod);
            if (!"POST".equals(
                    badMethod.headers().firstValue("Allow").orElse(""))) {
                throw new AssertionError("Missing Allow header");
            }
            System.out.println("allowHeader=PASS");
            check("unknownRoute", 404, "path-not-found",
                    get(client, base, "/api/missing"));
            System.out.println("httpChecks=10/10");
        } finally {
            server.stop(0);
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

### 14.2. Compile/Run

```bash
javac --release 17 -encoding UTF-8 HttpBoundaryProbeDemo.java
java HttpBoundaryProbeDemo
```

**Exact stdout verified on JDK 24:**

```text
health=200|sẵn-sàng
healthQuery=200|sẵn-sàng
literalPrefix=404|path-not-found
caseSensitive=404|path-not-found
echoUnicode=200|echo:Chào 😀
inputLimit=413|payload-too-large
echoPrefix=404|path-not-found
wrongMethod=405|method-not-allowed
allowHeader=PASS
unknownRoute=404|path-not-found
httpChecks=10/10
```

**10 real HTTP checks PASS** plus a summary line, totaling **11 lines of stdout**. The client sends HTTP requests over loopback to the same-process server with no Internet traffic, database, or framework dependencies. Compiled cleanly with `--release 17` and executed on JDK 24.

### 14.3. What Do These Results Prove — and NOT Prove?

**Proven:**

- The JDK server creates contexts and returns real HTTP responses.
- Literal prefix traps require exact-path validation.
- Query strings do not alter context matching.
- Path matching is case-sensitive.
- Unicode HTTP response bodies encode cleanly to UTF-8 byte lengths.
- Handlers can cap bodies at 32 bytes and return 413.
- Disallowed methods receive 405 and an `Allow` header.
- Server/executor clean up inside `finally`.

**NOT proven:**

- Secure authentication/authorization is in place.
- Protection against all path normalization/encoded-slash attacks.
- HTTP/2 or WebSocket support.
- Meeting specific p95/p99/SLO targets.
- Resistance to DDoS, long-lived uploads, Slowloris, or request smuggling.
- Comprehensive tracing, metrics, dashboards, and alerting.
- Readiness for an Internet-facing production deployment.

The value of this demo is **highlighting the gap between a working endpoint and a production-ready API**. As scope expands, a new suite of controls must be built or adopted from an ecosystem.

## 15. Planning Upgrades Without Locking Business Logic

Never put all business logic inside `HttpHandler.handle`:

```java
// Illustrative anti-pattern:
// Handler parses JSON, authenticates user, queries DB,
// applies discount rules, sends emails, retries, and serializes response.
server.createContext("/orders", exchange -> {
    // Hundreds of lines of business + HTTP mixed together.
});
```

This snippet is an illustrative anti-pattern, not a standalone program. When switching frameworks, you would have to rewrite business logic or keep HTTP-coupled handler classes.

Instead, structure as:

```text
domain/
  Order.java
  PriceRule.java
application/
  OrderService.java          <- does not import com.sun.net.httpserver
  OrderRepository.java       <- interface
adapters/
  http-jdk/
    OrderHttpHandler.java    <- decode/validate/request/response
  http-framework/
    OrderController.java     <- swappable adapter later
infrastructure/
  OrderRepositoryJdbc.java   <- DB implementation
```

This is an **architectural diagram**, not a list of user repo files. Keep domain/application methods taking typed inputs and returning typed outputs or results/errors independent of `HttpExchange`. When migrating to Spring/Quarkus/Jakarta REST, the HTTP adapter changes while business rules remain intact.

### 15.1. Endpoint-by-Endpoint "Strangler" Migration

When an existing JDK server outgrows its scope:

1. Freeze the API contract and status/error semantics per route.
2. Write integration/contract tests using `HttpClient`.
3. Extract business services, repositories, and transport parsing.
4. Stand up the new application starting with complex routes.
5. Have a gateway route migrated endpoints to the new stack while keeping others temporarily on the JDK server.
6. Monitor latency/error rates, compare response semantics, and keep rollback ready.
7. Move additional routes by capability/owner without a needless big-bang rewrite.
8. Retire custom middleware once replaced by the framework, avoiding duplicate auth/logging paths.

Never maintain two auth/permission implementations yielding different results during migration: test contract and authorization consistency before shifting traffic.

## 16. Estimating Total Cost of Ownership Instead of Guessing "Light" vs. "Heavy"

Compare **total cost of ownership (TCO)**:

```text
TCO = build cost
    + security testing cost
    + operations/observability cost
    + dependency upgrade cost
    + onboarding/team handoff cost
    + future incident and migration cost
```

In small projects, JDK `HttpServer`'s minimal dependencies can keep TCO low. In multi-API/public-client projects, hand-rolling JWT/Jackson-style binding, RBAC, OpenAPI, validation, observability, retries, and middleware drives TCO sharply upward.

Conversely, picking a large framework for a single health check adds:

- Build plugins and BOM/dependency management.
- Security/actuator/configuration defaults that must be audited.
- Framework upgrade cadence and vulnerability scans.
- Memory/startup footprint (measure empirically rather than guessing).
- Team-specific operational knowledge.

**There is no universal answer.** A short ADR with verifiable assumptions is far more valuable than a list claiming "framework X is fastest."

## 17. Decision Matrix to Copy into an ADR

Turn *each row* into a question with an owner and evidence:

| Criterion | Data to Gather | When to Evaluate a Framework/Server? |
| --- | --- | --- |
| API Scope | Route count, methods, schemas, versioning, contracts. | Many route constraints/DTOs/error rules causing duplication. |
| Protocols | HTTP/1.1, HTTP/2, WebSocket, SSE, gRPC. | Native protocol support required beyond JDK minimal APIs. |
| Security | AuthN/authZ, tokens, tenant isolation, CORS/CSRF. | Complex security logic, compliance/audit/identity integrations. |
| Data | JSON, multipart, large files, transaction boundaries. | Custom parser/validation/streaming grows large or edge-case heavy. |
| Load | RPS, peak, p95/p99, concurrency, max payload. | PoC shows saturation/latency breaching SLOs. |
| Operations | Metrics/tracing/probes/shutdown/deployment. | Standardized instrumentation and lifecycle needed. |
| Staffing | Team skillset, on-call, number of contributing teams. | Ownership and review of a custom framework become unsustainable. |
| Dependencies | Licenses, CVEs, support windows, upgrade policies. | Self-maintenance cost vs. evaluated framework candidates. |
| Exit Path | Endpoint contracts, migration/rollback. | Need to swap transport without rewriting domain logic. |

**Do not set arbitrary deadlines or numeric thresholds without product context**. In the ADR, record measurement sources, sample sizes, load profiles, cloud/VM specs, and review dates.

### 17.1. Short ADR Example

```text
Decision: KEEP JDK HttpServer for loopback diagnostics.
Scope: GET /health and GET /info; accepts no user data.
Constraints: bind loopback; bounded request length; non-public.
Security: no user credentials, no sensitive bodies; patch JDK regularly.
Operations: status logging, stop in shutdown hook, CI endpoint tests.
Re-evaluation triggers: adding public clients, user auth, uploads, WebSockets,
                        OpenAPI contracts, or multi-replica SLOs.
Alternatives: JDK + gateway; Spring Boot MVC; Quarkus REST.
Evidence: JDK 17 integration tests, threat model, measured peak load.
Review: upon scope or security requirement changes.
```

This is a **decision template**, not a finalized decision for any specific system.

## 18. Common Conceptual Mistakes

| Mistake | Why It Is Wrong | Correct Response |
| --- | --- | --- |
| "JDK has `HttpServer` so it's production-ready." | Minimal API lacking many integrations and default controls. | Define SLOs/security/operability first. |
| "`HttpServer` is legacy." | Public API still supported in current JDKs. | Use where it fits. |
| "Few endpoints means secure." | Even one upload/auth endpoint can pose severe risk. | Assess data and trust boundaries. |
| "Many endpoints require Spring." | Endpoint count alone is not decisive. | Measure complexity/ops and use cases. |
| "Setting `backlog=100` allows 100 concurrent requests." | Backlog is the TCP accept queue. | Design executors/backpressure separately. |
| "Virtual threads automatically add HTTP/2 support." | Threads and protocol stacks are separate. | Choose a protocol stack matching requirements. |
| "Gateway auth means the backend needs no permission checks." | Resource/tenant authorization is a business concern. | Enforce on the backend against real data. |
| "CORS blocks all unwanted clients." | CORS is a browser policy, not auth. | Implement authentication/network controls. |
| "WebSocket is just a streamed HTTP body." | Has distinct upgrade/framing/ping-pong/subprotocols. | Use a real WebSocket-capable server. |
| "`HttpClient` supports HTTP/2 so `HttpServer` must too." | `java.net.http.HttpClient` is a **client**, proving nothing about server support. | Read server API/protocol docs. |
| "Router `/api` only matches `/api/...`." | Literal prefix also matches `/api2`. | Segment boundary / exact validation. |
| "HTTP frameworks automatically bound input size and rate limits everywhere." | Defaults vary by stack and may be insufficient. | Verify quotas and run abuse tests. |
| "Using Spring/Quarkus means no threat model is needed." | Security misconfigurations still happen. | Threat model, tests, patches, audits. |
| "Fast hello-world benchmark means SLO is met." | Real business workloads differ. | Benchmark real data and failure modes. |
| "Adopting a framework requires rewriting the whole domain." | Transport should not couple business logic. | Adapter boundaries / per-route migration. |
| "Switching frameworks fixes DB bottlenecks." | Bottlenecks may lie in DB/network/serialization. | Profile end-to-end first. |
| "Using OpenAPI just means adding a YAML file." | Must maintain real contract validation/versioning. | Consumer-driven tests and schema ownership. |
| "Using HTTPS covers auth." | TLS encryption differs from user identity/RBAC. | Build authN/authZ per business rules. |
| "Health endpoint returning 200 means service is ready." | Dependencies/state may not be ready. | Separate liveness and readiness per SLO. |
| "Framework RAM overhead is always worse than DIY." | Costs must be measured against real constraints. | Compare benchmark and ops TCO. |

## 19. Final Checklist Before Locking In Technology

- [ ] Clearly documented in-scope and out-of-scope items?
- [ ] Identified clients/trust boundaries and data classification?
- [ ] Confirmed protocol requirements: HTTP/1.1, HTTP/2, WebSocket, gRPC, SSE?
- [ ] Defined API contracts, validation, and error model?
- [ ] Specified authN/authZ, tenant isolation, and TLS requirements?
- [ ] Established request/response size budgets, timeouts, and rate limits?
- [ ] Chosen needed metrics/tracing/logging/health/readiness probes?
- [ ] Measured expected workload and defined SLO/p99/failure budgets?
- [ ] Proven whether default JDK `HttpServer` fits or does not fit the use case?
- [ ] Separated edge-gateway duties from application business duties?
- [ ] Evaluated at least one framework/server candidate if scope is complex?
- [ ] Checked version compatibility, JDK/providers, and security advisories?
- [ ] Avoided using route count as the sole decision rule?
- [ ] Run a PoC/benchmark with representative domain workloads and traffic?
- [ ] Handled overload, graceful shutdown, client disconnects, and I/O cleanup?
- [ ] Kept business logic independent of `HttpExchange`/framework controllers?
- [ ] Assigned owners and policies for upgrades, certificates, and CVE response?
- [ ] Recorded an ADR with risks, assumptions, alternatives, and acceptance criteria?
- [ ] Defined re-evaluation triggers when new scope emerges?

## 20. Practice Exercises

**A — Local probe.** Pick a use case with a single `GET /health` on loopback. List three risks if the bind address were accidentally changed to `0.0.0.0`.

**B — Prefix trap.** In the demo, change `"/health"` to route `"/api"` and request `/api2`. Analyze why the router matches and why the handler must check exact paths.

**C — Path distinction.** Send requests with `%2F`, `%2e`, or encoded segments to a localhost test. Define raw vs. decoded path policies before binding resource IDs.

**D — Body quota.** Change `MAX_INPUT_BYTES=32` to 8. Test 8/9 ASCII bytes and Vietnamese input whose UTF-8 byte length exceeds character length.

**E — Method policy.** Add `PUT` for a new route. If unsupported, return 405 and an `Allow` header.

**F — HTTPS.** List the responsibilities of `HttpsServer + HttpsConfigurator` vs. reverse-proxy TLS termination, including certificate rotation and client trust.

**G — Public API.** Assume a product requires OIDC login, per-tenant RBAC, OpenAPI, and tracing. Fill out an ADR matrix: what does the gateway handle vs. the application/framework?

**H — WebSocket.** If browsers require real-time bidirectional communication, compare SSE, WebSockets, and polling based on transport semantics rather than treating chunked output as WebSockets.

**I — End-to-end HTTP/2.** A gateway accepts HTTP/2 and calls an HTTP/1.1 backend. When is that sufficient, and when must the application natively support H2?

**J — Benchmark.** Pick team target RPS and p99 figures; build ramp-up + burst tests and profile CPU/heap/thread saturation without using demo data as benchmarks.

**K — Observability.** Add correlation IDs, error histograms, and a separate `/readyz`; never log `Authorization` headers or request bodies containing secrets.

**L — Migration.** Extract business methods out of `HttpExchange`, build a new framework adapter while keeping domain tests intact, and compare response contracts.

**M — Security tests.** For multi-tenant requirements, design tests proving a user in tenant A cannot read/write tenant B's resources regardless of gateway or framework choice.

**N — ADR.** Write a one-page engineering decision comparing JDK-only, JDK+gateway, and framework/server, including assumptions, benchmarks, security ownership, and rollback.

## 21. Self-Check Questions

**1. Is `HttpServer` a deprecated legacy API?** — No. It remains supported; its design scope is a minimal HTTP server.

**2. What does Oracle documentation say the default JDK `HttpServer` suits best?** — Simple usages like local testing, development, and debugging; not intended as a full-featured high-performance HTTP server.

**3. When does a minimal server still make sense?** — When the use case is small/fixed, trust boundaries are clear, and guardrails are verifiable and maintainable.

**4. Do you automatically need a framework just because there are over 10 routes?** — No. Route count is not an isolated rule; evaluate security, protocols, ops, and complexity.

**5. What bug can longest literal prefix cause?** — `"/hello"` matches `"/helloworld"`; exact-path or segment-boundary checks are needed.

**6. Does the HTTP method determine context matching?** — No. Handlers/filters must verify the method.

**7. Does `responseLength` `0` mean empty body?** — No. It means chunked; `-1` means no body.

**8. Can `String.length()` serve as fixed response byte count for UTF-8?** — No. Use `getBytes(UTF_8).length`.

**9. Does gateway TLS replace per-resource authorization?** — No. Business authZ still belongs to the application or an integrated policy engine.

**10. Do Spring/Quarkus guarantee a secure app automatically?** — No. Frameworks supply tools that still must be configured, tested, and patched properly.

**11. Does HTTP/2 in `HttpClient` prove `HttpServer` supports server-side HTTP/2?** — No. Those are two different APIs and roles.

**12. Can streaming/multipart be handled with custom code?** — Yes, though size/timeout/limit/parser correctness can raise TCO and requires evaluation.

**13. When switching frameworks, which code should stay intact?** — Domain/application logic and tests decoupled from HTTP adapters.

**14. Does `ScopeGateDemo` automatically decide to buy/adopt a framework?** — No. It only flags when evaluating a stack is warranted based on explicit needs.

**15. Does the HTTP demo prove production security/performance?** — No. It proves 10 HTTP behaviors on JDK 24 loopback, not full SLOs or production security.

**16. What changes with `HttpExchange` attributes starting in JDK 26?** — Per-exchange by default in the JDK provider; context state uses `getHttpContext().getAttributes()`.

## 22. Current Official References

- [Oracle — jdk.httpserver module, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/module-summary.html): minimal HTTP server scope, provider, configuration, and attribute changes.
- [Oracle — HttpServer, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): `createContext`, longest literal prefix, bind/backlog, executor, and stop.
- [Oracle — HttpExchange, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): request-response lifecycle, byte length, chunked/no-body, close, and headers.
- [Oracle — HttpContext, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpContext.html): context, filters/authenticator, and attributes.
- [Oracle — Filter, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/Filter.html): `Filter.beforeHandler`/`afterHandler`, filter chains.
- [Oracle — HttpsServer, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsServer.html): HTTPS server and `HttpsConfigurator`.
- [Oracle — HttpServer, Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): `--release 17` compatibility of examples.
- [Oracle — HttpClient, Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): standard JDK client used for loopback testing.
- [Spring Boot — Web Applications](https://docs.spring.io/spring-boot/reference/web/index.html): MVC/WebFlux and embedded web servers, current documentation.
- [Spring Boot — Production-ready Features/Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html): health, metrics, management endpoints; requires exposure/security configuration.
- [Quarkus — Writing REST services](https://quarkus.io/guides/rest/): Quarkus REST and execution model, current documentation.

**Conclusion:** Do not choose a framework by intuition or line count alone. Establish **real needs, security boundaries, protocols, SLOs, operations, and ownership**; use JDK `HttpServer` when scope is small and controlled, add a gateway where layer boundaries fit, or evaluate a full framework/server when complexity genuinely warrants it. Keep business code decoupled from `HttpHandler` so today's choice never locks in tomorrow's architecture.
