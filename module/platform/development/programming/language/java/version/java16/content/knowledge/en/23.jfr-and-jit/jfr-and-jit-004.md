# Dumping, Stopping, and Inspecting Recording Contents with JFR Tools

Once JFR has recorded data, you need to write the recording to a file, identify the time window to analyze, and inspect the file before opening it in an analysis tool. The two commands **JFR.dump** and **JFR.stop** serve different purposes: dump creates a recording file from existing data while keeping the recording running; stop ends the recording and requires an output file if you want to keep the data.

Once you have the **.jfr** file, you can use **jfr summary**, **jfr metadata**, **jfr print**, or JDK Mission Control (JMC) to inspect events and analyze JVM activity. This lesson focuses on the lifecycle of dumping, saving files, and verifying contents, based on tools still supported in modern Java.

## 1. Distinguishing Dump and Stop

A running recording can be handled in two ways:

- **JFR.dump:** copies collected data to a file at the time the command is invoked. The recording keeps running.
- **JFR.stop:** ends the recording. If you need to preserve the data, you must specify **filename** so the JVM writes the contents to a file.

For example, suppose an application is running a recording named **ApiIncident**:

~~~bash
jcmd 12345 JFR.dump name=ApiIncident filename=recordings/api-incident-snapshot.jfr
~~~

After this command, the snapshot file contains the selected data up to the moment of the dump; the **ApiIncident** recording remains active. You can continue observing the application and dump another snapshot later.

When enough data has been collected:

~~~bash
jcmd 12345 JFR.stop name=ApiIncident filename=recordings/api-incident-final.jfr
~~~

This command stops the recording and writes the remaining data to the final file. The snapshot and final files may contain overlapping time ranges, so check internal timestamps when aggregating results.

| Command | Purpose | Recording after command |
| --- | --- | --- |
| **JFR.dump** | Save a recording file from existing data | Continues running |
| **JFR.stop** | End the recording and save data if filename is provided | Stopped |
| **JFR.check** | View recording status | Continues running |

This is an important distinction when investigating an ongoing incident: dump to capture immediate evidence without interrupting the recording; stop when no further collection is needed.

## 2. Dumping All Data or Only a Time Window

By default, **JFR.dump** writes the selected recording's data to a file. You can specify **begin** and **end** to restrict the time range.

For example, dump data from 15 minutes ago until now:

~~~bash
jcmd 12345 JFR.dump name=ApiIncident begin=-15m filename=recordings/api-incident-last-15m.jfr
~~~

You can select a specific range using timestamps:

~~~bash
jcmd 12345 JFR.dump name=ApiIncident begin=2026-11-27T09:00:00 end=2026-11-27T09:10:00 filename=recordings/api-incident-window.jfr
~~~

The **begin** and **end** values are parsed in formats accepted by **LocalTime.parse()**, **LocalDateTime.parse()**, or **Instant.parse()**. Relative durations such as **-30s**, **-15m**, or **-12h** can also be used. Timestamps must correspond to event times in the recording.

Several useful options:

| Option | Meaning |
| --- | --- |
| **name** | Selects the recording to dump; if omitted, data from all running recordings may be dumped |
| **filename** | Output file; if omitted, JFR generates a filename based on PID and current date |
| **begin** | Start time of the data range to dump |
| **end** | End time of the data range to dump |
| **maxage** | Limits the duration of data written to the file |
| **maxsize** | Limits the size of data written to the file |
| **path-to-gc-root** | Collects paths to GC roots at dump time |

To avoid dumping the wrong recording or having trouble finding the file, explicitly specify both **name** and **filename** in operational commands.

### Note on path-to-gc-root

**path-to-gc-root=true** instructs JFR to collect reference paths from objects to GC roots. This information is useful when investigating retained objects and suspected memory leaks. However, collecting it can pause the application briefly and take extra time.

Enable this option only when you have a specific hypothesis about a memory leak. For ordinary CPU, latency, or allocation investigations, collecting GC root paths is unnecessary.

## 3. Stopping a Recording and Avoiding Data Loss

The **JFR.stop** command accepts the **filename** option:

~~~bash
jcmd 12345 JFR.stop name=ApiIncident filename=recordings/api-incident-final.jfr
~~~

If **filename** is not passed, the recording data is discarded rather than written to a file. This is a common operational mistake when trying to stop a recording after inspecting it with **JFR.check**.

The following example stops the recording without keeping its data:

~~~bash
jcmd 12345 JFR.stop name=ApiIncident
~~~

Use this only when intentionally discarding the recording. If analysis is needed, always specify an output file.

Rules for safe saving:

1. Specify a clear file path and ensure the target directory already exists.
2. Use a consistent recording name across **JFR.start**, **JFR.dump**, **JFR.check**, and **JFR.stop**.
3. If dumping a snapshot, use a different filename than the final file to avoid overwriting earlier evidence.
4. Check available disk space before writing large recordings.
5. Verify the file after dumping or stopping using the **jfr** tool.

If the recording was started with **duration**, the JVM automatically ends it when the time expires and saves it using the **filename** configured at startup. If using a continuous recording, you can dump snapshots during investigation and intentionally stop it when finished.

