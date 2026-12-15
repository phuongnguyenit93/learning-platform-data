# Logging failure: identifying and handling unreliable logging systems

**Logging failure** is a condition where a system fails to generate, transmit, store, or protect logs as required. Errors can prevent security events from being recorded, cause logs to be lost or misordered, truncate data, stall collectors, deny write permissions, fill disks, overload pipelines, or allow logs to be altered/deleted undetected.

Logging failures degrade the ability to detect, investigate, and prove an action occurred. When an account is compromised, if the system fails to log actor, resource, action, decision, and timestamp, responders may not determine the scope of access. If audit logs are deleted or a pipeline fails silently, attackers can remain active without leaving usable evidence.

Logging can also introduce new attack surfaces. Logs may contain tokens, personal data, business data, internal paths, or stack traces; logging systems can be exploited for injection, storage exhaustion, unauthorized access, or service disruption. Therefore, logging must be designed as a control with requirements for availability, integrity, confidentiality, retention, monitoring, and failure handling.

The goal is not to log everything. The goal is to ensure critical events are recorded accurately, delivered to controlled storage, retrievable when needed, and that the system detects when the pipeline becomes unreliable.

## Where does logging sit in architecture?

Logs are commonly generated at browsers, API gateways, application services, workers, databases, cloud control planes, identity providers, network devices, and third-party integrations. Agents or collectors then forward logs to processing pipelines for normalization, filtering, storage, and ingestion into SIEM/alerting.

~~~mermaid
flowchart LR
    APP[Application / service] --> SRC[Local logger / audit emitter]
    DB[Database / control plane] --> SRC
    IDP[Identity provider] --> COL[Collector / agent]
    SRC --> COL
    COL --> PIPE[Log pipeline]
    PIPE --> NORM[Parse / redact / enrich]
    NORM --> STORE[(Protected log store)]
    STORE --> SIEM[SIEM / detection]
    SIEM --> ALERT[Alert / incident workflow]
    COL -.-> HEALTH[Pipeline health / drop metrics]
    PIPE -.-> HEALTH
    STORE -.-> HEALTH
    HEALTH --> ALERT
~~~

This diagram shows a general path. Some platforms send audit events directly to storage services; others write to a local spool before forwarding. Identify where logs can be dropped, who has permissions to edit/delete, and where pipeline failures are detected.

## Types of logs to distinguish

| Type | Purpose | Example |
|---|---|---|
| Application log | Track application operations and errors | Request failed, validation error |
| Security event | Detect security-relevant behaviors or states | Login failure, policy deny, privilege change |
| Audit log | Record actions with audit significance | Who read/deleted/exported which resource |
| Infrastructure log | Track infrastructure and control planes | IAM update, firewall change, instance event |
| Network telemetry | Record connections and network flows | DNS, proxy, firewall, flow log |
| Database audit | Track data access and modification | Principal, statement, transaction |
| Diagnostic/trace | Support debugging and distributed tracing | Trace/span, stack trace, profiling |

These types may share pipelines, yet should not share identical policies for retention, access, detail, and failure behavior. Critical audit logs may need stronger durability and integrity than debug logs. Traces may be sampled; mandatory audit events must not be arbitrarily sampled.

## How do logging failures happen?

### Failure to generate logs

- Logger uninitialized or misconfigured.
- Exceptions swallowed without generating events.
- Sensitive code paths omit audit emitter calls.
- Logging levels or filters drop critical events.
- Structured fields fail serialization.
- Async tasks exit before events flush.

### Failure to transmit logs

- Agents/collectors crash or lose heartbeats.
- Network, DNS, proxy, or TLS errors.
- Collector credentials expire or are revoked.
- Queues, buffers, or brokers fill up.
- Pipelines hit rate limits or backpressure.
- Schema mismatches cause events to be dropped.

### Failure to store logs

- Disks/object stores exhaust space or quotas.
- Retention/lifecycle policies delete logs prematurely.
- IAM or ACLs deny write permissions.
- Partitions/indexes fail.
- KMS/key services are unavailable.
- Storage replication or immutable retention fails to function.

