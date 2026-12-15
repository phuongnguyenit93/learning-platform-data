# Platform Compatibility Limits and Configuration of Linked Images

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** Runtime Image Linking.
>
> **Objective:** understand why runtime images produced by `jlink` depend on operating system, CPU architecture, JDK, and module set; distinguish Java 24's *linking without JMODs* support from cross-linking capability; and choose suitable image configuration, testing, and upgrade practices on current JDK releases.

**Information still applicable as of November 29, 2026:** JDK 24 introduced **JEP 493 — Linking Run-Time Images without JMODs**, enabling a JDK **pre-built with a special capability** to have `jlink` create custom runtime images directly from the JDK's runtime contents, without an accompanying `jmods` set. This capability **is not enabled by default in all JDK distributions**; for example, Eclipse Temurin enabled it starting with Temurin 24. How `jlink` selects modules, OS/architecture restrictions, and testing requirements remain valid across JDK 25–27. **Starting in JDK 26, cross-linking enforces stricter checks: platform modules must match the version and vendor of the `jlink` in use.**

A Java runtime image contains the **JVM and native libraries for the target platform**. It is **neither a pure-Java JAR portable across all operating systems**, nor a **native executable built by GraalVM Native Image**. The goal of this lesson is choosing an image suited for the **target**, not merely getting the `jlink` command to succeed.

## 1. What Is a Runtime Image and Why Link One?

`jlink` is the standard JDK tool for assembling a runtime from a **selected set of modules and their dependencies**, rather than distributing an entire JDK with the application. An image typically has a layout similar to:

```text
custom-runtime/
├── bin/
│   └── java            # or java.exe on Windows
├── conf/
├── lib/                # JVM, native libraries, modules image, configuration
├── legal/
└── release             # runtime metadata
```

If requested, it can include **application modules** and a custom launcher. The generated runtime still executes bytecode on the JVM, using class loading, JIT, and GC like any compatible Java runtime. `jlink` **does not compile application bytecode into a standalone native program**.

```text
Module descriptors + module-path + target JDK modules
                         │
                  jlink resolution
                         │
                  + linking plugins
                         │
             Runtime image for specific OS/arch
                         │
              bin/java + native libraries
                         │
              run application on target platform
```

Expected benefits typically include smaller distribution footprint, reduced surface of unneeded components, and consistent runtime management. **There is no guarantee** every application will see startup or memory reduced by a fixed percentage; measure results against the actual module set.

## 2. Distinguishing JDK, JMOD, Module, and JEP 493

| Term | Role | Can be absent from a JDK distribution? |
| --- | --- | --- |
| **JDK** | Includes compiler, tools, and a Java runtime | Serves as the source to run `jlink` |
| **JMOD** (`.jmod`) | Package holding JDK modules, including bytecode, resources, and appropriate native components | **Yes**: a JEP 493-enabled JDK may ship without JMODs |
| **Application module** | Module with `module-info.class`, packages, and `requires` | Application-specific, supplied via module path |
| **Runtime image** | Linking output containing JVM, selected modules, and transitive dependencies | Does not automatically contain all JDK tools |
| **JEP 493** | Allows `jlink` to obtain modules from **the JDK's own runtime image** instead of requiring JMODs | Depends on **JDK build-time configuration**, not a toggleable runtime flag |

Before JDK 24, common workflows sourced JDK platform modules from `$JAVA_HOME/jmods`. **JEP 493 changes this assumption**: a suitable JDK can link even **without a `jmods` directory**. The JEP's ~25% **JDK distribution** size-reduction goal does not imply every **custom runtime image** shrinks by 25%; results depend on vendor, packaging, selected modules, and plugins.

### 2.1. Checking Capability of the Exact JDK in Use

```bash
java --version
jlink --version
jlink --help
```

On a JEP 493-enabled JDK, `jlink --help` output may show:

```text
Capabilities:
      Linking from run-time image enabled
```

