# Packaging a Multi-Release JAR and Testing Against Target JDKs — Java 9+

## 1. Problem Statement: One Library, Multiple JDK Versions

A Java library often has to serve applications deployed across different JDK releases. If every class is compiled for the newest Java release, applications running on older JDKs can hit `UnsupportedClassVersionError` or `NoSuchMethodError` when referencing APIs missing from the target runtime. Conversely, restricting the entire codebase to the oldest API set prevents library authors from using newer APIs to improve internal implementations.

**Multi-Release JAR (MRJAR)**, standardized in **Java 9 via JEP 238**, solves a specific problem: a single JAR file contains a **base implementation** alongside **version-specific class variants**, while callers continue using the exact same class names and public APIs. A Java 9+ runtime class loader selects the most suitable class variant matching the active JDK release number.

This practice uses levels still common in modern Java environments: **Java 11 as the baseline**, an overlay for **Java 17**, and an overlay for **Java 21**. One `app.jar` runs under the same `demo.Greeting` class name while executing bytecode compiled for the matching release. Java 9 is the milestone that **introduced the MRJAR mechanism**, rather than requiring modern projects to retain Java 9 or Java 8 compatibility.

Before adopting MRJARs, decide which JDK versions you genuinely need to support. An MRJAR is **not an automatic upgrade tool**: you must still compile each variant separately, keep the public API consistent, and test on every target runtime.

## 2. Structure and Class Selection Rules

A valid MRJAR includes the main manifest attribute:

```text
Multi-Release: true
```

and version-specific classes placed beneath `META-INF/versions/N/`, where **N is an integer release number of 9 or higher**:

```text
app.jar
├── META-INF/
│   ├── MANIFEST.MF                (Multi-Release: true)
│   └── versions/
│       ├── 17/
│       │   └── demo/Greeting.class  (variant usable from Java 17+)
│       └── 21/
│           └── demo/Greeting.class  (variant usable from Java 21+)
└── demo/
    ├── Greeting.class              (Java 11 baseline)
    └── Main.class                  (Java 11 entry point)
```

Resolution rule for `demo.Greeting` on a **Java 9+ runtime**: inspect versioned directories **not exceeding the running runtime's feature version**, in descending order; if none matches, fall back to the JAR root entry.

| Active Runtime | Selected Entry in Example | Why? |
| --- | --- | --- |
| Java 11 | `demo/Greeting.class` at root | Below Java 17; baseline was compiled for Java 11. |
| Java 17 | `META-INF/versions/17/demo/Greeting.class` | Version 17 entry is present and compatible. |
| Java 21 | `META-INF/versions/21/demo/Greeting.class` | Selects version 21 variant. |
| Java 22–24 | `META-INF/versions/21/demo/Greeting.class` | No variant above 21 exists in the JAR, so the highest matching variant is chosen. |

On a Java 19 runtime, the class loader likewise picks version 17—**not** version 21 simply because it exists in the JAR. On Java 11, it selects the root entry. If the JAR lacks `Multi-Release: true`, entries under `META-INF/versions/*` are **not** treated as versioned overrides during MRJAR resolution.

**Critical constraint:** a runtime cannot load class bytecode targeting a newer release than it understands. Putting a class compiled with `--release 21` inside `META-INF/versions/17/` is invalid: Java 17's class loader will pick it up and fail. Always **align compilation `--release` with its target versioned directory during packaging**.

## 3. Applicability and What MRJAR Does Not Solve

MRJARs fit **libraries** and framework components that must preserve one public API across multiple releases while varying internal implementations. For example:

- Using `java.util.HexFormat` (Java 17) inside the version-17 overlay while keeping a fallback implementation in the baseline.
- Using Java 21 collection APIs inside a newer overlay while callers invoke a public method with the exact baseline signature.
- Optimizing I/O, data handling, logging, or platform integration based on runtime capabilities.

An MRJAR does **not** guarantee that:

1. Other application dependencies are automatically compatible with target JDKs.
2. Each class variant uses only APIs available in the release it claims.
3. Public APIs across variants stay consistent automatically.
4. Testing on the latest JDK substitutes for running on older target JDKs.
5. Every external JAR reader, bytecode transformer, or scanner understands MRJARs identically.
6. One JAR can use brand-new APIs when running on older runtimes: **baseline code must use only APIs present in the baseline release**.

