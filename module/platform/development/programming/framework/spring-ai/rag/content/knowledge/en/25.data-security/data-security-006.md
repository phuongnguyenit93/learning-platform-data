# Filtering Personal Data and Secrets Before Sending to Model Providers

A Retrieval-Augmented Generation (RAG) application can send data externally at multiple stages: generating document embeddings during ingestion, embedding queries at search time, calling a query rewriting model, invoking an answer generation model, calling a reranker, or running an evaluation service. Sensitive data can reside in document contents, questions, conversation history, metadata, retrieved results, or error messages. If you filter only the final prompt, data may have already left the system during an earlier embedding step.

Therefore, a Spring AI application needs an outbound data control gateway before any call that transmits content to a model provider. This gateway classifies data, detects personal data and secrets, enforces permission policies, redacts or replaces values, or blocks transmission when data cannot be safely protected. Rules must be applied consistently to document content, questions, and retrieved context alike.

In the `SPRING_AI_RAG` module, filtering data before sending it to models is part of end-to-end pipeline data protection. The goal is to minimize sensitive data exposure, preserve retrieval and citation capabilities, and avoid creating a false sense of security from a handful of regular expressions.

## Identifying Which Data Must Be Protected

Before selecting filtering techniques, establish a data classification scheme and per-provider usage policies. A practical classification:

| Data Tier | Examples | Typical Outbound Policy |
|---|---|---|
| Public | Published product docs, public guides | May be sent to approved providers |
| Internal | Operational runbooks, unpublished design docs | Send only to organization-approved providers and processing regions |
| Personal Data (PII) | Full names, emails, phone numbers, addresses, identifiers linked to individuals | Redact or tokenize if real identity is unnecessary |
| Sensitive Personal Data | Health records, biometrics, high-protection private info | Exclude or block by default; process only under approved policies |
| Authentication Secrets | Passwords, API keys, access tokens, private keys, session cookies | Never send; block request or strip secrets per policy |
| Business Secrets | Unpublished pricing, roadmaps, contracts, customer data | Classify by purpose, provider, contract, and access rights |

Classification must consider both content and context. An account code may be personal data in one system yet merely a technical identifier in another. A public email on a support page may be permitted for contact inquiries, whereas employee emails in internal docs must be redacted. Decisions should not rely solely on field names or a single regex pattern.

### Distinguishing Personal Data, Secrets, and Internal Identifiers

- **Personal data (PII):** information that directly or indirectly identifies an individual within the processing context.
- **Secrets:** values granting authentication or system access, such as passwords, tokens, private keys, and credentials.
- **Internal identifiers:** customer IDs, record codes, or employee IDs; though not PII in every context, they can link back to individuals and require protection.
- **Derived data:** embeddings, summaries, or analytical outputs produced from source data. Derived data can still reveal sensitive information.

Hashing or embedding does not automatically anonymize data. Hashes over small value domains can be brute-forced; embeddings can retain semantic signals or enable inference about source text. Apply appropriate access controls, retention, and sharing rules to derived data as well.

## Identifying Every Point Where Data Can Leave the System

A RAG pipeline typically has multiple outbound points:

~~~mermaid
flowchart TD
    D["Source document"] --> S1["Scan and classify"]
    S1 --> C1["Sanitize before chunking"]
    C1 --> E1["Embedding provider"]
    E1 --> V["Vector store"]
    Q["Question + required history"] --> S2["Outbound data control"]
    S2 --> RW["Query rewrite provider"]
    RW --> QE["Query embedding provider"]
    QE --> V
    V --> R["Retrieved Documents"]
    R --> S3["Check ACL, classification, and sanitize"]
    S3 --> G["Answer model provider"]
    G --> O["Validate output and render"]
    O --> U["User"]
~~~

Checkpoints include:

- Document embedding during ingestion jobs.
- Query embedding before similarity search if the application calls an embedding model separately.
- Query rewriting or query expansion.
- Rerankers, cross-encoders, or classification models.
- Answer generation and tool calling.
- LLM-as-judge, summarization, translation, or auxiliary tasks.
- Logs, traces, caches, and observability systems if they store prompts, context, or outputs.

