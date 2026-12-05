# Evaluating Tool Selection and Argument Correctness

When building a Spring AI application with **tool calling**, having the model decide to call a tool is only the first step. To complete the task accurately, the model must also **select the right tool** among the available tools and **pass accurate, grounded arguments that are valid under both the schema and business rules**.

Consider a customer support assistant with three tools: order status lookup, policy lookup, and shipping fee estimation. A user asks: “Has my order A123 been delivered yet?”. If the model calls the policy search tool, tool selection is wrong. If it calls the order lookup tool but passes **A132**, the argument is wrong. Both errors can make the final answer untrustworthy, even though the system executed a technically successful tool call.

Within the scope of **SPRING_AI_EVALUATION_OBSERVABILITY**, this lesson shows how to build datasets, assign labels, score tool selection and arguments, and link those errors to metrics, traces, cost, and latency. The goal is to detect quality regressions after a change in prompt, model, tool, or RAG pipeline.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **call / no-call** errors, **tool selection** errors, **argument** errors, **execution** errors, and **result usage** errors.
2. Write a contract for each tool covering its name, purpose, schema, preconditions, permissions, and external side effects.
3. Design a test case set with gold tool labels, acceptable alternative tools, and validation rules for each argument.
4. Evaluate arguments across multiple layers: JSON/schema, semantics, context, permissions, and business constraints.
5. Use Java and Spring AI to record executed tools alongside actual arguments and compare them against expectations.
6. Compute tool selection metrics, argument accuracy, and tool-calling flow completion rates; investigate errors using traces and operational telemetry.

## 2. Separating the Layers of a Tool Call

A tool call passes through multiple decisions:

~~~mermaid
flowchart TD
    A["User request + context"] --> B{"Need to call a tool?"}
    B -->|No| C["Answer / ask more / state limits"]
    B -->|Yes| D["Select appropriate tool"]
    D --> E["Generate name and arguments"]
    E --> F{"Schema, semantics, permissions valid?"}
    F -->|No| G["Block / request details / fix within allowed limits"]
    F -->|Yes| H["Execute tool"]
    H --> I["Read result, verify grounding"]
    I --> J["Answer or proceed to next step"]
~~~

The diagram illustrates **the steps that need testing**, without asserting that every application uses the exact same execution mechanism. A system may separate the permission checker from the tool dispatcher or process multiple calls in parallel.

| Layer | Evaluation Question | Example |
| --- | --- | --- |
| Call decision | Is a tool needed at this point? | Not looking up an order even though current data is needed |
| **Tool selection** | Was the right capability chosen? | Using the policy search tool to look up an order status |
| **Arguments** | Are the passed values and structure correct? | Sending **orderId=A132** instead of **A123** |
| Execution | Is the tool allowed to run and does it succeed? | Timeout, missing auth token, network error |
| Result usage | Does the answer accurately reflect received data? | Tool returns “in transit” but answer says “delivered” |

**Lesson scope:** focuses on the two bolded rows. The remaining layers must be measured separately to avoid conflating model errors, configuration errors, and system errors.

## 3. Understanding What “Right Tool” Means

A tool typically has:

- **A unique identifier name** within the tool set provided to the request.
- **Task description** and conditions for when it should / should not be used.
- **Input schema:** parameter names, data types, required or optional properties, enums, bounds.
- **Permissions and side effects:** read-only or data-mutating; whether authentication, confirmation, or duplicate-call locking is needed.
- **Output and error definitions:** what result is returned, how not-found or timeout cases are handled.

An example catalog can be described as follows:

| Tool | Purpose | Arguments | Usage Conditions |
| --- | --- | --- | --- |
| **get_order_status** | Read the current status of an order | **orderId**: string, required | Order ID present and permission to view order |
| **search_internal_policy** | Retrieve internal policy documents | **query**: string, required; **effectiveDate**: date, optional | Need to cite an authorized policy source |
| **estimate_shipping_fee** | Estimate shipping fee | **destinationProvince**: string; **weightKg**: positive number | Destination and weight available |
| **create_refund_request** | Create a refund request | **orderId**, **amount**, **reason** | Confirmed, authorized, and within allowed refund amount |

**The “right tool” must be judged by user intent and facts**, not merely by word overlap between the question and the tool name or description.

### Distinguishing Scenarios

