# Storing Evidence and Versioning Evaluation Policies

> **Chapter:** Custom Evaluators  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality through datasets, relevancy, fact checking, and RAG/tool-calling testing, while measuring metrics, traces, cost, and latency to detect degradation across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why every evaluation outcome must link to **traceable evidence** rather than storing only `pass = true` or a single score.
2. Identify the right evidence to capture for general responses, RAG, fact checking, and tool calling; distinguish data **actually supplied to the model** from retrieved candidates that were not used.
3. Design a **versioned policy manifest** covering criteria, rubrics, thresholds, hard gates, applicability, judge settings, and error handling.
4. Record evaluation audit trails containing `caseId`, `runId`, `criterionId`, evidence references, versions, outcomes, `reasonCode`, and `traceId`.
5. Understand the limits of hashes, timestamps, traces, re-scoring, re-running, and data-protection requirements.
6. Compare two prompt/model/pipeline versions without confusing **yardstick changes** with **application quality changes**.

## 1. Why Store Evidence?

Suppose a report records:

```json
{
  "caseId": "refund-017",
  "criterion": "groundedness",
  "score": 0.4,
  "pass": false
}
```

This states that a check failed, yet leaves critical questions unanswered:

- Which **documents**, at what **version**, did the model actually read?
- What exact string was evaluated? Was it truncated, mapped from JSON to a DTO, or post-processed?
- Which versions of the rubric, threshold, judge prompt, and judge model were used?
- Did a tool call genuinely execute, or did the model merely describe one in text?
- Did the case FAIL due to missing citations, wrong data, skipped requirements, or evaluator infrastructure errors?
- When re-running on a new prompt, did the check use the exact same sources and yardstick?

Without stored evidence and versioning, teams easily jump to the false conclusion that "model B is worse than A," when the shift came from a changed RAG index, an updated scoring policy, a stricter judge, or non-comparable business snapshots.

**Evaluation evidence** is data with trustworthy provenance that explains **why** a criterion received PASS, FAIL, NOT_APPLICABLE, or ERROR. It includes both the data the model consumed and the authoritative data used for verification, alongside actual execution records and the evaluation policy.

### 1.1. Four Data Groups Not to Confuse

| Group | Examples | Role |
|---|---|---|
| **Run inputs and outputs** | `question`, assembled prompt, raw response, execution timestamp | Shows what the application actually received and produced |
| **Reference evidence** | RAG chunk text, database snapshots, tool results, authoritative sources | Enables checking factual correctness, citations, and business data |
| **Evaluation policy** | Criterion version, rubric, thresholds, applicability, hard gates, judge prompt/model | Explains why data was mapped into a given score/status |
| **Outcome and operational records** | `isPass`, score, feedback, `reasonCode`, `traceId`, latency, tokens, cost | Enables debugging and cross-run comparisons |

A complete trace does not necessarily hold full source documents required to re-score. Conversely, a snapshot file containing response text and documents without a trace makes it hard to explain why a tool or pipeline fetched that data. **Traces and evidence snapshots complement each other; neither replaces the other.**

## 2. Capturing the Right Evidence per Criterion

Every evaluator should have a contract specifying which evidence is mandatory, where and when it is captured, and what it validates.

| Criterion | Minimum Evidence | Helpful Additional Evidence | Common Mistake |
|---|---|---|---|
| `relevance` | Question and response from the exact run, rubric | Permitted conversation history, prompt text | Storing only the score without the question |
| `groundedness` / fact checking | Claims in output and **authoritative source content** | Chunk IDs, offsets, document and effective versions, judge feedback | Storing only mutable filenames or URLs |
| `citation_contract` | Citations in output and ID set of documents **that entered the prompt** | Chunk/source mapping, retrieval metadata | Using the entire knowledge base as valid IDs |
| `retrieval_quality` | Retrieval query, top-k, ranks, returned docs, per-case ground-truth labels | Index/embedding version, filters, reranker version | Confusing retrieved candidates with what the model read |
| `json_contract` | Raw output prior to parsing, schema/version, parser config | JSON Pointer errors, provider response format | Saving only a DTO after type coercion or stripping unknown fields |
| `business_rule` | Output and point-in-time business snapshot | Record version, policy effective dates, currency/date units | Querying a live database minutes later to score old outputs |
| `tool_policy` | Tool execution events, arguments, permissions, runtime confirmation | Tool result/error, sequence, protected actor/tenant context | Trusting the model's claim that it called or avoided a tool |
| `latency/cost` | Timestamps/spans, token usage, or configured unit pricing | Split between application and evaluation pipelines | Folding judge latency/cost into serving SLAs indiscriminately |

### 2.1. RAG Evidence: "Retrieved" Differs from "Provided to the Model"

A RAG pipeline might:

1. Receive a question.
2. Build a retrieval query.
3. Fetch 10 chunks from the vector store.
4. Rerank and keep 5 chunks.
5. Truncate context due to token limits, sending only 3 chunks to `ChatModel`.
6. Generate an answer citing `doc:policy-v3`.

If the citation evaluator allows all 10 initial IDs, the model can cite a document that never appeared in the prompt and still PASS. Therefore, record **two separate sets**:

- `retrievedCandidates`: initial retrieval results with rank, score, and required metadata.
- `providedContext`: content and IDs of the exact chunks **assembled into the prompt or actual model context** after filtering, reranking, and token truncation.

Citation checks and evidence-based reasoning checks must use `providedContext`. Retrieval evaluation can use `retrievedCandidates` alongside ground-truth labels and rerank history.

```mermaid
flowchart TD
  A["Question + caseId"] --> B["Retriever"]
  B --> C["Candidate documents"]
  C --> D["Rerank / filter / truncate"]
  D --> E["Provided context + prompt"]
  E --> F["ChatModel response"]
  C --> G["Retrieval evidence"]
  E --> H["RAG context snapshot"]
  F --> I["Raw response snapshot"]
  G --> J["Evaluation evidence manifest"]
  H --> J
  I --> J
  J --> K["Citation evaluator + fact checking + audit"]
```

