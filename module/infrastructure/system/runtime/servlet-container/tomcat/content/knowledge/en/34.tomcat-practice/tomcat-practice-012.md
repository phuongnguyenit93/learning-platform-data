# Collecting Access Logs, JMX Metrics, and Thread Dumps Under Load

When an application running on Apache Tomcat becomes unusually slow, experiences elevated 5xx errors, or stops responding, you need to capture evidence during the exact window of the incident. Three data sources complement one another:

- **Access logs** record completed requests, status codes, processing durations, and serving threads.
- **JMX** reports instantaneous gauges and cumulative counters for connectors, thread pools, the JVM, memory, garbage collectors, and sessions.
- **Thread dumps** capture stack traces, thread states, and lock ownership at the moment of sampling.

No single source suffices on its own. Access logs record requests only after completion; JMX mostly exposes aggregated counters; thread dumps are point-in-time snapshots. Plotting them along the same timeline lets you trace slow requests to the threads handling them and identify whether those threads are burning CPU, waiting on locks, waiting on a database, or blocked on external services.

## 1. Preparing Before Load Arrives

Before running load tests or investigating production issues, identify the exact Tomcat process, instance, connector, and log directories. One machine can run multiple Tomcat or Java JVMs; targeting the wrong PID yields irrelevant diagnostics.

Record the following details:

| Item | Purpose |
|---|---|
| Instance name, hostname, and PID | Identify the exact JVM to observe |
| Tomcat and Java versions | Match MBean names, attributes, and compatible tools |
| Serving connector and port | Correlate JMX metrics with access logs |
| Load start/end timestamps and timezone | Align all data sources on one timeline |
| Paths to access logs, Catalina logs, and GC logs | Gather all relevant log sources |
| Request ID or correlation ID | Trace requests across proxy, app, and logs |
| Thread, connection, and DB pool limits | Compare observed metrics against configured bounds |

Synchronize clocks across the Tomcat host, reverse proxy, database, and monitoring systems using NTP or equivalent. Clock skew causes events across logs to appear out of order. Always record timezones when capturing timestamps.

Ensure ample disk space for logs and thread dumps. Restrict read permissions because logs can contain IP addresses, internal URLs, usernames, or business metadata. Never log tokens, passwords, session cookies, or personal data in access logs merely for diagnostic convenience.

## 2. Enabling and Designing the Access Log

Tomcat provides **AccessLogValve** to write one record per request. Place the valve inside `<Host>` in `server.xml`. The example below captures client address, timestamp, thread name, method, path, protocol, status, response size, processing time, and request ID:

~~~xml
<Host name="localhost" appBase="webapps">
    <Valve className="org.apache.catalina.valves.AccessLogValve"
           directory="logs"
           prefix="localhost_access_log"
           suffix=".txt"
           pattern="%a %t %I &quot;%m %U %H&quot; %s %b %D %{X-Request-ID}i"
           rotatable="true"
           fileDateFormat=".yyyy-MM-dd"
           buffered="true" />
</Host>
~~~

This snippet illustrates adding the valve inside your existing Host; do not replace the rest of a running Host configuration. After editing, validate XML syntax and apply changes via your environment's deployment procedure. Valve changes generally require a restart or appropriate component reload; send a test request and verify the new log file afterward.

Pattern tokens:

| Token | Meaning |
|---|---|
| **%a** | Peer IP address seen by Tomcat |
| **%t** | Timestamp when the request was logged |
| **%I** | Name of the thread that processed the request |
| **%m** | HTTP method |
| **%U** | URL path without query string |
| **%H** | Protocol version |
| **%s** | HTTP status |
| **%b** | Response body byte count; `-` indicates no bytes per valve format |
| **%D** | Request processing time in microseconds |
| **%T** | Request processing time in seconds |
| **%{X-Request-ID}i** | Request ID received in the request header |

Prefer `%U` over `%r` when the full request line is unnecessary. Request lines include query strings, which may carry emails, identifiers, tokens, or sensitive parameters. For correlation IDs, have a trusted reverse proxy generate or normalize the header rather than blindly trusting arbitrary client headers.

When Tomcat sits behind a load balancer or reverse proxy, `%a` reflects the proxy address. You can configure `RemoteIpValve` so Tomcat extracts client addresses from forwarded headers, provided you trust only explicitly listed proxies. Never trust `X-Forwarded-For` from untrusted sources because clients can spoof addresses.

`AccessLogValve` writes entries after requests finish. A hung request may not appear in the access log yet even while tying up a pool thread. Never assume missing access log lines mean a request never arrived; check thread dumps and connector metrics over the same window.

