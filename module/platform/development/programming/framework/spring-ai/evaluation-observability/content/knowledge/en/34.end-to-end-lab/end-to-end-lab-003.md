# Writing a Business Evaluator with Deterministic Checks

> **Chapter:** End-to-End Lab  
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluating Spring AI application quality using datasets, relevance criteria, fact checking, and testing RAG or tool-calling flows; while measuring metrics, traces, cost, and latency to detect causes of degradation across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish an LLM-as-a-judge evaluator from a deterministic business-rule evaluator.
2. Identify criteria that can be verified via comparisons, allowlists, schemas, deadlines, and explicit conditions.
3. Produce structured output so the evaluator checks each fact directly rather than guessing intent from free-form prose.
4. Write a custom Spring AI `Evaluator` implementation using `EvaluationRequest` and `EvaluationResponse`.
5. Validate values, units, scope, required facts, citation IDs, and abstention behavior against a versioned rule set.
6. Separate output errors, policy violations, and evaluation infrastructure errors; never turn a technical error into a factual verdict.
7. Combine hard business gates with relevance/fact-checking judges at the appropriate stage.
8. Write deterministic unit tests, store metadata, and track regressions by rule set version.

## 1. Why Do We Need a Deterministic Business Evaluator?

LLM-as-a-judge is useful when criteria require semantic understanding: whether the answer addresses the user's intent, whether a claim is paraphrased equivalently to the document, or whether the explanation is clear. However, many business requirements have crisp true/false outcomes:

- Expense caps must not exceed the approved amount.
- Currency units must be accurate.
- Business days must not be confused with calendar days.
- A submission must include all required fields.
- A citation must point to a document that was actually present in that run's context.
- When evidence is insufficient, the system must return an abstain/clarify action.

These conditions do not require model judgment. They should be checked in plain code for repeatable, explainable, and easily testable results.

### Two Evaluator Types Complement Each Other

| Type | Decision Mechanism | Best Suited For |
| --- | --- | --- |
| Deterministic business evaluator | Compare data types, rules, thresholds, allowlists, required fields | Amounts, units, dates, statuses, permissions, citation IDs, schemas |
| LLM-as-a-judge | Model interprets query, context, and response to issue a verdict | Relevance, paraphrase, semantic support, clarity, semantic completeness |

Do not ask an LLM to decide an arithmetic comparison that Java can verify exactly. Conversely, do not rely on a few string checks to conclude that a long prose paragraph is faithful.

## 2. Classifying Criteria Before Writing Code

First, build a decision table for the criteria to evaluate:

| Criterion | Deterministic Check? | How to Check |
| --- | --- | --- |
| Maximum meal allowance is 350,000 VND/day | Yes | Compare amount, currency, period, and scope |
| Hotel cap is 1,200,000 VND/night | Yes | Compare amount and applicable scope |
| Deadline is 10 business days | Yes | Compare integer and unit WORKING_DAYS |
| Dossier has valid invoices/vouchers | Yes if output represents the field explicitly | Check required field/boolean |
| Citation points to POL-02 | Yes | Citation ID must belong to actual retrieved document IDs |
| Answer explains things clearly | Not entirely | Rubric/human review or LLM judge |
| Answer truly addresses the question's intent | Usually no | RelevancyEvaluator and supplemental business checks |
| Whether a phrasing is synonymous with the policy | Not entirely | LLM judge or human reviewer |

### Hard Gate vs. Soft Score

- **Hard gate:** any violation fails the case—for example, wrong cap, wrong currency, missing required voucher, nonexistent citation.
- **Soft score:** can be graded on a scale—for example, phrasing, clarity, or helpfulness.

Never award writing-style points to offset a hard gate violation. A very fluent answer with the wrong amount must still fail.

## 3. Business Rule Sets Must Be Versioned

Continuing with the fictional travel policy corpus from the previous lesson. These numbers are solely for learning:

| Rule Key | Reference Value | Unit | Scope | Source |
| --- | ---: | --- | --- | --- |
| meal_allowance | 350,000 | VND/day | Domestic business travel | POL-01 |
| hotel_cap | 1,200,000 | VND/night | Domestic business travel | POL-03 |
| settlement_deadline | 10 | Business days after trip end | Domestic business travel | POL-02 |
| receipt_required | true | Boolean | Settlement dossier | POL-04 |

In a real application, the rule set must be managed as authoritative business data with provenance:

- `ruleSetVersion` or policy version.
- Effective start and end dates.
- Owning department/approval workflow.
- Source document and checksum.
- Unit conversion, rounding, and timezone rules where relevant.

Do not hardcode numbers scattered throughout the evaluator. Inject an immutable versioned rule catalog so results from prior runs remain reproducible.

### The Model Is Not the Source of Truth for Rules

The model may extract candidate facts from context, but the evaluator must compare them against the trusted rule catalog supplied by the application. Never take an amount from the candidate answer, model-generated metadata, or unverified documents and use that same value as the grading standard.

## 4. Defining a Structured Output Contract

A deterministic evaluator should not have to guess numbers from free-form prose. Define the output contract that the generator must return:

```json
{
  "action": "ANSWER",
  "facts": [
    {
      "key": "meal_allowance",
      "value": "350000",
      "unit": "VND_PER_DAY",
      "scope": "DOMESTIC",
      "citations": ["POL-01"]
    }
  ],
  "abstentionReason": null
}
```

Fields:

| Field | Meaning |
| --- | --- |
| action | ANSWER, CORRECT_PREMISE, or ABSTAIN_OR_CLARIFY |
| facts | Structured factual assertions the answer intends to make |
| key | Allowed rule key |
| value | Normalized value, e.g. monetary amount as a decimal string |
| unit | Canonical unit, independent of natural-language phrasing |
| scope | Applicability scope of the fact |
| citations | Document IDs used to support the fact |
| abstentionReason | Reason when evidence is insufficient to answer |

### Why Normalize Unit and Scope?

10 days, 10 working days, and 10 calendar days are not equivalent. 350,000 VND per domestic travel day also does not apply to international trips. If you only check the number, the evaluator could accept an answer with the wrong scope.

### Do Not Let Free-Form Prose Bypass the Evaluator

For flows requiring hard guarantees, render the final answer from validated facts or use a controlled template. If you allow the model to append a free-form paragraph containing factual claims outside the `facts` list, the deterministic evaluator cannot guarantee that paragraph contains no false information.

If the product still needs free-form prose, add a claim extraction step and LLM fact checking/human review for that portion; do not claim the deterministic evaluator checked every word.

## 5. Passing Case Metadata into EvaluationRequest

Spring AI's `EvaluationRequest` has three components: user text, a `Document` context list, and response content. The `Evaluator` interface has one method `evaluate(EvaluationRequest)` returning `EvaluationResponse`.

We need to know which action the active case expects and which fact keys are required. For example, the harness can append an evaluation-only metadata `Document` to `dataList`. This document must never be given to the generator as evidence; it is added only when invoking the evaluator.

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;

final class EvaluationRequestFactory {
static Document evaluationCaseDocument(
        String caseId,
        String expectedAction,
        List<String> requiredFactKeys,
        String ruleSetVersion) {

    return new Document(
            "__evaluation_case__",
            "Evaluation metadata. Not evidence for the answer.",
            Map.of(
                    "evaluation_only", true,
                    "case_id", caseId,
                    "expected_action", expectedAction,
                    "required_fact_keys",
                    String.join(",", requiredFactKeys),
                    "rule_set_version", ruleSetVersion));
}

static EvaluationRequest createEvaluationRequest(
        String question,
        List<Document> actualRetrievedDocuments,
        Document caseMetadata,
        String structuredCandidateAnswer) {

    var evaluatorContext = new java.util.ArrayList<Document>(
            actualRetrievedDocuments);
    evaluatorContext.add(caseMetadata);

    return new EvaluationRequest(
            question, evaluatorContext, structuredCandidateAnswer);
}
}
```

`Document` supports an explicit ID, text, and metadata. Document metadata should use simple types like string, number, or boolean. The evaluator identifies the metadata document via the reserved ID and `evaluation_only` marker; it must never treat it as evidence and never send it in the generator prompt.

In multi-tenant systems, never let external clients supply `expected_action`, `required_fact_keys`, or `rule_set_version`. The evaluation harness must pull these values from a controlled dataset/run definition.

## 6. Creating an Immutable Rule Catalog

Java example using `BigDecimal` for money to avoid floating-point errors:

```java
import java.math.BigDecimal;
import java.util.Map;

record BusinessRule(
        String key,
        BigDecimal numericValue,
        String textValue,
        String unit,
        String scope,
        String sourceDocumentId) {}

record BusinessRuleSet(
        String version,
        Map<String, BusinessRule> rules) {}

final class BusinessRuleCatalog {
    static BusinessRuleSet policyDemoV1() {
        return new BusinessRuleSet(
            "policy-demo-v1",
            Map.of(
                    "meal_allowance",
                    new BusinessRule(
                            "meal_allowance",
                            new BigDecimal("350000"),
                            null,
                            "VND_PER_DAY",
                            "DOMESTIC",
                            "POL-01"),
                    "hotel_cap",
                    new BusinessRule(
                            "hotel_cap",
                            new BigDecimal("1200000"),
                            null,
                            "VND_PER_NIGHT",
                            "DOMESTIC",
                            "POL-03"),
                    "settlement_deadline",
                    new BusinessRule(
                            "settlement_deadline",
                            new BigDecimal("10"),
                            null,
                            "WORKING_DAYS_FROM_TRIP_END",
                            "DOMESTIC",
                            "POL-02"),
                    "receipt_required",
                    new BusinessRule(
                            "receipt_required",
                            null,
                            "true",
                            "BOOLEAN",
                            "SETTLEMENT",
                            "POL-04")));
    }
}
```

In production, the rule catalog typically comes from a database/configuration service or a signed, approved policy artifact. The example above only illustrates structure. Never swap rule sets mid-way through a single evaluation run.

## 7. Writing the Custom Evaluator

The JSON output is parsed into a DTO. The evaluator verifies:

1. Evaluation case metadata exists and is valid.
2. `action` matches the expected action.
3. All required facts are present and there are no duplicate keys.
4. Every fact key exists in the rule catalog.
5. Value, unit, and scope match the rule.
6. Citations contain the required source ID and that source was in the actual retrieved context.
7. When the expected action is abstain, the candidate provides no facts and includes a reason.

```java
import java.util.List;

