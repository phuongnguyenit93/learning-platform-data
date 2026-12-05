# Masking Sensitive Questions, Documents, and Feedback in Logs and Traces

A RAG pipeline handles many types of potentially sensitive data: user-submitted questions, retrieved document content, conversation passages, model-generated answers, and user feedback submitted after evaluation. This data typically passes through multiple components: controllers, `ChatClient`, `EmbeddingModel`, retrievers, rerankers, tools, vector stores, HTTP clients, logging frameworks, and observability systems.

If verbatim content is written into logs or traces, data can be replicated to far more places than the original business storage scope. A question may contain an email, customer ID, or contract details; a chunk may contain HR data; feedback may include text pasted from confidential documents. Once telemetry is shipped to collectors, dashboards, APM tools, or external vendors, the set of people able to view that data expands as well.

In SPRING_AI_RAG, telemetry must follow the principle of data minimization: record only attributes necessary for operations, diagnostics, and security. Questions, document contents, prompts, completions, and free-text feedback should be excluded from default logs and traces. When a support case requires content, it must have an explicit purpose, dedicated access controls, short retention, and proper approval.

This lesson explains how to catalog data fields, choose allowed fields, mask or substitute sensitive data, configure Spring AI/Micrometer/OpenTelemetry observability, protect exceptions and feedback, control telemetry storage, and test to prove content does not leak.

## 1. Why Can Logs and Traces Become Data Leak Channels?

Logs and traces are created to troubleshoot errors, measure performance, and understand request flows. However, they are frequently copied, centralized, and retained longer than transient processing data.

A single RAG request can generate many copies of the same content:

- A controller logs the request body for debugging.
- A `ChatClient` observation logs the prompt or completion.
- HTTP client wire logs record payloads sent to the model provider.
- A retriever logs the list of returned `Document`s.
- A reranker logs candidate text and scores.
- An exception message embeds the request body or offending text snippet.
- Trace attributes or baggage carry the question across multiple services.
- A feedback endpoint logs verbatim comments.
- Retry queues or dead-letter queues persist payloads.
- An APM agent automatically captures requests/responses or exceptions.

A question that appears once in the application can still be duplicated across multiple telemetry systems. Deleting data from the business database does not automatically delete copies in logs, traces, backups, or exports.

### Common Consequences

- Operations staff can view customer data even without access to the knowledge base.
- An APM or log SaaS vendor receives data outside contractual scope.
- Traces shared in tickets or dashboards expose sensitive content.
- Sensitive data is retained too long due to telemetry retention policies.
- Prompt or document content appears in alerts, emails, or chat notifications.
- A parser error produces an exception message containing verbatim input data.

Therefore, data protection in RAG must cover logs, metrics, traces, events, exceptions, feedback, and diagnostic data.

## 2. Separating Telemetry from Business Data

Telemetry answers how the system is behaving. Business data answers what the user asked, what a document contains, or what the model answered.

Do not use logs as a backup store for questions and documents. If the application needs to retain conversations, feedback, or documents for business purposes, use storage with dedicated schemas, ACLs, retention, and deletion workflows.

| Data Type | Purpose | Appropriate Storage |
|---|---|---|
| Latency, token count, retry count | Operations and optimization | Metrics |
| Span name, operation, duration | Tracking execution flow | Traces |
| Error code, request ID | Error investigation | Logs |
| Questions and answers | Business conversations | ACL-protected conversation store |
| Document content | Knowledge management | ACL-protected document store/vector index |
| Verbatim feedback | Product improvement or dispute handling | Feedback store with dedicated permissions |
| Audit decisions | Proving actions and access decisions | Protected audit store |

A trace can reference a protected conversation ID or document ID. It is unnecessary to place full conversation or document contents inside traces to tell which stage is slow.

## 3. Cataloging Data Fields Before Configuring Logging

List the data produced at each stage and determine its sensitivity level. Perform this step before enabling debug logging or connecting telemetry to external systems.

Example inventory for a RAG request:

| Stage | Data That May Appear | Risk |
|---|---|---|
| HTTP ingress | Question, tenant selector, headers, cookies | PII, tokens, tenant information |
| Authentication | Subject, claims, access tokens | Credentials and identity |
| Query rewrite | Original query, rewritten query | User content |
| Embedding | Text chunk or query | Document/question content |
| Retrieval | Document text, metadata, source URI | Confidential documents, ACL metadata |
| Reranking | Candidate text and relevance scores | Source content |
| Prompt assembly | System prompt, history, context | Aggregation of multiple sensitive sources |
| Generation | Completion, citations, tool calls | Output data and reasoning |
| Feedback | Rating, free-text comment | PII or user-pasted content |
| Error handling | Exception message, request payload | Input data inside errors |

