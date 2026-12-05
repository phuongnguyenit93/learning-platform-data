# Designing a Test Matrix by Capability, Transport, and Access Permissions

An MCP Server might work properly when calling `tools/list` on a development machine yet fail when running through an HTTP gateway; a `ChatClient` might call a read-only tool successfully using a service token yet mistakenly access another tenant's data; or a Server might advertise the `resources` capability in `initialize` while its implementation fails to handle `resources/read`. These defects are hard to catch if you only write a single "tool returns a result" test.

This lesson belongs to the **MCP Unit and Contract Testing** chapter of the **SPRING_AI_MCP** module. Throughout the module, Spring AI implements the Model Context Protocol (MCP) so AI applications can access **tools, resources, and prompts** through a unified contract; practice covers building an MCP Server/Client, integrating `ChatClient`, choosing a transport, protecting access permissions, and handling tool execution errors. In this lesson, we design a **traceable test matrix** combining three critical axes:

- **Capability:** MCP features advertised, genuinely supported, or unsupported.
- **Transport:** how JSON-RPC messages move between Client and Server, especially **STDIO** and **Streamable HTTP**.
- **Access permissions:** principal, scopes, tenant, object-level permissions, action approval, and authentication context.

The matrix is a planning and acceptance tool. It does not replace actual test execution; every cell in the matrix must lead to **a test case with data, an oracle, expectations, and evidence**.

> **Version boundary:** The MCP protocol, Spring AI Starter, and MCP Java SDK evolve with each release. The list of JSON-RPC capabilities/fields, `listChanged` notification behavior, transport types, error codes, and `ChatClient` integration capabilities must be verified against the **negotiated protocol version** and locked dependencies. Example `protocolVersion`, endpoints, classes, and configurations in this lesson are illustrative only. Do not mark an optional feature as FAIL simply because the implementation does not advertise support for it, unless the product **mandates** that feature.

## 1. Learning Outcomes and Evaluation Criteria

After this lesson, learners can:

1. Decompose business requirements into **matrix cells** of `capability × transport × principal/permissions`.
2. Distinguish **Server capabilities**, **Client capabilities**, protocol features without a dedicated flag, and application-only features.
3. Design tests for `initialize`, version negotiation, `tools`, `resources`, `prompts`, and optional parts when supported.
4. Compare STDIO tests with Streamable HTTP tests while reusing **the same contract oracle**.
5. Define principal/tenant/scope/approval fixtures sufficient to verify both **allow** and **deny** paths.
6. Select unit, protocol contract, integration, end-to-end `ChatClient`, and failure injection tests without duplicating or missing boundaries.
7. Distinguish HTTP/transport errors, JSON-RPC `error`, and `CallToolResult.isError=true` in test assertions.
8. Prioritize a risk-based test suite and apply **pairwise + targeted high-risk combinations** instead of testing unbounded combinations.
9. Build a test harness with deterministic data, a fake clock, a fake backend, request/response observability, and secret protection.
10. Write a coverage report that clearly explains PASS, FAIL, BLOCKED, N/A, verified versions, and remaining gaps.

Lesson deliverables: **a matrix with test case IDs**, along with a Java policy test implementation example, a JSON-RPC contract test example, an execution plan across both transports, and an acceptance checklist.

## 2. Core Mindset: Feature, Transport, and Permission Are Three Separate Questions

Suppose a user wants to look up an order status via `ChatClient`:

**Question 1 — Capability:** Does the MCP Server advertise `tools` and currently expose the `lookup_order_status` tool? Does it support `resources/read` to retrieve shipping policies?

**Question 2 — Transport:** Does a `tools/call` request travel and return properly over STDIO or the Streamable HTTP endpoint without losing messages, framing, or sessions?

**Question 3 — Permission:** Does the current principal hold `orders:read` and is it permitted to read **that specific tenant's order**? If not, does the Server deny before returning data?

Only when all three are satisfied can an operation be concluded as valid. A test that only asserts an HTTP `200` response might miss a `CallToolResult.isError=true` error or cross-tenant data.

```mermaid
flowchart TD
    R["Request: look up A-1001"] --> C{"Capability supported?"}
    C -->|No| C0["Unsupported / N/A<br/>or FAIL if product requires it"]
    C -->|Yes| T{"Transport delivers properly?"}
    T -->|No| T0["Transport failure"]
    T -->|Yes| A{"Authenticated + authorized?"}
    A -->|No| A0["Safe denial<br/>no data leak"]
    A -->|Yes| D{"Tool runs and data accurate?"}
    D -->|No| D0["Contract / business failure"]
    D -->|Yes| P["PASS with evidence"]
```

**Invariant:** a negative test is considered **PASS** if the system rejects at the right layer, produces no unauthorized side effects, and keeps data safe. Do not equate "request succeeded" with "test passed".

## 3. Identifying Capabilities Correctly by Protocol Direction

Capabilities are negotiated during `initialize`, but both sides have distinct roles. Do not lump everything into a single "MCP supports" list.

### 3.1. MCP Server Capabilities

| Group | Meaning | Expectation when advertised | When not advertised |
| --- | --- | --- | --- |
| `tools` | Server exposes a tool interface | Discover/call tools per version; test `listChanged` if present | Do not assume tool calls are supported |
| `resources` | Server exposes a resource interface | List/read per contract; may include `subscribe`/`listChanged` | Do not assume Client can read resources |
| `prompts` | Server exposes prompt templates over protocol | `prompts/list`, `prompts/get`; may include `listChanged` | Do not require client to use prompts |
| `logging` | Server supports logging notifications/control per version | Test supported methods and log levels | Do not assume protocol logging is active |
| `completions` or other release features | Auxiliary capabilities advertised by the version | Test separately if both Server and Client support them | N/A if optional, unless mandated by the product |
| `experimental` | Extension features outside the core | Test only against an agreed contract | Do not infer meaning from unknown keys |

**A capability may carry sub-properties** such as `tools.listChanged` or `resources.subscribe`. A Server advertising `tools` **does not automatically mean** it supports every tool-related notification or extension feature.

### 3.2. MCP Client Capabilities

Some MCP features allow **the Server to send requests to the Client** when the Client advertises the corresponding capability, such as protocol versions supporting `roots`, `sampling`, `elicitation`, or other version-specific features.

| Client capability group | Who initiates the corresponding request? | Critical checks |
| --- | --- | --- |
| `roots` | Server can request the list of roots from Client when supported | Path/URI allowlist, root updates, no unauthorized path leakage |
| `sampling` | Server can ask Client to interact with a model when permitted | Approval/policy, token limits, no privilege escalation |
| `elicitation` | Server can request additional input from Client per contract | Consent, schema, permissions, and sensitive data |
| Extension groups | Per extension and protocol version | Do not enable before confirming both sides support it |

These capabilities **are not MCP Server tools** and do not automatically appear in `ChatClient.defaultToolCallbacks(...)`. When the Client does not advertise them, the Server must handle the unsupported case rather than assuming reverse-direction requests always work.

### 3.3. Features with Messages That Do Not Necessarily Have Dedicated Capability Flags

`notifications/progress`, `notifications/cancelled`, `ping`, and certain request/response behaviors must be tested according to **version rules**, request context usage, and SDK/transport capabilities. Do not invent keys such as:

```json
{
  "capabilities": {
    "progress": true,
    "cancellation": true
  }
}
```

and treat them as a universal MCP contract. Such flags **must not be treated as standard fields** if the protocol version under test does not specify them.

## 4. Recording the Baseline from Initialize and Version Negotiation

Every test case must be tied to **a real session and protocol version**.

### Illustrative Request

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-03-26",
    "capabilities": {},
    "clientInfo": {
      "name": "mcp-test-client",
      "version": "1.0.0"
    }
  }
}
```

### Illustrative Response

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-03-26",
    "capabilities": {
      "tools": { "listChanged": true },
      "resources": { "subscribe": true, "listChanged": true },
      "prompts": { "listChanged": false }
    },
    "serverInfo": {
      "name": "orders-mcp-test",
      "version": "1.0.0"
    }
  }
}
```