On a build without it enabled, it may show `disabled`. **Read the output of the actual tool**, rather than guessing solely from a "Java 24/25/27" version string. Vendors A and B may choose different build configurations; even products from the same vendor may release artifacts with different purposes.

If using PowerShell to filter:

```powershell
jlink --help | Select-String "Linking from run-time image"
```

This checks the **linking capability of the tool/JDK**, not whether the resulting runtime image runs on the target.

### 2.2. A `jmods` Directory Is Not Always Required

- **JDK with JMODs**: `jlink` can read packaged modules from there as before.
- **JDK without JMODs reporting capability enabled**: `jlink` can read platform modules from the JDK's current runtime image.
- **Neither JMODs nor suitable capability present**: do not expect platform module linking to succeed; use a different JDK/toolchain or a compatible JMOD bundle matching requirements.

**Do not create an empty `jmods` directory to "fix errors"**: it supplies neither JVM native libraries nor module data for linking. If JMODs are needed for a different target platform, obtain them from a **clearly sourced target JDK artifact**, rather than manually copying `.class` files from one JDK to another.

## 3. Limit One: Runtime Images Are Tied to Operating System and Architecture

A `.jar` using Java bytecode can run across many platforms that have a compatible JVM. A **runtime image**, however, contains the JVM executable and native libraries, so it depends on:

- **OS**: Windows, Linux, macOS, etc.
- **CPU architecture**: x86_64/amd64, aarch64/arm64, etc.
- **ABI / system libraries**: for example, a Linux build linked against glibc must not be assumed to run on Alpine/musl base images; system library versions and native dependencies also matter.
- **JDK implementation, vendor, build, and security updates**: determine the binaries/runtime used to build the image.
- **Application and its own native dependencies**: JNI, agents, drivers, codecs, cryptographic providers, and OS-dependent libraries.

| Linked image | Host machine | Conclusion |
| --- | --- | --- |
| Linux x86_64 with compatible native libs | Linux x86_64 with compatible ABI | **Can run**; still requires testing and system dependencies |
| Linux x86_64 | Windows x86_64 | **No**: different OS |
| Linux x86_64 | Linux arm64 | **No** without appropriate emulation/recompilation |
| Windows x86_64 | Suitable Windows x86_64 | **Can run**, subject to DLLs, environment, and security policies |
| macOS arm64 | macOS x86_64 | Not by default; verify actual binary/compatibility |
| Linux glibc x86_64 | Linux musl x86_64 | **Must not be assumed compatible**, despite matching CPU |

**Key takeaway:** sharing the same Java major version or CPU is **not enough** to guarantee a runtime image's binaries run properly. Components such as `libjvm.so`, `java.exe`, `libjli`, `libnio`, and native providers belong to the **target runtime**, not Java bytecode.

### 3.1. `--endian` Is Not an OS Selection Flag

`jlink --endian little|big` selects byte ordering for generated image sections per plugin contracts. It **does not** cause `jlink` to convert:

- ELF executables into Windows PE/`.exe`;
- Linux `.so` libraries into Windows `.dll`;
- x86_64 binaries into arm64 binaries;
- glibc into musl;
- native libraries of vendor A into vendor B.

Building an image **for another platform** requires **target-matching modules and native resources**. You cannot produce a Windows runtime simply by running `jlink --endian little` on a Linux JDK.

## 4. Limit Two: JMOD-less Does Not Mean Automatic Cross-Linking

JEP 493 lets a JDK build a runtime **for the exact platform packaged in that JDK**, rather than generating native components of another platform.

```text
Linux x86_64 build machine
     │
     ├── Linux x86_64 JDK, linkable-runtime enabled
     │      └── jlink reads modules from existing JDK runtime
     │             └── Linux x86_64 image        [correct]
     │
     └── Want a Windows x86_64 image?
            ├── Needs Windows x86_64 target modules/JMOD resources
            ├── Needs version + vendor compatible jlink/toolchain
            └── Test on Windows x86_64        [mandatory]
```

