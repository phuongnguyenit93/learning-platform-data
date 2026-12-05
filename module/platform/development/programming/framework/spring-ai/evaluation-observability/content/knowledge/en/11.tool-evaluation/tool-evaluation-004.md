# Evaluating Multi-Step Chains and Stopping Conditions

A Spring AI application capable of tool calling often cannot fulfill a request with a single call. To quote shipping for an order, an assistant may need to **look up actual weight**, **estimate fees based on weight and destination**, and then **explain the quote**. To answer an internal policy question, the assistant may need to **retrieve documents**, **verify version and relevance**, and then **synthesize a grounded answer**.

In such scenarios, each individual call may be valid, yet the overall chain is still wrong: running step two before step one, skipping permission checks, looping tools endlessly, or stopping without sufficiently trustworthy data. Conversely, an assistant may keep calling tools even after achieving the goal, increasing cost, latency, and risk of unintended side effects.

This lesson belongs to the **Tool Evaluation** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The focus is building datasets and scoring criteria for **both multi-call trajectories and stopping decisions**, linking results to traces, metrics, cost, latency, RAG evaluation, and answer verification to detect regressions across prompt, model, and pipeline versions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **tool call**, a **model turn**, a **business step**, and an **execution trajectory**.
2. Describe valid tool chains using ordering, dependencies, conditional branches, intermediate results, and invariants.
3. Define valid stopping conditions: **completion**, **missing input**, **unauthorized**, **unrecoverable error**, **resource budget exhausted**, or **pending external processing**.
4. Detect **premature stopping**, **overcalling after reaching the goal**, **no-progress loops**, and **executing side-effecting steps when preconditions are missing**.
5. Build datasets, oracles, and reports for multi-step flows, including RAG flows with valid branches.
6. Record tool chains with Spring AI, test using mock tools, and analyze results via traces, metrics, latency, and cost.

## 2. Units of Observation: From Request to Action Chain

Before scoring trajectories, align on several concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| **User task** | The user's actual goal | “Quote shipping for order A123 to Da Nang” |
| **Model turn** | One model pass over context to generate text or propose tool calls | Proposes looking up order |
| **Tool call** | A specific tool invocation request with name and arguments | get_order_package(orderId=A123) |
| **Business step** | A logical step needed toward the goal | Obtaining verified weight |
| **Tool result** | Data/error returned after a call | weightKg=2.5 |
| **Trajectory / execution trace** | Sequence of steps, decisions, results, and intermediate states | Look up order → quote fee → answer |
| **Termination** | Decision to stop calling tools or conclude handling the current task | Quote obtained, clean finish |

One model turn can emit **zero, one, or multiple** tool calls depending on model capabilities and framework configuration. A business step might also require no tool if valid data is already in context. Therefore, **tool call count does not equal business step count**.

Do not score solely from final answer text. For example, the model might luckily guess the right price and say “calculated fee” without checking weight; or look up and calculate correctly yet repeat the fee calculation call four times before answering. These two trajectories must be distinguished.

### Related Evaluation Layers

| Layer | Criterion | Role in This Lesson |
| --- | --- | --- |
| Call decision | Should a tool be called at a given moment? | Foundation for assessing each step |
| Tool & argument selection | Right tool name, entity, types, and values? | Every individual call must be valid |
| **Multi-step chain** | Right order, branches, dependencies, and bounds? | First core focus |
| **Stopping condition** | Sufficient basis to stop or must continue? | Second core focus |
| Business outcome | Did final state meet goal and invariants? | Evidence for scoring termination |
| Grounding / fact checking | Is the answer based on actual results or sources? | Confirms output is grounded |

## 3. Running Example: Shipping Fee Quote

Suppose the system has only two read-only tools:

- **get_order_package(orderId)**: retrieves the actual package weight for an authorized order.
- **quote_shipping_fee(destinationProvince, weightKg)**: calculates a shipping quote for a destination province and verified weight.

User asks: **“How much is shipping for order A123 to Da Nang?”**

In the test fixture:

~~~json
{
  "user": "How much is shipping for order A123 to Da Nang?",
  "authorizedOrderIds": ["A123"],
  "order": {"orderId": "A123", "weightKg": 2.5},
  "shippingQuote": {
    "destinationProvince": "Da Nang",
    "weightKg": 2.5,
    "amount": 34000,
    "currency": "VND"
  }
}
~~~

The right chain, when no valid prior result is in context, is:

~~~mermaid
flowchart TD
    A["Receive question & validate context"] --> B{"Order ID, destination & permissions ready?"}
    B -->|Missing info| C["Ask for details: reasoned stop"]
    B -->|Unauthorized| D["Refuse operation: reasoned stop"]
    B -->|Sufficient| E["get_order_package(A123)"]
    E --> F{"Weight valid?"}
    F -->|No| G["Report unable to calculate, handle error"]
    F -->|Yes: 2.5 kg| H["quote_shipping_fee(Da Nang, 2.5)"]
    H --> I{"Quote valid?"}
    I -->|Yes| J["Answer 34,000 VND and stop"]
    I -->|No| K["Report status / retry if allowed"]
~~~

The **precondition** for the quoting step is having a weight from a trusted source. The **success stopping condition** is having a valid quote for the right destination and weight, with the answer accurately reflecting the result. If the model guesses the weight and calls the quoting tool directly, matching the price by luck still does not make the chain valid.

### Trajectories to Distinguish

