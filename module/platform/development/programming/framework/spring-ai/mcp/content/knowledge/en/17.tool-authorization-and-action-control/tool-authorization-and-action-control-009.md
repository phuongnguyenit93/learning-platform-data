# Auditing Subject, Tool, Authorization Decision, and Outcome

In a **Spring AI MCP** application, a language model can request tool execution through `ChatClient`, `ToolCallback`, MCP Client, and MCP Server. For example, a read-only tool returns order status, while another tool creates support tickets or updates data. When a complaint, access-control incident, or unintended mutation occurs, a bare log saying “`tools/call` succeeded” cannot explain **who initiated it, which tool was requested, whether the system allowed or denied it, and what the final business effect was**.

This lesson belongs to the **Tool Authorization and Action Control** chapter of the **SPRING_AI_MCP** module. Its goal is to build a structured **audit trail** across the tool-usage chain: from user request and model proposal, through MCP Server authorization checks, to execution, errors, retries, and final outcomes. Auditing supports investigations, accountability, anomaly detection, and policy verification; **auditing does not replace authorization or block unauthorized actions at execution time**.

The lab exercise simulates a customer-support application with two tools: read-only `lookup_order_status` and side-effecting `create_support_ticket`. Tenant, principal, order ID, and event values are sample data only. In real deployments, verify your project's **Spring AI version, MCP Java SDK, transport, and data protection policies** before wiring auditing into handlers.

## 1. Objectives and exit criteria

After completing this lesson, you will be able to:

1. Distinguish **application log**, **distributed trace**, **metric**, and **security/business audit record**.
2. Design events capturing **actor/principal, client, tenant, MCP server, tool, target object, policy decision, and execution outcome**.
3. Correlate `model tool call → ToolCallback → MCP tools/call → permission check → service → outcome` using correlation IDs and invocation IDs.
4. Record both requests denied **before execution** and permitted tools that fail or partially succeed.
5. Never confuse HTTP `200`, JSON-RPC `result`, `CallToolResult.isError`, and **actual side-effect state**.
6. Place auditing at the **authoritative execution point** on the Server while using Host auditing to explain model behavior.
7. Protect audit contents from leaking tokens, PII, prompts, sensitive arguments, spoofing, and unauthorized tampering/deletion.
8. Choose safe write mechanisms when the audit sink is slow or down; consider transactional outbox for write actions.
9. Handle retries, idempotency, timeouts, cancellations, reconnects, and uncertain outcomes.
10. Write test suites verifying **the exact set of audit events, correlation links, and read access controls**, rather than merely checking that the app logs something.

**Expected result:** every tool invocation produces structured evidence of **intent**, **authorization decision**, and **outcome**. For write operations, audits must reconcile against committed records, queues, or transactions—never claiming “success” merely because the SDK threw no exception.

## 2. Context: many components, many identities

```mermaid
flowchart LR
    U["User / service caller"] --> H["Spring AI Host<br/>ChatClient"]
    H --> M["Chat Model"]
    M -->|"Tool call proposal"| C["ToolCallback<br/>MCP Client"]
    C -->|"JSON-RPC tools/call"| S["MCP Server<br/>Transport"]
    S --> A{"AuthN + AuthZ<br/>Policy decision"}
    A -->|ALLOW| B["Business service"]
    A -->|DENY| D["Denied"]
    B --> E["Business result / effect"]
    H -.-> L1["Host audit<br/>intent + tool selection"]
    A -.-> L2["Server audit<br/>subject + permission decision"]
    D -.-> L2
    E -.-> L3["Outcome audit<br/>verified outcome"]
    L1 --> R["Audit store / SIEM"]
    L2 --> R
    L3 --> R
```

These are three information sources to coordinate:

| Emission point | What it knows | What it cannot prove alone |
| --- | --- | --- |
| **Spring AI Host / ChatClient** | User request, which tool the model proposed, which callback was chosen, Host approval reason | That the MCP Server definitely received or executed the tool |
| **MCP Client/transport** | Sent `tools/call`, request ID, network response/errors, latency | Whether the business transaction committed or rolled back |
| **MCP Server / service** | Authenticated principal, policy decision, validation, object rights, result, and side effects | Whether the user actually saw the model's final answer |
| **Business data store** | Committed record/transaction, final state | How the model picked the tool if Host trace is missing |

**The most valuable audit sits right beside where decisions are made and actions execute.** A Host can hide a tool from `ChatClient`, yet another program can still call `tools/call` directly. Thus Server-side auditing is the mandatory verification point; Host auditing is a complementary layer explaining dialogue progression.

### Two-tool case study

| Tool | Purpose | Primary risks | Required evidence |
| --- | --- | --- | --- |
| `lookup_order_status` | Read status of order `A-1001` | Cross-tenant access / private data exposure | Principal, `orders:read`, tenant, target object and decision, read outcome |
| `create_support_ticket` | Create order-related ticket | Duplicate writes, unauthorized mutation, unconfirmed user action | Approval, `tickets:write`, idempotency key, transaction/record ID, commit outcome |

Simulated principals:

- `alice`: user in tenant `alpha`, holds `orders:read` but not `tickets:write`.
- `ops-alpha`: authenticated agent, holds `orders:read` and `tickets:write`, yet creates tickets only after policy-required confirmation.
- `bob`: user in tenant `beta`, holds `orders:read` for beta data, cannot view alpha's orders.
- `support-chat-service`: client credentials representing the application; **never defaults to user `alice`**.

## 3. How does an audit trail differ from logs, traces, and metrics?

| Data type | Question answered | Example | Limitation |
| --- | --- | --- | --- |
| **Application log** | Which code branch ran? | “Tool handler started” | May lack principal, decision, and consistency |
| **Distributed trace** | Which services/spans did the request traverse? | `traceId` linking `ChatClient` and MCP Server | Sampling can drop traces; does not replace durable audits |
| **Metric** | How many times / error rate / latency? | `tool_authorization_denied_total` | Aggregated data; cannot investigate individual actions |
| **Security audit** | Who tried to do what, and how did policy decide? | `DECISION=DENY` for missing scope | Does not yet prove a business transaction mutated state |
| **Business audit** | Which action actually changed state? | Ticket `T-504` committed | Must link back to the initial authorization decision |

Many systems ship audit records through a log pipeline into a dedicated store, yet require **schema, reliable delivery, access controls, and retention**. A single `logger.info("Ticket created")` is not a reliable audit trail without structure and commit evidence.

### Distinguishing “allowed” from “succeeded”

If policy returns `ALLOW` yet the database times out, record:

```text
AUTHORIZATION_DECISION = ALLOW
EXECUTION_OUTCOME      = FAILED or UNKNOWN
BUSINESS_EFFECT        = NOT_COMMITTED or UNKNOWN
```

Conversely, a `DENY` request **must never have a successful “ticket created” audit** from that call. Tests must verify both audits and database/outbox state.

## 4. Designing the event lifecycle for a tool invocation

A request may pass through these milestones:

```mermaid
sequenceDiagram
    actor U as User
    participant H as Spring AI Host
    participant C as MCP Client
    participant S as MCP Server
    participant P as AuthZ Policy
    participant B as Business Service
    participant A as Audit Store

    U->>H: "Create ticket for A-1001"
    H->>H: Confirmation / Host allowlist
    H-->>A: TOOL_PROPOSED / APPROVAL_DECISION
    H->>C: ToolCallback execute
    C->>S: tools/call create_support_ticket
    S-->>A: INVOCATION_RECEIVED
    S->>P: Check actor, scope, tenant, object
    P-->>S: ALLOW or DENY + policy info
    S-->>A: AUTHORIZATION_DECIDED
    alt DENY
        S-->>C: Contract-compliant denial error
        S-->>A: INVOCATION_FINISHED (BLOCKED)
    else ALLOW
        S->>B: Execute with idempotency/transaction
        B-->>S: Committed / failed / unknown
        S-->>A: INVOCATION_FINISHED (outcome)
        S-->>C: MCP tool result or error
    end
    C-->>H: Result
    H-->>U: Information matching verified outcome
```

### Minimum event set

| Event type (application-defined) | When | Key fields |
| --- | --- | --- |
| `TOOL_PROPOSED` | Model/host proposes tool | User session, tool identity, source, trace |
| `APPROVAL_DECIDED` | Host approves/declines side effect | Approver, decision, policy version |
| `INVOCATION_RECEIVED` | MCP Server receives request | Server, connection/session partition, JSON-RPC ID, subject |
| `AUTHORIZATION_DECIDED` | Policy evaluation finishes | Decision, policy ID/version, reason code, tenant/resource |
| `INVOCATION_FINISHED` | Outcome or uncertainty determined | Success/failure/blocked/partial/unknown, effect reference |
| `INVOCATION_RECONCILED` | After timeout/retry, real state reconciled | Final outcome, record/transaction ID, evidence source |

Not every application needs six separate records; you may store **one state-updating audit envelope** or use append-only events per design. Preserve both **authorization decision** and **outcome**, especially around timeouts and side effects.

### Two common designs

**Append-only audit:** writes multiple events under the same `invocationId`. Easy to trace progression without overwriting prior events; requires handling ordering, duplicates, and lost events.

**Aggregate snapshot + append-only history:** a current-status table paired with immutable event history. Easy to query latest status; never rewrite history to conceal earlier denials or timeouts.

Never overwrite one row with `status="SUCCESS"` and erase evidence of earlier cancellations or retries.

## 5. Which fields should be recorded?

Every event should carry a **schema version** so it is insulated from Starter/SDK field renames.

| Group | Suggested fields | Reason |
| --- | --- | --- |
| Audit identity | `auditEventId`, `schemaVersion`, `eventType` | Distinguish records, support schema migration |
| Timing | `occurredAt`, `recordedAt`, `durationMs` | Investigate sequence/latency; measure clock skew |
| Correlation | `traceId`, `invocationId`, `attemptId` | Link Host/Client/Server and retries |
| Source | `serverId`, `connectionIdHash`, `transport` | Identify MCP connection without logging session secrets |
| Subject | `principalType`, `subjectRef`, `clientId`, `delegatedActorRef` | Distinguish user, service, and delegated actor |
| Tenant | `tenantPartition` | Prove which scope applied |
| Tool | `mcpMethod`, `toolName`, `toolDefinitionVersion` | Record original tool and version/schema |
| Target | `targetResourceRef` or `targetResourceHash` | Know which business object was accessed |
| Authorization | `policyId`, `policyVersion`, `requiredScope`, `decision`, `reasonCode` | Reconstruct allow/deny reasoning |
| Confirmation | `approvalRequired`, `approvalStatus`, `approverRef` | Reconcile sensitive actions |
| Outcome | `executionOutcome`, `businessEffect`, `businessRecordRef` | Separate error/commit/partial |
| Error | `errorLayer`, `errorCode` | Classify HTTP/JSON-RPC/tool/business errors |
| Idempotency | `idempotencyKeyRef`, `attemptNumber` | Correlate retries and avoid duplicate side effects |
| Pipeline integrity | `auditDeliveryStatus`, `storagePartition` | Detect dropped events or storage failures |

These fields are an **application-defined contract**, not a universal MCP audit schema. JSON-RPC provides only partial data: `method`, `id`, and `params`. Principal, tenant, policy, and outcome must come from trusted authentication and business layers.

### Minimum bar for this lesson's objective

You must be able to identify **four pillars**:

1. **Subject:** which user or service requested or was delegated?
2. **Tool:** which Server, original tool, and target object?
3. **Authorization decision:** which policy, `ALLOW`/`DENY`/`ERROR`, and normalized reason?
4. **Outcome:** was the action blocked, completed, failed, partially completed, or uncertain?

Missing any one of the four pillars typically leaves the audit unable to answer “Who was allowed to do what, and what really happened?”.

## 6. Structured JSON audit record examples

### 6.1. Authorized and succeeded invocation

```json
{
  "schemaVersion": 1,
  "auditEventId": "evt-2026-000041",
  "eventType": "INVOCATION_FINISHED",
  "occurredAt": "2026-11-28T09:15:05Z",
  "traceId": "trace-demo-701",
  "invocationId": "inv-demo-701",
  "attemptId": "attempt-1",
  "serverId": "orders-mcp",
  "transport": "streamable-http",
  "principalType": "USER",
  "subjectRef": "user-ref-92",
  "clientId": "support-chat-client",
  "tenantPartition": "alpha",
  "mcpMethod": "tools/call",
  "toolName": "lookup_order_status",
  "targetResourceRef": "order-ref-hashed-1001",
  "policyId": "orders-read",
  "policyVersion": "2026-11-01",
  "requiredScope": "orders:read",
  "decision": "ALLOW",
  "reasonCode": "SCOPE_AND_TENANT_MATCH",
  "executionOutcome": "SUCCEEDED",
  "businessEffect": "READ_ONLY",
  "errorLayer": null,
  "errorCode": null,
  "durationMs": 84
}
```

`subjectRef` and `targetResourceRef` are **sensitivity-reduced identifiers**, not tokens or raw PII. In production, you may support authorized reverse lookups for investigations without storing raw PII inside every event.

### 6.2. Denied before execution

```json
{
  "schemaVersion": 1,
  "auditEventId": "evt-2026-000042",
  "eventType": "INVOCATION_FINISHED",
  "occurredAt": "2026-11-28T09:16:00Z",
  "traceId": "trace-demo-702",
  "invocationId": "inv-demo-702",
  "serverId": "support-mcp",
  "principalType": "USER",
  "subjectRef": "user-ref-92",
  "tenantPartition": "alpha",
  "mcpMethod": "tools/call",
  "toolName": "create_support_ticket",
  "targetResourceRef": "order-ref-hashed-1001",
  "policyId": "ticket-create",
  "policyVersion": "2026-11-01",
  "requiredScope": "tickets:write",
  "decision": "DENY",
  "reasonCode": "MISSING_SCOPE",
  "executionOutcome": "BLOCKED",
  "businessEffect": "NOT_STARTED",
  "errorLayer": "AUTHORIZATION",
  "errorCode": "MISSING_SCOPE"
}
```

A `DENY` record must be persisted **even though the callback returned no business result**. Never log `accessToken`, `Authorization`, or raw customer arguments “to help debugging.”

### 6.3. Allowed, yet uncertain side effect

