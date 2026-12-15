# Authentication event logging

## 1. What does authentication event logging protect?

**Authentication event logging** is the structured recording of authentication-related events: starting and ending a sign-in attempt, checking supplemental factors, enrolling methods, account recovery, creating or revoking sessions, and errors impacting authentication decisions.

In security requirements engineering, saying "the system must log sign-ins" is insufficient for implementation or acceptance. Development teams must know which events must exist, the exact semantics of each event, what data is permitted, when logs must appear, and how the system behaves when evidence cannot be stored.

A verifiable requirement is far more concrete:

> Every sign-in attempt processed to a final outcome at the authentication service must emit a completion event containing a transaction identifier, outcome, and normalized reason code. The event must not contain passwords, one-time codes, or tokens usable for access. When the log collection component operates normally, at least 99% of events must be queryable within 60 seconds of occurrence, measured over a one-hour window at the defined acceptance load.

Logs support attack detection, incident investigation, auditing security changes, and verifying whether the system enforces committed policies. Logs **do not replace** checking passwords, MFA, attempt limits, or session revocation. If a system permits non-compliant sign-ins while logging them thoroughly, preventive requirements remain unmet.

This lesson focuses on turning authentication-observability goals into concrete requirements traceable to risks, architecture, and testing across the development lifecycle.

### 1.1. Distinguishing observability information types

| Information type | Primary purpose | Example |
|---|---|---|
| Authentication event logs | Reconstruct identity-related decisions and action chains. | A transaction rejected because MFA evidence expired. |
| Security change audit logs | Reconcile who altered security state, when, and with what outcome. | An administrator enrolling a new authentication method. |
| Diagnostic logs | Support troubleshooting technical errors. | Connection to identity provider timed out. |
| Aggregate metrics | Track trends, load, rates, and alert thresholds. | Failed sign-in rate over five minutes. |
| Distributed traces | Follow a request across components. | Latency through gateway, auth service, and session store. |

Sources can correlate via correlation IDs, yet full request contents must never be dumped into every source by default. A distributed trace holding an `Authorization` header still leaks secrets even when primary authentication logs are properly filtered.

## 2. Defining scope and risks before choosing log fields

Suppose a business portal serves customers, staff, and administrators. The system supports passwords, MFA, federated sign-in with an identity provider, and service-to-service API calls. Services emit events to a centralized collection platform.

MFA is multi-factor authentication. An identity provider, commonly called IdP, performs part or all of identity verification. The application receiving sign-in results remains responsible for checking those results against its own policy.

Questions to settle before specifying logs include:

- Which authentication paths exist: web, mobile, APIs, emergency accounts, automated jobs?
- Which components hold authority to emit "authentication succeeded" events?
- Which events require per-transaction proof, and which only track trends?
- How long must one account, one access source, or one recovery chain be traceable?
- Which data constitutes authentication secrets, personal data, or untrusted client input?
- Who holds rights to search, export, and alter log retention configurations?
- When the collector or log store fails, which access continues and which must stop?

### 2.1. Illustrative risk map

| ID | Scenario | Property required in logs |
|---|---|---|
| R-L01 | Attacker guesses many passwords or uses leaked credentials. | Count outcomes accurately; link accounts and sources per policy. |
| R-L02 | User losing MFA has account taken over via recovery path. | Correlate recovery steps, method replacements, and session revocations. |
| R-L03 | Passwords, OTPs, or tokens get written into logs. | Restrict data right at creation and verify entire collection pipeline. |
| R-L04 | Client spoofs success or injects log-forging content. | Authenticated producers, structured data, and bounded inputs. |
| R-L05 | Events are lost, deleted, or delayed during an attack. | Durability, access control, gap detection, and measurable latency. |
| R-L06 | Log streams are flooded to erase evidence or slow sign-ins. | Resource budgets, overload policies, and event-loss monitoring. |
| R-L07 | Logs are misused beyond investigation or exploited to infer accounts. | Data minimization, authorization, retention limits, and access auditing. |

