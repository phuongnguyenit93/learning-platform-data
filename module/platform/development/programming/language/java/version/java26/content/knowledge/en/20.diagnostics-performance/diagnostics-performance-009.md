# Limiting Sensitive Data in Logs and Diagnostic Recordings

Logs, Java Flight Recorder (JFR), thread dumps, heap dumps, and fatal error logs help diagnose bugs and analyze performance. However, these artifacts can contain user data, credentials, network addresses, SQL statements, file paths, thread names, or internal application state. When sent to centralized logging systems, support teams, or vendors, diagnostic data can become an information-leakage channel.

Within the scope of module `JAVA_VERSION_JAVA26`, this topic adds an operational safety layer to improvements in HTTP, pattern matching, structured concurrency, the Vector API, security, and JVM optimizations: when measuring performance or investigating failures in those components, collected data must still be scoped to its purpose.

The key principle is **limiting data at the moment the record is created**. Collect only fields genuinely required for the diagnostic question, avoid logging raw requests/responses and secrets, enforce retention limits, and restrict read access. JFR provides mechanisms to enable/disable events, cap stack traces, bound recording size/duration, and filter events via `jfr scrub`; these mechanisms reduce data volume but do not automatically mask every sensitive value inside arbitrary fields.

Java 26 provides stable logging and JFR APIs. No preview/incubator features need to be enabled for the examples in this lesson. Nor does JDK 26 automatically redact every password, token, or PII in application logs or JFR custom events; application event design and operational policies still govern what data gets written. [Java 26 `Logger`](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Logger.html) · [Java 26 JFR `Event`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/Event.html) · [JDK 26 `jfr` command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jfr.html).

## 1. Classify Types of Diagnostic Data

Not every record carries the same risk level. Before enabling logs or creating recordings, determine what data can appear in each artifact.

| Artifact | Typical Contents | Risks to Control |
|---|---|---|
| Application log | Messages, exceptions, request IDs, user IDs, URLs, headers, SQL, business data. | Tokens, passwords, PII, payloads, payment details, or tenant data may be logged verbatim. |
| JVM unified log (`-Xlog`) | GC, safepoints, class loading, JIT, container, runtime subsystems, and file paths. | `debug`/`trace` levels can expose runtime structure, class names, paths, configurations, or environment details. |
| JFR recording (`.jfr`) | Runtime events, thread samples, stack traces, I/O metadata, custom event fields, heap statistics. | Custom fields may hold app data; system events can expose hostnames, file paths, thread names, or properties. |
| Thread dump | Thread names, states, stack traces, monitors/locks, and wait info. | Thread names may embed IDs, tenants, or URLs; stack traces reveal internal classes, methods, and call paths. |
| Heap dump | Object graph, Strings, byte arrays, collections, objects retained in heap. | Can contain access tokens, sessions, temporary passwords, personal data, and unreleased request contents. |
| Fatal error log (`hs_err_pid*.log`) | JVM info, threads, stacks, native frames, command line, and environment depending on version/platform. | `-XX:+ExtensiveErrorReports` can add sensitive details; error files must be protected as internal artifacts. |
| Security/debug trace | TLS, Kerberos, JAAS, PKIX, OCSP, providers, and authentication flows. | Can include protocol data, addresses, byte dumps, or security configuration details. |

A practical classification:

- **Safe for broad logging:** event codes, success/failure outcomes, durations, application versions, random correlation IDs.
- **Log only after de-identification:** tenant references, account references, service names, normalized hostnames or paths.
- **Never log to routine logs/JFR:** passwords, access/refresh tokens, session cookies, Authorization headers, private keys, secret keys, OTPs, payment card data, request/response bodies containing PII, database credentials.
- **Collect only in controlled investigations:** heap dumps, detailed security debug traces, deep stack-trace profiles, GC roots data, and extended fatal error reports.

Even a field not considered a secret can expose personal data or internal architecture. IPs, emails, thread names, tenant IDs, URL queries, and filenames can all be sensitive depending on context.

## 2. Design Application Logs with an Allow-List

