# Protecting Sensitive Data and Controlling Overhead During Diagnostic Collection

In Java 21, runtime observability tools such as Java Flight Recorder (JFR), logging, JMX, thread dumps, heap dumps, and GC logs help locate the root cause of incidents. However, diagnostic data can contain sensitive information or increase load if collected too broadly, recorded too long, or stored without control.

A safe diagnostic workflow must answer two questions: what data is genuinely needed to investigate, and what is the cost of collecting that data? Reduce data at the source, limit collection scope and duration, protect artifacts after creation, and grant access only to those who need it.

## 1. What can diagnostic data reveal?

Application logs are not the only artifacts at risk of containing sensitive data. Each type of artifact can expose a different part of the running environment and data.

| Diagnostic source | Data that may appear | Risk |
|---|---|---|
| Application logs | User IDs, emails, request paths, query strings, error contents, accidentally logged tokens | Exposure of personal data, credentials, or business information |
| JFR recordings | Stack traces, thread names, classes/methods, socket metadata, custom event fields, environment info | Reveals application structure, hosts, endpoints, or data written by the application into events |
| Heap dumps | Object graphs, strings in heap, requests/responses, sessions, access tokens, keys, or user data still in memory | Can contain large amounts of sensitive data in recoverable form |
| Thread dumps | Thread names, stack traces, class names, locks/monitors, and thread state info | Reveals processing structure, service names, paths, or identifiers placed in thread names |
| GC logs | GC timestamps, heap sizes, pauses, collector name, and runtime info | Reveals load patterns, data sizes, and activity cadence |
| JMX/MBeans | Runtime arguments, system properties, thread/heap metrics, MBean info, and management operations | Can expose configuration or allow runtime control if the endpoint is accessed without authorization |
| Core dumps | Process memory state at dump time | Can contain secrets, heap data, and other sensitive information |

A heap dump can contain application data strings held in memory. For example, access tokens, request contents, temporary passwords, or personal data may still exist in the object graph. Thread dumps generally focus on stacks and synchronization state rather than capturing values of all local variables; nevertheless, thread names, class names, stack frames, and lock metadata can still expose internal information.

Treat production diagnostic artifacts as data requiring protection, even when the tool generating them is provided by the JDK.

## 2. Classifying data before enabling collection

Before enabling an event, adding a log field, or taking a dump, identify which category the data falls into:

- **Operational information:** processing duration, request counts, success/failure status, queue size.
- **Internal identifying information:** service name, hostname, thread name, tenant ID, user ID, key ID.
- **Personal or business data:** email, phone number, address, transaction content, request body.
- **Authentication secrets:** password, access token, refresh token, cookie, API key, private key, session secret.

Collect only the minimum fields needed to answer the operational question. For example, when investigating a slow endpoint, you typically need the route template, status class, duration, and trace ID; you do not need to record the full URL with query strings, request body, or authorization header.

Do not record secrets in logs, JFR events, thread names, system properties, or filenames. Avoid passing secrets via command-line flags like `-Dapi.password=...`, because command lines can appear in process inspection or runtime diagnostics. Use a secret manager, keystore, or secret provisioning mechanism appropriate to the deployment platform.

If multiple events need to be correlated, use a random correlation ID or a tokenized identifier. Do not use access tokens, emails, or personal data as correlation IDs.

## 3. Safe logging: reducing data at the source

Logging should record events and processing outcomes, not copy entire user inputs. A useful log entry typically contains:

- Timestamp and severity.
- Normalized operation name or route template.
- Categorized outcome, such as success, validation_error, timeout.
- Duration and necessary measurements.
- A correlation ID containing no authentication information.
- A stable error code instead of raw exception messages that might contain input data.

Example using the JDK's `System.Logger` with controlled fields:

~~~java
public final class RequestLogging {
    private static final System.Logger LOG =
            System.getLogger(RequestLogging.class.getName());

    static void completed(
            String operation,
            String outcome,
            long durationMillis,
            String correlationId
    ) {
        LOG.log(
                System.Logger.Level.INFO,
                "operation={0}, outcome={1}, durationMs={2}, correlationId={3}",
                operation,
                outcome,
                durationMillis,
                correlationId
        );
    }
}
~~~

