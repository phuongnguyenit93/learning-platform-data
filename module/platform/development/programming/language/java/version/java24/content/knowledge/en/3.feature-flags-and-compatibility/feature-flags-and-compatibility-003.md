# Reading Preview, Deprecation, and Internal API Warnings with `javac -Xlint`

> **Chapter:** Feature Flags and Compatibility — **JAVA_VERSION_JAVA24**  
> **Context:** Java 24 introduces standard APIs such as **Stream Gatherers** and **Class-File API**, alongside preview APIs/syntax, incubator mechanisms, and JVM changes. When choosing technologies, testing, and upgrading, you must read each warning category properly instead of treating all warnings as the same kind of error.  
> **Information cutoff:** November 29, 2026. Examples tied to **JDK 24** illustrate how to analyze code requiring compatibility with that release; when building new applications, use the documentation and toolchain of the **actual deployment JDK** (JDK 25+ standardized several JDK 24 preview features). Do not treat temporary configuration on an older release as a long-term solution.

## 1. What Is a Java Warning Telling You?

`javac` is the Java compiler. When it detects valid code that carries compatibility, maintainability, or safety risks, it may emit a **warning**. Normally, warnings do not prevent `.class` generation if compilation encounters no errors; configuring `-Werror` can force compilation to fail when warnings occur. You should distinguish these message levels:

| Message Form | Meaning | Appropriate Action |
|---|---|---|
| `Note: ... Recompile with -Xlint:...` | The compiler briefly notes a category of issues that can be inspected in detail. | Recompile with the specified `-Xlint` key to locate the line and API. |
| `warning: [key] ...` | Code still compiles, but an issue belonging to category `key` was detected. | Inspect the location, warning source, affected feature/API, and impact. |
| `error: ...` | Invalid compilation condition: e.g., using preview without enabling it, accessing an unexported package, or calling an API absent in the target release. | Fix the code or configuration; `-Xlint` does not turn errors into runnable code. |
| `WARNING: ...` from `java` at runtime | Warning emitted by the runtime/JVM, often involving native access, `sun.misc.Unsafe`, or restricted mechanisms. | Check runtime configuration and eliminate dependencies on unsupported APIs; `javac -Xlint` does not replace runtime testing. |

A compilation message typically looks like this (exact text and line numbers vary by JDK version):

```text
Example.java:12: warning: [deprecation] oldCall() in Api has been deprecated
        Api.oldCall();
           ^
1 warning
```

Read in order: **file/line** causing the diagnostic → **`[deprecation]`** is the lint category → **specific API** and cause → **migration path** to a supported API. When the issue originates in a third-party library, identify who owns that code or artifact before changing anything.

## 2. How to Enable and Control `-Xlint`

Run the following commands using the JDK selected for the project:

```bash
java --version
javac --version
javac --help-lint
```

`--help-lint` displays the lint keys supported by **that exact current `javac` version**. This matters when CI, IDEs, and developer machines use different JDKs.

| Command | Effect |
|---|---|
| `javac Example.java` | Compiles with default warnings; some warning categories are shown only as a summary note. |
| `javac -Xlint Example.java` | Enables all recommended lint warnings in the current JDK. |
| `javac -Xlint:all Example.java` | Explicitly enables all lint categories; commonly used during project quality audits. |
| `javac -Xlint:deprecation,removal,preview Example.java` | Targets the key categories when upgrading JDK versions. |
| `javac -Xlint:all,-serial Example.java` | Enables everything except `serial`, useful for phased cleanup; disabling any category requires a specific rationale. |
| `javac -Xdiags:verbose -Xlint:all Example.java` | Prints more detailed diagnostics to trace hard-to-diagnose errors. |
| `javac -Xlint:all -Werror Example.java` | Turns any remaining emitted compiler warning into a build error. |

**Syntax note:** keys in a list are comma-separated with **no spaces** inside `-Xlint:deprecation,removal,preview`. You can use `-Xlint:-deprecation` to disable a single category; this only suppresses the diagnostic message, not the underlying risk. The `-deprecation` option is shorthand for `-Xlint:deprecation`.

