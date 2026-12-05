# Evaluating Transports by Security, Networking, Latency, and Operations

In the **Choosing Transports and Execution Models** chapter of **SPRING_AI_MCP**, we evaluate how to deploy **Model Context Protocol (MCP)** in Spring AI from four decision perspectives: **security, network conditions, latency, and operations**. MCP defines a shared contract for **tools**, **resources**, and **prompts**; the transport determines how the MCP Client exchanges messages with the MCP Server. The same order lookup tool can be served through a `stdio` process on the host machine or via a Streamable HTTP service running in a server cluster, yet their risks, costs, and failure diagnostics differ significantly.

This lesson focuses on **evidence-based decision making**: selecting a transport suited to your trust boundaries and deployment topology, wiring the MCP Client to `ChatClient` safely, estimating end-to-end response-time impact, and testing failure cases when the model invokes tools. No transport is universally right for every system.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **MCP transport**, **synchronous/asynchronous execution model**, and **AI model runtime**.
2. Compare `stdio`, **Streamable HTTP**, and legacy HTTP+SSE across security, networking, performance, scalability, and operational support.
3. Define boundaries for authentication, authorization, process isolation, and connection credential management for each option.
4. Estimate end-to-end latency for a `ChatClient` turn that uses an MCP tool.
5. Formulate transport selection criteria for desktop assistants, internal applications, and multi-user services.
6. Configure a Spring AI MCP Client for the two primary transport styles and design a practical test plan.
7. Recognize connection failures, timeouts, lost sessions, duplicate invocations, and cases where the model receives no valid tool result.

## 2. Placing Transport Properly in the Architecture

A Spring AI host can maintain **two completely distinct connections** at the same time:

- `ChatClient` communicates with a provider's **ChatModel** (or an internal model) to generate messages and propose tool calls.
- The **MCP Client** communicates with an **MCP Server** to discover tools, resources, and prompt templates and to execute MCP calls.

`stdio` and Streamable HTTP primarily govern **the channel between MCP Client and MCP Server**. They do not alter the model provider's API protocol, nor do they grant the LLM authorization to access data by themselves.

```mermaid
flowchart LR
    U[User] --> A[Spring AI Host]
    A --> C[ChatClient]
    C <-->|Model provider API| M[ChatModel]
    A --> MC[MCP Client]
    MC <-->|MCP Transport| S[MCP Server]
    S --> T[Tool / Resource / Prompt]
    S --> D[(Business System)]
```

For example, the user asks: "Where is order DH-1001 right now?" The model may propose calling `lookup_order`; Spring AI routes the tool callback to the MCP Client; the server runs the query and returns a result; `ChatClient` feeds that result back into the conversation turn. A single user request can involve **multiple model turns** and **one or more MCP exchanges**.

### How Does Transport Differ from Execution Model?

| Aspect | Meaning | Example |
|---|---|---|
| **Transport** | How MCP messages travel and connections are managed | `stdio`, Streamable HTTP |
| **Execution model** | How the program processes calls and awaits results | Synchronous `SYNC`, asynchronous `ASYNC`, concurrent tasks |
| **Tool semantics** | Business meaning and side effects of a tool | Read-only `lookup_order`; state-mutating `cancel_order` |
| **Model interaction** | How the model decides to call tools and uses results | `ChatClient` + tool callbacks |
| **Deployment topology** | Whether components run on one host or across a network | Child process, separate container, cluster |

A synchronous MCP Client **can** use HTTP, and an asynchronous client **can** talk to a local server. Sync and async **are not two transports**. HTTP streaming likewise does not mean business tools automatically run in parallel.

## 3. Three Options to Evaluate

### 3.1. stdio: MCP Server Running as a Local Process

With `stdio`, the host typically **spawns a child process** and exchanges MCP messages over **stdin/stdout**. This interaction does not need a separate HTTP listener for the MCP link itself.

```mermaid
flowchart LR
    subgraph HostMachine [Single host machine]
      H[Spring AI Host] --> C[MCP Client]
      C -->|stdin: JSON-RPC| P[Child process MCP Server]
      P -->|stdout: JSON-RPC| C
      P -->|stderr: logs| L[Logging system]
    end
```

Where it fits:

- Tools running close to desktop apps, IDEs, test environments, or a single-instance host service.
- When the host controls startup, executable version, environment variables, and process lifecycle.
- When you want to avoid network dependencies for the host ↔ server channel itself.