In this example, `operation` and `outcome` should come from an allowed value set, and `correlationId` must be generated under a policy excluding PII and secrets. Do not pass raw URLs, query strings, request bodies, cookies, or authorization headers into these parameters.

### Redaction and normalization

If business requirements compel logging an identifier, consider:

- Replacing it with an irreversible internal identifier token in the logging system.
- Logging only a partial value when sufficient for correlation.
- Applying a field allowlist instead of trying to blacklist every sensitive field.
- Normalizing control characters to prevent log injection.
- Not logging verbatim exception messages if exceptions can embed user data or secrets.

Redaction at the final log processing layer is not always sufficient. Original data may already have passed through asynchronous queues, buffers, or intermediate systems. It is best not to put sensitive data into log events in the first place.

### Retention and log access permissions

Production logs should have:

- Role-based restricted read access.
- Encryption in transit and at rest if supported by the infrastructure.
- Retention aligned with investigation purposes and archival requirements.
- Size/time-based rotation to avoid filling disks.
- An audit trail for accessing or exporting sensitive data.
- A secure deletion workflow per policy upon expiration.

Do not send production logs to personal machines or public sharing channels for convenience during investigation. When sharing is necessary, create a filtered/redacted copy and inspect its contents before transfer.

## 4. JFR: deep collection with limits

Java Flight Recorder is a profiling and diagnostics tool built into the JDK. JFR can record events about the JVM, garbage collection, threads, class loading, execution samples, lock contention, and application-defined events.

JFR is designed for low overhead in many production configurations, though that does not mean zero overhead. Event configuration, frequency, stack traces, recording duration, and file-writing load all affect cost.

The JDK provides two commonly used configurations:

| Configuration | Purpose | Characteristics |
|---|---|---|
| `default.jfc` / `settings=default` | Continuous monitoring or initial collection | Less detail, typically lower overhead |
| `profile.jfc` / `settings=profile` | Deeper investigation over a bounded period | Collects more detail and may incur higher overhead |

Start with the `default` configuration for long-term recordings. Only use `profile` or enable additional events/stack traces when there is a specific investigation question. Measure overhead on a production-like workload before rolling out custom configurations broadly.

### Starting a time-bounded recording with jcmd

You can control JFR on a running JVM using `jcmd`:

~~~text
jcmd <pid> JFR.check
jcmd <pid> JFR.start name=incident settings=default duration=5m filename=/secure/diagnostics/incident.jfr maxage=30m maxsize=256m
~~~

In the example:

- `<pid>` is the process ID of the JVM to investigate.
- `settings=default` selects the default configuration.
- `duration=5m` limits the recording duration.
- `filename` points to a secured diagnostic directory.
- `maxage` and `maxsize` limit the age and size of the recording stored on disk.

Options must be verified against the recording type and running JDK version. The sizes and durations in the example are illustrative; choose values based on event generation rate and storage budget.

You can check recordings, dump data, or stop a recording:

~~~text
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=incident filename=/secure/diagnostics/incident-snapshot.jfr
jcmd <pid> JFR.stop name=incident
~~~

After collection, use the `jfr` tool to view a summary or filter events:

~~~text
jfr summary /secure/diagnostics/incident.jfr
jfr print --events jdk.GarbageCollection,jdk.ExecutionSample /secure/diagnostics/incident.jfr
~~~

Extract only the needed events. A full recording can contain stack traces, thread names, class names, addresses, or environment metadata; apply the same classification and protection policies as for logs.

## 5. Choosing events and stack traces by investigation question

Do not enable every event with stack traces merely to have complete data. Start from the question:

| Question | Data that may be needed |
|---|---|
| Are there abnormal GC pauses? | Garbage collection, GC phases, and pause duration |
| Where are threads consuming CPU? | Execution samples and appropriate stack traces |
| Is there lock contention? | Java monitor/lock events and wait durations |
| Is there allocation pressure? | Allocation events with appropriate thresholds and sampling |
| Where are tasks waiting long on I/O? | Socket/file I/O duration and related events, depending on support |
| Which requests is the application processing slowly? | Custom events containing normalized operation, duration, and outcome |

