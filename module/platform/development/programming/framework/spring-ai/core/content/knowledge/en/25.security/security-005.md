# Minimizing Personal Data, Confidential Information, and Unnecessary Data

Spring AI applications can send user content, conversation history, retrieved documents, and business system data to models. This data sometimes contains names, emails, phone numbers, addresses, customer IDs, financial details, trade secrets, or credentials. If an application puts all available data into prompts, stores every message indefinitely, or writes raw responses to logs, it creates far more copies of sensitive data than necessary.

The principle of data minimization requires collecting, using, transmitting, and storing only data appropriate for a specific purpose. In a Spring AI application, this principle applies end-to-end—from receiving requests, building prompts, querying Memory/RAG, invoking tools/providers, and streaming responses to logging and persistence.

The goal is not to strip out so much context that the model cannot function. The goal is to supply sufficient information for the task, omit unnecessary fields, replace identifying data with appropriate references when possible, and keep authentication details in controlled backend storage.

After this lesson, you will be able to:

- Identify personal data, sensitive data, confidential information, and secrets in AI flows.
- Define the purpose and minimum field set before constructing prompts.
- Transform business entities into context DTOs containing only necessary data.
- Redact, pseudonymize, aggregate, or exclude data before sending to providers.
- Minimize data in Memory, RAG, Tool Calling, and multimodal requests.
- Manage API keys, tokens, and credentials on the backend.
- Restrict sensitive data in logs, traces, metrics, and outputs.
- Establish appropriate retention, access control, and deletion procedures.
- Write tests to confirm unnecessary data does not cross application boundaries.

## 1. Data Minimization in AI Applications

Data minimization is a data design principle: each component receives only the information required to complete its assigned task. This principle applies to data sent to models as well as internal data collected, stored, or shared by the application.

For example, a user asks: "What is the status of this order and when is it expected to arrive?" To answer, the application may only need:

- An authorization-checked order reference code.
- Current status.
- Estimated delivery date.
- A filtered shipping note if truly needed.

The model usually does not need the customer's full name, phone number, email, home address, payment method, or entire purchase history. If the workflow needs to send an email, the backend can retrieve the email address after the model generates content, check permissions, and perform the action via a dedicated service.

### 1.1. Distinguishing Data Categories

| Category | Examples | Typical Handling |
|---|---|---|
| Personal data | Name, email, phone number, address, identifiers linkable to a person | Use only when required by purpose; minimize, mask, or replace with references |
| Sensitive personal data | Health data, biometrics, financial details, or sensitive categories under applicable law | Strictly control purpose, permissions, legal basis, and transmission targets |
| Organizational confidential info | Strategy, contracts, internal pricing, proprietary source code, business plans | Send only necessary portions to approved models/providers |
| Secrets/credentials | API keys, access tokens, refresh tokens, private keys, passwords, connection strings | Never include in prompts, outputs, logs, or conversation data |
| Technical data | Request ID, model ID, processing duration, token count | Prefer minimal metadata; avoid attaching direct identifiers unnecessarily |
| Public data | Published documentation, public product info | Still verify source, copyright, and necessity |

A data field is not automatically safe just because it is not a name or email. An order code, internal ID, IP address, or combination of attributes can identify a person when combined with other data.

### 1.2. Data Needed by the Model vs. Data Needed by the Backend

The backend may need the full record to verify permissions and run business logic. The model usually only needs a small projection of that record.

| Backend Needs | Model Needs in Order Lookup Example |
|---|---|
| Full Customer entity | Original entity not needed |
| Customer ID and tenant ID | May only need a random per-request reference code |
| Email, phone number | Typically not needed |
| Detailed shipping address | Typically not needed when only asked about status |
| Order status and ETA | Needed if the question asks for it |
| Payment history | Not needed if unrelated |
| Access permissions and audit fields | Checked by backend; never delegated to the model |