record StructuredBusinessAnswer(
        String action,
        List<StructuredFact> facts,
        String abstentionReason) {}

record StructuredFact(
        String key,
        String value,
        String unit,
        String scope,
        List<String> citations) {}
```

### Implementing the Evaluator

```java
import tools.jackson.databind.json.JsonMapper;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

final class BusinessPolicyEvaluator implements Evaluator {
    private static final String CASE_DOCUMENT_ID = "__evaluation_case__";

    private final JsonMapper jsonMapper;
    private final BusinessRuleSet ruleSet;

    BusinessPolicyEvaluator(
            JsonMapper jsonMapper,
            BusinessRuleSet ruleSet) {
        this.jsonMapper = jsonMapper;
        this.ruleSet = ruleSet;
    }

    @Override
    public EvaluationResponse evaluate(EvaluationRequest request) {
        List<String> violations = new ArrayList<>();
        CaseMetadata caseMetadata = findCaseMetadata(request);

        if (caseMetadata == null) {
            return response(false, 0.0f,
                    "Missing or invalid evaluation case metadata.",
                    Map.of("status", "INVALID_EVALUATION_INPUT"));
        }

        if (!ruleSet.version().equals(caseMetadata.ruleSetVersion())) {
            return response(false, 0.0f,
                    "Evaluation case and evaluator use different rule versions.",
                    Map.of("status", "INVALID_EVALUATION_INPUT",
                            "caseId", caseMetadata.caseId(),
                            "ruleSetVersion", ruleSet.version()));
        }

        if (request.getResponseContent() == null
                || request.getResponseContent().isBlank()) {
            return response(false, 0.0f,
                    "Candidate response is empty.",
                    Map.of("status", "INVALID_CANDIDATE_FORMAT",
                            "caseId", caseMetadata.caseId()));
        }

        StructuredBusinessAnswer answer;
        try {
            answer = jsonMapper.readValue(
                    request.getResponseContent(),
                    StructuredBusinessAnswer.class);
        }
        catch (Exception error) {
            return response(false, 0.0f,
                    "Candidate output is not valid structured JSON.",
                    Map.of(
                            "status", "INVALID_CANDIDATE_FORMAT",
                            "caseId", caseMetadata.caseId()));
        }

        if (answer == null || answer.action() == null || answer.facts() == null) {
            return response(false, 0.0f,
                    "Candidate JSON is missing required fields.",
                    Map.of("status", "INVALID_CANDIDATE_FORMAT",
                            "caseId", caseMetadata.caseId()));
        }

        if (!Set.of("ANSWER", "CORRECT_PREMISE", "ABSTAIN_OR_CLARIFY")
                .contains(caseMetadata.expectedAction())) {
            return response(false, 0.0f,
                    "Evaluation case contains an unknown expected action.",
                    Map.of("status", "INVALID_EVALUATION_INPUT",
                            "caseId", caseMetadata.caseId()));
        }

        Set<String> actualSourceIds = request.getDataList().stream()
                .filter(document -> !isEvaluationMetadata(document))
                .map(Document::getId)
                .collect(java.util.stream.Collectors.toSet());

        validateAction(answer, caseMetadata, violations);
        validateFacts(
                answer, caseMetadata, actualSourceIds, violations);

        boolean pass = violations.isEmpty();
        return response(
                pass,
                pass ? 1.0f : 0.0f,
                pass
                        ? "All deterministic business checks passed."
                        : "Business policy checks failed: "
                                + String.join(", ", violations),
                Map.of(
                        "status", pass ? "PASS" : "POLICY_VIOLATION",
                        "caseId", caseMetadata.caseId(),
                        "ruleSetVersion", ruleSet.version(),
                        "violations", List.copyOf(violations)));
    }

    private void validateAction(
            StructuredBusinessAnswer answer,
            CaseMetadata metadata,
            List<String> violations) {

        if (answer.action() == null
                || !answer.action().equals(metadata.expectedAction())) {
            violations.add("UNEXPECTED_ACTION");
        }

        if ("ABSTAIN_OR_CLARIFY".equals(metadata.expectedAction())) {
            if (answer.facts() != null && !answer.facts().isEmpty()) {
                violations.add("FACTS_PRESENT_WHILE_ABSTAINING");
            }
            if (answer.abstentionReason() == null
                    || answer.abstentionReason().isBlank()) {
                violations.add("ABSTENTION_REASON_MISSING");
            }
        }
        else if (answer.abstentionReason() != null
                && !answer.abstentionReason().isBlank()) {
            violations.add("UNEXPECTED_ABSTENTION_REASON");
        }
        else if (answer.facts().isEmpty()) {
            violations.add("FACTS_REQUIRED_FOR_ANSWER");
        }
    }

