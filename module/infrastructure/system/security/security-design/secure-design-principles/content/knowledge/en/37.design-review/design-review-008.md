# Reviewing Logging and Recovery: Evaluating Secure Event Recording and System Recovery Design

## 1. Why Must Logging and Recovery Be Reviewed Together?

A retail system is compromised via a stolen administrator account. The attacker alters access permissions, tampers with order amounts, and deletes change history in the database. Operations detects the incident from a traffic alert yet cannot tell who modified which records because logs record only generic error messages. When restoring from a snapshot, the team inadvertently reintroduces previously revoked admin rights and customer data that had already been deleted upon request into production.

The incident exposes two linked design gaps:

1. **Logging/auditing lacked trustworthy evidence** to assess blast radius and select a clean recovery point.
2. **Recovery failed to preserve security invariants** when bringing the service back online.

If a review merely checks whether the system "has logs" and "has backups," it easily misses both issues. A sound design must prove operators can **detect, explain, contain, recover, and verify that the system remains secure** when infrastructure, data, or accounts fail or are compromised.

In the **Secure Design Principles** module, **Reviewing logging and recovery** belongs to the **Design review** chapter. It focuses on applying **least privilege, secure defaults, defense in depth, failing securely, trust boundaries, and minimizing the attack surface** when evaluating architectures before implementation.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish operational logging, security logging, audit trails, traces, and forensic evidence.
2. Evaluate signal provenance, integrity, completeness, latency, and usability.
3. Review risks of data leakage across logs, collection pipelines, storage, and observability tools.
4. Define recovery objectives, dependencies, restoration ordering, and backup/restore viability.
5. Verify invariants covering permissions, tenants, deleted data, cryptographic keys, and transaction states post-restore.
6. Write checklists, acceptance evidence, stop conditions, and incident testing/drill plans.

## 2. Define Review Scope Instead of Asking Generically "Do We Have Logs?"

A **design review** evaluates a technical proposal using concrete questions, assumptions, risks, and acceptance criteria. Outputs should be **evidence-backed architectural decisions**, not merely ticked checkboxes.

### Minimum Scope

| Area | Subjects to examine | Core question |
| --- | --- | --- |
| Application logs | APIs, workers, batches, admin CLIs | Is context sufficient to spot failing or unauthorized actions? |
| Security events | Logins, permission grants, data access, policy changes | Can principal, action, outcome, and source be identified? |
| Audits | Config, permission, and critical business data changes | Is evidence tamper-resistant and trustworthy for investigation? |
| Telemetry | Metrics, traces, alerts, health checks | Are incidents detected before impact spreads? |
| Pipelines | Collectors, queues, processors, SIEM/storage | Can logs be dropped, altered, exposed, or delayed past response needs? |
| Backups | Snapshots, WAL/PITR, object versions, key backups | Can consistent data be restored to the needed point in time? |
| Recovery | Runbooks, DR sites, failovers, restore gates | Do services and security controls recover together? |
| Operations | IAM, on-call, approvals, drills | Who can access logs, trigger recovery, and alter permissions? |

Not every service needs identical logs or identical RTO/RPO targets. Start from **assets and risk scenarios**, then select appropriate signals and recovery methods.

### Pre-Review Inputs

- Architecture and data-flow diagrams, including networking, tenants, and external systems.
- Lists of critical assets, sensitive data, owners, and retention policies.
- Lists of sensitive actions: granting permissions, exports, payments, data deletion, rotating secrets, changing policies.
- Dependency graphs and authoritative sources: IdP, KMS, policy engine, databases, event stores, backups.
- Business objectives and consequences of late detection or delayed recovery.
- SLOs, RTOs, RPOs, tolerable disruption, and audit/investigation needs.
- Existing test evidence; where absent, explicitly mark **unproven**.

## 3. Distinguish Logging, Monitoring, Audits, and Forensic Evidence

| Concept | Primary purpose | Example |
| --- | --- | --- |
| **Application log** | Debug functional errors and execution flows | Invalid request, dependency timeout |
| **Security log** | Spot risk and privilege misuse | Invalid token signature, denied authorization, break-glass use |
| **Audit trail** | Trace actions and accountability | Who changed whose role, on which tenant, from what value to what |
| **Metrics** | Observe levels and trends | 5xx rate, authz denials, log pipeline lag |
| **Distributed trace** | Follow a task across services | Trace ID linking API, queue, and payment worker |
| **Forensic evidence** | Reconstruct incidents under preservation rules | Log copies with provenance, timestamps, integrity, chain of custody |
| **Backup** | Restore service capability and data to checkpoints | DB snapshots, incremental backups, WAL |

Logs helpful for debugging are rarely sufficient as audits. A string saying `"updated successfully"` does not tell who changed which role or whether the transaction committed. Conversely, high-trust audits do not replace metrics for spotting rising latency or a filling table.

**Key review question:** is a dangerous action recorded at its **actual enforcement/execution point**, or logged only at the UI/controller before data commits? Logging "permissions updated" right before a transaction rolls back yields false evidence.

## 4. Threat Model for Logging and Recovery

Never treat log/backup systems as neutral infrastructure. They contain sensitive data, secrets, structural details, and sometimes privileges to restore or alter production.

### Assets to Protect

1. **Integrity and provenance** of security events/audits.
2. **Confidentiality** of data inside logs, traces, and backups.
3. **Availability** of recording pipelines, alerts, and recovery infrastructure.
4. Ability to bind actions accurately to actors, service identities, tenants, and resources.
5. Encryption keys, passwords, backup tokens, and read/write/delete rights on logs and snapshots.
6. Deletion/retention journals, policy versions, and permission states at restore time.

### Threat Scenarios

| Scenario | Impact | Controls to review |
| --- | --- | --- |
| Compromised service deletes its own logs | Lost trail | Remote append-only pipeline, separated privileges |
| Input contains newlines or forged JSON | Log injection/forgery | Structured logging, encoding, schema validation |
| Debug log captures `Authorization` header | Token leakage, expanded incident | Field allowlists, masking, sensitive-data checks |
| Logging pipeline backs up | Dropped events or late detection | Durable buffering, backpressure, SLOs, and alerts |
| Operator alters backups | Restores tampered data | Immutability, separation of duties, integrity checks |
| Backups share account/cloud credentials | Attacker wipes both primary and backups | Independent backup privileges, accounts, or recovery domains |
| Old snapshot restored | Revoked rights/deleted data resurrects | Restore gating, deletion/authorization reconciliation |
| Log store centralizes PII | Large-scale data breach | Data minimization, encryption, access scoping, TTL |
| Clock skew misleads log analysis | Broken timelines, wrong root cause | UTC timestamps, time sync, sequence/trace IDs |
| Restorer IAM changes go unaudited | Recovery becomes privilege escalation | JIT, approvals, isolated audits, post-review |

**Observation:** fault sources can be attackers, operators, dependencies, or the design itself. A cloud-region-outage recovery plan does not cover scenarios where backups or the IdP are also compromised.

## 5. Map Data Flows from Events to Evidence and Decisions

A security event aids response only when accurately emitted, securely transported, reliably stored, and tied to a concrete action.

~~~mermaid
flowchart LR
    U["Actor / Service"] --> API["Application and policy enforcement point"]
    API --> DB[("Transaction data")]
    API --> O["Outbox / audit event"]
    O --> C["Collector / queue"]
    C --> S["Security log store"]
    S --> R["Detection rules / analyst"]
    R --> IR["Incident response"]
    IR --> D["DR & recovery decision"]
    D --> B["Backup / trusted checkpoint"]
    B --> V["Isolated restore + verification"]
    V --> P["Return to production"]
~~~

This diagram suggests a path without mandating an outbox for every log type. Events tied to financial decisions, permission grants, or data deletion require **stronger recording guarantees** than discretionary debug logs.

