# Support Requirements by Language, Platform, and Version

Before enabling Continuous Profiler for a service, you must accurately answer: **is the combination of runtime, SDK, operating system, CPU architecture, and desired profile type supported?** Knowing that “Datadog supports Java” or “the application already has APM” is not enough to draw a conclusion.

This lesson belongs to the **Continuous Profiling** chapter of the Datadog module. Its goal is to evaluate profiler eligibility before deployment, distinguish platform limitations from configuration errors, and produce a verifiable support record.

The product milestones in this lesson were cross-checked against official documentation at the time of writing on **29/11/2026**. They serve as a starting point for lookup; whenever changing runtime, base image, SDK, or deployment platform, re-check the corresponding matrix.

## 1. “Supported” Is the Intersection of Multiple Conditions

A useful evaluation model:

```text
Can use the desired profiling capability
    =
Compatible language/runtime
    ∩ Compatible runtime version
    ∩ Compatible SDK/profiler version
    ∩ Compatible OS + CPU + native dependencies
    ∩ Compatible deployment mode and resources
    ∩ Supported profile type
    ∩ Working data ingestion path
```

If a condition has not been confirmed, mark it as **unverified**, do not automatically convert it to “supported.”

Hypothetical examples:

- A Java service has CPU profiles but no wall-time profile on the platform in use.
- A Node.js service runs normally but fails to load the profiler's native module in a new image.
- A Python application runs on a runtime too old for the installed SDK.
- A .NET container has an active tracer but does not meet resource conditions for the profiler to run.

These cases require different actions. Increasing tracing sampling does not fix a wrong-architecture binary; changing the time range does not add a profile type that does not exist on that platform.

## 2. Distinguish Four Version Layers

| Layer | Examples to record | Why it matters |
| --- | --- | --- |
| Runtime | JDK vendor + patch, CPython, Node, .NET runtime | Features and ABI depend on the exact runtime |
| SDK/profiler | Java tracer, ddtrace, dd-trace, ddprof | SDK version determines features and compatibility |
| Agent/collector | Agent version and profile ingestion path | Newer SDKs may have specific Agent requirements |
| OS/image/kernel | Distribution, libc, CPU, kernel | Native loaders and sampling mechanisms depend on the environment |

