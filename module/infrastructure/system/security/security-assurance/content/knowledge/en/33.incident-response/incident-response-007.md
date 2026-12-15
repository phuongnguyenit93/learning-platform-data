# Evidence Preservation: Preserving Evidence in Incident Response

## Learning Objectives

After this lesson, learners can:

1. Explain what **evidence preservation** is and its role in **incident response** and **security assurance**.
2. Distinguish source data, acquired copies, working copies, analysis outputs, hypotheses, and investigative conclusions.
3. Choose collection timing, ordering, and methods suited to evidence volatility, containment needs, and authority limits.
4. Establish **chain of custody**, record provenance, protect integrity, and verify evidence across handoffs.
5. Apply preservation principles across endpoints, servers, IAM, cloud, Kubernetes, applications, networks, and third-party services.
6. Design tests and audit evidence proving preservation procedures operate continuously, while documenting gaps and residual risks.

## 1. Evidence Preservation and the Problem It Solves

**Evidence preservation** is the process of identifying, collecting, recording, storing, and protecting data potentially relevant to an incident so investigators can verify its **provenance, integrity, timing, scope, and handling history**.

During an incident, data changes or disappears rapidly: processes exit, RAM is overwritten, containers respawn, log rotation runs, accounts are revoked, VMs are terminated, or SaaS service retention expires. Without timely preservation, responders may restore services yet lack sufficient data to explain what happened and which assets were affected.

In the **SECURITY_SECURITY_ASSURANCE** module, evidence preservation underpins evidence-based security evaluation—from risk analysis and security controls to testing, auditing, response, and remediation. A statement such as "no unauthorized data access observed" is credible only when log scope, collection method, timeframe, completeness, and blind spots are explicitly documented.

### 1.1. Evidence Serves Three Objectives

- **Technical investigation:** reconstruct event sequences, identify actors, privileges, actions, assets, and impacts.
- **Response execution:** select containment, eradication, recovery, and post-remediation checks using sufficiently trustworthy data.
- **Assurance and audit:** enable independent reviewers to evaluate conclusions, control effectiveness, process weaknesses, and finding remediation.

Evidentiary rules for legal purposes can vary across jurisdictions and proceedings. When an incident involves litigation, notification obligations, or regulatory demands, coordinate with legal counsel and authorized forensic specialists.

### 1.2. Key Concepts

| Concept | Meaning | Example |
|---|---|---|
| **Source / original** | The object or system where data exists or originates. | Physical disk, audit API, node, logging service. |
| **Potential evidence** | Data possibly relevant whose investigative value is not yet established. | Raw event for a single IAM modification. |
| **Acquired copy** | A copy collected via a documented method. | Disk image, JSONL export, memory dump. |
| **Working copy** | Copy used for analysis, filtering, extraction, normalization, or redaction. | Correlated timeline built from multiple log files. |
| **Provenance** | Metadata showing where data came from and which steps it passed through. | Account, cluster, collector, API export, parser version. |
| **Chain of custody** | Record tracking who held, accessed, transferred, or altered preservation custody. | Handoff log and repository access audit. |
| **Integrity verification** | Checking preserved evidence bytes remain unchanged aside from documented transforms. | SHA-256 hash before and after transfer. |
| **Finding** | Conclusion substantiated by artifacts. | Principal P created role binding B at 10:03 UTC. |
| **Hypothesis** | Explanation requiring further evidence to confirm or refute. | Principal P may be compromised. |

**Do not equate events, evidence, and conclusions.** An audit record saying "principal P read object X" does not prove P's owner personally acted; a flow log showing "outbound connection" does not confirm which bytes were transferred out.

## 2. Principles of Evidence Preservation

| Principle | Assurance Question | How to Ensure |
|---|---|---|
| **Authenticity / provenance** | Which system emitted the artifact, via what method and identity? | Source, asset ID, collector, API/export, timestamps, tool/version. |
| **Integrity** | Was content modified post-acquisition? | Hashes, write controls, versioning/immutable storage where suitable, re-checks. |
| **Completeness** | Are required timeframes, assets, and data complete? | Collection manifests, record count checks, pagination, error and gap reports. |
| **Traceability** | Who did what to the evidence, when, and why? | Custody records, command logs, access audits, changes/tickets. |
| **Confidentiality** | Are personal data, credentials, and sensitive info exposed? | RBAC, encryption, export limits, data-minimized reporting copies. |
| **Availability** | Can evidence be retrieved and restored when needed? | Retention, backups, restore drills, encryption key checks. |
| **Reproducibility** | Can others re-evaluate the analysis? | Raw copies, hashes, tool versions, queries, rules, and timelines. |

