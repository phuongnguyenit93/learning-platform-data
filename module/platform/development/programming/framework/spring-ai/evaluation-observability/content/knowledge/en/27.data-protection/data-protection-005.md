# Controlling Content Capture and Sampling Evaluation Data

A Spring AI application can generate a wealth of data useful for improving quality: user questions, assembled prompts, retrieved RAG documents, answers, tool arguments, evaluator results, and full workflow traces. Saving a subset of content helps reproduce relevance, groundedness, or tool consistency failures. However, if all conversations are recorded in logs/traces by default, the observability system quickly becomes a copy of business data containing PII, internal documents, and secrets.

**Capturing content for evaluation must be a decision with an explicit policy, purpose, scope, permitted viewers, and retention limit.** Sampling must also be designed to accurately reflect the traffic or cohort the team wants to measure. If only failed requests, complaining users, or easily captured samples are saved, evaluation results become skewed and do not represent actual quality.

This lesson belongs to the **Data Protection** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality using datasets, relevance criteria, fact checking, and RAG/tool calling testing; while also measuring metrics, traces, cost, and latency to locate causes of regressions across prompt, model, and pipeline versions. This lesson focuses on controlling content capture and sampling data for quality evaluation safely, verifiably, and reproducibly.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish telemetry metadata, raw content, and evaluation records.
2. Define a specific purpose before enabling capture of prompts, responses, retrieved chunks, or tool arguments.
3. Design capture policies by data type, environment, tenant, operation, and retention limit.
4. Distinguish trace sampling from content sampling and evaluation sampling.
5. Choose random, deterministic, stratified, event-triggered, or adaptive sampling based on the evaluation question.
6. Identify selection bias, survivorship bias, and bias caused by error-triggered sampling.
7. Use sampling probabilities/weights when estimating overall quality.
8. Separate evaluation datasets from operational logs/traces and apply appropriate access controls.
9. Protect data before persistence, configure retention/deletion, and manage provenance.
10. Test policies using synthetic markers, sampling fixtures, and audit events.

## 2. Three Data Types to Distinguish

Not all observability data requires storing content. Before designing sampling, classify the purpose and form of the data.

| Type | Examples | Purpose | Handling |
|---|---|---|---|
| **Telemetry metadata** | Operation, duration, status, model family, prompt version, token counts. | Monitoring operations, latency, cost, and quality trends. | Can be collected routinely if fields are approved and contain no unnecessary identifiers. |
| **Raw content** | User prompt, conversation history, retrieved chunk, model completion, tool arguments/results. | Reproducing a specific request or analyzing content failures. | Off by default; record only under explicit policy and scope. |
| **Evaluation record** | Case reference, redacted input, expected criteria, model output, evidence refs, verdict. | Regression testing, comparing prompt/model/pipeline, and quality assessment. | Store in a separate evaluation store with permissions, provenance, and retention. |

### 2.1. Metadata Is Not Automatically Safe

Metadata such as tenant ID, user ID, document ID, provider request ID, or URL queries can still link to a person or document. Both keys and values must be classified. A trace containing no prompt but carrying a customer ID and document reference can still disclose information.

### 2.2. Evaluation Records Are Not Logs

Logs serve operations and incident investigation. Evaluation records serve quality measurement over a set of cases with defined criteria and versions. Mixing the two purposes can keep data longer than necessary, grant overly broad viewer access, and make evaluation results hard to reproduce.

### 2.3. Traces Are Not Dataset Storage

Traces describe execution paths, parent/child spans, durations, statuses, and metadata. A trace can link to an evaluation record via an opaque case reference, but it should not carry raw conversations, gold answers, or source text just for convenience.

## 3. Why Must Content Capture Be Controlled?

Capturing content can be helpful, but it expands the risk surface:

- Prompts/responses can contain PII, account info, health/financial data, or secrets.
- Retrieved chunks can belong to another tenant if filters fail.
- Tool arguments/results can contain transaction details and operational permissions.
- Content is copied to collectors, vendors, backups, dashboards, and incident attachments.
- A single export or shared trace can take content outside the original group.
- Raw content increases storage costs and complicates deletion requests.

Content capture can also alter system behavior: larger payloads, slower exporters, full queues, and costly sampling/retention. Therefore, policy must weigh privacy, measurement quality, and operational reliability.

## 4. Define the Purpose Before Enabling Content Capture

