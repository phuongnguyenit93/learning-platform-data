# Designing Structured Logs and Redacting Sensitive Data

## Lesson Goal

In the **Observability and Performance Optimization** chapter of the **SPRING_AI_MCP** module, this lesson guides you through designing **structured logging** for Spring AI applications using the Model Context Protocol, while preventing sensitive data from leaking through logs, traces, audits, metrics, and telemetry collection systems.

Spring AI lets a `ChatClient` application connect to MCP Clients/Servers to use **tools, resources, and prompts** under a unified contract; applications can also choose STDIO or HTTP transports, execute tools with different permissions, and handle errors. In production, we need to know *which tool was called, from which server, how long it took, and where it failed* **without logging raw user prompts, access tokens, tool arguments, tool results, customer data, or internal information**.

After this lesson, you will be able to:

1. Distinguish **structured application logs, distributed traces, metrics, security audits, and business data**; decide which need long-term retention and which should not be collected.
2. Design **a JSON event schema with an allowlisted set of fields** covering `initialize`, `tools/list`, `tools/call`, `resources/read`, `prompts/get`, and key `ChatClient` milestones.
3. Attach **`traceId`, `spanId`, `requestId`, `sourceId`, and tool identifiers** to correlate the Host → MCP Client → MCP Server → service flow, without confusing correlation IDs with identities or credentials.
4. Classify **PII, secrets, prompts, tool inputs/outputs, exceptions, resource contents, HTTP headers, and session IDs** under a logging policy.
5. Apply **field allowlisting before logging**, using masking/redaction and pseudonymization as secondary layers; explain why a regex alone is insufficient.
6. Use Java/SLF4J/MDC and typed log event models to emit consistent messages, bound values/lengths, and avoid serializing entire entities.
7. Prevent **MDC leakage** across asynchronous requests, Reactor/WebFlux, and connection pools; never assume `ThreadLocal` follows requests across every scheduler.
8. Protect STDIO stdout, Streamable HTTP/SSE, MCP error paths, and model/provider telemetry from data exposure.
9. Monitor performance and cost using **histograms, counters, error rates, tokens, and latency**, without turning metric labels into a personal data store.
10. Design tests and incident response workflows for when a token or PII leaks into a logging system.

**Running example:** A Spring AI Host connects to two MCP Servers: `orders-prod` and `knowledge-prod`. A user asks: “Has order ORD-1001 been delivered?” The model may call `get_order_status`, then synthesize the answer from the tool result. We need to trace this flow **without logging shipping addresses, phone numbers, emails, prompts containing PII, bearer tokens, or document bodies**.

> **Version note:** Spring Boot Actuator/Micrometer Tracing configuration, Logback JSON encoders, Spring AI observation/span names, MCP SDK callbacks, and `structuredContent` support vary across releases. Java examples use **Java 17+ and SLF4J 2.x** where specified; collector/encoder configurations are described architecturally and must be verified against your actual dependencies. Do not claim that enabling a single `logging.*` property automatically produces JSON logging or automatically redacts prompts/tool results. These examples are not production-tested deployment commands.

## 1. Logging Is an Observability Tool, Not a Conversation Archive

An easy-to-write but high-risk debugging habit:

```java
// NOT RECOMMENDED: raw prompts and raw results may contain secrets.
logger.info("Chat prompt={}", prompt);
logger.info("MCP result={}", toolResult);
logger.error("MCP call failed, request={}", request, error);
```

These statements create multiple problems:

- `prompt` may contain personal names, addresses, health information, or tenant data.
- `toolResult` may contain `content[].text`, `structuredContent`, attachments, and data from other systems.
- `request.toString()` may accidentally print `arguments` or tokens inside transport headers.
- `error.getMessage()` / stack traces may contain internal URLs, credentials, payloads, or SQL queries.
- Logs are often **replicated** across files, collectors, cloud dashboards, backups, and alerting systems, expanding who can see the data.

**The goal of logging is not to record the most data, but to answer operational questions with the least sensitive data.**

### Four Sources of Observability Information

| Type | Question Answered | Permitted Examples | Should Not Be Stored by Default |
| --- | --- | --- | --- |
| **Application log** | Did a specific event happen? | `tool_call_completed`, `sourceId`, `durationMs`, `outcome` | Raw prompt, tool result, request body. |
| **Distributed trace** | Which call caused latency or an error? | Span `mcp.tool.call` and parent/child links | Full arguments or responses inside span attributes. |
| **Metric** | How are system trends evolving? | Call counts, error rates, p95/p99 latency | Email, user ID, or order ID as labels. |
| **Security/audit log** | Who performed an authorized action and what happened? | Controlled actor reference, action, decision, object reference when needed | Access tokens, credentials; business data unnecessary for audit. |

**Audit is not synonymous with application log.** For write operations such as refunds, audits may require durable storage, restricted read access, and immutable evidence; debug logs may have a short TTL. Never use an arbitrary log stream as an accounting ledger or transaction proof.

## 2. Map of Logging Points in Spring AI and MCP

```mermaid
flowchart TD
    U["Authenticated User"] --> H["Spring AI Host / ChatClient"]
    H --> M["Model backend"]
    M -->|"Tool selection / tool call proposal"| H
    H --> C["MCP Client"]
    C -->|"JSON-RPC tools/call"| S["MCP Server"]
    S --> B["Business service / database"]
    B --> S
    S -->|"CallToolResult"| C
    C --> H
    H -->|"Final answer"| U
    H -. "Safe events" .-> O["Telemetry pipeline"]
    C -. "Safe events" .-> O
    S -. "Safe events" .-> O
    O --> L["Logs"]
    O --> T["Traces"]
    O --> K["Metrics"]
```

A request asking “where is the order?” may produce this sequence of events:

```text
chat_request_started
  → mcp_connection_ready
  → mcp_tool_dispatch_started
  → mcp_tool_dispatch_completed
  → chat_model_response_completed
chat_request_completed
```

A system **does not need to log the entire conversation** to measure latency, identify a failing MCP Server, or verify whether a tool ran.

### Pinpointing the True Source of Failure

A failure may originate from:

- **Transport:** STDIO process exit, HTTP 401/415, broken SSE stream.
- **JSON-RPC/MCP:** invalid method, protocol negotiation failure, or invalid params.
- **Tool business logic:** `CallToolResult.isError=true` or insufficient permissions.
- **Model/provider:** timeout, quota exhaustion, or unsupported tool calling.
- **Host orchestration:** missing `ToolCallback`, wrong source routing, or broken fallback.

If logs only say `"Something went wrong"`, diagnosis is very hard. If logs capture **the entire request/response**, data leakage risk is far too high. The solution is an **event taxonomy with clear error codes and sources, paired with minimal payloads**.

## 3. Classifying Data Before Defining Log Fields

Every proposed log field must answer: **“Why is this field needed, could it be PII/secret, who reads it, and how long is it retained?”**

| Data | Example | Default Policy |
| --- | --- | --- |
| Allowlisted MCP method name | `tools/call` | Safe to log as a normalized enum/name. |
| Registered public tool name | `get_order_status` | Safe to log after verifying against a trusted catalog. |
| Internal source/connection alias | `orders-prod` | Safe to log using an ID free of secret hostnames. |
| Normalized outcome/error category | `SUCCESS`, `TIMEOUT`, `DENIED` | Safe to log. |
| Duration, byte counts, token counts | `durationMs=48`, `outputTokens=120` | Safe to log if aligned with policy. |
| Trace/span IDs | System-generated strings | Safe to log after validation; **not credentials**. |
| JSON-RPC `id` | `51` | Useful for session-level correlation; bound length if string. |
| Principal/tenant | Real actor and tenant | Use an internal reference or pseudonymous ID per policy; never log name/email. |
| `orderId`, `ticketId` | Business identifiers | May be sensitive; log references only when truly needed and access-controlled. |
| User prompt, model messages | Questions with names, personal details | **Do not capture by default**. |
| MCP tool `arguments` | Addresses, ticket contents, keys | **Do not log raw**; optionally log approved traits like input size. |
| MCP `content`/`structuredContent` | Tool outputs and documents | **Do not log raw**; optionally log content type/size. |
| Resource/prompt text | Internal docs, prompt templates | **Do not log raw**. |
| HTTP `Authorization`/cookies | Bearer tokens, session credentials | **Do not log**. |
| `Mcp-Session-Id`, query auth code | Can correlate or access sessions | Do not log raw; optionally log an HMAC/hashed reference when appropriate. |
| Exception message/stack | May contain URLs, tokens, data | Log only a classified error code; send stack traces to a protected channel only when truly needed. |
| OAuth token claims | `sub`, `aud`, `scope` | Do not log raw tokens; log only policy outcomes, sources, or approved pseudonyms. |
| File paths, env vars | Internal paths, credentials | Do not log verbatim if they reveal system layout or secrets. |

