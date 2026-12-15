# Inventorying Source JDKs, Application Components, and Target Environments for an Upgrade

A JDK upgrade is not just replacing the `java` executable. An application is often compiled with one JDK, tested on another, run inside a container with its own runtime, and dependent on many components such as frameworks, drivers, agents, native libraries, operations scripts, and the operating system. If you only inspect source code or a single developer machine, many dependency points can still be missed.

This lesson belongs to the **Upgrade Impact** chapter of the **JAVA_VERSION_JAVA25** module. Its goal is to build an auditable inventory across the entire path from source to production: which JDKs are in use, which components depend on the runtime, which environments need upgrading, who owns each item, where compatibility evidence lives, and what must be addressed before switching over.

**Temporal scope:** this content was compiled on 27-11-2026. According to the Oracle download page, JDK 27 is the latest release, while JDK 25 is the latest LTS release. That does not automatically dictate the target JDK for every organization: decisions must be based on support policy, vendor, update cadence, deployment platform, and operational requirements. Record the full version string of each runtime rather than writing only “Java 25” or “JDK 27”.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the JDKs used by developers, build tools, compilers, test runners, and production runtimes.
2. Record the vendor, distribution, full build, CPU architecture, and operating system of each environment.
3. Compile a list of applications, services, batch jobs, tools, and dependencies that require upgrading.
4. Identify source/bytecode targets, preview APIs, module paths, and JVM flags in use.
5. Check dependencies on JDK-internal APIs, deprecated APIs, native access, and Java agents.
6. Inventory database drivers, TLS, crypto providers, native libraries, and external services.
7. Build an environment matrix covering development, CI, test, staging, production, and disaster recovery.
8. Use `java`, `jcmd`, `jdeps`, `jdeprscan`, and `jnativescan` to collect evidence.
9. Assess risk by impact, likelihood, and deployment scope.
10. Create an upgrade, testing, rollout, and rollback plan grounded in a real inventory.

## 2. Defining the Exact Upgrade Scope

Before collecting data, determine which systems fall within the upgrade scope. A single system may have multiple Java processes, each with its own deployment lifecycle.

Minimum scope to review:

- Web/API applications and each microservice.
- Workers, message consumers, schedulers, and batch jobs.
- Data migration tools, database migration tools, and command-line utilities.
- Build agents, CI runners, test runners, and artifact-building tools.
- Application servers, servlet containers, or integration platforms.
- Monitoring, APM, profiler, coverage agents, and security agents running inside the JVM.
- Startup scripts, administrative scripts, cron jobs, and maintenance tasks.
- Tools that package custom runtimes, such as custom images built with `jlink`.
- Auxiliary Java processes running in sidecar containers or management platforms.

Do not lump multiple services into a single “backend” row. Each artifact or process may use a different JDK, JVM flags, libraries, and environment.

### 2.1. Distinguishing Six Version Layers

| Layer | What to Record | Why It Matters |
|---|---|---|
| Developer JDK | JDK in the developer's IDE and terminal | Determines compiler, language server, and ability to run tools |
| Build JDK | JDK running Maven, Gradle, Ant, or build scripts | Plugins and annotation processors may depend on the JDK |
| Compiler/toolchain JDK | JDK that actually executes `javac` | May differ from the JDK running the build daemon |
| Compile target | `--release` value or equivalent configuration | Determines target Java APIs and bytecode |
| Test JDK | JDK running unit, integration, test forks, and benchmarks | Test plugins can launch separate JVMs |
| Production runtime | JDK on servers, VMs, or containers | This is the execution environment users rely on |

For example, a project might be built with JDK 25, use `--release 21`, run tests on JDK 25, and deploy on JDK 21. Those are four distinct pieces of information. Recording a single field `javaVersion=25` will not accurately represent that configuration.

### 2.2. Distinguishing Source Version and Runtime Version

With `javac`, prefer `--release` to pin the language, Java SE APIs, and bytecode target:

```bash
javac --release 25 -d out src/main/java/example/Main.java
```

Do not mix `--release` with `-source` or `-target`. If using preview features, explicitly record the JDK release that introduced the preview and the corresponding compile/runtime flags. Preview APIs are tied to a specific release; do not assume preview class files from an older JDK can run on a newer JDK.

## 3. Selecting the Target JDK and Comparison Baseline

The inventory must record both the current runtime and the target runtime. Do not simply write “upgrade to the latest Java”.

Questions to settle:

- Is the target JDK 25 LTS, a newer feature release, or a specific vendor distribution?
- Does the organization need long-term support, a fast update cadence, or alignment with a cloud platform?
- Does the vendor provide builds for the operating systems and CPU architectures in use?
- Are commercial support commitments, security updates, and support timelines suitable?
- Do developer, CI, and production environments need to share the same vendor?
- Does the artifact need to run across multiple runtimes or multiple vendors?
- Do container base images, application servers, and native libraries support the target JDK?

