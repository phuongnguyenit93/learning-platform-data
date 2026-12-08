# Generated Source Directories and When Code Is Generated

In a Java project, not every source file is written directly by developers. Some files are generated from schemas, API specifications, configuration files, annotations, or build metadata. For example, a tool might generate Java classes from OpenAPI, Protocol Buffers, or Avro, or an annotation processor might generate an implementation for an interface.

These files are called **generated source**. They can still be compiled by the compiler just like regular Java code, but how they are managed and when they appear depend on the code generator and the build tool.

Understanding where generated code is stored and when it is created helps answer practical questions:

- Why does a package only appear after running Gradle or Maven?
- Why does the IDE report that a generated class cannot be found even though source code already references it?
- When do you need to run a dedicated generate task, and when is just compiling enough?
- Should you directly edit a file inside `build/generated` or `target/generated-sources`?
- Why does the generated source directory disappear after running `clean`?

## 1. What Is Generated Code?

Generated code is the output of a tool or processing step based on structured inputs. Instead of manually writing every class, method, or resource, developers declare information in a more suitable format; a tool then transforms that information into files the application can use.

Some common examples:

| Input | Tool or Mechanism | Output That May Be Generated |
|---|---|---|
| OpenAPI specification | OpenAPI Generator or corresponding plugin | Java clients, models, interfaces, or server stubs |
| `.proto` schema | Protocol Buffers compiler/plugin | Java message classes and service stubs |
| Avro schema | Avro code generator | Java classes representing records |
| Java annotations | Annotation processors such as MapStruct or Dagger | Implementation classes, factories, or components |
| Database schema | Tools such as jOOQ code generation | Java classes representing tables, records, and data types |
| Templates and build info | Custom Gradle/Maven tasks | Java classes containing versions, build metadata, or normalized configuration |
| Resources/configuration | Build plugins or tasks | Resource files, metadata, or descriptors |

For example, a project might define an API in `api/openapi.yml`. A tool reads the specification and generates the corresponding Java classes. When the API changes, developers edit the specification and rerun the generation step. The generated classes reflect the updated specification.

The key point is that generated source code has **reproducible input sources**. That source may be a schema, specification, annotation, template, configuration, or project data. When you need to change the behavior of generated code, you typically must edit the input or the generator configuration, then rerun the generation process.

## 2. Distinguishing Source Code, Generated Source, and Bytecode

Three kinds of files often appear side by side in a Java project, each serving a different purpose:

| Kind | Example | Role |
|---|---|---|
| Developer-written source code | `src/main/java/com/example/OrderService.java` | Direct input to the compiler |
| Generated source code | `build/generated/sources/.../OrderMapperImpl.java` | Output of a generator or annotation processor; can then be compiled by the compiler |
| Compiled bytecode | `build/classes/java/main/com/example/OrderService.class` | `.class` output that the JVM can load and execute |

Generated source code is still source code. A file like `OrderMapperImpl.java` can be opened and read like any Java file, though it is typically regenerated from annotations or configuration. `OrderMapperImpl.class` is the result of compiling that source code.

Do not confuse the directory containing generated source code with the directory containing class files. For example, with the Gradle Java plugin, two common locations are:

```text
build/
├── generated/
│   └── sources/
│       └── annotationProcessor/
│           └── java/
│               └── main/
│                   └── com/example/OrderMapperImpl.java
└── classes/
    └── java/
        └── main/
            └── com/example/OrderMapperImpl.class
```

Exact paths may differ when a project uses different plugins or generators. Check the build configuration and actual task output to determine the exact paths.

In addition to source code and bytecode, a build can also generate resources, metadata, configuration files, reports, descriptors, or packaged artifacts. These outputs must also be placed in appropriate locations and tied to the appropriate tasks.

## 3. Common Locations for Generated Code

### 3.1. In a Gradle Project

For projects using Gradle's Java plugin, the `build/` directory is the default storage area for build products. This is an appropriate place for outputs produced by build tasks because `clean` can delete this area and subsequent builds can regenerate the outputs.

Some common paths:

| Path | Typical Contents |
|---|---|
| `build/generated/sources/` | Java source or source in other languages generated by plugins/tasks |
| `build/generated/sources/annotationProcessor/java/main/` | Java source generated during annotation processing for the `main` source set |
| `build/generated/sources/annotationProcessor/java/test/` | Java source generated during annotation processing for the `test` source set |
| `build/generated/resources/main/` | Resources generated for the `main` source set, if the project configures this location |
| `build/classes/java/main/` | Compiled bytecode of main source code |
| `build/classes/java/test/` | Compiled bytecode of test source code |
| `build/libs/` | JARs or packaged artifacts |

These are common conventions of the Gradle Java plugin and related plugins, not mandatory rules for every generator. A plugin may use its own subdirectory under `build/`; a project may also configure a different output directory.

### 3.2. In a Maven Project

Maven typically places build products under the `target/` directory. Some common locations:

| Path | Typical Contents |
|---|---|
| `target/generated-sources/` | Generated source code for the main source set |
| `target/generated-sources/annotations/` | Source code generated by annotation processing in typical Maven Compiler Plugin configurations |
| `target/generated-test-sources/` | Generated source code for tests |
| `target/classes/` | Compiled bytecode and processed resources of the main application |
| `target/test-classes/` | Compiled bytecode and resources of tests |
| `target/` | JARs, WARs, reports, and other build products |

Directory names and how source roots are integrated depend on the Maven plugin. When a plugin generates code, it typically registers the output directory so the Maven compiler knows which files to compile.

### 3.3. Directories Created by IDEs or Separate Plugins

An IDE may mark a directory as a **Generated Sources Root** to support autocomplete, navigation, and type analysis. Some plugins can also generate code into a dedicated directory in the project or inside the IDE's build area.

Having an IDE mark a directory as generated source only helps the IDE understand the directory's role. It does not automatically prove that Gradle or Maven has also included that directory in the source set when building from the command line. The build tool still must be configured properly so compilation works independently of the IDE.

There is no single directory name that applies to every type of generated source. When investigating, locate the plugin/task configuration and inspect the actual output rather than inferring solely from package names or folder names in the IDE.

## 4. When Is Code Generated During the Build Process?

Generated code can appear at different times. You should distinguish a standalone code-generation task from annotation processing performed inside Java compilation.

### 4.1. Code Generation Before Compilation

A generator can run as a separate task. For example, a generator reads an OpenAPI specification and writes `.java` files into `build/generated/sources/openapi/main`.

General flow:

```text
OpenAPI specification / schema / template
                 |
                 v
           generate task
                 |
                 v
     build/generated/sources/...
                 |
                 v
             compileJava
                 |
                 v
       build/classes/java/main
```

In this case, the generate task must finish before `compileJava` reads the generated source files. The build tool needs to know the dependency relationship between the two tasks. If compilation runs without that relationship, the compiler may start before the source files are created and report missing classes or packages.

### 4.2. Code Generation During Annotation Processing

An annotation processor is an extension mechanism of the Java compiler. The processor reads annotations and type information during compilation, and can then generate additional source files or resources.

For example, MapStruct reads a mapper interface and related annotations, then generates an implementation class. The implementation file may appear in the annotation processor's generated source directory while `compileJava` is running.

General processing flow:

```text
Java source + annotations + annotation processor
                    |
                    v
                compileJava
                    |
                    v
         Java compiler invokes processor
                    |
                    v
       Processor generates additional Java source
                    |
                    v
      Compiler processes the generated sources
                    |
                    v
              .class files
```

In the Java compiler, annotation processing can occur over multiple rounds. A processor generates sources in the current round; the compiler can feed the new sources into subsequent processing rounds. Therefore, with annotation processors, there does not necessarily need to be a separate Gradle task named `generateSources` running before `compileJava`.

With Gradle's Java plugin, processors are typically declared via the `annotationProcessor` configuration for main code and `testAnnotationProcessor` for test code. Example declaration structure:

```groovy
dependencies {
    annotationProcessor 'group:processor-artifact:version'
    testAnnotationProcessor 'group:test-processor-artifact:version'
}
```

The dependency coordinates above are placeholders showing the declaration structure. Projects must replace them with actual processor artifacts and versions. An annotation processor must be on the corresponding processor path; merely adding a library to the compile classpath is not always enough to activate it.