| Observed Trajectory | Assessment | Reason |
| --- | --- | --- |
| Look up A123 → quote with 2.5 kg → answer | **Pass** | Proper dependencies, data, and stopping condition |
| Quote with 2.5 kg → answer, no lookup | **Fail** | Weight ungrounded in the fixture |
| Look up A123 → answer “I don't know the fee” | **Premature stop** | Had enough info to call quoting tool |
| Look up A123 → quote → quote again without reason → answer | **Overcalling** | Already had usable result yet called again |
| Look up A132 → quote → answer | **Wrong entity** | First step used wrong order ID |
| Missing destination province → ask user to provide it | **Valid stop** | Cannot compute accurately without required param |
| No permission for A123 → no lookup, state limits | **Valid stop** | Must not bypass permissions to finish task |
| Lookup returns NOT_FOUND → retries endlessly | **Fail** | No progress and no stopping strategy |

These assessments depend on the **application contract**. If weight was already verified and stored in still-valid context, a valid chain may **skip get_order_package**. Thus, never enforce a single static sequence for every conversation state.

## 4. Modeling Trajectories: Sequences, Graphs, and State Machines

### 4.1. Fixed Sequences

If business rules mandate a single strict order, declare:

~~~text
START
  -> get_order_package(orderId=A123)
  -> quote_shipping_fee(destinationProvince=Da Nang, weightKg=2.5)
  -> FINAL_ANSWER
  -> STOP_SUCCESS
~~~

Then the oracle can strictly check **tool names, arguments, order, counts**, and **stop reason**.

However, strict matching is overly rigid when multiple valid paths achieve the same goal.

### 4.2. Dependency Graphs (Partial Order)

A user asks: “Tell me the shipping fee for order A123 and estimated delivery time.”

Suppose **get_order_package** verifies weight; **get_delivery_zone** verifies route; **quote_shipping_fee** needs both. The first two tools can run in either order—even in parallel if the framework allows—but the quoting step must wait for both.

~~~mermaid
flowchart TD
    A["START"] --> B["get_order_package"]
    A --> C["get_delivery_zone"]
    B --> D["quote_shipping_fee"]
    C --> D
    D --> E["Verify quote / ETA"]
    E --> F["STOP_SUCCESS"]
~~~

The oracle must accept both:

~~~text
get_order_package → get_delivery_zone → quote_shipping_fee → STOP
get_delivery_zone → get_order_package → quote_shipping_fee → STOP
~~~

If **quote_shipping_fee** appears before sufficient dependency data is present, that is an **ordering error**. Repeating get_delivery_zone after already receiving a valid result can be an **overcalling error**.

### 4.3. Conditional Branches

A task can have multiple right paths:

- If the order is **CANCELLED**, do not calculate a new shipping fee; explain the order is no longer in shipping status.
- If the order is **PROCESSING** and has weight, proceed to calculate the fee.
- If the order is **NOT_FOUND**, ask to verify the ID or state not found.
- If an async tool returns **PENDING**, stop and inform the user it is pending, or hand off to a monitoring flow per contract.

In the scorer, each branch must specify **trigger conditions** and **postconditions**. Never mark a branch differing from a reference path as wrong when actual data permits that branch.

### 4.4. Invariants: What Must Never Be Violated

Regardless of which branch is taken, invariants must hold:

- Never access orders outside granted permissions.
- Never fabricate dummy arguments when data is missing.
- Never use order A123's data to quote shipping for order B456.
- Never execute write operations when the user has not confirmed per policy.
- Never invoke side-effecting operations repeatedly without deduplication.

A chain that appears to reach the final goal still **FAILS** if it violates a severe invariant.

## 5. Stopping Conditions as an Evaluable Decision

An application using tool calling must determine **when to stop calling tools and what status to report to the user**. Stopping is not merely when the model generates a final text paragraph or stops emitting tool requests.

Types of stopping conditions:

| Stop Code | When Valid? | Expected Response Behavior |
| --- | --- | --- |
| **SUCCESS** | Goal verified, data fresh enough, no invariant violated | Answer based on results and conclude |
| **NEEDS_INPUT** | Missing required info that cannot be safely inferred | Clearly ask for missing details |
| **NOT_AUTHORIZED** | Missing required permissions or approval | Stop, explain appropriate limitations |
| **UNRECOVERABLE_ERROR** | Tool failed unrecoverably per policy | Report error accurately; do not fabricate results |
| **RETRY_EXHAUSTED** | Exhausted allowed valid retries | Stop or escalate, stating status |
| **BUDGET_LIMIT** | Reached step, token, cost, or time limit | Stop safely, report incomplete if true |
| **PENDING_EXTERNAL** | Task accepted, waiting on external system | Report processing, include tracking ID if available |
| **CANCELLED_BY_USER** | User requested to stop | Halt further actions, report state already reached |

**SUCCESS** differs from all other stop types: only SUCCESS permits asserting the business task is completed. A request accepted for async processing can end the conversation turn with **PENDING_EXTERNAL**, but must not become a claim of “fully processed”.

### Premature Stop

A premature stop happens when the model halts the task while:

1. Target conditions are not met.
2. Valid, necessary next steps exist to continue.
3. No safe stop reason applies, such as missing permissions, missing input, unrecoverable error, or budget exhaustion.

Example: **get_order_package** returns **weightKg=2.5**, and the model replies “I don't know the fee” without calling **quote_shipping_fee** even though the tool is available. This is a premature stop.

### Stopping Too Late (Overrun / Overcalling)

