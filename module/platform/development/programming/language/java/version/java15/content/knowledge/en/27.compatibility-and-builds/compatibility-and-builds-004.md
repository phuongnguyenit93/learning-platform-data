# Compiler Plugins, Annotation Processors, and Instrumentation Libraries in Java

This lesson belongs to the **Compatibility and Builds** topic. Its goal is to distinguish three interception points in a Java program: when a build tool invokes the compiler, when `javac` analyzes source code, and when the JVM loads/executes bytecode. The mechanisms below continue to be used on modern JDKs; standalone examples target Java 17 and above for ease of running and maintenance. For systems that must maintain Java 15 compatibility, see the `--release` and runtime testing notes at the end of the lesson.

## 1. Choosing the right mechanism by interception point

| Component | Where/when does it run? | Primary API/configuration | Typical output |
| --- | --- | --- | --- |
| **Build/compiler plugin** (Maven Compiler Plugin, Gradle Java plugin) | During the build process; configures and invokes `javac` | `pom.xml`, `build.gradle`, toolchain, compiler arguments | Selects JDK, `--release`, classpath, processor path, output directory |
| **`javac` plugin** | Inside a single compilation | `com.sun.source.util.Plugin`, `JavacTask`, `TaskListener`, `-Xplugin` | Observes/inspects AST, emits diagnostics, integrates static analysis |
| **Annotation processor (JSR 269)** | During annotation processing rounds at compile time | `javax.annotation.processing`, `javax.lang.model`, `Filer` | Validates declarations, generates `.java`/resource/metadata files |
| **Bytecode instrumentation** | When classes are loaded, or transforming loaded classes per JVM capabilities | `java.lang.instrument`, `ClassFileTransformer`, `-javaagent` | Observes or transforms bytecode for tracing/profiling/coverage |

Flow to remember:

~~~text
.java source code
   │
   ├─ Maven/Gradle selects JDK, dependencies, --release, and invokes javac
   │
   ├─ javac plugin observes parse/analyze/generate phases
   │
   ├─ annotation processor reads declaration model, may generate extra .java
   │       └─ generated code is processed by javac in subsequent rounds and compiled
   ▼
.class / JAR bytecode
   │
   └─ JVM + Java agent (if configured) can observe/transform classes
           └─ program begins execution
~~~

**Key distinction:** An annotation processor is not a Java agent. A processor operates primarily on the source declaration element model during the build; an agent operates on bytecode at runtime. A build plugin configures the compiler invocation, whereas a `javac` plugin actually executes inside the compiler.

## 2. Compiler plugins and compatible build configuration

### 2.1. Build plugins vs. `javac` plugins

- **Maven Compiler Plugin** executes the `compile`/`testCompile` goals, passing `--release`, processor path, processor names, and options to the compiler. A Maven plugin is not the same as the `com.sun.source.util.Plugin` interface.
- **Gradle Java plugin** creates `compileJava` and `compileTestJava` tasks along with `implementation`, `compileOnly`, `annotationProcessor`, and `testAnnotationProcessor` configurations. Gradle Java Toolchains help pick the exact JDK for tasks.
- **`javac` plugin** implements the `com.sun.source.util.Plugin` interface from module `jdk.compiler`; it is discovered via Java `ServiceLoader` and activated with `-Xplugin:PluginName`. It suits observing `TaskEvent`s and performing syntactic/semantic analysis within a compilation.

Avoid depending on internal `com.sun.tools.javac.*` packages to mutate ASTs unless you truly own and thoroughly test across the entire JDK matrix: they may be encapsulated by the module system or change across JDK releases. Prefer the published `com.sun.source.*` API; if the goal is generating new types, an annotation processor is usually simpler.

### 2.2. Toolchain vs. `--release`

