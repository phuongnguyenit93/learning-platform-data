# Comparing Content Logging Configurations and Data Protection Defaults

An operations team enables tracing to investigate why RAG is returning wrong answers. Latency and token usage dashboards work fine, yet logs unexpectedly contain prompts with customer emails, vector search results with internal contract excerpts, and tool results with order IDs. Another team upgrades Spring AI and can no longer find prompts in traces because content observation moved to logging handlers.

This lesson guides you through **comparing content logging configurations and data protection defaults when upgrading Spring AI**. We will identify which data is observed, which properties enable logging prompt/completion/tool/vector/audio content, how legacy property names changed, the difference between logs and spans, and how to design redaction, access control, retention, and tests to prevent sensitive data leakage through telemetry.

This lesson belongs to the **Upgrades** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI applications using datasets, relevancy, fact checking, and testing RAG/tool workflows; while measuring metrics, traces, cost, and latency across prompt, model, and pipeline versions. The data needed for debugging can simultaneously contain personal information, business secrets, or user-supplied content, so observability configuration must be governed as part of data governance.

> **Default rule:** measure duration, call counts, token usage, and outcomes; log raw content only with a specific purpose, bounded scope, redaction, and clear retention limits. Spring AI properties are content-logging switches, not automatic data classification or masking mechanisms.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish observation metadata from raw prompts, completions, tool arguments/results, and vector documents.
2. List content-logging properties along with their default values in Spring AI 2.1.
3. Map legacy `include-*` names to the new `log-*` names.
4. Distinguish content written to application logs from attributes exported on trace spans.
5. Understand the limits of data-protection defaults and which fields can still appear in traces.
6. Create YAML configurations that keep content logging disabled.
7. Design narrowly scoped, short-lived debug profiles.
8. Apply data minimization, redaction, access control, and retention to logs/traces.
9. Test that raw content does not appear unexpectedly after upgrading.
10. Build a migration checklist for each release line.

## 2. Distinguishing Metadata and Raw Content

Observability does not require storing full request/response payloads. An operation can be monitored effectively with metadata without storing user text or business records.

| Data Category | Examples | Purpose | Common Risks |
|---|---|---|---|
| **Operation metadata** | operation name, provider, model, duration, outcome | Measure latency, throughput, errors | Generally lower risk than raw content, though combining many tags can still be identifying |
| **Prompt content** | system/user messages, retrieved context, instructions | Debug prompt construction | PII, secrets, internal instructions, customer data |
| **Completion content** | generated answer, structured output, reasoning-like fields if returned by provider | Debug output quality | PII, fabricated data, toxic or confidential content |
| **Tool arguments** | order ID, email, account reference, search filters | Debug tool routing/arguments | Business identifiers, credentials, personal data |
| **Tool result** | customer record, ticket, payment status | Debug tool response | Business records and personal information |
| **Vector query/response** | search query, metadata filter, retrieved documents | Debug retrieval | Internal documents, user queries, document access leakage |
| **Image/audio text** | image prompt, TTS input, transcription transcript | Debug multimodal pipelines | Private content, voice data, health/financial or personal data |

A trace containing only operation, model, duration, and token usage is still valuable for operational diagnostics. Raw content is only needed for targeted quality investigations and should follow a separate, controlled flow.

### 2.1. Do Not Confuse Token Usage with Prompt Logging

`gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.total_tokens`, and the metric `gen_ai.client.token.usage` are usage counters. They do not require storing prompt text to count tokens when the provider supplies usage metadata.

Therefore, you can track cost and consumption while keeping `log-prompt=false` and `log-completion=false`.

### 2.2. Trace IDs Do Not Anonymize Data

A trace ID links logs, spans, and services within a single request. It does not mask content, replace pseudonymization, or reduce required access controls.

If logs contain emails or sensitive tool results, attaching a trace ID merely allows authorized readers to locate that data faster.

## 3. Content Logging Property Matrix in Spring AI 2.1

