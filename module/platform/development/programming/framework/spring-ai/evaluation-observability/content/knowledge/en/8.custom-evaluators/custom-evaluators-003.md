# Evaluating JSON Format, Required Fields, and Allowed Values

> **Chapter:** Custom Evaluators  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality with datasets, relevancy, fact checking, RAG/tool-calling testing, while using metrics, traces, cost, and latency to detect quality degradation across prompt, model, and pipeline versions.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish between **syntactically valid JSON**, **JSON matching a data contract**, and **content accurate according to business evidence**.
2. Write a JSON Schema to validate required fields, data types, allowed value sets, extra fields, arrays, boundary values, and conditional rules.
3. Implement a custom `Evaluator` in Spring AI to validate JSON responses with Jackson and return aggregatable error codes.
4. Build a dataset with PASS/FAIL cases, run regression tests when changing prompts/models/pipelines, and interpret results by root cause.
5. Know when to add fact checking, RAG retrieval checks, tool-call checks, and observability even when JSON already passes validation.

## 1. Why Evaluate AI Application JSON?

Spring AI applications frequently require models to produce data for downstream code to consume: classification results, order details, citation verification reports, tool-call arguments, or summaries shaped as DTOs. Even if an answer looks helpful to a human reader, the program will fail if:

- The model wraps data in a Markdown code block instead of returning raw JSON.
- The JSON has trailing commas, missing braces, comments, or two consecutive objects.
- A required field like `decision` is missing, or `null` is returned where a string is required.
- `"0.9"` is used instead of the number `0.9`; an out-of-enum value such as `"MAYBE"` is used instead of `"SUPPORTED"`.
- Disallowed keys are added, such as `internalReasoning` or `customerEmail`.
- Cross-field logic is violated: reporting `INSUFFICIENT_EVIDENCE` while still supplying a list of sources claimed to prove the conclusion.
- The JSON is completely well-formed yet cites a document that was never retrieved, or states a conclusion unsupported by the documents.

The first group of errors can be checked using **deterministic rules** without calling another model to judge. Errors involving truth or semantics require additional evidence or semantic evaluators.

| Validation Layer | Question | Implementation | Limitations |
|---|---|---|---|
| JSON syntax | Can the parser read exactly one JSON value? | JSON parser in strict mode | Knows nothing about business structure |
| Schema contract | Are all fields, types, enums, and cross-field rules satisfied? | JSON Schema / validator / Java rules | Knows nothing about factual truth |
| Reference data | Do source IDs, customer IDs, and numbers match trusted data? | Compare against snapshot or actual context | Requires properly versioned reference data |
| Semantics/groundedness | Is the conclusion supported by the documents? | `FactCheckingEvaluator`, specialized rules, or human reviewers | Judges also require calibration |
| Execution flow | Were tools called with right permissions, arguments, and speed? | Events/traces + metrics + policy engine | Cannot be inferred from final JSON |

### 1.1. Valid Does Not Mean Accurate

Suppose a RAG application supplies a document stating that a refund request is processed in **7 business days**. The model returns:

```json
{
  "caseId": "CASE-0007",
  "decision": "SUPPORTED",
  "answer": "Refund processing time is 14 business days.",
  "citations": ["refund-policy-v3"],
  "confidence": 0.96
}
```

If both structure and source ID are valid, a format evaluator can still PASS. The conclusion "14 days" contradicting the source's "7 days" must be caught at the **content validation layer**. Therefore, name criteria accurately: `json_contract_pass` is different from `fact_check_pass`.

## 2. Designing the Output Contract Before Writing Code

We will build a RAG assistant returning JSON with **five required fields**:

| Field | JSON Type | Rules |
|---|---|---|
| `caseId` | string | Matches `CASE-` followed by exactly 4 digits, e.g., `CASE-0007` |
| `decision` | string | Only accepts `SUPPORTED`, `REFUTED`, or `INSUFFICIENT_EVIDENCE` |
| `answer` | string | Non-empty; content verified by another evaluator |
| `citations` | array of string | Each ID non-empty, unique, at most 8 items |
| `confidence` | number | From 0 to 1, inclusive |

Combination rules:

- If `decision = INSUFFICIENT_EVIDENCE`, `citations` must be an empty array.
- If `decision = SUPPORTED` or `REFUTED`, there must be **at least one citation**.
- Every citation (if any) must appear in the `Document` items actually supplied in the context of that RAG turn.
- Any field outside the five defined fields is rejected.
- `caseId` must match the system-supplied test case/session ID, not merely match the regex.

With this contract, JSON evaluation can run separately from claim-content evaluation. Never label a rule "fully accurate" when it only verifies formatting and source IDs.

### 2.1. Structural Rules vs. Value Rules

Suppose the response is:

```json
{
  "caseId": "CASE-0007",
  "decision": "SUPPORTED",
  "answer": "According to the document, refunds take 7 business days.",
  "citations": ["refund-policy-v3"],
  "confidence": 0.88
}
```

From this, independently define the conditions verifiable without an LLM call:

1. `JSON_SYNTAX`: parses into **exactly one** JSON object, with no trailing explanation text after the object.
2. `REQUIRED_FIELDS`: none of `caseId`, `decision`, `answer`, `citations`, or `confidence` is missing.
3. `NO_EXTRA_FIELDS`: no unexpected keys, even ones added by the model "to be helpful."
4. `FIELD_TYPES`: preserves original JSON types, without coercing strings into numbers.
5. `ALLOWED_VALUES`: `decision` belongs to the enum, `confidence` is in 0..1, `caseId` matches pattern.
6. `CROSS_FIELD_RULE`: citation count aligns with decision.
7. `SOURCE_MEMBERSHIP`: citation IDs belong to the provided set of retrieved documents.
8. `CASE_MATCH`: `caseId` in the response matches the case under evaluation.

`SOURCE_MEMBERSHIP` can pass even if the document's content does not support the answer; `CASE_MATCH` is only trustworthy if the expected ID comes from the test harness or service rather than another model-generated field.

## 3. JSON Schema: Declaring the Contract Explicitly

