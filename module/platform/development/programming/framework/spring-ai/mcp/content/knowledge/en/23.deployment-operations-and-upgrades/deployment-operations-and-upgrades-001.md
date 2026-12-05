# Packaging STDIO and HTTP Servers by Runtime Environment

> **Learning Objective:** Learn how to select and package a **Spring AI MCP Server running STDIO** as a subprocess launched by a Host, and an **MCP Server running Streamable HTTP** as a network service deployable via JAR or container. After this lesson, you will be able to design local/test/staging/production configurations, isolate the `stdout` channel, build reproducible artifacts, manage secrets and permissions, configure reverse proxies/health checks, handle shutdown, test Client–Server compatibility, and plan releases and rollbacks.

**Context:** This lesson belongs to the **Deployment, Operations, and Upgrades** chapter of the **SPRING_AI_MCP** module. In this module, Spring AI applies the Model Context Protocol (MCP) so AI can access **tools, resources, and prompts** through a unified contract; it covers creating Servers/Clients, integrating `ChatClient`, choosing transports, controlling access permissions, and testing errors when invoking tools. The focus here is moving an **MCP Server** from source code to runtime environments properly. A Server whose tools work inside an IDE does not prove it is ready for distribution to desktop, CI, or Kubernetes.

**Version Convention:** The Spring AI/MCP Java SDK ecosystem and starter/property names may change. Configurations marked as **application-defined** are not official properties; starter dependency examples must be verified against **pinned dependency versions** and real integration tests. Image names, URLs, paths, namespaces, and resource figures in this lesson are **hypothetical for learning purposes**, not production configurations guaranteed to fit every project.

## 1. One Tool Catalog, Two Very Different Deployment Models

Suppose the application provides the following tools:

```text
catalog_find_product(query, limit)
catalog_get_stock(sku)
orders_get_status(orderId)
```

In terms of the MCP contract, the Host may want to see the same list of tools. However, there are two operational paths:

```mermaid
flowchart TD
    H["Spring AI Host / MCP Client"] --> D{"Select transport"}
    D -->|"STDIO"| P["Spawn child process<br/>java -jar mcp-stdio.jar"]
    P -->|"stdin / stdout"| S1["Local MCP Server<br/>process lifecycle"]
    D -->|"Streamable HTTP"| G["HTTPS / gateway / load balancer"]
    G --> S2["HTTP MCP Server<br/>Spring Boot application"]
    S2 --> B["Backend API / database"]
    S1 --> B
```

**STDIO:** The Host opens a process and exchanges JSON-RPC messages over pipes. No network port needs to be opened for Client–Server communication. The artifact must have an entrypoint that runs as a child process; `stdout` is the protocol channel.

**Streamable HTTP:** The Server receives HTTP requests at an MCP endpoint. The artifact usually runs as a Spring Boot web application or container service; it requires managing ports, TLS, auth, proxies, routing, readiness, and scaling.

**The two modes do not merely differ by a URL.** They differ in **process ownership, security boundary, failure modes, observability, and how they are stopped and restarted**.

### 1.1. Quick Decision Table

| Criterion | STDIO Server | Streamable HTTP Server |
| --- | --- | --- |
| Execution location | Usually on the same machine or runtime as the Host. | Can run on a remote server/container/cluster. |
| Connection | Child process `stdin/stdout`. | HTTP(S) requests and responses/streams. |
| Who starts it? | MCP Client/Host or a launcher controlled by the Host. | Service manager, container runtime, Kubernetes, deployment system. |
| Discovery | Client initializes and runs `tools/list` over the pipe. | Client initializes and runs `tools/list` over the HTTP transport. |
| Log stream | **stderr**, avoiding stdout noise. | stdout/stderr container logs can be used normally because MCP goes over HTTP. |
| MCP transport authentication | Usually relies on OS/process trust; separate downstream auth if needed. | OAuth/bearer and network security per Server profile, when configured. |
| Scaling | Manage process count per Host instance; lifecycle limits. | Replicas, load balancing, session strategy, backend capacity. |
| Health/readiness | Spawn + initialize + process/protocol check. | Health endpoint + MCP contract smoke test. |
| Failure | Process exit, EOF, broken pipe, stdout noise. | 401/403, 429, 502/503, TLS, proxy, network partition, stream timeout. |
| Typical packaging | Executable JAR, native binary, or container run with `-i` without TTY. | Executable JAR, OCI image, and service deployment. |

### 1.2. Environment Selection Examples

- **Personal IDE/desktop:** STDIO is often convenient when the Server needs local tools and the Host has permission to run child processes.
- **Internal service shared across multiple Hosts:** Streamable HTTP is suitable for centralized management, gateway protection, and scaling with traffic.
- **Environments where the Host cannot spawn processes:** HTTP is usually easier to deploy; do not force STDIO over infrastructure that does not support pipe management.
- **Data systems with per-user/tenant authorization:** Both models require proper identity and authorization design. HTTP is not automatically safer if it exposes sensitive tools; STDIO is not automatically safe just because it runs locally.

## 2. Decisions to Lock Down Before Building

Before writing a `Dockerfile` or `application.yml`, define:

1. **Functional contract:** List of tools/resources/prompts, schemas, error semantics, side effects.
2. **Dependency set:** Spring Boot, Spring AI, MCP Java SDK, JDK, transitive dependencies, and supported protocol versions.
3. **Transport:** STDIO, Streamable HTTP, or a legacy transport requiring a transition phase.
4. **Identity:** Process identity, user/session context, service account, OAuth issuer/audience/scope, tenant isolation.
5. **Backing environment:** Local filesystem, backend API, database, message queue, or tool executable.
6. **Runtime:** Java fat JAR, native executable (if supported), container runtime, VM, or Kubernetes.
7. **Lifecycle:** Who starts/stops it, shutdown deadline, crash recovery, session strategy.
8. **Capacity:** CPU/RAM, number of requests/processes, concurrency, rate/quota, input/output limits.
9. **Operations:** Logs, metrics, traces, readiness, alerting, patching/rollback.
10. **Compatibility:** Existing MCP Client versions and gradual upgrade path.

Do not immediately package a "do-it-all" JAR only to discover later that one profile **accidentally enables both the HTTP endpoint and STDIO**, exposing an internal-only tool onto the network.

### 2.1. Application-Controlled Deployment Manifest

Example of a **design specification**, not a standard MCP manifest:

```yaml
service: catalog-mcp
artifactVersion: 1.8.0
javaRuntime: "21"
protocolTransports:
  - stdio
  - streamable-http
tools:
  - catalog_find_product
  - catalog_get_stock
runtimeProfiles:
  dev: stdio
  integration-test: stdio
  staging: streamable-http
  prod: streamable-http
security:
  httpAuthenticationRequired: true
  leastPrivilegeBackends: true
operational:
  gracefulShutdown: true
  contractSmokeTests: true
```

These values are **example decisions**. You can choose STDIO in production or HTTP locally if the use case calls for it. There is no rule in MCP that says "STDIO is only for dev".

## 3. Structuring Source Code to Avoid Duplicating Business Logic

Both transports can share the tool contract and business services:

```text
catalog-domain/
  ProductCatalogService
  ProductRecord
  BusinessAuthorization

catalog-mcp-contract/
  ToolNames + input/output contract
  JSON Schema validation policy

catalog-mcp-stdio-app/
  Spring Boot / MCP STDIO entrypoint
  stdout-safe logging configuration

catalog-mcp-http-app/
  Spring Boot / MCP Streamable HTTP entrypoint
  HTTP security + web/server runtime
```

The diagram above illustrates **logical modules**; it does not require every project to use four actual Maven/Gradle modules. A monorepo can use modules, source sets, or two application artifacts. What matters is:

- Business services do not depend directly on `System.in`/`System.out` or an HTTP controller.
- Each transport has a clear entrypoint/lifecycle and logging setup.
- Tool contracts are tested identically across both adapters.
- Side-effecting tools are never accidentally registered on an unintended transport or profile.
- A transport startup failure must not silently fall back to another transport that alters the security boundary.

### 3.1. One Codebase – Two Binaries vs. One Binary – Multiple Profiles?

| Option | Advantages | Risks |
| --- | --- | --- |
| **Two separate artifacts** (STDIO JAR, HTTP JAR) | Explicit runtime surface/exposed capabilities, separate dependency footprint. | Requires managing shared contract versioning and multi-artifact build pipelines. |
| **One artifact, two non-overlapping profiles** | Easy to share business code; single artifact to sign and distribute. | Wrong profile could start the wrong transport or expose an HTTP port. |
| **One process enabling both STDIO and HTTP** | Can serve specialized use cases. | Complex lifecycle/auth, stdout/logging, isolation, risk of unintended exposure. |

For sensitive tools, **two artifacts** or a single binary with **fail-fast mode validation** is generally preferred to ensure only the intended transport is enabled.

### 3.2. Do Not Automatically Turn `@Tool` into an Unapproved Endpoint

Spring AI provides mechanisms to declare tools via annotations/providers, and MCP Server starters can expose tools based on version configuration. However, marking a Java method as a tool **does not mean** every profile is allowed to advertise that method.

Design an explicit allowlist:

