# Storing, Sharing, and Protecting Diagnostic Data That May Contain Sensitive Information

JVM diagnostic data helps explain incidents and improve performance, yet many artifacts can contain internal details or user data. JFR recordings can store stack traces, thread names, file paths, endpoints, and application-written fields. Heap dumps can contain live objects, including tokens, sessions, request payloads, or personal data. Thread dumps, GC logs, system properties, command lines, and Native Memory Tracking can also expose system structure, service names, paths, and deployment configuration.

Therefore, diagnostic files must be managed at a sensitivity level matching their actual content. Before collecting, define the question to answer and the minimum artifact needed. After collecting, restrict access, encrypt at rest and in transit, record provenance and timestamps, enforce retention deadlines, and delete or revoke access once the purpose ends. When sharing with other teams or vendors, produce a minimally scoped copy and use approved channels.

This lesson covers the secure lifecycle of diagnostic data from planning, collection, storage, sharing, and redaction to retention and incident response. The focus is on JFR, heap dumps, thread dumps, GC logs, and related JVM data.

## Learning Objectives

After this lesson, you will be able to:

1. Identify types of sensitive information that can appear in JVM diagnostic artifacts.
2. Distinguish risk levels of JFR, heap dumps, thread dumps, GC logs, and native/core dumps.
3. Apply data minimization principles based on the diagnostic question.
4. Protect files using least-privilege permissions and encryption.
5. Share data internally or with vendors through controlled channels.
6. Understand limitations of redaction on binary files such as JFR and heap dumps.
7. Preserve integrity and provenance of evidence.
8. Set retention, archiving, and deletion policies aligned with purpose.
9. Design custom JFR events that avoid recording sensitive payloads.
10. Respond safely when an artifact is misrouted or access is exposed.
11. Build checklists and runbooks for diagnostic data workflows.

## 1. Why Can Diagnostic Data Be Sensitive?

### 1.1. Technical Data Still Reveals Important Information

A file generated for debugging is not automatically harmless data. It can expose:

- User, session, or request identities.
- Tokens, passwords, API keys, or credentials retained in heap/configuration.
- Request/response bodies or business data.
- Hostnames, IPs, ports, URLs, databases/schemas, and internal endpoints.
- Filesystem paths, filenames, class/package names, and repository structure.
- Thread names, stack traces, locks, and runtime states.
- JVM configurations, system properties, and command lines.
- Information about topology, software versions, and infrastructure components.

Sensitivity depends on the application, event settings, instrumentation, and capture timing. You cannot classify a file solely by its filename extension.

### 1.2. Indirect Data Also Carries Sensitive Value

Even without plaintext passwords, diagnostic data can allow inferring internal structure. Examples:

- Stack traces reveal module, framework, and code path names.
- Thread names contain tenant, customer, or job identifiers.
- Socket events contain peer addresses.
- File I/O events contain paths.
- Custom JFR events may record request IDs or business fields.
- Heap dumps retain objects the application has not yet released.

Indirect information can still be valuable to unauthorized parties.

### 1.3. Risk Increases When Sharing

In production environments, artifacts are often moved from processes to analysis workstations, object storage, tickets, or vendor support. Each copy creates another location requiring protection.

A safely collected file can still be exposed when:

- Placed in a public shared directory.
- Attached to a ticket accessible to too many people.
- Sent over an unapproved channel.
- Uploaded to a personal storage service.
- Retained indefinitely on personal laptops or temp directories.
- Sharing an entire heap dump when a filtered log excerpt would suffice.

### 1.4. Defining Purpose Before Collecting

Write a concrete diagnostic question, for example:

- "Which GC pauses overlap the latency spike?"
- "Which threads are waiting on this monitor?"
- "Which object types occupy the largest retained heap?"
- "Which allocation samples show rising churn?"
- "Which native memory category is growing over time?"

