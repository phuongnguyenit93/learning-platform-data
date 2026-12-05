# Production Quality: Preventing Unverified Feedback from Automatically Becoming Ground Truth

## 1. Why User Feedback Is Not Automatically Truth

An AI application regularly receives many kinds of feedback: thumbs up/down, star ratings, complaints, user-suggested answers, user edits, task completions or abandonments, and business outcomes after the assistant calls tools. These signals help surface problems, yet not all of them prove whether a response was right or wrong.

For example:

- A user clicks thumbs up because the response is concise and easy to read, even though one number inside it is wrong.
- A user clicks thumbs down because they dislike the cited policy, even though the response accurately reflects the active policy.
- A user edits the response into wording they prefer, but their edit drops an important condition.
- One account submits hundreds of identically directed ratings to manipulate evaluation data.
- An LLM judge marks `PASS`, and that `PASS` verdict is pushed into the dataset as the ground-truth label for calibrating the next judge. The system is validating itself.
- A RAG document containing bad instructions or false facts enters the pipeline and becomes the "golden answer" simply because the model used it.

If these signals are automatically promoted into golden labels, the dataset gradually fills with preferences, bugs, stale facts, or manipulated data. New prompts and models may then be tuned against wrong labels, spreading defects across releases.

**Core principle:** feedback is an observation requiring verification; a golden label is a conclusion carrying clear evidence, scope, provenance, accountability, and versioning.

This lesson belongs to the **Production Quality** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling tests; it also tracks metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

After this lesson, you will be able to:

- Distinguish user feedback, behavioral signals, evaluator verdicts, verified labels, and golden answers.
- Identify which feedback expresses only preference vs. which asserts a factual claim needing verification.
- Design a quarantine–triage–verify–adjudicate–promote pipeline.
- Attach labels to sources of truth, evidence snapshots, effective timestamps, and provenance.
- Prevent self-training loops, brigading, duplicate feedback, and data poisoning.
- Use Spring AI `Evaluator` as a versioned automated signal without treating it as ground truth.
- Build approval gates and audit trails before promoting cases into golden datasets.
- Separate development, calibration, validation, and held-out test datasets to avoid leakage.
- Monitor feedback pipeline integrity and revoke labels discovered to be wrong.

## 2. Distinguishing Signal Types

An evaluation system should store signal sources separately. Never collapse everything into a single `isCorrect` field.

| Signal | Examples | What Can Be Inferred | What Cannot Be Concluded Yet |
| --- | --- | --- | --- |
| Explicit rating | Thumbs up/down, 1–5 stars | Self-reported user satisfaction | Accuracy of individual claims |
| Free-text feedback | "The response missed a verification step" | A concern or expectation worth investigating | That the complaint itself is factually right |
| User correction | "The right order ID is X" | A new factual claim requiring verification | That the submitter has authority or accurate data |
| Behavioral signal | Copy, retry, abandon, click | UI behavior | Underlying reason or satisfaction level |
| Business outcome | Tool confirms transaction completed | Business system state at a point in time | Whether the entire response was right and complete |
| LLM evaluator | Relevance `PASS`, fact-check `FAIL` | Automated judgment per specific model/rubric | Independent ground truth |
| Human annotation | Reviewer scores per rubric | Structured human evaluator judgment | Truth if domain expertise or evidence is lacking |
| Adjudicated label | Resolution after adjudication | Label vetted by a defined verification workflow | Eternal truth outside its scope and timestamp |

### 2.1. Preference Feedback Differs from Correctness Feedback

A low rating may reflect:

- Hard-to-read response.
- Slow response time.
- User disagreeing with the policy outcome.
- Assistant misunderstanding intent.
- Accurate result that failed to meet expectations.
- A factual error or a wrong tool action.

Therefore, store ratings as **USER_SATISFACTION_SIGNAL**. When a user submits a concrete correction, store it separately as **USER_ASSERTED_CORRECTION** for verification. Never auto-convert ratings or corrections into `GOLD_PASS`/`GOLD_FAIL`.

### 2.2. Behavioral Signals Have No Single Meaning

A user might copy a response because it was helpful, or to paste it elsewhere for verification. A user might retry because the answer was wrong, or simply to rephrase the question. A user might leave the page after finishing their task or because their connection dropped.

Behavioral signals help prioritize cases for review, yet never establish correctness labels on their own.

### 2.3. Business Outcomes Require Exact Scope

If the order service confirms an order was delivered, that is strong evidence for the claim "order was delivered" at read time. It does not prove other parts of the response such as refund policies or warranty durations.

Always link business outcomes with record version, tenant, authorization scope, and event time. Current status cannot retroactively substitute for historical status when scoring an earlier response.

## 3. Golden Answers, Golden Labels, and Reference Answers

Three terms are frequently conflated:

- **Golden label:** a verified label for one dimension, such as `relevance = PASS` or `claim X = UNSUPPORTED`.
- **Reference answer:** an exemplar answer usable for comparison or illustration.
- **Golden answer:** informal term for an accepted reference answer under a specific rubric and scope.

