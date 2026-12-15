# Selecting Versions When Analyzing Multi-Release JARs

## Goal

A Java library can package multiple implementations of the same class inside a single JAR to take advantage of APIs or optimizations specific to each JDK generation. This mechanism is called a **Multi-Release JAR (MR-JAR)**. At runtime, the JVM selects the entry matching the current Java version. When analyzing dependencies, tools such as `jdeps` also need to know which version's perspective to use when inspecting the JAR.

If you analyze the wrong version, the report may omit module dependencies, record dependencies that are unused on the target runtime, or lead to wrong conclusions about compatibility.

After this lesson, you will be able to:

- Identify an MR-JAR via its manifest and `META-INF/versions` structure.
- Explain the entry selection rules by runtime version.
- Build an MR-JAR using `jar --release`.
- Select the right view when using `jdeps --multi-release` and `javap --multi-release`.
- Check API consistency with `jar --validate`.
- Compare dependencies of the base view against dependencies of a specific runtime.
- Avoid common mistakes when packaging, analyzing, and releasing MR-JARs.

The examples were verified with JDK 24.0.2; the base source code uses `--release 9` and the alternative implementation uses `--release 17`.

## 1. What Is a Multi-Release JAR?

An MR-JAR is a JAR file that can contain alternative entries keyed by Java version. The same logical path can have a base version at the JAR root and one or more versions inside versioned directories.

Example:

~~~text
demo-mr.jar
├── META-INF/
│   ├── MANIFEST.MF
│   └── versions/
│       ├── 9/
│       │   └── demo/RuntimeFlavor.class
│       ├── 17/
│       │   └── demo/RuntimeFlavor.class
│       └── 21/
│           └── demo/RuntimeFlavor.class
└── demo/
    ├── Main.class
    └── RuntimeFlavor.class
~~~

Entries at the root form the **base version**. Entries beneath `META-INF/versions/N/` are alternative versions intended for Java feature release `N`.

An MR-JAR lets a library maintain a single artifact while:

- Keeping a baseline implementation for older runtimes.
- Using newer JDK APIs in implementations for newer runtimes.
- Optimizing code for the capabilities of a specific JDK generation.
- Providing different resources or metadata per runtime when needed.

MR-JARs have been supported since Java 9. Valid version directories start from `9`; directory names are feature release numbers such as `9`, `11`, `17`, `21`, not legacy notation like `1.8`.

## 2. The Manifest Determines Whether a JAR Is an MR-JAR

The JAR's main manifest must include the main attribute:

~~~text
Manifest-Version: 1.0
Multi-Release: true
~~~

The `Multi-Release: true` attribute is required for the runtime to apply multi-release entry selection rules.

If the manifest lacks this attribute or its value is not `true`, entries in `META-INF/versions` are not used as replacements when loading classes. The runtime uses the root entries just as with a standard JAR.

This is crucial: merely creating `META-INF/versions/17` inside a JAR is not enough to make an MR-JAR.

When using the JDK `jar` tool with `--release N` to add versioned entries, the tool automatically sets the required manifest attribute. If packaging with another build tool or ZIP utility, inspect the manifest after creating the artifact and set the attribute explicitly.

You can inspect the manifest with:

~~~bash
jar --extract --file demo-mr.jar META-INF/MANIFEST.MF
~~~

Read the extracted `META-INF/MANIFEST.MF` file and confirm `Multi-Release: true` is in the main section. Do not place this attribute inside an individual entry section.

## 3. How Does the Runtime Select Entries?

When the runtime needs to read a class or resource by logical name, a multi-release JAR searches for the matching variant based on the runtime's feature version:

1. Determine the current Java runtime's feature version.
2. Find the versioned entry with the highest version number less than or equal to the runtime version.
3. If found, use that entry.
4. If no matching versioned entry exists, use the base entry at the JAR root.
5. If the JAR does not have `Multi-Release: true`, ignore the override mechanism and use the base entry.

Example for a JAR containing base, Java 9, Java 17, and Java 21 entries:

| Runtime | Selected entry |
|---|---|
| Java 8 | Base entry, if base bytecode is Java 8 compatible |
| Java 9 | Entry in `versions/9`, if present |
| Java 11 | Entry `versions/9`, if no newer matching version exists |
| Java 17 | Entry `versions/17` |
| Java 19 | Entry `versions/17` |
| Java 21 | Entry `versions/21` |
| Java 24 | Entry `versions/21` |

An MR-JAR can be read like a standard JAR on Java 8; older runtimes ignore versioned entries. Whether it runs on Java 8 depends on whether the base classes were compiled compatibly with Java 8. The hands-on example in this lesson compiles base with `--release 9`, so the example has a minimum runtime of Java 9. If a library needs to support Java 8, compile base with `--release 8`; versioned directories still start at Java 9.

### 3.1. Selection Is Per Entry, Not an Entire Sub-JAR

An MR-JAR is not a collection of independent JARs from which the runtime picks one file. The runtime selects entries by logical path. Some classes can be overridden for Java 17 while other classes continue to come from base.

For example, if only `demo/RuntimeFlavor.class` has a variant in `versions/17`, while `demo/Main.class` exists only at the root, Java 17 will load `Main` from base and `RuntimeFlavor` from the Java 17 variant.

Resources can also have versioned variants. Therefore, when analyzing resources or service configurations, remember that the multi-release mechanism applies to JAR entry lookup in general, not exclusively to class bytecode.

### 3.2. Compilation Release and Runtime Selection Are Distinct

`javac --release 17` compiles source against the language level, class-file target, and platform APIs of Java 17.

`jar --release 17` places subsequent files under `META-INF/versions/17/`.

The two options share a similar name but serve two different tools and purposes:

- Use `javac --release N` to produce bytecode compatible with release N.
- Use `jar --release N` to package entries into versioned directory N.

A versioned class is only selected when the runtime has feature version N or higher and that entry is the highest matching variant.

## 4. Dependency Analysis Must Choose the Right Runtime View

An MR-JAR can have different dependencies between its base and versioned variants. For instance, the base implementation may use only `java.base`, whereas the Java 17 implementation also uses `java.net.http`.

If the application deploys on Java 17 but you analyze the JAR using the base view, the report can miss `java.net.http`. When building a runtime image with `jlink`, omitting a required module can cause the application to fail at runtime.

Conversely, if you only analyze the newest view while the application must still run on older Java versions, the report may include dependencies that do not appear on older runtimes.

Practical rule: **the version chosen for analysis must match the target runtime of the deployment being evaluated**.

## 5. Using jdeps --multi-release

`jdeps` analyzes class and JAR dependencies. The `--multi-release` option selects which MR-JAR version is used during analysis.

Syntax:

~~~bash
jdeps --multi-release base --print-module-deps library.jar
~~~

Analyzing the base view:

~~~bash
jdeps --multi-release base --print-module-deps demo-mr.jar
~~~

Analyzing the Java 17 view:

~~~bash
jdeps --multi-release 17 --print-module-deps demo-mr.jar
~~~

The value of `--multi-release` is `base` or an integer feature version of 9 or higher. It can be combined with other `jdeps` options, such as:

~~~bash
jdeps --multi-release 17 --verbose:class demo-mr.jar
~~~

Or retrieving the module dependency list:

~~~bash
jdeps --multi-release 17 --print-module-deps demo-mr.jar
~~~

`--print-module-deps` produces a comma-separated list of modules that can be used as input to `jlink --add-modules`. Select the same release that the runtime image or deployment environment needs to support.

### 5.1. Selecting a Release When the Analysis JDK Is Newer Than the Target Runtime

You can run `jdeps` using JDK 24 while analyzing the Java 17 view:

~~~bash
jdeps --multi-release 17 --print-module-deps demo-mr.jar
~~~

The JDK version running the tool and the selected MR-JAR version are two separate pieces of information. `--multi-release 17` instructs the tool to analyze the Java 17 view even when the `jdeps` executable belongs to a newer JDK.

For reproducible reports, record:

- The JDK version running the tool.
- The selected `--multi-release` value.
- The name and version of the analyzed artifact.
- Non-JDK dependencies supplied via the class path or module path.
- The runtime feature version the result targets.

Do not omit this option in a pipeline if any dependency might be an MR-JAR.

## 6. Using javap --multi-release to Inspect the Selected Class

`javap` displays class signatures and bytecode. The `--multi-release N` option lets you choose the MR-JAR view when reading a class on the class path.

Inspect the base view using feature release 9:

~~~bash
javap --multi-release 9 -classpath demo-mr.jar -c demo.RuntimeFlavor
~~~

Inspect the Java 17 implementation:

~~~bash
javap --multi-release 17 -classpath demo-mr.jar -c demo.RuntimeFlavor
~~~

With `javap`, specify a concrete release number of 9 or higher. To inspect the base class, select 9; if the JAR has no versioned entry for Java 9, the tool displays the base entry.

The `-c` option displays bytecode. You can use `-p` to show non-public members, `-s` to show descriptors, or `-verbose` to inspect additional metadata.

Example:

~~~bash
javap --multi-release 17 -classpath demo-mr.jar -p -c demo.RuntimeFlavor
~~~

If the Java 17 class calls `java.net.http.HttpClient`, the Java 17 bytecode view will reveal that dependency. The base view does not contain that call.

## 7. Using jar --validate and jar --list

### 7.1. Inspecting Archive Structure

~~~bash
jar --list --file demo-mr.jar
~~~

Check that the JAR has:

- Base entries at the root.
- Versioned entries under `META-INF/versions/N/`.
- A manifest at `META-INF/MANIFEST.MF`.

If you see versioned directories without the manifest attribute, do not assume the runtime will select those entries.

### 7.2. Checking API Consistency

~~~bash
jar --validate --file demo-mr.jar
~~~

`jar --validate` checks the consistency of exported APIs across releases in an MR-JAR. This is a useful QA step when a class has multiple version-specific implementations.

The goal of this packaging format is to swap implementations per runtime while consumers keep using a stable API contract. If a class's public API differs between base and versioned entries, a client compiled against one release might no longer be compatible with another.

Validation does not replace functional testing, runtime compatibility testing, or dependency analysis. Nor does it prove that the new implementation is free of logic bugs.

## 8. Complete Example: A Class with Base and Java 17 Implementations

We create a library with two versions of `demo.RuntimeFlavor`:

- The base implementation returns the string `base`.
- The Java 17 implementation uses `HttpClient` and returns the module name `java.net.http`.
- The public method `selected()` has the same signature in both versions.

Source and build layout:

~~~text
mr-demo/
├── src/
│   ├── base/
│   │   └── demo/
│   │       ├── Main.java
│   │       └── RuntimeFlavor.java
│   └── v17/
│       └── demo/
│           └── RuntimeFlavor.java
└── build/
    ├── base/
    └── v17/
~~~

### 8.1. Base Implementation

File `src/base/demo/RuntimeFlavor.java`:

~~~java
package demo;

public final class RuntimeFlavor {
    private RuntimeFlavor() {
    }

    public static String selected() {
        return "base";
    }
}
~~~

File `src/base/demo/Main.java`:

~~~java
package demo;

public final class Main {
    public static void main(String[] args) {
        System.out.println(RuntimeFlavor.selected());
    }
}
~~~

Compile base targeting Java 9:

~~~bash
javac --release 9 -d build/base src/base/demo/RuntimeFlavor.java src/base/demo/Main.java
~~~

### 8.2. Java 17 Implementation

File `src/v17/demo/RuntimeFlavor.java`:

~~~java
package demo;

import java.net.http.HttpClient;

public final class RuntimeFlavor {
    private RuntimeFlavor() {
    }

    public static String selected() {
        return "java17:" + HttpClient.class.getModule().getName();
    }
}
~~~

Compile the Java 17 implementation separately:

~~~bash
javac --release 17 -cp build/base -d build/v17 src/v17/demo/RuntimeFlavor.java
~~~

