# Truncating Large Payloads and Masking Sensitive Values

A Spring AI pipeline handling a single request can produce prompts tens of thousands of characters long, dozens of retrieved chunks, multiple tool arguments, streaming responses, and provider stack traces. If entire objects are logged for debugging convenience, a single event can end up larger than the request metadata actually needed, while simultaneously exposing access tokens, emails, account numbers, conversation contents, or internal documents.

Oversized logs drive up transport, indexing, and storage costs; slow down queries; create noise for on-call operators; and widen the blast radius when sensitive data is accessed improperly. Truncating strings by character count does not solve security either: secrets can sit at the beginning, middle, or inside nested fields.

A sound logging design performs two steps in clear order: **reducing data down to the exact required metadata and masking/removing sensitive values prior to serialization**. For structured data, handle by field and schema. For free-form text, use detectors as a secondary layer and restrict logging at the source. When prompts, responses, or context must be kept for evaluation, store them via a policy-governed evidence service; logs retain only metadata and opaque references.

This lesson belongs to the **SPRING_AI_EVALUATION_OBSERVABILITY** module. It focuses on log size budgets, field allowlists, structured summarization, recursive redaction, masking, pseudonymization, SLF4J/Logback, Java/Jackson, sentinel testing, and incident response. The goal is to keep logs useful enough to monitor Spring AI quality, latency, cost, and errors without storing large payloads or secrets outside authorized boundaries.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why oversized logs increase cost and security risk.
2. Distinguish drop, aggregate, summarize, truncate, sample, and reference.
3. Design size budgets across event, field, string, array, and nesting depth levels.
4. Use allowlists to log only necessary metadata.
5. Identify secrets, credentials, PII, and content inside nested JSON.
6. Apply field-aware redaction before serialization.
7. Distinguish redaction, masking, and pseudonymization.
8. Use regex/content detectors as a secondary defense layer and understand their limits.
9. Produce safe structured logs using SLF4J/Logback.
10. Use Java/Jackson to bound object fields, array items, string length, and event bytes.
11. Log error metadata without dumping exceptions or request bodies.
12. Test redaction, truncation, and secret leakage with JUnit.
13. Build an incident response workflow when logs already contain sensitive data.

## 2. Why Oversized Logs Are a Problem

A single model call can involve:

- Prompts with system/developer/user messages.
- Conversation history and memory.
- Retrieved chunks from multiple documents.
- Tool definitions, arguments, and results.
- Model responses or JSON outputs.
- Provider error bodies and stack traces.
- Multimodal metadata or payload references.

If every stage logs full objects, one request can generate multiple copies of the same content. Log collectors must ingest and index that data; dashboards and search queries must process huge fields; retention and backups consume extra resources.

| Problem | Consequence |
| --- | --- |
| Oversized events | Collector rejects, truncates, or slows down |
| Multiple payload copies | Network, storage, and indexing costs rise |
| Raw prompts/responses | PII, secrets, or internal documents exposed |
| Unbounded nested objects | Events hard to read and size hard to control |
| Repeated stack traces | Log noise and alert fatigue |
| Unstandardized free text | Hard to group, aggregate, and find root cause |
| Unbudgeted log volume | Burst incidents can saturate the logging pipeline |

### 2.1. Logs Must Answer Operational Questions

Before adding a field, ask which decision it supports:

- Which model/provider was called?
- Which prompt version and pipeline version ran?
- How many retrieved/selected chunks were used?
- What was the input/output token usage?
- How long did the stage take?
- Did tool authorization/execution succeed?
- What are the error code and retry disposition?
- Which evidence artifact can be opened under authorization?

If the answer does not help locate, classify, or resolve incidents, that field likely does not belong in operational logs.

### 2.2. Do Not Treat Logs as a Request Archive

Logs are not a request archive, prompt debugger, or evidence store. Keep originals in a store suited to their purpose and access controls. Operational logs should describe activity and point to evidence if policy permits.

## 3. Six Ways to Reduce Data and When to Use Them

| Technique | Action | Example | Note |
| --- | --- | --- | --- |
| Drop | Omit unneeded fields | Do not log raw prompts | Safest option when a field is unneeded |
| Aggregate | Combine into metrics | result count, error count | Do not retain individual items |
| Summarize | Record summary metadata | token count, status, duration | Do not use LLM summaries as default metadata |
| Truncate | Bound size | max 10 stack frames | Only after redaction; mark as truncated |
| Sample | Keep a fraction of events | sample success events | Never sample away audit/security events |
| Reference | Store opaque IDs | evidence.ref | Artifacts need separate ACLs/retention |

### 3.1. Drop

If prompt bodies are not needed in logs, drop the field entirely. Never replace a prompt with a preview snippet; a preview is still content.

### 3.2. Aggregate

Replace chunk lists with result count, selected count, min/max score, top rank, or distribution. Replace repeated error lists with error counts by code/stage. Aggregates must maintain clear semantics: whether numbers apply to an attempt, case, or run.

### 3.3. Summarize with Metadata

Example of a retrieval event:

~~~json
{
  "event.name": "ai.retrieval.completed",
  "run.id": "support-eval-v5",
  "case.id": "POLICY-017",
  "rag.corpus.version": "policy-v3",
  "rag.top_k": 8,
  "rag.result.count": 8,
  "rag.selected.chunk_count": 3,
  "rag.context.truncated": true,
  "rag.context.token_estimate": 2100,
  "duration.ms": 74,
  "outcome": "SUCCESS"
}
~~~

There is no need to embed 8 chunks in the log. If content review is required, use an evidence reference.

### 3.4. Truncate

Truncation bounds field size. Fields must be marked as truncated so readers do not mistake the remainder for the complete value. For prompts/responses, do not truncate for logging by default; there is no reason to keep partial raw content in operational logs.