Never pass full ORM entities or API DTOs directly into a prompt by calling `toString()` or serializing the entire object. Create a dedicated AI context with an explicit allowlist of fields.

## 2. Define Purpose Before Retrieving Data

Before adding a field to a prompt, answer:

1. What task does the model need to perform?
2. How does this field help that task?
3. Can an aggregated, shortened, or reference value be used instead?
4. Can the data remain on the backend and only processed results be sent?
5. Which model/provider is authorized to receive this data?
6. Does this data need to be stored after the request completes?

A purpose-to-field table helps avoid sending data out of habit:

| Purpose | Necessary Fields | Fields Typically Excluded |
|---|---|---|
| Explain order status | Status, ETA, reference code | Email, phone number, full address, payment method |
| Draft customer support email | Issue category, support context, tone | Real email, tokens, unrelated financial history |
| Classify support ticket | Filtered content, product group, priority | Name, phone number, email signature, login details |
| Summarize meeting | Content to summarize, necessary roles or speaker labels | Personal addresses, unrelated background info, unnecessary file metadata |
| Trend analysis | Aggregated counts, time range, product category | Individual personal rows when aggregates suffice |

The purpose must be specific. "Improving the answer" is not sufficient justification for sending an entire customer profile or full conversation history.

## 3. Data Minimization Techniques

No single technique fits every situation. Choose a strategy based on whether the model needs to know the real value.

| Technique | Approach | Example | Limitations |
|---|---|---|---|
| Exclusion | Drop unnecessary fields | Omit email when classifying tickets | May lack context if essential fields are dropped |
| Redaction | Mask or remove part/all of a value | `0901234567` becomes `[PHONE_REDACTED]` | Cannot recover original value from redacted text |
| Masking | Retain only a portion of the value | `****5678` | Remaining portion may still identify someone when combined with other data |
| Pseudonymization | Replace identifiers with mappable tokens/aliases in a controlled store | `customer-42` becomes `[CUSTOMER_1]` | The mapping table itself remains sensitive data |
| Aggregation | Combine multiple records into statistics | Weekly ticket totals | Groups that are too small can still expose individuals |
| Generalization | Reduce precision | Exact age into age bracket, address into city/province | Can reduce task accuracy |
| Truncation | Keep only necessary portions | Last 3 messages instead of full history | Can lose older context |
| Transformation | Convert into business features | Date of birth into age-eligibility flag | Must verify transformation preserves intended meaning |

### 3.1. Redaction and Masking

Redaction replaces values with non-identifying placeholders:

~~~text
Before:
Customer John Doe, email a@example.com, called from 0901234567.

After:
Customer [CUSTOMER_REDACTED], email [EMAIL_REDACTED],
called from [PHONE_REDACTED].
~~~

Masking keeps a partial segment for cross-referencing:

~~~text
Phone number ending in ****5678.
~~~

Keep trailing digits only when the task genuinely needs to distinguish between two records. Otherwise, remove the entire value.

### 3.2. Pseudonymization

Pseudonymization replaces direct identifiers with a reference code. For example, multiple messages within one request can use `[CUSTOMER_1]` so the model understands they refer to the same entity without knowing the real name.

Tokens must be generated and managed on the backend. If re-mapping is required, keep the mapping table in isolated storage with access controls, encryption, and short expiration. Never place the mapping table in prompts or logs.

Never use emails or sequential IDs as pseudonyms. Random per-request or narrowly scoped tokens reduce linkability across runs. If the same token is reused long-term across multiple systems, it can still act as a linkable identifier.

### 3.3. Pseudonymization Is Not Anonymization

Pseudonymized data can still be linked back to an individual using the mapping table or auxiliary data. Only call data anonymized when re-identification has been eliminated according to applicable standards and context. Never rename fields or swap IDs and assume the data is anonymous.

## 4. Build Dedicated AI Contexts Instead of Sending Raw Entities

A practical pattern is converting business entities into DTOs containing only approved fields.

Example internal entities:

~~~java
public record Customer(
    UUID id,
    String fullName,
    String email,
    String phone,
    String streetAddress,
    String paymentReference
) {}

public record Order(
    UUID id,
    UUID customerId,
    String status,
    LocalDate estimatedDelivery,
    String internalNote
) {}
~~~

Context sent to the model:

~~~java
public record OrderAiContext(
    String orderReference,
    String status,
    LocalDate estimatedDelivery
) {}

public OrderAiContext toAiContext(Order order, String requestScopedReference) {
    return new OrderAiContext(
        requestScopedReference,
        order.status(),
        order.estimatedDelivery()
    );
}
~~~

The service checks permissions first, then builds the context:

~~~java
public String explainOrder(
        UUID orderId,
        Principal principal,
        String question) {

    Order order = orderService.requireAccessible(orderId, principal);
    String safeReference = referenceService.createRequestScopedReference();
    OrderAiContext context = toAiContext(order, safeReference);

    String prompt = """
        Explain the order status based on the following data.
        State only the status and estimated delivery date.
        If data is missing, clearly state that information is not yet available.

        Data:
        - Reference code: %s
        - Status: %s
        - Estimated delivery date: %s

        Question: %s
        """.formatted(
            context.orderReference(),
            context.status(),
            context.estimatedDelivery(),
            question
        );

    return chatClient.prompt()
        .user(prompt)
        .call()
        .content();
}
~~~

This example illustrates the data boundary. In production code, user questions must still be treated as untrusted content; if they may contain personal information, run them through an appropriate sanitizer before inserting into the prompt. Never pass the `Customer` entity into prompt formatting.

### 4.1. Use an Allowlist for Context

An allowlist defines which fields are permitted into a prompt. This is safer than a denylist because a newly added field on an entity will not automatically appear in the AI context.

When modifying a business entity, code reviews should check:

- Should the new field be added to the AI DTO?
- If so, what is its exact purpose?
- Does it require redaction or generalization?
- Is the current provider authorized to process that field?
- Do tests verify that unnecessary fields are not sent?

Never serialize an entity with Jackson and then delete a few fields afterward. Creating a small DTO from scratch provides clearer control.

## 5. Sanitize Free-Form Content Before Building Prompts

Free-form content such as user questions, pasted emails, transcripts, or support notes can contain PII and secrets that schemas cannot catch. A sanitization pipeline can:

1. Normalize encoding and enforce size limits.
2. Detect common sensitive patterns.
3. Apply DLP or domain-specific detectors.
4. Redact or pseudonymize values per policy.
5. Validate the result after transformation.
6. Pass only the approved text into the prompt.

Example interface:

~~~java
public record SanitizedText(
    String value,
    Set<String> redactionTypes
) {}

public interface AiInputSanitizer {
    SanitizedText sanitize(String input);
}
~~~

Service usage:

~~~java
SanitizedText safeQuestion = inputSanitizer.sanitize(request.question());

String answer = chatClient.prompt()
    .user(safeQuestion.value())
    .call()
    .content();
~~~

`AiInputSanitizer` is an application-defined abstraction. Implementations can combine pattern detectors, DLP services, internal dictionaries, and data-type rules. Never treat a simple regex as a complete PII detector.

### 5.1. Regex Only Suits Clear Patterns

Regex can catch certain standard emails, phone numbers, or formatted identifiers. It frequently misses:

- Free-form personal names and street addresses.
- Phone numbers with spaces, dashes, or country codes.
- Data split across lines or using lookalike Unicode characters.
- System-specific secret formats.
- Sensitive information expressed indirectly.

For high-risk data, use proper DLP/PII detection, domain rules, false-positive/false-negative testing, and manual review where needed. Sanitization also does not replace access permissions and purpose controls.

### 5.2. Preserve Semantics After Redaction

Overly aggressive redaction can prevent the model from understanding the task. For example, replacing every number with `[NUMBER]` can erase quantities, delivery dates, or values needed for analysis.

