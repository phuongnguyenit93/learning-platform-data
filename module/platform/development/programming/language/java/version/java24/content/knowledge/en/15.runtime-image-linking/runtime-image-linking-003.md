# JDK Build Conditions Supporting `--enable-linkable-runtime`

> **Chapter:** Runtime Image Linking · **Module:** `JAVA_VERSION_JAVA24` · **Updated:** November 29, 2026.  
> Focuses on **JEP 493 — Linking Run-Time Images without JMODs** in Java 24: why some JDKs can run `jlink` **without a `jmods` directory**, how to accurately detect the capabilities of the **JDK build in use**, linking/packaging limitations, and testing workflows on currently supported JDK releases. This mechanism is a build/runtime tooling enhancement; it is not a preview language feature and not a JVM flag that can be enabled at program runtime.

## 1. Key Point to Remember: This Is a **JDK Build** Option, Not a `jlink` Command Option

**`--enable-linkable-runtime` is passed to the `configure` step when building a JDK distribution from OpenJDK source.** It instructs the build system to produce a JDK whose runtime image contains the data needed for `jlink` to **link from that runtime image itself**, instead of having to retrieve all JDK modules from separately packaged `.jmod` files.

It is **not** an option passed to `java`, `javac`, `jpackage`, or `jlink` when an ordinary user creates a custom image.

```text
CORRECT (building OpenJDK from source):
    bash configure --enable-linkable-runtime
    make images

CORRECT (using a JDK build with the capability):
    jlink --add-modules java.base,java.logging --output app-runtime

INCORRECT (confusing build option with jlink option):
    jlink --enable-linkable-runtime --add-modules java.base --output app-runtime

INCORRECT (confusing with a JVM/preview flag):
    java --enable-linkable-runtime -jar app.jar
```

**Distinguishing three layers:**

| Layer | Deciding component | Signs/checks |
| --- | --- | --- |
| **Building the JDK** | Vendor or builder enables `--enable-linkable-runtime` in `configure` | Resulting JDK supports runtime-image linking; not present by default across all vendors |
| **Using the `jlink` tool** | `jlink` has the capability and finds appropriate modules | `jlink --help` shows `Linking from run-time image enabled`; `jlink --verbose` shows module source |
| **Running the application** | JVM in the custom runtime contains the required modules/dependencies | `app-runtime/bin/java --list-modules` and application integration tests |

JEP 493 reduces **duplication of modules already present in `lib/modules` and `jmods/*.jmod` files**. It **does not alter** application business logic, bytecode, Java APIs, GC, virtual threads, AOT, or cryptographic policies. `jlink` remains the tool that creates a runtime image from a set of modules and transitive dependencies.

