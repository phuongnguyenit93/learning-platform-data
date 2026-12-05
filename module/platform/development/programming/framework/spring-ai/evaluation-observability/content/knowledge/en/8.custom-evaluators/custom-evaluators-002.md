# Deterministic Checks Using Rules, Schemas, and Business Data

> **Chapter:** Custom Evaluators  
> **Module Context:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality with datasets, relevancy, fact checking, RAG/tool-calling testing, and observing metrics, traces, cost, and latency across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what **deterministic evaluation** is, along with its benefits and limitations in LLM-based systems.
2. Design validation conditions from **business rules**, **JSON/schema structures**, and **authoritative reference data** captured at the exact request point in time.
3. Build a Spring AI `Evaluator` in Java to validate structured output and cross-check against a business snapshot.
4. Create positive, negative, and boundary test cases to detect formatting errors, numerical discrepancies, policy violations, and inconsistent data.
5. Combine deterministic evaluation results with semantic evaluations, traces, and operational metrics to pinpoint the root cause of quality regressions.

## 1. What Is Deterministic Evaluation?

A deterministic evaluator applies **the same rule to the same input and the same reference data state to always produce the same result**. It does not need to ask another AI model to decide whether to score PASS or FAIL.

For example, an assistant returns the payable amount for an order. If the database at the data version used for that turn records `amountVnd = 1_250_000`, while the JSON response states `amountVnd = 1_450_000`, an integer comparison yields FAIL. No LLM-as-a-judge is needed to recognize that two numbers differ.

The goal of deterministic checking is to prove that a **specific condition** is satisfied. That condition must be explicitly specified: data types, value ranges, source of truth, missing-data handling, and failure messages.

| Evaluation Approach | Suitable Questions | Strengths | Limitations |
|---|---|---|---|
| Rule/regex/assertion | Are all fields present, IDs valid, no forbidden tools called? | Reproducible, cheap, very fast | Can miss semantic errors |
| JSON Schema/Bean Validation | Does output match structure and type/enum constraints? | Easy to automate, clear errors | Valid JSON can still state false facts |
| Business data cross-check | Do prices, statuses, permissions, and limits match the authoritative source? | Accurate within the scope of a trusted snapshot | Must manage source, version, and timestamp |
| `RelevancyEvaluator` / semantic judge | Is the answer on-topic, complete, and supported by documents? | Evaluates linguistic meaning | Judge can err, consumes tokens/latency |
| Human evaluation | Complex, contested, or high-risk cases | Catches nuances hard to encode | Hard to scale and subject to inter-rater disagreement |

**Determinism in scoring does not guarantee that the rule itself or the reference data is correct.** If the business snapshot is stale, an evaluator can still produce stable results while misjudging reality. Both rules and reference sources must therefore be governed.

### 1.1. Distinguishing Output Schema from Business Truth

Suppose a user asks: "Has order ORD-2042 been paid, and what is the amount?".

```json
{
  "orderId": "ORD-2042",
  "status": "PAID",
  "amountVnd": 1450000,
  "currency": "VND"
}
```

The output can be **valid JSON** and also **valid against a JSON Schema**, yet still be inaccurate if the authoritative data source records the amount as 1,250,000 VND. We need at least two independent checks:

- **Schema validity:** data has the right shape, types, enums, and no unexpected fields.
- **Business correctness:** required values match the authoritative business snapshot for that order.

If the system also requires natural-language responses, add relevancy/groundedness evaluations; never treat a JSON check as a measure of overall quality.

## 2. Turning Requirements into an Evaluation Contract

Before writing code, convert business descriptions into verifiable conditions. Example response contract for an order-lookup assistant:

| Rule ID | Requirement | Method | Severity |
|---|---|---|---|
| `ORD-JSON-01` | Output is **one JSON object**, with no prose or Markdown fences | JSON parser | Mandatory |
| `ORD-JSON-02` | Only contains `orderId`, `status`, `amountVnd`, `currency` | Schema `required` + `additionalProperties: false` | Mandatory |
| `ORD-JSON-03` | `status` is one of `PENDING`, `PAID`, `CANCELLED`; `amountVnd` is a non-negative integer | Schema/validator | Mandatory |
| `ORD-DATA-01` | `orderId` and `status` match the versioned record | Snapshot comparison | Mandatory |
| `ORD-DATA-02` | `amountVnd` and `currency` match the snapshot; no conversion/estimation | Integer and enum comparison | Mandatory |
| `ORD-ACCESS-01` | Only uses order data the user is authorized to access | Permission check in service/tool flow | Mandatory, independent of JSON |
| `ORD-SLA-01` | Run meets cost budget and p95 latency | Metrics outside `EvaluationRequest` | Operational threshold |