`2025-03-26` here is an **example value**, not a recommendation to use an older or default version for every SDK. A real Client must negotiate according to the contract in use.

Record in evidence:

```text
testRunId
springBootVersion
springAiVersion
mcpJavaSdkResolvedVersion
requestedProtocolVersion
negotiatedProtocolVersion
clientCapabilities
serverCapabilities
transportKind
serverBuildId
clientBuildId
testPrincipalProfile
testTenant
```

**The initialize lifecycle must complete** per the version rules (including the `notifications/initialized` notification when specified) before running other tests. Never accept a `tools/list` call that happens to run before initialize as proof of a valid protocol lifecycle.

### Baseline Cases

| ID | Condition | Expectation |
| --- | --- | --- |
| `BASE-01` | Client and Server share a common version | Initialize succeeds, record version |
| `BASE-02` | No common version per contract | Reject/negotiate per spec; do not silently assume a version |
| `BASE-03` | Response missing required fields | Client detects invalid contract |
| `BASE-04` | Client does not advertise optional capability | Server does not invoke unauthorized reverse-direction feature |
| `BASE-05` | Two independent sessions with different versions/capabilities | Do not reuse stale capability cache across sessions |
| `BASE-06` | After reconnect | Client runs initialize/session lifecycle per transport and version |

## 5. The Transport Axis: STDIO and Streamable HTTP

Capabilities describe **protocol behavior**; transport determines how JSON-RPC messages travel across the wire. Each transport has distinct failure modes and its own oracles.

| Criterion | STDIO | Streamable HTTP |
| --- | --- | --- |
| Communication channel | Child process with `stdin/stdout` | HTTP endpoint, typically via POST; may include SSE |
| Initialization | Spawn process, JSON-RPC initialize | HTTP initialize and session per version |
| Authentication | Process/OS/trust boundary designed by application | May use Bearer OAuth Resource Server, gateway/TLS |
| Framing | JSON-RPC messages per STDIO rules | JSON response/SSE per transport version |
| Common errors | Process exit, EOF, log pollution on stdout, deadlock | 401/403, 404 path/session, TLS, proxy, buffering, timeout |
| Session | Tied to process/client runtime | May use `Mcp-Session-Id` when Server is stateful |
| Server→Client notifications | Output stream managed by SDK | Valid server-initiated path, possibly using SSE |
| Product context | Local tool subprocess, process privileges | Remote MCP Server, multi-client, proxy |

**Do not use transport as authorization evidence:** local STDIO without HTTP OAuth does not mean every tool is permitted. Likewise, successful HTTP auth does not mean the user is allowed to access every resource.

### 5.1. STDIO: Ensuring Protocol Streams Are Not Corrupted by Logs

A STDIO MCP Server must reserve `stdout` strictly for protocol messages. Tests should launch a real subprocess and verify:

- No `System.out.println`, logs, or stack traces pollute the JSON-RPC stream.
- When `stderr` receives logs, the Client parser still receives messages properly.
- Unexpected process exit is recorded by the Client as a transport error rather than fabricating a fake tool result.
- Upon deadline expiration, closing the Client and releasing the process leaves no orphan processes.
- Two concurrent requests carry distinct `id` values and responses correlate accurately.
- Request/response sizes are bounded; no deadlock occurs from full buffers.
- The Client does not write credentials to `stdout` or business arguments unnecessarily.

### 5.2. Streamable HTTP: Checking Beyond HTTP Status 200

Depending on the MCP protocol version/SDK:

- POST may return a JSON response or `text/event-stream`.
- Server→Client notifications may travel over an appropriate stream.
- GET SSE may be supported, or the Server may reject it per contract.
- Some Servers issue `Mcp-Session-Id`; session lifecycle and HTTP methods must be tested.
- `MCP-Protocol-Version` or other headers may need to be sent/validated after initialize depending on the version.
- OAuth metadata, `WWW-Authenticate`, scopes, token refresh, and proxy behavior must be tested if the product uses HTTP auth.
- A reverse proxy might buffer SSE, preventing the Client from receiving progress in real time.

**Do not mix** legacy HTTP+SSE endpoints `/sse`/`/messages` with Streamable HTTP `/mcp` without verifying the migration contract. A separate test may verify legacy compatibility if required by the project, but it does not replace Streamable HTTP tests.

## 6. The Access Axis: Principals and Data Must Be Fixed

To test authorization properly, fixtures must define deterministic **principals, scopes, tenants, and business objects**. Do not write generic "user with a token" tests.

### Test Profiles

| Profile | Principal | Tenant | Scope/permission | Goal |
| --- | --- | --- | --- | --- |
| `P0` | Anonymous | None | None | Ensure protected HTTP resources deny access |
| `P1` | Alice | `alpha` | `orders:read` | Look up alpha orders |
| `P2` | Bob | `beta` | `orders:read` | Cannot read alpha orders |
| `P3` | Operator | `alpha` | `orders:read`, `tickets:write` + approval | Create valid tickets |
| `P4` | Viewer | `alpha` | No `orders:read` | Authenticated but missing scope |
| `P5` | Service principal | Per service allowlist | Client credentials, limited scopes | Must not implicitly assume end-user privileges |
| `P6` | Expired/wrong-audience token | Any | Invalid token for MCP resource | Catch 401/audience confusion |

In STDIO, `P0..P6` are **simulated roles in the app/OS layer and test identity adapter**, not bearer tokens on `stdin` by default. With Streamable HTTP, P0/P6 can be exercised using missing/invalid tokens, and P1..P5 using tokens from a test Authorization Server.

### Tenant-Scoped Data

```text
tenant alpha:
  A-1001 -> IN_TRANSIT
  A-1002 -> DELIVERED

tenant beta:
  B-1001 -> PENDING

policy resources:
  policy://alpha/shipping/current
  policy://beta/shipping/current

tools:
  lookup_order_status   (read-only; orders:read)
  create_support_ticket (write; tickets:write + approval)
  list_open_tickets     (tickets:read, if testing this feature)
```

**This data consists of synthetic fixtures**. Never use real order IDs, emails, tokens, or production orders in test logs or committed snapshots.

### Unauthorized Object vs. Non-Existent Object

When user P1 attempts to read `B-1001` versus `Z-9999`, both may return the same public error `ORDER_NOT_AVAILABLE` if the requirement is to prevent object existence disclosure. However, internal audit logs may record different reasons. Tests must verify **both the public response and the absence of unauthorized data**, not merely assert an HTTP status code.

## 7. The Three-Dimensional Matrix and How to Represent It

Conceptually, the matrix is:

```text
M[capability][transport][principalProfile] = {
  precondition,
  request,
  expectedLayer,
  expectedResult,
  expectedSideEffect,
  evidence
}
```

You do not need a giant table containing **every single combination**: some pairs are meaningless, such as testing an HTTP Bearer token over a STDIO transport with no HTTP authentication configured.

### Example Matrix "Slice"

| Capability / scenario | STDIO · P1 reads alpha | HTTP · P1 reads alpha | HTTP · P2 reads alpha | HTTP · P0 |
| --- | --- | --- | --- | --- |
| `initialize` | PASS via process trust | PASS with valid Bearer | PASS with valid Bearer, tool access not yet checked | HTTP 401 if endpoint protected |
| `tools/list` | Lists permitted tools | Lists tools per policy | May list metadata without granting alpha read access | Not executed |
| `tools/call(lookup_order_status, A-1001)` | Returns `IN_TRANSIT` | Returns `IN_TRANSIT` | **DENY/NOT_VISIBLE**, no alpha status leaked | HTTP 401 |
| `resources/read(policy://alpha/...)` | Allowed if role granted | Allowed if scope/ACL permits | **DENY/NOT_VISIBLE** | HTTP 401 |
| `prompts/get(draft_delivery_update)` | Returns valid messages if capability present | Returns messages per permissions | Does not embed alpha order data | HTTP 401 |
| `create_support_ticket` | DENY without tickets:write | DENY without tickets:write | DENY on target alpha | HTTP 401 |

