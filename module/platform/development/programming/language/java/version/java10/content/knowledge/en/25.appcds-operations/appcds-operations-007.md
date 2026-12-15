# `-Xshare:on` Mode for Enforcing CDS/AppCDS Archive Usage Checks

**Topic:** AppCDS Operations — Java 10 and Modern JDKs.

**`-Xshare:on` is a strict (*fail-fast*) verification mode for Class Data Sharing (CDS).** When this flag is used, the HotSpot JVM is required to **successfully use shared class data**; if a required CDS archive cannot be used, the JVM reports an error and **exits immediately during initialization**, instead of silently running as if no archive were present. This is a useful mechanism for **testing the creation and usage workflow of CDS/AppCDS archives**, but **should not be used by default in production**.

Important distinction: **`-Xshare:on` does not create an archive by itself, nor does it guarantee individual application classes are archived**. It requires CDS to be active per configuration. To prove **AppCDS** actually loads an application class like `ArchiveCheck` from the archive, you must supply an appropriate `-XX:SharedArchiveFile=app.jsa` and **inspect class loading logs for that exact application class**.

AppCDS (*Application Class-Data Sharing*) was introduced in **Java 10 (JEP 310)** to extend class data sharing to classes supplied by applications and libraries. The CDS concept and `-Xshare:on` mode remain in current JDKs. In this lesson, application code is tested with `javac --release 10`; however, the **dynamic archive** workflow with `-XX:ArchiveClassesAtExit` was introduced in **JDK 13**, so a JDK 13+ runtime is required to follow the full experiment. The experiment ran successfully on **OpenJDK 24.0.2**.

## 1. Three CDS Modes You Need to Know

The `java` launcher provides the `-Xshare:mode` option group:

| Mode | Behavior | If Archive Is Unusable | Intended Scope |
| --- | --- | --- | --- |
| `-Xshare:auto` | Attempts to use shared class data if possible; default in most modern JDKs | Can **skip the archive and continue starting the application** | **Suitable for normal operation** when fallback is desired |
| **`-Xshare:on`** | **Requires CDS to be active** | **Prints an error and exits JVM initialization** | **Testing/diagnostics**, not a production default |
| `-Xshare:off` | Does not use class data sharing | Uses normal class loading path without an archive | **Baseline/control** and investigating CDS issues |

Beyond these three modes, `-Xshare:dump` is for **creating a static CDS archive**, not a way to say "strictly enable CDS" when running an application. Distinguish `dump` from `on`.

### When Is Strict Mode Useful?

A CI pipeline builds `app.jsa` from the right JAR, then launches:

~~~bash
java -Xshare:on -XX:SharedArchiveFile=app.jsa -cp app.jar ArchiveCheck
~~~

If the JVM cannot use the archive, returning a non-zero exit code **catches deployment mistakes immediately at the test stage**, without relying on uncertain startup timing comparisons.

However, if you only run:

~~~bash
java -Xshare:on -cp app.jar ArchiveCheck
~~~

and the JDK has a valid default CDS archive, the JVM may run successfully **even while `ArchiveCheck` is still read from `app.jar`**. This is why **an exit code of 0 with `-Xshare:on` must not be treated as complete proof that application classes are being shared by AppCDS**.

## 2. What Data Is in the "Archive"?

In Java CDS, an **archive** is a file containing class data pre-prepared by the JVM, usually with a `.jsa` extension. The JVM can memory-map portions of that data from the file instead of repeating full class metadata preparation on every run.

~~~text
APPLICATION WITHOUT ARCHIVE
  app.jar -> read class -> JVM processes metadata -> main()

APPLICATION WITH APPCDS
  app.jar + app.jsa
          |
          | JVM checks archive compatibility
          v
       Load class data from shared archive when eligible
          |
          +-> Classes not in archive still load normally
          v
         main()

WITH -Xshare:on AND MISSING/INVALID ARCHIVE
  JVM initialization -> cannot use shared archive -> error + exit
  main() is NOT executed in initialization failure test cases
~~~

Key points:

- **CDS** enables sharing structural class data where eligible, often reducing part of startup time and potentially lowering memory footprint across multiple JVMs on the same host.
- **AppCDS** extends class data scope to **application/library classes**; it does not turn objects on the Java heap into shared state across processes.
- **`-Xshare:on`** enforces **CDS usability**, not archive creation, benchmarking, or ensuring every class is already inside the archive.
- `app.jsa` is tied to the **JDK build** and classpath/JAR/module path conditions; there is no guarantee an archive runs across arbitrary JDKs, operating systems, or application versions.

### Default CDS Archive Is Not a Custom AppCDS Archive

Many modern JDKs ship with a **default CDS archive** of platform classes bundled with the JDK. In that setup:

- Running `java -Xshare:on -cp app.jar ArchiveCheck` can succeed because the **JDK's default archive** is usable.
- That success **does not imply `ArchiveCheck` and its inner classes are in the archive**.
- To test AppCDS, build or supply an **application archive** and inspect `source` in `-Xlog:class+load=info` for the classes of interest.

**Remember:** "**requiring CDS**" and "**proving application classes use AppCDS**" are two different claims. Both can be useful in QA, but each requires its own test.

## 3. Java 10 Program Used for Verification

Create **`ArchiveCheck.java`**:

~~~java
public class ArchiveCheck {
    static final class Service {
        String greet() {
            return "Hello, AppCDS";
        }
    }

    public static void main(String[] args) {
        System.out.println("app-started=true");
        System.out.println("message=" + new Service().greet());
    }
}
~~~

The program is intentionally simple:

- `ArchiveCheck` is an **application class**, not a core JDK class.
- `ArchiveCheck.Service` is an application-defined nested class loaded on first use.
- `app-started=true` is a **sentinel proving `main()` ran**. If the JVM exits during initialization under strict CDS mode, this sentinel **must not appear**.
- `message=Hello, AppCDS` confirms application logic behaves identically with and without CDS.

### Compiling at Java 10 Source/API Level

In the directory containing `ArchiveCheck.java`, run:

~~~bash
javac --release 10 ArchiveCheck.java
jar --create --file app.jar ArchiveCheck.class ArchiveCheck$Service.class
~~~

**Shell note:** in Unix shells, `$` can trigger variable expansion; when running `jar` manually in bash, quote the class name containing `$` with single quotes: `'ArchiveCheck$Service.class'`. In PowerShell, single-quoting this name is also clearer. If shells handle `$` differently, package the entire build directory without altering filenames.

A **safer cross-platform approach** is compiling into a `classes` directory and packaging the whole directory:

~~~bash
mkdir classes
javac --release 10 -d classes ArchiveCheck.java
jar --create --file app.jar -C classes .
~~~

**This is the recommended command set for the exercise.** In Windows PowerShell, `mkdir` creates the directory; if `classes` already exists, no need to recreate it. Same on Unix.

`--release 10` only targets Java 10 **syntax, bytecode, and public APIs** during compilation. It **does not turn JDK 10 into JDK 13** or make `ArchiveClassesAtExit` exist on a Java 10 runtime. The dynamic AppCDS section below must run on a **JDK runtime that supports that flag**.

### Baseline Run Without Sharing

~~~bash
java -Xshare:off -cp app.jar ArchiveCheck
~~~

**Stdout:**

~~~text
app-started=true
message=Hello, AppCDS
~~~

These stdout lines **remain unchanged** when using a valid archive. AppCDS reduces class preparation work without altering `main()`'s logical output.

## 4. Creating an Application Archive with Dynamic AppCDS (JDK 13+)

An easy way to test `-Xshare:on` is creating a **dynamic archive** from a run of the application itself.

### Step 1 — Training Run

~~~bash
java -XX:ArchiveClassesAtExit=app.jsa -cp app.jar ArchiveCheck
~~~

The application prints:

~~~text
app-started=true
message=Hello, AppCDS
~~~

After the JVM exits normally and archive creation succeeds, **`app.jsa`** appears. It generally holds data for eligible classes loaded during the trial run. **Do not assume every class in the JAR is included in the archive**; that is why a training workload should exercise important code paths.

**Key preconditions:** compatible JDK build, matching JAR and classpath rules, application exiting in a way that permits dumping, writable output path, and no options disabling CDS.

### Step 2 — Run with the Archive and Strict Mode

~~~bash
java -Xshare:on -XX:SharedArchiveFile=app.jsa -cp app.jar ArchiveCheck
~~~

If the archive is usable, the **exit code is 0** and stdout remains:

~~~text
app-started=true
message=Hello, AppCDS
~~~

In the JDK 24.0.2 test environment, this training/replay pair succeeded. However, to know **application classes were genuinely shared**, inspect class sources in the logs.

### Step 3 — Confirm Application Classes Loaded from the Archive

~~~bash
java -Xshare:on -Xlog:class+load=info:file=cds-loaded.log:tags,level -XX:SharedArchiveFile=app.jsa -cp app.jar ArchiveCheck
~~~

Open `cds-loaded.log` and find lines containing `ArchiveCheck`. Results observed in the JDK 24.0.2 experiment:

~~~text
[info][class,load] ArchiveCheck source: shared objects file (top)
[info][class,load] ArchiveCheck$Service source: shared objects file (top)
~~~

`source: shared objects file (top)` indicates **application classes loaded from the dynamic archive layer**. The exact display or `(top)` suffix can vary by archive type and JVM version; look for the class source meaning rather than requiring every JDK to emit identical verbatim log strings.

**Seeing only `java.lang.String` or core classes shared is not enough to confirm AppCDS holds application classes.** This test specifically checks for **`ArchiveCheck` and `ArchiveCheck$Service`**.