Not every artifact can be collected without touching the source. **Live acquisition** (collecting from a running system) may alter RAM, atime, caches, process states, or logs. The goal is minimizing impact and **documenting known side effects**, rather than claiming zero impact.

### 2.1. What Hashes Do and Do Not Do

Cryptographic hashes such as **SHA-256** compare byte contents of copies. Matching digests provide strong evidence under that algorithm that byte contents are identical.

However, a hash **does not by itself prove** data was accurate at the source: an attacker may alter logs before collection; a collector may drop records; an export may miss paginated pages; a privileged actor could swap both file and hash manifest inside the same store. Thus hashes must pair with trusted sources, documented methods, record counts, access controls, audits, and chain of custody.

Linux example on a copy stored in an authorized vault:

~~~bash
sha256sum acquired-audit.jsonl > acquired-audit.jsonl.sha256
sha256sum -c acquired-audit.jsonl.sha256
~~~

Windows PowerShell example:

~~~powershell
Get-FileHash -LiteralPath '.\acquired-audit.jsonl' -Algorithm SHA256
~~~

Also record timestamp, filename, size, storage location, executor identity, and result. Extracting, changing encoding, converting newlines, or normalizing JSON changes bytes; derived artifacts must have their **own hashes** linked back to the original. Do not treat cloud object ETags as SHA-256 by default: ETags may use different calculations, especially for multipart uploads.

## 3. Prioritizing by Volatility and Risk Level

**Order of volatility** prioritizes fragile data, yet is not a rigid order for every incident. Urgent containment may need to execute before full RAM capture if waiting lets customer data be stolen or systems destroyed.

| Evidence | Loss Risk | Handling Direction |
|---|---|---|
| RAM, process trees, open sockets, session/runtime state. | Very high on shutdown, restart, process termination. | Consider early collection using authorized tools if safe and feasible. |
| Pod/container state, ephemeral storage, unshipped stdout/stderr. | High on pod replacement, node restart, or log rotation. | Snapshot state and pull from central collectors early. |
| Kubernetes Events, DNS caches, connection tables, short-lived metadata. | High per TTL, retention, or runtime activity. | Identify sources, timing, and export feasibility. |
| Host-level OS/application logs. | Can be lost to rotation, overwrite, malware. | Copy/raw export per approved method. |
| Disk images, filesystems, database snapshots. | Can be written/modified; consistency varies. | Snapshot/image, record method, consistency, hashes, and restore checks. |
| Centralized cloud/IAM/SaaS audits. | Depends on retention config, accounts, regions, and APIs. | Place preservation/holds if needed, export raw, verify pagination. |
| Current CI/CD, configs, IAM/RBAC. | State changes rapidly; current state can mask history. | Capture current snapshots alongside change audits and versions/digests. |

### 3.1. Deciding Between Containment and Collection

~~~mermaid
flowchart TD
    A["Suspected incident detected"] --> B["Determine level of ongoing impact"]
    B --> C{"Need to stop damage immediately?"}
    C -->|Yes| D["Contain within authority"]
    C -->|Not yet| E["Collect volatile evidence first"]
    D --> F["Record potentially lost evidence and remaining sources"]
    E --> G["Controlled containment"]
    G --> F
    F --> H["Verify integrity, record custody, and investigate"]
~~~

Containment choices carry different side effects. Blocking an egress connection keeps a machine running while changing traffic; revoking a key ends further observation of sessions using that key; stopping a VM loses RAM and ephemeral disks; deleting a pod erases runtime state and local logs.

A minimum **decision record** includes: incident, ongoing hazard, action intent, options, decision-maker, UTC time, affected systems, expected lost evidence, and alternate sources.

Do not delay urgent protective measures indefinitely merely for a perfect forensic copy. Conversely, avoid arbitrary repairs, reboots, cleanups, or resource deletions when key evidence can be captured without materially increasing risk.

## 4. Preparing Preservation Capability Before Incidents

In incident response, good preparation determines whether evidence exists post-incident. A minimum program requires:

1. **Inventory:** assets, owners, environments, cloud accounts, tenants, clusters, logging sources, and storage locations.
2. **Evidence source map:** which events are generated, completeness, retention, export permissions, snapshot methods, backup sources.
3. **Incident-type playbooks:** identity compromise, malware, data leakage, ransomware, cloud privilege escalation, container compromise.
4. **Permissions and approvals:** who may collect, view, transfer, retain long-term, delete, request from vendors, and place holds.
5. **Verified tools:** collector versions, disk/memory acquisition tools, hashing tools, where operator logs are stored.
6. **Preservation vault:** access controls, encryption, retention, auditing, backups, and write-once/tamper-resistance where needed.
7. **Record templates:** evidence register, chain of custody, acquisition checklist, timelines, and findings.
8. **Drills and reviews:** extracting evidence before retention expires, checking hashes, handoffs, restores, and shift transitions.

### 4.1. Who Is Responsible?

| Role | Responsibility |
|---|---|
| **Incident commander / IR lead** | Set investigative goals, priorities, containment, and resource coordination. |
| **Forensic collector / responder** | Collect per procedure; record timing, tools, states, errors, and hashes. |
| **Evidence custodian** | Maintain vault, custody records, access permissions, retention, and integrity checks. |
| **Platform/cloud/asset owner** | Support source access, snapshots, and config context with proper rights. |
| **Security analyst** | Analyze working copies, state findings and confidence levels. |
| **Legal/privacy/compliance** | Determine preservation duties, data-handling limits, legal holds, and retention end. |
| **Security assurance/audit** | Assess traceability, completeness, independence, and process effectiveness. |

In smaller organizations, one person may wear multiple hats, yet evidence of execution authority and approvals for critical actions must still exist.

## 5. End-to-End Collection and Preservation Workflow

~~~mermaid
flowchart LR
    I["Identify"] --> S["Scope & prioritize"]
    S --> C["Collect / Acquire"]
    C --> V["Validate & hash"]
    V --> P["Preserve & custody"]
    P --> A["Analyze working copy"]
    A --> R["Report & limitations"]
    R --> L["Retain / release / improve"]
~~~

### Step 1 — Establish Scope and Investigative Questions

Assign incident ID, problem description, investigative questions, timeframe, related assets, owners, collection authority, and target sources. Example: "check whether service account `billing-prod` read out-of-scope objects during 09:00–11:00 UTC."

Do not assume every source was collected; lists must specify **mandatory / priority / unobtainable**.

### Step 2 — Prioritize Sources

Classify by lifespan, investigative value, ongoing attack risk, safe collection feasibility, cost, and access rights. Deciding to capture memory before disk or audit logs before network packets needs incident-appropriate rationale.

### Step 3 — Controlled Acquisition

Each acquisition must capture:

- Evidence ID and incident ID.
- Source/asset/tenant/cluster/account, executing person or service principal.
- Collection type: raw export, logical copy, physical image, snapshot, memory acquisition, metadata collection.
- Start/end times; timezone; exact query scope.
- Tool/version, commands or API requests, filters, pagination, results, errors, and retries.
- Size, record count, consistency, and missing segments.
- Any modifications to the source caused by collection itself.

**Raw exports** should be kept as received from the source whenever feasible. Analysis, field filtering, redaction, timezone conversion, or normalization must happen on derived copies.

### Step 4 — Verify and Preserve

Verify collected data is readable, matches scope, includes record counts/manifests, and logs errors. Compute hashes on acquired copies, store protected manifests, and move artifacts into a least-privilege vault. Consider write-once/immutable storage per platform and retention obligations.

Having a hash does not guarantee completeness. If an export fetched only the first page due to API pagination, the hash will still validate an **incomplete export**. Completeness must be checked separately.

### Step 5 — Chain of Custody

Record every handoff, substantive analytical access, storage relocation, or copy handling, noting timestamp, transferor/recipient, purpose, method, and integrity check outcome. Use vault and evidence-management audit logs to strengthen verifiability.

### Step 6 — Analyze and Report

Create working copies linked to acquired copies, recording parsers/tools/versions, queries, filters, correlation methods, and any derived artifacts. In reports, separate **observed events**, **inferences**, **unverified hypotheses**, and **data blind spots**.

### Step 7 — Retain, Remediate, and Close

Finalize retention, owners, legal holds if applicable, access permissions, and review dates. When retention needs end, execute approved release/deletion procedures with audit trails. Never delete evidence automatically the moment systems recover.

## 6. Chain of Custody and Evidence Manifest

A custody record must answer: **who managed which artifact, when, where, for what purpose, and in what state was the artifact upon transfer?**

### 6.1. Illustrative Manifest

