# Using `jlink` from a Linkable Runtime Image Without a `jmods` Directory

## 1. Goal and Java 24 Context

Traditionally, the **`jlink`** tool needed pre-packaged Java modules in `$JAVA_HOME/jmods` to create a **custom runtime image**. Starting in **Java 24**, **JEP 493 — Linking Run-Time Images without JMODs** allows a **properly configured JDK build** to use the modules in its existing runtime image as the linking source, **without requiring a `jmods` directory**.

This is a lasting capability introduced in Java 24: reducing JDK distribution size while preserving the ability to build minimal runtimes for applications. However, **not every JDK 24 or later build enables this capability**. Learners must inspect the JDK distribution in use rather than assuming an absent `jmods` directory is safe.

This lesson belongs to the **Runtime Image Linking** chapter of the **`JAVA_VERSION_JAVA24`** module. Its specific objectives are:

- Understand the differences among a **JDK runtime image**, **JMOD files**, and a **custom runtime image**.
- Verify that a JDK supports **linking from run-time image** before running `jlink` without `jmods`.
- Create a runtime containing only platform modules or a runtime with application modules using `jlink`.
- Distinguish the **module path for the application** from the platform module source drawn from the JDK's runtime image.
- Understand key limitations: cannot self-replicate `jdk.jlink`, cannot automatically cross-link to another OS, and does not magically capture all dynamic dependencies.
- Test, optimize, apply security updates, and troubleshoot missing-module errors.

### Current Status

| Milestone | Meaning | Requires `--enable-preview`? |
| --- | --- | --- |
| **JDK 24 / JEP 493** | Adds the ability to build a **linkable runtime** JDK and link directly from the runtime image's modules | **No** |
| **JDK 25+** | Mechanism continues to be used in JDK distributions built with support enabled; behavior depends on **build/vendor**, not just version number | **No** |
| **JDK using legacy mechanism** | `jlink` continues reading JDK modules from `jmods`; works normally when that directory is present | **No** |

**JEP 493 is not a preview API.** It is a change to the **tooling and JDK build/distribution process**. Unlike a preview language feature, users cannot turn it on in an installed JDK with `--enable-preview`. The capability **must be enabled when the JDK is built**, for instance via the OpenJDK configuration option `--enable-linkable-runtime`; vendors may choose whether to enable it.

> **Guidance on still-valid knowledge:** For Java 24, examine JEP 493 to understand the mechanism; for new systems, use a still-supported JDK such as JDK 25 LTS **and check the actual capability**. Do not treat one vendor's approach as the default for all JDKs. Other features such as Stream Gatherers, Class-File API, virtual threads, AOT, and post-quantum cryptography have their own statuses and do not determine a distribution's `jlink` capability.

## 2. Three Concepts Not to Confuse

### 2.1. JDK Runtime Image

An installed JDK has a directory containing tools like `bin/java`, `bin/javac`, `bin/jlink`, and the contents of Java modules in `lib/modules`. The JVM can access them via the `jrt:/` filesystem.

Conceptual layout of a JDK:

```text
my-jdk/
├── bin/
│   ├── java
│   ├── javac
│   └── jlink
├── lib/
│   └── modules          ← modules currently used by the runtime
└── jmods/               ← may NOT exist in a linkable JDK
    ├── java.base.jmod
    ├── java.logging.jmod
    └── ...
```

Note that on Windows, tools have the `.exe` extension. The directory tree is illustrative only, not an exhaustive listing of a distribution.

### 2.2. JMOD Files

`.jmod` is a module packaging format used for linking runtime images and can also include platform-required native resources/components. In a traditional JDK, the modules themselves are already inside the runtime image, yet **repackaged copies exist in `jmods`** for `jlink`. This duplication increases JDK size.

JEP 493 reduces the need for duplication by allowing a JDK build to retain the extra information needed for `jlink` to link from the runtime image. Consequently, a JDK **without `jmods`** can still build custom runtimes **if** it was built with the appropriate capability.

### 2.3. Custom Runtime Image

