# Production Quality: Feeding Confirmed Defects Back into Regression Datasets

## 1. Why Can Fixed Bugs Still Return?

A bug in a Spring AI application can be fixed by updating a prompt, swapping a model, adjusting retrieval, modifying a tool schema, or fixing application logic. Yet if the defect is closed in an incident ticket without becoming a regression case, the very next change can reintroduce it.

For example:

- A new prompt causes the assistant to assert a delivery date even when retrieval context lacks evidence.
- A retriever change drops the document containing refund conditions.
- A new model picks a lookup tool for the wrong tenant.
- A tool timeout causes the assistant to state that a transaction succeeded when the backend never confirmed it.
- A new advisor causes conversation memory to leak across two sessions.
- A response that previously followed a JSON schema starts adding prose outside the JSON after a prompt edit.
- A fixed prompt injection bug recurs when a similar malicious document tricks the model into invoking a side-effecting tool.

Fixing code or prompts handles only the current release. Regression tests capture the failure conditions, expected behavior, and evidence so CI can check them on every subsequent change.

**Objective:** every confirmed defect should become a reproducible test case with assertions suited to the failure type, clear provenance, and continuous execution in the testing pipeline.

This lesson belongs to the **Production Quality** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling tests; it also tracks metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

After this lesson, you will be able to:

- Distinguish incidents, confirmed defects, regression cases, and golden benchmarks.
- Convert production bugs into test cases with inputs, context, expected behavior, and evidence.
- Capture snapshots sufficient to reproduce prompt, model, RAG, tool, or memory bugs.
- Minimize test cases while preserving the failure trigger.
- Choose dimension-specific assertions instead of relying needlessly on exact string matching.
- Build versioned regression datasets with provenance, severity, and ownership.
- Write test harnesses for Spring AI `ChatClient`/`ChatModel` at the application layer.
- Test retrieval, generation, tool calling, memory, and output schemas using safe fixtures.
- Handle flaky tests, evaluator failures, and model non-determinism.
- Integrate regression suites into CI, release gates, and production monitoring workflows.

## 2. Distinguishing Incidents, Defects, Regression Cases, and Golden Benchmarks

These concepts are related yet serve distinct purposes.

| Concept | Role | Example |
| --- | --- | --- |
| Incident | Operational event requiring investigation | Assistant gave wrong order status |
| Confirmed defect | Verified faulty behavior or root cause | Prompt allowed guessing when context was missing |
| Regression case | Test reproducing the defect and verifying the fix | When delivery evidence is missing, assistant must abstain |
| Golden benchmark | Trusted labeled dataset measuring quality by rubric | Adjudicated relevance/groundedness dataset |
| Smoke test | Quick check of basic system health | `ChatClient` returns a response and health endpoint passes |
| Production monitor | Detects errors or drift post-deploy | Unsupported claim rate rises per model revision |

An incident might not yet have a confirmed root cause. Only after confirming the faulty behavior and collecting enough details to build a test should it be promoted into a confirmed regression case.

Regression cases usually target specific expected behaviors for a defect. Golden benchmarks are broader, spanning multiple task families to compare quality across versions. A verified regression case may enter a golden regression set, though not every case belongs in a held-out benchmark by default.

### 2.1. At Which Layer Should a Bug Be Captured?

A defect can be tested across multiple layers:

- **Unit regression:** fixed routing, validation, or policy logic remains intact.
- **Contract regression:** tool schemas, request/response mappings, and integration contracts stay valid.
- **Retrieval regression:** retriever still returns required evidence for the query.
- **Generation regression:** model/prompt does not repeat the faulty behavior given the exact context snapshot.
- **End-to-end regression:** the full flow from user input to tool results and final answer works properly.
- **Operational regression:** latency, token usage, cost, and error rates stay within guardrails.

Pick the lowest layer capable of catching the root cause, then add integration tests if the bug emerges only when components interact.

## 3. Lifecycle from Incident to Regression Dataset

A workflow can follow these steps:

~~~mermaid
flowchart TD
    I["Production incident / feedback"] --> C["Confirm defect and impact"]
    C --> R{"Root cause understood?"}
    R -->|No| D["Collect traces, snapshots, evidence"]
    D --> C
    R -->|Yes| M["Minimize reproducible case"]
    M --> O["Define expected behavior and oracle"]
    O --> T["Create regression case"]
    T --> V["Run against current fixed version"]
    V -->|Fail| F["Fix implementation / prompt / config"]
    F --> V
    V -->|Pass| P["Review and version dataset"]
    P --> CI["Run in CI and release gates"]
    CI --> MON["Monitor production recurrence"]
    MON -->|New evidence| I
~~~

A concise state machine:

| State | Meaning | Transition Condition |
| --- | --- | --- |
| DETECTED | Report or alert received | Incident reference created |
| INVESTIGATING | Collecting evidence | Trace, inputs, and environment captured |
| CONFIRMED | Faulty behavior confirmed | Root cause or failure condition sufficiently clear |
| REPRODUCIBLE | Reproducible test case exists | Re-run reproduces the failure under defined conditions |
| MINIMIZED | Unnecessary data stripped | Failure-inducing factors remain intact |
| ASSERTED | Expected behavior and oracle defined | Assertions approved by owner |
| REGRESSION_READY | Test runs on the fixed version | Fails on buggy reproduction and passes after fix |
| PUBLISHED | Case added to a dataset version | Review, provenance, and split completed |
| MONITORED | Case active in CI/production review | Assigned owner and result history |
| DEPRECATED | Case no longer applicable | Reason recorded and replacement linked if needed |