Every data field must serve a clear purpose tied to these risks. "Might need it later" is not valid grounds to log entire request bodies, headers, or user profiles.

Numbers in this lesson are **illustrative assumptions for this business portal**, not universal thresholds for every organization. In real specifications, teams must select thresholds based on threat models, load, response capability, and data policies.

## 3. Event catalog and outcome semantics

### 3.1. Log across the lifecycle, not just the sign-in screen

| Group | Events to consider | Investigative value |
|---|---|---|
| Sign-in | Request admitted, success/failure outcomes, throttled requests. | Identifies password guessing, integration failures, or anomalies. |
| MFA and step-up | Challenge issued, verification failed, completed, expired, or cancelled. | Separates supplemental-factor errors from password errors; detects abuse. |
| Auth methods | Enrolled, activated, removed, replaced, backup-code batch generated. | Pinpoints changes enabling persistent takeover. |
| Recovery | Initiated, evidence verified, completed, expired, denied. | Reconstructs traversal via fallback mechanisms. |
| Sessions | Created, expired, signed out, single or all sessions revoked. | Reconciles access capability after security changes. |
| Federated sign-in | Response verification outcomes, issuer/audience mismatches, provider errors. | Reveals trust-boundary breaches and misconfigurations. |
| Service identities | Workload auth succeeded/failed, credentials expired or revoked. | Tracks service impersonation and key-rotation failures. |
| Operational exceptions | Emergency account usage, event storage errors, collector disconnects. | Detects special access paths and observability gaps. |

A workload is a running unit of software, such as a service or background job. For workloads, do not mechanically apply human fields like browsers or human MFA; still capture appropriate service ID, environment, method, and outcome.

The catalog must define mandatory events per flow. Recording every sign-in page load as a critical audit event is unnecessary. However, never skip legacy APIs or support paths simply because they bypass the new UI.

### 3.2. Success at which step?

Consider this sequence:

```text
Receive transaction
    -> Password right
    -> MFA required
    -> MFA valid
    -> Check session policy
    -> Create session
    -> Finish sign-in transaction: success
```

"Password right" does not equal "sign-in succeeded." When MFA is incomplete, events must reflect the pending step or factor-check outcome, never emitting `authentication.completed` with `outcome=success`.

Separate **outcome** and **reason**:

- `success`: the event's specific operation completed per policy.
- `failure`: the operation was rejected, with an appropriate internal reason code.
- `pending`: waiting on another step; not the final outcome of the entire sign-in.
- `error`: incomplete due to processing or dependency errors; must never count as successful authentication.

Final events can use reasons such as `invalid_credentials`, `factor_expired`, `rate_limited`, `policy_rejected`, or `dependency_unavailable`. The value dictionary must be governed centrally rather than letting each service invent spellings.

Reason codes for investigation can be finer-grained than public responses, yet still need restricted read access. Never return raw internal reasons to clients if doing so discloses account existence or security posture.

### 3.3. Event counts and abandoned transactions

Specifications must distinguish:

1. One sign-in transaction, potentially spanning multiple steps.
2. One factor verification attempt, which can fail and be retried.
3. One event record, which may be retransmitted multiple times.

Do not lump all three into "failed sign-in count." Define which field identifies transactions, which identifies attempts, and which events feed each metric.

For multi-step flows, set transaction lifetimes and close abandoned states. For example, a transaction waiting on MFA over five minutes is closed with reason `interaction_expired` by the transaction manager. That component must coordinate with the completion path to avoid emitting two conflicting final outcomes. Requests blocked before the authentication service emit gateway events rather than masquerading as completed password checks.

## 4. Event schema: sufficient linkage, zero secrets

### 4.1. Core fields

