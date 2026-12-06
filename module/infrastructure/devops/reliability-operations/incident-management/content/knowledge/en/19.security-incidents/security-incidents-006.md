# Protecting Evidence, Logs, and Case Access Permissions

> **Chapter:** Security Incidents  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Focus:** When managing service incidents with a security dimension, organizations must not only detect and mitigate quickly, but also **preserve trustworthy evidence**, **protect logs from tampering or loss**, and **control who can read, export, and edit investigation records**. This lesson connects Security Incident Response, SRE, Incident Command, data preservation, communications, recovery verification, and blameless postmortems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **raw source logs**, **preserved evidence**, **working copies**, **incident timelines**, **security case files**, and **postmortem reports**; define the purpose and access level of each.
2. Recognize evidence-loss risks during **restarts, redeploys, credential revocations, resource deletions, log rotations, queue flushes, backup restores, rollbacks**, or when logging systems are impacted alongside the incident.
3. Record **provenance, timestamps, collection methods, integrity, storage location, scope, limitations, and access/transfer history** under *chain of custody* principles.
4. Design audit pipelines featuring **presence, freshness, completeness, privilege partitioning, retention, integrity protection**, and fallback operation when primary sources fail or face tampering.
5. Apply **least privilege, need-to-know, separation of duties, MFA, and dual control/break-glass** when accessing records holding sensitive data.
6. Separate **protected originals** from **redacted copies, excerpts, dashboard screenshots, or executive summaries**; understand limits of hashes, snapshots, and screenshots.
7. Coordinate Security Incident Lead, Forensics/Evidence Lead, SRE/Ops, Incident Commander, Data Owner, Privacy/Legal, Communications, and partners when evidence must be preserved or shared.
8. Order containment and evidence collection **based on current risk**, neither stalling severe-harm mitigation to finish collection nor wiping scenes without justification.
9. Verify recovery across **services, data, audit sources, case access conditions, and residual impacts**.
10. Practice a scenario where logging drops during suspected credential abuse, drafting a preservation manifest, access matrix, and drill runbook.

## 2. Why Is Evidence Also an Asset Requiring Protection?

A payment service still returns `HTTP 200` with normal p95 latency. Meanwhile, cloud audits record a principal receiving out-of-process data-read permissions. Minutes later, log volume from that account drops sharply; SRE moves to restart the collector "to make dashboards green," while Security IR needs to know whether logs stopped due to an outage or tampering.

Without evidence protection, organizations face three failures:

- **Inability to reconstruct events:** records get overwritten, expire from retention, or leave only screenshots missing timezones, filters, and sources.
- **Inability to trust remaining data:** the suspect principal had permission to edit/delete logs, with no independent audit copy or integrity checks.
- **Extra data leakage during response:** engineers paste tokens, customer IDs, DB dumps, or investigative findings into incident chat rooms with unvetted members.

In DevOps, logs are typically optimized for **troubleshooting and performance visibility**. In a security incident, certain logs become **evidence of actions, identities, access rights, or data impact**. They therefore demand extra controls over **provenance, integrity, retention, viewing rights, and action history**.

**Note:** not all logs carry legal weight, and a hash does not turn every file into court-admissible evidence. Legal standards, data-handling rules, and collection authority depend on organization, contracts, jurisdiction, and case type; Security/Forensics/Privacy/Legal must define applicable requirements.

## 3. Six Object Types That Must Be Distinguished

| Object | What Is It? | What Can You Do With It? | What Must Not Be Inferred |
| --- | --- | --- | --- |
| **Raw source event** | Original record from IdP, cloud, app, database, endpoint, partner | Inspect source timestamps, actions, and outcomes | That a single record describes the entire incident |
| **Preserved evidence** | Data captured/held under defined method, authority, and metadata | Cross-check, verify integrity, reconstruct | That the upstream source is guaranteed honest or scope is complete |
| **Working copy** | Copy used for analysis, optionally normalized or indexed | Query, filter, annotate temporarily | Permission to overwrite the original |
| **Incident timeline** | Sequence of observations, decisions, actions, and impact milestones | Coordinate and hand off shifts, link evidence refs | That every entry is a final conclusion |
| **Security case file** | Controlled dossier holding evidence, findings, hypotheses, scope, approvals | Support Security IR, investigation, audits, accountability | That every bridge participant should read all contents |
| **Postmortem/status report** | Summary of objectives, impact, lessons, or external messaging | Learn, refine runbooks, communicate per permissions | Replaces original investigative material, especially sensitive data |

A dashboard screenshot can prove **what an on-call responder saw on screen at a given time** if metadata is intact, yet does not prove **underlying source data is accurate or still exists**. Tracing back to queries, time ranges, versions, and raw logs/events is normally required.

### 3.1. One Event, Multiple Layers of Description

Example: an audit event states "role policy updated":

- **Observation:** source log shows role-edit action at 09:04 UTC with specific actor and resource.
- **Evidence:** audit record kept in restricted vault with reference and collection method.
- **Hypothesis:** the role may have been used without authorization.
- **Decision:** Security requests checking the access graph and risk-based containment.
- **Reconstructed finding:** post-investigation verifies role edited outside change approval; privilege scope and usage backed by separate evidence.
- **Postmortem:** change-approval controls lacked enforcement and audit routing had a blind spot; action items assigned.

Keeping layers distinct prevents turning an initial hypothesis into "historical fact."

## 4. Threat Model for Logs and Case Files

Evidence systems can suffer from **unauthorized behavior** or **routine operational failures**.

| Threat | Example | Control Measure |
| --- | --- | --- |
| Source log deletion/tampering | A principal has rights to stop audits or edit log files | Separate permissions, ship logs early to append-protected storage, audit control plane |
| Retention overwrite | Logs roll over before investigation starts | Classification-appropriate retention, policy-driven preservation holds |
| Pipeline telemetry loss | Collector stops, queue fills, ingest drops | Buffer/health monitoring, expected-source inventory, alerts outside failure domain |
| Timestamp distortion | Clock skew, delayed ingest, or clock tampering | Separate event time and receiver time, track provenance and skew |
| Data poisoning | A system injects fake messages as audit events | Source auth, schema validation, signed/tamper-evident pipelines where fit |
| Unauthorized case reading | Non-investigation staff view customer data | Need-to-know, RBAC/ABAC, MFA, and access reviews |
| Uncontrolled copying | Dumps/files sent over chat, email, personal devices | DLP and export controls, access-controlled links, download audits |
| Handler accidentally alters original | Opening files in editors, running scripts directly on evidence | Keep originals read-only/immutable; analyze on working copies |
| Secrets leaked via logs | `Authorization` headers, passwords, or private keys logged | Data minimization, source redaction, logging-code reviews |
| Unrevoked emergency grants | Break-glass access lingers post-incident | Expiries, auto-reviews, audits, and mandatory post-checks |
| Backups/storage share failure domain | Suspected exposed credential can wipe both raw logs and backups | Account/permission isolation, immutability/retention controls, recovery drills |
| Over-scoped partner sharing | Sending multi-tenant files during joint investigation | Data owner/privacy review, redacted excerpts, transfer logs |

**Do not treat every log drop as proof of attack.** Collectors fail due to capacity or config bugs. Yet a blind spot on sensitive sources remains a **risk needing investigation and an owner**.

## 5. Pre-Incident Evidence Source Inventory

Strong evidence protection begins **before** an incident strikes. On-call should not be asking "where do IAM logs live?" in minute ten.

### 5.1. Minimum Source Inventory