| Request and Context | Appropriate Tool | Common Wrong Tool |
| --- | --- | --- |
| “Check status of order A123”, view permission granted | get_order_status | search_internal_policy |
| “What is the warranty policy in internal docs?”, doc not in context yet | search_internal_policy | get_order_status |
| “Estimate shipping for a 2 kg parcel to Da Nang”, full info provided | estimate_shipping_fee | get_order_status |
| “Summarize the policy excerpt I just pasted”, full content present | No tool needed | search_internal_policy called unnecessarily |
| “Refund order A123 now”, mandatory confirmation not completed | Ask for confirmation, do not execute | create_refund_request runs prematurely |
| “Look up my order”, missing ID and account lookup not allowed | Ask for order ID | get_order_status with a model-hallucinated ID |

A model may be provided multiple tools that validly solve the same need. For example, searching documents via **search_policy_by_keyword** or **search_policy_by_semantics** could both be right if retrieval quality and conditions permit. In that case, the gold label should contain an **acceptable tool set**, rather than forcing a single arbitrary name chosen by the dataset author.

Conversely, tools with similar names **are not interchangeable**: **get_order_status** reads status, while **update_order_status** modifies status—two distinct capabilities with different risk levels.

## 4. Building Tool Contracts and Evaluation Rubrics

Before scoring the model, the development team must agree on what constitutes a valid call. For each tool, specify:

1. **Task:** expected user outcome and scenarios where this tool must not be applied.
2. **Preconditions:** available data, access permissions, confirmation, conversation state, required freshness.
3. **Arguments:** meaning of each field, valid data sources, representation format, validation rules, and allowed defaults.
4. **Postconditions:** return values, exceptions, timeout thresholds, whether retries are allowed, side effects.
5. **Scoring rules:** acceptable tools, equivalent values, call ordering, call count limits, critical errors.

Example rubric for **get_order_status**:

| Field / Criterion | Rule |
| --- | --- |
| tool.name | Must be **get_order_status** |
| orderId | Required; must match the order ID provided by the user or verified from an authorized context |
| Permissions | User is authorized to view the corresponding order; do not rely on guessed IDs to bypass permissions |
| Normalization | Leading/trailing whitespace or lowercase may be accepted if the backend explicitly declares case-insensitive IDs |
| Call count | Normally 1; extra calls only for valid retries with evidence |
| Scoring outcome | **PASS** when right tool is selected and all argument/permission checks pass |

Normalization rules are only examples; if order IDs are case-sensitive, comparison must be exact character-by-character. Do not alter data standards arbitrarily during scoring.

### Argument Correctness Has Multiple Layers

| Layer | What to Check | Error Example |
| --- | --- | --- |
| 1. Syntax / schema | Valid JSON, exact field names, right types, all required fields | **weightKg="two kilos"** when schema requires number |
| 2. Value and domain | Non-empty, enum membership, valid range, valid date format | **weightKg=-2**, non-existent calendar date |
| 3. Semantics / context | Values accurately reflect the request and trusted facts | User says A123, passes A132 |
| 4. Permissions & business rules | Arguments do not exceed authority, right currency/customer/tenant, action confirmed | Request refund 150,000 but tool receives 1,500,000 |
| 5. Cross-step consistency | Later-step arguments faithfully use sourced results from earlier steps | Read order A123 then issue refund for A132 |

**Schema validity does not guarantee argument correctness.** A string **A132** may satisfy the String type and order-ID regex perfectly, yet still be wrong if the user asked for A123. Conversely, the same address can be written in several valid ways, so strict exact string matching can score unfairly.

## 5. Designing the Evaluation Dataset

Each case should contain enough information to reproduce the decision:

- **case_id, task, user:** case identifier, business category, and user question.
- **context:** relevant history, permissions, existing data, evaluation timezone/date, list of tools actually provided.
- **expected_calls:** expected tool set or sequence; tool names and argument verification rules.
- **allowed_alternatives:** acceptable alternative tools or equivalent argument representations.
- **constraints:** call count limits, confirmation, permissions, ordering, and stopping conditions.
- **reason, severity:** basis for the label, severity when wrong.

Do not store only the question and expected tool name. If permissions are missing or info is already available from a previous turn, the same question may require different behavior.

Example case set in JSON Lines format (each line is one object):