| Field | Meaning and requirements |
|---|---|
| `schema_version` | Data contract version; collectors must handle or quarantine unsupported versions per policy. |
| `event_id` | Unique event identifier, preserved across retries; holds no auth authority. |
| `event_type` | Event type from the approved catalog. |
| `occurred_at` | Occurrence time at source, explicit timezone, normalized to UTC. |
| `observed_at` | Receipt time at collector, added by collector. |
| `service`, `environment` | Producer source and environment; verified against producer identity. |
| `interaction_id` | ID linking steps within one transaction; not a token to resume sign-in. |
| `request_id` | ID linking to technical request, format- and length-validated. |
| `actor` | Initiating subject, once identified from a trusted source. |
| `subject` | Affected account or credential; differs from actor in on-behalf-of actions. |
| `outcome`, `reason_code` | Event outcome and normalized reason. |
| `auth_context` | Applied method, step, and policy, containing no secret evidence. |
| `source` | Source info at necessary granularity, with trust level or unknown status. |

Not every event holds both actor and subject. Before authentication, the caller merely claims an identity; never present that claim as a verified identity. When support replaces a factor for another user, actor is the support agent while subject is the assisted account. Having only one `user` field typically erases this distinction.

### 4.2. Example event after full sign-in completes

```json
{
  "schema_version": "1.0",
  "event_id": "evt_7b1a9f20",
  "event_type": "authentication.completed",
  "occurred_at": "2026-11-27T03:15:24.120Z",
  "observed_at": "2026-11-27T03:15:24.480Z",
  "service": "identity-service",
  "environment": "production",
  "interaction_id": "int_93d45e61",
  "request_id": "req_f4308b21",
  "actor": {
    "kind": "account",
    "account_ref": "acct_0042",
    "identity_verified": true
  },
  "subject": {
    "kind": "account",
    "account_ref": "acct_0042"
  },
  "outcome": "success",
  "reason_code": "policy_satisfied",
  "auth_context": {
    "methods": ["password", "totp"],
    "policy_id": "employee-login-v3",
    "session_ref": "sref_830cb741"
  },
  "source": {
    "network_ref": "net_c4a283",
    "address_origin": "trusted_gateway",
    "client_type": "web"
  }
}
```

Identifiers in the example are synthetic data illustrating structure, not recommendations for ID lengths in production. `totp` denotes time-based one-time password; logs carry neither codes nor code-generating secrets. `session_ref` is a dedicated observation reference, not a session cookie, access token, or API-accepted access value. `network_ref` is a source identifier derived per data policy, not implicitly revealing the full IP address.

### 4.3. Unresolved accounts and safe correlation

When sign-in fails, the system may not have resolved a valid account. Leave `account_ref` absent or use an explicit state; never fabricate an account appearing verified.

To correlate multiple attempts on the same entered identifier, design `login_hint_ref` using a keyed transform—such as HMAC—over the normalized value plus tenant scope and key version. Never run a plain unkeyed public hash on emails and assume anonymity: predictable input domains allow reversal guessing. Keyed values remain linkable data requiring protection rather than becoming public data.

Finalize normalization, key storage location, linkable timeframe, and key-rotation impact on investigations. Accounts across two tenants should not link unintentionally. Normalization must match actual sign-in rules so two identifiers treated as distinct by the system are never merged.

## 5. Do not turn logs into a credential store

### 5.1. Allowlist and prohibited data

Building events from an explicit field allowlist is safer than logging whole requests and trying to mask a few familiar keys. Layer-wide filtering remains needed as defense against bugs, yet does not replace restricting data right at event creation.

| Data | Specification handling |
|---|---|
| Passwords, OTPs, backup codes | Forbidden across success, failure, and exception paths. |
| Private keys, TOTP secrets, client secrets | Forbidden in all log sinks, traces, error messages, and app-generated crash files. |
| Session cookies, access tokens, refresh tokens | Forbidden in full or reusable access-granting substrings. |
| Password reset tokens, auth codes, method-enrollment tokens | Forbidden, even inside URLs or redirect headers. |
| Password verifiers | Exclude from logs; still sensitive data subject to offline guessing. |
| Method names and policy IDs | Permitted from defined value sets; include no method secrets. |
| Internal account IDs | Permitted with valid purpose, read permissions, and retention limits. |
| Emails, phone numbers, IP addresses | Log only needed granularity per policy; prefer reference IDs where sufficient. |
| User-Agent and arbitrary headers | Never log verbatim by default; cap, normalize, or map to client categories. |

