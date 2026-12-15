# Choosing a JDK 25 Distribution and Patch Update for Your Deployment Platform

**JDK 25** is a Java **LTS (Long-Term Support)** release, first released in September 2025. When adopting Java 25 in a real project, picking the right *feature version* `25` is only the first step. You also need to determine the **distribution vendor**, **currently supported patch update**, **operating system/CPU architecture**, **C library on Linux**, **licensing**, and **security update cadence**. A JDK may run fine on a laptop yet be unsuitable for a production Alpine image or fail to meet enterprise support policies.

This lesson belongs to the **JDK 25 Setup** chapter of the `JAVA_VERSION_JAVA25` module. Its purpose is to select and verify a Java 25 environment as the foundation for topics that remain valuable in modern Java development: compact source files, `import module`, flexible constructor bodies, `ScopedValue`, the Key Derivation Function API, AOT cache, and observability with JFR. The lesson focuses on **stable, actively maintained releases**; it does not prescribe early-access builds, discontinued mechanisms, or preview APIs as mandatory production requirements.

> **Verification snapshot: November 27, 2026.** The critical security update for the 25 release line on **November 17, 2026** is **25.0.5.1**. For example, Oracle JDK has build `25.0.5.1+4`; Eclipse Temurin has `jdk-25.0.5.1+2`. Build numbers across different vendors are **not necessarily identical**. After this date, always re-check your vendor's download page and security advisories before making a selection. Do not treat a version number written in documentation as a guarantee that it will always remain the latest release.

## 1. Distinguishing Java SE, OpenJDK, Distributions, and Patch Updates

**Java SE 25** defines the Java platform specification. **OpenJDK** is the open-source project implementing that platform. Distributions such as **Eclipse Temurin**, **Amazon Corretto**, **Azul Zulu**, and **Oracle** builds differ in release schedules, supported binary platforms, licensing terms, and support services. Most pure Java applications can move across Java SE-compatible distributions, though you must still test whenever changing JVM vendors.

| Concept | Example | Deployment Significance |
|---|---|---|
| Feature version | `25` | Java 25 language/API level; does **not** indicate security patch status. |
| Update / patch version | `25.0.5.1` | Update level within the Java 25 branch. Must be checked against the security baseline. |
| Build identifier | `25.0.5.1+4`, `25.0.5.1+2` | Specific build; may differ between Oracle and Temurin. |
| Distribution / vendor | Eclipse Temurin, Corretto, Zulu, Oracle JDK | Provider of artifacts, installers, container images, and support schedules. |
| Runtime package | JDK, vendor-provided runtime/JRE, `jlink` runtime | A JDK includes `javac` and diagnostic tools; a slim runtime may omit tools. |
| Platform tuple | `linux/amd64/glibc`, `linux/arm64/musl`, `windows/x64` | Must match the binary and the actual deployment environment. |
| Release channel | GA + security update, EA, nightly | Production uses **stable GA** builds that have passed the update process. |

An `openjdk version "25"` build installed from initial release day **does not have the same security level as** `25.0.5.1`. `25-ea` and nightly builds should only be used to test features/compatibility, never as a substitute for a production security release.

### 1.1. How to Read a JDK Version

Sample `java --version` output may contain:

```text
openjdk 25.0.5.1 2026-11-17 LTS
OpenJDK Runtime Environment Temurin-25.0.5.1+2
OpenJDK 64-Bit Server VM Temurin-25.0.5.1+2
```

This is **illustrative output**, not output run on the learner's machine. What to check: the Java feature version equals 25; the update meets the required baseline; the vendor matches your chosen distribution; `javac` belongs to the same release branch; and the architecture matches the environment. An identical `java.version` string does not prove two packages have the same build or the same patches under vendor policy.

## 2. Comparing Supported Distributions

The following options all offer Java 25 LTS releases, but differ in support policies and supported platforms. This serves as **decision criteria**, not a performance ranking.