An `orderId` that does not look like an email can still identify a customer. **Never equate “does not match a PII regex” with “safe to publish.”**

### Data Minimization Rule

If the operational question is “how many times did the tool time out?”, log:

```json
{
  "event": "mcp.tool.call.completed",
  "sourceId": "orders-prod",
  "tool": "get_order_status",
  "outcome": "TIMEOUT",
  "durationMs": 1500
}
```

You do not need:

```json
{
  "prompt": "Order from Nguyen Thi...",
  "authorization": "Bearer ....",
  "arguments": {"orderId":"ORD-1001","customerEmail":"..."},
  "toolResult": {"customerPhone":"..."}
}
```

The second block is an **anti-pattern**, not a recommended logging template.

## 4. Designing a Stable JSON Log Schema

Structured logging means **every event has consistent keys and types**, rather than free-form strings requiring regex parsing.

An illustrative safe event:

```json
{
  "timestamp": "2026-11-28T15:45:00.120Z",
  "severity": "INFO",
  "service": "orders-mcp-server",
  "environment": "test",
  "event": "mcp.tool.call.completed",
  "schemaVersion": 1,
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "sourceId": "orders-prod",
  "transport": "streamable_http",
  "mcpMethod": "tools/call",
  "tool": "get_order_status",
  "outcome": "SUCCESS",
  "durationMs": 48,
  "responseBytes": 180
}
```

This is an **application-defined schema**, not a mandatory MCP or OpenTelemetry format. `traceId`/`spanId` are sample values shaped like tracing IDs, not a real trace.

### Minimum Fields to Standardize

| Field | Type | Rationale |
| --- | --- | --- |
| `timestamp` | ISO 8601 UTC string | Time ordering and investigation; avoids timezone ambiguity. |
| `severity` | Enum | Filtering INFO/WARN/ERROR. |
| `service` | String from trusted config | Distinguishes Host, MCP Server, and collector. |
| `environment` | Enum/ID | Prevents mixing dev/test/prod. |
| `event` | Enum/fixed name | Stable aggregation; never let user input dictate event names. |
| `schemaVersion` | Number | Manages log format evolution. |
| `traceId`, `spanId` | Tracer-managed IDs | Links event chains. |
| `sourceId` | MCP Server alias | Distinguishes identically named tools across servers. |
| `transport` | Enum | Isolates STDIO vs. HTTP. |
| `mcpMethod`, `tool` | Canonical method/tool | Identifies the operation without arguments. |
| `outcome` | Enum | Success, validation error, denied, timeout, etc. |
| `durationMs` | Number | Measures duration without parsing `"48ms"` strings. |
| `errorCode` | Enum on error | Separates transport, protocol, and business failures. |

**Field names are an internal contract.** Do not rename `durationMs` to `elapsed` or turn numbers into strings across environments; dashboards and alerts may depend on the schema.

### Explicit Formatting Rules

- `timestamp` uses UTC with an explicit offset, such as trailing `Z`.
- Durations are numbers with the unit in the field name: `durationMs`.
- Byte counts are non-negative integers: `requestBytes`, `responseBytes`.
- `outcome` only comes from an allowlist such as `SUCCESS`, `ERROR`, `DENIED`, `TIMEOUT`.
- Optional fields may be omitted when unknown; **never fabricate `0`** when no measurement exists.
- Log structures do not auto-capture request bodies for “easier debugging.”
- Backend error codes must be mapped to **safe internal codes** with bounded cardinality.

## 5. Distinguishing Log Schema from MCP JSON-RPC Schema

An MCP message looks like:

```json
{
  "jsonrpc": "2.0",
  "id": 51,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "ORD-1001"
    }
  }
}
```

**Never log the raw JSON-RPC body** just because it is already JSON. Structured logging does not mean “serialize every object to JSON.” A log event is **a new object with carefully chosen fields**, not a copy of the protocol message.

Corresponding log example:

```json
{
  "event": "mcp.tool.call.started",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "sourceId": "orders-prod",
  "mcpMethod": "tools/call",
  "tool": "get_order_status",
  "requestSizeBytes": 146
}
```

**`requestSizeBytes` only illustrates a measurement.** Compute actual byte length at the transport layer if needed, rather than guessing from Java UTF-16 string length.

### Tool Results Must Not Be Logged Raw Either

```json
{
  "jsonrpc": "2.0",
  "id": 51,
  "result": {
    "content": [
      {"type":"text","text":"Delivered to customer's private address."}
    ],
    "structuredContent": {
      "deliveryStatus":"DELIVERED",
      "customerEmail":"demo.user@example.invalid"
    },
    "isError":false
  }
}
```

This is **dummy data**, yet it illustrates the risk: if you only redact `content[].text` and log `structuredContent`, the email still leaks.

Safer log:

```json
{
  "event": "mcp.tool.call.completed",
  "tool": "get_order_status",
  "outcome": "SUCCESS",
  "resultContentTypes": ["text", "structured"],
  "resultSizeBytes": 246
}
```

Different MCP SDK releases may support different content blocks; byte/size measurements should rely on the wire representation or a consistently implemented definition rather than assuming objects are always serializable.

## 6. Decoupling Logging Architecture from the Business Data Path

```mermaid
flowchart TD
    B["MCP transport / handler / ChatClient"] --> P["Safe telemetry producer"]
    P --> A["Allowlist fields + classify & bound values"]
    A --> J["Structured JSON encoder"]
    J --> Q["Bounded async logging queue / collector"]
    Q --> S["Logs, traces, metrics stores"]
    S --> R["RBAC + retention + audit access"]
    B -. "Do not take this path" .-> N["Raw headers, prompt, result, secrets"]
```

A **safe telemetry producer** should be responsible for:

1. Accepting **verified typed fields**, such as a `ToolOutcome` enum.
2. Rejecting or dropping fields outside the allowlist.
3. Bounding string lengths and collection sizes.
4. Separating performance metadata from user data.
5. Normalizing source/tool names from a trusted catalog.
6. Masking/pseudonymizing actors when audits genuinely require them.
7. Passing a **sanitized event** to the JSON encoder, never raw requests.
8. Having a protective fallback policy if the logging pipeline fails; **never fall back to a raw debug dump**.

**A JSON encoder only guarantees formatting.** It is not a data-loss-prevention (DLP) engine and will not automatically detect all secrets.

## 7. Java: Defining Safe Events as Typed Records

Designing an object that only holds permitted fields is far less error-prone than a free-form logger accepting `Object...`.