This is the output directory of `jlink`, containing a Java runtime with **the selected modules and their required dependencies**. It can run an application **without installing an entire JDK** on a compatible deployment machine.

```text
Source JDK with linkable capability:
  bin/jlink + current runtime image (jrt:/...)
                   │
                   │ --add-modules java.base,java.logging
                   ▼
              custom-runtime/
              ├── bin/java
              └── lib/modules
```

Do not confuse a custom runtime image with **GraalVM Native Image** or an **AOT compiler**: `jlink` primarily **assembles modules and optimizes the runtime**, rather than **compiling all application bytecode into a JVM-independent machine-code executable**. JDK 24 also offers startup-related AOT capabilities, which solve a different problem and follow a separate workflow.

## 3. Checking Capability Before Running: Mandatory

**Do not use the absence of `jmods` as sole proof.** An installation may have missing files or faulty packaging; directly inspect the capability reported by `jlink`.

### 3.1. Checking on Linux/macOS

```bash
java --version
jlink --version
jlink --help
```

At the end of `jlink --help` output, a JEP 493-enabled JDK may show:

```text
Capabilities:
      Linking from run-time image enabled
```

If it shows:

```text
Capabilities:
      Linking from run-time image disabled
```

then **you cannot rely on that JDK's runtime image to replace `jmods`**. If `jmods` is still present, traditional `jlink` remains usable.

### 3.2. Checking on Windows PowerShell

```powershell
java --version
jlink --version
jlink --help | Select-String "Linking from run-time image"

# If JAVA_HOME is configured:
if ($env:JAVA_HOME) {
    Test-Path (Join-Path $env:JAVA_HOME "jmods")
}
```

**Always verify that `java` and `jlink` belong to the exact intended JDK.** A machine with multiple JDKs on `PATH` may pick the wrong `jlink`; use the absolute path to `<jdk>/bin/jlink` if needed. The `jmods` directory path and capability string provide **two distinct pieces of information**:

| `jlink --help` | `jmods` directory | Conclusion |
| --- | --- | --- |
| **enabled** | Absent | Typical JEP 493 case; can link from the runtime image |
| **enabled** | Present | JDK supports JEP 493; `jlink` may take modules found on the module path first |
| **disabled** | Present | `jlink` can operate via the normal JMOD path |
| **disabled** | Absent | **Ineligible** for JMOD-less workflow; requires an appropriate JDK or JMOD set |

Real-world example: **Eclipse Temurin 24 GA** enabled JEP 493 in its distribution, so it may omit the `jmods` directory. However, this does not mean all OpenJDK builds from other vendors or all JDK 25/26/27 releases enable it. Base decisions on **`jlink --help` on the running machine**.

## 4. Minimal Example: Creating a Runtime from a JMOD-less JDK

**Prerequisite:** using **JDK 24 or later with capability `Linking from run-time image enabled`**. The output directory must not yet exist. The following commands **need no new option to turn on JEP 493**:

### Linux/macOS

```bash
jlink \
  --add-modules java.base,java.logging \
  --output runtime-core \
  --verbose

./runtime-core/bin/java --version
./runtime-core/bin/java --list-modules
```

### Windows PowerShell

```powershell
jlink --add-modules java.base,java.logging --output runtime-core --verbose
.\runtime-core\bin\java.exe --version
.\runtime-core\bin\java.exe --list-modules
```

On a linkable JDK without JMODs, `--verbose` usually prints information similar to:

```text
Linking based on the current run-time image
java.base jrt:/java.base (run-time image)
java.logging jrt:/java.logging (run-time image)
```

Other lines and log ordering may vary by vendor/JDK. The indicator to look for is **`jrt:/... (run-time image)`**: platform Java modules come from the runtime image of the **very JDK running `jlink`**, not from `$JAVA_HOME/jmods`.

The `--list-modules` output is expected to include at least:

```text
java.base@<version>
java.logging@<version>
```

`<version>` here is an **illustrative placeholder**, not literal output. If you want only a single minimal module, run a **different** command:

```bash
jlink --add-modules java.base --output runtime-base
```