```text
STDIO catalog tool set:
  catalog_find_product
  catalog_get_stock

HTTP catalog tool set:
  catalog_find_product
  catalog_get_stock

Privileged admin tools:
  NOT exposed by default
```

When changing environments, inspect the **actual `tools/list`** rather than just looking at method names in source code.

## 4. Java Artifacts: Executable JAR and Runtime

Spring Boot typically supports creating executable JARs containing application classes and dependencies via its build plugin. A release pipeline can look like:

```text
Source commit
    → resolve locked dependencies
    → unit + contract tests
    → build executable JAR
    → verify JAR content/manifest
    → spawn or run HTTP smoke tests
    → checksum/sign/SBOM
    → publish artifact registry
```

### 4.1. Why Not Distribute "the Entire Build Directory"?

A JAR containing only compiled classes without **packaging runtime dependencies** may run in an IDE yet fail on someone else's machine:

```text
Error: Could not find or load main class ...
NoClassDefFoundError: ...
```

For a Spring Boot executable JAR, ensure the proper plugin/packaging, main class, and runtime JDK. Do not assume `java -jar` works on any JAR just because it ends in `.jar`.

### 4.2. Maven Example (Illustrating Build Plugin Scope)

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-maven-plugin</artifactId>
    </plugin>
  </plugins>
</build>
```

This snippet only illustrates the **Spring Boot packaging plugin**. A real project needs the appropriate parent/BOM, repositories, and dependency declarations; you cannot infer which Spring AI MCP starter artifact is chosen from this snippet alone. With Gradle, the corresponding capability typically comes from the Spring Boot plugin and the `bootJar` task.

### 4.3. JDK Consistency

For example:

```text
Compile with Java 21
Run with Java 21-compatible runtime
```

If built with a newer bytecode version while deployment uses an older runtime:

```text
UnsupportedClassVersionError
```

Tests must run **on the same runtime JDK as the target environment**, not just the developer's JDK. Specify the `amd64`/`arm64` architecture if native libraries or custom-built images are involved.

### 4.4. Native Executables: Choose with Verification

Spring Boot/Spring AI may support AOT/native compilation depending on dependencies and versions, but **not every MCP transport, reflection/serialization path, or native library works unmodified by default**. When considering a GraalVM native image:

1. Verify AOT support across Spring Boot, Spring AI, the MCP SDK, and adapters.
2. Test JSON-RPC serialization/deserialization, tool discovery, reflection, and resource loading.
3. Test SSL/truststore/crypto, STDIO UTF-8, and HTTP streaming.
4. Evaluate startup time, memory, binary size, build complexity, and platform support.
5. Keep a rollback path to the JVM artifact if the native path fails.

Do not make native builds the default requirement for this lesson; an executable JAR is the easier-to-test baseline.

## 5. Packaging an STDIO MCP Server: The Process Is the Product

An STDIO MCP Server must start cleanly when the Host launches the executable and must satisfy three conditions:

1. **Read JSON-RPC from stdin**.
2. **Write only JSON-RPC to stdout**.
3. **Use stderr for logs and diagnostics**.

```mermaid
flowchart LR
    H["MCP Client / Host"] -->|"write stdin"| P["java -jar catalog-mcp-stdio.jar"]
    P -->|"write stdout: JSON-RPC"| H
    P -->|"write stderr: logs"| L["Log collector / Host stderr drain"]
    P -->|"backend access"| B["Catalog API"]
```

Here, `stdout` is the **protocol channel**, not an application console. Even a single `Starting Spring Boot...` banner on stdout can break the handshake.

### 5.1. Profile for STDIO

Example `application-stdio.yml`:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: off

# Specific MCP server transport configuration must follow
# the starter + MCP Java SDK version pinned by the project.
# DO NOT assume web-application-type: none automatically enables MCP STDIO.
```

`web-application-type: none` avoids starting a web application context when the program only runs STDIO. `banner-mode: off` eliminates one common source of stdout noise; it **does not automatically reconfigure every logger**.

If you want two separate launchers, one launcher can enforce non-web mode:

```java
// Entry point for an STDIO-only application.
// MCP Server beans/transport wiring must still be provided
// by the starter or configuration matching the specific version.
import org.springframework.boot.Banner;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.SpringApplication;

public final class StdioCatalogApplication {
    public static void main(String[] args) {
        SpringApplication app =
                new SpringApplication(StdioCatalogConfiguration.class);
        app.setWebApplicationType(WebApplicationType.NONE);
        app.setBannerMode(Banner.Mode.OFF);
        app.run(args);
    }
}
```

`StdioCatalogConfiguration` is an application-provided configuration class. This example is **not a complete MCP Server**: you still need beans/tool callbacks, the MCP STDIO transport, and lifecycle wiring per your actual dependencies. What this illustrates is a **runtime-controlled entrypoint**, rather than letting a profile accidentally start a web server.

### 5.2. Logback Must Output to stderr

Example Logback configuration equivalent to `logback-spring.xml`:

```xml
<configuration>
  <appender name="STDERR" class="ch.qos.logback.core.ConsoleAppender">
    <target>System.err</target>
    <encoder>
      <pattern>%d{HH:mm:ss.SSS} %-5level %logger - %msg%n</pattern>
    </encoder>
  </appender>
  <root level="INFO">
    <appender-ref ref="STDERR"/>
  </root>
</configuration>
```

This is a **reference configuration snippet** in the lesson, not a requirement to create an extra file. For other loggers such as Log4j2/JUL, configure the corresponding handler/appender.

**Things that must NEVER be printed to stdout:**

- Spring Boot banner or startup logs.
- `System.out.println("MCP ready")`.
- Lines like `DEBUG handled tools/list`.
- Stack traces or CLI progress printed by libraries.
- Build tool output if a launcher uses `gradle bootRun`/`mvn spring-boot:run`.
- Any text other than valid MCP JSON-RPC frames.

### 5.3. Do Not Merge stderr into stdout

In a Java launcher:

```java
ProcessBuilder builder = new ProcessBuilder(
        javaBinary, "-jar", stdioServerJar);
builder.redirectErrorStream(false);  // Keep stderr separate.
Process child = builder.start();
```

Do not call `redirectErrorStream(true)` to "make logs easier to read", because it mixes valid stderr logs into stdout and causes a **broken protocol**.

### 5.4. Do Not Use a TTY for the Protocol Stream

When running an STDIO Server inside a container or via a process manager:

- Use regular pipes; do not allocate a pseudo-TTY unless strictly required.
- A TTY may echo input, inject control characters, alter line endings, or merge channels.
- A client tested interactively in a terminal may behave differently from a real MCP Client.

To test properly, use a **real STDIO MCP Client** or a test harness with separate `stdin/stdout/stderr`, not just typing commands manually in a terminal and watching for a banner.

## 6. Host Launching an STDIO Server: Command, Args, and Environment

Configuration on the **MCP Client/Host** determines which executable is spawned. A common configuration pattern in Spring AI versions that support `stdio.connections`:

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        stdio:
          connections:
            catalog-local:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/catalog-mcp-stdio.jar"
              env:
                SPRING_PROFILES_ACTIVE: stdio
                CATALOG_API_BASE_URL: https://catalog.example.internal
```

**Compatibility note:** The structure of `spring.ai.mcp.client.stdio.connections` may vary across Spring AI releases and starter types; **check your version and verify that the Host actually spawns the right process**. This is a Client configuration for STDIO, not a Server configuration for listening on an HTTP endpoint.

### 6.1. `command` Is an Executable Path, Not an Arbitrary Shell Script

Some process execution libraries invoke `ProcessBuilder` with a command and an argument list. Correct:

```text
command = java
args = ["-jar", "/opt/mcp/catalog-mcp-stdio.jar"]
```

Error-prone:

```text
command = "java -jar /opt/mcp/catalog-mcp-stdio.jar"
args = []
```

Because the second string can be interpreted as **the name of a single executable**. If a launcher wrapper is needed, use a controlled executable/script that logs only to stderr and never takes command/args from model output or unapproved data.

### 6.2. Working Directory and Relative Paths

`java -jar catalog.jar` may work when you are inside the directory containing the JAR, yet fail when the Host is started from another folder.

Choose:

- Absolute artifact paths or paths resolved from a trusted installation directory;
- An explicit working directory if tools need to read relative paths;
- Resource files configured via validated paths/URIs;
- Never letting the model supply the JAR or executable path;
- Never relying on a developer home directory as a production default.

### 6.3. Secrets and the Child Process Environment

Environment variables can carry endpoints/config or secrets, but should be restricted:

- Pass only **the variables needed**; do not copy the entire Host environment if it contains unrelated secrets.
- Never log `ProcessBuilder.environment()` or command-line args containing passwords or access tokens.
- If the Server calls a downstream API with its own identity, grant minimal secrets or an appropriate workload identity mechanism.
- Never put secrets into `tools/call.arguments` for the model to manage.
- Run the child process with minimal OS user/permissions; protect the files and directories it accesses.

Especially for a multi-tenant Host, **an STDIO process shared across tenants** might share the same service account and cache. Isolation must be designed around real identity, not just `conversationId` or process command.

## 7. Running STDIO in a Container: Do Not Confuse `-i` with `-it`

You can package an STDIO Server as an OCI image when the Host environment has a container runtime. You need to wire stdin/stdout between the Host and the container **without allocating a TTY**.

### 7.1. Illustrative Dockerfile

```dockerfile
# Illustrative image; pin digest/version per release policy.
FROM eclipse-temurin:21-jre
WORKDIR /app