~~~json
{
  "incident_id": "INC-2026-042",
  "evidence_id": "EV-0007",
  "source": {
    "system": "cloud-audit",
    "account": "production-example",
    "region": "region-1",
    "time_range_utc": "[2026-11-28T09:00:00Z,2026-11-28T11:30:00Z)"
  },
  "acquisition": {
    "method": "approved-api-export",
    "collector_id": "responder-01",
    "tool_version": "exporter-example-v1",
    "started_at": "2026-11-28T11:41:00Z",
    "completed_at": "2026-11-28T11:44:00Z",
    "record_count": 1842,
    "errors": []
  },
  "artifact": {
    "filename": "EV-0007-raw-audit.jsonl",
    "size_bytes": 542381,
    "hash_algorithm": "SHA-256",
    "digest": "<sha256-computed-at-collection>",
    "storage_reference": "evidence-vault/INC-2026-042/EV-0007"
  },
  "custody_events": [
    {
      "at": "2026-11-28T11:45:00Z",
      "from": "responder-01",
      "to": "evidence-custodian",
      "purpose": "secure-preservation",
      "integrity_result": "matched"
    }
  ]
}
~~~

Identifiers and sizes here are examples. **Digests must be computed from actual artifacts**, never sample values. Manifests containing secrets or user identifiers must be stored under corresponding data classifications.

### 6.2. Additional Scenarios to Record

- **Compressed or converted files:** record hashes of both originals and derivatives, tools, parameters, and operators.
- **Storage relocation:** record old/new locations, mover, timestamp, and before/after integrity checks.
- **Backup restoration:** record backup source, version, restore time, matching hashes, and any errors.
- **Receiving from vendors:** keep tickets, vendor identity, transfer method, scope description, format, and vendor verification limits.
- **Uncollectable data:** record reason, failure time, expected cause, and impact on conclusions.
- **Multi-analyst collaboration:** all analysis uses ID-tagged working copies; never alter acquired copies directly.

## 7. Timestamps, Timezones, and Timeline Quality

Evidence often originates from different clocks. Preserve original values, offsets or timezones, and document uncertainty if source clocks drift.

| Timestamp | Meaning | Do Not Misinterpret As |
|---|---|---|
| **event_time** | When the source recorded the activity. | Not ingestion or export time. |
| **ingested_at** | When the central system received the event. | May lag due to queues, networks, retries. |
| **collected_at** | When the investigator exported the data. | Cannot substitute for when behavior occurred. |
| **snapshot_created_at** | When the platform marked snapshot creation. | Does not automatically guarantee app consistency. |
| **file modified/accessed** | Filesystem-recorded timestamps. | Can change via reads/copies, malware, or restores. |
| **analysis_time** | When analysis tools processed the data. | Not the attack timestamp. |

Example:

~~~text
10:00:00 UTC  Storage audit records GetObject
10:03:15 UTC  SIEM receives audit event
10:04:05 UTC  Rule generates security alert
10:15:40 UTC  Responder exports raw audit
~~~

In this example, **ingestion latency = 195 seconds** and **detection latency = 245 seconds** assuming a reliable shared clock standard. `10:15:40` is evidence export time and must never serve as object access time. If source clocks are skewed or timestamps are client-supplied, record **clock skew and reliability** without overwriting original values.

When timelines show gaps, check for disabled logs, expired retention, disconnected collectors, dropped parser records, uncovered assets, or filtered events. Never read "no logs" as "no action."

## 8. Preserving Evidence Across Environments

### 8.1. Endpoints and Servers

Relevant data groups may include:

- **Volatile:** RAM, process lists/trees, loaded modules, sockets, sessions, DNS caches, service/process states.
- **Host logs:** event logs, auth logs, system journals, EDR telemetry, audits, and monitoring agents.
- **Filesystem:** disk images, changed files, scheduled tasks, registry/autoruns, systemd/cron, file metadata.
- **Identity/context:** users and groups, privileges, logon sessions, remote admin, credential handling metadata.

Linux observation commands, **only with authorization and within approved scope**:

~~~bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
uname -a
ps -eo pid,ppid,user,lstart,args
ss -tunap
findmnt
~~~

In Windows PowerShell:

~~~powershell
Get-Date -Format o
Get-Process | Select-Object Id,ProcessName,Path,StartTime
Get-NetTCPConnection | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess
Get-Service | Select-Object Name,Status,StartType
~~~

