# Recording Your Environment to Reproduce Results and Bugs

> **Module:** `JAVA_VERSION_JAVA23` · **Chapter:** Practice Environment.
>
> **Objective:** capture the full Java compilation and runtime environment, source code, dependencies, arguments, inputs, and evidence so another person can reproduce a failure, and distinguish issues caused by code, JDK, IDE, build tools, CI, or the OS.
>
> **Content baseline:** 29/11/2026. Java 23 is a **non-LTS** release no longer receiving patches from many vendors. Use an archived JDK 23 inside a controlled test environment only when you must reproduce **exact Java 23** behavior. For live systems, prefer a vendor-supported LTS release such as JDK 25 or 21 per your system policy.

## 1. Why "Works on My Machine" Is Not Enough to Reproduce

When two people run the **exact same Java code** and get different outcomes, the cause may lie outside the `.java` file:

- `javac` belongs to two different JDKs with different language levels and `--release` APIs.
- The terminal `java` command launches JDK A, while the IDE, Gradle daemon, Maven toolchain, or test runner spawns JVM B.
- Dependencies resolved differently via version ranges, SNAPSHOTs, repositories, caches, or plugins.
- Operating system, CPU architecture, file permissions, case sensitivity, and native libraries differ.
- `-D` properties, JVM flags, module/classpath entries, `JAVA_TOOL_OPTIONS`, locale, timezone, and charset differ.
- Test fixtures, database state, external services, test ordering, system clocks, or concurrency levels differ.
- Same Git commit, yet one machine has uncommitted local changes or untracked generated files.

Consequently, saying "Java 23 on Windows" is still **incomplete**: it lacks the JDK patch/build, vendor, commit, build tool, compiler flags, runtime flags, inputs, and the exact command that triggered the bug.

### Three Distinct Goals

| Goal | Success Criterion | Evidence |
| --- | --- | --- |
| **Bug reproduction** | Repeat the steps and observe the same symptom | Command, inputs, expected/actual results, logs, environment |
| **Build reproduction** | Rebuild from identical inputs and controlled dependencies with matching behavior | Commit, wrapper, plugins/dependencies, JDK, artifact checksums |
| **Byte-for-byte reproducible build** | Two artifacts share the exact same SHA-256 | Deterministic settings, timestamps/archive metadata, inputs, and tool versions |

A working build does not automatically yield byte-identical JARs because timestamps and archive metadata may vary. Conversely, identical checksums alone do not prove an application runs properly on every JVM.

## 2. Mandatory Environment Data Checklist

| Layer | What to Record | What It Helps Identify |
| --- | --- | --- |
| **Timestamp** | UTC timestamp, local timezone, run name / CI job | Matching logs and time-dependent state |
| **Source** | Full Git SHA, branch, working tree status, test case | Ensures others run identical source code |
| **Compiler** | `javac -version`, `--release`, `--enable-preview`, encoding, annotation processors | Compiled source/API/classfile target |
| **Runtime** | Vendor, full Java runtime version, VM build, JVM flags, relevant system properties | The JVM actually running the application |
| **Build** | Maven/Gradle Wrapper, plugins, toolchains, resolved dependencies | Distinguishes build tool from toolchain |
| **OS/Resources** | OS/version, architecture, filesystem, CPU/RAM/container limits | Native, I/O, concurrency, and performance bugs |
| **Locale/Time** | Locale, timezone, charset, execution clock | Parsing/formatting and serialization bugs |
| **Input/Output** | Data and SHA-256 of fixtures, command, exit code, stdout/stderr, stack trace | Verifies exact symptom |
| **External Systems** | Database version/schema, service mocks, network conditions, image digest | Isolates live environment dependencies |

**Measure rather than guess.** A Java path in `JAVA_HOME` is just a configuration value; do not assume `java` or `javac` actually invokes that folder.

## 3. Collecting JDK and OS Versions from the Terminal

These commands are read-only and do not modify installed JDKs. Run them in **the exact terminal** used to reproduce the issue.