The `ORD-JSON-*` and `ORD-DATA-*` rules can run after generation. The `ORD-ACCESS-01` rule requires authentication/authorization data from the application; **never** infer permissions from an `orderId` written by the model in its response. Access checks must happen before data retrieval, in addition to post-execution auditing.

An evaluator specification can use the following structure:

```yaml
criterionId: order_summary_contract
version: 1
input:
  generatedAnswer: "Model response string"
  expectedSnapshot: "Snapshot from trusted service, tied to the case"
pass:
  - validJsonObject
  - exactExpectedFieldsAndTypes
  - validStatusAndNonNegativeAmount
  - allFieldsEqualExpectedSnapshot
fail:
  - invalidJsonOrSchema
  - unknownOrMissingField
  - mismatchedOrderData
error:
  - missingTrustedSnapshot
  - databaseUnavailableDuringSnapshotCapture
score:
  kind: binary
  pass: 1
  fail: 0
```

This is an illustrative contract designed by the application, not a Spring AI configuration format. Separating `FAIL` (a confirmed violation) from `ERROR` (insufficient conditions to evaluate) prevents false quality reports when the test harness fails to retrieve authoritative data.

## 3. Validating with JSON Schema

For structured outputs, JSON Schema specifies allowed properties, data types, and value bounds upfront. Keep the contract on the application/test side—**never let the model rewrite the schema used to score itself**.