### 3.1. Recording Vendor and Full Build

Do not treat JDK distributions as identical just because they share the same Java SE version. Record:

- Vendor/distribution and download source.
- Full version string, build number, and update level.
- Full runtime image or custom image.
- CPU architecture, such as x86-64 or AArch64.
- Runtime type: HotSpot or another JVM implementation.
- Modules included in or excluded from a custom runtime.
- Security update policy and the person responsible for applying updates.

As of 27-11-2026, the Oracle Downloads page lists JDK 27 as the latest release and JDK 25 as the latest LTS release. The JDK 25 consolidated release notes also list BPR `25.0.5.1.1` with changes dated 24-11-2026. Therefore, the upgrade report must save the `java --version` output of the exact installed artifact, rather than recording only the major number or copying a label from a download page as the full build string.

### 3.2. Baseline and Target Comparison Table

| Attribute | Baseline | Target | Evidence |
|---|---|---|---|
| Vendor | Current vendor | Planned vendor | `java --version` |
| Full version/build | Full string | Full string | `java --version`, release notes |
| JDK role | Build/runtime/test | Build/runtime/test | Toolchain and deployment config |
| Compile target | Current `--release` | Planned `--release` | Build configuration |
| OS/architecture | Current platform | Supported platform | Host/container metadata |
| JVM options | Running flags | Reviewed flags | `jcmd VM.flags` |
| Dependencies | Current versions | Confirmed versions | Dependency tree, vendor matrix |
| Native components | Agents and native libraries | Compatible versions | Native scan, runtime test |
| Support policy | Current policy | Target policy | Vendor support page |

## 4. Inventorying the JDK Running in Each Process

Collect data from actual running processes. Information from a developer's terminal may not match the runtime inside a container or service manager.

### 4.1. Identifying the Terminal and Build Agent JDK

Run on each developer machine and CI runner:

```bash
java --version
javac --version
```

On Linux/macOS, use `which java` and `which javac` to locate the executable paths. On Windows PowerShell, `Get-Command java` and `Get-Command javac` can help inspect the commands resolved from `PATH`.

Collect additional build configuration:

- `JAVA_HOME`.
- `PATH` and actual JDK paths.
- Maven/Gradle toolchain.
- JDK of the daemon or wrapper.
- JDK used to run annotation processors, code generators, and compiler plugins.
- JDK selected by the IDE for the project and for the build tool.

### 4.2. Identifying the Runtime of Running Processes

List JVMs on the machine:

```bash
jcmd -l
```

