# Protecting Data in Recordings and Setting Operational Retention Limits

**Java Flight Recorder (JFR)** collects events from the JVM and applications to investigate performance, memory, threads, I/O, and runtime behavior. A `.jfr` recording can contain far more detail than a CPU chart: event fields, stack traces, thread names, class/method names, file paths, socket details, exceptions, and application data emitted via custom events. Consequently, JFR recordings must be treated as **diagnostic artifacts that may contain internal or sensitive data**.

This lesson belongs to the **JFR Sampling** chapter of the **Java 25** module (`JAVA_VERSION_JAVA25`), covering **"Protecting Data in Recordings and Setting Operational Retention Limits."** It focuses on minimizing collected data upfront, bounding recording duration/storage, securing repositories and dump files, controlling access, scrubbing recordings before sharing, and enforcing auditable retention policies. Examples use current JFR/JDK 25 tooling and do not rely on `SecurityManager` or `FlightRecorderPermission` as modern access-control mechanisms.

## 1. Why Must JFR Recordings Be Protected?

JFR is a runtime diagnostic tool, not a sanitized log store. Depending on event settings and application custom events, a recording can contain:

| Information Category | Examples | Risk |
| --- | --- | --- |
| Execution traces | Class, method, stack trace, thread name | Exposes internal architecture, module names, or details embedded in thread names |
| Resources and system info | File paths, socket endpoints, hostnames, process/runtime options | Reveals topology, file locations, service addresses, and operational settings |
| Application event data | URLs, SQL text, exception messages, custom event fields | May include query parameters, tenant/user IDs, payloads, or business data |
| Runtime information | System properties, command line, or configured metadata | Can expose configuration secrets if placed improperly |
| Deep-analysis data | Allocation samples, object samples, GC-root paths | Increases detail and makes internal data/object graphs inferable |

Not every recording contains all of these categories. Actual content depends on the JDK, event settings, recording duration, and custom events. Still, before granting read access or moving files off the application host, **assume a recording may contain confidential data** until verified.

```mermaid
flowchart TD
    A["JVM + application events"] --> B["JFR repository"]
    B --> C[".jfr dump"]
    C --> D["Secure review / scrub"]
    D --> E["Authorized analyst / JMC"]
    C --> F["Uncontrolled copy, upload or email"]
    F --> G["Data exposure risk"]
```

Principles:

- Collect only events needed to answer operational questions.
- Never write credentials, tokens, private keys, or sensitive payloads into custom events.
- Bound duration and storage right when starting a recording.
- Keep repositories and dump files in storage with explicit access controls.
- Scrub, inspect, and approve before sending recordings to other parties.
- Delete originals, temporary copies, and exports according to approved retention policies.

## 2. Classifying Data Before Selecting Event Settings

Define the recording's purpose before picking `default` or `profile`. Every event should have a reason for collection and an appropriate retention period.

| Classification Level | Examples | Recommended Policy |
| --- | --- | --- |
| **Low-sensitivity technical info** | GC pause duration, CPU load, thread states, class loading counts | Suitable for continuous recordings when size and age are bounded |
| **Internal information** | Class/method names, stack traces, module names, thread names | Restrict to authorized operations/engineering staff; review before sharing |
| **Sensitive infrastructure info** | File paths, hostnames, socket endpoints, JVM arguments | Limit events/fields, store in restricted areas, redact before handoff |
| **Personal/business data** | Customer IDs, emails, SQL parameters, request payloads, order references | Do not record unless strictly necessary; if required with legal basis, minimize identifiers and shorten retention |
| **Authentication/cryptographic secrets** | Passwords, bearer tokens, refresh tokens, private keys, secret keys | Never place in JFR events or recordings; use dedicated secret-management channels |

**Pseudonymization is not anonymization.** A hashed user ID or tenant ID can still be linked back to an individual or system if a mapping table exists or via cross-referencing. Record identifiers only with an approved need and strict access controls.