Application logs should describe **the event that occurred**, not dump entire input objects. Define a log schema with permitted fields and log only those fields.

Example logging a payment authorization attempt:

```text
event=payment.authorization
requestId=6e17a7f4-5e90-4a42-bb50-8e31c1b7a921
result=DECLINED
reasonCode=ISSUER_UNAVAILABLE
durationMs=184
```

These fields suffice to locate the corresponding request, tally errors, and measure duration. There is no need to log:

```text
Authorization: Bearer eyJ...
Cookie: SESSION=...
cardNumber=...
cvv=...
requestBody={...}
```

### Example with `java.util.logging`

```java
import java.util.UUID;
import java.util.logging.Level;
import java.util.logging.Logger;

final class PaymentService {
    private static final Logger LOG =
            Logger.getLogger(PaymentService.class.getName());

    void authorize(PaymentCommand command) {
        // Generate a random correlation ID; never use email or token as ID.
        String requestId = UUID.randomUUID().toString();
        long started = System.nanoTime();

        try {
            AuthorizationResult result = performAuthorization(command);
            long durationMs = (System.nanoTime() - started) / 1_000_000;

            LOG.log(Level.INFO,
                    "event=payment.authorization requestId={0} result={1} durationMs={2}",
                    new Object[]{requestId, result.code(), durationMs});
        } catch (PaymentGatewayException failure) {
            long durationMs = (System.nanoTime() - started) / 1_000_000;

            // Do not log raw exception messages if they might contain URLs,
            // headers, or gateway payloads.
            LOG.log(Level.WARNING,
                    "event=payment.authorization requestId={0} result=ERROR "
                            + "causeType={1} durationMs={2}",
                    new Object[]{requestId,
                            failure.getClass().getSimpleName(), durationMs});

            // If stack trace/payload is needed for investigation, send to a separate
            // incident channel with stricter access controls and retention.
        }
    }

    private AuthorizationResult performAuthorization(PaymentCommand command)
            throws PaymentGatewayException {
        throw new UnsupportedOperationException("Example only");
    }
}
```

The example uses a random `requestId` to correlate log records within the same request. Do not build correlation IDs by hashing emails, phone numbers, or account numbers and treating them as anonymous: values from a small search space can still be reversed. If stable cross-system linking is needed, use a random reference code or a keyed pseudonym with separate key management.

### Avoid Unchecked `toString()` and Exception Messages

Do not directly log objects that may hold secrets:

```java
// Avoid: toString() may print every field of the request.
LOG.info("incoming request=" + request);

// Avoid: exception message may contain URLs, SQL, or response bodies.
LOG.log(Level.WARNING, "request failed", exception);
```

Construct safe messages using selected fields. For errors requiring stack traces, classify exceptions and decide explicitly which destinations are allowed to receive stack traces. Never assume every library strips tokens from exception messages.

### Filters and Formatters Are Not the Sole Line of Defense

`java.util.logging.Logger` checks the log level first, creates a `LogRecord`, calls `Filter` if present, and forwards the record to `Handler`. The `Formatter` may run afterward, or formatting may even be deferred. `Filter` is useful for dropping records by level or condition, not as an automatic detector that redacts all secrets. If a secret has already been concatenated into a message or placed in parameters, stripping it in one formatter does not guarantee other handlers or sinks cannot see it.

Minimize data before creating the `LogRecord`; use `Filter`/`Formatter` as an additional defense layer. With other logging frameworks, apply the same principle at their corresponding APIs and appenders.

## 3. Keep Secrets Out of URLs, SQL, and Exceptions

Some seemingly benign log entries often carry sensitive data:

| Source | Risk Example | Safer Logging Practice |
|---|---|---|
| URL | Query string containing `access_token`, email, reset code. | Log normalized scheme/host/path; strip query and fragment or keep only allow-listed parameter names. |
| HTTP header | `Authorization`, `Cookie`, `Set-Cookie`, API keys. | Log only header names needed for diagnostics and present/absent status; never log values. |
| SQL | Bind parameters containing emails, account numbers, search queries. | Log operation, logical table, duration, and row count; do not log bind values. |
| Exception | Message may contain endpoints, response bodies, or queries. | Log exception type, internal error code, and request ID; send stack traces only to controlled sinks. |
| Thread name | `worker-user-12345` or email in thread name. | Use functional thread names like `payment-worker-3`. |
| Metric label | User ID or request ID as label. | Use low-cardinality labels like service, operation, status; keep correlation IDs in controlled logs. |

Regex masking such as `password=...` can help with legacy data, but it does not replace an allow-list. Secrets can appear in many encodings, field names, JSON formats, URL encodings, or unstructured exception messages. If redaction at a gateway/appender is unavoidable, test varied inputs and verify every sink, including local files, console, agents, and log collectors.

## 4. Design JFR Custom Events Without Sensitive Payloads

JFR records events with timestamps, durations, and payloads. Applications can define custom events by extending `jdk.jfr.Event`. Declared fields become data inside `.jfr`; `String` fields can contain whatever string the code assigns to them. Therefore, never place raw requests, tokens, or object `toString()` output into custom events.

Example event storing only event ID, random correlation ID, outcome, and duration:

```java
import jdk.jfr.Category;
import jdk.jfr.Description;
import jdk.jfr.Enabled;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;

@Name("com.example.PaymentAuthorization")
@Label("Payment Authorization")
@Category({"Application", "Payment"})
@Description("Records the outcome and duration of an authorization attempt")
@Enabled(false) // Recorded only when a recording explicitly enables this event.
final class PaymentAuthorizationEvent extends Event {
    @Label("Request ID")
    String requestId;

    @Label("Result")
    String result;

    @Label("Duration")
    long durationMillis;
}

final class PaymentInstrumentation {
    static void record(String requestId, String result, long durationMillis) {
        PaymentAuthorizationEvent event = new PaymentAuthorizationEvent();

        // Avoid collecting/formatting work if the event will not be recorded.
        if (!event.shouldCommit()) {
            return;
        }

        event.requestId = requestId; // Random ID, not PII/credentials.
        event.result = result;       // Fixed outcome code, not free-form message.
        event.durationMillis = durationMillis;
        event.commit();
    }

    static void configure(Recording recording) {
        recording.enable(PaymentAuthorizationEvent.class)
                .withoutStackTrace();
    }
}
```

`@Enabled(false)` leaves the event disabled by default. Authorized recordings can enable the event via `Recording.enable(...)`. `Event.shouldCommit()` indicates whether the event will actually be recorded under active recording settings and thresholds; check it before computing expensive data. `withoutStackTrace()` avoids recording stack traces for the event when stacks are unnecessary.

These options reduce data volume and overhead, yet **do not replace field validation**. If code assigns an access token to `requestId`, the token is still written when the event is enabled. Use allow-listed data types/codes, and do not add a “rawMessage” field for debugging convenience.

### Default Events and Stack Traces

JFR events are enabled by default unless disabled by configuration or annotation. When designing custom events that might carry sensitive details, consider `@Enabled(false)` so they run only during deliberate recordings. Stack traces help locate call sites, yet they also expose class names, packages, paths, and execution context; enable them only when needed.

JFR `EventSettings` supports `withoutStackTrace()`, `withThreshold(...)`, `withPeriod(...)`, and `with(...)`. Threshold/period/throttle limit how many events are recorded, not field masking. Never assume a high threshold eliminates every event containing secrets.

## 5. Choose JFR Events Based on the Diagnostic Question

Do not keep all events enabled at high detail for long durations. Start from the question you need to answer:

| Question | Data Typically Needed | Data Likely Unnecessary |
|---|---|---|
| Why did latency rise? | Execution samples, monitor contention, GC pauses, socket/file I/O duration. | Custom request payloads, headers, or bodies. |
| Why did heap grow? | Allocations, heap summary/statistics, and needed object lifetimes. | Full heap dump if only allocation trends are needed. |
| Why did GC pauses lengthen? | GC, safepoints, heap regions, and pause durations. | Application events holding user data. |
| Why did TLS/Kerberos fail? | Time-bounded security debug trace, endpoint, and error code. | Hex dumps or raw protocol data if unnecessary. |
| Why did a business operation fail? | Custom events with operation code, outcome, duration, and correlation ID. | Raw requests, tokens, credentials, and business payloads. |