The properties below are published in the Spring AI 2.1.0 documentation. All default values are `false`.

| Content Type | Property | What Is Logged/Exported | Default |
|---|---|---|---|
| ChatClient prompt | `spring.ai.chat.client.observations.log-prompt` | Prompt at the ChatClient boundary | `false` |
| ChatClient completion | `spring.ai.chat.client.observations.log-completion` | Completion at the ChatClient boundary | `false` |
| ChatModel prompt | `spring.ai.chat.observations.log-prompt` | Prompt at the ChatModel boundary | `false` |
| ChatModel completion | `spring.ai.chat.observations.log-completion` | Completion at the ChatModel boundary | `false` |
| Chat error logging | `spring.ai.chat.observations.include-error-logging` | Error logging within observations | `false` |
| Tool arguments and result | `spring.ai.tools.observations.include-content` | Tool call arguments and execution result as span attributes | `false` |
| Image prompt | `spring.ai.image.observations.log-prompt` | Text prompt sent to the image model | `false` |
| Vector search response | `spring.ai.vectorstore.observations.log-query-response` | Content of documents returned from vector queries | `false` |
| Text-to-speech input | `spring.ai.audio.speech.observations.log-text` | Text sent to the TTS model | `false` |
| Transcription output | `spring.ai.audio.transcription.observations.log-transcript` | Transcript returned from the transcription model | `false` |

These flags apply to different boundaries. For instance, enabling `spring.ai.chat.client.observations.log-prompt` does not enable prompt logging at `ChatModel`, and vice versa. Enable only the exact boundary you need to investigate.

### 3.1. ChatClient and ChatModel Are Two Distinct Layers

`ChatClient` is the application-level API, which may run advisors, memory, retrieval, and tool calling. `ChatModel` is the model invocation layer. The same content can pass through both boundaries.

If you enable prompt/completion logging at both layers, logs may record the same content across multiple observation boundaries. Pick the layer under investigation to avoid duplicate content and excessive storage volume.

### 3.2. Tool Content Is Exported as Span Attributes

The property `spring.ai.tools.observations.include-content` behaves differently from `log-*` properties: when enabled, tool arguments and results are attached to the observation as span attributes. Exporters can forward them to the trace backend.

Do not treat this property as an application-log-only flag. It increases data inside trace spans, and every collector, exporter, and backend receiving those spans becomes part of the governed data flow.

### 3.3. Audio Types Have Separate Defaults

- TTS input text can contain user-supplied content; `log-text` defaults to `false`.
- Transcription transcripts are personal data as noted by Spring AI; `log-transcript` defaults to `false`.
- Audio input streams are not read by observation handlers; Spring AI does not describe audio via file paths.
- Audio output returned from TTS is not exported according to the observability reference.

The fact that audio bytes are not read/exported does not mean transcripts or text sent to TTS are harmless. Both text forms have their own logging properties.

## 4. What Do Data Protection Defaults Actually Protect?

Spring AI describes prompt/completion, tool arguments/results, image prompts, vector responses, and audio text as potentially sensitive data; these contents are not exported by default.

This means that keeping the corresponding content flags `false` prevents documented handlers from actively logging or exporting that content. It does **not** mean the entire application telemetry is anonymized or data-free.

| Observation | Default/Behavior | What Else to Check |
|---|---|---|
| Chat prompt/completion | Content logging off | Custom handlers, log statements, provider SDK logs |
| Tool arguments/result | Not exported if `include-content=false` | Custom tool logging, HTTP client logging, exception messages |
| Tool definition schema/description | Separate high-cardinality span attributes | Whether schemas contain examples, field names, or internal descriptions |
| Tool call ID | Attribute identifying a single call | Do not turn into a metric label; check linkability to requests |
| Vector response documents | Response content logging off | `db.vector.query.content` and query filters are separate trace attributes |
| Vector query content | Listed as a high-cardinality trace key | Inspect actual spans; `log-query-response=false` is not a switch disabling query content |
| Model parameters | May be exported as attributes | Avoid embedding user info in custom option values |
| Token usage | Token count metadata | Can be combined with model/time/tenant tags to infer usage behavior |
| Application logs | Follows app logging config | Logback/Log4j appenders, stdout collectors, SIEM, and cloud log sinks |