### Questions to Ask Before Enabling an Event

1. Which diagnostic question does this event answer?
2. Can aggregated metrics or a less detailed event answer it instead?
3. Does the event capture addresses, filenames, queries, exception messages, or custom payloads?
4. Is a stack trace required, or are durations/counts enough?
5. Does the recording need to run continuously, or only for a short window?
6. Who will read the file, where will it be stored, and for how long?

If the reader, purpose, and retention period are undefined, do not start a broad recording and leave files sitting around indefinitely.

## 3. Choosing JFR Configurations by Purpose Instead of Enabling Everything

JDK 25 provides standard configurations:

| Configuration | Characteristics | Usage |
| --- | --- | --- |
| `default.jfc` | Collects a predefined set of info with low overhead | Better suited for continuous recordings and baseline observation |
| `profile.jfc` | Collects richer data, potentially with higher overhead | Use short-term when deep investigation is needed |
| `none` | Starts from an empty configuration | Use when explicitly defining every event to record |
| Custom `.jfc` | Configuration customized from a template | Use for specific workloads after review and version control |

Example creating a custom configuration from `default.jfc`:

```bash
jfr configure \
  --input "$JAVA_HOME/lib/jfr/default.jfc" \
  --output ops-safe.jfc \
  jdk.SocketRead#enabled=false \
  jdk.SocketWrite#enabled=false
```

This illustrates **reducing data exposure surface** by disabling two I/O events that may include endpoint information. Apply this only when the investigation does not require socket read/write events. When investigating network latency, keep needed events but constrain duration, access permissions, and scrubbing procedures.

Common settings:

- `enabled`: whether to record the event.
- `stackTrace`: whether to attach a stack trace.
- `threshold`: duration threshold for duration events.
- `period`: interval for requestable/sampling events where supported.

Do not apply identical settings to every event. Before making changes, inspect the running JDK's metadata and options:

```bash
jfr metadata
jfr configure --interactive
jfr help configure
```

Event names and settings must be confirmed on the exact JDK 25 distribution. Custom configurations must be reviewed for both **diagnostic value** and **data exposure risk**.

### Balancing Granularity and Impact

Disabling too many events risks missing vital evidence; enabling all events with deep stack traces increases overhead and file size. A practical strategy:

- Continuous recording: start with `default.jfc` with finite age and size limits.
- Targeted investigation: create a short recording with `profile.jfc` or a reviewed custom JFC.
- Incidents involving sensitive data: enable only specific events briefly, dump the relevant time slice, and scrub before sharing.
- Post-investigation: stop temporary recordings and delete artifacts per retention rules.

## 4. Never Put Secrets or Sensitive Payloads in Custom JFR Events

Applications can define custom events using the `jdk.jfr` API. This is useful for linking business context with JVM events, yet it is also an easy place to leak sensitive data accidentally.

Example of a safer event: record only operation type, outcome, and counts—never request bodies or credentials.

```java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.StackTrace;

@Name("com.acme.OrderOperation")
@Label("Order operation")
@Category({"Application", "Orders"})
@StackTrace(false)
final class OrderOperationEvent extends Event {
    @Label("Operation")
    public String operation;

    @Label("Outcome")
    public String outcome;

    @Label("Item count")
    public int itemCount;
}
```

Usage:

```java
void recordOrderOperation(String operation, String outcome, int itemCount) {
    var event = new OrderOperationEvent();
    event.operation = operation; // Example: "create"
    event.outcome = outcome;     // Example: "accepted" or "rejected"
    event.itemCount = itemCount;
    event.commit();
}
```

This illustrates the API; in real applications, check whether the event is enabled and consider `shouldCommit()` before computing expensive fields. Fields should come from bounded value sets rather than raw untrusted input.

**Do not do this:**

```java
// Never write these values into custom JFR events:
event.userEmail = request.email();
event.authorizationHeader = request.header("Authorization");
event.sql = sqlWithBoundParameters;
event.requestBody = serializedRequestBody;
event.privateKey = keyMaterial;
```