JDK 26 provides `default.jfc` and `profile.jfc`. `default.jfc` collects a low-overhead dataset suited for continuous recordings; `profile.jfc` collects more detail and may incur higher overhead, so use it for short periods when needed. Inspect the actual configuration files of your deployed JDK; do not assume identical events are enabled or disabled across versions.

## 6. Create JFR Configurations That Omit Unneeded Data

Use `jfr configure` to derive a custom `.jfc` based on `default.jfc`. The example below disables events recording initial property values if diagnostics do not need them:

```bash
jfr configure \
    --output restricted.jfc \
    jdk.InitialSystemProperty#enabled=false \
    jdk.InitialSecurityProperty#enabled=false
```

These events are helpful when inspecting JVM/JDK configuration, yet they can also disclose system properties or security properties. Enable them only in controlled recordings when the diagnostic question requires them. Depending on needs, you can disable additional I/O, file, socket, or custom events unneeded for the investigation. Check event lists with `jfr metadata` and the specific JDK's `.jfc` file before applying.

Start a recording with the restricted configuration:

```bash
java \
  -XX:StartFlightRecording:settings=restricted.jfc,filename=app.jfr,maxage=30m,maxsize=256m \
  -jar application.jar
```

`maxage` and `maxsize` cap data retained in the recording's disk repository. They prevent unbounded recording growth; they are not a deletion policy for files already dumped to another directory. Manage `.jfr` files separately once dumped.

### Configuring Events at Runtime with `Recording`

```java
import jdk.jfr.Configuration;
import jdk.jfr.Recording;
import java.nio.file.Path;
import java.time.Duration;

static void capture(Path destination) throws Exception {
    Configuration configuration = Configuration.getConfiguration("default");

    try (Recording recording = new Recording(configuration)) {
        recording.setName("bounded-diagnostic-recording");
        recording.setMaxAge(Duration.ofMinutes(30));
        recording.setMaxSize(256L * 1024 * 1024);
        recording.setToDisk(true);

        // Do not collect properties if unneeded for investigation.
        recording.disable("jdk.InitialSystemProperty");
        recording.disable("jdk.InitialSecurityProperty");

        // Enable only needed custom events without stack traces.
        recording.enable(PaymentAuthorizationEvent.class)
                .withoutStackTrace();

        recording.start();
        runDiagnosticWorkload();
        recording.stop();
        recording.dump(destination);
    }
}
```

The code illustrates bounding events and repository retention time. `Recording.dump(...)` writes data to a file; the destination file must still be protected by access permissions, encryption at rest, and system retention policies. `Recording.close()` releases recording data held inside the JVM, but does not delete a `.jfr` file already dumped to disk.

## 7. Use `jfr scrub` Before Sharing Recordings

If a recording already exists, `jfr scrub` can create a new file by keeping or excluding events, categories, and threads using filters:

```bash
jfr scrub \
    --exclude-events 'com.example.PaymentDebugPayload,jdk.InitialSystemProperty' \
    input.jfr \
    shareable.jfr
```

Or keep only approved event categories:

```bash
jfr scrub \
    --include-categories 'GC,Java Application' \
    input.jfr \
    shareable.jfr
```

`jfr scrub` filters **entire events** by name, category, or thread. It is not a field-editing tool that replaces a password string with `[REDACTED]`. If `com.example.PaymentDebugPayload` has a field containing a token, exclude that entire event from the shared file; if diagnostic data is still needed, create a new custom event containing only allow-listed fields.

Distinguish the commands:

| Command | Effect | Modifies Original Recording? |
|---|---|---|
| `jfr print --events ... input.jfr` | Prints only selected events to stdout. | No. |
| `jfr summary input.jfr` | Displays event counts and size statistics. | No. |
| `jfr scrub ... input.jfr output.jfr` | Creates a new recording after filtering events/categories/threads. | No; writes a separate output file. |

Do not mistake `jfr print --events` for data removal: the original file still contains all events. After scrubbing, verify the output:

```bash
jfr summary shareable.jfr
jfr print --events 'com.example.PaymentAuthorization' shareable.jfr
```

Inspect the output with JFR/JMC tools to confirm sensitive events were removed. If you cannot verify the new file is free of protected data, do not share it. Keep the original in an access-restricted investigation area per internal procedures; do not overwrite the original before verifying the scrubbed copy.

## 8. Protect Heap Dumps, Thread Dumps, and Fatal Error Logs

JFR is not the only artifact requiring protection.

### Heap Dumps

Heap dumps can contain nearly every object retained in the heap: sessions, tokens, request objects, cache entries, message contents, and temporary strings. Generate a heap dump only when a specific question demands it, such as locating references causing a memory leak.

```bash
jcmd <pid> GC.heap_dump /secure-diagnostics/app-heap.hprof
```

`jcmd` is Oracle's recommended replacement for legacy commands like `jmap` in many diagnostic tasks. Heap dumps must be treated as highly sensitive data: restrict readers, encrypt in transit and at rest, never attach to public tickets, and delete according to approved retention schedules.

### Thread Dumps

Thread dumps are usually less sensitive than heap dumps, yet they can still reveal thread names, class/method names, locks, and call paths. Application-assigned thread names may embed URLs or identifiers; use functional role names (`http-worker-4`, `payment-consumer-2`), and never put emails, tenants, or user IDs in thread names.

```bash
jcmd <pid> Thread.print
```

If thread dumps are sent to a log collector, apply the same access controls and retention as operational logs; never assume stack traces are always harmless.

### Fatal Error Logs and Extensive Error Reports

The JVM creates a fatal error log when encountering an unrecoverable failure. You can set its path with `-XX:ErrorFile`:

```bash
java \
  -XX:ErrorFile=/secure-diagnostics/hs_err_pid%p.log \
  -jar application.jar
```

`-XX:+ExtensiveErrorReports` enables additional details in error files; JDK 26 documentation warns its output can be large and contain sensitive information. This option is off by default. Enable it only when investigations require extra data and a secured storage location is available.

If using `-XX:+HeapDumpOnOutOfMemoryError`, configure `-XX:HeapDumpPath` to a dedicated directory with restricted permissions. Never place heap dumps alongside public log files or downloadable web directories.

## 9. Control Security Debug and JVM Unified Logging

`-Xlog` is the unified logging system for JVM components. Enable only the exact tags and levels required for diagnostics, limit file rotation, and avoid prolonged `all=trace` in production.

Example logging only GC info with bounded file count:

```bash
java \
  -Xlog:gc=info:file=/secure-diagnostics/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar application.jar
```

Unified logging focuses on JVM subsystems; it does not understand which fields in application logs are passwords. If the application writes secrets to stdout/stderr, redirecting stdout/stderr to files or container log collectors will still store those secrets.

`java.security.debug` and GSS/Kerberos/JSSE debug properties help investigate security issues, yet must be bounded in duration and access. Oracle warns that some debug traces can contain sensitive data; `certpath,ocsp,verbose` can print hexadecimal dumps of OCSP requests/responses. Never leave `java.security.debug=all` enabled as a production default.

```bash
# Enable only during a controlled investigation window.
java -Djava.security.debug=certpath,ocsp -jar application.jar
```

When the investigation finishes, disable debug flags, close recordings, revoke temporary access, and handle files per retention policies. Do not send detailed security logs to channels broader than the investigating team.

## 10. Access Controls for Recordings and Diagnostic Channels

JFR can be controlled via `jcmd`, in-process APIs, or `FlightRecorderMXBean` over JMX. Permissions to create, dump, read, and control recordings must therefore be managed like permissions to read security logs.

