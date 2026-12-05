# Security

## Audit Logging with Appropriate Data Redaction

When a language model requests a tool call, a Spring AI application may read customer data, look up orders, update business state, or contact external services. These actions must be audited to explain **who requested them, what the application allowed, which tool actually ran, and what the outcome was**. However, logging raw prompts, `ToolContext`, JSON arguments, and tool results turns the audit mechanism itself into a leak of secrets or personal data.

In the `SPRING_AI_TOOL_CALLING` module, the model only proposes tool calls. The application owns `@Tool`, `ToolCallback`, input schemas, permission checks, and business service execution. Consequently, audit design must anchor on the **application's actual decisions and operations**, while redacting data at the boundary before writing to logs, traces, or audit storage.

The goal is to leave a trail sufficient to investigate a tool call without copying entire conversations into log storage. This lesson builds on Spring AI 2.1.0, Spring Boot structured logging, and data minimization principles from the OWASP Logging Cheat Sheet.

### 1. Distinguishing Application Logs, Observability, and Audit Logs

These three data streams complement one another yet serve different purposes:

| Type | Question to answer | Data to keep | Storage characteristics |
| --- | --- | --- | --- |
| Application logs | Where did the system fail? | Error codes, component, trace ID, timestamp | Can be sampled or filtered by log level |
| Metrics and traces | Which tool is slow, and which services did a request traverse? | Duration, tool name, status, span/trace ID | May use sampling; metric labels require low cardinality |
| Security/business audit | Who was actually permitted to do what, and did the operation finish? | Actor/tenant references, action, authorization decision, outcome, operation ID | Requires integrity, retention, and separate access control |

For instance, `spring.ai.tool` can measure a callback's latency. It does not prove by itself that the user had permission to view the order or that an update committed. An application log reading `Tool call failed` also fails to show whether any record was modified before the failure occurred. Audits must record business events at authentication, execution, and commit boundaries.

### 2. Tool Call Lifecycle and Audit Points

```mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient / Advisor
    participant M as Model
    participant T as ToolCallingManager
    participant S as Business Service
    participant A as Audit sink

    U->>C: Request with authenticated session
    C->>M: Prompt and tool definitions
    M-->>C: Tool-call request
    C->>T: Forward execution request
    T->>S: Callback with ToolContext
    S->>A: TOOL_STARTED (without raw arguments)
    S->>S: Check tenant, permissions, and business rules
    S->>A: AUTHZ_ALLOW or AUTHZ_DENY
    opt Permitted
        S->>S: Execute or commit transaction
        S->>A: TOOL_SUCCEEDED or TOOL_FAILED
    end
    S-->>T: Result / exception
    T-->>C: Tool response
    C->>M: Updated conversation
    M-->>C: Final answer
```

A `TOOL_REQUESTED` event indicates only that the model **proposed** calling a tool. It does not prove the callback ran. `TOOL_STARTED` indicates the application entered execution handling. `TOOL_SUCCEEDED` should be recorded only once the outcome is confirmed under the business contract; for database transactions, tie it to the actual commit point.

| Event | Timing | Meaning |
| --- | --- | --- |
| `TOOL_REQUESTED` | Model returns tool-call request | Proposed, not yet executed |
| `TOOL_AUTHZ_ALLOWED` / `TOOL_AUTHZ_DENIED` | After permission check | Decision on tool/resource access |
| `TOOL_CONFIRMATION_REQUIRED` | Before side effect if user confirmation is needed | Tool loop paused, not yet executed |
| `TOOL_STARTED` | Callback/service begins work | Entered execution path |
| `TOOL_SUCCEEDED` | Business outcome succeeds | Real success per service contract |
| `TOOL_FAILED` | Callback/service fails | Categorized error |
| `TOOL_SKIPPED_LIMIT` | Tool-call cap blocks callback execution | Not executed |
| `TOOL_REJECTED` | Blocked by policy/approval/validation | Not allowed to run |
| `TOOL_RESULT_UNKNOWN` | Timeout after sending side-effecting call | Cannot confirm whether target server committed |

