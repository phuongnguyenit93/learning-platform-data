# Protecting Sensitive Data in Dumps and Diagnostic Recordings

Dumps and diagnostic recordings help investigate JVM incidents, yet they can also contain sensitive data processed by the application. Heap dumps and core dumps can store raw memory contents; thread dumps can reveal thread names, stacks, locks, and operational context; JFR can record runtime events, stack traces, and metadata; logs, GC logs, and support bundles can contain paths, endpoints, configurations, or application-written details. Any artifact generated for debugging must therefore be treated as sensitive data until classified and protected.

Within module **RUNTIME_RESOURCE_MANAGEMENT**, investigating resource exhaustion often requires heap dumps, thread dumps, JFR, GC logs, or core dumps. Protecting these artifacts is part of resource lifecycle management: controlling who can generate and read them, where they are stored, how they are transmitted, how long they are retained, and how they are deleted. The objective is to preserve enough technical evidence to find root causes without exposing application data or introducing extra risk during incident response.

## 1. Why Are Dumps and Diagnostic Recordings Sensitive?

A Java process can simultaneously hold data for many requests and tenants. When capturing process state, an artifact can include data unrelated to the incident that happened to reside in memory or log buffers.

The risk extends beyond raw payloads. Artifacts can also disclose:

- Service names, hostnames, IPs, ports, and topology.
- Filesystem paths, filenames, and deployment layout.
- Class names, package names, method names, and library versions.
- SQL statements, query plans, table/column names, and transaction contexts.
- Thread names, lock owners, queue states, and call histories.
- JVM flags, system properties, and environment metadata.
- Activity timestamps, tenant/workload classes, and load patterns.

Never assume an artifact contains only harmless technical data. Classify based on its potential to expose contents and system structure before storing or sharing.

## 2. Classifying Common Artifacts

| Artifact | Primary Contents | Key Risks to Note |
|---|---|---|
| Heap dump (HPROF) | Object graph and heap data | Strings, objects, request payloads, tokens, PII |
| Core dump | Process memory and native state | May contain full heap, native memory, secrets, and in-flight data |
| Thread dump | Threads, stacks, monitors, and locks | Thread names, classes, methods, endpoints, or strings in diagnostic text |
| JFR recording | JVM events, allocations, threads, I/O, and stacks | Runtime metadata, stacks, file/network details, and custom event fields |
| GC log | GC cycles, heap/regions, and pauses | Runtime metadata, paths, configs, or JVM arguments if bundled |
| Application log | Application-emitted events | Tokens, request data, SQL parameters, and exception messages |
| Support bundle | Multiple logs, configs, dumps, and metadata | Aggregation of many sensitive sources with hard-to-audit scope |

Having the same filename does not guarantee identical sensitivity. Actual contents depend on JDK, collector, profiler, custom events, logging framework, and how the application writes data.

## 3. Heap Dumps Can Contain Verbatim Application Data

A heap dump captures the object graph at capture time. If a `String` containing an access token, session cookie, email, phone number, request body, or customer data is still referenced, that data can appear in the dump.

Heap dumps can also contain:

- Byte arrays or char arrays holding payloads.
- Objects holding credentials or key material.
- Cache entries and session state.
- JDBC parameters, query strings, or response buffers.
- Queued tasks holding request contexts.
- Objects already processed yet still reachable.

You cannot rely on a response having been sent to conclude data is gone from the heap. Objects may still be cached or held by thread-locals, queues, or other references.

## 4. Core Dumps Have Broader Scope Than Heap Dumps

Core dumps typically save a process memory image and state upon crashing. For a JVM, the artifact can contain heap, native memory, thread stacks, direct buffers, TLS/native library state, and many other memory regions.

Core dumps can expose data not fully covered by heap dumps, such as native buffers or C/C++ library state. Therefore, treat core dumps as highly sensitive artifacts and restrict access strictly.

Do not run ordinary text redaction tools on core dumps. When analysis is required, use a controlled forensic environment and keep the original intact.

## 5. Thread Dumps Also Contain Information Requiring Protection

Thread dumps usually print thread names, states, stack frames, monitors, and locks. Standard dumps generally do not print all local variables or object contents on stacks, yet they can still reveal:

- Thread names embedding tenant, user, or job identifiers.
- Internal class, method, and package names.
- File paths or endpoint names embedded in stack context.
- Lock/monitor owners and relationships across threads.
- SQL or sensitive details if libraries place them into thread names, exceptions, or diagnostic text.

Thread dumps usually hold less payload data than heap/core dumps, but should not be treated as public. Apply access controls and retention like other operational artifacts.

## 6. What Can JFR and Profiler Recordings Contain?

Java Flight Recorder records runtime events such as thread scheduling, allocations, GC, lock contention, I/O, and stack traces depending on settings. Custom JFR events emitted by applications or libraries can log extra fields.

Events can disclose:

- Class and method stacks.
- Thread names and thread groups.
- File paths, socket peers, or hostnames depending on event type.
- Allocation sizes and object types.
- Timing, lock contention, and runtime behavior.
- Custom event fields supplied by application code.

JFR is not by default a full copy of every request payload. Even so, review exact enabled event settings and custom event schemas; do not assume a recording cannot hold sensitive data.

## 7. GC Logs Are Usually Less Sensitive but Still Require Inspection

GC logs primarily record timestamps, collection types, heap regions, pause durations, worker counts, and JVM management info. A GC log itself is typically not where request bodies live.

Risks can arise when:

- JVM arguments or system properties are packaged into support bundles.
- File paths, hostnames, or container metadata are logged alongside.
- Custom logging mixes application context into the same file.
- Log collectors attach environment variables or labels containing sensitive data.

Do not combine GC logs with the full startup environment and share them as a harmless file. Inspect bundles before sending externally.

## 8. Application Logs and Exception Messages Are Common Leak Vectors

Dumps are not the only source. Debug logs or exceptions can directly print sensitive data:

- Authorization headers, cookies, or bearer tokens.
- Passwords, API keys, and connection strings.
- Request/response bodies.
- SQL statements with parameters.
- File paths, user input, and object `toString()` outputs.
- Exception messages returned by remote services.

Use an allowlist for logged fields. Log error categories, operation names, durations, payload sizes, or checksums rather than raw content. Redact at the point of emission before data enters the logging pipeline.

## 9. Secrets Can Appear in JVM Arguments and Environment Variables

Avoid passing passwords or tokens via command-line arguments like `-Ddb.password=...` whenever possible. JVM command lines can be read by admin tools, process inspection, or pulled into support bundles.

Environment variables can also be collected by diagnostic scripts, container inspection, or crash-support tooling. Use a secret manager or properly permissioned file mounts and avoid dumping the entire environment to logs.

If you must collect JVM flags, filter out arguments carrying sensitive values before export. Flag names are useful for investigation; secret values are usually unnecessary.

## 10. Data Classification for Diagnostic Artifacts

A simple internal classification scheme:

| Category | Examples | Handling |
|---|---|---|
| Operational metadata | GC pauses, heap sizes, pool counts | Restrict to operational permissions |
| Internal topology | Hostnames, IPs, paths, service graphs | Share only with authorized groups |
| Confidential runtime data | Thread dumps, JFR, support bundles | Store in controlled diagnostic areas |
| Highly sensitive memory image | Heap dumps, core dumps | Break-glass access, encryption, and short retention |
| Regulated/customer data | PII, payment data, credentials | Apply relevant data policy, minimize strictly, and audit |

Actual classification must follow organizational data policies. When the contents of an artifact are unknown, apply the stricter protection level until reviewed.

## 11. Reducing Sensitive Data at the Source

The safest approach is keeping secrets and sensitive payloads out of unnecessary objects and logs.

Application-level practices:

- Do not hold credentials in objects longer than the operation requires.
- Do not cache request/response bodies without a clear need.
- Never log secrets or full payloads.
- Clear/overwrite sensitive buffers when APIs and ownership semantics allow.
- Avoid placing tokens into thread names, metric labels, baggage, or exception messages.
- Hold references to a secret manager instead of copying secrets across many objects.
- Bound the lifetime of sessions, credentials, and temporary state.

Clearing references does not guarantee heap bytes are immediately overwritten; GC and memory reuse are not secure-erase mechanisms. For key material requiring secure zeroization, use dedicated APIs and key-management architectures.