### Questions per Boundary

- Who can emit, edit, forward, or delete events?
- Can events be lost before leaving the process or when collectors fail?
- Are durable queues, checkpoints, retries, idempotency, and dead-letter queues protected?
- Do collectors authenticate sources and bound payloads?
- Does the log store separate write rights from delete/read rights?
- Can analysts trace back to source, timestamp, request, and execution outcome?
- When choosing to restore, how do you verify checkpoints hold no unauthorized actions or stale states?

## 6. Define "Must-Log" Events by High-Risk Action

Never rely on developers calling loggers ad hoc in code. Effective reviews catalog events by **action type and risk**.

| Action group | Events to consider | Proof details |
| --- | --- | --- |
| Authentication | Login success/failure, MFA, recovery, session revocation | Principal, mechanism, outcome, request ID |
| Authorization | Permit/deny on sensitive tasks, privilege escalation | Actor, action, resource scope, decision/policy version |
| Privileged access | JIT elevation, break-glass, admin commands | Requester, approver, purpose, expiry, outcome |
| Data access | PII exports, bulk downloads, external shares | Data category, tenant, volume, scope, outcome |
| Data mutation | Bulk deletes, ownership transfers, sensitive table edits | ID, change type, before/after versions as needed |
| Configuration | IAM, network ACL, secret policy, security feature flag edits | Safe diff, actor, approval, timestamp |
| Cryptography | Anomalous KMS decrypts, key rotations, key disables | Key reference, service identity, action, outcome |
| Recovery | Backup creation, restores, failovers, rollbacks, reconciliations | Checkpoint, operator, target, checks, and outcome |
| Security controls | Disabled controls, disconnected collectors, audit sink failures | Cause, scope, duration, escalation |

Not every public read needs detailed auditing. Logging every request and field adds cost, noise, and privacy risk. **Select events by detection and investigation value**, combining aggregation/sampling for low-risk telemetry; never arbitrarily sample critical audit events in ways that break the evidence chain.

## 7. Design Event Schemas with Consistent Semantics

Events should contain **action name, timestamp, identity, and trustworthy outcome**, not free-form prose.

### Illustrative Schema

~~~json
{
  "schema_version": 2,
  "event_id": "evt-0af932",
  "event_type": "iam.role_grant",
  "occurred_at": "2026-12-03T04:21:15.300Z",
  "observed_at": "2026-12-03T04:21:15.451Z",
  "request_id": "req-81b2",
  "trace_id": "trace-28a1",
  "actor": {
    "type": "user",
    "ref": "actor-a7",
    "tenant_ref": "tenant-42"
  },
  "action": "grant_role",
  "resource": {
    "type": "membership",
    "ref": "membership-b8",
    "tenant_ref": "tenant-42"
  },
  "decision": "permit",
  "outcome": "committed",
  "policy_version": "rbac-17",
  "approval_ref": "approval-d4"
}
~~~

This example asserts no universal format. Identifier fields can still link to individuals, requiring classification and retention. Never log passwords, tokens, private keys, card numbers, document contents, PII-laden queries, or full request bodies.

### Fields to Consider

| Field | Why needed? | Pitfall |
| --- | --- | --- |
| `event_id` | Deduplication and reconciliation | Must be unique within emitter domain |
| `schema_version` | Reading historical events | Parsers must not treat missing fields as public rights |
| `occurred_at` / `observed_at` | Event timeline and collection lag | Clock drift exists; monitor skew |
| `actor` / `service principal` | Accountability | Never trust client-declared actors |
| `action` / `resource` / `tenant` | Assessing blast radius | Avoid names/PII if reference IDs suffice |
| `decision` / `outcome` | Separating allow, deny, committed | Never log success while DB is still pending |
| `policy_version` | Reconstructing decisions | Requires trustworthy policy history |
| `request_id` / `trace_id` | Correlating layers | Never use request ID in place of authorization |
| `source`/`service`/`version` | Provenance | Collectors must authenticate senders |

### Name Events by Completed Behavior

For instance, `payment.capture_requested`, `payment.capture_unknown`, and `payment.capture_confirmed` carry distinct meanings. If logs write `"payment success"` immediately on HTTP receipt, investigators cannot tell whether the gateway ever confirmed.

For transactional operations, place **event emission at the committed state boundary**; if recording intent early, name it `requested`/`accepted` and emit a separate outcome event.

## 8. Log Completeness: Require Outcome-Matched Evidence

Reviews must clarify **what can be proven** from an event sequence.

Role-change example:

~~~mermaid
sequenceDiagram
    actor U as Valid Admin
    participant API as API
    participant PDP as Policy engine
    participant DB as DB + Outbox
    participant Q as Audit pipeline
    U->>API: Grant role
    API->>PDP: Check actor/action/resource
    PDP-->>API: Permit + policy version
    API->>DB: Transaction role grant + audit outbox
    DB-->>API: Commit
    API-->>U: Success + request ID
    DB->>Q: Publish committed audit event
    Q-->>Q: Validate schema + store with provenance
~~~

An endpoint cannot claim "committed" merely because it invoked a logging function. Where auditing is mandatory, architectures need **proven atomicity contracts or recovery mechanisms**, such as transactional outboxes. If auditing is fire-and-forget, a process crash right after altering permissions erases the trail.

### Distinguish Four States

1. **Not started:** request rejected at ingress; may emit a denied security event.
2. **Accepted for processing:** async work persisted durably; no business outcome yet.
3. **Committed:** business change persisted at the transaction boundary.
4. **Indeterminate outcome:** timeout between request and response, downstream commit unknown; requires reconciliation.

Reviews must ask for sample data or tests proving the system **never conflates indeterminate with success**.

## 9. Protect Logs from Injection, Forgery, and Lost Provenance

Logs are inputs to operators, detection engines, and sometimes automated pipelines. Thus log content is an **untrusted-data attack path**.

### Log Injection

Attackers can supply usernames or headers containing newlines, ANSI escapes, or forged JSON strings. If apps concatenate directly into text logs, readers or parsers can misinterpret them as genuine system events.

Mitigations:

- Emit **structured logs** using serializers with standard escaping, never ad-hoc string concatenation.
- Validate lengths, types, encodings, and field schemas; cap element counts and nesting depth.
- Clearly separate client-supplied fields from trusted source metadata.
- Never evaluate log contents as code, shell commands, SIEM queries, or unchecked templates.
- Keep escape sequences out of terminals/dashboards to avoid spoofing.
- Use controlled catalogs for `event_type`, never accepting raw user-supplied event types.
- Test newline/control-character payloads plus missing/malformed fields.

### Provenance and Integrity

Logs emitted by a compromised workload can be forged before reaching the collector. TLS and source signatures identify senders, **yet do not prove the workload ran trusted code**. Combine:

- Verified service identities and restricted credentials.
- Centralized collection separated in privilege from workloads.
- Change controls and attestation where high assurance is required.
- Multi-source corroboration across API gateways, database audits, and IAM control planes.
- Protecting storage from unauthorized edits/deletes.

Hash chains or event signatures detect tampering **after emission**, yet cannot spot missing or fabricated events omitted by a compromised source.

## 10. Privacy by Design for Logs, Traces, and Backups

Logging and recovery easily multiply data copies because teams want "everything logged for debugging." Reviews must ask **which purpose genuinely needs each data field**.

### Fields to Exclude by Default

- Passwords, passphrases, OTPs, session cookies, access/refresh tokens, API keys, and private keys.
- `Authorization` headers, config secrets, DSNs embedding passwords.
- Sensitive payment data, verification codes, or unneeded identity details.
- Full request/response bodies carrying medical, financial, or customer documents.
- SQL queries containing PII literals, stack traces exposing sensitive variables.
- Uploaded files, exports, or KMS-decrypted plaintext.

