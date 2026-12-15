# Capturing Sufficient Evidence While Avoiding Leaking Secrets in Recordings

JFR recordings, thread dumps, heap dumps, and logs help pinpoint JVM failures, yet they can also contain internal details or sensitive data. A JFR file can capture command-line arguments, system properties, environment variables, stack traces, and application-defined custom events. Thread dumps can reveal thread names, class names, source paths, and locks. Heap dumps can hold object graphs containing strings, byte arrays, sessions, tokens, or live payloads on the heap. Diagnostic commands such as `VM.command_line` and `VM.system_properties` can print startup configuration directly.

Therefore, **diagnostic artifacts must be managed as datasets potentially containing secrets**, even when the initial goal is solely performance troubleshooting. JDK 27 introduces JFR In-Process Data Redaction (JEP 536), which redacts selected command-line arguments, system property values, and environment variables directly inside the JVM. This mechanism is a valuable safeguard, yet its scope is bounded; it does not sanitize heap dumps, thread dumps, application logs, or every JFR event.

## 1. Identify What Data May Appear in Evidence

No artifact type is completely safe by default. Risk depends on enabled events, application logging practices, live heap data, and custom fields defined by developers.

| Artifact | Data That May Appear | Risks to Evaluate |
|---|---|---|
| JFR recording | Command-line arguments, system properties, environment variables, JVM flags, thread names, stack traces, I/O metadata, custom event fields | Tokens in `-D` or env vars, tenant names, internal paths, hostnames, data written by custom events |
| Thread dump | Thread names, thread IDs, states, stack frames, lock and owner details | Thread names may carry request IDs, emails, or tenants; stacks expose packages, classes, methods, and paths |
| Heap dump (HPROF) | Object graph, instances, `String`, primitive arrays, object fields, and virtual thread data | Credentials, cookies, access tokens, private keys in objects/byte arrays, PII, request payloads, caches, and session state |
| GC log | Collector, GC cause, heap occupancy, pauses, safepoints, workers, and timing | Can expose configuration, load, heap size, activity cadence, and deployment details; verbose logs may add metadata |
| Application log | Messages, exceptions, URLs, headers, SQL, requests/responses, correlation IDs, and payloads depending on logging | Can contain virtually any secret if raw data is logged |
| Diagnostic command output | Command line, system properties, VM flags, class names, thread/lock info, heap histograms | Some commands print config values or heap details directly; output may linger in terminal history or CI logs |

### JFR Recording

JFR records events with timestamps, durations, threads, stack traces, and data fields defined by the JVM or application. Recordings can contain:

- `jdk.JVMInformation`, `jdk.InitialSystemProperty`, and `jdk.InitialEnvironmentVariable`, capturing JVM startup state.
- Thread, monitor, file I/O, socket I/O, class loading, GC, and other runtime events.
- Application-defined events emitted via the JFR API. Custom event fields can contain anything application code writes into them.

Never assume JFR holds only performance counters. For instance, a custom event recording raw URLs or request labels can place tokens, account IDs, or customer data into the recording even though JVM startup events were redacted.

### Thread Dump

`jcmd <pid> Thread.print` prints platform threads and mounted virtual threads with stack traces. `Thread.dump_to_file` generates text or JSON dumps of all threads, including names, states, timestamps, and lock details. Ordinary thread dumps are not heap dumps and do not enumerate local variables; nonetheless, thread names, stack frames, locks, and system metadata remain sensitive. If the application embeds user IDs or request payloads in thread names, that data appears in the dump.

### Heap Dump

`jcmd <pid> GC.heap_dump <file>` writes an HPROF dump of the Java heap. This is the highest-sensitivity artifact in most investigations because it retains live object contents: strings, byte arrays, config objects, sessions, caches, requests, and credential references. Heap dumps can also capture virtual threads on the heap. The command has high impact and triggers a Full GC by default unless `-all` is passed.

Collect heap dumps only when an investigative question truly requires object graphs or retained objects. Never capture a heap dump merely "just in case"; files are large, slow to produce, and hold far more data than necessary.

### GC Logs and Application Logs