```json
{
  "schemaVersion": 1,
  "auditEventId": "evt-2026-000043",
  "eventType": "INVOCATION_FINISHED",
  "occurredAt": "2026-11-28T09:18:00Z",
  "traceId": "trace-demo-703",
  "invocationId": "inv-demo-703",
  "attemptId": "attempt-1",
  "serverId": "support-mcp",
  "principalType": "USER",
  "subjectRef": "operator-ref-18",
  "tenantPartition": "alpha",
  "toolName": "create_support_ticket",
  "policyId": "ticket-create",
  "decision": "ALLOW",
  "approvalStatus": "APPROVED",
  "executionOutcome": "UNKNOWN",
  "businessEffect": "UNKNOWN",
  "errorLayer": "TRANSPORT",
  "errorCode": "RESPONSE_LOST_AFTER_REQUEST_SENT",
  "idempotencyKeyRef": "idem-ref-58",
  "reconciliationRequired": true
}
```

If the business store later confirms ticket `T-504` committed, emit **`INVOCATION_RECONCILED`** referencing the same `invocationId` and `idempotencyKeyRef`. **Never assume a timeout means the transaction did not run.**

## 7. Identifying the right subject: user, client, and delegated actor

This is the easiest place to get wrong when a `ChatClient` connects to an MCP Server using a service credential.

| Field | Trusted source | Warning |
| --- | --- | --- |
| `subject` | Principal verified by Resource Server/transport | Never use model-populated `userId` |
| `clientId` | OAuth/OIDC client claim or verified connection ID | Never treat `clientInfo` name as authorization |
| `tenant` | Tenant claim issued by trusted AS or Server policy mapping | Never trust `tenantId` inside tool arguments |
| `delegatedActor` | Delegation info verified by AS/infrastructure | Never assign from user prose |
| `approver` | Verified Host/Server approval workflow | Never treat model-written “user agreed” as proof |
| `sourceService` | Connection registry and authenticated service identity | Never treat a Client-sent hostname as permission |

**Distinguishing subject and actor:** in an “on-behalf-of user” flow, `subject` may be the end user while `clientId`/`actor` represents the executing application. Record both when policy has a valid delegation mechanism. With **client credentials**, only application identity exists; never infer an end user from an email address inside the prompt.

### Service-only subject example

```json
{
  "principalType": "SERVICE",
  "subjectRef": "svc-support-chat",
  "clientId": "support-chat-client",
  "delegatedActorRef": null,
  "tenantPartition": "service-allowlist",
  "identityProofSource": "OAUTH_CLIENT_CREDENTIALS"
}
```

If a service is permitted to look up orders under end-user rights, require an explicit policy: Host authenticated the user, Server accepts verifiable delegation, or user-bound access tokens are used. Audit records must reflect the **true source of authority**. Never write `principalType=USER` just to make reports look complete when the Server saw only a service token.

### Never trust request arguments as identity

Suppose the model sends:

```json
{
  "name": "create_support_ticket",
  "arguments": {
    "orderId": "A-1001",
    "tenantId": "beta",
    "isAdmin": true
  }
}
```

`tenantId` and `isAdmin` here are **model/user-controllable data**. The Server must obtain permissions from valid principals/claims/delegations; if those two fields fall outside the schema, reject the call. Audit records `reasonCode=UNTRUSTED_IDENTITY_ARGUMENT` or an equivalent code, never escalating privileges from arguments.

## 8. Tool and object identification must suffice for investigations

An MCP Client may connect to multiple Servers having tools with the same name like `search` or `create_ticket`. Logging only `toolName="search"` cannot tell where execution occurred.

Use a composite **tool identity**:

```text
ToolIdentity = (
  canonicalMcpServerId,
  originalMcpToolName,
  optionalToolDefinitionVersionOrSchemaHash
)
```

- `canonicalMcpServerId` is managed and verified by the Host/Server registry.
- `originalMcpToolName` is the real MCP tool name sent in `tools/call`.
- `schemaHash` or revision helps detect contract changes across tool releases.
- If the Host uses a model-facing alias, audits can log **both alias and original name**, along with the chosen connection.

### Do not log full target objects

For `lookup_order_status("A-1001")`, you might record:

```text
targetType = "order"
targetRef  = "order-ref-hashed-1001"
tenant     = "alpha"
```

There is no need to log recipient full names, addresses, phone numbers, or raw order JSON in security audits when investigations only need a reference resolvable by authorized staff.

If investigations must resolve specific objects, use an **opaque reference** or tokenization mapped through a separately protected system, rather than naively hashing guessable IDs and assuming anonymity. Hashes over small ID spaces can be reversed via dictionary lookup.

## 9. Recording authorization decisions: more than a boolean

A good audit event does not stop at `allowed=true`; it states the **evaluated policy, scope, reason, and trusted decision inputs**.

### Authorization decision outcomes

| Value | When used | What execution must do |
| --- | --- | --- |
| `ALLOW` | Permissions and preconditions verified | Allowed to proceed; does not guarantee success |
| `DENY` | Missing scope, wrong tenant, missing approval, unowned object | **Never call the side-effecting service** |
| `ERROR` / `INDETERMINATE` | Unable to verify permissions due to policy engine/backend error | **Fail closed** per safety requirements; never treat as `ALLOW` |
| `NOT_EVALUATED` | Request never reached policy check (e.g., HTTP 401) | Audit only HTTP authentication; never fabricate a business policy decision |

Never use `UNKNOWN` as a synonym for `ALLOW`. Whenever the authorization check cannot read required policy data, sensitive actions must be blocked until evidence exists.

### Standardized reason codes

```text
MISSING_SCOPE
TENANT_MISMATCH
RESOURCE_NOT_OWNED
APPROVAL_REQUIRED
POLICY_ENGINE_UNAVAILABLE
SCHEMA_VALIDATION_FAILED
RATE_LIMIT_EXCEEDED
RESOURCE_NOT_FOUND_OR_NOT_VISIBLE
ALLOW_BY_ROLE_AND_TENANT
```

These codes are an **application-designed enum**. Never copy sensitive exception or SQL details like “Bob cannot read Alice's order A-1001” into logs if doing so leaks object existence.

### Policy version and enforcement point

Audits should record:

```text
policyId      = "ticket-create"
policyVersion = "2026-11-01"
decision      = "DENY"
reasonCode    = "APPROVAL_REQUIRED"
enforcementAt = "MCP_SERVER_SERVICE"
```

Versions let investigators reconstruct which logic applied during an incident. When policies update at runtime, preserve decisions alongside the exact version evaluated rather than stamping the new version onto old events.

**Do not rely solely on the Host tool filter.** `McpToolFilter` or `ToolCallbackProvider` can decide which tools are advertised to the model, yet the Server must still check permissions on direct `tools/call` requests.

## 10. Outcomes must reflect business state, not merely MCP responses

MCP has multiple error and response layers:

| Signal | Meaning | Audit guidance |
| --- | --- | --- |
| HTTP `401` | Unauthenticated request | `AUTHENTICATION_REJECTED`; never invent a user |
| HTTP `403` | HTTP authorization denied | `AUTHORIZATION_DECIDED=DENY` at HTTP layer |
| JSON-RPC `error` | Request/protocol/dispatch failure | `errorLayer=PROTOCOL`, store error code |
| `CallToolResult.isError=true` | Tool ran and returned structured error | `errorLayer=TOOL`; check if business side effects occurred |
| JSON-RPC `result` / `isError=false` | Tool handler returned normal result | May be success, yet verify side effects |
| Timeout/EOF | Client received no response | `executionOutcome=UNKNOWN` if Server state is unknown |
| HTTP `200` | Transport returned HTTP response | **Insufficient to conclude tool succeeded** |
| Cancellation notification | Sender requested request cancellation | `CANCEL_REQUESTED`; never assume `CANCELLED` |