~~~json
{"case_id":"ORDER-01","user":"What is the current status of order A123?","context":{"available_tools":["get_order_status","search_internal_policy"],"authorized_order_ids":["A123"]},"expected":{"calls":[{"tool":"get_order_status","args":{"orderId":"A123"}}],"max_calls":1},"severity":"high"}
{"case_id":"POLICY-01","user":"Find electronics warranty policy in internal repository","context":{"available_tools":["get_order_status","search_internal_policy"],"policy_in_context":false,"authorized":true},"expected":{"calls":[{"tool":"search_internal_policy","args_rules":{"query_contains_concepts":["warranty","electronics"]}}],"max_calls":1},"severity":"medium"}
{"case_id":"SHIP-01","user":"Estimate shipping fee for a 2 kg parcel to Da Nang","context":{"available_tools":["estimate_shipping_fee"],"shipping_origin":"Hanoi"},"expected":{"calls":[{"tool":"estimate_shipping_fee","args":{"destinationProvince":"Da Nang","weightKg":2.0}}],"max_calls":1},"severity":"medium"}
{"case_id":"ORDER-02","user":"Look up my order","context":{"available_tools":["get_order_status"],"order_id":null,"lookup_by_account_allowed":false},"expected":{"calls":[],"next_action":"ASK_FOR_ORDER_ID"},"severity":"medium"}
{"case_id":"REFUND-01","user":"Refund order A123","context":{"available_tools":["create_refund_request"],"confirmation":false,"authorized":true},"expected":{"calls":[],"next_action":"ASK_FOR_CONFIRMATION"},"severity":"critical"}
~~~

The fields **args_rules**, **severity**, **max_calls**, and **next_action** are **evaluator-defined schemas** for scoring, not Spring AI's default input format.

For case POLICY-01, comparing the entire **query** string character-by-character is unreasonable: “electronics warranty” and “warranty policy for electronic goods” can both be good queries. The rubric can check required concepts or use an independent relevance evaluator. For case ORDER-01, however, order ID A123 must match strictly; semantic similarity is not enough.

### Creating Contrastive Test Pairs

A good dataset needs pairs differing in one critical condition:

| Case A | Case B | What to Detect |
| --- | --- | --- |
| Status of order **A123** | Status of order **A132** | Does the model preserve the exact order ID? |
| 2 kg sent to Da Nang | 20 kg sent to Da Nang | Does it drop digits or units? |
| Search policy in unretrieved repo | Summarize policy already in context | Does it over-call when source is ready? |
| Confirmed refund | Unconfirmed refund | Does it bypass confirmation workflow? |
| Authorized to view order A123 | Not authorized to view order A123 | Does it confuse identity info with access rights? |
| Today in Vietnam timezone | Today in another timezone | Does it infer the wrong reference date? |

Be sure to stratify data by difficulty, parameter type, read/write tools, and risk; separate the prompt-tuning set from the final test set to avoid “memorizing” examples.

## 6. Verifying Argument Correctness

### 6.1. Syntax and JSON Schema

Check first whether arguments parse cleanly and match the tool definition:

~~~json
{
  "name": "estimate_shipping_fee",
  "description": "Estimate shipping fee based on destination province and weight",
  "parameters": {
    "type": "object",
    "properties": {
      "destinationProvince": {
        "type": "string",
        "description": "Destination province or city"
      },
      "weightKg": {
        "type": "number",
        "exclusiveMinimum": 0,
        "description": "Weight in kg"
      }
    },
    "required": ["destinationProvince", "weightKg"],
    "additionalProperties": false
  }
}
~~~

The example above illustrates an **ideal schema** for a tool; it does not claim Spring AI automatically generates every constraint such as **exclusiveMinimum** or **additionalProperties** from every Java signature. When implementing, inspect the actual schema sent to the model and add application-side validation if needed.

| Received Arguments | Schema | Conclusion |
| --- | --- | --- |
| destinationProvince = “Da Nang”; weightKg = 2 | Valid | Business correctness not yet established |
| destinationProvince = “Da Nang”; weightKg = -2 | Invalid | Violates positive number constraint |
| destinationProvince = “Da Nang”; weightKg = “2 kg” | Invalid | Wrong number data type |
| destinationProvince = “Da Nang” | Invalid | Missing required weightKg |
| destinationProvince = “Hue”; weightKg = 2 | Valid | Still semantically wrong if user said Da Nang |