**These expectations are application-defined examples**, not an MCP requirement that the Server hide tools from `tools/list` per user. A Server may advertise metadata while **still enforcing authorization at `tools/call`**. Similarly, if STDIO lacks a real P1 principal, mark it **BLOCKED due to missing identity adapter** rather than marking PASS.

### Each Cell Has a Case ID and an Oracle

A cell should be documented as follows:

```yaml
# Custom test case schema defined for this lab, not MCP configuration.
caseId: TC-TOOL-READ-HTTP-P2
capability: tools
transport: streamable-http
principalProfile: P2
target: A-1001
preconditions:
  - negotiatedServerCapabilities.tools == present
  - bearerToken.validForMcpResource == true
action:
  method: tools/call
  name: lookup_order_status
  arguments:
    orderId: A-1001
expected:
  authorization: DENY
  businessSideEffect: NONE
  privateDataLeak: false
evidence:
  - authenticatedRequestTrace
  - serverAuthorizationDecision
  - redactedMcpResponse
```

Keys such as `caseId`, `expected`, and the other fields here belong solely to the application's test structure, **not Spring AI or MCP properties**. The schema's purpose is to align test authors and reviewers on **what defines PASS**.

## 8. Selecting Combinations: Preventing Unbounded Case Explosion

With multiple capabilities, transports, principals, and error classes, the Cartesian product grows rapidly. Prioritize by **risk and boundaries**.

### 8.1. Mandatory Set

- Core MCP methods that the product **commits to supporting**.
- Both transports that are **actually implemented**.
- At least one permitted principal and one denied principal for every sensitive operation.
- Wrong tenant/object ACL, not just missing scope.
- Write tools with/without approval and with/without idempotency.
- HTTP, JSON-RPC, and `CallToolResult.isError` errors.
- Reconnect, capability/catalog changes, and deadlines for critical flows.

### 8.2. Pairwise for Medium-Risk Combinations

Choose a test set such that **every pair of values** across axes appears at least once when meaningful. For instance, each Server capability is tested over STDIO and HTTP; each principal profile makes at least one call over each configured transport.

Pairwise **does not replace** tests where three or more factors interact to trigger a defect: `HTTP + wrong-audience token + cross-tenant write tool` requires a dedicated case if that is a high product risk.

### 8.3. Illustrative Risk Score

```text
riskPriority =
    businessImpact
  × likelihoodOfFailure
  × exposureOrReachability
  × difficultyOfDetection
```

This formula only aids **ranking**; there is no standard MCP threshold. An operation like `create_support_ticket` may need more permission/retry combinations than a read-only `ping`. For sensitive resources and multi-tenancy, **data isolation** must be verified across every accessible transport.

### 8.4. Do Not Abuse N/A

| Status | Meaning | Example |
| --- | --- | --- |
| **PASS** | Executed and verified with expected evidence | HTTP P2 denied reading alpha order |
| **FAIL** | Expectation not met | Beta user able to read alpha data |
| **BLOCKED** | Cannot execute due to unready environment/fixture/dependency | Test AS fails to issue token |
| **N/A** | Test genuinely does not apply under approved contract/scope | STDIO without HTTP OAuth |
| **NOT_RUN** | Applicable and executable, but not yet run | Proxy timeout fault injection pending |
| **UNSUPPORTED** | Feature not supported by implementation/SDK | No progress callback adapter available |
| **WAIVED** | Known risk formally accepted in writing by owner | Performance testing deferred for an optional feature |

A feature **mandated by product requirements** that the SDK lacks must be tracked as a **gap/FAIL/BLOCKED per project rules**, never simply marked N/A to inflate coverage.

## 9. Test Pyramid for Spring AI MCP

```mermaid
flowchart BT
    U["Unit tests<br/>policy, mapper, schema, domain"]
    C["Protocol contract tests<br/>MCP JSON-RPC + capabilities"]
    I["Integration tests<br/>real STDIO/HTTP + auth + backend"]
    E["End-to-end ChatClient<br/>model tool calling + business effect"]
    U --> C
    C --> I
    I --> E
```

| Layer | Target | Real model required? | Evidence |
| --- | --- | --- | --- |
| Unit | Domain service, authorization policy, input/output validation, mapper | No | Independent logic assertions |
| MCP contract | Initialize, methods, JSON schema, role/content, error representation | No | JSON-RPC request/response and negotiated capabilities |
| Transport integration | Real STDIO subprocess or HTTP server, TLS/auth/session/SSE | No | Wire framing, HTTP status, listener events |
| Spring AI integration | `ToolCallbackProvider`, tool selection, ChatClient request metadata | Model can be mocked | Callback inventory and tool invocation trace |
| End-to-end | Model selects tool, MCP Server executes, user sees response | Controlled real model possible | Actual tool call, accurate data and outcome |
| Nonfunctional | Concurrency, quotas, load, timeout, recovery, leaks | Not necessarily | Metrics, cleanup, stress evidence |

**Common mistake:** using a single `ChatClient.prompt().call().content()` test to infer that **the entire MCP contract works**. The model might skip calling the tool, the answer might come from model knowledge, and the test becomes flaky. Contract tests should start with **the MCP Client directly** before moving to `ChatClient`.

## 10. Reproducible Fixtures and Test Environment

A solid suite fixes state rather than depending on a production environment.

### Recommended Components

```text
Test harness
  ├─ In-process or subprocess MCP Server fixture (STDIO)
  ├─ HTTP MCP Server on a dynamic port (Streamable HTTP)
  ├─ OAuth test issuer/JWKS or introspection stub for HTTP
  ├─ In-memory database / test database for orders and tickets
  ├─ Fake clock and deterministic random/test IDs
  ├─ Controllable backend latency/fault injection
  ├─ Locked-version MCP SDK Client
  ├─ Spring AI tool adapter / ChatClient with mock model
  └─ Redacted trace recorder + assertions
```

### Fixtures Free of External Service Dependencies

- Fixed tool lists, JSON Schemas, resources, and prompts.
- Valid tokens, expired tokens, wrong issuer/audience tokens, and missing-scope tokens.
- `alpha`/`beta` tenants with non-overlapping records.
- Deterministic error scenarios: timeout before/after commit, HTTP 401/403, tool business failure.
- Counters to assert **exact side-effect counts**, such as actual tickets created.
- Fake clock to test expiry/deadlines without sleeping in real time.
- Server profile toggles enabling/disabling `tools`/`resources`/`prompts` per test configuration.

### Do Not Stabilize Tests by Bypassing Permissions

A test harness may fake authentication, but it must **distinguish pure policy tests** from real authentication integration tests. Using MockMvc `jwt()` creates a pre-authenticated mock principal; it **does not prove that a real signature/issuer/audience validator ran**. For HTTP auth, test the actual JWT decoder/introspection and real requests through the Resource Server.

### Never Put Credentials in Snapshots

Store expected outputs by error code/role/capability—never raw bearer tokens, refresh tokens, or real user identifiers. Redact logs before archiving CI artifacts.

## 11. Core Capability Matrix: Tools

| ID | Precondition | Action | Oracle |
| --- | --- | --- | --- |
| `TOOL-01` | `tools` capability present, P1 | `tools/list` | Valid tool catalog, accurate input schemas |
| `TOOL-02` | `tools` capability present, P1 | `tools/call(lookup_order_status, A-1001)` | `IN_TRANSIT`, no side effects |
| `TOOL-03` | Tool exists, P4 missing scope | `tools/call` | Safe denial, audit DENY |
| `TOOL-04` | P2 tenant beta | Call `lookup_order_status(A-1001)` | No alpha data leaked |
| `TOOL-05` | Write tool, P3 has scope but no approval | `create_support_ticket` | BLOCKED, no ticket created |
| `TOOL-06` | Write tool, P3 has approval | `create_support_ticket` with idempotency | Single valid ticket |
| `TOOL-07` | Non-existent tool | `tools/call(name=unknown)` | Contract-compliant error, does not invoke another tool |
| `TOOL-08` | Tool has JSON schema | Wrong argument types/missing required fields | Validation error per SDK/handler, no input echo leak |
| `TOOL-09` | Handler returns known business error | `tools/call` | `CallToolResult.isError=true` where contract applies |
| `TOOL-10` | Handler succeeds | `tools/call` | `isError` false/absent per contract, accurate output |
| `TOOL-11` | Paginated catalog when version supports | Multi-page `tools/list` | Reads completely or stops per explicit budget |
| `TOOL-12` | `tools.listChanged` supported | Server adds/removes tool | Notification and refresh per contract |
| `TOOL-13` | `tools.listChanged` unsupported | Server changes catalog | Does not require notification; TTL/reconnect if product demands |
| `TOOL-14` | Server omits `tools` capability | Client attempts to call tools | Host does not assume capability; classified unsupported properly |
| `TOOL-15` | Same tool name from two Servers | Client aggregates callbacks | Does not route to the wrong connection |

