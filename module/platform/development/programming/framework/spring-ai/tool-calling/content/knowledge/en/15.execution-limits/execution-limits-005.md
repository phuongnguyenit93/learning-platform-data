# Detecting Loops That Repeat the Same Tool or Arguments

In a tool-calling loop, the model can ask the application to call a tool, receive the result, and continue asking for other tools. This cycle is useful when multi-step lookups or business workflows are needed. However, the model can also repeat the exact same call many times: same tool name, same arguments, same result, yet it keeps requesting execution. Without detection, the application wastes tokens, time, and downstream resources; for write tools, repetition can also cause duplicate side effects.

Spring AI provides limits on the number of tool calls per turn, but count-based limits cannot tell whether two calls carry the same intent. For more accurate detection, the application needs to track a fingerprint of the call: tool name combined with canonicalized arguments. The guard must sit before the execution boundary, be scoped per user turn, and allow legitimate repetition cases such as pagination or bounded polling.

## What does a repetition loop look like?

A repetition loop typically exhibits these signs:

- The model calls `lookupOrder` with the same `orderId` multiple times even though the previous tool result already returned sufficient status.
- The model calls `searchProducts` repeatedly with the same query, filters, and page cursor.
- The model calls a tool, receives an error, and requests the exact same tool with the same arguments again without fixing the error condition.
- The model alternates between two tools in the same sequence without producing new data or state.
- The model generates a new tool call ID on each round while the tool name and JSON arguments remain unchanged.

Example:

```text
Round 1: lookupOrder({"orderId":"ORD-2048"})
        -> status: PROCESSING
Round 2: lookupOrder({"orderId":"ORD-2048"})
        -> status: PROCESSING
Round 3: lookupOrder({"orderId":"ORD-2048"})
        -> status: PROCESSING
Round 4: lookupOrder({"orderId":"ORD-2048"})
        -> status: PROCESSING
```

If the application sets no limit, the model may keep requesting the same operation. Meanwhile, the following case is not necessarily a loop:

```text
searchProducts({"query":"keyboard","cursor":"page-1"})
searchProducts({"query":"keyboard","cursor":"page-2"})
searchProducts({"query":"keyboard","cursor":"page-3"})
```

The tool name is the same, but the cursor changes, so this may be valid pagination. The detector must distinguish semantically duplicate calls from calls to the same tool that make progress.

## Distinguishing call-count limits from duplicate-call detection

`DefaultToolCallingManager` in Spring AI 2.1.0 has two default limits per turn:

| Limit | Default | Purpose |
|---|---:|---|
| Calls per tool | 40 | Prevents one tool from being called too many times |
| Total tool calls | 150 | Prevents total executions across all tools from exceeding the threshold |

The manager counts `ToolResponseMessage` instances from the latest `UserMessage` onward. This counter does not compare the tool name and JSON arguments to determine whether two calls are identical. Therefore, 10 calls to `lookupOrder` with 10 different order IDs and 10 calls to `lookupOrder` with the same order ID both consume the same amount of the per-tool limit.

Built-in limits can be configured with properties:

```properties
spring.ai.tools.limits.max-calls-per-tool-default=8
spring.ai.tools.limits.max-calls-per-tool.lookupOrder=4
spring.ai.tools.limits.max-total-tool-calls=25
spring.ai.tools.limits.on-limit-exceeded=THROW
```

`on-limit-exceeded` can also be `RETURN_ERROR_RESPONSE`, in which case the manager skips the limit-exceeding call and creates an error tool response so the model knows the limit was reached. The values above are configuration examples; choose thresholds based on business characteristics and request budget.

These two protection layers solve two different problems:

| Mechanism | Detects | Example |
|---|---|---|
| Spring AI call-count limits | A tool or the whole request is called beyond the allowed count | `lookupOrder` has already been called 8 times in the turn |
| Application repetition guard | The same semantically equivalent call appears past a threshold | `lookupOrder` with `orderId=ORD-2048` is requested repeatedly a third time |

Use both. The total limit protects against cases where the model keeps varying arguments to evade a duplicate detector; the repetition guard catches exact loops even when the total call count is still low.

## Defining what counts as the same call

A basic identifying key should consist of:

```text
fingerprint = toolName + canonicalArguments
```

For example, the following two JSON payloads have the same meaning if property order does not affect the tool contract:

```json
{"orderId":"ORD-2048","includeItems":true}
```