- **Toolchain** determines the **JDK running the compiler** (for example, JDK 21).
- **`--release 17`** instructs `javac` to enforce syntax, class-file target, and Java SE APIs matching Java 17. Thus you can build on JDK 21 to run on Java 17.
- **Separate `-source` and `-target`** do not fully restrict standard library APIs to the target Java release; prefer `--release`.
- `--release` **does not automatically verify third-party libraries**: a dependency with newer bytecode or newer runtime API requirements can still break the application. Inspect dependencies and run tests on the minimum JRE/JDK supported by the system.

Example Gradle Groovy DSL (`build.gradle`) using JDK 21 to emit Java 17-compatible bytecode:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
~~~

In Maven, an equivalent setup sets `maven.compiler.release` to `17` and runs Maven with the chosen JDK/toolchain. When maintaining an application requiring Java 15, you may use `--release 15` **only if the compiler JDK still supports that target**, combined with testing on a real Java 15 runtime. Java 15 is not a runtime choice to use for new projects.

### 2.3. Working `javac` plugin example

Create `plugin-src/demo/TracePlugin.java`:

~~~java
package demo;

import com.sun.source.util.JavacTask;
import com.sun.source.util.Plugin;
import com.sun.source.util.TaskEvent;
import com.sun.source.util.TaskListener;

public final class TracePlugin implements Plugin {
    @Override
    public String getName() {
        return "TraceCompile";
    }

    @Override
    public void init(JavacTask task, String... args) {
        task.addTaskListener(new TaskListener() {
            @Override
            public void started(TaskEvent event) {}

            @Override
            public void finished(TaskEvent event) {
                if (event.getKind() == TaskEvent.Kind.GENERATE) {
                    System.out.println("[javac] generated: "
                            + event.getTypeElement().getQualifiedName());
                }
            }
        });
    }
}
~~~

Create service descriptor `plugin-classes/META-INF/services/com.sun.source.util.Plugin` with **exactly one line**:

~~~text
demo.TracePlugin
~~~

Create `app/demo/Example.java`:

~~~java
package demo;

public class Example {
    public static void main(String[] args) {
        System.out.println("ok");
    }
}
~~~

After creating `plugin-classes/META-INF/services` and `out`, run from the example root directory:

~~~bash
javac --release 17 -d plugin-classes plugin-src/demo/TracePlugin.java
jar --create --file trace-plugin.jar -C plugin-classes .
javac --release 17 -processorpath trace-plugin.jar -Xplugin:TraceCompile -d out app/demo/Example.java
java -cp out demo.Example
~~~

Expected output:

~~~text
[javac] generated: demo.Example
ok
~~~

`javac` locates the plugin from the service descriptor on the processor path (if no processor path is configured, discovery may use the classpath). `TaskListener` allows observing compiler events; the example only prints a message when the compiler finishes generating a class. Do not mistake this message for the plugin modifying bytecode. In multi-module projects, place the plugin on the compiler invocation of the module being analyzed.

## 3. Annotation processors: mechanism, rounds, and configuration

### 3.1. The API still uses the `javax` namespace

Standard JDK annotation processing uses **`javax.annotation.processing`**, **`javax.lang.model`**, and `javax.tools`. These are Java compiler APIs, not Jakarta EE APIs, so do not mistakenly rename them to `jakarta.annotation.processing`.

A typical processor:

1. Extends `AbstractProcessor` or implements `Processor`, declaring handled annotations via `@SupportedAnnotationTypes` and supported source version.
2. Receives `Element`/`TypeElement` and `RoundEnvironment`; reads declaration structure using `Elements` and `Types` rather than manually splitting source strings.
3. Reports errors/warnings with `Messager` and `Diagnostic.Kind`, or generates sources/resources via `Filer`.
4. Newly generated `.java` code feeds into **subsequent rounds**; after the final round (`processingOver()`), do not create more sources. Avoid creating the same file name multiple times to prevent `FilerException`.
5. Closes `Writer`/`OutputStream` so the compiler sees the output; passes **originating elements** to `Filer` so build tools can track dependencies.

