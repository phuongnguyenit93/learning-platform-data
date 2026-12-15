# Evidence retention

## Objectives

Attack surface monitoring produces diverse evidence: asset inventories, endpoints and network ports, configuration changes, connection flows, identity logs, alerts, scan results, SBOMs, handling decisions, and incident investigation data. If evidence is deleted too early, overwritten, lacks context, or cannot prove integrity, organizations struggle to determine what changes occurred, reconstruct attack paths, and verify remediation.

Evidence retention is the activity of defining which evidence must be stored, where, for how long, who may access it, and how integrity is preserved across its lifecycle. The goal is maintaining sufficient data for detection, investigation, auditing, and control improvement while limiting unnecessary data retention.

After this lesson, learners will be able to:

- Classify monitoring evidence by purpose and sensitivity.
- Design retention schedules aligned with risk, business needs, and applicable obligations.
- Protect integrity, provenance, timing, and chain of custody of evidence.
- Manage access permissions, copies, backups, legal holds, and secure deletion.
- Test evidence retrieval and usability during incident investigations.

## 1. The role of evidence retention

An alert describes only what a system detected at a single moment. To understand an event, security teams often need prior states, configuration changes, the acting identity, connection sources, deployed artifacts, and remediation actions. Evidence must be retained long enough to correlate events over time, analyze trends, and confirm incidents are resolved.

In monitoring the attack surface, evidence typically answers:

- Which assets, endpoints, ports, or dependencies existed at the time of an event?
- How did configurations and exposure change, who made the change, and via which channel?
- Which identities accessed resources, from where, when, and with what permissions?
- Which network paths or data flows were used?
- Were monitoring tools operating completely and time-synchronized?
- How were containment/remediation measures applied and verified?
- Can decisions be reconstructed and outcomes proven after an incident?

Retention that is too short destroys investigative data; unlimited retention increases costs, privacy exposure, and breach surface. Policies must balance evidence needs against data minimization principles.

## 2. Classifying evidence to retain

Not all telemetry holds equal value or requires the same retention window. Classify by purpose, sensitivity, and likelihood of reuse:

| Evidence category | Examples | Purpose |
|---|---|---|
| Asset/configuration inventory | Cloud resources, hostnames, services, listeners, security groups, and owners | Reconstruct asset states and baselines |
| Change/audit events | Commits, deploys, IAM changes, firewall rules, API gateway updates | Determine who changed what and when |
| Network telemetry | Flow logs, DNS, proxies, WAF, firewalls, and connection metadata | Reconstruct access paths and exposure |
| Identity telemetry | Logins, token issuances, privilege changes, key creations, and revocations | Identify principals and credential activity |
| Endpoint/runtime telemetry | Processes, sockets, EDR alerts, container and workload events | Determine host/workload behavior |
| Security findings | Vulnerability scans, secret scans, SBOMs, API discovery, and policy violations | Track findings and handling status |
| Incident evidence | Timelines, forensic images, packet captures, export logs, and analyst notes | Investigation, reporting, and chain of custody |
| Response/remediation records | Containment actions, tickets, approvals, retests, and recovery evidence | Prove actions and outcomes |
| Monitoring health | Agent heartbeats, ingestion delays, dropped events, and pipeline errors | Assess telemetry completeness and reliability |

Separate routine operational data from investigative evidence requiring high preservation guarantees. Aggregate logs may suffice for dashboards yet prove inadequate for reconstructing events. For sensitive data or evidence potentially used in formal legal processes, apply dedicated controls per organizational policy.

## 3. Building a retention schedule

A retention schedule defines retention periods and expiration handling for each data category. Do not apply a single duration across all logs. Consider:

- Intended use: real-time monitoring, incident investigation, trend analysis, or auditing.
- Asset and data risk: public, internal, confidential, or restricted.
- Typical dwell time: incidents may be discovered days or weeks after occurrence.
- Business cycles: batch processing, reconciliation, peak seasons, and deployment calendars.
- Contractual, regulatory, and internal policy obligations applicable to the data type.
- Storage costs, query speed, compression capabilities, and replicas.
- Whether data may contain personal information, credentials, or sensitive payloads.
- Special preservation needs during incidents, investigations, or legal holds.