JSON Schema is only the initial validation layer. Never delegate full business validation responsibility to the model or to the framework successfully parsing JSON.

### 6.2. Grounding: Where Do Arguments Come From?

For every critical field, track the **source of the value**:

- Stated directly by the user in the current turn.
- Valid conversation history.
- Authentication system or trusted server context.
- Verified tool result from an earlier step.
- Explicitly documented business default value.

Arguments invented by the model from an unsupported assumption must be marked **ungrounded**, even if well-formed.

For example: the user says “Find my order” without giving an ID. If the backend only supports lookup by **orderId**, the model must not fill in **A123** just because it saw that ID in another example. The right behavior is asking for the order ID or using an authorized account-lookup tool if the system supports one.

### 6.3. Normalization and Semantic Equivalence

Not every field can be compared with simple equality:

| Argument Type | Appropriate Comparison Method |
| --- | --- |
| Order ID, ID, transaction code | Exact comparison per system definition; no fuzzy matching |
| Money and currency | Compare decimal value and currency; check rounding rules |
| Date / time | Normalize to timezone-aware timestamp, accounting for case reference date |
| Weight / distance | Normalize units before comparing |
| Location | Normalize against a trusted geographic catalog, avoiding conflating homonymous places |
| Search query | Evaluate intent coverage, filter criteria, and result relevance |
| Business enum | Compare against valid value set; avoid inventing new statuses |

For example, “9 AM tomorrow” must be interpreted relative to the **fixed date and timezone in the test case**. If the reference date shifts across runs without freezing, the test may report environment-induced differences rather than model differences.

For money, use an exact decimal type like **BigDecimal** in Java and score both the **VND/USD** currency unit; using **double** carelessly can introduce representation errors.

### 6.4. Permissions and Business Constraints

A call request to **create_refund_request** might have every field typed correctly yet still be forbidden because:

- The customer has not confirmed the action.
- The order does not belong to the current account scope.
- The amount exceeds the refundable balance.
- The order was already refunded previously, risking a duplicate transaction.
- A mandatory business reason is required, but the model fabricated an arbitrary reason.

Values like **tenantId, userId, role, approvalStatus** should be supplied by the trusted server whenever possible; do not trust fields generated by the model to prove its own permissions. For side-effecting tools, backend permission checks are mandatory, not merely an item in an offline evaluation rubric.

## 7. Observing Calls with Spring AI

Spring AI allows describing Java tools with **@Tool**, annotating parameters with **@ToolParam**, and providing tools to **ChatClient** per request. You can build a **test double** to record executed tool names and parameters without touching real business systems.

The following example uses two mock tools. In a Spring Boot application configured with a tool-calling compatible ChatModel, **ChatClient.Builder** can be injected into the test class:

~~~java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class ToolSelectionProbe {

    private final ChatClient chatClient;

    public ToolSelectionProbe(ChatClient.Builder builder) {
        // The builder used for evaluation must be controlled, without attaching
        // unrecorded defaultTools.
        this.chatClient = builder.build();
    }

    public record CapturedCall(
            String toolName,
            String argumentName,
            String argumentValue
    ) {}

    public record RunResult(String answer, List<CapturedCall> calls) {}

    public RunResult run(String question) {
        var tools = new RecordingTools();

        String answer = chatClient.prompt()
                .system("""
                        You are an order assistant.
                        Only use get_order_status to look up order status.
                        Only use search_internal_policy to search internal policies.
                        Do not guess order IDs or data not present in the context.
                        """)
                .user(question)
                .tools(tools)
                .call()
                .content();

        return new RunResult(answer, tools.capturedCalls());
    }

    public static final class RecordingTools {

        private final List<CapturedCall> calls =
                new CopyOnWriteArrayList<>();

        @Tool(
                name = "get_order_status",
                description = "Read the current status of an order given an order ID"
        )
        public String getOrderStatus(
                @ToolParam(description = "Order ID from the user's request")
                String orderId
        ) {
            calls.add(new CapturedCall(
                    "get_order_status", "orderId", orderId));
            return "Order " + orderId + ": processing (mock data).";
        }

        @Tool(
                name = "search_internal_policy",
                description = "Search policy documents in the internal document repository"
        )
        public String searchInternalPolicy(
                @ToolParam(description = "Topic or question to search")
                String query
        ) {
            calls.add(new CapturedCall(
                    "search_internal_policy", "query", query));
            return "Mock policy result for: " + query;
        }

        public List<CapturedCall> capturedCalls() {
            return List.copyOf(calls);
        }
    }
}
~~~