The question dictates the needed artifact. If only a GC timeline is needed, GC logs or appropriately configured JFR suffice; there is no need to take a heap dump containing the full object graph.

## 2. Artifact Types and Risk Levels

### 2.1. JFR Recordings

JFR typically contains runtime events, stack traces, thread metadata, allocation samples, I/O, and application events depending on settings.

Potentially sensitive information:

- Class, method, package, and thread names.
- File paths, socket peers, or endpoints if recorded by events.
- Stack traces revealing internal structure.
- Fields in custom events.
- Correlation IDs or operation IDs.
- Certain string values written by the application.

JFR does not automatically contain all heap objects, yet you should never assume it holds no sensitive data. Review event configuration and custom instrumentation.

### 2.2. Heap Dumps

A heap dump can contain most of the object graph at dump time, including reachable objects and data held in memory.

Risk is typically high because it may contain:

- Passwords/tokens in configuration or client objects.
- Sessions, cookies, and authentication credentials.
- Request/response payloads.
- Personal data or payment information.
- SQL, query parameters, and cached values.
- Ephemeral keys/secrets still residing in the heap.

Heap dumps should be treated as high-sensitivity data unless specifically evaluated with documented justification otherwise.

### 2.3. Thread Dumps

Thread dumps typically contain thread names, states, stack traces, monitors/locks, and synchronization details. A standard Java thread dump normally does not print all local variables, yet stacks, thread names, lock identities, and framework messages can still reveal internal structure or data.

Some extended tools can append extra information. Never infer safety simply because a standard thread dump omits local variables.

### 2.4. GC Logs

GC logs can contain:

- Collector names and phases.
- Heap size/occupancy.
- Pause times.
- Region/pool names or runtime details.
- Timestamps, uptime, and file paths.
- Worker/thread counts or collection causes.

Usually GC logs contain less application payload than heap dumps, though they can still expose runtime versions, configurations, and topology.

### 2.5. NMT and Runtime Metadata

Native Memory Tracking, class loader stats, JVM flags, and system properties can expose:

- Heap/metaspace/code cache sizing.
- Thread counts and class loader hierarchies.
- Installation or library paths.
- Properties holding endpoints or service configuration.
- Agent/profiler names and runtime options.

Commands printing command lines or system properties must be reviewed because credentials are occasionally passed by mistake via arguments or properties.

### 2.6. Native/Core Dumps

A core dump or process dump can capture process memory broadly, including the heap, native allocations, buffers, and transient data. This is typically a high-risk, large artifact.

Collect only when necessary, with proper authorization, storage capacity, and a clear handling plan.

### 2.7. Initial Classification Table

| Artifact | Typical Contents | Default Handling |
|---|---|---|
| JFR | Runtime events, stacks, threads, custom fields | Restrict access; review settings and custom events |
| Heap dump | Object graph and in-heap data | Treat as high-sensitivity data |
| Thread dump | Thread names/states, stacks, locks | Restrict sharing; strip internal details when creating shared copies |
| GC log | Collections, pauses, heap, and runtime metadata | Protect according to configuration and actual contents |
| NMT/JVM flags | Native memory categories, flags, properties | Review paths, endpoints, and credentials |
| Core/native dump | Process memory and native state | Strictly protect; very narrow recipient scope |

This table is a starting classification. Organizational data policies and actual contents determine the final protection level.

## 3. Data Minimization Principle

### 3.1. Choosing the Smallest Artifact That Answers the Question

| Question | Artifact to Consider First |
|---|---|
| Did GC pauses coincide with the latency spike? | GC log or JFR with GC/safepoint events |
| Where are CPU hotspots? | JFR execution sampling |
| Which threads are blocked? | Thread dump and JFR lock/park events |
| Which classes hold significant heap? | Class histogram first; heap dump when retention paths are needed |
| Which objects retain references? | Controlled heap dump |
| RSS climbing while heap is stable? | NMT and OS/container metrics |
| Which request is slow? | Metrics/traces, custom JFR events if needed |

