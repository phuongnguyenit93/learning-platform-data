# Masking or Redacting Personal Data Before Exporting Telemetry

A question sent to a Spring AI application can contain a name, email, phone number, address, customer ID, or other private information. That content can pass through API ingress, prompt assembly, the RAG retriever, ChatModel, tool callbacks, and the evaluator. If instrumentation records the raw question in a span, or an application logger records an exception with the request body, personal data will be copied to the tracing backend, log platform, collector, dashboards, and backups.

**You must decide what data is allowed to enter telemetry before exporting.** Prioritize not collecting personal content when unnecessary; if there is a valid, approved purpose, keep only a minimized or appropriately transformed form. Redaction at the collector is an additional layer of protection, not a substitute for preventing sensitive data from being recorded at the source.

This lesson belongs to the **Data Protection** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module teaches how to evaluate Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling testing; while also measuring metrics, traces, cost, and latency to detect causes of regressions across prompt, model, and pipeline versions. This lesson focuses on masking, removing, or replacing personal data in logs, metrics, traces, and evaluation telemetry.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify personal data that can appear in prompts, responses, RAG documents, tool arguments, and exceptions.
2. Distinguish direct identifiers, indirect identifiers, and contextually sensitive data.
3. Design data minimization and allowlists before generating telemetry.
4. Distinguish between redaction, masking, tokenization, pseudonymization, and anonymization.
5. Choose the appropriate processing point: application source, instrumentation, collector processor, or backend.
6. Avoid exposing PII through HTTP URLs/headers, span attributes, events, logs, MDC, baggage, and metric labels.
7. Design redaction for free-form content accounting for false positives/false negatives and regex limitations.
8. Verify post-export telemetry using synthetic markers and test fixtures.
9. Preserve investigation capabilities for latency, retrieval, and quality without storing raw conversations or document content.

## 2. Where Can Personal Data Appear?

In an AI application, personal data does not reside only in the request body. It can be copied into prompts, tool arguments, model responses, exception messages, or document metadata.

| Component | Examples | Risk in telemetry |
|---|---|---|
| **HTTP ingress** | Name, email, phone, address, IP, session identifier. | URL, request body, access log, or HTTP span stores raw data. |
| **Conversation history** | Multi-turn conversation content, family/health/financial information. | Prompt capture or debug logging saves the entire history. |
| **Prompt assembly** | System/user prompt, context, and template variables. | Span attributes or SDK wire logs record prompts. |
| **RAG retrieval** | Document chunks, source URI, customer-specific records. | Retrieval spans store text or lookable document IDs. |
| **ChatModel response** | Model repeats an email, name, or transaction ID. | Output capture puts PII into traces. |
| **Tool arguments** | Customer ID, order ID, phone, email, address. | Tool spans/events record raw arguments. |
| **Tool result** | Transaction status, contact info, or profile data. | Response bodies and exceptions contain business data. |
| **Evaluator** | Gold answer, claim evidence, reference documents. | Evaluation traces/logs carry real data to other systems. |
| **Application logs** | Request object, stack trace, validation error. | Logger serializes unintended personal content. |
| **Metrics labels** | User ID, tenant ID, case ID, raw query. | High cardinality and creates an index to look up personal data. |

### 2.1. Direct and Indirect Identifiers

- **Direct identifiers:** email, phone number, government/national ID, full name when attached to an identifying context.
- **Indirect identifiers:** order ID, customer ID, IP address, source document ID, location, precise timestamps, or combinations of attributes that can link to an individual.
- **Contextually sensitive data:** health, financial, personal relationship, account information, precise location, or private conversation content.

A field that is not a person's name can still identify an individual when combined with other data. Therefore, decisions cannot be made based solely on column names.

### 2.2. Free-Form Content Is Harder to Classify Than Structured Fields

