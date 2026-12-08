# annotationProcessor and testAnnotationProcessor in Gradle: Separating Processor Paths for Main and Test

## 1. Problem Statement and Learning Objectives

In a Java project, annotations such as **@GenerateMarker**, **@Mapper**, **@AutoService**, or Lombok annotations can be processed by an **annotation processor** during compilation to generate source code, validate rules, or create metadata. Beginners often add the library containing the processor to **implementation** and wonder why the generated class does not exist, or notice that main compiles while **compileTestJava** fails.

The primary reason is that Gradle distinguishes **libraries needed visibly to compile sources** from **tools running inside the Java compiler to process annotations**. The two default source sets **main** and **test** also have separate **processor paths**.

This lesson belongs to the **Dependency Declarations** group and focuses directly on two configurations provided by the Java plugin:

- **annotationProcessor**: declares annotation processors for compiling the **main** source set, typically the **compileJava** task.
- **testAnnotationProcessor**: declares annotation processors for compiling the **test** source set, typically the **compileTestJava** task.

After this lesson, you will be able to:

1. Explain JSR 269 annotation processing, javac processing rounds, and source generation using **Filer**.
2. Distinguish **annotationProcessor/testAnnotationProcessor**, **compileOnly/testCompileOnly**, **implementation/testImplementation**, and the runtime classpath.
3. Configure processors for **main** sources, **test** sources, or both, avoiding the misconception that compiling main means tests automatically inherit processors.
4. Build a Java 17 processor with service registration, wire it via a Gradle multi-project build, and run an example generating separate classes for main and test.
5. Use the Gradle Wrapper to inspect dependencies, processor paths, generated sources, and compiler error logs.
6. Understand performance, incremental compilation, IDE behavior, supply-chain security, and limitations with Kotlin/Android.

## 2. What Is an Annotation Processor?

### 2.1. Annotations Do Not Generate Code on Their Own

An annotation in Java is metadata attached to a class, method, field, constructor, or other element. For example:

~~~java
package demo.app;

import demo.annotations.GenerateMarker;

@GenerateMarker
public class ProductionExample {
}
~~~

If you only define the **@GenerateMarker** annotation without a processor, the Java compiler can still compile the class above, yet **will not automatically generate additional classes**. An annotation is neither a macro nor a built-in directive forcing javac to generate code.

An annotation processor is a class implementing **javax.annotation.processing.Processor**, commonly extending **AbstractProcessor**, invoked by javac during compilation to inspect annotated elements. A processor can:

- Generate new Java files using **Filer.createSourceFile(...)**.
- Generate auxiliary resources using **Filer.createResource(...)**.
- Report errors or warnings via **Messager** and **Diagnostic.Kind**.
- Inspect types, methods, annotations, and elements from the **javax.lang.model** API.
- Generate mappers, adapters, builders, registries, metadata, and more according to programmed rules.

Processors run at **compile time**, not while the Java main() program is executing. Their output can be Java source code compiled by javac in subsequent rounds or a resource file packaged into an artifact.

### 2.2. Diagram of a Compilation with Processing

~~~text
Main Java source, e.g. ProductionExample.java
                |
                v
          task :app:compileJava
                |
                +---- compileClasspath
                |       annotation APIs and referenced types
                |
                +---- annotationProcessorPath
                |       processor classes + processor dependencies
                |
                v
          javac runs annotation processing rounds
                |
                +---- discovers registered processors
                +---- calls process(...)
                +---- Filer generates ProductionExampleGenerated.java
                |
                v
          javac compiles original and generated sources
                |
                v
          build/classes/java/main
~~~

For test sources, the corresponding flow uses **:app:compileTestJava**, **testCompileClasspath**, **testAnnotationProcessor**, and test class outputs. **Do not confuse** the test source set with the **test** task: annotation processing happens when **compiling test sources**, whereas the **test** task uses the already compiled classes to execute unit tests.

### 2.3. Annotation Retention and When Processors See Data

An annotation meant solely for compile time is usually defined with:

~~~java
package demo.annotations;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateMarker {
}
~~~

**RetentionPolicy.SOURCE** means the annotation exists only in source code and does not need to be retained in class files or at runtime. Annotation processors still see it while javac processes the source.

Not every annotation processor generates source code. A processor might solely validate rules and emit compile errors; many processors keep their annotations in an artifact separate from the processor implementation artifact.

## 3. Gradle's Two Core Configurations

### 3.1. annotationProcessor for the main Source Set

When the **java**, **java-library**, or **application** plugin is applied, Gradle creates the corresponding source sets and configurations. For example:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    compileOnly 'org.projectlombok:lombok:1.18.36'
    annotationProcessor 'org.projectlombok:lombok:1.18.36'
}
~~~

This is a **configuration-pair example** for a common processor. Choose a version genuinely compatible with your JDK and project; do not treat a version in this article as the latest recommendation. For many processors like Lombok, the same artifact contains both the annotation API and the processor implementation, so it must be declared in **two separate roles**.

**annotationProcessor** is used by the Java plugin for the **annotation processor path** of the **main** compile task, instead of mixing the processor into application runtime. Consequently, the processor artifact does not become a runtime library of the program or get packaged into the application JAR.

### 3.2. testAnnotationProcessor for the test Source Set

To have a processor handle files under **src/test/java**, declare:

~~~groovy
dependencies {
    testCompileOnly 'org.projectlombok:lombok:1.18.36'
    testAnnotationProcessor 'org.projectlombok:lombok:1.18.36'
}
~~~

The same processor may be required for both main and test:

~~~groovy
dependencies {
    compileOnly 'org.projectlombok:lombok:1.18.36'
    annotationProcessor 'org.projectlombok:lombok:1.18.36'

    testCompileOnly 'org.projectlombok:lombok:1.18.36'
    testAnnotationProcessor 'org.projectlombok:lombok:1.18.36'
}
~~~

**Do not assume declaring annotationProcessor for main automatically configures testAnnotationProcessor.** Each source set has its own processor path. Test dependencies follow their own classpath inheritance rules, yet Gradle does not automatically turn all main processors into test processors.

### 3.3. Table Distinguishing Dependency Roles