**Note:** `runtime-core` and `runtime-base` **do not contain a compiler or build tools** just because they were generated from a JDK. They are runtimes for the selected modules. Do not look for `bin/javac` or `bin/jlink` in the target runtime.

### 4.1. Avoiding Misunderstandings About `--module-path`

With a JEP 493 JDK, you **do not** have to add the non-existent `$JAVA_HOME/jmods` path to find platform modules. When `java.base` is not found on an external module path, `jlink` can link them from the current runtime image.

Conversely, if you want to add **your application's own modules**, you still must provide them on `--module-path` or another valid module source. JEP 493 **does not automatically find application JARs on the classpath**, turn arbitrary directories into modules, or resolve missing module dependencies.

## 5. Complete JPMS Example: Packaging a Runtime with an Application

A more practical case is creating an image that runs an **application module**. The example below uses module `demo.hello` depending on `java.logging`. Platform modules come from the linkable JDK's runtime image; the application module comes from the `mods` directory.

### 5.1. Source Code Layout

```text
src/
└── demo.hello/
    ├── module-info.java
    └── demo/
        └── hello/
            └── Main.java
```

Contents of `src/demo.hello/module-info.java`:

```java
module demo.hello {
    requires java.logging;
}
```

Contents of `src/demo.hello/demo/hello/Main.java`:

```java
package demo.hello;

import java.util.logging.Logger;

public class Main {
    public static void main(String[] args) {
        Logger.getLogger(Main.class.getName()).fine("Started");
        System.out.println("Hello from Java " + Runtime.version());
    }
}
```

This Java code uses **standard APIs**, with no preview or incubator features.

### 5.2. Compiling into an Exploded Module

In the directory containing `src`, run:

```bash
javac --module-source-path src -d mods -m demo.hello
```

This uses **`javac` from the full source JDK**. The `mods/demo.hello` directory will contain `module-info.class` and `Main.class`. There is no need to create a `.jmod` of the application itself just to use `jlink`; `--module-path` accepts **exploded modules** or modular JARs.

### 5.3. Using `jlink` to Take Both Application Modules and Platform Modules

With a JDK that has **linking from runtime image enabled**:

```bash
jlink \
  --module-path mods \
  --add-modules demo.hello \
  --launcher hello=demo.hello/demo.hello.Main \
  --output hello-image \
  --verbose
```

On Windows PowerShell, write the same command on one line:

```powershell
jlink --module-path mods --add-modules demo.hello --launcher hello=demo.hello/demo.hello.Main --output hello-image --verbose
```

Explanation:

1. `--module-path mods` supplies the **application module `demo.hello`**.
2. `--add-modules demo.hello` selects the root module; `jlink` resolves `java.logging` and `java.base` dependencies from `module-info.java`.
3. In a linkable JDK lacking JMODs, if `java.base` **is not on an external module path**, `jlink` obtains platform Java modules from the **current JDK's runtime image**.
4. `--launcher hello=demo.hello/demo.hello.Main` creates a dedicated launcher named `hello`.
5. `--output hello-image` specifies a new directory; it does not overwrite the source runtime image.
6. `--verbose` helps verify the source of each module.

### 5.4. Running and Verifying

Linux/macOS:

```bash
./hello-image/bin/hello
./hello-image/bin/java --list-modules
./hello-image/bin/java -m demo.hello/demo.hello.Main
```

Windows PowerShell:

```powershell
.\hello-image\bin\hello.exe
.\hello-image\bin\java.exe --list-modules
.\hello-image\bin\java.exe -m demo.hello/demo.hello.Main
```

The program prints a string starting with `Hello from Java ...`; the version portion depends on the source JDK. The image's module list must contain `demo.hello`, `java.logging`, and `java.base`. If the image runs yet the modules are not as expected, recheck the `mods` path and `module-info.java`.

> **Limitation note:** if the source JDK reports `Linking from run-time image disabled` and has no JMODs, this example **cannot be confirmed to run successfully** on that JDK. Choose a suitable linkable JDK or provide a complete JMOD set matching the platform and version, rather than trying to ignore the error.