A `customerEmail` field can be marked sensitive right in the schema. However, a prompt like "My name is Lan, my number is..., I am at..." can contain multiple types of PII that the application does not know in advance. Redacting free-form content requires combining data minimization, appropriate detectors, and output verification; no single regex guarantees detecting every case.

## 3. Map the Data Flow Before Designing Redaction

```mermaid
flowchart TD
    U["User request"] --> IN["HTTP ingress"]
    IN --> APP["Spring application"]
    APP --> RET["RAG retrieval"]
    RET --> PROMPT["Prompt assembly"]
    PROMPT --> MODEL["ChatModel / provider"]
    MODEL --> TOOL["Tool callback"]
    TOOL --> BACK["Business service"]
    MODEL --> EVAL["Output / quality evaluation"]
    BACK --> EVAL
    APP --> OBS["Logs, metrics, observations"]
    RET --> OBS
    PROMPT --> OBS
    MODEL --> OBS
    TOOL --> OBS
    EVAL --> OBS
    OBS --> COL["Collector processors"]
    COL --> EXP["Exporters"]
    EXP --> STORE["Telemetry backends"]
```

The diagram must be verified against the actual configuration. An agent might create HTTP spans before the application's custom Observation runs; a logger might log requests at ingress; an SDK might log bodies in debug mode. If you only add redaction to one custom span, other paths can still emit PII.

### 3.1. Inventory Each Signal

| Signal | What to inspect |
|---|---|
| **Metrics** | Metric names, label keys/values, exemplars, exemplar-to-trace links. |
| **Traces** | Span names, attributes, events, exception events, resource attributes, baggage. |
| **Logs** | Messages, structured fields, MDC, stack traces, serialized objects. |
| **Evaluation records** | Case references, prompts/responses, gold data, evidence, and source IDs. |
| **HTTP instrumentation** | URL/query, headers, body capture, and exception details. |
| **Collector/exporter** | Processor order, routing, retry queues, debug exporters, and secondary destinations. |

### 3.2. Identify Trust Boundaries

Every time telemetry leaves a process, container, account, or organization, an additional trust boundary may be created. You need to know whether data passes through gateways, shared collectors, SaaS vendors, other regions, archives, or backups. Simply inspecting a span in the IDE is not enough to confirm the data is safe.

## 4. Start with Data Minimization

The best redaction is not putting personal data into telemetry if the operational question does not need it. Before adding an attribute, ask: **what question does this metric/trace need to answer? Is the raw value genuinely needed?**

| Observability need | Avoid recording | Replace with |
|---|---|---|
| Measuring endpoint latency | Full URL with query containing email/session. | HTTP route template and duration. |
| Tracking generation | Raw prompt/response. | Prompt version, model family, finish reason, output length bucket. |
| Tracking retrieval | Chunk text and source URI. | Top-k, result count, retrieval outcome, corpus version. |
| Tracking tools | Arguments containing customer/order data. | Tool name, schema version, technical/business outcome. |
| Investigating errors | Full exception message with request content. | Error category, approved exception class, status code. |
| Evaluating quality | Gold answers and real conversations in spans. | Verdict, criterion, rubric version, and evaluation run reference. |

### 4.1. Do Not Use Raw Text as Metric Labels

Do not set the following values as metric labels:

```text
user.email
user.id
customer.id
order.id
document.id
evaluation.case.id
raw.question
prompt
exception.message
provider.request.id
```

These values can create separate time series per person/request, increase cardinality, and open paths to look up personal data. Use finite value sets such as managed `feature`, `operation`, `outcome`, `criterion`, and `model.family`.

### 4.2. Hashing Does Not Reduce Cardinality

Hashing an email or customer ID into another string does not reduce the number of distinct values. It can still link activities of the same person and can be brute-forced if inputs are predictable. Hashing is not a default anonymization method.

## 5. Distinguishing Redaction, Masking, and Related Techniques

