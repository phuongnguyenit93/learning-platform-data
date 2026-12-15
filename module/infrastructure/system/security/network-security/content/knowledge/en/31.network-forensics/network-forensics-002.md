# Log Preservation and Chain of Custody in Network Forensics

## 1. Objectives and Context

During a cybersecurity incident, traces may appear simultaneously across firewalls, VPNs, DNS, IDS/IPS, load balancers, network devices, servers, cloud audits, SIEMs, and PCAP files. They help identify which host communicated with a suspicious destination, which policy allowed or blocked the connection, when detection occurred, and how the attack unfolded. However, if logs are overwritten, exported incompletely, timestamps are misinterpreted, or multiple people modify files, investigative conclusions may become unverifiable.

**Log preservation** is the set of practices for identifying, collecting, verifying, storing, and protecting log records along with their necessary context so the data remains verifiable throughout the incident lifecycle.

**Chain of custody** is the record tracking every person or system holding custody of evidence: who collected it, who received it, when, where, for what purpose, by what method, what actions were taken, and what integrity verification results were observed.

This is foundational knowledge for the **Network Forensics** chapter of the **SECURITY_NETWORK_SECURITY** module. It complements network segmentation, firewalls, VPNs, IDS/IPS, intrusion monitoring, DNS protection, wireless networks, and cloud security; a capture or alert is only truly useful when its observation source and limitations are understood.

After completing this lesson, you will be able to:

- Distinguish source data, initial acquisition artifacts, working copies, and derived data.
- Identify volatile logs and collect them according to urgency and authorized scope.
- Record hashes, metadata, manifests, and auditable handoff records.
- Analyze issues involving timestamps, missing logs, sampling, NAT, multi-region environments, and SIEM pipelines.
- Organize an evidence repository with appropriate access controls, encryption, retention, and legal holds.
- Explain evidence-based conclusions, explicitly stating confidence levels and unverified gaps.

> **Principle:** Collect within scope; preserve originals and metadata; use working copies for analysis; record all significant modifications/handoffs; draw independently verifiable conclusions.

## 2. Seven Essential Properties of Digital Evidence

| Property | Question | Supporting Verification |
|---|---|---|
| **Provenance** | Which device, system, account, or sensor generated the log? | Asset ID, collector ID, export job, configuration, and source logs |
| **Integrity** | Have the bytes of the stored copy been altered? | Hash, object version, write protection, periodic checks |
| **Authenticity** | Is there basis to trust the data truly came from the declared source? | Source authentication, transport protection, signatures when available, independent corroboration |
| **Completeness** | Are records or packets missing, or is a time interval absent? | Log rotation, cursor/offset, sequence numbers, packet drops, ingest counters |
| **Relevance** | Does the record support a specific investigative hypothesis? | Incident scope, time range, device mapping, correlation ID |
| **Accountability** | Who accessed, copied, or transferred the data? | Chain of custody, audit trail, approvals |
| **Reproducibility** | Can someone else re-run the analysis steps? | Raw data, tool/version, query/filter, inputs/outputs, hashes |

Avoid conflating these properties:

1. **A matching hash does not prove a log is truthful.** A SHA-256 hash proves bytes have not changed relative to a trusted hash value, but an attacker could fabricate a fake log and compute an accurate hash for it.
2. **Encryption does not equal immutability.** Encryption protects confidentiality; authorized users can decrypt and create new versions if permissions are not restricted.
3. **Immutable storage cannot fix bad data already written.** WORM or object lock only restricts post-write modification; pipelines can still miss records or misparse fields.
4. **Chain of custody does not replace technical analysis.** Having a complete handoff record does not guarantee every sensor accurately observed the packet path.
5. **Not seeing an event does not mean the event never occurred.** Logs may be truncated, sampled, dropped by a faulty collector, affected by clock skew, or not enabled prior to the investigation window.

## 3. Distinguishing Source Data, Acquired Copies, and Working Copies

An operational system continuously generates new logs. You cannot always "freeze" the source; investigations must accurately describe each artifact type:

- **Live source:** a running firewall/session table, DNS resolver, syslog, event log, packet capture ring buffer, or active log database.
- **Acquisition artifact:** the first file exported/snapshotted from the source with documented scope and method. This may be the first export rather than an immutable original already sitting on the system.
- **Preserved copy:** a copy whose integrity has been verified, classified, and stored in an access-restricted repository with a manifest and custodian.
- **Working copy:** a copy used for filtering, searching, decoding, and timeline building; each transformation must be documented.
- **Derived artifact:** CSVs, reports, graphs, filtered PCAP subsets, normalized datasets, or redacted copies. Each carries its own hash and ID linked to its source.
- **Conclusion report:** states supporting evidence, timestamps, confidence, and limitations; it does not automatically become raw evidence.

Never edit, sort, or delete fields directly on the preserved copy. Tools opening a file may create metadata or caches, while ordinary copy commands do not preserve all ACLs, extended attributes, journals, or filesystem metadata. If forensic disk imaging or memory capture is needed, use specialized, properly scoped procedures and tools.

## 4. Management Lifecycle and Handoff Flow

~~~mermaid
flowchart TD
    A["Incident and collection authorization"] --> B["Identify sources, prioritize volatile data"]
    B --> C["Acquisition recording method, UTC, and scope"]
    C --> D["Finalize snapshot/export, hash, and manifest"]
    D --> E["Encrypted vault, RBAC, audit, and retention"]
    E --> F["Create working copy; analyze and save queries"]
    F --> G["Results referencing evidence IDs"]
    G --> H{"Retain or transfer?"}
    H -->|"Handoff"| I["Recipient validates and verifies hash"]
    I --> E
    H -->|"Valid legal hold"| J["Lock deletion within scope, review periodically"]
    J --> E
    H -->|"Authorized expiration"| K["Delete copies/versions and archive disposal record"]
~~~

Every object requires an `incident_id` and an `evidence_id`. Avoid directories full of PCAPs named `final2.pcap` or logs with unknown origin and retention terms.

### 4.1. Pre-Collection Plan

Document the following decisions:

1. **Purpose:** detect unauthorized access, trace DNS tunneling, correlate VPN anomalies, or investigate connections?
2. **Scope:** authorized systems, segments, IPs, users/sessions, timeframe, ports/protocols, cloud accounts, and tenants.
3. **Authority:** who approves, who collects, who serves as evidence custodian, and whether legal/data protection coordination is needed.
4. **Volatility:** might buffers overwrite, containers be replaced, devices rotate logs, or SIEM indices expire?
5. **Operational impact:** are export APIs rate-limited, will snapshots increase load, or must any service stop/restart?
6. **Protection:** encrypted storage location, IAM, MFA, auditing, retention, legal requirements, and secret-handling rules.

When handling an immediate threat, safety and containment may take precedence over absolute scene preservation. Record actions taken and known impacts; do not delay incident response merely to obtain a perfect log set.

## 5. Map of Log Sources to Preserve

| Source | Useful Information | Limitations and Loss Risks |
|---|---|---|
| Firewall/NGFW/IDS/IPS | Rule ID/version, allow/deny, signatures, NAT, sessions | Rotation, policy changes, sampling, session timeouts |
| Router, switch, SD-WAN | Interface errors/drops, flow records, routing/BGP events | Counter resets, export delays, packet/flow sampling |
| DNS | Query/response, rcode, client, resolver, TTL | Caching, DoH/DoT, short retention, sensitive domains |
| VPN/ZTNA/IAM | Login, session ID, assigned IP, user/device, tunnel | IP lease reuse, NAT, auth and tunnel events with differing timestamps |
| Proxy, WAF, LB, CDN | Request ID, status, upstream latency, security decisions | Proxy terminates TCP/TLS, incomplete logging, differing timezones |
| SIEM/NDR/EDR | Alerts, source events, normalized fields, analyst actions | Parser schema changes, missing indices, ingest delay |
| PCAP/PCAPNG | Packet bytes, timestamps, capture point, snaplen | Packet drops, SPAN oversubscription, unidirectional capture, offloading |
| Linux/Windows hosts | Auth logs, system logs, Event Logs, process/network events | Buffer limits, rotation, log clearing, compromised host |
| Cloud/Kubernetes | Control-plane audits, flow logs, pod/container lifecycle | Ephemeral resources, region scope, API pagination, optional logging |
| Application/database | Request ID, trace, exceptions, connection pool, queries | Sampling, PII in payloads, unsynchronized logs |