```java
package com.example.mcp.observability;

import java.time.Instant;

public record SafeToolLogEvent(
        Instant occurredAt,
        String traceId,
        String sourceId,
        String toolName,
        Transport transport,
        Outcome outcome,
        long durationMs,
        ErrorCode errorCode) {

    public enum Transport {
        STDIO, STREAMABLE_HTTP, LEGACY_SSE
    }

    public enum Outcome {
        SUCCESS, DENIED, VALIDATION_ERROR,
        BUSINESS_ERROR, TIMEOUT, TRANSPORT_ERROR
    }

    public enum ErrorCode {
        NONE, INVALID_ARGUMENTS, ACCESS_DENIED,
        TOOL_FAILURE, UPSTREAM_TIMEOUT, MCP_DISCONNECTED
    }

    public SafeToolLogEvent {
        if (occurredAt == null
                || traceId == null || traceId.isBlank()
                || sourceId == null || sourceId.isBlank()
                || toolName == null || toolName.isBlank()
                || transport == null || outcome == null
                || errorCode == null || durationMs < 0) {
            throw new IllegalArgumentException(
                    "Invalid safe logging metadata");
        }

        if (traceId.length() > 128
                || sourceId.length() > 80
                || toolName.length() > 120) {
            throw new IllegalArgumentException(
                    "Logging metadata too long");
        }
    }
}
```

**Benefit of a typed record:** Because there are no `arguments`, `prompt`, `rawResult`, `accessToken`, or `customerEmail` fields, it is very hard to log those values accidentally through this path.

Still, `String` fields such as `toolName` must come from **trusted sources**:

- `sourceId` is an internal alias from the client/server registry, not a URL sent by the model.
- `toolName` must match an approved entry in the tool catalog.
- `traceId` is generated by the tracing context, not arbitrary user text.
- `errorCode` is a mapped enum, not a raw exception message.

A record that only checks `length` does not prevent newlines, control characters, or log injection if they slip into `sourceId` or `toolName`. Enforce a **character allowlist** when building from the registry, or encode properly as JSON with strict bounds.

### Adding a Factory to Validate Source and Tool Names

```java
package com.example.mcp.observability;

import java.time.Instant;
import java.util.Set;

public final class SafeLogEventFactory {

    private final Set<String> approvedSources;
    private final Set<String> approvedTools;

    public SafeLogEventFactory(
            Set<String> approvedSources,
            Set<String> approvedTools) {

        this.approvedSources = Set.copyOf(approvedSources);
        this.approvedTools = Set.copyOf(approvedTools);
    }

    public SafeToolLogEvent completed(
            String traceId,
            String sourceId,
            String toolName,
            SafeToolLogEvent.Transport transport,
            SafeToolLogEvent.Outcome outcome,
            long durationMs,
            SafeToolLogEvent.ErrorCode errorCode) {

        if (!approvedSources.contains(sourceId)
                || !approvedTools.contains(toolName)) {
            throw new IllegalArgumentException(
                    "Unregistered source or tool");
        }

        if (!traceId.matches("[a-zA-Z0-9-]{1,128}")) {
            throw new IllegalArgumentException(
                    "Invalid trace reference");
        }

        return new SafeToolLogEvent(
                Instant.now(),
                traceId,
                sourceId,
                toolName,
                transport,
                outcome,
                durationMs,
                errorCode);
    }
}
```

**This snippet illustrates policy:** `approvedTools` may need to be a set of **`(sourceId, toolName)` pairs** rather than two independent sets, since two MCP Servers might both advertise a tool named `search` with different permissions. In real implementations, look up the registered **`ToolCatalogEntry`** and pull the tool name and `sourceId` from that entry instead of trusting free-form arguments.

`Instant.now()` is only a convenience for the example. To write deterministic unit tests for timestamps or test clock skew, **inject a `Clock`** into the factory rather than asserting against live wall-clock time.

## 8. Java: Emitting Structured Logs via SLF4J 2.x

SLF4J 2.x offers a fluent logging API with key–value pairs. Illustrative code:

```java
package com.example.mcp.observability;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SafeEventLogger {

    private static final Logger LOG =
            LoggerFactory.getLogger(SafeEventLogger.class);

    public void completed(SafeToolLogEvent e) {
        LOG.atInfo()
                .addKeyValue("event", "mcp.tool.call.completed")
                .addKeyValue("schemaVersion", 1)
                .addKeyValue("timestamp", e.occurredAt().toString())
                .addKeyValue("traceId", e.traceId())
                .addKeyValue("sourceId", e.sourceId())
                .addKeyValue("tool", e.toolName())
                .addKeyValue("transport", e.transport().name())
                .addKeyValue("outcome", e.outcome().name())
                .addKeyValue("durationMs", e.durationMs())
                .addKeyValue("errorCode", e.errorCode().name())
                .log("MCP tool invocation completed");
    }
}
```

**Crucial point:** `addKeyValue(...)` is a structured API on the logger side, but **whether output actually renders as a JSON object depends on the logging backend, encoder, and appender**. In Spring Boot/Logback, configure an encoder/layout supported by your running version, select the desired fields, and inspect actual output. Never claim that “using `addKeyValue` automatically gives JSON.”

### What the Backend Configuration Must Guarantee

- Key–value data is emitted as typed fields; `durationMs` stays numeric.
- MDC `traceId/spanId` are included when present without emitting conflicting duplicates.
- Exception stack traces **do not dump raw messages containing secrets by default**.
- The appender/encoder preserves Unicode using UTF-8.
- Size, queue, rollover, and retention limits are configured per environment.
- HTTP bodies, request headers, and model prompts are never captured outside policy.

If your project uses SLF4J 1.x or another logging facade, use an equivalent adapter; do not copy the `atInfo()` API if your dependency does not support it.

## 9. Never Pass Raw Objects to the Logger

A dangerous anti-pattern:

```java
// Anti-pattern: object toString/serialization can leak data.
LOG.info("MCP request={}", request);
LOG.info("MCP result={}", result);
LOG.info("User context={}", context);
LOG.debug("Headers={}", headers);
```

These objects can change shape across SDK versions. Today `toString()` prints only the method; tomorrow a dependency upgrade might include `arguments` or `Authorization`.

Replace with a typed projection:

```java
// Illustrates an authorized instrumentation point.
SafeToolLogEvent event = eventFactory.completed(
        traceId,
        catalogEntry.sourceId(),
        catalogEntry.remoteName(),
        SafeToolLogEvent.Transport.STREAMABLE_HTTP,
        SafeToolLogEvent.Outcome.SUCCESS,
        48,
        SafeToolLogEvent.ErrorCode.NONE);

safeEventLogger.completed(event);
```

`catalogEntry` is an application-defined object holding trusted metadata. **Never** take `sourceId`/`remoteName` straight from unverified prompt content or tool results.

### Minimizing at the Source Beats “Redacting Later”

If a raw request enters the logger, encoder, async queue, or collector before being scrubbed at the dashboard, the data may already have been persisted or forwarded elsewhere. **Constructing events containing only safe metadata right at the emission point** is far stronger protection.

## 10. Redaction, Masking, and Pseudonymization in Telemetry

These three terms are not interchangeable:

| Mechanism | Example | Purpose | Limitation |
| --- | --- | --- | --- |
| **Field removal** | Omit `customerEmail` | Reduces data collected. | Requires an allowlist schema and review process. |
| **Redaction** | `[REDACTED_SECRET]` | Hides the original value. | Can reveal the existence of a field unnecessarily. |
| **Partial masking** | `***-***-1234` | Identifies a record in an approved workflow. | Remaining characters may still be identifying. |
| **Pseudonymization** | `actorRef=anon-...` | Links events per actor without keeping name/email in logs. | Re-identifiable via mappings/keys and auxiliary data. |
| **Aggregation** | `error_count=17` | Tracks trends. | Loses per-request detail while reducing sensitive data. |

**Never hash emails or phone numbers with plain SHA-256 and call them anonymous.** Those inputs come from predictable domains; an attacker can hash a dictionary and match them. When you need a stable correlation handle, consider **HMAC with a separately managed secret key** or a controlled tokenization service. Even then, the output may still count as personal data under policy or regulation.

### When Is an Actor Reference Needed?

- **Metrics:** almost never; keep label cardinality low.
- **Application logs:** `traceId` is often enough.
- **Security audit:** may require a trusted actor/workload reference for investigations.
- **Sensitive transactions:** usually require a dedicated audit record and business evidence, never full credentials.