| Configuration | Provided To? | When Used? |
| --- | --- | --- |
| **implementation** | Module source compilation and runtime per Java plugin | Libraries the application uses when running |
| **compileOnly** | Main compile classpath, not added to runtime | Compile-time-only annotation APIs, environment-provided APIs |
| **runtimeOnly** | Runtime classpath | Drivers or modules needed only at execution time |
| **annotationProcessor** | Main annotation processor path | Processors run during **compileJava** |
| **testImplementation** | Compile/runtime dependencies for the test source set | JUnit, AssertJ, or helpers used when running tests |
| **testCompileOnly** | Test compile classpath only | Annotation APIs used only in src/test/java |
| **testRuntimeOnly** | Test runtime | JUnit Platform Launcher or test runtime implementations |
| **testAnnotationProcessor** | Test annotation processor path | Processors run during **compileTestJava** |

**compileOnly** differs from **annotationProcessor**: the former lets source code see the **annotation type**; the latter lets javac execute the **processor implementation**. If one artifact holds both, declare the same coordinates in both configurations. If the annotation API and processor are published as separate artifacts, declare each artifact in its respective place.

Do not arbitrarily substitute **testImplementation** for **testAnnotationProcessor**; test sources might compile the annotation type, yet the processor will still not run.

### 3.4. Role of testImplementation

If a test suite uses JUnit 5, the dependency:

~~~groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}
~~~

is a **testing library**, not an annotation processor path. The **@Test** annotation is metadata discovered by JUnit when executing tests; it does not mean JUnit Jupiter belongs in **testAnnotationProcessor**.

Two independent concepts:

- **JUnit**: Java test execution framework, typically using testImplementation and a test runtime launcher.
- **JSR 269 annotation processor**: tool invoked by javac at compile time and placed on the annotation processor path.

In the runnable example in section 7, we **do not require downloading JUnit** so as to avoid mixing test runner concerns with annotation processing. Instead, we execute a class in the test source set using **JavaExec** to verify the generated class.

## 4. Processor Path Differs from Compile Classpath and Runtime Classpath

### 4.1. Three Classpaths with Distinct Purposes

~~~text
             src/main/java
                 |
          +------+--------+
          |               |
          v               v
     compileClasspath   annotationProcessorPath
       annotation API     processor implementation
       Java libraries     service registration
          |               |
          +------+--------+
                 v
             Java compiler
                 |
                 v
            main classes
                 |
                 v
           runtimeClasspath
           (does not automatically include processors)
~~~

**options.annotationProcessorPath** on the **JavaCompile** task is the file collection holding the processor path. With the Java plugin, a source set has an **annotationProcessorPath** that defaults to the corresponding annotation processor configuration.

Example to observe configuration on a task provided by the Java plugin:

~~~groovy
tasks.named('compileJava', JavaCompile) {
    doFirst {
        println 'Processor path files: ' +
                options.annotationProcessorPath.files.size()
    }
}
~~~

This is a **diagnostic observation snippet**, meant to be placed in a project that already applies the Java plugin; it is not a standalone example. Avoid printing full paths or dependency metadata to public CI logs when using private repositories. In practice, inspect compile logs, generated-source paths, and configuration reports rather than adding println statements to build tasks.

### 4.2. Why implementation Is Not the Place for a Processor

If a processor JAR is declared only in **implementation**:

~~~groovy
dependencies {
    implementation project(':processor')
}
~~~

that JAR may appear on the application's compile/runtime classpaths, yet **it does not cause Gradle to put it on the processor path**. You may encounter:

~~~text
cannot find symbol: class ProductionExampleGenerated
~~~

because the compiler never discovers or runs the processor. Moreover, accidentally placing the processor and its dependencies onto the runtime artifact is usually unnecessary, bloating the classpath and harming compile avoidance.

To run the processor for main, use:

~~~groovy
dependencies {
    annotationProcessor project(':processor')
}
~~~

To run it for test, use:

~~~groovy
dependencies {
    testAnnotationProcessor project(':processor')
}
~~~

The path **:processor** is a Gradle project path already included in settings. It is a project dependency pointing to the artifact containing the processor, **not a task named processor**.

### 4.3. Why compileOnly Alone Is Insufficient

If you only have:

~~~groovy
dependencies {
    compileOnly project(':annotations')
}
~~~

javac sees **@GenerateMarker**, yet has no processor implementation on the annotation processor path, so it does not generate **ProductionExampleGenerated**. Source code can reference the annotation validly, yet compiling code that references the generated class will fail.

With two separate artifacts:

~~~groovy
dependencies {
    compileOnly project(':annotations')
    annotationProcessor project(':processor')
}
~~~

these are the two required halves. If the processor references the annotation API via the class **GenerateMarker.class**, the annotations artifact must also be available when the processor executes, typically through the processor artifact's transitive runtime dependencies.

### 4.4. When Does the Annotation API Need to Be Present at Runtime?

**RetentionPolicy.SOURCE** does not require the annotation type at runtime, so **compileOnly** is usually appropriate. However, do not apply that rule blindly to every annotation:

- If a runtime library uses reflection to read annotations with **RetentionPolicy.RUNTIME**, the annotation type may be required on the runtime classpath.
- If generated code references a separate runtime API, that API must be declared in **implementation** or **runtimeOnly** as appropriate.
- If the annotation type appears in the public API signature of a library, evaluate API exposure and **java-library** instead of defaulting to compileOnly.

Determine whether **the processor is needed only to generate code**, **the annotation is needed only to compile**, or **the library is genuinely needed at runtime**. A single artifact containing multiple parts does not eliminate the need for this analysis.

## 5. JSR 269: How Processors Are Discovered and Invoked

### 5.1. Service Registration

Given a processor class:

~~~java
package demo.processor;

public final class GenerateMarkerProcessor
        extends javax.annotation.processing.AbstractProcessor {
    // Full implementation is presented in section 7.
}
~~~

This is an **illustrative structural snippet**, incomplete for compilation. For javac to discover the processor automatically via service loader, the JAR contains the file:

~~~text
META-INF/services/javax.annotation.processing.Processor
~~~

The file content is the **fully qualified class name** on a single line:

~~~text
demo.processor.GenerateMarkerProcessor
~~~