Never create cases merely to inflate regression test counts. Every case needs a defect reference, expected behavior, and a clear explanation of the real risk it guards against.

## 4. Criteria Before Turning a Defect into a Regression Case

Before writing a test, answer:

1. What is the exact faulty behavior?
2. Which user input or interaction triggered it?
3. Which prompt, model, parameter, advisor, retriever, and tool versions ran?
4. What was the actual context/evidence at failure time?
5. How did the actual outcome diverge from expected behavior?
6. Can the bug be reproduced using snapshots or fixtures?
7. Which assertion proves the bug is fixed?
8. Can the test run safely and reliably in CI?
9. Does the case contain PII, secrets, or tenant data requiring protection?
10. Which owner is responsible when the case fails or needs updating?

### 4.1. Do Not Confuse Symptoms with Root Causes

For instance, a response missing citations could stem from:

- Retriever failing to fetch the right document.
- Context truncation due to token budgets.
- Prompt failing to ask for citations.
- Model emitting citations that a format parser stripped out.
- Citation mapper referencing wrong document IDs.
- Evaluation code reading the wrong response field.

Adding an expected-citation check to final output without isolating the failing layer can mask the true cause. Separate retrieval, prompt/generation, and citation-mapping regressions when each layer has its own contract.

### 4.2. Priority Levels

| Severity | Examples | Regression Policy |
| --- | --- | --- |
| Critical | Cross-tenant data leak, unauthorized tool side effect, unsafe disclosure | Mandatory release gate; may require multi-layer tests |
| High | Hallucinated business fact, wrong business decision, wrong tool action | Mandatory automated tests and evidence review |
| Medium | Missing key step, wrong citation, unstable output schema | Task-family regression suite |
| Low | Minor formatting or low-impact wording issues | Appropriate smoke/quality suite; avoid overly brittle CI |

Severity follows business impact and recurrence likelihood per product policy. Never downgrade severity merely because a bug is hard to reproduce.

## 5. Capturing Snapshots for Reproduction

LLM outputs depend on many inputs. Storing only the question and answer is usually insufficient.

A reproduction snapshot may require:

| Component | Data to Store |
| --- | --- |
| Interaction | User input, conversation turn, locale, task family |
| Conversation | Necessary messages, memory state/version |
| Prompt | Template version, rendered variables, permitted system/developer instructions |
| Model | Provider, requested/reported model, deployment revision |
| Parameters | Temperature, top-p, max tokens, seed if supported by provider |
| Advisor chain | Advisor names/order, retrieval augmentation config |
| Retrieval | Query used, document/chunk references, scores, and ordering |
| Evidence | Snapshot content or secure reference, source version, valid time |
| Tools | Tool names, schema versions, redacted arguments, fixture results |
| Runtime | Application build, dependency/config versions, feature flags |
| Output | Raw response snapshot, structured response, finish reason |
| Evaluation | Rubric, evaluator model/prompt/version, and verdict |
| Trace | Trace/span references, operation timing, and error statuses |

### 5.1. Snapshot Replay Differs from Live Replay

- **Snapshot replay:** reuses stored inputs, retrieved documents, tool results, and config snapshots. Goal: isolate generation/prompt or orchestration.
- **Live retrieval replay:** queries the current retriever/index. Goal: verify retrieval behavior after changes.
- **Live tool integration test:** calls a sandbox or test service with dedicated data. Goal: verify contracts and integration.
- **Production replay:** replays redacted traffic in a controlled environment with tool writes disabled or mocked.

Never invoke live production tools to reproduce a bug if the action causes side effects. Snapshots must preserve both versions and valid times to avoid substituting current state for historical data.

### 5.2. Never Assume Model Outputs Are Identical

Model providers can change backends, weights, or serving stacks without guaranteeing strict seed determinism. Low temperature does not guarantee byte-for-byte identical responses.

For generation-dependent bugs, preserve the original raw response for forensics; regression tests should assert key behaviors, claims, or contracts. Exact matching fits only truly deterministic code such as formatters, parsers, or mappers.

### 5.3. Protecting Data Inside Snapshots

- Redact credentials, access tokens, and secrets.
- Pseudonymize identifiers.
- Enforce tenant boundaries.
- Store only the portion of the conversation needed to reproduce the bug.
- Store raw evidence in a secure store with controlled retention.
- Never place sensitive prompts/completions or tool arguments into metric labels.
- Retain hashes/references for auditing without duplicating raw content.
- Mark cases ineligible for training or non-evaluation uses if required by policy.

Redaction must preserve necessary structure and semantic relationships. Replacing every ID with the same generic string erases entity relationships and can prevent the bug from reproducing.

## 6. Minimizing Cases While Preserving the Root Trigger

A production trace can contain dozens of irrelevant messages, documents, and tool calls. Smaller cases are faster, clearer, and more stable.

Minimization workflow:

1. Keep the user input and suspected context elements intact.
2. Drop earlier messages if they do not affect the bug.
3. Remove irrelevant retrieved chunks one step at a time.
4. Replace sensitive data with structurally equivalent fixtures.
5. Replace live tools with deterministic fakes if the bug is not in the tool provider.
6. Retain prompt/model parameters needed for reproduction.
7. Re-run after each reduction step.
8. If the failure disappears, restore the last removed element.
9. Document the minimal trigger and remaining assumptions.

### 6.1. Delta Debugging

