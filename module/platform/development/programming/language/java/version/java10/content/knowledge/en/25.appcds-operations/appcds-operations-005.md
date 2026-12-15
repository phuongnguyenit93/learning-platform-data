# `-Xshare:auto` Mode and Fallback Behavior When a CDS/AppCDS Archive Cannot Be Used (Java 10+)

## 1. Operational Problem: Must the JVM Stop If the Shared Class Archive Is Unusable?

When deploying Java applications to containers, VMs, or servers, we often want the JVM to **start up faster** using Class Data Sharing (CDS) and Application Class-Data Sharing (AppCDS). However, the class data archive (*shared archive*, typically a `.jsa` file) may be missing, unreadable, invalid, or incompatible with the running JDK.

The direct question of this lesson is:

> If the JVM **cannot use the CDS/AppCDS archive**, does `-Xshare:auto` allow the application to **continue starting up via normal class loading**?

**Answer:** On current HotSpot/OpenJDK, **yes** when a CDS archive cannot be used: `-Xshare:auto` prefers loading saved class data if possible; if the archive is missing or rejected, the JVM **forgoes CDS benefits and continues with normal class loading**. CDS is a startup/memory optimization mechanism, not a mandatory prerequisite for the program to function.

This differs sharply from `-Xshare:on`, which **requires using shared data** and can **abort JVM initialization** if the archive cannot be used, and from `-Xshare:off`, which **does not attempt to use shared data**.

Quick check with an archive path guaranteed not to exist:

```bash
java -Xshare:auto -XX:SharedArchiveFile=missing-cds-test.jsa -version
```

On a compatible HotSpot JVM, it still prints version information and exits successfully. The file `missing-cds-test.jsa` is **not created automatically just because you passed `-Xshare:auto`**.

Control check:

```bash
java -Xshare:on -XX:SharedArchiveFile=missing-cds-test.jsa -version
```

With the same missing archive, HotSpot **cannot satisfy the requirement to use CDS**, so JVM initialization fails; the exit code is non-zero. Exact stderr text depends on the JDK version.

**Do not overgeneralize:** `-Xshare:auto` only handles **CDS unavailability** via fallback; it **does not** guarantee the program continues if the classpath is missing a JAR, the application has bugs in `main`, the JVM runs out of memory, or a deployment error occurs independent of CDS.

## 2. What Are CDS and AppCDS?

**CDS (Class Data Sharing)** stores pre-processed class data in an archive so the JVM can *map* and reuse it in subsequent startups. Rather than always processing class data from scratch, the JVM can read a format already optimized for HotSpot.

**AppCDS** extends that mechanism to store **eligible application and application library classes**, not only JDK platform classes. AppCDS was introduced in **Java 10** (OpenJDK JEP 310) and remains a useful capability in modern JDK releases.

Diagram:

```text
                       JVM startup
                            |
                            v
             Is CDS/AppCDS usage requested?
                    /              \
               -Xshare:off       auto / on
                   |                 |
                   v                 v
             Skip CDS         Inspect archive
                   |                 |
                   |           +-----+------+
                   |           |            |
                   |        Usable      Unusable
                   |           |            |
                   |           v            v
                   |      Load classes   auto: fallback
                   |      from shared      |
                   |      data             +--> normal class loading
                   |                     on: initialization fails
                   v
             Normal class loading
                   |
                   v
             Run application
```

This is a **conceptual** diagram: the JVM can also mix classes from the archive with classes loaded normally; not every application class is always stored or eligible to be loaded from the archive.

Potential benefits:

- Reduced startup time by reusing prepared class data.
- Reduced metadata memory overhead and potential sharing of mapped pages across multiple JVMs.
- Optimizing startup-sensitive applications, especially when many classes load early.

**It is not:** business data persistence, caching objects on the Java heap, a database replacement, a guarantee that class loading never happens, or automatic optimization of every application by a fixed speedup factor. Benefits depend on workload, archive, JDK build, container, and runtime configuration.

## 3. Three `-Xshare` Modes to Distinguish

| Mode | What Does the JVM Do? | If the Archive Is Unusable | Common Purpose |
| --- | --- | --- | --- |
| **`-Xshare:auto`** | Attempts to use CDS when possible | **Falls back**, loading classes normally | Default/generally suitable for production |
| **`-Xshare:on`** | **Requires** using shared data | **Errors and refuses to start** when unable to satisfy | Diagnostics, archive testing |
| **`-Xshare:off`** | Does not attempt to use CDS | Still loads classes normally regardless of archive presence | Performance baseline, isolating CDS issues |

