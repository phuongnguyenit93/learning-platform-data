# Inspecting the Final Prompt Without Leaking Sensitive Content

In a Spring AI RAG application, the prompt sent to the model typically contains the user's question, system instructions, and retrieved document passages. These components may carry personal data, customer details, internal source code, operational secrets, or content restricted to specific user groups. When investigating why the model gave a wrong answer, development teams often want to inspect the final prompt. Writing the raw prompt to logs or traces can turn diagnostic tooling into a data leak channel.

The goal of safe prompt inspection is to verify structure, context provenance, template version, token limits, and security conditions without storing sensitive content in readable form. You can inspect full content in unit tests using synthetic data, whereas production environments should favor metadata, metrics, and traces minimized or redacted according to policy.

## 1. Where Is the Final Prompt Assembled?

In Spring AI, initial content from `ChatClient` can be modified further by advisors. With RAG, advisors may rewrite queries, retrieve `Document`s, enrich context, add instructions, or mutate messages before calling `ChatModel`. Therefore, the text passed to `.user(...)` is not necessarily the final prompt received by the provider.

```mermaid
flowchart LR
    A[User request] --> B[ChatClient prompt]
    B --> C[Advisor chain]
    C --> D[Query transformation]
    D --> E[Document retrieval]
    E --> F[Context augmentation]
    F --> G[Final Prompt]
    G --> H[ChatModel / provider]
    H --> I[Response]
```

To inspect the prompt actually being sent, observe at the final boundary right before the model call, after all advisors have finished. Observing too early only shows the input prompt; observing too late at the HTTP layer risks exposing serialized payloads alongside headers or credentials.

In tests, you can replace `ChatModel` with a mock or fake to capture the `Prompt` passed by `ChatClient` to the model. At runtime, if custom instrumentation is needed, place a decorator at the final `ChatModel` boundary or use Spring AI observations. Never place an observation advisor at an arbitrary position and assume it sees all changes made by downstream advisors.

## 2. Identifying Sensitive Data Types in a Prompt

A RAG prompt can hold many types of data. Classify them before deciding which fields may be recorded.

| Component | Data That May Appear | How to Handle in Observability |
|---|---|---|
| System message | Internal instructions, policies, prompt structure, or product IP | Record template ID/version; do not log verbatim unless authorized |
| User message | Questions, names, emails, order IDs, account details | Record length, request type, and trace ID; mask or strip content |
| Retrieved context | Internal docs, contracts, customer records, source code | Record count, pseudonymized source IDs, version, and retrieval score; never log text |
| Tool call | Tool names, parameters, outputs from external systems | Allowlist tool names; filter parameters and outputs per schema |
| Multimodal content | Images, audio, attachments, or reference payloads | Record MIME type, size, and count; never log base64 or binary data |
| Model response | Answer that may echo sensitive context data | Apply data policy to responses just like prompts; never assume responses are safe |

Classify both user-submitted data and data fetched from the knowledge base. An internal document remains sensitive data even after being embedded and retrieved successfully. Just because the model must read content to answer does not mean logs, traces, or dashboards need to store that content.

## 3. Separating Prompt Inspection from Logging Prompt Content

Three distinct goals are frequently conflated:

1. **Structural testing:** verifying message roles, templates, placeholders, document order, source references, and token limits.
2. **Operational observability:** knowing which model a request used, how many messages and documents were included, latency, token usage, and whether errors or fallbacks occurred.
3. **Retaining content for investigation:** keeping readable prompts or partial content to analyze specific incidents.

The first two goals can usually be met with synthetic fixtures and metadata. The third goal requires a dedicated policy: purpose limitation, data classification, access controls, retention period, encryption, access auditing, and deletion workflows. Never enable full prompt logging simply because a dashboard lacks information.

A safe observation event can include:

| Field | Example | Purpose |
|---|---|---|
| `trace_id` | Request trace ID | Correlates spans within a single execution |
| `prompt_template_id` | `rag-answer-v4` | Identifies the template used |
| `prompt_template_version` | `4.2.1` | Compares prompt revisions |
| `model_provider`, `model_id` | Provider and model names | Identifies generation configuration |
| `message_count` | `4` | Checks message count |
| `role_counts` | `system=1,user=1,tool=2` | Verifies role structure |
| `retrieved_document_count` | `5` | Shows how many documents entered context |
| `source_refs` | Pseudonymized document IDs | Traces provenance without storing text |
| `estimated_input_tokens` | `2,450` | Monitors prompt budget |
| `prompt_bytes` | `11,820` | Tracks approximate payload size |
| `redaction_status` | `APPLIED` | Confirms data filtering step ran |
| `duration_ms` | `840` | Tracks latency |

