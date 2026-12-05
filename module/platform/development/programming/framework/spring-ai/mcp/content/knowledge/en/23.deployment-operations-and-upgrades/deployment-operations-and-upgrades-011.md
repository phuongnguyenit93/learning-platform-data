# Pre-Release Compatibility Testing and Preparing Rollback Plans

> **Learning Objective:** Design a **release compatibility gate** for Spring AI applications using the Model Context Protocol (MCP); verify that old and new Clients and Servers still **initialize connections, negotiate versions, discover tools/resources/prompts, execute contracts properly, authenticate/authorize, and recover from errors**. Also build a **drill-ready rollback plan**, defining triggers, STDIO or Streamable HTTP recovery procedures, handling of active sessions and jobs, and reconciliation of side-effecting actions instead of merely swapping JARs/images.

**Context:** This lesson belongs to the **Deployment, Operations, and Upgrades** chapter in the **SPRING_AI_MCP** module. Spring AI integrates MCP so AI applications access **tools, resources, and prompts through a unified contract**, covering MCP Server/Client setup, `ChatClient` integration, transport selection, access control, and tool error testing. Upgrading Spring AI, the MCP Java SDK, the Server, or infrastructure can break contracts at many seams even while business services remain healthy.

**Conventions:** Versions `v1.7` and `v1.8`, hostnames, traffic percentages, and SLO thresholds are **illustrative data**. MCP uses date-based protocol versions (such as `2025-06-18` in certain releases)—do not treat `v1.8` as a real MCP protocol version. APIs, starters, configs, session/cancellation behavior, and observability vary across Spring AI/MCP SDK releases; types like `ReleaseGate`, `ContractSnapshot`, and `RollbackPlan` in this lesson are **application designs**, not built-in APIs. This lesson describes implementable patterns rather than claiming a live pipeline was executed.

## 1. Why a "Green Build" Does Not Mean Ready to Release

A team runs:

```text
Spring AI Host / ChatClient
  ├─ Orders MCP Client → Orders MCP Server
  │                      └─ Orders backend
  └─ Policy MCP Client → Policy MCP Server
                         └─ Document search
```

Today, the Orders Server exposes:

```text
orders_get_status(orderId: string)
orders_cancel_order(orderId: string, reason?: string)
```

The team upgrades `orders-mcp-server` from application version `v1.7` to `v1.8`; all `OrderService` JUnit tests pass. Yet:

- The new build renames `orderId` to `orderNumber` and sets `additionalProperties: false`.
- Older Clients still send `orderId`, causing tool rejections.
- The new HTTP Server adopts a session mode incompatible with deployed Clients.
- The OAuth endpoint requires a different audience/scope not yet configured on the Host.
- The Host's model still holds the stale tool catalog in active sessions.
- An `orders_cancel_order` request commits right before Pod replacement, yet the Host misses the response and retries.
- Rolling back the image to `v1.7` fails because the new release ran an incompatible database schema migration.

**A green build** only says a subset of checks passed. **A safe release** requires proof that the real Client–Server–transport–backend–security–deployment combination works end-to-end and has a verified recovery path.

### 1.1. Two Independent Questions

1. **Is the new release compatible when deployed?** Will existing Clients continue working properly with the new Server, including error and security paths?
2. **Can we recover safely if the new release fails?** Can the old artifact still operate against data, secrets, sessions, jobs, and business state after the new release has served live traffic?

Question 2 can never be answered merely with "we still have the old image".

## 2. Defining Compatibility Layers Properly

A "minor" change can be compatible at one layer while breaking another.

| Layer | Verification Question | Example Failure |
| --- | --- | --- |
| **Runtime / artifact** | Does the new JAR/image start on target JDK/OS/arch? | `UnsupportedClassVersionError` or missing native libs. |
| **Protocol** | Do `initialize` and version/capability negotiation succeed? | Client and Server reject each other's protocol versions. |
| **Transport** | Do STDIO or Streamable HTTP framing and lifecycles align? | Older HTTP client uses incompatible SSE mechanics. |
| **Discovery** | Do `tools/list`/`resources/list`/`prompts/list` match capabilities? | Server drops a tool name the Host relies on. |
| **Schema** | Are inputs/outputs compatible with older Clients? | Adding a `required` field; changing `string` → `object`. |
| **Semantics** | Does the same tool name retain its behavioral meaning/effects? | `cancel_order` changes from pending approval to immediate cancel. |
| **Authorization** | Do identity, scopes, audience, tenant, and object checks hold? | New scope causes 403s or widens access unintentionally. |
| **Operational** | Do sessions, timeouts, retries, cancellation, quotas, metrics hold? | Rolling deploy drops session state. |
| **Data / backend** | Does code remain compatible with persisted schemas and active jobs? | Old code fails to read newly written records. |
| **Rollback** | Can old behavior resume cleanly and reconcile side effects? | Pods revert yet background job formats fail. |

**Compatibility is not a Maven boolean.** Name **specific consumers**, the exact capabilities they rely on, and the transitional conditions you commit to support.

### 2.1. "Backward Compatibility" Must Specify Direction

Conventions used in this lesson:

- **Backward-compatible Server change:** supported older Clients continue calling the new Server with promised behavior intact.
- **Forward-compatible Client change:** newer Clients still operate against older Servers within agreed capabilities, when supported by the team.
- **Mixed-version compatibility:** during rolling rollouts, old/new Servers and old/new Hosts interoperate per the matrix.
- **Rollback compatibility:** after the new Server has mutated data, the old Server still operates safely or has an approved migration/compensation plan.

Never state "backward compatible" without specifying **which side is older**.

## 3. Inventorying Versions and Real Consumers

Before every release candidate, gather a **release inventory** from build/config management—never guess from image tags.

```yaml
# Example internal manifest maintained by the release team.
releaseCandidate:
  service: orders-mcp
  appVersion: "1.8.0"
  artifactDigest: "sha256:DEMO_DIGEST_REPLACE_WITH_REAL_VALUE"
  jdk: "21"
  springBootVersion: "LOCKED_IN_BUILD"
  springAiVersion: "LOCKED_IN_BUILD"
  mcpSdkVersion: "LOCKED_IN_BUILD"
  advertisedTransports: [streamable-http]
  documentedProtocolVersions: ["FROM_TESTED_SDK"]
  tools:
    - orders_get_status
    - orders_cancel_order
  rollbackCandidate: "orders-mcp:1.7.4@IMMUTABLE_DIGEST"
```

This manifest is an **application-defined deployment document**; replace placeholders with real build/test data before deciding to release. Never treat `advertisedTransports` alone as proof the Server actually supports them.

### 3.1. Grouping Clients by Cohort

| Client Group | Current Transport | Key Contract | Upgrade Constraints |
| --- | --- | --- | --- |
| Spring AI Host A | Streamable HTTP | `orders_get_status`, `orders_cancel_order` | Multi-replica, sessions/retries. |
| Spring AI Host B | STDIO | `orders_get_status` | Host-installed artifact; JDK/OS. |
| Desktop Client C | STDIO | `tools/list` and local tools | Cannot update all machines simultaneously. |
| Batch Client D | HTTP | Export job/status | Jobs outlive rolling restarts. |
| Legacy Client E | Legacy HTTP+SSE (if any) | Legacy contract | Requires dedicated migration plan. |

This is a **sample list**, not a claim that all Clients share compatibility with one MCP Server build. Track Client versions, dependencies, platforms, owners, upgrade cadences, and support windows.

### 3.2. Freezing the Release Candidate

A passing test on `orders-mcp:1.8.0` today means nothing if tomorrow that tag points to a different image. Always:

- Pin source commits/tags and dependency versions.
- Record JAR/image checksums and digests.
- Record runtime/JDK versions and active config profiles.
- Use identical immutable artifacts across staging, canary, and rollback.
- Never rebuild binaries after testing and call them the same release candidate.

If runtime configuration changes after testing, determine which tests must re-run.

## 4. Building a Client × Server × Transport Matrix

A compatibility matrix must cover **every committed combination**, not just latest-to-latest.

| Client | Server v1.7 | Server v1.8 RC | Required Test Suite |
| --- | --- | --- | --- |
| Host A v2.3, HTTP | Active | **Must PASS before rollout** | `initialize`, discovery, auth, tool calls, retries, streaming. |
| Host A v2.4 RC, HTTP | **PASS if rollback needed** | Must PASS | Both directions active during rollback window. |
| Host B v1.9, STDIO | Active | PASS if new STDIO artifact shipped | Spawn, JSON-RPC `stdout`, tool semantics, cleanup. |
| Supported Desktop C, STDIO | Active | PASS when receiving new package | OS/JDK paths, permissions, shutdown. |
| Legacy E, SSE | Legacy contract | Do not assume | Migration test or deprecation notice. |

"PASS" cells represent **planned release criteria**, not live measurements from a real system.

### 4.1. One-Way or Bidirectional?

When releasing **Server first, Client second**:

```text
Phase 0: Client old + Server old
Phase 1: Client old + Server new
Phase 2: Client new + Server new
```

If rolling back the Server during Phase 2 is possible, you must also test:

```text
Client new + Server old
```

If that pairing is unsupported, your rollback plan must require **rolling back Clients too**, splitting traffic, or delaying Client rollout—never blindly rolling back the Server alone.

### 4.2. Split by Capabilities, Not Just Version Strings

A Client may require `tools` without ever touching `resources` or `prompts`. Capability tests verify **what is actually negotiated and advertised**:

- When the Server exposes `tools`, Clients can list and invoke required tools.
- When the Server omits `resources`, Clients must not unconditionally call `resources/list` and treat its absence as a Server failure.
- When a real Client depends on `prompts/get`, a candidate dropping `prompts` must fail the release gate.
- When Clients lack support for a new capability, the Server must behave compatibly or document a breaking change.

## 5. Protocol Handshake Is the First Gate

MCP speaks JSON-RPC; Client and Server must initialize and agree on interaction rules before invoking tools.

Illustrative `initialize` request:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "spring-ai-host-test",
      "version": "2.4.0-rc"
    }
  }
}
```

Illustrative valid response:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "orders-mcp",
      "version": "1.8.0"
    }
  }
}
```

This is a **fixture for an example protocol version**, not a claim that every latest release uses that exact date. `serverInfo.version` is the application version—**not** `protocolVersion`.

### 5.1. What Tests Must Assert

1. Server returns a JSON-RPC response matching `id`.
2. `protocolVersion` is accepted by the Client SDK per **the negotiated version rules under test**.
3. `capabilities` includes every group the Client actually uses.
4. `serverInfo` matches expected shape and is never treated as authentication proof.
5. Client completes initialization lifecycle, typically including `notifications/initialized` when applicable.
6. Only afterward does the Client discover and invoke authorized tools.
7. When no common version exists, the Client reports diagnosable **protocol incompatibility** rather than faking success.

Never pass a handshake merely on HTTP 200 or child process `isAlive() == true`.

### 5.2. Handling Version Mismatches

Depending on version and SDK, a Server may counter-propose another version or return an error. Clients **must never silently proceed as negotiated** if the response falls outside their supported set.

```text
Client requested version X
    → Server responds version Y
    → Client checks supported versions
       ├─ compatible → initialize continues
       └─ incompatible → controlled failure, no tool call
```

Avoid naive checks like "any version containing `2025` is compatible". Protocol revisions are not SemVer `major.minor.patch` numbers.

## 6. Testing Tool Contracts: Schemas and Semantics

`tools/list` is contract discovery. Save **normalized snapshots** from the old Server and candidate Server for comparison, remembering **a snapshot diff is only a signal, not the final verdict**.

### 6.1. Tool in the Old Release

```json
{
  "name": "orders_get_status",
  "description": "Fetch order status",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "minLength": 1
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  }
}
```

### 6.2. Change That Risks Breaking Older Clients

```json
{
  "name": "orders_get_status",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderNumber": {
        "type": "string",
        "minLength": 1
      }
    },
    "required": ["orderNumber"],
    "additionalProperties": false
  }
}
```

Older Clients still send `orderId`, so requests now **lack `orderNumber`** and fail validation. Renaming a field merely for prettier naming is still a **breaking contract change**.

### 6.3. Change Classification Table

| Change | Default Assessment | What to Verify |
| --- | --- | --- |
| Adding a new tool | Usually non-breaking for existing callers. | Could Hosts auto-expose sensitive tools or hit name collisions? |
| Removing / renaming an old tool | Breaking if Clients still call it. | Consumer impact, migration/aliases. |
| Adding optional input field with default | Potentially compatible. | JSON Schema/validation; old Clients omitting field still succeed. |
| Adding a `required` field | Usually breaking. | Can older Clients populate the new field? |
| Changing `string` → `integer` or narrowing enum | Usually breaking. | Do legacy values remain valid? |
| Lowering `maximum` / `maxLength` | Potentially breaking. | Do real older payloads exceed new caps? |
| Changing default values | Potentially semantically breaking. | Behavioral tests, not just schemas. |
| Adding an output field | Compatible if consumers ignore unknowns. | Strict decoders, typed DTOs, schema constraints. |
| Removing / changing type of output field | Usually breaking for typed consumers. | Structured content / response parsing. |
| Changing `isError` or error codes | Potentially breaking. | Host error handling and retry logic. |
| Turning a read tool into a write tool | Breaking and hazardous. | Approval/authorization and side-effect audits. |

**Never assume adding fields is always safe.** Strict Client parsers, typed DTOs, `additionalProperties` rules, or model schema validators can choke on new output fields too.

### 6.4. Tool Annotations Never Decide Authorization

Hints like `readOnlyHint` or `destructiveHint` guide Host UI/presentation. They are **hints**, not guarantees of zero side effects. Shifts between read and write behavior must be audited via **semantics and backend effects**, not annotations alone.

### 6.5. Descriptions and Model Impact

Changing `description` rarely breaks JSON parsers, yet it alters **how models choose tools**. Run E2E checks when descriptions change:

- Does the model still pick the right tool?
- Does it loop unnecessarily?
- Does it pick a write tool instead of a read tool?
- Does it still respect approval and permission flows?

Deterministic contract tests remain the foundation; model behavior tests supplement them and never replace schema checks.

## 7. Tool Results: Verify More Than `HTTP 200`

A call:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "method": "tools/call",
  "params": {
    "name": "orders_get_status",
    "arguments": {
      "orderId": "OD-104"
    }
  }
}
```

Server may return:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Order OD-104 is in transit."
      }
    ],
    "isError": false
  }
}
```

### 7.1. Outcomes That Must Be Tested Separately

**Success:** `CallToolResult` contains contract-compliant content/structured data with `isError: false`.

**Tool error:** Server returns a result with `isError: true`. This is a **business/tool-layer error**, not HTTP 500.

**JSON-RPC error:** Protocol/method/handler failure using the `error` object—distinct from `CallToolResult.isError`.

**HTTP transport error:** 401/403/429/503, TLS, or timeouts occurring **before an MCP JSON-RPC result exists**.

**Missing response:** Outcome may be `UNKNOWN` if a side-effecting request reached the backend. Never treat timeouts as "nothing happened".

### 7.2. Structured Content and Typed Consumers

When the Server emits structured output supported by the protocol/SDK version, Clients may bind it to a DTO:

```json
{
  "orderId": "OD-104",
  "status": "IN_TRANSIT",
  "updatedAt": "2026-11-28T10:00:00Z"
}
```

If a new release turns `status` into a nested object or drops `updatedAt`, older typed Clients break even when text `content` looks fine. Run **real consumer contract tests** across both content blocks and `structuredContent` when used.

### 7.3. Pagination and Output-Size Policies

If the Server switches from returning "full lists" to paginated `hasMore`/`nextCursor`:

- Do older Clients realize the response is only one page?
- Might the model present partial results as the complete set?
- Are cursors scoped by permissions, tenants, and expiries?
- Does the Server preserve old `limit`/filter parameters during migration?

Performance optimizations can still be **breaking semantic changes** if older Clients ignore `hasMore`.

## 8. Testing Resources and Prompts Beyond Tools

Not every system uses all three capability groups. Yet whenever real Clients rely on MCP resources or prompts, include them in the compatibility gate.

### 8.1. Resources

When the Server advertises `resources` per version/capabilities, test:

- `resources/list` and `resources/read` for supported URIs.
- Resource templates and URI formats when used.
- MIME types, encodings, and content blocks.
- Resource access control and per-tenant isolation.
- Pagination and notifications when genuinely supported.
- Behavior for deleted/moved resources: clear not-found or migration notices.

Example:

```text
old resource URI:
  catalog://products/SKU-101

new resource URI:
  inventory://items/SKU-101
```

Changing schemes/prefixes without aliases or migration breaks Clients storing older URIs.

### 8.2. Prompts

When Clients invoke `prompts/list` and `prompts/get`:

- Preserve prompt names actively called by Clients.
- Verify `required`/`optional` arguments.
- Verify message roles and content against current Hosts/models.
- Keep secrets out of prompt responses even when newer SDKs support richer content.
- When templates change, test downstream effects on tool selection and safety.

For example, making an optional `locale` argument `required` breaks older Hosts calling `prompts/get` without it.

### 8.3. Missing Optional Capabilities Are Not Automatically Bugs

If a Server omits `prompts`, a tools-only Client can still function fine. Tests must evaluate **each consumer's actual requirements** rather than demanding every optional capability from every Server.

## 9. STDIO: Testing Artifacts and Child Processes in Real Environments

With STDIO, the Client spawns the Server via command/args and communicates over `stdin`/`stdout`. This is a **process boundary**, not an HTTP endpoint.

```mermaid
sequenceDiagram
    participant H as Spring AI Host
    participant P as Child MCP Server
    participant L as stderr reader
    H->>P: Spawn java -jar orders-stdio.jar
    P-->>L: Startup diagnostics (stderr)
    H->>P: initialize (stdin)
    P-->>H: JSON-RPC response (stdout)
    H->>P: notifications/initialized (stdin)
    H->>P: tools/list (stdin)
    P-->>H: tools metadata (stdout)
    H->>P: tools/call (stdin)
    P-->>H: tool result (stdout)
    H->>P: close/stdin EOF per lifecycle
    P-->>L: Shutdown diagnostics
```