| Option | When It Fits | License / Updates / What to Check |
|---|---|---|
| **Eclipse Temurin 25** | Teams wanting a free, community-tested OpenJDK distribution for Windows/macOS/Linux and CI/containers. | Adoptium provides tested GA builds; the 25 LTS line is planned to be maintained until at least **September 2031**, depending on upstream sources. Verify the platform matrix and actual artifact availability per OS/CPU. |
| **Amazon Corretto 25** | Services on AWS or multi-platform workloads needing a clearly published LTS support calendar. | AWS provides a no-cost distribution; roadmap shows **last planned update July 2032, EOL October 2032**. Packages available for Linux, Windows, and macOS, including Linux `glibc` and Alpine `musl` options per the support matrix. |
| **Azul Zulu / Azul Core 25** | Enterprises needing specialized platform builds, commercial support/SLA, or broad runtime options. | Azul designates Java 25 as LTS with its own product lifecycle. Distinguish **free build** entitlements from **commercial support contracts**; verify target platforms and purchased packages. |
| **Oracle JDK 25** | Projects standardized on Oracle JDK, needing compatibility testing, or covered by an Oracle support contract. | Oracle JDK 25 updates are licensed under the **Oracle No-Fee Terms and Conditions (NFTC)** until **September 2028**; subsequent updates are expected to move to the OTN license with restrictions on uncontracted production use. Evaluate licensing across the **entire operational lifecycle**, not just installation day. |

**You cannot infer** that a JDK build has long-term commercial support solely from the word “LTS” in `java -version`. Source maintenance timelines, free binary availability, patch entitlement, and SLA-backed support are four distinct concepts. Projects with a lifespan exceeding 5 years must record vendor support policy as an architectural decision.

### 2.1. Quick Selection Rules

- **General-purpose projects, Docker/CI deployments without a special vendor contract:** consider the **latest approved Temurin 25 GA**, verifying the artifact matches the target platform.
- **Systems standardized on Amazon Linux/AWS:** consider **Corretto 25** for consistency between runtime and images, following Amazon's security update schedule.
- **Organizations with SLAs or specialized operational requirements:** evaluate **Azul** or the corresponding vendor support offering, and verify written licensing and support commitments.
- **Currently using Oracle JDK:** do not assume “free today” means free patches through end of life; plan licensing or migration before **September 2028**.

Other options such as Microsoft Build of OpenJDK, BellSoft Liberica, and Red Hat Build of OpenJDK can also fit when required by your platform; evaluate them using the same criteria rather than assuming only the four vendors above exist.

## 3. Checking Platform Details: OS, CPU, libc, and Containers

The first requirement when selecting a JDK artifact is **matching the exact execution environment**. Build machines, CI runners, and production hosts may use different architectures.

### 3.1. Platform Decision Table

| Environment | Artifact to Look For | Common Pitfalls |
|---|---|---|
| Windows x64 | JDK 25 **Windows x64**, vendor-published MSI/ZIP | `PATH` still points to an older JDK; PowerShell finds a different `java` than the IDE. |
| Windows ARM64 | JDK 25 **Windows ARM64** if the vendor provides a supported build | Running x64 under emulation is not equivalent to a native ARM64 binary; verify actual availability. |
| macOS Apple Silicon | JDK 25 **macOS aarch64/arm64** | Confusing with `x64`; Homebrew/Terminal running under Rosetta can select the wrong architecture. |
| macOS Intel | JDK 25 **macOS x64** | Do not use a macOS ARM64 artifact just because both use `.pkg`. |
| Ubuntu/Debian/RHEL/Amazon Linux | JDK 25 **Linux x64/aarch64 glibc** or `.deb`/`.rpm` package | Check distro version, libc, CPU, and the minimum version supported by the vendor. |
| Alpine Linux | JDK 25 build compiled for **musl libc** | Do not take a standard Linux `glibc` build and assume it runs on Alpine. |
| Kubernetes on AMD64 + ARM64 | Multi-architecture JDK image with the appropriate manifest | An existing tag does not guarantee images exist for every architecture/node pool. |
| Windows containers | Image based on Windows Server Core/NanoServer **matching the Windows host** | Windows containers have strict host OS compatibility constraints, unlike Linux containers. |