For stable code compatible with Java 24, compiling with a sufficiently recent JDK can explicitly lock the target API level:

```bash
javac --release 24 -Xlint:all MyService.java
```

`--release 24` checks the syntax, bytecode, and API surface provided at release 24, preventing accidental calls to APIs only available in newer releases. This is a **compile-time** check and does not replace testing on the target JVM/distribution. When a product moves to Java 25 or 27, change `--release` to the actual baseline and test on the corresponding runtime.

## 3. Lint Keys You Must Know When Upgrading JDKs

| `-Xlint:<key>` | What Category of Warning? | How to Interpret and Handle |
|---|---|---|
| `preview` | Uses preview syntax/API of the release being compiled. | Check `--enable-preview`, JEP lifecycle, API changes in newer releases, and product policy on previews. |
| `deprecation` | Uses an element annotated with `@Deprecated`, **not** marked `forRemoval=true`. | Identify the replacement API and plan migration; do not infer a specific removal date. |
| `removal` | Uses an API annotated with `@Deprecated(forRemoval=true)`. | Higher priority because removal is intended; check release notes and actual removal version. |
| `dep-ann` | Has a `@deprecated` Javadoc tag but is missing the `@Deprecated` annotation. | Fix the API declaration you maintain; this is **different** from calling a deprecated API. |
| `incubating` | Uses a JDK incubator module. | Confirm the module exists on the target runtime JDK, and manage `--add-modules` and API versions. |
| `restricted` | Calls a method marked restricted, such as controlled native access operations. | Review why native access is used, module permissions, and runtime warnings; do not just silence the lint. |
| `module`, `exports`, `opens` | Java Platform Module System (JPMS) boundary issues. | Inspect `module-info.java`, readable modules, and package exports/opens; this does not mean a single key catches all internal APIs. |
| `unchecked`, `rawtypes` | Unchecked generic conversions or raw type usage. | Fix type safety and test with data; especially helpful when upgrading libraries. |
| `options`, `path` | Compiler option issues or problematic classpath/module path entries. | Fix the build command or environment; usually configuration debt rather than business logic bugs. |

Beyond the keys above, `javac --help-lint` lists additional categories such as `processing`, `overrides`, `this-escape`, and `serial`. During upgrades, you can start with migration-related keys and then run `-Xlint:all` for a broader picture.

> **Three common misconceptions:** `-Xlint:preview` **does not enable** preview features; `-Xlint:deprecation` **does not separately highlight** `forRemoval=true` warnings; and **there is no** standard `-Xlint:internal` key that catches all internal APIs. Auditing internal APIs requires checking JPMS, classpath, and additionally running `jdeps`.

## 4. Reading `preview` Warnings: Unfinalized Features of the Target JDK

### 4.1. Separating Permission to Use from Diagnostics

A preview feature is released for feedback and may still change. To **compile code using preview features on JDK 24 itself**, you need `--enable-preview` combined with `--release 24` (or `-source 24`). To **run classes compiled with preview**, use `java --enable-preview` on a compatible JVM of the **same version**:

```bash
# Use JDK 24 only when practicing JDK 24 previews
javac --enable-preview --release 24 -Xlint:preview Preview24.java
java --enable-preview Preview24
```

**Example `Preview24.java`:** `ScopedValue` was in *Fourth Preview* in JDK 24 and became a **standard API in JDK 25** (JEP 506). Thus this example illustrates how to read warnings in JDK 24 while also pointing out an upgrade path that remains relevant today.

```java
public class Preview24 {
    private static final ScopedValue<String> REQUEST_ID = ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-42")
                .run(() -> System.out.println(REQUEST_ID.get()));
    }
}
```

With JDK 24, `-Xlint:preview` pinpoints where the preview API is referenced instead of only printing `Note: ... uses preview features`. Some diagnostics may be compiler warnings or notes depending on how the feature is used. If you omit `--enable-preview` while the code actually uses a preview feature, you may get a **compile error** instead of a warning.

