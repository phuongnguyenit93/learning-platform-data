# Evaluating Tasks and Extensions Using an Actual SDK Support Matrix

In the **Request Context and Optional MCP Features** chapter, this lesson explains how to **evaluate support for Tasks and MCP extensions using technical evidence** before adopting them in a Spring AI application. The **SPRING_AI_MCP** module introduces how Spring AI implements the **Model Context Protocol** so an AI host can access **tools, resources, and prompts** under a unified contract, build MCP Servers/Clients, use `ChatClient`, choose transports, enforce permissions, and test failures. As applications move toward long-running operations or extended protocol features, this principle becomes even more critical: **having a feature name in the specification does not mean the entire chain Spring AI → MCP Java SDK → transport → server → host implements it end-to-end**.

The running example features an operations assistant calling a tool to generate an **order reconciliation report**. This job might complete quickly or take several minutes. The engineering team considers using **MCP Tasks** to start the job, track status, retrieve results, and cancel when appropriate. Before implementing, however, each party must verify genuine support for the needed operations; otherwise, choose a safe alternative design instead of assuming enabling `ASYNC` or `WebFlux` automatically provides Tasks.

> **Version boundaries and certainty levels:** Tasks and many extensions are **optional capabilities that may be experimental or evolve across protocol revisions**. Some MCP generations use an `initialize` handshake while others use different discovery/metadata mechanisms; some MCP Java SDK versions may support part of a feature before the Spring AI Boot starter or `ChatClient` ships a matching adapter. This lesson **does not claim a specific artifact version supports Tasks end-to-end without a dependency manifest and verification tests**. Operation names such as `tasks/get`, `tasks/result`, and `tasks/cancel` are **checkpoints to verify against your pinned spec/SDK version**, not guarantees that matching APIs exist in every version.

## 1. Learning Objectives

After this lesson, you can:

1. Explain how an **MCP Task** differs from a regular tool call, a Java `Future`, a Reactor `Mono`, and the `ASYNC` MCP Client setting.
2. Describe the logical lifecycle **start → monitor → retrieve result → cancel/expire**, and where failures can occur.
3. Separate **core features** (tools/resources/prompts) from **optional features** (Tasks, progress, cancellation, sampling, elicitation, roots, completion, and extensions).
4. Build an evaluation matrix covering **protocol version, client/server SDKs, Spring AI adapters, transports, capabilities, request context, and real tests**.
5. Classify a feature as `SUPPORTED`, `PARTIAL`, `UNVERIFIED`, `NOT_SUPPORTED`, or `BLOCKED` based on evidence rather than marketing docs alone.
6. Design per-connection **feature gates** and fallbacks without automatically retrying side-effecting operations.
7. Build an application adapter to use Tasks via the SDK when supported, without forcing `ToolCallback`/`ChatClient` to provide unimplemented capabilities.
8. Verify task ownership, request metadata, polling limits, tokens, TTLs, idempotency, and data leakage risks.
9. Create contract, failure, and compatibility tests for Spring AI/MCP Java SDK upgrades.
10. Make architectural decisions—**enable, pilot with limits, wrap with an adapter, or omit**—grounded in the real support matrix.

## 2. Why Is a Support Matrix Needed?

An MCP feature must pass through multiple layers:

```mermaid
flowchart LR
    SPEC[MCP specification version] --> SDKA[MCP Java SDK client API]
    SPEC --> SDKS[MCP Java SDK server API]
    SDKA --> ADAPT[Spring AI client integration]
    SDKS --> SERVER[Spring AI MCP Server integration]
    ADAPT --> HOST[Host / ChatClient]
    SERVER --> SRV[MCP Server]
    HOST <-->|transport + protocol| SRV
    HOST --> POL[Auth, context, observability, policy]
```

If even one link is missing, the end-to-end flow may fail.

Examples:

- The protocol spec defines Tasks, **yet the installed MCP Java SDK lacks matching request/response types**.
- The SDK has Task APIs, **yet the Spring AI MCP Client starter does not create Task-aware callbacks automatically**.
- The Client has a status-polling method, **yet the Server does not advertise or handle that operation**.
- Both sides support Tasks, **yet proxies/transports drop connections, lose sessions, or return incompatible responses**.
- The Server works, **yet the Host lacks task ID management, user authorization, timeouts, and post-restart state**.
- `ChatModel` can invoke tools, **yet `ChatClient` sees only ordinary tool results and does not know to poll a Task**.

Therefore, the right question is not "Does Spring AI have Tasks?" but:

> "With **this exact combination of dependencies, protocol version, transport, client, server, and workflow**, which Task operations work, via which APIs, under which tests, and with what security controls?"

## 3. Aligning Terminology Before Evaluating

| Term | Meaning | Not Synonymous With |
|---|---|---|
| **MCP Tool** | Functionality advertised via `tools/list` and called via `tools/call` | A Task that always runs in the background |
| **MCP Task** | A way to model an operation with its own lifecycle to track outcomes per protocol support | A Java thread, `CompletableFuture`, or `Mono` |
| **Progress notification** | Progress update for an in-flight request per protocol support | A Task with a durable ID retrievable after reconnect |
| **Cancellation** | Cancel request or notification at the protocol/task layer | Proof that the backend rolled everything back |
| **Async MCP Client** | SDK providing non-blocking asynchronous invocation APIs | Server having Tasks or surviving restarts |
| **Streamable HTTP** | MCP transport over HTTP, potentially supporting streaming | Task storage, task status, or a durable queue |
| **Reactive/WebFlux** | Non-blocking I/O and execution model | MCP's Task mechanism |
| **Extension** | Capability extending beyond the core flow, possibly vendor-specific or experimental | Mandatory capability for every server |
| **Request context** | Metadata, principal, trace, and deadline scoped to a request | Data automatically carried across every Task and connection |

A `tools/call` might take several seconds and return a normal result. An async SDK might hand the caller a `Mono<CallToolResult>` to avoid blocking threads. **Neither proves the Server has Task IDs, independent status, or an API to retrieve results after the client disconnects.**

