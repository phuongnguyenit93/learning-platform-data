# Purpose of javac --release

The **--release** option of **javac** enables compiling source code with a newer JDK while constraining the output to a selected Java SE version. It combines three requirements into a single option: Java language rules, bytecode format, and the supported public API surface of the target version.

For example, using JDK 24 to compile an application for Java 17:

~~~bash
javac --release 17 -d out src/Main.java
~~~

The compiler checks syntax according to Java 17, generates Java 17-compatible class files, and permits only Java SE APIs present in version 17. This is the primary purpose of **--release**: catching accidental use of syntax or APIs newer than the Java version the application commits to support.

## 1. The Problem When Using Only -source and -target

Before **--release**, many projects used two options:

- **-source**: selects the Java syntax/language version accepted by the compiler.
- **-target**: selects the bytecode/class-file version generated.

For example:

~~~bash
javac -source 11 -target 11 -d out src/Main.java
~~~

These two options do not by themselves restrict the API set visible to the compiler. If the compiler runs on JDK 24, code can reference a method introduced in Java 15 while still producing a class file stamped with the Java 11 version. That class may compile successfully yet throw **NoSuchMethodError** when executed on Java 11.

This is the gap between bytecode compatibility and API compatibility. An older class-file version does not mean every API it calls exists on the older runtime.

JDK 24.0.2 verified this difference:

- **-source 11 -target 11** still compiles an example using **String.stripIndent()**, accompanied by a warning about system modules.
- **--release 11** rejects the same source code because that API did not exist in Java 11.

Therefore, when building with a newer JDK for an older Java release, **--release** is usually the better choice.

## 2. What Does --release Control?

When running:

~~~bash
javac --release 17 ...
~~~

the compiler applies three checks simultaneously:

| Component | What Is Restricted |
|---|---|
| Source language | Syntax and language features permitted in Java 17 |
| Target class file | Bytecode generated in a Java 17-compatible format |
| Platform API | Only public, supported APIs of Java SE 17 are permitted to be referenced |

These three restrictions complement one another. Restricting only the source language still leaves newer APIs visible to the compiler. Restricting only the target bytecode allows class files to contain references to methods missing on the older runtime.

**--release** was introduced in JDK 9 to provide a more reliable way to perform cross-version compilation. It is useful for applications that must run on a Java release lower than the JDK used to build them, as well as for libraries that want to declare a clear minimum supported Java version.

## 3. Differences Among --release, --source, and --target

| Option | Syntax / Language | Bytecode Version | Platform API Set |
|---|---:|---:|---:|
| **--source 17** | Java 17 | Default target if unspecified | APIs of the JDK running the compiler |
| **--target 17** | Default source if unspecified | Java 17 | APIs of the JDK running the compiler |
| **-source 17 -target 17** | Java 17 | Java 17 | APIs of the JDK running the compiler |
| **--release 17** | Java 17 | Java 17 | Public, supported APIs of Java SE 17 |

Key points to remember:

- **--source** and **--target** remain valid options when individual dimensions need separate control.
- Using **-source/-target** alone does not guarantee API compatibility with the target runtime.
- **--release N** bundles all three goals into a single option and avoids manual configuration of the corresponding boot/platform APIs.
- Do not combine **--release** with **--source** or **--target** in the same command.
- Do not treat **--release** as a way to switch installed JDKs. The compiler is still the compiler of the running JDK.

On JDK 24, the list of releases supported by the compiler is displayed with:

~~~bash
javac --help
~~~

The list varies by JDK version. JDK 24.0.2 supports **--release 8** through **--release 24**. Do not assume every compiler supports every historical release; check the list reported by the compiler in your build environment.

## 4. Example: Compiling for Java 17 Using JDK 24

Suppose a project must run on Java 17 or later, while the build machine has JDK 24 installed.

Structure:

~~~text
project/
  src/
    ApiLevel.java
  out/
~~~

**File src/ApiLevel.java:**

~~~java
public final class ApiLevel {
    public static void main(String[] args) {
        String text = "  Java 17  ";
        System.out.println(text.stripIndent().strip());
    }
}
~~~

The **String.stripIndent()** method has existed since Java 15. Thus, this API exists in Java 17 but does not exist in Java 11.