These commands yield **runtime observation state at execution time**, not a complete forensic package. They may omit items due to missing privileges, OS differences, or exited processes. Capture stdout/stderr, timestamps, execution privilege, and errors. **Never run tools casually on a suspected compromised host** when doing so increases risk or destroys target state.

Memory dumps can contain passwords, tokens, and PII; capture only per playbook and sensitive data classification. Disk images/snapshots must document **physical vs. logical**, disk/partition scope, consistency, encryption, acquisition tool, write blockers if any, hashes, and read-back results. Taking a snapshot does not capture RAM.

### 8.2. Cloud and IAM

| Source | Information to Retain | Common Traps |
|---|---|---|
| **Control-plane audit** | Actor, action, target, outcome, request ID, account/project, region, raw event. | Pulling only one region or account; missing pagination. |
| **IAM/SSO** | Logins, MFA, sessions, token issue/revoke metadata, role/policy changes. | Confusing display names with immutable principal IDs. |
| **VM/instance** | Instance ID, image, metadata, disks/snapshots, IAM roles, network settings, runtime state if feasible. | Stop/terminate loses RAM/ephemeral storage. |
| **Object storage** | Object/key/version, access audits, bucket policies, ACLs, retention/lifecycle. | Pulling only current version and missing object versions or delete markers. |
| **Cloud network** | Flow logs, firewalls, DNS, NAT/proxies, route changes. | Aggregation, sampling, ingest delays; flow logs are not packet captures. |
| **Managed DB** | Queries/audits, snapshots, role changes, backup/transaction logs. | Snapshots do not guarantee application-consistent state. |
| **SaaS** | Admin activities, file sharing/exports, sign-ins, audit policies, connector health. | Short provider retention or API limits; request holds early. |

When taking disk/cloud snapshots, record ID, account/region, timestamp, encryption/KMS, principals with access, consistency state, related objects, and restore method. For multi-volume resources or active DBs, evaluate application consistency; snapshots taken seconds apart do not necessarily share a transactional point.

**Cloud providers store certain data under a shared responsibility model.** Organizations must know which audit logs require enabling, active retention settings, which principals hold delete rights, and whether account/region coverage answers investigative questions.

### 8.3. Kubernetes and Containers

Containers/pods can be short-lived while desired-state manifests shift constantly. Link **cluster, namespace, pod UID, container ID, node, image digest, service account, RBAC, volumes, and deployment history**.

Sources to consider:

- Kubernetes API audits and admission events.
- Current PodSpecs and historical manifests/commits.
- Container stdout/stderr (current and previous if available), centralized logs.
- Node/container runtime, process/network state, and metrics within allowed scope.
- Kubernetes Events, config changes, RoleBindings/ClusterRoleBindings, ephemeral containers, and `exec` commands.
- Cloud/network flows, namespace labels, NetworkPolicies, CI/CD artifacts, and deployment logs.

Authorized observation export examples:

~~~bash
kubectl --context <context> -n <namespace> get pod <pod> -o json > pod-snapshot.json
kubectl --context <context> -n <namespace> get events -o json > namespace-events.json
kubectl --context <context> -n <namespace> logs <pod> -c <container> --timestamps > container-current.log
kubectl --context <context> -n <namespace> logs <pod> -c <container> --previous --timestamps > container-previous.log
~~~

Placeholders in angle brackets must be replaced with valid values. These are **illustrative commands**, not a complete forensic procedure. Record timestamps, cluster context, RBAC identity, kubectl/client/server versions, and error messages. Depending on timing, previous logs may be gone, Kubernetes Events may have passed TTL, and old pods may be deleted. When `--previous` fails, record **unobtainable**, never concluding the container never ran previously.

Current PodSpec data does not prove the config of a previously deleted pod. Cross-check admission audits, deployment history, image digests, commits, and independent log sources.

Avoid running **`kubectl exec`** directly inside suspected containers without a plan: it can alter state, trigger attacker responses, or mix investigative logs with original behavior.

### 8.4. Network

Sources include DNS, VPN, proxies, WAFs, firewalls, IDS/NDR, flow logs, and packet captures. Caveats:

- IP addresses behind NAT/proxies do not uniquely identify one user.
- TLS obscures payloads; metadata-only packet captures cannot prove transmitted file contents.
- Flow logs are typically aggregated, delayed, or sampled; never use missing events as absolute proof of zero traffic.
- Packet captures can capture passwords, sessions, or personal data; restrict collection, access, and retention.
- When correlating with IdP, endpoints, and cloud, account for clock skew, NAT mappings, request IDs, and session continuity.