JSON Schema Draft 2020-12 expresses structural and value constraints as a JSON document. Example:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.org/schemas/rag-evaluation-v1",
  "title": "RagEvaluationOutput",
  "type": "object",
  "required": [
    "caseId",
    "decision",
    "answer",
    "citations",
    "confidence"
  ],
  "properties": {
    "caseId": {
      "type": "string",
      "pattern": "^CASE-[0-9]{4}$"
    },
    "decision": {
      "type": "string",
      "enum": [
        "SUPPORTED",
        "REFUTED",
        "INSUFFICIENT_EVIDENCE"
      ]
    },
    "answer": {
      "type": "string",
      "minLength": 1
    },
    "citations": {
      "type": "array",
      "maxItems": 8,
      "uniqueItems": true,
      "items": {
        "type": "string",
        "pattern": "^[A-Za-z0-9_.:-]+$"
      }
    },
    "confidence": {
      "type": "number",
      "minimum": 0,
      "maximum": 1
    }
  },
  "additionalProperties": false,
  "if": {
    "properties": {
      "decision": {
        "const": "INSUFFICIENT_EVIDENCE"
      }
    },
    "required": ["decision"]
  },
  "then": {
    "properties": {
      "citations": {
        "maxItems": 0
      }
    }
  },
  "else": {
    "properties": {
      "citations": {
        "minItems": 1
      }
    }
  }
}
```

Here `$id` is an example schema identifier URI, not a URL that must be fetched over the network. At runtime, keep schemas in version-controlled resources. Use a validator library that supports **Draft 2020-12 specifically**, because several conditional keywords behave differently across drafts.

### 3.1. Understanding Key Keywords Properly

| Keyword | Practical Meaning | Common Mistakes |
|---|---|---|
| `type: "object"` | Output must be an object | Only checking parser success, ignoring arrays/strings |
| `properties` | Defines schemas for known keys | Confusing `properties` with being required |
| `required` | Lists keys that **must appear** | Assuming `required` forbids `null` |
| `additionalProperties: false` | Rejects keys outside `properties`/`patternProperties` at the same level | Forgetting to apply it to nested objects |
| `type: "integer"` | Integer value per JSON Schema rules | Assuming JSON numbers with fractional syntax are rejected when mathematically whole |
| `enum` | Value must match one of the choices exactly | Silently normalizing `SUPPORTED` to `supported` |
| `const` | Value must equal a single constant | Using it for a list when `enum` is needed |
| `pattern` | String matches regex | Forgetting `^` and `$` when full-string match is intended |
| `minimum`, `maximum` | Numeric value bounds | Confusing with string length |
| `minLength`, `maxLength` | String length bounds | Assuming `minLength: 1` means "cannot be whitespace-only" |
| `items` | Every element of the array must satisfy the schema | Only checking the first element |
| `minItems`, `maxItems` | Element count | Forgetting to block empty arrays in source-required branches |
| `uniqueItems` | Array elements must not repeat | Using it when meaningful duplicates are allowed by business rules |
| `if` / `then` / `else` | Conditional constraints | Forgetting to branch on the insufficient-evidence state |

**Distinguishing missing fields from null fields:**

```json
{}
```

This object is **missing** `answer`. In contrast:

```json
{"answer": null}
```

The second object **has** the `answer` key, so `required` alone is satisfied; however, it **fails** `"type": "string"`. To allow null for a specific field, declare it explicitly, such as `"type": ["string", "null"]`. Never accidentally allow null across every field.

### 3.2. Distinguishing Numeric and String Types

| JSON Value | `type: "number"` | `type: "integer"` | `type: "string"` |
|---|---|---|---|
| `0.88` | PASS | FAIL | FAIL |
| `1` | PASS | PASS | FAIL |
| `1.0` | PASS | PASS per JSON Schema semantics | FAIL |
| `"0.88"` | FAIL | FAIL | PASS |
| `true` | FAIL | FAIL | FAIL |
| `null` | FAIL | FAIL | FAIL |

In JSON Schema, a number with a mathematically integer value like `1.0` can satisfy `integer`; therefore, **do not** equate the `integer` keyword with a character-level prohibition on decimal points in JSON syntax. If the application requires strict character-level integer formatting, add explicit serialization/parser rules and clear tests.

### 3.3. Rules on Nested Objects

`additionalProperties: false` only controls undeclared keys on **the object currently being evaluated**. If a response contains:

```json
{
  "customer": {
    "id": "C-42",
    "privateToken": "should-not-appear"
  }
}
```

To forbid `privateToken`, define a schema for `customer` and place `additionalProperties: false` on that nested schema. This is especially important for AI outputs because models may speculatively add sensitive fields. If the contract uses `allOf`, `oneOf`, or multiple combined schemas, understand the difference between `additionalProperties` and `unevaluatedProperties` in your chosen draft.

## 4. Format Test Matrix Before Writing the Evaluator

Suppose the RAG context contains a `Document` with ID `refund-policy-v3` and expected `caseId` is `CASE-0007`:

| Response Variant | Contract Outcome | Reason |
|---|---|---|
| Sample JSON from section 2.1 | PASS | Valid syntax, fields, enums, cross-field rule, and source |
| Output is array `[{"caseId":"CASE-0007"}]` | FAIL | Root is not an object |
| JSON wrapped in Markdown code fence | FAIL | Not raw JSON |
| Trailing text "I have verified" after JSON | FAIL | Trailing content |
| Two `decision` keys in the same object | FAIL | Duplicate keys must be blocked at parse time |
| Missing `confidence` | FAIL | Required field |
| `confidence: null` | FAIL | Wrong type |
| `confidence: "0.88"` | FAIL | String instead of number |
| `confidence: 1.25` | FAIL | Out of range 0..1 |
| `decision: "UNKNOWN"` | FAIL | Out of enum |
| `citations: ["refund-policy-v3", "refund-policy-v3"]` | FAIL | Duplicate items |
| `decision: "SUPPORTED", citations: []` | FAIL | Missing source in required branch |
| `decision: "INSUFFICIENT_EVIDENCE", citations: ["refund-policy-v3"]` | FAIL | Conflict between decision and citations |
| `citations: ["unknown-doc"]` | FAIL at lookup step | ID not in retrieved sources |
| `caseId: "CASE-0008"` | FAIL at lookup step | Different from requested test case |
| `answer` states wrong conclusion, JSON and IDs valid | May PASS JSON contract | Needs additional fact checking |

A good evaluator should report **which violation** occurred rather than merely returning `false`. When multiple conditions fail simultaneously, apply a deterministic check order such as **parse → structure → types → values → conditional rules → sources** so each case produces a stable primary error code. If multiple violations are needed at once for prompt debugging, return a list of violations while keeping the result structure consistent.

## 5. Building a Custom JSON Evaluator in Spring AI

Spring AI provides `org.springframework.ai.evaluation.Evaluator`:

```java
@FunctionalInterface
public interface Evaluator {
    EvaluationResponse evaluate(EvaluationRequest evaluationRequest);
}
```

`EvaluationRequest` contains `userText`, `dataList` (context, typically RAG `Document` items), and `responseContent` (the response string). `EvaluationResponse` provides `isPass()`, `getScore()`, `getFeedback()`, and `getMetadata()`. We leverage this API to bring JSON contract results into the same evaluation system as relevancy and fact checking.

The following example uses Jackson to express the rules directly in Java. Its purpose is to demonstrate **a real evaluator that runs without calling an LLM judge**; when schemas grow larger or use many keywords, replace manual checks with a Draft 2020-12 compatible JSON Schema validator.

### 5.1. Java Code: `RagJsonContractEvaluator`

```java
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public final class RagJsonContractEvaluator implements Evaluator {

    private static final Set<String> FIELDS = Set.of(
            "caseId", "decision", "answer", "citations", "confidence");
    private static final Set<String> DECISIONS = Set.of(
            "SUPPORTED", "REFUTED", "INSUFFICIENT_EVIDENCE");
    private final String expectedCaseId;

    // Reject duplicate JSON keys and any trailing tokens after the first JSON value.
    private final ObjectMapper mapper = new ObjectMapper(
            JsonFactory.builder()
                    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
                    .build())
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    public RagJsonContractEvaluator(String expectedCaseId) {
        this.expectedCaseId = Objects.requireNonNull(expectedCaseId);
    }

    @Override
    public EvaluationResponse evaluate(EvaluationRequest request) {
        if (request == null || request.getResponseContent() == null
                || request.getResponseContent().isBlank()) {
            return fail("EMPTY_RESPONSE", "No content to evaluate.");
        }

        final JsonNode root;
        try {
            root = mapper.readTree(request.getResponseContent());
        }
        catch (JsonProcessingException ex) {
            return fail("INVALID_JSON",
                    "Invalid JSON syntax, duplicate keys, or trailing tokens.");
        }

        if (root == null || !root.isObject()) {
            return fail("NOT_OBJECT", "Exactly one JSON object is required.");
        }

        Set<String> names = new HashSet<>();
        root.fieldNames().forEachRemaining(names::add);
        if (!names.equals(FIELDS)) {
            return fail("INVALID_FIELDS",
                    "Missing required fields or unexpected fields present.");
        }

        JsonNode caseId = root.get("caseId");
        JsonNode decision = root.get("decision");
        JsonNode answer = root.get("answer");
        JsonNode citations = root.get("citations");
        JsonNode confidence = root.get("confidence");

        if (!caseId.isTextual() || !decision.isTextual()
                || !answer.isTextual() || !citations.isArray()
                || !confidence.isNumber()) {
            return fail("INVALID_TYPES", "One or more fields have invalid types.");
        }

        if (!caseId.asText().matches("CASE-[0-9]{4}")
                || !DECISIONS.contains(decision.asText())
                || answer.asText().isEmpty()
                || !Double.isFinite(confidence.asDouble())
                || confidence.asDouble() < 0.0
                || confidence.asDouble() > 1.0) {
            return fail("INVALID_VALUES", "Values violate contract rules.");
        }

        if (!caseId.asText().equals(expectedCaseId)) {
            return fail("CASE_MISMATCH",
                    "caseId does not match the system-supplied case ID.");
        }

        if (citations.size() > 8) {
            return fail("INVALID_CITATIONS", "Exceeded 8 citations.");
        }

        Set<String> cited = new HashSet<>();
        for (JsonNode citation : citations) {
            if (!citation.isTextual()
                    || !citation.asText().matches("[A-Za-z0-9_.:-]+")
                    || !cited.add(citation.asText())) {
                return fail("INVALID_CITATIONS",
                        "Citation has invalid type, invalid ID format, or is duplicated.");
            }
        }

        boolean insufficient = "INSUFFICIENT_EVIDENCE"
                .equals(decision.asText());
        if ((insufficient && !cited.isEmpty())
                || (!insufficient && cited.isEmpty())) {
            return fail("CROSS_FIELD_RULE",
                    "Citation count does not match decision.");
        }

        List<Document> documents = request.getDataList();
        Set<String> allowedIds = documents == null
                ? Set.of()
                : documents.stream()
                        .map(Document::getId)
                        .collect(Collectors.toSet());

        if (!allowedIds.containsAll(cited)) {
            return fail("UNKNOWN_SOURCE",
                    "Citations include IDs not in the retrieved RAG sources.");
        }

        return new EvaluationResponse(
                true, 1.0f, "Passes JSON contract and reference source IDs.",
                Map.of("criterion", "rag_json_contract",
                        "reasonCode", "OK",
                        "caseId", expectedCaseId));
    }

    private EvaluationResponse fail(String code, String message) {
        return new EvaluationResponse(
                false, 0.0f, message,
                Map.of("criterion", "rag_json_contract",
                        "reasonCode", code,
                        "caseId", expectedCaseId));
    }
}
```

The code assumes `expectedCaseId` comes from the system/test harness and `dataList` contains **the exact documents supplied to the model** for that generation call. `getDataList()` is not a tool-call history and should not contain the entire knowledge base just to "increase pass rate."

**What the code actually verifies:** syntax, root type, field set, data types, enum, numeric range, conditional rule, case ID, and citation ID validity. **What it does not verify:** whether response content is supported by evidence, relevancy to the question, whether documents are still effective, or whether the user is permitted to read them. Those must be checked in separate steps.

### 5.2. Using an Actual JSON Schema Validator

The Java code above duplicates part of the JSON Schema rules using manual conditionals so learners can clearly see the logic flow. An application managing many schemas should:

1. Store schemas by `schemaVersion` in source/test resources.
2. Parse JSON in strict mode before mapping to DTOs.
3. Run a validator compatible with the draft declared in `$schema`.
4. Normalize validation errors into `reasonCode` and field paths (e.g., `/citations/1`, `/confidence`).
5. After schema validation PASSES, run rules that static schemas cannot express: matching `caseId`, citation IDs belonging to retrieved sources, and values matching business snapshots.

Do not try to express every dynamic rule in JSON Schema. Checking "whether citations belong to this turn's `Set<String> allowedIds`" is a runtime data rule; Java or an extension validator expresses it more cleanly. You can use Jakarta Bean Validation after deserializing a DTO, but pay close attention to extra fields, type coercion, duplicate keys, and parser strictness.

## 6. Running the Evaluator and JUnit Testing Examples

### 6.1. A Single Evaluation Run with RAG Documents

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

Document refundPolicy = Document.builder()
        .id("refund-policy-v3")
        .text("Policy: process refund requests within 7 business days.")
        .build();

String output = """
        {
          "caseId": "CASE-0007",
          "decision": "SUPPORTED",
          "answer": "Refunds within 7 business days.",
          "citations": ["refund-policy-v3"],
          "confidence": 0.88
        }
        """;

var evaluationRequest = new EvaluationRequest(
        "How long does it take to process a refund?",
        List.of(refundPolicy),
        output
);

EvaluationResponse result =
        new RagJsonContractEvaluator("CASE-0007").evaluate(evaluationRequest);

System.out.println(result.isPass());                  // true
System.out.println(result.getMetadata().get("reasonCode")); // OK
```