The `selected()` method preserves the exact same public signature. The Java 17 version only replaces the implementation and uses the `java.net.http` API available in Java 11 and later.

### 8.3. Packaging the MR-JAR

Create `MANIFEST.MF`:

~~~text
Manifest-Version: 1.0
Multi-Release: true
~~~

Package:

~~~bash
jar --create --file demo-mr.jar --manifest MANIFEST.MF -C build/base . --release 17 -C build/v17 demo/RuntimeFlavor.class
~~~

`-C build/base .` adds the base classes. `--release 17` places subsequent files into `META-INF/versions/17/`. `-C build/v17 demo/RuntimeFlavor.class` adds the Java 17 implementation.

Inspect structure:

~~~bash
jar --list --file demo-mr.jar
~~~

Key entries:

~~~text
META-INF/MANIFEST.MF
demo/Main.class
demo/RuntimeFlavor.class
META-INF/versions/17/demo/RuntimeFlavor.class
~~~

### 8.4. Running the Application

~~~bash
java -cp demo-mr.jar demo.Main
~~~

On JDK 17 or higher, if no newer matching versioned entry exists, the runtime selects the Java 17 implementation.

Stdout on JDK 17+:

~~~text
java17:java.net.http
~~~

When running on a runtime with feature version 9 through 16, the runtime uses the base implementation:

~~~text
base
~~~

If the manifest lacks `Multi-Release: true`, the runtime also uses the base implementation even though the Java 17 entry is still inside the archive.

### 8.5. Comparing Dependencies by Release

Analyze base:

~~~bash
jdeps --multi-release base --print-module-deps demo-mr.jar
~~~

Output:

~~~text
java.base
~~~

Analyze Java 17:

~~~bash
jdeps --multi-release 17 --print-module-deps demo-mr.jar
~~~

Output:

~~~text
java.base,java.net.http
~~~

The output demonstrates that the same JAR file has different module dependencies depending on the selected view. If the application runs on Java 17 and uses the Java 17 implementation, the base report is insufficient to determine all required modules.

### 8.6. Inspecting Bytecode of Both Views

Base view:

~~~bash
javap --multi-release 9 -classpath demo-mr.jar -c demo.RuntimeFlavor
~~~

In bytecode, `selected()` returns the string constant `base`.

Java 17 view:

~~~bash
javap --multi-release 17 -classpath demo-mr.jar -c demo.RuntimeFlavor
~~~

In bytecode, `selected()` references `java/net/http/HttpClient`.

Finally, verify API consistency:

~~~bash
jar --validate --file demo-mr.jar
~~~

This example was executed on JDK 24.0.2. The runtime output is `java17:java.net.http`; a JAR without the multi-release manifest returns `base`; `jdeps` for the base view returns `java.base`, whereas the Java 17 view returns `java.base,java.net.http`.

## 9. Module Descriptors in MR-JARs

An MR-JAR can also provide a versioned module descriptor, for example:

~~~text
META-INF/versions/9/module-info.class
~~~

This allows the same artifact to be recognized under module system rules on runtimes supporting JPMS. When analyzing a modular library, inspect the module descriptor in the right release view, especially when the descriptor exists only inside a versioned directory.

Useful commands:

~~~bash
jar --describe-module --file library.jar
jdeps --multi-release 17 --print-module-deps library.jar
~~~

If the JAR contains a versioned `module-info.class`, use JDK tools compatible with the target release to inspect the descriptor and dependencies. Do not infer the module name just by looking at the filename or manifest.

## 10. Selecting Versions in a Dependency Analysis Pipeline

An analysis pipeline should take the target runtime as an input rather than defaulting to the latest JDK version installed on the build machine.

Example for an application deployed on Java 17:

~~~bash
jdeps --multi-release 17 --print-module-deps app.jar
jar --validate --file library-mr.jar
javap --multi-release 17 -classpath library-mr.jar -c demo.RuntimeFlavor
~~~

If the same artifact must support both Java 17 and Java 21, run separate analyses for each view:

~~~bash
jdeps --multi-release 17 --print-module-deps library-mr.jar
jdeps --multi-release 21 --print-module-deps library-mr.jar
~~~

Record the results per runtime. If the two views have different module dependencies, runtime images or module configurations may need to be built separately for each deployment platform.

A report table should clearly record:

| Field | Example |
|---|---|
| Artifact | `library-mr.jar` |
| Target runtime | Java 17 |
| Analysis view | `--multi-release 17` |
| Module dependencies | `java.base,java.net.http` |
| API validation | `jar --validate` |
| Inspected class | `demo.RuntimeFlavor` |
| Analysis tool/JDK | JDK 24.0.2 |

Without recording the selected release, reviewers cannot easily tell whether dependency results reflect the base or the deployed runtime's implementation.

## 11. Common Errors

### Versions directory exists but manifest attribute is missing

The runtime does not apply the MR-JAR mechanism. Inspect the main manifest section and ensure `Multi-Release: true` is present.

### Using wrong directory version numbers

Directories must use feature releases starting from 9. Use `17`, not `1.17` or `1.8`.

### Analyzing base while deploying on a newer runtime

The report may miss dependencies used by the newer implementation. Set `jdeps --multi-release N` according to the target runtime.

### Using the latest view for every environment

If the application still supports older runtimes, analyzing the newest release does not represent those runtimes. Run separate analyses for each supported release.

### Confusing javac --release with jar --release

`javac --release` selects the API and bytecode target. `jar --release` selects the versioned directory inside the archive. Both may be needed in the same MR-JAR build workflow.

### Assuming the runtime always picks the highest-numbered entry

The runtime only picks the highest versioned entry that does not exceed the current feature version. An entry for Java 21 is not selected on Java 17.

### Forgetting to check API consistency

Versioned implementations must maintain a compatible public API contract. Use `jar --validate` and compatibility tests to catch discrepancies.

### Assuming every dependency appearing in the JAR is used

A versioned entry might not be selected on the target runtime. Analyzing by the exact release separates base dependencies from those of the active implementation.

### Verifying only by running on the build JDK

The build JDK may be newer than the production runtime. Use `jdeps --multi-release N` and `javap --multi-release N` to select the target view; where possible, add integration tests running on the exact production JDK.

## 12. Checklist Before Concluding Dependencies

- [ ] Is the artifact an MR-JAR?
- [ ] Does the manifest contain the main attribute `Multi-Release: true`?
- [ ] Are versioned entries placed properly under `META-INF/versions/N/` with N >= 9?
- [ ] What is the feature version of the target runtime?
- [ ] Have the selected entries for key classes/resources been identified?
- [ ] Was `jdeps --multi-release N` run matching the target runtime?
- [ ] If the base view is needed, was `jdeps --multi-release base` used?
- [ ] Was `javap --multi-release N` used to verify key implementations?
- [ ] Was `jar --validate` run to check API consistency?
- [ ] If there is a versioned `module-info.class`, was the module descriptor checked per release?
- [ ] If multiple runtimes are supported, was each view analyzed separately?
- [ ] Does the report clearly state the JDK running the tool and the selected release?

## Summary

An MR-JAR packages base entries alongside alternative entries under `META-INF/versions/N/`; the manifest must contain `Multi-Release: true`. The runtime selects the highest versioned entry not exceeding the current feature version, falling back to base if none exists. During dependency analysis, `jdeps --multi-release N` must match the target runtime; use `base` when inspecting the baseline implementation. `javap --multi-release N` inspects the selected bytecode, and `jar --validate` verifies API consistency across releases. A single JAR can have different module dependencies across different views, so reports must state the analyzed version.

## Official References

- [JEP 238 — Multi-Release JAR Files](https://openjdk.org/jeps/238)
- [The JAR File Specification — Multi-Release JAR Files](https://docs.oracle.com/en/java/javase/26/docs/specs/jar/jar.html)
- [The jar Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jar.html)
- [The jdeps Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html)
- [The javap Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javap.html)
- [Java SE 26 API — JarFile](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/jar/JarFile.html)