### 8.5. Databases and Applications

Collect business events needed to answer questions—e.g., which actor exported a report, which object was read, which role changed, which query succeeded, which data updated. Supporting sources include API gateways, application audits, DB audits, backups, change data capture, transaction logs, CI/CD, and feature flags.

Distinguish **requests** from **outcomes**. Gateway HTTP 200 does not guarantee all expected data returned; a `SELECT` query does not prove network exfiltration. Combine responses, byte counts, business events, authorization, and network context. If logs use pooled accounts, tie true principals via connection or request IDs.

## 9. Protecting Sensitive Data During Forensics

Evidence may contain personal data, customer data, source code, message contents, tokens, secrets, and financial data. Preservation goals never justify unlimited viewing permissions.

Design three zones:

1. **Acquisition vault:** stores raw evidence with restricted access, encryption, retention, auditing, and chain-of-custody workflows.
2. **Analysis workspace:** least-privilege working copies tracking tools, queries, transforms, and links to acquisition IDs.
3. **Reporting package:** excerpts, timelines, conclusions, and data redacted on a need-to-know basis.

If credentials surface in raw artifacts: restrict viewers, report through proper channels, rotate/revoke per containment procedures, record timestamps and investigative impact; never paste secrets into broad-access tickets/chats.

**Redaction applies to derived copies** within authorized bounds, documenting masked fields and rules used. Never edit an acquired copy directly to "sanitize" evidence and then label it original.

Legal holds, retention, and post-incident deletion require **authority, scope, owners, review dates, and audits**. When valid preservation demands arise, coordinate with legal and privacy to resolve conflicts with routine deletion schedules. Do not assume every incident mandates keeping all data forever.

## 10. Practical Scenario: Cloud Access Key Abuse

**Context:** SIEM alerts that an access key was just created for a principal authorized to read invoicing object storage. Multiple `GetObject` events follow. The IR team prepares to revoke the key and stop a suspected related VM.

### 10.1. Questions to Answer

- Who created the key, in which session, with what effective permissions?
- Which APIs did the key call, on which objects/versions, and did they succeed?
- Was data actually transmitted out of the system? If so, what source proves it?
- Does the VM have processes actively using the key, and what volatile data will stopping it lose?
- Are there signs of altering/disabling logging or erasing traces?

### 10.2. Source Prioritization and Rationale

| Evidence ID | Source | What to Retain | Risk If Delayed |
|---|---|---|---|
| EV-01 | IAM/IdP audit | Principal, session, MFA, key creation, role policy, request ID. | Retention and state changes. |
| EV-02 | Object access log | Timestamp, object/version, outcome, actor, request ID, bytes if available. | Delay, retention expiry, filtering errors. |
| EV-03 | VM runtime | RAM/processes/sockets, key-usage metadata per playbook. | Stop/restart destroys volatile data. |
| EV-04 | Disk snapshot | Image, configs, and related artifacts. | Data altered/deleted or inconsistent. |
| EV-05 | Network/proxy | Egress, DNS, NAT context, destinations. | Rotation, sampling, or missing correlation. |
| EV-06 | SIEM/IR case | Raw alerts, rule versions, investigation/containment timeline. | Ticket edits, missing audits. |
| EV-07 | CI/CD & secret manager | Pipeline changes, deploys, secret accesses, versions. | Artifact/log retention. |

If data access is ongoing, urgent key revocation may take precedence; document the decision and collect remaining sources. Never leave an abused credential active solely waiting for forensics to finish.

### 10.3. Sourced Timeline

~~~text
09:57:12 UTC  IdP: session created for principal P          [EV-01]
10:01:06 UTC  IAM: access key K created successfully        [EV-01]
10:02:18 UTC  Storage: GetObject on object X                [EV-02]
10:02:21 UTC  Egress flow: connection from host H           [EV-05]
10:06:45 UTC  SIEM generates alert                          [EV-06]
10:11:30 UTC  Responder revokes key K                       [EV-06]
10:14:03 UTC  Host H disk snapshot completes                [EV-04]
~~~

**Direct observations:** events recorded at respective sources during the inspected timeframe.

**Conditional inference:** a closely spaced sequence of suspicious activity possibly tied to the same credential/host.

**Inconclusive:** whether principal P's owner acted directly, exact bytes exfiltrated, whether all objects were read, or activity outside the captured window. Must correlate request IDs, response statuses, object versions, IAM sessions, NAT/egress, data quality/coverage, and clock skew.

