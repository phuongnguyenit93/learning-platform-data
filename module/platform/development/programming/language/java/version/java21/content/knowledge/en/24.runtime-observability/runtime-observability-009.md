# Analyzing JFR with Tools Compatible with JDK 21

Java Flight Recorder (JFR) is an event recording and profiling system built into the JDK. For applications running on JDK 21, you can capture recordings directly from the JVM using jcmd or startup options, then analyze the .jfr file with JDK Mission Control (JMC) or the jfr command-line tool bundled with the JDK.

An effective workflow does not start by enabling every event. Identify the problem to investigate, choose an appropriate recording template, record a window with representative load, and then use JMC or jfr to look for indicators related to CPU, allocation, garbage collection, lock contention, threads, and I/O.

## 1. JFR, JMC, and jfr are three different components

These tools serve complementary roles:

| Component | Role | Where is it? |
|---|---|---|
| Java Flight Recorder (JFR) | Collects timestamped events from the JVM and application | Built into JDK 21 |
| jcmd | Sends diagnostic commands to a running JVM, including recording control | <JAVA_HOME>/bin |
| jfr | Summarizes, filters, prints, and manipulates .jfr files | <JAVA_HOME>/bin |
| JDK Mission Control (JMC) | Graphical interface to view charts, events, stack traces, and analysis results | Installed separately, not in a standard JDK |

JFR records data as events. Some events represent durations, such as waiting on a monitor or reading a socket; some record a single instant, such as a thrown exception; and some are sampled periodically, such as CPU information or thread stacks.

A .jfr file contains binary data. JMC presents the data using tables and charts; jfr lets you perform quick inspections from a terminal or export structured data for further processing.

## 2. Choosing tools compatible with JDK 21

To avoid version mismatches between tools and the JVM, first identify the JDK running the application:

~~~shell
java --version
jcmd -l
jfr --version
~~~

jcmd -l lists JVM processes discoverable by the tool. After identifying the application PID, you can query the JVM directly:

~~~shell
jcmd <pid> VM.version
jcmd <pid> VM.command_line
~~~

jcmd must run on the same machine as the JVM and under a user with permissions matching the user that launched the process. In container environments, the PID seen from the host may not be the PID seen by tools inside the container.

For a JDK 21 analysis workflow:

- Use jcmd and jfr from JDK 21 so the command set and interpretations match the target runtime's documentation.
- Use a JMC version that supports reading JFR recordings from JDK 21. JMC is a separate application; the JMC version used to open files does not need to be installed in the same JDK directory running the application.
- If opening a recording in an older JMC or a tool that does not understand the runtime's event metadata, some events or fields may not display properly. In that case, update JMC and verify the raw data using jfr from JDK 21.
- Do not infer the application's JDK version solely from the JMC version or the first jfr version found on PATH.

JDK 21 already integrates JFR; there is no need to enable legacy commercial flags or install a separate profiling agent just to start a standard recording.

## 3. Choosing a recording template: default or profile?

JDK 21 provides two prebuilt JFR configurations in <JAVA_HOME>/lib/jfr:

| Template | Purpose | When to use |
|---|---|---|
| default.jfc | Collects a useful set of events with low overhead | Continuous recording or long-term monitoring |
| profile.jfc | Collects more profiling data, usually with higher overhead | Targeted investigation over a short period |

default.jfc is suitable when you need to maintain a data window to review after an incident. profile.jfc is suitable when you already know the time range or workload to analyze and need more detail on methods, allocations, or threads.

Do not enable every event at high detail for extended periods. Event volume, stack traces, and event thresholds affect recording size and collection overhead. Start with an appropriate template, then enable additional events only when required by the investigation question.

## 4. Creating a recording at application startup

You can enable recording in the Java launch command using the -XX:StartFlightRecording option:

~~~shell
java -XX:StartFlightRecording=filename=app-profile.jfr,settings=profile,duration=5m -jar app.jar
~~~

Meaning:

- filename=app-profile.jfr: path to the recording file written when the recording ends.
- settings=profile: uses the JDK's profiling configuration.
- duration=5m: automatically stops the recording after five minutes.