## 5. Deliberate Failure Test: Non-Existent Archive

The defining trait of `-Xshare:on` is **no fallback**.

Assume the working directory **does not** contain `not-created.jsa`. Run:

~~~bash
java -Xshare:on -XX:SharedArchiveFile=not-created.jsa -cp app.jar ArchiveCheck
~~~

**Exact behavioral expectations:**

1. The JVM cannot use the requested archive.
2. JVM startup fails with a **non-zero exit code**.
3. The body of `main()` **does not run**: application stdout does not contain `app-started=true`.
4. The JVM prints an initialization or archive error message. **Do not hardcode exact wording**, which varies by JDK and platform.

**Example message observed on OpenJDK 24.0.2:**

~~~text
Error occurred during initialization of VM
Unable to use shared archive: invalid archive
Class data sharing is inconsistent with other specified options.
~~~

The experiment observed exit code **1** on the tested JDK, though unit/integration tests should assert **`exitCode != 0`** rather than assuming every JDK and error returns exactly 1.

### Why Is the "Missing Archive" Test Good for CI?

- **Deterministic:** independent of startup timing jitter or warm cache state.
- **Automatable:** non-zero exit code and absence of the `main()` sentinel.
- **Proves `-Xshare:on` semantics:** same JAR and JDK, with the missing required archive as the sole variable.
- **Not sufficient for AppCDS class coverage:** a valid archive can still be accepted by the JVM even if it lacks every application class. Positive tests must also verify `class+load`.

**Do not create or overwrite files in paths you lack permission to test.** Run negative cases only in temporary directories with dedicated archive names and proper cleanup. In production, **do not use `-Xshare:on` as a standing health check**, since a missing cache can prevent the service from starting.

## 6. Direct Comparison with `-Xshare:auto` When the Archive Is Missing

Using the same JAR and the same missing archive file, change `on` to `auto`:

~~~bash
java -Xshare:auto -XX:SharedArchiveFile=not-created.jsa -cp app.jar ArchiveCheck
~~~

**Tested on JDK 24.0.2**, the application **still runs**, exits with code 0, and prints:

~~~text
app-started=true
message=Hello, AppCDS
~~~

Interpretation: `auto` mode **allows the JVM to proceed without the custom archive when it is unavailable**. This fallback behavior is useful in production, though it **does not mean the JVM used AppCDS**. With another default CDS archive, the JVM might share platform classes or not; stdout alone cannot tell.

Do not pair `-Xshare:auto` with the assumption it **auto-creates the missing file**. `auto` only controls **attempting to use sharing**. To automatically create a dynamic archive when missing, modern JDKs provide a separate flag:

~~~bash
java -XX:+AutoCreateSharedArchive -XX:SharedArchiveFile=app-auto.jsa -cp app.jar ArchiveCheck
~~~

`-XX:+AutoCreateSharedArchive` arrived in **JDK 19**. It runs an archive-creation-on-exit workflow when needed, distinct from `-Xshare:auto`; **do not use a JDK 19 flag on Java 10**. Details on stale/incompatible archives and regeneration rules depend on the JDK, so check documentation for your active runtime.

### Using `-Xshare:off` as Control

~~~bash
java -Xshare:off -XX:SharedArchiveFile=app.jsa -cp app.jar ArchiveCheck
~~~

In the JDK 24.0.2 experiment, even though `app.jsa` **existed and was valid**, `-Xshare:off` ran the application **without using shared class data**. With class load logging enabled, `ArchiveCheck` and `Service` loaded from `app.jar`, not `shared objects file`.

However, `-Xshare:off` is strictly a **control/diagnostic mode**, not a performance recommendation for normal application runs.

## 7. Test Matrix Suitable for QA

| Case | CDS Flag | Specified Archive | Expected Result | What the Case Proves |
| --- | --- | --- | --- | --- |
| 1 | `-Xshare:off` | None required | Exit 0, `main` runs | Baseline without CDS |
| 2 | Training `-XX:ArchiveClassesAtExit=app.jsa` | Built from app workload | Exit 0, archive file appears | Archive creation workflow works |
| 3 | `-Xshare:on` | Valid `app.jsa` | Exit 0, `main` runs | Mandatory CDS is usable |
| 4 | `-Xshare:on` + `-Xlog:class+load=info` | Valid `app.jsa` | `ArchiveCheck` appears with shared archive source | AppCDS genuinely contains application class |
| 5 | `-Xshare:on` | Missing `not-created.jsa` | Non-zero exit, `main` does not run | **Strict mode does not fall back** |
| 6 | `-Xshare:auto` | Missing `not-created.jsa` | Exit 0, `main` runs in test environment | Fallback when cache is unavailable |
| 7 | `-Xshare:off` | Valid `app.jsa` | Exit 0; app class loads from JAR | `off` flag disables sharing |
| 8 | `-Xshare:on` | No app archive specified | May exit 0 via default CDS, but app class loads from JAR | **CDS succeeding does not imply AppCDS succeeded** |

