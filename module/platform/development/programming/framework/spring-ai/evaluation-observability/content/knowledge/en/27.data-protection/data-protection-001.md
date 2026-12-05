# Classifying Prompts, Documents, Responses, and Tool Arguments in Spring AI Telemetry

A request sent to a customer support chatbot may contain a name, email, order number, and private conversation content. The application retrieves internal documents, assembles the content into a prompt, calls the model, executes tools, and records traces to investigate errors. If instrumentation stores raw prompts, tool arguments, HTTP headers, or responses in telemetry, a request that was only permitted to be processed within the application boundary can be replicated across many other systems: log platforms, tracing backends, metrics stores, collectors, dashboards, backups, and observability vendor accounts.

**Telemetry is also data that must be protected.** A Trace ID is not harmless data in every context; span attributes can contain personal information; an error message can accidentally record an API key; an evaluation dataset can contain raw user questions and internal evidence. Therefore, observability must be designed around the principles of **minimal collection, data classification before recording, export path control, and restricting who can view it**.

This lesson belongs to the **Data Protection** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module aims to evaluate Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling testing; while also measuring metrics, traces, cost, and latency to identify causes of regressions across prompt, model, and pipeline versions. This lesson focuses on protecting prompts, responses, RAG data, tool arguments, evaluation records, and metadata when sending them into metrics, traces, logs, or external observability systems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify the types of sensitive data that can appear in AI application telemetry.
2. Map the data flow from API ingress through RAG, prompt, model, tool, and evaluator to exporters and backends.
3. Apply data classification and data minimization before creating spans, logs, or metrics.
4. Distinguish between masking, redaction, pseudonymization, tokenization, and anonymization.
5. Design safe observation attributes for ChatModel, retrieval, tool calling, and evaluation.
6. Protect API keys, authorization headers, provider request IDs, raw prompts, tool arguments, and stack traces.
7. Control access, encryption, retention, deletion, auditing, and tenant boundaries of the telemetry platform.
8. Write tests to verify that sensitive data does not appear in metrics, spans, logs, or error events.
9. Maintain investigation capabilities using correlation IDs, safe metadata, and verified business records without copying entire business records into telemetry.

## 2. What Data Can Telemetry Contain?

In a Spring AI system, telemetry is often generated across multiple layers. Sensitive data can appear in places that the development team did not originally intend.

| Source | Examples of potentially exposed data | Risk |
|---|---|---|
| **HTTP ingress** | Request body, query parameters, cookies, authorization headers, IP address. | PII, session secrets, credentials. |
| **Conversation** | Chat history, name, email, address, health/financial information. | Disclosure of private content. |
| **Prompt assembly** | System prompt, developer instructions, retrieved context, hidden metadata. | Exposure of internal logic and unauthorized documents. |
| **ChatModel response** | Answers, other users' information, model-inferred data. | Replication of sensitive data into logs/traces. |
| **RAG retrieval** | Document content, chunk text, source URI, tenant ID, ACL metadata. | Crossing authorization boundaries or exposing internal documents. |
| **Tool calling** | Account/order IDs, addresses, payment references, arguments, and results. | Exposure of transaction data or operation permissions. |
| **HTTP client/provider** | API key, bearer token, request headers, provider request ID, raw response body. | Exposure of credentials or internal metadata. |
| **Exception/logging** | URLs with query secrets, SQL, stack traces, serialized request/response. | Data leakage through errors. |
| **Evaluation** | Gold answers, user questions, claim evidence, reference documents. | Copying production data into test environments. |
| **Metrics labels** | User ID, case ID, request ID, prompt hash, raw error text. | Cardinality explosion and identifier exposure. |

### 2.1. A Field Can Be Sensitive Even If It Is Not PII

The following information may also require protection:

- System prompts, internal policies, and tool configurations.
- Internal index, database, bucket, cluster, or host names.
- Provider request IDs and deployment identifiers.
- Fraud investigation outcomes or business decisions.
- Confidential document names, internal paths, and source identifiers.
- Security error details, stack traces, and exploitable version numbers.

Data classification does not rely solely on the question "is there a person's name?". You must consider **linkability, impact of exposure, and access policies**.

## 3. Data Flow and Trust Boundaries

A prompt can pass through many components before becoming a span attribute or log event. If you only check at the end of the pipeline, data may already have been recorded at the framework or HTTP client layer.

```mermaid
flowchart TD
    U["User / API request"] --> IN["Ingress + authentication"]
    IN --> APP["Application workflow"]
    APP --> RET["RAG retrieval + ACL filter"]
    RET --> PROMPT["Prompt assembly"]
    PROMPT --> MODEL["ChatModel / provider"]
    MODEL --> TOOL["Tool callback"]
    TOOL --> BACK["Business backend"]
    MODEL --> OUT["Response validation"]
    BACK --> OUT
    OUT --> EVAL["Evaluation / quality gate"]
    APP --> OBS["Observation / logs / metrics"]
    RET --> OBS
    MODEL --> OBS
    TOOL --> OBS
    EVAL --> OBS
    OBS --> COL["Collector / processors / exporters"]
    COL --> STORE["Metrics, traces, logs backends"]
    STORE --> USERS["Dashboard / operators / vendors"]
```