## 6. With and Without JMODs: Which Source Does `jlink` Choose?

The purpose of JEP 493 is to open an additional module source, **not to eliminate linking from JMODs**. Conceptually:

```text
                      jlink
                        |
          +-------------+-----------------+
          |                               |
    External module path             No java.base
    contains java.base               on module path
          |                               |
    Use modules provided             Does source JDK have capability?
    here                                  |
                              +-----------+----------+
                              |                      |
                           enabled                disabled
                              |                      |
                       Use modules from         Requires valid JMODs
                       JDK runtime image        per legacy mechanism
```

In some JDKs, both JMODs and linkable capability coexist. When required modules are already on the module path, `jlink` uses that source path. `--verbose` indicates whether it is using `file:/.../java.base.jmod` or `jrt:/java.base`.

**Two very different situations:**

| Situation | What to do? |
| --- | --- |
| Have a JMOD-less linkable JDK, want a slim runtime of standard Java modules | Use `jlink --add-modules ... --output ...`, without specifying a fake JMOD path |
| Have a traditional JDK with `jmods` | Keep using `jlink` normally; no need to force changing builds just to study JEP 493 |
| Have custom app modules, JMOD-less linkable JDK | `--module-path mods` for app; platform modules from the JDK runtime |
| Have a JDK missing `jmods` **and** capability disabled | Choose a suitable JDK or matching JMOD set; do not delete/edit JDK files to "enable" the feature |
| Need a runtime for a different OS/architecture | Requires **target platform module/native artifacts**; see cross-link limitations below |

## 7. Mandatory Limitations of Linking from a Runtime Image

### 7.1. Do Not Create a "Further-Linkable JDK" by Including `jdk.jlink` in the Output

A clear JEP 493 restriction: when linking **from the runtime image** of a JMOD-less JDK, `jlink` **does not allow creating a target runtime containing the `jdk.jlink` module itself**. Reason: the new mechanism relies on special information inside the source JDK and forbids multi-hop link chains from a newly created custom image.

Do not treat this as a bug when an application only needs `java.base` or `java.logging`. For application-running images, **`jdk.jlink` is normally not needed** in the target runtime.

If `--bind-services` or an overly broad module set accidentally pulls `jdk.jlink` into the set of modules to link, an error can occur. The fix is to **re-specify the exact modules/service providers required**, not to force adding `jdk.jlink`.

A typical message from Temurin builds in this scenario:

```text
This JDK does not contain packaged modules and cannot be used
to create another image with the jdk.jlink module
```

This message reflects a **limitation of link-from-runtime-image**, not proof that all `jlink` commands on JMOD-less JDKs are broken.

### 7.2. Does Not Automatically Cross-Link to Another Platform

For example, suppose you are running `jlink` on Windows x64 and want to create a Linux ARM64 runtime. The runtime image inside the Windows JDK contains native code for **Windows x64**, and cannot supply the native libraries required for Linux ARM64. **Having only the build host's runtime image is insufficient to create an image for another platform.**

If a build workflow truly requires cross-linking, it needs the **target platform's JDK JMOD set** or a build process running directly on the target OS/architecture; tool compatibility and version must match. Do not haphazardly mix JDK modules across different releases.

**CI/CD recommendation:** it is simpler and less error-prone to run the runtime creation pipeline **on each target OS/architecture**, with an appropriate JDK of the exact vendor and version. If choosing cross-linking, strict testing and target-module management are required.

### 7.3. Do Not Assume Application Modules Are Automatically Packaged

`jlink` processes **JPMS modules**, not automatically copying all **classpath** libraries into the runtime. Specifically:

- A JAR without a module descriptor can become an **automatic module** on the module path; `jlink` **does not link automatic modules** as full application modules.
- Spring/CLI applications using the classpath or nested JARs may require another packaging strategy: create a runtime containing the necessary JDK modules, then distribute the application JAR and libraries alongside it.
- Dependencies loaded via reflection, `ServiceLoader`, JNI, optional resources, or dynamic class names may **not appear in the static `requires` graph**.

