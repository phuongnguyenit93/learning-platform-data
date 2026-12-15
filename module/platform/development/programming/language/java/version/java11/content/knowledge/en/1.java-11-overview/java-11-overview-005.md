# Practicing on a Supported JDK Instead of Relying on Legacy Runtimes

> **Java 11 context — modern practice orientation.** Learning syntax and APIs introduced in Java 11 does not mean you must install and deploy a Java 11 runtime that no longer receives vendor patches. Separate **source code compatibility level** from the **JDK/JVM version in operation**, then choose a maintained JDK for real-world environments.

## 1. Target Outcomes

After this lesson, you will be able to:

1. Distinguish the JDK used to **compile**, the Java level **targeted**, and the JVM used to **run**.
2. Select a JDK with security updates and a clear support lifecycle rather than relying on an old local installation.
3. Compile a program using **Java 11 APIs** with a **modern JDK**, run it, and verify the output.
4. Understand the limits of `javac --release 11` and test actual compatibility before switching a production runtime.
5. Integrate version, dependency, and testing checks into your development/CI workflow.

## 2. Choose a JDK by Support Lifecycle, Not Just Version Number

**As of update date 07/11/2026:**

| Java Track | Practical Role |
| --- | --- |
| **JDK 25 (LTS)** | Reasonable default choice for new exercises and many applications needing a long lifecycle; select your vendor's latest security update. |
| **JDK 21 (LTS)** | Still a solid option for systems with proven library/tool chains; verify the update policy and license of the chosen distribution. |
| **JDK 27 (non-LTS)** | New feature track released in September 2026; suitable for exploration, experimentation, or organizations adopting short upgrade cycles. |
| **JDK 11 (LTS)** | Still has support channels from some vendors. Keep a Java 11 runtime only when support contracts, patching requirements, product constraints, or compatibility rules genuinely demand it; avoid running an unpatched legacy JDK 11 solely because a curriculum mentions Java 11. |

**“Supported” must be evaluated across four dimensions:** JDK version **+ vendor/distribution + OS/architecture + end-of-support date**. The “LTS” label alone does not guarantee a specific installation is still receiving patches. Common distributions include Eclipse Temurin, Microsoft Build of OpenJDK, Amazon Corretto, and Oracle JDK; review the update schedule, license terms, and support scope **for the exact distribution chosen**.

In this lesson, we **assume an up-to-date JDK 25 LTS** to study stable Java 11 features. If your project standardizes on a still-patched JDK 21 LTS, you can practice with the exact same code on JDK 21. You do not need an outdated runtime just to demonstrate Java 11.

### Three Easily Confused Concepts

- **Compiling JDK:** the `javac` executable and development kit invoked, e.g., JDK 25.
- **Code compatibility level:** language rules, Java SE API set, and target bytecode format, e.g., `--release 11`.
- **Execution JVM:** the `java` process actually launching the application, e.g., JVM 25 on developer machines and in deployment environments.

For example: **JDK 25 compiling code at the Java 11 level and JVM 25 running it** is a valid workflow. Conversely, compiling with JDK 25 without specifying a compatibility level can produce class files that will not run on JVM 11. Compilation target selection and runtime selection serve different purposes.

## 3. Preparing and Verifying Your Toolchain

Install a **vendor-maintained JDK** compatible with your OS, point `JAVA_HOME` to the JDK directory, and prioritize its `bin` folder in `PATH`. Open a fresh terminal and run:

```text
java --version
javac --version
javac --help
```

- `java --version` confirms the **runtime** invoked; `javac --version` confirms the **compiler**. If they point to different versions, inspect `JAVA_HOME`, `PATH`, and IDE/build-tool settings.
- In `javac --help`, inspect `--release` and which release levels the compiler supports. **Do not assume** every future JDK retains every historical target level indefinitely.
- On Windows, `where.exe java` and `where.exe javac` reveal the actual executable paths. On macOS/Linux, use `command -v java` and `command -v javac`.
- With Maven/Gradle/IDEs, also verify the **JDK used by the build tool**; an IDE may invoke a different compiler than your terminal. Ensure your Maven/Gradle/plugin versions support the chosen JDK.

**Operational tip:** record the **vendor, full version (including update/build), OS, and verification date** in project docs or CI logs. Two machines both reporting “Java 25” can still be on different security patch levels.

## 4. Complete Lab: Compile at Java 11 Level, Run on a Supported JDK