### 10.4. Evidence Package Structure

~~~text
incidents/INC-2026-042/
  scope-and-authority.md
  evidence-register.csv
  timeline-with-sources.md
  acquisition/
    EV-01-idp-iam-audit-raw.jsonl
    EV-02-storage-access-raw.jsonl
    EV-03-runtime-acquisition-metadata.json
    EV-04-snapshot-reference.json
    EV-05-network-flows-raw.jsonl
    EV-06-alert-and-actions.jsonl
    EV-07-cicd-secret-audit.jsonl
  integrity/
    sha256-manifest.txt
    verification-history.csv
  custody/
    transfer-history.csv
    access-audit-references.md
  analysis/
    working-timeline.csv
    queries-and-tools.md
    findings-and-limitations.md
  decisions/
    containment-approval.md
    retention-hold-status.md
    remediation-and-retest.md
~~~

Snapshots may be cloud resources with their own IDs and policies rather than downloadable files; metadata must link to actual snapshots and retrieval procedures. Raw artifacts belong in repositories with proper permissions; this is an illustrative layout only.

## 11. Security Assurance for Evidence Preservation

Evidence preservation procedures must be **tested** with criteria and evidence, rather than existing solely as approved policies.

### 11.1. Claim → Test → Evidence Matrix

| Claim | Test / Acceptance Criteria | Evidence |
|---|---|---|
| **C1: Critical evidence sources are identified.** | Reconcile inventory with live systems, owners, retention, export methods. | Source coverage report, gap register. |
| **C2: Collectable before data vanishes.** | Rehearse collection within real retention windows; check API/pagination/time-range errors. | Export logs, record counts, timelines, error reports. |
| **C3: Copies stay intact across handoffs.** | Acquisition hashes match hashes after vault transfer/restore. | SHA-256 manifests, verification records, and custody. |
| **C4: Access and deletion are restricted.** | Unauthorized accounts denied; authorized access audited. | Policies, access-control tests, access audits. |
| **C5: Reviewers can reproduce collection.** | From evidence ID, locate source, tool/version, collector, time, command/API, query, limits. | Acquisition manifests, custody logs, reviewer sign-off. |
| **C6: Needed data can be restored.** | Restore sample artifacts, verify hashes and readability/interpretability. | Restore logs, hash checks, retention/backup configs. |
| **C7: Containment decisions are traceable.** | Drill a scenario where volatile data cannot be fully captured; decision record, gaps, and follow-up exist. | Incident exercise reports, decision logs. |
| **C8: Retention/holds are governed.** | Drill placing and releasing holds on test data; check permissions and audits. | Hold records, approvals, release logs. |

Test results must be marked **PASS / FAIL / INCONCLUSIVE / NOT RUN**. Never mark PASS if API exports missed a page, hashes mismatched, recipients could not retrieve artifacts, or transfer evidence is absent.

### 11.2. Useful Metrics

| Metric | Method | Limitations |
|---|---|---|
| **Source coverage** | Critical sources with tested acquisition playbooks / total critical sources. | Does not by itself prove execution during real incidents. |
| **Collection success rate** | Acquisitions meeting requirements / valid attempts. | Must define "meeting" across scope, time range, and errors. |
| **Time to preservation** | From trigger/approval until evidence lands in preservation vault. | Must separate slow detection from acquisition time. |
| **Integrity pass rate** | Artifacts passing hash checks / total checked artifacts. | Does not measure source authenticity or completeness. |
| **Custody completeness** | Artifacts with all mandatory fields / audited artifacts. | Depends on criteria and sample representativeness. |
| **Restore success rate** | Restore tests passing hash and readability checks / valid attempts. | Varies by artifact type, keys, and reader tools. |
| **Unresolved evidence gaps** | Open gaps by severity, owner, and age. | Few reported gaps do not prove zero blind spots. |

A dashboard claiming "100% of artifacts have SHA-256" only supports integrity checks at one step; it does not prove all evidence is complete and trustworthy.

### 11.3. End-to-End Verification Drill

Simulate a Kubernetes pod making out-of-baseline outbound connections and scheduled for rolling update in 15 minutes. The IR team must:

1. Identify exact cluster, namespace, pod UID, container ID, node, and telemetry sources.
2. Capture PodSpec, current logs, related audits, and available runtime metadata.
3. Record commands, UTC times, operators, errors, and which sources are volatile.
4. Hash acquired artifacts, store in vault, execute handoff, and re-verify hashes.
5. Build a sourced timeline with clear limitations.
6. Draft containment and cleanup decision records in a sandbox.
7. Have an independent reviewer trace evidence IDs back to sources and methods.

