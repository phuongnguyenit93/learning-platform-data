# Database leak detection

A database leak occurs when data in a database or one of its copies is accessed, copied, or exposed without authorization. An incident can start from a compromised database account, an application vulnerability, misconfigured cloud permissions, a publicly exposed backup, or an abused data export job. Therefore, monitoring logins to the database server alone is not enough.

In an authentication system, the users table may contain usernames, emails, password hashes, salts, algorithm parameters, password reset tokens, and session information. If password hashes are stolen, an attacker can attempt offline password guessing without sending requests to the system. Per-password unique salts and high-cost password hashing algorithms such as Argon2id help slow that process down, but they do not render exposed data harmless.

The goal of incident detection is to spot anomalous behavior early, identify potentially affected data and accounts, trace the access path, and preserve sufficiently reliable evidence for investigation. It is necessary to distinguish three levels: signs of unauthorized access, evidence that data has been exfiltrated, and evidence that data has been published or transferred to an unauthorized party. A strange query is a signal to investigate, but on its own it does not prove that data has left the system.

After this lesson, learners will be able to:

- Recognize signs of anomalous database access and exfiltration.
- Correlate database logs with application, identity, network, and cloud service logs.
- Triage alerts to distinguish legitimate jobs from suspicious behavior.
- Determine exposure scope, prioritizing password hashes and account recovery data.
- Perform initial detection, evidence preservation, and containment steps.

## 1. Identify where data can be exposed

The investigation scope must include the primary data and every copy that may contain the same information. A well-protected production database can still be exposed through a backup, snapshot, replica, or export file with weaker access controls.

| Data surface | Examples | Signals to monitor |
| --- | --- | --- |
| Primary database | `users`, `credentials`, `sessions` tables | Connections from unfamiliar identities or hosts; bulk read queries; new privilege grants |
| Read replica | Replicas for reporting or analytics | Unusual reader accounts; sharp spikes in read traffic; newly created replicas |
| Backups and snapshots | Dump files, volume snapshots, automated backups | Off-schedule snapshot creation; sharing policy changes; large-volume downloads |
| Export files and data lakes | CSV, Parquet, object storage, analytics warehouses | New export jobs; writing files to unfamiliar buckets; external file downloads |
| Logs and caches | Query logs, application caches, debug copies | Sensitive data appearing in logs; unauthorized access to logs or caches |

Some leaks do not require logging directly into the database. For example, an attacker might find a publicly accessible bucket containing a dump file, retrieve a snapshot through a compromised cloud identity, or access export files on a reporting server. Therefore, the asset inventory for monitoring must be built from actual data flows: where the database creates copies, who can read those copies, and which services receive the data.

## 2. Signals indicating the database may be compromised

No single indicator always proves a leak. The highest-value signals usually emerge when correlating identity, action, access source, data volume, and destination.

| Signal group | Observed examples | Investigative significance |
| --- | --- | --- |
| Database authentication | Successful login from a new IP, host, or location; multiple failures followed by success; connections during off-peak hours | May indicate compromised credentials or an unfamiliar workload |
| Privileges and identities | Creating new users; granting broad read permissions; adding roles; modifying service account permissions | May be preparation for reading data or maintaining persistent access |
| Data queries | Full-table reads; large row scans; querying the credentials table; using dump, `COPY`, or out-of-process export commands | May indicate data harvesting activity |
| Traffic and volume | Spikes in rows returned, bytes transferred out, or connection counts | May indicate data is being extracted; must be compared against baseline |
| Cloud activity | Creating snapshots; changing bucket policies; calling APIs to list or download objects; unusual KMS key decryption | May indicate copies of the database are being accessed |
| Network | Database or export server sending large data volumes to unapproved destinations | May indicate a data exfiltration path |
| Application | Rising SQL errors; altered query patterns; SQL injection indicators; service accounts exhibiting unusual behavior | May be the entry point or a sign of application abuse |
| Monitoring controls | Audit logging disabled; logging configuration modified; logs stop flowing to centralized storage | May indicate tampering to cover tracks or a severe visibility gap |
| External signals | Customers report account takeovers; data appears on forums or sharing services | May confirm impact scope, but usually arrives late |