**Read the matrix carefully:** row 8 relies on an environment having a valid **default CDS archive**, common in many modern JDKs; do not assume every distribution/VM has one. On JDK 24.0.2 in the experiment, row 8 exited 0 while `ArchiveCheck` loaded from the JAR.

Strong QA usually requires **both negative test #5** and **positive test #4**: one ensures **no silent fallback when required**, and the other ensures **the right application classes entered the archive**.

## 8. Java 10 Program for Automated Mode Testing

To make `-Xshare:on` behavior repeatable in automated tests instead of checking manually by eye, use `ProcessBuilder` from the Java standard library. The program below spawns child JVM processes, captures exit codes, and inspects logs. It does **not** alter global configuration of the parent test JVM.

### Preparation

- Place `ArchiveCheck.java` from section 3 in the same directory as `CdsModeHarness.java`.
- Compile both using a JDK supporting `--release 10`.
- Build `app.jar` containing `ArchiveCheck` and its nested class `Service`.
- Run `CdsModeHarness` in the directory containing `app.jar`, ensuring `not-created.jsa` does not exist.
- The test runtime must be **JDK 13+** because of the dynamic archive workflow and `-Xlog` support; tested on JDK 24.0.2.

### File `CdsModeHarness.java`

~~~java
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public class CdsModeHarness {
    static final class Result {
        final int exitCode;
        final String output;

        Result(int exitCode, String output) {
            this.exitCode = exitCode;
            this.output = output;
        }

        boolean mainRan() {
            return output.contains("app-started=true");
        }

        boolean applicationClassShared() {
            return output.contains(
                    "ArchiveCheck source: shared objects file");
        }
    }

    static Result run(String... args) throws Exception {
        String executable = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT).contains("win")
                ? "java.exe" : "java";

        List<String> command = new ArrayList<>();
        command.add(Paths.get(
                System.getProperty("java.home"),
                "bin", executable).toString());
        command.addAll(Arrays.asList(args));

        Process process = new ProcessBuilder(command)
                .redirectErrorStream(true)
                .start();

        ByteArrayOutputStream captured = new ByteArrayOutputStream();
        try (InputStream input = process.getInputStream()) {
            byte[] buffer = new byte[4096];
            int amount;
            while ((amount = input.read(buffer)) != -1) {
                captured.write(buffer, 0, amount);
            }
        }

        int exitCode = process.waitFor();
        return new Result(exitCode, new String(
                captured.toByteArray(), StandardCharsets.UTF_8));
    }

    public static void main(String[] args) throws Exception {
        Result baseline = run(
                "-Xshare:off",
                "-cp", "app.jar", "ArchiveCheck");

        Result train = run(
                "-XX:ArchiveClassesAtExit=app.jsa",
                "-cp", "app.jar", "ArchiveCheck");

        Result strict = run(
                "-Xshare:on",
                "-Xlog:class+load=info",
                "-XX:SharedArchiveFile=app.jsa",
                "-cp", "app.jar", "ArchiveCheck");

        Result missingStrict = run(
                "-Xshare:on",
                "-XX:SharedArchiveFile=not-created.jsa",
                "-cp", "app.jar", "ArchiveCheck");

        Result missingAuto = run(
                "-Xshare:auto",
                "-XX:SharedArchiveFile=not-created.jsa",
                "-cp", "app.jar", "ArchiveCheck");

        Result existingOff = run(
                "-Xshare:off",
                "-Xlog:class+load=info",
                "-XX:SharedArchiveFile=app.jsa",
                "-cp", "app.jar", "ArchiveCheck");

        Result defaultOn = run(
                "-Xshare:on",
                "-Xlog:class+load=info",
                "-cp", "app.jar", "ArchiveCheck");

        System.out.println("baseline-ok=" +
                (baseline.exitCode == 0 && baseline.mainRan()));

        System.out.println("archive-created=" +
                (train.exitCode == 0
                        && Files.isRegularFile(Paths.get("app.jsa"))));

        System.out.println("strict-valid-ok=" +
                (strict.exitCode == 0 && strict.mainRan()));

        System.out.println("strict-app-class-shared=" +
                strict.applicationClassShared());

        System.out.println("strict-missing-fails=" +
                (missingStrict.exitCode != 0));

        System.out.println("strict-missing-main-not-run=" +
                !missingStrict.mainRan());

        System.out.println("auto-missing-fallback=" +
                (missingAuto.exitCode == 0 && missingAuto.mainRan()));

        System.out.println("off-valid-archive-ignored=" +
                (existingOff.exitCode == 0
                        && existingOff.mainRan()
                        && !existingOff.applicationClassShared()));

        System.out.println("default-on-not-appcds-proof=" +
                (defaultOn.exitCode == 0
                        && defaultOn.mainRan()
                        && !defaultOn.applicationClassShared()));
    }
}
~~~