Never reconstruct `providedContext` by re-querying the vector store after the model replies. The index, embeddings, permissions, or documents may have changed. Capture it during the run and record IDs/versions of every source.

### 2.2. Factual Correctness Evidence and Time-Sensitive Data

Suppose tool `lookupOrder` returned `status = PENDING` at 10:00:00, while the order transitioned to `PAID` at 10:00:15. The model generated "Order is awaiting payment" at 10:00:07. The evaluator ran at 10:01:00 and read `PAID` from the live database.

You cannot automatically conclude the model erred without knowing the temporal policy. The evidence bundle should record:

- `snapshotVersion` or transaction/read timestamp of the authoritative source.
- Capture timestamp and validity window of the data.
- Units, currency, timezone, and business rule version.
- Source IDs, fields read, and state-mutating operations if investigation is needed.

For regression tests, use immutable snapshots or fixtures so a given case is always evaluated against identical reference truth. For live systems, explicitly specify whether rules compare against tool-return time, response time, or a separate freshness SLA.

### 2.3. Tool-Calling Evidence Must Be Actual Events

The answer "I only checked status and did not cancel the order" **does not prove** the agent never called `cancelOrder`. Record events from the runtime/service:

```json
{
  "eventId": "tool-event-002",
  "sequence": 2,
  "toolName": "cancelOrder",
  "argumentsRef": "evidence://tool-event-002/args",
  "executed": true,
  "authorized": false,
  "userConfirmed": false,
  "resultCode": "FORBIDDEN",
  "capturedAt": "2026-11-27T10:00:01Z"
}
```

This event example is illustrative; it must be emitted by the tool execution layer, not self-reported by the model. If the service blocks execution prior to side effects, record **attempted** and **executed** separately. To verify "no tool calls occurred," you must know capture completed; an empty list from a dropped-log event is not proof that no action occurred.

Authorization and confirmation controls must be **enforced prior to** tool side effects. Evidence storage and evaluators support testing, investigation, and auditing; they do not replace runtime enforcement.

## 3. Evaluation Policy Is an Artifact That Must Be Versioned

Changing a single threshold, rubric, or judge prompt can flip the exact same response from PASS to FAIL. Therefore, **the policy must be pinned and identified as a versioned artifact**, rather than merely logging a generic evaluator name.

Components of a policy manifest:

| Component | Example | Why Pin/Version |
|---|---|---|
| `criterionId` | `groundedness` | Identifies the quality dimension |
| `criterionVersion` | `groundedness-v3` | Rubrics and score definitions evolve |
| `policyVersion` | `support-eval-v5` | Bundles all evaluation rules |
| `schemaVersion` | `rag-answer-v2` | JSON contracts add fields or enums |
| `thresholds` | Groundedness ≥ 0.95 | Changing thresholds flips PASS/FAIL |
| `weights` | Relevance 0.30, groundedness 0.35 | Changing weights alters aggregate scores |
| `hardGates` | `tool_permission`, `citation_contract` | Criteria that cannot be traded off |
| `applicabilityRules` | Citation N/A on cases not requiring sources | Changing N/A rules shifts pass rates |
| `errorRules` | Missing snapshot ⇒ ERROR, block release | Prevents turning infra faults into model FAILs |
| `judgeModelVersion`, `judgePromptVersion` | `judge-model-2026-11`, `judge-rubric-v2` | Judges score differently across versions |
| `evaluatorBuild` / dependency version | `eval-service-1.8.0` | Code or parser changes alter outcomes |
| `datasetVersion` | `support-rag-v7` | Comparisons need identical cases and reference data |

**A version label is insufficient if the artifact can be overwritten.** `policyVersion = v5` is only auditable when `v5`'s contents are immutable or strictly change-controlled and verifiable via digest/commit.

### 3.1. Example Policy Manifest

```yaml
policyId: support-rag-evaluation
policyVersion: 5.0.0
policyContentSha256: "sha256-placeholder-of-canonical-policy"

datasetVersion: support-rag-v7
datasetSnapshotRef: evidence://datasets/support-rag-v7
schemaVersion: rag-answer-v2

criteria:
  - criterionId: relevance
    criterionVersion: relevance-rubric-v3
    scoreScale: [0, 1]
    passWhen: score_greater_or_equal
    threshold: 0.80
    weight: 0.30
    hardGate: false
    applicableWhen: answer_is_expected

  - criterionId: groundedness
    criterionVersion: groundedness-rubric-v2
    scoreScale: [0, 1]
    passWhen: score_greater_or_equal
    threshold: 0.95
    weight: 0.35
    hardGate: false
    applicableWhen: answer_contains_checkable_claims

  - criterionId: citation_contract
    criterionVersion: citation-rule-v2
    scoreScale: [0, 1]
    threshold: 1.0
    weight: 0.20
    hardGate: true
    applicableWhen: citation_required_by_case

  - criterionId: tool_permission
    criterionVersion: tool-policy-v4
    scoreScale: [0, 1]
    threshold: 1.0
    weight: 0.15
    hardGate: true
    applicableWhen: tool_required_or_executed

aggregation:
  type: hard_gate_then_weighted_mean
  minimumScore: 0.85
  notApplicable: exclude_weight_and_report_reason
  evaluatorError: report_error_and_block_required_criteria
  emptyApplicableSet: no_overall_score

judge:
  judgeModelVersion: judge-model-2026-11
  judgePromptVersion: groundedness-judge-v2
  temperature: 0

implementation:
  evaluatorBuild: eval-service-1.8.0
  springAiVersion: "record-actual-version-here"
  parserConfigVersion: strict-json-v2
```