### 3.1. Three Lifetimes

Separate three distinct lifecycles:

1. **RPC lifetime:** begins when the client sends an MCP method and ends on result, error, or timeout.
2. **Connection/session lifetime:** `stdio`/HTTP transport and protocol session maintained by the SDK.
3. **Task lifetime:** if the Tasks extension is genuinely supported, work may continue or retain state beyond a single RPC; durability depends on contract/server.

Never infer that a task survives **restarts** simply because it can be polled. Some servers keep state strictly in memory. Test and explicitly state durability/TTL limits.

## 4. What Problem Do Tasks Solve?

A business tool like `generate_reconciliation_report` needs to aggregate data, check permissions, generate files, and report results. Running synchronously in a single `tools/call` risks:

- Timeouts at the host, reverse proxy, or model provider.
- Dropped connections while work keeps running.
- Uncertainty about whether execution finished.
- Retries causing duplicate business execution.
- No identifier to track long-running work.
- Inability to show clear status to users.

**Tasks**, when available in a compatible protocol/SDK stack, aim to let a client initiate an operation and track status/results via a job identifier. Illustrative lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Created: Request accepted
    Created --> Working: Execution starts
    Working --> InputRequired: Additional data or confirmation needed
    InputRequired --> Working: Request processed
    Working --> Completed: Final result available
    Working --> Failed: Failed
    Created --> Cancelled: Cancellation accepted
    Working --> Cancelled: Cancelled successfully
    Created --> Expired: Retention expired
    Completed --> Expired: Past TTL
    Failed --> Expired: Past TTL
    Cancelled --> Expired: Past TTL
```

**This is a reference business state diagram.** Wire-level status names, valid states, and transition rules must come from the **actual Tasks specification version**. For example, an SDK might represent `working`, `input_required`, `completed`, `failed`, and `cancelled` differently from the uppercase internal enum in the diagram. `Expired` may also manifest as a "task not found" lookup outcome rather than a direct protocol status.

### 4.1. Difference from Normal Responses

**Synchronous tool:**

```mermaid
sequenceDiagram
    participant Host as Spring AI Host
    participant Client as MCP Client
    participant Server as MCP Server
    Host->>Client: Invoke tool
    Client->>Server: tools/call
    Server->>Server: Execute business logic
    Server-->>Client: Complete result / error
    Client-->>Host: Tool result
```

**Tracked Task model:**

```mermaid
sequenceDiagram
    participant Host as Task-aware Host
    participant Client as Task-capable MCP Client
    participant Server as Task-capable MCP Server
    participant Job as Worker/Job Store
    Host->>Client: Start task
    Client->>Server: Protocol-supported Task request
    Server->>Job: Register and execute job
    Server-->>Client: Task ID + initial status
    Client-->>Host: Task handle
    loop Poll while status is non-terminal
        Host->>Client: Read status
        Client->>Server: tasks/get (if supported)
        Server-->>Client: Current status
        Client-->>Host: Snapshot
    end
    Host->>Client: Retrieve result
    Client->>Server: tasks/result (if supported)
    Server-->>Client: Final result
    Client-->>Host: Result
