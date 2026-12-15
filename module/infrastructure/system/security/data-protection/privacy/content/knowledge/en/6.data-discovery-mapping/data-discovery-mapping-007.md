# Data in Logs, Metrics, and Traces

## 1. Learning Objectives and Context

Software systems typically generate three categories of observability data: **logs** recording events, **metrics** measuring system fluctuations, and **traces** representing a task's path across components. They are very useful for operations, debugging, performance measurement, and detecting information security incidents. However, observability data is not automatically anonymous: IP addresses, emails, account IDs, access histories, paths, tokens, data inside error messages, or tracing attributes can disclose user information.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, the lesson **Data in Logs, Metrics, and Traces** belongs to the **Data Discovery and Mapping** chapter. The goal is to make personal data visible across the full chain **application → agent/SDK → collector → storage → dashboard/alert → recipients/copies**, then decide what to collect, what to strip, who may view it, how long to keep it, how to delete it, and how to fulfill data subject rights.

After this lesson, learners will be able to:

1. Distinguish logs, metrics, and traces by structure, purpose, and how they carry personal data.
2. Find **direct, indirect, inferred**, and potentially sensitive personal data inside telemetry.
3. Map emission sources, transmission paths, collectors, exporters, storage locations, and recipients.
4. Design **Privacy by Design**: avoiding logging unneeded info, normalizing attributes, restricting permissions, minimization, and retention.
5. Explain the distinct risks of **metric labels, trace attributes, baggage, exemplars, session replay, and alerts**.
6. Analyze requirements for transparency, processing basis, vendor governance, data transfers, and rights fulfillment.
7. Propose testing, privacy impact assessments (PIA/DPIA), and incident response measures when telemetry contains sensitive data.

**Central question:** Can an operations team prove that telemetry contains only information genuinely needed for a defined purpose and reaches only authorized systems, people, and recipients?

> **Legal scope:** Depending on context, IP addresses, user IDs, cookies, device identifiers, and combined data can be personal data. Processing basis, sensitive data conditions, retention limits, rights, cross-border transfers, and retention exceptions must be checked against applicable law. Examples in this lesson are technical and governance guidance, not uniform statutory mandates for every country.

## 2. How do logs, metrics, and traces differ?

| Data type | Operational purpose | Common structure | Privacy risks |
| --- | --- | --- | --- |
| **Logs** | Record specific events: errors, logins, accesses, state changes | Timestamp, severity, event, message, attributes | Free-text messages, URLs, headers, bodies, emails, IPs, errors containing input values |
| **Metrics** | Track error rates, latency, traffic, and resources over time | Metric name, value, labels/attributes, timestamp | Per-individual identifying labels, overly small groups, linkage via exemplars |
| **Traces** | Locate bottlenecks/failures along a request's path across services | Trace ID, span ID, duration, attributes, events | Full URLs, user attributes, exceptions, baggage propagating across boundaries |

**Logs** answer "what happened?". **Metrics** answer "what are the trends and scale?". **Traces** answer "where did the task travel and at which step did an issue occur?".

An aggregate metric may hold less personal info than raw logs, yet attaching email or session ID to a label allows tracking individual users. A randomly generated Trace ID usually contains no name, yet can still link to an account through logs or business systems.

### 2.1. Structured logs

Example log serving error diagnosis:

~~~json
{
  "timestamp": "2026-11-30T02:12:00Z",
  "severity": "WARN",
  "service": "course-api",
  "event": "request_failed",
  "route_template": "/courses/{course_id}",
  "status_code": 503,
  "duration_ms": 932,
  "request_id": "req_example_0042"
}
~~~

These fields can suffice to isolate an error. **Request ID** should be generated without embedding personal data in its structure; whenever a request ID can be correlated to an account, that linkage must still be governed.

Conversely, the following example shows telemetry that should not be logged indiscriminately:

~~~text
WARN failed URL=/reset-password?token=<reset-token>
DEBUG headers={"Authorization":"Bearer <secret>","Cookie":"session=<secret>"}
ERROR request_body={"email":"learner@example.invalid","health_note":"..."}
~~~

Values inside angle brackets and the `example.invalid` address are merely illustrative data. Real values could expose contact info, health details, or enable login session hijacking.

### 2.2. Labeled metrics

An aggregate counter can carry technical labels:

~~~text
http_requests_total{service="course-api",route="/courses/{id}",status="200"} 1284
~~~

A counter to avoid:

~~~text
http_requests_total{email="learner@example.invalid",session_id="session_example_123"} 1
~~~

In the second example, every email or session becomes a distinct time series label. This both drives up storage costs due to high label variability (*high cardinality*) and can build per-person activity profiles.

### 2.3. Traces with multiple spans

~~~mermaid
flowchart LR
    A[HTTP POST /enroll] --> B[Span: enrollment-api]
    B --> C[Span: enrollment-service]
    C --> D[Span: database]
    C --> E[Span: notification]
~~~

A trace represents a processing journey; each span can record operation type, duration, and status code. The danger lies in attaching URLs with private parameters, SQL bind values, emails, queue contents, or exception messages carrying user input. One safe span does not mean the entire trace is safe: inspect the **full path and propagated data**.

## 3. Which Fields Can Hide Personal Data?

When discovering telemetry, do not search only for columns named "personal_data". Inspect auto-generated fields, custom fields, and free-text content.