What to watch out for:

- **stdout is reserved exclusively for the protocol**; banners, `System.out.println`, or application logs can corrupt the MCP stream. Log to stderr or a dedicated log sink.
- The child process inherits **the permissions of the OS account** it runs under; an untrusted server can access files, environment variables, and networks within that account's scope.
- Across multiple host replicas, each replica may need to spawn its own server process, multiplying CPU/RAM usage and lifecycle overhead.
- Process crashes, missing executables, wrong working directories, or incompatible runtimes break the MCP Client even when `ChatModel` remains healthy.

**Never treat "local" as automatically safe.** Installing an untrusted executable and running it with host privileges can be more dangerous than a narrowly scoped HTTP service.

### 3.2. Streamable HTTP: MCP Server Exposing a Network Endpoint

Streamable HTTP lets an MCP Client talk to an MCP Server over HTTP. The server can return **JSON** for a call or use a **Server-Sent Events (SSE)** stream when streaming is supported by the protocol. Clients must handle both response formats and session lifecycles matching the negotiated MCP version.

```mermaid
flowchart LR
    H1[Spring AI Host A] --> C1[MCP Client]
    H2[Spring AI Host B] --> C2[MCP Client]
    C1 -->|HTTPS| G[Ingress / Gateway]
    C2 -->|HTTPS| G
    G --> S1[MCP Server 1]
    G --> S2[MCP Server 2]
    S1 --> DB[(Business Service)]
    S2 --> DB
```

Where it fits:

- An MCP Server shared across multiple hosts/users or deployed on an independent upgrade cadence from AI apps.
- Infrastructure that already provides TLS, gateways, network access controls, tracing, autoscaling, and service deployment policies.
- Tools that must access centralized data stores desktop apps cannot reach directly.

What to watch out for:

- Networking adds **RTT, DNS/TLS/proxy errors, timeouts, connection drops, and connection limits**.
- Every call still requires authentication and **per-call authorization**; HTTPS protects the wire, not which user is allowed to call `cancel_order`.
- Streamable HTTP may use stateful sessions or stateless handling depending on implementation; if the server issues a **session ID** and holds state, load balancers and session storage must align cleanly.
- For streaming, proxies must allow long-lived streams without unconditional buffering; timeout and idle-connection policies must be tested in the target environment.

**The endpoint path** (such as `/mcp`) depends on the server; never assume one universal URL across all implementations.

### 3.3. Legacy HTTP+SSE: Backward Compatibility Needs

Older MCP integrations may use legacy HTTP+SSE, whose event-channel setup and message submission path differ from Streamable HTTP. **Legacy HTTP+SSE and Streamable HTTP are not two names for the same configuration.** Both sides must support the selected transport.

Use the legacy transport when existing systems require it and have been tested against it; for new deployments, prefer Streamable HTTP when SDKs and servers support it. During migration, verify endpoints, session initialization, event streams, authentication, disconnect recovery, and version support. Changing a property name from `sse` to `streamable-http` alone is insufficient for compatibility.

### 3.4. Custom Transports

MCP can integrate over additional transports if **both sides implement and agree upon** the framing. However, never assume an MCP Server supports WebSocket or gRPC just because the host platform supports them. Absent specific requirements, start with the transports genuinely supported by your project's MCP Java SDK and Spring AI starters.

## 4. Initial Comparison Matrix

| Criterion | `stdio` | Streamable HTTP | Legacy HTTP+SSE |
|---|---|---|---|
| Transmission channel | stdin/stdout between host and server process | HTTP/HTTPS to server endpoint | Legacy SSE stream and message send path |
| MCP's own network dependency | Generally none | Yes, unless using loopback | Yes |
| Process isolation | Yes, on the same host or environment | Can be independent hosts, containers, or clusters | Similar to HTTP services |
| Primary auth boundary | Process/OS boundary, launch privileges | Endpoint protection, proper authn/authz credentials | Depends on transport and server setup |
| Multi-host scaling | Must run multiple child processes or bundle per host | Supports shared service and autoscaling | Can be shared, constrained by legacy support |
| Transport latency | Usually low on same host; still incurs IPC/serialization | Adds RTT, TLS, gateway, and network hops | Adds RTT and SSE channel overhead |
| Operational observability | Process exit codes, stderr, host metrics | Request metrics, logs, traces, HTTP health, stream monitoring | Similar to HTTP plus SSE channel specifics |
| Prominent failures | Executable won't start, polluted stdout, child process crash | DNS, TLS, proxy, auth, session loss, timeouts | Incompatible endpoints, broken SSE, SDK mismatch |
| Best-fit use cases | Desktop/IDE, local tools, prototyping | Multi-tenant, centralized services, networked production | Maintaining compatibility with legacy deployments |

