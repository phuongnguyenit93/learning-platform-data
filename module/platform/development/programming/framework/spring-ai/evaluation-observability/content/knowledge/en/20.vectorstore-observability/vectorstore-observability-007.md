# Controlling Query and Document Content in Telemetry

> **Chapter:** VectorStore Observability  
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluating Spring AI application quality using datasets, relevance criteria, fact checking, and testing RAG or tool-calling flows; while measuring metrics, traces, cost, and latency to detect regression causes across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Identify sensitive data that can appear in queries, filters, documents, prompts, tool arguments, and exceptions within a Spring AI pipeline.
2. Distinguish metrics, traces, and logs; understand why high-cardinality attributes do not equal safe data.
3. Design telemetry collection policies grounded in data classification, purpose, access control, and retention limits.
4. Control VectorStore attributes such as **db.vector.query.content**, **db.vector.query.filter**, and **db.vector.query.response.documents**.
5. Apply allowlisting, redaction, pseudonymization, data minimization, and leak testing before export.
6. Write a Java service using Spring AI/Micrometer to observe search operations without recording raw queries, raw filters, or document content in metrics.
7. Build incident-investigation and RAG quality-evaluation workflows that retain necessary evidence without over-collecting sensitive data.

## 1. Why Can VectorStore Telemetry Leak Data?

A RAG query can contain private information right inside the question:

~~~text
Find Nguyen Van A's contract, number 0098-1234,
and provide the refund bank account number.
~~~

The application passes the question through embeddings, searches documents in VectorStore, assembles prompt context, and calls ChatModel. If instrumentation automatically records query content, filters, or returned documents in traces, that data may be sent to external collectors or APM vendors outside the application.

A trace meant solely for debugging can inadvertently contain:

- Names, emails, phone numbers, addresses, or personal identifiers.
- Contract numbers, account details, transactions, and customer records.
- Internal content, unpublished documents, policies, or source code.
- Query text, metadata filters, document content, prompts, and model responses.
- Tool arguments, exception messages, stack traces, or URLs with tokens.
- API keys, access tokens, connection strings, or secrets if errors are logged verbatim.

**Telemetry is an application data path.** Once queries and documents enter traces or logs, they are subject to the same classification, access-control, storage, sharing, and deletion requirements as any other data store.

### 1.1. Example Data Path

~~~mermaid
flowchart TD
  A["User question"] --> B["Spring AI SearchRequest"]
  B --> C["EmbeddingModel"]
  C --> D["VectorStore query"]
  D --> E["Retrieved documents"]
  E --> F["Prompt assembly"]
  F --> G["ChatModel"]
  G --> H["Answer"]
  B -.-> T["Observation / trace"]
  D -.-> T
  E -.-> T
  F -.-> T
  G -.-> T
  T --> R["Collector / APM / log store"]
  R --> U["Dashboard, search, export, retention"]
  U --> X["Authorized users or granted recipients"]
~~~

If traces retain raw queries or full documents, data can travel far beyond the VectorStore's original boundary: collectors, APM vendors, dashboards, alert payloads, exports, support tickets, and backups. Therefore, decide **before capture** which fields are allowed to be emitted.

### 1.2. Observing More Than Necessary

An operations team typically needs to know:

- Which store role the query hit and whether the operation succeeded?
- How long the backend took and how many documents returned?
- Which filter profile/version was used?
- Did errors fall under timeouts, rate limits, or configuration?
- Did an evaluation run capture enough evidence to grade?

These questions rarely require raw queries, raw filters, or document content. Prefer purposeful metadata, opening detailed evidence only with explicit justification and authorization.

## 2. Classify Data Before Designing Telemetry

Do not classify data solely by whether it is high cardinality. A field with few distinct values can still be sensitive; a field with many values is not necessarily PII, yet can introduce cost and identity-linkage risks.

### 2.1. Four Reference Data Categories

| Category | Examples | Telemetry Handling |
|---|---|---|
| **Public / operational** | Operation names, backend family, technical status | Usable as metric labels if the value set is stable |
| **Internal** | Store role, retrieval profile, index version, pipeline version | Allowlist only; govern version counts and read permissions |
| **Confidential / personal** | Queries, raw filters, tenant/user IDs, document text, prompts, responses | Do not collect by default; redact or store in an ACL-protected evidence store if truly required |
| **Secrets / credentials** | API keys, bearer tokens, passwords, connection strings, session cookies | Never emit to telemetry; strip before export and run incident response if exposed |

This is a suggested application taxonomy; map it to your organization's actual data classification policies, legal obligations, and vendor agreements.

### 2.2. Distinguishing Content, Identifiers, and Configuration

