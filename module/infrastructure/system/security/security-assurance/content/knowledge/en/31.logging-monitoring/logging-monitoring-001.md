# Security Logging: Designing Verifiable Security Logs

## 1. What Is Security Logging?

**Security logging** is the intentional recording of events that help answer security questions: *Who or what component performed what action? Which resource was affected? At what time? Did the system allow, deny, or otherwise handle it? Is there trustworthy evidence for investigation and for proving that controls are operating?*

Within the **Logging and Monitoring** chapter of the **SECURITY_SECURITY_ASSURANCE** module, security logging is part of **security assurance**: turning requirements, risk analysis, and security controls into observable evidence, thereby enabling verification, auditing, deviation detection, and remediation. Having logs does not automatically mean a system is assured to be secure: logs must have sufficient context, reflect truth within the limits of the emitting source, be transported and protected appropriately, and be queryable and verifiable.

Distinguishing related concepts:

| Concept | Primary Purpose | Example |
| --- | --- | --- |
| Application/operational log | Troubleshooting and understanding software behavior | Request processing time, database connection errors |
| **Security log** | Detecting, investigating, and proving security-relevant behavior | Failed logins, denied permission requests, administrative role grants |
| Audit trail | Reconstructing an action chain tied to accountability and changes | Who approved a permission change, before/after state, outcome |
| Metric | Measuring trends as aggregated numbers | Number of authentication failures per minute |
| Trace | Following the path of a transaction across services | A request passing through gateway, identity, and billing services |
| Monitoring/detection | Analyzing data to identify conditions requiring action | Alerting on anomalous administrative account logins |

An event can serve multiple purposes, but security logging has stricter requirements regarding **identity, security decision outcomes, integrity, access control, and traceability**. Simply seeing HTTP 403 in an access log is not enough to know which policy denied the request or what action was blocked.

### Learning Outcomes

After this lesson, learners will be able to:

1. Translate a risk and a security control into testable logging requirements.
2. Identify events to record, minimum data fields, and data that must never be placed in logs.
3. Design collection flows, retention, access control, and detection of log loss or tampering.
4. Create detection use cases tied to response and investigative evidence.
5. Verify log coverage, accuracy, latency, and trustworthiness through concrete tests.

## 2. Starting from Risk and the Questions to Answer

Do not choose events just because a library provides a logging call. Start from **security objective → risk → observable action → evidence to collect → verification test**.

For example, the objective is *only authorized principals may grant administrative roles*.

| Component | Design |
| --- | --- |
| Asset | Tenant administrative privileges and user accounts |
| Risk | Account compromise or self-escalation of privileges |
| Preventive control | Permission checks, strong authentication, policy-based approval |
| Assurance question | Is every role grant attempt, including failures, recorded with identity, target, role, and outcome? |
| Events to record | `iam.role_grant` with `success`/`deny`/`error`; related approval event if applicable |
| Verification | Valid role grant, unauthorized role grant, service error, and reconciliation of events against actual changes |
| Response | Alert on anomalous privileged actions; investigate and revoke privileges if needed |

A good logging requirement should specify **scope** (services and environments), **event emission point** (after decision or after transaction), **mandatory fields**, **collection destination**, **acceptable latency**, **retention rules**, **owner**, and **verification method**. Writing only “enable audit log” does not define when the requirement is complete.

### High-Value Event Categories

| Category | Typical Events | What to Capture |
| --- | --- | --- |
| Authentication | Login success/failure, MFA challenge/failure, logout, session refresh/revocation | System-verified identity, method, outcome, standardized reason |
| Authorization | Allowed or denied access to critical resources | Subject, action type, resource, policy/decision ID, outcome |
| Accounts and privileges | Account creation/disabling, group/role changes, emergency account usage | Actor, affected target, before/after privileges, related approval |
| Secrets and keys | Key creation/rotation/revocation, anomalous secret store access | Reference ID, operation type, outcome; **never log secret values** |
| Sensitive data | Bulk export, classification change, critical data deletion | Target, scope/total record count, business purpose if applicable |
| Security configuration | IAM policy changes, firewall, audit settings, disabling detection, CI/CD flow changes | Before/after state, scope, actor, and request/change ID |
| Infrastructure and cloud | Security group changes, service account grants, public access creation, logging changes | Resource ID, control-plane actor, outcome, and impact scope |
| Log pipeline itself | Collector stopped sending, backlog, source authentication error, dropped events, retention deletion/modification | Issue source, count/latency, actor making the change, and independent evidence |