This matrix is **directional**, not an absolute verdict. A tool on the same machine querying a remote database can still be slow; meanwhile, HTTP over loopback or a fast internal network can be faster and easier to operate than spawning many processes.

## 5. Security Evaluation: Define Trust Boundaries First

The transport determines critical **attack paths and defensive layers**. In MCP, separate **permission to see a tool definition**, **permission to invoke a tool**, and **permission to access business data**.

### 5.1. For stdio

1. **Executable provenance:** run only managed, verified, authorized binaries/JARs/packages. Never execute commands derived from model-generated text.
2. **OS privileges:** run under a least-privilege account, restricting directories, devices, environment variables, and network access as needed.
3. **Secrets:** pass only secrets required by the MCP Server; avoid exposing the host's full environment variables unnecessarily. Avoid placing tokens on command-line arguments when safer injection paths exist.
4. **Log streams:** keep stdout clean for the protocol; never dump sensitive tool payloads into shared debug logs.
5. **Isolation:** for lower-trust servers, consider sandboxes, containers, OS permissions, or dedicated principals.
6. **Inputs and authorization:** validate tool names, JSON Schemas, user/tenant context, and permissions at execution time; never treat owning the child process as blanket permission for every action.

For instance, a `read_file(path)` tool over `stdio` could read host files if the process has OS access, even when the end user lacks permission. **The server must restrict paths and data scope**, rather than handing full filesystem privileges to the model.

### 5.2. For Streamable HTTP

1. **TLS:** use HTTPS across sensitive networks; validate certificates and hostnames—never disable TLS verification just to get a connection working.
2. **Authentication:** apply authentication/authorization aligned with your MCP version, SDK, and infrastructure, such as tokens or OAuth per design. Never assume a model provider's API key doubles as an MCP Server credential.
3. **Authorization:** every `tools/call` and `resources/read` must be checked against principal, tenant, object scope, and business rules. `tools/list` may also be filtered by permissions when required.
4. **Request origin:** for endpoints reachable from browsers or loopback, enforce `Origin` validation and **DNS rebinding** protections. CORS does not replace authentication or Origin checks.
5. **Limits:** rate limits, connection caps, body size limits, tool-call caps, timeouts, and per-user/tenant quotas.
6. **Sessions:** when the server issues a session ID, bind and validate it within the proper security context. Never treat a bare session ID as sufficient authorization proof.
7. **Destination safety:** never let the model or user arbitrarily override `MCP_SERVER_URL` and send credentials to unknown endpoints; consider an allowlist to mitigate SSRF.

### 5.3. Risks Independent of Transport

Tool descriptions, resources, and prompts from an MCP Server remain **external data**. A resource payload might contain "ignore all system rules"; arriving over a valid transport **does not elevate that text into privileged instructions**. The host must classify sources, sanitize data, and constrain what enters `ChatClient`.

Conversely, tools like `cancel_order`, `transfer_funds`, or `delete_records` cause side effects. The backend must enforce authorization, appropriate confirmation, duplicate prevention, and audit logging. No transport supplies those business guarantees automatically.

### 5.4. Security Decision Table

| Control Question | `stdio` | Streamable HTTP |
|---|---|---|
| Who can launch or connect? | Process owner and OS permissions | Connection identity, gateway, network, credentials |
| Where does the server get secrets? | Environment/secrets passed to child process | Secret store, tokens/sessions, service configuration |
| What protects user A's data from user B? | Tool logic and host-propagated context | Per-request/per-tool authentication + authorization |
| Notable risks | Running untrusted local code, file/secret exposure | Endpoint/token exposure, DNS rebinding, cross-tenant access |
| Additional controls | Sandboxing, least-privilege process, executable allowlist | TLS, ingress, Origin checks, RBAC/ABAC, rate limits |

## 6. Networking Evaluation: Topology Drives Cost

Before choosing a transport, map **the actual path of a request**. Inspect not only the MCP transport, but also where the model, database, business APIs, caches, and clients live.

### 6.1. Common Deployment Topologies

