# Separating Log Metadata from Prompt and Response Content

A Spring AI chatbot just answered a policy question incorrectly. A developer wants to inspect the request sent to the model and the response returned by the model. They enable DEBUG for the entire HTTP client, print the ChatClient request object to logs, and log the response body for “easy debugging.” Within minutes, the centralized logs contain system prompts, user questions, retrieved internal document snippets, tool arguments, and response bodies. This data gets replicated across multiple collectors, search indexes, dashboards, and backups; far more people have permission to read logs than are permitted to view the underlying source data.

This is a common observability design mistake: **metadata describing an AI interaction gets mixed with the content of that interaction itself**.

Metadata tells you which request ran, which model/provider handled it, which prompt version was used, how long it took, how many tokens were consumed, what status it ended with, and which evidence reference exists. Prompt/response content is the actual payload: system/developer instructions, user messages, conversation history, retrieved context, tool arguments/results, and model output. These two categories serve different purposes and require separate storage policies, access controls, retention periods, and handling rules.

In the **SPRING_AI_EVALUATION_OBSERVABILITY** module, this lesson helps design the boundary between log metadata and content evidence. The goal is to investigate Spring AI quality, latency, cost, and errors without inadvertently putting raw prompts or responses into the log stream. When content needs to be inspected for evaluation, the system uses controlled capture into an evidence store; logs keep only permitted metadata and references.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish metadata, prompt content, response content, retrieved context, and tool payloads.
2. Explain why log metadata and content evidence require two separate policies.
3. Design an event schema containing only allowlisted metadata.
4. Track model/provider, prompt version, token usage, latency, and outcome without logging raw content.
5. Identify points across Spring AI, SDKs, HTTP clients, and logging frameworks that can leak prompts/responses.
6. Separate application logs from an encrypted, access-controlled evidence store.
7. Build content capture policies by purpose, environment, tenant, and data classification.
8. Apply redaction, pseudonymization, and retention properly.
9. Understand the limits of hashing, masking, and sampling.
10. Use SLF4J/Logback to emit safe metadata.
11. Design tests verifying secrets and raw content do not appear in logs.
12. Investigate a case using metadata and evidence references.
13. Build a runbook for handling incidents when prompts/responses leak into logs.

## 2. Metadata and Content Answer Two Different Kinds of Questions

**Metadata** describes how an operation happened. **Content** is the actual data sent or received.

| Category | Example | Question Answered |
| --- | --- | --- |
| Request metadata | request ID, operation, timestamp | Which request ran? |
| Model metadata | provider, model ID, parameters | Which model processed it? |
| Prompt metadata | template version, digest, message count | Which version built the prompt? |
| Usage metadata | input/output tokens, cached tokens | How many resources were consumed? |
| Timing metadata | duration, time to first token | Which stage was slow? |
| Outcome metadata | finish reason, status, error code | How did execution end? |
| Prompt content | system/user/developer messages | What content did the model actually receive? |
| Context content | retrieved chunks, memory, documents | What data was placed into context? |
| Response content | text, structured output, refusal | What did the model actually answer? |
| Tool content | arguments, tool result | What did the model request from and receive from tools? |

Example metadata of a model call:

~~~json
{
  "event.name": "ai.model.call.completed",
  "event.version": 1,
  "run.id": "support-eval-v5",
  "case.id": "POLICY-017",
  "attempt.id": "POLICY-017-attempt-1",
  "model.call.id": "model-call-8f31",
  "ai.provider": "example-provider",
  "ai.model.requested": "chat-model-stable",
  "prompt.template.version": "support-prompt-v7",
  "prompt.digest": "sha256:...",
  "usage.input_tokens": 1680,
  "usage.output_tokens": 185,
  "duration.ms": 842,
  "outcome": "SUCCESS",
  "prompt.content.status": "NOT_LOGGED",
  "response.content.status": "STORED_AS_EVIDENCE"
}
~~~

This is metadata, with no raw prompt or response. Investigators can still identify the model call and prompt version; if authorized, they open the evidence artifact via a separately managed reference.

### 2.1. Content Is Not Only Plain Text Strings

In AI applications, content can include:

- System/developer instructions.
- User prompts and conversation history.
- Memory or summaries fed to the model.
- Retrieved documents, chunks, and reranker outputs.
- Tool definitions, arguments, and tool results.
- Model text responses, JSON outputs, or refusals.
- Images, audio, video, file attachments, or multimodal payloads.
- Embeddings or intermediate data from which source content can be inferred.

Do not assume only fields named prompt or response hold sensitive data. An exception message, URL, tool result, document title, or trace attribute can also contain content.

## 3. Why Metadata Should Not Be Mixed with Raw Content

Raw content in logs causes multiple problems at once.

**Over-expanded access.** Logs are often read by developers, SREs, support, security, and third-party systems. Those audiences may not be authorized to view conversations or source documents.

**Data proliferation.** A single log event can be forwarded to collectors, search clusters, archives, backups, and SIEMs. Deleting one copy does not guarantee all copies are deleted.

**Mismatched retention.** Operational logs are often kept for days/weeks; evaluation evidence may need a different retention window. Mixing them makes deleting or retaining for the right purpose harder.

**Increased cost.** Long prompts/contexts inflate log volume, indexing costs, and network traffic.

**Poor cardinality and querying.** Raw text is a poor field for grouping/aggregating; large payloads bloat indexes and slow down queries.

**Prompt injection risks into operational tooling.** User content may contain newlines, terminal escape sequences, HTML, or strings mimicking log entries. Raw content in log viewers can mislead operators or exploit parsers.

**Secret and personal data leaks.** Prompts may contain API keys, account IDs, emails, contract details, health data, or internal information.

**Loss of downstream control.** Once content enters a log pipeline, consumers may build dashboards/exports without knowing the classification of the underlying data.

### 3.1. Log Level Is Not a Privacy Boundary

Putting raw prompts at DEBUG does not make them safe. DEBUG can be enabled temporarily in production, collected in staging, or persisted in local files. Do not rely on log levels to protect content.

### 3.2. Sampling Is Not Redaction

Sampling reduces the number of events logged; it does not strip sensitive content from the remaining events. A prompt logged on 1% of requests can still be a data incident.

### 3.3. Hashing Does Not Replace Content Policy