| Source | Trace Types | Owner | Preservation Questions |
| --- | --- | --- | --- |
| **Identity provider / SSO** | Logins, MFA, sessions, tokens, groups/roles | IAM/Security | Retention, event delay, export rights, session semantics |
| **Cloud control plane** | Role/policy/credential edits, logging configuration | Cloud/Platform/Security | Is audit storage isolated and does it log disabling logging? |
| **Kubernetes API/audit** | Workload creation, RBAC, secret access, exec, admission | Platform/Security | Do control-plane logs ship outside the cluster on time? |
| **Runtime/EDR/host** | Processes, connections, agent health, malware alerts | Security/Endpoint | Which volatile state risks loss before reboot? |
| **Application authorization** | Actor, resource class, allow/deny, outcome | Service Owner/Security | Are permissions and actual outcomes logged without secrets? |
| **Database / data access** | SQL audits, role changes, exports, domain mutations | DBA/Data Owner | Can it reconcile against authoritative sources? |
| **CI/CD / artifact repository** | Runners, commits, builds, digests, approvals, releases | DevOps/Release | Is provenance captured for running artifacts and workflow history? |
| **Network/DNS/proxy** | Flow metadata, egress, DNS, TLS routing | Network/Security | Do logs capture sources/destinations and accurate clocks? |
| **Messaging/queues** | Event IDs, deliveries, offsets, DLQs, replays | SRE/Domain Owner | What data is lost on flush or retention change? |
| **Business outcomes** | Checkout completion, charges, refunds, ledgers, reconciliation | Domain/Data Owner | Are timestamps, idempotency, and final states trustworthy? |
| **Helpdesk / partner** | User reports, vendor warnings, email tickets | Support/Partner Liaison | How are originals, headers/timezones, and access preserved? |
| **Incident tool** | Pages, ACKs, declarations, decisions, changes, updates | IC/Scribe | Edit audits, owners, timeline, and retention |

A source lacking an owner or relying on shared untracked read credentials is an **operational gap** requiring remediation planning.

### 5.2. Prioritizing by Volatility and Investigative Value

When collection time is tight, Security/Forensics determine priority. **Volatile evidence** may take precedence provided it does not dangerously delay containment, while independent downstream logs guard against source loss.

No single "memory → disk → network" sequence fits all architectures. Serverless workloads differ vastly in volatility from traditional VMs; cloud audits may persist durably while a message queue holds brief TTLs. **Forensic methods must match live architecture and authority.**

## 6. Volatile Evidence vs. More Durable Evidence

| Type | When Can It Alter or Vanish? | Triage Mindset |
| --- | --- | --- |
| Live memory/processes/connections | Restart, termination, node replacement | Specialists collect per playbook; weigh waiting risk |
| Ephemeral container filesystem | Pod recreate, image rollout, garbage collection | Distinguish ephemeral layers from persistent volumes |
| Network flow state | Connections close, NAT/flow buffers wrap | Check source logs and buffer depth |
| Token/session context | Revocation, expiry, session rotation | Retain metadata/audits; never put raw tokens in broad files |
| Local log files | Rotation, eviction, disk pressure | Forwarding, retention, protection permissions |
| Queues/DLQs and event streams | Acknowledgment, compaction, TTL, flush | Capture event IDs/cutoffs; reconcile before replay/delete |
| Cloud IAM audit | Retention/permission/config edits | Isolated audit store and integrity controls |
| Object storage/access logs | Lifecycle and deletion policies | Classification-matched retention/holds |
| Snapshots/backups | May reflect other points in time or inconsistent state | Provenance, cutoffs, and trust/integrity |
| Incident tickets/chats | Users editing/deleting, permission shifts | Export/version history per policy; limit broad sharing |

### 6.1. Why Fast Restarts Are Not Always Best

Restarting can restore availability quickly, yet wipe volatile evidence or corrupt transaction state. SRE and Security Incident Lead must weigh:

1. Is high-harm activity ongoing?
2. What user or data impact occurs if restart waits?
3. Is volatile evidence critical enough to prioritize preservation?
4. Is there a less scene-altering containment option?
5. Who approves changes, collects evidence, and reconciles data?
6. If immediate action is required, document uncaptured evidence as an **investigative limitation**, never guessing to fill gaps.

Never force every engineer to grab memory dumps; that can be sensitive, disruptive, or leak data. Use authorized teams and tools.

## 7. Chain of Custody

*Chain of custody* is the ability to trace **where evidence originated/was collected, who held it, who accessed, copied, or transferred it, when, and by what method**. It supports trustworthiness and accountability; exact requirements vary by policy and context.

### 7.1. Minimum Manifest

| Field Group | Required Content |
| --- | --- |
| **Identity** | Unique Evidence ID, incident ID, content classification |
| **Source** | System/account/region, resource reference, covered event time range |
| **Collection** | Authorized role/tool, method, collection timestamp and timezone |
| **Original** | Storage location, read-only/immutability mode if any, retention |
| **Integrity** | Hash/checksum or tamper-detection mechanism, method, and creation time |
| **Working copy** | Copy reference, extraction/redaction method, linked original |
| **Access** | Who viewed/exported/edited metadata, reason, ticket, and timestamp |
| **Transfer** | Recipient, secure method, data class, sharing conditions |
| **Limitations** | Clock skew, missing segments, sampling, suspected source compromise |
| **Status** | Preserved / in review / restricted / released / retention hold / disposition |

### 7.2. Sample JSON Manifest

```json
{
  "evidence_id": "EVD-2026-042",
  "incident_id": "SEC-2026-018",
  "classification": "restricted",
  "type": "cloud_iam_audit_export",
  "source": {
    "account_ref": "prod-account-redacted",
    "region": "region-a",
    "event_window_start_utc": "2026-12-01T01:00:00Z",
    "event_window_end_utc": "2026-12-01T02:00:00Z"
  },
  "collection": {
    "collected_at_utc": "2026-12-01T02:13:04Z",
    "collected_by_role": "security-evidence-lead",
    "method_ref": "approved-collection-playbook",
    "source_record_ref": "restricted-audit://export-204"
  },
  "integrity": {
    "algorithm": "SHA-256",
    "digest": "<computed-digest-placeholder>",
    "checked_at_utc": "2026-12-01T02:13:10Z"
  },
  "storage": {
    "original_ref": "restricted-evidence://SEC-2026-018/EVD-042",
    "working_copy_ref": "restricted-analysis://SEC-2026-018/WC-042",
    "access_policy_ref": "SEC-CASE-RESTRICTED"
  },
  "limitations": [
    "Source covers only one account and the stated window",
    "Not yet reconciled with identity-provider logs"
  ]
}
```

This is an **illustrative schema**, not a legal standard, vendor format, or authorization to export production data. Metadata must never carry tokens, passwords, customer data, or descriptions leaking investigative secrets to unauthorized viewers.

### 7.3. Access/Transfer History

```text
02:13:04Z  COLLECT     Forensics role  -> original evidence store
02:13:10Z  VERIFY      Evidence store   -> integrity record created
02:18:30Z  COPY        Authorized analyst -> restricted working copy
02:22:05Z  VIEW        Security Lead   -> case reference
03:04:19Z  DERIVE      Analyst         -> redacted summary for IC
03:15:00Z  APPROVE     Case owner      -> summary shared with Ops
04:10:11Z  EXPORT      Authorized legal role -> approved recipient
```

These events must be logged by trustworthy access/audit systems or formal workflows, not self-reported untracked spreadsheets. If manual logging is forced, record logger, time, verifier, and limitations.

## 8. Integrity via Hashing: Useful Yet Not All-Powerful

Cryptographic hashes like SHA-256 represent the **exact bytes of a file**. Changing any byte virtually guarantees a different digest, making hashes ideal for checking whether collected copies changed during storage/transfer.

### 8.1. Sample Verification Flow

```text
At collection time:
  evidence_bytes -> SHA-256 -> digest_A
  manifest logs digest_A, source, collector, timestamp, storage location.

At investigation time:
  read evidence_bytes from approved vault
  evidence_bytes -> SHA-256 -> digest_B

  If digest_B != digest_A:
      investigate discrepancy cause before using.
  If digest_B == digest_A:
      file matches hashed copy; DOES NOT prove upstream source
      was honest or data coverage is complete.
```

This is logical flow; live hashing/collection uses approved tools with preserved audits. Never use plain hashes of **passwords or low-entropy PII** as "anonymization" to distribute data broadly; reversal/correlation risks remain.

### 8.2. Four Limitations of Hashing