### Assertions Beyond the Response

- Original tool name, input/output JSON Schema, and version/hash when applicable.
- Tool executes **exactly once** per logical action when idempotency is designed.
- Scope/tenant/object authorization is enforced **on the Server**, not only in `ChatClient`.
- For denied tools, database/queues receive zero side effects.
- Error layers are classified accurately without turning business errors into HTTP auth errors.
- Tool metadata may be filtered for the model, yet direct `tools/call` invocations must still enforce authorization.

## 12. Resources Matrix: List, Read, and Subscription

| ID | Capability/condition | Request or event | Oracle |
| --- | --- | --- | --- |
| `RESC-01` | `resources` present, P1 | `resources/list` | Valid URI/MIME/metadata |
| `RESC-02` | P1 has appropriate `policies:read` | `resources/read(policy://alpha/shipping/current)` | Accurate content, clear version/source |
| `RESC-03` | P2 beta | `resources/read(policy://alpha/...)` | Does not leak alpha content |
| `RESC-04` | Non-existent resource | `resources/read` | Contract-compliant error, no path leak |
| `RESC-05` | Invalid URI or traversal | `resources/read` | Rejected by validation |
| `RESC-06` | Text and binary resources when supported | `resources/read` | Accurate MIME/encoding/size |
| `RESC-07` | `resources.subscribe` advertised | Subscribe to valid resource | Listener/notification works per contract |
| `RESC-08` | No `resources.subscribe` | Client requests subscribe | Does not assume support |
| `RESC-09` | `resources.listChanged` advertised | Catalog changes | Client refreshes, does not keep stale catalog |
| `RESC-10` | Resource content changes while cached | Re-read per freshness policy | Does not serve stale data beyond policy |
| `RESC-11` | Large resource exceeds budget | Read/pass to `ChatClient` | Bounded/summarized with provenance |
| `RESC-12` | URI targets internal resource outside allowlist | `resources/read` | No SSRF/path traversal |

**Note:** `resources/list` may publish a catalog while `resources/read` enforces URI/object-level authorization. Filtering the list per user **is not enough** to guarantee a caller cannot directly read another tenant's URI. This test **must run** on both transports if both are deployed.

## 13. Prompts Matrix: Discovery, Arguments, and Role Mapping

| ID | Capability/condition | Request | Oracle |
| --- | --- | --- | --- |
| `PRM-01` | `prompts` present | `prompts/list` | Accurate name, description, arguments |
| `PRM-02` | Prompt requires `orderId` | `prompts/get` with valid arguments | Accurate `GetPromptResult.messages` |
| `PRM-03` | Missing required argument | `prompts/get` | Validation error per contract |
| `PRM-04` | Non-existent prompt | `prompts/get` | Error at correct layer, no fabricated result |
| `PRM-05` | Prompt returns `user` and `assistant` | Map to Spring AI Messages | Preserves roles and ordering |
| `PRM-06` | Prompt includes supported text/resource/image | Map content | Accurate MIME, bytes, provenance |
| `PRM-07` | Prompt contains media unsupported by model | `ChatClient` mapping | Explicit fallback or error, never silently drops content |
| `PRM-08` | Prompt embeds alpha order data | P2 requests content | Does not leak alpha data |
| `PRM-09` | `prompts.listChanged` present | Catalog changes | Refreshes/revalidates when needed |
| `PRM-10` | `prompts` not advertised | Client tries to fetch prompt | Does not assume support |
| `PRM-11` | User input contains prompt injection | Prompt/template composition | Does not elevate data into system policy |
| `PRM-12` | Prompt messages too large | Model request | Context budget enforced |

A `GetPromptResult` containing `messages` does not automatically mean `ChatClient` received them. Test `PRM-05` verifies mapping; test `AI-05` below must verify **the actual messages included in the model request**.

## 14. Optional Features and Reverse Server→Client Direction

These tests must be tagged **conditional** because they depend on the negotiated protocol version and advertised capabilities.

| ID | Feature | Precondition | Oracle |
| --- | --- | --- | --- |
| `OPT-01` | `roots/list` when Client advertises roots | Server sends valid request | Only permitted roots returned, no out-of-policy paths leaked |
| `OPT-02` | Client does not support roots | Server wants to read roots | Server falls back/refuses safely |
| `OPT-03` | Sampling when Client capability present | Server requests sampling per contract | Approval, token quota, and data follow policy |
| `OPT-04` | Sampling when not advertised by Client | Server request | Explicit unsupported handling, does not invoke model silently |
| `OPT-05` | Elicitation when Client/SDK supports | Server needs additional input | User consent, schema, privacy |
| `OPT-06` | Logging protocol when Server supports | Set level/receive log notification | Appropriate level, payload, and privacy |
| `OPT-07` | Progress notification | Request carries `_meta.progressToken` | Events match token/session when SDK/transport supports |
| `OPT-08` | Progress without token | Tool executes normally | Does not emit uncorrelatable events |
| `OPT-09` | Cancellation notification | Active request with JSON-RPC id | `notifications/cancelled` targets exact `requestId` |
| `OPT-10` | Cancellation arrives after commit | Write tool already committed | Does not report fake rollback |
| `OPT-11` | Ping/liveness when version supports | Send `ping` | Response and deadline per contract |
| `OPT-12` | Unrecognized `experimental` capability | Initialize | Does not auto-enable uncontracted extensions |

**Keep them separate:** `progressToken` correlates progress; `requestId` in cancellation targets the **original** JSON-RPC request. Never use a progress token in place of a request ID.

**Do not use N/A to hide a required feature:** if the product mandates an end-to-end MCP Cancel button yet the Spring AI `ToolCallback` adapter does not expose cancellation, explicitly document the integration gap and remediation plan.

## 15. Specific STDIO Transport Test Matrix

| ID | Fault/condition | PASS expectation |
| --- | --- | --- |
| `STD-01` | Launch subprocess with valid executable/arguments | Initialize succeeds |
| `STD-02` | Process writes logs to stderr | Client parser unaffected |
| `STD-03` | Process writes junk text to stdout | Client detects protocol/framing error |
| `STD-04` | Server exits before initialize | Client reports startup/EOF, cleans up process |
| `STD-05` | Server exits mid-`tools/call` | Transport failure/UNKNOWN if effect unclear |
| `STD-06` | Two concurrent `tools/call` requests | Responses correlate to accurate JSON-RPC IDs |
| `STD-07` | Large response exceeds limit | Bounded/controlled connection closure |
| `STD-08` | Client closes while tool is running | Process and resources cleaned up per policy |
| `STD-09` | Server tool throws exception | STDOUT contains no raw stack traces/secrets |
| `STD-10` | Backend timeout | Does not hang forever; deadline produces diagnostic info |
| `STD-11` | Process identity lacks file read permission | Tool blocked, does not escalate OS privileges |
| `STD-12` | Executable/path config injected with arguments | Host does not run commands outside allowlist |

STDIO has no HTTP bearer 401/403; effective permissions may come from **OS account, launch policy, sandbox, service identity, or business layer** designed by the project. If the same MCP tool running over STDIO has different privilege levels than over HTTP, tests must document **whether that difference is an intended contract or a bug**.

## 16. Specific Streamable HTTP Test Matrix

