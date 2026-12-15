# Choosing a JDK 24 Distribution, Operating System, and Architecture

> **Scope:** JDK 24 environment · Java 24 · Knowledge updated through **November 29, 2026**. This lesson guides you in choosing the right JDK build for your operating system, CPU, system libraries, and intended use; the examples use Java 24 to reproduce and test the behavior of this release.

## 1. First Decision: Do You Really Need to Run JDK 24?

**JDK 24 was released on March 18, 2025, as a six-month (non-LTS) feature release, not a Long-Term Support release.** At the time of writing, the Eclipse Temurin 24 branch reached End of Support Life in September 2025; Amazon Corretto 24 reached End of Life in October 2025. Oracle keeps JDK 24 packages in *Archive Downloads*, while explicitly noting that archived releases no longer receive new security patches and are not recommended for production. See the [Temurin support schedule](https://adoptium.net/support/), [Corretto support schedule](https://aws.amazon.com/corretto/faqs/), and [Oracle JDK 24 Archive](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html).

Therefore, **being able to download JDK 24 does not mean JDK 24 is still supported**. Distinguish between three goals:

| Goal | Appropriate choice as of November 2026 | Reason |
| --- | --- | --- |
| Building new services or deploying services that require long-term security updates | Prefer **JDK 25 LTS**; consider **JDK 21 LTS** if libraries, frameworks, or infrastructure are not yet ready | Choose a branch that still receives updates and follow a vendor-defined upgrade schedule |
| Studying exact JDK 24 behavior, running regression tests, or reproducing a previously observed bug | Use a provenance-verified **JDK 24**, isolate the test environment, and record the exact build | Preserves the exact semantics and tooling of the target release |
| Learning features introduced in Java 24 and retained in newer Java releases | Use a currently supported JDK if the API/behavior you want to learn still applies; use JDK 24 when historical comparison is needed | Avoids relying on a runtime that has reached end of updates |

Java 24 is an important milestone for **Stream Gatherers (JEP 485)**, the **Class-File API (JEP 484)**, **virtual threads with `synchronized` without pinning under JEP 491**, **Ahead-of-Time Class Loading & Linking (JEP 483)**, and **post-quantum cryptographic algorithms ML-KEM/ML-DSA (JEP 496/497)**. This is why a Java 24 environment may be needed to run controlled comparisons. **Do not assume every JEP is standardized**: some JDK 24 features remain *preview*, *incubator*, or *experimental*; see the [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html).

## 2. Distinguishing Java Release, JDK Distribution, and Build

- **Java 24**: the version of the Java SE platform, language, libraries, and JVM according to its specification.
- **JDK 24**: the toolkit containing `java`, `javac`, `jlink`, `jpackage`, `jar`, `javadoc`, and related tools for developing and running applications.
- **Distribution**: a JDK bundle packaged, tested, and published by an organization, such as Oracle JDK, Oracle OpenJDK, Eclipse Temurin, Amazon Corretto, Azul Zulu, or Oracle GraalVM.
- **Build**: a specific package, typically identifying the update version, vendor, operating system, CPU architecture, and package format. For example, `24.0.2` is not enough to identify a file without distribution/OS/CPU details.

Many distributions are based on OpenJDK and provide high Java SE compatibility, but they **differ in support timelines, license terms, supported OS/CPU matrices, installer formats, bundled tools, and enterprise support options**. Nor does a distribution replace real-world testing of your application, especially when JNI libraries, native drivers, TLS mechanisms, cryptographic providers, agents, or certification requirements are involved.

### Notable Options

| Distribution | When to consider for Java 24 | What to verify |
| --- | --- | --- |
| **Oracle JDK 24** | Reproducing behavior on Oracle builds, following official installation docs, checking archived 24.0.2 builds | Oracle **NFTC**; archived builds are not recommended for production; use only OS/CPU combinations with an actual published file |
| **Oracle OpenJDK 24** | Experimenting with OpenJDK builds provided by Oracle | **GPLv2 with Classpath Exception** license; locate the archived build for the right platform and verify the checksum |
| **Eclipse Temurin 24** | Reproducing an environment that uses Temurin; wanting OpenJDK builds tested against the Java SE TCK | Branch **24 is EOSL**; verify the exact archived package instead of reading a newer Java release's support table and extrapolating backward |
| **Amazon Corretto 24** | Comparing applications that previously ran on a Corretto/AWS runtime | Branch **24 is EOL**; verify package provenance and Amazon's policies |
| **Azul Zulu 24** | Systems previously running Zulu or needing to check architectures published by the vendor | Verify *specifically version 24*, OS, architecture, JVM variant, and package lifecycle; do not infer from an LTS branch's coverage |
| **Oracle GraalVM for JDK 24** | Needing specialized GraalVM/Native Image comparisons | A distinct option, not identical to standard Oracle JDK; verify supported architectures, features, and support lifecycle |

Verification sources: [Oracle JDK 24 Archive](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html), [Oracle Java SE Licensing FAQ](https://www.oracle.com/java/technologies/javase/jdk-faqs.html), [Adoptium Support](https://adoptium.net/support/), [Amazon Corretto FAQ](https://aws.amazon.com/corretto/faqs/), [Azul Java Versions](https://www.azul.com/glossary/java-versions/), [Oracle GraalVM for JDK 24](https://docs.oracle.com/en/graalvm/jdk/24/docs/support/).

**License note:** Oracle JDK 24 is released under the *Oracle No-Fee Terms and Conditions* (NFTC); Oracle OpenJDK and many other OpenJDK builds use GPLv2 with the Classpath Exception. Terms of use, redistribution, and support services are not identical. Read the terms of the **exact package** you use, especially when embedding it in a product or distributing a runtime via `jlink`.

## 3. Choosing Operating System and Architecture: Match Both, Not Just “64-bit”

A native JDK package must match at least:

1. **Operating system**: Windows, Linux, or macOS; if running inside a container, evaluate the **container's** OS and libraries, not just the host's.
2. **CPU architecture / execution mode**: `x64` (also called `x86_64`/`amd64`) or `AArch64` (also called `arm64`) are the two common families.
3. **ABI and system libraries**: on Linux, distinguish environments using **glibc** from those using **musl** (such as Alpine); a package built for glibc will not automatically run on musl.
4. **OS version and hardware requirements**: only treat a platform as supported if it appears on the vendor's certified list or has been tested to your project's standards.
5. **Package format**: `.msi`, `.exe`, `.zip`, `.dmg`, `.tar.gz`, `.deb`, or `.rpm` matching your deployment workflow, privileges, and package management tooling.

### Verifiable Reference Matrix: Oracle JDK 24.0.2

The rows below reflect **packages actually listed in the Oracle JDK 24 Archive**, not a guarantee for every distribution or every OS version.

| OS | CPU | Oracle JDK 24.0.2 packages in the archive | Common usage |
| --- | --- | --- | --- |
| **Windows** | **x64** | `.zip`, `.exe`, `.msi` | `.msi`/`.exe` for installers; `.zip` when managing paths yourself |
| **macOS** | **x64 (Intel)** | `.tar.gz`, `.dmg` | `.dmg` for macOS installer integration |
| **macOS** | **AArch64 (Apple Silicon)** | `.tar.gz`, `.dmg` | Run native ARM64 build on Apple Silicon |
| **Linux** | **x64** | `.tar.gz`, `.deb`, `.rpm` | Choose by distro or use the archive |
| **Linux** | **AArch64** | `.tar.gz`, `.rpm` | Use the archive when no matching package format is available |

According to this list, **there is no native Oracle JDK 24 installer for Windows ARM64**, **no Oracle JDK 24 `.deb` for Linux AArch64**, and **no 32-bit x86 package**. This is a finding about the **Oracle JDK 24.0.2 archive**, not a claim that all of Java or all vendors lack those builds. [Inspect the package list and SHA-256 directly](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html).

### Checking Hardware Details on the Actual Machine

**Windows (PowerShell):**

```powershell
# OS architecture; more informative than CPU name when running under compatibility layers.
[System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, OSArchitecture
```

**Linux:**

```bash
uname -s
uname -m
cat /etc/os-release
ldd --version
```

`uname -m` typically returns `x86_64` or `aarch64`. `ldd --version` helps identify the libc implementation, though its output differs between glibc and musl. If you are inside a container, run commands **inside the container**, because the host architecture and container userland may differ.

**macOS:**

```bash
uname -m
sw_vers
```

Apple Silicon Macs normally use `arm64`. A Terminal running under Rosetta can make process information differ from the underlying hardware; verify whether applications are running under emulation before downloading an `x64` package. Prefer the `AArch64` build when running natively on Apple Silicon.

**Two common misconceptions:**

- **Windows on ARM** is still Windows—it does not become Linux AArch64. Being able to run x64 apps through emulation does not guarantee performance or compatibility for the JVM, agents, and native libraries; prefer a native build published by the vendor.
- **WSL2** runs a separate Linux environment. A JDK installed inside WSL must be a **Linux package** matching the WSL environment's architecture, not a Windows package; conversely, Windows' `JAVA_HOME` does not automatically act as a Linux JDK.

For other CPUs such as POWER, s390x, RISC-V, or ARM32, consult **that specific vendor's build matrix for the exact JDK 24 branch**. Do not infer from OpenJDK having a port for an architecture that a given vendor has a JDK 24 binary available.

## 4. Installer Selection and Verification Workflow

```mermaid
flowchart TD
    A["Define the goal"] --> B{"Need to run specifically Java 24?"}
    B -- "No" --> C["Choose a supported JDK (prefer LTS)"]
    B -- "Yes" --> D["Record OS + version + CPU + libc/container"]
    D --> E["Choose distribution and check support schedule"]
    E --> F{"Binary exists for exact combo?"}
    F -- "No" --> G["Pick another distribution with a matching package or change test environment"]
    F -- "Yes" --> H["Download exact build from official source"]
    H --> I["Verify SHA-256/signature and license"]
    I --> J["Install side by side, pin version, verify java/javac"]
    J --> K["Run build + tests on target OS/CPU"]
```

**Step 1 – Build a target profile.** For example: `Ubuntu 24.04 LTS x86_64 with glibc`, `macOS Apple Silicon arm64`, or `Windows 11 x64`; add Docker image version, JNI library requirements, patch policy, and license constraints.

**Step 2 – Check three sources together:** (a) the download page / compatibility documentation for **specifically branch 24**, (b) the distribution's maintenance/EOL schedule, and (c) the checksum/signature page for the package you plan to download. A vendor's current "supported platforms" table may default to showing newer Java branches; inspect the version filter.

**Step 3 – Prefer an explicit build.** For instance, `24.0.2` archived by Oracle; record the filename, source URL, SHA-256 hash, and download timestamp for traceability. Do not treat `24` as a sufficiently precise version lock for CI or regression testing.

**Step 4 – Verify the download.** Compare the locally computed SHA-256 against the **hash published by the vendor for that exact file**:

```bash
# Linux
sha256sum downloaded-jdk-package.tar.gz

# macOS
shasum -a 256 downloaded-jdk-package.tar.gz
```

```powershell
# Windows PowerShell
Get-FileHash -Algorithm SHA256 .\downloaded-jdk-package.zip
```

Compare only against checksums from the official website; when the vendor publishes signatures and public keys, verify the signature following their instructions.

**Step 5 – Install where versions can be managed.** Archive packages usually allow installing multiple JDKs side by side; `.msi`, `.deb`, and `.rpm` packages may change the default `java` selection or register `alternatives`. Check the impact before using them on a shared development machine.

### Example Temporary Configuration Without Changing the System-Wide JDK

**Linux (Bash), after extracting the archive into a JDK 24.0.2 directory:**

```bash
export JAVA_HOME="$HOME/jdks/jdk-24.0.2"
export PATH="$JAVA_HOME/bin:$PATH"
"$JAVA_HOME/bin/java" -version
"$JAVA_HOME/bin/javac" -version
```

Replace the path above with your **actual path** after extraction. On macOS, if installed via `.dmg` and the JDK is registered with the system:

```bash
export JAVA_HOME="$(/usr/libexec/java_home -v 24)"
export PATH="$JAVA_HOME/bin:$PATH"
java -version
javac -version
```

**Windows (PowerShell), after extracting the `.zip` into your chosen directory:**

```powershell
$env:JAVA_HOME = 'C:\JDKs\jdk-24.0.2'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
& "$env:JAVA_HOME\bin\java.exe" -version
& "$env:JAVA_HOME\bin\javac.exe" -version
```

These commands apply only to the **current shell session**. Avoid modifying the system-wide `JAVA_HOME` when you only need to test a single project.

## 5. Verifying the Active JDK, Vendor, and Architecture

Right after installation, check **both the Java runtime and the compiler**:

```text
java -version
javac -version
java -XshowSettings:properties -version
```

In the `-XshowSettings:properties` output, inspect at least:

- `java.version`: confirms the `24` branch and expected patch level.
- `java.vendor`, `java.vendor.version` (if present): identifies the build/vendor.
- `java.home`: the actual JDK directory currently running.
- `os.name`, `os.arch`: the OS/architecture seen by the JVM; also verify host details if using emulation.

On Linux/macOS use `command -v java` and `command -v javac`; on Windows use `Get-Command java` and `Get-Command javac` to see which executable `PATH` resolves first. **`java -version` returning 24 while `javac -version` returns 25** is a sign that the environment is mixing versions.

You can run a minimal check when you want to confirm both the build and runtime are 24:

```java
// CheckJdk.java
public class CheckJdk {
    public static void main(String[] args) {
        System.out.println("Java feature = " + Runtime.version().feature());
        System.out.println("Vendor = " + System.getProperty("java.vendor"));
        System.out.println("OS/arch = " + System.getProperty("os.name")
                + "/" + System.getProperty("os.arch"));
    }
}
```

```text
javac --release 24 CheckJdk.java
java CheckJdk
```

When running on the right JDK 24, the first line must print `Java feature = 24`. The `--release 24` option restricts the API and language level during compilation; **it does not by itself prove the JVM runtime is 24**, because a newer JVM can also run classes compiled for Java 24. If you must test a `preview` feature of JDK 24 itself, use the exact JDK and the corresponding `--enable-preview` flags; do not treat preview features as a stable API contract.

## 6. IDE, Maven, Gradle, and Container Integration

### Build Tools Do Not Automatically Use the Same JDK as Your Shell

A project can simultaneously involve an IDE JDK, a JDK running Maven/Gradle, a JDK used for compilation, and a JDK running tests. In a multi-version environment, configure each role explicitly.

- **Gradle:** The official compatibility matrix states that **Java 24 is supported for both toolchains and running Gradle starting in Gradle 8.14**. Use the project's Gradle Wrapper, and check `./gradlew -version` (or `gradlew.bat -version` on Windows) and `./gradlew -q javaToolchains`. In `build.gradle.kts` you can request:

  ```kotlin
  java {
      toolchain {
          languageVersion = JavaLanguageVersion.of(24)
      }
  }
  ```

  Toolchain configuration selects the JDK for compilation/tests when tasks support it; it does not guarantee every third-party plugin is compatible or change the JDK running the daemon. See the [Gradle Java compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html).

- **Maven:** Check `mvn -version` to see which JVM Maven actually runs on; with multiple JDKs, use **Maven Toolchains** and configure the compiler/test plugins to avoid accidentally compiling with a different JDK. `maven.compiler.release=24` only sets the compilation target when the compiler supports it; tests must still run on the right runtime. See the [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/) and [Maven Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/).
- **IDE:** Select the right **Project SDK**, build tool JDK, project language level, and run configuration JDK; installing JDK 24 on the machine does not mean the IDE will automatically select it.

### Containers and CI

`linux/amd64` and `linux/arm64` are two distinct platforms. When building multi-architecture images, inspect the **image manifest**, the actual JDK inside each platform image, and the application's native dependencies. Pin **distribution + Java update + image digest** when reproducible results are needed; avoid moving tags like `latest` for Java 24 experiments. For production systems, choose images based on a maintained JDK that receives regular patches.

Do not use a Linux glibc JDK package directly on Alpine musl merely because both are labeled `amd64`/`arm64`; choose a build declared by the vendor as compatible with Alpine/musl or switch the base image. CI jobs using JDK 24 should be limited to compatibility testing, with the risk of an end-of-support runtime clearly documented.

## 7. Real-World Project Decision Scenarios

**Scenario A – Apple Silicon MacBook, learning Stream Gatherers and the Class-File API.** If you need to compare Java 24 behavior, use a `macOS AArch64` build from an official repository, configure it separately in your IDE, and record `java -version`. If you only want to build new applications using standard APIs that also exist on a supported LTS JDK, prefer the LTS branch and verify APIs against the target version.

**Scenario B – Linux x64 container service previously running Java 24.** Record the exact distribution, last installed patch, base image, glibc/musl, and native libraries. Plan an upgrade to a maintained branch, run unit/integration/load tests, and verify virtual threads behavior and security providers. Do not keep Java 24 in production simply because the binary still runs.

**Scenario C – Windows 11 ARM64 machine, required to reproduce Oracle JDK 24.** The Oracle JDK 24.0.2 archive does not list a native Windows ARM64 build. Determine whether you can use a **real x64 environment or compatible virtualization** for an accurate reproduction, or whether to choose another distribution with certified Windows ARM64 support. Do not treat Oracle's `windows-x64` package as a native ARM64 build.

**Scenario D – Linux AArch64 needing a `.deb` package.** The Oracle JDK 24.0.2 archive lists `.tar.gz` and `.rpm` for Linux AArch64, not `.deb`. You can install the archive into a dedicated directory if system library requirements are met, or check another distribution that provides a suitable package; do not force-install an x64 `.deb`.

## 8. Common Issues and How to Locate Them

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| `java -version` is not 24 | `PATH`, `JAVA_HOME`, a shim, or `alternatives` gives priority to another JDK | Run `$JAVA_HOME/bin/java` directly (PowerShell: full `java.exe` path), check executable resolution and IDE settings |
| `Exec format error` or binary fails to execute | Wrong OS/CPU, e.g., downloaded Linux x64 for an ARM64 machine | Check package name, `uname -m`, container/image type, and the vendor's binary table |
| `GLIBC_... not found` or linker error on Alpine | Mismatched libc requirements or system library versions | Verify ABI/runtime requirements; use a compatible image/binary |
| `UnsupportedClassVersionError` | Runtime is older than the compiled class file level | Check compiler, `--release`, and the JDK running tests/deployment; do not fix only `PATH` in your dev shell |
| Build succeeds, but tests/production fail on native or TLS | Different JDK/CPU; JNI, agent, provider, or security algorithms are platform-dependent | Run integration tests on the target OS/CPU/JDK vendor, inspect logs and native libraries |
| Java 24 package is no longer in the package manager | Non-LTS branch reached EOL or current repo only serves supported releases | For labs, use an official archive with checksum verification; for production, upgrade to a maintained JDK |
| Gradle fails to run on JDK 24 | Gradle Wrapper is too old or daemon uses another toolchain | Use Gradle **8.14+** if running the daemon on Java 24; verify `-version` and toolchain output |

## 9. Pre-Use Checklist

- [ ] The purpose of using JDK 24 is justified (specific reproduction/testing), or a maintained LTS JDK has been chosen instead.
- [ ] OS, OS version, actual CPU, container environment, and libc (on Linux) are known.
- [ ] An **official JDK 24 file for the exact OS/CPU** has been found, rather than inferred from another Java version's support.
- [ ] **Vendor, license, support lifecycle**, and download hash/signature have been verified.
- [ ] `java`, `javac`, the IDE, and build tools all select the intended version to test.
- [ ] Builds, unit tests, and integration tests run on an environment equivalent to the target environment.
- [ ] If testing with an EOL JDK, the test environment is isolated and a migration plan to an actively updated JDK is in place.

## Official References

1. [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — Java SE lifecycle, distinguishing LTS and non-LTS branches.
2. [Oracle Java SE 24 Archive Downloads](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html) — Oracle JDK 24.0.2 packages by OS/architecture, checksums, and archive usage warnings.
3. [Oracle JDK 24 Installation Guide](https://docs.oracle.com/en/java/javase/24/install/) — instructions for Windows, macOS, and Linux.
4. [Oracle JDK Licensing FAQ](https://www.oracle.com/java/technologies/javase/jdk-faqs.html) — distinguishing NFTC and GPLv2 + Classpath Exception.
5. [Adoptium Temurin Support](https://adoptium.net/support/) and [Supported Platforms](https://adoptium.net/supported-platforms) — EOSL schedule and checking platform compatibility.
6. [Amazon Corretto FAQ](https://aws.amazon.com/corretto/faqs/) and [Azul Java Versions](https://www.azul.com/glossary/java-versions/) — lifecycles of other distributions.
7. [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — Gradle's support level for Java 24.
8. [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) — status of Java 24 features.

> **Guiding principle:** Always verify the vendor-published build, OS certification, and support schedule before deploying; a table from when Java 24 first launched is not sufficient to conclude a system is still safely updated in 2026.
