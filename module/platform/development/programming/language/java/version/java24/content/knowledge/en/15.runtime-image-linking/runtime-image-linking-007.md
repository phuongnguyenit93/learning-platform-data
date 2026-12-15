# Comparing Size, Execution Capability, and Runtime Update Responsibilities

## 1. Learning Objectives and Current Java Status

After this lesson, you will be able to:

1. Distinguish a **full JDK**, a **custom runtime image** created by `jlink`, and a **complete deployment bundle** containing runtime, application, libraries, and configuration.
2. Measure and compare **on-disk size**, **artifact/container size**, launchability, and features that actually work, rather than evaluating solely by MB count.
3. Use `jdeps` to estimate module dependencies, use `jlink` to build a runtime image, and test using **the exact `java` executable inside the image**.
4. Detect missing modules related to reflection, `ServiceLoader`, JDBC drivers, charsets, locales, TLS, observability, and runtime-only capabilities.
5. Understand the impact of **JEP 493 — Linking Run-Time Images without JMODs** in Java 24, without confusing **JDK distribution** size reduction with shrinking **every custom runtime**.
6. Establish a security update workflow for packaged runtime images: **rebuild from patched JDK → test → re-release → deploy/rollback**.

> **Knowledge still applicable as of November 2026:** `jlink` is the standard tool for creating runtime images from Java Platform Module System (JPMS) modules. Java 24 introduced **JEP 493**, allowing a JDK distribution to be **built so `jlink` links directly from the runtime image without needing a `jmods/` directory**. This feature **depends on a JDK build-time choice**, and is not enabled by default across every JDK from every vendor. Java 26 also tightened version/vendor checks during **cross-linking**. In Java 27, `jlink` documentation favors `--compress=zip-N` syntax; the `--compress=2` level from Java 24 docs is now **deprecated** in newer JDKs. Use a still-supported JDK and inspect `jlink --help` on the exact target JDK.

This lesson belongs to the **Runtime Image Linking** chapter in module `JAVA_VERSION_JAVA24`. A runtime image can package the modules needed for apps using Stream Gatherers, the Class-File API, virtual threads, AOT, or post-quantum cryptographic algorithms, though it does not automatically enable those features. The focus here is **balancing resource savings against functional completeness, and maintaining runtime patches**.

## 2. What Does `jlink` Produce?

`jlink` takes a set of **root modules** and links them along with **transitive module dependencies** into a runtime directory containing the `java` executable and required JVM/module components.

```text
JDK used to build
 |-- jlink
 |-- module graph (java.base, java.logging, java.net.http, ...)
 |
 +---- jlink --add-modules java.base,java.logging,java.net.http
                     |
                     v
             custom-runtime/
               |-- bin/java
               |-- conf/
               |-- legal/
               |-- lib/
               `-- ...
                     +
                application.jar
                     |
                     v
          custom-runtime/bin/java -jar application.jar