Do not “port” a Linux JDK package to Windows/macOS, and do not treat `x86_64` and `aarch64` as the same architecture. Linux `glibc` and `musl` are also two separate binary targets: if deploying on Alpine, choose a package or image **explicitly verified by the vendor for Alpine**.

### 3.2. Inspection Commands on Linux/macOS

```bash
uname -s
uname -m

# On Linux, check the distribution:
cat /etc/os-release

# On glibc systems, this may print the glibc version;
# on Alpine musl, output and behavior differ.
ldd --version

# Location of the JDK selected by the shell:
command -v java
command -v javac
```

For example, `uname -m` may return `x86_64` or `aarch64` (on macOS Apple Silicon it is typically `arm64`). Also check the architecture of the **container image/node**, not just the developer workstation.

### 3.3. Inspection Commands on Windows PowerShell

```powershell
$env:PROCESSOR_ARCHITECTURE
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version
Get-Command java -All
Get-Command javac -All
where.exe java
where.exe javac
```

If multiple JDKs are installed, `JAVA_HOME` and `PATH` must point to the chosen one; changing `JAVA_HOME` alone may not change which `java` the terminal resolves. IDEs and build tools also maintain their own JDK settings.

## 4. Choosing the Right JDK 25 Patch at the Right Time

The Java 25 branch is updated on a regular **Critical Patch Update (CPU)** cadence, typically quarterly, plus out-of-band releases when needed to address security issues. Do not stay on `25.0.0` or `25.0.5` simply because the application still starts.

**As of November 27, 2026**, note the following sequence:

| Date | Java 25 Release | Appropriate Action |
|---|---|---|
| 2025-09-16 | Initial JDK 25 GA | Feature release milestone, **not** the current security baseline. |
| 2026-10-20 | `25.0.5` | A follow-up patch was already released in November; do not treat this as the latest for new deployments. |
| 2026-11-17 | `25.0.5.1` | Security update for the 25 line, released by vendors with their own build numbers. |
| 2026-11-24 | Oracle `25.0.5.1.1` (BPR) | Supplemental bug-fix release per Oracle release notes; evaluate based on specific bug needs and available downloads. |
| 2027-01-19 (planned) | `25.0.6` | Next CPU milestone, **not yet released** as of writing; prepare update and testing schedule. |

A **BPR** is a vendor-published bug-fix patch within the same branch; not all vendors release that same minor version number. When auditing compliance/security, rely on the **security baseline, CVE/advisories, and release notes of the vendor build actually installed**.

### 4.1. Patch Adoption Workflow

1. Follow the official security advisory/release notes page of the vendor in use.
2. Select the **latest released GA/security update for the exact OS/CPU/libc**; do not substitute `EA` or nightly builds.
3. Download from official channels and verify SHA-256/signatures or attestations when provided.
4. Update **build/CI JDKs** and **runtime images/VMs** together in a tested cadence; document anywhere a temporary version skew is required.
5. Re-run builds, unit/integration tests, smoke tests, TLS/crypto tests, and representative workloads.
6. Validate on staging/canary, checking logs/JFR/metrics and rollback readiness.
7. Release with records of vendor, `java.runtime.version`, image digest or package checksum, and effective date.

No “update every six months” rule is safe enough for an LTS JDK. For Java 25, schedule updates at least in sync with vendor-announced security updates, while maintaining a hotfix process for out-of-band advisories.

## 5. Installing JDK 25 from Official Channels

Use an official package manager or installer with update management, or a checksum-verified archive artifact. Do not download JDKs of unknown provenance from aggregator sites, and do not use archived initial-GA builds from `jdk.java.net` for current production use.