Profiler documentation distinguishes **minimum versions** from **feature-complete versions**. A minimum version only unlocks at least one capability; it does not mean all profile types or integrations are available. [Source: Language and Library Versions for Profiler Features](https://docs.datadoghq.com/profiler/enabling/supported_versions/).

Also distinguish compatibility from support lifecycle. A runtime may once have run with an older SDK, yet that SDK may be end-of-life. Do not read a historical minimum threshold as a runtime recommendation for new deployments.

In operational records, avoid standalone values like `Java 17`, `Linux`, or `latest`. They are not enough to reproduce the tested environment. Record patch, vendor, package version, and image digest or release identifier where available.

## 3. Orientation Matrix by Runtime

The table below helps select the right documentation branch; it does not replace checking the exact combination:

| Group | Guidance milestone in docs | Additional items to verify |
| --- | --- | --- |
| Java/JVM | Summary table lists JDK 8+; many features require newer JDKs | Vendor, patch, engine, and OS |
| Python | Must match runtime with the ddtrace branch in use | CPython version, wheel/native dependencies, and profile types |
| Go | One of the two latest Go major releases supported by Go | Library version and trace–profile integration |
| Ruby | Profiler table lists Ruby 2.5+; newer runtimes add features | Ruby VM type, native extensions, and platform |
| Node.js | Profiler threshold lists Node.js 18+ | dd-trace branch, ABI, and native build |
| .NET | Separate requirements for .NET Framework and modern .NET | OS, x64, runtime, SDK, and container resources |
| PHP | General threshold PHP 7.1+ | Linux 64-bit, build mode, and libc |
| C/C++/Rust | Native profiler path ddprof | Linux, architecture, kernel/perf, and symbols |

General thresholds must be read alongside feature matrices and per-language guides. Do not use this table to conclude an old runtime can install the latest SDK. [Source: profiler supported versions table](https://docs.datadoghq.com/profiler/enabling/supported_versions/), [profiler enabling guide](https://docs.datadoghq.com/profiler/enabling/).

For polyglot applications, evaluate each process/runtime individually. A single JVM process running Kotlin and Java does not have two independent profilers; a system running both JVM and Node.js has different native loader requirements.

## 4. Java: Vendor, Patch, and Profiling Engine All Matter

For Java, checking only the major version is not enough. Guides specify patch thresholds per JDK distribution; for instance, the Linux/OpenJDK branch lists 8u352+, 11.0.17+, and 17.0.5+ for those respective lines. [Source: Java profiler requirements](https://docs.datadoghq.com/profiler/enabling/?prog_lang=java#requirements).

“Running JDK 17” must therefore be expanded into actual vendor, patch, and build. An image keeping the same tag may have changed its patch or distribution.

The Java profiler also has two engines:

| Engine | Platforms in documentation | Evaluation implication |
| --- | --- | --- |
| Datadog Profiler | Linux | Has its own set of profile types, including wallclock |
| Java Flight Recorder | Windows, macOS, and Linux fallback | May have fewer profile types |

Java troubleshooting documentation notes that the Datadog Profiler wallclock engine is not available on Windows. Therefore, having CPU profiles on Windows does not prove you can enable the same wallclock analysis capabilities as on Linux. [Source: Java profiler engines](https://docs.datadoghq.com/profiler/profiler_troubleshooting/java/).

A Java check record should capture:

```text
Runtime family: JVM
JDK vendor:
JDK full version:
OS / CPU:
dd-java-agent version:
Actual loaded engine:
Needed profile types:
Observed profile types:
```

When the engine falls back, explicitly note the observed behavior. Fewer profile types is not necessarily an upload error; the process may simply be using a different engine than originally assumed.

## 5. JVM and Native Image Are Two Different Cases

Applications written in Java or Kotlin can run on the JVM or be compiled into a native image. Do not infer native-image support requirements from a successful test on the JVM.

Current documentation lists GraalVM native-image profiler support as Preview, using JFR-based profiling and lacking wallclock/live heap on that branch. [Source: GraalVM Native Image profiler](https://docs.datadoghq.com/profiler/enabling/?prog_lang=java#limitations).

In a migration plan from JVM to native image, keep two separate columns:

| Capability to preserve | Current JVM | Planned native image |
| --- | --- | --- |
| CPU profile | Record evidence | Check build/runtime combination |
| Allocations | Record evidence | Check profile type and config |
| Wall-time investigation | Record evidence | Check published limitations |
| Live heap | Record evidence | Check published limitations |
| Trace–profile correlation | Record evidence | Verify specifically with exact version |

Do not fill “same as JVM” in the native image column without evidence. For Preview features, the record should preserve that status along with evaluation results on your own application's workload.

## 6. Python: Prioritize the SDK Matrix in Use

An important example of intersecting conditions is Python. Datadog's current compatibility page lists the `ddtrace >=4,<5` branch with CPython 3.9+ and Agent minimum 7.63.0. Those are requirements of that SDK branch, which must be applied alongside profile type requirements. [Source: Python Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/python/).

Accordingly, seeing an older Python threshold in a general profiler summary table is not enough to conclude you can install the newest `ddtrace` on that runtime.

The evaluation process should be:

1. Identify the Python implementation and actual version.
2. Identify the `ddtrace` branch and version in use.
3. Check the runtime–SDK and Agent pairing.
4. Check the required profile types.
5. Verify native packages compatible with OS/CPU/image.

Profiling capabilities also have individual conditions. Profile Types documentation distinguishes CPU, wall time, allocations, and live heap; several types have different runtime/platform requirements. [Source: Profile Types](https://docs.datadoghq.com/profiler/profile_types/?tab=python).

If profiles do not appear, minimum diagnostic data should include OS, runtime type/version/vendor, and appropriate debug evidence. [Source: Python Profiler Troubleshooting](https://docs.datadoghq.com/profiler/profiler_troubleshooting/python/).

Do not treat a successful library import as confirmation of the profiler. Verify that the sampler/collector loaded and that a profile from the process reached the right service in Datadog.

## 7. Node.js: Check ABI and Native Artifacts

Beyond the Node.js major version, the profiler depends on native components matching the platform, CPU architecture, and Node ABI.

Troubleshooting documentation highlights two distinct error groups:

| Error group | Typical symptom | Verification direction |
| --- | --- | --- |
| Native build not found | No binary matching runtime/ABI/platform/arch | Check package and actual ABI |
| Found but failed to load | Mismatched dynamic loader or symbols | Check libc/native dependencies/image |

Bundlers also have specific requirements for the SDK and profiler. Having a package in the dependency tree does not guarantee native artifacts are packaged and present in the final image. [Source: Node.js Profiler Troubleshooting](https://docs.datadoghq.com/profiler/profiler_troubleshooting/nodejs/).

A hypothetical scenario: building dependencies on an x64 development machine and copying `node_modules` directly into an ARM64 image. Unchanged JavaScript source does not prove the native profiler remains compatible.

In your record, store:

```text
Node version:
Node ABI:
dd-trace version:
OS + libc:
CPU architecture:
Bundler and how native assets are preserved:
Actual tested image:
```

Do not resolve an ABI mismatch by renaming binary files. Use the proper artifact set for a supported combination.

## 8. Ruby and PHP: Build Mode and Native Extensions

For Ruby, distinguish the Ruby VM. Profiler guidance does not support JRuby or TruffleRuby in the documented Ruby profiler branch; listed Linux platforms include GNU libc and musl on x86-64/aarch64. [Source: Ruby profiler requirements](https://docs.datadoghq.com/profiler/enabling/?prog_lang=ruby#requirements).

Gem installation may involve compiling native extensions. In minimal build environments, verify that the extension is actually built and loaded rather than only checking that the gem appears in the lockfile.

Ruby troubleshooting also covers scenarios involving compilers, native gems, signals, and short-lived workers. These show that “right Ruby version” is only part of compatibility. [Source: Ruby Profiler Troubleshooting](https://docs.datadoghq.com/profiler/profiler_troubleshooting/ruby/).

For PHP, documentation specifies 64-bit Linux; ZTS has distinct SDK conditions and debug builds are unsupported. [Source: PHP profiler requirements](https://docs.datadoghq.com/profiler/enabling/?prog_lang=php#requirements).

A PHP check record should also note the SAPI and where extensions are loaded. PHP CLI and PHP-FPM may read different configurations; an extension appearing in CLI does not prove the web application workers loaded it.

For both Ruby and PHP, record both the build image and runtime image. A native extension compiled in one environment is not guaranteed to work in the other.

## 9. Go: Runtime Window and Feature Integration Versions

The Go profiler must be evaluated against the currently supported version window rather than keeping an outdated list of major versions. Current guidance requires one of the two latest Go major releases; Trace to Profiling and Endpoint Profiling integrations have separate library version thresholds. [Source: Go profiler requirements](https://docs.datadoghq.com/profiler/enabling/?prog_lang=go#requirements).

For Go applications, verify:

- Go version used to build.
- Profiling/tracing library version.
- `GOOS`/`GOARCH` of the final binary.
- Enabled profile types.
- Support for linking profiles with traces/endpoints if required.

A successfully uploaded CPU profile is not enough to confirm endpoint attribution or trace code hotspots are working.

If the service is a worker or batch job, verify lifetime, recording interval, and shutdown behavior. A process that exits before producing a useful profile should be evaluated in terms of application lifecycle, not immediately classified as an unsupported runtime error.

Verification should be performed with a production-like built binary, not only with `go run` or a local example on a developer machine.

## 10. .NET: Runtime, Architecture, and Container Resources

In the .NET branch, distinguish .NET Framework on Windows from modern .NET and their respective platforms. Current profiler guidance describes 64-bit applications and does not support ARM64 for this Continuous Profiler. [Source: .NET profiler requirements](https://docs.datadoghq.com/profiler/enabling/?prog_lang=dot_net#requirements).

Do not assume the profiler supports ARM64 just because the .NET application or APM runs on ARM64.

Beyond loading the native profiler properly, containers also have resource constraints. Troubleshooting docs describe mechanisms that avoid starting the profiler in containers with too little CPU and list related thresholds/configurations. Check actual quota, not just node core counts. [Source: .NET Profiler — Linux Containers](https://docs.datadoghq.com/profiler/profiler_troubleshooting/dotnet/#linux-containers).

Feature versions also vary. Live heap, allocation, lock contention, and trace–profile integration do not necessarily arrive at the same SDK/runtime threshold.

A .NET evaluation should include:

| Field | Evidence to keep |
| --- | --- |
| Runtime | Framework or modern .NET, full version |
| Process | 64-bit and actual architecture |
| Hosting | IIS, service, container, or other type |
| SDK/native profiler | Version and actual loading path |
| Resource | CPU quota, memory, and number of profiled processes |
| Feature | Profile types and correlation needed |

If the profiler does not start due to resource conditions, do not simply bypass the threshold with a flag and call support complete. Re-measure overhead and operational behavior on the target workload.

## 11. C/C++/Rust: Native Profiler Is a Separate Track

For native applications, Datadog provides `ddprof`, described as a native profiler for Linux. [Source: DataDog/ddprof](https://github.com/DataDog/ddprof).

This track requires evaluating the binary, OS/CPU, sampling permissions/mechanisms, and symbol information. There is no managed runtime like the JVM or CLR from which to infer requirements in the same way as Java/.NET.

Current guidance lists `ddprof` in Preview, on Linux glibc or musl with amd64/arm64. It relies on OS mechanisms and has kernel `perf` requirements. [Source: native profiler requirements](https://docs.datadoghq.com/profiler/enabling/?prog_lang=rust#requirements).

Two outcome levels must be distinguished:

- Collecting and sending CPU samples.
- Decoding samples into readable function names/stacks useful for investigation.

Binaries with stripped symbols can make data hard to read even when the upload path works. Therefore, record how symbols are preserved or supplied for the exact build, along with version/build IDs.

Do not alter cluster-wide kernel settings or capabilities over a generic “no profiles visible” error. First identify the exact profiler requirement, the blocked mechanism, and the minimal scope of change needed.

## 12. Containers, Kubernetes, and Serverless Are Not One Uniform Group

A container only packages a process; it does not eliminate constraints of the host kernel, CPU architecture, libc, or resource limits.

Examples of changes requiring re-evaluation:

| Deployment change | Why it can affect the profiler |
| --- | --- |
| Debian-based → Alpine-based | Different glibc/musl and native dependencies |
| amd64 → arm64 | Requires matching artifacts and features |
| Long-lived VM → short-lived worker | Different lifetime and upload opportunities |
| Single process → multiple workers | Each process has its own lifecycle and cost |
| Kubernetes node → serverless mode | Required host/process mechanisms may be unavailable |

Do not conclude all serverless platforms are unsupported or all are supported. Current documentation lists Preview for certain Python/Node.js platforms, while many other language branches have specific serverless limitations. You must check the exact language, service, and deployment mode. [Source: language-specific requirements](https://docs.datadoghq.com/profiler/enabling/).

Preview status also does not imply all APM/profiler features are complete. The record must specify which features are being evaluated and the confirming source.

For managed containers or PaaS platforms, check how the SDK is loaded and whether the application is permitted to access required system mechanisms. Simply seeing “Linux” in platform specs is not enough to decide.

## 13. Full-Host Profiler Does Not Replace the SDK Profiler Matrix

Datadog also offers the Full-Host Profiler, currently in Preview, which collects CPU profiles of host processes using eBPF. Current setup guidance requires Kubernetes/Linux, kernel 5.10+, amd64/arm64, and a host-level DaemonSet. Some serverless or Kubernetes modes that disallow running that kind of DaemonSet are not supported in this Preview. [Source: Enabling the Full-Host Profiler](https://docs.datadoghq.com/profiler/enabling/full_host/).

This is a different deployment path from enabling the profiler inside each application's SDK.

Comparison for planning:

| Question | SDK/application profiler | Full-host approach |
| --- | --- | --- |
| Scope | Configured process/runtime | Host/processes in supported environments |
| Primary requirements | Runtime, SDK, native component, features | Kernel, architecture, privileges, and host deployment mode |
| Capabilities to confirm | CPU, allocations, heap, wall time, correlation | Published feature set for full-host |
| Conclusion to avoid | If APM runs then full profiler works | Seeing CPU for all processes means all profile types exist |

If the need is live heap for a specific runtime, do not pick full-host simply because it supports multiple languages at the CPU level. Start from the investigation question and verify the capabilities of the corresponding collection path.

## 14. Choose Profile Types Before Assessing Eligibility

Common investigation questions and the data typically needed:

| Question | Data to inspect |
| --- | --- |
| Which functions consume CPU? | CPU profile |
| Where is wait time spent? | Appropriate wall-time, block, or lock data |
| Which code creates many objects? | Allocations/allocated memory |
| Which objects remain alive? | Live heap or memory investigation mechanisms |
| Which endpoint consumes resources? | Endpoint profiling/correlation |
| Which hotspot relates to a slow request? | Trace–profile integration |

Profile types have distinct meanings: CPU time excludes all wait times; allocations do not equal live memory; wall time includes both running and waiting according to the corresponding mechanism. [Source: Profile Types](https://docs.datadoghq.com/profiler/profile_types/).

Do not use “there is a flame graph” as the criterion for passing every requirement. Explicitly record the profile type, unit, and filter being inspected.

A hypothetical example: a Java team needs to investigate I/O wait latency on Windows. Having a CPU profile is good evidence of CPU collection, but it does not answer the initial question. The proper conclusion is that the needed capability is limited or requires a complementary observation method.

## 15. Build a Compatibility Profile for a Service

Use the template below before rolling out broadly:

```text
Service:
Environment:
Application version/build:
Documentation check date:

Language/runtime:
Runtime implementation/vendor:
Full runtime version:
SDK/profiler version:
Agent/collector version:

OS/base image:
libc and version if relevant:
CPU architecture:
Kernel if relevant:
Process/container resource limits:
Deployment mode:

Expected profiler/engine:
Required profile types:
Required trace/endpoint correlation:
GA/Preview/limitation status:

Confirming source:
Satisfied conditions:
Unverified conditions:
Actual profile evidence:
Owner:
Items to re-check on upgrade:
```

Do not fill irrelevant fields by guessing. For example, in a case using JFR, `ddprof` native kernel `perf` requirements are not a universal rule to apply to every process.

A way to classify outcomes:

| Outcome | Meaning |
| --- | --- |
| Eligible and verified | Matrix matches, profiler loads, and desired data arrives |
| Eligible per docs, untested | Needs a test in the actual environment |
| Feature-limited | Part of the goal is met; the rest is unsupported |
| Preview requiring evaluation | Feature is in Preview and scope must be recorded |
| Incompatible current combination | A specific condition is unsupported |

These statuses help operations teams make decisions without equating “no data” with “the product does not support the language.”

## 16. Minimum Verification Test

Test only within environments you are permitted to change. This lesson focuses on compatibility and does not replace detailed per-language setup instructions.

### Step 1 — Capture Info from the Exact Process

Use appropriate tools inside the exact image or machine running the application. Example inspection commands:

```text
java -version
dotnet --info
node -p "JSON.stringify({version:process.version,arch:process.arch,platform:process.platform,abi:process.versions.modules})"
ruby -v
php -v
go version
```

Choose the command for the runtime under evaluation. Information from a developer laptop does not replace deployed process information.

### Step 2 — Verify Packages and Native Components

Check the SDK version actually loaded, not only the version declared in a dependency file. For native binaries, verify the artifact exists in the final image and matches the architecture.

### Step 3 — Enable the Appropriate Profiler for One Service

Apply configuration from the guide for the selected runtime. Record `service`/`env`/`version`, engine, and profile types clearly. Do not reuse the exact same set of environment variables across every language without cross-checking.

### Step 4 — Generate an Identifiable Workload

Use a lab workload long enough to allow recording and uploading profiles. Generate activity matching the profile type being verified: CPU work for CPU profiles, allocations for allocations, or wait operations for supported off-CPU data.

A nearly idle process may not produce useful evidence for the test question. Do not arbitrarily raise sampling rates before confirming the workload actually runs.

### Step 5 — Distinguish Load, Collect, and Send

Record evidence at three boundaries:

| Boundary | Question |
| --- | --- |
| Profiler load | Did the native library/engine initialize? |
| Data collection | Are the expected profile types and samples present? |
| Data delivery | Did data reach the right `service`/`env`/`version` in Datadog? |

A successful HTTP profile upload request does not verify clean symbols or all profile types. An upload error also does not prove the runtime is unsupported.

### Step 6 — Assess Impact and Save Results

Compare CPU, memory, latency, and application errors under the same before/after conditions. Acceptable overhead limits must be defined by the workload and operations team; do not apply one percentage across all runtimes.

Save a sample profile, timestamp, configuration, and any still-unverified conditions. Restore the lab configuration after testing if that is the expected state.

## 17. Diagnose by Layer of Missing Condition

| Symptom | What to check first |
| --- | --- |
| Tracer works, profiler missing | Is the profiler enabled and is the feature supported on this combination? |
| Failed to load native module | CPU, ABI, libc, artifact, and bundling |
| CPU present but wall time missing | Profile type and engine/OS |
| Profiles exist but function names hard to read | Symbols/source mapping for the exact build |
| Data only appears on dev machine | Do image/runtime/deployment differ? |
| Short-lived worker has no profiles | Lifecycle, shutdown, and upload interval |
| .NET container does not start profiler | CPU quota and startup conditions |
| Profiler lost after runtime upgrade | SDK–runtime pairing, ABI, and release support |
| Profiles exist but do not link to traces | Thresholds and requirements for trace–profile integration |
| Not visible in UI | Upload, site, `service`/`env`/`version`, and time range |

A useful report states the exact condition, such as “native module does not match Node ABI in the new image,” rather than “Node.js profiler does not support containers.”

When summary documentation and detailed guides appear to differ, prioritize checking the specific runtime/SDK/feature branch and record any unclear points. Do not pick a lower threshold simply because it makes a checklist appear to pass.

## 18. Self-Assessment Across Three Scenarios

**Scenario A:** A Python service has a runtime that meets an older minimum line in the profiler summary table, but does not match the installed `ddtrace`. The conclusion must state that the runtime–SDK pairing is incompatible along with the SDK branch's Agent requirement; do not simply write “Python is supported.”

**Scenario B:** A Java service has CPU profiles on Windows, but the team needs the wallclock engine as in Linux environments. The conclusion must separate verified capabilities from capabilities requiring another path.

**Scenario C:** A native application runs on Linux/ARM64 and uploads profiles successfully, yet the binary is stripped so function names are missing. Load/upload paths have evidence, while symbolization quality needs attention.

You have met the lesson objective when you can turn “is the profiler supported?” into a concrete conclusion covering runtime, SDK, platform, features, and evidence. That conclusion is the basis for rolling out Continuous Profiling in a controlled way and using the collected data for real performance investigations.