These fields are usually enough to diagnose missing context, wrong templates, oversized prompts, or wrong models without recording questions or full document text.

## 4. Structural Verification with Prompt in Unit Tests

In unit tests, use mock data and capture the `Prompt` at the `ChatModel` call. You can verify roles, message counts, fixture contents, source labels, and required instructions. Because the data is synthetic, tests can inspect detailed content without exposing production data.

Example test skeleton with Mockito:

```java
@Test
void finalPromptContainsQuestionAndRetrievedEvidence() {
    ArgumentCaptor<Prompt> promptCaptor =
        ArgumentCaptor.forClass(Prompt.class);

    // chatClient is configured with a mock ChatModel and RAG advisor.
    // Stub ChatModel.call(Prompt) to return a mock ChatResponse.
    chatClient.prompt()
        .user("What are the deployment conditions?")
        .call()
        .content();

    verify(chatModel).call(promptCaptor.capture());
    Prompt finalPrompt = promptCaptor.getValue();

    assertThat(finalPrompt.getInstructions())
        .anySatisfy(message ->
            assertThat(message.getText())
                .contains("What are the deployment conditions?"));
    assertThat(finalPrompt.getInstructions())
        .anySatisfy(message ->
            assertThat(message.getText())
                .contains("Readiness probe must succeed"));
}
```

This is an illustrative skeleton; the test must configure the mock `ChatModel` to return a valid `ChatResponse` for your Spring AI version and configure the retriever to return deterministic fixtures. Depending on the `ChatClient` and advisors, messages may be represented as system, user, or tool messages; inspect roles alongside content in the appropriate message rather than assuming the entire prompt sits in one string.

Other useful assertions:

- Expected system instructions and template version are present.
- Questions were rewritten or compressed according to tested rules.
- Context contains the fixture's exact source references and no out-of-scope documents.
- Content is preserved intact for code blocks, tables, or critical identifiers.
- Total estimated tokens fit within the configured budget.
- When retrieval is empty, the prompt follows the empty-context policy.

Unit tests should not print `finalPrompt` to the console on failure. Assertion messages should also avoid printing full actual values if fixtures might contain sensitive data in shared environments.

## 5. Using Canary Data to Detect Leaks

One way to test the redaction pipeline is to inject recognizable fake values, invoke the RAG flow, and verify they never appear in logs, traces, or audit events.

Example fixture with fake strings:

```text
CANARY_EMAIL=qa-user-482@example.test
CANARY_TOKEN=TEST_ONLY_SECRET_7f31a9
CANARY_ACCOUNT=ACCOUNT-TEST-00482
```

Tests can verify:

1. Canary content appears in the input fixture and model prompt if required by business behavior.
2. Audit records contain only allowlisted fields or masked values.
3. Application logs, trace exporters, and mock HTTP recorders never contain raw canary strings.
4. Exceptions and error-branch logs do not contain request payloads either.
5. Redaction does not alter the actual prompt sent to the model when the goal is strictly log masking.

Canary values must be synthetic—never use real emails, tokens, or account IDs. Place fake values in multiple locations: user messages, retrieved documents, tool arguments, and responses to verify every path.

## 6. Safe Redaction Before Creating Logs or Traces

If you need to retain partial details for investigation, build a dedicated observation projection (*safe projection*) before serializing. Never mutate the `Prompt` being sent to the model just to redact logs; doing so changes application behavior.

The workflow should be:

1. Select allowed fields using an allowlist.
2. Extract a copy or observation structure from `Prompt`, holding no mutable references.
3. Apply classifiers and redactors to allowed text fields.
4. Strip unnecessary fields, especially secrets, document bodies, and tool arguments.
5. Validate size, schema, and redaction status.
6. Only then emit the event to logs, tracing, or audit storage.

Prefer an allowlist: log only explicitly approved fields. A denylist based on field names like `password`, `token`, or `email` easily misses sensitive data under other names or inside free-form text.