# target/catalog-mcp-stdio.jar is a verified build output.
COPY target/catalog-mcp-stdio.jar /app/catalog-mcp-stdio.jar

# Run as a non-root UID; ensure files/mounts are readable.
USER 10001:10001

ENTRYPOINT ["java", "-jar", "/app/catalog-mcp-stdio.jar"]
```

This Dockerfile only **packages an existing artifact**; it does not run a Maven build or install dependencies. The image must genuinely contain an **MCP STDIO entrypoint** configured for clean stdout.

### 7.2. Launch Command

```bash
# Do not use -t; keep stdin/stdout as pipes.
docker run --rm -i \
  --network none \
  --read-only \
  catalog-mcp-stdio:1.8.0
```

`--network none` is appropriate **only if the Server does not need downstream network access**. If the Server calls the Catalog API, controlled network egress must be granted instead of using this flag and expecting the API to remain reachable.

`--read-only` is only appropriate if the process does not need to write to the filesystem; if temp files are needed, mount a constrained writable volume or redesign. `USER 10001` can affect permissions on mounted volumes; test in the actual target runtime.

**Anti-example:**

```bash
docker run --rm -it catalog-mcp-stdio:1.8.0
```

`-t` allocates a pseudo-TTY and can corrupt/merge streams or alter framing. For MCP STDIO, **do not use a TTY** unless a specialized architecture has been thoroughly tested.

### 7.3. An STDIO Container Does Not Mean a Kubernetes Service

If you run STDIO in a container separate from the Host container, **stdin/stdout are not automatically connected between two containers** just because they live in the same Kubernetes Pod. A sidecar with a custom pipe/fifo/Unix socket bridge requires explicit lifecycle, permissions, and contract design; it is not a built-in feature of a Kubernetes Service.

When a Server needs to be shared across multiple Pods/Hosts, **Streamable HTTP is usually simpler** than trying to turn STDIO into a network service through a custom bridge.

## 8. Packaging an HTTP MCP Server: A Web Service with an MCP Contract

With Streamable HTTP, an MCP Server typically runs inside a Spring Boot web runtime that routes to the MCP endpoint:

```text
Spring AI Host / MCP Client
     │
     └── HTTPS request, e.g. POST /mcp
              │
        Ingress / gateway
              │
        Spring Boot MCP HTTP Server
              ├── auth/resource policy
              ├── MCP request routing
              └── tool handlers → backend
```

**The `/mcp` path is only an example**: the exact endpoint, protocol settings, and routing depend on the MCP server starter/SDK version. Streamable HTTP **is not synonymous** with a hand-rolled Spring MVC `@PostMapping("/mcp")`.

### 8.1. Choosing the Right Starter/Server Transport

Different Spring AI lines provide different MCP Server starters for STDIO or Spring WebMVC/WebFlux. When choosing HTTP:

1. Verify which artifact/version provides **Streamable HTTP** for your profile.
2. Check whether it uses the Spring WebMVC or WebFlux stack and verify compatibility with your Boot version.
3. Enable the protocol/transport using the documented properties/API.
4. Verify the actual endpoint and supported HTTP methods.
5. Do not confuse the legacy SSE transport with Streamable HTTP.
6. Do not mount two MCP transports on the same endpoint when the Client cannot negotiate them.

**No single Spring AI property is guaranteed to work across every version.** Do not copy an unverified property and mark deployment successful just because Spring Boot opens port 8080.

### 8.2. Example HTTP Application Profile

```yaml
# application-http.yml: basic web/runtime setup.
# MCP HTTP starter + protocol/endpoint settings must be added
# from the documentation for your exact Spring AI/MCP SDK version.
spring:
  main:
    web-application-type: servlet

server:
  port: 8080
  address: 0.0.0.0

management:
  endpoint:
    health:
      probes:
        enabled: true

# app.mcp.deployment.* are APPLICATION-DEFINED properties.
app:
  mcp:
    deployment:
      expected-transport: streamable-http
      external-base-uri: https://catalog-mcp.example.internal/mcp
```

`web-application-type: servlet` applies to Spring MVC; if using WebFlux, choose the corresponding stack/runtime. `server.address: 0.0.0.0` allows binding container interfaces, but **should not be used to expose a local developer Server onto an external network**. Locally, bind `127.0.0.1` unless remote access is required.

An HTTP service must be verified to **both accept MCP initialize and execute tools**, not merely return HTTP `200` on `/actuator/health`.

### 8.3. HTTP Responses, Streaming, and Proxies

Streamable HTTP may use JSON HTTP responses or event streams depending on the request/transport. Things to test:

- The gateway does not inadvertently **buffer event streams indefinitely**.
- Read/idle timeouts are sufficient for the use case, with application-side deadlines.
- `Content-Type`, `Accept`, and protocol headers are preserved.
- Client and Server support the same protocol version.
- Session headers/connection lifecycle are forwarded properly when present.
- Canceling a request or closing a connection does not break other tools on a shared session.
- Do not infer `tools/call` success from HTTP `200` if `CallToolResult.isError=true`.

### 8.4. Ingress Map

```mermaid
flowchart LR
    C["MCP Client"] -->|"HTTPS"| I["Ingress / reverse proxy"]
    I -->|"HTTP in private network<br/>or end-to-end TLS"| S["MCP HTTP Server"]
    S --> A["Authorization / tool policy"]
    A --> B["Backend services"]
    S --> O["Readiness / metrics / logs"]
```

**TLS termination** at the ingress does not remove the need for network isolation or authentication between the proxy and the Server. Choose end-to-end TLS, mTLS, private networking, or a service mesh according to policy.

## 9. Packaging HTTP as an OCI Image

Example Dockerfile built from a verified executable JAR:

```dockerfile
# Illustrative: pin digest and update for CVEs per release policy.
FROM eclipse-temurin:21-jre
WORKDIR /app

COPY target/catalog-mcp-http.jar /app/server.jar

USER 10001:10001
EXPOSE 8080

ENV SPRING_PROFILES_ACTIVE=http
ENTRYPOINT ["java", "-jar", "/app/server.jar"]
```

**Key points to understand:**

- `EXPOSE 8080` is only image metadata; it does not open firewall rules or a Service.
- `USER 10001` avoids running as root, but must have read permission on the JAR and write permission on any required directories.
- The image only holds the artifact; if tools require external binaries, CA certificates, fonts, or filesystem resources, they must be packaged in a controlled manner.
- Container health does not prove the MCP tool contract.
- Avoid baking secrets into static Dockerfile `ENV` instructions or layers containing `.env`.

### 9.1. Multi-Stage Builds

A pipeline may use a Maven/Gradle build stage and copy the JAR into a smaller JRE image. However:

- Pin builder images/JDKs/dependencies; do not rely on the `latest` tag.
- Use controlled dependency caching and reproducible builds.
- Verify SHA-256 checksums, artifact signatures, and SBOMs.
- Do not copy the local Maven repository, tests, source code, or secrets into the runtime layer.
- Run scanners to check both the base OS image and Java libraries.

Using `COPY target/...` clearly illustrates that **the JAR was already built beforehand**. Do not treat this single Dockerfile as a complete pipeline that works across all environments.

### 9.2. CPU/Memory and Java Container Ergonomics

When running containers:

- Define appropriate CPU/memory requests and limits.
- Verify that the JVM respects runtime/JDK cgroup limits.
- Account for heap, direct buffers, threads, and JVM overhead; never set `-Xmx` equal to the entire memory limit.
- Apply timeouts, concurrency limits, and output size limits to tool calls.
- Monitor OOMKilled events, GC pauses, thread pool saturation, and connection pools.

An HTTP MCP Server may need to hold long-lived streaming connections; open connections and memory buffers must also be bounded.

## 10. Layering Configuration by Environment

Never copy an `application.yml` containing production endpoints and client secrets and manually edit it for local use.

One configuration layout:

```text
application.yml                # non-sensitive defaults
application-stdio.yml          # STDIO runtime
application-http.yml           # HTTP runtime
application-dev.yml            # mock API, filtered debug logging
application-integration.yml    # fixture endpoints, short timeouts
application-staging.yml        # pre-prod backend, separate credentials
application-prod.yml           # production quotas/timeouts/logging
```

This is a **config organization pattern**, not a mandatory profile naming convention. When multiple profiles are active together, check property source precedence and which profile overrides which.

### 10.1. Deployment Matrix

| Environment | STDIO | HTTP | Data/Credentials | Minimum Verification |
| --- | --- | --- | --- | --- |
| **Local dev** | Child JAR from dev machine, stderr logs. | HTTP bound to localhost if used. | Mock/dev secrets, no production data. | Handshake, echo tool, clean stdout. |
| **Integration CI** | Real artifact spawned by test harness. | Fake/mock HTTP Server or container. | Fixture data, deterministic secrets. | Contract tests, process cleanup, auth errors. |
| **Staging** | Near-production distribution if local Host exists. | Production-like image + ingress. | Staging-only endpoints/identities. | TLS/auth, streaming, probes, load/smoke tests. |
| **Production** | Signed/version-pinned package managed by Host. | Signed image, replicas, proxy, secrets manager. | Least privilege, prod secrets, monitoring. | Health + real MCP contract, rollback readiness. |

**Never assume** staging and production can share a database or OAuth client registration. Each environment should have separate resources/audiences/scopes and secrets to prevent test data from leaking into production.

### 10.2. Which Configuration Variables May Be Overridden?

**Allowed per environment:**

- Backend base URL, timeouts, pool/concurrency, log levels, feature flags.
- HTTP bind address/port, MCP endpoint, and ingress host.
- Credential references, CA truststores/tracing exporters.
- Environment-specific quota/approval policies, without "accidentally opening everything" in production.

**Should not be changed uncontrollably:**

- Tool semantics/schemas for the same artifact version.
- Tool names and permission meanings.
- Authentication mode if it alters the trust boundary.
- Protocol version without compatibility testing.
- Enabling admin tools via an environment variable controlled by end users.

### 10.3. Fail-Fast by Transport

If a single artifact contains both runtime modes, you can define an **application-specific property**:

```yaml
app:
  mcp:
    deployment:
      mode: stdio   # or http