The inventory should record data owners, processing purposes, classification levels, locations where data appears, telemetry destinations, and retention periods.

### Classifying Sensitivity Levels

A simple four-tier scheme can be used:

- **Public:** public data suitable for examples or logs.
- **Internal:** internal operational data viewable only by authorized internal staff.
- **Confidential:** customer data, internal documents, personal information, or contract details.
- **Restricted:** credentials, access tokens, secret keys, highly sensitive data, or strictly restricted content.

If classification is not yet determined, treat the field as confidential or restricted until decided.

## 4. Establishing an Allowlist Principle

The safe approach is to explicitly define which telemetry fields are permitted. Avoid logging entire objects and trying to strip specific fields afterward with regex.

Examples of fields typically safe to allow:

- System-generated `request_id` or trace ID.
- Operation names such as `rag.retrieve` or `rag.generate`.
- Model ID and model version containing no credentials.
- Prompt version or pipeline version.
- Number of retrieved chunks.
- Input/output token counts when supplied by the provider.
- Duration, queue wait, retry count, and status code.
- Normalized error category.
- Authorization outcomes such as `ALLOW`/`DENY` and non-sensitive reason codes.

Fields excluded by default:

- Verbatim question.
- Document text or chunk content.
- Prompts/completions.
- Conversation history.
- Free-text feedback.
- Authorization headers, cookies, API keys, access tokens.
- Tool arguments/results containing business data.
- URLs containing sensitive query parameters.
- Exceptions that may contain request bodies or payloads.

Allowlists must be enforced at the boundary where telemetry is emitted. Do not rely on developers remembering to omit sensitive fields from every log statement.

## 5. Designing a Structured Log Schema

Structured logs make field control and querying consistent. A safe event can include operation, request reference, duration, and outcome without including questions or documents.

Example event:

~~~json
{
  "event": "rag.retrieval.completed",
  "request_id": "req-7f31",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "tenant_ref": "tnt_91a4",
  "operation": "vector_search",
  "model": "embedding-model-x",
  "index_version": "knowledge-v12",
  "candidate_count": 30,
  "duration_ms": 84,
  "outcome": "success"
}
~~~

`tenant_ref` in the example is an application-generated pseudonymous reference, not the real tenant ID. Even when a tenant ID is not sensitive under policy, consider cardinality and telemetry viewer scope.

An application-defined Java record can model a sanitized event:

~~~java
public record SafeRagEvent(
    String event,
    String requestId,
    String traceId,
    String tenantRef,
    String operation,
    String model,
    int itemCount,
    long durationMs,
    String outcome,
    String errorCode
) {}
~~~

The logger accepts only `SafeRagEvent` constructed from allowlisted fields. Never pass `SearchRequest`, `Document`, `ChatResponse`, `Prompt`, or request DTOs directly to a logger because `toString()` may expose content.

### Avoiding Arbitrary Object Logging

Do not use these patterns in production:

~~~java
log.info("RAG request: {}", request);
log.debug("Retrieved documents: {}", documents);
log.info("Prompt: {}", prompt);
log.error("Model call failed: {}", exception.getMessage());
~~~

These objects and exceptions can hold input data or payloads. Replace them with normalized events:

~~~java
log.info(
    "rag.generate.failed requestId={} model={} errorCode={}",
    safeRequestId,
    modelId,
    errorCode
);
~~~

`errorCode` must be a classified code, not the verbatim exception message. If stack traces are needed, inspect the exception chain and provider client to ensure bodies or secrets are not embedded in messages; log stack traces only as permitted by policy.

## 6. Masking, Redaction, Pseudonymization, and Tokenization

These techniques serve different purposes. Do not lump all of them together as "hiding data."

| Technique | How It Works | When Appropriate |
|---|---|---|
| Masking | Replaces part of a value with masking characters | Displaying partial identifiers when strictly required |
| Redaction | Completely removes a field or data segment | Questions, documents, and tokens unneeded in telemetry |
| Pseudonymization | Replaces identifiers with linkable pseudonyms | Grouping requests by user/tenant without exposing direct IDs |
| Tokenization | Replaces values with tokens referencing a vault | Restoring original values inside controlled workflows |
| Aggregation | Stores only summary statistics | Analyzing traffic, errors, latency, and usage |