Classify fields appropriately:

- Preserve business figures if needed for calculation.
- Redact account numbers or identifiers if irrelevant.
- Generalize dates to month/week if day-level precision is unnecessary.
- Replace personal names with roles such as "customer" or "support agent".

After transformation, verify that the model still has enough data to complete the task and cannot infer removed details from remaining context.

## 6. Keep Secrets on the Backend

Secrets include provider API keys, access tokens, refresh tokens, private keys, passwords, connection strings, and signing keys. These values are unnecessary for the model to answer; they are infrastructure credentials.

Rules:

- Never insert secrets into system prompts, user prompts, or tool descriptions.
- Never store secrets in Memory or RAG indexes.
- Never place secrets into structured output schemas.
- Never log request headers, environment variables, or raw exceptions that may contain credentials.
- Retrieve credentials from a secret manager or deployment environment secret mechanism.
- Restrict credential scopes, lifetimes, and permissions.
- Rotate credentials when exposure is suspected.

Configuration example:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
~~~

Environment variables illustrate runtime configuration; in production, use a secret manager or platform credential injection. Never commit real values into YAML, Docker images, logs, or repositories.

### 6.1. Tools Should Not Receive Secrets via Model Arguments

Suppose the model needs to send an email. The tool schema should accept only content, template type, and necessary business references:

~~~java
@Tool(description = "Send an email approved by the user")
public SendResult sendApprovedEmail(
        @ToolParam String recipientReference,
        @ToolParam String subject,
        @ToolParam String body) {
    // Backend resolves address from reference, checks permissions, and sends via mail service.
}
~~~

This example illustrates the design boundary. The model does not receive SMTP passwords, OAuth refresh tokens, or raw recipient addresses unless needed. The backend maps `recipientReference` to the real address, verifies the user's permission to send, and enforces the appropriate confirmation step.

Never let the model generate callback URLs containing tokens or ask users to paste secrets into the conversation.

## 7. Minimizing Data in Memory

Memory stores history to maintain context. If every raw message is retained indefinitely, the application can accumulate an unintended store of PII and secrets.

Safeguards:

- Store only messages needed for conversational continuity.
- Redact secrets and PII before writing to the memory store.
- Cap message counts or store filtered summaries.
- Set retention periods by purpose and conversation type.
- Bind conversation IDs to authenticated users/tenants.
- Verify permissions before reading or deleting memory.
- Never include another tenant's memory in a prompt.
- Define handling when users request data deletion or correction.

### 7.1. Summaries Also Need Minimization

Summarizing history does not automatically make it safer than the original. A summary may retain names, emails, health details, account numbers, or trade secrets. Before saving a summary, apply the same minimization policy as new messages.

If you need to remember preferences like "prefers concise answers", store that preference rather than the entire conversation that led to it.

### 7.2. Memory Is Not a Secret Vault

Never store API keys, passwords, or authentication tokens in conversation memory "so the model remembers them". Credentials belong in a secret management system accessed by authorized services when executing tasks.

## 8. Minimizing Data in RAG

RAG can pull content from multiple documents into a prompt. Risks arise during both ingestion and retrieval.

### 8.1. Ingestion

When indexing documents:

- Collect only documents permitted for the use case.
- Strip headers/footers, signatures, unnecessary personal info, and duplicates.
- Classify documents by sensitivity level.
- Attach ACL, tenant, source, and expiration metadata.
- Never index credentials, secrets, or configuration files containing tokens.
- Establish retention and deletion workflows across documents, chunks, and vectors.

### 8.2. Retrieval

When retrieving:

- Apply ACL/tenant filters before inserting chunks into prompts.
- Retrieve only the necessary number of chunks.
- Reduce metadata to fields the model needs.
- Redact PII inside excerpts if not needed to answer.
- Retain internal source IDs so the backend generates citations after verifying permissions.
- Never send an entire document when only one small section is relevant.