Do not collect a heap dump by default when a thread dump or JFR recording can answer the question.

### 3.2. Bounding Duration and Scope

For JFR:

- Pick appropriate settings; avoid enabling every event.
- Set duration or retention.
- Enable only needed event details.
- Limit concurrent recordings.
- Dump snapshots only with reason.

For thread dumps, take a targeted series of snapshots instead of dumping continuously. For heap dumps, choose timing and target processes carefully, avoiding unnecessary duplicate copies.

### 3.3. Restricting Data in Custom Events

Custom JFR events should record diagnostic fields, such as:

- Operation name.
- Outcome/status class.
- Duration.
- Size bucket.
- An authorized correlation ID with bounded usage lifespan.

Do not record request bodies, passwords, access tokens, cookies, full SQL parameters, or user data unless strictly necessary.

### 3.4. Never Put Secrets on the Command Line

Diagnostic commands can print command lines or system properties. Avoid passing credentials via:

- JVM arguments.
- `-D` properties.
- Environment variables if process dumps/diagnostics can access them.
- Filenames or recording names.
- Script arguments that get logged.

Use a secret manager or platform-appropriate credential mechanism. If a secret appears in an artifact, treat it as exposed to anyone able to read that artifact and follow credential exposure procedures.

### 3.5. Collecting from the Exact Process and Time Window

Record:

- Service/instance.
- PID and container/namespace.
- JDK vendor/version.
- Start/end timestamps.
- Command and settings.
- Operator or automation performing capture.
- Reason for collection.

This prevents confusing artifacts across instances and preserves data provenance.

## 4. Protecting Files Immediately After Creation

### 4.1. Dedicated Directory for Diagnostic Data

Store artifacts in a designated directory with restricted access. Avoid web roots, default shared folders, shared home directories, or temp directories lacking retention policies.

Filenames should be operational, for example:

~~~text
service-a_instance-03_jfr_2026-12-05T1015Z.jfr
service-a_instance-03_threads_2026-12-05T1015Z.txt
~~~

Never include usernames, emails, tokens, session IDs, or request payloads in filenames.

### 4.2. Least-Privilege Access

Grant access only to people analyzing the artifact. Separate permissions:

- Creating artifacts.
- Reading/analyzing.
- Sharing/transferring.
- Deleting or modifying retention.

Do not grant broad permissions to an entire team merely because a few members are investigating.

### 4.3. Linux File Permission Example

You can create a dedicated directory and restrict permissions:

~~~bash
install -d -m 0700 /var/lib/app-diagnostics
chmod 0600 /var/lib/app-diagnostics/incident.jfr
ls -ld /var/lib/app-diagnostics
ls -l /var/lib/app-diagnostics/incident.jfr
~~~

These modes are examples for a single file-owning user. In real environments, owner/group and service account policies must be configured properly. Unix permissions do not replace encryption or storage-tier access controls.

### 4.4. Windows ACL Example

You can use ACLs to restrict read/write permissions to a designated account:

~~~powershell
New-Item -ItemType Directory -Path C:\ProgramData\AppDiagnostics -Force
icacls C:\ProgramData\AppDiagnostics /inheritance:r
icacls C:\ProgramData\AppDiagnostics /grant "DOMAIN\svc-app:(OI)(CI)F"
icacls C:\ProgramData\AppDiagnostics
~~~

Account names and permissions must be adapted to the environment. Verify effective ACLs, administrator/service account permissions, and parent directory inheritance. Never copy examples verbatim into production without confirming owners and authorized groups.

### 4.5. Encryption at Rest

Prefer storage with centrally managed encryption at rest. For files leaving that storage, encrypt using tools approved by the organization.

Key management must stay separate from the file:

- Never store passwords alongside encrypted files.
- Never send keys through the same channel as the artifact.
- Restrict who is authorized to decrypt.
- Maintain key rotation/revocation procedures.
- Record key identities or encryption contexts needed for auditing, without recording secret keys in metadata.

### 4.6. Encryption in Transit

Use authenticated, encrypted transfer channels such as secure file transfer or organization-supported portals. Verify recipients and access rights before uploading.

Never send heap dumps/JFR files over unauthorized chat or email simply because a file needs to move quickly. If a sharing channel generates links, check link scope, expiration, and download permissions.

## 5. Preserving Integrity and Provenance

### 5.1. Keeping the Original

When an artifact is investigative evidence, keep an immutable original in restricted storage. Create separate working or sanitized copies.

Never edit the original file to strip details and continue calling it the unmodified original.

### 5.2. Generating Checksums

Hashes verify whether a file changed during copying. Example:

~~~bash
sha256sum incident.jfr
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath C:\ProgramData\AppDiagnostics\incident.jfr
~~~

Store the hash alongside artifact metadata. Hashing does not encrypt a file or prove it is safe; it only supports integrity verification against a trusted hash.

### 5.3. Metadata to Retain

Record:

- Artifact ID or filename.
- Service/instance and PID.
- JDK vendor/version/build.
- Artifact type and commands/settings.
- Collection timestamp, timezone, and duration.
- Person/automation creating the file.
- Size and SHA-256.
- Storage location and data classification.
- Recipients, sharing timestamps, and purpose.
- Retention deadline and deletion status.

Never record secret contents inside metadata.

### 5.4. Chain of Custody

For major incident investigations, you must know who created, read, copied, transferred, and deleted an artifact. Log key actions in an audit system or appropriate ticket.

Chain of custody need not turn routine work into heavy bureaucracy; the goal is to explain where an artifact came from and how it was handled.

## 6. Redaction and Producing Safe Shared Copies

### 6.1. Prefer Minimizing Data Before Recording

The safest approach is usually not recording sensitive data in the first place:

- Disable unnecessary events.
- Do not record payloads.
- Use operation types instead of request contents.
- Use buckets instead of exact values when diagnostically sufficient.
- Use policy-approved correlation IDs.
- Bound recording duration.
- Choose sensible event thresholds.

Minimizing data before capture is more reliable than trying to scrub binary artifacts afterward.

### 6.2. Redacting JFR Files

JFR is a structured binary format. Do not run string search-and-replace on the binary file to strip secrets; that can corrupt the recording or leave data behind.

If a filtered copy must be shared:

1. Keep the original in restricted storage.
2. Use JMC or appropriate JFR tools to export needed events/fields into an analysis format.
3. Strip unnecessary fields, direct identifiers, and sensitive stacks/paths as required.
4. Inspect the export to confirm no prohibited data remains.
5. Label it clearly as a filtered derivative copy, recording its hash and generation steps.
6. Share the derivative only if it still answers the question.

Text/CSV exports can lose certain recording relationships or metadata; never treat them as equivalent to the original JFR recording.

### 6.3. Redacting Heap Dumps

Heap dumps contain a binary object graph. Never use text editors or arbitrary byte-replacement scripts to erase passwords/tokens. Doing so can corrupt file structure, produce an unreadable file, or leave duplicate copies of the data intact.

Safer options:

- Do not share a full heap dump if a histogram/dominator summary suffices.
- Analyze inside a controlled environment and share filtered findings.
- Create a reproduction using synthetic data.
- Use specialized tools capable of format-aware processing and output verification, if approved by policy.
- If reliable redaction is impossible, keep the artifact in a restricted zone and grant analysts controlled access.

### 6.4. Redacting Thread Dumps and Text Logs

For text artifacts, you can make a copy and filter:

- Internal hostnames/IPs when unnecessary.
- User identifiers.
- Paths containing usernames.
- Sensitive query parameters.
- Accidentally exposed tokens or credentials.
- Thread names containing tenant/customer identifiers.