Every type of content capture must tie to a specific question. Never turn on prompt/response saving merely "in case we need to debug".

| Question to answer | Minimal data | Is raw content needed? |
|---|---|---|
| Is the model provider slow? | Provider, model family, duration, status, retry count. | No. |
| Is retrieval returning enough chunks? | Top-k, result count, score bucket, corpus version. | Usually no. |
| Did relevance drop after a prompt release? | Evaluation case, redacted input, output, and rubric. | May need an approved case set. |
| Is the model fabricating facts? | Claim references, evidence references, and verdict. | May need evidence content in a separate evaluation store. |
| Did the tool execute properly? | Tool name, schema version, outcome, and business status. | Usually no raw arguments needed. |
| Why did a specific request fail? | Trace metadata and error category. | Only when an approved investigation requires content. |

### 4.1. Writing a Capture Purpose

A good policy states:

1. Purpose and questions to be answered.
2. Which components are permitted to capture.
3. Which field/content types are prohibited.
4. Applicable tenants, environments, and cohorts.
5. Sampling rule and sampling probability.
6. Storage location, permitted viewers, and export methods.
7. Redaction/tokenization prior to storage.
8. Retention, deletion, and approving owner.
9. How the policy is tested and audited.

### 4.2. Do Not Apply One Policy to All Content Types

Prompts, retrieved documents, model outputs, and tool arguments carry different risk levels. You might allow storing redacted user prompts in an evaluation cohort while banning Authorization headers or raw tool arguments in every cohort. Policies must be granular down to field/content class.

## 5. Capture Policy: Off by Default, Enabled by Scope

A safe design separates two modes:

- **Operational mode:** collects only approved metadata; does not store raw prompts/responses.
- **Evaluation capture mode:** records a bounded set of content into an evaluation store under a dedicated sampling policy, redaction, access control, and retention.

### 5.1. Illustrative Internal Policy

```yaml
evaluationCapture:
  enabled: true
  environment: production
  purpose: regression-analysis
  content:
    prompt: redacted
    completion: redacted
    retrievedChunks: references-only
    toolArguments: disabled
    toolResults: outcome-only
  sampling:
    strategy: stratified-random
    baselineRate: 0.01
    errorRate: 0.10
  storage:
    destination: restricted-evaluation-store
    retentionDays: 14
  access:
    role: evaluation-reviewer
```

This is an illustrative configuration for an internal policy engine, not standard Spring Boot properties. Rates, content types, retention, and roles must be approved by data/security/privacy owners according to actual purpose. Enabling capture does not mean every request is recorded; the sampler must still decide case by case.

### 5.2. Policy Must Be Checked at Capture Time

Do not check flags only at startup. If a tenant revokes consent, the environment changes, incident mode ends, or the retention policy updates, the application must apply the new policy via a versioned mechanism with effective timestamps. Record the policy version in evaluation metadata to know which rules governed each captured case.

### 5.3. Fail Closed When Policy Is Indeterminate

If the policy service fails to respond or the policy version is invalid, do not automatically fall back to recording raw content. You can skip capture and continue the business operation while recording a content-free policy error metric. If capture is a hard requirement for a controlled evaluation run, fail the run cleanly instead of silently altering policy.

## 6. Distinguishing Trace Sampling, Content Sampling, and Evaluation Sampling

These three concepts are related but not identical.

| Sampling type | What is selected? | Goal | Example |
|---|---|---|---|
| **Trace sampling** | Full traces or spans per trace. | Reduce operational telemetry volume. | Keep 5% of traces via head sampler. |
| **Content sampling** | Request/response content permitted to be stored. | Limit the number of records holding content. | Randomly select 1% of requests to create a redacted content record. |
| **Evaluation sampling** | Cases used to compute scores/compare quality. | Build a representative sample or targeted test set. | Stratified sampling by language, feature, and outcome. |

A sampled trace does not mean content is allowed to be stored. A selected evaluation case does not mean raw content must be attached to the trace. Decide independently:

1. Is the trace exported?
2. Is content captured?
3. Is an evaluation record created?
4. If so, what data is stored and where?

### 6.1. Head Sampling and Tail Sampling

- **Head sampling** decides early when a trace starts, usually based on a rate or initial metadata. It is simple and resource-efficient, though it does not yet know whether the request will succeed or fail.
- **Tail sampling** decides after the collector receives enough or all of a trace, allowing retention of traces with errors, high latency, or specific conditions. It requires buffering, memory, and appropriate routing.