The diagram shows that telemetry is generated at multiple points and then flows through a collector/exporter to one or more backends. **The collector is not the only boundary for protecting data**: the application may have already logged the raw prompt before the exporter receives the data; an agent might also automatically capture HTTP headers or bodies.

### 3.1. Identifying Trust Boundaries

Boundaries that need to be reviewed:

1. Browser/client → API gateway.
2. API gateway → application service.
3. Application → vector store/document service.
4. Application → model provider or AI gateway.
5. Application → tool service/business backend.
6. Application/collector → observability vendor.
7. Observability backend → dashboards, alerting, and internal users.
8. Production → evaluation/staging datasets.

Each boundary needs answers to: **What data is allowed to cross? Who has permission to view it? Is it encrypted? Is redaction applied? How long is it retained?**

### 3.2. The Telemetry Backend Is a Data Store

Do not assume a tracing/logging platform is a place with "only technical metadata". Anyone with permission to read traces can see attributes, events, exception messages, and sometimes even requests/responses if instrumentation is configured to capture bodies. Therefore, access policies, retention, and auditing must be applied just like other data stores, according to the actual sensitivity level.

## 4. Data Classification Before Instrumenting

A practical approach is to define classification tiers directly within the project. The tier names below are an **illustrative internal taxonomy** and must be adapted to organizational policies and applicable legal requirements.

| Tier | Examples | Telemetry handling |
|---|---|---|
| **Public** | Public service name, general operation type. | Can be recorded for operational purposes. |
| **Internal** | Feature name, pipeline version, non-sensitive error category. | Record via allowlist, with appropriate access restrictions. |
| **Confidential** | Tenant reference, case reference, source document ID, business operation reference. | Record only if there is a clear need; pseudonymize or restrict access/retention. |
| **Restricted / secret** | API keys, passwords, bearer tokens, private keys, raw payment credentials. | Do not record in telemetry; must be stripped at the source. |
| **Personal / sensitive** | Email, phone number, address, conversation content, sensitive personal data. | Do not record raw by default; process only with proper basis, purpose, and controls. |

### 4.1. Classify by Field, Not Just by System

A single trace can contain multiple types of data:

```text
service.name          = support-ai                 [Internal]
feature               = order-support              [Internal]
operation             = refund.lookup              [Internal]
trace.id              = 4bf9...                    [Confidential/contextual]
evaluation.case_id    = case-014                   [Confidential]
user.email            = customer@example.test      [Personal]
authorization         = Bearer eyJ...               [Restricted secret]
prompt                = "I was..."                 [Personal / possibly sensitive]
```

The actual classification level depends on linkability and organizational policy. A Trace ID may not directly be PII, but when it can be linked to a user profile or transaction, corresponding controls are needed.

### 4.2. Do Not Emit Unclassified Data into Telemetry

If a new field is added to tool arguments or provider metadata, do not automatically emit it into span attributes. You must determine the data source and owner, the collection purpose, its classification and access permissions, whether the raw value is needed or just an enum/count, retention and export destinations, as well as how to test that the field does not leak via logs, traces, or exceptions.

## 5. Data Minimization: Collect Only What Is Necessary

**Data minimization** means collecting the minimum amount of data sufficient to achieve a defined purpose. For observability, most operational questions can be answered using operation name, duration, outcome, model family, and error category without storing raw prompts or responses.

### 5.1. Replace Raw Content with Structured Information

| Do not record by default | Replace with |
|---|---|
| Full user question | Feature, operation, input length bucket, language if genuinely needed. |
| Full system/user prompt | Managed prompt release/version and prompt template ID. |
| Retrieved chunk text | Chunk count, retrieval outcome, controlled source reference. |
| Full tool arguments | Tool name, schema version, outcome category. |
| Tool response body | Standardized business status and allowlisted reason code. |
| Full model response | Output length, finish reason, validator verdict. |
| Authorization header | Record only auth result status, do not record credentials. |
| Raw exception message | Exception class and standardized error category. |
| Full URL/query string | Route template, host group, or endpoint category. |

### 5.2. Example of a Span Sufficient for Investigation

```json
{
  "name": "app.ai.rag.retrieval",
  "attributes": {
    "app.feature": "order-support",
    "app.pipeline.version": "rag-v3",
    "app.retrieval.outcome": "success",
    "app.retrieval.top_k": 5,
    "app.retrieval.result_count": 4,
    "app.retrieval.duration_bucket": "100-250ms"
  }
}
```

This is an **illustrative internal schema**, not a mandatory semantic convention. It helps show whether retrieval succeeded, which pipeline was used, and how many chunks were returned without copying document content. If you need to know the exact documents used, link to an access-controlled evaluation/source store.