### 4.1. Important Note on Vector Queries

Spring AI lists `db.vector.query.content` and `db.vector.query.filter` among the high-cardinality attributes of the vector store observation. The property `spring.ai.vectorstore.observations.log-query-response` controls logging response document contents; it is not documented as a blanket switch for query content or filters.

Therefore, if queries or filters contain PII, tenant identifiers, or internal questions, inspect the spans emitted on your exact version and provider. Do not assume `log-query-response=false` eliminates all query text.

### 4.2. Logging Paths Outside Spring AI Properties

Even when all content properties are `false`, raw content can still be logged by:

- Application code logging `Prompt`, `Message`, request/response objects, or tool arguments;
- Custom `ObservationHandler`, `SpanProcessor`, interceptors, or HTTP logging;
- Provider SDK logging at DEBUG level;
- Exception messages containing URLs, request bodies, or response bodies;
- Reverse proxies, API gateways, or service meshes;
- Frontend/backend debug logs and message broker tracing.

Spring AI defaults apply only to content instrumentation controlled by Spring AI. Surrounding layers must also be audited.

## 5. Property Name Changes During Upgrades

During the transition to Spring AI 1.0.0-RC1/GA, upgrade notes recorded moving content observation from tracing to logging and replacing content observation filters with tracing-aware logging handlers.

Renamed properties:

| Old Property | New Property |
|---|---|
| `spring.ai.chat.client.observations.include-prompt` | `spring.ai.chat.client.observations.log-prompt` |
| `spring.ai.chat.observations.include-prompt` | `spring.ai.chat.observations.log-prompt` |
| `spring.ai.chat.observations.include-completion` | `spring.ai.chat.observations.log-completion` |
| `spring.ai.image.observations.include-prompt` | `spring.ai.image.observations.log-prompt` |
| `spring.ai.vectorstore.observations.include-query-response` | `spring.ai.vectorstore.observations.log-query-response` |

Another legacy property:

| Old Property | Status |
|---|---|
| `spring.ai.chat.client.observations.include-input` | Deprecated, replaced by `spring.ai.chat.client.observations.log-prompt` |

The new properties use `log-*` names to clarify that content is written via logging. Upgrade notes also record:

- Content observation filters were replaced by logging handlers;
- `TracingAwareLoggingObservationHandler` was introduced so logs can correlate with traces when tracing is available;
- Event-based tracing for content was replaced by direct logging;
- Bridge dependency changed from `micrometer-tracing-bridge-otel` to `micrometer-tracing`;
- Java configuration fields such as `includePrompt` were renamed to `logPrompt`.

### 5.1. Do Not Mistakenly Rename Tool `include-content`

`spring.ai.tools.observations.include-content` is a dedicated property for tool arguments/results. Migration notes covering prompt, completion, and query response properties do not indicate an analogous rename for this property.

Do not change `include-content` to `log-content` on your own; the naming styles look similar, yet the current tool property remains `include-content`.

### 5.2. Observability Changes by Version

| Version Line | Behavior to Note |
|---|---|
| Before 1.0.0-RC1 | Some content properties still used `include-*` names; content observation relied on tracing filters |
| 1.0.0-RC1/1.0.x | Properties moved to `log-*`; content observation uses logging handlers; `include-input` marked deprecated in 1.0.9 reference |
| 2.0.x | Retains content logging model; tool content remains `include-content`; upgrade notes continue noting the logging handler refactor |
| 2.0.2 onward | Added observations for several TTS, transcription, and image models; content logging handlers remain off by default |
| 2.1.0 | Current reference lists chat/tool/image/vector/audio properties and `false` defaults as shown in Section 3 |