Example of a safe event constructed from a prompt:

```java
record SafePromptEvent(
    String traceId,
    String templateId,
    String modelId,
    int messageCount,
    Map<String, Integer> roleCounts,
    int retrievedDocumentCount,
    List<String> sourceRefs,
    Integer estimatedInputTokens,
    int promptCharacterCount,
    String redactionStatus
) {}
```

This event has no `promptText`, `messageContent`, or `documentText` fields. When content inspection is needed, use synthetic test fixtures or a separate approved investigation workflow. Avoid placing partially masked content in metric labels because labels are retained long-term, widely indexed, and can cause explosive cardinality.

### Do not rely on regex alone

Regex helps catch obvious patterns like emails or certain token formats, yet cannot detect every kind of personal data or secret. Secrets can appear inside URLs, nested JSON, code blocks, natural sentences, or metadata fields. Combine schema-aware redaction, secret scanners, and DLP/classifiers tailored to your organization's data types.

If partial content must be retained, replace sensitive spans with typed placeholders like `[REDACTED_EMAIL]` or `[REDACTED_SECRET]`. Never record raw values in exceptions or debug fields. For values guessable from a small value space, plain hashing does not anonymize; if you need to correlate identical values across events, consider HMAC with managed, rotated keys, while still treating the output as linkable data.

## 7. Observability with Spring AI and Micrometer

Spring AI integrates observability via Micrometer Observation to record activity across `ChatClient`, `ChatModel`, embedding models, and vector stores. These observations track call counts, durations, models, and token usage without logging raw prompts yourself.

When configuring tracing and metrics:

- Use trace/span IDs to correlate retrieval, augmentation, and chat model steps.
- Track model/provider, processing duration, error status, and token usage if returned by the provider.
- Enable options that attach prompt, completion, query, or document contents to observations only with explicit data governance approval.
- Verify defaults for your exact Spring AI version; do not assume every release shares identical property names or defaults.
- Audit exporters, collectors, and backends as well, because any field emitted by the application may persist in external observability systems.

Some Spring AI releases provide options to include prompt/completion or query/document content in observations. Verify configuration names and impact scope against your release documentation before enabling or disabling them. Disabling content in an observation does not automatically disable HTTP wire logging, provider SDK logs, proxy debug logs, or custom application logging.

### Distinguishing metrics, traces, and audits

| Channel | Store | Avoid Storing |
|---|---|---|
| Metrics | Request counts, latency, tokens, errors, document counts, empty-context rate | Prompt text, direct user IDs, source text, or high-cardinality labels |
| Traces | Trace ID, model, template version, processing steps, counts, and statuses | Full messages, documents, tool arguments, or image payloads |
| Application logs | Structured events, error codes, request IDs, redaction status | Request/response bodies and exceptions holding sensitive payloads |
| Audit store | Who performed what action, when, on which resource, and outcome | Prompt content unless required for audit purposes |
| Test artifacts | Synthetic fixtures and controlled snapshots | Unapproved production prompts or responses |

Metrics should use low-cardinality labels such as `provider`, `model_family`, `operation`, and `status`. Never use prompt hashes, user IDs, document IDs, or questions as metric labels; those can generate millions of time series.

## 8. Inspecting at the Final ChatModel Boundary

When you need to verify the exact prompt received by the model, you can place a `ChatModel` decorator on the outermost boundary. The decorator receives `Prompt`, emits a safe metadata event, and forwards the original prompt untouched to the delegate. The code below is an architectural skeleton; exact signatures and delegated methods must match the `ChatModel` interface of your Spring AI version.

```java
final class ObservedChatModel implements ChatModel {

    private final ChatModel delegate;
    private final SafePromptAudit audit;

    ObservedChatModel(ChatModel delegate, SafePromptAudit audit) {
        this.delegate = delegate;
        this.audit = audit;
    }

    @Override
    public ChatResponse call(Prompt prompt) {
        audit.record(prompt);
        return delegate.call(prompt);
    }

    @Override
    public Flux<ChatResponse> stream(Prompt prompt) {
        audit.record(prompt);
        return delegate.stream(prompt);
    }
}
```

`SafePromptAudit` must extract only allowlisted metadata. Never call `prompt.toString()`, never store `Message.getText()`, and never serialize the whole object. For streaming, emit a single event when the request starts; do not log individual tokens or response chunks unless backed by a dedicated purpose and policy.

