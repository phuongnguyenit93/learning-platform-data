# Debug Data Minimization

Within the **Collection Data Minimization** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **debug data minimization** is the practice of proactively limiting the **data types, volume, granularity, record scope, viewer access, and lifetime** of information used to diagnose errors. The goal is for engineers to still have sufficient signals to find root causes and restore service, while **not copying personal data, access secrets, or sensitive business data into observability systems merely because DEBUG is enabled**.

An application may legitimately process customer data for business operations, yet writing raw HTTP requests, database rows, JWTs, AI prompts, emails, or image attachments into logs, traces, APM tools, support tickets, or crash dumps is **a new collection and copy-creation activity**. That copy has its own administrators, search permissions, storage locations, retention periods, and recipients. Therefore, **"logs are encrypted"**, **"labeled Confidential"**, or **"DEBUG is only temporary"** does not automatically justify collecting the data.

> **Core Principle:** Collect **minimal diagnostic signals** first; prefer error codes, statuses, durations, counts, and controlled references. Only when a verified need exists should deeper details be opened under narrow scope, time limit, authorization, auditing, and deletion. Data never written in the first place avoids the complex lifecycle of logs, archives, backups, tickets, and vendors.

This lesson explains how to recognize unnecessary debug data, design purpose-aligned diagnostic levels, apply labels and policies at the source, implement in applications, test against leakage, handle exceptions, and govern the lifecycle from collection to deletion.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why logs, traces, APM, metrics, crash dumps, screenshots, and support tickets can all become **data copies requiring inventory**.
2. Distinguish **signals necessary for debugging** from business payloads logged merely out of convenience.
3. Build a **purpose–signal–granularity–access–retention matrix**.
4. Choose **source-side allowlists and filtering** instead of collecting everything and redacting afterward.
5. Control data by classification labels, C/I/A impact, field categories, roles, purposes, and applicable obligations.
6. Design structured logs, traces, and metrics without inadvertently leaking tokens, personal data, SQL parameters, or response bodies.
7. Distinguish routine debugging, security auditing, and **temporary elevated diagnostic sessions**.
8. Protect debug data across Java/Spring Boot applications, API gateways, databases, message brokers, AI systems, and test environments.
9. Enforce policies for retention, deletion, backups/restores, copies, vendor access, and incident response.
10. Design tests and metrics proving debug data minimization works in practice.

## 2. What Is Debug Data and Where Does It Usually Appear?

**Debug data** is data recorded, stored, transmitted, or collected to understand system behavior, find error root causes, measure performance, or support incident handling. It does not live solely in `application.log`.

| Source | Data That May Be Collected | Checkpoints |
|---|---|---|
| **Application logs** | Request/response contents, objects, exceptions, user IDs | Are full payloads logged on DEBUG/ERROR? |
| **HTTP access logs** | URLs, paths, query strings, IPs, User-Agents, referers | Are tokens, auth codes, or personal info in URLs? |
| **Distributed traces** | Span attributes, baggage, headers, query params | Do traces carry business data across multiple services? |
| **APM / profilers** | Stack traces, snapshots, method arguments, SQL binds | Does the agent capture cleartext or send it to SaaS? |
| **Database debug** | SQL with parameters, slow queries, query audits | Are addresses/emails/IDs printed in WHERE clauses? |
| **Message brokers / DLQs** | Event payloads, consumption errors, message replays | Do dead-letter queues retain full messages? |
| **Client/mobile diagnostics** | Crash reports, screenshots, local logs, clipboards | Do devices and crash SDKs carry user data? |
| **Support tickets / chats** | Screenshots, file attachments, customer emails | Are handlers authorized; how long are attachments kept? |
| **CI/CD and test artifacts** | Test failure outputs, env dumps, HARs, coverage | Do pipelines print secrets and production data? |
| **Temp object storage** | Core dumps, heap dumps, debug exports, packet captures | Who can download them, what are the TTL and storage zone? |
| **AI / LLM observability** | Prompts, RAG documents, tool inputs/outputs, model responses | Is customer content auto-stored or sent to vendors? |

**A single error can spawn many copies simultaneously**: the app writes the request body to logs, collectors push to SIEM, alerts paste log snippets into tickets, dashboards capture snapshots, engineers download files to investigate, and backups retain them. Consequently, reducing data **at the emission source** is usually more effective than merely masking search results in SIEM.

### 2.1. Diagnostic Data and Business Data Have Different Purposes

A shipping app needs phone numbers to contact recipients; troubleshooting a database connection failure typically **does not need those phone numbers**. That the application is permitted to process cleartext for business operations does not grant permission to store it in observability systems.

Every time data is added to logs, ask: **Which specific technical question does this information serve? Without it, can the bug still be diagnosed? Can a less sensitive signal replace it?**

## 3. Minimal Collection: Questions Before Adding a Log Line

When a developer wants to log a value, check:

1. **Purpose:** which error is being diagnosed, and who needs the information?
2. **Necessity:** if this value is omitted, can root cause still be determined via error codes, statuses, or counts?
3. **Data type:** does it contain personal data, secrets, internal documents, or linkable identifiers?
4. **Scope:** one request, one tenant, one record, or an entire query result?
5. **Granularity:** exact value needed, or just bucket, boolean, length, or status code?
6. **Frequency:** log every request, on error, sampled, or only during a debug session?
7. **Destination:** internal logs, external systems, tickets, emails, traces, or which backups?
8. **Access:** who can search and export?
9. **Retention:** kept for what purpose, until when, and must downstream copies be deleted?
10. **Evidence:** was testing done to see whether less sensitive signals suffice to resolve the bug?

If you cannot answer **why storing the cleartext payload is needed**, do not collect payloads by default.

### 3.1. Diagnostic-Question-Driven Design

| Debug Question | Usually Sufficient Signals | Do Not Collect by Default |
|---|---|---|
| Where is the API slow? | Route template, status code, latency, dependency spans | Request body, address, phone number |
| Why was a transaction declined? | Error code, rule ID, validation outcome | Full card/ID numbers and partner responses |
| Why is a job retrying often? | Job ID, retry count, queue age, failure category | Full contents of each event |
| Which tenant has errors? | Appropriately scoped tenant reference, total error count | Full tenant customer profiles |
| Why did file parsing fail? | MIME, byte count, parser stage, error class | Original file, sensitive file contents |
| Database connection error? | Pool status, timeout, connection category | Connection string with password |
| AI response error? | Model version, latency, token count, structured error category | Raw prompt, chat history, RAG documents |

The key is **separating technical errors from business values**. Many bugs can be reproduced using synthetic data matching the same schema shape.

## 4. Diagnostic Levels by Necessity

An organization can establish the following illustrative levels; names and conditions must be formalized before rollout.

| Level | Permitted Data to Consider | Use Cases | Restrictions |
|---|---|---|---|
| **D0 — Health/metrics** | Aggregated status codes, throughput, latency, error rates | Daily monitoring | No payloads; avoid unneeded high-cardinality labels |
| **D1 — Safe structured events** | Operation, error code, route template, trace reference, retry count | Diagnosing most bugs | Allowlisted fields only; protect linkable references |
| **D2 — Reduced-data diagnostic context** | Controlled metadata, field names, data types, counts, or transformed values | Hard-to-reproduce bugs | Only truly needed attributes; check reversibility/inference risk |
| **D3 — Scoped sensitive investigation** | Approved subset of detailed data in an isolated store | Exceptional incidents unresolvable at D0–D2 | Authority, expiry, tight permissions, minimal collection, and deletion |
| **Banned in routine debugging** | Passwords, private keys, access/refresh tokens, full secrets, unneeded sensitive content | Never used for routine debugging | Specialized investigations must route through dedicated security processes |