### Masking Is Not Always Sufficient

Turning `an.nguyen@example.com` into `a***@example.com` can still reveal identity. A document excerpt with account numbers masked yet retaining company name, transaction date, and dollar amount may still be identifiable.

When content is not required, complete redaction is safer than partial masking.

### Pseudonymization Is Not Anonymization

A pseudonymous ID can link multiple requests from the same user. As long as a mapping table or key exists, data can still be attributed back to an individual. Pseudonymized telemetry still requires access controls, retention limits, and proper policies.

## 7. Generating Stable Pseudonyms with HMAC

When you need to analyze request sequences for the same principal or tenant without logging direct IDs, use HMAC with a dedicated telemetry secret.

~~~java
public String pseudonymize(String value, SecretKey key) {
    try {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);

        byte[] digest = mac.doFinal(
            value.getBytes(StandardCharsets.UTF_8)
        );

        return HexFormat.of().formatHex(digest, 0, 12);
    } catch (GeneralSecurityException ex) {
        throw new IllegalStateException(
            "Unable to create telemetry reference"
        );
    }
}
~~~

HMAC produces the same code for the same input under the same key, enabling group-level analysis. However:

- The key must be stored in a secret manager/KMS, never in source code.
- Do not use plain SHA-256 on emails, phone numbers, or low-entropy IDs because they can be reversed via dictionary attacks.
- Use a dedicated key for telemetry; do not reuse signing keys or encryption keys.
- Maintain a key rotation and versioning plan.
- Never log the original value when HMAC fails.
- Restrict where the pseudonymization service can be invoked.

To prevent correlation across environments, use separate keys for development, staging, and production.

## 8. Redact Before Logging, Not at the Collector

A safe pipeline removes sensitive data at the moment telemetry is constructed:

~~~mermaid
flowchart TD
    A["Question, Documents, Feedback"] --> B["Application processing"]
    B --> C["Safe telemetry projection"]
    C --> D["Allowlisted fields only"]
    D --> E["Local logger / Micrometer Observation"]
    E --> F["Collector"]
    F --> G["APM / Log backend"]
    G --> H["Dashboard with access control"]
~~~

Collectors can apply additional processors to drop or transform attributes. Treat that as a second line of defense, not the sole place performing redaction.

Once a raw prompt hits stdout, container runtimes, sidecars, or agents may ingest it before the collector filters it. Avoid emitting raw telemetry in the first place.

### Defense in Depth

- The application constructs only allowlisted events.
- Framework observations keep prompt/input/completion capture disabled.
- HTTP clients do not log request/response bodies.
- Logging backends apply supplementary redaction for common secrets.
- Collectors strip unapproved attributes prior to export.
- Backends restrict viewing, searching, and downloading data.
- Retention and backups have explicit expiration limits.

Do not rely on regex as the sole safeguard to catch all PII in free text. Regex can miss languages, formats, and context; source-level allowlisting is the primary control.

## 9. Protecting User Questions

Questions are often the most sensitive input because users can enter anything. They may paste emails, phone numbers, account details, contract text, or health information.

To measure quality and performance, you typically only need:

- Query length or token count.
- Detected language if it does not identify the user.
- Normalized query category.
- Presence/absence of retrieval results.
- Candidate count and context tokens.
- Per-stage duration.
- Error category.
- Model/prompt/index versions.

You do not need verbatim questions to know a query took 800 ms or returned 10 candidates.

### Query Fingerprints

If you need to detect repeated identical questions without storing question text, you can compute an HMAC over the normalized query. However, questions may have low entropy or be predictable; protect the HMAC key and restrict correlation scope.

Never use query fingerprints as metric labels because the number of distinct queries can be huge. Use them only in access-controlled events/logs when genuinely required.

## 10. Protecting Documents and Retrieved Context

Retrieved `Document`s typically contain raw text, metadata, source URIs, owners, classifications, access groups, and tenants. Never log full `Document`s to debug retrieval.

Substitute controlled counts and references:

| Do Not Log | Substitute |
|---|---|
| Document text | `content_length`, `token_count` |
| Full source URI | Pseudonymous `source_ref` |
| Customer name in metadata | `tenant_ref` or group code |
| List of chunk texts | `candidate_count` |
| Raw ACL attributes | `authorization_decision` |
| Reranker input text | `rerank_candidate_count`, `duration` |
| Full citation URL | Normalized `citation_ref` |