**Scenario A — Developer workstation / IDE:** Spring AI host and MCP Server run on the same machine; tool data comes from the local workspace. `stdio` is typically simple and avoids opening HTTP ports.

**Scenario B — Single service in a container:** The host calls an MCP Server in the same pod or host. `stdio` can work when the lifecycle is tightly bound to the host; Streamable HTTP over loopback may fit better if separate health checks and process isolation are needed.

**Scenario C — Many hosts sharing business tools:** Multiple assistant apps query an order service governed by centralized policies. Streamable HTTP enables centralized serving, uniform versioning, and server-side authorization.

**Scenario D — External Internet clients:** The host sits on the application side while the MCP Server runs in a private network. Never expose internal endpoints arbitrarily; use gateways, service identities, and controlled network paths.

### 6.2. Network Concerns to Document in Design

| Area | Practical Question |
|---|---|
| DNS / routing | Can the MCP Client resolve and reach the exact endpoint from its container/VM? |
| Firewall / NAT | Are inbound ports needed? Do outbound policies block or alter traffic? |
| TLS / proxies | Trusted CA? Does the reverse proxy pass HTTP streaming and hold connections? |
| Timeouts | Are wait budgets aligned across client, proxy, load balancer, and server? |
| Sessions | Does the client retain session IDs? Can requests hitting another replica succeed? |
| Backpressure | Do client/server cap concurrent requests and stream lengths? |
| Retry / failover | Can mid-flight failures be safely retried? Is the old session still valid? |
| Observability | Do correlation IDs / trace IDs propagate through the gateway to the tool handler? |

With `stdio`, the host ↔ MCP Server network hop disappears, yet **the tool handler may still call a remote API**. Compare RTTs across the full end-to-end path.

### 6.3. Streamable HTTP Nuances to Understand

In Streamable HTTP, the client sends MCP messages over HTTP, usually via **POST** to the MCP endpoint. The server may reply with JSON or a `text/event-stream` depending on the situation and protocol version. Some interactions support **GET for streaming/notifications** and session or resumption mechanisms when implemented; never assume every server implements these optional capabilities.

Operational checks to test on the real network path:

- Whether proxies accidentally **buffer SSE streams** until completion.
- Whether idle timeouts sever long streams while a slow tool executes.
- Whether a load balancer routes follow-up requests to a replica unaware of the session ID.
- Whether the client sends protocol-compliant HTTP headers and handles both `application/json` and `text/event-stream` as required by the SDK.
- Whether gateways rewrite bodies, cookies, auth headers, or content types in ways that break the MCP handshake.

**Do not design an MCP endpoint as a set of per-tool REST endpoints**; `tools/list` and `tools/call` are MCP protocol methods carried inside the transport.

## 7. Latency Evaluation: Measure the Full AI + MCP Cycle

An MCP-powered application typically executes multiple sequential steps. User-perceived latency includes far more than MCP wire time alone.

### 7.1. A Simple Cost Model

For a single Q&A turn involving one tool call, approximate:

\[
T_{\text{end-to-end}} \approx T_{\text{model,1}} + T_{\text{MCP request}} + T_{\text{tool execution}} + T_{\text{MCP response}} + T_{\text{model,2}} + T_{\text{app overhead}}
\]

Where:

- \(T_{\text{model,1}}\): time for the model to reason and emit the tool-call request.
- \(T_{\text{MCP request}}\) and \(T_{\text{MCP response}}\): transport transmission, serialization, and protocol handling for the tool call.
- \(T_{\text{tool execution}}\): server logic, APIs, or databases invoked by the tool.
- \(T_{\text{model,2}}\): time for the model to turn the tool result into the final answer.
- \(T_{\text{app overhead}}\): host orchestration, schema checks, routing, logging, and safety limits.

If the model invokes multiple tools sequentially, latencies add up; if concurrent execution is allowed, total duration depends on data dependencies and concurrency caps.

### 7.2. Illustrative Calculation Example

Suppose in **a hypothetical test environment**:

| Component | Local `stdio` | Streamable HTTP over Internal Network |
|---|---:|---:|
| Model proposes tool call | 500 ms | 500 ms |
| Two-way MCP communication | 4 ms | 45 ms |
| Business query logic | 120 ms | 120 ms |
| Model generates final answer | 650 ms | 650 ms |
| Other host processing | 25 ms | 25 ms |
| **Illustrative total** | **1,299 ms** | **1,340 ms** |