**Cross-linking** means running `jlink` on one host while drawing **JDK platform modules for a different target** to create the image. `jlink` can do this when matching **target JMODs** are available. The image cannot run natively on the host if OS/arch differs (e.g., `java.exe` will not run natively on standard Linux).

### 4.1. Conditional Cross-Link Example, Not a Universal Command

Suppose the host is Linux with an appropriate `jlink` installed, and `/opt/target-windows-jmods` contains **Windows x86_64 JMODs from the same vendor and exact JDK build**. Application module `com.example.runtime` is compiled in `mods/`.

```bash
# Use ONLY when compatible target Windows x86_64 JMODs are present.
jlink \
  --module-path "/opt/target-windows-jmods:mods" \
  --add-modules com.example.runtime \
  --launcher app=com.example.runtime/com.example.runtime.Main \
  --output image-windows-x64
```

After linking, this image is expected to contain `bin/java.exe` and `bin/app.bat` per the corresponding launcher mechanism; inspect the contents of `bin/`. **Do not run `image-windows-x64/bin/java.exe` directly on Linux** to "test compatibility"; move the artifact to a Windows x86_64 CI runner or target machine.

On **JDK 26 and later**, Oracle release notes state that during cross-linking, **standard and JDK modules must match the exact version and vendor of the running `jlink`**. Do not mix Windows JMODs from vendor B update `26.0.V` with `jlink` from vendor A update `26.0.U` and rely on them "both being Java 26." For applications targeting JDK 27, apply this rule even if a local test appears to succeed.

### 4.2. When Should Building on the Target Be Preferred?

If a pipeline deploys to **Linux amd64, Linux arm64, and Windows x64**, the simplest, easiest-to-verify strategy is:

1. Have a build runner (or trusted build environment) for **each OS/architecture/ABI**.
2. Install the chosen JDK vendor/update for that target.
3. Run `jlink` directly on the target platform.
4. Smoke test using **`bin/java` inside the new image** before packaging.
5. Label artifacts clearly by OS, arch, ABI, and JDK.

Cross-linking is useful when build centralization is genuinely required and you control matching target JMODs and toolchains. It adds artifact/versioning risk, so it is not necessarily the optimal default for every CI/CD pipeline.

## 5. Limit Three: Module Selection Determines Runtime Functionality

`jlink --add-modules` selects **root modules** and automatically resolves transitive `requires` under JPMS. However, a module set sufficient to **link** may not suffice for **all features** in the application to work.

For example:

- `java.base` is always needed, yet does not include `java.sql`, `java.net.http`, or `java.desktop`.
- Drivers and providers discovered via `ServiceLoader` may require separate provider modules.
- Extended character encodings may require `jdk.charsets`.
- Expanded locale data may require `jdk.localedata`.
- TLS/cipher capabilities, logging, JFR, management, and service providers can vary with the selected module set.
- Reflective loading, plugin discovery, and classes loaded from runtime config might not be fully determined by static dependencies.

| Need | Question before sealing image | Corresponding test |
| --- | --- | --- |
| HTTP client | Is `java.net.http` present? | Send HTTPS request against target CA/truststore |
| JDBC | Where are `java.sql` and the provider/driver deployed? | Connect to a real database through the connection pool |
| Charset | Is `jdk.charsets` needed? | Read/write using the business-required charsets |
| Locale | Are `jdk.localedata` and specific languages needed? | Format dates, currency, and region names |
| Security providers | Are actual providers in the module graph? | Instantiate required algorithms and perform TLS handshake |
| Observability | Are `jdk.jfr`, `jdk.management`, or agent support needed? | Verify recording/metrics/tracing in the target environment |
| Native I/O | Do drivers, JNI, and native libs match target OS/ABI? | Run integration tests on target, not unit tests alone |

### 5.1. `--bind-services` and Provider Modules

According to `jlink` documentation, `--bind-services` links additional service provider modules and dependencies. **However, it can enlarge the image** and in JMOD-less mode has a special restriction regarding `jdk.jlink` (see Section 7).