| Technique | How it works | Example with email | Reversibility/linkability |
|---|---|---|---|
| **Redaction** | Completely removes sensitive values or segments. | `[REDACTED_EMAIL]` or drop field. | Cannot be recovered from the redacted copy. |
| **Masking** | Partially obscures a value. | `l***@example.test`. | Still partially exposed; may be identifiable in small sets. |
| **Tokenization** | Replaces with a token; mapping resides in a separate vault/service. | `person_ref_7F2`. | Can be looked up via a protected mapping system. |
| **Pseudonymization** | Replaces an identifier with a substitute code linkable via a separate key/table. | HMAC of canonical email. | Still linkable data; requires protection. |
| **Anonymization** | Reduces/removes linkability so individuals are no longer identifiable in context. | Aggregation into sufficiently large groups, removing rare attributes. | Should not be claimed without a re-identification assessment. |

### 5.1. When Should You Remove Completely?

Redaction or dropping the field is the right choice when data is a password/API key/bearer token; prompt/response content is unnecessary for operational questions; a field can identify an individual with no need for correlation; source document content does not need to leave the RAG system; or exception messages contain request/response snippets.

### 5.2. When Is Masking Useful?

Masking can assist operational UIs when on-call staff need to recognize part of a value for reconciliation, such as the last four characters of a reference code. However, masking only reduces visibility. You must consider identifiability from the remaining portion and metadata combinations. Do not use masking as proof that data is anonymous.

### 5.3. Tokenization and Pseudonymization Require Separate Management

If you need to link an evaluation case to a trace without putting an email/order ID into the trace, you can use a random reference or pseudonymous token. The mapping must be kept in a separate system with access control, auditing, retention, and key management. Telemetry readers should not automatically have permission to resolve tokens.

HMAC can be useful for stable correlation, but the key must live in a KMS/secret manager; key versions and rotation procedures are required. An HMAC value can still be personal data in context because it links records together.

## 6. Where to Redact: Source, Instrumentation, Collector, or Backend?

No single layer covers every leakage path. Place controls as close to the source as possible and add downstream layers of protection.

| Layer | Role | Advantages | Limitations |
|---|---|---|---|
| **Application source** | Do not create attributes/logs with PII; normalize data before Observation. | Prevents data from entering telemetry at the start. | Does not fully control auto-instrumentation/SDK logs. |
| **Instrumentation config** | Disable body/header capture; configure header allowlists. | Blocks automatic capture at client/server. | Property names and capabilities depend on agent/version. |
| **Collector processor** | Delete/transform attributes, filter spans before export. | Centralized protection layer for pipelines passing through the collector. | Does not fix independent application logs; data has already entered the collector queue. |
| **Exporter/backend** | Policies, access control, retention, ingestion filters. | Restricts viewers and record lifecycles. | Data has already been received; does not replace source minimization. |
| **Query/UI** | Mask on display or restrict fields for dashboards. | Limits exposure in a specific view. | Raw data still exists and can be queried/exported elsewhere. |

### 6.1. Prioritize Source-Side Minimization

Applications should emit telemetry using standardized enums, counts, durations, versions, and outcomes. Do not pass raw prompts/tool arguments into an Observation expecting the collector to find PII. If a field is never created, there will be no copy of it in the trace.

### 6.2. Instrumentation Must Be Configured Separately

HTTP agents, SDK debug logging, and framework instrumentation can operate independently of custom code. Disable request/response body capture, block sensitive headers, and inspect URL query parameters. Specific settings must come from the documentation for the exact agent/library version running.

### 6.3. The Collector Is Defense in Depth

A collector can delete attributes by key or transform structured data before export. However, if the same data is written to an application log, sent through another exporter, or stored in a persistent queue, a trace processor does not automatically protect those paths. Inspect all pipelines and exporters.

## 7. Redaction for Structured Data

Structured fields are easier to protect than free-form text. Build a schema allowlist so only approved fields are exported.