- Allow only approved OS accounts or service accounts to attach to the JVM.
- If the environment does not require runtime attach, consider `-XX:+DisableAttachMechanism`; this option prevents attach tools like `jcmd` from controlling the JVM, so evaluate operational impact before enabling.
- If using remote JMX, enable authentication, TLS, restrict network access, and grant minimal MBean permissions. Never expose an unauthenticated JMX port to a public network.
- Store `.jfr`, `.hprof`, `hs_err_pid*.log`, and GC/security logs in dedicated directories; enforce strict ACLs/permissions, encryption at rest, and encryption in transit.
- Do not attach recordings to public tickets, chat, or public object storage. Use controlled support repositories with explicit deletion deadlines.
- Audit who created, downloaded, analyzed, and shared artifacts; grant access only for the duration of the investigation.

The JFR disk repository defaults to the system temporary directory. `-XX:FlightRecorderOptions:repository=...` can specify a dedicated repository directory; `preserve-repository` controls whether repository files are kept after JVM exit and defaults to `false`. Do not keep repositories long-term without a valid reason and protective policies.

## 11. Limit Storage Time and Size

Long-running recordings can accumulate large amounts of data. Set bounds right at startup:

| Mechanism | Effect |
|---|---|
| `maxage` / `Recording.setMaxAge(Duration)` | Retains data only for a time span; older chunks are evicted from the repository. |
| `maxsize` / `Recording.setMaxSize(long)` | Caps disk repository size; older chunks are deleted to make room. |
| `duration` / `Recording.setDuration(Duration)` | Automatically stops the recording after a preset duration. |
| `filename` / `Recording.setDestination(Path)` | Specifies where the recording file is written. |
| `Recording.close()` | Releases recording data inside the JVM. |

Without `maxage` or `maxsize`, the disk repository can grow unboundedly. Repository limits do not delete `.jfr` files already dumped, heap dumps, or copied files; maintain separate retention jobs or deletion procedures for those artifacts.

Example recording bounded to 15 minutes and 128 MB:

```bash
java \
  -XX:StartFlightRecording:settings=default,filename=incident.jfr,duration=15m,maxage=15m,maxsize=128m \
  -jar application.jar
```

`default` is the JDK's built-in JFR configuration. If more detail is needed, create a custom `.jfc` with `jfr configure`, verify enabled events, and measure overhead before deploying.

## 12. Controlled Incident Handling Workflow

A concise workflow helps operations teams gather diagnostic data while reducing data-exposure risks:

1. **Define the question:** latency, GC, memory leak, deadlock, TLS, or business failure. Collect only events required for that question.
2. **Choose data level:** start with JFR `default.jfc` or JVM logs at `info`; escalate to `profile`, deep stack traces, security debug, or heap dumps only with justification.
3. **Check schemas:** review application logs and custom JFR events to ensure no raw bodies, headers, passwords, tokens, PII, or object `toString()` calls are present.
4. **Bound recordings:** set duration, max age, max size, event settings, and stack traces as needed.
5. **Protect outputs:** write to dedicated directories with strict ACLs, encryption, and limited download access.
6. **Analyze in trusted environments:** prefer `jfr summary`, event filters, and JMC; export only what reports require.
7. **Scrub before sharing:** use `jfr scrub` to strip unneeded events/categories/threads; verify output files and remember the tool does not redact individual fields.
8. **Close and clean up:** disable debug/recordings, revoke temporary access, purge expired artifacts, and log file recipients.

