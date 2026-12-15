# Looking Up Still-Supported APIs and Options on Your Current JDK

## 1. Goals and Principles

When learning capabilities introduced in Java 10, what matters in real-world projects is knowing **whether an API or option works with your exact JDK, runtime, and deployment platform**. Do not treat Java 10 as your default runtime target simply because the learning module is named “Java 10.” For example, local variable type inference with `var` and `List.copyOf(...)` were introduced in Java 10 and remain useful knowledge on modern JDKs.

After this lesson, you will be able to:
- Identify which `java` and `javac` binaries are actually being invoked, even when multiple JDKs are installed.
- Look up the right version of Javadoc to check signatures, `Since`, deprecation status, preview status, and the module containing an API.
- Verify command-line options directly against the toolset in use rather than copying flags from mismatched documentation.
- Check compilation compatibility for a target Java release with `javac --release`, then test execution on the target runtime.
- Use JDK tools to detect dependencies on deprecated or internal APIs, while knowing the limits of each tool.

**“Present in the JDK” is different from “suitable for long-term use.”** A component may exist yet be marked deprecated, in preview, not exported outside its module, or specific to one distribution. Whether your vendor continues shipping security patches for a JDK release is a separate question governed by that distribution's support policy.

## 2. Identifying the Exact JDK in Use

Before reading API docs or trying a JVM flag, run:

~~~bash
java --version
javac --version
java --help
javac --help
~~~

- `java --version` shows the runtime/launcher version being invoked. `javac --version` shows the compiler version, which can differ from the runtime.
- `java --help` and `javac --help` list common options for **that exact tool version**. Consult `--help-extra` when looking for extra options, but never assume all extra flags are stable or supported across every vendor.
- On Windows PowerShell, run `Get-Command java,javac` or `where.exe java` and `where.exe javac` to locate executables on `PATH`. On Linux/macOS, you can use `command -v java` and `command -v javac`.
- Check `JAVA_HOME` in your build/IDE/CI configuration. Your shell running one JDK does not prove Gradle, Maven, your IDE, or a container uses the same JDK; verify toolchain settings and build logs in the target environment.

~~~powershell
Get-Command java,javac
$env:JAVA_HOME
~~~

~~~bash
command -v java
command -v javac
printf '%s\n' "$JAVA_HOME"
~~~

You can run `java -XshowSettings:properties -version` to inspect JVM properties such as `java.home` and `java.version`. Output varies by environment, so read it directly rather than relying on copied sample output.

Record at least: the JDK vendor/build, major version, paths to `java`/`javac`, and the Java version your application must run on in production. For example: building on JDK 27 while deploying to Java 17 means **Java 17 is the allowed API and bytecode level**.

## 3. Looking Up APIs in Version-Matched Documentation

Prefer the **official Java SE/JDK API Specification matching the major version in use**, and also inspect the documentation for the lowest runtime version your application must support. For example, the JDK 27 documentation portal: https://docs.oracle.com/en/java/javase/27/docs/api/ . If your environment uses another version, go to that version's portal; do not infer availability just because an API appears on a newer version's page.

When opening a class/method page (such as `java.util.List.copyOf`), check in order:

1. **Module and package:** Does the API belong to `java.base`/`java.util` or another module? Is it a public Java SE API or a JDK-specific API? Does `module-info.java` need a `requires` clause? `java.base` is implicitly read by all modules.
2. **Method signature and preconditions:** Parameter types, return type, overloads, generics, exceptions, `null` acceptance, and notes on thread safety or immutability. Read each method's description, not just the class name.
3. **`Since`:** Determine which release added the API. `Since: 10` on `List.copyOf(Collection)` tells you this API has existed since Java 10; it does not mean every other method on `List` appeared in Java 10.
4. **Lifecycle status:** `Deprecated` signals you should find an alternative; `forRemoval=true` means the API may be removed in a future release, not that it is already gone. Check the `Deprecated API` section and replacement guidance. For preview/incubator/restricted APIs, read the current JDK's usage rules carefully; avoid them in stable code without an explicit engineering decision.
5. **Publicness and portability:** `jdk.internal.*` and non-exported packages are not stable API choices. Never assume an API is supported just because your IDE autocompletes the class name or reflection can access it.

For example, on JDK 27's `List` page, `List.copyOf(Collection)` shows `Since: 10`; the documentation states that the returned list cannot be modified by adding/removing elements, rejects `null` elements, and does not reflect subsequent modifications to the source collection. This is an example of knowledge originating in Java 10 that still applies today.

Direct reference link: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html .

### Never Use the Latest JDK's API Page Alone as Proof of Backward Compatibility

If a method has `Since: 21` on JDK 27 Javadoc, a project supporting Java 17 does not have that method in Java 17's API. Conversely, an API with `Since: 10` still must be checked for deprecation/removal in the **target JDK**: when it appeared and its current status are two separate facts.

