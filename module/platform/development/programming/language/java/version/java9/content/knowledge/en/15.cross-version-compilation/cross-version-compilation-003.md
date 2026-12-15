# Selecting a Target Version Within the Compiler-Supported Set Using javac --release

When compiling a Java application with a newer JDK, a project may still need to run on an older Java version. For instance, a team uses JDK 24 to build, yet the product must remain compatible with Java 9. Setting only the syntax level or bytecode version is not enough: source code must also avoid calling APIs introduced only in newer Java versions.

Since Java 9, javac provides the **--release N** option to select a target Java SE version from the set supported by the current compiler. This option aligns three elements:

- Permitted language syntax and features.
- Generated class-file version.
- Java SE API surface that source code may reference.

For example, **javac --release 9** compiles according to Java 9, generates Java 9-compatible class files, and allows only Java SE APIs present in release 9. The target version must be in the compiler's supported list; you cannot arbitrarily choose an unsupported older or future version.

## 1. Viewing the Versions Supported by the Compiler

The valid set of releases depends on the running javac version. Check the help output of the exact compiler used in the build:

~~~bash
javac --version
javac --help
~~~

In the help output, javac displays the **Supported releases** list for the `--release`, `--source`, and `--target` options. Pick a value from that list.

In the OpenJDK 24.0.2 test environment, the published list is:

~~~text
Supported releases:
    8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24
~~~

This list reflects the JDK 24 compiler, not a fixed list across all JDKs. A different JDK may support a different set of releases. When upgrading or downgrading the JDK in CI, recheck `--help` rather than assuming the compiler always supports the same versions.

Example targeting Java 9:

~~~bash
javac --release 9 -d out src/com/acme/Main.java
~~~

Example targeting Java 17:

~~~bash
javac --release 17 -d out src/com/acme/Main.java
~~~

If a release outside the list is selected, javac stops and reports an error such as:

~~~text
error: release version 25 not supported
~~~

This message indicates that the current compiler cannot compile for release 25. To target a newer version, use a JDK whose compiler supports that version.

## 2. --release Combines Three Compatibility Requirements

You can think of `--release` as choosing a compatibility contract for the build output.

| Component | What Is Selected | Purpose |
|---|---|---|
| Source compatibility | Language of the target release | Prevents using syntax or features introduced later |
| Target class-file version | Bytecode format of the target release | Ensures the corresponding JVM can read the class file |
| Java SE API surface | Public APIs of the target release | Prevents calling methods or types only available in newer JDKs |

For example, when selecting release 9:

- Language features supported by Java 9 can be used.
- The compiler generates class files with major version 53.
- APIs added from Java 10 onward do not appear in the compiler's API view for release 9.

This matters because a class file with an older version can still contain calls to newer APIs. If only the bytecode version is lowered, the application may compile cleanly yet fail when running on an older JVM because a method or class cannot be found. `--release` catches many of these API errors at compile time.

## 3. Distinguishing --release from -source and -target

These three options address different parts of the problem:

| Option | Controls Syntax | Controls Class File | Restricts API by Release |
|---|---:|---:|---:|
| -source N | Yes | No | No |
| -target N | No | Yes | No |
| --release N | Yes | Yes | Yes |

**-source N** instructs the compiler to accept the syntax and language features of release N. It does not automatically restrict the platform APIs visible to the compiler.

**-target N** instructs the compiler to generate class files for release N. It does not automatically prevent source code from calling APIs only present in the JDK running the compiler.

**--release N** aligns source, target, and Java SE APIs to release N. It is usually the most direct option when a project must commit to compatibility with a specific Java version.

For example, when compiling with a newer JDK:

~~~bash
javac -source 9 -target 9 -d out src/com/acme/Main.java
~~~

This command sets syntax and bytecode format to Java 9, but APIs may still be looked up against the installed JDK. Source code therefore risks referencing APIs that do not exist on Java 9.

A more complete setting:

~~~bash
javac --release 9 -d out src/com/acme/Main.java
~~~

Do not combine `--release` with `-source` or `-target` in the same compilation. `--release` already sets both values, and the compiler does not allow using them as parallel independent options.

## 4. Java 9 Module Example with --release 9

Suppose a project contains a module named `com.acme.compat`:

~~~text
src/
└── com.acme.compat/
    ├── module-info.java
    └── com/
        └── acme/
            └── compat/
                └── Main.java
~~~

**Module descriptor — src/com.acme.compat/module-info.java:**