Standard GC logs are useful for inspecting pauses, heap occupancy, collector phases, and safepoints; they do not record request payloads. Still, treat them as internal data since they reveal configuration and operational behavior. Application logs carry higher risk: messages, exceptions, SQL, URL query strings, headers, and payloads depend directly on logging code.

### Diagnostic Command Output

Certain `jcmd` commands print output requiring separate access control:

| Command | Contents | Classification |
|---|---|---|
| `jcmd <pid> VM.command_line` | Command line used to start the JVM | Sensitive if secrets appear in arguments |
| `jcmd <pid> VM.system_properties` | All system properties | Sensitive; may include passwords, tokens, URLs, or paths |
| `jcmd <pid> VM.flags` | VM flags and current values | Internal; audit paths, configuration, and custom values |
| `jcmd <pid> Thread.print -l` | Thread stacks and lock info | Internal; may reveal thread names, packages, and locks |
| `jcmd <pid> GC.class_histogram` | Class stats and object counts/sizes | Less content than a heap dump yet still reveals application structure |
| `jcmd <pid> GC.heap_dump ...` | HPROF heap dump | Highly sensitive; requires approval and restricted storage |

Even `jcmd -l` prints the main class and command-line arguments of listed JVMs. Never paste that output into public tickets or chats without reviewing it first.

## 2. JDK 27: JFR In-Process Data Redaction

JEP 536 is integrated into JDK 27. By default, JFR redacts selected command-line arguments and initial environment variable/system property values before writing them into a recording. Redacted values are replaced with `[REDACTED]`. No extra flag is required to activate the default filters.

Inspect default filters and syntax examples with:

~~~bash
java -XX:FlightRecorderOptions:help
~~~

JDK 27 provides two sub-options:

| Sub-Option | Data Selected for Redaction | Matching Behavior |
|---|---|---|
| `redact-key` | Values of environment variables and system properties whose keys match; includes `-Dkey=value` in the JVM information event | Case-insensitive glob supporting `*` and `?` |
| `redact-argument` | Command-line arguments matching the filter | Case-insensitive glob supporting `*` and `?`; spaces can match multi-argument sequences |

For example, if an application uses custom keys like `internal-service-secret` and `tenant-api-key`, append them to the default filter list:

~~~bash
java "-XX:FlightRecorderOptions:redact-key=+*internal-service-secret*;*tenant-api-key*" \
     -XX:StartFlightRecording=filename=incident.jfr,settings=default \
     -jar service.jar
~~~

The `+` prefix appends custom filters to the defaults. Omitting `+` replaces the default list, which can accidentally drop built-in patterns protecting passwords and tokens. Patterns are semicolon-separated. When a filter contains spaces, quote the entire JVM option so the shell passes it as one argument.

Example adding a filter for an argument-value pair:

~~~bash
java "-XX:FlightRecorderOptions:redact-argument=+--access-token *" \
     -XX:StartFlightRecording=filename=incident.jfr,settings=default \
     -jar service.jar
~~~

An argument filter containing a space can match both the option flag and its following value. For arguments containing embedded spaces or custom encodings, matching is best-effort; do not treat glob filters as full parsers for arbitrary command-line syntax.

Patterns can also live in a file, one pattern per line, referenced via `@<filename>`. This helps manage long lists, though the filter file itself is sensitive configuration and should be version-controlled, reviewed, and protected like other JVM configs.

### Bounded Scope of Redaction

JDK 27 redaction applies to specific events:

- `redact-argument` applies to command-line arguments in `jdk.JVMInformation`, the `java.command` property in `jdk.InitialSystemProperty`, and matching command-line text inside `jdk.InitialEnvironmentVariable` values.
- `redact-key` applies to `jdk.InitialSystemProperty`, `jdk.InitialEnvironmentVariable`, and `-Dkey=...` entries in `jdk.JVMInformation`.
- Other events such as `jdk.ProcessStart` (child processes) are not redacted by `redact-argument`.
- `jdk.InitialSecurityProperty` is not redacted by `redact-key`.
- Custom JFR events and arbitrary application fields are not automatically scanned for secrets.

Filters use heuristics based on key names or argument patterns rather than semantic secret detection. If a credential is stored under a key like `cfg1`, `x`, or `endpoint`, or inside an unstructured payload, default patterns may miss it. Conversely, a benign key containing `password` in its name may be redacted even when its value is non-secret.