| Field | Potentially Sensitive? | Typical Cardinality | Recommendation |
|---|---|---|---|
| **db.operation.name** | Low | Low | Keep for metrics |
| **db.system** | Low | Low | Keep normalized backend family |
| **app.store.role** | Usually low | Low if allowlisted | Keep finite logical roles |
| **db.vector.query.top_k** | Usually low | Can grow if unbounded | Keep in traces; use buckets/profiles for metrics |
| **db.vector.query.similarity_threshold** | Usually low | Can grow across many values | Keep profile/version or controlled values |
| **db.vector.query.content** | Potentially high | High | Do not emit raw queries by default |
| **db.vector.query.filter** | Potentially high | High | Record only filter profile/version; protect raw expressions |
| **db.vector.query.response.documents** | Very likely high | Very high | Disable response content capture by default |
| **db.collection.name / db.namespace** | May reveal customer/project | Potentially high | Retain only with clear purpose and proper ACLs |
| **traceId / runId** | Can link a single run | High | Use as correlation references in traces/evidence; never as metric labels |

**High cardinality does not imply confidential.** Cardinality describes value count; sensitivity describes impact if disclosed. Assess both dimensions independently.

### 2.3. Define a Purpose for Every Field

Before adding an attribute to telemetry, answer:

1. Which operational or evaluation question requires this field?
2. Can a less sensitive field answer the same question?
3. Will the field go into metrics, spans, logs, or an evidence store?
4. Who can view, search, download, or share it?
5. How long must it be retained?
6. If leaked, what is the impact on users or the organization?
7. Can we test that the field is properly redacted?

If there is no concrete purpose, do not collect that field.

## 3. Metrics, Traces, and Logs Carry Different Risks

### 3.1. Metrics: Aggregated, Must Stay Low Cardinality

Metrics are typically stored as time series. Label sets with many values spawn excessive series, inflating RAM, storage, query cost, and dashboard complexity.

Safer metric example:

~~~text
app.vector.query.duration
  store.role = policy-search
  backend.family = pg_vector
  outcome = success
~~~

Avoid labels such as:

~~~text
query = "Nguyen Van A's contract..."
tenant.id = "customer-94821"
document.id = "private-contract-001"
filter = "tenant == 'customer-94821'"
~~~

Metric labels typically persist for long periods and are widely shared. Raw queries/filters/IDs both explode cardinality and create data-leakage risks.

### 3.2. Traces: Richer Context, Not a Payload Dump

Traces are useful for linking spans:

~~~text
app.rag.answer
  ├── app.rag.retrieve
  │     └── db.vector.client.operation [query]
  ├── app.rag.prompt_assembly
  └── ChatModel generation
~~~

Spans can hold operations, durations, backends, outcomes, models/versions, and evidence references. Never put raw queries, filters, document text, prompts, or answers into spans by default simply because tracing supports high-cardinality attributes.

Traces may be sampled, routed to multiple exporters, stored in APM vendors, and broadly searchable. **Sampling is not data protection**: a sampled trace can still contain verbatim sensitive content.

### 3.3. Logs: Useful Detail, Easily Copied

Logs are often forwarded across systems, attached to tickets, or downloaded for support. Avoid logging:

- Full request/response objects.
- `Document.toString()` or entire metadata/document contents.
- Raw prompts, tool arguments, and model responses.
- Verbatim exception messages if they may contain queries, URLs, or credentials.
- HTTP headers, authorization tokens, and cookies.

Log structured events containing operation, reason code, store role, duration, and a random correlation reference when needed.

## 4. Spring AI VectorStore Telemetry Attributes

Spring AI describes observations for VectorStore operations under the name:

~~~text
db.vector.client.operation
~~~

Common operation/backend attributes:

| Attribute | Meaning |
|---|---|
| **db.operation.name** | `add`, `query`, `delete`, `upsert` depending on operation |
| **db.system** | Vector storage system family |
| **spring.ai.kind** | Spring AI component category |
| **db.collection.name** | Collection/index if supplied by implementation |
| **db.namespace** | Namespace if supported by backend/implementation |

Query attributes that may hold data requiring protection:

| Attribute | Contents | Risk |
|---|---|---|
| **db.vector.query.content** | Query text content | May contain PII, contracts, business data |
| **db.vector.query.filter** | Metadata filter expression | May contain tenant IDs, user IDs, record states |
| **db.vector.query.top_k** | Requested result count | Usually low sensitivity, but bound cardinality |
| **db.vector.query.similarity_threshold** | Similarity threshold | Helpful for configuration analysis |
| **db.vector.query.response.documents** | Returned document contents if logging enabled | May contain entire sensitive source records |