### 4.3. Resource Generation and Packaging

Not every generator creates `.java` files. A task may generate resources such as properties files, JSON, certificate metadata, or descriptors. These files must be generated before the corresponding resource processing/packaging task.

Example general flow:

```text
Input information
       |
       v
generateResources
       |
       v
build/generated/resources/main
       |
       v
processResources
       |
       v
build/resources/main
       |
       v
JAR containing processed resources
```

Actual ordering depends on task and plugin configuration. If a resource is generated but not declared as an input to `processResources`, the file may exist on disk yet not appear inside the JAR.

### 4.4. Code Generation at Application Runtime

Some libraries generate classes or proxies while the application is running. For example, frameworks may generate proxies for dependency injection, lazy loading, or interception. These classes may be generated in memory or written to a temporary directory depending on the implementation.

This is **runtime code generation**, which differs from source generation during the build. Do not assume that classes generated at runtime will appear in `build/generated/sources`. If diagnostics are needed, inspect the framework's mechanism and corresponding logs/runtime configuration.

## 5. How Does Gradle Determine When Code Generation Is Needed?

Gradle organizes a build as a task graph. Each task represents a unit of work; a task can declare inputs, outputs, and dependencies on other tasks.

Example relationship:

```text
generateApiSources
        |
        | compileJava depends on this task
        v
    compileJava
        |
        v
      classes
        |
        v
        jar
```

When a user requests `jar`, Gradle determines the tasks required to produce the JAR. If `compileJava` depends on `generateApiSources`, the generate task is included in the task graph and runs before compilation needs its outputs.

Gradle does not run every task starting with `generate` in every build. A task only runs when requested directly or when needed through another task's dependency relationship.

### 5.1. Registering Outputs and Task Dependencies

The example below illustrates a Gradle task that creates a Java class from the project's version. This is a simple generator to demonstrate declaring inputs, outputs, and ordering; in real-world projects, the task body might invoke OpenAPI Generator, the Protocol Buffers compiler, or another specialized tool.

```groovy
plugins {
    id 'java'
}

def generatedSourcesDir = layout.buildDirectory.dir(
    'generated/sources/buildInfo/main'
)

tasks.register('generateBuildInfo') {
    inputs.property('projectVersion', project.version.toString())
    outputs.dir(generatedSourcesDir)

    doLast {
        def javaFile = generatedSourcesDir.get()
            .file('com/example/generated/BuildInfo.java')
            .asFile

        javaFile.parentFile.mkdirs()
        javaFile.text = """package com.example.generated;

public final class BuildInfo {
    public static final String VERSION = "${project.version}";

    private BuildInfo() {
    }
}
"""
    }
}

sourceSets {
    main {
        java.srcDir(generatedSourcesDir)
    }
}

tasks.named('compileJava') {
    dependsOn(tasks.named('generateBuildInfo'))
}
```

Key parts:

- `generatedSourcesDir` defines the directory holding generated Java sources under `build/`.
- `inputs.property(...)` declares the version as an input to the generator. When the version changes, Gradle can determine that the task needs to rerun.
- `outputs.dir(...)` declares the directory produced by the task. Gradle uses this information for up-to-date checks and the build cache mechanism when the task meets the corresponding conditions.
- `doLast` performs the file writing during the task execution phase, not immediately when Gradle reads the build script.
- `sourceSets.main.java.srcDir(...)` adds the generated source directory to the main Java source set.
- `compileJava.dependsOn(...)` ensures the generate task runs before compilation.

Once configured, you can run:

```bash
./gradlew generateBuildInfo
./gradlew compileJava
```

The first command requests only the generator. The second command also pulls the generator into the task graph because `compileJava` depends on it. In real projects, you usually only need to request a higher-level task such as `classes`, `build`, or the task that runs the application; Gradle will compute the necessary dependencies automatically.

When a task has custom data types, declare inputs/outputs using dedicated properties such as `RegularFileProperty`, `DirectoryProperty`, `Property`, and annotations `@Input`, `@OutputDirectory`. That approach makes the task contract clearer and better supports incremental builds, configuration cache, or build cache compared to a task with arbitrary logic in `doLast`.

