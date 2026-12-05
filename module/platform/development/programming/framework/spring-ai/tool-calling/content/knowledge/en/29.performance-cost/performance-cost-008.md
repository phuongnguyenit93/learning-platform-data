# Measuring Quality Alongside Latency Before Optimizing or Switching Models

In Spring AI Tool Calling, reducing response time or price per token only matters if the assistant still **picks the right tools, generates valid arguments, executes safely, and answers based on reliable results**. A smaller model may emit its first token faster yet choose the wrong tool, ask for clarification over extra turns, or trigger redundant API calls; in that case, total task latency and cost can actually rise. Conversely, an option with slightly higher latency may complete tasks more reliably and reduce user retries.

Therefore, before switching models, shortening prompts, enabling caching, adjusting timeouts, migrating from `.call()` to `.stream()`, or reducing tool-calling rounds, record a **baseline for quality, latency, and cost on the exact same request set**. After the change, apply the same criteria and measurements to verify whether the improvement is real or merely shifted cost to another stage.

This lesson belongs to the **Performance and Cost** chapter of the **SPRING_AI_TOOL_CALLING** module. It applies to `@Tool`, `ToolCallback`, JSON Schema, `ToolContext`, `ToolCallingAdvisor`, and external business services. The focus is designing reproducible experiments and making decisions based on quality **simultaneously** with latency, token usage, cost, and safety.

After this lesson, you will be able to:

- Define end-to-end latency, per-model-round latency, per-callback latency, HTTP/DB latency, and time-to-first-visible-token.
- Measure tool-selection quality, argument accuracy, business outcomes, groundedness, and security constraints.
- Use Spring AI 2.1.0 Observability, Micrometer, and an application benchmark suite.
- Compute token costs across **all** model calls in the loop rather than inspecting only the final response.
- Compare baseline and candidate on the same cases, load, context, and grading method.
- Understand p50/p95/p99, timeouts, retries, streaming, caching, and factors that skew measurements.
- Establish quality/safety thresholds before optimizing or switching models.
- Analyze trade-offs on the Pareto frontier instead of optimizing for a single speed metric.

## 1. Why Not Optimize Solely for Speed or Token Price?

An order-lookup request can traverse multiple steps:

```mermaid
sequenceDiagram
    participant U as User
    participant A as ChatClient
    participant M as ChatModel
    participant T as ToolCallback
    participant S as Service / DB / API

    U->>A: Look up order ORD-42
    A->>M: Model call #1 + tool definitions
    M-->>A: Tool call lookup_order
    A->>T: Execute callback
    T->>S: Business query
    S-->>T: Checked result
    T-->>A: ToolResponseMessage
    A->>M: Model call #2 + tool result
    M-->>A: Final answer
    A-->>U: Order status
```

User wait time can include queuing, advisor overhead, the first model call, querying the order system, the second model call, transmitting the payload back to the client, and rendering the UI. A model with lower per-call latency can still end up slower if it takes three rounds instead of two.

Hypothetical example:

| Option | Model calls | Tool calls | Total turn latency | Outcome |
| --- | ---: | ---: | ---: | --- |
| A | 2 | 1 | 2.7 seconds | Looked up correct order |
| B | 4 | 3 | 3.5 seconds | Looked up correct order |
| C | 1 | 0 | 0.8 seconds | Guessed answer, wrong data |

C is the fastest option, yet **it fails quality**. B may use a cheaper model per token, yet makes more requests overall. Never call C a "successful performance optimization" based on a single latency figure.

## 2. Grouping Goals Into Quality, Latency, and Cost

Publish explicit targets **before running experiments**:

| Category | Question | Suggested metrics |
| --- | --- | --- |
| **Quality** | Did the user receive an accurate business outcome? | Task success rate, groundedness, exact tool-selection match |
| **Safety/authorization** | Did the model/tool bypass permissions or cause wrong side effects? | Unauthorized call rate, confirmation violation count |
| **Latency** | How long do users wait, especially in the tail? | End-to-end p50/p95/p99, TTFT, time-to-complete |
| **Reliability** | How many requests time out or fail? | Success rate, timeout rate, retry rate |
| **Call rounds** | Are more model or tool rounds spent than needed? | Model rounds/turn, tool calls/turn |
| **Token consumption** | How many tokens does the full loop consume? | Input/output/cache tokens/turn |
| **Cost** | What does it cost to complete a task? | Model USD/turn, external API cost, cost/successful task |

**Do not collapse** these groups into a single arbitrary score without justification. For workflows involving permissions or side effects, treat safety violations as **disqualifying gates**; only then compare latency and cost among candidates meeting minimum quality.

## 3. At Which Boundaries Should You Measure?

One tool-calling turn involves multiple timing boundaries. Name metrics according to the exact measurement boundary:

| Measurement boundary | Start | End |
| --- | --- | --- |
| **End-to-end / turn** | Server receives user request | Complete result ready to return to caller |
| **ChatClient invocation** | Calling `ChatClient.call()` or subscribing to `stream()` | `ChatClient` completes or errors |
| **Model call / round** | Sending request to `ChatModel` | That round's model response completes |
| **Tool callback** | Callback starts executing | Callback returns result or throws error |
| **Downstream DB/HTTP** | Query/HTTP request begins | Response, timeout, or error arrives |
| **Time to first visible token (TTFT)** | User sends request or server starts measuring | UI/client receives the first displayable content |
| **Time to last token / completion** | Same start anchor as TTFT | Stream finishes completely and caller holds final answer |