Whether an attribute appears depends on Spring AI version, VectorStore adapter, observation settings, and exporters. Never assume every backend emits the exact same field set.

### 4.1. Disable Response Content Logging by Default

Spring AI provides a setting controlling response logging on VectorStore observations. You can set it explicitly:

~~~yaml
spring:
  ai:
    vectorstore:
      observations:
        log-query-response: false
~~~

Keep this **`false`** in normal environments. This property controls logging query response documents per your Spring AI version's support; **do not treat it as an automatic switch that scrubs all query content, filters, prompts, logs, or custom attributes**.

Before relying on the property, verify its exact name and behavior in your running dependency version. Inspect exported traces after configuration to confirm response contents do not appear.

### 4.2. Raw Queries and Filters Need Separate Policies

Raw queries/filters may be recorded as high-cardinality span attributes per convention or implementation. Do not assume high-cardinality means automatically unexported. When the application does not need raw content for operations:

- Never attach raw queries/filters to custom Observations.
- Choose instrumentation/conventions that omit or replace those fields where supported by your version.
- Apply redaction processors at the telemetry boundary prior to external export.
- Test using mock queries/filters containing canary strings to confirm fields are absent from metrics/spans/logs.

A downstream collector is a secondary defense layer. If raw content was already written to application logs or another exporter, redacting in one collector will not clean up the other copies.

## 5. Collection Policy: Allowlist First, Redaction Second

### 5.1. Allowlists Are Safer Than Blocklists Alone

Blocklists attempt to strip known fields like `password`, `token`, or `email`. Yet sensitive data can hide in unexpected fields such as `notes`, `description`, `query`, `payload`, or exception messages.

An allowlist pre-defines permitted fields:

~~~yaml
telemetryPolicy:
  version: vector-telemetry-policy-v2
  defaultAction: DROP
  metrics:
    allow:
      - db.operation.name
      - db.system
      - app.store.role
      - app.operation.outcome
      - app.filter.profile
      - app.environment
  traces:
    allow:
      - db.operation.name
      - db.system
      - app.store.role
      - app.filter.profile
      - app.retrieval.config.version
      - app.error.category
      - app.result.count
      - app.evidence.reference
  deny:
    - db.vector.query.content
    - db.vector.query.filter
    - db.vector.query.response.documents
    - user.id
    - tenant.id
    - authorization
    - cookie
    - api.key
    - access.token
  responseCapture:
    enabled: false
  rawQueryCapture:
    enabled: false
  rawFilterCapture:
    enabled: false
~~~

This is an application-proposed policy schema, not a native Spring AI configuration file. Field names and enforcement must be mapped to your ObservationConvention, filters, exporter processors, or logging framework.

**An allowlist does not exempt you from data classification.** A field named `app.store.role` still requires validation so it only holds approved internal values rather than arbitrary caller strings.

### 5.2. Redaction Must Handle Both Values and Structure

A sound redaction policy should:

1. Define which fields are permitted to remain.
2. Strip secrets and personal data per policy.
3. Normalize error categories instead of saving exception messages.
4. Cap attribute lengths and nested field counts.
5. Prevent log injection (newlines, control characters, forged structures).
6. Sanitize URL/query parameters and headers.
7. Inspect document contents and tool outputs, not just field names.

Simple regexes can catch certain emails or phone numbers, yet cannot prove a paragraph is free of sensitive data. Combine schema allowlists, secret scanning, language-appropriate PII detectors, policy reviews, and test fixtures.

### 5.3. Redaction Must Happen Before Data Leaves the Trust Boundary

Reference pipeline:

~~~text
Application
  -> safe Observation / structured logging
  -> in-process redaction or approved instrumentation
  -> local collector / gateway
  -> second redaction and validation
  -> telemetry exporter
  -> approved backend with RBAC and retention
~~~

If the application ships raw queries to a SaaS collector and redacts only in the dashboard UI, the data has already left your trust boundary. Place controls inside the application/in-process or in an organization-managed gateway before external exporters.

## 6. Pseudonymization and Safe Correlation

Sometimes engineering teams need to know multiple spans belong to the same evaluation run or cohort without storing real identifiers.

### 6.1. Prefer Opaque Correlation References

Generate a random `runId` carrying no personal information:

~~~text
runId = 7e4b9a21-6a13-4a...
traceId = 4f8d...
~~~

This reference can join traces to an ACL-protected evidence store. Never Base64-encode a tenant ID and call it anonymized; Base64 is merely encoding.

### 6.2. Hashing Does Not Automatically Anonymize

If queries have low variability, unkeyed hashes can be brute-forced via dictionaries. Keyed HMACs with managed secrets and key rotation reduce direct guessing, yet the output remains linkable pseudonymous data.