### 5.1. Windows: Eclipse Temurin via winget

Adoptium publishes the package ID:

```powershell
winget install --id EclipseAdoptium.Temurin.25.JDK --exact
```

After installation, open a new terminal and verify `java --version` and `javac --version`. **Package repositories/winget may lag behind direct vendor downloads**: when an urgent update is required, verify the installed build against the security baseline. For enterprises, MSIs can be distributed via endpoint management and version-pinned by internal policy.

### 5.2. Linux: Use the Vendor's Official Repository

Example **after configuring the Adoptium package repository and GPG key per official instructions** on Debian/Ubuntu:

```bash
sudo apt-get update
sudo apt-get install temurin-25-jdk
```

Do not run the install command before adding a trusted repository compatible with your distro. On RHEL/Fedora, you can install `temurin-25-jdk` via the official RPM repository; for Amazon Corretto, use Amazon's corresponding repository/package. Alpine requires a vendor-supported musl repository—do not apply `.deb`/`.rpm` packages.

### 5.3. macOS: Architecture-Matched PKG or Archive

Download the JDK 25 `.pkg` installer from Temurin/Corretto/Oracle's official website, selecting **aarch64** for Apple Silicon and **x64** for Intel Macs. Verify published signatures/checksums and check `java --version` after installation. On macOS, list system-recognized JDKs with:

```bash
/usr/libexec/java_home -V
```

If multiple JDKs are installed, select the right path for your shell session and IDE/build tool configuration. Do not assume the first JDK selected by the system is the latest patched Java 25 release.

### 5.4. Verifying Checksums

For example, before installing a `jdk25.tar.gz` downloaded from a vendor:

```bash
sha256sum jdk25.tar.gz
```

On PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 .\jdk25.zip
```

Compare the output against the official checksum for **that exact artifact and version**; never copy a checksum from an example or from a build with the same version number from another vendor. For environments requiring supply-chain assurance, verify signatures, SBOM/provenance, and registry/package allowlist policies.

## 6. Verifying the Java Runtime and Compiler After Installation

Run these commands on developer machines, CI runners, and production environments; record the **actual values**, rather than just writing “Java 25” in documentation.

```bash
java --version
javac --version
java -XshowSettings:properties -version
```

Key properties in the output include: `java.version`, `java.runtime.version`, `java.vendor`, `java.home`, `java.vm.name`, `os.name`, and `os.arch`. In particular, `java.home` shows the directory from which the runtime is actually executing.

Example standalone verification program:

```java
public class JdkFingerprint {
    public static void main(String[] args) {
        String[] keys = {
            "java.version", "java.runtime.version", "java.vendor",
            "java.home", "java.vm.name", "os.name", "os.arch"
        };

        for (String key : keys) {
            System.out.println(key + "=" + System.getProperty(key));
        }

        System.out.println("runtime.feature="
                + Runtime.version().feature());
    }
}
```

Save as `JdkFingerprint.java` and run:

```bash
javac --release 25 JdkFingerprint.java
java JdkFingerprint
```

Expected output includes `runtime.feature=25`. If `javac` does not accept `--release 25`, the active compiler may be an older JDK even if `java` points to JDK 25. If `java.vendor` does not match the chosen vendor, inspect `PATH`, `JAVA_HOME`, toolchains, the Gradle daemon, the IDE, and container images. **Never** treat the `java` binary on a laptop as proof that the Kubernetes runtime has been updated.

### 6.1. Verifying with Maven and Gradle

```bash
./mvnw --version
./gradlew --version
```

These wrapper commands confirm the Java runtime **executing the build tool**. The toolchain used to compile/test may differ from the build tool's runtime; inspect both if the project enables toolchains.

For Maven, configure the stable Java 25 API target:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>
```