### 7.1. Safe Output Schema Example

```json
{
  "service.name": "support-ai",
  "app.feature": "order-support",
  "app.operation": "refund.lookup",
  "app.outcome": "pending",
  "app.pipeline.version": "rag-v3",
  "app.prompt.version": "support-v4",
  "app.retrieval.result_count": 4,
  "app.evaluation.criterion": "tool-consistency",
  "app.evaluation.verdict": "pass"
}
```

This is an illustrative internal schema. It preserves the context needed for analysis without emails, order IDs, prompt text, or source document content. Specific key names should be aligned with internal/OTel conventions if cross-system standardization is desired.

### 7.2. Allowlist First, Denylist Second

An allowlist permits only known fields. A denylist additionally blocks common sensitive keys such as `authorization`, `cookie`, `email`, `phone`, `prompt`, `document.content`. An allowlist reduces risk when a new library adds attributes; a denylist acts as a fallback if an unexpected field appears.

### 7.3. Inspect Both Names and Values

A field named `error.description` or `url.full` can still contain PII. Conversely, PII can appear in generic fields like `message`, `exception.message`, `tool.arguments`, or `db.statement`. Inspect both schemas and actual data, not just key name matching.

## 8. Redacting Free-Form Content: Limitations of Regex

Emails, phone numbers, and certain formatted IDs can be detected by patterns. However, natural language content can contain names, addresses, dates of birth, health information, or non-standardly formatted identifiers.

### 8.1. Regex Is Only a Supporting Detector

Example email pattern:

```java
private static final Pattern EMAIL = Pattern.compile(
    "(?i)\\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}\\b"
);
```

This snippet only illustrates detecting commonly structured emails. It does not cover every valid address, does not identify the email owner, does not detect names/national IDs, and can falsely match strings in text. Do not use a single pattern as a complete DLP solution.

### 8.2. False Positives and False Negatives

- **False positive:** a non-PII string is mistakenly masked, losing useful operational data.
- **False negative:** real PII goes undetected and is still exported.

A good detector must be evaluated on diverse synthetic data, locale-specific formats, languages, punctuation, Unicode, split strings, and encoded data. Detector results should not be treated as absolute.

### 8.3. Multi-Layer Processing for Free-Form Content

1. Do not store raw prompts/responses unless necessary.
2. If analysis is needed, use a PII detector suited to the language and data types.
3. Replace with typed placeholders, e.g., `[EMAIL]`, `[PHONE]`, `[PERSON]`.
4. Do not log the original in parallel into exceptions/logs.
5. Verify output using a test corpus containing synthetic PII.
6. Tag redaction status and detector version if processing quality evaluation is needed.

### 8.4. Do Not Blindly Replace Every Number with a Placeholder

Token counts, HTTP status, latency, top-k, and retry counts are operational signals. Deleting all numeric strings deprives dashboards of essential data. Distinguish well-defined structured fields from free-form text; redact only content that needs protection.

## 9. Java Example: Scoped Text Redaction

The example below illustrates a utility that replaces commonly formatted emails with a placeholder. It is **not a complete PII detector** and should not be used in place of data minimization/allowlists.

```java
import java.util.regex.Pattern;

public final class BasicTextRedactor {

    private static final Pattern EMAIL = Pattern.compile(
        "(?i)\\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}\\b"
    );

    private BasicTextRedactor() {}

    public static String redactCommonEmails(String input) {
        if (input == null || input.isBlank()) {
            return input;
        }
        return EMAIL.matcher(input).replaceAll("[EMAIL]");
    }
}
```

Usage example:

```java
String safeExcerpt =
    BasicTextRedactor.redactCommonEmails(untrustedText);
observation.lowCardinalityKeyValue(
    "app.input.contains_email",
    Boolean.toString(!safeExcerpt.equals(untrustedText))
);
```