1. **Source tampered pre-collection:** a manipulated file still yields a valid digest once hashed.
2. **Same actor controls file and manifest:** both can be altered absent separation of duties or signing/hash anchoring.
3. **Missing data:** an export holding 9/12 sources passes hash checks while missing 3 sources.
4. **Unknown true event times:** hashes cannot fix clock skew, sampling, or late logs.

High-assurance environments may consider **digital signatures, immutable storage, tamper-evident logs, external timestamping/anchoring, or independent audits**, provided trust boundaries, key management, and limits are understood. Only put mechanisms in runbooks once deployed and tested.

## 9. Immutability, WORM, Retention, and Backups Are Not Synonyms

| Mechanism | What It Helps With | What It Does Not Solve Automatically |
| --- | --- | --- |
| **Read-only permissions** | Stops routine users from editing originals | Admins/other paths may retain access |
| **Object versioning** | Keeps prior versions instead of direct overwrites | Version deletion policies, retention, admin rights |
| **Immutable/WORM retention** | Restricts writes/deletes for configured duration | Compromised inputs, missing data, overly broad config rights |
| **Backups** | Enables restoring files/states | Backups can also be deleted, mis-timed, or tainted |
| **Encryption at rest** | Reduces raw storage-read risk when keys are protected | Authorized decryptors can still read/alter via apps |
| **Hash/checksum** | Detects byte drift vs recorded digest | Pre-hash provenance and completeness |
| **Access audit logs** | Shows who read/edited/exported files | Protecting contents if audits are also deleted |
| **Separate account/trust domain** | Cuts shared rights and simultaneous deletion risk | Shared failure modes like common IdP/DNS/KMS |
| **Legal/preservation hold** | Retains data per authorized mandate | Does not replace data classification and access approvals |

Any "immutable" config must be tested to verify **who can shorten retention, destroy keys, delete versions, or alter upstream sources**. Never cite a marketing label as proof of protection.

### 9.1. Preventing Tampering and Preventing Loss Are Distinct Tasks

- **Integrity/tamper evidence:** were records altered?
- **Availability/durability:** can records still be retrieved?
- **Completeness:** were all expected events captured?
- **Confidentiality:** do only authorized viewers see them?

An encrypted, replicated vault can still miss an entire region's audits. A write-only vault can still store incomplete data. Verify all four properties.

## 10. Defensive Logging Architecture: Protecting Source to Reader

```mermaid
flowchart TD
    A[IdP / IAM / Cloud / App / DB / K8s / EDR] --> B[Collectors with source identity and clock]
    B --> C[Queue/transport: retry, lag, drop metrics]
    C --> D[Ingest: schema, access controls, dedup]
    D --> E[Operational search / SIEM per role]
    D --> F[Protected evidence archive / retention]
    F --> G[Restricted case workspace]
    G --> H[Redacted derivative / status summary]
    E --> I[Detection rules]
    I --> J[Pager / Security on-call]
    K[Expected source inventory + watchdog] --> C
    K --> D
    K --> I
    L[Independent audit of access/exports] --> F
    L --> G
```

This diagram is conceptual; not every SIEM supports identical WORM, log signing, or export tracing. Confirm actual system capabilities and protections over **control planes and granting credentials**.

### 10.1. Separating Three Privilege Groups

1. **Writers/sources:** emit events without permission to delete archives.
2. **Searchers/investigators:** query within scope without deleting raw stores.
3. **Retention/permission/key admins:** tightly controlled high privileges with independent audits and proper approvals.

If one principal can **alter audit sources, wipe archive vaults, disable alerts, and purge access audits**, the architecture needs rework. Separation can span accounts, roles, organizations, or failure domains depending on infrastructure.

### 10.2. Avoid Dumping Everything Into One Place

Metrics stores require aggregation and stable cardinality; case evidence requires source traceability and byte protection. Never embed customer payloads, credentials, or dynamic request IDs in metric labels. Never treat public debug logs as investigation archives. Use **access-controlled references** across systems.

## 11. Timestamp Reliability: Event Time, Ingest Time, Detection Time

A timestamp only carries meaning when you know **who measured it and which clock was used**.

| Field | Definition | Example |
| --- | --- | --- |
| `occurred_at` | Event happened per source clock | IAM action at `2026-12-01T02:04:00Z` |
| `observed_at` | Probe/agent noted symptom | EDR saw event 02:04:03Z |
| `emitted_at` | Source sent message | Agent emitted log 02:04:10Z |
| `received_at` | Receiver/ingest accepted it | Queue received 02:06:20Z |
| `detected_at` | Response path had actionable signal per policy | Security triage 02:07:00Z |
| `collected_at` | Evidence was captured/preserved | Evidence export 02:13:04Z |
| `integrity_verified_at` | Digest/integrity check performed | 02:13:10Z |
| `accessed_at` | Case opened/exported by authorized user | 02:18:30Z |
| `reconstructed_at` | Conclusion/milestone added post-investigation | 04:10:00Z |

### 11.1. UTC and Uncertainty

Store timestamps with date, offset/UTC, and source—e.g., `2026-12-01T09:07:00+07:00` equals `2026-12-01T02:07:00Z`. Never store just "09:07" or guess email/partner timezones.

- Skewed client clock → retain both client time and server receipt time.
- Queue backlog → never backdate detection time to event timestamp.
- Cloud/host clock drift → log drift margins and verify sync sources.
- User reports → note "approximately," never fabricating second-level accuracy.
- Suspected log tampering → use independent clocks and audits where feasible.

### 11.2. Append-Only Timeline, No Rewriting History

```text
02:07Z DETECTED:
  SIEM alerted IAM role modified; unauthorized status unconfirmed.

02:13Z EVIDENCE_COLLECTED:
  Retained cloud audit export for region-a, range 01:30–02:10.
  Region-b data missing, marked UNKNOWN.

02:20Z DECISION:
  Security lead requests containment scoped to principal X.
  Ops confirms impact on one batch.

03:00Z SECURITY_CHECK:
  Suspect permissions controlled; region-a audits fresh and complete.
  Region-b still cross-checked via independent source.

04:10Z RECONSTRUCTED:
  Partner audit reconciliation indicates activity may start 02:02Z.
  Added estimated milestone; did not alter detected_at=02:07Z.
```

If an entry was mislogged, add a **correction** referencing the original entry, rationale, editor, and timestamp, or use version-tracked systems; avoid silent un-audited edits.

## 12. Audit Event Schemas Without Leaking Sensitive Data

### 12.1. Example Authorization Event

```json
{
  "event_id": "AUD-001824",
  "occurred_at": "2026-12-01T02:04:00Z",
  "received_at": "2026-12-01T02:04:12Z",
  "event_type": "authorization_decision",
  "environment": "production",
  "service": "orders-api",
  "principal_ref": "restricted-principal-742",
  "resource_class": "order",
  "tenant_match": false,
  "action": "read_order_detail",
  "decision": "deny",
  "enforced_outcome": "blocked",
  "policy_version": "p17",
  "source_ref": "app-audit-source-3",
  "trace_ref": "restricted-trace-identifier"
}
```

Identifiers are hypothetical. Good logs:

- Distinguish **attempts** from **successful actions**, and **policy decisions** from **enforcement outcomes**.
- Reference business outcomes where needed.
- Group by environment/service/region/tenant class without leaking PII.
- Include verifiable source IDs and timestamps.
- Omit raw passwords, cookies, bearer tokens, private keys, or customer data payloads.

### 12.2. Data Minimization and Redaction at Source

A log field like `request_headers` can contain `Authorization`, `Cookie`, session IDs, or personal data. Never log full headers just "for extra evidence." Build safe-field allowlists, mask secrets by rule, and provide access-controlled lookup tools for legitimate investigations.

**Hashing sensitive fields does not automatically anonymize them.** Low-entropy fields (phone numbers, emails) can be guessed/matched; evaluate tokenization, reference IDs, key-managed HMAC, or masking per data policy. Also remember log messages from untrusted inputs may inject misleading content; UIs and exports must treat event content as **untrusted data**, never executable commands.