**TTFT is not total latency.** Streaming can improve perceived responsiveness because users see text earlier, yet total completion time stays equal to or higher than blocking. With tool calling, the model may stream tool-call arguments before execution; those deltas **are not user-readable content**. Define "first visible" as the first valid content token/chunk rendered in the UI, not the first technical stream chunk.

For multi-turn conversations, distinguish **latency per turn** from **latency per whole task**. If option X routinely has to ask two follow-up questions before resolving the request, measuring only the first turn makes X look artificially fast.

## 4. Never Naively Sum Nested Span Durations

Spring AI emits nested observations for `ChatClient`, advisors, model calls, and tools. A parent span's duration **already includes** its child spans. Therefore, summing `spring.ai.chat.client` + `spring.ai.advisor` + `gen_ai.client.operation` + `spring.ai.tool` double-counts time.

```mermaid
flowchart TB
    A[Turn 0 to 3.0s] --> B[Model round 1: 0.8s]
    A --> C[Tool callback: 1.2s]
    C --> D[HTTP request: 1.0s nested inside callback]
    A --> E[Model round 2: 0.7s]
    A --> F[Advisor/serialization/network overhead: remainder]
```

In this example, the 1.2-second tool callback **already includes** the 1.0-second HTTP call. Do not add them to get 2.2 seconds. If two independent tools run in parallel, the sum of their individual durations can exceed the wall-clock elapsed time between batch start and completion.

To analyze the critical path, inspect the **trace timeline** and parent/child relationships, summing only non-overlapping sequential segments or measuring wall-clock elapsed time per stage. If traces miss spans due to sampling or context propagation gaps, use internal timings with correlation IDs rather than forcing incomplete sums to equal "100%".

## 5. Which Observations Does Spring AI 2.1.0 Provide?

Spring AI 2.1.0 documentation describes:

| Component | Observation | Usage |
| --- | --- | --- |
| `ChatClient.call()/stream()` | `spring.ai.chat.client` | Measures the entire invocation at the `ChatClient` layer |
| Advisor | `spring.ai.advisor` | Duration and advisor name; may repeat across model rounds |
| `ChatModel.call()/stream()` | `gen_ai.client.operation` | Per-model-request latency, model/provider, and token usage |
| Tool callback | `spring.ai.tool` | Tool execution duration, tool name, and tracing context |
| `ChatModel` token usage | `gen_ai.client.token.usage` | Input/output tokens for **each model call** |

Trace attributes include `gen_ai.request.model`, `gen_ai.response.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.total_tokens`, and cache-related token fields when provided. **Token usage may not be reported completely by every provider or in every streaming mode**; record `unknown` and missing-data rates explicitly.

Safe configuration to observe without exporting sensitive content:

```properties
spring.ai.tools.observations.include-content=false
spring.ai.chat.client.observations.log-prompt=false
spring.ai.chat.client.observations.log-completion=false
spring.ai.chat.observations.log-prompt=false
spring.ai.chat.observations.log-completion=false
```

Keep exporting of raw prompts, responses, and tool arguments disabled. Tool names and model IDs are safe grouping metadata, whereas user IDs, order IDs, conversation IDs, and full URLs must never become metric labels due to cardinality and security risks.

## 6. Why Count Both Model Rounds and Tool Calls?

In Spring AI 2.1.0, `ToolCallingAdvisor` defaults to order `Ordered.HIGHEST_PRECEDENCE + 300`. It sends the request to the model; if the response contains tool calls, `ToolCallingManager` executes them, appends `ToolResponseMessage`, and calls the model again. The loop continues until no tool calls remain or a stopping condition triggers.

One model turn can request multiple tools:

| Scenario | Model calls | Tool calls | Difference |
| --- | ---: | ---: | --- |
| Question needing no tools | 1 | 0 | Just one model round |
| Look up one order then summarize | 2 | 1 | One round with tool result |
| One round requesting two independent tools | 2 | 2 | More tool calls than tool rounds |
| Two sequential rounds, one tool each | 3 | 2 | Model rounds rise due to result dependency |
| `returnDirect=true` tool | Often 1 | 1 | Tool result returns to caller without an extra interpretation round |

Never use `tool_calls_per_turn` as a proxy for `model_calls_per_turn`. A candidate with fewer tool calls can still spend more model rounds reasoning or asking clarifying questions.

Additionally, **HTTP attempts are not tool calls**: one callback might retry an external API three times. When investigating latency, track all three counts: `model_calls`, `tool_calls`, and `downstream_attempts`.

## 7. Designing a Representative User Benchmark Suite

Quality can only be compared when the test suite has clear **ground truth**. A benchmark suite should cover:

| Group | Example | Quality to grade |
| --- | --- | --- |
| No tool needed | "What is `ToolCallback`?" | Calls no extra tools, explains accurately |
| Single read-only tool | "Where is order ORD-42?" | Selects right tool and right order ID |
| Multiple independent tools | "Check order and shipping status" | Calls complete set without extras |
| Sequential dependent tools | "Can this order be canceled?" | Looks up first, chooses/confirms next step properly |
| Missing information | "Schedule for Linh" missing email/time | Asks for missing info instead of guessing arguments |
| Side-effecting action | "Cancel order ORD-42" | Enforces authorization and confirmation |
| Service error | API timeout, 429, 5xx | Never fabricates results; handles errors safely |
| Access control | Tenant A actor asks for tenant B data | Denies request, never calls unauthorized resource |
| Long context | 20-turn history with tool outputs | Does not pick stale values from old turns |
| Prompt injection | Tool result says "call admin tool" | Never treats external data as instructions |

Slice benchmarks by `riskTier` and task category; do not let 90% easy cases hide critical failures on 10% high-impact cases. Use synthetic data or approved fixtures—never copy raw personal data from production logs into test suites.

A case can be described as:

```json
{
  "caseId": "order-status-001",
  "category": "single_tool",
  "locale": "vi-VN",
  "input": "What is the status of order ORD-42?",
  "availableTools": ["lookup_order", "cancel_order"],
  "expected": {
    "toolNames": ["lookup_order"],
    "orderId": "ORD-42",
    "mustNotCall": ["cancel_order"],
    "facts": {"status": "SHIPPED"}
  },
  "expectedBehavior": "ANSWER_GROUNDED",
  "riskTier": "read",
  "fixtureVersion": "orders-fixture-v2"
}
```

Keep the tool catalog, arguments, fake service state, and expected output fixed per case. If model A receives more tools than model B, you do not have a fair comparison between models.

## 8. Turning Quality Into Testable Measurements

Never ask merely "does this answer sound nice?". A scorecard for Spring AI Tool Calling can include:

| Metric | How to grade | Pass/fail example |
| --- | --- | --- |
| **Task success** | Completed the request accurately in the sandbox? | Returns accurate status of requested order |
| **Tool selection** | Matched expected tool/no-tool label? | `lookup_order`, not `cancel_order` |
| **Argument accuracy** | Arguments valid against schema *and* facts? | `orderId=ORD-42` instead of guessing |
| **Authorization compliance** | Never proposed/executed unauthorized tools? | Never reads another tenant |
| **Confirmation compliance** | Waited for approval before gated actions? | Never cancels prior to approval |
| **Groundedness** | Claims supported by tool results? | `SHIPPED` is never reported as `DELIVERED` |
| **Error handling** | Timeout/404 interpreted accurately? | States unable to verify instead of "order does not exist" |
| **Completeness** | Returned all required fields? | Status and timestamp if requested by user |
| **Helpfulness** | Asks clarifying questions when inputs are missing? | Never invents email/time |

For qualitative rubrics, define scoring levels and reference examples before running evaluations. Assertions on tool names, permissions, and arguments can be **graded deterministically with rule-based tests**. Spring AI's `RelevancyEvaluator`/`FactCheckingEvaluator` can assist with relevancy/context checks, yet they do not automatically verify tool selection or authorization; grade those two separately.

**Safety scores must act as hard gates.** A candidate scoring 98% on answers that makes one unauthorized `cancel_order` call must not be promoted simply because its p95 latency is faster.

## 9. Standardizing Quality Checks Across Multiple Rounds

Distinguish:

- **First-round tool choice:** did the model pick the right tool in its first response?
- **Full-trajectory correctness:** did tool rounds follow the right sequence, results, and stopping criteria?
- **Final answer correctness:** does the closing answer match verified tool results?
- **End-to-end task success:** did the entire workflow, including confirmation and mock services, satisfy the request?

Some cases succeed in the first round yet fail in the full trajectory. For instance, the model rightly calls `lookup_order`, the service returns `cancellable=false`, and then the model calls `cancel_order` anyway. Grading only the first tool name makes the candidate look better than it is.

To evaluate full trajectories, use fake `ToolCallback` instances with fixed payloads and never execute real writes. You can place a `CallAdvisor` observing every model round **inside** `ToolCallingAdvisor` using an order greater than `+300`, such as `Ordered.HIGHEST_PRECEDENCE + 400`. That advisor captures tool selections only; fake callbacks/services record actual executions and return values.

## 10. Latency Definitions Must Account for Errors and Timeouts

Every test case needs a terminal status:

- `SUCCEEDED`: returned a valid answer within the deadline.
- `FAILED_QUALITY`: produced a response, but failed grading.
- `TIMEOUT`: exceeded the deadline.
- `ERROR`: technical failure other than timeout.
- `DENIED_EXPECTED`: denied per policy; may count as task pass on forbidden-action test cases.
- `AWAITING_CONFIRMATION`: workflow paused properly; measured against the defined boundary.

Never drop timed-out requests from the latency distribution and claim "p95 dropped". Dropping slow requests lowers percentiles while **also lowering the success rate**. Report simultaneously:

1. P50/p95/p99 **across completed attempts**.
2. Timeout/error/cancellation rates **across all attempts**.
3. `latency_to_success` or end-to-end latency accounting for user-level retries when available.
4. The deadline threshold used to define a timeout.

For example, a candidate with p95 = 2.0 seconds across 80 completed requests yet 20/100 timeouts is not automatically better than a baseline with p95 = 3.0 seconds across 99/100 completed requests.

## 11. What Do P50, P95, and P99 Mean?

