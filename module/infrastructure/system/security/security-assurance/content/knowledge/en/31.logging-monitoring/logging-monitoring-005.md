# Centralized Logging: Centralized Log Collection and Ensuring Verifiability

In a distributed system, events tied to a single request can appear across gateways, applications, databases, servers, container platforms, identity services, and cloud accounts. If each component stores logs only locally, operators struggle to correlate events chronologically; when a host is replaced, an account is compromised, or a service fails, part of the evidence can disappear as well.

**Centralized logging** is the capability to collect logs from defined sources, transport them to a centrally managed system, normalize, protect, store, and provide query/analysis mechanisms for operations, security detection, investigation, and auditing. “Centralized” here may mean **a unified governance and query layer** across multiple data stores; it does not require every event to reside on one server or in a single geographic region.

Within the **SECURITY_SECURITY_ASSURANCE** module, this topic belongs to the **Logging and Monitoring** chapter. Security assurance aims beyond checking whether “logging is enabled” or “a dashboard exists”. Organizations must produce **evidence** showing that critical events are actually generated, traverse the pipeline, are protected from unauthorized access/modification, can be retrieved within required timeframes, and are used to detect and remediate anomalies. Evaluation results must connect **security objective → control → test → evidence → detection → remediation**.

After this lesson, learners will be able to design a centralized logging flow with clear accountability, specify log sources and minimum data fields, establish reliability and log protection requirements, verify end-to-end flows with test events, evaluate coverage, and compile assurance records for audits or incident response.

## 1. What Problems Does Centralized Logging Solve?

Consider a scenario: an administrative account logs in via an identity provider, alters a cloud network policy, and then accesses a database via a workload connection. Each action may be recorded by a different system:

- Identity Provider (IdP): logins, MFA, token issuance, role and group changes.
- Cloud control plane: API calls creating, modifying, or deleting resources and policies.
- Network infrastructure: connection flows, firewall decisions, VPN, proxy, or DNS.
- Hosts/containers: privileged operations, processes, and configuration file changes.
- Applications: account modifications, sensitive operations, and authorization check outcomes.
- Databases: data access or permission changes per enabled audit types.

If logs reside only on individual sources, investigators must access multiple systems, reconcile varying formats and timezones, and manually reconstruct behavior chains. Centralized logging establishes a stable collection path and shared context so events can be searched, reconciled, and monitored.

### Value and Limitations

| Desired Value | How Centralized Logging Helps | What Cannot Be Concluded Automatically |
|---|---|---|
| **Observability** | Search and correlate events across multiple sources, apps, and accounts. | Whether any critical source is missing or has logging disabled. |
| **Anomaly detection** | Supplies data to rules, dashboards, and alerting/SIEM systems. | Whether detections are accurate, timely, and acted upon by responders. |
| **Investigation** | Preserves events and context chronologically, reconciling multiple paths. | Whether logs are complete, unaltered, or prove an action never occurred. |
| **Audit evidence** | Traces logging configs, access history, and verification results. | Whether an existing log store satisfies all security or legal mandates. |
| **Evidence durability** | Reduces reliance on logs sitting on ephemeral or replaceable hosts. | Whether the central store itself is immune to compromise or single points of failure. |

**Logs differ from metrics and traces.** Logs record contextual events; metrics typically describe numerical measurements over time; distributed traces link spans of a request across services. These three telemetry types complement each other, yet having traces or metrics does not substitute for audit logs.

**Log management differs from SIEM.** A centralized system might only collect, store, and search. A SIEM adds analysis, correlation, and security detection capabilities. A system providing both still requires separate testing of collection quality and detection effectiveness.

## 2. General Architecture of a Centralized Logging Pipeline

~~~mermaid
flowchart LR
    A["Apps, OS, DB, IAM, network, cloud audit"] --> B["Collector / agent / API connector"]
    B --> C["Buffering, queuing, and protected transport"]
    C --> D["Validation, parsing, enrichment, routing"]
    D --> E["Access-controlled storage"]
    E --> F["Search, dashboard, SIEM, investigation"]
    D --> G["Quarantine / dead-letter for failed events"]
    B --> H["Pipeline telemetry"]
    C --> H
    D --> H
    E --> H
    H --> I["Pipeline and coverage alerts"]
~~~

The illustrative flow comprises six layers:

1. **Event producers:** applications, operating systems, appliances, identity components, control planes, or SaaS services.
2. **Collectors/agents/connectors:** read from files/journals, streams, syslog, endpoints, APIs, or platform events; attach source-identifying metadata and forward.
3. **Buffering/transport:** handle connectivity outages, apply authentication, encryption, retries, throttling, and backpressure control.
4. **Processing:** validate formats, tag environments, normalize fields, filter sensitive data, route by purpose, and record errors.
5. **Storage:** manage partitioning, retention, search, access protection, required log preservation, and recovery.
6. **Consumers:** queries, dashboards, detection rules, case management, audits, or controlled exports.

Monitor **the logging pipeline itself**. If an agent stops sending or a parser silently drops events, dashboards can remain operational while essential evidence disappears.

### Centralized Does Not Mean a Single Point of Failure

A central store or account can become an attractive target. Design must consider fault tolerance, separation of administrative duties, data partitioning models, regional redundancy, independent backup locations, and appropriate recovery plans. For data residency requirements, logs can stay in-region and be queried via a federated layer; assess access controls and cross-region transfer rules.

## 3. Building an Inventory and Selecting Log Sources by Risk

**Coverage cannot be evaluated without a list of mandatory sources.** The catalog should derive from asset inventories, data flows, threat models, detection requirements, and audit obligations for each system.

| Source Group | Events to Consider | Assurance Questions |
|---|---|---|
| IAM/IdP/SSO | Login success/failure, MFA, user/role/group changes, credential issuance or revocation. | Are privileged events sent completely from every tenant with clear timestamps and actors? |
| Cloud control plane | Resource create/delete, IAM changes, network configs, keys, logging, and org-level policies. | Are audit logs enabled for the right accounts, regions, and operation types? |
| Operating systems/hosts | Privileged logins, sudo, security config changes, sensitive tasks, service errors. | Are agents active on all applicable hosts, including ephemeral hosts? |
| Containers/Kubernetes | API audit, RBAC changes, workload creation, secret operations, runtime logs, cluster events. | Are managed control planes and nodes/workloads collected per shared responsibility? |
| Applications/API gateways | Endpoint access, authn/authz errors, sensitive operations, business state transitions. | Do events carry sufficient event ID, actor, outcome, and correlation ID for investigation? |
| Databases/data platforms | Permission changes, queries, or sensitive data actions within chosen audit scope. | Does audit policy match sensitivity without creating data-leakage risk? |
| Network and perimeter | Firewalls/flows, proxies, DNS, load balancers, VPN, WAF. | Are enough observation points present to evaluate relevant access paths? |
| Backup, KMS, and security tools | Key policy changes, sensitive key usage, backup failures, detection config edits. | Are actions capable of deleting or disabling evidence recorded? |
| CI/CD, repositories, IaC | Pipeline changes, permissions, token creation, deploys, critical config edits. | Can a production change be traced back to approver and artifact? |
| SaaS and third-party providers | Tenant audits, permission changes, exports, sharing, and integrations. | Are log APIs accessible, and what scope/retention, lag, or quota limits apply? |

For example, systems processing sensitive data should prioritize traceability of permission changes and data access. High-request-volume systems may keep only statistics for routine events, but **must not arbitrarily sample or drop mandatory audit events** if doing so undermines verifiability.

### Creating a Mandatory Matrix

For each source type, record at minimum: system/account, resource ID, environment, geographic region, owner, data classification, required event types, generation/export mechanism, transport path, destination, retention, authorized readers, check cadence, and linked controls. Update the matrix whenever new accounts, regions, autoscaling nodes, SaaS integrations, or data flows appear.

If a source lacks support for an audit event type, document the **observability limitation and residual risk**; do not mark it “controlled” just because the connector reports no errors.

### Shared Responsibility of Logging

In IaaS, customers typically configure logging for guest OSes and applications, while CSPs provide control-plane and exportable service audits. In PaaS/managed databases, CSPs operate platform components per commitments, while customers enable and collect configurable service logs. In SaaS, audit capabilities, exports, retention, and event availability depend on the product, service tier, and contract.

Accountable parties within the organization must still **verify** what they are supplied and assess CSP-side evidence for components not directly observable. “The vendor keeps logs” does not prove the organization has required access, retention duration, or investigative utility.

## 4. Designing Structured Events with Sufficient Context

A centralized system is hard to use if each source emits arbitrary free text. **Structured logging** uses machine-readable formats, typically JSON, enabling field-level search and cross-system correlation.

Illustrative event record:

~~~json
{
  "event_time": "2026-11-28T03:15:20.123Z",
  "event_id": "evt-order-api-000381",
  "source": {
    "service": "order-api",
    "environment": "production",
    "region": "region-a",
    "instance_id": "order-api-pod-17"
  },
  "event": {
    "category": "authentication",
    "action": "login",
    "outcome": "failure",
    "severity": "warning"
  },
  "actor": {
    "type": "user",
    "id": "user-pseudonym-42"
  },
  "request": {
    "correlation_id": "req-80e7c",
    "client_ip": "198.51.100.24"
  },
  "reason_code": "INVALID_CREDENTIAL"
}
~~~

The IP address belongs to the documentation range; remaining values are hypothetical. In production systems, IP addresses, identifiers, and access metadata may constitute personal data: collect and retain only when necessary under applicable policies/regulations.

### Fields to Standardize

| Field | Purpose | Notes |
|---|---|---|
| **event_time** | When the event occurred at the source. | Prefer UTC with explicit timezone; document precision and possible clock skew. |
| **ingest_time** | When the central system received the event. | Used to measure lag; does not replace actual event occurrence time. |
| **event_id** | Identifies/deduplicates records if supported by the source. | Must remain stable across retries; do not assume global uniqueness across all sources. |
| **source + asset identity** | Identifies emitting app, account, host, region, namespace, and instance. | Do not equate ephemeral hostnames with durable asset identities. |
| **action, outcome, category** | Classifies the operation and execution result. | Use consistent value sets for correlation and rules. |
| **actor/subject** | Who performed the action and which object was acted upon. | Distinguish users, workload identities, service accounts, and system actions. |
| **correlation_id / trace_id** | Links events belonging to a request or workflow. | Do not use IDs as authentication data or embed secrets. |
| **schema_version** | Identifies the log structure parsers must read. | Enables pipeline updates without breaking historical queries. |
| **sensitivity/retention class** | Governs storage destination, permissions, and retention duration. | Do not rely solely on labels self-declared by untrusted sources. |

**Security events must describe outcomes and reasons sufficiently for investigation**, such as authorization denials, new permission grants, or disabling logging. Do not record passwords, access tokens, private keys, session cookies, connection strings containing secrets, or full sensitive payloads.

### Time Accuracy and Correlation

Host clocks, containers, user devices, SaaS API logs, and cloud systems can experience different latencies. Synchronize time via trusted sources per policy, retain both **event_time** and **ingest_time**, measure allowable skew, and record timezones clearly. When correlating, account for skew and latency instead of asserting strict chronological order from two closely spaced timestamps.

For identity and API events, propagate correlation IDs along call paths, but do not trust client-provided values unverified. Generate new IDs at ingress and pass them internally for tracing; never use correlation IDs as security mechanisms.

## 5. Collection and Transport Options

Different sources and operational constraints require suitable collection methods:

| Method | Best Suited For | Points to Verify |
|---|---|---|
| **Host agent** | OS files/journals, VM-hosted apps. | Agent permissions, service health, read offsets, offline buffering, log rotation. |
| **Node DaemonSet/collector** | Container and node logs in Kubernetes. | Node pool scope, namespaces, node replacement, accurate workload metadata tagging. |
| **Sidecar/SDK or stdout** | Applications or workloads with custom structured logs. | Performance impact, queue-full behavior, format, sampling, and duplicate risk. |
| **Syslog / appliance protocols** | Network appliances, firewalls, some servers. | Authentication, packet loss/delivery guarantees, TLS if supported, clocks, and formats. |
| **Cloud-native audit stream/export** | Control plane, PaaS, platform logs. | Enablement status, region/account scope, export permissions, lag, quotas, and source retention. |
| **SaaS API polling/webhooks** | Third-party application audits. | Cursors/checkpoints, rate limits, pagination, retries, duplicates, webhook signing/verification. |

No single method is universally best. UDP syslog can lose packets and provides no delivery acknowledgement; TCP/TLS improves hop-by-hop reliability yet still **does not guarantee end-to-end persistence in the storage layer**. API polling must handle pagination, rate limits, and delayed event appearance; webhooks must verify sender authenticity and provider retry behavior.

### Designing for Failures and Outages

Explicitly define reliability requirements:

- **Source or collector buffering:** during disconnects, hold logs within resource bounds; monitor capacity, queued counts, and overflow risk.
- **Bounded retries with backoff:** avoid overwhelming sources or targets during transient failures.
- **Durable queues:** decouple log generation rates from processing rates; consider backlogs, replay capability, and protecting the queue itself.
- **Dead-letter/quarantine:** retain unparseable or unprocessable events per policy rather than silently discarding; restrict access since malformed records may contain sensitive data.
- **Idempotency/deduplication:** retransmission can produce duplicates; prefer stable event IDs while checking for collisions or ID duplication risks.
- **Backpressure and throughput limits:** record drops, sampling, or congestion; prioritize audit events differently from routine operational logs.
- **Redundant/independent destinations:** based on risk and preservation needs; test failover conditions and cross-region replication.

**At-least-once delivery** accepts possible duplicate records; **at-most-once** risks losing records; **end-to-end exactly-once** guarantees require scrutinizing every component rather than assuming vendor marketing claims. For critical audit logs, criteria must specify concrete latency, scope, and acceptable loss rates, backed by verification evidence.

### Securing Transport Channels

Log transport paths require source/destination identity authentication and encryption where needed (e.g., TLS, mutual TLS, private endpoints, or service-protected connections), certificate/secret management, least privilege, and restricted ingestion endpoints. Avoid granting collectors or API tokens broader read/modify permissions than necessary. Log credential rotations, authentication failures, and collector downtime.

## 6. Normalization, Enrichment, Filtering, and Data Protection

A pipeline typically executes **validation → parsing → normalization → enrichment → routing → storage**. Each step adds analytical value while introducing risks of distorting or losing original evidence.

### Normalization Must Preserve Event Meaning

For example, the same failed login outcome may be called “denied”, “failure”, or an internal numeric code across three sources. A normalized schema can map these into a common `outcome` field, but should preserve **source event codes**, parser versions, and necessary raw data within policy limits. If parsers change field interpretations, enforce tests and traceability.

For invalid events: do not automatically discard every unparseable record. Classify formatting errors, retain appropriate records in quarantine, notify source owners, and measure parsing failure rates.

### Log Injection and Untrusted Data Sources

Fields drawn from user requests (headers, URLs, filenames, parameters, usernames) may contain newlines or crafted strings meant to forge additional log entries. Applications should emit structured logs, encode/escape control characters, enforce length bounds, and never concatenate raw input into fragile log formats. Search UIs must encode displayed data and avoid treating event contents as trusted commands or query expressions.

### Filtering Sensitive Data at the Right Stage

Prefer **never emitting secrets into logs at the source**. Collector or pipeline filtering/redaction then serves as defense in depth. Masking only at dashboard display time leaves sensitive data exposed in queues, raw logs, and storage. Test filtering with safe synthetic secrets across error logs, stack traces, URL queries, headers, and free-text messages.

Fields like IP addresses, user IDs, email addresses, or database queries may aid investigations but require restricted access, defined retention, and purpose controls per policy. Data protection regulations vary by jurisdiction; never apply a single retention period blindly across all countries, industries, or log types.

## 7. Security, Integrity, and Storage Lifecycle

Log stores often contain sensitive infrastructure and user information and serve as investigative evidence. Consequently, the log storage system must be protected as a critical asset.

| Requirement | Common Controls | Evidence to Confirm |
|---|---|---|
| **Confidentiality** | Encryption in transit and at rest, role-restricted query/export, tenant isolation. | Encryption/key policy configs, effective access permissions, query and export audits. |
| **Integrity / tamper resistance** | Separate write and delete rights, append-only or WORM storage if appropriate, checksums/hash chains per need. | Retention lock status, admin permissions, policy-change records, authorized tamper/delete tests. |
| **Availability** | Buffers, queues, right-sized storage, quota monitoring, backup/recovery plans. | Post-incident query checks, replica/backup health, and restore drills. |
| **Retention** | Keep/delete schedules by log type, audit needs, and data classification. | Retention policies, lifecycles, expired-data checks, legal-hold procedures. |
| **Access accountability** | Distinct roles for operators, analysts, auditors; access approvals; audit all sensitive actions. | IAM mappings, access reviews, query/delete/export logs, approval tickets. |
| **Provenance** | Source identity, collection timestamp, collector/parser versions, and path. | Source IDs, pipeline metadata, versions, evidence chains, or audit trails. |

### Tamper Resistance Is Not Absolute Immutability

Enabling **immutable/WORM retention** reduces log modification/deletion risks within a timeframe, yet protection depends on configuration and administrative privileges. An account authorized to alter retention lock policies, delete encryption keys, or disrupt log ingestion can still blind observability even if stored objects are hard to delete.

