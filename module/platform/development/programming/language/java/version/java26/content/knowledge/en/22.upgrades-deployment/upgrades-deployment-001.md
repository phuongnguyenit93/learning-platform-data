# Inventorying Runtime, Libraries, Plugins, and JVM Configuration

A successful Java upgrade begins with knowing exactly which JDK the application is running on, which tools build it, which libraries and plugins it loads, and where the JVM gets its configuration. Reading `pom.xml` or `build.gradle` alone is not enough: the JDK running the service may differ from the JDK used to build it; directly declared dependencies may pull in many transitive dependencies; plugins may be loaded from a parent build, settings, init script, or deployment environment; and JVM options may come from the command line, environment variables, service managers, and containers.

This lesson establishes an inventory process before upgrading to JDK 26. The goal is to produce an evidence-backed inventory, identify compatibility risks, and prepare a test suite for the exact runtime that will be deployed. The content prioritizes JDK tools and Maven/Gradle commands still used today, and does not rely on removed Java deployment mechanisms such as Applet or Java Web Start.

## 1. Why inventory before upgrading?

A real-world Java application is a combination of multiple layers:

~~~text
Machine / Container / OS / CPU
          |
          v
JDK runtime + JVM options + security properties
          |
          v
Application entry point / classpath / module path
          |
          +--> Application libraries
          +--> Frameworks and runtime plugins
          +--> Java agents / native libraries
          +--> Service providers / JDBC drivers
          |
          v
External services and data stores

Build environment:
JDK toolchain + Maven/Gradle + build plugins
          |
          v
Source code + annotation processors + dependencies
          |
          v
JAR / module / custom runtime image / container image
~~~

A change in any layer can prevent the application from starting, break class linking, alter behavior, or degrade performance. For example:

- The build succeeds on JDK 26, but the service still runs on an older JDK because `PATH` or the service definition points to a different runtime.
- Direct libraries support JDK 26, but a transitive dependency still calls a removed API.
- A Maven compiler plugin or Gradle plugin is too old to understand the new JDK.
- An APM agent or profiler is incompatible with the new bytecode/JVM.
- The application depends on `sun.*`, `jdk.internal.*`, reflection into unopened packages, or `--add-opens` options that have existed for years.
- The container has the right JDK version, but lacks modules, native libraries, CA certificates, or timezone configuration required by the application.

An inventory establishes a baseline for before/after comparison. Do not simply record "Java 26"; record the vendor, full build, runtime image, toolchain, dependency graph, plugin versions, and actual JVM options.

## 2. Lock down scope and target version

Before collecting data, identify the applications, services, batch jobs, workers, migration tools, and environments included in the upgrade. A single repository may contain multiple modules running on different JDKs.

Define a clear scope:

| Scope | What to identify |
|---|---|
| Application | Service name, entry point, module/repository, and owner |
| Environment | Local, CI, test, staging, production, container, or VM |
| Build | JDK used to run Maven/Gradle and the JDK compiler toolchain |
| Runtime | Actual JDK of each running process |
| Target | JDK/vendor/build to be tested and deployed |
| Packaging | JAR, WAR, application server, `jlink` image, `jpackage`, or container |
| External systems | Database, message broker, HTTP service, HSM, native library, and operating system |

Distinguish three choices that are often conflated:

1. **Build JDK:** runs Maven/Gradle and the compiler.
2. **Compile target:** the Java API level and bytecode version required by the application.
3. **Runtime JDK:** the JDK that actually runs the application in the deployment environment.

These can differ. For example, building with JDK 26 using `--release 25` still produces an application targeting Java 25; a JDK 26 runtime can run that bytecode. Conversely, compiling with JDK 26 and using an API introduced in Java 26 means a Java 25 runtime cannot run that application.

## 3. Inventorying JDK, JVM, and OS environment

### 3.1. Check the JDK found via PATH

On Windows PowerShell:

~~~powershell
Get-Command java -All
Get-Command javac -All
where.exe java
where.exe javac

java --version
javac --version
java -XshowSettings:properties -version
java --list-modules
~~~

On Linux/macOS:

~~~bash
command -v java
command -v javac
type -a java
java --version
javac --version
java -XshowSettings:properties -version
java --list-modules
~~~

Record at least:

| Property | Meaning |
|---|---|
| `java.version` | Java runtime version |
| `java.runtime.version` | Full runtime version/build string |
| `java.vendor` | JDK vendor |
| `java.vm.name` | JVM implementation name |
| `java.vm.version` | VM version |
| `java.home` | Actual runtime directory |
| `os.name`, `os.version` | Operating system |
| `os.arch` | CPU architecture |
| `file.encoding` | Default charset |
| `user.timezone` | Effective timezone if set |
| `java.class.path` | Classpath received by the process |

`Get-Command`, `where.exe`, or `command -v` only tells you which executable is found in the current shell. It does not prove the running service uses the same executable. A service manager, IDE, container entrypoint, CI runner, or wrapper script may set a different `JAVA_HOME` and `PATH`.