## 4. Checking Status and Confirming File Creation

Before dumping or stopping, check running recordings:

~~~bash
jcmd 12345 JFR.check
~~~

You can filter by name:

~~~bash
jcmd 12345 JFR.check name=ApiIncident
~~~

If you need to inspect the recording's event settings:

~~~bash
jcmd 12345 JFR.check name=ApiIncident verbose=true
~~~

After running **JFR.dump** or **JFR.stop**, verify the file exists and has a size greater than 0. For example on Linux:

~~~bash
ls -lh recordings/api-incident-final.jfr
~~~

On PowerShell:

~~~powershell
Get-Item .\recordings\api-incident-final.jfr | Select-Object Name, Length, LastWriteTime
~~~

Confirming the file exists and is non-empty is only a preliminary check. A JFR file must be readable and contain events relevant to the investigation goal. Use the **jfr** tool to inspect its contents in the next steps.

## 5. Viewing an Overview with jfr summary

**.jfr** files are stored in a binary format. The **jfr summary** command provides overview statistics:

~~~bash
jfr summary recordings/api-incident-final.jfr
~~~

The output typically reports:

- JFR version and recording time.
- Start time, duration, and file size.
- Event counts by type.
- Which events have data in the recording.

This is the first command you should run after creating a file. If the event count is zero or the duration does not match the investigation window, recheck recording settings, start time, **begin/end** range, and filename.

Not every event appears in every recording. If an event is absent from the summary, it may not have been enabled in the configuration, may not have occurred during the recording window, or may have had no matching data.

## 6. Inspecting Events and Fields with jfr metadata

**jfr metadata** displays metadata about the events in a file: event names, categories, and field structures.

~~~bash
jfr metadata recordings/api-incident-final.jfr
~~~

In JDK 16, **jfr metadata** takes a recording file and prints the metadata of events in that file. Some newer JDKs add options to filter metadata by event or category; check **jfr help metadata** on your exact JDK if you want to use those filters.

Metadata helps answer:

- What is the exact name of an event?
- Which category does the event belong to?
- What fields does the event have?
- How are field names and data types recorded?

Distinguish metadata from actual event data. **jfr metadata** describes event structure; to see recorded values, use **jfr print**.

If a file was created by a different JDK than the one used for analysis, pass the recording file to **jfr metadata** to inspect the metadata embedded in that specific recording. This is helpful when custom events or schemas change between versions.

## 7. Filtering Contents with jfr print

**jfr print** displays events in a recording in human-readable text form:

~~~bash
jfr print recordings/api-incident-final.jfr
~~~

A production recording can contain a very large number of events. Do not print the entire file from the start; filter by the events or categories under investigation.

### Filtering by event name

For example, view only garbage collection and allocation events:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.ObjectAllocationSample recordings/api-incident-final.jfr
~~~

Some commonly examined events:

| Event | Data to inspect |
| --- | --- |
| **jdk.GarbageCollection** | GC occurrences and durations |
| **jdk.ObjectAllocationSample** | Object allocation samples and stack traces |
| **jdk.ExecutionSample** | Stack samples of executing threads |
| **jdk.JavaMonitorEnter** | Threads waiting to acquire a monitor |
| **jdk.ThreadPark** | Threads parked or waiting on synchronization |
| **jdk.SocketRead**, **jdk.SocketWrite** | Socket read and write activity |

Event names and data availability depend on the JFC configuration. You can see which event names exist in the recording using **jfr summary** or **jfr metadata**.

### Filtering by category

You can filter events by category:

~~~bash
jfr print --categories GC recordings/api-incident-final.jfr
~~~

Categories allow viewing a group of events sharing a purpose, such as GC, Compiler, Java Application, or Thread.

If both **--categories** and **--events** are passed simultaneously, the result is the union of the two filters: events matching the category or matching the event name will be printed. It is not the intersection of the two conditions.

### Increasing stack trace depth

By default, **jfr print** displays up to five stack trace frames. When you need to trace further up to callers, you can increase **--stack-depth**:

~~~bash
jfr print --events jdk.ExecutionSample --stack-depth 20 recordings/api-incident-final.jfr
~~~

Increasing depth makes the output longer. Choose a level just sufficient to identify the relevant call sites and call paths.

### Exporting JSON or XML

If you want to process data with scripts or other tools, you can export it as JSON:

~~~bash
jfr print --json --events jdk.GarbageCollection recordings/api-incident-final.jfr
~~~

Or XML:

~~~bash
jfr print --xml --events jdk.GarbageCollection recordings/api-incident-final.jfr
~~~

JSON/XML output is useful for automated integration, though usually less convenient than text mode or JMC for manual reading. Export only necessary events to avoid overly large output.

## 8. Analyzing a Recording with JDK Mission Control

JDK Mission Control (JMC) is a graphical tool for analyzing recordings. JMC is distributed separately and is not always included in a standard JDK installation.

Open a **.jfr** file in JMC by choosing **File > Open File** or opening the file from your file manager. Once the recording is loaded, JMC provides automated analysis pages and topic-based data views.