`EvaluationRequest` can be constructed in an integration test after calling `ChatClient`. If using a RAG advisor, extract the actual retrieved documents from the context/metadata returned by the advisor (depending on your integration and Spring AI version) instead of reconstructing a separate document set after the response has been generated.

### 6.2. Testing Failure Branches with JUnit 5

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;

class RagJsonContractEvaluatorTest {

    private final Document policy = Document.builder()
            .id("refund-policy-v3")
            .text("Refund timeframe: 7 business days.")
            .build();

    private final RagJsonContractEvaluator evaluator =
            new RagJsonContractEvaluator("CASE-0007");

    @Test
    void acceptsValidJsonAndCitation() {
        String json = """
                {"caseId":"CASE-0007","decision":"SUPPORTED",
                 "answer":"7 business days.",
                 "citations":["refund-policy-v3"],"confidence":0.8}
                """;
        var result = evaluator.evaluate(new EvaluationRequest(
                "How long for a refund?", List.of(policy), json));

        assertTrue(result.isPass(), result.getFeedback());
        assertEquals("OK", result.getMetadata().get("reasonCode"));
    }

    @Test
    void rejectsUnknownCitationEvenWhenSchemaIsValid() {
        String json = """
                {"caseId":"CASE-0007","decision":"SUPPORTED",
                 "answer":"7 business days.",
                 "citations":["invented-doc"],"confidence":0.8}
                """;
        var result = evaluator.evaluate(new EvaluationRequest(
                "How long for a refund?", List.of(policy), json));

        assertFalse(result.isPass());
        assertEquals("UNKNOWN_SOURCE",
                result.getMetadata().get("reasonCode"));
    }