| Location | Example data to inspect | Risks |
| --- | --- | --- |
| HTTP access logs | IP, full URL, referrer, user agent | Links activity to individuals/devices |
| Authentication logs | Account ID, IP, timestamp, and device | Builds login history, locations, habits |
| Application messages | Email, name, phone concatenated into strings | Leaks info via logs and alerts |
| Request/response capture | Headers, cookies, tokens, forms, attachments | Exposes secrets and sensitive info |
| Database diagnostic logs | Query values, parameters, identifying keys | Copies business data into monitoring stores |
| Exceptions / stack traces | Error messages, function arguments, paths, local variables | User data appears in debug messages |
| Metric labels | User ID, session ID, email, IP, paths containing IDs | Tracks individual activity and spikes cardinality |
| Trace attributes / events | URLs, account IDs, queries, error contents | Links across multiple services |
| Trace baggage | Key-value pairs propagated across services | Spreads data to unintended recipients |
| Metric exemplars | Links data point to trace ID | Lets viewers open traces from aggregate metrics |
| RUM / session replay | Clicks, DOM, screenshots, inputs | Captures overly detailed personal actions/context |
| Alerts, tickets, chat | Log copies, dashboard screenshots, query links | Broadens the audience of recipients |
| Exports / backups | CSV files, snapshots, redundant stores | Data persists beyond original lifecycle |

**Direct data** may be email or phone number. **Indirect data** may be IP, device ID, or request ID linkable to an account. **Inferred data** may emerge from timestamps, paths, and browsing behavior.

For example, a system never asks about health conditions yet logs that a learner frequently views courses on medical conditions. URL history combined with account ID can reveal or create assumptions about sensitive information, even when those assumptions are wrong.

## 4. Prominent Risks of Application Logs

### 4.1. Do not log full requests and responses by default

Full-payload debug mode is convenient when hunting bugs, yet can log:

- Access tokens, refresh tokens, API keys, session cookies, and verification codes.
- Emails, phone numbers, addresses, payment details.
- Support ticket contents, messages, learning scores.
- Health info or file attachments.
- Query strings holding password reset tokens or account IDs.
- HTTP headers automatically carrying user details.

Log **event code, route template, status, error class, request ID, and processing duration** as needed; avoid interpolating raw bodies, URLs, or sensitive arguments into messages.

**Example to avoid:**

~~~python
# Illustrates risky logging practice:
logger.error(f"Enrollment failed for payload={request.json()} error={exc}")
~~~

**Example to aim for:**

~~~python
# Pseudocode illustrating structured logging with approved fields:
logger.error(
    "enrollment_failed",
    extra={
        "service": "enrollment-api",
        "route_template": "/courses/{course_id}/enroll",
        "status_code": 409,
        "error_code": "already_enrolled",
        "request_id": safe_request_id,
    },
)
~~~

Do not assume exceptions are safe; error messages can echo input values. Stable error codes generally serve operational needs better with far lower privacy risk.

### 4.2. Logs are generated across many layers

Logs are not created solely when developers call a logger directly. Frameworks, middleware, HTTP gateways, CDNs, WAFs, reverse proxies, databases, service meshes, queues, container runtimes, and APM tools can **automatically add fields**. When inventorying, inspect every layer that can see bodies, full URLs, IPs, headers, tokens, or user identifiers.

### 4.3. Prolonged DEBUG mode magnifies risk

Temporary debug settings substantially increase data capture. Limit **affected service, error scope, allowed fields, activator, expiration window, and turn-off procedure**, and inspect generated copies. Switching log level back to INFO does not automatically delete older records in backends, alerts, or tickets.

## 5. Distinct Risks of Metrics: Labels and Cardinality

Metrics should provide system figures at an appropriate level: error rates, latency, request volume per technical route, and resource health. Placing personal identifiers into labels is usually unnecessary for these goals.

| Label | Practical assessment |
| --- | --- |
| service | Typically appropriate for grouping by service |
| environment | Typically appropriate for grouping by environment |
| route template | Better than URLs containing specific identifiers |
| status class | Technical grouping with a small value set |
| error code | Can be appropriate if it leaks no personal data |
| email | Avoid because it contains personal info |
| user ID | Avoid because it can track learners over time |
| session ID | Avoid because it ties a time series to a session |
| IP address | Avoid as a metric label unless genuinely needed |
| full URL | Avoid if it contains path parameters or private queries |

**Alternative:** count requests by normalized route, status group, or error class; measure latency via histograms. If a valid need exists to investigate an individual's actions, evaluate using a **separately governed audit system** with defined purpose, access controls, and appropriate retention schedule.

### 5.1. Exemplars also need control

An aggregate metric can attach an **exemplar** linking to a specific request's trace. Even if the metric lacks email, letting dashboard viewers open traces containing personal data creates a linkable flow worth noting. Evaluate trace viewing rights, retention, attributes, and individual traceability.

### 5.2. Very small groups can be inferred backward

An aggregate count for a course with only two learners can expose information when combined with a known enrollment roster. The absence of names or emails in labels does not prove data is anonymous.

## 6. Distinct Risks of Distributed Tracing

In distributed tracing, a task may cross API gateways, services, databases, queues, and external providers. **Trace ID** and **span ID** connect the steps. Under normal design, these IDs are not user content, yet they can trace back to an account through logs or business systems.

### 6.1. Span attributes

Attributes to review include:

- Full HTTP URLs and query parameters.
- Headers, cookies, authorization.
- User ID, email, phone number, profile ID.
- SQL queries containing parameters with personal data.
- Queue contents or payloads from third parties.
- Exception messages, events, and stack traces.
- Custom application attributes carrying sensitive inferences.

Prefer **route templates**, operation names, status codes, durations, error classes, and fields needed for diagnostics.

