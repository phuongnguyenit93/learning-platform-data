# Logging Model Requests

AI applications frequently log requests to debug errors, measure latency, analyze answer quality, detect abuse, and improve models. However, requests sent to models can contain queries, attached documents, conversation histories, customer data, source code, medical records, or secrets. Responses can also repeat, infer, or disclose that information. Storing full prompts and answers in logs without limits can create a new personal data repository, replicated across observability tools and retained longer than the original purpose.

The **"Logging Model Requests"** lesson belongs to the **Privacy in Machine Learning and AI** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. Its focus is designing logging under **Privacy by Design**: purpose specification, data minimization, transparency, access and sharing controls, retention limits, supporting data subject rights, and privacy impact assessment.

After this lesson, learners can:

- Distinguish operational logs, audit logs, security logs, model evaluation data, and training datasets.
- Identify personal data, sensitive data, secrets, and inferable data across requests, responses, metadata, traces, and attachments.
- Design purpose-based minimal logging, separating metadata from content, with pre-sink redaction before sending to observability systems.
- Establish policies for access control, retention, vendor sharing, deletion, and copy governance.
- Test using synthetic/canary data to detect unintended logging of prompts or responses.
- Handle access/deletion requests, log exposure incidents, and changes to models, SDKs, or pipelines affecting data.

## 1. Why Must Model Request Logs Be Governed Separately?

In conventional applications, logs primarily contain error codes, endpoints, and processing times. In AI applications, development teams often want to store **prompts and responses** to see what the model received, how it answered, and why a test case failed. That content can be far richer than an ordinary transaction record.

For instance, a user asks an AI assistant: "Summarize this medical record and suggest questions for my doctor," then attaches a PDF. The request may contain full name, date of birth, patient ID, lab results, and clinical notes. If middleware logs `request.body` prior to calling the model, all that data can appear in application logs, traces, APM tools, SIEM systems, or technical support copies.

**Logging is a distinct data processing activity.** A user providing information to receive an answer does not automatically mean they were notified or permitted copies of that content to be stored for debugging, product analytics, or model training.

### Data Types That May Appear

| Component | Examples | Risks |
| --- | --- | --- |
| Prompt text | Queries, instructions, conversation content | May contain identifiers, private life details, health data, or secrets |
| Conversation history | Prior turns, conversation summaries | Accumulates detailed profiles about a person over time |
| Attachments | PDFs, images, audio, CSVs, internal documents | May contain multi-person data and metadata |
| System/developer prompt | Internal instructions, workflows, configuration info | May expose system secrets or content not intended for users |
| Tool input/output | Database queries, API results, tool actions | May copy data from other systems into AI logs |
| Model response | Answers, citations, summaries, inferred content | May echo sensitive data or generate new sensitive conclusions |
| Metadata | User ID, IP, session ID, model name, timestamp, token count | Can link requests into an individual profile |
| Error/trace | Stack traces, serialized objects, URLs, exceptions | May inadvertently contain raw prompts, tokens, or responses |
| Evaluation/feedback | Ratings, corrections, inaccurate-answer reports | May re-capture entire conversation contents |

A request lacking a name/email can still be personal data if a session ID or reference ID links back to a person. Similarly, model-generated responses can contain **inferred data** about an individual and must be evaluated in context.

## 2. Separating Purposes Before Deciding What to Log

There should not be a single `log_all_requests` switch serving every purpose. Operational logging, security, auditing, and quality research have differing needs, retention periods, and recipients.

| Purpose | May Need to Log | Generally Unnecessary by Default |
| --- | --- | --- |
| Availability & latency monitoring | Request ID, model/version, timestamp, duration, status, token count | Raw prompts, full responses, attachments |
| Technical error investigation | Error code, component, version, processing step, sanitized stack trace | Full request/response if error code and metadata suffice |
| Abuse/security detection | Policy decisions, abuse signals, controlled actor references | Full conversation content or unneeded sensitive data |
| Auditing impactful actions | Who/which request triggered action, called tools, referenced resources, outcome | Entire source data read by the tool |
| Answer quality evaluation | Curated evaluation sets, de-identified data, rubrics, and scores | Automatically capturing all conversations from all users |
| Model training/fine-tuning | Curated datasets under separate purpose and conditions | Defaulting all operational logs into training data |
| User support requests | Case reference and minimal content permitted/actively submitted by user | Full history access beyond request handling scope |

