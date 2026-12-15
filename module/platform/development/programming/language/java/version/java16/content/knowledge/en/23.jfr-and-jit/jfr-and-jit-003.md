# Creating a JFR Recording with StartFlightRecording or jcmd JFR.start

Java Flight Recorder (JFR) is a tool that records events inside the JVM and Java applications for monitoring, performance analysis, and incident investigation. You can create a recording right at application startup using the **-XX:StartFlightRecording** option, or start recording on a running JVM using the **jcmd JFR.start** command.

Both approaches use the same JFR mechanism. The main difference lies in when recording starts: the startup option is suitable when you need to record from the very first seconds of the application; **jcmd** is suitable when the application is already running and you need to collect data to investigate a newly surfaced issue. This lesson shows how to create, check, dump, and stop recordings using commands still supported in modern Java.

## 1. When Do You Need to Create a JFR Recording?

JFR collects timestamped events reflecting JVM and application activity. Depending on configuration, a recording can contain information about:

- CPU and thread execution samples.
- Garbage collection, heap, and allocations.
- Blocked threads, contention, and synchronization.
- I/O, sockets, files, and system activity.
- Exceptions, class loading, and other runtime events.

A recording file has the **.jfr** extension and stores data for later analysis. You can open the file with JDK Mission Control (JMC) or use the **jfr** command-line tool bundled with the JDK.

Common scenarios requiring a recording:

- The application starts slowly and needs observation from the startup phase.
- Latency spikes abnormally during a period of time.
- CPU or GC increases sharply while the application is serving requests.
- Runtime data needs to be preserved for post-incident analysis after an issue has ended.
- Continuous recording is needed to have data prior to an incident occurring.

JFR can run in production environments with low overhead when an appropriate configuration is chosen. However, actual overhead depends on the enabled events and level of detail.

## 2. Choosing a Recording Configuration

The JDK provides two standard JFR configurations in the **JAVA_HOME/lib/jfr** directory:

| Configuration | Purpose | Usage |
| --- | --- | --- |
| **default.jfc** | Collects baseline event groups with low overhead | Continuous recording or long-term monitoring |
| **profile.jfc** | Collects more events and more detailed data | Short-duration profiling |

If **settings** is not specified, JFR uses the default **default.jfc** configuration. The **profile.jfc** configuration is useful when deeper investigation is needed, though it can have a larger impact on performance.

You can create a custom JFC configuration when you need to enable or modify specific events. Copy an existing configuration and edit your own file; do not modify **default.jfc** or **profile.jfc** directly in the JDK directory. When passing a custom file via **settings**, provide the path if the file is not inside **JAVA_HOME/lib/jfr**.

Guidelines for choosing a configuration:

- Start with **default** when you need baseline data or long-term recording.
- Choose **profile** when you have a specific investigation question and need more detail.
- Enable additional events only when existing data cannot answer the question.
- Check file size and overhead before maintaining long-running recordings.

## 3. Creating a Recording at Startup with StartFlightRecording

The **-XX:StartFlightRecording** option instructs the JVM to begin a JFR recording when the application launches. This is the right approach when you want to capture data from the startup phase or ensure the recording is already active before application load begins.

Example creating a two-minute profiling recording:

~~~bash
java -XX:StartFlightRecording=name=StartupProfile,settings=profile,duration=2m,filename=recordings/startup.jfr,dumponexit=true -jar app.jar
~~~

In this example:

| Parameter | Meaning |
| --- | --- |
| **name=StartupProfile** | Names the recording for easy identification |
| **settings=profile** | Uses the profiling configuration with more data |
| **duration=2m** | Automatically ends the recording after two minutes |
| **filename=recordings/startup.jfr** | Writes the JFR file to the specified path when the recording is saved |
| **dumponexit=true** | Requests dumping the recording when the JVM exits |

Create the **recordings** directory before running the command. You can replace the relative path with an absolute path to clearly specify the file location on the host or inside a container.

If the application only needs to record for a fixed period, **duration** lets the recording end automatically. If you want to record until the application stops, you can omit **duration** and enable **dumponexit=true** to save data on JVM shutdown.

Example of a lightweight baseline recording:

~~~bash
java -XX:StartFlightRecording=name=StartupBaseline,settings=default,duration=5m,filename=recordings/baseline.jfr -jar app.jar
~~~

### Common parameters

- **name:** recording name.
- **settings:** JFC configuration, typically **default** or **profile**.
- **filename:** file path that will receive the data when the recording is dumped.
- **duration:** recording duration, using suffixes **s**, **m**, **h**, or **d**.
- **delay:** wait time after JVM launch before starting to record.
- **dumponexit:** dump recording on JVM shutdown.
- **maxage** and **maxsize:** limit the amount of data kept on disk when **disk=true**.