In a Gradle Java project, the corresponding source resources path is typically:

~~~text
processor/src/main/resources/META-INF/services/javax.annotation.processing.Processor
~~~

When building **:processor**'s artifact, resources are packaged into the JAR. Javac looks up processors via the service file on the processor path. If you forget this file, the processor class still exists yet may not be discovered automatically.

You can register processors through other discovery mechanisms or specify a processor explicitly with **-processor**, but this example uses the service loader to illustrate how processor libraries are packaged.

### 5.2. What Does Each Processing Round Do?

The Java compiler can invoke processors across multiple **rounds**:

1. Parses sources and discovers supported annotations.
2. Calls the processor's **process(annotations, roundEnv)**.
3. The processor uses **Filer.createSourceFile** to create new sources.
4. Javac runs another round to process newly generated sources and any new annotations.
5. When no more sources are generated and processing finishes, the final round has **roundEnv.processingOver() = true**.

**Do not rewrite the same generated file on every round**, because Filer may throw **FilerException: Attempt to recreate a file for type ...**. Processors should derive a unique generated class name per element and generate it only when encountering the element to process.

### 5.3. @SupportedAnnotationTypes and @SupportedSourceVersion

A processor can declare:

~~~java
@SupportedAnnotationTypes("demo.annotations.GenerateMarker")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
~~~

- **SupportedAnnotationTypes** specifies which annotation types the processor handles.
- **SupportedSourceVersion** indicates up to which language model version the processor supports.
- **SourceVersion.RELEASE_17** fits when compiling the example with a Java 17 toolchain.

**@SupportedSourceVersion does not select the JDK for Gradle.** The toolchain in build.gradle determines which Java compiler compiles the sources. When raising the source level, verify processor/Gradle/JDK compatibility.

## 6. Configuring Separate Main and Test in build.gradle

With the **java** or **application** plugin, a standard pattern is:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    // Annotation API available only when compiling main.
    compileOnly project(':annotations')

    // Processor run by javac during compileJava.
    annotationProcessor project(':processor')

    // Annotation API when compiling tests.
    testCompileOnly project(':annotations')

    // Processor run by javac during compileTestJava.
    testAnnotationProcessor project(':processor')
}
~~~

This snippet requires projects **:annotations** and **:processor** to be declared in **settings.gradle**. It will not run if copied into a project lacking those modules.

### 6.1. Mapping by Source Set

| Java Source Set | Sources | Common Compile Task | Processor Dependency |
| --- | --- | --- | --- |
| **main** | **src/main/java** | **compileJava** | **annotationProcessor** |
| **test** | **src/test/java** | **compileTestJava** | **testAnnotationProcessor** |
| Custom **integrationTest** | e.g., **src/integrationTest/java** | Corresponding compile task created by plugin/source set | Processor configuration matching the source set, typically **integrationTestAnnotationProcessor** |
| Other source set | Configured directory | Corresponding JavaCompile task | Separate annotation processor path if provided by plugin |

Do not assume every JVM/Android plugin uses the exact Java plugin configuration names:

- Kotlin JVM typically uses **kapt** or **KSP** if supported by the processor/generator and the corresponding plugin is applied.
- Android Gradle Plugin has variant-specific tasks/configurations and distinct rules, especially for mixed Kotlin/Java modules.
- Java Module System involves module paths and processor paths/module paths that require consulting dedicated documentation.

This article applies directly to the **Gradle Java plugin and javac**.

### 6.2. When Does Test Not Need testAnnotationProcessor?

If **src/test/java** contains no annotations to process and test sources only use generated classes produced in **main**, you may **not need** to configure testAnnotationProcessor. Generated classes from main are already compiled into main's output and are normally on the test compile and runtime classpaths.

Conversely, if **test sources themselves use annotations that must generate test-specific classes**, you must configure the processor on **testAnnotationProcessor**. In the upcoming example, **ProductionExampleGenerated** is generated when compiling main, while **TestExampleGenerated** is generated when compiling test.

## 7. Runnable Java 17 Example: Writing Your Own Annotation Processor for Main and Test

This is a self-contained example requiring no external downloads of JUnit, Lombok, or MapStruct. We build:

1. **:annotations** containing the **@GenerateMarker** annotation.
2. **:processor** containing the JSR 269 processor and service file for automatic discovery by javac.
3. **:app** containing main and test Java sources, each with its own annotated class.

The processor generates a new class suffixed with **Generated** for each class annotated with **@GenerateMarker**. For instance, **ProductionExample** produces **ProductionExampleGenerated**; **TestExample** produces **TestExampleGenerated**.

### 7.1. Full Structure

~~~text
annotation-processing-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── annotations/
│   ├── build.gradle
│   └── src/main/java/demo/annotations/GenerateMarker.java
├── processor/
│   ├── build.gradle
│   ├── src/main/java/demo/processor/GenerateMarkerProcessor.java
│   └── src/main/resources/META-INF/services/
│       └── javax.annotation.processing.Processor
└── app/
    ├── build.gradle
    ├── src/main/java/demo/app/ProductionExample.java
    ├── src/main/java/demo/app/Main.java
    ├── src/test/java/demo/app/TestExample.java
    └── src/test/java/demo/app/TestGeneratedCheck.java
~~~

If a fresh repo lacks a Wrapper, use a trusted Gradle CLI to run **gradle wrapper** once at the root, then use **./gradlew** on Linux/macOS or **.\gradlew.bat** on Windows. You need a Gradle version compatible with the local JDK, and a Java 17 toolchain available or toolchain provisioning configured.

### 7.2. settings.gradle

~~~groovy
rootProject.name = 'annotation-processing-lab'
include ':annotations', ':processor', ':app'
~~~

All projects belong to a single build. No external dependencies need to be downloaded in this example, as it uses only Gradle Java plugins and the Java standard library.

### 7.3. Root build.gradle

~~~groovy
plugins {
    id 'base'
}
~~~

The root is just a coordinating project and does not need to apply the Java plugin to every subproject.

### 7.4. annotations/build.gradle

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

**annotations/src/main/java/demo/annotations/GenerateMarker.java:**

~~~java
package demo.annotations;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateMarker {
}
~~~