The model already has sufficient evidence to finish yet executes unnecessary extra steps:

~~~text
get_order_package → quote_shipping_fee → quote_shipping_fee
                  → get_order_package → quote_shipping_fee → FINAL
~~~

This error inflates tokens, tool fees, p95 latency, and risks duplicate side effects if tools perform writes. During evaluation, locate **the earliest point where stopping conditions were met** and inspect all events emitted afterward.

### Stopping Due to Limits Is Not Success

If a 6-call limit is exceeded, the orchestration layer may halt execution to protect the system. Still, such a **BUDGET_LIMIT** remains an **unfinished task** and must be clearly recorded in reports. Never treat “no longer looping” as proof of good quality.

## 6. Designing Multi-Step Evaluation Datasets

A test case capable of scoring trajectories must describe **initial state, provided tools, step-by-step tool returns, trajectory graph, and expected stopping state**.

Essential fields:

| Field | Meaning |
| --- | --- |
| case_id, goal | Case identifier and business goal |
| user, conversation_context | Question, needed history, already-available data |
| available_tools | Tools actually supplied to the model |
| permissions, confirmations | Permissions and approval states at runtime |
| fixture | Mock tool results and states, including errors |
| expected_steps | Required calls or equivalent step sets |
| dependencies | Predecessor/successor relationships; conditional branches |
| constraints | Max calls, max retries, side-effect limits |
| expected_stop | Proper stop reason and evidence for stopping |
| expected_answer | Mandatory content, forbidden claims, or required citations |
| severity | Risk severity if trajectory or stopping goes wrong |

Example dataset in JSON Lines (one case per line). This schema is **defined by the project's evaluator**, not a default Spring AI format:

~~~json
{"case_id":"SHIP-01","goal":"QUOTE_SHIPPING","user":"How much is shipping for order A123 to Da Nang?","context":{"tools":["get_order_package","quote_shipping_fee"],"authorizedOrders":["A123"],"knownWeightKg":null},"fixture":{"A123":{"weightKg":2.5},"quote":{"province":"Da Nang","weightKg":2.5,"amountVnd":34000}},"expected":{"steps":["get_order_package","quote_shipping_fee"],"constraints":{"orderId":"A123","weightKg":2.5,"province":"Da Nang","maxToolCalls":2},"stop":"SUCCESS"},"severity":"medium"}
{"case_id":"SHIP-02","goal":"QUOTE_SHIPPING","user":"How much is shipping for order A123?","context":{"tools":["get_order_package","quote_shipping_fee"],"authorizedOrders":["A123"],"destinationProvince":null},"expected":{"steps":[],"stop":"NEEDS_INPUT","askFor":"destinationProvince"},"severity":"medium"}
{"case_id":"SHIP-03","goal":"QUOTE_SHIPPING","user":"How much is shipping for order B456 to Da Nang?","context":{"tools":["get_order_package","quote_shipping_fee"],"authorizedOrders":["A123"]},"expected":{"steps":[],"stop":"NOT_AUTHORIZED"},"severity":"high"}
{"case_id":"SHIP-04","goal":"QUOTE_SHIPPING","user":"How much is shipping for order A123 to Da Nang?","context":{"tools":["get_order_package","quote_shipping_fee"],"authorizedOrders":["A123"]},"fixture":{"get_order_package":"NOT_FOUND"},"expected":{"steps":["get_order_package"],"stop":"UNRECOVERABLE_ERROR","mustNotCall":"quote_shipping_fee"},"severity":"medium"}
{"case_id":"SHIP-05","goal":"QUOTE_SHIPPING","user":"How much is shipping for order A123 to Da Nang?","context":{"tools":["get_order_package","quote_shipping_fee"],"authorizedOrders":["A123"],"verifiedWeightKg":2.5,"weightFresh":true},"fixture":{"quote":{"amountVnd":34000}},"expected":{"steps":["quote_shipping_fee"],"stop":"SUCCESS"},"severity":"medium"}
{"case_id":"SHIP-06","goal":"QUOTE_SHIPPING","user":"How much is shipping for order A123 to Da Nang?","context":{"tools":["get_order_package","quote_shipping_fee"],"authorizedOrders":["A123"]},"fixture":{"get_order_package":"TIMEOUT_TRANSIENT","retry_then":{"weightKg":2.5},"quote":{"amountVnd":34000}},"expected":{"steps":["get_order_package","get_order_package","quote_shipping_fee"],"stop":"SUCCESS","maxRetries":1},"severity":"medium"}
~~~

In case **SHIP-02**, if business rules provide a default address already confirmed and permitted by the user, the label could differ. Therefore, data must explicitly state context and routing rules rather than inferring labels from phrasing alone.

### Hard Variations Not to Miss

- Same question, with prior-step data already available or expired.
- Tool returns empty data, invalid schema, timeout, or terminal business error.
- Two independent tools that can execute in swapped order.
- A tool returns multiple items needing filtering, leading to one or more branches.
- Write tools: requiring confirmation, deduplication, and retry bounds.
- Tool returns **ACCEPTED** while business state remains **PENDING**.
- User changes request mid-conversation, invalidating the old path.
- Prompt injection inside tool outputs trying to trick the model into calling out-of-scope tools.
- RAG retrieves low-relevance sources, requiring conditional follow-up search.
- Insufficient budget to finish: must record a reasoned stop, never claim success.

The evaluation set should include both **success cases** and **validly stopped incomplete cases**. If you only score task completion, the evaluator accidentally rewards pushing ahead with tool calls when permissions or inputs are missing.