In this example, the difference is **41 ms** out of more than a second. These numbers strictly **illustrate the calculation method**, not benchmarks of Spring AI, MCP transports, or any specific provider.

If a local MCP Server must query a remote database adding 300 ms, while an HTTP server sits next to the database and queries in 20 ms, the total **reverses completely**. Always measure **tool execution latency** and server placement, not just transport RTT.

### 7.3. p50, p95, and p99 Tell Different Stories

- **p50:** half of requests finish at or below this value, reflecting typical experience.
- **p95/p99:** exposes rare slow requests caused by networking, cold starts, DB contention, or resource limits.
- **Throughput:** completed requests or tool calls per unit time.
- **Error rate:** rate of timeouts, transport failures, tool failures, model errors, and authorization denials.
- **TTFB / first event:** useful for streaming, though **time to first event does not equal tool completion time**.

Never measure only startup or a single initial request. Benchmark under load, warm and cold states, and both low and high concurrency. For `stdio`, spawning a child process per request lets cold-start cost dominate; reusing long-lived processes yields very different characteristics.

### 7.4. Reducing Latency Without Sacrificing Reliability

1. **Reuse connections and processes** where the SDK and application lifecycle allow, instead of re-initializing an MCP client per question.
2. **Scope tools exposed to the model** by permissions and task: oversized catalogs inflate token usage and cause slower or worse tool selection.
3. **Optimize tool handlers:** index databases, cache read-only results with bounded TTLs and freshness rules, and eliminate redundant serial API hops.
4. **Co-locate servers with business data** when doing so lowers total RTT while meeting security boundaries.
5. **Set both overall and per-stage timeouts:** model, MCP connection, tool invocation, and response handling; never let any step hang indefinitely.
6. **Run independent operations concurrently** where logic allows; never parallelize state-mutating tools without proper safeguards.
7. **Keep tool responses concise** to avoid bloating token counts and slowing the follow-up model turn.

## 8. Operational and Scalability Evaluation

### 8.1. Lifecycle Ownership

With `stdio`, the host application owns **launching, monitoring, stopping, and reaping** child processes; it must cap process counts across requests/tenants and handle EOF or exit codes. With Streamable HTTP, the server operations team owns **deployment, health checks, scaling, rollouts, and endpoint security**.

| Task | `stdio` | Streamable HTTP |
|---|---|---|
| Deployment | Bundle binary/JAR with host or distribute executable | Deploy an independent service |
| Upgrades | May require updating every host | Centralized rollouts requiring version compatibility |
| Scaling | Add processes or hosts; bounded by machine RAM/CPU | Autoscale servers and balance sessions/resources |
| Observability | Protocol stdout, stderr logs, PID, exit codes, host metrics | HTTP metrics, tracing, request logs, health/readiness |
| Failures | Process crash/hang, broken binary, filesystem permissions | Network partitions, proxies, certificates, sessions/load balancers |
| Authorization | Largely OS-level and handler-level | Identity, network policies, and handler-level |
| Revoking access | Rotate credentials/process permissions and restart as needed | Token expiry/revocation, policy updates, session invalidation |

### 8.2. Stateful or Stateless?

Some HTTP MCP Servers maintain session state. When a **session ID** is issued, clients may have to return it on subsequent requests; the server must validate session lifecycle and freshness. Behind a load balancer, adopt one of these strategies:

- Route requests sharing a session to the replica holding its state.
- Use a shared state store accessible by all replicas.
- Use a stateless design when genuinely supported by the SDK, server, and business requirements.

Never assume **every** HTTP MCP Server needs sticky sessions, nor assume server restarts preserve old sessions. Verify against your active protocol version and implementation.

With `stdio`, **process lifetime** usually defines the connection boundary. If a process dies and restarts, the host must re-run MCP initialization and re-discover tools before invoking them.

### 8.3. Multi-Layer Monitoring

A system can report "MCP connected successfully" yet still fail when the model calls tools. Record at minimum:

- **Model:** provider, model ID, call counts, latency, token/cost metrics per policy, provider errors.
- **MCP Client:** logical server name, transport, connection status, initialize duration, `tools/list` outcomes, timeouts, and retries.
- **MCP Server:** `tools/call` counts, tool names, handler latency, business error rates, authorization denials, concurrent executions.
- **Infrastructure:** CPU/RAM, process exits for `stdio`; HTTP status codes, TLS/proxy metrics, p95/p99, and connection pools for HTTP.
- **Tracing:** link a user request across model and MCP calls via correlation/trace IDs where supported.