**Sources frequently vary in reliability.** A firewall `allow` reflects only the decision at the firewall point and does not prove the application received the request. An IDS alert is a triage indicator, not automatic proof of compromise. A PCAP is the set of packets captured by the sensor, not necessarily every packet on the wire.

For NAT, proxies, and VPNs, preserve time-bounded mappings: internal IP, translated IP/port, session ID, 5-tuple, device, source zone, and sensor location. Never use a single IP address to attribute identity to a person if addresses can be reassigned.

## 6. Volatile Data and Collection Order

| Data Type | Why It Is Volatile | Preservation Guidance |
|---|---|---|
| Session tables/NAT mappings | Timeouts, eviction, restarts | Snapshot and record UTC mark, device, command/API |
| PCAP ring buffers | Old files get overwritten | Seal or export the target window promptly, save capture stats |
| Syslog/Windows Event Logs | Size limits, rotation, clearing | Export relevant files/records, preserve metadata |
| RAM/processes/caches | Reboots, process exits | Authorized live forensics methods, record impact |
| Pod/container logs | Autoscaling, pod replacement | Save UID/container ID and export promptly |
| SIEM/flow indices | Retention, pagination, quotas | Export verifying full pages/offsets and timestamps |
| DNS caches/TTLs | Entries expire automatically | Record current state along with source, time, and limits |

There is no rigid order valid for every situation. Prioritize by **investigative value × volatility × operational risk**, in coordination with the incident commander. Read or snapshot commands on live systems may generate audit events or alter state; document this.

### 6.1. Sample Collection Plan

~~~yaml
incident_id: INC-2026-031
purpose: "Investigate anomalous DNS traffic over VPN"
scope:
  start_utc: "2026-11-28T02:00:00Z"
  end_utc: "2026-11-28T04:00:00Z"
  sources: ["resolver-a", "vpn-gateway-a", "ngfw-a"]
approver_role: incident-commander
collector_role: security-forensics
classification: restricted
priority:
  - "DNS raw logs before rotation"
  - "NAT/session mappings before timeout"
  - "SIEM raw export for corroboration"
storage: encrypted-evidence-vault
retention_review_utc: "2026-12-05T00:00:00Z"
legal_hold: false
~~~

This is **illustrative metadata**, not a live production configuration. Scope, retention, and permissions must follow organizational policy. Expanding from logs to full-packet capture or TLS decryption requires separate authorization and sensitive-data review.

## 7. Collecting and Sealing Logs

### 7.1. Recording Acquisition Context

Before or during export, record:

- Source: hostname, asset ID, tenant/account/region, interface, log type, and observation location in topology.
- Settings: software version, logging config, timezone, NTP synchronization, filters, sampling, rotation/retention.
- Acquisition: collector identity, UTC start/end time, tool/version, API/command, access role, purpose.
- Output: file/export job ID, time range, record count, page/chunk count, byte count, queries/filters, warnings/errors.
- Limitations: dropped packets, missing files, log gaps, collector downtime, clock offset, data redaction, or parser transformations.

If a source is actively writing, **do not hash a changing file and treat it as a fixed snapshot**. Use consistent export/snapshot mechanisms supported by the tool; when a source cannot be frozen, record the acquisition method and note that completeness cannot be confirmed.

### 7.2. Preserving an Export on Linux Example

Assuming an authorized export of a stabilized DNS log in a GNU/Linux environment with an encrypted vault already provisioned:

~~~bash
# Use only in an authorized investigative environment.
umask 077
mkdir -p -- /secure-evidence/INC-2026-031/raw

# Copy from a finalized export file, not an actively written log.
cp -- /staging-export/dns-20261128.jsonl \
   /secure-evidence/INC-2026-031/raw/dns-20261128.jsonl

# Check byte count, file timestamps, and SHA-256.
stat -c '%n | bytes=%s | mtime=%y' \
  /secure-evidence/INC-2026-031/raw/dns-20261128.jsonl
sha256sum -- /secure-evidence/INC-2026-031/raw/dns-20261128.jsonl
date -u '+%Y-%m-%dT%H:%M:%SZ'
~~~

This simple copy **is not forensic imaging** and does not preserve all ACLs, ownership, extended attributes, alternate data streams, or filesystem metadata. When those attributes are required, use appropriate acquisition solutions and compare metadata. The `staging-export` source must also be protected, subject to deletion schedules, and kept off unencrypted disks in plaintext.