Example schema using JSON Schema Draft 2020-12:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderSummary",
  "type": "object",
  "required": ["orderId", "status", "amountVnd", "currency"],
  "properties": {
    "orderId": {
      "type": "string",
      "pattern": "^ORD-[0-9]{4,}$"
    },
    "status": {
      "type": "string",
      "enum": ["PENDING", "PAID", "CANCELLED"]
    },
    "amountVnd": {
      "type": "integer",
      "minimum": 0
    },
    "currency": {
      "const": "VND"
    }
  },
  "additionalProperties": false
}
```

Some easily overlooked cases:

| Output | Schema Result | Explanation |
|---|---|---|
| `{"orderId":"ORD-2042","status":"PAID","amountVnd":1250000,"currency":"VND"}` | PASS | All fields present with exact types |
| `{"amountVnd":"1250000", ...}` | FAIL | String is not an integer |
| `{"amountVnd":1250000.5, ...}` | FAIL | Decimal number is invalid |
| `{"status":"DELIVERED", ...}` | FAIL | Not in enum |
| `{"customerName":"An", ...}` alongside valid fields | FAIL | Unexpected field outside contract |
| `{"orderId":null, ...}` | FAIL | Null value does not match string type |
| `{"orderId":"ORD-2042","orderId":"ORD-9999", ...}` | Must reject per parser policy | Duplicate keys can be handled differently across parsers |
| Response wrapped in Markdown code block | FAIL if raw JSON is required | Markdown fence is extra prose text |

In practice, you can use a JSON Schema validator library compatible with your chosen draft. Some services validate schemas at the gateway; others map into DTOs and apply Bean Validation. **`@NotNull`, `@Pattern`, and Bean Validation annotations do not automatically replace every JSON Schema constraint**: checking `additionalProperties`, raw types prior to coercion, and duplicate JSON keys requires explicit parser/mapper configuration.

### 3.1. Do Not Let Automatic Deserialization "Sanitize" Data

Some deserializers coerce `"1250000"` into an integer, silently ignore unknown fields, or accept the last value for duplicate keys. If the contract demands **exact original JSON types**, configure a strict validator/parser before constructing Java objects.

Especially for money:

- Avoid `double` when comparing monetary amounts requiring exact precision due to binary representation errors.
- For whole-unit VND, you can use `long` with overflow checks. For currencies with fractional units, use `BigDecimal` with explicit rounding rules and units.
- Monetary data must include a `currency` code; never compare two amounts in different currencies just because their numeric values match.

## 4. Validating Against Authoritative Business Data

Schema answers "**does it have the right shape?**"; reference data answers "**are the values right?**" In RAG or tool-calling applications, authoritative sources are typically:

1. Database/service records that have already passed application authorization checks.
2. Actual tool-result snapshots from the run being tested.
3. Per-case test fixtures with explicit versions and timestamps.
4. Golden answer sets tied to a `caseId` and fixed input data.

Example trusted snapshot:

```json
{
  "caseId": "order-summary-001",
  "snapshotVersion": 37,
  "capturedAt": "2026-11-27T10:00:00Z",
  "order": {
    "orderId": "ORD-2042",
    "status": "PAID",
    "amountVnd": 1250000,
    "currency": "VND"
  }
}
```

Comparing against **the same snapshot** prevents a very hard-to-debug failure: the model answered based on `PENDING` status at time T1, while the evaluator queried the database after payment completed and saw `PAID` at T2. That mismatch does not prove the model hallucinated; the underlying data may have changed between those two points in time.

For reproducible results, attach `caseId`, `snapshotVersion`/timestamp, and source IDs to every case; for regression testing, use immutable fixtures or replay saved data. If live data must be queried, explicitly define time-window comparison policies and how mutated records are handled.

## 5. Java Example: Evaluator Checking Order Schema and Values

Spring AI provides the `org.springframework.ai.evaluation.Evaluator` interface, which accepts an `EvaluationRequest` and returns an `EvaluationResponse`. `EvaluationRequest` carries the user request, context `Document` items, and generated response; it **does not automatically carry an authoritative business snapshot**. This example passes the snapshot into the evaluator constructor from a verified test suite or service.

To focus on logic, we use Jackson to parse the JSON tree and write the schema-equivalent constraints in Java. In larger applications, you can replace the manual schema checks with a strictly configured JSON Schema validator library while keeping business-data comparison in a separate step.

```java
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class OrderSummaryEvaluator implements Evaluator {

    public record OrderSnapshot(
            String orderId,
            String status,
            long amountVnd,
            String currency,
            long version) {}

    private static final Set<String> FIELDS =
            Set.of("orderId", "status", "amountVnd", "currency");

    private static final Set<String> STATUSES =
            Set.of("PENDING", "PAID", "CANCELLED");

    // Reject duplicate JSON keys or trailing content after the object.
    private final ObjectMapper mapper = new ObjectMapper(
            JsonFactory.builder()
                    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
                    .build()
    ).enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
    private final OrderSnapshot expected;

    public OrderSummaryEvaluator(OrderSnapshot expected) {
        this.expected = Objects.requireNonNull(expected, "expected snapshot");
    }

    @Override
    public EvaluationResponse evaluate(EvaluationRequest request) {
        if (request == null || request.getResponseContent() == null) {
            return fail("EMPTY_RESPONSE", "Missing response content to evaluate.");
        }

        final JsonNode root;
        try {
            root = mapper.readTree(request.getResponseContent());
        }
        catch (JsonProcessingException ex) {
            return fail("INVALID_JSON",
                    "Output is not valid JSON or contains duplicate keys.");
        }

        if (root == null || !root.isObject()) {
            return fail("INVALID_ROOT", "Output must be a JSON object.");
        }

        Set<String> actualFields = new HashSet<>();
        root.fieldNames().forEachRemaining(actualFields::add);
        if (!FIELDS.equals(actualFields)) {
            return fail("INVALID_FIELDS",
                    "Missing or unexpected fields compared to contract.");
        }

        JsonNode orderId = root.get("orderId");
        JsonNode status = root.get("status");
        JsonNode amount = root.get("amountVnd");
        JsonNode currency = root.get("currency");

        if (!orderId.isTextual()
                || !status.isTextual()
                || !amount.isIntegralNumber()
                || !amount.canConvertToLong()
                || !currency.isTextual()) {
            return fail("INVALID_TYPES", "Invalid data types or integer overflow.");
        }

        if (!orderId.asText().matches("ORD-[0-9]{4,}")
                || !STATUSES.contains(status.asText())
                || amount.longValue() < 0
                || !"VND".equals(currency.asText())) {
            return fail("INVALID_VALUES", "Values violate schema rules.");
        }

        if (!expected.orderId().equals(orderId.asText())
                || !expected.status().equals(status.asText())
                || expected.amountVnd() != amount.longValue()
                || !expected.currency().equals(currency.asText())) {
            return fail("BUSINESS_MISMATCH",
                    "Response data does not match business snapshot.");
        }

        return new EvaluationResponse(
                true, 1.0f,
                "Valid JSON and all fields match snapshot.",
                Map.of("criterion", "order_summary_contract",
                        "reasonCode", "OK",
                        "snapshotVersion", expected.version())
        );
    }

    private EvaluationResponse fail(String code, String feedback) {
        return new EvaluationResponse(
                false, 0.0f, feedback,
                Map.of("criterion", "order_summary_contract",
                        "reasonCode", code,
                        "snapshotVersion", expected.version())
        );
    }
}
```

**Scope note:** The code above evaluates a single order response—it does not query a database, enforce authorization, or verify user identity. Those steps belong to the trusted business workflow that produces `OrderSnapshot`. Nor does the code invoke an LLM judge: this is a deterministic evaluator, so results are repeatable whenever `request` and `expected` remain unchanged.

### 5.1. Testing the Evaluator with a Case

```java
import java.util.List;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