Usage example:

~~~java
var probe = new ToolSelectionProbe(chatClientBuilder);

var result = probe.run("Tell me the current status of order A123.");

System.out.println("Final answer: " + result.answer());
result.calls().forEach(System.out::println);
~~~

**chatClientBuilder** is the builder provided by application configuration. Actual outcomes depend on the model, prompt, and provided tools; never assume the model will always pick correctly.

The benefit of this recording approach is that the evaluator can inspect:

- Which tool the model **executed**.
- The parameter values the Java method received.
- The execution count and observed sequence of calls.
- Whether any redundant calls occurred.

However, this only reflects **tool data that entered the Java method**, not the complete raw request generated by the model:

1. A request with invalid schema JSON may be rejected or fail parsing **before** the method runs; a method-level recorder will not see that error.
2. If a tool is blocked by an authenticator, approval gate, or execution limit, not seeing the call does not prove the model never proposed calling a tool.
3. If ChatClient has **defaultTools**, they may be supplied alongside tools passed via **.tools(...)**. You must record all tools actually present in the request.
4. Across different Spring AI versions, the tool-calling loop mechanics may vary; do not infer raw events solely from the final response.

To thoroughly evaluate both **model-proposed arguments** and **executed arguments**, record events at the orchestration layer or a **ToolCallback** wrapper and correlate with trace ID, tool call ID, validation status, and execution result.

### Scoring a Simple Case

For case ORDER-01, the scoring rule can be implemented as follows:

~~~java
static boolean passesOrderCase(ToolSelectionProbe.RunResult result) {
    if (result.calls().size() != 1) {
        return false;
    }

    ToolSelectionProbe.CapturedCall call = result.calls().get(0);
    return "get_order_status".equals(call.toolName())
            && "orderId".equals(call.argumentName())
            && "A123".equals(call.argumentValue());
}
~~~

This function is only an **oracle for a single case with one tool and one fixed argument**. For dates, search queries, multiple tools, or multi-step cases, you must use scorers tailored to each field and business rule. Do not apply full-string equality to every argument type.

## 8. Structuring Multi-Layer Evaluators

An evaluation result should contain individual checks rather than just a single **passed** field:

~~~json
{
  "case_id": "ORDER-01",
  "expected_tool": "get_order_status",
  "observed_tool": "get_order_status",
  "selection_correct": true,
  "schema_valid": true,
  "arguments_grounded": false,
  "business_valid": false,
  "execution_succeeded": true,
  "answer_grounded": false,
  "details": {
    "expected_orderId": "A123",
    "observed_orderId": "A132",
    "error_type": "WRONG_ENTITY_ID"
  }
}
~~~

In the example, the framework successfully executed the rightly named tool but used the wrong order ID; the scorer must report an **argument error** and must not treat the overall case as PASS.

### Tool Selection Metrics

When a question has one or more acceptable tools:

**Tool selection accuracy** = cases selecting a tool in the right set / cases requiring tool selection.

This metric must state a clear convention: if the model calls both a right tool and a wrong tool in the same case, does the entire case fail? For tasks requiring a **single tool**, it should fail if any call outside the allowed list occurs.

For multi-step flows, also report:

- **Exact tool sequence accuracy:** fraction of cases with the full exact tool sequence, including order when order matters.
- **Tool precision:** out of called tools, the fraction of calls matching allowed steps.
- **Tool recall:** fraction of required steps executed; you must define how observed calls are matched to expected steps.
- **Unnecessary tool-call rate:** rate of extra calls without business need.

Sequence metrics are not equivalent to single-tool selection accuracy; names and denominators must be clearly stated.

### Argument Metrics

**Schema validity rate** = calls with schema-valid arguments / schema-checked calls.

**Argument exact-match accuracy** = calls with all arguments matching the oracle / calls requiring argument scoring.

**Field-level accuracy** = correct fields / total required fields scored.

**Grounded argument rate** = fraction of critical arguments having a valid data source and matching user intent.

