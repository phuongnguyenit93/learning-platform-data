# Diagnostics

## Selective Logging and Redacting Sensitive Content

When integrating Spring AI, logs help investigate provider errors, latency, token usage, tool calling, and advisor behavior. However, prompts, conversation histories, RAG documents, tool results, and responses can contain personal information, business data, access tokens, or system secrets. Logging full requests and responses for debugging can inadvertently turn your logging system into an unintended store of sensitive data.

A sound strategy is to log **only events and metadata needed for operations**, while stripping content before it reaches the logger. When inspecting content is necessary to reproduce a defect, use an approved diagnostic process that is narrowly scoped, time-bounded, and scrubbed. Spring AI disables exporting prompts, completions, and many multimodal payloads by default; your application should enforce that same policy consistently across advisors, services, provider SDKs, and logging infrastructure.

~~~mermaid
flowchart TD
    A[ChatClient / ChatModel request] --> B[Application diagnostics]
    B --> C[Classify fields]
    C --> D[Allowlist operational metadata]
    C --> E[Exclude or redact sensitive content]
    D --> F[Structured log event]
    E --> F
    F --> G[Restricted log pipeline]
    G --> H[Retention, access audit and alerting]
    A --> I[Micrometer observations]
    I --> J[Metrics and traces without prompt bodies]
    J --> H
~~~

### 1. Goals of Logging in AI Applications

Not all logs serve the same purpose. Distinguish among three categories:

| Category | Questions to Answer | Appropriate Data |
| --- | --- | --- |
| Operational logs | Did the request succeed? Where was it slow? Which provider was called? | Interaction ID, operation, provider/model, duration, status, token usage, error code |
| Security logs | Who performed what action? Are there signs of anomalous access or abuse? | Pseudonymous user/tenant reference, authorization result, tool/action name, event time, outcome |
| Diagnostic content | Which specific prompt or response triggered the error? | Used only in controlled diagnostic workflows; requires classification, redaction, restricted access, and separate retention |

Operational and security logs usually satisfy most needs without storing prompt or completion bodies. Diagnostic content is an exception because it can contain user data and application secrets.

### 2. Identifying Sensitive Content in the Spring AI Flow

An AI request can carry far more data than just the user's question:

| Source | Example Data | Default Handling |
| --- | --- | --- |
| System/developer prompt | Internal rules, policies, system structure | Do not log content; log prompt version or template ID |
| User message | Name, email, phone number, support request, order details | Do not log raw text; log length and task type |
| Chat history | Prior turns, session context | Do not log content; log only a pseudonymous session reference if truly needed |
| RAG context | Internal document excerpts, customer records, contracts | Do not log excerpts; optionally log document count and source category |
| Tool arguments | Customer IDs, payment info, internal queries | Do not log arguments; log tool name, duration, and outcome |
| Tool results | Records, balances, retrieved data | Do not log raw results; log status or record count |
| Model completion | Answers that may echo data from prompts or documents | Do not log raw text; log output length, finish reason, and validation status |
| Images/PDFs/audio/video | IDs, faces, signatures, voices, call recordings | Do not log bytes, base64, filenames/paths, or transcripts |
| Provider credentials | API keys, bearer tokens, signed URLs | Never log; exclude from logs and exception context |

Do not assume model output is safe simply because the model generated it. A model may repeat emails, account numbers, addresses, or document contents that the application sent in the prompt.

### 3. Prefer Not Collecting Content in the First Place

The strongest safeguard is keeping sensitive data out of logs from the start. Design events around an allowlist:

- Timestamp, service name, and application version.
- Server-generated/controlled interaction ID or trace ID.
- Operation name and task type, such as support-answer or document-summary.
- Provider, model ID, and call/stream mode.
- Execution duration, completion status, and normalized error code.
- Input/output token usage when returned in provider metadata.
- Message count, retrieved document count, tool call count, or content length.
- Validation, guardrail, or authorization outcomes.

Never serialize an entire ChatClientRequest, Prompt, ChatResponse, UserMessage, AssistantMessage, ToolResponseMessage, or business DTO directly into a logger. Calling toString() on large objects can accidentally leak sensitive content into logs.

### 4. Keeping Prompt and Completion Logging Disabled

Spring AI 2.1.0 disables exporting prompt/completion bodies by default because they are often large and may contain private data. You can declare these settings explicitly in configuration so the policy is easy to verify during code reviews:

~~~yaml
spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
        include-error-logging: false
    tools:
      observations:
        include-content: false
    image:
      observations:
        log-prompt: false
    audio:
      speech:
        observations:
          log-text: false
      transcription:
        observations:
          log-transcript: false
