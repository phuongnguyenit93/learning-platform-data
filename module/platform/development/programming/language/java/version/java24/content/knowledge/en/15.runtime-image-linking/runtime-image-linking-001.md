# JEP 493: Linking Run-Time Images without JMODs

> **Scope — Runtime Image Linking, Java 24.** JEP 493 adds to JDK 24 the capability to build a **JDK that can use `jlink` to create custom runtime images without that JDK's own `jmods/` directory**. The condition is that **the distributor enabled this capability when building the JDK**. This is an official JDK toolchain enhancement, **not a preview feature** and does not require `--enable-preview`. As of **November 29, 2026**, JEP 493 remains relevant when selecting newer JDKs, though its enabled/disabled state depends on the distribution. In production, prefer a JDK release that is still receiving updates, such as a **Java 25 LTS** distribution, rather than staying on non-LTS Java 24.

## 1. Why Did Traditional JDKs Need JMODs?

Since Java 9, the Java Platform Module System (JPMS) and `jlink` have supported creating **custom runtime images** by selecting the required modules and their dependencies. A typical JDK distribution includes:

| Component | Purpose |
| --- | --- |
| `bin/java` | Runs applications on the JVM |
| `lib/modules` | Contains the modules already linked in the current runtime image, in *jimage* format |
| `jmods/*.jmod` | **Packaged modules** serving as input to the process of linking a new image |
| `bin/jlink` | Tool that resolves the module graph, runs plugins, and creates the output image |

A `.jmod` file can contain class files, resources, native libraries, header files, and platform components needed to create a new runtime. It is **not the same as an application JAR** and **does not need to be loaded directly by a normal application at runtime**.

The JDK already contains the modules in `lib/modules` to run Java. Continuing to ship the entire `jmods/*.jmod` set just for `jlink` increases distribution size because two representations of many system components are present.

**The problem JEP 493 solves:** how can a JDK still run `jlink` to create small images for applications **without having to distribute redundant packaged JMODs**?

## 2. JEP 493: Linking Directly from the Existing Runtime Image

In traditional mode, `jlink` obtains system modules from JMODs:

```text
Traditional JDK
  bin/jlink
  lib/modules     (data for the JVM)
  jmods/*.jmod    (data for jlink to create images)
         |
         +--> jlink --> custom runtime image
```

JEP 493 adds a **linking from the run-time image** mode:

```text
JDK built with linkable-runtime enabled
  bin/jlink
  lib/modules + metadata/resources required for linking
         |
         +--> jlink --> custom runtime image
              without needing source JDK JMODs
```

```mermaid
flowchart LR
    A["Traditional JDK"] --> B["JDK JMODs"]
    D["linkable-runtime JDK"] --> E["Current runtime image"]
    B --> J["jlink: select modules"]
    E --> J
    M["Application / third-party modules"] --> J
    J --> O["Custom runtime image"]
```

**What does not change:** `jlink` still resolves module dependencies, runs configured plugins, and creates the image in the directory specified by `--output`. Java code running inside the image cannot tell whether modules were taken from JMODs or from the source runtime image.

| Question | Traditional | When JEP 493 is enabled |
| --- | --- | --- |
| Source for system modules | `$JAVA_HOME/jmods` | The JDK's runtime image |
| Can create a slim image with `jlink`? | Yes | Yes |
| Must package JMODs in the JDK distribution? | Usually yes | No |
| Automatically adds application modules? | No | No |
| Changes Java syntax? | No | No |
| Adds flags when running the application? | No | No |
| Can create an image for another OS from only the current JDK? | Needs target modules/JMODs | No, without target JMODs |
| Has all features of a full JDK in the output image? | Not by default | Not by default |

**Boundary:** simply deleting `jmods/` from an arbitrary JDK does not enable JEP 493. If the JDK was not built properly, deleting it can cause `jlink` to lose the ability to find system modules.

## 3. Distinguishing the JDK Build Option from the `jlink` Command

JEP 493 is designed so that JDK builders can enable a **build-time configuration**:

```sh
# Illustration for those building OpenJDK from source:
bash configure --enable-linkable-runtime
```

`--enable-linkable-runtime` is an option at the **JDK build configuration stage**, not a parameter users pass to `jlink` when creating a runtime image. It relates to how the JDK retains packaged modules and prepares data for linking from the image.

**Do not run the following commands expecting to enable JEP 493:**

```sh
# Incorrect usage:
jlink --enable-linkable-runtime ...
java --enable-linkable-runtime ...
java --enable-preview ...
```

Developers **do not need to compile the JDK themselves** to use JEP 493: they can choose a JDK distribution that already enables it. For example, **Eclipse Temurin 24.0.0+36** and corresponding Java 24 builds were announced by Adoptium as having JEP 493 enabled and omitting `jmods/`. **Do not assume Oracle JDK, Temurin, other vendors, or all patch releases use the same build option**.

### Understanding the Size Benefit Correctly

JEP 493 targets roughly a **25% reduction in JDK distribution size** when packaged modules can be omitted. Adoptium reported **specifically for Temurin 24** roughly **35% smaller archives** and **15% smaller footprint after extraction on disk**.

These numbers **do not mean** every custom runtime image created by `jlink` will be 25% smaller or that applications automatically run 25% faster. The output image depends on root modules, services, native dependencies, compression, strip options, and the actual platform.

## 4. Checking the Capability on Your Current JDK

**The most reliable way is to query that JDK's own `jlink` binary**:

```sh
java --version
jlink --version
jlink --help
```

A JDK with image-based linking enabled may print at the end of the output:

```text
Capabilities:
    Linking from run-time image enabled
```

If it shows **disabled**, that JDK does not have this mode enabled; check JMODs and vendor documentation. If multiple JDKs are on `PATH`, avoid drawing conclusions from the wrong JDK's output:

```sh
"$JAVA_HOME/bin/java" --version
"$JAVA_HOME/bin/jlink" --help
```

Try creating an image with verbose output:

```sh
jlink --add-modules java.base --output runtime-base --verbose
```

In linking-from-runtime-image mode, the output may contain:

```text
Linking based on the current run-time image.
java.base jrt:/java.base (run-time image)
```

This is concrete evidence of the module source during linking, without needing to delete or modify files in the JDK.

**On Windows PowerShell**:

```powershell
& "$env:JAVA_HOME\bin\java.exe" --version
& "$env:JAVA_HOME\bin\jlink.exe" --help
& "$env:JAVA_HOME\bin\jlink.exe" --add-modules java.base --output runtime-base --verbose
.\runtime-base\bin\java.exe --list-modules
```

The example assumes the `runtime-base` directory does not yet exist. When re-running, specify a new output directory; **never choose `$JAVA_HOME` as the output directory**.

## 5. Practice 1: Custom Runtime Image from System Modules

You can create an image that only needs `java.base`:

```sh
jlink --add-modules java.base --output minimal-java \
      --strip-debug --no-man-pages --no-header-files

./minimal-java/bin/java --version
./minimal-java/bin/java --list-modules
```

`--add-modules java.base` selects one root module; `jlink` resolves the required dependencies. The result typically contains only `java.base`:

```text
java.base@<JDK-version>
```

If the application uses an HTTP client, logging, and JDBC, appropriate modules must be added, for example:

```sh
jlink --add-modules java.base,java.net.http,java.logging,java.sql \
      --output service-runtime

./service-runtime/bin/java --list-modules
```

There is no single module set that is right for every application. If `java.sql`, `java.net.http`, security providers, or locale data are missing, the program can fail **after** linking has succeeded.

### Why Is a Minimal Image Not a Full JDK?

An image created by `jlink` is primarily used to **run** applications with the selected modules. It does not necessarily contain `javac`, `javadoc`, `jlink`, `jcmd`, or debugging tools. An image with `java.base` is not equivalent to compressing an entire JDK.