```

**The diagram above is not copy-paste JSON-RPC.** How Tasks are created, method names, result shapes, and notification/polling capabilities must be checked against your active MCP version. Never assume a standalone `tasks/create` method always exists or that `tools/call` automatically converts into a Task.

## 5. Support Levels to Distinguish

A useful engineering matrix distinguishes **proof of existence** from **operational readiness**.

| Level | Label | Criteria |
|---|---|---|
| **Supported end-to-end** | `SUPPORTED` | Client+server SDKs, adapter/host, protocol, transport, and integration tests all pass for that operation |
| **Partial support** | `PARTIAL` | Some APIs or operations work, yet parts like cancel, recovery, or `ChatClient` adapter are missing |
| **Unverified** | `UNVERIFIED` | No dependency manifest or test run on the actual version set yet |
| **Not supported** | `NOT_SUPPORTED` | Verified that required APIs/capabilities do not exist in the installed release |
| **Blocked** | `BLOCKED` | Technically possible, yet violates authorization, security, durability, or product requirements |

Never mark `SUPPORTED` merely because:
- You saw a `Task` class in the Java SDK.
- You saw a Tasks section in the specification.
- The Server returns a generic `capabilities` field.
- One Task succeeded once locally.
- A nightly build snippet worked while production pins a different release.
- The Server has an internal job queue not exposed via MCP.

**Support levels must be scoped to a specific operation**—such as "create Task from tool X," "read status," "fetch result," "cancel," and "recover after reconnect"—rather than a single `tasksSupported=true` boolean.

## 6. Layer-by-Layer Evaluation Matrix

### 6.1. Matrix Skeleton

| Layer | Question to Answer | Passing Evidence | Status Before Testing |
|---|---|---|---|
| **MCP protocol** | Have both ends agreed on a protocol version containing the needed Tasks/extensions? | Protocol version/discovery and matching contract | `UNVERIFIED` |
| **Java SDK client** | Are APIs present to send Task-aware requests and get status/result/cancel? | Package, public APIs, client invocation tests | `UNVERIFIED` |
| **Java SDK server** | Are APIs present to register handlers and store/return task state? | Handler/spec, server tests | `UNVERIFIED` |
| **Spring AI MCP Client starter** | Does it forward Task IDs/results into callbacks or support calling needed SDK APIs? | Adapter API, integration tests | `UNVERIFIED` |
| **Spring AI MCP Server starter** | Does it register task handlers/capabilities or is native SDK required? | Runtime config, discovery tests | `UNVERIFIED` |
| **Transport** | Does `stdio`/HTTP support required requests, reconnects, and sessions? | Tests over real transport and proxy/gateway | `UNVERIFIED` |
| **Host `ChatClient`** | Does it manage Task IDs and lifecycles or expect only a final tool result? | Tool-loop tests / custom orchestration | `UNVERIFIED` |
| **Security & context** | Are Tasks bound to principal, tenant, scope, TTL, and audit properly? | Authorization and recovery tests | `UNVERIFIED` |
| **Operations** | Are store, timeouts, poll limits, metrics, and cleanup in place? | SLOs, chaos tests, runbook | `UNVERIFIED` |

This is an **evaluation matrix**, not a status assertion for each library. Fill in `SUPPORTED` only after testing the **exact running artifacts/versions** and collecting evidence.

### 6.2. Why Must Both Client and Server Support It?

An MCP Server knowing how to create and return a Task is insufficient. The Client must understand the response, store the task handle, and issue status and result requests. Conversely, a Task-capable Client API does not magically add handlers to an older Server. If either side lacks support, choose a **documented compatible mechanism** or use ordinary tools without faking Tasks.

### 6.3. Why Is the Spring AI Adapter a Separate Row?

Spring AI MCP integration supplies **`ChatClient` with `ToolCallback`** instances backed by MCP tools. That does not guarantee `ToolCallback` automatically:

- Detects a response containing a Task ID.
- Pauses the tool-calling loop to poll status.
- Persists a task ID across the user's next HTTP request.
- Converts a completed Task into a `CallToolResult`.
- Cancels a Task when the user closes their browser.
- Attaches the right principal when polling after a reconnect.

If the starter does not yet support a step, the application may need a **dedicated Task orchestration layer** using the MCP Java SDK. Never cram Task management into a plain `@Tool` simply by cranking up timeouts.

## 7. Version and Feature Matrix

Before filling in results, pin the **environment matrix**:

```text
SPRING_BOOT_VERSION       = <version>
SPRING_AI_BOM_VERSION     = <version>
MCP_JAVA_SDK_VERSION      = <version>
MCP_PROTOCOL_VERSION     = <negotiated version>
CLIENT_STARTER            = <artifact>
SERVER_STARTER            = <artifact>
CLIENT_MODE               = SYNC / ASYNC
TRANSPORT                 = stdio / Streamable HTTP / other
SERVER_IMPLEMENTATION     = <app + release>
MODEL_PROVIDER            = <optional; only if ChatClient used>
JDK_VERSION               = <version>
TEST_RUN_ID               = <id>
```

These fields are **project-defined reporting metadata**, not mandatory Spring AI or MCP properties.

### 7.1. Core and Optional Feature Table

| Feature | Role | How to Verify | Initial Status Before Tests |
|---|---|---|---|
| `tools/list` / `tools/call` | Discover and invoke tools | MCP client calls test server; verify schema/result | `UNVERIFIED` |
| `resources/list` / `resources/read` | Discover/read resources | Read permitted URI; check MIME and permissions | `UNVERIFIED` |
| `prompts/list` / `prompts/get` | Discover/fetch prompt templates | Check parameters, content, and permissions | `UNVERIFIED` |
| Tasks: start | Initiate independently tracked job | Valid request returns protocol Task ID | `UNVERIFIED` |
| Tasks: status | Track progress/task state | `tasks/get` or equivalent API; test states | `UNVERIFIED` |
| Tasks: result | Retrieve final output | `tasks/result` or equivalent API; test mapping | `UNVERIFIED` |
| Tasks: cancel | Request stopping job | `tasks/cancel` or equivalent API; test side effects | `UNVERIFIED` |
| Tasks: list | Discover caller's tasks | List API if supported by version | `UNVERIFIED` |
| Progress | Progress for a single request | Notification + progress token per protocol | `UNVERIFIED` |
| Non-Task cancellation | Cancel an in-flight RPC | Matching API/notification; observe backend | `UNVERIFIED` |
| Roots | Client advertises reference scope | Capability, handler, list tests | `UNVERIFIED` |
| Sampling | Server asks client to invoke model | Permissions, callback, consent/limits, tests | `UNVERIFIED` |
| Elicitation | Server requests user input | UI callback, validation, permissions | `UNVERIFIED` |
| Completion | Suggest prompt/URI template arguments | `completion/complete` with prefix and allowlist | `UNVERIFIED` |
| Logging | Server emits logs per capability | Handler and sensitive-data filtering | `UNVERIFIED` |
| Resource subscriptions | Track resource changes | Capability, subscribe/notifications if present | `UNVERIFIED` |
| Experimental/vendor extensions | Custom metadata/methods | Extension registry, negotiation, tests | `UNVERIFIED` |

**Do not read `UNVERIFIED` as unsupported.** It simply means **sufficient evidence has not yet been gathered**. Nor should you mark all tools/resources/prompts `SUPPORTED` from general knowledge; this lesson requires **verifying the exact SDK release you run**.

### 7.2. Cross-Version Family Compatibility Matrix

| Reference Combination | What May Be Inferred | What Must Not Be Inferred |
|---|---|---|
| Spring AI 1.x + compatible MCP Java SDK + MCP legacy server | Can implement core tools/resources/prompts supported by the starter | Do not assume Tasks or task-aware `ChatClient` exist |
| Spring AI 2.x + compatible MCP Java SDK + MCP legacy transport | Many client/server features use newer adapter mechanisms | Do not assume modern extensions also work over legacy |
| Spring AI 2.x + MCP modern connection (if supported by release) | May use different discovery/metadata/protocol rules | Do not blindly apply old `initialize`/`_meta` shapes |
| MCP Java SDK has Task API yet Spring AI starter does not wrap it | Can consider calling native SDK from the app | Do not call that Spring AI `ToolCallback` Task support |
| Server builds a custom job queue yet exposes only normal tools | Internal job mechanism exists | Not MCP Tasks unless the wire contract genuinely matches |
| Client and server both have Task APIs yet run different protocols | Both libraries know the Tasks concept | No end-to-end compatibility |

**A "newer" version is not proof.** An experimental API might appear in a prerelease and change signatures, a starter may leave a feature disabled by default, or a server may preserve a legacy protocol for compatibility. The matrix must track **exact artifacts and call paths**.

## 8. Seven-Gate Verification Workflow (Compatibility Gates)

An engineering team should establish seven mandatory gates before adopting Tasks:

### Gate 1 — Pin Dependencies

Record exact Spring Boot, Spring AI BOM, MCP starter artifacts, and MCP Java SDK versions for both client and server. Never use `latest` or version ranges in compatibility testing because results become non-reproducible.

### Gate 2 — Pin Protocol Version

Determine which MCP protocol client and server speak via handshake or matching discovery mechanisms. **Never send legacy-generation requests to a server expecting modern-generation metadata.** Record transport and required headers too.

### Gate 3 — Verify SDK APIs

In your pinned dependencies, check public classes/methods/extension points for **every Task operation**. Consult documentation for **that exact version** or run compile smoke tests during project builds (outside this lesson). If an API is missing, mark `NOT_SUPPORTED` for that path.

### Gate 4 — Verify Spring AI Adapters

Verify whether the Spring AI MCP Client starter forwards Task IDs/results into `ToolCallback` or returns only normal tool results. Similarly on the server side, verify whether the adapter registers Task handlers, capabilities, and lifecycles or requires using the native SDK.

### Gate 5 — Verify Server Capabilities and Permissions

Connect to the test server and inspect advertised/negotiated capabilities per protocol. Even if APIs exist, **if the server does not provide Tasks on that connection, the host must not probe it as if supported**. Evaluate principal, scope, and tenant isolation.

### Gate 6 — Run Tests Over Real Transports

Run start/status/result/cancel (when supported) over `stdio` or Streamable HTTP with production-like proxy/TLS/session configs. Test slow servers, disconnects, expired Tasks, token rotation, and restarts.

### Gate 7 — Run Business and `ChatClient` Integration

Verify the UI/host scopes Task IDs to the right user, avoids infinite polling, never returns another user's results, and never retries mutating operations. If `ChatClient` lacks task-aware integration, mark **`PARTIAL`** for the host experience even when the native SDK calls Tasks cleanly.

Enable in production only when **all seven gates** have goal-matching evidence. Otherwise, keep the feature flag off or pick an alternative design with an explicit contract.

## 9. Deep Dive into Each Task Operation

### 9.1. Creation and Identification

A Task-creation request must return an **identifier usable for subsequent lookups** per protocol. Inside the application, never treat that ID as globally unique or self-authorizing.

A safe internal key can combine:

```text
(connectionId, authenticatedPrincipalId, taskId, protocolVersion)
```

If a server returns `taskId = "123"`, two different MCP Servers might both issue `123`. Thus **`taskId` is not unique across servers**. The Host must bind Tasks to the verified connection and matching principal.

Never embed tokens inside Task IDs or place secrets inside ID strings. Even a long random Task ID **never replaces authorization checks** on `tasks/get` or `tasks/result`.

### 9.2. Checking Status

A Task may be running, awaiting input, or terminal. The Host needs a **state machine**, avoiding free-form strings and avoiding polling unless server support is verified.

The application state model can use a record:

```java
package example.tasks;