**Separate the purpose of logging from the purpose of using logs.** For instance, a log created to investigate errors is not automatically permitted for model training or ad behavioral profiling. Each purpose requires assessing necessity, legal basis, notices, and applicable conditions.

### Questions Before Enabling Logging

1. What specific problem must logging solve?
2. Can it be solved with status codes, timestamps, sizes, model versions, or trace IDs instead of content?
3. Is it necessary to store requests, responses, masked excerpts, or metadata only?
4. Who will read the logs and for which tasks?
5. Which internal systems or vendors receive the logs?
6. How long is retention necessary? Do copies or backups persist longer?
7. How are users notified, and what rights apply?
8. Upon deletion requests or incidents, how does the system locate and process copies?

Until these questions are answered, content logging should not be broadly enabled.

## 3. Data Flow Model Through AI Logging Systems

Application loggers are not the only places capturing prompts. Data can flow across multiple layers automatically:

~~~mermaid
flowchart LR
    U[User / application] --> A[AI gateway]
    A --> R[Redaction and policy]
    R --> M[Model endpoint]
    M --> O[Model response]
    O --> P[Post-processing / tool]
    P --> U
    A --> L[Application log]
    R --> T[Trace / APM]
    M --> V[Provider telemetry]
    O --> E[Evaluation / feedback]
    L --> S[SIEM / log store]
    T --> S
    E --> D[Evaluation dataset]
~~~

This diagram is illustrative; a system may also include gateways, vector databases, caches, message queues, file stores, backups, human review, and external providers. **Every data transfer arrow is a boundary requiring evaluation.**

### Mapping Logging Points

| Point | Items to Verify |
| --- | --- |
| Client/mobile/web | Is content written to console, crash reports, local cache, or session replay? |
| API gateway | Are request/response bodies, query strings, headers, or auth tokens logged? |
| AI middleware | Does serializer/debug middleware log prompts before/after redaction? |
| Model SDK | Does the SDK auto-enable request logging or diagnostic capture? |
| Provider endpoint | Under what terms does the provider store requests/responses, abuse monitoring, or telemetry? |
| Tool/function calling | Do tool inputs/outputs contain CRM, health system, database, or file records? |
| APM/tracing | Do span attributes, baggage, or error events hold prompts or responses? |
| Feedback/evaluation | Where are ratings, annotations, screenshots, or conversation replays stored? |
| Data lake/warehouse | Are logs forwarded, joined with profiles, or used in analytics pipelines? |
| Backups/archives | Do log copies, exports, and snapshots have separate retention? |

Do not assume that "disabling application logging" stops model providers, SDKs, or tracing systems from recording. Verify configurations and runtime behavior at every component, alongside contracts and party roles.

## 4. Minimal Log Design: Metadata First, Content Last

Typically, operational measurements are satisfied by metadata. For example:

~~~json
{
  "event_id": "ai-req-demo-0042",
  "timestamp": "2026-11-30T04:00:00Z",
  "service": "assistant-api",
  "environment": "test",
  "model_id": "model-family-demo",
  "model_version": "2026-11",
  "request_ref": "opaque-request-0042",
  "actor_ref": "opaque-user-042",
  "purpose": "customer_support_assistance",
  "input_token_count": 812,
  "output_token_count": 246,
  "latency_ms": 1430,
  "status": "completed",
  "error_code": null,
  "content_logged": false
}
~~~

This is **fictitious** data. `actor_ref` and `request_ref` remain linkable to users if a mapping table exists; restrict access, retention, and purpose. A well-designed metadata log keeps prompts, responses, emails, names, access tokens, and files out of the event entirely.

### Fields to Consider

| Field | Useful For | Controls |
| --- | --- | --- |
| event/request ID | Cross-service correlation | Random ID, no embedded PII, scoped and time-bounded |
| Model ID/version | Investigating quality shifts and bugs | Use version codes; avoid putting prompts in tag names |
| Timestamp/latency | Operations and SLOs | Appropriate time precision; no need to add user location |
| Token count/size | Cost and resource limits | Counts only, not token contents |
| Status/error code | Error investigation | Standardized codes; stack traces must be sanitized |
| Actor reference | Task-scoped access investigation | Controlled pseudonymous ID; identity mapping stored separately |
| Purpose/feature | Purpose separation | Standardized enum; do not store free text as labels |
| Provider/route | Recipient reconciliation | Service/routing code and configuration version |
| Content hash | Deduplication/integrity checks when strictly needed | Hashes do not auto-anonymize; consider dictionary attacks and linkability |