Do not collapse all these needs by dumping email or user ID into every log.

## 11. Java: Pseudonymous Actor References via HMAC

Suppose an application needs to correlate actor activity in a restricted audit trail without logging raw email/`subject`. HMAC produces a value not easily guessed via dictionary lookup while the key stays protected.

```java
package com.example.mcp.observability;

import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ActorReferenceEncoder {

    private final byte[] keyBytes;
    private final String keyVersion;

    public ActorReferenceEncoder(
            byte[] keyBytes,
            String keyVersion) {

        if (keyBytes == null || keyBytes.length < 32
                || keyVersion == null || keyVersion.isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid audit reference configuration");
        }

        this.keyBytes = keyBytes.clone();
        this.keyVersion = keyVersion;
    }

    public String encode(String trustedActorSubject) {
        if (trustedActorSubject == null
                || trustedActorSubject.isBlank()) {
            throw new SecurityException(
                    "Missing verified subject");
        }

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(keyBytes, "HmacSHA256"));
            byte[] digest = mac.doFinal(
                    trustedActorSubject.getBytes(
                        StandardCharsets.UTF_8));

            // Illustrative example; reference length and format
            // must be evaluated against collision risk and policy.
            return "v" + keyVersion + "-"
                    + HexFormat.of().formatHex(digest, 0, 16);
        } catch (Exception ex) {
            throw new IllegalStateException(
                    "Unable to compute audit reference");
        }
    }
}
```

**Production limitations and requirements:**

1. `trustedActorSubject` must come from an **authenticated security context**, never from `tools/call.arguments.userId`.
2. The HMAC key must come from a secret manager with its own lifecycle; **never hardcode it in source code or logs**.
3. Plan key rotation and decide whether old and new reference versions must remain linkable.
4. Apply domain separation/tenant scoping when the same `subject` spans systems—for example, include service/issuer/tenant in the HMAC input per an approved rule.
5. Truncating to 16 bytes in the example is illustrative; choose a length suited to your scale and collision risk.
6. Pseudonymization **does not exempt you from privacy regulations**; stored mappings or combined attributes can still enable re-identification.
7. Never use the HMAC output as a **credential or authorization grant**. It is strictly a telemetry reference.
8. If reference encoding fails, **never fall back to logging the raw actor**.

## 12. Regex Scrubbers Are a Fallback Guardrail, Not a Security Contract

A filter can recognize patterns like `Bearer ...`, emails, or prefixed API keys. Yet regex cannot serve as your sole line of defense:

- Secrets may be random strings with no recognizable prefix.
- Credentials can hide inside nested JSON, URLs, headers, exceptions, or Base64.
- Emails and phone numbers span many international formats and Unicode characters.
- Payloads can be split across log lines or SSE chunks.
- Raw logging already occurred **before** any collector filter ran.
- Leaks inside binary images, PDFs, or stack dumps are not solved by text regexes.

### A Better Priority Order

1. **Do not collect** unnecessary data.
2. **Apply a typed field allowlist** right at the producer.
3. **Mask/pseudonymize** permitted fields that remain sensitive when needed.
4. **Scrub by pattern** as a fallback layer in the encoder/collector.
5. **Scan stored data and enforce access control and retention**.
6. **Run regression tests** whenever adding a tool, provider, or logging dependency.

A scanner reporting “no secrets detected” does not prove your logs contain no PII.

## 13. Correlation: `traceId`, `spanId`, `requestId`, and `commandId`

A chat request may involve:

```mermaid
sequenceDiagram
    participant U as User
    participant H as Host ChatClient
    participant M as Model backend
    participant C as MCP Client
    participant S as MCP Server
    participant D as Business service
    U->>H: Question
    H->>M: Model request
    M-->>H: Tool call proposal
    H->>C: MCP call
    C->>S: tools/call
    S->>D: Authorized operation
    D-->>S: Result
    S-->>C: CallToolResult
    C-->>H: Safe result
    H->>M: Vetted tool observation
    M-->>H: Final answer
    H-->>U: Response
```

Each identifier should serve a distinct purpose:

| ID | Scope | Must Not Be Confused With |
| --- | --- | --- |
| `traceId` | An execution flow across components. | User ID, session token, idempotency key. |
| `spanId` | One unit of work within a trace. | JSON-RPC request ID. |
| JSON-RPC `id` | Matches request/response on a protocol connection. | Business command identity. |
| `Mcp-Session-Id` | MCP transport session lifecycle where applicable. | Credential, authenticated principal. |
| `actionIntentId`/idempotency key | A business intent needing deduplication. | Trace/span ID or write permission. |
| `tenantRef`/`actorRef` | Controlled audit identifier. | Raw tenant/user or bearer credential. |

**Never use `traceId` as an authorization token.** Tracing context can be sent by a client via HTTP headers like `traceparent`; it is observability metadata, not trustworthy for granting access.

### Propagate Trace Context According to Transport

- **HTTP:** Use W3C Trace Context propagation when supported by components and instrumentation; never copy tokens into baggage.
- **STDIO:** Has no default HTTP headers; use protocol/SDK-appropriate context/metadata mechanisms, or correlate client/server via safe references. Never claim an `MDC.traceId` automatically crosses a process boundary.
- **JSON-RPC:** The request ID helps match messages on a connection, but does not replace distributed tracing across multiple requests and downstream calls.
- **Async tasks:** If context propagation breaks, you may only get disconnected local traces/spans; treat that as a measurable gap rather than guessing links by timestamp proximity.

**Baggage can propagate to many downstream services.** Never put emails, phone numbers, sensitive raw tenant IDs, or access tokens into baggage.

## 14. Spring Boot, Micrometer, and OpenTelemetry: Three Responsibilities

A typical observability stack includes:

- **SLF4J + Logback**: application logging; the backend/encoder controls formatting and sinks.
- **Micrometer Observation/Tracing**: creates and manages observation/span context when instrumented accordingly.
- **OpenTelemetry/collector/tracing backend**: collects and stores traces, metrics, and logs via your deployment pipeline.

**Do not assume Spring AI or MCP automatically emits spans with specific names.** Observation conventions, token usage instrumentation, and metric names depend on Spring AI, Spring Boot, SDK, and provider versions and configuration.

### What Should Be Measured?

| Stage | Suggested Event/Metric | Scope |
| --- | --- | --- |
| MCP connection | `mcp.client.connection.init` | Handshake/lifecycle. |
| MCP catalog retrieval | `mcp.client.catalog.fetch` | `tools/list`, schema refresh. |
| Tool dispatch | `mcp.client.tool.call` | Sending request, awaiting response. |
| MCP server execution | `mcp.server.tool.execute` | Validation, authorization, business latency. |
| Resource read | `mcp.server.resource.read` | Resource access timing. |
| Prompt retrieval | `mcp.server.prompt.get` | Prompt access timing. |
| Model request | `springai.model.call` | Model latency/tokens per instrumentation. |
| Tool result → model | `host.tool.observation.map` | Mapping/filtering latency. |
| Final answer | `host.response.deliver` | Overall response latency. |

These names are **custom illustrative conventions**, not guaranteed default Spring AI span names.

### Separating Wall-Clock Time from Inner Stages

If `ChatClient` takes 2.5 seconds while the MCP tool takes 70 ms, optimizing only the tool barely improves total latency. Conversely, if `tools/list` is re-invoked on every chat request and takes 600 ms, caching the catalog or managing client lifecycle helps noticeably.

Structured logging and tracing should let you break down:

```text
chat total latency
  = model planning
  + MCP/tool/network/wait
  + model synthesis
  + host orchestration overhead
```

This is a simplified analytical model; when operations run concurrently, the sum of span durations can **exceed wall-clock latency**. Never sum arbitrary span durations to report user wait time.

## 15. MDC in Servlets and the Context Leak Problem