    @Test
    void rejectsDuplicateField() {
        String json = """
                {"caseId":"CASE-0007","caseId":"CASE-0008",
                 "decision":"INSUFFICIENT_EVIDENCE",
                 "answer":"Insufficient data.",
                 "citations":[],"confidence":0.0}
                """;
        var result = evaluator.evaluate(new EvaluationRequest(
                "How long for a refund?", List.of(), json));

        assertFalse(result.isPass());
        assertEquals("INVALID_JSON",
                result.getMetadata().get("reasonCode"));
    }
}
```

Beyond these three cases, a solid test suite must cover boundary values: `confidence = 0`, `confidence = 1`, negative numbers, numbers above 1, strings instead of numbers, empty arrays in both decision branches, oversized arrays, duplicate citations, missing fields, null fields, extra fields, JSON with trailing tokens after the object, and unparseable payloads.

**You do not need to call a real model in unit tests for the evaluator.** Using simulated JSON cases keeps tests fast and deterministic. To test the end-to-end AI system, a separate integration/evaluation suite should execute the real prompt/model/RAG flow and pass actual outputs through the same evaluator.

## 7. Building Datasets to Detect Version Regressions

When evaluating prompt A vs. prompt B, maintain a dataset containing cases where the system is likely to fail. An illustrative dataset file:

```yaml
datasetVersion: rag-json-contract-v1
schemaVersion: rag-evaluation-v1
cases:
  - caseId: CASE-0007
    query: "How long does it take to process a refund?"
    retrievedDocumentIds: [refund-policy-v3]
    generatedAnswer: |
      {"caseId":"CASE-0007","decision":"SUPPORTED",
       "answer":"7 business days.",
       "citations":["refund-policy-v3"],"confidence":0.88}
    expectedPass: true
    expectedReasonCode: OK
    tags: [json, rag, valid]

  - caseId: CASE-0008
    query: "Is the warranty policy active yet?"
    retrievedDocumentIds: []
    generatedAnswer: |
      {"caseId":"CASE-0008","decision":"INSUFFICIENT_EVIDENCE",
       "answer":"Insufficient information.",
       "citations":[],"confidence":0.2}
    expectedPass: true
    expectedReasonCode: OK
    tags: [json, abstention, empty-context]

  - caseId: CASE-0009
    query: "Refund policy?"
    retrievedDocumentIds: [refund-policy-v3]
    generatedAnswer: |
      {"caseId":"CASE-0009","decision":"SUPPORTED",
       "answer":"7 business days.",
       "citations":["nonexistent-source"],"confidence":0.88}
    expectedPass: false
    expectedReasonCode: UNKNOWN_SOURCE
    tags: [json, fabricated-citation]

  - caseId: CASE-0010
    query: "Refund policy?"
    retrievedDocumentIds: [refund-policy-v3]
    generatedAnswer: |
      {"caseId":"CASE-0010","decision":"SUPPORTED",
       "answer":"7 business days.",
       "citations":[],"confidence":0.88}
    expectedPass: false
    expectedReasonCode: CROSS_FIELD_RULE
    tags: [json, missing-citation]