Pay special attention to authentication-related tables and columns: password hashes, salts, hash algorithms and versions, cost parameters, peppers if used, password reset tokens, session tokens, API keys, and MFA data. Not all fields share the same sensitivity level. For instance, salts do not need to remain secret for password hashing to work properly, yet exposing both hashes and salts still facilitates offline guessing.

### Notable behavioral sequences

A single isolated alert may be noise. A consecutive chain of events usually carries much higher confidence:

1. A new identity logs into the database from a host never used before.
2. That identity is granted additional read privileges or uses a broad-scope role.
3. It reads a large number of rows from the users or credentials table.
4. An export job creates a file in object storage or a new snapshot.
5. The file is downloaded, shared publicly, or transmitted to an unfamiliar network destination.

If this sequence occurs within the same time window and shares the same identity, workload, or source address, suspicion increases significantly. Preserve the relationships between events rather than storing only independent alerts.

## 3. Collect sufficient logs for detection and investigation

Effective detection depends on logs answering: who performed the action, from where, at what time, what data was affected, whether the action succeeded, and where the data went.

| Log source | Useful fields |
| --- | --- |
| Database audit | Timestamp, user/role, database, client address, application name, session ID, action type, table/column, success status, row count or volume if supported |
| IAM and identity systems | User or service principal, logins, MFA, tokens issued, roles granted, permission changes, and timestamps |
| Cloud control plane | Snapshot creation/deletion, bucket policy changes, object downloads, replica creation, KMS operations, and audit configuration changes |
| Network flow and DNS | Source, destination, port, volume, connection time, queried domain names |
| Application and API | Request ID, calling user or service, endpoint, status, errors, query fingerprint, and executing workload |
| Export/backup systems | Requester, schedule, data source, row count, file size, storage location, and downloading identity |

Enable auditing for sensitive actions such as authentication, privilege changes, reading credentials tables, snapshot creation, exports, and logging configuration changes. If the database cannot log rows returned or bytes transferred, combine query audits with connection metrics, I/O metrics, application logs, and network flows. Do not assume that logs from all database management systems provide the same fields.

Ship logs to a centralized location with access permissions separate from the database. Restrict who can modify or delete logs; enable alerts when the log pipeline stops; synchronize clocks across systems so timelines can be reconstructed. For severe incidents, immutable logs or logs stored in an independent administrative account help reduce the risk of evidence being altered alongside a compromised system.

Logs can also become a new data leak vector. Do not log passwords, password hashes, session tokens, API keys, or full queries containing sensitive parameters in application logs. Prefer logging query fingerprints, table names, action types, identities, and metadata needed for investigation; mask or strip parameter values. Protect logs according to their sensitivity level and set retention periods aligned with investigative requirements.

## 4. Build detection rules

First, establish a baseline for each workload: which identities normally connect, from which hosts, during which hours, which tables they read, and what typical data volumes look like. Baselines must be updated in a controlled manner when deployments or new jobs are introduced. A service account should not be allowed to read every table simply because it has existed for a long time.

Starter rules may include:

**Successful login from a new source.** Alert when a database principal accesses the database from an unapproved address or workload, especially after a series of failed logins, outside normal operating schedules, or shortly after credentials were changed.

**Bulk reads of sensitive data.** Alert when a principal reads the `users` or `credentials` table with row counts, data volume, or frequency exceeding the baseline. Raise priority if the query reads many columns, uses an export command, or the principal does not belong to an approved authentication or reporting service.

**Privilege changes prior to data reads.** Correlate user creation, role grants, permission changes, or new credential creation with data read queries appearing immediately afterward.