Rules:

- Never hash raw queries to create metric labels.
- Never use deterministic hashes of emails/tenant IDs as public tags.
- If a pseudonymous join key is needed, document purpose, key management, retention, access rights, and re-identification risk.
- Never treat pseudonymization as a substitute for authorization, encryption, or retention policies.

### 6.3. Avoid Predictable Identifiers

Sequential contract numbers, emails, usernames, or customer IDs can be inferred from hashes or partial strings. Correlation IDs should be random, non-reused across environments unless needed, and free of business data.

## 7. Java: Observing VectorStore Without Recording Raw Content

The following example demonstrates a Spring AI service using `VectorStore`, `SearchRequest`, `ObservationRegistry`, and `MeterRegistry`. The service records only:

- A `storeRole` from a finite catalog.
- A policy-approved `filterProfile`.
- Operation outcomes.
- Returned document counts.
- A controlled config version on the span.

Raw queries and raw filters still execute in the search request, yet never enter custom Observations, metric tags, or logs.

### 7.1. Query Policy and Configuration

~~~java
import java.util.Set;

public record SafeRetrievalPolicy(
        int topK,
        double similarityThreshold,
        String filterProfile,
        String trustedFilterExpression,
        String configVersion) {

    private static final Set<String> ALLOWED_FILTER_PROFILES =
            Set.of("public-policy", "tenant-policy", "no-filter");

    public SafeRetrievalPolicy {
        if (topK < 1 || topK > 50) {
            throw new IllegalArgumentException("topK out of bounds");
        }
        if (!Double.isFinite(similarityThreshold)
                || similarityThreshold < 0
                || similarityThreshold > 1) {
            throw new IllegalArgumentException("invalid threshold");
        }
        if (!ALLOWED_FILTER_PROFILES.contains(filterProfile)) {
            throw new IllegalArgumentException("invalid filter profile");
        }
        if (configVersion == null || configVersion.isBlank()) {
            throw new IllegalArgumentException("Missing config version");
        }
        if ("no-filter".equals(filterProfile)
                && trustedFilterExpression != null) {
            throw new IllegalArgumentException(
                    "no-filter must not contain a filter expression");
        }
        if (!"no-filter".equals(filterProfile)
                && (trustedFilterExpression == null
                || trustedFilterExpression.isBlank())) {
            throw new IllegalArgumentException("Missing filter expression");
        }
    }
}
~~~

`trustedFilterExpression` must be constructed by a trusted policy/security layer from verified identity. Never accept raw expressions from prompts, ChatModel, or user parameters. The `[0,1]` check is an illustrative assumption for adapters using that score range; verify your backend's semantics.

### 7.2. Service Emitting Safe Observations

~~~java
import java.util.List;
import java.util.Objects;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public final class SafeVectorSearchService {
    private final VectorStore vectorStore;
    private final ObservationRegistry observations;
    private final Counter querySuccess;
    private final Counter queryError;
    private final DistributionSummary resultCount;
    private final String storeRole;

    public SafeVectorSearchService(
            VectorStore vectorStore,
            ObservationRegistry observations,
            MeterRegistry meters) {
        this.vectorStore = Objects.requireNonNull(vectorStore);
        this.observations = Objects.requireNonNull(observations);
        this.storeRole = "policy-search"; // value from configured allowlist

        this.querySuccess = Counter.builder("app.vector.query.outcomes")
                .tag("store.role", storeRole)
                .tag("outcome", "success")
                .register(meters);
        this.queryError = Counter.builder("app.vector.query.outcomes")
                .tag("store.role", storeRole)
                .tag("outcome", "error")
                .register(meters);
        this.resultCount = DistributionSummary
                .builder("app.vector.query.result.count")
                .tag("store.role", storeRole)
                .register(meters);
    }

    public List<Document> search(
            String rawQuestion,
            SafeRetrievalPolicy policy) {

        Objects.requireNonNull(rawQuestion);
        Objects.requireNonNull(policy);

        SearchRequest.Builder requestBuilder = SearchRequest.builder()
                .query(rawQuestion)
                .topK(policy.topK())
                .similarityThreshold(policy.similarityThreshold());

        if (policy.trustedFilterExpression() != null) {
            requestBuilder.filterExpression(
                    policy.trustedFilterExpression());
        }
        SearchRequest request = requestBuilder.build();

        Observation observation = Observation.createNotStarted(
                        "app.vector.search", observations)
                .lowCardinalityKeyValue("store.role", storeRole)
                .lowCardinalityKeyValue(
                        "filter.profile", policy.filterProfile())
                .highCardinalityKeyValue(
                        "retrieval.config.version", policy.configVersion());

        observation.start();
        try {
            List<Document> documents = Objects.requireNonNull(
                    vectorStore.similaritySearch(request),
                    "VectorStore returned null");
            querySuccess.increment();
            resultCount.record(documents.size());
            return documents;
        }
        catch (RuntimeException original) {
            queryError.increment();
            // Only record normalized reason codes in the application span.
            observation.error(new IllegalStateException(
                    classifyError(original)));
            throw original;
        }
        finally {
            observation.stop();
        }
    }

    private String classifyError(RuntimeException error) {
        // Minimal example. Production must classify by adapter/provider
        // exception types rather than relying on data-bearing messages.
        if (error instanceof IllegalArgumentException) {
            return "INVALID_REQUEST";
        }
        return "VECTOR_QUERY_FAILED";
    }
}
~~~

