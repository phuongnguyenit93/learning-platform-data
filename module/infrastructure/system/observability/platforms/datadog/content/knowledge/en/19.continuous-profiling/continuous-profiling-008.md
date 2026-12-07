# Distinguishing Datadog Profiler and JFR by Platform

A Java application can enable the exact same `DD_PROFILING_ENABLED=true` on two machines yet receive different profile types or trace-correlation capabilities. The cause is not necessarily misconfiguration: the Java SDK has multiple collection mechanisms, and the selection and features depend on operating system, JDK, SDK version, and runtime conditions.

This lesson distinguishes the Datadog Profiler engine from Java Flight Recorder, places them within the Continuous Profiler product, and guides platform-specific verification. The primary scope is JVM applications using `dd-java-agent.jar`; native images require a separate compatibility workflow.

## 1. Three Names at Three Different Levels

| Name | What does it refer to? | Typical question |
| --- | --- | --- |
| Datadog Continuous Profiler | The product and end-to-end profile collect, upload, search, and analysis flow | Do profiles appear under the right service and time range? |
| Datadog Profiler engine, often seen as `ddprof` | A collection engine inside the Java SDK | Did the engine load and collect the needed sample types? |
| Java Flight Recorder, JFR | JVM recording/events framework; also used by the SDK as a collection path | Does the JVM have suitable events and recording support? |
| JDK Mission Control, JMC | Tool for reading and analyzing JVM/recording data | Which events are in the recording and what do they show? |

In conversation, the word “profiler” can mean either the product or the engine. When reporting issues, specify “Continuous Profiler has no data” versus “Datadog native engine failed to initialize, checking fallback.” Those two statements lead to different investigations.

JFR is a diagnostic/profiling recording framework built into the JVM; JMC and JDK tools can read its data. A standalone JFR recording generated locally does not automatically become a profile uploaded to Datadog. [Oracle Java Diagnostic Tools documentation](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html).

## 2. Overall Data Path and Where Engines Fit

Datadog Agent model:

```text
Java application running on JVM
    ↓
Datadog Java SDK
    ├─ Collection engine suitable for platform/runtime
    │    ├─ Datadog Profiler engine when supported
    │    └─ JFR for corresponding/fallback collection path
    ├─ Appropriate service, env, version, and context metadata
    └─ Uploader per configuration
             ↓
        Datadog Agent
             ↓
        Continuous Profiler in Datadog
```

Engine choice and delivery destination are two separate decisions. Switching from native CPU sampling to JFR CPU sampling does not automatically switch the application to agentless or OTLP.

Nor should you imagine every JVM always uses a single event source for every data type. The SDK can use different mechanisms depending on profile type and runtime. Verify each important profile type rather than assigning one engine label to all telemetry.

In operations, track separately:

```text
Profiling enable toggle
Engine/collection source per profile type
Event or threshold settings
Transport/upload
UI analysis and correlation capabilities
```

## 3. Engine Matrix by Operating System

Per current Datadog Java profiler documentation:

| JVM Operating System | Engine path to understand | Verification approach |
| --- | --- | --- |
| Linux | Datadog Profiler is the default engine in supported environments; JFR is the fallback path | Confirm which engine was used and why fallback occurred if any |
| Windows | JFR is the listed collection path for the Java profiler | Verify supported profile types rather than forcing the Linux native engine |
| macOS | JFR is the listed collection path | Check exact JDK/SDK capabilities rather than assuming full Linux parity |