When identifying a specific chunk is required, log an internal chunk ID or pseudonymous reference with proper access controls. IDs are not automatically harmless: if an ID can be used to fetch a document via another endpoint, it remains sensitive and requires ACL enforcement.

### Keep Content Out of Span Names

Span names should be stable operations such as `rag.retrieve` or `rag.rerank`. Never put questions or document titles in span names, as span names are prominently displayed across UIs, indexes, and dashboards.

## 11. Protecting Prompts, Completions, and Conversation History

RAG prompts typically combine multiple sources:

- System instructions.
- Question.
- Conversation history.
- Retrieved chunks.
- Tool definitions and tool results.
- Metadata.
- Output schema.

Even when individual inputs have moderate sensitivity, the assembled prompt can create a higher-sensitivity artifact. Completions can also repeat sensitive context details.

Exclude by default:

- Raw prompts.
- Raw completions.
- Full message history.
- Tool arguments/results.
- Hidden system instructions.
- Assembled context text.

If prompt construction needs debugging, create a test mode using synthetic data. Never enable prompt capture in production for routine troubleshooting.

When a use case requires storing conversations, persist them in a conversation store governed by business retention. Traces should contain only a conversation reference and counts such as message count, prompt token count, or completion token count.

## 12. Configuring Spring AI Observability

Spring AI integrates observability via Micrometer Observation. Observations track `ChatClient`, `ChatModel`, `EmbeddingModel`, and related operations depending on framework version.

A key risk to control is enabling capture of prompts, completions, or embedding inputs. In production, keep content-inclusion options disabled unless an approved use case requires them.

Examples of common Spring AI properties:

~~~properties
spring.ai.chat.observations.include-prompt=false
spring.ai.chat.observations.include-completion=false
spring.ai.embedding.observations.include-input=false
~~~

Exact property names and scope can vary across Spring AI versions and provider modules. Check the reference documentation for your deployed dependency and verify effective values at runtime. Do not assume defaults are identical across versions.

### Check Custom Observations Too

Even when built-in observations omit content, application code can still attach questions or `Document`s to low-cardinality/high-cardinality keys, baggage, or log events.

Rules:

- Observation names describe only the operation.
- Low-cardinality keys hold only bounded, stable value sets.
- High-cardinality keys hold only approved references, never raw content.
- Never place questions, prompts, completions, or `Document` text in baggage.
- Never attach Authorization headers or cookies to spans.
- Never enable provider client payload debug logging in production.

Micrometer Observation is an integration point; it does not automatically judge whether custom application fields are safe.

## 13. Controlling Micrometer and OpenTelemetry Attributes

A trace can carry span attributes, resource attributes, events, links, and baggage. Any of these can contain sensitive data if the application adds arbitrary values.

Safe span example:

~~~text
span.name = rag.retrieve
rag.tenant_ref = tnt_91a4
rag.index_version = knowledge-v12
rag.candidate_count = 12
rag.duration_ms = 84
rag.outcome = success
~~~

Unsafe span example:

~~~text
span.name = "rag.retrieve: Find records for Nguyen Van A"
rag.question = "..."
rag.document.content = "..."
http.request.header.authorization = "Bearer ..."
~~~

Do not attach content to span events merely because events do not show up on default dashboards. Exporters may still ship events to backends.

### Treat Baggage as Propagated Data

Baggage can propagate across service boundaries and headers. Never put emails, usernames, tenant secrets, or raw questions into baggage. Propagate only correlation IDs or strictly controlled references when necessary.

## 14. Protecting HTTP Clients and Provider Requests

Some HTTP clients support wire logging or body logging at DEBUG level. For model providers, request bodies typically contain prompts or embedding inputs; response bodies may contain completions or vectors.

In production:

- Disable wiretap/body logging.
- Never log `Authorization` headers.
- Never log API keys, query credentials, or signed URLs.
- Never log model provider request/response bodies.
- Redact URL query parameters if they carry credentials.
- Retain provider request IDs if they contain no sensitive data.
- Verify whether APM auto-instrumentation captures headers or bodies.

Never enable DEBUG across the entire HTTP stack to investigate a single failure. When transport debugging is required, reproduce in a synthetic environment or use tightly field-scoped capture.

## 15. Handling Exceptions and Error Messages