If you discover a secret was written to an artifact, treat the artifact as a copy of the secret: restrict access, purge from sinks and copies per procedure, and rotate/revoke credentials if needed. Deleting a log entry in one dashboard does not guarantee copies in agents, buffers, archives, or backups are gone.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| JFR is binary, so it holds no sensitive data. | JFR can contain String fields, stack traces, I/O metadata, and custom event payloads. Binary is merely a storage format. |
| Enabling default JFR makes the JDK automatically mask passwords/tokens. | There is no universal redaction for arbitrary event fields; applications must bound data at event creation. |
| `jfr print --events` deletes other events from the recording. | This command only filters display output; the original file stays intact. Use `jfr scrub` to create a newly filtered file. |
| `jfr scrub` replaces a secret field with `[REDACTED]`. | `jfr scrub` filters events/categories/threads, not field-level redaction. If an event holds a secret, exclude the entire event or create a safe recording. |
| `withoutStackTrace()` removes all sensitive data. | It only disables stack traces for that event; payload fields are still recorded as usual. |
| `threshold`, `period`, and `throttle` are secret filters. | They limit event frequency or duration, not field contents. |
| Heap dumps contain only GC information. | Heap dumps contain the object graph and can include tokens, sessions, PII, and business data. |
| Thread dumps are insensitive because they lack heap objects. | Thread names, stack frames, and lock contexts can still reveal internal details. |
| `-XX:+ExtensiveErrorReports` should be on by default for easier debugging. | JDK 26 disables it by default; docs warn extended error reports can include sensitive data. |
| Setting `maxage`/`maxsize` deletes all dumped files. | These limits apply to the disk repository; output files and heap dumps require separate retention. |
| Hashing email/user ID makes it anonymous. | Unkeyed hashes can be reversed via dictionary attacks; use random reference IDs or separately managed keyed pseudonyms. |

## 14. Checklist Before Enabling Logging/Recording

- [ ] Defined the diagnostic goal and enabled only necessary events/logs.
- [ ] Avoided logging passwords, tokens, cookies, private keys, OTPs, payment data, or raw request/response bodies.
- [ ] Applied allow-lists to log fields and custom JFR events.
- [ ] Avoided logging unchecked object `toString()` or exception messages.
- [ ] Correlation IDs are random/opaque values, not direct PII encodings.
- [ ] Treated thread names, URL queries, SQL binds, file paths, and host/IPs as potentially sensitive.
- [ ] Custom JFR events use `@Enabled(false)` when default recording is unnecessary; checked `shouldCommit()` before costly data collection.
- [ ] Disabled stack traces for events not needing traces; understood stack traces are not a redaction layer.
- [ ] Used restricted `.jfc` configs and verified the JFR settings of the exact JDK.
- [ ] Set duration, max age, and max size for recordings; enforced separate retention for dump files.
- [ ] Used `jfr scrub` to filter events before sharing and verified outputs; did not confuse with `jfr print`.
- [ ] Stored heap dumps, thread dumps, JFR, and fatal error logs in access-restricted, encrypted storage with deletion schedules.
- [ ] Enabled security debug and `-XX:+ExtensiveErrorReports` only with justification and over controlled windows.
- [ ] Secured `jcmd`/attach and JMX according to operational policies.
- [ ] Maintained procedures to handle and rotate credentials if a secret is ever exposed.

## Official References

- [Java SE 26 — `java.util.logging.Logger`](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/Logger.html)
- [Java SE 26 — `LogRecord`](https://docs.oracle.com/en/java/javase/26/docs/api/java.logging/java/util/logging/LogRecord.html)
- [Java SE 26 — JFR `Event`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/Event.html)
- [Java SE 26 — JFR `Recording`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/Recording.html)
- [Java SE 26 — JFR `EventSettings`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/EventSettings.html)
- [Java SE 26 — JFR package settings](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/package-summary.html)
- [The `jfr` Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jfr.html)
- [The `java` Command — JDK 26, JFR and Error Reports](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Diagnostic Tools — JDK 26](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html)
- [Troubleshooting Memory Leaks — JDK 26](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshooting-memory-leaks.html)
- [Troubleshooting Security — JDK 26](https://docs.oracle.com/en/java/javase/26/security/troubleshooting-security.html)
- [JDK 26 Release Notes — JFR event defaults](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)

*Content updated: 27-11-2026. Logging/JFR APIs in this lesson are stable APIs. JFR scrub filters events, categories, and threads; it does not redact individual fields. Log, recording, and dump data must be limited at the source, protected in storage, and deleted per retention policy.*