Events can originate from applications, identity providers, API gateways, operating systems, containers/Kubernetes, cloud control planes, database audits, endpoints, or CI/CD systems. **Prioritization** is based on risk, not on log line volume.

## 3. Designing Structured Event Records

Security logs must be easy for both humans and machines to analyze. Use a **versioned schema** instead of writing free-form strings like “user updated something”.

### 3.1. Fields to Consider

| Field | Role / Notes |
| --- | --- |
| `event_id`, `schema_version` | Unique identifier for correlation/deduplication; manages schema evolution |
| `event_type`, `action` | Consistently named convention, e.g. `iam.role_grant` |
| `event_time` | Time the action occurred, in UTC with appropriate precision |
| `observed_at`/`ingested_at` | Time recorded by source/collector, helping evaluate latency and clock skew |
| `source.service`, `source.environment`, `source.instance` | Service, environment, and instance emitting the event |
| `actor.id`, `actor.type` | Identity from a **server-verified** authentication context, or `anonymous` |
| `target.type`, `target.id` | Type and identifier of the affected resource |
| `action`, `outcome`, `reason_code` | Action and standardized outcome such as `success`, `deny`, `failure`, `error` |
| `request_id`/`trace_id`/`correlation_id` | Links records of an operational flow; not used as proof of identity |
| `policy_id`, `approval_id`, `change_id` | Links security decision to policy/approval/config change when applicable |
| `network_context` | IP/ASN/device if serving a use case and aligned with data policy |
| `classification`, `retention_class` | Sensitivity classification and retention group for downstream controls |

The following **sample record** is illustrative data and does not contain real tokens or identities:

```json
{
  "schema_version": "1.0",
  "event_id": "evt_7c4f",
  "event_type": "iam.role_grant",
  "event_time": "2026-11-28T03:12:14.500Z",
  "source": {
    "service": "identity-service",
    "environment": "prod",
    "instance": "idp-03"
  },
  "actor": {
    "id": "usr_82a",
    "type": "human",
    "auth_assurance": "mfa"
  },
  "target": {
    "type": "role_binding",
    "id": "bind_241",
    "subject_id": "usr_914"
  },
  "action": "grant_admin_role",
  "outcome": "success",
  "reason_code": "POLICY_ALLOWED",
  "change": {
    "role_before": "viewer",
    "role_after": "admin"
  },
  "approval_id": "apr_203",
  "request_id": "req_56e2",
  "classification": "internal-security",
  "retention_class": "privileged-action"
}
```

Notes:

- `event_time` should be generated where the action executes; the time the collector receives the event should be kept separate to detect late-arriving events.
- `actor.id` must come from a **trusted authentication context**; never take a client-supplied `X-User-Id` header as-is and treat it as an authenticated actor.
- When an operation fails before authentication, distinguish `claimed_identifier` (normalized/minimized if needed) from the actual `actor.id`. Do not guess the responsible party.
- Reason codes should be specific enough for investigation without exposing sensitive information to end users.
- When a value is unknown, represent **unknown** explicitly; do not fill in fake values just to populate fields.
- `event_id` can be used to detect duplicates in the pipeline, but a UUID or unique ID **does not by itself guarantee** logs have not been tampered with.

### 3.2. Emitting at the Right Time

A permission change request may go through authentication, authorization check, approval, data write, and returning the result. If “role grant succeeded” is logged right after passing authorization but before database commit, the log will misrepresent the outcome if the transaction rolls back.

Conventions:

- Log `attempt` and `deny` at the corresponding processing point when both intent and decision need to be observed.
- Log `success` when **the actual change has taken effect** or when a domain event confirms commit.
- Log `error` with a sanitized error code if the system cannot determine the state; apply additional reconciliation when outcomes are ambiguous.
- For critical data changes, consider a **transactional outbox** to durably write the event alongside the transaction, then forward it to the bus/collector. Design for at-least-once processing and deduplicate by `event_id`; avoid assuming exactly-once delivery across all components.

This is where security logging ties to **correctness of evidence**, not merely logger statements in source code.

### 3.3. Naming and Schema Compatibility

Standardize a taxonomy: `authn.login`, `authn.mfa_challenge`, `authz.decision`, `iam.role_grant`, `secrets.key_rotate`, `security.logging_config_changed`. Use `schema_version`, contracts for required/optional fields, data types, and an `outcome` enum. Validate schemas at both producer and collector; breaking changes must have a migration plan and a dashboard tracking rejected records.