Instead:

- Use bounded operation names and outcome labels.
- Use counts, durations, byte counts, or technical status values whenever sufficient.
- Never put raw URL query strings, SQL parameters, emails, tokens, session IDs, or payloads into events.
- If correlation is needed, use policy-approved IDs; do not treat simple hashes as anonymous.
- Never store secrets in exception messages or thread names, as those can also appear in diagnostics.

### Stack Traces Also Require Protection

Stack traces help identify call paths, yet they can reveal internal packages, class/method names, libraries, deployment architecture, or code structure. Enable stack traces only for events that need them; do not raise stack depth just to capture "as much as possible." JDK 25 caps JFR stack depth by default and warns that raising it past the default can degrade performance.

## 5. Apply Time and Size Limits Right When Starting a Recording

For continuous recordings, two critical bounds are:

- `maxage`: maximum time data is retained in the disk repository.
- `maxsize`: maximum storage size retained in the disk repository.

Example starting a default recording retaining at most six hours or 512 MB:

```bash
jcmd <pid> JFR.start \
  name=ops-continuous \
  settings=default \
  disk=true \
  maxage=6h \
  maxsize=512m
```

When either size or age limit is reached, the JVM discards older chunks to retain recent data. This fits ring-buffer style continuous recordings where operations teams dump "what just happened" when an alert fires.

Key points to remember:

- `maxage` and `maxsize` apply only when `disk=true`.
- A value of `0` means unlimited for that constraint; never leave long-term recordings unbounded without external quotas.
- `maxsize` cannot be smaller than the configured `maxchunksize`. JDK 25 defaults the maximum chunk size to 12 MB.
- These limits apply to a single recording's data in the repository, not a host-wide filesystem quota.
- If multiple recordings run concurrently, total storage can approach the sum of each recording's budget plus exported dump files.

### Enforce Both Time and Size Limits

```bash
jcmd <pid> JFR.start \
  name=production-ring \
  settings=default \
  disk=true \
  maxage=4h \
  maxsize=384m
```

This example caps repository data by **both** age and size. Values like 4 hours / 384 MB are illustrative; choose limits based on event rates, JVM instance count, disk budgets, and responder reaction times. Under high event rates, the size limit may be hit before the age limit.

Check the recording:

```bash
jcmd <pid> JFR.check verbose=true
```

Save the returned recording name to dump or stop the right recording.

## 6. Distinguishing the Temporary Repository from Exported Dump Files

JFR uses a **disk repository** to store chunks while a recording runs. When dumping, data is written to a `.jfr` file at the target path. These have two distinct lifecycles:

| Storage Area | Purpose | Limiting / Deletion Mechanism |
| --- | --- | --- |
| JFR disk repository | Temporary chunks for active recordings | Per-recording `maxage`/`maxsize` |
| `.jfr` dump file | Artifact for analysis/handoff | Filesystem quotas, retention jobs, access policies, deletion workflows |
| Scrubbed copy | Copy filtered by event/category/thread | Separate retention; the original remains until deleted |
| Copies in object storage/support tickets | Shared with other teams or vendors | Target system retention and access controls |

**`maxage`/`maxsize` limits do not automatically delete exported dump files.** A continuous recording might retain only a few hours in its repository while older dump files sit around for weeks unless governed by separate retention.

### Configuring a Dedicated Repository

By default, JFR uses the OS temporary directory for its disk repository. For production services, specify a dedicated location:

```bash
java \
  -XX:FlightRecorderOptions=repository=/var/lib/shop/jfr-repository \
  -XX:StartFlightRecording:settings=default,disk=true,maxage=4h,maxsize=384m,name=shop-ops \
  -jar shop-service.jar
```

The repository directory should:

- Reside on a volume with quotas and disk usage alerts.
- Have permissions restricted to the JVM user and authorized operations staff.
- Never sit under a web root, shared public volume, or untrusted user directory.
- Be protected with encryption at rest per infrastructure standards.
- Have cleanup plans when the JVM stops or nodes are replaced.