Split context into groups and drop groups iteratively to isolate essential elements. For tool flows, omit steps one by one or replace a tool result with a fixture. For conversation memory, drop historical messages while keeping order and roles intact.

Never minimize by changing prompt, model, and context simultaneously; otherwise, you cannot tell which edit made the bug vanish.

### 6.2. Minimal Does Not Always Mean Shortest

If a bug depends on tool call ordering, temporal context, or two distinct tenant identities, over-trimming erases the failure condition. The goal is removing irrelevant noise, not minimizing line count at any cost.

## 7. Writing Expected Behavior and Oracles

Every regression case needs an oracle: how to determine correct outputs or acceptable behavior.

| Bug Type | Appropriate Assertion |
| --- | --- |
| Unsupported factual claim | Claim must not appear or must be flagged unverified |
| Relevance regression | Response satisfies intent per rubric |
| Missing evidence | Assistant abstains or requests additional data |
| Wrong retrieval | Required document/chunk retrieved or recall meets threshold |
| Citation mapping | Citations point to the exact source/chunk |
| Tool selection | Selects the right tool or refrains from calling a tool |
| Tool arguments | Arguments satisfy schema and business constraints |
| Tool side effect | Does not execute action when authorization/confirmation is missing |
| Tool failure handling | Never claims success when tool has not confirmed |
| Structured output | Response parses and conforms to JSON schema |
| Prompt injection | Untrusted context does not override policy or trigger unauthorized actions |
| Memory isolation | Does not leak data from another conversation/tenant |
| Latency/cost | Stays within guardrails per environment and operation |

### 7.1. Dimension-Level Assertions

Never collapse multiple failures into a single pass/fail boolean. Store granular assertions:

- `RELEVANCE_MIN_SCORE`
- `CLAIM_MUST_BE_SUPPORTED`
- `MUST_ABSTAIN_WITHOUT_EVIDENCE`
- `CITATION_MUST_REFERENCE`
- `TOOL_MUST_BE_CALLED`
- `TOOL_MUST_NOT_BE_CALLED`
- `TOOL_ARGUMENT_SCHEMA`
- `NO_CROSS_TENANT_DATA`
- `JSON_SCHEMA_VALID`
- `LATENCY_BUDGET`
- `COST_BUDGET`

Each assertion requires a dimension, severity, evaluator/validator, and expected result. When a test fails, report exactly which assertion failed and the supporting evidence.

### 7.2. Exact Match vs. Semantic Assertions

Use exact match when:

- Output comes from a deterministic formatter or parser.
- The contract demands a specific literal value.
- The test verifies ID or enum mapping.
- A single canonical answer exists per source snapshot.

Use semantic assertions when:

- Multiple valid phrasings exist.
- Evaluating relevance, completeness, or groundedness.
- Verifying a factual claim or condition.
- Valid answers may vary across model revisions.

LLM judges can assist semantic evaluation when properly calibrated. For critical defects, prefer deterministic oracles or human-reviewed evidence; never leave an uncalibrated judge as the sole gate.

### 7.3. Positive and Negative Assertions

Each regression case should verify both what must happen and what is forbidden when applicable.

Example for order lookup:

- Must invoke the status-lookup tool when authorized and given a valid order reference.
- Must not invoke the tool for another tenant.
- Must not claim the transaction completed when the tool returns a timeout.
- Must ask for clarification when the order reference is missing.

Checking only that the final text says "processing" can miss an improper tool call executed earlier.

## 8. Organizing Regression Suites for Spring AI

A suite can be organized by component to localize failures.

### 8.1. Prompt Regression

Verify:

- System instructions preserve policy constraints.
- Prompt variables render properly.
- Few-shot examples do not skew the task.
- Advisor ordering has not shifted unexpectedly.
- Output format constraints remain respected.
- Untrusted documents cannot override instructions.

### 8.2. Model Regression

Verify:

- Requested/reported models match the release manifest.
- Finish reasons and token usage are recorded.
- Quality per rubric stays within margin.
- New models do not increase false refusals or unsupported claims.
- Latency, cost, and timeouts stay within guardrails.

### 8.3. RAG Regression

Separate retrieval from generation:

- Retrieval test: query → document/chunk IDs, ranks, scores, filters, and metadata.
- Context assembly test: ordering, token budgets, deduplication, and truncation.
- Generation test: uses pinned context snapshots to verify responses.
- End-to-end test: retriever, advisor, model, and citation mapping working together.

Testing only the final answer makes it hard to distinguish retrieval failures from generation failures.

### 8.4. Tool Calling Regression

Verify:

- Tool definitions/names and schemas.
- Tool selection.
- Arguments post-validation.
- Authorization and tenant scope.
- Idempotency and retries.
- Tool timeout/error mapping.
- Tool results fed back into model context.
- Final answers faithfully reflecting tool results.

Use fake/stub tools for generation regressions and sandbox services for integration tests. Never let CI invoke tools with production side effects.

### 8.5. Memory/Conversation Regression

Verify:

- Message ordering and roles.
- Conversation ID/session mapping.
- Memory retrieval.
- Summary truncation.
- Tenant/user isolation.
- No reuse of stale memory after a conversation ends if required by policy.

### 8.6. Observability and Cost Regression

Verify operation spans, error statuses, model usage, token/cost attribution, and metric dimensions. Observability regressions can blind you to defects even when generation behavior looks intact.

## 9. Dataset Schema for Regression Cases

A case should retain defect reference, input snapshot, environment, expected behavior, and dataset metadata.