Stack traces are helpful when identifying call paths, but increase recording size and collection/write costs. High-frequency events can generate huge data volumes, especially when stack traces are enabled for every occurrence.

Events can be configured using JFR settings or a custom configuration. Set threshold, period, stack trace, and enabled state according to the specific question. Do not record payloads, tokens, SQL text with sensitive data, or full URLs into events.

## 6. Custom JFR events: record only allowed fields

Applications can define custom events using the `jdk.jfr` API. Events should record operational measurements and normalized values, not raw requests or authentication data.

~~~java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.StackTrace;

@Name("com.example.RequestSummary")
@Label("Request summary")
@Category({"Application", "Requests"})
@StackTrace(false)
final class RequestSummaryEvent extends Event {
    @Label("Operation")
    String operation;

    @Label("Outcome")
    String outcome;

    @Label("Duration in milliseconds")
    long durationMillis;
}

final class RequestMetrics {
    static void record(
            String operation,
            String outcome,
            long durationMillis
    ) {
        RequestSummaryEvent event = new RequestSummaryEvent();

        if (!event.shouldCommit()) {
            return;
        }

        event.operation = allowlistedOperation(operation);
        event.outcome = allowlistedOutcome(outcome);
        event.durationMillis = durationMillis;
        event.commit();
    }

    private static String allowlistedOperation(String value) {
        return switch (value) {
            case "create-order", "get-order", "cancel-order" -> value;
            default -> "other";
        };
    }

    private static String allowlistedOutcome(String value) {
        return switch (value) {
            case "success", "timeout", "rejected", "failure" -> value;
            default -> "other";
        };
    }
}
~~~

The example uses `shouldCommit()` to skip field assignment and commit when the event is not enabled or does not need to be recorded under the current configuration. `@StackTrace(false)` disables stack traces for this event, reducing data volume and avoiding unnecessary call-path collection.

Principles for custom events:

- Add only fields with a clear operational purpose.
- Use enums or allowlists instead of raw strings from requests.
- Do not record access tokens, secret session IDs, request bodies, emails, or payment data.
- Do not put verbatim exception messages into fields.
- Give events stable names with a dedicated namespace.
- Measure overhead if events are committed at high frequency.

JFR events are a data storage channel. Enabling an event only during a short recording does not make sensitive data safe; the recording file must still be protected.

## 7. Heap dumps: high-sensitivity artifacts

A heap dump records the heap's object graph at the moment of capture. It is one of the artifacts with the highest risk of data exposure because it can contain objects and strings held by the application.

You can create a heap dump using `jcmd`:

~~~text
jcmd <pid> GC.heap_dump /secure/diagnostics/heap.hprof
~~~

You can configure the JVM to generate a heap dump on an OutOfMemoryError:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure/diagnostics
~~~

Notes:

- Heap dumps can be very large; check disk space before enabling.
- Creating a dump can pause the application or significantly reduce throughput depending on heap size, collector, and environment.
- Dumps can contain sensitive data still residing in the heap.
- Only authorized personnel may read or copy the file.
- Do not send dumps via chat channels, tickets, or shared file repositories without a protection workflow.
- Define retention and deletion procedures after the investigation.

Do not schedule frequent heap dumps just for routine monitoring. Use metrics, JFR, and GC logs first; only create a heap dump when investigating object retention, memory leaks, or OutOfMemoryError with a secure storage plan in place.

## 8. Thread dumps and virtual thread diagnostics

Thread dumps help investigate deadlocks, lock contention, blocked threads, or stalled tasks. Their contents can expose thread names, stack traces, classes/methods, monitors, and awaited locks.

With Java 21, `jcmd` provides a thread dump command supporting both virtual threads:

~~~text
jcmd <pid> Thread.dump_to_file -format=json /secure/diagnostics/threads.json
~~~

You can use text format if appropriate:

~~~text
jcmd <pid> Thread.dump_to_file -format=text /secure/diagnostics/threads.txt
~~~

The JSON format is helpful for automated analysis tools. However, an application creating very many virtual threads can produce very large thread dumps. Dumping also requires CPU, memory, and I/O to collect and write data; do not trigger it continuously on a short monitoring loop.