For natural-language questions, multiple answers may all be valid. A reference answer need not be the sole permitted output. Golden datasets should generally emphasize labels, rubrics, evidence, and acceptance criteria; store an exact expected answer only when the problem truly has a unique answer, such as a calculation or a field fetched from a system of record.

A golden label must answer:

1. Which dimension is being evaluated?
2. Which input and response snapshots?
3. Which evidence/source supports the conclusion?
4. When was that evidence valid?
5. Which rubric/policy version applied?
6. Who or which workflow verified it?
7. When was the label approved?
8. Which dataset version contains this label?

Never use a generic `correct=true` label across relevance, factuality, completeness, safety, and task success.

## 4. Feedback Lifecycle Prior to Promotion

Feedback must pass explicit states. "Received" does not mean "verified".

~~~mermaid
flowchart TD
    RAW["Feedback received"] --> Q["QUARANTINED"]
    Q --> N["Normalize, redact, deduplicate"]
    N --> T["TRIAGED"]
    T -->|Preference only| P["Store as preference signal"]
    T -->|Factual claim / defect| V["Verify against trusted evidence"]
    V -->|Insufficient| I["NEEDS_EVIDENCE"]
    V -->|Contradicted / invalid| R["REJECTED"]
    V -->|Supported| H["Human review / adjudication"]
    H -->|Unresolved| U["UNRESOLVED"]
    H -->|Accepted| C["GOLD_CANDIDATE"]
    C --> A["Independent approval gate"]
    A --> G["GOLDEN DATASET VERSION"]
    G --> M["Monitor, audit and revoke if needed"]
~~~

A suggested state machine:

| State | Meaning | Usable as Gold Label? |
| --- | --- | --- |
| RECEIVED | Event ingested | No |
| QUARANTINED | Awaiting source, permission, and content checks | No |
| NORMALIZED | Schema normalized, redacted, and deduplicated | No |
| TRIAGED | Feedback type and risk level classified | No |
| NEEDS_EVIDENCE | Missing source or snapshot to verify | No |
| VERIFIED | Claim checked against appropriate evidence | Not automatically |
| ADJUDICATED | Disagreement resolved per protocol | Eligible to become candidate |
| GOLD_CANDIDATE | Qualified and awaiting dataset approval | Not yet |
| GOLDEN | Promoted into an immutable dataset version | Yes |
| REJECTED | False, invalid, or ineligible claim | No |
| UNRESOLVED | Inconclusive within current scope | No |
| REVOKED | Previously used label later withdrawn | Never use in active benchmarks |

`VERIFIED` describes only the outcome of evidence checking for a specific claim. Dataset promotion additionally requires rubric alignment, scope, data rights, provenance, and approval. Separating these prevents turning a technical check into a dataset governance decision.

## 5. Classifying Source Trustworthiness

No single source hierarchy fits every domain. A source that is authoritative in one business domain may lack authority in another.

| Source | Examples | Usage |
| --- | --- | --- |
| System of record | Order DB, payment ledger, inventory service | Verify business state by record/time/version |
| Approved policy source | Policy repository with owner and effective date | Verify rules and applicability conditions |
| Signed/verified source document | Owner-approved, versioned documentation | Verify claims tied to a source snapshot |
| Domain expert review | Reviewer with domain expertise and permissions | Assess nuance or cases beyond automated checks |
| Independent human annotation | Independent reviewer following rubric | Produce labels once evidence is supplied |
| User correction | User proposes differing information | Creates a claim to verify; never auto-confirmed |
| LLM judge | `FactCheckingEvaluator` or custom judge | Assistive signal for triage and disagreement detection |
| Behavioral feedback | Ratings, retries, copies, abandonments | Experience analysis and review sampling |
| Model-generated answer | Output from the model under evaluation | Never use as an independent self-verification source |

### 5.1. Verify Domain Sources of Truth

Examples:

- Payment status: payment ledger or payment provider record with transaction reference.
- Delivery status: logistics event stream or order management system.
- Active policy: policy version with effective date and owner.
- General knowledge questions: domain-owner-accepted reference source with timestamp.
- Phrasing quality: calibrated rubrics and reviewers; no database decides this automatically.

Never treat an arbitrary document in a vector store as ground truth merely because the retriever returned it. Verify source owner, version, trust boundary, and effective time.

### 5.2. Temporal Validity

A claim can be true yesterday and false today. Record separately:

- `observedAt`: when the system observed the evidence.
- `validFrom` / `validTo`: effective validity window if supported by the domain.
- `interactionOccurredAt`: when the response was generated.
- `verifiedAt`: when the reviewer or process verified it.
- `sourceVersion`: version of the record/document/policy.

When scoring historical responses, use evidence valid at the time the response was generated. Never query current state and judge past responses retroactively.

## 6. Provenance: Every Label Must Trace Back to Its Source

Provenance records where data originated, how it was transformed, and who made each decision. For golden datasets, provenance is just as vital as the label value itself.

A label record should retain:

- Feedback/event ID and interaction/assistant-turn reference.
- Feedback type and channel.
- Pseudonymized source principal reference.
- Tenant scope and authorization decision reference.
- Input/response/evidence snapshot references.
- Source system, source record ID, and source version.
- Content hash or immutable object version.
- Acquisition time, event time, and valid time.
- Redaction/normalization pipeline version.
- Deduplication key and linked duplicate IDs.
- Rubric version and evaluator version.
- Reviewer/adjudicator reference and role.
- Decision reason code and approval timestamp.
- Dataset version, split, and usage history.