**Takeaway from this experiment:** it verifies that `jlink` works and that the output image has the expected module graph; it is **not** an independent benchmark proving the size reduction from JEP 493.

## 6. Practice 2: Linking a Modular Java Application

The program below illustrates **both application modules and system modules**.

Source code structure:

```text
src/
  com.example.hello/
    module-info.java
    com/example/hello/Main.java
```

`src/com.example.hello/module-info.java`:

```java
module com.example.hello {
    requires java.logging;
}
```

`src/com.example.hello/com/example/hello/Main.java`:

```java
package com.example.hello;

import java.util.logging.Logger;

public final class Main {
    private static final Logger LOG = Logger.getLogger(Main.class.getName());

    public static void main(String[] args) {
        LOG.info("Hello from custom runtime");
        System.out.println("Active modules: "
                + ModuleLayer.boot().modules().size());
    }
}
```

Compile, link, and run (POSIX shell):

```sh
mkdir -p mods

javac --module-source-path src -d mods \
      src/com.example.hello/module-info.java \
      src/com.example.hello/com/example/hello/Main.java

jlink --module-path mods \
      --add-modules com.example.hello \
      --launcher hello=com.example.hello/com.example.hello.Main \
      --output hello-runtime --verbose

./hello-runtime/bin/hello
./hello-runtime/bin/java --list-modules
```

The modules that should appear include:

```text
java.base@...
java.logging@...
com.example.hello
```

**What exactly happens?**

1. `javac` compiles the `com.example.hello` module along with its `requires java.logging` declaration.
2. `jlink --module-path mods` locates the application module; **this path is still required** even when JEP 493 is enabled.
3. The system modules `java.base` and `java.logging` are taken from **JMODs** or the **runtime image** depending on the JDK configuration.
4. `--launcher` creates the `hello` entry point to use the linked runtime image.
5. At runtime, the application uses the module graph contained in the output image.

**JEP 493 does not eliminate the requirement to provide application modules.** It only changes how **JDK modules** are obtained when packaged JMODs are absent.

### For Applications Running on the Classpath

A regular JAR that is not a named module **is not automatically included in the image** if you only run `jlink --add-modules ...`. One option is to create a runtime containing the necessary JDK modules and distribute the JAR separately:

```sh
./service-runtime/bin/java -cp app.jar com.example.Main
```

This is an illustrative pattern (assuming `app.jar` has the appropriate class). Distinguish a **runtime image** from an **application package**; `jpackage` can combine both for the release process.

## 7. Determining the Module Graph: Both Static and Dynamic Dependencies

`jlink` follows the JPMS dependency graph. Real applications also have dependencies that only surface at runtime:

| Dependency source | Examples | What to check |
| --- | --- | --- |
| `requires` in module descriptor | `java.logging`, `java.sql` | Resolved by the resolver |
| Service providers | JDBC drivers, `ServiceLoader`, security | Needs provider modules or a service binding policy |
| Reflection and `Class.forName` | Plugins looking up classes by name | `jdeps` may not detect them automatically |
| Additional charsets | `jdk.charsets` | Test the exact encodings used by the application |
| Additional locales | `jdk.localedata` | Test language/date/time formatting |
| Native/FFM/JNI | Platform libraries | Test on the target OS/architecture |
| Observability | JFR, management modules | Ensure sufficient modules when deploying |

Use `jdeps` as an exploratory step:

```sh
jdeps --print-module-deps app.jar
```

This is a **static dependency** analysis tool and **does not guarantee** detection of all reflection, providers, and runtime configurations.

`jlink` options to understand:

| Option | Effect |
| --- | --- |
| `--module-path paths` | Where to find application modules, additional modules, or target JMODs |
| `--add-modules a,b,c` | Root modules for the image |
| `--bind-services` | Adds service provider modules; can enlarge the module graph |
| `--strip-debug` | Removes debug information from the image |
| `--no-man-pages` | Removes man documentation |
| `--no-header-files` | Removes headers used in development |
| `--include-locales=...` | Restricts locales (requires the `jdk.localedata` module where applicable) |
| `--compress` | Compresses resources; check supported compression levels via `jlink --help` for the JDK release |