Consider separating **workload administration** from **log storage administration**, alerting when auditing is disabled or retention changed, and preserving evidence in independently controlled locations. Do not claim “impossible to tamper” without thoroughly assessing the threat model and effective permissions.

### Retention, Legal Hold, and Data Deletion

Organizations must set appropriate retention periods by purpose: short-term hot search, long-term archival, or investigative preservation. Storage can be tiered by log class and investigative value. When applying legal holds or retention locks, ensure granting and release mechanisms align with legal obligations. Organizations must be able to prove data is retained for the full required term and deleted upon expiration per policy unless valid grounds mandate continued retention.

Design should also factor **ingest costs**, bandwidth, indexing, queries, storage, replicas, and exports. Abruptly truncating logs over cost overruns destroys evidence; sampling and filtering policies must be governed and tested according to event criticality.

## 8. From Centralized Logs to Detection and Response

Centralized logging feeds monitoring, but does not automatically create incident handling workflows. For each risk scenario, define events, detection logic, thresholds, recipients, and response procedures.

| Detection Objective | Required Sources and Signals | Verification Conditions |
|---|---|---|
| Privileged account abuse | IdP/SSO, IAM, cloud audit: anomalous logins, role changes, MFA removal. | Emit valid test events, confirm detection rule fires and alerts reach owner. |
| Logging disabled | Control-plane audit, collector/agent configs, storage policy edits. | Verify alerts fire when a source loses heartbeats or configs change. |
| Anomalous sensitive data access | App/data access audits, IAM, DB audits as needed. | Verify linkage across actor–resource–action–outcome without unauthorized real data access. |
| Dev-to-prod lateral movement | Identity federation, network, API audits, workload logs. | Verify correlation IDs, principals, and cross-environment connection flows. |
| Admin activity outside change windows | System audits, change tickets, deployment records. | Correlate timestamps/owners and distinguish legitimate maintenance. |

Workflows must test the full chain **ingestion → analysis → alert → assignment → response → ticket closure**. Events present in storage without firing rules represent a detection control gap; alerts generated without human response also fail assurance objectives.

### Correlation Requires Trustworthy Data

For example, IdP logins can be joined with API calls by principal and timeframe; application logs with trace IDs and host IDs; or permission changes immediately preceding unusual data queries. Joins are affected by clock skew, missing identifiers, shared service accounts, and delayed arrivals. Where evidence is incomplete, state **confidence levels and correlation limits** rather than treating every join as absolute proof of attribution.

## 9. Assurance Controls: Translating Requirements into Evidence-Backed Checks

To evaluate a centralized logging program, build a **control register** linking in-scope sources to objectives and owners. Example:

| Control ID | Objective | Testable Criteria | Evidence |
|---|---|---|---|
| LOG-COV-01 | Logs exist from every critical in-scope source. | Each required (source, event class) pair has collection configured and verified events in period. | Inventory, config exports, authorized test events or real logs, coverage report. |
| LOG-TRN-01 | Protected log transport capable of detecting loss. | Primary connections authenticated/encrypted as required; queues, retries, drops, and lag monitored. | Agent/transport configs, queue status, controlled outage tests. |
| LOG-INT-01 | Restrict unauthorized evidence modification/deletion. | Write, read, admin, and delete rights separated per policy; changes audited. | Effective IAM policies, lock/retention configs, permission tests, change logs. |
| LOG-DAT-01 | Minimize secrets and personal data leakage in logs. | Event schemas and redaction control sensitive fields per policy. | Synthetic log tests, raw pipeline and storage inspections, data access reviews. |
| LOG-RET-01 | Retain and retrieve logs for required durations. | Mandatory logs remain queryable past minimum retention and purge on expiration per policy. | Lifecycle configs, periodic query samples, retrieval/deletion test logs. |
| LOG-MON-01 | Detect pipeline failures and lost sources. | Silent sources or ingest lag breaches alert owners. | Heartbeat/freshness dashboards, synthetic tests, alerts/tickets. |
| LOG-DET-01 | Critical security scenarios are detectable and actionable. | Use cases tested end-to-end from source event to ticket/response. | Rule versions, test events, alerts, ACKs/tickets, and drill records. |

Sample criteria are directional; exact durations, event catalogs, and mandatory log types must be approved by the organization based on risk. Control IDs are illustrative, not codes from a formal framework.

### Defining Control Outcomes