The decorator must sit in the right place in the dependency graph: the advisor chain uses the decorator as the final model, while the decorator delegates to the real provider model. If instrumenting an inner model behind another wrapper or adapter, verify the prompt is already in its final form. Also ensure no infinite loop occurs if the decorator is used inside an auxiliary client dedicated to query transformation.

If a custom decorator is unnecessary, use built-in observation hooks or instrumentation. Either way, the principle remains: observe after the prompt is fully assembled and emit only a safe projection.

## 9. Preventing HTTP or SDK Logs from Leaking Payloads

Even when the application avoids logging prompts, payloads can still be logged at the HTTP client, SDK, reverse proxy, or API gateway layer. Enabling debug wire logging can record request bodies containing system prompts, user content, retrieved context, tool calls, and responses.

Before deployment, verify:

- HTTP client body logging is disabled in production.
- Provider SDK debug modes that dump request/response payloads are disabled.
- Reverse proxies, gateways, and service meshes do not log bodies or headers containing credentials.
- Exception handlers do not embed full request objects into error messages or structured fields.
- Retry middleware does not re-log payloads on every attempt.
- APM agents do not auto-capture request bodies or sensitive local variables.
- Crash dumps and heap dumps are protected because prompts may remain in memory.

API keys, bearer tokens, and credentials must be masked or stripped from header logs. If a provider returns an error message echoing part of the request, scrub it before logging. Never assume disabling logs in Spring AI automatically secures every lower network layer.

## 10. Maintaining Debuggability via Metadata and Fingerprints

Even without storing raw prompts, teams can diagnose many failures using structured metadata:

- `prompt_template_id` and version to identify which prompt ran.
- `retrieval_policy_version` to know which filters and `topK` were applied.
- Pseudonymized source reference lists and versions to identify selected documents.
- Message counts per role, document counts, token counts, and context size.
- Model/provider, generation parameters, and provider status.
- Outcomes of redaction, fallbacks, validation, and citation verification.

If you need to detect two prompts with identical structure without storing content, compute a fingerprint via HMAC over a canonicalized representation. Never use plain hashing for prompts with predictable inputs: anyone reading logs could run a dictionary attack to infer contents. HMAC requires keys managed outside logs, with access controls and a rotation schedule. Fingerprints remain linkable across events, so retain them only when genuinely needed.

Never put fingerprints or source references into metric labels. Store them in restricted-access traces or audit records subject to retention policies.

## 11. Retention and Access Policies for Observability Data

Observability data is commonly replicated across many systems: application agents, collectors, tracing backends, dashboards, alerting systems, and long-term archives. Policies must cover the entire chain.

A practical policy should define:

1. **Purpose:** which data is needed for operations, security, audits, or quality evaluation.
2. **Classification:** which fields are public, internal, confidential, or personal data.
3. **Minimization:** collect only fields required to answer operational questions.
4. **Access control:** who can view traces, audit records, and redacted data.
5. **Retention:** retention durations per data type and organizational requirements.
6. **Encryption:** protect data in transit and at rest.
7. **Deletion:** propagate deletion requests across collectors, backends, and backups per policy.
8. **Auditing:** log who accesses or exports sensitive observability data.

Do not apply one blanket retention window to every data category. Aggregated metrics may need longer retention than debugging traces; audit events may carry different retention rules from technical traces. If the organization permits storing partially masked content, specify explicitly who approves access, request scope, access expiration, and post-investigation deletion.

## 12. Testing Redaction End-to-End

Testing redaction on a single helper is insufficient. Content can still leak through another logger, another exporter, or an untested error branch.

| Scenario | What to Verify |
|---|---|
| Successful request | Logs and traces contain only allowlisted fields |
| Retriever returns doc with canary secret | Source text does not appear in observations |
| Tool call contains fake token | Tool arguments are masked or stripped |
| Model timeout | Exception does not contain prompt or HTTP body |
| Provider retry | Retries do not log raw payloads |
| Streaming response | No per-token or chunk content logging |
| Redactor failure | System fails closed: drops content event while logging a safe error status |
| Exporter failure | Fallback logger does not print prompt or request objects |
| Metric scrape | No label contains prompts, emails, user IDs, or source text |
| Trace export | No attribute or event contains sensitive content |