Not every application needs identical events for every tool. For read-only tools, logging `TOOL_SUCCEEDED` or `TOOL_FAILED` with outcome and latency is often enough. For data-mutating tools, separate critical decisions so investigative evidence is complete.

### 3. Designing an Allowlist-Based Audit Schema

Define a fixed schema before implementing logging. Every field must serve a concrete investigative or reporting purpose.

| Field | Safe example | Purpose |
| --- | --- | --- |
| `timestamp` | ISO-8601 UTC | Event ordering |
| `eventType` | `TOOL_AUTHZ_DENIED` | Event category |
| `toolName` | `lookup_order` | Relevant tool |
| `tenantRef` | `k3:8ba...` | Correlate tenant without exposing raw ID |
| `actorRef` | `k3:2d5...` | Correlate principal within permitted scope |
| `conversationRef` | `k3:52c...` | Group events in the same conversation |
| `requestId` / `traceId` | Server-generated random ID | Trace correlation |
| `toolCallRef` | Controlled reference to tool-call ID | Pair call and result |
| `operationRef` | Encrypted/redacted idempotency or business command ID | Reconcile write operations |
| `decision` | `ALLOW`, `DENY`, `PENDING` | Authorization/approval outcome |
| `outcome` | `SUCCEEDED`, `FAILED`, `NOT_EXECUTED`, `UNKNOWN` | Execution status |
| `errorCode` | `ORDER_NOT_VISIBLE`, `UPSTREAM_TIMEOUT` | Classify errors without stack traces |
| `durationMs` | `87` | Measure latency and investigate timeouts |

Never log fields such as `arguments`, `result`, `prompt`, `completion`, `toolContext`, `authorizationHeader`, or `exceptionMessage` by default. Keep the allowlist narrow enough that adding a field to a DTO or tool schema cannot accidentally leak sensitive values into the audit sink.

Example redacted audit record:

```json
{
  "timestamp": "2026-11-27T09:30:11.352Z",
  "eventType": "TOOL_AUTHZ_DENIED",
  "toolName": "lookup_order",
  "tenantRef": "k3:0f91e7c321b7c924d251a603",
  "actorRef": "k3:85b0c12604e9983fa54dc101",
  "conversationRef": "k3:102af60c43ab9f8768b091ea",
  "traceId": "7ce86e0418ad4b5c8a6f33091d024eb7",
  "decision": "DENY",
  "outcome": "NOT_EXECUTED",
  "errorCode": "ORDER_NOT_VISIBLE",
  "durationMs": 6
}
```

References and trace IDs above are dummy values. The record contains no phone numbers, raw order numbers, shipping addresses, or raw JSON details from the model.

### 4. Classifying Data Before Redacting

No single `replace("password", "***")` rule is safe across all tools. Tool arguments are typically nested JSON containing arrays, objects, free-form text, and user-supplied values.

| Data category | Examples | Default handling |
| --- | --- | --- |
| Authentication secrets | Passwords, API keys, access tokens, cookies, private keys | **Do not log** |
| Conversation content | System/user prompts, completions, attachments | **Do not log** in standard audits |
| `ToolContext` | Bearer credentials, tenant scope, security principal | Extract only permitted references; never dump the full map |
| Personal data | Emails, phone numbers, addresses, government IDs | Omit or mask/tokenize/HMAC according to purpose |
| Payment data | PANs, bank accounts, transaction details | Never log directly; governed by dedicated payment policies |
| Business IDs | Order IDs, customer IDs, conversation IDs | HMAC references or surrogate IDs if correlation is needed |
| Non-sensitive tool arguments | Enum `status`, normalized date ranges | Log only explicitly approved fields |
| Tool results | Order lists, customer info | Usually log only `resultClass`, `itemCount`, or status |
| Stack traces/HTTP bodies | SQL, URLs with query strings, upstream error bodies | Log error code, dependency alias, and correlation ID; store details in a protected sink only if truly needed |

Redaction techniques must be clearly understood:

- **Omit:** drop the field completely; the default choice for secrets and unnecessary content.
- **Mask:** replace most characters with `*`; suitable only when remaining characters are policy-approved.
- **Tokenize:** substitute values with tokens reversible only via a managed token vault.
- **HMAC/pseudonymize:** produce consistent keyed references for correlation without exposing raw values.
- **Encrypt:** protect decryptable values; use only for legitimate audit needs with separate key management and access controls.

HMAC does not automatically make data "anonymous" in a legal sense. As long as references can be linked back to real individuals, they may still constitute personal data. Apply retention and access controls as for protected data.

### 5. Keeping Spring AI Observability's Safe Defaults

Spring AI 2.1.0 records the `spring.ai.tool` observation for tool execution, including tool name, duration, and tracing context. Some high-cardinality attributes appear on traces, such as `spring.ai.tool.call.id`, `spring.ai.tool.definition.description`, and `spring.ai.tool.definition.schema`.

**Tool-call arguments and results are not exported as span attributes by default**, because they may hold sensitive data. The property enabling content export is `spring.ai.tools.observations.include-content`.

Similarly, `ChatClient` and `ChatModel` do not log prompts or completions by default. For applications handling business data, declare this policy explicitly:

```yaml
spring:
  ai:
    tools:
      observations:
        include-content: false
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
        include-error-logging: false

logging:
  level:
    org.springframework.ai: INFO
```

`spring.ai.chat.observations.include-error-logging=false` keeps raw errors out of chat model observation logs. Spring AI may log tool activity at `DEBUG`; enable `logging.level.org.springframework.ai=DEBUG` only in controlled environments after reviewing exact logs for your version and provider. Disabling `include-content` does not guarantee that HTTP wire logs or custom interceptors are redacted.

In Spring AI Observability, `spring.ai.chat.client.conversation.id` can appear on traces when chat memory is active. Thus, **traces are also data storage requiring access control**, not inherently safe merely because the app skips prompt logging.

### 6. Audits Must Not Depend Entirely on Traces

Traces may be sampled, dropped by collector failures, or expired earlier than audit retention requires. The `spring.ai.tool` metric helps monitor latency and call counts, yet cannot verify an authorization decision or a database commit outcome.

Design two separate data pipelines:

```mermaid
flowchart LR
    A[Tool callback / service] --> B[Micrometer Observation]
    A --> C[Audit event allowlist]
    B --> D[Sampled metrics and traces]
    C --> E[Validate fields and redact data]
    E --> F[Audit sink with access control and retention]
```

`traceId`/`spanId` correlate the two streams during investigations. `traceId` is neither proof of authorization nor a token to view history. Never put raw tenant/user IDs into metric labels: high cardinality degrades aggregation and increases data-leak risk.

### 7. Structured Logging with Spring Boot

Spring Boot supports JSON logging in `ecs`, `gelf`, and `logstash` formats. For example, enabling ECS for stdout:

```properties
logging.structured.format.console=ecs
```

Structured logging lets analytics query by `eventType`, `toolName`, `outcome`, or `errorCode` rather than parsing free-form text. It **does not redact data automatically**: if the application adds raw tool arguments to a JSON field, the collector receives those raw values intact.

The SLF4J fluent API can emit normalized fields:

```java
private static final Logger AUDIT = LoggerFactory.getLogger("ai.tool.audit");

public void record(AuditEvent e) {
    AUDIT.atInfo()
        .addKeyValue("eventType", e.eventType())
        .addKeyValue("toolName", e.toolName())
        .addKeyValue("tenantRef", e.tenantRef())
        .addKeyValue("actorRef", e.actorRef())
        .addKeyValue("conversationRef", e.conversationRef())
        .addKeyValue("traceId", e.traceId())
        .addKeyValue("outcome", e.outcome())
        .addKeyValue("errorCode", e.errorCode())
        .addKeyValue("durationMs", e.durationMs())
        .log("ai.tool.audit");
}
```