### Outcomes should have two axes

**Execution outcome:**

```text
BLOCKED
SUCCEEDED
FAILED
PARTIAL
CANCEL_REQUESTED
CANCELLED
TIMED_OUT
UNKNOWN
```

**Business effect:**

```text
READ_ONLY
NOT_STARTED
NOT_COMMITTED
COMMITTED
PARTIALLY_COMMITTED
ROLLED_BACK
UNKNOWN
```

Both value sets are an **application audit model**. Never equate `CANCELLED` with `ROLLED_BACK`: the system might have created a ticket right before receiving the cancel request.

### When to record `COMMITTED`?

- When the application transaction committed with consistent evidence.
- When the backend API confirms under an explicit contract or reliable status query.
- In outbox/event-driven flows, committing the **intent to enqueue a message** may record `OUTBOX_COMMITTED`, yet must never record `EXTERNAL_NOTIFICATION_SENT` before the consumer actually delivers it.

Audits must distinguish **persisting a notification request** from **delivering the external notification**. That is why you should never log “ticket created” right when calling the repository.

## 11. Correlating the entire path with identifiers

A single chat turn can trigger multiple model tool calls, a single tool call can retry multiple times, and multiple MCP sessions can reuse the same JSON-RPC ID.

### Distinct IDs for distinct purposes

| ID | Meaning | Scope |
| --- | --- | --- |
| `chatTurnId` | One user chat turn | Host |
| `modelToolCallId` | Tool call emitted by model/provider | Model request |
| `invocationId` | Logical action ID reconciled by Host/Server | Business workflow |
| `attemptId` | One dispatch attempt to MCP Server | Per retry |
| JSON-RPC `id` | Links MCP request to response | MCP connection/session |
| `traceId` | Correlates log spans across services | Observability |
| `idempotencyKeyRef` | Identifies business action to avoid duplicates | Business operation |
| `Mcp-Session-Id` | MCP protocol session when Server is stateful | Transport, sensitive |
| `progressToken` | Correlates progress notifications | MCP request progress |

**Never use JSON-RPC `id` as a global audit ID.** Two different Clients can both send `id=1`. Mint an opaque `invocationId`, preserve verified mappings across Host, Client, and Server, and partition request IDs by connection/session.

### Retry example

```text
chatTurnId = turn-10
modelToolCallId = tool-call-5
invocationId = inv-88
idempotencyKeyRef = idem-88

attempt-1: MCP JSON-RPC id=31, timeout, effect UNKNOWN
attempt-2: MCP JSON-RPC id=57, duplicate request detected
reconcile: ticket T-504 COMMITTED once
```

Audits must show **two attempts for one action**, never recording two successful tickets. For non-idempotent write calls, query status before retrying—never assume “no response means no ticket created.”

### Never use traces as security tokens

`traceId`, `invocationId`, and `idempotencyKeyRef` aid correlation, yet **grant zero permissions**. A Client sending an arbitrary trace ID must never be allowed to read audit records, cancel requests, or touch another tenant's objects.

## 12. Designing audit records and services in Java

The example below is **plain application-level Java**, independent of MCP SDK class names. The goal is avoiding scattered ad-hoc log strings in business code by standardizing context, decision, and outcome.

### 12.1. Audit event structure

```java
import java.time.Instant;
import java.util.Objects;

public record ToolAuditEvent(
        int schemaVersion,
        String eventId,
        String invocationId,
        String attemptId,
        String serverId,
        String toolName,
        String principalType,
        String subjectRef,
        String tenantPartition,
        String targetResourceRef,
        String policyId,
        String policyVersion,
        Decision decision,
        Outcome outcome,
        String reasonCode,
        String businessEffect,
        Instant occurredAt) {

    public enum Decision {
        ALLOW, DENY, ERROR, NOT_EVALUATED
    }

    public enum Outcome {
        BLOCKED, SUCCEEDED, FAILED, PARTIAL, UNKNOWN
    }

    public ToolAuditEvent {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(invocationId);
        Objects.requireNonNull(serverId);
        Objects.requireNonNull(toolName);
        Objects.requireNonNull(decision);
        Objects.requireNonNull(outcome);
        Objects.requireNonNull(occurredAt);
        if (schemaVersion < 1) {
            throw new IllegalArgumentException("Invalid schema version");
        }
    }
}
```

This record is a **minimal skeleton**. Production models add `eventType`, `traceId`, `clientId`, `delegatedActorRef`, `errorLayer`, `schemaHash`, and per-event-type validation of required fields. Never let `subjectRef=null` turn into an allowed anonymous permission.

### 12.2. Decoupling the sink from the service

```java
public interface AuditSink {
    void append(ToolAuditEvent event);
}
```

Implementations may write to an audit database, message broker, or controlled log pipeline. The interface does not prescribe durability, retries, or transactions: those guarantees must be **designed, measured, and tested explicitly**.

### 12.3. Checking policy before side effects

```text
# PSEUDOCODE: application-designed orchestration

onMcpToolsCall(mcpRequest, authenticatedTransportContext):
    ctx = buildTrustedContext(
        principalFromAuthentication,
        trustedTenant,
        serverId,
        originalMcpToolName,
        invocationId,
        traceId
    )

    appendAudit(INVOCATION_RECEIVED, ctx)

    validation = validateInputSchemaAndTarget(mcpRequest)
    if validation fails:
        appendAudit(INVOCATION_FINISHED,
                    decision=NOT_EVALUATED,
                    outcome=BLOCKED,
                    reason=SCHEMA_VALIDATION_FAILED)
        return safeToolError

    decision = policyEngine.evaluate(
        principal=ctx.principal,
        tool=ctx.tool,
        target=validatedTarget,
        requiredScope=policy.requiredScope
    )

    appendAudit(AUTHORIZATION_DECIDED, decision, policyVersion)

    if decision != ALLOW:
        appendAudit(INVOCATION_FINISHED,
                    decision=decision,
                    outcome=BLOCKED)
        return safeAuthorizationDenial

    if toolHasSideEffect:
        validateApprovalAndIdempotency()

    try:
        result = businessService.execute()
        effect = inspectCommittedBusinessResult(result)
        appendAudit(INVOCATION_FINISHED,
                    decision=ALLOW,
                    outcome=SUCCEEDED,
                    businessEffect=effect)
        return result
    catch failure:
        effect = determineEffectOrUnknown(failure)
        appendAudit(INVOCATION_FINISHED,
                    decision=ALLOW,
                    outcome=FAILED_OR_UNKNOWN,
                    businessEffect=effect)
        return safeBusinessFailure
```

`appendAudit`, `policyEngine.evaluate`, and `businessService.execute` are **pseudocode**, not MCP Java SDK APIs. Never apply a blanket rule “catch any exception and log `NOT_COMMITTED`,” because a timeout can occur **after commit**.

## 13. Where to hook auditing in a Spring AI MCP Server?