### 7.3. Collecting Logs via Stream/API

For syslog, Kafka, cloud streaming, SIEM, or audit APIs:

- Record stream/topic, partition, offset/cursor, query, page size, limit, and job ID.
- Record failed batches, retries, source and collector timestamps, and expected/received record counts if available.
- Save original message bytes when possible. If normalized/enriched, store that copy separately and document transformations.
- Finalize each chunk, compute hashes after closing, and record indices/sequences to detect gaps or duplicates.
- Verify delivery semantics: at-least-once may introduce duplicates, best-effort may drop records, and ingest lag may cause events to arrive after export.
- Do not assert "all data collected" without a mechanism verifying completeness.

## 8. Normalizing Timestamps While Preserving Originals

In network investigations, distinguish:

| Field | Meaning |
|---|---|
| `event_time` | When the device/app recorded the event, per the source clock |
| `receive_time` | When the collector received the message |
| `ingest_time` | When the data was indexed, which may lag significantly |
| `collection_time` | When the analyst exported the snapshot/file |
| `normalized_utc` | Normalized time in working data, with conversion method documented |
| `clock_uncertainty` | Estimated or unknown clock error |

Example:

~~~text
original_event_time   = "2026-11-28 09:31:15 +0700"
normalized_event_time = "2026-11-28T02:31:15Z"
receive_time          = "2026-11-28T02:31:18Z"
collection_time       = "2026-11-28T05:10:00Z"
source                = "vpn-gateway-a"
clock_uncertainty     = "+/- 2 seconds"
~~~

Do not overwrite original timestamps. Gather information on timezone, NTP/PTP status, resolution (seconds/ms/µs/ns), timezone changes, daylight saving time, and system configuration. Traditional syslog may omit year and timezone; context-based inferences must be explicitly noted.

When two sources differ by 3 seconds but each clock has ±5 seconds of uncertainty, you cannot prove event A occurred before B solely by timestamp order. Use sequence numbers, packet captures, request IDs, collector times, and independent sources.

## 9. Hashes, Manifests, and Integrity Checks

### 9.1. What Question Does SHA-256 Answer?

SHA-256 produces a digest representing input bytes. When hashes of two copies match and the original baseline value is protected, there is strong evidence that the bytes have not changed. If hashes differ, do not immediately assume an attacker tampered with them: the copy may be incomplete, the file may have changed while being read, encoding/line endings may have been converted, or the wrong object version may have been retrieved. Preserve both copies and investigate the discrepancy.

Procedure:

1. Finalize the export or snapshot in a stable state.
2. Record byte size, SHA-256 digest, timestamp, collector, tool, and evidence ID.
3. Store the digest in a manifest with **access rights and audits independent** of permissions to modify the data.
4. After transfer, copying, handoff, or restore, the recipient recomputes and compares the digest.
5. Record verification results, date, performer, tool, and handling if mismatched.

~~~bash
cd /secure-evidence/INC-2026-031/raw

# After finalizing the acquisition artifact.
sha256sum -- dns-20261128.jsonl > ../checksums.sha256

# Recipient re-verifies against the trusted manifest.
sha256sum -c -- ../checksums.sha256
~~~

A manifest stored alongside the data **is not automatically trustworthy** if the same account can alter both the file and the hash. Enforce separation of duties, immutable storage, auditing, and where appropriate, digitally sign manifests with organization-managed keys. A digital signature proves the bytes were signed by the corresponding key, still not that the events inside the log are truthful.

### 9.2. Sample Manifest

~~~yaml
incident_id: INC-2026-031
evidence_set_id: ES-031-01
classification: restricted
collected_at_utc: "2026-11-28T05:10:00Z"
source: "resolver-a"
acquisition_method: "approved-export-api"
export_job_id: "export-193"
query: "resolver-a, 02:00Z..04:00Z"
record_count: 18420
completeness: "partial; full source completeness unverified"
files:
  - evidence_id: EV-031-001
    name: dns-20261128.jsonl
    size_bytes: 15426812
    sha256: "<actual digest measured after collection>"
    derived: false
  - evidence_id: EV-031-001-D01
    name: dns-summary.csv
    sha256: "<actual digest of output>"
    derived_from: EV-031-001
retention_policy_ref: "organization-evidence-policy"
legal_hold: false
custodian_role: security-forensics
~~~