Example internal schedule design:

| Data type | Primary purpose | How to determine duration |
|---|---|---|
| Security alerts and triage records | Alert coordination and handling | Based on SLAs, investigation times, and recurrence-analysis needs |
| Identity/cloud audits | Reconstruct principal activity and control-plane changes | Based on privilege levels, criticality, and applicable obligations |
| Network flows/DNS/proxies | Trace connection paths and exfiltration | Based on asset sensitivity, detection latency, and volume |
| Endpoint/EDR events | Investigate process and host behavior | Based on criticality, queryability, and incident history |
| Asset/configuration snapshots | Compare baselines and drift | Retain versions required across change lifecycles and investigations |
| Scans/SBOMs/findings | Track component states and remediation | Tied to artifact lifecycles, releases, and audit needs |
| Incident evidence | Preserve specific event records | Based on case policies, legal holds, and owner approvals |
| Monitoring health | Prove source coverage | Based on effectiveness review cycles and blind-spot detection times |

Exact retention intervals must be determined by the organization based on actual obligations and risk assessments. The table above is a design framework, not default legal mandates.

## 4. Ensuring provenance and integrity

Evidence has value only when its origin can be established and unauthorized modification can be ruled out. Each critical record or dataset should carry metadata:

- Unique Evidence ID and evidence type.
- Origin: system, account, host, service, sensor, or collector identity.
- Event timestamp and collection timestamp, with timezone or time standard.
- Scope: asset, environment, tenant, region, and queries/filters used.
- Tool, version, configuration, and source health state.
- Person or service performing export, transfer, and storage.
- Appropriate checksums/hashes, signatures, or integrity verification mechanisms.
- Data classification, access permissions, retention class, and legal hold status.

Synchronize clocks across log sources using trusted time mechanisms and monitor drift. Retain both event timestamps and ingestion timestamps to identify delayed logs. If sources can re-record or emit duplicates, document how deduplication works while preserving links to originals.

For investigative evidence, store originals in read-only storage or appropriate immutable/WORM mechanisms. Compute hashes at collection time and re-verify after transfers, copies, or exports. Log every access and metadata modification. Never edit originals directly to add annotations; store analyst notes or working copies separately linked via Evidence ID.

## 5. Chain of custody for incident evidence

Chain of custody records who collected, accessed, transferred, copied, and retained evidence, when, and for what purpose. This is especially important for packet captures, forensic images, authentication data, cloud snapshots, and exports supporting formal investigations.

A custody record should include:

| Field | Content |
|---|---|
| Evidence ID | Unique identifier and case link |
| Description | Description of data, asset, and time range |
| Collector | Person or service performing collection |
| Collection method | Tool, command/procedure, and version |
| Timestamp | Collection time, timezone, and source clock |
| Integrity | Hash/checksum, signature, or verification result |
| Storage location | Controlled and classified repository |
| Transfer history | Sender/recipient, timestamp, and purpose |
| Access history | Accessor, action, and outcome |
| Retention/hold | Expiry, review date, and hold status |

Only authorized individuals on assignment may access sensitive evidence. Use protected transfer channels, encrypt in transit and at rest, and verify hashes upon receipt. Never send forensic images, tokens, or sensitive logs over ordinary messaging channels.

## 6. Storage architecture and tiering

Design storage around access frequency and integrity requirements:

- **Hot storage:** recent data needing fast queries for alerting, triage, and active investigations.
- **Warm storage:** data needing periodic queries, trend analysis, or retrospective investigations.
- **Archive:** infrequently accessed data kept per retention schedules or preservation mandates.
- **Evidence vault:** dedicated zone for incident evidence with strict access controls, auditing, and integrity preservation.

Tiering must preserve retrieval within target timeframes. If restoring from archive takes hours, incident response procedures must account for that latency. Periodically test reading back data, verifying hashes, and restoring copies.