A digest helps verify integrity relative to a trusted value. It does not turn sensitive data into harmless data, prove content correctness, or allow reviewers to understand the prompt's semantics.

## 4. Classify Data Before Designing Logs

A sound schema starts with data classification. Every field should have a purpose, owner, sensitivity level, and handling policy.

| Classification | Example | Handling |
| --- | --- | --- |
| PUBLIC | event name, public operation type | Can be logged per policy |
| INTERNAL | service version, model family, stage | Log for operational access |
| CONFIDENTIAL | tenant pseudonym, document reference, prompt digest | Restrict access and retention |
| SENSITIVE_CONTENT | prompt, response, retrieved context, tool payload | Do not log by default; controlled evidence store |
| SECRET | API key, password, bearer token, signing key | Never log or store in standard evidence |

Classification names are organizational policy examples. What matters is having clear definitions and applying them consistently.

### 4.1. Metadata Can Also Be Sensitive

A document ID can reveal a customer code. A model route can reveal internal strategy. A prompt digest can allow linking two requests with identical content. A tenant ID or case ID can be identifying data.

Therefore, “metadata” does not mean “public.” Every metadata field still needs sensitivity and access-control assessment.

### 4.2. Content Can Appear in Unexpected Fields

Commonly overlooked sources:

- exception messages containing request bodies or URL queries.
- HTTP wire logging containing headers and bodies.
- SDK debug logs containing serialized requests/responses.
- Tool arguments logged via toString().
- JSON serialization of an entire ChatRequest or ChatResponse.
- MDC containing user input or tenant data.
- Trace span attributes recording prompts/completions.
- Metrics tags receiving document names or tool arguments.
- Access logs recording query strings with tokens.
- Error trackers automatically capturing local variables.

Data classification must cover the entire path, not just application-level loggers in services.

## 5. Designing Metadata Schemas with Allowlists

Each event type should contain only fields needed for observability. Never pass an entire request object to a logger and try to strip sensitive fields afterward.

A model call metadata schema might include:

| Field | Type | Purpose |
| --- | --- | --- |
| event.name | string | Event classification |
| event.version | integer | Schema version |
| timestamp | UTC timestamp | Timestamp |
| service.name | string | Producer |
| environment | enum/string | dev/test/staging/prod |
| run.id | opaque ID | Evaluation run |
| case.id | opaque/pseudonymous ID | Dataset case |
| attempt.id | opaque ID | Execution attempt |
| model.call.id | opaque ID | Model invocation |
| ai.provider | bounded string | Provider |
| ai.model | bounded string | Requested/resolved model |
| prompt.template.version | bounded string | Prompt release |
| prompt.digest | digest | Policy-compliant fingerprint |
| usage.input_tokens | integer/unknown | Input usage |
| usage.output_tokens | integer/unknown | Output usage |
| duration.ms | number | Latency |
| outcome | enum | SUCCESS/FAILURE |
| content.capture.status | enum | NOT_CAPTURED/STORED/REDACTED |
| evidence.ref | opaque reference | Evidence lookup if permitted |
| trace.id/span.id | tracing IDs | Correlation if available |

### 5.1. Do Not Log Raw Text in Metadata Fields

Avoid fields like:

- prompt.preview
- response.summary
- first.200.characters
- user.question
- retrieved.document.text
- tool.arguments.json

Even a short preview is still content. If an organization allows certain transformed content, it must define separate classification, redaction, and purpose; do not put them into operational logs by default.

### 5.2. Keep Unknown Distinct from Zero

If a provider does not return token usage, record status NOT_PROVIDED or leave usage fields absent per schema. Do not assign 0. If a response times out and it is unknown whether the provider processed the request, record usage UNKNOWN. Zero is a real measurement; unknown indicates missing evidence.

### 5.3. Bounded Values

Provider, operation, model family, stage, status, and environment should use controlled value sets. Never put prompt text, customer names, or dynamic URLs into labels. ID fields can have high cardinality in logs, yet still require pseudonymization and retention policies.

## 6. Data Boundaries Across the Spring AI Pipeline

A request may be transformed across multiple steps. Every step must separate metadata from content.

~~~mermaid
flowchart TD
    A["User request / conversation"] --> B["Prompt assembly"]
    B --> C["Retrieval + memory"]
    C --> D["Effective model request"]
    D --> E["ChatModel / provider"]
    E --> F["Model response"]
    F --> G["Tool execution / post-processing"]
    G --> H["Final answer"]
    B --> L["Metadata logs"]
    C --> L
    D --> L
    E --> L
    F --> L
    G --> L
    H --> L
    D --> X["Secure evidence capture (policy gated)"]
    F --> X
    G --> X
    H --> X
    L --> M["Operational log backend"]
    X --> N["Evidence store with separate ACL/retention"]
~~~

Metadata logs can record prompt version, retrieval count, model ID, duration, token usage, finish reason, and status. Evidence capture can store rendered prompts or answers if policy allows. The two data paths have different permissions and retention.

### 6.1. Prompt Assembly

Record template version, digest, message count, role types, estimated token count, and capture status. Do not record the body of individual messages.

### 6.2. Retrieval

Record corpus/index version, top-k, result count, selected count, filters version, duration, and retrieval evidence reference. Chunk text is content; document IDs can be sensitive.

### 6.3. Model Call

Record provider/model, parameters, usage, finish reason, permitted request correlation ID, duration, and outcome. Prompt and response bodies need separate policies.

### 6.4. Tool Execution

Record tool name/schema version, validation result, authorization decision, execution status, duration, and opaque operation reference. Tool arguments/results can contain sensitive data; do not serialize raw objects.

### 6.5. Final Answer and Evaluation

Record answer artifact reference, evaluator ID, rubric version, judge version, metric name/status, and score. There is no need to copy the full answer or evaluator feedback into operational logs.

## 7. Prompt Content: What Really Needs to Be Stored?

A prompt sent to a model can consist of many parts:

- System instructions.
- Developer instructions.
- User message.
- Conversation history.
- Memory/advisor content.
- Retrieved context.
- Tool definitions.
- Response format/schema.
- Provider-specific metadata.

The template file alone is not enough to reconstruct the actual request. That does not mean the raw rendered prompt must go into logs.