**Not every project needs an MRJAR.** If all consumers can upgrade to Java 21, a plain library targeting Java 21 is much simpler. MRJARs pay off when you must support multiple runtimes concurrently and implementation differences deliver clear value.

## 4. Setting Up the Standalone Practice

We will create three versions of **the exact same `demo.Greeting` class**, sharing one public signature:

```java
public static String text()
```

The base version runs on Java 11+; the version-17 overlay uses `HexFormat` introduced in Java 17; the version-21 overlay uses `List.reversed()` and `getFirst()` from Java 21 sequenced collections. `demo.Main` lives only at the root and calls `Greeting.text()`.

Directory layout prior to compilation:

```text
mrjar-demo/
├── src/
│   ├── base/
│   │   └── demo/
│   │       ├── Greeting.java
│   │       └── Main.java
│   ├── v17/
│   │   └── demo/
│   │       └── Greeting.java
│   └── v21/
│       └── demo/
│           └── Greeting.java
└── build/                     (created prior to compilation)
    ├── base/
    ├── v17/
    └── v21/
```

You need a **JDK capable of compiling targets 11, 17, and 21**. This example was verified with OpenJDK 24 and `javac --release 11/17/21`. Any JDK 21+ compiler supporting those `--release` targets works; do not expect an older `javac` to recognize target 21.

**Create the directories** using your file manager or OS commands. For example, in Bash:

```bash
mkdir -p src/base/demo src/v17/demo src/v21/demo
mkdir -p build/base build/v17 build/v21
```

In PowerShell, create folders with `New-Item -ItemType Directory -Force -Path ...` or manually. Then save the five Java files below. The package declaration `demo` must match the `demo/` directory.

## 5. Source Files: Java 11 Baseline

File **`src/base/demo/Greeting.java`**:

```java
package demo;

public final class Greeting {
    private Greeting() {}

    public static String text() {
        return "base: Java 11+";
    }
}
```

This is the sole implementation seen by Java 11 runtimes. Never import APIs introduced in Java 17 or Java 21 into baseline sources.

File **`src/base/demo/Main.java`**:

```java
package demo;

public final class Main {
    public static void main(String[] args) {
        System.out.println(Greeting.text());
    }
}
```

`Main` has no idea which variant of `Greeting` the class loader will select. **That is the strength of MRJARs**: callers code against a unified API instead of branching with `if (javaVersion >= 21)` to pick classes manually.

The baseline must uphold the cross-release API contract. If `Main` calls a method absent from the Java 11 baseline, execution fails on Java 11 even if higher overlays are packaged properly.

## 6. Source File: Java 17 Variant

File **`src/v17/demo/Greeting.java`**:

```java
package demo;

import java.util.HexFormat;

public final class Greeting {
    private Greeting() {}

    public static String text() {
        return "version 17: " +
                HexFormat.of().formatHex(new byte[]{42});
    }
}
```

`HexFormat` arrived in Java 17, so its bytecode **must not** reside at the root if Java 11 support is required. On Java 17+, this prints the hexadecimal representation of decimal byte `42`, namely `2a`.

Only the **implementation** differs from the baseline: the class remains `public final class demo.Greeting` with a private constructor and `public static String text()`. That is far safer than changing method signatures or return types between versions.

## 7. Source File: Java 21 Variant

File **`src/v21/demo/Greeting.java`**:

```java
package demo;

import java.util.List;

public final class Greeting {
    private Greeting() {}

    public static String text() {
        return "version 21: " +
                List.of("A", "B").reversed().getFirst();
    }
}
```

In Java 21, `List` gains sequenced collection operations: `reversed()` returns a reverse-ordered view, and `getFirst()` retrieves the first element. For `["A", "B"]`, the result is `B`. `Greeting`'s public signature **remains identical** to the other two versions.

This is not a trick to "add brand-new classes only for Java 21", but rather **substituting the same class** at class-load time. Any given class loader sees only one loaded version of `demo.Greeting` inside a JVM. If an application creates separate custom class loaders, selection follows each loader's configuration and scope; never expect two versions of the same class name to coexist in a single loader.

## 8. Compiling Each Source Set with `javac --release`

From `mrjar-demo`, compile in order:

```bash
javac --release 11 -d build/base src/base/demo/Greeting.java src/base/demo/Main.java
javac --release 17 -cp build/base -d build/v17 src/v17/demo/Greeting.java
javac --release 21 -cp build/base -d build/v21 src/v21/demo/Greeting.java
```

