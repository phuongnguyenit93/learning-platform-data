# Auditing Dependency Bytecode and Class-Generating Tools (Java 15 and Modern JDKs)

> **Parent topic: Compatibility and Builds.** An application can compile successfully yet fail at runtime because a library's `.class` files are too new, an annotation processor did not generate all expected classes, a library changed a method signature, or a bytecode generator such as ASM/Byte Buddy does not yet support a newer class-file version. To build a compatible Java application, checking `App.class` alone is not enough: you must check **the compiler JDK, target JDK, direct/transitive dependencies, multi-release JARs, build-time generated classes, runtime-transformed/defined bytecode, and the actual deployed artifact**.

**Java 15 milestone:** class-file major `59`. This lesson uses Java 15 as historical context, while favoring Java 17+ for runnable examples, and the guidance still applies to JDK 21/25/26/27. Using an out-of-support JDK 15 for new application deployments is not recommended.

## 1. Things to distinguish

A typical pipeline:

~~~text
Java sources
    │
    ├─ javac --release 17 -> application classes, major 61
    ├─ dependency JAR A -> class major 61
    ├─ dependency JAR B -> class major 65 (Java 21!)
    ├─ annotation processors -> generated .java / .class
    ├─ bytecode enhancement -> transformed .class
    └─ packaging -> final JAR/WAR/container image
                                  │
                                  ▼
                          Actual Java 17 runtime
~~~

**Four primary compatibility boundaries:**

| Check layer | Question | Typical failure |
| --- | --- | --- |
| **Class-file format** | Does the target JVM understand the class major/minor version? | `UnsupportedClassVersionError` |
| **JDK/API** | Does the class call an API introduced only in a newer JDK? | `NoSuchMethodError` or `NoClassDefFoundError` |
| **Binary linkage** | Do the methods/fields/classes the app compiled against exist at runtime? | `NoSuchMethodError`, `NoSuchFieldError` |
| **Generated/runtime code** | Do processors, proxies, agents, and enhancers emit valid bytecode? | `VerifyError`, `ClassFormatError`, ASM/parser errors |

**A valid major version is a necessary, not sufficient, condition.** An application containing only major 61 classes can still fail if the runtime JAR differs from the compile-time JAR or reflective access is denied. A static scanner also cannot see all classes generated dynamically while the application runs.

## 2. Class-file header, major, and minor

The first eight bytes of a class file per JVMS §4.1:

~~~text
Offset  Size  Field
0       4     magic = CA FE BA BE
4       2     minor_version (unsigned big-endian)
6       2     major_version (unsigned big-endian)
8       ...   constant pool and remaining components
~~~

Example:

~~~text
CA FE BA BE 00 00 00 3D ...
            minor major: 0x003D = 61 = Java 17
~~~

| Java release | Class major |
| ---: | ---: |
| 8 | 52 |
| 11 | 55 |
| **15** | **59** |
| 17 | 61 |
| 21 | 65 |
| 24 | 68 |
| 25 | 69 |
| 26 | 70 |
| 27 | 71 |

These milestones come from the Java Virtual Machine Specification version table, not a library's release number. Class major 61 requires a runtime supporting Java 17 class files or newer. A Java 15 runtime supports only up to major 59.

**Minor version and preview:** For class major 56 (Java 12) and above, minor is normally `0`; minor `65535` indicates a class using preview features of that **exact Java release**. For example, a `61.65535` class requires a Java 17 JVM with preview enabled; you cannot use a Java 21 JVM with `--enable-preview` to load a Java 17 preview class. Do not ship preview class files in a library promising multi-release Java support.

**Never edit the 2 major bytes in a hex editor to backport.** The compiler may emit constant-pool entries, instructions, attributes, stack map frames, or runtime semantics that older JVMs do not understand. To support an older runtime, compile/maintain the code and dependencies for the proper target and test on it directly.

## 3. Diagnosing from exceptions

| Exception/Symptom | Likely cause | What to inspect? |
| --- | --- | --- |
| `UnsupportedClassVersionError` | JVM encountered too-high class major or mismatched preview class | `java -version`, class minor/major |
| `ClassFormatError` | Invalid class bytes | Generator, transformer, header, constant pool |
| `VerifyError` | Bytecode violates type/stackmap/control-flow rules | ASM/Byte Buddy/agent version, verifier |
| `NoSuchMethodError` | Compile-time API and runtime API mismatch | Method descriptor, dependency convergence |
| `NoSuchFieldError` | Field missing or descriptor changed | Runtime JAR and binary ABI |
| `AbstractMethodError` | Incompatible interface/class implementation | Library versions, linkage |
| `ClassNotFoundException` | ClassLoader could not find the class | Classpath, packaging, module path |
| `NoClassDefFoundError` | Dependency could not be loaded/initialized | Root cause, transitive JARs, and runtime |
| `InaccessibleObjectException` | Reflection blocked by strong encapsulation | Framework update, JPMS access |
| `IllegalAccessError` | Invalid bytecode access | Module/package/visibility and ABI |
| `Unsupported class file major version 70` from ASM | Parser tool is too old, not necessarily the JVM | Stack trace, ASM/Byte Buddy version |
| Generated class does not exist | Processor did not run or was not packaged | Build logs, generated-src, output/classes |