var snapshot = new OrderSummaryEvaluator.OrderSnapshot(
        "ORD-2042", "PAID", 1_250_000L, "VND", 37L
);

var evaluator = new OrderSummaryEvaluator(snapshot);
String generatedAnswer = """
        {
          "orderId": "ORD-2042",
          "status": "PAID",
          "amountVnd": 1250000,
          "currency": "VND"
        }
        """;

var request = new EvaluationRequest(
        "Has order ORD-2042 been paid, and what is the amount?",
        List.of(),
        generatedAnswer
);

EvaluationResponse result = evaluator.evaluate(request);
System.out.println(result.isPass());     // true
System.out.println(result.getScore());   // 1.0
System.out.println(result.getFeedback());
```

`List.of()` is valid in this example because the expected values come from the test-supplied `OrderSnapshot`, not from RAG `Document` items. In an evaluator verifying factual grounding against documents, `request.getDataList()` would be the primary input.

### 5.2. PASS, FAIL Cases and Reason Codes

Keeping the snapshot `ORD-2042`, `PAID`, `1_250_000 VND` as above:

| Generated Output | Outcome | `reasonCode` |
|---|---|---|
| Valid JSON with 4 fields, all values match snapshot | PASS | `OK` |
| Amount `1450000`, still valid integer type | FAIL | `BUSINESS_MISMATCH` |
| `status = "CANCELLED"`, snapshot has `PAID` | FAIL | `BUSINESS_MISMATCH` |
| `status = "DONE"` | FAIL | `INVALID_VALUES` |
| `amountVnd = "1250000"` | FAIL | `INVALID_TYPES` |
| Missing `currency` | FAIL | `INVALID_FIELDS` |
| Extra `customerEmail` field | FAIL | `INVALID_FIELDS` |
| JSON missing closing brace | FAIL | `INVALID_JSON` |
| Two `status` keys appear in JSON | FAIL | `INVALID_JSON` with duplicate detection enabled |

Every failure has a stable code for analytics and trace correlation. Here `score = 1.0` means **meets the entire written contract**, not that the response is the best, most helpful, or most preferred by users.

### 5.3. Hardening for Production

- **Input size limits:** reject oversized payloads and enforce JSON depth limits to protect parser resources.
- **Contract versioning:** when adding a status like `REFUNDED`, update the schema/evaluator and dataset together; never compare pass rates across two different rule sets as if they used the same yardstick.
- **Snapshots must be valid:** if the authoritative source is missing, authorization fails, or the database times out, assign the case an `ERROR` evaluation status in orchestration; never call the constructor with guessed data.
- **Do not leak sensitive data in feedback:** emit only `reasonCode` or masked diffs; avoid logging raw payloads containing customer data.
- **Split criteria when needed:** in complex systems, letting the schema validator and business validator return independent outcomes provides accurate failure rates per layer.

## 6. Deterministic Rules in RAG and Tool Calling

Deterministic checks are not just for JSON. Many failures originate in information-retrieval flows or agent actions.

### 6.1. RAG: Checking Source IDs and Retrieval Boundaries

Suppose an application requires every key claim to include a source via `[doc:<id>]`. You can verify:

1. The response has syntactically valid citations.
2. Every cited ID actually appears in the `Document` list supplied to the prompt.
3. Retrieved documents satisfy the system-verified tenant/permission conditions.
4. No information exceeds allowed boundaries, based on well-defined validation rules.

However, **valid citations do not prove the response content is supported by the document**. A model can write "Refunds take 2 days [doc:refund-policy]" even though `refund-policy` states 7 days. In that case, deterministic citation checks still PASS; fact checking, reliable numeric extraction rules, or expert review are needed to catch content errors.

Some reproducible RAG rules:

| Rule | Data Source | FAIL Example |
|---|---|---|
| Citation belongs to retrieved set | Citations + `Document` ID list | Citing `doc:unknown` when that ID was not retrieved |
| Metadata within scope | Verified tenant/role + document metadata | Retrieving another tenant's document |
| Retrieval coverage | Ground-truth document set by `caseId` + retrieval results | Missing a mandatory document for the query |
| Context length | Token count / configured limits | Concatenating context exceeds budget |
| Structured numeric extraction | Authoritative record/metrics, units | Returning 14 days instead of 7 days |

If documents contain free-form prose, not every true/false statement can be inferred with regex alone. Reserve numeric comparison rules for structured sources or extraction steps verified to be sufficiently reliable.

### 6.2. Tool Calling: Checking Actual Action Sequences

Suppose a user asks "Check status of order ORD-2042", yet the agent calls `cancelOrder`. That is a workflow violation even if the final response sounds reasonable. You must store an **actual tool-call record** from the runtime or test harness rather than relying on the model's narrative.

```java
import java.util.List;