### 7.1. Metadata Suffices for Many Operational Questions

Example:

~~~json
{
  "event.name": "ai.prompt.assembled",
  "event.version": 1,
  "run.id": "support-eval-v5",
  "case.id": "POLICY-017",
  "attempt.id": "POLICY-017-attempt-1",
  "prompt.template.version": "support-prompt-v7",
  "prompt.template.digest": "sha256:...",
  "prompt.message.count": 4,
  "prompt.role.count.system": 1,
  "prompt.role.count.user": 1,
  "prompt.role.count.assistant": 1,
  "prompt.role.count.context": 1,
  "prompt.token_estimate": 1680,
  "prompt.content.status": "NOT_LOGGED",
  "outcome": "SUCCESS"
}
~~~

Role count fields are conventions of the sample event schema. Do not log role bodies.

### 7.2. When Is the Rendered Prompt Needed?

Some quality questions need to know which context the model actually received. For example, groundedness needs actual effective context; prompt regressions may require comparing rendered prompts. In those cases, use a dedicated evidence capture service with:

- Clear capture purpose.
- Appropriate policy/approval.
- Tenant and environment scope.
- Data classification.
- Redaction profile.
- Encryption at rest and in transit.
- Access control/audit logs.
- Retention/deletion policy.
- Content digest and schema version.
- Opaque artifact reference in logs.

If policy prohibits capture, record NOT_CAPTURED and accept the investigative limitation. Never move raw content into operational logs to compensate.

### 7.3. Prompt Version and Digest

Template version identifies the template release. Digest helps detect unexpected template content changes. A digest of the rendered prompt can enable linking requests with identical content; assess this risk before logging. Do not hash secrets or low-entropy sensitive data as a way to pseudonymize.

## 8. Response Content: Metadata Is Not the Answer

A model response can be plain text, JSON, a refusal, a tool call, or streaming chunks. Metadata tells you how the response completed; content is the actual returned data.

Metadata example:

~~~json
{
  "event.name": "ai.model.response.completed",
  "event.version": 1,
  "model.call.id": "model-call-8f31",
  "ai.model": "chat-model-stable",
  "finish.reason": "STOP",
  "response.format": "TEXT",
  "response.byte_count": 842,
  "response.content.status": "STORED_AS_EVIDENCE",
  "response.evidence.ref": "evidence-artifact-991",
  "usage.output_tokens": 185,
  "duration.ms": 842,
  "outcome": "SUCCESS"
}
~~~

Byte count and token count are metadata, yet can reveal approximate content length. Weigh this for sensitive workloads.

### 8.1. Do Not Log Response Previews

These patterns still log content:

- response.substring(0, 200)
- firstLine
- response.toString()
- JSON response body
- “safe summary” generated by another model

A summary can still contain personal data or secrets just like a raw response. If summaries are needed, they require separate policy and review; do not treat summaries as metadata by default.

### 8.2. Streaming Responses

Do not log individual tokens/chunks. You can log:

- time to first token.
- chunk count.
- total output tokens if provided by the provider.
- total duration.
- finish reason.
- stream completion status.
- response evidence reference if permitted.

If a stream is canceled mid-way, record PARTIAL/CANCELLED/UNKNOWN per semantics; never assume the output completed.

### 8.3. Refusals and Safety Outcomes

You can log response.outcome=REFUSAL or a standardized reason code. There is no need to log full refusal text. If content auditing is needed, store secure evidence per policy.

## 9. Retrieved Context, Memory, and Tool Payloads Are Also Content

Prompts/responses get the most attention, yet intermediate data can be equally sensitive.

| Data | Loggable Metadata | Content to Protect |
| --- | --- | --- |
| Retrieved documents | corpus version, result count, rank summary | chunk text, sensitive titles |
| Conversation memory | memory policy/version, message count | conversation history |
| Tool arguments | tool name, schema version, validation status | actual arguments |
| Tool results | result status, duration, opaque operation ref | order/customer/account data |
| Image/audio/file | media type, byte size, processing status | bytes, transcript, OCR |
| Embedding | model/version, dimensions, duration | vectors and inferable source data |
| Evaluator feedback | metric, verdict, rubric version | free-form feedback that may quote answers |

### 9.1. Document IDs Can Leak Information

An ID like customer-123-contract-termination reveals information even without paragraphs. Use opaque/pseudonymous references or secure evidence IDs. Do not log document titles if titles contain personal/customer names.

### 9.2. Tool Arguments Are Not Metadata

Tool name and schema version are metadata. JSON arguments are content. Never log the full arguments object; pick approved safe status/fields or use an evidence reference.

### 9.3. Multimodal Content

Images/audio/video can contain faces, voices, documents, locations, or identifying data. Log only media type, byte size, processing status, and an opaque ref when appropriate. Do not store base64 or transcripts in operational logs.

## 10. Two Data Stores with Two Policies

Recommended design separates:

**Operational log store**

- Metadata events and error codes.
- Run/case/attempt correlation IDs per policy.
- Model/provider/versions.
- Token usage, duration, status.
- Opaque evidence refs.
- Shorter retention and operational access.

**Evidence store**

- Rendered prompt, answer, effective context, tool payload, or evaluator details if permitted.
- Encryption at rest/in transit.
- Tenant-scoped access control.
- Read-access audit logs.
- Purpose- and classification-based retention.
- Redaction/version lineage.
- Content digests and immutable artifact IDs.

### 10.1. Do Not Use the Log Backend as an Evidence Store

Log backends are typically optimized for search, aggregation, and short retention. They do not necessarily provide tenant isolation, per-artifact authorization, deletion workflows, or access auditing suited for raw content.

### 10.2. Opaque Evidence References

Logs can store:

~~~json
{
  "evidence.ref": "ev_01JVB8K8M4Y7W8N1",
  "evidence.status": "AVAILABLE",
  "evidence.classification": "CONFIDENTIAL"
}
~~~

This reference is not a direct-access URL. Viewers must call the evidence service, which checks identity, tenant, role, purpose, and policy at read time.

### 10.3. Avoid Signed URLs in Logs

A signed URL can act as a bearer credential. If copied into a ticket, chat, or search index, anyone could open the artifact while the URL remains valid. Use opaque IDs and an authorization gateway.