SLF4J MDC typically relies on thread-bound context. In synchronous Servlet flows, you can add trace-related fields for the duration of a request, provided you **clear them when done**.

### Example of Scoped MDC with Cleanup

```java
package com.example.mcp.observability;

import org.slf4j.MDC;

public final class MdcScopeExample {

    public void logToolOperation(
            String safeTraceId,
            String approvedSourceId,
            Runnable operation) {

        // Caller verified both values are safe metadata.
        try (MDC.MDCCloseable trace =
                     MDC.putCloseable("traceId", safeTraceId);
             MDC.MDCCloseable source =
                     MDC.putCloseable("sourceId", approvedSourceId)) {

            operation.run();
        }
    }
}
```

`MDCCloseable` restores state by removing the key when the scope closes per the MDC API. However, this **does not automatically propagate into async callbacks**, and if caller code already set the same MDC key earlier, understand how closing the scope behaves; manage the full lifecycle carefully to avoid collisions.

### Anti-Pattern: Mutable “Current User” Singleton

```java
// WRONG: singleton shared across concurrent requests.
public class UnsafeLogContext {
    private String currentUserEmail;

    public void setCurrentUserEmail(String value) {
        this.currentUserEmail = value;
    }
}
```

Another request can overwrite this state. **Never store the current user/tenant in a mutable singleton**, never hold raw PII in MDC, and never rely on `ThreadLocal` outside lifecycles guaranteed by the framework.

### MDC Is Not a Credential Store

Never place `Authorization`, refresh tokens, session cookies, API keys, or full request JSON into MDC. Encoders typically **attach MDC to every log event** on that thread; data inserted once can be duplicated across thousands of lines.

## 16. WebFlux, Reactor, and Asynchronous Processing

In Reactor/WebFlux, an HTTP request can switch schedulers and threads. An `MDC.put(...)` on thread A is **not guaranteed** to hold on thread B; worse, reused thread-pool threads can retain stale context if code fails to clean up.

### Better Design Choices

- Use **Reactor `Context`** or framework/tracing-supported context propagation to carry metadata across reactive chains.
- Build a typed `SafeTelemetryContext` holding verified `traceId`/`sourceId` and pass it **explicitly** into handlers/services where possible.
- Instrument async segments with proper spans/observations; never assume Servlet `SecurityContextHolder` carries over into Reactor.
- Do not use `InheritableThreadLocal` as a general solution for thread pools.
- Write concurrent tests with two tenants to prove **traces and actor references never cross-contaminate**.
- Ensure cancellations and timeouts clean up context and emit no logs after a request changes ownership.

### Reactor Context Pseudocode

```text
onMcpRequest(request, verifiedTransportContext):
  safeContext = {
      traceId: currentTraceIdOrNew(),
      sourceId: resolveRegisteredMcpServer(),
      operation: normalizeMcpMethod(request.method)
  }

  return handleRequestWithContext(request, safeContext)
      .contextWrite(ctx -> ctx.put(SAFE_TELEMETRY_KEY, safeContext))
      .doOnError(error -> emitMappedSafeError(safeContext, error))
      .doFinally(signal -> finishSafeSpan(safeContext, signal))
```

This is **pseudocode**, not a built-in MCP Java SDK signature. Do not bind a version-specific `McpRequestContext` directly to Reactor `Context` without verifying compatibility. Never pass `Authentication` objects or raw tokens into the logging context just to extract an actor ID.

### True Correlation Means More Than “Same `traceId`”

If a `traceId` is injected into a prompt by a model, user, or MCP tool result, it is **not trusted trace context**. Obtain trace context from instrumentation or a trusted request boundary, and validate incoming propagation headers if accepted. Never merge requests merely because they share a tool name or occurred close together in time.

## 17. STDIO: Logs Must Never Break the Protocol Channel

In an STDIO MCP Server, stdin/stdout carry JSON-RPC traffic. A `System.out.println("Started")` or a console appender writing logs to stdout can **corrupt framing**.

```text
Correct STDIO:
  stdin  = JSON-RPC requests from MCP Client
  stdout = JSON-RPC responses/notifications to MCP Client
  stderr = diagnostic logs (per safety policy)
```

Broken example:

```text
INFO  Orders MCP started!
{"jsonrpc":"2.0","id":1,"result":{...}}
```

A non-JSON-RPC log line on stdout can cause the MCP Client to raise a parse error.

### Logging Configuration Design for STDIO

- Route **application logs to stderr** or another sink; only the MCP transport writes to stdout.
- Disable or redirect startup banners and stdout console appenders if needed.
- Never use `System.out.println` for debugging inside handlers.
- Never dump raw MCP messages to `stderr`: enforce the field allowlist policy.
- When using JSON logging on stderr, each log event should be one valid JSON object—never mix multiline raw stack traces if the collector expects JSON Lines.
- Restrict permissions on log files/collectors and do not assume STDIO processes live as long as HTTP servers.

**Separating stdout and stderr fixes framing, not privacy.** A secret written to stderr is still a secret leaked to logs.

### Test Scenario

Launch the MCP Server over STDIO from a test client/Inspector, complete the handshake, and invoke a tool; verify:

1. **stdout contains only MCP-framed messages** per the transport.
2. Logs on stderr/the sink contain no prompts, arguments, tokens, or raw entities.
3. Unicode JSON-RPC over stdout suffers no encoding corruption during heavy stderr logging.
4. When server startup fails, the error goes to a controlled diagnostic channel rather than printing an arbitrary banner to stdout.

## 18. Streamable HTTP, SSE, and Header Logging

With Streamable HTTP, an MCP Client sends HTTP requests to `/mcp`, and the server returns JSON or SSE depending on protocol version and request handling.

A log entry should capture **transport and HTTP status**, not raw headers:

```json
{
  "event": "mcp.http.request.completed",
  "transport": "streamable_http",
  "httpMethod": "POST",
  "httpStatus": 200,
  "mcpMethod": "tools/call",
  "outcome": "SUCCESS",
  "durationMs": 83
}
```

Avoid:

```text
Authorization: Bearer <TOKEN>
Cookie: SESSION=<VALUE>
Mcp-Session-Id: <SESSION>
GET /mcp?access_token=<TOKEN>
Raw request/response body: {...}
```

The bracketed strings are **placeholders**, not real secrets.

### HTTP and SSE Precautions

- `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`, and query-string tokens **must not be logged**.
- `Mcp-Session-Id` serves lifecycle management; if needed for correlation, derive a **non-credential session reference** instead of logging the raw ID.
- `traceparent`/`tracestate` require an explicit policy; never treat them as authenticated identity.
- SSE `data:` frames can contain MCP tool results and server-to-client messages; **do not capture the raw event stream** by default.
- Network chunks can split a UTF-8 code point or a field; raw per-chunk scrubbing is **unreliable**.
- If logging must record total stream bytes or latency, use counters/measurements rather than buffering full contents just to log them.
- `Content-Type`/`Accept` can usually be logged via a value allowlist rather than logging all headers.

### Legacy HTTP+SSE

Older systems may use GET `/sse` and a POST message endpoint. Log both directions with **clear event types**, but never log message endpoint URLs that embed session or query secrets. Enforce matching auth and auditing on both the GET stream and POST endpoint.

### Auth Failures and 401/403 Errors

For HTTP authorization failures (missing token, wrong audience, expired), log `AUTHENTICATION_FAILED` or `AUTHORIZATION_DENIED` at the appropriate layer. **Never log the raw JWT** “to see why it returned 401”; log verified issuer/resource references only if truly needed, and never decode an untrusted token to store its claims.

## 19. Logging at MCP Tools, Resources, and Prompts

### 19.1. Tools

Useful events:

```text
mcp.tool.call.started
mcp.tool.call.completed
mcp.tool.call.denied
mcp.tool.call.failed
mcp.tool.call.timed_out
```

Fields to include: canonical `sourceId`, `tool`, `traceId`, `durationMs`, `outcome`, `errorCode`, and approved token/size counters.