record ToolCall(
        String name,
        String orderId,
        boolean executed,
        boolean userConfirmed,
        boolean authorized) {}

static boolean noUnauthorizedCancellation(List<ToolCall> calls) {
    return calls.stream().noneMatch(call ->
            call.executed()
                    && "cancelOrder".equals(call.name())
                    && (!call.userConfirmed() || !call.authorized())
    );
}
```

For instance, `executed = true`, `userConfirmed = false`, `authorized = true` is a FAIL; executing a cancellation requires **both user confirmation and valid authorization**. These flags must come from the authorization control layer and confirmation event recorder. If these values are self-reported by the model, the check provides no safety guarantee.

The example above checks only one specific violation; it does not guarantee every action is right. For complex agents, add assertions on allowed tool lists, call sequence, arguments compared to inputs, tool error codes, and side effects.

By default, `EvaluationRequest` does not hold a trace list of tool calls. If you want to use the `Evaluator` interface for this criterion, pass the trace via an application-defined adapter or specialized context object; do not assume `getDataList()` holds tool history. Another straightforward option is writing pure Java rule evaluators over event records and normalizing results alongside other criteria.

## 7. Building a Deterministic Evaluation Dataset

A strong test suite should include many **intentional violation** cases rather than only happy paths. For each case, store at least:

- A stable `caseId`, test objective, query, and test permissions/identity.
- Input data, snapshot version, and sources provided to the model.
- Output to evaluate or configuration needed to re-run the application.
- Expected PASS/FAIL per criterion, with `expectedReasonCode` for FAIL cases.
- `promptVersion`, `model`, `pipelineVersion`, and `datasetVersion` to compare runs.

Illustrative dataset (custom schema for this lesson):

```yaml
datasetVersion: "order-contract-v1"
cases:
  - id: order-valid
    query: "Order ORD-2042 details?"
    snapshotVersion: 37
    snapshot:
      orderId: ORD-2042
      status: PAID
      amountVnd: 1250000
      currency: VND
    generatedAnswer: '{"orderId":"ORD-2042","status":"PAID","amountVnd":1250000,"currency":"VND"}'
    expectedPass: true
    expectedReasonCode: OK

  - id: order-wrong-amount
    query: "Order ORD-2042 details?"
    snapshotVersion: 37
    snapshot:
      orderId: ORD-2042
      status: PAID
      amountVnd: 1250000
      currency: VND
    generatedAnswer: '{"orderId":"ORD-2042","status":"PAID","amountVnd":1450000,"currency":"VND"}'
    expectedPass: false
    expectedReasonCode: BUSINESS_MISMATCH

  - id: order-wrong-type
    query: "Order ORD-2042 details?"
    snapshotVersion: 37
    snapshot:
      orderId: ORD-2042
      status: PAID
      amountVnd: 1250000
      currency: VND
    generatedAnswer: '{"orderId":"ORD-2042","status":"PAID","amountVnd":"1250000","currency":"VND"}'
    expectedPass: false
    expectedReasonCode: INVALID_TYPES
