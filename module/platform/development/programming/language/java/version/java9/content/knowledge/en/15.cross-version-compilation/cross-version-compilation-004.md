# Preventing Calls to Newer APIs Outside the Target Platform

## 1. Problem to Solve

When a project is compiled with a newer JDK yet must run on an older JDK, source code can accidentally call APIs that only exist in the newer JDK. The compiler may still produce class files stamped with an older bytecode version if only `-source` and `-target` are used, yet the program can still fail when running on the target platform.

For example, JDK 24 provides the `List.getFirst()` method added in Java 21 via `SequencedCollection`. If code calling this method is compiled with `-source 17 -target 17` on JDK 24, the compiler still sees JDK 24 APIs and may accept the call. The generated class file carries the Java 17 version, yet JDK 17 lacks that method. At runtime, the program may throw `NoSuchMethodError`.

The proper way to restrict syntax, bytecode version, and Java platform APIs together is to use the `javac --release` option.

## 2. What Does --release Do?

`--release` was introduced into `javac` in JDK 9. It combines three requirements during compilation:

1. Restricts Java language syntax to the selected release.
2. Produces class files compatible with that release's bytecode version.
3. Restricts Java SE APIs and documented JDK APIs to that release.

For example:

~~~bash
javac --release 17 -d out src/com/acme/App.java
~~~

This command compiles code against the Java 17 platform. If code calls an API added only after Java 17, the compiler reports an error right at the build step.

When building with JDK 24 while setting `--release 17`, the compiler uses Java 17 API information instead of the full set of APIs in JDK 24. Therefore, `--release` prevents accidental calls to newer APIs even when the build machine has a newer JDK installed than the target machine.

Do not combine `--release` with `-source` or `-target` in the same command. `--release` already manages both source level and target bytecode.

## 3. Why Are -source and -target Alone Not Enough?

Those two options solve two separate concerns:

| Option | Meaning |
|---|---|
| -source 17 | Accepts only Java 17 language syntax |
| -target 17 | Generates class files in Java 17 bytecode format |
| --release 17 | Restricts syntax, bytecode, and Java platform APIs to Java 17 |

If using JDK 24:

~~~bash
javac -source 17 -target 17 -d out src/NewPlatformApi.java
~~~

The compiler still uses JDK 24 APIs to check class, method, and field names. It can accept APIs that did not exist in Java 17. The result only guarantees the class-file format at the Java 17 level, not that the called APIs exist in Java 17.

With `--release`:

~~~bash
javac --release 17 -d out src/NewPlatformApi.java
~~~

The compiler both produces Java 17 bytecode and validates source code against Java 17 APIs. This is the decisive difference when building with a newer JDK for an older runtime.

## 4. Example: Preventing Calls to List.getFirst() When Targeting Java 17

`List.getFirst()` is an API added in Java 21 through `SequencedCollection`. A program using this method:

~~~java
import java.util.List;

public final class NewPlatformApi {
    public static void main(String[] args) {
        System.out.println(List.of("alpha", "beta").getFirst());
    }
}
~~~

Compile targeting Java 17:

~~~bash
javac --release 17 -d out17 src/NewPlatformApi.java
~~~

The compiler reports an error because `List` in Java 17 does not yet have `getFirst()`:

~~~text
src/NewPlatformApi.java:5: error: cannot find symbol
        System.out.println(List.of("alpha", "beta").getFirst());
                                                   ^
  symbol:   method getFirst()
  location: interface List<String>
1 error
~~~

The error is caught right at build time. There is no need to wait until the application is deployed onto a Java 17 machine.

If the application actually requires Java 21, change the target to 21:

~~~bash
javac --release 21 -d out21 src/NewPlatformApi.java
java -cp out21 NewPlatformApi
~~~

Output:

~~~text
alpha
~~~

Test results on OpenJDK 24.0.2:

| Compilation Command | Result |
|---|---|
| javac --release 17 | Compile fails because `List.getFirst()` does not exist in Java 17 |
| javac --release 21 | Compile passes |
| javac -source 17 -target 17 | Compile passes on JDK 24, even though a Java 21 API is used |

This is a classic demonstration that an older class-file version does not imply every called API is available on the older runtime.

## 5. Understanding Runtime Errors

If code calling a newer API is compiled using `-source` and `-target`, class files may be generated successfully, yet the older runtime does not provide that method.

Common errors:

- `NoSuchMethodError`: the class exists, but it lacks the method required by the bytecode.
- `NoSuchFieldError`: the class exists, but it lacks the referenced field.
- `NoClassDefFoundError`: the runtime cannot find a required class.
- `UnsupportedClassVersionError`: the runtime is too old to read the class-file version.

Distinguish two categories:

- API missing on runtime: typically leads to linkage errors such as `NoSuchMethodError` or `NoSuchFieldError` when that execution path runs.
- Bytecode newer than runtime support: can lead to `UnsupportedClassVersionError` when the JVM loads the class.

`--release` handles both constraints of the Java platform at once: available APIs and bytecode format. It helps catch many errors prior to release.

## 6. Choosing a Release Based on the Lowest Supported Runtime

Before configuring the build, identify the lowest Java version the product commits to support.

For example:

| Runtime Policy | Compile Configuration |
|---|---|
| Supports Java 17 and above only | --release 17 |
| Supports Java 21 and above only | --release 21 |
| Supports Java 17 and newer JDKs | --release 17 |
| Supports Java 24 only | --release 24 |

If supporting multiple newer JDK versions, the target should be the lowest version the product must run on. Code compiled against a lower release can run on newer JDKs under Java's compatibility policy, provided dependencies and the runtime environment are also compatible.

Do not pick the target based on the JDK installed on a developer's machine. Choose it based on the product's runtime support contract.

Check the releases supported by the current compiler:

~~~bash
javac --help
~~~

`--release` supports only the platform versions for which the current JDK compiler provides corresponding API information. If you need to target a release newer than the compiler in use, upgrade the build JDK.

## 7. Maven Configuration

With modern Maven Compiler Plugin, configure `maven.compiler.release` in `pom.xml`:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
        </plugin>
    </plugins>
</build>
~~~

Then build:

~~~bash
mvn clean verify
~~~

Maven Compiler Plugin translates the `release` property into `javac`'s `--release` option. Use a plugin version that supports this property and inspect build logs to verify that the compiler actually receives the expected release.

Do not configure `maven.compiler.source` and `maven.compiler.target` alone as a substitute for `--release` when building with a newer JDK for an older runtime.

## 8. Gradle Configuration

With Gradle Kotlin DSL, you can declare both toolchain and release:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(24)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 17
}
~~~

In this example:

- The toolchain selects JDK 24 to run the compiler.
- `options.release = 17` restricts APIs, syntax, and bytecode to Java 17.

This setup allows building with a newer compiler while still checking compatibility with Java 17.

If you want to use JDK 17 as the compiler toolchain, change `languageVersion` to 17. Either way, explicitly configure `release` so the compatibility target is clear in the build.

With Groovy DSL, the equivalent configuration is:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(24)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
~~~

## 9. --release Does Not Control All Dependencies

`--release` restricts the Java platform APIs used by the compiler when compiling the current source code. It does not automatically verify whether all third-party libraries are compatible with the target runtime.

For example, a project targets Java 17 yet adds a library that only supports Java 21. Application code may compile if the library's public types and methods look compatible at compile time, yet at runtime on Java 17 the library may fail due to newer bytecode or APIs.

Check separately:

- Minimum Java version supported by each dependency.
- Bytecode version of dependencies.
- Transitive dependencies and runtime dependencies.
- Newer JDK APIs called by dependencies.
- Libraries using reflection, `MethodHandle`, `Class.forName`, or service loading.
- Native libraries and OS-dependent components.

If a dependency's class file has a version higher than the target JVM supports, the runtime may throw `UnsupportedClassVersionError`. If a dependency calls an API missing on the target runtime, linkage errors may appear when that execution path runs.

Read dependency metadata/release notes, manage versions via dependency management, and run tests on the exact lowest supported JDK.

## 10. Cases --release Cannot Fully Detect

Some APIs are used in ways that cannot be verified solely by the compiler's static type analysis:

- Class or method names constructed as strings and loaded via reflection.
- Methods looked up via `MethodHandles` or reflection.
- Providers discovered via `ServiceLoader` and module layers.
- Classes or resources loaded from external configuration.
- Code generated and compiled at runtime.
- Native code calling back into Java or using OS APIs.

For example:

~~~java
Class<?> type = Class.forName("com.acme.runtime.NewFeature");
~~~

The compiler cannot know whether this class-name string exists on the target runtime. When running on an older Java version, `ClassNotFoundException` may occur.