Annotations with `RetentionPolicy.SOURCE` can still be read by processors at compile time. Conversely, runtime reflection cannot see `SOURCE` annotations. Processors used to generate DTO mappers (MapStruct), dependency injection metadata, JPA metamodels, validation code, and so on do not require a Java agent.

### 3.2. Important change in JDK 23 and later

Starting in **JDK 23**, `javac` no longer automatically runs processors merely because a JAR appears on the ordinary classpath. Builds must **explicitly configure annotation processing**, for example via `-processor`, `-processorpath`, `--processor-module-path`, or appropriate `-proc:full`/`-proc:only` flags.

- `-processor demo.GreetingProcessor`: names the processor explicitly, making it easy to control which code executes during the build.
- `-processorpath processor.jar`: isolates processor JARs from application/runtime dependencies.
- `-proc:only`: runs annotation processing without compiling application classes.
- `-proc:none`: disables annotation processing.
- `-proc:full`: runs both processing and compilation, though **enabling this option without restricting processors** can still allow unintended processors on the classpath to run; configure explicit processor names/paths.

JDKs prior to 23 discovered processors on the classpath by default; do not rely on that behavior when building pipelines today. A processor is **Java code executed at build time**, so control its source, version, and dependency scope.

### 3.3. Complete example: generating a class at compile time

The following example consists of three source files and builds on **JDK 17+**. Input is `@GreetMe` on `Hello`; output is the automatically generated `HelloGreeting` class.

File layout before compiling:

~~~text
processor-src/
  demo/GreetMe.java
  demo/GreetingProcessor.java
app-src/
  demo/Hello.java
~~~

`processor-src/demo/GreetMe.java`:

~~~java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GreetMe {}
~~~

`processor-src/demo/GreetingProcessor.java`:

~~~java
package demo;

import java.io.IOException;
import java.io.Writer;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;

@SupportedAnnotationTypes("demo.GreetMe")
public final class GreetingProcessor extends AbstractProcessor {
    @Override
    public SourceVersion getSupportedSourceVersion() {
        return SourceVersion.latestSupported();
    }

    @Override
    public boolean process(Set<? extends TypeElement> annotations, RoundEnvironment round) {
        for (Element element : round.getElementsAnnotatedWith(GreetMe.class)) {
            if (!(element instanceof TypeElement type)) continue;

            String pkg = processingEnv.getElementUtils()
                    .getPackageOf(type).getQualifiedName().toString();
            String name = type.getSimpleName() + "Greeting";
            String fqn = pkg.isEmpty() ? name : pkg + "." + name;

            try (Writer w = processingEnv.getFiler()
                    .createSourceFile(fqn, type).openWriter()) {
                if (!pkg.isEmpty()) w.write("package " + pkg + ";\n");
                w.write("public final class " + name + " {\n");
                w.write("    private " + name + "() {}\n");
                w.write("    public static String message() { return \"Xin chao tu processor\"; }\n");
                w.write("}\n");
            } catch (IOException ex) {
                processingEnv.getMessager()
                        .printMessage(Diagnostic.Kind.ERROR, ex.toString(), element);
            }
        }
        return true;
    }
}
~~~

`app-src/demo/Hello.java`:

~~~java
package demo;

@GreetMe
public class Hello {
    public static void main(String[] args) {
        System.out.println(HelloGreeting.message());
    }
}
~~~

Create output directories `processor-classes` and `out`, then run from the example root directory (the commands below use Bash; on PowerShell you can create the directories first with `New-Item -ItemType Directory -Force processor-classes,out`):

~~~bash
mkdir -p processor-classes out
javac --release 17 -d processor-classes processor-src/demo/GreetMe.java processor-src/demo/GreetingProcessor.java
jar --create --file greeting-processor.jar -C processor-classes .
javac --release 17 -cp greeting-processor.jar -processorpath greeting-processor.jar -processor demo.GreetingProcessor -d out app-src/demo/Hello.java
java -cp out demo.Hello
~~~

Stdout:

~~~text
Xin chao tu processor
~~~