Starting in 2.0.2, TTS/transcription and Stability AI image models received observations in certain provider implementations. If your system previously lacked those spans, you may see additional operation metrics/traces after upgrading. Content still does not turn on automatically: content logging handlers are explicitly documented as off by default.

### 5.3. Auditing Legacy Configurations After Migration

Do not assume every old property remains supported as an alias. Search across `application*.yml`, `application*.properties`, Helm values, ConfigMaps, environment variables, and secret/config stores.

Example searching for legacy names in a repository:

~~~bash
rg -n "include-prompt|include-completion|include-query-response|include-input" .
~~~

Replace them with the new properties at the matching boundary and delete legacy entries after verifying startup/config binding. Do not keep both names expecting them to govern the same handler.

## 6. Safe Default Configuration

Explicit configuration helps reviewers verify that the application intentionally keeps raw content logging disabled rather than relying on implicit defaults.

Example `application.yml`:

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
    vectorstore:
      observations:
        log-query-response: false
    audio:
      speech:
        observations:
          log-text: false
      transcription:
        observations:
          log-transcript: false
~~~

This is an explicit configuration for the properties documented by Spring AI 2.1. If the application does not use `ImageModel`, TTS, `TranscriptionModel`, or `VectorStore`, those lines do not enable extra capabilities; they simply state the configuration policy for whichever components are present.

### 6.1. Enable Only in a Local Profile with Synthetic Data

When you need to inspect prompts for debugging, create a separate local profile and use samples without real data:

~~~yaml
# application-local.yml
spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: true
          log-completion: true
      observations:
        log-prompt: true
        log-completion: true
~~~

Never deploy this profile to production. Verify which profiles are active at runtime, as environment variables or deployment manifests can accidentally activate a local profile.

### 6.2. Enable Only One Boundary

If a bug lies in advisor prompt augmentation, you may need to inspect the ChatClient prompt. If it lies in the model adapter, you may need ChatModel prompt/completion. If it lies in tool mapping, you need arguments/results in the tool span.

Pick one boundary first, enable it in one test environment or instance using synthetic samples, verify the output, and turn it off again. Do not turn on all content flags at once just to "see what happens".

### 6.3. Do Not Use DEBUG as a Replacement for Content Policy

`logging.level.org.springframework.ai=DEBUG` increases log output from Spring AI operations. It neither replaces `log-*` properties nor acts as a redaction policy.

When enabling DEBUG, inspect actual logs to see what the SDK, framework, and custom components emit. Do not treat `false` content flags as a guarantee that no DEBUG logger can print raw content.
## 7. Logging and Tracing After Upgrading

A major change in Spring AI upgrade notes is moving content observation from tracing to logging:

- Content observation filters were replaced by logging handlers;
- Properties include-prompt, include-completion, and include-query-response changed to log-prompt, log-completion, and log-query-response;
- Spring AI added TracingAwareLoggingObservationHandler so logs carry trace context when tracing is available;
- Event-based tracing for content was replaced by direct logging.

### 7.1. Two Different Data Paths

| Configuration | Data Path | Typical Destination |
|---|---|---|
| spring.ai.chat.*.observations.log-* | Logging handler writes content | Application log appenders, stdout collectors, log backends |
| spring.ai.tools.observations.include-content=true | Content becomes span attributes | Tracing bridge, OTLP exporter, trace backend |
| Low-cardinality observation keys | Meter tags and span attributes | Metrics registry and trace backend |
| High-cardinality observation keys | Span attributes | Trace backend |

When tracing is active, the logging handler can attach trace information to logs for correlation. This does not convert a log record into a span, nor does it mean raw prompts are placed back into trace attributes.

### 7.2. Checking Collectors After Migration

A legacy setup might look up prompts by querying the span attribute gen_ai.prompt. After migration, content may reside in logs instead of spans. Check:

- Whether dashboards/trace queries read gen_ai.prompt or gen_ai.completion;
- Whether the log pipeline ingests the new content logs;
- Whether trace ID/span ID are preserved on log records when tracing is enabled;
- Whether log retention and access policies fit raw content data;
- That you do not accidentally enable both content logging and a custom span processor recording the same data.

The Spring AI 1.0.9 reference listed gen_ai.prompt as an optional high-cardinality key in some observation tables. The stable 2.1 reference documents content logging via log-* properties and does not list gen_ai.prompt in the current ChatClient keys table. When upgrading, do not assume content remains in the same backend or schema.

### 7.3. Do Not Substitute Log Levels for Properties

The log-prompt/log-completion properties govern content writing via observation handlers. Log levels such as DEBUG govern logger verbosity. They are two separate mechanisms:

- Disabling content properties does not stop custom application code from logging prompts;
- Enabling DEBUG is not the official way to turn on prompt logging;
- Higher log levels can surface more framework/SDK details, so inspect actual outputs.

## 8. Building a Data Protection Policy for Telemetry

Before enabling any content property, document its purpose and processing scope. A sound decision specifies what data needs viewing, who may view it, where it is stored, and when it is deleted.

### 8.1. Content Classification

| Data Tier | Examples | Recommended Handling |
|---|---|---|
| Public | Synthetic prompts, public documentation | Usable in test/debug under standard policy |
| Internal | Advisor names, internal tool schemas, model configs | Restrict access by team/service |
| Confidential | Customer prompts, retrieved documents, ticket/order data | Redact or store approved samples only; audited access |
| Restricted | API keys, passwords, access tokens, payment credentials, secret keys | Never log raw content; strip before telemetry |

Classify by actual content, not merely property name. A tool result may be public in a test environment yet restricted in production.

### 8.2. Data Minimization

Before logging content, ask:

1. Can the debugging question be answered with latency, model, token count, tool name, and outcome?
2. Is the full prompt needed, or only a template excerpt with personal data removed?
3. Is the full tool result needed, or only a normalized status and effect reference?
4. Is the retrieved document body needed, or only document IDs, source types, and retrieval scores?
5. Is logging needed for all requests, or only a controlled test cohort?

Prefer safe projections: log tool=lookup_order, outcome=NOT_FOUND, duration_ms=120, and a pseudonymized reference instead of raw arguments/results.

### 8.3. Redaction Before Storage

The log-* and include-content properties are on/off switches. Do not assume they automatically mask emails, phone numbers, access tokens, addresses, or tenant data.

If content must be persisted for investigation, build a redaction stage before persistence:

- Mask/remove Authorization headers, API keys, cookies, passwords, and bearer tokens;
- Replace emails, phone numbers, customer IDs, and order IDs with synthetic tokens or keyed pseudonyms when cross-event correlation is required;
- Drop fields irrelevant to the investigation criteria;
- Cap content length and number of documents;
- Never log binary payloads, encoded media, or raw provider responses;
- Tag the source and trust level of tool-originated content.

Do not use plain hashes for small-domain identifiers such as phone numbers or sequential order IDs. When stable correlation is required, use keyed HMAC or a managed tokenization service, keeping the mapping in an access-restricted store.

### 8.4. Tenant Isolation and Access Control

- Never put tenant ID, user ID, or conversation ID into metric labels;
- If traces require tenant context, use classified fields and enforce tenant-scoped access policies;
- Do not grant every developer blanket access to production logs containing raw content;
- Enforce RBAC, audit trails, and time-bound break-glass access;
- Audit permissions across log backends, trace backends, object storage, export buckets, and backups.

### 8.5. Retention and Deletion

Raw content logs generally require shorter retention than aggregated metrics. Set retention based on investigation needs and organizational obligations rather than the log platform's longest default.

Define:

- A dedicated TTL for content logs;
- A TTL for spans carrying tool arguments/results;
- Deletion policies across hot storage, archives, and backups;
- Who approves exporting content outside the system;
- Incident response procedures when secrets/PII are logged by mistake.

### 8.6. Sampling Is Not Redaction

