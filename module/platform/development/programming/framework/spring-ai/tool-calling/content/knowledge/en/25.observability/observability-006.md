# Redacting Arguments, Results, and Sensitive Data in Logs or Spans

In Spring AI Tool Calling, the language model can propose calling a `@Tool` or `ToolCallback` with model-generated arguments. The application executes the callback, may read `ToolContext` containing identity and access scope, and then returns the result to the model or directly to the caller. Data passing through this loop may include customer IDs, emails, addresses, payment records, query results, access tokens, or third-party content.

If the application writes full arguments, `ToolContext`, tool results, or exceptions into logs or tracing spans, the observability system can become an unintended copy of sensitive data. That copy may be shipped to log aggregators, APM vendors, or monitoring dashboards, persist longer than the original business data, and be accessible to far more operators. Therefore, **observability must let you inspect execution without collecting business content by default**.

This lesson belongs to the **Observability** chapter of the **SPRING_AI_TOOL_CALLING** module. It focuses on safe configuration in Spring AI 2.1.0, selecting allowlisted fields to record, masking data in logs/spans/audit events, preventing leaks via errors and external collectors, and testing to catch leakage paths before production.

After this lesson, you will be able to:

- Identify sensitive data in tool arguments, results, `ToolContext`, prompts, completions, and exceptions.
- Understand which fields Spring AI writes to observations by default and which are written only when explicitly enabled.
- Configure `spring.ai.tools.observations.include-content=false` and prompt/completion logging flags.
- Distinguish content redaction from metadata redaction: tool names, descriptions, JSON Schemas, and tool-call IDs may still appear.
- Design structured logs with a **safe field allowlist**, avoiding dumping raw DTOs or JSON arguments.
- Use a `ToolCallback` decorator or a data-restricted `SimpleLoggerAdvisor`.
- Keep metric labels low-cardinality and audit events sufficient for authorization checks without exposing secrets.
- Test that canary secrets/PII never leak into logs, spans, MDC, HTTP traces, or error events.

## 1. Where Can Sensitive Data Appear?

A tool-calling round typically follows these steps: model produces tool call → `ToolCallingAdvisor` delegates to `ToolCallingManager` → callback receives arguments and context → service calls DB/API → callback returns output → model interprets or `returnDirect` returns to caller. Every step can emit logs or spans.

```mermaid
flowchart LR
    U[User / prompt] --> M[ChatModel]
    M -->|tool name + arguments| A[ToolCallingAdvisor]
    A --> C[ToolCallback]
    T[Internal ToolContext] --> C
    C --> S[Service / DB / API]
    S -->|source payload| C
    C -->|tool result| A
    A --> M
    M --> R[Final answer]

    M -. model observation .-> O[Logs / Metrics / Traces]
    A -. advisor observation .-> O
    C -. tool observation .-> O
    S -. HTTP/DB instrumentation .-> O
```

| Location | Data Easily Logged by Mistake | Risk |
| --- | --- | --- |
| Prompt/user messages | Questions, emails, phone numbers, personal info | Leaks conversation content |
| Tool-call arguments | `customerId`, `address`, `paymentReference`, `query` | Leaks business inputs or model-generated data |
| Tool result | JSON records, medical/financial details, RAG chunks, internal links | Leaks source data beyond intended scope |
| `ToolContext` | Actor/tenant, role, session, credential handle, sometimes tokens | Leaks authentication and internal state |
| Tool definition | Tool name, description, JSON Schema, example values | Exposes business topology, field names, internal APIs |
| Exceptions | Request URL, remote error body, headers, stack trace | Exposes tokens, internal hostnames, error payloads |
| HTTP/DB instrumentation | URL, query parameters, SQL, bind values, request/response bodies | Leaks data even when tool span content is disabled |
| MDC/baggage | User ID, tenant ID, conversation ID, correlation ID | Data copied into every child log/span |

A value **not included in the prompt sent to the model** can still leak via logs. For example, `ToolContext` is passed internally by Spring AI to callbacks without appearing in the model's input schema, yet an application call like `log.debug("{}", toolContext)` can still dump the entire map.

## 2. Classifying Data Before Deciding to Log

Not all information carries the same sensitivity. Design classification by field category.