Corresponding commands:

```bash
java -Xshare:auto -jar app.jar
java -Xshare:on   -jar app.jar
java -Xshare:off  -jar app.jar
```

These examples assume a valid executable `app.jar` and a Java runtime with CDS support.

### Why Is `auto` Sensible in Production?

Because **a performance optimization should not become a mandatory single point of failure**. If an image/volume lacks the archive or an old archive becomes incompatible after a JDK upgrade, the JVM can skip the optimization and the application keeps loading classes.

### Why Should `on` Not Be Used in Production?

Oracle's current `java` launcher documentation states that `-Xshare:on` is a **mode intended for testing** and **should not be used in production**. When configuration, archive, or JDK changes, requiring CDS can make the JVM **abort at startup**, turning an optional optimization into a service outage.

### What Does `off` Mean?

`-Xshare:off` disables attempting to use shared class data. It is suitable as a baseline for measuring startup time or isolating issues caused by CDS. It **does not** "delete the archive" and is **not** an acceleration setting.

## 4. `auto` Means "Use If Possible", Not "Auto-Create Archive"

The two uses of **auto** are very easy to confuse:

1. **`-Xshare:auto`**: *automatically use the CDS archive if possible*, otherwise run normally.
2. **`-XX:+AutoCreateSharedArchive`**: a **separate HotSpot option** that creates/recreates a dynamic CDS archive under specific conditions.

**`-Xshare:auto` does NOT mean "if the archive is missing, the JVM generates a new file automatically."**

Example:

```bash
java -Xshare:auto -XX:SharedArchiveFile=missing.jsa -version
```

In general, the command above does not create `missing.jsa`; the JVM checks and falls back when the archive does not exist.

Conversely, an optional **archive-creating** usage on current JDKs supporting `-XX:+AutoCreateSharedArchive` is:

```bash
java -XX:+AutoCreateSharedArchive \
     -XX:SharedArchiveFile=app.jsa \
     -cp app.jar com.example.Main
```

This command assumes a matching JAR and main class, run in a shell supporting `\` for line continuation. When the archive is missing, the JVM can create a **dynamic archive on exit** for the next run; when an archive was built by a different JDK, refresh capability depends on specific version rules. **Use only after confirming your exact JDK build and application packaging support it.**

Java SE 25/27 documentation also describes modern AOT cache optimizations. These are separate mechanisms or extensions beyond traditional CDS; **do not equate all AOT caches with `-Xshare:auto` or assume all archives are managed identically**.

## 5. Default Archive and Custom AppCDS Archive Are Two Separate Concepts

On many modern HotSpot/JDK distributions, the JVM ships with a **default CDS archive** containing data for common JDK classes. According to Oracle documentation, since **JDK 12**, Oracle JDK provides a pre-packaged default archive.

Typical paths look like:

```text
Linux/macOS:  $JAVA_HOME/lib/server/classes.jsa
Windows:      %JAVA_HOME%\bin\server\classes.jsa
```

These are **typical locations**, not a guarantee that every distribution, architecture, or container image uses that exact path.

Without specifying a custom archive, HotSpot can automatically use the default archive when allowed:

```bash
java -Xshare:auto -version
```

To request using an archive generated for an application:

```bash
java -Xshare:auto -XX:SharedArchiveFile=app.jsa -cp app.jar com.example.Main
```

**Key difference:** the default CDS archive is primarily tied to the JDK and platform classes; an AppCDS archive additionally contains recorded application/library classes. Some setups have a **base static archive** and a **dynamic archive** layered on top.

The `-XX:SharedArchiveFile` format can accept one or two archives depending on the JDK contract:

```text
-XX:SharedArchiveFile=static_archive:dynamic_archive
```

On **Windows**, when listing two files in that syntax, the separator is a semicolon `;` instead of a colon `:`. Newer documentation also allows omitting the base in many cases because a dynamic archive stores metadata about its base.

**Do not assume that merely passing `-XX:SharedArchiveFile` means the application is using AppCDS.** You must confirm the archive exists, is compatible, was loaded, and actually serves application classes.

## 6. Practical Reasons an Archive Cannot Be Used

| Cause | Operational Symptom | Expected Behavior with `-Xshare:auto` |
| --- | --- | --- |
| `.jsa` file does not exist | Wrong path, not generated yet, missing volume mount | JVM skips CDS archive and can continue |
| Corrupted/invalid archive | Truncated file, bad format, cannot be mapped | Skips sharing mechanism if error is within CDS scope |
| Archive from another JDK/build | JVM reports incompatible archive metadata/properties | Falls back instead of forcing archive use |
| Major JVM config changes | VM flags at creation and runtime are incompatible | May disable all or part of CDS optimization |
| JAR/classpath/module path changed | Archive no longer matches class sources | Some or all archived classes cannot be used |
| Different container environment | Image has new runtime but archive from old image | Should not rely on the old archive |
| File access/mapping permissions | OS denies reading/mapping the archive | Diagnostic logs needed; CDS may be skipped |
| Certain special module options | CDS may be disabled by the VM option itself | Application still loads classes normally absent other errors |

**To be precise:** not every classpath/JAR difference causes the **JVM to abort or the entire archive to be rejected**. In some scenarios, the JVM still uses the platform archive while skipping mismatched application classes. Outcome depends on archive type, JDK, module options, and degree of mismatch.

**JDK build changes:** a CDS archive holds internal data tied to the **JDK build**, not arbitrarily portable interchange data across all JVMs. Build the archive against the exact deployed runtime image/container, or use a vendor-supported refresh mechanism.

**JAR changes:** an archive can rely on information about the JARs at creation time. When you rebuild a JAR or change class sources, the old archive may become unusable; regenerate the archive in the release pipeline or use a controlled self-managed mechanism.

## 7. The Actual Fallback Flow

When starting with `-Xshare:auto`, you can picture:

```text
1. Read JVM configuration and archive path (default or specified).
2. Attempt to open, verify header/metadata, and map a valid archive.
3a. If compatible: use shared data for eligible classes.
3b. If incompatible: discard relevant CDS benefit, load classes normally.
4. Continue JVM initialization, load main class, and invoke main absent other errors.
```

Verified on JDK 21 in the case of an **intentionally non-existent archive**, using:

```bash
java -Xshare:auto \
     -XX:SharedArchiveFile=/tmp/does-not-exist.jsa \
     -version