The absence of `jmods` does not make these limitations disappear: this remains `jlink`'s standard module-linking behavior.

### 7.4. Be Careful with `ALL-MODULE-PATH`

On a JMOD-less linkable JDK, the recipe:

```bash
jlink --add-modules ALL-MODULE-PATH --output all-image
```

can report:

```text
Error: --module-path option must be specified with --add-modules ALL-MODULE-PATH
```

Do not use the old habit to "bundle the entire JDK" and then conclude JEP 493 does not work. **The goal of a custom runtime is usually to select a small, intentional set of modules**; therefore declare specific root modules. If you truly want to process the entire module path, you must provide a valid module path and be aware of the other restrictions (especially `jdk.jlink`).

## 8. Inventorying Dependencies with `jdeps` and Testing Dynamic Modules

To create an image serving a real application, you must know **which modules are used**. The JDK's `jdeps` analyzes static dependencies from bytecode.

For a regular JAR:

```bash
jdeps --print-module-deps app.jar
```

For the compiled `demo.hello` application module in the example above:

```bash
jdeps --module-path mods --module demo.hello --print-module-deps
```

The output can help build a root module list, yet **does not replace runtime testing**:

- `jdeps` cannot reliably know every class selected dynamically via configuration or reflective lookup.
- `ServiceLoader` may require adding service provider modules. `jlink` does not bind all providers automatically unless requested; `--bind-services` can enlarge the image or inadvertently include unwanted modules.
- TLS/HTTPS, locales, charsets, JDBC drivers, logging providers, security providers, or desktop components may carry extra requirements depending on the application.
- A linked module **does not guarantee** the application works properly on the deployment machine; configuration, native dependencies, security policies, and resources must still be verified.

For instance, if the application uses `HttpClient`, check the `java.net.http` module. For cryptography-related features, a provider module like `jdk.crypto.ec` may be needed depending on environment and algorithms; **do not add or remove providers mechanically**. For new post-quantum cryptography APIs, check providers and the target JDK rather than assuming everything resides in `java.base`.

## 9. Size Optimization and Responsible Deployment

### 9.1. Distinguish Two Kinds of Size Benefits

**JEP 493 reduces JDK distribution size** by removing the need to keep a `jmods` package alongside the runtime image. The JEP states a target of **roughly 25% of JDK size**, though actual figures **depend on vendor, OS, and packaging method**.

Eclipse Temurin previously published reductions for linkable JDK 24 of roughly **35% in download file size** and **15% in installed disk size**. These are measurements **specific to the Temurin distribution**, not a guaranteed reduction for every JDK or every custom runtime.

**`jlink` produces small custom runtimes** primarily by **selecting fewer modules**, not because JEP 493 automatically shrinks every target image by 25%. Do not add these percentages together as a performance metric.

### 9.2. Reasonable Options

Once you have verified that the application runs correctly, you can try:

```bash
jlink \
  --add-modules java.base,java.logging \
  --strip-debug \
  --no-header-files \
  --no-man-pages \
  --output runtime-slim
```

`--strip-debug`, `--no-header-files`, and `--no-man-pages` drop components unnecessary for a production runtime. **Do not enable every optimization at all costs**: if debugging, production diagnostics, or specialized tooling is needed, weigh the removed information carefully.

**Note version differences:** `jlink`'s `--compress` syntax has varied/changed across JDKs. Consult `jlink --help` or the documentation of the **exact target JDK** rather than copying an old compression level across all Java releases.

### 9.3. Runtime Images Do Not Self-Update

A custom runtime image is assembled from the modules of the **JDK at build time**. When the source JDK receives security fixes, **the already-created image does not automatically receive those patches**. You need to:

1. Pin the source JDK version/vendor in the build pipeline.
2. Rebuild the custom runtime after JDK updates.
3. Run regression/smoke tests and check modules and native dependencies.
4. Package and release the new image, updating SBOM/inventory if your organization uses them.
5. Have a rollback plan covering application and runtime together at the same version.