For Gradle Groovy DSL:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}
```

Per the current Gradle compatibility matrix, **Gradle 9.1.0 and later** support **running Gradle and using Java 25 toolchains**. If the wrapper is older, upgrade it following Gradle's documentation before building on JDK 25. For Maven, verify that the Maven Compiler Plugin and test/code-generation plugins are compatible with JDK 25 and `--release 25`; do not assume changing `JAVA_HOME` alone is sufficient.

**Note on `--release 25`:** It governs the Java 25 language/API target in the compiler; it does not replace integration testing with database drivers, JNI/native libraries, instrumentation agents, or frameworks. If a project still has to run on Java 21, never build artifacts targeting Java 25 and deploy them onto a Java 21 runtime.

## 7. Selecting a JDK 25 Image for Containers and Kubernetes

Containers are where distribution selection mistakes are easiest to overlook. Having JDK 25 in a build stage **does not guarantee** the runtime stage uses the same major version, patch update, or vendor.

Adoptium provides official `eclipse-temurin` images. Example building and running a Maven application (assuming the repo includes the Maven Wrapper and produces the named JAR):

```dockerfile
FROM eclipse-temurin:25-jdk AS build
WORKDIR /workspace
COPY . .
RUN ./mvnw -B -ntp verify

FROM eclipse-temurin:25-jre
WORKDIR /app
COPY --from=build /workspace/target/app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**Adjust before use:** the JAR filename under `target`, execute permissions on `mvnw`, application configuration, and user permissions must match your project. For applications that need `jcmd` or `jfr` in the runtime container for diagnostics, a minimal JRE image may lack those tools; consider a JDK image in environments requiring diagnostics or an appropriate attach mechanism. You can use `jlink` to build a custom runtime once modules, crypto, and locales have been thoroughly tested.

### 7.1. Inspecting Images Against the Target Platform

```bash
docker buildx imagetools inspect eclipse-temurin:25-jre
docker run --rm eclipse-temurin:25-jre java --version
```

Verify that the manifest includes the required deployment architectures (`linux/amd64`, `linux/arm64`) and that the base OS is suitable. Temurin publishes Ubuntu (default), Alpine (`musl`), Red Hat UBI, and other variants; look up every tag in the vendor catalog rather than guessing tag names.

An image tag like `25-jre` is a **moving label** that advances to newer patches. For reproducible deployments, record the **OCI image digest** (`@sha256:...`) after testing and approval, and open periodic PRs to advance the digest. Do not rely on `:latest` to define production environments, and do not pin a digest indefinitely at the cost of missing security patches.

### 7.2. Decisions Affecting Runtime Behavior

| Decision | Recommended Check |
|---|---|
| Ubuntu/UBI vs. Alpine | Do any JNI/native libraries, DNS, fonts, timezones, or CA truststores depend on `glibc` vs. `musl`? |
| JDK vs. JRE/custom slim runtime | Are `javac`, `jcmd`, `jfr`, or `jlink` needed at runtime for operations? |
| AMD64 vs. ARM64 | Are native libraries and multi-arch images available for every node pool? |
| Image digest | Are update workflows, CVE scanning, artifact provenance checks, and rollback in place? |
| Security policy | Does it run non-root, with a read-only root filesystem where feasible, and controlled secrets and file permissions? |
| JVM in cgroups | Have heap, CPU quota, GC/JFR, and startup been measured under realistic pod limits? |

The smallest image is not always the best: if shrinking image size breaks native libraries, TLS truststores, fonts, or incident diagnostics, total operational cost rises.

## 8. Pinning Versions in CI/CD While Receiving Security Patches

For reproducible builds, record at minimum:

```text
Java feature:        25
JDK distribution:    Eclipse Temurin (example)
Approved update:     25.0.5.1 (as of 2026-11-27)
Runtime OS/CPU:      Linux amd64 or Linux arm64
Container base:      repo:tag@sha256:approved_digest
Build tool:          Maven/Gradle wrapper version
Security review:     release notes link + update date
```

Do not store individual developers' local `JAVA_HOME` paths in the repository; those are machine-specific paths. Instead, projects can keep a file specifying the JDK feature/vendor, toolchain settings, and image/digest manifests.