Sampling can reduce the volume of stored traces, but it does not prevent sensitive data from being recorded. A sampled request can still carry raw content. Disable content logging first, then apply sampling to telemetry metadata according to operational targets.

## 9. Controlled Debugging Workflow

When enabling content logging to investigate an issue, follow a short, owned, time-bounded process.

1. **Open an incident/debug task:** state the technical question to answer and the owner.
2. **Select the boundary:** ChatClient, ChatModel, tool, vector store, image, TTS, or transcription.
3. **Select the environment:** prefer local/staging with synthetic or sanitized fixtures.
4. **Select the scope:** one service, one instance, or a small cohort if supported.
5. **Enable the exact property:** turn on only the required content type.
6. **Time-box it:** set start time, end time, and the person responsible for disabling it.
7. **Inspect logs/traces:** confirm the needed data appears without unexpected fields.
8. **Redact and review:** remove unnecessary content before attaching to tickets or docs.
9. **Disable the property:** redeploy the safe configuration and verify runtime config.
10. **Purge temporary data:** delete exports/samples containing raw content per retention policy.

Never leave content logging flags enabled indefinitely just because "we might need to debug later".

## 10. Testing Defaults and Migration

Write integration tests using synthetic sentinel strings such as SYNTHETIC_EMAIL_001, SYNTHETIC_SECRET_001, and SYNTHETIC_ORDER_001. These strings detect unintended content logging without using real data.

| Test | Scenario | Expected Outcome |
|---|---|---|
| **TC01 — ChatClient prompt off** | log-prompt=false | Prompt sentinel does not appear in content logs |
| **TC02 — ChatClient completion off** | log-completion=false | Completion sentinel does not appear in content logs |
| **TC03 — ChatModel prompt off** | ChatModel log-prompt=false | No prompt content log at the model boundary |
| **TC04 — ChatModel completion off** | ChatModel log-completion=false | No completion content log at the model boundary |
| **TC05 — Error logging off** | include-error-logging=false | Error logging not enabled via observation property |
| **TC06 — Tool content off** | include-content=false | Arguments/result sentinels absent from tool span attributes |
| **TC07 — Tool content on** | Enabled in synthetic fixture | Arguments/result appear per contract |
| **TC08 — Image prompt off** | log-prompt=false | Image prompt sentinel does not appear |
| **TC09 — Vector response off** | log-query-response=false | Response document body is not logged by this handler |
| **TC10 — Vector query attribute** | Run synthetic query | Separately inspect db.vector.query.content and filters in spans |
| **TC11 — TTS text off** | log-text=false | TTS input sentinel does not appear |
| **TC12 — Transcript off** | log-transcript=false | Transcript sentinel does not appear |
| **TC13 — Audio bytes** | Send audio stream | Observation handler does not read audio payload |
| **TC14 — Trace correlation** | Tracing enabled, content logging in test | Logs carry trace correlation when tracing is active |
| **TC15 — No trace content assumption** | Enable log-prompt without tool content | Prompt logs are not mistaken for tool span attributes |
| **TC16 — Legacy property scan** | Config contains old include-prompt | CI/config review flags legacy key |
| **TC17 — Profile isolation** | Local profile enables prompt logging | Production profile stays false |
| **TC18 — Redaction** | Fixture contains synthetic secret | Secret does not appear in persisted logs |
| **TC19 — Retention** | Content record exceeds TTL | Record is deleted per policy |
| **TC20 — Access control** | Unauthorized user opens content logs | Backend denies access and logs audit entry |
| **TC21 — Tenant isolation** | Two tenants use distinct samples | Neither can read the other tenant's content |
| **TC22 — Duplicate boundaries** | Same request traverses ChatClient and ChatModel | Explicitly identify which boundary logs; avoid unintended duplicates |
| **TC23 — Provider DEBUG logs** | Enable DEBUG in test | Verify SDK does not log raw request/response outside policy |
| **TC24 — Exporter path** | Export OTLP/log collector | No content outside approved fields |