This maintenance responsibility applies to every custom runtime created with `jlink`, regardless of whether JMODs or a runtime image served as input.

## 10. Quick Diagnostic Flow When Linking Fails

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `jlink --help` says **disabled**, `jmods` absent | JDK lacks JEP 493 capability and lacks JMODs | Use a linkable JDK or full JDK/JMODs; simply adding `--enable-preview` will not help |
| Reports `java.base` not found | Platform module not found on module path and no valid fallback | Check capability, correct `jlink`/`JAVA_HOME`, JMOD path, and version |
| `--verbose` shows `file:/.../jmods` instead of `jrt:/` | `jlink` is picking up JMODs because that source is available | Normal if intentionally using JMOD source; not an error |
| Message that an image containing `jdk.jlink` cannot be created | Restriction prohibiting multi-hop linking in a JMOD-less JDK | Exclude `jdk.jlink` from output and review `--bind-services`/module roots |
| `ALL-MODULE-PATH` requires `--module-path` | Syntax requesting the entire module path lacks an explicit source | Declare specific root modules, or supply a valid module path |
| `Module ... not found` for an application module | App module not compiled/packaged, wrong `mods` path, or missing dependency | Check `module-info.java`, `javac`, `--module-path`, and module names |
| `jlink` rejects an automatic module | JAR is not a suitable explicit module | Modularize the app or distribute classpath JARs outside the image |
| Running image hits `ClassNotFoundException`/`ServiceConfigurationError` | Dynamic dependency, provider, or app library not packaged | Add appropriate module/provider; test real execution paths |
| Image for another OS/architecture fails to run | Native runtime is platform-dependent | Build image on the target platform or use compatible target JMODs |
| After JDK update, old image still has CVEs | Image does not self-update | Rebuild, test, and redeploy the image |

### 10.1. Do Not Mistake an Old `jpackage` Bug for a Current Limitation

Some older guides on Temurin JDK 24 noted that `jpackage` by default could pull in `jdk.jlink` and fail when creating an image from a JMOD-less linkable JDK. **Adoptium confirmed the related bug JDK-8345185 was fixed in JDK 24.0.2**. Therefore, do not present a workaround from an old release as a mandatory step for all current JDKs. Still, **the underlying restriction against including `jdk.jlink` when linking from a runtime image remains important to understand**; if errors happen, inspect the JDK release and actual module configuration.

## 11. Testing the Image Across Four Layers

Do not conclude success merely by seeing the `hello-image` directory:

1. **Source check:** `jlink --help` reports enabled if using the link-from-runtime-image path; `--verbose` shows platform modules coming from `jrt:/`.
2. **Module check:** run `<image>/bin/java --list-modules`; the list must contain the root modules and required dependencies without accidentally including build tools.
3. **Functional check:** run the app launcher, call key endpoints, verify locales, TLS, charsets, logging, security providers, and real data in a test environment.
4. **Deployment check:** on the exact target OS/CPU, verify startup, heap/RSS, native dependencies, permissions, certificate stores, observability mechanisms, backups, and security updates.

### Checklist for CI

```text
[ ] Correct Java vendor/version pinned
[ ] Correct jlink binary and capability verified
[ ] Application module compiled as a JPMS module (or clear classpath strategy)
[ ] jdeps/dependency review does not miss needed modules/providers
[ ] jlink exit code = 0, fresh output directory, not reusing an old directory by mistake
[ ] java --list-modules contains the expected module set
[ ] Application smoke test executed with java/launcher INSIDE the new image
[ ] Tested on the exact target OS and architecture
[ ] Not needing/attempting to include jdk.jlink when linking from runtime image
[ ] Process in place to update/rebuild runtime when JDK releases patches
```

**Observability tip:** save `java --version`, `jlink --version`, the module list, and selected root modules alongside the build artifact. This helps catch "same JDK version but different vendor and capability" issues in multi-machine environments.

## 12. Practice Exercises and Suggested Answers

### Exercise 1 — Classify JDK Builds