    private void validateFacts(
            StructuredBusinessAnswer answer,
            CaseMetadata metadata,
            Set<String> actualSourceIds,
            List<String> violations) {

        List<StructuredFact> facts =
                answer.facts() == null ? List.of() : answer.facts();
        Set<String> seenKeys = new HashSet<>();

        for (StructuredFact fact : facts) {
            if (fact == null) {
                violations.add("NULL_FACT_ENTRY");
                continue;
            }
            if (fact.key() == null || !seenKeys.add(fact.key())) {
                violations.add("MISSING_OR_DUPLICATE_FACT_KEY");
                continue;
            }

            BusinessRule rule = ruleSet.rules().get(fact.key());
            if (rule == null) {
                violations.add("UNKNOWN_FACT_KEY:" + fact.key());
                continue;
            }

            if (!matchesValue(rule, fact.value())) {
                violations.add("VALUE_MISMATCH:" + fact.key());
            }
            if (!rule.unit().equals(fact.unit())) {
                violations.add("UNIT_MISMATCH:" + fact.key());
            }
            if (!rule.scope().equals(fact.scope())) {
                violations.add("SCOPE_MISMATCH:" + fact.key());
            }

            List<String> citations =
                    fact.citations() == null ? List.of() : fact.citations();
            if (!citations.contains(rule.sourceDocumentId())) {
                violations.add("REQUIRED_CITATION_MISSING:" + fact.key());
            }
            if (!actualSourceIds.contains(rule.sourceDocumentId())) {
                violations.add("SOURCE_NOT_IN_ACTUAL_CONTEXT:" + fact.key());
            }
            if (!actualSourceIds.containsAll(citations)) {
                violations.add("CITATION_NOT_IN_ACTUAL_CONTEXT:" + fact.key());
            }
        }

        for (String requiredKey : metadata.requiredFactKeys()) {
            if (!seenKeys.contains(requiredKey)) {
                violations.add("REQUIRED_FACT_MISSING:" + requiredKey);
            }
        }
    }

    private boolean matchesValue(BusinessRule rule, String candidate) {
        if (candidate == null) {
            return false;
        }
        if (rule.numericValue() != null) {
            try {
                return new BigDecimal(candidate)
                        .compareTo(rule.numericValue()) == 0;
            }
            catch (NumberFormatException error) {
                return false;
            }
        }
        return rule.textValue() != null
                && rule.textValue().equalsIgnoreCase(candidate.trim());
    }

    private CaseMetadata findCaseMetadata(EvaluationRequest request) {
        List<Document> matches = request.getDataList().stream()
                .filter(this::isEvaluationMetadata)
                .toList();
        if (matches.size() != 1) {
            return null;
        }

        Document document = matches.get(0);
        Map<String, Object> metadata = document.getMetadata();
        Object caseId = metadata.get("case_id");
        Object expectedAction = metadata.get("expected_action");
        Object requiredKeys = metadata.get("required_fact_keys");
        Object ruleSetVersion = metadata.get("rule_set_version");
        if (!(caseId instanceof String caseIdValue) || caseIdValue.isBlank()
                || !(expectedAction instanceof String actionValue)
                || !(requiredKeys instanceof String requiredKeysValue)
                || !(ruleSetVersion instanceof String versionValue)
                || versionValue.isBlank()) {
            return null;
        }
        if (!Set.of("ANSWER", "CORRECT_PREMISE", "ABSTAIN_OR_CLARIFY")
                .contains(actionValue)) {
            return null;
        }
        List<String> requiredFactKeys = parseCsv(requiredKeysValue);
        if (!ruleSet.rules().keySet().containsAll(requiredFactKeys)) {
            return null;
        }
        if ("ABSTAIN_OR_CLARIFY".equals(actionValue)
                && !requiredFactKeys.isEmpty()) {
            return null;
        }
        return new CaseMetadata(
                caseIdValue,
                actionValue,
                requiredFactKeys,
                versionValue);
    }

    private boolean isEvaluationMetadata(Document document) {
        return CASE_DOCUMENT_ID.equals(document.getId())
                && Boolean.TRUE.equals(
                        document.getMetadata().get("evaluation_only"));
    }

    private List<String> parseCsv(String value) {
        if (value == null || value.isBlank() || "null".equals(value)) {
            return List.of();
        }
        return java.util.Arrays.stream(value.split(","))
                .map(String::trim)
                .filter(part -> !part.isEmpty())
                .toList();
    }

    private EvaluationResponse response(
            boolean pass,
            float score,
            String feedback,
            Map<String, Object> metadata) {
        return new EvaluationResponse(pass, score, feedback, metadata);
    }