### 3.2. Check the build tool's JDK

Maven:

~~~powershell
mvn -version
~~~

Gradle:

~~~powershell
.\gradlew.bat --version
~~~

The commands above show the JVM that the Maven or Gradle launcher is using. The build tool can still select a separate compiler toolchain based on project configuration. Therefore, also check the toolchain in `pom.xml`, `settings.xml`, `build.gradle`, and `gradle.properties`.

Record:

- JDK vendor and full version.
- Maven/Gradle version.
- Maven Wrapper or Gradle Wrapper version.
- Compiler toolchain and release target.
- JDK used by CI runners and IDEs.
- JDK in the deployment image.

Do not conclude that the build is compatible just because `java --version` in the terminal returns 26.

### 3.3. Inspect running processes

Use the JDK tools on the same machine as the target JVM:

~~~powershell
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> VM.system_properties
jcmd <pid> VM.info
~~~

Meaning:

| Command | Data collected |
|---|---|
| `jcmd -l` | JVM processes visible to the tool |
| `VM.version` | Runtime/VM version of the process |
| `VM.command_line` | Main class/JAR and command-line arguments |
| `VM.flags -all` | VM flags and their current values |
| `VM.system_properties` | System properties of the process |
| `VM.info` | Environment information and JVM state |

Run `jcmd` on the same machine as the JVM and with an effective user/group matching the process. Inside a separate container, run the tool inside that exact container or use the management approach supported by the platform; `jcmd -l` on the host may not list processes inside an isolated Docker namespace.

Outputs from `VM.command_line` and `VM.system_properties` may contain passwords, tokens, URLs with credentials, internal paths, or sensitive information. Only store reviewed outputs and redact secret values before placing them into tickets, CI artifacts, or shared documents.

### 3.4. Inspect runtime images and modules

For a standard runtime image:

~~~powershell
java --list-modules
~~~

If the application is packaged with `jlink`, inspect the actual module list inside that image rather than inferring it from the full JDK on the build machine. You can use `jdeps --print-module-deps` to find required modules from the provided bytecode and dependencies.

For a JAR/module:

~~~powershell
jar --describe-module --file .\app.jar
jdeps --multi-release 26 --list-deps .\app.jar
jdeps --multi-release 26 --print-module-deps .\app.jar
~~~

A JAR without a module descriptor can become an automatic module when placed on the module path. Record the module name, automatic module name, multi-release entries, and any `requires`, `uses`, and `provides` if present. Do not determine module identity solely by looking at the JAR filename.

## 4. Inventorying direct and transitive dependencies

The dependency inventory must reflect resolved dependencies, not just the declared list. A library may appear via a framework, BOM, plugin, or transitive dependency; the actual version may differ from what the build file author thought was being used.

Each dependency should include the following fields:

- Group/artifact/name and resolved version.
- Scope/configuration: compile, runtime, test, provided, or equivalent.
- Declaration source: module, BOM, version catalog, parent build, or plugin.
- Direct/transitive relationship.
- Module name and multi-release JAR status if applicable.
- Included native components or service providers.
- JDK 26 support status according to vendor documentation.
- Security vulnerabilities, license, and owner responsible for upgrading.

### 4.1. Maven

Useful commands:

~~~powershell
mvn -version
mvn help:active-profiles
mvn help:effective-pom -Doutput=target/effective-pom.xml
mvn dependency:tree -Dverbose
mvn dependency:resolve-plugins
~~~

Use the output to check:

- Resolved direct and transitive dependencies.
- Versions selected after dependency mediation.
- BOMs and `dependencyManagement`.
- Build plugins, reporting plugins, and plugin dependencies.
- Profiles activated by environment.
- Parent POM and compiler/surefire/failsafe configuration.

`dependency:tree` focuses on project dependencies. `dependency:resolve-plugins` helps inventory plugins and plugin dependencies. To check declared plugins, read the effective POM, including `build/plugins`, `pluginManagement`, `reporting`, and extensions. Also check `.mvn/extensions.xml`, Maven Wrapper, parent POMs, and settings/profiles applied from the build environment.

Do not inspect only the child POM. A plugin or version may be inherited from a parent POM or profile; an extension can alter Maven behavior before the project model is processed.

### 4.2. Gradle

Useful commands:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat projects
.\gradlew.bat :app:dependencies --configuration compileClasspath
.\gradlew.bat :app:dependencies --configuration runtimeClasspath
.\gradlew.bat :app:dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
.\gradlew.bat buildEnvironment
~~~

Replace `:app` with the actual project path. Use `dependencyInsight` to determine why a version was selected, such as via constraint, conflict resolution, platform/BOM, or transitive dependency.

Check the following locations:

- The `plugins {}` block in `build.gradle`/`build.gradle.kts`.
- `pluginManagement {}` and `plugins {}` in `settings.gradle`/`settings.gradle.kts`.
- `buildscript { dependencies { classpath(...) } }`.
- `buildSrc`, included builds, and convention plugins.
- Version catalogs such as `gradle/libs.versions.toml`.
- Gradle Wrapper and `gradle.properties` files.
- Init scripts in CI environments or build machines.
- Annotation processor and compiler plugin configurations.

`buildEnvironment` shows the buildscript classpath; it does not replace checking the plugin DSL and plugin resolution in `settings`. Record plugin repositories, versions, and version management mechanisms as well.

### 4.3. Library categories requiring dedicated review

| Category | Example components to inventory | Risks when changing JDK |
|---|---|---|
| Application frameworks | Web framework, dependency injection, ORM | Reflection, proxies, bytecode generation, module access |
| Logging/observability | Logging API/backend, bridges, tracing, APM | Agent instrumentation, classloader, and module access |
| HTTP/network | HTTP client, Netty, native transport | TLS, ALPN, native libraries, and protocols |
| Database | JDBC driver, connection pool, ORM | Driver compatibility, TLS, LOBs, module loading |
| Serialization | JSON, XML, Avro, Protobuf | Reflection, annotation processing, generated code |
| Security/crypto | Providers, PKCS#11, HSM integration | Algorithm policy, providers, native libraries, key formats |
| Messaging | Kafka/RabbitMQ client, JMS | TLS, serialization, and transitive dependencies |
| Testing | JUnit, Mockito, test engines, coverage | Agents, instrumentation, and module access |
| Build/compiler | Compiler plugins, annotation processors, Kotlin/Scala plugins | JDK toolchain, bytecode target, compiler internals |
| Native integration | JNI/JNA, compression, image, database native clients | OS, CPU architecture, ABI, and shared libraries |

For each critical library, check the support documentation for that exact version and test on the exact JDK vendor/build. A statement like "supports Java 17+" does not always prove compatibility with every change in Java 26, especially for agents, frameworks using deep reflection, or libraries with native code.

## 5. Inventorying build plugins, annotation processors, and runtime plugins

The word "plugin" can refer to several different mechanisms. Group them to avoid missing anything:

| Group | When active | Example locations to check |
|---|---|---|
| Maven/Gradle build plugin | During build | `pom.xml`, `build.gradle`, settings, parent POM |
| Compiler plugin | During compilation | Compiler plugin config, Kotlin/Scala compiler |
| Annotation processor | During compilation | `annotationProcessor`, `annotationProcessorPaths`, processor path |
| Test plugin/engine | During testing | Surefire/Failsafe, JUnit Platform engine, test runtime |
| Java agent | At JVM startup/runtime | `-javaagent`, manifest `Premain-Class`, `Agent-Class` |
| Native agent | At JVM startup | `-agentlib`, `-agentpath` |
| Runtime plugin | At application runtime | SPI, `ServiceLoader`, module `provides`/`uses`, plugin directories |
| IDE plugin | On developer machines | IDE extensions, compiler integration, formatters |

### 5.1. Java agents and native agents

Look for the following parameters:

~~~text
-javaagent:<path>[=<options>]
-agentlib:<name>[=<options>]
-agentpath:<path>[=<options>]
~~~

Common agents include APM, tracing, profilers, coverage, security instrumentation, and bytecode enhancement. Record the name, version, checksum, download source, configuration method, load order, and which environments enable the agent.

Agents can transform bytecode or depend on internal JVM APIs. An application starting successfully without an agent is not enough to confirm production compatibility if production always enables the agent.

### 5.2. Annotation processors and compiler extensions

Annotation processors run during compilation and may generate source/classes or check code. Record:

- Processor name and version.
- Compiler JDK used.
- Processor path and processing order if applicable.
- Whether generated sources are committed or regenerated during build.
- Compiler plugins and incremental compilation settings.
- Whether the processor depends on `com.sun.tools.javac.*` or internal APIs.

Do not confuse annotation processors with runtime dependencies. A processor might not be packaged into the application yet still be mandatory for a reproducible build.

### 5.3. Runtime plugins and Java SPI

An application may load providers via `ServiceLoader`, `META-INF/services`, module descriptor `uses`/`provides`, custom classloaders, or a plugin directory. Check:

- Service interfaces and provider implementations.
- Which modules declare `uses`/`provides`.
- Which JARs contain `META-INF/services`.
- Classloader rules and load order.
- Configuration enabling/disabling plugins per environment.
- Whether plugins load native libraries or use reflection into internal packages.

If plugins are loaded dynamically from a directory outside the main artifact, you must inventory that directory's contents, versions, and checksums as well. Recording only dependencies in `pom.xml`/`build.gradle` will miss this group of plugins.

## 6. Checking JDK internal API and deprecated API dependencies

### 6.1. Using jdeps to find internal APIs

`jdeps` analyzes dependencies at the package/class level. For example:

~~~powershell
jdeps --multi-release 26 --jdk-internals --recursive --class-path "lib/*" .\target\app.jar
~~~

`--jdk-internals` finds dependencies on JDK internal APIs. `--multi-release 26` selects the appropriate view when analyzing multi-release JARs. Provide a complete classpath/module path to resolve dependencies; if libraries are missing, the output may report missing dependencies.

You can view module dependencies:

~~~powershell
jdeps --multi-release 26 --list-deps .\target\app.jar
jdeps --multi-release 26 --print-module-deps .\target\app.jar
~~~

`--print-module-deps` is useful when preparing a custom runtime image with `jlink`.

Limitations of `jdeps`:

- Static bytecode analysis; it does not execute every branch.
- May not detect class/method names constructed dynamically via reflection.
- Does not replace runtime testing, JNI/native analysis, or inspecting externally loaded plugins.
- Must analyze both the application JAR and key libraries, not just a single output JAR.

If `sun.*`, `jdk.internal.*`, or other internal packages are found, prioritize replacing them with supported Java SE APIs or upgrading the library that owns the dependency. `--add-exports` and `--add-opens` can serve as transitional workarounds when technically justified, but document the package, module, caller, owner, and removal deadline. Do not turn package-opening lists into a permanent default configuration.

### 6.2. Using jdeprscan to find deprecated Java SE APIs

For example:

~~~powershell
jdeprscan --for-removal .\target\app.jar
jdeprscan --class-path "lib/*" --for-removal .\target\app.jar
~~~

`jdeprscan` scans for usage of deprecated Java SE APIs. It does not report deprecated APIs from third-party libraries. When scanning JARs with dependencies, provide the appropriate classpath so the tool can resolve classes.

To check syntax supported by the JDK in use:

~~~powershell
jdeprscan --help
~~~

Note that `--release` in `jdeprscan` compares historical API sets supported by the tool; do not blindly add `--release 26` to a scan command if the current JDK's help output does not list that value. When checking APIs removed in JDK 26, cross-reference the Migration Guide and Removed APIs of the exact release, then scan the artifact with a compatible tool.

### 6.3. Changes to include in the JDK 26 checklist

JDK 26 removed several legacy APIs. Notable examples include:

- The `java.applet` package, including `Applet` and related types.
- `javax.swing.JApplet`.
- `java.lang.Thread.stop()`.
- Several legacy methods related to multicast socket TTL and finalization.

The complete list is in the Removed APIs section of the Oracle JDK 26 Migration Guide. Do not rely on examples in this lesson as a substitute for the official list; check all APIs used by the application and its dependencies.

In addition to removed APIs, check APIs deprecated for removal, APIs with behavioral changes, and obsolete JVM options. A program may compile yet still fail when reflection, class loading, or rarely tested execution paths are triggered.

## 7. Inventorying all JVM configurations

Not every JVM option is on the command line that developers look at. Configuration sources may include:

- Service command line or container entrypoint.
- `JDK_JAVA_OPTIONS` and `JAVA_TOOL_OPTIONS` environment variables.
- Startup scripts, systemd units, Windows service wrappers, or application servers.
- Dockerfiles, Compose files, Kubernetes Deployments/StatefulSets, and Helm charts.
- JVM options config files loaded by the deployment platform.
- Application properties and system properties passed via `-D`.
- Security properties inside the JDK.
- Runtime management changing certain flags via diagnostic commands.

`JAVA_OPTS` is typically a convention defined by scripts or build/deploy wrappers; the Java launcher does not read this variable automatically as a standard variable. You must inspect the actual script to see whether it is passed into the `java` command.

### 7.1. Categories of JVM options to record

| Category | Examples | Questions to answer |
|---|---|---|
| Heap | `-Xms`, `-Xmx`, `-XX:MaxRAMPercentage` | Are heap limits appropriate for container memory? |
| Garbage collector | `-XX:+UseG1GC`, `-XX:+UseZGC` | Which collector is selected and is it intentional? |
| Thread/stack | `-Xss`, thread limits | Are native memory and thread counts appropriate? |
| JIT/compiler | `-XX:TieredCompilation`, compiler directives | Are defaults overridden or unsupported flags used? |
| Module/access | `--add-modules`, `--add-opens`, `--add-exports` | Which modules/packages are opened and why? |
| Preview/incubator | `--enable-preview`, `--add-modules jdk.incubator.*` | Is there a dependency on unstable APIs? |
| Agent | `-javaagent`, `-agentlib`, `-agentpath` | Which agents instrument the process? |
| Logging/diagnostics | `-Xlog`, JFR, heap dump options | Where are logs and dumps written, and what are size/retention limits? |
| Security | Truststore, keystore, providers, and security properties | Are TLS/crypto configured identically across all environments? |
| Locale/time | `-Duser.language`, `-Duser.country`, `-Duser.timezone` | Are date, number, currency formats, and timezones consistent? |
| Encoding | `-Dfile.encoding` and protocol settings | Do exchanging systems use the same encoding? |