Both mechanisms are trace sampling. They do not replace content capture policy and do not perform redaction automatically.

### 6.2. Sampling Traces Does Not Equal Sampling Cases

If the trace sampler keeps 10% of requests while the evaluator selects 100% of failed cases, the evaluation dataset will have a different distribution from live traffic. Never use trace counts as the evaluation denominator without knowing the selection probability of each cohort.

## 7. Sampling Strategies for Evaluation Data

Choose a strategy based on the measurement goal. Multiple cohorts can be combined, provided sampling strategy and selection probability labels are preserved.

### 7.1. Simple Random Sampling

Every eligible request has an equal probability of selection. This is an easy-to-explain baseline and can estimate overall quality rates if the sample frame is complete and selection is independent by design.

Example: randomly select 1% of eligible requests during the week. Store sampling probability `p=0.01` and clearly define which requests belong to the population.

Advantages:

- Easy to understand and reproduce if seed/algorithm/version are saved.
- Limits subjective selection bias.
- Suitable for overall estimation when frame and probability are defined.

Limitations:

- May yield too few samples for rare errors.
- Small cohorts may receive zero selected cases.
- If capture eligibility differs by tenant/region, the sample no longer represents the original population.

### 7.2. Deterministic Sampling

Use a stable hash over a pseudonymized identifier for consistent selection:

```text
selected = hash(pseudonymousRequestRef + samplingSalt) mod 100 < 1
```

The example above selects approximately 1% when the hash distributes uniformly. The same request reference and salt yield a stable decision, useful for retries or when multiple services must agree on capture. Salt/version must be managed; never hash raw emails/customer IDs to build a sampling key. If an ID is guessable or linkable, pseudonymize it first.

Deterministic sampling makes decisions reproducible but does not automatically guarantee a representative sample. If IDs are time/tenant-structured or skewed, inspect the distribution and choose an appropriate hash.

### 7.3. Stratified Sampling

Divide the population into strata and sample within each group. You can stratify by feature, language/locale, model family or prompt release, retrieval outcome, latency/token-count bucket, tenant tier/data classification if policy permits, and outcome category.

Stratified sampling is useful when sufficient samples are needed in small groups. However, if different rates are used across strata, aggregate scores must be weighted by population distribution or sampling probability.

### 7.4. Event-Triggered Sampling

Select requests when a signal fires, such as evaluator verdict fail, retrieval returning zero chunks, tool result mismatching assistant claim, output validator rejection, latency exceeding threshold, or negative user feedback/review request.

This strategy is useful for root-causing failures, but **it does not represent overall quality**. Never report the failure rate on an event-triggered cohort as if it were the failure rate of total traffic.

### 7.5. Adaptive Sampling

Adjust sampling rates based on operational or quality signals, such as increasing sample rate for a new model/prompt release or when error rates spike. Record the actual rate over time, policy version, and trigger condition. If rates change unrecorded, runs become hard to compare and aggregate scores can drift.

### 7.6. Manual Review Sampling

Reviewers select cases for deep analysis. This is a valuable source of insight but prone to selection bias: reviewers often pick unusual, difficult, or interesting cases. Label as `manual-review` and do not merge directly into the random baseline.

## 8. Designing the Population and Sample Frame

Sampling is meaningful only when you know which population you are sampling from.

### 8.1. Define the Sampling Unit

You can choose request, conversation, turn, workflow, or evaluation case. Do not mix units. For example, a 20-turn conversation should not be counted as 20 independent users if turns are correlated. If sampling by request but analyzing by conversation, document the grouping and statistical adjustment.

### 8.2. Define Eligibility

Example population for evaluation capture:

```text
eligible =
    production_request
    AND supported_feature
    AND capture_policy_allows
    AND tenant_scope_authorized
    AND not_security_sensitive_operation
```

Eligibility conditions must be applied prior to sampling. Never silently drop hard-to-redact requests or error-prone tenants and still call the result system-wide representative. If exclusions are mandatory for privacy/security, describe the actual population and scope limitations.

### 8.3. Avoid Survivorship Bias

If you sample only requests that completed successfully and produced responses, you miss timeouts, crashes, rejected requests, and mid-pipeline failures. If the goal is measuring end-to-end quality, the sample frame must include failure paths aligned with that goal.