**Record the full exception and class name** before choosing a fix. Do not lump everything together as "Java incompatibility."

## 4. Using built-in JDK tools

### 4.1. `javap`: version and bytecode of a class

~~~bash
# Standalone class file:
javap -verbose out/com/example/MyClass.class

# Class inside a JAR:
javap -verbose -classpath library.jar com.example.MyClass
~~~

In the output, inspect `minor version`, `major version`, methods, descriptors, constant pool, flags, and attributes. `javap` does not automatically scan every class in a JAR or the whole dependency graph; it displays only the requested classes.

### 4.2. `jar`: actual archive and multi-release consistency

~~~bash
jar --list --file library.jar
jar --validate --file library.jar
~~~

`jar --list` reveals classes, module descriptors, manifests, services, resources, and `META-INF/versions/N` paths. `jar --validate` can report duplicate ZIP entry names, invalid entry names, and certain API consistency violations in multi-release JARs. **It does not prove that the library has completely sound binary linkage or security.**

### 4.3. `jdeps`: package/class/module-level dependencies

~~~bash
jdeps --summary library.jar
jdeps --verbose:class --class-path 'libs/*' app.jar
jdeps --jdk-internals app.jar
jdeps --multi-release 17 --summary library-mr.jar
~~~

`jdeps` helps detect dependencies on JDK internal APIs and static dependencies, yet **cannot fully see** reflection, runtime `ServiceLoader` configuration, JNI, or dynamic/hidden classes. For JARs containing multiple versions, always specify `--multi-release N` to avoid misinterpreting the target.

### 4.4. `javac --release`: what it guarantees and its limits

~~~bash
javac --release 17 -encoding UTF-8 \
    -d out src/com/example/App.java
~~~

`--release 17` enforces:
1. Java 17 language rules.
2. Java 17 class-file target (typically major 61).
3. Allowed **Java 17 JDK platform APIs**.

Unlike `-source 17 -target 17` alone, `--release` restricts the target JDK API surface. However, it **does not recompile dependency JARs**. If a class in `library.jar` already has major 65, an `App.class` with major 61 still cannot make a Java 21 library run on Java 17.

The `--release` values supported by a newer `javac` include the current release and several older ones; do not assume `--release 15` will remain present in every future JDK. Check `javac --help` and use an appropriate toolchain.

## 5. Example 1: a program to audit class files in a JAR

Let us write a zero-dependency Java 17 scanner. It uses `ZipFile` to read every physical `.class`, verifies magic/major/minor, reads the `Multi-Release: true` manifest attribute, selects classes for a target Java version, and prints the results. It also intentionally rejects **preview class files** when checking in without-preview mode.

**File `ClassFileVersionAudit.java` (standalone Java 17+):**

~~~java
import java.io.DataInputStream;
import java.nio.file.Path;
import java.util.Enumeration;
import java.util.Map;
import java.util.TreeMap;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.jar.Manifest;

public class ClassFileVersionAudit {
    record Entry(String path, String logical, int layer,
                 int minor, int major) {}