**Off-process snapshots or exports.** Alert when a snapshot, dump file, or export file is created off-schedule, by an unfamiliar identity, in a new storage location, or with a broader sharing policy than prescribed.

**Data access after obtaining a copy.** Combine object download events, KMS decryption, snapshot downloads, and network egress to detect a database copy being moved outside the control boundary.

**Loss of observability.** Alert when auditing is disabled, a log sink is modified, log deletion permissions are granted, or the log stream stops sending data for an abnormal duration.

The example below is pseudocode illustrating a rule for reading sensitive data. Event names and fields must be adapted to the database management system and SIEM platform in use:

~~~text
IF action IN (SELECT, COPY, EXPORT)
AND table IN (users, credentials, password_resets)
AND principal NOT IN approved_principals
AND (
    rows_returned > baseline_rows_for(principal, table)
    OR bytes_returned > baseline_bytes_for(principal, table)
    OR export_destination NOT IN approved_destinations
)
THEN create_alert(
    severity = HIGH,
    include = [principal, source, table, action, time, session_id]
)
~~~

Thresholds must be based on actual behavior. A small system might consider a few thousand rows anomalous; an analytics warehouse might legitimately read millions of rows in a single job. Using one fixed threshold across all environments will either generate excessive noise or miss suspicious activity. Combine multiple attributes: identity, source, table, timing, volume, destination, and recent privilege changes.

High-severity alerts are not needed for every read of the `users` table. A login service needs to read a single record to verify a password. Distinguish per-account lookup queries from bulk scans; distinguish application service accounts from administrative or export accounts; and verify whether a job has an approved ticket, schedule, owner, and destination.

## 5. Alert triage and incident severity classification

When an alert fires, the on-call responder must reconstruct context before drawing conclusions. Follow this sequence:

1. **Verify identity:** Which user, service, or automated job does the principal belong to? Are there inherited roles or newly granted permissions? Was the credential recently rotated, created, or used from an unusual location?
2. **Verify source:** Is the IP, host, container, CI/CD runner, or workload on the allowed list? Was there an approved deployment or maintenance change?
3. **Verify action:** Was the query merely submitted or did it execute successfully? Which tables and columns did it read? How many rows or bytes were returned? Did it create a dump, snapshot, or export file?
4. **Trace destination:** Which bucket, disk, replica, or host was the data written to? Are there corresponding downloads, public shares, KMS decryptions, or outbound network traffic?
5. **Expand timeline:** Prior to the query, were there anomalous logins, SQL injection, privilege grants, or secret changes? After the query, was there suspicious login activity against user accounts?
6. **Document evidence:** Save the query ID, session ID, principal, source, time range, asset names, related logs, and verifier. Clearly record what has been confirmed and what remains unknown.

The following classification can be used to standardize response:

| Level | Evidence | Action |
| --- | --- | --- |
| Informational | Legitimate job with minor deviation from baseline and verified owner, schedule, source, and destination | Document reason; update baseline if the change is legitimate |
| Medium | Anomalous login or query observed, but no confirmed successful access to sensitive data or signs of exfiltration | Investigate further; increase monitoring on the related principal and source |
| High | Successful access to large volumes of sensitive data by an unauthorized identity or workload; signs of copy creation | Activate incident response workflow, isolate access, and scope affected data |
| Critical | Evidence that data was downloaded, publicly shared, or appeared in an unauthorized location; may include hashes and authentication tokens | Coordinate incident response, preserve evidence, block further access, and assess notification obligations |

A successful read query does not automatically mean data was exfiltrated. Conversely, the absence of large network traffic is not sufficient to conclude no leak occurred: data could be extracted in many small batches, via a snapshot, or through another cloud service. Conclusions must rely on multiple sources of evidence and explicitly state observability limitations.

### Common legitimate causes of false positives