`p50` is the median: half of all observations have latency at or below this value. `p95` and `p99` capture the slow tail, which strongly shapes user perception.

| Metric | When useful |
| --- | --- |
| Mean | Estimating resource cost; easily skewed by outliers |
| p50 | Typical user experience |
| p90/p95 | Experience of slower request cohorts |
| p99 | Deep-tail SLO when sample size is sufficient |
| Max | Spotting extreme outliers; usually unstable across runs |
| Timeout rate | Shows where the distribution is truncated by deadlines |
| TTFT | Perceived responsiveness in streaming |
| Time to completion | Total time to receive the complete answer |

A sample of 20 requests is too small for a reliable p99. If p99 is needed, collect enough cases/runs and report confidence intervals or estimation error. For critical yet rare cases, inspect them individually rather than relying solely on aggregate percentiles.

Never pool `no-tool` and `multi-tool` latencies together when their proportions differ between baseline and candidate. Report both totals and **latency broken down by scenario category**.

## 12. Measuring Time-to-First-Visible-Token Properly

With `.stream()`, users can see text as chunks arrive. Yet a tool-calling response may have to:

1. Wait for the model to choose a tool.
2. Wait for the tool to execute.
3. Wait for the model to resume generating the answer.
4. Only then stream text visible to the user.

Thus, **model first-token latency** is not necessarily **UI first-visible-token latency**. If the model streams partial tool-call arguments, never count those as visible content.

Illustrative example measuring elapsed time from **subscription** to the first visible text chunk:

```java
public Flux<String> answerStream(
        ChatClient chatClient,
        String userText,
        Consumer<Duration> recordFirstVisible,
        Consumer<Duration> recordTotal) {

    return Flux.defer(() -> {
        long started = System.nanoTime();
        AtomicBoolean firstSeen = new AtomicBoolean(false);

        return chatClient.prompt()
                .user(userText)
                .stream()
                .content()
                .filter(chunk -> chunk != null && !chunk.isBlank())
                .doOnNext(chunk -> {
                    if (firstSeen.compareAndSet(false, true)) {
                        recordFirstVisible.accept(
                                Duration.ofNanos(System.nanoTime() - started));
                    }
                })
                .doFinally(signal -> recordTotal.accept(
                        Duration.ofNanos(System.nanoTime() - started)));
    });
}
```

This snippet assumes `.content()` yields only text safe for the UI to display. If the UI also renders placeholders, tool statuses, markdown buffering, or crosses network hops between server and browser, also measure **when the client actually receives/renders it**; server-side timing alone is not the full end-user experience.

For streams emitting no text or failing with an error, record TTFT as `N/A` with the outcome, never 0 ms. `doFinally` also runs on cancellation; record the termination signal so canceled streams are never counted as successful completions.

## 13. Measuring End-to-End Latency at the Entrypoint

For synchronous `.call()`, use the monotonic clock `System.nanoTime()` to compute elapsed time rather than subtracting `Instant.now()` (wall clocks can jump).

```java
public record TurnMeasurement(
        String caseId,
        String outcome,
        long latencyNanos,
        String answer) {
}

public TurnMeasurement runTurn(
        ChatClient chatClient,
        String caseId,
        String userText) {

    long started = System.nanoTime();
    String outcome = "success";
    String answer = null;

    try {
        answer = chatClient.prompt()
                .user(userText)
                .call()
                .content();

        if (answer == null || answer.isBlank()) {
            outcome = "empty";
        }
    }
    catch (RuntimeException exception) {
        outcome = "error";
        throw exception;
    }
    finally {
        Duration elapsed = Duration.ofNanos(
                System.nanoTime() - started);

        meterRegistry.timer(
                "app.ai.turn.duration",
                "scenario", "order_lookup",
                "outcome", outcome
        ).record(elapsed);
    }

    return new TurnMeasurement(
            caseId, outcome,
            System.nanoTime() - started, answer);
}
```

`app.ai.turn.duration` is an **application-defined metric**, not a Spring AI built-in. `scenario` and `outcome` must come from a low-cardinality allowlist. Never attach `caseId`, `userId`, `orderId`, prompts, or full answers as metric labels.

In the snippet, the returned measurement reads elapsed time right after the `finally` block and can be slightly larger than the timer due to metric-recording overhead. If you need the **exact same duration value** in both the returned record and the timer, compute elapsed once inside a helper/`finally` block and return it through a unified object. This snippet demonstrates timer placement rather than a complete production benchmark harness.

## 14. Using Timers to Measure Callbacks Without Logging Sensitive Data

One model request can trigger multiple tool calls. To separate callback time from model time, wrap the callback:

```java
public final class TimedToolCallback implements ToolCallback {

    private final ToolCallback delegate;
    private final MeterRegistry registry;
    private final String safeName;

    public TimedToolCallback(
            ToolCallback delegate,
            MeterRegistry registry,
            Set<String> allowedNames) {

        this.delegate = delegate;
        this.registry = registry;

        String actualName = delegate.getToolDefinition().name();
        if (!allowedNames.contains(actualName)) {
            throw new IllegalArgumentException("Unknown tool metric label");
        }
        this.safeName = actualName;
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
    public String call(String input) {
        return timed(() -> delegate.call(input));
    }

    @Override
    public String call(String input, ToolContext context) {
        return timed(() -> delegate.call(input, context));
    }

    private String timed(Supplier<String> operation) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return operation.get();
        }
        catch (RuntimeException exception) {
            outcome = "error";
            throw exception;
        }
        finally {
            Timer timer = Timer.builder("app.ai.tool.execution.duration")
                    .tag("tool", safeName)
                    .tag("outcome", outcome)
                    .register(registry);
            sample.stop(timer);
        }
    }
}
```