### 8.4. Handling Duplicates and Retries

A request may retry model calls or tool calls. Decide whether the sampling unit is the logical request or each attempt. For logical requests, create one case record and store attempt counts/statuses; do not let retries inflate the weight of a single user/task. For attempt-level analysis, state clearly that the set represents attempts.

## 9. Quality Estimation and Sample Weighting

If all units share the same selection probability, a simple sample mean/rate can estimate the population metric. If probabilities differ, use sampling weights or report results separately by stratum.

### 9.1. Pass Rate Example

Suppose the population has 10,000 requests. Taking a 1% random sample yields 100 cases, of which 92 pass. The estimated population pass rate is:

\[
\hat{p} = \frac{92}{100} = 0.92
\]

The result is 92% on the sample and serves as an estimate for the population under the sampling design; it does not prove every request has an exact 92% pass rate. Report sample size, timeframe, population definition, and uncertainty.

### 9.2. Stratification with Different Sampling Rates

Suppose the population consists of:

| Stratum | Population size | Sample size | Pass rate in sample |
|---|---:|---:|---:|
| RAG | 8,000 | 80 | 90% |
| Tool calling | 1,000 | 50 | 80% |
| Summarization | 1,000 | 20 | 95% |

If you take a simple average of the 150 samples, each stratum is weighted proportionally to its sample count. That does not reflect the population because RAG accounts for 80% of traffic. Population-weighted estimate:

\[
\hat{p}_{weighted}
= 0.8(0.90) + 0.1(0.80) + 0.1(0.95)
= 0.895
\]

The estimated pass rate is 89.5%. If the goal is comparing features equally, you can report the macro average separately; do not confuse a macro average with a traffic-weighted result.

### 9.3. Inverse Probability Weighting

For each case $i$ with selection probability $p_i$, the basic sampling weight is:

\[
w_i = \frac{1}{p_i}
\]

Weighted mean estimator:

\[
\hat{\mu}_{w} =
\frac{\sum_{i \in sample} w_i y_i}
{\sum_{i \in sample} w_i}
\]

This is a common weighted estimator; the exact method depends on sampling design, stratification, clustering, and non-response. If some cases fail to be captured due to detector/policy failures, analyze non-response/eligibility instead of assuming weights fix every bias.

### 9.4. Do Not Use Weights to Mask Missing Data

If a tenant or language group is completely absent from the sample, weights cannot manufacture a reliable estimate. Explicitly document coverage gaps, improve the sampling frame, or narrow the conclusions.

## 10. Sample Size and Uncertainty

Larger sample sizes generally reduce random error, but they cannot fix selection bias. A million samples from the wrong cohort can still lead to the wrong conclusion.

### 10.1. Reference Formula for Proportions

For a simple random sample, a rough sample size estimate for a proportion at a chosen confidence level and margin of error is:

\[
n_0 = \frac{z^2 p(1-p)}{e^2}
\]

Where $z$ is the factor for the confidence level, $p$ is the expected proportion (if unknown, 0.5 is commonly used for a conservative sample size), and $e$ is the desired margin of error. If the population is finite and the sample fraction is substantial, a finite population correction may apply. For stratified/clustered samples, consider the design effect. This is basic statistical guidance, not a substitute for proper study design.

### 10.2. Report Uncertainty Alongside Scores

An evaluation report should include the point estimate, sample size and population size if known, sampling strategy/probability, timeframe and prompt/model/pipeline versions, strata/cohort coverage, an appropriate confidence interval or uncertainty estimate, missing data, and exclusions.

Never report a bare number like "relevance = 0.91" lacking sample context.

## 11. Designing Evaluation Datasets with Provenance

An evaluation case must show where it came from, which policy selected it, and how it was transformed.

### 11.1. Illustrative Case Record Schema

```json
{
  "caseRef": "eval-case-opaque-71",
  "source": {
    "kind": "production-sample",
    "population": "supported-rag-requests",
    "capturedAt": "2026-11-27T10:15:00Z"
  },
  "sampling": {
    "strategy": "stratified-random",
    "stratum": "rag-vi-success",
    "probability": 0.01,
    "policyVersion": "capture-v4"
  },
  "pipeline": {
    "promptVersion": "support-v4",
    "modelFamily": "chat-family-x",
    "retrievalVersion": "rag-v3"
  },
  "content": {
    "redactionStatus": "completed",
    "inputRef": "restricted-content-ref-91",
    "outputRef": "restricted-content-ref-92"
  },
  "evaluation": {
    "rubricVersion": "groundedness-v3",
    "status": "pending"
  }
}
```