### Inaccurate, incomplete, or untrustworthy logs

- Clock skew distorts timelines.
- Events are duplicated, reordered, or lack correlation IDs.
- Undeclared sampling or dropping.
- Log injection breaks structure or forges events.
- Attackers or operators modify/delete logs.
- Over-redaction strips needed actor/resource/action fields.
- Parsers alter schemas without versioning.
- Logs record unnecessary sensitive data.

## Why is logging failure a security issue?

### Loss of detection capability

If login failures, privilege changes, exports, access denials, or egress events are not logged, detection rules lack data to alert on. Systems may continue running while visibility degrades.

### Loss of investigation capability

Missing actors, resources, timestamps, correlations, or results prevent responders from reconstructing event timelines. Not knowing when logs were missing also undermines confidence in conclusions.

### Concealing unauthorized activity

Attackers may deliberately flood logs, stop agents, alter logging configurations, delete events, or generate high volumes of noise to bury critical events.

### Secondary data leakage

Logs containing access tokens, session cookies, passwords, private keys, request bodies, or personal information can become secondary leak sources. Log stores are often accessible to more teams than operational databases.

### Availability degradation

If an application blocks every request when a collector disconnects, a logging error can cause an outage. If an application ignores all errors, critical audits can vanish. Failure policies must differentiate event types and risk levels.

## Which events must be logged reliably?

Determine events based on investigation goals and business requirements:

- Authentication success/failure, MFA, and session lifecycle.
- Authorization allow/deny for sensitive actions.
- Privilege, role, group, and trust policy changes.
- Create/read/update/delete/export of critical data.
- Secret/key access, rotation, revocation, and policy changes.
- Admin actions, break-glass access, and approvals.
- Network egress or sensitive destinations.
- CI/CD workflows, artifact publishing, and deployments.
- Logging configuration, collector health, and retention changes.
- Backups, restores, deletions, and data sharing.

Not every read request for a public page requires durable auditing. Define critical events based on data classification, actions, threat models, regulations, and investigation needs.

## Designing sufficient security events

An event must convey who did what, on which resource, when, in what context, and with what outcome.

| Field | Purpose |
|---|---|
| Event ID | Unique identifier supporting deduplication |
| Event type | Event category and schema version |
| Event time | Time recorded by the emitting source |
| Ingestion time | Time the pipeline received the event |
| Actor | Verified user/service principal |
| Action | Operation performed |
| Resource | Resource reference and tenant scope |
| Decision/result | Allow, deny, success, failure, or partial |
| Reason code | Safe reason code for investigation |
| Source | Service, host, workload, and environment |
| Request/correlation ID | Link requests and downstream activity |
| Policy version | Policy/role version at decision time |
| Change reference | Ticket, approval, or deployment reference |
| Integrity metadata | Sequence, signature, or storage reference when needed |

Never log secrets, passwords, access tokens, session cookies, private keys, or full payloads just for extra context. Use references, pseudonymization, or redacted fields. Event schemas must be versioned so consumers detect changes.

### Sample event

~~~json
{
  "event_id": "evt-8f3c21",
  "event_type": "authorization.decision",
  "schema_version": "2",
  "event_time": "2026-11-28T14:30:00.120Z",
  "ingestion_time": "2026-11-28T14:30:00.480Z",
  "actor_ref": "service-ref-42",
  "action": "document.export",
  "resource_ref": "document-set-ref-19",
  "tenant_ref": "tenant-ref-07",
  "decision": "deny",
  "reason_code": "SCOPE_MISMATCH",
  "source_service": "document-api",
  "environment": "production",
  "request_id": "req-71a2",
  "correlation_id": "job-9914",
  "policy_version": "document-export-v4"
}
~~~

This is illustrative metadata. References must be protected so identities or tenants cannot be inferred outside authorized scope. Event time and ingestion time are stored separately to analyze latency and clock skew.

## Log integrity and authenticity

Logs can be altered by attackers compromising a host or by operators with overly broad administrative privileges. Protect emitters, pipelines, and storage.