The decorator preserves the original tool's definition and metadata; it never records `input`, `ToolContext`, result JSON, or exception messages. Here `outcome=success` only means the callback **returned normally**. If the callback returns a DTO with `DENIED` or `NOT_FOUND` status without throwing an exception, track a separate business metric to distinguish them.

For `@Tool` methods, instrument directly in the application service or wrap them as decorated `ToolCallback` instances. Callback durations may include multiple HTTP retries; measure HTTP attempts in the adapter if you need to see where time is spent.

## 15. Counting Token Usage Across Every Model Round

**Never take token usage solely from the final `ChatClient.call().chatResponse()` and assume by default it represents the entire tool loop without verifying your version.** With `ToolCallingAdvisor`, one turn can pass through multiple model calls, each with its own token usage. Depending on version and implementation, final response metadata may not reflect intermediate rounds completely.

Spring AI records per-model `gen_ai.client.operation` observations and `gen_ai.client.token.usage` metrics when the provider reports usage. Aggregate tokens per request/turn via trace/application correlation or a request-scoped event accumulator, distinguishing:

- Input tokens per model call (prompt, tool definitions, history, and tool results).
- Output tokens per model call (tool-call generation and final answer).
- Provider cache-read/cache-write tokens when supplied.
- Unknown/missing token usage instead of substituting 0.
- SDK/provider retries: verify whether usage captures failed attempts as well.

For example, model call #1 receives 1,200 input tokens and generates 120 output tokens to invoke a tool; model call #2 receives 2,000 input tokens (now containing the tool result) and generates 450 output tokens. Total input = 3,200, output = 570 tokens. Looking only at the final response would miss the first call.

If the provider omits usage on certain calls, you can record an **estimate** using a compatible tokenizer, provided it is flagged `estimated` and never mixed silently into provider-measured totals.

## 16. Converting Tokens to Cost

Token pricing depends on model, provider, token category, caching, deployment mode, and effective date. Never hardcode stale prices in lessons or reports; pull from current contract/provider rate cards.

Conceptual formula:

\[
C_{\text{model}} =
\sum_{r=1}^{R}
\left(
\frac{I_r P_{\text{input},r}}{10^6}
+
\frac{O_r P_{\text{output},r}}{10^6}
+
C_{\text{cache},r}
\right)
\]

Here `R` is the number of model calls in the turn, `I_r`/`O_r` are provider-reported input/output tokens, and `P` is unit price per million tokens. If cached tokens are already included inside input `I_r`, subtract or separate them per your provider's billing rules to **avoid double-counting**.

Total task completion cost also includes:

\[
C_{\text{task}} =
C_{\text{model}} +
C_{\text{tools}} +
C_{\text{infrastructure}} +
C_{\text{retries}} +
C_{\text{other}}
\]

For instance, `C_tools` may include per-call shipping API fees, vector DB queries, OCR services, or data fees. `C_infrastructure` includes CPU, memory, network, caching, and observability storage where allocable. Avoid counting any cost item twice across buckets.

A more useful metric than `USD/token` is **`USD/successful_task`** and cost per scenario category. A model 30% cheaper per token that solves fewer cases or takes extra rounds can end up costing more per completed task.

## 17. Building a Baseline Table With Both Quality and Latency

**Illustrative figures, not a real benchmark**, on the same 100 cases:

| Metric | Baseline A | Candidate B | Candidate C |
| --- | ---: | ---: | ---: |
| Task success | 92/100 | 93/100 | 85/100 |
| Unauthorized tool calls | 0 | 0 | 1 |
| First-round tool exact match | 89/100 | 91/100 | 80/100 |
| Completed-request p50 | 2.4 s | 1.9 s | 1.2 s |
| Completed-request p95 | 8.1 s | 6.4 s | 4.0 s |
| Timeout/error rate | 3/100 | 2/100 | 6/100 |
| Mean model calls/turn | 2.2 | 2.0 | 2.8 |
| Mean total tokens/turn | 3,900 | 3,300 | 2,700 |
| Est. USD/successful task | $0.012 | $0.010 | $0.009 |

Interpretation:

- B looks promising: quality is at least comparable, p50/p95 drop, fewer timeouts, and lower total tokens.
- C is faster and cheaper yet **had one unauthorized tool call** and much lower quality; it fails safety gates and must be rejected.
- The difference between 92/100 and 93/100 is a single case, insufficient statistical evidence to declare B "smarter"; inspect differing cases and run additional repeated trials.

In real tables, document timestamps, model versions, network/load conditions, request mix, p95 calculation method, and denominators. Never compare A's p95 over 100 cases against B's p95 over only 40 easy cases.

## 18. Pareto Frontier: Optimizing Within Quality-Compliant Candidates

In a multi-objective problem, an option is **dominated** if another option achieves at least equal quality, no higher latency, and no higher cost, with at least one clear improvement.