**Never pass `redact-key=none` or `redact-argument=none` in production** to "preserve raw data." Setting `none` disables the respective filter and removes default protections. If inspecting a specific value is necessary, create a controlled recording using synthetic test data containing no real credentials.

### Verifying Redaction with Dummy Data

Before deploying custom filters to production, test in staging using synthetic values, such as:

~~~text
DEMO_API_TOKEN=not-a-real-secret
-Ddemo.password=not-a-real-password
--access-token not-a-real-token
~~~

Capture a JFR recording, then inspect the relevant events in a restricted workspace:

~~~bash
jfr print --events jdk.JVMInformation,jdk.InitialSystemProperty,jdk.InitialEnvironmentVariable test-redaction.jfr
~~~

Confirm the test values were replaced with `[REDACTED]` in the expected events. Note that `jfr print` may emit unredacted data from other events; run it only on access-restricted machines/workspaces and never pipe raw output into terminal logs, CI logs, or tickets. This verification tests the configured filters; it does not prove all secrets across the application are covered.

Redaction happens inside the JVM when events are recorded. You cannot apply new startup flags retroactively to sanitize an already captured recording. Older recordings or other artifacts require dedicated post-capture handling.

## 3. Match Collection Depth to the Diagnostic Question

Collecting more data increases overhead, storage footprint, and exposure risk. Start with the least intrusive artifact capable of answering the question.

| Question | Initial Collection | Escalate Only When |
|---|---|---|
| Is the JVM experiencing CPU/GC/lock spikes? | `default.jfc` JFR or short recording, enabled GC logs | Detailed stacks/events needed: use a short `profile.jfc` recording |
| Which threads are blocked or deadlocked? | A few timestamped thread dumps | Lock details or full virtual threads needed: add `-l` or JSON dump |
| Are pools or schedulers backlogged? | Queue metrics, active workers, rejected tasks, latency | Task-to-stack correlation needed: add JFR or thread dumps |
| Is the heap growing or leaking? | JFR memory/allocation events and class histograms | Object graph/GC roots needed: consider heap dump or JFR path-to-GC-roots |
| Does JVM config differ from expected? | Filtered version, VM flags, and config inventory | Use `VM.command_line` or `VM.system_properties` in restricted zones only when truly necessary |

JFR `default.jfc` suits continuous low-overhead recording; `profile.jfc` collects more detail with greater potential performance impact. A short profile recording is generally preferable to leaving verbose profiling events active continuously.

For heap dumps, JDK 27 notes that `GC.heap_dump` carries high impact depending on heap size and contents and typically requires a Full GC. Confirm the diagnostic question, disk headroom, tolerable pause duration, and storage destination before running it.

## 4. Collect with Least Privilege

### Only Authorized Users and Processes Should Collect

`jcmd` must run on the same host as the target JVM under the same effective user/group that started the JVM. Use a service account or authorized operational account scoped to the exact PID. Never run routinely as root/Administrator when unnecessary, and never broaden attach permissions across groups for convenience.

Before collecting, verify:

1. Incident/ticket ID and the technical question to answer.
2. Affected service, host, or workload; PID and JDK vendor/build.
3. Required time window, timezone, and incident timestamp.
4. Minimal required artifact types.
5. Personnel authorized to collect, analyze, view, and receive artifacts.
6. Protected staging directory, available disk space, and retention policy.

### Create an Access-Restricted Staging Directory

Use a dedicated directory on an encrypted volume or organization-approved storage. Grant access solely to the service owner and required incident responders; avoid shared temp directories, web roots, cloud-synced workspaces, or broadly readable build folders.

On Unix-like systems, use directory mode `0700` and file mode `0600` where compatible with the account model. On Windows, apply NTFS ACLs granting read/write access explicitly to the service account and authorized responders. Verify effective permissions on parent folders, files, and copies; tight file permissions inside an open parent directory can still expose artifacts.

### JFR Recording

On a running JVM, control JFR via `jcmd`:

~~~bash
jcmd <pid> JFR.start name=Incident settings=default duration=10m filename=/secure-evidence/incident.jfr
jcmd <pid> JFR.check name=Incident
jcmd <pid> JFR.dump name=Incident filename=/secure-evidence/incident-partial.jfr
~~~

Substitute `<pid>` and paths for your environment. `JFR.dump` flushes buffered data to disk while keeping the recording running. Switch to `settings=profile` when detailed events are needed and bound collection duration. On JDK 27, default JFR redaction filters are active automatically; organization-specific filters must be configured at JVM startup.

### Thread Dump

Capture several snapshots spaced a few seconds apart for comparison:

~~~bash
jcmd <pid> Thread.print -l > /secure-evidence/threads-01.txt
jcmd <pid> Thread.print -l > /secure-evidence/threads-02.txt
~~~

For workloads with many virtual threads, capture JSON:

~~~bash
jcmd <pid> Thread.dump_to_file -format=json /secure-evidence/threads.json
~~~

JSON thread dumps aid automated parsing yet remain sensitive. Write output straight into the restricted staging directory, never through CI logs or public directories.

### Heap Dump

Only after confirming object-graph analysis is necessary and approved:

~~~bash
jcmd <pid> GC.heap_dump filename=/secure-evidence/heap.hprof
~~~

This command has high impact and may trigger a Full GC. Never send heap dumps over email, chat, or public issue trackers. For external support, prefer filtered reports, histograms, or smaller extracts if sufficient to resolve the issue.

## 5. Redacting Artifacts Outside JFR

JFR In-Process Data Redaction does not clean thread dumps, heap dumps, GC logs, application logs, or diagnostic command outputs. Review and redact those artifacts separately before moving them out of the collection zone.

### Fields to Inspect

- Passwords, API keys, bearer tokens, refresh tokens, cookies, session IDs, and private keys.
- JDBC URLs, connection strings, database credentials, cloud credentials, and vault secrets.
- Authorization headers, query parameters, request/response payloads, and form data.
- Emails, phone numbers, addresses, account IDs, tenant IDs, and personal data.
- Hostnames, internal IPs, bucket names, file paths, cluster names, and internal topology unnecessary to share.
- Thread names, task names, correlation IDs, or exception messages if they embed user identifiers.
- Custom JFR event fields, application log fields, and values recorded by diagnostic agents.

### Preserving Diagnostic Value

Effective redaction removes sensitive values while keeping the structure needed for analysis:

- Preserve timestamps, durations, event types, classes/methods, and stack relationships when non-sensitive.
- Replace credentials with typed placeholders like `[REDACTED_TOKEN]` or `[REDACTED_PASSWORD]`.
- When correlating the same user or request across files, use stable pseudonyms such as `USER_001` or `REQUEST_017`; store the mapping table separately under higher privilege.
- Never directly hash low-cardinality identifiers if recipients could reverse them via dictionary attacks. When linkable pseudonyms are required, use HMAC with an organization-managed key kept separate from the artifacts.
- Mask query values or payloads while keeping field names, endpoint templates, and status codes if needed to diagnose errors.
- Mask exact paths/hostnames while keeping normalized structure like `/service/<instance>/config` if sufficient.

Never edit original files in place via ad-hoc string replacement or raw binary edits. That can corrupt JFR/HPROF formats, break offsets, or destroy evidentiary integrity. Retain originals in restricted storage and produce redacted derivatives using format-aware tooling or controlled report extraction. Hash originals and derivatives separately, recording their relationship.

## 6. Securing Storage and Transfer

### Storage

- Encrypt artifacts at rest on disk/object storage; manage decryption keys separately with strict access limits.
- Enforce ticket/incident-scoped RBAC or ACLs; grant read access only to analysts who need it.
- Enable audit logging for reads, downloads, copies, permission changes, and deletions.
- Never store files in public directories, source repositories, default CI artifacts, chat, email, or broadly visible ticket systems.
- Use neutral filenames without embedding emails, account IDs, tokens, sensitive hostnames, or PII-bearing incident details.
- Define retention expirations upon creation. Purge temporary files and copies at expiration per policy while honoring legal holds or active investigations.

### Transfer

Transfer solely over organization-approved channels with encryption in transit and recipient authentication. Before transferring:

1. Verify the recipient and intended purpose.
2. Confirm the artifact is the exact needed file and redacted to the permitted scope.
3. Compute a SHA-256 hash of each file.
4. Record the manifest, sender/recipient, timestamp, and transfer channel.
5. Deliver the hash via a trusted channel or sign the manifest so recipients can verify integrity.
6. Require the recipient to verify the hash after download.

Example computing SHA-256:

~~~bash
sha256sum incident.jfr threads.json
~~~

In PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\incident.jfr
Get-FileHash -Algorithm SHA256 -LiteralPath .\threads.json
~~~

Hashes detect file modification during handoff; they neither encrypt files nor replace access control. When an artifact is intentionally transformed during redaction, compute a new hash for the derivative and record both the original hash and the derivation relationship.

## 7. Manifests and Chain of Custody

Chain of custody tracks evidence from capture, storage, and analysis through transfer or deletion. Whenever a person or system handles an artifact, record who acted, when, why, and the outcome. Record UTC timestamps in ISO 8601 format, synchronize system clocks, and preserve source timezones if needed for log alignment.

A manifest should contain at minimum:

| Field | Contents |
|---|---|
| Evidence ID | Unique identifier for the artifact |
| Incident/Ticket | Incident or collection request ID |
| Source | Service, environment, host alias, and PID; include only necessary identifiers |
| Runtime | JDK vendor, version/build, OS, and architecture |
| Artifact | File type, neutral filename, size, and format |
| Capture | Tool/command used, UTC start/end timestamps, operator |
| Scope | Time window, events, or data categories collected |
| Integrity | SHA-256 digest, hash timestamp, and tool |
| Redaction | Yes/no, handled fields/patterns, reviewer, and derivative hash |
| Custody | Custodian, recipient, timestamp, purpose, and transfer channel |
| Retention | Classification, ACL, expiration date, and legal hold status |

Never put secrets, raw command-line arguments, passwords, tokens, or payload data into the manifest. If exact capture commands must be retained, store a secret-stripped version or reference a separate restricted record.

Example plain-text manifest:

~~~text
Evidence-ID: INC-2026-0042-JFR-01
Incident: INC-2026-0042
Source: payments-prod / host-alias-03 / PID 18420
Runtime: OpenJDK 27, build recorded in restricted inventory
Artifact: incident-01.jfr
Capture-UTC: 2026-11-29T03:10:00Z .. 2026-11-29T03:20:00Z
Tool: jcmd JFR.start, settings=default
SHA-256: <digest>
Redaction: JDK 27 JEP 536 defaults; custom key filters; reviewed
Custodian: operator-id-17
Transfer: secure evidence vault, 2026-11-29T03:25:00Z
Retention-Until: 2026-12-29
~~~

This illustrates structure only, not real incident data. For forensic or legal investigations, follow organizational procedures and legal counsel; never treat a simple manifest alone as guaranteeing admissibility.

## 8. End-to-End Workflow from Collection to Sharing

### Step 1: Define the Question and Scope

Specify what must be proven: CPU spike, lock contention, GC pauses, heap leak, deadlock, or misconfiguration. Choose the smallest artifact capable of answering it. If thread state suffices, do not capture a heap dump.

### Step 2: Classify Potential Secret Locations

List where secrets may surface: JVM args, `-D` properties, environment variables, custom JFR fields, thread names, heap objects, log messages, and diagnostic command outputs. Check whether JDK 27's default JFR redaction covers them; add key/argument filters matching organizational naming conventions.

### Step 3: Prepare Storage

Provision an access-restricted evidence directory and verify encryption, free space, auditing, and retention. Avoid default temp paths if their permissions violate policy.

### Step 4: Controlled Collection

Run `jcmd` under an authorized account on the JVM's host. Record timestamps, PID, JDK build, and secret-free commands. Cap recording durations and snapshot counts.

### Step 5: Preserve Originals

Immediately after file creation, compute SHA-256, record the manifest, and move originals into read-only or versioning/retention-locked storage. Never open files in tools that upload telemetry or sync to unapproved cloud storage.

### Step 6: Analyze and Produce Derivatives