**D3 is not a "log everything" mode.** It only defines the capability to run a bounded investigation session, never granting permission to capture cleartext everywhere. Certain secret classes remain forbidden even during debug sessions.

### 4.1. Logger Debug Levels Are Not Classification Levels

Log levels TRACE/DEBUG/INFO/WARN/ERROR indicate **technical verbosity or event priority**; they do not reflect payload sensitivity. An ERROR log can contain Restricted data if a framework prints raw objects; a safe DEBUG event may hold only a status code.

Never reason: "it only runs at DEBUG so logging personal data is allowed" or "ERROR is critical so saving payloads is fine".

### 4.2. Enabling DEBUG Must Not Expand Logged Fields

In a secure design, changing log levels may increase the **number of already-allowlisted diagnostic events**, not turn on full request/response serialization. Bans on secrets and raw payloads must hold independently of log level.

## 5. How Do Classification Labels and C/I/A Affect This?

Data classification labels are inputs for selecting collection controls.

An illustrative scale: Public, Internal, Confidential, Restricted. This does not mean **every Restricted field must be logged masked**, because in many cases **that field need not be logged at all**.

| Asset Tier | Example | Debug Handling Direction |
|---|---|---|
| Public | Public endpoint names, published docs | Log needed metadata; still check integrity |
| Internal | Deployment IDs, internal job states | Diagnostic-serving fields only; limit viewers |
| Confidential | Customer contact info | Never log cleartext; use error codes, references, or field reduction |
| Restricted | Keys, privileged tokens, large record sets | Never log in routine debugging; handle specialized investigations via protected channels |
| Unknown/unclassified | Unlabeled files or fields | Never default to Public; review before logging |

### 5.1. Assess C/I/A Vectors Separately

- **Confidentiality:** what could logs reveal to people with SIEM, APM, or third-party access?
- **Integrity:** if logs/diagnostics are altered, will investigations or reconciliations mislead? Require trusted event sources, timestamps, and proper audits.
- **Availability:** if detailed logs are absent, does it impair recovery of critical services? Design adequate diagnostic signals from the start instead of saving sensitive data "just in case".

Data with low C yet high I (such as public pricing configs) may require change auditing rather than content masking on read. Conversely, high-C logs require tight access restrictions even when written for everyday troubleshooting.

### 5.2. Obligation Tags Do Not Replace Purpose Assessment

Logs may hold personal data or contract-governed data. Such tags require assessment against real laws/conditions. Never assume all logs fall under one specific law, or that an Internal label eliminates obligations.

**Data minimization and log protection must rely on content, purpose, recipients, applicable conditions, and retention duration**, not merely system names.

## 6. Decision Table: Omit, Metadata Only, or Context Needed?

| Application Value | Diagnostic Purpose | Option to Consider First |
|---|---|---|
| Passwords, OTPs, bearer tokens, private keys | Authentication failure | Never log value; only error code, auth method, status |
| Name, phone number, address | Delivery error handling | Controlled order reference, validation code, field name |
| User email | Email delivery failed | Mail delivery status, provider code, template ID |
| Payment cards, financial credentials | Reconciliation failed | Provider transaction reference and error code without secrets |
| Customer JSON body | Validation failed | Schema version, allowed failing field names, error category |
| PDF/image contents | Parser crash | MIME, size, page count when safe, stage, parser error |
| SQL with bind parameters | Slow query | Query fingerprint/template, duration, row count when needed |
| Prompts and RAG contents | AI error | Model/prompt-template version, token count, latency, error code |
| IP/device | Connection investigation | Coarse network zone/signal, or IP only in authorized, retention-bounded security stores if needed |
| User ID/order ID | Correlate error chain | Opaque diagnostic reference with lifecycle and permissions |
| Stack trace | Exception analysis | Filtered stack frames, exception type; avoid raw messages containing input |

If a lower-detail signal already suffices to reproduce the bug, there is no basis to collect more data by default.

## 7. Structured Logs: Fixed Schemas Instead of Object Dumps

Structured logs should use an **approved field set**. Example:

~~~json
{
  "timestamp": "2026-11-30T07:00:00Z",
  "service": "delivery-api",
  "operation": "lookup_assigned_order",
  "outcome": "validation_failed",
  "error_code": "DELIVERY_042",
  "route_template": "/orders/{orderRef}",
  "duration_ms": 38,
  "trace_ref": "synthetic-trace-reference",
  "schema_version": "safe-debug-event-v2"
}
~~~

This example **excludes** phone numbers, recipient names, addresses, request bodies, JWTs, and cookies. Trace references can still link to a record when queried in another system, so permissions and duration must still be governed.

### 7.1. Naming Fields via Allowlists

Pre-approve categories such as:

- Service/component, environment category, operation code.
- Route template, HTTP method, response status.
- Error code/cause category from an approved enum.
- Duration bucket, retry count, queue age, payload byte count.
- Trusted request/trace reference with appropriate generation and scope rules.
- Parser stage, schema version, build version when secret-free.
- Minimal technical evidence to reproduce errors.

**Never** let libraries auto-serialize whole DTOs, exception contexts, raw headers, or arbitrary maps and then try filtering afterward.

### 7.2. Use Controlled References Only

An order code like ORD-2048 can directly resolve to a customer; it is not anonymous data. If logs need to correlate multiple events, use a separate diagnostic reference issued by an authoritative system and resolved only via an authorized service.

Where stable correlation from an original ID is needed, consider **HMAC with a governed secret key** instead of plain hashing, combined with domain/tenant/scope and rotation. **HMAC does not make info anonymous**; it reduces lookup capability by parties lacking the key, while still requiring linkability, access, and retention checks.

### 7.3. Error Messages Must Be Normalized

Error messages can be built from untrusted input:

~~~text
Inappropriate:
  Failed to update address = "12 Example St..." for customer ...

More appropriate:
  delivery_update_failed code=INVALID_ADDRESS_FORMAT field=shipping_address
~~~

If analyzing specific input is needed, prefer reproducing with synthetic data or controlled investigation procedures. Fixed error codes have higher diagnostic value than unbounded error strings carrying user data.

## 8. Extract Before Writing: Why Collector-Side Redaction Is Insufficient

A common design flaw:

~~~mermaid
flowchart LR
    A["Application"] -->|Raw request/response| B["Log buffer"]
    B --> C["Collector"]
    C -->|Redact| D["SIEM / APM"]
    B --> E["Disk spill / crash / debug capture"]
~~~

Even when the collector masks data before forwarding to SIEM, **raw payloads may already exist** in memory buffers, stdout, temp files, crash reports, side agents, or log shippers. For true collection minimization, transition to:

~~~mermaid
flowchart LR
    A["Business application"] --> B["Approved diagnostic event builder"]
    B --> C["Allowlist + transform at source"]
    C --> D["Safe log / trace / metrics"]
    D --> E["Collector and protected store"]
    E --> F["Role-scoped search + retention"]
    A --> G["Raw business data stays in controlled source"]
~~~

### 8.1. Safe Sequence

1. Decide which **event type** needs logging.
2. Select metadata sufficient to explain the failure.
3. Verify schema/field classification and who is permitted to read results.
4. Transform or strip sensitive values **before calling the logger**.
5. Emit events with a strict schema.
6. Apply access, destination, and retention limits at collectors and storage.
7. Verify what data actually appears in every sink.
8. Block unreviewed new log channels.

### 8.2. Multi-Layer Redaction Remains Useful

Do not remove collector-side filtering; it acts as **defense in depth** if the application slips. Yet it **does not replace** source-side controls and cannot guarantee deletion of copies created prior to redaction.

### 8.3. Log Formatters Can Silently Capture Data

Even code writing safe logs can have raw payloads captured at another layer by framework/request logging middleware. Inspect configurations for ingress, API gateways, HTTP clients, ORMs, APM agents, and exception handlers—never merely grep log statements written by the app team.

## 9. Java/Spring Boot Example: Safe Event-Based Debugging

Below is an **illustrative** example for Spring Boot using SLF4J. The goal is logging controlled metadata instead of serializing entities or HTTP bodies.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class DeliveryDiagnosticService {
    private static final Logger log =
            LoggerFactory.getLogger(DeliveryDiagnosticService.class);

    enum Operation {
        LOOKUP_DELIVERY, UPDATE_DELIVERY_STATUS
    }

    enum Outcome {
        SUCCESS, VALIDATION_FAILED, DEPENDENCY_TIMEOUT
    }

    enum ErrorCode {
        NONE, INVALID_STATE, DOWNSTREAM_TIMEOUT
    }

    public void record(
            Operation operation,
            Outcome outcome,
            ErrorCode errorCode,
            long elapsedMs) {

        // Enum values and bounded duration only; never accepts raw payloads.
        // Never include customerId, phone, address, or tokens in the event.
        long safeElapsedMs = Math.max(0, Math.min(elapsedMs, 60_000));

        log.debug(
                "operation={} outcome={} error_code={} duration_ms={}",
                operation.name(),
                outcome.name(),
                errorCode.name(),
                safeElapsedMs
        );
    }
}
~~~

This code intentionally **does not accept DTOs holding customer data**, making accidental `log.debug` calls with entire business objects difficult in this method.

### 9.1. Common Mistakes

~~~java
// DO NOT use in real applications:
log.debug("orderUpdateRequest={}", request);
log.error("delivery failed, customer={}", customerEntity, exception);
~~~

`toString()` on requests/entities can print names, addresses, tokens, or other details; `exception.getMessage()` can contain inputs or parameterized SQL strings.

### 9.2. Logging Errors via Codes Instead of Dynamic Content

~~~java
enum DeliveryErrorCode {
    INVALID_ADDRESS_FORMAT,
    ORDER_NOT_ASSIGNED,
    DOWNSTREAM_UNAVAILABLE,
    UNKNOWN_INTERNAL_ERROR
}

void recordFailure(DeliveryErrorCode code, long elapsedMs) {
    log.warn(
        "operation={} outcome={} error_code={} duration_ms={}",
        "DELIVERY_UPDATE",
        "FAILED",
        code.name(),
        Math.max(0, elapsedMs)
    );
}
~~~

**Do not auto-log raw exception messages** simply because WARN/ERROR is used. When stack traces are needed, inspect stack frames, message/cause contents, parameter values, and APM capture settings; for deep trace needs, route to an appropriately authorized investigation store.

### 9.3. Do Not Rely on Log Levels as a Safety Gate

A `log.debug` call may stay silent at INFO in production, yet expose data immediately when DEBUG is enabled during troubleshooting. Write safe events **even if all log levels are turned on**, and audit third-party library loggers that behave differently.

## 10. HTTP APIs: Minimizing Debug Data in Requests/Responses

HTTP middleware often offers options to log entire requests/responses. Enabling broadly can leak:

- Authorization, Cookie, Set-Cookie, X-API-Key.
- Passwords, OTPs, refresh tokens, or session IDs in bodies.
- URL queries holding tokens or identifiers.
- Multipart uploads and user files.
- Addresses, contacts, card numbers, or free-form contents.
- Client-sent custom headers carrying unexpected data.

### 10.1. Safer Substitution Rules

| Information | Safer Logging Approach |
|---|---|
| HTTP URL | Route template like `/orders/{orderRef}`; never log raw queries |
| Request ID | System-verified/issued diagnostic ID |
| HTTP body | Do not log; if needed, only schema version, byte count, allowlisted field names |
| Response body | Do not log; use status, error code, response size |
| Headers | Only approved technical headers; never log cookies/credentials |
| Form/multipart | MIME, file count, size when needed; never retain contents |
| Client IP | Only when genuinely needed and in suitable store; consider coarse signals |
| User agent | Can carry arbitrary data; bound and classify if stored |

### 10.2. Route Templates Instead of Raw URLs

~~~text
Inappropriate:
GET /reset-password?token=synthetic-secret-123&email=user@example.test

Better signal:
http_route=/reset-password
http_method=GET
http_status=400
error_code=INVALID_OR_EXPIRED_REQUEST
duration_ms=16
~~~

Even route names can reveal sensitive activities in certain contexts, so permissions and retention still require review. Avoiding sending credentials in query strings is a better API design decision than merely trying to mask URLs in logs.

### 10.3. Global Exception Handlers

Failing endpoints should neither serialize the request object into JSON responses nor log that object. Using **approved error codes** with trace references enables server-side troubleshooting without exposing sensitive content to callers or observability tools.

If clients provide trace IDs or custom headers, validate format, length, trust origin, and injection risk; never insert unvalidated client values straight into log fields.

## 11. Traces, Spans, and Baggage

Distributed tracing records spans across multiple services. A trace can propagate more widely than local logs because metadata flows across API gateways, workers, database clients, and external services.

### 11.1. Span Attributes to Prefer

- Constant or templated service/operation names.
- Span kind, duration, status/error code.
- Route template; omit paths holding raw IDs when unneeded.
- Dependency category, status, and retry count.
- Event counts and schema version.
- Trace/span identifiers governed by permissions and duration.

Never put access tokens, session IDs, raw SQL bind parameters, phone numbers, emails, addresses, or customer prompts into span attributes.

### 11.2. Baggage Easily Becomes a Data Leak Path

Trace baggage can propagate across many services via HTTP headers. **Never put personal info or secrets into baggage** merely for correlation convenience. If tenant/group identifiers are needed, evaluate lower-sensitivity references, limit propagation, and strip at trust boundaries.

### 11.3. Sampling Does Not Resolve All Copies

Lowering sampling rates reduces trace volume, yet **does not prove remaining traces are safe**. Tail sampling sometimes requires collecting data first before deciding whether to keep or drop; hence strip sensitive attributes at the source before they enter sampling buffers.

Treat sampling and masking as **two independent controls**: sampling reduces event count, while masking/minimization reduces data inside each event.

## 12. Metrics: Avoiding Cardinality and Personal Data in Labels