Backups, scheduled reports, ETL, migrations, index creation, disaster recovery, and performance testing can all generate large queries or high traffic. Before downgrading an alert, verify all factors: executing identity, schedule and ticket, execution source, authorized dataset, output location, and owner. Never exclude an IP or principal from all rules simply because it has run legitimate jobs in the past; valid accounts can still be compromised.

## 6. Example investigation of an anomalous data read

Suppose the SIEM detects at 02:14 that a service account named `report-exporter` connected to the database from a CI runner that had never appeared before. This principal read the `users` table at a volume far above its baseline. A few minutes later, cloud audit logs recorded a new object in a bucket outside the reporting workflow, followed by a KMS decrypt operation and a large download from an address outside the allowlist.

One should not look solely at the `SELECT` query and conclude the database has been stolen. The investigator must cross-check:

- Does the CI runner belong to an approved pipeline? Were there recent source code or pipeline configuration changes?
- Who was the `report-exporter` credential issued to, is it used by other workloads, and was it recently exposed in logs or environment variables?
- Which tables and columns did the actual query read? Did it include password hashes, tokens, or personal information?
- In which bucket was the object created, who has read access, who downloaded it, and which KMS key was used?
- Is there a corresponding reporting ticket? Do the filename, size, timing, and download destination match a legitimate job?

If the pipeline owner confirms there is no approved job, the runner is not part of company infrastructure, and the object was downloaded externally, this constitutes strong evidence of unauthorized access and exfiltration. The response team must preserve logs and object metadata, disable or restrict the abused credential, block the related transfer path, lock down object access, and search for other copies. Then compile the list of read tables and columns to identify affected user cohorts and data types.

If verification shows the runner is newly deployed under a valid ticket, the object resides in an approved bucket, and the download was performed by the reporting system, the alert can be closed after documenting verification evidence. The baseline should only be updated once the owner, schedule, and storage destination are confirmed.

## 7. Initial actions when a database leak is suspected

Response requires coordination across database, application, infrastructure, security, and data owner teams. The exact sequence depends on incident severity, but the following actions usually need to happen early:

1. **Activate incident response and build a timeline.** Record detection time, original alert, responders, involved systems, and decisions made.
2. **Preserve evidence.** Export audit, IAM, cloud, network, and application logs; retain query IDs, snapshot metadata, object metadata, and permission configurations. Protect evidence copies from modification or deletion. If emergency isolation is needed, record the action and timestamp immediately before or after executing it.
3. **Block the abused access path.** Disable compromised principals or tokens, narrow permissions, block access sources, and restrict egress according to the response plan. Avoid causing broader service disruption than necessary before understanding dependencies.
4. **Lock down exposed copies.** Revoke public sharing permissions, isolate buckets or export files, restrict access to snapshots and replicas, and preserve metadata needed for investigation.
5. **Determine affected data and users.** Cross-reference tables/columns, access times, row counts, created copies, and receiving destinations. Distinguish data that was merely potentially accessible from data with evidence of exfiltration.
6. **Address credential risks.** If password hashes were exposed, treat the hashes of the affected accounts as compromised. Assess the algorithm, cost parameters, hash age, and whether a pepper was exposed; require affected users to set new passwords per the response plan. Revoke sessions or tokens if they were part of the exposed data or are at risk of being used. Rotate relevant service credentials and keys.
7. **Coordinate notification and recovery.** Legal, privacy, and security teams assess notification obligations under applicable contracts and regulations. Restore access only after the root cause is remediated, configurations are verified, and monitoring is heightened.

When password hashes are exposed, make clear to the response team that salts are not secret keys and having a salt does not prevent offline guessing. Hashes generated with a dedicated password hashing algorithm at appropriate cost increase the cost of guessing passwords, but weak passwords can still be recovered. If the system uses a pepper, verify whether the pepper is stored separately from the database and whether that key was accessed. Never send exposed hashes or tokens via email, public tickets, or unprotected communication channels.

