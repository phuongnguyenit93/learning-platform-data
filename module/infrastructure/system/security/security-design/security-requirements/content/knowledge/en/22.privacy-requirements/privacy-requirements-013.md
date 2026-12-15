# PII in telemetry

## 1. Telemetry Is Also a Data Processing Flow

Telemetry is data generated or collected to observe software and infrastructure behavior: logs, traces, metrics, error reports, and related diagnostics. This data can traverse SDKs, agents, buffers, collectors, search stores, dashboards, and external services before operators view it.

PII, short for Personally Identifiable Information, is used practically in this lesson: information capable of identifying or helping link activities to an individual within a specific context. Personal data scope under applicable legal regimes must be determined separately; never substitute a fixed field list for full assessment.

In the **Privacy requirement** chapter, the goal goes beyond appending an email regex filter at the end of a pipeline. Translate observability and data-protection needs into concrete requirements:

- Which events are required for operations or incident detection?
- Which fields are permitted to be collected and for what purpose?
- Where do transformations occur so raw originals never cross unauthorized boundaries?
- Who may query, export, share, and retain telemetry for how long?
- When filters, exporters, or collectors fail, how must the system behave?
- Which tests prove both data restriction and preservation of needed signals?

This lesson uses a multi-tenant online learning platform as an example. Event IDs, roles, retention windows, and thresholds are illustrative choices for security requirements design, not default configs or universal legal standards.

## 2. Identifying PII and Sensitive Data Across Signal Types

### 2.1. More Than Names, Emails, and Phone Numbers

| Data Category | Examples | Assessment Question |
| --- | --- | --- |
| Direct identifiers | Full name, email, phone, government ID | Are raw values truly required to fulfill observability goals? |
| Indirect identifiers | User ID, IP, device ID, stable cookies | Who can link this back to real people or correlate across sessions? |
| User content | Search boxes, notes, messages, filenames | Might users type unexpected personal details or secrets? |
| Contextual data | URLs, timestamps, location, courses, small cohorts | Could attribute combinations expose individuals or sensitive actions? |
| Auth secrets | Access tokens, session cookies, passwords, API keys | Could they hijack sessions or call services? |
| Infrastructure info | Hostnames, resource labels, user machine paths | Do they embed personal names or leak internal layouts? |

Auth secrets are not merely a PII issue. They demand strict prohibition from collection regardless of whether they name a person. Never keep tokens in logs merely because emails were masked.

User IDs or trace IDs are not automatically anonymous. If another store links them to accounts, identification or tracking risks persist. Randomness and omitting names are helpful properties yet insufficient to claim anonymity.

### 2.2. Frequently Missed Locations

| Signal or Component | Where Data Can Surface | Rules to Specify |
| --- | --- | --- |
| Application logs | Free-text messages, serialized objects, MDC/logger context | Approved field schema; never dump whole requests or entities |
| Distributed traces | Span names, attributes, events, exceptions, span links | Select fields and normalize names prior to export |
| Metrics | Metric names, labels, resource attributes, exemplars | Never place personal IDs or unbounded values into general labels |
| Baggage | Headers and context propagated across services | Allowlisted fields and explicit propagation boundaries |
| Proxies, gateways, CDNs | URLs, query strings, headers, access logs | Never assume app-level filters protect upstream layers |
| RUM and session replay | Page URLs, DOM, inputs, browser events | Pre-send capture rules in SDK; inspect rendered content too |
| Error reports and profiling | Stack traces, local variables, dumps, file paths | Minimal config and protected diagnostic zones |
| Collectors and exporters | Queues, buffer files, dead-letter stores, self-diagnostics | Store only permitted data in matching zones; protect all copies |

A system checking only text logs may still leak emails in span names or IPs in metric labels. Inventory both payloads and metadata of every signal.

### 2.3. Tools Do Not Automatically Know What Is Sensitive

