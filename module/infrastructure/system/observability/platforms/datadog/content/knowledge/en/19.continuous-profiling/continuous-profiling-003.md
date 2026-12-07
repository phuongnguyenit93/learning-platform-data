# Enabling Profiling in Java Applications

Continuous Profiling adds call-stack-level evidence for Java applications: where code spends CPU, which call paths allocate memory, and which types of waiting can be observed depending on the runtime and profiler engine in use. Placed alongside APM traces and runtime metrics, profiles help move from a slow request to methods worth investigating.

This lesson walks through enabling profiling for a Java/Spring Boot application running on the JVM using the Datadog Java SDK. The primary model is `dd-java-agent.jar` inside the JVM sending data through a configured Datadog Agent. Commands use service `orders-api`, environment `dev`, and application version `1.4.0` as examples.

## 1. Define the Activation Scope Before Editing Configuration

Before deploying, answer four questions:

| Question | Example expected output |
| --- | --- |
| What is profiling meant to investigate? | Find CPU-heavy call paths or places allocating many objects |
| Which process should enable it? | The `orders-api` JVM, not build JVMs or admin tools |
| Which load verifies it? | A test request flow with recognizable business code |
| What are the operational guardrails? | CPU/memory/latency baseline and a rollback path |

Enabling the profiler does not mean the application needs a new public HTTP endpoint or a new management port. In this lesson's model, the goal is configuring in-process instrumentation and the delivery path to the Agent.

If the platform already injects the Java agent automatically, determine where that mechanism manages the SDK and its configuration. Do not add a second manual `-javaagent` merely because profiles have not appeared in the UI yet.

## 2. Distinguish Components in the Data Path

```text
Java/Spring Boot Application
    └─ Datadog Java SDK inside the JVM
          ├─ Automatic tracing
          ├─ Runtime metrics as configured
          └─ Continuous Profiler enabled
                   ↓
             Datadog Agent
                   ↓
             Datadog Profiles / APM
```