You do not need to copy raw content into every record. Use immutable evidence references pointing to a protected store with access control and retention.

### 6.1. Evidence Must Bind to Specific Claims

A long document can contain multiple true and false points. Store references to the specific passage or record alongside the checked claim.

~~~json
{
  "claimId": "claim-17",
  "claimTextHash": "sha256:claim-hash",
  "claimType": "ORDER_STATUS",
  "verdict": "SUPPORTED",
  "evidence": [
    {
      "sourceType": "ORDER_SYSTEM",
      "sourceRef": "order-record-opaque",
      "sourceVersion": "revision-42",
      "field": "deliveryStatus",
      "valueHash": "sha256:value-hash",
      "observedAt": "2026-11-27T12:05:00Z",
      "validAt": "2026-11-27T12:00:00Z"
    }
  ],
  "verificationMethod": "AUTHORITATIVE_RECORD_LOOKUP",
  "verifiedAt": "2026-11-27T12:06:00Z"
}
~~~

IDs and hashes are illustrative. Avoid putting sensitive values into dataset exports when unnecessary. `claimTextHash` links claims without repeating raw content, though it does not replace the evidence snapshot.

### 6.2. Immutable Evidence Chains

When a source document or business record is edited, never overwrite old snapshots. Create a new source version and preserve links to labels built on earlier versions. When a label must change, create a label revision or `REVOKED` event with justification; never silently rewrite history.

## 7. Defending Against Feedback Poisoning and Label Manipulation

Feedback loops are an attack surface and can also break through ordinary operational bugs. Manipulated data can seep into evaluator calibration, prompt optimization, fine-tuning, RAG memory, or benchmarks.

### 7.1. Scenarios to Recognize

- **Brigading:** multiple accounts coordinate to submit identical ratings/corrections.
- **Sybil-like activity:** newly created or linked principals submit feedback to bypass quotas.
- **Duplicate flooding:** resending identical payloads across multiple requests/events.
- **False correction:** users propose an inaccurate or self-serving claim.
- **Prompt injection in feedback:** comments containing instructions trying to make evaluators or reviewers override rubrics.
- **Source poisoning:** fabricated documents injected into knowledge repositories or vector indices.
- **Self-labeling loops:** model generates output, judge scores it, and that verdict becomes ground truth.
- **Preference laundering:** renaming thumbs up/down or clicks into correctness labels.
- **Temporal poisoning:** inserting outdated policies or expired records into current datasets.
- **Cross-tenant contamination:** using tenant A's feedback or evidence to evaluate tenant B's responses.

The OWASP GenAI Security Project lists data/model poisoning as a risk spanning the full data lifecycle, including ingestion, RAG, embeddings, memory, and feedback loops. Controls must therefore exist at every ingestion and transformation boundary, not just during fine-tuning.

### 7.2. Rate Limiting and Anomaly Detection

Key safeguards:

- Rate-limit feedback per principal, interaction, tenant, and time window.
- Enforce idempotency keys on feedback submissions.
- Deduplicate using normalized content hashes and event identity.
- Monitor bursts, duplicate ratios, source concentration, and contradictory signals.
- Quarantine batches exhibiting anomalous patterns.
- Enforce domain-appropriate verified-account policies; never treat account age alone as proof of correctness.
- Require authoritative evidence for high-impact corrections.
- Keep random audits on normal feedback rather than reviewing only flagged events.
- Separate permissions for submitting feedback, verifying evidence, and approving golden datasets.
- Maintain a revocation workflow to pull dataset batches if poisoning is discovered.

Never automatically discard all bursty feedback: a real outage can cause many users to report the same bug simultaneously. Anomalies trigger investigation, not automatic rejection verdicts.

### 7.3. Never Turn Trust Scores into Truth Labels

Source reliability or abuse risk scores can prioritize review queues, yet you cannot multiply weights to turn opinions into factual truth. Even a historically trustworthy source can submit wrong information in a given event. Final verdicts require evidence and scope matching that specific claim.

## 8. Preventing Self-Confirming Loops

A dangerous failure mode is treating a system's own outputs as ground truth for itself:

~~~mermaid
flowchart LR
    M["Model answer"] --> J["LLM judge"]
    J --> L["Auto label"]
    L --> D["Training / prompt dataset"]
    D --> M2["Next model or prompt"]
    M2 --> J2["Same judge family"]
    J2 --> L2["More auto labels"]
    L2 --> D2["Dataset appears self-consistent"]
~~~

The system can grow increasingly consistent with its own biases while real accuracy stagnates or degrades.

Safeguards:

1. Separate `MODEL_OUTPUT`, `JUDGE_VERDICT`, `HUMAN_LABEL`, and `ADJUDICATED_LABEL`.
2. Never promote judge verdicts directly into golden labels.
3. Reserve held-out human-reviewed cases excluded from prompt/judge tuning.
4. Use independent systems of record for factual claims whenever possible.
5. Randomly audit both auto-pass and auto-fail cases.
6. Measure judge–human agreement by task family and rubric version.
7. Whenever a judge is updated, re-run the fixed anchor set against human labels.
8. Never allow the same model or judge to generate, score, and approve datasets.