`AuditEvent` is an application-defined **controlled, redacted** record type. Never allow `record(...)` to accept an arbitrary `Map<String,Object>` or an unredacted `ToolContext`. When durable auditing is needed for critical operations, use a dedicated audit repository/outbox rather than relying solely on stdout application logs.

### 8. Generating HMAC References for Correlated IDs

Plain hashes like `SHA-256(email)` are vulnerable to dictionary attacks, especially on emails, phone numbers, short customer codes, or sequential IDs. When the same value must map consistently to the same reference for investigation, use an HMAC with a secret key accessible only to the audit service.

```java
public final class AuditFingerprint {

    private final byte[] key;
    private final String keyVersion;

    public AuditFingerprint(byte[] keyFromSecretManager, String keyVersion) {
        this.key = keyFromSecretManager.clone();
        this.keyVersion = keyVersion;
    }

    public String of(String namespace, String rawValue) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(key, "HmacSHA256"));
            mac.update(namespace.getBytes(StandardCharsets.UTF_8));
            mac.update((byte) 0);
            byte[] digest = mac.doFinal(rawValue.getBytes(StandardCharsets.UTF_8));

            // First 12 bytes (96 bits) for a compact reference, paired with key version.
            return keyVersion + ":" + HexFormat.of().formatHex(digest, 0, 12);
        }
        catch (GeneralSecurityException ex) {
            throw new IllegalStateException("Unable to generate audit reference.", ex);
        }
    }
}
```

Example:

```java
String tenantRef = fingerprint.of("tenant", authenticatedTenantId);
String actorRef = fingerprint.of("actor", authenticatedUserId);
String orderRef = fingerprint.of("order", orderIdFromToolArguments);
```

Namespaces like `tenant`, `actor`, and `order` prevent two identical string IDs across different entity types from producing the same reference. Fetch keys from a secret manager/KMS; never hardcode them in source or logs. Include a key version to support key rotation and historical correlation rules. HMAC is strictly for audit correlation; **never use an HMAC reference to verify authorization**.

If correlating events by a business ID is unnecessary, dropping the field altogether is safer. With high-entropy session IDs, an independent server-generated request ID is often enough without hashing every conversation ID.

### 9. Auditing at the Executing Service, Not Only at the Model Response

`ToolCallingAdvisor` observes model round-trips, yet a model requesting a tool does not prove the operation ran. For trustworthy audits, log at the **callback/service boundary** where the application actually checks permissions and executes business logic.

The following example illustrates an order lookup tool. `AuditSink`, `AuditScope`, and `AuditEvent` are application components; `AuditScope` holds only redacted references built from verified identity, and `ToolContext` is populated by the server for the request.

```java
@Component
public class OrderTools {

    private final OrderService orders;
    private final AuditSink audit;

    public OrderTools(OrderService orders, AuditSink audit) {
        this.orders = orders;
        this.audit = audit;
    }

    @Tool(description = "Look up an order that the current user is permitted to view.")
    public OrderSummary lookupOrder(
            @ToolParam(description = "Order ID") String orderId,
            ToolContext context) {

        AuditScope scope = requireServerAuditScope(context);
        String tenantId = requireTrustedContextValue(context, "tenantId");
        String userId = requireTrustedContextValue(context, "userId");
        long started = System.nanoTime();

        audit.write(AuditEvent.started(scope, "lookupOrder"));

        try {
            // Service checks tenant, permissions, and orderId scope.
            OrderSummary result = orders.findVisibleOrder(
                tenantId, userId, orderId);

            audit.write(AuditEvent.succeeded(
                scope, "lookupOrder", elapsedMs(started), "ORDER_SUMMARY"));

            return result;
        }
        catch (AccessDeniedException ex) {
            audit.write(AuditEvent.denied(
                scope, "lookupOrder", elapsedMs(started), "ACCESS_DENIED"));
            throw ex;
        }
        catch (RuntimeException ex) {
            audit.write(AuditEvent.failed(
                scope, "lookupOrder", elapsedMs(started),
                classifySafeErrorCode(ex)));
            throw ex;
        }
    }

    private long elapsedMs(long started) {
        return TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - started);
    }
}
```

