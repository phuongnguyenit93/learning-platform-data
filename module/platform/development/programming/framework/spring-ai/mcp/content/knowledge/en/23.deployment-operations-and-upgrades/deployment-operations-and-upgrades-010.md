# Reviewing Package, Starter, Annotation, and Transport Changes During Upgrades

> **Chapter:** Deployment, Operations, and Upgrades  
> **Module:** SPRING_AI_MCP  
> **Context:** Spring AI lets AI applications use the Model Context Protocol (MCP) to access tools, resources, and prompts under a unified contract. When upgrading Spring AI, Spring Boot, or the MCP Java SDK, breakages go far beyond Java compilation failures: dependency coordinates, annotation packages, JSON Schemas, auto-configuration, transports, and MCP Client/Server lifecycles can all shift. Every upgrade must be verified across **multiple boundaries** before letting `ChatClient` invoke tools backed by real data or side effects.

This lesson uses publicly documented changes from **Spring AI 1.x → 2.0/2.1** and **MCP Java SDK 1.x → 2.x** as examples, while explaining the choice between legacy MCP and **`2026-07-28` (`MODERN`)**. Not every application runs those exact versions; build a *source version → target version* table before copying any command or configuration.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish upgrading **Java dependencies**, updating **source imports**, verifying **annotation scanners**, and migrating **protocols/transports**.
2. Inventory Spring Boot, Spring AI BOM, MCP Java SDK, modules/starters, configurations, and connected clients/servers.
3. Audit specifically how `org.springaicommunity.mcp.*` annotation packages moved into `org.springframework.ai.mcp.annotation.*`.
4. Recognize the move of Maven artifacts `mcp-spring-webflux` and `mcp-spring-webmvc` into Spring AI, and inspect relocated transport classes.
5. Select and verify starters for standard/WebFlux clients and STDIO/WebMVC/WebFlux servers.
6. Verify `@McpTool`, `@McpToolParam`, `@McpResource`, `@McpPrompt`, `@McpComplete`, registration, and generated JSON Schemas post-upgrade.
7. Understand differences among legacy SSE, Streamable HTTP, stateless transport, and MCP `2026-07-28` `MODERN`.
8. Adapt customizer APIs and MCP SDK 2.x validation behavior without breaking auth headers or tool contracts.
9. Design contract tests verifying `tools/list`, `tools/call`, `resources/read`, `prompts/get`, sync/async, ACLs, and network failures.
10. Execute canary/blue-green rollouts, monitor results, protect secrets, and maintain viable rollback plans.

---

## 1. Upgrading Is More Than Changing One Version Line

A typical system looks like this:

~~~mermaid
flowchart LR
  A["Spring Boot + Spring AI ChatClient"] --> B["ToolCallbackProvider"]
  B --> C["MCP Client starter / SDK"]
  C --> D["STDIO, SSE, or HTTP"]
  D --> E["MCP Server starter / SDK"]
  E --> F["@McpTool / @McpResource / @McpPrompt"]
  F --> G["Domain service / DB / external API"]
~~~

When swapping dependencies, at least five categories of change occur:

| Category | Example | If Missed |
| --- | --- | --- |
| **Build / dependency** | Starter artifact renamed; transitive SDK shifted | `ClassNotFoundException`, `NoSuchMethodError` |
| **Source / package / API** | Annotation and transport imports relocated | Compile errors; callbacks/beans fail to run |
| **Runtime auto-configuration** | Scanner, `SYNC`/`ASYNC`, capability defaults | Server boots yet `tools/list` is empty |
| **Wire protocol / transport** | SSE → Streamable HTTP; legacy → `MODERN` | Incompatible handshakes, endpoints, or responses |
| **Contracts & security** | `inputSchema`, auth headers, tenant scoping | Broken tools, lost access checks, duplicate writes |

**Compilation success does not equal integration success.** An annotation skipped by the scanner can let the server boot normally while every tool vanishes. An HTTP endpoint returning `200` can still carry `CallToolResult.isError=true`.

### 1.1. Pick One Primary Change per Rollout

Avoid combining simultaneously:

- A Spring Boot major upgrade.
- A Spring AI major upgrade.
- Jumping multiple MCP Java SDK majors.
- Switching WebMVC ↔ WebFlux.
- Moving SSE to Streamable HTTP.
- Switching legacy protocol to `MODERN`.
- Changing authentication and business tool schemas.

When everything changes at once, a timeout or missing tool becomes impossible to isolate cleanly. Prefer **upgrading libraries while keeping the current protocol**, verifying stability, and only then migrating transports or protocols. If dependencies force simultaneous shifts, split them into independent test and deployment gates.

## 2. Preflight: Inventory Before Touching Code

Capture a **baseline manifest**. Values below are **examples**, not real versions for every project.

~~~yaml
baseline:
  java: "21"
  springBoot: "3.x"
  springAiBom: "1.1.x"
  mcpJavaSdk: "1.x, resolved from dependency tree"
  mcpProtocol: "legacy"
  appClient:
    starter: "spring-ai-starter-mcp-client-webflux"
    type: "SYNC"
    transport: "streamable-http"
    endpoint: "/mcp"
  mcpServer:
    starter: "spring-ai-starter-mcp-server-webmvc"
    type: "SYNC"
    protocol: "STREAMABLE"
  operations:
    tools: ["get_order_status", "create_return_request"]
    resources: ["kb://policy/{id}"]
    prompts: ["explain-return-policy"]
  authorization: "HTTP principal + per-tool/tenant ACL"
  releaseStrategy: "canary with tested rollback"
~~~

For a real project, add:

- Spring Boot patch, JDK baseline, and OS/container base image.
- Spring AI BOM version (plus parent/dependencyManagement).
- **Actually resolved** MCP SDK version, not just what `pom.xml` suggests.
- Coordinates for annotations, MCP transports, model providers, and WebFlux/WebMVC.
- Which external clients call your MCP Server (IDE hosts, agents, internal apps).
- Endpoints, reverse proxies, TLS, `Origin`/CORS, authentication, and timeouts.
- Session/reconnect behavior, SSE streaming, progress/logging/notifications/roots/sampling/elicitation.
- Current tool names, URI templates, prompt names, and JSON Schemas.
- Side effects, idempotency, tenant permissions, quotas, audits, and metrics.
- Data rollback feasibility if database migrations occur.

### 2.1. Inspect the Dependency Graph, Not Just `pom.xml`

Commands **for learners to run in their own projects**, not executed inside this STEP 4 lesson:

~~~bash
# Maven, run inside the real project
mvn dependency:tree -Dincludes=org.springframework.ai,io.modelcontextprotocol.sdk
mvn help:effective-pom

# Gradle, run inside the real project
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency mcp --configuration runtimeClasspath
~~~

In PowerShell or Windows, use `gradlew.bat` where appropriate. When a BOM manages a version, read the **resolved version** from build output. Never force a newer MCP SDK version unless Spring AI explicitly declares compatibility.

### 2.2. Build a Change Matrix

| Inventory Item | Baseline | Target | Evidence |
| --- | --- | --- | --- |
| Spring Boot | 3.x | Selected target | Release notes + build |
| Spring AI BOM | 1.1.x | 2.x | Official upgrade notes |
| MCP Java SDK | 1.x | 2.x | Resolved dependency tree |
| Annotation package | `org.springaicommunity...` | `org.springframework.ai.mcp.annotation...` | Compile + scanner tests |
| Transport classes | Legacy SDK packages | New Spring AI packages | Compile + integration |
| MCP protocol | Legacy | Keep legacy or `MODERN` | Live wire tests |
| Server capabilities | Tools/resources/prompts | Preserve expected contract | `tools/list`, `resources/list`, `prompts/list` |
| Security | Existing filters/ACLs | Equivalent or stricter policy | AuthZ tests |
| Observability | Logs/traces/metrics | Zero coverage loss | Dashboards/smoke tests |