**Masking/redaction** must happen as early as possible before data fans out into observability tools. A dashboard hiding tokens in the UI while storage retains raw tokens **does not solve the risk**.

### Minimize Data While Staying Useful

| Purpose | Usually sufficient data | Omit unless strictly required |
| --- | --- | --- |
| Count failed logins | Internal ID, timestamp, error code, method | Wrong password entered |
| Detect anomalous exports | Actor ref, data class, record count, tenant | Export file contents |
| Investigate permissions | Actor, resource ref, action, decision, policy version | Entire personal profile |
| Debug latency | Trace ID, span duration, service, status | Bodies holding PII or bearer tokens |
| Verify restores | Snapshot ID, checksum, validation outcome | Full plaintext data copies |

Pseudonymous identifiers can still constitute personal data if linkable back. Apply commensurate retention, access controls, and mapping governance.

### Log Retention Is Its Own Policy

Set lifetimes by purpose: debugging, security, audit, incident response, legal obligations, disputes. Never assume "keep 1 year" fits all data or jurisdictions. Debug logs, critical audits, and incident evidence under legal hold typically need distinct lifecycle rules.

**Backups do not erase retention duties.** If data was deleted from primary, restore workflows must prevent stale copies from re-entering service against policy.

## 11. Access Control and Separation of Duties in Logging

Centralized logs often hold details across every tenant, infrastructure address, identity, and access pattern. Anyone able to search all logs can see more than application users.

### Illustrative Roles

| Role | Needed privileges | Should not hold by default |
| --- | --- | --- |
| Application workload | Emit schema- and scope-valid events | Delete/modify log history |
| Log collector | Receive, validate, and forward | Read arbitrary data beyond ops needs |
| SRE on-call | View operational telemetry for owned services | Export all PII-bearing audits |
| Security analyst | Query authorized security events | Alter or delete original audits |
| Audit custodian | Manage evidence, holds, and retention | Override policies without approvals |
| Incident responder | Temporary case-scoped access | Permanent admin credentials |
| Log platform admin | Operate logging infrastructure | Self-grant unchecked reads of sensitive data |

Principles:

1. Use separate identities for app writes, analyst reads, retention/purge, and platform admins.
2. Scope queries/exports by tenant, service, event type, and sensitivity where feasible.
3. Enforce MFA/step-up, JIT, and approvals for retrieving, exporting, or purging bulk logs.
4. Audit **reads/deletes/policy edits on logs themselves** into an independent channel.
5. Restrict public endpoints, egress, and credentials able to query all indexes.
6. Verify log-provider roles and data residency.

**Separating duties is defense in depth**, not absolute proof logs are immutable. Check escalation paths through owners, superadmins, break-glass, and environment-wide admin keys.

## 12. Durability and Integrity of Audit Trails

Critical systems cannot rely solely on local container log files wiped when pods restart.

### Architectural Patterns to Evaluate

| Pattern | Benefits | Limits/risks |
| --- | --- | --- |
| `stdout` → collector | Easy setup, low app coupling | Crashes, buffers, and collector outages can drop events |
| Local durable buffer | Reduces loss on network blips | Disk full, file-reading credentials, lost if host destroyed |
| Transactional outbox | Ties events to business commits | Needs publisher/retries, outbox retention, consumer idempotency |
| Central append-only store | Limits post-write edits/deletes | Admin rights, retention, and bypasses need review |
| Object lock/immutable store | Blocks deletes/edits during configured lock | Misconfigured retention poses legal/cost risks |
| Hash chains/signatures | Detects mid-chain tampering | Omitted emissions or leaked signing keys remain risks |
| Dual independent evidence | Corroborates across app, gateway, IAM, and DB | Cost/complexity, still shares some common-mode faults |

### Three Reviewer Questions

1. **Completeness:** which events can drop when processes, collectors, queues, or storage fail?
2. **Integrity:** who can alter, delete, reorder, or forge events, and how is it detected?
3. **Provenance:** is there proof events came from the right component/identity and match real commits?

An especially dangerous common-mode flaw is sharing **the same IAM principal** across applications, log storage, and backups. Compromising that credential lets attackers cause an incident, wipe logs, and destroy recovery copies.

## 13. Latency, Event Ordering, and Time Consistency

In distributed systems, events arrive late or out of order, and machine clocks drift. Never sort solely by one timestamp and declare an absolute timeline.

### Useful Signals

- Event creation timestamp in UTC plus collector ingestion timestamp.
- Correlation/trace IDs per request; event IDs and versions for deduplication.
- Sequence numbers/offsets or transaction IDs from ordered sources where needed.
- Clock health and time-sync skew monitoring.
- Pipeline lag and late-arrival rates per event type.
- Links between audit events and committed business sources.

### Basic Checks

| Case | What must be proven |
| --- | --- |
| Two services with clock skew | Investigations still deduce key ordering via transactions/versions/traces |
| Queue redelivery | Analysis does not double-count one action |
| Late events | Alerts do not miss risky events or misjudge timelines |
| Collector disconnect | Buffering/replay works within bounds and raises alerts |
| Missing event ID | Flagged as anomalous, never silently promoted to valid |
| Future-dated event clocks | Drift detection and handling policy exist |

**Example:** audits show a role granted at 10:00 UTC and revoked at 10:01 UTC; a late-arriving role-usage event does not automatically prove post-revocation access. Correlate with execution timestamps, policy decisions, and authoritative transaction order.

## 14. Detectability: Logs Must Drive Operational Decisions

Logging without watchers or detection rules fails early-detection goals. In reviews, ask **which events trigger alerts, who receives them, what happens next, and based on what thresholds?**

### Example Detection Use Cases

| Signal | Suggested risk | Response |
| --- | --- | --- |
| Repeated failed logins or MFA fatigue | Credential attack | Throttle, investigate, protect sessions |
| Rare/out-of-band admin grants | Privilege escalation | Verify approvals, lock sessions if needed |
| Bulk PII exports | Data exfiltration | Check actor, scope, quotas, incident response |
| Audit pipeline edits or dropped shipping | Covering tracks | Independent alert, root-cause investigation |
| Unusual backup/KMS actions | Precursor to sabotage or evidence wipe | Check IAM, adjust permissions, emergency lock if needed |
| Out-of-window restores or failovers | Tampering/resurrection risk | Approvals + checkpoint/policy verification |
| Post-migration error spikes | Schema/policy change bugs | Halt rollout and compare canary |
| High cross-tenant access denials | BOLA/IDOR probing | Investigate per tenant/actor; never loosen rights |

### Do Not Optimize a Single Metric

Rising log rates might be valid traffic; quiet alerts might mean a broken pipeline. High false-positive alerts cause on-call fatigue; overly narrow rules miss novel attacks. Reviews must check rule quality, data sources, latency, noise levels, and responder duties.

For high-consequence actions, run **security canaries** or control tests verifying log and alert paths actively work rather than trusting a "green" dashboard.

## 15. Logging Under Pressure: Handling Collector, Queue, or Storage Failures

Reliable logging designs need a **failure contract**. If the log service errors, what happens to business requests? If queues fill up, what gets dropped first? If the audit sink is offline, can admins still be granted?

No single rule fits every log class:

| Signal type | On pipeline failure | Typical appropriate handling |
| --- | --- | --- |
| Non-critical debug/info | Reduce sampling or drop per policy | Drop-count metrics, alerts |
| Standard access logs | Bounded buffering, protect storage | Monitor loss rates and recovery plan |
| Security denied events | Keep enough to spot abuse | Durable within contract; protect against attacker flooding |
| Privileged grant/revoke audits | Never drop critical commit events | Durable outbox or equivalent transactional guarantee |
| Payment/ledger audits | Must stay linked to accurate business state | Atomicity, idempotency, reconciliation |
| Backup/restore control events | Must prove who triggered and outcome | Independent channel, integrity checks, approvals |