Record both the configuration value and the source of that value. A value in a Dockerfile can be overridden by a Helm chart; an environment variable in production may differ from staging.

### 7.2. Collecting VM flags

For a running process:

~~~powershell
jcmd <pid> VM.flags -all
jcmd <pid> VM.command_line
~~~

For a test startup run:

~~~powershell
java -XX:+PrintCommandLineFlags -version
java -XX:+PrintFlagsFinal -version
~~~

`PrintCommandLineFlags` helps observe flags selected by JVM ergonomics. `PrintFlagsFinal` displays the final flag values for that test launch. Ergonomic values depend on hardware, container limits, and the JDK build; do not copy configuration verbatim from a development machine to production without re-measuring.

When upgrading the JDK, watch startup warnings about obsolete/unsupported VM options. If the JVM fails to start, check for removed options, legacy GC options, nonexistent flags, or out-of-range values. Do not keep a flag merely because it appeared in configuration years ago.

### 7.3. Module access options to review

Search across all startup configurations:

~~~text
--add-opens
--add-exports
--add-reads
--patch-module
--add-modules
--enable-preview
~~~

For each option, record:

- Affected module/package.
- Calling module or library.
- Reason access is needed.
- Whether the library can be upgraded or switched to a public API.
- Target version to remove the workaround.
- Tests proving the option can be removed.

Do not rely on `--illegal-access` as a way to open all internal packages. It is a legacy option that is obsolete/ignored on modern JDKs and is not a compatibility solution for JDK 26.

## 8. Checking preview features and incubator modules

An inventory must distinguish official stable APIs from preview or incubator APIs. Code compiling on a developer's machine does not prove the production runtime is configured properly.

### Example Java 26 features to record in the inventory

| Feature | JEP | Status in JDK 26 | What to record |
|---|---|---|---|
| HTTP/3 for the HTTP Client | 517 | Standard API, not preview | Client implementation, protocol negotiation, proxy, TLS, and compatible servers |
| Primitive types in patterns, `instanceof`, and `switch` | 530 | Fourth Preview | Source sets using the feature, compiler/runtime flags, and tracking plan for JDK 27 |
| Structured Concurrency | 525 | Sixth Preview | Preview API, cancellation/error semantics, and `--enable-preview` at compile/runtime |
| Vector API | 529 | Eleventh Incubator | `jdk.incubator.vector` module, CPU architecture, and fallback when suitable vector instructions are absent |
| Lazy Constants | 526 | Second Preview | Preview API, initialization timing, and potential changes across releases |
| PEM Encodings of Cryptographic Objects | 524 | Second Preview | Preview API, key/certificate types, and security policy |
| AOT Object Caching with Any GC | 516 | HotSpot runtime enhancement | JDK build, GC, cache creation process, and artifact compatibility |
| G1 reduced synchronization | 522 | HotSpot runtime enhancement | Actual collector, workload, and before/after benchmarks |

The statuses in this table are for JDK 26 GA. Do not infer JDK 27 status from this table; check the JEPs/release notes of the target runtime and recompile and retest for that release.

### Preview features

If code uses a JDK 26 preview feature:

- Compile with `--enable-preview --release 26`.
- Run on JDK 26 with `--enable-preview`.
- Record the JEP, feature, source set, and module using it.
- Define a plan to remove preview usage or upgrade with the next release.

Preview features can change or be removed between releases. When moving to JDK 27, you must read the JEP status in JDK 27 and recompile/retest for the new release. Do not treat JDK 26 preview class files as long-term artifacts for future runtimes.

### Incubator modules

Incubator APIs may reside in separate modules and require module declarations at compile/runtime. For example, the Vector API in JDK 26 remains an incubator:

~~~powershell
javac --add-modules jdk.incubator.vector --release 26 App.java
java --add-modules jdk.incubator.vector App
~~~

Inventory incubator modules, module names, JEPs, flags, and specific dependencies. Do not expose incubator APIs in public contracts or shared libraries unless you accept the cost of API changes across JDK upgrades.

### Recording template

| Feature/API | JEP | Status in target JDK | Module/flag | Owner | Plan |
|---|---|---|---|---|---|
| Standard API | JEP if applicable | Final | No preview needed | Application team | Usable under API contract |
| Preview | JEP | Nth Preview | `--enable-preview` | Application team | Evaluate each release |
| Incubator | JEP | Nth Incubator | `--add-modules ...` | Application team | Track changes and limit scope |

## 9. Inventorying native libraries, JNI, and external runtime dependencies

Native libraries are not fully represented in Maven/Gradle dependency trees. They may be loaded via `System.loadLibrary()`, JNA, JNI, cryptographic providers, Netty native transport, compression libraries, or vendor-installed host libraries.

Record:

- Native filenames (`.dll`, `.so`, `.dylib`) and versions.
- Packaging source: inside a JAR, in a container image, or installed on the host.
- CPU architecture and ABI.
- OS version, libc, and dependent shared libraries.
- Path resolution method (`java.library.path`, environment variables, absolute path).
- Read/write permissions and system requirements.
- Vendor support for JDK 26 and the target OS.

Do not assume a native binary runs on every JDK merely because the Java wrapper compiles cleanly. Changing CPU architecture, base image, or libc can cause the native component to fail immediately on load.

## 10. Inventorying containers and deployment configurations

If the application runs in a container, the true runtime is the JDK and OS inside the image. The host JDK does not represent the JDK inside the container.

Check:

- Base image and immutable digest.
- JDK distribution, vendor, full build, and module list.
- OS distribution/version, architecture, and libc.
- CA certificates, timezone database, and locale packages.
- Native libraries, fonts, or system packages required by the application.
- Container memory/CPU limits and JVM container awareness.
- Entrypoint, command, environment variables, and mounted configurations.
- Read-only filesystem, user ID, file permissions, and directories for writing heap dumps/JFR/logs.
- Health checks, graceful shutdown, and signal handling.
- Helm values, Kubernetes resource requests/limits, and rollout strategy.

If using a custom runtime image, check the retained module list and service providers. An image built with `jlink` may lack modules that a plugin or driver only loads dynamically in production.

Do not store actual secrets in the inventory. Only record secret/config key names, management sources, and owners.

## 11. Inventorying security providers, TLS, and trust material

A new JDK runtime may bring changes to providers, disabled algorithms, TLS protocol/cipher support, certificate validation, or truststores. Record:

- Registered security providers and providers selected by the application.
- JDBC/HTTP client TLS configuration.
- Truststore/keystore type, location, and provisioning mechanism.
- CA certificates and renewal cycle.
- Custom providers, PKCS#11, HSM, and native libraries.
- Overridden security properties.
- Explicitly configured algorithms/ciphers/protocols in the application.
- Certificate chains, hostname verification, and mutual TLS.
- Key/certificate rotation procedures and secret deployment methods.

With Oracle JDK 26, also check the `jdk.crypto.disabledAlgorithms` security property at the JCA/JCE layer. Distinguish it from `jdk.tls.disabledAlgorithms` (TLS/DTLS), `jdk.certpath.disabledAlgorithms` (certificate path checking), and `crypto.policy` (strength/key size limits by jurisdiction policy). These are separate policy layers; a provider supporting an algorithm does not mean the runtime allows using that algorithm. For other JDK distributions, verify properties and behavior against vendor documentation.

Inspect the security configuration files used by the runtime and any overrides via system properties. Do not copy the entire `java.security` file from an old JDK to a new JDK; doing so may omit new properties or retain outdated configurations. Prefer minimal, justified overrides.

A successful TLS connection in staging is only meaningful if staging uses the same truststore type, provider, certificate chain, and security properties as production.

## 12. Checking compiler target and bytecode

The compiler target should be recorded separately from the runtime JDK. For JDK 11 and later, prefer `--release` instead of combining `-source` and `-target`, because `--release` constrains the language, bytecode, and Java SE APIs to the target release.

Example compiling code targeting Java 26:

~~~powershell
javac --release 26 -d out .\src\Main.java
~~~

Example building with JDK 26 while still targeting Java 25:

~~~powershell
javac --release 25 -d out .\src\Main.java
~~~

In Maven, check the compiler plugin configuration and `maven.compiler.release`. In Gradle, check the Java toolchain and `options.release`. Document settings explicitly for main, test, generated sources, integration tests, and submodules.

If you need to check the bytecode target of a class:

~~~powershell
javap -verbose -classpath .\target\classes example.Main
~~~

Look for the major version in the output. For multi-release JARs, check both base entries and `META-INF/versions/` directories. A single JAR can contain different bytecode for different runtimes; analyze it with the appropriate `jdeps --multi-release` flag.

## 13. Prioritizing risks

Not every difference is a blocker. Classify by impact and detectability:

| Level | Indicators | Action |
|---|---|---|
| Critical | Removed API, JVM fails to start, agent/native binary fails to load, security policy blocks essential function | Must resolve before deployment |
| High | JDK internal API, reflection depending on `--add-opens`, plugin without confirmed support, dependency missing compatible release | Plan upgrade and integration tests |
| Medium | Deprecated API, obsolete option, compiler/runtime warning, locale/timezone difference | Fix or document decision and run regression tests |
| Low | Developer tools or IDE plugins not affecting artifacts/runtime | Update on tooling schedule |

An inventory row is only considered verified when backed by evidence: support documentation, issue tracker/vendor statement, tests on the exact runtime, or static analysis results. Do not mark an item "compatible" by guessing from version numbers.

## 14. Inventory workflow before and during the upgrade

Execute in the following order so results remain comparable:

1. **Capture baseline:** record JDK version, vendor, build, OS/CPU, container digest, and build tools before making changes.
2. **Identify true runtime:** inspect processes with `jcmd` and deployment environments, not just the developer shell.
3. **Collect dependency graph:** capture direct/transitive dependencies per configuration.
4. **Collect plugin graph:** build plugins, compiler plugins, processors, agents, and runtime plugins.
5. **Analyze APIs:** run `jdeps`, `jdeprscan`, and cross-check Removed APIs/Deprecated APIs.
6. **Collect JVM options:** command line, flags, system properties, environment variables, and module access options.
7. **Check native/security:** providers, TLS, truststores, JNI, and HSM.
8. **Cross-check target:** confirm every component has a version supporting the target JDK.
9. **Create blocker list:** assign owners, severity, remediation, and verification tests.
10. **Run controlled trial:** build, test, start the service, run smoke tests, and inspect logs on the exact runtime image.
11. **Capture new baseline:** repeat the inventory after upgrading and diff the changes.
12. **Approve deployment:** advance only after critical/high blockers are resolved or explicitly risk-accepted.

The Oracle Migration Guide also recommends trying to run the application on the new JDK first, then updating libraries/tools, recompiling as needed, and analyzing dependencies with `jdeps`. This is an iterative process; a single successful startup does not replace the remaining verification steps.

## 15. Post-inventory test matrix

After building the inventory, create a test matrix tied to risky components:

| Area | Required testing | Evidence |
|---|---|---|
| Runtime startup | Start with the exact JDK/vendor/image and JVM options | Startup logs, process version |
| Build | Clean build with locked wrapper/toolchain | Build logs, compiler release |
| Dependency | Unit/integration tests with resolved dependencies | Test reports, dependency lock |
| Plugin/agent | Start with production agents and runtime plugins | Agent logs, plugin load logs |
| Reflection/module | Test proxies, DI, serializers, ORM, and package access | No unlisted illegal-access workarounds |
| Database | Connections, transactions, migrations, pools, and drivers | Integration tests |
| TLS/security | HTTPS, mTLS, truststore, providers, and key operations | TLS tests, provider inventory |
| Native | Load native libraries on exact OS/CPU | Native load tests |
| Performance | Startup, heap, GC, throughput, and latency | Benchmarks with baseline |
| Container | Resource limits, signals, filesystem, and health checks | Container smoke tests |
| Locale/time | Dates/times, numbers, currency, encoding, and timezone | Regression fixtures |
| Observability | Logs, metrics, tracing, JFR/APM | Agent/telemetry verification |

For production-like tests, keep the same JVM options, environment variables, resource limits, secret mounting methods, and startup commands. If tests omit agents or run outside a container, explicitly note what remains unverified.

## 16. Project inventory template

Each component should have a row in an inventory sheet or SBOM linked to the deployment record:

| Field | Content |
|---|---|
| Component | Name of JDK, library, plugin, agent, or native binary |
| Type | Runtime, dependency, build plugin, processor, agent, provider, native |
| Current version | Current version/build |
| Target version | Planned version after upgrade |
| Source | Repository, image, vendor download, or management system |
| Scope | Build, compile, test, runtime, production, or multiple environments |
| Configuration | JVM option, module, profile, environment key, or plugin config |
| JDK support evidence | Vendor docs, release notes, tests, or confirmed issues |
| Risk | Critical/High/Medium/Low |
| Owner | Responsible team or person |
| Action | Upgrade, replace, remove, retain, or investigate |
| Validation | Command/test/report proving the outcome |
| Status | Not checked, Investigating, Blocked, Verified |

A useful inventory must answer: "Which JDK is the production process running?", "Where was this dependency pulled in from?", "Does this plugin run at build time or runtime?", "Which file configures this option?", and "What evidence confirms compatibility with the target JDK?".

## 17. Choosing a JDK version and support horizon

Do not pick a JDK merely because it has the highest version number. Consider vendor support duration, release cadence, security patching availability, framework/driver support, and your organization's upgrade cycle.

According to the Oracle Java SE Support Roadmap updated on 20-10-2026:

| Release | Classification under Oracle roadmap | Oracle Premier Support milestone |
|---|---|---|
| JDK 25 | LTS | Until September 2030 |
| JDK 26 | Non-LTS | Until September 2026 |
| JDK 27 | Non-LTS | Until March 2027 |

As of late November 2026, Oracle's Premier Support milestone for JDK 26 has passed. That does not mean every JDK 26 distribution stopped receiving updates on the same date; support schedules, licensing terms, and patch cadences depend on the JDK vendor and your organization's contracts.

Therefore, the inventory must record vendor + distribution + exact build + support channel, rather than just "Java 26". If the goal is long-term production stability, evaluate an LTS JDK supported by your organization's vendor; if you need features from a feature release, accept a shorter upgrade cycle and maintain a clear update schedule.

Do not use Oracle's table as a universal support schedule for Temurin, Corretto, Azul, Red Hat, or other vendors. Check the official roadmap of the exact vendor you deploy.