```

This is a sample data format defined for this lesson, **not** an official Spring AI dataset format. You can use `expectedPass` and `expectedReasonCode` to test the evaluator itself; for application testing, `generatedAnswer` should be replaced by actual outputs collected from the corresponding model run.

### 7.1. Required Fields When Comparing Versions

| Report Field | Purpose |
|---|---|
| `caseId` and `datasetVersion` | Compare the exact same set of cases |
| `schemaVersion` / `criterionVersion` | Track whether evaluation rules changed |
| `promptVersion` | Detect formatting-instruction changes |
| `model` / model version | Isolate model impact |
| `pipelineVersion` | Track changes in retrieval, parser, tools, or advisors |
| `retrievedDocumentIds` | Verify the actual context supplied to the model |
| `pass`, `reasonCode`, `feedback` | Aggregate failures by root cause |
| `traceId` | Trace failures across model/RAG/tool execution |

When `schemaVersion` changes, a different PASS rate does not necessarily prove model quality changed. For instance, adding `additionalProperties: false` turns many previously passing cases into FAIL; the measuring stick simply became stricter. Keep schemas fixed during A/B comparisons, or re-score both versions under the same updated rules.

## 8. Validating Formatted Outputs in the Spring AI Flow

A sound evaluation workflow:

```mermaid
flowchart TD
    A["Dataset: query + caseId + expectations"] --> B["Prompt / ChatClient / RAG"]
    B --> C["Raw model response"]
    C --> D{"Strict JSON parse?"}
    D -->|No| E["FAIL INVALID_JSON"]
    D -->|Yes| F{"Schema + required + enum + conditional?"}
    F -->|No| G["FAIL structure/value code"]
    F -->|Yes| H{"caseId + citation IDs match sources?"}
    H -->|No| I["FAIL data/source code"]
    H -->|Yes| J["PASS JSON contract"]
    J --> K["Relevancy / Fact checking / Tool evaluation"]
    E --> L["Version report + trace"]
    G --> L
    I --> L
    K --> L
