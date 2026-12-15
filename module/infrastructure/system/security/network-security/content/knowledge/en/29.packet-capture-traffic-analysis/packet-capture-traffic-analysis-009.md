# PCAP Retention and Sensitive Data Protection

## 1. Why Must PCAP File Lifecycles Be Managed?

During network incident investigations, packet capture (PCAP) files reconstruct packets at a given point in time: who communicated with whom, which protocols were used, how sessions progressed, and whether anomalies occurred. However, the exact file useful for technical analysis can hold customer data, business content, credentials, or sensitive operational details. Retaining files too long or sharing them in the wrong place can turn a defensive tool into a data breach vector.

**PCAP retention** consists of the policies and mechanisms governing **what is collected, where it is stored, who can access it, how long it is kept, and how it is deleted**. It forms part of network security architecture and must integrate segmentation, access controls, encryption, monitoring, incident response, and organizational data protection requirements.

Upon completing this lesson, learners will be able to:

- Identify sensitive data inside PCAP/PCAPNG files, even when most traffic uses TLS.
- Select collection granularity sufficient for technical questions while minimizing risk via scope, duration, and packet length.
- Design retention schedules based on data type, processing purpose, and legal/contractual requirements.
- Enforce access control, encryption, sharing restrictions, audit logging, and evidence preservation.
- Implement verifiable expiration/deletion workflows, handling **legal hold** exceptions, working copies, and backups.

> **Core principle:** Collect only data with a clear purpose; retain only as long as needed; protect throughout its lifecycle and maintain proof of handling/deletion.

## 2. What Does a PCAP Actually Contain?

A typical PCAP stores timestamps and bytes captured at an observation point. **The PCAP format itself neither encrypts nor anonymizes contents.** PCAPNG can additionally store interface details, device names, comments, name-resolution blocks, statistics, and other metadata. Sensor placement (SPAN/TAP, host, gateway, proxy, or cloud sensor) determines which traffic is present.

| Information Type | Examples That May Appear | Exposure Risk |
|---|---|---|
| Network identifiers and relationships | IPs, MACs, VLANs, ports, timestamps, DNS queries, visible SNIs | Mapping infrastructure, inferring users/services and activity schedules |
| Unencrypted protocol contents | HTTP, FTP, Telnet, some DNS, and internal protocols | Exposing conversations, filenames, personal data, and business data |
| Authentication or session data | HTTP Authorization, cookies, API tokens, plaintext passwords | Account or session hijacking |
| Application data | Form submissions, API requests, logs sent over network, file attachments | Exposing personal, financial, health, or proprietary data |
| Encrypted contents and TLS metadata | Ciphertext, destination addresses, timing, sizes, handshake traits; sometimes server names | Inferring access patterns; data decryptable if adversaries obtain corresponding keys |
| PCAPNG and tool metadata | Interface names, comments, name-resolution blocks, export paths | Leaking internal names, addresses, and investigation details |

Common misconceptions:

1. **"We use HTTPS, so PCAPs aren't sensitive" is false.** TLS protects payloads in transit, yet extensive metadata stays visible; if TLS session keys are logged or traffic is captured post-decryption, payloads become readable. Domain names are not always exposed (e.g., with ECH), yet remaining metadata must not be treated as harmless.
2. **"Capturing headers only is completely safe" is false.** Headers still reveal addresses, communications, and timing. On small packets, byte limits may still capture partial payloads.
3. **"Renaming the file or zipping it protects it" is false.** Compression and extension renaming are not encryption.
4. **"Stripping IPs achieves full anonymization" is false.** Timestamps, service combinations, DNS, and behavioral patterns can allow re-identification.

Therefore, **classify captures by the sensitive data they may hold**, not merely by `.pcap` or `.pcapng` extensions. Decrypted dumps, decryption keys, extracted reports, and analysis screenshots all require matching investigative data controls.

## 3. Deciding Whether Packet Capture Is Necessary