If a vector store invokes an embedding model internally inside its adapter, sanitization must occur before calling `VectorStore.add` or `similaritySearch` in alignment with how the adapter performs embedding. Never assume that because the application does not call `EmbeddingModel` directly, no text leaves the boundary.

## Handling Policies: Allow, Redact, Tokenize, or Block

Not all sensitive data should be handled identically. Policies should depend on data type, task purpose, user identity, target provider, and processing region.

| Action | When to Use | Example |
|---|---|---|
| Allow | Data is permitted for the current provider and task | Public documentation passage |
| Redact | Values are unnecessary for the answer | Replace email with `[EMAIL_1]` |
| Tokenize | Need to distinguish entities within a single request | Replace customer names with `[PERSON_1]` consistently within one request |
| Generalize | Only a coarse attribute is needed | Replace exact birth date with age bracket if policy allows |
| Block | Authentication secrets or disallowed data | Reject a request containing a private key |
| Route | Data may only be processed by an approved environment/provider | Route to an internally hosted model per policy |

**Redact** removes or replaces values with labels. **Tokenize** replaces values with surrogate tokens that preserve coreference within a single request. The mapping table between tokens and original values must stay on the application side, be protected, and never be sent to the provider. Avoid reusing stable tokens across multiple users or sessions if that enables activity correlation.

For passwords, access tokens, private keys, and credentials, the safe choice is usually blocking outbound transmission. Merely masking a secret string and continuing may be inappropriate if the request is attempting to use the credential or if surrounding content contains other sensitive elements.

### Defining Per-Task Policies

A value may be needed for one task yet unnecessary for another. For example, when summarizing tickets, customer names and emails are usually unneeded; when analyzing an authentication error, header names or credential types may be useful, but real token values are not. Define the purpose first and retain only the minimum attributes required.

Never use user-supplied or LLM-generated directives to relax policies. Allow/block decisions must originate from a server-side policy engine based on identity, classification, and governed provider configuration.

## Detecting Sensitive Data

No single detection technique covers all data types. A sound filter typically combines multiple layers:

1. **Schemas and allowlists:** know which fields may be sent and which must be stripped.
2. **Pattern matching:** recognize emails, phone numbers, credential patterns, or structured identifiers.
3. **Secret scanning:** detect tokens, keys, passwords, private keys, and credential-like strings.
4. **Local NER or DLP:** detect person names, addresses, organizations, and language-specific sensitive data.
5. **Business rules:** recognize internal IDs, customer codes, or domain-specific fields.
6. **Contextual checks:** distinguish public information from personal data inside private documents.

### Regex Is Only One Detection Layer

Example regex patterns can match certain email and phone candidate forms:

~~~java
import java.util.regex.Pattern;

public final class SensitivePatterns {

    private SensitivePatterns() {}

    public static final Pattern EMAIL = Pattern.compile(
            "(?i)\\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}\\b");

    public static final Pattern PHONE_CANDIDATE = Pattern.compile(
            "(?<!\\d)(?:\\+?\\d[\\d .()-]{7,}\\d)(?!\\d)");
}
~~~

The phone pattern only produces candidates for further verification. It can falsely match order IDs, ticket numbers, or technical numeric strings. Normalize by country, verify length and context; never rely on a lone regex match as a final conclusion.

Secret scanners must include patterns for the providers and credential formats used by the organization. Never write pattern lists containing real secret values into logs. For high-entropy strings, combine entropy, prefixes, field names, and context; high entropy alone can trigger false positives on hashes or IDs.

### NER and DLP for Free-Form Text

Regex struggles to detect person names, street addresses, or health descriptions in prose. You can use NER or DLP engines running in an environment authorized to process raw data. If using an external model to detect PII, that detection call itself sends data to a provider; never treat an unapproved service as a default "safety" filter.

For Vietnamese text, verify recognition of full names, addresses, phone numbers, abbreviations, unaccented text, and mixed Vietnamese-English content. Evaluation suites should measure both false positives and false negatives to tune thresholds. When uncertain, policies can require redaction or blocking rather than sending raw text.

## Processing Order Before Sending to Models

An outbound gateway can perform:

1. Identify user, tenant, task, and target provider.
2. Identify data source and classify document/question/context.
3. Parse structure to preserve field and metadata boundaries.
4. Scan for secrets and personal data across the entire inspection unit.
5. Apply allow/redact/tokenize/generalize/block per policy.
6. Re-inspect sanitized output for any residual sensitive patterns.
7. Construct a new payload containing only permitted data.
8. Send the payload through the provider client.
9. Record telemetry without sensitive values.

Scanning documents before chunking helps catch secrets spanning chunk boundaries or sitting in metadata fields. A final outbound check is still required afterward because data may be combined from queries, conversation history, retrieved documents, or tool outputs.

### Sanitization Result Model

Do not return only a replaced string without status. An intermediate result can carry the safe payload, detected category counts, and decision:

~~~java
import java.util.List;

public enum OutboundDecision {
    ALLOW,
    REDACTED,
    TOKENIZED,
    BLOCKED
}

public record Detection(
        String category,
        int count,
        String action
) {}

public record SanitizationResult(
        String safeText,
        OutboundDecision decision,
        List<Detection> detections
) {}

public interface OutboundSanitizer {
    SanitizationResult sanitize(String text, String providerId);
}

public class OutboundDataBlockedException extends RuntimeException {
    public OutboundDataBlockedException(String message) {
        super(message);
    }
}
~~~

`category` and `count` fields support aggregate auditing. Never store original values, matched snippets, or token mappings in logs. If a mapping table is needed to restore tokens within the same request, keep it in an isolated in-memory object or an encrypted store with a TTL and strict access controls.

### Minimal Email Redaction Example

The snippet below illustrates replacing emails with placeholders. It is not a full DLP solution and does not detect secrets:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class EmailRedactor {

    public String redact(String input) {
        AtomicInteger sequence = new AtomicInteger(0);
        var matcher = SensitivePatterns.EMAIL.matcher(input);
        StringBuffer output = new StringBuffer();

        while (matcher.find()) {
            String replacement = "[EMAIL_" + sequence.incrementAndGet() + "]";
            matcher.appendReplacement(
                    output,
                    java.util.regex.Matcher.quoteReplacement(replacement));
        }

        matcher.appendTail(output);
        return output.toString();
    }
}
~~~

Example:

~~~text
Input:
Send the report to linh.nguyen@example.test to confirm the ticket.

After redaction:
Send the report to [EMAIL_1] to confirm the ticket.
~~~

In real applications, maintain request-scoped mappings if you need to correlate repeated occurrences of the same email. If restoration is not needed, do not store a mapping. If restoration is needed to render for an authorized user, verify permissions and never send the mapping to the model.

### Block Secrets Instead of Merely Redacting

A check step can classify credentials as `BLOCKED`. For example, if a document contains a private key or access token, the system halts the outbound call, returns a safe business error, and asks the user to supply a credential-free source. Never include secret strings in exception messages.

Never fall back to another provider with the raw payload when the first provider rejects it. Every fallback provider must enforce the same policy and be approved for the corresponding data tier.

## Applying Controls to Each Spring AI RAG Stage

### Ingestion and Document Embedding

Scan source documents before chunking. Strip secrets and redact personal data per policy before sending content to the embedding provider. Then:

- Store the original in an ACL-protected repository if business needs require retaining it.
- Store the sanitized or permitted excerpt version in the vector index.
- Attach provenance, source ID, version, and citation location without copying sensitive values into unnecessary metadata.
- Ensure child chunks do not reconstruct redacted data from parents or metadata.
- Maintain a workflow to update/delete vectors when the source changes or is revoked.

Do not assume embedding vectors are harmless. If embeddings are generated from text containing PII, the vectors remain PII-derived data. Restrict access, retention, export, and sharing of the vector store according to the source data classification.

### Query Embedding

Questions may contain emails, record codes, customer names, or tokens pasted by users for analysis. Sanitize queries before calling the embedding model when embedding runs on an external provider. If the `VectorStore` adapter embeds queries internally, place the outbound gateway in front of the adapter or configure the adapter with a wrapped embedding model.