Machine A: `Linking from run-time image enabled`, no `jmods`. Machine B: `disabled`, has `jmods`. Machine C: `disabled` and no `jmods`. For each machine, can you run `jlink --add-modules java.base --output rt-base` without specifying a module path?

**Hint:** A uses the runtime image path; B uses traditional JMODs; C lacks sufficient module source data to link and requires fixing the JDK environment.

### Exercise 2 — Reading `--verbose` Output

Explain the difference between:

```text
java.base jrt:/java.base (run-time image)
```

and:

```text
java.base file:///some-jdk/jmods/java.base.jmod
```

**Hint:** Both are the `java.base` module, but the linking data sources differ; the JDK version number alone does not tell which path is taken.

### Exercise 3 — Creating an Application Module

Compile `demo.hello` and link it into `hello-image`. Verify `--list-modules` has at least `demo.hello`, `java.logging`, and `java.base`. What happens if `--module-path mods` is omitted?

**Hint:** `jlink` does not auto-discover application modules from the working directory; omitting it can lead to `Module demo.hello not found`.

### Exercise 4 — Analyzing the Limitation

A team wants to use the newly created `hello-image` runtime to run `hello-image/bin/jlink` and link another image, while the source JDK uses JEP 493 without JMODs. Why is this design unsuitable?

**Hint:** An image created via runtime-image linking cannot contain `jdk.jlink`; keep a **complete, suitable source JDK** in the build pipeline instead of chaining builds from output runtimes.

### Exercise 5 — Correcting Misconceptions

Which statements are true?

- "JDK 25 can always link without JMODs because its version is greater than 24." **False**: it still depends on how that JDK was built.
- "Simply deleting `jmods` enables JEP 493." **False**.
- "`jlink` creates a native binary needing no JVM." **False**.
- "A custom runtime image may need to be rebuilt after the JDK releases a security update." **True**.
- "JEP 493 eliminates the need to supply application modules on `--module-path`." **False**.

### Exercise 6 — Designing a Deployment Workflow

You deploy a Java 25 app on Windows and Linux using logging, HTTP/TLS, and a cryptographic provider. Describe:

1. How to choose the JDK vendor/version and check its capability.
2. How to determine application modules, Java modules, and service providers.
3. How to build the image on each platform.
4. Which tests ensure no providers or native dependencies are missing.
5. How to re-release images when the JDK receives security patches.

**Hint:** create a module inventory, combine `jdeps` with real testing, use `jlink --verbose`, do not cross-link relying on another OS's runtime image, and do not skip runtime rebuild processes.

## 13. Official References

- [OpenJDK — JEP 493: Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493): goals, build-time enabling, and limitations of linking from a runtime image (Java 24).
- [Oracle Java 24 — `jlink` tool documentation](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html): `--add-modules`, `--module-path`, `--verbose`, `--bind-services`, custom runtimes, and update responsibilities.
- [Oracle Java 25 — `jlink` tool documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html): cross-checking usage on a newer LTS JDK release.
- [dev.java — Creating Runtime and Application Images with jlink](https://dev.java/learn/creating-runtime-and-application-images-with-jlink/): modern guide on module graphs, application images, services, and `jlink` limitations.
- [Eclipse Adoptium — Eclipse Temurin JDK 24 enables JEP 493](https://adoptium.net/en-GB/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled): illustrates `jlink --help`, `--verbose` reading `jrt:/` without JMODs, and `jdk.jlink`, `jpackage`, and `ALL-MODULE-PATH` cases.
- [OpenJDK JDK source — `--enable-linkable-runtime` configuration](https://github.com/openjdk/jdk/blob/master/make/autoconf/jdk-options.m4): shows the feature is a **build-time capability** selectable by vendors.

**Summary to remember:** **Lacking `jmods` does not mean `jlink` stops working.** If a JDK is built with **`Linking from run-time image enabled`** (JEP 493 from Java 24), `jlink` can draw **JDK modules from the current runtime image** and combine them with separately supplied application modules. Check the capability, use `--verbose` to confirm module sources, do not try to include `jdk.jlink` in the target image, do not assume automatic cross-linking, and always test and rebuild custom runtimes when deploying.