```

This is a **custom configuration**, not a standard Spring AI property. Application startup validation should reject:

```text
mode=stdio while a Web server is binding a port
mode=http while an StdIO protocol reader is occupying stdin
mode=http while only an unexpected HTTP tool endpoint is active
unsupported mode or empty configuration
```

Verified fail-fast behavior is better than silently switching transports or ignoring configuration errors.

## 11. Security Boundaries by Transport

| Question | STDIO | Streamable HTTP |
| --- | --- | --- |
| Who can connect? | Whoever has permission to start/connect to the process via OS/Host. | Whoever can reach the endpoint; Server also enforces auth. |
| Where do secrets live? | Host/process env/secret store or downstream credential provider. | Runtime/secret store, OAuth client/Resource Server policy. |
| Filesystem permissions? | Child process OS user; volume mounts. | Container/OS user, mounted volumes, and backend roles. |
| Per-user authorization? | Host must pass trusted context or isolate processes per user. | OAuth token/validated principal + tenant policy. |
| Network protection? | No port needed for STDIO, though downstream egress still exists. | TLS, ingress policy, auth, rate limiting, CSRF/CORS/Origin as appropriate. |
| Specific risks | Host spawning arbitrary commands, stdout noise, process takeover. | Exposed endpoints, token audience, SSRF, cross-origin, proxy/session issues. |

### 11.1. Local Is Not Trusted by Default

An STDIO MCP Server may be launched from a third-party package. It runs with the OS permissions of the current account and can read files or call the network if permitted. The Host must:

- Control artifact provenance (signatures/checksums).
- Never accept executable paths or commands from prompts.
- Run with least privilege or sandbox/process isolation when needed.
- Control working directories and mounted paths.
- Supply only necessary environment variables.
- Never treat MCP `roots` or tool annotations as a filesystem sandbox.

### 11.2. HTTP Must Not Be Public Just Because a Docker Image Exists

When choosing production HTTP:

- Default to private networks; expose ingress only as needed.
- Use HTTPS and verify certificate chains/hostnames.
- Use OAuth/Resource Server authentication aligned with profile, issuer/audience/scope, and policy.
- Never forward Server A's bearer token to Server B.
- Enforce rate/quota/payload limits and per-tool authorization.
- Check Origin/DNS rebinding for local HTTP MCP servers where applicable.
- Never put access tokens/refresh tokens in URLs, tool arguments, prompts, or logs.

**An HTTP status 200 from an MCP HTTP Server does not mean the caller is authorized.** Tool handlers and backends must still verify ownership, tenant, and object-level permissions.

## 12. Reverse Proxies and HTTP Networking: What Must Be Preserved

An MCP Client may send a request like:

```http
POST /mcp HTTP/1.1
Host: catalog-mcp.example.internal
Authorization: Bearer REDACTED_ACCESS_TOKEN
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":12,"method":"tools/list","params":{}}
```

This is an example of sending `tools/list` over HTTP. **The exact endpoint and session flow depend on the transport implementation/version.** Do not treat an HTTP `200` response on `/mcp` as sufficient proof if the body is not valid MCP JSON-RPC.

### 12.1. What Must the Reverse Proxy Verify?

1. Do not strip `Authorization` or configured auth headers.
2. Forward paths/queries accurately; do not rewrite `/mcp` to the wrong endpoint.
3. Pass `Accept`, `Content-Type`, and appropriate protocol headers.
4. Support response streaming/SSE per profile; do not buffer indefinitely.
5. Set keepalive/idle timeouts suited to the workload without holding connections forever.
6. Bound max request body/response bytes and concurrency.
7. Protect sensitive data in access logs (never log bearer tokens).
8. Do not follow redirects to untrusted hosts or leak credentials.
9. Forward tracing headers if the organization uses W3C Trace Context.
10. Allow dedicated health endpoints while avoiding exposing all actuator/admin endpoints.

### 12.2. Proxy Buffering Is Both a Performance and Correctness Issue

If the Server streams events while the proxy buffers all bytes until the response closes, the Client may:

- Receive no progress updates for a long time;
- Time out even while the Server is still processing;
- Fail application-level cancellation or reconnection logic;
- Accumulate memory at the proxy;
- Receive bursts of buffered data all at once.

Depending on the proxy, configure buffering, flushing, and idle timeouts appropriately. There is **no single universal set of directives** across Nginx, Envoy, HAProxy, ingress controllers, and cloud load balancers.

### 12.3. HTTP Sessions and Load Balancers

Some Streamable HTTP implementations maintain **session state** and may use `Mcp-Session-Id`. Different designs support stateless operation or varying session persistence/recovery capabilities.

If the Server stores state in replica A's memory:

```text
initialize → replica A
tools/call → replica B
```

then the subsequent request may fail to find the session. You must explicitly decide to:

- Use **sticky routing** if appropriate and properly tested;
- Or design SDK-compatible session persistence/sharing;
- Or choose stateless mode when the Server/SDK genuinely supports it and the use case fits;
- Perform session drain/cleanup during scaling or rolling updates.

**Do not assume** simply bumping `replicas: 3` makes all MCP sessions work automatically. Conversely, do not force stickiness if the server is stateless and does not need it.

## 13. Kubernetes for MCP HTTP: Deployment, Service, and Probes

Kubernetes can manage HTTP Server replicas. Example **deployment skeleton**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-mcp-http
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-mcp-http
  template:
    metadata:
      labels:
        app: catalog-mcp-http
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: mcp
          image: registry.example.internal/catalog-mcp-http:1.8.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: http,prod
            - name: CATALOG_API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: catalog-mcp-credentials
                  key: api-token
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              memory: 1Gi
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-mcp-http
spec:
  selector:
    app: catalog-mcp-http
  ports:
    - port: 80
      targetPort: http
  type: ClusterIP
```

**This is a learning template**; it omits Ingress, NetworkPolicy, PodDisruptionBudget, ServiceAccount, RBAC, CA/TLS, autoscaling, volume mounts, security policies, and session affinity. Projects must add those according to their actual infrastructure. CPU/memory/replica counts and probe timings must be measured in practice.

### 13.1. Health Endpoints and MCP Handshakes Are Two Different Tests

`GET /actuator/health/readiness` can indicate that the Spring Boot app is ready for traffic, if Actuator and health probes are configured properly. It **does not prove**:

- That the MCP Streamable HTTP endpoint is properly registered.
- That the current Client version can initialize.
- That tool discovery schemas are compatible.
- That a downstream dependency returns authorized data.

Therefore, you need **both readiness probes** and **MCP smoke/contract tests** in your pipeline or synthetic monitoring.

### 13.2. Liveness Should Not Depend on an Unstable Backend

If liveness directly depends on every DB query, a transient DB outage can cause Kubernetes to restart all Pods repeatedly, making the incident worse. Liveness typically reflects whether the process is wedged; readiness reflects whether it can accept requests per policy. Review health indicator architecture per backend rather than using one "all dependencies must be up" endpoint for every probe.

### 13.3. Graceful Shutdown and Session Drain

During a rolling update:

1. Pods should stop receiving new traffic before termination whenever possible.
2. Allow in-flight tool calls to complete or be canceled by deadline.
3. Reconcile the state of side-effecting write tools.
4. Close HTTP streams/sessions and release permits/cursors/backend connections.
5. Never re-issue the same write operation under a new ID if the outcome is unknown.
6. Verify proxy/client behavior when connections close.

`terminationGracePeriodSeconds: 30` is an **example**, not a guarantee that 30 seconds is enough. Align SLA/timeouts/tool durations, or use a durable job queue for long-running work.

### 13.4. STDIO Cannot Be Turned into a Deployment/Service by Guesswork

A Deployment running an STDIO process without connecting an MCP Client's stdin to the Server **does not create a networked MCP endpoint**. If you need HTTP, use a real HTTP artifact/runtime; if you need STDIO, the Host must own the pipe/process or an explicitly designed bridge.

## 14. Operating STDIO: Lifecycle, Quotas, and Cleanup

An MCP Host may spawn an STDIO Server **once per connection** and reuse that connection for multiple tool calls. Other designs use a process per Host, per tenant, or per request. You must know the actual policy.