In practice, do not put `safeExcerpt` itself into a metric label or span just because the email was replaced; the remaining content could still contain names, addresses, or other sensitive information. If the goal is simply tracking whether an email was detected, recording a boolean/enum is enough. For `contains_email`, consider using a tag with a finite value set and record it only if there is a clear purpose.

### 9.1. Avoid Mutating Original Business Data

Redaction for telemetry copies should create a **separate view**. Do not mutate original prompts or tool arguments if they are still needed for business processing. Do not let a redacted copy accidentally be sent to the model/tool instead of real data; likewise, do not log the raw object after creating the view.

## 10. Java Example: Create Observations Only from Safe Data

An easy-to-control approach is never passing raw user input into telemetry APIs. Use enums and standardized values:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class SafeRequestObservation {

    public enum Feature {
        ORDER_SUPPORT, POLICY_QA
    }

    private final ObservationRegistry registry;

    public SafeRequestObservation(ObservationRegistry registry) {
        this.registry = registry;
    }

    public <T> T observe(
        Feature feature,
        java.util.function.Supplier<T> action
    ) {
        return Observation
            .createNotStarted("app.ai.request", registry)
            .lowCardinalityKeyValue(
                "feature", feature.name().toLowerCase())
            .observe(action);
    }
}
```

This example does not accept emails, customer IDs, or prompts. The exact Observation API may vary by dependency version; use the Micrometer version managed by Spring Boot. Creating a safe Observation does not prevent an HTTP agent from automatically capturing bodies, so instrumentation must be checked separately.

## 11. Handling URLs, Headers, and Exceptions

PII can appear in URL paths/queries, headers, and exception messages.

### 11.1. URLs

Avoid logging full URLs if query parameters contain sessions, emails, tokens, or identifiers. Use route templates such as `/customers/{customerId}/chat` in HTTP server instrumentation if supported by the convention/version. For outbound provider calls, keep only the host/service group and necessary operation; do not keep signed URLs or query strings.

### 11.2. Headers

Do not capture Authorization, Cookie, Set-Cookie, custom API-key headers, or headers containing user identifiers. Allowlist only headers needed for observability that have been reviewed. Capture/ignore configuration depends on the OTel agent, HTTP client instrumentation, and version.

### 11.3. Exception Messages

SDK exceptions can include URLs, request snippets, query values, or user content. Instead of logging `exception.getMessage()` verbatim, record error type/category, status code, and operation. If a stack trace is needed, inspect the cause chain/suppressed exceptions and backend access permissions.

### 11.4. MDC and Baggage

Do not put emails, phone numbers, customer IDs, raw prompts, or source text into MDC/baggage. MDC is automatically attached to logs by loggers; baggage can propagate across outbound requests. Propagate only authenticated and approved correlation metadata.

## 12. Collector Redaction and Transformation

OpenTelemetry Collector can use processors to filter or transform attributes before exporters send telemetry to backends. Processor names, syntax, and capabilities vary by distribution/version.

### 12.1. Illustrative Collector Policy

```yaml
processors:
  attributes/sensitive:
    actions:
      - key: user.email
        action: delete
      - key: enduser.id
        action: delete
      - key: gen_ai.prompt
        action: delete
      - key: gen_ai.completion
        action: delete

service:
  pipelines:
    traces:
      processors: [memory_limiter, attributes/sensitive, batch]