LLM evaluators remain valuable for screening, surfacing suspicious cases, and proposing reason codes. They are versioned evidence signals, not independent approvers.

## 9. The Ingest–Verify–Promote Pipeline

A pipeline can be structured into stages:

1. **Ingest:** accept feedback via API/events and attach interaction references.
2. **Quarantine:** hold raw events with a TTL; disallow use in evaluation/gold sets.
3. **Normalize:** standardize types, timestamps, locales, enums, and redaction.
4. **Deduplicate:** drop repeated submissions via idempotency/event identity.
5. **Validate:** verify schema, authorization, tenant scope, payload limits, and allowed fields.
6. **Triage:** classify preferences, defect claims, factual corrections, behavioral signals, or abuse signals.
7. **Evidence lookup:** fetch snapshots and versioned sources of truth.
8. **Automated checks:** run schema/business checks and LLM evaluators if applicable.
9. **Human review:** independent reviewers inspect claims and evidence.
10. **Adjudicate:** resolve disagreements, rubric ambiguities, or source conflicts.
11. **Promotion gate:** verify complete provenance, labels, approvals, and dataset policies.
12. **Publish:** emit immutable dataset versions and manifests.
13. **Monitor/revoke:** audit quality and revoke labels/batches when new evidence emerges.

### 9.1. Promotion Gate

A case can be promoted only when criteria matching its dimension are satisfied:

- Feedback source and acquisition channel are recorded.
- Interaction/input/response snapshots are retrievable.
- The claim is clearly stated and scoped.
- Evidence includes source owner, version, and valid time.
- Tenant/authorization scope is verified.
- Rubric and annotation protocol versions are recorded.
- Verifiers hold appropriate roles and domain expertise.
- Necessary disagreements have been adjudicated.
- Zero unresolved abuse/poisoning flags exist.
- Privacy/data rights permit usage.
- Dataset split and leakage checks have passed.
- Approval record and provenance are present.

If any critical requirement is missing, keep the case in `NEEDS_EVIDENCE` or `UNRESOLVED`. Never promote cases merely to hit a dataset quota.

## 10. Example Schemas for Feedback and Labels

### 10.1. Unverified Feedback Event

~~~json
{
  "feedbackId": "fb-01JABC",
  "interactionId": "interaction-opaque-7",
  "assistantTurnId": "turn-03",
  "feedbackType": "USER_ASSERTED_CORRECTION",
  "channel": "IN_APP",
  "rating": null,
  "commentRef": "secure-comment-opaque",
  "assertedClaim": {
    "claimType": "ORDER_STATUS",
    "claimRef": "claim-17"
  },
  "sourcePrincipalRef": "principal-opaque-3",
  "tenantRef": "tenant-opaque-1",
  "receivedAt": "2026-11-27T12:05:00Z",
  "state": "QUARANTINED",
  "schemaVersion": "feedback-v3"
}
~~~

The feedback event stores only a claim reference and a secure comment reference. Principal/tenant references are opaque; authorization context comes from the server-side security principal, never trusting client-supplied IDs.

### 10.2. Verification Record

~~~json
{
  "verificationId": "verify-01JDEF",
  "feedbackId": "fb-01JABC",
  "claimId": "claim-17",
  "verdict": "SUPPORTED",
  "verificationMethod": "SYSTEM_OF_RECORD",
  "evidenceSnapshotRef": "evidence-opaque-22",
  "sourceVersion": "order-revision-42",
  "validAt": "2026-11-27T12:00:00Z",
  "verifiedAt": "2026-11-27T12:06:00Z",
  "verifiedBy": "service-identity-opaque",
  "verificationPolicyVersion": "order-claims-v4"
}
~~~

This records claim verification, not a dataset publish decision. If a claim is a subjective preference or lacks a system of record, assign an appropriate verdict such as `NOT_FACTUAL`, `INSUFFICIENT_EVIDENCE`, or route to human review.

### 10.3. Golden Dataset Entry

~~~json
{
  "caseId": "gold-case-00042",
  "datasetVersion": "support-golden-v12",
  "interactionSnapshotRef": "interaction-snapshot-opaque",
  "evidenceSnapshotRef": "evidence-opaque-22",
  "dimension": "FACTUALITY",
  "label": "SUPPORTED",
  "rubricVersion": "factuality-v5",
  "verificationRef": "verify-01JDEF",
  "adjudicationRef": "adj-opaque-7",
  "approval": {
    "approvedBy": "dataset-owner-opaque",
    "approvedAt": "2026-11-27T12:20:00Z"
  },
  "provenanceStatus": "COMPLETE",
  "split": "VALIDATION",
  "recordVersion": 1
}
~~~

IDs are illustrative. `GOLDEN` status must be granted only by the promotion service after passing gates; neither clients nor evaluators may supply fields to self-promote records.

## 11. Spring Boot: Ingesting Feedback Strictly into Quarantine