~~~

Key properties:

| Property | Default | Controlled Content |
| --- | --- | --- |
| spring.ai.chat.client.observations.log-prompt | false | Prompts at the ChatClient layer |
| spring.ai.chat.client.observations.log-completion | false | Completions at the ChatClient layer |
| spring.ai.chat.observations.log-prompt | false | Prompts at the ChatModel layer |
| spring.ai.chat.observations.log-completion | false | Completions at the ChatModel layer |
| spring.ai.chat.observations.include-error-logging | false | Error content inside chat observations |
| spring.ai.tools.observations.include-content | false | Tool arguments and tool results |
| spring.ai.image.observations.log-prompt | false | Prompt text for image models |
| spring.ai.audio.speech.observations.log-text | false | Text sent to TTS |
| spring.ai.audio.transcription.observations.log-transcript | false | Transcripts returned by STT |

These flags control content inside Spring AI observations. They do not govern every other logger in your application. For example, a custom advisor logging requests/responses, an SDK's HTTP wire logger, or a logger call in a service can still leak data. Audit the entire logging pipeline, not just these properties.

### 5. Distinguishing Observability from Content Logging

Spring AI integrates Micrometer Observation to provide metrics and tracing for ChatClient, advisors, ChatModel, embeddings, images, and vector stores across supported scopes. Most operational questions can be answered with metadata:

- Which model/provider was called?
- Did the request use call or stream?
- How long did the call take?
- How many input/output tokens were used?
- Which advisors ran and how long did they take?
- Which tools were invoked?
- Which error or finish reason did the provider return?

For instance, the gen_ai.client.token.usage metric tracks token consumption; observations can include model name, stream flag, response ID, finish reason, and usage. You do not need raw prompts in traces to measure latency or cost.

### 6. Keep High-Cardinality Data Out of Metric Tags

Micrometer distinguishes low-cardinality and high-cardinality keys:

- Low-cardinality keys have a finite, stable value set and are safe for both metrics and traces—such as operation, provider, model family, or stream=true/false.
- High-cardinality keys can produce huge numbers of distinct values and generally belong only in traces—such as request ID, conversation ID, or full URLs.

Never put emails, phone numbers, user IDs, tenant IDs, session IDs, prompt hashes, or tool payloads into metric tags. They multiply time series, inflate backend cost, and create data exposure risks. Even in traces, include identifiers only when truly needed for investigation and after pseudonymization/minimization.

Spring AI emits high-cardinality attributes such as conversation ID, tool names, response ID, and certain request options. Some attributes can reveal system behavior or user associations. Review conventions and exporters before sending traces to external systems.

### 7. Logging Structured Events Instead of Raw Objects

Define a DTO containing only allowlisted fields:

~~~java
public record AiCallSummary(
    String interactionId,
    String operation,
    String provider,
    String model,
    String outcome,
    long durationMs,
    Integer inputTokens,
    Integer outputTokens,
    String errorCode
) {}
~~~

The logger records only approved fields:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public class AiDiagnosticLogger {

    private static final Logger log =
        LoggerFactory.getLogger(AiDiagnosticLogger.class);

    public void completed(AiCallSummary event) {
        log.info(
            "ai.call.completed interactionId={} operation={} provider={} model={} outcome={} durationMs={} inputTokens={} outputTokens={}",
            event.interactionId(),
            event.operation(),
            event.provider(),
            event.model(),
            event.outcome(),
            event.durationMs(),
            event.inputTokens(),
            event.outputTokens()
        );
    }

    public void failed(
            AiCallSummary event,
            String safeErrorCode,
            Throwable failure) {
        log.warn(
            "ai.call.failed interactionId={} operation={} provider={} model={} errorCode={} exceptionType={}",
            event.interactionId(),
            event.operation(),
            event.provider(),
            event.model(),
            safeErrorCode,
            failure.getClass().getSimpleName()
        );
    }
}
~~~

This DTO has no fields for prompts, completions, tool arguments, authorization headers, or raw exception messages. On failure, log a normalized error code and exception type. Do not automatically pass a Throwable as the trailing logger argument if its message or stack trace might embed request bodies, tokenized URLs, or provider payloads.

If stack traces are needed to investigate technical failures, route them to a restricted diagnostic sink with strict read permissions, redaction controls, and separate retention. Never treat stack traces as a substitute for structured events.

### 8. Using SimpleLoggerAdvisor Selectively