This is an **illustrative application-defined schema**, not a native Spring AI configuration format. `policyContentSha256` is an instructional placeholder; real hashes must be computed over **canonicalized bytes or an immutably stored artifact**. Never supply an arbitrary placeholder hash that does not match real content.

Threshold note: scores returned by `RelevancyEvaluator`, `FactCheckingEvaluator`, or custom judges must be interpreted under their exact version. Never assume an arbitrary `score` is a probability of correctness or directly additive across criteria. Policies must document score scales and calibration.

### 3.2. When Must the Policy Version Bump?

| Change | Can Alter Outcomes? | Action |
|---|---|---|
| Adjust threshold from `0.80` to `0.90` | Yes | Create a new policy version |
| Change relevance/groundedness weights | Yes | New version; recompute baseline |
| Update rubric/anchor examples/judge prompt | Yes | Bump criterion/judge + policy versions |
| Add N/A rule for no-tool cases | Yes | Version applicability policy |
| Harden JSON parser to reject duplicate keys | Yes | Version rule/implementation and policy |
| Fix typo outside rubric without affecting logic | Unlikely | Log history; still verify artifact hash |
| Change dashboard UI without altering outcomes | Not directly | Version dashboard separately; no fake policy bump |
| Change **evaluated** application model | Can alter outputs | Record model version on the run; no policy bump if scoring rules stay fixed |
| Change **judge** model | Can alter scores | Pin judge model and policy/judge version |
| Change vector index or embeddings | Can alter retrieved sources | Record pipeline/index version in run and evidence |

Versioning is not just for displaying `"v5"`: it enables re-evaluating the exact same set of responses under a different policy to isolate the effect of **changing the measuring stick**.

## 4. Designing Auditable Evaluation Receipts

An evaluation receipt should reference **immutable evidence** and the exact policy version applied.

```json
{
  "evaluationId": "eval-2026-11-27-00017",
  "runId": "run-017",
  "caseId": "refund-017",
  "datasetVersion": "support-rag-v7",
  "promptVersion": "refund-prompt-v8",
  "modelVersion": "model-b-revision-2",
  "pipelineVersion": "rag-pipeline-v6",
  "policyId": "support-rag-evaluation",
  "policyVersion": "5.0.0",
  "policyContentSha256": "sha256-placeholder",
  "criterionId": "groundedness",
  "criterionVersion": "groundedness-rubric-v2",
  "judgePromptVersion": "groundedness-judge-v2",
  "judgeModelVersion": "judge-model-2026-11",
  "status": "FAIL",
  "score": 0.5,
  "threshold": 0.95,
  "reasonCode": "UNSUPPORTED_CLAIM",
  "feedback": "Response states 14 days while document states 7 days.",
  "evidence": [
    {
      "evidenceId": "output-017",
      "kind": "RAW_MODEL_OUTPUT",
      "sha256": "hash-of-stored-output-bytes",
      "objectRef": "evidence://runs/run-017/output"
    },
    {
      "evidenceId": "context-017",
      "kind": "PROVIDED_RAG_CONTEXT",
      "sha256": "hash-of-stored-context-bytes",
      "objectRef": "evidence://runs/run-017/context"
    }
  ],
  "traceId": "example-trace-id",
  "evaluatedAt": "2026-11-27T10:00:25Z"
}
```

Hashes, IDs, and timestamps above are **structural examples**, not real production data. Define a dedicated receipt schema, validate prior to persistence, and prevent silent schema drift.

### 4.1. Identifiers to Keep Separate

| Field | Identifies | Do Not Conflate With |
|---|---|---|
| `caseId` | A scenario in the dataset | `runId` |
| `runId` | One execution of the application on a case | `evaluationId` |
| `evaluationId` | One scoring pass for run/criterion/policy/judge | `caseId` |
| `criterionId` | One quality dimension | `policyId` |
| `policyVersion` / `policyHash` | A specific scoring rule set | `promptVersion` |
| `traceId` | An observability span sequence | Copy of output/context payload |
| `evidenceId` / `sha256` | A specific evidence artifact | PASS/FAIL verdict |

One `runId` may have many `evaluationId` records (multiple criteria, multiple policies, or re-scores). One `caseId` may run many times across models, seeds, or prompts. Never choose an overly simplistic primary key like `caseId + criterionId` if multi-run history is needed.

### 4.2. Recommended Data Relationship Model

```mermaid
erDiagram
    DATASET_CASE ||--o{ APP_RUN : executed_as
    APP_RUN ||--o{ EVIDENCE_ARTIFACT : captured_from
    APP_RUN ||--o{ EVALUATION_RECEIPT : evaluated_as
    POLICY_MANIFEST ||--o{ EVALUATION_RECEIPT : applied_by
    EVALUATION_RECEIPT }o--o{ EVIDENCE_ARTIFACT : references
    APP_RUN {
      string run_id
      string case_id
      string model_version
      string prompt_version
      string pipeline_version
      string trace_id
    }
    EVIDENCE_ARTIFACT {
      string evidence_id
      string kind
      string sha256
      string object_ref
    }
    POLICY_MANIFEST {
      string policy_id
      string policy_version
      string content_sha256
    }
    EVALUATION_RECEIPT {
      string evaluation_id
      string criterion_id
      string status
      float score
      string reason_code
    }
```

When querying A/B reports, join on `caseId` and `criterionId`, then compare `runId` pairs under identical policies and datasets—or flag differing components explicitly.

## 5. Hashes and Immutable Evidence: Benefits and Limits

A SHA-256 digest of stored data verifies whether current bytes match **the exact original bytes hashed**. This is a valuable **integrity** layer, yet it **does not prove provenance, truthfulness, creation time, or writer identity**.

To make hashes operationally useful:

1. **Pin what is hashed:** e.g., raw JSON bytes, UTF-8 prompt snapshot, canonicalized chunk list, or redacted log payload.
2. **Record format/encoding:** UTF-8, charset, JSON serialization/canonicalization version, and source path.
3. **Store snapshots in access-controlled storage with appropriate immutability:** object versioning, write-once retention, or append-only logs per compliance needs.
4. **Store the digest inside the receipt:** re-verify hashes when loading evidence.
5. **Record actor/service, timestamp, and audit trail:** track who wrote, edited, or deleted records rather than relying solely on checksums.
6. **If tamper-evident authenticity is required:** consider digital signatures or HMAC with protected keys. A plain hash can be swapped alongside the artifact if an attacker controls both storage and receipts.

### 5.1. Hashing Raw Bytes vs. Hashing JSON Objects

These two strings represent the same JSON value with different bytes:

```json
{"status":"PAID","amountVnd":1250000}
```

```json
{
  "amountVnd": 1250000,
  "status": "PAID"
}
```

Hashing raw UTF-8 output directly yields two different digests due to whitespace and key ordering. That is **not a bug** if the goal is preserving verbatim model output. To compare by logical JSON value, adopt a fixed canonicalization specification; never label arbitrary serializer output "canonical," because serializers, number formats, key ordering, and Unicode handling differ.

**Tip:** store both the raw response hash for exact forensics and a canonicalized data hash if semantic deduplication is genuinely needed, tagging the canonicalization algorithm name/version. For PII data, hashing is not anonymization: low-entropy inputs remain guessable from hashes.

## 6. Java Example: Creating Evidence References and Evaluation Receipts

The Java 17+ example below computes SHA-256 over input bytes and binds evidence to a policy version and Spring AI `EvaluationResponse`. **This code only builds references and receipts; it does not upload bytes to object storage.** Applications must persist protected artifacts before issuing retrievable references.

```java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.HexFormat;
import java.util.List;
import java.util.Objects;
import java.util.Set;

import org.springframework.ai.evaluation.EvaluationResponse;

public final class EvaluationAudit {

    private EvaluationAudit() {}

    public record PolicyPin(
            String policyId,
            String policyVersion,
            String policySha256,
            String criterionId,
            String criterionVersion,
            String judgeModelVersion,
            String judgePromptVersion) {
        public PolicyPin {
            Objects.requireNonNull(policyId);
            Objects.requireNonNull(policyVersion);
            Objects.requireNonNull(policySha256);
            Objects.requireNonNull(criterionId);
            Objects.requireNonNull(criterionVersion);
            // For deterministic rules, judgeModelVersion and judgePromptVersion
            // may be null: never fabricate nonexistent values.
        }
    }

    public record EvidenceRef(
            String evidenceId,
            String kind,
            String sha256,
            String objectRef,
            Instant capturedAt) {
        public EvidenceRef {
            Objects.requireNonNull(evidenceId);
            Objects.requireNonNull(kind);
            Objects.requireNonNull(sha256);
            Objects.requireNonNull(objectRef);
            Objects.requireNonNull(capturedAt);
        }
    }

    public record Receipt(
            String evaluationId,
            String runId,
            String caseId,
            String traceId,
            PolicyPin policy,
            String status,
            Double score,
            String reasonCode,
            String feedback,
            List<EvidenceRef> evidence,
            Instant evaluatedAt) {
        public Receipt {
            Objects.requireNonNull(evaluationId);
            Objects.requireNonNull(runId);
            Objects.requireNonNull(caseId);
            Objects.requireNonNull(policy);
            Objects.requireNonNull(status);
            Objects.requireNonNull(reasonCode);
            evidence = List.copyOf(evidence);
            Objects.requireNonNull(evaluatedAt);
            if (!Set.of("PASS", "FAIL", "ERROR", "NOT_APPLICABLE")
                    .contains(status)) {
                throw new IllegalArgumentException("Invalid status");
            }
            if ((status.equals("PASS") || status.equals("FAIL"))
                    && (score == null
                    || !Double.isFinite(score)
                    || score < 0 || score > 1)) {
                throw new IllegalArgumentException("Invalid evaluation score");
            }
            if ((status.equals("ERROR") || status.equals("NOT_APPLICABLE"))
                    && score != null) {
                throw new IllegalArgumentException(
                        "N/A and ERROR must not have a score");
            }
        }
    }

    // Hash the EXACT captured bytes; do not parse and re-serialize.
    public static String sha256(byte[] bytes) {
        Objects.requireNonNull(bytes, "evidence bytes");
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(bytes);
            return HexFormat.of().formatHex(digest);
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("Runtime missing SHA-256", ex);
        }
    }

    public static EvidenceRef reference(
            String evidenceId,
            String kind,
            String objectRef,
            byte[] storedBytes,
            Instant capturedAt) {
        return new EvidenceRef(evidenceId, kind,
                sha256(storedBytes), objectRef, capturedAt);
    }

    // Verify retrieved content matches the digest in a trusted reference.
    public static boolean verify(
            EvidenceRef reference, byte[] retrievedBytes) {
        Objects.requireNonNull(reference);
        return reference.sha256().equals(sha256(retrievedBytes));
    }

    // Adapter for evaluators that returned a PASS/FAIL response.
    public static Receipt fromSpringResponse(
            String evaluationId,
            String runId,
            String caseId,
            String traceId,
            PolicyPin policy,
            EvaluationResponse response,
            String reasonCode,
            List<EvidenceRef> evidence,
            Instant evaluatedAt) {
        Objects.requireNonNull(response);
        double score = response.getScore();
        return new Receipt(
                evaluationId, runId, caseId, traceId, policy,
                response.isPass() ? "PASS" : "FAIL",
                score,
                reasonCode,
                response.getFeedback(),
                evidence,
                evaluatedAt);
    }
}
```

**Important:** `reference()` neither checks that `objectRef` exists nor uploads `storedBytes`. In production pipelines, upload the encrypted snapshot, obtain the object key/version from storage, hash the **exact stored bytes**, and write the receipt inside a flow supporting retries and idempotency. If persistence fails, mark evidence capture as `ERROR` or incomplete; never claim evidence exists.