**Safety highlights in the example:**

- `rawQuestion` and `trustedFilterExpression` are passed only to `SearchRequest`; they are never attached to Observations or metrics.
- Metric labels are `store.role` and `outcome`, forming a finite value set.
- Application spans record only `filter.profile`, `retrieval.config.version`, and classified error codes.
- Neither `Document`, request, filter, nor verbatim exception messages are logged.
- No document content is written to custom spans.

**Important limitation:** Spring AI may create child observations for VectorStore itself. Those framework spans may contain query/filter attributes depending on version and config. This example controls only the application-created observation; add framework convention/collector redaction and exporter tests for framework spans.

### 7.3. Why Not Log Exception Messages?

An exception might contain:

~~~text
Invalid query for tenant=customer-94821:
filter "email == 'person@example.com'"
~~~

Logging verbatim or calling `observation.error(original)` where messages/stack traces are automatically captured can unintentionally expose sensitive data. Keep finite reason codes in routine telemetry; save full exceptions in separate protected logs only when needed, with explicit redaction, ACLs, and retention.

Never swallow errors just to avoid logging. The application must still handle/propagate errors per contract; telemetry policies decide what gets exported without changing operation semantics.

## 8. Controlling Spans and Collectors

### 8.1. Defense-in-Depth Layers

| Layer | Responsibility | Example |
|---|---|---|
| Application boundary | Emit only safe attributes | Omit raw queries/filters from custom Observations |
| Spring AI instrumentation | Configure default observations | Disable response capture via supported properties |
| Observation convention/filter | Strip or replace sensitive attributes | Allowlist fields, normalize errors |
| Collector/gateway | Inspect and redact prior to export | Drop raw content attributes |
| Backend APM/log | Access control, encryption, retention, auditing | RBAC, restricted search, short retention |
| CI/tests | Detect sensitive fields before shipping | Canary values and assertions on captured spans |

Do not rely on a single layer. If custom code is clean while framework spans emit raw queries, data still leaks. If the collector scrubs traces while the app writes raw queries to a log file, copies still exist.

### 8.2. Key-Based Redaction and Allowlists

Example keys to strip from spans prior to export unless permitted by policy:

~~~text
db.vector.query.content
db.vector.query.filter
db.vector.query.response.documents
http.request.header.authorization
http.request.header.cookie
enduser.id
user.id
tenant.id
~~~

Exact key names vary by instrumentation and semantic convention version. Collector transform processors, exporter filters, and `ObservationFilter` have different APIs/syntaxes; verify your exact version before applying. Prefer **removing fields completely** when unneeded, rather than partial masking that leaves identifiable fragments.

If the organization requires raw evidence for evaluation, store it in a dedicated store with its own access control and retention—do not route it into normal traces just because a collector can redact it.

### 8.3. Do Not Confuse Sampling with Redaction

Sampling decides which traces are kept. It does not sanitize kept traces. A 1% trace sampling policy still exposes full queries for 1% of requests.

Redaction must run before export. Sampling reduces volume and selects traces for analysis, yet never replaces classification, allowlisting, or access controls.

### 8.4. Preventing Log Injection and Payload Bloat

Raw documents can contain newlines, control characters, markup, or user-crafted strings designed to spoof log viewers. When logging permitted values:

- Use structured logging instead of free-form string concatenation.
- Cap field lengths.
- Escape control characters per output format.
- Never render HTML/Markdown from documents as trusted content.
- Never stuff full payloads into exception messages.
- Enforce quotas on attribute counts and span sizes.

## 9. Storing Evaluation Evidence Without Exposing Data in Telemetry

Relevance/fact-checking evaluation requires evidence; that does not mean all evidence belongs in traces.

### 9.1. Splitting Data Into Two Streams