## 11. Content Capture Policy

Not every environment or case is allowed to capture raw content. Policy should be evaluated at runtime based on purpose, classification, environment, tenant, and consent/legal basis if applicable.

A capture decision can have statuses:

| Status | Meaning |
| --- | --- |
| DISABLED | Capture disabled by policy |
| ALLOWED | Artifact can be stored within scope |
| REDACT_ONLY | Only redacted version may be stored |
| DENIED | Capture not permitted |
| NOT_APPLICABLE | Event has no content |
| FAILED | Policy allowed, but storage/capture failed |

### 11.1. Safe by Default

Operational logging does not log prompt/response bodies by default. Content capture must be an explicit decision enabled by purpose and scope. Never enable global capture just because one case is hard to debug.

### 11.2. Environment Separation

- Local development: use synthetic data or approved fixtures.
- Automated tests: fixtures free of real data.
- Staging: use synthetic/pseudonymized data; capture per policy.
- Production: restricted capture with purpose, approval, and access audit if required.

Environment names do not automatically grant capture rights. Staging can still hold production data if data is copied without controls.

### 11.3. Purpose-Bound Capture

A policy may allow capturing a case during an incident investigation. Record purpose code, ticket/incident reference, scope, expiry, and approver. Once expired, policy stops capture automatically and artifacts follow retention rules.

### 11.4. Do Not Use a Feature Flag as the Sole Authorization

A feature flag log-prompt=true is insufficient. Server-side authorization, tenant scope, data classification, expiry, and auditing are required. Operators should not enable raw capture with an uncontrolled toggle.

## 12. Redaction, Masking, and Pseudonymization

These three techniques are not the same.

- Redaction: removing portions of data.
- Masking: replacing part with masking characters, such as ****1234.
- Pseudonymization: replacing identifiers with tokens/aliases linkable via a controlled key or mapping.

Examples:

| Input | Redacted | Masked | Pseudonymized |
| --- | --- | --- | --- |
| Email | [REDACTED] | j***@example.com | user_7F2A |
| Account | [REDACTED] | ****4321 | acct_A91C |
| API token | [REDACTED] | Do not keep prefixes unnecessarily | Do not use arbitrarily reversible aliases |
| Prompt body | Not captured | Do not take previews only | Do not hash directly as pseudonymization |

### 12.1. Redaction Must Be Schema-Aware

An email regex may miss phone numbers, account IDs, access tokens, addresses, or internal data. Redact by typed fields and data classification before serialization. For free-form content, use appropriate detectors and treat results as best effort; never claim guaranteed removal of all sensitive data.

### 12.2. Redaction Can Remove Evaluation Meaning

Stripping entity names or monetary amounts may prevent an evaluator from checking factual correctness. Record the redaction profile/version and evidence status clearly. If redacted content is insufficient for scoring, the verdict must be NOT_EVALUATED or follow a defined method; never infer results from data-loss versions.

### 12.3. Pseudonymization Needs Key/Mapping Management

Directly hashing emails is vulnerable to dictionary attacks. If stable linkage is needed, use keyed HMAC or a tokenization service with key management, rotation, and access control. Never log keys or mapping tables.

### 12.4. Redaction Lineage

A redacted version is a new artifact, referencing the source per policy with its own redaction profile/version, timestamp, and digest. Do not overwrite the raw artifact. If the raw artifact is deleted per policy, lineage must record the appropriate status without keeping disguised copies.

## 13. Hashes, Digests, and Their Limits

Digests of prompts or responses can be logged to compare versions or detect byte changes, but their limits must be understood.

**Digests do not hide all information.** For guessable or low-entropy content, attackers can hash candidate values and compare.

**Digests do not prove content correctness.** Hashing a wrong answer still yields a valid digest.

**Digests do not replace raw evidence.** You cannot read a prompt back from SHA-256.

**Digests do not prove provenance by themselves.** If an attacker alters both an artifact and its digest in unprotected storage, comparisons can still be fooled.

If digests are needed:

- Hash bytes using versioned canonicalization.
- Use SHA-256 or a policy-approved algorithm.
- Record algorithm and canonicalization version.
- Protect manifests/digests with trusted storage or signatures when needed.
- Evaluate privacy/linkability before logging digests.
- Never hash secret values or low-entropy identifiers to pseudonymize.

## 14. Spring AI: Places Likely to Leak Content Unintentionally

An application may never call a logger directly yet still leak content into logs.

### 14.1. ChatClient Request/Response Logging

Avoid logging full ChatClient prompt or response objects. An object can contain messages, metadata, tool calls, and content. Log allowlisted event DTOs instead.

### 14.2. Observation/Trace Conventions

Spring AI uses observation/metrics integration in the Micrometer ecosystem. Depending on version, observation conventions, and configuration, prompt/completion content may be added to observation metadata when corresponding capture options are enabled. Check documentation for your exact version; do not assume every span holds only metadata.

If policy requires metadata-only:

- Do not enable prompt/completion capture in observations.
- Inspect actual span attributes at the exporter.
- Do not add raw content via custom observation conventions.
- Use opaque evidence refs if linking is needed.
- Test both in-memory spans and exported telemetry.

### 14.3. HTTP Client Wire Logging

HTTP client debug logging can record URLs, headers, request bodies, and response bodies. With AI providers, the body is literally the prompt and response. Never enable full wire logging in production. If protocol debugging is needed, use synthetic payloads and isolated environments or verified sanitizers.

### 14.4. SDK Debug Logging

Some SDKs log requests/responses or provider error bodies on their own. Check logger categories and dependency versions. Never conclude a log stream is safe merely because application code does not print prompts.

### 14.5. Exceptions and Retry Wrappers

Exceptions can carry request bodies, response bodies, endpoint URLs, or headers. Do not log unvetted exception messages/stack traces into broad indexes. Produce safe error codes, statuses, retry dispositions, and permitted provider request IDs.

### 14.6. Actuator and Configuration Diagnostics

Diagnostic endpoints can expose property values, bean state, or environment data. Secure management endpoints, sanitize sensitive keys, and never dump endpoint responses into regular logs.

### 14.7. Tool Callbacks

Tool callbacks receive arguments and return results. Never call toString() on arguments or serialize objects for debugging. Record tool name/schema, validation, authorization, duration, outcome, and opaque operation/evidence references.