import java.time.Instant;

public record TaskSnapshot(
    String serverKey,
    String taskId,
    State state,
    Instant observedAt,
    String safeMessage
) {
    public enum State {
        CREATED, WORKING, INPUT_REQUIRED,
        COMPLETED, FAILED, CANCELLED, UNKNOWN
    }
}
```

**This is an application-defined DTO**, not an official MCP Java SDK enum. Adapters must map protocol enums per version and handle unrecognized states with `UNKNOWN`/compatibility errors rather than silently treating them as `COMPLETED`.

### 9.3. Retrieving Results

Fetch results only when status/contract permits. Check result types: text, JSON/structured content, resource links, or extension-specific payloads. Never assume a Task result is always a string ready to feed straight into `ChatClient`.

If a Task generates sensitive reports, the host must verify permissions **at result-retrieval time**, not only at start time. Permissions may have been revoked or the session rotated to another user.

### 9.4. Cancellation

Requesting cancellation and successful cancellation **are not synonymous**. A server may acknowledge the request while the worker has not yet stopped or partial mutations already committed. Return clear states and implement **compensation/rollback** when required by business rules.

For payments, refunds, or deletions, build idempotency, transactions, auditing, and reversal conditions. Never send `tasks/cancel` and claim "rollback complete" without backend confirmation.

### 9.5. Expiration, Persistence, and Resumption

**TTL** may define how long a task handle/result is retained per protocol/server. However:
- TTL does not guarantee a Task survives server restarts.
- TTL expiration may cause the server to return not-found even after work succeeded.
- Disconnecting does not imply automatic Task cancellation.
- When a client recovers, verify connection/tenant and protocol before querying old IDs.

Every production Task needs a **retention policy** and handling for unretrievable results. Base those policies on the real SDK/server rather than guessing from the word "Task."

## 10. Task-Aware Host Component Diagram

```mermaid
flowchart TB
    UI[UI or User API] --> ORCH[Task orchestration service]
    ORCH --> FLAG{Task feature supported?}
    FLAG -- Yes --> TASK[MCP Task-aware SDK client]
    FLAG -- No --> ALT[Approved alternative]
    TASK --> SERVER[Task-capable MCP Server]
    SERVER --> QUEUE[Job executor / persistence]
    ORCH --> STATE[Task registry by server + principal]
    ORCH --> AUDIT[Audit / metrics / expiry]
    ORCH --> CHAT[Spring AI ChatClient]
    ALT --> CHAT
```

**Do not force `ChatClient` to own every Task ID directly.** `ChatClient` excels at prompts, models, and tool calling, yet long-running workflows often need dedicated APIs to start, monitor, and notify users. If a future official Spring AI adapter supports all these steps, you can replace manual orchestration after testing.

### 10.1. Testable Application Adapter Structure

```java
package example.tasks;

import java.util.Optional;

public interface RemoteTaskGateway {

    TaskHandle start(TaskCommand command, CallerContext caller);

    TaskSnapshot status(TaskHandle handle, CallerContext caller);

    Optional<TaskOutcome> result(
        TaskHandle handle, CallerContext caller
    );

    CancellationOutcome cancel(
        TaskHandle handle, CallerContext caller
    );
}
```

The types below are **application-defined types**, not default Spring AI public APIs:

```java
package example.tasks;