Spring AI generates responses and provides evaluators/observability. Feedback APIs, quarantine storage, source verification, reviewer workflows, and dataset promotion belong to the application layer.

### 11.1. Feedback Ingestion DTO

~~~java
public enum FeedbackType {
    THUMBS_UP,
    THUMBS_DOWN,
    FREE_TEXT,
    USER_ASSERTED_CORRECTION,
    USER_REPORTED_DEFECT
}

public record FeedbackSubmission(
        String interactionId,
        String assistantTurnId,
        FeedbackType feedbackType,
        Integer rating,
        String comment,
        String claimReference,
        String idempotencyKey) {
}
~~~

Never accept `tenantId`, `userRole`, `verified`, `goldLabel`, or `approvedBy` as trusted fields from request bodies. Identity, tenant, and roles must come from the security context and authorization service.

### 11.2. Ingestion Service

~~~java
@Service
public class FeedbackIngestionService {

    private final InteractionAccessPolicy accessPolicy;
    private final FeedbackRepository feedbackRepository;
    private final FeedbackOutbox outbox;
    private final FeedbackNormalizer normalizer;

    public FeedbackIngestionService(
            InteractionAccessPolicy accessPolicy,
            FeedbackRepository feedbackRepository,
            FeedbackOutbox outbox,
            FeedbackNormalizer normalizer) {
        this.accessPolicy = accessPolicy;
        this.feedbackRepository = feedbackRepository;
        this.outbox = outbox;
        this.normalizer = normalizer;
    }

    @Transactional
    public FeedbackReceipt accept(
            AuthenticatedPrincipal principal,
            FeedbackSubmission submission) {

        InteractionSnapshot snapshot =
                accessPolicy.requireReadable(
                        principal, submission.interactionId());

        NormalizedFeedback normalized =
                normalizer.validateAndRedact(submission);

        return feedbackRepository.findByIdempotencyKey(
                        principal.opaqueRef(),
                        normalized.idempotencyKey())
                .orElseGet(() -> {
                    FeedbackRecord record = FeedbackRecord.quarantined(
                            snapshot.interactionId(),
                            snapshot.tenantRef(),
                            principal.opaqueRef(),
                            normalized,
                            "feedback-policy-v3");

                    feedbackRepository.insert(record);
                    outbox.enqueueFeedbackReceived(record.id());

                    return FeedbackReceipt.quarantined(record.id());
                });
    }
}
~~~

This is an illustrative skeleton; domain types and repositories are application-defined. `requireReadable` must verify the submitter belongs to the same tenant and is authorized to give feedback on that interaction. `validateAndRedact` enforces payload size, enums, content types, and strips unnecessary secrets/PII. Transactions plus unique idempotency keys prevent duplicate records on client retries.

Crucially, the service creates only `QUARANTINED` records. There is no code path from a request body to `GOLDEN`.

### 11.3. Verification and Promotion Are Separate Permissions

The verification service checks claims against evidence:

~~~java
public interface ClaimVerifier {
    VerificationResult verify(
            FeedbackRecord feedback,
            EvidenceSnapshot snapshot);
}
~~~

The promotion service verifies eligibility and approvals:

~~~java
@Transactional
public DatasetPromotion promote(
        FeedbackId feedbackId,
        DatasetApproval approval) {

    VerifiedFeedback verified =
            verificationRepository.requireVerified(feedbackId);

    promotionPolicy.requireEligible(verified);
    approvalPolicy.requireAuthorizedApprover(approval);
    provenanceValidator.requireComplete(verified);
    datasetRepository.insertImmutable(
            GoldenDatasetEntry.from(verified, approval));

    return DatasetPromotion.published(verified.id());
}
~~~

This is pseudocode illustrating domain boundaries, not a standalone compilable class. Promotion requires transactions, unique constraints, and append-only/versioned records. Reviewers cannot self-approve cases they verified if policy requires separation of duties.

## 12. Using Spring AI `Evaluator` in Its Proper Role

Spring AI provides `Evaluator`, `RelevancyEvaluator`, and `FactCheckingEvaluator`. They are valuable for assessing responses against inputs and context; store their outputs as automated signals alongside model, prompt, and evaluator versions.

A workflow can:

1. Load the interaction's input, response, and retrieved context snapshot.
2. Construct an `EvaluationRequest` with `userText`, context as `List<Content>`, and `responseContent`.
3. Run `RelevancyEvaluator` or `FactCheckingEvaluator` as appropriate.
4. Persist `EvaluationResponse.isPass()` with evaluator model/prompt/rubric versions.
5. Compare against verified labels on the calibration set.
6. Route disagreements or insufficient evidence to human review.

~~~java
EvaluationRequest request = new EvaluationRequest(
        interaction.userText(),
        interaction.retrievedContext(),
        interaction.responseContent());

EvaluationResponse result =
        factCheckingEvaluator.evaluate(request);

automatedSignalRepository.save(
        AutomatedSignal.from(
                interaction.id(),
                result.isPass(),
                judgeModelVersion,
                judgePromptVersion));
~~~

This example follows the Spring AI 2.1.0 API; `retrievedContext()` must supply the corresponding `List<Content>`. `isPass()` is the evaluator's verdict scoped strictly to the supplied context. It neither verifies source authority, proves the context accurate, nor authorizes promotion.