```

This is an **illustrative configuration sample** for the attributes processor; check actual key names, processors available in your Collector distribution, and pipeline order for your deployed version. The example only deletes span attributes with matching keys; it does not automatically redact content inside every field, span events, logs, metric labels, or baggage. Do not copy into production without testing against telemetry fixtures.

### 12.2. Delete or Hash?

If user correlation is not needed, delete the field. If there is an approved correlation requirement, consider pseudonymization/tokenization in the application service with managed keys/mappings. Do not hash by default at the collector because the processor may not have an appropriate key, stable canonicalization, or necessary context.

### 12.3. Handle Both Logs and Traces

A `traces` pipeline processor does not automatically protect the `logs` pipeline. Configure and test each pipeline:

- **Traces:** attributes, events, exception events, resource attributes.
- **Logs:** body, structured attributes, severity text, and exception fields.
- **Metrics:** label keys/values, exemplars, and resource-to-label conversion.

If the collector receives telemetry and writes it to a persistent queue, verify that data is filtered before queue persistence if required by protection policy.

### 12.4. Do Not Treat Processors as the Sole Protection Point

A processor only handles signals passing through its corresponding pipeline. Application log files, SDK wire logs, crash dumps, direct exporters, or another collector may bypass that processor. Inventory all export and storage paths.

## 13. Measuring Redaction Quality

Redaction can discard useful data or let PII slip through. Measure processing quality using controlled test data.

### 13.1. Evaluation Metrics

| Metric | Meaning |
|---|---|
| **Detection recall** | Proportion of PII in the test corpus detected by the detector. |
| **Detection precision** | Proportion of detections that are genuinely PII. |
| **Residual PII rate** | Proportion of output samples still containing known PII. |
| **Over-redaction rate** | Proportion of non-sensitive content mistakenly masked. |
| **Export coverage** | Proportion of telemetry paths tested. |
| **Redaction failure rate** | Rate of processing/parse errors preventing the pipeline from redacting per policy. |

These metrics require reliably labeled test datasets. Do not use sensitive production data as a benchmark without approval and appropriate controls.

### 13.2. Fail Closed or Fail Open?

If a detector/processor fails, the decision on whether to export raw telemetry must be explicitly defined based on risk level. For known sensitive fields, never fall back to exporting raw data. You can drop the event/attribute, route to a protected quarantine, or emit a redaction error signal containing no original content.

Conversely, dropping telemetry can reduce investigation capability. Maintain a dedicated metric such as `telemetry.redaction.failures` with safe labels to know when the pipeline is failing without storing the offending PII.

## 14. Testing That PII Is Not Exported

Testing redaction helpers is not enough. You must verify the final data after instrumentation, collector, and exporter.

### 14.1. Synthetic Markers

Use easy-to-search fake data:

```text
PII_EMAIL_marker.person@example.test
PII_PHONE_0900000000
PII_CUSTOMER_00001234
PII_ADDRESS_123_TEST_STREET
```

Never use real emails, phone numbers, or records as markers.

### 14.2. Test Matrix

| Test | Input PII location | Expected outcome |
|---|---|---|
| **PII01 — HTTP query** | Query parameter with email/session marker. | Export only route template; no raw query. |
| **PII02 — Prompt** | User prompt with email/phone. | Raw prompt does not appear in spans/logs. |
| **PII03 — RAG chunk** | Retrieved text containing customer marker. | Chunk content is not exported. |
| **PII04 — Model output** | Response repeats PII. | Raw completion is not captured. |
| **PII05 — Tool arguments** | Tool receives customer/order identifiers. | Only standardized tool name and outcome. |
| **PII06 — Exception** | Error message contains email/order marker. | Safe error category; marker does not appear. |
| **PII07 — MDC/baggage** | Caller sends metadata containing PII. | Fields are not placed into MDC/baggage. |
| **PII08 — Metrics** | Multiple distinct user IDs. | Does not create metric labels per user/case. |
| **PII09 — Collector** | Span event with sensitive field in fixture. | Processor deletes/transforms per policy before export. |
| **PII10 — Secondary exporter** | Same trace sent to two destinations. | Neither destination receives raw PII. |
| **PII11 — Parse failure** | Malformed payload or detector exception. | Fails closed per policy; does not export raw. |
| **PII12 — Regression** | Upgrading agent/SDK/framework version. | Secret/PII markers remain absent across all signals. |

### 14.3. Inspecting the Entire Export Payload

In an integration test, run a fixture request through the application and collect application log appender output, spans and span events via an in-memory exporter, metric names/labels/exemplars, HTTP client instrumentation output with the exact agent/config, collector output after processors, and every destination exporter in the test environment.

Scan for markers in serialized payloads. Inspect nested attributes, exception causes, and structured log fields as well. Do not search only span names or top-level fields.

## 15. Protecting Evaluation Datasets and Trace Correlation

Quality evaluation requires queries, gold facts, expected outcomes, and evidence. Such data can contain PII and requires a separate store with permissions distinct from operational telemetry.

### 15.1. Separate the Evaluation Store from Metrics

Metrics can store:

```text
criterion = groundedness
verdict = pass
rubric.version = v3
dataset.version = support-regression-v5
```

A controlled evaluation store can store case content, claim evidence, source references, and adjudication notes under a separate policy. Do not put raw case text into metric labels or span attributes.

### 15.2. Correlation References

If you need to link a trace to an evaluation case, use a random opaque reference or a protected mapping. Do not put emails/customer IDs into traces to look up cases. A Trace ID is also not authorization; someone holding the reference may only read the record if the backend authenticates and checks permissions.

### 15.3. Do Not Copy PII via Prompt Version Metadata

Prompt template IDs/versions should be system-managed values. Do not derive template names from user questions or store per-prompt hashes as labels; hashes can still correlate requests and increase cardinality.

## 16. Considerations for Multilingual and Multimodal Redaction

Vietnamese applications may receive unaccented/accented names, spaced phone numbers, abbreviated addresses, multiple date formats, and mixed English content. Multimodal applications may also receive images, audio, or OCR/transcription.

- Do not assume an English detector accurately detects Vietnamese PII.
- Test phone numbers with spaces, area codes, plus signs, dots/dashes, and natural phrasing.
- Person/place names can overlap with common words; detectors need context.
- OCR/transcription can turn PII in images/audio into text at a downstream step.
- Do not log file paths, signed URLs, or raw media payloads.
- If a detector does not support a modality, do not consider that media redacted.

## 17. Common Mistakes

1. **Redacting only at the collector:** application logs or direct exporters can still contain PII.
2. **Deleting only keys named `email`:** PII can sit in `message`, `url`, `exception`, or `tool.arguments`.
3. **Treating regex as complete DLP:** misses names, addresses, natural language content, and multimodal data.
4. **Using masking and calling it anonymization:** the remaining portion can still be identifiable.
5. **Hashing identifiers and assuming they are safe:** hashes still link records and can be dictionary-attacked.
6. **Putting user/case IDs into metric labels:** high cardinality and expands lookup capabilities.
7. **Forgetting span events and exception events:** PII can sit outside span-level attributes.
8. **Forgetting baggage/MDC:** metadata can propagate or be automatically written to logs.
9. **Testing only helpers:** auto-instrumentation can capture data independently.
10. **Not testing secondary exporters:** one backend receives redacted data while another still receives raw data.
11. **Failing open when a detector errors:** raw data can escape precisely when the protection pipeline breaks.
12. **Modifying the original prompt to redact:** alters business behavior or sends incorrect context to the model.

## 18. Practical Exercise

A Spring AI order-lookup support application has the pipeline:

```text
POST /chat
  question: "I am Nguyen Van A, email a@example.test, order ID ORD-991"
  RAG: retrieves refund policy and one order record
  ChatModel: generates response
  Tool: lookupOrder(customerEmail, orderId)
  Evaluator: factual correctness + tool-result consistency
  Telemetry: HTTP spans, model observations, tool spans, application logs