## 15. Java: Metadata DTO Without Raw Content

Create a dedicated DTO for metadata. Because raw prompts/responses are not fields of this type, loggers cannot accidentally serialize them.

~~~java
import java.time.Instant;
import java.util.Objects;

public record ModelInteractionMetadata(
        Instant timestamp,
        String eventName,
        int eventVersion,
        String runId,
        String caseId,
        String attemptId,
        String modelCallId,
        String provider,
        String requestedModel,
        String promptVersion,
        String promptDigest,
        Integer inputTokens,
        Integer outputTokens,
        long durationMs,
        String outcome,
        String contentCaptureStatus,
        String evidenceRef) {

    public ModelInteractionMetadata {
        Objects.requireNonNull(timestamp);
        Objects.requireNonNull(eventName);
        Objects.requireNonNull(provider);
        Objects.requireNonNull(requestedModel);
        Objects.requireNonNull(outcome);
        Objects.requireNonNull(contentCaptureStatus);

        if (eventVersion < 1) {
            throw new IllegalArgumentException("eventVersion must be >= 1");
        }
        if (durationMs < 0) {
            throw new IllegalArgumentException("durationMs must be >= 0");
        }
        if (inputTokens != null && inputTokens < 0) {
            throw new IllegalArgumentException("inputTokens must be >= 0");
        }
        if (outputTokens != null && outputTokens < 0) {
            throw new IllegalArgumentException("outputTokens must be >= 0");
        }
    }
}
~~~

This is a metadata DTO; prompt bodies, response bodies, tool arguments, and headers are absent. In a real system, use enums for outcome/capture status and validate provider/model values against a schema.

### 15.1. SLF4J Logger Accepting Only Metadata DTOs

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class ModelMetadataLogger {

    private static final Logger log =
            LoggerFactory.getLogger(ModelMetadataLogger.class);

    public void completed(ModelInteractionMetadata event) {
        var builder = log.atInfo()
                .addKeyValue("event.name", event.eventName())
                .addKeyValue("event.version", event.eventVersion())
                .addKeyValue("run.id", event.runId())
                .addKeyValue("case.id", event.caseId())
                .addKeyValue("attempt.id", event.attemptId())
                .addKeyValue("model.call.id", event.modelCallId())
                .addKeyValue("ai.provider", event.provider())
                .addKeyValue("ai.model.requested", event.requestedModel())
                .addKeyValue("prompt.template.version", event.promptVersion())
                .addKeyValue("duration.ms", event.durationMs())
                .addKeyValue("outcome", event.outcome())
                .addKeyValue("content.capture.status",
                        event.contentCaptureStatus());

        if (event.promptDigest() != null) {
            builder.addKeyValue("prompt.digest", event.promptDigest());
        }
        if (event.inputTokens() != null) {
            builder.addKeyValue("usage.input_tokens", event.inputTokens());
        }
        if (event.outputTokens() != null) {
            builder.addKeyValue("usage.output_tokens", event.outputTokens());
        }
        if (event.evidenceRef() != null) {
            builder.addKeyValue("evidence.ref", event.evidenceRef());
        }

        builder.log("AI model interaction completed");
    }
}
~~~

Requires the SLF4J 2.x fluent API and a backend/encoder outputting key-value pairs. Do not add a DEBUG logger printing prompts at call sites of this method.

### 15.2. Do Not Pass ChatResponse Into the DTO

Extract only necessary metadata from responses: finish reason, usage, model metadata, provider request ID, and status. Never pass entire ChatResponse, Generation, or Message objects to the logger.

## 16. Content Capture via an Evidence Service

When prompts/responses must be saved for evaluation, invoke a dedicated service. This service evaluates policy and writes artifacts to a store with encryption, access control, and auditing. Loggers receive only capture result metadata.

~~~java
public enum CaptureDecision {
    ALLOWED,
    REDACT_ONLY,
    DENIED,
    DISABLED
}

public enum EvidenceStatus {
    STORED,
    REDACTED,
    NOT_CAPTURED,
    DENIED,
    FAILED
}

public record EvidenceCapturePolicy(
        CaptureDecision decision,
        String purposeCode,
        String classification,
        String redactionProfile,
        String retentionPolicy,
        String tenantScope) {}

public record EvidenceArtifactMetadata(
        String artifactId,
        String artifactType,
        String contentDigest,
        String classification,
        String redactionProfile,
        String retentionPolicy) {}

public record EvidenceCaptureResult(
        EvidenceStatus status,
        String evidenceRef,
        String contentDigest) {}
~~~

These types are illustrative contracts. Real systems should validate policies and use version-controlled enums/schemas.

### 16.1. Store Contract

~~~java
public interface SecureEvidenceStore {

    EvidenceArtifactMetadata store(
            String artifactType,
            byte[] approvedContent,
            EvidenceCapturePolicy policy,
            String parentAttemptId);
}

public interface ContentRedactor {
    byte[] redact(
            String artifactType,
            byte[] rawContent,
            String redactionProfile);
}
~~~

The contract should require the store to encrypt data, enforce tenant/role authorization, record access audits, honor retention, and return an opaque artifact ID. Never return long-lived signed URLs to put in logs.

### 16.2. Capture Rules

1. Evaluate policy before persisting.
2. If DISABLED or DENIED, do not call storage.
3. If ALLOWED, persist with encryption and ACLs.
4. If REDACT_ONLY, run the redactor before storage.
5. If the redactor fails, never fall back to storing raw content.
6. If storage fails, return FAILED and log sanitized error metadata.
7. Return an opaque artifact ID; never return a bearer URL into logs.
8. Record capture status, classification, redaction profile, and retention metadata.

This is a vital architectural boundary: loggers never receive raw content; the evidence service is the sole component permitted to handle policy-driven capture.

### 16.3. Fail Closed When Policy Is Unknown

If the policy service is unreachable, never default to ALLOWED. For raw content capture, the safe choice is usually not to capture and to record FAILED/NOT_CAPTURED per defined semantics. Business requests may continue if evidence is optional; release/evaluation workflows may need to halt if evidence is mandatory.

### 16.4. Do Not Log Storage Errors with Content