### 3.5. Sample

Sampling can reduce high-volume success logs. However, errors, security decisions, audit events, release decisions, or events requiring durability must follow dedicated policies. Sampling is not redaction.

### 3.6. Reference

An opaque evidence ID preserves drill-down capability without copying payloads:

~~~json
{
  "content.capture.status": "STORED",
  "evidence.ref": "ev_01JVB8K8M4Y7W8N1",
  "evidence.classification": "CONFIDENTIAL"
}
~~~

Never write signed URLs or bearer tokens into logs.

## 4. Designing Size Budgets

An event requires bounds at multiple levels. Setting only a total event limit without bounding fields/arrays/nesting can force the sanitizer to process massive objects before truncating.

An illustrative budget:

| Level | Sample Limit | Purpose |
| --- | ---: | --- |
| Event JSON | 16 KiB | Bound total record size |
| String metadata | 512 chars | Prevent unbounded text fields |
| Object fields | 40 fields | Block giant maps |
| Array items | 20 items | Block long lists |
| Nesting depth | 5 levels | Block deeply nested objects |
| Error stack frames | 10 frames | Reduce stack noise |
| Message | 160 chars | Keep messages readable |
| Event rate | Per service budget | Control volume over time |

These are illustrative values, not mandatory defaults. Choose budgets based on your log backend, event schema, workload, and cost. Specify byte limits where systems measure physical size; Unicode characters do not equal UTF-8 bytes.

### 4.1. Bound Each Field Before Bounding the Whole Event

An object with 100 fields of 100 KB each should not be serialized whole only to discover the event is too large. Bound object fields, arrays, depth, and string values during sanitization.

### 4.2. Include Markers for Truncated Data

Example:

~~~json
{
  "error.message.safe": "Provider returned a long diagnostic message...[TRUNCATED]",
  "logging.truncated": true,
  "logging.truncation.reason": "FIELD_LENGTH_LIMIT"
}
~~~

Markers inform consumers that the log is incomplete. Never use an empty string to represent truncation, as it becomes indistinguishable from an empty value.

### 4.3. Events Exceeding the Byte Budget

If JSON still exceeds max bytes after allowlisting, redacting, and bounding fields, drop detailed payloads and emit an overflow summary event containing event name, correlation IDs, payload byte count, and reason code. Never fall back to serializing the raw object.

### 4.4. Do Not Cut JSON via Substring

Slicing a JSON string at an arbitrary byte/character boundary can produce invalid JSON or cut off closing quotes/braces. Sanitize the object first, serialize valid JSON next; if it exceeds budget, construct a valid summary JSON event.

## 5. Classifying Sensitive Fields

Sensitive values often appear under many different field names.

| Category | Example Field/Path | Handling |
| --- | --- | --- |
| Credentials | password, clientSecret, apiKey | Redact completely |
| Tokens | accessToken, refreshToken, bearer | Redact completely |
| Headers | Authorization, Cookie, Set-Cookie | Redact completely |
| Personal data | email, phone, address, national ID | Drop/redact/pseudonymize per policy |
| Payment/account | card number, bank account | Redact or tokenize |
| AI content | prompt, messages, completion, responseBody | Do not log by default |
| RAG content | query, chunks, document text | Do not log by default |
| Tool payload | arguments, result body | Do not log by default |
| Internal identifiers | tenant ID, document ID, user ID | Pseudonymize or opaque reference |
| Operational metadata | provider, model, duration, token counts | Log if policy permits |

### 5.1. Field Name Is Not the Only Signal

A secret may sit inside a field named message, detail, error, url, or debug. A field named token might be a token count rather than a credential. Use typed schemas and field path allowlists instead of relying solely on global keyword matching.

### 5.2. Nested JSON

Sensitive values can sit deep inside structures:

~~~json
{
  "request": {
    "headers": {
      "Authorization": "Bearer secret-value"
    },
    "messages": [
      {
        "role": "user",
        "content": "My account number is 12345678"
      }
    ]
  }
}
~~~

Redaction must recursively handle objects and arrays. If the payload is unneeded, it is best to drop the entire request object from the log event.

### 5.3. Free Text and Exceptions

Exception messages can contain URLs, query strings, response bodies, or inputs. Free-text detectors catch common patterns but cannot guarantee finding all secrets/PII. Prefer safe error codes and allowlisted fields.

## 6. Redaction, Masking, and Pseudonymization

These three techniques serve different purposes:

- **Redaction:** removes the value, replacing it with a marker like [REDACTED].
- **Masking:** preserves a portion to recognize format, such as ****4321.
- **Pseudonymization:** replaces the value with a managed, consistent alias, such as user_7F2A.

| Data | Redaction | Masking | Pseudonymization |
| --- | --- | --- | --- |
| Email | [REDACTED] | j***@example.com | user_7F2A |
| Account | [REDACTED] | ****4321 | acct_A91C |
| API key | [REDACTED] | Do not keep prefixes unnecessarily | Do not create homemade aliases |
| Tenant ID | [REDACTED] | Not appropriate | tenant_3C81 |
| Prompt body | Not captured | Previews are still content | Hashing does not make prompts harmless |

### 6.1. Redaction Is the Default Choice for Secrets

Do not retain part of an API key or bearer token merely for convenience. If you need to know which credential was used, log the secret reference/version managed by the secret manager, never the secret value.

### 6.2. Masking Can Still Disclose Information

The last four digits of an account/card may suffice to link a person or transaction. Masking must be approved by purpose and classification. Never assume masked values are anonymous.

### 6.3. Pseudonymization Needs Managed Keys/Mappings