Measures:

- Separate permissions for log generation, pipeline administration, log reading, and deletion/retention.
- Use append-only or immutable storage for critical audits.
- Forward logs off workloads so attackers cannot easily erase centralized copies.
- Protect collector identities and transport using appropriate TLS/mTLS.
- Audit changes to logging configurations and retention.
- Use sequence numbers, checksums, signatures, or signed manifests when tamper detection is required.
- Protect log-signing keys in KMS/HSM or a dedicated service.
- Restrict who can stop agents, change destinations, or shorten retention.
- Test restoring and querying stored logs.

A standalone checksum does not verify the emitter if an attacker can modify both logs and checksums. Trust anchors, signatures, or immutable storage are needed.

## Failure policy: fail-open or fail-closed?

When the log pipeline fails, applications must decide whether to proceed with operations. No single choice fits every event.

### Controlled fail-open

The application continues processing business operations when logs cannot be shipped immediately, while buffering events in durable buffers/spools and raising alerts. Suitable for operational telemetry or events that can be backfilled within a bounded window.

Conditions:

- Bounded, protected buffers/spools exist.
- Retry/backoff and drop-count tracking exist.
- Collector/pipeline failure alerts exist.
- Quotas and backpressure prevent resource exhaustion.
- Processes exist to reconcile events once pipelines recover.

### Selective fail-closed

Some sensitive actions must stop if mandatory audit records cannot be generated. For example, granting admin rights, modifying trust policies, or exporting sensitive data may require durable audit/approval records before committing.

Conditions:

- Explicitly define which events/actions require mandatory auditing.
- Do not halt the entire application over unrelated logging errors.
- Maintain controlled, separately recorded break-glass procedures.
- Have notifications, owners, and recovery workflows.
- Avoid deadlocks where audit sinks depend on the failing service itself.

### Suggested decision matrix

| Event/action type | When log sink fails | Handling approach |
|---|---|---|
| Debug/diagnostic | Usually fail-open | Controlled drop or short-term buffer |
| Operational metrics | Fail-open with alert | Buffer, aggregate, and track loss |
| Login/security telemetry | Do not silently ignore | Durable buffer, alert, and limits |
| Privilege/trust policy change | May fail-closed | Require durable audit or approval |
| Sensitive bulk data export | May fail-closed | Do not commit before mandatory audit is written |
| Routine business events | Per business requirements | Outbox/retry to prevent event loss |

Fail-closed does not mean waiting indefinitely. Timeouts, circuit breakers, bounded retries, and recovery workflows are required. Fail-open also does not mean ignoring failures; gaps must be recorded and alerts generated.

## Buffers, queues, and safe retries

If collectors are temporarily unavailable, applications can use local spools or transactional outboxes to retain events.

### Local spools

- Use bounded capacity and dedicated quotas.
- Encrypt temporarily stored data.
- Enforce tight file and directory permissions.
- Record sequence/event IDs to detect gaps.
- Retry with exponential backoff and jitter.
- Delete temporary copies after delivery confirmation per policy.
- Alert when spools near capacity or events age out.

### Transactional outbox

For business events tied to database changes, write events to an outbox within the same business transaction. Workers read the outbox and forward events to log/event pipelines. This prevents scenarios where a database commits yet audit events are lost due to process crashes.

Outboxes require:

- Idempotency and deduplication.
- Bounded retries and dead-letter handling.
- Monitoring of backlog and age.
- Segregated access permissions.
- Retention and cleanup after confirmation.
- Reconciliation when events fail schemas or destinations.

Do not use a single unbounded queue for all log types. Critical security audits may require dedicated storage, priority, and retention.

## Backpressure, log floods, and denial of service

Attackers may send requests generating excessive logs, overloading collectors, disks, queues, or SIEMs. Logging failures can be induced intentionally.

Controls:

- Rate limit by actor, tenant, endpoint, and event type.
- Cap request/body sizes and log field lengths.
- Aggregate or sample high-frequency events, but never sample mandatory audits.
- Deduplicate repetitive events.
- Protect parsers against oversized payloads or deeply nested structures.
- Apply quotas and priority to security/audit events.
- Bound queue backlogs and dead-letter volumes.
- Monitor log bytes, event rates, drop rates, and ingestion latency.
- Alert when log volumes spike or drop abnormally.

Do not let one tenant or endpoint exhaust the entire system's logging quota. Workload isolation or fair-use policies are required.

## Log injection and untrusted data

If applications log attacker-controlled strings directly, attackers can forge fake log lines, corrupt JSON structures, inject newlines, or confuse parsers.

Measures:

- Use structured logging and standard serializers.
- Encode/sanitize control characters per format.
- Limit field lengths and field counts.
- Never concatenate raw strings into log lines.
- Separate user input from system-generated fields.
- Never trust client-supplied timestamps, actors, or severities.
- Validate schemas at collectors.
- Keep raw evidence in secure storage if needed for investigation while producing normalized views.

Do not log full payloads for debugging convenience. If samples are needed, use synthetic data or approved redacted versions with limited retention.

## Confidentiality and access control for logs

Logs often hold more sensitive data than anticipated. Apply:

- Redaction of tokens, cookies, passwords, secrets, and keys.
- Pseudonymization of actor/customer references where appropriate.
- Field-level access control by user group.
- Separating security audits from debug logs.
- Encryption in transit and at rest.
- Retention per log type and legal requirements.
- Legal holds with owners and auditing.
- Controls over exports/downloads and external sharing.
- Deletion processes for copies and backups per policy.

Do not allow all developers to read full production audits just because they have access to application logs. Log access must match purpose and data classification.

## Timestamps, ordering, and correlation

Investigations require knowing when events occurred and which requests/jobs they relate to.

Principles:

- Use UTC or explicit timezones.
- Synchronize clocks via managed time sources.
- Store event time and ingestion time separately.
- Record trace/request/correlation/job/transaction IDs.
- Record attempt/retry numbers and sequences when needed.
- Never infer causality solely from ingestion time.
- Measure clock skew and collector lag.
- Preserve schema versions so parsers interpret events accurately.

An event arriving late did not necessarily occur late. Queue buffering, retries, and collector outages can separate ingestion time from event time.

## Monitoring logging pipeline health

Logging pipelines need independent telemetry to detect when they stop working.

Signals:

- Collector heartbeats and agent versions.
- Events produced count versus events received count.
- Queue backlog, oldest event age, and retry counts.
- Dropped/invalid event counts.
- Ingestion latency and storage write errors.
- Disk/spool utilization.
- KMS/key access failures.
- Schema rejections and parser errors.
- Log source coverage across services/environments.
- Audit gaps and sequence discontinuities.

If you rely solely on the pipeline's own logs to report pipeline failures, a dead pipeline cannot emit alerts. Use an independent health signal or monitoring path.

## Detecting logging failures and tampering

Alerts should cover:

- Security event sources suddenly going silent.
- Lost collector heartbeats.
- Audit event counts dropping sharply below baseline.
- Logging levels/configurations being modified.
- Agents stopped or uninstalled.
- Log retention shortened.
- Audit storage permissions or KMS policies modified.
- Queue backlogs growing unprocessed.
- Spools nearing full or drop counts rising.
- Gaps in sequences or event IDs.
- A principal changing logging settings right before performing sensitive actions.

A silent source might simply reflect an idle workload. Compare against request counts, deployments, service health, and expected event rates before concluding tampering.

## Example: audit logs lost when granting admin roles

An administrative application allows granting admin roles. When the audit collector disconnects, existing code still updates the role while log events fail to write and errors are ignored.

Risks:

- Unknown who granted the role and to whom.
- Missing policy version or approval reference.
- Cannot determine when admin privileges took effect.
- Attackers could exploit outages to perform hard-to-trace privilege escalation.

Remediation design:

1. Classify role grants as security-critical actions requiring durable auditing.
2. Check approvals and separation of duties before committing.
3. Record business changes and audit events via transactions/outboxes or equivalent durable mechanisms.
4. If mandatory auditing cannot be guaranteed, deny the action per fail-closed policy.
5. Maintain a separate break-glass path with approvers, expiration, and an independent audit sink.
6. Alert when collector/outbox backlogs grow or audit storage errors occur.
7. After recovery, reconcile pending events and verify role states.

### Required event fields

- Actor and target principal.
- Granted role/permissions.
- Scope/tenant/resource.
- Approval and purpose reference.
- Policy version and decision.
- Request/change ID and timestamp.
- Outcome and grant expiration.

Do not log credentials or tokens. For investigation, use identity references and access-controlled audit stores.

## Example: log flood dropping security events

A public endpoint logs full query strings and user input. An attacker sends high-frequency requests with large payloads. Log volume surges, queue backlogs grow, and collectors begin dropping events. Meanwhile, an alert about a privilege change fails to reach the SIEM.

Remediation:

- Stop logging raw queries/bodies.
- Limit field lengths and request sizes.
- Rate limit by actor/IP/tenant and endpoint.
- Prioritize security audit events in the pipeline.
- Separate queues or quotas for critical audits.
- Monitor produced/received/drop counts.
- Alert when event rates or backlogs deviate from baseline.
- Inspect audit gaps after pipeline recovery.

## Designing a logging failure inventory

| Field | Content |
|---|---|
| Log source ID | Service, host, database, or control plane |
| Event class | Application, security, audit, infrastructure, or trace |
| Required events | Mandatory events and priority levels |
| Producer | Logger, audit emitter, or platform source |
| Collector/pipeline | Agent, queue, parser, and destination |
| Delivery model | Synchronous, async, spool, or outbox |
| Failure policy | Fail-open, fail-closed, or conditional |
| Buffer/retry | Quota, TTL, backoff, and dead-letter |
| Integrity | Append-only, signature, sequence, and access control |
| Privacy | Redaction, pseudonymization, and classification |
| Retention | Hot, archive, legal hold, and deletion |
| Health signals | Heartbeat, lag, drop, queue, and storage metrics |
| Alert/owner | Detection rules and responsible team |
| Recovery | Reconcile, replay, restore, and evidence |
| Review | Last test, next review, and change triggers |

Do not store secrets or production payloads in the inventory. Reference schemas, collector configs, and evidence stores.

## Process for discovering and assessing logging failure

### 1. Identify critical events and log sources

List security events, audited actions, application logs, infrastructure logs, and telemetry. Assign data classification, owners, retention, and investigation requirements.

### 2. Trace the log path

Follow producers, local loggers, agents, queues, parsers, storage, SIEM, and alerts. Identify every point where events can be dropped, buffered, altered, or deleted.

### 3. Assess failure modes

Inspect logger initialization, permissions, disk/quotas, networks, TLS, credentials, queues, schemas, parsers, storage, KMS, and retention.

### 4. Assess integrity, privacy, and access

Check append-only/immutability, source identity, signing, redaction, access roles, exports, and deletion. Look for log injection and secret leakage.

### 5. Define fail-open/fail-closed

Classify events/actions by mandatory requirement. Define buffers, timeouts, retries, backpressure, circuit breakers, and break-glass paths.

### 6. Verify health monitoring

Compare produced vs. received events, heartbeats, lag, drop counts, queue backlogs, storage errors, and source silence. Use independent monitoring paths.

### 7. Scoped testing

In a sandbox, simulate collector down, disk full, queue full, expired credentials, invalid schemas, clock skew, log floods, and access denied. Verify sensitive actions adhere to failure policies.

### 8. Document and maintain

Record sources, event classes, failure modes, policies, owners, evidence, gaps, and remediation. Review whenever events, collectors, storage, services, or retention rules change.

## Post-remediation testing and verification

Testing must prove logging does not fail silently:

- Security-critical events are emitted with valid schemas.
- Events include actor, action, resource, result, and timestamp.
- Collector disconnects trigger health alerts.
- Critical events are buffered or actions denied per policy.
- Retries do not cause duplicate side effects or lose audits.
- Queue full/backpressure does not exhaust the entire application.
- Disk full and storage permission failures are detected.
- Invalid schemas are quarantined and alerted on.
- Log injection cannot forge fake events or break parsers.
- Tokens/secrets and sensitive payloads are redacted.
- Unauthorized log reads/exports/deletions are audited.
- Retention, immutable storage, and restores function properly.
- Event time and ingestion time are distinguished.
- Sequence gaps/drop counts are tracked.
- Recovery fully reconciles pending events.
- Break-glass paths have approvals, expirations, and separate audits.

Use synthetic data and sandbox environments. Never induce log floods, stop collectors, or fill production storage during tests. When testing fail-open/fail-closed, verify availability, audit integrity, and alerts together.

## Maintaining logging across the lifecycle

Re-review when:

- Adding services, event sources, collectors, or destinations.
- Changing schemas, parsers, sampling, or log levels.
- Modifying IAM, KMS, storage, retention, or legal holds.
- Changing queues, buffers, retries, or delivery models.
- Changing authentication, authorization, or audit policies.
- Modifying network/proxy or TLS configurations.
- Experiencing log gaps, incidents, tampering, or secret leakage.
- Investigation or compliance requirements change.
- Performing migrations, restores, or disaster recovery.

Useful metrics:

- Percentage of security-critical sources with heartbeats.
- Event produced-to-ingested ratio.
- Drop rate and schema rejection rate.
- Ingestion latency and oldest backlog age.
- Number of audit gaps or sequence discontinuities.
- Number of secret/PII redaction findings.
- Percentage of log sources with owners and retention policies.
- Time to detect collector failures.
- Time to reconcile events after outages.
- Failure-mode test pass rate.

Do not optimize costs by lowering log levels or deleting mandatory events. Optimize via solid event schemas, redaction, policy-based filtering, quotas, and appropriate retention.

## Common misconceptions

- **"Logging is best-effort so errors can be ignored."** Certain audit/security events are mandatory controls requiring failure policies.
- **"Fail-open is always safer to preserve availability."** Some sensitive actions require durable auditing prior to committing.
- **"Fail-closed for every log is safe."** This can turn a collector outage into a full-system outage.
- **"Local log files mean logs are safely stored."** Attackers compromising a host can edit/delete them; central forwarding and protection are required.
- **"No alerts means no events happened."** Collectors may be silent, sampling, or dropping events.
- **"Hashing logs is enough to prevent tampering."** Digests require trust anchors or immutable references.
- **"More detailed logs are always better."** Payload logging can leak secrets and personal data.
- **"Debug logs and audit logs are the same."** They carry distinct retention, access, and durability requirements.
- **"A successful HTTP request means the audit was written."** Delivery and storage acknowledgments must be verified.
- **"Sampling applies to all events."** Critical audits must not be arbitrarily sampled.
- **"One unbounded queue solves all errors."** Queues can still fill up and cause cascading failures.
- **"Collector health can be logged to the collector itself."** An independent monitoring path is needed.

## Self-check

1. What failure categories comprise logging failure?
2. Distinguish application logs, security events, and audit logs.
3. Why does logging failure impact detection and incident response?
4. When should a system fail-open versus fail-closed?
5. How do buffers, retries, outboxes, and dead-letter handling address failures?
6. How can log injection and secret leakage be prevented?
7. Which signals help detect silent collectors or dropped events?
8. Why separate event time and ingestion time?
9. How are log integrity and access control protected?
10. Which failure modes should be tested periodically?

## Conclusion

Logging failure can erase evidence, conceal unauthorized activity, or introduce additional leakage and denial-of-service risks. Systems must define critical events, design sufficient schemas, protect integrity/confidentiality, monitor health independently, and define fail-open/fail-closed policies by action type. Buffers, retries, outboxes, backpressure, redaction, and immutable storage sustain reliability during pipeline disruptions. Testing collector outages, full queues, schema errors, log floods, and access failures ensures logging errors are detected and handled in a controlled manner.