For these cases, perform integration tests on the target runtime, check configurations, and add dependency/API checks with appropriate tools.

## 11. Preview Features and Releases

Preview language features are enabled with `--enable-preview`. Preview features are supported only for the matching JDK compiler release; preview features from a newer JDK cannot be used to build a compatibility commitment for an older runtime.

For example, when trying a preview feature on JDK 24:

~~~bash
javac --release 24 --enable-preview -d out src/PreviewExample.java
java --enable-preview -cp out PreviewExample
~~~

Do not use preview features in artifacts requiring broad compatibility if the target runtime is not the matching preview release. Preview APIs and language features may change or be removed before becoming finalized.

## 12. Inspecting Bytecode and Dependencies After Build

You can use `javap` to view the class-file version:

~~~bash
javap -verbose out/com/acme/App.class
~~~

Look for the `major version` line. Common values:

| Java release | Class file major version |
|---|---:|
| Java 8 | 52 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 24 | 68 |

Checking the major version only confirms bytecode format. It does not prove that all referenced APIs exist on the target runtime. Therefore, use `--release` at compile time and runtime tests to verify actual behavior.

You can use `jdeps` to analyze dependencies and find references to JDK internal APIs:

~~~bash
jdeps --jdk-internals path/to/application.jar
~~~

`jdeps` provides additional dependency information; it does not replace `--release` and does not by itself prove which runtimes a third-party library supports.

## 13. Recommended CI Workflow

A compatibility verification pipeline can perform:

1. Select a build JDK supported by the project.
2. Compile all source sets with `--release` set to the lowest runtime.
3. Build dependencies and check their minimum Java versions.
4. Run unit tests on the lowest supported JDK.
5. Run integration tests on target runtime JDKs.
6. Test execution paths involving reflection, `ServiceLoader`, JNI, and dynamic configuration.
7. Check class-file versions of artifacts when external dependencies are included.
8. Publish the artifact along with the tested minimum runtime information.

Example test matrix:

| Build | Runtime Test | Purpose |
|---|---|---|
| JDK 24 with --release 17 | JDK 17 | Confirm minimum compatibility level |
| JDK 24 with --release 17 | JDK 21 | Confirm execution on a newer runtime |
| JDK 24 with --release 17 | JDK 24 | Verify current build/runtime environment |

Do not run tests only on the latest JDK. If the product commits to Java 17, testing on Java 17 is mandatory to catch dependency or runtime behavior not checked by `--release`.

## 14. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Code calling newer API still compiles | Only `-source` and `-target` were used | Switch to `--release` |
| `--release` reports `cannot find symbol` | API does not exist in the selected release | Use an older API or raise the minimum runtime |
| `--release` not recognized | Using a JDK 8 or older compiler | Use JDK 9+ to build |
| Dependency causes `UnsupportedClassVersionError` | Dependency bytecode is newer than runtime | Pick a compatible dependency or upgrade runtime |
| `NoSuchMethodError` on customer machine | Dependency or code calls API missing on runtime | Compile with `--release` and test on minimum runtime |
| Reflection code fails despite compile passing | Class/method names loaded dynamically; compiler cannot check | Add integration tests and verify configuration |
| Local build passes but CI fails | Toolchain or release configuration differs | Pin toolchain and release configuration in the build |
| Preview API fails on another runtime | Preview is tied to a specific release | Do not ship preview features as stable compatible APIs |

## 15. Pre-Release Checklist

- [ ] Lowest supported runtime has been determined.
- [ ] `javac --release` configured according to that runtime.
- [ ] `-source` and `-target` alone are not used in place of API checking.
- [ ] Build tool passes the proper release option.
- [ ] No calls to APIs added after the target release.
- [ ] Third-party dependencies support the minimum runtime.
- [ ] Reflection, `MethodHandle`, `ServiceLoader`, and dynamically loaded code have been tested.
- [ ] Artifact class-file versions checked where needed.
- [ ] Tests executed on the lowest supported JDK.
- [ ] No reliance on preview features where broad compatibility is needed.
- [ ] Toolchain and CI configuration are aligned.

## References

- [javac Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html)
- [Java Compiler API and --release — JEP 247](https://openjdk.org/jeps/247)
- [Java SE 21 List API — getFirst](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html)
- [Maven Compiler Plugin — compile using --release](https://maven.apache.org/plugins/maven-compiler-plugin/)
- [Gradle Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html)