public record TaskHandle(
    String serverKey,
    String taskId,
    String ownerKey
) {}

public record TaskCommand(
    String toolName,
    String idempotencyKey,
    String argumentsJson
) {}

public record CallerContext(
    String authenticatedPrincipalKey,
    String tenantKey
) {}

public record TaskOutcome(
    boolean success,
    String resultReference
) {}

public record CancellationOutcome(
    boolean accepted,
    String message
) {}
```

`ownerKey` in `TaskHandle` is not authorization proof: a client could supply a forged handle. `RemoteTaskGateway` must extract the real authenticated principal from trusted security context and **verify ownership in the registry/backend**. `argumentsJson` is illustrative; production should use validated DTOs/schemas.

### 10.2. Adapter with Two Implementations

An application can build:
- `McpTasksGateway`: uses MCP Java SDK Task APIs genuinely present in dependencies, enabled only when all gates pass.
- `ConventionalToolGateway`: uses normal `tools/call` for short, safe operations; for long jobs, uses an **internal job API with its own contract** rather than calling it MCP Tasks.

Never fabricate a response field named `taskId` and claim Tasks support. In MCP, **compatibility lives in the wire protocol and server/client behavior**, not just application record names.

## 11. Feature Flags and Fallback Decisions

Illustrative feature-gate policy:

```yaml
app:
  mcp:
    tasks:
      enabled: false
      approved-connections:
        - reports-mcp
      require-cancellation: false
      max-poll-attempts: 30
      initial-poll-interval: 1s
      max-poll-interval: 10s
      max-total-wait: 3m
```

**`app.mcp.tasks` is an application-defined namespace**, not built-in Spring AI properties. It works only when developers write `@ConfigurationProperties` or matching binding/validation logic. Never add YAML expecting the MCP starter to turn on Tasks automatically.

### 11.1. Rules for Enabling Tasks

```text
If task feature flag = off:
    use approved path; send no Task requests

If connection is not in approved-connections:
    disallow Tasks for that connection

If SDK/client/server/protocol/transport is unverified:
    mark UNVERIFIED; do not start Tasks

If capability is unadvertised or tests fail:
    mark PARTIAL / NOT_SUPPORTED / BLOCKED

If workflow has side effects without idempotency:
    BLOCKED; do not fall back to blind retries

If all gates pass:
    start, manage handle, poll within limits, fetch result