```

The command succeeds and `java -version` output is still printed. Adding logging:

```bash
java -Xshare:auto \
     -XX:SharedArchiveFile=/tmp/does-not-exist.jsa \
     -Xlog:cds=info -version
```

HotSpot logs indicate the specified archive was not found, yet the JVM **does not treat this as a fatal error in auto mode**.

**Do not hardcode exact log lines across all JDKs:** paths, timestamps, log levels, wording, and diagnostic details vary by version/vendor. Check the **exit code**, whether the program entered `main`, and key log details instead of matching a fixed error string.

## 8. Distinguishing Two Kinds of "Keep Running"

There are at least two scenarios:

### 8.1. The Entire Specified Archive Cannot Be Used

For example, `missing.jsa` does not exist or is corrupted. With `auto`, the VM can reject it and fall back to normal class loading. This is a **full fallback for that archive**.

### 8.2. The Archive Remains Partially Usable

For example, the base JDK CDS is valid, while some application classes cannot be used because a JAR changed, the classpath no longer matches, or module options differ. The JVM may still use some shared data while loading the remaining classes normally.

Therefore, "the process started successfully" **does not prove AppCDS applied to every class**, and "no application class came from the archive" **does not mean the JVM isn't using default CDS for JDK classes**.

If your goal is **testing AppCDS effectiveness**, measure which classes actually loaded from `shared objects file` and whether startup improved. If your goal is **service continuity when the archive fails**, verify that execution continues under `-Xshare:auto`.

## 9. Quick Command-Line Verification Guide

First confirm the JDK/VM:

```bash
java -version
```

`java -version` requires no application, making it ideal for isolating JVM startup behavior.

### Case 1: Allow Fallback

```bash
java -Xshare:auto -XX:SharedArchiveFile=missing-cds-test.jsa -version
```

**Expected on HotSpot:** exit code `0`, version information still printed; assuming the archive path truly does not exist.

### Case 2: Require CDS Strictly

```bash
java -Xshare:on -XX:SharedArchiveFile=missing-cds-test.jsa -version
```

**Expected:** **non-zero** exit code, error message indicating the shared archive could not be used; a Java program will not start if a main class replaces `-version`.

### Case 3: Explicitly Disable CDS

```bash
java -Xshare:off -XX:SharedArchiveFile=missing-cds-test.jsa -version
```

**Expected:** exit code `0`, does not attempt to use CDS, no archive file required. Useful baseline for ruling out CDS effects.

### Checking the Exit Code

In **Bash/sh**, immediately after the command under test:

```bash
echo $?
```

In **PowerShell**, after invoking Java:

```powershell
$LASTEXITCODE
```

**Warning:** do not run another command before reading the exit code, or the status result will be overwritten. And do not run `-Xshare:on` in production just to "guarantee performance": that mode is **deliberately fail-fast for testing**.

## 10. Java 17+ Program Self-Testing All Three Modes

To avoid depending on whether an archive file happens to exist in the working directory, the example below **creates a dedicated temporary directory**, picks a non-existent `missing.jsa` path, and spawns three child JVM processes.

Each child JVM runs **this same test class** with the `--child` argument and prints `APP_OK` only if the VM started up to `main`. The program does not depend on HotSpot-specific error messages; it checks exit codes and whether the application reached `main`.

Create `AppCdsFallbackProbe.java`:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;

public final class AppCdsFallbackProbe {

    record Outcome(int exitCode, boolean reachedMain) { }

    static Outcome launch(String mode, Path missingArchive)
            throws Exception {

        String executable = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT)
                .contains("win") ? "java.exe" : "java";

        String javaExecutable = Path.of(
                System.getProperty("java.home"),
                "bin", executable).toString();

        List<String> command = List.of(
                javaExecutable,
                "-Xshare:" + mode,
                "-XX:SharedArchiveFile=" + missingArchive,
                "-cp", System.getProperty("java.class.path"),
                AppCdsFallbackProbe.class.getName(),
                "--child");

        Process process = new ProcessBuilder(command)
                .redirectErrorStream(true)
                .start();

        String result = new String(
                process.getInputStream().readAllBytes(),
                StandardCharsets.UTF_8);

        int exit = process.waitFor();

        return new Outcome(
                exit,
                result.contains("APP_OK"));
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && args[0].equals("--child")) {
            System.out.println("APP_OK");
            return;
        }

        Path directory =
                Files.createTempDirectory("cds-fallback-");
        Path missing = directory.resolve("missing.jsa");

        try {
            Outcome auto = launch("auto", missing);
            Outcome on = launch("on", missing);
            Outcome off = launch("off", missing);

            System.out.println("archive.exists="
                    + Files.exists(missing));
            System.out.println("auto.exitZero="
                    + (auto.exitCode() == 0));
            System.out.println("auto.reachedMain="
                    + auto.reachedMain());
            System.out.println("on.exitNonzero="
                    + (on.exitCode() != 0));
            System.out.println("on.reachedMain="
                    + on.reachedMain());
            System.out.println("off.exitZero="
                    + (off.exitCode() == 0));
            System.out.println("off.reachedMain="
                    + off.reachedMain());

            boolean passed =
                    !Files.exists(missing)
                    && auto.exitCode() == 0
                    && auto.reachedMain()
                    && on.exitCode() != 0
                    && !on.reachedMain()
                    && off.exitCode() == 0
                    && off.reachedMain();

            if (!passed) {
                throw new AssertionError(
                        "CDS launch check failed");
            }

            System.out.println("tests=PASS");
        } finally {
            Files.deleteIfExists(missing);
            Files.delete(directory);
        }
    }
}
```