`requireServerAuditScope` and `requireTrustedContextValue` are application-defined helpers that must **fail closed** if verified context is missing. `AuditScope` keeps only redacted references; the real `tenantId` and `userId` are used solely for service authorization checks. `classifySafeErrorCode` returns only allowlisted error codes such as `UPSTREAM_TIMEOUT`, `NOT_FOUND`, or `INTERNAL_ERROR`, never `ex.getMessage()`. `AuditEvent` factories must emit only allowlisted fields.

The `@Tool` example above simplifies audit timing. For write tools, move `TOOL_SUCCEEDED` after the transaction actually commits, or use a transactional outbox/commit hook so success is never recorded before durable persistence.

### 10. Reading Identity Safely from `ToolContext`

`tenantId`, `userId`, current permissions, and `requestId` should be populated by the application from security context, never taken from model-generated JSON arguments. Example:

```java
String answer = chatClient.prompt()
    .user(question)
    .tools(orderTools)
    .toolContext(Map.of(
        "tenantId", authenticatedScope.tenantId(),
        "userId", authenticatedScope.userId(),
        "auditScope", auditScopeFactory.fromAuthenticatedScope(authenticatedScope),
        "requestId", requestId))
    .call()
    .content();
```

Keys in `ToolContext` are read by callbacks per request. Yet `ToolContext` is only a transport mechanism; it does not authenticate the caller on its own. Services must still verify permissions using server-confirmed identity.

Never dump raw `context.getContext()` into logs or spans. It may contain access tokens, tenant scopes, session IDs, internal objects, or metadata forwarded to MCP tools. When logging context, select only references from a constructed, validated `AuditScope`.

### 11. Correlating Tool-Call IDs with Outcomes and Audit Events

A model may request multiple tool calls in one response. Each call has an ID so `ToolResponseMessage` matches back to the request. In Spring AI Observability, `spring.ai.tool.call.id` is a trace attribute usable for correlation.

Do not assume a `@Tool` method will always receive the **tool-call ID** directly in `ToolContext`. That ID belongs to the tool-call message and orchestration layer. If an audit row per call is required, instrument `ToolCallingManager` or wrap registered `ToolCallback` instances, linking events to an application-generated business operation ID.

Another option is an observer advisor with `getOrder()` **greater than** `ToolCallingAdvisor.DEFAULT_ORDER` to observe each round. Such an observer can log `TOOL_REQUESTED`, tool name, and sanitized reference IDs, while **never recording `TOOL_SUCCEEDED` merely because a model request appeared**. Execution outcomes must be confirmed at the manager/callback/service boundary.

In streaming mode, partial `ToolCallPart`s are incomplete argument fragments. Never log each chunk as a tool invocation and never execute from partial JSON. Use only completed tool calls and execution events to reconcile invocation counts.

### 12. Auditing Special Branches of the Tool-Calling Loop

A tool-calling loop has several valid terminal branches that audits must distinguish:

| Situation | What to log | What never to infer |
| --- | --- | --- |
| Model proposes tool | `TOOL_REQUESTED` | Tool has not necessarily executed |
| Awaiting human confirmation | `TOOL_CONFIRMATION_REQUIRED` | No side effects have occurred |
| Approver denies | `TOOL_REJECTED`, `approverRef`, and policy version | Never mark as succeeded |
| Tool approved and executed | `TOOL_STARTED`, followed by actual outcome | Approval does not replace authorization |
| Tool-call limit reached | `TOOL_SKIPPED_LIMIT` or `TOOL_PARTIALLY_COMPLETED` | Prior executed tools do not roll back automatically |
| `returnDirect=true` | Tool outcome + direct return path | Absence of a final model completion is not a tool failure |
| Upstream timeout after write request | `TOOL_RESULT_UNKNOWN` until reconciled | Do not claim the operation did not run |

Spring AI 2.1 supports tool call confirmation: when a call in a response requires confirmation, `ToolCallingManager` can pause **before executing any call in that response**. Audit the confirmation request, allow/deny decision, approver identity, and resume timestamp as distinct events.