Directly hashing emails is vulnerable to dictionary attacks. If stable linkage is needed, use keyed HMAC or a tokenization service with key rotation, access control, and a separate mapping store. Never log keys or mapping tables.

### 6.4. Do Not Mutate Original Business Data

Sanitizers must produce a copy solely for logging. Never alter the original prompt, response, tool arguments, domain events, or evidence artifacts. Redaction for logs and redaction for evidence are two distinct policies.

## 7. Safe Processing Order

A logging pipeline should execute in this order:

1. Select event type and purpose.
2. Construct the event DTO with allowlisted fields only.
3. Drop content not needed in logs.
4. Redact sensitive fields by schema/path.
5. Run free-text detectors as a secondary layer.
6. Bound strings, arrays, object fields, and nesting depth.
7. Serialize JSON.
8. Check max event bytes.
9. Send to an approved sink.

Never serialize a raw object first and hope a downstream collector strips fields. Collectors may receive the raw copy before downstream redaction occurs.

### 7.1. Why Redact Before Truncating?

If a string is truncated first, a secret may remain in the kept prefix or detectors may lose enough context to recognize it. Redact first, then bound safe values. For content forbidden from logs, drop it entirely rather than redacting and truncating.

### 7.2. Fail Closed

If the sanitizer or policy engine fails, never fall back to raw payloads. You may omit detailed fields/events, emit a safe failure code, or halt the workflow if evidence is mandatory. Behavior must be defined according to event criticality.

## 8. Data Reduction per Spring AI Component

| Component | Large/Sensitive Data | Replacement Metadata |
| --- | --- | --- |
| Prompt assembly | rendered messages, history | template version, role counts, token estimate |
| Retrieval | query, chunks, documents | corpus/index version, top-k, counts, latency |
| Model | request/response body | provider/model, usage, finish reason, duration |
| Tool | arguments/result JSON | tool name/schema, authorization, status, operation ref |
| Evaluator | answer/reference/feedback | metric, verdict, rubric/judge version |
| Error handler | exception body/headers | error code/type, stage, retry disposition |
| Streaming | token chunks | TTFT, chunk count, output tokens, completion status |
| Multimodal | base64/audio/image bytes | media type, byte size, processing status, opaque ref |

### 8.1. Prompt Assembly

Record template version, digest if policy allows, message count, role counts, and token estimate. Do not log previews or the first N characters.

### 8.2. Retrieval

Record retrieved count, selected count, context token estimate, truncation flag, filter/reranker version, and duration. Do not log chunks or query text. If review is needed, log the retrieval evidence reference.

### 8.3. Model Calls

Record provider/model, safe generation parameters, input/output token usage, finish reason, duration, retry count, and outcome. Do not serialize ChatRequest/ChatResponse.

### 8.4. Tool Calling

Record tool name, schema version, validation/authorization results, operation status, duration, and protected idempotency reference. Do not log raw arguments/results.

### 8.5. Evaluator

Record metric name/status/score, judge model/version, rubric version, and evidence refs. Do not log full answers, reference facts, or free-form feedback by default.

### 8.6. Streaming and Multimodal

For streaming, record time to first token, chunk count, and total duration. For images/audio/video, record media type, byte count, processing status, and artifact ref. Do not log base64, transcripts, or raw chunks.

## 9. Examples of Reduced Events

A retrieval event can preserve enough metadata for analysis:

~~~json
{
  "event.name": "ai.retrieval.completed",
  "event.version": 1,
  "run.id": "support-eval-v5",
  "case.id": "POLICY-017",
  "attempt.id": "POLICY-017-attempt-1",
  "rag.corpus.version": "policy-v3",
  "rag.top_k": 8,
  "rag.result.count": 8,
  "rag.selected.chunk_count": 3,
  "rag.context.token_estimate": 2100,
  "rag.context.truncated": true,
  "duration.ms": 74,
  "outcome": "SUCCESS",
  "logging.truncated": false
}
~~~

A model failure event can hold error metadata:

~~~json
{
  "event.name": "ai.model.call.failed",
  "event.version": 1,
  "model.call.id": "model-call-8f31",
  "ai.provider": "example-provider",
  "ai.model": "chat-model-stable",
  "error.code": "AI_PROVIDER_RATE_LIMITED",
  "error.type": "ProviderRateLimitException",
  "retry.disposition": "AFTER_RETRY_AFTER",
  "retry.after.ms": 2000,
  "error.message.safe": "Provider rate limit reached",
  "request.content.status": "NOT_LOGGED",
  "logging.truncated": false
}
~~~

Neither event needs prompts, retrieved chunks, request bodies, or verbatim exception messages.

## 10. Java/Jackson: Recursive Sanitizer for JSON

A generic sanitizer can serve as a secondary defense when accepting JSON-like objects. In production, prefer allowlisted event DTOs. Never pass ChatRequest, ChatResponse, or tool arguments directly into a sanitizer assuming it will catch everything.

The example below demonstrates:

- Redacting known sensitive keys at every level.
- Redacting bearer tokens and emails in free text.
- Bounding string length, object fields, array items, and nesting depth.
- Checking the event JSON byte budget after serialization.
- Returning an overflow summary JSON if the budget is exceeded.

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.fasterxml.jackson.databind.node.TextNode;