Especially with JEP 493, **do not enable `--bind-services` unconditionally**: it can pull in additional modules such as `jdk.jlink`, conflicting with the limits of image-based linking (Section 9).

## 8. Another Important Change in JDK 24: `ALL-MODULE-PATH`

Starting in **JDK 24**, the behavior of `--add-modules ALL-MODULE-PATH` changed: **`--module-path` must be specified explicitly**.

```sh
# No longer valid on JDK 24+:
jlink --add-modules ALL-MODULE-PATH --output all-image
```

This is change **JDK-8345259**, separate from whether JEP 493 is enabled or disabled. If using a JDK **with JMODs** and you genuinely want to include every module from that directory:

```sh
jlink --module-path "$JAVA_HOME/jmods" \
      --add-modules ALL-MODULE-PATH \
      --output all-image
```

For a JDK **without `jmods/`**, the example above is unsuitable because the path does not exist. In most applications, **you should select only the modules needed** instead of packaging everything:

```sh
jlink --add-modules java.se --output java-se-image
```

`java.se` is an aggregator of standard Java SE modules, **not every JDK module**. The goal of creating a small image will fail if all modules are selected merely for convenience.

## 9. Important Limitations of JMOD-less Linking

### 9.1 Cannot Create an Image for Another OS from the Current Runtime Alone

A JDK on Linux contains the JVM and native libraries for Linux. It **does not carry Windows DLLs and binaries**. Therefore, if you are using a JMOD-less linkable JDK on Linux, you cannot create a Windows image solely from that `lib/modules`.

To cross-link:

1. Obtain **target JMODs** for the target OS/architecture from a trusted source.
2. Ensure they are **compatible with the `jlink` tool's JDK**.
3. Provide the right JMODs via `--module-path`.
4. Test the output **on the target system**, rather than running Windows `java.exe` on Linux and reporting it as a Java bug.

**Update note:** starting in **JDK 26 (JDK-8347831)**, Oracle notes stricter cross-link checks: target standard/JDK modules must match the **version and vendor** of the JDK containing the `jlink` tool. You cannot arbitrarily mix two builds with different patches/vendors just because they share the same major release.

### 9.2 `jdk.jlink` Is Not Supported in Output via the Image-Based Path

An intentional restriction: when linking **from a runtime image that does not contain packaged modules**, `jdk.jlink` cannot be included in the resulting image to continue creating further images in **multi-hop linking** fashion.

An error message you may see:

```text
This JDK does not contain packaged modules and cannot be used
to create another image with the jdk.jlink module
```

**This cannot be fixed with `--enable-preview` or by deleting more files in the JDK.** Choose a module graph containing only what the application needs; if you need a toolchain for building, use a full JDK or configure appropriate JMODs.

### 9.3 Do Not Arbitrarily Modify the Source JDK

Image-based linking uses the **runtime image and metadata of a JDK built for this capability**. Certain manual changes to the source JDK contents, such as configuration files or native libraries, can cause the tool to detect modified data and refuse to link.

Do not treat deleting `jmods/`, moving `lib/modules`, or altering `conf/` as a supported optimization technique. **Use the distributed JDK intact, verify provenance, and create the image in a separate output directory**.

## 10. Impact on `jpackage` and Build Tools

`jpackage` can invoke `jlink` under the hood to create the runtime for an application image/installer, so changing `jlink`'s module source also affects the packaging workflow.

Adoptium disclosed a specific bug in **early Temurin 24 releases**: when service binding pulled `jdk.jlink` into the output, `jpackage` could fail. Bug **JDK-8345185** was **fixed in JDK 24.0.2** (07/2025). Therefore, **do not keep old workarounds as permanent instructions**; first upgrade to a patched JDK.

With **JDK 25 and later**, `jpackage`'s default behavior regarding **service bindings** also changed. If the application requires provider modules, check `--jlink-options`/`--bind-services` in the documentation for the JDK **being used** and run tests against the final runtime.