**Do not use "hash and log" as a default solution.** Emails, phone numbers, or low-entropy strings are vulnerable to dictionary lookup; stable hashes also link repeated uses. When reference IDs are needed, use random tokens or keyed pseudonymization with dedicated governance.

## 5. When Is Storing Partial Prompts or Responses Needed?

Some quality defect investigations cannot be resolved with metadata alone. In such cases, use a **controlled exception workflow** rather than enabling content logging for all users.

Consider:

- Recording only **synthetic test samples** or requests crafted specifically for test environments.
- Storing only the minimal excerpt relevant to the error after filtering identifiers and secrets.
- Using opt-in modes or active user reporting workflows where users clearly know what content is submitted for support.
- Isolating investigation content stores from operational logs, restricting readers, auditing access, and setting short purpose-based retention.
- Requiring approval before viewing sensitive content; prefer viewing in protected tools rather than downloading to personal machines.
- Deleting or transforming copies once investigation ends, while also handling related exports/tickets.

### Do Not Treat Redaction as Perfect

A filter may catch emails and phone numbers while missing names and addresses in unusual formats, indirectly described health info, customer IDs, URLs with embedded identifiers, personal data inside images/PDFs/audio, file metadata, or responses echoing sensitive content. Data may also be split across chunks, encoded, or formatted in ways regex misses.

Therefore, **minimizing data at the source beats relying solely on post-ingestion filters**. Redaction is an added layer, not an excuse to collect and log everything.

## 6. Pre-Sink Redaction and Pseudonymization

A secure pipeline should inspect and filter data **before it enters loggers or exporters**. For example:

~~~mermaid
flowchart TD
    A[Request arrives at AI gateway] --> B[Classify fields and purpose]
    B --> C[Strip unnecessary headers/secrets]
    C --> D[Minimize data and redact]
    D --> E[Check policy and log sinks]
    E --> F[Model endpoint]
    E --> G[Minimal metadata log]
    F --> H[Response]
    H --> I[Inspect response/logs]
    I --> J[Return result]
    I --> K[Result metadata]
~~~

### Python Example: Filtering Known Sensitive Fields

The snippet below illustrates **constructing logs from an allowlist**, rather than copying the request and trying to strip a few keys:

~~~python
def build_safe_model_log(request: dict, result: dict) -> dict:
    """Create approved metadata only; do not log raw content."""
    allowed_request_fields = {
        "request_ref",
        "model_id",
        "model_version",
        "purpose",
    }
    allowed_result_fields = {
        "status",
        "latency_ms",
        "input_token_count",
        "output_token_count",
        "error_code",
    }

    safe = {
        key: request[key]
        for key in allowed_request_fields
        if key in request
    }
    safe.update({
        key: result[key]
        for key in allowed_result_fields
        if key in result
    })
    safe["content_logged"] = False
    return safe


def test_safe_log_does_not_copy_prompt_or_secrets():
    request = {
        "request_ref": "req-demo-042",
        "model_id": "model-demo",
        "model_version": "v1",
        "purpose": "support",
        "prompt": "PRIVATE_PROMPT_CANARY_042",
        "email": "private-canary@example.invalid",
        "access_token": "FAKE_TOKEN_CANARY_042",
    }
    result = {
        "status": "completed",
        "latency_ms": 120,
        "input_token_count": 50,
        "output_token_count": 20,
        "response": "PRIVATE_RESPONSE_CANARY_042",
    }
    logged = build_safe_model_log(request, result)
    serialized = str(logged)
    assert "prompt" not in logged
    assert "response" not in logged
    assert "PRIVATE_PROMPT_CANARY_042" not in serialized
    assert "PRIVATE_RESPONSE_CANARY_042" not in serialized
    assert "FAKE_TOKEN_CANARY_042" not in serialized
    assert "private-canary@example.invalid" not in serialized
~~~

This example shows **metadata allowlisting**. It does not scan string values, nested fields, or files; other logger calls might still write raw requests. In production, ensure middleware, SDKs, error handlers, tracing exporters, and provider telemetry adhere to the same policy.

