# Integrating Kotlin JVM and Coordinating Java and Kotlin in a Gradle Project

## 1. Objectives and Context

Many JVM applications are written in Java but want to use Kotlin for new APIs, services, tests, or internal DSLs. Migrating an entire repository to Kotlin all at once is often unnecessary. **Gradle can compile and package Java and Kotlin together in a single project**, sharing the same dependency graph, Java toolchain, test lifecycle, and runtime classpath.

However, "both run on the JVM" does not mean you can just place **.kt** files next to **.java** files and invoke `javac`. Kotlin and Java have separate compilers, model nullability differently, generate JVM members differently, and require Gradle tasks to be wired properly.

This lesson belongs to **Build Tool Gradle**, group **Gradle Ecosystem**, with the topic **"Integrating Kotlin JVM and Coordinating Java and Kotlin in a Gradle Project"**.

After this lesson, you will:

1. Distinguish between the **Kotlin JVM plugin**, **Gradle Kotlin DSL**, and the **Kotlin Multiplatform plugin**.
2. Apply **org.jetbrains.kotlin.jvm** to a Groovy DSL or Kotlin DSL build.
3. Understand the default directories **src/main/kotlin**, **src/main/java**, **src/test/kotlin**, and **src/test/java**.
4. Know how Gradle coordinates **compileKotlin**, **compileJava**, **compileTestKotlin**, and **compileTestJava**.
5. Configure **JDK toolchain 17**, Kotlin **jvmTarget**, and consistent Java bytecode targets.
6. Write Kotlin code that calls Java classes and Java code that calls Kotlin classes, top-level functions, objects, and default arguments.
7. Understand **@file:JvmName**, **@JvmStatic**, **@JvmOverloads**, properties/getters, platform types, and null safety.
8. Create a mixed Java 17 + Kotlin JVM 2.4.21 project with a Java Main class and two test classes in Java and Kotlin.
9. Run the **Gradle Wrapper**, **test**, **run**, **jar**, and **installDist**, verifying exact stdout.
10. Test standalone **javac/java** for the pure Java part and understand why the entire Kotlin project cannot be compiled with `javac`.
11. Distinguish Kotlin stdlib, Kotlin Gradle plugin, Kotlin compiler/daemon, and JUnit dependencies.
12. Avoid **Inconsistent JVM-target compatibility**, **Unresolved reference**, **cannot find symbol**, and **NoClassDefFoundError** errors.
13. Analyze dependency scopes, source sets, Java/Kotlin ABI, incremental compilation, build cache, and CI.
14. Know when **KSP**, **kapt**, or Java `annotationProcessor` is needed and how to safely migrate Java to Kotlin.
15. Evaluate compatibility between the Kotlin Gradle plugin, Gradle Wrapper, JDK, and IDE without upgrading them arbitrarily.

**Core focus:** A single project has **two source languages** but **one JVM application**, **one Gradle task graph**, and **one release toolchain**.

## 2. Kotlin JVM Plugin, Kotlin DSL, and Kotlin Multiplatform Are Three Different Concepts

| Component | What is it used for? | Example |
| --- | --- | --- |
| **Kotlin JVM plugin** | Compiles `.kt` files into JVM bytecode and integrates with the Java plugin/task graph | `id 'org.jetbrains.kotlin.jvm'` |
| **Gradle Kotlin DSL** | Writes Gradle build scripts in Kotlin instead of Groovy | `build.gradle.kts` |
| **Kotlin Multiplatform** | Creates targets/source sets for JVM, JS, Native, Wasm, etc. | `id 'org.jetbrains.kotlin.multiplatform'` |
| **Kotlin stdlib** | Runtime APIs/classes Kotlin needs when the app runs | `org.jetbrains.kotlin:kotlin-stdlib` |
| **Kotlin compiler** | Translates `.kt` into `.class` / metadata | Kotlin compiler orchestrated by the plugin |
| **Kotlin daemon** | Separate compiler process managed by the plugin to reduce startup overhead | Not the Gradle Daemon |
| **Gradle Wrapper** | Pins the Gradle distribution for the project | `gradlew`, `gradlew.bat` |
| **Java toolchain** | Selects the appropriate JDK for compile/test | `jvmToolchain(17)` |

A **build.gradle** using Groovy DSL can still compile Kotlin sources. A **build.gradle.kts** using Kotlin DSL can still contain only Java sources. These two decisions are independent.

Groovy DSL example:

~~~groovy
plugins {
    id 'org.jetbrains.kotlin.jvm' version '2.4.21'
}
~~~

Equivalent Kotlin DSL example, **do not place together in a Groovy file**:

~~~kotlin
plugins {
    kotlin("jvm") version "2.4.21"
}
~~~

The **Kotlin/JVM plugin ID** is **org.jetbrains.kotlin.jvm**. Do not use the Kotlin Multiplatform plugin just because the application has both Kotlin and Java; both are running on **a single JVM target**.

## 3. Mechanism Overview: Source Files to JAR

A Java/Kotlin project can go through:

~~~text
settings.gradle
       |
       v
build.gradle
  application / java plugin
  org.jetbrains.kotlin.jvm plugin
       |
       v
sourceSets.main
  src/main/kotlin/**/*.kt
  src/main/java/**/*.java
       |
       +--------------------------------+
       |                                |
       v                                |
  compileKotlin                         |
  - Kotlin compiler                     |
  - reads declarations from Java source |
  - generates Kotlin .class files       |
       |                                |
       v                                v
  build/classes/kotlin/main      compileJava
                                 - javac
                                 - uses Kotlin compiled classes
                                 - generates Java .class files
                                     |
                          +----------+
                          |
                          v
                   classes / jar / run
                          |
                          v
                      JVM runtime
                  Kotlin stdlib + deps
~~~

This is a **conceptual model** to show the coordination. The actual Gradle/Kotlin plugin uses task dependencies, compiler classpaths, and source snapshots; task graph details may vary by plugin version.

### 3.1. How Does Kotlin See Java Even Though `javac` Has Not Created Class Files Yet?

The Kotlin Gradle plugin can provide **Java source declarations** to the Kotlin compiler during the Kotlin compilation step, so Kotlin code can call a Java class in the same source set. Afterward, the Java compiler sees the outputs of Kotlin compilation to compile the Java files that call Kotlin.

You do not need to manually add:

~~~groovy
tasks.named('compileKotlin') {
    dependsOn tasks.named('compileJava')
}
~~~

**This is an anti-pattern** that can cause a dependency cycle when Java needs to use Kotlin compiled classes. Let the Kotlin Gradle plugin manage the default relationship unless you have a special task architecture.

### 3.2. Why Not Compile Everything with `javac`?

**`javac`** compiles Java sources and does not understand **fun**, **val**, **data class** syntax or Kotlin metadata. Kotlin files require the Kotlin compiler. From the Gradle CLI, the plugin orchestrates both compilers and then assembles the **.class** files into a JVM artifact.

### 3.3. Kotlin/Java Are Not Two Different JVM Runtimes

After compilation, both Java classes and Kotlin classes run in the JVM. They share the heap, threads, GC, class loader, Java modules, and dependencies; there is no "Kotlin VM". Kotlin stdlib can still be used by the application as a runtime dependency.

## 4. Sample Versions and Environment Requirements

This lesson uses:

- **JDK 17** to run the compiler toolchain and Java sources.
- **Kotlin Gradle plugin 2.4.21** (stable release published in Kotlin documentation on 2026-10-08).
- **Gradle Wrapper 9.7** for the lab; choose a version combination tested for compatibility by Kotlin/Gradle docs.
- **Groovy DSL build.gradle** to demonstrate the plugin with the exact syntax.
- **JUnit Jupiter 5.11.4** and **JUnit Platform Launcher 1.11.4** as test dependencies.
- **application plugin** to run a Java Main class.

Kotlin 2.4.20 announced full compatibility with Gradle 7.6.3–9.7.0; Kotlin 2.4.21 is a bugfix release in the same 2.4 line. If you use a newer or older Gradle version, **check the official compatibility matrix for the exact Kotlin plugin patch/version**, and do not assume every version supports all Gradle APIs. Gradle 9.x has different minimum requirements for the Kotlin Gradle plugin compared to Gradle 8.x.

You can check first:

~~~bash
java -version
javac -version
./gradlew --version
~~~

The actual printed versions depend on your machine; **do not fabricate output** if you have not run it.

### 4.1. The JDK Running Gradle and the JDK Compiling Code Are Two Separate Things

The Gradle Daemon has its own JVM. The Kotlin Gradle plugin also has a compiler daemon and a Java toolchain selection. A Java 17 toolchain does not mean the JVM running Gradle must be the exact same JDK path.

What is required is: using a Gradle version that supports the JDK running Gradle, and configuring Java/Kotlin compilation to both target 17. When troubleshooting errors, record the **Gradle JVM** and **toolchain** separately.

## 5. Standard Directory Structure

A Kotlin/Java JVM project typically has:

~~~text
mixed-jvm-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── demo/mixed/
│   │   │       ├── JavaText.java
│   │   │       ├── Main.java
│   │   │       └── StandaloneCheck.java
│   │   ├── kotlin/
│   │   │   └── demo/mixed/
│   │   │       └── KotlinMessage.kt
│   │   └── resources/
│   └── test/
│       ├── java/
│       │   └── demo/mixed/
│       │       └── JavaInteropTest.java
│       ├── kotlin/
│       │   └── demo/mixed/
│       │       └── KotlinInteropTest.kt
│       └── resources/
└── .gitignore
~~~