This is an illustrative internal schema. Content refs point to a separate access-controlled store; they are not public URLs. Do not record raw tenant IDs, emails, or prompts in sampling metadata. Exact timestamps can also be sensitive; keep only the precision required for the purpose.

### 11.2. Minimum Provenance

Record source kind, population definition, sampling strategy/version, probability or inclusion rule, capture timestamp/bucket, prompt/model/pipeline versions, redaction/detector version, dataset/corpus version, evaluator/rubric version, and reviewer/adjudication state.

### 11.3. Separate Content Store and Metadata Index

You can store case metadata in an evaluation database and redacted content in a restricted object store. Both must share the same case reference, tenant scope, ACL, retention, and deletion lifecycle. Do not rely on hard-to-guess references as a security control; the backend must still enforce permissions.

## 12. Separating Evaluation Capture from Operational Telemetry

```mermaid
flowchart TD
    REQ["Spring AI request"] --> APP["Application workflow"]
    APP --> META["Operational metadata"]
    META --> OBS["Micrometer / OTel"]
    OBS --> TRACE["Metrics / traces / logs backend"]
    APP --> POLICY["Capture policy + sampler"]
    POLICY -->|not selected| DROP["No content record"]
    POLICY -->|selected| REDACT["Redaction + schema validation"]
    REDACT --> STORE["Restricted evaluation content store"]
    STORE --> CASE["Evaluation case registry"]
    CASE --> RUN["Offline evaluator / human review"]
    RUN --> SCORES["Scores / aggregate metrics"]
    SCORES --> DASH["Quality dashboard"]
```

Operational telemetry is emitted under operational policy and relies primarily on metadata. Content capture passes through the policy engine, sampler, redaction, and schema validation before entering the evaluation store. Evaluators read cases by permission; dashboards receive only approved scores/aggregates.

### 12.1. Do Not Send Raw Content Over Traces Just to Link

Use an opaque `caseRef` or approved correlation ID for linking. Content queries must go through an evaluation service that verifies identity, tenant, purpose, and auditing. The tracing backend should not hold a copy of the content.

### 12.2. Separate Permissions by Role

| Role | Appropriate permissions |
|---|---|
| **On-call** | Minimized metrics/traces/logs; content only via an authorized incident workflow. |
| **Evaluator** | Cases and content within assigned dataset scope; no default access across all tenants. |
| **Reviewer** | View redacted samples, record adjudications per rubric. |
| **Data steward** | Manage purpose, retention, deletion, and dataset access. |
| **Platform admin** | Infrastructure administration; content access only when justified and audited. |

## 13. Error-Triggered Sampling: Useful, Yet Must Be Isolated by Cohort

Retaining 100% of requests with errors, timeouts, or evaluator failures can help debugging. However, merging these cases into the random baseline inflates the dataset's failure rate above actual traffic.

### 13.1. Maintain Two Cohorts

```text
baseline_random:
  purpose = estimate_population_quality
  selection = random
  rate = 1%

diagnostic_triggered:
  purpose = investigate_failure_modes
  selection = evaluator_fail OR timeout OR tool_mismatch
  rate = up_to_100%
```

Baseline reports use the random cohort and appropriate sampling weights. Diagnostic cohorts serve root-cause analysis, failure grouping, and remediation prioritization. Never combine both cohorts into an undifferentiated sample.

### 13.2. Do Not Let Evaluators Select All Data

If you only store cases marked as failed by the evaluator, you will never know which failures the evaluator missed or how many false positives occurred. Keep a random baseline containing both passes and failures and run human review on a portion to estimate evaluator precision/recall.

### 13.3. Complaining Users Do Not Represent All Users

Complaint-triggered samples often concentrate on users motivated to report, severe issues, or heavy-usage groups. They matter for incident analysis but cannot represent the entire population without dedicated sampling design and weighting.

## 14. Human Review and Adjudication

Criteria such as relevance, factual correctness, or tone require human review to calibrate automated evaluators.

### 14.1. Blind Review When Appropriate

To reduce bias, reviewers can be blinded to model name, prompt version, or automated scores before judging. When comparing two outputs, randomize A/B order and apply a uniform rubric.