For sensitive paths, if redaction fails, strip the content from the event rather than emitting an unredacted copy. You can still record `redaction_status=FAILED` and a data-free error code. For non-mandatory telemetry, drop the event and increment a safe error counter to avoid disrupting business requests; if auditing is mandatory, apply the fail-closed policy designed for that workflow. Never let a failing redaction tool become an excuse to log raw prompts for debugging.

## 13. Example Safe Prompt Inspection Workflow

An implementation workflow can be structured as follows:

```mermaid
flowchart TD
    A[Prompt after advisor chain] --> B[ChatModel boundary]
    B --> C[SafePromptSnapshot]
    C --> D[Allowlist metadata]
    D --> E[Redaction and validation]
    E --> F{Valid?}
    F -->|Yes| G[Metrics / Trace / Audit]
    F -->|No| H[Record redaction failure status only]
    B --> I[Provider ChatModel]
```

Pseudocode for the audit class:

```java
public final class SafePromptAudit {

    private final PromptEventSink sink;
    private final PromptMetadataExtractor extractor;

    public void record(Prompt prompt) {
        try {
            SafePromptEvent event = extractor.extractAllowedFields(prompt);
            sink.publish(event);
        }
        catch (RuntimeException ex) {
            sink.publish(PromptAuditFailure.safeEvent(
                "PROMPT_METADATA_EXTRACTION_FAILED"
            ));
        }
    }
}
```

`PromptMetadataExtractor` must never return message text, document bodies, tool arguments, or multimodal payloads. `PromptEventSink` should accept a strongly typed data structure rather than an arbitrary `Object`. In production code, avoid catching errors and logging `ex.getMessage()` if the message could contain request contents; log only controlled error codes and correlation IDs.

The live execution path sends the untouched `Prompt` to the model; `SafePromptAudit` receives only a metadata projection. If the organization requires redacting content *before* sending to the provider, that is a separate data-processing step in the pipeline, which must be tested for semantic impact and not confused with log-only redaction.

## 14. Common Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Logs contain questions and retrieved docs | Logging `Prompt.toString()` or `Message.getText()` | Replace with a safe projection containing only allowlisted metadata |
| Traces contain prompts despite clean app logs | Observation includes content or exporter auto-captures | Check Spring AI, Micrometer, and backend exporter settings |
| HTTP debug logs expose request bodies | Wire logging or SDK debug enabled | Disable body logging and scrub headers/payloads at network layer |
| Redaction misses secrets in JSON or code | Relying only on regex over flat strings | Use schema-aware redaction, secret scanners, and canary fixtures |
| Metric cardinality spikes | Using user IDs, document IDs, or prompt hashes as labels | Move identifiers into access-controlled traces or audits |
| Cannot identify prompt version | Logged only model ID without template version | Attach template ID/version and retrieval policy version |
| Failing tests print entire prompts | Assertions or test loggers dump actual values | Use synthetic fixtures and payload-free assertion messages |
| Actual prompt differs from observed prompt | Instrumentation placed before final advisor | Observe at `ChatModel` boundary after the advisor chain |
| Redactor fails yet payload still gets logged | Fail-open event handling | Fail closed on content; record only safe error codes |

## 15. Implementation Workflow in Spring AI RAG Applications

First, inventory the data types that can appear in system messages, user messages, context, tool calls, and responses. Define observability goals and the minimum required metadata fields. Then attach template ID/version and retrieval policy version so every request can be explained without storing raw prompts.

In tests, use a mock `ChatModel` to capture prompts after the advisor chain and verify roles, templates, evidence, filters, and token budgets using synthetic fixtures. Add canary tests scanning logs, traces, exporters, and error branches. At runtime, use Micrometer Observation or a model-boundary decorator to emit safe projections; disable any wire logging or SDK debug settings capable of recording payloads.

Finally, verify retention and access controls across the entire observability stack. Open a prompt-content retention workflow only for concrete investigative needs, with classified data, formal approval, masking, encryption, auditing, and enforced deletion deadlines. This approach still gives teams visibility into how final prompts are built while preventing logs and traces from becoming a shadow copy of sensitive repositories.

## References

- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI Reference — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI API — ChatModel](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/model/ChatModel.html)
- [Micrometer Observation Documentation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [OpenTelemetry — Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/)