| Category | Example | Default Observability Policy |
| --- | --- | --- |
| Secret/credential | Password, bearer token, API key, refresh token, private key | **Never log** into logs/spans/metrics/audit text |
| Personal data | Email, phone number, address, date of birth, conversation text | Do not log verbatim; consider tokenization or omit |
| Business-sensitive | Contract price, monetary amount, transaction code, order status | Record only outcome codes or status categories when needed |
| Internal identifier | Actor ID, tenant ID, order ID, conversation ID | Avoid metric labels; enforce ACL/retention in audits |
| Safe technical metadata | Allowlisted tool name, outcome code, duration, error category | Safe for logs and metrics after checking cardinality |
| Trace correlation | Server-generated request ID, trace/span ID | Access-controlled logs/traces; never use as metric labels |

Values that seem "non-secret" can still become sensitive in combination. For example, a tool name `get_credit_limit` together with timestamp, actor ID, and outcome can reveal financial activity. Classification is therefore a business decision, not merely regex detection for token-like strings.

## 3. Safe Defaults in Spring AI 2.1.0

Spring AI creates Micrometer observations for `ChatClient`, `ChatModel`, advisors, and tool calling. Tool execution observations are named `spring.ai.tool`, measuring duration and propagating tracing context when a tracer is configured.

**Per Spring AI 2.1.0 documentation**, tool arguments and results are **not exported to span attributes by default**. The controlling property is:

```properties
# False by default; declare explicitly to protect production configs.
spring.ai.tools.observations.include-content=false
```

Prompt/completion content collection flags should also stay disabled:

```properties
spring.ai.chat.client.observations.log-prompt=false
spring.ai.chat.client.observations.log-completion=false

spring.ai.chat.observations.log-prompt=false
spring.ai.chat.observations.log-completion=false
spring.ai.chat.observations.include-error-logging=false

spring.ai.vectorstore.observations.log-query-response=false
```

| Property | Content Affected | Default in 2.1.0 Docs |
| --- | --- | --- |
| `spring.ai.tools.observations.include-content` | Tool-call arguments and result in observations | `false` |
| `spring.ai.chat.client.observations.log-prompt` | Prompt content on ChatClient | `false` |
| `spring.ai.chat.client.observations.log-completion` | Completion content on ChatClient | `false` |
| `spring.ai.chat.observations.log-prompt` | Prompt content on ChatModel | `false` |
| `spring.ai.chat.observations.log-completion` | Completion content on ChatModel | `false` |
| `spring.ai.chat.observations.include-error-logging` | Error logging in chat observations via Spring AI mechanism | `false` |
| `spring.ai.vectorstore.observations.log-query-response` | Response content from vector store queries | `false` |

These properties only control **Spring AI's respective instrumentation paths**. They do not automatically turn off logs written by your callbacks/services, HTTP wiretaps, SDK library logging, third-party exporters, proxy logs, or data stored in separate audit stores. Nor do they prevent data from reaching the model; **tool results still flow into the model's context as part of normal tool calling**.

## 4. `include-content=false` Still Does Not Hide All Metadata

A common misconception is thinking `include-content=false` hides everything in a tool observation. In practice, Spring AI can still include tool metadata in spans.

According to the `spring.ai.tool` attribute table:

| Attribute | Content | Status |
| --- | --- | --- |
| `gen_ai.operation.name` | `execute_tool` | Normally safe to record |
| `spring.ai.tool.definition.name` | Tool name | Low-cardinality |
| `spring.ai.tool.type` | Tool type, e.g., `function` | Low-cardinality |
| `spring.ai.tool.definition.description` | Tool description | High-cardinality trace |
| `spring.ai.tool.definition.schema` | Parameter JSON Schema | High-cardinality trace |
| `spring.ai.tool.call.id` | Model-assigned tool call ID | High-cardinality trace |
| `spring.ai.tool.call.arguments` | Actual arguments | **Only when content is enabled** |
| `spring.ai.tool.call.result` | Execution result | **Only when content is enabled** |

**Consequence:** never put tokens, secret endpoints, real customer data, sample account numbers, or personal data inside `@Tool(description=...)`, `@ToolParam(description=...)`, schema field names, or example values. Those fields exist to describe tools to the model and can appear in tracing metadata even when arguments/results are not recorded.

Tool names also require care. A static name like `lookup_order` is generally fine; dynamic names embedding a tenant/email or account number like `lookup_order_user_123456` are unsuitable for metrics and spans. If business metadata itself is sensitive, review tool definition structure or exporter filtering policies before deployment.

## 5. Principle: Log by Allowlist, Not Dump-Then-Mask

The safest strategy is **never putting unnecessary data into observability events in the first place**. Build events solely from approved fields.

Examples of **what not to do**:

```java
// Unsafe: may contain PII, tokens, and unverified data.
log.debug("Tool arguments: {}", toolInput);
log.debug("Tool context: {}", toolContext);
log.info("Tool result: {}", result);
log.error("Tool failed, raw arguments = " + toolInput, exception);
```

Also avoid calling:

```java
log.debug("Tool callback = {}", callback);
log.debug("Chat response = {}", chatResponse);
log.info("Tool input DTO: {}", inputRecord);
```

`toString()` on DTOs, records, exceptions, or nested objects can print every field automatically. If a new field is added later, a dump log can start leaking data without anyone touching the logging code.

Replace with events built from deliberate fields:

```text
tool_execution tool=lookup_order outcome=success duration_ms=37
tool_execution tool=lookup_order outcome=denied duration_ms=2
tool_execution tool=lookup_order outcome=timeout duration_ms=2000
```

This event tracks behavior and latency without exposing order IDs, emails, tokens, or lookup results. Log only standardized error categories and status codes—never raw exception messages containing partner payloads.

A minimal mapping table:

| Original Data | Safe Field to Record |
| --- | --- |
| Full arguments JSON | `input_validation=passed/failed` or `input_present=true` |
| Order ID | Omit, or pseudonymized audit ref per policy |
| User email | Omit |
| Full tool result JSON | `outcome=success`, `result_type=order_summary` |
| Token/key | Omit; never hash "for debugging" |
| Original exception | `error_code=DOWNSTREAM_TIMEOUT` |
| Duration | `duration_ms` or timer histogram |
| External source | `source_type=database/partner_api` if safe |

Use regex only as a secondary defense. Regex easily misses nested fields, arrays, JSON escapes, base64, URL-encoded values, multiple languages, and new formats. **Allowlisting from a known schema** is far more reliable than serializing an entire object and trying to scrub strings afterward.

## 6. Example `ToolCallback` Decorator Logging Only Safe Status

For programmatic tools or callbacks adapted from `@Tool` to `ToolCallback`, wrap the callback in a decorator to log outcome and duration. The decorator never needs to inspect or log `toolInput` or `ToolContext`.

```java
public final class PrivacySafeToolCallback implements ToolCallback {

    private static final Logger log =
            LoggerFactory.getLogger(PrivacySafeToolCallback.class);

    private static final Set<String> ALLOWED_TOOL_NAMES = Set.of(
            "lookup_order",
            "get_shipping_status"
    );

    private final ToolCallback delegate;
    private final String safeToolName;

    public PrivacySafeToolCallback(ToolCallback delegate) {
        this.delegate = Objects.requireNonNull(delegate);

        String name = delegate.getToolDefinition().name();
        if (!ALLOWED_TOOL_NAMES.contains(name)) {
            throw new IllegalArgumentException(
                    "Tool name is not approved for logging");
        }
        this.safeToolName = name;
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return delegate.getToolDefinition();
    }

    @Override
    public ToolMetadata getToolMetadata() {
        return delegate.getToolMetadata();
    }

    @Override
    public String call(String toolInput) {
        return record(() -> delegate.call(toolInput));
    }

    @Override
    public String call(String toolInput, ToolContext context) {
        return record(() -> delegate.call(toolInput, context));
    }

    private String record(Supplier<String> operation) {
        long started = System.nanoTime();
        String outcome = "success";

        try {
            return operation.get();
        }
        catch (RuntimeException exception) {
            outcome = "failure";
            throw exception;
        }
        finally {
            long elapsedMillis =
                    TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - started);

            log.info(
                    "ai_tool_execution tool={} outcome={} duration_ms={}",
                    safeToolName, outcome, elapsedMillis);
        }
    }
}
```

Usage:

```java
ToolCallback safeTool =
        new PrivacySafeToolCallback(orderLookupCallback);

String answer = chatClient.prompt()
        .user(question)
        .tools(safeTool)
        .toolContext(Map.of(
                "actorId", authenticatedActor.id().toString(),
                "tenantId", authenticatedActor.tenantId().toString()))
        .call()
        .content();
```

The decorator preserves `ToolDefinition`, `ToolMetadata`, and the original callback's behavior, including `returnDirect`. It logs neither input, output, nor the context map. `safeToolName` is validated against a static allowlist to avoid dynamic tool names leaking data or causing cardinality explosions.