### 6.2. Baggage is data that propagates

**Baggage** carries key-value pairs across tracing context. It can travel across many services and even organizational boundaries. **Never put emails, tokens, phone numbers, health data, or sensitive attributes into baggage.**

Example to avoid:

~~~text
baggage: learner_email=learner@example.invalid,health_status=...
~~~

Even seemingly harmless values like a group label must be checked if the group is small enough to infer individuals.

### 6.3. Sampling does not eliminate PII

Sampling reduces the number of retained traces/logs, yet selected records **can still contain personal data**. With tail sampling, collectors may even buffer data temporarily before deciding whether to sample. Manage **buffers, queues, transit paths, filters, and temporary retention limits**; never treat a low sampling rate as proof of privacy compliance.

## 7. Bidirectional Discovery: Sources and Ingestion Destinations

An effective data discovery program surveys both sides simultaneously:

**From emission sources:** which telemetry do web/mobile apps, RUM SDKs, APIs, gateways, databases, queues, agents, and instrumentation emit?

**From receiving destinations:** which datasets do log/metric/trace backends, exporters, dashboards, alerts, tickets, chats, reports, and backups hold or receive?

Looking only at app code misses automated SDKs. Looking only at the backend misses flows sent straight from browsers to vendors.

| Source | What to check |
| --- | --- |
| Browser / mobile | RUM, crash reports, session replay, third-party SDKs, form inputs, URLs |
| CDN / load balancer / WAF | IP, user agent, referrer, full URL, headers |
| API gateway / service mesh | Access logs, tracing middleware, request/response capture |
| Backend | Loggers, exception handlers, application metrics, spans |
| Database / cache | Slow query logs, diagnostic events, identifying keys |
| Queue / stream | Headers, payloads, correlation IDs, trace context |
| Container / host | Stdout, syslog, agents, audit events |
| Collector | Transforms/filters, exporters, retry queues, and buffers |
| Monitoring backend | Indexes, metric stores, trace stores, dashboards, export permissions |
| Alerts / tickets | Notification content, attachments, query links, log copies |

### 7.1. Discovery questions to answer

1. Who owns the data source and processing purpose?
2. Which fields are **actually** emitted, including SDK defaults?
3. Whom does the data relate to? Can it link to accounts via other systems?
4. Are all requests logged or only errors? Do log levels and sampling differ by environment?
5. Which agents, collectors, exporters, and backends receive the data?
6. Which third parties and subprocessors may receive or access it?
7. Where are storage regions, remote access locations, and processing countries?
8. Who can query, open traces, export, or share dashboards?
9. Are there retention limits and deletion methods for primary stores, backups, queues, alerts, and tickets?
10. Which changes would cause more data to be collected or routed to a new recipient?

## 8. Telemetry Data Flow Map

~~~mermaid
flowchart TD
    A[Web/mobile SDK] -->|RUM if enabled| B[External APM]
    C[CDN/API gateway] -->|Access logs| G[Agent/collector]
    D[Backend services] -->|Logs, metrics, traces| G
    E[Database] -->|Diagnostic logs| G
    F[Queue/stream] -->|Events| G
    G --> H[Filter and normalize]
    H --> I[(Log store)]
    H --> J[(Metric store)]
    H --> K[(Trace store)]
    I --> L[Dashboards/queries]
    J --> L
    K --> L
    L --> M[Alerts: email/chat/pager]
    L --> N[Tickets, exported files]
    I --> O[Backups or long-term archive]
~~~

This is an illustrative diagram; real systems may have multiple collectors, exporters, and flows going straight from browsers to vendors. A good diagram adds **data categories, purpose, owner, recipients, processing region, retention, and protection level** to each edge.

### 8.1. Data flow and data inventory differ

**Data flow mapping** explains **where data travels from and to**. **Data inventory** explains **which datasets exist, what they contain, who is accountable, and what they are used for**. The two tools support each other: diagrams alone miss exact fields, while inventories alone miss transmission paths and copies.

### 8.2. Flows reaching multiple destinations must all be recorded

One collector may send logs to backend A while forwarding copies to error-tracking tool B or security platform C. Each destination has distinct permissions, processing regions, retentions, and contracts. "The collector processed it" does not establish that the entire flow is governed.

## 9. Sample Data Inventory for a Log Dataset

| Attribute | Sample answer |
| --- | --- |
| Dataset name | Application logs of course-api |
| System owner | Learning platform team |
| Data subjects | Authenticated learners |
| Purpose | Troubleshoot API errors and maintain service quality |
| Telemetry type | Structured logs |
| Expected fields | Timestamp, severity, route template, status code, error code, request ID |
| Fields needing review | Free-text message, IP, user ID in legacy config |
| Source | Backend course-api production |
| Transit points | Internal agent and collector |
| Receiving store | Approved log backend |
| Third parties | Monitoring vendor if actually present |
| Processing location | Per verified storage/access regions |
| Protections | Allowlist, access control, appropriate encryption, access logs |
| Retention | Per approved retention schedule |
| Deletion / rights | Workflow to locate, restrict, or delete per applicable obligations |
| Owner and review schedule | Service owner and observability lead |

### 9.1. YAML documentation template

~~~yaml
# Illustrative template, not a mandatory product schema.
dataset_id: course-api-application-logs
telemetry_type: logs
source_service: course-api
environment: production
data_subjects:
  - authenticated_learners
purpose: diagnose_api_errors
expected_fields:
  - timestamp
  - severity
  - route_template
  - status_code
  - error_code
  - request_id