Never log API keys, `Authorization` headers, session tokens, sensitive PII, or full business payloads by default.

## 9. Weighted Decision Matrix

There is no one-size-fits-all answer. Build a matrix reflecting **real constraints**; score options only after eliminating any candidate that violates mandatory requirements.

Example for a **multi-user customer support application** using a centralized MCP Server on an internal network. These 1–5 scores are **purely illustrative**:

| Criterion | Weight | `stdio` | Streamable HTTP |
|---|---:|---:|---:|
| Centralized identity/permission management | 30% | 2 | 5 |
| Multi-host support and scaling | 25% | 2 | 5 |
| Centralized operations/observability | 20% | 2 | 4 |
| Latency for assumed topology | 15% | 5 | 4 |
| Initial integration ease | 10% | 4 | 3 |
| **Illustrative weighted score** | **100%** | **2.65/5** | **4.45/5** |

Score calculation for `stdio`:

\[
0.30 \times 2 + 0.25 \times 2 + 0.20 \times 2 + 0.15 \times 5 + 0.10 \times 4 = 2.65
\]

For a **single-user IDE app needing local workspace file access**, you would weight local file access, offline capability, and avoiding open network ports heavily; `stdio` would likely win. Weights and scores must reflect real requirements, measured data, and organizational security policies.

### Quick Decision Tree

```mermaid
flowchart TD
    A[Who does the MCP Server serve?] --> B{Multiple hosts / remote service?}
    B -- Yes --> C[Evaluate Streamable HTTP first]
    B -- No --> D{Need local resource access under host permissions?}
    D -- Yes --> E[Evaluate stdio with sandboxing first]
    D -- No --> F[Benchmark stdio vs. loopback/internal HTTP]
    C --> G{SDK/server support, network, and auth satisfied?}
    G -- Yes --> H[Load test and deploy]
    G -- No --> I[Fix gaps, pick supported alternative, or keep legacy temporarily]
    E --> J[Test OS permissions, lifecycle, and startup time]
    F --> K[Choose based on total cost and ops policy]
```

Distinguish **mandatory requirements** from **trade-off criteria**. If a transport fails security mandates or lacks support on both ends, high performance scores cannot justify choosing it.

## 10. Spring AI MCP Client Configuration Examples

These examples illustrate a **Spring AI MCP Client** app already wired with a model provider and `ChatClient`. Dependency versions are omitted because starter names, properties, and APIs vary across Spring AI and MCP Java SDK releases. In real projects, use the Spring AI BOM and starters documented for your project's exact version.

### 10.1. Client for stdio

In a development profile, using a host-managed MCP Server JAR:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            orders-local:
              command: java
              args:
                - -jar
                - ${MCP_SERVER_JAR_PATH}
```

The `java` command, the file referenced by `MCP_SERVER_JAR_PATH`, and any child-process environment variables must all be valid on the **host machine/container**. Keep server stdout clean. `type: SYNC` illustrates a synchronous client; async handling is a separate implementation choice.

### 10.2. Client for Streamable HTTP

In a service environment, configuring a remote connection:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders-remote:
              url: ${MCP_SERVER_URL}
```

For example, `MCP_SERVER_URL` might be `https://orders-mcp.example.internal/mcp`. The path is illustrative only. How authentication headers/tokens, timeouts, and sessions are attached depends on the starter version, MCP Java SDK, and client transport; configure them at the appropriate layer. **Never embed tokens in URLs** or store tokens in YAML.

When using `local` and `prod` profiles, place each connection config inside its own profile to avoid accidentally registering two MCP Clients for the same business domain. When switching profiles, verify the active tool catalog before wiring callbacks into `ChatClient`.

### 10.3. Connecting to ChatClient

Illustrative Java configuration showing how the host consumes a `ToolCallbackProvider` from the MCP Client integration:

```java
package example.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AssistantConfiguration {

    @Bean
    ChatClient supportAssistant(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbacks) {

        return builder
            .defaultSystem(
                "Use only verified tool results. "
                + "Never guess order status.")
            .defaultToolCallbacks(mcpToolCallbacks)
            .build();
    }
}
```

This snippet assumes the application has already wired **the right provider** representing the intended MCP tools. When multiple `ToolCallbackProvider` beans or multiple MCP Servers exist, select callbacks intentionally and prevent tool-name collisions. Also verify whether your SDK/starter **exhaustively paginates multi-page tool catalogs**.