When replacing a value with a placeholder, consider its effect on retrieval. If a sensitive ID is a required lookup key, use an internal token non-reversible by the provider, or perform a local lookup first and send only generalized attributes. Never send the raw value simply because the retriever currently depends on it.

### Query Rewriting and Answer Generation

Query rewriting rarely needs real identifying data. Send the sanitized question along with the minimal necessary history. When assembling answer context, re-check all retrieved documents and tool outputs; a document permitted for internal reading is not automatically permitted for transmission to a chat provider.

You can place a data control gateway in front of the `ChatClient` adapter. Separating the application gateway from the provider adapter allows unit tests to verify payloads without mocking the entire fluent API:

~~~java
import org.springframework.ai.chat.client.ChatClient;

public interface ModelGateway {
    String complete(String safePrompt);
}

public class SpringAiChatClientGateway implements ModelGateway {

    private final ChatClient chatClient;

    public SpringAiChatClientGateway(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @Override
    public String complete(String safePrompt) {
        return chatClient.prompt()
                .user(safePrompt)
                .call()
                .content();
    }
}

public class SafeChatGateway {

    private final ModelGateway modelGateway;
    private final OutboundSanitizer sanitizer;

    public SafeChatGateway(
            ModelGateway modelGateway,
            OutboundSanitizer sanitizer) {
        this.modelGateway = modelGateway;
        this.sanitizer = sanitizer;
    }

