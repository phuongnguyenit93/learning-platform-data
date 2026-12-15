# Choosing a Target Class File Version Compatible with the Runtime Environment

A Java application can be compiled with a newer JDK while still needing to run on an older JDK. To achieve this, you must select the **lowest Java version that the deployment environment must support** and compile all source code against that level. The class file version determines whether the JVM can read the bytecode; the APIs used at compile time determine whether the program can invoke classes and methods that exist on the target runtime.

Currently, JDK 27 is the latest GA release; JDK 28 is in Early Access. Java 23 corresponds to class-file major version 67, and Java 27 is 71. When using a newer compiler to release for Java 23, the standard option is `javac --release 23`.

## 1. What Is a Class File Version?

Every `.class` file has a header identifying the format and two version fields:

- `magic`: the value `0xCAFEBABE`, confirming this is a Java class file.
- `minor_version`: the minor version, including a special value reserved for preview features.
- `major_version`: the major version of the class file format.

The JVM checks these fields when loading a class. A runtime can typically read class files from older Java versions that it supports, but cannot load a class file format generated for a newer version that it does not yet support.

For example, JDK 23 supports class file major version 67. If a library is compiled by default with JDK 27, its classes normally have major version 71. When the application runs on JDK 23, the JVM may fail while loading the class and throw `UnsupportedClassVersionError`.

## 2. Common Major Versions Table

| Java release | Class-file major version | Status |
| --- | ---: | --- |
| Java 8 | 52 | Stable |
| Java 11 | 55 | Stable |
| Java 17 | 61 | Stable |
| Java 21 | 65 | Stable |
| Java 22 | 66 | Stable |
| Java 23 | 67 | Stable |
| Java 24 | 68 | Stable |
| Java 25 | 69 | Stable |
| Java 26 | 70 | Stable |
| Java 27 | 71 | Latest GA release at time of writing |
| Java 28 | 72 | JDK Early Access; not yet a production GA baseline |

From Java 9 onward, the major version increments by one with each Java feature release. JDK 27 supports major versions 45 through 71; JDK 28 Early Access already defines major version 72. This table helps you read errors and inspect artifacts, though you should never set the major version by manually editing bytes inside a `.class` file.

## 3. Choosing the Lowest Supported Runtime

The target version should come from the actual runtimes in your deployment environment, for example:

| Deployment Environment | Recommended Compilation Level | Expected Major Version |
| --- | --- | ---: |
| All servers running JDK 17 | `--release 17` | 61 |
| Some servers still running JDK 21 | `--release 21` | 65 |
| Systems standardized on JDK 23 | `--release 23` | 67 |
| Running only JDK 27 | `--release 27` | 71 |

Do not set the target to the JDK version installed on the build machine if production servers run a lower version. For example, if building on JDK 27 while the application must run on JDK 21, compile targeting Java 21.

Choosing a lower level broadens the range of runtimes that can execute the application, but you must weigh the language features and APIs you need. If the source code requires an API introduced in JDK 25, you cannot simply lower the major version to 65 and expect that API to exist on JDK 21. In that case, you must either pick an alternative API or raise the product's minimum runtime.

## 4. Using `javac --release` to Select the Right Baseline

`--release N` is the preferred approach when using a newer JDK to compile for an older Java release. This option simultaneously:

1. Applies the language rules of release `N`.
2. Generates class files compatible with release `N`.
3. Restricts the program to the Java SE and JDK APIs provided in release `N`.

For example, compiling an application for Java 23 using JDK 27:

```bash
javac --release 23 -d out src/com/example/Main.java
```

Normal output classes will have major version 67 and minor version 0. The program also cannot accidentally invoke a JDK method introduced only in Java 24, 25, or later.

If the baseline is Java 21:

```bash
javac --release 21 -d out src/com/example/Main.java
```

If the baseline is Java 17:

```bash
javac --release 17 -d out src/com/example/Main.java
```

Do not combine `--release` with `--source` or `--target`; `--release` already encompasses those options along with the corresponding APIs. Which release values a compiler supports depends on the `javac` version; you can check with `javac --help`.

## 5. Why Using Only `-source` and `-target` Is Not Enough

The two older options still have distinct meanings:

- `--source N` selects the syntax and language rules of Java `N`.
- `--target N` selects the output class file format compatible with Java `N`.

However, `--target` does not restrict the APIs visible to the compiler. If you use JDK 27 and pass only `--source 21 --target 21`, the source code can still reference a method that exists only in JDK 27. The class file may carry major version 65, yet when running on JDK 21, the JVM can still encounter `NoSuchMethodError` or `NoClassDefFoundError` when that code path executes.

```bash
# Selects only syntax and class format; does not restrict JDK 21 APIs.
javac --source 21 --target 21 -d out src/com/example/Main.java

# Selects syntax, class format, and APIs of Java 21.
javac --release 21 -d out src/com/example/Main.java
```

If you are forced to use `--source` and `--target`, you must supply the exact platform classes of the target runtime. On JDK 9 and later, `javac` provides the `--system` option to point to the corresponding JDK; on JDK 8 and earlier, platform classes are configured differently. This manual configuration is more error-prone than `--release`, so use it only for special requirements that `--release` cannot satisfy.

## 6. Preview Features Change the Minor Version

Since Java 12, class files using preview features carry a special minor version of `65535`. For example:

| Class-file version | Meaning |
| --- | --- |
| `67.0` | Regular Java 23 class file |
| `67.65535` | Class file depending on Java 23 preview features |
| `71.0` | Regular Java 27 class file |
| `71.65535` | Class file depending on Java 27 preview features |

A class file with minor version `65535` can only be loaded by the exact Java release that produced it and only when preview features are enabled on the runtime. Therefore, a Java 23 `67.65535` class file cannot run on JDK 27, even when JDK 27 is launched with `--enable-preview`. Preview features may change or be removed between releases, so preview class files are tied to an exact release.