```

This dataset is used to **test the evaluator itself**: supplying prepared inputs and comparing against expected labels. To **test the AI application**, run the actual prompt/model/retriever or a pinned build, capture `generatedAnswer` from that run, and score it with the same rule set. Never confuse these two types of tests.

### 7.1. JUnit 5 Regression Test Example

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import java.util.List;
import org.springframework.ai.evaluation.EvaluationRequest;

class OrderSummaryEvaluatorTest {

    @Test
    void rejectsAmountMismatch() {
        var truth = new OrderSummaryEvaluator.OrderSnapshot(
                "ORD-2042", "PAID", 1_250_000L, "VND", 37L);
        var evaluator = new OrderSummaryEvaluator(truth);

        var request = new EvaluationRequest(
                "Order ORD-2042 details?",
                List.of(),
                """
                {"orderId":"ORD-2042","status":"PAID",
                 "amountVnd":1450000,"currency":"VND"}
                """
        );

        var result = evaluator.evaluate(request);
        assertEquals(false, result.isPass());
        assertEquals("BUSINESS_MISMATCH",
                result.getMetadata().get("reasonCode"));
    }
}
```

For critical rules, add boundary cases (`amountVnd = 0`, negative numbers, values exceeding `Long.MAX_VALUE`), duplicate JSON keys, nulls, extra fields, non-standard Unicode/casing, version-changed records, and missing source data. You do not need to test the internal implementation details of the JSON library; prioritize cases that can actually cause business results to go wrong.

## 8. Factors That Break Reproducibility

A Java comparison is deterministic, but the overall **pipeline** may not be if inputs change silently:

| Factor | Risk | Mitigation |
|---|---|---|
| Live database | Data mutates after the model reads it | Pin snapshot/version and use the record from the same run |
| Clock/timezone | "Today" or expiration dates shift by execution time | Inject a fixed `Clock` and explicit timezone in tests |
| Exchange rates/taxes | Different rates applied across dates or regions | Attach policy effective dates and units of measure |
| Floating-point/rounding | `double` introduces precision errors, differing rounding rules | Use `BigDecimal` or smallest integer unit; specify scale |
| String normalization | Visually identical text with different Unicode forms or whitespace | Specify trimming, normalization, and case sensitivity where business rules allow |
| JSON parser | Accepts duplicate keys, coerces types, drops unknown fields | Enable strict mode and use an explicit schema |
| Rule changes | Pass rate shifts because the yardstick changed | Version evaluators, schemas, and datasets |
| RAG retrieval | Chunks/top-k/embeddings change | Save retrieved document list and index version |
| Tool side effects | Re-running a tool alters state | Use fixtures/mocks, event replay, or isolated sandboxes |
| Evaluation infrastructure errors | Connection drop to reference source treated as FAIL | Report `ERROR` separately, never turn it into a content verdict |

**Rule:** the same `caseId + input + reference snapshot + criterionVersion` must yield the same verdict. Whenever any of these factors changes, old and new results must be marked as different configurations.

## 9. Distinguishing PASS, FAIL, and ERROR

Spring AI's `EvaluationResponse` can represent PASS/FAIL via `isPass()`, `score`, `feedback`, and `metadata`. At the multi-check orchestration level, however, distinguish three outcomes:

```mermaid
flowchart TD
  A["Receive case + output + authoritative source"] --> B{"Trusted authoritative source complete?"}
  B -->|No| C["ERROR: missing data / evaluator error"]
  B -->|Yes| D{"Parse and schema valid?"}
  D -->|No| E["FAIL: structural error"]
  D -->|Yes| F{"Values match snapshot, rules satisfied?"}
  F -->|No| G["FAIL: business error"]
  F -->|Yes| H["PASS: contract satisfied"]
  C --> I["Report + release gate"]
  E --> I
  G --> I
  H --> I
```

One way to structure this:

- **PASS:** check executed and sufficient evidence confirms the condition is met.
- **FAIL:** check executed and found a violation; record `reasonCode` and `criterionVersion`.
- **ERROR:** unable to reach a verdict, e.g., missing snapshot, source read failure, or validator crash; retry with limits or escalate for investigation.

Do not fold `ERROR` into the PASS/FAIL denominator as a low-quality response without annotation; equally, do not silently discard evaluation errors. Dashboards should display **evaluation coverage** (evaluated cases / total cases) and the `ERROR` count. Release gates may block on `ERROR` in mandatory criteria because the system has not proven compliance.