### Checking Responses Separately

A cleaned prompt does not guarantee the response is free of sensitive data. Models can echo information from earlier conversation turns, queried tools, or attached documents. If the logging purpose does not require response text, do not log responses; keep only status, duration, error codes, or aggregate ratings. If part of a response must be reviewed for investigation, apply the same exception workflow as for prompts.

## 7. Preventing Tracing and Error Handling from Quietly Logging Content

A frequent mistake is turning off `logger.info(prompt)` while middleware continues logging full requests in debug mode. Components to audit:

| Component | Quiet Logging Example | How to Verify |
| --- | --- | --- |
| HTTP client debug | Headers, request body, and response body | Run canary and search client output |
| APM/tracing | Span attributes for prompt, completion, input | Inspect capture settings, span exporters, and backends |
| Exception handlers | Exceptions containing requests or tool data | Trigger controlled errors and inspect messages |
| SDK diagnostics | Auto-capturing requests when debug is enabled | Read config and verify SDK version behavior |
| Retry middleware | Serializing full payload on every retry | Inspect both retry logs and DLQs |
| Session replay | Recording screens and user input fields | Mask/disable fields and verify actual captured events |
| Crash reporting | Breadcrumbs containing URLs, prompts, or objects | Trigger test crashes and inspect transmitted payloads |
| CI/test artifacts | Snapshots, assertion messages, test reports | Use synthetic fixtures and restrict artifact permissions |

### Error Handling Principles

- Error messages should log **stable error codes, component names, and request references** instead of input payloads.
- Do not attach raw prompts or responses to exceptions for debugging.
- Never log authorization headers, API keys, session cookies, or provider credentials.
- Test errors occurring before model calls, during calls, after receiving responses, and inside tool calls.
- Restrict debug logging in production; changing log levels must follow change review.

A trace ID can correlate requests across systems, but **never embed personal content into baggage, trace names, or tags**. High-cardinality tag fields are often indexed, exported, and broadly accessible.

## 8. Governing Logs When Using External Model Providers

When applications send prompts to external model APIs, separate at least three questions:

1. **What does the organization's application log?** Application logs, traces, caches, and support stores.
2. **What does the provider receive and process?** Requests, responses, files, metadata, safety signals, abuse monitoring, or diagnostics per service/config.
3. **Who else might receive it?** Subprocessors, observability tools, storage services, or support systems.

Current provider policies cannot be inferred from outdated docs or SDK names. System owners must verify **active terms and configurations for the specific service tier**, each party's role, processing regions, retention, opt-out mechanisms if available, and conditions for training/service improvement. Where unclear, document them as dependencies requiring verification before deploying with sensitive data.

### Recipient Control Matrix

| Item to Verify | Audit Questions |
| --- | --- |
| Purpose | Does the provider process solely to return results, or also for independent purposes? |
| Data types | Which prompts, files, tool results, responses, and metadata are transmitted? |
| Retention | How long is data kept, what are deletion rules, and what exceptions apply? |
| Training/improvement data | Can requests train or improve models; which controls govern this? |
| Subprocessors | What downstream processors are involved, where, and for what functions? |
| Human access | When can provider personnel view content, under what permissions and audits? |
| Incidents | What are notification channels, contacts, and terms between parties? |
| Data rights | By what workflow can copies be located, accessed, corrected, or deleted upon valid requests? |
| Technical safeguards | How are transit/storage protected, keys managed, and tenants isolated? |

Transport encryption protects data in flight but does not anonymize content sent to a provider. A pseudonymous user ID or request ID also remains linkable to an individual if the organization holds the mapping.

## 9. Access Control, Segregation, and Log Auditing

Logs can contain data more sensitive than operational records themselves. Do not allow all developers, analysts, and support staff to read prompts/responses simply because they have dashboard access.

| Role | Access to Consider |
| --- | --- |
| Operations/SRE | Status, latency, sanitized errors, request reference |
| Engineering | Technical metadata; content only via controlled exception workflows |
| Privacy/security teams | Audit metadata and task-scoped investigative access |
| Human evaluators | Curated, minimized sample sets authorized for the purpose |
| Data scientists/ML engineers | Approved datasets; no unrestricted browsing of raw conversation stores |
| Vendor support | Strictly needed portions for support cases, approved and time-bounded |
| Log system admins | Infrastructure permissions do not automatically grant content reading; segregate ops and data duties where appropriate |