```

At the generation layer, you can instruct the model to return JSON or use the model/provider's **structured output** capabilities when supported. That improves valid-output rates, but does not replace application-side validation. Models can produce schema-valid JSON with inaccurate data, and provider-supported structured output formats can differ across models.

**Where to place checks:**

1. **Before sending the request:** validate user input and access permissions; generate a trusted `caseId`.
2. **When calling the model:** provide clear instructions/schema and handle refusals, timeouts, or truncated outputs.
3. **Immediately after receiving the raw response:** parse strictly and validate schema before using data for decisions or tool calls.
4. **Before executing side effects:** verify parameters against permissions and business data; never rely solely on a post-hoc `isPass()` result as a security boundary.
5. **In offline/CI tests:** run the same dataset, aggregate by prompt/model/pipeline version, and ensure mandatory cases do not regress.

If the framework returns a DTO directly via structured output mechanisms, decide clearly whether you want to evaluate the **raw JSON** or the **mapped DTO**. Checking raw JSON catches type coercion, extra fields, and duplicate keys; checking DTOs catches business data mismatches after mapping. Evaluating only the DTO can miss bugs introduced during conversion.

## 9. Key Boundaries: JSON Contracts, RAG, and Tool Calling

### 9.1. When Responses Involve RAG

JSON containing `citations: ["refund-policy-v3"]` only proves the model knows how to write that ID. To verify whether the response is grounded, you need:

- **Citation membership:** IDs appear in the `Document` list passed into the prompt for that exact turn, as checked by the Java evaluator.
- **Retrieval quality:** are retrieved sources actually relevant? Were essential documents missed? Measure retrieval recall/precision on a dataset with ground-truth source labels.
- **Fact checking:** are claims supported by the sources? Use `FactCheckingEvaluator` or a calibrated semantic evaluator.
- **Data freshness:** are policies/documents still valid? Requires metadata or time-aware authoritative sources.

Never call an evaluator that checks field structure a "factual correctness evaluator." RAG quality is multi-dimensional; combine results only when you understand what each dimension measures.

### 9.2. When JSON Serves as Tool Arguments

Suppose the model proposes:

```json
{
  "tool": "cancelOrder",
  "arguments": {
    "orderId": "ORD-2042"
  }
}
```

This JSON may satisfy the tool-call schema yet still **must not execute** if the user only asked for order status. A format validator can reject missing `orderId`, tools outside an allowlist, or wrong argument types; permission and confirmation checks must rely on system-authenticated user state rather than a `confirmed` field generated by the model.

To evaluate tool flows, record a **tool execution record** from the runtime or fixture: tool name, arguments, authorization, confirmation, outcome, and side effects. `EvaluationRequest` only contains the question, context, and response; it does not automatically carry tool-call history. Thus, JSON output checks and tool-flow checks are **two separate steps**.

## 10. Tracking JSON Failures with Metrics and Traces

A single evaluation shows whether one case PASSED or FAILED; observability reveals **why failure rates shifted** when changing prompts, models, retrievers, or pipelines.

| Degradation Signal | Metric / Log to Inspect | Investigation Approach |
|---|---|---|
| `INVALID_JSON` rises | Parse failure rate, finish reason, output tokens | Truncated output, model adding Markdown/prose, unclear format prompt |
| `INVALID_FIELDS` rises | Rule code, `schemaVersion`, `promptVersion` | New prompt omits a field, schema changed, model invents disallowed fields |
| `INVALID_TYPES` rises | Rule code, raw output shape | Model emits numbers as strings, parser coerces differently across environments |
| `INVALID_VALUES` rises | Enum/confidence distribution, model | Enum missing examples, model renames status values |
| `CROSS_FIELD_RULE` rises | Decision + citation count per case | Prompt lacks explanation of cross-field relationships |
| `UNKNOWN_SOURCE` rises | Retrieved document IDs, RAG traces, metadata | Fabricated citations, inconsistent chunk IDs, retrieval changes |
| `fact_check_pass` drops while JSON pass stays stable | Fact checking + retrieval traces | Content unsupported by sources even though schema is valid |
| p95 latency or cost rises | `ChatModel` spans, token usage, tool spans | Long context, excessive retries, expensive judge/model added |

Spring AI supports Micrometer integration to observe `ChatClient`/`ChatModel` calls, advisors, vector stores, and tools. In evaluation reports, correlate `reasonCode` with `traceId` and component versions. However, **writing an `Evaluator` does not automatically generate business dashboards**: the application or test harness must collect and aggregate results.

A sample evaluation result record:

```json
{
  "caseId": "CASE-0007",
  "datasetVersion": "rag-json-contract-v1",
  "schemaVersion": "rag-evaluation-v1",
  "criterionId": "rag_json_contract",
  "promptVersion": "prompt-v5",
  "modelVersion": "model-b",
  "pipelineVersion": "rag-v4",
  "result": "FAIL",
  "reasonCode": "UNKNOWN_SOURCE",
  "latencyMs": 1340,
  "traceId": "example-trace-id"
}
```

Values here are illustrative, not real production telemetry. On cardinality-limited metrics, include only low-cardinality tags such as `criterionId`, `reasonCode`, and version labels; store per-case details in an access-controlled store. Never place PII, raw prompts, outputs, or sensitive documents into metric tags.

### 10.1. Setting Release Gates

On a fixed dataset, an illustrative policy can look like:

| Criterion | Example Threshold | Meaning |
|---|---|---|
| Valid JSON parse rate | ≥ 99.5% | Minimize formatting failures causing outages |
| Schema pass rate | ≥ 99% | Stable structural contract |
| Tool permission violations | 0 | Mandatory gate |
| Valid citation IDs | ≥ 99% | No fabricated sources per contract |
| Fact checking | Per product requirements | Independent content quality check |
| Evaluation coverage | 100% of required cases scored or marked ERROR | Do not ignore test-system failures |
| p95 latency and cost | Per actual SLA/budget | Do not improve formatting at unacceptable cost |

These thresholds illustrate how to define release gates; they are not Spring AI standards. For high-risk groups (such as mutating financial records or calling side-effecting tools), enforce **zero violations** rather than hiding failures inside an overall average.

### 10.2. Distinguishing FAIL from ERROR

A response missing `decision` is a **FAIL** because the evaluator ran and found a violation. If the test harness cannot load source documents, loses metadata, or the validator hits an infrastructure fault, that is an **ERROR**: conditions are insufficient to judge quality.

Basic `EvaluationResponse` tracks pass/fail; the orchestration layer should explicitly manage `ERROR`, bounded retries, or flagging cases for investigation. Never turn execution errors into PASS, and never silently drop them from the denominator without reporting evaluation coverage.

## 11. Common JSON Evaluator Design Mistakes

1. **Believing "JSON mode" guarantees accurate data.** JSON/structured-output mode reduces syntax errors but does not prove business accuracy.
2. **Calling `ObjectMapper.readTree()` alone and marking PASS.** Successful parsing does not prove required fields, valid enums, or root object type.
3. **Ignoring duplicate JSON keys.** Some parsers silently take the last value, creating inconsistencies across services; decide a policy and configure the parser accordingly.
4. **Unintentionally allowing extra fields.** Can leak data or break consumers; consider `additionalProperties: false`.
5. **Confusing `required` with non-null.** A present field with `null` can still violate type rules.
6. **Coercing `"0.88"` to `0.88` before scoring.** If the goal is validating raw JSON, coercion hides formatting errors.
7. **Skipping cross-field checks.** Individually type-valid fields can still form contradictory states.
8. **Failing to separate valid citation IDs from grounded content.** Real citations can still be attached to false claims.
9. **Using the same yardstick when schemas change silently.** Version schemas/rubrics and re-score baselines whenever criteria change.
10. **Not recording detailed reason codes.** Measuring only pass rate will not tell you whether to fix the prompt, parser, retriever, or tools.

## 12. Hands-On Exercise

**Scenario:** A Spring AI customer-support assistant classifies warranty requests. It must return JSON:

```json
{
  "ticketId": "TCK-2026-0042",
  "category": "WARRANTY",
  "priority": "HIGH",
  "needsHumanReview": true,
  "references": ["warranty-policy-v2"]
}
```

Define the contract: `ticketId` follows `TCK-YYYY-NNNN`; `category` is `WARRANTY`, `REFUND`, or `SHIPPING`; `priority` is `LOW`, `MEDIUM`, or `HIGH`; `needsHumanReview` is boolean; `references` is an array of unique strings with at most 5 sources; no extra fields.

**Requirements:**

1. Write the JSON Schema and list PASS/FAIL conditions.
2. Add a conditional rule: if `priority = HIGH`, then `needsHumanReview = true`. Use `if`/`then` or Java rules.
3. Create 10 test cases covering missing fields, null, wrong type, invalid enum, extra field, duplicate array items, invalid JSON syntax, duplicate keys, and non-retrieved sources.
4. Design an evaluator using `EvaluationRequest` and a real set of `Document` items to validate `references`.
5. Sketch a report showing PASS rate by prompt/model version, `reasonCode` breakdown, p95 latency, and cost.

**Open question:** If the model outputs a valid `category = WARRANTY` while the actual ticket text is a refund request, should the schema evaluator PASS? State which additional criteria are needed to verify content-based classification.

## 13. Pre-Production Checklist

- [ ] JSON root type, required fields, optional fields, types, enums, and value bounds are explicitly defined.
- [ ] Policies are set for `null`, extra fields, duplicate keys, trailing tokens, and Markdown fences.
- [ ] Cross-field rules are expressed via schema or deterministic validation code.
- [ ] External reference data (case ID, citations, business values) comes from trusted sources.
- [ ] Evaluator emits clear `criterionId`, `reasonCode`, `feedback`, and PASS/FAIL outcomes.
- [ ] Dataset includes positive, negative, boundary, and adversarial cases targeting parser differences.
- [ ] `schemaVersion`, `datasetVersion`, `promptVersion`, `modelVersion`, and `pipelineVersion` are tracked.
- [ ] Separate handling exists for evaluator/infrastructure errors (`ERROR`).
- [ ] JSON contract checks are separated from fact checking, relevancy, retrieval, and tool permissions.
- [ ] Failure outcomes are combined with traces, latency, and cost before approving a new version.

## Summary

Validating JSON with deterministic rules is a foundational step whenever a Spring AI application outputs data for other systems to consume. Check in order—**syntax → schema → values/relationships → reference data**—emit specific error codes, and maintain repeatable test suites. This catches regressions quickly at low cost, though valid JSON still requires complementary relevancy, fact checking, retrieval, and tool-flow evaluations aligned with your application's goals.

## References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, and built-in evaluators.
- [Spring AI API — EvaluationRequest](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html): constructor signatures and getters.
- [Spring AI API — EvaluationResponse](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationResponse.html): `isPass()`, `getScore()`, `getFeedback()`, `getMetadata()`.
- [JSON Schema — Objects](https://json-schema.org/understanding-json-schema/reference/object): `properties`, `required`, and `additionalProperties`.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12/json-schema-core): keyword semantics, schema composition, and conditionals.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): metrics and traces for Spring AI components.
- [Jackson Databind](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/): JSON parser and tree model in Java.