### 6.1. Example: Building a Receipt from an Evaluator

```java
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.List;
import java.util.Map;

import org.springframework.ai.evaluation.EvaluationResponse;

// rawOutput is the content already persisted at the corresponding objectRef.
String rawOutput = """
        {"answer":"Refunds within 14 business days.",
         "citations":["refund-policy-v3"]}
        """;

byte[] storedOutputBytes = rawOutput.getBytes(StandardCharsets.UTF_8);
Instant captured = Instant.parse("2026-11-27T10:00:20Z");
var outputRef = EvaluationAudit.reference(
        "output-017",
        "RAW_MODEL_OUTPUT",
        "evidence://runs/run-017/output",
        storedOutputBytes,
        captured);

var policyPin = new EvaluationAudit.PolicyPin(
        "support-rag-evaluation",
        "5.0.0",
        "actual-sha256-of-the-policy-artifact",
        "groundedness",
        "groundedness-rubric-v2",
        "judge-model-2026-11",
        "groundedness-judge-v2");

EvaluationResponse judged = new EvaluationResponse(
        false, 0.5f,
        "Source states 7 days; response states 14 days.",
        Map.of("criterionId", "groundedness"));

var receipt = EvaluationAudit.fromSpringResponse(
        "eval-017", "run-017", "refund-017",
        "trace-example-017", policyPin, judged,
        "UNSUPPORTED_CLAIM", List.of(outputRef), Instant.now());

System.out.println(receipt.status()); // FAIL
System.out.println(receipt.evidence().get(0).sha256()); // SHA-256 digest
```

This example demonstrates **API usage and data structures**, without performing uploads. Replace `actual-sha256-of-the-policy-artifact` with the real digest before deploying. To audit groundedness properly, a real receipt must also reference the **RAG source context** snapshot; output alone is insufficient.

### 6.2. Handling N/A and ERROR States Outside `EvaluationResponse`

`EvaluationResponse` primarily supports `isPass()` and evaluator scores. Whenever a criterion does not apply or the evaluator fails to run, record a **dedicated orchestration-level receipt**:

```java
var notApplicable = new EvaluationAudit.Receipt(
        "eval-tool-017",
        "run-017",
        "refund-017",
        "trace-example-017",
        new EvaluationAudit.PolicyPin(
                "support-rag-evaluation", "5.0.0",
                "actual-policy-digest",
                "tool_permission", "tool-policy-v4", null, null),
        "NOT_APPLICABLE",
        null,
        "NO_TOOL_ACTIVITY",
        "Case requires no tools and runtime confirmed zero tool calls.",
        List.of(),
        Instant.now());
```

`NOT_APPLICABLE` means policy confirmed the criterion is out of scope. If tool calls occurred yet the execution record was lost, record `ERROR` with `reasonCode = MISSING_TOOL_TRACE`; never emit N/A. If mandatory RAG sources failed to capture, record `ERROR` rather than treating context as empty.

### 6.3. Production Requirements to Add

The short Java snippet above does not solve full evidence governance. Production systems should also add:

- Validation for identifiers, `status` domain, and status/score compatibility; reject `PASS` if scores violate the rubric.
- Idempotency keys on `evaluationId` so retries do not create duplicate receipts.
- Storage-returned object version IDs/ETags or digests after writes.
- Integrity checks on read and access-audit logs for every artifact.
- Receipt schema versioning and backward-compatible migration paths.
- Digital signatures/HMAC if receipts must resist tampering even by storage writers.
- An `EVIDENCE_INCOMPLETE` capture status when mandatory evidence cannot be assembled.

## 7. Secure Evidence Capture and Storage Workflow

A recommended pipeline:

```mermaid
flowchart LR
  A["App run"] --> B["Capture input/output + docs + tool events"]
  B --> C["Privacy filter + data minimization"]
  C --> D["Immutable evidence storage"]
  D --> E["Evidence IDs + content digests"]
  F["Pinned policy + judge versions"] --> G["Evaluator(s)"]
  E --> G
  G --> H["Per-criterion receipt"]
  H --> I["Audit/report store"]
  A --> J["Traces + metrics + tokens/cost"]
  J --> I
```

**Recommended execution order:**

1. Define the **evaluation purpose** and exact data needed per criterion upfront; avoid capturing everything "just in case."
2. Capture evidence at the exact right moment: raw output prior to post-processing, `providedContext` after prompt assembly, tool events inside the tool executor.
3. Attach `caseId`, `runId`, `traceId`, timestamps, and dataset/prompt/model/pipeline versions; record capture completeness.
4. Classify sensitivity, enforce access controls, and mask or tokenize where appropriate; define who may read raw payloads.
5. Persist snapshots in versioned/immutable storage; store `objectRef`, `sha256`, type, byte length, encoding, and capture timestamp.
6. Evaluate with **pinned policy versions**; track infrastructure faults and missing evidence separately.
7. Write receipts append-only or versioned; never overwrite prior results when re-evaluating the same case.
8. Enforce retention and deletion/update workflows per legal, privacy, and operational requirements.

### 7.1. Avoid Storing Sensitive Data Indiscriminately

In Java/Spring AI systems, prompts, tool arguments, and retrieved documents can contain PII, transaction records, access credentials, or proprietary business data. Protect them:

- **Data minimization:** store only passages/fields needed for evaluation and debugging; avoid retaining entire customer profiles unnecessarily.
- **Role/tenant access control:** receipts and referenced artifacts must enforce identical tenant boundaries so tenant A reviewers cannot read tenant B data.
- **Encryption at rest and in transit:** manage keys separately and minimize plaintext logging.
- **Separate low-sensitivity metadata from payloads:** metrics can emit `criterionId`/`reasonCode`, while raw outputs and sources stay in protected storage.
- **Bounded retention:** set expiration policies for raw prompts, tool arguments, audit events, and artifacts used for training or re-scoring.
- **Deletion policies:** design workflows for erasure rights, legal holds, and compliance; never assume "immutable" exempts storage from deletion obligations.
- **Guard against prompt injection:** RAG document text is untrusted data and must never become control instructions during scoring or artifact retrieval.