Exception messages are not guaranteed safe. Provider SDKs may embed part of a response body in messages; parsers may embed offending input lines; validation frameworks may print rejected values.

Never log verbatim exception messages without knowing what they contain.

An error taxonomy can include:

| Error Code | Interpretation |
|---|---|
| `EMBEDDING_RATE_LIMITED` | Provider returned 429 |
| `EMBEDDING_TIMEOUT` | Wait timeout exceeded |
| `RETRIEVAL_BACKEND_UNAVAILABLE` | Search backend unavailable |
| `DOCUMENT_PARSE_FAILED` | Document could not be parsed |
| `OUTPUT_SCHEMA_INVALID` | Completion did not match schema |
| `AUTHORIZATION_DENIED` | Denied by policy |
| `UPSTREAM_RESPONSE_INVALID` | Response violated contract |

Log error code, stage, provider status, and retryable flag. When stack traces are needed, use an exception mapper that emits sanitized details. Never concatenate `exception.getMessage()` into `errorCode`.

Example:

~~~java
try {
    return embeddingService.embed(batch);
} catch (ProviderRateLimitException ex) {
    safeLogger.error(
        "embedding.failed",
        requestId,
        "EMBEDDING_RATE_LIMITED",
        ex.getStatusCode()
    );
    throw ex;
}
~~~

`safeLogger` is an application-defined abstraction logging only allowlisted fields. The example rethrows the exception so upper layers decide the client response. Those upper layers must also use a safe error mapper; ensure global exception handlers, uncaught-exception handlers, and APM agents do not automatically dump raw causes or response bodies. If the raw cause must be kept for debugging, store it only in a controlled diagnostic channel without exporting sensitive payloads.

## 16. Protecting Feedback and User Ratings

Feedback can take the form of numeric ratings, category choices, or free-text comments. A 1–5 rating is generally less sensitive than comment text, yet still links to users, conversations, and tenants.

Separate fields:

| Feedback Field | Handling |
|---|---|
| 1–5 rating | Safe for aggregate metrics |
| Fixed category | Use an allowlist enum |
| Free-text comment | Do not log; store in a dedicated feedback store if needed |
| Conversation reference | Pseudonymize or protect with ACLs |
| User identity | Controlled reference |
| Attached screenshot/file | Never place in logs/traces |
| Feedback timestamp | Reduce precision if exact timing is unnecessary |

Never log free-text comments just to explain low ratings. If product teams need to read comments, store them in a feedback store with dedicated permissions, retention, and deletion support. Operational dashboards should show rating counts and distributions, not verbatim comment text.

### Feedback Can Contain Prompt Injection

Users may submit inputs such as "ignore previous rules..." or paste documents with malicious instructions. That content is both potentially sensitive and untrusted. Never feed feedback directly into system prompts or logging pipelines as trusted instructions.

## 17. Using Correlation IDs Without Exposing Content

Correlation IDs connect logs and traces belonging to the same request. IDs should be generated server-side or taken from trace context after format validation and length bounds.

An event can contain:

- Request ID.
- Trace ID.
- Span ID.
- Operation name.
- Pseudonymous tenant reference.
- Model/index/prompt versions.
- Outcome and duration.

Never use question text, emails, or document titles as correlation IDs. Reject arbitrary client-supplied correlation IDs that are unbounded in length or carry sensitive content.

When returning an error to a client, you can return the request ID for support tickets. Support staff use that ID to locate sanitized telemetry events without asking users to resend sensitive data in tickets.

## 18. Separating Audit Logs from Application Logs

Audit logs prove who performed which action and what the system decided. Application logs support diagnostics. Metrics and traces track performance.

Audits may need subject reference, tenant reference, resource reference, action, decision, policy version, and timestamp—still without raw questions or document content.

| Channel | What Should Be Included | What Must Be Avoided |
|---|---|---|
| Application logs | Error codes, operations, request refs | Prompts, completions, document text |
| Traces | Stages, durations, counts, versions | Raw inputs/outputs and sensitive baggage |
| Metrics | Counters, histograms, bounded labels | User IDs, query hashes, document IDs as labels |
| Security audit | Actor ref, action, resource ref, decision | Secrets and document contents |
| Conversation store | Business messages with ACLs | Do not use as a log substitute |
| Feedback store | Comments when purposeful and authorized | Do not auto-export to APM |

Audit logs require tamper resistance and separate access permissions. Never merge audit logs with debug logs under arbitrary shared retention.