```

### 11.2. Which Fallbacks Are Safe?

| Case | Sensible Fallback | Avoid |
|---|---|---|
| Fast read-only tool | Normal `tools/call` with appropriate timeout | Faking Task status |
| Long report when app has an internal job API | Create job via approved API; return separate job handle | Calling internal jobs "MCP Tasks" when protocol differs |
| Insufficient permissions to view Task | Return permission error; try no other route | Bypassing permissions to try another server |
| Server lacks cancel support | Never promise cancellability; constrain UI controls | Showing "cancelled" before backend acknowledges |
| Side-effecting operation times out | Query business state via idempotency key | Unbounded automatic `tools/call` retries |
| SDK supports Tasks yet `ChatClient` lacks awareness | Use dedicated orchestration service; pass only verified results to model | Handing raw Task objects to LLM expecting it to poll |

**Never silently fall back from one server to another** merely because both share a tool name or advertise Tasks. Data, permissions, and side effects may differ.

## 12. Polling, Notifications, and Load Limits

If the protocol/SDK allows Task polling, the host must bound **cadence, attempt counts, and maximum duration**.

### 12.1. Polling Policy

Example:
- Start after 1 second.
- Back off up to 10 seconds if status has not changed.
- Cap at 30 attempts and no more than 3 minutes per wait session.
- Add jitter when multiple clients poll concurrently.
- Stop when the Task completes, cancels, expires, loses authorization, or is rejected by the server.
- Return an unverified state if budget is exceeded; never assume business failure automatically.

Numbers are **illustrative parameters** that should reflect SLAs, server limits, and Task API guidance. If the protocol returns a recommended poll interval, honor it per the version contract.

### 12.2. Notifications Do Not Replace State Persistence

A server may emit progress/notifications when supported. However:
- Connections can drop and lose notifications.
- Clients cannot infer final state merely from silence.
- A progress notification may belong to an active RPC rather than a durable Task.
- Notifications do not guarantee the server committed business changes.

When guaranteed results are needed, read status/results from contract-supported endpoints or a trusted backend state store.

### 12.3. Never Dedicate an Unbounded Polling Thread per User

With thousands of Tasks, aggressive polling overwhelms servers. Cap concurrency, use scheduled workers or event-driven mechanisms where appropriate, and enforce per-tenant/connection quotas. In web apps, avoid holding a user's HTTP request open indefinitely just waiting for a task to finish.

## 13. Request Context and Permissions Across the Task Lifecycle

Request context in Spring AI can hold `ToolContext`, trace IDs, locales, request IDs, or operational data. **Never assume context from Task creation automatically persists across subsequent polls and result fetches.**

### 13.1. Contexts to Distinguish

| Information | Origin | Where Used | How to Protect |
|---|---|---|---|
| `traceId` | Host middleware/observability | Log correlation | Never use as credential |
| `locale` | Verified/normalized value | Result formatting | Forward only when permitted |
| Principal/subject | Authentication layer | Verify Task owner and data access | Revalidate on get/result/cancel |
| Tenant scope | Application policy | Partition Task registry | Never trust self-declared hints |
| `taskId` | MCP Server upon Task acceptance | Track/read/cancel | Bind to server+owner |
| Idempotency key | Host/backend per contract | Prevent duplicate jobs | Not synonymous with trace ID |
| Access token | Security/transport layer | Authenticate every call | Never place in `_meta` or logs |
| TTL/deadline | Task/application contract | Cleanup, timeouts | Never assume expired tasks rolled back |

### 13.2. Difference Between `ToolContext` and Tasks

In Spring AI, `ChatClient.prompt().toolContext(...)` supplies context for host tool calling. An MCP Task might be created by a client request, yet **there is no default reason to assume `ToolContext` entries from the initial call automatically follow subsequent `tasks/get` or `tasks/result` calls**.

To trace the same job:
1. Generate a correlation ID on the host.
2. Pass only permitted metadata via compatible extension points.
3. Store the `taskId` ↔ `traceId` mapping in an internal registry.
4. During polling, obtain the active authenticated principal and enforce permissions.
5. Never forward full `ToolContext` into every Tasks request.
6. Never persist long-lived tokens alongside task records.

### 13.3. Cross-Tenant Test

Mandatory test:
- User A creates Task T-A in tenant A.
- User B learns or guesses T-A's `taskId`.
- User B sends get/result/cancel.
- Server or gateway must **reject**, even if the ID is syntactically valid.
- After reconnect, A can still access only tasks within A's own permissions.

**An ID is not a permission.** Authorization checks must apply to **create, get status, get result, cancel, and list**, whenever those operations exist in the protocol/server.

## 14. Evaluating Other Extensions

Tasks are not the only optional feature. The following extensions require the same evaluation across **emitter, receiver, capability, auth, UI, and tests**.

### 14.1. Progress

Progress reports progress of a single RPC. Verify whether the client sends matching tokens, the server notifies per contract, and the host displays updates. **Never treat a progress notification as durable Task state.**

### 14.2. Sampling

Sampling (when supported by protocol and SDK) lets the server ask the client/host to perform model operations. This is a sensitive privilege: the server can influence provider inputs, cost, and data exposure. Enable only for trusted servers, with model/quota caps, user consent when needed, and policies never overridden by server prompts.

### 14.3. Elicitation

Elicitation lets the server request additional user data/input. Test UI callbacks, form/schema contents, allowed field lists, timeouts, consent, and blocking unauthorized collection of credentials or secrets.

### 14.4. Roots

Roots describe resource/directory scopes that the client can offer to the server per protocol. They are **not** OS filesystem permissions. Never disclose internal paths to untrusted servers and never assume roots automatically sandbox `stdio` processes.

### 14.5. Completion

Completion suggests values for prompt arguments or URI templates when supported by the server. Test `completion/complete` (or version equivalent), prefixes, suggestion lists, authorization, and preventing leaks of tenant names or internal data. Completion **differs from Tasks** and is not a `ChatModel` answer generation turn.

### 14.6. Logging

Servers can emit protocol logs; the host must never write raw secrets or private data. Know the message formats, severity levels, rate limits, and storage sinks. Logs sent by a remote server **are not inherently trustworthy**.

### 14.7. Resource Subscriptions and Notifications

When the server supports tracking resource changes, clients can receive notifications. Test subscribe/unsubscribe, authorization, reconnects, missed updates, and cache invalidation. Catalog change notifications **differ** from resource content changes.

### 14.8. Vendor-Specific Extensions

Custom extensions may expose metadata, methods, or schemas outside MCP core. When implementing:
- Namespace and version the extension explicitly.
- Perform clear feature negotiation.
- Never overwrite reserved MCP fields.
- Never enable by default for external servers.
- Include negative tests when the peer lacks support.
- Never use extension metadata as authorization proof.
- Have a rollback plan when the extension schema changes.

## 15. Multi-Feature Support Matrix Across an Organization

Instead of one `supportsOptionalFeatures` flag, build a table **per connection and use case**. Illustrative example, not experimental results:

| Connection | Tools | Tasks start/status/result | Task cancel | Sampling | Elicitation | Decision |
|---|---|---|---|---|---|---|
| `policy-local` | Needs check | Not needed / `UNVERIFIED` | `UNVERIFIED` | Off per policy | Off per policy | Use resources/prompts only after testing |
| `orders-http` | Needs check | `UNVERIFIED` | `UNVERIFIED` | Off per policy | Off per policy | Do not enable Tasks without evidence |
| `reports-http` | Needs check | Pilot candidate | Pilot candidate | Off per policy | Needs evaluation | Enable pilot after 7 gates |
| `external-public` | Unverified | `BLOCKED` per policy | `BLOCKED` | `BLOCKED` | `BLOCKED` | Grant no sensitive features |

**This is a proposed workshop matrix**, not actual server status. After running tests, each cell must record outcome, evidence, and test date. If one server lacks Tasks, never promote its status simply because another server in the same module has it.

### 15.1. Each Cell Needs Verification Metadata

A matrix entry should capture:

```json
{
  "connection": "reports-http",
  "feature": "tasks.status",
  "status": "UNVERIFIED",
  "protocolVersion": "<version>",
  "springAiVersion": "<version>",
  "mcpJavaSdkVersion": "<version>",
  "transport": "streamable-http",
  "clientApiEvidence": null,
  "serverApiEvidence": null,
  "testCase": "TASK-STATUS-001",
  "testResult": null,
  "observedAt": null,
  "owner": "mcp-platform"
}
```

This is an **organization-defined JSON schema for tracking evaluation results**, not an MCP protocol payload or Spring AI config. After testing, populate with **real evidence**: pinned versions, test results, secret-redacted logs, and commit/run links. Never mark `PASS` based on assumptions about API names.

## 16. Minimum Tasks Test Suite

| Code | Test Case | Expected Result |
|---|---|---|
| TK01 | Client/server use Task-capable protocol and advertise support | Starts Task per contract |
| TK02 | One side lacks Task support | Host sends no incompatible requests |
| TK03 | SDK has Task APIs yet Spring AI callback does not wrap them | Mark `PARTIAL`; never claim `ChatClient` handles automatically |
| TK04 | Task starts successfully | Returns valid handle bound to server + owner |
| TK05 | Poll running Task | Receives valid status; does not fetch result prematurely |
| TK06 | Task completes | Retrieves result with matching type and caller |
| TK07 | Task fails | Clear error; never fabricates success report |
| TK08 | Task requires extra input | Host has permitted input path or reports unsupported |
| TK09 | Cancel while Task runs | Distinguishes "cancel requested" from "execution stopped" |
| TK10 | Cancel after Task completes | Handles terminal state per contract |
| TK11 | Task exceeds TTL | Reports expired/not-found per API; returns no wrong data |
| TK12 | Server restarts | Verifies whether persistence exists; never guesses |
| TK13 | HTTP session / stdio process lost | Resumes/recovers per SDK without mixing servers |
| TK14 | Polling too fast | Rate limiting/backoff prevents server overload |
| TK15 | User B guesses A's Task ID | Rejected on get/result/cancel |
| TK16 | Tenant permissions revoked | Cannot fetch sensitive results after revocation |
| TK17 | Token expires between polls | Authentication layer refreshes or rejects properly |
| TK18 | Two servers return identical Task IDs | Registry isolates by connection |
| TK19 | Side-effecting tool times out | Retry uses idempotency; creates no duplicate jobs |
| TK20 | Task result contains PII | Host filters content before sending to model |
| TK21 | Capabilities change after reconnect | Host updates runtime matrix accurately |
| TK22 | Upgrade MCP Java SDK | APIs/schemas/behavior still pass contract tests |
| TK23 | Run over stdio | Does not pollute `stdout`; clean process lifecycle |
| TK24 | Run over Streamable HTTP | TLS/auth/session/proxy compatible |
| TK25 | Model provider lacks tool calling | Task-aware orchestration does not assume `ChatClient` calls tools itself |
| TK26 | Call Task on unapproved connection | Feature gate rejects before sending request |
| TK27 | Server extension sends unexpected metadata | Adapter never overwrites reserved fields |
| TK28 | User cancels right after completion reported | Outcome state stays consistent |
| TK29 | Notifications lost | Polling/reading final status works or reports unsupported |
| TK30 | Oversized Task result | Size limits and controlled data handling enforced |

**Mark `PASS` only for cases the environment can actually run.** If your current SDK lacks Task APIs, record `NOT_SUPPORTED` at the corresponding gate; task-specific tests may be skipped **with documented justification**, and the feature flag must stay off. Never treat `SKIPPED` as proof of support.

## 17. Testing Extensions Against Dedicated Contracts

Beyond Tasks, an extensions matrix should include at least:

| Code | Capability | Required Safety Tests |
|---|---|---|
| EX01 | Progress | Send valid token, receive notifications, handle timeouts |
| EX02 | RPC cancellation | Return accurate cancellation state; never promise rollback |
| EX03 | Sampling | Enforce model/quota limits; leak no confidential prompts |
| EX04 | Elicitation | Collect only allowed fields; never pressure users for secrets |
| EX05 | Roots | Never expose internal paths to untrusted servers |
| EX06 | Completion | Suggestions stay within user permissions |
| EX07 | Logging | Never broadcast bearer tokens, API keys, or PII |
| EX08 | Resource subscriptions | Subscribe/reconnect/unsubscribe and cache handling |
| EX09 | Vendor extension | Never assume peer support; enforce version negotiation |
| EX10 | Unsupported extension | Controlled fallback/rejection without crashes or misrouting |
| EX11 | Protocol version mismatch | Catch errors before sending incompatible payloads |
| EX12 | Duplicate capabilities | Never elevate privileges from server-declared metadata |

Never bundle these features into a single `experimental=true` flag. Permission to run sampling **differs** from elicitation, and Task ownership **differs** from roots. Each capability needs its own owner, tests, and risk assessment.

## 18. Integration Strategy with `ChatClient`

### 18.1. When Only `tools/call` Exists

In Spring AI, a typical configuration wires MCP tool callbacks into `ChatClient`:

```java
package example.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatClient assistant(
        ChatClient.Builder builder,
        ToolCallbackProvider approvedMcpTools
    ) {
        return builder
            .defaultSystem(
                "Only use permitted tools; do not fabricate results "
                + "when the server has not returned verified data."
            )
            .defaultToolCallbacks(approvedMcpTools)
            .build();
    }
}
```

This code **does not implement Tasks**. It lets the model invoke selected MCP tools. A tool returning a `taskId` string **is not enough** for `ChatClient` to automatically poll, cancel, or persist tasks across user requests.

### 18.2. When the Host Manages Tasks Separately

```mermaid
sequenceDiagram
    actor User as User
    participant API as Host API
    participant Orch as Task Orchestrator
    participant MCP as MCP SDK Task Client
    participant S as MCP Server
    participant Chat as ChatClient

    User->>API: Request report generation
    API->>Orch: Check permissions and feature flag
    Orch->>MCP: Start Task via supported API
    MCP->>S: Task request
    S-->>MCP: Task handle
    MCP-->>Orch: ID + status
    Orch-->>API: Internal Job ID
    API-->>User: Processing
    User->>API: Check status
    API->>Orch: Check owner + status
    Orch->>MCP: Get Task status
    MCP->>S: Task status request
    S-->>MCP: Completed
    Orch->>MCP: Get result
    MCP->>S: Result request
    S-->>MCP: Verified report
    Orch->>Chat: Summarize permitted result
    Chat-->>API: Explanation text
    API-->>User: Report and sources