Example compiling and running code using JDK 27 preview features:

```bash
javac --enable-preview --release 27 -d out src/com/example/Main.java
java --enable-preview -cp out com.example.Main
```

You cannot pass `--enable-preview` to ask a JDK 27 compiler to emit class files depending on Java 23 preview features. Preview can only be enabled for the release of the compiler itself. For libraries or applications meant for long-term deployment across multiple runtimes, avoid depending on preview features.

## 7. Class-File Version Does Not Guarantee All Dependencies Are Compatible

`--release` controls only the compilation of source files in that compiler invocation. It does not recompile or downgrade class files of third-party libraries.

An application may have main classes at major version 61 and still fail to run on JDK 17 if a dependency contains classes at major version 69. Every class loaded at runtime must have a format supported by the target runtime. You should verify:

- Whether chosen frameworks, libraries, and plugins support the minimum runtime.
- Whether transitive dependencies contain class files newer than the baseline.
- Whether annotation processors, bytecode enhancers, agents, and packaging tools generate class files matching the running JDK version.
- Whether invoked JDK APIs exist on the minimum runtime.
- Whether dynamically loaded code paths, reflection, service providers, and native integrations are tested on the target runtime.

In particular, a bytecode generator library may emit class files newer than the JDK running the application if it defaults to the build JDK's class format or uses its own configuration. Check the target configuration of every bytecode-generating tool, not just `javac`.

## 8. Inspecting Generated Class Files

### Using `javap`

`javap -verbose` displays both the minor and major versions:

```bash
javap -verbose -classpath out com.example.Main
```

In the output, look for two lines similar to:

```text
minor version: 0
major version: 67
```

If the result is `67.0`, the class file uses the standard Java 23 format. If the minor version is `65535`, the class file depends on preview features of the corresponding release.

### Inspecting with the Class-File API

The Class-File API is the standard API for reading, generating, and transforming class files. It was a preview feature in JDK 22 (JEP 457), a second preview in JDK 23 (JEP 466), and became stable in **JDK 24** via JEP 484. On JDK 24 and later, you can read a class file's version using `ClassModel`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class InspectClassVersion {
    public static void main(String[] args) throws Exception {
        Path classPath = Path.of("out/com/example/Main.class");
        ClassModel model = ClassFile.of().parse(classPath);

        System.out.printf(
            "major=%d, minor=%d%n",
            model.majorVersion(),
            model.minorVersion()
        );
    }
}
```

The Class-File API also provides `ClassFile.latestMajorVersion()` to report the latest major version supported by the current runtime. The API is well suited for bytecode analysis or transformation tools. However, parsing and transforming a class file does not automatically turn a class written for a newer JDK into one compatible with an older JDK.

## 9. Do Not Downgrade Versions by Editing the Header

Do not edit the two `major_version` bytes in the header directly to make an older JVM accept a newer class file. Changing the version number does not remove constant-pool structures, bytecode instructions, attributes, or verification rules supported only by newer runtimes.

For example, a class file might use a bytecode instruction or attribute introduced after Java 17. If you merely change the major version from 69 down to 61, JDK 17 still will not understand the new construct and may report an error when reading or verifying the class. The Class-File API can transform bytecode elements, but a backward-compatibility transformation must replace or remove every new construct with an older equivalent while revalidating the bytecode and APIs used. That is real backporting work, not a header edit.

If you have the source code, recompile with the appropriate `--release`. If you have only bytecode, you need a backporting pipeline that understands bytecode semantics, dependencies, and class format; and it must be tested on the target JVM.

## 10. Configuring the Target in Build Tools

With modern Maven Compiler Plugin, configure the release using the `maven.compiler.release` property:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

With the Gradle Java plugin, set `options.release` on compilation tasks:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release = 21
}
```

Toolchains and releases serve two different purposes. A toolchain selects the JDK used to run the compiler and related tools; `release` selects the language level, APIs, and class-file target of the artifact. You can build with a JDK 27 toolchain while still emitting class files for Java 21 using `--release 21` or the equivalent build tool setting.

## 11. Workflow for Choosing and Verifying the Target Version

1. Identify the lowest JDK present in production, containers, user machines, and CI environments that must be supported.
2. Verify that frameworks, dependencies, and bytecode tools support that runtime.
3. Set `--release` to the exact Java feature version of the lowest runtime.
4. Avoid preview features if the artifact needs to run across different releases or have a long lifecycle.
5. Inspect major/minor versions using `javap -verbose` or the Class-File API.
6. Check every class in the artifact and its dependencies, not just the entry-point class.
7. Run integration tests on the exact lowest supported JDK.
8. Test additionally on newer JDKs to catch warnings, behavioral changes, or future compatibility issues.

For instance, if an application is built on JDK 27 but must run on Java 23, configure `--release 23`, verify that class files have version `67.0`, confirm dependencies support Java 23, and run tests using JDK 23 itself. Only when all of these steps align can you conclude the artifact is compatible with the target runtime.

## References

- [The `javac` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--release`, `--source`, `--target`, and compiling for older releases.
- [The Java Virtual Machine Specification, §4.1 — Java SE 27](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html#jvms-4.1) — class file structure, major/minor versions, and preview minor versions.
- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — major version constants, parse, transform, and verify.
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html) — `majorVersion()` and `minorVersion()`.
- [ClassFileVersion — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFileVersion.html) — modeling class file versions and the meaning of minor version `65535`.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — Class-File API standardized in JDK 24.
- [ClassFile — Java SE 28 Early Access API](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/lang/classfile/ClassFile.html) — version constants in JDK 28 Early Access; documentation subject to change.