### 12.1. Separate Fact-Check Signals from Authoritative Verification

When `FactCheckingEvaluator` reports `PASS`, it means the judge found the response supported by the given context under the evaluator prompt. You must still verify whether the source context itself is verified. For business claims, call a system-of-record adapter or require domain reviewer confirmation.

### 12.2. Separate Preference Evaluation

`RelevancyEvaluator` does not measure satisfaction, and thumbs up/down do not substitute for relevance. Keep dimensions separate to avoid confusing "users liked it" with "content is accurate".

## 13. Governing Datasets and Preventing Leakage

A golden dataset can still be compromised even when individual labels look reasonable.

### 13.1. Separate Datasets by Purpose

- **Feedback inbox:** all new feedback, including unverified items.
- **Review queue:** triaged cases awaiting reviewers.
- **Calibration set:** trusted labeled cases for calibrating evaluators/reviewers.
- **Development set:** cases permitted for prompt/model iteration.
- **Validation set:** cases used to select candidates and tune thresholds.
- **Held-out test set:** protected cases reserved strictly for final evaluation per policy.
- **Golden regression set:** verified failure cases, versioned to prevent regressions.

Not every piece of feedback belongs in these sets. Only eligible cases may be promoted to specific target sets.

### 13.2. Preventing Leakage Across Splits

When partitioning datasets, verify:

- The same conversation or assistant turn never appears in multiple splits.
- Near-duplicate prompts, responses, or corrections do not leak across splits.
- The same document or source record does not leak answers into the held-out test set.
- Different versions of the same case are not split across train and test.
- Feedback already used to fix a prompt never appears as an unseen test case.
- Reviewer/evaluator calibration examples are never silently reused as final tests.

Group splits by conversation, pseudonymous user/account group, source document, business entity, or time window depending on the problem. Never use random row splits when rows share dependencies.

### 13.3. Golden Benchmarks Require Release Versions

Every dataset publication produces an immutable version:

- Dataset version and parent version.
- Case IDs and record versions.
- Inclusion/exclusion summary.
- Rubric and policy versions.
- Source/evidence manifest.
- Reviewer/adjudicator approvals.
- Split assignments.
- Content hash and build timestamp.
- Change log: added, corrected, and revoked cases.

Never mutate a version currently serving as a benchmark. Publish a new version while maintaining lineage.

## 14. Revoking Labels and Handling Discovered Poisoning

A golden label does not mean a label that can never change. When new evidence proves a label wrong or a source compromised:

1. Halt promotions for the affected batch/dataset version.
2. Quarantine feedback records sharing the source, actor pattern, ingestion batch, or evidence lineage.
3. Identify all impacted golden cases via the provenance graph.
4. Emit a `REVOKED` event with reason and timestamp; never delete audit history.
5. Publish a new dataset version removing invalid cases or updating labels after adjudication.
6. Identify which benchmarks, prompt tuning runs, evaluator calibrations, or model releases consumed those cases.
7. Re-run necessary evaluations and flag impacted historical reports.
8. Harden source validation, permissions, rate limits, or review protocols.
9. Add adversarial regression cases and monitor for recurrence.

If a source document is found to be fabricated, trace the lineage of chunks, embeddings, retrieval snapshots, and evaluation cases built from it. Deleting the current file alone does not purge copies already promoted into datasets.

## 15. Metrics for the Feedback Trust Pipeline

The metrics below are application-defined examples:

| Metric | Meaning |
| --- | --- |
| ai_feedback_received_total | Feedback events received by type/channel |
| ai_feedback_quarantined_total | Total events placed into quarantine |
| ai_feedback_quarantine_backlog | Gauge of events currently in quarantine |
| ai_feedback_duplicate_total | Blocked duplicate submissions |
| ai_feedback_rejected_total | Events rejected by reason |
| ai_feedback_triaged_total | Triaged events |
| ai_feedback_verified_total | Claims checked against evidence |
| ai_feedback_needs_evidence_total | Claims lacking evidence |
| ai_feedback_adjudicated_total | Adjudicated cases |
| ai_feedback_promoted_total | Cases promoted into datasets |
| ai_feedback_revoked_total | Revoked golden labels |
| ai_feedback_source_anomaly_total | Sources/channels showing anomalous patterns |
| ai_feedback_review_queue_age_seconds | Age of cases awaiting review |
| ai_feedback_provenance_missing_total | Cases missing required provenance |

Use low-cardinality labels such as feedback type, channel, state, reason category, source class, and active dataset version. Never use user ID, interaction ID, raw comments, document ID, or claim text as metric labels.

### 15.1. Promotion Rate

~~~promql
sum(rate(ai_feedback_promoted_total[1d]))
/
sum(rate(ai_feedback_received_total[1d]))
~~~

This measures promotion ratio by event rate over the same window, not correctness rate. A low promotion rate may reflect strict gates or limited reviewer capacity; read alongside backlog and rejection reasons.

### 15.2. Quarantine Backlog

~~~promql
sum(ai_feedback_quarantine_backlog)
~~~