~~~java
module com.acme.compat {
    exports com.acme.compat;
}
~~~

**Class using Java 9 APIs — src/com.acme.compat/com/acme/compat/Main.java:**

~~~java
package com.acme.compat;

import java.util.List;

public class Main {
    public static void main(String[] args) {
        List<String> labels = List.of("Java", "9");
        System.out.println(String.join(" ", labels));
    }
}
~~~

The **List.of(...)** method was added in Java 9. Compile the module with a JDK 9+ compiler targeting release 9:

**PowerShell:**

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 9 --module-source-path src -d out -m com.acme.compat
~~~

**Bash:**

~~~bash
mkdir -p out
javac --release 9 --module-source-path src -d out -m com.acme.compat
~~~

Run the module on Java 9 or a newer JDK:

~~~bash
java --module-path out -m com.acme.compat/com.acme.compat.Main
~~~

Output:

~~~text
Java 9
~~~

This example was compiled with OpenJDK 24 using `--release 9`. Both `Main.class` and `module-info.class` have major version 53, matching the Java 9 class-file format.

## 5. Checking the Generated Class-File Version

You can inspect bytecode after compilation using `javap`:

~~~bash
javap -verbose -classpath out/com.acme.compat com.acme.compat.Main
~~~

In the output, locate the line:

~~~text
major version: 53
~~~

Common major version numbers:

| Java release | Class-file major version |
|---|---:|
| Java 8 | 52 |
| Java 9 | 53 |
| Java 10 | 54 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 24 | 68 |

This table helps verify the bytecode format produced by the compiler. However, checking the major version alone is insufficient to prove application compatibility: class files may still reference newer APIs or depend on external libraries with higher runtime requirements.

For modules, you can also inspect the module descriptor:

~~~bash
javap -verbose out/com.acme.compat/module-info.class
~~~

When compiled with `--release 9`, `module-info.class` is also generated in the Java 9 format.

## 6. --release Restricts APIs to the Target Version

This is the key difference between `--release` and setting only source/target.

**List.of** has existed since Java 9. The following snippet compiles with release 9:

~~~java
import java.util.List;

public class Main {
    public static void main(String[] args) {
        System.out.println(List.of("A", "B"));
    }
}
~~~

If changed to release 8:

~~~bash
javac --release 8 -d out8 src/Main.java
~~~

The compiler reports that the `of` method cannot be found on the `List` interface, because the Java 8 API did not include this method.

Conversely, the **String.join(...)** API has existed since Java 8:

~~~java
public class LegacyApi {
    public static void main(String[] args) {
        System.out.println(String.join("-", "Java", "8"));
    }
}
~~~

This snippet compiles successfully with:

~~~bash
javac --release 8 -d out8 src/LegacyApi.java
~~~

Tests on OpenJDK 24 confirm:

- `List.of` compiles with `--release 9`.
- The same `List.of` call is rejected with `--release 8`.
- `String.join` compiles with `--release 8`.
- `--release 25` is rejected because it falls outside the releases supported by JDK 24.

When the compiler detects an API not belonging to the target release, replace it with an API available in that release or raise the target version if product requirements allow.

## 7. Choosing a Release for Projects with module-info.java

The module system was introduced in Java 9. Therefore:

- A `module-info.java` descriptor is only applicable when the target release is Java 9 or later.
- Projects that must run on Java 8 must provide output that does not depend on the Java 9 module system; `module-info.class` cannot be loaded into a Java 8 program as a standard Java module.
- If a project supports both Java 8 and Java 9+, design separate packaging for the two compatibility levels, such as appropriate artifacts or build structures.

Compile a module targeting Java 9:

~~~bash
javac --release 9 --module-source-path src -d out -m com.acme.compat
~~~

Compile non-modular code targeting Java 8:

~~~bash
javac --release 8 -d out8 src/com/acme/compat/LegacyMain.java
~~~

Do not select release 8 when compiling a module that contains `module-info.java` and expect the compiler to drop the descriptor automatically. Separate source sets or modules appropriately for each target.

## 8. Limitations to Know When Selecting a Target Version

`--release` helps the compiler check source compatibility against the chosen Java SE release, but it does not solve every deployment concern.

**External libraries**

The compiler checks Java SE APIs according to the target release. It does not guarantee that all third-party libraries on the classpath or module path are compatible with the target runtime. A dependency may be compiled for Java 17 even if the main application is compiled with `--release 9`.