Explanation:

- `--release 11` restricts syntax and standard Java APIs to release 11 so root bytecode runs on Java 11 runtimes.
- `--release 17` permits `HexFormat` while disallowing Java 21-only APIs.
- `--release 21` enables `List.reversed()` and `getFirst()` from Java 21.
- `-d build/...` isolates outputs so overlays do not overwrite each other's `Greeting.class`.
- `-cp build/base` places compiled shared classes on the variant compile classpath; in this minimal example `Greeting` does not reference helpers, yet this pattern is essential when variants call shared project classes. Keep the classpath controlled so the compiler never accidentally resolves an incompatible dependency version.
- `--release` differs from `-source`/`-target`: it also restricts visible platform APIs during compilation. Changing only target bytecode while compiling against newer JDK APIs risks runtime linkage failures on older JDKs.

After compiling:

```text
build/base/demo/Greeting.class      (Java 11 target)
build/base/demo/Main.class
build/v17/demo/Greeting.class       (Java 17 target)
build/v21/demo/Greeting.class       (Java 21 target)
```

Their corresponding class-file major versions are normally **55** (Java 11), **61** (Java 17), and **65** (Java 21). You can verify them with `javap -verbose ...` or a reliable bytecode inspection tool. Matching class-file major versions still never replace runtime API testing.

**Never compile all three `Greeting.java` files into the same output directory**: later compilations overwrite earlier `.class` files, destroying the base and versioned separation.

## 9. Building the Multi-Release JAR with the JDK `jar` Tool

A single invocation of `jar` from a modern JDK places root and versioned classes into their proper locations during creation:

```bash
jar --create --file app.jar --main-class demo.Main -C build/base . --release 17 -C build/v17 . --release 21 -C build/v21 .
```

Exact breakdown:

| Segment | Effect |
| --- | --- |
| `jar --create --file app.jar` | Creates a new JAR archive. |
| `--main-class demo.Main` | Writes `Main-Class: demo.Main` into the manifest for `java -jar app.jar`. |
| `-C build/base .` | Packages **everything in `build/base` at the JAR root**. |
| `--release 17 -C build/v17 .` | Places subsequent classes into `META-INF/versions/17/`. |
| `--release 21 -C build/v21 .` | Places subsequent classes into `META-INF/versions/21/`. |

When creating an MRJAR with `--release` sections, the standard `jar` tool automatically adds the multi-release header to the manifest. **The manifest must include `Multi-Release: true` in its main attributes** for Java runtimes to treat versioned entries as overrides. If you use another build or JAR tool, explicitly configure or verify that attribute rather than merely copying files into `META-INF/versions`.

Inspect the JAR:

```bash
jar --list --file app.jar
jar --validate --file app.jar
```

`jar --list` displays the key entries for this artifact:

```text
META-INF/
META-INF/MANIFEST.MF
demo/
demo/Greeting.class
demo/Main.class
META-INF/versions/17/
META-INF/versions/17/demo/
META-INF/versions/17/demo/Greeting.class
META-INF/versions/21/
META-INF/versions/21/demo/
META-INF/versions/21/demo/Greeting.class
```

On a properly structured artifact like this example, `jar --validate --file app.jar` **succeeds with exit code 0 and prints no errors** on OpenJDK 24. Validation checks structural integrity and public API consistency within the tool's capabilities, though a clean validation pass never guarantees runtime compatibility or correct business semantics.

**Never run `jar --extract` on an artifact expecting to "see which class gets selected"**: extraction unpacks physical archive entries. Variant resolution occurs dynamically at runtime when the class loader reads a JAR with a valid manifest.

## 10. Running and Observing Class Selection

Tested on **OpenJDK 24**:

```bash
java -jar app.jar
```

Stdout:

```text
version 21: B
```

Because the runtime is Java 24, it chooses versioned class **21**, rather than versioned class **17** or root **11**. This also illustrates **falling back to the highest N not exceeding the runtime** when the JAR has no version-24 entry.

On the same OpenJDK 24 installation, you can pass **diagnostic runtime properties** to observe the resolver capped at a lower maximum version:

```bash
java -Djdk.util.jar.version=17 -jar app.jar
java -Djdk.util.jar.version=11 -jar app.jar
java -Djdk.util.jar.enableMultiRelease=false -jar app.jar
```

Observed output **in exact order for all three commands** on OpenJDK 24:

```text
version 17: 2a
base: Java 11+
base: Java 11+
```

Explanation:

- `jdk.util.jar.version=17` caps the effective maximum version considered by this JDK's MRJAR resolver at 17, selecting the version-17 class.
- `jdk.util.jar.version=11` causes JDK 24's runtime to resolve entries as if capped at 11; since our JAR has no version-11 overlay, it picks the base class.
- `jdk.util.jar.enableMultiRelease=false` disables multi-release resolution on JDK runtimes supporting this diagnostic property.

**Critical warning:** these `-Djdk.util.jar.*` flags are **diagnostic properties of the running JDK**. They **do not** turn OpenJDK 24 into real Java 11 or 17, and **do not** downgrade runtime APIs, the bytecode verifier, TLS providers, GC, or the module graph of an older target JDK. Succeeding with `-Djdk.util.jar.version=11` **does not prove** the app runs on a genuine Java 11 process. To establish compatibility, execute the JAR on **every real JDK** in your support matrix.

Also note that `-D...` flags must reach `java` as single intact arguments in some shells. On **Windows PowerShell**, if shell parsing splits dots or equals signs unexpectedly, wrap the entire option in single quotes, e.g., `java '-Djdk.util.jar.version=17' -jar app.jar`.

## 11. Mandatory Testing on Real Target JDKs

Use a CI matrix or independently installed JDKs. For this example, targets are **11, 17, and 21**, plus the newest runtime your product targets (such as 24/25 per policy) to catch future behavior changes early.

| JDK **Actually Launching the Process** | Command | Expected Output |
| --- | --- | --- |
| Java 11 | `java -jar app.jar` using JDK 11's `java` | `base: Java 11+` |
| Java 17 | `java -jar app.jar` using JDK 17's `java` | `version 17: 2a` |
| Java 21 | `java -jar app.jar` using JDK 21's `java` | `version 21: B` |
| Java 24 | `java -jar app.jar` using JDK 24's `java` | `version 21: B` |

For the Java 11/17/21 rows, **the outputs shown are expected from MRJAR rules and compiled code**, rather than local execution logs if those three JDKs are absent on the local machine. The Java 24 row was executed and verified directly.

Sample **Bash** commands when JDKs are installed and pointed to by `JDK11_HOME`, `JDK17_HOME`, and `JDK21_HOME`:

```bash
"$JDK11_HOME/bin/java" -version
"$JDK11_HOME/bin/java" -jar app.jar

"$JDK17_HOME/bin/java" -version
"$JDK17_HOME/bin/java" -jar app.jar

"$JDK21_HOME/bin/java" -version
"$JDK21_HOME/bin/java" -jar app.jar
```

Equivalent **PowerShell** commands when those environment variables are set:

```powershell
& "$env:JDK11_HOME\bin\java.exe" -version
& "$env:JDK11_HOME\bin\java.exe" -jar app.jar

& "$env:JDK17_HOME\bin\java.exe" -version
& "$env:JDK17_HOME\bin\java.exe" -jar app.jar

& "$env:JDK21_HOME\bin\java.exe" -version
& "$env:JDK21_HOME\bin\java.exe" -jar app.jar
```

Always check `java -version` / `java --version` (depending on JDK version) on the **exact executable** prior to testing instead of trusting `JAVA_HOME` or whichever `java` appears first on `PATH`. In CI containers, pin runtime images by version and vendor and execute **the exact single built artifact** across all of them.

Test categories should include:

1. **Smoke test:** run `java -jar app.jar` and assert stdout and exit status for each release.
2. **Unit/contract tests:** verify every variant's public API fulfills the documented behavior, not just differing sample strings.
3. **Dependency tests:** exercise classpath/module-path resolution and matching dependency versions on each JDK.
4. **Integration tests:** embed the JAR in a realistic consuming app, including custom class loaders, `ServiceLoader`, or framework packaging if used.
5. **Negative tests:** verify that malformed artifacts missing `Multi-Release: true` or holding higher bytecode inside lower `N` directories fail pre-release checks.
6. **Matrix maintenance:** cover every LTS release supported by your organization plus upcoming upgrade targets; document explicitly when dropping older releases.

## 12. Why `javac --release` Alone Does Not Prove Compatibility

`--release N` governs **language syntax, bytecode target, and standard Java APIs visible at compile time**. It does **not** execute code on JVM `N`, verify third-party library compatibility with `N`, exercise TLS/OS configuration, or catch APIs invoked via reflection at runtime.