```bash
# Inspect providers recognized by jlink for a specific service.
jlink --suggest-providers java.security.Provider

# Use --bind-services only after evaluating added modules.
jlink --add-modules java.base --bind-services --output image-with-providers
```

The example above is an **optional illustration**, not a default production configuration. In practice, identify required providers, select modules explicitly, or audit `--bind-services` output. Avoid fixing every `ClassNotFoundException` with `--add-modules ALL-MODULE-PATH`, which forfeits minimal-image benefits and may not even solve third-party dependencies.

### 5.2. `jdeps` Is a Starting Point, Not Absolute Proof

```bash
# Example analyzing module dependencies of an application JAR.
jdeps --print-module-deps --recursive app.jar
```

`jdeps` inventories dependencies observable from bytecode, yet **can miss reflection, class names in configuration, dynamically loaded plugins/service providers, and native libraries**. If external JAR dependencies exist, supply an appropriate module/class path during analysis rather than assuming that because `jdeps` returns few modules, the runtime is guaranteed sufficient.

For modular applications, `module-info.java` should declare dependencies explicitly. Complex classpath framework integrations can use `jlink` to build a **runtime containing JDK modules** and ship application JARs outside the image; there is no need to force automatic modules into the image (`jlink` itself does not support linking automatic modules as explicit modules).

## 6. JDK 24 Practice: Creating and Verifying a Simple Image

Example of a small modular application **requiring no preview features**, runnable on JDK 24+.

### 6.1. Source Code

Directory structure:

```text
src/
└── com.example.runtime/
    ├── module-info.java
    └── com/example/runtime/Main.java
```

`src/com.example.runtime/module-info.java`:

```java
module com.example.runtime {
    requires java.logging;
}
```

`src/com.example.runtime/com/example/runtime/Main.java`:

```java
package com.example.runtime;

import java.util.logging.Logger;

public class Main {
    public static void main(String[] args) {
        Logger.getLogger(Main.class.getName()).info("Runtime image ready");
        System.out.println("Java: " + System.getProperty("java.version"));
        System.out.println("OS: " + System.getProperty("os.name"));
    }
}
```

### 6.2. Compiling and Linking on the Same Platform

The bash commands below run on a machine with **JDK 24** installed. They create files outside the lesson document scope if practiced by learners; **they are not commands for workers to run inside this repository**.

```bash
javac --release 24 \
  -d mods/com.example.runtime \
  src/com.example.runtime/module-info.java \
  src/com.example.runtime/com/example/runtime/Main.java

# Use a JDK where jlink can access platform modules
# from JMODs or from the runtime image per JEP 493.
jlink \
  --module-path mods \
  --add-modules com.example.runtime \
  --launcher app=com.example.runtime/com.example.runtime.Main \
  --no-man-pages \
  --no-header-files \
  --output image-local
```

When `--module-path mods` lacks Java platform modules, `jlink` must obtain them from **an appropriate accompanying JDK** (JMODs or runtime-linking capability). If an error occurs failing to resolve `java.base`, inspect the **JDK distribution + capability**, rather than assuming `module-info.java` is wrong.

### 6.3. Verifying the New Image

On Linux/macOS:

```bash
image-local/bin/java --version
image-local/bin/java --list-modules
image-local/bin/java -m com.example.runtime/com.example.runtime.Main
image-local/bin/app
```