### 14.1. Do Not Spawn Unbounded Processes

For example, if a Host has 500 concurrent conversations and spawns a separate JVM for each:

```text
500 conversations × 1 child JVM
    → startup CPU spike + heap/thread overhead
    → process/file descriptor limits
    → OOM risk and loss of availability
```

Solutions depending on isolation requirements:

- Reuse the child process under a trusted **connection owner**, provided it does not violate tenant isolation.
- Use a bounded process pool with lifecycle and health checks.
- Choose an HTTP service when multiple Hosts need to share the Server.
- Cap process counts, tool concurrency, memory, and startup timeouts.
- Never share a process holding tenant A's secrets with tenant B without reliable authorization isolation.

### 14.2. Process Shutdown

A clean termination sequence:

```text
Host closes MCP Client
  → stop dispatching new tool calls
  → request cancellation / wait briefly for in-flight requests
  → close stdin per transport lifecycle
  → wait for child to exit within deadline
  → terminate if still alive
  → force kill as last resort
  → close stderr reader, log exit code / redacted diagnostics
```

No single `close()` call is guaranteed to clean up an entire **process tree** spawned by the Server. Test on both Windows and Linux/containers, especially when tools invoke subprocesses.

### 14.3. stdout/stderr Must Not Deadlock

If the Server writes heavily to stderr while the Host never reads it, the OS stderr pipe can fill up and block the Server, leaving the Host waiting on stdout forever. Use a dedicated stderr consumer and **bound log buffers**.

Never print stack traces to stdout just to "see errors" in a terminal. STDIO must ensure **every stdout line is valid JSON-RPC**, even when initialization fails or a tool throws an exception.

### 14.4. Cancellation Is Not Rollback

If a user cancels a read tool scanning files, the Server can check a cancellation token and stop. However, if a write tool has already committed, killing the child process **does not reverse the transaction**. You need idempotency, job status/reconciliation, and reporting unknown outcomes when needed.

## 15. Pipeline-Driven Packaging and Release Process

An artifact that works in an IDE is an **input**, not proof of release readiness. Use an automated pipeline:

```mermaid
flowchart TD
    S["Source commit + locked dependencies"] --> Q["Static checks + unit tests"]
    Q --> J["Build Spring Boot executable JAR"]
    J --> C["STDIO/HTTP contract tests"]
    C --> I["Build OCI image (if used)"]
    I --> V["Security scan + SBOM + checksum/signature"]
    V --> T["Deploy staging + smoke/load/security tests"]
    T --> A{"Release gate PASS?"}
    A -->|"No"| F["Reject / fix / rebuild"]
    A -->|"Yes"| R["Publish immutable artifact"]
    R --> P["Controlled production rollout"]
    P --> M["Observe SLO + error rate + session health"]
    M --> D{"Regression?"}
    D -->|"Yes"| B["Rollback / drain safely"]
    D -->|"No"| O["Complete rollout"]
```

### 15.1. Same Source Revision, Different Artifact Purposes

If building two JARs:

```text
catalog-mcp-stdio-1.8.0.jar
catalog-mcp-http-1.8.0.jar
```

record explicitly:

- Commit SHA/tag that produced the artifact.
- JDK/target platform.
- Actual Spring Boot, Spring AI, and MCP SDK versions bundled in the binary.
- Tool contract version or compatibility notes.
- SHA-256 checksum and artifact registry location.
- Environment configuration **without secrets**.
- SBOM/dependency vulnerability scan status.

Do not attach the same version suffix and assume both JARs have identical schemas. Run **contract comparison** to catch misconfigured profiles or tool allowlists.

### 15.2. Image Tags Must Be Immutable or Digest-Pinned

If the same `catalog-mcp-http:prod` tag is overwritten at different times, two Pods may run different images even when the deployment YAML has not changed.

In production, one approach is pinning the **image digest** or enforcing immutable release tags per registry policy; rollouts should record the exact released artifact. Do not rely on `latest` when you need reproducibility and rollbacks.

### 15.3. Scanning Does Not Equal Zero Risk

SBOMs and scanners detect known CVEs, but they do not replace:

- Reviewing tool permissions.
- Testing timeouts, malformed JSON, and authorization.
- Verifying secrets never enter image layers or logs.
- Reviewing dependency provenance and licenses.
- Testing compatibility with actual MCP Clients.

For Servers capable of running code or reading filesystems, maintain a dedicated threat model for tool capabilities; an image with zero known CVEs can still expose dangerous tools.

## 16. Testing the STDIO Artifact After Build

Do not only test service beans; have an **MCP Client/test harness** spawn the artifact exactly like a production Host.

### 16.1. Smoke Test Sequence

1. Verify the executable JAR exists and the Java runtime is compatible.
2. Run the launcher with the expected command/args/env/workdir.
3. Read `stdout` and `stderr` **via two separate consumers**.
4. Send MCP `initialize` over `stdin`.
5. Receive a valid JSON-RPC response and negotiate the protocol version.
6. Send `notifications/initialized` per the Client/SDK lifecycle.
7. Send `tools/list`; verify exact names and `inputSchema`.
8. Send `tools/call` to a read-only/echo tool using fixture data.
9. Verify the response/call result, `isError`, and JSON serialization.
10. Close the Client/`stdin` cleanly and wait for process exit with a timeout.
11. Ensure no child processes, pipes, or log readers remain hung.
12. On failure, retain a **bounded stderr tail** for diagnostics without storing secrets.

### 16.2. Stdout Pollution Detector

The harness must not silently skip banners:

```text
stdout:
  INFO Spring Boot started                # FAIL
  {"jsonrpc":"2.0","id":1,...}             # subsequent requests may run,
                                           # but the transport still FAILS
```

It is not enough if a parser finds the first JSON line after skipping leading text. Test rule: **every stdout message/frame must be valid MCP JSON-RPC**, across startup, tool execution, exceptions, and shutdown.

### 16.3. Testing UTF-8, Long Lines, and stderr Floods

An echo tool might return:

```json
{"content":[{"type":"text","text":"Order found successfully"}]}
```

Tests should verify Unicode passes through pipes cleanly. Add negative tests:

- Truncated or malformed JSON lines.
- String payloads containing escaped newlines.
- Responses exceeding max bytes/message.
- Child writing heavily to stderr while Host still reads stdout cleanly.
- Child failing to flush responses, triggering Client timeout.
- Child exiting mid-`tools/call`.
- Process tree cleanup failures when the Host closes abruptly.

### 16.4. Do Not Substitute "Exit Code 0" for Protocol Testing

A Server can exit with code 0 before ever sending an `initialize` response. That is still an **MCP connection/handshake failure**, not a passing test.

## 17. Testing the HTTP Artifact After Deployment

An HTTP deployment needs at least three independent verification layers:

| Layer | Test | Purpose |
| --- | --- | --- |
| **Container/process** | JAR start, listening port, health readiness. | Basic runtime listening and readiness. |
| **HTTP/transport** | TLS, auth, route, headers, streaming, session. | MCP connectivity over the network works properly. |
| **MCP/business** | `initialize`, `tools/list`, `tools/call`, permissions. | Contract/tool behavior is accurate and safe. |

### 17.1. Do Not Confuse HTTP `200` with MCP Success

Example HTTP route check:

```text
GET /actuator/health/readiness → HTTP 200
POST /mcp                 → HTTP 200 + JSON-RPC error
```

The app can be **healthy** while MCP operations fail; or the HTTP response can succeed at the transport level while `CallToolResult.isError=true` reports a tool failure. Test HTTP status, JSON-RPC results, and business results together.

### 17.2. Testing Auth Before and After Gateway Configuration

Scenarios:

1. Sending no token when the MCP resource requires auth → request is properly rejected.
2. Sending an expired/wrong-issuer/wrong-audience token → never reaches tool handlers.
3. Valid token missing required scope → `403` or appropriate permission error.
4. Valid token with scope, but user/tenant lacks object-level access → rejected.
5. Valid token matching policy → initialize/tool executes.

The forwarding of `Authorization` through the proxy must be verified by tests; do not assume the Server received the token just because the Host obtained one.

### 17.3. Testing Streaming and Client Disconnect

Have the Server simulate a request returning an event stream:

```text
Client connects
    → Server starts streaming
    → Gateway forwards each event without undue buffering
    → Client disconnects
    → Server/transport handles cancellation/cleanup if supported
```

Test stream duration limits, concurrent streams, buffering, and memory leaks. For side-effecting requests, client disconnect is not proof of rollback.

### 17.4. Testing Stateful Sessions Across Multiple Replicas

If the Server maintains session state:

- Initialize via replica A, continue via replica B.
- Verify whether the Server recognizes the session or returns a documented error if it cannot.
- Verify sticky routing/session persistence if that is the design.
- Test replica restarts mid-request, session drain, and reconnection.
- Never copy a session ID as a bearer token to bypass authentication.

## 18. Observability Through Metrics, Logs, and Tracing

STDIO and HTTP emit different signals, but both require correlation IDs:

```text
conversationId / turnId           # managed by Host
toolExecutionId                    # Host callback execution
mcpConnectionId                    # server source
mcpRpcRequestId                    # JSON-RPC request within connection
traceId / spanId                   # distributed tracing if instrumented
businessOperationId                # write tool / business job
```