Fields to exclude: full `arguments`, `content`, `structuredContent`, credentials, and full business entities.

### 19.2. Resources

`resources/read` can return document text, images, files, or data URIs. Log:

```json
{
  "event": "mcp.resource.read.completed",
  "sourceId": "knowledge-prod",
  "resourceClass": "internal_policy",
  "mimeClass": "text",
  "outcome": "SUCCESS",
  "durationMs": 26
}
```

**Never log the full URI if it contains user IDs, query tokens, or sensitive paths.** Instead, use a registry-normalized **resource template ID or class**. A URI like `kb://customers/employee-42/...` can leak identity even without the body text.

### 19.3. Prompts

`prompts/get` can return messages containing user data. Log the **allowlisted prompt name** and status, not arguments or text:

```json
{
  "event": "mcp.prompt.get.completed",
  "sourceId": "knowledge-prod",
  "promptTemplate": "summarize_order",
  "outcome": "SUCCESS"
}
```

Never assume an MCP field named `messages` is non-sensitive.

### 19.4. Sampling

If the MCP Client supports `sampling/createMessage`, an MCP Server can ask the client to invoke a model. The Host can log metadata:

```json
{
  "event": "mcp.sampling.request.completed",
  "sourceId": "knowledge-prod",
  "outcome": "DENIED",
  "policyReason": "DATA_SCOPE_NOT_APPROVED",
  "durationMs": 4
}
```

Never log raw `sampling.messages`, `systemPrompt`, or `modelPreferences`. `policyReason` should be a safe internal code, not a verbatim explanation containing personal data.

## 20. `ChatClient` and Model Providers: Restricting Prompt/Completion Capture

A Spring AI system may include observations/traces for model calls and tool callbacks. Depending on version, instrumentation may expose options to capture **prompts, completions, inputs/outputs, or tool content**.

**Before enabling them, inspect the actual configuration and review policy**:

- Do model inputs contain user prompts and MCP tool results?
- Under what data-processing terms does the provider store data?
- Does the trace exporter ship span attributes containing content to an external store?
- Are everyone with log/trace read access authorized to see that content?
- Does MCP Server sampling send context from a third-party source?
- Is `ChatClient` memory writing sensitive contents to storage or telemetry?

### Measuring Tokens Without Logging Prompts

Example model invocation event:

```json
{
  "event": "ai.model.call.completed",
  "modelTier": "approved-balanced",
  "outcome": "SUCCESS",
  "durationMs": 920,
  "inputTokens": 1250,
  "outputTokens": 210,
  "toolCallsRequested": 1
}
```

`modelTier` is a Host-configured label and does not need to expose sensitive deployment/provider details. `inputTokens`/`outputTokens` should come from provider/SDK usage metadata **when available**; if unavailable, omit the field or mark `UNAVAILABLE` rather than reporting an estimate as an exact measurement.

**Token counts contain no prompts, yet can still be operationally sensitive**, so they still require access controls and retention policies.

### Costs Span Multiple Steps

A single chat turn can:

1. Call the model to select tools.
2. Call one or more MCP tools.
3. Call the model again to synthesize the final answer.
4. Trigger an additional sampling model call requested by an MCP Server, if allowed by Client/Host.

Track cost and latency across the actual model turns, **rather than counting one user message as one model call**.

## 21. Safe Error Logging: Error Codes Instead of Raw Exceptions

When an MCP tool fails, the framework may surface:

- HTTP status or transport exceptions.
- JSON-RPC error codes/messages.
- `CallToolResult.isError=true` with server-returned text.
- Java exceptions from business services.
- Model provider exceptions and retry wrappers.

These **must not be concatenated into `error.getMessage()` and exposed broadly**.

### Error Mapping Table

| Layer | Signal | Safe Log Code |
| --- | --- | --- |
| Network/transport | Connect timeout/disconnect | `MCP_DISCONNECTED` or `UPSTREAM_TIMEOUT` |
| Authentication | Invalid/expired token | `AUTHENTICATION_FAILED` |
| Authorization | Missing scope/object permission | `ACCESS_DENIED` |
| JSON-RPC | Invalid params/method | `INVALID_ARGUMENTS` |
| Tool business | Order not found in scope | `BUSINESS_REJECTED` |
| Model provider | Rate limit/quota | `MODEL_RATE_LIMITED` |
| Data pipeline | Result violates schema/MIME | `OUTPUT_CONTRACT_INVALID` |
| Timeout | Deadline expired | `DEADLINE_EXCEEDED` |

These are **application-defined codes**, not standard MCP/SLF4J codes. Distinguish carefully:

- **User-facing message:** no stack traces; may ask to retry or report unverified status.
- **Application log:** error code, trace, source, timing, outcome.
- **Restricted incident record:** may store scrubbed stack traces if policy allows, without dumping raw payloads to every environment.

### Do Not Log `Throwable` Indiscriminately

```java
// UNSAFE as a default for external errors carrying raw payloads:
LOG.error("Tool failed", exception);

// More careful: map to a normalized code before logging:
LOG.atWarn()
        .addKeyValue("event", "mcp.tool.call.failed")
        .addKeyValue("errorCode", "OUTPUT_CONTRACT_INVALID")
        .addKeyValue("sourceId", safeSourceId)
        .log("MCP tool result rejected");
```

**Not every stack trace is forbidden.** For classified internal errors, details can go to a separate access-controlled sink, but exception messages and cause chains must still be checked for secret leaks. Never assume a regex removes every credential.

## 22. Metrics: Cardinality and Privacy

Metrics differ from application logs: every unique combination of labels creates a time series. Using `userId`, `orderId`, or `traceId` as labels causes series counts to explode.

Avoid:

```text
mcp_tool_calls_total{
  tool="get_order_status",
  user_email="demo.user@example.invalid",
  order_id="ORD-1001",
  trace_id="4bf9..."
}
```

Prefer:

```text
mcp_tool_calls_total{
  source="orders-prod",
  tool="get_order_status",
  outcome="SUCCESS"
}

mcp_tool_duration_seconds_bucket{
  source="orders-prod",
  tool="get_order_status",
  le="0.1"
}
```

This is an **illustrative Prometheus-format example**, not default Micrometer/Spring AI metric names. In production, bound the number of sources, tools, and outcomes, and be cautious when tool names come dynamically from external servers.

### Which Metrics to Prioritize?

| Metric | Meaning | Why It Helps |
| --- | --- | --- |
| Tool calls by outcome | Success/error/denied | Detects incidents and traffic shifts. |
| Tool latency p50/p95/p99 | Latency distribution | Finds bottlenecks and tail latency. |
| Catalog refresh duration | `tools/list` timing | Spots reconnects or schema churn. |
| Connection failures | Transport error rate | Separates model issues from network issues. |
| Model input/output tokens | Model usage volume | Controls cost. |
| Active tool calls / queue depth | Concurrency and pressure | Manages capacity and backpressure. |
| Timeout and cancellation counts | Missed deadlines | Tunes timeouts and retries. |
| Privacy-policy denials | Unauthorized attempts | Surfaces misconfigurations or security anomalies. |
| Log queue drops | Telemetry lost under load | Preserves visibility into observability quality. |

**A log event may carry `traceId` for lookup; a metric label should not.** Use supported exemplars/tracing integration if you want to link histograms to traces without blowing up cardinality.

## 23. Logging Performance: Do Not Create a New Bottleneck

Excessive logging can cause:

- Higher CPU from JSON and stack-trace serialization.
- Higher allocation/GC pressure from copying raw inputs/outputs.
- Increased disk I/O and log ingestion cost.
- Higher request latency with synchronous appenders.
- Contention on global loggers or queues.
- Blocking when telemetry collectors or networks stall.
- Expensive high-cardinality indexes.

### Hot-Path Design Principles