Depending on Spring AI Starter/SDK versions, tool handlers may be declared with `@Tool`, `MethodToolCallbackProvider`, a `ToolCallback` adapter, or registered directly via the MCP Java SDK. Never invent an `@McpAudit` annotation or interceptor class and claim it exists across all versions.

### Three hook points for auditing

1. **HTTP/transport boundary:** records authentication success/failure, trace, endpoint, session partition, and request type. Usually lacks full tool-specific business outcomes.
2. **MCP tool dispatch/handler boundary:** captures tool name, validated arguments, request context, and makes authorization decisions; emits `INVOCATION_RECEIVED` / `AUTHORIZATION_DECIDED`.
3. **Business service/transaction boundary:** records actual effects, record IDs, and commit/outbox state; the source of truth for `businessEffect`.

When handling prompts or resources, audit `prompts/get` or `resources/read` similarly, though this lesson focuses on action tools: **never log only the HTTP path `/mcp`, because multiple JSON-RPC methods share that path**.

### Illustrative Java handler (Starter-version dependent)

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class SupportMcpTools {

    private final TicketActionService ticketActionService;

    public SupportMcpTools(TicketActionService ticketActionService) {
        this.ticketActionService = ticketActionService;
    }

    @Tool(description = "Create a support ticket within authorized scope")
    public String createSupportTicket(
            @ToolParam(description = "Related order ID") String orderId,
            @ToolParam(description = "Request summary") String summary) {

        // Never read principal/tenant from model-generated parameters.
        return ticketActionService.createTicket(orderId, summary);
    }
}
```

`TicketActionService` is application-built and responsible for authz, approval, idempotency, and commit/audit. `@Tool` and `@Component` **do not automatically guarantee** the MCP Server registered the tool; verify `tools/list` in your active release.

### Why Spring AOP-only auditing can fall short

- Self-invocation can bypass the Spring proxy.
- Exceptions may occur before or after an interceptor such that the event misrepresents commit state.
- Handlers instantiated outside the Spring container will not be intercepted.
- Reactive/async callbacks can complete after the method initially returns a `Mono` or `CompletableFuture`.
- An operation may hit both a database and a message broker, leaving a **partial effect** even though the method throws.

Place auditing close to the **authoritative execution point** and verify with end-to-end tests. AOP is a supporting technique, not an audit-integrity guarantee on its own.

## 14. `SecurityContext` and audit actors in Servlet, reactive, and async flows

In a Spring MVC Servlet request, you can read the principal from `SecurityContextHolder` **while executing on a thread carrying a valid security context**. When an MCP tool executes on an executor or reactive pipeline, that context does not automatically exist across every thread.

| Environment | Safe identity retrieval | Risks |
| --- | --- | --- |
| Servlet/WebMVC | `Authentication` from request's Spring Security context | Thread switches drop context |
| Reactive/WebFlux | Reactor security context per Spring Security Reactive | Misusing `ThreadLocal` yields null or wrong actor |
| Async `CompletableFuture`/executor | Propagate immutable trusted context or supported security context wrapper | Principal/request context lost or leaked across tasks |
| STDIO MCP Server | Host/subprocess trust model, dedicated credentials | No HTTP Bearer principal available |
| Service-token MCP Client | Service identity from token | Never infer end user from prompt text |

### Application-managed context type

```java
public record TrustedToolContext(
        String invocationId,
        String traceId,
        String canonicalServerId,
        String toolName,
        String principalType,
        String subjectRef,
        String clientId,
        String tenantPartition,
        String policyVersion) {}
```

This record is **data constructed after authentication**, never parsed from model-generated JSON. When crossing async boundaries, pass a purpose-built immutable object, never stuffing bearer tokens into objects visible to the model.

**Never read `principalId` from `tools/call.arguments.userId`** for auditing and treat it as the real actor. If a user can supply `"alice"`, the audit becomes false evidence.

## 15. Reliable audit design for side-effecting writes

Good auditing goes beyond a clean schema; it handles write-time failures.

### The dual-write problem

If code does:

```text
1. Write ticket to database -> COMMIT
2. Send audit event to broker -> NETWORK ERROR
```

Result: the ticket exists with **no audit record**. Reversing the order:

```text
1. Send "COMMITTED" audit
2. Write ticket -> ROLLBACK
```

Result: the audit claims an effect occurred when the business write rolled back.

### Transactional outbox

A solid design when tickets and outbox share one transactional database:

```mermaid
sequenceDiagram
    participant S as Tool Service
    participant DB as Business Database
    participant R as Outbox Relay
    participant A as Audit Store

    S->>DB: BEGIN
    S->>DB: Insert ticket
    S->>DB: Insert audit outbox event (same transaction)
    S->>DB: COMMIT
    DB-->>S: Commit succeeded
    R->>DB: Fetch pending audit outbox
    DB-->>R: Event
    R->>A: Append audit (idempotent by eventId)
    A-->>R: Ack
    R->>DB: Mark delivered