### 8.1. Illustrative GitHub Actions Workflow

Current workflow example with `actions/setup-java@v6`:

```yaml
name: Java 25 verify
on:
  push:
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '25'
          check-latest: true
          cache: maven
      - run: java --version
      - run: ./mvnw -B -ntp verify
```

`java-version: '25'` and `check-latest: true` suit **continuous verification against the distribution's latest available patch**. For **release builds requiring exact pinning**, specify the approved version/build and preserve artifact/checksum metadata or use an immutable base image digest. The two goals differ: CI catches new patch regressions early, while release pipelines reproduce the exact approved binary.

A passing workflow does not prove production received the patch if the deploy step still references an older image. Add a `java --version` check inside the runtime container and record image metadata at release time.

## 9. What to Test When Upgrading from an Older JDK to JDK 25

For applications running on Java 17/21, changing the JDK is more than changing a path. You must verify libraries, plugins, bytecode, and OS interactions.

| Area | Practical Verification | Why It Matters |
|---|---|---|
| Compiler/bytecode | `javac --release 25`, build + unit tests | Detects unsupported compiler plugins or annotation processors. |
| Frameworks and agents | Integration tests with supported Spring/Quarkus, ORMs, bytecode agents | Bytecode manipulation/Java agents can depend on JVM version internals. |
| Internal JDK APIs | `jdeps --jdk-internals` on appropriate classes/JARs | Avoids relying on internal APIs that may be restricted or changed. |
| TLS, crypto, certificates | HTTPS/mTLS tests, truststore, cipher suites | Security defaults, providers, and algorithms can affect integrations. |
| Native/JNI | Run on production-equivalent OS/CPU/libc | Prone to `UnsatisfiedLinkError` or ABI incompatibilities. |
| Timezone, locale, encoding | Test date/time, calendar, and multilingual formatting | Tzdata/CLDR data updates across JDK patch releases. |
| Startup and performance | Measure cold-start, throughput, GC pauses, RSS, CPU | JVM flags, GC, and AOT cache can change behavior. |
| Monitoring/JFR | Capture a JFR recording or representative metrics | Ensures observability is preserved after upgrade. |
| Container/Kubernetes | Cgroup resource limits, health/readiness probes, permissions | Startup time, heap sizing, and kernel/base image directly affect pods. |
| Rollback | Retain prior approved image/build and compatible DB migrations | Rollbacks must not corrupt data or violate security requirements. |

Example checking internal JDK API dependencies on compiled classes:

```bash
jdeps --jdk-internals --recursive target/classes
```

This command may require the dependency classpath; for Spring Boot fat JARs containing nested JARs, scan classes/JARs according to the build layout rather than expecting `jdeps` to automatically unpack nested dependencies.

### 9.1. Impact on Java 25 Features

Java 25 includes useful enhancements such as **compact source files and instance main methods**, **module import declarations**, **flexible constructor bodies**, **Scoped Values**, the **Key Derivation Function API**, **AOT cache**, and **JDK Flight Recorder** observability improvements. When choosing a distribution:

- Use a **patched JDK 25 GA** to develop and run finalized Java 25 APIs and features.
- Check features that require separate **opt-in/preview** flags per the exact release's JEPs; do not enable `--enable-preview` in production by default just for experimentation.
- When evaluating AOT cache, train and consume the cache on matching environments/applications, measure startup on the same workload, and manage the cache lifecycle.
- When using JFR, verify recording write permissions, overhead, and collection tools in the chosen runtime image.
- When using crypto/KDF or TLS, test providers and FIPS policies if your system has specific regulatory or compliance requirements.

Do not pick a distribution based solely on “faster JDK” marketing claims without measuring on your real application, hardware, and container limits. Performance differences require benchmark data and configuration details.

## 10. Three Real-World JDK 25 Selection Scenarios

### Scenario A — Windows Developer, Deploying Linux AMD64 on Kubernetes