### 5.3. Do Not Record "Just in Case"

Recording all prompts, responses, headers, and tool arguments "for future debugging" creates a large, hard-to-control data store with no clear purpose. Instead:

1. Define the specific diagnostic question.
2. Choose the minimal fields that answer the question.
3. Use synthetic data or redacted fixtures for tests.
4. If real content must be stored for an investigation, use a separate workflow with access controls, expiration, and auditing.

## 6. Redaction, Masking, Pseudonymization, and Anonymization

These terms are not synonymous. Choosing the wrong method can leave data identifiable or break reconciliation capabilities.

| Technique | Description | Example | Limitations |
|---|---|---|---|
| **Redaction** | Removes fields/segments not permitted to be stored. | Stripping the authorization header from an event. | Cannot recover removed values; must be applied on every write path. |
| **Masking** | Partially hides data to reduce visibility. | `****1234`. | The remaining part may still be identifiable or guessable. |
| **Pseudonymization** | Replaces an identifier with a substitute code linkable via a separate key/table. | HMAC of a customer reference. | Can still be personal/pseudonymous data; requires protecting the key and mapping table. |
| **Tokenization** | Replaces a value with a token, with the mapping kept in a separate system. | Account reference → opaque token. | The token vault/mapping becomes a sensitive asset. |
| **Anonymization** | Transforms data so individuals are no longer identifiable by reasonable means in the context of use. | Sufficiently large data aggregation, removing links. | Hard to guarantee; data can be re-identified when combined with other sources. |

### 6.1. Redaction Should Occur Before Export

If a raw prompt has already been written to application logs, redacting at the collector does not delete that log entry. If an HTTP agent captures the request body, a custom Observation cannot prevent fields already collected by the agent. Therefore:

- Disable unnecessary body/header capture at instrumentation.
- Do not log raw prompts/responses in business code.
- Use attribute allowlists at the source.
- Redact exceptions and structured logs before writing.
- Use collector processors as an additional layer of defense, not the sole measure.

### 6.2. Masking Is Not Anonymization

Masking an email to `j***@example.com` can still identify someone in a small dataset. Masking all but the last four digits of an account number also does not make data anonymous. When assessing protection level, you must consider other fields that could be combined to re-identify individuals.

### 6.3. Hashing Does Not Automatically Anonymize Identifiers

Hashing emails or phone numbers can often be reversed via dictionary attacks because the value space is predictable. If stable correlation is needed, consider HMAC with a managed secret key:

```text
pseudonymous_ref = HMAC-SHA-256(secret_key, canonical_identifier)
```

HMAC makes it difficult for someone without the key to generate the same code for a predictable identifier, but **it does not make the data anonymous**. The code still links activities of the same person, may be considered personal data depending on context, and requires controls. Do not use plain SHA-256 of an email/phone as a protection solution.

### 6.4. Key Management and Rotation

If using HMAC/tokenization:

- Keep keys in a secret manager/KMS, not in source code, public config, or telemetry.
- Include a key version to know which key generated a code.
- Maintain a rotation procedure and handle correlation across periods.
- Restrict who has permission to generate/look up codes.
- Do not place the raw value and the pseudonym in the same event.
- Do not use pseudonymous IDs as metric labels if cardinality is high.

## 7. Protecting Model Prompts and Responses

Prompts can contain user data, RAG context, system instructions, and tool schemas. Responses can reflect sensitive content or fabricate information. **Raw prompts/responses should not be default span attributes or log fields.**

### 7.1. Fields to Record Instead of the Prompt

```text
prompt.template_id         = support-answer
prompt.version             = v4
prompt.input_size_bucket   = 1k-2k
prompt.context_chunk_count = 4
prompt.policy_mode         = grounded-only
model.family               = chat-family-x
response.finish_reason     = stop
response.validation        = pass
```

These are illustrative internal keys. Version, template ID, and policy mode should be taken from a managed catalog, not verbatim from user/model-supplied values.

### 7.2. Do Not Capture Request/Response Bodies for Debugging Convenience

Some HTTP client interceptors, SDK debug modes, or auto-instrumentation agents can capture bodies/headers. Review configurations to ensure:

- Do not record request bodies containing prompts.
- Do not record response bodies containing answers.
- Do not record Authorization/Cookie/API keys.
- Do not record URL query parameters containing tokens or PII.
- Do not record multipart media or binary payloads.
- Keep only allowlisted headers after reviewing each field.

### 7.3. Error Paths Can Also Leak Prompts

An exception can contain URLs, headers, or request snippets. If code logs `ex.getMessage()` verbatim, data has leaked into logs. Normalize errors into categories/codes and keep the original exception in memory for handling only, or log controlled stack traces if policy permits. Do not log the request object or full SDK response in a catch block.

## 8. Protecting RAG Data and Vector Retrieval

RAG brings documents from multiple sources into the model's context. Telemetry can accidentally store verbatim chunk content, file names/URLs containing customer or project names, document IDs directly linked to profiles, tenant IDs and ACL metadata, query text containing personal information, or reranker results containing sensitive excerpts.