### Should Fail Closed Apply to Every Log?

No. Halting an entire website because debug logs cannot write causes major damage and creates a DoS vector. Conversely, letting policy-mandated admin permission grants commit with zero evidence is unacceptable.

**Review principle:** classify **recording obligations per action type**, specify explicit behaviors when auditing is unavailable, and ensure error paths never silently widen privileges.

### Monitor the Pipeline Itself

- Buffer occupancy, disk usage, queue lag, and commit wait times.
- Counts of dropped records, schema rejections, or limit overflows.
- Retry, DLQ, duplicate, and out-of-order rates.
- End-to-end latency from occurrence to alertability.
- Changes to collector configs, storage permissions, or retention.
- Synthetic canary events verifying timely arrival.

### Resisting Log Storms

Attackers can flood millions of failed logins to fill storage and push out other audits. Use **rate limiting and aggregation for high-volume events**, payload caps, per-source budgets, isolated capacity for critical audits, and flood alerts. Never randomly sample business-critical records; store bounded aggregated evidence preserving required content per review.

## 16. Review Backups Before Discussing Recovery

**A backup is verified recoverability**, not merely a snapshot file existing. Backups can be corrupt, missing keys, relationally broken, unreadable across versions, or sitting inside the same compromised domain as production.

### Examine Each Dataset

| Attribute | Review question |
| --- | --- |
| Dataset | Which databases, objects, configs, secrets, and key references need restoring? |
| Criticality | Which functions depend on it; are transactional integrity guarantees required? |
| Recovery granularity | Whole system, tenant, table, file, or point-in-time restore? |
| Backup method | Full, incremental, differential, snapshots, PITR, event replay? |
| Consistency | Do snapshots capture transactionally and relationally consistent states? |
| Encryption | How are data at rest and in transit protected, and where do keys live? |
| Access control | Who creates, reads, downloads, restores, edits retention, or deletes backups? |
| Immutability/isolation | Can attackers use the same credentials to wipe production and backups? |
| Retention | How long kept, on what basis, and reconciled with data deletion requests? |
| Verification | Checksums, restore tests, business reconciliation, and post-restore access probes? |

### Backup Dependency Map

~~~mermaid
flowchart TB
    Primary["Production DB + object storage"] --> Snapshot["Snapshots / PITR logs"]
    Snapshot --> Isolated["Relatively independent backup storage"]
    Isolated --> Restore["Restore into isolated environment"]
    Keys["KMS / key recovery"] --> Restore
    Policies["IAM, policy version, retention/deletion journal"] --> Restore
    Config["Infrastructure config / secret references"] --> Restore
    Restore --> Check["Integrity + authorization + privacy checks"]
    Check --> Gate{"Ready to open service?"}
    Gate -->|"No"| Stop["Halt, investigate, and fix"]
    Gate -->|"Yes"| Active["Controlled traffic restoration"]
~~~

A database backup is useless if the **decryption keys, configs, or identity provider** needed for restoration are gone. Reviews inspect the entire dependency chain, not merely snapshot size and schedules.

## 17. RTO, RPO, and Restoration Priority Order

Two standard metrics:

- **RTO (Recovery Time Objective):** target duration to restore a service/function to an acceptable level.
- **RPO (Recovery Point Objective):** acceptable data loss expressed as time-equivalent changes prior to an incident.

Hypothetical example: payments target an RTO of 30 minutes and RPO of 5 minutes. If an incident strikes at 10:00 UTC, the system aims to restore defined capabilities within 30 minutes, losing at most 5 minutes' worth of data. **These are targets**, not real guarantees until proven by drills.

### RTO/RPO Alone Are Insufficient

Reviewers must ask:

1. Does "recovered" mean UI loads, API reads, or accurate permissions, writes, and payments?
2. Which data does RPO cover: databases, event streams, payment providers, audits, identity changes, deletion journals?
3. Are detection and decision-making times counted inside RTO?
4. Does it depend on DNS, key recovery, IaC, IAM, secret rotation, and change approvals?
5. If restored within RTO yet serving wrong tenants or losing audits, is that acceptable?
6. Up to what timestamp is data needed to prove transactions neither duplicated nor vanished?

### Service Classification by Recovery Tier

| Business flow | Priority | Post-recovery checks |
| --- | --- | --- |
| Authentication and authorization | Very high if guarding all flows | Principals, policies, revocations, and tenant isolation |
| Payments and ledgers | Very high on integrity | Transaction reconciliation, idempotency, balances |
| User data | High on privacy | Permissions, deletion state, and consistency |
| Critical audit logging | High on evidence | No gaps in mandatory event sequences |
| Search/recommendations | Degradable if business allows | Caches leak no stale data; core ops hold |
| Email notifications | Queueable | No duplicates or consent violations |

RTO/RPO must be agreed jointly across product, operations, and security—never picked as flattering slide numbers and assumed satisfied.

## 18. Choose Recovery Strategies by Incident Type

Different incidents demand vastly different recovery strategies. **Failover** is not always the answer for corrupted or compromised data.

| Incident | Viable options | Risks to verify |
| --- | --- | --- |
| Single instance crash | Restart/replacement | Sessions, in-flight work, idempotency |
| Regional outage | Failover to standby region | Replication lag, keys/policies, data residency |
| Physical DB corruption | Restore snapshot + WAL/PITR | Consistency, RPO, keys, transactions |
| Broken schema migration | Halt rollout, roll forward, or selective restore | Avoiding losing new transactions |
| Ransomware | Isolate, preserve forensics, immutable backups | Clean backups, credentials, and trust anchors |
| Compromised admin account | Revoke, rotate secrets, rebuild trust, restore clean point | Altered permissions, persistence, log tampering |
| Accidental deletion | Selective restore, policy-compliant replay | Legitimately deleted data must not resurrect |
| Bad policy config | Approved config rollback/roll-forward | Never auto-open permissions; versioned policies |
| Key/KMS unavailable | Tested DR/replicas, safe key recovery | Never export raw/plaintext keys to weaker zones |

### Restoring from Untrusted Sources Is a Distinct Risk

If primary was compromised days ago and the latest snapshot occurred after the attacker altered permissions, restoring that snapshot **restores the intrusion too**. You need methods to identify **last known good**, change evidence, and recovery points—potentially rebuilding images/credentials and performing clean-room restores rather than simply promoting replicas.

A running system does not mean **attacker persistence** was removed.

## 19. Recovery Graph: Which Components Restore First?

Restoration order follows the **mutual dependency graph**. Databases need KMS to decrypt; KMS needs policies and operator approvals; APIs need IdP/policy engines; dashboards need logs to verify data.

### Illustrative Dependency Graph

~~~mermaid
flowchart TD
    A["Incident: primary region lost"] --> T["Incident commander / triage"]
    T --> K["Restore trust: IAM, KMS, secrets, certificates"]
    T --> N["Network + DNS + infrastructure baseline"]
    K --> B["Verify backups + restore data"]
    N --> B
    B --> P["Reconcile policies, tenants, deletion journals"]
    P --> Q["Security + data integrity gates"]
    Q --> W["Open limited writes"]
    Q --> R["Open authorized reads"]
    W --> S["Reconcile transactions and queues"]
    R --> S
    S --> U["Canary + gradual traffic"]
~~~

No single static order fits all systems. An app reading config from the DB to bootstrap KMS creates a **dependency cycle**. Reviews must spot such cycles and design controlled, rehearsed bootstrap paths.

### Dependency Questions