Manage log file lifecycles. Enable daily rotation or OS log rotation, enforce retention periods, monitor disk space, and verify Tomcat process write permissions. Weigh I/O impact under load if disabling buffering or enabling synchronous writes. After configuring, check actual filenames, timezones, logged fields, and log rotation.

## 3. Observing Tomcat and the JVM via JMX

JMX exposes MBeans published by the JVM and Tomcat. Use JConsole or any compatible JMX monitoring tool. On the same host, local attachment is simplest: launch the tool under the same OS user as Tomcat and pick the target JVM from the local process list, avoiding exposing a network JMX port.

Common useful MBeans:

| MBean or Group | Attributes to Watch | Interpretation |
|---|---|---|
| **Catalina:type=ThreadPool,name="http-nio-8080"** | `currentThreadCount`, `currentThreadsBusy`, `maxThreads` | Allocated threads, busy threads, and connector thread cap |
| **Catalina:type=GlobalRequestProcessor,name="http-nio-8080"** | `requestCount`, `errorCount`, `processingTime`, `maxTime`, `bytesReceived`, `bytesSent` | Request volume, errors, cumulative processing time, peak time, and traffic |
| **java.lang:type=Memory** | `HeapMemoryUsage`, `NonHeapMemoryUsage` | Heap and non-heap memory utilization |
| **java.lang:type=GarbageCollector,\*** | Collection count and collection time | GC frequency and pause duration |
| **java.lang:type=Threading** | `ThreadCount`, `PeakThreadCount`, `DaemonThreadCount` | JVM thread counts and peak |
| Application Manager MBean | `activeSessions`, `sessionCounter`, `expiredSessions` where exposed | HTTP session activity |

Exact MBean names vary with Tomcat version, connector type, and connector naming. Browse the live MBean tree on your target instance rather than hardcoding names from examples. For NIO connectors, names usually include `http-nio` and the port number.

Distinguish **gauges** from **counters** when reading metrics:

- `currentThreadsBusy`, `currentThreadCount`, and heap usage are point-in-time values at sample time.
- `requestCount`, `errorCount`, `processingTime`, and GC counts are normally cumulative counters since JVM or component startup.

For cumulative counters, take at least two samples and compute deltas over the interval. For instance, if `requestCount` increases by 12,000 over 60 seconds, average throughput in that window is 200 requests/second. If `errorCount` increases by 240 in the same window, the error rate is roughly 2% over new requests, assuming consistent scope and no restarts. Never compare raw cumulative `processingTime` directly across instances with different uptimes.

Sampling JMX every 10–30 seconds works well for routine investigations depending on load and monitoring overhead. Overly aggressive polling rarely improves conclusions without a specific question and adds management overhead.

### Securing Remote JMX Connections

Enable remote JMX only when remote management access is genuinely required. JMX can permit state-altering operations, so treat it as a privileged administrative interface. Never expose JMX ports directly to the Internet or user networks.

Configure JVM properties via `CATALINA_OPTS` in `setenv.sh`. The example below pins the RMI port and demonstrates connecting via an SSH tunnel:

~~~sh
CATALINA_OPTS="$CATALINA_OPTS -Dcom.sun.management.jmxremote -Dcom.sun.management.jmxremote.port=9010 -Dcom.sun.management.jmxremote.rmi.port=9010 -Djava.rmi.server.hostname=127.0.0.1 -Dcom.sun.management.jmxremote.authenticate=true -Dcom.sun.management.jmxremote.ssl=true -Dcom.sun.management.jmxremote.password.file=/etc/tomcat/jmxremote.password -Dcom.sun.management.jmxremote.access.file=/etc/tomcat/jmxremote.access"
~~~

Loopback `hostname` fits SSH-tunneled clients connecting locally to the Tomcat host. For direct connections over a management network, set RMI hostname to an address reachable by clients and restrict access via firewalls. RMI returns an address and port during handshake, so mismatched hostname or port settings often break connections even when the primary port is reachable.

Example access file:

~~~text
monitorRole readonly
operatorRole readwrite
~~~

The password file must hold strong passwords for each account. Lock down permissions to the Tomcat user and authorized administrators (e.g., `chmod 600` on Linux). Never store real passwords in repositories, logs, shared docs, or visible command lines.

Create an SSH tunnel from the admin workstation:

~~~sh
ssh -L 9010:127.0.0.1:9010 ops@tomcat-host
~~~

Point JConsole to `localhost:9010` and authenticate with JMX credentials. Provision matching certificates and truststores when TLS is enabled; never disable authentication or TLS as a shortcut around connection errors. Where centralized monitoring exists, prefer approved agents and secret management channels.