Before creating a PCAP, define the question to answer. For example: "On which network segment do SYN retransmissions appear?" may require only TCP stats and headers; "Is the application payload malformed?" may require deeper data for a specific session.

Use this priority order:

1. **Metrics and flow telemetry** (NetFlow/IPFIX, firewall stats, IDS/IPS): suited for measuring volume, endpoints, anomalies, and long-term trends; usually exposes less payload, though metadata remains sensitive.
2. **Header-only or truncated PCAPs**: suited for TCP flags, handshakes, retransmissions, fragmentation, and routing/protocol faults.
3. **Full-packet PCAPs**: used only when lower-detail data cannot solve the issue, within approved duration and scope.

| Measure | Effect | Limitation |
|---|---|---|
| Filter by IP/port/VLAN and location | Narrows observed sessions | Filters cannot recognize user identities or sensitive payload contents |
| Limit duration, packet count, disk size | Shrinks dataset and exposure window | May miss events outside the capture window |
| Limit snaplen (`-s`) | Truncates bytes saved per packet | Does not guarantee "headers only"; IPv6 extensions/VLANs vary in header length |
| Filter or aggregate at sensor | Retains only analysis fields | Logic must be verified; may sacrifice forensic value |
| Export only reviewed analysis results | Limits spread of raw files | Reports may still contain identifying data or secrets |

**Capture filters** (BPF, e.g., `host 192.0.2.10 and port 443`) normally determine which packets are written. **Display filters** (e.g., filtering inside Wireshark after opening a file) only restrict displayed rows and **do not delete** packets from the raw file. Neither automatically detects or strips cookies, tokens, or personal data across protocols.

Design capture placement carefully. Capturing on a backbone can record thousands of users; a brief capture on a test host or dedicated interface may suffice to reproduce the fault. Capturing traffic must rest on proper authority, internal policy, contracts, and applicable law; avoid collecting beyond authorized scope.

## 4. Building a Retention Policy

An operational policy must define at minimum: **purpose**, **data type**, **owner**, **start anchor**, **retention period**, **storage location**, **authorized roles**, **exception rules**, and **deletion verification**.

### 4.1. Reference Retention Matrix

The periods below are **illustrative examples for a hypothetical environment**, not legal mandates, required standards, or universal defaults. Adjust per organizational policy, data classification, contracts, regulations, and actual investigative needs.

| Data Type | Purpose | Example Period | Safeguards / Conditions |
|---|---|---|---|
| Reduced-field flow statistics | Trend monitoring and anomaly detection | 30 days | IAM, TLS, encryption at rest, restrict per-user queries |
| Header-only PCAP | Routine fault diagnosis | 72 hours | Restricted folder/bucket, automated deletion |
| On-demand full PCAP | Resolving a specific technical incident | 24 hours after capture ends | Time-bounded approval, encrypted storage, export controls |
| Documented security investigation PCAP | Preserving evidence for an open case | 30 days, renewable upon review | Case ID, custodian, access logs, integrity proof |
| Data under valid retention hold | Meeting specific investigative/legal needs | As required with periodic review | Legal hold, restricted access, hold-release workflow |

Retention start anchors should be unambiguous, e.g., `capture_end_utc` for a PCAP set. Never reset the clock whenever someone downloads, opens, or tiers the file. If working analysis copies are created, each copy gets its **own identifier and expiration date**, never exceeding original authorization or retention without new justification.

**Retention** differs from **backup lifecycles**: backups, cross-region replicas, object versions, and snapshots can preserve bytes already deleted from primary storage. Include them in expiration workflows or explicitly document when backups age out on an approved schedule.

### 4.2. Minimum Metadata for a Capture

Every job or investigation record should track:

~~~yaml
case_id: INC-2026-042           # Example case ID
purpose: "Verify TCP retransmissions to test service"
requester: "network-ops"
approver: "security-owner"
data_owner: "service-owner"
capture_point: "sensor-seg-a"
scope: "192.0.2.10:443"         # Illustrative TEST-NET address
mode: "headers-truncated"
snaplen_bytes: 96
capture_start_utc: "2026-11-28T03:00:00Z"
capture_end_utc: "2026-11-28T03:05:00Z"
classification: "restricted"
storage_reference: "secure-evidence/INC-2026-042"
retention_until_utc: "2026-12-01T03:05:00Z"
legal_hold: false
custodian: "secops"
~~~

This sample represents **governance metadata**, not an automated configuration for a specific product. In practice, verify whether the retention period complies with regulations, whether the snaplen suffices for analysis, who can escalate from "headers-truncated" to "full-packet," and where permissions on raw data are enforced.

If a capture spans multiple files, track the entire set with a manifest (`case_id`, file list, timestamps, sizes, hashes, status, storage path) to prevent "orphaned" files outside deletion schedules.

## 5. Architecture for Protecting PCAP Data from Collection Onward

~~~mermaid
flowchart TD
    A["Request with purpose, scope, and retention limit"] --> B["Approval and selection of minimal capture level"]
    B --> C["Bounded capture onto encrypted storage"]
    C --> D["Seal original, hash, classify, record manifest"]
    D --> E["Protected vault: IAM + KMS + audit + retention"]
    E --> F{"Valid need remains?"}
    F -->|"Yes, authorized user"| G["Analyze in controlled environment"]
    G --> H["Export reviewed report; manage copies"]
    H --> F
    F -->|"Expired, no hold"| I["Delete versions/copies per policy"]
    F -->|"Valid legal hold"| J["Restrict access and periodically review hold"]
    J --> F
    I --> K["Log and verify deletion"]
~~~

### 5.1. Protection at the Sensor

- Enable captures only per approved requests with start/end times; enforce interface allowlists, BPF filters, and caps on disk size, packet count, and write rate.
- Write directly to encrypted partitions/volumes with strict file permissions. **Writing plaintext first and encrypting later** leaves risks from temp files, swap, snapshots, or forgotten storage blocks.
- Segregate sensor management networks from monitored traffic; lock down SSH, apply patches, and maintain reliable time sync for correlation and forensics.
- Never paste raw PCAPs into centralized logs, chat apps, tickets, or source repositories for "convenience." Use reference IDs and controlled access paths.
- Never enable TLS decryption, session key logging, or full payload capture unless required by the purpose; **decryption keys are high-sensitivity secrets** requiring separate management.

### 5.2. Protection in Storage and Transit

**Encryption at rest:** use appropriate filesystem/volume and/or object storage encryption; where separation of duties is required, apply envelope encryption with data keys protected by KMS/HSM. Restrict who can decrypt versus manage keys; govern key lifecycles, rotation, revocation, and usage logs. Note: disk encryption does not block an active logged-in account authorized to read plaintext.

**Encryption in transit:** use authenticated secure channels (such as TLS or hardened management transports) with endpoint verification; avoid unencrypted FTP/HTTP or public sharing links.

**Access control:** enforce least privilege and separation of duties:

| Role | Typical Permissions | Restrictions |
|---|---|---|
| Capture operator | Start/stop jobs within approved scope | Cannot self-grant access to view all PCAPs |
| Evidence custodian | Ingest, seal, assign retention, execute deletion | Cannot arbitrarily modify originals |
| Incident analyst | Access assigned cases; produce analysis | Cannot grant infinite retention or share publicly |
| Security/privacy reviewer | Approve data exports, extensions, scope changes | Decisions logged |
| Auditor | View manifests and action history | Needs no default payload read access |

Apply RBAC/ABAC by case, group, classification, and expiry; require strong authentication (MFA), session-based access, and just-in-time grants where feasible. Restrict `read-all` roles, bulk download permissions, and long-lived access tokens. Emergency "break-glass" access must require justification, time limits, and post-incident review.

Log **who accessed**, **when**, **which case/file**, **what action** (read, download, decrypt, export, permission change, extension, hold, delete), **outcome**, and **approval ID**. Protect audit logs from tampering or deletion by PCAP users; audit logs themselves can also contain personal data.