With **jcmd**, you can check the list of options supported by the target JVM using **jcmd <pid> help JFR.start**. On JDK 16, this is the direct way to verify runtime command syntax; you can also cross-reference the **java** man page for your exact JDK version. Detailed syntax and options may vary by version or distribution.

## 4. Continuous Recording and Size Limits

For long-running applications, you can enable continuous recording with the **default** configuration and limit the amount of retained data.

~~~bash
java -XX:StartFlightRecording=name=AlwaysOn,settings=default,disk=true,maxage=6h,maxsize=1g,dumponexit=true,filename=recordings/always-on.jfr -jar app.jar
~~~

Key parameters:

- **disk=true:** writes recording data to disk while running.
- **maxage=6h:** limits retained data age to six hours.
- **maxsize=1g:** limits recording data size to one gigabyte.
- **dumponexit=true:** dumps remaining data when the JVM stops.
- **filename:** specifies the output recording file.

**maxage** and **maxsize** only apply when the recording writes data to disk. These two limits help control disk space and retention time in continuous recordings. When a limit is reached, older data is discarded to retain data closest to the present.

Continuous recording is useful when you do not know exactly when an incident will occur. When an issue surfaces, you can dump the currently retained data to analyze what happened beforehand.

Do not use **profile** as an always-on configuration without evaluating its overhead. The **default** configuration is usually a more appropriate starting point for long-term recordings.

## 5. Creating a Recording on a Running JVM with jcmd JFR.start

If the application has already started without a recording, you can use **jcmd** to send diagnostic commands directly to the JVM. This does not require restarting the application.

First, list the Java processes:

~~~bash
jcmd -l
~~~

The output shows the process ID and main class of the JVMs visible to the tool. Pick the exact PID of the application you want to record.

Example starting a recording named **Incident**:

~~~bash
jcmd 12345 JFR.start name=Incident settings=profile
~~~

Replace **12345** with the actual PID. If **duration** is omitted, the recording continues running until stopped or the JVM exits. The default configuration for **JFR.start** is **default.jfc**; here **profile** is specified to collect additional data during an investigation.

You can create a time-bounded recording right at the start:

~~~bash
jcmd 12345 JFR.start name=IncidentProfile settings=profile duration=2m filename=recordings/incident-profile.jfr
~~~

The recording will automatically end after two minutes and save data to the specified file.

### Requirements for jcmd to connect to the JVM

**jcmd** has several important requirements:

- The tool must run on the same host as the target JVM.
- The user running **jcmd** needs the same effective user and group ID as the user who launched the JVM.
- You must use the PID belonging to the appropriate process namespace.
- The JVM attach mechanism must be allowed; if the JVM was launched with **-XX:+DisableAttachMechanism**, attach tools like **jcmd** cannot connect in the standard way.

In container environments, **jcmd -l** might not display processes running in separate Docker process namespaces. In that case, run the tool inside the container or identify the PID in the correct PID namespace.

If connection fails, check the PID, execution account, permissions, container context, and JVM attach options before trying again.

## 6. Checking a Running Recording with JFR.check

After starting a recording, use **JFR.check** to view its status:

~~~bash
jcmd 12345 JFR.check
~~~

You can filter by name:

~~~bash
jcmd 12345 JFR.check name=Incident
~~~

This command confirms whether the recording is active and displays its identifying information. You can request detailed event settings:

~~~bash
jcmd 12345 JFR.check name=Incident verbose=true
~~~

If you do not remember the syntax of a JFR command on the running JDK version, request help directly from the JVM:

~~~bash
jcmd 12345 help JFR.start
jcmd 12345 help JFR.dump
jcmd 12345 help JFR.stop
~~~

This is a reliable way to check when working across multiple JDK versions or distributions.

## 7. Dumping a Recording Without Stopping It Using JFR.dump

In some situations, you need to save existing data for analysis while keeping the recording running. **JFR.dump** creates a snapshot file from data collected up to the moment the command is called; the recording keeps running after the dump.

~~~bash
jcmd 12345 JFR.dump name=Incident filename=recordings/incident-snapshot.jfr
~~~

You can dump a specific time window if needed:

~~~bash
jcmd 12345 JFR.dump name=Incident begin=-10m filename=recordings/incident-last-10m.jfr
~~~

The second example saves data from ten minutes before the dump until the present. Time options must be supported by the JDK version in use; check **help JFR.dump** before using them in automated scripts.

**JFR.dump** does not stop the recording. You can continue observing the application and dump another snapshot if the incident persists or if you need to compare phases.

## 8. Stopping a Recording and Saving the File with JFR.stop

Once enough data has been collected, use **JFR.stop** to end the recording.