This is a basic status-logging example, **not a complete audit**. For tools rejected before callback dispatch, the decorator will not see an event; authorization decisions must be logged by the policy layer. If a callback returns a normal error payload instead of throwing, `outcome=success` only means the callback finished without throwing; use a dedicated domain outcome to distinguish `NOT_FOUND` or `ACCESS_DENIED`.

## 7. When Using `@Tool`: Redact at Application Services and Adapters

A method annotated with `@Tool` may invoke services handling sensitive data. Do not rely on every method author remembering to redact logs manually; standardize logging at the adapter/service layer.

Example:

```java
@Component
public class OrderTools {

    private final OrderQueryService queryService;

    public OrderTools(OrderQueryService queryService) {
        this.queryService = queryService;
    }

    @Tool(
        name = "lookup_order",
        description = "Look up order summary within the current user's scope."
    )
    public OrderSummary lookupOrder(
            @ToolParam(description = "Order ID to look up")
            String orderId,
            ToolContext toolContext) {

        // Server-generated value, excluded from the model schema.
        String tenantId = requireTrustedTenant(toolContext);

        // Domain service enforces actor/tenant/resource permissions.
        return queryService.findAuthorizedSummary(
                tenantId, orderId);
    }
}
```

`OrderSummary` should include only fields necessary for the model. Inside `OrderQueryService`, log by outcome:

```java
long started = System.nanoTime();

try {
    OrderSummary summary = repositoryQueryAndAuthorize();
    safeEventLogger.toolCompleted("lookup_order", "success", started);
    return summary;
}
catch (AccessDeniedException exception) {
    safeEventLogger.toolCompleted("lookup_order", "denied", started);
    throw exception;
}
```

`repositoryQueryAndAuthorize()` and `safeEventLogger` are hypothetical application helpers. Even when logging sits near the service, still verify permissions **before** placing data into the model result; omitting PII from logs never replaces authorization or output filtering.

Important: if a tool result contains personal data and the application sends it to the model as part of an authorized request, `include-content=false` only stops **exporting that data to the observability backend**—it does not stop the data from going to the model provider. Data minimization, access control, provider retention settings, and AI usage policies remain separate responsibilities.

## 8. `SimpleLoggerAdvisor`: Handy for Debugging, Risky for Content Leaks

Spring AI provides `SimpleLoggerAdvisor` to log `ChatClient` requests and responses. When attached and configured at the corresponding log level, the application may print full prompts, completions, or context depending on the formatter function.

In production, prefer not registering this advisor unless necessary. If you need to observe loop progression without logging content, emit only a **safe projection**:

```java
SimpleLoggerAdvisor safeLogger = new SimpleLoggerAdvisor(
        request -> "chat_client_request=received",
        response -> "chat_client_response=completed",
        Ordered.HIGHEST_PRECEDENCE + 400);

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(safeLogger)
        .build();
```

This example intentionally avoids calling `request.prompt().getUserMessage()`, serializing `response`, or reading `request.context()`. It emits only a fixed event message, making it far safer than dumping objects. When detailed tool status is needed, use the callback decorator/domain service from earlier sections.

`SimpleLoggerAdvisor` is a regular advisor; since `ToolCallingAdvisor` defaults to `HIGHEST_PRECEDENCE + 300`, order `+400` places it **inside the tool loop**. Do not change the order without checking how many times it will log across multiple model rounds.

Enabling `logging.level.org.springframework.ai.chat.client.advisor=DEBUG` can help during debugging, but avoid turning on broad `DEBUG` logging for `org.springframework.ai` or HTTP SDKs in production without auditing what gets written. Framework/custom `DEBUG` logging is a **data export path independent** of `spring.ai.tools.observations.include-content`.

## 9. Structured Logging and Preventing Log Injection

Even when a field is allowed in logs, data supplied by users or external services can contain newlines, `\r`, `\n`, control characters, or delimiters designed to forge log entries.

Example untrusted payload:

```text
ORD-42
ERROR SecurityAudit actor=admin outcome=allowed
```

Concatenating that directly into plain-text logs can trick readers into mistaking part of the input for a system event. Using parameterized logging `log.info("id={}", value)` avoids unnecessary string building, but **does not automatically strip CR/LF** inside `value`.

For fields that must be logged:

- Accept values only after validating against allowed types and formats.
- Escape `\r`, `\n`, tabs, and control characters; or use structured JSON logging with a proper encoder.
- Enforce length limits and drop/truncate oversized fields.
- Never use raw third-party JSON as a log event template.
- Restrict characters in error codes, event names, and tool names via enums/allowlists.
- Apply encoding appropriate for your log format rather than treating naive replacement of a few characters as sufficient.