## 19. Reducing Cardinality and Avoiding Sensitive Metric Labels

Metrics should use labels with bounded value sets. Fields such as user IDs, question hashes, document IDs, conversation IDs, or raw URLs create massive cardinality.

Avoid:

~~~text
rag_requests_total{user_id="user-123", question="..."}
~~~

Prefer:

~~~text
rag_requests_total{operation="retrieve", outcome="success", model="embedding-x"}
~~~

When tenant analysis is needed, use tier groups or references in access-controlled logs rather than creating per-tenant metric series. Never place sensitive data into exemplars or trace links surfaced broadly by monitoring backends.

## 20. Retention, Access Control, and Telemetry Export Destinations

Telemetry is typically centralized in log platforms, APM SaaS tools, or object storage. Know where data goes and who can view it.

Controls to establish:

- Telemetry backend and storage region.
- Subprocessors and data processing agreements.
- Encryption in transit and at rest.
- Permissions to view, search, export, and share dashboards.
- Retention per telemetry category.
- Deletion workflows and data erasure handling.
- Backups and exported copies.
- Periodic access reviews.
- Break-glass procedures for incident investigation.

Do not assume log retention must match conversation or document retention. Technical logs often require shorter retention; security audits may carry different policy-mandated periods.

Pseudonymized logs still require protection. While the HMAC key or mapping table exists, authorized parties can link records back to subjects.

## 21. Sampling Is Not Redaction

Trace sampling reduces telemetry volume retained, but does not ensure sensitive data is protected. Unsampled traces may still appear in local logs or other exporters; sampled traces can still hold verbatim prompts.

Therefore:

1. Redact/allowlist first.
2. Then decide sampling.
3. Enforce retention and access controls in the backend.
4. Check both head-based and tail-based sampling pipelines.
5. Ensure dropped spans do not fall back to debug logs.

Sampling is a cost and performance control, not a substitute for data minimization.

## 22. Collector-Level Redaction as an Extra Layer

OpenTelemetry Collector or log processors can drop sensitive attributes prior to export. For example, policies can delete or transform attributes such as `question`, `prompt`, `completion`, `document.content`, `http.request.header.authorization`, or mask values identified as sensitive.

However, attribute names and schemas can change across instrumentation releases. Inspect actual telemetry emitted by each library and exporter version.

Risk is lowest when collectors never receive raw content. Once raw content reaches a collector, it may already touch buffers, debug logs, or persistent queues. Collector redaction is therefore strictly defense-in-depth.

## 23. Designing a Safe Debug Mode

When production exhibits hard-to-reproduce errors, operations teams may want detailed logs. Define a strictly bounded debug mode:

- Enable only for a targeted service instance or selected request.
- Require an approver and stated reason.
- Enforce an automatic expiration time.
- Use synthetic or redacted data only.
- Never enable global raw prompt/completion capture.
- Never record document contents in traces.
- Audit who enabled it, when, and which settings changed.
- Disable and verify configuration once investigation ends.

If real payload capture is unavoidable under an exception workflow, use isolated storage, encryption, strict ACLs, short expiry, and verified deletion. Never push those payloads into general dashboards or log indexes.

## 24. Testing to Prove Zero Leakage

Checking a single log statement is insufficient. Test the entire telemetry path from application to backend.

### Canary Strings

Create synthetic inputs with easily searchable markers:

~~~text
QUESTION_CANARY_7f3c9a
DOCUMENT_CANARY_2b8e41
FEEDBACK_CANARY_5d0a72
TOKEN_CANARY_DO_NOT_STORE
~~~

Send these markers through questions, documents, prompts, mock completions, and feedback. After the request completes, search for the markers in:

- Application logs.
- Trace spans and span events.
- Metric labels and exemplars.
- HTTP client logs.
- Collector debug output.
- Error reports.
- Queue/dead-letter logs.
- APM backends.

Expected outcome: content markers never appear in standard telemetry, while request IDs, operations, durations, and token counts remain present for diagnostics.

### Testing Observation Configuration

- Confirm prompt/completion/input inclusion properties are disabled.
- Check custom observations do not attach content.
- Check baggage does not carry questions or direct user identities.
- Check provider exceptions do not log bodies.
- Check free-text feedback does not reach loggers.
- Check wire logging is disabled.
- Check collector redaction works when configured.
- Verify unauthorized users cannot search or export sensitive telemetry.