Thread dumps generally do not contain the values of all local variables, but still require protection because stacks, thread names, and lock metadata can reveal usernames, tenants, endpoints, system structure, or internal info if the application embeds them in thread names.

## 9. GC logs and unified logging

Java 21 uses unified logging with the `-Xlog` option. Example enabling GC and safepoint logs with rotation:

~~~text
-Xlog:gc*,safepoint:file=/secure/logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

In this example:

- `gc*` collects the GC event group.
- `safepoint` records safepoint information.
- `time`, `uptime`, `level`, `tags` are decorators.
- `filecount=5` and `filesize=20M` limit the file count and size per file for rotation.

GC logs are generally less sensitive than heap dumps, yet can still reveal activity timing, heap size, workload, and runtime configuration. Store them in a directory with appropriate access permissions and control retention.

Do not enable all tags at trace level in production without evaluating data volume and overhead. Start with needed tags and expand when there is a specific investigation question.

## 10. JMX: protecting the management channel and MBeans

JMX provides visibility and management of the JVM through MBeans. Remote JMX can allow reading metrics, viewing runtime information, and executing certain management operations. Therefore, JMX endpoints must be treated as sensitive administrative interfaces.

When enabling remote JMX, configure authentication and TLS explicitly. Commonly used management agent properties include:

~~~text
-Dcom.sun.management.jmxremote.port=7091
-Dcom.sun.management.jmxremote.authenticate=true
-Dcom.sun.management.jmxremote.ssl=true
-Dcom.sun.management.jmxremote.password.file=/secure/jmx/jmxremote.password
-Dcom.sun.management.jmxremote.access.file=/secure/jmx/jmxremote.access
~~~

The values above are illustrative configuration examples. Refer to JDK 21 documentation and operational policies to configure RMI ports, certificates, password/access files, file permissions, and firewalls appropriate to your environment.

Protection principles:

- Do not expose JMX directly to the Internet.
- Restrict access using network policies, firewalls, or administrative tunnels.
- Enable authentication and TLS in supported configurations.
- Use least-privilege accounts; grant write/operation permissions only when genuinely required.
- Protect password files with strict filesystem permissions.
- Do not expose passwords, tokens, or private keys in MBean attributes.
- Audit access sessions and administrative operations.
- Prefer local management or secured management channels when remote access is unnecessary.

Custom MBeans must also have their returned data reviewed. Do not expose system properties containing secrets or sensitive objects merely for debugging convenience.

## 11. Reducing overhead via sampling, thresholds, and time limits

Overhead comes from multiple sources: event instrumentation, capturing stack traces, cross-thread synchronization, file writes, data serialization, and processing load from analysis tools.

Control measures:

1. Start with JFR `default` or low-cost metrics.
2. Enable only events needed for the investigation question.
3. Use thresholds to skip events that are too short or of low value.
4. Limit recording duration and file size.
5. Limit stack traces on high-frequency events.
6. Use sampling when the goal is identifying CPU or allocation trends.
7. Avoid taking heap dumps unless memory retention analysis is needed.
8. Measure throughput and latency before and after enabling the configuration.
9. Monitor log and recording disk usage to prevent filling storage.
10. Stop temporary recordings or events once the investigation concludes.

Do not equate "low overhead" with "zero impact." A configuration that performs well on staging can produce different load in production due to differences in thread count, event frequency, request rate, and heap size.

## 12. Protecting artifacts after collection

Even after reducing sensitive data at the source, diagnostic files must still be managed like a copy of production data.

| Control | How to apply |
|---|---|
| Access control | Dedicated directory, read permissions scoped to the approved investigation group |
| Encryption at rest | Encrypt volumes/object storage or artifacts per policy |
| Encryption in transit | Transfer over TLS channels or managed file transfer systems |
| Retention | Set short expiration periods suited to the investigation purpose |
| Integrity | Record checksums/metadata to detect artifact tampering |
| Audit | Log who created, downloaded, read, or deleted artifacts |
| Redaction | Filter data before sharing; do not alter the original file if investigation evidence must be preserved |
| Disposal | Delete according to storage lifecycle procedures and security policy |