Do not arbitrarily change the meaning of `actor`, `target`, or `success`, because investigative queries and detection rules may misinterpret them even while the log stream keeps flowing.

## 4. Minimizing Sensitive Data and Preventing Log Injection

Security logs often contain sensitive information: account identifiers, IPs, resource paths, and activity history. The logging system itself becomes an **asset to protect**.

**Do not log** passwords, OTPs, session cookies, access/refresh tokens, API keys, private keys, connection strings with credentials, secret contents, card numbers, unnecessary PII payloads, or medical/business data just “in case of investigation”. Also avoid logging raw full HTTP headers, bodies, URL queries, and stack traces if they may contain secrets.

Apply these principles:

1. **Data minimization at the source:** create an allowlist of required fields rather than sending the entire request into the pipeline and filtering later; collector-side filtering is only an additional defense layer.
2. **Pseudonymization where appropriate:** use stable internal IDs for use cases, separate the real-identity lookup system, and control decryption/correlation permissions.
3. **Structured encoding:** serialize JSON using a safe library; block/control control characters in input values. Never concatenate attacker-controlled strings into raw log lines.
4. **Assign classification and access control:** sensitive security data does not mean every engineer should be allowed to view it.
5. **Define purpose and retention period:** according to legal, contractual, policy requirements, and risk model; there is no single day count that applies to every system.
6. **Verify redaction with test cases:** inject synthetic tokens and dummy data into test requests and search across application logs, collectors, SIEM, and backups.

Example of a log vulnerable to newline injection:

```text
# Unsafe: username comes from the client and is concatenated directly into a log string
logger.info("Login failed for " + username);
```

If `username` contains newlines and forged event content, line-oriented log tools can be misled. A better approach is to use a structured field-logging API, validate length/data types, let the encoder handle escaping, and log only appropriately handled identifiers.

## 5. Collection Architecture: From Source to Evidence

A simple pipeline:

```mermaid
flowchart LR
    A["Application / API / IdP"] --> C["Agent / Collector"]
    B["Cloud, OS, Kubernetes, DB audit"] --> C
    C --> D["Validate schema, filter safely, tag source"]
    D --> E["Durable queue / buffer"]
    E --> F["Centralized, access-controlled log store"]
    F --> G["Search / SIEM / correlation"]
    G --> H["Alert, case, response"]
    F --> I["Evidence archival per retention"]
    J["Health & loss metrics"] -.-> C
    J -.-> E
    J -.-> F
```

### 5.1. Trust Boundaries

| Point | Threat | Appropriate Measure |
| --- | --- | --- |
| Producer | Attacker modifies/deletes events or sends fake data | Separate audit functionality, access control, sign/identify source when needed, reconcile with independent control plane |
| Transport | Eavesdropping, log injection/modification | Transport encryption, mutual authentication if appropriate, network segmentation, restrict allowed sending sources |
| Collector | Spoofed sources, log injection, traffic bursts | Source authentication, schema validation, size/rate limits, quarantine malformed records |
| Queue/Buffer | Data loss during congestion or restart | Durable queue, retry with backoff, idempotency, monitor backlog, alert on threshold breach |
| Storage | Insider/attacker deletes, alters, or over-reads data | Role-based access control (RBAC), encryption, key protection, retention lock/immutability when needed, audit activity on the log store itself |
| SIEM/Export | Data leakage via queries, exports, or dashboards | Least privilege, log queries/exports, restrict downloads, mask sensitive fields |
| Time | Host clock skew causing wrong event ordering | Time synchronization, record both `event_time` and `ingested_at`, monitor clock skew |

**Integrity** has multiple levels: checksums detect accidental transmission/storage errors; hash chains help detect reordering or deletion of records within the verified chain scope; digital signatures combined with trusted key sources verify origin; immutable storage reduces the ability to modify/delete within the policy period. No single measure proves absolutely that **an event never existed** if the producer was compromised and never emitted the log.

For privileged or high-risk actions, there should be a more independent verification source, such as **cloud control-plane audit**, to reconcile against application-emitted events, along with monitoring for logging being disabled.

### 5.2. Log Loss and Pipeline Failure Behavior

Answer beforehand: if the collector is offline, what does the producer do; if the queue is full, what gets dropped; which events are prioritized; who is alerted; and what data is resent?