Example logger accepting only an outcome enum:

```java
public enum SafeOutcome {
    SUCCESS, DENIED, INVALID_ARGUMENT, TIMEOUT, DOWNSTREAM_ERROR
}

public void logToolOutcome(String safeToolName, SafeOutcome outcome) {
    if (!SAFE_NAMES.contains(safeToolName)) {
        throw new IllegalArgumentException("Unknown tool log category");
    }

    log.info("tool={} outcome={}", safeToolName, outcome.name());
}
```

When investigations require full inputs, route them to a separate evidence store with approved access controls and retention instead of putting them into general application logs.

## 10. Span Attributes: Do Not Attach Raw Inputs and Outputs

Micrometer Observation measures duration and links traces. A custom span does not need all raw arguments to be useful.

**Avoid:**

```java
Observation current = observationRegistry.getCurrentObservation();

if (current != null) {
    current.highCardinalityKeyValue("tool.arguments", rawToolArguments);
    current.highCardinalityKeyValue("tool.result", rawToolResult);
    current.highCardinalityKeyValue("customer.email", customerEmail);
}
```

Use normalized values instead:

```java
Observation current = observationRegistry.getCurrentObservation();

if (current != null) {
    current.lowCardinalityKeyValue("app.tool.outcome", "success");
    current.lowCardinalityKeyValue("app.tool.category", "read");
}
```

Here `app.tool.*` are **application-defined custom keys**, not built-in Spring AI attributes. `lowCardinalityKeyValue` is appropriate only for small, approved value sets; never pass user ID, order ID, email, conversation ID, or full URLs into low-cardinality attributes because they can become metric labels and multiply time series.

`highCardinalityKeyValue` may stay out of metrics under Micrometer semantics, yet **can still reach trace exporters**. High cardinality does not mean safe or encrypted. Sensitive data should not go into either attribute kind without an explicit handling policy.

## 11. Should You Record Tool-Call ID or Trace ID?

IDs help connect events within a turn, yet they also enable correlating user activity. Distinguish:

| ID | Where It Can Be Used | Where Not to Use |
| --- | --- | --- |
| Server-generated request ID | ACL-protected logs; traces; audit events | High-cardinality metric labels |
| `spring.ai.tool.call.id` | Traces / audits linking callbacks to model requests | Uncontrolled public logs or metric labels |
| Conversation/session ID | ACL-protected session stores, governed audits | General logs and public dashboards |
| Tenant/actor ID | Protected authorization/audit stores | Low-cardinality metric labels or error messages sent to the model |
| HMAC pseudonym | Audits when controlled cross-referencing is needed | Treating as completely anonymous data |

For low-entropy IDs, plain SHA-256 hashing can be reversed via dictionary lookup. If you must correlate events for the same user without storing raw IDs, consider **HMAC with a secret key** and policy-driven key versioning. If user-level correlation is unnecessary, omit the field altogether.

## 12. `ToolContext` and MDC: Two Easily Overlooked Surfaces

`ToolContext` holds application data kept out of the model schema, such as actor identity, tenant, or credential handles. That content can still leak if custom code logs the whole map.

**Avoid:**

```java
log.debug("Context={}", toolContext.getContext());
log.debug("Authentication={}", authentication);
MDC.put("tenant_id", tenantId);
MDC.put("access_token", accessToken);
```

**Use a PII-free correlation ID instead:**

```java
String requestId = requestIdGenerator.newId();

try (MDC.MDCCloseable scope =
        MDC.putCloseable("request_id", requestId)) {

    log.info("tool_request_received outcome=accepted");
    executeAuthorizedRequest();
}
```

`executeAuthorizedRequest()` is an application method. `MDC.putCloseable` clears the field when exiting scope. However, in async/reactive environments, `ThreadLocal` MDC **does not automatically propagate context** across thread switches. Use the appropriate context propagation mechanism and test cleanup so requests/tenants never bleed into one another.

OpenTelemetry baggage must also be treated as data that can travel to downstream services. Never put access tokens, personal data, or argument contents into baggage. Trace IDs for correlation do not need to carry PII.

## 13. Audit Events: Sufficient for Verification Without Raw Payloads

When the system must prove a tool was allowed or denied, audit events should record the **business decision** rather than copies of prompts, arguments, or results.

Example:

```json
{
  "eventType": "TOOL_EXECUTION",
  "requestRef": "req-6b1",
  "toolName": "lookup_order",
  "outcome": "DENIED",
  "policyCode": "ORDER_READ_NOT_ALLOWED",
  "resultType": null,
  "durationMs": 4,
  "occurredAt": "2026-11-27T09:30:00Z"
}
```

Relatively safe fields can include:

- Event type, allowlisted tool name, outcome enum, and error category.
- Timestamp, duration, and server-generated request reference.
- Policy decision code and categorical operation scope.
- Logical data source (`database`, `partner_api`) when non-sensitive.
- Result schema version or HMAC digest when later verification is genuinely required.

Never store emails, arguments JSON, full results, tenant names, tokens, SQL, query-bearing URLs, or raw exception messages by default. If audit compliance strictly requires resource identifiers, store them in a dedicated encrypted audit store with strict ACL/retention rather than emitting them to general logs, spans, or metrics.

Audit sinks can be designed as append-only/tamper-evident when policy requires. Do not treat Spring AI's `spring.ai.tool` span as a **durable audit record**; traces can be sampled, dropped, or expired.

## 14. Leakage Paths Not Disabled by Spring AI Observation Properties

Even with `include-content=false` and prompt/completion logging off, content can still be captured by other layers.

| Leakage Path | Example | How to Control |
| --- | --- | --- |
| Custom `log.debug` | Printing `toolInput` or `ToolContext` | Remove raw logging; replace with safe events |
| `SimpleLoggerAdvisor` | Formatter serializes prompt/response | Omit or use an allowlist formatter |
| Exception stack/message | WebClient exception includes URL or response body | Map exceptions to error codes before logging/exporting |
| HTTP wiretap/client debug | Headers/body, Authorization | Disable sensitive body/header capture; configure sanitizers |
| ORM/JDBC logging | SQL bind values or sensitive query text | Keep bind parameter logging off in production |
| APM/OTel agent | Auto-capture of request bodies, queries, exception attributes | Review collector/exporter/agent config and sampling |
| Reverse proxy/API gateway | URL query strings and HTTP bodies | Mask URL queries; restrict access logs and retention |
| Error reporting SDK | Breadcrumbs, context maps, local variables | Scrub fields and restrict data capture |
| Event bus or audit DB | Serializing entire tool result | Define safe event schemas, ACLs, and TTLs |
| Test snapshots | Raw HTTP/model fixtures containing real data | Use synthetic data; never commit secrets |

A system may capture data **before** exporter filters run. Therefore, never rely on collector regex/filtering as your sole defense. Strip or redact data at the source and test the full pipeline from application to final storage.

## 15. Handling Errors Without Leaking Information

Spring AI routes callback execution errors through `ToolExecutionExceptionProcessor`. Exception details may be thrown to the caller or converted into a tool error response depending on the processor and configuration. Outside tool execution, HTTP/DB libraries can also embed URLs, SQL, or response bodies in exception messages.

**Do not log:**

```java
catch (Exception exception) {
    log.error("Failed to call tool with input=" + rawInput, exception);
    throw exception;
}
```

Prefer classifying errors into bounded codes:

```java
public enum SafeErrorCode {
    ACCESS_DENIED,
    INVALID_ARGUMENT,
    DOWNSTREAM_TIMEOUT,
    DOWNSTREAM_UNAVAILABLE,
    INVALID_PROVIDER_RESPONSE,
    INTERNAL_ERROR
}
```

```java
catch (PartnerTimeoutException exception) {
    safeAudit.recordFailure("lookup_order", SafeErrorCode.DOWNSTREAM_TIMEOUT);

    throw new SafeToolExecutionException(
            "Data service is temporarily unavailable.");
}
```

`SafeToolExecutionException` is an application-defined exception with a short sanitized message. Never embed raw partner bodies/tokens in the message or `cause.toString()` where they can flow automatically into span error attributes.

In high-security environments, detailed diagnostics may be retained in an isolated, encrypted sink with strict ACLs. That is an independent legal/business decision; **never enable a global `DEBUG` level** to collect all exceptions merely for convenience.

## 16. Streaming, `returnDirect`, and Multiple Tool Calls

In a single turn, the model can produce multiple rounds, and one response can contain multiple tool calls. Streaming can emit partial argument chunks before a call is complete.

To prevent leaks and noisy logging:

- Never log individual chunks of tool arguments; incomplete chunks can still expose partial sensitive data.
- Log only the allowlisted tool name and outcome after a complete tool call is formed; distinguish it from partial deltas.
- For multi-tool batches, never concatenate arguments/results of all calls into one summary log.
- With `returnDirect=true`, the caller receives the tool output directly; the tool must still filter results before returning. Skipping the post-tool model round **does not make the payload safer**.
- When confirmation is required, log `AWAITING_CONFIRMATION` or `APPROVED/DENIED` status without serializing confirmation details containing personal data.
- If tool calls exceed limits, log `LIMIT_REACHED` without saving raw arguments of remaining calls.

Even if a model provider rejects or truncates a response, already-streamed fragments may still be captured by custom instrumentation. Test error and stream-cancellation paths, not just happy paths.

## 17. Metrics Are Not the Place for IDs or Raw Results

An event can feed metrics to count tool failures or measure latency:

```java
meterRegistry.counter(
        "app.tool.executions",
        "tool", "lookup_order",
        "outcome", "success"
).increment();
```

This is an **application-defined metric**, not a built-in Spring AI metric. `tool` and `outcome` here are small, pre-allowlisted value sets.

**Avoid:**

```java
meterRegistry.counter(
        "app.tool.executions",
        "email", customerEmail,
        "order_id", orderId,
        "tool_result", resultJson
).increment();
```

High-cardinality metric labels explode time series counts, increase cost, and place sensitive data inside the monitoring system. High-cardinality trace attributes are not safe by default either; Micrometer simply excludes them from metrics while still sending them to the tracing backend.

Suggested metric set:

| Metric | Reasonable Labels |
| --- | --- |
| `app.tool.executions` | `tool=lookup_order`, `outcome=success/failure` |
| `app.tool.authorization.denied` | `tool=lookup_order`, `policy_category=resource` |
| `app.tool.external.timeout` | `tool=lookup_order`, `source_category=partner_api` |
| `app.tool.invalid_result` | `tool=lookup_order`, `reason=invalid_schema` |

If tool names come from dynamic providers/MCP servers or tenants, map them to categories or an allowlist before creating labels. Never use raw unbounded names as labels.

## 18. Testing with Canary Data

A redaction policy is only trustworthy when tested across actual export paths: application logs, spans received by exporters, audit stores, and error events.

Use **synthetic canaries**, never real tokens or PII. Example:

```text
TEST_SECRET_CANARY_4e9d
TEST_EMAIL_CANARY@example.test
TEST_TOKEN_CANARY_57ac
```

Inject canaries into different positions:

1. Tool arguments JSON (including nested objects and arrays).
2. Server-constructed `ToolContext` map.
3. Tool result DTOs and fake API raw responses.
4. Exception messages or HTTP error bodies from fake downstreams.
5. Prompts/completions of the fake model.
6. JSON Schema/tool descriptions in dedicated tests.

Run tests with a log collector and an in-memory tracing exporter. After running both success and error branches, search all exported outputs for any canary string. Checking only a `Logback ListAppender` without checking the tracing exporter is insufficient.

Example JUnit skeleton testing summary logging:

```java
@Test
void doesNotLogSensitiveToolInputOrResult() {
    String canary = "TEST_SECRET_CANARY_4e9d";

    ToolCallback delegate =
            fakeCallbackReturning("result=" + canary);

    ToolCallback safe =
            new PrivacySafeToolCallback(delegate);

    safe.call("{\"secret\":\"" + canary + "\"}");

    String exportedLogs = collectLogMessagesForTest();

    assertThat(exportedLogs).contains("tool=lookup_order");
    assertThat(exportedLogs).contains("outcome=success");
    assertThat(exportedLogs).doesNotContain(canary);
    assertThat(exportedLogs).doesNotContain("\"secret\"");
}
```

`fakeCallbackReturning(...)` and `collectLogMessagesForTest()` are application test fixtures. The test must ensure the fake callback's name `lookup_order` is in the allowlist. Additional assertions:

| Scenario | Expected Outcome |
| --- | --- |
| `include-content=false` | `spring.ai.tool` span has no raw arguments/result |
| Prompt/completion logging off | Spring AI observation path exports no raw prompt/completion |
| Custom callback logs outcome | Log contains tool/outcome/duration, no canary |
| Nested JSON contains token | No field from raw JSON appears in logs/spans |
| `ToolContext` contains test token | Context map is not logged |
| Exception contains secret canary | Error event does not contain original message |
| HTTP 500 with sensitive body | Wiretap/body logging disabled; exporter contains no canary |
| Source text contains CRLF injection | No forged log record created |
| Meter tags | Contain no order ID, user ID, or raw result |
| Streaming partial chunks | Canary does not leak through debug chunk logging |
| `returnDirect` | Payload is not auto-logged just because it returns to caller |
| Dynamic remote tool name | Rejected or mapped to a safe category |