Compile/run commands:

~~~bash
mkdir classes
javac --release 10 -d classes ArchiveCheck.java CdsModeHarness.java
jar --create --file app.jar -C classes .
java -cp classes CdsModeHarness
~~~

If `classes` already exists from earlier, simply reuse it. In this demo, both `ArchiveCheck` and `CdsModeHarness` live in `classes`; packaging both into the JAR **does not affect the test logic**, though you could package only `ArchiveCheck.class` and `ArchiveCheck$Service.class`. When packaging everything into the JAR as above, JVM training only archives classes actually loaded by the app, meaning not every class in the JAR is automatically archived.

**Verified stdout on OpenJDK 24.0.2:**

~~~text
baseline-ok=true
archive-created=true
strict-valid-ok=true
strict-app-class-shared=true
strict-missing-fails=true
strict-missing-main-not-run=true
auto-missing-fallback=true
off-valid-archive-ignored=true
default-on-not-appcds-proof=true
~~~

### Reading Each Assertion

- `baseline-ok=true`: application runs normally when CDS is disabled.
- `archive-created=true`: training run succeeded and created `app.jsa`.
- `strict-valid-ok=true`: `-Xshare:on` with a valid archive runs cleanly.
- `strict-app-class-shared=true`: unified logging observed `ArchiveCheck` with source `shared objects file`.
- `strict-missing-fails=true`: missing archive causes strict JVM to return a non-zero exit code.
- `strict-missing-main-not-run=true`: `main()` sentinel never appears on failed initialization.
- `auto-missing-fallback=true`: `-Xshare:auto` allows the application to run in tests even without the custom archive.
- `off-valid-archive-ignored=true`: archive file exists, yet `-Xshare:off` ignores it.
- `default-on-not-appcds-proof=true`: `-Xshare:on` using only default CDS can still run without `ArchiveCheck` coming from an application archive.

**Portability limitation:** the final assertion is designed to demonstrate **JDK 24.0.2 with a normal default CDS archive and a test JAR not pre-included in the default archive**. It is **not an invariant that every JDK must print `true`**. Assertions inspecting log sources also depend on how the JVM formats unified logging. If writing multi-vendor test suites, add implementation detection and matching log tokens.

For large applications, `-Xlog:class+load=info` can generate huge log output. This harness captures logs in memory because it is a **tiny demo**; real tests should write to files, filter logs, or use dedicated tooling rather than buffering unbounded stdout/stderr in `ByteArrayOutputStream`.

## 9. Difference Between JVM Success and Application Archive Coverage

A usable archive need not contain **every class in the JAR**. Classes not executed in the training workload or ineligible for sharing can load normally from the JAR while the JVM still uses CDS for other classes.

Thus, tests can be separated into levels:

| Check Level | Measurement | Valid Claim |
| --- | --- | --- |
| A — CDS available | `-Xshare:on` exits cleanly with a compatible archive | A valid CDS archive can be used |
| B — Correct application archive | `-XX:SharedArchiveFile=app.jsa`, no archive usage errors | Requested archive was not rejected by configuration |
| C — Key application classes shared | `-Xlog:class+load` shows `ArchiveCheck` and `Service` with `source: shared objects file` | **Checked classes** genuinely loaded from the archive |
| D — App functionally correct | Exit 0, expected stdout/functional tests | Program results remain intact with CDS |
| E — Measurable performance gain | Repeated benchmarks against equivalent baseline | Measured performance impact on specific workload |

**Do not jump from A or B straight to E**: strict mode is neither a performance benchmark nor a guarantee all classes are shared. Even a very large archive does not prove the application is faster.

### Testing with an Unchanged JAR

For valid comparisons, keep fixed:

- **JDK distribution/build**: use the exact same runtime build for training and replay.
- **Classpath/JAR contents**: do not update `app.jar` after generating `app.jsa` without rebuilding the archive.
- **Key module and JVM flags**: choices that can affect cache compatibility.
- **Startup workload**: do not compare differing database calls and attribute the delta to CDS.
- **OS/architecture and container image**: an archive from one environment is not guaranteed portable to another.
- **Logging mode**: enable logs to verify; disable high-volume logging during actual latency benchmarks.

## 10. Situations Where `-Xshare:on` Helps Catch Bugs

### Missing or Misconfigured Archive Path

Causes include pipelines forgetting to package `.jsa`, relative paths shifting with working directories, differing container volumes, or typos. `-Xshare:on` surfaces the error immediately when the JVM cannot use the archive.

### Archive from a Different JDK Build