Analyze originals inside a restricted environment. When sharing is needed, produce extracted reports or redacted derivatives. Retain timestamps, event types, stacks, and required relationships; mask secrets and PII. Never modify originals.

### Step 7: Pre-Release Review

Have a second reviewer inspect derivative contents, metadata, filenames, manifests, hashes, and recipient scope. Check archives, sidecar files, terminal logs, and analysis exports; secrets often linger in copies or intermediate files.

### Step 8: Transfer and Close Out

Deliver over an approved secure channel, confirm recipient hash verification, and update custody logs. Once retention expires, purge artifacts, derivatives, and temporary copies per approved procedure and log deletion. Retain minimal manifests for audit if required.

## 9. Mistakes to Avoid

- Assuming JDK 27 JFR redaction scrubs every event or every secret in a recording.
- Writing secrets into custom JFR events and expecting `redact-key` to catch them.
- Configuring `redact-key` while forgetting `redact-argument`, or vice versa.
- Omitting the `+` prefix when adding filters and inadvertently replacing the defaults.
- Using `none` to capture raw data without formal approval and matching safeguards.
- Running `jcmd VM.command_line` or `VM.system_properties` and pasting output into public tickets.
- Capturing a heap dump when a thread dump or JFR profile suffices.
- Sending raw HPROF/JFR/thread dumps via email or chat.
- Redacting binary files via naive search/replace and corrupting structure.
- Hashing only derivatives without keeping original hashes or linking their provenance.
- Using a broadly accessible staging directory and tightening file permissions only afterward.
- Retaining artifacts indefinitely "just in case."

## 10. Pre-Transfer Checklist

- [ ] Documented incident ID, technical question, and justification for each artifact.
- [ ] Used a least-privilege collection account and verified the exact PID.
- [ ] Checked JDK 27 default JFR redaction and any required custom filters.
- [ ] Verified custom filters using synthetic dummy data, never production secrets.
- [ ] Audited custom JFR events, process-start events, and security-property events outside redaction scope.
- [ ] Classified thread dumps, heap dumps, GC logs, application logs, and diagnostic command outputs.
- [ ] Avoided heap dumps whenever less sensitive artifacts answer the question.
- [ ] Preserved originals intact in restricted storage with zero in-place redaction.
- [ ] Produced and peer-reviewed redacted derivatives while retaining diagnostic utility.
- [ ] Generated SHA-256 hashes and manifests with UTC timestamps for every file.
- [ ] Verified storage and transfer channels use encryption, ACLs, and auditing.
- [ ] Confirmed recipient identity and restricted delivery to strictly needed artifacts.
- [ ] Documented retention periods, legal holds, and deletion workflows.

## Conclusion

JFR recordings, thread dumps, heap dumps, GC logs, and application logs can all expose sensitive data to varying degrees. JDK 27 strengthens safety with JEP 536: JFR redacts selected command-line arguments and initial environment variable/system property values in-process. That scope does not cover every event, custom payload, heap dump, thread dump, or application log. Combine minimal collection, strict access controls, format-aware redaction, encryption, short retention, cryptographic hashing, and chain-of-custody manifests. The objective is to retain enough structure and timing context for diagnosis while exposing only what recipients genuinely need.

## References

- [JEP 536 — JFR In-Process Data Redaction, JDK 27](https://openjdk.org/jeps/536)
- [Oracle Java SE 27 — The java Command, FlightRecorderOptions redaction filters](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Oracle Java SE 27 — The jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html)
- [Oracle Java SE 27 Troubleshooting Guide — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [Oracle Java SE 27 Troubleshooting Guide — Troubleshoot Memory Leaks and Heap Dumps](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshooting-memory-leaks.html)
- [Oracle Java SE 27 Core Libraries — Virtual Threads and Thread Dumps](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html)
- [Oracle Java SE 27 — JFR API Programmer's Guide](https://docs.oracle.com/en/java/javase/27/jfapi/index.html)
- [NIST SP 800-86 — Guide to Integrating Forensic Techniques into Incident Response](https://csrc.nist.gov/pubs/sp/800/86/final)
- [NIST CSRC Glossary — Chain of Custody](https://csrc.nist.gov/glossary/term/chain_of_custody)