Sources: [JEP 493](https://openjdk.org/jeps/493), [Oracle — The Arrival of Java 24](https://blogs.oracle.com/java/the-arrival-of-java-24), [Adoptium — Eclipse Temurin JDK 24 enables JEP 493](https://adoptium.net/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled).

## 2. Before and After JEP 493: JMOD Differs from Runtime Image

A traditional JDK has two forms containing module contents:

- **`lib/modules`** of the runtime image: data the JVM uses to run Java modules; inspectable via `java --list-modules` or the `jrt:/` filesystem.
- **`jmods/*.jmod`**: modules packaged separately for `jlink` to create custom images; besides classes/resources, they hold native data and metadata for image generation.

In older JDKs, `jlink` typically had to read JMODs to build custom runtimes. This caused **storage duplication** when the JDK already contained module contents inside its runtime image.

```mermaid
flowchart LR
    A["Traditional JDK"] --> B["lib/modules for JVM execution"]
    A --> C["jmods/*.jmod for jlink"]
    C --> D["jlink"]
    D --> E["Custom runtime image"]

    F["JDK built with JEP 493"] --> G["lib/modules + data for runtime linking"]
    G --> H["jlink of the same JDK"]
    H --> I["Custom runtime image without needing JDK JMODs"]
```

JEP 493 allows a JDK to be built differently: embedding additional data for `jlink` inside its own runtime image while **allowing packaged JMODs to be omitted** from the released JDK bundle. Per the JEP's goal, eliminating this duplication can reduce JDK size by **around 25%** under suitable conditions; actual numbers depend on packaging/distribution methods and compression levels.

**Conceptual boundaries to remember:**

1. **Missing `jmods` does not necessarily mean an error.** A JDK capable of linking from its runtime image still creates custom runtimes normally.
2. **Having `jmods` does not mean JEP 493 is enabled.** A traditional JDK still uses `jlink` properly when JMODs are present.
3. **Having neither `jmods` nor runtime-linking capability** signals that the JDK/runtime image in use may **lack sufficient input to create a custom runtime**; a suitable full JDK is required.
4. **Linking from runtime does not mean linking from any arbitrary runtime image.** JEP 493 allows `jlink` to consume the **runtime image of the JDK containing `jlink` itself**, not to point `--module-path` at an arbitrary runtime image and treat it as JMODs.
5. **Having the `jdk.jlink` module in a JDK is not enough** if the runtime image itself was not prepared for re-linking; you must check the capability.

## 3. Practical Conditions: Java Version + Build Configuration + Distribution

JEP 493 is present in **JDK 24** but is **opt-in at JDK build time**. OpenJDK's source build configuration **does not enable it by default**; vendors may choose to enable it or not. Do not infer the capability from the words "OpenJDK", "Java 24", "LTS", or from `java -version` alone.

| JDK / situation | What can be concluded? | How to decide |
| --- | --- | --- |
| **Any JDK 24** | JEP 493 exists as a feature; **unknown whether the vendor enabled it** | Run `jlink --help`, then test linking |
| **Eclipse Temurin 24.0.0+36 and corresponding 24 updates** | Adoptium confirms runtime image linking is **enabled** and `jmods` is omitted from the default archive | Can use `jlink` without JMODs for native platform; verify the exact release |
| **Eclipse Temurin 25 LTS** | Adoptium continues enabling JEP 493, **`jmods` omitted by default** | Better suited than JDK 24 for environments needing a supported JDK |
| **JDK 26/27 from another vendor** | Tooling can support it, but **status depends on the specific build** | Do not guess: read vendor docs, check capability, and test |
| **Traditional JDK with `jmods`** | `jlink` can still create images via JMODs even if runtime-image linking capability is disabled | Still a valid option |
| **Runtime image created by `jlink`** | Typically an image solely for **running applications**, not a full build environment | Do not assume it can be used to link again |

**Evidenced vendor example:** Adoptium announced that **Temurin 24** has JEP 493 enabled, with **archive size roughly 35% smaller** and **installed size roughly 15% smaller**, and no `jmods` directory in the default distribution package. These are specific figures for Temurin, **not a guaranteed reduction for every JDK**. Adoptium also confirmed Temurin 25 retains this setup.

Sources: [Adoptium — Temurin 24 & JEP 493](https://adoptium.net/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled), [Adoptium — Temurin 25 Available](https://adoptium.net/news/2025/09/eclipse-temurin-25-available/), [Oracle Java 24 announcement](https://www.oracle.com/news/announcement/oracle-releases-java-24-2025-03-18/).

**Recommendation as of 11/2026:** JDK 24 is a non-LTS release past its regular support window. For new pipelines, select a **still-updated JDK** (such as JDK 25 LTS), then verify the capability on the exact **vendor binary + version/update + OS/architecture** used on the build agent.

## 4. Checking Whether a JDK Supports Linking from Runtime

Before changing a pipeline, confirm **exactly which `jlink`** is being invoked. On machines with multiple JDKs, `java` and `jlink` may come from two different directories.

### 4.1. Linux/macOS

```bash
command -v java
command -v javac
command -v jlink
java -version
jlink --version
jlink --help
```

At the end of `jlink --help` output on a build supporting JEP 493, look for the line:

```text
Capabilities:
      Linking from run-time image enabled
```

Quick check command:

```bash
jlink --help | grep -F "Linking from run-time image enabled"
```

If that line is missing, **do not claim JEP 493 is enabled**. In that case, try linking via JMODs if present, or obtain a JDK build with the feature enabled from the vendor.

Check the JMODs directory of the selected JDK:

```bash
ls "$JAVA_HOME/jmods"
```

If the directory does not exist, you cannot immediately conclude the JDK is broken. Cross-check with `jlink --help`.

### 4.2. Windows PowerShell

```powershell
Get-Command java
Get-Command javac
Get-Command jlink
java -version
jlink --version
jlink --help | Select-String "Linking from run-time image enabled"

# Check JMODs for the exact JDK.
Test-Path "$env:JAVA_HOME\jmods"
```

If `Get-Command java` and `Get-Command jlink` point to two different JDKs, prefer invoking them using absolute paths to the same selected JDK (`$env:JAVA_HOME\bin\jlink.exe` or `$JAVA_HOME/bin/jlink`), verify permissions, and only then link.

### 4.3. Safe Functional Test

Create an output directory that **does not yet exist** and does not collide with any runtime/image in use:

```bash
jlink --add-modules java.base,java.logging \
      --output ./demo-runtime-link \
      --verbose

./demo-runtime-link/bin/java --version
./demo-runtime-link/bin/java --list-modules
```

In Windows PowerShell (single line, avoiding line-continuation pitfalls):

```powershell
jlink --add-modules java.base,java.logging --output demo-runtime-link --verbose
.\demo-runtime-link\bin\java.exe --version
.\demo-runtime-link\bin\java.exe --list-modules
```

**Expected result:** `java.base` and `java.logging` appear in the module list, along with any transitive dependencies. The `--verbose` output reveals which source was used for linking.

When using a JDK **without JMODs but with JEP 493 enabled**, `--verbose` may show:

```text
Linking based on the current run-time image
java.base jrt:/java.base (run-time image)
java.logging jrt:/java.logging (run-time image)
```

When JMODs are selected on the module path, `jlink` can read from JMODs instead of the runtime image, even on a JDK that also has the runtime-linking capability. **A successful command does not by itself prove JEP 493 was used**: check the capability, the source shown by `--verbose`, and the build layout.

Sources: [Adoptium — test guide and output from Temurin 24](https://adoptium.net/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled), [Oracle — jlink reference JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html).

## 5. So Where Must `--enable-linkable-runtime` Appear?

This option only concerns **those building the JDK from source** — such as vendors, toolchain teams, or individuals building OpenJDK themselves. For an OpenJDK source/build system corresponding to JEP 493:

```bash
# Run inside an OpenJDK source tree of the appropriate release.
bash configure --enable-linkable-runtime
make images
```

The `configure` step configures creating a runtime image **capable of serving as a source for `jlink`**; `make images` builds the corresponding JDK. In the OpenJDK build process, this drives the options when creating the JDK image (internally using `--generate-linkable-runtime`) and by default **does not retain packaged JMODs** in the resulting JDK under this configuration.

Notes:

- **`--enable-linkable-runtime`** is an option **of the JDK build system**, not a runtime or `jlink` flag.
- Configuration **can vary by source branch, vendor, and update**; read the build documentation for the specific distribution. Do not slip internal `jlink` options into user commands merely to work around an unsupported vendor binary.
- OpenJDK source builds **do not** enable runtime linking by default; there is also a build option controlling whether packaged modules are retained. Thus, the presence or absence of `jmods` does not uniquely confirm or refute the capability.
- If you have no need or mandate to build a JDK yourself, **do not compile the JDK just to get this feature**: using a verified, actively updated vendor release is far easier to maintain.
- After building, you must **re-check `jlink --help` and run a `jlink` smoke test** on the actual JDK, rather than relying solely on `configure` completing without error.

Refer to the [OpenJDK build configuration](https://github.com/openjdk/jdk/blob/master/make/autoconf/jdk-options.m4) source (sections on `linkable-runtime` and packaged modules) and [JEP 493](https://openjdk.org/jeps/493). The option names discussed here are **architectural knowledge**, while actual JDK build commands should follow the official build instructions for the exact tag/release.

## 6. In What Order Does `jlink` Search for Modules?

A `jlink` invocation can draw inputs from:

1. **JMOD files** of the JDK (or from specified paths) — still the traditional path.
2. **Modular JARs or exploded modules** supplied by the application via `--module-path`.
3. **The runtime image of the JDK containing `jlink` itself** — **only when the build supports JEP 493** and needs to locate JDK modules such as `java.base` from there.

When the `java.base` module is already provided on the module path, `jlink` processes that module source instead of falling back to the runtime image. With a JMOD-less linkable JDK, you can place the **application's modular JARs** on `--module-path` and let `jlink` take the remaining JDK modules from the current image.

### 6.1. Named Module Example

A very small Java program:

```text
src/
  com.example.greeting/
    module-info.java
    com/example/greeting/Main.java
```

`module-info.java`:

```java
module com.example.greeting {
    requires java.logging;
}
```

`Main.java`:

```java
package com.example.greeting;

import java.util.logging.Logger;

public class Main {
    private static final Logger LOG = Logger.getLogger(Main.class.getName());

    public static void main(String[] args) {
        LOG.info("Hello from custom linked runtime");
    }
}
```

Compile into an exploded module directory and create the image:

```bash
javac -d mods/com.example.greeting \
    src/com.example.greeting/module-info.java \
    src/com.example.greeting/com/example/greeting/Main.java

jlink --module-path mods \
      --add-modules com.example.greeting \
      --launcher hello=com.example.greeting/com.example.greeting.Main \
      --output greeting-image \
      --verbose

./greeting-image/bin/hello
./greeting-image/bin/java --list-modules
```

This example **does not assume JMODs are present** if the build has JEP 493 enabled: `jlink` can take `java.base`/`java.logging` from the running runtime image. On a traditional JDK with JMODs, the same example still works via JMODs. The `mods` directory needs to contain the compiled `com.example.greeting` module; the paths shown are for Linux/macOS and need Windows path separators on Windows.

**What to verify:** the output runtime image must contain the `hello` launcher, `com.example.greeting`, and `java.logging`. Do not assume that just because `java.base` is present, an application using JDBC, HTTPS, non-default charsets, or JSON providers will work.

### 6.2. `ServiceLoader` and Dynamically Loaded Modules

`jlink` links **static** dependencies from module descriptors. Libraries using `ServiceLoader`, locale data, TLS providers, JDBC drivers, reflection, resource bundles, or native libraries may need modules/providers outside the `requires` graph.

- Check `jdeps --print-module-deps` to estimate module dependencies, though its output **does not replace runtime testing** for reflection, `ServiceLoader`, or dynamically loaded libraries.
- Required modules can be added via `--add-modules`, and `--bind-services` may be considered depending on deployment policy.
- **Specifically when linking from a runtime image:** `--bind-services` can pull in unexpected providers/modules; if that leads to `jdk.jlink`, it can hit JEP 493's restriction on **not re-linking the `jdk.jlink` module**.
- Do not strip all locale/crypto/charset modules simply because "hello world" runs; test the application's actual functionality.

## 7. Important Current Limitations of JEP 493

### 7.1. Cannot Use Source Runtime-Image Linking to Include `jdk.jlink` in a New Image

A linkable JDK contains special data serving `jlink`. When **reading JDK modules from its own runtime image** under JEP 493, the tool **does not allow linking `jdk.jlink` into the resulting custom image**. Thus, the created image does not become a JDK "usable to link yet another image" in this manner (*multi-hop jlink*).

Typical error message:

```text
This JDK does not contain packaged modules and cannot be used to create
another image with the jdk.jlink module
```

This is a **design limitation**, not a missing `--enable-preview` or a misspelled module name. The workaround is to build a minimal runtime **containing only the modules the application needs**, without requiring `jdk.jlink` in the output; or to use an appropriate JMOD set if the business case genuinely requires a runtime containing the link tool.

**Note on `jpackage`:** an integration bug in `jpackage` in early JDK 24 builds could cause it to inadvertently require `jdk.jlink` via service binding; Adoptium notes bug **JDK-8345185** was fixed in **JDK 24.0.2 (July 2025)**. Do not reuse old workarounds as current recommendations. For production environments, use an updated JDK; if issues occur, check the release notes/JDK bugs of that specific version.

Source: [Adoptium FAQ JEP 493](https://adoptium.net/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled).

### 7.2. `ALL-MODULE-PATH` Behavior Changed Starting in JDK 24

In JDK 24 onward, the command:

```text
jlink --add-modules ALL-MODULE-PATH --output everything
```

is no longer a valid way to implicitly include all JDK modules as in older examples: **`ALL-MODULE-PATH` requires specifying `--module-path` explicitly**. On a JDK with a `jmods` directory, you can specify the corresponding module path. If the vendor omitted `jmods`, **merely changing the flag is not enough** — choose a **meaningful set of root modules** such as `java.base,java.logging,java.net.http` or the application module, rather than "every module" while expecting a small image.

This is a JDK 24 tool behavior change and **does not** imply every build has JEP 493 enabled. Sources: [Oracle JDK 24 Release Notes — JDK-8345259](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [Adoptium FAQ](https://adoptium.net/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled).

### 7.3. Cross-Linking to Another OS/Architecture Still Requires Target JMODs

JEP 493 enables linking from **the runtime image of the currently running JDK**. It **does not** generate **Windows** native libraries and launchers when the source is only a **Linux** runtime image. If cross-platform linking is needed (e.g., Linux x64 → Windows x64), obtain the **target system's JMOD set** and specify `--module-path` explicitly.

Adoptium documents fetching a **separate JMOD bundle** from its API for Temurin cross-linking. Ensure the JMOD bundle matches the **JDK version, vendor, and target architecture**. According to [Oracle JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html), cross-linking checks have **tightened**: standard/JDK modules must match the **exact vendor and version/update of the `jlink` tool**, because class/resource optimization pipelines can depend on the exact JDK build.

Illustrative example, assuming you **already have** target JMODs **matching the `jlink` release**:

```bash
# HYPOTHETICAL PATHS: do not mix JMOD bundles from different vendors/builds.
./host-jdk/bin/jlink \
    --module-path ./target-windows-x64-jmods \
    --add-modules java.base,java.logging \
    --output ./windows-x64-runtime
```

The output above is a **Windows image** and cannot be run on a Linux build agent to verify `java.exe`; it must be copied to a Windows x64 machine for smoke/integration testing. Do not interpret `--endian` as a "cross-platform compiler": that flag does not generate native libraries for another platform.

### 7.4. Do Not Choose a JDK Vendor Solely Based on Linking Capability

Two JDKs can both succeed with `jlink` while differing in security support, licensing, CPU targets, TLS/crypto providers, container images, and update lifecycles. For this Java 24 module, evaluate each feature separately:

| Capability | Relation to runtime-linking |
| --- | --- |
| **Stream Gatherers JEP 485** | **Standard API since Java 24**, independent of `--enable-linkable-runtime` |
| **Class-File API JEP 484** | **Standard API since Java 24**, does not require linkable-runtime mode |
| **JEP 491 (virtual threads in `synchronized`)** | JVM enhancement since Java 24; pinning/monitor behavior does not determine JMODs |
| **AOT Class Loading & Linking JEP 483** | JVM startup optimization mechanism, **distinct** from `jlink` creating runtime images |
| **PQC JEP 496/497** | Cryptographic algorithms/providers; when creating custom images, verify included security providers |
| **`jdk.incubator.vector`** | **Incubator** module; image only includes it if requested and present |
| **Structured Concurrency** | Still preview in JDK 27; not automatically enabled just because `java.base` is in the image |

In particular, **JEP 483 AOT Class Loading & Linking** and **JEP 493 Linking Run-Time Images without JMODs** both arrived in Java 24, yet they are **two separate mechanisms**. AOT deals with preparing/loading/linking classes at JVM startup; `jlink` selects and assembles **modules and resources** into a runtime image. Do not say "enabling JEP 493 produces a native executable" or "a runtime image pre-links all application classes."

## 8. Configuring a Build Pipeline Properly for Java 25/27

### CI Workflow to Implement

```mermaid
flowchart TD
    A["Choose vendor + JDK update + OS/arch"] --> B["Record java/jlink --version"]
    B --> C["Check jlink --help and jmods"]
    C --> D{"Runtime link capability or matching JMODs present?"}
    D -- "No" --> E["Use a JDK distribution with appropriate inputs"]
    D -- "Yes" --> F["List app modules + providers + native dependencies"]
    F --> G["jlink --add-modules ... --output image"]
    G --> H["Run image/bin/java --list-modules"]
    H --> I["Run app smoke + integration + security tests"]
    I --> J["Save artifact, checksum, provenance, and release"]
```

**To reproduce builds accurately**, record:

- JDK vendor, `java.runtime.version`, build metadata, update, and architecture—not just the Java major version.
- Input type used by `jlink`: JMODs or runtime image (via `--verbose`).
- Root modules in `--add-modules`, `--module-path` contents, `--bind-services` option, and plugins.
- OS/architecture, runtime image checksum, and actual modules present in the output.
- Tested capabilities: HTTPS/TLS, locale/charset, JDBC/native libraries, reflection/`ServiceLoader`, logging/JFR, I/O, and container execution.

Do not rely on a smaller archive size as proof that an image is complete or secure. **Runtime images produced by `jlink` must be rebuilt and re-released when the JDK receives security patches**; they do not self-update like a JDK installed on a build machine.

### Option Differences to Watch in Newer JDK Releases

In the **JDK 27** `jlink` documentation, the recommended compression syntax is `--compress=zip-6` (or `zip-0` through `zip-9`); values like **`--compress=2`** that appeared in many older articles are marked **deprecated**. Thus, in a pipeline using JDK 27, for example:

```bash
jlink --add-modules java.base,java.logging \
      --compress=zip-6 \
      --no-header-files \
      --no-man-pages \
      --output app-runtime
```

With JDK 24, check `jlink --help` on the **version actually in use** since compression syntax can differ by release; avoid blindly applying new options to JDK 24. This is independent of the JEP 493 capability. Sources: [jlink JDK 27 man page](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html), [jlink JDK 24 man page](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html).

### Relation to `jpackage`

`jpackage` can use `jlink` to construct the application's runtime during packaging. If the pipeline has specific requirements or runs into module provider issues, you can **build the runtime yourself with `jlink` and pass the runtime image to `jpackage`** using the appropriate option for that release, then verify the final result. Starting with JDK 25+, `jpackage`'s default provider-binding behavior changed compared to older releases; do not assume images built across two releases share the same module set without checking.

Source: [Oracle Packaging Tool User’s Guide JDK 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-tool-user-guide.pdf). Regarding packaging and runtimes covered in the PDF, that document serves as a **secondary reference**; this lesson focuses on the JEP 493 build-time capability.

## 9. Troubleshooting Matrix

| Symptom | Likely diagnosis | Resolution |
| --- | --- | --- |
| Missing `$JAVA_HOME/jmods` | Could be a **Temurin linkable JDK**, not an error | Check `jlink --help`; if enabled, use runtime-image linking |
| `jlink --help` **lacks** runtime linking enabled line | JDK build did not enable the capability (or older JDK) | Use JMODs if present, or switch to a verified JDK/vendor |
| `jlink` reports unable to find `java.base` | JMODs absent, runtime image not linkable, or wrong module path | Confirm `java`/`jlink` belong to the same JDK; verify capability and module source |
| `Unrecognized option: --enable-linkable-runtime` on `jlink` | Confused `configure` option with tool option | Remove option; select a properly built JDK |
| `jlink --add-modules ALL-MODULE-PATH` rejected | JDK 24+ requires explicit `--module-path` | Specify root module list; or specify JMODs explicitly if truly needing all |
| Linking image requiring `jdk.jlink` fails | Runtime-image linking limitation, or service binding pulling in extra modules | Exclude `jdk.jlink` from the app image; check `--bind-services` |
| Older JDK 24 `jpackage` fails on `jdk.jlink` | Bug JDK-8345185, fixed in 24.0.2 | Use a patched release or supported JDK |
| Cross-linking to Windows lacks native modules | Using only Linux runtime image without Windows JMODs | Obtain **target** JMODs matching version/vendor/build, test on Windows |
| JDK 26+ rejects source modules from another update/vendor | Stricter version/vendor matching rules | Align all JDK/JMODs to the exact same source/build |
| Runtime image runs `java -version` but app fails | Missing module/service provider/resource/native lib | Inspect `jdeps`, `--bind-services`, module list; run integration tests |
| Runtime image lacks `jlink` tool | Generated app image is **not a full JDK** | Use the original build JDK to create a new image |
| JDK security patch updated but old image stays on server | Runtime image is not auto-patched | Rebuild custom image, run regression tests, and redeploy |

## 10. Pre-Release Verification Checklist

- [ ] Identify the exact scope: **linking an image from JDK modules without JMODs**, not Java preview, native image, or AOT class caching.
- [ ] Record vendor, JDK update, OS/CPU, and exact paths of `java`, `javac`, and `jlink`.
- [ ] Verify `jlink --help` contains `Linking from run-time image enabled` if the workflow requires JEP 493.
- [ ] Check whether `jmods` exists; do not treat its absence as a defect when the capability is enabled.
- [ ] Run `jlink --verbose` to observe the actual module source used when creating the image.
- [ ] If building OpenJDK yourself, pass `--enable-linkable-runtime` at `configure` time, not to the `jlink` command.
- [ ] When selecting modules, do not default to `ALL-MODULE-PATH` on a JMOD-less JDK.
- [ ] Do not include `jdk.jlink` in an image linked from the runtime image; avoid unsupported multi-hop linking.
- [ ] For cross-linking, use target JMODs and verify exact version/update/vendor, especially on JDK 26+.
- [ ] Test `image/bin/java --list-modules` and run the app/tests on the **target OS/architecture**.
- [ ] Verify modules accessed via reflection, `ServiceLoader`, security providers, TLS, locale/charset, and native dependencies.
- [ ] Document compression/plugin options for the **target JDK**; on JDK 27, do not use the old `--compress=2` example as default.
- [ ] Measure image/download/startup size and operational cost if optimizing; do not treat percentages in the JEP as binding guarantees.
- [ ] Have a process to **rebuild/redeploy** custom images when JDK patches are released, with checksums and provenance.
- [ ] For new production deployments in late 2026, prefer a **still-supported JDK** such as JDK 25 LTS rather than maintaining non-LTS JDK 24.

## 11. Exercises and Check Questions

**1. A Temurin 24 installation has no `jmods` directory. Does that mean `jlink` cannot be used?** No. Temurin enables JEP 493 starting in 24.0.0+36, so it can link from the runtime image. Verify on the actual binary with `jlink --help` and `jlink --verbose`.

**2. Can you run `jlink --enable-linkable-runtime ...` to turn on the feature in an unsupported vendor JDK?** No. That option belongs to the **JDK source-build configuration process**. Once a prebuilt JDK is chosen, it cannot be enabled via a `jlink` command.

**3. A JDK has full `jmods` but does not show `Linking from run-time image enabled`. Can it create custom runtimes?** Yes, via traditional **JMOD-based linking** if the modules are valid.

**4. Why does JEP 493 not replace JMODs for creating a Windows runtime from a Linux JDK?** A Linux runtime image does not carry Windows native libraries and launchers. Cross-linking requires matching Windows JMODs, and the output must be tested on Windows.

**5. Can `jdk.jlink` be included in an image just linked from a runtime image so it can link further images?** No, per the JEP 493 restriction. Build the required application runtime, and keep running `jlink` from the original build JDK.

**6. Why can linking succeed while an HTTPS application still fails?** The image might lack a security provider, appropriate trust store/resources, or dynamically loaded modules. Testing TLS, `ServiceLoader`, locales, and native dependencies is a separate step.

**7. Two JDK 27 builds from two vendors share the same `java --version` yet differ in `jlink` capability. Does this contradict Java 27?** No. Java language/class-file compatibility does not mean two **JDK binary build configurations** have the same JEP 493 capability.

## Official References

1. [JEP 493 — Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493) — design, build opt-in conditions, and limitations.
2. [Oracle — The Arrival of Java 24](https://blogs.oracle.com/java/the-arrival-of-java-24), [Oracle Java 24 announcement](https://www.oracle.com/news/announcement/oracle-releases-java-24-2025-03-18/) — confirms JEP 493 and non-default status across vendors.
3. [Adoptium — Eclipse Temurin JDK 24 enables JEP 493](https://adoptium.net/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled) — Temurin release, capability output, runtime-linking examples, separate JMODs for cross-linking, `jdk.jlink` limitation, and fixed `jpackage` bug.
4. [Adoptium — Eclipse Temurin 25 Available](https://adoptium.net/news/2025/09/eclipse-temurin-25-available/) — confirms Temurin 25 LTS continues omitting `jmods` by default and enabling JEP 493.
5. [OpenJDK — JDK build configuration](https://github.com/openjdk/jdk/blob/master/make/autoconf/jdk-options.m4) and [Images.gmk](https://github.com/openjdk/jdk/blob/master/make/Images.gmk) — how `--enable-linkable-runtime` affects the build; consult the exact tag when building yourself.
6. [Oracle — jlink command JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html) and [JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html) — options, module path, and compression recommendation changes.
7. [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — rule requiring `--module-path` for `--add-modules ALL-MODULE-PATH`.
8. [Oracle — JDK 26 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html) — cross-linking requires exact vendor and version/update match.
9. [dev.java — Creating Runtime and Application Images with jlink](https://dev.java/learn/creating-runtime-and-application-images-with-jlink/) — modular runtime, `jdeps`, portability, and platform testing.
10. [Oracle — jpackage Packaging Tool User’s Guide JDK 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-tool-user-guide.pdf) — connection between application packaging and custom runtimes.

> **Remember:** `--enable-linkable-runtime` is a **JDK build-time choice**, not a `jlink` user option. Actual capability depends on the vendor/binary build; inspect `jlink --help`, module sources via `--verbose`, and smoke tests. A JMOD-less JDK can still link fine if JEP 493 is enabled, but **cannot cross-link to another OS by default or re-link `jdk.jlink` itself**. For maintainable systems, choose a supported JDK and treat the output image as an independent artifact that must receive security updates.