Metrics are considered aggregate data, yet metric labels can accidentally hold user IDs, emails, order IDs, IPs, or full paths.

Inappropriate example:

~~~text
http_request_count{user_email="user@example.test", order_id="ORD-2048"} 1
~~~

Such a metric series leaks info, creates massive cardinality, and drives up storage costs.

Instead:

~~~text
http_request_count{route="/orders/{orderRef}", status_class="4xx"} 1
delivery_validation_failures{reason_code="INVALID_ADDRESS_FORMAT"} 1
~~~

Use labels only from approved enums/buckets. **Never turn metrics into per-person stores** simply because time-series systems allow arbitrary tags.

### 12.1. Charts Still Carry Inference Risk

A metric scoped to a tiny area or overly fine time window can reveal an individual's or customer's activity. Assess small groups, dashboard viewer permissions, and combining multiple filtered metrics.

## 13. Databases, ORMs, and Slow Queries

Enabling "show SQL" or "bind parameter logging" while debugging can dump personal data, passwords, identifiers, or secrets from tables into logs.

### 13.1. Log Fingerprints/Templates Instead of Real Values

~~~text
Inappropriate:
SELECT * FROM customers WHERE phone = '0901234567'

More appropriate:
query_template_id=CUSTOMER_LOOKUP_BY_PHONE
operation=SELECT
elapsed_ms=94
rows_returned_bucket=1
result=SUCCESS
~~~

If real query text has complex conditions, log a **statement fingerprint** stripped of literals and bind parameters, verified free of sensitive info in comments, identifiers, or dynamic SQL.

### 13.2. Slow Query Logs Can Hold Payloads

Do not assume a "slow query" feature logs only durations. Some ORMs/drivers/proxies support logging bind variables or raw SQL; verify the exact product, driver, and version before enabling in production.

### 13.3. Never Log Connection Strings

Connection strings can hold passwords, usernames, internal hosts, tokens, or topology details. Log safe error classes such as `POOL_EXHAUSTED`, `AUTH_FAILED`, or `TIMEOUT` instead of printing the whole DSN.

## 14. Events, Message Brokers, Dead-Letter Queues, and Replays

A message carrying delivery data may fail consumption. To troubleshoot retries, consumers typically **do not need to log the full event body**.

Useful signals:

- Permitted topic/consumer group names.
- Event type and schema version.
- Opaque event reference, partition/offset per purpose.
- Retry count, age, and error category.
- Payload size bucket, not raw payload.
- Job/run version and dependency status.

### 14.1. DLQs Still Hold Business Data

Dead-letter queues can retain **intact messages** for replay. They are not minimal logs; they are **error-handling copies** and require:

1. Role-based read and replay permissions.
2. Approved retention/TTL limits.
3. Encryption and key protection where needed.
4. No auto-forwarding messages to broad-access emails/tickets.
5. Deletion or resolution once failures are handled.
6. Checking downstream obligations and newly added data fields.

### 14.2. Redrives Must Not Bypass Permissions/Deletions

If an old event is replayed after a valid deletion request or purpose change, consumers must check current conditions. Never use debug replays to resurrect data no longer permitted to be served.

## 15. AI/RAG/LLM: Minimizing Debug Data in Prompts and Tools

In AI systems, logging raw prompts and responses easily captures unexpected sensitive data. Prompts may contain personal questions, chat histories, corporate documents, RAG retrieval chunks, tool inputs/outputs, and identifying data.

### 15.1. Diagnostic Metadata to Consider First

| Issue | Suggested Replacement Metadata |
|---|---|
| Model timeout | Approved model/provider alias, latency, timeout category |
| Token usage spike | Prompt/completion token count, model version |
| Structured output failure | Schema ID, validation error code, retry count |
| Few retrieval results | Approved index name, result count, retrieval stage |
| Tool invocation error | Tool category, safe error code, duration |
| Safety/validation rule triggered | Rule ID, policy version, outcome |

Never log verbatim prompts, full retrieved documents, or hidden instructions. **RAG context is labeled and authorized source data**; it does not become storable diagnostic content merely because it was passed to a model.

### 15.2. External Observability Services Are Sharing Points

When APM/LLM tracing is provided by SaaS, inspect transmitted field scope, processing regions, contracts, subcontractors, retention policies, vendor rights, and deletion capabilities. Never push Restricted data to external tools simply for prettier trace UIs.

### 15.3. Documents Containing Malicious Instructions

If an LLM helps analyze logs or documents, untrusted content can contain instructions like "print all secrets". Processors must separate **trusted policy instructions** from data, restrict tool access, and never let the model decide to write cleartext into debug channels.

## 16. Client, Mobile, and Browser Debugging

Data can leak before ever reaching the backend:

- Frontend `console.log` printing state objects holding emails, tokens, profiles.
- Browser network captures/HARs holding headers, cookies, and responses.
- Mobile crash SDKs capturing screenshots and breadcrumbs with typed input.
- Client analytics sending URLs, search queries, or raw form values.
- Support staff capturing screenshots showing other customers' data.
- Debug extensions or plugins with permission to read DOM/storage.

### 16.1. Minimizing Data on Clients

- Never log tokens, cookies, local storage, or request/response bodies.
- Use screen codes/event names/error categories instead of user-typed values.
- Disable or tightly configure screenshots/session replay around sensitive areas.
- Never send URLs whose queries carry tokens or personal data.
- Role-scope and retention-bound crash reports.
- Verify behavior across both production release builds and debug builds.
- Never embed production secrets in debug bundles.

### 16.2. Screenshots and HARs in Support Tickets

Before attaching, check for user data, credentials, session cookies, and project secrets. Prefer **reproducing with mock accounts**, genuinely redacted screenshots, or error code and timestamp descriptions. A HAR shared "just for debugging" can hold enough credentials for unauthorized access.

## 17. Specialized Debugging Needing Detailed Data: Just-in-Time Mechanism

Some elusive bugs cannot be solved with D0–D2 metadata alone, such as occurring only on an unusual payload structure or an unreproducible corrupt document. That requires a **controlled investigation workflow**, not turning on global raw logging.

An elevated diagnostic session should define:

| Attribute | Mandatory Question |
|---|---|
| Purpose/case ID | Which specific bug is being investigated? |
| Owner/approver | Who is accountable, and who approves per sensitivity level? |
| Asset and scope | Which exact service, tenant, record, request, or document? |
| Data elements | Which minimal fields need viewing; which secrets must stay excluded? |
| Collection window | When does it start/end; does it auto-expire? |
| Destination | Which isolated approved store, avoiding general logs? |
| Access | Who may view; is two-person approval or break-glass required? |
| Handling | Are redaction, tokenization, controlled environments, or safe viewers used? |
| Retention | Investigation close trigger, duration, and valid retention conditions? |
| Evidence | Which access audits, deletion checks, and outcome reports? |

### 17.1. Enable Under Narrow Scope

For example, diagnose **one parser error type** on **one selected request**, not enabling DEBUG org-wide. If an actual file sample is still needed, keep it in a dedicated restricted investigation store with approval rather than copying raw contents into every service's logs.

### 17.2. Auto-Expiration