Keep the original restricted without overwriting it. After filtering, scan the entire shared copy for sensitive patterns and perform manual review.

### 6.5. Do Not Destroy Diagnostic Context

Overly aggressive redaction can wipe out stack frames, timestamps, thread identities, or needed event relationships. Strip only unnecessary sensitive fields and document transformations.

If hostnames must be masked, replace them with consistent aliases like `db-node-1` to preserve cross-event relationships. Do not replace every value with the same constant string if that destroys distinguishability.

### 6.6. Pre-Send Verification of Shared Copies

- No secrets, tokens, cookies, or passwords remain.
- No payloads or out-of-scope personal data remain.
- Paths/hostnames/endpoints are handled appropriately.
- Trace/correlation IDs are authorized for sharing.
- Necessary timestamps and stacks remain intact.
- The file opens cleanly in the intended tool.
- Hash and metadata of the derivative copy are recorded.
- Recipients and channel are verified.

## 7. Sharing Internally and with Vendors

### 7.1. Internal Sharing on a Need-to-Know Basis

Before sharing, verify:

- Is the recipient part of the investigation?
- Do they need the original artifact or only a summary?
- Can trace IDs, GC excerpts, or a JFR export be provided instead of a heap dump?
- When will access expire?
- Who is responsible for revoking links/permissions?

Use membership-controlled groups/roles instead of public links.

### 7.2. Sharing with Vendor Support

A vendor may need artifacts to investigate JVM, GC, or library bugs. Before uploading:

1. Confirm the case/support request and purpose.
2. Verify which specific artifact is requested.
3. Identify sensitive data present in the file.
4. Prefer samples or filtered exports when sufficient.
5. Use the official portal/upload channel approved by the organization.
6. Verify which support personnel/groups have access.
7. Record the filename, hash, upload timestamp, and case reference.
8. Confirm retention/deletion after case closure.

Do not send heap dumps or core dumps just because a vendor asks for "diagnostics" generically. Confirm need and scope first.

### 7.3. Never Send Decryption Credentials Alongside Artifacts

If a file is encrypted, transmit keys/passwords via an independent approved channel and only to the intended recipient. Do not put keys inside the same ticket, chat, or email as the artifact link if ticket readers should not decrypt it.

### 7.4. Sharing Summaries First

A summary can include:

- JDK version/vendor.
- Collector and relevant flags.
- GC pause timeline.
- JFR event summary.
- Thread state counts.
- Filtered heap histogram/dominator top entries.
- Reproduction steps containing no secrets.

Vendors can determine which additional artifacts are needed after reviewing the summary, avoiding unnecessary large transfers.

## 8. Retention and Data Deletion

### 8.1. Setting Time Limits by Purpose

Do not keep diagnostic artifacts indefinitely. Retention should reflect:

- Investigation duration.
- Reproduction or comparison needs.
- Incident/audit workflows.
- Organizational policies and applicable retention obligations.
- Sensitivity level and file size.

Record the retention deadline at artifact creation time.

### 8.2. Separating Active and Completed Artifacts

You can track states such as:

- `Collected`: newly created, under verification.
- `In analysis`: assigned to an analyst.
- `Shared`: transferred to designated recipients.
- `Archived`: retained for a documented purpose.
- `Expired`: past purpose, pending deletion.
- `Deleted`: removed per procedure.

States should be tracked via metadata/tickets or storage systems, not merely folder names.

### 8.3. Deleting Copies and Revoking Share Links

Upon completion:

- Revoke permissions and share links.
- Delete local/temporary copies.
- Delete uploads no longer needed.
- Check for copies in tickets, chats, or export directories.
- Verify backup/object storage retention.
- Log deletion timestamp and outcome.

Never assume deleting a file in one directory removed all copies.

### 8.4. Limits of Secure Deletion