```json
{
  "includeItems": true,
  "orderId": "ORD-2048"
}
```

Under raw string comparison, these two arguments differ because of whitespace and key order. Parse the JSON, recursively sort object keys, and serialize again before computing the fingerprint.

When building a fingerprint, keep in mind:

- Use the tool name together with arguments; do not include the tool call ID because the model can generate a new ID on every iteration.
- Sort JSON object keys to eliminate differences in property ordering.
- Preserve array element order because order can carry business meaning.
- Normalize letter case, internal whitespace in strings, units, or numeric representations only when the tool contract defines those forms as equivalent.
- Do not strip fields that affect the outcome. For example, `cursor`, `page`, `status`, or `includeHistory` can make calls semantically different.
- Do not add random values such as a trace ID to arguments just to bypass the detector. Correlation IDs are not part of business intent.
- If the guard outlives a single request or serves multiple tenants, include the authenticated security scope in the key. For a guard scoped strictly to one request of one user/tenant, scope isolation may already be guaranteed by the guard's lifecycle.

Do not treat calls to two different tools as duplicates simply because they receive the same argument string. For example, `lookupOrder(orderId)` and `getOrderStatus(orderId)` may be two distinct operations. The tool name must be part of the fingerprint.

## Canonicalizing JSON before comparison

A helper can parse arguments into a `JsonNode`, recursively sort keys, and preserve array order:

```java
private JsonNode sortObjectKeys(JsonNode node) {
    if (node.isObject()) {
        ObjectNode sorted = objectMapper.createObjectNode();
        List<String> names = new ArrayList<>();
        node.fieldNames().forEachRemaining(names::add);
        Collections.sort(names);

        for (String name : names) {
            sorted.set(name, sortObjectKeys(node.get(name)));
        }
        return sorted;
    }

    if (node.isArray()) {
        ArrayNode sorted = objectMapper.createArrayNode();
        node.forEach(value -> sorted.add(sortObjectKeys(value)));
        return sorted;
    }

    return node.deepCopy();
}

private String canonicalize(String rawArguments) {
    try {
        JsonNode parsed = objectMapper.readTree(rawArguments);
        if (parsed == null || !parsed.isObject()) {
            throw new IllegalArgumentException("Tool arguments must be a JSON object.");
        }
        return objectMapper.writeValueAsString(sortObjectKeys(parsed));
    }
    catch (JsonProcessingException ex) {
        throw new IllegalArgumentException("Unable to canonicalize tool arguments.", ex);
    }
}
```

This is object-structure-level canonicalization. If the system treats `1`, `1.0`, or two date-time formats as equivalent, normalize those fields according to the business schema before serializing. Do not blindly lowercase all strings or strip whitespace, as that can collapse two genuinely different values into one.

## Tracking repetitions within a single turn

The detector must maintain state per user turn, not a shared mutable counter across all requests. If you put a counting map in a singleton Spring bean without keying by conversation/turn, user A's calls can affect user B and cause false rejections.

A simple policy allows one initial call and one retry with the same fingerprint; the third attempt is blocked. This threshold is just an example and can be configured per tool:

```java
public final class RepeatedToolCallGuard {

    private final int maxIdenticalCalls;
    private final byte[] fingerprintKey;
    private final Map<String, Integer> counts = new HashMap<>();

    public RepeatedToolCallGuard(int maxIdenticalCalls, byte[] fingerprintKey) {
        this.maxIdenticalCalls = maxIdenticalCalls;
        this.fingerprintKey = fingerprintKey.clone();
    }

    public synchronized void checkBatch(List<AssistantMessage.ToolCall> calls) {
        Map<String, Integer> pending = new HashMap<>();

        for (AssistantMessage.ToolCall call : calls) {
            String key = fingerprint(call.name(), canonicalize(call.arguments()));
            int countInBatch = pending.merge(key, 1, Integer::sum);
            int total = counts.getOrDefault(key, 0) + countInBatch;

            if (total > maxIdenticalCalls) {
                throw new RepeatedToolCallException(
                        call.name(), maxIdenticalCalls);
            }
        }

        // Commit counters only after the entire batch passes preflight.
        pending.forEach((key, delta) -> counts.merge(key, delta, Integer::sum));
    }

}
```

In this example, `canonicalize(...)` is the helper from the previous section; `fingerprint(...)` uses HMAC as shown in the next section; `RepeatedToolCallException` is an application-defined exception. The map stores only hashed fingerprints and occurrence counts, never raw arguments.