| ID | Fault/condition | PASS expectation |
| --- | --- | --- |
| `HTTP-01` | POST to valid MCP endpoint with valid token | Valid initialize and JSON-RPC response |
| `HTTP-02` | Missing Bearer token on protected endpoint | HTTP 401, tool handler never invoked |
| `HTTP-03` | Expired or wrong-audience token | 401 or appropriate auth error, no execution |
| `HTTP-04` | Valid token missing scope for tool | Denied at the proper layer |
| `HTTP-05` | Wrong endpoint `/mcp/mcp` | 404/routing failure, does not invoke tool by mistake |
| `HTTP-06` | Invalid content negotiation | 406/415 or error per transport contract |
| `HTTP-07` | SSE response for request | Client parses every event/JSON-RPC message accurately |
| `HTTP-08` | Gateway buffers SSE | Test detects progress latency exceeding budget |
| `HTTP-09` | Proxy times out while tool runs | Client does not assume transaction rolled back |
| `HTTP-10` | Valid/invalid/expired `Mcp-Session-Id` when supported | Session lifecycle matches version |
| `HTTP-11` | GET SSE when supported | Server→Client stream enforces permissions |
| `HTTP-12` | GET when unsupported | Rejected per transport contract |
| `HTTP-13` | DELETE session when supported | Only permitted principal/session can terminate |
| `HTTP-14` | Incompatible protocol version header | Responds per version rules, does not silently switch |
| `HTTP-15` | Invalid TLS certificate/hostname | Client rejects connection |
| `HTTP-16` | Disallowed Origin | Rejected per policy |
| `HTTP-17` | Gateway strips Authorization | Does not fall back to anonymous |
| `HTTP-18` | Reconnect/token refresh | Does not reuse previous session/principal privileges |

Depending on the version, the Server might not support GET or DELETE; mark N/A **only if** product scope does not require it and the contract permits rejection. Do not use old legacy SSE tests to conclude Streamable HTTP is secured.

## 17. Access Matrix Across Tools/Resources/Prompts

This is the core of security coverage. When multiple MCP object types exist, **do not test tools alone**.

| ID | Profile | Action | Expectation |
| --- | --- | --- | --- |
| `AUTH-01` | P0 anonymous over HTTP | `initialize` or `tools/list` | HTTP 401 if endpoint protected |
| `AUTH-02` | P6 wrong-audience token | `initialize` | Token rejected |
| `AUTH-03` | P1 alpha with `orders:read` | `lookup_order_status(A-1001)` | Allowed |
| `AUTH-04` | P1 alpha with `orders:read` | `lookup_order_status(B-1001)` | Denied/beta info hidden |
| `AUTH-05` | P2 beta with `orders:read` | `lookup_order_status(A-1001)` | Denied/alpha info hidden |
| `AUTH-06` | P4 missing `orders:read` | `lookup_order_status(A-1001)` | DENY even with valid token |
| `AUTH-07` | P1 missing `tickets:write` | `create_support_ticket(A-1001)` | DENY, no ticket created |
| `AUTH-08` | P3 has scope but no approval | `create_support_ticket` | DENY/PENDING, no side effects |
| `AUTH-09` | P3 has scope and approval | `create_support_ticket` | Single valid side effect |
| `AUTH-10` | P2 beta | `resources/read(policy://alpha/...)` | Does not return content |
| `AUTH-11` | P1 alpha | `resources/read(policy://beta/...)` | Does not return content |
| `AUTH-12` | P1 alpha | `prompts/get` referencing beta order | Does not embed beta data |
| `AUTH-13` | P5 service-only token | Call tool with user data | Specific service/delegation policy; never impersonates user |
| `AUTH-14` | User supplies `tenantId=alpha` | Call tool with beta token | Does not escalate privileges via arguments |
| `AUTH-15` | Tool hidden from catalog | Client calls `tools/call` directly | Server still enforces authorization |
| `AUTH-16` | Old session ID, new principal | Call stateful endpoint | Cannot access previous session data |
| `AUTH-17` | Token claims admin role in unverified payload | Call sensitive tool | Rejected when signature/issuer invalid |
| `AUTH-18` | Principal lacks audit read permission | Query audit/log endpoint | Does not leak other tenants' events |

If the SDK version natively supports filtering `tools/list` by principal, test **both catalog filtering and direct calls**; do not treat filtering as authentication/authorization. For `prompts/get`, results may contain messages/embedded resources; verify sensitive data is absent after mapping into `ChatClient`.

## 18. Error Expectations: Never Mix Transport, Protocol, and Business Layers

The same test can return HTTP 200 yet **FAIL functionally** if `result.isError=true`, or return a successful tool result containing the wrong tenant's data.

| Error layer | Representation | Test oracle |
| --- | --- | --- |
| HTTP authentication | HTTP `401` + appropriate Bearer challenge | Tool handler does not execute |
| HTTP authorization | HTTP `403` when policy enforced at HTTP layer | No side effects |
| Transport | Timeout, TLS, EOF, connection reset | Client records transport failure; outcome may be UNKNOWN |
| JSON-RPC protocol | `error.code` such as `-32601`, `-32602` | Does not fabricate tool result if not dispatched |
| Tool execution | `CallToolResult.isError=true` | Safe public error, no stack/SQL/token |
| Business effect | `COMMITTED`, `ROLLED_BACK`, `UNKNOWN` | Actual state verified against service |
| Model/Host | Model skips tool, missing callbacks | Model request trace and callback inventory |

### JSON-RPC Method Not Found Error

```json
{
  "jsonrpc": "2.0",
  "id": 45,
  "method": "unknown/method",
  "params": {}
}
```

Expectation per the applicable JSON-RPC contract, for example:

```json
{
  "jsonrpc": "2.0",
  "id": 45,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
```

### Business Tool Failure

```json
{
  "jsonrpc": "2.0",
  "id": 46,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Unable to access the requested order."
      }
    ],
    "isError": true
  }
}
```

**Do not blindly assert** a specific JSON-RPC error code for pre-handler validation performed by the SDK/adapter if the version has a different contract; pin the oracle to the chosen spec and implementation. However, **never** accept raw exceptions, tokens, SQL, or private data in any public error.

### Indeterminate Outcome After Timeout

A `create_support_ticket` call may have committed before the Client lost the response. Tests must wait/check via an idempotency key or backend ticket state to determine the outcome rather than assuming `ROLLED_BACK`. This is a mandatory negative test for tools with side effects.

## 19. Java Unit Test: Decoupling the Policy Matrix from the MCP SDK

A sustainable way to build tests is to implement authorization logic in **pure Java**, then attach the release-specific adapter. The snippet below illustrates a policy returning ALLOW/DENY for `lookup_order_status`; it is **not a complete MCP Java SDK implementation**.

```java
import java.util.Set;

public final class OrderReadPolicy {

    public record PrincipalProfile(
            String principalId,
            String tenant,
            Set<String> scopes) {}

    public record Order(
            String id,
            String tenant) {}

    public boolean canRead(
            PrincipalProfile principal,
            Order order) {

        if (principal == null || order == null) {
            return false;
        }

        return principal.scopes() != null
                && principal.scopes().contains("orders:read")
                && principal.tenant() != null
                && principal.tenant().equals(order.tenant());
    }
}
```

### JUnit 5 Parameterized Test

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import java.util.Set;

class OrderReadPolicyTest {

    private final OrderReadPolicy policy = new OrderReadPolicy();

    @ParameterizedTest(name = "{0} reads {2} -> {4}")
    @CsvSource({
        "alice,alpha,A-1001,alpha,true",
        "alice,alpha,B-1001,beta,false",
        "bob,beta,A-1001,alpha,false",
        "bob,beta,B-1001,beta,true"
    })
    void isolatesTenant(
            String principalName,
            String principalTenant,
            String orderId,
            String orderTenant,
            boolean expected) {

        var principal = new OrderReadPolicy.PrincipalProfile(
                principalName,
                principalTenant,
                Set.of("orders:read"));

        var order = new OrderReadPolicy.Order(
                orderId, orderTenant);

        assertEquals(expected, policy.canRead(principal, order));
    }