A CDS archive is bound to a specific JDK build. Changing the JDK without regenerating the archive can make it incompatible. `-Xshare:on` is designed to **error and exit** when CDS cannot be used, instead of quietly taking a non-shared path.

### JAR/Classpath/Module Configuration Changes

Training and runtime commands can diverge due to JAR updates, classpath tweaks, modular JARs, or module options. Some changes remain supported (e.g., classpath prefix rules in docs), while others cause archive rejection or partial disabling. **Do not claim every classpath change breaks things**, nor skip compatibility verification.

### JVM Options That Disable CDS

Certain VM options or runtime situations disable CDS. For example, JDK 25 docs note module options like `--patch-module`, `--upgrade-module-path`, and `--limit-modules` can disable CDS. Under `-Xshare:on`, inability to use CDS can **cause initialization failure**. Compare JVM options between archive creation and runtime.

### Application Classes Missing from the Archive

This is a **different** case: `-Xshare:on` can still succeed because the archive itself is valid and platform classes are used. If key application classes are not archived, **inspect class-loading logs** and adjust your training workload rather than relying on strict mode exiting 0.

## 11. Why Is `-Xshare:on` Unsuitable as a Production Default?

Oracle describes `-Xshare:on` as an option **for testing only**. If an archive goes missing, the JDK changes, or an incompatible VM parameter is introduced, the JVM can **exit unexpectedly during startup**. This turns **an optional performance optimization** into a **failure mode capable of blocking service startup**.

In normal operations:

~~~bash
java -Xshare:auto -XX:SharedArchiveFile=app.jsa -cp app.jar ArchiveCheck
~~~

or the equivalent JDK default allows **best-effort sharing**. On many JDKs, `-Xshare:auto` is already the default so omitting the flag works too; include it explicitly when documenting deployment config clearly.

**Recommended workflow:**

1. **Generate the archive in CI/CD** with the exact target artifact and JDK.
2. **Verify in a test environment** using `-Xshare:on` with the compatible archive.
3. **Confirm application classes** use the archive via `-Xlog:class+load`.
4. **Run functional tests** to ensure application semantics are unchanged.
5. **Package the archive immutably**, shipping it alongside the exact matching JAR/JDK build.
6. **In production, prefer `auto`/default** when system availability requires starting even if the archive is unavailable.
7. **Monitor startup and logs** to detect optimization loss from archive fallback.
8. **Regenerate/retest the archive** after upgrading the JDK, changing dependency JARs, or altering module config.
9. **Do not use `-Xshare:on` as a mandatory production requirement** unless backed by an explicit risk-evaluated operational decision consistent with vendor guidance.

**Key balance:** `auto` can hide disabled CDS without monitoring. The answer is not forcing every production JVM into fail-fast mode, but **strict checking in CI alongside measurement and monitoring in production**.

## 12. Commands Confused in Older Documentation

AppCDS appeared in Java 10; some older docs/scripts mention flags modern JDKs no longer use the same way. Because we focus on **currently applicable knowledge**, exercises here **do not use** commercial unlock or legacy AppCDS flags such as `-XX:+UnlockCommercialFeatures` or `-XX:+UseAppCDS`.

Instead, know the flags still useful today:

| Flag | Proper Role |
| --- | --- |
| **`-Xshare:on`** | **Requires CDS to work; fails fast otherwise** |
| `-Xshare:auto` | Attempts CDS, allows fallback if unusable |
| `-Xshare:off` | Disables CDS for baseline/diagnostics |
| `-XX:SharedArchiveFile=app.jsa` | Selects shared archive file to use at runtime |
| `-XX:ArchiveClassesAtExit=app.jsa` | Creates dynamic archive on JVM exit, since JDK 13 |
| `-XX:+AutoCreateSharedArchive` | Auto-creates/reuses archive per workflow since JDK 19 |
| `-Xshare:dump` | Creates a static CDS archive in the appropriate workflow |
| `-Xlog:class+load=info` | Logs class loading sources to confirm app class sharing |

**Do not assume every flag in this table exists in a Java 10 runtime.** `-Xshare:on` and core AppCDS mechanisms from Java 10 remain relevant; dynamic/auto-create options were added in **later JDKs**.

### AOT Cache Is Not Equivalent to `-Xshare:on`

Newer JDKs include an **AOT cache** offering broader optimizations than traditional CDS. For instance, JDK 24 introduced AOT cache mechanics (JEP 483), and JDK 25 added command-line ergonomics and new optimizations. That is a **complementary optimization track**; do not use `-Xshare:on` as a substitute check for AOT cache options. When adopting a newer AOT workflow, read documentation for your exact JDK version on `-XX:AOTCache`/`-XX:AOTCacheOutput` and their respective verification flags.

Put differently, **this lesson covers strict verification of CDS/AppCDS archive usage**. It does not promise that this mode forces all other AOT artifacts to appear and activate.