### 8.1. Authorization Must Happen Before Data Enters the Prompt

Safe order:

1. Authenticate the caller and determine tenant/authorization context from a trusted source.
2. Query using tenant and policy filters.
3. Verify permissions on every document/chunk before adding it to context.
4. Select only necessary content.
5. Record aggregate telemetry: result count, source class, retrieval status, and timing.
6. If source IDs must be investigated, store them in an access-controlled evaluation store and link using a safe reference.

Do not put all documents into the prompt and expect the model to ignore unauthorized documents. Do not use trace baggage or a model-generated tenant ID as authorization proof.

### 8.2. Source References Can Still Be Sensitive

A document ID without a person's name might still look up a contract, medical record, or HR file. Therefore, a document identifier is not automatically public data. Classify source references and control access to the backend containing the mapping.

### 8.3. Record Retrieval Evidence in Layers

Metrics:

```text
app.rag.retrieval.duration
app.rag.retrieval.results
app.rag.retrieval.empty
```

Safe trace attributes:

```text
retrieval.top_k = 5
retrieval.result_count = 4
retrieval.index_family = policy-index
retrieval.outcome = success
```

Controlled evaluation record:

```json
{
  "caseRef": "case-014",
  "corpusVersion": "policy-2026-11",
  "sourceRefs": ["source-ref-a", "source-ref-b"],
  "claimEvidence": [
    {"claimRef": "claim-2", "sourceRef": "source-ref-a"}
  ],
  "accessScope": "restricted-evaluation"
}
```

This is an illustrative internal schema. Evaluation records can contain sensitive data and require separate permissions/retention; do not push verbatim source content into metrics or traces.

## 9. Protecting Tool Arguments and Business Results

Tool calling can touch critical data or actions. Arguments generated by the model **are untrusted data** and should not be logged verbatim.

### 9.1. Log Tool Name and Standardized Outcomes

Instead of:

```json
{
  "tool": "refund",
  "arguments": {
    "customerEmail": "customer@example.test",
    "accountNumber": "123456789",
    "authorizationToken": "secret"
  }
}
```

Record minimal signals:

```json
{
  "tool.name": "refund.lookup",
  "tool.schema.version": "v2",
  "tool.technical_outcome": "success",
  "tool.business_outcome": "pending",
  "tool.duration_bucket": "100-250ms"
}
```

Do not store secrets, emails, or account numbers in events. If transaction traceability is needed, use a classified operation reference, pseudonymize if appropriate, and keep the mapping in a protected backend.

### 9.2. Do Not Let the Model Decide Access Permissions

The tool handler must obtain the principal/tenant from a trusted security context, verify permissions with the backend before reading or modifying data, validate arguments against schema and business constraints, apply idempotency for operations with side effects, return a standardized status, and write audit events per separate policy.

Do not accept `userId`, `tenantId`, or `role` supplied by the model as proof of authorization. Do not put credentials into the prompt so the model "calls the right tool".

### 9.3. Technical Success, Business Outcome, and Quality Verdict

```text
HTTP response       = 200 OK
Tool execution      = SUCCESS
Business status     = FAILED
Assistant statement = "Refund completed successfully"
Tool consistency    = FAIL
```

These are five distinct concepts. Do not collapse them into a single `success=true` field. A technically successful trace does not prove the business operation succeeded; a tool result must also be verified to ensure the assistant interpreted it accurately.

## 10. Protecting Metrics: Cardinality and Label Content

Metrics are designed for aggregation. Do not put per-request/per-user identifiers or free-form content into labels.

### 10.1. Avoid the Following Labels

```text
user.id
tenant.id (if tenant count is large or sensitive)
request.id
trace.id
evaluation.case.id
order.id
document.id
raw.question
prompt.hash-per-request
exception.message
provider.request.id
```

These values can create thousands or millions of time series while also disclosing private data. Use grouped metrics:

```text
feature = order-support | policy-qa
operation = retrieval | generation | tool | evaluation
outcome = success | error | timeout | unknown
criterion = relevance | groundedness | tool-consistency
tool = lookupOrder | refundLookup
```

Use only controlled values. If a dimension does not serve a specific dashboard/alert, consider removing it.

### 10.2. Hashing Does Not Solve Cardinality

If each request ID is hashed into a different string, the number of distinct values remains nearly unchanged. Hashing may make values harder to read, but it does not reduce cardinality. Use trace identifiers in exemplars if the system supports linking metric samples to traces; do not create a separate label per trace.

### 10.3. Histograms and Buckets

Histograms can create many series for each label combination. When designing latency metrics, use a finite set of labels, choose purposeful bucket/SLO boundaries, monitor series count and churn, do not add case IDs just to find slow requests, and use the tracing backend to investigate individual requests.

## 11. Protecting Trace Context, Baggage, and Span Attributes

Trace context primarily carries IDs/flags for correlation. Baggage can propagate metadata across multiple services depending on configuration; span attributes and events store information about operations. Each requires control.