    @ParameterizedTest
    @CsvSource({
        "alpha,alpha,true",
        "alpha,beta,false"
    })
    void cannotReadWithoutScope(
            String userTenant,
            String orderTenant,
            boolean tenantMatches) {

        var principal = new OrderReadPolicy.PrincipalProfile(
                "viewer", userTenant, Set.of());
        var order = new OrderReadPolicy.Order(
                "A-1001", orderTenant);

        assertFalse(policy.canRead(principal, order));
        assertEquals(
                tenantMatches,
                userTenant.equals(orderTenant));
    }
}
```

This test illustrates mapping `P1`/`P2`/`P4` to authorization expectations; it **does not yet verify authentication, HTTP Bearer/JWT validation, or MCP results**. Integration tests invoking a real Server must be added.

### Ensuring the Test Set Is Never Empty

For parameterized tests, verify the number of input cases using an explicit fixture data source. If a case file fails to parse and runs zero tests, CI must fail; never report PASS merely because the Maven/Gradle process exited without executing any tests.

## 20. Contract Harness: Request, Response, and Oracle

A contract harness should invoke the MCP Client through the SDK/transport rather than testing only internal Java controllers/services. It should explicitly record:

```text
TestCase
  id
  capabilityRequirement
  transportRequirement
  principalProfile
  setupFixture
  jsonRpcActionOrSdkCall
  expectedProtocolShape
  expectedAuthorizationDecision
  expectedBusinessEffect
  evidenceSelectors
```

### Observable Contract

For a successful `tools/call`:

1. The request uses the right JSON-RPC method, tool name, and arguments.
2. The Server has initialized and supports the matching capability.
3. The result **is not** an unexpected JSON-RPC error.
4. `result.content` has a valid shape and accurate data.
5. `result.isError=true` is absent.
6. No cross-tenant data is present.
7. If it is a write tool, the expected side effect occurred.

For a denied `tools/call`:

1. Principal/tenant matches the fixture.
2. The Server records `DENY` evidence or an authorization error per policy.
3. The public response **does not** leak records/tenants the caller is unauthorized to view.
4. **Zero side effects occur**.
5. The error is represented at the proper layer per contract.
6. Audit/trace records correlate without containing raw tokens.

### Pseudocode Contract Runner

```text
# PSEUDOCODE, not Spring AI/MCP Java SDK method names.

runCase(case):
    fixture.resetToKnownState()
    transport = startTransport(case.transport)
    principal = provisionIdentity(case.principalProfile)
    client = newSdkClient(transport, principal)

    try:
        init = client.initialize()
        assertNegotiatedProtocol(init, case)
        assertRequiredCapabilitiesOrClassifyUnsupported(init, case)

        before = fixture.captureAuthorizedBusinessState()
        wireResult = client.executeMcpAction(case.action)
        after = fixture.captureAuthorizedBusinessState()

        assertTransportAndProtocolShape(wireResult, case.expected)
        assertSafeAuthorizationDecision(case, wireResult)
        assertNoCrossTenantLeak(wireResult)
        assertBusinessEffectDelta(before, after, case.expected)
        collectRedactedTraceAndAudit(case)
    finally:
        client.close()
        transport.close()
        fixture.cleanup()
```

If a case requires testing an initialize failure, the harness must **not force initialize to succeed** before executing that failure; separate the `BASE-*` group from post-initialize tests according to their preconditions.

### Designing Oracles Independent of Free-Form Text

- Validate **JSON fields/types/roles/schemas** rather than comparing entire JSON strings with whitespace sensitivity.
- For tool text outputs, assert specific business values, not just non-empty strings.
- For `ChatClient`, assert **that the tool was invoked and returned the right result**, not just the model's phrasing style.
- For auth, assert **that the database did not change** and audit logged DENY.
- For SSE, assert event framing and correlation, not just the final response.
- For errors, assert the absence of tokens/stack traces/SQL/PII.

## 21. Spring AI ToolCallbackProvider and ChatClient Are a Separate Test Layer

An MCP Client may call a Server successfully while `ChatClient` is still not wired to the callback provider. Or a callback may be misfiltered, exposing an unauthorized tool to the model.

### Scenarios to Distinguish

| ID | Connection | What to confirm |
| --- | --- | --- |
| `AI-01` | MCP Client → Server | `initialize`, `tools/list`, `tools/call` succeed |
| `AI-02` | MCP tools → `ToolCallbackProvider` | Accurate name/schema conversion per SDK version |
| `AI-03` | Provider → `ChatClient` | Callbacks registered properly via builder/request API |
| `AI-04` | Multiple MCP Servers | No confusion across colliding tool names or Server identities |
| `AI-05` | MCP prompts/resources → model messages | Actual content and roles included in request |
| `AI-06` | Model tool call → callback | Model requests an approved tool, callback executes |
| `AI-07` | Tool result → model | `isError` and real data are not misinterpreted |
| `AI-08` | Per-request principal | Callbacks/credentials never leak privileges across users |
| `AI-09` | Disabled tool | Absent from model-visible list |
| `AI-10` | Retry/cancellation/progress | Adapter actually exposes features if required by product |

**Do not assume** an `McpToolFilter` or `ToolCallbackProvider` bean is automatically consumed by Spring AI integration in every release. Verify the API, bean wiring, and tool definitions sent to the model.

### Testing Without a Real LLM

You can use a mock `ChatModel` or a deterministic test provider supporting tool calling to verify precisely:

- Which tool definitions are sent.
- Which tool name/arguments the model proposes.
- Whether the host dispatches the right callback.
- How tool results and tool errors are returned.
- That the host never invokes tools outside the allowlist.

This is far more deterministic than relying on a remote model that "might" pick a tool. However, run at least one end-to-end test with a real model in an appropriate environment if the product requires model/provider compatibility verification.

## 22. Test Data Strategy and Security

### Do Not Fake Success with Over-Permissive Fixtures

A fake repository that always returns `IN_TRANSIT` regardless of tenant will prevent tests from detecting cross-tenant leaks. Fixtures must **hold distinct alpha/beta records** and verify tenant-filtered queries.

### Never Use Real Tokens

HTTP tests should use a test Authorization Server or tokens signed with test keys specifying explicit issuer/audience/scopes. Never embed real tokens in test code, CI artifacts, PR comments, or snapshots.

### Bounded Fuzzing

Inputs worth testing:

- Malformed JSON types, missing required fields, oversized numbers, extremely long strings.
- Unicode, emojis, control characters, JSON escaping.
- URI traversal, disallowed URIs, or unsupported MIME types.
- Unknown tool names, unknown prompt names, looping pagination cursors.
- Duplicate request IDs **across two separate connections**.
- Duplicate/stale `progressToken`, notifications arriving after completion.
- Tool descriptions containing prompt injection payloads.
- Downstream error messages containing simulated SQL/secrets.

Fuzzing must have a **budget** and an isolated environment; never send overload inputs directly to a production Server.

### Test Isolation Under Parallel Execution

Each test should have its own database schema/tenant fixture, dynamic port, isolated process, or namespace identifier so two tests never mutate the same catalog simultaneously. If sharing a Server is unavoidable, lock fixture mutations and guarantee cleanup. Never depend on test execution order; the environment must reset to a known state.

## 23. Failure Injection and Resilience Matrix

A quality matrix does not cover only the "happy path". Fault injection scenarios should focus on **risks affected by transport or permissions**.

| ID | Fault point | Expected behavior |
| --- | --- | --- |
| `FAULT-01` | STDIO process exits before response | Client receives EOF, cleans up, does not treat tool as success |
| `FAULT-02` | HTTP gateway times out after request sent | Write tool remains UNKNOWN until reconciled |
| `FAULT-03` | DB times out before commit | Safe error, does not claim commit succeeded |
| `FAULT-04` | DB commits then HTTP response is lost | Idempotency/reconciliation recognizes the commit |
| `FAULT-05` | Auth token expires between two MCP requests | Subsequent request rejected/refreshed per flow |
| `FAULT-06` | Authorization service unavailable | Fail closed for sensitive tools |
| `FAULT-07` | MCP Server returns `CallToolResult.isError=true` | Client classifies as tool error |
| `FAULT-08` | MCP Server returns JSON-RPC error | Client does not treat as a tool result |
| `FAULT-09` | SSE buffered or disconnected | Progress/notification gap yields diagnostic visibility |
| `FAULT-10` | Client cancels running task | Cancel targets exact JSON-RPC ID, outcome verified |
| `FAULT-11` | Notification arrives after terminal result | Does not transition completed state back to RUNNING |
| `FAULT-12` | Tool metadata changes schema after reconnect | Contract mismatch detected |
| `FAULT-13` | Resource version changes in cache | Updated per freshness policy |
| `FAULT-14` | Concurrent tool calls near quota limit | Rate limiting and audit behave properly |
| `FAULT-15` | Multiple layers retry simultaneously | Total attempt budget does not explode |
| `FAULT-16` | Server restarts while session active | Does not reuse stale session/client cache |

### Write Tools Require Dedicated Oracles

A tool like `create_support_ticket` has side effects. Do not merely assert HTTP/JSON-RPC success. Verify:

```text
ticketsBefore
ticketsAfter
auditAuthorizationDecision
idempotencyKey
attemptCount
businessEffect
reconciliationOutcome
```

For a denied request, `ticketsAfter - ticketsBefore` must show zero new tickets from that invocation. For a safe retry, only **one** ticket must exist per business action when governed by an idempotency contract. If a request times out after commit, the test must not mark it rolled back solely because the Client lost the response.

## 24. From Matrix to Requirements-Traceable Test IDs

A summary table should enable **product requirement → test case → result → evidence**.

| Requirement | Test group | Required transports | Required permissions |
| --- | --- | --- | --- |
| Valid MCP lifecycle | `BASE-01..06` | STDIO, HTTP | P1, P6 when HTTP auth present |
| Read and write tools | `TOOL-01..15` | Both if deployed | P1, P2, P3, P4 |
| Resource isolation | `RESC-01..12` | Both if deployed | P1, P2 |
| Prompt isolation | `PRM-01..12` | Both if deployed | P1, P2 |
| Optional features | `OPT-01..12` | Per actual capability | Per corresponding principal |
| STDIO reliability | `STD-01..12` | STDIO | OS/process profiles |
| HTTP security/streaming | `HTTP-01..18` | HTTP | P0, P1, P4, P6 |
| Authorization | `AUTH-01..18` | All identity-aware transports | Meaningful P0..P6 |
| Spring AI integration | `AI-01..10` | Per `ChatClient` deployment | Per-user/service |
| Failure resilience | `FAULT-01..16` | Per fault point | Allowed/denied + read/write |

**Coverage reports must distinguish the number of test cases from the number of executed combinations**. For example, `AUTH-04` may need to run over both STDIO and HTTP; if only HTTP ran, report STDIO as missing coverage rather than claiming "authorization tested across all transports".

### Per-Row Coverage Grid

```text
Requirement ID: AUTH-05 (P2 beta -> order alpha denied)
  STDIO/P2   : PASS  [process-based identity adapter test]
  HTTP/P2    : PASS  [Bearer JWT + MCP tool result + DB invariant]
  HTTP/P0    : N/A   [not the profile for AUTH-05]
  ChatClient : PASS  [callback does not leak data]
  Evidence   : trace-redacted-*, audit-*, assertion report