API documentation answers “how is the API specified”; compiling at the target release level answers “does my code only use APIs allowed for that target.”

## 4. Using JDK Tools to Inspect APIs Locally

~~~bash
java --list-modules
java --describe-module java.base
javap -public java.util.List
~~~

- `java --list-modules` lists observable modules in that runtime; `java --describe-module java.base` prints the module descriptor, exported packages, and dependencies. A module's existence does not mean every package inside it is publicly accessible.
- `javap -public java.util.List` displays public members from a class/module resolved by the current tool. Very handy for quick signature lookups, though it does not replace Javadoc for `Since`, deprecation, boundary conditions, or compatibility with older Java versions.
- If an API lives in a third-party dependency, read **that dependency's documentation and version**; the JDK API Specification does not establish whether an external library is present or supported.

In modularized applications, also inspect `module-info.java`, `requires`, and `exports`. Do not use `--add-exports` or `--add-opens` as a default workaround to rely on JDK internals: those flags serve compatibility/diagnostic purposes in specific situations and do not turn internal APIs into long-term public contracts.

## 5. Verifying Command Options Instead of Relying on Word-of-Mouth Flags

Different tools accept different options:

| What to check | First place to look | Notes |
| --- | --- | --- |
| Running apps, modules, JVM | `java --help`; `java --help-extra`; Java launcher tool specification | `-X`/`-XX` options can be JVM-specific and change across releases. |
| Compilation and Java target level | `javac --help`; `javac --help-extra` | `--release` accepts only the levels listed by the compiler in use. |
| Dependency analysis | `jdeps --help` | Analyzes compiled bytecode/JARs; requires complete classpath/module path for external dependencies. |
| Scanning deprecated Java SE APIs | `jdeprscan --help` | Checks JDK APIs referenced in compiled files; does not cover deprecated APIs in external libraries. |
| Viewing class signatures | `javap --help` | Output reflects classes found by the current JDK/classpath. |

**Flag verification workflow:** identify which command owns the flag → run `--help` on that command on your machine/CI → read the Tool Specifications page for your exact major version → check Release Notes when upgrading JDKs → test in a production-like environment before putting it into scripts.

Do not confuse `java` (the launcher) with `javac` (the compiler). For example, `--release` is a `javac` option, not a flag to switch the `java` launcher's runtime to another JDK.

For advanced JVM flags, appearing in `--help-extra` is not a stability promise across HotSpot, OpenJ9, and other distributions. Only put flags into operational configs after confirming them in the exact VM's documentation and testing on the deployment version.

## 6. Checking Target Java Compatibility with `javac --release`

Suppose your build machine uses a modern JDK while the application must run on Java 17. You can run:

~~~bash
javac --release 17 JdkLookupDemo.java
java JdkLookupDemo
~~~