Invalid example:

```text
javac --release 21 -d build/base ...
             ↑
root JAR executed on Java 11
             ↓
Java 11 encounters class major 65 it cannot read → UnsupportedClassVersionError
```

Another example: a root class compiles under `--release 11`, yet calls a third-party dependency compiled for Java 21 or reflectively looks up `List.reversed` on Java 11. The compiler cannot detect every dynamic linkage issue; only runtime testing catches it.

Likewise, a Java 17 variant might pass on Java 24 yet crash on Java 17 if it accidentally pulls in a Java 21 API via reflection or a transitive dependency. Always test each variant on its **lowest target release**.

Structure verification into two layers:

- **Static/build checks:** `javac --release N`, `jar --validate`, `jdeps --multi-release N`, bytecode major-version verification, and API consistency checks.
- **Runtime/integration checks:** launch the actual target JVM for each supported version, exercise variant-specific code paths, run contract tests, and validate dependencies.

Never substitute `jdk.util.jar.version` for the second layer; that property only inspects entry selection within the active JDK.

## 13. Inspecting with `jdeps`, `javap`, and the Manifest

### 13.1. Per-release dependency analysis

`jdeps` supports **`--multi-release version`**, where `version` is `base` or an integer 9 or higher, analyzing MRJAR classes from the perspective of that release.

Examples run on OpenJDK 24:

```bash
jdeps --multi-release base --summary app.jar
jdeps --multi-release 21 --summary app.jar
```

For our compact artifact, both commands print:

```text
app.jar -> java.base
```

Because both `HexFormat` and `List` live in `java.base`, the module-level summary looks **identical** despite different implementations. Do not assume `jdeps --summary` validates every API shift: pass `--verbose:class` or disassemble bytecode to audit release compatibility in detail.

When analyzing real project JARs with external dependencies, supply the necessary classpath or module path to `jdeps` so missing external libraries are not misread as missing JDK APIs.

### 13.2. Checking class-file major versions

Inspect compiled class headers:

```bash
javap -verbose build/base/demo/Greeting.class
javap -verbose build/v17/demo/Greeting.class
javap -verbose build/v21/demo/Greeting.class
```

Locate the `major version` line; it must be **55**, **61**, and **65** respectively in this lab. Merely renaming a directory to `META-INF/versions/17` never converts Java 21 bytecode into Java 17 bytecode.

### 13.3. Checking the manifest

The JAR manifest must contain:

```text
Manifest-Version: 1.0
Main-Class: demo.Main
Multi-Release: true
```

In a non-executable library JAR, `Main-Class` is optional. **`Multi-Release: true` is the signal enabling MRJAR resolution**, placed in the main section of `META-INF/MANIFEST.MF`. Hand-crafted `MANIFEST.MF` files must obey manifest header and blank-line formatting rules; the least error-prone workflow is letting `jar --release` or an MRJAR-aware build plugin generate it, then **inspecting the final artifact**.

If another packaging tool writes a custom manifest without `Multi-Release`, Java runtimes load the base classes even when `versions/*` entries physically exist inside the archive. That is why `jar --list` and `java -jar` serve as **two distinct checks**.

## 14. Cross-Release API Contracts and Specification Limits

The JAR File Specification requires the public/protected API of any class with versioned variants to **stay consistent** across releases. Preserve identical:

- Fully qualified class names and API-significant modifiers.
- Exposed `public`/`protected` constructors.
- Names, parameter types, return types, and visibility of `public`/`protected` methods.
- `public`/`protected` fields and their types.
- Implemented interfaces and public types expected by callers; behavior must honor the same business contract.

**What not to do:** `demo.Greeting` in the baseline declares `public static String text()`, while version 21 declares `public static List<String> text()`. Code compiled against the baseline fails to link the old method descriptor on version 21 and throws `NoSuchMethodError`.

In our lab, all three versions declare `public static String text()`, so callers compile cleanly against the **baseline** and execute seamlessly on newer runtimes picking higher variants. Only the returned text varies to prove which class loaded. In production libraries, **business semantics must remain consistent**, never shifting behavior merely to showcase a newer API.

`jar --validate` checks structural validity and basic API consistency, yet **cannot replace** binary-compatibility suites, reflection checks, serialization tests, or behavioral contract tests. For publicly distributed libraries, add dedicated binary/API compatibility checks in CI.