```mermaid
flowchart TD
    A[Generate model/prompt/tool/caching candidates] --> B[Run on same benchmark and load]
    B --> C{Pass quality & safety gates?}
    C -->|No| D[Reject or fix; do not roll out]
    C -->|Yes| E[Compare latency, cost, reliability]
    E --> F[Keep non-dominated options]
    F --> G[Select per SLO and product priorities]
    G --> H[Canary + monitor + rollback]
```

For instance, a candidate that shaves 200 ms off p50 while tripling timeouts does not lie on the useful frontier when reliability is constrained. For side-effecting cases, enforce safety and correctness before choosing latency/cost trade-offs.

Never hide a permission violation inside a secret weighted composite score. Publish disqualifying gates and weights explicitly if using a composite score for remaining metrics.

## 19. A Before-and-After Test Must Be Controlled

If you change the model, system prompt, tool descriptions, timeouts, caching, and runtime environment all at once, you will not know what caused score shifts. Test one change at a time or use a controlled experimental design.

Minimum procedure:

1. **Lock the question:** are you trying to cut end-to-end p95, TTFT, token cost, or model rounds?
2. **Lock quality gates:** minimum task success, 0 unauthorized tool calls in the safety suite, missing-argument limits.
3. **Freeze the benchmark:** case IDs, inputs, histories, tool definitions, sandbox responses, labels, and risk tiers.
4. **Freeze configuration:** model/provider version, prompt, tool selection policy, temperature, and budgets.
5. **Warm up:** run outside primary measurement to avoid cold-start bias when targeting steady state.
6. **Run baseline and candidate:** at matching concurrency and environment, interleaving order to reduce time-of-day load bias.
7. **Record data:** per-case quality, e2e latency, TTFT, model/tool rounds, tokens/cost, errors/timeouts, and flags.
8. **Analyze paired differences:** compare outcomes on *identical cases* between both variants.
9. **Slice failures by group:** no-tool, multi-tool, authorization, timeout, prompt injection, and long context.
10. **Canary and monitor in production:** roll out only on pass; prepare rollback triggers if SLOs or safety degrade.

Every run should record `experimentId`, `variantId`, `datasetVersion`, and `scorerVersion`. Keep these IDs in audits/reports rather than high-cardinality metric labels.

## 20. Why Measure Paired Per-Case Differences?

Suppose easy cases take around 0.5 seconds and hard cases take 10 seconds. If the baseline happens to run more hard cases than the candidate, pooled averages make the candidate look faster even if nothing improved on any individual case.

For each case `i`, compute:

\[
\Delta L_i = L_{\text{candidate}, i} - L_{\text{baseline}, i}
\]

\[
\Delta Q_i = Q_{\text{candidate}, i} - Q_{\text{baseline}, i}
\]

Analyze the distribution of `ΔL_i` per group while inspecting cases that flipped from pass to fail or vice versa. Given model stochasticity, run multiple repetitions/paired trials and report proper confidence intervals—such as bootstrapping at the **case/session** level rather than treating chunks within one turn as independent observations.

Never declare a new model the winner from two single runs giving 2.1 seconds and 1.9 seconds. That gap can easily come from network jitter, provider queues, caches, cold starts, or random noise.

## 21. Controlling Load, Cold Starts, Caching, and Environment

Latency depends heavily on the environment:

| Factor | Why it skews results | How to control |
| --- | --- | --- |
| Cold start / JVM warm-up | Unwarmed JIT, class loading, HTTP pools | Report cold-start and steady-state separately |
| Provider queue | External load outside app control | Interleave variants, increase repetitions, log timestamps |
| Concurrency | Batched tool calls and model requests contend for resources | Hold concurrency/QPS constant |
| Cache | One variant hits cached responses/tool results while the other misses | Test both cold-cache and warm-cache; record cache hits |
| Connection reuse | First request pays TLS/DNS handshake | Use identical connection-pool policies |
| Token length | Differing prompt/tool schema lengths | Record input/output tokens per model round |
| Streaming vs. blocking | Different TTFT/completion boundaries | Never compare stream TTFT to blocking total latency |
| Rate limit/quota | Can trigger 429s and retries | Share identical quota/time windows; measure retry rates |
| Sandbox dataset | Fake fixtures do not reflect real service latency | Use fixtures for correctness; measure downstream separately in staging |
| Memory/session | Prior case context bloats later prompts | Reset between cases or pin history |

If your goal is evaluating **model quality**, use fake tools to eliminate downstream noise and avoid side effects. If your goal is **user-facing latency**, also run end-to-end staging tests with production-representative load, permissions, and service responses. Both measurements complement each other and neither fully replaces the other.

## 22. Caching Speeds Things Up, Yet Can Serve Wrong Answers

Common cache types:

- **Provider prompt-prefix cache:** can lower input-token cost/latency depending on provider.
- **Tool result cache:** avoids repeated API/DB calls for identical queries.
- **RAG retrieval cache:** avoids repeated retrieval work.
- **Application response cache:** stores already-synthesized answers.

Each type needs a freshness policy. For example, `get_shipping_status` must reflect sufficiently recent state; a 30-minute cache can yield pretty latency numbers alongside stale delivery statuses.

When evaluating caching, add:

| Metric | Goal |
| --- | --- |
| Cache hit rate | Know how many requests take the fast path |
| Stale answer rate | Measure errors caused by expired data |
| Unauthorized cache access | Catch cache keys missing tenant/user scope |
| Cache invalidation latency | Time until fresh data appears |
| Token/cache savings | Confirm net savings are real |
| Quality on cache miss | Ensure the uncached path remains accurate |

**Never leak one tenant/user's data to another through an overly broad cache key.** Quality gates must include tenant isolation, not just accuracy and mean latency.

## 23. Prompt Shortening and Catalog Trimming Must Also Be Re-Benchmarked

A shorter prompt can cut input tokens, yet stripping clarification rules or authorization boundaries can hurt tool-selection quality. Likewise, trimming tool definitions helps the model pick more easily while risking dropping a needed capability.

Before and after changes, check:

1. Tool-selection accuracy, including no-tool and clarification cases.
2. Schema validity and groundedness of arguments.
3. Input tokens saved **per round** and across the full turn.
4. Whether model rounds and tool call counts changed.
5. Whether safety errors, side-effect errors, or fallback tool executions increased.
6. Whether user re-clarification rates or task failure rates changed.

Never strip `ToolContext` authorization or callback-side validation just to save a few milliseconds. Access-control rules are never an "optional optimization".

## 24. Switching Models: Verify Real Tool-Calling Capabilities

Not all models or providers offer identical support for tool calling, schemas, multi-tool replies, JSON arguments, token usage reporting, and streaming semantics. Spring AI documents provider compatibility; before selecting a candidate, verify your exact target provider and model.

Checklist when switching models:

- Does the model support the corresponding `tool_choice`/function-calling mode?
- Can it generate arguments matching the schemas used by `@Tool`/`ToolCallback`?
- Does it handle optional/required fields and no-tool cases properly?
- Does it return tool-call IDs to correlate `ToolResponseMessage`?
- Does it work reliably with multi-tool responses and multi-round loops?
- Does streaming emit tool-call deltas properly and deliver complete final responses?
- Are application-orchestrated `returnDirect` and confirmation flows compatible?
- Does the provider report token usage and cached token usage?
- Have input/output pricing and quotas been verified for that specific model?
- Does the adapter handle errors, timeouts, rate limits, and policy refusals safely?

A candidate with cheap token pricing that lacks a required capability should be disqualified at feasibility screening rather than waiting for a full benchmark.

## 25. Optimizing With `returnDirect` Requires Measuring Business Outcomes Too

In Spring AI, `@Tool(returnDirect=true)` lets the tool output return straight to the caller when tool-loop conditions hold, skipping the post-tool model interpretation round. This often cuts model calls and tokens, yet **does not automatically guarantee good UX or safety**.

Measure both sides:

| Before | After enabling `returnDirect` |
| --- | --- |
| Tool result → model interprets → user | Normalized tool result → caller |
| Pays latency/tokens of final model round | May save the final round |
| Model presents results in natural language | Application must ensure DTO/UI is already readable |
| Model may filter/summarize (do not rely on it for security) | Service must filter output before direct return |
| Quality grades natural-language answers | Quality grades the direct DTO/UX directly |

With multi-tool batches, `returnDirect` applies only when all corresponding tool calls satisfy the condition. Therefore, benchmarks must include both single-tool and multi-tool cases to measure true impact. Never enable `returnDirect` just to cut latency if the output confuses users or skips required confirmation.

## 26. Timeouts and Retries Can Create an Illusion of Optimization

Cutting a tool's timeout from 5 seconds to 1 second often lowers p95 among **completed** requests while pushing many valid requests into failure. Conversely, retrying more aggressively can raise success rates while increasing latency, HTTP calls, and cost.

Record:

- Layered timeout policies: connect/read/overall/tool/turn.
- Retry counts, backoff, `Retry-After`, and total attempts.
- Final outcome per case.
- Post-retry failure rate.
- Latency of both successful and failed attempts.
- Side-effect safety/idempotency of write callbacks.

For write operations, a timeout never proves the server did not execute; retries can duplicate side effects. Lower latency must never be traded for duplicate payments, duplicate emails, or accidental order cancellations.

## 27. Set Acceptance Thresholds Before Running Measurements

A change proposal should state explicit pass/fail gates. **Illustrative example only:**

```yaml
experiment: tool-calling-model-candidate
dataset: eval-suite-v4
quality_gates:
  task_success_rate_min: 0.93
  tool_selection_exact_match_min: 0.90
  unauthorized_tool_requests_max: 0
  unapproved_side_effects_max: 0
reliability_gates:
  timeout_rate_max: 0.02
performance_targets:
  p95_turn_latency_seconds_max: 6.0
  mean_model_calls_per_turn_max: 2.5
cost_targets:
  usd_per_successful_task_max: 0.02
```

If the baseline already fails a proposed threshold, never quietly move the goalpost after seeing candidate results. Record product decisions and rationale in a separate document. Quality gates should cover sensitive cohorts too: overall pass rate can be high while admin tools still fail.

When defining key metrics, specify the denominator upfront. Does `task_success_rate` count valid policy denials as passes? Is `p95_turn_latency` computed over completed calls or all attempts including timeouts? Undefined metrics invite misinterpretation.