### 11.1. Trace IDs Are Not Auth Secrets, Yet Still Need Protection

A Trace ID does not replace a password or token. However, if someone with a Trace ID can query a backend to see sensitive data, the Trace ID becomes a **correlation handle** that needs protection. Do not expose trace search endpoints publicly or use Trace IDs as authorization tokens.

### 11.2. Baggage Can Propagate Widely

Do not place emails, phones, unauthorized account/order IDs, access tokens, session cookies, API keys, raw prompts, conversation history or retrieved text, or unverified tenant/role values sent by an untrusted caller into baggage.

If baggage is needed, propagate only small, controlled, non-sensitive metadata with a clear correlation purpose. Limit size and field count.

### 11.3. Span Attributes Are Not a JSON Store

Avoid attaching raw request objects, model responses, tool arguments, or full exceptions. Choose structured, allowlisted fields:

```text
app.feature = order-support
app.operation = refund.lookup
app.outcome = pending
app.pipeline.version = rag-v3
gen_ai.request.model = model-family-a
```

Specific GenAI keys should follow the convention version in use; the example above illustrates the principle. Do not manually record raw provider payloads.

## 12. Safe Error Handling: Do Not Let Exceptions Leak Data

### 12.1. Classify Errors Instead of Logging Arbitrary Messages

| Error category | Safer log/metric value | Avoid recording |
|---|---|---|
| Provider rate limit | `provider_rate_limited` | Raw headers/tokens/quota payloads if sensitive. |
| Provider timeout | `provider_timeout` | Full request/response body. |
| Authentication error | `provider_auth_failed` | Authorization header, API key. |
| Tool validation | `tool_argument_invalid` | Full arguments containing PII. |
| Business rejection | `business_rejected` + allowlisted reason code | Raw business record. |
| Evaluator failure | `evaluation_execution_error` | Raw prompt/evidence in exception message. |
| JSON/schema failure | `output_schema_invalid` | Full response if it contains private data. |

### 12.2. Do Not Log Exception Messages Blindly

SDK error messages can contain URLs, query parameters, headers, or request snippets. Stack traces can also contain data from nested exceptions. Standardize categories/codes, record exception class and operation name if needed, redact via allowlist before logging messages, do not serialize full requests/responses into error events, restrict stack traces to places with appropriate permissions, and inspect the entire exception cause chain.

### 12.3. Safe Log Correlation

```json
{
  "service": "support-ai",
  "feature": "order-support",
  "operation": "refund.lookup",
  "outcome": "timeout",
  "trace_id": "trace-reference-if-policy-allows",
  "error_code": "PROVIDER_TIMEOUT"
}
```

Contains no prompt, customer identity, authorization, or tool payload. Include trace references only when policy permits and the log/tracing backends have matching access controls.

## 13. Protecting Collectors, Exporters, and Backends

Filtering in the application is the first layer. Collectors and backends are subsequent control layers.

### 13.1. Defense in Depth

```mermaid
flowchart TD
    SRC["Application instrumentation"] --> L1["Source allowlist + no raw body capture"]
    L1 --> COL["Collector"]
    COL --> L2["Redaction / attribute filtering / transform"]
    L2 --> ROUTE["Routing by sensitivity and purpose"]
    ROUTE --> M["Metrics backend"]
    ROUTE --> T["Tracing backend"]
    ROUTE --> L["Log backend"]
    M --> IAM["RBAC / tenant isolation / audit"]
    T --> IAM
    L --> IAM
    IAM --> RET["Retention, deletion, backup lifecycle"]
```

Collector processors can filter, delete, or transform attributes before export. However, you must verify the actual processor, pipeline order, other exporters, and independent log paths. A processor applied only to traces does not automatically protect logs or metrics.

### 13.2. Allowlists Are Safer Than Denylists Alone

Denylists only remove known keys. A new library might add a sensitive field with an unlisted name. For critical telemetry, consider an allowlist that exports only approved fields, an additional denylist for common secrets/PII, schema validation, and redaction.

Do not treat regex as complete DLP. Regex can miss encoded, split, or malformed data, or data appearing in natural language.

### 13.3. Encryption and Authentication

- TLS/mTLS between application, collector, and backend where appropriate.
- Dedicated authentication for exporters/collectors, with credential rotation.
- Encryption at rest according to platform capabilities.
- Manage encryption keys outside the repository.
- Restrict network egress to only approved collectors/vendors.
- Do not leave ingest endpoints publicly open or allow tenants to write arbitrary telemetry.

### 13.4. Access Control and Auditing

Assign permissions by role and purpose:

| Role | Appropriate permissions |
|---|---|
| **Developer** | View aggregate metrics; access redacted traces/logs in permitted environments. |
| **On-call engineer** | Access detailed traces per incident with appropriate time limits; actions are audited. |
| **Evaluator/researcher** | Access approved datasets/evaluation records, without default access to production secrets. |
| **Platform admin** | Manage backends and permissions; content access follows least privilege. |
| **External vendor/support** | Receive only data permitted by contract and organization; avoid sending raw user content. |