**Update note:** On **JDK 25+**, `ScopedValue` is standard; code using the standard API does not need preview enabled just for `ScopedValue`. Conversely, **Structured Concurrency** and **Primitive Types in Patterns/`switch`** remain in preview in JDK 27, so when testing them on JDK 27 you must use **JDK 27 syntax/APIs**, rather than copying JDK 24 preview examples. `--enable-preview` only enables previews of **the compiler's current release**, not a flag for arbitrary older previews.

### 4.2. A Concrete Example with an Incubator Module

`Stream Gatherers` and `Class-File API` are **standard as of JDK 24**, requiring no preview flag. The `Vector API` is different: in JDK 24 it resides in the incubator module `jdk.incubator.vector`, and it is still incubating in JDK 27.

```bash
# With VectorDemo.java importing jdk.incubator.vector.*
javac --add-modules jdk.incubator.vector -Xlint:incubating VectorDemo.java
java --add-modules jdk.incubator.vector VectorDemo
```

`--add-modules` brings the incubator module into compile/runtime scope; `-Xlint:incubating` helps identify unstable dependencies. Do not substitute `--enable-preview` for `--add-modules`: the two mechanisms serve different purposes.

## 5. Reading `deprecation` and `removal` Warnings

### 5.1. Two Different Risk Levels

The `@Deprecated` annotation supports the following attributes:

- `since`: the version in which the author declared the element deprecated. For example, `since="24"` is metadata, **not** an automatic API removal date.
- `forRemoval=false` (default): the API is discouraged for new code, but no removal intent has been announced via this annotation.
- `forRemoval=true`: the API is marked **deprecated for removal**; you must still check the specific release to know whether it has already been removed.

`javac -Xlint:removal` is **enabled by default** in JDK 24. Consequently, you may see removal warnings even without passing `-Xlint`; ordinary deprecation normally shows only a summary note unless `-Xlint:deprecation` is enabled.

### 5.2. Reproducible Example Using a Custom API

Create `DeprecationDemo.java`:

```java
class AccountApi {
    @Deprecated(since = "24")
    static String oldLabel() {
        return "old";
    }

    @Deprecated(since = "24", forRemoval = true)
    static String retiringLabel() {
        return "retiring";
    }

    static String label() {
        return "current";
    }
}

public class DeprecationDemo {
    public static void main(String[] args) {
        System.out.println(AccountApi.oldLabel());
        System.out.println(AccountApi.retiringLabel());
    }
}
```

Compile:

```bash
javac -Xlint:deprecation,removal DeprecationDemo.java
```

Sample output, abbreviated:

```text
DeprecationDemo.java:...: warning: [deprecation] oldLabel() in AccountApi has been deprecated
DeprecationDemo.java:...: warning: [removal] retiringLabel() in AccountApi has been deprecated and marked for removal
2 warnings
```

The fix in this example is to replace the old calls with `AccountApi.label()` and recompile. In real projects, consult API documentation, `@deprecated` tags, or release notes to verify whether the **replacement is behaviorally equivalent**; do not swap mechanically when serialization, security, or data structures are involved.

**Do not equate deprecated with removed:** an API can remain functional for many releases after being deprecated; conversely, once **removed**, `-Xlint:-removal` cannot bring back a class/method that no longer exists.

### 5.3. Should You Use `@SuppressWarnings`?

If you are maintaining a transition adapter with a migration deadline and tests in place, you can scope suppression to a single method:

```java
class LegacyBridge {
    @SuppressWarnings("deprecation")
    static String readOldFormat() {
        return AccountApi.oldLabel();
    }
}
```

This example only silences `deprecation` warnings within the annotated scope. `removal` is a **separate category**; `@SuppressWarnings("removal")` exists, but should only be used with strict justification. Suppression does not improve the API, does not make the program compatible with a JDK that removed the element, and does not prevent JVM runtime warnings. When working with a new vendor/JDK, review valid keys via `javac --help-lint`.

## 6. Internal APIs: Why `-Xlint` Alone Is Not Enough