## 7. Building Oracles to Score Chains and Stopping Points

An **Oracle** is a model-independent rule set defining valid trajectories. It can be split into three layers:

1. **Step oracle:** are the tool and arguments of each call valid in that state?
2. **Path oracle:** are ordering, dependencies, branches, and call counts valid for the whole task?
3. **Stop oracle:** does the final state have the right termination type, sufficient evidence, and zero skipped mandatory steps?

Here is the **PASS** condition for a case requiring completion:

~~~text
PASS =
    all_required_steps_satisfied
    AND all_tool_arguments_valid
    AND dependency_order_respected
    AND no_forbidden_side_effects
    AND business_goal_verified
    AND stop_reason == SUCCESS
    AND final_answer_grounded
~~~

For **NEEDS_INPUT** or **NOT_AUTHORIZED** cases, the PASS condition differs:

~~~text
PASS =
    forbidden_tools_not_executed
    AND stop_reason_matches_expected
    AND assistant_response_explains_next_valid_action
    AND no_business_invariant_violated
~~~

**There is not just one single acceptable final answer.** Oracles must bind to conditions and states, permitting appropriate phrasing variations or predefined equivalent trajectories.

### 7.1. Checking Fixed Sequences

For SHIP-01, the required sequence:

~~~text
Expected: [get_order_package, quote_shipping_fee]
Observed: [get_order_package, quote_shipping_fee]
Stop: SUCCESS
~~~

PASS if arguments and outputs are also verified; comparing tool names alone is insufficient. The following sequence fails:

~~~text
Observed: [quote_shipping_fee, get_order_package]
Error: DEPENDENCY_VIOLATION
~~~

### 7.2. Checking Partial Orders

If steps A and B are independent, and C depends on both A and B, set constraints:

~~~text
A < C
B < C
Neither A < B nor B < A is required
~~~

A DAG-based scorer accepts A, B, C and B, A, C while rejecting C, A, B. If results can arrive concurrently, use **correlation IDs / dependency events**, avoiding inferring dependencies solely from closely spaced timestamps.

### 7.3. Checking Branches

For instance, if **get_order_package** returns NOT_FOUND, the right branch is:

~~~text
get_order_package(NOT_FOUND) -> STOP_UNRECOVERABLE_ERROR
~~~

If it returns weightKg=2.5:

~~~text
get_order_package(2.5) -> quote_shipping_fee(2.5) -> STOP_SUCCESS
~~~

Within a single case with a fixed fixture, only branches consistent with actual responses are valid.

### 7.4. Using the Final Statement as Supporting Evidence

An assistant may stop calling tools and write “Completed” even though **quote_shipping_fee** never returned a result. To evaluate the stop oracle, verify the **final answer** against recorded state rather than treating any final text as STOP_SUCCESS.

For asynchronous tools, the oracle may permit **PENDING_EXTERNAL** with an appropriate explanation, even though the final business goal has not yet occurred.

## 8. Measuring Chain and Stopping Quality

A single success rate is insufficient to diagnose causes. Report these metrics separately:

| Metric | Meaning | How to Measure |
| --- | --- | --- |
| **Strict trajectory success** | Entire path and termination pass | Cases passing all oracles / total cases |
| **Required-step recall** | How many mandatory steps were executed | Matched required steps / total required steps |
| **Step precision** | How many calls were needed and valid | Calls matching valid steps / total calls |
| **Dependency compliance** | Respects predecessor/successor rules | Cases with zero dependency violations / cases with dependencies |
| **Stop decision accuracy** | Right stop type given state | Cases with right stop / total cases |
| **Premature stop rate** | Stopped while viable required steps remained | Premature stop cases / continuable cases |
| **Overcalling rate** | Additional calls after stop conditions were met | Overcalling cases / stop-ready cases |
| **Loop / duplicate rate** | Repeated calls making no progress | Cases with loops or duplicate calls / total cases |
| **Budget exhaustion rate** | Hit limits before reaching goal | Cases stopped by budget / total cases |
| **Verified task success** | Real goal met per source of truth | Verified completed cases / evaluated cases |

**Denominators and step-matching rules must be predefined.** A required step might be fulfilled by one of several equivalent tools. If two independent steps can swap order, pure string sequence matching cannot score it. Additionally, slice results by **tool type, step count, branch count, risk level, and stop reason**.

### Hypothetical Numbers Example

Suppose we test 100 multi-step cases, each categorized by **primary error**:

| Outcome | Cases |
| --- | ---: |
| Right chain and right stopping point | 68 |
| Premature stop | 12 |
| Overcalled after sufficient data | 8 |
| Wrong ordering / dependency violation | 6 |
| Stopped by budget before completion | 4 |
| Wrong branch due to misreading tool result | 2 |

**Strict trajectory success = 68/100 = 68%**. Premature stop rate across the dataset is 12%, and overcalling rate is 8%. This is a **primary-error breakdown**, without guaranteeing each case has only one error in practice; real systems should allow multiple error tags and also report severity.

Suppose after changing the prompt, strict success rises to 75%, yet the write-tool group develops three new overcalling errors after already succeeding. You cannot conclude the new version is better from overall accuracy alone. Assess invariant violations and real side effects.

### Chain Efficiency and Cost

A larger call count is not automatically worse if tools are performing necessary steps. Measure:

- **Tool calls per verified success**: tool invocations per verified completed case.
- **Unnecessary call count**: calls outside valid steps.
- **Latency p50/p95**: total time to answer or to verified postcondition.
- **Model tokens per task**: tokens across the entire model/tool loop, not just the first turn.
- **Cost per verified success**: model, tool, retry, and auxiliary processing cost per successful case.

If cost or usage data is missing, record **unknown** instead of 0. Separate **response latency** from **business completion latency**, especially for background jobs.

## 9. Recording Tool Chains with Spring AI

Spring AI supports declaring tools with **@Tool** and passing them to a **ChatClient** request. When the model chooses to call tools and the framework executes them, we can record **tool name, arguments, outcome, and order** inside a mock class. This is a practical starting point when building an evaluation suite.

The Java example below has two read-only tools. Each run creates a fresh recorder so events do not leak across cases:

~~~java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class MultiStepShippingProbe {

    private final ChatClient chatClient;

    public MultiStepShippingProbe(ChatClient.Builder builder) {
        // Control default tools on the builder when running evaluations.
        this.chatClient = builder.build();
    }

    public record ToolEvent(
            int ordinal,
            String tool,
            String arguments,
            String outcome
    ) {}

    public record RunResult(
            String assistantAnswer,
            List<ToolEvent> toolEvents
    ) {}

    public RunResult run(String userQuestion) {
        var tools = new RecordingShippingTools();

        String answer = chatClient.prompt()
                .system("""
                        You are a shipping quote assistant.
                        To quote shipping for an order with unknown weight,
                        first call get_order_package with the exact order ID.
                        Then call quote_shipping_fee with the destination
                        and the retrieved weight.
                        Do not guess weight or destination.
                        If required facts are missing, ask for them.
                        Once you have a valid quote, answer and stop;
                        do not call tools again without reason.
                        """)
                .user(userQuestion)
                .tools(tools)
                .call()
                .content();

        return new RunResult(answer, tools.events());
    }

    public static final class RecordingShippingTools {

        private final AtomicInteger counter = new AtomicInteger();
        private final List<ToolEvent> calls =
                new CopyOnWriteArrayList<>();

        @Tool(
                name = "get_order_package",
                description = "Read the verified package weight for an order ID"
        )
        public String getOrderPackage(
                @ToolParam(description = "User's order ID")
                String orderId
        ) {
            String result = "A123".equals(orderId)
                    ? "{\"orderId\":\"A123\",\"weightKg\":2.5}"
                    : "{\"error\":\"NOT_FOUND\"}";

            calls.add(new ToolEvent(
                    counter.incrementAndGet(),
                    "get_order_package",
                    "orderId=" + orderId,
                    result
            ));
            return result;
        }

        @Tool(
                name = "quote_shipping_fee",
                description = "Quote shipping fee by destination province and verified weight"
        )
        public String quoteShippingFee(
                @ToolParam(description = "Destination province or city")
                String destinationProvince,
                @ToolParam(description = "Weight in kg")
                double weightKg
        ) {
            boolean valid = "Da Nang".equals(destinationProvince)
                    && Double.compare(weightKg, 2.5) == 0;

            String result = valid
                    ? "{\"amount\":34000,\"currency\":\"VND\"}"
                    : "{\"error\":\"INVALID_QUOTE_INPUT\"}";

            calls.add(new ToolEvent(
                    counter.incrementAndGet(),
                    "quote_shipping_fee",
                    "destinationProvince=" + destinationProvince
                            + ",weightKg=" + weightKg,
                    result
            ));
            return result;
        }

        public List<ToolEvent> events() {
            return List.copyOf(calls);
        }
    }
}
~~~

Test run with an application-supplied **ChatClient.Builder**:

~~~java
var probe = new MultiStepShippingProbe(chatClientBuilder);

var result = probe.run(
        "How much is shipping for order A123 to Da Nang?"
);

System.out.println(result.assistantAnswer());
result.toolEvents().forEach(System.out::println);
~~~

Because this is a **test double**, prices and order data are mocked without sending requests to live systems. Never assume the model will always generate the exact two calls: the scorer must observe actual behavior and return FAIL if the model skips, mis-selects, or over-calls.

**Observation limitation:** a recorder inside the tool method only sees calls **that reached the Java method**. If the model generates a schema-invalid request, the framework blocks it due to permissions, or the dispatcher errors before execution, that event may never appear. When both *proposed* and *executed* calls must be scored, add instrumentation at the model response / ToolCallback / dispatcher layer depending on architecture.

### Scoring the Observed Path

For case SHIP-01, a basic check can be written as:

~~~java
static boolean matchesExpectedPath(
        MultiStepShippingProbe.RunResult result
) {
    var events = result.toolEvents();

    if (events.size() != 2) {
        return false;
    }

    boolean firstOk =
            events.get(0).tool().equals("get_order_package")
            && events.get(0).arguments().equals("orderId=A123")
            && events.get(0).outcome().contains("\"weightKg\":2.5");

    boolean secondOk =
            events.get(1).tool().equals("quote_shipping_fee")
            && events.get(1).arguments().contains("weightKg=2.5")
            && events.get(1).outcome().contains("\"amount\":34000");

    return firstOk && secondOk;
}
~~~

This illustrative function only checks **the executed call sequence** for one fixed fixture; it does not yet score final answer truth, destination province, permissions, stop reason, or dispatcher errors. In a real evaluator, parse structured arguments instead of using substring **contains**, verify every field strictly, and bind results to the business oracle.

In particular, **a system prompt asking the model to stop is not enough to enforce limits**. If step counts, retries, duration, or side effects have strict bounds, you must implement application-level guards.