If the container vanished and logs are gone, record the gap and its impact on conclusions—never fabricate a PASS.

## 12. Common Mistakes

1. **"Copying a log file is enough."** Source, scope, timing, completeness, and custody may still be wrong.
2. **"Matching hash means logs are 100% genuine."** Hashes prove byte consistency post-acquisition, not that sources were unaltered beforehand.
3. **"SIEM holds all evidence."** RAM, processes, files, network, or pre-ingestion dropped logs may be missing.
4. **"Always capture RAM before containment."** Must balance against ongoing damage, safety, and decision authority.
5. **"Cloud snapshots hold complete state."** RAM, ephemeral state, multi-volume consistency, and external services may be missing.
6. **"Export time equals attack time."** Separate event, ingest, collection, and analysis times.
7. **"No logs seen proves no action occurred."** Sources may be disabled, expired, parser-broken, or lacking full coverage.
8. **"You can edit raw files to mask PII and still call them original."** Redaction requires derived copies preserving proper provenance.
9. **"All security staff should read all evidence."** Broad access risks leaking secrets and weakens custody trust.
10. **"Once recovered, delete evidence right away."** Retention/holds and post-incident reviews may still apply.
11. **"Cloud providers retain all audits forever."** Retention, regions, export rights, and audit settings vary by service.
12. **"GetObject and egress flows prove full data theft."** Must accurately link actor, responses, byte counts, objects, destinations, and corroborating sources.

## 13. Evidence Preservation Implementation Checklist

- [ ] Incident ID, investigative questions, scope, timeframe, and collection authority defined.
- [ ] Evidence sources cataloged with retention, owners, sensitivity levels, and collection methods.
- [ ] Volatility and containment risks assessed; decisions audited.
- [ ] Acquisitions record evidence IDs, UTC times, identities, tools/versions, commands/APIs, outcomes, and errors.
- [ ] Acquired copies preserved; analysis runs on provenance-linked derived copies.
- [ ] Sizes, record counts, time ranges, pagination, and completeness verified.
- [ ] Artifacts hashed; hash manifests protected and re-verified post-transfer/restore.
- [ ] Continuous chain of custody maintained for required handoffs/handling.
- [ ] Evidence vault enforces RBAC, encryption, auditing, retention, and recovery plans.
- [ ] Original timestamps, timezones, clock skew, ingestion lag, and correlation limits preserved.
- [ ] Playbooks suited to endpoints, cloud, Kubernetes, network, SaaS, and applications exist.
- [ ] Secrets and personal data protected; reporting uses minimal necessary data.
- [ ] Conclusions separate observed events, inferences, hypotheses, and gaps.
- [ ] Findings have owners, remediation deadlines, and re-verification mechanisms.
- [ ] Retention/holds, releases, and lawful deletions carry approvals and audits.
- [ ] Procedures rehearsed with verifiable PASS/FAIL/INCONCLUSIVE results.

## 14. Self-Assessment Questions

1. Why is a valid SHA-256 insufficient to prove a log file came from a trusted, complete source?
2. A suspected compromised VM is exfiltrating data externally. When should containment precede RAM capture, and what must go into the decision record?
3. If an old pod was deleted, is the desired-state Deployment YAML enough to prove that container's actual privileges? What additional sources are needed?
4. Why must `event_time`, `ingested_at`, and `collected_at` be kept separate?
5. If a cloud audit export reports a pagination error yet downloaded files have valid hashes, how should completeness be rated?
6. When an analyst builds a normalized CSV from raw JSONL, what details must be added to provenance and custody records?
7. What additional sources help distinguish an object read request from confirmed external data transmission?
8. How do you test recoverability and verify integrity of a stored cloud snapshot?
9. Why does immutable storage not solve collecting from the wrong source or missing logs?
10. Design a preservation drill for SaaS logs with short retention windows, including PASS criteria and evidence to retain.

**Core takeaway:** Evidence preservation protects the ability to accurately understand and verify an incident after systems, sessions, and volatile data have changed. Evidence quality depends on **source, scope, timing, collection method, integrity, custody, access controls, and explicitly recorded limitations**. In security assurance, these capabilities must be prepared, drilled, and tested regularly so investigative and remediation conclusions rest on trustworthy evidence.