The annotation uses source retention and targets types. The **:annotations** module compiles into a JAR so app code can compile the annotation and the processor can recognize the annotation class.

### 7.5. processor/build.gradle

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation project(':annotations')
}
~~~

**:processor** depends on **:annotations** because the processor's Java source references **GenerateMarker.class**. This **implementation** dependency serves **compiling and running the processor itself**; it does not mean app should use **implementation project(':processor')**.

When app uses **annotationProcessor project(':processor')**, Gradle resolves the processor artifact together with the runtime dependencies the processor needs to execute, including **:annotations** per the project dependency metadata.

### 7.6. processor/src/main/java/demo/processor/GenerateMarkerProcessor.java

~~~java
package demo.processor;

import demo.annotations.GenerateMarker;
import java.io.IOException;
import java.io.Writer;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.JavaFileObject;

@SupportedAnnotationTypes("demo.annotations.GenerateMarker")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class GenerateMarkerProcessor extends AbstractProcessor {

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        for (Element element :
                roundEnv.getElementsAnnotatedWith(GenerateMarker.class)) {

            if (element.getKind() != ElementKind.CLASS) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "@GenerateMarker supports classes only",
                        element);
                continue;
            }

            TypeElement type = (TypeElement) element;
            String original = type.getSimpleName().toString();
            String generated = original + "Generated";
            String packageName = processingEnv.getElementUtils()
                    .getPackageOf(type)
                    .getQualifiedName()
                    .toString();

            String fullName = packageName.isEmpty()
                    ? generated
                    : packageName + "." + generated;

            try {
                JavaFileObject file = processingEnv.getFiler()
                        .createSourceFile(fullName, type);

                try (Writer writer = file.openWriter()) {
                    if (!packageName.isEmpty()) {
                        writer.write("package " + packageName + ";\n");
                    }
                    writer.write("public final class " + generated + " {\n");
                    writer.write("  private " + generated + "() { }\n");
                    writer.write(
                            "  public static String message() { " +
                            "return \"generated:" + original + "\"; }\n");
                    writer.write("}\n");
                }
            } catch (IOException ex) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "Unable to generate " + fullName + ": " + ex.getMessage(),
                        element);
            }
        }

        return true;
    }
}
~~~

Key implementation details:

- **AbstractProcessor** supplies standard Processor boilerplate; the class declares supported annotations and source version.
- **roundEnv.getElementsAnnotatedWith(GenerateMarker.class)** finds classes annotated in the current round.
- **ElementKind.CLASS** prevents code generation if the annotation is attached to an element kind unhandled by the demo logic.
- **createSourceFile(fullName, type)** creates new Java source while declaring the **originating element**, helping Gradle and build tools track output provenance.
- **Writer** is closed via try-with-resources so generated files are never left partially written.
- The generated class name is derived from the original class, e.g., **ProductionExampleGenerated**.
- The generated class has **message()** returning a deterministic string containing no timestamps, machine paths, or network side effects.
- If Filer cannot write the file, **Messager** reports a clear compile error instead of silently ignoring it.
- **return true** informs javac that this processor claims the annotations it supports for this round.

The processor only generates classes for annotated classes in the sources being compiled. It does not generate files for every class in the project and does not execute when main() runs.

### 7.7. Service File So javac Discovers the Processor

Create the exact file:

~~~text
processor/src/main/resources/META-INF/services/javax.annotation.processing.Processor
~~~

With a single-line content ending in a newline:

~~~text
demo.processor.GenerateMarkerProcessor
~~~

