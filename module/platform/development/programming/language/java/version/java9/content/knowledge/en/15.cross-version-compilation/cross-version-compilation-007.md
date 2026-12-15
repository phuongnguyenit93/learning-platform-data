# Auditing Annotation Processors Alongside Build Tools

## 1. Purpose and Scope

Annotation processors are programs that run during Java compilation to inspect annotations, validate source code, and optionally generate additional source files or resources. Auditing processors alongside build tools ensures that:

- Only necessary processors run and they come from trusted dependencies.
- Processors are compatible with the project's JDK, language version, module system, and build tool.
- Generated code is deterministic, inspectable, and independent of arbitrary execution order.
- Builds are reproducible on developer machines and CI while taking advantage of incremental compilation when supported by the processor.
- Processor dependencies do not accidentally become runtime dependencies of the application.

The Java 9 context remains relevant for the JPMS module system and the `--processor-module-path` option. However, real-world projects should pick a still-supported JDK, pin build tool versions, and set `--release` to the Java version the product must support. The examples below use Java 17 to illustrate a modern baseline; substitute the release approved for your project.

## 2. How Does Annotation Processing Work?

Standard annotation processing is defined by JSR 269. The API resides in the `java.compiler` module, with commonly used types such as `Processor`, `AbstractProcessor`, `RoundEnvironment`, `Filer`, `Messager`, and `javax.lang.model.*`.

A single compilation can involve multiple processing rounds:

1. The compiler parses sources and locates annotations of interest to processors.
2. Processors receive the annotation set along with `RoundEnvironment`, then inspect elements via the Language Model API.
3. Processors can report errors/warnings via `Messager`, or generate sources/resources via `Filer`.
4. Newly generated sources enter the next round. The process continues until no new sources are produced or the final round is reached.
5. The compiler compiles the original sources together with the sources generated during the rounds.

Processors typically extend `AbstractProcessor` and declare the annotations, source versions, and options they support. The `process(...)` method returns `true` when the processor claims the declared annotations; returning `false` allows other processors to handle them as well. Correctness should never depend on processor execution order.

A well-behaved processor should:

- Process only the annotations and elements it actually supports.
- Use `Filer` to create files, passing originating elements whenever possible so build tools can track input/output relationships.
- Avoid overwriting files already created in the same compilation; handle naming collisions explicitly.
- Produce deterministic output for identical inputs, independent of timestamps, file ordering, host machine, or undeclared environment variables.
- Use `Messager` with `ERROR`, `WARNING`, or `NOTE` levels to report diagnostics with location and context.
- Declare only the source versions and `-Akey=value` options it truly supports.

### Discovery and Enabling Mechanisms

For processors on the classpath, the service provider mechanism uses the file:

~~~text
META-INF/services/javax.annotation.processing.Processor
~~~

This file lists the fully qualified name of each processor class, one per line. For processors packaged as named modules, the module descriptor can declare the service provider:

~~~java
module demo.processor {
    requires java.compiler;

    provides javax.annotation.processing.Processor
        with demo.processor.GenerateMarkerProcessor;
}
~~~

Relevant compiler options:

| Option | Purpose |
| --- | --- |
| `--processor-path` or `-processorpath` | Classpath containing processors and their dependencies |
| `--processor-module-path` | Module path for modular processors |
| `-processor` | Explicitly specifies processor class names to run |
| `-Akey=value` | Passes a processor-specific option |
| `-s <dir>` | Directory where generated source files are placed |
| `-proc:only` | Runs annotation processing without performing regular compilation |
| `-proc:none` | Disables annotation processing |
| `-proc:full` | Performs both annotation processing and compilation |

A processor's classpath/module path serves code running inside the compiler; it is not synonymous with the application's module path or runtime classpath.

**Important change since JDK 23:** do not rely on the compiler automatically scanning for processors on the classpath as a default behavior. Explicitly declare processors via the processor path/module path, processor names, or appropriate processing mode. Explicit build configuration ensures consistent behavior across JDKs and prevents unintended processors from running.

## 3. Processor Audit Workflow

### 3.1. Inventory the Processors Actually Running

Inspect both the build configuration and the dependency graph. For each processor, record:

- Processor class name, artifact, and version.
- Annotations handled by the processor.
- Applicable modules or source sets: main, test, generated sources, or submodules.
- The processor's own transitive dependencies.
- Output directories and types of generated files.
- Who is responsible for version updates and troubleshooting when the processor becomes incompatible.