`checkBatch(...)` inspects all tool calls in a response before the manager executes any callback. If one call exceeds the threshold, the batch is rejected during preflight. Counters are updated only when every call in the batch passes validation, avoiding recording a partial blocked batch.

The guard should be newly created at the start of each user turn. `fingerprintKey` is retrieved from a secret manager or the application's secret configuration:

```java
public String ask(String question) {
    RepeatedToolCallGuard guard = new RepeatedToolCallGuard(2, fingerprintKey);

    ToolCallingChatOptions options = ToolCallingChatOptions.builder()
            .toolCallbacks(toolCallbacks)
            .build();

    Prompt prompt = new Prompt(question, options);
    ChatResponse response = chatModel.call(prompt);

    while (response.hasToolCalls()) {
        List<AssistantMessage.ToolCall> calls =
                response.getResult().getOutput().getToolCalls();

        guard.checkBatch(calls); // Block before callbacks run.

        ToolExecutionResult result =
                toolCallingManager.executeToolCalls(prompt, response);

        if (result.returnDirect()) {
            return convertDirectResult(result);
        }

        prompt = new Prompt(result.conversationHistory(), options);
        response = chatModel.call(prompt);
    }

    return response.getResult().getOutput().getText();
}
```

This example uses an application-controlled `ChatModel` loop. `guard` is a local variable for a single `ask` invocation, so state is not shared across requests. `convertDirectResult(...)` transforms a direct result according to the application's response contract. If `checkBatch(...)` throws `RepeatedToolCallException`, the orchestration layer catches the error and ends the turn with a controlled status such as `REPEATED_TOOL_CALL`; it does not keep sending the same call to the manager.

## Generating safe fingerprints when arguments contain sensitive data

Arguments may contain emails, contract numbers, customer IDs, search queries, or personal data. Never log raw JSON arguments just to compare calls. Place the following HMAC-SHA-256 method inside `RepeatedToolCallGuard` to produce stable keys without storing input values:

```java
private String fingerprint(String toolName, String canonicalArguments) {
    try {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(fingerprintKey, "HmacSHA256"));

        String value = toolName + "\n" + canonicalArguments;
        byte[] digest = mac.doFinal(value.getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(digest);
    }
    catch (GeneralSecurityException ex) {
        throw new IllegalStateException("Unable to generate tool-call fingerprint.", ex);
    }
}
```

`fingerprintKey` must come from a secret manager or secret application configuration; do not hard-code keys in source code and never log the key. Create a new `Mac` instance per call because `Mac` is not designed for concurrent sharing across threads. HMAC is helpful when fingerprints may be persisted or logged; even if keys stay only in memory for a single request, avoid retaining raw arguments unnecessarily.

A fingerprint is not authentication proof and does not replace authorization. It is solely an identifying key for a call in the anti-repetition policy.

## Distinguishing exact repetition from same-tool calls with progress

A detector relying solely on exact fingerprints can catch same tool + same arguments. However, some loops do not reuse identical arguments:

| Call pattern | How to identify | Suggested handling |
|---|---|---|
| Same tool, same arguments | Identical fingerprint | Block when repetition threshold is exceeded |
| Same tool, changing cursor/page | Different fingerprints | Allow a bounded number of pages; detect non-advancing cursors |
| Same tool, continuously changing arguments | Per-tool count increases | Use per-tool and total call limits |
| Two tools alternating A-B-A-B | Repeating fingerprint sequence pattern | Track a sliding window of recent fingerprints and detect cycles |
| Same tool, same arguments, changing results | Same fingerprint but progress may occur over time | Apply a dedicated policy for polling and time limits |

### Detecting multi-tool cycles

For example, the model repeats the sequence:

```text
getPaymentStatus(paymentId)
retryPayment(paymentId)
getPaymentStatus(paymentId)
retryPayment(paymentId)
getPaymentStatus(paymentId)
retryPayment(paymentId)
```

Neither single fingerprint repeats back-to-back, yet the pair `[getPaymentStatus, retryPayment]` repeats. For complex workflows, you can keep a window of the last N fingerprints and check for subsequences repeating two or three times. Enable this mechanism only for flows that need it, because similar sequences can sometimes be valid in batch processing or intentional retries.

### Checking progress instead of only counting calls

A loop makes progress when it produces new information or new state. Depending on the tool, the application can track:

- Whether the cursor or page token has changed.
- Whether new records were returned.
- Whether business status transitioned from `PENDING` to `COMPLETED`/`FAILED`.
- Whether the result contains a new resource ID or version.
- Whether an earlier condition has been resolved.

If the cursor stops advancing or the exact same status is returned repeatedly, stop pagination/polling. For legitimate polling, define a maximum attempt count, an overall deadline, a minimum interval between checks, and explicit stop conditions. Do not let the model decide to poll indefinitely.

## Handling valid polling, retries, and pagination

Not all identical calls are wrong. For example, a `getJobStatus(jobId)` tool may need to be called multiple times because job status changes over time. A read tool may also be called again right after the system updates data.

Instead of disabling the detector for all tools, declare policies per tool:

| Tool type | Suggested policy |
|---|---|
| Stable, read-only lookups | Low repetition threshold; may cache results within the same turn if freshness permits |
| Job status polling | Allow a bounded number of polls with a deadline and minimum interval |
| Pagination | Allow distinct cursors; block if the cursor repeats or stops advancing |
| Transient service retries | Retry in the service/client with backoff and a max attempt cap; do not delegate unbounded retries to the model |
| Data writes or payments | Use an idempotency key in the service; a loop-detection guard does not replace duplicate-transaction prevention |

For write operations, blocking repeated calls at the conversation layer does not guarantee exactly-once execution. A request can time out after the system has already committed. If the model or client resends the same operation, the service needs an idempotency key and must store the result of the first execution to return on valid retries.

## Integrating the guard with automatic ChatClient

By default, `ChatClient` uses `ToolCallingAdvisor` to run the tool-calling loop automatically. The caller receives the final response after the advisor has already executed callbacks, so checking fingerprints after `.call()` is too late to prevent side effects.

There are two integration approaches:

1. **Wrap `ToolCallback` per request:** create a decorator around each callback, pass a request-scoped `RepeatedToolCallGuard` to the decorator, and check the tool name and raw JSON before delegating execution. The decorator must forward `ToolDefinition`, `ToolMetadata`, `call(String)`, and `call(String, ToolContext)` intact to the underlying callback. Never store a shared mutable guard inside a singleton callback.
2. **Control the loop manually or use a custom `ToolCallingAdvisor`:** inspect the entire batch of tool calls before calling the manager. This fits when policy dictates that if one call in a batch is a repetition, none of the calls in the batch should execute.

A callback decorator detects at the boundary of each individual call; if multiple tools run in one batch, earlier callbacks may have already executed before the decorator catches a repeated callback. If you need batch-level preflight to prevent partial side effects, check the `AssistantMessage.ToolCall` list before `executeToolCalls(...)` or customize the manager/advisor at the appropriate point.

When using `ChatClient`, you can pass wrapped callbacks via `.tools(...)` per request. The guard must be created fresh for each user turn and must never be shared between concurrent requests. If a conversation pauses for confirmation and resumes in a subsequent HTTP request, persist guard state by conversation/turn in a server-side store and restore it on resume.

## Deciding what to do when repetition is detected

When the guard detects a threshold breach, the application must choose a clear behavior:

- **Stop the turn:** return a `REPEATED_TOOL_CALL` status to the caller and record the reason. Appropriate when preventing further side effects is critical.
- **Send a controlled error back to the model once:** inform the model that the repeated call was blocked and instruct it to answer from existing results or ask the user. If the model repeats again, end the turn.
- **Reuse existing results:** for read-only tools whose data is still fresh enough, return the cached result instead of calling downstream again. Verify permissions and freshness before using cached results.
- **Ask the user for clarification:** if the model is looping due to missing information, end the chain and ask the user to supply the missing input.

Do not simply return the same error message to the model on every round without a stop threshold. The model may keep calling the same tool, turning repeated errors into a new loop. Once the threshold is exceeded, state must be retained in the guard so the next call cannot execute again.

## Observing loops without exposing arguments

Spring AI emits a Micrometer observation for tool calls named `spring.ai.tool`, including tool name, definition metadata, execution duration, and tracing context if available. You can combine this observation with guard metrics:

- Total calls per tool within a user turn.
- Duplicate fingerprint counts and block counts.
- Stop reason: duplicate invocation, repeated cycle, per-tool limit, total limit, or deadline.
- Elapsed time from first call to the blocked repetition.
- Last service result before the loop stopped.