When the evidence store fails, log error code, artifact type, attempt ID, storage backend, and retry disposition. Do not log byte arrays, raw prompts, responses, or unsanitized exception messages.

## 17. Pre-Capture and Post-Capture Redaction

If policy allows storing only redacted versions, redaction must happen before bytes are sent to the store.

~~~mermaid
flowchart TD
    A["Raw prompt/response in memory"] --> B["Policy decision"]
    B -->|DENIED / DISABLED| C["Do not persist content"]
    B -->|ALLOWED| D["Secure encrypted evidence store"]
    B -->|REDACT_ONLY| E["Schema-aware redactor"]
    E --> F["Validate redaction result"]
    F --> G["Secure evidence store"]
    D --> H["Opaque artifact reference"]
    G --> H
    H --> I["Metadata log"]
~~~

### 17.1. Redaction Failure

If the redactor fails or is uncertain, never fall back to saving raw content. Record capture status FAILED or DENIED per policy and report an evidence gap.

### 17.2. Do Not Treat Masking as Data Deletion

Partially masking an email or account may still be enough to identify someone. Evaluate linkability and re-identification risk. For secrets, do not keep prefixes/suffixes without a clear requirement.

### 17.3. Versioned Redaction Profiles

Record the redaction profile/version and when it was applied. When changing algorithms, creating a new artifact may be necessary; never silently modify older artifacts already referenced by reports.

## 18. Traces and Metrics Should Not Contain Content

Observability is not just logs. Prompts/responses can also slip into trace attributes, metric labels, or exemplars if instrumentation is configured carelessly.

### 18.1. Trace Attributes

Use metadata fields like operation, provider, model family, stage, status, and version. Do not add raw prompts, responses, retrieved chunks, tool arguments, or user identities to default span attributes.

Trace ID/span ID are for correlation, not content evidence.

### 18.2. Metrics Labels

Labels should have low cardinality:

- provider.
- model family.
- operation.
- stage.
- outcome.
- environment.
- bounded error code.

Do not use prompt text, response text, case IDs, tenant IDs, trace IDs, document IDs, or tool arguments as metric labels.

### 18.3. Exemplars

An exemplar can carry a trace ID to jump to the corresponding trace. It should not contain raw content or PII. Check exemplar exporters and backend policies.

### 18.4. Spring AI Observation Configuration

Check the exact Spring AI/Spring Boot/Micrometer version deployed. Some instrumentations offer options to include prompts/completions or content-bearing metadata. When metadata-only is required, keep content capture disabled and test exported spans. Never rely on defaults from a different version.

## 19. Error Handling and Exception Sanitization

Exceptions can carry more data than a class name and status code. For instance, HTTP client exceptions can include request URLs, response bodies, headers, or serialized prompts.

A safe error event might record:

~~~json
{
  "event.name": "ai.model.call.failed",
  "event.version": 1,
  "run.id": "support-eval-v5",
  "case.id": "POLICY-017",
  "attempt.id": "POLICY-017-attempt-1",
  "model.call.id": "model-call-8f31",
  "ai.provider": "example-provider",
  "error.code": "AI_PROVIDER_RATE_LIMITED",
  "error.category": "DEPENDENCY",
  "error.retryable": true,
  "retry.after.ms": 2000,
  "error.message.safe": "Provider rate limit reached",
  "exception.type": "ProviderRateLimitException",
  "request.content.status": "NOT_LOGGED",
  "trace.id": "actual-trace-id"
}
~~~

### 19.1. Safe Error Mapping

Build an adapter translating exceptions into:

- stable error code.
- exception type/class.
- provider HTTP status or SDK code.
- retry disposition.
- sanitized message.
- provider request ID if permitted by policy.

Do not write verbatim exception messages to broad indexes without vetting. Stack traces may be kept in restricted sinks, yet cause chains and suppressed exceptions still need inspection.

### 19.2. Avoid Duplicate Logging

Lower layers can rethrow; only the boundary deciding retry/fail should emit the primary actionable error event. If every layer logs the raw exception, content may be repeated across multiple places.

### 19.3. HTTP Wire Logs

Set a dedicated policy for HTTP request/response logging. Production should disable body/header logging for AI providers unless a tested sanitizer, narrow scope, and strict time limit are in place. Never enable full wire logging just to debug one case.

## 20. Retention, Access Control, and Deletion

Metadata logs and content evidence should not share the same retention policy.

| Store | Data | Suggested Policy |
| --- | --- | --- |
| Operational logs | metadata, error codes, durations | Operational and compliance retention |
| Metrics | aggregate measurements | Observability backend retention |
| Traces | spans and bounded attributes | Tracing policy sampling/retention |
| Evidence store | prompt/response/context/tool payload | Purpose-bound retention, strict ACL |
| Audit store | who accessed/changed/approved | Integrity and audit-policy retention |

### 20.1. Access Control at Read Time

Do not check permissions only at capture time. Every time evidence is opened, check user/service identity, tenant, purpose, artifact classification, and current policy. Access rights may be revoked after an artifact is created.

### 20.2. Access Audits

Log who viewed an artifact, when, for what purpose, the authorization decision, and artifact ID. Do not write raw content into access audit logs.

### 20.3. Deletion and Retention Expiry

When an artifact expires or is deleted per policy, update evidence status and retain only minimal permitted metadata. Do not keep raw content in logs, caches, traces, or other backups to evade deletion. Retention of copies and downstream exports must be understood.

### 20.4. Incident Containment

If raw prompts/responses leak into logs:

1. Stop the source emitting content logs.
2. Restrict access to affected indexes and exports.
3. Determine time range, services, tenants, and sinks affected.
4. Identify data types and any secrets/PII that may have appeared.
5. Apply deletion/retention holds per incident policy.
6. Rotate/revoke credentials if secrets could have been exposed.
7. Record an audit/incident entry without repeating raw content.
8. Test the updated configuration to confirm unintended capture no longer occurs.

Do not delete logs ad hoc in a way that destroys incident evidence; follow security/privacy response policy.

## 21. JUnit: Testing Metadata DTOs and Preventing Content Fields