Compile with JDK 24, targeting Java 17:

~~~bash
javac --release 17 -d out src/ApiLevel.java
~~~

Run using the JDK 24 runtime:

~~~bash
java -cp out ApiLevel
~~~

Output:

~~~text
Java 17
~~~

The compilation succeeds because both the syntax and the API fall within Java 17. Running on JDK 24 demonstrates that Java 17 class files still run on a compatible newer runtime.

Inspect the class-file version:

~~~bash
javap -verbose -classpath out ApiLevel
~~~

The top of the output shows:

~~~text
public final class ApiLevel
  minor version: 0
  major version: 61
~~~

Major version **61** corresponds to the Java 17 class-file format.

## 5. Example: --release Detects APIs Newer Than the Target Version

Keeping **ApiLevel.java** unchanged, try compiling for Java 11:

~~~bash
javac --release 11 -d out11 src/ApiLevel.java
~~~

The compiler reports an error similar to:

~~~text
error: cannot find symbol
        System.out.println(text.stripIndent().strip());
                               ^
  symbol:   method stripIndent()
  location: variable text of type String
~~~

This is the expected result. The compiler checks the program as if only Java 11 APIs were available, so it disallows using a method added in Java 15.

If you replace the command with:

~~~bash
javac -source 11 -target 11 -d out11 src/ApiLevel.java
~~~

JDK 24 can compile it successfully because the compiler still sees JDK 24 APIs. That does not prove the class can run on Java 11; the Java 11 runtime lacks **String.stripIndent()** and may throw **NoSuchMethodError** when executing that statement.

Do not rely on lowering the class-file version to infer API compatibility. Use **--release** so the compiler checks both.

## 6. Which APIs Are Allowed When Selecting a Release?

When selecting **--release N**, the compiler checks against the public, supported APIs of Java SE release N. Internal implementation details of the JDK do not become valid APIs merely because they exist in the installed JDK.

For example:

- **--release 8** restricts to Java SE 8 APIs.
- **--release 11** allows APIs added in Java 9, 10, and 11 if they belong to Java SE and are present in release 11.
- **--release 17** allows Java SE APIs present in release 17, including APIs added in earlier releases.
- **--release 24** allows Java SE 24 APIs supported by the compiler.

Certain extension packages or vendor-specific APIs are not part of the guaranteed Java SE API surface. If an application depends on APIs specific to a JDK distribution, verify compatibility separately with the vendor and deployment runtime.

**--release** is also not an analyzer for every dependency in the product. It checks references visible to the compiler during that compilation pass. Dependency JARs, dynamically loaded code, reflection, JNI, and external modules/plugins must be verified through appropriate separate steps.

## 7. Using --release in Multi-Module Projects

For modular applications, **--release** can be used together with the module source path:

~~~bash
javac --release 17 \
    --module-source-path src \
    -d mods \
    -m com.example.app
~~~

Both the module descriptor and source code must conform to the capabilities of the target Java release. If a module uses an API introduced in Java 21, compiling with **--release 17** will fail at that reference.

A multi-module project sharing the same minimum Java requirement should standardize on a single release target. If individual modules have different targets, clearly define the bytecode/API boundaries between them and ensure modules used at runtime do not require a newer version than the shared runtime.

**--release** does not replace declaring dependencies in **module-info.java**. The **requires**, **exports**, **opens** directives and the module path serve their own roles in JPMS.

## 8. Preview Features and Release Target Limitations

Preview features are tied to a specific Java version. Modern compilers allow combining **--enable-preview** with **--release** of the current feature release itself, for example on JDK 24:

~~~bash
javac --release 24 --enable-preview -d out src/PreviewExample.java
~~~

When the source code actually uses a preview feature, run the class with a runtime of the same release and preview enabled:

~~~bash
java --enable-preview -cp out Main
~~~

Do not use a JDK 24 preview feature and expect the class to run on Java 17. **--release 17** cannot enable preview features from another release. If the product requires compatibility with a stable Java release, avoid depending on preview features in that artifact.

## 9. Options That Should Not Be Combined with --release

**--release** is designed to validate against the APIs of a specific Java SE release. Therefore, it cannot be combined with **--source** or **--target**:

~~~bash
javac --release 17 --source 17 Main.java
~~~