| Status | When Used |
|---|---|
| **PASS** | Sufficiently fresh, in-scope evidence proves applicable criteria are met. |
| **FAIL** | Evidence of configuration or runtime behavior fails requirements: missing sources, dropped logs, wrong permissions, or broken alerts. |
| **INCONCLUSIVE** | Insufficient data or scope, test failure, or inability to determine effective policy or latency. |
| **NOT_APPLICABLE** | Control or event type genuinely does not apply, with documented justification. |

An **approved exception** does not turn a technical failure into a PASS. When a log source cannot be exported due to API limits, document the observability gap, compensating controls, risk acceptor, and review date.

## 10. End-to-End Verification Procedure

This is the most crucial step to move logging from “looks right” to evidence-based assurance.

### Step 1 — Finalize Scope and Event Map

Identify accounts, clusters, applications, tenants, sources, and mandatory event types. Flag CSP-managed sources and access boundaries. Select one or more representative test events per collection route; never test with real sensitive data.

### Step 2 — Inspect Configuration Layer by Layer

Verify source logging is enabled, agents run, source read permissions suffice, connectors hold required API rights, routing targets the right destination, queues have headroom, parsers match versions, and retention applies. Verify new log sources or autoscaling clusters join the pipeline automatically.

### Step 3 — Generate Controlled Test Events

For example, use a test identity in an authorized environment to trigger **an intentional failed login** or a non-sensitive test application action. Record the test actor, timestamp, event ID/correlation ID, and source point. Never launch real attacks, use real personal data, or disrupt systems.

### Step 4 — Trace the Event Across Hops

Verify the event appears in source logs, is read by the collector, enters the queue, survives the parser, reaches destination storage, is queryable by ID, and displays all required fields. Record `event_time`, `ingest_time`, latency, missing/wrong fields, duplicates, and silent sources.

If the event is missing, do not assume the source failed to emit it. Investigate hop by hop and document the first stage lacking evidence.

### Step 5 — Verify Detection and Response

For an approved use case, trigger a safe test event and confirm the rule ingests data, fires an alert, routes to the right channel, and receives an ACK or creates a ticket per procedure. Record actual timings and outcomes rather than saving only dashboard screenshots.

### Step 6 — Test Failure Scenarios

In a test environment or approved window, simulate disconnects or parse errors; observe buffers/retries, backlog alerts, drops, dead-letter queues, and recovery. Never intentionally disable production logging or delete active investigative logs without authority and safety plans.

### Step 7 — Reconcile and Close Findings

Compare results against criteria: coverage, max latency, retention, access rights, detection capability. Open findings for FAIL or INCONCLUSIVE; assign owners, fixes, deadlines, and retests. Store all evidence with control ID, baseline version, and check timestamp.

~~~mermaid
flowchart TD
    A["Controls, log sources, and pass criteria"] --> B["Verify configurations and permissions"]
    B --> C["Generate authorized test event"]
    C --> D["Trace source, collector, queue, parser, storage"]
    D --> E{"Sufficient evidence?"}
    E -->|No| F["INCONCLUSIVE: gather missing evidence"]
    E -->|Yes| G{"Meets criteria?"}
    G -->|Yes| H["PASS and retain evidence"]
    G -->|No| I["FAIL, finding, and owner"]
    I --> J["Remediate and retest"]
    F --> B
    J --> C
~~~

## 11. What Does a Complete Logging Evidence Record Look Like?

The YAML sample below illustrates control register content only; it is not ready-to-run configuration for a specific system.

~~~yaml
control_id: LOG-COV-01
control_name: "Centralized security audit log coverage"
baseline_version: "2026.11"
scope:
  environment: "production"
  account: "orders-prod-example"
  source: "identity-provider"
  event_type: "authentication_failure"
  region: "region-a"

responsibility:
  accountable: "Orders Service Owner"
  source_owner: "Identity Platform Team"
  pipeline_owner: "Observability Team"
  assurance_reviewer: "Security Assurance Team"

acceptance_criteria:
  event_generated_at_source: true
  event_reaches_central_store: true
  required_fields:
    - event_time
    - source.service
    - event.action
    - event.outcome
    - actor.id
  max_ingestion_lag_seconds: 120
  alert_route_verified: true

test:
  id: "LOG-TEST-EXAMPLE-005"
  executed_at_utc: "2026-11-28T03:15:20Z"
  synthetic_event_id: "test-auth-005"
  source_event_found: true
  collector_observed: true
  storage_query_found: true
  measured_ingestion_lag_seconds: 18
  alert_received: false