| Tool | Role |
| --- | --- |
| `jmod` | Packaged module format |
| `jlink` | Builds a **custom runtime image** |
| `jpackage` | Builds an **application image/installer**, optionally including a runtime image |
| `jdeps` | Analyzes static module dependencies |

You can create a custom runtime first and pass it to `jpackage` via `--runtime-image` if the packaging workflow needs direct control over modules/plugins.

## 11. Measuring Benefits Correctly and Avoiding False Claims

JEP 493 primarily aims to **reduce JDK distribution size** and download/packaging overhead. Evaluate at least the following metrics:

| Metric | What to compare | What not to infer |
| --- | --- | --- |
| Download archive size | Two JDK builds with the same vendor/OS/arch, differing in build configuration | All JDKs shrink by the same percentage |
| Installed JDK size | Size when extracted/installed | Custom images shrink by the same proportion |
| Output runtime image size | Same module graph and plugin options | Difference is caused by JEP 493 if module graphs differ |
| Container image size | Layers actually distributed | Entire container shrinks by the same percentage as the JDK |
| Startup time | Startup benchmark with proper warmup/methodology | JEP 493 inherently makes the JVM run faster |
| Build/link time | Same module graph, host/vendor/patch | Image build time reflects application throughput |
| Runtime functional tests | TLS, JDBC, charset, locale, file system, monitoring | Running `java --version` alone is sufficient |

Example measuring two **module graphs** using the same JDK:

```sh
jlink --add-modules java.base --output img-base
jlink --add-modules java.base,java.net.http,java.logging --output img-http

du -sh img-base img-http
./img-base/bin/java --list-modules
./img-http/bin/java --list-modules
```

This measurement shows **the impact of the selected modules**, not directly the benefit of omitting JMODs. To measure JEP 493, compare **two builds from the same source/version/vendor/OS/architecture**, one retaining JMODs and one built as a linkable-runtime without JMODs.

## 12. CI/CD, Security, and Runtime Image Lifecycle

`jlink` creates an image from **the contents of the JDK at link time**. The image you distribute **is not automatically patched** when the build machine installs a newer JDK.

A safe workflow:

```text
Pin JDK vendor + version + patch + OS/arch
    |
    v
Check jlink --help and module graph
    |
    v
Compile + jdeps + resolve dynamic providers
    |
    v
jlink -> runtime image
    |
    v
Smoke tests: java --version / --list-modules / app
    |
    v
Test TLS, JDBC, locale, native libs, monitoring
    |
    v
Package + provenance/SBOM + release
    |
    v
When JDK has patches: rebuild image + re-run tests
```

**Practical principles:**

- Pin **vendor/build/patch** instead of using an uncontrolled `latest` tag.
- Record the exact `jlink` command, root modules, options, and source checksums.
- Do not modify the installed JDK to delete modules; create a separate output image.
- Test the actual application on the final image, not just `--list-modules`.
- Verify `ServiceLoader`, TLS, JDBC drivers, locale/charset, DNS, and native dependencies.
- If the application requires observability, verify diagnostic modules/tasks before stripping tools.
- When security updates are needed, **rebuild** the image from the **patched JDK**, rather than just replacing the JDK on the build server.
- For cross-linking, test the image on the exact target OS/CPU architecture.

### Illustrative Dockerfile (Not a Production-Verified Template)

```dockerfile
FROM eclipse-temurin:25-jdk AS build
WORKDIR /build
COPY app.jar /build/app.jar
RUN jlink --add-modules java.base,java.logging,java.net.http --output /build/runtime

FROM debian:bookworm-slim
WORKDIR /app
COPY --from=build /build/runtime /opt/runtime
COPY --from=build /build/app.jar /app/app.jar
ENTRYPOINT ["/opt/runtime/bin/java", "-jar", "/app/app.jar"]
```