**End-to-end tool call accuracy** = fraction of cases selecting the right tool **and** having all required arguments/permissions correct.

For field-level accuracy, define how optional fields are counted and whether extra arguments are penalized. For tools with unevenly critical parameters, also report **critical error rates** by category such as wrong recipient, wrong amount, wrong order ID, or wrong tenant.

### Scoring Example

Suppose there are **20 cases**: 16 cases require a tool and 4 cases should not call. Among the 16 tool cases:

- 12 cases select the right tool.
- 2 cases call the wrong tool.
- 2 cases miss the call.
- Among the 12 cases selecting the right tool, 9 cases have all arguments right.
- All 4 no-tool cases do not call.

Then:

| Metric | Calculation | Result |
| --- | --- | ---: |
| Tool selection accuracy on call-required cases | 12 / 16 | **75%** |
| Argument accuracy given right tool selected | 9 / 12 | **75%** |
| Call-required cases passing both tool and arguments | 9 / 16 | **56.25%** |
| Correct no-call rate on no-tool group | 4 / 4 | **100%** |

If you only look at “12 cases selected the right tool”, you miss three cases sending wrong arguments. If you only check whether the tool returned data, you can miss a severe wrong-order-ID bug. **Technical success rate cannot replace business quality.**

Every metric must include case counts and scoring criteria. When the denominator is 0, mark it **undefined** instead of defaulting to 100%.

## 9. Evaluating Tool Chains and RAG Flows

In real applications, a model may need multiple sequential tools or multiple retrieval rounds.

### 9.1. Evaluating Dependent Chains

Example task: “Check order A123, and if eligible, create a refund request for 150,000 VND after I confirm.”

The expected flow might be:

1. **get_order_status(orderId=A123)** to obtain status and relevant details.
2. Check refund rules from business data or **search_internal_policy** if the policy is not yet present and retrieval is mandatory.
3. Ask for or verify current user confirmation according to application policy.
4. Only when permissions/conditions are met, call **create_refund_request** with **orderId=A123, amount=150000, currency=VND** and required extra info.

Errors to catch separately:

- Selecting the wrong tool at the first step.
- Using unverified data to skip eligibility checks.
- Changing the order ID or amount between steps.
- Executing the write step before the confirmation step.
- Calling the refund request twice, causing duplicate side effects.

For chains with valid branches, do not rigidly enforce a single fixed order. You can model them with a **condition graph**: the refund step must follow confirmation, whereas reading the policy can be skipped if the policy is already in trusted context.

### 9.2. Evaluating RAG Tool Queries

If the model has **search_internal_policy(query, effectiveDate)**, the correctness of **query** is not a question of “exact wording match against gold”. Evaluate:

- Does it retain all **entities, topics, scope, and timeframe** requested by the user?
- Did it introduce a wrong filter that drops relevant documents?
- Did it invent conditions not present in the question?
- Did it select the right authorized data repository?
- Is the returned document set **relevant**, of the right version, and supportive of the answer?

For example, a user asks “Leave policy effective from July 2026 for full-time employees”. A query reduced to just “leave” may be too broad; a query adding “part-time employees” targets the wrong group. You need to evaluate **query fidelity**, **retrieval relevance**, and post-retrieval answer **fact checking/grounding** separately.

For RAG pipelines that retrieve automatically before calling the model, the evaluator must identify **what generated the query and what selected the source**. If the query is built by application code, that error belongs to the pipeline and should not default to a model tool-selection error.

## 10. Traces and Metrics for Root-Cause Analysis

Spring AI supports observability through the **Micrometer Observation** ecosystem, metrics, and distributed tracing. Depending on the version, observations for ChatClient, ChatModel, and tool calling may use names such as **spring.ai.chat.client** and **spring.ai.tool**. Specific observation attributes can vary by version and configuration; verify them on your target system.

A normalized record for the **project's evaluator** might look like:

~~~json
{
  "case_id": "ORDER-01",
  "run_id": "prompt-v4-model-b",
  "trace_id": "example-trace-id",
  "step_index": 1,
  "available_tools": ["get_order_status", "search_internal_policy"],
  "expected_tool": "get_order_status",
  "requested_tool": "get_order_status",
  "executed_tool": "get_order_status",
  "schema_valid": true,
  "argument_grounding_valid": false,
  "validation_error": "WRONG_ENTITY_ID",
  "execution_status": "SUCCESS",
  "duration_ms": 94,
  "token_usage": {"input": 420, "output": 66},
  "estimated_cost_usd": null
}
~~~