## 12. Redaction Does Not Replace Protecting the Raw Artifact

Redaction helps with text logs or curated excerpts. However, heap dumps and core dumps are binary object/memory images; you cannot run text regexes over them and declare the artifact safe.

For binary dumps:

- Keep the original intact inside a protected area.
- Analyze inside a controlled environment.
- Produce selective excerpts if sharing is necessary.
- Redact data in those excerpts per a known schema.
- Re-verify outputs after redaction.
- Never distribute raw dumps just because a few visible strings were stripped.

Some analyzers can export objects or tables from a heap dump, yet exported views can still contain sensitive data. Inspect before sharing.

## 13. Generate Dumps Only When Needed and Authorized

Heap dumps or core dumps can cause heavy I/O, consume disk, and impact latency. Diagnostic capture requires admission control and explicit authorization.

A policy should define:

- Who may request a capture.
- Which artifact types are permitted.
- Target process/instance.
- Reason and incident/ticket reference.
- Maximum concurrent captures.
- Minimum free disk space.
- Storage location and retention.
- Person responsible for analysis and deletion.

Never expose a public heap dump endpoint or let arbitrary users invoke it. Diagnostic APIs must be guarded by authentication, authorization, network policies, and auditing.

## 14. Pre-Configuring Capture on OOM

Automatic heap dumps on `OutOfMemoryError` can be enabled ahead of time:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure-diagnostics
~~~

The path must exist or be creatable by the JVM per version rules, be writable, and have sufficient space. Prepare the mount when the container starts; do not wait for an OOM to create the directory.

Heap dumps may fail to complete if the filesystem fills, the process is killed, or the JVM lacks execution capacity. Set disk alerts and post-capture artifact handling policies.

## 15. Manual Capture with jcmd

Common HotSpot commands:

~~~text
jcmd <pid> GC.heap_dump /secure-diagnostics/heap.hprof
jcmd <pid> Thread.print -l
jcmd <pid> JFR.start name=incident settings=profile
jcmd <pid> JFR.dump name=incident filename=/secure-diagnostics/incident.jfr
~~~

Commands and options vary by JDK version, attach permissions, and runtime configuration. Verify with `jcmd` help or command-specific help on the exact target JVM.

Do not redirect output to uncontrolled temporary directories. Write artifacts into a directory with pre-established ownership, permissions, quotas, and retention policies.

## 16. Bounding JFR Recordings

Long JFR recordings can accumulate large event volumes. Configure duration, max size, max age, and event settings to match the incident.

Illustrative example:

~~~text
-XX:StartFlightRecording=name=runtime,settings=profile,duration=10m,filename=/secure-diagnostics/runtime.jfr,maxsize=256m
~~~

Supported syntax and options depend on JDK/JFR version. Use tested settings; enable only the events required for the investigation question. For custom events, review field schemas to avoid recording request bodies, tokens, or personal data.

If using continuous disk-repository recordings, manage the repository path and cleanup when recordings finish.

## 17. Thread Dumps and GC Logs Also Need Controlled Paths

Configure a dedicated diagnostics directory with tight permissions. Linux example:

~~~text
install -d -m 0700 -o app -g app /secure-diagnostics
umask 077
jcmd <pid> Thread.print -l > /secure-diagnostics/threads.txt
~~~

This illustrative sequence assumes the process runs under user `app` and the current user has appropriate privileges. `umask 077` restricts newly created files to owner permissions based on the creation mode; verify effective modes and filesystem ACLs.

On JDK 9+, configure GC log rotation:

~~~text
-Xlog:gc*:file=/secure-diagnostics/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Verify logging syntax and file permissions on the exact JDK. Rotation caps log disk footprint, but does not automatically manage retention of exported copies.

## 18. File and Directory Permissions

On Linux, directories storing dumps should be accessible only to authorized operational users/groups. Sensitive files should have minimal permissions, such as owner read/write, never world-readable.

Review:

- User/group running the JVM.
- `umask`.
- POSIX permissions and ACLs.
- Kubernetes `runAsUser`, `runAsGroup`, `fsGroup`.
- Volume drivers and permission propagation.
- Sidecars or agents with read access to the volume.
- Backup/agents that automatically copy files off-box.