On Windows, use the launchers in `image-local\bin\`, for example:

```powershell
.\image-local\bin\java.exe --version
.\image-local\bin\java.exe --list-modules
.\image-local\bin\java.exe -m com.example.runtime/com.example.runtime.Main
```

You should see `com.example.runtime`, `java.logging`, and `java.base` in the image's module list; version/OS must match the target binary. Running the application directly from the image's `bin/java` tests **the runtime actually being distributed**, instead of accidentally running the global `java` on the dev machine.

**Dependency explanation:** module `com.example.runtime` `requires java.logging`; `java.base` is read implicitly by all modules. `jlink` includes required modules along the graph, so manually adding all transitive modules is unnecessary.

## 7. Specific Limitations of Runtime-Image Linking Mode (JEP 493)

### 7.1. Do Not Assume `jdk.jlink` Can Be Linked into the Output

On a **JDK without packaged JMODs** that supports linking from the runtime image, the JDK's `jdk.jlink` module itself holds auxiliary data for linking from the current runtime. By design, **packaging `jdk.jlink` into the output runtime image to keep linking across multiple hops is not supported**.

An operation pulling `jdk.jlink` into the image may encounter an error similar to:

```text
This JDK does not contain packaged modules and cannot be used
to create another image with the jdk.jlink module
```

This is a limitation of the **JDK build type and module set**, not an indication that Java 24 lacks `jlink` support. Subsequent linking runs should use an **appropriate original JDK**, rather than expecting a newly created minimal image to carry linker/module data.

### 7.2. `ALL-MODULE-PATH` Is No Substitute for Module Design

In JEP 493-enabled JDKs, the command:

```bash
jlink --add-modules ALL-MODULE-PATH --output image-all
```

can be rejected if `--module-path` is not specified per current tool rules. Some older guides assumed it implicitly resolved `$JAVA_HOME/jmods` even when the JDK **no longer includes that directory**.

**Sustainable approach:** select **required root modules** (e.g., `java.base`, `java.logging`, app modules) and check service providers. If a nearly full JDK is required, consider using a supported JDK distribution rather than a "minimal custom image" containing nearly all modules.

### 7.3. Do Not Copy Workarounds for a Historical `jpackage` Bug Forever

In early Temurin JDK 24 releases, `jpackage` could indirectly pull in `jdk.jlink` while linking service providers and hit the restriction above. According to Adoptium, bug **JDK-8345185** was fixed in **JDK 24.0.2 (07/2025)**. When facing similar errors in newer tools:

1. Check the exact version of the JDK/`jpackage`.
2. Inspect the actual module graph pulled into the image.
3. Test a patched JDK release and review its release notes.
4. Avoid turning a workaround meant for **JDK 24.0.0/24.0.1** into a permanent rule for JDK 25–27.

## 8. Configuring Image Optimization: Choose by Purpose, Not Habit

Common options:

| `jlink` option | Effect | Risks/testing conditions |
| --- | --- | --- |
| `--add-modules ...` | Selects root modules | Missing modules on dynamic code paths |
| `--module-path ...` | Selects source for app modules/target JMODs | Mixing vendor, update, or OS/arch |
| `--bind-services` | Links service provider modules | Increases image size; may pull `jdk.jlink` in JMOD-less mode |
| `--launcher name=module/main` | Creates an application launcher | JVM options when invoking launcher must be configured properly |
| `--strip-debug` | Strips debug information | Harder stack/production diagnostics if stripped too aggressively |
| `--no-header-files` | Removes C/C++ headers from runtime | Unsuitable if image is used to build native JNI code |
| `--no-man-pages` | Removes man pages | Usually fine for runtime deployment |
| `--include-locales=vi,en` | Keeps specific locale data | Requires adding `jdk.localedata`; test formatters |
| `--compress` | Compresses resources in runtime image | Trade-off between disk size, decompression time, and footprint |
| `--limit-modules` | Limits the universe of observable modules | Can break resolution of dynamic modules/plugins |

### 8.1. Do Not Carry JDK 24 Compression Syntax to JDK 26–27 Without Checking

Per the **JDK 24** `jlink` manual, valid syntax includes:

```bash
# For JDK 24 jlink:
jlink --add-modules java.base --compress=2 --output image-24
```

In **JDK 26** and newer documentation, `--compress=zip-0` through `zip-9` is the recommended form; older values `0`, `1`, and `2` are marked **deprecated** and may be removed in the future.

```bash
# For JDK 26+ jlink supporting the new syntax:
jlink --add-modules java.base --compress=zip-6 --output image-new
```

Do not apply `zip-6` across all JDK 24 builds without verifying tool support; likewise, do not write new JDK 27 tutorials using `--compress=2` as the default syntax. Check `jlink --help` and `jlink --list-plugins` in the real environment.

### 8.2. Locales and Charsets: Controlled Example

```bash
jlink \
  --add-modules java.base,jdk.localedata,jdk.charsets \
  --include-locales=vi,en \
  --no-man-pages \
  --output image-localized