### 14.2. Dual Reviewers and Adjudication

For critical criteria, select a subset for two reviewers to evaluate independently. Disagreements are adjudicated according to the rubric. Store reviewer IDs as restricted internal references, without putting names/emails into telemetry.

### 14.3. Measuring Agreement

Depending on label type, use agreement rate or Cohen's kappa/weighted kappa as appropriate. Never interpret high agreement as proof the rubric is right; two reviewers can share the same misunderstanding of a criterion. Use calibration examples and update rubric versions.

### 14.4. Do Not Let Reviewers Access Beyond Scope

Review UIs should show redacted content, scoped only to assigned datasets/tenants, restrict copy/export, and audit actions. If a reviewer needs raw content for a case, require elevated access under a separate workflow, purpose, and time limit.

## 15. Retention, Deletion, and Lifecycle of Evaluation Content

Evaluation content can be duplicated across raw capture, redacted content stores, derived datasets, reviewer exports, model judge inputs, reports, and backups. Policies must cover the entire lifecycle.

### 15.1. Retention by Purpose

No single retention period fits every data type. Define separate retention periods for operational traces, redacted evaluation content, production-derived raw content if any, adjudication records, aggregate scores, and audit events. Retention limits must tie to purpose and owner.

### 15.2. Deleting Originals and Derivatives

When a case must be deleted, inspect the content store, case registry, search/index copies, evaluator caches, reviewer exports, report attachments, object versioning, backups, and mapping/token vaults if present. Record the deletion outcome and processed scope; do not retain raw content in the audit message.

### 15.3. Retention Does Not Equal Legal Basis

A short retention period does not automatically make capture lawful/valid. The organization must establish processing basis, notice/consent where required, compatible purpose, and applicable regulatory requirements before enabling production content capture. This is a governance/privacy decision, not purely a technical configuration.

## 16. Protecting Data Before Storage

Before persisting a case:

1. Verify capture policy and purpose.
2. Check tenant/authorization scope.
3. Strip credentials, headers, and secrets.
4. Redact PII using an appropriate schema/detector.
5. Minimize retrieved content and tool results.
6. Validate schema and size.
7. Generate an opaque case reference.
8. Record sampling strategy/probability and policy version.
9. Save to the restricted evaluation store.
10. Write a content-free audit event.

### 16.1. Avoid Persist-First, Redact-Later

If raw content is written to files, queues, databases, or object storage before redaction, the data already exists inside the system. The processing order should be policy → sampling → redaction/minimization → validation → persist. If a quarantine is needed for cases that cannot be redacted, the quarantine must have separate permissions and retention; never use ordinary logs as a quarantine.

### 16.2. Size and Media

Set size limits on prompts, completions, retrieved chunks, and attachments. Do not store raw images/audio/video in evaluation content if the goal only requires OCR/transcript-derived signals. If media is needed for evaluation, enforce separate policies for binary data, metadata, access, and retention.

## 17. Java Example: Decoupling Policy and Sampling from Telemetry

The following example illustrates separating policy decisions and sampling decisions. The interfaces are internal abstractions, not standard Spring AI APIs.

```java
public record CaptureDecision(
    boolean allowed,
    String purpose,
    String policyVersion,
    String reason
) {}

public interface CapturePolicy {
    CaptureDecision evaluate(CaptureContext context);
}

public interface EvaluationSampler {
    SamplingDecision decide(SamplingContext context);
}

public record SamplingDecision(
    boolean selected,
    String strategy,
    double inclusionProbability,
    String stratum
) {}
```

Orchestration flow:

```java
public Optional<EvaluationCaseRef> capture(
    CaptureContext context,
    AiInteraction interaction
) {
    CaptureDecision policy = capturePolicy.evaluate(context);
    if (!policy.allowed()) {
        return Optional.empty();
    }

    SamplingDecision sample = sampler.decide(
        SamplingContext.from(context, policy)
    );
    if (!sample.selected()) {
        return Optional.empty();
    }

    RedactedInteraction safe =
        redactor.redactAndMinimize(interaction);

    schemaValidator.validate(safe);
    return evaluationStore.save(
        EvaluationRecord.from(policy, sample, safe)
    );
}
```

This is illustrative pseudocode. In real implementations, `AiInteraction` must not be logged/serialized during processing; the redactor must process each content field per policy; `evaluationStore` must enforce tenant ACLs, encryption, retention, and auditing. If policy/sampler/redactor fails, do not fall back to persisting the raw interaction.