import java.nio.charset.StandardCharsets;
import java.util.Iterator;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class SafeJsonLogSanitizer {

    private static final String REDACTED = "[REDACTED]";

    private static final Set<String> SENSITIVE_KEYS = Set.of(
            "authorization",
            "proxyauthorization",
            "cookie",
            "setcookie",
            "password",
            "passwd",
            "secret",
            "clientsecret",
            "apikey",
            "accesskey",
            "accesstoken",
            "refreshtoken",
            "privatekey",
            "credential",
            "credentials",
            "email",
            "phone",
            "phonenumber",
            "nationalid",
            "taxnumber",
            "bankaccount",
            "cardnumber",
            "dateofbirth",
            "address",
            "prompt",
            "systemprompt",
            "userprompt",
            "rawprompt",
            "rawcompletion",
            "completion",
            "response",
            "responsebody",
            "requestbody",
            "messages",
            "context",
            "query",
            "question",
            "answer",
            "transcript",
            "documenttext",
            "chunktext",
            "retrievedchunks",
            "toolarguments",
            "arguments",
            "toolresult",
            "rawresponse",
            "rawrequest",
            "content"
    );

    private static final Pattern BEARER = Pattern.compile(
            "(?i)\\bBearer\\s+[A-Za-z0-9._~+/=-]+");

    private static final Pattern EMAIL = Pattern.compile(
            "(?i)\\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}\\b");

    private final ObjectMapper mapper;
    private final int maxStringChars;
    private final int maxObjectFields;
    private final int maxArrayItems;
    private final int maxDepth;
    private final int maxEventBytes;

    public SafeJsonLogSanitizer(
            ObjectMapper mapper,
            int maxStringChars,
            int maxObjectFields,
            int maxArrayItems,
            int maxDepth,
            int maxEventBytes) {

        this.mapper = mapper;
        this.maxStringChars = maxStringChars;
        this.maxObjectFields = maxObjectFields;
        this.maxArrayItems = maxArrayItems;
        this.maxDepth = maxDepth;
        this.maxEventBytes = maxEventBytes;

        if (maxStringChars < 1 || maxObjectFields < 1
                || maxArrayItems < 1 || maxDepth < 1
                || maxEventBytes < 256) {
            throw new IllegalArgumentException("Invalid logging size budget");
        }
    }

    public String sanitizeJson(Object allowlistedEvent)
            throws JsonProcessingException {

        JsonNode input = mapper.valueToTree(allowlistedEvent);
        JsonNode safe = sanitizeNode(input, 0);
        byte[] bytes = mapper.writeValueAsBytes(safe);

        if (bytes.length <= maxEventBytes) {
            return new String(bytes, StandardCharsets.UTF_8);
        }

        ObjectNode overflow = mapper.createObjectNode();
        overflow.put("event.name", "logging.payload.omitted");
        overflow.put("logging.truncated", true);
        overflow.put("logging.truncation.reason", "EVENT_BYTE_LIMIT");
        overflow.put("logging.max_bytes", maxEventBytes);
        overflow.put("logging.sanitized_bytes", bytes.length);

        return mapper.writeValueAsString(overflow);
    }

    private JsonNode sanitizeNode(JsonNode node, int depth) {
        if (node == null || node.isNull()) {
            return node;
        }

        if (depth > maxDepth) {
            return TextNode.valueOf("[TRUNCATED_DEPTH]");
        }

        if (node.isObject()) {
            ObjectNode safe = mapper.createObjectNode();
            Iterator<Map.Entry<String, JsonNode>> fields = node.fields();
            int count = 0;

            while (fields.hasNext()) {
                Map.Entry<String, JsonNode> field = fields.next();

                if (count >= maxObjectFields) {
                    safe.put("_logging_truncated_fields", true);
                    break;
                }
                count++;

                String name = field.getKey();
                if (isSensitiveKey(name)) {
                    safe.put(name, REDACTED);
                } else {
                    safe.set(name, sanitizeNode(field.getValue(), depth + 1));
                }
            }
            return safe;
        }

        if (node.isArray()) {
            ArrayNode safe = mapper.createArrayNode();
            int limit = Math.min(node.size(), maxArrayItems);

            for (int i = 0; i < limit; i++) {
                safe.add(sanitizeNode(node.get(i), depth + 1));
            }

            if (node.size() > limit) {
                ObjectNode marker = mapper.createObjectNode();
                marker.put("_logging_truncated_items", true);
                safe.add(marker);
            }
            return safe;
        }

        if (node.isTextual()) {
            String redacted = redactFreeText(node.textValue());
            return TextNode.valueOf(bound(redacted));
        }

        return node.deepCopy();
    }

    private boolean isSensitiveKey(String key) {
        String normalized = key
                .replaceAll("[^A-Za-z0-9]", "")
                .toLowerCase(Locale.ROOT);

        return SENSITIVE_KEYS.contains(normalized)
                || normalized.endsWith("apikey")
                || normalized.endsWith("accesstoken")
                || normalized.endsWith("refreshtoken")
                || normalized.endsWith("password");
    }

    private String redactFreeText(String value) {
        String withoutBearer = BEARER.matcher(value)
                .replaceAll("Bearer [REDACTED]");
        return EMAIL.matcher(withoutBearer)
                .replaceAll("[REDACTED_EMAIL]");
    }

    private String bound(String value) {
        if (value.length() <= maxStringChars) {
            return value;
        }

        return value.substring(0, maxStringChars) + "...[TRUNCATED]";
    }
}
~~~

This is an educational example that must be reviewed and hardened before production. It handles several common keys/patterns; it does not detect all PII, secrets, or free-form content. Key normalization should also be checked against actual schemas. Allowlisted event DTOs remain the primary line of defense.

### 10.1. Sanitizer Invocation Order

Pass only selected event metadata into the sanitizer. Never pass raw prompts/responses hoping a sensitive-key list catches every variant. Content fields should be dropped before creating the DTO.

### 10.2. Event Byte Limit Is the Final Guard

The example returns an overflow summary when sanitized JSON exceeds max bytes. The summary preserves the event marker and limit without keeping the large payload. In a real system, include allowlisted correlation IDs in the overflow event so the attempt can still be found.