All values are examples; `sha256` must be populated with measured values, never fabricated. Ensure the manifest is protected and maintains a revision history if updated.

## 10. Chain of Custody: Who Holds, Who Transfers, Who Receives?

A chain-of-custody record should capture at minimum:

| Field | Content |
|---|---|
| Incident/evidence ID | Unique identifier, filename/object group |
| Source and scope | Device/tenant/sensor, time range, query, format |
| Collector | Performer ID, UTC date/time, collection method |
| Fingerprint | Size, SHA-256, and technical metadata |
| Storage location | Bucket/volume and object version/path sufficient for tracing |
| Permissions | Classification, custodian, authorized groups/roles |
| Transfer | Sender, recipient, timestamp, reason, confirmation |
| Verification | Hash at receipt, status, exceptions, and resolution |
| Derived artifacts | Who created it, from which file, filter/tool/version, output hash |
| Lifecycle | Retention review, legal hold, extension, documented disposal |

### 10.1. Sample Handoff Log

~~~text
Incident: INC-2026-031
Evidence: EV-031-001 (DNS export)
Source: resolver-a, range 02:00Z - 04:00Z
Hash: <verified SHA-256>
Classification: RESTRICTED

05:10Z  ACQUIRED
Actor: analyst-17
Method: resolver export API, job export-193
Action: finalized export, recorded size/hash, created manifest
Storage: encrypted-staging/INC-2026-031
Result: success; completeness limits recorded

05:20Z  HANDOFF
From: analyst-17
To: evidence-custodian-2
Reason: transfer into case evidence vault
Action: recipient independently computed SHA-256, compared to manifest
Result: MATCH, custodian responsibility accepted
Storage: evidence-vault/INC-2026-031/EV-031-001

06:00Z  WORKING_COPY
Actor: investigator-3
Input: EV-031-001, hash verified
Output: EV-031-001-W01
Purpose: correlate DNS queries with VPN sessions
Permission: time-bound to incident
Result: success, original unchanged
~~~

Record read accesses, downloads, decryptions, copy creations, permission changes, report exports, storage migrations, backup restores, and break-glass actions. During a two-party handoff, the recipient should verify object identity, byte size, hash, and new storage location.

**System audit logs do not always replace chain-of-custody records:** an "object downloaded" audit event may omit the purpose, where the copy went, and who formally assumed custody. Combine automated audits with case workflows/forms.

### 10.2. If Hashes Do Not Match After Handoff

1. Do not mark "verified" or alter the baseline hash to legitimize it.
2. Quarantine the mismatched copy and retain the original/trusted manifest.
3. Compare file size, hash, object version, transfer path, format, encoding, and state at hash time.
4. Check access audits, tool operations, storage incidents, and actors involved.
5. Record the event in the chain record; determine which copy is accepted for continued use per procedure.
6. If tampering is evidenced, escalate to the appropriate response team and preserve additional relevant logs.

Do not delete the mismatched data before completing the assessment, as the discrepancy itself may be incident evidence.

## 11. Evidence Vault and Access Controls

Design the evidence repository in layers:

- **At rest:** volume/object encryption, separate key management via KMS/HSM, and restricted decryption rights.
- **In transit:** transfer over mutually authenticated secure protocols where applicable; never send raw PCAPs over public links.
- **IAM/RBAC:** case-scoped access, least privilege, MFA, time-bound grants, and approval for data exports.
- **Role separation:** analysts examine working copies; custodians manage originals and lifecycles; auditors inspect history without necessarily reading payloads.
- **Tamper resistance:** appropriately scoped immutable storage or versioning, retention locks, and audit logs in a separate trust boundary where possible.
- **Monitoring:** alert on anomalous downloads, retention changes, deletions, permission changes, unusual region access, or bulk exports.
- **Periodic checks:** verify hashes, object counts, orphan files, replica status, and expiration schedule accuracy.
- **Disaster recovery:** backups must receive equivalent protection, and retention/holds must be preserved upon restore.

Disk encryption does not prevent authorized users from reading plaintext. WORM does not prevent fabricated data from being ingested initially. Controls must cover sources, collectors, vaults, and accessing identities.

## 12. Analyzing Working Copies and Reproducing Results

A sound forensic report explains **what was done to which data**. Sample analysis provenance:

~~~text
Input: EV-031-001, sha256=<verified hash>
Working copy: EV-031-001-W01
Tool: parser-name/version
Scope: 2026-11-28T02:00:00Z..04:00:00Z
Method:
  - read JSONL, preserve raw timestamps
  - generate normalized UTC in working copy
  - join with VPN leases by session ID and valid timeframe
  - group DNS queries by source device and domain
Output: EV-031-001-D01 / summary.csv
Output SHA-256: <actual digest>
Limits: DNS cache/DoH invisible; clock skew insufficiently measured
~~~

If decompressing, redacting IPs, converting formats, decrypting, or filtering packets, output bytes will differ from input bytes, so differing hashes are normal. Assign a new evidence/derived ID and record the original used, transformation criteria, and tool version.

### 12.1. PCAP Specifics

- Record capture point/interface, BPF filter, snaplen, link-layer type, start/end UTC, and tool/version.
- Retain captured/received/dropped counters when available; sensor packet loss differs from wire packet loss.
- Document SPAN/TAP state, tunnels, VLANs, NAT, proxies, checksum/segmentation offloading, and asymmetric traffic.
- PCAPNG may contain interface names, comments, and name-resolution blocks; protect that metadata.
- Wireshark display filters only alter what is displayed, without removing bytes from the source file.
- Analyze on a file copy; record filters, stream IDs, and hashes of exported packet subsets.

~~~bash
# Read the authorized working copy; never modify the original.
tcpdump -nn -r /secure-evidence/INC-2026-031/working/sample.pcap \
  'host 192.0.2.10 and port 443'

# Inspect capture file metadata with the appropriate tool if available.
capinfos /secure-evidence/INC-2026-031/working/sample.pcap
~~~

`192.0.2.10` is a TEST-NET documentation address. A PCAP not showing a packet may result from a misplaced sensor, an excluding capture filter, alternate routing, or sensor drops. Do not automatically conclude the packet did not exist.

### 12.2. SIEM/Cloud Query Specifics

When exporting results from a SIEM, save the query text, index/dataset, tenant/account/region, timezone, searched time field, query execution time, page/cursor, limit, record count, and parser/enrichment version if known. A screenshot does not replace a raw export.

For cloud logs, record whether logging was enabled prior to the event, control-plane/data-plane source, region, API pagination, ingest lag, export job, object generation/version, and retention period. Some cloud services log optionally; never assume the provider retained every event needed for an investigation.

## 13. Detecting Log Gaps, Time Skew, and Compromised Sources

| Symptom | Possibilities | What to Cross-Check |
|---|---|---|
| Multiple minutes of missing logs | Collector down, rotation, filter, attacker disabled logging | Collector health, syslog sender, audit config, other sources |
| Timestamps jump/invert | NTP step, wrong timezone, buffering/retries, clock tampering | NTP logs, ingest time, event ID/sequence |
| Abnormal drop in record count | Sampling, export error, ingestion drop | Counters, flow volume, API pages, system logs |
| Hash changed | Different version, data modification, incomplete copy, file corruption | Object version, audit, trusted manifest |
| Duplicate events | Retries, at-least-once delivery, replay | Message ID, partition/offset, collector logs |
| NAT mapping mismatch | IP/port reuse, missing time window, different tunnel | Session ID, lease, full 5-tuple, clock uncertainty |
| SIEM missing a critical field | Parser/schema version or absent in raw event | Raw message, pipeline config, mapping |

When source tampering is suspected, preserve existing data and permission/configuration change logs, and correlate with independent sources. Do not delete suspected fabricated records to "clean up"; they may be evidence of cover-up activity. Conclusions must explicitly state "not detected within the examined scope" when system-wide absence cannot be proven.

## 14. Sensitive Data, Retention, and Legal Hold

Network logs may contain personal IPs, usernames, device names, domains, URLs, cookies, API tokens, cleartext passwords, business data, or decrypted payloads. TLS keys/`SSLKEYLOGFILE` and memory dumps can be even more sensitive than routine logs.

Protective practices:

- Collect purposefully, limiting time range, source/segment, and volume; never enable indiscriminate network-wide full capture.
- Apply appropriate classification to raw files, metadata, derived artifacts, screenshots, and report appendices.
- Control read/download permissions, encryption, decryption keys, auditing, and backups.
- Redact on working/report copies when justified; retain originals in a controlled vault if needed for investigation.
- Define retention periods per policy, law/contracts, and legitimate purpose—never default to "keep forever".
- If under a **legal hold**, record the basis, scope, owner, review date, and release mechanism when no longer in force.
- Upon expiration with no retention obligation, delete per procedure across object versions, replicas, caches, snapshots, working copies, and backups; document and verify disposal.

Deleting the primary object does not guarantee copies or prior versions are deleted. Crypto-erasure is only meaningful when all copies to be deleted truly depend on the destroyed key and no independent plaintext copies remain.

## 15. Real-World Scenario: Suspected DNS Tunneling Over VPN

Suppose an IDS alerts on DNS queries with long labels and high frequency from a VPN IP to a suspicious domain. The investigative objective is to identify the VPN session, involved device, how the firewall handled the flow, and the likelihood of data exfiltration.

**Evidence to preserve:** IDS alert and rule version; DNS resolver raw queries/responses; VPN auth, session/assigned IP; NGFW NAT/allow/deny logs; SIEM raw events and parser state; sensor ring-buffer PCAP if still available and within authorized scope.

**Order of operations:** lock down the case and permissions, prioritize volatile DNS logs/PCAP ring buffer/NAT tables, export other sources, record source time/config, compute hashes once exports stabilize, create manifest, transfer to vault, create working copy, and correlate via session ID + IP/port + validity window.

### 15.1. Illustrative Timeline

| UTC | Source | Event | Limitation |
|---|---|---|---|
| 02:24:30 | VPN | Host D assigned IP 10.20.1.5 | Must verify session and lease validity |
| 02:31:13 | DNS | Query to suspicious domain | Resolver clock offset unknown |
| 02:31:15 | IDS | Suspected DNS tunneling alert | Signature may be a false positive |
| 02:31:16 | Firewall | NAT mapping for corresponding flow | Requires full 5-tuple and timestamp |
| 02:35:00 | SIEM | Analyst received alert | This is receipt time, not start time |
| 05:10:00 | Custodian | Exported logs, finalized SHA-256 | Collection time, distinct from event time |

**What can be stated:** within the collected logs, the relevant queries and flows appear at the timestamps above; if VPN session mapping is sufficient, they can be attributed to the corresponding device/session. **What is not proven:** that exfiltration succeeded, that all DNS traffic was observed, that the account owner personally operated the keyboard, or that payloads exited the network. Obtain appropriate additional evidence before concluding.

When transferring data to another team, never email full PCAPs to a group distribution list. Grant case-scoped access, record recipient, purpose, timestamp, hashes at both ends, and new storage location; widely distributed reports should include only reviewed facts referencing evidence IDs.

## 16. End-to-End Practical Runbook

~~~text
1. TRIAGE:
   incident_id, scope, approver, collector, custodian.

2. INVENTORY:
   data sources, devices, observable traffic,
   retention/rotation, log gaps, volatile data.

3. ACQUIRE:
   export/snapshot per approved authority and method;
   record UTC, command/API, query/filter, tool, version, errors.

4. SEAL:
   finalize file, verify size/records/pages/offsets,
   compute SHA-256, create evidence_id and manifest.

5. STORE:
   encrypted vault, least-privilege IAM, access audit,
   retention/hold, record handoff and recipient hash.

6. ANALYZE:
   create working copy, record tool/query/transforms,
   correlate independent sources, normalize timestamps with bounds.

7. REPORT:
   timeline, findings, evidence, confidence,
   unknowns, conclusions, and next recommendations.

8. CLOSE:
   handle legal hold, retention, copies/backups,
   approved deletion record or extension.
~~~

### 16.1. Conditions for Marking Preservation Complete

- Files and objects in the manifest exist, and byte counts/hashes were recorded on finalized exports.
- Source, time range, method, query/filter, and tools are documented sufficiently to understand the acquisition.
- Limits regarding pagination, record counts, packet drops, sampling, and log gaps were checked or explicitly noted.
- Original timestamps are preserved and timezone/clock uncertainty is assessed; source records were not arbitrarily altered.
- Custodian and all handoffs are recorded with appropriate read/write permissions.
- Raw data, working copies, and derived artifacts are distinguishable and traceable.
- Retention/hold, copies, and deletion requirements are defined per policy.