**Assumptions and limitations:** `app.jar` has a main manifest; the module graph here is **illustrative only** and may not suffice for a given application; the JVM runtime must be compatible with the base OS's native libraries. In production, pin image digests, run functional tests, and check for missing modules/providers.

## 13. Distinguishing from Other Java 24 Technologies

| Capability | What problem does it solve? | Status/relationship |
| --- | --- | --- |
| **JEP 493** | Reduces JDK distribution size while still allowing `jlink` without JMODs | JDK 24 tool feature, **build-time opt-in** |
| **`jlink` custom image** | Selects modules to build a slim Java runtime | Available since Java 9; JEP 493 changes the **source of system modules** |
| **JEP 483 AOT Class Loading & Linking** | Improves class loading/linking work at JVM startup | **Different from `jlink`**; not about omitting JMODs |
| **CDS/AppCDS** | Reuses class metadata for runtime | Separate mechanism; does not determine JMOD presence |
| **GraalVM Native Image** | Generates a native executable | Not a `jlink` runtime image |
| **Stream Gatherers (JEP 485)** | Intermediate operations of the Stream API | **Final in Java 24** |
| **Class-File API (JEP 484)** | Reads/generates/transforms class files | **Final in Java 24** |
| **Virtual threads / JEP 491** | Improves concurrency and pinning | Not directly related to JDK archive size |

**Notably:** "linking" in **AOT Class Loading & Linking** and "linking runtime images" are **two different concepts**. Do not infer startup performance gains simply from a JDK distribution omitting JMODs.

## 14. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| No `$JAVA_HOME/jmods` | Vendor distributed a linkable-runtime JDK without needing JMODs | Check `jlink --help` and run explicit module linking |
| Module `java.base` not found | JDK does not support image-based linking, wrong `JAVA_HOME`, or wrong module path | Verify module source/capability; do not guess from vendor name |
| `ALL-MODULE-PATH` reports needing `--module-path` | Change introduced in JDK 24 | Select needed modules or provide an actual module path |
| Runtime missing `java.net.http`, `java.sql`, or provider | Incomplete module graph; reflection/services not detected | Add module/provider, test on the final image |
| Cannot include `jdk.jlink` in output | Image-based linking limitation | Remove that module from the graph; use a full JDK/toolchain if needed |
| `jpackage` fails on `jdk.jlink` | May encounter early JDK 24 bug | Verify patch, see JDK-8345185, upgrade to a patched JDK |
| Cross-linked image fails to run on another OS | Missing corresponding target JMODs/native binaries | Obtain target JMODs and test on that OS |
| Cross-linking rejected due to version/vendor | Stricter checks starting in JDK 26 | Use modules with the exact same vendor and release as the `jlink` tool JDK |
| Runtime has vulnerability already patched in newer JDK | Image was built from an older JDK | Rebuild image from a patched JDK |

When investigating, save the **full `jlink` command, stdout/stderr, `java --version`, `jlink --help`, module graph, OS/arch, and JDK vendor/patch**.

## 15. Practice Exercises and Test Matrix

| Test | Action | Success criterion |
| --- | --- | --- |
| Capability | Run `jlink --help` | Confirm enabled/disabled for the binary used |
| Module source | `jlink --verbose` with `java.base` | Know when `jrt:/` is read |
| Minimal image | Link `java.base` then `--list-modules` | Runnable image containing only resolved modules |
| Modular app | Link the `com.example.hello` example | Launcher runs, `java.logging` present |
| Dynamic dependencies | Test app with TLS/providers/locales | No missing modules at runtime |
| JDK 24 rule | Try `ALL-MODULE-PATH` without module path | Receive controlled error |
| `jdk.jlink` output | Try in an enabled JMOD-less environment | Understand and do not ignore the limitation |
| Cross-platform | Have proper target JMODs and target test runner | Image matches target OS/arch/vendor/version |
| Size | Compare each artifact type with an equivalent baseline | Do not conflate archive, installed size, and custom image |
| Security update | Rebuild from patched JDK | Updated image, integration tests still pass |

### Self-Check Questions