Verify the minimum Java requirements of dependencies and the bytecode of artifacts distributed with the application.

**Actual runtime**

Compiling with `--release 9` does not install Java 9 and does not create a runtime image. It only produces output compatible with the target release within the scope controlled by the compiler. Test the application on the minimum JVM the product commits to support.

**JDK internal APIs**

Do not build compatibility on top of internal packages such as `jdk.internal.*` or `sun.*`. These APIs are not part of the stable Java SE contract and may change or have access restricted across JDKs.

**Preview features**

Preview features are bound to a specific JDK version. `--enable-preview` is not a mechanism to bring a preview feature from a newer JDK into a program running on an older release. If using a preview feature, adhere to the compiler/runtime requirements of the exact release that introduced it.

**Other compiler options**

`--release` configures source, target, and API view. Do not pass `--source` or `--target` alongside it; also consult `javac` help when combining with options that replace system modules or alter the module graph.

## 9. Configuring Build Tools to Use the Same Release

If the project uses a build tool, ensure its configuration actually passes the target release to the compiler.

With modern Maven Compiler Plugin, you can set the property:

~~~xml
<properties>
    <maven.compiler.release>9</maven.compiler.release>
</properties>
~~~

With Gradle, configure the `JavaCompile` task:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release = 9
}
~~~

Exact syntax and support depend on the plugin or Gradle version in use. Inspect compiler logs to confirm the build actually invokes `javac` with the desired `--release`.

Do not set only `sourceCompatibility` and `targetCompatibility` and assume the API surface is restricted as well. In Gradle, `options.release` is the setting corresponding directly to `javac --release`.

## 10. Process for Selecting a Target Version

Before choosing a release, determine the lowest runtime the product must support. Then check the compiler and dependencies:

1. Identify the minimum Java version the deployment environment will run.
2. Select the matching release, such as 9 if the product must run from Java 9 onward.
3. Run `javac --help` to confirm the current compiler supports that release.
4. Use `--release N` to compile source, bytecode, and APIs against the same baseline.
5. Check major versions with `javap -verbose` when bytecode verification is needed.
6. Verify external libraries and plugins have compatible minimum Java requirements.
7. Run tests on the lowest committed JVM, not just on the build JDK.
8. If the release is unsupported, use an appropriate JDK compiler or adjust compatibility targets per product requirements.

An example selection:

~~~text
Minimum supported runtime: Java 9
Current compiler: JDK 24
javac --help: release 9 is in the supported list
Build command: javac --release 9 ...
Bytecode check: major version 53
Testing: run on Java 9 and newer runtimes
~~~

## 11. Common Errors and How to Resolve Them

**release version ... not supported**

The selected value is not in the compiler's supported set. Check `javac --help`; if targeting a newer release, upgrade the compiler JDK.

**Source code uses syntax newer than the target release**

For example, using `var` syntax while targeting release 9. Replace it with syntax supported by the target release or upgrade the release if the product allows.

**Method not found even though the installed JDK has it**

The compiler is checking against the target release's APIs. If the method was added after that release, the error is expected. Choose an older API or upgrade the release.

**Class file has the expected major version, yet runtime fails**

Check API calls, dependencies, reflection, service providers, and module descriptors. The class-file version only verifies bytecode format.

**Using --release 8 for sources containing module-info.java**

The module system requires Java 9 or later. Separate source sets or artifacts for Java 8 and Java 9+.

**Combining --release with -source or -target**

Remove the two separate options. `--release` already aligns source and target for the chosen release.

**Build machine and runtime machine differ**

Set the release according to the minimum runtime supported by the product, then test on that runtime. Do not treat the JDK installed on the build machine as the default target version.

## 12. Pre-Release Checklist

- [ ] Minimum Java version to support has been determined.
- [ ] Checked `javac --help` and confirmed the target release is in the supported releases list.
- [ ] Using `--release N` instead of combining `-source` and `-target` alone.
- [ ] Source uses no syntax or APIs newer than the target release.
- [ ] If release is below 9, source set does not contain `module-info.java`.
- [ ] Class-file major version verified where needed.
- [ ] All dependencies and plugins have compatible runtime requirements.
- [ ] Tests executed on the minimum supported JVM.
- [ ] Build tool and CI use the same target release.

Choosing a target version means keeping syntax, bytecode, and APIs within the bounds of a single Java release. Using `--release` with a compiler-supported value helps catch compatibility errors during the build and establishes a clearer commitment for the runtime the application serves.