### 9.1. STDIO Compatibility Checklist

| Requirement | Mandatory Test |
| --- | --- |
| JDK / OS / architecture | Child executable runs on target runtime with zero missing native libs. |
| Command and args | `java`, JAR path, and working directory resolve properly from Host. |
| `stdout` | Strictly valid MCP JSON-RPC frames—zero banners or logs. |
| `stderr` | Separate logs, actively drained to prevent full-pipe deadlocks. |
| Encoding | UTF-8 and newline-delimited JSON-RPC preserved on the wire. |
| Handshake | `initialize`/`initialized` and capabilities match. |
| Tool lifecycle | `tools/list`, `tools/call`, and errors match schemas. |
| Concurrent requests | Responses correlate cleanly by `id`; no competing threads reading `stdout`. |
| Shutdown | Pipes and processes close strictly by ownership; zero orphans. |
| Timeout / cancel | Cancel individual requests per SDK/Server support without killing shared processes recklessly. |

### 9.2. Never Fix Errors by Merging `stderr` into `stdout`

In a Java Host:

```java
ProcessBuilder builder = new ProcessBuilder(
        javaBinary, "-jar", stdioArtifact);
builder.redirectErrorStream(false);
Process child = builder.start();
```

`redirectErrorStream(true)` injects diagnostic logs into the protocol stream and breaks `initialize`. **Drain `stderr` asynchronously in a separate consumer**; never merge streams.

### 9.3. Test with Real Host Versions

Do not simply run:

```text
java -jar orders-stdio.jar
```

and watch the terminal stay alive. Invoke a **supported MCP Client/SDK**, run the handshake, and execute tools over pipes. Across multiple desktop/CI Hosts, test **every supported Client version and OS runtime**.

### 9.4. Rollback Is Not Overwriting a Running File

For STDIO, each Host may hold an active child process spawned from the old JAR. Safe release and rollback typically follow:

1. Distribute the new artifact at an immutable versioned path.
2. Point Host config to the new artifact for **newly spawned processes**.
3. Let existing child processes drain, cancel, or stop per lifecycle/timeout.
4. On failure, re-pin the old artifact path and spawn new child processes.
5. Never "overwrite the active JAR in place" and assume running processes instantly revert code.

Account for Windows file locks, volume mounts, launch scripts, and env vars in rollback drills.

## 10. Streamable HTTP: Testing Through Proxies, Auth, and Sessions

An HTTP deployment may look like:

```text
Spring AI MCP Client
   → HTTPS / load balancer / ingress
   → MCP Server replicas
   → backend services
```

### 10.1. What Must Be Tested

- Actual MCP endpoint (e.g., `/mcp`) and HTTP methods per SDK.
- `Content-Type`/`Accept` headers and streaming when needed.
- TLS/CA/truststores, auth challenges, and bearer tokens/scopes.
- Reverse proxy forwarding/rewrites, idle timeouts, and buffering.
- Session headers and tracking when running stateful mode.
- Reconnect/`initialize` behavior during Pod churn.
- Load balancing across mixed-version replicas during rolling deploys.
- Max payload, rate/quotas, and per-tool authorization at Gateway/Server.

Never claim "MCP compatible" solely because `GET /actuator/health/readiness` returns 200.

### 10.2. Legacy SSE Is Not Streamable HTTP

If legacy SSE Clients remain, **never** treat an SSE URL as interchangeable with Streamable HTTP. They differ in lifecycles, endpoint layouts, and methods. You may need to:

- Keep a legacy endpoint/adapter during a migration window if policy permits;
- Upgrade Clients before swapping the Server;
- Run dual Server versions/transports behind explicit routing;
- Publish deprecation deadlines and maintain rollback support.

Never edit `spring.ai.mcp.*` properties from memory and assume the right transport activated; verify with HTTP wire tests and real SDK Clients.

### 10.3. Stateful Sessions and Canaries

```text
initialize session S1 → replica A (Server v1.7)
tools/call in session S1 → replica B (Server v1.8)
```

If A holds session state in RAM unshared with B, Clients fail. A **per-request** 10% canary can be far riskier than a **per-session** canary.

Pick a tested strategy:

- Session/connection-sticky routing when stateful Servers need it.
- Compatible shared session store when supported by the framework.
- Stateless mode when genuinely supported by Server, SDK, and use case.
- Explicit reinitialize/reconnect flows when old sessions drop.
- Session draining before terminating old-version Pods.

Never treat session identifiers as auth tokens or unique metric labels. Auth and authorization remain independent.

### 10.4. Streaming / Proxy Failures

HTTP 200 means nothing if a proxy **buffers event streams** until request completion. Tests must timestamp event delivery at the Client to catch:

- Delayed progress or timeouts caused by buffering.
- Streams severed during rolling updates.
- Required headers stripped by ingress.
- Client parse failures when hitting mixed Server versions.
- Uncleaned resources after cancellation or disconnect.

## 11. Authentication and Authorization Belong in the Compatibility Gate

A new Server that boots cleanly yet rejects all existing Clients with 401/403 is a **failed release**. Conversely, a new Server that drops audience/tenant checks so all tool calls succeed is a **critical security hole** disguised by passing functional tests.

### 11.1. Security Matrix

| Test | Expected Outcome |
| --- | --- |
| Missing credentials when HTTP auth required | Rejected before tool business logic. |
| Expired / wrong-issuer token | Rejected. |
| Wrong-resource audience token | Rejected; never accept tokens scoped for another MCP Server. |
| Valid token missing required scope | Denied for that privileged tool. |
| Valid scope, wrong order owner / tenant | Denied at object-level authorization. |
| Valid user, scope, tenant, and target | Succeeds per business rules. |
| Write tool lacking required approval | Blocked until trusted confirmation. |
| Tool/resource outside Host allowlist | Host never exposes or invokes outside policy. |

When updating OAuth Protected Resource Metadata, authorization server discovery, or client registrations, test with **exact live auth flows and Client versions**. Never grant overly broad write scopes just to silence 403s during rollout.

### 11.2. STDIO Security Can Also Regress

STDIO does not carry HTTP OAuth headers, yet child processes wield OS, filesystem, and backend credentials. A new release might accidentally:

- Run as root/admin.
- Access paths outside the allowed workspace.
- Print environment secrets to `stderr`.
- Let the model pass arbitrary shell commands or paths.
- Share one service account across tenants and leak data.

Test these boundaries even when `initialize` and `tools/call` succeed.

### 11.3. Never Use Correlation/Trace IDs as Proof of Permission

`conversationId`, `traceId`, and `mcpRpcRequestId` aid debugging—they **grant zero permissions**. Rolling back code must never relax auth merely to preserve compatibility.

## 12. Layering Tests: Fast Checks First, Expensive Checks Later

```mermaid
flowchart TD
    A["1. Unit/schema diff"] --> B["2. Consumer-driven contract"]
    B --> C["3. MCP SDK integration"]
    C --> D["4. STDIO / HTTP wire+security tests"]
    D --> E["5. Deployment smoke + multi-version tests"]
    E --> F["6. Fault, load, rollback drills"]
    F --> G["7. ChatClient/model E2E when needed"]
```

**Goal:** catch schema breaks fast before spinning up clusters, then validate live wire protocols, identities, sessions, and packaged artifacts.

| Layer | Description | Blocks Release When |
| --- | --- | --- |
| Unit / schema | Validate DTOs/JSON Schemas; diff tool inventories. | Missing required fields or incompatible types. |
| Consumer-driven contract | Replay input/output fixtures from supported Clients. | Older Clients fail to call or parse results. |
| SDK integration | Real MCP Client ↔ real/fake MCP Server. | Handshake, capability, or tool lifecycle fails. |
| Transport | STDIO processes, HTTP proxies/TLS/sessions, timeouts. | Startup, routing, streaming, or framing breaks. |
| Security | OAuth, tenants, scopes, approvals, secrets. | Any authorization regression. |
| Load / fault | Concurrency, faults, retries, rolling drains. | Fails SLOs or side-effect safety. |
| `ChatClient` E2E | Model tool selection and error handling. | Major model safety or UX regressions. |

Never substitute direct `OrderService` unit tests for spawning the real STDIO process. Never treat a plausible `ChatClient` text reply as proof an MCP tool was invoked.

### 12.1. Every Release Gate Must Record Evidence

Each test case should log:

```text
testId
clientVersion / serverArtifactDigest
transport + OS/JDK
configProfile / authMode
protocolVersion negotiated
capabilities used
tool/resource/prompt contract revision
result: PASS / FAIL / NOT_APPLICABLE
sanitized log/trace link
owner + timestamp
```

**`NOT_APPLICABLE` requires justification** (e.g., Client never uses `prompts`); never leave hard tests blank and mark them `PASS`.

## 13. Consumer-Driven Contract Tests for Older Clients

Store **fixtures captured from supported Clients**:

```text
contracts/
  host-a-v2.3/
    initialize-request.json
    expected-capabilities.json
    orders-get-status-input.json
    orders-get-status-output-assertions.json
  host-b-v1.9/
    ...
```

This is a logical layout for a reference project—**not a requirement to create extra files in this lesson**.

### 13.1. Example Older Client Input Fixture

```json
{
  "name": "orders_get_status",
  "arguments": {
    "orderId": "OD-104"
  }
}
```

A new Server accepting only `orderNumber` fails this fixture. Under a supported contract, keep a transitional alias/adapter or plan a coordinated breaking rollout.

### 13.2. Assert Behavior, Not Byte-for-Byte Snapshots

A test can assert:

```text
Given: order OD-104 belongs to tenant A, status=IN_TRANSIT
When : Host A v2.3 calls orders_get_status(orderId=OD-104)
Then : MCP tool result is not error
And  : output structure has orderId:string, status:string
And  : status == IN_TRANSIT
And  : no field belonging to tenant B is returned
```

**Avoid** exact byte-for-byte JSON comparisons when property order is non-contractual; typed structural validation and semantic assertions are far more resilient.

### 13.3. JUnit Example Checking JSON Schema Compatibility

This Java snippet shows a **minimal custom check**; it does not replace a full JSON Schema validator:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import java.util.Set;
import java.util.HashSet;
import static org.junit.jupiter.api.Assertions.*;

class ToolContractCompatibilityTest {
    private final ObjectMapper json = new ObjectMapper();

    @Test
    void previouslyRequiredInputMustStillBeAccepted() throws Exception {
        JsonNode oldInput = json.readTree("""
            {
              "type": "object",
              "properties": {"orderId":{"type":"string"}},
              "required": ["orderId"],
              "additionalProperties": false
            }
            """);
        JsonNode candidateInput = json.readTree("""
            {
              "type": "object",
              "properties": {
                "orderId":{"type":"string"},
                "locale":{"type":"string"}
              },
              "required": ["orderId"],
              "additionalProperties": false
            }
            """);

        Set<String> requiredOld = strings(oldInput.path("required"));
        Set<String> requiredNew = strings(candidateInput.path("required"));

        // Necessary condition, NOT sufficient proof of compatibility.
        assertTrue(requiredOld.containsAll(requiredNew),
                "Candidate introduces required fields");
        assertEquals("string", candidateInput.path("properties")
                .path("orderId").path("type").asText());
    }

    static Set<String> strings(JsonNode array) {
        Set<String> out = new HashSet<>();
        if (array.isArray()) {
            array.forEach(node -> out.add(node.asText()));
        }
        return out;
    }
}
```

This snippet checks only **no new required fields** and `orderId`'s type. It **does not check** enums, defaults, patterns, `maxLength`, nested objects, `oneOf`, `additionalProperties`, semantic side effects, output compatibility, or real MCP Clients. Production requires a full JSON Schema dialect validator, consumer fixtures, and protocol integration tests. Never ship sensitive tools based on a tiny subset check.

### 13.4. Testing `structuredContent` Outputs

If Clients read `structuredContent.orderId`:

```text
Server old: content + structuredContent(orderId, status)
Server new: content + structuredContent(orderNumber, state)
```

Even when readable text stays clear, typed consumers crash. Maintain **mocked output assertions** from the old Server and execute them against both the new Server and every supported Client SDK version.

## 14. Fault Injection: Test When Things Go Wrong

An upgrade can pass `initialize`, `tools/list`, and happy-path tool calls yet fail in production when transports drop mid-flight.

### 14.1. Faults by Origin

| Fault Source | Example Injection | What to Verify |
| --- | --- | --- |
| **Protocol** | Wrong version, mismatched response `id`, malformed JSON. | Client fails clearly without mistaking it for tool success. |
| **STDIO** | Spawn failure, stdout banner, stderr flood, EOF. | Bounded timeouts, separated pipes, zero orphans. |
| **HTTP** | TLS failure, 401/403, 429, 502/503, proxy-buffered stream. | No infinite retries; auth and fallbacks behave properly. |
| **MCP Server** | Tool exception, callback timeout, missing capability. | Distinguishes tool vs. protocol errors; cleans up. |
| **Backend** | DB timeout, optimistic lock conflict, API 503. | Concurrency caps hold; never fakes success. |
| **Session** | Rolling restart, Pod swap, expired session. | Clean reconnect/reinitialize per contract. |
| **Stateful jobs** | Accepted then dropped response; worker restart. | Job ID/status queryable; never creates duplicate jobs. |
| **Observability** | Dropped trace context, logs leaking to `stdout`. | Sufficient metrics/logs remain; zero leaked credentials. |

### 14.2. Detectable Failures vs. Unknown Outcomes

For a read-only tool:

```text
tools/call orders_get_status
   → MCP HTTP 503 before handler runs
   → request failed; eligible for rate/timeout-bounded retry
```

For a write tool:

```text
tools/call orders_cancel_order
   → Backend commits successfully
   → Server sends response, connection drops
   → Host sees only timeout
```

In the second case, **the Host does not know whether the cancellation ran**. Tests must prove:

1. No second cancellation fires under a new transaction ID.
2. A `businessOperationId`/idempotency key exists where business requires it.
3. A status lookup / backend reconciliation path exists.
4. Users see an honest `UNKNOWN`/`PENDING` notice until verified.
5. Rolling back the Server never erases committed transaction ledgers.

### 14.3. Testing Timeouts and Cancellation

When the MCP SDK/transport supports `notifications/cancelled`:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/cancelled",
  "params": {
    "requestId": 7,
    "reason": "Release test timeout"
  }
}
```

This notification targets **JSON-RPC request ID 7 on that connection**. It expects no reply and does not prove the backend halted. Tests must separate Client stop-waiting, Server receiving cancel, backend cooperative abort, and already-committed transactions.

### 14.4. Negative Tests Must Clean Up

When simulating hung Servers, crashed children, or endless HTTP streams:

- Enforce finite deadlines on test runners.
- Reap STDIO child processes and reader threads in `finally`.
- Close HTTP connections and response bodies.
- Prevent queue/permit leaks after cancellations.
- Reset test data/transactions in isolated sandboxes.
- Assert contract-guaranteed error codes rather than brittle SDK exception strings.

## 15. Testing Live Packaged Artifacts in Real Environments

An in-JVM test calling business services directly does not verify packaging. Run **artifact validation** against the exact JAR or container image slated for release.

### 15.1. STDIO Artifact Test

```text
Build JAR → Spawn with real executable/args/env
    → initialize
    → tools/list
    → tools/call with fixture
    → inject fault scenarios
    → shutdown and wait for process exit
```

Variations to run:

- Target JDK/OS matching desktop Hosts/CI if supported.
- Java commands/paths containing spaces or launcher wrappers.
- Production profile paired with safe mock backends.
- Slow startup and startup failure cases.
- Heavy `stderr` logging while `stdout` stays strictly JSON-RPC.
- Payloads with Unicode and JSON escaping.
- Tool timeouts, cancellations, and process cleanup.

If you change the Client's executable path post-build without re-testing the new launcher path, old fixture results **are insufficient**.

### 15.2. HTTP Artifact Test

```text
Build image → Deploy to isolated environment
    → gateway TLS/auth
    → MCP initialize
    → tools/list / resources/list / prompts/list per capabilities
    → tools/call fixture
    → streaming / session / reconnect
    → security + fault injection
    → rollout / drain test
```

Test both **through the real ingress/proxy** and directly against the Server (where permitted) to separate app bugs from proxy/network bugs.

### 15.3. Environmental Drift

Local dev may use:

```text
HTTP localhost, no proxy, mock identity
```

Production uses:

```text
HTTPS, ingress, OAuth, 3 replicas, restricted egress
```

Passing locally proves nothing about production routing, auth, or sessions. Staging must replicate **failure-inducing mechanics**: TLS/auth, load balancing, session affinity, timeouts, secrets, and network restrictions.

## 16. Data Schemas and the Expand–Migrate–Contract Pattern

An often-overlooked rollback blocker: **the new Server altered data or database schemas** so the old Server can no longer run.

### 16.1. Hazardous Migration Example

Old release reads:

```sql
SELECT status FROM orders WHERE id = ?;
```

New release renames the column:

```sql
ALTER TABLE orders RENAME COLUMN status TO status_code;
```

Immediately rolling back to the old Server after that migration runs breaks old queries because `status` no longer exists.

### 16.2. Implementing Expand–Migrate–Contract

This is a general data-deployment strategy, not an MCP feature:

```mermaid
flowchart LR
    A["Expand<br/>Add new structure without breaking old"] --> B["Deploy compatible reader/writer"]
    B --> C["Migrate / backfill data"]
    C --> D["Verify dual-read/write behavior"]
    D --> E["Rollback window passed<br/>and zero old Clients left"]
    E --> F["Contract<br/>Remove old structure later"]
```

Illustrative sequence:

1. **Expand:** add `status_code` while keeping `status` readable by the old Server.
2. **Compatible application:** new Server handles old/new data or uses consistent transactional dual-writes if required.
3. **Backfill:** run idempotent backfills, measuring completeness and errors.
4. **Verify:** run both old and new Servers against migrated data in staging.
5. **Contract:** drop `status` only after the rollback window closes and zero old consumers remain.

**Never dual-write carelessly:** updating two columns in separate transactions causes drift. Establish a clear source-of-truth rule using transactions, CDC, outboxes, or DB-native migration patterns.

### 16.3. Schema Rollback Is Harder Than Binary Rollback

Destructive migrations or encoding changes may be **irreversible** via a simple `ALTER TABLE`. Restoring a full database backup can also wipe out legitimate transactions committed after the snapshot.

Therefore, every rollback plan must record:

- Which migrations already executed.
- Whether the old Server can read/write the current schema.
- Whether new records contain fields or enums the old code cannot parse.
- Whether snapshots/backups and restore drills were tested beforehand.
- Whether writes must pause, traffic reroute, or business compensation run.
- Who holds authority to approve data restores or potential data loss/merges.

Never equate "we have backups" with having a **safe rollback plan**.

## 17. Side-Effecting Operations and Asynchronous Jobs

Reverting the Server version never undoes:

- Sent emails.
- Canceled orders.
- Issued refunds.
- Granted roles.
- Deleted files.
- Running background export jobs.

### 17.1. Maintain a Business Operation Ledger

An application design can persist:

```text
businessOperationId
  actionType
  target + tenant/principal (protected)
  idempotencyKey
  requestedAt / committedAt
  status = PENDING | ACCEPTED | SUCCEEDED | FAILED | UNKNOWN
  externalTransactionId / jobId
  serverReleaseVersion
```

This is an **illustrative domain schema**, not MCP protocol data. The ledger reveals what `v1.8` actually executed prior to rollback.

### 17.2. JSON-RPC `id` Is Not an Idempotency Key

A request:

```json
{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"orders_cancel_order","arguments":{"orderId":"OD-104"}}}
```

may retry as `id=8` after a reconnect. Two distinct JSON-RPC requests **can represent one identical business intent**. Deduplication requires a stable business key enforced at the backend, not comparing wire `id`s.

### 17.3. `UNKNOWN` Outcomes Must Be Treated Seriously

```text
MCP Server v1.8 commits → response dropped
Host sees timeout → canary rolled back
MCP Server v1.7 restarts
```

Never tell users "the transaction doesn't exist because we rolled back". Reconcile via `businessOperationId`/job ID against the system of record before reporting a final outcome.

### 17.4. Background Jobs Across Releases

If the Server returns:

```json
{"jobId":"job-demo-83","status":"ACCEPTED"}
```

that means **accepted**, not finished. Verify:

- Can new workers read jobs created by the old Server?
- Can old workers read jobs created by the new Server during rollback?
- Can jobs resume, retry, and reconcile without duplicate side effects?
- Does canceling the MCP request affect the job, or is a separate job-cancel tool/API required?
- Do job IDs and states survive Pod deletion?

Never store durable job state solely in Pod RAM if recovery across restarts is required.

## 18. Controlling Config Changes, Secrets, and Client Versions

Not every regression comes from Java code. A new Server might deploy with:

```text
wrong MCP path
wrong SPRING_PROFILES_ACTIVE
wrong OAuth resource audience
missing truststore
wrong secret version
too-short proxy idle timeout
tool allowlist changed unintentionally
```

### 18.1. Configuration Contract

Verify operationally meaningful properties:

| Config Group | Must Verify |
| --- | --- |
| Transport / mode | STDIO opens no unintended HTTP port; HTTP serves expected endpoint. |
| Backend URLs | Target the exact environment; zero prod/staging cross-wiring. |
| Credentials | Secret refs exist with minimal scopes; zero raw values logged. |
| TLS | Valid CAs, truststores, and hostname verification. |
| Timeouts / retries | Match request deadlines; zero blind retries on write tools. |
| Quotas / rates / payloads | Caps preserved or changes explicitly approved. |
| Tool exposure | `tools/list` matches profile allowlist. |
| Observability | Logs/`stderr`/traces stay diagnostic without leaking PII. |
| Sessions | Stateful/stateless modes match SDK and routing. |

An **application-defined** property like `app.mcp.release.version` works only if your code actually reads and enforces it; never assume Spring AI offers a built-in release switch.

### 18.2. Rotating Secrets Is Not an Artifact Rollback

If a canary fails due to a newly rotated secret or certificate:

- Restore **only a valid approved secret version** or fix resource registration per procedure—never re-enable security-revoked credentials.
- Check validity windows, audiences/scopes, and expiries.
- Audit who changed the config.
- Ensure older builds do not demand decommissioned credentials.

When rolling back a security patch, **never automatically restore a vulnerable build** without risk sign-off and compensating isolation controls.

### 18.3. Keeping Client–Server Registries Consistent

If Host A pins its tool callback catalog at startup while the Server changes `tools/list` during rollout, the Host may hold stale metadata. Test discovery/refresh mechanics in your exact Spring AI version; never assume every Host automatically refreshes catalogs upon Server change notifications.

## 19. Release Decision Gates: Require Measurable Standards

Release teams need clear **rejection triggers**, not "looks fine to me".

### 19.1. Release Gates by Risk Category

| Gate | Required Evidence | Fails When |
| --- | --- | --- |
| **Build / provenance** | Immutable digest, JDK/dependency inventory, SBOM. | Tested binary cannot be verified. |
| **Protocol** | `initialize` and capability matrix. | Supported Clients fail handshake. |
| **Contract** | Tool/resource/prompt fixtures, semantic assertions. | Uncoordinated breaking change detected. |
| **Transport** | Clean STDIO wire; HTTP proxy/streaming/sessions working. | Broken process or proxy behavior. |
| **Security** | Auth/tenant/scope/approval tests. | Privileges widened or valid Clients locked out. |
| **Resilience** | Timeouts, cancellation, fault injection, cleanup. | Duplicate-write risk, leaks, or overload. |
| **Performance** | Latency/errors/CPU/memory vs. baseline. | Regressions exceed thresholds. |
| **Rollback readiness** | Old artifact, schema compatibility, drill evidence. | Safe recovery unverified. |

### 19.2. SLOs and Abort Criteria

Illustrative **drill thresholds**, not Spring AI standards:

```yaml
# releasePolicy is an ops-team CUSTOM-DEFINED schema.
releasePolicy:
  canary:
    minimumRequests: 200
    maximumToolErrorRate: 0.01
    maximumProtocolHandshakeErrorRate: 0.005
    maximumP95LatencyRegressionPercent: 20
    maximumAuthorizationBypassCount: 0
    maximumDuplicateWriteCount: 0
  abortOn:
    - unauthorized-tool-execution
    - missing-tool-in-supported-client
    - suspected-double-payment
    - unbounded-resource-leak
```

**Important warnings:**

- Define exact numerators and denominators for error rates.
- Separate HTTP transport errors, MCP protocol errors, and `isError` business errors.
- Low traffic causes noisy percentages; check sample sizes and traffic mix.
- For impactful actions, **one authorization bypass or duplicate write justifies immediate abort**—never wait for 200 requests.
- Never blame the canary for shared baseline infrastructure outages hitting both stable and canary equally.

### 19.3. Who Holds Release and Rollback Authority?

Runbooks should assign:

```text
Release owner     — coordinates the rollout
Platform operator — shifts traffic/images and checks probes
Security owner    — decides on auth regressions or vulnerabilities
Data owner        — decides on migrations and reconciliation
Client owners     — sign off on critical consumers
Incident lead     — triggers rollbacks/mitigations per policy
```

Roles can overlap on small teams, yet **decision makers, criteria, access rights, and communication channels must be explicit**. Never let an automated bot execute destructive rollbacks from a single noisy metric.

## 20. Staged Rolling Deployments and Canaries

```mermaid
flowchart LR
    P["Preflight PASS"] --> S["Staging contract + rollback drill"]
    S --> C["Small canary, session-accurate routing"]
    C --> O{"SLOs/security PASS?"}
    O -->|"Yes"| W["Expand traffic in stages"]
    W --> O
    O -->|"No"| R["Halt rollout + rollback/mitigate"]
    W --> F["Rollout complete + post-check"]
```

HTTP rollout example:

```text
Staging:
  100% test traffic, smoke + fault + security tests

Canary:
  1% → 5% → 25% → 50% → 100%
  each stage needs sufficient time/data to decide
```

Percentages are **examples**. Stateful Servers require controlled **session/tenant cohort** routing rather than random per-request splits; low-traffic systems can use synthetic tests and consumer-group rollouts instead of raw request thresholds.

### 20.1. Measuring Baselines Fairly

Compare stable vs. canary across equivalent conditions:

- Tool mix, input sizes, and result sizes.
- OAuth/tenant classes and peak traffic windows.
- Timeouts, retries, and MCP protocol versions.
- Connection, session, and replica counts.
- Cold vs. warm startup behavior if applicable.
- Shared backend load and upstream incidents.

Never declare new code slow because the canary is warming cold caches while stable runs warm—unless cold startup is itself an SLO target.