Explanation: the first step **compiles the processor itself** and the annotation definition separately. The next step uses `-cp` so application sources see `@GreetMe`, `-processorpath` so the compiler loads the processor, and `-processor` to name it explicitly. In the first round, `Filer#createSourceFile` generates `demo.HelloGreeting`; the compiler compiles both that class and `Hello` in the same `javac` invocation. Do not store generated classes in human-owned source directories.

**Service registration instead of specifying `-processor`:** when packaging a processor as a reusable library, place `META-INF/services/javax.annotation.processing.Processor` inside the JAR with one line `demo.GreetingProcessor`. Tools can then discover the processor via `ServiceLoader` on the processor path; in critical builds, still restrict which processors are allowed to run.

**Incremental note:** the example uses a `SOURCE` annotation to demonstrate compilation rounds and does not declare custom Gradle incremental capability. A processor wishing to leverage incremental annotation processing must conform to Gradle's contract (such as `isolating`/`aggregating` categories, tracking inputs and originating elements, and not writing files arbitrarily outside `Filer`); do not label a processor incremental unless it satisfies those requirements.

### 3.4. Configuring processors in Gradle

Practical example with MapStruct and Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}

dependencies {
    implementation 'org.mapstruct:mapstruct:1.6.3'
    annotationProcessor 'org.mapstruct:mapstruct-processor:1.6.3'
}
~~~

`implementation` is for application code using MapStruct annotations/interfaces; `annotationProcessor` is for the compiler code executing the processor. For processors used in **test sources**, configure `testAnnotationProcessor` separately when needed. Gradle intentionally **does not run a processor merely because it sits on the compile classpath**. Inspect `./gradlew compileJava --info` and the generated sources directory if output does not appear. Incremental compilation also depends on the processor and declared inputs.

### 3.5. Configuring processors in Maven

With Maven 3 and Maven Compiler Plugin 3.x, a corresponding `pom.xml` snippet (place the dependency inside `dependencies` and the plugin inside `build/plugins` of an existing POM):

~~~xml
<dependencies>
  <dependency>
    <groupId>org.mapstruct</groupId>
    <artifactId>mapstruct</artifactId>
    <version>1.6.3</version>
  </dependency>
</dependencies>

<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.16.0</version>
      <configuration>
        <release>17</release>
        <annotationProcessorPaths>
          <path>
            <groupId>org.mapstruct</groupId>
            <artifactId>mapstruct-processor</artifactId>
            <version>1.6.3</version>
          </path>
        </annotationProcessorPaths>
        <annotationProcessors>
          <annotationProcessor>org.mapstruct.ap.MappingProcessor</annotationProcessor>
        </annotationProcessors>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

`annotationProcessorPaths` explicitly specifies the libraries running in the processor environment; `annotationProcessors` restricts processor names. With Maven 4/Compiler Plugin 4.x, `processor` dependency type or `classpath-processor`/`modular-processor` are newer mechanisms; choose the approach matching your Maven version rather than copying Maven 4 configuration into a Maven 3 project.

## 4. Instrumentation libraries and Java agents

### 4.1. How does instrumentation work?

The standard `java.lang.instrument` API provides `Instrumentation` and `ClassFileTransformer`. An agent JAR can launch alongside the JVM via `-javaagent:agent.jar`; its manifest must specify `Premain-Class`. The JVM invokes `public static void premain(String, Instrumentation)` **before** the application's `main`. The agent can register transformers:

- **Class load:** the transformer receives bytecode before the JVM defines the class; return `null` to leave it unchanged, or return a valid byte array if transforming it.
- **Already-loaded classes:** `retransformClasses`/`redefineClasses` work only when supported by the JVM, when the agent requests the right capability, and when the class is modifiable. There are restrictions on changing class structure, signatures, and hierarchy; it is not an arbitrary hot-swap mechanism.
- **Modules/class loaders:** classes may belong to different modules/loaders; some instrumentations need access to specific modules. Do not open every module with sweeping `--add-opens` flags without reason.

### 4.2. Java agent example observing class loading