personal_data_risks:
  - request_id_linkable_to_account
  - free_text_message_may_include_email
source_controls:
  - no_request_body_logging
  - no_auth_headers_or_cookies
  - allowlisted_structured_fields
pipeline:
  - component: internal_collector
    action: filter_and_route
destinations:
  - backend: approved_log_store
    retention: defined_by_approved_schedule
    access: on_call_least_privilege
    region: verify_actual_location
third_parties: verify_current_recipients
rights_process: approved_review_and_response
owner: course_platform_team
review_triggers:
  - new_field
  - debug_mode
  - new_sdk
  - new_exporter
  - retention_or_region_change
~~~

Values like **verify_actual_location** mark places requiring assessment completion, **not a met status**. Production records must link real evidence of configs, contracts, permissions, retention limits, and tests.

## 10. Detecting PII: Schemas, Configs, and Testing

Do not merely scan log stores with a regex for emails. Personal data can sit in free-text fields, internal IDs, URLs, tracing contexts, or encoded identifiers. Combine:

- **Code/instrumentation inspection:** loggers, middleware, SDKs, and attribute definitions.
- **Configuration inspection:** agents, collectors, exporters, log levels, request capture modes.
- **Schema checks:** standard fields and custom fields added by product teams.
- **Testing with synthetic data:** dummy emails, tokens, user IDs, health inputs to see what passes through.
- **Inspecting output payloads:** check before and after filters, at the backend, and in alerts.
- **Recipient reviews:** vendors and secondary processing described in service terms.

### 10.1. Limits of regex and DLP scanners

Patterns matching emails, phone numbers, and ID numbers can assist discovery, yet produce **false positives** and **false negatives**. Internal user IDs do not necessarily match regex; inferred health data may lack fixed syntactic patterns.

Scanning production stores can also create **new sensitive copies** if all results are dumped to uncontrolled files. When checking real data is necessary, enforce proper scope and permissions, minimize info in results, and govern storage and retention. For testing filter behavior, prefer synthetic fixtures.

### 10.2. Testing the actual data chain

A filter policy stating "do not capture bodies" does not prove another SDK is not capturing bodies in exception breadcrumbs. Verify the **actual path**: source, SDK, collector, exporter, backend, dashboard, and alerts. Controls must withstand adding endpoints and upgrading libraries.

## 11. Privacy by Design from the Emission Source

The order of risk reduction should be:

1. **Do not create unneeded data**: avoid logging tokens, cookies, bodies, or emails unless serving the purpose.
2. **Normalize at the source**: route templates instead of URLs with identifiers; error codes instead of interpolated messages.
3. **Allowlist attributes** in logging, metrics, and tracing.
4. **Filter/mask at the collector** as a defense-in-depth layer.
5. **Restrict export targets and access permissions**.
6. **Set TTL/retention schedules and manage copies**.
7. **Re-test when SDKs, exporters, log levels, or schemas change**.

Backend filtering alone does not solve all risk: beforehand data may have traversed agents, queues, buffers, or external services. Therefore prioritize **minimizing at creation**, combined with defense in depth.

### 11.1. Allowlists are stronger than blacklists in many cases

A blacklist removing only **password** and **email** can miss new fields like **auth_header**, **health_note**, or **contact_address**. With structured telemetry, permitting only approved fields is usually easier to govern. For free-text messages, exercise extra care because data can be interpolated into a single string.

### 11.2. Pseudocode example for pre-export validation

~~~text
function recordTelemetry(event):
    require event.purpose in approved_observability_purposes
    normalized = normalize_route_and_error_codes(event)
    payload = pick_only_allowed_fields(normalized, event.kind)
    payload = remove_secrets_and_sensitive_content(payload)
    require payload contains_no_disallowed_fields
    send_to_approved_collector(payload)
~~~

This is a mental model, **not complete production code**. Checking sensitive data requires combining source controls, schemas, service configs, and tests; never assume a single regex function suffices.

## 12. Hashing, Masking, Pseudonymization, and Anonymization

| Measure | Effect | Limitations |
| --- | --- | --- |
| Redaction | Completely removes fields or values from sent/stored data | Must ensure all paths apply it |
| Masking | Partially obscures values on screen or in exports | Original data may still reside in backend |
| Tokenization | Replaces identifier with a token; maintains controlled mapping | Can be linked back to individuals |
| Pseudonymization | Reduces direct linkage by separating identifiers | Usually remains personal data |
| Hashing | Transforms data into a hash digest | Email hashes can be brute-forced from guessable email lists |
| Aggregation | Summarizes group metrics | Very small groups can still be identified indirectly |
| Anonymization | Removes identifiability per applicable standards/conditions | Must evaluate real-world re-identification risk |

**Example:** Replacing email with SHA-256(email) in logs does not prove anonymity: anyone knowing candidate emails can re-hash to check, and the same hash links behavior across sources. Using HMAC with a secret key reduces external guessing risk, yet the output remains a linkable identifier requiring governance.

**Question to ask:** If you only need to correlate spans within a single request for debugging, do you genuinely need a persistent per-user identifier lasting months?

## 13. Collectors, Exporters, and Buffers as Critical Control Points

A telemetry collector typically ingests data from many apps, normalizes, filters, samples, and routes to one or more targets. Collectors are convenient places to enforce shared rules, while also acting as **concentration points where data from many systems converges**.

### 13.1. Controls to consider