Never mark `READY` while any evidence cell stays blank.

## 3. BOM and Dependency Compatibility

The Spring AI BOM aligns versions across Spring AI modules and related dependencies. In Maven, declare one version source in `dependencyManagement`:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.ai</groupId>
      <artifactId>spring-ai-bom</artifactId>
      <version>${spring-ai.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
  </dependency>
</dependencies>
~~~

`${spring-ai.version}` is a **project-chosen property**; never replace it with a guessed version. In Gradle:

~~~groovy
dependencies {
    implementation platform(
        "org.springframework.ai:spring-ai-bom:${springAiVersion}")
    implementation "org.springframework.ai:spring-ai-starter-mcp-client"
}
~~~

This Gradle snippet only illustrates version alignment; how `springAiVersion` is declared depends on your build. With version catalogs or Spring's dependency-management plugin, follow your project's mechanism to avoid duplicate declarations.

### 3.1. Common Trap: Resolving Incompatible Versions

Example: Spring AI BOM picks MCP SDK version A, while a plugin or transport pulls SDK version B. You may see:

~~~text
NoSuchMethodError: ...CallToolResult.builder(...)
ClassNotFoundException: ...McpClientCustomizer
NoClassDefFoundError: ...McpSchema$...
```

These are **illustrative failure patterns**; not every mismatch prints these exact messages.

How to diagnose:

1. Inspect the **runtime** dependency tree.
2. Locate duplicates/overrides under `io.modelcontextprotocol.sdk`.
3. Check dependencies managed by the Spring AI BOM.
4. Inspect which classes/packages actually exist inside the target JAR.
5. Cross-check the release compatibility statement.
6. Fix the root version skew instead of piling on extra older JARs.

### 3.2. Never Mix Spring Boot and Spring AI Versions by Guesswork

Spring AI 2.1.x may have different Java/Spring Boot requirements than 1.x. An app still on Boot 3 should not jump a Spring AI major without checking the **release support matrix**. When a Boot major upgrade is required, test web servers, Micrometer/Security, and transports—not just MCP tool classes.

## 4. Package Migration: MCP Annotations Move Into Spring AI

A prominent change in Spring AI 2.0: the annotation library formerly under `org.springaicommunity:mcp-annotations` moved directly into Spring AI modules.

| Old Location | New Location |
| --- | --- |
| `org.springaicommunity.mcp.annotation.*` | `org.springframework.ai.mcp.annotation.*` |
| `org.springaicommunity.mcp.method.*` | `org.springframework.ai.mcp.annotation.method.*` |
| `org.springaicommunity.mcp.provider.*` | `org.springframework.ai.mcp.annotation.provider.*` |

Example import updates:

~~~java
// BEFORE: older line using Spring AI Community MCP annotations
import org.springaicommunity.mcp.annotation.McpTool;
import org.springaicommunity.mcp.annotation.McpPrompt;
import org.springaicommunity.mcp.annotation.McpResource;

// AFTER: Spring AI 2.x
import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpPrompt;
import org.springframework.ai.mcp.annotation.McpResource;
~~~

If the project directly declared:

~~~xml
<dependency>
  <groupId>org.springaicommunity</groupId>
  <artifactId>mcp-annotations</artifactId>
</dependency>
~~~

remove it when moving to `org.springframework.ai:spring-ai-mcp-annotations`, or let the MCP Boot starters pull in the new module cleanly. **Never keep both annotation packages side-by-side** just "to clear compile errors": scanners and registration can bind the wrong annotation class and make builds brittle.

### 4.1. Types to Search When Refactoring

- `@McpTool`, `@McpToolParam`.
- `@McpResource`, `@McpPrompt`, `@McpComplete`.
- `@McpSampling`, `@McpElicitation`, `@McpLogging`, `@McpProgress`.
- Providers such as `SyncMcpToolProvider` and `AsyncMcpPromptProvider`.
- Special parameters: request contexts, `McpMeta`, progress tokens, exchange/transport contexts.
- Bean registrations and any reflection-based or string class-name references.

Treat import updates as a **tested source migration**, not a blind find-and-replace, because new packages may retain similar names while changing method signatures.

### 4.2. Properly Imported `@McpTool` Can Still Fail to Register

A tool definition:

~~~java
import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderReadTools {

    @McpTool(
        name = "get_order_status",
        description = "Reads order status per caller permissions")
    public String getOrderStatus(
        @McpToolParam(
            description = "Order ID",
            required = true)
        String orderId) {

        // Application-defined domain service checks caller/tenant;
        // static return only illustrates declaration syntax.
        return "STATUS_REQUIRES_DOMAIN_SERVICE";
    }
}
~~~

**This is an annotation skeleton, not a real data handler.** Security enforcement belongs inside services/adapters using verified callers, never trusting model-supplied `orderId`s alone.

Reasons the scanner misses a tool post-upgrade:

1. The bean sits outside component scanning.
2. Old annotation imports still linger.
3. The scanner is disabled or not auto-configured.
4. Server `SYNC`/`ASYNC` mode mismatches the method signature.
5. The bean is registered twice via another path, causing duplicates/conflicts.
6. The `tool` capability is disabled or filtered out by a converter/filter.
7. Custom auto-configuration overrides drop the provider.

**Invoke `tools/list` on the live server** to confirm registration—never rely solely on Java unit tests.

## 5. Spring MVC / WebFlux Transport Modules Changed Group and Package

Spring AI 2.0 moved Spring-specific transports out of the MCP Java SDK into Spring AI.

### 5.1. Maven Group IDs

| Module | Before (Older Lines) | After Moving to Spring AI 2.x |
| --- | --- | --- |
| `mcp-spring-webflux` | `io.modelcontextprotocol.sdk:mcp-spring-webflux` | `org.springframework.ai:mcp-spring-webflux` |
| `mcp-spring-webmvc` | `io.modelcontextprotocol.sdk:mcp-spring-webmvc` | `org.springframework.ai:mcp-spring-webmvc` |

This applies to **Spring-specific transport modules**. Do not assume every MCP Java SDK artifact moved to Spring AI; core SDK classes remain under `io.modelcontextprotocol`.

### 5.2. Illustrative Class Imports

| Class | Old Package | New Package |
| --- | --- | --- |
| `WebFluxSseServerTransportProvider` | `io.modelcontextprotocol.server.transport` | `org.springframework.ai.mcp.server.webflux.transport` |
| `WebFluxStreamableServerTransportProvider` | `io.modelcontextprotocol.server.transport` | `org.springframework.ai.mcp.server.webflux.transport` |
| `WebMvcSseServerTransportProvider` | `io.modelcontextprotocol.server.transport` | `org.springframework.ai.mcp.server.webmvc.transport` |
| `WebMvcStreamableServerTransportProvider` | `io.modelcontextprotocol.server.transport` | `org.springframework.ai.mcp.server.webmvc.transport` |
| `WebFluxSseClientTransport` | `io.modelcontextprotocol.client.transport` | `org.springframework.ai.mcp.client.webflux.transport` |
| `WebClientStreamableHttpTransport` | `io.modelcontextprotocol.client.transport` | `org.springframework.ai.mcp.client.webflux.transport` |

This table reflects the migration described in Spring AI upgrade notes; packages may still evolve in future releases. Applications relying purely on starter auto-configuration without importing transport classes directly usually require fewer Java edits.

### 5.3. Errors from Old Imports

~~~text
package io.modelcontextprotocol.server.transport does not exist
cannot find symbol WebFluxStreamableServerTransportProvider
```

Even after fixing imports, verify:

- Correct endpoint paths.
- Proper Servlet/WebFlux runtime stack.
- SSE/Streamable HTTP headers and timeouts.
- Request cancellation, buffering, and reverse proxies.
- Authentication filters and HTTP `Origin` validation.
- Streaming does not silently degrade into blocking calls.

**Fixing imports is only step one**, not proof that transport behavior works.

## 6. Auditing Spring AI MCP Starters

Spring AI 2.x documentation lists the main starters:

| Role | Starter | Notes |
| --- | --- | --- |
| Standard MCP Client | `spring-ai-starter-mcp-client` | STDIO, HTTP/SSE, Streamable HTTP; JDK `HttpClient` for legacy network |
| WebFlux MCP Client | `spring-ai-starter-mcp-client-webflux` | WebFlux-based network transport for legacy |
| STDIO MCP Server | `spring-ai-starter-mcp-server` | Enables `spring.ai.mcp.server.stdio=true` |
| WebMVC MCP Server | `spring-ai-starter-mcp-server-webmvc` | `SSE` / `STREAMABLE` / `STATELESS` / `MODERN` per version |
| WebFlux MCP Server | `spring-ai-starter-mcp-server-webflux` | Reactive HTTP transport |

For MCP `2026-07-28` modern, **Spring AI 2.1 docs** note that modern clients use JDK `HttpClient` transport across **both** client starters. Do not assume choosing `-webflux` automatically runs modern connections over WebFlux like legacy did.

### 6.1. Starter Names in Older Releases

Earlier Spring AI milestone lines standardized starter names following:

~~~text
spring-ai-mcp-{type}-spring-boot-starter
    ->
spring-ai-starter-mcp-{type}
~~~

**Never apply this rename formula blindly across every version.** Check your baseline POM/Gradle files, since 1.x GA releases may already use the newer names. And never add both old and new starters hoping one works.

### 6.2. Do Not Pick WebMVC and WebFlux Arbitrarily

If a project includes both `spring-boot-starter-web` and `spring-boot-starter-webflux`, Spring Boot may favor the servlet runtime based on classpath and config. A WebFlux-configured MCP server running inside a servlet app may fail to expose its endpoints as expected.

Verify:

- Resolved runtime application type.
- MVC vs. WebFlux transport beans.
- Actual endpoints exposed by the starter.
- Threading/streaming behavior and proxies.
- Zero duplicate auto-configurations binding two MCP endpoints on the same path.

Never add `spring-ai-starter-mcp-server-webflux` merely because one tool returns `Mono` while the rest of the app runs MVC without proper reactive design.

## 7. Separating Server Type, Protocol, and Transport

Three distinct axes exist:

1. **Server type:** `SYNC` vs. `ASYNC` (chooses programming model).
2. **Transport:** STDIO, WebMVC/HTTP, WebFlux/HTTP.
3. **Protocol:** legacy `SSE`, `STREAMABLE`, `STATELESS`, or `2026-07-28` `MODERN`.

### 7.1. Legacy STDIO Server Example

~~~yaml
spring:
  ai:
    mcp:
      server:
        stdio: true
        type: SYNC
~~~

Paired with `spring-ai-starter-mcp-server` in Spring AI 2.x. For STDIO, keep **`stdout` strictly for MCP messages**, send logs to `stderr`, and constrain process lifecycles and child credentials. Do not open an HTTP endpoint solely for easy debugging if unneeded.

### 7.2. WebMVC Streamable HTTP Server

~~~yaml
spring:
  ai:
    mcp:
      server:
        type: SYNC
        protocol: STREAMABLE
        annotation-scanner:
          enabled: true
~~~

Uses `spring-ai-starter-mcp-server-webmvc`. Verify real HTTP endpoints and reverse proxies rather than trusting hardcoded URLs from old tutorials.

### 7.3. WebFlux Streamable HTTP Server

~~~yaml
spring:
  ai:
    mcp:
      server:
        type: ASYNC
        protocol: STREAMABLE
        annotation-scanner:
          enabled: true
~~~

Uses `spring-ai-starter-mcp-server-webflux`; **verify asynchronous signatures on annotated methods** against your SDK version. Legacy lines may silently skip incompatible methods with only a log warning.

### 7.4. Modern MCP `2026-07-28` Server

~~~yaml
spring:
  ai:
    mcp:
      server:
        protocol: MODERN
        type: SYNC
        modern:
          mcp-endpoint: /mcp
~~~

This illustrates WebMVC/WebFlux modern config in Spring AI 2.1—not a drop-in swap for legacy `STREAMABLE`. Modern requires **MCP Java SDK 2.2.0 or newer** per Spring AI 2.1 docs; never just flip the property while leaving an older SDK in place.

### 7.5. `SYNC`/`ASYNC` Also Needs Regression Tests

A subtle difference that easily trips teams up:

- Some legacy annotation scanners register only methods matching exact sync/async signatures.
- Modern server docs note that async servers can adapt certain blocking methods via appropriate scheduling, while sync servers still skip incompatible `Mono`/`Publisher` methods.
- A multi-element `Flux` does not turn one MCP request into unlimited responses; requests typically yield **one result**. Under modern async, methods returning `Flux` may be rejected at registration.

Therefore **consult docs for your exact protocol and version**, and inspect `tools/list`/`resources/list` after startup rather than assuming identical registration rules across versions.

## 8. Clients: STDIO, SSE, and Streamable HTTP

An MCP Client can connect to multiple servers with distinct settings. With the Spring AI client starter:

~~~yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        request-timeout: 20s
        stdio:
          connections:
            local-kb:
              command: java
              args:
                - -jar
                - /app/kb-mcp-server.jar
        streamable-http:
          connections:
            orders:
              url: https://mcp-orders.example.test
              endpoint: /mcp
~~~

This is a **deployment contract template**. Paths and hostnames are illustrative; in real systems never commit secrets into YAML, verify JAR readability, and sandbox child processes.

### 8.1. Legacy SSE Is Not Streamable HTTP

For legacy SSE, a client config may look like:

~~~yaml
spring:
  ai:
    mcp:
      client:
        sse:
          connections:
            old-orders:
              url: https://legacy-mcp.example.test
              sse-endpoint: /sse
~~~

For Streamable HTTP:

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://mcp-orders.example.test
              endpoint: /mcp
~~~

`/sse` and `/mcp` are not two aliases for the same endpoint. Legacy SSE splits the stream/event path from the message POST endpoint; Streamable HTTP uses a distinct request/response endpoint with optional HTTP GET/SSE per protocol and implementation. Reverse proxies must configure buffering and timeouts accordingly.

In Spring AI 2.1, server SSE is marked **deprecated** in docs in favor of Streamable HTTP; that does not mean every legacy client immediately speaks Streamable HTTP.

### 8.2. Switching Client Transport Should Not Break Tool Contracts

Even when tool names stay identical, test:

- Handshake and protocol version negotiation.
- Live `tools/list` or discovery.
- `tools/call` with exact JSON Schemas.
- Resource URIs and prompt messages.
- Error mapping, cancellation, progress, and reconnects.
- Authentication and `Origin`/CORS protections.
- Streaming through reverse proxies and load balancers.
- Request timeouts, retry idempotency, and quotas.

Changing transports while overlooking proxy buffering can let the backend finish while the client times out and **accidentally retries a write tool**.

## 9. MCP `2026-07-28` `MODERN` Is a Major Protocol Shift

Spring AI 2.1 supports modern MCP `2026-07-28`. It is **far more** than setting `protocol: MODERN` on the server.

| Aspect | Legacy `STREAMABLE` / `STATELESS` | `MODERN` `2026-07-28` |
| --- | --- | --- |
| Initialization | Typically `initialize` / capabilities handshake | **No `initialize`**; uses `server/discover` |
| State | Stateful or stateless per transport | Protocol-level stateless |
| HTTP | Streamable HTTP POST plus optional GET/SSE | POST requests; short-lived event streams when needed |
| Version/capability info | Follows legacy lifecycle | Every request carries `_meta` |
| Server notifications | Per session/transport support | Via `subscriptions/listen` |
| Elicitation / sampling / roots | May be in-call server→client requests in some versions | Multi-round-trip via `input_required` |
| Logging | Legacy notifications / log levels | Deprecated; per-request stream / opt-in |
| Ping | Optionally supported | Removed in modern model |
| Java types | Legacy `io.modelcontextprotocol.client.*` | Modern `io.modelcontextprotocol.modern.client.*` |

Verify characteristics against your actual SDK/transport. **Never replay 2025 request/response fixtures against a modern server and blame the server for failing.**

### 9.1. Modern Clients Configured per Connection

Spring AI 2.1 example:

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://orders.example.test
              protocol: MODERN
              client-scope: PER_REQUEST
            knowledge:
              url: https://kb.example.test
              protocol: LEGACY
~~~

Spring AI docs note that legacy and modern connections can coexist inside one application, yet their **client objects, transports, and metadata differ**. When a provider aggregates tools across connections, resolve duplicate names via explicit prefixes and filters.

### 9.2. `client-scope` Is a Security Boundary

Modern clients offer scope modes:

| Scope | When to Use | Risk |
| --- | --- | --- |
| `PER_REQUEST` | Each request carries distinct identity | Cost of creating/resolving per-request clients and contexts |
| `SHARED` | Single service identity; user-independent data | Auth/tenant leakage if misused for multi-user workloads |
| `CUSTOM` | Custom selection policy per request/tenant | Must manually safeguard identity and lifecycles |

Never switch from `PER_REQUEST` to `SHARED` just to shave latency if tools return user-scoped data. Even when tool lists are cached, credentials and ACLs on every invocation must stay strict.

### 9.3. `request-timeout` Differs from `modern.call-timeout`

Modern mode can span multiple exchanges while awaiting user input. Spring AI separates:

- `spring.ai.mcp.client.request-timeout`: timeout for **one exchange**.
- `spring.ai.mcp.client.modern.call-timeout`: timeout for the **entire modern call**, including multiple input rounds.

Never pick new timeouts merely by copying a legacy number; align `ChatClient` SLAs, per-exchange limits, multi-round-trip budgets, and backend deadlines.

### 9.4. `input_required` and Idempotency

In modern mode, servers can request extra input via `InputRequiredResult`. The client resubmits the operation with `inputResponses` and a server-sealed `requestState`.

If the operation has side effects:

- Never execute mutations before required approvals and capabilities pass.
- Verify `requestState` integrity and enforce TTLs.
- Across multiple replicas, configure a consistent `request-state-secret` per docs.
- Enforce business operation IDs and idempotency to prevent double-writes.
- Test user declines/cancellations, timeouts, and sessionless load balancing.

### 9.5. Protocol Cutover Checkpoints

Never flip 100% of clients and servers in one shot if external consumers remain:

1. Audit the capability matrix of every external client/SDK.
2. When serving both legacy and modern, deploy separate versioned endpoints rather than assuming one endpoint handles both.
3. Canary a small cohort of modern callers first.
4. Verify discovery, tool schemas, resources/prompts, and auth scopes.
5. Keep legacy paths active through the rollback window if policy permits.
6. Retire legacy only after all consumers confirm migration.

## 10. Annotation Scanners and Tool/Resource/Prompt Registration

Spring AI 2.x starters support annotation scanners:

~~~yaml
spring:
  ai:
    mcp:
      server:
        annotation-scanner:
          enabled: true
      client:
        annotation-scanner:
          enabled: true
~~~

Client and server settings govern **different roles**. Never confuse enabling the client scanner with registering server `@McpTool` handlers.

### 10.1. Core Annotations

| Annotation | Role | Contract to Test |
| --- | --- | --- |
| `@McpTool` | Exposes tool + JSON schema | `tools/list`, `tools/call`, `inputSchema` |
| `@McpToolParam` | Describes/marks required params | Types, required flags, descriptions |
| `@McpResource` | Resource with URI/template | `resources/list`, `resources/templates/list`, `resources/read` |
| `@McpPrompt` | Prompt template | `prompts/list`, `prompts/get` |
| `@McpComplete` | Completions for prompts/resources | Capability and completion requests |
| `@McpLogging` | Client log receiver when supported | Subscription/notification contracts |
| `@McpSampling` | Client sampling when supported | Authorization + capability gating |
| `@McpElicitation` | Input collection when supported | User consent/cancel and SDK capabilities |

Never assume identical annotation names mean identical lifecycles or signatures. Modern mode specifically alters in-call sampling, elicitation, and roots.

### 10.2. Verify Request Context API Changes by Version

Older codebases may accept `McpSyncServerExchange`, `McpTransportContext`, or `McpMeta`. Newer annotation releases provide `McpSyncRequestContext`/`McpAsyncRequestContext` for unified request context access per docs.

Meanwhile, modern introduces `McpModernRequestContext` and multi-round-trip semantics. **Never just rename the class** if the handler previously invoked in-call ping, sampling, or elicitation.

Checklist:

- Sync/async signature matches server type.
- Special context parameters never leak into tool JSON schemas.
- Metadata and identities are read from trusted sources.
- No code assumes every context has a legacy session or exchange.
- Progress/logging emits only when protocol and client capabilities allow.
- Reactive handlers emit strictly **one result** per contract.

### 10.3. Structural Snapshots, Not Just Raw JSON Diffs

Tests should compare semantic fields:

~~~text
tool name
description/title if used by client
inputSchema.type / properties / required / additionalProperties
outputSchema if present
readOnly/idempotent hint annotations
requiredCapabilities if used
resource.uriTemplate / mimeType
prompt name / required args
```

Do not depend on JSON key order. Intentional wording tweaks to display titles/descriptions may be acceptable, whereas renaming a tool or dropping a required parameter is a breaking contract change needing review.

## 11. MCP SDK 2.x Changes Validation and JSON Schema Handling

Per Spring AI 2.0 upgrade notes, upgrading MCP Java SDK from `1.1.x` to `2.0.0` introduces key changes:

1. Server-side JSON Schema validation of tool arguments is enabled by default.
2. On validation failure, the SDK may return `CallToolResult` with `isError=true` instead of invoking your handler.
3. `McpSchema.Tool.inputSchema()` and `outputSchema()` changed from a `JsonSchema` record to `Map<String,Object>`.
4. Several builder constructors and HTTP transport customizers changed APIs.
5. Several sealed schema interfaces are no longer sealed.

### 11.1. Checking Actual Schema Types Post-Upgrade

Before (older API line):

~~~java
McpSchema.JsonSchema input = tool.inputSchema();
~~~

After (MCP SDK 2.x):

~~~java
Map<String, Object> input = tool.inputSchema();
~~~

Both are **SDK-version-specific snippets**; never mix them in one codebase. If your project inspects schemas directly, audit generics, type conversions, JSON serialization, and `$ref` handling.

### 11.2. Stricter Validation Can Expose Non-Conforming Inputs

Example:

~~~json
{
  "name": "quote_shipping",
  "arguments": {
    "postalCode": "01234",
    "weightGrams": "1000"
  }
}
~~~

If `weightGrams` is declared as a JSON integer, passing string `"1000"` fails strict schema validation. Previously, loose type coercion may have let it slip through.

Proper fix:

1. Inspect live `tools/list.inputSchema`.
2. Fix client callers to send matching types.
3. Fix the server schema if the contract was misdeclared.
4. Confirm handlers cause **zero side effects** on invalid inputs.
5. Confirm `isError=true` is handled cleanly by `ChatClient`/tool wrappers.
6. Never disable validation merely "to quiet errors" without a security/risk review.

Some SDK releases offer a `validateToolInputs(false)` builder option—treat that as an **audited exception**, never a default upgrade workaround.

### 11.3. Separating Protocol Errors from Tool Execution Errors

| Layer | Example | Response |
| --- | --- | --- |
| HTTP | 401/403 from Security Filter | Fix auth; never blindly retry |
| JSON-RPC method | Unsupported method | Proper protocol error; handler never runs |
| MCP tool | `CallToolResult.isError=true` | Never treat HTTP 200 as success |
| Validation | Wrong type or missing required field | Rejected prior to side effects |
| Domain | Insufficient permissions or missing order | Return safe sanitized message |
| Transport | Timeout or reset mid-request | Outcome may be unknown |
| Model | Model calls obsolete tool name | Refresh discovery or fix prompt/policy |

When an SDK changes validation error mapping, **never hardcode assumptions that every failure becomes HTTP 400 or JSON-RPC `-32602`**. Test against your pinned server/version and assert zero business side effects.

## 12. Customizer APIs and Security Headers Also Changed

Upgrade notes document replacing `McpSyncClientCustomizer` and `McpAsyncClientCustomizer` with the generic `McpClientCustomizer<B>`.

Declaration pattern per release docs:

~~~java
// Legacy style:
McpSyncClientCustomizer oldCustomizer;

// Spring AI 2.x style:
McpClientCustomizer<McpClient.SyncSpec> newCustomizer;
~~~

This illustrates **type migration**, not a standalone compilable file. Async or transport builders use their corresponding generic type parameter.

### 12.1. HTTP Customization API Changes

In several MCP Java SDK 2.x builders:

~~~java
// Before:
HttpClientSseClientTransport.builder(baseUrl)
    .customizeRequest(request -> request.header(
        "X-Client-Version", "old"))
    .build();

// After:
HttpClientSseClientTransport.builder(baseUrl)
    .httpRequestCustomizer(request -> request.header(
        "X-Client-Version", "new"))
    .build();
~~~

**Never hardcode static bearer tokens into production examples.** Multi-user apps must inject tokens from verified callers at request time, scoped to the target MCP Server audience, with valid refresh handling and zero cross-user caching.

### 12.2. A Dangerous Migration Bug: Customizer Beans Silently Ignored

Upgrade notes warn that certain `McpSyncHttpClientRequestCustomizer`/`McpAsyncHttpClientRequestCustomizer` beans are no longer applied automatically by transport auto-configuration. Code compiles cleanly while outbound requests **silently lose authentication headers**.

Verify:

- `Authorization` headers actually appear on live outbound requests.
- Tokens belong to the right caller/service identity.
- Tenant A's token never reaches Server B.
- `Origin`/CORS/TLS and proxy paths match expectations.
- Customizer beans use the exact generic type and transport hook.
- Zero secrets enter logs or traces.
- Token refresh and request timeouts work properly.

Never stop at asserting the bean exists in the Spring context. Use a fake HTTP MCP Server asserting **header presence and accuracy with mock credentials**, without logging real tokens.

### 12.3. HTTP Header Normalization

WebMVC MCP transport upgrade notes mention normalizing header names passed to custom `ServerTransportSecurityValidator` instances to lowercase in certain releases.

Old code like:

~~~java
headers.get("Authorization")
~~~

can fail to match when the map holds `"authorization"`. HTTP header names are case-insensitive by spec; custom validators must perform case-insensitive lookups or follow the SDK contract rather than assuming transport casing. **This is a security regression test**, not a trivial string tweak.

## 13. `ChatClient` Integration and Tool Discovery Changes

A Spring AI app supplies discovered MCP tools to the model via:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.ToolCallbackProvider;

public ChatClient createChatClient(
        ChatModel model,
        ToolCallbackProvider mcpToolProvider) {

    return ChatClient.builder(model)
            .defaultToolCallbacks(mcpToolProvider)
            .build();
}
~~~

Verify exact APIs against your dependencies. Even more critical is verifying the post-upgrade contract:

- Does `ToolCallbackProvider` see the expected MCP tools for the caller?
- Did tool names or prefixes shift, causing the model to call the wrong tool?
- When two MCP servers expose `search`, are they filtered and prefixed safely?
- Was `toolcallback.enabled` accidentally flipped?
- Did `McpToolFilter` drop needed tools or expose restricted ones?
- When servers update catalogs, do clients refresh tools cleanly?
- Do models parse results, `structuredContent`, and errors accurately?
- Do mutating tools retain guards, approvals, and idempotency?

A changed tool prefix does not remove the tool from the server, yet **it breaks the name binding between model and client**.

### 13.1. Checking Multiple Client Connections

The Spring AI MCP client starter creates an MCP Client per configured connection and aggregates tools. Modern mode supports multiple `client-scope` strategies; never default to `SHARED` across connections if tokens or resources are user-specific.

Enforce ACLs on the **server side**, not just via client-side tool filtering. Hiding a tool from user B's list does not stop user B from sending `tools/call` directly.

## 14. Security When Upgrading Transports and Servers

Spring AI Server Boot Starter docs explicitly warn that HTTP-based MCP endpoints **do not receive authentication/authorization automatically from the starter**. You must configure Spring Security or an equivalent boundary.

### 14.1. Mandatory Checkpoints

1. Authenticate credentials and audiences at the HTTP MCP Server.
2. Authorize every tool, resource, and prompt by principal/tenant.
3. Validate scopes/ACLs on every invocation—never trust model-supplied metadata.
4. Enforce `Origin`, DNS-rebinding, and CORS guards and bound inbound requests.
5. Forward only allowlisted headers at reverse proxies.
6. Protect tokens with TLS; never put them in query strings, prompts, or logs.
7. Bound JSON bodies, timeouts, concurrency, and rate limits.
8. Never expose temporary unauthenticated endpoints during rollouts.
9. For STDIO, lock down child process permissions, working directories, and clean `stdout`.
10. For modern mode, test `client-scope` against identity isolation and private caching.

### 14.2. Switching Transports Changes the Attack Surface

STDIO exposes no HTTP listener; switching to WebMVC/WebFlux HTTP expands your network attack surface dramatically. Even a localhost-only MCP Server faces threats from browser tabs via `Origin`/DNS-rebinding attacks.

Never stop at "`curl` returned 200". Test that **unauthenticated requests are blocked** and **cross-tenant reads return zero data**.

## 15. Reverse Proxies, Sessions, and Streaming During Upgrades

With legacy transports, reverse proxies and load balancers affect:

- SSE response buffering.
- Idle timeouts and keepalives.
- HTTP POST/GET path rewrites.
- `Mcp-Session-Id` and session routing consistency.
- TLS termination and `Forwarded` headers.
- Re-authentication on stream reconnects.
- Backpressure and connection caps.
- Rolling-upgrade draining.

Modern `2026` is protocol-stateless yet **still requires infrastructure discipline**: multi-round-trip `requestState` needs consistent secrets/TTLs, `subscriptions/listen` holds open streams, and every request still requires auth.

### 15.1. Never Treat Reconnects as Safe Tool Replays

A dropped SSE/HTTP connection does not prove the server skipped execution. If `refund_payment` was sent, the server may have committed before the timeout. Never auto-retry write tools during transport migrations; enforce backend idempotency keys and reconciliation.

### 15.2. Upgrading Multiple Replicas Concurrently

During rolling updates:

1. Old and new MCP Servers handle traffic simultaneously.
2. Clients may hold legacy sessions or modern `requestState`.
3. Load balancers may route retries to a different replica.
4. Discovery caches may hold older tool schemas.
5. Auth policies may drift temporarily.

Test **old client → new server**, **new client → old server**, and **mixed server pools**. When incompatible, use blue-green endpoint routing and avoid mixing incompatible protocol versions inside one pool.

## 16. Step-by-Step Upgrade Planning

A low-risk runbook:

~~~mermaid
flowchart TD
  A["Inventory + dependency graph"] --> B["Pick target BOM/SDK/protocol"]
  B --> C["Build migration diff / compatibility matrix"]
  C --> D["Update dependencies/packages/customizers"]
  D --> E["Compile + unit tests"]
  E --> F["MCP contract tests over real transport"]
  F --> G["Security/failure tests"]
  G --> H["Canary deployment"]
  H --> I{"SLOs and contracts PASS?"}
  I -- "Yes" --> J["Phased rollout expansion"]
  I -- "No" --> K["Rollback/mitigate per playbook"]
  J --> L["Post-release monitoring + legacy cleanup"]
~~~

### Phase A — Baseline (Before Changes)

- Save inventory and dependency trees.
- Capture **semantic snapshots** of tool/resource/prompt schemas and catalogs.
- Document HTTP/STDIO paths, endpoints, and server types.
- Run smoke tests against the current version as a baseline.
- Record P50/P95 latency, tool error rates, timeouts/reconnects, and resource errors.
- Confirm old artifacts/images and rollback configs remain deployable.
- Flag any non-reversible database migrations.

### Phase B — Dependency and Source Upgrades

- Update Spring AI BOM per support matrix.
- Check resolved MCP SDK versions; avoid incompatible overrides.
- Update annotation and Spring transport imports.
- Remove replaced direct community/annotation dependencies.
- Update customizer generic types and HTTP request hooks.
- Update `Tool.inputSchema()` callers and builder signatures.
- Verify `SYNC`/`ASYNC` server method registration.
- Keep existing protocol/transport unchanged until libraries stabilize before attempting a separate protocol migration.

### Phase C — Contract and Security Testing

- Boot the real MCP Server in tests.
- Call `tools/list`, `resources/templates/list`, and `prompts/list`.
- Send known-valid and known-invalid tool calls.
- Verify JSON Schemas, hints, and ACL/tenant rules.
- Send requests directly via MCP Client, not only through `ChatClient`.
- Run through target transports with real clients.
- Verify auth headers, HTTP `Origin`, sessions, streams, and timeouts.
- Verify write tools never duplicate actions after dropped responses.

### Phase D — Canary / Rollout

- Target a small cohort of low-risk/test callers.
- Watch dashboards: error rates, missing tools, P95 latency, auth denials, reconnects.
- Keep high-risk or payment write tools disabled/restricted until idempotency passes.
- Diff response semantics between baseline and target.
- Expand only with stability evidence and an intact rollback path.

### Phase E — Post-Release

- Watch for delayed regressions: caches, subscriptions, long-lived sessions.
- Clean up obsolete legacy configs/dependencies to eliminate duplicate classes.
- Update runbooks, dependency inventories, and security controls.
- Document API and compatibility changes for future upgrades.

## 17. OpenRewrite Automates Code Edits, Not Contract Tests

Spring AI upgrade notes provide OpenRewrite recipes to migrate annotations, transports, and customizers. Running them helps:

- Update Maven dependency groups.
- Update Java import packages.
- Migrate customizer interfaces.
- Standardize syntax covered by the recipe.

However, **recipes often cannot fix**:

- Complex custom HTTP auth hooks.
- Dynamic tool naming or prefix logic.
- Semantic changes in JSON Schemas.
- Proxy routes, CORS/`Origin`, and timeouts.
- Authorization and tenant isolation logic.
- Modern protocol behavioral differences.
- Database idempotency and rollback safety.

Safe workflow when using recipes:

1. Commit/back up and isolate a migration branch.
2. Pick the **recipe matching your target version**—never blindly run an unpinned `main` branch URL.
3. Run in dev/test and inspect the full diff.
4. Review every dependency and import change manually.
5. Compile and run unit, contract, and security suites.
6. Never merge merely because the recipe exited cleanly.

**This STEP 4 lesson does not run OpenRewrite, Maven, Gradle, or edit any project files outside the assigned Markdown/YAML.** All commands shown are exercises for independent project repos.

## 18. Golden Contract Fixtures and Layered Tests

### 18.1. Sample Tool Contract Snapshot

~~~json
{
  "name": "get_order_status",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {"type": "string"}
    },
    "required": ["orderId"]
  }
}
~~~

This is an **abbreviated application fixture**, not a full MCP `tools/list` response. When diffing fixtures:

- Compare tool names, schema types/properties/required fields, and critical hints.
- Ignore JSON key ordering.
- Ignore ephemeral request IDs, timestamps, and opaque cursors.
- Permit intentional description/title edits if non-contractual.
- Confirm zero unauthorized tools appeared.
- Distinguish optional protocol fields from mandatory application commitments.

### 18.2. Verifying SDK 2.x Errors After Schema Changes

Wrong-type request example:

~~~json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {"orderId": 108}
  }
}
~~~

If `orderId` is declared as a string, verify rejection per **your SDK/protocol version**, not just HTTP status. Per Spring AI 2.0 notes, server-side validation may return `CallToolResult.isError=true` without invoking the domain service.

### 18.3. Testing Tool Calls Through `ChatClient`

Integration test using a **fake `ChatModel`**:

~~~text
ChatClient + fake model
  -> emits get_order_status(orderId="DH-108")
  -> ToolCallbackProvider resolves MCP tool
  -> MCP Client sends request through target transport
  -> MCP Server validates and authorizes
  -> domain fake returns known status
  -> ChatClient receives tool result and completes
~~~

Never rely on a live LLM for migration verification, as non-determinism alters tool choices. Run live-model evaluations separately.

## 19. Upgrade Contract Test Matrix

| ID | Scenario | Required Evidence |
| --- | --- | --- |
| P1 | Spring AI BOM resolves target versions | Dependency tree |
| P2 | Zero duplicate MCP SDK versions | Dependency conflict check |
| P3 | Community annotation dependency resolved | Compile + dependency tree |
| P4 | Updated annotation imports | Clean compile |
| P5 | Spring WebMVC transport imports valid | Compile + endpoint test |
| P6 | Spring WebFlux transport imports valid | Compile + endpoint test |
| P7 | Generic `McpClientCustomizer<B>` API works | Bean + transport test |
| P8 | Auth header customizer still fires | Fake authenticated server |
| P9 | `SecurityValidator` handles lowercase headers | Case-insensitive header tests |
| P10 | Tool scanner enabled + right package scan | `tools/list` |
| P11 | `@McpToolParam(required=true)` remains required | `tools/list.inputSchema` |
| P12 | Optional/default/null semantics preserved | Bad-argument tests |
| P13 | SDK 2.x server-side validation active | Handler skipped on invalid input |
| P14 | `Tool.inputSchema()` `Map` conversion | Compile + schema assertions |
| P15 | Output/`structuredContent`/result contract intact | MCP client parsing |
| P16 | `@McpResource` URI/templates | `resources/templates/list` + `resources/read` |
| P17 | `@McpPrompt` args/messages | `prompts/list` + `prompts/get` |
| P18 | `@McpComplete` capability | Completion request test |
| P19 | Sync method on `SYNC` server | Handler registered |
| P20 | Async method on `ASYNC` server | Handler registered and executes |
| P21 | Incompatible method signature | Warned/skipped cleanly and caught in CI |
| P22 | Client `toolcallback.enabled` | Provider exposes tools |
| P23 | Tool names/prefixes unchanged unexpectedly | `ChatClient` fake-model test |
| P24 | Multiple servers sharing tool name | Filter/prefix matches policy |
| P25 | STDIO `stdout` clean | Protocol framing test |
| P26 | STDIO child restart/exit | Lifecycle and cleanup |
| P27 | Legacy SSE endpoint | Handshake + stream |
| P28 | Streamable HTTP endpoint | POST/GET per protocol |
| P29 | Proxy buffering disabled where needed | Streaming/TTFB test |
| P30 | Legacy stateful session | Routing/session consistency |
| P31 | Modern `server/discover` | Discovery contract |
| P32 | Modern per-request `_meta` | Version/capability fields |
| P33 | Modern `client-scope=PER_REQUEST` | Tenant isolation |
| P34 | Modern `client-scope=SHARED` only when valid | Zero cross-user leakage |
| P35 | Modern input-required/approval | Multi-round-trip safety |
| P36 | Modern `requestState` across replicas | Secret/TTL/load balancing |
| P37 | `subscriptions/listen` if used | Notification/caching behavior |
| P38 | Unauthenticated HTTP endpoint call | 401/403 or blocked per policy |
| P39 | Cross-tenant tool call | Denied with zero data leaks |
| P40 | Cross-tenant resource read | Denied with isolated caches |
| P41 | `Origin`/CORS/DNS-rebinding defenses | Negative security tests |
| P42 | Client token refresh | Zero accidental admin fallback |
| P43 | Write tool timeout after commit | Zero duplicate actions |
| P44 | HTTP 200 + `isError=true` | Treated as tool error |
| P45 | Model calls obsolete unknown tool | Zero silent fallback to dangerous tools |
| P46 | MCP Server unavailable | Proper timeouts/fallbacks |
| P47 | SSE disconnect/reconnect | Zero write-tool replays |
| P48 | Retry budgets / circuit breakers | Zero retry storms |
| P49 | Metrics/spans/logs post-upgrade | Observability preserved |
| P50 | Raw prompts/tokens kept out of logs | Sensitive canary check |
| P51 | Legacy client → new server | Explicit compatibility verdict |
| P52 | New client → legacy server | Explicit compatibility verdict |
| P53 | Mixed old/new server replicas | Zero incompatible routing |
| P54 | Rollback image/config | Viable with smoke tests |
| P55 | Non-reversible DB/schema migration | Mitigated prior to release |
| P56 | Canary error/latency SLO | Release gate passed |

### 19.1. Evidence Stronger Than "Server Started"

A server can boot cleanly while every tool vanished. Assert:

~~~text
Application context starts
AND resources/list + prompts/list + tools/list match expected contract
AND known-valid tools/calls work
AND invalid tools/calls fail safely
AND user/tenant authorization holds
AND ChatClient receives expected result
AND HTTP/STDIO transport works from real client
```

### 19.2. Test a Version Matrix, Not One Happy Path

Sample result table:

| Client | Server | Protocol | Expectation |
| --- | --- | --- | --- |
| Old legacy | Old legacy | Legacy | Baseline PASS |
| Old legacy | New server | Legacy | PASS if server retains version support |
| New client | Old legacy | Legacy | PASS if negotiated transport compatible |
| Modern client | Modern server | `MODERN` | PASS after discovery and metadata tests |
| Legacy client | Modern-only server | Different contract | Controlled FAIL; zero silent fallback |
| Modern client | Legacy-only server | Different contract | Never assumed compatible |

Never write "PASS" simply because both sides mention Streamable HTTP. **Modern and legacy differ in wire messages and lifecycles**—run live test requests.

## 20. Observability and Release Gate Criteria

A release dashboard should track:

| Signal | Why It Matters |
| --- | --- |
| `tools/list` count / missing tools | Catches scanner/registration tool drops |
| `tools/call` success vs. `isError` | Separates business from transport outcomes |
| HTTP 401/403 | Catches dropped auth header customizers |
| P95/P99 tool latency | Catches WebFlux/HTTP/proxy regressions |
| Connect/initialize/discover failures | Catches protocol mismatches |
| SSE disconnects / modern listen errors | Catches streaming/reconnect issues |
| Resource/prompt read failures | Catches URI/template/schema breaks |
| Retry attempts and ambiguous writes | Catches duplicate side-effect risks |
| Tenant authorization denials | Catches altered permission rules |
| Heap/threads/connections | Catches leaks and hanging child processes |

Exact metric names depend on Spring AI/SDK/Micrometer instrumentation; these rows are **observability goals**, not fixed default meter names.

### 20.1. Illustrative Application-Defined Release Gate

~~~yaml
releaseGate:
  contractSuite: PASS
  securitySuite: PASS
  integrationSuite: PASS
  unknownToolRegressions: 0
  duplicateBusinessWrites: 0
  criticalAuthFailures: 0
  p95LatencyRatioVsBaselineMax: 1.20
  rollbackImageVerified: true
~~~

This is an **organization-defined release policy schema**, not Spring AI properties. Financial systems may require stricter SLOs and manual approvals.

## 21. Canary, Blue-Green, and Rollbacks

### 21.1. Canary

- Route a small traffic subset or test tenants to the new version.
- Monitor tool names, permissions, errors, and latencies.
- Keep risky write tools disabled until idempotency checks pass.
- Halt expansion immediately if `tools/list` loses a critical capability or tool errors climb.
- Record the exact target image digest and config version.

### 21.2. Blue-Green

Ideal when legacy and modern cannot share the same route/protocol. Maintain two endpoints with equivalent security policies and migrate clients in cohorts. Never share session IDs across environments unless explicitly supported by SDK/transport.

### 21.3. Rollback Works Only If Data Remains Compatible

A safe rollback requires:

1. Prior artifacts/container images still available.
2. Prior configs (endpoints/protocols, secrets, flags) still deployable.
3. Clients can route back to the prior endpoint/protocol.
4. Post-upgrade DB schemas remain backward-compatible or have a recovery plan.
5. Idempotency keys and pending jobs resolve without duplicate actions.
6. External clients have a clean fallback path.
7. Smoke tests re-run immediately post-rollback.

**Never promise rollback is "just swapping the image tag"** if migrations altered data irreversibly.

### 21.4. Canary Failure Decision Table

| Symptom | Priority Investigation | Safe Action |
| --- | --- | --- |
| `tools/list` missing tools | Annotation package/scanner/type/capability | Halt rollout expansion |
| Rising HTTP 401 | Auth customizer / credentials | Pause canary; fix security |
| Rising 403 | ACL / tenant policy | Diff authorization changes |
| Connection refused | Host/port/proxy/process | Check deployment and networking |
| `method not found` | Protocol/version/route | Check legacy vs. modern |
| Rising tool schema violations | New SDK input validation | Fix clients/schemas; never blind-disable validation |
| SSE disconnects | Proxy buffering / idle timeout | Test streaming; retain legacy if needed |
| Accurate yet slow responses | Threading, WebFlux, model/tool latency | Inspect critical path |
| Wrong tenant data | `client-scope` / cache / ACL | **Halt immediately** and declare security incident |
| Duplicate writes | Retries / idempotency | **Freeze write tool** and reconcile |
| Unknown tool after rename | Discovery / prefix / tool catalog | Restore contract or version endpoint |

## 22. Upgrade Anti-Patterns

| Anti-Pattern | Why It Fails | Fix |
| --- | --- | --- |
| Bumping BOM and declaring done | Unverified wire/runtime behavior | Run client/server contract tests |
| Keeping both old and new annotation artifacts | Classpath and scanner conflicts | Keep strictly one aligned dependency |
| Blind find-and-replace on all imports | Misses API semantic shifts | Review every diff + compile |
| Overriding SDK off the BOM | Version skew | Verify resolved dependencies |
| Switching SSE → `MODERN` via URL only | Different protocol/lifecycle | Dedicated discovery/metadata tests |
| Using `client-scope=SHARED` multi-tenant | Leaks credentials/ACLs | Use `PER_REQUEST` or vetted `CUSTOM` |
| Equating HTTP 200 with tool success | Misses `isError=true` | Inspect MCP outcomes |
| Disabling schema validation to pass red tests | Masks bad inputs and risks | Fix contracts and clients |
| Assuming customizer bean works because it exists | Header hook may go uncalled | Wire-level auth tests |
| Enabling HTTP MCP starter without Security | Leaves endpoints unauthenticated | Build explicit security boundary |
| Retrying write tools after timeouts | Commit may already have succeeded | Idempotency + reconciliation |
| Logging raw requests for debugging | Exposes tokens and PII | Redacted telemetry |
| Discarding old artifacts/configs | Blocks rollback | Verify rollback pre-release |
| Using a real LLM for contract tests | Non-deterministic tool calls | Fake `ChatModel` + real MCP Client |

## 23. Hands-On Exercise: Preparing a Verified Spring AI MCP Upgrade PR

**Context:** A Spring Boot app uses `ChatClient` and MCP Client to call an order-management MCP Server exposing:

- Read tool: `get_order_status(orderId)`.
- Write tool: `create_return_request(orderId, reason)`.
- Resource: `kb://policies/{policyId}`.
- Prompt: `explain-return-policy`.
- One HTTP client and one local STDIO client.

**Requirements:**

1. Document baseline Java, Boot, Spring AI BOM, MCP SDK, and dependency graph.
2. Select a Spring AI 2.x target matching the support matrix without arbitrary SDK overrides.
3. Map old vs. new package imports for annotation and transport classes.
4. Replace the community annotation dependency with the Spring AI module/starter.
5. Verify `McpClientCustomizer<B>` and HTTP auth hooks fire cleanly.
6. Run compile and unit tests—never stop at green compilation.
7. Boot the legacy MCP Server over the same transport and compare `tools/list`, `resources/templates/list`, and `prompts/list`.
8. Send known-valid and wrong-type `tools/call` payloads; verify generated JSON Schemas and side effects.
9. Test `ChatClient` with a fake `ChatModel` and `ToolCallbackProvider`.
10. Verify Tenants A and B cannot read each other's orders via raw MCP Client.
11. Verify STDIO `stdout` has zero debug logs and child processes clean up cleanly.
12. Test SSE/Streamable HTTP endpoints, proxies, and timeouts if used.
13. If adopting `MODERN`, execute dedicated tests for `server/discover`, request `_meta`, `client-scope`, `subscriptions/listen`, and `input_required`.
14. Test timeout-after-commit and write-tool idempotency keys.
15. Build a compatibility test matrix across old/new clients and servers.
16. Define canary metrics, SLOs, and verified rollback images/configs.
17. Run all tests with mock tokens, orders, and zero real PII.
18. Write a migration report: changes, validation evidence, compatibility gaps, risks, and rollback.

**Completion criteria:** consistent dependency graph; working packages and annotation scanner; wire-compliant tools/resources/prompts; preserved auth/tenant isolation; real-client transport verification; zero duplicate writes; and proven rollout/rollback plans.

## 24. Self-Check Questions

**Q1.** Does successfully bumping the Spring AI BOM prove the MCP Server is compatible?  
**Answer:** No. You must compile, exercise live transports, verify catalogs, call tools/resources/prompts, and verify security.

**Q2.** What is the new package for `@McpTool` when moving from community annotations to Spring AI 2.x?  
**Answer:** `org.springframework.ai.mcp.annotation.McpTool`.

**Q3.** How did `mcp-spring-webflux` change?  
**Answer:** From group `io.modelcontextprotocol.sdk` to `org.springframework.ai` in the documented migration; Spring-specific transport classes also moved packages.

**Q4.** Does picking `spring-ai-starter-mcp-client-webflux` guarantee modern MCP uses WebFlux transport?  
**Answer:** No. Spring AI 2.1 docs specify modern connections use JDK `HttpClient` across both client starters.

**Q5.** Do `spring.ai.mcp.server.type=ASYNC` and `protocol=MODERN` mean the same thing?  
**Answer:** No. One chooses the programming model; the other chooses the wire protocol.

**Q6.** Does `inputSchema()` still return `McpSchema.JsonSchema` in SDK 2.x?  
**Answer:** No. Upgrade notes document changing it to `Map<String,Object>`.

**Q7.** Why can `@McpTool` code compile while `tools/list` stays empty?  
**Answer:** Scanner settings, bean scanning, capability flags, `SYNC`/`ASYNC` types, method signatures, or mismatched annotation imports.

**Q8.** Does HTTP 200 mean a tool call succeeded?  
**Answer:** No. An MCP tool result can carry `isError=true`.

**Q9.** When migrating from legacy to modern MCP 2026, is an `initialize` handshake still used?  
**Answer:** Under `2026-07-28` modern, no; it uses `server/discover`, with each request carrying version/capability metadata.

**Q10.** Should `client-scope=SHARED` be used across multiple users to save client instances?  
**Answer:** Only for a single service identity with user-independent data. Multi-user/tenant workloads require `PER_REQUEST` or policy-vetted `CUSTOM`.

**Q11.** Can you disable SDK validation because requests fail type checks after an upgrade?  
**Answer:** Not by default. Fix schemas/clients, verify side effects, and assess risks before granting any exception.

**Q12.** Do customizer API changes affect security?  
**Answer:** Yes. Auth headers can vanish silently if old customizer beans stop getting applied even while builds pass.

**Q13.** Do SSE and Streamable HTTP differ only by endpoint path?  
**Answer:** No. They differ in message flows and request patterns, requiring handshake, streaming, proxy, timeout, and reconnect tests.

**Q14.** Is retrying a write tool after a timeout safe if logs say `"request failed"`?  
**Answer:** Not without checks. The server may have committed before the response dropped; use idempotency and reconciliation.

**Q15.** Is redeploying the old image enough for a rollback?  
**Answer:** Not always. Check database/schemas, protocol endpoints, pending jobs, sessions/`requestState`, and client routing.

## 25. Version-Specific Reference Documentation

Consult these references when preparing a migration PR:

- Spring AI — Upgrade Notes (especially 1.1 → 2.0/2.1): https://docs.spring.io/spring-ai/reference/upgrade-notes.html
- Spring AI — MCP Overview and Spring Transport Migration: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html
- Spring AI — MCP Client Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html
- Spring AI — MCP Server Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html
- Spring AI — MCP Server Annotations: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-server.html
- Spring AI — MCP Annotation Overview: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-overview.html
- Spring AI — Modern MCP Server: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-modern-server-boot-starter-docs.html
- MCP Java SDK: https://java.sdk.modelcontextprotocol.io/
- Model Context Protocol Specification: https://modelcontextprotocol.io/specification/

**Academic note:** package/group, property, customizer, and modern protocol examples are grounded in Spring AI 2.x docs—specifically Spring AI 2.1.0 consulted in November 2026. When working on another version, check documentation **for that exact version** and resolved dependencies; never assume every 2.1 feature exists in 1.0/1.1.

## Remember

**Safely upgrading Spring AI MCP requires verifying four independent layers:** **packages/imports and dependencies**, **starters/auto-configuration**, **annotations/schemas and client tool discovery**, and **transports/protocols and security**. Spring AI 2.x moves community annotations into `org.springframework.ai.mcp.annotation`, relocates Spring-specific transports, updates MCP client customizer APIs, and pairs with stricter MCP SDK validation. SSE, Streamable HTTP, and MCP 2026 `MODERN` **are not interchangeable**; keep protocols explicit, verify discovery/metadata, and migrate only when clients are compatible. Never substitute a green compiler for `tools/list`, `tools/call`, `resources/read`, `prompts/get`, auth tests, fault tests, and canaries. Above all, **any change that drops auth headers, exposes unauthorized tools, or duplicates write operations after timeouts must block the release**. Close an upgrade only with verified contracts, solid monitoring, and a genuinely runnable rollback.