- Can KMS recover while the primary identity provider is offline?
- Are backup metadata, IaC, and secret references available in DR?
- Do DR copies have accurate policies, certificates, roles, and data classifications?
- Is DR monitoring independent enough to verify recovery success?
- Are recovery keys stored under the same single credential as data backups?
- Can required approvals happen if primary owners are unreachable?
- Are time-bound, audited break-glass procedures actually tested, or only written on paper?

## 20. Safe Recovery: Accurate Data Matters More Than API HTTP 200

A **recovery gate** is a mandatory checklist before returning privileged traffic or sensitive data to service.

| Gate | Required evidence | Insufficient as proof |
| --- | --- | --- |
| Backup integrity | Matching checksums/signatures/provenance and restore tests | Simply seeing backup files exist |
| Trust restoration | Clean, properly scoped credentials/keys/certificates | Simply switching DNS to new region |
| Database consistency | FKs, transaction reconciliation, row/aggregate checks | DB reporting Ready |
| Tenant isolation | Principal A fails to read B's data | A single passing happy-path query |
| Authorization | Valid policy versions, roles, revocations, and decision paths | Having a valid login token |
| Privacy | Deletion/retention decisions and copies reapplied | Data looking superficially complete |
| Payment integrity | No duplicate/unknown transactions marked paid | Gateway returning HTTP 200 |
| Audit continuity | New events recording and linked to checkpoints | Dashboards showing a few logs |
| Dependency safety | KMS, queues, external providers, and retries valid | Green basic health checks |

If a critical gate fails, **open public/degraded read modes** where appropriate instead of serving all sensitive data. Never permit unauthorized requests merely to hit RTO targets.

### Distinguish Data Checks from Permission Checks

A restore can recover every table and checksum accurately yet load an old policy permitting a revoked user. Conversely, accurate policies over tenant-mixed or balance-corrupted rows are equally unsafe. Verify **data, policies, and identity contexts** together.

## 21. Backup Immutability, Isolation, and Ransomware

During ransomware or compromised-admin incidents, attackers target snapshots, disable versioning, shorten retention, or schedule key destruction to block recovery.

### Measures to Review

- **Immutable/locked backups** per platform capabilities, with governed retention and approvals.
- Separation of duties across applications, backup writers, readers, deleters, and restore operators.
- Regions or accounts relatively isolated from primary to limit common-mode failures.
- Protected recovery credentials/keys with multi-party approvals where fitting.
- Monitoring all changes to backup policies, keys, snapshot deletions, and restore points.
- Protected backup catalogs/inventories so metadata needed to restore isn't lost.
- Periodic checks that backups exist, checksums match, and **restores succeed**.
- Review costs, availability, and legal deletion/hold duties; immutability never justifies infinite retention blindly.

### Never Treat Encrypted Backups as Indestructible

Encryption preserves confidentiality if backups are stolen, yet if attackers can delete KMS keys or alter decrypt policies, backups become unusable. Similarly, object-locked backups still need extra layers if admins can hijack the whole DR/DNS control plane.

**Defense in depth** forbids relying on a single identity or control plane to guard every recovery avenue.

## 22. Cryptographic Keys and Certificates Are Part of RTO/RPO

If encrypted data cannot be decrypted, complete backups remain unusable. Reviewers should tabulate:

| Component | Must recover | Risk |
| --- | --- | --- |
| KMS/HSM keys | Key material or usage rights per design | Keys disabled/deleted, unrecoverable |
| Envelope encryption | Key IDs, wrapped DEKs, algorithm metadata | Missing DEK or context renders ciphertext useless |
| Certificates/PKI | Trust anchors, chains, certs, service identities | Disabling TLS checks as a "quick fix" |
| Secrets | DB credentials, provider keys, approved policies | Stale secret copies, leaked production access |
| Identity recovery | Admin accounts, MFA, break-glass, JIT | Too easy to spoof or too hard to run during DR |
| Key rotation history | Reading data encrypted under older versions | Purging old keys before data lifecycle ends |

### When KMS Fails

Never embed plaintext master keys in configs as a "fallback" if doing so breaks the security model. Use **pre-designed, approved** KMS/HSM DR, key recovery, or crypto-erasure mechanisms with audits and separation of duties. Lacking a qualified trusted path, features needing decryption must halt safely.

**Critical check:** if recovery requires a private key or root secret, who may use it, when, and how is usage detected? Unmonitored or unapproved recovery becomes a backdoor.

## 23. Restores and Deleted Data: Preventing Data Resurrection

Snapshots reflect older points in time. Afterwards, users may close accounts, revoke rights, request data deletion, or alter retention policies.

**Data resurrection** occurs when previously deleted/revoked records reappear via restores, event replays, or index rebuilds.

### Safe Workflow

1. Restore backups into an isolated environment with public reads/writes blocked.
2. Load deletion, revocation, and retention decision journals from trusted sources with matching lifecycles.
3. Reapply still-effective decisions onto restored data.
4. Rebuild caches, search indexes, warehouses, or derived views from reconciled state.
5. Verify no deleted profiles reappeared and no cross-tenant mixing occurred.
6. Open traffic strictly through recovery gates and audit results.

~~~mermaid
flowchart LR
    Snap["Old snapshot"] --> Isolate["Isolated restore"]
    Journal["Trusted deletion + revocation journal"] --> Reapply["Reapply decisions"]
    Isolate --> Reapply
    Reapply --> Verify{"Passes privacy + authz gates?"}
    Verify -->|"No"| Block["Hold access, resolve discrepancies"]
    Verify -->|"Yes"| Rebuild["Rebuild scoped dependencies"]
    Rebuild --> Open["Open monitored service"]
~~~

### Journals Must Not Become Permanent PII Stores

Deletion/revocation journals can contain subject identifiers and must follow policy: purpose, lifetime, scope, access controls, and expiration. Never keep markers indefinitely "just in case a future restore needs them."

Where backups cannot edit individual rows, pair strict backup access controls and lifecycles with restore gating. Never claim "every byte was immediately wiped from all snapshots" when underlying storage doesn't support it.

## 24. Restoring After Compromise: Establishing Clean Checkpoints and Rebuilding Trust

Recovering from ransomware or account takeover differs from hardware-failure failover. If credentials, deploy artifacts, CI/CD, or IAM were touched, live replicas may carry identical compromises.

### Layered Review Process

- **Evidence preservation:** capture appropriate forensics before wiping or overwriting per incident runbooks.
- **Scope assessment:** determine timeframes, accounts, resources, and change types possibly impacted.
- **Trust anchor review:** verify images/builds, code signing, IAM, secrets, certificates, policies, and keys.
- **Clean restore:** restore from verified sources, rebuilding trusted infrastructure rather than blindly promoting state.
- **Credential rotation/revocation:** revoke potentially exposed credentials; hunt persistence and backdoors.
- **Data reconciliation:** reconcile valid post-restore-point operations against malicious edits to discard.
- **Security validation:** run permission canaries, integrity checks, log continuity, and dependency checks.
- **Heightened monitoring:** watch for re-intrusion signals and perform root-cause analysis.

**Decision point:** never pick "latest backup" solely because it is newest. It may already contain forged records or malicious permissions; pick recovery points from evidence and trust levels, then reconcile legitimate changes worth keeping.

## 25. Transaction-State Recovery Cannot Rely on Snapshots Alone

For payments, inventory, reservations, and async workflows, a DB snapshot might miss commits already settled at external providers.

### Payment Timeout Example

1. API sends capture request to payment provider.
2. Provider settles successfully, yet network drops before response.
3. Application marks state `UNKNOWN`.
4. Primary DB crashes; operations restores a snapshot taken before the capture call.
5. Retry job sees an unattempted request and risks sending a second capture.

Merely restoring and restarting workers risks double-charging customers. Designs require **idempotency keys, payment attempt IDs, provider reconciliation, and explicit business states**.

### Illustrative State Model