## 13. Complete Preservation: Presence, Freshness, Completeness

Zero bad events does not mean zero misconduct if the **monitored source went silent**.

| Property | Question | How to Verify |
| --- | --- | --- |
| **Presence** | Are expected sources still appearing? | Inventory and heartbeats/source counts |
| **Freshness** | How quickly do new events arrive? | Last event time, ingest lag, queue age |
| **Completeness** | Are all regions/accounts/tenants/event classes present with zero drops? | Expected partitions, drop counters, reconciliation |
| **Integrity** | Were collected events altered? | Digests/signatures/tamper controls per architecture |
| **Routing** | Do alerts actually reach Security/on-call? | E2E notification canaries, receiver audits |
| **Access audit** | Who read or exported evidence? | Independent case audit trail |

### 13.1. PromQL: Heartbeat Stopped

Suppose each audit source emits heartbeat timestamps in `security_audit_heartbeat_timestamp_seconds`:

```promql
time() -
security_audit_heartbeat_timestamp_seconds{
  environment="production",
  source="cloud-audit"
} > 300
```

If the series vanishes completely, the comparison may return nothing. Add an absence check:

```promql
absent_over_time(
  security_audit_heartbeat_timestamp_seconds{
    environment="production",
    source="cloud-audit"
  }[10m]
)
```

**Critical limitation:** if the selector spans multiple regions, `absent_over_time` fires only when **every series disappears**; losing one region among many can go unnoticed. Maintain expected-source inventory and check per partition and freshness label. Thresholds of 300s/10m are illustrative, not mandatory standards.

### 13.2. Comparing Independent Sources

If cloud audits traverse the same suspect account/role, supplement with IdP logs, partner access logs, domain outcomes, artifact provenance, isolated-account audits, or scoped synthetics. **Two dashboards querying one backend are not two independent sources.**

Where independent sources cannot be obtained immediately, log **UNKNOWN / VISIBILITY DEGRADED**, potential impact on conclusions, and who owns restoring logging.

## 14. Case Access Controls: Need-to-Know, Least Privilege, Separation of Duties

An incident bridge may include dozens of people tracking service impact. That does not mean everyone needs access to **customer data, suspect identities, detailed access logs, or forensic evidence**.

### 14.1. Suggested Record Tiers

| Tier | Content | Access Scope |
| --- | --- | --- |
| **Operational status** | Incident ID, symptoms, service impact, severity, owner, next update | Functional responders |
| **Restricted investigation summary** | Verified security findings, technical scope, evidence refs | IC, SIL, SRE leads, and owners with need-to-know |
| **Raw evidence** | Audit exports, session metadata, dumps, sensitive data | Approved collection/investigation team |
| **Privacy/legal material** | Data classification, obligation assessments, privileged material | Legal/Privacy and authorized roles |
| **External communications artifact** | Approved customer/partner/public wording | Communications and publishing authorities |

Tiering must follow **data classification and actual duties**, not job titles alone. An SRE may need sanitized time series and service audits to recover, without reading entire customer tables potentially accessed.

### 14.2. Suggested Permission Matrix

| Role | View Status | View Restricted Summary | View Raw Evidence | Export/Transfer | Change Policy/Retention |
| --- | --- | --- | --- | --- | --- |
| Incident Commander | Yes | Per duty | Per delegation, usually limited | Via approver | Not by default |
| Security Incident Lead | Yes | Yes | Yes within case scope | Per policy | Approves or participates, not necessarily executes |
| Forensics/Evidence Lead | Yes | Yes | Yes per case | Authorized with audits | Should not self-approve all privileges |
| SRE/Ops Lead | Yes | Per recovery need | Granted subset only | Typically excerpts/redacted | Not by default |
| Data/Privacy Owner | Yes | Per data type | Responsible data slice | Per data workflow | Not by default |
| Communications/Support | Yes | Approved info only | Not by default | Approved messages only | No |
| Non-incident staff | Per policy | No | No | No | No |
| Storage/Platform Admin | Needed technical rights | Avoid content access unless required | Admin status never grants blanket read | Via workflow | Within authority, audited |

This table is **directional**, not a fixed ACL deployment. Systems should resolve access by **case, environment, data, time, and purpose** as needed. Separate infrastructure administration from reading encrypted contents where architecture allows.

## 15. Access Must Be System-Enforced, Not Just Policy on Paper

### 15.1. Practical Controls

1. **MFA and individual identities** for case vaults; minimize shared accounts.
2. **Case-specific membership:** only responders assigned to the incident/investigation.
3. **Role- and attribute-based access:** document classification, data region, purpose, duration.
4. **Session timeouts and re-authentication** for exporting highly sensitive data.
5. **Audits on reads/queries/exports, ACL edits, downloads, and link sharing**.
6. **Separate duties across metadata edits, evidence deletion, retention edits, and export approvals**.
7. **Access review/expiry** upon shift handoff, team change, or incident closure.
8. **Avoid public links:** if signed links are used, keep short TTLs, narrow scope, and distribution tracking.
9. **Encryption and key management** with properly separated permissions.
10. **Test access denials** using authorized test accounts rather than opening raw evidence to prove controls.

### 15.2. Viewing, Exporting, and Sharing Are Three Distinct Permissions

Someone allowed to **view** audit events in a UI must not necessarily be allowed to **download entire datasets**, send data externally, or invite others to the case. If tooling cannot split these rights, implement compensating controls and assess risk before storing sensitive data there.

## 16. Break-Glass Access: Available in Emergencies Without Infinite Scope

Suspected IdP/SSO compromise might lock responders out of evidence vaults. Pre-built **break-glass paths** are needed rather than creating untracked last-minute admin accounts.

### 16.1. Sample Workflow

- Specific trigger: SSO down, urgent security incident access needed, normal paths unavailable.
- Verify requester identity via independent channel or approved policy mechanism.
- Authorized approver, documented purpose, and scoped resources/actions.
- Minimal sufficient permissions, short lifetime, full auditing.
- For high-risk actions, **dual control** when appropriate: one proposer, another approver.
- Post-access: review/export logs, revoke temporary rights, and update the case.
- If break-glass relies on the same suspect identity issuer/credentials, re-evaluate safety and switch to approved backup paths.

### 16.2. Do Not Set Expiries Blindly

Emergency **evidence-reading rights** can carry short expiries requiring renewal. Yet **preservation holds** on evidence must never auto-expire with a responder's access grant. Separate **viewer grant expiry** from **data retention/hold**; different owners govern those two policies.

## 17. Access Permissions Need Independent, Auditable Logs

### 17.1. Case Audit Event

```json
{
  "event_id": "CASE-AUD-00119",
  "event_time": "2026-12-01T03:15:04Z",
  "received_at": "2026-12-01T03:15:05Z",
  "case_ref": "SEC-2026-018",
  "evidence_ref": "EVD-2026-042",
  "actor_ref": "authorized-role-user-24",
  "action": "export_redacted_summary",
  "result": "allowed",
  "approval_ref": "APP-SEC-008",
  "purpose": "incident_communications_review",
  "destination_class": "approved_internal_workspace",
  "policy_version": "case-access-v4",
  "source": "case-access-gateway"
}
```

Ensure **denied attempts** are logged too, not just successes. This audit need not embed file contents in every event—only references and policy metadata. Actor fields should map back to real identities in authorized tools without exposing full names/emails universally.

### 17.2. Behaviors That Must Alert or Trigger Review

- Staff outside the case repeatedly trying to open evidence.
- Broad export permissions granted right before bulk downloads.
- Share links generated for unapproved groups or domains.
- Bulk case downloads inconsistent with registered investigative purpose.
- Retention/hold/ACL changes while an incident remains open.
- Case access audits going unusually silent.
- Break-glass account usage without a matching incident/approval.
- Former team members retaining access to old cases.

Baselines and context matter: Forensics may legitimately run large exports; do not assume every bulk export is malicious. Even so, unapproved access to sensitive data warrants Security/Privacy triage.