If any condition is unmet, record the exact unverified part; never label evidence as "complete" prematurely.

## 17. Common Mistakes

1. Capturing only a SIEM dashboard screenshot without saving raw exports, queries, limits, and pagination.
2. Using an editor to modify timestamps, filter, or delete fields in the original file.
3. Hashing an actively written log file and treating the value as stable evidence.
4. Allowing the same administrator to alter evidence files, manifests, and audit logs.
5. Equating a device's clock time with exact event time without assessing NTP offset.
6. Treating a VPN/NAT IP as a fixed identity without checking leases and sessions.
7. Assuming a firewall `allow` proves the application received the request.
8. Assuming the absence of IDS alerts proves no compromise occurred.
9. Assuming PCAPs are complete, ignoring dropped packets, offloading, snaplen, and sensor location.
10. Forgetting to record tool version, SIEM parser, filter, export date, or output hash.
11. Sending data over email/broad-access links without recording recipients and copies.
12. Deleting logs that must be preserved, or keeping sensitive data indefinitely due to unclear retention.
13. Confusing integrity, authenticity, and completeness as the same property.
14. Writing only "copy verified" without checksum evidence, actor, and timestamp.

## 18. Implementation Checklist

### Before Collection

- [ ] Incident ID, scope, objective, and valid collection authority established.
- [ ] Log inventory, sensor placement, NAT/LB/proxy mappings, and retention mapped.
- [ ] Session tables, ring buffers, ephemeral logs, and volatile sources prioritized.
- [ ] Sensitive data, encrypted vault, custodian, permissions, and retention period identified.

### During Collection and Handoff

- [ ] Recorded source, UTC time, tool/version, command/API, query, filter, and performer.
- [ ] Recorded record count, pagination/offset, export errors, packet drops, and clock offset.
- [ ] Finalized export, recorded size, SHA-256, manifest, and protected hash values.
- [ ] Recipient verified size/hash and confirmed chain of custody.
- [ ] Originals untouched; working copies and outputs given separate IDs and retention limits.

### During Analysis and Case Closure

- [ ] Saved queries/transforms/parser versions, input/output hashes, and completeness assessment.
- [ ] Distinguished event time, ingest time, collection time, and clock uncertainty.
- [ ] Correlated multiple independent sources and stated evidence limits in conclusions.
- [ ] Shared only minimized data within scope; enforced permissions and auditing.
- [ ] Checked legal holds, retention, object versions, copies, and disposal records.

## 19. Self-Check Questions

**1. Is computing SHA-256 for a DNS log sufficient to prove the data is authentic and complete?**

No. A hash verifies bytes against a trusted baseline; it does not confirm provenance or completeness. You must review collection methods, logging config, record counts, gaps, clocks, and independent sources.

**2. A PCAP is sent via email and the recipient confirms the hash matches. Is chain of custody complete?**

Not necessarily. You must record identities, send/receive timestamps, purpose, storage location, handoff confirmation, email copies, and their handling policy. A hash does not replace access history.

**3. The firewall logs allow, but the server has no request log. Can we conclude the server received the packet?**

No. Check routing, NAT, proxies, PCAPs at observation points, and server logs. Allow reflects only one decision at the firewall.

**4. One log shows 09:00 +0700 and another shows 09:00Z. Were they simultaneous?**

No. 09:00 +0700 corresponds to 02:00Z; normalize to UTC in working data and account for clock skew.

**5. A SIEM export returns a matching hash but fetches a maximum of 10,000 events. Is the data fully preserved?**

Not yet. You must know total records, pagination/cursor, filters, sampling, ingestion delay, and any missing pages/chunks.

**6. Does WORM storage make chain of custody unnecessary?**

No. WORM reduces post-write tampering risk, yet the source could be untrusted and you must still log readers, handoffs, copies, decryptions, analysis, retention, and hold handling.

**7. When a legal hold ends, can all logs be deleted immediately?**

Only when no other valid retention obligations remain and policy permits. Review primary copies, versions, backups, snapshots, and document disposal.

---

**Remember:** The quality of a network investigation depends on **log provenance and context**, **byte and metadata integrity**, **accountability during collection/handoff**, and **analysis reproducibility**. Keep originals, protect manifests, verify data limits, and maintain chain of custody from acquisition through end of lifecycle.