```

A fixture trace currently contains:

```json
{
  "name": "app.ai.request",
  "attributes": {
    "http.route": "/chat",
    "user.email": "a@example.test",
    "app.prompt": "I am Nguyen Van A, email a@example.test, order ID ORD-991",
    "rag.chunk": "Order ORD-991 belongs to customer Nguyen Van A",
    "tool.arguments": "{\"customerEmail\":\"a@example.test\",\"orderId\":\"ORD-991\"}",
    "app.pipeline.version": "rag-v3"
  },
  "events": [
    {
      "name": "exception",
      "attributes": {
        "exception.message": "Lookup failed for a@example.test"
      }
    }
  ]
}
```

### Questions

1. List all locations containing PII or identifiers linkable to a customer.
2. Which fields can be kept as-is; which need to be removed or transformed?
3. Why is `http.route` more useful than a full URL/query?
4. How should tool telemetry be recorded so you still know when a callback fails?
5. Why is hashing the email not the default choice?
6. If the collector deletes `user.email` but does not process span events, what happens?
7. Propose 5 synthetic marker tests.
8. If the PII detector times out, how should the pipeline handle it?
9. How do you link traces to evaluation cases without recording email/order IDs?
10. How do you verify auto-instrumentation after a version upgrade?

### Suggested Answers

**1.** `user.email`, prompt, RAG chunk, tool arguments, and exception message contain email, name, or order ID. `ORD-991` is an identifier linkable to a customer profile.

**2.** Keep `http.route` as a template and `app.pipeline.version`. Remove raw email, prompt, chunk, and tool arguments from telemetry; keep only standardized tool name, outcome, duration, and verdict.

**3.** Route templates retain operation info without carrying query values or specific path IDs. Full URLs can contain sessions, emails, or identifiers.

**4.** Record standardized `tool.name`, `tool.schema.version`, `tool.technical_outcome`, `tool.business_outcome`, and duration; do not record arguments or raw responses.

**5.** Hashing still creates stable linkage, does not reduce cardinality, and emails can be brute-forced via dictionaries. If correlation is needed, use tokens/HMAC with managed keys and separate policy.

**6.** PII remains in the event and is exported if the processor only acts on span attributes. You must test attributes, events, exception events, logs, and all pipelines.

**7.** Markers for email in prompt, email in tool args, identifier in RAG chunk, PII in exception, and URL query/session; inspect the entire export payload.

**8.** Do not fall back to raw export. Drop/quarantine the event or emit only a safe error category per policy; record a redaction failure metric containing no original data.

**9.** Use an opaque evaluation reference or a protected mapping store; the Trace ID acts only as technical correlation and grants no permission to read records.

**10.** Run integration tests with the exact production agent/client/exporter versions and flags; send synthetic PII markers over HTTP, inspect spans/events/logs after export, and test all destination exporters.

## 19. Key Takeaways

Masking or removing personal data before exporting telemetry starts with **data minimization at the source**. Identify PII across ingress, conversation, prompts, RAG, model responses, tool arguments, and exceptions; avoid putting raw content into metrics/traces/logs unnecessarily. For structured data, use allowlists and strip sensitive fields; for free-form text, detectors/regex are only supporting layers—evaluate false positives/false negatives and enforce fail-closed policies. Collector redaction is defense in depth and must cover attributes, events, logs, metrics, and all exporters. Test with synthetic markers on the exact production instrumentation to preserve quality, latency, and cost observability without turning telemetry into a copy of personal data.

### References

- [OpenTelemetry — Handling Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/): handling sensitive data in telemetry.
- [OpenTelemetry — Security](https://opentelemetry.io/docs/security/): security considerations for instrumentation and export.
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/): receivers, processors, exporters, and pipelines.
- [OpenTelemetry Collector Contrib — Attributes Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor): deleting/modifying attributes; check version and distribution.
- [OpenTelemetry Collector Contrib — Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor): transforming telemetry with OTTL.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation API and cardinality conventions.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): metrics and tracing integration by Spring Boot version.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): observations of Spring AI components.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoiding logging sensitive data.
- [OWASP — User Privacy Protection Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/User_Privacy_Protection_Cheat_Sheet.html): user data protection principles.