If a batch with multiple tools hits a limit mid-way, some operations may already have succeeded. Audit success only for callbacks that actually completed; subsequent calls may carry `NOT_STARTED`. Never log "batch success" merely because the model still produced a final answer.

### 13. Keeping Error Details Useful for Investigation Without Exposing Data

Exceptions can carry highly sensitive data: JDBC SQL statements with parameters, URLs with query tokens, payment service error bodies, or internal file paths. Avoid:

```java
auditLogger.error("Tool {} failed: {}", toolName, ex.getMessage(), ex);
```

For shared audit records, map exceptions to stable codes:

```java
String code = switch (classifyException(ex)) {
    case INVALID_INPUT -> "INVALID_ARGUMENT";
    case PERMISSION_DENIED -> "ACCESS_DENIED";
    case UPSTREAM_TIMEOUT -> "UPSTREAM_TIMEOUT";
    case RATE_LIMITED -> "UPSTREAM_RATE_LIMITED";
    default -> "INTERNAL_ERROR";
};

audit.write(AuditEvent.failed(scope, toolName, elapsedMs, code));
```

Technical logs may store stack traces in a separate store with strict access controls and secret scrubbers if incident response requires them. Likewise, tool error responses sent back to the model must be sanitized messages; never push raw `Throwable.toString()` into the conversation and then log the conversation into audits.

### 14. HTTP, Databases, and MCP: Auditing External Interactions

When tools call external services, adding non-sensitive fields like `dependencyAlias`, `httpStatusClass` (`4xx`, `5xx`), and `attemptNumber` can be helpful.

Avoid logging verbatim URLs because query strings may contain tokens, customer IDs, or transaction details. Log registered service aliases (`shipping-service`, `order-db`) and HTTP methods only if genuinely needed.

For MCP servers, `ToolContext` can be converted to metadata depending on the converter. Never propagate session IDs, access tokens, or user permission payloads into audit events from raw MCP payloads. Log **MCP server alias, tool name, status, and latency**, keeping raw requests/responses out of shared logs. Credential scoping and authorization for MCP must be verified at the server-call boundary.

If a timeout happens after a side-effecting request, you cannot assume the remote service rolled back. Audit `UNKNOWN` and store the operation ID/idempotency key (as a reference) for reconciliation. Once the target service confirms status, write a new `TOOL_RECONCILED` event rather than silently mutating the old event.

### 15. Preventing Log Injection and Forged Audit Entries

Arguments, tool results, and user prompts are untrusted data. Attackers can inject newlines, terminal control sequences, or strings mimicking log entries. If the application concatenates raw strings, a crafted response can mislead operators about event boundaries.

Recommended controls:

- Emit structured JSON through a logger/encoder that escapes fields automatically; never concatenate JSON from raw strings.
- Keep a fixed field list and explicit types; never map arbitrary model-generated JSON into logs.
- Strip or normalize control characters, `\r`, `\n`, and Unicode format characters on loggable text fields.
- Bound field lengths and event sizes; prevent oversized tool results from flooding log queues.
- Never take `eventType`, `outcome`, `tenantRef`, or permission names from model text; derive them strictly in code.
- If using logger MDC, store only redacted references; clear MDC after each request and propagate context properly across Reactor/async threads.

An enum `errorCode` is usually safer than a free-form `message`. When operators need a human-readable message, map a fixed string from the error code rather than forwarding upstream or user messages.

### 16. Integrity and Access Control of Audit Storage

Investigative audit logs should be managed as security-critical data:

1. **Separation of duties:** services can only append; users and AI tools have zero edit/delete permissions.
2. **Secure transport:** enforce TLS and authentication between application, collector, and audit storage.
3. **Tamper evidence:** configure append-only/WORM storage where appropriate, or hash chains/signatures with tamper detection.
4. **Access auditing:** audit reads, exports, and deletions performed by administrators on audit data.
5. **Retention:** retain for investigative/regulatory periods and purge per policy, including backups and archives.
6. **Resilience:** monitor broken pipelines, backlogs, and event-write failures.