### 3.1. Windows PowerShell

```powershell
# Timestamp with timezone offset.
Get-Date -Format o

# Runtime, compiler, documentation generator.
java --version
javac -version
javadoc --version

# Path order and actual executables on PATH.
Get-Command java -All
Get-Command javac -All
where.exe java
where.exe javac

# JAVA_HOME may differ from the selected executable.
$env:JAVA_HOME

# Operating system details.
Get-CimInstance Win32_OperatingSystem |
    Select-Object Caption, Version, OSArchitecture
```

If using `cmd` rather than PowerShell, environment-variable syntax differs. Record the shell and shell version when bugs involve build scripts or argument quoting.

### 3.2. Linux

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
java --version
javac --version
javadoc --version

command -v java
command -v javac
type -a java
type -a javac
readlink -f "$(command -v java)"     # If supported by environment
uname -srm
cat /etc/os-release                   # If present
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
```

`uname -m` returns the kernel/machine architecture; verify the running JVM's architecture separately via `os.arch`.

### 3.3. macOS

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
java --version
javac --version
javadoc --version
type -a java
type -a javac
/usr/libexec/java_home -V
sw_vers
uname -m
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
```

On macOS, `java_home -V` only lists system-registered JDKs, while actual execution can depend on `PATH` and Rosetta. For native-code failures, record the architecture of the JVM, OS, and native binary.

### 3.4. Inspecting the Live Running Process

`java --version` shows the **JVM of the invoked CLI command**, not necessarily the JVM running an app server or IDE launch. When you have permission to inspect a running Java process:

```bash
jcmd -l
# Replace 12345 with the PID of the target Java process.
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 help
```

`jcmd` uses the attach mechanism and requires matching permissions and JVM support. Diagnostic commands vary by vendor and version. `VM.system_properties` is also useful, though never share raw output since it may expose usernames, filesystem paths, service endpoints, or secrets. Inside containers, resolve the right PID/namespace.

Reference: [Oracle JDK 27 – Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html).

## 4. Capturing Information from Inside the JVM Using Standard Java

A small Java program reports the **actual runtime** and settings that can alter behavior. Create `EnvSnapshot.java`:

```java
import java.nio.charset.Charset;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Locale;

public final class EnvSnapshot {
    private EnvSnapshot() {}

    public static void main(String[] args) {
        System.out.println("capturedAtUtc=" + Instant.now());
        print("java.version");
        print("java.runtime.version");
        print("java.vendor");
        print("java.vm.name");
        print("java.vm.version");
        print("os.name");
        print("os.version");
        print("os.arch");
        System.out.println("defaultLocale=" + Locale.getDefault().toLanguageTag());
        System.out.println("defaultZone=" + ZoneId.systemDefault());
        System.out.println("defaultCharset=" + Charset.defaultCharset());
        System.out.println("javaFeature=" + Runtime.version().feature());
    }

    private static void print(String key) {
        System.out.println(key + "=" + System.getProperty(key));
    }
}
```

Compile and run with a `javac` supporting Java 23 (such as JDK 23 or a newer JDK supporting target 23):

```bash
javac --release 23 -encoding UTF-8 EnvSnapshot.java
java EnvSnapshot
javap -verbose EnvSnapshot
```

`Runtime.version()` and `java.runtime.version` identify the running JVM build; `java.vendor` distinguishes the distributor. For normal classes compiled with `--release 23`, `javap -verbose` prints **major 67, minor 0**. If a class uses a Java 23 preview, minor can be `65535`; see Section 7.

The program prints only **diagnostic fields** without dumping all environment variables. If you need `java.home`, classpath, or other system properties, select and sanitize them before sharing.

### Controlled Experiments with Locale and Timezone

```bash
java -Duser.language=en -Duser.country=US -Duser.timezone=UTC EnvSnapshot
java -Duser.language=vi -Duser.country=VN -Duser.timezone=Asia/Ho_Chi_Minh EnvSnapshot
```