Enforce encryption in transit and at rest, separate key management, role-based access control, and least privilege. Separate storage administration privileges from investigative privileges to reduce the risk of one account altering evidence and deleting audit trails. Enable auditing on reads, exports, policy changes, and deletions.

## 7. Access control and protecting sensitive data

Evidence can contain IP addresses, user identifiers, session IDs, request payloads, customer data, credentials, or internal architectural details. Retention policies must pair with data classification and access controls.

Principles to enforce:

- Collect only fields required for monitoring or investigation.
- Mask or strip tokens, passwords, cookies, and unneeded sensitive data.
- Segment roles: SOC, incident responders, auditors, system owners, and storage admins.
- Use approved just-in-time access for highly sensitive evidence.
- Audit every read, export, share, and permission change.
- Separate analysis workspaces from original evidence stores.
- Control copies when exporting to external tools or third-party providers.
- Periodically review permissions and revoke access when users change roles.

If evidence must be shared with vendors or external investigators, define purpose, scope, sharing basis, duration, safeguards, and deletion obligations. Never send full logs when a filtered event subset suffices.

## 8. Backups, replication, and expiration deletion

Actual retention must account for all copies: primary storage, replicas, backups, snapshots, caches, exports, archives, and copies in downstream tools. Deleting the primary copy does not eliminate data across the entire system.

Lifecycle design includes:

1. Assigning a retention class upon evidence creation or ingestion.
2. Synchronizing policies across primaries, replicas, backups, and archives.
3. Automatically flagging expiring data and generating reports for owners.
4. Checking for legal holds or incident holds before deletion.
5. Securely deleting per storage capabilities and encryption key management.
6. Recording deletion outcomes, scope, timestamps, and processed systems.
7. Verifying downstream copies and backups expire on their respective schedules.

If using crypto-shredding, ensure keys apply strictly to the data in deletion scope and no copies of the keys remain elsewhere. For immutable backups, data may persist until the backup cycle ends; policies must state maximum persistence and restrict access during that period.

Never delete data under a legal hold or incident hold. Once a hold is lifted, recalculate expiries per policy and record the approver. Establish an exception workflow when systems cannot delete on schedule, notifying data owners.

## 9. Legal holds and special preservation

During serious incidents, internal investigations, audit requests, or legal proceedings, certain evidence may require preservation beyond normal schedules. Legal holds/incident holds require specific scope, owners, legal/policy basis, start times, approvers, and release conditions.

When activating a hold:

- Identify Evidence IDs, systems, accounts, time ranges, and related copies.
- Suspend deletion jobs or lifecycle policies within the designated scope.
- Preserve hashes, metadata, audits, and chain of custody.
- Restrict who can modify or release the hold.
- Periodically review whether hold scope remains necessary.
- Release holds only with audited approval, then reapply the retention schedule.

Avoid overly broad holds that keep unrelated data indefinitely. If evidence contains personal data or third-party secrets, coordinate with authorized roles per organizational policy to determine appropriate preservation and access controls.

## 10. Testing retrieval and restoration capabilities

An evidence repository holding data is useless if records cannot be located or read in time. Test periodically:

- Can records be queried by Evidence ID, asset, principal, event time, and incident ID?
- Can timelines be reconstructed across multiple sources with known clock skew?
- Are hashes/checksums verified after archiving or restoration?
- Do logs carry complete source, tool, and scope metadata?
- Can incident responders gain timely access under emergency workflows?
- Can backups and archives be restored within target timeframes?
- Are ingestion gaps, dropped events, and offline sensors detected?
- Are deletion and hold actions logged, verified, and reported?

Conduct retrieval drills using a sample case: pick a closed incident, reconstruct a time window, pull identity/network/config logs, verify hashes, and build a timeline. Do not use real sensitive data outside approved drill scopes.

## 11. Example: investigating an unauthorized endpoint change

Monitoring detects a new export endpoint published on a public hostname. Responders need to determine who created the route, when exposure changed, which sources accessed it, and what data may have been returned.