Never use `chmod 777` to fix dump write errors. Fix ownership/mount permissions per the exact service account and least-privilege principles.

## 19. Separating the Diagnostics Volume from Scratch and Application Logs

Using a separate directory/volume for diagnostics allows different permissions, quotas, and retention from temp files.

Example layout:

- `/work`: regenerable scratch files.
- `/logs`: application logs governed by log policy.
- `/secure-diagnostics`: heap/core/thread dumps and JFR.
- `/cache`: rebuildable caches.

Do not let scratch-cleanup jobs wipe diagnostics. If using Kubernetes `emptyDir`, remember the volume shares the Pod lifecycle; if artifacts must survive Pod replacement, upload them to managed storage or use an appropriate volume.

## 20. Encryption at Rest

Dumps and recordings should be stored on storage with encryption at rest per organizational policy. Encryption may operate at the volume, filesystem, block-device, or object-storage layer.

Ensure:

- Keys are managed by an appropriate KMS/secret management system.
- Decrypt permissions are separated from metadata-read permissions.
- Key rotation and revocation procedures exist.
- Snapshots and backups are encrypted as well.
- Exported artifacts do not land in unencrypted buckets or disks.
- Temporary staging copies carry the same protection level.

Encryption at rest does not stop anyone with read access once a volume is mounted/decrypted. RBAC, host access controls, and auditing remain essential.

## 21. Encryption in Transit When Transferring Artifacts

When uploading dumps to object storage or forensic environments, use encrypted transport such as TLS with endpoint authentication. Internally, use mTLS or equivalent identity-verified mechanisms where appropriate.

Never send raw dumps via email, chat, public file-sharing links, or ticket attachments unless those channels are explicitly approved for sensitive data.

Before uploading, verify destination, bucket/project, encryption policy, access policy, and retention. Never generate public links or long-lived signed URLs.

## 22. Access Permissions and Break-Glass Workflows

Heap/core dumps usually require higher privilege than dashboard metrics. Separate roles:

- Application operator: may request captures, but not necessarily download raw dumps.
- Incident responder: granted time-bounded read access during an incident.
- Forensic analyst: authorized to access the analysis environment.
- Storage administrator: manages backend infrastructure without default decryption rights where key separation is supported.

Break-glass access requires a stated reason, policy-defined approver, expiration, and an audit trail. Revoke temporary privileges once the incident closes.

Never use shared accounts or shared credentials to download dumps.

## 23. Auditing All Artifact Operations

Log:

- Who requested the capture.
- Who approved it and why.
- Which process/Pod/instance was captured.
- Artifact type, path, or object ID.
- Creation timestamp and size.
- Who read, downloaded, copied, or analyzed it.
- Where the artifact was transferred.
- Deletion timestamp and outcome.

Store audit logs in a system with access separated from the artifacts themselves. Never write dump contents or secrets into audit records; log only identifiers and necessary metadata.

## 24. Inspecting Support Bundles Before Sharing

Support bundles often package multiple sources: JVM flags, environment, system properties, thread dumps, GC logs, application logs, configs, and network diagnostics.

Before sending:

1. List all files and data types inside the bundle.
2. Inspect command lines, environment variables, and configs.
3. Search for tokens, passwords, cookies, private keys, and connection strings.
4. Check request/response bodies and SQL parameters.
5. Remove unrelated or unnecessary files.
6. Redact text files that can be safely sanitized.
7. Keep raw sources inside a protected area.
8. Re-inspect the archive after repackaging.
9. Verify recipients and transfer channel.
10. Record retention deadline and deletion requirement.

Do not merely rename files or delete one log and assume the bundle is sanitized.

## 25. Never Upload Raw Dumps to Public Analysis Services

Heap dumps and core dumps can contain customer data, credentials, or key material. Do not upload them to online analyzers, public issue trackers, forums, chats, or external AI services without organizational approval and proper safeguards.

Use approved analysis tools inside an isolated environment. When external support is needed, build a minimal reviewed excerpt compliant with data-sharing policies.

## 26. Analyzing in an Isolated Forensic Workspace

An analysis environment should enforce:

- Dedicated analyst identities.
- Restricted network egress.
- Encrypted disks with sufficient quota.
- No mounted production credentials.
- No automatic syncing to personal cloud drives.
- Approved tools and plugins only.
- Access and action auditing.
- Workspace cleanup afterward.

Heap analyzers can generate indexes, temporary databases, or caches from dumps. Those derived files can also contain object data and require the same protection as the original artifact.

Never copy dumps onto a personal laptop simply because an analysis tool is already installed there.

## 27. Preserving Originals and Using Separate Analysis Copies

When evidence must be preserved, store raw artifacts in read-only or immutable storage per policy. Create working copies for analysis.

Record SHA-256 checksums at capture and after transfer:

~~~text
sha256sum heap.hprof
~~~

Compare checksums to detect corruption or tampering during transfer. A checksum proves integrity, not that the artifact is free of sensitive data or that the recipient is authorized to read it.

Never modify the original directly to redact it. Record source, checksum, timestamp, and operations used to derive excerpts.

## 28. Retention Must Be Time-Bounded

Do not keep dumps indefinitely merely because they are helpful for debugging. Set retention based on:

- Investigation goals.
- Data sensitivity level.
- Window needed to reproduce or review the incident.
- Regulatory and contractual obligations.
- Audit/evidence preservation requirements.
- Storage and backup capacity.

A policy might retain raw dumps briefly, redacted excerpts longer, and aggregated metrics on a separate schedule. Actual retention windows must follow data policies rather than a single arbitrary day count for every artifact.

## 29. Deleting Artifacts and Derived Copies

Upon retention expiry, delete artifacts from every copy location:

- Diagnostics volumes.
- Staging directories.
- Object storage.
- Forensic workspaces.
- Local downloads/caches.
- Backups or snapshots per lifecycle policy.
- Support bundles and ticket attachments.

Running `rm` or deleting an object does not always overwrite physical data immediately, especially on SSDs, copy-on-write filesystems, and versioned object storage. Use encryption and key lifecycles to enable crypto-erasure where backends support it; follow your storage provider's secure deletion procedures.

Log deletion outcomes and any copies remaining under retention/legal hold.

## 30. Handling Artifacts When Pods/Containers Are Replaced

If dumps are written to `emptyDir` or a writable layer, artifacts can be lost when Pods are deleted or nodes are replaced. If written directly to a PV, data can persist longer but requires access and retention management.

A safe workflow:

1. Capture to a bounded diagnostics volume.
2. Verify file completion and reasonable size.
3. Generate a checksum.
4. Upload over an encrypted channel to approved storage.
5. Verify checksum and object policy.
6. Log audit metadata.
7. Delete the local copy when policy permits.

Do not delete the local artifact before upload verification if evidence must be preserved.

## 31. Kubernetes Controls for Diagnostics

In Kubernetes, protect diagnostics with defense in depth:

- Dedicated volume mounts attached only to required containers.
- `SecurityContext` with `runAsNonRoot`, `runAsUser`, and proper permissions.
- Read-only root filesystem, mounting only the writable diagnostics path.
- `ephemeral-storage` requests/limits and `emptyDir` `sizeLimit`.
- `NetworkPolicy` restricting upload paths.
- RBAC restricting `exec`, ephemeral containers, and Pod filesystem access.
- Least-privilege `ServiceAccount`.
- Secrets not mounted into forensic sidecars unless required.
- Auditing of Kubernetes API and storage access.

`emptyDir` does not automatically encrypt data. Verify encryption at rest on node disks or storage backends and understand how node administrators can access volumes.

## 32. Diagnostic Endpoints and Management Interfaces

Endpoints triggering heap dumps, thread dumps, or JFR recordings are high-risk operations. Protect them with:

- Strong authentication.
- Role-based authorization.
- Network restrictions.
- Rate limits and concurrency caps.
- Request reason/incident reference.
- Audit logging.
- Disk-space preflight checks.
- Timeouts and cancellation policies.
- Never exposing directly via public ingress.

JMX, actuator endpoints, or admin APIs can allow reading process state and triggering diagnostic actions. Bind only to required interfaces, enforce TLS/authentication, and never open management ports to the Internet.

## 33. Dumps Can Worsen Resource Incidents

Heap dumps and core dumps can trigger heavy I/O, consume disk, and delay process recovery. Capturing when the heap is nearly full can require substantial disk and raise latency.