Encrypting a log store does not make logging passwords acceptable. Anyone with decryption access or analytics tools can still view secrets. Similarly, masking tokens in search UIs is insufficient if plaintext remains in queues, exports, or archives.

### 5.2. Controls everywhere data may be copied

Requirements must cover applications, reverse proxies, gateways, collection agents, tracing systems, dead-letter queues, collectors, search stores, and support exports.

Common pitfalls include:

- Proxies logging entire query strings of recovery links.
- HTTP libraries logging request or response bodies when debug mode is on.
- Exceptions attaching full request objects containing passwords.
- Monitoring tools capturing `Authorization` or `Cookie` headers by default.
- Identity provider error messages carrying arbitrary data logged verbatim.
- Quarantine queues for schema-invalid events still retaining full unfiltered payloads.

Document where filters apply, which configs may change, and how unsuitable debug configs are detected in production. Invalid events must be quarantined in ways that preserve data protection rather than creating a second secret store labeled "error logs."

### 5.3. Preventing log injection and source spoofing

Client-supplied data is untrusted input. A username containing newline characters must not become two events or forge a "sign-in succeeded" line. Use structured serializers rather than manual string concatenation, while capping lengths and character sets appropriately.

For source addresses, distinguish direct connection IPs from proxy-forwarded addresses. Trust forwarded headers only from configured trusted proxies. A client sending `X-Forwarded-For` does not prove it came from that address. When a trustworthy source cannot be determined, record an unknown status instead of fabricating a seemingly accurate source.

Similarly, collectors must never trust a payload-declared `service` field alone. They must authenticate the sender's identity and verify authorization to emit that event type, environment, and tenant scope. Browsers may emit their own telemetry, yet that telemetry lacks the authority of authentication service decisions.

## 6. Reliability of transport and event storage

### 6.1. Distinguishing emission, durable acceptance, and queryability

An event may pass through several states:

```text
Authentication decision or security change
    -> Create data-filtered event
    -> Write to durable buffer or outbox
    -> Transmit to authenticated collector
    -> Validate schema and deduplicate
    -> Persist to store
    -> Queryable and evaluated by detection rules
```

Returning successfully from a logger call does not necessarily mean the event is durable. Collector acknowledgment does not necessarily mean the event is indexed and searchable. Timing requirements must state start and end points clearly.

For example, "99% queryable within 60 seconds" is measured from `occurred_at` to when the event appears in the investigation query store, over a one-hour window with healthy dependencies. Include separate requirements for dependency failures instead of excluding all incidents from measurements and pretending zero evidence-loss risk exists.

### 6.2. Retries, duplicates, and ordering

Retrying transport can deliver an event multiple times. Preserve `event_id` across retries and define where deduplication occurs, deduplication-key retention, and post-expiry behavior. Alert rules must count unique events or transactions per intent, avoiding one failed sign-in retried five times counting as five password attempts.

Do not assume events reach collectors in emission order. Final outcomes can arrive before intermediate events due to differing paths. Use `interaction_id`, timestamps, and sequence numbers scoped to source or transaction if needed. Sequence numbers need rules for restarts and multiple producers; a local incrementing integer does not establish global order.

Replace "absolutely zero loss and zero duplicates" with implementable, testable properties: durable writes, bounded redelivery, key-based deduplication, reconciliation, gap detection, and published recovery-window bounds.

### 6.3. Clocks and latency

Synchronize producer clocks, store UTC timestamps at defined precision, and monitor drift. Never overwrite `occurred_at` with receipt time to mask delayed arrivals.

In the illustrative scenario, producers target clock drift within two seconds. Beyond threshold, raise a data-quality alert and flag the time source untrusted. Collectors keep both occurred and observed times for investigation. Ordering or attack-window detection must state whether late events are accepted and for how long.