**Assumptions:** Developers work on Windows, Maven builds the app, containers run Ubuntu-based Linux AMD64, and there is no vendor contract requirement.

Viable choice: **Temurin 25** for developers/CI and `eclipse-temurin:25-jre` for runtime. Ensure Windows MSI/winget receives updates; build on Linux CI using toolchain 25, scan images, and verify `java --version` in the pod. Pin the runtime image digest per release and update per security advisories.

**Do not skip:** same vendor does not mean same OS/CPU or base image, so run integration/smoke tests on the Linux runtime, not just unit tests on Windows.

### Scenario B — AWS Service on Amazon Linux/ARM64

**Assumptions:** Service runs on EC2 Graviton or EKS ARM64 and uses JNI or native dependencies.

Viable choice: **Corretto 25** with supported ARM64 builds/platforms, or another operations-approved vendor. Verify `linux/arm64` packages/images, native ABIs, the October 2032 EOL roadmap, and the November 2026 patch update. Do not pull an amd64 image and assume it runs natively on ARM64.

**Acceptance criteria:** matching platform binaries and images, ARM64 integration tests passing, runtime version matching the approved build, and JFR/metrics operational.

### Scenario C — Multi-Year Alpine Service

**Assumptions:** The organization wants a minimal Alpine image and requires long-term support.

Select only a **JDK 25 musl** build released and certified by the vendor for the target Alpine version—such as an appropriate Temurin or Corretto Alpine image. Test JNI, DNS, TLS, locales, and monitoring agents. If native dependencies only support glibc, **switching the base image to glibc-based Ubuntu/UBI** is usually far more sensible than trying to force glibc binaries onto musl.

**Acceptance criteria:** matching libc and architecture, patched runtime binary, working native libraries, and sustained update availability over the system's lifecycle.

## 11. Decision Verification Matrix

Before finalizing a distribution, complete this checklist for **each deployment platform**, rather than writing a generic “Java 25” entry.

| Code | Action | Expected Result |
|---|---|---|
| JDK-01 | Document vendor, license, and support roadmap | Distribution name, usage terms, and maintenance dates recorded. |
| JDK-02 | Choose the latest vendor-released GA/security update | No EA/nightly or unpatched initial GA builds. |
| JDK-03 | Cross-check against the security baseline on approval date | Aligns with current advisories; date and source URL recorded. |
| JDK-04 | Verify OS/CPU/libc | Package/image matches target `windows/mac/linux`, `amd64/arm64`, `glibc/musl`. |
| JDK-05 | Verify checksum/signature | Artifact comes from official source; fingerprint logged. |
| JDK-06 | Run `java --version` and `javac --version` | Java feature=25, patch/vendor/build match; compiler and runtime align. |
| JDK-07 | Run `./mvnw --version` or `./gradlew --version` | Build tool runs on a compatible JDK; Gradle wrapper is recent enough. |
| JDK-08 | Build + test with `--release 25` or toolchain 25 | Passes against the real application and dependencies. |
| JDK-09 | Verify container image/digest and architecture | Correct JDK/JRE runtime; no stale image left in deployments. |
| JDK-10 | Test TLS, JNI, timezone/locale, and integration | Passes on OS/CPU/libc matching production. |
| JDK-11 | Measure startup, GC/JFR, heap/CPU under workload | No unexplained regression relative to baseline. |
| JDK-12 | Establish patch cadence and rollback plan | Assigned owner tracking CPU/security advisories and approval workflow. |

### 11.1. Hands-On Exercises

**Exercise 1 — Build a Comparison Table.** Pick two different distributions from Section 2 and record platform support, licensing, update end dates, the latest Java 25 build published at check time, and where checksums are hosted. Justify your choice for an application with at least a 5-year lifespan.

**Exercise 2 — Capture a Fingerprint.** Install JDK 25 locally or in CI, run `JdkFingerprint.java`, and save `java --version`, `javac --version`, `java.home`, and `os.arch`. Intentionally point `PATH` to a different JDK and explain why the compiler and runtime diverge.