    static Entry read(ZipFile zip, ZipEntry zipEntry)
            throws Exception {
        String path = zipEntry.getName();
        int layer = 0;
        String logical = path;
        String prefix = "META-INF/versions/";

        if (path.startsWith(prefix)) {
            String rest = path.substring(prefix.length());
            int slash = rest.indexOf('/');
            if (slash < 0) return null;
            try {
                layer = Integer.parseInt(
                        rest.substring(0, slash));
            } catch (NumberFormatException ignored) {
                return null;
            }
            if (layer < 9) return null;
            logical = rest.substring(slash + 1);
        }

        try (DataInputStream in = new DataInputStream(
                zip.getInputStream(zipEntry))) {
            if (in.readInt() != 0xCAFEBABE) {
                throw new IllegalArgumentException(
                        "Bad class magic: " + path);
            }
            int minor = in.readUnsignedShort();
            int major = in.readUnsignedShort();
            return new Entry(path, logical, layer, minor, major);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: ClassFileVersionAudit jar targetRelease");
        }
        int target = Integer.parseInt(args[1]);
        if (target < 9) {
            throw new IllegalArgumentException(
                    "target must be >=9");
        }

        try (ZipFile zip =
                     new ZipFile(Path.of(args[0]).toFile())) {
            ZipEntry mf = zip.getEntry("META-INF/MANIFEST.MF");
            boolean mr = false;
            if (mf != null) {
                try (var input = zip.getInputStream(mf)) {
                    Manifest manifest = new Manifest(input);
                    mr = "true".equalsIgnoreCase(
                        manifest.getMainAttributes()
                                .getValue("Multi-Release"));
                }
            }

            Map<String, Entry> selected = new TreeMap<>();
            int physical = 0;
            Enumeration<? extends ZipEntry> all = zip.entries();

            while (all.hasMoreElements()) {
                ZipEntry item = all.nextElement();
                if (item.isDirectory()
                        || !item.getName().endsWith(".class")) {
                    continue;
                }
                physical++;
                Entry e = read(zip, item);
                if (e == null) continue;

                if (e.layer() != 0
                        && (!mr || e.layer() > target)) {
                    continue;
                }

                Entry previous = selected.get(e.logical());
                if (previous == null
                        || e.layer() > previous.layer()) {
                    selected.put(e.logical(), e);
                }
            }

            System.out.println("multiRelease=" + mr);
            System.out.println("physicalClasses=" + physical);
            System.out.println("effectiveClasses=" +
                    selected.size());

            boolean compatible = true;
            for (Entry e : selected.values()) {
                boolean preview = e.minor() == 65535;
                boolean ok = e.major() <= target + 44
                        && (e.major() <= 55
                                || e.minor() == 0);
                compatible &= ok;

                System.out.println("class=" + e.logical()
                        + " source=" + e.path()
                        + " major=" + e.major()
                        + " minor=" + e.minor()
                        + " preview=" + preview
                        + " compatibleWithoutPreview=" + ok);
            }
            System.out.println(
                    "targetCompatibleWithoutPreview=" +
                    compatible);
        }
    }
}
~~~

Run after building a JAR to inspect:

~~~bash
javac --release 17 -encoding UTF-8 ClassFileVersionAudit.java
java ClassFileVersionAudit dependency.jar 17
~~~

**Important demo limitations:** It only inspects class-file headers of effective entries for targets `≥9`. It does not validate full class-file layout/stackmaps, module rules, public APIs in MR-JARs, signatures/trust, ZIP bomb limits, transitive dependencies, API ABI, or runtime generators. If a versioned entry's path is malformed, the demo skips it; in **production CI, reject malformed archives**. Do not use this demo as a scanner for untrusted inputs without safety limits.

## 6. Example 2: creating a multi-release JAR and checking per Java target

A **multi-release JAR** has manifest `Multi-Release: true` and class variants under `META-INF/versions/N/`. For target runtime `N`, the loader picks the highest variant version `≤N` before falling back to base. A Java 17 entry does not automatically prevent Java 11 from using the JAR **if the entry resides only in the versioned directory and the base is valid**.

### 6.1. Two versions with the same public API

**File `src/base/demo/LibApi.java`:**

~~~java
package demo;

public final class LibApi {
    public static String value() {
        return "base11";
    }
}
~~~

**File `src/v17/demo/LibApi.java`:**

~~~java
package demo;

public final class LibApi {
    public static String value() {
        return "variant17";
    }
}
~~~

From the directory containing both source files, using Bash:

~~~bash
mkdir -p out/base out/v17

javac --release 11 -d out/base src/base/demo/LibApi.java
javac --release 17 -d out/v17 src/v17/demo/LibApi.java

jar --create --file lib-mr.jar \
    -C out/base . \
    --release 17 -C out/v17 .

jar --create --file lib17.jar -C out/v17 .
jar --validate --file lib-mr.jar
jar --list --file lib-mr.jar

javap --multi-release 11 -verbose \
    -classpath lib-mr.jar demo.LibApi
javap --multi-release 17 -verbose \
    -classpath lib-mr.jar demo.LibApi

java ClassFileVersionAudit lib-mr.jar 11
java ClassFileVersionAudit lib-mr.jar 17
java ClassFileVersionAudit lib17.jar 15
~~~