Note on **packages**: keep versioned classes in matching package paths, and avoid introducing brand-new public classes in higher overlays absent from the baseline public API. The safest rule of thumb is replacing only **implementations** of existing classes.

Note on **resources**: MRJARs can include versioned resources, though special `META-INF` entries (such as service provider configurations) follow specific rules; **do not** place `META-INF/services/...` inside `META-INF/versions/N/META-INF/services/...` expecting `ServiceLoader` to pick them up automatically. Verify service configurations and module metadata against the JAR specification.

## 15. Modular JARs, Classpath, Module Path, and Build Tools

MRJAR and **modular JAR** are orthogonal features that can be combined without being identical:

- MRJAR: selects class/resource variants matching the **active runtime version**.
- Modular JAR: declares module boundaries via `module-info.class` under the Java Platform Module System.
- An MRJAR **without** a module descriptor placed on the module path acts as an automatic module per JPMS rules.
- A project supporting a pre-Java 9 baseline while shipping a module descriptor for newer releases can place `module-info.class` in the appropriate versioned directory; this is an advanced case requiring close review of the module/MRJAR specifications. With a Java 11 baseline like our example, that complexity is **unnecessary**.

This sample packages a **classpath JAR launched with `java -jar`**, without `module-info.java`. If your project runs on the module path, add `java --module-path ... --module ...` tests matching your module name and main class; never assume classpath tests verify module readability, `exports`, or `opens`.

In production, Java libraries are normally built with Maven or Gradle, requiring:

1. **Separate source sets** for the baseline and each variant so identical class names never overwrite one another in one output folder.
2. Compilers/toolchains targeting each release via `--release N`.
3. Packaging steps placing baseline output at the archive root and variants under `META-INF/versions/N`.
4. `Multi-Release: true` set in the manifest.
5. Consistency validation (`jar --validate` or plugin checks) executed on the **final artifact**.
6. A CI matrix running **the exact built artifact** across every target JDK.

Current Maven Compiler Plugin releases document **multi-release output** and per-execution configuration; Maven JAR Plugin supports manifest entries and modern versions can auto-detect multi-release layouts. Match exact configuration options to the pinned plugin version in your project rather than copying flags from older plugin versions. Gradle follows the same principle: configure per-release compilation tasks/toolchains, place outputs into the matching archive paths, and set manifest attributes explicitly.

**Adding `Multi-Release: true` alone never compiles versioned variants automatically.** Manifest metadata and multi-release compilation are separate build responsibilities.

## 16. Recommended Pre-Release CI Checklist

| Stage | Evidence to Collect |
| --- | --- |
| Support scope | Explicit list of baseline and overlay JDKs (e.g., 11/17/21). |
| Baseline compile | `javac --release 11` succeeds with zero references to Java 17/21 APIs. |
| 17/21 compile | `javac --release 17` and `--release 21` succeed using compatible toolchains. |
| Build | JAR contains root classes plus versioned 17/21 entries under matching package paths. |
| Manifest | `Multi-Release: true` present; `Main-Class` accurate if executable. |
| Validate | `jar --validate --file app.jar` exits 0; warnings/errors handled per policy. |
| Dependencies | `jdeps --multi-release base/17/21` run with required classpath/module path. |
| API contract | Public/protected signatures compatible; binary/API compatibility verified. |
| Real JDK 11 | `java -jar app.jar` and unit tests pass on real JDK 11, selecting baseline. |
| Real JDK 17 | Exact same artifact runs on real JDK 17, selecting version 17. |
| Real JDK 21 | Exact same artifact runs on real JDK 21, selecting version 21. |
| Newer JDK | Tested on expected deployment runtime, verifying fallback and integration. |
| Reporting | Archive artifact hashes, build JDK, matrix results, and plugin/dependency versions. |

In CI, **build once and test that identical JAR** across multiple JDKs. Rebuilding separately on each JDK and comparing outputs no longer tests the portability of **one** MRJAR artifact.

Beyond comparing stdout, verify **exit codes**, stderr output, secondary outputs, full test suites, and areas missed by basic smoke tests: reflection, serialization, service loading, checksums, resource lookups, and code paths active only on newer runtimes.

## 17. Common Errors and Troubleshooting