## 4. Capturing Thread Dumps Under Load

A thread dump snapshots all JVM threads at a moment in time, including thread names, states, stack traces, and lock metadata when requested. It reveals threads executing code, waiting on monitors, waiting on I/O, or stuck in external calls.

Locate the exact Tomcat PID via OS process tools or JVM listings. Run `jcmd` from the matching JDK under the same OS account as Tomcat:

~~~sh
PID=12345
for i in 1 2 3; do
  date -Is
  jcmd "$PID" Thread.print -l > "/var/tmp/tomcat-thread-$i.txt"
  sleep 10
done
~~~

Replace `12345` with the real PID. This creates three snapshots spaced 10 seconds apart. Use `jstack -l <PID>` if `jcmd` is unavailable:

~~~sh
jstack -l 12345 > /var/tmp/tomcat-thread-01.txt
~~~

On Linux, sending `QUIT` (`kill -3`) to the JVM PID also prints a thread dump to standard output, typically captured in `catalina.out` or the system journal depending on how the service runs:

~~~sh
kill -3 12345
~~~

This signal requests a dump rather than killing the process. Even so, verify where stdout goes and check disk space first because dumps can be large. Never run `kill -9` when trying to capture thread dumps; it terminates the process immediately without producing useful diagnostics.

Taking a series of dumps while load persists is far more informative than a single snapshot. One thread in `WAITING` state may simply be idle. When the same group of threads holds identical stack traces across three snapshots while backlogs and latency climb, a bottleneck is far more likely. Record external timestamps for each dump to align with access logs and JMX.

Container note: host PIDs may differ from container-namespace PIDs. Run `jcmd` inside the target container or namespace with matching permissions and JDK tools. If a production container ships only a minimal JRE, use approved diagnostic tooling or sidecars per operational policy.

## 5. Reading Thread Dumps and Locating Bottlenecks

Never judge a thread solely by its state name. Examine the state alongside its stack trace, locks held or awaited, and progression across consecutive snapshots.

| State | Typical Meaning | How to Verify |
|---|---|---|
| **RUNNABLE** | Executing or inside a native/I/O call | Cross-check process CPU, stack trace, and follow-up snapshots |
| **BLOCKED** | Waiting to acquire an intrinsic monitor held by another thread | Look for `waiting to lock` lines and locate the monitor holder |
| **WAITING** | Waiting indefinitely for a condition or task | Distinguish idle pool workers from threads waiting on an unresponsive component |
| **TIMED_WAITING** | Waiting with a timeout (e.g., sleep, wait timeout, or timed queue poll) | Inspect stack trace and check for recurring abnormal waits |

Common diagnostic stack patterns:

- Many Tomcat threads named like `http-nio-8080-exec-*` paused inside JDBC calls or `DataSource.getConnection`: inspect the database pool, active connection counts, borrow wait times, and database health.
- Many threads paused inside socket reads or HTTP clients: check target services, timeouts, DNS, network links, and pending connection counts.
- Many `BLOCKED` threads awaiting the same monitor: find the thread holding the lock and examine code holding it too long. Check JVM deadlock sections if cycles appear.
- Many `RUNNABLE` threads repeating identical compute stack traces: check process CPU and profile in an appropriate environment to locate hot loops or expensive methods.
- Thread pool near `maxThreads` while requests pile up and latency rises: inspect busy worker threads in dumps to see why they are not finishing requests.

`RUNNABLE` does not guarantee active CPU consumption; native or socket I/O calls can display `RUNNABLE`. Conversely, `WAITING` is not automatically an error. Evaluate trends across multiple snapshots alongside CPU, request rate, thread pool, and latency data.

Thread dumps rarely contain application request IDs. Logging the thread name in access logs via `%I` connects completed requests to thread names seen in dumps. For hung requests not yet written to access logs, combine thread names, stack traces, timestamps, and application logs to narrow down the activity. Never conclude a thread is handling one specific URL solely from its thread name.

## 6. Correlating the Three Data Sources

Pick a clear observation window—for example, 2 minutes before load ramps, the peak window, and 2 minutes after load drops. Build a timeline table:

| Phase | Access Log | JMX | Thread Dump |
|---|---|---|---|
| Before load | Normal statuses and response times | Baseline busy threads, request rate, and heap | Optional baseline snapshot |
| Rising load | Request rate, status codes, and durations shift | `currentThreadsBusy`, counters, errors, and GC change | Capture 3 snapshots ~10 seconds apart |
| Falling load | Late-finishing requests may appear | Check whether busy threads and queues drop | Capture extra dumps if symptoms persist |

Illustrative scenarios:

**Thread pool exhaustion:** access logs show surging processing times; JMX shows `currentThreadsBusy` pinned near `maxThreads`; thread dumps show most workers waiting on the same database pool or HTTP dependency. Investigate waits in that pool or service, timeouts, and connection limits. Raising `maxThreads` blindly often pushes pressure onto the database or downstream service.

**Application CPU saturation:** JVM CPU climbs high while many `RUNNABLE` threads show matching stack traces in a compute path; access logs show elevated latency on specific endpoints. Isolate those endpoints and flows, then profile in an appropriate environment to find hot methods. Thread dumps point toward the region without replacing a profiler.

**Database waiting:** busy threads rise while stack traces stall acquiring connections or running queries; active DB connections hit caps. Correlate pool wait times, slow queries, database locks, and DB load. Enlarging the app pool alone may send even more concurrent queries into an overloaded database.

**GC interference:** JMX shows rising GC time or heap hovering near capacity; access logs show periodic latency spikes across endpoints at the exact same timestamps. Inspect GC logs to separate long pauses, allocation pressure, and memory leaks. A thread dump alone cannot establish GC as the root cause.

When analyzing access logs, group by endpoint, status code, and latency buckets. Avoid relying solely on averages: a handful of very slow requests hide behind fast ones. Where log pipelines support it, compute p50, p95, and p99 per endpoint and window. For JMX counters, compute rates over matching windows; for thread dumps, compare stack progression across snapshots.

## 7. Controlled Lab Procedure

Practice on a test Tomcat instance running non-production data:

1. Enable `AccessLogValve` with `%I`, `%D`, and `%U`; send a test request and confirm the log line appears.
2. Attach local JConsole and locate `ThreadPool` and `GlobalRequestProcessor` MBeans for the serving connector. Record `currentThreadsBusy`, `maxThreads`, `requestCount`, and `errorCount`.
3. Use a test load generator at low concurrency first, ramping cautiously within safe limits. Record exact start and end timestamps.
4. During steady load, sample JMX periodically and capture three thread dumps spaced 10 seconds apart. Avoid capturing dumps continuously for long durations.
5. Inspect access logs once requests finish, filter high-duration entries, and match thread names and request IDs if present.
6. Look for repeating stack traces across threads, checking lock ownership, DB pools, and network calls. Document hypotheses along with supporting or refuting evidence.
7. Stop load, verify the thread pool returns to baseline, store logs and dumps in access-controlled locations, and purge test data per retention rules.

Never run ad-hoc load tests against production without an approved plan, load caps, maintenance window, and designated owner. In production incidents, prioritize passive telemetry collection; run load-reproduction tests in staging with matching configurations.

## 8. Common Mistakes

- **Reading only one thread dump:** a single snapshot cannot show how long threads were stuck. Take a timestamped series to observe persistent patterns.
- **Treating cumulative counters as instantaneous rates:** JMX counters normally accumulate from startup. Compute time-windowed deltas and account for JVM restarts.
- **Exposing unauthenticated JMX:** management ports expose sensitive state and operations. Enforce authentication, TLS, firewalls, and SSH tunnels or dedicated management networks.
- **Logging full query strings and sensitive headers:** access logs can inadvertently store tokens or personal data. Log only fields genuinely needed for diagnostics.
- **Raising `maxThreads` before finding root cause:** extra threads can amplify concurrent load on databases or external services and worsen bottlenecks.
- **Looking in access logs for hung requests:** the valve logs upon request completion. Use JMX and thread dumps to see active hangs.
- **Ignoring timezone and request ID alignment:** logs across hosts will not line up. Synchronize clocks and standardize correlation IDs upfront.
- **Letting logs fill disks:** configure rotation, retention, disk alerts, and write permissions before enabling detailed logs.

## 9. Incident Collection Checklist

Before concluding an investigation, verify you have gathered:

- Access logs covering the exact time window with status codes, durations, and thread names.
- Request IDs recorded if correlation instrumentation exists.
- JMX samples including at least two points for counter deltas and gauges during peak load.
- Three or more timestamped thread dumps taken during the incident window.
- Recorded PID, Java/Tomcat versions, connector names, timezones, and configured limits.
- Diagnostic files stored securely with restricted permissions, zero leaked secrets, and clear retention limits.
- Findings clearly stating collected evidence, open hypotheses, and next verification steps.

When reporting incidents, anchor descriptions with concrete timelines and numbers: which endpoints slowed down, which statuses spiked, how close the thread pool sat to capacity, how counters shifted, and which stack traces repeated. A strong analysis connects observations with evidence while separating verified facts from hypotheses needing further checks.