~~~mermaid
flowchart TD
  A["RAG request"] --> B["Safe telemetry"]
  A --> C["Evaluation evidence"]
  B --> D["Metrics / traces / logs"]
  D --> E["APM backend: metadata, duration, status"]
  C --> F["Restricted evidence store"]
  F --> G["ACL + encryption + retention"]
  G --> H["Authorized evaluator / reviewer"]
  E --> I["Trace reference"]
  I --> H
~~~

**Safe telemetry** holds approved operational metadata. **Evaluation evidence** may hold queries, retrieved IDs, provided context, answers, and gold labels when truly required, governed by dedicated access controls and purpose.

### 9.2. Minimal Evidence Receipt

A receipt may contain only metadata and references:

~~~json
{
  "runId": "random-run-reference",
  "traceId": "trace-reference",
  "datasetVersion": "support-rag-v8",
  "pipelineVersion": "rag-pipeline-v7",
  "indexVersion": "policy-index-v5",
  "embeddingModelVersion": "embedding-model-b",
  "promptVersion": "refund-prompt-v6",
  "chatModelVersion": "chat-model-b",
  "storeRole": "policy-search",
  "filterProfile": "tenant-policy",
  "topK": 5,
  "returnedCount": 3,
  "providedDocumentCount": 2,
  "evidenceRef": "restricted://evaluation/runs/random-run-reference",
  "capturePolicyVersion": "vector-telemetry-policy-v2"
}
~~~

This is an application-proposed schema. `evidenceRef` must be a real reference issued by the evidence store, not a fabricated string treated as an existing artifact. When raw context capture is unauthorized, the receipt records denied/missing capture status without synthesizing evidence.

### 9.3. When Evidence Is Missing

Distinguish:

- **PASS:** evaluator had full evidence and the criterion succeeded.
- **FAIL:** evidence was complete, yet content/behavior failed.
- **ERROR:** grading required evidence, yet capture or the evaluator failed.
- **NOT_APPLICABLE:** criterion does not apply per rubric.
- **REDACTED:** data was stripped by policy; check whether remaining metadata can still score the criterion.

Never turn `REDACTED` into `PASS`. If a criterion requires document text to verify facts while policy bars the evaluator from seeing text, mark `ERROR`/`NOT_APPLICABLE` per pre-defined grading rules. Never silently weaken data protections just to raise coverage.

### 9.4. Separating Operational Access from Content Review Access

Dashboard operators may need:

- Query rate, latency, error rate, store role, and index version.
- Error categories and trace references.

Content evaluators may need:

- Queries, source documents, provided context, and answers.
- Dataset gold labels and rubrics.

These two groups do not necessarily need the same permissions. Use separate roles/ACLs, audit evidence reads, and enforce bounded access windows. Never grant everyone read access to full raw traces simply because they need to check p95.

## 10. Testing Against Data Leakage

A policy is only meaningful when tested on real instrumentation and exporter outputs.

### 10.1. Canary Testing

Build a synthetic fixture with unmistakable strings:

~~~text
query: CANARY_QUERY_SECRET_7F91
filter: customerRef == 'CANARY_TENANT_42'
document: CANARY_DOCUMENT_PRIVATE_6B2A
prompt: CANARY_PROMPT_INTERNAL_91AC
~~~

Run a query through the test pipeline and capture:

- Micrometer observations and span attributes.
- Registered metrics.
- Structured application logs.
- Exported OTLP/trace payloads at a test collector.

Then assert the canaries appear in zero standard telemetry sinks. If the evidence store is permitted to hold content under test policy, verify only the protected artifact contains them.

### 10.2. Testing Allowlists and Denylists

Tests should confirm:

1. `db.operation.name`, `db.system`, and `store.role` are preserved properly.
2. Raw queries, raw filters, and document content do not appear.
3. Authorization headers, cookies, API keys, and secrets do not appear.
4. Exception messages containing canaries are not exported.
5. Metrics contain no `query`, `tenant.id`, `document.id`, or `traceId` labels.
6. Trace references contain no user/tenant identifiers.
7. Oversized attributes or nested payloads exceeding limits are dropped/trimmed per policy.
8. Response-logging-off config continues working after upgrading Spring AI versions.

### 10.3. Dependency Upgrade Tests

When upgrading Spring AI, Micrometer, the OpenTelemetry agent, or collectors:

- Diff the lists of emitted span names and attribute keys before vs. after.
- Inspect new fields that might contain raw content.
- Re-run canary tests.
- Verify `log-query-response` still takes effect on that version.
- Confirm exporters and backends do not create unapproved copies.
- Ship only after privacy regression tests PASS.

A new dependency can add attributes or alter conventions. Never assume an old policy stays complete across upgrades.