`ai_feedback_quarantined_total` is a counter of events that entered quarantine; `ai_feedback_quarantine_backlog` is a gauge of current state. Use the gauge for live backlog and the counter for quarantine inflow.

### 15.3. Provenance Completeness

~~~promql
sum(rate(ai_feedback_provenance_missing_total[1h]))
/
sum(rate(ai_feedback_promoted_total[1h]))
~~~

By promotion policy, this ratio should be 0. When zero cases were promoted in the window, display insufficient data rather than dividing by zero.

### 15.4. Monitoring Source Concentration

Aggregate by source class/channel and detect when one source or cohort accounts for an unusual share of feedback or promotions. Perform detailed principal and suspected-abuse analysis in secure analytics; never put personal identifiers into metric labels.

## 16. Dashboards and Alerts

Dashboards should organize around these groups:

| Group | Contents |
| --- | --- |
| Intake | Received, type/channel mix, duplicates, invalid schemas |
| Trust & verification | Quarantine, verified, needs evidence, rejected, source anomalies |
| Human workflow | Queue age, review throughput, adjudication/disagreement |
| Dataset promotion | Gold candidates, promoted, revoked, dataset version changes |
| Integrity | Provenance completeness, source concentration, temporal validity |
| Quality impact | Judge–human disagreement, benchmark shifts, affected releases |

Alert when:

- Feedback volume spikes unusually or a single source/channel dominates suddenly.
- Duplicate or contradictory feedback surges.
- Unverified feedback enters prompt tuning or dataset builds.
- A promotion occurs without a source snapshot or approval.
- A dataset version changes without a manifest.
- A golden label is revoked while historical benchmarks/reports remain unmarked as affected.
- Review queues exceed SLAs, tempting auto-promotion to clear backlogs.
- Judge–human disagreement rises within a cohort.
- Cross-tenant references or unauthorized evidence accesses appear.

Never alert solely on raw volume. A real production incident legitimately drives higher feedback volume; combine rates, source diversity, content similarity, and verified outcomes.

## 17. Permissions and Separation of Duties

A concise permission matrix:

| Role | Permissions |
| --- | --- |
| Feedback submitter | Submit feedback for interactions they can access |
| Triage worker | Normalize, deduplicate, classify, and route |
| Automated evaluator | Emit versioned automated signals |
| Evidence verifier | Check claims against sources/evidence |
| Human reviewer | Annotate per rubric |
| Adjudicator | Resolve disagreements and record final reviewed labels |
| Dataset approver | Approve promotions per policy |
| Dataset publisher | Publish immutable dataset versions |
| Auditor | Read provenance and audit logs per authorization |

For high-impact cases, submitter, verifier, and approver should be separate under policy. Evaluator service accounts must never hold permissions to publish golden datasets. The dataset publisher accepts only records that passed the gate.

## 18. Common Pitfalls

| Mistake | Consequence | Control |
| --- | --- | --- |
| Treating thumbs up as `GOLD_PASS` | Preferences mistaken for correctness | Store signal types separately |
| User corrections auto-replacing expected answers | False or malicious claims enter gold sets | Verify via sources or adjudication |
| LLM judge creating golden labels | Self-confirmation loop | Human-reviewed calibration and promotion gates |
| Using model outputs as reference answers | Dataset reinforces model errors | Independent evidence and provenance |
| Scoring old responses with current records | Wrong temporal labels | Snapshots and valid-time checks |
| Unowned RAG docs treated as ground truth | Source poisoning | Source trust policies and verification |
| Counting duplicate feedback multiple times | Single actor skews dataset | Idempotency and deduplication |
| Reviewing only flagged cases | Misses false negatives | Random audits |
| Reviewer self-approving own cases | Conflict of interest | Separation of duties |
| Same conversation in train and test | Data leakage | Group splits and near-duplicate detection |
| Mutating labels in place | Destroys audit trail | Append-only revisions and revoke events |
| Treating backlog counters as gauges | Broken dashboards | Export true state gauges |

## 19. End-to-End Implementation Workflow

1. Define the feedback taxonomy: satisfaction, correction, defect, behavioral, and business outcomes.
2. Build the feedback API with authentication, tenant authorization, and idempotency.
3. Persist every submission in `QUARANTINED` state.
4. Redact, normalize, validate schemas, and deduplicate.
5. Separate preference signals from factual claims.
6. Store interaction, prompt/model, RAG, and tool snapshots via secure references.
7. Define domain-specific sources of truth and valid times.
8. Run deterministic checks and LLM evaluators as automated signals.
9. Route qualifying cases to independent human review.
10. Adjudicate disagreements and record rationales/evidence.
11. Enforce promotion policies, provenance, privacy, rights, and dataset splits.
12. Approve and publish immutable dataset versions.
13. Monitor source concentration, poisoning signals, queues, and promotions.
14. Randomly audit auto-triaged or auto-verified cases.
15. Revoke labels/batches whenever source compromise or wrong verdicts emerge.
16. Re-run benchmarks, prompt/model evaluations, and release impact assessments.

## 20. Production Testing Checklist