### 18.1. Suggested Metrics

| Signal | STDIO | HTTP |
| --- | --- | --- |
| Initialization success/failure | Per process spawn/version. | Per connection/session/version. |
| Startup latency | JVM spawn → initialize complete. | Boot readiness, TLS/connect, MCP initialize. |
| Tool latency | MCP Client roundtrip, Server processing. | Network+proxy+Server processing. |
| In-flight calls | Per child process/connection. | Per Pod/tenant/tool/Server. |
| Error category | Process exit, EOF, invalid stdout, tool error. | 401/403, 429, 502/503, timeout, tool error. |
| Resource usage | Child CPU/RAM, process count, file descriptors. | Pod CPU/RAM, streams, threads, connections. |
| Shutdown | Orphan processes, stuck child. | Drain time, dropped connections/sessions. |

Metric names, labels, and exporters are **application design choices**, not official default Spring AI metrics.

### 18.2. HTTP Can Propagate W3C Trace Context; STDIO Has No HTTP Headers

With HTTP, `traceparent`/`tracestate` can traverse the gateway and be instrumented at the MCP Server if the transport/version supports the hooks. With STDIO, **there are no HTTP headers**; you need a compatible bridge or Host log correlation via connection + JSON-RPC ID. Never stuff `traceId` into tool arguments and call it trusted tracing.

### 18.3. Accurate Logging Without Data Leaks

Good log structure:

```json
{
  "event": "mcp.tool.completed",
  "transport": "streamable_http",
  "connection": "catalog-prod",
  "tool": "catalog_get_stock",
  "durationMs": 87,
  "outcome": "success",
  "requestRef": "req-demo-17"
}
```

Never log:

- `Authorization: Bearer ...`, refresh tokens, API keys, client secrets.
- Full prompts or tool arguments/results containing PII.
- Individual user/order IDs as high-cardinality metric labels.
- URLs containing credentials or sensitive query strings.
- The entire process environment when debugging STDIO.

### 18.4. Tracking Migration by Transport

When migrating Clients from STDIO to HTTP, dashboards should distinguish:

```text
transport=stdio
transport=streamable_http
```

Compare initialization success, tool error rate, p95 latency, timeouts, payload sizes, and active concurrency. Do not conclude HTTP is "slower" solely from latency when HTTP talks to a remote backend while STDIO hits a local API; compare under equivalent conditions.

## 19. Dependency and MCP Protocol Upgrades: Contracts Matter More Than JAR Versions

A new Spring AI/MCP Java SDK release may change:

- Transport initialization APIs, naming, or starter configuration.
- Negotiated protocol versions and capabilities between Client and Server.
- Tool schema shapes and structured content outputs.
- Session semantics and Streamable HTTP behavior.
- Error, cancellation, and progress notification mappings.
- Auth discovery/transport behavior per profile.
- Tracing/metrics hooks or auto-configuration.

**Do not only test that the application starts.** Maintain a **compatibility matrix** between the new Server and the Clients actually deployed.

### 19.1. Sample Compatibility Matrix

| Client | Transport | Server v1.7 | Server v1.8 | Expectation |
| --- | --- | --- | --- | --- |
| Spring AI Host A (pinned version) | STDIO | PASS | PASS | Initializes, lists tools, and calls tools. |
| Desktop Host B (pinned version) | STDIO | PASS | NEEDS TEST | Do not assume support for new capabilities. |
| Backend Host C | Streamable HTTP | PASS | PASS | Auth/session/streaming compatible. |
| Legacy Client D | Legacy HTTP+SSE | PASS | NEEDS MIGRATION | Do not treat as equivalent to Streamable HTTP. |

This table is a **tracking template**, not real compatibility results. A `PASS` mark must come from actual tests against real artifacts.

### 19.2. Safe Schema Evolution

Example tool:

```json
{
  "name": "catalog_find_product",
  "arguments": {
    "query": "router",
    "limit": 10
  }
}
```

If the new Server adds an optional `locale` parameter with a sensible default, older clients can continue working when the schema remains compatible. However, changing `limit` from an integer to an object, renaming a tool, or removing a required field can break Clients.

Principles:

1. Prefer additive, non-breaking changes.
2. Never silently change the business meaning of an existing tool name.
3. Review changes to `required`, `enum`, `type`, output schemas, and error semantics.
4. Publish deprecation windows and migration guides.
5. Test against pinned older Clients, not just the latest Client version.

### 19.3. Version Negotiation Is Not Authorization

A Client advertising support for protocol version X does not gain permission to call every tool exposed by the Server. OAuth, principal, tenant, object-level authorization, and approval for impactful actions **must still be enforced independently**.

## 20. Rolling Updates, Canary, Blue/Green, and Rollbacks

With HTTP, you can deploy multiple replicas and shift traffic gradually:

```mermaid
flowchart TD
    C["MCP Clients"] --> G["Ingress / traffic split"]
    G -->|"90%"| O["Stable HTTP Server v1.7"]
    G -->|"10%"| N["Canary HTTP Server v1.8"]
    O --> B["Backends"]
    N --> B
    N --> M["Monitor: errors, latency,<br/>session continuity, tools"]
    M --> D{"SLO + contract PASS?"}
    D -->|"Yes"| F["Increase rollout"]
    D -->|"No"| R["Drain and rollback"]
```

### 20.1. For Stateless HTTP

If truly stateless, new requests can be routed to any compatible replica. Still, you must ensure:

- Stable schemas and tool names throughout the rollout window;
- Auth and downstream compatibility;
- Retry-safe behavior;
- Endpoint/data compatibility;
- Readiness/draining to avoid sending requests to terminating Pods.

### 20.2. For Stateful HTTP Sessions

Rolling updates are more complex:

```text
Client session S1 → replica A (v1.7)
Replica A draining
Client continues S1 → replica B (v1.8)
```

Replica B may not know about session S1. Choose one of the designed and tested strategies:

- Sticky routing keeping the session on A until expiration/drain;
- Compatible session persistence/sharing;
- Guided Client reconnect/reinitialize;
- Controlled disruption if acceptable for the use case and communicated properly to users.

**Stateful sessions do not migrate automatically** just by changing `replicas` or enabling cookie stickiness if the protocol/session mapping is incompatible.

### 20.3. Rollback Does Not Undo Side Effects

If Server v1.8 already executed an order-creation tool before rolling back to v1.7, reverting the image **does not delete the created order**. You need:

- Business idempotency and auditing.
- Backward-compatible transactional/schema migrations with the backend.
- Tracking in-flight operations during drain.
- Reconciliation for requests with unknown outcomes.
- Ability to operate against the same data schema during the rollback window.

### 20.4. STDIO Rollouts Differ from HTTP

With STDIO, the Host typically controls the executable version installed on the Host machine/container:

1. Publish signed binaries/JARs with checksums.
2. Update Client configuration to point to the new artifact path/version.
3. Stop spawning the old version once safe; do not overwrite files actively in use mid-flight.
4. Allow existing child processes to finish or stop cleanly.
5. On failure, revert the path/package to the prior version and spawn new children.

Never overwrite a JAR actively used by multiple Hosts without understanding how running processes and OS file locks behave.

## 21. Runbook for Startup and Execution Failures

### 21.1. STDIO Incidents

| Symptom | Likely Cause | Diagnostic Action |
| --- | --- | --- |
| Cannot spawn | Wrong executable, path, cwd, permissions/JDK. | Verify command/args, executable JAR, process startup error. |
| Exits immediately | Startup exception, missing env/dependency. | Read stderr and exit code, avoid logging secrets. |
| `initialize` parse fail | Banner/log/stack trace on stdout. | Inspect stdout frames, redirect logs to stderr. |
| `initialize` timeout | Server not flushing/reading stdin or process hung. | Bounded timeout, handshake test, stderr drain. |
| Empty `tools/list` | Missing tool registration/capability. | Check Server tool callbacks/beans/config. |
| One request hangs Host | Blocking callback, no cancellation/timeout. | Tool timeout, concurrency limit, cancellation, cleanup. |
| Orphan processes piling up | Host not closing child and descendants. | Test shutdown, process ownership, bounded kill escalation. |
| Fails only on Windows | Paths, JDK, encoding, file permissions. | Test `java.exe`, Unicode/CRLF, process lifecycle. |

### 21.2. HTTP Incidents

| Symptom | Likely Cause | Diagnostic Action |
| --- | --- | --- |
| Readiness 200 but initialize fails | Wrong MCP endpoint/config. | Run real MCP handshake, check path/protocol. |
| 404 at `/mcp` | Unregistered route or bad proxy rewrite. | Check SDK endpoint, Ingress/Service mapping. |
| 401 | Missing/expired/wrong-issuer/wrong-audience token. | Inspect auth challenge, token manager/Resource Server policy. |
| 403 | Missing scope/ownership/tenant policy. | Check business permissions; never auto-escalate. |
| 413 | Payload exceeds limit. | Shrink/paginate requests, check actual byte limits. |
| 429 | Rate/quota policy. | Honor `Retry-After` and overall retry budget. |
| 502/503 | Proxy/Pod not ready/crashed/overloaded. | Pod events, readiness, connection pools, rollout status. |
| Event stream delayed | Proxy buffering, idle timeout, slow consumer. | Test end-to-end streaming, backpressure, proxy settings. |
| Session lost mid-flight | Stateful route hitting another replica. | Review session strategy, sticky routing/shared state. |
| CPU/RAM climbs after disconnect | Tasks/backends not cleaned up. | Cancellation, permit/stream cleanup, async jobs. |