For continuous monitoring, you can use default and limit storage/retention time:

~~~shell
java -XX:StartFlightRecording=filename=app-continuous.jfr,settings=default,maxage=6h,maxsize=512m,dumponexit=true -jar app.jar
~~~

maxage and maxsize limit the data kept on disk for disk-based recordings. dumponexit=true requests writing the recording when the JVM shuts down. The values in the example are illustrative; set limits suitable for your storage capacity and operational policies.

## 5. Starting a recording on a running JVM with jcmd

When the application cannot be restarted to add a JVM option, you can instruct the running JVM to start a recording:

~~~shell
jcmd <pid> JFR.start name=incident settings=profile duration=5m filename=incident.jfr
~~~

This command creates a recording named incident, uses profile, runs for five minutes, and writes to incident.jfr. JDK 21 also allows using settings=default for less detailed or long-term recordings.

Check running recordings:

~~~shell
jcmd <pid> JFR.check
jcmd <pid> JFR.check name=incident verbose=true
~~~

A continuous recording can be dumped to a file while continuing to run:

~~~shell
jcmd <pid> JFR.dump name=continuous filename=incident-window.jfr begin=-30m
~~~

begin=-30m selects data from the last 30 minutes. JFR.dump does not stop the recording; it only writes a dump of the selected data range.

When you want to stop the recording and write the file:

~~~shell
jcmd <pid> JFR.stop name=incident filename=incident-final.jfr
~~~

If you call JFR.stop without providing filename, recording data may be discarded rather than saved to a file. Specify a file path when you need to preserve the output.

## 6. Inspecting the file with jfr before opening JMC

Once you have a recording file, quickly inspect the file and event statistics:

~~~shell
jfr summary incident.jfr
~~~

Summary shows recording duration, event counts, and data size per event. This is a useful step to confirm the file contains data, see which events the template recorded, and recognize whether the recording has too little data for the investigation question.

List views and events present in the file:

~~~shell
jfr view all-views incident.jfr
jfr view all-events incident.jfr
jfr view types incident.jfr
~~~

jfr view can display data aggregated by view or by event type. The list of views and events depends on the data in the recording and the JDK version that recorded it.

Print a specific group of events:

~~~shell
jfr print --events jdk.GCPhasePause,jdk.JavaMonitorEnter,jdk.SocketRead incident.jfr
~~~

Or filter by category:

~~~shell
jfr print --categories GC incident.jfr
~~~

You can export JSON for further processing:

~~~shell
jfr print --json --events jdk.JavaMonitorEnter incident.jfr
~~~

jfr print defaults to human-readable output; --events filters by event name, --categories filters by category, and --stack-depth adjusts stack trace depth. Without filtering, the tool can print very large amounts of data.

## 7. Analyzing files in JDK Mission Control

JMC is suited when you need to examine time relationships and navigate across multiple event groups. You can open a .jfr file by launching JMC and selecting the recording file, or by opening the file directly from the operating system.

A common analysis workflow:

1. Open the recording and inspect the Automated Analysis Results page for initial warnings or suggestions.
2. Select the problematic time range using the time range navigator. Compare the high-latency period with a normal period.
3. Open relevant pages such as Code, Memory, Garbage Collections, Threads, Locks, and I/O.
4. From overview charts, drill down into specific events or stack traces to find the relevant method, thread, class, or resource.
5. Correlate event timestamps with external metrics such as request latency, throughput, CPU, connection counts, and application logs.

Automated Analysis Results is a starting point for spotting signals, not a final conclusion. A warning must be verified in the underlying events and stack traces, then confirmed against the appropriate workload or metrics.

## 8. Analyzing CPU and method execution

When CPU is high or throughput is low despite little I/O wait time, start from the Code page and execution samples:

- Look at which methods appear frequently in samples.
- Inspect stack traces to find call paths leading to hot methods.
- Distinguish CPU execution time from time threads spend waiting on locks, sockets, files, or parks.
- Compare by thread to find workers or request paths consuming abnormal CPU.