- **Do not silently drop** high-assurance events; measure events generated/received/accepted/rejected and latency.
- For audit events tied to sensitive transactions, choose an outbox/durable queue or equivalent durable mechanism. Perform risk analysis to decide when business operations should block if evidence cannot be recorded; blocking all operations whenever the log store is interrupted can also create availability risks.
- Define policies for buffering, backpressure, retries, dead-letter/quarantine, and recovery after disruption.
- For high-volume debug/telemetry data, sampling can be reasonable. **Do not apply blind sampling** to privileged events, critical denials, or monitoring configuration changes.
- A “collector alive” metric is not enough: measure **completeness of critical events** through end-to-end checks.

### 5.3. Protecting the Evidence Lifecycle

Typical lifecycle: **creation → transport → normalization → hot storage for search → retention storage → controlled evidence export → traceable expiration/deletion**.

Define retention by event class, investigative need, audit requirements, legal obligations, and storage capacity. Fast search storage and long-term archival storage may be separated, but retrievability, decryption procedures, integrity verification, and expiration management must be verified. Permissions to delete logs, change retention, or disable collection must themselves be audited, tightly restricted, and alerted on.

## 6. Security Logging in Applications and Distributed Systems

A **Java-style pseudocode** example illustrating the event contract at the decision point:

```java
// Illustrative data: real implementations require concrete AuditEvent/AuditSink types.
AuthorizationDecision decision =
    authorizationService.evaluate(principal, "invoice.export", invoice);

AuditEvent event = AuditEvent.builder()
    .eventType("authz.decision")
    .schemaVersion("1.0")
    .eventId(ids.newEventId())
    .eventTime(clock.instant())
    .actorId(principal.verifiedSubjectId())
    .targetType("invoice")
    .targetId(invoice.nonSensitiveId())
    .action("invoice.export")
    .outcome(decision.isAllowed() ? "success" : "deny")
    .reasonCode(decision.stableReasonCode())
    .correlationId(requestContext.serverGeneratedCorrelationId())
    .build();

auditSink.publish(event);
```

This is only the **authorization decision event**; it does not automatically prove the export completed. To record completion of the export operation, a separate event is needed when the operation actually finishes. `principal` data comes from authentication middleware; `requestContext` carries a system-controlled correlation ID. `auditSink.publish` should have clear contracts for delivery, retries, errors, and completeness measurement; a plain console logger cannot replace those guarantees.

In microservices architectures:

- Propagate `trace_id`/`request_id` across gateway, application, and downstream services, but **never accept client headers as user identity**.
- Log accountable decisions at each boundary instead of letting each service declare “entire transaction succeeded”.
- Distinguish human identity, workload/service identity, and impersonation/delegation; if A acts “on behalf of” B, record both the initiator and the delegated subject.
- Use `event_id` and `correlation_id` to link chains; account for asynchronous operations, retries, out-of-order events, and duplicates.
- For cloud/Kubernetes, reconcile application logs with control-plane events such as IAM policy, service account, or cluster permission changes; collect logs from the platform itself rather than only from pods.

## 7. From Logs to Detection and Response

**Logs are input data; detection is the logic analyzing that data.** Each detection use case requires at least data sources, logic, priority, valid exclusions, thresholds/tuning, acceptable latency, alert recipients, and a response runbook.

Password spraying detection example:

> Within a short time window, multiple failed logins from the same source targeting many different accounts may indicate password guessing.

Illustrative rule (pseudocode syntax; must be adapted to the actual SIEM):

```text
FROM security_events
WHERE event_type = "authn.login"
  AND outcome = "failure"
WINDOW 5m
GROUP BY source.ip_or_privacy_safe_fingerprint
WHEN count_distinct(actor.claimed_identifier) >= tuned_account_threshold
 AND count(events) >= tuned_failure_threshold
ALERT "Possible password spraying"
```

**Do not treat illustrative thresholds as universal standards.** NAT, proxies, corporate VPNs, load tests, or IdP errors can cause false positives; attackers distribute sources or stretch timeframes to evade rules. Validate against real data and review periodically. If required fields are missing or log sources are interrupted, alert on **loss of detection capability**, rather than implicitly inferring “no attacks occurred”.

Other use cases:

| Detection Use Case | Primary Signal | Additional Checks |
| --- | --- | --- |
| Out-of-process admin role grant | `iam.role_grant=success`, privileged role, no valid approval | Approval, actor, time, actual IAM change |
| Disabling logging or reducing retention | `logging_config` change or collector stop | Change ticket, authorized identity, independent audit source |
| Access probing / exploitation | Multiple `authz.decision=deny`, followed by `success` on same target | Valid policy change? Misconfiguration? |
| Anomalous data extraction | Repeated/bulk exports or outside normal workflow | Granted permissions, scheduled job, data classification |
| Break-glass account usage | Authentication/action events from emergency account | Was there an approved emergency and post-review? |