### 10.3. String Truncation and Unicode

The example uses substring on UTF-16 code units, which can split a surrogate pair in rare cases. A production implementation should truncate by Unicode code points or UTF-8 byte budget while preserving valid JSON.

### 10.4. Sensitive Key Policy Must Expand by Domain

The keys in the example do not cover every domain field like nationalId, taxNumber, bankAccount, phoneNumber, or customerAddress. Extend them based on your organization's data inventory. Never add a new field to an allowlist without reviewing its classification.

## 11. Java: Logging Metadata Instead of Large Objects

Example logging retrieval metadata using the SLF4J 2.x fluent API:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class RetrievalEventLogger {

    private static final Logger log =
            LoggerFactory.getLogger(RetrievalEventLogger.class);

    public void completed(
            String runId,
            String caseId,
            String attemptId,
            String corpusVersion,
            int topK,
            int resultCount,
            int selectedCount,
            long contextTokenEstimate,
            boolean contextTruncated,
            long durationMs) {

        log.atInfo()
                .addKeyValue("event.name", "ai.retrieval.completed")
                .addKeyValue("event.version", 1)
                .addKeyValue("run.id", runId)
                .addKeyValue("case.id", caseId)
                .addKeyValue("attempt.id", attemptId)
                .addKeyValue("rag.corpus.version", corpusVersion)
                .addKeyValue("rag.top_k", topK)
                .addKeyValue("rag.result.count", resultCount)
                .addKeyValue("rag.selected.chunk_count", selectedCount)
                .addKeyValue("rag.context.token_estimate",
                        contextTokenEstimate)
                .addKeyValue("rag.context.truncated", contextTruncated)
                .addKeyValue("duration.ms", durationMs)
                .addKeyValue("outcome", "SUCCESS")
                .log("AI retrieval completed");
    }
}
~~~

The logger accepts only primitive/bounded metadata values. Never pass List<Document>, query text, or chunk content.

### 11.1. Do Not Log collection.toString()

Avoid:

~~~java
log.debug("Retrieved documents: {}", documents);
log.debug("Tool arguments: {}", arguments);
log.debug("Model response: {}", response);
~~~

These objects can contain large or sensitive content. Extract counts, statuses, schema versions, durations, and opaque refs.

### 11.2. Short Messages, Structured Fields

Messages help humans scan logs; structured fields form the query contract. Do not put dynamic data into the message if dedicated fields already exist.

## 12. Truncating Exceptions and Stack Traces

Exceptions can hold raw response bodies, request URLs, headers, or prompt fragments. Do not log verbatim exception messages at every boundary.

An operational error event typically needs:

- stable error.code.
- exception.type.
- stage/provider/model.
- HTTP status or SDK code if safe.
- retry disposition.
- attempt number and budget.
- trace ID/span ID.
- sanitized safe message.

### 12.1. Bounded Stack Traces

If stack traces are needed for debugging, consider logging at most N frames to an internal, access-controlled sink. Do not repeat stack traces at every layer; only the boundary deciding retry/fail should emit the primary error event.

### 12.2. Do Not Serialize Exception Objects

Avoid converting exceptions to JSON via generic serializers. Getters or toString() can dump messages/causes/response bodies into output. Build a safe error DTO from vetted fields.

### 12.3. Error Messages Do Not Replace Error Codes

Messages can be long, contain dynamic data, and change across SDK versions. Use error code/category/retry disposition for querying and alerting; the message is just a brief description.

## 13. Logback and Structured Output

Logback pattern encoders and JSON encoders behave differently. For structured logs, use a supported, tested JSON encoder so fields are emitted as properly typed JSON fields.

Illustrative configuration using Logstash Logback Encoder:

~~~xml
<configuration>
    <appender name="JSON_CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder class="net.logstash.logback.encoder.LogstashEncoder"/>
    </appender>

    <logger name="com.example.ai" level="INFO"/>

    <root level="INFO">
        <appender-ref ref="JSON_CONSOLE"/>
    </root>
</configuration>
~~~

Add the encoder dependency per your project's dependency management. JSON encoding does not perform redaction automatically; event DTOs and sanitizers must do that before logging.

### 13.1. Verify Data Types

Verify that durations/token counts are JSON numbers, booleans remain booleans, event name is a separate field, and null/unknown have clear semantics. Never concatenate everything into strings for readability.

### 13.2. Check Duplicate Appenders

Child loggers can propagate events to root. Check additivity and appender routing to avoid duplicate records or sending events to inappropriate sinks.

### 13.3. Collector Limits

Every collector/backend has its own record size and field size limits. Verify actual limits; the application max event bytes should sit below the backend's rejection threshold to leave headroom for metadata added by encoders.

## 14. Sampling, Rate Limiting, and Aggregation

Bounding event size does not control event rate. A retry storm can generate millions of small events.

### 14.1. Sampling Success Events

Model-call success metadata can be sampled under very high traffic, provided metric counters/histograms still record every event. Log sampling must never skew evaluation report denominators.

### 14.2. Keep Errors and Audits per Policy

Do not sample away security denials, config changes, release decisions, or audit events when policy requires complete capture. Repeated details may be rate-limited while still recording counters/summaries and first/recovery events.

### 14.3. Aggregate Repeated Errors

For example, instead of printing the same stack trace 10,000 times, log a windowed summary:

~~~json
{
  "event.name": "ai.error.aggregate",
  "error.code": "AI_PROVIDER_RATE_LIMITED",
  "ai.provider": "example-provider",
  "window.seconds": 60,
  "occurrence.count": 10000,
  "affected.attempt.count": 7300,
  "first_seen": "2026-05-18T10:00:00Z",
  "last_seen": "2026-05-18T10:01:00Z",
  "retry.exhausted.count": 120
}
~~~