~~~bash
jcmd 12345 JFR.stop name=Incident filename=recordings/incident-final.jfr
~~~

This command stops the recording named **Incident** and saves data to **incident-final.jfr**.

Note carefully: if you stop a recording without specifying **filename** in **JFR.stop**, the data may be discarded instead of being written to a file. Always specify an output file when you need to keep the recording.

If the recording was started with **duration**, the JVM automatically ends it when the time expires and writes the file according to the configuration provided at startup. You do not need to call **JFR.stop** after a recording has ended on its own.

### Distinguishing the three recording management commands

| Command | Effect | Recording after command |
| --- | --- | --- |
| **JFR.check** | Inspect running recordings | Continues running |
| **JFR.dump** | Write a snapshot of current data to a file | Continues running |
| **JFR.stop** | Stop the recording and optionally save to a file | Stopped |

If you need to save a snapshot before stopping, you can call **JFR.dump**, then call **JFR.stop** to finish and save the final version.

## 9. Practical Workflow from Start to Analysis

You can run a profiling session on a running application using the following workflow.

**Step 1 — Identify the JVM**

~~~bash
jcmd -l
~~~

Note the application's PID. Verify the right process and runtime environment.

**Step 2 — Start the recording**

~~~bash
jcmd 12345 JFR.start name=ApiLatency settings=profile duration=3m filename=recordings/api-latency.jfr
~~~

**Step 3 — Generate the workload to observe**

Send requests or run tasks that reproduce the latency under investigation. Try to note the timestamp and workload type to correlate with timestamps in the recording.

**Step 4 — Check the recording**

~~~bash
jcmd 12345 JFR.check name=ApiLatency
~~~

**Step 5 — Wait for the recording to finish or dump a snapshot**

If the recording is still running and you need to save current data:

~~~bash
jcmd 12345 JFR.dump name=ApiLatency filename=recordings/api-latency-snapshot.jfr
~~~

**Step 6 — Verify the file and view the summary**

~~~bash
jfr summary recordings/api-latency.jfr
~~~

You can print specific events to inspect:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.ExecutionSample recordings/api-latency.jfr
~~~

Then open the file in JDK Mission Control to analyze by time, thread, GC, CPU, and events related to the issue under investigation.

In practice, adjust event names based on the question you need to answer and the list of events present in the recording. Not all events are enabled in every configuration.

## 10. Common Errors When Creating Recordings

| Issue | Common cause | Resolution |
| --- | --- | --- |
| PID not found | The JVM is not in the namespace observed by **jcmd -l** | Run **jcmd** on the right host or inside the container, find PID in the right namespace |
| Attach failed | Wrong user/group, missing permissions, or attach mechanism disabled | Use the same account running the JVM and check **-XX:+DisableAttachMechanism** |
| No file after stopping | Stopped recording without specifying output file | Use **JFR.stop filename=...** or set filename at start |
| File too large | Long recording or configuration recording many events | Choose **default**, set **maxage/maxsize**, or limit **duration** |
| Expected events missing | Event not enabled in JFC settings | Inspect settings with **JFR.check verbose=true**, create a custom JFC if needed |
| Recording has high overhead | Using profile or enabling many detailed events for a long time | Start with **default**, use profile only during investigation windows |
| File does not represent the incident | Recording started after the incident occurred or workload absent during window | Use continuous recording or adjust recording timing and duration |

A **.jfr** file may contain runtime information, thread names, file paths, parameters, and certain application data. Store files in a location with appropriate access permissions and inspect the contents before sharing outside the project environment.

## 11. Conclusion

There are two common ways to create a JFR recording:

- Use **-XX:StartFlightRecording** when you need recording to start at JVM launch, especially useful for startup profiling and continuous recording.
- Use **jcmd JFR.start** when the application is already running and you need to start data collection right during an investigation.

Once started, use **JFR.check** to inspect, **JFR.dump** to save a snapshot without stopping the recording, and **JFR.stop** to finish and save the file. Choose **default.jfc** for long-term recordings, **profile.jfc** for short profiling sessions, and set size limits for continuous recording.

Mastering the recording lifecycle helps capture data at the right time, avoid losing files, and gather sufficient evidence to analyze JVM behavior in modern Java.

## References

- [The java Command — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/java.html)
- [The jcmd Command — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jcmd.html)
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [The jcmd Command — Java SE 27](https://download.java.net/java/early_access/jdk27/docs/specs/man/jcmd.html)
- [Diagnostic Tools: Flight Recorder — Java SE 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [Flight Recorder Configurations — Java SE 26](https://docs.oracle.com/en/java/javase/26/jfapi/flight-recorder-configurations.html)
- [JDK Mission Control User Guide — Flight Recorder](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/using-jdk-flight-recorder.html)