~~~mermaid
stateDiagram-v2
    [*] --> Initiated
    Initiated --> Submitted: Send with idempotency key
    Submitted --> Confirmed: Success proof from provider
    Submitted --> Rejected: Final denial proof
    Submitted --> Unknown: Timeout / unclear outcome
    Unknown --> Reconciling: Query by provider transaction ID
    Reconciling --> Confirmed: Confirmed success
    Reconciling --> Rejected: Confirmed failure
    Reconciling --> Unknown: No trusted decision yet
~~~

**Never guess `UNKNOWN` as `FAILED` or `CONFIRMED`** just to pass restore gates. Define reconciliation, retry counts, pending states, authoritative result sources, and duplicate detection.

### Event Replay Carries Risks Too

A consumer replaying old `InvoicePaid` events can overwrite newer states or resurrect canceled invoices. Recovery must apply versions/generations, idempotency, out-of-order protections, and live resource state checks.

## 26. Auditing the Recovery Process Itself

Backups and restores are **high-privilege operations**: they can read bulk data, overwrite production, restore revoked accounts, or alter policies.

### Events to Capture

| Activity | Evidence to store |
| --- | --- |
| Snapshot creation | Dataset, timestamp, policy, checksum/provenance |
| Backup policy edit | Actor, approval, diff, reason, expiration |
| Key recovery | Approver, key reference, scope, method, outcome |
| Isolated restore | Incident/case ID, source, target, timestamp, operator |
| Deletion/authorization reconciliation | Policy/journal version, counts, and errors |
| Integrity/security gates | Test names, outcomes, evidence, reviewer |
| Opening production traffic | Decision ID, scope, timestamp, approver |
| Revoking temporary privileges | Credential/role reference, timestamp, operator |

Log these events to a **channel not fully controlled by the actor executing the restore** when tamper-resistance is required. If the main log pipeline is also impacted, maintain a trustworthy out-of-band recovery audit path.

### Recovery Approvals Cannot Be Checkboxes

Production restores may warrant separation of duties, step-up authentication, snapshot review, and authorized approvals. Controls scale with impact; during emergency DR, runbooks can allow bounded, post-reviewed break-glass, yet must never default to disabling audits or granting permanent admin rights.

## 27. Recovery Runbooks Must Include Stop Conditions and Rollbacks

A runbook listing only restore commands fails if operators must guess when it is safe to shift traffic.

### Recommended Runbook Structure

1. **Triggers and scope:** incident types, datasets, tenants, regions, and activation criteria.
2. **Owners and privileges:** incident commander, operators, approvers, temporary principals.
3. **Preconditions:** forensics, keys, backup catalogs, policies, networks, and isolation environment.
4. **Ordered steps:** exact commands/channels and expected outputs per step.
5. **Security gates:** permission, integrity, deletion, tenant, and audit checks prior to opening service.
6. **Business gates:** transaction counts, payment states, and critical workflows.
7. **Stop conditions:** failures requiring immediate halt, escalation, rollback, or strategy pivot.
8. **RTO/RPO observations:** actual timings, data volumes needing reconciliation, variances vs. targets.
9. **Post-incident review:** disable break-glass, rotate involved credentials, close ticket with evidence.

### Example Runbook Structure

~~~text
Incident ID: INC-2026-DR-014 (illustrative)
Data scope: billing-primary, region A
Candidate restore point: 09:55 UTC
Isolation: DR private network, user traffic blocked

Preconditions:
  - Backup catalog and checksum = VERIFIED
  - KMS recovery path = VERIFIED
  - Recovery operator approval = VERIFIED

Execute:
  1. Restore transactionally consistent snapshot
  2. Replay allowed transaction logs to checkpoint
  3. Reconcile IAM/policy and deletion decisions
  4. Reconcile external payment attempts
  5. Run tenant-isolation and audit canaries

Gates:
  - Data consistency = PASS
  - Cross-tenant access = DENIED
  - Deletion/revocation replay = PASS
  - Security logging = PASS
  - Business reconciliation = PASS

If any critical gate fails:
  - DO NOT route sensitive production traffic
  - Escalate; preserve evidence; evaluate alternate checkpoint
~~~

These statuses are **template conditions**, not proof a live system passes. Rehearse runbooks in production-representative environments and update whenever architectures change.

## 28. Resilience of Monitoring and Alerting

During major incidents, logging and monitoring can go down alongside the primary app. If operators view dashboards hosted inside the failed region, they cannot tell whether restores succeeded.

### Review Questions

- Are status/alert channels relatively independent of production?
- Can logs, metrics, and incident trackers be reached if the primary IdP or corporate network fails?
- Is break-glass audited without relying solely on the failed log pipeline?
- Can synthetic requests verify permissions, tenants, and business outcomes in DR?
- Do alerts filter compromised sources so forged data cannot falsely declare recovery?
- Can the system switch to a verified minimal observability mode while still protecting secrets and PII?

**Never declare "system healthy" simply because dashboards show zero alerts.** Verify ingestion pipelines are running and canary control events reach destinations within expected latency.

### Sample End-to-End Check

Create a test principal lacking rights to read another tenant's invoices, send a request to DR, and confirm:

1. Request is denied per policy.
2. Invoice data appears nowhere in body, headers, caches, or logs.
3. Security event contains actor/resource references, accurate reason, and request ID.
4. Event reaches the independent observability store within acceptable latency.
5. No export/search/download route leaks the same data via another path.

This simultaneously verifies **authorization accuracy and logging availability**.

## 29. Gate-by-Gate Logging and Recovery Design Review Process

Good reviews need accountable owners, evidence, risk ratings, and explicit decisions. Illustrative flow:

~~~mermaid
flowchart TD
    A["Define system, assets, objectives"] --> B["Review data flows and trust boundaries"]
    B --> C["Evaluate logging/audit/telemetry"]
    C --> D["Evaluate backup/DR/recovery"]
    D --> E["Threat model: faults, compromise, data resurrection"]
    E --> F["Define invariants, RTO/RPO, and gates"]
    F --> G["Run tests/drills and gather evidence"]
    G --> H{"Unresolved critical risks?"}
    H -->|"Yes"| I["Block/conditional approval + owner and deadline"]
    I --> G
    H -->|"No"| J["Scoped approval"]
    J --> K["Post-deploy monitoring + periodic review"]
~~~

### Pre-Review Preparation

Feature teams/owners supply sample event schemas, one sensitive business processing path, backup diagrams, IAM permissions, RTO/RPO definitions, restore plans, test outputs, and retention exception tables.

### During the Review

Reviewers trace **one real event end-to-end**—say, an admin grant: from request through policy, commit, outbox, collector, storage, alerts, and analyst queries. Then trace **one recovery**: from snapshot selection through verifying data, permissions, keys, audits, and opening traffic.

### After the Review

Document each finding with **description, impact, evidence, owner, remediation, deadline, and closure criteria**. Distinguish:

- **Pass:** requirement has passing evidence.
- **Conditional:** temporarily accepted risk with justification, approver, and binding conditions.
- **Block:** core security invariants unmet or critical evidence missing.
- **Not applicable:** explicit rationale; never use N/A to skip unassessed risks.

A "pass" holds strictly within the **reviewed system scope, version, and assumptions**; changes to topology, IAM, KMS, data residency, or retention trigger re-review.

## 30. Rating Finding Severity

Assessments rely on **consequences and exploitability/failure likelihood**, not only difficulty of fixing. Risks affecting multi-tenant data or ransomware recoverability can be critical even if caused by a single missing permission restriction.