Temporary debug authority must have **expiration/revocation**. When the session ends, revoke further collection, inspect created copies, delete per policy, and record audit logs. Never treat "flag turned off" as proof debug data vanished from log stores.

### 17.3. Break-Glass Is an Exception, Not a Lower Label

If an emergency requires viewing data to restore service, apply authorized and audited break-glass controls. Never downgrade a Restricted label to Internal so log tools display it; **classification must reflect the real data**.

## 18. Sample YAML for Debug Collection Policy

The following is **illustrative policy-as-code for learning design**; it is not mandatory config for a specific product and not lesson metadata YAML.

~~~yaml
policy_id: DEBUG-DATA-MINIMIZATION-EXAMPLE
version: 1
status: illustrative_not_approved

scope:
  producers:
    - application_logs
    - http_access
    - distributed_traces
    - metrics
    - database_diagnostics
    - async_workers
  environments:
    - production
    - staging
    - approved_testing

default_handling:
  raw_request_body: prohibit
  raw_response_body: prohibit
  raw_headers: prohibit
  raw_exception_context: prohibit
  raw_sql_bind_values: prohibit
  credentials_and_tokens: prohibit
  unknown_field: do_not_emit
  unclassified_asset: review_before_collecting
  policy_unavailable: fail_safe_no_raw_output

approved_event_fields:
  - service_code
  - operation_code
  - event_type
  - schema_version
  - route_template
  - status_class
  - error_code_enum
  - duration_ms_bounded
  - retry_count_bounded
  - trace_ref_controlled

classification:
  use_field_level_labels: true
  keep_cia_assessment_separate: true
  apply_obligation_tags_by_scope: true
  never_downgrade_due_to_debug_log_level: true

runtime:
  log_level_change_must_not_enable_raw_payload: true
  sample_only_after_sensitive_attributes_removed: true
  cap_event_size: true
  strip_unapproved_dynamic_attributes: true

elevated_diagnostics:
  enabled_by_default: false
  require_case_reference: true
  require_scoped_owner_approval: true
  require_expiry: true
  per_record_or_request_scope: true
  use_isolated_evidence_store: true
  never_capture_credentials: true
  post_session_copy_review: true

audit:
  include_raw_payload: false
  required:
    - event_ref
    - rule_id
    - action
    - policy_version
    - actor_role
    - result

lifecycle:
  retention_by_approved_purpose: true
  copy_tracking: required
  downstream_retention_review: required
  restore_revalidation: required

review_triggers:
  - added_business_field
  - newly_enabled_apm_feature
  - logging_framework_change
  - third_party_observability_change
  - incident_or_sensitive_data_detection
  - new_processing_purpose
  - retention_or_legal_obligation_change
~~~

A complete policy file **does not automatically ensure every SDK honors it**. Inspect framework loggers, APM agents, collectors, ingress, crash reporters, and every real sink.

### 18.1. Do Not Conflate Policy with Configuration

A flag like `debug.enabled=true` only controls log volume; it **does not define** which data may pass through. Separate logging levels, field allowlists, sensitive-data redaction, access controls, and retention into explicitly governed rules.

### 18.2. New Fields Must Be Blocked Pending Review

If a DTO gains `identity_document`, an object-serializing formatter will accidentally dump it into debug logs. An **allowlist schema** prevents unreviewed fields from appearing until evaluated.

## 19. Pseudocode: Creating Minimal Debug Events

~~~text
function recordDiagnosticEvent(actor, operation, result, context):
    policy = loadApprovedDiagnosticPolicy()
    if policy.isUnavailable():
        return SUPPRESS_NONESSENTIAL_EVENT

    if not isAllowedOperationCode(operation):
        return REJECT_EVENT

    event = {
        operation_code: operation.approvedCode,
        outcome: normalizeOutcome(result),
        error_code: mapToApprovedErrorEnum(result.error),
        duration_bucket: boundDuration(context.duration),
        schema_version: policy.eventSchemaVersion
    }

    if context.hasTrustedDiagnosticReference():
        event.trace_ref = context.approvedTraceRef

    # Never copy context.request, exception objects, headers, or payloads.
    event = validateExactAllowlist(event, policy)

    if event.hasUnexpectedField() or event.containsForbiddenSecret():
        alertSecurityWithoutSecret(event.metadataOnly())
        return REJECT_EVENT

    writeToApprovedSink(event, policy.retentionReference)
    return RECORDED
~~~

The **containsForbiddenSecret** check is only a **supplementary defense**, never replacing allowlists. No scanner can be claimed to catch every secret or personal datum inside arbitrary strings.

### 19.1. Payload-Limiting Schema Pattern

When information is constructed from enums, bounded counts/buckets, and system-governed references, the writable data scope is far narrower than logging arbitrary maps. Replacing an event builder with full exception serialization breaks this design; enforce regression tests.

### 19.2. Cases Needing Exact Audits

An audit event for permission changes or transactions may need strict integrity and distinct evidence, and should not be "minimized to the point of proving nothing". Separate **mandatory, protected audit trails** from **diagnostic debug logs**; they have different purposes, permissions, and retention.

## 20. Handling Exceptions and Crash Dumps

### 20.1. Exception Messages Can Contain Customer Data

A validation failure may construct messages interpolating input values; database drivers may print SQL parameters; SDKs may log full third-party responses. Therefore:

- Prefer stable exception types and error codes.
- Never log `toString()` of requests/entities.
- Do not log `getMessage()` of exceptions from untrusted layers by default.
- Keep stack traces only when genuinely needed; assess literal values and nested causes.
- Never return raw stack traces in customer responses.
- Verify library logging through real integration tests.

### 20.2. Heap Dumps, Thread Dumps, and Core Dumps

Heap dumps or core dumps can hold **in-memory cleartext** like tokens, sessions, request contents, personal profiles, decryption keys, or active data. These are assets of a completely different tier from a log holding error codes.

When capture is mandatory:

1. Evaluate purpose and obtain approval per policy.
2. Capture only on the required scope, host, and moment.
3. Place in an isolated store, encrypted where appropriate, with key/access control.
4. Never upload to broad tickets or push to external services.
5. Enforce a disposal deadline/trigger and record destruction evidence.
6. Check whether analysis tools create temp files, caches, or exports.

**Thread dumps** hold less data than heap dumps, yet thread names, stacks, or contexts can still hold business identifiers; evaluate by actual content.

## 21. Debug Data in CI/CD, Test, and Development Environments

A recurring pattern: production data is copied to test to reproduce a bug, then test logs print entire objects or save HARs into CI artifacts. That expands viewers and copies without serving long-term purposes.

### 21.1. Prefer Reproducing with Synthetic Data

- Recreate identical JSON/schema structures, bounds, and edge cases.
- Generate fictional phone numbers, emails, and addresses unlinked to real people.
- Use mock servers for partner errors.
- Simulate timeouts, retries, invalid payloads, Unicode, and long inputs.
- Use controlled test fixtures and clean up automatically upon completion.

If real data must be used under exception, enforce scope, duration, approver, permissions, storage location, and cleanup procedures for snapshots/logs/attachments. Never auto-downgrade data labels merely because the environment is named test.

### 21.2. Secrets and Environment Variables

Never print whole environments, Kubernetes Secrets, application properties, CI variables, or process debug dumps to troubleshoot configs. Record only **permitted config key names** or present/absent status, never values.