### 6.4. Disconnections, overload, and failure behavior policies

No single "always continue" or "always deny" rule fits every event. Policy must weigh risk against local durable-write capacity rather than letting a logger exception dictate sign-in availability.

Policy examples:

| Situation | Specified behavior |
|---|---|
| Collector temporarily down, outbox still writable | Continue approved flows, persist events durably, and retry; alert on depth and oldest record age. |
| Admin factor change fails to write durable event | Do not confirm change; transaction must leave no modified security state lacking mandatory record. |
| Creating admin session fails to write durable event within two seconds | Do not issue new session; return proper error and emit failure signal via independent monitoring if available. |
| Buffer nearing capacity | Alert before exhaustion; apply approved priority policy; never silently drop mandatory audit events. |
| Store full or prolonged pipeline outage | Enforce documented decisions per access group and event; state exact halt or degraded conditions. |

An outbox stores events durably for later dispatch. For transactional state changes, outbox events can commit in the same transaction to avoid "MFA changed without evidence." This is an architectural choice to prove; merely calling an external logger before or after updates does not guarantee consistency.

Capacity must reflect event rate, size, tolerated outage duration, and headroom. For instance, 100 events/second over two hours generates 720,000 events; averaging 2 KiB each requires ~1.37 GiB for payloads alone, excluding metadata and headroom. Test under realistic loads and protect buffered data rather than sizing only the final store.

If sampling or aggregating high-volume traffic, state targeted groups, dropped fields, drop-count tracking, and detection impact. Never arbitrarily sample factor changes, completed recoveries, or privileged account usage when requirements demand per-event evidence.

## 7. Protection, authorization, and log data lifecycle

### 7.1. Separating access from application admin rights

Someone authorized to edit accounts does not implicitly need rights to edit or delete evidence of their own actions. Separate rights to emit events, read logs, export data, manage policies, and purge expired data.

An illustrative model:

- Authentication service holds rights only to submit assigned event types.
- Support agents view only details needed for ticket handling, excluding secrets and full access sources.
- Investigators search detailed data within granted scope, with access and exports audited.
- Storage operators manage infrastructure with separated privileges; special actions require approvals and evidence.
- Retention-purge jobs run under a dedicated identity with isolated rights and execution logs.

Prevent unauthorized cross-tenant queries, protect data in transit and at rest, and govern keys and decryption rights. Never let CSV exports or investigation attachments bypass primary store authorization.

### 7.2. Integrity and limitations of evidence

Append-only storage, retention locks, or cryptographic signing can aid tamper detection depending on risk. A checksum stored beside the file under the same write permissions fails against someone able to modify both.

Even signed logs do not prove an event occurred if the producer itself was compromised. Requirements must combine producer protection, source authentication, least privilege, independent-source cross-checks, and signal-loss monitoring. State accurately "post-receipt modification detection" rather than claiming logs are absolutely unforgeable.

### 7.3. Retention and deletion deadlines

Specifications must state online searchable duration, total retention duration, purge/expiration across replicas, and investigation hold conditions per organizational policy. Never derive retention from remaining disk space.

Hypothetical example: logs searchable online for 30 days, retained 180 days total; daily expiration jobs finish purging due records within 24 hours past expiry. Backups, queues, exports, and archives must have matching schedules defined separately. Never claim deletion is complete if plaintext persists in an unaccounted sink.

For approved legal/investigative holds, record scope, rationale, accountable owner, and review date. Values like 30 and 180 days are design examples; real lifetimes must stem from usage purposes and system obligations.

## 8. From events to actionable detections

### 8.1. Specify rules, not just "alerting exists"

A rule needs input event sets, grouping keys, time windows, deduplication handling, thresholds, alerting deadlines, and receiving responders. For incomplete or late data, define how trustworthy the rule remains.

Example detection for targeted sign-in guessing against one account:

```text
Source: authentication.completed from trusted producer
Outcome: failure, reason_code = invalid_credentials
Grouping key: tenant + account_ref or login_hint_ref per policy
Counting unit: unique interaction_id, after event_id deduplication
Window: 5-minute sliding by occurred_at
Threshold: at least 20 failed transactions
Output: alert within at most 2 minutes when data arrives on time
```

Exclude `pending`, dependency errors, and transport retries from wrong-password counts. If one transaction checks factors multiple times, rules must select exact attempt events rather than summing every outcome into one counter.

A supplemental rule can watch multiple accounts probed from one source within a window. Still, shared networks contain many legitimate users, while attackers rotate sources. IP or `network_ref` is a contextual signal, not absolute proof of one person or device.

### 8.2. Correlating with successes and security changes

A sequence of "many failures, then success, then MFA method change" can merit investigation more than isolated events. Correlate via account ID, transaction, time, and security-change IDs while avoiding assuming every such sequence is a takeover.

Alerts should include links to related events, account or tenant scope, trigger rationale, and initial responder actions. Never put authentication secrets into emails, on-call tools, or incident management tickets.

If alerts drive automatic account locking, that is a separate access-control decision. It needs signal-reliability requirements, blast-radius limits, unlock procedures, and protections against attackers forging logs to lock out victims.

### 8.3. Monitoring health of the log pipeline itself

Zero attack alerts does not prove zero attacks. Producers may have stopped emitting or collectors may have stopped ingesting.

Signals to monitor include events emitted, durably persisted, received, schema-rejected, deduplicated, policy-dropped; oldest queued event age; query latency; clock-skewed source rate; and rule execution health.

Include periodic heartbeats for critical producers and distinctly tagged synthetic test events so real sign-in metrics stay accurate. Alerting about a broken queue solely through that broken queue limits detection; maintain an independent observability path commensurate with risk.

## 9. Measurable requirement set and risk linkage

Requirements below illustrate turning designs into commitments. Policy-referenced value sets, roles, and thresholds must be finalized in implementation records prior to acceptance.

| ID | Requirement | Risk | Accountable party | Primary evidence |
|---|---|---|---|---|
| AUTHLOG-01 | Every finished authentication transaction must have a final outcome per approved schema; never emit success before completing policy steps and issuing corresponding session. | R-L01, R-L02, R-L04 | Auth service and account team. | Reconcile transactions with events; right password plus bad MFA emits no sign-in success. |
| AUTHLOG-02 | Never log authentication secrets to any in-scope collection sink, including error and quarantine paths. | R-L03 | Producer owners, proxies, and observability platform. | Inject tagged test data across inputs and inspect all registered sinks. |
| AUTHLOG-03 | Admin factor changes must persist a durable record alongside the change before reporting success; issue no new admin session if mandatory events fail durable persistence within two seconds. | R-L02, R-L05 | Identity team and transactional storage. | Simulate outbox errors, kill processes, and reconcile state vs. events post-recovery. |
| AUTHLOG-04 | Under healthy dependencies, at least 99% of events are queryable within 60 seconds, measured over a one-hour window at 100 events/s acceptance load. | R-L01, R-L05 | Collection platform and search store. | Measure from source to queryability, not merely HTTP return time. |
| AUTHLOG-05 | Retries preserve `event_id`; alerts and metrics do not double-count identical events within a seven-day deduplication window. | R-L01, R-L05 | Producers, collector, and detection team. | Send duplicates, reorder events, restart, and replay within defined window. |
| AUTHLOG-06 | Rule for 20+ invalid-credential transactions in five minutes must alert within two minutes on timely data; late events have dedicated handling policy. | R-L01 | Detection team and on-call ops. | Replay test sequence with duplicates and noise; verify alert contents and timing. |
| AUTHLOG-07 | Sources with clock skew over two seconds must be flagged for time quality and alerted within five minutes of detection. | R-L05 | Time infra team and collector. | Simulate clock skew; preserve both original and receipt timestamps. |
| AUTHLOG-08 | Log read, export, config edit, and delete permissions must separate by role; cross-tenant queries or exports outside granted scope must be denied. | R-L04, R-L07 | Platform and access governance teams. | Negative permission tests, cross-tenant attempts, and admin action audits. |
| AUTHLOG-09 | 30-day online retention, 180-day total, and deletion within 24 hours post-expiry must execute across relevant sinks; holds have separate decisions. | R-L07 | Data owners and storage team. | Expired test data, purge job results, and replica checks per schedule. |
| AUTHLOG-10 | Collectors accept only authenticated producers within authorized event scope; payload source fields never self-grant authority. | R-L04 | Collection platform team. | Fake producers, valid producers in wrong environment, and out-of-scope events rejected. |