The **src/main/java** and **src/main/kotlin** directories are defaults. The same applies to **test**. The Gradle Kotlin JVM plugin automatically creates/adjusts Kotlin compilations attached to Java source sets.

**Note from Kotlin documentation:** Do not place **.java** files inside **src/main/kotlin** out of habit; Java files in the Kotlin directory are not processed as Java sources by convention. Place `.java` in **src/main/java** and `.kt` in **src/main/kotlin**. Kotlin files can live elsewhere if source sets are properly configured, but the default structure is easy to understand and easily recognized by IDEs.

### 5.1. Do Packages Have to Match Folders?

Kotlin/Java use **package declarations** to determine the fully-qualified class name. Keeping the path matching the package helps tooling, source navigation, and team conventions, though the JVM runtime uses the bytecode class name. For Java sources, the public class name and file name must follow Java rules.

Example:

~~~text
src/main/java/demo/mixed/Main.java
package demo.mixed;
public final class Main { ... }
~~~

and:

~~~text
src/main/kotlin/demo/mixed/KotlinMessage.kt
package demo.mixed
fun greeting(...) = ...
~~~

### 5.2. Do Not Put Test Code into Main

The **main** and **test** source sets have separate classpaths/outputs. JUnit is declared only in **testImplementation** so the production artifact does not carry the test engine. Kotlin/JVM tests can call Java main classes, and Java tests can call Kotlin main classes when task wiring/visibility are correct.

## 6. `settings.gradle`

Create **settings.gradle**:

~~~groovy
rootProject.name = 'mixed-jvm-lab'
~~~

In the lab, the **org.jetbrains.kotlin.jvm** plugin is resolved by default via the Gradle Plugin Portal, while JUnit/Kotlin runtime dependencies are resolved via **mavenCentral()** in `build.gradle`. If an organization uses an artifact proxy/mirror, configure `pluginManagement` and dependency repositories according to policy, and do not arbitrarily replace repo URLs with ones lacking TLS.

### 6.1. Plugin Resolution Differs from Library Resolution

A Kotlin plugin resolution error can occur in **plugins {}**, before Gradle processes project dependencies. In that case, adding **mavenCentral()** to **repositories {}** in `build.gradle` may **not fix** a missing plugin marker. Plugin resolution has its own mechanism and repositories.

Reference configuration example if an organization needs to specify plugin repos:

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

rootProject.name = 'mixed-jvm-lab'
~~~

This is a **full replacement for `settings.gradle`**; do not put two different settings files in one project. Do not embed private repository credentials directly in scripts.

## 7. Complete `build.gradle`

Create **build.gradle** using Groovy DSL:

~~~groovy
plugins {
    id 'application'
    id 'org.jetbrains.kotlin.jvm' version '2.4.21'
}

repositories {
    mavenCentral()
}

kotlin {
    // Kotlin Gradle plugin 2.4.21
    // Updates the toolchain for Kotlin and Java compile/test tasks.
    jvmToolchain(17)

    compilerOptions {
        // Use the typed enum, not the legacy string "17".
        jvmTarget.set(
            org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
        )
    }
}

application {
    mainClass = 'demo.mixed.Main'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release.set(17)
}

tasks.named('test', Test) {
    useJUnitPlatform()

    testLogging {
        events 'failed', 'skipped'
    }
}
~~~

This is a **complete configuration to run the lab** if Wrapper/JDK/network are prepared.

### 7.1. Why Apply `application` and Kotlin JVM?

- **application** applies the Java ecosystem and provides **run**, **startScripts**, **installDist**, **distZip**, and **distTar**.
- **org.jetbrains.kotlin.jvm** adds Kotlin compilations, Kotlin compile tasks, and support for mixed Java/Kotlin source sets.
- You do not need to add **id 'java'** when **application** already applies the Java plugin.
- Kotlin stdlib is automatically added to dependencies by the Kotlin Gradle plugin under current conventions. You can verify this with the dependencies report; do not unnecessarily duplicate the dependency version manually.

### 7.2. Why `jvmToolchain(17)`?

The Kotlin plugin supports Java toolchains, and **jvmToolchain(17)** is a concise way to align Java/Kotlin tools within the same project. You can also configure the Java toolchain via **java { toolchain {...} }** and the plugin will use the corresponding toolchain for Kotlin; however, the lab chooses one primary approach to avoid two separate configuration sources.

### 7.3. Why Does `compilerOptions.jvmTarget` Use an Enum?

The Kotlin `compilerOptions` DSL is the recommended API replacing the legacy **kotlinOptions** (deprecated since Kotlin 2.0.0). `JvmTarget` is a typed enum; use **JvmTarget.JVM_17** to avoid accidentally assigning a String of the wrong API type.

When a project needs a lower target than the JDK toolchain, you can use the corresponding `jvmTarget` **but you must align Java `targetCompatibility`/`options.release`** and ensure the APIs used can run on the target JVM. Do not enable validation-skipping modes to hide a target mismatch.

### 7.4. Java `options.release` and Kotlin `jvmTarget` Are Not Identical

**JavaCompile.options.release** restricts the Java language/API level and bytecode target that `javac` is allowed to use. Kotlin **jvmTarget** controls the JVM bytecode level generated by the Kotlin compiler. The Kotlin plugin also uses the JDK toolchain. Both settings must align, but do not treat the JVM bytecode version as a guarantee that every library used is Java 17 compatible.

### 7.5. Remember Gradle Kotlin DSL Is a Separate Choice

If using **build.gradle.kts**, the same idea looks like:

~~~kotlin
plugins {
    application
    kotlin("jvm") version "2.4.21"
}

repositories {
    mavenCentral()
}

kotlin {
    jvmToolchain(17)
    compilerOptions {
        jvmTarget.set(
            org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
        )
    }
}

application {
    mainClass.set("demo.mixed.Main")
}
~~~

This is a **DSL comparison snippet**, not a full replacement for the Groovy lab because it omits JUnit dependencies and test tasks. Do not blindly mix **mainClass.set(...)** syntax into Groovy snippets or write **kotlin("jvm")** inside a Groovy `plugins` block.

## 8. `JavaText.java`: A Java Class Called by Kotlin

Create **src/main/java/demo/mixed/JavaText.java**:

~~~java
package demo.mixed;

public final class JavaText {
    private JavaText() {
    }

    public static String prefix() {
        return "JAVA";
    }

    public static String javaOnly(String input) {
        if (input == null) {
            throw new IllegalArgumentException(
                    "input must not be null");
        }
        return prefix() + ":" + input.trim();
    }

    public static String maybeName(boolean available) {
        return available ? "Ada" : null;
    }
}
~~~

This class is completely Java 17-compatible (uses no Kotlin APIs), so **javac** can compile it standalone.

Role:

- **prefix()** returns the string prefix, called by Kotlin.
- **javaOnly()** is an example Java function callable from both Java and Kotlin.
- **maybeName()** intentionally may return null to illustrate **Java platform types**. In real APIs, use nullability annotations/Optional or explicit type contracts where appropriate.

## 9. `KotlinMessage.kt`: Kotlin Calling a Java Class

Create **src/main/kotlin/demo/mixed/KotlinMessage.kt**:

~~~kotlin
@file:JvmName("KotlinMessageApi")

package demo.mixed

fun greeting(name: String): String {
    val trimmed = name.trim()
    return JavaText.prefix() + "+KOTLIN:" + trimmed
}

@JvmOverloads
fun salutation(
    name: String,
    prefix: String = "Hi"
): String {
    return prefix + ", " + name.trim() + "!"
}

fun safeDisplayName(available: Boolean): String {
    val fromJava: String? = JavaText.maybeName(available)
    return fromJava?.trim() ?: "anonymous"
}

class KotlinFormatter(private val label: String) {
    fun format(name: String): String {
        return label + ":" + name.trim()
    }
}

object KotlinStatus {
    @JvmStatic
    fun version(): String = "KOTLIN_2_4"
}
~~~

In this file, Kotlin actually calls Java:

~~~kotlin
JavaText.prefix()
JavaText.maybeName(available)
~~~

The declarations are compiled by the JVM compiler into classes/static members so Java code can call back into them.

### 9.1. `@file:JvmName`

Kotlin top-level functions are normally compiled into static methods on a class named after the file. If the file is named **KotlinMessage.kt** and has no annotation, Java normally calls it via **KotlinMessageKt.greeting(...)**.

Putting:

~~~kotlin
@file:JvmName("KotlinMessageApi")
~~~

at the top of the file makes Java call **KotlinMessageApi.greeting(...)**. This is a way to create a readable Java API and avoid a facade name tied to the filename.

### 9.2. `@JvmOverloads`

Kotlin allows default parameters:

~~~kotlin
fun salutation(name: String, prefix: String = "Hi"): String
~~~

A Kotlin caller can omit `prefix`. **Java does not automatically understand Kotlin default arguments**. The **@JvmOverloads** annotation tells the compiler to generate corresponding overloads so Java can call both:

~~~java
KotlinMessageApi.salutation("Ada");
KotlinMessageApi.salutation("Ada", "Hello");
~~~

Do not overuse the annotation on every method if an API has many optional parameters: overload explosion can increase binary/public API complexity.

### 9.3. `@JvmStatic`

Kotlin **object KotlinStatus** is a singleton. Java can normally access the instance via **KotlinStatus.INSTANCE**, but with **@JvmStatic**, it can also call:

~~~java
KotlinStatus.version();
~~~

Use this when a function needs a Java static-friendly API. Do not confuse **@JvmStatic** with "this object becomes a pure Java class".