### 20.2. Feature Flags and Gradual Exposure

Tool changes can roll out via **expand–enable–deprecate**:

```text
Release N:
  add optional tool capability/new tool
  old tool remains functional

Release N+1:
  enable new tool for explicitly supported Host cohort
  test access/approval/latency

Release N+2:
  migrate remaining clients, measure usage

After deprecation window:
  remove old tool only when contract allows
```

Feature flags belong in **trusted Host/Server policy**, never as booleans passed by the model inside `tools/call.arguments`. If the old Server ignores new flags, verify safe default behavior during rollback.

### 20.3. Never Use Canaries to Test Destructive Actions on Real Users

For refunds, file deletions, role grants, or emails:

- Prefer pre-production fixtures and sandbox backends.
- Enforce consent/authorization tests prior to commit.
- If limited production canaries run, use small authorized cohorts with tight monitoring.
- Never repeat live transactions just to measure p95; use idempotent status queries.
- Block rollout if no reconciliation path exists.

## 21. Preparing Rollback: Prerequisites Before Release

**Reliable rollbacks must be proven before rollout**, never improvised mid-incident.

### 21.1. Minimum Rollback Package

| Item | Evidence |
| --- | --- |
| **Previous artifact** | Exact JAR/image digest, pullable and runnable. |
| **Previous config** | Versioned profiles, endpoints, flags, and secret refs. |
| **Client state** | Host/Client versions and connection registries can revert. |
| **Tool contract** | Prior version works with upgraded Clients, or Client rollback plan exists. |
| **Database** | Old build reads/writes current schema; migration rollback/expand tested. |
| **Sessions** | Clear drain/reconnect/reinitialize handling on Pod/process swaps. |
| **In-flight operations** | Handling for `PENDING`/`ACCEPTED`/`UNKNOWN` operations and job statuses. |
| **Security** | Never reactivates revoked credentials or insecure auth methods. |
| **Traffic** | Access rights and CLI/UI steps tested in staging. |
| **Verification** | Post-rollback MCP smoke, auth, and safety tests ready. |
| **Communication** | Incident owner, Client notifications, and checkpoint schedule. |

### 21.2. Types of Rollback

**Binary rollback:** revert image, JAR, or entrypoint to the prior build.

**Configuration rollback:** restore compatible routing, feature flags, timeouts, or auth settings without swapping binaries.

**Traffic rollback:** halt canary and shift traffic back to stable while both versions run side-by-side.

**Client rollback:** revert selected Host versions if newer Clients cannot speak to the older Server.

**Data repair / compensation:** run dedicated business workflows to fix corrupted state—distinct from a binary rollback.

### 21.3. When Never to Blindly Roll Back

Do not blindly revert binaries when:

- The older Server carries a critical vulnerability patched by the new release.
- A migration already dropped legacy columns/data so old code will corrupt records further.
- Newly queued jobs carry payloads older workers cannot parse.
- The old Server expects a revoked secret or retired audience.
- Multiple `UNKNOWN` operations remain unreconciled, risking duplicate writes during traffic shifts.

In those cases, **pause writes, disable the affected tool, degrade to read-only mode, roll forward a hotfix, or coordinate data migration**—decided by the incident owner and domain authorities from evidence.

## 22. Rollback Runbook for an HTTP MCP Server

A solid runbook specifies **sequence**, not merely `"kubectl rollout undo"`.

### 22.1. Before Shifting Traffic

1. **Confirm the incident:** record impacted Client cohorts, Server version/digest, error category, timestamp, and trace refs.
2. **Contain risk:** freeze canary expansion; disable risky write tools or throttle traffic if needed.
3. **Verify preconditions:** confirm old image, config, and DB/schema compatibility.
4. **Handle in-flight work:** stop admitting new requests to canary, drain within deadline, and record `UNKNOWN` jobs/operations.
5. **Pick strategy:** shift traffic to stable, rollout undo, revert config/feature flags, or roll forward a hotfix.

### 22.2. Illustrative Infrastructure Commands

In Kubernetes, when managing Deployments and rollout history directly, operators can inspect:

```bash
# Illustrative runbook commands only; NOT executed in this lesson.
kubectl rollout history deployment/orders-mcp-http -n ai-platform
kubectl rollout status deployment/orders-mcp-http -n ai-platform
```

When organizational policy allows and the prior revision is verified:

```bash
# Precondition: old revision, schema, config, and secrets verified.
kubectl rollout undo deployment/orders-mcp-http \
  --to-revision=REVIEWED_REVISION \
  -n ai-platform
```

**Never treat `rollout undo` as universally safe:** GitOps/Helm/operators may immediately overwrite it back to the broken version unless the source-of-truth repo changes; revision history may be truncated; and `undo` never reverts schemas, sessions, or database state. In GitOps systems, update the declarative source properly rather than issuing ad-hoc cluster edits.

### 22.3. After Shifting Traffic

1. Wait for readiness and confirm Pods are not crash-looping.
2. Use a **real target-version MCP Client** to run `initialize` and capability checks through the **ingress**.
3. Verify `tools/list` and `tools/call` on critical tools.
4. Run negative security checks: missing token, missing scope, cross-tenant, missing approval.
5. Verify session routing, stickiness, and reconnects.
6. Check backend error rates, latency, resource usage, and SLOs.
7. Reconcile `UNKNOWN`/`ACCEPTED` jobs and side-effecting operations.
8. Monitor across a stability window before closing the incident.

### 22.4. Session Considerations During HTTP Rollback

```text
Session S1 created on Server v1.8
  → traffic shifts back to Server v1.7
  → v1.7 may have no record of session S1
```

Never assume the older Server knows the newer Server's in-memory sessions. Plan to:

- Drain sessions and let Clients reconnect/reinitialize when supported.
- Use a tested compatible session store if available.
- Keep existing sessions pinned until completion when safe.
- Report brief disruptions clearly to Clients/users when sessions cannot survive.

Session IDs and HTTP headers may carry sensitive metadata—never log them raw or treat them as auth tokens.

## 23. Rollback Runbook for an STDIO Server

STDIO is typically managed by the Host as a **child process**; rollback does not mean switching a Kubernetes HTTP Service.

### 23.1. Pre-Position Artifacts

Suppose distribution uses:

```text
/opt/mcp/releases/orders-stdio-1.7.4.jar
/opt/mcp/releases/orders-stdio-1.8.0.jar
```

Host configuration pins an explicit path. Both JARs must carry valid checksums, signatures/provenance, compatible JDKs, and matching profiles.

### 23.2. Sequence

1. Identify which Host installations/versions switched to the new artifact.
2. Stop **spawning new processes of the broken version** by updating trusted launcher/connection configs.
3. Handle active child processes mid-tool: let them finish, request cancellation, or drain by deadline.
4. Preserve business operation IDs for `UNKNOWN` write tools and reconcile.
5. Re-pin the old artifact's executable path, args, and env.
6. Spawn fresh child processes using the verified config.
7. Verify **JSON-RPC-only `stdout`**, isolated `stderr`, `initialize`, `tools/list`, `tools/call`, and error/cancel paths.
8. Confirm zero orphan processes or cross-tenant shared processes remain.
9. Monitor startup errors and JDK/OS compatibility across supported Hosts.

**Never overwrite a JAR underneath a running process and claim it rolled back.** Running JVMs keep previously loaded classes; only newly spawned processes load the reverted path. Windows often locks open JARs, making versioned paths essential.

### 23.3. Containerized STDIO

If the Host launches:

```text
docker run --rm -i orders-mcp-stdio:1.8.0
```

then rolling back means pinning the old image digest/tag **inside the Host's launcher**, not editing a Kubernetes Service. Keep `-i`, avoid `-t` pseudo-TTY framing corruption, and verify STDIO pipes and process cleanup.

### 23.4. Never Kill All Java Processes

Terminate strictly **the child process owned by the target Host/connection**, respecting any other callers sharing it. Never run `"kill all java"` on user machines—you risk terminating unrelated software.

## 24. Rollback Drills: Measure Both Recovery Time and Data Integrity

A staging rollback drill can follow:

```mermaid
sequenceDiagram
    participant O as Release operator
    participant H as MCP Client/Host
    participant N as Server v1.8 Canary
    participant B as Backend
    participant S as Server v1.7 Stable
    O->>N: Deploy candidate
    H->>N: initialize + tools/call
    N->>B: Read data / controlled test job
    B-->>N: Response
    O->>N: Inject contract/latency fault
    O->>O: Abort rollout; record in-flight IDs
    O->>S: Switch to reviewed stable artifact
    H->>S: Reinitialize/reconnect as required
    H->>S: tools/list + tools/call smoke
    S->>B: Query job/status by operation ID
    B-->>S: Authoritative outcome
    S-->>H: Reconciled status
    O->>O: Verify SLO + no duplicate writes
```

### 24.1. What Drills Should Measure