Controls to consider:

- **RBAC/ABAC:** based on role, task, service, environment, data category, and approval status.
- **Just-in-time access:** grant short-lived access to view sensitive content only with specific justification.
- **Break-glass:** emergency access mechanisms logging actor, reason, and mandatory post-review.
- **Log reader audits:** track who opened, searched, exported, or shared data, when, and within what scope.
- **Store segregation:** routine operational metadata and sensitive investigative content may require separate stores/permissions.
- **Export limits:** prevent bulk downloads; control copying into emails, tickets, notebooks, and personal devices.

**Permission to read logs is personal data access.** Measure and review it like any other access point rather than treating observability tools as an inherently trusted internal zone.

## 10. Retention, Deletion, and Request Log Lifecycle

Avoid setting a single blanket retention period for all log types. Operational metadata, security audit logs, investigative content, and evaluation datasets have different purposes and retention needs.

| Data Category | Retention Principle | Verification Questions |
| --- | --- | --- |
| Performance metadata | Long enough for trend, incident, and SLO observation | Can actor references be aggregated or stripped earlier? |
| Security/audit events | Per investigative, accountability, and regulatory needs | Who can read, is tampering prevented, are exceptions reviewed? |
| Investigative prompts/responses | Shortest duration needed for an approved case | Upon case closure, who deletes or transitions status? |
| Evaluation datasets | Per specific evaluation purpose and approval | Is real data present; can synthetic/transformed data be used? |
| Attachments | Per file lifecycle and generated copies | Where do caches, object stores, OCR outputs, and embeddings persist? |
| Provider logs | Per active service terms/configuration | Are there default retentions or separate exceptions to evaluate? |
| Backups/archives | Per expiration schedule and restore procedures | Is deletion re-applied after a restore? |

### Retention Testing Steps

1. Define the retention clock start: when the request is logged, purpose ends, or case closes.
2. Generate test requests using canaries and record all receiving stores.
3. Verify TTL configurations, purge jobs, object storage lifecycles, and archive schedules.
4. Wait or simulate clock advancement in test environments to check expired data.
5. Search for canaries across authorized inspection locations: app logs, traces, queues, exports, and test backups.
6. Verify replay/restore tasks do not re-introduce expired data into active flows.
7. Document unverified locations, particularly providers or immutable backups.

Never declare a deletion request complete across all systems solely because a log record was deleted from the primary store. Identify **copies, recipients, and actual expiration schedules**. Where legal holds or preservation rules apply, govern exceptions with clear approvers and defined scope.

### Example SQL Checking Expiration Candidates

~~~sql
-- Fictitious test environment; query finds only candidates requiring inspection.
SELECT request_ref, logged_at, retention_class
FROM ai_request_metadata
WHERE retention_class = 'short_operational'
  AND legal_hold = FALSE
  AND logged_at < CURRENT_TIMESTAMP - INTERVAL '14 days';
~~~

The 14-day period in this example is **not a universal legal deadline**. It merely illustrates expressing a sample policy; real durations must derive from purpose, regulations, contracts, and organizational approvals.

## 11. Data Subject Requests Regarding AI Logs

Users may exercise access, rectification, deletion, or other rights over personal data under applicable law. AI logs complicate requests because information may reside across requests, responses, traces, attachments, evaluation datasets, and recipients.

A workflow must define:

1. **Verify request and authority:** authenticate the subject or authorized representative; avoid disclosing another person's logs when searching generic text.
2. **Controlled search:** use actor references, request references, or verified identifiers within authorized scope rather than scanning and exporting entire conversations.
3. **Map copies:** application logs, APM, data lakes, tickets, evaluation stores, providers, and backups.
4. **Assess scope and exceptions:** some logs may need retention for security/compliance; establish clear grounds and limits under applicable law.
5. **Execute and track:** delete/transform/restrict use across responsible systems; obtain confirmation or record incomplete statuses.
6. **Transparent response:** explain what was processed, what is retained under valid grounds, and channels for follow-up requests.
7. **Minimal evidence:** request ID, status, and handler; do not create another raw conversation copy just to prove deletion.