**Exercise 3 — Multi-Architecture Container.** Choose an official JDK 25 image, inspect its `linux/amd64` and `linux/arm64` manifests, build an application image, and record the approved digest. Compare versions across build stage, runtime image, and pod. Check whether native dependencies run on both architectures.

**Exercise 4 — Security Update Drill.** Simulate the release of a new CPU. Propose updating packages/images/digests, update CI, run checks JDK-06 through JDK-11, and document a rollback plan. Never keep a build with known security advisories just to save testing time.

**Exercise 5 — Operational Tradeoff.** Compare the same application on a glibc image and an Alpine musl image. Measure image size, startup, TLS, JNI, and JFR tooling; choose the platform based on test evidence rather than file size alone.

### Self-Check Questions

1. Why is seeing `25` in `java --version` insufficient for security sign-off?
2. What is the difference between `25.0.5.1` and `25.0.5.1+4`? Why can the same update carry different build suffixes across vendors?
3. Does an LTS-labeled JDK guarantee free patches for 8 years?
4. When should you pick Temurin, Corretto, Azul, or Oracle JDK? Which factors relate to platform, and which to licensing/support?
5. Why does a Linux glibc binary not automatically run properly on Alpine musl?
6. Why must you check the JDK in CI and pods even when `java --version` on your laptop is already correct?
7. When GitHub Actions uses `java-version: '25'`, what makes a release build non-reproducible if the runtime artifact is not pinned?
8. Why might a `25-jre` image be unsuitable when `jcmd`/`jfr` is needed directly inside a production container?
9. When encountering `UnsatisfiedLinkError` on ARM64, which components must be checked?
10. How can you design a CPU update and rollback process without keeping unpatched JDKs too long?

**Completion criteria:** You can explain and prove **why a particular JDK 25 distribution, patch level, and OS/CPU/libc binary was chosen**, verify it from build through runtime, and maintain a security update cadence and upgrade test process. That provides a trustworthy baseline before leveraging Java 25 features such as `ScopedValue`, the Key Derivation Function API, AOT cache, and JFR on real systems.

## 12. Official Sources to Monitor

The links below are **official references** to re-verify details whenever this guide is used at a later date; do not treat the November 27, 2026 snapshot as permanent.

- [Oracle — JDK 25.0.5.1 Release Notes, security baseline, and CPU schedule](https://www.oracle.com/java/technologies/javase/25-0-5-1-relnotes.html)
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html)
- [Oracle — JDK licensing FAQ and NFTC for JDK 25](https://www.oracle.com/java/technologies/javase/jdk-faqs.html)
- [Eclipse Adoptium — Temurin 25 downloads](https://adoptium.net/temurin/releases/?version=25)
- [Eclipse Adoptium — Support roadmap](https://adoptium.net/support)
- [Eclipse Adoptium — Supported platforms](https://adoptium.net/supported-platforms/)
- [Eclipse Adoptium — Installation and package managers](https://adoptium.net/installation)
- [Eclipse Adoptium — Container images](https://adoptium.net/installation/containers)
- [Amazon — Corretto FAQs and support calendar](https://aws.amazon.com/corretto/faqs/)
- [Amazon — Corretto 25 installation](https://docs.aws.amazon.com/corretto/latest/corretto-25-ug/generic-linux-install.html)
- [Azul — Support lifecycle](https://docs.azul.com/core/support-lifecycle)
- [Gradle — Java compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html)
- [GitHub Actions — setup-java](https://github.com/actions/setup-java)
- [Java releases — OpenJDK security update calendar](https://ops.java/releases/)

**Long-term maintenance principle:** Whenever making a fresh decision, first update the table in Section 4 against your actual vendor's release notes and security advisories, then re-verify OS/CPU/libc, licensing, and support schedules. Never assume a version number or installation command in this lesson remains the latest option in the future.