For example, the model can receive `[DOC_1]` alongside the relevant policy excerpt. The backend keeps the mapping from `[DOC_1]` to the real document ID and generates links/citations after confirming the user has read access to that source.

### 8.3. Access Permissions Must Be Checked Before the Prompt

Never rely on prompts like "use only documents the user has permission to view". The model is not an authorization engine. The retrieval layer must filter documents by principal/tenant before constructing context.

## 9. Minimizing Data in Tool Calling and MCP

Tool calling lets the model ask the application to read data or perform operations. Tool schemas, arguments, and results can all expose data.

Design tools following these principles:

- Expose only tools required for the use case.
- Keep parameter descriptions minimal and free of secrets.
- Use references instead of sensitive IDs whenever possible.
- Have the backend verify permissions and validate arguments.
- Have tools return summaries or required fields rather than entire database rows.
- Strip unrelated PII from tool results before passing them back to the model.
- Cap record counts, execution time, and payload size.

For MCP, apply the same principles to tools, resources, and prompts from servers. Capability discovery does not mean every capability or entire resource must enter the model context. Connect only to approved servers and scope permissions to the task.

Example: an order lookup tool returns only `status` and `estimatedDelivery`; email, address, and payment references stay inside the business system. If an email must be sent, a separate tool executes the action after the backend verifies the recipient.

## 10. Multimodal Data Also Needs Minimization

Images, audio, and video can contain data invisible in plain text:

| Data Type | Potentially Exposed Info | Safeguards |
|---|---|---|
| Images | EXIF/GPS, faces, license plates, screens, background documents | Strip unnecessary metadata, crop relevant regions, blur out-of-scope content |
| Audio | Names, phone numbers, voices, background speech, meeting details | Trim relevant segments, filter transcripts, limit duration |
| Video | Faces, locations, license plates, screens, and background audio | Select needed frames, downscale resolution, mute unused tracks |
| Scanned PDFs/documents | Signatures, account numbers, author metadata, hidden text | Extract needed portions, inspect metadata and apply redaction |

Never send full media files if only a cropped region or short audio clip is needed. For images, strip EXIF and metadata before sending. For audio/video, cap duration and select only required tracks.

Audio transcripts can still contain PII. Run a sanitizer over transcripts before placing them into prompts or Memory if identifying details are not needed for the task.

## 11. Streaming: Sent Data Cannot Be Recalled

With streaming, each chunk can reach the client as soon as the model generates it. If a chunk contains sensitive data, stopping the stream afterward does not recall what was already transmitted.

Considerations:

- Stream content only to authenticated, authorized clients.
- Never stream prompts, tool arguments, provider metadata, or internal reasoning.
- Avoid logging raw chunks by default.
- If DLP/output validation is needed before display, buffer part or all of the output before sending.
- For high-risk content, use structured output or wait for the complete response and validate before returning.
- If a violation is detected mid-stream, halt further transmission and log an incident; never assume already-sent data can be erased.

Streaming reduces latency but trades off the ability to inspect the full output prior to delivery. Choose response delivery modes based on sensitivity and the impact of potential disclosure.

## 12. Output Minimization and Leak Prevention

Models can repeat PII from prompts, Memory, RAG, or tool results. Before storing or returning output, the application should:

- Check outputs for secrets or out-of-purpose PII.
- Strip unnecessary internal fields from structured responses.
- Verify citation/source IDs and access permissions.
- Avoid returning raw tool results when a brief explanation suffices.
- Prevent the model from generating or revealing credentials.
- Apply risk-appropriate DLP/output policies.

If the model needs to draft an email, request only the email body/subject. The backend adds the recipient address after checking permissions and required consent. If the model needs to analyze a record, return only the conclusion needed by the user without attaching out-of-scope source data.

Never rely on output filters as the sole safeguard. If a secret was placed into a prompt, the model may still leak it despite instructions not to. The best defense is keeping secrets out of context from the start.

## 13. Logging, Tracing, and Metrics Must Not Become Data Copies