Some systems use hashes or pseudonymous IDs to locate logs. That aids traceability; the data remains personal data if linkable back. Deleting logs does not automatically erase data from **model weights** if the data was ever used for training; model-related requests require separate technical and legal evaluation, without promising that deleting an input log automatically makes the model "forget".

## 12. Logging with Tool Calling, RAG, and Conversation Memory

An AI request can aggregate data from multiple sources:

- **RAG/retrieval:** querying vector databases or internal docs, then injecting excerpts into prompts.
- **Tool/function calling:** the model requests CRM, calendar, case, or business systems to return data.
- **Conversation memory:** fetching prior turns or summaries to preserve context.
- **Agent orchestration:** routing outputs across multiple models, tools, and queues.
- **Multimodal processing:** image OCR, speech-to-text, or file extraction.

Consequently, the final raw prompt may contain data **absent from the initial user request**. Pre-retrieval logging may look clean while post-assembly traces capture entire documents and tool results.

| Component | Logging Controls |
| --- | --- |
| RAG | Log pseudonymized document/source IDs and chunk counts when sufficient; avoid storing full excerpts unless needed |
| Vector store | Keep raw embeddings and identifying metadata out of routine logs; control retrieval access |
| Tool calls | Log tool name, status, resource reference, and policy decision; omit full CRM results |
| Memory | Check which fields enter context and logs; delete/bound once purpose ends |
| OCR/STT | Govern images, audio, extracted text, and temporary copies |
| Agent traces | Retain step metadata only; full payloads require dedicated exceptions |
| Human handoff | Limit conversation portions shown to staff strictly by task |

**Valid permission to invoke a tool does not mean returned data may be written into general logs.** For instance, a CRM tool may return a customer address to a support agent to resolve a case, whereas APM needs only "tool lookup completed" and a reference ID.

## 13. Prompt Injection and Investigation Needs Do Not Justify Raw Logging

A prompt may contain malicious instructions, leaked document content, or attempts to trigger unauthorized tool calls. Security teams need evidence to investigate, yet retaining all user content indefinitely is not the default answer.

Log instead:

- Which policy/guardrail triggered, rule version, and outcome.
- Requested tool calls, allow/deny decisions, and referenced resource IDs.
- Error codes, retry counts, statuses, and timestamps.
- Canaries or synthetic samples reproducing issues in test environments.
- Condensed/redacted content only when necessary and approved.

If content must be kept to investigate a specific incident, open a **dedicated case**, restrict permissions, document rationale and retention, and review upon closure. Do not turn every user request into potential investigative evidence.

## 14. Testing Model Request/Response Logging

Testing should cover the path from clients to providers and internal log-receiving systems. Use synthetic prompts, documents, addresses, and tokens; never inject real customer or employee data into tests merely to check whether it gets logged.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| LOGAI-01 | Send prompt containing canary email | Metadata log contains no email or raw prompt if outside purpose |
| LOGAI-02 | Return response echoing canary | Response is not written to general logs outside policy |
| LOGAI-03 | Attach synthetic PDF/image with sensitive info | Raw file, OCR text, and metadata do not auto-export to general traces |
| LOGAI-04 | Invoke tool returning synthetic profile | Log captures tool, status, and minimal reference—not full record |
| LOGAI-05 | API fails validation | Exceptions/traces omit raw prompts or secret headers |
| LOGAI-06 | SDK debug enabled in test environment | No out-of-policy request/response bodies; prod config checked separately |
| LOGAI-07 | Provider retry or timeout | Sensitive content not duplicated into retry logs/DLQs |
| LOGAI-08 | Tracing/APM sampling enabled | Span attributes and baggage contain no prompts, responses, or tokens |
| LOGAI-09 | Non-investigative user opens sensitive logs | Access denied; log reading actions are audited |
| LOGAI-10 | Request reaches retention expiry | Deletion jobs and in-scope stores purge per schedule |
| LOGAI-11 | Execute valid deletion request | Copies across logs/eval stores/providers located and handled per scope |
| LOGAI-12 | Add SDK or switch model provider | Data received, purpose, retention, permissions, and logs reviewed pre-release |
| LOGAI-13 | Prompt injection attempts data dump | Policy decision minimally logged; no full context dump by default |
| LOGAI-14 | Disable content logging | No other middleware or exporter quietly captures prompts/responses |
| LOGAI-15 | Authorized investigator views content by exception | Approval, retention, access audit, and copy cleanup recorded |