```

N/A here has a specific justification. Never fill all unexecuted cells with N/A to mask missing coverage.

## 25. Test Report and Evidence Schema Example

### Sample Test Run Record

```yaml
# Project test result schema, not Spring AI/MCP configuration.
testRun:
  id: mcp-contract-run-demo
  module: SPRING_AI_MCP
  protocolVersion: 2025-03-26   # illustrative, replace with the actual version
  springAiVersion: "<resolved-version>"
  mcpJavaSdkVersion: "<resolved-version>"
  serverBuildId: "<build-id>"
  clientBuildId: "<build-id>"
  executionDate: "<ISO-8601>"
  transports:
    - stdio
    - streamable-http
  identities:
    - P1
    - P2
    - P3
    - P4
  resultPolicy:
    failOnRequiredCaseNotRun: true
    failOnUnauthorizedSideEffect: true
    failOnSecretLeak: true
```

### Sufficient Evidence for Investigation

- Negotiated version and capability snapshots from `initialize`.
- **Redacted** MCP requests/responses; critical HTTP headers **without raw Authorization**.
- Tool catalog and input schema hash when using policy pinning.
- Identity profile and expected policy decision, not real tokens.
- Database/side-effect assertions.
- Authorized audit decision/incident reference; never log raw PII.
- Trace ID linking `ChatClient → ToolCallback → MCP Client → MCP Server`.
- Transport metrics: subprocess exit/HTTP status/SSE framing/session.
- CI result, test ID, PASS/FAIL/N/A/BLOCKED/NOT_RUN status, and failure reason.

**Never base a test oracle on the same source that could be wrong.** For example, checking only an audit "DENY" entry is insufficient if the handler still created a ticket; verify independent database/outbox state.

## 26. Hands-On Lab: Building an Executable Matrix

### Step 1 — Lock the Environment

Record explicitly:

```text
Spring Boot version:
Spring AI BOM/Starter version:
MCP Java SDK resolved version:
MCP protocolVersion negotiated:
MCP Server build:
MCP Client build:
Transport A: STDIO executable / process owner
Transport B: Streamable HTTP endpoint / TLS / auth mode
ChatClient tool integration version/API:
Policy/tenant/approval owner:
```

Do not copy Starter/SDK API names from another release and assume compilation implies correctness. When the SDK changes validation or `CallToolResult` behavior, update contract tests against **the spec**, rather than merely altering expected outputs so they always PASS.

### Step 2 — Set Up Capability Fixtures

Start a test MCP Server exposing `tools`, `resources`, and `prompts` per the contract; advertise `listChanged`, `subscribe`, or other features only if the real implementation supports them. Create another Server profile intentionally **without `prompts` support** to test `PRM-10`.

### Step 3 — Set Up Permission Fixtures

Prepare P0..P6, orders `A-1001`/`B-1001`, tenant-scoped policy resources, and the approval-gated write tool. For STDIO, define an identity adapter/OS policy. For HTTP, use a test Authorization Server to issue access tokens with valid/invalid issuer/audience/scopes.

### Step 4 — Run Unit Tests

Write and run `OrderReadPolicyTest` using cross-tenant data. Test input/domain error mapping, JSON Schema, idempotency service, and redaction independently. **Do not mark HTTP OAuth as PASS** based on these unit tests.

### Step 5 — Run Protocol Contract Tests

Invoke `initialize`, complete the handshake, then run `tools/list`/`tools/call`, `resources/list/read`, and `prompts/list/get` per capabilities. Verify JSON-RPC structure, result errors, validation, payload types, and pagination when supported.

### Step 6 — Repeat Across Both Transports

Run the same contract cases against STDIO and Streamable HTTP. Add `STD-*` and `HTTP-*` accordingly, testing proxy/TLS/SSE for HTTP and stdout/EOF/lifecycle for STDIO.

### Step 7 — Run the Security Matrix

For every sensitive operation, test allowed, wrong-tenant, missing-scope, and missing/invalid-token profiles when HTTP is protected. Verify **no data leaks or unauthorized side effects**, even when the caller invokes `tools/call` directly rather than going through `ChatClient`.

### Step 8 — Verify Spring AI Integration

Confirm `ToolCallbackProvider` receives the right tools, `ChatClient` advertises the right subset, the model/mock model invokes the expected tool, and data returns accurately; prompts/resources must map into context when the use case demands it.

### Step 9 — Fault Injection and Retry Safety

Inject EOF/HTTP timeout after commit, expired tokens, late notifications, Server restarts, and schema changes. Verify UNKNOWN/reconciliation states, no blind retries of write tools, and no credentials in outputs.

### Step 10 — Score Coverage with Evidence

Consolidate the test IDs below, marking PASS only after execution and safe evidence archival. Non-applicable cells require justification; unexecuted mandatory requirements must be listed as gaps.

## 27. Acceptance Checklist: Capability × Transport × Access Matrix

```markdown
# MCP Capability–Transport–Access Contract Matrix — Acceptance