The profiler is distributed inside the Datadog SDK. If the application already uses the Java SDK for APM, the main step is enabling profiling on that SDK; you do not need to download a separate agent just for this core capability. [Enabling the Profiler documentation](https://docs.datadoghq.com/profiler/enabling/).

In the Agent-based model, the API key and site are managed at the Agent. Do not copy API keys onto the application command line just to enable `DD_PROFILING_ENABLED`.

Even within the same SDK, traces and profiles remain separate data types. Traces can arrive while the profiler fails to initialize or upload; having profiles also does not prove every request's trace was retained for inspection.

## 3. Verify Compatibility of the Actual Environment

Do not record only “Java 17” or “Java 21.” For profiling, you need the patch version, JVM distribution, operating system, architecture, and tracer version.

Checklist to record:

```text
Application artifact and version
Actual Java executable
JDK distribution + full version
OS + host/container architecture
Datadog Java SDK version
Datadog Agent version
How JVM options and environment variables are passed
CPU/memory resource allocation mechanism
```

Profile types and features have different version requirements. A version supporting a basic capability may not support full allocation, live heap, or trace correlation. Check the matrix for your environment instead of applying a single minimum version across every feature. [Language and Library Versions for Profiler Features](https://docs.datadoghq.com/profiler/enabling/supported_versions/).

Run the verification command in the application's exact environment:

```bash
java -version
```

A developer's terminal, a background service, and a container image may use different Java executables. A runtime image trimmed with `jlink` also needs the modules required by the SDK/profiler; the application JAR running successfully does not prove that image is sufficient for profiling.

GraalVM native image is a separate build/run path with its own requirements. This lesson covers JVM-based applications and does not apply these steps verbatim to native executables.

## 4. Select and Manage the Java SDK Artifact

If you do not yet have the Java agent, obtain `dd-java-agent.jar` from the official distribution channel following the Java setup guide. Place it at a path readable by the user running the application, such as:

```text
/opt/datadog/dd-java-agent.jar
```

Or:

```text
C:\Observability\dd-java-agent.jar
```

The filename does not indicate the version. Store the tracer version alongside the artifact identifier in deployment metadata for reproducibility and rollback.

In deployment pipelines, prefer a pinned artifact version tested in an appropriate environment. Do not download `latest` on every startup, because doing so mixes SDK changes with application changes without a clear control point.

If APM is already present, confirm the same agent JAR is in use and update configuration via the existing mechanism. Do not add `dd-java-agent` as a runtime dependency on the application classpath to replace the JVM agent flag. [Tracing Java Applications guide](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/).

## 5. Minimal Configuration via Environment Variables

Bash example when the JVM and Agent can communicate over loopback on the same host:

```bash
DD_SERVICE=orders-api \
DD_ENV=dev \
DD_VERSION=1.4.0 \
DD_PROFILING_ENABLED=true \
DD_TRACE_AGENT_URL=http://127.0.0.1:8126 \
java -javaagent:/opt/datadog/dd-java-agent.jar \
  -jar /opt/orders/orders-api.jar
```

The variables are set for the invocation in the example. Their roles:

| Variable | Purpose |
| --- | --- |
| `DD_SERVICE` | Logical identity of the service |
| `DD_ENV` | Environment for filtering data |
| `DD_VERSION` | Version of the running application |
| `DD_PROFILING_ENABLED` | Requests enabling the profiler |
| `DD_TRACE_AGENT_URL` | Agent endpoint matching the chosen connection model |

`DD_VERSION` is the application version, not the tracer version. Do not use a pod ID or startup timestamp as the service name, as doing so makes every run appear as a separate service.

The `127.0.0.1` address is only an example. In a separate application container, loopback does not automatically point to the Agent container or host. Use an endpoint actually reachable from the JVM and ensure the Agent is configured to receive the data.

If prior profiling/upload settings exist, verify effective values against the documentation of the SDK in use. Do not assume a newly added variable always overrides every other configuration source.

## 6. Equivalent Configuration via JVM System Properties

System properties can be used instead:

```bash
java \
  -javaagent:/opt/datadog/dd-java-agent.jar \
  -Ddd.service=orders-api \
  -Ddd.env=dev \
  -Ddd.version=1.4.0 \
  -Ddd.profiling.enabled=true \
  -Ddd.trace.agent.url=http://127.0.0.1:8126 \
  -jar /opt/orders/orders-api.jar \
  --server.port=8080
```

`-javaagent` and `-Ddd.*` are JVM options, so they belong before `-jar`. `--server.port=8080` in the example is a Spring Boot argument, so it goes after the application JAR.

When the same key has both a system property and an environment variable, the Java SDK prioritizes the system property. For example, if a script still has `-Ddd.profiling.enabled=false`, setting `DD_PROFILING_ENABLED=true` in an outer layer may not have the intended effect. [Configuring the Java SDK documentation](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

Choose one primary place to manage each setting. Document who owns the JVM command, who supplies environment variables, and whether the platform injects options. This prevents the “config file says true while the running JVM uses false” state.

## 7. PowerShell Example

For a Windows application running on a supported JVM with the Agent on the same host:

```powershell
$jvmArguments = @(
    '-javaagent:C:\Observability\dd-java-agent.jar'
    '-Ddd.service=orders-api'
    '-Ddd.env=dev'
    '-Ddd.version=1.4.0'
    '-Ddd.profiling.enabled=true'
    '-Ddd.trace.agent.url=http://127.0.0.1:8126'
    '-jar'
    'C:\Apps\orders-api\orders-api.jar'
)

& java @jvmArguments
```

An argument array preserves boundaries for each option and paths containing spaces. If the application runs via a Windows service wrapper, configure JVM options and environment inside that service wrapper; editing a PowerShell session does not automatically update a running service process.

Activation commands may look similar in intent, yet you should not expect every profile type or trace integration to exist on every OS. Datadog uses different engines depending on platform and runtime; verify which profile types are actually supported on the machine running the app.

Not seeing one profile type does not mean the profiler is completely inactive. First distinguish “no profiles at all” from “basic profiles present, but missing the desired type.”

## 8. IDE, Startup Scripts, and Containers

### IDE

Place `-javaagent` and system properties in the VM options of the run configuration. Place environment variables in the same configuration. Do not put them in Program arguments and expect the JVM to load the agent.

If the IDE runs via Maven/Gradle, check which JVM actually runs Spring Boot. Options passed to the build JVM may not reach a forked application JVM. Verify the command and application startup logs.

### Startup Script or Service Manager

Add the configuration in the existing process manager and restart/roll out according to standard procedure. `JAVA_OPTS` only takes effect if the launcher reads it; plain `java -jar` does not automatically consume it.

If using `JAVA_TOOL_OPTIONS` to load the agent, check whether the agent is already present in the command or injected by the platform. Do not load it twice. Scope the variable to the intended service to avoid unexpectedly running the profiler in child JVMs or build tools.

### Container

The artifact must exist inside the application container's filesystem. Example Dockerfile snippet:

```dockerfile
ARG JAVA_RUNTIME_IMAGE
FROM ${JAVA_RUNTIME_IMAGE}

WORKDIR /app
COPY target/orders-api.jar /app/orders-api.jar
COPY observability/dd-java-agent.jar /opt/datadog/dd-java-agent.jar

ENTRYPOINT ["java", "-javaagent:/opt/datadog/dd-java-agent.jar", "-jar", "/app/orders-api.jar"]
```

Pass an approved Java base image via `JAVA_RUNTIME_IMAGE` at build time. `observability/dd-java-agent.jar` is a pinned artifact in the build context. The runtime user needs read permissions on both JARs and access to runtime permissions/directories used by the profiler.

At deployment, provide `DD_PROFILING_ENABLED=true`, service/env/version, and the Agent endpoint via runtime configuration. With exec-form `ENTRYPOINT`, do not assume `$JAVA_OPTS` inside a JSON element is interpolated by a shell.

## 9. Understand Profiler Engines Without Enabling Every Advanced Flag

`DD_PROFILING_ENABLED=true` is the starting point. The SDK then selects an appropriate collection mechanism based on version and platform. Datadog has its own profiler engine as well as a JFR-based collection path, with different capabilities.

Factors that can influence collected data:

| Factor | What to examine |
| --- | --- |
| JDK distribution and patch | Supported profile types and stability |
| OS/architecture | Whether the native engine is available |
| Collector and runtime behavior | Allocation/live heap data and interpretation |
| Container/host policies | Native libraries, sampling mechanisms, and runtime directories |
| Tracer version | Engine, defaults, and released changes |

Java troubleshooting docs describe engines, fallbacks, and detailed collection options. Do not enable all allocation events or comprehensive configurations before verifying the baseline setup; higher detail can raise overhead and data size. [Troubleshooting the Java Profiler](https://docs.datadoghq.com/profiler/profiler_troubleshooting/java/).

If there is a warning that the engine cannot use a sampling mechanism, read the message to see whether the impact is losing the entire profiler, falling back, or degrading a single profile type's quality. Do not relax kernel settings or grant broad permissions to every container just because of an unclassified warning.

## 10. Verify Across Four Layers After Enabling

### Layer 1: Configuration Reached the Intended JVM

Confirm the application process actually has the Java agent, application identity, and effective profiling flag. Record the tracer version from a reliable runtime source, not solely from the filename.

A variable set in a manifest or terminal is intended configuration. Runtime evidence must show the running JVM of the target deployment received the configuration.

### Layer 2: Profiler Initialized

Inspect startup logs and profiler-related warnings. Log wording changes across SDK versions, so do not rely on a single log line across every version.

If the application fails to start, check the artifact, JVM compatibility, and native/runtime prerequisites first. If the application runs yet the profiler fails to initialize, isolate that issue from HTTP/JDBC instrumentation.

### Layer 3: There Is Activity to Profile and Upload

Run a safe test flow already present in the application. Keep the process alive long enough to pass initialization, sampling, and upload. A process that runs very briefly and exits may not produce the data you expect.

There is no need to drive CPU to 100% or create a memory leak to verify the profiler. A bounded, representative load with clear timestamps is more useful than an uncontrolled loop.

### Layer 4: Locate the Profile in Datadog

Select the right site, time range, service, environment, and version. The Profiles UI lets you search data along these dimensions and inspect specific profiles. [Profile Visualizations documentation](https://docs.datadoghq.com/profiler/profile_visualizations/).

Open the profile, verify metadata matching the test process, and locate a stack belonging to the application. “Seeing a profile under the same service name” does not prove the newly deployed instance uploaded successfully if other instances also exist.

## 11. Build an Explainable Verification Workload

Suppose the application already exposes a read-only demo endpoint that does not mutate state:

```bash
curl --fail http://127.0.0.1:8080/api/catalog/demo
```

The endpoint above is an example and must be replaced with a real route from your learning environment. Invoke it a controlled number of times or use the team's chosen load tool, recording the execution window.

A simple verification plan:

| Phase | Purpose |
| --- | --- |
| Startup and readiness wait | Separate startup from steady state |
| Light baseline load | Confirm the app runs and profiles arrive |
| Representative business flow | Locate meaningful stacks in the profile |
| Stop test load | Compare periods with and without activity |

Choose a test window long enough to collect samples. A very short method called only once may not stand out in a sampling profile. Not seeing that specific method does not prove the profiler is broken.

If you want to verify memory allocation paths, first confirm the runtime supports the corresponding profile type. Do not write a heavy allocation scenario and conclude data is missing when the platform does not collect that profile type.

## 12. Read the First Profile Just Enough to Confirm

Once profiles appear, do not optimize right away. Confirm:

- `service`/`env`/`version` and host/container/process match the deployment.
- The time range overlaps with the executed workload.
- The profile types supported by the environment are present.
- Stacks can be explained against real application or library code.
- There is no sign the data came solely from startup or another process.

Different data types answer different questions:

| Profile type | Illustrative question |
| --- | --- |
| CPU | Which call paths consume sampled CPU resources? |
| Allocation/allocated memory | Which code creates objects/memory during the observation window? |
| Live heap when supported | Which tracked objects remain alive after collection? |
| Wall time when supported | Which call paths appear during execution/waiting of operations? |

Allocation does not equal retained heap; high allocation does not prove a leak. A CPU profile also does not fully capture a request's I/O wait time. Check the definition of the selected profile type before interpreting frame widths. [Profile Types documentation](https://docs.datadoghq.com/profiler/profile_types/).

A profile flame graph aggregates similar stacks; it is not a left-to-right timeline. Horizontal position therefore does not prove method A ran before B. [Getting Started with Profiler](https://docs.datadoghq.com/getting_started/profiler/).

## 13. Connect Profiles to APM Traces When Supported

Enabling profiling alongside APM on the same process lays the groundwork to move from a slow span to in-process code data. However, correlation support depends on the platform, engine, JDK, and tracer.

A verification check:

1. Call the test endpoint during a window that already has profiles.
2. Locate the corresponding request in APM.
3. Open the span's profiling section if the feature is supported.
4. Confirm the profile/process matches the service and time window.
5. Distinguish span-only data from the full process profile or the entire selected time window.

Datadog describes scopes such as span, span with children, span time range, and full profile; they do not cover the same scope. A method appearing in the full profile may belong to a different concurrent request. [Investigate Slow Traces or Endpoints](https://docs.datadoghq.com/profiler/connect_traces_and_profiles/).

For custom spans, proper scope activation/context management is required so the profiler can associate work with the span via the integration mechanism. A span that is created and ended without being activated around the work block may lack the expected relationship.

Do not assume Windows or a fallback engine provides the same trace-to-profile workflow as Linux with the appropriate engine. Having basic profiles and having deep correlation are two criteria that must be verified separately.

## 14. Evaluate Overhead with Baselines and Test Groups

Continuous Profiling is designed for continuous use in supported environments, yet actual overhead depends on workload, runtime, engine, and collection level. Measure on your application instead of treating a published percentage as a guarantee for every system.

Before rolling out broadly, record a baseline:

| Metric group | Examples |
| --- | --- |
| Application | Request rate, latency, errors/timeouts |
| CPU | Process/container CPU and throttling |
| Memory | Heap, RSS/container memory, and GC |
| Startup | Time to readiness, errors, or restarts |
| Data | Whether profiles arrive steadily and answer investigation questions |

Compare under equivalent traffic conditions and after appropriate warm-up. If the profiler-enabled group receives more requests than the control group, higher CPU does not prove the profiler caused the entire difference.

A normalization calculation usable in tests:

```text
CPU time per request = CPU time of measured scope / corresponding request count
```

Use this only when CPU and request sources share the same scope, the window is fully captured, and units are verified. Still keep absolute figures, because total resource consumption determines operational limits.

Rollout criteria should have two parts: acceptable application impact and profiles containing useful evidence. A low-overhead configuration lacking the stacks or data types needed for investigation has not met the objective.

## 15. Troubleshooting When Profiles Are Not Visible

| Symptom | What to check |
| --- | --- |
| Neither traces nor profiles | Agent JAR, JVM options, endpoint, and Agent status |
| Traces present, no profiles | Effective profiling flag, compatibility, initialization/upload errors |
| Profiles appear under wrong service/env | Identity sources and system properties overriding env |
| Only some instances have profiles | Rollout, image, JDK, artifact, and per-group configuration |
| Profiles exist but lack allocation/live heap/wall time | Whether that profile type and engine are supported in that environment |
| Basic profiles exist, no trace correlation | Correlation prerequisites and context activation |
| Profiles have very little application data | Workload too short, process receiving no traffic, or wrong time filter |
| Native library/runtime file errors | Permissions, runtime path, mount policy, and engine capabilities |
| Linux perf/sampling warnings | Specific impact, fallback mechanism, and profile type quality |
| Unexpected overhead increase | Custom events/templates, workload, and SDK version |

If debugging is needed, enable it for a scope and duration sufficient to capture error details, then return to operational log levels. Do not leave debug logging on permanently across all instances in place of narrowing down the issue.

Change only one configuration group at a time whenever possible. Changing the JDK, tracer, profiler engine, and all event settings simultaneously makes it hard to identify why something succeeded or failed.

## 16. Data Management and Advanced Configuration

Profiles can contain method names, classes, threads, runtime metadata, and other details depending on engine/events. Review metadata that the application puts into thread names, system properties, or exceptions before broad rollout.

When required to reduce specific data, use supported settings for that data type and verify profiles afterward. Do not assume disabling one JFR event removes all similar metadata from every engine.

Keep a clear minimal configuration record:

```text
Profiling enable/disable toggle
service/env/version identity
Pinned SDK artifact
Agent delivery topology
Documented overrides with reasons and owners
Rollout scope and rollback criteria
```

Avoid copying a comprehensive template from another example into every application. Start from the standard configuration suitable for the SDK, increasing detail only when investigation questions genuinely require it and impact has been tested.

## 17. Gradual Rollout and Rollback

A practical sequence:

1. Verify compatibility and configuration in a test environment.
2. Enable on a small group of instances with representative traffic.
3. Confirm profiles arrive from the right process and business stacks are readable.
4. Measure baseline/overhead, checking startup and application errors.
5. Confirm trace correlation or specialized profile types if those are goals.
6. Expand in stages and observe through critical load cycles.
7. Save the artifact, configuration, and evidence for the next upgrade.

To disable in this lesson's startup model, change `DD_PROFILING_ENABLED=false` or the corresponding system property at the effective configuration source and restart/roll out per procedure. Keep the Java agent if tracing is still needed; disabling the profiler and removing the entire Java agent are changes with different scopes.

After rolling back, verify the application and APM still function properly and that new profiles stop appearing unexpectedly. Historical profiles can still appear in search windows, so use the new process's start time to distinguish old data from new.

## 18. Lab Exercise

Prepare a Spring Boot application JAR already running with the Datadog Java agent and an Agent with a working connection path.

Perform:

1. Record full JDK distribution/patch, OS/architecture, tracer, and Agent versions.
2. Choose one profile type to verify and check compatibility.
3. Enable the profiler via env or system property, with explicit `service`/`env`/`version`.
4. Restart the target JVM, verify configuration and initialization status.
5. Generate a bounded workload using an existing test business route.
6. Locate the profile by the right process, time window, and application identity.
7. Identify a stack belonging to application code or a library in the test flow.
8. If supported by the environment, navigate from an APM span to the profile and explain the scope shown.
9. Compare CPU/memory/latency against baseline, noting test limitations.
10. Practice disabling profiling at the chosen config source and confirm tracing still works if retained.

You complete the exercise when you can prove the profiler was enabled in the intended process, data reached Datadog under the right identity, profiles help answer a concrete question, and operational impact was measured within the test scope.