### End-to-End Canary Procedure

1. Create synthetic accounts and requests in an authorized environment containing `PRIVATE_PROMPT_CANARY_042`, `PRIVATE_RESPONSE_CANARY_042`, and `FAKE_TOKEN_CANARY_042`.
2. Route requests through the actual gateway, SDK, mock model endpoint, or approved test provider.
3. Trigger success, validation error, timeout, retry, and tool-call branches.
4. Search for canaries across log sinks, traces, queues, exports, and evaluation stores within inspection scope.
5. Verify minimal metadata remains sufficient to debug errors without excess content.
6. Verify access permissions, retention, and fixture deletion per workflow.
7. Record results using request references and control evidence locations; do not paste raw prompts into broadly readable tickets.

**Not finding a canary does not prove zero leakage.** Data may be transformed, chunked, encrypted, stored at the provider, or appear only in untested environments/branches. Reports must specify versions, environments, log sink types, and uncovered gaps.

## 15. Responding When Prompts or Responses Are Logged Unexpectedly

When a canary or personal data appears in unauthorized logs, address both **the ongoing logging path** and **existing copies**.

1. **Identify data types:** prompt, response, file, tool output, token, or linkable metadata; classify data and affected subjects.
2. **Stop or restrict excess logging:** disable capture configs, fix serializers/redaction at write points, check related middleware and exporters.
3. **Preserve minimal evidence:** request ID, timestamp, component, version, and references to affected records; limit copying raw content.
4. **Contain copies:** application logs, APM, SIEM, providers, data lakes, tickets, backups, and exports.
5. **Restrict read access:** revoke unneeded permissions, audit who viewed/downloaded logs, and secure investigative storage.
6. **Assess risk to subjects:** data types, identifiability, recipients, persistence duration, misuse likelihood, and harm mitigation.
7. **Coordinate with processors:** request information and copy handling per contracts/procedures; document what is confirmed vs. unverified.
8. **Evaluate obligations:** partner with privacy/legal/security to determine applicable rules, deadlines, and notification recipients; avoid a single blanket threshold for all incidents.
9. **Fix root cause:** remediate default logging, policies, schemas, SDKs, tool traces, retention, or access controls.
10. **Regression test:** re-run canaries across all identified points and verify no new quiet logging paths emerged.

Logs may constitute necessary forensic evidence; do not automatically purge everything before establishing appropriate preservation duties. Equally, never replicate sensitive data across more channels merely to keep evidence.

## 16. Documenting Decisions and Governing Exceptions

If a feature requires storing partial request/response content, the decision should capture:

| Decision Field | Content |
| --- | --- |
| Exception ID | Traceable ID containing no personal identity |
| Specific purpose | Which error or requirement cannot be met with metadata alone? |
| Permitted data | Minimal fields/excerpts, whether files or tool outputs are included |
| Subjects and data types | User groups, potentially appearing sensitive categories |
| Scope and environment | Feature, service, provider, version, and environment |
| Readers | Specific roles, approver, and audit mechanism |
| Retention | Clock start, duration, exceptions, and deletion owner |
| Recipients | Internal stores, providers, subprocessors, or evaluators |
| Safeguards | Redaction, encryption, access reviews, export restrictions |
| Exit criteria | When the exception is no longer needed and closure evidence |

Exceptions must be **time-bounded and periodically reviewed**, never becoming a permanent default mode. If a team wants to reuse operational logs for a new purpose like model training, purpose and processing conditions must be re-evaluated separately.

## 17. Metrics for Improving Logging Quality

Metrics can reveal uncontrolled logging, yet dashboards and audit logs themselves must also be data-minimized.

| Metric | Meaning | Caveats |
| --- | --- | --- |
| % of AI services with approved data flow & purpose | Governance coverage | Does not prove runtime behavior matches |
| % of model request logs using metadata-only | Extent of avoiding raw content storage | Still need to check SDKs/providers and external traces |
| % of canaries caught in unauthorized sinks | Testing effectiveness and remaining defects | Depends on inspected sinks; do not treat one test as blanket certification |
| % of logs with clear owner/retention/ACL | Lifecycle governance quality | Verify actual configurations, not just documentation |
| Count of anomalous accesses to sensitive logs | Read-access control signal | Distinguish legitimate investigative accesses |
| % of deletion requests reconciled across stores | Rights fulfillment capability | Explicitly note unverified providers/backups |
| Count of active content-logging exceptions | Scale of special content processing | Review purpose, expiration, and last review date |
| % of findings with verified remediation | Improvement effectiveness | Close items with post-fix test evidence |