```

`jlink` produces a **runtime**, not necessarily packaging the application JAR itself. For standard classpath applications, you still must **distribute the JAR and libraries** alongside the runtime. For modular applications, `jlink --module-path ... --add-modules module.name` can include application modules in the image and create a launcher via `--launcher`.

### Comparing Three Options

| Criterion | Full JDK | Minimal runtime image | Full-featured runtime image |
|---|---|---|---|
| Purpose | Build and development environment with compiler/tools | Running an application with a small module set | Running an application with all verified production needs |
| Contents | Runtime, tools (`javac`, `jlink`, `jdeps`, ...), distributed JDK modules | `java`, JVM, and closure of selected root modules | Minimal components **plus** modules/providers/observability needed at runtime |
| Size | Typically larger than trimmed runtimes, though varies by vendor and packaging | Usually smallest among images able to run a demo | Larger than minimal image to support TLS, locales, JDBC, JFR, ... |
| Runnability | Many components preinstalled; still needs correct JARs/dependencies | Runs only if **actual needs** fall within retained modules | Real deployment target, yet still needs integration tests |
| Flexibility to add modules | Often available if vendor-packaged | Cannot synthesize stripped modules at runtime | Adding modules requires **rebuilding the image** |
| JDK patching | Update JDK via vendor/OS packages | **Must rebuild, test, and redeploy image** | **Same update responsibility as minimal image** |
| Production use | Simple, though may carry excess size/tools | Suitable only after verifying sufficient modules | Reasonable if benefits outweigh operational overhead |

No fixed size-reduction ratio holds for every application. An app using only `java.base` can yield a very small runtime; a desktop `java.desktop` app or one with networking, databases, locales, and providers may need many modules and be significantly larger.

## 3. Distinguishing JEP 493 from Core `jlink` Functionality

**JEP 493 in Java 24** primarily addresses the **linking JDK** having to carry extra `.jmod` files. On a JDK built with this feature enabled, `jlink` can draw module data from the **JDK's runtime image**, without needing `jmods/`. The JEP targets roughly a **25% reduction in JDK distribution size** by eliminating duplicated packaged modules.

This **does not mean** running `jlink` for any application yields a runtime 25% smaller. Two distinct comparisons exist:

- **JDK distribution optimization:** comparing the size of a **JDK package/build** with and without packaged JMODs.
- **Custom runtime optimization:** comparing runtimes with **exact chosen modules**, resources, and compression, without relying on a fixed ratio.

Example from **Eclipse Temurin JDK 24**: this vendor enabled JEP 493 from its published builds, reporting download sizes reduced by roughly **35%** and installed disk footprint reduced by roughly **15%**. These are **results for one specific vendor and packaging approach**, not a guarantee for images you generate for your application.

### Checking Whether a JDK Supports Linking Without JMODs

On the machine in use:

```bash
java --version
jlink --version
jlink --help
```

If the JDK has the capability enabled, the end of `jlink --help` may contain:

```text
Capabilities:
      Linking from run-time image enabled
```

If this capability is present, **lacking `$JAVA_HOME/jmods` can be completely normal**. Conversely, if the JDK has not enabled it and `jmods` is missing, `jlink` may fail to find the JDK modules needed for linking.

**Do not use rules like "Java 24 always has `jmods`" or "Java 24 never has `jmods`."** The difference lies in the **vendor-built JDK**, not a Java preview language feature. On JDKs without JEP 493 enabled, the `.jmod`-based workflow remains supported.

### A Limitation to Remember When Using JMOD-less Builds

In JEP 493's **linking from runtime image** mode, limitations apply such as **not being able to link `jdk.jlink` into the new runtime itself**. An unconsidered `--bind-services` command or packaging tool pulling in too many providers can inadvertently bring `jdk.jlink` into the module graph and cause an error. Therefore:

1. Prefer only the root modules truly needed.
2. Use `--bind-services` only after evaluating `ServiceLoader` needs and module-graph changes.
3. If encountering a `jdk.jlink`-related error, check JEP 493 capability, included modules, and the JDK/vendor in use; **do not blindly add all modules to fix errors**.

## 4. Size Metrics Must Be Fair

When comparing, record at least **four quantities**:

| Metric | Meaning | Common comparison pitfalls |
|---|---|---|
| **Full JDK size on disk** | Installed or extracted JDK directory | Vendor, version, JEP 493, and debug files alter the baseline |
| **Runtime image size** | `jlink` output directory | Does not necessarily include the application JAR |
| **Deployment bundle size** | Runtime + JAR + dependencies + native libraries + config/certs | Closer to the actual application size that must be distributed |
| **Container image/layer size** | Result of building an OCI image including base OS, runtime, and app | Does not equal the sum of folder sizes; layer compression, deduplication, and base image affect results |

Let:

```text
S_runtime = custom runtime size
S_app     = app.jar + third-party libraries + resources
S_other   = configuration, native resources, packaged OS components

S_delivery ≈ S_runtime + S_app + S_other
```

This formula only serves as a **distribution-cost estimate** when components do not share/duplicate data. For containers, measure actual layer sizes as well. Do not compare a **full JDK including compiler** against a **runtime-only image** and conclude the application shrinks by the same percentage.

Alongside size, track **cold-start latency**, RSS/heap, time-to-ready for requests, image build cost, and module/provider counts. `--compress` typically reduces storage size yet can affect decompression overhead at runtime; **measure on real workloads**.

## 5. JDK 24 Practice: Building a JAR and Two Runtime Images

### 5.1. Test Source Code

Create **`RuntimeCheck.java`**:

```java
import java.net.http.HttpClient;
import java.nio.charset.Charset;
import java.time.ZoneId;
import java.util.logging.Logger;

public class RuntimeCheck {
    private static final Logger LOG =
            Logger.getLogger(RuntimeCheck.class.getName());