- **Detection time:** from fault onset until gates/monitors fire.
- **Decision time:** from detection until rollback/mitigation approval.
- **Traffic recovery:** when Clients successfully initialize and invoke tools again.
- **Session disruption:** dropped sessions, reconnect spikes, and version-switch errors.
- **Data integrity:** duplicate writes, `UNKNOWN` counts, and orphaned jobs.
- **Resource cleanup:** child processes, HTTP streams, DB cursors, permits, and queues.
- **Security regression:** whether any privilege widened during recovery.
- **Communication:** whether Client owners received clear impact notices.

If the service is healthy yet an `UNKNOWN` refund remains unreconciled, the incident **is not finished**.

### 24.2. Concrete Drill Scenario

**Setup:**

```text
Baseline Server v1.7:
  orders_get_status(orderId)

Candidate Server v1.8:
  changed to orders_get_status(orderNumber)

Host A v2.3:
  still sends orderId
```

**Expected flow:**

1. Host A v2.3 contract test fails before production.
2. Release gate blocks `v1.8`.
3. Team adds an alias/compatibility handler for `orderId` or schedules a controlled migration.
4. Re-run `Client old + Server new`.
5. Also run `Client new + Server old` if Host upgrades precede rollback windows.
6. Only once all pass does canary proceed.

**Lesson:** catch JSON Schema breaks before rollout rather than learning about them during a production outage.

## 25. Compatibility and Rollback Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Old Client initializes new Server. | Negotiated version/capabilities compatible. |
| T02 | New Client initializes old Server in rollback window. | PASS or coordinated Client rollback planned. |
| T03 | No common protocol version exists. | Fails cleanly; dispatches zero tools. |
| T04 | Server drops `tools` capability Client uses. | Contract gate blocks release. |
| T05 | `tools/list` renames a tool. | Caught by consumer-driven test. |
| T06 | Input adds a `required` field. | Old Client fails; blocks release without migration. |
| T07 | Input adds an optional field. | Old Client still executes with sound defaults. |
| T08 | Input changes type/enum/pattern. | Validators and fixtures catch incompatibility. |
| T09 | Output `structuredContent` drops old field. | Strict consumer test fails. |
| T10 | Output adds a new field. | Typed consumer / unknown-property handling tested. |
| T11 | Tool description changes. | Model selection / approval safety verified per use case. |
| T12 | Tool switches from read to write. | Policy re-review enforced; never treated as minor. |
| T13 | `CallToolResult.isError` semantics change. | Error classification / retry tests catch shift. |
| T14 | Resource URI changes scheme. | Old-URI Client fails or alias succeeds. |
| T15 | Prompt adds a `required` argument. | Compatibility tested against older Clients. |
| T16 | Server omits optional capability. | Clients not needing it continue working. |
| T17 | STDIO JAR runs on oldest supported JDK. | Spawns and handshakes cleanly, or blocks release. |
| T18 | STDIO Server prints logs to `stdout`. | Protocol contract FAILS. |
| T19 | Heavy `stderr` while Client reads lazily. | Test catches deadlock; isolated drain fixed. |
| T20 | STDIO child exits mid-tool call. | Transport error + cleanup; never fakes success. |
| T21 | Client uses STDIO while new Server is HTTP-only. | Clear migration/compatibility failure. |
| T22 | Legacy SSE Client hits new Streamable HTTP. | Never assumed compatible by default. |
| T23 | HTTP ingress rewrites path incorrectly. | Ingress handshake fails and gets caught. |
| T24 | HTTP proxy buffers event stream. | Streaming latency/timeout test fails. |
| T25 | Bad HTTP TLS/truststore. | Client refuses connection; gate blocks release. |
| T26 | Missing or wrong-issuer/audience HTTP token. | Server rejects. |
| T27 | OAuth scopes shift outside policy. | Authorization regression test fails. |
| T28 | Valid token targeting wrong tenant. | Server rejects with zero data leaks. |
| T29 | Write tool missing user confirmation. | Host/Server gate blocks execution. |
| T30 | Stateful session hops across replicas. | Sticky/shared/stateless strategy verified. |
| T31 | Per-request canary drops sessions. | Routing test catches loss and adjusts strategy. |
| T32 | Rollback drops newer sessions. | Clients reconnect/reinitialize per policy. |
| T33 | DB migration renames column breaking old Server. | Rollback readiness FAILS pre-release. |
| T34 | Switch to new code before backfill completes. | Migration gate blocks. |
| T35 | New Server writes enum/format unreadable by old code. | Mixed-version test fails. |
| T36 | Write tool commits then loses response. | Marked `UNKNOWN`; idempotency/reconcile runs. |
| T37 | Client retries with a fresh JSON-RPC ID. | Zero duplicate business operations. |
| T38 | New Server queues job, rolls back to old worker. | Job compatibility passes or rollback gated. |
| T39 | Canary breaches latency/error SLO. | Aborts per policy and investigates root cause. |
| T40 | Canary exposes unauthorized tool. | Halts immediately without waiting for sample size. |
| T41 | Shared backend outage hits stable and canary alike. | Separates regression from shared incident. |
| T42 | Image rolled back yet GitOps reverts to broken build. | Source-of-truth and cluster state aligned. |
| T43 | Image tag overwritten after staging test. | Digest/provenance gate catches tampering. |
| T44 | Prod config accidentally exposes admin tool. | `tools/list` + authz gate fails. |
| T45 | Release rotates secret to incompatible version. | Credential test fails; rollback never restores weak secret. |
| T46 | Multi-tenant Host shares STDIO process. | Zero auth/context/data cross-bleed; isolation tested. |
| T47 | Async export still `RUNNING` on Pod termination. | Job status/recovery and graceful drain verified. |
| T48 | Binary rolled back while new-version side effects remain. | Reconciled; never claimed as business rollback. |
| T49 | Low trace sampling hides spans. | Relies on metrics/operation ledger rather than guessing tool skipped. |
| T50 | Post-rollback health returns 200 while MCP tool fails. | MCP smoke test fails; incident stays open. |
| T51 | Client fails to refresh `tools/list` post-rollout. | Host catalog/connection refresh verified. |
| T52 | Cancel notification targets RPC ID on wrong connection. | Registry/identity check blocks cross-wiring. |
| T53 | Liveness probe depends on flaky backend. | Prevents restart storm; clear readiness/liveness split. |
| T54 | Load test checks only warm path; cold start lags. | Separate cold-startup metric/test added. |
| T55 | Rollback during active dual-write migration. | Transaction consistency and compatibility verified. |
| T56 | CI tests only newest Client + newest Server. | Matrix gate flags missing older-consumer coverage. |

## 26. Lab: Releasing Orders MCP v1.8 with a Safe Escape Hatch

**Hypothetical context:** Spring AI `ChatClient` uses `ToolCallbackProvider` to call the Orders MCP Server. Host A and Host B currently run Server v1.7. Server v1.8 adds a new output field, optimizes backend queries, and alters Streamable HTTP session settings. Tools:

```text
orders_get_status(orderId: string)         # read
orders_prepare_cancellation(orderId)       # read-only / preflight
orders_cancel_order(orderId, reason)        # write, requires approval
orders_get_operation_status(operationId)   # read status / reconcile
```

### 26.1. Exercise Steps

**Step 1 — Inventory:** list supported Clients: Host A/Host B versions, transports, auth, tool names, output parsers, environments, and upgrade paths.

**Step 2 — Pin artifacts:** create a release manifest listing stable v1.7 digest, v1.8 RC digest, Spring AI/MCP SDK/JDK versions, and config revisions.

**Step 3 — Baseline:** run `initialize`, `tools/list`, and `tools/call` on v1.7 for both Host A and Host B. Save fixtures, statuses, and error behaviors.

**Step 4 — Contract diff:** compare v1.8 tool input/output schemas, descriptions, `isError`, structured content, optional fields, and authorization rules.

**Step 5 — Consumer-driven tests:** replay legacy `orderId=OD-104` against v1.8. If v1.8 demands a different field, catch it and implement compatibility/migration.

**Step 6 — Protocol:** use real Host A/B MCP SDK Clients to verify `initialize` and capabilities—never hardcode verdicts from version strings.

**Step 7 — Security:** test missing, wrong-audience, and missing-scope tokens, cross-tenant IDs, and unapproved `orders_cancel_order`; confirm zero writes execute.

**Step 8 — STDIO (if used by a Client):** spawn the new JAR with exact command/args/env/JDK; verify clean JSON-RPC `stdout` and timeout cleanup.

**Step 9 — HTTP:** deploy to staging behind ingress; verify TLS, headers, session routing, proxy streaming, and MCP outcomes—not just health checks.

**Step 10 — Multi-version:** test `Client old + Server new` and `Client new + Server old`; document which pairs must survive the rollback window.

**Step 11 — Backend data migration:** if v1.8 alters status schemas, apply expand–migrate–contract and prove v1.7 still reads/writes post-expand/backfill.

**Step 12 — Side effects:** simulate `orders_cancel_order` committing then dropping its response. Confirm zero blind retries and reconcile via `operationId`.

**Step 13 — Failure injection:** inject HTTP 503, tool errors, Client timeouts, Pod restarts/session drops, proxy buffering, and broken STDIO pipes.

**Step 14 — Rollback drill:** revert traffic/JAR to v1.7 in staging while sessions and jobs are active, restoring exact stable digests.