### 9.4. `KotlinFormatter` Is a Normal Kotlin Class

The Kotlin class:

~~~kotlin
class KotlinFormatter(private val label: String) {
    fun format(name: String): String =
        label + ":" + name.trim()
}
~~~

has a constructor and method that are easy to call from Java:

~~~java
new KotlinFormatter("PAIR").format(" Gradle ");
~~~

Using Kotlin classes rather than only top-level functions helps Java teams adopt Kotlin incrementally without refactoring all APIs.

### 9.5. Nullability When Calling Java

The Java function **maybeName(boolean)** can return null, but without complete annotations, Kotlin treats the return type as a **platform type** (usually displayed as **String!** in IDEs). Kotlin may allow using it as `String` or `String?`, but a wrong non-null assumption can throw an exception at runtime.

In the lab:

~~~kotlin
val fromJava: String? = JavaText.maybeName(available)
return fromJava?.trim() ?: "anonymous"
~~~

Choosing **String?** makes the nullability boundary explicit. When `available=false`, the result is **anonymous**, not an NPE.

## 10. `Main.java`: Java Calling Kotlin

Create **src/main/java/demo/mixed/Main.java**:

~~~java
package demo.mixed;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(
                KotlinMessageApi.greeting(" Java "));

        System.out.println(
                new KotlinFormatter("PAIR").format(" Gradle "));

        System.out.println(
                KotlinMessageApi.salutation("Ada"));

        System.out.println(
                KotlinStatus.version());
    }
}
~~~

`Main.java` depends directly on Kotlin declarations compiled by the Kotlin compiler. The Gradle Kotlin JVM plugin orchestrates **compileKotlin** and **compileJava** according to the task graph.

**Exact stdout of Java Main:**

~~~text
JAVA+KOTLIN:Java
PAIR:Gradle
Hi, Ada!
KOTLIN_2_4
~~~

Notice the two dependency directions:

- **Kotlin calls Java:** `KotlinMessage.greeting()` calls **JavaText.prefix()**.
- **Java calls Kotlin:** `Main.main()` calls **KotlinMessageApi.greeting()**, **KotlinFormatter.format()**, and **KotlinStatus.version()**.

Thus, a single JVM project has **bidirectional** interop.

### 10.1. Why Can't Java Main Call `greeting()` Directly?

In JVM bytecode, a top-level Kotlin function is not a global Java function. It is a static method on a JVM facade class. Because **@file:JvmName("KotlinMessageApi")** is used, the Java caller needs that class. If the file annotation changes, the Java API surface can change, causing **cannot find symbol** or binary incompatibility for consumers.

### 10.2. Running from Gradle Without Manually Building the Classpath

~~~bash
./gradlew run --console=plain
~~~

The Gradle **application** plugin sets up `runtimeClasspath` containing Kotlin classes, Java classes, and Kotlin stdlib. For mixed projects, this is easier and less error-prone than manually assembling a list of JARs in **java -cp**.

## 11. `StandaloneCheck.java`: Pure Java Verification

Create **src/main/java/demo/mixed/StandaloneCheck.java**:

~~~java
package demo.mixed;

public final class StandaloneCheck {
    private StandaloneCheck() {
    }

    public static void main(String[] args) {
        System.out.println(
                JavaText.javaOnly(" Gradle "));
    }
}
~~~

This class only calls `JavaText`, so it can run standalone via **javac/java 17** without the Kotlin compiler.

Linux/macOS from root:

~~~bash
mkdir -p out

javac --release 17 -encoding UTF-8 \
  -d out \
  src/main/java/demo/mixed/JavaText.java \
  src/main/java/demo/mixed/StandaloneCheck.java

java -cp out demo.mixed.StandaloneCheck
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null

javac --release 17 -encoding UTF-8 -d out src\main\java\demo\mixed\JavaText.java src\main\java\demo\mixed\StandaloneCheck.java

java -cp out demo.mixed.StandaloneCheck
~~~

**Exact stdout:**

~~~text
JAVA:Gradle
~~~

**Do not use this standalone `javac` command to compile `Main.java`**: `Main` references `KotlinMessageApi`, `KotlinFormatter`, and `KotlinStatus`; raw `javac` does not know about compiled Kotlin outputs. To compile the entire project, use **./gradlew classes** or a properly configured compiler toolchain/classpath.

## 12. `JavaInteropTest.java`

Create **src/test/java/demo/mixed/JavaInteropTest.java**:

~~~java
package demo.mixed;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class JavaInteropTest {

    @Test
    void javaCanCallKotlinTopLevelFunction() {
        assertEquals(
                "JAVA+KOTLIN:Ada",
                KotlinMessageApi.greeting(" Ada "));
    }

    @Test
    void javaCanCallKotlinClassAndSingleton() {
        KotlinFormatter formatter =
                new KotlinFormatter("PAIR");

        assertEquals(
                "PAIR:Gradle",
                formatter.format(" Gradle "));

        assertEquals(
                "KOTLIN_2_4",
                KotlinStatus.version());
    }

    @Test
    void jvmOverloadsMakeDefaultArgCallable() {
        assertEquals(
                "Hi, Ada!",
                KotlinMessageApi.salutation("Ada"));

        assertEquals(
                "Hello, Ada!",
                KotlinMessageApi.salutation("Ada", "Hello"));
    }
}
~~~

The Java test compile task sees Kotlin main compiled classes thanks to the Kotlin Gradle plugin. You do not need to manually add test source files to the main classpath using `file()`.

Tests use **JUnit 5** and **assertEquals** to verify JVM interop rather than merely printing output.

## 13. `KotlinInteropTest.kt`

Create **src/test/kotlin/demo/mixed/KotlinInteropTest.kt**:

~~~kotlin
package demo.mixed

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Test

class KotlinInteropTest {

    @Test
    fun kotlinCanCallJavaMethods() {
        assertEquals("JAVA", JavaText.prefix())
        assertEquals(
            "JAVA:Gradle",
            JavaText.javaOnly(" Gradle ")
        )
    }

    @Test
    fun kotlinCanUseTopLevelFunctions() {
        assertEquals(
            "JAVA+KOTLIN:Ada",
            greeting(" Ada ")
        )

        assertEquals(
            "Hi, Ada!",
            salutation("Ada")
        )
    }

    @Test
    fun kotlinHandlesNullableJavaReturn() {
        assertEquals(
            "anonymous",
            safeDisplayName(false)
        )
        assertEquals(
            "Ada",
            safeDisplayName(true)
        )
    }
}
~~~

There are **six JUnit test methods** in total across two test classes: three Java, three Kotlin.

**Expected:** All six pass if sources/build scripts are unchanged. On subsequent runs, Gradle may report **UP-TO-DATE**, meaning the tasks did not need to rerun; that is normal behavior, not the tests executing a second time.

### 13.1. Why Not Add `kotlin("test")`?

In the lab, Kotlin tests directly import **org.junit.jupiter.api.Test** and **Assertions**, so the JUnit Jupiter/Platform dependencies are sufficient. For projects preferring **kotlin.test.assertEquals** or Kotest frameworks, add the corresponding dependency/runner and ensure the test engine is configured.

Do not unnecessarily add **kotlin-test** just to compile Kotlin test sources when all assertions use Jupiter.

## 14. Running and Verifying the Complete Project

Linux/macOS commands:

~~~bash
./gradlew --version
./gradlew clean test --console=plain
./gradlew -q run
./gradlew jar --console=plain
./gradlew installDist --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat clean test --console=plain
.\gradlew.bat -q run
.\gradlew.bat jar --console=plain
.\gradlew.bat installDist --console=plain
~~~

**Stdout of Main from the `run` command**:

~~~text
JAVA+KOTLIN:Java
PAIR:Gradle
Hi, Ada!
KOTLIN_2_4
~~~

The **test** command should discover six JUnit test methods and exit with code 0. Gradle may additionally print timing, deprecation warnings, Daemon messages, or task status: do not claim a fixed "full build stdout".

### 14.1. Key Tasks

~~~bash
./gradlew tasks --all --console=plain
~~~

In a Kotlin/JVM build, you can see:

~~~text
compileKotlin
compileJava
compileTestKotlin
compileTestJava
classes
testClasses
test
jar
run
startScripts
installDist
distZip
distTar
~~~

Do not treat the list above as verbatim output; plugin versions, Gradle conventions, and added tasks may differ. **`tasks --all`** helps verify actual task names.

### 14.2. Checking Outputs

Typically:

~~~text
build/classes/kotlin/main/
build/classes/java/main/
build/classes/kotlin/test/
build/classes/java/test/
build/libs/mixed-jvm-lab.jar
build/reports/tests/test/
build/test-results/test/
build/install/mixed-jvm-lab/
~~~

Do not hardcode output paths in source code; these paths are illustrative default layouts that can vary by Gradle/plugin version and artifact naming conventions.

### 14.3. `jar` Is Not Yet a Fat/Uber JAR

The **jar** task packages the project's classes/resources and **does not automatically bundle all external Kotlin stdlib/JUnit dependencies** into an executable fat JAR. For a Java/Kotlin app, run:

~~~bash
./gradlew installDist
~~~

and use the distribution scripts and `libs` directory generated by the **application plugin**. If a project needs a self-contained/fat JAR, use an approved packaging plugin and check licenses, resource merging, and signature/duplicate handling. Do not assume **java -jar build/libs/...jar** runs on its own without configuring `Main-Class` and external classpath.

### 14.4. Checking Distributions

Linux/macOS (depending on generated launcher):

~~~bash
./build/install/mixed-jvm-lab/bin/mixed-jvm-lab
~~~