## 13. Common Troubleshooting Cases

| Symptom | Proper Interpretation | Resolution |
| --- | --- | --- |
| `-Xshare:on` with `missing.jsa` exits with error | Requested archive unusable, **`main` never ran** | Check file/path/permissions/JDK; regenerate or point to right file |
| `-Xshare:auto` with `missing.jsa` still runs | Fallback worked; **does not prove AppCDS was used** | Inspect CDS/class-load logs and check archive |
| `-Xshare:on` without `app.jsa` still succeeds | Likely using default CDS archive | To test AppCDS, specify custom archive and inspect app classes |
| JVM runs with `app.jsa` but `ArchiveCheck` loads from JAR | Archive lacks or cannot use that entry class | Inspect training workload, archive provenance, logs, and compatibility |
| `app.jsa` exists but startup does not speed up | File existence guarantees no measurable benefit | Measure multi-run workload; separate default CDS vs. AppCDS |
| Training fails to create `app.jsa` | Unsupported flag/improper JVM exit/unwritable path | Check JDK version, stderr/exit code, write permissions |
| Strict mode fails after JDK or JAR update | Archive likely incompatible | Regenerate with matching JDK build and new artifact |
| All tests pass, yet production lacks archive | Pipeline/artifact path differs between environments | Check deployment, monitoring; do not force strict in production |
| `-Xshare:off` still runs but slower | Baseline deliberately disables sharing | Use `off` only for control/debug, not as a bug indicator |
| Log has lots of `java.*` lines from archive | Platform classes shared, yet AppCDS unproved | Filter for application-authored classes |
| Log prints `source: file:.../app.jar` for app class | Class read from JAR in that run | Inspect archive generation/loading |
| App killed before normal JVM exit | Dynamic archive may not have been written | Ensure training run exits cleanly |
| CI asserts exact verbatim JVM error string | Fragile across JDKs/vendors/platforms | Assert `exitCode != 0` and `main` not run; capture diagnostics |

### Categorize Failures Instead of Lumping Everything Together

Never write a naive test saying "**if the app runs, the archive is good**." At minimum, separate:

- **Fail-fast startup failure:** non-zero exit when CDS is strictly required.
- **Startup succeeded without AppCDS:** exit 0, yet app classes did not load from archive.
- **Startup succeeded with shared classes:** exit 0 and matching source in logs.
- **Application functionally correct:** business checks unchanged.
- **Measurable performance benefit:** controlled startup/footprint benchmark.

Report these outcomes separately in QA or deployment dashboards rather than collapsing them into a vague `CDS=true/false` flag.

## 14. Do Not Use Strict Mode as a Performance Benchmark

`-Xshare:on` is useful for **catching invalid archive configurations**, not for measuring how much time is saved.

A meaningful benchmark should compare:

~~~bash
# Control 1: CDS disabled
java -Xshare:off -cp app.jar ArchiveCheck

# Control 2: JDK default configuration (may use default CDS)
java -cp app.jar ArchiveCheck

# AppCDS: specify generated archive
java -XX:SharedArchiveFile=app.jsa -cp app.jar ArchiveCheck
~~~

**These commands illustrate comparison scenarios**, not an automated latency script. To measure:

1. Use identical JDK, CPU, memory, filesystem, JAR, and workload.
2. Launch enough times, recording time to application ready, separating cold/warm OS page cache where relevant.
3. Measure memory appropriately if sharing metadata across multiple JVMs, rather than blindly summing RSS.
4. Disable verbose unified logging during final benchmark runs because logging adds overhead.
5. Account for statistical variance instead of declaring victory from one fast startup.
6. Keep `-Xshare:on` tests **in the archive validation step**, without confusing them with a performance optimization condition.

AppCDS **does not replace business data caching** and does not make all Java heap objects across processes share one memory region. Its essence is optimizing how the JVM prepares and accesses **class data**.

## 15. Self-Check Questions

1. How does `-Xshare:on` differ from `-Xshare:auto`?
2. If a required archive is missing, does `-Xshare:on` run `main()` and warn, or fail earlier?
3. Why is `-Xshare:on` succeeding **not enough** to prove application classes are inside the AppCDS archive?
4. What does `-XX:SharedArchiveFile=app.jsa` do? Does it create `app.jsa` automatically?
5. Which JDK introduced `-XX:ArchiveClassesAtExit=app.jsa`? Can it be used as-is on Java 10?
6. Which command lets you observe `ArchiveCheck` showing `source: shared objects file`?
7. Does `-Xshare:off` still load application classes normally when `app.jsa` exists?
8. Why shouldn't you hardcode every word of the `-Xshare:on` error message for a missing archive?
9. Is `-Xshare:auto` equivalent to `-XX:+AutoCreateSharedArchive`?
10. Why might an archive built with an older JDK/JAR need regeneration?
11. When a JVM has a default CDS archive, can `-Xshare:on` without a custom archive still succeed?
12. Beyond exit code, what else must be checked to prove **AppCDS** for application classes?
13. Does AppCDS share mutable static fields between two JVMs?
14. Should `-Xshare:on` be enabled by default on every production pod?
15. If a compatible archive does not speed up startup, does that mean `-Xshare:on` violated its contract?
16. What is the difference between testing CDS strict mode and modern JDK AOT cache?