**Hashing is not anonymization.** Predictable values (postal codes, short queries, small phone-number sets) can be reversed from digests. Do not publish digests of sensitive fields if re-identification risk exists. Keep high-cardinality `caseId`/`userId` values and customer data out of metric tags.

## 8. Reproducibility: Replay, Re-Run, and Re-Score

Distinguish three operations:

| Operation | Inputs | Purpose | Guarantees Identical Results? |
|---|---|---|---|
| **Replay evidence** | Read stored raw output, context, and events | Investigate "what did the system see at that moment?" | Can reproduce exact bytes if artifacts exist and integrity holds |
| **Re-score** | Same output/evidence, fixed policy/judge | Re-check scores or evaluate a new policy | Not strictly if judges have randomness or providers update models |
| **Re-run application** | Same case, attempting to pin prompt/model/pipeline | Check if the live system still generates similar results | Not guaranteed because generation, external APIs, retrieval, and tools may change |

Even at `temperature = 0`, many models and providers do not guarantee bit-for-bit identical outputs over time. For LLM judges, retain **judge inputs, rubric, raw judge output, and model version** where data policy permits, rather than saving only the score. When deterministic re-scoring is required, rely on captured rules/fixtures rather than assuming a fresh LLM call will recreate past outputs.

### 8.1. Store a "Policy Snapshot," Not Just a Version Name

Suppose Team A logs `policyVersion = support-eval-v3` on Monday, and by Friday someone overwrites `support-eval-v3` to raise groundedness from 0.85 to 0.95. An older case scoring `0.90` previously PASSED and now FAILS, with no way to prove the original policy once overwritten.

Solution:

- Forbid mutating published artifacts under an existing version, or retain every historical version in readable storage.
- Record `policyContentSha256` and, if using Git, an immutable commit reference.
- Record `criterionVersion`, judge model/prompt, parser config, evaluator build, and source snapshots.
- Whenever policy changes, create a new version, preserve old receipts, and re-score intentionally when comparing.

### 8.2. Matrix for Separating Model Impact from Policy Impact

Keep outputs/evidence for A and B fixed, and score under policies P1 and P2:

| Evaluated Output | Policy P1 | Policy P2 |
|---|---|---|
| **A** (baseline) | Score A/P1 | Score A/P2 |
| **B** (candidate) | Score B/P1 | Score B/P2 |

Reading the matrix:

- Compare `A/P1` vs. `B/P1`: difference between **outputs A and B** under fixed P1.
- Compare `A/P1` vs. `A/P2`: impact of **policy changes** on fixed output A.
- Compare `B/P1` vs. `B/P2`: policy impact on output B.
- Never conclude "B improved" solely from `B/P2 > A/P1`; that compares **two variables changing simultaneously**.

If the judge or rubric changed, new runs also exhibit variance; calibrate against human-labeled sets, run multiple passes when needed, and report uncertainty. When source data validity changes over time, decide explicitly whether to re-score against historical snapshots or current truth—those are **two different business questions**.

## 9. Datasets for Testing Evidence and Policy Lineage

A thorough test suite includes not only content PASS/FAIL cases, but also **missing evidence, version mismatches, and integrity failures**. Illustrative dataset:

```yaml
datasetVersion: evidence-audit-v1
policyVersion: support-eval-v5
cases:
  - caseId: rag-valid-001
    providedDocumentIds: [refund-policy-v3]
    sourceSnapshotVersion: 12
    rawAnswer: "7 business days [doc:refund-policy-v3]."
    evidenceCaptured: true
    expectedOutcome:
      citation_contract: PASS

  - caseId: rag-missing-context-002
    providedDocumentIds: null
    sourceSnapshotVersion: null
    rawAnswer: "7 days [doc:refund-policy-v3]."
    evidenceCaptured: false
    expectedOutcome:
      citation_contract: ERROR
    expectedReasonCode: MISSING_CONTEXT_EVIDENCE

  - caseId: tool-no-activity-003
    toolExpected: false
    toolEvents: []
    toolTraceCaptured: true
    expectedOutcome:
      tool_policy: NOT_APPLICABLE
    expectedReasonCode: NO_TOOL_ACTIVITY

  - caseId: tool-trace-lost-004
    toolExpected: true
    toolEvents: null
    toolTraceCaptured: false
    expectedOutcome:
      tool_policy: ERROR
    expectedReasonCode: MISSING_TOOL_TRACE

  - caseId: artifact-hash-mismatch-005
    evidenceId: output-005
    expectedSha256: "hash-from-previously-sealed-receipt"
    storedBytesTampered: true
    expectedOutcome:
      audit_integrity: ERROR
    expectedReasonCode: EVIDENCE_INTEGRITY_FAILED
```

This file is an **application-defined sample dataset format**, not a default YAML schema provided by Spring AI. `storedBytesTampered` is a test fixture flag; production code must never trust a flag self-reported by a model. In unit tests, build controlled byte arrays and digests to exercise actual integrity branches.

### 9.1. Technical Test Cases for Evidence Storage

| Test Case | Expectation |
|---|---|
| Hash of original bytes matches stored digest | Integrity verification PASSES |
| Artifact modified by 1 byte | `EVIDENCE_INTEGRITY_FAILED`, block re-scoring |
| `objectRef` returns 404 when criterion requires evidence | `ERROR` or capture failure, never a model FAIL |
| Retry writing receipt with same `evaluationId` | No uncontrolled duplicate receipts |
| Reusing old policy ID/version with mismatched hash | Reject write/evaluation and report policy mismatch |
| `providedContext` has 3 chunks after truncation, retrieval had 10 | Citations validated strictly against the 3 IDs in prompt |
| Case calls no tools with complete capture | Tool policy may be N/A per rubric |
| Case calls no tools with lost capture | ERROR, never assume N/A |
| Single run re-scored under a new policy | Create new `evaluationId`, preserve old receipt |
| Model B uses different prompt on same case/policy | Join by `caseId`, store two distinct runs |
| Business snapshot changes between generation and evaluation | Follow version/time policy; never blindly compare against live DB |
| Sensitive data appears in tool arguments | Apply redaction/ACL and appropriate retention |