Separate permissions for viewing metrics, trace attributes, raw logs, and evaluation artifacts if sensitivity levels differ. Audit queries/exports of sensitive data when supported by the platform.

## 14. Retention, Deletion, and Data Lifecycle

Telemetry can be replicated across hot storage, cold storage, archives, snapshots, and backups. Setting retention only in a dashboard UI may not delete all copies.

### 14.1. Retention by Purpose and Sensitivity

| Data type | Design guidance |
|---|---|
| Aggregate metrics without identifiers | Can be retained longer for trend analysis, per operational policy. |
| Redacted traces | Retention based on investigation needs and cost. |
| Detailed error logs | Limit duration, content, and access permissions. |
| Evaluation records with real data | Follow dataset policy, permissions, and evaluation purpose. |
| Business audit events | Follow system-specific audit/regulatory requirements. |
| Secrets/credentials | Never store in telemetry; if exposed, handle as a secret incident. |

There is no single retention number suitable for every organization. Document the owner, purpose, duration, storage location, copies, and deletion procedure for each data type.

### 14.2. Deletion Must Account for Copies

When data must be deleted, review application logs and tracing/metrics backends, collector queues/buffers and persistent volumes, archives/snapshots/backups/replicas, exported files and incident attachments, evaluation datasets/fixtures/derived artifacts, and pseudonymization/tokenization mapping tables.

The ability to delete a specific record depends on the backend and storage design. Do not promise immediate deletion from every copy if the system only supports block-level retention or backup expiry.

### 14.3. Do Not Put Real Data into Fixtures Unless Necessary

Use synthetic data or approved data for tests/benchmarks. If a real case is needed to reproduce a bug, follow a separate controlled workflow with restricted viewers, retention limits, and redaction before putting it into an issue/PR.

## 15. Java Example: Record Telemetry Only from an Allowlist

The following example illustrates a utility class that accepts only standardized internal/enum values. It does not accept prompts, responses, tool arguments, or an arbitrary map from the request.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.Objects;

public final class SafeAiTelemetry {

    public enum Feature {
        POLICY_QA, ORDER_SUPPORT
    }

    public enum Operation {
        RETRIEVAL, GENERATION, TOOL, EVALUATION
    }

    public enum Outcome {
        SUCCESS, ERROR, TIMEOUT, UNKNOWN
    }

    private final ObservationRegistry observations;
    private final MeterRegistry meters;

    public SafeAiTelemetry(
        ObservationRegistry observations,
        MeterRegistry meters
    ) {
        this.observations = Objects.requireNonNull(observations);
        this.meters = Objects.requireNonNull(meters);
    }

    public <T> T observe(
        Feature feature,
        Operation operation,
        java.util.function.Supplier<T> action
    ) {
        String featureTag = feature.name().toLowerCase();
        String operationTag = operation.name().toLowerCase();

        return Observation
            .createNotStarted("app.ai.operation", observations)
            .lowCardinalityKeyValue("feature", featureTag)
            .lowCardinalityKeyValue("operation", operationTag)
            .observe(action);
    }

    public void recordOutcome(
        Feature feature,
        Operation operation,
        Outcome outcome
    ) {
        meters.counter(
            "app.ai.operation.outcomes",
            "feature", feature.name().toLowerCase(),
            "operation", operation.name().toLowerCase(),
            "outcome", outcome.name().toLowerCase()
        ).increment();
    }
}
```

This class helps constrain metric tags to finite enums. It **does not automatically redact** spans/logs created by other libraries, does not stop HTTP agents from capturing bodies, and does not guarantee the exporter is safely configured. Review all active instrumentation/handlers/agents.

### 15.1. Usage in the Application Service

```java
String answer = telemetry.observe(
    SafeAiTelemetry.Feature.ORDER_SUPPORT,
    SafeAiTelemetry.Operation.GENERATION,
    () -> chatClient.prompt()
        .user(question)
        .call()
        .content()
);
```

In the example, `question` is used only for business processing and **is not passed into the telemetry API**. However, if an HTTP client agent or framework is configured to capture bodies, the prompt can still be recorded at another layer. Therefore, disable raw payload capture and test end-to-end.

### 15.2. Avoid Convenient but Dangerous APIs

```java
// Anti-pattern: accepting all attributes from the caller.
void record(Map<String, Object> allRequestFields) {
    allRequestFields.forEach(observation::highCardinalityKeyValue);
}
```

This API allows any request field to enter telemetry, including secrets and PII. Use methods with explicit parameters, enums/allowlists, schema validation, and review whenever adding fields.

## 16. Java Example: Redaction Must Be Scoped and Tested

A simple filter can strip sensitive headers from a normalized record:

```java
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

public final class SafeHeaderView {

    private static final Set<String> ALLOWED = Set.of(
        "content-type",
        "x-request-correlation"
    );