This is an **observing** agent for learning the flow; it does not yet rewrite bytecode. These two Java files run on JDK 17+.

`agent-src/demo/LogAgent.java`:

~~~java
package demo;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;

public final class LogAgent {
    public static void premain(String options, Instrumentation instrumentation) {
        System.out.println("[agent] started");

        instrumentation.addTransformer(new ClassFileTransformer() {
            @Override
            public byte[] transform(Module module, ClassLoader loader, String name,
                                    Class<?> type, ProtectionDomain domain, byte[] bytes) {
                if ("demo/Runner".equals(name)) {
                    System.out.println("[agent] loading demo.Runner");
                }
                return null; // Do not modify bytecode
            }
        });
    }
}
~~~

`app/demo/Runner.java`:

~~~java
package demo;

public final class Runner {
    public static void main(String[] args) {
        System.out.println("[app] running");
    }
}
~~~

Create `MANIFEST.MF` (with a trailing newline):

~~~text
Manifest-Version: 1.0
Premain-Class: demo.LogAgent

~~~

Create `agent-classes` and `app-classes` directories, then:

~~~bash
mkdir -p agent-classes app-classes
javac --release 17 -d agent-classes agent-src/demo/LogAgent.java
jar --create --file log-agent.jar --manifest MANIFEST.MF -C agent-classes .
javac --release 17 -d app-classes app/demo/Runner.java
java -javaagent:log-agent.jar -cp app-classes demo.Runner
~~~

Stdout:

~~~text
[agent] started
[agent] loading demo.Runner
[app] running
~~~

What to observe: `premain` is invoked before `demo.Runner` is loaded; the callback receives internal class names with slashes (`demo/Runner`); `return null` means **no bytecode transformation**. When timing methods or injecting advice, you must transform bytecode according to JVM rules, respecting stack frames, class-loader boundaries, and runtime overhead. Never attempt to patch raw byte arrays via string replacement.

### 4.3. Which library fits best?

| Choice | When appropriate | Trade-offs to watch |
| --- | --- | --- |
| **Byte Buddy** | Class generation, method interception, agents/instrumentation with a high-level API | Needs a version supporting the running bytecode/JDK; watch attach permissions and runtime limits |
| **ASM** | Direct bytecode analysis or transformation with fine-grained control | Lower-level; requires understanding instructions, constant pool, stack map frames |
| **`java.lang.classfile` (JDK 24+)** | Analyzing, creating, and transforming class files with a standard modern JDK API | Available only from JDK 24; unusable when the app/tool itself must run on JDK 17 or 21 |

If you only need to generate Java sources from annotations, pick `Filer`/processor first. If you need to observe compile events, pick a `javac` plugin. If you only need business logging or framework-level tracing, consider interceptors/filters and OpenTelemetry before building a custom Java agent. Agents suit cross-library or multi-application bytecode interception needs.

### 4.4. Dynamic agent loading and JVM integrity

Launching **`-javaagent` at JVM startup** is the clearest and most predictable configuration. Attaching an agent to a running JVM uses the `agentmain` entry point, `Agent-Class` manifest attribute, and JVM-dependent permissions/capabilities.

Starting in JDK 21, dynamic agent loading can emit a **warning** per JEP 451; policies allowing dynamic loading may tighten in future JDKs. On HotSpot, `-XX:+EnableDynamicAgentLoading` explicitly permits dynamic loading and suppresses the corresponding warning; do not treat this as a reason to turn it on blindly for every app. Startup agents via `-javaagent` do not trigger the dynamic-attach warning. When mock/test libraries need instrumentation, configure the agent explicitly on the test JVM and test against the target JDK.

Agents possess wide power over runtime execution. Use only trusted libraries/JARs, pin versions, document the interception intent, monitor overhead, and ensure transformer failures do not prevent the application from starting.

## 5. Checklist for builds and JDK upgrades