```

The example requires a JDK containing those modules; the runtime may be larger than an image with only `java.base`. In tests, exercise real locales:

```java
var formatter = java.text.NumberFormat.getCurrencyInstance(
        java.util.Locale.forLanguageTag("vi-VN"));
System.out.println(formatter.format(123456.78));
```

**Do not conclude all locales are supported from a single formatting test**, because data and service providers can vary across JDKs. Footprint optimization must go hand in hand with a **locale/charset matrix matching product requirements**.

## 9. Java Version and Preview Compatibility in Output Images

A runtime image carries the **linked JVM version** and does not alter classfile compatibility rules:

- An app built with `javac --release 24`, class version **68.0**, can run on a compatible Java 24+ runtime image (given the required APIs/modules).
- **Java 24 preview** bytecode (`68.65535`) can only be loaded by a **Java 24 JVM with `--enable-preview`**. A Java 25/26/27 image cannot load Java 24 preview markers simply by passing the newer release's preview flag.
- Features finalized in Java 25 still require **updating source and recompiling** if the Java 24 artifact used preview classes; `jlink` does not "repair" preview markers.
- If an app uses **Stream Gatherers or the Class-File API finalized in JDK 24**, a Java 21 image lacks those APIs. Lowering the `.class` major version does not conjure up missing modules/APIs.

Therefore, when building a runtime image:

```text
Choose minimum Java runtime
        │
        ├── Compile with --release matching target
        ├── Check preview/bytecode + dependencies
        ├── Select linking JDK matching version/vendor/platform
        ├── Link and test module graph
        └── Test image/bin/java directly on target OS/CPU
```

**Do not** use `--enable-preview` to work around a missing-module error from `jlink`; those are two completely unrelated mechanisms.

## 10. Security and Operations: Runtime Images Do Not Auto-Receive Patches

According to official `jlink` documentation, **developers are responsible for updating custom runtime images**. An image built from JDK 24.0.x will not automatically update its JVM when the host installs JDK 25 or JDK 27 externally. Native binaries and libraries inside the image are a **snapshot of the JDK at link time**.

Operational processes should record:

- Vendor, **full** version (including update/build), OS, CPU arch, and ABI/base runtime image.
- Module list: exported from **`image/bin/java --list-modules`**.
- Source revision, JAR and dependency checksums, and image checksum.
- Enabled `jlink` plugins, compression, service binding, locales/charsets, and JVM options.
- Required security patches and **image rebuild** schedule aligned with JDK updates.
- Minimum test suite and rollback plan when a new image fails.

Do not assume a smaller image automatically means "more secure" by a single metric: removing unused modules reduces some deployed components, yet the JVM, native libs, TLS configuration, CA certificates, and dependencies still require maintenance.

### 10.1. Minimal Images Still Have External Non-JVM Dependencies

When deploying in slim containers, verify actual external dependencies:

- Dynamic linker and C runtime matching the target Linux distribution.
- Required CA/truststore and TLS certificates; changes to truststore sources must be tested.
- `tzdb` files and locale data if the application uses local date/time or formatters.
- Native libraries from JNI/FFM/drivers; file permissions and `System.loadLibrary` loading behavior.
- Process permissions, log/temp write paths, config files, and environment variables.
- Whether agents/observability are supported within the stripped-down runtime.

For instance, a Java image might run `System.out.println("OK")` yet fail during a **TLS handshake or JDBC connection** because providers/CAs/native dependencies differ from the dev environment. That is why testing must cover business flows, not merely `java --version`.

## 11. Multi-Platform CI/CD: Designing Artifacts by Target

A sample pipeline:

```text
Source code + locked dependencies build
                    │
          Compile + unit tests
                    │
             JDK / release policy
                    │
        ┌───────────┼───────────────┐
        │           │               │
  Linux amd64    Linux arm64     Windows amd64
  (glibc/musl?)  (glibc/musl?)    (Windows DLL?)
        │           │               │
    jlink JDK    jlink JDK       jlink JDK
    for target   for target      for target
        │           │               │
   Smoke test    Smoke test      Smoke test
   on target     on target       on target
        │           │               │
        └───────────┼───────────────┘
             Store artifacts labeled
             vendor + version + OS + arch
                    │
                Deploy + monitor