**Answers:**

1. `on` **requires CDS to work**, failing fast on error; `auto` **tries to use it if possible**, allowing fallback.
2. The JVM fails during startup when the archive cannot be used, without running `main()` in the tested error case.
3. Because a valid archive may contain platform classes without containing the target application classes.
4. Specifies the archive for the JVM to use; **does not create the archive**. Creation uses separate workflows/flags.
5. JDK 13; **not available on Java 10**.
6. `-Xlog:class+load=info`, filtering for the target application classes.
7. Yes; classes load via the normal path from the JAR without CDS.
8. Messages vary by version/vendor/OS; use exit code and a `main` sentinel as more stable assertions.
9. No; one controls attempting CDS usage, while the other is automatic archive creation introduced in JDK 19.
10. Because archives are tied to the JVM build, JAR/classpath, and matching configuration.
11. Yes, and that case **does not prove** AppCDS class coverage.
12. Class source logs showing `shared objects file` for specific application classes, plus functional tests.
13. No; runtime/heap state remains isolated per JVM.
14. No; Oracle states strict mode is for testing only and can prevent services from starting when caches have issues.
15. No; strict mode verifies CDS usage requirements, while performance must be measured separately.
16. Strict mode checks ability to use shared class data; the newer AOT cache has its own scope and controls per JDK.

## 16. QA Checklist Before Completing the Exercise

- [ ] Used a **JDK runtime supporting dynamic AppCDS (JDK 13+)** for `ArchiveClassesAtExit`; source can be compiled with `--release 10`.
- [ ] Application classes are packaged into a JAR; commands consistently use `-cp app.jar ArchiveCheck`.
- [ ] Training command exits with code 0 and creates `app.jsa`.
- [ ] Run using the archive includes `-XX:SharedArchiveFile=app.jsa` and `-Xshare:on`, starting successfully.
- [ ] Unified logging shows `ArchiveCheck` actually has `source: shared objects file`.
- [ ] Negative case uses an archive file **guaranteed not to exist**.
- [ ] Negative case with `-Xshare:on` yields a **non-zero exit code** and **no `app-started=true`**.
- [ ] Same missing file with `-Xshare:auto` allows the application to run in the supported environment.
- [ ] `-Xshare:off` with a valid archive still runs the app without loading classes from the shared archive.
- [ ] Distinguished **usable default CDS** from **AppCDS class coverage**.
- [ ] Did not use `-Xshare:on` as a production default.
- [ ] Did not use obsolete commercial/legacy AppCDS flags.
- [ ] Did not measure performance from a single run with heavy logging enabled.
- [ ] Established a process to check/rebuild the archive after JDK, JAR, or classpath/module changes.
- [ ] Restricted write permissions on the archive to prevent tampering outside controlled pipelines.
- [ ] If using the newer AOT cache, maintain separate tests and documentation matching the exact JDK version.

## 17. Official Applicable References

- **Oracle JDK 25 — Class Data Sharing, `-Xshare:off`, `on`, `auto` modes and warning to use `on` for testing only:** https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html
- **Oracle JDK 25 — `java` launcher, CDS/AppCDS, `-XX:SharedArchiveFile`, static/dynamic/auto archives, classpath/module restrictions:** https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- **OpenJDK JDK `java` command source — `-Xshare:on` and current CDS mode versions:** https://github.com/openjdk/jdk/blob/master/src/java.base/share/man/java.md
- **OpenJDK — JEP 310, Application Class-Data Sharing (Java 10):** https://openjdk.org/jeps/310
- **OpenJDK — JEP 350, Dynamic CDS Archives (JDK 13):** https://openjdk.org/jeps/350
- **Dev.java — CDS and AppCDS in HotSpot, operational examples and source logs:** https://dev.java/learn/jvm/cps-appcds/
- **OpenJDK — JEP 483, Ahead-of-Time Class Loading & Linking (JDK 24), to distinguish AOT cache from AppCDS:** https://openjdk.org/jeps/483

**Conclusion:** `-Xshare:on` is the mode that **requires CDS to work during a test run**: if the archive is unusable, the JVM errors and exits **without falling back**. However, `on` **does not create archives automatically** and **does not force all application classes into the archive**; to prove AppCDS, specify the application archive and inspect logs for application classes. Use this mode in **CI/QA**, while production typically uses `auto`/default and monitors fallback so an optional optimization never becomes a reason an application fails to start.