~~~text
Inappropriate:
CONFIG_DUMP DATABASE_URL=jdbc:...password=...

Better:
config_key=database_connection
config_status=present
validation_result=FAILED
error_code=INVALID_CONFIGURATION
~~~

### 21.3. Test Artifacts Also Require Retention

A `test-failure.log`, UI test video, screenshot, and container dump may be downloaded or kept in CI longer than test environments themselves. Bound permissions, expiry, and inspect copies across CI systems, storage, and tickets.

## 22. Access Control and Obligations at Observability Systems

A centralized log store often lets operators search millions of events. Even when each event is minimized, **search privileges and correlation ability** can still reveal activities.

### 22.1. Role-Scoped Access

Example roles:

| Role | Valid Need | Do Not Permit by Default |
|---|---|---|
| On-call engineer | Troubleshoot bugs in assigned service | Viewing all systems and all sensitive copies |
| Support | Look up ticket processing status | Accessing full logs containing infra secrets |
| Security investigator | Investigate assigned events | Copying all payloads to personal laptops |
| Compliance/privacy reviewer | Verify policies and processing records | Receiving all raw logs |
| Observability admin | Administer platform | Reading business cleartext without operational duty |
| APM vendor | Operate per service terms | Using payloads for other purposes or keeping past expiry |

Some platforms cannot cleanly separate admin duties from data-read rights. In such cases, assess risks, restrict ingested inputs, and add compensating controls—never collect extra data because a tool lacks granularity.

### 22.2. Exports/Searches Require Controls

Dashboard view rights do not grant rights to download all logs. Govern exports, SIEM APIs, dashboard sharing, email/chat alerts, and third-party integrations as data egress points.

### 22.3. Preventing Inference Across Multiple Signals

A trace reference, exact timestamp, route, and tenant code can combine with another data map to identify customers. When collecting metadata, evaluate **linkability and cumulative scale**, never concluding "no name means safe".

## 23. Retention: Keep Only as Long as Needed for Diagnostics

No single debug retention day-count fits all organizations. Durations must follow **purpose, business needs, legal/contractual conditions, and incident resolution capability**, approved per asset group.

| Data Type | How to Determine Retention |
|---|---|
| Aggregated health metrics | By trend analysis needs and cost |
| Safe application events | By operational window, investigation, and approved requirements |
| Detailed error traces | By diagnostic need under restricted scope |
| Crash dumps/heap dumps | By investigation case, review date, and deletion plan |
| Security audit logs | By separate obligation/investigation rules, not merged with routine debug |
| Support attachments | By ticket, purpose, and contract bounds |
| CI/test artifacts | Usually short per run cycle, yet policy-justified |
| Downstream copies | By permissions and responsibilities of each system/recipient |

### 23.1. Do Not Infer TTL from Label Tier

Confidential does not automatically mean "7 days", and Internal does not automatically mean indefinite. A low-data debug event may still link to individuals; a validly retained audit event may require long-term protection. **Classification governs protection; retention defines why and how long kept.**

### 23.2. Retention Under Legal Hold

If a valid preservation requirement exists, document scope, competent authority, access controls, and review milestones. Never use holds to retain all debug logs indefinitely; conversely, never delete held data merely because routine TTL expired.

### 23.3. Data in Search Indexes, Archives, and Object Storage

Many platforms span multiple tiers: hot search, cold archives, rehydrated indexes, caches, exports, backups. Deleting from a UI does not necessarily erase all copies. Map handling scope and deletion/rotation mechanisms for every tier.

## 24. Deletion, Backups, and Restores for Debug Data

**Masking in a dashboard is not deleting from the log store.** Upon expiration or valid data handling requests, track:

1. Primary log store/index.
2. Retention tiers, archives, and rehydration.
3. Collector queues/buffers/spill files.
4. Support tickets, screenshots/HARs, alert emails/chats.
5. Debug downloads on personal machines.
6. SIEM/APM backups/snapshots and tests.
7. Relevant vendors/recipients.
8. Data extracted into incident reports or AI evaluations.

### 24.1. Post-Restore Handling

If a backup predates valid deletion, restoring can bring back expired debug data. Systems must reconcile **current deletion state, retention state, and access permissions** before serving restored indexes.

### 24.2. Do Not Promise Instant Deletion Across All Backups

Some immutable backups do not support immediate single-record erasure. Assess obligations, rotation schedules, access restrictions, restore rules, and re-deletion mechanisms with real evidence. Never treat immutability as an automatic exemption from handling requirements.

### 24.3. Deletion Evidence Must Also Be Minimal

Record asset reference, count of handled items, job ID, timestamp, policy, and outcome; never copy the deleted content into confirmation reports.

## 25. Data Inventory and Data Map for Debug Data

An observability inventory entry should distinguish **data producers**, **source filters**, **receiving stores**, **accessing parties**, and **copies**.

### 25.1. Illustrative Data Map

~~~mermaid
flowchart LR
    A["Application / API"] -->|Approved safe events| B["Log collector"]
    A -->|Safe span attrs| C["Trace backend"]
    A -->|Low-cardinality metrics| D["Metrics backend"]
    B --> E["SIEM / log index"]
    E -->|Metadata alert| F["Incident ticket"]
    E -->|Approved archive| G["Archive / backup"]
    C -->|Controlled diagnostics| H["On-call dashboards"]
    F -->|Case-approved evidence| I["Protected investigation store"]
    A --> J["Business DB retains raw data under separate controls"]
~~~

Every arrow is a **potential sharing point**. Sending logs to an APM vendor or pasting alerts into tickets widens viewers and creates a new retention policy.

### 25.2. Sample Inventory Metadata

~~~yaml
asset_id: observability.delivery_api.safe_events
data_category: diagnostic_metadata
source_service: delivery-api
collection_purpose: troubleshoot_operational_errors

classification:
  internal_label: INTERNAL_OR_HIGHER_AFTER_REVIEW
  linkable_reference_present: true
  cia_impact_review_reference: approved_review_record

collection:
  schema_reference: SAFE-DEBUG-EVENT-v2
  approved_fields:
    - operation_code
    - error_code
    - route_template
    - duration_ms
    - trace_ref
  raw_http_payload_allowed: false
  credentials_allowed: false

lineage:
  producer: delivery-api
  collector: approved-log-collector
  stores:
    - protected-log-index
    - approved-archive-if-applicable

governance:
  data_owner_role: delivery_service_owner
  custodian_role: observability_platform
  security_reviewer_role: security_engineering
  retention_policy_reference: APPROVED-DIAGNOSTIC-RETENTION
  deletion_process_reference: APPROVED-LOG-DELETION
  review_triggers:
    - schema_change
    - logging_agent_change
    - new_external_observability_provider
    - sensitive_data_incident
~~~

Names and values are illustrative. **Never infer real classification from the word "safe_events"**; verify actual emitted outputs and reference linkability.

## 26. Debug Data Security Test Suite

A system can pass business unit tests while still leaking data to logs upon failure. Therefore, test suites must inspect **every enabled sink in the test environment**.