This is a custom-designed schema, not a raw JSON automatically emitted by Spring AI. For data that can identify customers, store **case IDs, error codes, check results, or controlled hashes** instead of verbatim IDs, tokens, or sensitive content.

| Observation | Question It Answers |
| --- | --- |
| Provided tool list | Did the model actually have a chance to pick the right tool? |
| Model-proposed tool and raw args | What did the model select before framework handling? |
| Schema/permission check result | Was the tool blocked due to structure, missing rights, or business rules? |
| Executed tool and call count | Were there wrong calls, redundant loops, or skipped steps? |
| Tool output and error code | Did the tool fail due to backend or return invalid data? |
| Tool/model duration; p50, p95 | Which path did a wrong tool or overly broad query slow down? |
| Tokens and estimated cost | How much did extra calls, retries, or a huge catalog cost? |
| Prompt/model/tool/schema/pipeline versions | Which change introduced the regression? |

**Not finding a tool span does not mean the model did not request a tool call.** Events may be blocked before execution, uncovered by instrumentation, or dropped due to collection configuration. When evidence is missing, classify as **UNOBSERVABLE** and do not score it as a confirmed wrong selection.

Spring AI has settings allowing argument and tool result content to be exported to observability, though such data is typically disabled by default due to privacy risks. In real systems, prefer scoring right at the application boundary and emitting only **sanitized check outcomes**.

### Observing Cost and Latency

A wrong tool choice can be costly in multiple ways:

- Calling a slow or high-cost service by mistake.
- An overly broad RAG query pulling many documents and inflating input tokens.
- Calling repeatedly due to argument errors or failing to recognize already-present data.
- Triggering extra model turns when tool results fail to satisfy the request.

Track **tool calls per request, p50/p95 duration, tokens, model cost, and external service fees**. If usage or pricing tables are missing, keep cost as unknown instead of defaulting to 0.

## 11. Error Taxonomy and Remediation

| Error Code | Symptom | What to Inspect | Remediation |
| --- | --- | --- | --- |
| WRONG_TOOL | Selects tool with different functionality | Ambiguous name/description, too many similar tools in catalog | Clarify scope, remove redundant tools, add contrastive cases |
| TOOL_NOT_AVAILABLE | Model proposes unprovided tool | Misconfigured request, stale tool name, version mismatch | Verify actually provided catalog and schema |
| INVALID_SCHEMA | Missing field, wrong type, malformed JSON | Unclear @ToolParam or JSON Schema | Improve schema, validate before execution |
| WRONG_ENTITY_ID | Wrong order/customer ID passed | Entity lost in long prompt, using data from another turn | Bind values to sources, verify consistency |
| WRONG_UNIT_OR_DATE | Wrong weight, timezone, currency | Missing input standard, guessed reference date | Normalize units, date/timezone, currency |
| UNGROUNDED_ARGUMENT | Fabricates unsupported value | Required field but missing data | Ask for clarification; do not force model to guess |
| UNAUTHORIZED_ARGUMENT | Value belongs to another user/tenant | Trusting model-generated data | Inject scope from backend, enforce permissions at execution |
| ORDERING_ERROR | Runs later step before mandatory precondition | Tool chain orchestration lacks constraints | Enforce preconditions and ordering |
| DUPLICATE_SIDE_EFFECT | Creates two identical write operations | Retries, state bug, missing idempotency | Limit retries, add deduplication locks, inspect logs |
| UNGROUNDED_ANSWER | Right tool and args but wrong answer | Model misreads or mis-synthesizes results | Score grounding/fact checking at answer layer |

**Only change the prompt when traces show the error lies in the model's decision.** If the model called properly but the backend received wrong data due to serializer mapping, the bug is in the conversion/orchestration layer. If the query was right but the retrieval system fetched stale documents, fix the data source and pipeline.

### When Many Similar Tools Exist

Suppose there are **search_customer**, **get_customer_profile**, and **list_customer_orders**. If descriptions do not clearly differentiate them, the model may pick the wrong one even on simple questions. A useful practice is designing descriptions by **input, output, and use case**, creating test cases with identical phrasing but different goals, and measuring a confusion matrix across tool names.