The following test verifies the metadata DTO has no record components for raw prompts/responses.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.lang.reflect.RecordComponent;
import java.time.Instant;
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class ModelInteractionMetadataTest {

    @Test
    void metadataRecordDoesNotContainRawContentFields() {
        Set<String> names = Arrays.stream(
                        ModelInteractionMetadata.class.getRecordComponents())
                .map(RecordComponent::getName)
                .collect(Collectors.toSet());

        assertFalse(names.contains("prompt"));
        assertFalse(names.contains("response"));
        assertFalse(names.contains("context"));
        assertFalse(names.contains("toolArguments"));
        assertFalse(names.contains("requestBody"));
    }

    @Test
    void metadataRequiresValidVersionAndNonNegativeDuration() {
        assertThrows(IllegalArgumentException.class, () ->
                new ModelInteractionMetadata(
                        Instant.now(),
                        "ai.model.call.completed",
                        0,
                        "run-1",
                        "case-1",
                        "attempt-1",
                        "call-1",
                        "provider-a",
                        "model-a",
                        "prompt-v1",
                        null,
                        null,
                        null,
                        100,
                        "SUCCESS",
                        "NOT_LOGGED",
                        null));

        assertThrows(IllegalArgumentException.class, () ->
                new ModelInteractionMetadata(
                        Instant.now(),
                        "ai.model.call.completed",
                        1,
                        "run-1",
                        "case-1",
                        "attempt-1",
                        "call-1",
                        "provider-a",
                        "model-a",
                        "prompt-v1",
                        null,
                        null,
                        null,
                        -1,
                        "SUCCESS",
                        "NOT_LOGGED",
                        null));
    }
}
~~~

### 21.1. Capture Policy Tests

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class EvidenceCapturePolicyTest {

    @Test
    void disabledCaptureDoesNotReturnArtifactReference() {
        var result = new EvidenceCaptureResult(
                EvidenceStatus.NOT_CAPTURED,
                null,
                null);

        assertEquals(EvidenceStatus.NOT_CAPTURED, result.status());
        assertNull(result.evidenceRef());
        assertNull(result.contentDigest());
    }

    @Test
    void deniedCaptureDoesNotReturnArtifactReference() {
        var result = new EvidenceCaptureResult(
                EvidenceStatus.DENIED,
                null,
                null);

        assertEquals(EvidenceStatus.DENIED, result.status());
        assertNull(result.evidenceRef());
    }

    @Test
    void storedCaptureUsesOpaqueReference() {
        var result = new EvidenceCaptureResult(
                EvidenceStatus.STORED,
                "ev_01JVB8K8M4Y7W8N1",
                "sha256:abc123");

        assertTrue(result.evidenceRef().startsWith("ev_"));
        assertFalse(result.evidenceRef().contains("https://"));
    }
}
~~~

These are illustrative contract tests, not integration tests of an evidence store. Real tests must confirm DENIED/DISABLED never invoke storage, REDACT_ONLY sends only redacted bytes, policy service failures fail closed, storage failures do not log content, and access control blocks cross-tenant access.

### 21.2. Log Output Tests

Use a test appender/in-memory encoder to capture JSON events. Assert:

- event.name, model, duration, and usage have proper types.
- prompt/response text and secret sentinels do not appear.
- evidence ref is an opaque ID.
- trace/span IDs correlate properly when context exists.
- null usage does not turn into zero.
- MDC holds no leftover data after requests end.

A DTO unit test alone does not prove the entire logging pipeline is safe. Integration tests with real logger backends, HTTP clients, SDK loggers, and tracing exporters are needed.

## 22. Workflow for Investigating Quality Without Opening Raw Content in Logs

Suppose a report shows factual correctness for POLICY-017 FAILed.

1. Find the verdict event by run/case/attempt IDs.
2. Check prompt template version/digest, model/provider, and config snapshot.
3. Check retrieval count, selected chunk count, corpus/index version, and duration.
4. Check input/output token usage, finish reason, and model latency.
5. Check content capture status.
6. If evidence is AVAILABLE and the investigator is authorized, open evidence via the secure evidence service.
7. Cross-check rendered prompt, effective context, answer, and reference facts.
8. If evidence is NOT_CAPTURED, note the limitation explicitly; never search for raw prompts in log indexes by arbitrarily escalating privileges.
9. Use trace spans to analyze timing and dependency paths.
10. Record root cause and corrective actions using metadata/evidence references.

### 22.1. Example Comparison of Two Runs

| Metadata | Baseline | Candidate |
| --- | --- | --- |
| Prompt version | v6 | v7 |
| Model | model-A | model-A |
| Corpus | policy-v3 | policy-v3 |
| Retrieved count | 5 | 5 |
| Selected chunks | 3 | 1 |
| Input tokens | 1.520 | 840 |
| Model latency | 780 ms | 620 ms |
| Factual verdict | PASS | FAIL |
| Evidence status | AVAILABLE | AVAILABLE |

Metadata suggests context assembly changed; evidence refs let authorized reviewers open actual context and answers to verify. One cannot conclude the root cause from token count or selected chunk count alone.

### 22.2. When Content Is Not Captured

Many questions can still be investigated:

- Which model/provider/route ran?
- Which prompt template version was used?
- How many chunks did retrieval return?
- What were token usage and latency?
- Were there timeouts, retries, or malformed responses?
- What were the tool authorization/operation statuses?
- What were the verdict and rubric version?

However, you cannot assert the exact content the model received or returned if evidence does not exist. Explicitly document what cannot be concluded.

## 23. Checklist for Reviewing Content Leak Paths

Before promoting a service to production, review each source:

- [ ] Application loggers do not serialize ChatClient requests/responses.
- [ ] No prompt/response previews at INFO/WARN/DEBUG.
- [ ] SLF4J/Logback encoders never receive objects holding raw content.
- [ ] HTTP wire logging does not log bodies or secret headers.
- [ ] Provider SDK debug logs have been inspected.
- [ ] Exception messages/cause chains have been evaluated.
- [ ] Spring AI observation settings do not capture prompts/completions against policy.
- [ ] Custom observation conventions do not add content attributes.
- [ ] Trace exporters do not send raw prompts/context/tool payloads.
- [ ] Metrics labels contain no content or unbounded identifiers.
- [ ] Tool arguments/results are not logged via toString().
- [ ] MDC contains only opaque correlation metadata.
- [ ] Actuator/config diagnostics are secured and sanitized.
- [ ] Error trackers do not auto-capture sensitive request bodies/local variables.
- [ ] Log collectors/indexes/backups have proper ACLs and retention.
- [ ] Evidence store enforces encryption, tenant isolation, access audits, and deletion.
- [ ] Content capture policy fails closed when indeterminate.
- [ ] Redaction profile/version is recorded.
- [ ] Synthetic sentinel tests find no secrets/raw content in logs.
- [ ] Incident runbook covers containment and deletion steps.