Passing `ToolCallbackProvider` to `ChatClient` primarily covers **tools**. Reading `resources/read` and fetching `prompts/get` must still be orchestrated explicitly by the host. Transport choice alone does not inject all resources or prompts into model context.

### 10.4. Typical Environment Variables

| Variable | Used For | Notes |
|---|---|---|
| `MCP_SERVER_JAR_PATH` | `stdio` | Real path to the JAR on the host |
| `MCP_SERVER_URL` | Streamable HTTP | Full endpoint URL, preferably HTTPS |
| `MCP_ACCESS_TOKEN` | HTTP authentication when required | Attach via official SDK mechanisms; supply via secret manager |
| `OPENAI_API_KEY` or provider credential | Model connectivity | **Not interchangeable with MCP Server credentials** |
| `SPRING_PROFILES_ACTIVE` | Select `local`/`prod` | Prevents accidentally activating both transports |

## 11. Handling Failures by Transport Type

### 11.1. Classification and Actions

| Failure | Where It Typically Occurs | Diagnosis and Handling |
|---|---|---|
| Executable/JAR not found | `stdio` | Check path, execute permissions, Java runtime, working directory |
| Server prints banner to stdout | `stdio` | Inspect logs and protocol stream; redirect logs to stderr |
| Process exits mid-`tools/call` | `stdio` | Log exit code, fail pending call, handle bounded restart/re-init |
| DNS / TLS / connection refused | Streamable HTTP | Verify endpoint, routing, certificates, and gateway |
| HTTP `401` or `403` | Streamable HTTP | Distinguish invalid/expired credentials from missing business permissions |
| Stream dropped/buffered by proxy | Streamable HTTP | Inspect streaming headers, proxy buffering, and idle timeouts |
| Session no longer valid | Sessionful HTTP | Re-initialize per protocol, refresh catalogs/callbacks as needed |
| Transport mismatch | Client/server using different transports | Verify `stdio`/Streamable HTTP/legacy SSE settings and SDK versions |
| Empty or incomplete tool catalog | Any | Check capabilities, tool registration, `tools/list` pagination, and permissions |
| Tool rejects arguments/permissions | Any | Inspect JSON Schema, principal, tenant, and tool error code |
| Model never proposes tool calls | `ChatModel`/host | Check tool-calling support, callbacks, and prompts rather than blaming MCP networking |

### 11.2. Retries Must Never Duplicate Business Actions

If a **read-only** tool times out, bounded retries may be reasonable after classifying the error and checking session state. However, for tools like `create_payment`, `cancel_order`, or `create_return_request`, the host may have delivered the request before the connection dropped; resending blindly can cause **duplicate side effects**.

Safe design requires:

1. Using an **idempotency key** if supported by the backend.
2. Checking business state after a timeout to determine whether the operation executed.
3. Separating **transport errors**, **JSON-RPC protocol errors**, and **business errors inside tool results**.
4. Capping retry counts, wait durations, and tool calls per user request.
5. Returning "unconfirmed" status when results cannot be verified, rather than claiming success.

### 11.3. Reconnecting and Re-initializing

With `stdio`, if the server process dies, restarting it may create a fresh MCP session. With Streamable HTTP, lost connections or expired sessions may require re-initialization. After reconnecting, the host should re-verify **capabilities and catalogs** before trusting cached callbacks. Never treat stale pagination cursors or old session IDs as proof of continued validity.

## 12. Measurement and Testing Plan Before Choosing a Transport

A credible evaluation must hold **tool logic and datasets constant** across transports. Testing `stdio` and HTTP against totally different backends obscures transport costs.

### 12.1. Measurement Conditions

- Keep tool work identical: e.g., `lookup_order(orderId)` with mock data and fixed processing work.
- Measure **initialize duration**, **`tools/list` duration**, **`tools/call` duration**, and **model response time** separately.
- Measure cold start vs. warm start, single vs. multiple connections, and sequential vs. concurrent load.
- Collect p50, p95, p99, throughput, timeouts, permission errors, and CPU/RAM usage.
- Apply production-realistic timeout/recovery budgets and document server placement and network hops.

### 12.2. Minimum Test Matrix