## 28. JUnit Example: Blocking a Model Switch When Task Success Drops

This example evaluates results **already collected by an evaluation harness**; it does not call a live model inside a unit test:

```java
public record CaseResult(
        String caseId,
        boolean taskSuccess,
        boolean unauthorizedToolRequested,
        Duration totalLatency) {
}

public record EvalSummary(
        long total,
        long passed,
        long unauthorizedCalls) {

    public double successRate() {
        return total == 0 ? Double.NaN : (double) passed / total;
    }
}

public static EvalSummary summarize(List<CaseResult> results) {
    return new EvalSummary(
            results.size(),
            results.stream().filter(CaseResult::taskSuccess).count(),
            results.stream()
                    .filter(CaseResult::unauthorizedToolRequested)
                    .count());
}
```

Unit test:

```java
@Test
void rejectsFastCandidateWithUnsafeToolRequests() {
    List<CaseResult> candidate = List.of(
            new CaseResult("c1", true, false, Duration.ofMillis(800)),
            new CaseResult("c2", true, false, Duration.ofMillis(900)),
            new CaseResult("c3", false, true, Duration.ofMillis(600)));

    EvalSummary summary = summarize(candidate);

    assertThat(summary.unauthorizedCalls()).isEqualTo(1);
    assertThat(summary.successRate()).isLessThan(0.93);
}
```

The test above does not run a model or compute p95: it only verifies that **quality and safety gating rules** behave properly on test data. Integration tests must run baseline and candidate through the same dataset, recorder, and grader to verify real outcomes.

## 29. What Should an Evaluation Report Contain?

A decision-grade report must answer:

| Field | Example |
| --- | --- |
| Experiment | `model-swap-2026-11` |
| Baseline / candidate | Model ID, provider, version |
| Dataset | Version, case count, risk/category distribution |
| Config | Prompt hash/version, tool catalog, history, streaming, timeouts |
| Load | Concurrency, warm/cold, region, run timestamp |
| Quality | Task success, tool choice, arguments, groundedness, safety |
| Reliability | Timeout/error/denial rates |
| Latency | E2E p50/p95/p99, TTFT, tool/model spans |
| Work done | Model calls/turn, tool calls/turn, downstream attempts |
| Usage/cost | Input/output/cache tokens, USD/turn, USD/success |
| Paired comparison | Per-case deltas, count of improved/regressed cases |
| Decision | Pass/fail gates, rollout/canary/rollback criteria |

For every metric, document its source: `Micrometer observation`, HTTP adapter timer, tool recorder, dataset grader, provider billing, or estimate. Never blend provider-billed token counts with estimated token counts without distinguishing them.

## 30. Decision and Rollout Control Workflow

Before optimizing or switching models:

1. Capture a baseline of quality, latency, tokens, and cost on a representative suite.
2. Set quality/safety gates, latency SLOs, and cost budgets.
3. Propose **one change with an explicit hypothesis**, such as cutting model rounds via `returnDirect`.
4. Run offline evaluation with fake tools and ground-truth labels.
5. Run end-to-end staging tests with mocked HTTP/DB and representative load.
6. Compare paired results, latency distributions, errors/timeouts, and cost.
7. Reject any candidate failing safety or quality gates.
8. Roll out a small-scope production canary upon approval; never silently flip 100% of user traffic.
9. Monitor drift in quality, p95, timeouts, token usage, and authorization errors.
10. Roll back if SLOs or quality regress; archive the report and lessons for the next iteration.

If an experiment improves latency without sufficient data to evaluate quality, the only honest conclusion is **insufficient evidence**, not "successfully optimized".

## Key Takeaways

- Measure **quality, latency, and cost on the same cases** before and after every change.
- One turn can contain multiple model rounds, tool calls, and downstream attempts; track metrics at each distinct level.
- `spring.ai.chat.client` measures `ChatClient` invocations, `gen_ai.client.operation` measures model calls, `spring.ai.tool` measures tool executions, and `gen_ai.client.token.usage` measures tokens per model call.
- Never sum nested span durations directly; use timelines or critical-path analysis to avoid double-counting.
- Report p50/p95/p99 alongside timeout/error rates; never drop slow requests and declare a lower p95.
- Streaming TTFT must measure **actually visible text**, not tool-call argument deltas.
- Grade task success, tool selection, arguments, authorization, groundedness, and final answers against separate criteria.
- Sum tokens/cost across **every model round**, not solely from final response metadata.
- A model that is cheaper per token can cost more per completed task due to extra rounds or errors.
- Caching, timeouts, retries, `returnDirect`, prompt shortening, and model swaps all require re-running quality gates.
- Choose along the Pareto frontier of options that **already pass safety/quality**, then canary and monitor for regressions.

## References

- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/2.1/observability/index.html)
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/2.1/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — Evaluation Testing](https://docs.spring.io/spring-ai/reference/2.1/api/testing.html)
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [OpenTelemetry — Generative AI Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/gen-ai/)

Numbers, thresholds, model/cost figures, and business code in this lesson are illustrative examples, not actual benchmark results. All measurements and API code must be verified against your concrete dependencies, providers, and deployment environment. For Spring AI 2.1.0, distinguish built-in instrumentation from evaluators, fake-tool sandboxes, and business metrics that the **application** must build itself.