**Step 15 — SLO gate:** evaluate error rates, p95 latency, auth regressions, duplicate writes, and job states to issue `PASS`/`FAIL` per agreed thresholds.

**Step 16 — Canary:** once all gates pass, roll out canary by cohort/session and monitor. Give every traffic step clear abort criteria.

**Step 17 — Post-check:** after simulated rollback or full rollout, re-run MCP contract + security smoke tests and reconcile all `UNKNOWN` operations.

**Step 18 — Release report:** compile an evidence packet covering tested artifacts, matrix verdicts, gaps, regression metrics, drill results, approvers, and rollback eligibility window.

### 26.2. Illustrative Release Gate Report

```text
Release: orders-mcp v1.8.0-rc.2
Base:    v1.7.4

Protocol negotiation:       PASS (for supported Client matrix)
Tools contract:             PASS
Resources/Prompts:          NOT_APPLICABLE (Clients do not use them)
STDIO smoke:               PASS (for STDIO artifact)
HTTP staging:              PASS
Auth/tenant isolation:     PASS
Stateful session strategy: PASS
Backend schema rollback:   PASS
Idempotency/reconciliation:PASS
Canary SLO:                NOT_RUN (pre-production gate only)
Rollback drill:            PASS

Decision: READY_FOR_CANARY
```

**This is a report format template**, not real product test data. Write `PASS` only with matching artifacts, logs/traces, and test evidence. Never mark `PASS` without executing an actual rollback drill.

### 26.3. Grading Rubric

| Criterion | Passing Evidence |
| --- | --- |
| **Consumer matrix** | Explicitly covers `Client old/new × Server old/new × transport`. |
| **Protocol** | Negotiates `initialize`/capabilities via real SDKs. |
| **Contract** | Fixtures check tool schemas, semantics, and outputs. |
| **Security** | Auth, scopes, tenants, and approvals remain strictly enforced. |
| **Transport** | STDIO clean `stdout`/process lifecycle; HTTP proxy/session tests pass. |
| **Data** | Old Server works against post-migration data during rollback window. |
| **Side effects** | Idempotency/operation ledger present; `UNKNOWN` reconciled. |
| **Canary** | SLO thresholds, sample sizes, and session-aware routing defined. |
| **Rollback** | Step-by-step owners, triggers, and post-checks clear. |
| **Reproducibility** | Immutable artifacts/configs pinned—never relies on `latest`. |
| **Observability** | Logs/metrics/traces redacted and errors properly categorized. |
| **Release decision** | `PASS`/`FAIL`/`NOT_APPLICABLE` backed by hard evidence. |

## 27. Self-Check Questions

**1. Does "build succeeded" prove an old Host can use the new Server?**

No. Builds verify only compilation and unit tests. You need a Client–Server compatibility matrix, MCP handshakes, tool contracts, transport, auth, and runtime integration tests.

**2. Why test `Client new + Server old` too?**

If you roll out a new Client and the new Server fails, rolling back the Server forces the new Client to talk to the old Server. Without support for that pairing, you must roll back Clients or change routing.

**3. Can compatibility be judged solely by `serverInfo.version`?**

No. That is application metadata. Verify protocol version/capability negotiation and live behavior.

**4. What can adding a `required` parameter in JSON Schema break?**

Older Clients do not know to send the new field, causing `tools/call` rejections. Add optional/default parameters first or establish a migration contract.

**5. Is adding a new output field always backward compatible?**

Not necessarily. Strict Client parsers, typed DTOs, or schemas may reject unknown fields; test real consumers.

**6. Is changing a tool from "check if cancelable" to "cancel immediately" safe if the name stays the same?**

No. That is a major semantic/side-effect break requiring authorization/approval review and a breaking-change plan.

**7. Can a legacy SSE endpoint switch to Streamable HTTP without testing?**

No. The two transports are not unconditionally equivalent; Client and Server must share protocol, endpoint, and lifecycle support.

**8. If readiness returns HTTP 200, can you skip MCP smoke tests after a rollback?**

No. Health checks do not prove `initialize`, `tools/list`, `tools/call`, and auth work.

**9. Why can swapping replicas in a rolling update break MCP sessions?**

Stateful Servers may keep sessions in replica A's RAM; replica B lacks that state. You need tested sticky routing, shared state, stateless mode, or clean reconnection.

**10. Can HTTP 200 be treated as tool success even when `isError=true`?**

No. Transport succeeded while the tool returned a business error; keep HTTP, JSON-RPC, and `CallToolResult` distinct.

**11. Does rolling back an image undo sent emails, refunds, or created orders?**

No. Binary rollbacks never reverse side effects; use business operation ledgers, idempotency, and reconciliation.

**12. Does `mcpRpcRequestId` replace `idempotencyKey`?**

No. JSON-RPC IDs pair requests and responses on one connection; they do not represent durable business transactions across retries or reconnects.

**13. If the new Server renamed a DB column so the old Server fails to read it, is binary rollback still safe?**

No. You need schema compatibility, expand–migrate–contract, or a pre-drilled data recovery plan.

**14. Why isn't restoring a DB backup the default rollback action?**

It can wipe out valid transactions committed after the backup, lose data, or break other services. Data recovery requires deliberate decisions and evidence.

**15. If a canary fails with an authorization bypass, should you wait for 200 requests before rolling back?**

No. Critical security failures trigger immediate abort per policy regardless of statistical sample size.

**16. Why can per-request canary splitting be dangerous for stateful HTTP Servers?**

A single session can bounce between two replicas/versions with unshared state. Route by session or verify compatibility explicitly.

**17. With STDIO, does rolling back mean overwriting the JAR actively used by the Host?**

No. Pin versioned artifacts, stop spawning the broken build, drain/close owned child processes, and spawn the vetted old build.

**18. If tests run only newest Client against newest Server, what gap remains?**

You fail to prove older Clients still work or that new Clients survive a Server rollback. Test an intentional consumer-version matrix.

**19. When the model answers accurately, does that prove the MCP tool is compatible?**

No. The model may answer from training data without calling tools. Inspect real MCP invocations and run deterministic contract assertions.

**20. A new release has a critical auth bug while the old build has a severe CVE—what should you do?**

Never roll back blindly. Isolate the tool/traffic, assess the threat model, and apply a mitigation or vetted roll-forward hotfix per incident/security owners.

**21. Are read-only output tests enough to prove rollback safety for write tools?**

No. Test idempotency, job lifecycles, `UNKNOWN` outcomes, data migrations, and side effects across rollbacks.

**22. After traffic returns to stable, when can the incident be closed?**

When MCP contract/authorization tests pass, SLOs stabilize, sessions/resources are clean, and all `UNKNOWN` side-effecting operations are reconciled per policy—not merely when Pods go ready.

## 28. Practical Pre-Release Checklist

Use this as an **operational checklist**, not an automated release certificate:

- [ ] Source revision, dependency versions, artifact digests, and configs pinned.
- [ ] Supported Client versions, Host owners, and transports inventoried.
- [ ] `initialize` / protocol capability negotiation run across critical combinations.
- [ ] `tools/list`, JSON Schemas, descriptions, and semantics compared.
- [ ] `resources`/`prompts` tested whenever used by consumers.
- [ ] `CallToolResult`, `isError`, JSON-RPC errors, and typed outputs tested.
- [ ] STDIO process, `stdout`/`stderr`, and cleanup verified on target runtimes.
- [ ] HTTP ingress, TLS, auth, streaming, and session strategy verified.
- [ ] Negative security cases and tenant/object-level authorization tested.
- [ ] Retries, cancellation, timeouts, and write-tool idempotency tested.
- [ ] Schema migrations tested for compatibility with the old Server during the rollback window.
- [ ] Rollback artifacts/configs stored with verified access permissions.
- [ ] HTTP drain/reconnect or STDIO stop/spawn rehearsed.
- [ ] Canary cohorts, SLOs, sample sizes, and abort triggers defined.
- [ ] Rollback steps documented for your actual deployment tooling.
- [ ] Logs, traces, and metrics verified free of secrets and PII.
- [ ] Release, incident, security, and data owners assigned.
- [ ] Evidence-backed `PASS`/`FAIL`/`NOT_APPLICABLE` report completed.
- [ ] Handling and post-checks for `UNKNOWN` jobs/operations defined.

---

**Remember:** Spring AI MCP compatibility testing is more than running `mvn test` or confirming HTTP 200. It requires a **matrix of old/new Clients × old/new Servers × transports**, verifying **`initialize` → capabilities → `tools/list`/`resources`/`prompts` → `tools/call` → errors/cancellation**, checking **schemas and business semantics**, auth/authorization, STDIO pipes, HTTP proxies/streaming/sessions, and backend data. Before any canary, have a **drilled rollback plan**, immutable artifacts, compatible schemas, drain/reconnect handling, SLO gates, and clear decision owners. **Code rollback is not transaction rollback:** committed write tools, active jobs, and `UNKNOWN` outcomes always require idempotency, source-of-truth state, and reconciliation. A release is truly ready only when **both moving forward and stepping back** are backed by test evidence.