## 18. Redaction, Excerpts, and Managing Personal Data

Internal investigations can involve IPs, user IDs, customer names, or transaction payloads. For broader sharing, generate **minimum-necessary derived artifacts** while locking originals in restricted vaults.

### 18.1. Three Steps of Verifiable Redaction

1. **Define purpose and recipients:** what information do viewers actually need to decide, act, or communicate?
2. **Create a protected derivative:** mask sensitive fields by type without altering the original; tag source evidence ID and redaction version/policy.
3. **Verify and approve:** an authorized reviewer confirms no leaks remain in metadata, hidden layers, attachments, filenames, thumbnails, or excerpt text; log export/recipient audits.

**Drawing black boxes over images/PDFs does not necessarily erase underlying text.** Use tested redaction tools prior to release. Systems must treat working files and redacted outputs as **separate artifacts** with distinct references.

### 18.2. Pre/Post-Processing Example

```text
RAW (stored strictly in access-controlled vault):
  user_email = [sensitive-original]
  customer_order_id = [sensitive-original]
  actor_ref = principal-742
  action = read_order
  outcome = denied

REDACTED (for IC/Ops when appropriate):
  customer_ref = restricted-customer-reference
  order_ref = restricted-order-reference
  actor_class = privileged_service_principal
  action = read_order
  outcome = denied
  evidence_ref = EVD-2026-042
```

The raw sample intentionally avoids real personal data. In production, reference substitution must let authorized teams resolve entities under control while preventing unauthorized viewers from easily inferring originals.

### 18.3. Data Minimization Differs from Destroying Evidence

Never delete or alter raw evidence simply to shrink sharing risk; instead **restrict access, encrypt, manage retention, and produce derivatives**. If logs accidentally captured a live secret, Security must evaluate **rotating/revoking** alongside protecting the artifact—never paste the secret elsewhere for checking.

## 19. Retention, Legal Holds, Data Deletion, and Related Obligations

Evidence retention needs and personal data deletion obligations can intersect. No single legal rule applies to all organizations.

### 19.1. Policies Needed by Type and Purpose

| Data Type | Decisions Needed |
| --- | --- |
| Operational logs | Retention for monitoring, troubleshooting, security detection |
| Security audits | Protection duration sufficient for behavioral review and obligations |
| Preserved evidence | Retention tied to incident/case and approved hold mechanics |
| Working copies | Short TTLs, owners, and secure disposal once no longer needed |
| Derived/redacted reports | Classification, recipients, and release history |
| Legal hold material | Authority to issue/lift holds and decision audits |
| Third-party reports | Contracts, ownership, data partitioning, and deletion/transfer |
| Backups | Retention, restoration isolation, and data held inside backups |

**Never invent "keep logs 90 days" or "delete right after the incident" as universal rules.** Durations depend on data, contracts, industry, law, and policy; Privacy/Legal/Records Management govern where applicable.

### 19.2. Placing/Lifting Preservation Holds

1. Clear case justification/authority and target data scope.
2. Designated approver, custodian, and storage system.
3. Record scope, sources, timestamps, and expected retention/disposal.
4. Apply targeted holds; verify enforcement and edit restrictions.
5. Review periodically to avoid baseless indefinite retention.
6. When eligible, lift via documented decision, disposing of originals and copies per policy.
7. Audit the entire lifecycle, including admin changes.

Never let a disk-cleanup request during an outage silently delete held evidence.

## 20. Separating Security IR, SRE, and Communications Rights in Incident Command

Major incidents often split into three streams:

- **Security/Forensics:** view and analyze raw evidence, confirm intrusion signs, data scope, chain of custody.
- **Operations/Domain:** view telemetry and suitable aggregated/reconciled data to restore SLOs and correctness.
- **Communications/Support:** receive approved summaries for messaging without default access to sensitive logs.

### 20.1. Sharing Flow Diagram

```mermaid
flowchart TD
    A[Raw logs / cloud audits / restricted evidence] --> B[Evidence vault + chain of custody]
    B --> C[Security / Forensics analysis]
    C --> D[Verified findings + uncertainty]
    D --> E[Incident Commander coordination]
    E --> F[Operations action plan: sanitized details]
    E --> G[Communications draft: approved claims]
    B -. Need-to-know, audited .-> H[Data/Privacy/Legal access]
    F --> I[Service validation and data reconciliation]
    G --> J[Customer/partner updates after approval]
```

Communication workflows must **not** flow straight from raw dumps to status pages. Keep verified facts, confidence, and scope accurate without stalling known availability updates simply because forensics continues.

### 20.2. Case Access Request Template

```text
Request ID: CASE-ACCESS-024
Incident: SEC-2026-018
Requestor role: payments-sre-lead
Purpose: verify callback failures post-containment
Requested scope: sanitized provider auth events, 02:00–03:00Z
Excluded: customer PII, session tokens, raw payment payloads
Duration: end of response shift; review if extended
Approval: Security case owner per policy
Access mode: read-only restricted view
Audit: view and export events required
Alternative: link to redacted summary if sufficient
```

Approvers may deny raw access while supplying **excerpts sufficient for the task**. Effectiveness never requires granting the broadest privilege.

## 21. Containment Before Preservation Completes: Minimizing Errors

### 21.1. Two Opposite Mistakes

- **Waiting to capture every piece of evidence before blocking severe risk:** expands data leakage or sabotage.
- **Deleting/rebuilding every asset on an alert:** destroys evidence, deepens outages, and leaves control-plane permissions untouched.

Conditional decision flow:

```mermaid
flowchart TD
    A[Security suspicion + evidence-loss risk] --> B[Assess current risk and confidence]
    B --> C{Harmful behavior ongoing with high impact?}
    C -- Yes --> D[Emergency containment per authority; keep feasible evidence without dangerous delay]
    C -- Unclear/no --> E[Check independent sources; collect key evidence per playbook]
    D --> F[Log decision + potentially lost evidence limits]
    E --> G[Scoped containment decision and recovery plan]
    F --> H[Monitor effectiveness + service impact]
    G --> H
    H --> I[Security validation + service validation + evidence status]
    I --> J[IC updates/closes or assigns follow-ups per policy]
```

### 21.2. Decision Log Template

```text
Decision ID: DEC-SEC-014
Time (UTC): [timestamp]
Observed evidence: [refs + confidence]
Threat: [what can continue, impact if waiting]
Options:
  A. Containment immediately
  B. Preserve limited volatile evidence first, then contain
  C. Narrower containment + concurrent evidence collection
Decision: [option + rationale]
Authority: [Security Lead / IC / change owner per policy]
Executor: [role]
Evidence preserved: [IDs, time ranges]
Evidence potentially lost: [specific types and limitations]
Customer/data impact: [SLIs, queues, integrity, deadlines]
Verification: [security effectiveness, logging coverage, user outcomes]
Review/next action: [owner + time]
```

When harm is active, avoid paper bureaucracy that delays reaction. Policies may permit **minimum logging at execution time**, completing full records afterward with audits—yet never "retroactively approve" pretending prior sign-off existed.

## 22. Protecting Evidence Across Cloud, Kubernetes, and CI/CD Incidents

### 22.1. Cloud IAM and Control Plane

In identity-abuse incidents:

- Log actors, actions, resources, outcomes, timestamps, sources, session/credential refs **without secret values**.
- Preserve audits of policy edits, assume-roles, credential minting, and logging settings.
- Keep clear account/region/time scopes and monitor ingestion lag.
- Check the suspect principal's permissions against **log vaults and retention settings**.
- If immediate revocation is needed, record current permissions/audits when safe and check equivalent sessions/paths afterward.
- Corroborate with cloud/provider audits or isolated sources.

Disabling an access key **does not prove** issued sessions or secondary keys expired. Security IR procedures must follow provider semantics.

### 22.2. Kubernetes and Containers

Running `kubectl delete pod` wipes ephemeral filesystems and connection/process state; controllers spin up new pods from existing images/secrets. Never assume it clears IAM roles or security root causes.

Prior to destructive actions when safe:

- Security/Forensics define captures per playbook.
- Platform owners list pod/node/namespace, image digests, service accounts, volumes, and audit refs.
- SRE outlines queues, in-flight requests, idempotency, and user impact.
- IC/SIL approve timing and scope of isolate/restart.
- Verify replacement pools use **trusted artifacts, identities, and configs**; confirm audits still ship.

Never run unauthorized forensic tools in production clusters; memory or disk imaging can alter states and capture out-of-scope sensitive data.

### 22.3. CI/CD and Artifact Provenance

Retain metadata linking **commit → approval → build → artifact/digest → deploy**, plus runner identities and workflow edits. Never rebuild on suspect runners assuming outputs are clean. When pausing CI/CD due to risk, evaluate impacts on **emergency patch paths** and keep controlled options open.

### 22.4. Databases and Business Reconciliation

Unauthorized `UPDATE` events may signify an integrity incident. Before restoring/replaying:

- Data owner picks source of truth and cutoff/watermark.
- Preserve current state and evidence paths per policy.
- Check valid transactions generated after the backup point.
- Identify transaction IDs, idempotency, and data relations.
- Never flush queues or delete DLQs just to clean dashboards.
- Restore into verified trusted targets where feasible under approved decisions.

Backup hashes confirm bytes haven't changed, **never that backup contents were originally valid**.

## 23. Remote Case Access and Third-Party Sharing

Vendors or partners may hold critical logs. Casual emailing or ad-hoc uploads expose data and break chain of custody.

### 23.1. Pre-Sharing Checklist

1. **Specific purpose:** which logs do they need to verify what?
2. **Authorization:** contracts, data processing terms, Security/Legal/Privacy approvals as needed.
3. **Scope:** account/tenant/time range and sanitized data.
4. **Channel:** approved transfer portal, recipient auth, encryption, and access controls.
5. **Version:** original or redacted derivative; metadata and source references.
6. **Integrity:** digests/verification checks where fit, export audits.
7. **Retention/disposition:** how long recipients hold data, disposal rules, onward sharing bans.
8. **Return to case:** partner responses also need sources, timestamps, confidence, and proper storage.

Never send live secrets for partners to "test again" unless formal workflows strictly demand it over secure channels; usually **key identifiers, request IDs, and audit metadata** are safer.

### 23.2. Partner Sources and Clock Skew

A partner might report an event at 10:00 in another timezone, send a report at 10:30, and your team receives it at 10:35. Keep both partner-reported event time and trustworthy receipt time, avoiding treating an unverified clock as second-accurate. Log source SLAs and partner-side limitations.

## 24. Combining Evidence and Incident Status Without Leaking Investigation Details

Security Incident Lead may still be confirming unauthorized data reads while Ops already knows payment callbacks lag and must update users. Both tracks proceed in parallel.

### 24.1. Internal Template

```text
Incident ID: SEC-... / INC-...
Detected at: [UTC + actionable source]
Security state: [suspected / contained / investigation ongoing]
Service state: [degraded / mitigating / recovered]
Evidence state: [preservation in progress / secured / missing sources]

OBSERVED
- [Actions, outcomes, time ranges, and evidence references]
- [Verified SLI/domain impact]

SUSPECTED / UNKNOWN
- [Unverified actor/credential/data scope]
- [Missing logs, clock skew, audit lag]

DECISIONS
- [Containment/recovery actions, authority, timestamps]
- [Evidence access/restrictions and owner]

NEXT
- Security: [verification + deadline]
- Ops/Data: [SLIs, reconciliation + deadline]
- Evidence: [collection/access audit + deadline]
- Comms: [approved update time and channel]
```

### 24.2. External Notifications

Public updates must focus on **verified impacts and guidance**, approved by authorized leaders. Never disclose raw audits, sensitive IOCs, suspect names, PII, or claim "no data affected" prematurely. If notification obligations apply under data classes or laws, involve Privacy/Legal and timestamp decisions.

## 25. Measuring Evidence Protection and Case Access Effectiveness

Metrics must never incentivize teams to "hoard as much data as possible." Evaluate relevance, authorization, cost, and risk.

| Metric | Meaning | Limitations |
| --- | --- | --- |
| **Expected-source coverage** | Share of inventoried audit sources actively collecting | Does not prove every event payload is right |
| **Ingestion freshness** | Slowest event and ingestion lag | Averages hide single broken regions |
| **Evidence preservation coverage** | Required sources for investigative questions retained | Does not guarantee complete investigation scope |
| **Integrity verification rate** | Copies with checked digests/integrity mechanisms | Hashes do not validate pre-collection sources |
| **Access-review completeness** | Cases holding valid membership with reviews and expiries | Paper reviews cannot substitute for enforcement |
| **Unauthorized access attempts** | Blocked/investigated case access attempts | Single hit may be role confusion, not malice |
| **Export traceability** | Exports/shares carrying references, approvals, and recipients | Does not guarantee recipient handling absent contracts |
| **Time to relevant evidence** | From triage to analyst holding needed evidence | Speed does not equal right scope |
| **Restoration validation** | Passed audit/archive/ACL recovery drills | DR drills must reflect real failure domains |
| **Retention exceptions** | Unowned or unreviewed holds/exceptions | Not every hold should auto-expire |

### 25.1. Multi-Source Coverage Example

A service has 12 mandatory inventoried audit sources. Over a 15-minute check:

- 9 sources ship fresh data meeting freshness thresholds.
- 2 sources show heartbeats yet suffer excessive ingestion lag.
- 1 source lacks both logs and heartbeats.

Defining "meets freshness" as usable, coverage equals:

\[
\mathrm{Fresh\ coverage} = \frac{9}{12} \times 100\% = 75\%.
\]

**75% does not mean 75% of security events were captured.** One of the 3 failing sources might cover the most sensitive account. Report **which sources are missing, per-source risk, owners, drop timestamps, and independent checks**, not just an aggregate percentage.

### 25.2. Do Not Use KPIs That Pressure Early Deletion

A "cases closed" KPI can pressure teams to ignore blind spots or slash retention. Likewise, demanding full payload logging risks leaks. The aim is **decision-grade evidence, properly protected and responsibly governed**.

## 26. Case Study A: Cloud Logs Vanish During Suspected Unauthorized Access

### 26.1. Hypothetical Background

A platform uses cloud IAM for resources and data exports. Cloud audits ship to a central SIEM; security dashboards show only ingested events. A privileged principal reads secret metadata, then audits from one account go quiet. User APIs remain green.

**All data and milestones below are hypothetical for training.**

| UTC Milestone | Signal | Response Approach |
| --- | --- | --- |
| **09:00** | Cloud audits flow steadily from 4 accounts / 2 regions | Baseline expected-source inventory |
| **09:04** | Principal edits trust policy outside known approvals | Security triage; do not assert compromise |
| **09:06** | Secret metadata read from out-of-inventory runtime | Strengthens suspicion; cross-check issuer |
| **09:08** | SIEM receives last event from account C | Unclear if logging stopped at source or pipeline |
| **09:11** | Watchdog alerts account C lacks fresh audits | Mark visibility degraded, not green |
| **09:13** | Security on-call ACKs, pages SRE/Cloud owner and IC | Parallel security and observability streams |
| **09:16** | Cloud control plane shows logging configuration changed | Distinguish authorized vs unauthorized action |
| **09:18** | Forensics selects exports to preserve in isolated vault | Do not wipe/alter pre-assessment config if safe |
| **09:21** | SIL approves scoped permission containment | Protect against ongoing activity |
| **09:25** | Cloud/SRE restore logging path via approved change | Verify source-to-receiver and alerting |
| **09:36** | Alternate audit source confirms extra IAM events | Append to timeline; do not assume all events captured |
| **10:00** | Preserved evidence from available sources; 09:08–09:25 gap logged | Scope investigation limitations during gap |
| **10:30** | Verify fresh account C audits and evidence-vault ACLs | Security/Observability verification |
| **Later** | Review data/credential scope and impact | Never close solely because SIEM logs resumed |