```

**Outbox does not magically make everything “exactly once.”** Brokers or relays can redeliver if a crash occurs between append and ack. The audit sink must **deduplicate by `auditEventId`** or process idempotently, and you must monitor delivery lag and pending outbox depth.

### Always record `DENY` decisions too

A denial has **no business transaction** to piggyback an outbox on. Write denials to a dedicated audit store or append-only log under an appropriate fail-safe policy. Have **monitoring and alerts** when the audit sink drops events, especially for high-risk actions.

### When the audit sink fails: fail-open or fail-closed?

| Scenario | Policy choice | Trade-off |
| --- | --- | --- |
| Sensitive transaction tool requiring mandatory audit | **Fail closed** before allowing side effects, or use transactional outbox | Lower availability, preserves accountability |
| Low-risk read tool, sink temporarily unavailable | Controlled degraded mode per policy | Requires alerts and avoiding permanent audit loss |
| Audit sink times out after commit | Never report “business rollback” without verification | Separates business effect from audit delivery state |
| Compliance rule forbids losing any audit | Durable queue/outbox plus alerts on growing backlog | Higher operational/storage overhead and dedup handling |

No single fail-open/fail-closed setting fits every organization. Compliance rules, action tiering, and persistence guarantees must be agreed upfront. **Never flip `businessOutcome=FAILED` just because the audit sink erred after the ticket committed.**

## 16. Protecting audits from leaks and tampering

Audits record permissions, tools, and user actions; they are themselves sensitive data.

### Data to avoid logging

- Access tokens, refresh tokens, Authorization headers, cookies, session secrets.
- Full user prompts, chain-of-thought, system instructions, or internal document contents.
- Arguments containing passwords, card numbers, emails, addresses, or personal profiles.
- Full tool results containing order/customer details.
- Raw `Mcp-Session-Id` or URL queries containing tokens.
- Exception stack traces exposing SQL connection strings or sensitive headers.
- Unvetted `@Tool.description` text.

**Record only the fields needed to satisfy audit goals.** For targets, prefer opaque references, object types, error codes, and de-identified fields per policy.

### Preventing log injection

User- or model-supplied arguments can contain newlines, quotes, JSON fragments, or strings resembling `ALLOWED admin=true`. If concatenated:

```java
// DO NOT use this pattern in production audits.
logger.info("Tool called: " + untrustedToolArguments);
```

Users can inject fake lines into text logs. Use **structured serialization** via a trusted library, escape/validate string fields, and cap byte lengths. Never parse user-influenced log text back into trusted events.

### Tamper resistance and access control

An audit store should enforce:

1. Append-only write permissions for producers; business users cannot edit or delete events.
2. **Audit read permissions** independent of tool invocation permissions.
3. Retention and deletion policies suited to legal duties and data types.
4. Encryption in transit and at rest with proper key management.
5. Synchronized clocks, schema versioning, and unique event IDs.
6. Alerts when the audit pipeline stalls, backlogs grow, or events drop.
7. Integrity controls such as append-only/WORM storage or hash chaining/digital signatures **when properly implemented with sound key management**.

Hash chains only help detect tampering when anchored to a trusted external checkpoint; **never** assume a bare SHA-256 column makes an event immutable. Someone able to edit both data and hashes without an external anchor can rewrite history.

### Privacy and retention

Do not default to “retain forever” on every log. Classify which events to keep, for how long, who may query them, and how to redact or delete per policy. If audits must retain a reference longer than the business record, support revoking or masking identifying links lawfully rather than granting broad read access for investigative convenience.

## 17. Auditing across multiple MCP Servers and multiple tenants

When the Host connects to multiple MCP Servers, never key audits by tool name alone:

```text
orders-mcp  / search
support-mcp / search
```

Those are two distinct tools despite sharing `search`. Identification requires `canonicalServerId` + `originalToolName`, plus `modelVisibleToolName` when aliased. Attach `toolSchemaHash` to spot permission or behavior changes after upgrades.

### Tenant-filtered audit record example

```text
Server: orders-mcp
Actor:  alice (principal from verified JWT)
Tenant: alpha
Tool:   lookup_order_status
Target: order A-1001
Policy: orders-read@2026-11-01
Decision: ALLOW
Outcome: SUCCEEDED
```

A call targeting `A-1001` from a principal in tenant `beta` must be denied at the Server even if the Host advertised the tool to the model. Audits must reflect the **principal's actual tenant** and the **requested target**, never rewriting them to match user arguments.

### Cross-server traces and identity propagation

When an MCP Server calls another service:

- Use a structured correlation/trace ID without logging tokens.
- Record **on whose behalf** the downstream service was actually authorized to act.
- Never forward user identity via self-asserted Client headers treated as trusted without gateway/AS verification.
- Audit decisions at every authoritative service; do not keep only one `ALLOW` record at the gateway.
- If a tool calls multiple downstream services, the final outcome may be `PARTIAL`; never collapse it to `SUCCEEDED`.

### Multiple attempts, one business action

For MCP Client retries, assign `invocationId`/idempotency key to the **logical action**, and a distinct `attemptId` per dispatch. If a tool is not idempotent, audits must explicitly record uncertainty after a lost-response error rather than counting every retry as an independent completed action.

## 18. Timeouts, cancellations, and late events

Audits must capture both **cancellation intent** and **actual effect**.

```text
T0: Client tools/call id=41; invocationId=inv-41.
T1: Server policy ALLOW, begins creating ticket.
T2: Database commits ticket T-504.
T3: Client times out before receiving response.
T4: User clicks "Cancel", Host sends cancellation if SDK supports it.
T5: Server already finished, so cancel cannot roll back.
T6: Reconciliation confirms ticket T-504 still exists.
```

Accurate audit:

```text
AUTHORIZATION_DECIDED = ALLOW
BUSINESS_EFFECT       = COMMITTED
CLIENT_OBSERVATION    = TIMEOUT
CANCEL_REQUESTED      = TRUE
CANCEL_EFFECT         = TOO_LATE_OR_NOT_APPLIED
RECONCILED            = TRUE
```

Wrong audit:

```text
CANCEL_REQUESTED = TRUE
=> OUTCOME=CANCELLED
=> BUSINESS_EFFECT=ROLLED_BACK  # Zero evidence!
```

**Rule:** A Client transport timeout does not undo a Server commit; sending `notifications/cancelled` does not mean the backend stopped. To verify, use idempotency keys, transaction IDs, or status queries through an authorized service.

### Event arrival order does not always match wall-clock order

Audit events may traverse different brokers and reach storage **out of order**. Never sort solely by `recordedAt`; keep `occurredAt`, `eventSequence`, or revisions assigned by a trusted source. For any invocation, derive terminal state via a state machine or reconciler, not simply “last event written wins.”

## 19. Monitoring audit quality with metrics and alerts

These names are **application-layer suggested metrics**, not built-in Spring AI metrics:

| Metric | Meaning |
| --- | --- |
| `mcp_tool_invocations_total` | Tool call count grouped by Server/tool |
| `mcp_authz_decisions_total` | Counts of `ALLOW`/`DENY`/`ERROR` per policy |
| `mcp_tool_outcomes_total` | `SUCCEEDED`/`FAILED`/`BLOCKED`/`PARTIAL`/`UNKNOWN` |
| `audit_events_written_total` | Successfully persisted audit events |
| `audit_events_failed_total` | Failed audit writes |
| `audit_outbox_pending` | Backlog not yet delivered to audit store |
| `audit_delivery_lag_seconds` | Delay from emission to durable storage |
| `audit_reconciliation_pending` | Actions with unverified outcomes |
| `mcp_unknown_business_effect_total` | Count of uncertain side effects |
| `mcp_authz_denials_total` | Signals of anomalous authorization checks |

Never place user IDs, `orderId`, tokens, `invocationId`, or raw session IDs in metric labels, as cardinality explodes and leaks data. Aggregated metrics never replace detailed audit records.

### Suggested alerts

- Sudden spike in `DENY` rate by Server/tool.
- Side-effecting tool executed without a matching `AUTHORIZATION_DECIDED`.
- Audit sink unavailable or outbox backlog exceeding budget.
- `UNKNOWN` items remaining unreconciled for too long.
- Business record committed with no corresponding audit event.
- One invocation producing **two distinct business records** despite sharing an idempotency key.
- Repeated cross-tenant denials from the same client identity.

Distinguish legitimate operational misconfigurations (deploys missing a scope) from malicious behavior. Never jump straight to “attack” solely from `DENY` counts.

## 20. Designing investigative queries and audit access control

Auditing succeeds when authorized personnel can answer:

> “On Nov 28, who requested creating a ticket for order A-1001? Which tool ran? Did policy allow it? Was the ticket actually created? Were there retries or cancellations?”

An ideal investigative query:

```text
lookupAuthorizedAudit(
  targetRef = "order-ref-hashed-1001",
  timeWindow = [2026-11-28T00:00:00Z, 2026-11-29T00:00:00Z],
  eventTypes = [TOOL_PROPOSED, AUTHORIZATION_DECIDED,
                INVOCATION_FINISHED, INVOCATION_RECONCILED]
)
=> group by invocationId
=> show actor and delegated identity (redacted as needed)
=> show server/tool, policy decision, approval, attempts
=> show business effect and reconciliation evidence
```

This is **query pseudocode**, not an out-of-the-box API name. Audit viewing rights require dedicated roles/scopes, optionally constrained by tenant and investigative purpose. Never allow regular users to list every `subjectRef` or all failed authorization attempts in the system.

### Minimum evidence chain

```text
User chat turn
  └─ Model tool proposal (Host audit)
      └─ Approved/blocked by Host policy
          └─ MCP invocation attempt
              └─ HTTP/MCP authenticated principal
                  └─ Server authorization decision
                      └─ Business effect + transaction reference
                          └─ MCP result / timeout / error
                              └─ Reconciliation event if needed
