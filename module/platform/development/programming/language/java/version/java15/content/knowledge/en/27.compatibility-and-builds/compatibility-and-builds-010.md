# Reading Behavioral Changes in the Documentation of Your Active JDK

## 1. Why read documentation for the exact JDK version?

Java carries a strong compatibility commitment, yet **compiling successfully does not guarantee identical runtime behavior across JDKs**. When switching JDKs for building, running, testing, or deploying, changes can affect defaults, security, standard libraries, *reflection*, JVM configuration, I/O encoding/decoding results, and dependent software.

For example, an application that compiles cleanly against Java 15 APIs can behave differently on JDK 17 or JDK 21 because the execution environment changed. To determine exact impact, read **the documentation for the source JDK, every intervening release, and the actual target JDK in use**, then verify in the real runtime environment.

This lesson builds a workflow to answer five questions:

1. **Which JDK build** is compiling and running the program (major, update, vendor, configuration)?
2. Which entries in the docs are **new features**, **behavioral changes**, **warnings**, **deprecated APIs**, **removed APIs**, or **security changes**?
3. Does the change impact **source code, `.class` files, runtime execution, build tools, third-party libraries, or deployment systems**?
4. What conditions trigger the change; is there evidence our program relies on the old behavior?
5. What must be changed and tested, and what criteria confirm the new JDK works properly?

This skill applies to Java 15 as well as modern JDKs. Never treat any single JDK's documentation as the default description for all other JDKs.

## 2. Identifying the exact "JDK in use"

A project may simultaneously involve: the JDK running the IDE, the JDK running Maven/Gradle, the JDK used by the compiler to produce `.class` files, and the JDK in the production container/server. **All four can differ.**

In the terminal used to build or run, inspect:

```bash
java --version
javac --version
java -XshowSettings:properties -version
```

`java --version` identifies the runtime invoked by `java`; `javac --version` identifies the active compiler. The third command prints system properties such as `java.home`, `java.version`, `java.vendor`, `file.encoding`, and `java.class.path` if set. Parts of `-XshowSettings` print to standard error.

In projects using build tools, check the tool itself:

```bash
mvn --version
```

or, for Gradle projects with a wrapper:

```bash
./gradlew --version
```

On Windows PowerShell, typically run `.\gradlew.bat --version`. Also check **Maven Toolchains** or **Gradle Java Toolchains** if configured, because the JDK running the build tool and the JDK chosen for compiling/testing may differ. In Docker/CI, run checks **inside the container or job**; personal workstation results do not represent deployment environments.

Record at minimum:

| Information | Used to identify |
| --- | --- |
| JDK major/update/build | Documentation milestone, bugs fixed in patch updates, support status. |
| Vendor/distribution | Vendor-specific release notes and patches, if any. |
| Compiler JDK | Syntax, APIs checked by the compiler, and generated class-file format. |
| `--release` or target configuration | Minimum Java version targeted by binaries. |
| Unit/integration test JDK | Actual runtime behavior observed by tests. |
| Production JDK | Behavior currently affecting users. |
| OS, locale, charset, time zone, JVM flags | Environmental variables that can cause differences between runs. |

**Note on `javac --release`:** `javac --release 15` (if that compiler still supports release 15) enforces syntax, class-file format, and **supported public APIs** of Java 15. It does not recreate JDK 15 runtime defaults or runtime behavior when running on a newer JDK. `--release` differs from setting only `-source`/`-target`; view supported compiler releases with `javac --help`.

## 3. Selecting the right official documentation sources

When looking for "behavior changes," **do not read only the "New Features" list**. Many application-breaking changes live in migration guides, release notes, security notes, or API warnings.

| Source | Which question does it answer? | What sections to read? |
| --- | --- | --- |
| **JDK Release Notes** per release and patch | What did this release or update change or fix? | Compatibility, behavioral changes, noteworthy issues, known issues, security, removed/deprecated options. |
| **JDK Migration Guide** of the target JDK | What must be done when upgrading JDKs? | Significant Changes, Removed APIs/Tools, Security Updates, Preparing for Migration. |
| **Java API Documentation** for the exact version | What contract does a method/class have? | Behavioral spec, parameters, exceptions, `@since`, `@Deprecated`, `forRemoval`, `See Also` links. |
| **JDK Tool Specifications** | How do `java`, `javac`, `jar`, `jdeps`, `jdeprscan` flags work? | Option semantics, defaults, flag interactions, misuse errors. |
| **OpenJDK JEPs** | What are the design rationale, scope, and major shifts? | Summary, Goals, Non-Goals, Motivation, Description, Compatibility/Risks, release version. |
| **JDK bug tracker / change records** when needed | Which patch fixed or introduced a specific issue? | Issue ID, affected/fix versions, description, and reproduction conditions; cross-check against release notes of your running build. |
| **Vendor and library/framework release notes** | What specific changes apply to this distribution or library? | Compatible versions, minimum requirements, supported configs, patches. |