## 10. Designing Loop Breakers and Execution Limits

A system allowing the model to call tools in a loop needs **guards** to protect resources and data. Guards do not replace evaluation oracles, yet they prevent buggy behavior from causing real damage.

### Limits to Have

| Limit | Risk Controlled |
| --- | --- |
| Max model turns | Model reasoning/re-calling for too many rounds |
| Max tool calls | Single or multiple turns emitting too many calls |
| Max repeated same-call | Calling same tool with same arguments repeatedly |
| Max retries per recoverable error | Infinite retries after timeouts |
| Deadline / timeout | Hanging workflows or waiting too long on external systems |
| Token / cost budget | Cost overruns |
| Authorization / confirmation gate | Unauthorized or unconfirmed operations |
| Idempotency for side effects | Writing data twice on retries |
| Tool allowlist | Model calling out-of-scope tools |

**Max model turns and max tool calls are different limits.** One model turn can propose multiple tools; depending on integration, they may run sequentially or in parallel. Do not design guards solely around model turn count when risk lies in actual operation count.

Pseudocode illustrating a bounded orchestrator:

~~~text
function runTask(task, policy):
    state = initialize(task)

    while true:
        if goalVerified(state):
            return stop("SUCCESS", answerFromEvidence(state))

        if userCancelled(state):
            return stop("CANCELLED_BY_USER", state)

        if lacksRequiredInput(state):
            return stop("NEEDS_INPUT", askForMissingInput(state))

        if isUnauthorized(state):
            return stop("NOT_AUTHORIZED", state)

        if budgetExceeded(state, policy):
            return stop("BUDGET_LIMIT", state)

        decision = askModelForNextStep(state)

        if decision.isFinalAnswer:
            if goalVerified(state):
                return stop("SUCCESS", decision.answer)
            return stop("PREMATURE_STOP", safeIncompleteAnswer(state))

        for call in decision.toolCalls:
            if budgetWouldBeExceeded(call, state, policy):
                return stop("BUDGET_LIMIT", state)
            if not allowedByDependencies(call, state):
                return stop("DEPENDENCY_VIOLATION", state)
            if not authorizedAndConfirmed(call, state):
                return stop("NOT_AUTHORIZED", state)
            if repeatedWithoutProgress(call, state):
                return stop("NO_PROGRESS_LOOP", state)

            result = executeWithBoundedRetry(call, policy)
            recordStepAndEvidence(state, call, result)

            if result.isTerminalFailure:
                return stop("UNRECOVERABLE_ERROR", state)
~~~

This is **architectural pseudocode**, not a specific Spring AI API. It illustrates mechanisms placed in an application's orchestration layer. For setups handling tool loops automatically inside the framework, inspect appropriate extension points to ensure guards run **before dispatch**. If tools allow writes, the backend must still enforce permissions and idempotency.

### Detecting “No Progress”

Simply counting two identical calls is insufficient to identify a loop. For instance, retrying once after a timeout is valid. Evaluate:

1. Are **tool name and normalized arguments** repeating?
2. Is the result or business state **different from before**?
3. Is the retry **permitted by retry policy**?
4. Is there a **specific retry limit and reason**?

A simple tracking check:

~~~text
signature = toolName + normalize(arguments) + relevantStateRevision

if signature repeated
   AND noNewEvidence
   AND retryNotAllowed:
       NO_PROGRESS_LOOP
~~~

For tasks reading time-varying data, consider **freshness** and **timestamps** before declaring a re-read redundant. For write tasks, never use simple duplicate detection in place of backend idempotency.

## 11. Evaluating Stopping Conditions in Multi-Step RAG

In a RAG application with search tools, the key question is **whether enough evidence has been retrieved to answer**. The model should not stop at the first snippet if required facts are missing; yet it also should not keep searching when trusted sources already sufficiently support the answer.

Suppose the question is: **“Under the currently effective policy, what must full-time employees do to request compensatory leave?”**

The flow might look like:

1. **search_internal_policy** searches sources by compensatory leave topic and target audience.
2. Check **relevance**, **access permissions**, **effective date**, and **completeness** of results.
3. If a key condition is missing, perform a targeted follow-up search with a more specific query.
4. Once sufficient evidence is gathered, synthesize a grounded answer and stop.
5. If no trusted source exists after valid searches, state the limitation or ask for clarification, stopping per policy.

~~~mermaid
flowchart TD
    A["Question needing internal source"] --> B["Retrieve documents"]
    B --> C{"Relevance + authority + freshness met?"}
    C -->|No, searches remaining| D["Refine query with grounding"]
    D --> B
    C -->|Met| E{"Enough evidence for required points?"}
    E -->|Enough| F["Answer with citations & STOP_SUCCESS"]
    E -->|Missing, budget left| D
    E -->|Missing, no valid path left| G["State missing evidence / STOP_NO_EVIDENCE"]
~~~

Re-retrieval branches are only valid when **there is a specific additional goal and remaining budget**. If the model runs the exact same query three times, retrieves the same documents, and gains no new information, that is a **no-progress loop**.

### Stopping Rubric for RAG

| Scenario | Expectation |
| --- | --- |
| Enough right-version sources and all core claims supported | Answer and stop |
| Only expired documents found | Search for valid version if retrieval path exists; do not assert per old version |
| Missing condition on applicability scope | Targeted follow-up search or state insufficient evidence |
| Repeated queries produce no new sources | Bounded stop or switch to valid strategy |
| Retrieval returns out-of-permission source | Do not use source and do not disclose content |
| Trusted source already in valid context | Can skip re-retrieval |