### 26.2. Common Mistakes

- Interpreting "no alerts" on dashboards as safe.
- Checking one account/region and missing silent sources.
- Restarting collectors and **overwriting timelines** without preserving pre-change configs/audits.
- Dumping raw logs into team chats so "everyone can look."
- Blaming logging engineers before establishing mechanisms, permissions, and change causes.

### 26.3. Good Practice

1. Record **detection time**, last-known-good, first-missing, and source scope.
2. Classify log gaps as **unknown** for activity inside that window.
3. Security contains by risk and authority while SRE troubleshoots pipeline loss.
4. Capture existing evidence via approved methods, logging manifests and ACLs.
5. Corroborate via independent sources like IdP/provider/partner/domain logs where available.
6. Restore collectors without silently editing recorded events.
7. Maintain separate states for security risk, telemetry recovery, and data scope.
8. Post-incident improvements: source inventories, privileged audit-change detection, isolated log storage outside production accounts, and drills.

## 27. Case Study B: Rushed Restart Risking Volatile Evidence Loss

### 27.1. Hypothetical Background

A payment callback worker suddenly triggers runtime alerts and strange network traffic. Queue lag rises. SRE moves to kill the pod so fresh replicas take over; Security wants volatile state preserved. 120 operations remain in-flight without final states.

| UTC Milestone | Event | Decision to Record |
| --- | --- | --- |
| **14:00** | Baseline callback completion meets target | Normal-state evidence |
| **14:05** | Runtime alert on worker W-2 | Suspicion, insufficient for attack conclusion |
| **14:07** | Queue age climbs; 120 ops tied to W-2 | Potential user/data impact |
| **14:09** | SRE and Security receive signals | Assign Ops/SIL/Evidence Lead |
| **14:12** | Forensics specifies evidence to keep; Ops details pod-kill impact | Decision sync checkpoint |
| **14:14** | Security assesses ongoing activity risk | May prioritize emergency containment |
| **14:16** | IC/SIL/Ops select authorized measure, logging scope and at-risk evidence | Do not stall for forensics under high risk |
| **14:21** | Recovery pool built from verified trusted artifacts/identities | Do not reuse suspect config |
| **14:29** | Synthetic callbacks pass; queue retains backlog | Service impact easing, not cleared |
| **14:48** | Reconcile 120 operations by business ID | Check duplicates/missing/pending |
| **15:10** | Security confirms no new suspect activity in scope and sufficient audits | Continue historical scoping |

### 27.2. No Absolute Fixed Order

**Option A — Stop immediately:** may be required when credible ongoing harm is high; accept volatile loss while saving feasible logs/evidence, auditing decisions, and reconciling impacts.

**Option B — Wait for volatile evidence:** sensible when risk is already constrained, collection is brief, and harm does not escalate. Never keep hazardous workloads running indefinitely just for extra data.

**Option C — Scoped containment plus parallel recovery:** Security curbs harmful capabilities; Forensics captures via approved methods if safe; SRE shifts traffic to a trusted pool and reconciles. Controls must be proven **effective**, not merely named commands.

### 27.3. Lessons From the Case

- Volatile runtime evidence and business transaction records do not substitute for one another.
- One action can cut risk while causing side effects; document both.
- Empty queues do not prove zero lost or duplicated transactions.
- `Ready` pod status does not prove permissions/artifacts are safe.
- Postmortems judge decisions by **information available at the time**, never hindsight from post-investigation facts.
- Customer outages can close before security investigations finish, provided case owners and access policies stay intact.

## 28. Case Study C: Case Excerpt Leaks Multi-Tenant Data

### 28.1. Hypothetical Background

Communications needs preliminary numbers for customer replies. An analyst exports raw audit logs using a production-wide query instead of filtering to the affected tenant, posting the file into an incident chat containing support, partners, and non-IR staff.

The export contains customer identifiers and access metadata. The initial security investigation may be valid, yet **response activity created a new out-of-scope data disclosure event**.

### 28.2. Appropriate Response

1. **Stop propagation:** do not forward or re-upload the file to ask who viewed it.
2. Report unintended sharing to Security/Privacy/IC per workflow; determine who had view/download access.
3. Retain export audit events, file references, data scope, and timestamps; restrict file access per policy without destroying related evidence.
4. Where link/permission revocation or recipient copy handling is needed, follow data-owner workflows and log decisions.
5. Supply a fit-for-purpose **summary/redacted derivative** so ops/comms are not starved of needed facts.
6. Review notifications/obligations with Privacy/Legal as relevant.
7. Feed into postmortem: default export scoping, redaction workflows, DLP, access reviews, approval gates, and drills.

**Lesson:** protecting records is not just defending against adversaries; it prevents **accidental spread during response itself**.

## 29. Exercise: Preserving Evidence in the First 20 Minutes

### 29.1. Hypothetical Inputs

A ticketing service uses three cloud audit sources, two IdPs, one app logging system, one queue, and one case workspace. Observations in UTC:

| ID | Source | Event Time | Received Time | Content |
| --- | --- | --- | --- | --- |
| A | Cloud audit account-A | 10:02 | 10:02:12 | Unfamiliar principal modified object-storage read role |
| B | IdP | 10:03 | 10:03:02 | New session minted for related principal |
| C | Cloud audit account-B | 10:04 | 10:11 | Event arrived late due to ingest queue |
| D | Cloud audit account-C | 10:05 | **Not received** | Expected heartbeat silent since 10:05 |
| E | App logs | 10:07 | 10:07:04 | Sensitive data export counts spiked |
| F | Ticket | User says bugs since ~17:00 Vietnam time | 10:09 | Customer reports seeing unauthorized data |
| G | Security alert | 10:10 | 10:10 | Page reaches security on-call |
| H | SRE action proposal | 10:12 | 10:12 | Restart log collector and roll back application |
| I | Communications request | 10:13 | 10:13 | Wants raw logs to notify customers |
| J | Security IR | 10:15 | 10:15 | Confirms ongoing access risk; weighing containment |

Assume policy defines `detected_at` as when the response line receives an **actionable signal**—here, the 10:10 Security alert; earlier events had occurred without yet hitting on-call.

**Tasks:**

1. Identify `detected_at`, source, and why 10:02 is not the organizational detection time.
2. Build a **presence/freshness/completeness** table for audit sources, highlighting `account-C`'s blind spot.
3. List evidence items to retain pre-restart/rollback **if safe**, plus what cannot stall urgent containment.
4. Draft a minimum manifest for cloud exports with time window, source, collector, integrity, storage, and limitations.
5. Design a **read / export / change retention** matrix for Security, Forensics, SRE, Communications, and Data Owner.
6. Handle Communications' request without distributing raw logs broadly.
7. Identify two pipeline protections if the suspect principal holds log-deletion rights at source.
8. Explain why a hash of the export does not prove `account-C` was fully captured.
9. Write an IC update separating observed/suspected/unknown, containment, and service impact.
10. Propose four action items and one verifiable tabletop drill.

### 29.2. Suggested Solutions

**Question 1:** `detected_at = 10:10Z`, sourced from the security alert per policy. 10:02 was source event time before any evidence hit response on-call. If support or another channel actually paged earlier, use that audited time; never backdate arbitrarily.

**Question 2:** `account-A` delivers on cadence; `account-B` lags 7 minutes; `account-C` lost heartbeats since 10:05. Track expected inventory, last-known-good, ingest lag, and external verification. For `account-C`, never equate "no logs" with "no access."

**Question 3:** Preserve cloud/IdP audits, IAM role diffs, secret/store access records, collector health/configs, app authorization logs, queue/domain events, CI/deploy refs, and operational decisions per authorized forensic playbooks. If Security assesses ongoing sensitive access, authorized containment takes priority; log potentially lost evidence if forced to change immediately.

**Question 4:** Manifest holds evidence ID, incident ID, account/region, event window, source record, received/collected times, method, collection authority, original ref, digest/integrity checks, restricted ACL, limitations, and custody events. Keep tokens/PII out of broad manifests.