### 6.1. Distinguishing Standard APIs, Public JDK APIs, and Internal APIs

For instance, there are **standard APIs** such as `java.lang.classfile` (the Class-File API standardized in JDK 24), **documented public JDK APIs** outside the Java SE specification, and **internal APIs with no compatibility guarantee** such as certain `jdk.internal.*` or `sun.*` packages. Do not identify internal APIs solely by a `com.sun` prefix: you must check **which module exports the package, the API documentation, and support commitments**.

Illustrative code **that should not go into production**:

```java
// InternalDemo.java — example solely to observe JPMS errors
import sun.security.x509.X500Name;

public class InternalDemo {
    X500Name internalCertificateName;
}
```

```bash
javac --release 24 -Xlint:all InternalDemo.java
```

On a JPMS-enabled JDK such as JDK 24, this is typically rejected with a message like `package sun.security.x509 is not visible` because the `java.base` module **does not export** that package to application code. This is a **module access error**, not a `[deprecation]` warning that enabling more lint flags can fix.

The `--add-exports java.base/sun.security.x509=ALL-UNNAMED` option can be used when **diagnosing legacy code dependencies**, but it temporarily punches through encapsulation rather than making the package a stable API. Furthermore, when using `--release` for a modular JDK, `javac` disallows `--add-exports` to open additional system packages. **Prefer public APIs** such as `java.security.cert` for X.509 certificates.

Similarly, avoid depending on `com.sun.tools.javac.*` to parse syntax or bytecode: these javac implementation packages are internal. Use the Java Compiler API (`javax.tools`) or the Class-File API (`java.lang.classfile`) as appropriate.

### 6.2. Using `jdeps` to Detect Links to JDK Internals

`jdeps` analyzes **compiled bytecode**. Once you have an artifact:

```bash
# Example: inspect a built application JAR
jdeps --jdk-internals application.jar
```

For multi-release JARs, select the class version to inspect:

```bash
jdeps --multi-release 24 --jdk-internals application.jar
```

The output can pinpoint which classes depend on JDK internal APIs and suggest known replacements. If third-party libraries are present, supply the required classpath/module path to resolve dependencies. `jdeps` cannot see all string-based reflection, dynamically generated code, native code, or every runtime code path; hence **no findings** does not guarantee the application uses zero internals.

`jdeprscan` provides another angle: scanning classes/JARs for usage of **deprecated Java SE APIs**:

```bash
jdeprscan application.jar
jdeprscan --for-removal application.jar
```

`jdeprscan` only covers deprecated APIs defined by **Java SE** and needs a sufficient classpath to analyze; it **does not check** deprecations from third-party libraries and does not replace `jdeps --jdk-internals`. To see warnings for `@Deprecated` APIs defined by third-party libraries themselves, compile the corresponding source with `-Xlint:deprecation,removal`.

### 6.3. Distinguishing `javac` Warnings from `java` Warnings

JDK 24 has two changes easily mistaken for the same lint warning:

| Source | Symptom | Tool to Read / Resolve |
|---|---|---|
| **JEP 498 — `sun.misc.Unsafe`** | When an application **calls the affected memory-access methods**, the JVM emits a runtime warning (default in JDK 24), because these unsupported methods are marked for removal. | Use runtime testing, `jdeps`, and monitor dependent libraries; gradually replace with `VarHandle` or the Foreign Function & Memory API as appropriate. |
| **JEP 472 — JNI/FFM native access** | Loading/linking native libraries or calling restricted methods may emit runtime warnings for modules not granted permission. | Audit JNI/FFM; grant `--enable-native-access` only to required modules and test against the current JDK's policy. |
| **`-Xlint:restricted`** | **Compile-time** diagnostic about calling restricted methods. | Inspect the specific API/caller and native integration design, and still inspect runtime logs afterward. |

In **JDK 24–27**, `--illegal-native-access=warn` remains the default mode for unauthorized native access; future releases may change the default to `deny`. You can proactively test in staging with:

```bash
# Test compatibility before deny mode becomes the default
java --illegal-native-access=deny -jar application.jar
```