Before capturing, verify:

- Free bytes and inodes.
- Volume quotas and Pod ephemeral-storage limits.
- Expected dump size.
- Whether another dump is already running.
- CPU/I/O headroom.
- Whether the process is already in OOM or shutdown paths.
- Whether capture can run on another replica or in staging reproduction instead.

If disk budget is insufficient, prefer metrics, logs, bounded JFR, or thread dumps matching the investigation question. Never start simultaneous heap dumps across all replicas.

## 34. Data-Safe Incident Workflow

A sample workflow:

1. Define the investigation question and minimum required artifact type.
2. Verify requester identity and capture authorization.
3. Choose the least impactful process/replica and timing possible.
4. Check disk, quotas, and the diagnostics directory.
5. Capture with enforced permissions and naming policy.
6. Record audit metadata and checksums.
7. Upload to encrypted forensic storage.
8. Verify checksum, ACLs, and retention.
9. Analyze inside an isolated workspace.
10. Generate curated excerpts if sharing is necessary.
11. Revoke temporary access and delete working copies.
12. Delete raw artifacts upon retention expiry or release of legal hold.

If credential exposure is suspected, rotate/revoke per incident procedure; deleting a dump does not make an exposed credential safe again.

## 35. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating heap dumps as purely technical data | Exposes tokens, PII, or payloads | Classify as sensitive memory images |
| Letting any user call a heap dump endpoint | Unauthorized capture and data reading | RBAC, network restrictions, and auditing |
| Writing dumps to world-readable directories | Other users/containers can read them | Least-privilege directory/file permissions |
| Uploading raw dumps to public analyzers | Data leaves controlled boundaries | Approved forensic workspaces |
| Redacting only text logs before sharing a bundle | Binary dumps still retain data | Review every artifact type |
| Running regexes on HPROF/core files | Corrupts files or gives false confidence | Keep raw, analyze, and export selectively |
| Placing secrets in JVM arguments | Secrets appear in diagnostics | Secret managers and argument filtering |
| Keeping dumps indefinitely | Exposure risk and growing storage | Retention and deletion policies |
| Deleting only the local copy | Backup/upload copies persist | Inventory all copies |
| Treating emptyDir as encrypted storage | Node disks may remain accessible | Verify encryption at rest |
| Running multiple concurrent dumps | Disk/I/O exhaustion | Admission control and capture budgets |
| Not auditing downloads | No trace of who read data | Audit capture/read/export/delete |

## 36. Review Checklist

- [ ] Heap dumps, core dumps, thread dumps, JFR, GC logs, and support bundles classified.
- [ ] Unreviewed artifacts treated as sensitive data.
- [ ] Secrets/payloads excluded from logs, thread names, baggage, and custom JFR events.
- [ ] JVM arguments and environment variables filtered before export.
- [ ] Diagnostic captures restricted to authorized roles.
- [ ] Rate limits, concurrency caps, and disk preflights enforced.
- [ ] Diagnostics paths have proper owners, permissions, and quotas.
- [ ] Storage encrypted at rest and transfers use encrypted channels.
- [ ] Raw dumps never uploaded to unapproved public services.
- [ ] Forensic workspaces isolated without production credentials.
- [ ] Originals preserved intact; analysis/redacted copies kept separate.
- [ ] Checksums recorded and verified across transfers.
- [ ] Support bundles reviewed before sharing.
- [ ] Access, downloads, copies, and deletions audited.
- [ ] Retention is time-bounded and covers backup/staging copies.
- [ ] Artifact deletion follows storage provider procedures, not merely local unlink.
- [ ] Kubernetes volumes, RBAC, NetworkPolicies, and service accounts restricted.
- [ ] Captures do not exhaust process/node disk, inode, or I/O budgets.
- [ ] Exposed credentials revoked/rotated per incident procedure.

Dumps and diagnostic recordings are vital for finding root causes, yet they can hold application data and operational secrets. Bound which artifact types are captured, protect raw files with least privilege and encryption, analyze inside isolated workspaces, control every read/transfer, and purge all copies when retention expires. Protection must start before a dump is created and continue until the artifact and all its copies are disposed of.