### 21.3. Diagnose at the Right Layer

```mermaid
flowchart TD
    E["MCP operation fails"] --> D{"STDIO or HTTP?"}
    D -->|"STDIO"| P{"Spawn succeeded?"}
    P -->|"No"| PC["Executable/path/JDK/permission"]
    P -->|"Yes"| F{"stdout JSON-RPC clean?"}
    F -->|"No"| LO["Banner/logger/encoding/framing"]
    F -->|"Yes"| I["Initialize/tool lifecycle + stderr"]
    D -->|"HTTP"| N{"HTTP route reachable?"}
    N -->|"No"| NET["DNS/TLS/proxy/Service/Pod"]
    N -->|"Yes"| AUTH{"Auth/protocol valid?"}
    AUTH -->|"No"| SEC["401/403/handshake/version"]
    AUTH -->|"Yes"| TO["tools/list → tools/call → backend"]
```

Do not debug a business tool before the Server returns `initialize`, and do not tweak proxy rules when the real failure is an OAuth `403` inside the Server itself.

## 22. End-to-End Automated Testing from Artifact to Host

A release test plan must cover **both transports**, without requiring the Client to invoke a real LLM.

### 22.1. Model-Free Contract Testing

Using a **fake MCP Client or MCP SDK Client**:

```text
initialize
  → check server capabilities/version
tools/list
  → assert exact tool names + inputSchema
tools/call for read-only fixture
  → assert content/isError/output validation
close
  → assert resources/process/session drained
```

These requests verify the MCP contract directly. When `ChatClient` needs testing, add the model/provider in a separate E2E layer; never use a plausible AI answer as proof that a tool was actually called.

### 22.2. Fail-Fast Pipeline Gates

Fail the build when:

- The STDIO Server prints any non-JSON-RPC content to stdout.
- The HTTP Server does not actually support the endpoint/protocol required by the Client.
- A tool schema changes incompatibly without a declared breaking change.
- The artifact JAR fails to run on the target JDK.
- The image contains secrets or violates user/permission policies.
- Readiness reports healthy while synthetic MCP initialization fails.
- HTTP OAuth fails to reject invalid audiences/scopes.
- The Server fails to stop long requests or clean up on Host disconnect per policy.
- A rollback image is incompatible with the backend schema.

### 22.3. Anti-Flakiness Criteria

- Never use `Thread.sleep(2000)` and assume a process is ready.
- Wait for **protocol responses** with a finite deadline.
- Drain stderr concurrently; never merge pipes.
- Use fake backends/fixed fixtures; never call production.
- Avoid hard-coded contested ports in parallel CI whenever configurable.
- Disable real side-effecting tools or isolate test transactions.
- Clean up every process/container/temp file in `finally`/test teardown.
- Run at least one full pass on the target runtime/OS.

## 23. Test Matrix for Both Packaging Models

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | STDIO JAR runs on supported JDK. | Child spawns and MCP initialize succeeds. |
| T02 | STDIO JAR lacks dependency/runtime. | Fails startup clearly, does not hang forever. |
| T03 | Launcher logs normally to stderr. | stdout contains only JSON-RPC. |
| T04 | Banner/log printed to stdout. | Contract test FAILS, does not skip offending lines. |
| T05 | STDIO Server fails to flush response. | Finite timeout triggers and process cleans up. |
| T06 | STDIO Server exits mid-`tools/call`. | Client receives transport error, does not report tool success. |
| T07 | STDIO Host closes stdin. | Child exits per policy, no orphans left behind. |
| T08 | STDIO runs in container with `-i`, no TTY. | Clean JSON-RPC frames, no terminal echo. |
| T09 | STDIO container enables `-t`. | Test detects if framing/log streams are corrupted. |
| T10 | STDIO process lacks network egress. | Local read tools work; downstream API calls fail diagnostically. |
| T11 | Host receives `command` from model. | Security policy blocks unapproved executable. |
| T12 | Multi-tenant Host shares child process. | No secret/data/identity leakage across tenants. |
| T13 | HTTP image starts with proper profile. | Web server + MCP endpoint active, health ready. |
| T14 | HTTP health 200 but wrong MCP route. | Protocol smoke test catches the error. |
| T15 | HTTP request without Bearer when auth required. | Rejected; tool handler never runs. |
| T16 | Token with wrong issuer/audience/scope. | Server enforces authorization per policy. |
| T17 | HTTP Ingress rewrites `/mcp` incorrectly. | 404/route mismatch test blocks release. |
| T18 | Proxy buffers event stream too long. | Streaming latency test catches it. |
| T19 | Proxy strips HTTP session headers. | Session lifecycle test catches it. |
| T20 | Two replicas use local in-memory sessions. | Test validates sticky/shared/stateless strategy. |
| T21 | Rolling restart with in-flight tool call. | Proper drain/timeout/cancellation, clear outcome. |
| T22 | Write tool commits before Pod crash. | Idempotency/reconciliation, no blind retry. |
| T23 | Secret baked into image ENV/Docker layer. | Supply-chain/security gate rejects build. |
| T24 | Artifact altered under same mutable version. | Digest/checksum/release policy catches mismatch. |
| T25 | Spring AI/MCP SDK upgrade alters tool schema. | Compatibility matrix/test blocks release. |
| T26 | Legacy SSE Client calls Streamable HTTP Server. | Reports incompatibility or migration path, does not assume parity. |
| T27 | Rollback HTTP image after schema migration. | Backend compatibility/rollback test yields clear result. |
| T28 | Old and new STDIO JARs coexist. | Host invokes exact pinned version without mixing processes. |
| T29 | Local HTTP unintentionally binds `0.0.0.0`. | Policy/security test blocks network exposure. |
| T30 | Container memory below JVM heap + overhead. | Load test detects OOM and enforces policy adjustment. |
| T31 | Container runs as root against policy. | Deployment/security lint FAILS. |
| T32 | Server has admin tool only in test profile. | Production `tools/list` does not advertise admin tool. |
| T33 | Web HTTP app also configures STDIO reader. | Fail-fast mode validation catches conflict. |
| T34 | STDIO child floods stderr. | Separate drain avoids deadlock and bounds log buffer. |
| T35 | Staging release accidentally calls production backend. | Env/secret isolation test fails. |
| T36 | Liveness depends on flaky DB. | Potential restart storm detected and fixed. |
| T37 | HTTP stream disconnects during read tool. | Permits/buffers cleaned up without leaks. |
| T38 | MCP server returns JSON-RPC error or tool `isError`. | Host classifies properly; never reports success. |
| T39 | Model already knows answer and skips MCP. | E2E never uses answer text as proof of MCP execution. |
| T40 | Older pinned Clients call new server. | Handshake/tool contract passes per compatibility matrix. |

## 24. Lab: Running the Same Catalog Tool via Local STDIO and Staging HTTP

**Context:** A development team has a Spring AI Host and a catalog MCP Server sharing `CatalogService`, exposing two tools:

```text
catalog_find_product(query, limit)
catalog_get_stock(sku)
```

Distribution requirements:

```text
Local developer:
  Spring AI Host → STDIO child JAR → Mock Catalog API

Staging:
  Spring AI Host → HTTPS → Ingress
      → MCP HTTP container → Staging Catalog API
```

### 24.1. Implementation Steps

**Step 1 — Verify shared contract:** Define `inputSchema` and output/error semantics for both tools. Read tools must enforce query limits, `limit` bounds, and timeouts.

**Step 2 — Separate transports:** Ensure the STDIO Server boots with `WebApplicationType.NONE` and opens no HTTP port. The HTTP Server runs a Web MVC/WebFlux runtime and the version-appropriate MCP endpoint.

**Step 3 — Package JARs:** Build executable JARs and record artifact hashes and JDK/dependency versions. Do not rely on `bootRun`/IDE launch commands for distribution.

**Step 4 — Verify STDIO stdout:** Disable the banner, configure stderr logging, and run a child-process harness. If a single log line reaches stdout, fail the test.

**Step 5 — Configure local Host:** Declare `stdio.connections` with explicit command/args/paths. Populate the environment with only the required test data.

**Step 6 — Run MCP handshake:** Using a real MCP SDK Client, call `initialize`, `tools/list`, and `tools/call catalog_get_stock` with a fixture SKU.

**Step 7 — Negative-test STDIO:** Make the Server print `Starting...` to stdout and verify the test catches it; also test missing JAR, crashes, timeouts, and process cleanup.

**Step 8 — Package HTTP image:** Package the HTTP JAR in a non-root runtime image using an immutable release tag/digest. Never store staging/prod secrets in image layers.

**Step 9 — Deploy staging:** Use container/Kubernetes with separate readiness/liveness probes, ingress TLS, and private networking. Tune resource limits appropriately.

**Step 10 — Configure auth:** Staging MCP HTTP Server verifies credentials/scopes/tenants per use case. Missing token → rejected; valid token → proceeds with handshake.