## 11. Java: Testing Collection Policies and Metric Tags

A unit test for the wrapper can verify the service registers only approved tags. Example:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class SafeVectorSearchServiceTest {
    @Test
    void metricsUseOnlyApprovedLowCardinalityTags() {
        VectorStore store = mock(VectorStore.class);
        when(store.similaritySearch(any(SearchRequest.class)))
                .thenReturn(List.of(Document.builder()
                        .id("fixture-doc")
                        .text("Fixture content")
                        .build()));

        try (var meters = new SimpleMeterRegistry()) {
            var service = new SafeVectorSearchService(
                    store, ObservationRegistry.create(), meters);
            var policy = new SafeRetrievalPolicy(
                    5, 0.70, "no-filter", null, "retrieval-v3");

            service.search("CANARY_QUERY_SECRET_7F91", policy);

            var counter = meters.get("app.vector.query.outcomes")
                    .tag("store.role", "policy-search")
                    .tag("outcome", "success")
                    .counter();
            assertEquals(1.0, counter.count());

            assertTrue(meters.getMeters().stream()
                    .filter(m -> m.getId().getName()
                            .startsWith("app.vector."))
                    .flatMap(m -> m.getId().getTags().stream())
                    .noneMatch(tag ->
                            tag.getKey().equalsIgnoreCase("query")
                            || tag.getKey().equalsIgnoreCase("tenant.id")
                            || tag.getKey().equalsIgnoreCase("document.id")));
        }
    }
}
~~~

This is a unit test example for metrics created by the wrapper. It **does not prove** default Spring AI spans or collectors were redacted; integration tests with a test exporter/collector are required to inspect the full payload after instrumentation.

### 11.1. Integration Testing with a Test Exporter

An integration test should:

1. Use a VectorStore stub returning documents with canary content.
2. Submit queries with canary text.
3. Construct filter fixtures with a canary tenant.
4. Capture all observations/spans via a test handler/exporter.
5. Serialize metric/span/log payloads the same way the real exporter does.
6. Assert raw canaries are absent from telemetry sinks.
7. Assert permitted operational fields remain intact.
8. Verify the separate evidence store enforces permissions and test policy if enabled.

Do not assert only on Java objects prior to export. Redaction must be verified on the **final exported payload**, since exporters, agents, or collectors may add attributes.

## 12. Runbook When Raw Content Appears in Traces or Logs

If queries, filters, documents, or secrets appear in telemetry:

1. Identify the field, sink, start time, and all potential copies.
2. Determine whether the content is PII, confidential data, or a credential; assess blast radius per organizational policy.
3. Disable the relevant capture/route or apply pre-export redaction without breaking essential operational metrics.
4. Identify every exporter, collector, APM, log search index, alert, dashboard, ticket, and backup that received the data.
5. Restrict view/search/export permissions; preserve audit evidence per organizational incident-response procedures.
6. Execute credential rotation procedures if secrets leaked; never delete a single span and declare the incident closed.
7. Purge copies and enforce retention per regulations/policy; document anything unremovable or expired.
8. Add a canary regression test and re-verify after deployment.
9. Document root cause: custom logging, framework observation, agent, exporter, or collector.

If live credentials appear in telemetry, treat it as a security incident and follow your organization's response/rotation procedures. Never paste secrets into tickets or reports as examples.

## 13. Common Pitfalls

1. **Assuming high cardinality means non-sensitive.** Query/filter/document content can still be confidential.
2. **Redacting only in the dashboard UI.** Raw data was already transmitted and stored in collectors/backends.
3. **Relying solely on field-name blocklists.** PII can hide in descriptions, payloads, or exception messages.
4. **Logging full `Document.toString()`.** Can dump sensitive contents and metadata.
5. **Turning on query response logging to debug production.** Can record entire retrieved documents.
6. **Treating `log-query-response=false` as protecting every field.** Raw queries/filters/logs still need separate policies depending on instrumentation.
7. **Hashing emails/tenant IDs into metric tags.** Hashes can be brute-forced and still explode cardinality.
8. **Using Base64 as encryption.** Base64 is only encoding.
9. **Using sampling instead of redaction.** Retained traces still leak data.
10. **Logging verbatim exceptions.** Messages/URLs/stack traces may contain filters or secrets.
11. **Granting all engineers access to raw traces.** Dashboard access does not equal customer-content access.
12. **Testing only Java objects pre-exporter.** Agents/collectors can add or transform attributes.
13. **Skipping checks after dependency upgrades.** Conventions and emitted attributes can change.
14. **Deleting evidence to dodge risk while still reporting evaluation PASS.** Missing grading data must be represented honestly.
15. **Treating vector embeddings as anonymous data.** Vectors can reveal information about source content and require policy-aligned protection.