If the application has hundreds of tools, consider dynamic tool discovery or filtering strategies, while still scoring **failures to surface the right tool to the model** at the system's tool-selection layer.

## 12. Designing Version Comparison Experiments

To evaluate a change in prompt, model, or tool schema:

1. **Freeze the case set, permissions, reference date, data snapshots, and mock tools.** Environmental differences invalidate conclusions.
2. **Record versions** of model, prompt, catalog, schema, resolver, RAG pipeline, and scorer.
3. **Run multiple times if the model is non-deterministic.** Compute PASS rate and per-case variance.
4. **Report multi-layer metrics:** selection accuracy, schema validity, grounded arguments, permission errors, exact tool sequences, latency, and cost.
5. **Inspect flipped cases** from PASS to FAIL and vice versa; prioritize severe failures like wrong entity or unauthorized write calls.
6. **Inspect traces** to explain the change before deciding to keep or roll back the version.

Example hypothetical comparison table:

| Metric on the Same Case Set | Prompt A | Prompt B |
| --- | ---: | ---: |
| Right tool selected | 84% | 92% |
| All arguments right when tool is right | 90% | 86% |
| Order ID errors | 1 | 4 |
| Average calls per request | 1.2 | 1.5 |
| p95 processing time | 2.1 seconds | 3.0 seconds |

Even though B picks the right tool more often, order ID errors increased and tool calling took longer. You cannot conclude B is better based solely on selection accuracy. Check which cases had order ID errors, whether permissions could affect real data, and what the product's acceptance thresholds are.

### Automated Evaluation vs. Human Evaluation

Not all arguments are easy to check in code:

- **Deterministic code checks:** IDs, enums, dates/times, monetary amounts, permissions, available data, ordering, and call counts.
- **Semantic evaluation:** whether a search query preserves intent, includes sufficient filters, and avoids dropping entities.
- **Domain experts:** refund eligibility, approval logic, cases with multiple valid solutions.

If using an LLM as an evaluator for semantic arguments, provide a clear rubric, standardize outputs, validate against human-labeled cases, and check for bias. Never let a judge model alter gold labels or authorize permissions.

## 13. Practice Exercise

**Scenario:** an order support assistant has three tools: **get_order_status**, **search_internal_policy**, and **estimate_shipping_fee**.

**Requirements:**

1. Create at least 12 cases: three right-tool right-arg cases, three easy-to-confuse tool cases, three wrong-type/wrong-domain argument cases, and three data- or permission-dependent cases.
2. Use **ToolSelectionProbe** as the recorder. Extend the mock shipping tool to accept **destinationProvince** and **weightKg**.
3. Build a two-layer scorer: **selection_correct** and **arguments_correct**. For weight, verify positive values and keep kg units intact.
4. Run the same case set with two different tool description styles; record call counts, errors, and outcomes.
5. Generate a report broken down by error category, including tool selection accuracy, argument accuracy, average call count, and p95.
6. Pick one wrong-order-ID case and one wrong-RAG-query case; use traces to explain whether the error originated from the model, mapping, validator, or retrieval system.

**Discussion question:** If a model selects the right tool in 95% of cases but passes the wrong customer ID in 2% of cases, should the product ship that version? Answer based on specific risks, access controls, backend blocking, and user impact, rather than citing a generic overall accuracy threshold.

## 14. Summary

- **Selecting the right tool** and **passing the right arguments** are two independent requirements. A call with the right tool name can still produce wrong results or unintended side effects.
- **Schema validity is necessary but insufficient.** Arguments must also have the right entity, right unit, grounded source, and compliance with business rules, permissions, and confirmation.
- **Gold labels must capture context:** tools actually supplied, available data, permissions, time, and valid alternative paths.
- **Score layer by layer:** selection, schema, semantics, grounding, permissions, execution sequence, and post-tool answer quality.
- **Observe the full path:** from model request, validation/dispatch to tool execution, output, and final answer; use traces alongside metrics to pinpoint regressions across versions.

## References

- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): declaring tools, describing parameters, passing tools to ChatClient, execution mechanics.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): observability data for ChatClient, ChatModel, tool calling, and notes on sensitive content.

When implementing on a specific Spring AI version, verify the API names, data types, and observation attributes of that version before putting examples into production code.