Hash chains or signatures provide **tamper detection** when keys, checkpoints, and verification environments are protected. They do not make a log store immutable if an attacker can replace both logs and keys. Securing storage and admin privileges remains mandatory.

Audit storage and general application logs can use different retention windows. Do not retain raw payloads longer than necessary just in case investigators might want them later; accumulated sensitive data in log stores is a liability in itself.

### 17. Handling Audit System Failures

No single policy fits every tool category. Define **audit criticality** before deployment:

| Operation category | Typical policy | Notes |
| --- | --- | --- |
| Low-sensitivity lookups | May log async/best-effort with drop alerts | Monitor event drop rate |
| Sensitive data reads | Requires reliable authorization-decision events | Never silently ignore audit failures |
| Payments/deletions/permission changes | Durable audit per business policy before and after operation | Consider rejecting the operation when mandatory audit fails |
| In-transaction DB writes | Audit/outbox in the same transaction when atomicity is needed | Never log `SUCCEEDED` before commit |
| External mutating API calls | Persist intent/operation ID durably, then reconcile outcome | No distributed transaction by default |

If the audit sink fails, log/alert via a separate observability channel without sensitive payloads. For operations requiring mandatory auditing, fail closed or use a transactional outbox so untraceable side effects never happen. For workloads tolerating partial loss, bounded queues can be used alongside overflow monitoring and bounded retries.

Never automatically retry the **entire tool** merely because emitting an audit event failed: the side effect may already have occurred. Retrying audit delivery and retrying business actions are separate policies requiring distinct correlation/idempotency handling.

### 18. Testing Redaction and Audit Accuracy

Tests must prove that **sensitive data is never logged**, not merely that an event was emitted.

**Data tests:**

- Pass a fake token `Bearer audit-test-secret-123` inside `ToolContext`; assert it never appears in logs, traces, or audit events.
- Pass emails, phone numbers, addresses, and `customerId` inside nested JSON arguments; assert only allowlisted fields are logged.
- Tool result returns a customer list; assert audit logs only outcome/count or redacted references.
- Exception message contains a URL with a query token; assert audit holds only `errorCode` and dependency alias.
- HMAC digests remain deterministic within a key version and differ across namespaces, with no raw IDs or keys in output.
- Fields outside the allowlist are ignored when a DTO or tool schema gains new fields.

**Lifecycle tests:**

- `TOOL_REQUESTED` does not emit `TOOL_SUCCEEDED` if the callback never runs.
- Authorization denial records outcome `NOT_EXECUTED` and business services are never invoked.
- Pending confirmation records `PENDING`, with zero success events prior to approval and execution.
- A partially successful batch emits distinct events for succeeded calls and limit-skipped calls.
- Timeout after a write emits `UNKNOWN`, never misclassified as rolled back.
- `returnDirect` still audits tool outcome even without a final model completion.
- Audit success appears only after commit/outbox preconditions succeed.

**Security and operational tests:**

- Strings with newlines, CRLF, quotes, and control characters cannot forge extra events.
- Two tenants sharing identical order numbers never mix audit contexts.
- MDC is cleared when threads are reused; reactive contexts never bleed across tenants.
- Audit sink outages trigger configured fail-closed or degraded behavior.
- Collectors receive zero raw prompts/tool results when `include-content` and `log-prompt` flags are false.
- Audit read/export access is restricted to granted roles and itself audited.

Example test ensuring events contain no secrets:

```java
@Test
void auditNeverContainsSecretsOrRawToolPayload() {
    String fakeToken = "audit-test-secret-123";
    String fakeEmail = "nguyenvana@example.test";

    ToolContext context = new ToolContext(Map.of(
        "tenantId", "tenant-a",
        "userId", "user-7",
        "accessToken", fakeToken,
        "untrustedNote", fakeEmail,
        "auditScope", trustedAuditScope));

    auditedTool.lookupOrder("ORD-2048", context);

    List<AuditEvent> events = inMemoryAuditSink.getEvents();
    String serialized = objectMapper.writeValueAsString(events);

    assertThat(serialized)
        .doesNotContain(fakeToken, fakeEmail, "ORD-2048", "tenant-a", "user-7");
    assertThat(events).extracting(AuditEvent::eventType)
        .contains("TOOL_STARTED", "TOOL_SUCCEEDED");
}
```