| Symptom | Explanation / Fix |
| --- | --- |
| Always runs root code even on JDK 21 | Missing `Multi-Release: true`; wrong versioned path; running stale JAR; or MRJAR support disabled. |
| `UnsupportedClassVersionError` on older JDK | Root or versioned class contains bytecode compiled for a release higher than the JDK or directory `N`; verify `javac --release`, major versions, and packaging. |
| `NoSuchMethodError` calling variant class | Public API mismatch between baseline and overlay; inspect method signatures and binary contract. |
| `jar --validate` reports inconsistent API | Variants have differing public/protected signatures; align the shared API and rebuild all variants. |
| Packaged from multiple folders yet only one `Greeting.class` exists | Classes overwrote each other in a shared output directory prior to packaging. |
| Fails on JDK 11 despite passing `--release 11` | Incompatible dependency, reflection, native library, or runtime config; run tests on genuine JDK 11. |
| Passing `java -Djdk.util.jar.version=11` on JDK 24 mistaken for testing JDK 11 | Invalid: only tests entry selection, not the genuine Java 11 runtime. |
| `jdeps` prints identical `java.base` for base and 21 | Both APIs belong to `java.base`; run deeper inspection and runtime tests. |
| Service resources fail to load as expected | Misapplied `META-INF` rules or custom resource loader unaware of MRJAR conventions. |
| Versioned class package path mismatches root | Override path lookup misses the class; check `jar --list` and binary class names. |
| Maven/Gradle builds, artifact is not an MRJAR | Check output layout, manifest attributes, toolchain, CI, and plugin configuration. |
| Launching from IDE differs from `java -jar` | IDE executes `build/classes` directly rather than the JAR; MRJAR resolution applies when loading from a JAR with a valid manifest. |
| Tests fail on newer JDK after adding overlay | Overlay likely uses APIs beyond its target release, alters contract behavior, or breaks dependencies; test versions `N-1`, `N`, and `N+1`. |

## 18. Self-Check Knowledge Quiz

**Question 1.** A JAR has a Java 11 baseline plus 17 and 21 variants. On Java 19, which `demo.Greeting` class is loaded? **Variant 17**: 21 exceeds 19 and is skipped, making 17 the highest matching version.

**Question 2.** Why can code inside `META-INF/versions/21` still fail on Java 21? **Possibly** because bytecode was compiled for Java 24, an API inside the class doesn't exist in 21, a dependency is missing, or the API broke baseline compatibility. Naming the directory correctly is not enough by itself.

**Question 3.** Can you claim a JAR supports Java 11 after running `java -Djdk.util.jar.version=11 -jar app.jar` on JDK 24? **No**. You must execute that exact JAR on a real Java 11 runtime.

**Question 4.** If a project sets Java 21 as its baseline and drops Java 11/17 support, is an MRJAR still necessary? **Not necessarily**: a standard single-version JAR compiled for Java 21 is simpler and usually preferable.

**Question 5.** Does a passing `jar --validate` guarantee the full application contract is compatible across all three releases? **No**. It validates structure and basic API consistency within tool limits; you still need binary-compatibility checks and integration tests on every target runtime.

## Applicable Official Documentation and Guides

- OpenJDK — [JEP 238: Multi-Release JAR Files](https://openjdk.org/jeps/238): design rationale, class selection scope, and MRJAR requirements since Java 9.
- Oracle Java SE 25 — [JAR File Specification — Multi-release JAR files](https://docs.oracle.com/en/java/javase/25/docs/specs/jar/jar.html): `Multi-Release: true`, `META-INF/versions/N`, API consistency, resources, and module descriptors.
- Oracle Java SE 25 — [`jar` command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html): `--release`, `--main-class`, `--list`, and `--validate`.
- Oracle Java SE 26 — [`jdeps` command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html): `--multi-release base|N` and dependency analysis.
- Oracle Java SE 25 — [`java.util.jar.JarFile`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/jar/JarFile.html): runtime version configuration and versioned JAR entry behavior.
- Apache Maven — [Guide to Multi-Release JARs](https://maven.apache.org/guides/mini/guide-multi-release-jars.html): MRJAR build guide and Maven plugin considerations.

**Key takeaway:** An MRJAR is **a single JAR** holding a baseline implementation alongside versioned bytecode overlays under `META-INF/versions/N`, enabled by `Multi-Release: true`. Since Java 9, runtimes choose the highest matching variant not exceeding the active JDK version. To ship safely, compile **each release separately**, preserve a **consistent public API**, run `jar --validate`, inspect dependencies, and always **execute the exact JAR on every real target JDK**.