`preserve-repository` is disabled by default; if you ever need to keep the repository after JVM exit for post-mortem debugging, deliberately evaluate enabling it, lock down permissions, and enforce time-bound deletion. Never turn on preserve as an unmanaged backup mechanism.

## 7. Dumping Specific Time Ranges and Stopping Recordings Safely

When an alert fires, dump only the needed window rather than exporting the entire recording:

```bash
jcmd <pid> JFR.dump \
  name=production-ring \
  filename=/secure/jfr/shop-%p-%t.jfr \
  maxage=30m
```

`maxage=30m` limits dumped data to the most recent 30 minutes. You can also use `begin`/`end` for a specific window:

```bash
jcmd <pid> JFR.dump \
  name=production-ring \
  filename=/secure/jfr/shop-incident.jfr \
  begin=-20m
```

`begin`/`end` values must follow formats supported by JDK 25; relative offsets such as `-20m` conveniently grab recent data. Omitting `end` dumps up to the command execution time. Verify commands on your target JDK and never write files to world-readable paths.

Dumping does not stop a recording. Once sufficient evidence is collected, stop the recording deliberately:

```bash
jcmd <pid> JFR.stop name=production-ring
```

If `JFR.stop` omits `filename`, the recording's buffered data is discarded instead of exported. Use that form only when discarding is intentional. To preserve final data, specify a dump path:

```bash
jcmd <pid> JFR.stop \
  name=incident-profile \
  filename=/secure/jfr/incident-profile.jfr
```

Before dumping, check free disk space and directory permissions. Output files can be large, and exporting writes an extra copy outside the repository.

## 8. Securing Dump Files, Repositories, and Transit Channels

Manage `.jfr` files as sensitive diagnostic artifacts:

| Protection Layer | Requirement |
| --- | --- |
| Filesystem | Dedicated directory, least-privilege ACLs, not world-readable, outside public web paths |
| Encryption at rest | Encrypt volumes/object storage per organizational standards; manage keys separately |
| In transit | Transfer over encrypted channels and authenticated endpoints; never send via personal chat/email |
| Authorization | Only designated incident responders/engineers may read |
| Audit | Log who creates, dumps, downloads, scrubs, shares, and deletes recordings |
| Naming | Never embed emails, customer names, tokens, or personal data in filenames |
| Temporary copies | Dedicated temp directory with quotas and post-processing cleanup |
| Backups | Do not sweep JFR files into general backups without justification and matching retention |

`jcmd` execution rights must also be restricted: JDK 25 docs require running on the same host under the JVM's effective user/group. This provides an OS-level control, not a replacement for dump-file ACLs, JMX security, or host access control.

If using JDK Mission Control over JMX, secure the management channel with authentication, TLS, and network restrictions. Never expose JMX management ports to the Internet or shared user networks.

## 9. Scrubbing Recordings with `jfr scrub`

JDK 25 provides `jfr scrub` to create a new recording by **including or excluding events, categories, and threads** via filters. For example, stripping certain I/O events before handing off a file:

```bash
jfr scrub \
  --exclude-events 'jdk.SocketRead,jdk.SocketWrite' \
  shop-incident.jfr \
  shop-incident-scrubbed.jfr
```

Or keeping only events needed for GC analysis:

```bash
jfr scrub \
  --include-categories GC \
  shop-incident.jfr \
  shop-gc-only.jfr
```

You can filter by event name, category, or thread name:

- `--include-events` / `--exclude-events`
- `--include-categories` / `--exclude-categories`
- `--include-threads` / `--exclude-threads`

**Critical limitation:** `jfr scrub` filters whole events by name/category/thread. It is not a general-purpose tool for redacting sensitive values inside a field while keeping the event. If a custom event logs a token in a field, fix the code emitting the event and record cleanly; exclude that entire event from shared copies if individual fields cannot be stripped safely.