A reliable entry point is the [Java SE versioned documentation index](https://docs.oracle.com/en/java/javase/index.html): pick **the exact target version**, then open **Release Notes**, **Migration Guide**, **API Specification**, or **Tool Specifications**. For JDK 27, start at [JDK 27 Documentation](https://docs.oracle.com/en/java/javase/27/) and [JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html). When a project still runs JDK 17 or 21, open docs for that exact version and its updates rather than substituting JDK 27 by default.

Moving from JDK 15 to JDK 21 can involve changes introduced in JDK 16, 17, 18, 19, 20, or 21. **Read all intermediate milestones**; comparing only the starting and ending "What's New" pages easily misses runtime changes.

### Reading an entry using six fields

For each suspect item, write down:

1. **Version/scope:** which JDK major or update introduced the change; which OS, architecture, modules, providers, or configs are affected?
2. **Before:** how did the documentation describe behavior previously?
3. **After:** what is the new behavior? Did defaults, exceptions, ordering, data, errors, or logs change?
4. **Trigger:** what condition activates it? Does it require calling a legacy API, deep reflection, a special format, certificates, or a specific JVM flag?
5. **Impact:** does our app depend on it directly/indirectly; does expected business output change?
6. **Action/evidence:** where to fix; what tests to run; which logs, test results, or links prove it was addressed?

**Never infer behavior from a JEP title alone.** A JEP may introduce a preview/incubator API, adjust implementation details, or merely prepare for future restrictions. Read the feature status, integration JDK version, and explanatory text. Likewise, "deprecated" does not mean "removed"; "deprecated for removal" signals intent to remove in a future release, yet you must check actual status in the target version.

## 4. Classifying change types so fixes target the right cause

| Category | Symptoms and examples | Appropriate verification |
| --- | --- | --- |
| **Source compatibility** | Syntax/compiler checks/public APIs change; source stops compiling. | Rebuild with actual compiler/config; inspect diagnostics. |
| **Binary compatibility** | Built `.class`/JAR hits `UnsupportedClassVersionError`, `NoSuchMethodError`, `NoClassDefFoundError`, or `IllegalAccessError`. | Run the exact packaged artifact on the target JDK; check classpath/module path and libraries. |
| **Behavioral compatibility** | Same API produces different results, default encoding, locale, exceptions, ordering, or timeouts. | Test identical inputs on old and new JDKs, recording environment variables explicitly. |
| **Access/encapsulation** | Library reflects into non-public JDK internals and hits `InaccessibleObjectException`. | Identify the code/library making the access; upgrade library or move to supported APIs. |
| **Security compatibility** | TLS, truststore, certificates, algorithm constraints, signatures/providers change. | Real integration tests against peers, certificates, security properties, and target runtime. |
| **Tool/packaging** | JVM commands/flags no longer accepted; build plugins/annotation processors incompatible. | Run CI build, packaging, and startup scripts on the exact target toolchain. |
| **Performance/resource** | GC, JIT, memory, CPU, latency, or default settings change. | Benchmark/observe under representative load, isolating hardware differences. |

Never rush into workarounds like `--add-opens`, JVM flag tweaks, or hardcoded encoding overrides before identifying the **trigger**. A workaround can mask the real bug and make future upgrades harder.

## 5. Documentation reading example: default charset change in JDK 18

This is a classic **behavioral change**, not necessarily a compile error.

- **Sources:** [OpenJDK JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400) and the Default Charset section in [Oracle JDK Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html).
- **Before JDK 18:** the default charset could depend on the OS and locale. For instance, on some Windows machines previously it could be a Windows code page rather than UTF-8.
- **Since JDK 18:** the default charset of relevant Java SE APIs is standardized to UTF-8. Documented compatibility options exist, such as `-Dfile.encoding=COMPAT`, so runtime configuration must not be overlooked.
- **Trigger:** using text read/write APIs without specifying a charset; the behavior surfaces when data contains non-ASCII characters on older machines whose default charset was not UTF-8.
- **Consequence:** the same file can be decoded/written differently when running the application across different JDKs or operating systems.
- **Long-term fix:** specify encoding explicitly at data boundaries, such as `StandardCharsets.UTF_8`, and test file/network payloads containing Vietnamese text.

Note: **never claim "JDK 15 always uses Windows-1252."** JDK 15 on a machine already defaulting to UTF-8 can produce the same output as JDK 18+. Measure `Charset.defaultCharset()` on the real environment.

## 6. Documentation reading example: strong encapsulation in JDK 17

This is an **access control** change commonly affecting libraries that use reflection.

- **Sources:** [Oracle JDK Migration Guide — Strong Encapsulation](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html) and [OpenJDK JEP 403](https://openjdk.org/jeps/403).
- **Change:** JDK 17 enforces strong encapsulation over many JDK internals. Code attempting to open non-public fields/methods of JDK modules via deep reflection can receive `java.lang.reflect.InaccessibleObjectException` instead of succeeding with a warning as in some earlier releases.
- **Trigger:** a serialization, bytecode, testing library, or application code reflects into a member not `opens`ed to the calling module.
- **Reading the stack trace:** find the denied module/package name and the code calling `setAccessible(...)`, then trace it to the library version.
- **Action:** upgrade the library to a compatible version and use public APIs. `--add-opens` for a specific package can serve as a controlled transitional measure, yet never turns an internal API into a supported contract.

Do not equate the JDK 17 change with "all reflection is broken": reflection on public APIs and properly opened modules continues to work. Pinpoint the exact member being accessed.

## 7. Hands-on: gathering behavioral evidence on an actual JDK

The Java example below deliberately prints **runtime information** and decodes the same byte sequence in two ways: using the default charset, and using explicit UTF-8. The output helps reveal whether an environment depends on an undeclared charset.

Save as **`JdkBehaviorProbe.java`**:

```java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.time.ZoneId;
import java.util.Arrays;
import java.util.Locale;

public class JdkBehaviorProbe {
    public static void main(String[] args) {
        byte[] euroUtf8 = {
                (byte) 0xE2, (byte) 0x82, (byte) 0xAC
        };

        String implicit = new String(euroUtf8);
        String explicit = new String(euroUtf8, StandardCharsets.UTF_8);

        System.out.println("Runtime feature: " + Runtime.version().feature());
        System.out.println("Runtime version: "
                + System.getProperty("java.runtime.version"));
        System.out.println("Vendor: " + System.getProperty("java.vendor"));
        System.out.println("Default charset: "
                + Charset.defaultCharset().name());
        System.out.println("Default locale: "
                + Locale.getDefault().toLanguageTag());
        System.out.println("Default time zone: "
                + ZoneId.systemDefault().getId());
        System.out.println("Implicit equals UTF-8: "
                + implicit.equals(explicit));
        System.out.println("UTF-8 bytes: "
                + Arrays.toString("€".getBytes(StandardCharsets.UTF_8)));
    }
}
```

`new String(euroUtf8)` is the **anti-pattern to detect**, not recommended for production code. `new String(euroUtf8, StandardCharsets.UTF_8)` demonstrates an explicit encoding choice stable across JDKs supporting UTF-8.

Compile and run on JDK 17+ from the directory containing the file:

```bash
javac --release 17 -encoding UTF-8 JdkBehaviorProbe.java
java JdkBehaviorProbe
```

Output lines take the form:

```text
Runtime feature: <major number of running JDK>
Runtime version: <full version string>
Vendor: <runtime vendor>
Default charset: <actual charset>
Default locale: <actual locale>
Default time zone: <actual time zone>
Implicit equals UTF-8: <true or false>
UTF-8 bytes: [-30, -126, -84]
```

Values in angle brackets **describe environment-dependent fields**, not fixed stdout. `UTF-8 bytes: [-30, -126, -84]` is fixed for `€` encoded in UTF-8. When `Charset.defaultCharset()` is UTF-8, `Implicit equals UTF-8: true`; when the default differs and decodes those bytes into another character, the result is `false`.

For an accurate comparison, run **identical source, inputs, and tests** on each JDK under test (e.g., JDK 17 vs. 21 or JDK 21 vs. 27), saving each run's output alongside `java --version`. If you change machines without holding locale, timezone, OS, and charset constant, you cannot conclude the JDK caused the difference.

In real applications, add an integration test that reads a UTF-8 file containing Vietnamese text, writes it back, and compares output bytes; verify business results alongside `java --version`.

### Writing an accurate conclusion from the evidence

- **Docs:** "JDK 18 switched the default charset to UTF-8."
- **Condition:** "Code uses a String constructor without `Charset` and data contains non-ASCII bytes."
- **Evidence:** "Machine A/older JDK has non-UTF-8 `Charset.defaultCharset()`, machine B/newer JDK has UTF-8; test decoding identical input produces different strings."
- **Conclusion:** "The app depends on the default charset; switch to explicit UTF-8 and regression-test stored data."
- **Do not conclude:** "Every Java 15 app breaks encoding upon upgrading JDKs."

## 8. Using tools to assist compatibility scanning

Documentation tells you **what may change**; analysis tools reveal **where your code and binaries show signs of depending on it**. They are aids, not replacements for running tests.

### `javac --release` and compiler warnings

Check the compiler and the releases it supports:

```bash
javac --version
javac --help
```

On the example source above:

```bash
javac --release 17 -Xlint:deprecation -encoding UTF-8 JdkBehaviorProbe.java
```

`--release` checks target APIs/syntax; `-Xlint:deprecation` warns on deprecated APIs in compiled code. **Do not expect** the compiler to catch every runtime change or dynamically loaded dependency.

### `jdeps` — detecting JDK-internal API usage

Given a built JAR hypothetically named `application.jar`:

```bash
jdeps --jdk-internals application.jar
```

The command analyzes bytecode dependencies on JDK internal APIs. If other dependencies are unresolved, supply the matching classpath/module path and rerun. `jdeps` cannot reliably see call paths formed via `Class.forName(...)`, string reflection, or runtime-loaded code; thus **zero findings do not guarantee total safety**.

### `jdeprscan` — scanning deprecated APIs

```bash
jdeprscan --for-removal application.jar
```

The command checks references to Java SE APIs marked deprecated for removal according to the tool's database, helping prioritize migrations. Run `jdeprscan --help` on your active JDK to see options and actually supported `--release` versions. It does not replace the Migration Guide's **Removed APIs** list, since already-removed APIs or missing dependencies raise separate issues.

### Binaries and real runtime

After packaging the artifact, run **the exact JAR/container image used for deployment** on the target JDK. Capture startup logs, warnings, exceptions, HTTP/TLS integrations, data I/O, and behavioral tests. Never treat `javac --release 17` as proof that the artifact runs cleanly on JDK 17.

## 9. Process for evaluating a JDK upgrade in real projects

### Step 1 — Lock down both milestones and environments

Record the current JDK and target JDK, including major/update/vendor as well as CI/production JDKs. Confirm build toolchains, IDE, test runner, and production JVM. Pick a fixed artifact to measure.

### Step 2 — Read changelogs across every intervening milestone

Open target-version docs and read Release Notes/Migration Guides sequentially across every intervening major/update release. Prioritize **behavioral changes, security, removed/deprecated APIs, JVM flags, and tool compatibility**. Consult JEPs/API docs when detail is needed. Record official change IDs and links for each risk.

### Step 3 — Filter by impact

Create a concise table:

| Change | Trigger condition | Existing evidence | Action |
| --- | --- | --- | --- |
| Default charset (JDK 18) | File/text lacks explicit encoding | Probe + Vietnamese text test | Add explicit charset, test bytes. |
| Strong encapsulation (JDK 17) | Library uses deep reflection into JDK | Stack trace + library version | Upgrade library, use supported APIs. |
| TLS/certificate/security policy | Connects to peer with legacy config | TLS handshake, cert chain, logs | Fix config/certificates on appropriate side, re-test. |
| JVM options/GC defaults | Scripts pass flags or cap resources | Startup output, flags, telemetry | Remove/adjust changed flags, run performance tests. |

This is an **investigation template**, not a claim that all these changes affect every program.

### Step 4 — Reproduce with identical inputs

Hold inputs, dependencies, classpath/module path, and app config constant; vary only the JDK when possible. Run unit tests, integration tests, packaging checks, and startup. For environment-sensitive bugs, pin locale, timezone, encoding, OS, and JVM flags, or note what could not be held constant.

When evaluating a JDK patch update within the same major version, also read the release notes for that **exact update number**: security patches or bug fixes can change validation, authentication, or error responses without changing API signatures.

### Step 5 — Fix root cause and verify

- Upgrade dependencies or move to public APIs when JDK access rules change.
- Specify charset, locale, or timezone explicitly at data boundaries when application contracts require deterministic results.
- Run end-to-end tests for TLS, serialization, database drivers, file encoding, and native integrations in use.
- Update JVM flags per the target JDK's tool specification; remove obsolete workarounds.
- Test performance/memory under representative load after verifying correctness.
- Record PASS/FAIL tests on the target JDK, including links to the documentation consulted.

**Principle:** documentation describes contracts and conditional behavior; tests on the target JDK confirm whether your program actually triggers those conditions.

## 10. Distinguishing commonly misunderstood warnings

**"Release notes say a bug was fixed" does not mean "the app's behavior will change."** Cross-check the bug trigger, your exact version/patch level, and your code paths. Conversely, a bug fix can break old tests if those tests relied on the old buggy behavior.

**"The API is still in JavaDoc" does not mean "keep depending on it."** Check deprecation/`forRemoval` status and replacements. Conversely, a feature marked "preview" in one JDK does not automatically become a stable API in subsequent releases.

**"Compilation succeeded" does not mean "runtime compatible."** Changes in module access, charsets, TLS, default locales, GC, or native libraries often appear only at runtime.

**"Zero warnings" does not mean "unaffected."** Runtime behavioral changes frequently produce no compiler warnings. Some depend on edge-case inputs or rarely tested configurations.

**"Still runs with `--add-opens`" does not mean "fixed."** Identify which library or reflection path depends on internal APIs and plan how to remove the workaround.

**"Same JDK and Java language version" does not mean "identical runtime."** Compiler targets govern syntax/APIs and class files; JDK runtimes also have distinct implementation choices, security providers, resource policies, OS settings, and patch updates.

**"Fails on the new JDK" is not automatically a JDK bug.** Outdated dependencies, different JVM configs, different container base images, or uncontrolled test locales can also be responsible.

## 11. Reusable investigation note template

```text
Change under review: JDK 18 default charset (JEP 400)
Source/Target JDK: <confirmed major, update, vendor>
Documentation: <exact Release Notes/Migration Guide/JEP/API link>
Condition: Text-reading API without Charset; non-ASCII data
Hypothesis: UTF-8 bytes read differently on older JDK with non-UTF-8 default charset
Evidence: Charset.defaultCharset(), input bytes, output, and test logs
Impact: Decode/encode results and written file data
Fix: Use StandardCharsets.UTF_8 at input/output boundaries
Verification: Test identical fixtures and compare bytes on both source and target JDKs
Conclusion: PASS/FAIL with log/test links and actual running JVM version
```

In a real report, **replace** placeholder descriptions with concrete evidence; never present unmeasured items as conclusions. If a test does not reproduce an issue, record "not reproduced on environment X" along with its limits, rather than asserting zero risk.

## 12. Self-check questions

1. Why can an application built with `javac --release 15` behave differently on JDK 21 than on JDK 15?
2. When upgrading from JDK 15 to JDK 21, which documentation milestones must be read so JDK 17 and 18 changes are not missed?
3. If an app fails only on Vietnamese text on an older Windows machine, which properties/bytes should be recorded before blaming a newer JDK?
4. Does `jdeps --jdk-internals` prove code does not reflect into internal APIs? Why or why not?
5. How does `@Deprecated(forRemoval = true)` differ from an API already removed in the target JDK?
6. Upon seeing `InaccessibleObjectException` after a JDK upgrade, what evidence identifies the root cause and long-term fix?
7. Why are release notes for both a **JDK update** and a **JDK major release** important?

## Official reference sources

- [Oracle Java SE Documentation — choose your active version](https://docs.oracle.com/en/java/javase/index.html).
- [Oracle JDK 27 Documentation — Release Notes, Migration Guide, API, Tools](https://docs.oracle.com/en/java/javase/27/).
- [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html).
- [Oracle JDK Migration Guide — Behavioral/Internationalization/Encapsulation (JDK 26)](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html).
- [Oracle `javac` Tool Specification — `--release` (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html).
- [Oracle `jdeps` Tool Specification (JDK 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html).
- [Oracle `jdeprscan` Tool Specification (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeprscan.html).
- [OpenJDK JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400).
- [OpenJDK JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403).

**Key takeaway:** read documentation for the *actual JDK building and running your code*, locate the **behavior/compatibility** sections, identify triggers and version milestones, and verify through tests on the target artifact/environment. Only by linking **documentation → trigger condition → evidence → fix → verification test** do you reach a trustworthy compatibility conclusion.