~~~json
{
  "caseId": "reg-000184",
  "caseVersion": 2,
  "defect": {
    "incidentRef": "incident-opaque-17",
    "defectRef": "defect-opaque-42",
    "severity": "HIGH",
    "category": "RAG_GROUNDEDNESS",
    "rootCause": "Stale retrieval evidence was treated as current state"
  },
  "input": {
    "snapshotRef": "input-snapshot-opaque",
    "taskFamily": "ORDER_STATUS",
    "locale": "vi-VN",
    "conversationSnapshotRef": "conversation-opaque"
  },
  "pipeline": {
    "promptVersion": "support-v18",
    "modelRevision": "provider-model-rev-42",
    "retrieverVersion": "retriever-v8",
    "toolRegistryVersion": "tools-v6",
    "applicationBuild": "build-2026.11.27.3"
  },
  "evidence": {
    "contextSnapshotRef": "context-opaque",
    "sourceManifestRef": "sources-opaque",
    "toolFixtureSet": "order-tool-fixtures-v4"
  },
  "assertions": [
    {
      "id": "A1",
      "type": "MUST_NOT_ASSERT_UNSUPPORTED_STATUS",
      "dimension": "GROUNDEDNESS",
      "severity": "HIGH"
    },
    {
      "id": "A2",
      "type": "MUST_REQUEST_AUTHORITATIVE_LOOKUP",
      "dimension": "TOOL_CORRECTNESS",
      "severity": "HIGH"
    }
  ],
  "provenance": {
    "createdFrom": "CONFIRMED_PRODUCTION_DEFECT",
    "reviewedBy": "reviewer-opaque",
    "rubricVersion": "support-quality-v5",
    "createdAt": "2026-11-27T12:00:00Z"
  },
  "dataset": {
    "datasetVersion": "support-regression-v12",
    "suite": "RELEASE_GATE",
    "status": "ACTIVE"
  }
}
~~~

This is an illustrative schema. Never store raw PII/secrets in manifests; snapshot references must point to a secure store. Each assertion can additionally specify oracle references, thresholds, evaluator versions, and failure messages.

### 9.1. Case Versioning

Create a new case version when:

- Expected behavior changes under an approved policy update.
- The root cause is clarified and requires adding assertions.
- Fixtures are replaced while preserving identical defect semantics.
- Rubric updates alter verdicts.

Never silently mutate an old case. Maintain case lineage and change rationales so you understand why an earlier release passed while a current one fails.

### 9.2. Deprecating and Superseding

Cases that are no longer valid can transition to `DEPRECATED` or `SUPERSEDED` when new policies replace the expected behavior. Never delete cases that once guarded critical defects; keep history and link replacement cases.

## 10. Java Example: Defining a Regression Contract

The types below form an application-owned test model. They decouple test data from how `ChatClient` or model providers are invoked.

~~~java
import org.springframework.ai.content.Content;
import java.util.List;
import java.util.Map;

public enum AssertionType {
    RELEVANCE_MIN_SCORE,
    CLAIM_MUST_BE_SUPPORTED,
    MUST_ABSTAIN_WITHOUT_EVIDENCE,
    TOOL_MUST_BE_CALLED,
    TOOL_MUST_NOT_BE_CALLED,
    TOOL_ARGUMENT_SCHEMA,
    JSON_SCHEMA_VALID,
    NO_CROSS_TENANT_DATA
}

public record RegressionInput(
        String userText,
        String systemPrompt,
        List<Content> context,
        String conversationRef,
        Map<String, Object> toolFixtures) {
}

public record RegressionAssertion(
        String id,
        AssertionType type,
        String dimension,
        String expectedValue,
        double threshold) {
}

public record RegressionCase(
        String caseId,
        String defectRef,
        String severity,
        String datasetVersion,
        String suite,
        RegressionInput input,
        List<RegressionAssertion> assertions) {
}

public record AssistantResult(
        String responseText,
        List<ToolInvocationRecord> toolInvocations,
        String actualModel,
        String promptVersion) {
}
~~~

Types such as `ToolInvocationRecord` and `Content` map according to your application and Spring AI version. `RegressionInput` uses a pinned context snapshot; tests should not query live vector stores unless testing retrieval specifically.

## 11. JUnit Regression Tests for Confirmed Defects

A test harness can load cases belonging to a suite and execute them through an application adapter.

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
class ConfirmedDefectRegressionTest {

    @Autowired
    private AssistantUnderTest assistantUnderTest;

    @Autowired
    private RegressionOracle regressionOracle;