```

**Merely tagging a Docker image `--platform linux/arm64` is insufficient** if the JVM binary inside was still generated for x86_64. Build tooling must genuinely use **target modules/native resources**. Test on runners/VMs/containers providing the matching target environment.

Pre-release checklist:

1. Are `jlink --version`, `java --version`, and `jlink --help` saved in CI logs?
2. Is the module set accurate, without using `ALL-MODULE-PATH` to mask missing dependencies?
3. Do OS/architecture/ABI of the image match the target; if cross-linking, are full **target JMODs** present?
4. For JDK 26+ cross-linking, have **exact vendor + update version** been confirmed?
5. Have all required codecs/charsets/locales/providers/TLS/JDBC/observability features been tested?
6. Have `image/bin/java --list-modules` and smoke/integration tests run on the target?
7. Is there a JDK security-update policy to rebuild images promptly?
8. Are metadata, checksums, SBOM (if required by the organization), and a rollback plan in place?
9. Were size, startup, and RSS/CPU measured on the real image without conflating them with the JEP 493 build-size goal?
10. Have license/legal files, file ownership, and packaging permissions been checked?

## 12. Common Error Troubleshooting Guide

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `jlink` cannot find `java.base` | Missing JMODs and JDK lacks/cannot access runtime-linking capability | Select a suitable JDK build; check `jlink --help` and module path |
| Image missing `java.sql`/service provider | Insufficient root modules selected for runtime paths | Adjust `--add-modules`, inspect `ServiceLoader`, run integration tests |
| `ALL-MODULE-PATH` reports needing `--module-path` | JMOD-less JDK and current `jlink` rule | Define root modules; if `ALL-MODULE-PATH` is truly needed, specify a valid module path |
| Cannot link image containing `jdk.jlink` | JEP 493 restriction from JDK lacking packaged modules | Do not create multi-hop linker images; use original JDK |
| Older JDK 24 `jpackage` fails due to `jdk.jlink` | Known bug in some early 24 releases | Upgrade to fixed **24.0.2+** or a supported JDK |
| Cross-linked from Linux to Windows and fails to run on Linux | Image rightly contains a Windows runtime | Test on Windows target; do not run Windows binaries on Linux |
| Cross-linking rejected on JDK 26/27 | Target JMOD version/vendor mismatches `jlink` | Pair exact compatible vendor/update/build per specification |
| `UnsatisfiedLinkError` on target | Wrong OS/CPU/ABI or missing native library | Build from target modules; verify native deps and target base |
| App runs `--version` yet HTTP/TLS fails | Missing provider, CA, module, or service binding | Test HTTPS/TLS execution path; check runtime security config |
| `ClassNotFoundException` loading plugin | Reflection/dynamic loading omitted from module graph | Verify runtime classpath/module path and actual dependencies |
| `--compress=2` gives deprecation warning | Using old compression syntax on newer `jlink` | For JDK 26+, prefer `zip-0`..`zip-9` |
| Image misses CVE patches even after host updates JDK | Runtime image holds an older JVM snapshot | Rebuild and redeploy image from the updated JDK |

## 13. Applied Exercises

**Exercise 1 — Identify capability accurately.** On two JDKs from different vendors on the same Java 24 release (if available), run `jlink --help`. Record enabled/disabled, whether `jmods` exists, and explain why you cannot infer it from the version.

**Exercise 2 — Minimal image.** Compile `com.example.runtime` as in Section 6, link, run `image-local/bin/java --list-modules`, and explain why `java.logging` was included via `requires`.

**Exercise 3 — Test removing modules.** Create an image with only `java.base`, then run a task using `java.net.http.HttpClient`. Predict the error beforehand; then re-link with the appropriate module and test real HTTP.

**Exercise 4 — Platform dependence.** Explain why a Linux x86_64 image cannot run directly on Windows x86_64 or Linux arm64, and why `--endian` cannot resolve the difference.

**Exercise 5 — Cross-linking.** Design a pipeline creating a Windows x64 image on a Linux build server using target JMODs; list the metadata that must be recorded and how strict version/vendor checks apply on JDK 26+.

**Exercise 6 — Providers.** For an application using `ServiceLoader`, UTF-8, and a legacy charset, predict what `jdeps` will and will not detect. Design integration tests for service providers and charsets.

**Exercise 7 — Optimizing footprint.** Compare a default image, an image with `--strip-debug --no-man-pages --no-header-files`, and an image adding `jdk.localedata`. Measure size, memory, startup, and diagnostic trade-offs.

**Exercise 8 — Upgrading JDK.** A runtime image was linked from JDK 24 with an app using Java 24 preview features. When upgrading to JDK 27, what must change in source/bytecode, linking JDK tool, module set, and CI tests?

**Exercise 9 — Operations.** Propose how to update custom runtime images for each Critical Patch Update independently of the host JDK. Classify tests to run before and after deployment.

## 14. Official Sources and Actively Maintained Documentation

1. [OpenJDK JEP 493 — Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493): rationale and limitations of linking from runtime image, configuration choice when **building the JDK**.
2. [Oracle — JDK 24 jlink command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html): `--module-path`, `--add-modules`, `--launcher`, service binding, compression, and JDK 24 syntax.
3. [Eclipse Adoptium — Eclipse Temurin JDK 24 enables JEP 493](https://adoptium.net/en-GB/news/2025/03/eclipse-temurin-jdk24-JEP493-enabled): example of capability enabled, JMOD-less distribution, cross-linking with target JMODs, `jdk.jlink` limit, and fixed `jpackage` bug.
4. [Dev.java — Creating Runtime and Application Images with JLink](https://dev.java/learn/creating-runtime-and-application-images-with-jlink/): module images, root modules, service providers, cross-platform images from target JMODs, and testing.
5. [Oracle — JDK 26 jlink command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html): current syntax and deprecation notices for legacy compression levels.
6. [Oracle — JDK 26 Release Notes, JDK-8347831](https://www.oracle.com/java/technologies/javase/26all-relnotes.html): **stricter version checking when cross-linking**, exact version and vendor for standard/JDK modules.
7. [Oracle — JDK 27 jlink command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): checking flags and plugins on the newer JDK before adding to CI/CD.
8. [Oracle JDK 24 — jpackage Image and Runtime Modifications](https://docs.oracle.com/en/java/javase/24/jpackage/image-and-runtime-modifications.html): how `jpackage --runtime-image` consumes a pre-linked custom runtime.
9. [Oracle — The jdeps Command, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html): static dependency analysis before linking, combined with integration tests for dynamic dependencies.

**Remember:** `jlink` assembles **a JVM and module set for a specific platform**. **JEP 493** only enables a JDK to link without packaged JMODs when the vendor enables the capability; it does not add native modules for another OS, auto-update runtime images, or remove the requirement for an accurate module graph. On JDK 26+, cross-linking requires **exact version and vendor matching**, followed by testing directly on the target OS/architecture. A small module set is a starting point; **correct functionality, right platform, security patches, and real-environment verification** make a runtime image ready for deployment.