Equivalent commands were verified on PowerShell/JDK 24, with `jar --validate` completing successfully. Bash uses `\` for line continuation; Windows PowerShell requires putting the command on one line or using its own continuation syntax.

### 6.2. Major output from `javap`

~~~text
javap --multi-release 11:
  major version: 55

javap --multi-release 17:
  major version: 61
~~~

Without `--multi-release`, `javap` may display the **base class** rather than the versioned class; in the JDK 24 test, the default read major 55. Always specify the target explicitly when auditing an MR-JAR.

### 6.3. Exact scanner stdout for the test JARs

**MR-JAR / target 11:**

~~~text
multiRelease=true
physicalClasses=2
effectiveClasses=1
class=demo/LibApi.class source=demo/LibApi.class major=55 minor=0 preview=false compatibleWithoutPreview=true
targetCompatibleWithoutPreview=true
~~~

**MR-JAR / target 17:**

~~~text
multiRelease=true
physicalClasses=2
effectiveClasses=1
class=demo/LibApi.class source=META-INF/versions/17/demo/LibApi.class major=61 minor=0 preview=false compatibleWithoutPreview=true
targetCompatibleWithoutPreview=true
~~~

**Regular Java 17 JAR / target 15:**

~~~text
multiRelease=false
physicalClasses=1
effectiveClasses=1
class=demo/LibApi.class source=demo/LibApi.class major=61 minor=0 preview=false compatibleWithoutPreview=false
targetCompatibleWithoutPreview=false
~~~

This is a **format-level** check against simulated targets; it does not mean a real Java 11 or Java 15 was launched. When a library claims support for those runtimes, you must **run tests on the actual JDKs**. `jar --validate` checks certain MR-JAR constraints, while runtime tests verify actual usage outcomes.

## 7. Direct/transitive dependencies and the final artifact

A build can contain:

~~~text
app major61 (target Java17)
    │
    ├─ lib-A major61
    │     └─ lib-B major65 (Java21, transitive)
    ├─ lib-C multi-release JAR
    ├─ library plugin containing an older ASM version
    ├─ annotation processor running only inside javac
    └─ runtime agent generating/transforming classes at startup
~~~

**Do not check only directly declared dependencies.** Library B may be loaded lazily when a feature runs and raise `UnsupportedClassVersionError` hours after application startup. Similarly, in Spring Boot/fat JARs there are nested JARs and class relocations from shading; the actual runtime layout may differ from the Maven compile classpath.

Commands to inspect the dependency graph:

~~~bash
# For Maven projects:
mvn dependency:tree

# For Gradle projects with wrapper:
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath \
    --dependency asm

# Inspect module/package dependencies:
jdeps --multi-release 17 --summary \
    --class-path 'libs/*' app.jar
~~~

Limitation: the Maven/Gradle commands only run on projects with real build configurations, not on this lesson's standalone programs. `jdeps` does not catch reflection, runtime plugins, or custom classloaders. **Scan the exact JAR/WAR/container image being shipped**, including resolved dependencies, generated classes, shaded/nested libs, and resources.

## 8. Annotation processors are also part of the compatibility gate

Starting in **JDK 23**, `javac` no longer runs annotation processors by default merely because they are found on the ordinary classpath without explicit processor configuration. When upgrading a toolchain from JDK 21/22 to JDK 23+, a project relying on implicit discovery may **stop generating mappers, DTO helpers, service registrations, or source classes**.

Use `-processor`, `-processorpath`/`--processor-module-path`, or deliberate `-proc:full` configuration. Prefer declaring processors explicitly and pinning their versions because processors execute **code inside the build environment**, not harmless data.

### 8.1. Example 3: annotation processor generating a Java 17 class

We need three source files and two compilation steps.

**`processor-src/example/AutoHello.java`:**

~~~java
package example;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface AutoHello {}
~~~

**`processor-src/example/HelloProcessor.java`:**

~~~java
package example;

import java.io.IOException;
import java.io.Writer;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.TypeElement;

@SupportedAnnotationTypes("example.AutoHello")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class HelloProcessor extends AbstractProcessor {
    private boolean generated;

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        if (!generated && !roundEnv.processingOver()
                && !roundEnv.getElementsAnnotatedWith(
                        AutoHello.class).isEmpty()) {
            generated = true;
            try (Writer writer = processingEnv.getFiler()
                    .createSourceFile(
                        "example.GeneratedHello").openWriter()) {
                writer.write(
                    "package example; " +
                    "public final class GeneratedHello {" +
                    "public static String value(){" +
                    "return \"hello-generated\"; }}");
            } catch (IOException ex) {
                throw new IllegalStateException(ex);
            }
        }
        return true;
    }
}
~~~

**`app-src/example/App.java`:**

~~~java
package example;

@AutoHello
public final class App {
    public static void main(String[] args) {
        System.out.println("generated=" +
                GeneratedHello.value());
    }
}
~~~

Bash build commands:

~~~bash
mkdir -p processor-classes app-classes generated-src

javac --release 17 -encoding UTF-8 \
    -d processor-classes \
    processor-src/example/AutoHello.java \
    processor-src/example/HelloProcessor.java

javac --release 17 -encoding UTF-8 \
    -cp processor-classes \
    -processorpath processor-classes \
    -processor example.HelloProcessor \
    -s generated-src -d app-classes \
    app-src/example/App.java

java -cp 'app-classes:processor-classes' example.App
javap -verbose -classpath app-classes example.GeneratedHello
~~~

**Program stdout verified on JDK 24:**

~~~text
generated=hello-generated
~~~

Additional checks passed:
- `generated-src/example/GeneratedHello.java` exists.
- `app-classes/example/GeneratedHello.class` exists.
- `javap` reports **major version: 61** for the generated class.

On Windows, `java -cp 'app-classes;processor-classes'` uses `;` to separate the two paths. If `-processor`/processor path is omitted on JDK 24, the build must not rely on implicit discovery; in this program `App` would lack `GeneratedHello`. A clean build is necessary to prevent **stale generated classes** from masking failures.

### 8.2. How should processors and generators be checked?

- Record processor and compiler JDK versions.
- Verify the processor executed with the proper annotation processing rounds.
- Inspect generated code in `-s` and actual classes in `-d`.
- Check class-file major/minor **after the compiler finishes**.
- Verify generated classes are packaged in the real artifact.
- For MapStruct/Lombok/Dagger/AutoService and similar tools, check the compatibility matrix of **the exact version in use**, rather than copying a "supports Java 25" claim to older releases.
- Separate processor dependencies from runtime dependencies whenever possible.
- Never run untrusted processors with build credentials/secrets present.
- When upgrading the JDK, test codegen on CI rather than relying solely on a cached local build.

**Note:** A tool can write `.class` files directly via `Filer` or a bytecode library; not every generated class has a corresponding generated `.java` file. Auditing final class files matters more than inspecting only the source directory.

## 9. Runtime bytecode generation and ASM/Byte Buddy libraries

A category of dependencies does not ship all class bytes ahead of time:
- ASM / Byte Buddy: parsing, generating, transforming bytecode.
- AOP/proxy frameworks, mock frameworks, Hibernate enhancement, agents.
- Coverage tools, instrumentation, classloader plugins.
- Compilers for Kotlin/Groovy/Scala or DSLs generating JVM bytecode.

For example, when running on JDK 26, an agent bundling an older ASM may throw `IllegalArgumentException: Unsupported class file major version 70`. **Do not immediately conclude that JVM 26 does not understand major 70**; inspect the stack trace to see whether the exception comes from the JVM loader or **a library's parser**. Library parsers usually maintain their own supported class-file version table.

### 9.1. Codegen compatibility verification process

1. Identify where codegen runs: annotation processing, build postprocessing, class load time, or runtime.
2. Record exact versions of compiler, framework, ASM, Byte Buddy, and agents/plugins.
3. Check transitive or shaded/relocated ASM being loaded at runtime.
4. Read compatibility notes for the target **JDK/class major**.
5. Exercise code paths that **create proxies, open ORM sessions, serialize, mock, instrument, and lazy-load plugins**, not merely application startup.
6. If generated class bytes can be captured, inspect major/minor/structure with `javap` or an appropriate parser.
7. Check `VerifyError`, classpath/linkage, and JPMS access in the target runtime.
8. Never disable JVM verification or patch major versions with a hex editor to bypass errors.

### 9.2. Modern Class-File API available since JDK 24

JEP 484 finalized **`java.lang.classfile`** in Java 24 for parsing/generating/transforming bytecode via a standard JDK API. For tooling running on **JDK 24+**, this is worth considering instead of depending on internal `com.sun.tools.javac` APIs.

Illustrative snippet **requiring JDK 24+, cannot compile with `--release 17`**:

~~~java
// Inside a method with a Path classPath variable, JDK 24+:
byte[] bytes = java.nio.file.Files.readAllBytes(classPath);
java.lang.classfile.ClassModel model =
        java.lang.classfile.ClassFile.of().parse(bytes);
int major = model.majorVersion();
int minor = model.minorVersion();
~~~

Do not treat a JDK 24 API as a Java 15 or Java 17 API. The `DataInputStream` demo in section 5 is a straightforward way to read class headers on Java 17 without internal APIs.

### 9.3. Hidden classes and bytecode outside JARs

Java 15 introduced **hidden classes (JEP 371)**; many frameworks generate classes via `MethodHandles.Lookup.defineHiddenClass`, `defineClass`, or equivalent mechanisms. They may have no class file on disk and cannot be audited solely with `jar --list`.

To verify:
- Trigger the class-generating codepath in integration tests on the target JVM.
- Check that the generator emits the right version and valid stack maps/constant pool.
- When needed, use authorized diagnostics/instrumentation to observe defined classes.
- Never expect a build-time JAR pass alone to prove every runtime-generated class will be valid.

## 10. Example 4: same major 61 can still fail linkage

We create API v1 with method `message()`, API v2 renaming it to `renamed()`, and an App compiled against v1. **All three are compiled with `--release 17`** so all are major 61, yet App throws `NoSuchMethodError` when run against v2.

**`src/v1/api/Contract.java`:**

~~~java
package api;

public final class Contract {
    public static String message() {
        return "v1";
    }
}
~~~

**`src/v2/api/Contract.java`:**

~~~java
package api;

public final class Contract {
    public static String renamed() {
        return "v2";
    }
}
~~~

**`src/app/LinkageCheckApp.java`:**

~~~java
import api.Contract;

public final class LinkageCheckApp {
    public static void main(String[] args) {
        try {
            System.out.println("value=" +
                    Contract.message());
        } catch (NoSuchMethodError expected) {
            System.out.println(
                    "sameMajorButLinkageFailed=true");
        }
    }
}
~~~

`catch (NoSuchMethodError)` is strictly for this lab exercise to **observe the linkage error**; production code must resolve the dependency ABI mismatch rather than continuing execution after a linkage failure.

~~~bash
mkdir -p out/lib-v1 out/lib-v2 out/app

javac --release 17 -d out/lib-v1 \
    src/v1/api/Contract.java

javac --release 17 -cp out/lib-v1 \
    -d out/app src/app/LinkageCheckApp.java

javac --release 17 -d out/lib-v2 \
    src/v2/api/Contract.java

java -cp 'out/app:out/lib-v1' LinkageCheckApp
java -cp 'out/app:out/lib-v2' LinkageCheckApp

javap -verbose -classpath out/app LinkageCheckApp
javap -verbose -classpath out/lib-v1 api.Contract
javap -verbose -classpath out/lib-v2 api.Contract
~~~

**Exact experimental output on JDK 24:**

~~~text
Runtime with lib-v1:
value=v1

Runtime with lib-v2:
sameMajorButLinkageFailed=true
~~~

`javap` for **all three classes** reports:

~~~text
major version: 61
~~~

The JVM needs to resolve `api.Contract.message:()Ljava/lang/String;`. The v2 `Contract` class no longer has that method even though its bytecode version is valid, causing `NoSuchMethodError`. This is clear proof that **class-file version checks must be paired with binary-linkage/runtime tests**.

## 11. Maven and Gradle: keeping targets consistent

### 11.1. Maven

A **Maven 3 + Compiler Plugin supporting `--release`** project can declare in `pom.xml`:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

Maven 4 and Compiler Plugin 4 have different mechanisms for configuring source targets; consult the documentation for the exact version in use. `--release` also does not modify dependencies/transitives. Inspect Maven toolchains, compiler plugin, annotation processor paths, and the runtime JDK.

### 11.2. Gradle Kotlin DSL

Example Gradle Java project running **compiler toolchain 21** while emitting classes for Java 17:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

If using a multi-module project with a `:processor` module:

~~~kotlin
dependencies {
    annotationProcessor(project(":processor"))
}
~~~

These are configuration snippets for a project that already has appropriate Gradle scripts, not a standalone Java application. The toolchain specifies the compiler JDK; `options.release` enforces target API/language/bytecode; **Gradle daemon, tests, and Java runtime** must be verified separately.

### 11.3. Why record the actual JDK?

`JAVA_HOME`, IDE, Maven toolchain, Gradle daemon, container build stage, and runtime service can all use different JDKs. CI should record:
- Compiler JDK vendor/build/version;
- `javac --release`;
- Build tool and compiler plugin versions;
- Annotation processors/ASM/agent versions;
- Dependency lock/hash, final artifact SHA-256;
- Minimum supported runtime and tested JVMs;
- MR-JAR variants and class-file audit summary.

Do not accept "works on a developer laptop" as proof for a production runtime image.

## 12. Preview, module, and packaging risks

**Preview classfile:** minor 65535 cannot be loaded arbitrarily on another Java release, even with `--enable-preview`. Build production libraries with stable language features/APIs.

**Module system:** Valid class major versions can still hit JPMS access restrictions, missing exports/opens, module resolution errors, service descriptors, or split-package issues. Do not add `--add-opens` indiscriminately to mask errors; upgrade libraries and design module exports properly.

**Shading/nested JAR:** A successful build may package a different version of ASM/Netty/Guava than the compile-time version. Audit the actual build artifact after shading; check classpath precedence, module path, and plugin loaders.

**Generated runtime classes:** Run tests exercising proxies, serializers, ORM, mocks, and agents—not just a `Class.forName` or `java -version` check.

**Security:** Compatible bytecode headers do not mean a dependency is trustworthy. Maintain provenance, supply-chain verification, SBOM/CVE policies, artifact checksums, and input limits for archive scanners. Annotation processors execute with build-time privileges, so do not automatically load unverified processors.

## 13. Recommended verification pipeline

~~~text
1. Pin compiler toolchain + minimum runtime release
             │
2. Resolve and lock direct/transitive dependencies
             │
3. Compile with --release + explicit annotation processing
             │
4. Inspect generated .java / generated .class / resources
             │
5. Package JAR/WAR/fat JAR/container, with shading if used
             │
6. Scan class major/minor across ALL shipped artifacts
             │
7. Check MR-JAR per supported runtime, jar --validate
             │
8. jdeps + JDK internal API checks + binary ABI checks
             │
9. Run integration tests on MINIMUM supported Java runtime
             │
10. Exercise runtime-generated classes/proxies/agents
             │
11. Run supported higher JDK matrix + necessary benchmarks
             │
12. Publish verified artifact, record checksum + build report
~~~

### 13.1. Compatibility matrix

| Field | Example | What to guarantee |
| --- | --- | --- |
| Compiler JDK | 21 with specific build hash | Reproducible toolchain |
| `--release` | 17 | App emits target 17 class files and uses matching JDK APIs |
| Minimum runtime | 17 | Real testing of app + dependencies/runtime generation |
| Other runtimes | 21, 25, 27 if product claims support | No failures in newer bytecode parsers/agents |
| Dependencies | compile/runtime + transitive | No major or API/ABI conflicts |
| Multi-release JAR | Base and relevant versions | Variant selection, API consistency |
| Codegen | Processor, ASM, Byte Buddy | Generated bytes are valid and packaged |
| Final packaging | Boot JAR, shaded JAR, container | Deployed bytes match verified bytes |

You do not need to test every JVM in the world; just test **the versions officially supported by the product**. However, for committed runtimes, a major-only scanner cannot replace integration tests.

## 14. Common mistakes

| Mistake | Right approach |
| --- | --- |
| Checking only `App.class` while ignoring dependencies | Scan direct/transitive/runtime and packaged JARs |
| Using `--release 17` and thinking a major 65 library is "downgraded" | Use compatible dependencies or update runtime policy |
| Assuming every class variant in an MR-JAR is loaded | Check effective layer for the target and manifest |
| Inspecting only the base entry of an MR-JAR | Use `javap --multi-release N`/`jdeps --multi-release N` |
| Treating `jar --validate` as a complete runtime verifier | Add ABI checks and JVM integration tests |
| Forgetting JDK 23 changed annotation processing | Declare explicit processor path/name or proc mode |
| Checking only generated sources, forgetting generated classes | Inspect `-d` output and the final archive |
| Skipping clean builds | Stale generated classes can mask missing processors |
| Not checking shaded ASM | Inspect the actual loaded parser version/transitive dependencies |
| Parser throws unsupported major, blaming the JVM loader | Read stacktrace, update generator/agent |
| Editing major header bytes to "downgrade JDK" | Recompile for the right target + APIs and dependencies |
| Using `--enable-preview` on a new JDK for an old preview class | Preview is valid only on the exact release that created it |
| Testing only app startup | Exercise lazy-loading, proxies, reflection, serialization |
| Valid major, so assuming `NoSuchMethodError` is impossible | Check runtime API/ABI linkage |
| Relying on Java on PATH instead of production runtime | Check exact executable/container image hash |
| Equating compatible bytecode with a safe dependency | Separate provenance, SBOM, license, and vulnerability policies |

## 15. Self-check exercises with answers

**Question 1.** Which Java version is major 59? Can Java 11 run it?

**Answer:** Major 59 is **Java 15**. Java 11 supports up to major 55, so it cannot load major 59 classes.

**Question 2.** App uses `--release 17`, but a transitive lib is major 65. Is it safe to deploy on Java 17?

**Answer:** No. You must replace the lib or change the target runtime, and verify both the artifact and actual runtime. `--release` does not downgrade prebuilt JARs.

**Question 3.** Why can an MR-JAR containing major 61 still run on Java 11?

**Answer:** If the manifest has `Multi-Release: true` and a valid major 55 base exists, Java 11 selects the base; the Java 17 variant is selected only on Java 17+.

**Question 4.** Why is `javap --multi-release 17` useful?

**Answer:** It inspects the exact class variant when auditing for Java 17; plain `javap` may display the base by default.

**Question 5.** Is `jar --validate` enough to prove the app runs in production?

**Answer:** No. It does not check all runtime dependency ABIs, reflection, agents, or generated classes.

**Question 6.** Why is `--release` better than only `-source`/`-target`?

**Answer:** It also restricts the target **JDK API surface**, in addition to language and bytecode target.

**Question 7.** Why might a JDK 25 build stop generating MapStruct classes when JDK 21 succeeded?

**Answer:** Since JDK 23, annotation processors require explicit configuration. Check compiler plugin/processor path/version and generated output.

**Question 8.** If generated sources exist but compiled classes do not, has QA passed?

**Answer:** No. Check annotation processing rounds, compilation, `-d`, and runtime JAR.

**Question 9.** Three classes are all major 61, yet `NoSuchMethodError` occurs. Why?

**Answer:** The runtime callee binary method descriptor/API differs from compile-time dependencies. Major version checks only class-file format.

**Question 10.** ASM reports unsupported major 71 on JDK 27. Is this always a JVM 27 bug?

**Answer:** No. An older ASM parser/agent may be in use; check the nested stacktrace and upgrade the corresponding library version.

**Question 11.** Can a minor 65535 class from Java 17 preview run on JDK 21 with preview enabled?

**Answer:** No. Preview classes are tied to the exact release that produced them.

**Question 12.** Can `java.lang.classfile` be used as a Java 17 API?

**Answer:** No. It is a standard Class-File API starting in **JDK 24**; Java 17 code needs another option or separate tooling running on JDK 24+.

**Question 13.** Why audit the final fat JAR?

**Answer:** Packaging can include transitive/nested/shaded classes and alter dependency resolution compared to compiler source output.

**Question 14.** Why is `jdeps` insufficient for checking hidden classes?

**Answer:** Hidden/dynamic classes may only be defined at runtime; you must test the generator and runtime codepaths.

## 16. Practical checklist

- [ ] Minimum supported Java runtime is explicitly stated.
- [ ] Compiler toolchain is pinned; `--release` is correct.
- [ ] Checked major/minor of classes in output and all shipped JARs.
- [ ] Handled MR-JAR manifest/base/versioned entries explicitly.
- [ ] Java integration tests run on the minimum runtime.
- [ ] Annotation processors are explicitly declared and generated sources/classes verified.
- [ ] Codegen/ASM/Byte Buddy/agents are compatible with target class-file version.
- [ ] Runtime classpath/module path and dependency convergence confirmed.
- [ ] Binary API/linkage tests exist to catch `NoSuchMethodError`.
- [ ] No preview classes shipped outside their valid release scope.
- [ ] Container/packaged JDK matches the exact executable tested.
- [ ] No major-header patching to backport; bytecode verification never disabled.
- [ ] Provenance/checksum/security review performed independently of compatibility checks.

## 17. Takeaways and current references

**Takeaway:** A compatible build is not one where only `App.class` has the right major version; it must be compatible across **compiler/APIs, every shipped class/dependency, generated bytecode, linkage, module boundaries, and the actual JVM**. `javap`, `jar`, `jdeps`, and scanners catch issues early, while **runtime integration tests** on the lowest supported JDK remain the decisive check.

Official sources to consult when upgrading JDKs or build tools:

- [Java SE 27 JVM Specification — class-file major-version table](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-1.html)
- [Java SE 26 JVMS §4.1 — class-file format, major/minor, and preview](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/jvms-4.html)
- [Oracle JDK 26 `javac` — `--release`, annotation processor options](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
- [Oracle JDK 25 `javap` — class metadata and `--multi-release`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javap.html)
- [Oracle JDK 25 `jar` — `--release` and `--validate`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html)
- [Oracle JDK 26 `jdeps` — dependencies and `--multi-release`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html)
- [Java SE 26 JAR Specification — multi-release JAR behavior](https://docs.oracle.com/en/java/javase/26/docs/specs/jar/jar.html)
- [JDK 23 release notes — annotation processing default policy](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html)
- [Inside Java — explicit annotation processing on JDK 23+](https://inside.java/2024/06/18/quality-heads-up/)
- [JEP 484 — Class-File API finalized in JDK 24](https://openjdk.org/jeps/484)
- [Java SE 26 `java.lang.classfile` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/package-summary.html)
- [JEP 371 — Hidden Classes in Java 15](https://openjdk.org/jeps/371)
- [Gradle — JVM toolchains and release](https://docs.gradle.org/current/userguide/toolchains.html)
- [Maven Compiler Plugin — `--release` configuration](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/set-compiler-release.html)