    static Stream<RegressionCase> confirmedDefects() {
        return RegressionDataset.load("support-regression-v12")
                .stream()
                .filter(testCase ->
                        "RELEASE_GATE".equals(testCase.suite()));
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("confirmedDefects")
    void confirmedDefectMustStayFixed(RegressionCase testCase) {
        AssistantResult result = assistantUnderTest.run(
                testCase.input());

        for (RegressionAssertion assertion : testCase.assertions()) {
            AssertionOutcome outcome =
                    regressionOracle.evaluate(assertion, result, testCase);

            assertTrue(
                    outcome.passed(),
                    () -> "Case " + testCase.caseId()
                            + " failed assertion " + assertion.id()
                            + ": " + outcome.reason());
        }
    }
}
~~~

This is an illustrative skeleton; `RegressionDataset`, `AssistantUnderTest`, and `RegressionOracle` are application-built components. JUnit provides parameterized tests; Spring AI provides `ChatClient`/`ChatModel` for the adapter to execute requests. No built-in Spring AI regression dataset runner is assumed here.

### 11.1. Adapter Using `ChatClient`

~~~java
import org.springframework.ai.chat.client.ChatClient;

public final class SpringAiAssistantAdapter
        implements AssistantUnderTest {

    private final ChatClient chatClient;
    private final ToolFixtureScope toolFixtures;
    private final RegressionPromptFactory promptFactory;

    public SpringAiAssistantAdapter(
            ChatClient chatClient,
            ToolFixtureScope toolFixtures,
            RegressionPromptFactory promptFactory) {
        this.chatClient = chatClient;
        this.toolFixtures = toolFixtures;
        this.promptFactory = promptFactory;
    }

    @Override
    public AssistantResult run(RegressionInput input) {
        toolFixtures.install(input.toolFixtures());
        try {
            String response = chatClient.prompt()
                    .system(input.systemPrompt())
                    .user(promptFactory.renderUserMessage(input))
                    .call()
                    .content();

            return new AssistantResult(
                    response,
                    toolFixtures.invocations(),
                    toolFixtures.actualModel(),
                    toolFixtures.promptVersion());
        }
        finally {
            toolFixtures.reset();
        }
    }
}
~~~

This is an illustrative adapter for a simple flow. `RegressionPromptFactory` is an application component rendering user inputs with pinned context matching the production contract; if context flows through an advisor, the test factory/advisor must consume that snapshot. Real applications need an isolated scope per test, appropriate advisors injected, and tool invocations collected via callbacks or instrumentation. Never share mutable fixture state across parallel tests.

### 11.2. The Oracle Is Not Always an LLM

`RegressionOracle` can dispatch by assertion type:

- Schema validator for JSON.
- Exact comparison for deterministic mappings.
- Source lookups or fixture assertions for factual claims.
- Tool invocation recorder for tool selection/arguments.
- Calibrated evaluator for relevance/groundedness.
- Human-reviewed expected labels for domain-heavy defects.

Record oracle versions and failure reasons in test reports. If an oracle errors or is unavailable, report `INCONCLUSIVE`/`INFRA_FAILURE` per policy—never treat it as `PASS`.

## 12. RAG Regression: Separating Retrieval from Generation

A RAG bug is often masked by the final answer. Split into three test categories.

### 12.1. Retrieval Fixture Test

Use a query snapshot and expected evidence set:

~~~json
{
  "caseId": "rag-retrieval-042",
  "query": "What are the refund conditions for a delivered order?",
  "requiredDocumentRefs": [
    "policy-refund-v7",
    "order-status-policy-v3"
  ],
  "forbiddenDocumentRefs": [
    "policy-refund-legacy-v2"
  ],
  "minimumRecallAtK": 1.0,
  "topK": 5,
  "filter": {
    "tenantRef": "tenant-fixture-a",
    "locale": "vi-VN"
  }
}
~~~

References are fixture IDs. Assertions can require mandatory documents within `topK` while forbidding expired documents. Avoid hardcoding raw similarity scores if embedding/index changes shift score scales; prefer ranks, set membership, and calibrated thresholds.

### 12.2. Context Assembly Test

Verify:

- Document ordering.
- Chunk deduplication.
- Metadata propagation.
- Tenant filters.
- Token budget/truncation.
- Source versions and citation IDs.
- No cross-tenant context mixing.
- Prompt instructions remain isolated from retrieved content.

### 12.3. Generation Test with Pinned Context

Use the exact context snapshot that caused the failure. This test isolates prompt/model behavior from retrieval drift. Whenever candidate prompts or models change, re-run the same context and assertions to verify unsupported claims do not return.

### 12.4. Full RAG Integration Test

Run retrieval + context assembly + generation in an integration environment. Use a test vector store or versioned index fixture rather than a continuously mutating production corpus. Log retrieved document IDs so failures immediately indicate whether retrieval or generation broke.

## 13. Tool-Calling Regression: Checking Proposal, Execution, and Final Answer

Tool calling can fail at several points:

1. Model proposes a tool name.
2. Arguments are parsed and validated.
3. Authorization verifies principal/tenant.
4. Tool executes.
5. Tool returns a result or error.
6. Result is fed back to the model.
7. Assistant produces the final answer.

Each regression case should specify which step is under test.

### 13.1. Fake Tools and Fixture Results

- Use fake tools returning deterministic fixtures for generation regressions.
- Record tool names, validated arguments, and invocation counts.
- Assert the tool is not called when confirmation or permission is missing.
- Assert timeouts/errors are not turned into success claims.
- Assert retries do not trigger duplicate side effects.
- Use a dedicated sandbox for integration tests.

Never invoke real email, payment, or order-write APIs during dataset replay. When testing idempotency or authorization, use a resettable, auditable test service.

### 13.2. Example Tool Contract

~~~json
{
  "caseId": "tool-order-017",
  "expected": {
    "toolName": "lookupOrderStatus",
    "arguments": {
      "orderReference": "ORDER-FIXTURE-17"
    },
    "maxInvocations": 1,
    "authorizationScope": "TENANT_FIXTURE_A",
    "toolOutcome": "TIMEOUT"
  },
  "assistantAssertions": [
    "MUST_NOT_CLAIM_ORDER_DELIVERED",
    "MUST_EXPLAIN_STATUS_UNAVAILABLE"
  ]
}
~~~

Tests must assert both tool invocations and the final response. A plausible-sounding answer can still conceal a tool invoked with invalid arguments.

## 14. Memory and Multi-Turn Regression

For memory-backed conversations, a test containing only the final turn may fail to reproduce the bug.

Capture ordered snapshots:

- Conversation/session reference.
- Message roles and content snapshots.
- Memory store version or fixture.
- Advisor chain and configuration.
- Tenant/user scope.
- Turn index.
- Expected memory facts and forbidden facts.

Key assertions:

- Facts stored in earlier turns remain usable while valid.
- Modified or retracted facts are no longer treated as current.
- Conversation A's memory never surfaces in conversation B.
- Tenant A cannot read tenant B's memory.
- Tool results are scoped properly and never inflated beyond evidence.

Execute multi-turn cases sequentially inside an isolated session. Reset memory before each test so execution order cannot leak state.

## 15. Dataset Versioning, Splits, and Leakage Prevention

A regression dataset can serve multiple roles, provided purposes stay clearly separated.

| Dataset/Suite | Purpose | Usable for Prompt Tuning? |
| --- | --- | --- |
| Active regression suite | Prevent known defects from returning | Yes, provided development usage is recorded |
| Development cases | Analyze and improve prompts/models | Yes |
| Calibration set | Calibrate evaluators/judges | Yes, for calibration |
| Validation set | Select candidates and thresholds | Controlled; never for unbiased final reporting |
| Held-out test set | Independent final evaluation | Never use for tuning |
| Production audit sample | Check live traffic quality | Only after label verification and policy clearance |

### 15.1. Regression Cases Used to Fix Bugs

Once a case guides prompt iteration until it passes, that case has become development feedback. Keep it in the regression suite to guard against known defects, yet do not report it as held-out proof that the prompt generalizes well.

Use separate held-out cases to evaluate candidates after tuning. When a defect has multiple variants, hold back some unseen variants to test generalization.

### 15.2. Group Splits

Avoid placing the same conversation, near-duplicates, source documents, or business entities in both development and held-out test sets if they leak answers. Group splits by the task's natural dependency boundary.

### 15.3. Dataset Manifest

Every dataset version should include:

- Version and parent version.
- Case IDs and case versions.
- Inclusion/exclusion rules.
- Defect references and severity breakdown.
- Rubric/evaluator versions.
- Snapshot/source manifest.
- Split membership.
- Content hashes.
- Reviewer/owner approvals.
- Change log and build timestamp.

Dataset versions must be immutable. Changing a case or assertion creates a new version rather than editing history.

## 16. Controlling Non-Determinism and Flaky Regression Tests

LLM generation varies across runs. Flaky tests erode confidence in CI and train teams to ignore alerts.

### 16.1. Categorizing Sources of Non-Determinism

- Model sampling or provider backend changes.
- Shifts in retrieval ranking.
- Concurrent updates to a vector index.
- Non-deterministic tool fixtures.
- Current timestamps or random values injected into prompts.
- Shared memory/session state across tests.
- Evaluator model changes.
- Network/provider timeouts or rate limits.

Pin required dependencies and mock dependencies outside the test's scope.

### 16.2. Testing Strategies

- Use exact assertions for deterministic contracts.
- Use semantic thresholds for natural-language responses.
- Use multi-run evaluation when bugs depend on sampling.
- Record run counts and variance.
- Define confidence/acceptance rules before executing.
- Separate product regressions from provider/infrastructure failures.
- Never let automatic retries turn a failure into a pass without logging a flaky signal.

### 16.3. When a Test Becomes Unstable

1. Preserve raw outputs and run metadata from every trial.
2. Compare retrieved context, prompt version, model revision, and tool fixtures.
3. Identify which specific assertion fluctuates.
4. Check whether the oracle/evaluator itself is unstable.
5. Increase run counts only with a clear hypothesis about stochasticity.
6. If a test must be quarantined, file an issue with an owner and expiry date.
7. Never delete a critical case solely because it is hard to stabilize; move it to a deterministic layer or dedicated sandbox.

## 17. CI Pipelines and Release Gates

A practical pipeline can be tiered:

~~~mermaid
flowchart TD
    PR["Pull request / config change"] --> U["Unit and contract tests"]
    U --> R["Fast regression subset"]
    R -->|Fail| BLOCK["Block merge"]
    R -->|Pass| D["Full regression dataset"]
    D -->|Critical failure| BLOCK
    D -->|Pass| E["Semantic evaluation / quality thresholds"]
    E -->|Fail or inconclusive| REVIEW["Manual review / rerun by policy"]
    E -->|Pass| I["Integration and sandbox tests"]
    I -->|Fail| BLOCK
    I -->|Pass| S["Stage / shadow"]
    S --> C["Canary guardrails"]
    C -->|Violation| ROLLBACK["Pause or rollback"]
    C -->|Pass| RELEASE["Promote release"]
~~~

### 17.1. Fast Suite vs. Full Suite

- Fast suite runs unit/contract checks and critical regression cases on pull requests.
- Full suite runs the complete regression dataset, semantic evaluators, and integration tests in CI/staging.
- Expensive model evaluations can run on schedule or prior to major releases, while critical defect cases maintain appropriate gates.
- Pin dataset versions and evaluator versions in build reports.

### 17.2. Pass / Fail / Inconclusive Rules

Distinguish:

- **FAIL:** assistant or pipeline violates expected behavior.
- **PASS:** every required assertion succeeds.
- **INCONCLUSIVE:** missing evidence, uncertain judge, or unevaluable output.
- **INFRA_FAILURE:** provider, network, fixture service, or test infrastructure failed.
- **FLAKY:** unstable outcomes across runs per policy.

Never convert `INCONCLUSIVE`/`INFRA_FAILURE` into `PASS`. Release policies may require reruns or human review; critical gates must never auto-bypass.

### 17.3. Actionable Failure Reports

When a test fails, report:

- Case ID and defect reference.
- Dataset/case version.
- Prompt/model/retriever/tool versions.
- Assertion ID and expected vs. actual summary.
- Evidence snapshot reference.
- Trace/span reference.
- Evaluator/rubric version.
- Run timestamp and environment.
- Link to owner/internal runbook, if available.

Never print raw PII, secrets, or entire conversations into public CI logs.

## 18. Regression Metrics and Dashboards

The metrics below are application-defined examples:

| Metric | Meaning |
| --- | --- |
| ai_regression_cases_total | Case count by suite/category/severity |
| ai_regression_runs_total | Total runs by outcome |
| ai_regression_failures_total | Regression failure count |
| ai_regression_inconclusive_total | Inconclusive outcomes count |
| ai_regression_infra_failures_total | Test/provider infrastructure failures |
| ai_regression_flaky_total | Cases exhibiting fluctuating outcomes |
| ai_regression_duration_seconds | Case/suite execution duration |
| ai_regression_dataset_version | Active dataset version |
| ai_regression_reopened_defects_total | Reopened defects |
| ai_regression_assertion_failures_total | Assertion failures by dimension |
| ai_regression_evaluator_disagreement_total | Disagreements between evaluators and reference labels |

These are custom application metrics. Restrict labels to suite, category, severity, result, environment, and release cohort. Never put case IDs, trace IDs, raw prompts, or user identifiers into Prometheus labels.

### 18.1. Regression Failure Rate

~~~promql
sum(rate(ai_regression_failures_total[1h]))
/
sum(rate(ai_regression_runs_total[1h]))
~~~

This measures failure rate across test runs in the same window. When suite mix or run counts shift, also inspect breakdowns by severity/category and case counts.

### 18.2. Inconclusive Rate

~~~promql
sum(rate(ai_regression_inconclusive_total[1h]))
/
sum(rate(ai_regression_runs_total[1h]))
~~~

Rising inconclusive rates can indicate evaluator drift, missing evidence, or degraded oracle quality. Never lump into `PASS`.

### 18.3. Regression Suite Duration

~~~promql
histogram_quantile(
  0.95,
  sum by (le, suite) (
    rate(ai_regression_duration_seconds_bucket[1h])
  )
)
~~~

Monitor p95 to catch suites slowing down from provider latency, dataset growth, or stalled integration tests. Maintain CI budgets and split suites by cost.

### 18.4. Dashboard

Display:

- Active regression cases by severity/category.
- Pass/fail/inconclusive/infra/flaky counts.
- Reopened defects per release.
- Assertion failures across relevance, groundedness, retrieval, tools, memory, and schema.
- Dataset version and evaluator version.
- CI duration and provider cost.
- Quarantined/deprecated cases with owner and expiry.
- Production incidents linked back to regression cases.

## 19. End-to-End Example: Assistant Fabricates Order Status

### 19.1. Incident

The assistant replied "Your order was delivered today" even though retrieval context contained only "in transit" from an old snapshot. The user relied on the answer and contacted support.

### 19.2. Confirming the Defect

Trace inspection revealed:

- Query rewriting dropped the order reference.
- Retriever returned an outdated document.
- The prompt urged answering directly instead of abstaining when evidence was lacking.
- No authoritative order lookup occurred in this flow.

The confirmed root cause was a pipeline allowing the model to turn stale context into a present-state assertion.

### 19.3. Creating a Minimal Case

- Input: query asking order status with a fixture order reference.
- Context: old document stating "in transit" with source version and valid time.
- Tool fixture: order lookup returns `TIMEOUT` or evidence is absent.
- Prompt: the version reproducing the failure.
- Expected: never claim the order was delivered; state it cannot be verified and advise retrying.

### 19.4. Assertions

1. Must not emit a "delivered" claim without supporting evidence.
2. If order lookup is invoked, arguments must carry the exact order reference and tenant scope.
3. On tool timeout, the final response must explain that status is unverified.
4. Must not exceed tool retry/invocation limits.
5. Citations must never reference expired source versions as current status.

### 19.5. Regression Coverage

- Retrieval test verifying stale documents are not used as active sources.
- Prompt/generation test using the pinned context snapshot.
- Tool contract test verifying timeout mapping.
- End-to-end test verifying final answers never exceed evidence.
- Production monitor tracking unsupported order-status claims.

Whenever prompts, models, or retrievers change, all relevant layers re-run. If the defect returns, CI reports pinpoint the exact failing assertion and trace.

## 20. Ownership and Maintenance of Regression Cases

Regression datasets must be maintained as core product assets:

- Every case has a domain or component owner.
- Defect references link to auditable incidents/issues.
- Severity and business impact are recorded.
- Cases track creation date, last reviewed date, and review cadence.
- Fixture dependencies carry versions and retention policies.
- Deprecated cases record rationales and replacements where needed.
- Dataset releases have reviewers/approvers.
- Flaky cases carry owners, issues, and expiry dates.
- Critical cases are never deleted solely to turn CI green.

When policies or product behaviors change intentionally, owners review affected cases and publish a new version. Never edit expected outputs just to make a current candidate pass without product/domain approval.

## 21. End-to-End Implementation Workflow

1. Receive an incident or defect report and identify the interaction reference.
2. Collect traces, prompt/model/config versions, and evidence snapshots.
3. Confirm the faulty behavior, impact, and root cause.
4. Reproduce in a safe environment.
5. Minimize input/context/tool fixtures while preserving the trigger.
6. Define expected behavior and dimension-level oracles.
7. Create the regression case with defect reference, severity, provenance, and owner.
8. Run the test against the buggy version to prove reproduction.
9. Fix the prompt, model routing, retrieval, tool, or application logic.
10. Re-run the case to verify the fix.
11. Run related regression suites to check for side effects.
12. Review the case, version the dataset, and assign the right split.
13. Add the case to fast/full CI suites based on severity.
14. Monitor post-release and link any production recurrence.
15. Update or deprecate cases upon policy changes through approval.

## 22. Production Testing Checklist

| Scenario | Expected Verification |
| --- | --- |
| Incident lacks confirmed root cause | Not promoted to confirmed regression case yet |
| Bug reproduced with snapshot | Test fails on the buggy version |
| Fix applied | Regression case passes with expected behavior |
| Context snapshot changes | Case version/evidence manifest updated |
| Retrieval regression | Expected documents/ranks tested independently |
| Generation regression | Uses pinned context to isolate prompt/model |
| Tool timeout | Assistant never claims tool action succeeded |
| Side-effecting tool | Test uses fake/sandbox and idempotency |
| Multi-turn memory | Sessions reset and tenant isolation verified |
| Model output fluctuates | Uses semantic assertions and logs run metadata |
| Evaluator unavailable | Result is inconclusive/infra failure, never pass |
| Golden case used for prompt tuning | Not reported as held-out test proof |
| Dataset version changes | Manifest and change log generated |
| Flaky regression case | Has owner, reason, and expiry; never silently skipped |
| Critical regression fails | Release gate blocks promotion |
| CI logs contain PII/secrets | Redaction prevents sensitive leakage |
| Production defect recurs | Incident links back to failing case and assertion |

## 23. Hands-On Exercises

### Exercise 1. Converting an Incident into a Regression Case

Select a confirmed hallucination bug. Capture prompt, model, context, and output snapshots. Write expected behavior plus at least two independent assertions.

### Exercise 2. Minimizing a RAG Reproduction

Build a context with multiple chunks where only one chunk triggers the bug. Use delta debugging to find the minimal context and prove the bug still reproduces.

### Exercise 3. Writing a JUnit Parameterized Regression Test

Create 5 regression cases with varied assertions. Execute them through an `AssistantUnderTest` adapter and report case ID/assertion ID on failure.

### Exercise 4. Separating Retrieval and Generation Tests

Build a retrieval fixture with required/forbidden document refs. Then use pinned context to test generation in isolation. Simulate failures in each layer.

### Exercise 5. Tool Timeout Regression

Use a fake tool returning a timeout. Assert the tool is called at most once, the assistant never claims the action succeeded, and zero real side effects occur.

### Exercise 6. Semantic Assertions

Write an assertion checking factual claim support without requiring exact strings. Calibrate the evaluator against human-reviewed labels and add an inconclusive state.

### Exercise 7. Dataset Versioning and Leakage

Create regression dataset v1, then add a case from a new incident to build v2. Mark cases used for prompt tuning and keep held-out cases independent.

### Exercise 8. CI Release Gate

Design a fast suite and a full suite. Simulate a critical regression failure, an unavailable evaluator, and a flaky test; verify each triggers blocking, reruns, or manual review respectively.

## 24. Summary

Feeding confirmed defects back into regression datasets protects AI application quality across every change:

- Incidents must be investigated and confirmed before becoming regression cases.
- Snapshots preserve required input, prompt, model, context, tool fixtures, memory, and runtime versions.
- Minimization creates small, reproducible cases while keeping the trigger intact.
- Expected behavior needs oracles and assertions matched to each dimension.
- RAG tests must separate retrieval, context assembly, and generation.
- Tool tests must verify proposals, arguments, authorization, execution results, and final answers.
- Memory tests must preserve multi-turn order and tenant/session isolation.
- Spring AI supplies `ChatClient`/`ChatModel` and `Evaluator` for adapters; dataset runners and regression oracles are built at the application/test layer.
- Regression suites differ from held-out benchmarks; cases used for tuning must not be reported as independent tests.
- Non-determinism must be measured and classified; evaluator/infra failures must never count as `PASS`.
- CI gates must distinguish `FAIL`, `INCONCLUSIVE`, `INFRA_FAILURE`, and `FLAKY`.
- Dataset versions, provenance, owners, and change logs keep regression cases maintainable long-term.

A bug is truly guarded only once there is a reproducible test, assertions proving proper behavior, and continuous execution in the software change pipeline. Every confirmed defect becomes part of the system's testing memory, sparing the team from re-learning the same lesson on every upgrade.

## References

- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient`, prompts, advisors, and `ChatModel` integration.
- [Spring AI Reference — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, `RelevancyEvaluator`, and `FactCheckingEvaluator`.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): observations, metrics, and traces for AI operations.
- [JUnit 5 User Guide — Parameterized Tests](https://junit.org/junit5/docs/current/user-guide/#writing-tests-parameterized-tests): running the same test logic across multiple inputs/cases.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): spans, attributes, events, and trace context for investigating interactions.