Do not merge distinct error codes or distinct environment/tenant scopes if doing so obscures investigation.

### 14.4. Do Not Use Log Sampling to Mitigate Sensitive Data

If an event contains a secret, 99% sampling does not solve the problem. Remove/redact secrets at the source before applying sampling.

## 15. Truncation, Aggregation, and Evidence Need Clear Semantics

Consumers need to know whether an event is complete or reduced.

Useful markers:

| Field | Example | Meaning |
| --- | --- | --- |
| logging.truncated | true | A field/item was truncated |
| logging.truncation.reason | FIELD_LENGTH_LIMIT | Truncation reason |
| logging.original_item_count | 250 | Original item count if safe |
| logging.logged_item_count | 20 | Retained item count |
| content.capture.status | NOT_CAPTURED | Content was not stored |
| evidence.status | AVAILABLE | Evidence available per permissions |
| evidence.status | EXPIRED | Artifact has expired |
| redaction.profile | pii-v3 | Applied profile |

Do not log original content length if length itself is sensitive in a specific workload. Select metadata according to data classification.

### 15.1. Do Not Infer from Missing Fields

An absent field could mean not applicable, not provided, redacted, or dropped due to size budget. If consumers need to distinguish these cases, record an explicit status enum.

### 15.2. Evidence Status Is Not a Verdict

STORED/REDACTED/NOT_CAPTURED describe capture status. PASS/FAIL/NOT_EVALUATED describe quality. Never mix the two categories.

### 15.3. Digest After Redaction

When storing redacted artifacts, compute digests over the redacted bytes and corresponding canonicalization version. If reconciliation against the raw source is needed, manage raw digests in a secure manifest per policy; do not place raw digests into broad logs.

## 16. Testing Redaction and Size Budgets

Unit tests should cover:

- Sensitive keys in root and nested objects.
- Sensitive fields inside arrays.
- Bearer tokens and emails in free text.
- Long strings truncated with markers.
- Object fields/array items exceeding limits.
- Nesting depth exceeding limits.
- Events exceeding byte budget returning a valid overflow summary.
- Sanitizer not mutating the input object.
- JSON output remaining parseable.
- Unknown usage not being converted to zero.

### 16.1. Sentinel Tests

Use unique fake values, never real secrets:

~~~text
RAW_API_KEY_SENTINEL_7A91
RAW_PROMPT_SENTINEL_8C42
PERSONAL_EMAIL_SENTINEL@example.test
RAW_TOOL_RESULT_SENTINEL_3D10
~~~

Serialize events after sanitization and assert no sentinels appear. Run integration tests through the logger backend and a collector test sink; unit testing the sanitizer alone does not prove the entire pipeline is safe.

### 16.2. False Positives and False Negatives

An email detector may mask a non-email string; a token detector may miss a new format. Track metrics on sanitizer failures/overflows, review synthetic samples, and update policies. Never claim regex provides complete protection.

### 16.3. Property-Based/Fuzz Testing

Generate deeply nested inputs, varied key casings, Unicode, newlines, control characters, and huge payloads. The goal is to confirm the sanitizer never crashes, never produces invalid JSON, and always respects size limits. Never put real data into a fuzz corpus.

## 17. JUnit: Testing the Sanitizer

Example test with Jackson and JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class SafeJsonLogSanitizerTest {

    private final ObjectMapper mapper = new ObjectMapper();

    private final SafeJsonLogSanitizer sanitizer =
            new SafeJsonLogSanitizer(
                    mapper,
                    32,
                    10,
                    3,
                    3,
                    2048);

    @Test
    void redactsSensitiveNestedKeys() throws Exception {
        var input = mapper.readTree("""
                {
                  "event.name": "ai.tool.call.completed",
                  "request": {
                    "headers": {
                      "Authorization": "Bearer RAW_API_KEY_SENTINEL_7A91"
                    },
                    "provider_api_key": "RAW_API_KEY_SENTINEL_7A91",
                    "messages": [
                      {"role": "user", "content": "RAW_PROMPT_SENTINEL_8C42"}
                    ]
                  }
                }
                """);

        String json = sanitizer.sanitizeJson(input);
        JsonNode output = mapper.readTree(json);

        assertEquals("[REDACTED]",
                output.at("/request/headers/Authorization").asText());
        assertEquals("[REDACTED]",
                output.at("/request/provider_api_key").asText());
        assertFalse(json.contains("RAW_API_KEY_SENTINEL_7A91"));
        assertFalse(json.contains("RAW_PROMPT_SENTINEL_8C42"));
    }

    @Test
    void redactsBearerAndEmailInsideFreeText() throws Exception {
        var textSanitizer = new SafeJsonLogSanitizer(
                mapper, 128, 10, 3, 3, 2048);
        var input = mapper.createObjectNode()
                .put("error.message.safe",
                        "Bearer RAW_API_KEY_SENTINEL_7A91 contact user@example.test");

        String json = textSanitizer.sanitizeJson(input);

        assertFalse(json.contains("RAW_API_KEY_SENTINEL_7A91"));
        assertFalse(json.contains("user@example.test"));
        assertTrue(json.contains("[REDACTED_EMAIL]"));
    }

    @Test
    void boundsLongStringsAndArrays() throws Exception {
        var input = mapper.createObjectNode();
        input.put("message", "x".repeat(200));

        var values = mapper.createArrayNode();
        values.add("one");
        values.add("two");
        values.add("three");
        values.add("four");
        input.set("values", values);

        JsonNode output = mapper.readTree(sanitizer.sanitizeJson(input));

        assertTrue(output.get("message").asText().contains("[TRUNCATED]"));
        assertTrue(output.get("values").size() <= 4);
        assertTrue(output.get("values").get(3)
                .has("_logging_truncated_items"));
    }

    @Test
    void largeEventBecomesSmallValidOverflowSummary() throws Exception {
        var tinyBudgetSanitizer = new SafeJsonLogSanitizer(
                mapper, 1000, 10, 3, 3, 256);
        var input = mapper.createObjectNode()
                .put("message", "x".repeat(500));

        String json = tinyBudgetSanitizer.sanitizeJson(input);
        JsonNode output = mapper.readTree(json);

        assertEquals("logging.payload.omitted",
                output.get("event.name").asText());
        assertEquals("EVENT_BYTE_LIMIT",
                output.get("logging.truncation.reason").asText());
        assertTrue(json.getBytes(java.nio.charset.StandardCharsets.UTF_8)
                .length < 256);
    }
}
~~~