**Question 5:** Security/Forensics read raw within scope; SRE reads sanitized summaries/logs as needed; Comms reads approved text only; Data Owner views classified relevant slices. Exports need separate approval and audits; retention/hold edits require dedicated privilege, never defaulted to readers.

**Question 6:** Decline pasting raw logs into chat; generate a redacted summary/derivative carrying evidence references, verified facts, confidence levels, affected user classes, and approver. Originals remain in the restricted vault.

**Question 7:** Isolate archive accounts/permissions from suspect principals, ship audits near-real-time where fit, enforce immutable retention, separate roles, run expected-source watchdogs, and maintain independent pipeline/access audits.

**Question 8:** Hashes verify bytes of the **collected copy**, not missing data from `account-C`. Coverage metadata and independent source checks are required; mark the gap explicitly.

**Question 9 — Sample Status:**

```text
Incident: SEC-...; Detected 10:10Z via security alert.
Observed: role change account-A, IdP session event, app export spike;
account-B audit delayed, account-C heartbeat missing since 10:05.
Suspected: unauthorized data access; full actor and accessed data
not yet verified.
Risk: confidentiality; incomplete audit coverage.
Security: SIL deciding scoped containment by risk level.
Ops: assessing data impact, user flows, and proposed restarts.
Evidence: available sources preserved per playbook; account-C is a gap.
Access: Communications receiving approved summary, no raw logs.
Next: verify independent audits, effective access, data outcomes; UTC update.
```

**Question 10:** Partition audit archive rights, monitor per-account expected-source coverage, establish redaction/approval workflows, drill "security incident + collector down + comms asks for raw export," and verify real deny/allow, custody, and provider log freshness. Every action item needs owner/deadline/acceptance test.

### 29.3. Grading Rubric

| Competency | Needs Improvement | Meets Expectations |
| --- | --- | --- |
| Timestamps | Uses earliest timestamp as detection | Separates event, ingest, detection, collection |
| Evidence | Pastes raw logs in chat, lacks sources | Manifest, references, custody, integrity, access controls |
| Completeness | No-data interpreted as safe | Logs gaps/unknowns and checks independently |
| Security action | Always waits for forensics or always restarts | Conditional, authorized decisions logging trade-offs |
| Least privilege | Everyone in incident views every file | Need-to-know, redacted derivatives, export audits |
| Communications | Claims breach/no-breach from single alert | Separates observed/suspected/unknown with approvals |
| Recovery | Collector back up = done | Audit coverage, SLIs, data integrity, residuals |
| Postmortem | Blames individuals | Improves controls, runbooks, and tested drills |

## 30. Runbook: Protecting Evidence and Case Access Permissions

```text
TRIGGER
- Security incident suspecting intrusion, IAM abuse, or broken data access.
- Risk of logs/audits being tampered, lost, or collectors failing mid-incident.
- Operations about to restart/delete/rollback/restore suspect resources.
- Someone needs to access/export/share records holding sensitive data.

INTAKE
1. Log incident/case ID, source, event_time, received_at, detected_at.
2. Separate observed, suspected, confirmed, unknown.
3. Identify resources, principals, scope, data classification.
4. Page Security IR/Evidence Lead and Ops/IC per severity policy.

PRESERVATION ASSESSMENT
5. Check current risk: ongoing activity and harm if waiting.
6. Inventory volatile evidence, logs, IAM, CI, DB/queues, partner sources.
7. Check expected sources: presence, freshness, completeness.
8. Log limitations/clock skew and independent corroborating sources.
9. Pick approved collection methods ensuring no dangerous containment delay.

COLLECT & PROTECT
10. Collect under authority; generate evidence IDs and source references.
11. Record time ranges, tool/method, role, collected_at, and limitations.
12. Store originals tamper-protected with proper permissions/retention.
13. Create integrity records and source-linked working copies.
14. Log access/exports/transfers; never paste secrets/PII in chats.

ACCESS GOVERNANCE
15. Classify case summaries, raw evidence, and legal/privacy material.
16. Grant right group/role/case access with least privilege and MFA.
17. Gate exports/shares via separate approval; use redacted outputs when sufficient.
18. Use break-glass per policy with audits, timeboxes, and revocation afterward.
19. Block retention/hold edits lacking explicit authority.

CONTAIN & RECOVER
20. SIL/IC/Ops decide containment by risk and impact.
21. Log production changes, at-risk evidence, and owners.
22. Restore collectors/routing and verify audit source coverage.
23. Verify service SLIs, synthetics, correctness, backlogs, and residuals.
24. Security checks risk in scope; data owner verifies data.

CLOSE / FOLLOW-UP
25. Finalize manifests, custody, limitations, and case access reviews.
26. Record security contained, service restored, residual cleared separately.
27. Retain/dispose per authorized retention/holds; review copies.
28. Approved communications and blameless postmortem.
29. Assign owners, deadlines, acceptance tests for gaps, and DR drills.
```

## 31. Operational Readiness Checklist

- [ ] Inventory and owners cover audit/IdP/cloud/Kubernetes/CI/DB/network/app/partner sources.
- [ ] Clear definitions separate raw events, evidence, working copies, incident timelines, case files, and postmortems.
- [ ] Timestamps include UTC/offset, source clock, received_at, collected_at, and skew limits.
- [ ] Expected-source monitoring spans accounts/regions/tenants; no-data never equals zero.
- [ ] Alerts exist for ingestion lag, dropped events, queue backlogs, and source heartbeats.
- [ ] Audits route to isolated trust boundaries where appropriate.
- [ ] Integrity/tamper detection, preservation manifests, and chain of custody exist.
- [ ] Real backup/immutability retention tested, not merely config labels.
- [ ] Inventory identifies volatile sources lost during restarts/redeploys/terminations.
- [ ] SRE knows when to call Security/Forensics before destructive actions if safe.
- [ ] Emergency containment authority prevents dangerous delays during severe risk.
- [ ] Case records classified by sensitivity and purpose.
- [ ] Case-specific least privilege, MFA, and grant/review/revoke workflows exist.
- [ ] View, export/share, and retention/ACL edit rights are separated.
- [ ] Case accesses and denied attempts are suitably audited.
- [ ] Break-glass uses individual identity/approval/audit/timebox, never vague shared accounts.
- [ ] Verifiable redaction workflows protect originals, emit derivatives, and link sources.
- [ ] Secrets, tokens, customer payloads, and dumps banned from broad chats/tickets.
- [ ] Policy governs retention/holds, release authority, and copy disposal.
- [ ] Backup comms channels exist if IdP/email/chat are suspected untrusted.
- [ ] IC status templates separate observed, suspected, unknown, service/security/evidence states.
- [ ] Privacy/Legal and Communications know their authority and engagement triggers.
- [ ] Partner/vendor access scoped by purpose/scope with transfer audits.
- [ ] Security recovery verifies permissions, audit sources, and evidence-gap scope.
- [ ] Service recovery verifies SLIs, synthetics, data correctness, queues, and pending transactions.
- [ ] Blameless postmortem records store action items with owners/deadlines/acceptance tests.
- [ ] Drilled collector outage mid-incident, pre-restart volatile evidence, and accidental raw file sharing.

## 32. Key Takeaways

**Evidence, logs, and case files are useful only when complete within known scope, backed by verifiable provenance and integrity, and accessed solely by the right people for the right purpose.** A hash verifies only the collected copy, not that every action was logged; a quiet dashboard may indicate lost telemetry; a raw export pasted in chat can spawn a fresh data incident mid-response. Security Incident Lead and Evidence Lead set preservation and access requirements; SRE safeguards pipelines, operations, and data; Incident Command aligns containment, recovery, and communications. During ongoing harmful threats, **authorized emergency containment may take priority over full evidence capture**, yet potentially lost evidence and rationale must be recorded. Protect originals, work on copies, share via redacted derivatives, audit all views/exports, and re-verify log pipelines after recovery. Close incidents once risks are governed, services and data are verified, blind spots and residuals have owners, and blameless postmortems drive concrete runbook and drill improvements.