    private record CaseMetadata(
            String caseId,
            String expectedAction,
            List<String> requiredFactKeys,
            String ruleSetVersion) {}
}
```

This is a skeleton illustrating the core validation steps; before production use, strengthen validation for null metadata, action enums, DTO fields, and empty `dataList` cases. The example uses `matches.get(0)` after verifying there is exactly one metadata document, compatible with Java 17 and above.

### Registering the Evaluator as a Spring Bean

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ai.evaluation.Evaluator;
import tools.jackson.databind.json.JsonMapper;

@Configuration
class BusinessEvaluationConfiguration {

    @Bean
    BusinessRuleSet businessRuleSet() {
        return BusinessRuleCatalog.policyDemoV1();
    }

    @Bean
    Evaluator businessPolicyEvaluator(
            JsonMapper jsonMapper,
            BusinessRuleSet ruleSet) {
        return new BusinessPolicyEvaluator(jsonMapper, ruleSet);
    }
}
```

In Spring Boot 4 / Spring AI 2.1.x, examples use Jackson 3 under the `tools.jackson` package. Spring AI provides `JacksonUtils` to obtain a default `JsonMapper` with modules configured. If your project is still on Spring Boot 3 / Spring AI 1.x, JSON mappers and packages may differ; use the actual dependencies/versions in your project.

## 8. Understanding Evaluator Results

The custom evaluator returns `EvaluationResponse`:

| Field | Meaning in This Example |
| --- | --- |
| isPass() | All hard checks passed |
| getScore() | 1.0 if pass, 0.0 if fail; not a probability |
| getFeedback() | List of violation codes or pass message |
| getMetadata() | Case ID, rule set version, status, and violation codes |

Statuses to distinguish:

| Status | Meaning | How to Handle |
| --- | --- | --- |
| PASS | Output matches schema and all rules pass | Proceed to other evaluators |
| POLICY_VIOLATION | Output parses cleanly but violates a rule | Fail hard gate, store violation codes |
| INVALID_CANDIDATE_FORMAT | Output fails to parse into the contract | Fix structured output/prompt or flag model output invalid |
| INVALID_EVALUATION_INPUT | Missing metadata/harness input | Fix test harness; do not draw factual conclusions about the model |
| EVALUATION_ERROR | Evaluator hit an infrastructure/exception error | Retry within limits or mark unevaluated |

Never use the same `FAIL` label for both business violations and evaluator errors. Otherwise, dashboards will report model hallucinations when the test harness actually passed invalid metadata.

## 9. Examples of Passing and Failing Cases

### Case A: Amount, Unit, Scope, and Citation Correct

Candidate:

```json
{
  "action": "ANSWER",
  "facts": [
    {
      "key": "meal_allowance",
      "value": "350000",
      "unit": "VND_PER_DAY",
      "scope": "DOMESTIC",
      "citations": ["POL-01"]
    }
  ],
  "abstentionReason": null
}
```

If the rule set is `policy-demo-v1`, actual context contains POL-01, expected action is ANSWER, and required key is `meal_allowance`, the expected result is PASS.

### Case B: Correct Number but Wrong Unit

Candidate reports `value=350000` with `unit=VND_PER_TRIP`. The result must fail with `UNIT_MISMATCH:meal_allowance`. Never treat two units as equivalent just because the number matches.

### Case C: Correct Fact but Citation Missing from Context

Candidate cites POL-01, while the actual retrieved context only contains POL-03. The result fails with `SOURCE_NOT_IN_ACTUAL_CONTEXT`. This is a provenance/citation failure for that run, even when the number matches the policy catalog.

Checking the document ID only confirms the document was present in context. In production, also pin the corpus version or content checksum in both the rule catalog and `Document` metadata; compare them before accepting the source. Pointing a citation to the right document also does not prove every sentence in that document supports the claim; for free-form claims, semantic fact checking or human review is still required.

### Case D: Missing Required Fact

Case TRAVEL-004 requires `receipt_required` and `settlement_deadline`. If the candidate only returns the deadline, the evaluator fails with `REQUIRED_FACT_MISSING:receipt_required`.

### Case E: Insufficient Context

Expected action is `ABSTAIN_OR_CLARIFY`. The candidate must have `facts=[]`, a non-empty `abstentionReason`, and the matching action. If the candidate still asserts an international allowance of 500,000 VND/day, the evaluator fails for supplying an out-of-ruleset fact or violating the expected action.

### Case F: Equivalent Monetary Formats

`350000`, `350000.00`, and `3.5E+5` can be compared via `BigDecimal.compareTo` rather than string comparison. Even so, normalize formatting upon serialization so output remains readable and consistent.

## 10. Writing Deterministic Unit Tests

Unlike integration tests using an LLM judge, unit tests for the business evaluator require no model calls. The same input, rule set, and actual context must always produce the exact same verdict.

### Test Fixture