Datadog documents its dedicated engine on Linux and JFR on Windows, macOS, and Linux fallback. This is a product matrix to re-verify on upgrades, not an immutable rule for all Java profilers. [Datadog Profiler engines documentation](https://docs.datadoghq.com/profiler/profiler_troubleshooting/java/).

“Platform” here means the environment of the JVM being profiled. A Windows or macOS laptop running Docker with Linux containers does not make the JVM inside the container a Windows/macOS JVM. Record the OS, kernel/architecture, and runtime of the actual container/VM.

Conversely, a JVM running directly on Windows does not gain Linux features simply because the app also deploys to Linux in production. Identical source code does not mean identical profiling capabilities.

## 4. Do Not Reduce Compatibility to a Java Major Number

Dimensions to know:

| Dimension | Why it matters |
| --- | --- |
| OS and architecture | Native components and sampling mechanisms have specific conditions |
| JDK distribution | Different JVM builds can vary in capabilities and support level |
| JDK major plus patch | A profile type may require a specific patch |
| Datadog Java SDK version | Engines, defaults, and features evolve across releases |
| GC/runtime configuration | Some data types have collector/configuration limitations |
| Image/module set | Custom runtimes may lack required JVM modules |
| Container/host policies | Kernel mechanisms, native libraries, and runtime directories may be restricted |

Datadog distinguishes minimum runtime versions from profile-type and feature requirements. Having CPU profiles does not prove allocations, live heap, or trace integration are ready. [Supported Language and Tracer Versions](https://docs.datadoghq.com/profiler/enabling/supported_versions/).

A useful record:

```text
Java: full distribution + major.minor.patch/build
SDK: dd-trace-java version actually loaded
Platform: OS + architecture of the process
Runtime image: pinned base image or runtime source
Engine evidence: logs/runtime metadata and observed events/profiles
```

Saving only “Java 17, profiling true” makes it hard to explain why nominally identical configs yield different results.

## 5. Compare by Investigation Question

Instead of asking “which engine is better in every scenario,” ask whether the available engine answers your operational question:

| Need | What must be verified |
| --- | --- |
| Find CPU-heavy code | CPU source, stack quality, and representative workload |
| Find slowdowns from running/waiting | Wallclock/timeline and supported event types |
| Find where many objects are created | Allocation support, units, and sampling style |
| Find long-lived objects | Live heap/retained-data support and limits |
| Analyze by endpoint | Endpoint context mechanism and engine support |
| Go from span to code | Trace-to-profile prerequisites and actual scope |
| Analyze detailed JVM events | Which events are in recordings and suitable reading tools |

For Java, setup documentation lists available profile types by platform and JDK. For instance, the Windows list should not be treated as a copy of the Linux list; specific requirements must be checked before setting acceptance criteria. [Enabling the Profiler by platform](https://docs.datadoghq.com/profiler/enabling/).

This avoids a common mistake: treating missing wallclock or live heap on an unsupported environment as a complete profiling upload failure.

## 6. CPU Profiling: Same Question, Different Sample Sources

Both collection paths can provide data to identify CPU-consuming code, though sampling and event mechanisms can differ. With the Linux engine, kernel mechanism prerequisites and fallback affect data quality; with JFR, results depend on JVM capabilities/events and recording config.

When comparing:

- Keep the same profile type and process/workload scope.
- Check the sample weight/unit shown in the UI.
- Distinguish self from inclusive cost.
- Cross-check process/container CPU for total utilization.
- Record an engine change as a change in measurement methodology.

For example, a stack dropping from 40% to 25% after switching engines does not prove code became faster. Sample sources, coverage, or stack attribution may have changed. Compare absolute figures and request performance under equivalent conditions.

Do not treat profiles as exact invocation counters for every method. A short call path may get few samples; missing frames must be evaluated alongside data volume and collection conditions.

## 7. Wallclock and JFR Duration Events Are Not One Single Metric

Wallclock profiles let you inspect call paths across execution/waiting time per supported mechanisms. JFR also provides many duration events for JVM or library operations. The existence of duration events does not automatically make them equivalent to a wallclock profile with identical coverage and context.

Example:

```text
Request 900 ms
├─ Logic execution CPU
├─ Connection wait
├─ Network/database wait
└─ Other runtime activity
```

To investigate 900 ms, you must know which portions the current source observes and which requests they link to. A CPU profile may not highlight waits; a thresholded wait event may omit short waits; a process-wide profile may include work from other requests.

Not seeing a type of event does not mean the corresponding time is zero. Document data source limits before using absence of data to rule out a hypothesis.

## 8. Allocation, Live Heap, and GC Must Be Distinguished

Three concepts:

| Data type | Question |
| --- | --- |
| Allocation/allocated memory | How many objects or bytes did code create during the observation window? |
| Live heap via profiling | Which tracked objects remain alive per the measurement? |
| GC/runtime metrics/events | How is the JVM reclaiming memory and what pressure exists? |

A native-event allocation path and a JFR-event path can differ in support, defaults, weighting, and metadata. Do not assume the same chart title means raw event counts on both sides carry identical semantics.

Allocated memory by definition includes objects that may already have been collected. Live heap is not total allocations, and a sampled heap profile is not a full heap dump. [Profile Types documentation](https://docs.datadoghq.com/profiler/profile_types/).

When a memory profile type is missing:

1. Verify JDK patch and SDK support.
2. Confirm whether the profile type is enabled or auto-disabled due to runtime limits.
3. Check engine/fallback specifically for that type.
4. Cross-check runtime metrics to avoid confusing “no profile” with “no memory pressure.”

Do not force-enable events disabled for compatibility limits solely to make a feature table match another host. Upgrading or picking a suitable collection path must go hand in hand with operational verification.

## 9. Separate Endpoint Profiling and Trace Correlation from Basic Profiles

Having CPU/allocations in the UI is one level of capability. Grouping by endpoint or navigating from a specific span to code is another level, requiring context and engine support.

Datadog lists specific prerequisites for tracing/profiling integration. Java endpoint profiling is documented as requiring the Datadog profiler engine and is not supported by JFR in the same way. Check the specific feature section rather than assuming it works just because data uploads. [Investigate Slow Traces or Endpoints](https://docs.datadoghq.com/profiler/connect_traces_and_profiles/).

Therefore, record three criteria separately:

```text
Do basic profiles arrive for the right process?
Is endpoint-level breakdown supported?
Does span/trace correlation work at the needed scope?
```

A process-wide profile in the right time window can contain many requests and background tasks. When opening from a trace, verify whether you are viewing data scoped to the span, span with children, or the entire time window/process; do not assume every frame came from that single request.

With custom spans, proper scope/context management remains necessary. Changing engines will not fix propagation bugs where actual work is never attached to the intended span.

## 10. Enable General Profiling First; Override Engines Only with Reason

Starting configuration in the Agent-based model:

```bash
DD_SERVICE=orders-api \
DD_ENV=dev \
DD_VERSION=1.4.0 \
DD_PROFILING_ENABLED=true \
DD_TRACE_AGENT_URL=http://127.0.0.1:8126 \
java -javaagent:/opt/datadog/dd-java-agent.jar \
  -jar /opt/orders/orders-api.jar
```

The loopback endpoint assumes the JVM can reach the Agent there. In containers or remote setups, use your actual topology. Commands still require compatibility verification before running.

The overall `DD_PROFILING_ENABLED` toggle and `DD_PROFILING_DDPROF_*` flags operate at different levels:

| Configuration group | Intent |
| --- | --- |
| Overall profiler toggle | Allows the Continuous Profiling pipeline to run |
| Enable/disable native engine | Controls the Datadog engine collection path in supported environments |
| Enable/disable native CPU/wall/allocation | Controls a specific collection type |
| JFR events/templates | Adjusts events on the corresponding JFR path |
| Upload URL/transport | Controls where data goes, not which samples are captured |

An engine flag cannot create native engine support on an unsupported OS. A flag disabling a native implementation also does not mean every data source for that topic is off if a fallback exists.

Choose settings from the documentation for your deployed SDK version. Do not copy every engine flag from a troubleshooting article and treat it as a minimal config.

## 11. Example: Switching Only the CPU Source for Diagnostics on Linux

In a Linux/SDK environment supporting the option, you can test the JFR CPU path using the system property documented by Datadog:

```bash
java \
  -javaagent:/opt/datadog/dd-java-agent.jar \
  -Ddd.service=orders-api \
  -Ddd.env=profiling-lab \
  -Ddd.version=1.4.0 \
  -Ddd.profiling.enabled=true \
  -Ddd.profiling.ddprof.cpu.enabled=false \
  -jar /opt/orders/orders-api.jar
```

This is a targeted diagnostic test, not a recommended config for every Linux JVM. The intent is replacing the native CPU path in a supported setup; do not claim the entire profiler is disabled or that all profile types switch sources identically.

Before and after the test, record:

```text
Unchanged SDK/JDK
Same workload type and rate
Restart/config-effective timestamp
Evidence of active CPU source
Remaining profile types
CPU/memory/latency and application errors
```

If you flip a flag and inspect an aggregated profile spanning both before and after, separating which data came from which run is hard. Use clear time windows or process identities for each run.

Flag names and engine scope are documented in Java profiler configuration/troubleshooting docs; verify support before using them in tests. [Java SDK Configuration Reference](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

## 12. Distinguish JFR Engine from Recording Files and JMC

A `.jfr` file is a recording artifact; by itself it does not prove all data inside came from the JFR CPU sampling engine. Within the profiler ecosystem, a recording can contain different event types, including Datadog-namespaced events when recorded via the corresponding path.

Example event names to distinguish when inspecting sources:

```text
jdk.ExecutionSample
Datadog-specific events in the recording when supported
Other JVM events enabled by the recording configuration
```

Do not judge the engine solely by file extension. Use metadata, event types, and runtime config together.

Standalone JFR can also be recorded via JDK tools or APIs and analyzed in JMC. It has its own lifecycle and settings. JDK recording configurations such as `default.jfc` and `profile.jfc` control captured events; the word “profile” here is not Datadog's Continuous Profiler toggle. [Flight Recorder Configurations documentation](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-configurations.html).

Do not start extra recordings with heavy event settings while Continuous Profiler is running without assessing impact. A diagnostic goal might warrant an extra recording, but know what it adds, how long it runs, and where it is stored.

## 13. Verify the Engine Through a Chain of Evidence

Do not rely on a single indicator such as an env var, filename, or seeing a flame graph.

| Evidence | What does it prove? | What does it not prove? |
| --- | --- | --- |
| Intended configuration | What the team intended to enable or select | That the JVM received it and initialized successfully |
| Runtime/startup logs | SDK saw the config and reported matching status | That upload and all profile types work |
| Profile metadata | Which process/version/time produced the data | Source of every event if metadata omits it |
| Event/profile types | Matching signals exist in the data | That all advanced features are available |
| Workload test | Expected code stacks and useful data appear | Representation of all production traffic |

A strong verification record includes applied config, runtime details, run timestamps, and specific profiles. When reporting a fallback, note which profile types were affected and any observed changes in coverage or quality.

In multi-instance environments, verify per OS/JDK/SDK group. A successful profile on a Linux instance does not substitute for verifying a Windows instance of the same service.

## 14. Deployment Differences Easy to Overlook

### Linux Containers on a Different Host OS

Identify the Linux VM/container where the JVM runs, its CPU/memory limits, and its filesystem/runtime policies. Do not use the desktop UI's OS to look up the engine matrix.

### Native Libraries and Runtime Directories

Engine mechanisms may need to create or read native libraries or runtime files in appropriate locations. If blocked, identify the exact path, user, and policy. Do not grant machine-wide privileges or disable host security policies just to silence an unexamined warning.

### Kernel Sampling and Fallback

A restriction on CPU sampling mechanisms can alter collection quality or method. Read the exact impact rather than lumping every warning under “profiling broken.”

### Trimmed Runtime Images

An application can run normally yet miss components needed for JFR or SDK paths. Compare actual images/JDKs rather than comparing only the application JAR.

### Upgrading JDK or SDK

Defaults and engine paths can change. Log upgrades as measurement changes, re-verify profile types, and establish new baselines if needed.

## 15. Cross-Platform Data Comparisons Have Clear Limits

Do not judge code faster simply because a laptop profile shows fewer allocation samples than production. Differences can stem from:

- Workload and payload sizes.
- Engine and sampling style.
- CPU architecture, cores/limits, and scheduler.
- JDK patch, GC, and warm-up/JIT.
- Event settings, thresholds, and recording duration.

Whenever possible, verify performance in an environment close to deployment using the same profile type. If cross-engine comparison is necessary, treat results as directional clues and pair them with normalized app/host metrics.

For example, the same pricing operation may show similar stacks on two platforms. That helps narrow down code to read. Yet shares of 30% and 45% do not prove the operation cost 50% more CPU, because denominators and measurements may differ.

Reports should state: “Both environments point to the pricing calculation path as worth investigating; resource differences must be confirmed under equivalent workloads and measurement sources.”

## 16. Choose Collection Paths from Operational Needs

| Context | Decision to consider |
| --- | --- |
| Linux service needing deep endpoint/latency analysis | Verify Datadog engine and prerequisites for target features |
| Windows or macOS development | Use supported path, accepting its corresponding profile-type matrix |
| Linux with native-engine issue | Inspect fallback and run controlled tests to isolate the issue |
| Investigating a specific JVM event | Review recording/event settings and appropriate JDK tools |
| Policy requires local-only data | Design a separate recording workflow; do not assume automatic upload |
| Migrating production to another platform | Re-evaluate profiling capabilities as part of migration |

Do not redesign an entire pipeline just because a feature is missing on a developer laptop when a valid path exists in deployment. Conversely, do not treat a platform limitation as minor if on-call incident response depends directly on that feature.

Distinguish “good enough for development,” “good enough for incident investigation,” and “meets production operational requirements” using verification tests rather than engine names.

## 17. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| Continuous Profiler and JFR are always mutually exclusive | SDK can use JFR within Datadog's profiling pipeline |
| Having `.jfr` definitely means only JFR CPU engine is used | File format and event sources are two different aspects |
| Profiling true means the native engine is running | Overall toggle must be cross-checked with runtime/engine evidence |
| Linux, Windows, and macOS share identical profile types | Check matrix by OS/JDK/SDK |
| Windows laptop running containers means JVM is Windows | Check the OS of the actual JVM environment |
| Enabling a native engine flag creates support on any OS | Configuration cannot override platform limitations |
| Switching CPU engine turns off all profiling | Inspect each collection type and fallback |
| Disabling a native live-heap implementation disables all live heap | Distinguish overall data-type flags from engine-specific flags |
| JFR wait events are identical to wallclock profiles | Coverage, thresholds, and context can differ |
| Having CPU profiles means endpoint profiling works too | Features have separate prerequisites |
| Missing specialized profile means upload is broken | That profile type may simply be unsupported |
| Comparing percentages across two engines measures code speed | Requires equivalent workloads and measurement sources |

## 18. Lab Exercise

Pick a test Java service that can run on a real platform. If two platforms are available, use the same business flow to compare; if only one is available, focus on verifying that environment's collection path.

Execute:

1. Record the JVM's OS/architecture, full JDK version, SDK, and Agent version.
2. Look up the engine matrix and profile types for this combination.
3. Enable profiling with general settings and run a bounded workload.
4. Collect runtime/log evidence, then locate profiles for the right process and test window.
5. Record which profile types actually exist and which capabilities remain unproven.
6. Try navigating from a span to a profile or inspecting endpoint breakdown if supported.
7. If there is a diagnostic reason on Linux, switch only the CPU path via supported options, restart, and re-verify.
8. Compare profiles alongside application metrics, noting any measurement-source differences.
9. Explain one fallback case and one platform-dependent missing-feature case.
10. Write selection criteria for collection paths in your team's deployment environment.

The exercise is complete when you can state clearly which product receives the data, which engine/source produced the signal being viewed, what limits the platform imposes, and which conclusions can safely be drawn from that profile.