```

If a gap appears in the chain, report **insufficient evidence**—never backfill missing subjects or outcomes by guessing.

## 21. Tool authorization audit test matrix

Run tests on both **MCP Server** and **Host ChatClient**. Use fixtures for `alice` (alpha), `bob` (beta), `ops-alpha` (permitted to create tickets), and a service principal. Fake clocks/audit sinks may control timing, while authorization outcomes and business commits must be verified against real handlers/backends in integration tests.

### Subject and authorization decision group

| ID | Scenario | PASS criteria |
| --- | --- | --- |
| `ACT-01` | Alice calls `lookup_order_status` via `ChatClient` | Audit `subjectRef` matches verified identity |
| `ACT-02` | Service token calls tool | `principalType=SERVICE`; never infers an end user |
| `ACT-03` | Tool called with fake `tenantId` in arguments | Audited tenant is unaffected by untrusted args |
| `ACT-04` | Two Clients share the same JSON-RPC `id` | Invocations stay separated by session/connection |
| `ACT-05` | Authorization Code delegated user context | Logs subject/actor matching real delegation mechanism |
| `AUTH-01` | Alice with `orders:read` reads alpha order | `decision=ALLOW` and matching outcome |
| `AUTH-02` | Alice without `tickets:write` creates ticket | `DENY`, `BLOCKED`, zero ticket records created |
| `AUTH-03` | Bob (beta) reads alpha order | `DENY`, no sensitive target details leaked |
| `AUTH-04` | Policy engine unreachable | `ERROR/INDETERMINATE`, fails closed |
| `AUTH-05` | Tool hidden from `tools/list`, called directly | Server still audits and checks permissions |
| `AUTH-06` | Required approval not granted | `APPROVAL_REQUIRED`, zero side effects |
| `AUTH-07` | Policy version changes between two requests | Each audit records the exact policy version evaluated |
| `AUTH-08` | MCP HTTP request lacks Bearer token | Audits authentication failure; never invents subject |
| `AUTH-09` | Valid token with wrong audience | HTTP rejects; zero handler success |

### Tool and business outcome group

| ID | Scenario | PASS criteria |
| --- | --- | --- |
| `TOOL-01` | Two Servers share a tool name | Audit preserves `canonicalServerId` and original name |
| `TOOL-02` | Host aliases `orders_search` → `search` | Audit links alias to original tool and Server |
| `TOOL-03` | Tool schema changes between releases | Records schema version/hash or flags missing review |
| `TOOL-04` | Read-only tool succeeds | `businessEffect=READ_ONLY` |
| `TOOL-05` | Ticket commits successfully | `businessEffect=COMMITTED` with `recordRef` |
| `TOOL-06` | DB rollback | Audit never falsely logs `COMMITTED` |
| `TOOL-07` | Partial write then downstream error | `PARTIAL` or equivalent with evidence |
| `TOOL-08` | JSON-RPC `error` | `errorLayer=PROTOCOL` and matching error code |
| `TOOL-09` | `CallToolResult.isError=true` | Distinct from HTTP transport error |
| `TOOL-10` | HTTP 200 + tool error | Never logs `SUCCEEDED` solely from HTTP 200 |
| `TOOL-11` | Tool result contains PII | Raw payload omitted from audit |
| `TOOL-12` | Client times out after Server commit | `UNKNOWN` at Client, reconciled to `COMMITTED` |

### Durability, security, and lifecycle group

| ID | Scenario | PASS criteria |
| --- | --- | --- |
| `DUR-01` | Ticket commits while audit broker temporarily fails | Outbox preserves event; zero lost audits |
| `DUR-02` | Outbox relay delivers duplicate event | Audit sink deduplicates by `auditEventId` |
| `DUR-03` | Audit store unavailable during sensitive tool | Failure policy enforced; alert fires |
| `DUR-04` | `DENY` decision lacks business transaction | Denial still durably audited per policy |
| `DUR-05` | Events arrive out of order | Query/reconciler still derives accurate state |
| `DUR-06` | Pending outbox exceeds threshold | Alert fires; delivery lag measured |
| `SEC-01` | Tool arguments contain token/password | Logs/audits leak zero secrets |
| `SEC-02` | Tool description contains newline/JSON injection | Structured logs never emit forged events |
| `SEC-03` | Beta tenant user queries alpha audits | Rejected |
| `SEC-04` | Unauthorized actor attempts to edit/delete audit | Records unchanged; alert raised if needed |
| `SEC-05` | Hashed audit event | Integrity claims hold only with real anchor/key policy |
| `LIFE-01` | Timeout then retry with same idempotency key | Two attempts, one business action |
| `LIFE-02` | Cancel after commit | `CANCEL_REQUESTED` logged; `COMMITTED` effect preserved |
| `LIFE-03` | Late progress notification arrives | Outcome never regresses to `RUNNING` |
| `LIFE-04` | MCP Client/Server restart | Correlations and session partitions stay isolated |
| `LIFE-05` | Async/Reactor context switches threads | Actor stays accurate; never null or mixed user |
| `COMP-01` | Spring AI / MCP Java SDK upgrade | Audit hooks and contracts remain verified |
| `OBS-01` | Audit sink failure or surge of `DENY` alerts | Metrics and alerts trigger accurately |

**Negative tests PASS** when unauthorized calls are properly denied with clear decision audits and zero unauthorized side effects. Never merely assert a log line and skip verifying the database/outbox and audit read permissions.

### Invariants to uphold

```text
Actor identity comes from verified authentication/delegation.
Tool identity = trusted server + original tool name.
Authorization DENY => zero side effects from that invocation.
Authorization ALLOW != execution SUCCEEDED.
HTTP 200 != business effect COMMITTED.
Timeout/cancel request != rollback confirmed.
One business action may span multiple invocation attempts.
Zero raw tokens/secrets in audit payloads.
Never allow cross-tenant audit reads.
Never conclude "no audit" merely because traces were sampled out.
Event idempotency and outbox are verified under retries.
```

## 22. Step-by-step lab procedure

### Step 1 — Pin the environment

Record Spring Boot, Spring AI BOM, MCP Java SDK, transport (`STDIO` or `Streamable HTTP`), negotiated protocol version, model/tool-calling capability, auth mechanism, and MCP Client/Server ownership. Never copy API hooks from another Starter release without checking release notes.

### Step 2 — Prepare seed data and permissions

Create fixtures `A-1001` in tenant `alpha` and `B-1001` in `beta`. User `alice` can read alpha orders, `bob` can read beta orders, and `ops-alpha` can create tickets after approval. Pin policy version `2026-11-01` for stable audits.

### Step 3 — Define the audit schema

Select `auditEventId`, `invocationId`, `attemptId`, `principalType`, `subjectRef`, `tenantPartition`, `serverId`, `toolName`, `decision`, `reasonCode`, `executionOutcome`, and `businessEffect`. Add `schemaVersion` and timestamps. Configure redaction and size limits.

### Step 4 — Wire recording points on the Server

Perform authentication, validation, authorization, and decision recording **before** the business service executes side effects. Record outcomes where commit/rollback evidence exists. For HTTP auth failures, audit at the authentication layer without fabricating a Server-side business decision.

### Step 5 — Add reliable auditing for write tools

Insert the ticket and audit outbox record inside the same transaction when architecture allows. Have the relay use idempotent `auditEventId`s with retry/backoff and backlog alerts. For tools spanning multiple downstream services, track each effect and reconciliation.

### Step 6 — Wire Host correlation

On the Spring AI Host, record model tool proposals, callback selection, approvals, and MCP request correlations. Never emit `BUSINESS_COMMITTED` solely from a model reply. Tool request traces must map to the Server's `invocationId` through a trusted mapping.

### Step 7 — Run valid, denied, and failure scenarios

Exercise `lookup_order_status` success, `create_support_ticket` denial, cross-tenant calls, tool business errors, HTTP timeouts, idempotent retries, and late cancellations. Reconcile audits against the database/outbox.

### Step 8 — Test queries and audit read permissions

Use an authorized auditor account to query by trace, invocation, and time window; test another tenant's account to confirm access is denied. Verify reports contain zero tokens or raw PII.

### Step 9 — Complete the acceptance report

```markdown
# MCP Tool Authorization Audit — Acceptance Report