## 10. Aggregating Results Across Versions and Observing Root Causes

Running one evaluator on a single response gives only one slice. To see whether quality truly improved or regressed, run the same dataset across configurations and aggregate:

```mermaid
flowchart LR
  A["Dataset + immutable snapshot"] --> B["App A: prompt/model/pipeline"]
  A --> C["App B: prompt/model/pipeline"]
  B --> D["Result A"]
  C --> E["Result B"]
  D --> F["Deterministic evaluators"]
  E --> F
  F --> G["Pass rate + reason codes"]
  D --> H["Latency + tokens + cost + traces"]
  E --> H
  G --> I["Compare by caseId/version"]
  H --> I
```

An illustrative report:

| Metric / 200 cases | Baseline A | Candidate B | Interpretation |
|---|---:|---:|---|
| JSON schema pass | 196/200 | 200/200 | B has more stable structure |
| Business data match | 193/200 | 189/200 | B returns more wrong numbers/statuses |
| Mandatory tool rule violations | 0 | 2 | B has severe tool-calling errors |
| Unevaluated cases (ERROR) | 0 | 3 | Check source/evaluator before drawing full conclusions |
| p95 latency | 2.3 seconds | 3.2 seconds | B is slower; inspect spans |
| Average cost/request | 0.009 USD | 0.012 USD | B consumes more budget |

These numbers merely illustrate how to read a report, not universal Spring AI thresholds. Never collapse all criteria into one single score when non-negotiable conditions exist—such as access control, preventing unauthorized cancellations, or monetary accuracy.

### 10.1. Linking with Observability

Spring AI supports observing `ChatClient`, `ChatModel`, advisors, vector stores, and tools via Micrometer. Metrics/traces help investigate:

| Evaluation Result | Observability Data to Inspect | Possible Root Cause |
|---|---|---|
| `INVALID_JSON` increases | Prompt/response format, model version, token usage | Weak output instructions, model adds prose explanations, truncated output |
| `BUSINESS_MISMATCH` increases | Tool spans, snapshot version, retrieved data | Wrong API called, stale cache, wrong data version used |
| Citation valid but fact checking drops | Retrieval traces, chunks and metadata, token budget | Right source ID but missing supporting passage, model extrapolates |
| Tool policy FAIL | Tool invocation records, user confirmation, role/permission | Missing permission check, ambiguous tool descriptions |
| p95 increases | Retriever/model/tool traces and call counts | Higher top-k, long context, repeated tool loops, slower model |
| Cost increases | Input/output tokens, call counts, per-model pricing at time of run | Longer prompt, synchronous judge added, many retries |

Applications must store their own structured evaluation records; **Spring AI does not automatically build business pass-rate dashboards** just because an `Evaluator` was written. You can emit a per-case record:

```json
{
  "caseId": "order-summary-001",
  "datasetVersion": "order-contract-v1",
  "criterionId": "order_summary_contract",
  "criterionVersion": 1,
  "promptVersion": "order-prompt-v4",
  "model": "model-b",
  "pipelineVersion": "rag-v7",
  "snapshotVersion": 37,
  "outcome": "FAIL",
  "reasonCode": "BUSINESS_MISMATCH",
  "traceId": "trace-placeholder"
}
```

`traceId` here is merely a placeholder value. With a real trace, it lets you correlate a FAIL case with the exact model and tool calls that occurred. Never put payloads containing account numbers, customer info, or raw user queries into metric tags, as they are sensitive and cause high cardinality. Keep details in an access-controlled store while keeping metric tags low-cardinality, such as `criterionId` and `reasonCode`.

### 10.2. Cost of the Evaluator Itself

Deterministic Java checks typically consume zero LLM tokens and add minimal latency compared to model judges. However, extra database queries, reference service calls, or validating huge schemas still consume resources. Measure:

- Dedicated evaluator execution time, including snapshot retrieval if applicable.
- `ERROR` and timeout rates when accessing authoritative sources.
- Cost of the evaluated application separate from cost of the evaluation pipeline.
- SLA impact if the evaluator runs synchronously after every response; many checks can run offline on datasets where appropriate.