After scrubbing:

```bash
jfr summary shop-incident-scrubbed.jfr
jfr print --events jdk.GarbageCollection shop-incident-scrubbed.jfr
```

Inspect contents before sharing. Scrubbing writes a new file; **the original file remains** and must stay quarantined or be deleted per policy. Never treat a `-scrubbed` suffix as proof that all sensitive data is gone.

## 10. Reviewing Recordings Before Sharing

Minimum review workflow:

1. Identify the investigation purpose and recipient.
2. Check `jfr summary` to see which events exist and total size.
3. Identify unnecessary events, categories, or threads.
4. Use `jfr scrub` to create a filtered copy where appropriate.
5. Inspect the filtered copy with `jfr print` or JMC in an authorized environment.
6. Check fields that might hold tokens, URL queries, SQL, file paths, hostnames, user/tenant IDs, or custom payloads.
7. If sensitive data persists, do not share; revise event settings or emitting code to minimize data.
8. Record the approver, checksum, recipient, purpose, and file expiration date.

Example:

```bash
jfr summary shop-incident.jfr
jfr metadata --events 'com.acme.*' shop-incident.jfr
jfr print --events 'com.acme.OrderOperation' shop-incident.jfr
```

These commands print event data to stdout/terminal. Run them in secure administrative sessions; never redirect output to public CI logs or paste raw output into tickets/chat without review.

### When Can a Recording Not Be Scrubbed Safely?

- A custom event mixes sensitive identifiers and performance metrics in the same field.
- URLs or SQL strings contain both diagnostic info and credentials.
- Exception messages contain sensitive payloads.
- Stack traces or event metadata reveal internal details the recipient is not cleared to see.

In these cases, the safe choice is **not to share the original recording**. Capture a new recording with minimal settings, or produce a sanitized summary report using internal tooling.

## 11. Setting Retention Limits for Every Data Class

No single JFR retention period fits every organization. Retention must reflect operational needs, security policies, contracts, legal regulations, and incident resolution times.

Policies should address each class separately:

| Data Class | Policy Questions to Answer |
| --- | --- |
| Active disk repository | Max age and max size? Should it persist after JVM exit? |
| Unreviewed raw dumps | Who has access? How quickly must it be scrubbed or deleted? |
| Approved scrubbed copies | Where stored, which recipients, and for how long? |
| Copies sent to support/vendors | Which ticket authorizes storage? When does the vendor confirm deletion? |
| Local/CI/temp copies | Are they auto-cleaned? Could they leak into backups or build artifacts? |
| Backups/object versioning | Do deleted files linger in version history or backups? |

**Illustrative policy** example (not a universal default):

- Rolling repository: at most 4 hours or 384 MB per recording.
- Raw incident dumps: stored in quarantine until review finishes, up to the approved internal limit.
- Scrubbed copies: kept only while the investigation/ticket remains open and per recipient requirements.
- Temporary exports: auto-cleaned immediately after report generation.
- Backups: governed by matching retention rules and lifecycle deletion.

Turn retention into auditable, owner-assigned configuration. Never let JFR files accumulate "until the disk fills up."

### Calculating Storage Budgets

If a service runs multiple JVM instances, calculate the aggregate budget:

\[
\text{disk budget} \ge
\sum(\text{maxsize of active recordings})
+ \text{dump exports}
+ \text{temporary copies}
+ \text{operating headroom}
\]

For example, with 20 instances each running a recording capped at 384 MB, repositories alone can require roughly 7.5 GiB if every recording reaches its cap—before accounting for dump files and copies. This is a straightforward budget estimate, not a guarantee of exact filesystem allocation.

Configure disk usage alerts well before hitting quotas. A full volume can cause dump failures or disrupt the application and co-located services.

## 12. Automating Storage Controls and Cleanup

An operational workflow should include:

- Starting recordings with finite `maxage` and `maxsize`.
- Placing repositories on dedicated volumes.
- Dumping to dedicated directories with least-privilege ACLs.
- Recording a manifest for every dump: service/build/JDK/instance/time range/purpose/owner/classification.
- Moving files to quarantine before scrubbing.
- Producing new scrubbed files, reviewing, and approving before sharing.
- Deleting temporary files, originals, and copies per approved retention.
- Checking whether backups or versioned object stores retain old versions.

Do not auto-delete files prematurely while an active incident investigation is underway. Cleanup jobs should honor open tickets or legal holds, yet holds must also have an owner and expiration date.

### Periodic Audits

| Check | Suggested Cadence | Evidence |
| --- | --- | --- |
| Repository maxage/maxsize | On deploy and JFR config changes | `JFR.check`, startup config |
| Volume utilization | Continuous via monitoring | Disk metrics and alerts |
| Expired dump files | Per retention job schedule | Cleanup reports |
| Access permissions | Periodically and after role/staff changes | ACL reviews |
| Custom JFR event fields | Whenever adding/modifying events | Code review and data classification |
| Scrub workflow | Before every external share | Review log and checksums |
| Backup retention | Per backup/security audit cycle | Versioning/retention reports |

## 13. Incident Runbook Involving Recordings

When collecting JFR to investigate production incidents:

1. **Open an incident/ticket** stating the specific technical question to answer.
2. **Choose minimal event settings**, short recording time, and disk bounds.
3. **Check permissions and free space** before starting or dumping.
4. **Dump only the needed time range** rather than exporting everything unnecessarily.
5. **Place the raw file in quarantine** with strict ACLs, encryption, and audit logging.
6. **Review event fields** and produce a scrubbed copy if appropriate.
7. **Verify recipient and transfer channel** before sharing.
8. **Record checksum and manifest** to prevent file mix-ups or tampering.
9. **Delete originals/temps/copies** when retention permits; keep deletion proof.
10. **Close the ticket and release holds** once retention is no longer needed.

If a recording is sent accidentally to the wrong destination:

- Revoke access links/permissions if supported by the system.
- Identify the source file, all copies, and recipients.
- Assess which event fields could have been exposed.
- Follow your organization's data-incident response process.
- Request deletion on target systems and obtain confirmation.
- Fix event settings or custom events to prevent recurrence.

Deleting the local copy on the originating host is not enough; verify object storage, backups, ticket attachments, and downloads as well.

## 14. Common Misconceptions

**"JFR has low overhead, so the files aren't sensitive."** False. Low overhead is a performance property, not a data-safety guarantee.

**"Using `default.jfc` makes data leaks impossible."** False. The default template lowers overhead but still captures event fields; inspect actual settings and contents.

**"`maxage=6h` means dump files auto-delete after six hours."** False. `maxage` bounds data inside the recording's disk repository; exported dump files require their own retention.

**"`maxsize=512m` caps total JFR usage across the whole host."** False. It bounds that single recording's data; multiple recordings and exports still add up against filesystem capacity.

**"`jfr scrub` strips tokens from fields while preserving events."** False. It filters whole events/categories/threads; it is not a general field-level redactor.

**"`.jfr` files only contain JVM numbers."** False. Custom events and several runtime events can contain text, endpoints, file paths, or application data.

**"Stopping a recording erases data from memory and all copies."** False. Stopping a recording does not zeroize memory or purge existing dumps and backups.

**"Use `FlightRecorderPermission` or `SecurityManager` for modern access control."** Unsuitable. `FlightRecorderPermission` is deprecated for removal in Java 25 because the Security Manager is no longer supported; rely on OS permissions, ACLs, JMX security, and storage/network controls.

## 15. Lab: Designing a Safe JFR Policy for shop-service

### Scenario

A Java 25 service runs continuous JFR recording to track CPU, GC, lock contention, and I/O. Support wants to dump recordings when p99 spikes and send them to developers. Currently, a custom event logs full URLs and customer IDs; the repository uses the default temp directory; dumps are written to a shared folder.