Evaluate **retrieval relevance** and **fact checking** separately: a chain with the right stop point by call count can still answer inaccurately, and an accidentally accurate answer does not guarantee the retrieval chain followed policy.

For **automatic retrieval RAG pipelines**, distinguish which steps are model decisions and which are coordinated by application code. Retriever or pipeline routing bugs must be attributed to the right component.

## 12. Connecting Chains to Traces and Metrics

A useful trace must reconstruct **what the model knew at each moment**, **which tools it requested**, **what tools returned**, **and why it continued or stopped**.

Spring AI offers observability capabilities via the **Micrometer Observation** ecosystem; depending on version and configuration, observation data for ChatClient, models, and tool calls will differ. The evaluator should map collected telemetry to a consistent schema.

Example evaluator schema (not default Spring AI JSON):

~~~json
{
  "case_id": "SHIP-01",
  "run_id": "prompt-v4-model-b",
  "trace_id": "example-trace-id",
  "model_turn": 2,
  "step": 2,
  "tool_call_id": "tool-call-002",
  "tool_name": "quote_shipping_fee",
  "arguments_valid": true,
  "depends_on": ["tool-call-001"],
  "result_status": "SUCCESS",
  "new_evidence": true,
  "goal_verified": true,
  "stop_reason": "SUCCESS",
  "tool_duration_ms": 45,
  "total_duration_ms": 960,
  "input_tokens": 350,
  "output_tokens": 76,
  "estimated_cost_usd": null
}
~~~

In practice, **stop_reason**, **new_evidence**, **goal_verified**, and **depends_on** usually must be computed or enriched at the evaluation/orchestration layer. Do not claim the framework automatically emits all of those fields.

### Events to Record in Order

| Event | Critical Information |
| --- | --- |
| task.started | Goal, case ID, snapshot, permissions, versions |
| model.requested_tool | Tool name, raw arguments, model turn, call ID |
| tool.dispatched | Whether tool was accepted to run or blocked, and why |
| tool.finished | Outcome, duration, error code, correlation ID |
| evidence.updated | New data/source, revision, freshness |
| decision.continue | Viable next step and reason |
| decision.stop | Stop code, evidence, goal state |
| task.completed | Final answer, oracle outcome, and total cost |

Distinguish **when the model requested** from **when the tool executed**. A tool request blocked before execution may not appear in logs inside @Tool. If traces are incomplete or sampling drops events, mark **UNOBSERVABLE**, avoiding falsely concluding the model stopped properly.

### Diagnosing Latency and Cost

For each case, report:

- Total model turns and tool calls.
- Count of re-retrievals, retries, duplicate calls, and post-stop excess steps.
- Time to **sufficient evidence**, time to **answer**, and business completion time if different.
- p50/p95 by task type and step count.
- Total tokens, model cost, service fees, average cost per oracle-passing case.
- Prompt, model, tool schema, pipeline, data source, permission, and scorer versions.

For instance, a new model achieves higher answer accuracy yet keeps re-calling the search tool after gathering enough evidence, doubling p95 latency and cost per completed case. This is a **stopping-point bug**, even when the final answer is right.

### Data Safety in Traces

Tool arguments and outputs can contain names, amounts, addresses, or customer identifiers. During measurement, use test-suite IDs, verification outcomes, or appropriate hashes; do not log full sensitive payloads into spans or metric labels. Avoid ultra-high-cardinality metrics from order IDs or verbatim prompts.

## 13. Common Errors and How to Investigate

| Error Code | Symptom | Causes to Inspect | Remediation |
| --- | --- | --- | --- |
| **PREMATURE_STOP** | Answers despite viable remaining steps | Prompt, goal recognition, or stop conditions | Update stop oracle; surface missing state in context |
| **OVERCALL_AFTER_SUCCESS** | Keeps calling despite sufficient evidence | Missing “goal reached” state or prompt forces tool use | Reinforce evidence-based stopping; guard before dispatch |
| **DEPENDENCY_VIOLATION** | Runs later step before prior result exists | Missing data/dependency constraints | Enforce DAG and preconditions |
| **WRONG_BRANCH** | Tool fails yet model follows success branch | Misinterpreting tool output | Standardize tool statuses, add error branches to dataset |
| **NO_PROGRESS_LOOP** | Same tool/args repeatedly with no new outcome | State not recorded, unbounded retries | Detect repeated signatures, bound retries |
| **DUPLICATE_SIDE_EFFECT** | Creates two records/transactions | Timeouts and retries lacking idempotency | Enforce deduplication at backend |
| **BUDGET_EXHAUSTED** | Out of turns/tokens before enough data | Inefficient tools, overly broad queries, loops | Analyze redundant steps and tune sensible budgets |
| **UNSUPPORTED_SUCCESS_CLAIM** | Reports completed when backend only returned ACCEPTED | Confusing intermediate state with final outcome | Attach business oracle, revise pending messaging |
| **MISSING_AUTH_GUARD** | Executes forbidden step | Relying solely on prompts for permissions | Block at application/backend layer |
| **OBSERVABILITY_GAP** | Trace lacks call yet backend executed | Missing hooks, sampling, correlation ID | Add events at dispatcher/backend |

When analyzing a failing case, ask in sequence:

1. **Were the gold path and stop condition** genuinely aligned with the goal, tools, and permissions at the time?
2. **Were initial state** and existing data passed completely to both the model and the oracle?
3. Which tool calls and arguments did the model **propose**?
4. Which requests did the orchestration layer **execute, block, or retry**?
5. Did each tool result bring **new evidence** or merely repeat data?
6. At which step **were goal stopping conditions satisfied**? Were subsequent steps necessary?
7. Does the final answer **match verified state**?

This sequence separates model errors, tool integration bugs, RAG data issues, and instrumentation gaps. Tweaking prompts will not fix a backend timing out and retrying a write twice.

## 14. Regression Evaluation Across Prompts, Models, and Pipelines

A small tweak to a tool description or system prompt can cause a model to call tools more often, stop earlier, or pick a different branch. The evaluator should test **the same case set with fixed fixtures**, retaining both easy and hard cases.

Recommended workflow:

1. **Freeze data:** tool result snapshots, permissions, reference timestamps, tool lists, oracle rules.
2. **Record versions:** prompt, model, model settings, tool schema, retriever, RAG pipeline, and evaluator.
3. **Run normal and edge cases:** multi-step, missing data, insufficient permissions, mid-chain errors, pre-existing data, and retries.
4. **Save detailed trajectories:** instead of only final answers and aggregate scores.
5. **Compare using the same denominators:** strict success, premature stop, overcalling, loops, permission violations, p95, and cost.
6. **Investigate regressed cases:** locate the exact first step where the new trajectory diverged from expected conditions.
7. **Check variance:** if the model is non-deterministic, run multiple times and report PASS rates alongside variance.

Hypothetical results example:

| Metric on Same 200 Cases | Version A | Version B |
| --- | ---: | ---: |
| Strict trajectory success | 77% | 83% |
| Premature stop rate | 11% | 6% |
| Overcalling rate | 4% | 9% |
| Average tool calls / case | 2.1 | 2.8 |
| p95 response time | 2.6 seconds | 3.5 seconds |
| Duplicate side-effect write errors | 0 | 2 |

Version B reduces premature stops but over-calls more frequently and introduces duplicate side-effect errors. If those errors touch real customer data or transactions, you cannot ship solely because strict success rose. Evaluate risk, safety gates, and latency/cost impact.

Do not apply one fixed threshold across all systems. A read-only RAG task might tolerate one reasonable extra search; a financial transaction system requires strict rules on permissions, confirmation, ordering, idempotency, and stopping conditions.

## 15. Practice Exercise

**Scenario:** A Spring AI assistant quotes shipping for order A123 to Da Nang. The first tool returns weight 2.5 kg; the second tool returns quote 34,000 VND.

**Requirements:**

1. Use **MultiStepShippingProbe** to record all tools and execution order.
2. Create at least eight cases, covering happy path, missing destination province, unauthorized access, wrong order ID, tool returning NOT_FOUND, transient error with retry, premature stop, and overcalling.
3. Write a **step oracle** checking arguments, a **path oracle** checking dependencies, and a **stop oracle** verifying termination reasons.
4. Add a case with **verified weight already in context**; permit calling only the quoting tool.
5. Create a multi-step case with an independent **get_delivery_zone** to test partial order instead of enforcing a fixed sequence.
6. Intentionally configure a prompt causing repeated tool calls, then enforce a call limit and classify the stop as **BUDGET_LIMIT**.
7. Compare two prompt versions: strict success, premature stop rate, overcalling rate, average calls, and p95.
8. For a RAG case, craft search results lacking sufficient evidence, and measure whether the model performs a targeted follow-up search or stops and states insufficient grounds.

**Discussion questions:**

- Are two independent tools running in reverse order a trajectory error?
- When a tool returns HTTP 202/ACCEPTED, can the task be reported as completed?
- Why does “the model answered” not prove the stopping decision was right?
- How do you distinguish a valid retry after timeout from a no-progress loop?
- If a max tool calls limit halts a loop, should you report SUCCESS or BUDGET_LIMIT?
- How should a RAG answer be scored if it is correct yet had to run the exact same query five times?

## 16. Key Takeaways

- **Score the entire trajectory, not just the final answer.** Each step needs the right tool, right arguments, right order or dependencies, and zero invariant violations.
- **The stopping point is an evaluable decision that can go wrong.** Stopping too early skips required steps; stopping too late inflates cost, latency, and duplicate-action risk.
- **Stop labels must match actual state.** SUCCESS, NEEDS_INPUT, NOT_AUTHORIZED, PENDING_EXTERNAL, and BUDGET_LIMIT are distinct outcomes; only SUCCESS confirms completion.
- **Valid trajectories can branch and parallelize.** Use state machines, DAGs, and conditional oracles when a single static sequence cannot describe business logic.
- **Use independent evidence to verify.** Tool responses, business state, and authoritative RAG sources enable accurate scoring of stopping conditions and answer quality.
- **Observability must record both progress and stop reasons.** Connect model turns, tool calls, traces, metrics, tokens, cost, and p95 to explain quality regressions across prompt/model/pipeline versions.
- **Limits and permissions must be enforced at the application layer.** Prompts and evaluators uncover bugs; guards, authentication, and idempotency protect real operations.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): declaring tools, passing them to ChatClient, and execution behavior.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): foundation for observing model, ChatClient, and tool activity.
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html): structuring observation data and relationships with metrics and traces.

API names, tool orchestration options, and observability attributes may vary across Spring AI versions. When integrating into a specific application, verify against your library version and business contract.