Do not infer which processors are running merely because annotations appear in source code. Inspect the actual compiler configuration and build logs. A dependency with "annotation" in its name is not necessarily a processor; conversely, a library may bundle a processor via a service provider.

### 3.2. Verify Provenance and Security Risks

A processor is executable code running inside the build process. When executed, it can read files, environment variables, and anything accessible to the build account; an untrusted processor poses risks just like any executable plugin or dependency.

Verify:

- Artifacts originate from a repository trusted by the organization, with exact group/artifact coordinates and version.
- Versions are pinned; avoid dynamic versions or pulling dependencies arbitrarily from uncontrolled repositories.
- License, release history, maintenance status, and support for the active JDK.
- Vulnerability advisories and transitive dependencies of the processor.
- Whether the build downloads code or performs actions beyond the required scope.
- Whether the processor writes files outside the build directory, accesses the network, or reads CI secrets.

Prefer dependency verification, dependency locking, and repository policies when adopted by the project. Never pass credentials through processor options or build logs. Grant CI only the permissions required for compilation.

### 3.3. Check JDK and Module Compatibility

Cross-check at least four versions: the JDK running the build, the target source release, the processor version, and the Maven/Gradle and compiler plugin versions.

- Use a JDK toolchain or equivalent configuration so all environments build with the same JDK.
- Use `--release` or the build tool's `release` property to restrict both syntax and allowed platform APIs. Setting `source`/`target` alone does not provide the same API checking.
- Confirm the processor does not rely on internal compiler APIs or JDK-specific implementation details.
- If the processor is a named module, check `requires java.compiler`, the `provides` declaration, and use the processor module path.
- If the processor is on the classpath, check the service descriptor and processor path.
- For projects with `module-info.java`, confirm that annotation APIs and application dependencies are properly declared; do not place processors in the application's runtime modules unless genuinely needed.

Some tools use annotations without relying strictly on JSR 269. For example, tools deeply integrated with compiler internals require separate review for JDK and build tool support. Never assume every library with annotations behaves like a standard processor.

### 3.4. Inspect Generated Code Quality

Open the generated source directory after a clean build and verify:

- Files are generated with the right package, class name, visibility, imports, and data types.
- Generated source compiles cleanly under the target release.
- No duplicate filenames or two processors writing to the same output.
- Contents contain no local machine paths, timestamps, random values, or secrets.
- Output resides strictly within the configured build directory.
- Input errors are reported on the relevant annotation/element rather than throwing an obscure stack trace.
- Generated sources are not mistakenly fed back into the input source set a second time, causing loops or conflicts.

Typically, generated sources should be regenerated during the build and not committed to the repository. Store generated sources only when explicitly required by project conventions with a synchronization check in place.

## 4. Minimal Processor Example on Java 17

The following example generates a class with a `Generated` suffix for every class annotated with `@GenerateMarker`. This illustrates the JSR 269 API; real projects need additional name validation, error handling, and boundary tests.

Annotation:

~~~java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
public @interface GenerateMarker {
}
~~~

Processor:

~~~java
package demo;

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
import javax.tools.Diagnostic;

@SupportedAnnotationTypes("demo.GenerateMarker")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class GenerateMarkerProcessor extends AbstractProcessor {
    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        if (roundEnv.processingOver()) {
            return false;
        }

        for (Element element :
                roundEnv.getElementsAnnotatedWith(GenerateMarker.class)) {
            if (!(element instanceof TypeElement type)) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "@GenerateMarker only applies to types",
                        element);
                continue;
            }

            String packageName = processingEnv.getElementUtils()
                    .getPackageOf(type).getQualifiedName().toString();
            String generatedName = type.getSimpleName() + "Generated";
            String qualifiedName = packageName.isEmpty()
                    ? generatedName
                    : packageName + "." + generatedName;

            try (Writer out = processingEnv.getFiler()
                    .createSourceFile(qualifiedName, type).openWriter()) {
                if (!packageName.isEmpty()) {
                    out.write("package " + packageName + ";\n\n");
                }
                out.write("public final class " + generatedName + " {}\n");
            } catch (IOException ex) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "Failed to create " + qualifiedName + ": " + ex,
                        element);
            }
        }

        return true;
    }
}
~~~

Input class:

~~~java
package demo;

@GenerateMarker
public class Customer {
}
~~~

Compile the processor first, then pass the processor's classes directory as both the classpath for the annotation API and the processor path. Output directories must exist before running the command:

~~~bash
mkdir -p build/processor-classes build/classes build/generated
javac --release 17 -d build/processor-classes src/processor/java/demo/GenerateMarker.java src/processor/java/demo/GenerateMarkerProcessor.java
javac --release 17 -classpath build/processor-classes --processor-path build/processor-classes -processor demo.GenerateMarkerProcessor -s build/generated -d build/classes src/app/java/demo/Customer.java
~~~

Output is generated at `build/generated/demo/CustomerGenerated.java`:

~~~java
package demo;

public final class CustomerGenerated {}
~~~

The compiler also compiles the generated source and places the corresponding class in `build/classes`. Because the command explicitly specifies `--processor-path` and `-processor`, this invocation does not rely on auto-discovery on the classpath. The example uses a classes directory rather than a JAR, so no service descriptor is needed; when packaging a processor into a JAR for automatic discovery, add `META-INF/services/javax.annotation.processing.Processor` or declare `provides` in the module descriptor.

## 5. Maven Configuration

With Maven, the annotation API and processor dependencies should be declared separately. Example using MapStruct:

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
            <version>3.14.1</version>
            <configuration>
                <release>17</release>
                <annotationProcessorPaths>
                    <path>
                        <groupId>org.mapstruct</groupId>
                        <artifactId>mapstruct-processor</artifactId>
                        <version>1.6.3</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Points to review:

- `mapstruct` is the API used by source and generated code; `mapstruct-processor` is the compile-time tool.
- `annotationProcessorPaths` explicitly defines the processor path. Declare every required processor along with its version.
- If the project uses multiple processors, list each entry and check whether their outputs collide.
- To restrict which processors execute, configure the processor class list supported by the compiler plugin.
- Pin the compiler plugin to a version compatible with the active JDK; do not rely on a default plugin version that may vary across environments.
- Check both main source and test source compilations if tests also use annotation processors.

Maven Compiler Plugin typically places generated sources in `target/generated-sources/annotations`. Verify the actual directory and let the plugin manage the source root instead of manually adding the same directory multiple times.

## 6. Gradle Configuration

With the Gradle Java plugin, use the dedicated processor configuration:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.mapstruct:mapstruct:1.6.3")
    annotationProcessor("org.mapstruct:mapstruct-processor:1.6.3")

    // Declare only if test sources also require the processor.
    testAnnotationProcessor("org.mapstruct:mapstruct-processor:1.6.3")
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

Meaning:

- `annotationProcessor` applies to processors for the main source set.
- `testAnnotationProcessor` applies to processors for the test source set.
- `implementation` holds APIs needed by the application at compile/runtime per the library's design. Do not use this configuration merely to make a processor discoverable.
- The Java toolchain selects the JDK running the compiler; `options.release` sets the target API/language level. These two values can differ, such as running JDK 21 while compiling for Java 17 compatibility.
- If using multiple source sets, verify the corresponding processor configuration for each source set.

Gradle typically places generated main Java sources in `build/generated/sources/annotationProcessor/java/main`. Do not manually register this output folder as an input source folder a second time when the plugin already manages it.

### Incremental Annotation Processing in Gradle

Gradle can optimize compilation when a processor accurately declares its processing category in:

~~~text
META-INF/gradle/incremental.annotation.processors
~~~

Example contents:

~~~text
com.example.GenerateMarkerProcessor,isolating
~~~

Two common categories:

- **Isolating:** the output for an element depends solely on that input element. The processor must pass the corresponding originating element to `Filer`.
- **Aggregating:** output depends on a collection of multiple elements, such as generating a unified registry across all annotated classes.

Declare a processor as incremental only if its actual behavior strictly satisfies the contract. Misdeclaration can produce stale or broken outputs during incremental builds. If a processor does not support incremental processing, Gradle may have to recompile more broadly; correctness always takes precedence over speed.

## 7. Auditing Build Tools and Dependencies

Beyond processor configuration, inspect the entire build chain:

| Item | What to Verify |
| --- | --- |
| JDK/toolchain | CI and developer machines use an aligned JDK |
| Build wrapper | Maven Wrapper or Gradle Wrapper is used with a pinned version |
| Compiler plugin | Version supports the project's JDK and compiler options |
| Processor path | Contains only necessary processors and vetted dependencies |
| API dependency | Scope matches whether source/generated code uses the API at runtime |
| Versions | No dynamic versions; updates are deliberate and tested |
| Generated source | Outputs stay inside the build directory and are regenerated from inputs |
| Incremental build | Processors declare incremental capability accurately; clean builds still succeed |
| CI | Build does not depend on local files or undeclared secrets |
| Security | Source, license, vulnerabilities, and transitive dependencies checked |