### 10.1. Tests Must Assert More Than Property Binding

Successful property binding does not prove data is protected. Verify actual outputs across layers:

- Captured application logs;
- In-memory span exporters or test trace backends;
- Prometheus expositions if metric tags are created;
- Log collectors/OTLP collectors after processors;
- Persisted test stores if an archive pipeline exists.

Tests must prove both halves: disabled content never appears; fixture-enabled content appears only at the intended destination.

## 11. Upgrade Workflow in CI/CD

1. **Inventory:** list current content properties and where they are configured.
2. **Verify versions:** identify resolved Spring AI, Spring Boot, Micrometer, tracing bridge, and exporter versions.
3. **Find legacy keys:** scan for include-prompt, include-completion, include-query-response, include-input.
4. **Build a data map:** document whether prompt/completion/tool/vector/audio content flows into logs or spans.
5. **Migrate properties:** replace old names with corresponding log-* names; keep tool include-content per contract.
6. **Check new boundaries:** especially TTS/transcription/image observations that may appear after upgrading providers/modules.
7. **Check query content:** verify vector query/filter attributes independently of response logging.
8. **Run synthetic tests:** use sentinel strings, capture logs and spans.
9. **Check redaction/access/retention:** confirm downstream sinks enforce corresponding policies.
10. **Review profiles:** ensure debug flags are never inherited in production.
11. **Canary release:** inspect log volume, trace volume, and content exposure before full rollout.
12. **Save evidence:** record versions, property snapshots, test results, and approver.

### Pre-Merge Checklist

- [ ] ChatClient prompt/completion logging are both false in production.
- [ ] ChatModel prompt/completion logging are both false in production.
- [ ] include-error-logging is set according to policy.
- [ ] Tool include-content is false unless an approved exception applies.
- [ ] Image prompt, vector response, TTS text, and transcript flags are false.
- [ ] Legacy include-* keys have been found and replaced.
- [ ] Tool include-content is not confused with log-* properties.
- [ ] Vector query content/filter attributes have been inspected separately.
- [ ] Logs and spans apply redaction before persistence when content logging is permitted.
- [ ] RBAC, auditing, encryption, and retention apply to all sinks.
- [ ] Debug profiles are never loaded in production.
- [ ] Synthetic tests confirm content does not leak to logs/traces unexpectedly.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Enabling prompt logging to measure tokens | Stores raw prompts unnecessarily | Use token usage metrics |
| Assuming log-prompt puts content into traces | Trace queries miss content or teams log in the wrong place | Check the logging handler and log backend |
| Assuming tool include-content only writes logs | Tool args/results appear on spans | Check the trace exporter and backend |
| Disabling log-query-response and assuming vector queries are clean | Query/filter content may still be trace attributes | Inspect db.vector.query.content and filters |
| Keeping legacy include-* properties | Old config no longer governs handlers as expected | Use release-appropriate log-* properties |
| Enabling all content flags | Increases exposure and log volume | Enable only the boundary under investigation |
| Checking only application.yml | Environment variables/ConfigMaps override config | Verify effective runtime configuration |
| Relying on sampling to protect PII | Sampled traces still carry raw data | Redact/minimize before export |
| Putting tool call ID in metric tags | Cardinality spikes sharply | Keep IDs in controlled traces/logs |
| Leaving DEBUG on long-term in production | Log volume and data exposure grow | Limit scope/duration, inspect outputs, disable after debugging |

## 13. Practice Exercises

### Exercise 1 — Prompts No Longer Appear in Traces

After upgrading from Spring AI 1.0.x, trace dashboards no longer show gen_ai.prompt, yet logs can correlate by trace ID. Explain the content observation change and where to inspect.

### Exercise 2 — Choosing the Property for ChatClient

You need to inspect the prompt after advisors have added retrieved context. Which property fits? Why might ChatModel prompt logging observe a different boundary?

### Exercise 3 — Tool Arguments Contain Email