result: "FAIL"
finding:
  id: "LOG-FINDING-005"
  description: "Event reached log store but did not reach alert channel per use case"
  owner: "Security Monitoring Team"
  next_action: "Inspect rule, alert routing, and re-run test"
  evidence_reference: "evidence/log-review/LOG-TEST-EXAMPLE-005"
~~~

The 120-second limit, 18-second measurement, and IDs are **hypothetical** placeholders. For this control, ingestion passed while alert delivery failed; the overall result is **FAIL** because detection/routing criteria are within scope. With multiple separate controls, ingest can be marked PASS and alerting FAIL to pinpoint owners, but never roll them into an overall PASS while the end goal fails.

### What Should Evidence Records Preserve?

Minimum fields: control ID, asset/source ID, accountable person/team, UTC timestamp, event type, collection method, rule/parser version, source-to-destination outcomes, pipeline traces, verification queries, alert/ticket proof, exceptions, and retest outcomes.

When sharing evidence outside operations, export a sanitized subset with sensitive data stripped, hosted in an access-controlled repository. For integrity verification, record hashes and audit trails for evidence artifacts; hashes alone do not prove the source generated all events if the pipeline dropped items upstream.

## 12. Measuring Centralized Logging Quality

Useful metrics require defined scope, measurement intervals, and organizationally approved thresholds.

| Metric | Interpretation | Easily Overlooked Risks |
|---|---|---|
| **Source coverage** | Mandatory sources configured and verified / total mandatory sources in inventory. | Sources losing API permissions, new accounts, ephemeral nodes not yet exporting. |
| **Event-class coverage** | (Source, mandatory event type) pairs tested successfully / total applicable pairs. | A source sends generic logs while omitting critical audit events. |
| **Ingestion lag** | Difference between `ingest_time` and `event_time` within measurement scope. | Clock skew, slow webhook/API exports, queue backlogs. |
| **Pipeline error/drop rate** | Ratio of ingestion, parse, forwarding errors, or dropped records per telemetry. | Fails to count records that never reached the collector. |
| **Source freshness** | Time since last event or heartbeat. | Low-activity sources may be legitimately quiet; requires heartbeats or tests. |
| **Query/retention availability** | Ability to query expected data throughout mandatory retention. | Data sits in archive yet fails required restore drills. |
| **Detection-to-alert latency** | Time from event to actionable alert. | Alert exists but hasn't reached the accountable responder. |
| **Alert delivery and response** | Rate of test alerts reaching destinations and receiving ACK/handling per process. | Automated delivery does not prove humans saw and responded. |

Example: an inventory lists 50 mandatory (source, event type) pairs. 44 pairs passed testing in the period, 3 are untested, 2 lack read permissions, and 1 failed. **Verified coverage = 44/50 = 88%**. Measuring only the 44 passing pairs and reporting “100% pipeline healthy” ignores the 6 unresolved pairs.

View these metrics **together**: falling event counts could stem from lower real traffic or a silent source; falling alerts could reflect stronger security or disabled rules. “No errors reported” does not prove mandatory events are still collected.

## 13. Common Mistakes and Fixes

| Mistake | Assurance Consequence | Correction |
|---|---|---|
| Enabling logs without end-to-end verification. | Unknown whether events arrive or parse accurately. | Run synthetic end-to-end tests and record per-hop evidence. |
| Relying solely on “agent healthy” dashboards. | Agents can run while lacking read rights or reading silent sources. | Check event-class coverage, heartbeats, and actual source logs. |
| Using total volume metrics to claim zero log loss. | Critical audit types can drop silently while overall volume stays high. | Track coverage by source/event type and pipeline drop metrics. |
| Storing logs only inside workloads/containers. | Logs vanish when pods, VMs, or disks are deleted/replaced. | Forward to appropriate stores; check buffers and retention. |
| Disabling audits to cut costs without risk analysis. | Creates investigative blind spots or control failures. | Approve goal-based filtering/sampling policies and measure impact first. |
| Writing tokens, passwords, or full requests to logs. | Central store becomes a sensitive data leakage target. | Fix at source, redact in pipeline, enforce access control and retention. |
| Granting workload admins full delete access on central logs. | Privileged actors can erase or disable evidence. | Separate duties, restrict permissions, audit admin actions, and protect stores. |
| Failing to distinguish `event_time` and `ingest_time`. | Misorders timelines or misreports latency. | Retain both fields, sync clocks, and measure skew. |
| Dropping parser-failed events. | Anomalous events or schema shifts disappear silently. | Quarantine, alert on parsing failures, and remediate with source owners. |
| Assuming SIEM presence equals incident response. | Alerts go undelivered, untriaged, or unactioned. | Test full detection, routing, ACK, and ticketing workflows. |
| Applying one retention period to all log types. | Retains sensitive data too long or deletes required evidence early. | Classify by purpose and regulations; verify lifecycles. |
| Testing only a single account or region. | Misses new environments, SaaS feeds, or third-party sources. | Reconcile inventories and check completeness before computing pass rates. |