This is a skeleton test; `trustedAuditScope`, `auditedTool`, `inMemoryAuditSink`, and `AuditEvent` are application test fixtures. Also test with the real JSON appender and observability exporter, because an event properly redacted in the service could still be logged raw by another interceptor.

### 19. Easy-to-Miss Implementation Mistakes

| Mistake | Consequence | Fix required |
| --- | --- | --- |
| Writing `log.info("Tool args: {}", arguments)` | Leaks PII/tokens into logs | Log action + allowlisted summary |
| Enabling `include-content=true` across production | Spans capture sensitive arguments and results | Keep `false`; enable only when approved with redaction |
| Logging entire `ToolContext` | Exposes principal, tenant, secrets, session | Put only redacted references into audit scope |
| Auditing only model tool requests | Assumes tools ran even when denied/capped | Audit at manager/callback/service |
| Logging success before transaction commit | Audit disagrees with database state | Log after commit or use transactional outbox |
| Hashing IDs with unkeyed SHA-256 | IDs are easily brute-forced | Use keyed/namespaced HMAC or omit field |
| Using `ex.getMessage()` as error label | Leaks upstream internal details | Map to stable error codes |
| Logging every streaming chunk | Log bloat, partial JSON leaks, miscounted calls | Log events once per complete request and execution |
| Relying on sampled traces as sole audit | Critical events are dropped | Maintain a dedicated durable audit sink |
| Logging verbatim upstream URLs | Query strings may carry tokens/PII | Log dependency alias and status class |
| Failing to mask audit exports | Log readers harvest PII | Enforce audit RBAC + masking on query/export |

### 20. Per-Tool Checklist

1. Classify whether the tool is read-only or side-effecting and identify which decisions require auditing.
2. Define an allowlist audit schema with `eventType`, `toolName`, tenant/actor/operation references, outcome, and error code.
3. Construct `ToolContext` from verified identity; never trust model-supplied IDs.
4. Never log raw prompts, completions, tool arguments, tool results, or full context by default.
5. Use HMAC/tokenization only when correlation is required; manage keys separately.
6. Keep `spring.ai.tools.observations.include-content=false` and prompt/completion logging flags set to `false`.
7. Audit at authorization, callback, and service commit points; separate model requests from actual execution.
8. Emit structured JSON, escape/sanitize remaining fields, and bound log payload sizes.
9. Protect the audit sink with append-only permissions, integrity controls, retention, and read-access auditing.
10. Define failure policies for audit sink outages, especially for side-effecting tools.
11. Test redaction across nested arguments, exceptions, MCP metadata, and structured logging exporters.
12. Periodically review access permissions, sampling, collector security, and tool schema changes.

Proper audit logging means preserving **evidence of decisions and actions**, not archiving every byte the model saw. With Spring AI, observations measure the tool-calling loop, while dedicated callback/service audits verify authorization and execution outcomes. By restricting fields, applying controlled identifier redaction, protecting log storage, and testing leak paths, applications can investigate incidents without turning logs into a new store of sensitive data.

### References

- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor and Per-Round Observation](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/confirmation.html)
- [Spring Boot — Structured Logging](https://docs.spring.io/spring-boot/reference/features/logging.html)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP — Logging Vocabulary Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Vocabulary_Cheat_Sheet.html)

Components such as `AuditSink`, `AuditScope`, `AuditFingerprint`, `AuditEvent`, error-code mappings, and audit retention policies in this lesson are application-implemented; Spring AI does not ship a complete business auditing system out of the box. Choose fields, retention, and read permissions according to data sensitivity and regulatory requirements applicable to your production system.