**1.** If a JDK lacks `jmods/` but `jlink --help` says *Linking from run-time image enabled*, does that mean the JDK is broken?

No. That can be **by design under JEP 493**. Verify with a small linking operation.

**2.** Must `--enable-linkable-runtime` be added to `jlink` when building an application?

No. That is a **JDK build-time configuration flag**, not an argument for the application-side `jlink` command.

**3.** Does JEP 493 make custom runtime images 25% smaller?

There is no such guarantee. The ~25% target is for **JDK distribution size** when packaged JMODs are omitted, not a reduction ratio for every output runtime.

**4.** Why does running `jlink --add-modules ALL-MODULE-PATH` without `--module-path` fail on JDK 24+?

Because JDK 24 requires an **explicit** module path when using the special token `ALL-MODULE-PATH`. Selecting specific root modules is the right approach when you want a slim runtime image.

**5.** What must be done after the source JDK receives a security patch?

**Rebuild the custom image**, verify the module graph, and re-run smoke/integration tests. Older images do not automatically receive patches.

## 16. Adoption Checklist

- [ ] Confirm that the JDK distribution in use **has** linking from run-time image enabled.
- [ ] Distinguish the **JDK build flag** `--enable-linkable-runtime` from `jlink` options.
- [ ] Do not enable `--enable-preview` for JEP 493.
- [ ] Do not manually delete `jmods/` from a JDK that does not support this mode.
- [ ] Use `jlink --help`/`--verbose` to verify rather than guessing.
- [ ] Choose an appropriate **module graph**; do not assume `ALL-MODULE-PATH` is needed.
- [ ] When using `ALL-MODULE-PATH` on JDK 24+, provide a valid `--module-path`.
- [ ] Provide **application/third-party** modules via module path where needed.
- [ ] Test JDBC, crypto/TLS, locale, charset, native libraries, and service providers.
- [ ] Do not expect image-based linking to produce output containing `jdk.jlink` for further linking.
- [ ] For cross-linking, have **target JMODs** and compatible version/vendor, especially on JDK 26+.
- [ ] If using `jpackage`, check patches and service binding configuration of the target JDK.
- [ ] Measure download size, installed size, and output image size separately.
- [ ] Be prepared to **rebuild images when JDK security patches are released**.
- [ ] Deploy on a still-maintained JDK; do not keep non-LTS Java 24 as a default.

**Conclusion:** JEP 493 allows a **specially built JDK** to link new runtime images from the **existing runtime image**, without needing to carry the JDK's own JMODs. The main benefit lies in JDK distribution cost. Module selection, provider handling, testing, and security remain the deployment team's responsibility; the absence of `jmods/` **is not a bug**, nor is it **a reason to ignore platform and toolchain limitations**.

## Official Sources and Implementation References

- [JEP 493 — Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493) — goals, configuration, and limitations.
- [Oracle — The Arrival of Java 24](https://blogs.oracle.com/java/the-arrival-of-java-24) — notes JEP 493 and its optional JDK build-time nature.
- [Java SE 24 — jlink Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html) — module path, root modules, options, services, and plugins.
- [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — rule requiring an explicit module path for `ALL-MODULE-PATH`.
- [Eclipse Adoptium — Temurin JDK 24 enables JEP 493](https://adoptium.net/en-GB/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled) — capability checks, runtime examples, vendor numbers, jpackage, and cross-linking.
- [OpenJDK build configuration](https://github.com/openjdk/jdk/blob/master/make/autoconf/jdk-options.m4) — `enable-linkable-runtime` parameter in the JDK build.
- [Dev.java — Creating Runtime and Application Images with JLink](https://dev.java/learn/creating-runtime-and-application-images-with-jlink/) — module graphs and custom images.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html) — stricter version/vendor checks in cross-linking.
- [Oracle — Packaging Tool User's Guide, JDK 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-tool-user-guide.pdf) — service binding and jpackage from JDK 25 onward.
- [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483) — distinguishing AOT startup from jlink.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — choosing supported and updated JDKs.