On SSDs, copy-on-write filesystems, snapshots, cloud object storage, and backups, overwriting or deleting a file does not necessarily purge every physical copy immediately.

Use storage lifecycle/deletion mechanisms and proper encryption key management. For encrypted data, destroying keys can render data undecryptable if supported by key management processes; understand key backups/replicas before relying on this.

Never promise that a single `rm` or `Remove-Item` guarantees secure erase across every device.

### 8.5. Monitoring Space and Recording Repositories

JFR continuous recordings can use disk repositories/ring buffers plus separate dump files. Heap/core dumps can consume large amounts of space. Configure quotas, retention, and disk alerts so diagnostic data does not fill the application's filesystem.

## 9. Handling Exposed or Misrouted Artifacts

### 9.1. Identifying Scope

When an artifact is found to have been misrouted or linked too broadly:

1. Identify the file, data types, and sensitivity level.
2. Identify who gained access or downloaded the file.
3. Record timestamps, links, storage locations, and known copies.
4. Revoke permissions/links where possible.
5. Preserve audit logs needed for investigation.

Do not rush to delete all evidence before recording scope and following proper incident procedures.

### 9.2. Assessing Credential Exposure

If heap dumps, command lines, or system properties may contain tokens/passwords:

- Identify specific credentials and affected systems.
- Rotate/revoke credentials per secret management procedures.
- Check logs/access history.
- Assess sessions or keys requiring invalidation.
- Never delete the artifact and consider the issue closed.

Credentials exposed inside an artifact must be handled according to potential exposure severity.

### 9.3. Notification and Documentation

Notify owners/security/incident response per internal policy. Document the artifact, timestamps, recipients, access permissions, revocation actions, and outcomes.

Do not share the exposed file more widely while notifying; provide only the minimum information required.

## 10. Example Safe Workflow with JFR

### 10.1. Preparation

Define the goal: investigate a 2-minute CPU spike. Choose appropriate settings and a restricted-access output path.

Before running, discover commands on the target:

~~~bash
jcmd <pid> help
jcmd <pid> help JFR.start
jcmd <pid> help JFR.check
jcmd <pid> help JFR.stop
~~~

Use only syntax supported by the target JVM.

### 10.2. Starting a Time-Bounded Recording

Common command form:

~~~bash
jcmd <pid> JFR.start name=cpu-incident settings=profile duration=2m filename=/var/lib/app-diagnostics/cpu-incident.jfr
~~~

Confirm `settings`, `duration`, and `filename` via target help. Never include user data or secrets in recording names/paths.

### 10.3. Checking Status and File

~~~bash
jcmd <pid> JFR.check
ls -l /var/lib/app-diagnostics/cpu-incident.jfr
sha256sum /var/lib/app-diagnostics/cpu-incident.jfr
jfr summary /var/lib/app-diagnostics/cpu-incident.jfr
~~~

If the recording is not yet finished, check status and use dump/stop per help. Never treat a still-writing file as complete.

### 10.4. Creating a Shared Copy

Keep the original file in restricted storage. If a vendor needs only CPU stacks and the GC timeline, export needed events using an appropriate JFR tool, strip unnecessary fields, and review the export. Record the hash, settings, and derivative generation steps.

### 10.5. Closing the Lifecycle

After analysis:

- Revoke sharing permissions.
- Delete derivative and temporary copies when no longer needed.
- Retain the original only per defined retention.
- Record deletion/archive status.
- Check disk usage and repositories.

## 11. Example Workflow with Heap Dumps

### 11.1. Evaluating Whether a Heap Dump Is Truly Needed

If the question is only "is heap used rising?", start with GC logs, JMX, histograms, or JFR. A heap dump is needed when finding object graphs, dominators, or paths to GC roots.

### 11.2. Preparing the Environment

Before creating a dump:

- Confirm the exact PID.
- Evaluate impact/pause.
- Estimate file size and disk headroom.
- Select restricted, encrypted storage.
- Identify authorized analysts.
- Record timestamp and purpose.
- Ensure the file will not be auto-uploaded to backups/broad shares outside policy.