**Step 11 — Smoke-test HTTP:** Run the Client through the proxy and verify `initialize`/`tools/list`/`tools/call`, plus streaming/session behavior if applicable.

**Step 12 — Multi-replica testing:** Scale from one to two replicas and test session state, connection behavior, and rolling updates.

**Step 13 — Load and fault testing:** Measure latency, queues, CPU/RAM, tool errors, disconnects, Pod kills, and retry/rollback behavior. Never trigger real write tools uncontrollably.

**Step 14 — Compatibility:** Test older and newer pinned Clients against the same tool contract. If an optional field is added, verify older Clients do not break.

**Step 15 — Canary:** Route a slice of traffic to the new Server version; monitor startup, MCP handshake errors, tool p95 latency, session resets, and authorization errors.

**Step 16 — Rollback drill:** Restore the previous image/JAR version and verify the status of any side-effecting jobs/requests.

**Step 17 — Operations:** Build dashboards and alerts for process exits, HTTP 5xx, in-flight calls, stream duration, memory, error categories, and protocol compatibility.

### 24.2. Completion Criteria

| Criterion | Passing Signal |
| --- | --- |
| Unified contract | Both transports expose intentionally compatible tools/schemas. |
| STDIO executable | Spawns via exact java/args without IDE dependencies. |
| Clean stdout | 100% of stdout frames are valid MCP; logs appear only on stderr. |
| Runtime ownership | No leaked child processes, pipes, or shared resources. |
| HTTP runtime | Correct MCP endpoint/transport, TLS/proxy routing, and readiness. |
| Security | Least privilege, secret isolation, proper principal/scope/tool auth. |
| Container | Non-root, sensible resource limits, zero secrets in artifacts. |
| Multi-instance | Session/canary/rolling update strategy tested. |
| Upgrades | Compatibility matrix, pinned versions, release notes, rollback plan. |
| Side-effecting operations | No blind retries; reconciliation exists for unknown outcomes. |
| Observability | Logs, metrics, traces/correlation, and alerting in place. |
| Evidence | Tests run against **real artifacts/processes/images**, not just mocked business methods. |

## 25. Common Pitfalls Moving from Demo to Production

**Pitfall 1: Relying solely on `spring.main.banner-mode=off` to assume STDIO stdout is clean.**

The banner is not the only log source. Loggers, launch scripts, exceptions, or third-party libraries can still write to `System.out`. Contract-test the entire protocol channel.

**Pitfall 2: Using `docker run -it` for STDIO because it resembles terminal execution.**

A pseudo-TTY can alter framing, echo input, and merge streams. When a Client expects pipes, use `-i`, not `-t`.

**Pitfall 3: Putting an STDIO JAR into a Kubernetes Deployment and calling it an HTTP MCP Server.**

STDIO does not listen on HTTP. You must configure and package a real HTTP transport, or build an explicit bridge (not a default pattern).

**Pitfall 4: Assuming `/mcp` works just because a Spring Boot web server is running.**

A web runtime does not create an MCP endpoint on its own. You need the proper MCP starter/transport config/version and a handshake test.

**Pitfall 5: Checking only HTTP health 200.**

Health proves one readiness layer; it is insufficient for MCP initialize, capability negotiation, tool calls, and auth.

**Pitfall 6: Combining STDIO and HTTP in one profile to save an artifact.**

This can accidentally expose internal tools over the network. Enable both simultaneously only when security and lifecycle are explicitly designed and tested.

**Pitfall 7: Baking access tokens into Dockerfile images or build logs.**

Secrets can linger in registry layers, build caches, and CI logs. Use a secret manager or least-privilege env injection; never store raw secrets in artifacts.

**Pitfall 8: Scaling HTTP replicas while ignoring session semantics.**

For stateful Servers, follow-up requests may hit different replicas. Test your state strategy and rolling drain behavior.

**Pitfall 9: Upgrading the server JAR without testing active Clients.**

Tool names, schemas, result types, and MCP protocol/capabilities can change. Run compatibility tests against the actual pinned Client versions in use.

**Pitfall 10: Retrying every tool when a rollout drops connections.**

A write tool may have already committed. Distinguish read-only from side-effecting operations, enforce idempotency, and reconcile outcomes.

## 26. Self-Check Questions

**1. What is the fundamental difference between packaging an STDIO and an HTTP MCP Server?**

STDIO is a program launched by the Host communicating over `stdin/stdout`; HTTP is a service listening on an HTTP(S) endpoint requiring gateway/network/auth/session/health/scaling configuration. Both transports share the MCP goal but differ in runtime and failure modes.

**2. Why must an STDIO Server never write logs to stdout?**

Because stdout is the JSON-RPC protocol channel. Any non-MCP line can break framing or the handshake. Use stderr or a separate collector for logs.

**3. Is turning off the Spring Boot banner enough to guarantee clean stdout?**

No. Loggers, launch scripts, and libraries can still write to stdout. Test the full protocol stream end-to-end.

**4. Can `docker run -it` be used to run MCP STDIO reliably?**

Not as a default. A TTY can echo/merge streams and alter framing. When the Host uses STDIO pipes, use `-i` without `-t`.

**5. If you put an STDIO container in a Pod, will a Kubernetes Service automatically wire stdin/stdout to another Client Pod?**

No. A Kubernetes Service routes network connections; STDIO pipes belong to a process. Either the Host owns the pipe or you build a custom bridge—there is no automatic wiring.

**6. Does a Spring Boot application listening on port 8080 guarantee MCP Streamable HTTP support?**

No. You need the right adapter/starter, endpoint, and protocol configuration, verified by testing `initialize`/`tools/list`/`tools/call` over HTTP.

**7. Why must you check `tools/list` after changing profiles?**

Because profile or bean selection can hide, omit, or accidentally expose an admin tool. The live tool list is the runtime contract evidence.

**8. Is an HTTP readiness probe returning 200 enough to conclude tools work?**

No. It does not prove MCP handshake, authentication, schemas, or business services work. Separate MCP smoke tests are required.

**9. Why can increasing replica counts break MCP HTTP Clients?**

If the Server keeps session state in per-replica memory, subsequent requests can land on a different replica. You need a tested session strategy/affinity or stateless support.

**10. When deploying HTTP behind a reverse proxy, what must be verified?**

TLS, authentication headers, MCP route, content/accept headers, streaming/buffering, timeouts, session headers, request size limits, log redaction, shutdown/draining, and trace context if used.

**11. Does a valid access token authorize every tool?**

No. The Server still needs issuer/audience/scope checks, tenant isolation, and object-level authorization; impactful actions may also require separate user confirmation.

**12. Why shouldn't `latest` be the sole production image tag?**

Mutable tags make rollouts hard to reproduce; Pods may run different images. Pinning immutable versions/digests/checksums enables reliable verification and rollbacks.

**13. When upgrading Spring AI/MCP SDK, is testing Server startup enough?**

No. You must test negotiated MCP protocol versions, tool schemas, transport/session semantics, error behavior, auth, and compatibility with older Clients.

**14. Does rolling back an HTTP image undo orders already created?**

No. Deployment rollback only swaps running code; side effects require business idempotency, auditing, and reconciliation.

**15. When an STDIO Client cancels a tool request, should it immediately kill a shared process?**

Not if the process is serving other calls. Cancel the specific execution per lifecycle when supported; process termination is an escalation step guided by ownership rules.

**16. Why must secrets for dev/staging/prod be separated?**

To prevent tests from affecting production, limit credential blast radius, and enforce least privilege and rotation per environment.

**17. Is a native executable always better than a JAR for Spring AI MCP?**

No. Startup time and memory may improve, but AOT, reflection, SSL/serialization, STDIO/HTTP transports, and compatibility all require verification. A JAR is often the easier baseline to operate.

**18. If Spring AI `ChatClient` answers correctly, does that prove the MCP Server is packaged properly?**

No. The model might answer from training knowledge or cache without calling any tool. Test the protocol and tool execution directly against the real artifact.

**19. Why shouldn't the exact same transport configuration be reused across every environment without validation?**

Because local, CI, staging, and prod differ in security, networking, and lifecycle. Misconfiguration can unintentionally expose HTTP, point to the wrong backend, or leak secrets into images.

**20. If the Server receives a write request and the connection drops mid-rollout, what is the safe behavior?**

Never blindly retry as a new transaction. Record an unknown outcome, reconcile via a business operation ID/idempotency key, and report completion only with verified evidence.

---

**Remember:** Deploying a Spring AI MCP Server successfully takes more than building a JAR or running Docker. **STDIO** is a **Host-owned child process** that must keep **stdout strictly JSON-RPC and stderr for logs**, with verified command/args/env, process isolation, and cleanup. **Streamable HTTP** is a **network service** requiring the right starter/endpoint, TLS/auth, reverse proxy rules, streaming, readiness, session strategy, resource limits, and rolling drain. Use **profiles and immutable artifacts** to isolate environments, never let a transport/profile accidentally expose tools, test **`initialize` → `tools/list` → `tools/call`** against real artifacts, monitor observability, pin dependency/protocol compatibility, and rehearse canary/rollback drills. For side-effecting tools, **infrastructure rollback is not business rollback**: always preserve authorization, idempotency, and reconciliation state.