If the application genuinely needs JNI/FFM, grant permission selectively using `--enable-native-access=module.name` (replacing `module.name` with the real module) and document operational requirements. For pure classpath applications, `ALL-UNNAMED` exists, but it grants broad permission to all unnamed-module code; consider moving libraries needing native access onto the module path to narrow the scope. **Never use warning-suppression flags as a substitute for migrating off internal APIs.**

## 7. Combining Lint with Testing When Upgrading to Java 24

### 7.1. Iterative Verification Workflow

1. **Verify tooling**: record `java --version`, `javac --version`, vendor, and JDK version in CI/IDEs. For new applications, choose a JDK still supported by its vendor; Java 24 is a **non-LTS** release milestone, so do not keep an unpatched JDK solely to run old previews.
2. **Classify sources**: main code, generated code, annotation processors, bytecode instrumentation, JAR libraries, and native dependencies. Do not attribute all dependency warnings to the application development team.
3. **Enable targeted lint**: start with `preview,deprecation,removal,incubating,restricted,unchecked`; run `-Xlint:all` to uncover additional technical debt.
4. **Prioritize**: compile errors and already-removed APIs → fix first; `removal`/internal/restricted → high priority; preview/incubator → decide risk acceptance per version; ordinary deprecation → schedule a roadmap.
5. **Inspect binary artifacts**: run `jdeps --jdk-internals` and `jdeprscan` on JARs and inspect the build tool's dependency tree; warnings may originate from bytecode outside your own source tree.
6. **Run on the target JDK**: test business logic, migration, serialization, native access, stderr logs, and startup behavior. Lint cannot replace runtime verification.
7. **Guard future upgrades**: add compiler flags to Maven/Gradle or shared CI configs and record warning baselines; only use `-Werror` once the team controls the relevant warnings and has a policy to handle them.

### 7.2. Reference Build Policies

For source code **using only standardized APIs** with a Java 24 baseline:

```bash
javac --release 24 -Xlint:deprecation,removal,preview,incubating,restricted,unchecked MyService.java
```

Once warnings are cleaned up and you want to block regressions:

```bash
javac --release 24 -Xlint:all -Werror MyService.java
```

Both commands illustrate the **Java 24 API level**, used for a real program containing `MyService.java`. When compiling on JDK 25/26/27, `--release 24` only supports **standard Java 24 code**; do not use it to activate old previews. Projects deploying on JDK 25+ should select `--release 25` or the level actually needing support rather than fixing on 24.

For code exploring a preview feature **on JDK 24**, use a separate command:

```bash
javac --enable-preview --release 24 -Xlint:preview Preview24.java
```

Do not arbitrarily put `-Werror` on preview-experimentation branches unless policy defines how preview warnings are handled. Do not suppress every warning just for a "green build", as that hides compatibility debt.

### 7.3. Quick Diagnostic Table

| Message Encountered | What to Check First | Direction to Resolve |
|---|---|---|
| `Note: Recompile with -Xlint:preview for details` | Which JDK is compiling? Is the JEP preview or standard in that JDK? | Enable `-Xlint:preview` to locate usages; if preview, pass `--enable-preview` with the same release, or upgrade to the standard API if available. |
| `[deprecation]` | What replacement does the API author recommend? Is `forRemoval` set? | Migrate incrementally and test behavior; temporary scoped suppression may be used if governed. |
| `[removal]` | Which version do release notes confirm the API is removed in? | Prioritize removal before switching runtime; do not rely on suppression. |
| `[incubating]` | Do the module and API still exist in the target JDK? | Check `--add-modules` and API version; isolate experimental parts behind an adapter. |
| `[restricted]` or `WARNING: A restricted method...` | Is this a compiler or runtime warning? Which module calls native code? | Inspect runtime logs, restrict native access, and audit dependent libraries. |
| `package ... is not visible` | Which module owns the package? Is it exported? | Prefer standard/public APIs; do not force open internal packages in production. |
| `internal proprietary API` | Are `sun.*` or unsupported implementation APIs being used? | Scan with `jdeps --jdk-internals`, find replacement APIs, and update dependencies. |
| `sun.misc.Unsafe` warning appears only at runtime | Which code path or library calls memory-access methods? | Run runtime tests and update libraries; adopt `VarHandle` or FFM API where appropriate. |
| `-Werror` fails CI | Which new warnings appeared? Did the lint baseline change? | Read all warnings, fix root causes, or adjust policy with justification; do not turn off all lint. |