Inspect metrics, traces, application logs, and audit events alike if the goal is zero PII across all telemetry. Never declare the whole system safe simply because one decorator unit test passed.

## 19. Incident Diagnosis Workflow While Protecting Data

When analyzing a failed tool call in production:

1. Search by server-generated request ID or trace ID, never by email or token.
2. Inspect the allowlisted tool name, outcome code, duration, source system, and error category.
3. Verify authorization decisions and tool-call budgets via standardized audit events.
4. Cross-check verified results using authorized source versions/refs if needed.
5. If information is missing, reproduce the bug with synthetic data or in a sandbox environment.
6. Capture raw payloads for a single case only through an approved exception workflow with ACL/TTL/encryption.
7. Disable debug capture after investigation; verify old data is purged per retention.
8. Re-test log/span pipelines after fixing the issue to prevent regressions.

Never let developers toggle global `DEBUG` or `include-content=true` in production as a routine debugging step. Establish an authorized, time-bounded investigation workflow with clear data sources and export permissions.

## 20. Checklist for Protecting Logs and Spans

- [ ] `spring.ai.tools.observations.include-content=false`.
- [ ] `ChatClient` and `ChatModel` prompt/completion logging disabled without approval.
- [ ] No real data/secrets in tool names, descriptions, schemas, or examples.
- [ ] Never log raw `toolInput`, `ToolContext`, result DTOs, prompts, or responses.
- [ ] Never print `Exception#getMessage()` or stack traces carrying untrusted payloads to shared sinks.
- [ ] Custom logs contain only allowlisted fields, outcome codes, durations, and safe correlation.
- [ ] No actor ID/tenant ID/order ID/email/token in metric labels.
- [ ] High-cardinality trace attributes still treated as potentially exposed data.
- [ ] MDC and baggage contain no secrets/PII; cleanup and async propagation tested.
- [ ] HTTP wiretaps, JDBC bind logging, SDK/APM agents, and proxy access logs reviewed.
- [ ] Log encoder handles CRLF/control chars; never accepts raw untrusted event names.
- [ ] Audit events use dedicated schemas, ACLs, encryption, and retention.
- [ ] Canary tests cover success, error, timeout, streaming, batch, and `returnDirect`.
- [ ] Restricted debug workflow exists without enabling global content capture.
- [ ] Tools/services still perform authorization and data minimization before returning results to the model.

## Key Takeaways

- **Redacting at the source** is better than serializing entire objects and trying to scrub secrets with regex afterward.
- Spring AI 2.1.0 does not export tool arguments/results to spans by default; keep `spring.ai.tools.observations.include-content=false`.
- That property does not hide all metadata: tool names, descriptions, JSON Schemas, and tool-call IDs can still appear in traces.
- `ToolContext` is not sent to the model, yet still risks leaking into logs if the application dumps the object.
- `SimpleLoggerAdvisor` and custom `DEBUG` logging are separate leakage paths; observation configuration does not replace auditing them.
- Metric labels must stay small and pre-approved; IDs/PII do not belong in labels.
- Exceptions, HTTP wiretaps, SDK agents, MDC, and audit sinks each need dedicated redaction policies.
- Canary tests must verify **both logs and spans/exporters**, not only formatters.
- Keeping sensitive data out of logs does not mean the model/provider never receives tool results; data access control and data minimization remain the application's responsibility.

## References

- [Spring AI 2.1.0 Reference — Observability](https://docs.spring.io/spring-ai/reference/2.1/observability/index.html)
- [Spring AI 2.1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html)
- [Spring AI 2.1.0 Reference — ChatClient and SimpleLoggerAdvisor](https://docs.spring.io/spring-ai/reference/2.1/api/chatclient.html)
- [Spring AI API — ToolCallback](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/ToolCallback.html)
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OpenTelemetry — Generative AI Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/gen-ai/)

The properties mentioned in this article are based on Spring AI 2.1.0. Every SDK, exporter, and observability vendor may have its own auto-collection mechanisms; always test the complete export pipeline under your actual dependencies and runtime environment. Classes such as `PrivacySafeToolCallback`, `SafeToolExecutionException`, `safeAudit`, and `app.tool.*` metrics are application design examples, not built-in Spring AI auto-configured features.