Create **`SupportedJdkLab.java`** with the content below. It is a standalone program requiring no external libraries or network access.

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class SupportedJdkLab {
    public static void main(String[] args) throws Exception {
        String raw = "  Java 11  ";
        String clean = raw.strip();

        System.out.println("Blank: " + " \t ".isBlank());
        System.out.println("Text: " + clean);

        Path temp = Files.createTempFile("supported-jdk-", ".txt");
        try {
            Files.writeString(temp, clean.repeat(2), StandardCharsets.UTF_8);
            System.out.println("Read: " +
                    Files.readString(temp, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
```

Open a terminal in the directory containing the file using **JDK 25 LTS** (or another supported JDK accepting target 11):

```sh
mkdir out
javac --release 11 -d out SupportedJdkLab.java
java -cp out SupportedJdkLab
```

**Expected output** (independent of the temp file name because the program does not print the path):

```text
Blank: true
Text: Java 11
Read: Java 11Java 11
```

**Explanation of each observed point:**

1. `strip()` removes leading/trailing whitespace according to Java's whitespace definition; `isBlank()` returns `true` for whitespace-only strings. Both methods were added in **Java 11**.
2. `repeat(2)` duplicates the string content. This API is also from **Java 11**.
3. `Files.writeString` and `Files.readString` are Java 11 APIs for concise text I/O; the example specifies `StandardCharsets.UTF_8` to avoid relying on the machine's default charset.
4. `Files.createTempFile` creates a temporary file; the `finally` block deletes it even if reading/writing throws an exception. This simple pattern suffices for testing APIs, I/O, and cleanup; real applications usually catch `IOException` appropriately rather than declaring `throws Exception` on `main`.
5. `--release 11` instructs the compiler to enforce **Java 11 syntax rules**, allow only **APIs provided for release 11**, and emit **Java 11 class files**. Thus, the exercise stays focused on Java 11 knowledge even while executing on JVM 25.

To inspect the class file version, run:

```sh
javap -verbose -classpath out SupportedJdkLab
```

Look for **`major version: 55`** in the output. Class-file version **55** corresponds to Java 11. `javap` prints much more metadata, so you do not need to compare every line.

### What Happens If You Omit `--release 11`?

With a JDK 25 compiler, `javac -d out SupportedJdkLab.java` defaults to compiling for the compiler's current release. Consequently, the generated class files and permitted APIs may require a JVM newer than Java 11. Omit `--release` only when your **deployment target** and entire pipeline have standardized on that newer Java level.

If you must support an **actual Java 11 runtime**, keep `--release 11` **and** run your test suite on a **vendor-maintained** Java 11 runtime. Successful compilation does not prove external libraries, TLS settings, reflection, native libraries, or runtime behaviors work across every JVM.

## 5. Turning Lessons into Real Project Workflows

### Scenario A — Practicing Java 11 Content for New Deployments

- Choose a **maintained LTS JDK** for production runtime, prioritizing a track vetted by your organization and receiving patches.
- Practice with **Java 11 APIs that continue to work well**: `String.isBlank`, `String.strip`, `String.repeat`, `Files.readString`, `Files.writeString`, `java.net.http.HttpClient`, and `var` as permitted in Java 11.
- If an exercise must prove strict Java 11 syntax/API usage, pin `--release 11` and preserve compile/test evidence. If a real project only targets a JDK 25 runtime, you may target release 25 once aligned with product strategy.
- Use dependencies, build plugins, and IDEs updated to support the selected JDK.

### Scenario B — Migrating an Existing Java 11 System to a Newer JDK

1. **Inventory current state:** document JDK vendor/build, OS, JVM flags, libraries, frameworks, build tools, container config, and CI environment.
2. **Choose a supported target:** e.g., JDK 25 LTS; review release notes, licensing terms, and vendor patch cadence. Pin a **specific update version** across environments; avoid floating container tags without governance.
3. **Run the existing application and test suite on the target JDK before mass refactoring.** Much Java 11 code using standard APIs already works; use real failures as your action list.
4. **Upgrade dependencies/build plugins** to versions compatible with the target runtime. When encountering JDK internal access errors, prefer public APIs or updated libraries.
5. **Test behavioral compatibility:** encoding/Unicode, time zones/locales, TLS/certificates, reflection, serialization, database connectivity, native code, memory management, container limits, and performance.
6. **Verify in deployment-like environments:** CI, staging, then production with monitoring, rollback readiness, and scheduled JDK patching. Record evidence rather than relying solely on “Build successful”.

`jdeps` helps uncover some dependencies on JDK internal APIs inside class/JAR files. On a real application JAR:

```sh
jdeps --jdk-internals app.jar
```

Replace `app.jar` with your actual JAR path. If internal dependencies are reported, address them in the code or library owning that dependency. Because `jdeps` performs **static analysis**, it may miss reflective accesses. It complements, rather than replaces, runtime testing.

**Errors to watch for when changing JDKs:**

| Symptom | Common Cause | Current Resolution |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Class compiled for a newer release than the running JVM. | Identify the active JVM, class-file version, and `--release` level; align pipeline with a supported runtime. |
| `NoSuchMethodError` or `ClassNotFoundException` | Mismatched library/runtime classpath versions or missing dependency. | Inspect dependency trees and runtime classpath/module path; use a compatible library set. |
| `InaccessibleObjectException` | Reflection library accessing encapsulated JDK internals on modern JDKs. | Upgrade the library or switch to public APIs. Treat `--add-opens` strictly as a controlled transitional measure. |
| Character, time, or TLS errors after JVM change | Differences in default charset, locale, timezone, truststore, or security algorithms. | Specify UTF-8 where needed, configure settings explicitly, and run integration tests on the target runtime. |
| `javac: command not found` or `java`/`javac` mismatch | Incorrect `PATH`/`JAVA_HOME` or only a JRE/runtime installed without a compiler. | Install and select a full JDK, verify paths and toolchain settings. |

Do not treat internal-access flags or a years-old custom runtime image as a long-term maintenance strategy. If packaging a custom runtime via `jlink`/`jpackage`, **rebuild and re-release from an updated JDK** as part of your patching process; packaged runtimes do not receive patches merely because the build machine was updated.

## 6. Hands-On Verification Exercises

**Exercise 1 — Verify the environment.** Record the output of `java --version`, `javac --version`, the paths of both executables, and the vendor/update build. Cross-check against the vendor's support policy. Answer: are both commands using the same JDK installation?

**Exercise 2 — Enforce Java 11 scope.** Compile and run `SupportedJdkLab.java` using `--release 11`. Compare the three stdout lines against section 4 and confirm the class file has `major version: 55`. Explain why this does not require a Java 11 runtime.

**Exercise 3 — Demonstrate the API boundary.** Try adding `"x".indent(2)` to the program: this method was introduced **after Java 11**, so compiling with `--release 11` must reject it. Revert the change to restore a working build. Never remove `--release` just to silence an error: choose your Java level based on compatibility requirements first.

**Exercise 4 — Plan your environment.** If a product must run on JVM 11, document a still-patched JDK 11 distribution, how to test on JVM 11, and your upgrade timeline. If a new product runs on JDK 25, explain why you can still learn Java 11 APIs while deploying on runtime 25.

### Completion Checklist

- [ ] Verified a specific JDK build is still receiving updates and licensed appropriately under vendor policy.
- [ ] Confirmed `java`, `javac`, and build tools use the intended JDKs.
- [ ] Compiled the example with `--release 11`, verified stdout, and checked the class-file version.
- [ ] Distinguished **Java 11 APIs** from **JVM 11**; avoided assuming both must share the same version.
- [ ] Prepared a plan to test dependencies and real runtimes when upgrading a live system's JDK.

## 7. Verification References and Update Tracking

- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — LTS tracks, Oracle product support schedules, and licensing notes.
- [JDK 27 Release Announcement (15/09/2026)](https://www.oracle.com/news/announcement/oracle-releases-java-27-and-strengthens-post-quantum-cryptography-support-2026-09-15/) — context for the current feature release.
- [Oracle javac command reference](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html) — meaning of `--release` and compilation options.
- [Java SE 11: String API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html) and [Files API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html) — APIs used in the sample program.
- [Oracle JDK 25 Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/index.html) — preparing a JDK migration, dependency analysis, and runtime changes.

**Long-term guiding principle:** keep learning materials at the **Java 11 syntax/API level** when lesson objectives require it; use **updated, tested, and clearly supported JDKs/JVMs** for development and deployment. Re-evaluate version numbers and lifecycles as environments evolve, rather than assuming any release stays supported indefinitely.