A tool receives an email and an order ID. Which property enables arguments/result span attributes? Why should it not be broadly enabled in production?

### Exercise 4 — Vector Response Is Off Yet Query Remains Sensitive

log-query-response=false yet query content still appears on spans. Explain why and propose how to handle it.

### Exercise 5 — Updating a Legacy Property

The project currently uses spring.ai.chat.observations.include-prompt. Name the replacement property and how to verify after migration.

### Exercise 6 — Tracking Cost Without Logging Prompts

You need token usage by model and operation. Do you need to enable log-prompt? State which metric/attributes to use.

### Exercise 7 — Transcription

The application enables a transcription model after upgrading to 2.0.2. What data do observation handlers read? Which property governs transcript logging?

### Exercise 8 — Both Boundaries Logging

Both ChatClient and ChatModel have prompt/completion logging enabled. What risk arises? How do you reduce duplication?

### Exercise 9 — Debug Profile

Design a way to enable prompt logging for local synthetic fixtures while ensuring it is never enabled in production.

### Exercise 10 — Data Incident

A tool result containing a secret appeared in the trace backend. Outline steps for containment, scope assessment, handling stored copies, and preventing recurrence.

### Suggested Answers

1. Content observation moved from tracing filters to logging handlers; check the application log sink and trace-aware correlation rather than querying only span attributes.
2. Use spring.ai.chat.client.observations.log-prompt; the ChatModel boundary sits at the model call, whereas the ChatClient boundary can capture prompts already augmented by advisors.
3. Use spring.ai.tools.observations.include-content=true; this property puts arguments/results into span attributes, so exporters and trace backends may receive PII.
4. log-query-response governs response documents, not as a blanket switch for query content/filter attributes. Inspect db.vector.query.content and apply redaction/custom handling.
5. Change to spring.ai.chat.observations.log-prompt; verify effective config and captured logs with a sentinel fixture.
6. No. Use gen_ai.client.token.usage along with model/provider and operation metadata.
7. Audio input streams are not read by observation handlers; transcript output can be logged via spring.ai.audio.transcription.observations.log-transcript, which defaults to false.
8. The same content can be recorded at multiple boundaries. Pick one boundary matching the debug goal and disable the flag at the other boundary.
9. Place flags in application-local.yml, use synthetic data only, verify the production profile does not load local, and add a CI test.
10. Disable content export, lock down access, identify trace IDs/time range/sinks/backups, enforce retention/deletion per incident policy, rotate secrets if needed, and add tests to prevent recurrence.

## References

- [Spring AI 1.0.9 — Observability](https://docs.spring.io/spring-ai/reference/1.0/observability/index.html): `log-prompt` properties, deprecated `include-input`, high-cardinality attributes, and vector response logging.
- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): content logging properties/defaults for ChatClient, ChatModel, tool, image, vector, TTS, and transcription.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): moving content observation from tracing to logging, property renames, and `TracingAwareLoggingObservationHandler`.
- [Spring AI 2.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html): observability changes during upgrade.
- [Spring AI 2.0.2 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): added observations for TTS, transcription, and Stability AI image; content handlers off by default.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool arguments/results exportable as span attributes; `include-content` defaults to false.
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): logging configuration and application log output.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): trace propagation and correlation in the Spring ecosystem.
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation lifecycle, handlers, and context.
- [OpenTelemetry — Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/): considerations for handling sensitive data in telemetry pipelines.

**Conclusion:** Spring AI keeps content logging switches set to false by default, but each boundary has its own property: ChatClient, ChatModel, tool, image, vector response, TTS, and transcription. When upgrading, update legacy `include-*` properties to `log-*`, understand that prompt/completion content moved to logging handlers, and audit tool arguments/results exported into spans when `include-content=true`. In particular, do not assume `log-query-response=false` removes vector query/filter attributes. Keep raw content disabled in production, enable only the targeted boundary for sanitized fixtures, redact before persistence, and enforce access and retention policies across every log and trace sink.