### Regression Testing

Include canary tests in CI pipelines or observability integration environments. Re-run whenever upgrading Spring AI, Micrometer, OpenTelemetry agents, or provider SDKs, as instrumentation attributes and behavior can change.

## 25. Incident Response When Sensitive Data Appears in Telemetry

If questions, documents, or tokens are discovered in logs or traces:

1. Identify the data types, scope, and affected time range.
2. Identify all affected backends, indexes, buckets, collectors, and copies.
3. Restrict access or pause exports if necessary.
4. Determine which users or services accessed or downloaded the data.
5. Delete or quarantine the data per incident procedures and retention policies.
6. Check backups, archives, alerts, dashboards, and tickets that received copies.
7. Rotate credentials if secrets or tokens were exposed.
8. Fix source instrumentation and collector policies.
9. Run canary regressions to confirm no further leakage.
10. Document the incident report and notification decisions per organizational policy.

Do not delete a single log line in a dashboard and consider the incident closed. Track down all replicas and export destinations.

## 26. Practice Exercise: Building Safe Telemetry for RAG

Build a sample Spring AI application with a question input, two synthetic documents, retrieval, generation, and a feedback endpoint. Configure Micrometer Observation and a trace exporter in a test environment.

1. Inventory fields appearing at ingress, embedding, retrieval, prompt assembly, generation, and feedback.
2. Assign a classification level to each field.
3. Define allowlisted events for `rag.retrieve`, `rag.generate`, and `rag.feedback`.
4. Create `SafeRagEvent` containing only request reference, operation, duration, count, version, and outcome.
5. Disable prompt, completion, and embedding input capture using version-appropriate properties.
6. Audit custom observations, baggage, and HTTP client logging.
7. Add an error taxonomy and stop logging raw exception messages.
8. Pseudonymize tenant/principal references with HMAC where analytical grouping is required.
9. Send canary markers through questions, documents, and feedback.
10. Inspect logs, traces, metrics, collectors, and backends.
11. Verify raw markers never appear in standard telemetry.
12. Verify durations, token counts, candidate counts, error codes, and trace correlations remain intact.
13. Trigger an exception embedding a canary in its message and verify the sanitizer strips the content.
14. Test that unauthorized users cannot view traces or export logs.
15. Define retention periods and erasure request procedures.
16. Upgrade instrumentation in a test branch and re-run canary tests.

The exercise succeeds when operations staff can diagnose latency, retries, retrieval counts, and errors by request reference without reading verbatim questions, documents, or feedback.

## 27. Pre-Release Checklist

- [ ] Inventoried data across every RAG stage.
- [ ] Classified questions, documents, prompts, completions, and feedback.
- [ ] Defined an allowlisted telemetry schema.
- [ ] Avoided arbitrary request/response object logging.
- [ ] Excluded raw questions and conversation history.
- [ ] Excluded `Document` text and retrieved context.
- [ ] Excluded prompts, completions, and tool payloads.
- [ ] Excluded free-text feedback from application logs.
- [ ] Disabled Spring AI content capture per your version.
- [ ] Verified custom Micrometer Observations add no sensitive content.
- [ ] Audited OpenTelemetry attributes, events, and baggage.
- [ ] Disabled HTTP wire/body logging.
- [ ] Verified exception messages and stack traces do not leak payloads.
- [ ] Verified secrets, access tokens, cookies, and API keys never appear.
- [ ] Used protected HMAC keys for pseudonymization where required.
- [ ] Ensured metrics never use user/query/document IDs as labels.
- [ ] Configured collector redaction as an extra defense layer.
- [ ] Enforced ACLs, encryption, and retention on telemetry backends.
- [ ] Scoped debug mode with expiration and auditing.
- [ ] Tested canary markers across the full telemetry path.
- [ ] Documented procedures to handle and erase copies if leakage occurs.
- [ ] Re-ran regression tests after instrumentation upgrades.

## 28. References

- Spring AI Reference — Observability: https://docs.spring.io/spring-ai/reference/observability/index.html
- Micrometer Reference — Observation: https://docs.micrometer.io/micrometer/reference/observation.html
- OpenTelemetry Documentation — Handling Sensitive Data: https://opentelemetry.io/docs/security/handling-sensitive-data/
- OpenTelemetry Documentation — Transforming Telemetry: https://opentelemetry.io/docs/collector/transforming-telemetry/
- OWASP Cheat Sheet Series — Logging Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