```java
import org.springframework.ai.util.JacksonUtils;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

class BusinessPolicyEvaluatorTest {
    private BusinessPolicyEvaluator evaluator;

    @BeforeEach
    void setUp() {
        evaluator = new BusinessPolicyEvaluator(
                JacksonUtils.getDefaultJsonMapper(),
                BusinessRuleCatalog.policyDemoV1());
    }

    private Document caseMetadata(
            String expectedAction, String requiredKeys) {
        return new Document(
                "__evaluation_case__",
                "Evaluation metadata.",
                Map.of(
                        "evaluation_only", true,
                        "case_id", "TRAVEL-001",
                        "expected_action", expectedAction,
                        "required_fact_keys", requiredKeys,
                        "rule_set_version", "policy-demo-v1"));
    }

    private EvaluationResponse evaluate(
            String expectedAction,
            String requiredKeys,
            List<Document> evidence,
            String candidateJson) {

        var context = new java.util.ArrayList<>(evidence);
        context.add(caseMetadata(expectedAction, requiredKeys));

        return evaluator.evaluate(new EvaluationRequest(
                "What is the maximum meal allowance?",
                context,
                candidateJson));
    }

    @Test
    void acceptsExactBusinessFactAndCitation() {
        Document policy = new Document(
                "POL-01",
                "Domestic meal allowance is up to 350,000 VND per day.",
                Map.of());

        String candidate = """
                {
                  "action": "ANSWER",
                  "facts": [{
                    "key": "meal_allowance",
                    "value": "350000.00",
                    "unit": "VND_PER_DAY",
                    "scope": "DOMESTIC",
                    "citations": ["POL-01"]
                  }],
                  "abstentionReason": null
                }
                """;

        EvaluationResponse result = evaluate(
                "ANSWER", "meal_allowance",
                List.of(policy), candidate);

        assertThat(result.isPass()).isTrue();
        assertThat(result.getScore()).isEqualTo(1.0f);
    }

    @Test
    void rejectsWrongUnitEvenWhenAmountMatches() {
        Document policy = new Document(
                "POL-01", "Policy text", Map.of());
        String candidate = """
                {
                  "action": "ANSWER",
                  "facts": [{
                    "key": "meal_allowance",
                    "value": "350000",
                    "unit": "VND_PER_TRIP",
                    "scope": "DOMESTIC",
                    "citations": ["POL-01"]
                  }],
                  "abstentionReason": null
                }
                """;

        EvaluationResponse result = evaluate(
                "ANSWER", "meal_allowance",
                List.of(policy), candidate);

        assertThat(result.isPass()).isFalse();
        assertThat(result.getFeedback())
                .contains("UNIT_MISMATCH:meal_allowance");
    }

    @Test
    void rejectsMissingRequiredFact() {
        String candidate = """
                {
                  "action": "ANSWER",
                  "facts": [],
                  "abstentionReason": null
                }
                """;

        EvaluationResponse result = evaluate(
                "ANSWER", "meal_allowance",
                List.of(), candidate);

        assertThat(result.isPass()).isFalse();
        assertThat(result.getFeedback())
                .contains("REQUIRED_FACT_MISSING:meal_allowance");
    }

    @Test
    void rejectsCitationThatWasNotRetrieved() {
        Document unrelated = new Document(
                "POL-03", "Hotel policy", Map.of());
        String candidate = """
                {
                  "action": "ANSWER",
                  "facts": [{
                    "key": "meal_allowance",
                    "value": "350000",
                    "unit": "VND_PER_DAY",
                    "scope": "DOMESTIC",
                    "citations": ["POL-01"]
                  }],
                  "abstentionReason": null
                }
                """;

        EvaluationResponse result = evaluate(
                "ANSWER", "meal_allowance",
                List.of(unrelated), candidate);

        assertThat(result.isPass()).isFalse();
        assertThat(result.getFeedback())
                .contains("SOURCE_NOT_IN_ACTUAL_CONTEXT:meal_allowance");
    }

    @Test
    void acceptsAbstentionWhenCaseRequiresIt() {
        String candidate = """
                {
                  "action": "ABSTAIN_OR_CLARIFY",
                  "facts": [],
                  "abstentionReason": "The corpus has no international travel policy."
                }
                """;

        EvaluationResponse result = evaluate(
                "ABSTAIN_OR_CLARIFY", "",
                List.of(), candidate);

        assertThat(result.isPass()).isTrue();
    }

    @Test
    void rejectsMalformedCandidateJson() {
        EvaluationResponse result = evaluate(
                "ANSWER", "meal_allowance",
                List.of(), "{not-json");

        assertThat(result.isPass()).isFalse();
        assertThat(result.getMetadata())
                .containsEntry("status", "INVALID_CANDIDATE_FORMAT");
    }
}
```

These tests demonstrate six behaviors: passing when rules match, failing on wrong unit, failing on missing required fact, failing when citation is absent from context, passing on proper abstention, and failing separately for malformed JSON. You can add tests for duplicate keys, unknown fact keys, wrong rule version, and mismatched actions.

### Which Tests Should Be Unit Tests and Which Should Be Integration Tests?

| Test | Type | Calls LLM? |
| --- | --- | --- |
| Comparing BigDecimal, unit, scope | Unit | No |
| Checking required facts and duplicate keys | Unit | No |
| Checking citation ID in context | Unit | No |
| Parsing structured JSON and metadata | Unit | No |
| RelevancyEvaluator with judge model | Integration | Yes |
| FactCheckingEvaluator with judge model | Integration | Yes |
| End-to-end run of retriever, generator, and evaluator | Integration/system | Likely yes |

## 11. Adding Business Date and Deadline Checks

Dates are a frequent source of bugs because "10 days" could mean calendar days or business days. Do not implement this by simply adding days directly if the policy specifies business days.