## 18. Java Example: Deterministic Sampler with Explicit Probability

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class StableSampler {

    private final byte[] salt;

    public StableSampler(byte[] salt) {
        this.salt = salt.clone();
    }

    public boolean selected(String pseudonymousRequestRef, int rateBasisPoints) {
        if (rateBasisPoints < 0 || rateBasisPoints > 10_000) {
            throw new IllegalArgumentException("Invalid sampling rate");
        }
        if (rateBasisPoints == 0) return false;
        if (rateBasisPoints == 10_000) return true;

        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            digest.update(salt);
            byte[] hash = digest.digest(
                pseudonymousRequestRef.getBytes(StandardCharsets.UTF_8)
            );

            long value = Integer.toUnsignedLong(
                java.nio.ByteBuffer.wrap(hash).getInt()
            );
            long bucket = value % 10_000;
            return bucket < rateBasisPoints;
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }
}
```

`rateBasisPoints=100` corresponds to 1%. This is a simple stable sampler example; production requires reviewing hash/bucket mapping, salt versioning, key management, collision properties, and inclusion probability calculation. Never pass raw emails/customer IDs into the sampler; use a pseudonymous reference generated from a trusted source. If rates vary by stratum, store the actual rate and policy version for each case.

## 19. Testing Content Capture and Sampling

Tests must prove two things: data is captured only when policy allows, and samples are selected according to the declared strategy.

### 19.1. Content Capture Tests

| Test | Scenario | Expected outcome |
|---|---|---|
| **CAP01 — Default off** | No explicit capture policy. | Raw content is not persisted. |
| **CAP02 — Policy denied** | Tenant/operation not permitted for capture. | No evaluation content record created. |
| **CAP03 — Secret marker** | Prompt/header has fake API key marker. | Marker does not appear in store/logs/traces. |
| **CAP04 — PII redaction** | Prompt contains email/phone marker. | Only redacted representation is persisted. |
| **CAP05 — RAG content** | Retrieved chunk has distinct marker. | Only source reference/count saved per policy. |
| **CAP06 — Tool arguments** | Arguments contain account/customer data. | Arguments removed or minimized per policy. |
| **CAP07 — Policy outage** | Policy service times out. | Does not fall back to raw capture. |
| **CAP08 — Redactor failure** | Detector/transform throws exception. | Case dropped/quarantined per policy; raw not persisted. |
| **CAP09 — Retention** | Case expires. | Content and derived copies handled per lifecycle. |
| **CAP10 — Access control** | User outside evaluation role reads case. | Backend denies access and audits. |

### 19.2. Sampling Tests

| Test | Scenario | Expected outcome |
|---|---|---|
| **SMP01 — Random rate** | Sample large population at fixed $p$. | Observed rate close to expected within statistical tolerance. |
| **SMP02 — Deterministic repeat** | Same pseudonymous reference and salt version. | Stable decision. |
| **SMP03 — Salt/version change** | Sampling version changes. | Metadata reflects new version; cohorts not silently mixed. |
| **SMP04 — Stratification** | Features/locales with different populations. | Each stratum reports count/rate separately. |
| **SMP05 — Triggered cohort** | Capture 100% of evaluator failures. | Cohort labeled diagnostic, not merged into baseline. |
| **SMP06 — Inclusion probability** | Strata with different rates. | Each case stores accurate $p$/weight metadata. |
| **SMP07 — Retry deduplication** | One logical request retries multiple times. | Case not duplicated beyond defined sampling unit. |
| **SMP08 — Missing cohort** | A locale/tenant has zero samples. | Report displays coverage gap, does not extrapolate score. |
| **SMP09 — Adaptive rate** | Rate changes during incident window. | Rate, trigger, and policy version are recorded. |
| **SMP10 — Reviewer selection** | Reviewer selects hard failure cases. | Manual cohort separated from random baseline. |

### 19.3. Checking Sample Distribution

Compare the sample against the population across permitted dimensions: feature, locale, model family, outcome, latency bucket, and time. If skewed, check eligibility, sampler, retries, missing data, and trigger rules. Do not add raw user/tenant IDs into metrics for comparison.

### 19.4. Statistical Testing Does Not Replace Privacy Testing

A sampler with the right distribution can still capture data violating policy. Conversely, policy may block PII well while sampling is skewed. Maintain two independent assertion suites: privacy/content safety and statistical sampling correctness.

## 20. Practical Exercise

A team wants to improve a RAG support assistant. Daily traffic is 100,000 requests:

- 85,000 successful RAG requests.
- 8,000 tool calling requests.
- 5,000 high-latency requests.
- 2,000 requests flagged as failed by the evaluator.

The team proposes saving 100% of prompts/responses from evaluator failures, 20% of high-latency requests, and 1% of remaining requests. Samples will be pushed into the trace backend shared with logs. Reviewers also pick "interesting" cases from support tickets. The weekly report computes pass rate by averaging all saved cases.

### Questions

1. Why is computing pass rate across all saved cases biased?
2. Which cohorts should be separated?
3. How do you estimate pass rate according to traffic distribution?
4. Should raw prompts/responses be stored in the trace backend? Why or why not?
5. Design a capture policy for prompts, retrieved chunks, tool arguments, and outputs.
6. What metadata must be saved to reproduce sampling decisions?
7. How should reviewer-selected cases be handled?
8. If the redactor times out, what should the system do?
9. Propose 5 content capture tests and 5 sampling tests.
10. What information should the report display besides pass rate?

### Suggested Answers

**1.** The sample intentionally oversamples high latency and evaluator failures; cohorts do not have equal inclusion probabilities. Reviewer-selected cases also introduce selection bias. An unweighted average does not represent traffic.

**2.** Separate `baseline_random`, `latency_triggered`, `evaluator_failure_triggered`, and `manual_review`. If needed, stratify the baseline by feature/locale/model version.

**3.** Use the random baseline with known sampling probabilities or a weighted estimator using inverse inclusion probability and population share. Report diagnostic cohorts separately.

**4.** Not by default. Traces only need metadata and an opaque case reference. Redacted content should live in a restricted evaluation store with separate policy, access, and retention.

**5.** Prompts/responses captured only when policy permits and after redaction; retrieved chunks store source refs/counts instead of text; tool arguments disabled by default or field-allowlisted; tool results store outcome codes.

**6.** Population definition, unit, strategy, stratum, inclusion probability, policy/sampler version, timestamp/bucket, prompt/model/pipeline version, and redaction version.

**7.** Tag as `manual-review` cohort, keep source/provenance, and do not merge into the random baseline without an appropriate weighting design.

**8.** Do not persist raw. Drop or quarantine per policy; record error category and a content-free redaction failure metric.

**9.** Content: default-off, policy denied, secret marker, PII redaction, redactor failure. Sampling: random rate, deterministic repeat, stratification, triggered cohort separation, inclusion probability.

**10.** Sample size, population definition, sampling strategy/rate, confidence interval, cohort coverage, exclusions, missing data, prompt/model/pipeline versions, and rubric version.

## 21. Key Takeaways

Controlling content capture starts with an explicit purpose and capture policy: operational telemetry uses metadata by default; raw prompts, responses, RAG chunks, and tool payloads are recorded only with appropriate scope, redaction, access control, and retention. Separate content capture from trace sampling and evaluation sampling. Build a random or stratified baseline to estimate quality; use error/latency/complaint-triggered and manual review cohorts for diagnostics, labeled separately to avoid selection bias. Store population definitions, sampling strategies, inclusion probabilities, policy versions, and pipeline versions for reproducibility. Persist after policy, minimization, redaction, and validation into a dedicated evaluation store; test privacy and statistical correctness independently. That way, the team still gets solid data to improve relevance, fact checking, RAG, and tool calling without indiscriminately recording user content.

### References

- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): sampling traces and head/tail options.
- [OpenTelemetry — Handling Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/): handling sensitive data in telemetry.
- [OpenTelemetry Collector — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor): conditional trace sampling; check deployed version.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation lifecycle and metadata.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): observing Spring AI components by version.
- [NIST — SP 800-188 De-Identifying Government Datasets](https://csrc.nist.gov/pubs/sp/800/188/final): considerations for de-identification and data sharing.
- [NIST — Privacy Framework](https://www.nist.gov/privacy-framework): privacy risk governance.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): controlling data written to logs.
- [OWASP — User Privacy Protection Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/User_Privacy_Protection_Cheat_Sheet.html): protecting user data.
- [OpenIntro — Statistics](https://www.openintro.org/book/os/): foundations of sampling, estimation, and uncertainty.