Do not place heap dumps, JFR recordings, or thread dumps in web server directories that are publicly downloadable. Do not attach artifacts to tickets with an audience broader than the investigation team.

When sharing with another team or vendor is required, transfer only approved copies, restrict recipients, and use a secure exchange channel.

## 13. Production diagnostic workflow by invasiveness

Progress from less invasive measures to measures producing large artifacts:

1. **Metrics and health indicators:** inspect CPU, heap usage, GC pauses, thread counts, request latency, error rates, and queue depth.
2. **Normalized logs:** use correlation IDs to locate failing request groups without logging payloads.
3. **JFR default recording:** capture a bounded time window to examine GC, execution samples, locks, and related events.
4. **Thread dump:** use when you need to understand where threads are waiting or whether there is a deadlock; for virtual threads, choose the appropriate JDK 21 dump command.
5. **JFR profile or detailed events:** enable only when deeper insight into call paths, allocations, or lock contention is needed.
6. **Heap dump:** create only when analyzing memory leaks, object retention, or OutOfMemoryError after preparing disk space, access permissions, and retention.

Each collection should record the incident ID, JVM PID, JDK version, start/end timestamps, JFR configuration, and operator. Do not record secrets in investigation metadata.

## 14. Pre-collection checklist before enabling diagnostics

Before collecting data in production, confirm:

- What is the specific investigation question?
- What is the minimum event or artifact that answers that question?
- Do any fields contain PII, credentials, payloads, or internal information?
- Is JFR using `default` or `profile`; how long will the recording run?
- Are stack traces and custom event fields genuinely necessary?
- How large might the heap dump or thread dump be?
- Does the storage directory have sufficient capacity, access permissions, and appropriate encryption?
- Who is authorized to download and analyze the file?
- Have retention and deletion procedures been defined?
- Is there a way to turn off the recording or collection after the investigation?
- Has overhead been evaluated on a representative workload?

## 15. Common mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Logging entire requests/responses | Exposes PII, tokens, and business data | Log only allowlisted metadata |
| Passing secrets in system properties or command lines | Secrets may appear in process/runtime diagnostics | Use a secret manager or protected storage mechanism |
| Running JFR profile continuously without measuring | Increases event volume, file size, and overhead | Use default for long-term recordings; keep profile time-bounded |
| Recording raw URLs or exception messages in JFR | Recording contains sensitive data | Normalize fields and strip payloads |
| Taking heap dumps frequently | Pauses, heavy I/O, and multiple copies of sensitive data | Dump only with a specific investigation goal |
| Leaving remote JMX exposed without protection | Exposes runtime data or permits unauthorized operations | Authentication, TLS, firewall, and least privilege |
| Storing artifacts in broadly shared directories | Unauthorized users can read production data | Dedicated directory, audit, and retention |
| No log/JFR rotation | Disk exhaustion and service outage | Limit file size, age, and monitor storage |
| Enabling all events/stack traces | Overhead and data volume exceed needs | Select events according to the investigation hypothesis |

## Conclusion

Safe runtime observability in Java 21 requires balancing incident root-cause investigation against data protection and collection overhead. Reduce sensitive data at the source, use JFR default for long-term recordings and time-bounded profile recordings, create heap dumps only when needed, protect thread dumps/GC logs/JMX, and enforce access control, retention, and encryption.

JFR and JDK tools enable effective diagnostic collection, yet artifacts can still expose production data. A sound workflow always defines the goal, scope, duration, overhead, authorized users, and data disposal method before collection begins.

## References

- [Java SE 21 API — jdk.jfr](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/module-summary.html)
- [Java SE 21 — JFR Runtime Guide](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-runtime-guide.html)
- [Java SE 21 — jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [Java SE 21 — jfr tool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html)
- [Java SE 21 — Unified JVM Logging](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html)
- [Java SE 21 — Monitoring and Management Using JMX Technology](https://docs.oracle.com/en/java/javase/21/management/monitoring-and-management-using-jmx-technology.html)
- [Java SE 21 — Troubleshooting Guide](https://docs.oracle.com/en/java/javase/21/troubleshoot/)
- [JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349)
- [JEP 328 — Flight Recorder](https://openjdk.org/jeps/328)