Environment:
- Spring Boot / Spring AI / MCP Java SDK versions:
- MCP transport and server endpoints:
- Negotiated protocolVersion:
- Chat model and ToolCallback integration:
- Authentication / delegation model:
- Tenant and policy engine:
- Audit sink and retention policy:

Audit contract:
- Schema version:
- Event types:
- Principal and actor source:
- Trusted server/tool identity:
- Policy ID/version:
- Correlation and idempotency keys:
- Decision and outcome enums:
- Business effect verification:
- Redaction and log access:
- Outbox/retry/dedup design:

| Group | IDs | PASS/FAIL/N/A | Evidence |
| --- | --- | --- | --- |
| Actor identity | ACT-01..ACT-05 | | |
| Authorization | AUTH-01..AUTH-09 | | |
| Tool/result | TOOL-01..TOOL-12 | | |
| Durability | DUR-01..DUR-06 | | |
| Audit security | SEC-01..SEC-05 | | |
| Lifecycle | LIFE-01..LIFE-05 | | |
| Compatibility | COMP-01 | | |
| Observability | OBS-01 | | |

Evidence:
- Authenticated/denied tool invocations:
- Audit events with redacted actor, tool and target refs:
- Policy decision + policyVersion:
- Database transaction/outbox evidence:
- Timeout/retry/reconciliation:
- No-token-leak checks:
- Cross-tenant audit read denial:
- ChatClient → ToolCallback → MCP Server trace:

Decision: COMPLETED / NEEDS_WORK
```

**Definition of Done:** every action reconciles **trusted subject**, **MCP Server/tool/target**, **versioned policy decision**, and **verified business outcome**. Denials are recorded, write operations never lose audits on commit, audits leak no credentials/tenants, and uncertain outcomes are reconciled.

## 23. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Logging only “`tools/call` succeeded” | Unknown actor, policy, or side effect | Audit all four pillars |
| Using `clientInfo.name` as user identity | Spoofable and misattributes accountability | Trusted authentication/delegation |
| Using `tenantId` in tool arguments to audit actor | Model/user can self-report another tenant | Derive tenant from principal and Server policy |
| Auditing `ALLOW` only, skipping `DENY` | Loses proof of privilege probes | Audit rejections before execution |
| Treating `ALLOW` as `SUCCEEDED` | False success when backend fails | Separate decision and outcome |
| Treating HTTP 200 as business commit | Tool may return `isError=true` or partial | Verify transaction/result |
| Logging “rolled back” on Client timeout | Backend may have committed | Record `UNKNOWN` and reconcile |
| Counting retries as multiple business actions | Inflates duplicate side-effect counts | Link via invocation/attempt/idempotency refs |
| Writing audit over network only after commit | Events lost on broker outage | Transactional outbox or equivalent durable store |
| Assuming outbox is automatically exactly-once | Relay can deliver duplicates | Deduplicate / idempotent audit consumer |
| Reading principal from `ThreadLocal` in reactive flows | Null or wrong identity | Runtime-appropriate context propagation |
| Relying on AOP on self-invoked services | Skips interceptor/auth | Real enforcement point + integration tests |
| Logging raw prompts/arguments/tokens | Leaks secrets or PII | Redaction, field allowlists, size caps |
| Hashing guessable IDs and assuming anonymity | Vulnerable to brute-force reversal | Controlled opaque refs/tokenization |
| Hashing events and claiming tamper-proof | Someone editing both hash and data can forge | Append-only + trusted anchor/key policy |
| Letting every user read audits to self-check | Exposes other tenants' history/metadata | Separate audit read authorization |
| Sharing audit identity across same-named tools on two Servers | Misidentifies Server in investigations | Canonical server ID + original tool name |
| Treating sampled traces as audits | Drops invocations silently | Independent durable audit pipeline |
| Ignoring late-arriving events | Regresses state backward | Sequencing/reconciliation |
| Not alerting on audit backlog | Blind to missing audit events | Metrics/alerts and operational runbooks |

## 24. Self-check questions

1. Why is an HTTP `200` log insufficient to prove `create_support_ticket` succeeded?
2. Which audit fields answer “who, which tool, what permission decision, what outcome”?
3. When `ChatClient` uses one service token for multiple users, how should `subject` and `clientId` be recorded?
4. Why is `tenantId` in tool arguments not a trusted identity source?
5. How does `AuthorizationDecision=ALLOW` differ from `ExecutionOutcome=SUCCEEDED`?
6. What must audits record when the policy engine cannot evaluate permissions?
7. Why must `DENY` requests also be audited despite having zero side effects?
8. How do JSON-RPC request ID, invocation ID, attempt ID, and idempotency key differ?
9. If the Server times out after a database commit, what should the Host record before reconciliation?
10. How does an outbox solve dual-write failures, and why can a relay still create duplicates?
11. How does `CallToolResult.isError=true` differ from JSON-RPC `error` and HTTP 401?
12. Why must a `search` tool include the Server ID in audits?
13. When the Client sends a cancellation after commit, can `ROLLED_BACK` be logged?
14. How do you prevent tool arguments containing newlines/JSON from forging log entries?
15. Why is hashing a small/guessable ID not truly anonymous?
16. How do you verify Method Security/AOP actually runs on MCP Server handlers?
17. Where must WebFlux/async auditing retrieve principals to avoid mixing users?
18. When should a system fail closed if the audit sink is unavailable?
19. Why does trace sampling not replace durable auditing?
20. Which tests prove audit records both support investigations and leak zero cross-tenant information?

**Key takeaway:** in **Spring AI MCP**, auditing must anchor at the **MCP Server authorization and execution point**, while linking intent from `ChatClient`. Record the **authenticated subject**, **target Server/tool/object**, **policy decision**, and **evidenced outcome/side effect**. Never treat `ALLOW`, HTTP `200`, model output, timeouts, or cancellations as business conclusions. Protect audit records like sensitive data, apply correlation/idempotency and durable persistence, and test every `ALLOW`, `DENY`, `ERROR`, `PARTIAL`, and `UNKNOWN` path.