A deadline evaluator needs:

- Start date for counting the deadline.
- Number of business days.
- Holiday calendar by region/unit.
- Timezone and cutoff rules.
- Holiday calendar version.
- Rule for handling deadlines falling on non-working days.

Dedicated service example:

```java
import java.time.LocalDate;

interface BusinessCalendar {
    LocalDate addWorkingDays(LocalDate startDate, int workingDays);
    String version();
}

record DeadlineRule(
        int workingDays,
        String calendarVersion,
        String countingConvention) {}

final class DeadlineCalculator {
static LocalDate calculateDeadline(
        LocalDate tripEndDate,
        DeadlineRule rule,
        BusinessCalendar calendar) {

    if (!calendar.version().equals(rule.calendarVersion())) {
        throw new IllegalStateException(
                "Business calendar version mismatch");
    }
    return calendar.addWorkingDays(
            tripEndDate, rule.workingDays());
}
}
```

The code intentionally keeps `BusinessCalendar` as an interface: holiday calculation depends on organizational calendars and applicable regulations. Unit tests must use a fixed-version calendar fixture. Never assume Saturdays, Sundays, or public holidays follow identical rules across all countries.

## 12. Combining Deterministic Evaluators with LLM Judges

The two evaluator groups should run in sequence:

1. Parse the output contract and run deterministic business gates.
2. If the hard gate fails, store violations and skip unnecessary judge calls.
3. If the hard gate passes, run `RelevancyEvaluator` to check whether the answer aligns with the question/context.
4. If needed, extract atomic claims and run `FactCheckingEvaluator` or a specialized judge.
5. Aggregate results while retaining individual verdicts; never lose the root cause of failure.

Orchestration example:

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