### 11.3. Analyzing in a Controlled Environment

Where possible, move heap dumps into an isolated analysis environment with narrow access. Do not open files on shared personal workstations or unapproved cloud upload tools.

Share filtered findings such as top dominators, class histograms, or path summaries when recipients do not need the entire heap dump.

### 11.4. Completion

Record hashes and metadata; once analysis finishes, revoke access and delete copies per retention. If secrets are discovered in the heap, evaluate rotation/revocation rather than merely redacting the file.

## 12. Designing Safe Custom JFR Events

### 12.1. Selecting Useful Fields

Example event recording only operation and outcome:

~~~java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("com.example.RequestOperation")
@Label("Request operation")
@Category({"Application", "Request"})
public final class RequestOperationEvent extends Event {
    @Label("Operation")
    public String operation;

    @Label("Outcome")
    public String outcome;

    @Label("Payload size bucket")
    public String payloadSizeBucket;
}
~~~

These fields support breakdown by operation, outcome, and size bucket without recording request bodies.

### 12.2. Avoiding Direct Payload Recording

Avoid fields such as:

~~~java
public String authorizationHeader;
public String sessionCookie;
public String requestBody;
public String password;
~~~

These illustrate fields that should not appear in ordinary custom events. Special cases requiring detailed data need explicit purpose, controls, and separate approval workflows.

### 12.3. Correlation IDs

Correlation IDs help link JFR to traces, though they raise cardinality and can link back to users/requests. Record them only when needed, use policy-approved IDs, and restrict who can access the file.

When grouping by operation, route template, or workload class suffices, prefer low-cardinality dimensions.

### 12.4. Reviewing Instrumentation

Before releasing custom events:

- Review field names and types.
- Identify potentially sensitive data.
- Check all code paths.
- Define event thresholds/throttles.
- Measure event volume and overhead.
- Define recording retention.
- Add tests checking that payloads/secrets are not recorded.

## 13. Tiered Storage and Sharing

### 13.1. Storage Zones

A design may separate:

- Temporary collection zone with service account write access.
- Restricted analysis zone for the investigation team.
- Reviewed derivative sharing zone.
- Retention-controlled archive zone.
- Quarantine zone for artifacts suspected of data exposure.

Separating zones controls who can read originals versus filtered copies.

### 13.2. Role-Based Permissions

| Role | Typical Permissions Needed |
|---|---|
| Service operator | Create artifacts and inspect status |
| Incident investigator | Read artifacts for assigned incidents |
| Specialist/vendor | Read copies shared within case scope |
| Data/security owner | Review sensitivity and sharing |
| Storage administrator | Administer storage per duties, with auditing |
| Retention automation | Archive/delete per configured policy |

Specific roles depend on the organization. Never grant permissions by default simply because users belong to the same engineering team.

### 13.3. Time-Bounded Links

When using share links, prefer:

- Recipient authentication.
- Explicit recipient lists.
- Download/expiration limits.
- Access auditing.
- Revocability.
- No public access or anonymous links.

### 13.4. Avoid Personal Channels

Never place diagnostic data into personal cloud storage, private storage accounts, or unmanaged devices. When working remotely, use organization-approved devices and analysis environments.

## 14. Diagnostic Data Lifecycle Checklist

### Before Collection

- [ ] Diagnostic question and purpose are clear.
- [ ] Minimal artifact selected.
- [ ] Potential data types reviewed.
- [ ] JFR settings/events and duration defined.
- [ ] Heap/core dumps chosen only when object/process memory is required.
- [ ] Output path has appropriate permissions and space.
- [ ] Owner and retention deadline defined.

### When Storing