SimpleLoggerAdvisor can log ChatClient requests and responses. It is convenient during development, yet its default configuration can log message contents. Do not attach this advisor with default formatters in production when prompts contain user data.

Spring AI lets you customize how requests and responses are formatted into strings. You can log only message counts and response presence:

~~~java
import org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor;

SimpleLoggerAdvisor safeLoggerAdvisor = SimpleLoggerAdvisor.builder()
    .requestToString(request ->
        "messageCount=" + request.prompt().getInstructions().size())
    .responseToString(response ->
        "responsePresent=" + (response != null))
    .order(0)
    .build();
~~~

This example reads neither message text nor message metadata. If more details are needed, pull strictly from an allowlist such as operation, model, message count, or duration. Never concatenate request.prompt().getUserMessage().getText() or response.getResult().getOutput().getText() into production logs.

SimpleLoggerAdvisor may execute multiple times depending on its position in the advisor chain, especially during tool-calling loops. Choose its order intentionally and verify how many events are emitted. When you only need metrics and tracing, prefer Spring AI's built-in observability over a content-logging advisor.

### 9. Redact by Field, Not Only by Regex

Redaction should be driven by data classification and schema:

1. Identify which fields are permitted to be logged.
2. Drop every field outside the allowlist.
3. For fields that must be partially retained, apply masking or pseudonymization.
4. Sanitize control characters before writing.
5. Test that raw values never appear in logs.

For example, if an event must reference a user, use an HMAC-generated pseudonymous identifier rather than a raw email or user ID. Unkeyed hashes of emails or phone numbers can be reversed with dictionary attacks due to their constrained input space.

~~~java
import java.nio.charset.StandardCharsets;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.util.HexFormat;

public final class PseudonymousId {

    private PseudonymousId() {}

    public static String hmacSha256(String value, byte[] secret) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            byte[] digest = mac.doFinal(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        }
        catch (Exception exception) {
            throw new IllegalStateException("Unable to generate reference ID.", exception);
        }
    }
}
~~~

The HMAC secret must live in a secret manager, never in logs or source repositories. Use key rotation and versioning if events need correlation across a window of time. Pseudonymous IDs remain linkable data; retain them only when operationally required.

### 10. Sanitizing Strings and Preventing Log Injection

If an approved text value must be logged, strip or encode CR, LF, and control characters so input data cannot forge additional log lines. Structured logging and JSON encoders escape values, yet field validation and length bounds remain necessary.

A simple helper for approved log strings:

~~~java
public final class LogTextSanitizer {

    private LogTextSanitizer() {}

    public static String singleLine(String value, int maxLength) {
        if (value == null) {
            return null;
        }

        String sanitized = value
            .replace('\r', ' ')
            .replace('\n', ' ')
            .replace('\u0000', ' ');

        if (sanitized.length() > maxLength) {
            return sanitized.substring(0, maxLength) + "[TRUNCATED]";
        }
        return sanitized;
    }
}
~~~

This sanitizer only mitigates basic log injection and bounds length. It does not detect PII, tokens, or secrets. Never use it to treat a raw prompt as safe and log it in full.

### 11. Regex Redaction Is Only a Secondary Defense

Regex can catch common patterns like bearer tokens or email addresses, yet it cannot identify all sensitive data. Person names, street addresses, case numbers, medical text, and business secrets lack uniform formats. When logging approved partial text is unavoidable, apply an additional filter:

~~~java
import java.util.regex.Pattern;

public final class SensitiveTextRedactor {

    private static final Pattern BEARER = Pattern.compile(
        "(?i)(authorization\\s*[:=]\\s*bearer\\s+)[^\\s,;]+");
    private static final Pattern API_KEY = Pattern.compile(
        "(?i)(api[_-]?key\\s*[:=]\\s*)[^\\s,;]+");
    private static final Pattern EMAIL = Pattern.compile(
        "(?i)[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}");

    private SensitiveTextRedactor() {}

    public static String redact(String value) {
        if (value == null) {
            return null;
        }

        String result = BEARER.matcher(value)
            .replaceAll("$1[REDACTED]");
        result = API_KEY.matcher(result)
            .replaceAll("$1[REDACTED]");
        result = EMAIL.matcher(result)
            .replaceAll("[EMAIL]");

        return LogTextSanitizer.singleLine(result, 500);
    }
}
~~~

This example only matches a few structured patterns. It can miss differently formatted tokens, spaced-out data, or sensitive information inside images/transcripts. Apply field allowlists first and regex redaction second; never reverse that order.

### 12. Never Log Exception Messages or HTTP Bodies Blindly

Error messages from providers, SDKs, HTTP clients, or tools may contain:

- URLs with query parameters or signed tokens.
- Authentication headers.
- Request/response bodies.
- Filenames, internal paths, or storage keys.
- Prompt excerpts or echoed provider data.

When catching errors, map them to application-controlled error codes. Log the exception type and operation, adding only sanitized context. Avoid logging verbatim exception messages, request headers, response bodies, or objects containing prompts.

| Failure | Fields to Log | Fields to Strip |
| --- | --- | --- |
| Provider authentication | Provider, error code, status, interaction ID | API key, Authorization header, raw URL |
| Rate limit | Provider, model, status, validated retry-after | Request body and user prompt |
| Timeout | Duration, timeout stage, provider/model | Request/response body |
| Output validation | Schema name/version, validation category | Raw completion if it contains data |
| Tool failure | Tool name, duration, outcome, error code | Tool arguments/results |
| Authorization failure | Pseudonymous actor reference, resource type, decision | Token, raw document content |

### 13. Logging Streaming Without Recording Every Chunk

For streaming, do not log the text of every chunk by default. A stream can carry the entire response and produce huge log volume. Instead, record:

- Interaction ID and stream ID.
- Start and end timestamps.
- Provider/model and operation.
- Time to first chunk and total duration.
- Chunk count or total bytes sent.
- Finish reason and completed/failed/cancelled status.
- Usage metadata if provided by the provider.

If a stream is canceled, log the cancellation status and elapsed duration. Never log chunk text, raw SSE payloads, or partial transcripts. When content debugging is truly necessary, follow an approved diagnostic process with a strict request cap.

### 14. Logging Tool Calling and RAG

Tool arguments and tool results can contain data from databases, CRMs, payment systems, or internal APIs. Spring AI disables exporting tool content in observations by default; keep the include-content flag set to false.

Safe details to log:

- Allowlisted tool name.
- Tool invocation count and execution duration.
- Success/failure outcome.
- Validation type or authorization decision.
- Count of retrieved RAG documents and source category.
- Retrieval duration and vector store status.

Never log raw tool arguments, tool results, RAG excerpts, or metadata filters that could reveal tenant/user identities. For actions with side effects, emit a dedicated audit event capturing actor reference, action, resource type, authorization result, and outcome—never copy the full payload into the audit log.

### 15. Logging for Images, Audio, Video, and Documents

Media files can carry sensitive content even when filenames look harmless. Log only approved technical metadata:

| Type | Metadata Safe to Log | Never Log |
| --- | --- | --- |
| Image | Verified MIME type, byte size, dimensions, processing duration | Image bytes, base64, EXIF, faces, original filename |
| PDF | Page count, MIME type, byte size, parser status | Page text, attachments, storage path |
| Audio | Duration, codec, sample rate, processing status | Audio bytes, transcript, voice data, or filename |
| Video | Duration, resolution, sampled frame count | Frame images, audio tracks, raw URL |
| TTS | Model, permitted voice ID, duration, byte count | Spoken text or audio bytes |

Transcripts are typically personal data. Do not enable transcription transcript logging merely to debug a pipeline. When verifying STT quality, use non-sensitive test audio datasets and store results in an isolated test environment.

### 16. Correlation ID and Trace Context

Correlation IDs tie together logs across the controller, application service, advisors, ChatModel, and tool calls. Prefer trace/span IDs managed by Micrometer Tracing; if a separate interaction ID is needed, generate it on the server or validate its format before accepting one from a client.

Never use emails, phone numbers, raw session IDs, or unkeyed prompt hashes as correlation IDs. Log identifiers should be random or pseudonymous and carry no business meaning.

In reactive/streaming applications, thread-bound MDC does not automatically cross thread switches. Use context propagation compatible with Reactor/Micrometer and test correlation ID continuity across both call and stream paths.

### 17. Separating Operational Logs from Audit Trails

Operational logs answer technical questions; audit trails record accountable actions. Never turn raw prompt logs into an audit trail.

For example, when a model invokes a refund tool:

- Operational logs record tool name, duration, status, and error code.
- Audit events record actor reference, a pseudonymous order reference or internal ID, action=refund, authorization decision, approval reference, and outcome.
- Card details, payment tokens, street addresses, or full tool payloads are never logged.

Audit logs require dedicated read/write permissions, tamper protection, and review workflows. Login events, authorization failures, permission changes, sensitive data access, and administrative actions should be recorded in accordance with organizational security policy.

### 18. Protecting Logs After They Are Written

Application-level redaction is insufficient if the logging system grants overly broad access or retains data indefinitely. Define:

- Who can view logs and who can modify logging configuration.
- Whether logs are transmitted over TLS and encrypted at rest.
- Whether log access is audited and reviewed periodically.
- Retention periods aligned with purpose, legal requirements, and contracts.
- Whether backups, archives, and exports enforce the same deletion/retention policy.
- Whether log tampering/deletion or pipeline stalls are detected.
- Whether debug logging expires automatically and reverts to safe defaults.

Never send logs containing sensitive data to SaaS or third-party systems without evaluating data processing agreements, storage regions, access controls, and retention terms.

### 19. Environment-Controlled Debugging

More detailed logging may be needed when reproducing defects, but never enable system-wide prompt/completion logging in production. A safe workflow should:

1. Enable only for a single approved interaction or bounded request group.
2. Use synthetic/test data or de-identified inputs.
3. Enforce strict time and request-count caps.
4. Restrict who can read diagnostic logs.
5. Redact before writing and before exporting.
6. Audit who enabled/disabled it and why.
7. Expire automatically when the time window ends.

If these guarantees cannot be met, rely on metadata, traces, provider status, and reproduction tests rather than logging raw prompts/responses.

### 20. Testing Redaction and Logging

Tests must prove sensitive data never appears in logs, even when requests fail:

| Scenario | Expected Outcome |
| --- | --- |
| Prompt contains an email | Email does not appear in logs |
| Request has a bearer token | Token does not appear in logs or exceptions |
| Response echoes personal info | Raw completion is not logged |
| Tool arguments contain an account ID | Only tool name/outcome are logged |
| Transcript contains an address | Transcript does not appear |
| Input contains CR/LF | Cannot inject forged log lines |
| Provider returns an error with body | Log contains only sanitized error code/type |
| Stream is canceled | Cancelled event is logged with no chunk text |
| Log level set to DEBUG | Does not accidentally activate raw request logging |
| Observation exporter | Prompt/completion/tool content stays disabled |

Example unit test for the redactor:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class SensitiveTextRedactorTests {

    @Test
    void masksBearerTokenApiKeyAndEmail() {
        String input = "Authorization: Bearer abc.def.ghi "
            + "api_key=sk-secret-value user=person@example.com";

        String result = SensitiveTextRedactor.redact(input);

        assertThat(result)
            .contains("Bearer [REDACTED]")
            .contains("api_key=[REDACTED]")
            .contains("[EMAIL]")
            .doesNotContain("abc.def.ghi")
            .doesNotContain("sk-secret-value")
            .doesNotContain("person@example.com");
    }
}
~~~

Beyond unit testing the redactor, capture log events with a test appender and verify the logger receives only allowlisted fields. Test success paths, exception paths, tool calling, and streaming cancellation. A passing redactor alone does not prove the entire logging system is safe if another logger still dumps raw objects.

### 21. Pre-Release Checklist

- [ ] Defined an inventory of fields permitted vs. prohibited in logs.
- [ ] Prompt/completion logging remains false in production.
- [ ] Tool arguments/results, image prompts, TTS text, and STT transcripts are not exported by default.
- [ ] Raw requests/responses, headers, provider bodies, and raw exception messages are never logged.
- [ ] Logs use allowlisted DTOs/events instead of serializing business objects.
- [ ] PII and session references are stripped or pseudonymized when needed.
- [ ] Redaction runs before the logger, appender, and exporter.
- [ ] CR/LF and untrusted inputs are sanitized/encoded.
- [ ] User, session, and prompt data are excluded from metric tags.
- [ ] Trace attributes contain only necessary, classified data.
- [ ] Streaming logs metadata only, not individual chunks.
- [ ] Tool/RAG logs capture names, statuses, and counts—not arguments, results, or raw context.
- [ ] Audit trails are separated from operational logs.
- [ ] Log storage enforces access controls, encryption, retention, and access audits.
- [ ] Debug logging has explicit scope, expiration, and approval.
- [ ] Tests verify secrets and PII never appear in logs on both success and failure paths.

### References

- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI 2.1.0 — ChatClient API and SimpleLoggerAdvisor](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

### Summary

Selective logging starts with deciding which fields are permitted to be logged rather than collecting entire prompts and responses and trying to mask them afterward. Spring AI 2.1.0 disables exporting prompts, completions, tool content, image prompts, TTS text, and STT transcripts by default; keep these flags off in production. Use structured events, pseudonymous correlation IDs, content-free metrics/traces, pre-logger redaction, and separate audit trails. Test success, error, tool-calling, and streaming paths to confirm sensitive data never leaks through any logging path.