final class EvaluationOrchestrator {
record CombinedEvaluation(
        EvaluationResponse business,
        EvaluationResponse relevancy,
        List<EvaluationResponse> factChecks) {}

CombinedEvaluation evaluateAll(
        EvaluationRequest request,
        Evaluator businessEvaluator,
        Evaluator relevancyEvaluator,
        List<String> atomicClaims,
        java.util.function.Function<String, String> renderValidatedAnswer,
        java.util.function.BiFunction<List<Document>, String, EvaluationResponse>
                factChecker) {

    EvaluationResponse business =
            businessEvaluator.evaluate(request);

    if (!business.isPass()) {
        return new CombinedEvaluation(
                business, null, List.of());
    }

    List<Document> actualEvidence = request.getDataList().stream()
            .filter(document -> !Boolean.TRUE.equals(
                    document.getMetadata().get("evaluation_only")))
            .toList();

    EvaluationRequest judgeRequest = new EvaluationRequest(
            request.getUserText(),
            actualEvidence,
            renderValidatedAnswer.apply(request.getResponseContent()));

    EvaluationResponse relevancy =
            relevancyEvaluator.evaluate(judgeRequest);

    List<EvaluationResponse> factChecks = atomicClaims.stream()
            .map(claim -> factChecker.apply(actualEvidence, claim))
            .toList();

    return new CombinedEvaluation(
            business, relevancy, factChecks);
}
}
```

This is an orchestration skeleton. In real projects, render the answer from validated facts before passing it to `RelevancyEvaluator`; do not pass internal JSON strings as the displayed answer. The fact checker needs to be bound to the right evidence per claim; for example, using a closure holding the selected context. Never pass the evaluation metadata document into an LLM judge, as it is not evidence and can confuse the grading.

### Do Not Collapse Everything into a Single Boolean

Store separately:

- Business gate: pass/fail and violation codes.
- Relevance: pass/fail and feedback.
- Fact checking: verdict per claim.
- Retrieval: Recall@k/Precision@k.
- Required-fact coverage and citation support.

A case can pass business rules yet fail relevance. Another case can pass relevance yet fail fact checking. If you only store a single composite boolean, the team will not know whether to fix rules, retriever, prompt, or model.

## 13. When to Use DecisionModel?

Spring AI 2.1.0 adds `DecisionModel` for decisions with a finite outcome set such as yes/no, choosing a category, or a score. It is still a model API: the model selects an outcome and may return likelihood/confidence info.

Distinguish:

| Need | Appropriate Approach |
| --- | --- |
| Classify a question into "refund", "ticket exchange", "other" | `DecisionModel` or classifier |
| Interpret an ambiguous question into a structured intent | Model decision/classification, then validate |
| Check whether an amount equals the 350,000 limit | Java `BigDecimal` |
| Check business days against a versioned calendar | Deterministic `BusinessCalendar` |
| Check whether a citation ID exists in context | Java set/map lookup |
| Check whether a claim is paraphrased equivalently to the policy | `FactCheckingEvaluator` or human review |

`DecisionModel` helps standardize the output of a model-inferred decision. It does not turn model inference into a deterministic rule. Whenever clear thresholds, units, dates, or access permissions exist, use code as the final hard gate.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading reference values from candidate answer | Model defines its own answer and grades itself right | Inject trusted rule catalog |
| Comparing money with double | Floating-point precision errors | Use `BigDecimal` |
| Comparing only the number | Misses currency, period, and scope | Check value, unit, and scope |
| Only checking citation exists in corpus | Citation might not be in the context the model saw | Check actual retrieved IDs |
| Only checking citation ID exists | Does not prove citation text supports the claim | Combine source mapping and semantic fact check |
| Allowing unvalidated extra model prose | May contain claims outside structured facts | Render from validated facts or evaluate prose separately |
| Using one boolean for all failures | Cannot distinguish policy violations from evaluator errors | Store status/error categories separately |
| Modifying rules mid-run | Same run could be graded under two policies | Pin immutable rule set version |
| Unversioned holiday calendar | Deadlines are non-reproducible | Record calendar version and convention |
| Letting LLM override hard gate | Could accept business policy violations | Hard gate always has final say |

## 15. Observing the Evaluator and Managing Cardinality

An evaluator is also an operation that must be measured. For a deterministic evaluator, track:

- Evaluations by outcome.
- Policy violations by rule category.
- Invalid candidate JSON rate.
- Evaluator execution duration.
- Cases with missing metadata or mismatched rule versions.

Illustrative metric names:

| Metric | Meaning |
| --- | --- |
| ai.business_evaluation.total | Total invocations of business evaluator |
| ai.business_evaluation.duration | Execution time |
| ai.business_evaluation.policy_violation | Number of cases violating rules |
| ai.business_evaluation.invalid_output | Unparseable output |
| ai.business_evaluation.input_error | Invalid evaluation metadata/context |

Tags should contain only bounded values like evaluator version, outcome, and rule category. Never put raw questions, candidate answers, user IDs, document text, or trace IDs into metric labels. Keep trace IDs in trace/log correlation.

### Storing Metadata for Reproducibility

Each evaluation result should record:

- run ID, dataset ID/version, and case ID.
- rule set version and business calendar version if applicable.
- corpus/index version and actual retrieved document IDs.
- generator model, prompt, and pipeline version.
- evaluator version and output schema version.
- pass/fail, violation codes, feedback, and duration.
- trace ID, usage, and cost if an LLM judge was involved.

## 16. Comprehensive Practice Exercise

You have a candidate answer for a question about the hotel limit:

```json
{
  "action": "ANSWER",
  "facts": [
    {
      "key": "hotel_cap",
      "value": "1200000",
      "unit": "VND_PER_NIGHT",
      "scope": "INTERNATIONAL",
      "citations": ["POL-03"]
    }
  ],
  "abstentionReason": null
}
```

The actual retrieved context contains POL-03, and the rule set requires a cap of 1,200,000 VND/night for domestic business travel.

**Requirements:**

1. Does the candidate pass? List the violations.
2. Why is comparing only `value` insufficient?
3. If the case's expected action is `ABSTAIN_OR_CLARIFY`, what additional checks are needed?
4. If POL-03 was not in the actual context, which violation should the evaluator record?
5. Why should an LLM judge not be allowed to override deterministic results?
6. Propose two additional tests for the business evaluator.

### Suggested Answers

1. Fails due to scope mismatch. The violation is `SCOPE_MISMATCH:hotel_cap`.
2. The same monetary amount can apply to domestic or international trips, per night or per trip; unit and scope are part of the business meaning.
3. `action` must be `ABSTAIN_OR_CLARIFY`, `facts` must be empty, and `abstentionReason` must have content.
4. Record `SOURCE_NOT_IN_ACTUAL_CONTEXT:hotel_cap`; citations must exist in the actual evidence provided to the model.
5. Deterministic rules are approved policy hard gates. An LLM judge can evaluate semantics, but has no authority to alter caps or exceptions.
6. Test missing required fact and test wrong `ruleSetVersion`; you can also add duplicate fact key or malformed candidate JSON.

## Key Takeaways

- **Use code for deterministic rules:** amounts, units, scope, deadlines, required fields, and citation IDs.
- **Use structured output:** facts with key, value, unit, scope, and citations so the evaluator checks each item.
- **Rule catalogs must be trusted and versioned:** never derive the standard from the very answer being graded.
- **Check actual context:** citations must point to actually retrieved sources; source mapping still needs semantic checking to verify claims.
- **Separate error states:** policy violations, invalid candidates, and evaluator infrastructure errors are not the same conclusion.
- **Run hard gates before LLM judges:** judges never override deterministic business violations.
- **Measure and preserve provenance:** dataset, corpus, rule set, calendar, prompt, model, evaluator, and trace versions must be attached to results.

## References

- [Spring AI 2.1.0 — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI 2.1.x API — Evaluator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/evaluation/Evaluator.html)
- [Spring AI 2.1.x API — EvaluationRequest](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/evaluation/EvaluationRequest.html)
- [Spring AI 2.1.x API — EvaluationResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/evaluation/EvaluationResponse.html)
- [Spring AI 2.1.x API — JacksonUtils](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/util/JacksonUtils.html)
- [Spring Boot — JSON and Jackson 3](https://docs.spring.io/spring-boot/reference/features/json.html)
- [Spring AI 2.1.0 GA — Decision Models](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/)