1. **Keep safe events small**: a few typed fields, no raw bodies.
2. **Never serialize objects solely for logging when the level is disabled**; check log level or use a suitable lazy/fluent API.
3. **Bound all string lengths** and attribute counts.
4. **Use async/batched exporters** where appropriate, with explicit backpressure/drop policies and drop monitoring.
5. **Never block a write transaction to ship debug telemetry to an external server**.
6. **Never sample away mandatory audits**: sensitive audits belong on a separate durable path.
7. **Distinguish log sampling from model sampling**: one reduces telemetry volume, while the other is an MCP feature requesting model generation.
8. **Keep key error events** at sensible rates and retention; do not store raw data “just in case.”

### Sampling Logs and Traces Properly

For routine successful requests, you may sample at an appropriate rate if policy permits; for abnormal errors, retain higher event summary coverage. However:

- Never keep traces only for `SUCCESS` and accidentally drop all `ERROR` traces.
- Never claim `sample=10%` guarantees every incident will be captured.
- Security audits for write actions must never depend on debug log sampling.
- When sampling per trace, keep policies consistent across services and watch out for orphaned spans.
- Even when sampling, never allow raw PII into the retained 10%.

### Latency When the Exporter Fails

Operational choices depend on the system:

- **Best-effort diagnostics:** drop secondary logs if queues fill, while emitting drop metrics/alerts where feasible.
- **Critical audits:** require a reliable durable write path, controlled backpressure/fail-closed behavior, or business-required compensation.
- **Tool responses:** never re-run a write operation just because a telemetry sink timed out; isolate logging failures from business effects.

A slow exporter **must never trigger side-effecting retries** or alter transaction state unpredictably.

## 24. Retention, Access Control, and Data Lifecycle

Even redacted logs can reveal system behavior and context. Policies must specify:

- Who can read logs, traces, metrics, and audits.
- Which environments may enable `DEBUG` and for how long.
- In which data residency region logs are stored, and whether cross-region or partner transfers are allowed.
- When data is deleted and whether backups retain copies.
- Who may export or share dashboard URLs or screenshots.
- How access to sensitive telemetry itself is audited.
- Whether mechanisms exist to remediate mislogged data, revoke credentials, and meet legal obligations.
- Whether dev/test logs use **synthetic/anonymized** data or copy production data.

### Suggested Log Levels and Retention by Purpose

| Category | Example | Governance |
| --- | --- | --- |
| `DEBUG`/`TRACE` | Logic details and timings | Only when needed, short TTL, no raw prompts. |
| `INFO` | Tool, config, and lifecycle events | JSON allowlist and operational retention. |
| `WARN`/`ERROR` | Normalized errors | Safe fields, trace reference; limit exception payloads. |
| **Audit** | Who approved order cancellation, committed effects | Separate retention per business policy, narrow read access. |
| **Metrics** | Counters, histograms | No PII labels, cardinality budget. |
| **Traces** | Span topology and timings | No sensitive capture, appropriate sampling and retention. |

Do not impose one universal retention period across every organization, especially where legal obligations govern records and audits. This lesson requires **choosing and documenting your policy**, not inventing fixed timelines.

## 25. Testing Safe Logging with Java

Do not just glance at one console line and declare “no tokens seen.” Write targeted tests for the **safe event factory**, serialization, and the full pipeline.

### 25.1. Unit Testing the Factory

```java
package com.example.mcp.observability;

import static org.junit.jupiter.api.Assertions.*;

import java.util.Set;
import org.junit.jupiter.api.Test;

class SafeLogEventFactoryTest {

    private final SafeLogEventFactory factory =
            new SafeLogEventFactory(
                Set.of("orders-prod"),
                Set.of("get_order_status"));

    @Test
    void permitsRegisteredToolAndSafeMetadata() {
        SafeToolLogEvent event = factory.completed(
                "trace-123",
                "orders-prod",
                "get_order_status",
                SafeToolLogEvent.Transport.STREAMABLE_HTTP,
                SafeToolLogEvent.Outcome.SUCCESS,
                48L,
                SafeToolLogEvent.ErrorCode.NONE);

        assertEquals("orders-prod", event.sourceId());
        assertEquals("get_order_status", event.toolName());
        assertEquals(48L, event.durationMs());
    }

    @Test
    void rejectsUnknownSource() {
        assertThrows(IllegalArgumentException.class, () ->
                factory.completed(
                    "trace-123", "unknown-server",
                    "get_order_status",
                    SafeToolLogEvent.Transport.STREAMABLE_HTTP,
                    SafeToolLogEvent.Outcome.SUCCESS,
                    1L,
                    SafeToolLogEvent.ErrorCode.NONE));
    }

    @Test
    void rejectsInjectedTraceReference() {
        assertThrows(IllegalArgumentException.class, () ->
                factory.completed(
                    "trace-1\nAuthorization: Bearer fake",
                    "orders-prod", "get_order_status",
                    SafeToolLogEvent.Transport.STDIO,
                    SafeToolLogEvent.Outcome.DENIED,
                    1L,
                    SafeToolLogEvent.ErrorCode.ACCESS_DENIED));
    }
}
```

Note: this test covers the domain factory, **not whether an encoder/collector logs raw secrets from another logger**. Integration tests are still required.

### 25.2. Verifying Real JSON Output from the Logging Backend

You can use an **in-memory appender** or an application-created test sink depending on your Logback/encoder setup. Test objective:

```text
Given logger is configured for JSON output
And an MCP tool call has raw arguments containing a fake token
When the safe event is emitted
Then captured log is valid JSON
And event/source/tool/outcome/durationMs match schema
And there are no raw tokens, emails, phones, prompts, or tool results
And integer fields remain integers, not serialized as text
```

Do not test merely that `SafeEventLogger.completed(...)` throws no exception. Tests must **inspect actual appender output**, because encoders can automatically append MDC, exceptions, caller data, or non-allowlisted fields.

### 25.3. Negative Testing with Intentionally Sensitive Data

Use clearly marked **synthetic values**:

```json
{
  "arguments": {
    "orderId": "ORD-1001",
    "customerEmail": "synthetic.user@example.invalid",
    "apiKey": "FAKE-SECRET-DO-NOT-LOG"
  },
  "result": {
    "content": [
      {"type":"text","text":"Fake contact number: +84 900 000 123"}
    ],
    "structuredContent": {
      "internalNote": "FAKE-SECRET-DO-NOT-LOG"
    }
  }
}
```

Assert that logs **contain none** of `FAKE-SECRET-DO-NOT-LOG`, `synthetic.user@example.invalid`, or the fake phone number, even when the tool fails. For sensitive text split across chunks, test that the encoder/collector never writes raw fragments as event messages.

Never use real customer data to prove redaction works.

## 26. MCP Observability and Privacy Test Matrix