## 6. Bounded PCAP Collection Example

Suppose you need to observe TCP connection errors to test host `192.0.2.10` on port `443` for up to 5 minutes. This is a TEST-NET documentation IP, not a live production system.

~~~bash
# Example for Linux with tcpdump, timeout, and appropriate admin permissions.
# /var/secure-pcap must sit on encrypted, access-controlled storage.
sudo install -d -m 0700 /var/secure-pcap

# Bound duration, packet count, IP/port, and bytes saved per packet.
sudo timeout --signal=INT 300s tcpdump \
  -i eth0 -nn -s 96 -c 100000 \
  -w /var/secure-pcap/INC-2026-042.pcap \
  'host 192.0.2.10 and port 443'

# Compute hash to track integrity of the original file.
sudo sha256sum /var/secure-pcap/INC-2026-042.pcap
~~~

**Important explanations:**

- `-i eth0` is an example interface to be replaced per authorized capture point; `-nn` prevents hostname/service resolution in output.
- `-s 96` captures at most 96 bytes **from the start of each captured packet**, not guaranteed to retain exactly 96 header bytes. Depending on link layer, VLANs, IPv6 extension headers, and encapsulation, 96 bytes may cut needed fields or capture partial payloads. Test on sample traffic before operational use.
- `-c 100000` stops after 100,000 packets; `timeout` sends the stop signal after 300 seconds. When hitting the timeout, `timeout` may exit with code 124 even though the file was written; verify output messages and file validity before proceeding.
- Capture filters only select traffic; they do not inspect contents to strip secrets. Escalating depth requires change approval before relaxing caps.
- Hashing merely prints the digest. For **chain of custody**, store the hash in a protected manifest tied to collector identity and timestamp. SHA-256 detects tampering **relative to a trusted initial hash**, yet a hash alone does not prove who captured the data.

To avoid leftover plaintext, real environments should run captures via standard service accounts/orchestration directly onto encrypted volumes, moving files into secure vaults and cleaning temporary buffers. Never run examples against live traffic without proper scope and authorization.

### 6.1. Sizing Storage to Avoid Over-Retention

For classic PCAP format, rough size estimation:

~~~text
bytes_size ≈ packets_per_second × (saved_bytes_per_packet + 16) × seconds + 24
~~~

`16` is the per-packet record header and `24` is the classic PCAP global header; PCAPNG, metadata, compression, and real captures incur different overhead. At 8,000 packets/s averaging 96 saved bytes/packet for 3,600 seconds, the file reaches roughly **3.23 GB** (about **3.00 GiB**) before extra overhead. Even "header-only" captures reach gigabytes and hold sensitive metadata when run long.

Set concurrent ceilings on **duration**, **storage size**, **write rate**, **file count**, and **vault quota**, with early alerts before hitting limits so monitored services or disks aren't disrupted. File rotation caps size; **it never replaces retention policies or secure deletion**.

## 7. Handling, Masking, and Sharing Analysis Outputs

### 7.1. Separating Originals from Shareable Copies

- **Original:** preserved byte-for-byte with needed metadata, encrypted in the evidence vault with restricted permissions, hash, and manifest. Never edit in place to "remove usernames."
- **Working copy:** case-scoped copy with an owner and expiration date; may filter flows or slice subsets, yet remains classified sensitive.
- **Exported output:** prefer flow tables, statistics, charts, timelines, and summaries stripped of unnecessary fields. Release requires checking recipients, purpose, and remaining identifiable data.

When masking is needed, reduce timestamp precision, strip payloads, substitute addresses with temporary tokens, or aggregate into groups. If an endpoint must be linked across records, use controlled mappings or pseudonymization (e.g., keyed HMAC scoped per case); **pseudonymization is not anonymization**.