| Location | Controls |
| --- | --- |
| Instrumentation / SDK | Attribute allowlists, disable request bodies and sensitive fields |
| Agent | Restrict inputs, read permissions, secure transport |
| Collector | Reviewed transforms, filters, redaction, routing, and configs |
| Buffer / retry queue | Retention limits, appropriate encryption, failure handling |
| Exporter | Approved destination list, authentication, prevent ad-hoc targets |
| Backend | Access controls, retention, encryption, controlled queries and exports |
| Dashboard / alert | Limit personal fields, sharing permissions, and copies |
| Backups | Lifecycle, access permissions, and policy-aligned restoration |

### 13.2. Defense-in-depth pipeline diagram

~~~mermaid
flowchart LR
    SOURCE[Apps and SDKs] --> GATE[Source-level field limits]
    GATE --> COL[Collector]
    COL --> FILTER[Filter/normalize/route]
    FILTER --> OPS[(Observability store)]
    FILTER --> SEC[(Separate audit store if needed)]
    OPS --> DASH[Permission-scoped dashboards]
    SEC --> AUDIT[Authorized security analysis]
~~~

**Audit logs** may have different integrity and retention requirements from application debug logs. Still, they must respect applicable data protection principles: purpose, necessary fields, permissions, retention limits, and valid legal bases/exceptions.

### 13.3. When filters fail

A system may need a policy rejecting export of unnormalized data to external targets. Conversely, halting all security event logging can hinder attack detection or evidence preservation. Decisions must weigh **purpose, data sensitivity, and risk**, with monitoring for filter failures that avoids logging the blocked payload itself.

## 14. Observability Vendors and Sharing Boundaries

APM, log analytics, RUM, tracing, error tracking, and session replay products often process personal data even when the service purpose is technical monitoring.

Before integrating or expanding, clarify:

1. **Who is the recipient** and do they process on instructions or for independent purposes?
2. **Which fields are actually sent**, including IPs, URLs, device IDs, and SDK defaults?
3. **Does data originate from client or server?** Does it travel directly to the external service?
4. **Where are storage and access** located by region/country? Is there cross-border backup or support?
5. **Which subprocessors** process further and how are changes notified?
6. **Is data reused** to train AI, serve ads, or develop the vendor's own services?
7. **Are retention periods and deletion/return mechanisms** documented and enforced?
8. **Do contracts, DPAs, or appropriate agreements** restrict purpose, security, rights support, incidents, and audits?
9. **Where is evidence** including configs, flow diagrams, audit logs, and current recipient lists?

A vendor may act as a **processor** for storing telemetry on instructions, yet hold a different role for activities where it determines independent purposes. Contractual labels do not override actual processing reality.

### 14.1. SDKs sending straight from the browser

RUM, error reporting, and session replay can send data directly from the browser to the vendor. Your backend filters **do not control** this flow. Inspect client SDK configs and payloads, receiving endpoints, notices, or user choices where applicable.

### 14.2. Cross-border data transfers

Do not look solely at where the primary store sits. Support staff may access from another country; failover queues, alerts, and subprocessors can also create transfer flows. Legal requirements for transfers must be determined under applicable law; never assume all cross-border transfers are banned or that a standard commercial contract alone suffices.

## 15. Transparency, Processing Basis, and Purpose Limitation

Telemetry processing may serve error diagnosis, security, or performance assurance. These purposes must be **explicitly specified**, backed by an appropriate processing basis under applicable law, and proportionate to collected data.

Example:

- **Performance measurement:** error rates and latency by normalized endpoint may suffice.
- **Investigating login incidents:** controlled auth events and request IDs may be needed.
- **Course recommendations:** a different product purpose, not automatically permitted to exploit raw access logs.
- **Continuous individual behavioral tracking:** carries a different risk level, requiring separate assessment of basis, necessity, transparency, and rights.

**"Data is already in the logs" is not a justification for a new purpose.** When another team wants to use access history to score learners or infer sensitive traits, secondary use and impact assessments must be evaluated rather than treating it as routine operational convenience.

User notices must reflect actual processing activities as required by law. Every technical config need not be published, yet purpose, data categories, recipients, retention, and how to exercise rights must be sufficiently clear where obligations apply.

## 16. Access Control for Viewers, Queries, and Telemetry Exports

Data viewing needs differ among SREs, developers, security, product analysts, and customer support. Do not grant raw log and trace access to everyone simply because they can view aggregate dashboards.

| Role | Common need | Appropriate controls |
| --- | --- | --- |
| SRE / on-call | Error rates, latency, service status | Aggregate dashboards, incident- and permission-scoped logs/traces |
| Developer | Diagnose errors in owned services | Service/incident scope, field filtering, task-based permissions |
| Security | Investigate anomalous access | Appropriate audit store, evidence protection, restricted viewers |
| Product analyst | Quality and feature usage metrics | Aggregate data or separately approved analytics datasets |
| Support | Follow up on customer-reported issues | Case-scoped access, restrict unneeded details |
| Support vendor | Investigate specific incidents | Time-bounded access, logged justification, access monitoring |

Controls should include **least privilege**, separating dashboard viewing from raw query/export permissions, strong authentication, per-environment access, periodic reviews, narrowly scoped service accounts, and post-review of emergency access.

Pay special attention to **shared dashboard links**, API keys, screenshots, exported files, alert contents, and saved queries. A dashboard free of PII may link directly into traces holding personal data.

## 17. Telemetry Retention: By Purpose and Per Copy

Different telemetry types have different needs and risk levels. Aggregate metrics may be useful for long-term trends; logs containing detailed requests usually need shorter retention unless another assessed need and obligation apply. **No single retention period automatically fits every data type.**