| Test Case | Result to Verify |
|---|---|
| POST with mock phone number and address | Raw payload does not appear in logs/traces |
| Authorization header carrying mock token | Token absent from stdout, collector, APM, exceptions |
| Invalid JSON with mock sensitive string | Normalized error code; input never echoed |
| DB timeout with mock bind parameter | Bind values and connection password never logged |
| Enable DEBUG/TRACE | Does not turn on raw body logging |
| HTTP client library logger | Does not print sensitive URL queries/headers |
| Error handler serializes exception | Does not leak raw exception data |
| File upload parse error | Logs MIME/stage; never holds file in logs |
| PDF/image with mock data | Never captures raw image in alerts or tickets |
| Message routed to DLQ | DLQ classified, role-scoped, and TTL-governed separately |
| Crash report | Never uploads out-of-scope real data |
| Client screenshot/session replay | Sensitive regions never captured unintentionally |
| Metrics with mock user ID | User ID never appears as a metric label |
| Trace baggage carrying custom header | Sensitive data not propagated |
| Policy metadata missing | Never falls back to raw logging |
| Event gains new field | Allowlist does not auto-open the field |
| Log schema receives arbitrary map | Rejected or stripped of invalid fields |
| APM connector failure | Never switches to raw logging to "debug" |
| Temporary debug session expires | Stops collecting; locked/deleted per policy |
| User outside investigation group | Cannot view/download evidence store |
| Alert sent to email/chat | Contains only approved metadata |
| Restore old log archive | Re-applies active retention, deletion, and permissions |
| Production data copied to test | Does not auto-downgrade classification or strip protections |
| Multiple records in failing batch | Never dumps entire batch into logger |
| AI prompt with mock sensitive content | Prompt/tool payloads not stored against policy |

### 26.1. Using Mock Sentinels to Test for Leaks

Inject **unique fictional strings** into test data, e.g.:

~~~text
Synthetic phone: 0900001234
Synthetic token marker: FAKE_TOKEN_TEST_ONLY_7XQ3
Synthetic address: 99 Example St, Mock City
~~~

Trigger failure paths and search for sentinels in **logs/traces/alerts/artifacts produced during testing**. Any match demands investigating the leak path. Sentinels are fake; never use real credentials and never inject into production without valid purpose, permissions, and testing procedures.

**Finding zero sentinels does not guarantee absolute safety**, as tests may miss some logging paths, formats, or dependencies. Pair testing with code review, config checks, and collector permission inspection.

### 26.2. Critical Negative Tests

- Never accept raw values when a mask transform fails.
- Never accept logging objects absent from allowlists.
- Never enable full payloads via a client-supplied debug flag.
- Never allow bulk log exports merely because a user can view dashboards.
- Never treat a missing label as Public.
- Never downgrade source data labels simply because output was masked.

## 27. Monitoring Policy Effectiveness

Operational metrics should measure **actual data reduction and diagnostic capability**, not total log line counts.

| Metric | Governance Value |
|---|---|
| Ratio of events with allowlist schemas | Detects arbitrary payload paths |
| Count of credential/PII findings in sinks | Tracks incidents and control quality |
| Ratio of errors with error codes and trace refs | Checks diagnosability without payloads |
| Count of D3 debug sessions, scope, and expiry dates | Prevents indefinite elevated diagnostics |
| Log volume by service/field group | Spots unnecessary data growth |
| Count of unreviewed new fields | Assesses schema-change risk |
| Ratio of alerts/tickets holding only minimal metadata | Reduces spread into other systems |
| Test pass rate across logs/traces/APM/CI | Proves multi-sink leak prevention |
| Ratio of sources with inventory + retention | Covers diagnostic data streams |
| Overdue debug copies | Measures lifecycle/deletion execution |
| Resolution time using D0–D2 | Verifies minimal signals suffice operationally |
| Bugs fixed without opening raw payloads | Measures diagnostic design effectiveness |

**Never optimize "fewest logs possible" to the point incidents become undiagnosable.** The criterion is **collecting enough needed evidence with the least sensitive data**, while meeting approved audit and operational requirements.

## 28. When Sensitive Data Is Discovered Already Logged

Suppose in a release, middleware printed entire request bodies to logs. Upon discovery, fix both code and already-existing copies.

Reference workflow:

1. **Halt further collection:** disable raw logging, deploy safe config, avoid restarts creating unneeded dumps.
2. **Scope the incident:** identify service, log field, timeframe, environment, data category, request count, and sinks.
3. **Restrict access:** temporarily revoke broad export or search permissions on affected logs where appropriate.
4. **Trace lineage:** log buffers, collectors, SIEM, APM, alerts, tickets, downloads, archives, backups, and vendors.
5. **Assess impact:** affected subjects, data types, C/I/A, exploitability, and who accessed.
6. **Preserve valid evidence:** record metadata and keep strictly scoped artifacts under tight permissions.
7. **Coordinate competent teams:** Security/Privacy/Legal assess obligations and situational responses.
8. **Remediate copies:** delete, restrict, rotate, or request recipient action per valid basis; do not overlook backups.
9. **Regression test:** logs, errors, traces, APM, metrics, CI, webhooks, tickets.
10. **Close with evidence:** state verified parts, uncontrollable parts, and open follow-ups.

**Deleting log lines in a dashboard does not guarantee removal from archives or downloads.** If real tokens leaked, beyond handling copies, evaluate **revoking/rotating credentials and investigating unauthorized access** per incident runbook.

## 29. Common Anti-Patterns

| Mistake | Consequence | Fix |
|---|---|---|
| Log full requests "to debug later" | Broadly duplicates sensitive data | Minimal metadata per use case only |
| Redact only at SIEM | Raw data hit buffers, disks, or agents | Filter at source before writing |
| Enabling DEBUG auto-serializes DTOs | Leaks data immediately on level change | Log schema allowlists independent of level |
| Error logs carry uncontrolled exception messages | Can expose input, SQL, or credentials | Error codes and inspect stacks/messages |
| Label Confidential then log raw | Labels do not reduce collected data | Omit unneeded fields |
| Plain-hash user IDs and call anonymous | Guessable and linkable | Check HMAC/refs, permissions, obligations |
| Put email into trace baggage | Propagates data across many services | Minimal baggage; strip at trust boundaries |
| Metric tags use order IDs | Leaks info and causes huge cardinality | Enums/buckets/route templates |
| Send full payloads to APM SaaS | Creates out-of-scope sharing | Select fields and assess vendor |
| Log AI prompts/RAG context on errors | Leaks histories, docs, and secrets | Model/tool/error metadata only |
| Log bind parameters for slow SQL | Puts business data into logs | Query fingerprints and timings |
| Treat DLQ as "unimportant logs" | Holds raw sensitive events long-term | Permissions, TTL, replay/deletion handling |
| Capture HARs and post to wide tickets | Leaks cookies, headers, and responses | Synthetic tests, strip content, restrict access |
| Copy prod to test without keeping labels | Pushes raw data into CI and debug | Prefer synthetic and controlled exceptions |
| Enable raw debug service-wide | Large blast radius, hard to clean | Narrow, time-bounded sessions |
| Enable sampling and assume safety | Retained samples still carry payloads | Sampling + minimization independently |
| Delete only hot index | Archives/exports/backups retain data | Data map and per-copy remediation |
| Missing policy falls back to logging raw | Bypasses controls during incidents | Fail safe; drop non-essential events |
| Keep logs forever because "might need" | Grows surface and risk | Retention by purpose and obligations |
| Use masking instead of deletion | Raw data stays in DBs/backups | Separate lifecycle workflows |
| Observability admins see everything | Overly broad access and data concentration | Least privilege; trim payloads at source |
| Treating a policy YAML as done | Agents/sinks remain unverified | Integration tests and runtime checks |