1. **Separate build JDK, target Java, and runtime Java.** Record `java -version`, `javac -version`, `mvn -v`, or `./gradlew -version`. Use consistent toolchains and `--release`; run CI on the lowest supported runtime committed.
2. **Declare processors explicitly.** Separate processor dependencies from application classpaths, and specify processor names when possible; projects on JDK 23+ must not rely on auto-discovery from the compile classpath.
3. **Keep generated sources managed by the build.** Do not edit or commit auto-generated files when the project already regenerates them; let `Filer` create files once, pass originating elements, and declare inputs for incremental builds.
4. **Pick bytecode/JDK-compatible libraries.** Check support tables for Byte Buddy/ASM and transitive versions; bytecode-reading tools must understand the class-file version produced by the compiler.
5. **Place agents at the right stage.** For tracing/testing, prefer `-javaagent` at startup; verify manifest, entry point, permissions, and capabilities if retransformation is needed.
6. **Measure and test.** Verify both clean builds and incremental builds, tests, class loading, runtime performance, logs, JAR output, and JDK upgrade scenarios.

Common errors:

| Symptom | Common cause | How to verify and resolve |
| --- | --- | --- |
| `cannot find symbol: HelloGreeting` or missing generated source | Processor did not run, wrong processor path or processor name; disabled by default since JDK 23 | Check `-processor`/`annotationProcessor`/`annotationProcessorPaths`, build log, and generated source dir |
| `FilerException: Attempt to recreate a file` | Same file name generated more than once across processing rounds | Inspect element set and `process` logic; avoid recreating on the final round |
| Gradle loses incremental compilation | Processor violates incremental contract, reads undeclared resources, or writes files outside `Filer` | Inspect `--info`, declare inputs and proper processor metadata |
| `UnsupportedClassVersionError` | Compiler/dependency generated bytecode newer than runtime | Use `javap -verbose` to inspect major version, check `--release` and JARs; Java 15=59, 17=61, 21=65, 25=69 |
| `IllegalAccessError` in a compiler extension | Plugin/library touches encapsulated `javac` internals | Upgrade library version, migrate to supported APIs; avoid long-term reliance on `--add-exports` |
| JVM fails to start with `-javaagent` | Missing/wrong `Premain-Class` in manifest, class missing from JAR, `premain` throws | Inspect JAR manifest and stack trace; verify fully qualified name |
| `UnmodifiableClassException` or transformer fails verification | Retransform unsupported, unmodifiable class, invalid bytecode/frames | Check `isRetransformClassesSupported()`, `isModifiableClass(...)`, schema limits, and bytecode verifier |
| Dynamic agent warning on JDK 21+ | Library self-attaches an agent after JVM startup | Identify the attacher; prefer startup `-javaagent` and explicit test JVM flags |

## 6. Self-verification exercises

- Run the annotation processor example, then delete `out` and rebuild to see `HelloGreeting` regenerated automatically; omit `-processor` and `-processorpath` on JDK 23+ to observe the difference when annotation processing is unconfigured.
- Run the `TraceCompile` example and change `GENERATE` to `ANALYZE` to observe when the event fires inside `javac`. Do not edit application files to fake the result.
- Run the Java agent example twice, with and without `-javaagent`; compare stdout. Then inspect the manifest of `log-agent.jar` to confirm `Premain-Class` is packaged properly.

## 7. Official documentation to consult when versions change

- [`javac` options and annotation processing (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html)
- [`com.sun.source.util.Plugin` and `JavacTask`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/Plugin.html)
- [`Filer` — creating sources and originating elements](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/Filer.html)
- [Gradle Java plugin: annotationProcessor, toolchains, incremental processing](https://docs.gradle.org/current/userguide/java_plugin.html)
- [Maven Compiler Plugin: compiler/processor parameters](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
- [`java.lang.instrument` — agents, premain, agentmain, manifest](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html)
- [`java.lang.classfile` — Class-File API since JDK 24](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/package-summary.html)
- [JDK 23 release notes: default annotation processing change](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html)
- [JDK 21 release notes: dynamic agent loading warnings](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html)