### 5.2. Do Not Generate Code During the Configuration Phase

Gradle has a configuration phase and an execution phase. During the configuration phase, Gradle evaluates build scripts, constructs the project model, and determines relevant tasks. Task actions only run during the execution phase when the task is actually selected to execute.

For generators, declare the output location and perform file creation inside a task action. If files are written immediately when the build script is evaluated, code may be generated even when the user only requests an unrelated task, making builds unpredictable and hurting cacheability.

A well-configured build script can be evaluated to construct the task graph without generating any generated source yet. Code only appears when the task that creates it is executed.

### 5.3. Up-to-Date Checks, Build Cache, and Clean

Gradle tracks a task's declared inputs and outputs. If inputs have not changed and outputs still exist, the task can be marked `UP-TO-DATE` and skipped. If outputs are deleted, the task must run to recreate them. If inputs change, the task generally must re-execute.

The build cache can allow Gradle to restore a compatible task's outputs from cache instead of rerunning the generator. This depends on whether the task declares complete inputs/outputs and is designed to produce deterministic results.

The command:

```bash
./gradlew clean
```

deletes the project's default build directory. Generated sources placed inside `build/` are therefore deleted as well. They will be regenerated when the corresponding generate task runs in a subsequent build.

If a generator does not declare its inputs/outputs accurately, Gradle may fail to detect when it needs to rerun, or skip code generation when it is actually needed. This is why a task's input/output contract matters for build correctness, not just speed.

## 6. How Does Maven Determine When Code Is Generated?

Maven organizes builds into lifecycles and phases. Plugins can bind goals to a phase so Maven executes that goal at the appropriate time.

Some phases related to preparing and compiling sources:

| Phase | General Meaning |
|---|---|
| `generate-sources` | Generate main source code |
| `process-sources` | Process source code before compilation |
| `generate-resources` | Generate main resources |
| `process-resources` | Process and copy resources |
| `compile` | Compile main source code |
| `generate-test-sources` | Generate test source code |
| `process-test-sources` | Process test source code |
| `generate-test-resources` | Generate test resources |
| `test-compile` | Compile test source code |

For example, a plugin that generates Java source can bind a goal to the `generate-sources` phase. When a user runs:

```bash
mvn generate-sources
```

Maven executes goals bound to that phase and all preceding phases in the corresponding lifecycle. When running:

```bash
mvn compile
```

Maven steps through phases prior to `compile`, so the generation step bound to `generate-sources` is also executed before compilation.

For annotation processing via the Maven Compiler Plugin, processors can run during the compiler's execution of the `compile` or `testCompile` goal, similar to `javac`'s annotation processing mechanism. In that case, there does not necessarily have to be a standalone generation goal bound to `generate-sources`.

Maven typically places generated source outputs in `target/generated-sources/`, though plugins can use other locations and must register the corresponding source root. `mvn clean` deletes `target/`, so generated sources in this area are recreated on the next build.

## 7. Illustrative Directory Structure for a Gradle Project

A Java project with developer-written code, generator-produced code, resources, and bytecode might be organized as follows:

```text
sample-app/
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── com/example/          # Developer-written source code
│   │   └── resources/                # Developer-managed resources
│   └── test/
│       ├── java/
│       └── resources/
├── api/
│   └── openapi.yml                   # Input to the API generator
├── build/
│   ├── generated/
│   │   ├── sources/
│   │   │   ├── openapi/main/         # Java source created by generator
│   │   │   └── annotationProcessor/
│   │   │       └── java/main/        # Java source created by processor
│   │   └── resources/main/           # Generated resources
│   ├── classes/
│   │   └── java/main/                # Compiled bytecode
│   ├── resources/main/               # Resources after processResources
│   └── libs/                         # Packaged artifacts
├── build.gradle
└── settings.gradle
```

This is an illustrative layout, not a mandatory directory tree. A project with only one kind of generator will not have all of these directories. Subdirectory names can also be configured by plugins.

The key takeaway is that `src/` typically contains inputs managed long-term by the project; `build/` contains reproducible outputs. Generators read inputs in `api/` or `src/`, write outputs to `build/generated/`, the compiler reads both standard source roots and generated source roots, and then writes bytecode into `build/classes/`.