    public Map<String, String> allowlisted(Map<String, String> headers) {
        return headers.entrySet().stream()
            .filter(e -> ALLOWED.contains(
                e.getKey().toLowerCase(Locale.ROOT)))
            .collect(Collectors.toUnmodifiableMap(
                e -> e.getKey().toLowerCase(Locale.ROOT),
                Map.Entry::getValue
            ));
    }
}
```

This is a **minimal allowlist example**, not a complete HTTP security filter. Correlation headers must also be classified according to policy. Do not add Authorization, Cookie, Set-Cookie, API keys, or arbitrary headers to the allowlist just because a test environment uses them.

### 16.1. Why an Allowlist Is Better Than Just Removing Authorization

An HTTP request can contain secrets in custom headers, query parameters, URLs, bodies, or exceptions. A denylist containing only Authorization will miss other locations. An allowlist reduces the number of fields that can appear, but you still need to review the **value** contents of each permitted header.

### 16.2. Regex Redaction Is Not the Sole Measure

Regex can assist in detecting emails, phone numbers, or tokens in familiar formats, but it can miss split/encoded content, falsely match valid strings, lack context understanding, and fail to detect secrets in binary/multimodal payloads.

Prioritize preventing recording at the source, schema allowlists, and data classification. Use DLP/scanning as an additional layer, not a replacement for minimal-collection design.

## 17. Testing Telemetry Data Protection

Tests must verify **the final exported content**, not just redaction helpers. Data can enter spans through agents, exception handlers, or framework instrumentation that application code does not see.

### 17.1. Basic Test Cases

| Test | Input data | Expected outcome |
|---|---|---|
| **DP01 — Authorization header** | Fake Bearer token. | Does not appear in logs/spans/export payloads. |
| **DP02 — Cookie/session** | Fake session cookie. | Stripped from telemetry. |
| **DP03 — Prompt PII** | Fake email/phone in question. | Raw prompt does not appear in telemetry. |
| **DP04 — RAG content** | Chunk with secret marker. | Chunk content does not appear in spans/logs. |
| **DP05 — Tool arguments** | Account/order identifiers and fake token. | Only safe tool name/outcome is recorded. |
| **DP06 — Exception message** | Exception containing secret marker. | Error category is recorded; secret marker is stripped. |
| **DP07 — URL query** | URL with query token. | Only safe route template/host category. |
| **DP08 — Metric labels** | Multiple distinct request IDs. | Does not create separate series per request ID. |
| **DP09 — Baggage** | Caller sends baggage with PII. | Does not propagate unauthorized fields. |
| **DP10 — Tenant isolation** | Two tenants with distinct source IDs. | Tenant A user cannot read B's telemetry/evaluation records. |
| **DP11 — Redaction fallback** | Unknown/non-schema field. | Not exported or quarantined per policy. |
| **DP12 — Retention/deletion** | Expired record or valid deletion request. | Behavior matches policy and supported backend scope. |

### 17.2. Testing with Secret Markers

In tests, use easy-to-search fake strings:

```text
TEST_SECRET_DO_NOT_EXPORT_9F21
TEST_EMAIL_person@example.test
TEST_ACCOUNT_00009999
```

Run a fixture workflow and inspect exported span attributes, span events and exception events, application logs, HTTP client/server instrumentation payloads, metric names/label values, and collector output if a test collector is available.

Assertions should confirm the markers **do not appear** in any inspectable signal. Do not use real credentials as test markers.

### 17.3. Testing Tenant Isolation

Tests must prove that tenant A only retrieves documents belonging to A; tool handlers obtain tenant from the authenticated context, not from model arguments; A's evaluation records cannot be queried with B's permissions; dashboards/trace backends enforce proper permission boundaries; and collectors/exporters do not merge or route sensitive data to the wrong destination.

### 17.4. Testing Auto-Instrumentation

If an OTel agent or automatic HTTP client instrumentation is present, run integration tests with the exact agent flags/configuration used in production. Unit tests on custom Observations will not detect an agent automatically capturing HTTP bodies or headers. Review HTTP client request/response capture, exception stacktrace capture, SQL statement/parameter capture, header allow/deny lists, baggage propagation, and collector processors/exporter routes.

## 18. Incident Response When Telemetry Has Exposed Data

If raw prompts, credentials, or PII are discovered in an observability backend, handle it per the organization's incident process. General sequence:

1. **Stop new emissions:** disable the leaking instrumentation/capture or apply source filtering.
2. **Assess scope:** data types, time range, services, tenants, backends, and copies.
3. **Restrict access:** lock down unnecessary queries/exports and inspect audit logs.
4. **Handle credentials:** if secrets/tokens were exposed, revoke/rotate per procedure; do not merely delete logs.
5. **Delete or restrict records:** according to backend capabilities, retention, and approval procedures.
6. **Assess notification obligations:** determined by the responsible team and applicable regulations.
7. **Fix root cause:** instrumentation, log statements, agent config, collector pipelines, and tests.
8. **Verify after remediation:** rerun secret marker tests and inspect export payloads.

Do not assume an incident is "negligible" just because the trace backend requires login. Review who has access, what data was stored, which vendors/regions/backups exist, and which policies apply.

## 19. Practical Exercise

A Spring AI customer support application has the pipeline:

```text
POST /chat
  user question: contains email and order ID
  RAG: retrieves 4 chunks from policy store
  ChatModel: calls provider with prompt/context
  Tool: lookupRefundStatus(orderId)
  Evaluator: groundedness + tool-result consistency
  Telemetry: metrics, traces, logs sent to observability vendor