AUTHLOG-04 does not guarantee AUTHLOG-06: logs may be queryable while the rule engine is down. Similarly, full schema fields do not prove secret absence. Each requirement needs evidence matching the property it commits.

## 10. Example complete specification: never log authentication secrets

### AUTHLOG-02 — Data restriction across the entire collection pipeline

**Objective:** Reduce risk of log readers, support tools, or analytics services obtaining user sign-in capabilities.

**Scope:** Password, MFA, federated sign-in, recovery, and method-management flows; covering applications, gateways, proxies, agents, collectors, queues, query stores, traces, and system-managed exports.

**Prohibited data:** Passwords, OTPs, backup codes, private keys, TOTP secrets, client secrets, session cookies, access tokens, refresh tokens, authorization codes, and usable recovery or enrollment tokens. Password verifiers must also stay out of logs.

**Required behavior:**

1. Producers build events from an allowlist of fields; never attach raw requests, responses, or credential objects.
2. Access-logging and tracing paths strip prohibited headers, query parameters, and body fields before writing or forwarding to collectors.
3. Exceptions, token verification failures, and IdP response errors use only normalized reason codes and permitted diagnostics. Never use arbitrary error messages as audit payloads.
4. Collectors reject or safely handle schema-invalid events; rejection paths and quarantine queues obey the same data policy.
5. For session correlation, producers use dedicated non-authenticating observation IDs. For correlating claimed identifiers, apply approved reference-ID policies.
6. Permissions to enable diagnostic logs and edit filters must be controlled and audited; diagnostic modes must never disable the prohibited-data list.

**Acceptance criteria:**

| Case | Action | Expected outcome |
|---|---|---|
| Wrong password | Submit test password containing unique marker string. | Failure event present; password value absent across inspected sinks. |
| MFA failure | Use test code and trigger verification failure. | Method and reason logged; code and code-generating secret absent. |
| Recovery | Pass test token in URL, open link, and complete. | Access logs, app logs, and traces retain no token. |
| Invalid token | Send malformed, bad-signature, or wrong-audience test token. | Categorized reason code sufficient; input token uncopied into exceptions. |
| Invalid schema | Send test payload with prohibited field to controlled intake. | Handled per policy; error logs and quarantine hold no plaintext. |
| Diagnostics | Enable permitted diagnostic mode in equivalent test environment. | Prohibited-data policy remains active. |
| Export | Export generated events via investigation support function. | Export contains only allowed data, adding no raw requests or tokens. |

**Evidence collection:** Use synthetic secrets and markers in test environments, never real credentials. Inspect common encodings along each path, such as URL encoding or exception strings. Searching for markers is a helpful check yet does not absolutely prove all secrets are gone; review configs and event-creation code to confirm no path copies raw data intact.

**Responsibility:** Account team owns the requirement end-to-end; each team operating a producer or storage sink provides configs and evidence for their part. Registered sink inventories must update when adding observability tools.

## 11. Testing properties commonly missed

### 11.1. Semantics and linkage testing

Run flows with right password plus wrong MFA, complete MFA plus failed session creation, expired transactions, and replayed callbacks. Reconcile final system state against final events. "Factor check succeeded" must remain distinct from "entire sign-in succeeded."

For on-behalf-of changes, verify actor and subject differ accurately. For unresolved-account sign-ins, verify events assert no verified identity. For federated sign-ins, method info logs as verified only after provider results pass policy checks; never trust client-declared fields.