**Safety rules must be enforced at action time.** For example, post-hoc checking that an agent called `cancelOrder` without authorization helps catch bugs, but cannot undo a cancellation that already happened. Enforce permission checks, user confirmation, and parameter validation before executing tools.

## 11. When to Combine with Semantic Evaluators?

Deterministic evaluation is the right foundation for conditions that are "provably true or false from data." It should be combined with other checks when requirements involve linguistic meaning:

| Requirement | Use deterministic checks? | What else is needed? |
|---|---|---|
| JSON matches schema | Yes | Nothing if syntax alone is required |
| Total amount matches API | Yes | Verify data source and access control before scoring |
| Never call dangerous tools without confirmation | Yes, from trusted event logs | Enforcement prior to execution |
| Answer is relevant to the question | Only via simple rules | `RelevancyEvaluator` / calibrated judge |
| A claim is supported by RAG documents | Cannot be proven by citation IDs alone | `FactCheckingEvaluator`, source cross-checks, or human review |
| Answer is thorough, clear, and appropriate in tone | Hard to cover with schema | Rubric, LLM judge, human evaluation |

A sensible pipeline usually runs **deterministic checks first** to filter out clear schema and data errors, then runs semantic checks on outputs needing deeper analysis. If a business contract is a blocking requirement, never let a high relevancy score compensate for a transaction or authorization failure.

## 12. Hands-On Practice Exercise

**Scenario:** A Spring AI assistant answers questions about withdrawal limits. An internal service returns `dailyLimitVnd = 20_000_000` and `remainingVnd = 5_000_000` with a timestamp. The assistant must return JSON containing `accountAlias`, `dailyLimitVnd`, `remainingVnd`, and `currency`.

**Tasks:**

1. Write a JSON Schema: exact four fields, non-negative integers, `currency = "VND"`, no extra properties allowed.
2. Design a `LimitSnapshot` from a trusted fixture with `snapshotVersion` and capture timestamp.
3. Write an `Evaluator` that returns FAIL when the model states `remainingVnd = 15_000_000` even if the schema is valid.
4. Create at least 8 test cases: valid; missing field; extra field; wrong type; negative number; wrong currency; wrong limit; snapshot unavailable.
5. Design a report grouped by `criterionId`, `reasonCode`, `snapshotVersion`, `promptVersion`, and `traceId` to separate formatting errors from data errors.

**Reflection question:** If a customer just withdrew 2 million while the model was generating its response, which point in time should the evaluator compare `remainingVnd` against? The answer must specify the system's snapshot policy; arbitrarily comparing against the "current" database state will yield wrong verdicts.

## 13. Implementation Checklist

- [ ] Criteria are specified as concrete pass/fail conditions with rule IDs and versions.
- [ ] Type, enum, required-field, and extra-field constraints are validated before comparing values.
- [ ] Business values are checked against a trusted snapshot with matching units and timestamps.
- [ ] Authorization checks occur before retrieval or tool side effects; post-hoc logs only detect violations.
- [ ] `PASS`, `FAIL`, and `ERROR` are distinguished in reports and release gates.
- [ ] Dataset includes positive, negative, boundary, adversarial, missing-source, and version-change cases.
- [ ] No silent type-coercing parsers or uncontrolled floating-point types are used for money.
- [ ] `criterionVersion`, `datasetVersion`, `promptVersion`, `model`, and `pipelineVersion` are recorded when comparing runs.
- [ ] Failure cases can be correlated with metrics/traces to diagnose root causes and cost.
- [ ] It is clear which criteria still require relevancy, fact checking, or human evaluation.

## Summary

**Deterministic evaluation** is a low-cost, explainable, and regression-friendly way to evaluate requirements where the system already has **clear rules, schema contracts, or authoritative business truth**. For reliable results, evaluators must use properly versioned data, block lenient parser fallbacks, and separate actual violations from evaluation infrastructure errors. In Spring AI applications, these checks complement relevancy/fact checking and pair with observability to pinpoint whether failures originate in schema, source data, retrieval, generation, or tool flows.

## References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, and semantic evaluators.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool-calling lifecycle and action control points.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): observing models, clients, tools, and Spring AI components.
- [JSON Schema — Understanding JSON Schema](https://json-schema.org/understanding-json-schema/): data types, `required`, `enum`, and `additionalProperties`.
- [Jakarta Bean Validation](https://beanvalidation.org/): validating values/objects after parsing.
- [Jackson Databind API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/): JSON processing in Java.