The test uses Java text blocks, requiring Java 15+; the example also assumes Jackson databind and JUnit 5 are present in the project. This is an educational test and should be adapted to your Jackson/JDK versions.

### 17.1. Additional Tests Worth Having

- Key names with varied casing or separators: api_key, apiKey, API-KEY.
- Deeply nested arrays and objects.
- Unicode surrogate boundaries during truncation.
- Null/unknown fields.
- Events with many metadata fields and correlation IDs.
- Input objects remaining unmutated after sanitization.
- Redactor failures failing closed.
- Structured encoders not injecting raw exception messages.

## 18. Controlling Log Size in a Spring AI Pipeline

A practical policy may apply different limits by event type:

| Event | Suggested Size Policy |
| --- | --- |
| Model call completed | Metadata only, small event limit |
| Retrieval completed | Counts, top-k, duration; no chunks |
| Tool call completed | Tool/schema/status; no arguments/results |
| Evaluation completed | Verdict/rubric/evidence refs; no answer |
| Error event | Safe error code/type/message bounded |
| Run summary | Aggregate counts and report ref |
| Content capture event | Artifact metadata only; raw content in evidence store |

### 18.1. Run Summaries Instead of Thousands of Case Events

A run can contain many cases. Keep case-level events when needed for audit/traceability per policy; supplement with aggregate run summaries so dashboards do not have to read all case logs. Do not stuff massive lists of case IDs into a single event.

### 18.2. Trace Events and Span Attributes

Do not place raw prompts/responses into span attributes. Limit attribute/event counts per tracing backend rules. Trace IDs and span IDs handle correlation; content belongs in the evidence store.

### 18.3. Metrics for the Log Pipeline

Monitor:

- log event count.
- dropped/sampled event count.
- oversized event count.
- sanitizer failure count.
- redaction count by rule/category.
- collector rejections/backpressure.
- average/p95 event bytes.
- bytes exported per service/environment.

Never use raw secret values as metric labels. Use bounded reason codes.

## 19. Handling Sanitizer Failures and Overflows

The sanitizer is part of the logging pipeline and can itself fail.

### 19.1. Sanitizer Exceptions

If the sanitizer throws, never call the logger with the original object. Emit a minimal fallback event containing event type, allowlisted correlation IDs, and a sanitizer error code. If the event is audit-critical, use a durable audit mechanism instead of swallowing the error.

### 19.2. Oversized Events

If an event exceeds the budget after sanitization, log an overflow summary and metric. If the event is essential for business workflows, persist the business event under a separate schema/broker policy; do not cram full payloads into operational logs.

### 19.3. Collector Unavailable

Application logging is typically best-effort; do not let a collector outage break normal requests. However, audit-critical events or evaluation evidence requiring durability must use appropriate stores/outboxes. Keep the two data paths distinct.

### 19.4. Redaction Policy Load Failure

Fail closed on content. Never fall back to an old policy or a permissive default unless explicitly defined. Emit a policy failure code and halt content capture; business execution may continue or stop depending on evidence requirements.

## 20. Responding When Logs Already Contain Secrets or PII

If raw data is discovered in logs:

1. Identify the logger/component and source event.
2. Disable or fix the content-emitting source in the application/SDK/HTTP client.
3. Restrict access to affected indexes, exports, and dashboards.
4. Determine timeframe, environment, tenant, and data types exposed.
5. Inspect collectors, search indexes, archives, backups, and downstream sinks.
6. Rotate/revoke credentials if tokens/secrets may have been logged.
7. Apply deletion/retention holds per incident policy.
8. Never paste raw values into tickets or chat to describe the incident.
9. Add sentinel tests and config guards to prevent recurrence.
10. Record a closure event using permitted metadata and references.

Never delete data ad hoc if incident policy requires preserving forensic evidence. Containment, deletion, and legal holds must follow organizational procedures.

## 21. Common Anti-Patterns

**Logging full requests/responses then truncating.** Secrets may remain in the kept portion; the payload has already been serialized and pushed into the pipeline.

**Truncating before redacting.** Detectors may lose context and secrets can leak into the retained portion.

**Using regex alone.** Fails to detect all secrets/PII and produces false positives.

**Masking API keys.** Prefixes/suffixes can still aid recognition or credential abuse.

**Logging prompt previews.** Previews are still raw content.

**Serializing List<Document> or ChatResponse.** Objects can be huge and contain content.

**Bounding individual strings without bounding arrays/depth.** Events can still balloon in size.

**Slicing JSON with substring.** Produces invalid JSON and loses semantics.

**Using LLM summaries as default metadata.** Summaries can still carry sensitive data.

**Sampling to reduce leaks.** Remaining events can still contain secrets.

**Swallowing sanitizer errors and logging raw fallbacks.** Turns protection failures into data leaks.

**Omitting truncation markers.** Readers mistake partial data for complete records.