    public static void main(String[] args) {
        LOG.info("Runtime image smoke test");

        System.out.println("Java: " + Runtime.version());
        System.out.println("HTTP default: "
                + HttpClient.newHttpClient().version());
        System.out.println("Zone: " + ZoneId.of("Asia/Ho_Chi_Minh"));
        System.out.println("UTF-8: " + Charset.forName("UTF-8"));

        if (args.length > 0 && args[0].equals("extended")) {
            // Charset dependency outside the basic charset group:
            System.out.println("Shift_JIS: "
                    + Charset.forName("Shift_JIS"));
        }
    }
}
```

In basic mode, the app uses `java.base`, `java.logging`, and `java.net.http`. The `extended` path intentionally requests `Shift_JIS` — a charset normally provided by module **`jdk.charsets`**, illustrating the risk of static analysis missing dependencies looked up by string name at runtime.

### 5.2. Compiling and Packaging

On **JDK 24**:

```bash
java --version
javac --version

javac --release 24 -d build/classes RuntimeCheck.java
jar --create --file build/runtime-check.jar \
    --main-class RuntimeCheck -C build/classes .

java -jar build/runtime-check.jar
```

Use a still-available JDK 24 when revisiting this release specifically; do not take `javac` from a newer JDK and pass `--release 24` if the goal is to test the **exact full Java 24 toolchain behavior**.

The `jar` command can be entered **on a single line** in PowerShell/CMD:

```text
jar --create --file build/runtime-check.jar --main-class RuntimeCheck -C build/classes .
```

### 5.3. Analyzing Module Dependencies with `jdeps`

```bash
jdeps --print-module-deps build/runtime-check.jar
```

With this source, `jdeps` typically reports:

```text
java.base,java.logging,java.net.http
```

`jdeps --print-module-deps` prints module names convenient to pass to `jlink --add-modules`. However, **this is not a tool proving all runtime dependencies are covered**. It mainly analyzes static references in class files. Modules accessed via reflection, service providers, dynamic class loading, JDBC drivers, resources, charsets by name, or cryptographic providers may **not be found**.

For apps with `lib/*.jar`, supply the corresponding classpath/module path to `jdeps`, rather than analyzing only the main JAR. Do not add `--ignore-missing-deps` to silence warnings before understanding missing dependencies. `jdeps` output is a **starting point**, not proof that every runtime case is covered.

### 5.4. Creating a Default Runtime

On JDK 24:

```bash
jlink \
    --add-modules java.base,java.logging,java.net.http \
    --output build/runtime-default
```

If using Windows PowerShell/CMD, enter on one line:

```text
jlink --add-modules java.base,java.logging,java.net.http --output build/runtime-default
```

`jlink` includes the three root modules and their transitive dependencies in the image. Either a JDK 24 with JMODs or one with JEP 493 enabled can create the runtime this way when properly installed/configured.

### 5.5. Creating a Size-Optimized Runtime

**Syntax specific to JDK 24:**

```bash
jlink \
    --add-modules java.base,java.logging,java.net.http \
    --strip-debug \
    --no-header-files \
    --no-man-pages \
    --compress=2 \
    --output build/runtime-compact
```

`--strip-debug` removes debug metadata, `--no-header-files` and `--no-man-pages` drop development resources, and `--compress=2` requests ZIP compression of image resources in **JDK 24**. For **JDK 27**, documentation favors `--compress=zip-6` or `zip-N` levels; `0/1/2` values are marked **deprecated**. Do not carry flags across JDKs without checking `jlink --help`.

On Windows, enter on a single line:

```text
jlink --add-modules java.base,java.logging,java.net.http --strip-debug --no-header-files --no-man-pages --compress=2 --output build/runtime-compact
```

Do not overwrite an existing output directory; to rebuild, choose another name or remove **only the verified build directory**. Never run recursive deletion against an unverified path variable.

### 5.6. Running with `java` from the **Runtime Image**

On Linux/macOS:

```bash
build/runtime-default/bin/java --version
build/runtime-default/bin/java --list-modules
build/runtime-default/bin/java -jar build/runtime-check.jar

build/runtime-compact/bin/java --version
build/runtime-compact/bin/java --list-modules
build/runtime-compact/bin/java -jar build/runtime-check.jar
```

On Windows PowerShell:

```powershell
.\build\runtime-default\bin\java.exe --version
.\build\runtime-compact\bin\java.exe --list-modules
.\build\runtime-compact\bin\java.exe -jar build\runtime-check.jar
```

Under normal conditions, the **basic mode** of `RuntimeCheck` runs on both images. Do not merely run `java -jar build/runtime-check.jar` on `PATH` and treat it as testing the custom image: the machine may be invoking the **full JDK**, hiding omitted modules.

`--list-modules` only proves the image contains the listed modules; it **does not prove** the application will work across all production scenarios. When another module is needed, a new image must be built.

## 6. Measuring Actual Size and Creating a Comparison Table

### Measuring Filesystem Size

On Linux/macOS:

```bash
du -sh "$JAVA_HOME" \
       build/runtime-default \
       build/runtime-compact \
       build/runtime-check.jar
```

Ensure `$JAVA_HOME` points to the exact JDK that ran `jlink`; otherwise the full-JDK comparison is unfair. Verify with:

```bash
java -XshowSettings:properties -version
```

On Windows PowerShell, you can sum logical bytes:

```powershell
(Get-ChildItem .\build\runtime-default -Recurse -File |
    Measure-Object -Property Length -Sum).Sum
(Get-ChildItem .\build\runtime-compact -Recurse -File |
    Measure-Object -Property Length -Sum).Sum
```

Disk directory usage, logical bytes, compressed ZIP files, and OCI container layer sizes **can differ substantially**. When optimizing download/deployment cost, measure packaged artifacts using consistent methodology.

### Results Table to Record Yourself

| Option | Measured size | Basic mode runs | Extended charset | Update responsibility |
|---|---|---|---|---|
| Full JDK 24 | *Measure yourself* | Expected to run | Expected to run if `jdk.charsets` present | Operations installs vendor-provided updates |
| `runtime-default` | *Measure yourself* | Expected to run | May lack `Shift_JIS` | **Build and release new image yourself** |
| `runtime-compact` | *Measure yourself* | Expected to run | May lack `Shift_JIS` | **Build and release new image yourself** |
| Image adding `jdk.charsets` | *Measure yourself* | Expected to run | Expected to run | **Build and release new image yourself** |

Do not state a fixed MB savings figure: results depend on vendor/JDK build, CPU/OS, root modules, plugin options, and packaging format.

### Same JAR, Yet Runtime Lacks a Feature

Run extended mode:

```bash
build/runtime-compact/bin/java -jar build/runtime-check.jar extended
```

On an image without `jdk.charsets`, `Charset.forName("Shift_JIS")` normally throws `UnsupportedCharsetException`, while the basic code path still works. This illustrates that **a passing smoke test does not suffice to prove an image meets full production requirements**.

Create a new image with the extended module:

```bash
jlink \
    --add-modules java.base,java.logging,java.net.http,jdk.charsets \
    --strip-debug --no-header-files --no-man-pages \
    --compress=2 \
    --output build/runtime-with-charsets

build/runtime-with-charsets/bin/java \
    -jar build/runtime-check.jar extended
```

This is a **JDK 24** command; on JDK 27, switch the compression option to `--compress=zip-6`. Re-measure size and evaluate the size increase for the added capability: a slightly larger image that **functions properly** beats a minimal image that fails in production.

## 7. Modules and Resources Missed by Static Analysis

`jdeps` primarily inspects static references, whereas many Java libraries load classes/providers **from configuration, string names, or `ServiceLoader`**.

| Runtime need | Module/component possibly needed | Why real testing is mandatory? |
|---|---|---|
| Charsets beyond default set | `jdk.charsets` | May only be invoked via `Charset.forName(...)` at runtime |
| International locale data | `jdk.localedata` | Users may request locales unused at compile time |
| Advanced TLS/crypto | `jdk.crypto.ec`, appropriate JCA/JCE providers | Providers are chosen dynamically; also depends on truststore/CAs |
| JDBC | `java.sql` **and** driver JAR/provider | `java.sql` does not contain third-party JDBC drivers |
| XML, naming, logging | `java.xml`, `java.naming`, `java.logging` as actually needed | Frameworks may instantiate them via reflection |
| JFR and observability | `jdk.jfr`, `jdk.management`, or required capabilities | Over-trimmed runtimes hamper incident investigation |
| Plugins, service loading | Corresponding provider module/JAR | Cannot be fully inferred from imports in a single JAR |
| Java 24+ post-quantum cryptography | Actual provider/module holding required algorithms | Must test ML-KEM/ML-DSA on the runtime image itself |

**Do not use `--bind-services` reflexively.** That option pulls service provider modules and their dependencies into the image, potentially inflating size sharply; on JEP 493 JDKs, it can also inadvertently pull in `jdk.jlink`, hitting the runtime-image linking restriction. Before using it, inspect providers:

```bash
jlink --suggest-providers java.security.Provider
```

Choose the providers needed for the application and test them. `--bind-services` also does not turn every JDBC driver JAR on the classpath into a module inside the image.

### Retaining Only Truly Needed Locales

If the system has a well-defined locale scope, combine `jdk.localedata` with `--include-locales`:

```bash
jlink --add-modules java.base,jdk.localedata \
      --include-locales=en,vi \
      --output build/runtime-locales
```

This is an **independent** locale example, not required to run `RuntimeCheck`. For multi-region deployments, test actual dates, numbers, currencies, and text; do not strip locales, timezones, or security resources arbitrarily just to hit size targets.

## 8. Updating the Runtime: Responsibility Does Not Shift to the Host

Oracle's `jlink` documentation emphasizes that **the creator of a custom runtime image is responsible for updating that image**.

If a container holds:

```text
service/
  app/app.jar
  runtime/bin/java
  runtime/lib/modules
  runtime/conf/security/
```

then when the JDK vendor releases a patch, upgrading the JDK on the **build machine or host** does not replace `runtime/lib/modules` inside the packaged artifact. Even updating the OS base image does not update the embedded standalone JVM unless you **relink** using the patched JDK.

Proper operational workflow:

```text
Security advisory / JDK upgrade schedule
           |
           v
Choose supported JDK and specific patch
           |
           v
Rebuild custom runtime with jlink
           |
           v
Verify version, modules, features
           |
           v
Smoke/integration/TLS/locale/security tests
           |
           v
SBOM + provenance + sign/finalize artifact
           |
           v
Canary/rolling deployment and monitoring
           |
           v
Synchronized app + runtime rollback on failure
```

**Source code does not have to change for a runtime update to be required.** A JDK security fix in the JVM, standard library, native code, or cryptography can require rebuilding the image even when `app.jar` stays unchanged.

### Responsibilities by Role

| Role | Responsibility |
|---|---|
| **Developers** | Declare required modules/providers and write integration tests running on the custom runtime |
| **Build/Release** | Pin JDK vendor/version, `jlink` command, checksums; create reproducible artifacts and containers |
| **Security** | Track CVEs/advisories for JDK, third-party libraries, native libs, and OS packages |
| **Operations/SRE** | Roll out new builds; monitor errors, latency, observability, and rollbacks |
| **Product Owner** | Decide the balance between size, completeness, and maintenance cost |

Even small projects need a **clear owner and update schedule**, even if one person wears multiple hats.

## 9. Building a CI/CD Pipeline with Runtime Provenance Traceability

A runtime image should be treated as an **immutable release artifact**, including metadata about the **JDK used to link it**.

Example pipeline-managed manifest (not a format required by `jlink`):

```text
application-version: 3.2.1
application-sha256: <hash-of-app-and-dependencies>
jdk-vendor:        <vendor>
jdk-version-build: <java --version and build id>
target-platform:   linux/amd64
root-modules:      java.base,java.logging,java.net.http,jdk.charsets
jlink-options:     --strip-debug --no-header-files --no-man-pages ...
runtime-sha256:    <hash-of-runtime-artifact>
```

### Minimum Steps for Safe Builds and Rebuilds

1. **Pin JDK vendor, full version/build, and platform** used to run `javac`, `jdeps`, and `jlink`. If using containers, pin the build image digest rather than a mutable tag.
2. **Build the application and dependencies**, run `jdeps` for initial root modules. Supplement from config, reflection, providers, and business tests.
3. **Link a new runtime image** with exact flags, record actual modules via `image/bin/java --list-modules`, and save checksums and SBOM.
4. **Test with `image/bin/java` itself**, on the target platform, not the CI runner's full JDK. Cover smoke tests, integration, TLS, JDBC, locale, charset, feature flags, and observability.
5. **Security-scan and sign artifacts** covering JDK modules, third-party JARs, and native OS packages. Confirm the patched JDK build is present in the output.
6. **Release runtime and application as a unit**, preserving immutable identifiers for deployment/canary/rollback of the exact tested build.
7. **Roll out gradually**, tracking error rate, startup, memory, throughput, and p95/p99. On regression, roll back the known-good **runtime + app pair**.

### Why Updating `JAVA_HOME` Alone Is Not Enough

Suppose production runs:

```bash
/app/runtime/bin/java -jar /app/app.jar
```

Upgrading `JAVA_HOME` on the host **does not replace the `/app/runtime/bin/java` executable**. You must rebuild `/app/runtime` from the patched JDK and redistribute the artifact. That is why organizations with centralized JDK patching can still overlook services bundling custom runtimes.

## 10. Multi-Platform Support and Cross-Linking Changes in JDK 26

A runtime image holds launchers, VM, and native components tied to an operating system, CPU architecture, and ABI. It is **not a platform-neutral JAR**.

| Artifact | Portable across different OS/CPUs? | Notes |
|---|---|---|
| Java bytecode JAR | **Usually yes**, if target JDK supports class version/APIs | JNI and native dependencies can break portability |
| Linux x86-64 custom runtime | **Does not run directly** on Windows x64 | JVM/native libraries are OS-dependent |
| Linux x86-64 custom runtime | **Not usable as-is** on Linux ARM64 | Different CPU architecture |
| `linux/amd64` OCI image | **Does not become** `linux/arm64` | Must build per-platform variants |
| `jlink` cross-linking | Possible when toolchain/source modules satisfy rules | Starting in **JDK 26**, version/vendor checks are stricter |

Oracle announced a change in **JDK 26**: when using `jlink` for cross-linking, **standard/JDK modules** fed for the target must **match the exact version and vendor** of the JDK containing `jlink`. Previously the tool may have been more lenient, though mixing modules from different JDK updates/vendors **was never safe practice**.

For CI/CD, build runtimes natively per target platform using the matching JDK toolchain, then run integration tests on that exact OS/architecture. Keep separate variant names/digests to avoid deploying a `linux/amd64` image to `linux/arm64`.

## 11. "Runnable" Also Encompasses Operability

Beyond smoke tests, production must satisfy additional requirements:

| Criterion | Verification question |
|---|---|
| **Functionality** | Do all key endpoints, data formats, DBs, queues, schedulers, and external services work? |
| **Internationalization** | Do charsets, Vietnamese text, locales, timezones, and currency/date formatting behave properly? |
| **Security** | Do TLS handshakes, truststore/CAs, JCA/JCE providers, certificate rotation, and ML-KEM/ML-DSA (if used) work? |
| **Observability** | Are JFR, logging, metrics, thread dumps, and JVM diagnostics sufficient for incident debugging? |
| **Resources** | Are startup time, RSS/heap, GC, CPU, throughput, and p95/p99 acceptable? |
| **Recovery** | Can the exact runtime + app artifact be rolled back with debugging evidence preserved? |
| **Maintenance** | Is there an SLA to detect/adopt JDK patches and relink/deploy the runtime? |
| **Supply chain** | Are SBOM, checksums, signatures, JDK provenance, and OS package info recorded? |

Do not strip `jdk.jfr`, `jdk.management`, or security providers merely to save space if operations still rely on them. **The goal is not the absolute smallest runtime, but the smallest runtime that preserves full functionality, security, and maintainability.**

To compare performance fairly, hold constant the JVM version, JAR, critical flags, CPU/RAM, inputs, and iteration counts. If you change GC, JDK release, and app in one test, differences cannot be attributed to `jlink`.

## 12. Common Error Reference

| Symptom | Cause | Resolution |
|---|---|---|
| `jlink` cannot find `java.base` | Wrong module path; JDK lacks JMODs and has link-from-runtime disabled | Check `jlink --help`, vendor/build, and environment |
| No `jmods` directory, suspecting broken JDK | JEP 493 may have been enabled at JDK build time | Verify capability "Linking from run-time image enabled" |
| `--bind-services` bloats image or fails on `jdk.jlink` | Pulls many providers/modules or hits JEP 493 constraint | Select needed providers; read message and restriction |
| JAR runs on full JDK but breaks in custom image | Missing module, driver, charset, crypto provider, or resource | Test via `image/bin/java`; add module and relink |
| `jdeps` returns too few modules | Reflection, service discovery, and config absent from static references | Analyze runtime requirements and run integration tests |
| HTTP works yet HTTPS fails | Missing crypto provider, truststore/CA, or TLS config | Test real TLS handshake; check `jdk.crypto.ec` and certificate chain |
| Wrong charset or locale | Missing `jdk.charsets`/`jdk.localedata` | Rebuild with required modules and test real data |
| Deprecation warning for `--compress=2` on newer JDK | JDK 27 prefers `zip-N` | Use `--compress=zip-6` and re-measure |
| Host updates JDK yet app keeps running old JVM | Self-contained runtime image has its own `bin/java` | Relink with the new patch and redeploy |
| Cross-linking rejected from Java 26 onward | Tool and standard/JDK modules differ in vendor/version | Use toolchain/modules with exact matching version |
| Custom image lacks `javac` | Image was built for running, not as a full JDK | Compile in the build stage |
| OCI image does not shrink proportionally to runtime folder | Base image, JARs, native libs, config, and layer compression | Measure actual image artifact and compare against same baseline |

## 13. Exercises, Questions, and Checklist

### Exercises

1. Run `RuntimeCheck` on full JDK 24; observe the output and modules found by `jdeps --print-module-deps`.
2. Build `runtime-default` and `runtime-compact`, record actual sizes of **both runtime images** and the **full JDK**; explain why there is no single fixed MB figure.
3. Run `extended` mode without `jdk.charsets`; observe the failure (if triggered) then relink with that module.
4. Use `jlink --help` to determine whether your JDK enables JEP 493. Why can lacking `jmods` be valid behavior?
5. On JDK 27, try `--compress=zip-6` and compare with JDK 24 compression. Why should recommended syntax be preferred?
6. For a service deployed to `linux/amd64` and `linux/arm64`, design a pipeline building **two custom runtime images** from the same portable JAR.
7. The vendor releases a JDK security update while application code is unchanged. Write the relink, test, SBOM, deployment, and rollback workflow.
8. Propose an investigation checklist when HTTPS works on a full JDK yet fails in the image: providers, truststore, certificate chain, TLS, and modules.
9. How can CI detect accidentally deploying an image built from an older JDK? Describe matching full build number, vendor, checksum, and manifest.

### Completion Checklist

- [ ] Understand differences between a full JDK, a runtime image, and a deployment bundle.
- [ ] Know that `jlink --add-modules` links transitive dependency modules too.
- [ ] Know how to use `jdeps` and its **static analysis** limits.
- [ ] Built and measured two runtime images on JDK 24.
- [ ] Always test the application using **image/bin/java**.
- [ ] Identify modules such as `jdk.charsets`, `jdk.localedata`, `jdk.crypto.ec`, and `jdk.jfr` that production may require.
- [ ] Distinguish JEP 493 **JDK distribution size reduction** from **custom runtime** size optimization.
- [ ] Know JEP 493 is enabled at **JDK build time**, not by default across all Java 24 vendors.
- [ ] Know JDK 27 favors `--compress=zip-N`, and JDK 26 tightens version/vendor checks on cross-linking.
- [ ] Know the runtime creator must **proactively apply patches**, without relying on the host JDK.
- [ ] Have a relink → test → SBOM → release → canary → rollback pipeline.
- [ ] Evaluate size **alongside** correctness, security, and diagnosability.

## Official and Currently Valid References

1. [Oracle JDK 24 — The `jlink` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html): root modules, `--compress=2`, `--strip-debug`, `--bind-services`, and update responsibility.
2. [Oracle JDK 27 — The `jlink` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): `--compress=zip-N` compression syntax, deprecation of `0/1/2`.
3. [OpenJDK — JEP 493: Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493): linking from runtime, build-time configuration, and limitations.
4. [Adoptium — Eclipse Temurin JDK 24 enables JEP 493](https://adoptium.net/en-GB/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled): vendor example enabling the JEP, archive/installed JDK sizes, and `jdk.jlink` limitation.
5. [Oracle JDK 24 — The `jdeps` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html): `--print-module-deps`, static dependency analysis.
6. [Oracle JDK 26 — Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): stricter version/vendor checking of `jlink` cross-linking.
7. [dev.java — Jlink](https://dev.java/learn/jvm/tools/core/jlink/): module closure concepts and runtime image linking.
8. [Oracle JDK 24 — The `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): checking launcher, version, and module availability.
