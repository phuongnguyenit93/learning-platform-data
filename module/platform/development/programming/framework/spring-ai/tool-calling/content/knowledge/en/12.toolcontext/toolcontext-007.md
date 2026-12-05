# Preventing Context Leakage into Tool Results or Logs

`ToolContext` lets the application pass internal data such as `userId`, `tenantId`, request scope, or a correlation ID to a tool method without requiring the model to generate those values. Spring AI sends the tool definition to the model, then passes `ToolContext` directly to the callback at execution time. The context itself is not sent to the model.

However, that does not automatically protect data after the tool runs. Tool results are typically sent back to the model so the model can formulate an answer; exceptions can be turned into messages for the model; logs, traces, memory, and monitoring systems can record data if the application or configuration enables content recording. If a callback returns the entire context object, serializes a full entity, or dumps the whole map into logs, internal data can escape its intended boundary.

This lesson focuses on keeping `ToolContext` within the execution scope, building tool results from an allowlist of fields, handling exceptions safely, designing logs and traces free of sensitive data, and writing tests to detect leaks.

## Understanding the Flow of ToolContext and Tool Results

The processing flow has two distinct data paths:

```mermaid
flowchart TD
    A["Application creates request"] --> B["Attach ToolDefinition and ToolContext"]
    B --> C["Spring AI sends ToolDefinition to model"]
    B --> D["Keep ToolContext on execution side"]
    C --> E["Model returns tool call and JSON arguments"]
    E --> F["Spring AI invokes ToolCallback"]
    D --> F
    F --> G["Application checks permissions and executes service"]
    G --> H["Build filtered result"]
    H --> I["Tool result is sent back to model"]
    I --> J["Model generates final answer"]
    G --> K["Allowlisted log/trace/metrics"]
```

`ToolContext` flows from the application to the callback at the execution step. The model does not receive context as part of the tool schema or JSON arguments. However, the result returned by the callback is a different data path: by default, Spring AI forwards the tool result back to the model so the model can continue the conversation.

| Component | What can it contain? | Who can receive the data? |
|---|---|---|
| Tool definition | Name, description, and input schema | The model provider receives the definition to select and call tools. |
| JSON arguments | Model-generated values such as `customerId`, filters, or date ranges | The callback receives them for validation and execution. |
| `ToolContext` | Application-provided internal data such as user, tenant, request scope | The callback receives it directly; not sent to the model under the standard mechanism. |
| Tool result | String or JSON returned by the callback | Sent back to the model by default; can be returned directly to the caller if `returnDirect` is enabled. |
| Logs, traces, memory | Fields recorded by instrumentation or the application | Log backends, APMs, conversation stores, and anyone with access to those systems. |

Therefore, the key principle is: data does not leak automatically just because it lives in `ToolContext`; data leaks when application code copies it into results, exceptions, conversation messages, logs, or telemetry.

## Defining Which Data Is Allowed to Leave the Callback

Before writing a callback, classify data by intended use. Not every field queried by a service needs to be sent to the model or written to logs.

| Data group | Examples | Appropriate handling |
|---|---|---|
| Authentication secrets | Access tokens, refresh tokens, API keys, passwords, session cookies | Do not place in tool results, prompts, logs, traces, or metrics. Pass only to clients/services that genuinely need them via a secure configuration channel. |
| Internal identifiers and scopes | `userId`, `tenantId`, roles, permissions, internal account ID | Keep in context for permission checks; return only if business logic truly needs it and it is approved. Log using pseudonymous IDs if correlation is needed. |
| Personal data | Email, phone number, address, date of birth, government ID | Return only minimal fields; mask or omit unnecessary fields. Do not write directly to logs. |
| Sensitive business data | Account balance, internal pricing, transaction history, support notes | Choose purpose-built projections; do not serialize entire entities. |
| Technical details | SQL, connection strings, internal hostnames, file paths, stack traces | Do not include in tool results or routine operational logs. Use error codes and controlled diagnostic logs. |
| Safe observability data | Tool name, success/failure status, duration, random request ID | Safe to record per the system's allowlist and retention policy. |