Exercise caution when rewriting bytes inside a PCAP: changing payloads, lengths, checksums, TCP sequences, or protocol structures can skew conclusions or break decoders. Sanitization tools must be protocol-tested; always label transformed files, retain controlled originals when forensically needed, and never claim "anonymized" just from swapping a few addresses.

### 7.2. Commonly Overlooked Leakage Paths

- Files opened in Wireshark on personal laptops, Downloads folders, desktop backups, or auto-synced cloud drives.
- Temporary files created while decompressing, decrypting, extracting HTTP objects, exporting CSV/JSON, or taking screenshots.
- PCAPs attached to tickets, emails, or object-storage links with overly permissive defaults.
- `SSLKEYLOGFILE`, decryption key files, certificate private keys, or passwords bundled alongside analysis docs.
- Filenames or PCAPNG comments containing customer names, emails, or asset addresses.
- Demo, training, or dev datasets copied from production captures without review.

Even reduced-field reports need audience limits and appropriate retention because DNS, IPs, timestamps, and hostnames can remain sensitive in organizational contexts.

## 8. Expiration, Deletion, and Legal Hold Exceptions

When `retention_until_utc` arrives, the lifecycle manager checks case status and valid exceptions before acting:

1. **No remaining basis to retain:** revoke access, delete from primary storage using approved mechanisms, handle related versions/copies, log deletion status, and verify independently.
2. **Continued need for investigation:** an authorized approver grants an extension with justification, scope, accountable owner, and next review date. Never let "under investigation" become infinite retention.
3. **Valid legal hold:** freeze deletion strictly for objects within hold scope, recording basis and approver; tighten access, review periodically, and release the hold once lifted.

**Logical deletion does not guarantee all bytes are gone.** Object versioning, cross-region replicas, snapshots, backups, caches, user downloads, and temp files persist. Procedures must track how long those copies live, how they are purged or age out, and how deletion is verified. Depending on storage media and policy, apply secure erase or **crypto-erasure** by destroying encryption keys—remembering crypto-erasure works only when the destroyed key is truly required to decrypt every copy and no independent plaintext copy exists.

**WORM/immutable storage** prevents evidence tampering while locked, yet also blocks early deletion. Configure appropriate lock periods upfront and design legal holds, retention locks, and deletion rules together; never choose "keep forever" to avoid deciding.

### 8.1. Auditable Cleanup Workflow

~~~text
Daily:
  1. List manifests past retention_until_utc.
  2. Check case status, legal holds, and approved extensions.
  3. Locate all object versions, replicas, working copies, and case exports.
  4. Delete per policy or flag objects awaiting backup aging.
  5. Re-verify access/existence and write deletion record.
  6. Alert custodian on deletion failures, missing metadata, or unmanifested files.
~~~

Deletion records should capture `case_id`, object/copy ID, storage tier, applied policy, timestamp, actor/job, outcome, and error code if any. Deletion audit logs follow a separate audit retention policy, holding minimal proof of execution without retaining expired payloads.

## 9. Practical Scenario: Suspected DNS Tunneling

An IDS/IPS alerts on a workstation issuing high volumes of anomalous DNS queries. Responders want to check for DNS data exfiltration.

**Step 1 — Start with telemetry.** Review DNS logs, query frequency stats, label lengths, record types, and target resolvers. Many patterns resolve without full PCAPs.

**Step 2 — If packet capture is required:** open a case, scope to the workstation/resolver IPs, bound duration and fields; recognize DNS names themselves may hold identifiers or exfiltrated data. Grant access solely to investigators.

**Step 3 — Preserve:** capture onto encrypted storage, record hash and scope, mark restricted, and apply case-type retention. During analysis, avoid pasting raw query sets into slides or general tickets.

**Step 4 — Report:** share counts of anomalous queries, rates, record types, time windows, and reviewed domains; supply raw query strings only to personnel genuinely needing evidence.

**Step 5 — Closeout:** check for legal holds or valid extensions; otherwise, at expiration purge originals, working copies, and exports per schedule, verifying no lingering copies remain.