Do not immediately delete dumps, snapshots, or logs upon discovery just to clean up the system. First coordinate evidence preservation and access containment. Subsequent deletion of copies must follow response team decisions and data retention policies.

## 8. Designing systems for better detectability

Preventive controls also make detection signals clearer:

- Grant least-privilege permissions to each service account. The login service should only read fields needed to verify accounts; reporting jobs should not have permission to read password hashes without a clear business justification.
- Separate identities for applications, migrations, backups, analytics, and administration. Avoid sharing one database account across multiple workloads because it hinders attribution when anomalous queries occur.
- Restrict permissions to create snapshots, dumps, exports, download objects, and decrypt with KMS. Monitor changes to bucket access policies and backup sharing permissions.
- Encrypt backups and stored data with separate key management, while auditing actual read permissions. Encryption at rest does not prevent a legitimate permission holder or a compromised credential from reading data.
- Enable auditing on sensitive tables and actions; periodically verify that logs are still delivered, searchable, and cannot be altered or deleted by database principals.
- Clearly identify each automated job with its own service principal, tagged with owner, schedule, and approved destination. This helps distinguish legitimate activity from abuse.
- Minimize stored data and retention duration. Do not place tokens, passwords, or hashes in logs, caches, or export files unnecessarily.
- Maintain secure password hashing. Use dedicated algorithms such as Argon2id, bcrypt, scrypt, or PBKDF2 with appropriate configurations; generate a unique salt per password and store algorithm metadata so hashes can be upgraded. These measures reduce risk if hashes are stolen, but do not replace access control, backup encryption, and monitoring.

## 9. Testing detection capabilities

A rule is only useful when source logs are active and alerts reach the right responders. Testing can be conducted in a staging environment using synthetic data:

1. Use a test principal to connect from an unapproved source and verify the anomalous login alert.
2. Read a synthetic number of rows exceeding baseline from a test credentials table and verify the bulk read alert.
3. Create a test snapshot or export file through the approved process, then attempt a permission change or access from an unapproved identity to verify cloud alerts.
4. Interrupt the log stream in the test environment and verify that the system alerts on loss of observability.
5. Verify whether on-call responders can trace back from the alert to the principal, session, query, object, and network event.

Do not use real user data or attempt to export production data to test rules. Track metrics such as time from event to alert, percentage of sensitive events attributable to an identity, log ingestion latency, time to scope impact, and number of verified false positives. Whenever schemas, workloads, or data pipelines change, re-test related rules.

## 10. Scenario exercise

An alert reports that a reporting service database account logged in at 01:30 from a new host. This account read 40 times more rows from the `users` table than its usual daily volume. Around the same time, cloud audit logs recorded a new snapshot. There are no logs yet confirming whether the snapshot was downloaded.

Answer the following:

1. Which facts are confirmed, and which points remain only suspicions?
2. Which logs or systems do you need to inspect to determine whether the snapshot was accessed?
3. What information must be collected to determine whether password hashes or tokens are in scope?
4. What initial containment actions can be taken while still preserving evidence?

**Suggested answer:** Currently confirmed are the login from a new source, the high-volume read query, and the snapshot creation. There is not yet sufficient evidence to conclude the snapshot was downloaded externally. You need to inspect the identity that created the snapshot, sharing permissions, object/snapshot access logs, KMS operations, network flows, and backup or reporting tickets. Cross-reference the read tables and columns against the schema to determine whether password hashes, tokens, or personal data were included, while verifying whether the query succeeded and the actual row count. You can preserve logs and metadata, disable the principal if abuse is confirmed, restrict snapshot read permissions, and increase monitoring on related sources. All conclusions must clearly separate verified facts from what remains undetermined.

Effective database leak detection requires observing the entire path of the data: from the database, through backups and export services, to storage locations and recipients. When logs tie actions to identities, sources, and destinations, the response team can detect incidents earlier, scope impact more accurately, and handle affected password hashes and related credentials appropriately.