For each PID belonging to an application, collect:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> VM.system_properties
```

These commands help determine the runtime version, command line, JVM flags, and system properties of the process. Run them as a user with appropriate attach permissions and in the correct host/container namespace. Do not use PIDs taken from another machine or from the host when the process runs in a separate namespace invisible to the tool.

If a service is launched via systemd, Windows Service, Kubernetes, or a platform manager, also save the launcher/manifest configuration because it shows the actual JDK path and environment variables.

### 4.3. Recording Runtime Properties

Information to include in the record:

- `java.home`, `java.version`, `java.vendor`, `java.vm.name`.
- `os.name`, `os.version`, `os.arch`.
- `user.language`, `user.country`, `user.timezone`.
- `file.encoding`, `native.encoding`, `stdin.encoding`, `stdout.encoding`, `stderr.encoding` if present.
- `java.library.path`.
- `java.class.path`, module path, and module options.
- Heap min/max, collector, and GC options.
- JFR, heap dump, error log, and diagnostic options.
- Environment variables passed into the JVM by the launcher.

Do not store secrets, passwords, tokens, or sensitive values in the report. For system properties and command lines, redact credentials before sharing.

## 5. Inventorying Application Components

For each application, divide components into independently verifiable groups.

| Group | Components to List | Examples |
|---|---|---|
| Application artifact | JAR/WAR/EAR, executable image | API service, batch worker |
| Framework | Framework and runtime container | Web framework, dependency injection, persistence |
| Runtime libraries | Direct and transitive libraries | JSON, logging, validation, HTTP client |
| Database | JDBC driver, pool, migration tool | PostgreSQL driver, connection pool |
| Messaging | Client and serialization library | Kafka, AMQP, messaging client |
| Security | TLS, crypto, authentication, SSO | Provider, keystore, token client |
| Native integration | JNI, FFM, native library | Compression, image, database client |
| JVM agents | Agents attached to the JVM | APM, profiler, coverage, security |
| Build/test | Compiler plugin, test engine, generator | Maven/Gradle plugin, JUnit, Mockito |
| Operations | Scripts, CLI, monitoring tools | Backup, diagnostics, deployment utility |

### 5.1. Capturing the Dependency Tree

With Maven:

```bash
mvn dependency:tree
mvn help:effective-pom
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew buildEnvironment
```

Capture the dependency tree for every relevant module and configuration. `runtimeClasspath` does not include all dependencies used in tests, build plugins, or annotation processors. Save compile, runtime, test, annotation processor, and plugin dependencies separately when they are used.

For directly downloaded artifacts or internal libraries, record the version, checksum, publishing source, owner, and update source. Dependencies without a clear version or without an active maintainer must be flagged for early remediation.

### 5.2. Versions That Must Be Checked

- Frameworks supporting the target JDK.
- Application servers or servlet containers supporting the target runtime.
- Build tools and plugins that run on the JDK used for building.
- Test frameworks and mock/instrumentation libraries compatible with the new bytecode.
- Annotation processors, code generators, and compiler plugins.
- JDBC drivers and database connection pools.
- Logging backends, JSON/XML parsers, and HTTP clients.
- APM, tracing, profiler, and security agents.
- Native libraries and their Java wrappers.

Do not conclude a dependency is compatible simply because it compiles. Check vendor release notes, compatibility matrices, and real tests on the exact OS/architecture.

## 6. Inventorying Source Code, APIs, and Modules

Classify the parts of source code that depend directly on the JDK version.

### 6.1. Source Level, API Target, and Bytecode

Record for each module:

- JDK used to compile.
- `--release` or source compatibility configuration.
- Bytecode target.
- Module descriptor and module path.
- Multi-release JAR if present.
- Preview features or incubator modules.
- Compiler warnings and deprecated APIs.

With Java 25, several features have become stable API/language features, such as Module Import Declarations, Compact Source Files and Instance Main Methods, Flexible Constructor Bodies, Key Derivation API, AOT cache, and JFR Method Timing/Tracing. Other features remain in preview in JDK 25, such as Structured Concurrency and Stable Values. During inventory, explicitly record which preview APIs the source uses, which JEP applies, and whether `--enable-preview` appears in compile, test, or runtime.

Do not treat `--enable-preview` as a generic configuration flag that can be kept unchanged across multiple JDKs. Previews are tied to a specific release; source must be evaluated and recompiled for the target JDK.

### 6.2. JDK Internal APIs and Encapsulation

Check code or libraries that use JDK-internal packages, reflective access to implementation details, or module-opening flags.

Signals to collect:

- Imports from `sun.*`, `com.sun.*`, or internal packages.
- `--add-exports`, `--add-opens`, `--add-reads`.
- Reflection accessing non-public fields/methods.
- `Unsafe`, `VarHandle`, JNI, or FFM.
- Bytecode instrumentation and class transformation.
- Module path configuration, automatic modules, and unnamed modules.

Existing module-opening flags must be recorded along with the reason, opened module, consumer, and removal deadline. Treat an access-widening flag as a dependency to be resolved, not evidence that the library is compatible long-term.

### 6.3. Dependency Analysis Tools

`jdeps` can analyze package/class dependencies and detect references to JDK-internal APIs:

```bash
jdeps --multi-release 25 --jdk-internals -R --class-path "lib/*" app.jar
```

Module dependencies can be inspected with:

```bash
jdeps --multi-release 25 --list-deps --recursive --class-path "lib/*" app.jar
```

For multi-release JARs, set `--multi-release` to the release under evaluation so the right selected class versions are analyzed. Depending on the OS, the classpath separator is `;` on Windows and `:` on Linux/macOS.

Use `jdeprscan` to find deprecated APIs in bytecode:

```bash
jdeprscan --for-removal --class-path "lib/*" app.jar
```

You can list APIs marked for removal in Java 25 using:

```bash
jdeprscan --release 25 --list --for-removal
```

These commands help prioritize high-risk APIs. Static analysis results cannot detect all calls via reflection, dynamic class generation, external configuration, or code loaded after process startup. Combine them with runtime tests and logs.

## 7. Inventorying JNI, FFM, Native Libraries, and Java Agents

This group is easily overlooked because it does not appear in a standard Java dependency tree.

### 7.1. Native Access

List:

- JARs containing `native` method declarations.
- JNI libraries loaded via `System.load` or `System.loadLibrary`.
- Libraries using the Foreign Function & Memory API.
- Native `.so`, `.dll`, and `.dylib` libraries.
- Libraries loaded indirectly by drivers, compression, image, or crypto providers.
- Modules or classpath entries requiring native access permission.
- Binary versions per OS and CPU architecture.

From JDK 24 onward, warnings are emitted for native access operations via JNI/FFM to prepare for stricter restrictions. JDK 25 supports `--enable-native-access` to grant permission per module and `--illegal-native-access` to control how ungranted access is handled.

### 7.2. Scanning for Native Access

Use `jnativescan` to find restricted methods and native declarations in JARs:

```bash
jnativescan --class-path "app.jar:lib/*" --release 25
jnativescan --class-path "app.jar:lib/*" --release 25 --print-native-access
```

On Windows, replace `:` with `;` in the class path. If the application uses the module path, pass the appropriate `--module-path` and `--add-modules` configuration to scan the module graph accurately.

After identifying modules that require native access, test running in staging in strict mode:

```bash
java --illegal-native-access=deny \
     --enable-native-access=com.example.nativebridge \
     -jar app.jar