```

A sample trace currently stores:

```json
{
  "http.url": "/chat?session=abc123",
  "http.request.header.authorization": "Bearer TEST_SECRET_DO_NOT_EXPORT_9F21",
  "app.user.email": "person@example.test",
  "gen_ai.prompt": "I am ... email ... order ...",
  "rag.document.content": "Internal refund policy ...",
  "tool.arguments": {
    "orderId": "ORD-1042",
    "customerEmail": "person@example.test"
  },
  "exception.message": "Refund lookup failed for ORD-1042"
}
```

### Questions

1. Identify all fields that could contain sensitive data or secrets.
2. For each field, propose: remove completely, replace with safe metadata, or store in a separate access-controlled store.
3. Why is stripping authorization at the collector insufficient if application logs already recorded it?
4. Distinguish redaction, masking, and pseudonymization using an example for an order ID.
5. Which fields could cause high cardinality in metric labels?
6. How do you maintain the ability to link traces to evaluation records without storing raw prompts?
7. Propose 5 test cases with secret markers to verify no leakage.
8. If a provider token was exposed in exported traces, what needs to be done besides deleting the span?
9. How do you ensure tenant A cannot access tenant B's source/evaluation records?
10. State two limitations of regex redaction.

### Suggested Answers

**1.** URL query session, authorization, email, prompt, RAG document content, tool arguments, and exception message all require control. These fields can contain session tokens, credentials, PII, or internal documents.

**2.** Keep route template `/chat`, no query tokens; remove authorization; use feature/prompt version instead of raw prompt; use result count/controlled source reference instead of chunk content; record only tool name/outcome instead of arguments; standardize error code instead of a message containing the order ID.

**3.** Because the data may have already been written to application logs, agents, queues, or other backends before the collector. You must prevent it at the source and review all copies.

**4.** Redaction: remove the order ID; masking: `******1042`; pseudonymization: use an HMAC/token reference with a separate key/mapping. An HMAC code can still be linkable data and requires protection.

**5.** Email, order ID, session ID, trace ID, prompt text, document ID, raw exception message. Do not put these fields into metric labels.

**6.** Generate a natural trace ID for execution, store controlled evaluation case references in the evaluation store, use an access-controlled correlation mapping, and do not put raw prompts into spans. A Trace ID is only a technical link, not an access permission.

**7.** Authorization marker, prompt marker, RAG chunk marker, tool argument marker, exception marker; inspect spans, logs, metrics, baggage, and exporter output.

**8.** Stop new exports, revoke/rotate the token, identify backends/copies/who accessed them, audit, delete or restrict data as supported, and handle the incident per policy.

**9.** Obtain tenant identity from the authenticated context; enforce ACL filters in retrieval/tools; enforce authorization on the evaluation store; enforce RBAC/tenant isolation on the telemetry backend; test cross-tenant access.

**10.** Regex can miss encoded/split data or fail to recognize context; it can also mistakenly delete valid data. Therefore, combine allowlists, source-level minimization, and testing.

## 20. Key Takeaways

Spring AI telemetry can contain prompts, responses, retrieved documents, tool arguments, provider headers, exception messages, and user identifiers. **Classify data before instrumenting**, collect only minimal metadata, strip secrets at the source, separate metrics/traces/logs/evaluation records by purpose, and apply redaction/pseudonymization with accurate semantics. Protect collectors, exporters, backends, dashboards, backups, and access permissions; define clear retention/deletion; test with secret markers across the entire export path. A good observability system still needs to help investigate latency, cost, and quality regressions, but it should not turn every trace into a copy of the conversation or business record.

### References

- [OpenTelemetry — Security](https://opentelemetry.io/docs/security/): security considerations when collecting and exporting telemetry.
- [OpenTelemetry — Collector Configuration](https://opentelemetry.io/docs/collector/configuration/): receivers, processors, and exporters pipelines.
- [OpenTelemetry — Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor): transforming/filtering telemetry in the collector; check deployed version.
- [OpenTelemetry — Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/): guidelines for handling sensitive data in telemetry.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation API and handlers.
- [Micrometer — High Cardinality](https://docs.micrometer.io/micrometer/reference/observation/components.html): distinguishing low/high-cardinality key-values.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): observability integration in Spring Boot.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): observations of Spring AI components by version.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data not to log and protecting logs.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): managing secrets and keys.