OpenTelemetry explicitly notes that tooling cannot automatically know context-specific sensitivity for operators; auto-instrumentation outputs and SDK settings require review alongside custom logs. [OpenTelemetry: Handling sensitive data](https://opentelemetry.io/docs/security/handling-sensitive-data/)

Enabling a built-in sanitizer does not replace an application data inventory. Fields named `note`, `url`, `resource.name`, or `error.detail` often carry data missed by rules matching only `email`.

## 3. From Threat Model to Requirement Scope

### 3.1. Scenarios Requiring Control

| Risk ID | Scenario | Resulting Requirement |
| --- | --- | --- |
| R-TEL-01 | Request bodies or exceptions dump learner profiles into logs | Never collect bodies by default; structured errors with approved fields |
| R-TEL-02 | URLs containing emails, tokens, or IDs logged at gateways, traces, and RUM | Enforce route templates, strip unneeded queries, verify every layer |
| R-TEL-03 | Baggage carries identifiers out to external APIs | Block sensitive keys and govern cross-boundary propagation |
| R-TEL-04 | Metrics labeled with user ID create per-person time series | Bounded label catalogs; forbid personal IDs in general ops metrics |
| R-TEL-05 | Dashboard viewers or exporters read multi-tenant data | Enforce authorization at queries and APIs, not UI filters alone |
| R-TEL-06 | Collector fails and dumps raw payloads to files or debug logs | Error behavior never falls back to raw data; govern queues and buffers |
| R-TEL-07 | New SDKs or configs auto-enable extra attribute capture | Version schemas, verify changes, block unapproved fields |
| R-TEL-08 | Alerts, tickets, or exports copy PII to wide-access spaces | Content contracts for sharing channels and derivative lifecycles |
| R-TEL-09 | Sampling or hashing treated as anonymization | State real properties, linkability risks, and retention limits |

### 3.2. Defining Boundaries Before Selecting Processors

```mermaid
flowchart LR
    R[Requests and business data] --> S[Emit minimal events at source]
    S --> L[Data-restricted local logs]
    S --> A[Controlled SDKs and agents]
    A --> G[Collector: check schema and destination policy]
    G --> Q[Protected buffers]
    Q --> O[(Operational observability store)]
    G --> X[(Dedicated-access security zone)]
    O --> D[Content-restricted dashboards and alerts]
```

If an app writes raw payloads to stdout, stripping fields at the collector protects only downstream of the collector. Raw originals remain in runtime logs, container platform logs, or rotated files.

Conversely, governing one logger function misses proxies and auto-instrumentation. Each emission path needs controls before its own first unauthorized disclosure.

Buffers in the diagram hold data already filtered for target zones. Earlier buffers inside SDKs or agents also need inventory tracking and protection—never ignore them merely because they sit off dashboards.

## 4. Establishing Data Contracts and Zoning by Purpose

### 4.1. Every Permitted Field Needs a Justification

For each event type, document field name, type, source, sensitivity, purpose, transformation, permitted destinations, retention, and tests. Constrain allowed values too, not just field names.

For example, `outcome` is a bounded enum; it must never accept arbitrary error text containing emails. `route_template` comes from the resolved router, not a raw URL renamed to look safe.

| Sample Operational Telemetry Field | Illustrative Policy |
| --- | --- |
| `event_type` | Cataloged event code; never concatenate names or user text |
| `service_name` | Approved service identifier; never read arbitrary client headers |
| `route_template` | Pattern like `/learners/{learnerId}/enrollments`, omitting parameter values |
| `outcome` | One of finite defined results |
| `duration_ms` | Numeric value with clear unit; zero payloads |
| `correlation_id` | Random correlation reference within approved scope |
| `user_email`, `request_body`, `access_token` | Excluded from general operational flows in example |
| `subject_ref` or `source_ip` | Considered only in specific security zones/events; never auto-copied across signals |

Never accept arbitrary nested objects or JSON strings simply because a parent key is allowlisted. Schemas must validate recursively with types and bounds, or accept strictly known flat structures.

### 4.2. Separating Operational, Security, and Special Diagnostic Zones

| Example Zone | Need | Restriction Approach |
| --- | --- | --- |
| General operational observability | Error rates, latency, resources, request correlation | Zero direct identifiers; bounded values; role-scoped read ACLs |
| Security or audit events | Abuse detection, investigation, action trails | Keep only needed identifiers; stricter ACLs, separate purpose and retention |
| Special diagnostics | Investigate bugs unsolvable via normal signals | Explicit scope, viewers, TTL, target store, automatic expiration |

Zone separation requires enforcement at storage, APIs, and exporters. Two dashboards querying one unrestricted API provide zero data isolation.

Never drop failed-login events merely to avoid PII. Retain approved minimal event codes, timestamps, outcomes, and needed details in the appropriate security zone while stripping unneeded payloads. Design minimization alongside detection and investigation requirements.

### 4.3. Evaluating Purposes and Collection Conditions

Tagging something `observability` does not authorize arbitrary collection. Define purposes and applicable conditions for ops telemetry, security, product analytics, or session replay.

Do not assume all telemetry needs consent, nor use one analytics consent to turn on full-screen capture everywhere. Where specific activities depend on consent or user choice, enforcement points must block transmission prior to permitting conditions.

## 5. Choosing Transformations Based on Properties to Protect

### 5.1. Design Priority Order

1. Do not collect unnecessary fields.
2. Replace free text with bounded codes or enums where sufficient.
3. Coarsen, mask, or use scoped pseudonyms where genuinely needed.
4. Protect access, transit, storage, and lifecycle of remaining data.

Encryption or access controls never replace data minimization. Conversely, masked data still requires protection if it remains linkable.

### 5.2. Limits of Each Technique

| Technique | What It Helps With | What It Does Not Prove |
| --- | --- | --- |
| Masking or dropping fields | Reduces direct exposure at processing point | Covers prior copies or identical values appearing in other fields |
| Generalization | Lowers granularity (e.g., time buckets or regions) | Rare groups or attribute combos can still identify |
| Unkeyed hashing | Yields deterministic values for matching | Fails to protect low-entropy inputs against dictionary attacks |
| Scoped pseudonyms | Supports correlation within bounded scope | Does not render data anonymous or safe for public release |
| Sampling | Reduces retained event volume | Selected events can still carry raw PII |
| Encryption | Blocks unauthorized reading without keys | Does not stop legitimately authorized readers from overusing data |

If stable pseudonyms are required, define linking domains, lifetimes, who holds reverse-mapping rights, and key/table governance. Use approved cryptographic mechanisms where suitable; never roll custom schemes and never label raw hashes "anonymous" by default.

Random per-transaction trace IDs correlate errors without emails. Still, if accompanying fields enable identification, ACLs and retention must match sensitivity.

## 6. Controlling Data Right at the Point of Generation

### 6.1. Emitting Structured Events Instead of Serializing Business Objects

The synthetic example below illustrates a record unsuitable for general operational streams:

```json
{
  "event": "enrollment_failed",
  "url": "/learners/learner-test-17/enroll?email=lan.test@example.invalid",
  "requestBody": {
    "fullName": "Sample Learner Name",
    "note": "User-entered free text content"
  },
  "error": "Unable to process profile lan.test@example.invalid"
}
```

Masking `email` inside `requestBody` leaves the value exposed in `url` and `error`. For error-rate tracking and flow debugging, re-specify the event as:

```json
{
  "schema_version": "ops-event-v2",
  "event_type": "enrollment.failed",
  "service_name": "learning-api",
  "route_template": "/learners/{learnerId}/enrollments",
  "outcome": "rejected",
  "reason_code": "COURSE_CAPACITY_REACHED",
  "duration_ms": 27,
  "correlation_id": "corr-test-042"
}
```

`correlation_id` must be generated or validated reliably—never copy arbitrary client headers containing user data. Reason codes and event names must come from catalogs, not renamed free-text errors.

Security events needing subject IDs use separate contracts and destinations. Never put `user_email` into every operational event just to aid occasional identity lookups.

### 6.2. Pseudocode for Event Emission Points

```text
function emitEnrollmentFailure(trustedContext, failureCode, duration):
    safeEvent = {
        schema_version: "ops-event-v2",
        event_type: "enrollment.failed",
        service_name: configuredServiceName(),
        route_template: trustedRouterTemplate(trustedContext),
        outcome: "rejected",
        reason_code: mapToApprovedFailureCode(failureCode),
        duration_ms: checkedDuration(duration),
        correlation_id: approvedCorrelationId(trustedContext)
    }

    if not validateApprovedSchemaAndValues(safeEvent):
        incrementBoundedCounter("telemetry_policy_rejected", "schema_error")
        return NOT_RECORDED

    publishToApprovedTelemetryPath(safeEvent)
```

This function takes no business entity to serialize and interpolates no raw inputs into validation errors. Rejection counters use bounded reason codes to avoid minting labels from untrusted inputs.

This pseudocode illustrates routine operational events. Mandatory audit events need dedicated persistence guarantees: keep valid minimal events or enforce contracted business behavior on write failures—never let schema errors erase critical operation trails.

### 6.3. Handling Exceptions, URLs, and Free Text

Exception messages can embed SQL parameters, upstream responses, filenames, or user inputs. Stack traces help yet never guarantee all attached metadata is safe.

Specify an error profile containing mapped error types, codes, approved stack frames, and correlation IDs. When deeper details are needed, escalate to authorized diagnostic workflows instead of turning full payload capture on for everyone.

For URLs, use route templates where sufficient; drop unneeded query params and govern path parameters too. Never strip query strings while keeping `/users/lan.test@example.invalid` in the path. For unmatched routes, log a fixed bucket like `unmatched` instead of raw paths.

For free text, the safest option is omitting it from general operational streams. Regexes help detect residual leaks yet never guarantee coverage across all languages, encodings, nested structures, and edge inputs.

## 7. Specific Requirements for Metrics, Traces, and Baggage

### 7.1. Never Use Personal Identifiers as General Metric Labels

Each unique label combination creates a new time series. Prometheus warns against high-cardinality dimensions like user IDs, emails, or unbounded sets. In privacy design, this also prevents turning metric stores into per-person activity timelines. [Prometheus: Metric and label naming](https://prometheus.io/docs/practices/naming/)

Unsuitable labels for general operational metrics:

```text
learning_requests_total{email="lan.test@example.invalid",path="/learners/learner-test-17"}
```

A design using contracted bounded labels:

```text
learning_requests_total{route="enrollment",method="POST",outcome="rejected"}
```

Even bounded buckets need granularity checks. A bucket holding one user or a tiny tenant can still leak activity over time. Never declare data "aggregated and anonymous" solely because emails are absent.

Inspect exemplars and metric-to-trace links too. Safe metric labels do not prove linked traces enforce proper content and permissions.

### 7.2. Traces Are More Than Attributes

Span names like `GET /learners/learner-test-17` pose the exact same risk as raw URLs in logs. Requirements must cover span names, attributes, events, exceptions, resource metadata, and auto-instrumented extras.

Sampling cuts volume without sanitizing kept traces. Tail sampling also buffers full traces in memory, queues, or disk prior to sampling decisions—map where un-sampled data lives beforehand.

When linking logs and traces, never duplicate user IDs across all signals merely for search convenience. Use correlation IDs and controlled reconciliation when genuinely required.

### 7.3. Baggage Is a Cross-Boundary Data Channel

OpenTelemetry warns that sensitive baggage can travel in headers to unintended external destinations, including third-party APIs; baggage also lacks built-in integrity protection proving origin. Never trust inbound baggage for tenants, permissions, or identities. [OpenTelemetry: Baggage security considerations](https://opentelemetry.io/docs/concepts/signals/baggage/#baggage-security-considerations)

In the sample system:

- Never place emails, contact info, cookies, tokens, or user payloads in baggage.
- Allow only defined purpose-bound keys and values; cap sizes.
- Validate contexts received from clients or external services before correlating.
- Enforce per-destination propagation policies; never auto-forward internal context to every endpoint.
- Check all HTTP, RPC, and messaging clients plus retries that auto-propagate context.

Baggage does not automatically become attributes everywhere, though instrumentation or custom code may copy it. Verify both propagation and attribute-mapping steps rather than checking only the first service's trace.

## 8. Pipelines, Storage, and Failure Behavior

### 8.1. Defense in Depth with Clear Responsibilities

Source-side controls prevent unneeded collection. Agents or policy-enforcing collectors add multi-source checking, routing, and egress boundaries. Target stores enforce ACLs, retention, and sharing limits.

Processor ordering matters. If a debug exporter or raw queue taps data before filters, leaks occur even when the primary exporter receives clean data. Document fan-outs, side pipelines, replay paths, and collector internal logs.

Approved field names alone are insufficient assurance. Collectors validate schemas, types, and formats per profile yet cannot grasp all business semantics. Source-side rules and real-data tests remain essential.

### 8.2. Never Fall Back to Raw Data

Illustrative failure contracts:

| Condition | Behavior in Sample Design |
| --- | --- |
| Disallowed field or wrong type in ops event | Drop field or reject payload per profile; emit minimal signal with bounded error code |
| Invalid new policy config | Refuse activating config that could drop guards; keep last valid or halt per approved plan |
| Value transformation fails | Never pass raw input through as a fallback |
| Exporter or collector unreachable | Buffer only approved-profile data with capacity limits and protection; apply criticality rules on overflow |
| Buffer full | Never dump raw payloads to unmanaged files; alert and count dropped signals |
| Mandatory audit fails durable write | Enforce linked operation rules, potentially blocking the operation per policy |

Never halt all business operations for lost operational metrics. Nor proceed with sensitive actions when mandatory audits fail. Design both behaviors separately by signal class and risk.

Quarantines are not excuses to keep sensitive payloads indefinitely. If bad-data quarantine exists, define accepted contents, ACLs, protections, TTLs, and cleanup—never auto-dump all rejected inputs there.

### 8.3. Permissions, Encryption, and Lifecycle

Protect transit, authenticate senders and receivers, encrypt at rest, and govern query ACLs, export ACLs, and pipeline credentials. Collectors holding vendor API keys make collector configs and secrets sensitive assets too.

Enforce tenant or environment isolation at APIs and stores, not merely dashboard UI filters. Users with raw query or direct API access must stay strictly within granted scope.

Retention must cover indices, raw object dumps, caches, alerts, tickets, downloads, buffers, replays, and backups. Disappearing from search results does not prove every copy cleared.

## 9. Acceptable Security Requirement Set

| ID | Sample Requirement Statement | Acceptance Criteria and Evidence |
| --- | --- | --- |
| REQ-TEL-01 | Every telemetry flow defines owner, purpose, schema, destination, and retention prior to activation. | Reconcile catalog against active SDKs, agents, proxies, and exporters; zero unmanaged paths. |
| REQ-TEL-02 | General ops flows accept only profile fields and values; exclude bodies, auth secrets, and direct IDs in example. | Synthetic fixtures with identifiable data never appear in disallowed content, metadata, or copies. |
| REQ-TEL-03 | URLs and span names use approved representations, omitting ID parameters and unneeded queries. | Test routes with IDs, emails in paths, unmatched routes, and tokenized queries across every emission layer. |
| REQ-TEL-04 | Ops metric labels belong to approved finite sets, excluding emails, user IDs, and raw URLs. | Run multi-subject fixtures; identifiers never enter labels, metric names, or out-of-profile resource attributes. |
| REQ-TEL-05 | Baggage and external context propagation obey destination policies; inbound values never replace authorization checks. | Inject spoofed baggage with identifiers; verify egress headers and unchanged tenant/permission decisions. |
| REQ-TEL-06 | All exports, queues, and internal logs enforce commensurate protections; failures never fall back to raw payloads. | Inject filter, exporter, config, and buffer faults; inspect stdout, disk, retries, and side exporters. |
| REQ-TEL-07 | Read and export permissions isolate strictly by zone, role, and tenant. | Test direct queries, dashboards, download APIs, and share links using unauthorized identities. |
| REQ-TEL-08 | Special diagnostics carry scope and TTL, auto-expiring; never disable auth-secret exclusions. | Activate test profile, wait past expiry, test rollbacks; capture never persists beyond approved window. |
| REQ-TEL-09 | Alerts, tickets, and exports obey separate contracts, omitting raw payloads or tokenized URLs. | Trigger faults with fixtures; inspect notifications and downstream receivers, not solely primary stores. |
| REQ-TEL-10 | Schema, SDK, agent, or config changes run verification before relying on new versions. | Add fields, alter instrumentation, or toggle features; unapproved new paths never auto-accept. |
| REQ-TEL-11 | Lifecycle and post-restore handling block expired data or stale capture configs from reopening active. | Verify layered cleanup, snapshot restores, and policy reconciliation prior to opening flows. |
| REQ-TEL-12 | Required operational and security signals remain actionable post-minimization per defined criteria. | Drill error detection and abuse investigation with synthetic data; assess both investigation quality and data scope. |

Never cite enabling a processor as sole proof for requirements. Evidence must demonstrate effective configs, actual data flows, failure branches, and observed copies.

## 10. Testing Both Data Leakage and Observability Value

### 10.1. Building a Synthetic Corpus

Fixtures should include test emails, subject/tenant IDs, fake secret strings, Vietnamese text, special characters, parameterized URLs, and nested objects. Each group carries identifiable markers to trace paths.

Never use real employee or customer details as canaries. Control test destinations and exporters so testing itself never leaks sensitive data externally.

Exercise success, permission-denied, malformed-input, timeout, and unhandled-exception branches. PII routinely escapes through exception or debug paths untouched by happy-path tests.

### 10.2. Test Matrix

| Test Case | Setup or Action | Expected Outcome |
| --- | --- | --- |
| TC-TEL-01 | Fixture request carrying email, note, and secret string | Ops flow omits forbidden fields across logs, traces, metadata, and alerts |
| TC-TEL-02 | Email and ID in path, query, and unmatched route | Only approved route patterns emitted; zero raw-URL fallbacks |
| TC-TEL-03 | Exception wrapping nested objects, query params, and external responses | Ops error logs keep needed codes without serializing forbidden payloads |
| TC-TEL-04 | Data inside nested JSON, arrays, filenames, and serialized strings | Schema rules and paths inspect beyond top-level keys |
| TC-TEL-05 | Multiple users trigger identical request types | Zero per-user metric labels or names; counts stay accurate |
| TC-TEL-06 | Inject fake baggage or correlation headers with emails | Tenant and permissions unchanged; outbound headers drop forbidden keys |
| TC-TEL-07 | Call external targets via HTTP clients, RPC, and messaging | Propagation matches per-destination policy, including retries |
| TC-TEL-08 | Enable auto-instrumentation and exception capture | Zero undetected out-of-profile fields emitted |
| TC-TEL-09 | Collector disconnects, exporter fails, or buffer fills | Zero raw payloads written to stdout, fallback files, or side pipelines |
| TC-TEL-10 | Filter error or invalid policy configuration | Protections never bypassed; minimal signal and accurate ops status emitted |
| TC-TEL-11 | Tenant A user queries tenant B data via direct API | Cannot bypass via omitting dashboard UI filters |
| TC-TEL-12 | Alerts, tickets, and exports generated from fixture events | Zero payloads or tokenized URLs sent to broader-access channels |
| TC-TEL-13 | Diagnostic profile expires or config rolls back | Capture neither persists nor re-enables outside window |
| TC-TEL-14 | Data hits retention expiry or restores from old snapshot | Lifecycle and current capture policies applied before reopening access |
| TC-TEL-15 | Drill a failure chain and an abuse scenario | Signals suffice to detect, correlate, and investigate per defined criteria |
| TC-TEL-16 | New field or label introduced via SDK upgrade | Verification catches the change; unclassified data never auto-accepted |

Inspect across boundaries: app output, agents, buffers, collectors, destination stores, and sharing channels. Searching only a masked UI misses raw payloads lingering in APIs or raw indices.

### 10.3. Sampling and Absence Checks

In test environments, temporarily retain 100% of signals for fixture sets to verify deterministic paths, then test production sampling configs separately. If a marker is absent simply because sampling dropped the event, that proves nothing about filtering.

Marker searches are supporting checks, not general proofs. Strings can be encoded, chunked, or transformed; conversely, a marker inside an authorized security zone may be valid. Judge findings by location, purpose, and applicable profile.

Reports must list sources, SDK versions, configs, destinations, error branches, and inspected copy layers. Never write "zero PII found" without specifying observation scope.

### 10.4. Given–When–Then Criteria

```gherkin
Scenario: Exporter failure never leaks request bodies into fallback logs
  Given operational events follow ops-event-v2
    And a fixture request contains email and a fake secret string
    And the exporter cannot connect to the test destination
  When the app throws an error and runs retry logic
  Then the buffer holds solely profile-permitted data
    And stdout and self-diagnostic logs contain zero request bodies or fake secrets
    And exporter failure signals use bounded codes without copying payloads
    And signal drop or retention behavior obeys defined policy
```

Tests must exercise the exact buffering and fallback mechanisms of the deployed version. A unit mock verifying `redact()` ran does not prove other paths avoid leaking originals.

### 10.5. Verifying Utility Post-Minimization

From synthetic telemetry, operations must still answer chosen questions: which route and version errored, failure rate spikes, latency, and participating request components.

For security zones, drill detection and investigation against explicit goals. If a genuinely needed field is missing, evaluate and add it narrowly rather than enabling full payload capture everywhere.

An illustrative checkpoint performance budget: at 1,000 events/sec, max 20 schema fields on reference hardware, p95 event construction and validation stays under 5 ms across a 15-minute steady run post-warmup. If missed, optimize or adjust architecture—never drop controls to hit latency numbers.

## 11. Lifecycle, Diagnostics, and Incident Response

### 11.1. Choosing Retention by Data Category

| Example Scope | Illustrative Policy | Distinctions to Maintain |
| --- | --- | --- |
| General ops logs | Retain 14 days | Query availability and physical copy disposal may use separate clocks |
| Routine diagnostic traces | Retain 7 days | Sampling does not alter retention for kept traces |
| Identifiable security events | Per approved purpose and duration | Never default to general log limits or infinite retention |
| Special diagnostic mode | Auto-disable after 30 minutes in example | Capture timeout does not prove collected data was deleted |
| Collected diagnostic data | Separate retention, ACLs, disposal workflow | Must govern related exports, tickets, and snapshots too |

Numbers are illustrative choices. Projects determine durations suited to operations and applicable duties, assigning owners and enforcement evidence.

Expiry must act on data and access paths. If backups cannot selectively purge immediately, enforce access limits, usage bans, and restore handling; never call index deletion full disposal across all copies.

### 11.2. Enhanced Diagnostics Require End Conditions

A diagnostic profile must state the incident, service, target requests/scope, extra fields, viewers, destination, and expiry. Enforce expiry in active configuration, not solely in ticket text.

Never let a client-sent `debug=true` flag trigger payload capture. Adjusting capture levels belongs to governed admin systems with auditing and automatic reversion.

Even under approved diagnostics, auth secrets must never log automatically. Heap dumps or session replays exceed routine telemetry profiles and require separate classification and safeguards.

### 11.3. When PII Enters Telemetry Unexpectedly

Response workflows must scope evidence, emission points, timeframe, data, recipients, and potential viewers. Stop the faulty collection or sharing path before merely patching viewer masks.

Steps can include locking down access, fixing instrumentation, purging copies, and coordinating with organizational data-incident workflows. If tokens or keys leaked, address session-hijack risks per secret type; deleting a log never renders a leaked secret safe again.

Never paste sensitive payloads into public tickets as incident proof. Reference protected evidence and give handlers only minimum necessary info.

When purging or preserving evidence, balance investigative needs against lifecycle rules. Never wipe every trace prematurely and lose incident scope, nor retain whole dumps indefinitely under generic investigation excuses.

### 11.4. Recovery and Configuration Changes

Snapshots can contain expired data or configs that enabled excessive capture. Prior to reopening flows, apply current policies, reconcile data, and verify export paths. Never let app rollbacks silently revert to disallowed capture levels.

Changing SDKs, agents, semantic conventions, replay features, vendors, endpoints, or alert pipelines all trigger re-evaluation. Tracking schemas and active configs catches drift between documentation and runtime.

## 12. Requirement Traceability in the Development Lifecycle

| Risk | Related Requirements | Architectural Decision | Key Evidence | Example Owner |
| --- | --- | --- | --- | --- |
| R-TEL-01, R-TEL-02 | REQ-TEL-01 to REQ-TEL-03 | Construct events at source, value schemas, route templates | TC-TEL-01 to TC-TEL-04 | App team, data owner |
| R-TEL-03 | REQ-TEL-05 | Per-destination propagation; never trust baggage for auth | TC-TEL-06, TC-TEL-07 | Platform, identity team |
| R-TEL-04 | REQ-TEL-04 | Bounded label catalogs and exemplar checks | TC-TEL-05 | Observability team |
| R-TEL-05 | REQ-TEL-07 | Query and export isolation by zone, role, tenant | TC-TEL-11 | Platform, InfoSec |
| R-TEL-06 | REQ-TEL-06 | Data-bounded buffers, zero raw fallbacks | TC-TEL-09, TC-TEL-10 | Platform team |
| R-TEL-07 | REQ-TEL-08, REQ-TEL-10 | Profile governance and instrumentation change checks | TC-TEL-08, TC-TEL-13, TC-TEL-16 | App team, operations |
| R-TEL-08 | REQ-TEL-09, REQ-TEL-11 | Sharing contracts and derivative lifecycles | TC-TEL-12, TC-TEL-14 | Operations, data owner |
| R-TEL-09 | REQ-TEL-12 | Independent evaluation of safeguards and signal utility | TC-TEL-15, test scope report | Privacy owner, security team |

Control metrics can track rejected events by bounded code, non-compliant egress paths, overdue diagnostic modes, cleanup errors, and unapproved schema shifts. Those metrics themselves must never embed detected PII values as labels or free-text messages.

Test and operational evidence must bind to versions. Passing marker checks prior to an agent upgrade proves nothing about the new config. When assumptions shift, update requirements, decisions, and test cases rather than merely tweaking dashboards.

## 13. Practice Exercise

A learning platform logs full request bodies on errors. An agent captures raw URLs and exceptions automatically. Metrics carry `userId`, baggage holds email and propagates to a payment vendor. The collector filters at the main exporter while a debug exporter and queue file tap data before filtering. Alerts send raw messages to a broad-access channel. Nobody knows how long debug captures stay stored.

Draft an improved specification:

1. Inventory signals, fields, copies, and egress boundaries; identify at least six risks.
2. Define purposes, schemas, and data zones for operations, security, and diagnostics.
3. Design URL, error, correlation ID, and metric label representations needing no direct identifiers in general flows.
4. Write at least six tagged requirements with error behaviors, owners, and acceptance criteria.
5. Design baggage and propagation policies covering both internal and external services.
6. Build a test matrix spanning sources, buffers, collectors, target stores, alerts, and disconnect states.
7. Propose lifecycles for diagnostic profiles, collected data, and post-restore copies.
8. Explain how to verify incident detection and investigation remain effective post-minimization, plus residual risks.

A strong specification states what data is collected, why it is needed, where it travels, who may use it, and how long it survives. Pairing those limits with error behaviors and test evidence makes PII protection in telemetry implementable, measurable, and maintainable across the system lifecycle.