Answer three questions for each field: does the callback need to read it, does the model need to know it, and does the operations team need to see it in logs? The three answers may differ.

## Keeping ToolContext Within the Execution Scope

Put only the data the callback truly needs into the context. If a service only needs `tenantId` to scope a query, do not pass the entire `Authentication`, HTTP request, session, or a user object full of personal data.

```java
Map<String, Object> toolContext = Map.of(
        "tenantId", authenticatedUser.tenantId(),
        "actorRef", auditIdentity.pseudonymousReference(),
        "requestId", requestId
);

String answer = chatClient.prompt()
        .user(question)
        .tools(customerTools)
        .toolContext(toolContext)
        .call()
        .content();
```

`actorRef` in the example is a pseudonymous reference generated by the application under its audit policy; it is not an access token or secret. If the callback needs the real user ID to check permissions, that ID can be passed in context, but do not log the raw map or return it to the model.

### Do Not Turn Context into Part of JSON Arguments

Do not declare `userId`, `tenantId`, roles, or access permissions as parameters for the model to fill in. The model is not an identity authentication source. Obtain those values from the authenticated security context, pass them via `ToolContext`, and enforce permissions in the service on each resource.

### Do Not Store Context in Shared Fields

Callbacks are typically Spring beans reused across many requests. Do not assign `userId`, `tenantId`, tokens, or the current context to a mutable field on a singleton callback. Two concurrent requests could overwrite each other's data, causing cross-tenant access or attributing logs to the wrong actor.

Read context from the current call's parameter, keep variables local, and do not retain context references in caches or shared objects after the callback completes. If handing off to asynchronous processing, pass only a minimal projection and ensure the context stays bound to the specific task.

## Returning Allowlisted DTOs Instead of Entities or Context

A common cause of leaks is a callback returning a JPA entity, a large domain object, or a map containing internal operational data. `DefaultToolCallResultConverter` uses Jackson to serialize the result to a string. If the object carries extra fields like `tenantId`, `internalNotes`, `accessToken`, or nested relations, those fields can appear in the JSON sent back to the model.

Create a dedicated output DTO containing only fields permitted to be disclosed:

```java
public record CustomerToolResult(
        String displayName,
        String accountStatus,
        String supportReference) {
}
```

The tool method reads context to query within the proper scope, then maps the entity to the DTO:

```java
@Component
class CustomerTools {

    private static final Logger log = LoggerFactory.getLogger(CustomerTools.class);

    private final CustomerQueryService customerQueryService;

    CustomerTools(CustomerQueryService customerQueryService) {
        this.customerQueryService = customerQueryService;
    }

    @Tool(description = "Look up display name and account status for a customer the current user is permitted to view")
    public CustomerToolResult getCustomerInfo(
            @ToolParam(description = "System-assigned customer ID") String customerId,
            ToolContext toolContext) {

        String tenantId = requireString(toolContext, "tenantId");
        String requestId = requireString(toolContext, "requestId");

        Customer customer = customerQueryService.findVisibleInTenant(customerId, tenantId);

        CustomerToolResult result = new CustomerToolResult(
                customer.getDisplayName(),
                customer.getAccountStatus().name(),
                customer.getSupportReference()
        );

        log.info("tool_execution tool={} requestId={} outcome={}",
                "getCustomerInfo", requestId, "success");

        return result;
    }

    private String requireString(ToolContext context, String key) {
        Object value = context.getContext().get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalStateException("Missing required execution context");
        }
        return text;
    }
}
```

`Customer`, `CustomerQueryService`, and `requireString` are illustrative application types/helpers. The example logs only the tool name, application-generated request ID, and outcome. It does not log `tenantId`, JSON arguments, entities, or context.