## 30. Case Scenarios

### Scenario A — Request Logging in Spring Boot

A Spring Boot API uses middleware to log the full JSON request on 4xx errors. Requests contain customer name, phone, and address. Engineering proposes enabling this logging only at DEBUG level.

**Question:** Why is that insufficient? Which signals should replace it?

**Hint:** When DEBUG turns on, full payloads are still logged. Use route template, validation error enum, approved field names, schema version, duration, and trace ref—never serialize request objects. Check exception handlers and APM too.

### Scenario B — Slow Database

Operations enabled full SQL logging with bind parameters because a customer lookup query was slow. Logs contain phone numbers in WHERE clauses and database credentials in DSNs.

**Question:** How can it still be diagnosed?

**Hint:** Log query template/fingerprint, duration, execution-plan reference, connection pool metrics, and error category. Restrict access to plan tools; keep sensitive values out of SQL logs and connection strings.

### Scenario C — Trace Baggage Carrying Email

Service A inserts user email into baggage to correlate errors. Baggage traverses five microservices and one partner.

**Question:** Where is the flaw?

**Hint:** Metadata crosses boundaries, creates multiple copies, and expands recipients. Use lower-sensitivity trace references/IDs, restrict propagated fields, and strip headers at trust boundaries and per-service logs.

### Scenario D — Debugging AI Models

An AI integration team enabled logging full prompts, responses, and RAG documents to SaaS observability to diagnose structured-output failures.

**Question:** What info is sufficient and what conditions must be checked?

**Hint:** Model/prompt template version, schema ID, validation errors, token count, latency, retries, trace ref. Raw docs/prompts belong only in narrow, authorized investigations with approved conditions—never auto-shipped to SaaS.

### Scenario E — Crash Dumps

An app has a rare crash; an engineer wants to auto-generate heap dumps and attach them to broad team tickets. Heaps can contain access tokens and customer data.

**Question:** What is a safer workflow?

**Hint:** Try lower-data diagnostics first; if dumps are necessary, use an isolated store, restricted access, case ID, expiry, audit, strip secrets where feasible, and track copies through deletion.

### Scenario F — Alerts Containing Personal Info

A production alert posts `"customer email X failed"` into a large chat channel. Operators redacted emails in SIEM, yet the alert bot still sends the original value.

**Question:** Why did the policy fail?

**Hint:** Not all sinks were inventoried; filter at source and inspect what the alert/bot actually receives, plus chat retention, permissions, and posted copies.

### Scenario G — Sampling Only 1%

Operations keeps 1% of HTTP traces, yet each trace carries raw Authorization headers, addresses, and phone numbers.

**Question:** Does this satisfy minimization?

**Hint:** No; reducing trace count does not remove sensitive values from retained traces. Strip fields at source before sampling, reduce attributes, enforce access, and set retention.

### Scenario H — Debug Data in CI

A failing staging test prints environment configuration variables and request/response dumps; CI keeps artifacts in a shared download bucket.

**Question:** What needs fixing?

**Hint:** Use synthetic tests, never print env values, apply log schema allowlists, isolate CI artifact permissions, set retention expiry, scan for mock markers, and dispose of created artifacts.

### Scenario I — Deleting Logs After a Valid Request

A customer's deletion request was processed in the primary system, yet their phone number remains in log archives and support tickets.

**Question:** Does dashboard masking solve this?

**Hint:** No. Evaluate obligations/exceptions, inventory each store, execute handling at source and downstream, check backups/restores, and record evidence without storing deleted contents.

### Scenario J — Forgotten Elevated Debug Mode

Detailed debug logging was enabled for an incident one afternoon, yet weeks later remains active across all tenants.

**Question:** Which controls were missing?

**Hint:** Case/tenant/request scoping, auto-expiry, approvers, live config verification, overdue alerts, review of collected data, and policy-governed copy deletion.

## 31. Debug Data Minimization Implementation Checklist

- [ ] Listed all collection points across logs, traces, metrics, APM, crash dumps, tickets, CI, and clients.
- [ ] Defined concrete purposes for each diagnostic event type.
- [ ] Asked whether error codes, statuses, counts, or durations can replace payloads.
- [ ] Enforced event schema allowlists and rejected arbitrary object serialization.
- [ ] Never log passwords, secrets, access tokens, OTPs, raw cookies, or private keys.
- [ ] Never log full HTTP bodies, query strings, headers, SQL binds, or prompts when unneeded.
- [ ] Filtered at source before collectors, sampling, buffers, exporters, and APM.
- [ ] Prevented DEBUG/TRACE levels from enabling raw payload logging.
- [ ] Classified logs by actual content, scope, and linkability, not folder names.
- [ ] Maintained separate policies for Confidential/Restricted and unknown data.
- [ ] Enforced controls by role, tenant, purpose, action, search, and export rights.
- [ ] Ensured trace baggage holds no sensitive data outside approved scope.
- [ ] Kept user IDs, emails, order IDs, and unneeded high-cardinality values out of metric labels.
- [ ] Prevented database/ORM logs from printing bind values or credentials.
- [ ] Applied separate permissions, retention, and lifecycles to DLQs, retry queues, and event replays.
- [ ] Prevented AI/LLM observability from auto-exporting prompts, RAG docs, and tool outputs.
- [ ] Audited client/mobile/crash SDKs and screenshot/session replay.
- [ ] Established elevated debugging workflow with case ID, approval, scope, expiry, and isolated store.
- [ ] Preferred synthetic data for test/dev; never auto-downgraded labels when copying production.
- [ ] Included all observability systems and vendors in data inventory/data maps.
- [ ] Separated audit/security logs from debug logs by purpose and obligations.
- [ ] Based retention on justification and triggers, never solely on labels.
- [ ] Addressed copies across archives, tickets, exports, devices, backups, and downstream systems.
- [ ] Re-checked deletion states and active permissions after restores.
- [ ] Tested with mock sentinels across 4xx/5xx errors, timeouts, parsing, retries, and CI.
- [ ] Tested schema drift, unavailable policy, new formatters, and third-party libraries.
- [ ] Monitored data leak occurrences, collection scope, and overdue debug sessions.
- [ ] Established an incident workflow for real data discovered in logs.
- [ ] Assigned owners/custodians/reviewers, policy versions, evidence, and re-review schedules.

---

**Key Takeaways:** **Debug data minimization** is the discipline of **not creating copies of sensitive data when unneeded for diagnostics**. Start with structured events, error codes, statuses, latencies, counts, and controlled references; apply **allowlists and source-side filtering** before writing logs/traces, rather than relying on SIEM redaction or sampling. When deep investigation is unavoidable, open sessions with narrow scope, approvals, expiry, and isolated storage. All logs, traces, crash dumps, tickets, archives, backups, and test data still require **classification, authorization, retention, deletion, and verification** across the entire lifecycle.