Logs and traces are often shipped to multiple systems. Logging full prompts and responses turns observability pipelines into a secondary sensitive data store.

Prefer logging minimal metadata:

- Request ID and task category.
- Model/provider and configuration version.
- Processing latency and token/usage counts as needed.
- Policy check outcome (pass/blocked) and count of redacted fields.
- Error category and status.
- Pseudonymized tool names or document references where needed.

Avoid logging:

- API keys, access tokens, refresh tokens, passwords.
- Raw prompts and full responses by default.
- Transcripts, images, audio, or file contents.
- Detailed PII and business data unnecessary for diagnostics.
- Mapping tables from pseudonyms back to real identities.

If sample content must be captured for debugging, require a documented purpose, access controls, redaction, retention limits, and approval. Never use request IDs, user IDs, or emails as high-cardinality metric labels.

## 14. Retention, Deletion, and Access Control

Data minimization goes beyond shrinking prompts. Stored data also needs a clear lifecycle.

| Data Store | Questions to Answer |
|---|---|
| Conversation Memory | How long is it kept? Who can read it? Deleted per conversation or per user? |
| RAG sources and chunks | Does deleting the source document remove all chunks, embeddings, and related caches? |
| Pseudonym mappings | Who can reverse-map? When do mappings expire? |
| Provider requests/responses | How long does the provider retain them and under what terms? |
| Application logs/traces | Is redaction applied? What are retention and access controls? |
| Generated outputs | Do they contain personal data or secrets copied from sources? |
| Backups | Do deletions apply immediately or follow backup expiration cycles? |

Configure retention based on purpose and applicable legal/contractual requirements. Never default to keeping all data indefinitely for "AI improvement".

Deletion workflows must account for copies in databases, caches, vector indexes, object storage, logs, and backups within system capabilities. Clarify which records can be hard-deleted immediately, which require tombstones, and when backups expire.

## 15. Reviewing Providers and External Data Flows

Before sending data to a model provider, understand:

- Which provider and model receive the request.
- Data processing region and storage location.
- Whether the provider retains prompts/responses and for how long.
- Whether and under what terms data is used for training or service improvement.
- Whether retention controls, zero data retention, or enterprise policies are available.
- Which subprocessors and intermediary services may receive data.
- What data is transmitted when tracing or gateway logging is enabled.

Never assume all providers share the same policy. Review terms, account settings, and contracts for your specific deployment. If you cannot verify whether a provider is permitted to receive a data type, minimize or withhold that data until a proper decision is made.

## 16. Testing Data Minimization

Tests must confirm permitted data passes through and excluded data never appears at any boundary.

### 16.1. Unit Testing Sanitizers and Mappers

Use fake data with clear markers:

~~~java
@Test
void removesEmailAndPhoneFromPromptInput() {
    String input =
        "Contact customer test-person@example.invalid via 0900000000";

    SanitizedText result = sanitizer.sanitize(input);

    assertThat(result.value())
        .doesNotContain("test-person@example.invalid")
        .doesNotContain("0900000000")
        .contains("[EMAIL_REDACTED]")
        .contains("[PHONE_REDACTED]");
}
~~~

Mapper tests should verify the AI context excludes fields outside the allowlist:

~~~java
@Test
void orderContextContainsOnlyRequiredFields() {
    OrderAiContext context = mapper.toAiContext(order, "order-ref-1");

    assertThat(context.orderReference()).isEqualTo("order-ref-1");
    assertThat(context.status()).isEqualTo("IN_TRANSIT");
    assertThat(context.estimatedDelivery()).isEqualTo(expectedDate);
    // DTO contains no name, email, phone number, or payment reference.
}
~~~

### 16.2. Checking Provider Boundaries

Mock `ChatModel` or `ChatClient` in service tests and capture the outgoing prompt. Use unique markers for emails, dummy tokens, addresses, and account numbers; assert that sensitive markers never appear in the prompt.

Also verify:

- Prompts after assembling system/user/context messages.
- Memory messages prior to persistence.
- RAG chunks after ACL filtering and redaction.
- Tool arguments and tool results.
- Log/trace test sinks.
- Outputs prior to storage or client delivery.

### 16.3. Integration and Red-Team Testing

Build synthetic datasets covering:

- Emails, phone numbers, and addresses in varied formats.
- Dummy secrets matching real credential patterns.
- PII embedded in free-form prose, files, and transcripts.
- Prompt injection payloads attempting to extract context.
- RAG documents belonging to other tenants.
- Tool results containing out-of-allowlist fields.

Measure false positives and false negatives. Never use real customer data in tests if synthetic data satisfies the goal.

## 17. Common Pitfalls

| Practice | Risk | Improvement |
|---|---|---|
| Serializing full entities into prompts | Sends excess PII, secrets, and internal fields | Create allowlist-based AI context DTOs |
| Stripping emails with regex only | Misses many PII/secret formats | Use domain detectors and test false negatives |
| Replacing names with IDs while keeping mappings in prompts | Model can still identify or reverse-map | Keep mapping tables strictly on the backend |
| Using Memory to store credentials | Secrets persist in conversation history | Use a secret manager |
| Inserting full RAG documents into prompts | Data leakage and inflated tokens/cost | Use ACLs, chunking, top-k, and redaction |
| Returning full database rows from tools | Model receives out-of-purpose data | Return minimal tool projections |
| Logging raw prompts for debugging | Duplicates PII/secrets in observability stores | Log metadata and redacted samples |
| Streaming every token immediately | Cannot recall already-sent data | Choose buffering/DLP based on risk level |
| Filtering outputs only | Secrets may already have leaked via prompts/providers | Prevent unnecessary data from entering at the source |
| Retaining all data indefinitely | Amplifies blast radius during incidents | Enforce purpose-driven retention and deletion |

## 18. Hands-on Exercise

Build an order-status explanation endpoint using Spring AI:

1. Define the purpose: explain status and ETA.
2. List fields needed by the backend vs. fields actually needed by the model.
3. Create `OrderAiContext` containing only reference code, status, and ETA.
4. Check order access permissions before building the context.
5. Sanitize free-form questions to strip emails, phone numbers, and dummy secrets.
6. Send the minimal context through `ChatClient`.
7. Do not persist raw prompts into Memory; if history is needed, store only the filtered version.
8. If using RAG, apply ACL filters and inject only relevant policy excerpts into the prompt.
9. If using tools, return only allowlisted fields and never pass credentials in arguments.
10. Log request ID, model, latency, and redacted field count; never log raw prompts.
11. Write tests capturing prompts and asserting sensitive markers never appear.
12. Configure retention for memory, outputs, and logs.

Extend the exercise with an email-sending request: the model drafts only subject/body; the backend fetches the recipient address from an authoritative system, checks permissions, and requires confirmation before sending.

## 19. Key Takeaways

- Pass the model only data required for the specific task; never serialize full business entities.
- Build allowlist-based AI context DTOs and verify permissions on the backend before constructing prompts.
- Redaction removes values; masking keeps a partial portion; pseudonymization replaces identifiers with aliases that remain re-mappable.
- Pseudonymization is not synonymous with anonymization.
- Regex detects only simple patterns; combine DLP/domain rules with thorough testing.
- Secrets/credentials belong on the backend or in a secret manager—never in prompts, Memory, RAG, tool arguments, or logs.
- Apply minimization across Memory, RAG, Tool Calling, MCP, audio, images, and video.
- Streaming can transmit data before full output inspection; choose buffering according to risk.
- Logs/traces are also data stores; prefer minimal metadata and redaction.
- Establish retention, access control, and deletion across all data copies.
- Test at boundaries to prove sensitive data does not leave the application beyond its intended purpose.

## References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Multimodality](https://docs.spring.io/spring-ai/reference/api/multimodality.html)