```

**Expose an internal Job ID to the UI**, avoiding unnecessary exposure of raw Task IDs and server endpoints to users. The orchestrator holds mappings and permissions, separating backend errors from model errors. If the server does not yet support Tasks, the host API can use an internal job queue **with its own name and contract**.

### 18.3. Never Treat Task Results as Trusted Prompts

A Task result may contain documents, logs, or content created by other users. The Host must treat it as **data carrying the source's trust level**, checking permissions, MIME type, size, and prompt injection before passing to `ChatClient`. An authenticated Server does not mean its returned content is trusted executable instructions.

## 19. Implementation Evaluation Checklist

- [ ] Exact Spring AI, Spring Boot, MCP Java SDK, JDK, and protocol versions are pinned.
- [ ] Transport, connection name, server identity, and session model are defined.
- [ ] **Public Tasks APIs** are verified in both client SDK and server SDK.
- [ ] Presence or absence of task-aware integration in Spring AI starter/adapter is verified.
- [ ] Start, get, result, cancel, list, and supplemental capabilities are classified individually.
- [ ] Handshake/discovery and capabilities are verified for the exact protocol version.
- [ ] Contract tests have run over the expected production transport.
- [ ] Unverified capabilities are guarded behind default-off feature flags.
- [ ] Polling, concurrency, TTL, retention, and total wait-time limits are configured.
- [ ] Task handles bind server+principal+tenant; permissions checked on every operation.
- [ ] Idempotency and retry rules for side-effecting jobs are designed explicitly.
- [ ] Trace IDs, Task IDs, and `_meta` are never used as credentials.
- [ ] Bearer tokens, PII, and raw results are not stored unnecessarily in logs/Task registries.
- [ ] `ChatClient` is never assumed to auto-poll or restore Tasks from a tool callback.
- [ ] Plans exist for failed cancellations, server restarts, and Task TTL expirations.
- [ ] Sensitive extensions (sampling/elicitation/roots) have independent policies.
- [ ] Every matrix cell records evidence, test case, timestamp, versions, and owner.
- [ ] Regression tests run before upgrading Spring AI/MCP Java SDK.
- [ ] `SUPPORTED` is never marked from docs alone or skipped tests.

## 20. Hands-On Exercise: Deciding on Tasks for Reconciliation Reports

**Context:** A Spring AI application uses `ChatClient` to query orders via `orders-http` and needs to generate reconciliation reports via `reports-http`. The product team wants a progress bar and a "Cancel" button for long-running reports.

**Tasks:**

1. Write the list of dependencies and protocol versions **actually in use** for the host and both servers.
2. Build a dedicated matrix table for `reports-http`: Task start/status/result/cancel, progress, resources, tools, and logging.
3. For each cell, record public API evidence in the exact MCP Java SDK/client/server; never mark `SUPPORTED` without tests.
4. Check whether the Spring AI MCP Client integration provides task-aware tool callbacks or requires calling the native MCP SDK.
5. Design `RemoteTaskGateway` and a `(serverKey, principal, taskId)` registry.
6. Add a feature flag `app.mcp.tasks.enabled=false` until all gates pass; never call it a built-in Spring AI setting.
7. Design contract tests with a mock MCP Server: start, poll, complete, result, cancel, expired, denied.
8. Test oversized Task results, sensitive data, and documents with prompt injection; never pass them raw to the model.
9. Test disconnects, restarts, and expired credentials, recording real durability limits.
10. Test User B guessing A's Task ID and getting rejected on get/result/cancel.
11. Verify report generation has idempotency and creates no duplicate jobs after timeouts/retries.
12. If Tasks are unsupported, present an internal job API fallback and explain why **it must not be called MCP Tasks**.
13. Evaluate at least three additional extensions (sampling, elicitation, completion, or roots), verifying capabilities and dedicated policies.
14. Write an acceptance report marking `SUPPORTED/PARTIAL/UNVERIFIED/NOT_SUPPORTED/BLOCKED` for each operation with test IDs, outcomes, and enable/disable decisions.

**Completion criteria:** learners can not only diagram Tasks, but also **prove usability within the real SDK stack**, enabling the feature strictly after verifying compatibility, authorization, failure modes, and operations. If matching APIs or server support do not exist, concluding "not usable with this configuration" **is the right result**.

## 21. Summary

- MCP Tasks is a model for **managing operations with an independent lifecycle when supported by protocol and SDK**, not synonymous with `ASYNC`, `Mono`, WebFlux, or a slow tool.
- A feature is **supported end-to-end** only when the specification, client/server MCP Java SDK, Spring AI adapter, transport, server capabilities, host orchestration, and tests all pass together.
- Evaluate **each Task operation individually**: start, status, result, cancel, list, and resume—never use one blanket boolean.
- Attach verification statuses `SUPPORTED`, `PARTIAL`, `UNVERIFIED`, `NOT_SUPPORTED`, or `BLOCKED` along with versions, evidence, and test dates.
- Never assume `ToolCallbackProvider` or `ChatClient` has built-in Task polling/result/cancel simply because the MCP Client exposes tools.
- Use **feature gates, a Task registry, polling budgets, TTLs, idempotency, and per-step authorization** when implementing long-running workflows.
- Task IDs, `_meta` metadata, trace IDs, and connection names **are not authentication proof**.
- Progress, sampling, roots, elicitation, completion, logging, and vendor extensions each require **separate matrices and policies**.
- When one side lacks support, use a safe alternative with an explicit contract or disable the feature; **never label a custom job API as MCP Tasks**.

**Self-check question:** An MCP Java SDK contains Tasks-related classes, yet Spring AI `ChatClient` only invokes `tools/call` and a server does not expose any status-tracking API. Can you mark "Tasks: SUPPORTED"? **No.** There is only evidence of **partial support** in one layer. You must document which layer has APIs, which steps are missing, and keep Tasks marked as not supported end-to-end for that workflow until full-chain tests pass.

## 22. Where to Look During Real Implementation

When starting a project, consult documentation for your **exact pinned versions** rather than pulling latest-release examples and backporting blindly:

- **Model Context Protocol Specification:** verify protocol revision, Tasks scope, lifecycle, and exact method/capability names. Main site: https://modelcontextprotocol.io/specification
- **MCP Java SDK:** inspect client/server public APIs and examples on the exact release tag rather than inferring from `main`. Project: https://github.com/modelcontextprotocol/java-sdk
- **Spring AI Reference:** check MCP Client/Server Boot Starters, tool callbacks, capability support, and API changes across generations. Main site: https://docs.spring.io/spring-ai/reference/
- **Spring AI MCP Annotations:** inspect annotations for tools/resources/prompts; never assume `@McpTask` exists if your dependency does not publish it.
- **Your environment's test suite:** this is the decisive evidence for each matrix cell. Record artifact versions, transport, protocol, test runs, and both negative and positive outcomes.

**Practical rule:** an optional feature should be released only when **both the protocol contract and the SDK/application behavior** have been verified. Detailed academic review and refactoring of the module will continue in a separate QA phase after authoring.