Each alert should link **raw data + detection rule/version + timestamp + asset + confidence + case ID** so investigators can reconstruct the conclusion. An alert is not proof of guilt; it must be verified and the resolution recorded.

## 8. Proving Logging Controls Operate Effectively

For security assurance, it is necessary to prove not just “configured” but “**emits the right events, receives completely, stores securely, retrieves reliably, and is usable when needed**”.

### 8.1. Requirement – Evidence – Test Matrix

| Req ID | Testable Requirement | Evidence to Retain | Test and Expected Outcome |
| --- | --- | --- | --- |
| LOG-01 | Every admin role grant emits an event with actor, target, and outcome | Schema, anonymized log sample, request/change ID | Perform valid grant and unauthorized deny; query both events with correct outcomes |
| LOG-02 | Events reach central store within approved latency limit | Ingest latency dashboard, correlated event IDs | Emit event with unique ID, measure time-to-ingest against internal SLO |
| LOG-03 | Privileged events are not silently lost during brief collector outage | Queue/retry metrics, incident/chaos log, event IDs | Controlled collector stop and recovery; reconcile counts and IDs |
| LOG-04 | Unauthorized users cannot read/delete sensitive logs | IAM policies, log store audits | Attempt read/delete with unauthorized account and verify denial |
| LOG-05 | No tokens/passwords appear in managed log streams | Allowlist/redaction rules, test scan results | Send dummy secret strings in test requests; confirm absent across all collection points |
| LOG-06 | Logging configuration changes are monitored | Cloud audit / config change logs, rules, and alerts | Change config in test environment; corresponding event/alert generated |
| LOG-07 | Logs remain usable for investigation throughout retention period | Retention policy, export samples, restore records | Retrieve samples matching retention window and verify readability and correlation |

SLO values (e.g., latency thresholds, completeness rates) **must be established by the system itself based on risk and capability**, not copied arbitrarily and claimed as compliant. Evidence should be tagged with deployment version, environment, test timestamp, and tester identity. Sanitize identifiers in shared reports.

### 8.2. End-to-End Verification Procedure

1. **Preparation:** define use cases, expected events, required fields, sources and destination stores, query permissions, and test timeframe.
2. **Generate controlled events:** execute success, denied, and error cases; each case has an `event_id`/`request_id` for correlation.
3. **Source-to-destination reconciliation:** verify event type, timestamp, actor/target, outcome, absence of secrets in payload, and duplicate/missing event counts.
4. **Test transport and storage failures:** temporarily pause a component in a test environment; observe backlog, retries, outage alerts, and recovery.
5. **Security testing:** send malicious values with newlines/control chars; verify encoding, unauthorized access blocks, delete/modify attempts, and log access auditing.
6. **Detection/response testing:** trigger rule conditions in a safe environment; verify alerts reach the right responders with sufficient context and an executable runbook.
7. **Retain evidence:** configuration snapshots, masked query/log samples, test outcomes, discrepancies, owners, and remediation dates.

These tests should be **automated where feasible** in CI/CD or staging environments, paired with periodic production checks using synthetic canary events containing no sensitive data. Production also requires monitoring log “freshness”, latency, schema-invalid rates, and presence of critical sources.

### 8.3. Distinguishing Assurance Statement Levels

| Claim | Appropriate Evidence | Limitation |
| --- | --- | --- |
| “Application calls logger” | Code review, unit tests | Does not prove events reached the store |
| “Pipeline received test event” | Source-to-destination event IDs, ingest metrics | Does not guarantee all real events are recorded |
| “Regular users cannot delete logs” | Policy + permission testing | High-privilege admins or compromised producers may have different capabilities |
| “Store has tamper/delete protection” | Immutability config, audit, and testing with appropriate roles | Does not prove the emitting source recorded all events |
| “Detection works for tested scenarios” | Rule version, alert, case, end-to-end timing | Coverage gaps or other false negatives may still exist |

A serious security assurance report must state the **scope and limitations of its conclusions**. Finding a single successful log line is not enough to prove the entire system has a trustworthy audit trail.

## 9. End-to-End Example: Detecting Unauthorized Admin Role Grants