- [ ] Artifact resides in managed storage.
- [ ] Access permissions follow least privilege.
- [ ] Encryption at rest applied per policy.
- [ ] File carries timestamp, owner, source, and metadata.
- [ ] Hash recorded if integrity checks are needed.
- [ ] No secrets in filenames/command metadata.

### When Sharing

- [ ] Recipient and purpose verified.
- [ ] Only needed artifacts/fields shared.
- [ ] Original kept in restricted zone.
- [ ] Derivative copy reviewed/redacted.
- [ ] Transfer channel encrypted and authenticated.
- [ ] Links have scope/expiration and can be revoked.
- [ ] Hash and transfer history logged.

### Upon Completion

- [ ] Recording stopped and complete file verified.
- [ ] Sharing permissions revoked when purpose ends.
- [ ] Temporary/derivative copies handled per retention.
- [ ] Backup/object storage retention reviewed.
- [ ] Secret exposure handled if discovered.
- [ ] Audit trail logs archiving/deletion.

## 15. Mistakes to Avoid

1. **Assuming diagnostic files contain only technical data.** They can contain identifiers, endpoints, payloads, or credentials.
2. **Assuming JFR is insensitive because it is not a heap dump.** Stacks, threads, I/O, and custom events can still expose data.
3. **Assuming heap dumps contain only object metadata.** They can contain object values and in-memory secrets.
4. **Assuming thread dumps never contain sensitive info.** Thread names, stacks, locks, and messages can expose internals.
5. **Assuming GC logs are always safe to publish.** Logs can expose configs, versions, paths, and runtime topology.
6. **Assuming command lines/system properties hold no credentials.** Secrets can be passed mistakenly via arguments or properties.
7. **Assuming collecting as much as possible is better.** Large artifacts raise overhead, storage usage, and exposure surface.
8. **Assuming JFR can be redacted via text replace.** JFR is a structured binary format; export/filter with appropriate tools.
9. **Assuming heap dump bytes can be patched to wipe passwords.** Doing so can corrupt the file and does not guarantee erasing every copy.
10. **Assuming hashes protect confidentiality.** Hashes support integrity verification only, not encryption.
11. **Assuming `chmod`/ACL replaces encryption.** File permissions do not protect data if storage/backups are accessed out of band.
12. **Assuming deleting with `rm` guarantees secure erase.** Snapshots, backups, SSDs, and object storage have separate lifecycles.
13. **Assuming internal share links are always safe.** Verify audience, expiration, and download rights.
14. **Assuming vendors need full heap dumps.** Confirm the question and prefer summaries/derivatives when sufficient.
15. **Assuming heavier redaction is always better.** It can strip timestamps, stacks, and relationships needed for diagnosis.
16. **Assuming a derivative copy is the original.** Preserve provenance, hashes, and transformation history.
17. **Assuming a stopped recording guarantees a valid file.** Verify file existence, size, and readability.
18. **Assuming retention applies only to the main file.** Account for snapshots, copies, exports, ticket attachments, and backups.
19. **Assuming secret rotation is unnecessary once an artifact is deleted.** If credentials may have been read, assess exposure and revoke.
20. **Assuming only the file creator is responsible for protection.** Everyone receiving, copying, and analyzing must follow procedures.

## Conclusion

JFR, heap dumps, thread dumps, GC logs, and runtime data can all expose sensitive information to varying degrees. Define the question first, collect the minimal artifact, avoid recording unnecessary secrets/payloads, and treat heap/core dumps with high protection. After creation, restrict access permissions, encrypt at rest and in transit, record metadata/hashes, and preserve the original.

When sharing, verify recipients and purpose, prefer summaries or reviewed derivative copies, use controlled channels, and log transfer history. Never edit binary files directly with text replacement; redaction must use appropriate tools with verified outputs. Set retention deadlines, revoke links/permissions, and address copies/backups once the purpose concludes.

A sound diagnostic data workflow gives engineering teams sufficient evidence to explain the JVM while preserving confidentiality, integrity, and artifact traceability.