The exact same class file yields different `defaultLocale` and `defaultZone` values. Bugs in number/date formatting, parsing, or serialization may surface only under one configuration.

Since Java 18, JEP 400 establishes UTF-8 as the default charset in standard Java setups. **Changing the locale does not change the default charset**; still record source encoding, input encoding, libraries, and JVM charset settings separately. For file or network I/O, specify `StandardCharsets.UTF_8` explicitly whenever the format requires UTF-8. Source: [JEP 400 – UTF-8 by Default](https://openjdk.org/jeps/400).

## 5. Recording Compiler, Runtime, and Toolchains Separately

Four items are commonly confused: the **terminal JDK**, **Maven/Gradle JVM**, **compiler JDK**, and **unit/integration test JVM**. With plugins, IDEs, or forked test runners, all four can differ.

### 5.1. Maven

When the repository includes a Maven Wrapper:

```bash
./mvnw --version
./mvnw dependency:tree
```

On Windows, run `.\mvnw.cmd --version` and `.\mvnw.cmd dependency:tree`; without a Wrapper, use `mvn` and record the exact Maven version. `--version` shows the JVM running **Maven**, yet a compiler plugin configured with toolchains can invoke a different JDK.

With Maven Toolchains Plugin supporting JDK discovery:

```bash
./mvnw org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains
```

This lists discovered JDKs; it **does not prove** which JDK a task selects. Combine `pom.xml`/`toolchains.xml` with build logs. See [Maven JDK Toolchain Discovery](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchains/jdk-discovery.html).

Record all **resolved dependencies**, plugin versions, relevant Maven settings/repositories, and any version ranges or SNAPSHOTs. Identical `pom.xml` files do not guarantee identical artifacts if dependency sources shift.

### 5.2. Gradle

When using the Gradle Wrapper:

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew dependencies --configuration runtimeClasspath
```

On Windows, run `.\gradlew.bat`. The `runtimeClasspath` configuration normally exists on Java-plugin projects; for other project types, check valid configuration names. Record the Gradle Wrapper version, Gradle JVM/daemon, selected compile/test JDKs, Gradle plugins, and resolved dependencies. If dependency locking is enabled, include the active lockfiles.

Example `build.gradle.kts`:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(21)
}
```

This setup compiles with **JDK 25** while locking syntax, APIs, and bytecode to **Java 21** via `--release 21`. The JVM running Gradle and the JVM running tests must still be verified separately. To prove Java 21 compatibility, execute real tests on JDK 21. Verify the Gradle Wrapper supports the selected toolchain and daemon JVM. See [Gradle Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) and [Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html).

**Rule:** capture the **failing configuration** before changing any tools. When testing another JDK, treat it as a controlled comparison and record both commands and outputs.

## 6. Recording Git Revision, Dependencies, Artifacts, and Containers

From the project's Git directory:

```bash
git rev-parse HEAD
git status --short
git diff --stat
```

The full commit hash pinpoints committed source code. If the working tree has modified or untracked files, record those uncommitted edits too: another person checking out the commit **cannot reproduce without them**. When sharing uncommitted edits, create a reviewed patch or commit, omitting secrets or internal data.

Record SHA-256 checksums of artifacts and input data:

Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath ".\build\libs\app.jar"
```

Linux:

```bash
sha256sum build/libs/app.jar
```

macOS:

```bash
shasum -a 256 build/libs/app.jar
```

`build/libs/app.jar` is an illustrative Gradle output path; replace it with your real artifact (Maven typically outputs under `target/`). SHA-256 confirms byte identity; **it does not prove trusted publisher origin**.

Inside containers, in addition to the image tag record the **image digest**, base image, CPU/memory limits, mounted volumes, and relevant environment settings; mutable tags can point to different images over time. In CI, record job/run ID, runner OS/architecture, JDK distribution, and archived log/artifact files, since CI URLs may expire.

## 7. For Java 23, Explicitly Record Preview vs. Standard Status

A feature introduced around Java 23 may be **standard** or **preview** in that release, and evolve afterward:

| Capability | Java 23 | Status in Later Releases | Impact on Reproduction |
| --- | --- | --- | --- |
| **Markdown Javadoc Comments** (`///`, [JEP 467](https://openjdk.org/jeps/467)) | **Standard** | Still usable on newer JDKs | Record `javadoc` version and encoding; no `--enable-preview` needed |
| **Stream Gatherers** ([JEP 485](https://openjdk.org/jeps/485)) | Second Preview (JEP 473) | **Standard since Java 24** | Use standard API on 24+; migrate and recompile Java 23 preview code |
| **Class-File API** ([JEP 484](https://openjdk.org/jeps/484)) | Second Preview (JEP 466) | **Standard since Java 24** | Check updated signatures/API and recompile |
| **Module Import Declarations** ([JEP 511](https://openjdk.org/jeps/511)) | Preview (JEP 476) | **Standard since Java 25** | Drop Java 23 preview config on 25+ code |
| **Primitive Patterns** ([JEP 532](https://openjdk.org/jeps/532)) | Preview (JEP 455) | Still preview in Java 27 | Match semantics and flags of the exact target release |

### 7.1. Preview Bytecode Limits

On JDK 23, for a test case **actually using a Java 23 preview**:

```bash
# PreviewDemo.java is an illustrative name for a supplied test case.
javac --enable-preview --release 23 PreviewDemo.java
java --enable-preview PreviewDemo
javap -verbose PreviewDemo
```

Both compiler and runtime must be **actual JDK 23** when reproducing a Java 23 preview. Not every class compiled with `--enable-preview` receives the marker; inspect the real `.class` file. A class depending on a Java 23 preview can be **`67.65535`** and cannot be loaded by a Java 24/25/27 JVM even with `--enable-preview` enabled there. Update the source for the current feature and recompile. Never patch the minor version manually to bypass the limit.

References: [`javac` JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) and [JVMS SE 23 §4.1](https://docs.oracle.com/javase/specs/jvms/se23/html/jvms-4.html).

### 7.2. Issues Related to Markdown Javadoc

If documentation generated from `///` renders differently:

- Record the exact `javadoc --version` and the path to the `javadoc` executable.
- Save the source file, file encoding, and options such as `-encoding`, `-docencoding`, `-charset`, and `-Xdoclint`.
- Distinguish standard doclet, custom doclet, IDE, Maven/Gradle plugins, and the actual JDK running the tool.
- Clear output docs **in the test case's temporary output directory** before regenerating to avoid stale files; keep the generated HTML alongside the command.

Markdown Javadoc **is not a preview feature in Java 23**. It is a standard mechanism still applicable today; do not attach unrelated preview flags to documentation builds.

## 8. Sample Reproduction Report Template for Issues

The example below is a **template**, not a description of a specific machine. Fill in observed values; write `unknown` if unmeasured or `not applicable` if irrelevant.

```yaml
case_id: JAVA-REPRO-001
captured_at_utc: "YYYY-MM-DDTHH:MM:SSZ"
symptom: "<one-sentence description>"

source:
  repo: "<repository URL or ID>"
  commit: "<full Git SHA>"
  working_tree: "clean | modified (sanitized patch ref)"

build:
  wrapper: "./gradlew | ./mvnw"
  tool_version: "<exact Maven/Gradle version>"
  compiler_jdk: "<vendor + full version + build>"
  compiler_release: 23
  compiler_flags: ["--release", "23"]
  plugins_and_dependencies: "<resolved report/lockfile ID>"

runtime:
  vendor: "<java.vendor>"
  runtime_version: "<java.runtime.version>"
  vm: "<java.vm.name + java.vm.version>"
  os: "<OS version>"
  arch: "<os.arch>"
  locale: "<Locale.getDefault()>"
  timezone: "<ZoneId.systemDefault()>"
  charset: "<Charset.defaultCharset()>"
  jvm_flags: ["<sanitized relevant flags>"]

reproduction:
  command: "<exact command without secrets>"
  input_fixture: "<filename or fixture ID>"
  input_sha256: "<hash>"
  expected: "<expected result>"
  actual: "<observed result>"
  exit_code: "<integer>"
  occurrence: "5/5 runs"
  log: "<sanitized log artifact ID>"
  produced_artifact_sha256: "<hash if available>"

external:
  database: "<version and fixture/schema ref, no secrets>"
  service_mock: "<mock version if relevant>"
  container_digest: "<image digest if relevant>"
```

A simple issue can be trimmed to **commit + JDK + command + input + expected/actual + stack trace**. For flaky or CI-only bugs, the full template avoids rounds of back-and-forth questions.

## 9. Hands-On Case: Same Source, Different Default Locale

Create `LocaleCase.java`:

```java
import java.text.NumberFormat;

public class LocaleCase {
    public static void main(String[] args) {
        System.out.println(NumberFormat.getNumberInstance().format(1234.5));
    }
}
```

Run two environments using the same compiler and runtime:

```bash
javac --release 23 -encoding UTF-8 LocaleCase.java
java -Duser.language=en -Duser.country=US LocaleCase
java -Duser.language=vi -Duser.country=VN LocaleCase
```

**Observation:** for the identical input `1234.5`, grouping and decimal separators can differ by locale and JDK CLDR data. **Record the exact observed output** rather than assuming one universal string across all JDKs.

Example bug report:

- **Expected:** the system returns formatting matching the business contract (specify concretely when a contract exists).
- **Actual:** record both output strings from the two runs.
- **Environment:** Git commit, JDK vendor/full version, locale, JVM options, and exact command.
- **Isolation:** if tests fail only under `vi-VN`, check whether code implicitly relies on `Locale.getDefault()`; when fixed formatting is needed, pass an explicit `Locale` to `NumberFormat`.

This is a **single-variable comparison exercise**, not a claim that any Java runtime has a bug.

## 10. For Hard-to-Reproduce Bugs: Collect Additional Conditions

| Failure Type | Additional Details to Record | Verification Method |
| --- | --- | --- |
| **Flaky test / race condition** | Random seed, test order, concurrency/parallelism, failure rate, and timing | Re-run with same seed; vary one factor at a time |
| **Virtual threads** | JDK build, task count, blocking I/O, sanitized thread dump/JFR | Compare across JDKs, notably `synchronized` pinning changes since JDK 24 ([JEP 491](https://openjdk.org/jeps/491)) |
| **GC / OutOfMemoryError** | Heap flags, GC, container CPU/RAM limits, memory metrics | Run under identical resource limits |
| **JNI/native** | OS, architecture, libc, native library version/checksum, file permissions | Compare on matching architecture/image |
| **File/encoding/timezone** | File bytes/encoding, filesystem, default locale/timezone | Test with pinned inputs and zone |
| **External DB/API** | DB version/schema, fixtures, mock responses, timeout/latency | Replay against fixed fixture/mock response |

You can use `jcmd 12345 Thread.print` or Java Flight Recorder to inspect active tasks. Collect diagnostics only on processes you are authorized to inspect and follow data protection rules: heap dumps, JFR recordings, and system properties can expose sensitive data. Note the **instrumentation overhead**, because heavy logging can shift race-condition timings.

### Investigating Two Machines in Order

1. Save **commands, logs, timestamps, and expected/actual outputs** from both sides before modifying configuration.
2. Synchronize Git commit, working tree, and resolved dependencies; compare SHA-256 hashes of artifacts and fixtures.
3. Verify the compiler version and **actual test/runtime JVM**, not merely `java` in the terminal.
4. Change **one variable at a time** (JDK, flags, locale, input, OS/container, concurrency), recording pass/fail at each step.
5. For intermittent failures, record the failure rate (e.g., `3/20`) rather than treating a single pass as a fix.
6. Once the root condition is isolated, add a CI regression test covering that environment.

## 11. Common Mistakes When Writing Reproduction Reports

| Symptom | Commonly Overlooked Cause | Action |
| --- | --- | --- |
| Terminal shows JDK 25, tests fail with another JDK | Gradle daemon, Maven toolchain, or IDE uses a different JVM | Record the JVM of each process/task |
| `JAVA_HOME` is 23 yet `java --version` is not 23 | `PATH` or symlinks prioritize another JDK | Locate the real executable with `where.exe` / `type -a` |
| Compiled with `--release 23`, fails on Java 23 | Dependency has newer major classfile or native/API mismatch | Scan dependencies and run integration tests on real JVM 23 |
| Java 23 preview bytecode fails on newer JVM | Class `67.65535` needs matching release JVM and preview flag | Update source and recompile for target release |
| Passes locally, fails CI on dates/numbers | Different locale, timezone, CLDR, or runtime config | Record measured locale/timezone and specify format contract |
| Javadoc HTML differs between machines | Tool version, doclet, encoding, or stale output | Record command and Javadoc JDK; regenerate into clean output |
| Same commit yields different artifact SHA-256 | Timestamps, plugins, metadata, dependency drift | Lock inputs and deterministic archive settings for byte builds |
| Bug stops reproducing after a few days | Modified fixtures, moving image tags, or updated SNAPSHOTs | Record input hashes, image digests, and resolved deps |
| Shared logs leak sensitive info | Raw dump of env, `jcmd VM.command_line`, or properties | Review, redact, and restrict access |

## 12. Lesson Completion Checklist

- [ ] Recorded full Git commit, working tree state, and accessible test case or fixture.
- [ ] Identified the exact **compiler JDK, runtime JVM, build-tool JVM, and test JVM** used.
- [ ] Saved the exact command, `--release`/preview flags if any, JVM flags, inputs, and exit code.
- [ ] Recorded Maven/Gradle Wrapper, resolved dependencies, and artifact checksums where applicable.
- [ ] Understood how OS/architecture, locale, timezone, charset, and resource limits affect failures.
- [ ] Captured expected, actual, timestamp, logs/stack traces, and failure frequency.
- [ ] Tested at least one control environment, changing one deliberate variable at a time.
- [ ] Redacted secrets, user data, and sensitive paths before sharing.
- [ ] If using a **Java 23 preview**, understood the `67.65535` classfile limit and the need to recompile on JDK upgrades.
- [ ] Know the difference between **bug reproduction** and **byte-for-byte reproducible builds**.

## Official References

- [Oracle JDK 23 – The javac Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html): `--release`, `--enable-preview`, encoding, and compiler options.
- [Oracle JDK 27 – The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): JVM options, system settings, and preview.
- [Oracle JDK 27 – Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): `jcmd`, JFR, JVM flags, and diagnostics.
- [JVMS SE 23 §4.1](https://docs.oracle.com/javase/specs/jvms/se23/html/jvms-4.html): class file major/minor and preview constraints.
- [JEP 400 – UTF-8 by Default](https://openjdk.org/jeps/400): default charset in modern Java.
- [JEP 467 – Markdown Documentation Comments](https://openjdk.org/jeps/467): Markdown Javadoc standardized since Java 23.
- [JEP 484 – Class-File API](https://openjdk.org/jeps/484) and [JEP 485 – Stream Gatherers](https://openjdk.org/jeps/485): APIs standardized in Java 24.
- [JEP 491 – Virtual Threads without Pinning](https://openjdk.org/jeps/491): runtime change in Java 24 to note when comparing performance/concurrency.
- [Gradle – Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html) and [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html).
- [Maven Toolchains Plugin – JDK Discovery](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchains/jdk-discovery.html).
- [Eclipse Adoptium – Temurin Support](https://adoptium.net/support/): version support policies.

**Expected outcome:** learners can submit an environment report **complete enough for others to reproduce a Java issue independently**, accurately verify JDK/compiler/toolchains and inputs, protect secrets in logs, run controlled comparisons across environments, and apply these practices on modern JDKs and supported LTS releases.