Windows:

~~~powershell
.\build\install\mixed-jvm-lab\bin\mixed-jvm-lab.bat
~~~

Expect the same four lines of Main stdout. The distribution includes runtime library JARs managed by Gradle.

## 15. Kotlin stdlib, Kotlin Compiler, and Kotlin Gradle Plugin Differ

A project may involve three components with distinct roles:

1. **org.jetbrains.kotlin.jvm plugin**: integrates the Gradle task model, Kotlin compiler, source sets, incremental compilation, and toolchains.
2. **Kotlin compiler**: turns `.kt` into JVM bytecode.
3. **kotlin-stdlib**: provides Kotlin runtime APIs/classes for the application.

With current Kotlin/JVM plugins, Kotlin stdlib is normally added automatically. The Kotlin versions of stdlib/reflect/compiler must align to avoid metadata/binary incompatibility.

### 15.1. Checking the Dependency Graph

~~~bash
./gradlew dependencies \
  --configuration runtimeClasspath \
  --console=plain

./gradlew dependencies \
  --configuration testRuntimeClasspath \
  --console=plain
~~~

Observe the resolved Kotlin stdlib version. If you must fix a mismatch:

~~~bash
./gradlew dependencyInsight \
  --dependency kotlin-stdlib \
  --configuration runtimeClasspath \
  --console=plain
~~~

**Do not blindly copy a different Kotlin stdlib dependency version** into `implementation` to "override" the compiler. Check the plugin version, platform/BOM/constraints, and `dependencyInsight` first.

### 15.2. Kotlin stdlib Is Not the JUnit Engine

Kotlin stdlib lets Kotlin code run; it does not provide the JUnit Jupiter test engine. The Kotlin JVM plugin also does not automatically enable **useJUnitPlatform()** in every configuration. The lab explicitly declares JUnit test dependencies and **useJUnitPlatform()**.

### 15.3. KGP Version and Embedded Kotlin DSL Version Are Not Identical

Gradle embeds its own Kotlin runtime/DSL support to compile **build.gradle.kts** and some plugins. The Kotlin version embedded in Gradle can differ from the **org.jetbrains.kotlin.jvm** version used for **application Kotlin sources**. Do not conclude "Gradle has embedded Kotlin" means you can omit the Kotlin JVM plugin in an app.

## 16. JVM Target Compatibility Is an Error to Catch Early

The Kotlin Gradle plugin checks **related compile tasks** such as:

- **compileKotlin** and **compileJava** in the `main` source set.
- **compileTestKotlin** and **compileTestJava** in the `test` source set.

If Kotlin **jvmTarget** does not match Java **targetCompatibility** or Java compile configuration, the Gradle/Kotlin plugin may report **Inconsistent JVM-target compatibility detected for tasks ...**.

### 16.1. Incorrect Example

~~~groovy
kotlin {
    compilerOptions {
        jvmTarget.set(
            org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
        )
    }
}

java {
    targetCompatibility = JavaVersion.VERSION_11
}
~~~

This is an **illustrative error snippet**, not used in the complete lab. Kotlin emits Java 17 bytecode while `JavaCompile` targets Java 11, which can cause mismatched metadata/variants and runtime requirements.

### 16.2. Correct Approach

Use a consistent toolchain:

~~~groovy
kotlin {
    jvmToolchain(17)
    compilerOptions {
        jvmTarget.set(
            org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
        )
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release.set(17)
}
~~~

This combination controls both the Kotlin JVM target and Java release target to 17. If you need to build for Java 11 consumers, configure both targets accordingly and only use APIs compatible with Java 11.

### 16.3. Do Not "Fix" with IGNORE

You may encounter the Gradle property:

~~~properties
kotlin.jvm.target.validation.mode=ignore
~~~

This is an **anti-pattern when used just to hide errors**. Target mismatch validation exists to protect compatibility. Only change the validation mode for a specific reason when you understand the consequences; the normal fix is aligning toolchains/targets.

### 16.4. Gradle JVM vs Compiler Target

If Gradle runs on JDK 21 while Kotlin/Java target 17, that is **not automatically an error** if Gradle/KGP support and toolchains are properly configured. What needs checking is that the related compile tasks have compatible targets and the actual compiler/test JVM is chosen correctly.

## 17. Java ↔ Kotlin Interoperability Beyond the Lab

The two languages share bytecode but do not share identical source-level semantics.

### 17.1. Java Calling Kotlin Properties

Kotlin:

~~~kotlin
class Customer(val id: String, var displayName: String)
~~~

Java:

~~~java
Customer customer = new Customer("1", "Ada");
String id = customer.getId();
customer.setDisplayName("Grace");
String current = customer.getDisplayName();
~~~

In Kotlin, **val** normally generates a getter, and **var** generates a getter/setter. Java does not access **customer.displayName** as a public Java field unless the field is exposed via an appropriate mechanism.

Kotlin properties starting with **is** have special getter/setter naming rules; when building a Java-facing API, inspect the generated bytecode/JVM signatures.

### 17.2. `@JvmField`

Kotlin:

~~~kotlin
class Configuration {
    @JvmField
    val answer: Int = 42
}
~~~

Java can read:

~~~java
int n = new Configuration().answer;
~~~

**@JvmField** exposes a field instead of just a getter, subject to Kotlin docs restrictions (property with backing field, not private, not delegated, not open/override/const). Do not use it broadly if public Java fields will make the API harder to evolve.

### 17.3. Kotlin `companion` and `object`

Kotlin:

~~~kotlin
class TokenFactory {
    companion object {
        @JvmStatic
        fun create(): String = "SAFE"
    }
}
~~~

Java:

~~~java
String result = TokenFactory.create();
~~~

Without **@JvmStatic**, Java normally calls via **TokenFactory.Companion.create()**. For a Kotlin `object`, Java has the **INSTANCE** singleton, while `@JvmStatic` adds static-call convenience.

### 17.4. Top-Level Function JVM Class Name

If file **Format.kt** has:

~~~kotlin
package demo.api

fun normalize(value: String): String = value.trim()
~~~

Java normally calls:

~~~java
String s = demo.api.FormatKt.normalize("  A  ");
~~~

If **@file:JvmName("TextApi")** is added, Java calls **demo.api.TextApi.normalize(...)**. Renaming the file when `@JvmName` is absent can break the binary API of a library consumed from Java.

### 17.5. Default Parameters

A Kotlin function with default values does not automatically generate every Java overload. Use **@JvmOverloads** on APIs that must support Java callers. Replacing a set of Java overloads with a single Kotlin function with defaults can break Java source/binary compatibility if overloads Java relies on are removed.

### 17.6. Checked Exceptions and `@Throws`

Kotlin does not require declaring checked exceptions in source like Java. When a Java caller needs checked exceptions in the method signature, Kotlin provides **@Throws(...)**:

~~~kotlin
@Throws(java.io.IOException::class)
fun loadText(): String {
    throw java.io.IOException("TEST_IO")
}
~~~

This is an **illustrative snippet**, not called in the lab's `Main`. Java callers must catch/declare throws according to the generated API signature. Do not include secrets in raw exception messages in production.

### 17.7. Platform Types and Nullability

Java declarations without nullability annotations can appear as Kotlin platform types **String!**. The compiler lets you treat them as nullable or non-nullable, but that is not a runtime non-null guarantee.

You should:
- Pass values across the boundary as **String?** when they may be null.
- Use null-aware calls **?.** and Elvis **?:**.
- Add standard nullability annotations to Java APIs once the team chooses an annotation set.
- Write tests for null/empty/blank handling.
- Do not use **!!** just to silence the compiler.

Conversely, when Java calls a Kotlin function taking non-null **String**, passing `null` can trigger a Kotlin-generated runtime check throwing an exception. A Kotlin nullable **String?** does not automatically turn the Java signature into `Optional`.

### 17.8. Generics, Variance, and Wildcards

Kotlin **List<out T>**, mutable collections, and Java **List<? extends T>** have different semantics. The Kotlin compiler may emit JVM wildcards to preserve variance, sometimes making Java caller APIs verbose or awkward to call.

**@JvmSuppressWildcards** / **@JvmWildcard** help at certain boundaries, but add them only after checking the exact Java signature via `javap` or IDE. Do not arbitrarily "strip wildcards" as that can affect type safety and binary APIs.

### 17.9. Kotlin Data Classes

Kotlin:

~~~kotlin
data class User(val id: String, val active: Boolean)
~~~

Java can call constructors/getters, **component1()**, **component2()**, and **copy(...)** under the appropriate signature conditions. Do not equate a data class with a Java record: equality, copy semantics, nullability, serialization frameworks, and bytecode APIs can differ.

### 17.10. Java Records and Kotlin

Kotlin/JVM can work with Java records when toolchain/targets align. Java record accessors **name()**, **age()** are not necessarily usable in Kotlin with JavaBeans property syntax. Verify Kotlin compiler/IDE behavior and keep Java records as clear immutable APIs when both languages use them.

### 17.11. `suspend` Functions from Java

A Kotlin **suspend fun** has a JVM representation involving **Continuation**. Java cannot directly call a suspend function like a normal blocking method. To expose coroutine APIs to Java, create a **Java-friendly boundary** such as `CompletionStage`/`CompletableFuture` or an appropriate adapter using a managed `kotlinx-coroutines` version.

Do not say "a Kotlin coroutine is automatically a Java Future". The two APIs have different lifecycles, cancellation, and exception propagation.

### 17.12. Kotlin Value Classes

**@JvmInline value class** can have an unboxed/mangled bytecode representation that is difficult to call directly from Java. Current Kotlin documentation provides mechanisms to expose boxed representations depending on version/opt-in. For common Java APIs, prefer a simple public class/DTO or ABI-tested wrapper rather than exposing a value class whose JVM signature you have not verified.

## 18. Source Sets and Custom Directories

By default, use **src/main/kotlin** and **src/main/java**. If an organization has legacy folders, configure the corresponding source sets.

Example **only to be used when directories actually exist**:

~~~groovy
sourceSets {
    main {
        java.srcDirs = ['src/main/java', 'src/legacy/java']
        kotlin.srcDirs = ['src/main/kotlin', 'src/legacy/kotlin']
    }
}
~~~

This is an extension snippet, not part of the complete lab. Overly broad `sourceSets` configurations can make Gradle accidentally compile generated outputs or test sources; avoid adding **build/** directories as source roots with hardcoded paths when task generation is not yet wired via providers.

### 18.1. Generated Kotlin/Java Sources

If a code-generation task produces **.kt** or **.java** files:

- Declare inputs and output directory.
- Generate files under **build/generated/**.
- Wire the output provider properly into the source set/compiler task.
- Do not commit generated files unless the project has an explicit policy.
- Do not let two tasks write to the same output folder.
- Do not manually use **tasks.compileKotlin.dependsOn(... )** if the producer output can be wired via a provider so Gradle infers the dependency automatically.

### 18.2. Test Source Sets

The Gradle Java plugin provides `main`/`test` by default. **compileTestKotlin** processes Kotlin tests, and **compileTestJava** processes Java tests. If you create an `integrationTest` source set or a new JVM test suite, verify whether the Kotlin plugin creates the corresponding compilation automatically or needs explicit configuration.

Do not expect **src/integrationTest/kotlin** to run automatically just because the folder name exists; you must define the test suite/source set, classpath, and test task properly.

### 18.3. Multi-Project vs Mixed-Language Single Project

This lesson focuses on **a single project containing both Java and Kotlin**. However, in a multi-project build you can also split:
- `:java-core` pure Java
- `:kotlin-service` Kotlin
- `:app` mixed Java/Kotlin

When splitting modules, Gradle project dependencies/variants coordinate the classpath. Do not create a dependency cycle **:java-core -> :kotlin-service -> :java-core**. With mixed sources in the same module, the compiler plugin handles interop without creating project dependency cycles.

## 19. Task Graph: Main and Test Compilations

At a conceptual level:

~~~text
compileKotlin   + Java source declarations
      |
      v
compileJava  (sees Kotlin compiled classes)
      |
      v
classes
      |
      +------------------------+
      |                        |
      v                        v
compileTestKotlin         compileTestJava
      |                        |
      +------------+-----------+
                   |
                   v
               testClasses
                   |
                   v
                  test
~~~

This is a **learning diagram**: task dependencies/classpaths are managed by the plugin and may vary across versions. Kotlin test compilation and Java test compilation also consume main outputs, so they are not two completely independent branches in every build. To view the actual task graph, use Gradle **--dry-run**.

~~~bash
./gradlew test --dry-run --console=plain
~~~

**--dry-run** lists the selected tasks without executing actions; do not use its output to prove code compiled or tests passed.

### 19.1. What Do Task Outcomes Mean?

| Outcome | Meaning |
| --- | --- |
| **UP-TO-DATE** | Current inputs/outputs are valid; the task did not need to run its action |
| **FROM-CACHE** | Outputs were restored from the Gradle build cache |
| **NO-SOURCE** | No matching source files |
| **SKIPPED** | Task skipped due to a condition |
| Task with no suffix | Task may have executed its action |
| **FAILED** | Task action/validation/compilation/test failed |

If a project has no Kotlin tests, **compileTestKotlin** can be `NO-SOURCE`. If `compileTestJava` is `NO-SOURCE`, that does not mean `compileTestKotlin` failed. If the `test` task is `UP-TO-DATE`, no new tests executed in that invocation.

### 19.2. Do Not Guess-Edit Task Dependencies

The Kotlin Gradle plugin already configures the required dependencies for `main`/`test`. Forcing **compileJava.dependsOn(compileKotlin)** is not always needed because the plugin manages it; doing so can make build logic brittle. Worse is forcing **compileKotlin.dependsOn(compileJava)** and creating a cycle when Java references Kotlin.

## 20. Reading Compiler Diagnostics and Gradle Logs

To investigate source/Kotlin compiler issues:

~~~bash
./gradlew compileKotlin \
  --console=plain --info

./gradlew compileJava \
  --console=plain --info

./gradlew test \
  --console=plain --stacktrace
~~~

**--info** produces longer logs; check IDE/CI privacy policies before sharing. In bug reports, record the task path, Gradle/KGP version, Java toolchain, exact error, and minimal reproducer source; do not upload all of **~/.gradle/** or full environment dumps.

### 20.1. Kotlin Errors

Kotlin compiler messages typically point to the **.kt** file and line/column, such as **Unresolved reference**. Common causes:
- Wrong package/import.
- Kotlin JVM plugin not applied.
- Source file not under a configured Kotlin source directory.
- Wrong dependency scope.
- Java method/property signature differs from what the Kotlin caller expects.
- Compiler/Kotlin metadata version mismatch.

### 20.2. Java Errors

**cannot find symbol** when Java `Main` calls Kotlin can result from:
- **@file:JvmName** differing from the name used by the Java caller.
- Kotlin file not compiled into the `main` source set.
- Kotlin compilation failed earlier.
- Java compiled with raw `javac` without Kotlin outputs.
- Kotlin declaration is `internal`/`private` or has a mangled signature.
- Java/Kotlin code belongs to modules with an incorrect dependency relationship.
- Stale IDE cache/source model.

### 20.3. JVM Runtime Errors

**NoClassDefFoundError: kotlin/jvm/internal/Intrinsics** suggests Kotlin stdlib is missing from the runtime classpath when running directly via `java`. Use Gradle **run/installDist** or the proper classpath, rather than copying a few `.class` files to fake an executable.

**UnsupportedClassVersionError** means a class was compiled to higher bytecode than the running JVM supports. Check **java -version**, Java toolchain, Kotlin `jvmTarget`, Java `options.release`, and the runtime executor.

**NoSuchMethodError/AbstractMethodError** can indicate binary incompatibility after changing the Kotlin compiler/plugin, Java-facing function overloads, or Kotlin library runtime version. Inspect resolved dependencies and bytecode ABI rather than immediately deleting Gradle caches.

## 21. Dependency Scopes: Java/Kotlin in One Gradle Configuration Model

Common dependencies:

| Configuration | Purpose | Example |
| --- | --- | --- |
| **implementation** | Dependency needed to compile/run the app but not exposed as a `java-library` API | Kotlin library, logging implementation |
| **api** | Public API dependency in a `java-library` project | DTO types in public signatures |
| **compileOnly** | Present at compile time, not automatically on runtime classpath | Annotation APIs provided differently at runtime |
| **runtimeOnly** | Needed at runtime, not compilation | JDBC driver |
| **testImplementation** | Dependencies for Java/Kotlin tests | JUnit Jupiter |
| **testRuntimeOnly** | Test runtime engine/launcher | JUnit Platform Launcher |
| **annotationProcessor** | Java annotation processors | MapStruct processor for `javac` |
| **kapt** | Annotation processing bridge for Kotlin in projects with `kapt` enabled | Java annotation API processor supported by `kapt` |
| **ksp** | Kotlin Symbol Processing plugin configuration (when using KSP) | Compatible KSP processor |

Kotlin and Java sources in **the same main source set** share the same Gradle configurations such as **implementation**, **runtimeOnly**, and classpaths with their respective roles. You do not need to invent **kotlinImplementation** for a standard JVM project.

### 21.1. `implementation` vs `api`

If a mixed-language library publishes a Kotlin class with a public signature:

~~~kotlin
fun parse(input: ExternalParser): Result
~~~

then the **ExternalParser** type is part of the API; consumers need the appropriate compile dependency. In a **java-library** project, distinguishing **api** from **implementation** helps avoid unnecessary downstream recompilation.

Do not push every dependency to `api` just because the Kotlin type system requires importing some types; design the API and dependency declarations consistently.

### 21.2. Kotlin BOM/stdlib Alignment

Current Kotlin Gradle plugins have rules for managing the Kotlin stdlib version. When the dependency graph includes multiple Kotlin libraries (`stdlib`, `reflect`, `coroutines`, `serialization`), use resolved dependency reports to check versions. If a project needs locked versions, consider Gradle version catalogs/platforms/constraints per policy.

Do not force all **org.jetbrains.kotlinx** artifacts to match the exact Kotlin compiler version: `kotlinx-coroutines`/`kotlinx-serialization` runtimes have their own version lines.

### 21.3. Dependency Resolution Is Not a Compiler Error

If Gradle fails with **Could not resolve org.jetbrains.kotlin...**, check Maven/network/proxy/plugin repositories first. If resolution succeeds but Kotlin source reports **Unresolved reference**, the dependency may be in the wrong compile configuration or the API may not exist in the resolved version.

## 22. Kotlin Annotation Processing: KSP, `kapt`, and Java APT

A Java/Kotlin project may use MapStruct, Dagger, Room, Hibernate/JPA, validation, or serialization plugins.

### 22.1. Java `annotationProcessor`

Java source annotation processors run through `javac` when declared:

~~~groovy
dependencies {
    annotationProcessor 'group.example:example-processor:1.0'
}
~~~

This is an **illustrative snippet**; `group:artifact` is a teaching placeholder, not a runnable dependency. For a real processor, use official coordinates/versions, pin the version, and verify incremental annotation processing support.

### 22.2. `kapt`

**kapt** (Kotlin annotation processing tool) lets many Java annotation processors work with Kotlin declarations via generated stubs. It has overhead, compatibility limits, and requires plugin configuration:

~~~groovy
plugins {
    id 'org.jetbrains.kotlin.jvm' version '2.4.21'
    id 'org.jetbrains.kotlin.kapt' version '2.4.21'
}
~~~

This is an **extension plugin snippet**, not part of the complete lab `build.gradle`. If using a processor, add **kapt '...'** with a real dependency. Do not try putting every processor in **annotationProcessor** and expect Kotlin sources to be fully processed.

### 22.3. KSP

**Kotlin Symbol Processing (KSP)** is often the right choice if the framework already provides a compatible KSP processor. KSP has its own API and the plugin version must be chosen according to KSP/Kotlin compatibility. Do not just pick a KSP version matching the Kotlin plugin number and assume it is right.

**KSP does not automatically replace all annotation processors**; some processors only support Java APT or `kapt`. When migrating, check the generated source layout, task graph, and output compatibility.

### 22.4. Impact on the Task Graph

Generated sources must be produced before the right compilation task and wired via appropriate providers/task dependencies. **Unresolved reference generatedType** errors often come from:
- The processor not running.
- Wrong processor configuration (`kapt`/`ksp`/`annotationProcessor`).
- Generated source root not registered with IDE/Gradle.
- Processor incompatible with Kotlin compiler/plugin version.
- Generated file in another module lacking a dependency.
- Build cache holding invalid output or plugin missing `@Input`/`@Output` declarations.

Do not manually force compile order before inspecting the actual task graph.

## 23. Incremental Compilation and Build Cache

The Kotlin Gradle plugin enables incremental compilation by default for Kotlin/JVM under normal conditions. It tracks source/classpath changes and uses classpath snapshots to avoid overly broad recompilation.

A sequence:

~~~bash
./gradlew clean classes --console=plain
./gradlew classes --console=plain
~~~

After the first run, with no source changes, `compileKotlin`/`compileJava` can be **UP-TO-DATE**. That is not proof the compiler ran very fast the second time; the second time, compiler actions may not have run at all.

### 23.1. Changing a Kotlin Implementation

If you change the body of **greeting()** while preserving the Kotlin ABI/JVM method signature, Gradle/Kotlin compiler can recompile only affected sources and avoid forcing every downstream Java compilation to rerun under suitable conditions.

However, Kotlin has **inline functions**, constants, default argument implementations, and metadata that can affect semantic dependencies. Do not naively conclude "a body change never affects Java".

### 23.2. Changing a Java ABI

If `JavaText.prefix()` changes return type or a Java class changes public method signatures, Kotlin code calling it may need recompilation. Gradle/KGP uses classpath snapshots to determine what is affected. Changing only a Java private implementation may let Kotlin tasks avoid recompiling depending on context.

### 23.3. Disabling Incremental Compilation for Investigation, Not as a Default Fix

A Kotlin JVM project can use the Gradle property:

~~~properties
kotlin.incremental=false
~~~

or command:

~~~bash
./gradlew compileKotlin \
  -Pkotlin.incremental=false \
  --console=plain
~~~

This is an experiment to isolate an incremental compiler issue, **not a long-term recommendation**. Turning off incremental compilation slows down large builds; the first run after changing policy cannot be compared fairly with a warm incremental build.

### 23.4. Build Cache

Kotlin compile tasks can use the Gradle task output build cache. When a task is **FROM-CACHE**, Gradle restores compiled outputs instead of compiling. This differs from the **dependency cache** storing downloaded JARs and the **configuration cache** storing the configuration model.

~~~bash
./gradlew classes --build-cache --console=plain
./gradlew clean classes --build-cache --console=plain
~~~

The run after `clean` may be `FROM-CACHE` **if a matching cache entry exists**, which is not guaranteed. Enabling the build cache does not automatically make every custom processor/task cacheable.

### 23.5. Kotlin Daemon

The Kotlin compiler can use a separate daemon process to optimize compile sessions; it is not the Gradle Daemon. When facing slow builds or memory issues, read the Kotlin plugin build report/daemon diagnostics and check JVM args and process count. Do not kill daemons or raise heap without measuring.

### 23.6. Kotlin Build Reports

The Kotlin plugin supports build reports showing compilation phases, timings, and incremental compilation causes. When diagnosing performance, consult current plugin version documentation to enable reports properly; do not rely on deprecated flags. Build Scans show task durations, while Kotlin-specific reports can detail compiler work more finely.

## 24. IDEs: IntelliJ, Android Studio, Eclipse, VS Code

### 24.1. IntelliJ IDEA

The IDE normally recognizes **src/main/kotlin** and **src/main/java** after importing/syncing the Gradle project. When code reports **Unresolved reference** only in the editor:

- Verify the Kotlin/JVM plugin is in the right project.
- Use the Gradle Wrapper distribution.
- Choose an appropriate Gradle JVM.
- Sync the Gradle project.
- Compare with **./gradlew classes**: if CLI fails it is a real build error; if CLI passes but the editor fails, investigate IDE indexing/IDE Kotlin plugin/model.
- Check Kotlin source roots/module model and Gradle-delegated builds.

Do not delete all of **~/.gradle** when the problem is just IDE indexing.

### 24.2. Android Studio

Android has the Kotlin Android plugin, Android Gradle Plugin, and separate `compileOptions`, so the JVM lab's `build.gradle` **does not apply verbatim to Android**. This lesson covers a plain JVM project; Android has different source sets/variants/tasks and plugin compatibility.

### 24.3. Eclipse Buildship / VS Code

Kotlin editor/compiler support can depend on plugins/extensions. The Gradle CLI remains the unified execution source of truth. Compare **./gradlew test** with IDE-runner tasks and note which one runs JUnit Platform.

### 24.4. Kotlin IDE Plugin vs Kotlin Gradle Plugin

IDEs may bundle their own Kotlin tooling/compiler analysis version. Build execution should go through the Gradle Wrapper and the Kotlin Gradle plugin declared in the project. If you see IDE plugin incompatibility warnings, record the versions and check release notes; do not alter app dependencies to work around IDE indexing issues.

## 25. CI for Mixed Java/Kotlin Projects

A minimal GitHub Actions workflow:

Create **.github/workflows/mixed-jvm.yml**:

~~~yaml
name: Mixed Java and Kotlin JVM

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Install JDK 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v6

      - name: Compile and test
        run: |
          ./gradlew --no-daemon clean test \
            --console=plain

      - name: Verify Java main with Kotlin classes
        shell: bash
        run: |
          output="$(./gradlew -q run)"
          expected="$(printf '%s\n' \
            'JAVA+KOTLIN:Java' \
            'PAIR:Gradle' \
            'Hi, Ada!' \
            'KOTLIN_2_4')"
          test "$output" = "$expected"

      - name: Upload JUnit XML
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: java-kotlin-test-results
          path: build/test-results/test/TEST-*.xml
          if-no-files-found: warn
          retention-days: 14
~~~

This is a **CI example**, not an executed run log. A cold runner needs to resolve the Kotlin plugin/stdlib/JUnit via the internet or an internal Maven mirror; CI must be granted proper access to approved repositories.

### 25.1. Do Not Mask Test Failures

- Do not use **|| true** on `./gradlew test`.
- If a Java or Kotlin test fails, the process exits nonzero and the job must turn red.
- **if: always()** for uploading JUnit XML only preserves diagnostics, it does not make the build pass.
- Do not upload Gradle User Home, credentials, or the entire workspace.
- Do not grant signing/publish tokens to untrusted PR jobs.
- Pin the JDK and Gradle Wrapper version in the repository.

### 25.2. Reproducibility in CI

- Do not use dynamic versions like Kotlin plugin **2.+**.
- Keep complete Wrapper files.
- Use dependency locking/verification if required by the team.
- Be mindful of OS line endings/encoding/timezone.
- Have at least one Java caller test and one Kotlin caller test, not just pure Java app tests.
- Do not judge compile success solely from a task being `FROM-CACHE`; add clean/forced compilation in appropriate quality jobs.
- If using a remote build cache, allow only trusted jobs to push and protect the cache against poisoning.

## 26. Incrementally Migrating Java to Kotlin Without Breaking the Build

### Step 1 — Add the Kotlin JVM Plugin

Keep Java sources unchanged, add the plugin and toolchain. Run:

~~~bash
./gradlew clean classes test --console=plain
~~~

Do not change business logic in the same commit if you want to isolate plugin integration.

### Step 2 — Add a Small Kotlin Class

Write a class or utility in Kotlin, place it in **src/main/kotlin**, and have Java call it. Run Java tests and Kotlin tests. If the team is not ready yet, start with a Kotlin test/helper outside the public library ABI.

### Step 3 — Write Kotlin Calling Existing Java APIs

Create a Kotlin facade using `JavaText` or an existing Java service. For unannotated Java nullability, add explicit `String?` where needed. Do not convert all DTOs to Kotlin data classes at once.

### Step 4 — Keep Java-Facing APIs Stable

If multiple Java modules/clients call existing functions, use **@JvmName**, **@JvmStatic**, **@JvmOverloads**, or a Java facade to preserve binary names/signatures. Verify with **javap** and tests consuming the APIs from Java.

### Step 5 — Migrate Tests and Services Incrementally

Convert Java to Kotlin per feature in each module. Only remove Java annotation processing dependencies or plugins after confirming no remaining processors/Java sources need them.

### Step 6 — Monitor Performance

Adding the Kotlin compiler can increase configuration overhead, JVM memory, and cold build compile times. Measure incremental developer loops, test outcomes, and CI times. Do not treat "Kotlin is more concise" as proof that builds are always faster.

### Step 7 — Upgrade Versions Separately and with Verification

Do not upgrade Gradle Wrapper, Kotlin plugin, JDK target, Kotlin coroutines, JUnit, and IDE plugin in the same commit without reason. Check the Kotlin/Gradle compatibility matrix and CI results after each change.

## 27. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Plugin `org.jetbrains.kotlin.jvm` not found | Plugin marker repo/network/version | Check `plugins {}` and `pluginManagement` |
| `Unresolved reference` in Kotlin | Wrong import/package, source root, or dependency | Inspect `compileKotlin`, `sourceSets`, `dependencies` |
| `cannot find symbol KotlinMessageApi` | Wrong JVM facade name or `compileKotlin` failed | Check `@file:JvmName`, task graph |
| Java Main fails to compile with standalone `javac` | Missing Kotlin class files/classpath | Use `./gradlew classes` or build proper classpath |
| `Inconsistent JVM-target compatibility` | Kotlin `jvmTarget` differs from Java target | Align `jvmToolchain`, `compilerOptions`, `options.release` |
| Kotlin `.kt` source not compiled | Placed in wrong directory/sourceSet | Use `src/main/kotlin` or `sourceSets.kotlin` |
| Java source in `src/main/kotlin` ignored | Not a Java source root | Move to `src/main/java` |
| `compileTestKotlin NO-SOURCE` | No Kotlin tests present | Check test directories; do not assume error |
| JUnit tests not executed | Missing `useJUnitPlatform`/JUnit deps/test sourceSet | Inspect reports, test task config |
| `NoClassDefFoundError Intrinsics` | Missing Kotlin stdlib at runtime | Use Gradle `run`/`installDist`, `runtimeClasspath` |
| Kotlin metadata version mismatch | Incompatible Kotlin library/Compiler version | `dependencyInsight`, align Kotlin versions |
| `UnsupportedClassVersionError` | Running on a JVM lower than compiled bytecode | Align runtime/JDK/targets |
| `NoSuchMethodError` after refactor | Java-facing JVM signature changed | ABI tests, `@JvmName`/`@JvmOverloads` |
| `NullPointerException` from platform type | Java method unexpectedly returned null | Explicit `String?`, Java nullability contracts |
| Java call to Kotlin default parameter fails | Missing Java overload | `@JvmOverloads` or explicit overload |
| Kotlin object static method not found | Missing `@JvmStatic` or wrong `INSTANCE` usage | Check Java-facing API |
| Kotlin property field not visible | Property has getter/setter, not field | `getX()`/`setX()`, `@JvmField` when appropriate |
| KSP generated class missing | Processor/plugin variant/version/source roots | Check KSP task + compatible versions |
| `kapt` processor does not run | `kapt` not applied or wrong dependency config | `kapt` plugin and processor coordinates |
| Java `annotationProcessor` does not process Kotlin | `javac` APT differs from Kotlin processing | Use KSP/`kapt` depending on processor |
| `FROM-CACHE` even after Gradle `clean` | Build cache entry exists | Use `--no-build-cache` when investigating |
| `compileKotlin UP-TO-DATE` | Inputs/outputs valid | Change source or use `--rerun-tasks` intentionally |
| IDE red, CLI green | IDE indexing/SDK/Gradle model mismatch | Sync IDE, check Gradle JVM |
| Kotlin stdlib duplicate/conflict | Transitive Kotlin libraries mismatched versions | `dependencyInsight`/`runtimeClasspath` |
| Gradle 9 upgrade breaks old plugin | KGP/Gradle APIs incompatible | Choose a supported Kotlin plugin version |
| Slower build after Kotlin adoption | Kotlin daemon, cold builds, annotation processors | Build reports, A/B performance measurement |
| Runtime JAR missing dependencies | Plain JAR is not a fat JAR | Use application distribution, dependencies |
| Kotlin coroutines hard to call from Java | `suspend` function has `Continuation` signature | Create `CompletionStage` adapter |
| Wrong Java compile version in CI | Toolchain missing JDK or Java settings override | `./gradlew --version`, `--info`, toolchain resolver |

### 27.1. When Facing Incompatible JVM Target

Run:

~~~bash
./gradlew clean classes \
  --console=plain --info
~~~

Inspect **compileKotlin/compileJava** target values and toolchain. Do not fix by disabling validation without adjusting actual bytecode targets.

### 27.2. When Facing Kotlin Unresolved Reference

Confirm the source file is in **src/main/kotlin** or configured Kotlin `sourceSets`, package/imports are correct, and Java dependencies are in main `compileClasspath`. Do not depend on classes from **src/test/java** inside main Kotlin classes.

### 27.3. When Java Main Cannot See a Kotlin Class

Check:

~~~bash
./gradlew classes --console=plain
./gradlew -q run
~~~

If Gradle succeeds while raw `javac` fails, that indicates an incomplete manual classpath, not a broken Kotlin plugin.

### 27.4. When a Class Is Missing at Runtime

~~~bash
./gradlew dependencies \
  --configuration runtimeClasspath \
  --console=plain
~~~

Is Kotlin stdlib/other libraries on Gradle `runtimeClasspath`? If so, use **run** or **installDist**; avoid copying class files to **out/** and running with a classpath missing Kotlin stdlib.

## 28. Practice Exercises

### Exercise 1 — Groovy DSL and Kotlin DSL

Rewrite the `plugins` block for `build.gradle.kts`. Distinguish between the Gradle script being Kotlin DSL and the Kotlin compiler processing project `.kt` files.

### Exercise 2 — Java Calling a Kotlin Top-Level Function

Run Java `Main` in the lab and verify **KotlinMessageApi.greeting(" Java ")** prints **JAVA+KOTLIN:Java**. Remove `@file:JvmName` in an experimental branch and update the Java caller to the generated facade name; explain the ABI change.

### Exercise 3 — Kotlin Calling Java

In `KotlinInteropTest`, check `JavaText.javaOnly()`. Change `JavaText.prefix()` in an experimental branch and note which tasks need to rerun; do not change packages or public signatures in the same experiment.

### Exercise 4 — Kotlin Properties from Java

Create Kotlin class **Customer(val id: String, var displayName: String)**. Write a Java test calling `getId()`, `getDisplayName()`, and `setDisplayName()`. Why is `customer.id` not a public Java field?

### Exercise 5 — Default Parameters

Remove `@JvmOverloads` from `salutation()` and compile `JavaInteropTest`. Record the exact compiler error, then restore the annotation. Does the Kotlin test calling `salutation("Ada")` change?

### Exercise 6 — Singleton Interop

Remove `@JvmStatic` from `KotlinStatus.version()`, test the Java caller `KotlinStatus.version()`, and then change it to `KotlinStatus.INSTANCE.version()`. Explain the different call paths.

### Exercise 7 — Nullability

Change `safeDisplayName` to call **JavaText.maybeName(false).trim()** without a null check (only in an experimental branch). What happens? Fix it using `String?` and the Elvis operator.

### Exercise 8 — JVM Target

Set Kotlin `jvmTarget` to 17 and Java target to 11, and observe the validation error. Restore target 17; do not set validation mode to `IGNORE`.

### Exercise 9 — Source Directories

Move `KotlinMessage.kt` to `src/main/java` and observe plugin source recognition under the current configuration. Explain why the `src/main/kotlin` convention is easier to manage. Do not use a different layout for production without testing IDE sync/Gradle tasks.

### Exercise 10 — Pure Java

Compile `JavaText` and `StandaloneCheck` with **javac --release 17**. Why does that same approach fail to compile `Main.java` when it calls Kotlin declarations?

### Exercise 11 — Kotlin stdlib Runtime

Run **./gradlew dependencies --configuration runtimeClasspath**. Locate Kotlin stdlib. Why can Java `Main` in a mixed project hit `NoClassDefFoundError` when run with raw `java -cp` containing only compiled classes?

### Exercise 12 — Tests in Both Languages

Run **./gradlew clean test** and verify two test classes and six methods. Do not rely solely on `BUILD SUCCESSFUL` if the `Test` task reports `NO-SOURCE`.

### Exercise 13 — Incremental Build

Run `classes` twice and observe `UP-TO-DATE` on the second run. Change the Kotlin `greeting` implementation, observe the tasks, and explain why you cannot assume "every Java file must recompile".

### Exercise 14 — KSP/kapt

Take a real annotation processor used by your framework; check whether it supports KSP or requires `kapt`. Design the code-generation task graph and avoid dumping processor artifacts into `implementation`.

### Exercise 15 — ABI Compatibility

Use **javap** to inspect `KotlinMessageApi`, `KotlinFormatter`, and `KotlinStatus` after compilation. Record the names/signatures seen by Java consumers. What happens if you rename `@file:JvmName` or drop a published overload?

### Exercise 16 — CI

Put the lab in a JDK 17 CI job and run `test`/`run`. Record the Kotlin plugin version and Wrapper version; verify task failures are not hidden by `|| true`.

### Exercise 17 — Splitting Modules

Suppose a team has a Java core and a Kotlin service: design `:java-core -> :kotlin-service -> :app` dependencies without cycles. When is keeping mixed sources in one module simpler?

### Exercise 18 — Coroutine Boundary

Explain why Java cannot call a **suspend fun** like a normal synchronous method. Design a `CompletionStage` adapter for the Java API without writing a custom coroutine runtime scheduler.

## 29. Self-Check Questions

1. What is the Kotlin JVM plugin used for?
2. Is Gradle Kotlin DSL the same as the Kotlin JVM plugin?
3. Why does a Groovy `build.gradle` still compile `.kt` files?
4. Is Kotlin Multiplatform needed for a Java+Kotlin project targeting only the JVM?
5. What are the default source file directories?
6. Why should Java files not be placed in `src/main/kotlin`?
7. Which task compiles `.kt` files in the `main` source set?
8. Which task compiles `.java` files?
9. Can the Kotlin compiler understand Java source declarations in the same source set?
10. Why does the Java compiler need Kotlin compiled classes when Java calls Kotlin?
11. Should you manually set `compileKotlin.dependsOn(compileJava)`?
12. What does `jvmToolchain(17)` affect?
13. What type does Kotlin `compilerOptions.jvmTarget` take?
14. How does `JavaCompile.options.release` differ from Kotlin `jvmTarget`?
15. Why must related compile tasks have compatible JVM targets?
16. Should you disable validation with `IGNORE` to make a build green?
17. What problem does `@file:JvmName` solve?
18. What is the default facade class name for a top-level Kotlin function?
19. How does `@JvmStatic` help Java call a singleton/companion?
20. When is `@JvmOverloads` used?
21. What do Kotlin `val`/`var` properties look like in Java?
22. Does `@JvmField` help expose a field?
23. What is the risk when Kotlin calls a Java method that can return null without nullability annotations?
24. Is a platform type always non-null?
25. Is Kotlin `String?` equivalent to Java `Optional<String>`?
26. What effect does `@Throws` have for a Java caller?
27. Why can't Java call a `suspend fun` like a normal Java static method?
28. Is a Kotlin `data class` identical to a Java `record`?
29. How does Kotlin stdlib differ from the Kotlin Gradle plugin?
30. Does the Kotlin Gradle plugin add stdlib by convention?
31. Must the Kotlin compiler version always equal the Kotlin version embedded in Gradle DSL?
32. Which JUnit runtime do Java/Kotlin test classes need?
33. How many lines does Java `Main` stdout print in the lab?
34. What is the stdout of Java-only `StandaloneCheck`?
35. Can the entire mixed project be compiled with `javac` alone?
36. Does `jar` include all of Kotlin stdlib by default?
37. How do `run`/`installDist` differ from `java -jar` on a plain JAR?
38. How do KSP and `kapt` differ from Java `annotationProcessor`?
39. Does a compiler action run when `compileKotlin` is `UP-TO-DATE`?
40. Where are outputs retrieved from when `FROM-CACHE` occurs?
41. How does the configuration cache differ from the build cache?
42. Why shouldn't you use `--rerun-tasks` to measure incremental compile avoidance?
43. When Java `Main` encounters `NoClassDefFoundError Intrinsics`, what should you check?
44. When upgrading the Kotlin plugin, what should be checked besides source syntax?
45. In CI, why are tests needed from both Java and Kotlin?

**Suggested answers:** (1) compiler/task integration; (2) no; (3) the plugin is separate from the DSL; (4) no; (5) `main`/`test`/`java`/`kotlin`; (6) Java source root is separate; (7) `compileKotlin`; (8) `compileJava`; (9) yes; (10) JVM classpath; (11) no, it can cause a cycle; (12) aligns the toolchain; (13) `JvmTarget` enum; (14) Java API/release vs Kotlin bytecode; (15) to avoid mismatches; (16) no; (17) stabilizes the JVM facade name; (18) `FileNameKt`; (19) generates a static method; (20) Java overloads for default args; (21) getters/setters; (22) conditionally; (23) NPE; (24) no; (25) no; (26) Java `throws` declaration; (27) `Continuation`/coroutine protocol; (28) no; (29) runtime API vs build compiler plugin; (30) yes, in current KGP; (31) no; (32) Jupiter/Platform; (33) four; (34) `JAVA:Gradle`; (35) no; (36) no; (37) runtime classpath/distribution; (38) Kotlin processors vs `javac` processors; (39) no; (40) build cache; (41) config model vs task outputs; (42) forces tasks to run, masking avoidance; (43) `runtimeClasspath`/`kotlin-stdlib`; (44) Gradle/JDK/IDE/dependency compatibility; (45) ensures both compiler/interop directions.

## 30. Checklist Before Taking a Mixed Java/Kotlin Project to Production

- [ ] Gradle Wrapper version is pinned and checked for compatibility.
- [ ] Kotlin JVM plugin version is explicitly pinned; no dynamic versions.
- [ ] Gradle JVM runtime and Java toolchain satisfy the compatibility matrix.
- [ ] Kotlin `jvmTarget` and Java target/release are configured compatibly.
- [ ] `kotlin.jvm.target.validation.mode=ignore` is not used to hide errors.
- [ ] Kotlin sources are in the right source set, preferably `src/main/kotlin`.
- [ ] Java sources are in the right source set, preferably `src/main/java`.
- [ ] Kotlin main classes do not depend on test-only dependencies.
- [ ] No manual task `dependsOn` creating a `compileJava`/`compileKotlin` cycle.
- [ ] Java→Kotlin interop tests exist.
- [ ] Kotlin→Java interop tests exist.
- [ ] Test runtime uses JUnit Platform/engine and source tests are discovered.
- [ ] Kotlin stdlib on `runtimeClasspath` matches the Kotlin compiler.
- [ ] No forced override of Kotlin stdlib version without inspecting the dependency graph.
- [ ] Default args have `@JvmOverloads` where Java APIs genuinely need them.
- [ ] Top-level facade class names are stable for Java clients.
- [ ] Singleton APIs have `@JvmStatic` if Java static calls are intended.
- [ ] Kotlin properties/getters/SAM/callback APIs are verified from Java.
- [ ] Java platform types have explicit nullability handling.
- [ ] Exceptions from Kotlin do not leak sensitive data.
- [ ] `suspend`/coroutine APIs have Java adapters when needed.
- [ ] APIs using data/value classes have their JVM signatures verified.
- [ ] Annotation processors are placed in the right `annotationProcessor`/`kapt`/`KSP` configuration.
- [ ] Generated sources have clear task ownership and dependency wiring.
- [ ] Incremental compilation/build cache are properly understood and debuggable.
- [ ] Kotlin daemon memory/process behavior is monitored on large builds.
- [ ] Application distribution contains runtime dependencies.
- [ ] Plain JAR is not assumed to be a fat/executable JAR.
- [ ] IDE Gradle JVM and CLI Wrapper builds are aligned.
- [ ] CI checks Gradle test, run, and Java/Kotlin source compilation.
- [ ] CI does not expose release credentials to untrusted PRs.
- [ ] Build logs, scans, and artifacts contain no secrets.
- [ ] Independent upgrade and rollback plans exist for Gradle/Kotlin/JDK.
- [ ] Tests protect the Java-facing binary API when the library has consumers.

## 31. Official Documentation

- [Kotlin — Configure a Gradle project](https://kotlinlang.org/docs/gradle-configure-project.html)
- [Kotlin — Compiler options in the Kotlin Gradle plugin](https://kotlinlang.org/docs/gradle-compiler-options.html)
- [Kotlin — Calling Kotlin from Java](https://kotlinlang.org/docs/java-to-kotlin-interop.html)
- [Kotlin — Calling Java from Kotlin](https://kotlinlang.org/docs/java-interop.html)
- [Kotlin — Compilation and caches in the Kotlin Gradle plugin](https://kotlinlang.org/docs/gradle-compilation-and-caches.html)
- [Kotlin — Releases and upgrade notes](https://kotlinlang.org/docs/releases.html)
- [Kotlin — Java/JVM Overview](https://kotlinlang.org/docs/jvm-get-started.html)
- [Kotlin — KSP Overview](https://kotlinlang.org/docs/ksp-overview.html)
- [Kotlin — kapt](https://kotlinlang.org/docs/kapt.html)
- [Gradle — Building Java & JVM projects](https://docs.gradle.org/current/userguide/building_java_projects.html)
- [Gradle — Application plugin](https://docs.gradle.org/current/userguide/application_plugin.html)
- [Gradle — Java Library plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html)
- [Gradle — JVM toolchains](https://docs.gradle.org/current/userguide/toolchains.html)
- [Gradle — Java testing](https://docs.gradle.org/current/userguide/java_testing.html)
- [Gradle — Dependency configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html)
- [Gradle — Dependency insight and reports](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
- [Gradle — Build cache](https://docs.gradle.org/current/userguide/build_cache.html)
- [Gradle — Configuration cache](https://docs.gradle.org/current/userguide/configuration_cache.html)
- [Gradle — Upgrade to Gradle 9](https://docs.gradle.org/current/userguide/upgrading_major_version_9.html)
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html)

**Conclusion:** Integrating Kotlin JVM with Java does not require splitting a project into two applications. **org.jetbrains.kotlin.jvm** attaches the Kotlin compiler to the Gradle Java ecosystem; the **application/java** plugins provide JVM tasks/runtime/distribution, while **jvmToolchain** and **compilerOptions.jvmTarget** keep compiler targets aligned. Organize source folders by convention, let Gradle orchestrate compile tasks, write tests from both sides, and design Java-facing APIs with `@file:JvmName`, `@JvmStatic`, `@JvmOverloads`, and explicit nullability. The result is a project that can adopt Kotlin incrementally while still using existing Java code and maintaining reproducible builds across IDEs and CI without restructuring the whole repository.