Suppose a SaaS platform has tenant A. Requirement: only a strongly authenticated tenant owner with valid approval may grant the `admin` role.

**Design flow:**

```mermaid
sequenceDiagram
    participant U as User
    participant API as API / AuthZ
    participant DB as Role storage
    participant O as Audit outbox
    participant Q as Queue / Collector
    participant SIEM as Log store / SIEM
    U->>API: Request admin role grant
    API->>API: Authenticate + check policy
    alt Not allowed
        API->>O: Deny event (actor, target, reason)
        API-->>U: Reject
    else Allowed
        API->>DB: Write role binding
        DB->>O: Outbox event in same transaction
        API-->>U: Return result after commit
    end
    O->>Q: Send event with event_id
    Q->>SIEM: Validate + store event
    SIEM->>SIEM: Match privileged action rule
```

If business logic processes the outbox within a single transaction, tying `success` events to commit has clearer semantics. For the `deny` branch, the design must define how to persist events reliably without creating excessive availability pressure; the diagram is illustrative and does not assume every denial requires a database transaction.

**Test scenarios:**

- Authorized user grants `admin`: logs `success`, including actor, tenant, target, before/after roles, and approval ID; system reconciles against actual role state.
- Unauthorized user requests `admin` grant: logs `deny` with standardized reason; role remains unchanged.
- Audit outbox or collector temporarily fails: event is retried or data-loss alert fires as designed; system does not report “audit succeeded” when events were actually dropped.
- Administrator modifies SIEM config to remove the rule: configuration change is audited via an independent path with appropriate review/alerting.
- Exporting evidence for auditors: provide reproducible queries/snapshots, policy versions, approvals, timestamps, test results, and proof that viewing permissions are restricted.

**Key takeaway:** authorization requirements, `iam.role_grant` events, alert rules, log retention controls, and test cases all trace back to **the same risk**. This linkage proves the security control is systematically monitored.

## 10. Common Implementation Mistakes

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Logging only exceptions or HTTP status codes | Lacks context on security decisions | Design events around use cases and schemas |
| Logging `success` before commit | Creates inaccurate audit trails | Tie events to commit/outbox or confirmed state |
| Trusting all values from client headers | Actor can be spoofed | Extract identity from trusted authentication context |
| Logging full requests/responses | Leaks secrets and personal data | Field allowlists and redaction at source |
| Printing free-form strings with unvalidated input | Log injection, broken queries | Structured logging, encoding, length limits |
| Having a collector without backlog monitoring | Prolonged log loss or delay goes undetected | Monitor freshness, queue lag, drop/error metrics |
| Allowing unrestricted log store edits/deletions | Evidence easily destroyed | Least privilege, retention controls, risk-based immutability |
| Checking only “event exists” | Misses wrong actor, outcome, latency, duplicates | End-to-end tests and reconciliation against actual state |
| Alert rules without runbook/owner | No one responds or alerts are noisy | Assign owners, severity tiers, tuning, and drills |
| Assuming no logs means no events | Wrong investigative conclusions when sources are off | Monitor pipeline coverage and integrity |

## 11. Practical Exercise

Select one high-risk action in your system, such as **creating an API key, exporting personal data, or modifying an IAM policy**, and create a concise, reviewable design document:

1. Describe the risk, preventive controls, investigative questions, and conditions under which the action is permitted.
2. Define at least three cases: `success`, `deny`, `error`; finalize event emission points and the `outcome` contract.
3. Build a schema containing verified actor, target, action, outcome, timestamp, correlation ID, event ID, and business-specific fields.
4. Classify sensitive data; exclude secrets, define query access, retention, and how tamper/deletion resistance will be proven.
5. Describe the path from application to log store, failure recovery mechanisms, health metrics, and alerting conditions.
6. Write **one** detection rule, valid exceptions, and a response runbook.
7. Provide test cases with IDs, inputs, expected events, reconciliation queries, and retained evidence.

**Self-assessment criterion:** someone who did not develop the feature can read the design document to reproduce the test cases, understand what the logs represent, and identify where evidence limitations lie.

## 12. Key Takeaways

Effective security logging must simultaneously satisfy four goals: **sufficient events to answer risk questions; accurate semantics of actions and outcomes; protection against loss, tampering, and leakage; and measurability and testability from source to investigation**. In continuous security assurance, each logging requirement should have a corresponding owner, test, metric, detection, and verifiable evidence. Logs are the foundation of security observability; their value depends on event quality and the trustworthiness of the entire creation, transport, storage, and consumption chain.