Execution samples are point-in-time samples, not an exact count of every method invocation. A method appearing frequently in samples is a signal worth investigating; verify with another profile or benchmark before optimizing.

If a thread has long intervals with no wait events and process CPU is high, that time may be spent executing code or in CPU-bound work. If process CPU is low yet requests are slow, check for thread stalling, I/O, locks, and downstream dependencies.

## 9. Analyzing allocation and garbage collection

When memory pressure or GC is suspected, open the Memory and Garbage Collections pages:

- Examine allocations by class, thread, and stack trace to find where many objects are created.
- Distinguish high allocation rate from high live set; creating many temporary objects is not the same as retaining many objects long-term.
- Check collection frequency, pause duration, and total time the application was paused.
- Check whether allocation spikes coincide with latency increases.
- If object retention is suspected, investigate reference paths and live set rather than just increasing heap size.

Some useful JFR events in JDK 21:

| Event | Used to inspect |
|---|---|
| jdk.GCPhasePause | GC pause phases |
| jdk.ObjectAllocationInNewTLAB | Allocations inside TLAB |
| jdk.ObjectAllocationOutsideTLAB | Allocations outside TLAB |
| jdk.ThreadAllocationStatistics | Allocation statistics by thread |

When measuring latency, do not enable Heap Statistics casually. This feature can trigger old/full GCs at the start and end of a recording, altering the pause behavior you are trying to measure. Enable it only when the investigation genuinely requires heap statistics or live set data and that cost is acceptable.

## 10. Analyzing locks, threads, and I/O

JFR can record events describing time threads spend blocked or waiting:

| Event | Question to answer |
|---|---|
| jdk.JavaMonitorEnter | How long did a thread wait to acquire an intrinsic monitor? |
| jdk.JavaMonitorWait | How long did a thread wait on a monitor? |
| jdk.ThreadPark | During what time and at what stack trace was a thread parked? |
| jdk.ThreadSleep | During what interval was a thread sleeping? |
| jdk.SocketRead / jdk.SocketWrite | How long did a thread wait reading/writing a socket? |
| jdk.FileRead / jdk.FileWrite | How much time did file operations take? |

If JavaMonitorEnter shows large durations on critical processing paths, check the lock instance and stack traces of waiting threads. If SocketRead or SocketWrite consumes significant time, identify the host, port, data volume, and remote dependency involved. If many threads are parked, determine whether they are waiting on a queue, semaphore, future, or another synchronization mechanism.

JFR only records events meeting configuration conditions and duration thresholds. Under typical configurations, many short events may not be recorded. Thus, not seeing an event does not prove the operation never occurred. If you need to capture shorter waits, adjust the threshold in the recording template and evaluate overhead before wide deployment.

## 11. Question-driven analysis workflow

Instead of browsing an entire recording aimlessly, start with a hypothesis:

| Symptom | Where to look first | Signals to find |
|---|---|---|
| High CPU, dropping throughput | Code, Threads | Execution samples concentrated in certain methods or threads |
| Rising latency, low CPU | Threads, I/O, Locks | Threads waiting on sockets, files, monitors, parks, or downstream |
| GC pauses or allocation pressure | Memory, Garbage Collections | Long pauses, rising total pause time, large allocation sites |
| Many blocked threads | Threads, Locks | Monitor contention, stack traces, and lock instances |
| Slow socket calls | I/O | Socket read/write duration, host/port, and data volume |
| Memory growing over time | Memory | Live set, growing classes, and reference retention paths |

Iterative workflow:

1. Record the symptom start time and affected metrics.
2. Create a recording covering before, during, and after the symptom.
3. Use Automated Analysis to locate areas of interest.
4. Narrow down events, threads, and stack traces within that exact time range.
5. Form a root-cause hypothesis and verify with metrics or a second recording.
6. After changing code/configuration, capture a new recording under an equivalent workload to compare.

Do not conclude an event with a high duration is the root cause without determining how it affects critical requests or threads.

## 12. Creating custom recording settings when detailed events are needed

If the default or profile template does not enable a needed event, you can create a custom .jfc file. Do not directly modify the default configuration files in the JDK; create a new file based on an existing configuration:

~~~shell
jfr configure --input /path/to/jdk/lib/jfr/profile.jfc --output app-diagnostics.jfc
~~~

Replace the example path with the profile.jfc file in the lib/jfr directory of the JDK 21 in use.

You can check syntax and event settings:

~~~shell
jfr help configure
jfr metadata --events jdk.JavaMonitorEnter incident.jfr
~~~

Once you have the configuration file, use it when starting a recording:

~~~shell
jcmd <pid> JFR.start name=locks settings=./app-diagnostics.jfc duration=3m filename=locks.jfr
~~~

Event settings can configure enabled/disabled, threshold, and stack trace depending on event type. Enable only the events serving the investigation question. Recording more events and more detailed stack traces can make the recording larger and increase overhead.

## 13. Protecting and sharing recording files

Recordings can contain thread names, class names, stack traces, environment information, URIs, or application data depending on enabled events. Treat .jfr files as internal diagnostic data:

- Store files in a location with appropriate access permissions.
- Do not send recordings externally without checking for sensitive data.
- Collect only needed events and limit recording duration/size.
- If you need to remove events or threads before sharing, you can create a filtered copy with jfr scrub:

~~~shell
jfr scrub --exclude-threads "worker-secret-*" incident.jfr incident-scrubbed.jfr
~~~

jfr scrub filters events by event name, category, or thread. It is not a tool guaranteed to anonymize every sensitive string; open and inspect the output file before sharing.

## 14. Common issues

| Issue | Common cause | Resolution |
|---|---|---|
| jcmd does not see the process | Different user, PID in another container, or JVM on another machine | Run as the appropriate user, identify the PID in the right environment |
| Needed events are missing | Template does not enable the event or threshold is too high | Check jfr summary, jfr metadata, and recording configuration |
| .jfr file is too large | Recording too long or profile enables many events | Use duration, maxage/maxsize, and an appropriate template |
| JMC does not display events as expected | Older JMC or incompatible metadata/event schema | Use a JMC version supporting JDK 21; cross-check with jfr from the same JDK |
| Results do not reproduce the issue | Recording does not cover the right moment or workload differs | Record during a representative workload and time range |
| Analyzing latency but pauses look abnormal | Heap Statistics triggered old GCs | Disable Heap Statistics if not investigating live set |
| Cannot share recording file | File contains internal information | Use jfr scrub, verify the file, and follow data policies |

## 15. JFR analysis checklist on JDK 21

- [ ] Identify the target JVM version and use jcmd/jfr from JDK 21.
- [ ] Use a JMC release that supports JDK 21 recordings if a graphical interface is needed.
- [ ] Choose default.jfc for long-term monitoring or profile.jfc for short-term profiling.
- [ ] Record across the exact time and workload exhibiting the issue.
- [ ] Inspect the file with jfr summary before deep analysis.
- [ ] Use jfr view, jfr print, and event filters to narrow down data.
- [ ] In JMC, start from Automated Analysis Results and drill into Code, Memory, GC, Threads, Locks, and I/O.
- [ ] Distinguish CPU execution from time waiting on I/O, locks, or parks.
- [ ] Do not enable Heap Statistics when measuring latency unless investigating live set.
- [ ] Adjust event thresholds when shorter operations need to be captured and evaluate overhead.
- [ ] Protect .jfr files and inspect scrubbed copies before sharing.
- [ ] Compare before/after recordings under equivalent workloads.

JFR provides evidence of what the JVM and application did over a period of time. jcmd helps collect data from a running process, jfr helps filter and inspect recordings, and JMC helps visualize relationships among events, threads, code, memory, and I/O. Using the right tool versions, the right template, and a clear investigation question makes runtime analysis on JDK 21 repeatable and enables data-driven decisions.

## References

- [Oracle Java SE 21 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html)
- [Oracle Java SE 21 — The jcmd Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [Oracle Java SE 21 — The jfr Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html)
- [Oracle Java SE 21 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/21/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [Oracle Java SE 21 — Flight Recorder Configurations](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-configurations.html)
- [Oracle JDK Mission Control 9 — User Guide](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/jdk-mission-control.html)