Commonly used sections:

| Section | Analysis content |
| --- | --- |
| **Automated Analysis** | Rules and performance indicators needing attention |
| **Overview** | General information, timing, and main activity |
| **Code** | CPU samples, hot methods, and stack traces |
| **Memory** | Heap, GC, allocations, and objects |
| **Threads** | CPU by thread, thread states, contention, and latency |
| **Locks** | Monitor contention and lock wait times |
| **I/O** | File, socket, and I/O activity |
| **Events** | Event list, filters, and per-event details |

You can select a time range on the timeline to focus analysis on the period when the incident occurred. For example, if latency spiked from 10:05 to 10:07, isolate that window and correlate CPU, GC, thread contention, and I/O.

JMC supports viewing stack traces and drilling down from summary tables to individual events. This is an effective way to connect performance symptoms to specific methods or threads.

## 9. Workflow for Verifying and Analyzing a JFR File

After dumping or stopping a recording, you can follow this workflow:

**Step 1 — Verify the file**

~~~bash
jfr summary recordings/api-incident-final.jfr
~~~

Check that the file is readable and has an appropriate duration and event count.

**Step 2 — Inspect event metadata**

~~~bash
jfr metadata recordings/api-incident-final.jfr
~~~

Identify the event names, categories, and fields to read.

**Step 3 — Filter relevant events**

~~~bash
jfr print --events jdk.GarbageCollection,jdk.ExecutionSample,jdk.JavaMonitorEnter recordings/api-incident-final.jfr
~~~

Extract only the event groups relevant to the investigation hypothesis.

**Step 4 — Open in JMC**

Open the file and use Automated Analysis along with Code, Memory, Threads, Locks, or I/O sections to identify prominent signals.

**Step 5 — Correlate with the workload**

Compare timestamps in the recording with the times of problematic requests or tasks. Inspect threads, stack traces, GC pauses, allocations, and I/O within the same time window.

**Step 6 — Document conclusions and limitations**

Record clearly which events support the conclusion, the observed time range, the JFR configuration, and what data was not collected. Do not conclude the application has no issues simply because a particular event does not appear in the recording.

## 10. Handling Missing or Hard-to-Read Recordings

Common situations:

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| No file after stop | **JFR.stop** invoked without **filename** | Run stop with an output file; verify target directory |
| File exists but lacks needed events | Event not enabled or did not occur | Check JFC settings, summary, and metadata |
| File covers only part of the time window | **begin/end**, **maxage**, or **maxsize** limited the data | Check dump parameters and recording repository |
| Output too long | Printing all events or stack trace too deep | Filter using **--events**, **--categories**, and limit **--stack-depth** |
| Do not understand event fields | Have not checked metadata | Run **jfr metadata** on the file itself |
| JMC cannot open the file | File incomplete, corrupted, or incompatible JMC | Check with **jfr summary**, use a compatible JMC/JDK, and verify file |
| File too large to transfer | Long recording or many events | Dump only the needed time window; consider splitting chunks if appropriate |

JFR stores data in chunks. If the JVM terminates abnormally and recoverable repository chunks remain, the **jfr assemble** tool can stitch complete chunks into a recording:

~~~bash
jfr assemble /path/to/jfr-repository recordings/recovered.jfr
~~~

Use this only when suitable repository chunks exist and a recording needs recovery. Not every corrupted file can be recovered. The **jfr disassemble** command can split a recording into chunks when you need to manipulate or transfer a file in parts, though it is not needed in a standard analysis workflow.

## 11. Protecting Data in Recordings

JFR recordings may contain thread names, class names, stack traces, file paths, runtime arguments, and data from custom events logged by the application. Therefore:

- Store files in directories with appropriate access permissions.
- Do not upload production recordings to public places without inspecting their contents.
- Share only the necessary events and time windows.
- When transferring files, use organization-approved channels and restrict recipients.

If you need to create a filtered shareable copy, work on a duplicate and re-check the output file. Do not modify or discard the original data before confirming the analysis is complete.

## 12. Conclusion

**JFR.dump** creates a snapshot without stopping the recording; **JFR.stop** ends the recording and requires **filename** if you want to keep the data. You can restrict the dump window using **begin/end**, retention duration using **maxage**, or size using **maxsize**. For suspected memory leaks, **path-to-gc-root** can provide extra information but may cause a brief pause.

After creating a file, inspect it in order using **jfr summary**, **jfr metadata**, **jfr print**, and then open it in JDK Mission Control when visual analysis is needed. Verify timestamps, event counts, stack traces, and workload windows before drawing conclusions. This workflow turns recordings into verifiable evidence that can be used to pinpoint root causes of issues in modern Java.

## References

- [The jcmd Command — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jcmd.html)
- [The jfr Command — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jfr.html)
- [The jfr Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jfr.html)
- [Diagnostic Tools — Java SE 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [JDK Mission Control User Guide](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/jdk-mission-control.html)
- [Using JDK Flight Recorder — JDK Mission Control 9](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/using-jdk-flight-recorder.html)