The filename **javax.annotation.processing.Processor** uses the **JSR 269** namespace, not **jakarta.annotation.processing.Processor**. When building **:processor:jar**, the service file must reside inside the JAR at **META-INF/services/**; if missing, javac will not automatically discover the processor even though the Java class compiled.

### 7.8. app/build.gradle

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    // Annotation API for main sources:
    compileOnly project(':annotations')

    // Processor executed during compileJava:
    annotationProcessor project(':processor')

    // Annotation API for test sources:
    testCompileOnly project(':annotations')

    // Processor executed during compileTestJava:
    testAnnotationProcessor project(':processor')
}

application {
    mainClass = 'demo.app.Main'
}

tasks.register('runGeneratedTest', JavaExec) {
    group = 'verification'
    description = 'Runs test-source class after annotation processing'
    dependsOn tasks.named('testClasses')
    classpath = sourceSets.test.runtimeClasspath
    mainClass.set('demo.app.TestGeneratedCheck')
}
~~~

The **application** plugin provides the Java plugin and the **run** task. **runGeneratedTest** is a custom JavaExec task using **testClasses** output and the test runtime classpath to execute a class with main placed in **src/test/java**.

It is **not** a JUnit **Test** task; the demo does not require installing JUnit. We deliberately separate "the test source set compiled with its own processor" from "a testing framework runner". Do not run **:app:test** in this demo to verify annotation processing, since **:app:test** is meant for test frameworks and does not automatically execute a class with main().

### 7.9. app/src/main/java/demo/app/ProductionExample.java

~~~java
package demo.app;

import demo.annotations.GenerateMarker;

@GenerateMarker
public class ProductionExample {
}
~~~

When main compiles, the processor generates **demo.app.ProductionExampleGenerated**.

### 7.10. app/src/main/java/demo/app/Main.java

~~~java
package demo.app;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(
                "main=" + ProductionExampleGenerated.message());
    }
}
~~~

**ProductionExampleGenerated** does not exist in the Git source tree. It is generated and compiled by javac during **:app:compileJava**. That is the core purpose of annotation processing.

### 7.11. app/src/test/java/demo/app/TestExample.java

~~~java
package demo.app;

import demo.annotations.GenerateMarker;

@GenerateMarker
public class TestExample {
}
~~~

This class belongs to the **test source set**, not main. The processor on **testAnnotationProcessor** will generate **demo.app.TestExampleGenerated** when **compileTestJava** runs.

### 7.12. app/src/test/java/demo/app/TestGeneratedCheck.java

~~~java
package demo.app;

public final class TestGeneratedCheck {
    private TestGeneratedCheck() {
    }

    public static void main(String[] args) {
        System.out.println(
                "test=" + TestExampleGenerated.message());
    }
}
~~~

The **runGeneratedTest** task executes this class after **testClasses** has been built. If **testAnnotationProcessor** is removed, **TestExampleGenerated** is not generated and javac reports a missing symbol error.

### 7.13. Running the Demo with Gradle Wrapper

**Linux/macOS:**

~~~bash
./gradlew --version
./gradlew :app:compileJava
./gradlew :app:run
./gradlew :app:compileTestJava
./gradlew :app:runGeneratedTest
~~~

**Windows PowerShell:**

~~~powershell
.\gradlew.bat --version
.\gradlew.bat :app:compileJava
.\gradlew.bat :app:run
.\gradlew.bat :app:compileTestJava
.\gradlew.bat :app:runGeneratedTest
~~~

**Exact stdout printed by Main when calling :app:run:**

~~~text
main=generated:ProductionExample
~~~

**Exact stdout printed by TestGeneratedCheck when calling :app:runGeneratedTest:**

~~~text
test=generated:TestExample
~~~

These lines are the Java code's stdout, not the entire Gradle log. Gradle may also print lines about tasks, daemons, cache, warnings, or **BUILD SUCCESSFUL**.

### 7.14. Where to Find Generated Sources

With the Java plugin's current default layout, you can find the files at paths like:

~~~text
app/build/generated/sources/annotationProcessor/java/main/demo/app/
    ProductionExampleGenerated.java

app/build/generated/sources/annotationProcessor/java/test/demo/app/
    TestExampleGenerated.java
~~~

Paths may differ if **buildDirectory** or the compiler's generated-source output location is customized. Do not manually edit generated sources or commit them like primary source code; modify the annotated source or processor and let Gradle regenerate them.

Compiled class files normally reside in:

~~~text
app/build/classes/java/main/demo/app/ProductionExampleGenerated.class
app/build/classes/java/test/demo/app/TestExampleGenerated.class
~~~

You can use **javap -classpath app/build/classes/java/main demo.app.ProductionExampleGenerated** to inspect the compiled class API. If a Gradle task is **UP-TO-DATE**, the processor may not re-run unnecessarily, while the generated sources/classes remain from the previous valid build.

### 7.15. Verifying with javac Independent of Gradle Tasks

You can verify the compiler API itself with JDK 17. Below are commands for Linux/macOS at the repo root; they pass the processor class directly via **-processor**, so there is no need to copy the service file onto the classpath manually.

~~~bash
mkdir -p out/annotations out/processor out/main out/test gen/main gen/test

javac --release 17 -d out/annotations \
  annotations/src/main/java/demo/annotations/GenerateMarker.java

javac --release 17 -cp out/annotations -d out/processor \
  processor/src/main/java/demo/processor/GenerateMarkerProcessor.java

javac --release 17 \
  -cp out/annotations \
  -processorpath out/processor:out/annotations \
  -processor demo.processor.GenerateMarkerProcessor \
  -s gen/main -d out/main \
  app/src/main/java/demo/app/ProductionExample.java \
  app/src/main/java/demo/app/Main.java

javac --release 17 \
  -cp out/annotations:out/main \
  -processorpath out/processor:out/annotations \
  -processor demo.processor.GenerateMarkerProcessor \
  -s gen/test -d out/test \
  app/src/test/java/demo/app/TestExample.java \
  app/src/test/java/demo/app/TestGeneratedCheck.java

java -cp out/main demo.app.Main
java -cp out/test:out/main demo.app.TestGeneratedCheck
~~~

**Output of the last two java commands:**

~~~text
main=generated:ProductionExample
test=generated:TestExample
~~~

On Windows PowerShell, the classpath/processorpath separator is a **semicolon** instead of the colon used on Linux/macOS; multi-line commands also use PowerShell line-continuation syntax instead of **\**. The Gradle Wrapper commands in section 7.13 already have runnable PowerShell variants, so Windows learners should prefer those commands.

The manual javac commands confirm the JSR 269 processor and Java sources are valid; the Gradle commands confirm proper wiring of **annotationProcessor** and **testAnnotationProcessor**.

## 8. The Two Most Common Failure Scenarios

### 8.1. Main Compiles, Test Compilation Fails

Suppose app has:

~~~groovy
dependencies {
    compileOnly project(':annotations')
    annotationProcessor project(':processor')
    testCompileOnly project(':annotations')
}
~~~

Omitting **testAnnotationProcessor project(':processor')** means test javac is not given the required processor path in the demo model. During compileTestJava, **TestExampleGenerated** never appears; **TestGeneratedCheck.java** fails with **cannot find symbol**.

Do not try to fix this with **testImplementation project(':processor')**: that places the JAR onto the regular test classpath rather than declaring the processor path. The proper fix is restoring **testAnnotationProcessor**.

### 8.2. Annotation Type Exists, Yet No Main Generated Class

Suppose app has only:

~~~groovy
dependencies {
    compileOnly project(':annotations')
}
~~~

**ProductionExample.java** compiles cleanly with respect to annotation syntax; however, Main.java references **ProductionExampleGenerated**, so compilation fails because the file was never generated. Add:

~~~groovy
annotationProcessor project(':processor')
~~~

to app's **dependencies**.

If the processor is declared yet still generates no class, check the **service registration file**, JDK version, supported annotation types, and errors inside the processor.

## 9. How Gradle Connects the Processor Path to Compile Tasks

### 9.1. JavaCompile and Source Sets

The Java plugin creates **compileJava** and **compileTestJava**, each with input sources, classpath, compiler options, and an output directory. Processors are configured from the source set:

~~~text
sourceSets.main
    src/main/java
    compileClasspath
    annotationProcessorPath = annotationProcessor
            |
            v
        compileJava

sourceSets.test
    src/test/java
    compileClasspath
    annotationProcessorPath = testAnnotationProcessor
            |
            v
        compileTestJava
~~~

**annotationProcessor** is a configuration name for **declaring dependencies**, not a task name you can run directly like **./gradlew annotationProcessor**.

**compileTestJava** uses main outputs when needed, yet main's annotationProcessor does not automatically become testAnnotationProcessor. If test sources contain no separate annotations requiring processing, omitting testAnnotationProcessor can be completely appropriate.

### 9.2. Inspecting Dependency Reports

The commands:

~~~bash
./gradlew :app:dependencies --configuration annotationProcessor
./gradlew :app:dependencies --configuration testAnnotationProcessor
./gradlew :app:compileJava --info
./gradlew :app:compileTestJava --info
~~~

help verify declarations and the compilation process. Some Gradle versions mark declarable-only configurations as **not directly resolvable**, so the dependencies report may display declared info without traversing a full resolved graph. When you need the actual processor classpath, inspect the **JavaCompile.options.annotationProcessorPath** input or appropriate compiler logs.

Do not conclude merely from the presence of output classes on disk that the processor ran during the current invocation: the task may have been **UP-TO-DATE** or **FROM-CACHE**.

### 9.3. javac Flags for Investigation

Inside a JavaCompile task, you can temporarily add:

~~~groovy
tasks.named('compileJava', JavaCompile) {
    options.compilerArgs.addAll([
        '-XprintRounds',
        '-XprintProcessorInfo'
    ])
}
~~~

This instructs javac to print round and processor details. It is a **diagnostic mode**, not a configuration to keep permanently. Modifying compilerArgs changes the compile task's fingerprint and forces recompilation; remove these flags once done investigating to avoid oversized logs.

**-proc:none** disables annotation processing. **-proc:only** runs annotation processing without performing regular compilation. Do not accidentally leave either flag enabled when you want javac to both generate and compile full application code.

## 10. Incremental Annotation Processing and Performance

### 10.1. Why Separate Processors from the Compile Classpath?

An annotation processor is **Java code executed inside the compiler**. A change in a processor's implementation can alter generated sources even when a library's ABI remains unchanged. Consequently, Gradle must track the processor path as an appropriate input, unlike certain compile-avoidance optimizations for ordinary dependencies.

When processors sit mixed into the compile classpath, Gradle struggles to isolate impact scope and may need to re-analyze more dependencies, degrading performance. Declaring **annotationProcessor** separately improves clarity as well as compile avoidance and caching accuracy.

### 10.2. Incremental Processors: Isolating and Aggregating

Gradle supports annotation processors participating in incremental annotation processing when the processor follows the contract and declares the appropriate metadata.

Two conceptual categories:

- **Isolating**: a generated file originates from a single specific input element. When only that element changes, the processor can limit how much work is redone.
- **Aggregating**: a generated file depends on a collection of multiple elements, such as a registry summarizing all annotated classes. Changing one element can require regenerating the aggregated output.

The demo **GenerateMarkerProcessor** creates one generated class per annotated class and passes the **originating element** to **createSourceFile(fullName, type)**; this is an important step toward enabling an isolating processor to work properly. However, **the demo does not declare Gradle incremental metadata**, so do not claim it is recognized by Gradle as an incremental processor.

For real processors, consult Gradle's documentation on the **META-INF/gradle/incremental.annotation.processors** metadata file, declare isolating or aggregating accurately according to processor behavior, and test adding, modifying, and deleting annotated sources. **Do not label a multi-source aggregating processor as isolating** merely for better benchmark numbers.

### 10.3. Generated Sources Should Be Deterministic

For reproducible builds:

- Avoid embedding timestamps, machine paths, or random IDs in generated sources unless genuinely required.
- When aggregating multiple elements, sort them in a stable order.
- Use **Filer** instead of writing files directly into **src/main/java** or **src/test/java**.
- Avoid accessing the Internet from a processor during normal compilation whenever possible.
- Document compiler options that alter output; use APIs that declare corresponding inputs.
- Do not let generated sources depend on mutable state outside compilation inputs.

A processor writing files into committed source directories easily causes stale code, merge conflicts, and messy cleanup. In the demo, Gradle manages generated outputs inside the build directory.

### 10.4. Annotation Processing and the Build Cache

Gradle can mark a JavaCompile task up-to-date or serve outputs from the build cache when inputs are properly modeled and the task is cacheable. Processor version, processor classpath, compiler arguments, input sources, and related factors all affect the fingerprint.

Do not rely on **--rerun-tasks** to fix code generation bugs; it only forces tasks to re-execute. If the processor path is missing or the service file is wrong, re-running will not conjure the processor. When debugging, **clean compileJava** can help, though the root configuration must still be fixed first.

## 11. Lombok and MapStruct: Common Configurations

### 11.1. Lombok: Annotation and Processor in the Same Artifact

A familiar Groovy DSL configuration:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    compileOnly 'org.projectlombok:lombok:1.18.36'
    annotationProcessor 'org.projectlombok:lombok:1.18.36'

    testCompileOnly 'org.projectlombok:lombok:1.18.36'
    testAnnotationProcessor 'org.projectlombok:lombok:1.18.36'
}
~~~

This is an **example for recognizing scopes**, and does not imply the shown version is the latest or compatible with every JDK. Lombok uses specialized compiler integration techniques beyond a simple JSR 269 processor; on newer JDKs, verify Lombok compatibility before upgrading Gradle or the JDK.

If Lombok is used in main but not in test, declaring both test configurations is not strictly necessary. Conversely, if test sources use Lombok's **@Getter** or **@Builder**, make sure the processor runs during compileTestJava.

### 11.2. MapStruct: Annotations/API and Processor in Separate Artifacts

Typical configuration:

~~~groovy
dependencies {
    implementation 'org.mapstruct:mapstruct:1.6.3'
    annotationProcessor 'org.mapstruct:mapstruct-processor:1.6.3'
}
~~~

**org.mapstruct:mapstruct** supplies the API/annotations referenced by source code; **mapstruct-processor** supplies the code generator. Choosing **implementation** vs. **compileOnly** for the API depends on whether the annotations/API are needed in runtime or the public ABI, as well as project requirements. Do not move the processor into implementation just so "the IDE sees the JAR".

If test sources declare **@Mapper** and need a separate test implementation, add:

~~~groovy
dependencies {
    testImplementation 'org.mapstruct:mapstruct:1.6.3'
    testAnnotationProcessor 'org.mapstruct:mapstruct-processor:1.6.3'
}
~~~

This illustrates scope separation and does not replace official MapStruct documentation or specific JDK/version requirements. For libraries with transitive processors or companion plugins, consult the library's guide before configuring.

### 11.3. JUnit Does Not Require annotationProcessor

JUnit **@Test** is not used in the Gradle Java annotation-processing sense to generate classes. To run JUnit tests, you need the testing framework and appropriate **Test** task configuration, such as JUnit Platform. Do not put JUnit Jupiter into **testAnnotationProcessor** if the goal is solely running unit tests.

## 12. Common Errors and How to Resolve Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| **cannot find symbol: FooGenerated** in compileJava | Missing annotationProcessor, service file, wrong annotation type, or processor error | Check processor path, JAR META-INF/services, compiler logs |
| **cannot find symbol: TestFooGenerated** only in compileTestJava | Missing testAnnotationProcessor for test sources | Declare the processor in testAnnotationProcessor |
| **package demo.annotations does not exist** | Missing compileOnly/testCompileOnly or unexposed API | Add the annotation API to the right source set |
| Processor JAR contains class yet generates no files | Wrong service registration or processor does not match annotation | Verify class name in META-INF/services and @SupportedAnnotationTypes |
| **Bad service configuration file** | Service file points to wrong class, class fails to load, or packaging error | Check file contents and processor's runtime dependencies |
| **NoClassDefFoundError** inside processor | Processor runtime path missing processor's own dependency | Add runtime dependency in the processor module or fix metadata |
| **FilerException: Attempt to recreate a file** | Generating the same FQCN multiple times or conflicting processors | Generate unique names and respect processing rounds |
| Annotation present yet ignored by processor | Wrong target/retention/type or supported type mismatch | Check package FQCN, annotation source, and process logic |
| Main generated code exists, test generated code missing | Tests use a separate processor path | Check testAnnotationProcessor and compileTestJava |
| Generated files exist yet IDE shows red squiggles | IDE has not synced generated sources or annotation processing | Reimport Gradle project, delegate builds, or enable processor support |
| IDE passes while CI compilation fails | IDE has separate processor config, CI lacks Gradle declaration | Standardize via Gradle Wrapper; avoid IDE-only config |
| Processor fails after upgrading JDK | Processor/Lombok/MapStruct incompatible with compiler version | Check compatibility matrix, upgrade processor, or use matching toolchain |
| Build becomes very slow with processor enabled | Non-incremental processor, scanning all elements, heavy IO | Check incremental metadata, round count, profiling |
| **-proc:none** stops code generation | Annotation processing is disabled | Remove the flag when the compiler needs to run processors |
| Processor declared in implementation leaks into runtime | Declared on the wrong classpath | Move processor to annotationProcessor/testAnnotationProcessor |
| Build still uses stale generated files | Stale files, up-to-date task, or cached outputs | Check inputs/paths; clean can aid diagnosis, not replace fixing config |
| Gradle cannot find processor artifact | Wrong repository/version/credentials | Check dependencyResolutionManagement, repositories, and network |
| **ClassNotFoundException** when running app | Generated class not compiled/packaged, or missing runtime API | Check compile outputs, JAR/classpath, runtime dependencies |

### 12.1. Systematic Troubleshooting Chain

~~~text
Annotation processing produces no output?
           |
           v
1. Compiling the main or test source set?
           |
           v
2. Does source have a valid annotation type on compileClasspath?
           |
           v
3. Is the processor artifact in annotationProcessor
   or testAnnotationProcessor?
           |
           v
4. Does the processor JAR have META-INF/services with the right class name?
           |
           v
5. Does @SupportedAnnotationTypes match the annotation FQCN?
           |
           v
6. Is the processor invoked by javac, any exceptions or Messager errors?
           |
           v
7. Where does Filer emit generated sources?
           |
           v
8. Are generated sources compiled into classes?
           |
           v
9. Does the test/runtime classpath contain needed outputs and APIs?
~~~

Diagnostic commands:

~~~bash
./gradlew --version
./gradlew :processor:jar
./gradlew :app:compileJava --info
./gradlew :app:compileTestJava --info
./gradlew :app:dependencies --configuration annotationProcessor
./gradlew :app:dependencies --configuration testAnnotationProcessor
~~~

All project names here belong to the lab. In another repository, adjust according to **./gradlew projects** and the actual Gradle configurations.

## 13. Security When Using Annotation Processors

An annotation processor is Java code **executed during the build**, often downloaded as a dependency. It can access files, environment variables, and the network within the compiler process's permissions. Therefore, a processor from an untrusted source poses a supply-chain risk even if the application never loads the processor at runtime.

Safe practices:

1. Use processor artifacts only from approved repositories; enforce policies in **dependencyResolutionManagement** where appropriate.
2. Pin versions or use controlled version catalogs/locking; review processor upgrades as carefully as build plugin upgrades.
3. Enable **dependency verification** and check checksums/signatures per policy.
4. Avoid exposing unnecessary secrets in the compiler environment.
5. Never allow processors to write arbitrarily into the source tree or download uncontrolled external code.
6. Inspect generated sources when introducing a new processor or upgrading major versions.
7. Distinguish the risk profile of a **compileOnly annotation API** from **executable annotationProcessor code**: processors carry greater risk because they execute during the build.

Never disable TLS or bypass verification just to download a processor artifact. If a Maven repository or proxy fails, fix the repository source and credentials properly.

## 14. Custom Source Sets, Kotlin, and Android

### 14.1. Source Sets Beyond main and test

A Java project may define a custom **integrationTest** source set. The Java plugin provides configurations associated with that source set, where the annotation processor path is typically fed from **integrationTestAnnotationProcessor**.

Illustrative diagram:

~~~text
src/integrationTest/java
    |
    +-- integrationTestCompileClasspath
    +-- integrationTestAnnotationProcessor
    |
    v
compileIntegrationTestJava
~~~

This is a **conceptual diagram**, not a standalone build.gradle with built-in tasks in every repo. You must declare the source set, configurations, and test task as supported by your project's plugins. Do not add dependencies to main annotationProcessor assuming integrationTest can compile annotations automatically.

### 14.2. Kotlin Uses Different Mechanisms

Java sources compiled by javac use **annotationProcessor**. In Kotlin JVM:

- **KAPT** allows running many Java annotation processors against Kotlin code via the KAPT plugin.
- **KSP** is a dedicated API for Kotlin symbol processing; it uses KSP processors, and not all Java JSR 269 processors run under KSP.
- If a module mixes Java and Kotlin, verify how the corresponding JVM/Kotlin/Android plugins handle generated sources and classpaths.

Do not use the Java plugin's **annotationProcessor** as a blanket substitute for **kapt** or **ksp** when annotations reside in **.kt** files.

### 14.3. Android Has Variant-Specific Processor Configurations

The Android Gradle Plugin manages debug/release/flavor and test variants separately. In Android apps, **annotationProcessor** may exist for Java sources, yet test configurations and tasks can differ from the pure Java plugin. Do not copy the pure Java plugin's **testAnnotationProcessor** demo mechanically onto Android unit tests or instrumentation tests.

## 15. Questions and Hands-On Exercises

### Exercise A: Processor Runs Only for Main

In the lab, temporarily remove **testAnnotationProcessor project(':processor')** from app and run **:app:compileTestJava**. Why does **compileJava** still work while **TestGeneratedCheck** fails to compile? Restore the declaration after reading the error.

### Exercise B: Annotation API Only in compileOnly

Temporarily remove **compileOnly project(':annotations')** while keeping annotationProcessor. Compile main and explain why javac no longer sees **demo.annotations.GenerateMarker** in source. Restore compileOnly after testing.

### Exercise C: Service Registration

Change the contents of **META-INF/services/javax.annotation.processing.Processor** to a nonexistent class name, rebuild the processor JAR, and run **compileJava**. Identify the processor discovery failure, then restore the valid FQCN.

### Exercise D: Generated Sources Need the Right Classpath

Run **:app:compileJava**, locate **ProductionExampleGenerated.java** and **.class**, then run **:app:run**. Explain how Gradle ensures generated classes are packaged with main outputs without committing generated files.

### Exercise E: Processing Rounds

Try adding another annotated class under **src/test/java**. The processor will generate a separate **<Name>Generated** class in test generated sources. Observe the compileTestJava task; do not conclude that main's processor processed the test class.

### Exercise F: Designing Dependencies for Lombok/MapStruct

One module uses Lombok in both main and test; write the four lines for **compileOnly**, **annotationProcessor**, **testCompileOnly**, and **testAnnotationProcessor**. Another module uses MapStruct annotations/API and processor in main; distinguish the annotations/API artifact from the processor artifact. Explain why processors should not reside on runtimeClasspath by default.

### Self-Check Questions

1. Does an annotation automatically generate code if you only import the annotation type?
2. Which two compile tasks do **annotationProcessor** and **testAnnotationProcessor** serve?
3. How does **compileOnly** differ from **annotationProcessor**?
4. Why is **testImplementation JUnit** not **testAnnotationProcessor**?
5. What is the purpose of **META-INF/services/javax.annotation.processing.Processor**?
6. When an annotation processor creates Java source files, which API should it use and when?
7. Does a test source that only uses a generated class created in main always need testAnnotationProcessor?
8. Why does **-proc:none** make generated classes disappear?
9. Does merely adding a processor JAR to **implementation** ensure javac runs the processor?
10. Can Gradle mark a compile task **UP-TO-DATE** while generated sources still exist?
11. When using Kotlin/KSP, can every configuration be replaced with the Java plugin's annotationProcessor?
12. Why is an annotation processor dependency a build security concern?

**Suggested answers:** (1) no; (2) compileJava and compileTestJava; (3) annotation type on compile classpath vs. processor executable on processor path; (4) JUnit is a test/runtime framework; (5) service loader discovery; (6) Filer during JSR 269 processing rounds; (7) no; (8) disables annotation processing; (9) no; (10) yes; (11) no; (12) processors execute code at compile time with access to the compiler's resources.

## 16. Checklist for Real Projects

- [ ] Confirm the module has the Java plugin/source set needing annotation processing.
- [ ] Confirm the annotation API is in **compileOnly/implementation** or **testCompileOnly/testImplementation** matching runtime needs.
- [ ] Place the processor in **annotationProcessor** for main and **testAnnotationProcessor** for test when needed.
- [ ] Ensure the processor JAR contains service registration or uses a supported explicit processor specification.
- [ ] Verify the annotation package matches **@SupportedAnnotationTypes**.
- [ ] Keep generated sources out of committed source directories unless strongly justified.
- [ ] Confirm generated classes compile into the right source set output with a compatible Java toolchain.
- [ ] Ensure no **-proc:none** flag or processor-path override accidentally disables processing.
- [ ] Ensure processors emit clear errors when unable to write files or given malformed annotations.
- [ ] Confirm runtime classpath does not include processors due to misplaced declarations.
- [ ] Configure test sources needing processing independently, without relying on main's processor path.
- [ ] Keep IDE sync aligned with Gradle and run reproducible builds via the CI Wrapper.
- [ ] Pin/control processor versions, pull from approved repositories, and apply verification.
- [ ] Evaluate incremental annotation processing, caching, and deterministic generation for large builds.
- [ ] Follow plugin-specific docs per source set/variant if using Kotlin or Android.

## 17. Official Documentation

- [Gradle — The Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html)
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html)
- [Gradle — Building Java & JVM Projects](https://docs.gradle.org/current/userguide/tutorial_java_projects.html)
- [Gradle — Creating Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html)
- [Gradle — CompileOptions (annotationProcessorPath)](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.CompileOptions.html)
- [Gradle — Caching Java Projects](https://docs.gradle.org/current/userguide/caching_java_projects.html)
- [Gradle — Improve Build Performance](https://docs.gradle.org/current/userguide/performance.html)
- [Java SE 17 — Annotation Processing API (JSR 269)](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/annotation/processing/package-summary.html)
- [Java SE 17 — Filer](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/annotation/processing/Filer.html)

**Conclusion:** **annotationProcessor** and **testAnnotationProcessor** do not represent libraries "needed at runtime", but rather two **dedicated paths for javac to execute annotation processors when compiling main and test sources**. Annotation APIs go onto the compile classpath; processor implementations go onto the processor path; generated classes are then compiled by the compiler. Understanding these three layers and checking service registration and processing rounds lets you fix code-generation bugs properly, keep processors out of runtime, and maintain verifiable, maintainable, scalable Gradle builds.