Compile/run on **JDK 17+ with HotSpot/OpenJDK**:

```bash
javac --release 17 AppCdsFallbackProbe.java
java AppCdsFallbackProbe
```

Result **executed and verified on OpenJDK 21**:

```text
archive.exists=false
auto.exitZero=true
auto.reachedMain=true
on.exitNonzero=true
on.reachedMain=false
off.exitZero=true
off.reachedMain=true
tests=PASS
```

**Reading the output:**

1. `archive.exists=false` confirms the archive intentionally did not exist before or after the three runs; `-Xshare:auto` alone does not create the file.
2. `auto.exitZero=true`, `auto.reachedMain=true`: the JVM ignored the archive issue and the application still reached `main`.
3. `on.exitNonzero=true`, `on.reachedMain=false`: the VM could not satisfy the mandatory CDS requirement and **aborted before entering application code**.
4. `off.exitZero=true`, `off.reachedMain=true`: with CDS disabled, execution proceeds normally without needing an archive.
5. `tests=PASS` prints only when all test conditions above hold.

This example does not build/archive an application JAR because its sole goal is **comparing startup policies when a specified archive is missing**; it is **not** a benchmark proving AppCDS stores application classes. To test that, build a valid application archive and inspect class-loading logs as covered next.

The program uses `ProcessBuilder` to pick the exact Java executable from the parent process's `java.home`, avoiding cases where the shell resolves a different Java binary on `PATH`. On non-HotSpot JVMs/vendors, some flags or behaviors may differ; rerun tests on your **product runtime image** rather than treating the example as a universal contract across every JVM in the world.