The `--release 17` option instructs the compiler to compile using the language rules, bytecode level, and available Java SE/JDK APIs for Java 17 (per the compiler's bundled release data). This is stricter than setting `-source`/`-target` alone because those two flags do not automatically restrict the API surface to the older release. Do not combine `--release` with `-source` or `-target`.

Use `17` in the example only if your machine's `javac --help` confirms it supports that value and it matches your project's target Java version. The release levels a compiler supports are finite and vary by JDK; never assume a modern compiler can target every historical Java version.

**Important:** `--release` constrains compilation; it does **not** create or launch a Java 17 JVM. You still need to run integration/smoke tests on the actual target runtime and dependencies. Which APIs exist in your installed JDK and your vendor's security patch lifecycle are two independent checks.

## 7. Runnable Example: Confirming Two Capabilities Introduced in Java 10

The following example uses `var` (local variable type inference) and `List.copyOf` (creating an unmodifiable list) — both work on JDK 17 and later. Save the file with the exact name **`JdkLookupDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class JdkLookupDemo {
    public static void main(String[] args) {
        var source = new ArrayList<String>();
        source.add("Java");
        source.add("JDK");

        List<String> snapshot = List.copyOf(source);
        source.add("Tooling");

        System.out.println(snapshot);
        System.out.println(source);
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 JdkLookupDemo.java
java JdkLookupDemo
~~~

**Exact stdout:**

~~~text
[Java, JDK]
[Java, JDK, Tooling]
~~~

Explanation:
- `var source` still has static type `ArrayList<String>` inferred by the compiler from the initializer. `var` does not mean dynamic typing and cannot be applied arbitrarily to fields or method return types.
- `List.copyOf(source)` creates an unmodifiable list containing the elements at call time. Adding `"Tooling"` to the source list afterwards does not change `snapshot`.
- Calling `snapshot.add("Other")` throws `UnsupportedOperationException`; `List.copyOf` also rejects `null` elements. There is no need to execute those failing calls to demonstrate this output.
- When checking Javadoc, verify `Since: 10` on `List.copyOf` and the `var` rules against your project target. Then compile with `--release` matching your target and run on the target JVM.

The example requires only standard Java, with no external dependencies. If compiling with `--release 17` on JDK 21, 25, or 27, run on Java 17 or later per project requirements; if your target runtime is older than Java 17, pick the corresponding release and re-verify all APIs.

## 8. Scanning for Deprecated APIs and Dependencies on JDK Internals

During development, the compiler helps detect calls to deprecated APIs:

~~~bash
javac -Xlint:deprecation JdkLookupDemo.java
javac -Xlint:removal JdkLookupDemo.java
~~~

The `JdkLookupDemo` sample uses no deprecated APIs, so no deprecation warnings are expected from those two commands. In real applications with dependencies, compile all relevant modules and inspect build log warnings. `-Xlint:removal` is especially useful for spotting APIs slated for removal.

For built bytecode or JARs (for example, a project producing `build/libs/app.jar`), run:

~~~bash
jdeprscan --for-removal build/libs/app.jar
jdeps --jdk-internals build/libs/app.jar
~~~

- `jdeprscan` scans for uses of deprecated Java SE APIs; `--for-removal` narrows results to APIs marked for potential removal. It does not inspect every third-party dependency and may need the classpath for thorough analysis.
- `jdeps --jdk-internals` detects dependencies on internal JDK APIs. Its output signals a need to migrate to appropriate public APIs; do not default to patching around it by opening module access.
- Both bytecode analysis tools should be run against a built artifact. If classes/dependencies are missing, fix the classpath/module path before interpreting scan results.

Do not treat a clean `jdeprscan` run as proof that all APIs are safe long-term. You still need to inspect Javadocs, Release Notes, and your vendor's support status.

## 9. How to Troubleshoot Conflicting Check Results

| Symptom | Likely cause | What to check |
| --- | --- | --- |
| IDE suggests a method, yet `javac --release 17` fails to compile | Method was added after Java 17, or dependency version is wrong | Check the method's `Since`, dependency version, imports, and `--release`. |
| Compiles on dev machine, yet production throws `UnsupportedClassVersionError` | Bytecode target is higher than the running Java runtime | Cross-check `javac --release`/toolchain with production `java --version`. |
| Runtime throws `NoSuchMethodError` | Runtime loads a different library version or API than compile time | Inspect classpath/module path, actual dependencies, and runtime version. |
| Class name appears in JDK, yet cannot be imported/accessed | Package is not exported or is an internal API | Check module/package in Javadoc, `java --describe-module`, and switch to a public API. |
| JVM startup script reports unrecognized option | Flag does not exist on the actual release/VM or syntax changed | Check the binary path, `java --help-extra`, tool docs, and release notes for the running version. |
| API compiles with deprecation warnings | API still exists but is no longer recommended | Read the deprecation reason, `forRemoval`, and replacement API; plan migration. |

Never extrapolate from success in one environment to all environments. In particular, container images, CI runners, and production hosts often have different JDK versions or dependencies.

## 10. Checklist for Real-World Projects

1. **Verify the environment:** `java --version`, `javac --version`, paths to both binaries, vendor/VM, build tool JDK, and production runtime.
2. **Choose the lowest supported target:** decide the Java target based on deployment requirements; run `javac --help` to confirm the corresponding `--release` value is supported.
3. **Consult the right API docs:** open the Java SE/JDK API Specification for the target version; check module, visibility, signature, `Since`, exceptions, deprecation, preview status, and related behaviors.
4. **Verify flags against the exact tool:** run `--help` and check Tool Specifications on the exact JDK/VM, especially if flags came from old blog posts or another project's config.
5. **Compile and test to verify:** use `--release` when targeting an older release; run tests on the target runtime; for application JARs, run `jdeprscan` and `jdeps` where appropriate.
6. **Review changes when upgrading:** read Release Notes, removed or deprecated API/option sections, run CI tests, and confirm security support status from your deployed JDK vendor.

### Official Documentation to Bookmark

- [JDK 27 — API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/) and [java.util.List](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): examples of **versioned documentation structure**; select the exact version your project runs.
- [Java SE/JDK 27 Specifications](https://docs.oracle.com/en/java/javase/27/docs/specs/index.html): entry point to the Java Language Specification, JVM Specification, and JDK Tool Specifications.
- [JDK 27 Documentation](https://docs.oracle.com/en/java/javase/27/): tools, libraries, operations, and migration guides.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): where to look up changes, removed or deprecated APIs/options in that release.
- [`javac` JDK 25 Documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): official description of `--release` and restrictions on combining it with `-source`/`-target`; when using another JDK, check the corresponding section for that release.

**Completion criteria:** Only conclude that an API or option is “usable for the project” after knowing **the running JDK**, **the target runtime**, **the official status of the API/flag**, and observing **corresponding compilation/execution or configuration verification results**.