| Data type | Retention questions |
| --- | --- |
| Debug logs | How long after a bug is fixed is detailed data still needed? |
| Error logs | What window is needed to detect recurring errors? |
| Access / security logs | What investigation needs or evidence preservation duties apply? |
| Aggregate metrics | How much history is needed for trend visibility? |
| Detailed traces | How long is retaining per-request traces sufficient? |
| Collector buffers | Are messages buffered when backends fail, and for how long? |
| Alerts / chat / tickets | Are log copies or screenshots kept separately? |
| Exports / backups | Who owns copies, what are access rights and deletion deadlines? |

### 17.1. Policies must be enforceable

A good retention schedule states **owner, purpose, dataset, retention start trigger, duration/criteria, TTL or lifecycle job, backups, valid exceptions, and proof of execution**.

Some backends store data immutably or delete only by time partitions; in those cases manage **source-level field minimization, access restriction, scheduled partition expiration, and anti-resurrection controls on restore**. Never promise instant record-level deletion if the technology cannot demonstrate it.

### 17.2. Periodically review data that has lost value

Debug logs for retired features, traces from legacy SDKs, or unused dashboards should be reviewed for deletion or reduced retention per policy. Having ample storage capacity is not a privacy justification for indefinite retention.

## 18. Data Subject Rights for Logs, Metrics, and Traces

Depending on law and processing activities, individuals may have rights to be informed, access, rectify, delete, restrict processing, object, or other rights. **Not every right is absolute**, and valid obligations to retain certain security/evidence data may exist.

Telemetry is often hard to search for a specific individual because:

- Consistent user IDs are absent across all logs.
- Free-text messages contain concatenated emails or values.
- Trace IDs link to users only via another system.
- Aggregated metrics may not allow backward identification.
- Data spans multiple backends, vendors, and processing regions.
- Tickets, chats, dashboard screenshots, and backups hold copies.
- Immutable or partitioned stores restrict single-event deletion.

### 18.1. Illustrative request-handling workflow

~~~mermaid
flowchart TD
    A[Intake and verify request] --> B[Determine rights, scope, and exceptions]
    B --> C[Consult inventory and data flows]
    C --> D[Locate relevant sources, sinks, exports, and recipients]
    D --> E{Relevant data requires action?}
    E -->|Yes| F[Execute appropriate access, restriction, or deletion]
    E -->|Needs further review| G[Analyze limits, basis, and exceptions]
    F --> H[Collect confirmation and minimal evidence]
    G --> H
    H --> I[Respond per applicable obligations]
~~~

If a learner requests account deletion, the system must consider **identifying logs, traces containing email, copies in tickets, security retention, and external vendors**. Do not send raw logs by default to the requester, as they may contain other people's data or system security details.

**Long-term burden reduction:** avoid logging PII from the outset, maintain a strong inventory, and use controlled identifier structures only where genuinely needed for valid purposes.

## 19. Privacy Incidents Originating from Monitoring Systems

A system built to detect failures can itself become an incident source:

- Access logs recording password-reset tokens in URLs.
- Metric labels containing every learner's email.
- A new SDK capturing health info entered into forms.
- Trace baggage passing user IDs to unexpected partners.
- Alerts containing error bodies broadcast to wide chat channels.
- Engineers exporting raw logs to personal laptops to investigate without managing deletion.
- Session replay tools recording screens while users enter private information.

### 19.1. Response workflow

1. **Scope:** sources, fields, collectors, exporters, sinks, dashboards, alerts, tickets, and copies.
2. **Stop new generation:** fix code, filters, SDKs, log levels, permissions, or transport configs.
3. **Preserve needed evidence:** avoid proliferating copies of the leaked data itself.
4. **Identify affected individuals and recipients:** content, time window, access rights, vendors.
5. **Assess impact on users:** risks of fraud, tracking, discrimination, sensitive exposure.
6. **Review notification duties:** thresholds, timelines, and recipients under applicable law/contracts.
7. **Handle stored data:** delete, restrict, or manage within scope and valid exceptions.
8. **Post-incident audit:** re-test ingestion flows, permissions, retention, and change processes.

Fixing one logger line and declaring full remediation can miss older records sitting in backends or other services.

## 20. When Is a Privacy Impact Assessment Needed?

A Privacy Impact Assessment (**PIA**, or **DPIA** when required by legal frameworks) is a structured way to identify processing impacts on individuals and risk-mitigation measures.

Situations warranting early screening:

- Session replay or detailed user behavior recording.
- Continuous long-term tracking of access histories.
- Logs/traces containing health, biometric, or sensitive data.
- Combining telemetry across multiple apps to profile individuals.
- Processing data of children or vulnerable persons.
- Using telemetry for scoring or decisions with significant effects.
- Sending telemetry to AI services, new processing regions, or new vendors.
- Expanding raw log access to broad teams or partners.

| Activity | Potential harm | Mitigation measures |
| --- | --- | --- |
| Logging full requests | Exposure of tokens, contact info, health data | Avoid logging sensitive bodies/headers, test with synthetic data |
| Metric labels by user ID | Individual behavioral tracking and profiling | Use aggregate labels by route/status/service |
| Traces with email | Reconstructing an individual's request history | Drop attributes, use per-request ID when appropriate |
| Baggage holding user data | Data sprawl across services and third parties | Context limitation policy, source-level filtering |
| Session replay on private forms | Recording private inputs and content | Disable if unneeded; test masking/excluding fields if used |
| Exporting to external backends | Data retained/used out of purpose | Review DPA, permissions, processing regions, and configs |
| Retaining raw logs too long | Amplified impact upon breach | Purpose-aligned retention/TTL and access restriction |