Lesson from this scenario: **capture scope and purpose** govern security risk far more than choosing `.pcap` vs. `.pcapng`. One incident can combine long-term telemetry with very brief full PCAPs under distinct access and retention tiers.

## 10. Testing the Design and Handling PCAP Exposure Incidents

A retention pipeline is only trustworthy when tested end-to-end. Scenarios to drill:

| Test | Expected Result |
|---|---|
| Capture job exceeds time/size limit | Stops automatically; reports status without filling disk |
| User outside case attempts to read/download PCAP | Access denied; audit log records actor, resource, and outcome |
| Analyst generates export/derived file | Carries case ID, classification label, owner, and explicit expiry |
| PCAP expires with no hold | Deleted per policy; deletion record and verification exist |
| PCAP has valid legal hold | Not deleted; holds scope, approval, and review schedule |
| Storage uses versioning, replicas, and backups | Workflow discovers and manages copy lifecycles |
| Sensor temporarily loses connection to vault | Never falls back to unprotected plaintext storage; triggers alert |
| Restored from backup | Restored copy retains classification, IAM, and expiration policies |

If PCAPs or decryption keys are suspected exposed:

1. **Contain:** revoke sharing links and related sessions/tokens, suspend sharing permissions, preserve access logs. Do not destroy investigative evidence.
2. **Scope:** inventory affected files, versions, exports, accessors, potentially exposed data/credentials, time window, and systems.
3. **Mitigate impact:** revoke or rotate exposed tokens, passwords, or keys based on actual assessment; block further downloads and monitor for abuse.
4. **Coordinate:** escalate to IR, InfoSec, legal/privacy, and relevant owners; assess regulatory notification duties.
5. **Remediate:** fix IAM/lifecycle/export flaws, audit unintended copy paths, and update procedures, alerts, and drills.

Never automatically delete leaked evidence before assessing preservation needs; equally, never retain data indefinitely once investigative purposes end.

## 11. Operational Checklist Before Closing a Capture

- [ ] Have request/case ID, specific purpose, data owner, and approver.
- [ ] Tried flows, metrics, or logs first; when PCAP is needed, set reasonable scope, interface, filter, snaplen, and time/size caps.
- [ ] Verified capture target is encrypted with restricted access; no uncontrolled plaintext copies created.
- [ ] Recorded manifest, UTC timestamps, classification, original hash, and retention deadline.
- [ ] Protected transit, storage, decryption, downloads, and audit logs; managed decryption keys separately.
- [ ] Distinguished originals, working copies, and exports; reviewed shared outputs.
- [ ] Defined deletion handling for object versions, replicas, backups, snapshots, and temp copies.
- [ ] Confirmed any extension or legal hold, accountable owner, and review date.
- [ ] Verified expiration jobs, failure alerts, and deletion proof logs.

## 12. Self-Check Questions

**1. Why isn't filtering `port 443` enough to protect privacy?** Because it only selects traffic; IPs, timing, TLS metadata, and other fields remain sensitive, and payloads may be decrypted under certain conditions.

**2. If a PCAP expires on the primary bucket yet remains in snapshots, is deletion complete?** Not conclusively. Check snapshot, replica, and backup expiration schedules along with downloaded or exported copies.

**3. Should you edit the original file directly to strip cookies before investigating?** No. Preserve the untouched original in controlled storage; create a minimized working copy/export and label the transformation clearly.

**4. When can a PCAP be retained past default expiration?** Only with valid approved grounds such as a specific ongoing investigation, legal requirement, or legal hold, with defined scope, owner, and review cadence.

**5. Why doesn't a SHA-256 hash replace access controls?** Hashing checks integrity against a trusted digest; it does not encrypt contents, block unauthorized reads/downloads, or independently authenticate who created the file.

---

**Remember:** The investigative value of PCAPs comes from accurate observation at the right scope and time. Using them safely in network defense requires managing **minimal collection → encrypted storage → case-based access → controlled analysis → verified expiration/deletion** across both originals and all copies.