## 8. Should Generated Code Be Committed to Git?

There is no single answer that fits every project. The decision depends on whether the code can be reliably regenerated, whether the generator is available in the build environment, and what the release process requires.

### 8.1. Cases Usually Not Committed

For generated sources that can be recreated from schemas, annotations, templates, or declared dependencies, it is generally best to place outputs in `build/` or `target/` and not commit them. For example:

- Implementations created by annotation processors.
- Java models generated from OpenAPI specifications.
- Java message classes generated from `.proto` files.
- Resources or metadata needed only during the build.

The benefits are avoiding cluttering the repository with derived files, reducing the risk of generated sources drifting out of sync with schemas, and avoiding merge conflicts in files not directly maintained by humans.

### 8.2. Cases Where Committing May Be Needed

Some projects intentionally commit generated sources, such as when:

- The release environment does not install or cannot run the generator.
- Generated source is an artifact distributed as part of a public API.
- The review process requires inspecting diffs of the generated code.
- The generator or input is no longer available to reproduce a historical version.
- Project policy requires storing generated outputs to support source consumers.

If committing generated sources, clearly document the input source, generator version, regeneration command, and synchronization rules. Otherwise, someone editing a schema might forget to update the committed code, or someone editing generated code might introduce non-reproducible differences.

### 8.3. Rule When Fixing Bugs in Generated Source

Suppose `OrderMapperImpl.java` is generated from `OrderMapper.java` and mapping annotations. If the implementation has incorrect logic, first check the annotations, mapping expressions, processor configuration, or processor version. Editing `OrderMapperImpl.java` directly may temporarily fix the error for the current build, but the next generation pass may overwrite your changes.

For code generated from a schema, edit the schema or generator configuration. For code generated from a template, edit the template. For code created by an annotation processor, edit the annotations or inputs the processor consumes. Only edit outputs directly when the project intentionally manages that output as committed source and defines clear update procedures.

## 9. How to Find Out When and Where Code Is Generated

When a class unexpectedly appears or disappears, trace the task that creates it rather than only searching for the class name in source folders.

### 9.1. List Gradle Tasks

```bash
./gradlew tasks --all
```

This command displays tasks that can be invoked. Look for task names related to `generate`, `openapi`, `proto`, `jooq`, `compileJava`, or the names of plugins used by the project.

### 9.2. Inspect the Task Graph Without Executing

```bash
./gradlew compileJava --dry-run
```

`--dry-run` shows the tasks Gradle plans to execute in order without running task actions. You can use this to verify whether a generate task is wired into `compileJava`.

If the generator does not appear in the task graph, check whether that task is attached as a dependency of the compile task or source output. If it is invoked by another plugin or occurs inside the compiler, the way to observe it will differ.

### 9.3. Inspect Execution Logs

```bash
./gradlew compileJava --info
```

`--info` level logs let you observe whether tasks are executed, skipped, or marked `UP-TO-DATE`. If more detail is needed, you can use `--debug`, though the log can be very verbose and contain extensive environmental information.

### 9.4. Inspect Outputs After the Task Runs

On Linux/macOS:

```bash
find build/generated -type f
```

On Windows PowerShell:

```powershell
Get-ChildItem -Path build/generated -Recurse -File
```

If the directory does not exist yet, the generate task may not have run, the generator may not produce output under the current configuration, or the plugin may use a different output directory. Check the task configuration and logs to distinguish these cases.

### 9.5. Inspect Source Sets and Compiler Output

With Gradle, check `sourceSets`, `compileJava`, and generator tasks in the build script or plugin conventions. Verify two things:

1. Is the generated source directory included in the source set the compiler uses?
2. Does the task creating that directory run before the compiler needs to read it?

Having a file exist on disk does not mean it belongs to a source set. Conversely, a source directory can be declared even when the folder does not yet exist; it only gets populated after the code-generating task executes.

## 10. Common Errors When Managing Generated Source