Do not log raw arguments or sensitive data. If you need to correlate calls, log a truncated HMAC fingerprint alongside the request ID, never the secret used to compute the HMAC. Never log tokens, credentials, customer data, or full prompts solely to debug loops.

## Testing the repetition guard

Test canonicalization, the counting algorithm, and pre-downstream integration separately:

| Test case | Expected result |
|---|---|
| Same tool, same arguments | Identical fingerprint and counter increments |
| JSON with different key order/whitespace | Produces the same fingerprint after canonicalization |
| Array with different element order | Different fingerprint if array order is significant |
| Same tool, different cursor | Not treated as the same call; still subject to per-tool/total limits |
| Two different tool names, same arguments | Not collapsed into one fingerprint |
| Tool call ID changes while arguments stay the same | Still recognized as the same call |
| Threshold exceeded within the same batch | Preflight rejects the batch before callbacks execute |
| Third call exceeding threshold | Throws `RepeatedToolCallException` or returns stop status per policy |
| New user turn starts | New guard starts with an empty counter |
| Two concurrent requests | Request A's counters do not affect request B |
| Permitted polling | Poll count stays within budget and ends on deadline/status |
| Write operation invoked again | Service idempotency prevents duplicate side effects |
| Model continues after error message | Guard still blocks subsequent repetition; no infinite error loop |

Example preflight test:

```java
@Test
void blocksThirdIdenticalInvocationBeforeExecution() {
    RepeatedToolCallGuard guard = new RepeatedToolCallGuard(2, testFingerprintKey);
    AssistantMessage.ToolCall call1 = new AssistantMessage.ToolCall(
            "call-1", "function", "lookupOrder", """{"orderId":"ORD-2048"}""");
    AssistantMessage.ToolCall call2 = new AssistantMessage.ToolCall(
            "call-2", "function", "lookupOrder", """{ "orderId" : "ORD-2048" }""");
    AssistantMessage.ToolCall call3 = new AssistantMessage.ToolCall(
            "call-3", "function", "lookupOrder", """{"orderId":"ORD-2048"}""");

    guard.checkBatch(List.of(call1));
    guard.checkBatch(List.of(call2));

    assertThatThrownBy(() -> guard.checkBatch(List.of(call3)))
            .isInstanceOf(RepeatedToolCallException.class);
}
```

`testFingerprintKey` is a dummy key used only in tests. In integration tests, wire the guard into the orchestration loop and use a mock service to verify that blocked calls never reach repositories or downstream APIs. Also test pagination with changing cursors so the detector does not falsely block valid flows.

## Implementation checklist

1. Enable Spring AI's built-in per-tool and total tool-call limits.
2. Build fingerprints from the tool name and canonicalized JSON arguments.
3. Exclude tool call IDs from fingerprints because IDs change on every model request.
4. Preserve array order and normalize values only when the business schema confirms equivalence.
5. Instantiate the guard per user turn; never share mutable counters across requests.
6. Validate the entire batch before execution if partial side effects must be avoided.
7. Set separate thresholds for polling, pagination, and legitimately retryable tools.
8. Enforce idempotency in services for write operations; a repetition guard does not replace exactly-once guarantees.
9. When the threshold is exceeded, stop or grant the model a bounded recovery opportunity.
10. Never log raw arguments or the fingerprint key.
11. Test key ordering, duplicate batches, advancing cursors, per-turn resets, and concurrent requests.

## Conclusion

Detecting repetition loops requires recognizing call intent rather than merely counting tool invocations. Build fingerprints from the tool name and canonicalized JSON arguments, track them within a single user turn, and block before callbacks execute. Spring AI 2.1.0 provides per-tool and total tool-call limits to protect the budget; an application-level repetition guard adds the ability to spot identical calls. Keep exceptions for pagination, polling, and retries that make progress, use idempotency for write operations, and terminate the loop with an explicit status when the model stops making progress.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html) — automatic loop, `ToolCallingAdvisor`, tool limits, counting, and configuring `DefaultToolCallingManager`.
- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/2.1/api/tools/chatmodel-tool-calling.html) — manual loop, checking `hasToolCalls()`, and execution via `ToolCallingManager`.
- [Spring AI 2.1.x — DefaultToolCallingManager API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/DefaultToolCallingManager.html) — per-tool and total tool-call limits.
- [Spring AI 2.1.x — AssistantMessage.ToolCall API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/AssistantMessage.ToolCall.html) — `id`, `name`, and `arguments` fields of a tool call.