### Tasks

1. **Classify data:** identify which events may contain URLs, endpoints, stack traces, customer IDs, or custom payloads.
2. **Fix the custom event:** remove raw URLs/customer IDs; keep only bounded operation, outcome, duration, and counts.
3. **Create a configuration:** start from `default.jfc`, disable unneeded events, and keep I/O events only for targeted diagnostics.
4. **Set bounds:** configure `disk=true` with finite `maxage` and `maxsize`.
5. **Relocate the repository:** move it to a dedicated volume with least-privilege ACLs and quotas/alerts.
6. **Incident dump:** use `JFR.dump` with a time range around the p99 spike.
7. **Scrub:** exclude unneeded events/categories/threads into a separate output file.
8. **Review:** inspect `jfr summary`, metadata, and event content in an authorized environment.
9. **Share:** generate manifest/checksums and send only approved copies via encrypted channels.
10. **Retention:** set deletion dates for originals, scrubbed files, temp files, tickets, and backups.
11. **Test permissions:** test with an unprivileged account to verify it cannot read repositories/dumps or control the JVM.
12. **Drill:** simulate expired files, low disk space, and recordings containing disallowed data; verify alerts and cleanup work.

### Policy Deliverable Template

| Item | Value to Define | Status |
| --- | --- | --- |
| Recording purpose | CPU/GC/locks/I/O or specific target | Undefined |
| JFC settings | default/profile/custom and rationale | Undefined |
| Sensitive events | Event fields, custom events, stack traces | Unreviewed |
| Secret policy | List of strictly prohibited data | Undefined |
| Repository path | Dedicated volume, quota, and ACLs | Undefined |
| maxage/maxsize | Per-recording limits | Undefined |
| Dump destination | Quarantine directory and permissions | Undefined |
| Scrub/review owner | Designated approver | Undefined |
| Share channel | Transfer channel and recipients | Undefined |
| Retention | Originals, scrubbed, temp, backups | Undefined |
| Cleanup evidence | Deletion logs and backup checks | Undefined |

### Completion Criteria

- Explain why recordings can hold sensitive data and why classification is needed.
- Provide minimal-collection JFR configs and custom events free of secrets/payloads.
- Enforce age/size bounds on the disk repository.
- Distinguish repository retention from dump/export retention.
- Use `JFR.dump`, `JFR.stop`, `jfr summary`, and `jfr scrub` appropriately.
- Demonstrate restricted permissions on files, repositories, and transfer channels.
- Document review, sharing, cleanup, and audit workflows.

## References

- [Oracle JDK 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `JFR.start`, `JFR.dump`, `JFR.stop`, `maxage`, `maxsize`, and event settings.
- [Oracle JDK 25 — The jfr Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `jfr configure`, `jfr summary`, `jfr print`, and `jfr scrub`.
- [Oracle JDK 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:StartFlightRecording`, `-XX:FlightRecorderOptions`, repository, chunk size, and disk retention.
- [Java SE 25 API — Recording](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html): API for controlling recordings, `setMaxAge`, `setMaxSize`, dumping, and lifecycle.
- [Java SE 25 API — FlightRecorderPermission](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/FlightRecorderPermission.html): deprecated-for-removal status and why Security Manager is no longer a supported protection mechanism.
- [Oracle JDK 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): roles of JFR/JMC, default/profile templates, and recording analysis.

**Conclusion:** Protecting JFR starts by **not collecting unnecessary data**. Pick event settings aligned with your goal, keep credentials and payloads out of custom events, bound repositories with `maxage`/`maxsize`, secure dump files, and apply separate retention rules to all copies. Use `jfr scrub` to filter events when appropriate while still inspecting contents, since it does not replace field-level redaction. By enforcing access via ACLs, OS user/process isolation, JMX security, and storage policies instead of legacy mechanisms, JFR supports production troubleshooting while maintaining control over data and storage.