| Level | Example | Recommended action |
| --- | --- | --- |
| **Critical** | App account can delete all backups with no independent recovery; policy bug allows PII exports | Block release or halt risky flow; fix and verify |
| **High** | Admin grant audits drop completely when collector is offline; restores skip revocations | Require approved fix or compensating controls before production |
| **Medium** | High log lag, missing metrics/escalation; DR test omits workers | Assign owner, deadline, monitoring, limit rollout scope |
| **Low** | Log messages lack standard naming while full events, integrity, and investigation hold | Schedule cleanup; avoid lingering debt |

This is an **illustrative scale**, not a universal rule. Regulated or high-threat environments set stricter thresholds. Factor in **blast radius, sensitive data, active attack likelihood, detectability, and recoverability**.

### Evidence for a Finding

~~~yaml
finding_id: DR-LOG-017
title: "Privileged grants may commit without durable audit"
scope: "Production role-management API"
category: "logging-integrity"
severity: "high"
evidence:
  - "Fault injection: audit collector timeout after DB commit"
  - "No retryable outbox or durable audit receipt observed"
impact: "Role changes may be untraceable during an outage"
recommendation: "Atomic outbox + verified audit consumer and alert"
owner: "Identity Platform"
status: "open"
closure_criteria:
  - "Commit and audit delivery contract documented"
  - "Fault injection passes for crash and collector outage"
  - "Security review approves evidence"
~~~

This is a fictional sample record. Never assume a live system carries this finding. Real review docs must link to specific tests/incidents and support re-verification after fixes.

## 31. End-to-End Review Example: Permission-Granting API and Recovery Plan

**Context:** A multi-tenant SaaS app runs a staff-management API. The API writes permissions to a transactional DB while firing HTTP audits to a collector. DB backups run daily in the same cloud account as the application. On incidents, the runbook restores the latest snapshot and flips DNS to DR. There is no step reconciling revoked permissions or data deletion requests.

### Assumptions to Verify

1. Can the application principal modify schemas or delete snapshots?
2. Does the collector receive events post-commit or pre-commit; are retries durable?
3. Do audit logs distinguish role requested, role committed, and role denied?
4. What do backups contain—do they include KMS key references and policy metadata?
5. What are the permission service's RTO/RPO, and have they been rehearsed?
6. If admin rights were revoked after a snapshot, does restoring resurrect those rights?
7. Can clean points be identified if attackers altered permissions over several days?

### Potential Findings

| Hypothesized finding | Risk | Improvement |
| --- | --- | --- |
| Best-effort HTTP audits lacking outbox | Lost permission-change evidence | Write transaction + outbox; retry and reconcile |
| Audit storage shares app admin rights | Attacker can wipe trails | Separate permissions, append-only/immutability where fitting |
| Backups share account and delete rights with app | Shared-domain fault/compromise wipes both | Separate backup domain/credentials, isolate delete rights |
| Restore runs only migrations and DNS flip | Stale rights and deleted data return | Reapply revocation/deletion journal + gates |
| No tenant/isolation canaries | Service may open with broken permissions | Automated tests and policy verification pre-traffic |
| RTO/RPO never measured in drills | Paper targets only | Tabletop + restore drills + timing logs |

### Desired Outcome

Passing does not require building an enormous logging system. What matters is **every permission-grant action leaves trustworthy evidence**, backups restore with accurate keys and policies, restores never resurrect canceled rights, and recovery passes verification gates before exposing sensitive access.

## 32. Mandatory Tests for Logging

Tests must prove event-flow correctness across normal **and failure** conditions.

| Test | How to trigger | Expectation |
| --- | --- | --- |
| Authz deny | Unauthorized actor calls sensitive API | No data returned; properly scoped deny event |
| Successful permission grant | Commit real change | Audit records committed outcome accurately |
| Transaction rollback | Induce conflict pre-commit | No false event claiming committed |
| Collector downtime | Temporarily sever connection | Buffering/retries obey contract, alerts fire |
| Process crash | Kill process right after commit | Mandatory audits recover via outbox/durable source |
| Log injection | Input embeds newlines/forged JSON | Event parses cleanly without spawning fake events |
| Sensitive data | Pass dummy tokens/test PII in error inputs | Zero tokens or PII emitted to logs/traces |
| Duplicate events | Resend identical event ID | Consumers handle idempotently / never double-count |
| Tampering | App principal attempts editing/deleting logs | Blocked or detected per protection model |
| Clock skew | Simulate bounded clock drift | Timelines retain sequence/correlation proof |
| Audit access | Analyst queries another tenant out of scope | Denied, attempt logged if policy requires |
| Detection canary | Emit authorized synthetic security event | Alert arrives on right channel within latency target |

Do not rely solely on mocked unit tests asserting "logger was called." Test real transport, storage, and permissions in production-like environments. If only unit tests exist, explicitly record missing evidence across remaining boundaries.

## 33. Mandatory Tests for Backup and Recovery

| Test | Scenario | Required evidence |
| --- | --- | --- |
| Clean snapshot restore | Restore into isolated zone | Data readable and transaction integrity intact |
| Backup corruption | Deliberately select invalid backup | Recovery gate rejects and picks another checkpoint |
| Key unavailable | Missing KMS or key version | Fails securely, never leaks keys |
| IAM compromise | App principal tries deleting backups | Blocked or bounded blast radius |
| Cross-tenant isolation | A probes B's data post-restore | Denied across APIs, exports, and search |
| Role revocation replay | Snapshot taken prior to admin revocation | Privileges do not resurrect |
| Data deletion replay | Snapshot taken prior to valid deletion | Data does not return to live service |
| Payment unknown | Gateway committed, app timed out, then restored | No double capture; reconciled with evidence |
| Outbox/queue replay | Duplicate, out-of-order messages | No duplicate effects or newer-state overwrites |
| Region failover | Cut over per runbook | Achieves defined functions, real RTO/RPO timed |
| Compromised snapshot | Latest point holds tampered data | Clean point chosen with rationale, not blindly opened |
| Post-restore audit | Run sensitive tasks in DR | Audits and alerts work over trusted channels |

### Test Conditions

- Use synthetic data matching realistic distributions and relations; avoid copying unprotected production PII to staging.
- Measure total elapsed time, including detection, privilege approvals, trust rebuild, and sign-offs.
- Include deleted states, revoked roles, older clients, and pending events in test suites.
- Define **stop conditions** if tests risk impacting production.
- Evidence should be test reports carrying timestamps, versions, environments, results, and sign-offs.

## 34. Metrics, SLOs, and Measuring Progress

Reviewers should ask for metrics **tied directly to security and recovery objectives**, not merely total log volume dashboards.

| Group | Suggested metrics | How to interpret |
| --- | --- | --- |
| Log coverage | Rate of mandatory events logged/reconciled | Requires defined event sets and independent tests |
| Audit integrity | Checksum mismatches, missing provenance, out-of-band edits | Zero observed does not prove zero attacks |
| Log delivery | P95/P99 ingest latency and missing/late events | Critical for detection SLAs |
| Privacy | Token/PII leak occurrences and sources missing redaction | Single leak may demand immediate response |
| Alert effectiveness | Detection delay, false-positive load, acknowledgment | Evaluate per use case, not alert counts alone |
| Backup success | Valid snapshots and restore success rate | Green backup jobs never guarantee restorable data |
| Recovery | Actual drill RTO, actual dataset RPO | Compare against targets and analyze overruns |
| Security gates | Rate of restores passing authz/privacy/payment checks | Never skip gates to beat time targets |
| Reconciliation | Pending/unknown transactions, deletion replay backlog | Needs deadlines and owners |
| DR readiness | Age of last drill, drift from live architecture | Stale drills may no longer represent reality |

### Measuring "Time Recovered" Accurately

If the DB boots at 10:20 yet users cannot log in, audits are down, and transactions sit `unknown`, claiming RTO = 20 minutes **does not reflect safe service recovery**. Measure RTO up to the business-defined BIA/SLO milestone with mandatory security gates passed.