A useful PIA/DPIA must describe **purpose, data, recipients, necessity, risks to individuals, controls, evidence, residual risk, and approver**. Simply checking "low risk" is insufficient without understanding what is actually collected.

## 21. End-to-End Scenario: Telemetry Map of a Learning Platform

### 21.1. Context

A fictional platform **LearnFlow** has these components:

- Web client for learners to log in and view lessons.
- Identity service for authentication.
- Course API returning content and learning status.
- Notification service sending notifications.
- Log/metric/trace stack and external APM service.
- Operations alert channels and support ticketing system.

During review, the team discovers:

1. Course API logs full URLs containing learner IDs.
2. Identity service logs the `Authorization` header when DEBUG is enabled.
3. Metric `course_view_total` carries label `learner_id`.
4. Notification service adds `recipient_email` to traces.
5. APM client can capture IPs, URLs, and interaction details.
6. Dashboard screenshots are pasted into tickets and chat channels.

### 21.2. Diagram finding the flows

~~~mermaid
flowchart TD
    USER[Learner] --> WEB[Web client]
    WEB --> ID[Identity service]
    WEB --> COURSE[Course API]
    COURSE --> MAIL[Notification service]
    WEB -->|RUM if enabled| EXT[External APM]
    ID --> AGENT[Telemetry agent]
    COURSE --> AGENT
    MAIL --> AGENT
    AGENT --> COL[Collector and filters]
    COL --> LOG[(Log store)]
    COL --> MET[(Metric store)]
    COL --> TR[(Trace store)]
    LOG --> DASH[Dashboard]
    MET --> DASH
    TR --> DASH
    DASH --> ALERT[Alerts/chat]
    DASH --> TICKET[Tickets/exports]
~~~

### 21.3. Data minimization decisions

| Finding | Appropriate adjustment |
| --- | --- |
| URL contains learner ID | Log route template; omit unneeded path parameters |
| Auth header logged in DEBUG | Never log `Authorization`/`Cookie` right at middleware |
| Metric label `learner_id` | Drop label; measure by route, service, and status |
| Trace `recipient_email` | Use error code and request ID instead of email if sufficient |
| RUM sends data directly | Inspect client SDK, purpose, payload, and vendor |
| Screenshots/tickets contain info | Mask fields, restrict permissions, manage deletion limits and copies |

### 21.4. Pre-completion tests

**Test A – Synthetic payload:** Send a test request containing a token, email, and health field. Verify these values do not appear in unauthorized logs/traces/alerts/sinks.

**Test B – Metric labels:** Send multiple requests with differing user IDs. Verify the label schema does not dynamically spawn per-user time series.

**Test C – Client SDK:** Observe actual network targets, emitted fields, and collection settings for the SDK version.

**Test D – Permissions:** Can someone with only aggregate dashboard permissions query raw logs or open detailed traces via exemplars/links?

**Test E – Retention:** Verify retention durations at log store, trace store, alerts/tickets, and vendor; check restore copies.

**Test F – Rights request:** Using a dummy learner ID, rehearse locating relevant telemetry datasets, assessing exceptions, and responding.

### 21.5. What must the completion record prove?

- Data inventory with owner, purpose, data types, and retention per source.
- Flow diagram covering all intermediaries, destinations, and vendors.
- Filter and SDK configs tested against risky synthetic fields.
- Permissions separated across dashboards, queries, exports, and alerts.
- DPA/agreements, processing regions, and subprocessors verified when needed.
- Legacy records containing PII assessed, handled appropriately, with evidence.
- Re-review triggers defined for enabling DEBUG, adding attributes, or changing exporters.

## 22. Checklist for Bringing Telemetry Under Privacy Governance

### A. Sources and content

- [ ] Specific purposes documented for logs, metrics, traces, and RUM.
- [ ] Client, API, gateway, database, queue, agent, and collector inspected.
- [ ] Free-text messages, URLs, headers, request bodies, exceptions, and stack traces reviewed.
- [ ] Metric labels, trace attributes/events, baggage, and exemplars checked.
- [ ] Direct, indirect, inferred, and sensitive personal data fields identified.
- [ ] Tokens, passwords, cookies, and unneeded content stripped at source.
- [ ] Routes and error codes normalized, limiting persistent per-person identifiers.

### B. Flows and recipients

- [ ] Diagram exists for source → SDK/agent → collector → exporter → sink → dashboard/alert/export.
- [ ] Queues, retry buffers, export files, and backups controlled.
- [ ] SDKs transmitting directly to third parties inspected.
- [ ] Vendors, roles, subprocessors, and processing locations identified.
- [ ] Contracts, processing bases/conditions, and appropriate notices reconciled.
- [ ] Source-level allowlists and collector-level filters/transforms implemented.
- [ ] Outputs tested with synthetic data, not merely reading configs.

### C. Rights and lifecycle

- [ ] Access controls enforce per-service, per-environment, and query/export separation.
- [ ] Alerts, tickets, chat, and dashboards restrict copying private content.
- [ ] Retention/TTL set by telemetry type and at each destination.
- [ ] Workflows exist to respond to rights requests, handle exceptions, and execute deletion appropriately.
- [ ] Screened for PIA/DPIA when tracking is detailed or high-risk.
- [ ] Incident response plan exists when sensitive data appears in telemetry.
- [ ] Owners and re-review triggers assigned: SDKs, log level, fields, exporters, regions, recipients, permissions, or retention.