If you do not want the model to see even `supportReference`, remove that field from the DTO. The allowlist should be expressed directly in the return type so reviewers can inspect it easily. Do not rely on Jackson happening to omit certain fields or on `@JsonIgnore` over a large entity as the sole safeguard.

### When to Use ToolCallResultConverter

Spring AI converts tool results into a `String` via `ToolCallResultConverter`; the default converter uses Jackson. For `@Tool` methods, you can configure `resultConverter`; method/function callback builders also support custom converters depending on the version.

A custom converter is useful when you need to standardize formatting, enforce size limits, strip fields, or wrap results in a uniform structure. However, a converter should not be the only line of defense. Return a minimal DTO directly from the service/callback so sensitive data never appears in intermediate objects, debug logs, or elsewhere before serialization.

## Understanding returnDirect

By default, tool results are sent back to the model so the model can continue the conversation. If `returnDirect = true` is set, the result is returned directly to the caller, bypassing the next model turn.

`returnDirect` changes the result destination, not a data-masking mechanism. If the result contains `tenantId`, emails, or internal notes, that data can still reach the end client. Filter the result before returning, whether taking the model-return path or the direct-return path.

With multiple tool calls in a single turn, Spring AI applies `returnDirect` only if all invoked tools have `returnDirect = true`. Therefore, do not rely on this property assuming a batch with sensitive results will automatically stay hidden from the conversation.

## Preventing Exceptions from Carrying Internal Data Back to the Model

When a tool throws an exception, Spring AI routes the error through `ToolExecutionException` and `ToolExecutionExceptionProcessor`. By default, `DefaultToolExecutionExceptionProcessor` sends the `RuntimeException` message back to the model; checked exceptions and `Error` are thrown to the caller. This means an exception with a message like `SQL failed for tenant=... token=...` can become tool result content read by the model.

Produce short, public-safe error messages containing no sensitive values:

```java
try {
    return customerQueryService.findVisibleInTenant(customerId, tenantId);
}
catch (DataAccessException ex) {
    log.error("tool_execution tool={} requestId={} outcome={} errorCode={}",
            "getCustomerInfo", requestId, "failed", "CUSTOMER_LOOKUP_UNAVAILABLE");

    throw new IllegalStateException("Unable to look up customer information right now");
}
```

In the example, the runtime message sent back to the model describes the error only at the business level. The log also contains only the error code and request ID; do not pass `ex` into the logger on normal log channels because the stack trace or root message may contain SQL, query parameters, or internal data.

If errors should be handled by the caller instead of sending error messages back to the model, you can configure:

```properties
spring.ai.tools.throw-exception-on-error=true
```

This property instructs Spring AI to throw the error for the caller to handle. It does not automatically sanitize logs, stack traces, or data written by the application. When using a custom `ToolExecutionExceptionProcessor`, return only sanitized messages or throw according to policy; never serialize entire exceptions, contexts, or requests.

## Designing Allowlisted Logs

Logs should support incident investigation without storing copies of requests or business data. For a tool invocation, the following fields are usually sufficient:

| Log field | Purpose | Example |
|---|---|---|
| `event` | Categorize the event | `tool_execution` |
| `tool_name` | Identify the callback | `getCustomerInfo` |
| `request_id` | Correlate steps of a single request | Random ID generated by the application |
| `tool_call_id` | Link to the tool call if an ID is available | Opaque ID from the model response |
| `outcome` | Status | `success`, `denied`, `failed` |
| `duration_ms` | Measure latency | `42` |
| `error_code` | Classify failures | `CUSTOMER_LOOKUP_UNAVAILABLE` |
| `actor_ref` | Audit correlation without exposing real identity | Policy-based HMAC or pseudonymous ID |

Do not log the following by default:

- The entire `ToolContext` or `toolContext.getContext()`.
- Raw JSON arguments and user prompts.
- Raw tool results or full DTOs.
- Access tokens, session IDs, passwords, API keys, cookies, connection strings, or encryption keys.
- PII, payment data, account details, or unnecessary internal notes.
- `exception.getMessage()` or stack traces that may contain queries and live data in routine operational logs.

If deep investigation is needed, use a separate diagnostic channel with restricted access, explicit retention limits, and an approval process. Do not enable full-payload logging in production as the default troubleshooting approach.

### Pseudonymous IDs and Correlation IDs

Correlation IDs should be generated by the application and used to link logs, traces, and events of the same request. If you need to correlate an actor across multiple events, use a policy-based stable pseudonymous ID, such as an HMAC with a separately managed key. Never use access tokens, session IDs, or email addresses as correlation IDs.

If placing data into MDC, put only safe values such as request ID or pseudonymous ID. Clear MDC when the request finishes and verify context propagation across thread pools/reactive pipelines so data from a previous request never appears in a subsequent request.

## Protecting Traces, Observations, and Metrics

Logs are not the only place storing content. APMs, distributed tracing, and telemetry exporters can store span attributes, exceptions, or baggage.

Spring AI emits observations for tool calls via Micrometer. Information such as tool name, definition metadata, execution duration, and tracing context can be recorded. Exporting arguments and results as span attributes is optional and disabled by default because the data may be sensitive.

Keep the default configuration:

```properties
spring.ai.tools.observations.include-content=false
```

Enable `true` only in test environments with synthetic data, or within an approved, access-restricted diagnostic procedure. Check exporters, collectors, and the APM backend as well; disabling it in the application while manually adding payloads to custom spans still causes leaks.

For metrics, avoid using `userId`, `tenantId`, email, or request ID as labels. High-cardinality values both increase metrics cost and risk exposing information. Use low-cardinality labels such as tool name, outcome, and error type.

## Be Careful with DEBUG, TRACE, and Structured Logging

Spring AI logs key activities at `DEBUG` level. Do not enable `logging.level.org.springframework.ai=DEBUG` or `TRACE` broadly in production without inspecting the exact output of the running release and related loggers.

Spring Boot supports structured logging in JSON, ECS, GELF, and Logstash formats. Structured logging helps parsers handle fields consistently and reduces log injection risk, but it does not automatically strip tokens, PII, or context. You still must choose allowlisted fields before emitting log events.

Example JSON configuration for console and file:

```properties
logging.structured.format.console=ecs
logging.structured.format.file=ecs
```

Never concatenate raw user data directly into log strings. Use fixed templates and parameterization; enforce field length limits, encode appropriately, and sanitize CR/LF and delimiter characters from untrusted data. Parameterized logging alone does not prevent log injection if the encoder still writes unescaped newline characters.

## Controlling Conversation Memory and Data Copies

Tool results may be added to conversation history for the model to use in subsequent turns. If a memory advisor is placed inside the tool loop, tool messages may be saved alongside conversation history. Thus, sensitive data in results can persist beyond the current request.

Check the placement of `MessageChatMemoryAdvisor` relative to `ToolCallingAdvisor`, conversation storage repositories, and analytics replicas. By default, the memory advisor sits outside the tool loop and stores only the final user message and final assistant response; if placing the memory advisor inside the loop, confirm the backend supports tool messages and apply appropriate filtering/retention policies.

Do not assume deleting logs deletes all copies of data. Consider trace backends, memory stores, caches, dead-letter queues, exception monitoring, exports, and backups. Each location has its own retention period, read permissions, and deletion procedures.

## Testing Against Leaks

A good test uses an easily recognizable dummy value as a canary, such as `CTX_CANARY_TENANT_7F3A` or `TOKEN_CANARY_DO_NOT_LOG`. After running the callback, search for these strings across every output the system might store or emit.