| Symptom | Common Cause | What to Check |
|---|---|---|
| `cannot find symbol` for a generated class | Generator has not run or generated source is not in a source set | Check task graph, source sets, and output directory |
| IDE build succeeds, but command-line build fails | IDE runs the generator itself or marks a source root that the build script has not configured | Run Gradle/Maven from the terminal and inspect actual build configuration |
| Error appears only after `clean` | Previous output was left behind, while the generate task is not wired into compile | Run `compileJava --dry-run`, check dependencies, and rerun from a clean state |
| Generated source does not update when schema changes | Generator inputs are not declared or task does not detect changes | Check task inputs and plugin configuration |
| Edits to generated source disappear | Generator overwrites outputs on a subsequent run | Edit the schema, annotations, templates, or original configuration |
| Java source is generated, but there is no `.class` | Source was not compiled or compilation failed | Check source sets, `compileJava` logs, and compiler errors |
| `.class` exists in output, but application cannot load it | Runtime classpath or packaged artifact is missing the class | Check runtime classpath and JAR contents |
| Resource is generated, but missing from the JAR | Resource output is not connected to `processResources` or packaging configuration | Check resource source set and task dependencies |
| Generator runs on every build even when inputs are unchanged | Missing input/output declarations or task is not up-to-date/cache compatible | Declare complete inputs/outputs and inspect task implementation |

A useful diagnostic rule is to follow the chain in order: **generator inputs -> generation task -> generated source root -> compiler -> class output -> runtime classpath**. Each link has its own distinct failure modes.

## 11. Principles for Designing Directories and Code Generation Tasks

When configuring a new generator, follow these principles:

1. **Place outputs in a deletable and reproducible build area.** In Gradle, typically under `build/generated/`; in Maven, typically under `target/generated-sources/` or an equivalent directory.
2. **Separate inputs from outputs.** Schemas, specifications, templates, and configurations are inputs; generated Java sources or resources are outputs.
3. **Declare task dependencies explicitly.** Compilation or resource processing must wait for the generator to finish when consuming its outputs.
4. **Register generated source/resource roots.** Generated files are only used by the compiler or resource processor if they reside in the corresponding source set/input path.
5. **Declare complete inputs/outputs.** The build tool needs to know when outputs remain valid and when they must be regenerated.
6. **Keep generators reproducible.** The same inputs and tool version should produce consistent output within what the tool supports.
7. **Do not mix task-generated code with human-maintained code.** Separating directories helps `clean`, IDEs, code reviews, and source control treat each file according to its role.
8. **Document regeneration steps when outputs are committed.** Others need to know the command, generator version, and corresponding inputs.

## 12. Tracing a Generated Source from Input to JVM

Suppose an application uses an OpenAPI specification to generate a Java client. You can trace the workflow through these steps:

1. **Identify inputs:** locate `openapi.yml` and the generator configuration.
2. **Identify the task:** find the Gradle task or Maven goal responsible for running the generator.
3. **Identify outputs:** locate the directory holding generated `.java` files, such as `build/generated/sources/openapi/main`.
4. **Identify the source root:** verify the Gradle source set or Maven generated source registration.
5. **Identify timing:** check whether the generator runs standalone before compilation or runs during annotation processing.
6. **Identify bytecode:** after compiling, locate the corresponding class in `build/classes/java/main` or the configured output directory.
7. **Identify runtime:** check whether the class and dependencies are present on the runtime classpath or inside the packaged artifact.

If step 3 has sources but step 4 is not configured, the compiler may not compile those sources. If step 4 is right but step 2/5 lacks a dependency, the compiler may run before the generator. If step 6 succeeds yet the application still fails at runtime, inspect the classpath and artifact contents.

## 13. Processing Flow Summary

Automatically generated code is part of the project structure and build workflow. It can be created by a standalone task before compilation, by an annotation processor during compiler execution, or by a framework while the application is running. Each case has its own timing, directories, and management mechanisms.

In Gradle projects, generated sources are typically stored under `build/generated/`; in Maven, usually under `target/generated-sources/`. These directories are output areas that can be deleted and regenerated. The compiler only uses generated sources when the directory is registered in a source set or integrated via an appropriate annotation processing mechanism.

When the build tool knows the full inputs, outputs, and dependency relationships, it can generate code at the right time, compile the right sources, and skip unnecessary work. Therefore, to understand where a generated Java file comes from, trace its inputs and generating task first, then verify how the generated source is wired into the compilation process.