    public String complete(String prompt, String providerId) {
        SanitizationResult result = sanitizer.sanitize(prompt, providerId);
        if (result.decision() == OutboundDecision.BLOCKED) {
            throw new OutboundDataBlockedException(
                    "Request contains data that cannot be sent to this model provider");
        }
        return modelGateway.complete(result.safeText());
    }
}
~~~

`OutboundSanitizer`, `OutboundDataBlockedException`, and `SanitizationResult` are application-defined types. `SpringAiChatClientGateway` receives only the sanitized string. Applications using system messages, history, advisors, or tool contexts must sanitize each part before assembling the request; you cannot sanitize only the user string and assume the remaining parts contain no sensitive data.

### Embedding Gateway

The same principle applies to `EmbeddingModel`: sanitize text before calling the model. Conceptual example:

~~~java
public float[] embedForExternalProvider(
        String text,
        String providerId) {

    SanitizationResult result = sanitizer.sanitize(text, providerId);
    if (result.decision() == OutboundDecision.BLOCKED) {
        throw new OutboundDataBlockedException(
                "Embedding input is not permitted for this provider");
    }

    return embeddingModel.embed(result.safeText());
}
~~~

This is an application-built adapter method; method names and return types must match the `EmbeddingModel` of the Spring AI version in use. If `VectorStore` calls embedding directly, wrap or configure the exact `EmbeddingModel` instance used by the vector store. A gateway wrapping only `ChatClient` does not protect the embedding path.

## Preserving Citations and Usability After Redaction

Redacting data can shift content, offsets, and traceability. Separate three kinds of information:

- **Content sent to the model:** only permitted or sanitized text.
- **Citation metadata:** source ID, version, page, section, and display-permitted URI.
- **Original document:** kept in a permission-controlled store if required by business needs.

Never pass the raw original into the prompt solely to help the model format nicer citations. The model can receive labels like `[SOURCE_1]` and sanitized content; the application then maps labels to citations from trusted metadata. If verbatim quoting containing PII is required, display it locally from the original source after authenticating the user and verifying read permissions rather than asking the model to reproduce it.

With tokenization, you can retain a per-request mapping:

~~~text
Original values (only inside trusted boundary):
Customer A name -> [PERSON_1]
Customer A email -> [EMAIL_1]

Payload sent to provider:
Customer [PERSON_1] submitted a request via [EMAIL_1].
~~~

Mappings must be time-bounded, encrypted if persisted, absent from traces, and never shared across tenants. If the model returns placeholders, the application restores values only when the recipient's purpose and permissions allow. For public answers or when identification is unnecessary, keeping placeholders is safer.

## Metadata, Conversation History, Tool Outputs, and Logs

PII and secrets do not appear solely in main body text. They can appear in:

- `Document` metadata: title, author, source URI, owner, tags, and custom fields.
- HTTP headers, URL query parameters, and error messages.
- Conversation memory and previous turns.
- Tool outputs from CRM, ticketing, databases, or internal APIs.
- File names, storage paths, and table contents.
- Request/response logs, trace spans, cache keys, and dashboards.

Sanitize structurally before serialization. For JSON, parse into objects and apply policies by field/path; regex over raw JSON strings can miss nested fields or break escaping. For headers, never log `Authorization`, cookies, or API keys. For URLs, strip query parameters containing tokens or personal data before logging or sending.

Observability should record trace ID, provider, model ID, latency, token count, decision, and detection counts by category. Never log original values or matched text snippets. Also audit automatic logging from HTTP clients, SDKs, and frameworks, since they may log full request bodies when debug logging is enabled.

Caches must be partitioned by tenant and policy. Never cache sanitized payloads containing token mappings and serve them to another user. Cache keys must not contain raw PII; use internal IDs or keyed HMACs while avoiding turning HMACs into global cross-session identifiers unless correlation is required.

## Fail-Closed Behavior and Filter Error Handling

If the DLP engine, secret scanner, or policy service is unavailable, the system must never automatically fall back to sending raw text. Safe behavior:

- Block outbound transmission for data tiers requiring inspection.
- Return an error with a code and message containing no sensitive data.
- Emit an operational event with minimal metadata only.
- Allow retries once inspection services recover.
- Route to an internal provider only if that route is approved and enforces the same policy.

Distinguish policy `BLOCKED` decisions from technical scanner errors. Both may halt transmission, yet require distinct error codes and metrics for operations. Never include raw prompts in exceptions or diagnostic messages.

## Testing Filters and Outbound Gateways

Tests must prove sensitive data never appears in payloads sent to providers, logs, or traces. Use synthetic test data, never real personal data or live credentials.

Sample test cases:

| Case | Synthetic Input | Expected Result |
|---|---|---|
| Email in question | Sample email address | Payload contains placeholder or field is stripped |
| Secret in code block | Dummy credential string with test prefix | Outbound blocked or secret stripped per policy |
| PII in metadata | `author`, `owner`, `customerEmail` | Metadata filtered before sending |
| Nested JSON data | PII inside nested object/array | Sanitizer handles paths accurately |
| PII across two adjacent chunks | Value near chunk boundary | Pre-chunking document scan detects it |
| Conversation history | Email in prior turn | Does not leak into rewrite/answer payload |
| Scanner error | DLP timeout or exception | Fail-closed; provider is never called |
| Different tenant | Tenant A token mapping | Cannot be restored in Tenant B |
| Provider error log | Provider throws exception | Log contains no prompt or secret |

Example unit test verifying chat payloads:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class SafeChatGatewayTest {

    @Mock
    private OutboundSanitizer sanitizer;

    @Mock
    private ModelGateway modelGateway;

    @Test
    void shouldSendOnlySanitizedTextToChatProvider() {
        String raw = "Contact linh.nguyen@example.test about the ticket.";
        String safe = "Contact [EMAIL_1] about the ticket.";

        when(sanitizer.sanitize(raw, "approved-chat-provider"))
                .thenReturn(new SanitizationResult(
                        safe,
                        OutboundDecision.REDACTED,
                        List.of(new Detection("EMAIL", 1, "REDACT"))));
        when(modelGateway.complete(safe)).thenReturn("Request received.");

        SafeChatGateway gateway =
                new SafeChatGateway(modelGateway, sanitizer);
        String answer = gateway.complete(raw, "approved-chat-provider");

        assertThat(answer).isEqualTo("Request received.");
        verify(modelGateway).complete(safe);
        verify(modelGateway, never()).complete(raw);
    }

    @Test
    void shouldNotCallProviderWhenPolicyBlocksThePrompt() {
        String raw = "Credential is present in the request";
        when(sanitizer.sanitize(raw, "approved-chat-provider"))
                .thenReturn(new SanitizationResult(
                        "",
                        OutboundDecision.BLOCKED,
                        List.of(new Detection("SECRET", 1, "BLOCK"))));

        SafeChatGateway gateway =
                new SafeChatGateway(modelGateway, sanitizer);

        org.assertj.core.api.Assertions.assertThatThrownBy(
                () -> gateway.complete(raw, "approved-chat-provider"))
                .isInstanceOf(OutboundDataBlockedException.class);
        verifyNoInteractions(modelGateway);
    }
}
~~~

The first test mocks `ModelGateway` to confirm only the sanitized string reaches the provider adapter. The second test confirms that when policy returns `BLOCKED`, the model gateway is never invoked. In production, the real adapter translates the sanitized string into a `ChatClient` call. Add similar tests for the embedding gateway, scanner timeouts, and logging to ensure raw inputs never appear at other boundaries.

## Monitoring Effectiveness Without Collecting Sensitive Data

Metrics you can track:

- Counts of allowed, redacted, tokenized, routed, and blocked requests.
- Detection counts by category, without storing values.
- False positive/false negative rates on synthetic evaluation datasets.
- Scanner timeout and policy service error counts.
- Token counts and latency before/after sanitization.
- Rate of retrieval or answer quality degradation caused by redaction.
- Cases where users needed to supply data already permitted for processing.

Over-redacting can strip lookup keys from retrieval or make answers unable to distinguish entities. Under-redacting risks transmitting sensitive data externally. Evaluate on properly de-identified or synthetic datasets and calibrate policies to purpose and risk level.

## Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Filtering only the final prompt | PII already exited during embedding or rewriting | Place outbound controls before every model call |
| Relying solely on regex | Misses names, addresses, prose, and novel secrets | Combine schemas, secret scanning, NER/DLP, and business rules |
| Using an unapproved external model to scan PII | Raw data leaks during the detection step itself | Run scanners inside trusted boundaries or approved providers |
| Masking secrets and continuing all requests | Retains unauthorized context or dangerous intent | Block outbound calls containing credentials and auth secrets |
| Treating embeddings as anonymous | Derived data can still reveal sensitive info | Protect vectors per source data classification |
| Scanning only after chunking | Secrets split across chunk boundaries are missed | Scan entire document before chunking and re-check at outbound |
| Sanitizing only user messages | History, metadata, advisor context, or tool outputs leak | Sanitize every component before building payload |
| Falling back to raw text when scanner fails | Drops controls precisely when risk rises | Fail closed and route per policy |
| Logging raw prompts | Creates uncontrolled copies of sensitive data | Log metadata and counts, never payloads |
| Using system-wide stable tokens | Allows cross-session or cross-tenant correlation | Use per-request random tokens and protected mappings |
| Restoring PII without permission checks | Output leaks despite outbound filtering | Rehydrate locally only after authorization |

## Implementation Checklist

- Define a data taxonomy: public, internal, PII, sensitive data, secrets, and derived data.
- Define permitted providers, models, processing regions, and purposes per data tier.
- Inventory every outbound path: document/query embedding, rewriting, reranking, answering, judging, and tools.
- Scan documents prior to chunking; re-verify finalized payloads before transmission.
- Combine schema allowlists, pattern matching, secret scanning, NER/DLP, and business rules.
- Use redaction/tokenization where identity is unneeded; block credentials and prohibited data.
- Keep token mappings application-side, per-request, with TTLs and access controls.
- Sanitize metadata, history, tool outputs, URLs/headers, and logs.
- Place outbound gateways in front of both `ChatClient` and `EmbeddingModel`/`VectorStore` adapters.
- Fail closed when scanners or policy services fail; never fall back to raw payloads.
- Protect embeddings, vector stores, caches, and originals according to data classification.
- Preserve provenance/citations via trusted IDs and metadata without putting originals in prompts.
- Test payloads at provider boundaries, inspect logs, and ensure providers are never called when blocked.
- Monitor decisions and post-sanitization quality without recording sensitive values.

Filtering personal data and secrets must happen before any point where content can leave the system, including embedding and auxiliary models. When an application classifies data by purpose, combines multiple detection techniques, enforces allow/redact/tokenize/block at outbound gateways, and tests actual payloads at provider boundaries, Spring AI RAG can reduce data-sharing risk while preserving retrieval, citations, and operational reliability.