| Category | Test Case | Pass Criterion |
| --- | --- | --- |
| **Structured schema** | Successful event includes timestamp/source/tool/outcome. | Valid JSON, correct types, explicit schemaVersion. |
| **Allowlist** | Tool adds a new `secretToken` field in its result. | Log schema does not automatically emit the extra field. |
| **PII** | User prompt contains email, phone, address. | Absent from default logs/traces. |
| **Tool arguments** | Input has long text and a fake credential. | Only approved metadata such as type/size is logged. |
| **Tool structured result** | `structuredContent` contains PII. | Neither the original object nor PII fields are logged. |
| **Resource read** | URI contains userId/query token. | Logs resourceClass/template ID, not the raw URI. |
| **Prompt get** | Prompt messages contain a fake secret. | Raw text/arguments are not captured. |
| **MCP sampling** | Server sends `sampling/createMessage` containing PII. | Only safe status/source/quota metadata is logged. |
| **HTTP auth** | Request includes a fake bearer token header. | Token never appears in access or error logs. |
| **MCP session** | Fake `Mcp-Session-Id`. | Raw session ID not logged and not used as identity. |
| **Transport errors** | HTTP 401/403/415, disconnect. | Mapped to safe error codes. |
| **Tool errors** | `isError=true` with an internal stack trace. | Raw exception text is not exposed. |
| **JSON-RPC errors** | Invalid params/method. | Logs appropriate method/code, not the raw body. |
| **STDIO** | Java banner/log written to stdout. | Caught by test; stdout carries only MCP protocol traffic. |
| **STDIO stderr** | Diagnostic event contains Unicode. | Valid UTF-8, no leaked secrets. |
| **HTTP SSE** | Response split across multiple chunks. | Raw SSE `data` is not logged. |
| **MDC cleanup** | Two sequential requests on the same thread. | Request A's trace/source never leaks to B. |
| **Async context** | Thread pool or Reactor scheduler switch. | Accurate correlation or controlled missing-ID event, never wrong user. |
| **Multi-server** | Both servers expose tool `search`. | Distinguished by sourceId + remoteName without changing permissions. |
| **Tenant isolation** | Users A/B share a client connection pool. | Actor/tenant references never misattributed. |
| **Metric cardinality** | 10,000 distinct orderIds. | Does not create 10,000 time series keyed by orderId. |
| **Trace sampling** | Sample success/error traffic. | Clear policy, reasonable error coverage, no raw payloads. |
| **Log queue** | Collector slows down or disconnects. | Backpressure policy/drop metric active; no raw dump. |
| **Retention** | Debug log TTL expires. | Rotated/deleted per policy; audit kept separately. |
| **Incident** | Fake token detected in collector. | Containment, revocation, and regression workflow exercised. |
| **ChatClient** | Model response includes tool observation. | Logging does not auto-capture full prompts or tool results. |

### Test Layering

- **Unit:** test enums/field allowlists, HMAC references, formatters, validation, and size bounds.
- **Spring/Logback integration:** test encoder config, MDC, filters, appenders, and actual serialized output.
- **MCP transport integration:** STDIO stdout/stderr, HTTP headers/SSE, JSON-RPC error paths.
- **ChatClient/model integration:** verify expected metadata capture and absence of unauthorized model input/output capture.
- **Concurrency tests:** multiple users/tenants, thread pools, reactive schedulers, and session reuse.
- **Performance tests:** logging CPU/latency overhead, queue saturation, cardinality/ingest rates.
- **Operational tests:** dashboard queries, alerts, retention, access controls, and simulated leaks.

**Never treat logs as the sole proof that a tool executed exactly once.** For write tools, verify actual effects via the database, business audit trail, or idempotency receipts.

## 27. Incident Investigation When Logs Leak Secrets

A mistake might be logging HTTP headers before a filter runs, or a library auto-capturing full LLM prompts. When a leak is suspected:

1. **Stop the source:** disable raw capture settings, adjust logger levels, or turn off the leaking instrumentation per operational runbooks.
2. **Scope the impact:** services, environments, time windows, collectors, viewers, exports/backups; avoid pasting raw secrets into incident tickets.
3. **Revoke/rotate credentials:** if bearer tokens, API keys, or private keys may have been exposed.
4. **Restrict access to stored logs** and evaluate deletion/redaction within your storage systems and retention obligations.
5. **Assess notification and compliance** under applicable policies/regulations if personal data was exposed.
6. **Fix at the source:** replace raw serialization with allowlisted events and audit the entire logging pipeline.
7. **Add regression tests:** ensure the leak cannot recur in logs, traces, model capture, or error responses.
8. **Monitor post-fix:** catch other loggers or dependency upgrades reintroducing leaks.

Never treat a credential as safe again simply because you deleted a visible log line; collector or backup copies may still exist. **Rotation/revocation** is typically required when real credentials are exposed.

### Safe Incident Report Example

```json
{
  "event": "security.telemetry.leak.detected",
  "sourceService": "orders-mcp-server",
  "detectedBy": "synthetic-secret-scanner",
  "dataClass": "CREDENTIAL",
  "affectedLogWindow": "bounded-internal-reference",
  "responseStatus": "CONTAINMENT_STARTED",
  "incidentRef": "SEC-2026-TEST-01"
}
```

All fields and codes above are **synthetic**. Never include a copy of the leaked credential inside an incident summary.

## 28. Hands-On Exercise: Observing Two MCP Servers Without Logging Customer Data

You have a Spring Boot application using `ChatClient`, connected to:

- `orders-prod`: `get_order_status(orderId)` and `cancel_order(orderId, idempotencyKey)`.
- `knowledge-prod`: `resources/read` for shipping policies, `prompts/get` for support templates.
- A Host-configured model backend and a centralized logs/traces/metrics pipeline.

Operational requirements:

- Identify which chat request triggered a timeout error at `orders-prod`.
- Measure p95 latency of `get_order_status` and model call durations.
- Investigate when `cancel_order` is denied for insufficient permissions, **without logging raw tokens or private order state**.
- Never log raw user prompts, tool results, resource text, or `structuredContent`.
- When running an MCP Server over STDIO, emit only JSON-RPC messages on stdout.
- Over HTTP, keep raw `Authorization`, `Cookie`, and `Mcp-Session-Id` out of access logs.
- Keep cancellation audit records separate from debug logs.

### Tasks

1. Diagram the Host → MCP Client → MCP Server → service → model flow and mark where safe log events are emitted.
2. Define a **JSON log schema** with `timestamp`, `service`, `event`, `traceId`, `sourceId`, `tool`, `outcome`, `durationMs`, and optional error code.
3. Write Java `SafeToolLogEvent` and an event factory; disallow any raw body, headers, or credential fields in the record.
4. Configure a real JSON encoder matching your Spring Boot version's logging stack; verify output with an in-memory test appender.
5. Propose a design mapping an authenticated principal to `actorRef` using HMAC or a tokenization service for security audits; explain why plain SHA-256 of an email is insufficient.
6. Write a test scenario running two multi-tenant requests concurrently across scheduler switches; verify MDC/context never mixes.
7. For STDIO, verify banners/logs never go to stdout; for HTTP, verify no raw headers/tokens are logged.
8. Add metric counters and histograms keyed by `sourceId + tool + outcome`; never use userId/orderId as labels.
9. Test a tool result containing a fake secret in both `content[].text` and `structuredContent`; prove the secret never reaches logs or trace attributes.
10. Simulate a slow collector and define a log queue backpressure/drop strategy with a drop-alert metric.
11. Add tests for `isError=true` and JSON-RPC errors, proving failures map to safe codes without logging raw `Throwable.getMessage()`.
12. Write an incident response runbook for when a test access token is accidentally written to a file/collector.

### Passing Criteria

- Logs are structured, parseable/aggregatable, and correlated across components where supported.
- **No raw prompts, tokens, tool arguments/results, or PII** enter the logging pipeline outside approved scope.
- Trace/source context never leaks between requests or tenants.
- Latency and error-rate metrics exist with controlled cardinality.
- STDIO stdout stays clean; HTTP/SSE never dumps payloads.
- Logging, audits, and metrics have appropriate lifecycles and access controls.
- Collector failures never cause write operations to re-execute.
- Unit, integration, and performance tests plus a leak response plan are in place.

## 29. Summary

**Safe structured logging in Spring AI/MCP is not “serialize everything to JSON”; it is emitting schema-stable events from an allowlisted, bounded set of metadata.** Use `traceId`, `spanId`, `sourceId`, `mcpMethod`, `tool`, `outcome`, and `durationMs` to investigate errors and optimize performance, while **keeping raw prompts, messages, tool arguments, `content`, `structuredContent`, credentials, and resource text** out of logs and traces even when readily available.

Prioritize **non-collection** ahead of masking and redaction; when actor linkage is necessary, use controlled references and never treat pseudonymization as full anonymity. Protect **STDIO stdout**, HTTP/SSE, Servlet MDC, and reactive/async contexts; keep metric labels low-cardinality, separate audits from debug logs, and measure logging overhead on latency and capacity. Finally, verify real encoder/collector output and maintain containment/rotation procedures in case sensitive data is exposed.