The temporary directory used for the test is deleted in `finally`. Do not run this test in an environment that forbids creating temporary directories or spawning child processes unless proper permissions are configured.

## 11. How to Confirm Whether the JVM Actually Used the Archive

Successful application startup is not enough to prove CDS was enabled and **loaded classes from the archive**. Use HotSpot's **JVM Unified Logging**:

### Inspecting Opening/Mapping of the CDS Archive

```bash
java -Xshare:auto -Xlog:cds=info -version
```

When the default archive is usable, logs may show lines reporting **trying to map**, **Opened archive**, or **Mapped ... region** along with the actual file path. Log structure is not fixed across JDKs.

When intentionally using a missing archive:

```bash
java -Xshare:auto \
     -XX:SharedArchiveFile=missing-cds-test.jsa \
     -Xlog:cds=info -version
```

Verified on OpenJDK 21: logs state the specified archive was not found and the shared archive could not be used, **yet the JVM still prints version info**.

### Inspecting Which Source Loaded Each Class

```bash
java -Xshare:auto -Xlog:class+load=info -jar app.jar
```

When a class loads from a shared archive on HotSpot, the log may record `source: shared objects file`. When loaded normally, it may report the module image or corresponding JAR.

**Distinguish JDK classes from application classes:** finding `java.lang.Object source: shared objects file` proves **CDS for JDK classes** is active, **not** that application classes are stored in AppCDS. If your goal is verifying AppCDS, look for your application's own class names in the log.

**Do not enable verbose class-load logging continuously in production** without a reason, as line volume is high and adds I/O cost. Use it in staging or during controlled diagnostic windows.

## 12. AppCDS Archives Must Match the JDK Build and Classpath

Current `java` launcher documentation states several important constraints for CDS archives:

- **Archives depend on the JDK build**; do not copy an archive from a different JDK build expecting it to always work.
- **JARs must match archive creation time**; modifying a JAR can render the archive unusable.
- **Classpath at archive creation and runtime** must satisfy documented compatibility conditions; in common AppCDS modes, building archives from packaged JARs is safer than relying on exploded class directories.
- Special module/path options can **disable** CDS or permit only partial use.
- An AppCDS archive can store metadata referencing a base archive; preserve the exact combination across deployments.

Do not merely check whether a `.jsa` file exists; **existing differs from being usable**.

Container environment example:

```text
Build image:
  JDK build A
  app.jar version 1
  app.jsa generated with A + app.jar version 1

Different deploy image:
  JDK build B
  app.jar version 2
  app.jsa still from previous image
```

In this situation, compatibility is no longer guaranteed. With `-Xshare:auto`, the application may still start normally, **but loses CDS benefits**, so startup time or footprint may change.

**Right fix:** build/rebuild the archive as part of the artifact/image matching the new runtime, or apply an automatic archive mechanism supported by that exact JDK. Do not switch to `-Xshare:on` in production to "force" the JVM to use an invalid archive.

## 13. Verifying AppCDS with Real Packaging Paths

In environments where the application is packaged as a JAR, a current HotSpot workflow can use a **dynamic CDS archive**:

```bash
java -XX:ArchiveClassesAtExit=app.jsa \
     -cp app.jar com.example.Main
```

This runs the application and creates a dynamic archive when the JVM exits under supported conditions. On the next run:

```bash
java -Xshare:auto \
     -XX:SharedArchiveFile=app.jsa \
     -cp app.jar com.example.Main
```

This is an **illustrative workflow**: `app.jar`, `com.example.Main`, and normal application exit are assumed preconditions. Consult documentation for your **actual JDK release** because archive and AOT options continue to evolve.

On many newer JDKs, consider `-XX:+AutoCreateSharedArchive` to simplify archive creation and usage. Java SE 25 docs note it can create an archive when missing and refresh certain archives built by JDK 19 or later when the JDK build changes. **Do not extrapolate that behavior to all older archives** or assume `-Xshare:auto` does the same thing.

For some containerized or framework applications, newer JDK AOT cache mechanisms may fit better than traditional dynamic CDS. Evaluate the **actual deployed runtime**, rather than following historical Java 10 procedures when the current JDK provides a better deployment option.

## 14. Why You Shouldn't Say "With auto, Every Startup Error Is Ignored"

`-Xshare:auto` allows **skipping an unusable CDS optimization**, not **ignoring JVM or application errors**.

The following errors **can still cause the JVM or program to fail**, even when auto is active:

| Error | Example | Why auto Does Not Solve It |
| --- | --- | --- |
| Main class not found | Wrong `-cp` or `-jar` | Class loader cannot locate the program |
| Missing dependency | `NoClassDefFoundError` | Archive does not replace runtime classpath dependencies |
| Invalid bytecode version | `UnsupportedClassVersionError` | Target JVM cannot read `.class` format |
| Missing API at runtime | `NoSuchMethodError` | JDK/dependency mismatch |
| Invalid JVM option | Unsupported flag | Option parsing error, not merely a CDS issue |
| Insufficient memory/resources | Cannot allocate heap/metaspace | Not mitigated by CDS fallback |
| `main` throws exception | Misconfigured app, I/O failure | CDS does not fix application logic |
| Malicious/untrusted archive | Uncontrolled file origin | Requires provenance/security controls, not just fallback |

**Example:** if `-Xshare:auto` runs while `app.jar` disappears from the container, skipping the archive cannot materialize the application's main class. Thus, separate **startup optimization issues** from **functional deployment failures**.

Do not use low CDS failure rates as proof that a system is secure or has complete dependencies.

## 15. Handling Issues: Three Different Goals

### A. Want the Service to Always Start Even If the Archive Fails

Keep `-Xshare:auto` (or HotSpot's equivalent default), verify no **mandatory** CDS enforcement flag remains, and monitor actual startup times.

### B. Want to Know Whether the Archive Is Actually Usable

In **staging/test**, add `-Xlog:cds=info` and `-Xlog:class+load=info` logging to inspect which classes load from shared objects. If **deliberate fail-fast verification** is needed, use `-Xshare:on` in a test environment where you control the archive.

Do not make `-Xshare:on` your production policy just because it catches archive errors early.

### C. Want to Prove AppCDS Improves Performance

Compare equivalent startup runs:

```text
A. -Xshare:off   (CDS disabled)
B. -Xshare:auto  (compatible archive present)
C. -Xshare:auto  (archive missing -> fallback)
```

Keep JDK/container, classpath, dependencies, CPU, memory limits, workload, and warmup consistent; run multiple iterations. Use `-Xshare:on` only as a secondary check to confirm archive usability in tests, **not** as a production application baseline.

Measurements should capture time from process launch until application **ready**, not just when the JVM prints its first line; also inspect memory footprint, classes loaded from the archive, and container resources.

## 16. Observing Fallback in Production Without Disruption

`-Xshare:auto` is designed to be fail-safe, which also means it can **mask a performance regression**: the application still starts so readiness/health checks stay green, yet startup latency climbs after a JDK upgrade or when an archive volume is missing.

Helpful operational practices:

1. In CI or staging, run at least one **valid archive** check and verify key classes load from shared data if AppCDS is a target goal.
2. Record JDK vendor/build, container image digest, archive path, and artifact version used to build the archive.
3. Enable `cds=info` logging per observability policy and capture it during incident analysis.
4. Alert on **startup latency** or chosen performance SLOs rather than checking only process liveness.
5. Keep application deployment independent of CDS archive presence.
6. If an archive is missing/mismatched, **regenerate the right archive** or adjust release packaging; do not force `on` in production.
7. Use `-Xshare:off` as a control experiment when isolating whether an issue involves CDS.

**Do not automatically page critical alerts just because a log says an archive wasn't used** if fallback is permitted; alert severity should reflect performance impact and product policy. However, a clear jump in startup latency may warrant action.

## 17. Access Permissions, Security, and Archive Provenance

Because a shared archive is a runtime-dependent artifact containing metadata tied to application code, manage it as part of a **trusted build/deploy pipeline**:

- Build in controlled build/staging environments; do not accept files arbitrarily from unverified sources.
- Prevent untrusted processes from modifying the archive while other applications use it.
- Grant read permission to the JVM service user and restrict write permission in production.
- Bind the archive to the exact JDK build, image, and application artifact version.
- Measure and manage storage size; a shared archive is not necessarily smaller than the full JAR.
- Do not treat `-Xshare:auto` as a file signature or provenance verification tool.

If a malicious or untrusted archive appears, the safeguard is not "auto will just skip it." The fallback contract applies when an archive is **unusable**; it does not replace authentication, provenance control, and file protection. Use filesystem/image permissions and trusted release pipelines.

## 18. Common Operational Scenarios

### Scenario 1: Volume Mount Containing `app.jsa` Is Lost

Startup command:

```bash
java -Xshare:auto -XX:SharedArchiveFile=/opt/app/app.jsa \
     -cp /opt/app/app.jar com.example.Main
```

If the archive disappears, the JVM can fall back and keep running; **startup time may increase**. Inspect CDS logs and readiness; restore the path/mount or regenerate the archive in the pipeline.

### Scenario 2: Upgrading JDK Without Refreshing Archive

Because archives are tied to the JDK build, the old version may be rejected. `auto` reduces outage risk from CDS itself, without guaranteeing **previous performance levels**. Rebuild the archive against the new runtime image and re-verify.

### Scenario 3: Same JDK, Application JAR Changed

The application archive may mismatch the new JAR. Classes may load normally or associated optimizations may be skipped. Build the archive **from the official packaged artifact**, not merely by matching filenames.

### Scenario 4: Testing Archive Usage Explicitly

In an isolated test environment:

```bash
java -Xshare:on -XX:SharedArchiveFile=app.jsa \
     -Xlog:cds=info -cp app.jar com.example.Main
```

This command can **fail when the archive is unusable**. It is helpful for catching issues early; **do not carry this invocation verbatim into production**. Also inspect `class+load` if verifying **specific application classes** loaded from the archive.

### Scenario 5: Disabling CDS to Isolate a Bug

```bash
java -Xshare:off -cp app.jar com.example.Main
```

If an error occurs only with a specific archive, an `off` control run helps narrow scope. However, `off` does not fix application logic bugs and forfeits CDS benefits.

## 19. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`-Xshare:auto` requires `.jsa` to exist." | **No**; uses it when possible, falls back when unusable |
| "Auto means auto-create archive." | **No**; requires a dedicated archive creation option like `-XX:+AutoCreateSharedArchive` where supported |
| "`-Xshare:on` is better than auto for production." | `on` can prevent JVM startup if the archive fails; Oracle recommends **testing only** |
| "`-Xshare:off` stops the JVM from loading classes." | `off` only disables **CDS**; the JVM still loads classes normally |
| "Process starting up proves AppCDS worked." | It may have fallen back or used only base CDS |
| "Seeing `java.lang.Object` from shared objects proves app classes are archived." | That only proves **JDK classes** are shared; inspect application classes specifically |
| "Copying an archive to a new JDK build definitely works." | CDS archives are build-dependent and can mismatch |
| "If the JAR filename stays the same, the archive stays valid." | Metadata/classpath/JAR changes can render the archive unusable |
| "CDS caches Java objects in the heap." | CDS optimizes **class data**, not session or business state |
| "Fallback means every kind of startup error is ignored." | Applies only to CDS usage issues, not missing JARs or code bugs |
| "With CDS enabled, every class comes from the archive." | Eligibility, classpath, runtime metadata, and provider limits apply |
| "Speedup percentage is fixed across all apps." | Depends on runtime, measurement method, class count, and workload |
| "`-Xshare:on` non-zero exit code means `main` failed." | The JVM can fail **before `main`** due to CDS |
| "Seeing a `.jsa` file on disk means the archive is being used." | Must inspect mapping and class-load logs |
| "Auto guarantees zero JVM-related crashes." | No absolute guarantee against native/runtime bugs |
| "Should use historical AppCDS flags no longer current." | Follow docs for the active JDK rather than copying obsolete flags |

## 20. Self-Check Exercises

### Exercise 1: Predict Behavior When Archive Is Missing

```bash
java -Xshare:auto -XX:SharedArchiveFile=absent.jsa -version
java -Xshare:on   -XX:SharedArchiveFile=absent.jsa -version
java -Xshare:off  -XX:SharedArchiveFile=absent.jsa -version
```

**Question:** Which modes can run when the CDS archive definitely does not exist?

**Answer:** `auto` and `off` on current HotSpot. `auto` falls back; `off` does not try CDS. `on` requires a usable archive and can exit the VM with a non-zero exit code.

### Exercise 2: Does "auto" Create the File Automatically?

**Question:** After running `java -Xshare:auto -XX:SharedArchiveFile=new.jsa -version`, can you conclude `new.jsa` was created?

**Answer:** **No.** `-Xshare:auto` only governs using an archive when possible. Creating an archive requires another workflow/option, such as `-XX:ArchiveClassesAtExit` or `-XX:+AutoCreateSharedArchive` on supported JDKs.

### Exercise 3: Healthy Startup, Yet Slower

**Question:** After a JDK upgrade, a service stays healthy but startup time spikes; logs say the old archive wasn't used. Is `-Xshare:auto` broken?

**Answer:** Not necessarily. `auto` executed its fail-safe policy as expected; what was lost is **the performance optimization**. Build an archive compatible with the new JDK, verify classes load from it, and re-measure.

### Exercise 4: Does a Passing Test Prove AppCDS?

**Question:** A JVM with `-Xshare:on` starts successfully and logs show `java.lang.String` from shared objects. Has it been proved that **application classes** are in the archive?

**Answer:** **Not yet.** Check logs for the actual application classes expected to be archived. `-Xshare:on` only enforces that CDS is active; it does not prove AppCDS contains every class.

### Exercise 5: Distinguishing Functional Failures

**Question:** A required JAR goes missing and `main` hits `NoClassDefFoundError`, yet the startup command has `-Xshare:auto`. Will the application fall back and continue normally?

**Answer:** No. CDS fallback does not recreate missing dependencies; fix packaging/classpath.

### Exercise 6: Operational Optimization or Fail Fast?

**Question:** A staging environment wants to detect immediately if an archive cannot be used, while production must remain independent of the archive to meet readiness. What should be chosen?

**Answer:** Staging can use `-Xshare:on` with logging for **diagnostics**. Production should use `-Xshare:auto` or equivalent default, manage archives per build, and monitor startup performance.

## 21. Operational Checklist

1. Identify whether the **default CDS archive** or an **application AppCDS archive** is in use.
2. When service availability comes first, use `-Xshare:auto` (or HotSpot's equivalent default).
3. Avoid `-Xshare:on` in production; reserve it for tests that require the archive.
4. Do not confuse `auto` with `AutoCreateSharedArchive`; to create/recreate an archive, pick the workflow matching your JDK.
5. Build the archive with the **exact runtime build** matching the deployment image.
6. Review classpath, module path, and JARs after every release.
7. Do not assume "file exists equals sharing works"; check `-Xlog:cds=info` and `-Xlog:class+load=info`.
8. When fallback happens, confirm the JVM reached `main`/readiness and the app works, rather than looking solely at logs.
9. Separate CDS errors from missing dependencies, unsupported classfiles, app bugs, and other resource errors.
10. Use `-Xshare:off` as a baseline when investigating performance.
11. Measure multiple times in the same environment; track startup latency and memory instead of guessing improvements.
12. Protect archive access permissions and trusted build provenance; do not rely on `auto` as a security mechanism.
13. Check the version and docs of the **actual JDK**; caching/AOT options continue to evolve.
14. For container deployments, ship aligned image digests and app artifacts; avoid mounting archives from mismatched builds.
15. Define clear policy: whether **a broken archive triggers a performance alert** or **blocks deployment**; do not turn test mode into a production startup policy.

## Conclusion

**`-Xshare:auto` prefers using shared class data when possible and proceeds with normal startup when a CDS/AppCDS archive cannot be used**. This *fail-safe* property decouples core application functionality from a startup optimization mechanism.

By contrast, **`-Xshare:on` requires CDS and can halt the JVM before `main`**; Oracle documentation recommends using it only for testing, not production. **`-Xshare:off` disables trying CDS** and serves well as a control baseline.

Do not assume `auto` creates archives automatically, fixes missing dependencies, or proves the application actually loads classes from AppCDS. Inspect `cds`/`class+load` logs, keep archives compatible with the JDK and artifacts, measure startup latency, and continue testing on the real deployed runtime/image. This behavior and operational practice **remains applicable in modern Java/HotSpot**, independent of legacy obsolete AppCDS flags.

## Official and Active References

- [Oracle Java SE 27 — `java` launcher, `-Xshare:auto/on/off` and Application Class Data Sharing](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): describes `auto` using shared data when possible, `on` requiring it and not recommended for production, `off` disabling CDS; archive, dynamic dump, and config guidance.
- [Oracle Java SE 25 — Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html): default CDS since JDK 12 in Oracle JDK, AppCDS, startup, and controlling the three modes.
- [Dev.java — CDS and AppCDS in HotSpot](https://dev.java/learn/jvm/cps-appcds/): explains fail-safe `auto` and how to observe/debug when an archive is missing or invalid.
- [OpenJDK JEP 310 — Application Class-Data Sharing](https://openjdk.org/jeps/310): milestone where AppCDS was added in Java 10.
- [Oracle Java SE 25 — Creating Dynamic CDS Archive with `-XX:+AutoCreateSharedArchive`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): auto-creating/refreshing dynamic archives and JDK build constraints.
- [Oracle Java SE 27 — JVM Unified Logging, `-Xlog`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): diagnostics with `-Xlog:cds=info` and `-Xlog:class+load=info`.