## 18. Common inventory mistakes

| Symptom | Cause | Remediation |
|---|---|---|
| `java --version` is correct, but the service runs another JDK | Shell `PATH`/`JAVA_HOME` differs from service/container | Inspect the process with `jcmd` and startup definitions |
| Maven/Gradle runs a different JDK than the compiler | Toolchain or compiler plugin selects a separate JDK | Check wrapper versions, toolchain, and compiler release |
| Dependency tree misses some libraries | Viewing only direct dependencies or wrong configuration | Export compile/runtime/test graphs and transitive dependencies |
| Plugins do not appear in the dependency tree | Plugins resolve via a separate build plugin mechanism | Check effective POM, Gradle plugin DSL, settings, and extensions |
| Build passes, but runtime fails to find classes | Different classpath/module path or multi-release JAR | Inspect final artifact, `jdeps`, and runtime command |
| Passing tests without agents treated as sufficient | Production enables `javaagent`/native agents | Run tests with the exact agents/versions |
| `jdeps` reports no reflection access | Static analysis misses dynamic call paths | Audit reflection, `ServiceLoader`, and runtime logs |
| JAR works on dev machine, fails in container | Missing modules, native libs, CA certs, or OS dependencies | Inspect the actual container image and runtime image |
| JVM fails to start after upgrade | Obsolete/invalid flags or removed GC options | Read startup errors and check against the target JDK's `java` command |
| Security providers differ across environments | Different provider order, modules, native libs, or configs | Inspect active providers and security properties |
| Inventory says "JDK 26" without reproducibility | Missing vendor, build, image digest, or flags | Record exact build and configuration sources |
| Configuration has excessive `--add-opens` | Legacy workarounds without owners or deadlines | Tie each option to a dependency and a removal plan |

## 19. Comprehensive hands-on exercise

Perform the following on a Java application built with Maven or Gradle:

1. Record `java --version`, `javac --version`, `java.home`, vendor, VM version, OS, and architecture.
2. Record the JDK used by the Maven/Gradle launcher and the compiler toolchain.
3. Run the application in a test environment; use `jcmd -l` to find the PID and capture `VM.version`, `VM.command_line`, `VM.flags -all`, and `VM.system_properties`.
4. Export the Maven effective POM and dependency tree, or Gradle compile/runtime dependency graphs and build environment.
5. List build plugins, annotation processors, test engines, Java agents, and runtime plugins.
6. Run `jdeps --jdk-internals` on the artifact and critical dependencies.
7. Run `jdeprscan --for-removal` and cross-check against JDK 26 Removed APIs.
8. Locate `--add-opens`, `--add-exports`, `--patch-module`, `--enable-preview`, incubator modules, and native agents.
9. Check security providers, TLS/truststores, JDBC drivers, and native libraries.
10. Record container image digests, resource limits, startup commands, and environment variables.
11. Fill in the inventory table, assign owners, and rate risks.
12. Run smoke/integration/performance tests using the exact target JDK and production configuration.
13. Create a before/after diff report and verify every blocker has resolution evidence.

**Completion criteria:** identify the actual build and runtime JDKs; know the compiler release; export the dependency graph and plugin inventory; identify annotation processors, agents, SPIs, and native libraries; find JDK internal/deprecated/removed APIs; list JVM options and config sources; distinguish preview/incubator features from final APIs; inspect containers, TLS, and providers; evaluate the exact vendor's support horizon; and produce a risk table with owners and validation tests.

## 20. Official references

- [Oracle JDK 26 Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/index.html) — JDK upgrade process, significant changes, and migration preparation steps.
- [Preparing for Migration – JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/preparing-migration.html) — running applications on the new JDK, updating libraries, using `--release`, and `jdeps` analysis.
- [Removed APIs – JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/removed-apis.html) — removed APIs and APIs proposed for removal.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html) — compatibility changes, new features, and removed/deprecated APIs and options.
- [The java Command – JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html) — launcher options, VM flags, preview, and runtime environment.
- [The jcmd Command – JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html) — diagnosing JVM processes, command lines, VM flags, and system properties.
- [The jdeps Command – JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html) — analyzing class/package/module dependencies and JDK internal APIs.
- [The jdeprscan Command – JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeprscan.html) — scanning for Java SE deprecated API usage.
- [Java SE Support Roadmap – Oracle](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — Oracle's LTS/non-LTS classification and support milestones; does not replace other vendors' roadmaps.
- [Maven Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/) — dependency tree, resolving dependencies, and resolving build plugins.
- [Gradle: Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html) — dependencies, `dependencyInsight`, and build environment.

A complete inventory must reflect the running runtime, the resolved build graph, and the actual deployment configuration. Store versions/builds, configuration sources, dependency/plugin owners, and test evidence together; that is the foundation for a repeatable, diagnosable, and maintainable JDK upgrade after release.