```

The module name in the example is illustrative only. Replace it with a scanned and confirmed module. For code on the classpath, `ALL-UNNAMED` can be used in tests, but narrow permissions to specific modules whenever possible. Do not grant broad permissions just to silence warnings.

### 7.3. Java Agents and Instrumentation

Record all agents in startup configurations:

- `-javaagent`.
- `-agentlib`.
- `-agentpath`.
- Agents attached to the JVM after the process is already running.
- Agents provided by APM, profiler, test coverage, mocking frameworks, or security products.

JEP 451 introduced warnings for dynamically loading agents into a running JVM. Therefore, the inventory must distinguish agents loaded at startup from agents attached later. Check the agent vendor's release notes and policies for the target JDK; verify that attach/diagnostics procedures continue to work under the approved configuration.

### 7.4. Native Acceptance Questions

- Do all native libraries have binaries for the target architecture?
- Are there dependencies on specific glibc/musl or system libraries?
- Has native access been granted to the exact required modules?
- Are there any native access warnings when running integration tests?
- Does the agent support the new JDK version and bytecode?
- Is dynamic attach occurring in production?
- Can the application run in strict native access mode in staging?

## 8. Inventorying JVM Options and Startup Configurations

Collect all JVM flags from command lines, environment variables, service managers, container manifests, and scripts.

### 8.1. Option Groups to Record

| Group | Attributes to Record |
|---|---|
| Heap | `-Xms`, `-Xmx`, `MaxRAMPercentage` |
| Garbage collector | Collector, region/heap tuning, pause goal |
| Thread/CPU | `ActiveProcessorCount`, stack size, thread limit |
| Class/module | Module path, `--add-modules`, `--add-opens`, `--add-exports` |
| Preview | `--enable-preview`, incubator module |
| Native | `--enable-native-access`, `--illegal-native-access` |
| Agents | `-javaagent`, `-agentlib`, `-agentpath` |
| Security/TLS | Truststore, keystore, provider, TLS properties |
| Locale/encoding | Locale, timezone, charset, and stream encoding |
| Diagnostics | JFR, GC log, heap dump, fatal error log |
| Startup | CDS/AOT cache, classpath, launcher arguments |

### 8.2. Checking Ignored or Invalid Options

Run the application on the target JDK and capture all stderr/stdout during startup. Look for:

- Warnings about deprecated or obsolete VM options.
- Options that are no longer recognized.
- Options that no longer have any effect.
- Conflicts between flags.
- Changes in GC or runtime defaults.
- Missing modules or packages that are not exported/opened.
- Preview features that are not enabled or belong to the wrong release.

Do not copy the entire set of JVM flags verbatim from an old host to a new one. Every flag must have an owner, purpose, supporting evidence, and a keep/modify/remove decision.

### 8.3. Reviewing GC Configuration

Record the current collector, heap size, pause goal, log configuration, and operational metrics. When upgrading, compare throughput, latency, allocation rate, heap occupancy, pause time, and CPU under the same workload. Do not use a single GC count figure alone to decide which collector is better.

If the system uses a custom GC log parser, verify unified logging formatting and `-Xlog` configuration on the target runtime. Ensure logs are still written, rotated, and collected by the observability stack.

## 9. Inventorying Environments Requiring Upgrade

Not all environments share the same JDK. Build a matrix per stage and per process.

| Environment | Components to Inspect | Evidence |
|---|---|---|
| Developer workstation | JDK, IDE, language server, build tool | `java --version`, IDE project SDK |
| CI runner | Build JDK, Maven/Gradle, caches | Build logs and toolchain config |
| Test runner | Test JVM JDK, test forks, integration tests | Test process version and JVM args |
| Artifact builder | JDK, compiler, annotation processors | Build manifest and artifact metadata |
| Local container | Base image, runtime, native libraries | Image digest, OS/arch |
| QA/staging | Runtime, flags, secrets, certificates, monitoring | Deployment manifest and startup logs |
| Production | Runtime of each replica, node pool, container | Runtime inventory and process command line |
| Batch/scheduler | JDK of each job and script | Job definition, cron/service config |
| Disaster recovery | Image, JDK, secrets, and standby configuration | DR inventory and drill results |
| Operations | JDK of diagnostic tools, APM, and admin utilities | Tool versions and compatibility matrix |

### 9.1. Do Not Miss Jobs Running Outside the Main Service

Frequently missed components:

- Cron jobs that run only at night or month-end.
- Backup/restore and data migration scripts.
- Import/export utilities.
- Jobs generating reports or processing large files.
- Tools for signing, certificate inspection, and key rotation.
- Processes started on the same host outside the main deployment pipeline.
- JDKs embedded inside desktop applications or custom runtime images.

Build the list from schedulers, service managers, container registries, and monitoring systems; do not rely solely on a repository list.

## 10. Inventorying OS, CPU, Containers, and Resources

The JDK runtime and native dependencies depend on the execution platform.

### 10.1. OS and Architecture

For each environment, record:

- OS distribution and version.
- Kernel version.
- CPU architecture: x86-64, AArch64, or another supported architecture.
- CPU model and important instruction sets.
- libc/runtime dependencies of native libraries.
- Filesystem, mount options, and permissions.
- Temporary directory and disk space.
- Operating system CA bundle.
- Fonts and desktop subsystem if the application processes graphics/PDFs.

Check the JDK vendor's Certified System Configurations page or support matrix. Being able to download a JDK on an OS does not mean that platform is officially supported.

### 10.2. Containers and Orchestration

Record:

- Base image and image digest.
- JDK package or runtime image inside.
- glibc/musl and native packages.
- CPU requests/limits and memory requests/limits.
- Cgroup version and how the runtime observes CPU/memory.
- Read-only filesystem, user/group, and Linux capabilities.
- Mounts for truststore, keystore, timezone, and config.
- Startup probes, readiness probes, and liveness probes.
- Shutdown grace period and process termination signals.

Check JVM ergonomics when running under cgroup limits. The same `-Xmx` with different memory limits can produce different OOM outcomes or native memory pressure. Do not test only on a developer machine JVM and extrapolate to containers.

### 10.3. Native Memory and Headroom

Record separately:

- Heap max.
- Metaspace and compressed class space.
- Thread stacks.
- Code cache.
- Direct buffers.
- Native library allocations.
- Agent/profiler memory.
- Container RSS and memory limit.

A new runtime may change memory footprint or JIT/GC behavior. Leave headroom for native memory and bursts; do not set max heap equal to the entire container memory limit.

## 11. Inventorying External Systems and Integrations

A JDK upgrade can alter behavior at the boundary between the application and external systems.

### 11.1. Databases and Message Brokers

For each database/broker, record:

- Server version and protocol.
- JDBC/messaging driver.
- TLS mode, cipher suite, and certificate chain.
- Authentication mechanism.
- Connection pool.
- Serialization format.
- Timeout, retry, keep-alive, and failover behavior.
- Native client if any.

Test new connections, connection pool reuse, failover, transactions, large payloads, and shutdown.

### 11.2. TLS, Certificates, and Crypto Providers

The inventory must include:

- Truststore/keystore type and location.
- Certificate chain, CA, and expiration date.
- Crypto providers and provider order.
- PKCS#11/HSM integration.
- Negotiated TLS protocols/ciphers.
- Algorithm constraints and security properties.
- FIPS or compliance mode if applicable.
- Code for signing, signature verification, and key derivation.

Run handshake tests against every critical endpoint. An application starting up does not prove every certificate, provider, or HSM operation works.

### 11.3. HTTP, DNS, and External Systems

Record dependencies on:

- REST/SOAP endpoints.
- Proxies and outbound gateways.
- DNS resolvers and hosts mappings.
- LDAP/identity providers.
- Object storage and file servers.
- SMTP, webhooks, and signing services.
- API gateways, service meshes, and load balancers.

Test timeouts, DNS resolution, proxy authentication, TLS handshakes, redirects, and connection reuse on the target runtime.

## 12. Inventorying Locale, Timezone, and Encoding

This group can cause behavioral incompatibilities even when source code does not change.

### 12.1. Charset

Java SE's default charset has been UTF-8 since JDK 18. When upgrading from an older runtime, inspect every place that reads/writes files, CSVs, text protocols, logs, stdin/stdout, and external system integrations.

In JDK 25, standard streams can use separate charsets via `stdin.encoding`, `stdout.encoding`, and `stderr.encoding`; they do not necessarily match `file.encoding` or `Charset.defaultCharset()`.

Specify the charset explicitly at data boundaries instead of relying on defaults. Test files containing Vietnamese text, characters outside the BMP, BOMs, newlines, and data produced by Windows/Linux systems.

### 12.2. Locale and Timezone

JDK 25 updates locale data to CLDR 47. Date, time, currency formats, timezone names, and certain language rules may change with the updated locale data.

Check:

- `Locale.getDefault()` and per-request locales.
- `ZoneId.systemDefault()` and `user.timezone`.
- Date/time parsing and formatting.
- Number/currency formatting.
- Language, country, and timezone display names.
- Sorting/collation if results are persisted or used as keys.
- Reports, invoices, emails, and partner data exports.

Pay special attention where the application parses back previously formatted strings. Do not use locale-formatted display strings as a data exchange format between systems when a standard format can be used.

## 13. Inventorying Observability and Operations

The new JDK must continue to be observable and supported by production tooling.

Record:

- APM agents and versions.
- Metrics exporters and JMX integrations.
- OpenTelemetry SDK/agent if present.
- JFR recording and dump procedures.
- GC log parsers and dashboards.
- Heap dump analyzers.
- Thread dumps and diagnostic commands.
- Alerts on CPU, heap, native memory, latency, and error rate.
- Log collectors, rotation, and retention.
- Health/readiness endpoints.
- Crash dumps, core dumps, and incident response runbooks.

Check whether agents depend on bytecode layout, JDK-internal APIs, dynamic attach, or native libraries. Verify dashboards are not broken by changes to metric names, GC events, or runtime attributes.

## 14. Creating a Handover-Ready Inventory

A good inventory must let someone else see which components need changes, who owns them, and how to verify them.

### 14.1. Minimum Fields

| Field | Contents |
|---|---|
| System ID | Application/service/job identifier |
| Component | Process, artifact, agent, or dependency |
| Owner | Responsible team/person |
| Environment | Dev, CI, test, staging, prod, DR |
| Current JDK | Vendor, distribution, full version/build |
| Target JDK | Planned vendor and full build |
| JDK role | Developer/build/compiler/test/runtime |
| Source/API target | `--release`, bytecode, module path |
| Artifact | Version, checksum, registry/repository |
| Dependencies | Direct/transitive, framework, driver, plugin |
| JVM options | Heap, GC, module, preview, native, agent |
| Native access | JNI/FFM, native library, module grant |
| OS/architecture | OS, kernel, CPU, container base |
| External systems | DB, broker, TLS, HSM, endpoint |
| Locale/runtime config | Charset, locale, timezone |
| Risk | Level, reason, and impact scope |
| Evidence | Scan, release note, test, vendor matrix |
| Action | Upgrade, replace, configure, retest |
| Rollback | Version/configuration to revert to |
| Status | Not assessed, blocked, ready, verified |

### 14.2. Example Inventory

| Component | Current | Target | Initial Risk | Required Evidence |
|---|---|---|---|---|
| Order API | Current JDK runtime | Target JDK | High if using preview/native | Startup, API scan, integration/load test |
| Pricing worker | Current JDK runtime | Target JDK | Medium | Batch replay, allocation, GC |
| JDBC driver | Running version | Version supporting target JDK | High if TLS/driver incompatible | Vendor matrix, DB integration |
| APM agent | Current version | Supported agent | High if bytecode instrumentation | Agent release note, startup/attach test |
| CI runner | Current build JDK | Target build JDK | Medium | Build/test pipeline |
| Container image | Current base image | Image with target JDK | High if native OS dependency | Image scan, smoke test |
| Nightly job | JDK from script | Target JDK | Easy to miss | Scheduler inventory and replay |

Risk levels in the table are examples for populating data. Re-score them against the real system.

### 14.3. Status Management

Use a consistent set of statuses:

- **Not inventoried:** insufficient data collected yet.
- **Inventoried:** owner, version, and environment recorded.
- **Needs vendor confirmation:** no compatibility evidence yet.
- **Blocked:** has a dependency or change that must be resolved first.
- **Ready for test:** target build and test plan are ready.
- **Verified:** passed testing on the target.
- **Rolled out:** deployed according to approved scope.
- **Rolled back:** reverted to baseline with root cause recorded.

Do not mark an item as Verified merely because the artifact compiles successfully.

## 15. Scoring Upgrade Risk

Use two axes to prioritize work:

- **Likelihood (1–5):** how likely an error is to occur during the upgrade.
- **Impact (1–5):** how severely it affects users, data, security, or recoverability.

Reference risk scoring:

```text
Risk score = Likelihood × Impact