The evidence store holds API gateway audits, cloud control-plane events, DNS record history, WAF/access logs, identity events, and before/after endpoint baselines. Each source records event timestamps, ingestion timestamps, asset ID, region, query scope, and source metadata. The incident responder creates an Evidence ID for the exported dataset, computes hashes, stores originals in the evidence vault, and logs chain of custody when transferring to investigators.

The team correlates change events with commits and determines the listener was widened outside approved change records. Access logs show requests from sources outside partner networks. Responders preserve relevant evidence, inspect authorized response metadata, narrow the listener, and verify the endpoint is unreachable from unintended source zones.

After the investigation, data is classified: operational audits and logs continue on standard retention schedules; incident-related evidence sets remain under hold; temporary exports in the analysis workspace are deleted per procedure after confirming originals are preserved. Deletion and hold-release outcomes are recorded in the case record.

## 12. Operational metrics

Evaluate retention programs with these metrics:

| Metric | Meaning |
|---|---|
| Evidence source coverage | Percentage of critical sources with retention policies and complete metadata |
| Ingestion completeness | Percentage of events received relative to emitting sources or control estimates |
| Retention compliance | Percentage of data retained/deleted per approved schedules |
| Retrieval success | Percentage of retrieval/restore requests succeeding |
| Integrity verification pass | Percentage of evidence sets passing hash or signature checks |
| Chain-of-custody completeness | Percentage of evidence cases with full collection and transfer histories |
| Legal hold accuracy | Percentage of holds with owners, scopes, approvals, and reviews |
| Expired data backlog | Volume or count of overdue records awaiting processing |
| Access review completion | Percentage of evidence-store access rights reviewed on schedule |

Track storage costs alongside utilization and risk. Never shorten retention merely to save money without evaluating investigative impact and obligations. Nor treat long retention as success if data lacks purpose or cannot be retrieved.

## 13. Common mistakes

- **One duration for all logs:** fails to reflect differences among routine telemetry, audits, and incident evidence. Classify by purpose and risk.
- **Not storing source metadata:** makes it hard to know who collected what, when, and with which tool. Attach provenance at ingestion.
- **Not verifying integrity:** data can be altered undetected. Use hashes/signatures and storage auditing.
- **Protecting only primary copies:** replicas, backups, and exports may still retain data. Manage full copy lifecycles.
- **Not checking legal holds:** automated deletion jobs can wipe evidence needing preservation. Check holds prior to deletion.
- **Keeping everything indefinitely:** inflates costs and privacy risks. Set purposes, retention classes, and deletion workflows.
- **Storing secrets in logs:** creates new credential exposure vectors. Mask or strip prior to storage.
- **Not testing restores:** archives may be corrupt or lack access permissions. Run periodic retrieval drills.
- **Overly broad administrative permissions:** one person could alter or delete evidence. Separate roles and audit actions.
- **Not recording chain of custody:** makes transfer history difficult to prove. Use unified Evidence IDs and transfer records.

## 14. Evidence retention checklist

- [ ] Classify alerts, audits, network, identity, asset, finding, and incident evidence.
- [ ] Define purpose, owner, data classification, and retention class for each source.
- [ ] Build retention schedules based on risk, business needs, and applicable obligations.
- [ ] Record source, event time, ingestion time, scope, tool version, and Evidence ID.
- [ ] Protect integrity with hashes/signatures and controlled storage of originals.
- [ ] Maintain chain of custody for investigative evidence and transfers.
- [ ] Encrypt data, enforce least privilege, and audit all access operations.
- [ ] Account for replicas, backups, archives, caches, and exports.
- [ ] Check legal/incident holds prior to expiration deletion.
- [ ] Maintain secure deletion workflows and deletion verification evidence.
- [ ] Periodically drill retrieval, restoration, and integrity verification.
- [ ] Track ingestion completeness, retrieval success, retention compliance, and access reviews.

## Conclusion

Evidence retention preserves the ability to reconstruct attack surface changes and incidents for as long as needed. An effective policy classifies data by purpose, sets durations based on risk and obligations, protects provenance and integrity, and governs access, copies, holds, and secure deletion. Regular retrieval and restoration testing ensures evidence is ready when investigations strike while limiting retained data.