**Metric and audit retention** also requires dedicated policy; never assume all observability data is anonymous merely because it is aggregated.

## 35. Exercise: Reviewing a Multi-Tenant Payment Platform

### Prompt

A company operates a multi-tenant payment platform containing:

- Gateway, Billing API, Authorization service, PostgreSQL, Redis, and payment provider.
- API logs go to stdout; an agent ships logs to a central system.
- Permission-grant audits are written by Billing API right before the DB `UPDATE`.
- Collectors lack durable queues and drop logs when disconnected.
- App role holds read/delete rights over backups in the same cloud account.
- PostgreSQL backups run every 6 hours; KMS keys reside in the primary production region.
- Recovery runbook: restore the latest snapshot and open traffic once API health checks turn green.
- Some users recently had export rights revoked and submitted data-deletion requests after the latest snapshot.
- The payment provider can confirm transactions even when the API times out.

**Tasks:**

1. Identify at least **ten** logging and recovery risks; classify by confidentiality/integrity/availability.
2. Draw trust boundaries across API, collector, log storage, backup/KMS, and provider.
3. Propose a minimal audit schema confirming permission changes.
4. Choose an approach ensuring audits align with database commits.
5. Identify RTO/RPO questions for owners and two live measurement tests.
6. Write mandatory recovery gates before opening sensitive traffic.
7. Propose checks for revoked permissions, deleted data, and unknown payments.
8. Document three findings with severity, owner, and closure criteria.

### Solution Hints

| Risk | Category | Mitigation |
| --- | --- | --- |
| Audits written pre-commit | Integrity | Emit outcome post-commit/outbox |
| Collector drops logs offline | Integrity/availability | Durable buffers, retries, DLQ, alerts |
| Unverified log source | Integrity | Workload identity, signed/verified channels |
| Logs may hold tokens | Confidentiality | Field allowlists and early redaction |
| App principal can delete backups | Availability/integrity | Split privileges and isolate backups |
| KMS tied to lost region | Availability | Approved and tested DR key recovery |
| 6-hour snapshots may miss RPO | Integrity/availability | Align BIA/RPO, use PITR where needed, drill |
| Restores trust health checks alone | Confidentiality/integrity | Security gates before traffic cutover |
| Stale export rights resurrect | Confidentiality | Reapply revocation decisions |
| Deleted data resurrects | Privacy/confidentiality | Deletion journal, restore gating |
| Unknown payment timeouts | Integrity | Idempotency and provider reconciliation |
| Backups may hold attacker edits | Integrity | Select last known good from evidence |

**Audit schema:** event ID, verified actor reference, tenant, action, resource, policy/decision reference, old/new roles represented without leaking unnecessary data, committed outcome, request ID, timestamp, source, and approval. Test crashing right post-commit to prove events survive.

**Recovery gates:** backups/keys verified; isolated restore; transaction checks; revocations/deletions applied; cross-tenant authorization denied; payment reconciliation; logging canary passed; authorized approver opens traffic.

**RTO/RPO:** define separately for read APIs, payment write flows, policy/audits, and transaction states; measure via regional-outage drills and restores covering data created between snapshots. Never assume 6-hour snapshots automatically satisfy ≤6-hour RPO in all cases.

### Three Sample Findings

1. **Critical — app role can delete backups.** Owner: Cloud Security/IAM. Closure: least-privilege role policy, negative test proving principal denied on delete, at least one relatively independent restore path verified.
2. **High — role-grant audits lack atomicity.** Owner: Billing Platform. Closure: transaction + durable outbox, crash test between commit and publish, audit-to-transaction reconciliation.
3. **High — restores do not reapply revocations and deletions.** Owner: DR/Data Platform. Closure: runbook includes reconciliation, old-snapshot drill proves deleted data never returns and revoked actors cannot export.

### Grading Criteria

Good answers go beyond suggesting more logs and frequent backups. They specify **events needing proof, who can edit/delete them, recovery bounds, rights that must not resurrect, and test outcomes**. Passing health checks while ignoring tenants, payments, or privacy fails approval for sensitive traffic.

## 36. Logging and Recovery Review Checklist

### A. Logging, Auditing, and Detection

- [ ] Critical business/security events and their purposes are inventoried.
- [ ] Event schemas capture actor, action, resource, tenant, outcome, timestamp, source, and correlation where needed.
- [ ] Outcomes distinguish requested, accepted, committed, denied, failed, and unknown.
- [ ] Critical events bind to real commits rather than firing early and falsely claiming success.
- [ ] Collectors/queues/storage protect against dropped events and monitor delivery lag.
- [ ] Provenance and integrity controls defend against forged, edited, or deleted events.
- [ ] Log injection, malicious payloads, malformed event schemas, and duplicates are tested.
- [ ] Logs/traces omit tokens, secrets, sensitive plaintext, or unneeded full bodies.
- [ ] Each log class has classification, retention, access scopes, and valid exception handling.
- [ ] Apps lack permission to delete logs or original audits; analyst/operator roles are scoped.
- [ ] Actions on log stores and policy changes emit trustworthy audits.
- [ ] Detection use cases have rules, owners, alert channels, and canary tests.
- [ ] When logging fails, the system still protects actions requiring mandatory audits.

### B. Backups, Recovery, and Data Protection

- [ ] BIA identifies services, data to restore, dependency order, and impacts.
- [ ] RTO/RPO are defined per function and dataset with owner sign-off.
- [ ] Backups cover data, configs, key references, metadata, and essential dependencies.
- [ ] Real backup restores and transaction/data consistency checks have been executed.
- [ ] Backups use appropriate encryption, retention, restricted access, and isolation.
- [ ] Application credentials cannot destroy all backups/recovery keys.
- [ ] Keys/KMS/PKI/IdP have rehearsed recovery paths without lowering security.
- [ ] Regional outages, broken migrations, ransomware, and compromises have distinct playbooks.
- [ ] Criteria exist to pick last known good, never assuming latest backup is clean.
- [ ] Restores enter isolated environments and clear gates prior to production traffic.
- [ ] Revoked permissions, deletion/retention decisions, and tenant checks are reapplied.
- [ ] Payments/inventory/queues reconcile with external sources idempotently.
- [ ] Search/caches/warehouses and replays never resurrect stale data.
- [ ] Runbooks include stop conditions, escalations, JIT rights, audits, and post-reviews.
- [ ] Monitoring/auditing in DR is tested with end-to-end canaries.
- [ ] Actual RTO/RPO are timed, evidence stored, and variances addressed.

### C. Final Review Decision

- [ ] Every risk has severity, owner, remediation plan, and closure criteria.
- [ ] Security invariants are verified by tests, not diagrams alone.
- [ ] Zero unresolved critical findings remain when launching sensitive features.
- [ ] Conditional approvals record approvers, scopes, deadlines, and explicit bounds.
- [ ] Major changes to IAM, KMS, storage, policies, backups, or tenant models trigger re-review.

## 37. Conclusion

**Reviewing logging and recovery** asks far more than whether logs write and backups run. Reviews must determine whether events are **accurate, complete, protected, and actionable in investigations**; whether backups **restore using still-trusted permissions and keys**; and whether returning services online preserves **authorization, tenant isolation, privacy, transaction integrity, and audits**.

A system is designed securely when one layer's failure does not erase evidence, a recovery path does not mint excessive privileges, and an old snapshot cannot reintroduce deleted data. **Least privilege, secure by default, defense in depth, and failing securely** must manifest as explicit operational conditions and tests.

Three questions close every design review: **If an incident strikes, how will we know what truly happened and with what evidence? Which data and functions can we recover within committed bounds? And before reopening access, how do we prove the system still enforces its trust boundaries?** With concrete answers, owners, and verification evidence, the architecture is ready for safe operations.