## 8. Self-Check Exercises

**Exercise 1 — Reading deprecation and removal:** Create `DeprecationDemo.java` from section 5, compile with `javac -Xlint:deprecation,removal`, and note which method each warning points to. Switch the calls to `AccountApi.label()` and verify the warnings disappear.

**Exercise 2 — Distinguishing preview from incubator:** In an isolated JDK 24 environment, test `Preview24.java` with `--enable-preview --release 24 -Xlint:preview`. On JDK 25+, recompile the Scoped Values example as a standard API; contrast with the separate `--add-modules` requirement of the Vector API. Do not run a JDK 24 preview binary on another JDK and treat the result as compatibility evidence.

**Exercise 3 — Finding JDK internals:** Run `jdeps --jdk-internals` on a project-owned JAR, and compare with `jdeprscan --for-removal`. Explain why the two commands report different risk categories and why a negative result still requires testing reflection/native paths.

**Exercise 4 — Improving CI quality:** Choose appropriate lint keys, build a table of `file/owner/warning key/solution/target JDK`, fix verifiable issues, and only then try `-Werror`. Make sure to run runtime tests to catch JNI and `sun.misc.Unsafe` warnings outside `javac`'s scope.

## 9. Key Takeaways for Current JDKs

An effective practical rule is **identifying the source of a warning before deciding how to fix it**:

- **`preview` / `incubating`:** unfinalized features; select the right JDK and flags, and track JEP status. Do not enable preview for Stream Gatherers or Class-File API because they became standard in Java 24.
- **`deprecation` / `removal`:** API lifecycle signals; prioritize migrating off APIs scheduled for removal, without confusing `forRemoval=true` with already removed.
- **Internal APIs and restricted/native:** compatibility and integrity issues at both compile time and runtime. Combine `javac`, `jdeps`, `jdeprscan`, and runtime tests, avoiding reliance on obsolete internal code.

These warnings are especially valuable when upgrading Java 24 services that use virtual threads, AOT, bytecode libraries, Stream Gatherers, or post-quantum cryptographic algorithms: warnings highlight **where API/configuration risks lie**, while business correctness, performance, and security must still be verified through dedicated testing.

## 10. Official References

1. [Oracle JDK 24 — The `javac` Command: `-Xlint`, `--help-lint`, `--release`, `-Werror`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html).
2. [Oracle JDK 27 — The `javac` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — compare the lint catalog on newer JDKs.
3. [Oracle JDK 24 — Notifications and Warnings](https://docs.oracle.com/en/java/javase/24/core/notifications-and-warnings.html) — distinguishing deprecation from removal.
4. [Oracle JDK 24 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html).
5. [Oracle JDK 27 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html).
6. [Oracle JDK 24 — The `jdeps` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html) — `--jdk-internals`.
7. [Oracle JDK 24 — The `jdeprscan` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeprscan.html).
8. [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — JEP 472 and JEP 498.
9. [Oracle JDK 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html) and [Oracle JDK 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).
10. [OpenJDK — JDK 24](https://openjdk.org/projects/jdk/24/), [JEP 506 — Scoped Values](https://openjdk.org/jeps/506), [JEP 489 — Vector API](https://openjdk.org/jeps/489), [JEP 498 — Unsafe warnings](https://openjdk.org/jeps/498).

> **Verification boundary:** Example commands must be run with the JDK, project, and dependencies matching your situation. This content explains each feature's status as of JDK 24 to support upgrades while prioritizing APIs and behaviors valid through November 2026; the target JDK's documentation is always the authoritative source for CLI flags and compatibility.