1–4   : Low
5–9   : Moderate
10–15 : High
16–25 : Critical
```

### 15.1. Risk-Increasing Signals

- Uses JDK-internal APIs or reflective access.
- Has `--add-opens`/`--add-exports` without an owner.
- Uses preview/incubator APIs.
- Has unverified JNI, FFM, or native libraries.
- Agent lacks a compatibility statement for the target JDK.
- Uses Security Manager or policy configurations that are no longer supported.
- Has a custom runtime image missing modules or native dependencies.
- Has critical drivers, providers, HSMs, or TLS endpoints.
- Lacks integration tests or workload replay.
- Uses different JDKs across build, test, and production.
- Lacks a viable rollback plan.

### 15.2. Remediation Priority

| Level | Action |
|---|---|
| Critical | Do not roll out broadly; resolve blockers or obtain vendor confirmation first |
| High | Requires targeted testing and owner sign-off |
| Moderate | Include in regression suite and monitor during canary |
| Low | Record evidence and verify during general testing |

Scores do not replace engineering judgment. A security or data-loss bug may require high priority even if probability is low.

## 16. Process for Using the Inventory in an Upgrade

### Step 1 — Capture Baseline

Collect runtime versions, command lines, flags, properties, dependency trees, OS, container, and external environments. Save the capture timestamp and artifact checksums.

### Step 2 — Lock the Target

Choose the vendor/build and runtime target for each role. Verify platform support, security updates, framework compatibility, and operational policies.

### Step 3 — Static Analysis

Run `jdeps`, `jdeprscan`, and `jnativescan`; review source code, module flags, preview APIs, dependency metadata, and agent configurations.

### Step 4 — Run the Application on Target

Try running the current artifact on the target JDK in an equivalent test environment. Record startup warnings, missing classes, reflective access, native access, TLS errors, and runtime behavior. Only after that decide which source needs recompiling or which dependencies need upgrading.

### Step 5 — Update Build and Dependencies

Update toolchains, build plugins, frameworks, drivers, agents, and native packages. Compile with the chosen `--release`. Record new artifact checksums.

### Step 6 — Environment-Specific Testing

Run unit, integration, contract, security, locale, load, performance, failover, and shutdown tests. Run tests inside the exact container/OS/architecture intended for deployment.

### Step 7 — Canary and Rollout

Deploy to a small subset first. Compare error rate, p50/p95/p99 latency, throughput, CPU, heap, native memory, GC, and startup. Expand only when metrics remain within agreed thresholds.

### Step 8 — Update Inventory Post-Deployment

Record the actual full runtime build, image digest, JVM flags, test evidence, rollout date, owner, and rollback reference. The inventory is a living document and must be updated whenever JDK or dependency versions change.

## 17. Common Inventory Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Recording only major version | Unknown vendor, update, or build | Store full version string |
| Equating build JDK with runtime JDK | Misses test forks and production images | Separate each JDK role |
| Inventorying only direct dependencies | Misses transitive dependencies | Save dependency trees per configuration |
| Inspecting only source code | Misses reflection and runtime configuration | Combine static scans with runtime tests |
| Forgetting agents/APM | Startup or instrumentation may fail | Inventory agents and loading mechanisms |
| Forgetting native libraries | Works in dev but fails in other containers | Scan JNI/FFM and check architectures |
| Upgrading only CI | Production still runs old runtime | Check every deployment environment |
| Testing only compilation | Misses TLS, locale, GC, shutdown bugs | Run integration and workload tests |
| Sharing one JVM config file across all roles | Build/test/prod receive inappropriate flags | Manage configs per process |
| Treating warnings as harmless | Misses deprecations soon to become errors | Assign owners and deadlines to warnings |
| Not saving evidence | Cannot audit or reproduce results | Attach logs, scans, and test reports to inventory |
| Having no rollback | Prolonged outage during rollout | Prepare baseline image and config |

## 18. Acceptance Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| JDK-INV-01 | Inventory all services, workers, and batch jobs | No Java process remains unlisted |
| JDK-INV-02 | Record developer/build/compiler/test/runtime JDKs | Roles are clearly separated |
| JDK-INV-03 | Record vendor, distribution, and full build | `java --version` evidence captured |
| JDK-INV-04 | Record `--release` and bytecode target | Compile target verified |
| JDK-INV-05 | Inventory preview/incubator APIs | JEP, JDK release, and corresponding flags recorded |
| JDK-INV-06 | Export Maven/Gradle dependency trees | Direct/transitive and build/test dependencies captured |
| JDK-INV-07 | Run `jdeps --jdk-internals` | List of JDK-internal dependencies obtained |
| JDK-INV-08 | Run `jdeprscan` | List of deprecated/for-removal APIs obtained |
| JDK-INV-09 | Run `jnativescan` | List of JNI/FFM/native access obtained |
| JDK-INV-10 | Audit Java agents | Version and loading mechanism recorded per agent |
| JDK-INV-11 | Collect JVM flags and system properties | Command lines, flags, and secret-redacted properties captured |
| JDK-INV-12 | Check OS/CPU/containers | OS, architecture, image digest, and resource limits recorded |
| JDK-INV-13 | Inventory TLS/crypto/database/message brokers | Drivers, providers, endpoints, and test owners recorded |
| JDK-INV-14 | Check locale/timezone/charset | Regression tests exist for regional data |
| JDK-INV-15 | Check observability | Agents, metrics, JFR, logs, and dashboards work |
| JDK-INV-16 | Test staging with strict native access | No unclassified native access remains |
| JDK-INV-17 | Run builds and tests on target JDK | Artifacts and test runners use the proper toolchain |
| JDK-INV-18 | Run integration/load tests on target environment | Latency, throughput, GC, and memory metrics collected |
| JDK-INV-19 | Check DR and non-service jobs | Failover environments and scheduled jobs verified |
| JDK-INV-20 | Check rollback | Baseline image, JDK, and configuration available for recovery |

## 19. Comprehensive Practical Exercises

### Exercise A — Inventory a Service

Choose a service with an API, database, and message broker.

1. Record the developer, build, compiler, test, and runtime JDKs.
2. Save the vendor, full version string, and OS/architecture.
3. Export the dependency tree.
4. Save the JVM command line, flags, and system properties.
5. Inventory the framework, JDBC driver, message client, and APM agent.
6. Record the target JDK, owner, and compatibility evidence.

**Deliverable:** a complete inventory row and evidence files with sensitive data redacted.

### Exercise B — Check Dependencies and Native Access

1. Run `jdeps --jdk-internals`.
2. Run `jdeprscan --for-removal`.
3. Run `jnativescan`.
4. Categorize dependencies into source code, third-party libraries, and native libraries.
5. Verify native access on staging.
6. Record actions, owners, and test evidence for each finding.

**Deliverable:** a list of at-risk dependencies and a remediation plan.

### Exercise C — Build an Environment Matrix

Record dev, CI, test, staging, production, batch, and DR. For each environment, identify the JDK, image digest, CPU/memory limits, flags, certificates, locale, and owner.

**Deliverable:** an environment matrix and a list of inconsistencies.

### Exercise D — Score and Plan

Pick at least five at-risk dependencies or environments. Calculate `likelihood × impact`, identify blockers, and set remediation order. Attach an owner, deadline, test, and rollback to each action.

**Deliverable:** an upgrade plan ready for handover to the deployment team.

### Exercise E — Validate a Trial Upgrade

Run the same artifact on baseline and target JDKs in equivalent environments. Collect startup, warnings, error rate, latency, throughput, heap, native memory, GC, and integration results. Update the inventory status from `Not inventoried` to `Verified` once evidence is sufficient.

**Deliverable:** a comparison report and a decision on whether to proceed to canary or address blockers.

## 20. Self-Assessment Questions

1. Why can the developer JDK, build JDK, compiler JDK, and production runtime differ?
2. What guarantees does `--release` provide during compilation?
3. Why must full version strings be recorded instead of only major versions?
4. Which dependency groups can a runtime dependency tree miss?
5. What problems does `jdeps --jdk-internals` help find, and what are its limits?
6. When should `jdeprscan` be used?
7. Which dependencies does `jnativescan` help identify?
8. Why must startup agents be distinguished from dynamic attach?
9. How do native access restrictions affect JNI and FFM?
10. Why must Security Manager dependencies be checked when upgrading from older runtimes?
11. How can container CPU/memory limits alter JVM behavior?
12. Why do locale, timezone, and charset require regression tests?
13. Why is a passing compilation insufficient to mark a dependency as Verified?
14. Which fields must an inventory include to be handover-ready?
15. Why must cron jobs, batch jobs, and DR be inventoried separately?
16. When should a risk be treated as a blocker for canary?
17. Which metrics should be compared before and after an upgrade?
18. Why should image digests, artifact checksums, and full JDK builds be recorded?

**Completion criteria:** You have a complete inventory of JDKs by role, applications and dependencies, native/agents, JVM configurations, OS/containers, and deployment environments. Each item has an owner, target version, risk level, and test evidence. The deployment team can use that inventory to decide upgrade order, verify compatibility, and prepare rollback.

## 21. Official References

- [Oracle JDK 25 Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/index.html)
- [Oracle JDK 25 — Preparing for Migration](https://docs.oracle.com/en/java/javase/25/migrate/preparing-migration.html)
- [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html)
- [Oracle JDK 25 — Removed APIs](https://docs.oracle.com/en/java/javase/25/migrate/removed-apis.html)
- [Oracle JDK 25 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html)
- [Oracle Java Downloads — Current JDK and LTS releases](https://www.oracle.com/java/technologies/downloads/)
- [Oracle JDK 25 — java command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [Oracle JDK 25 — jcmd command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [Oracle JDK 25 — jdeps command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html)
- [Oracle JDK 25 — jdeprscan command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeprscan.html)
- [Oracle JDK 25 — jnativescan command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jnativescan.html)
- [Oracle JDK 25 — Restricted Methods and Native Access](https://docs.oracle.com/en/java/javase/25/core/restricted-methods.html)
- [Oracle JDK 25 — Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/25/security/security-manager-is-permanently-disabled.html)
- [OpenJDK JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472)
- [OpenJDK JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451)
- [OpenJDK JEP 471 — Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471)
- [OpenJDK Quality Outreach](https://wiki.openjdk.org/display/quality/Quality+Outreach)

**Key takeaway:** An upgrade inventory must be organized per process and per environment. Record full JDK roles, vendor/build, dependencies, agents/native access, JVM flags, OS/containers, and external integrations. Every finding requires an owner, risk level, evidence, and test plan; transition the status to Verified only when backed by data from the target runtime.