### 11.2. Untrusted input testing

Test long usernames, newlines, delimiters, Unicode data, and invalid correlation IDs. Events must remain well-structured, size-bounded, forge no extra records, and not break search systems.

Attempt self-setting forwarded headers from clients outside trusted proxies. Logged sources must reflect trust policies rather than arbitrary client claims. Also test fake producers or legitimate producers emitting wrong event types.

### 11.3. Durability and recovery testing

Disconnect collectors, induce buffer-write errors, fill capacity, and kill processes after security changes before dispatching events. Upon recovery, reconcile committed state against durable events and redelivery results.

Resend identical `event_id` values and reorder events. Transaction counts in alerts must not inflate with retry counts. Also test deduplication-window expiration boundaries to understand limits rather than assuming infinite deduplication.

### 11.4. Authorization, timing, and detection testing

| Group | Acceptance question |
|---|---|
| Authorization | Can support staff read another tenant's logs or delete evidence of their own actions? |
| Retention | Do expired records vanish from the right sinks within committed timeframes? |
| Latency | How quickly are events queryable and how quickly do rules fire alerts? |
| Clocks | When sources drift, do logs keep original timestamps and flag data quality? |
| Rules | Do 19 vs. 20 transaction thresholds behave accurately; do duplicates trigger false alerts? |
| Heartbeats | When a producer stops emitting, does monitoring detect signal loss or stay silent? |
| Overload | Does logging exhaust authentication resources or silently drop mandatory events? |

Tests must apply mixed loads including successes, failures, rate limiting, and dependency errors. Measuring one ideal-condition sign-in does not verify these requirements.

## 12. Tracing requirements through design and operations

A traceability chain for token-leakage risk might be:

```text
R-L03: Recovery token leaks into access logs
    -> AUTHLOG-02: Forbid secrets across all collection sinks
    -> Recovery route design + proxy query stripping + allowlist events
    -> Test tagged tokens in proxy logs, app logs, traces, and export stores
    -> Monitor config changes and audit when adding observability tools
```

Similarly, evidence-loss risk during collector outages must link to durability requirements, buffer sizing, full-buffer behavior, recovery tests, and alert recipients—not merely "agent installed."

When developing new features, update event catalogs and acceptance criteria right in design. When changing schemas, verify consumers, detection rules, and investigation queries still work. Renaming `reason_code` can break rules silently while app sign-ins appear normal.

Every requirement needs an owner, policy version, acceptance evidence, and review trigger. Changes like adding an IdP, adding monitoring SDKs, changing proxies, or opening new recovery paths can introduce new secret-logging points or event gaps. Old version evidence does not prove new designs still comply.

## 13. Applied exercise

An initial specification reads: "Log every sign-in, save IP and error messages for investigation; alert on many failures."

Convert this specification into an acceptance-ready requirement set:

1. List events for password+MFA sign-in, lost MFA, password reset, and session revocation.
2. Define what constitutes a transaction and when a final success outcome is emitted.
3. Design a schema with actor, subject, outcome, reason, correlation ID, and time sources.
4. Select required source data; state handling for unresolved accounts and untrusted IP headers.
5. Specify prohibited log data, including proxies, traces, exceptions, and error queues.
6. Set latency thresholds, deduplication rules, collector-down behavior, and full-buffer policies.
7. Write at least one success case, one negative case, one dependency-failure case, and one authorization test case.

Example partial answer: final events emit `outcome=success` only after password, MFA, and session-creation policy all pass. Steps share `interaction_id`, each event keeps its own `event_id`, and retries preserve that ID. Wrong passwords emit normalized reason codes without copying input-laden error strings; alerts count unique transactions in the finalized window. When admin MFA changes fail durable persistence, the system refuses to confirm success.

A complete requirement set tells implementers what data to emit and protect, testers what must be observable, and operators when evidence is missing or untrustworthy. That is the foundation for authentication logging directly supporting security goals instead of merely piling up data.