Useful inspection commands:

~~~bash
# Maven: view dependency tree and rerun compile/test from a clean state
./mvnw dependency:tree
./mvnw clean test

# Gradle: view processor dependencies and run compile with detailed logs
./gradlew dependencies --configuration annotationProcessor
./gradlew dependencyInsight --dependency mapstruct-processor --configuration annotationProcessor
./gradlew clean test --info
~~~

Gradle configuration names depend on the source set; the examples above apply to the Java plugin's main source set. If processors are used in tests or custom source sets, check the matching configuration.

When invoking `javac` directly, diagnostic flags can be enabled during investigation:

~~~bash
javac -XprintRounds -XprintProcessorInfo -Xlint:processing --release 17 -classpath build/processor-classes --processor-path build/processor-classes -processor demo.GenerateMarkerProcessor -s build/generated -d build/classes src/app/java/demo/Customer.java
~~~

These logs help confirm rounds, which processors were invoked, and warnings related to annotation processing. Avoid enabling overly verbose logging in every build if it clutters CI logs.

## 8. Testing After Configuration

One successful build is not enough to conclude that processors are configured properly. Perform the following steps:

1. Delete build outputs and run a clean build to confirm all generated sources can be recreated.
2. Inspect compiler logs to verify the exact processors and versions that ran.
3. Inspect generated files, contents, packages, and compiled class outputs.
4. Compile using the chosen JDK toolchain and target release; if the project supports multiple JDKs, run a CI matrix across those JDKs.
5. Modify a small input and run an incremental build. Verify dependent outputs update and unrelated outputs remain intact.
6. Run tests covering both handwritten and generated code.
7. Run a build from a clean checkout in CI to uncover reliance on local files or caches.
8. When upgrading a processor version, diff generated sources before and after and check behavioral, dependency, and build-performance changes.

Do not use `-proc:none` as a default workaround. That option disables processing and can cause missing generated classes. Use it only when a module genuinely requires no processing or during an intentional diagnostic check.

## 9. Common Errors and Troubleshooting

| Symptom | Common Cause | How to Check / Fix |
| --- | --- | --- |
| Annotation present in source but no code generated | Processor not on processor path or not enabled | Check Maven/Gradle config and compiler logs; pay special attention to default behavior from JDK 23 onward |
| Annotation not found during compilation | API dependency missing from compile classpath/module path | Declare API dependency in proper scope and inspect module descriptor |
| Processor runs yet misses annotations | Incorrect annotation name, package, or `@SupportedAnnotationTypes` | Verify fully qualified names and check processor rounds |
| Cannot create source file | Duplicate output name, invalid package, or I/O error | Check `Filer`, originating elements, and processor diagnostics |
| Local build succeeds, CI fails | JDK, wrapper, repository, or dependencies differ | Use wrapper/toolchain, pin dependencies, and build from a clean checkout |
| Incremental build produces stale output | Wrong incremental metadata or processor fails to track inputs | Verify isolating/aggregating mode and originating elements; compare against clean build |
| Failure on newer JDK | Processor uses internal APIs or lacks JDK support | Upgrade processor/plugin to a supported version; remove reliance on compiler internals |
| Application fails at runtime | Processor/API declared in wrong scope or generated code needs missing runtime API | Check dependency tree and types referenced by generated code |

## 10. Acceptance Checklist

- [ ] Inventoried every processor actually executed in each source set.
- [ ] Verified origin, version, license, maintenance, and transitive dependencies.
- [ ] Processors are explicitly declared in the build; no reliance on unintended auto-discovery.
- [ ] JDK toolchain, compiler plugin, and target release are compatible.
- [ ] Processor classpath and processor module path are properly distinguished.
- [ ] Generated sources reside inside the build directory, are deterministic, and compile cleanly.
- [ ] Processors produce no duplicate outputs, write nothing out of scope, and leak no secrets.
- [ ] Incremental metadata matches actual behavior; both clean and incremental builds pass.
- [ ] Main and test source sets have appropriate processor configurations.
- [ ] CI builds from a clean checkout using pinned wrapper and toolchain.

## Conclusion

Auditing annotation processors means auditing executable code inside the build pipeline. Separating the processor path, pinning dependencies, explicitly setting the JDK/release, inspecting generated sources, and verifying both clean and incremental builds keep compilation safe, reproducible, and diagnosable. JSR 269 APIs and Java 9 module support remain the relevant foundation; new projects should apply them on currently supported JDKs and build tools.