| Check channel | Scenario | Expected outcome |
|---|---|---|
| Tool schema | Context contains `tenantId` and `userId` | Context fields do not appear in the schema sent to the model. |
| Tool result | Callback uses context to query data | Result contains only the allowlisted DTO, with no context or internal entity. |
| Model-visible transcript | Tool result is sent back to the model | Contains no tokens, internal tenant IDs, session IDs, or unnecessary PII. |
| `returnDirect` | Callback returns result directly | Caller receives only the filtered DTO; do not treat returnDirect as a security control. |
| Runtime exception | Service throws an exception whose message contains a canary | Tool error sent to the model contains only a sanitized message. |
| Application logs | Both successful and failed callbacks | Contain no raw context, arguments, results, tokens, or sensitive stack traces. |
| Micrometer spans | Observation of a tool call | Arguments and results are not exported when `include-content=false`. |
| Metrics | Multiple users/tenants invoke the same tool | No labels are created from personal identifiers or request IDs. |
| Memory store | Tool loop runs with a memory advisor | Only data permitted for storage appears in conversation history. |
| Concurrent requests | Two tenants call the same callback | Context from one request never appears in results or logs of the other. |

Include unit tests for DTO mappers, result converters, and redaction functions; integration tests for callbacks with `ToolContext`; log capture tests; and observation exporter tests. Test success paths, permission denials, timeouts, exceptions, empty results, and oversized inputs.

## Hands-On Exercise

Build the `getCustomerInfo` tool for a multi-tenant application:

1. Construct `ToolContext` containing `tenantId`, `requestId`, and an application-generated pseudonymous actor ID.
2. Write a callback that reads `tenantId` from context, verifies permissions in the service, and queries the customer belonging to that tenant.
3. Create `CustomerToolResult` containing only `displayName`, `accountStatus`, and `supportReference`.
4. Do not return the `Customer` entity, principal, or context map.
5. Log tool name, request ID, outcome, and duration; do not log JSON arguments or results.
6. Simulate an exception whose message contains a canary secret; verify the message sent back to the model is sanitized.
7. Keep `spring.ai.tools.observations.include-content=false` and verify spans do not contain arguments/results.
8. Invoke concurrently with two different tenants; verify contexts do not mix.
9. Search for the canary secret across logs, traces, tool results, and the memory store after running the tests.

You are done when you can prove that context is only used inside the callback/service, results contain only approved fields, logs/traces are sufficient for investigation without sensitive payloads, and all error paths leak no data.

## Pre-Deployment Checklist

- [ ] `ToolContext` contains only the minimal data needed by the callback.
- [ ] Do not put context, tokens, or access rights into model-generated JSON arguments.
- [ ] Do not store per-request context in mutable fields of singleton callbacks.
- [ ] Callback checks user/tenant permissions on the specific resource.
- [ ] Tool results use an allowlisted DTO/projection, never returning entities or context.
- [ ] `ToolCallResultConverter`, if present, serializes only filtered data.
- [ ] `returnDirect` is understood as changing the result return flow, not a data-hiding mechanism.
- [ ] Exceptions sent back to the model have safe messages; never forward raw `ex.getMessage()`.
- [ ] `spring.ai.tools.observations.include-content=false` in real environments.
- [ ] DEBUG/TRACE is not broadly enabled without reviewing the logged data.
- [ ] Logs contain only allowlisted fields; no tokens, PII, raw arguments, results, or context.
- [ ] Logs are encoded/sanitized, size-bounded, and protected against CR/LF injection.
- [ ] Traces, metrics, MDC, memory, caches, and exporters have all been audited.
- [ ] Canary tests exist for success, error, returnDirect, and concurrent requests.
- [ ] Read permissions, retention periods, and deletion workflows for logs/traces/memory are defined.

## References

- [Spring AI 2.0.2 – Tool Calling and ToolContext](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.0.2 – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring Boot – Logging and Structured Logging](https://docs.spring.io/spring-boot/reference/features/logging.html)
- [OWASP – Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