## 24. Lab: Building the Metadata and Content Boundary

**Scenario:** A Spring AI chatbot uses RAG and the getOrderStatus tool. The team needs to evaluate factual correctness, store evidence for approved cases, and run metadata logs for all traffic.

### Part A — Data Inventory

List sources: user input, system prompt, conversation history, memory, retrieved chunks, effective context, model response, tool arguments/results, evaluator feedback, exceptions, and telemetry attributes.

Classify as PUBLIC, INTERNAL, CONFIDENTIAL, SENSITIVE_CONTENT, or SECRET. Document purpose, owner, retention, and access group.

**Output:** A data inventory and classification matrix.

### Part B — Metadata Event Schema

Design events for prompt assembled, retrieval completed, model call completed, tool call completed, and evaluation verdict. Use only allowlisted metadata, with no raw text.

**Output:** JSON Schemas and event fixtures.

### Part C — Evidence Capture

Create EvidenceCapturePolicy with DISABLED, ALLOWED, REDACT_ONLY, and DENIED. Build a secure store adapter returning opaque artifact IDs. Test tenant scope, purpose, retention, encryption, and access audits.

**Output:** An evidence capture service and policy tests.

### Part D — Spring AI Instrumentation

Inspect ChatClient/ChatModel observations, SDK loggers, HTTP client wire logging, Logback, and tracing exporters. Set a metadata-only policy and test exported logs/spans.

**Output:** Configuration and integration tests proving no prompt/response content appears in operational logs.

### Part E — Regression Investigation

Create two runs with different prompt versions. Compare model, token usage, retrieval counts, duration, outcome, and evidence refs. Open content only via the evidence service with proper authorization.

**Output:** A regression investigation report with metadata and evidence lineage.

### Part F — Incident Drill

Simulate a synthetic secret sentinel leaking into HTTP debug logs. Identify affected sinks, stop the source, restrict access, inspect exports/backups, apply deletion/rotation per policy, and add regression tests to prevent recurrence.

**Output:** An incident runbook and containment evidence.

### Acceptance Checklist

- [ ] Metadata and content are defined separately.
- [ ] Each event contains only allowlisted fields.
- [ ] Raw prompts/responses do not appear in operational logs.
- [ ] Prompt version/digest is logged per policy.
- [ ] Retrieved context and tool payloads are classified as content.
- [ ] Unknown usage is not converted to zero.
- [ ] Evidence capture has purpose, scope, and retention.
- [ ] Capture policy fails closed.
- [ ] Redaction occurs before persistence.
- [ ] Redaction failure does not fall back to raw content.
- [ ] Evidence refs are opaque, not signed URLs.
- [ ] Evidence store enforces tenant ACLs and access audits.
- [ ] Spring AI observation content capture is controlled.
- [ ] HTTP/SDK wire logging does not expose bodies/headers.
- [ ] Exception messages are sanitized.
- [ ] Metrics labels and trace attributes contain no raw content.
- [ ] JUnit tests verify DTOs, capture decisions, and redaction.
- [ ] Integration tests verify JSON logs and exported spans.
- [ ] Retention/deletion applies to downstream copies as well.
- [ ] Runbook covers containment when content leaks into logs.

### Self-Check Questions

1. How does metadata differ from prompt content?
2. Why is a short prompt preview still content?
3. Which metadata fields can still be sensitive?
4. Why is the DEBUG log level not a privacy boundary?
5. Is a template version enough to know what content the model received?
6. When should rendered prompts be captured?
7. How does an evidence store differ from a log backend?
8. Why should an evidence reference not be a signed URL?
9. How does redaction differ from masking and pseudonymization?
10. Why is hashing an email not safe pseudonymization?
11. Can a digest prove an answer is correct?
12. Why are retrieval chunks and tool arguments also content?
13. Where can Spring AI observations leak prompts/completions?
14. What data can HTTP wire logging capture?
15. When a provider omits token usage, how should logs represent it?
16. When the content capture policy service fails, what is the safe behavior?
17. Why do trace attributes and metrics labels require a metadata-only policy?
18. If evidence is NOT_CAPTURED, which conclusions cannot be drawn?
19. How do you verify raw content does not leak into the log pipeline?
20. When prompts/responses are discovered in logs, what containment steps are required?

## 25. Summary

Metadata and prompt/response content are two distinct classes of data. Metadata describes the request, model, prompt version, usage, latency, status, and correlation; content includes system/user messages, conversation history, retrieved context, tool arguments/results, and model responses. Metadata serves operational logs, metrics, and traces under controlled schemas. Content requires separate data classification, purpose, capture policy, encryption, access control, auditing, and retention.

A safe design uses allowlisted metadata DTOs and avoids serializing full ChatRequest, ChatResponse, exception, or configuration objects. Spring AI observations, SDK debug logging, HTTP wire logs, trace exporters, tool callbacks, and error trackers can all become content leak paths. Therefore, the entire pipeline must be inspected, not only logger calls written by application code.

When content needs review for quality evaluation, capture it under policy control into an evidence store and log only opaque references. Redaction must run prior to persistence, indeterminate policies must fail closed, and missing evidence must be reported explicitly. Hashes/digests aid integrity checks but do not replace raw evidence or prove content correctness.

With a clear boundary between metadata and content, teams can monitor Spring AI quality, latency, token usage, and errors across all traffic while keeping content access strictly scoped. This forms the foundation for responsible regression investigation and safe AI operations.

### References

- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html)
- [Spring Boot — Structured Logging](https://docs.spring.io/spring-boot/reference/features/logging.html#features.logging.structured)
- [SLF4J — Manual](https://www.slf4j.org/manual.html)
- [Logback — Architecture](https://logback.qos.ch/manual/architecture.html)
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [OpenTelemetry — Logs](https://opentelemetry.io/docs/specs/otel/logs/)
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