## 23. Misconceptions to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| "Logs are purely technical data." | Logs can hold emails, IPs, tokens, sensitive data, and personal histories. |
| "Metrics are numbers so they are always anonymous." | Labels, exemplars, and small groups can still link users. |
| "Trace IDs are random so they need no control." | Can link to accounts or specific journeys via other systems. |
| "Filtering at the final log store makes it safe." | Data may already have crossed SDKs, agents, networks, buffers, or vendors. |
| "1% sampling eliminates privacy risk." | A sampled trace can still carry sensitive information. |
| "Hashing email makes it anonymous." | Can be brute-forced or linked; re-identification risk must be assessed. |
| "Masking on the dashboard means data is deleted." | Raw logs, traces, tickets, and backups may still hold originals. |
| "Only the backend emits telemetry." | Browser SDKs, CDNs, gateways, DBs, queues, and monitoring plugins can all emit. |
| "APM has certifications so any feature can be turned on." | Still must check payloads, purposes, laws, recipients, and rights. |
| "Turning off DEBUG makes old data disappear." | Backlogs must be handled within applicable scope and obligations. |
| "One retention period applies to all telemetry." | Purposes, risk levels, and obligations can differ per dataset. |
| "No email visible means unidentifiable." | User ID, IP, request ID, URL, and timestamps can combine to identify. |

## 24. Self-Check Questions

**Question 1.** A request-count metric has labels for email and route. What are the risks of this design?

**Hint:** Turns metrics into per-user time series, causing high cardinality and enabling individual behavioral monitoring. Use normalized routes and low-cardinality technical labels where appropriate.

**Question 2.** Email is omitted from spans, yet placed into baggage for convenient service correlation. Is that safer?

**Hint:** No. Baggage can propagate farther than expected; keep unneeded personal info out of context.

**Question 3.** The backend collector has a PII filter. A browser RUM SDK sends data directly to an external APM. Does that filter cover the SDK?

**Hint:** No. Separately assess the SDK, payloads, destinations, auto-capture features, and user choices where applicable.

**Question 4.** A system deletes account data yet retains logs with emails in the monitoring store. Can it claim total deletion?

**Hint:** Not yet. Check scope, valid exceptions, retention limits, recipients, and handling outcomes for relevant telemetry datasets.

**Question 5.** Security wants to retain logs while Product wants to use them to score learners. Can they share the same purpose?

**Hint:** Not automatically. Learner scoring is a separate processing activity needing independent assessment of purpose, basis, necessity, transparency, and risks.

**Question 6.** Why can an aggregate metric dashboard lead to personal data?

**Hint:** Small groups can be inferred backward; exemplars or links to traces/logs can open detailed records.

**Question 7.** Is SHA-256(email) in logs always anonymization?

**Hint:** No. Values can be guessed and linked depending on input domain and correlation possibilities.

**Question 8.** When upgrading an APM version, what verifies better than merely reading the changelog?

**Hint:** Test with synthetic data containing tokens/emails/sensitive fields; inspect sources, outbound flows, collectors, backends, alerts, and permissions; update the inventory when changes arise.

## 25. Comprehensive Case Exercise

**Prompt:** An online learning platform runs microservices, Prometheus-style metrics, and distributed tracing. Product data includes email, IP, learner ID, learning history, request logs, and some health-related support tickets. The APM SDK sends RUM directly from browsers. Alerts forward error details via chat. An engineer proposes enabling full request logging for seven days to investigate a rare bug.

Create a plan covering:

1. **Inventory:** identify all log/metric/trace/RUM sources, personal data fields, inferred data, and sensitive data.
2. **Data flow:** draw paths from app, gateway, microservices, and collector to sinks, APM, alerts, tickets, exports, and backups.
3. **Purpose:** justify error-diagnosis needs and distinguish them from learner behavioral analytics.
4. **Minimization:** propose at least five fields to drop/normalize and how to still capture sufficient debugging signals.
5. **Metrics:** fix a label design carrying user ID; explain cardinality and privacy impacts.
6. **Traces:** identify risks of full URLs, span attributes, error messages, baggage, and exemplars.
7. **Vendors:** document roles, payloads, processing regions, subprocessors, contracts, and retention.
8. **Rights and retention:** state retrieval/deletion feasibility, exceptions, copies, and approval contacts.
9. **Testing:** craft synthetic requests with tokens, emails, and health text; inspect all receiving targets.
10. **Impact assessment:** describe two major risks to learners, mitigations, and residual risks.

**Implementation direction worth considering:** Rather than enabling full body and header logging by default, use structured logs, error codes, route templates, request IDs, aggregate metrics, attribute-limited traces, and a scoped, time-bounded, approved debug mode. If an exceptional case genuinely requires richer data, evaluate justification, scope, legal conditions, access controls, and disposition of captured records.

**Passing criteria:** The plan connects **source → personal data → purpose → minimization controls → recipients → retention/deletion → rights → verification**, without overlooking metric labels, baggage, client SDKs, or alert/ticket copies.

## 26. Takeaways

**Logs, metrics, and traces are datasets requiring discovery and governance just like any other personal data processing activity.** Logs can hold user info in messages, metrics can become per-person series via labels, and traces can correlate behavior across services and spread attributes via context.

A privacy-respecting observability architecture starts by **not logging unneeded data**, using structured events, route templates, and aggregate labels; then controlling SDKs, collectors, recipients, permissions, retention limits, copies, and data subject requests. A complete telemetry map must answer **which data originates where, where it travels, who can receive it, what it is used for, how long it is kept, and how it is protected**, backed by verifiable evidence.