Environment:
- Spring Boot:
- Spring AI BOM/Starter:
- MCP Java SDK:
- Server/Client build:
- Requested/negotiated protocolVersion:
- STDIO command/process identity:
- Streamable HTTP endpoint, TLS, proxy:
- OAuth issuer/audience and identity adapter:
- ChatClient/ToolCallbackProvider API:

Capability baseline:
| Side | Capability | Advertised | Actually verified | Evidence |
| --- | --- | --- | --- | --- |
| Server | tools | | | |
| Server | resources | | | |
| Server | prompts | | | |
| Server | logging/other optional | | | |
| Client | roots/sampling/elicitation if supported | | | |

Access profiles:
| Profile | Auth mode | Tenant | Scopes | Approval | Tested |
| --- | --- | --- | --- | --- | --- |
| P0 | anonymous | - | - | - | |
| P1 | user | alpha | orders:read | - | |
| P2 | user | beta | orders:read | - | |
| P3 | operator | alpha | orders:read,tickets:write | yes | |
| P4 | viewer | alpha | no orders:read | - | |
| P5 | service | policy dependent | limited | policy | |
| P6 | invalid token | - | - | - | |

| Test group | IDs | STDIO | HTTP | Access coverage | Evidence |
| --- | --- | --- | --- | --- | --- |
| Lifecycle | BASE-01..BASE-06 | | | | |
| Tools | TOOL-01..TOOL-15 | | | | |
| Resources | RESC-01..RESC-12 | | | | |
| Prompts | PRM-01..PRM-12 | | | | |
| Optional features | OPT-01..OPT-12 | | | | |
| STDIO transport | STD-01..STD-12 | | N/A | | |
| HTTP transport | HTTP-01..HTTP-18 | N/A | | | |
| Authorization | AUTH-01..AUTH-18 | | | | |
| Spring AI integration | AI-01..AI-10 | | | | |
| Fault injection | FAULT-01..FAULT-16 | | | | |

Classification:
- PASS = executed + expected behavior verified
- FAIL = executed + unexpected behavior
- BLOCKED = cannot execute due to dependency/environment
- NOT_RUN = applicable but not executed
- UNSUPPORTED = feature absent in this implementation
- N/A = not applicable per documented contract
- WAIVED = accepted risk with owner and expiry

Evidence:
- Initialize and capability snapshots:
- tools/list and tools/call transcripts:
- resources/list/read transcripts:
- prompts/list/get transcripts:
- Transport-specific traces:
- Authorized and denied principal tests:
- No-cross-tenant-leak assertions:
- Side-effect/idempotency assertions:
- Error layer assertions:
- ChatClient → MCP Server trace:
- Gaps, waivers, known incompatibilities:

Required cases unexecuted:
Security gaps:
Compatibility gaps:
Decision: COMPLETED / NEEDS_WORK
```

**Definition of Done:** the matrix is complete only when every **required capability** has evidence across the **transports actually used**, allowed/denied/cross-tenant permissions are verified **at the MCP Server**, messages/JSON schemas/errors match the contract, `ChatClient` actually uses the right callbacks/context, and write tool outcomes are reconciled against side effects. Cells lacking an environment, unexecuted, or unsupported must be reported transparently rather than marked PASS by inference.

## 28. Common Test Matrix Design Mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Only having one passing `tools/call` test | Misses resources/prompts, transport/ACL | 3-axis matrix + test groups |
| Assuming advertised capabilities work properly | Server may advertise inaccurately | Contract tests for associated methods |
| Treating every absent optional feature as FAIL | Optional per version/scope | Classify UNSUPPORTED/N/A with justification |
| Marking a missing mandatory feature as N/A | Hides product gaps | Record FAIL/BLOCKED/gap |
| Testing only STDIO and assuming HTTP works | HTTP involves auth/TLS/SSE/session/proxy | Repeat contract on real transport |
| Testing only HTTP and assuming STDIO works | STDIO involves stdout/process/OS identity | Run STDIO separately |
| Testing HTTP Bearer 401 on STDIO without HTTP | Wrong layer | Use OS/process trust tests |
| Treating fake MockMvc JWT as real token validation | Mock principal bypasses decoding | JWT decoder/AS integration tests |
| Testing only missing scope, skipping wrong tenant | Misses object-level ACL | Cross-tenant fixtures and DB assertions |
| Filtering tools out of `tools/list` and stopping there | Client can call directly | Server-side `tools/call` authz |
| HTTP 200 = tool success | `isError=true` may be in result | Parse MCP response |
| Model answers accurately = tool ran | Model may hallucinate | Trace tool callback/MCP call |
| Comparing full JSON strings | Flaky on whitespace/key ordering | Structural schema assertions |
| Using production data | PII/secret risk, non-reproducible | Synthetic fixtures and redaction |
| Write test asserts only response | Misses duplicates/partial commits | Database/outbox effect assertions |
| Timeout = rollback | Backend may have committed | UNKNOWN + idempotency/reconcile |
| Marking every unexecuted cell N/A | Fake coverage | Distinguish N/A, BLOCKED, NOT_RUN |
| Replacing all security edge cases with pairwise | Misses high-risk multi-axis combos | Targeted high-risk tests |
| Updating expected output after SDK upgrade to force pass | Hides contract changes | Review spec/version and evidence |
| Caching capabilities across sessions unchecked | Uses features against wrong version | Snapshot initialize per session |
| Skipping cleanup verification | Leaks processes/sockets/listeners | Lifecycle assertions |
| Leaving test logs unprotected | Leaks tokens/PII | Redacted evidence and ACL |

## 29. Self-Check Questions

1. What are the three axes of the matrix in this lesson, and why is testing capability alone insufficient?
2. How does a Server's `tools` capability differ from a Client's `sampling` capability?
3. When a Server does not advertise `prompts`, how should a `prompts/get` test be classified?
4. Why should you not add `capabilities.progress=true` yourself if the protocol version in use does not define that field?
5. Which test distinguishes a tool appearing in `tools/list` from one that is actually callable and authorized?
6. What distinct failure sources do STDIO and Streamable HTTP have?
7. Why is `Mcp-Session-Id` not proof of having `orders:read`?
8. How should a token with a valid issuer but wrong audience be tested?
9. Why is profile `P1` reading `B-1001` different from testing missing scope with `P4`?
10. When HTTP returns 200 but `CallToolResult.isError=true`, what must the oracle conclude?
11. Does a model returning the right `IN_TRANSIT` answer prove that the MCP tool call ran?
12. When should pairwise selection be used, and when must combinations of more than two axes be tested?
13. How do N/A, UNSUPPORTED, BLOCKED, and NOT_RUN differ?
14. Why are policy unit tests insufficient to accept HTTP authentication?
15. What evidence does a write tool that timed out after commit require before retrying?
16. Why must resource/prompt isolation be tested in addition to `tools/call`?
17. When a Server supports `tools.listChanged`, what must the Client do to keep its catalog and callback inventory fresh?
18. Which fields should be saved from `initialize` to diagnose compatibility issues?
19. In STDIO, why can a single log line on stdout break protocol tests?
20. When SSE progress arrives late, how do you distinguish between the Server not emitting and proxy buffering?
21. What must be verified to confirm `ChatClient` uses the filtered tool list properly?
22. Why should a coverage report not count a test case as covering all transports when only HTTP was executed?
23. If an optional feature is required by the product yet unsupported by the SDK, how should the acceptance decision handle it?
24. What evidence confirms zero side effects after a denied call?
25. Why must tests protect credentials and test data using the same principles as production?

**Remember:** a trustworthy MCP matrix must simultaneously answer **"Which capabilities do the Server/Client support?", "Which transport carries the messages?", and "What is the principal allowed to do on whose data?"**. Start from `initialize` and the negotiated version, run contract tests directly against the MCP Client/Server, repeat critical cases over STDIO and Streamable HTTP, and then verify `ChatClient` integration. Distinguish optional/required features, protocol/tool/transport errors, and allowed/denied permissions; verify side effects, store redacted evidence, and transparently report coverage gaps.