Avoid setting a KPI of "100% zero prompts in logs" if the organization maintains valid approved, controlled exceptions; nor treat "zero alerts" as proof of safety. Report **measurement scope, coverage, exceptions, test outcomes, and unverified areas**.

## 18. Applied Exercises

### Scenario A — Debugging Prompts

An engineer encounters inaccurate model replies and turns on debug logging to print full requests/responses into APM. Prompts contain customer records uploaded by users. APM is accessible by multiple internal teams.

**Questions:** What should be done first? Which fields should replace prompts? If content must be viewed, what conditions apply?

*Hint:* check and stop capture immediately per workflow, trace spans and copies, restrict investigative access, and assess who received the data. Metadata can include request reference, model/version, status, latency, and token count. Content should only be viewed under an approved exception with minimal data, short retention, and access auditing.

### Scenario B — Provider Storing Data

The application team disabled prompt logging in the backend, yet requests still go to an external model service. The team has not verified the provider's retention policy and telemetry purposes.

**Questions:** Can they conclude "no logs are stored"? What evidence is needed?

*Hint:* no. Verify active service terms/configs, data received by the provider, abuse/diagnostic telemetry, retention, human review, subprocessors, deletion terms, and party roles. Explicitly document what remains unverified.

### Scenario C — Using Logs for Training

An ML team wants to take all operational conversation logs to fine-tune an internal model because the data is readily available.

**Questions:** Why does availability not equal permission to reuse? What must be assessed?

*Hint:* training purpose differs from operational/debugging purpose. Assess legal basis, notices, rights, necessity, data minimization, quality and bias, sensitive data, retention, vendors, deletion methods, and model memorization risk. Prefer synthetic data or properly curated sets.

### Scenario D — Canary Appears in Exceptions

Tests show the canary prompt is absent from application logs, yet appears in stack traces sent to a crash reporting vendor.

**Questions:** Can the finding be closed because the primary logger is clean?

*Hint:* no. Exception/crash reporting is a separate sink. Fix error handling/SDK settings, check vendor copies and read permissions, then run regression tests on error branches.

## 19. Checklist Before Enabling or Changing Model Request Logging

- [ ] Purposes for each log type (operational, security, audit, evaluation, training) are separated.
- [ ] Prompts, responses, conversations, files, tool inputs/outputs, and metadata have been checked for personal data/secrets.
- [ ] Minimal field contracts exist; metadata-only logging is preferred whenever sufficient.
- [ ] Raw requests/responses are not logged by default in loggers, middleware, SDK debug, traces, crash reports, or retries.
- [ ] Redaction/minimization runs before write sinks and is tested with synthetic/canary data.
- [ ] Responses, RAG context, memory, tool outputs, and multimodal data are evaluated separately.
- [ ] Reading, searching, exporting, and sharing logs are task-scoped; sensitive log access is audited.
- [ ] Providers and subprocessors are vetted for received data, purpose, retention, telemetry, human access, and deletion terms.
- [ ] Logs have clear owners, classification, retention, backup/lifecycle policies, and exception workflows.
- [ ] Data subject rights workflows cover app logs, traces, evaluation datasets, and in-scope recipients.
- [ ] Every content-logging exception specifies approver, data fields, duration, and exit criteria.
- [ ] Test cases cover success, errors, timeouts, retries, tool calls, provider routes, and crash reporters.
- [ ] Changes to models, SDKs, gateways, middleware, or providers trigger data flow and logging policy reviews.
- [ ] Test conclusions specify tested scope, uncovered sinks, and canary/redaction limitations.
- [ ] Log exposure incidents have procedures for restricting access, preserving evidence, assessing impact, and notifying per applicable law.

**Key takeaway:** model request logs can capture nearly everything the AI sees, including data appended by tools and retrieved documents. Good design starts by asking **"what do we need to know to operate and protect the system?"**, prioritizing minimal metadata, keeping content only under justified, controlled exceptions, and governing every copy, recipient, and retention boundary. Logging then supports AI reliability and safety without becoming an out-of-purpose personal data store.