| Scenario | Expected Verification |
| --- | --- |
| User submits thumbs up | Creates only a satisfaction signal, never a golden label |
| User submits a correction | Creates a factual claim in `QUARANTINED` state |
| Client sends `approvedBy` or `goldLabel` | Server ignores or rejects disallowed fields |
| Duplicate idempotency key | Does not create a second feedback record |
| User accesses another tenant's interaction | Authorization rejects the request |
| Feedback comment contains prompt injection | Content treated strictly as untrusted data |
| LLM judge `PASS` while source snapshot is wrong | Case cannot be promoted on judge verdict alone |
| Business record changes after interaction | Evaluation uses matching snapshot/valid time |
| Two reviewers disagree | Adjudication task created |
| Feedback burst from one cohort | Anomaly alert and quarantine review triggered |
| Source document is withdrawn | Dependent cases located via provenance |
| Evidence missing or past retention | `NEEDS_EVIDENCE`/`UNRESOLVED`; current source not substituted |
| Dataset splits contain near-duplicates | Leakage check catches overlap |
| Golden label found to be wrong | `REVOKED` event emitted and new dataset version built |
| Reviewer submits and tries to self-approve | Promotion policy blocks conflict of interest |
| Backlog metric | Uses a gauge for current state |
| Feedback pipeline fails | Never breaks the user response path |
| Duplicate dataset publish | Immutable versioning/idempotency blocks duplicate publish |

## 21. Hands-On Exercises

### Exercise 1. Classifying Feedback

Create 20 feedback events covering thumbs up/down, free text, corrections, retries, and business outcomes. Map each event to preference signal, factual claim, or behavioral signal. Explain which types cannot produce correctness labels directly.

### Exercise 2. Building a Feedback Quarantine API

Implement a feedback endpoint with authenticated principals, interaction authorization, idempotency, and redaction. Verify every new record enters `QUARANTINED` state.

### Exercise 3. Verifying Claims Against a System of Record

Create a case where a user corrects an order status. Check the claim against an order record snapshot carrying revision and valid time. Store the verification record and source reference.

### Exercise 4. Human Promotion Gate

Build a reviewer → adjudicator → dataset approver workflow. Verify reviewers cannot self-approve their own cases and cases lacking evidence cannot be promoted.

### Exercise 5. Detecting Feedback Poisoning

Generate a burst of duplicate feedback or conflicting corrections. Verify rate limits, deduplication, anomaly signals, and quarantine. Confirm anomalies do not automatically mark feedback false.

### Exercise 6. Preventing Self-Labeling Loops

Create a differing LLM judge verdict and human-adjudicated label. Verify the judge verdict remains an automated signal and never overwrites human labels or becomes gold.

### Exercise 7. Dataset Lineage and Revocation

Publish a dataset version, then simulate discovering a compromised source document. Locate dependent cases, revoke their labels, and publish a new version with a change log.

### Exercise 8. Checking Leakage

Create records sharing a conversation or source document and test a random row split. Then apply group splitting and near-duplicate detection to confirm related records never span train and held-out test together.

## 22. Summary

Preventing unverified feedback from automatically becoming ground truth is a data-quality and integrity requirement across the entire AI lifecycle:

- User ratings, free text, corrections, and behavioral signals mean different things; none are automatically correctness labels.
- Golden labels must bind to dimensions, evidence, source versions, valid times, rubrics, and provenance.
- Incoming feedback enters quarantine before normalization, deduplication, triage, and verification.
- LLM evaluators emit versioned automated signals; they never self-approve golden labels.
- Human review and adjudication handle hard claims, disagreements, and high-risk cases.
- Promotion gates verify evidence, usage rights, separation of duties, and dataset lineage.
- Defend against poisoning via rate limits, anomaly detection, source validation, random audits, and revocation capability.
- Separate dataset splits; prevent leakage across conversations, users, documents, entities, and time.
- Immutable dataset versions support reproducible benchmarks and impact analysis.
- Spring AI provides `Evaluator`; feedback workflows, evidence verification, and golden dataset governance are built by the application.
- When wrong labels are discovered, revoke with provenance and publish a new version instead of silently altering history.

A feedback event becomes benchmark truth only when the system can explain who sent it, what they asserted, which evidence supports it, who verified it, which rubric applied, and which dataset version consumed it. This discipline lets feedback improve the system without turning mistakes or manipulation into the new standard.

## References

- [OWASP GenAI Security Project — LLM05:2026 Data and Model Poisoning](https://genai.owasp.org/llm2026/llm052026-data-and-model-poisoning/): poisoning across ingestion, RAG, embeddings, memory, and feedback loops; provenance, validation, human oversight, rate limits, and data versioning.
- [OWASP AI Exchange — General Controls: Limit the Effects of Unwanted Behaviour](https://owaspai.org/go/limitunwanted): feedback loops and recursive pollution when model outputs feed future model data.
- [TensorFlow Extended — TensorFlow Data Validation](https://www.tensorflow.org/tfx/guide/tfdv): schema-based validation, anomaly detection, training-serving skew, and drift detection.
- [OWASP Cheat Sheet — LLM Prompt Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html): treating retrieved content, tool output, and conversation history as untrusted data; validating actions and permissions at the application layer.
- [Spring AI Reference — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, `RelevancyEvaluator`, and `FactCheckingEvaluator`.