**Putting high-cardinality IDs in metric labels.** Drives up cost and hurts operations.

**Using operational logs as an evidence archive.** Lacks ACLs, auditing, and retention suited for content.

## 22. Lab: Truncating and Masking Data in a Logging Pipeline

**Scenario:** A Spring AI chatbot uses RAG and the getOrderStatus tool. One case generates a long prompt, 20 retrieved chunks, tool arguments containing an account number, and a provider exception containing a response body. The log backend caps events at 16 KiB.

### Part A — Data Inventory

List fields across prompt, retrieval, model, tool, evaluator, and exceptions. Mark metadata, content, PII, secrets, and fields unneeded in logs.

**Output:** A classification matrix and allowlisted event schemas.

### Part B — Size Budget

Set max event bytes, max string chars, object fields, array items, nesting depth, and stack frames. Define behavior when each limit is exceeded.

**Output:** A logging size budget.

### Part C — Sanitizer

Implement a recursive sanitizer for JSON-like objects. Redact secret keys, bound arrays/strings/depth, detect bearer/email patterns, and emit valid overflow summary JSON.

**Output:** A Java sanitizer and unit tests.

### Part D — Spring AI Event DTOs

Create metadata DTOs for retrieval/model/tool/evaluator. Reject raw ChatRequest, ChatResponse, List<Document>, or tool arguments. Log counts, statuses, durations, and evidence refs.

**Output:** Structured log event examples.

### Part E — Integration Tests

Run sentinel values through SLF4J/Logback, a provider SDK stub, an HTTP mock, and a tracing exporter. Scan outputs to verify sentinels never appear in operational logs. Verify the JSON byte budget.

**Output:** A test report and sample safe events.

### Part F — Incident Drill

Simulate a secret logged inside an exception message. Identify the source, disable logger/SDK wire logging, restrict sink access, rotate the secret, handle retention/deletion, and add a regression test.

**Output:** An incident runbook and containment evidence.

### Acceptance Checklist

- [ ] Event schemas contain only allowlisted metadata.
- [ ] Prompts/responses/context/tool payloads are not logged by default.
- [ ] Size budgets cover events and nested structures.
- [ ] Object fields, array items, and nesting depth are bounded.
- [ ] String truncation includes markers.
- [ ] Redaction runs before truncation.
- [ ] Sensitive keys are handled at every level.
- [ ] Free-text detectors serve only as a secondary layer.
- [ ] Secrets are completely redacted.
- [ ] Pseudonymization uses managed keys/tokenization.
- [ ] Sanitizers do not mutate original business data.
- [ ] JSON output remains valid after sanitization/overflow.
- [ ] Event byte limits are checked after serialization.
- [ ] Overflow summaries contain no raw payloads.
- [ ] Exception messages/cause chains are sanitized.
- [ ] Sampling does not drop audit-critical events.
- [ ] Run summaries use aggregate counts.
- [ ] Evidence refs are opaque with separate ACLs.
- [ ] JUnit tests use fake sentinels, never real secrets.
- [ ] Integration tests verify log backend/SDK/HTTP/tracing.
- [ ] Incident runbook covers containment, rotation, and deletion workflows.

### Self-Check Questions

1. Why do oversized logs create cost and security risks?
2. How does drop differ from truncate?
3. When should you aggregate instead of logging an item list?
4. Why is a prompt preview still content?
5. Why must redaction run before truncation?
6. Why should JSON never be sliced using substring?
7. Which levels must a size budget constrain?
8. Why can metadata also be sensitive?
9. How does redaction differ from masking and pseudonymization?
10. Why is hashing an email directly not secure enough?
11. What false positives/negatives do regex detectors have?
12. How must nested JSON be sanitized?
13. Why are allowlisted event DTOs better than serializing large objects?
14. When a sanitizer fails, why must it never fall back to raw data?
15. How should events exceeding the byte budget be handled?
16. When can sampling distort evaluation denominators?
17. Why do stack traces need bounds and exception message checks?
18. How do you prove logs contain no sentinels?
19. How do evidence references differ from raw payloads?
20. When a secret enters logs, which sinks require containment?

## 23. Summary

Truncating logs and masking sensitive values are related yet distinct responsibilities. Truncation controls volume and size; redaction protects data. Truncation does not replace redaction, sampling does not replace privacy policies, and hashing does not turn content into harmless data.

A safe pipeline starts with allowlisted event DTOs, drops unnecessary prompt/response/context/tool payloads, redacts sensitive fields by schema, runs secondary detectors on free text, bounds strings/arrays/objects/depth, serializes JSON, and enforces max event bytes. Oversized events need valid overflow summaries; never slice JSON via substring or fall back to raw objects.

With Spring AI, replace chunk lists with counts/rank summaries, replace ChatRequest/ChatResponse with model metadata, replace tool arguments with validation/authorization/status, and replace evaluator content with verdicts/rubrics/evidence refs. Use SLF4J/Logback for structured events; test sentinels through loggers, SDKs, HTTP clients, and tracing exporters. When sanitizers or policies fail, fail closed on content.

Combining size budgets, allowlists, redaction, aggregation, controlled sampling, and evidence references keeps logs useful for investigating quality, latency, token usage, and provider failures without turning operational logs into a store of sensitive payloads.

### References

- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html)
- [Spring Boot — Structured Logging](https://docs.spring.io/spring-boot/reference/features/logging.html#features.logging.structured)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [SLF4J — Manual](https://www.slf4j.org/manual.html)
- [Logback — Configuration](https://logback.qos.ch/manual/configuration.html)
- [Jackson — Databind](https://github.com/FasterXML/jackson-databind)
- [OpenTelemetry — Logs](https://opentelemetry.io/docs/specs/otel/logs/)
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