## 14. Self-Guided Practice Lab

**Scenario:** A Spring AI application uses a VectorStore storing customer support records. Operations wants to enable tracing to diagnose slow retrieval, while the evaluation team needs queries, retrieved documents, and context to score relevance/fact checking.

Requirements:

1. Classify `db.vector.query.content`, `db.vector.query.filter`, `db.vector.query.response.documents`, `db.system`, `db.operation.name`, tenant ID, document ID, and trace ID.
2. Build an allowlist policy for metrics, spans, and logs; set `defaultAction: DROP` for custom attributes.
3. Configure response-document logging off using the supported Spring AI property; verify exact version behavior.
4. Write `SafeVectorSearchService` recording only store role, filter profile, config version, outcome, and result count.
5. Create canary queries, filters, and document content; run them through full instrumentation.
6. Capture payloads from a test exporter/collector and confirm canaries never appear in standard metrics, traces, and logs.
7. Set up a separate ACL-protected evidence store allowing authorized evaluators to read context, linked via an opaque `runId`.
8. Test that raw queries/filters are never added to metric labels or custom spans.
9. Trigger an exception containing a canary in its message and verify only a reason code is exported instead of the verbatim message.
10. Upgrade Spring AI/Micrometer in a test environment and re-run privacy regression tests.
11. Design distinct permissions for operations vs. content evaluators, documenting retention and auditing.
12. Write a runbook for handling raw document content discovered in APM.

**Self-check questions:**

- Why can query content be both high cardinality and confidential data?
- How do metrics, traces, and logs differ in storage and searchability risks?
- Why is an allowlist usually safer than a blocklist alone?
- What does `log-query-response=false` control, and what does it not control?
- Why does sampling not replace redaction?
- Does hashing a raw query guarantee anonymity?
- When an evaluator lacks permission to read redacted context, what evaluation status is appropriate?
- Why must tests verify post-exporter payloads rather than only Observation objects?

## 15. Implementation Checklist

- [ ] Classify data across queries, filters, documents, prompts, responses, tool arguments, and exceptions.
- [ ] Distinguish cardinality from sensitivity; never use high cardinality as automatic justification for capture.
- [ ] Keep metrics strictly to finite, approved labels.
- [ ] Never collect raw queries, raw filters, document content, or prompts by default.
- [ ] Set/verify `spring.ai.vectorstore.observations.log-query-response` for your version when disabling response capture.
- [ ] Inspect Spring AI framework spans, not just custom Observations.
- [ ] Enforce allowlists with default-drop behavior for custom telemetry attributes.
- [ ] Run redaction before data leaves the trust boundary; collectors serve as an additional defense layer.
- [ ] Never export secrets, credentials, authorization headers, or cookies.
- [ ] Never use Base64 or plain hashes as anonymization; govern pseudonymous IDs under explicit policy.
- [ ] Store evaluation evidence in a store with ACLs, encryption, retention, and audits.
- [ ] Separate permissions for operations teams vs. content evaluators.
- [ ] Maintain canary tests for queries/filters/documents/exceptions across metrics, traces, logs, and exporters.
- [ ] Re-run privacy regression tests after upgrading Spring AI, Micrometer, agents, or collectors.
- [ ] Never use sampling as a substitute for redaction.
- [ ] Report missing evidence as ERROR/REDACTED per rubric rather than auto-PASS.
- [ ] Maintain a runbook for handling raw content or secrets discovered in telemetry.

## Summary

VectorStore telemetry can carry far more than performance numbers. Queries, filters, documents, prompts, responses, and exceptions can all contain personal data, proprietary content, or credentials. High cardinality only describes value count—not whether data is safe. Classify data, define explicit purposes, prefer allowlists, drop raw content by default, and inspect the full export path.

Spring AI provides observations for VectorStore operations plus query/response attributes depending on implementation. Disabling response logging helps prevent capturing returned document contents, yet does not replace policies for queries, filters, logs, and custom attributes. A secure architecture keeps operational metadata in metrics/traces while storing evidence needed for relevance/fact checking in a separate store governed by ACLs, encryption, retention, and audits. Canary tests on final exported payloads catch privacy regressions whenever code or dependencies change.

## References

- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): VectorStore observations and query/response attributes.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): VectorStore, SearchRequest, metadata filtering, and retrieval results.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): low/high-cardinality key values and correlating metrics/traces.
- [OpenTelemetry — Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/): controlling sensitive data in telemetry.
- [OpenTelemetry — Collector Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor): transforming/deleting attributes before export.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data not to log, sanitization, and log protection.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): managing and protecting secrets.