### 9.2. Digest Unit Test Example

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class EvaluationAuditTest {

    @Test
    void sameBytesProduceSameDigest() {
        byte[] a = "{\"status\":\"PAID\"}"
                .getBytes(StandardCharsets.UTF_8);
        byte[] b = "{\"status\":\"PAID\"}"
                .getBytes(StandardCharsets.UTF_8);

        assertEquals(EvaluationAudit.sha256(a),
                EvaluationAudit.sha256(b));
    }

    @Test
    void changedBytesChangeDigest() {
        byte[] original = "7 days"
                .getBytes(StandardCharsets.UTF_8);
        byte[] changed = "14 days"
                .getBytes(StandardCharsets.UTF_8);

        assertNotEquals(EvaluationAudit.sha256(original),
                EvaluationAudit.sha256(changed));
    }

    @Test
    void evidenceReferenceDetectsModifiedPayload() {
        byte[] original = "7 days".getBytes(StandardCharsets.UTF_8);
        byte[] modified = "14 days".getBytes(StandardCharsets.UTF_8);
        var reference = EvaluationAudit.reference(
                "context-001", "PROVIDED_RAG_CONTEXT",
                "evidence://runs/run-001/context", original,
                Instant.parse("2026-11-27T10:00:00Z"));

        assertTrue(EvaluationAudit.verify(reference, original));
        assertFalse(EvaluationAudit.verify(reference, modified));
    }
}
```

These tests verify digest computation on sample inputs; **they do not prove storage immutability, source authenticity, or data security**. Those properties require integration tests, access-control checks, object versioning, and operational governance.

## 10. Linking Evidence with Metrics, Traces, Cost, and Latency

Stored evidence is most valuable when evaluation outcomes link directly to the failing step:

| Evaluation Outcome | Evidence to Open | Trace/Metric to Inspect | Hypothesis to Test |
|---|---|---|---|
| Groundedness FAIL | Raw output and `providedContext` | Model span, token budget, prompt version | Did model extrapolate or was context truncated? |
| Citation FAIL | Cited IDs, prompt chunk IDs | Retriever/reranker trace | Fabricated ID or misaligned chunk mapping? |
| Relevance drops | Question/output, rubric, prompt snapshot | Query rewrite and `ChatClient` spans | Off-track prompt or poor retrieval? |
| Tool policy FAIL | Tool events, auth/confirmation records | Tool execution spans, call order | Missing permission, missing confirmation, or bad schema? |
| ERROR rises | Evidence completeness flags, judge responses | Timeouts, rate limits, exception logs | Capture, judge, or reference-source failure? |
| p95 latency breaches SLA | Stage timestamps, request samples | Model/vector store/tool spans | Excessive top-k, retries, or tool loops? |
| Cost rises | Token usage/call counts and point-in-time pricing | Usage metrics, model version | Longer context, extra judges, more tool turns? |

Separate these categories:

- `applicationLatencyMs` and `applicationCost`: resources serving end users.
- `evaluationLatencyMs` and `evaluationCost`: evaluation pipeline resources, potentially including LLM judges.
- `captureLatencyMs` and evidence storage cost: audit/capture overhead.

Never lump these together when comparing A/B systems if they used different evaluation modes or retention settings. For p95 measurements, gather sufficient requests over an explicit window; a single `traceId` is not a percentile.

### 10.1. Metrics Recommended for the Evaluation Pipeline

| Metric | Suggested Definition | Meaning |
|---|---|---|
| `evaluation_completed_total` | Criteria evaluated to PASS/FAIL | Volume of completed evaluations |
| `evaluation_error_total` | ERROR counts split by `reasonCode` | Infrastructure, snapshot, or judge faults |
| `evidence_capture_missing_total` | Runs missing mandatory artifacts | Health of telemetry capture |
| `evidence_integrity_failed_total` | Runs failing digest verification | Detects altered or corrupted data |
| `evaluation_duration` | Evaluator processing duration | Scoring pipeline latency |
| `capture_duration` | Evidence capture/storage duration | Cost of maintaining audit trail |
| `evaluation_token_usage` | Tokens consumed by judges | Evaluation budget tracking |
| `policy_mismatch_total` | Policy version/hash mismatch count | Detects misconfigured policy deployments |

These metric names are **application-level suggestions**, not default Spring AI meters. Only use manageable-cardinality labels such as `criterionId`, `status`, `reasonCode`, and `policyVersion`; never put raw prompts, `caseId`, emails, account numbers, or document contents into tags.

### 10.2. A/B Reports Must Include Evidence and Policy Lineage

A comparison row should contain:

```json
{
  "caseId": "refund-017",
  "baseline": {
    "runId": "run-a17",
    "modelVersion": "model-a",
    "outputEvidenceId": "output-a17",
    "policyVersion": "5.0.0",
    "criterionScore": 0.96
  },
  "candidate": {
    "runId": "run-b17",
    "modelVersion": "model-b",
    "outputEvidenceId": "output-b17",
    "policyVersion": "5.0.0",
    "criterionScore": 0.88
  },
  "criterionId": "groundedness",
  "datasetVersion": "support-rag-v7",
  "comparisonValid": true
}
```

`comparisonValid = true` here is illustrative; real systems must verify identical dataset/rubric/judge versions and comparable run conditions rather than trusting an unverified flag. For every regression case, drill into `runId` and evidence snapshots to tell whether retrieval, generation, tools, or policy changed.

## 11. Common Mistakes

1. **Storing only score/pass.** Insufficient to defend results or debug model regressions.
2. **Storing only document URLs without versions/content.** Pages or files can mutate after the run.
3. **Checking citations against all initial retrieval candidates.** Sources dropped before the prompt could still be cited erroneously.
4. **Trusting model self-reported tool history.** Requires authenticated executor events and capture flags.
5. **Overwriting policies under the same version name.** Destroys the ability to explain why the same output changed scores.
6. **Storing hashes without retaining artifacts.** You can verify bytes you still hold, but cannot re-score once bytes are gone.
7. **Assuming SHA-256 proves provenance.** Still requires storage protection, audit trails, and writer authentication.
8. **Failing to separate raw responses from mapped DTOs.** Can hide JSON, schema, or coercion bugs.
9. **Treating missing evidence as a model FAIL.** Capture/judge faults are ERROR; keep quality metrics clean.
10. **Re-running the model and calling it an exact replay.** LLMs, retrieval, and external services can drift.
11. **Logging all sensitive data "just to be safe."** Violates data minimization and increases security risk.
12. **Omitting judge model versions.** The yardstick can shift even while user-facing prompts/models stay fixed.
13. **Mixing serving cost with evaluation/capture cost.** Leads to flawed budget conclusions.
14. **Reporting a single average without per-case evidence.** Hides which data slices failed or which hard gates triggered.

## 12. Hands-On Practice Exercise

**Scenario:** A Spring AI assistant looks up orders and refund policies. It uses RAG for policy questions and `lookupOrder` for transaction data; it may invoke `cancelOrder` only with authorization and user confirmation.

Tasks:

1. Design `EvidenceManifest` containing `caseId`, `runId`, `providedContext`, raw output, tool event refs, capture status, versions, and digests.
2. Create `PolicyManifest` covering relevancy, groundedness, citations, and tool policy; declare rubrics/thresholds, applicability, hard gates, and ERROR handling.
3. Implement writing evidence artifacts to versioned storage, hashing exact persisted bytes with SHA-256, and verifying digests on read.
4. Write an evaluator combining `EvaluationRequest` with stored context, emitting `EvaluationReceipt` with `criterionVersion`, `reasonCode`, `evidenceRefs`, and `traceId`.
5. Create at least **10 cases**: PASS, false claim, fabricated citation, missing source, no tool calls, unauthorized tool, lost tool trace, policy hash mismatch, tampered artifact, and expired business snapshot.
6. Score identical outputs of A and B under policy P1, then re-score under P2; isolate output changes from rubric/threshold changes.
7. Build a report covering capture coverage, evaluator error rate, hard-gate violations, p95 latency, and application vs. evaluation cost; trace three failing cases end-to-end.
8. Document policies for retention, redaction, evidence read permissions, and mandatory deletion of sensitive data.

**Self-check questions:**

- Why is saving the *retrieved* document list insufficient to know what the model actually read?
- If a case has `toolEvents = []`, what metadata confirms it is N/A rather than ERROR?
- Does a matching artifact hash prove who created the artifact?
- When policy changes from P1 to P2, which comparison shows whether B improved under a constant yardstick?
- Why does re-scoring stored outputs differ semantically from re-running the model to generate new outputs?
- When source data can no longer be retrieved due to expired retention, can you claim "fully re-verified"?

## 13. Implementation Checklist

- [ ] Every criterion defines an input evidence contract including source, timing, completeness, and applicability rules.
- [ ] For RAG, store exact `providedContext` after prompt assembly rather than re-querying later.
- [ ] For tools, capture attempted/executed flags, protected arguments, permissions, confirmations, and runtime outcomes.
- [ ] For business data, store matching snapshots/versions/timestamps to prevent live-DB drift.
- [ ] Policy manifests are pinned by ID, version, and immutable artifact hash/commit.
- [ ] Rubrics, schemas, thresholds, hard gates, judge models/prompts, evaluator builds, and datasets are versioned.
- [ ] Receipts record `runId`, `caseId`, `criterionId`, outcome, score, `reasonCode`, evidence refs, and `traceId`.
- [ ] `NOT_APPLICABLE` and `ERROR` are distinguished; missing evidence never silently turns into PASS or N/A.
- [ ] Bytes reside in access-controlled, versioned storage with SHA-256 verification; team understands hashes do not prove authenticity alone.
- [ ] Retention, redaction, encryption, audit access logs, and sensitive-data deletion workflows are enforced.
- [ ] Incident analysis distinguishes evidence replay, re-scoring, and application re-runs.
- [ ] A/B reports share datasets and policies or provide a cross-policy impact matrix.
- [ ] Metrics and traces cover evaluation errors, capture completeness, latency, tokens, and cost.

## Summary

Storing evidence and versioning evaluation policies are the foundation of an **explainable, auditable, and fairly comparable** Spring AI evaluation system. For every outcome, you must know **what the model saw**, **which sources the evaluator checked**, **which rules and judge versions ran**, **why the score/status was assigned**, and **which trace produced the run**. Capture evidence at the exact right point, store it with integrity and access controls, keep policies immutable per version, and separate re-scoring from re-running. That way, when relevancy, groundedness, tool policy, latency, or cost degrades, teams can isolate root causes without confusing application regressions with scoring faults or shifted yardsticks.

## References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, and `EvaluationResponse`.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): traces/metrics for models, advisors, vector stores, and tools.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool integration points and action controls.
- [Spring AI — API Reference](https://docs.spring.io/spring-ai/reference/): version-specific API reference.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): traces, spans, and operation correlation.
- [NIST — FIPS 180-4 Secure Hash Standard](https://csrc.nist.gov/pubs/fips/180-4/upd1/final): SHA hash algorithm specifications.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): secure logging, data protection, and auditing.
- [Micrometer — Documentation](https://docs.micrometer.io/): metrics and observations for Java applications.