The command above is rejected with the message:

~~~text
error: option --source cannot be used together with --release
~~~

The **--release** option also disallows using **--add-exports** to expose packages of system modules when compiling for a specific release. If code depends on JDK internal APIs, look for public alternative APIs and reassess the design; do not treat opening internal packages as a long-term compatibility solution.

To check the exact constraints of the compiler in use, run:

~~~bash
javac --help
javac --help-extra
~~~

Avoid copying settings from legacy build scripts without checking them. Legacy options such as **-bootclasspath** or **-profile** are not the standard approach today for configuring API compatibility when the compiler supports **--release**.

## 10. --release Does Not Replace Selecting a JDK Toolchain

There are two separate decisions:

1. Which JDK/compiler is used to perform the build?
2. Which Java release must the artifact be compatible with?

For example, the build machine uses JDK 24 while the application supports Java 17:

~~~bash
javac --release 17 -d out src/Main.java
~~~

This command still runs the JDK 24 compiler. **--release 17** controls the compilation target; it does not replace the compiler with javac 17.

If you need to reproduce a build using the exact JDK 17 compiler, configure a dedicated toolchain. This may be necessary when investigating compiler differences, annotation processors, build plugins, or vendor-specific behavior.

A common Maven configuration sets release in the compiler plugin:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

With Gradle Kotlin DSL, you can set release on `JavaCompile`:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

When using a build tool, verify the toolchain executing the compiler and check the build logs to confirm the intended release target is passed.

## 11. What --release Does Not Guarantee

A successful compilation with **--release 17** provides strong evidence regarding source, bytecode, and Java SE APIs at compile time. However, it does not guarantee that the entire product will run on every Java 17 runtime.

Factors that still require verification:

- Third-party dependencies may require Java 21 or newer.
- Reflection can look up classes/methods by name and is not fully checked by the compiler.
- JNI/native libraries must be compatible with the operating system, architecture, and runtime.
- Service providers, resources, configurations, and plugins must be packaged properly.
- Behavior of TLS, charsets, timezones, security providers, and operating systems may differ.
- Annotation processors or build plugins run in the JDK environment used for building and must be managed separately.
- Dynamically generated or externally loaded code may not pass through the same **--release** check.

Therefore, building with **--release** must be paired with testing on the minimum supported runtime and checking dependencies within the distribution artifact.

## 12. Process for Choosing a Release Target

Before configuring the build, determine the lowest Java version the product commits to support. Then:

1. Choose the release target matching the support commitment.
2. Verify the current compiler supports that release using **javac --help**.
3. Use **--release N** for all modules sharing the same baseline.
4. Build all internal dependencies and check third-party dependencies.
5. Run tests on an actual Java N runtime, not solely on the newer JDK on the build machine.
6. Verify class-file versions with **javap -verbose** when validating artifacts.
7. Record the release target in build configuration so CI and developer machines use it consistently.

Example verification matrix:

| Goal | Verification Method |
|---|---|
| Java language matches release | Compile with **--release N** |
| Bytecode matches release | Check major version with **javap -verbose** |
| No newer APIs used | Compile with **--release N** |
| Compatible dependencies | Check metadata/bytecode and build/test on runtime N |
| Application actually runs | Integration tests on JDK/runtime N |

## 13. Pre-Release Checklist

- [ ] Minimum supported Java version is identified.
- [ ] **javac --release N** is used instead of only lowering **-source/-target**.
- [ ] Current compiler supports release N.
- [ ] **--release** is not combined with **--source** or **--target**.
- [ ] Verified that Java SE APIs newer than the target release are rejected.
- [ ] Bytecode version checked where needed.
- [ ] Dependencies and annotation processors reviewed separately.
- [ ] No reliance on preview features if the artifact must run on other releases.
- [ ] Tests executed on the lowest supported runtime.
- [ ] Build tool/CI records the same release target.

## 14. References

- [Java SE 24 — javac compiler options](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html)
- [Java SE 24 API — Java Compiler](https://docs.oracle.com/en/java/javase/24/docs/api/java.compiler/module-summary.html)
- [JEP 247 — Compile for Older Platform Versions](https://openjdk.org/jeps/247)
- [Java SE 24 — javap tool reference](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javap.html)