## 14. Practical Scenario: Logs Exist at Source Yet Missing in SIEM

An e-commerce firm runs its sales system on Kubernetes. Admin logins go through an IdP, APIs run across multiple pods, and orders reside in a managed database. The security team uses a SIEM to detect unusual permission changes and sensitive data access.

During a drill, the team triggers an authorized test event: **changing permission groups on a test account**. The event appears in the IdP audit log, yet fails to show up in the SIEM within the policy's maximum latency. Dashboards show the collector connected; the intermediate queue is nearly full; recent IdP records failed parsing after a schema change. Operations insists “centralized logging is running” because the log server is up.

### Questions

1. Is there sufficient evidence to mark the permission-change detection control as PASS?
2. Which hops must be inspected to pinpoint the root cause?
3. What evidence must be preserved for evaluation and retesting?
4. How should the design change so similar failures are caught early?

### Resolution Approach

**Step 1 — Evidence-based conclusion:** The event was confirmed at the IdP but failed to reach the SIEM per criteria. The related control **fails** at evaluation time; if per-hop observability limits remain unclear, document what needs investigation. A “collector connected” dashboard does not prove event delivery.

**Step 2 — Trace hops:** Inspect the IdP source, connector permissions/cursors, polling timestamps, queue ingress, capacity/backlog, retry/drop logs, parser version, quarantine items, and storage destination. Correlate event IDs and `event_time` end-to-end; record `ingest_time` per hop if available.

**Step 3 — Verify integrity and permissions:** Inspect connector and operator permissions, configuration change history, access to parse-error records, and whether sensitive data entered dead-letter queues. Do not delete failed records before determining evidence preservation needs.

**Step 4 — Remediate:** Fix schema mappings with tests, configure backlog/parser-error alerts, evaluate retry/replay for queued records (if supported and authorized), monitor quotas, and add canary events for critical audit classes.

**Step 5 — Retest:** Emit a new authorized test event, confirm presence from IdP to storage/SIEM, verify latency below threshold, check `actor`/`action`/`outcome` accuracy, and confirm alert/ticket creation. If old data is replayed, separate historical recovery results from steady-state post-fix validation.

**Step 6 — Report:** Record asset/source ID, control ID, timestamp, scope, sanitized test record, before/after configs, ticket, owner, and retest timestamp. Final status moves to PASS only once evidence satisfies all approved criteria.

## 15. Practical Checklist for Security Assurance

Before marking a centralized logging system as satisfactory, confirm:

1. **Scope:** Is there an inventory of log sources, accounts, regions, tenants, clusters, and mandatory event types, plus uncovered gaps?
2. **Accountability:** Are owners clearly assigned for enabling source logs, operating collectors/queues, administering stores, and responding to alerts?
3. **Event quality:** Are `event_time`, source, actor, action, outcome, correlation IDs where needed, schema versions, and clock-skew handling present?
4. **Transport:** Are authentication/encryption, buffering/retries, backlog/drop monitoring, quarantine, and recovery plans appropriate?
5. **Permissions and security:** Are secrets prevented from being logged, read/delete/export rights restricted, admin actions audited, and evidence protected?
6. **Retention:** Are retention periods, retrievability, tiering, deletion, and legal holds (if applicable) defined and verified?
7. **End-to-end tests:** Have safe synthetic events been emitted, traced hop-by-hop, queried at destination, and measured for real latency?
8. **Detection and response:** Do rules consume the right data, route alerts to owners, and produce triage/ACK/ticket evidence?
9. **Conclusions:** Are PASS, FAIL, INCONCLUSIVE, and NOT_APPLICABLE used consistently with evidence, owners, risk exceptions, and retests?
10. **Continuity:** Are checks triggered when adding new sources, changing schemas, altering API permissions, adjusting retention, upgrading pipelines, or losing heartbeats?

**Centralized logging delivers security assurance value only when an organization proves critical logs are generated, reach storage/query layers, preserve accurate content and retention, are properly protected, and drive real-world detection, investigation, and remediation.**