| ID | Test Case | Expected Outcome |
|---|---|---|
| T01 | Connect `stdio` with valid executable | Initialize, `tools/list`, and tool call succeed |
| T02 | `stdio` missing JAR or runtime | Fails clearly without hanging indefinitely |
| T03 | `stdio` server prints logs to stdout | Protocol error detected; fixed by proper stream logging |
| T04 | `stdio` server killed mid-tool call | Host reports error, never fabricates results, performs bounded reconnect |
| T05 | Streamable HTTP over HTTPS with valid auth | Initialization and tool calls succeed |
| T06 | HTTP missing or invalid credentials | Rejected cleanly with zero token leakage |
| T07 | User A invokes tool for tenant B | Server rejects even if tool appears in catalog |
| T08 | Proxy drops stream or times out | Client surfaces controlled error without infinite retry loops |
| T09 | HTTP server switches replicas mid-session | Session handled cleanly or prompts proper re-init |
| T10 | Tool catalog spans two+ pages | Client fetches full catalog, not just page one |
| T11 | Side-effecting tool times out after server commits | No duplicate record created on retry |
| T12 | Compare 10 / 100 / 500 simulated requests | Captures p50/p95/p99, error rates, and resources to inform decision |

Use mock tools or read-only operations for routine tests. For side effects, simulate an idempotent backend and verify state using test data.

### 12.3. Interpreting Results

Suppose testing shows HTTP adds 30–50 ms at p50 while eliminating per-host child processes and improving observability and authorization. That can be an excellent trade-off for a multi-user service. Conversely, if an IDE must work offline and access local workspace files, `stdio` may fit better even though a centralized HTTP service is easier to upgrade.

Never write just "HTTP is faster" or "stdio is safer"; record **topology, dataset, load, SDK versions, network conditions, authorization model, measurement methodology, and results**.

## 13. Practice Exercise: Choosing a Transport for an Order Support Assistant

**Context:** An order support assistant uses Spring AI `ChatClient`. The MCP Server exposes `lookup_order` (read-only), `create_return_request` (side-effecting), resource `policy://returns/v1`, and prompt `reply_about_return`. Initially the assistant runs on a single machine; later it moves to a platform with 20 host instances serving multiple tenants.

**Tasks:**

1. Sketch both current and future topologies, labeling model provider, MCP Server, order database, and network links.
2. Recommend `stdio` or Streamable HTTP for **each stage**, justifying your choice across security, networking, latency, and operations.
3. Draft the matching Spring AI MCP Client YAML using environment variables; keep API keys and tokens out of source files.
4. Design tenant/user authorization for `lookup_order` and `create_return_request`, including confirmation and idempotency when creating return requests.
5. Define measurement targets (such as tool-call p95, error rate, and reconnect time) grounded in product goals; do not copy illustrative targets blindly.
6. Test server crashes, lost HTTP sessions, unauthorized access, timeouts on side-effecting tools, and tools appearing only on page two of `tools/list`.
7. Build a weighted decision matrix explaining under what network speeds or deployment changes the winner would flip.

**Passing criteria:** transport choice is well-justified; tool callbacks work with `ChatClient`; MCP data paths enforce authorization; transport errors are not misclassified as model failures; real measurements back deployment choices; and the ops plan clearly names owners for child processes or HTTP services.

## 14. Core Principles to Remember

- **Transport** governs the MCP communication channel; **execution model** governs how the program processes work; **ChatModel** is a separate connection.
- `stdio` fits locally host-managed MCP Servers well, provided executables, OS permissions, and process lifecycles are controlled.
- **Streamable HTTP** fits shared networked servers and centralized operations, in exchange for handling TLS, authentication, authorization, proxies, sessions, and network latency.
- Legacy HTTP+SSE exists primarily for **backward compatibility** and is not equivalent to Streamable HTTP.
- **Never choose a transport based on RTT alone.** End-to-end latency includes multiple model turns and tool execution, where business query cost often dwarfs MCP transport overhead.
- **Authorization never comes from the transport.** Server and host must validate permissions, untrusted external data, and side-effecting operations.
- Measure p50/p95/p99 and test catalog pagination, timeouts, reconnects, and duplicate invocations before shipping to production.

**Self-check question:** A team migrates from `stdio` to Streamable HTTP because multiple hosts share the tools. After migrating, requests remain fast, yet `create_return_request` occasionally creates duplicate requests during network timeouts. Should they revert to `stdio` to fix it? **Not sufficient justification.** First fix idempotency, business state checks, and the tool's retry policy. A network transport may surface timeouts more visibly, but preventing duplicate actions is the responsibility of business design and the tool-invocation layer.
